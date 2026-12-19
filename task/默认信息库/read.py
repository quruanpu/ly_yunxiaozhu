#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""线上库回池核验：按 pool_id 实时取全文（Supabase knowledge_items）。"""
from __future__ import annotations
import argparse, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import client
from common import emit

def cmd_read(args) -> int:
    ids = [x.strip() for x in args.pool_id.split(",") if x.strip()]
    try:
        items = []
        for oid in ids:
            r = client.supabase_get("/knowledge_items",
                                    {"id": "eq." + oid, "select": "*", "limit": "1"})
            if r.get("ok") and r.get("data"):
                items.extend(r["data"])
        emit({"ok": bool(items), "status": "ok" if items else "not_found",
              "requested": ids, "items": items})
    except Exception as e:
        emit({"ok": False, "error": str(e)[:120], "requested": ids})
    return 0

def main() -> int:
    ap = argparse.ArgumentParser(description="回池核验（按 pool_id 取全文）")
    ap.add_argument("--pool-id", required=True, help="池条目id，多个逗号分隔")
    return cmd_read(ap.parse_args())

if __name__ == "__main__":
    raise SystemExit(main())
