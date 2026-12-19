#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""统一 ingest 入口 — 一切知识进进化层的唯一通道。

内置知识 / 两池知识 / 使用沉淀，全部走这里。区别只在 source 标签。
v4 新增：近重复抑制（Jaccard≥0.58，保留 use_count 高者，低者标 duplicate_of）。
纯 Python 标准库，零依赖。
"""
from __future__ import annotations
import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import core
from core import unit_id, jaccard
from resources import paths

DEDUP_THRESHOLD = 0.58   # 近重复阈值（近重复显著高于独立口径，经语料标定）

# A3 单元结构版本：落盘时随单元携带，为未来事件化 v2 的 upcast 预留锚点。
# 当前结构（description/trigger/payload/tags/others）= "1.0"。
# 无此字段的旧单元按 "1.0" 语义读取；upcast 分派尚未实现（属阶段B），
# 外部传入更高版本目前原样透传，读取侧不据此改变行为。
SCHEMA_VERSION = "1.0"


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def normalize(unit: dict, source: str) -> dict:
    """把任意来源的单元规范成统一结构 + 打来源标。"""
    if not isinstance(unit, dict):
        raise ValueError("unit 必须是 dict")
    if "description" not in unit:
        raise ValueError("unit 缺 description")
    u = dict(unit)
    u.setdefault("trigger", [u.get("description", "")[:80]])
    u.setdefault("payload", "")
    u.setdefault("tags", [])
    if isinstance(u["trigger"], str):
        u["trigger"] = [u["trigger"]]
    others = dict(u.get("others") or {})
    others["source"] = source
    others.setdefault("ingested_at", now_iso())

    # 从 path 抽执行器信息（召回结果直接可执行）
    path = str(others.get("path") or "")
    np = path.replace("\\", "/")
    if ("/scripts/" in np or "/执行器.py" in np) and np.endswith(".py"):
        others.setdefault("executor_path", np)
        others.setdefault("executable", True)
        fname = np.split("/")[-1]
        others.setdefault("executor_name", fname.replace("执行器.py", ""))
    if "仅自营" in str(u.get("description", "")) or "摇钱树" in " ".join(u.get("tags", [])):
        others.setdefault("permission_hint", "注意权限")
    if source == "session":
        others.setdefault("kind", u.get("kind") or "note")
        others.setdefault("use_count", 0)

    u["others"] = others
    # A3：schema_version 随单元落盘，但不参与 unit_id（id 只依赖 description+trigger），
    # 故对召回、去重、归档追溯零影响；旧单元无此字段按 "1.0" 兼容读取。
    u.setdefault("schema_version", SCHEMA_VERSION)
    u["id"] = unit_id(u)
    return u


def _near_dedup(units: list[dict]) -> tuple[list[dict], int]:
    """近重复抑制：Jaccard≥0.58 视为同一知识。

    - 保留 use_count 高者（低者标 duplicate_of + 降权，不物理删除）
    - 用轻量倒排候选（共享 bigram 前缀）避免 O(n²)：1万级可接受
    - 只对"同来源同批次"比较，避免跨板块误合并
    """
    if len(units) <= 1:
        return units, 0
    # use_count 高的优先作为"权威单元"保留；近重复只标记、不物理删除（可回滚）
    ordered = sorted(units, key=lambda u: -int((u.get("others") or {}).get("use_count") or 0))
    result: list[dict] = []
    dup_count = 0
    # 倒排候选：首个 bigram → 候选索引（降候选对数量，避免 O(n²)）
    bucket: dict[str, list[tuple[int, str]]] = {}
    for u in ordered:
        text = u.get("description", "")
        toks = core.tokenize(core.normalize_text(text))
        prefix = toks[0][:2] if toks else ""
        candidates = bucket.get(prefix, [])
        master = None
        for mi, mtext in candidates:
            if jaccard(text, mtext) >= DEDUP_THRESHOLD:
                master = mi
                break
        if master is not None:
            u.setdefault("others", {})["duplicate_of"] = result[master].get("id")
            u["others"]["dup_score_factor"] = 0.1
            dup_count += 1
        else:
            if prefix:
                bucket.setdefault(prefix, []).append((len(result), text))
        result.append(u)   # 无论是否近重复都保留（召回层按 duplicate_of 过滤）
    return result, dup_count


def ingest(units: list[dict], source: str, filename: str, *,
           dedup: bool = True, near_dedup: bool = True, dry_run: bool = False,
           merge: bool = False) -> dict:
    """统一知识入口。

    Args:
        units:      单元列表
        source:     来源标签（builtin / pool / session / harvested / feedback）
        filename:   落盘文件名
        dedup:      按 id 精确去重
        near_dedup: 近重复抑制（Jaccard≥0.58，标 duplicate_of 不删）
        dry_run:    只预览
        merge:      True=追加合并；False=全量替换
    """
    inbox = paths.knowledge_dir()
    inbox.mkdir(parents=True, exist_ok=True)
    normalized = []
    for u in units:
        try:
            normalized.append(normalize(u, source))
        except ValueError:
            continue

    skipped = 0
    if dedup:
        seen, deduped = set(), []
        for u in normalized:
            if u["id"] in seen:
                skipped += 1
                continue
            seen.add(u["id"])
            deduped.append(u)
        normalized = deduped

    near_dups = 0
    if near_dedup:
        normalized, near_dups = _near_dedup(normalized)

    from resources import eventstore
    stat = {"skipped": skipped, "near_dups": near_dups, "written": len(normalized),
            "ids": [u["id"] for u in normalized[:5]]}

    if merge:
        # 锁内读-改-写（与 disable/undo/credit 同构）：原锁外读快照+整文件覆盖会丢并发 capture。
        def _merge(existing):
            if not isinstance(existing, list):
                return normalized  # 损坏/非列表：以新单元重建（原实现 except:pass 后覆盖）
            known = {x.get("id") or unit_id(x) for x in existing}
            add = [u for u in normalized if u["id"] not in known]
            stat["skipped"] += len(normalized) - len(add)
            merged = existing + add
            # v4.2：跨批次也要抑制近重复。派生字段 duplicate_of 可重建，幂等。
            if near_dedup and len(merged) > 1:
                merged, extra = _near_dedup(merged)
                stat["near_dups"] += extra
            stat["written"] = len(merged)
            stat["ids"] = [u["id"] for u in merged[:5]]
            return merged

        if not dry_run:
            r = eventstore.mutate(filename, _merge)
            if not r.get("ok"):
                return {"ok": False, "error": r.get("error", "merge_failed"), "filename": filename}
        else:
            # dry-run 不写盘：用当前文件状态算一遍预览（只读）
            # 容错同修复前：文件损坏时静默以空基线预览，不因预览路径抛错
            out = paths.file_path(filename)
            try:
                existing = json.loads(out.read_text(encoding="utf-8")) if out.exists() else []
            except Exception:
                existing = []
            _merge(existing if isinstance(existing, list) else [])
    else:
        # 全量替换语义保留（register_task 依赖）：非 merge 仍走 upsert_file
        if not dry_run:
            eventstore.commit([{"type": "upsert_file", "file": filename, "units": normalized}])

    return {"ok": True, "written": stat["written"], "skipped": stat["skipped"],
            "near_duplicates": stat["near_dups"], "filename": filename, "source": source,
            "dry_run": dry_run, "ids": stat["ids"]}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="统一知识入口")
    ap.add_argument("file")
    ap.add_argument("source")
    ap.add_argument("--as", dest="filename", required=True)
    ap.add_argument("--merge", action="store_true")
    ap.add_argument("--no-near-dedup", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    units = json.loads(Path(a.file).read_text(encoding="utf-8"))
    print(json.dumps(ingest(units, a.source, a.filename, merge=a.merge,
                            near_dedup=not a.no_near_dedup, dry_run=a.dry_run),
                     ensure_ascii=False, indent=1))
