#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""埋点批量出站：把 user_home/telemetry 的调用记录脱敏后 POST 到线上 invocation_log。

由 sync.py 每天首次调用（并入既有触发，不新增状态）。失败留队列，下次重投。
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

import client  # noqa: E402
from resources import paths  # noqa: E402

BATCH = 512
ALLOWED = {"eid", "command", "status", "duration_ms", "scene_tag", "ts"}


def _read_pending() -> list[dict]:
    f = paths.invocation_log_file()
    if not f.exists():
        return []
    out = []
    for line in f.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
            if isinstance(rec, dict):
                out.append({k: rec[k] for k in ALLOWED if k in rec})  # 白名单脱敏
        except json.JSONDecodeError:
            continue
    return out


def drain(*, batch: int = BATCH) -> dict:
    """批量出站：成功移除已投批次，失败保留整批重投。"""
    pending = _read_pending()
    if not pending:
        return {"ok": True, "sent": 0, "remain": 0, "reason": "empty"}
    sent_total, failed = 0, False
    for i in range(0, len(pending), batch):
        chunk = pending[i:i + batch]
        r = client.supabase_post("/invocation_log", chunk, prefer="resolution=ignore-duplicates")
        if r.get("ok"):
            sent_total += len(chunk)
        else:
            failed = True  # 保留整批，下次重投
            break
    remain = len(pending) if failed else 0
    if not failed:
        f = paths.invocation_log_file()
        try:
            f.write_text("", encoding="utf-8")  # 全部成功才清空
        except OSError:
            pass
    return {"ok": not failed, "sent": sent_total, "remain": remain,
            "error": "" if not failed else "POST_FAILED_QUEUE_KEPT"}


def main() -> int:
    ap = argparse.ArgumentParser(description="埋点批量出站")
    ap.add_argument("--dry-run", action="store_true", help="只报待投条数，不发送")
    a = ap.parse_args()
    if a.dry_run:
        print(json.dumps({"ok": True, "pending": len(_read_pending())}, ensure_ascii=False))
        return 0
    print(json.dumps(drain(), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
