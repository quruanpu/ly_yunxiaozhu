#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""线上库回池核验：按 pool_id 实时取全文。"""
from __future__ import annotations
import argparse, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import client
import adapter
from common import emit

def _endpoint() -> str:
    try:
        return adapter.endpoint()
    except RuntimeError as e:
        raise SystemExit(str(e))

def cmd_read(args) -> int:
    ep = _endpoint()
    ids = [x.strip() for x in args.pool_id.split(",") if x.strip()]
    try:
        r = client.fetch_by_ids(ep, ids)
        items = r.get("items", [])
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
