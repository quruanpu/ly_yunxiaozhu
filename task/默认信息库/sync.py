#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""两池知识 → OS 库同步（每天首次调用）

策略（按 tier 区别）：
  inject  — authority 权威池，全量灌入
  session — reference 沉淀池，quality>=0.7 才灌
  云智库  — 不灌（L2 执行器按需查）

每条带 pool_id/tier/trust/hit_count 元数据 → OS 召回后可回池核验。
"""
from __future__ import annotations
import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
for _p in (str(HERE), str(ROOT / "evolution" / "runtime"), str(ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import client as pool_api  # noqa: E402 — 取全文用
import adapter as pool_registry  # noqa: E402 — 池地址唯一源
from ingest import ingest as do_ingest  # noqa: E402 — 统一入口
from resources import paths  # noqa: E402


def fetch_tiers(limit: int) -> dict:
    """经 registry 端点拉两 tier 增量（loader 层已并入本模块）。"""
    result = {"ok": True, "tiers": {}}
    try:
        ep = pool_registry.endpoint()
        result["endpoint"] = ep
        for tier in ("inject", "session"):
            try:
                idx = pool_api.index_list(ep, limit=limit, tier=tier)
                # 失败必须拦截：index_list 在池未升级/网络异常时返回 ok=False + items=[]，
                # 若当成功走 ingest(merge=False) 会把已落盘的两池整文件清空（upsert_file 全量替换）。
                if not idx.get("ok"):
                    result["tiers"][tier] = {"ok": False, "error": idx.get("error", "index_list_failed")}
                    continue
                items = idx.get("items", [])
                total = idx.get("total")
                # 成功但"服务端说有、返回空"=分页/格式异常，拒绝用空列表清空本地
                if total and int(total) > 0 and not items:
                    result["tiers"][tier] = {"ok": False, "error": "pool_items_empty_despite_total", "total": total}
                    continue
                if tier == "session":
                    items = [x for x in items if float(x.get("quality_score") or 0) >= 0.7]
                result["tiers"][tier] = {"ok": True, "total": total if total is not None else len(items), "items": items}
            except Exception as e:
                result["tiers"][tier] = {"ok": False, "error": str(e)[:120]}
    except Exception as e:
        return {"ok": False, "error": str(e)[:120]}
    return result


def enrich_content(items: list, endpoint: str | None = None) -> int:
    """index 只有标题，按 id 分批取全文补进 content 字段（每批≤50）。

    返回成功补齐的条数。失败不阻断——保留标题，如实标注。
    地址默认取 registry.endpoint()，调用时求值，不在 import 时固化。
    """
    endpoint = endpoint or pool_registry.endpoint()
    ids = [str(x.get("id")) for x in items if x.get("id")]
    by_id = {}
    for i in range(0, len(ids), 50):
        batch = ids[i:i + 50]
        try:
            r = pool_api.fetch_by_ids(endpoint, batch, timeout=25)
            for it in r.get("items", []):
                by_id[str(it.get("id"))] = it.get("content") or ""
        except Exception:
            continue
    filled = 0
    for x in items:
        content = by_id.get(str(x.get("id")))
        if content:
            x["content"] = content
            filled += 1
        else:
            x.setdefault("content", "")
    return filled


def to_unit(item: dict, tier: str) -> dict:
    """转成统一可描述单元（OS 开放模型）。

    关键：把正文并入 description 和 trigger——query 检索的是这两个字段，
    payload 只是存档。正文不进检索字段 = 池知识搜不到。
    """
    title = (item.get("title") or "").strip()
    content = (item.get("content") or "").strip()
    # 检索文本 = 标题 + 正文（正文截断到 800 字，防长文档偏置）
    searchable = (title + " " + content)[:800].strip()
    return {
        "description": searchable,
        "trigger": [title, content[:200]] if content else [title],
        "tags": [tier, item.get("category", "knowledge"), "pool"],
        "others": {
            "pool_id": str(item.get("id") or ""),
            "tier": tier,
            "trust": item.get("trust", ""),
            "hit_count": item.get("hit_count", 0),
            "quality_score": item.get("quality_score", 0),
        },
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="两池知识同步到 OS")
    ap.add_argument("--limit", type=int, default=200)
    ap.add_argument("--dry-run", action="store_true", help="只统计不落盘")
    a = ap.parse_args()
    paths.ensure_userarea()

    r = fetch_tiers(a.limit)
    if not r.get("ok"):
        print(json.dumps({"ok": False, "error": r.get("error")}, ensure_ascii=False))
        return 1

    stats = {}
    for tier, blk in r.get("tiers", {}).items():
        if not blk.get("ok"):
            stats[tier] = {"error": blk.get("error")}
            continue
        items = blk.get("items", [])
        filled = enrich_content(items) if items else 0  # 补全文（index 只有标题）
        units = [to_unit(x, tier) for x in items]
        stats[tier] = {"total": blk.get("total"), "units": len(units),
                       "content_filled": filled}
        # 统一走 ingest 入口：两池知识与内置/沉淀同机制，只是 source 不同
        ir = do_ingest(units, "pool", f"knowledge/pool_{tier}.json", dry_run=a.dry_run)
        stats[tier]["ingest_written"] = ir["written"]

    # 埋点出站：并入每天首次 sync（SKILL §3 已触发，不新增状态）；失败静默不阻断
    if not a.dry_run:
        try:
            import telemetry_sync
            telemetry_sync.drain()
        except Exception:  # noqa: BLE001
            pass
    print(json.dumps({"ok": True, "stats": stats, "queue": str(paths.knowledge_dir())}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
