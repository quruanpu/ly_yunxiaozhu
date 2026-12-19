#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""线上知识库拉取落本地：Supabase knowledge_items → knowledge/online_knowledge.json。

与 case_sync 同构：走 L4 eventstore 的 merge_file handler（G-Set ∪ LWW，
幂等保历史）；recall 的 rglob("*.json") 通配加载自动覆盖，无需改 recall（冻结锚）。
线上知识单元 source=online，与用户沉淀（session/feedback/distilled）物理分离、互不覆盖。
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
    """线上知识行 → 统一单元（source=online，id 前缀 online_ 与用户单元隔离）。"""
    ver = str(row.get("updated_at") or "")
    digest = hashlib.sha256(
        json.dumps(row, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:12]
    title = str(row.get("title") or "")
    content = str(row.get("content") or "")
    return {
        "id": "online_%s" % str(row.get("id") or ""),
        "description": title + "\n" + content[:400],
        "trigger": [title] if title else [],
        "tags": ["online", "knowledge"] + list(row.get("tags") or []),
        "others": {
            "source": "online",
            "kind": row.get("category") or "knowledge",
            "category": row.get("category") or "",
            "tier": row.get("tier") or "",
            "online_id": str(row.get("id") or ""),
            "version": ver + "#" + digest,
        },
        "payload": content,
        "schema_version": "1.0",
    }


def sync(*, limit: int = 500, incremental: bool = True) -> dict:
    """拉线上知识 → merge_file 落本地。incremental=True 时按本地版本锚点增量。"""
    # 按 updated_at 倒序拉：limit 截断时优先拿最新，使本地锚点=全局最新，增量才准确
    params = {"select": "*", "limit": str(limit), "order": "updated_at.desc"}
    anchor = ""
    if incremental:
        local = paths.online_knowledge_file()
        if local.exists():
            try:
                rows = json.loads(local.read_text(encoding="utf-8"))
                vers = [str((u.get("others") or {}).get("version") or "") for u in rows]
                anchor = max((v.split("#")[0] for v in vers if v), default="")
            except Exception:
                anchor = ""
        if anchor:
            params["updated_at"] = "gt." + anchor
    r = client.supabase_get("/knowledge_items", params)
    if not r.get("ok"):
        return {"ok": False, "error": r.get("error", ""), "detail": r.get("detail", "")}
    rows = r.get("data") or []
    units = [to_unit(row) for row in rows]
    if units:
        eventstore.commit([{"type": "merge_file", "file": paths.ONLINE_KNOWLEDGE_LOGICAL,
                            "units": units, "ver": max(u["others"]["version"] for u in units)}])
    return {"ok": True, "synced": len(units), "anchor": anchor,
            "file": str(paths.online_knowledge_file())}


def main() -> int:
    ap = argparse.ArgumentParser(description="线上知识库落本地")
    ap.add_argument("--limit", type=int, default=500)
    ap.add_argument("--full", action="store_true", help="全量重拉（默认增量）")
    ap.add_argument("--dry-run", action="store_true", help="只统计线上待拉条数，不落盘")
    a = ap.parse_args()
    if a.dry_run:
        params = {"select": "id", "limit": str(a.limit)}
        r = client.supabase_get("/knowledge_items", params)
        print(json.dumps({"ok": bool(r.get("ok")), "dry_run": True,
                          "online_rows": len(r.get("data") or []),
                          "error": r.get("error", "")}, ensure_ascii=False))
        return 0 if r.get("ok") else 1
    print(json.dumps(sync(limit=a.limit, incremental=not a.full), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
