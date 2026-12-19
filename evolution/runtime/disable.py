#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""逻辑卸载工具（阶段A / A2）：disable / unregister。

设计要点（与榫卯原则 §3.1「删」一致）：
- 不物理删除任何单元文件；只在单一归档 archive.json 追加 tombstone。
- recall.load_units 有两路过滤：单元内 status/superseded_by（recall.py:44-46）
  与 archive.json 的 id 集合（recall.py:53-62）；本工具走后者，故**不写**来源单元。
  archive 是本工具使用的过滤真相（非系统唯一真相）；enabled=false 为语义标记，
  供未来事件化 v2 读取。
- 幂等：重复 disable 同一 id 不产生第二条 tombstone。
- 不存在：返回 ok=False，不写盘、不抛异常。
- 路径异常（相对 LEYAO_SEED_HOME）：由 resources.paths 抛 RuntimeError，不落盘。
纯标准库，零依赖。
"""
from __future__ import annotations
import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
for _p in (HERE, str(ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, str(_p))

from core import unit_id            # noqa: E402
from resources import paths         # noqa: E402


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _archived_ids(archive_path: Path) -> set[str]:
    if not archive_path.exists():
        return set()
    try:
        data = json.loads(archive_path.read_text(encoding="utf-8"))
        return {a["id"] for a in data if isinstance(a, dict) and a.get("id")}
    except Exception:
        return set()


def _scan_units():
    """返回 [(unit, origin_file)]；范围与 recall.load_units 的文件集一致，
    但不做 archived/duplicate 过滤（这样才能禁用当前仍可见的单元）。"""
    root = paths.knowledge_dir()
    out = []
    if not root.exists():
        return out
    for f in sorted(root.rglob("*.json")):
        if "archive" in f.name or f.name == "feedback.jsonl":
            continue
        try:
            raw = json.loads(f.read_text(encoding="utf-8"))
            if not isinstance(raw, list):
                continue
            for u in raw:
                if isinstance(u, dict):
                    out.append((u, f))
        except Exception:
            continue
    return out


def _resolve(ident: str):
    # 空 ident 会在单单元时子串命中全部、误禁用；显式拒绝。
    if not ident or not isinstance(ident, str):
        return None
    exact = []
    partial = []
    for u, f in _scan_units():
        try:
            uid = u.get("id") or unit_id(u)
        except Exception:
            # 异常单元（如 description 非字符串致 unit_id 失败）跳过，不参与禁用匹配。
            continue
        if uid == ident:
            exact.append((u, f, uid))
        else:
            desc = u.get("description")
            # description 非字符串时 `in` 会抛 TypeError，显式跳过。
            if isinstance(desc, str) and ident in desc:
                partial.append((u, f, uid))
    if exact:
        return exact[0]
    if len(partial) == 1:
        return partial[0]
    if len(partial) > 1:
        return None
    return None


def disable(unit_ident: str, *, reason: str = "", dry_run: bool = False) -> dict:
    """逻辑禁用一个单元：tombstone 写入 archive.json（唯一真相），不物理删除。"""
    archive_path = paths.archive_file()
    existing_ids = _archived_ids(archive_path)

    hit = _resolve(unit_ident)
    if hit is None:
        # 歧义或不存在：不写盘
        return {"ok": False, "error": "unit_not_found_or_ambiguous",
                "ident": unit_ident, "written": False}
    unit, origin, uid = hit

    if uid in existing_ids:
        return {"ok": True, "already_disabled": True, "id": uid,
                "written": False, "reason": "idempotent_no_duplicate"}

    # description 可能是非字符串（脏单元）：切片前判类型，避免精确 id 命中时崩溃。
    _desc = unit.get("description")
    _desc = _desc[:120] if isinstance(_desc, str) else ""
    tomb = {"id": uid, "enabled": False, "status": "archived",
            "reason": (reason or "logical disable")[:200],
            "disabled_at": _now(), "source_file": origin.name,
            "description": _desc}
    if dry_run:
        # dry_run 不写盘，但若归档已损坏，提示"实际执行会失败"，避免预览误导。
        _archive_ok = True
        if archive_path.exists():
            try:
                _loaded = json.loads(archive_path.read_text(encoding="utf-8"))
                _archive_ok = isinstance(_loaded, list)
            except Exception:
                _archive_ok = False
        return {"ok": True, "dry_run": True, "id": uid,
                "tombstone": tomb, "written": False,
                "archive_healthy": _archive_ok,
                "warning": None if _archive_ok else "archive.json 损坏，实际执行将被拒绝"}

    # 锁内读-改-写：根治并发丢失更新（原锁外读快照+锁内全量替换会丢 tombstone）。
    from resources import eventstore
    def _add(entries):
        if not isinstance(entries, list):
            raise ValueError("archive_invalid_shape")
        if any(a.get("id") == uid for a in entries):
            return None  # 幂等：已禁用则不重复
        return entries + [tomb]
    r = eventstore.mutate(paths.ARCHIVE_LOGICAL, _add)
    if not r.get("ok"):
        return {"ok": False, "error": r.get("error"), "written": False}
    return {"ok": True, "id": uid, "written": True,
            "source_file": origin.name, "physical_delete": False,
            "archive": str(archive_path)}


def unregister(unit_ident: str, *, reason: str = "", dry_run: bool = False) -> dict:
    """unregister 语义别名：注销 = 逻辑禁用（不物理删除）。"""
    r = disable(unit_ident, reason=reason, dry_run=dry_run)
    r["alias"] = "unregister->disable"
    return r


def main() -> int:
    ap = argparse.ArgumentParser(description="逻辑卸载：disable / unregister（不物理删除）")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("disable", "unregister"):
        p = sub.add_parser(name, help="逻辑禁用单元（tombstone 写 archive.json）")
        p.add_argument("ident", help="单元 id 或 description 子串")
        p.add_argument("--reason", default="")
        p.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    paths.ensure_userarea()
    fn = disable if a.cmd == "disable" else unregister
    print(json.dumps(fn(a.ident, reason=a.reason, dry_run=a.dry_run),
                     ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
