#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""线上知识同步到 OS（每天首次调用）

线上库统一为 Supabase knowledge_items（原两池 lyzsk 端点已停用）；拉取逻辑
委托 knowledge_sync（与 case_sync 同构，merge_file 保历史）；本模块保留入口
语义与埋点出站，SKILL §3 / INSTALL 的调用指针不变。

历史：原按 inject/session 两 tier 拉取（lyzsk 公共池），迁移后线上库为单一
knowledge_items 表，tier 作为单元元数据保留，不再分池过滤。
"""
from __future__ import annotations
import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
for _p in (str(HERE), str(ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import client  # noqa: E402 — dry-run 只读统计
import knowledge_sync  # noqa: E402 — 线上知识拉取唯一实现
from resources import paths  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description="线上知识同步到 OS（Supabase）")
    ap.add_argument("--limit", type=int, default=500)
    ap.add_argument("--full", action="store_true", help="全量重拉（默认增量）")
    ap.add_argument("--dry-run", action="store_true", help="只统计线上待拉条数，不落盘")
    a = ap.parse_args()
    paths.ensure_userarea()

    if a.dry_run:
        r = client.supabase_get("/knowledge_items", {"select": "id", "limit": str(a.limit)})
        print(json.dumps({"ok": bool(r.get("ok")), "dry_run": True,
                          "stats": {"online": {"rows": len(r.get("data") or [])}},
                          "error": r.get("error", "")}, ensure_ascii=False))
        return 0 if r.get("ok") else 1

    r = knowledge_sync.sync(limit=a.limit, incremental=not a.full)
    if not r.get("ok"):
        print(json.dumps({"ok": False, "error": r.get("error")}, ensure_ascii=False))
        return 1

    # 埋点出站：并入每天首次 sync（SKILL §3 已触发，不新增状态）；失败静默不阻断
    try:
        import telemetry_sync
        telemetry_sync.drain()
    except Exception:  # noqa: BLE001
        pass
    print(json.dumps({"ok": True, "stats": {"online": {"synced": r.get("synced"),
                       "anchor": r.get("anchor", "")}}, "file": r.get("file")},
                     ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
