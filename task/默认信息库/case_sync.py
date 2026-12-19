#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""案例 approved 拉取落本地：线上 case_library(status=approved) → knowledge/cases_approved.json。

走 L4 eventstore 的 merge_file handler（G-Set ∪ LWW，幂等保历史）；recall 的
rglob("*.json") 通配加载自动覆盖，无需改 recall（冻结锚）。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
for _p in (str(HERE), str(ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import client  # noqa: E402
from resources import eventstore, paths  # noqa: E402


def to_unit(row: dict) -> dict:
    """线上案例行 → 统一单元（others.kind='case' 必须有，否则 recall 输出 kind=None）。"""
    payload = row.get("payload") or {}
    body = payload.get("body") if isinstance(payload, dict) else ""
    ver = str(row.get("updated_at") or "")
    digest = hashlib.sha256(json.dumps(row, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:12]
    return {
        "id": "case_%s" % str(row.get("id") or ""),
        "description": (row.get("title") or "") + "\n" + (body or ""),
        "trigger": [row.get("title") or ""],
        "tags": ["case", "approved"] + list(row.get("tags") or []),
        "others": {"kind": "case", "source": "session",  # session 权重1.3（recall冻结不改）
                   "case_id": str(row.get("id") or ""), "version": ver + "#" + digest},
        "payload": body or "",
        "schema_version": "1.0",
    }


def sync(*, limit: int = 200) -> dict:
    r = client.supabase_get("/case_library",
                            {"status": "eq.approved", "select": "*", "limit": str(limit)})
    if not r.get("ok"):
        return {"ok": False, "error": r.get("error", ""), "detail": r.get("detail", "")}
    units = [to_unit(row) for row in r.get("data", [])]
    if units:
        # 版本键统一为 ver（与 merge_file handler 读的 e.get('ver') 一致）
        eventstore.commit([{"type": "merge_file", "file": paths.CASES_LOGICAL,
                            "units": units, "ver": max(u["others"]["version"] for u in units)}])
    return {"ok": True, "synced": len(units), "file": paths.cases_file()}


def main() -> int:
    ap = argparse.ArgumentParser(description="案例 approved 落本地")
    ap.add_argument("--limit", type=int, default=200)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    if a.dry_run:
        print(json.dumps({"ok": True, "dry_run": True, "limit": a.limit}, ensure_ascii=False))
        return 0
    print(json.dumps(sync(limit=a.limit), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
