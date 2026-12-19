#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""技能反馈镜像上报：把本地 feedback.jsonl 的 friction 记录镜像到线上 friction_reports。

由 friction_triage 或手动调用；anon 只 INSERT，读/改/删需口令 RPC。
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

REPORT_TYPES = {"text_gap", "doc_error", "executor_error", "task_chain", "skill_logic", "other"}
SEVERITIES = {"low", "normal", "high", "blocked"}


def mirror_one(fb: dict) -> dict:
    """把一条 friction feedback 镜像为 friction_reports 行（字段合法兜底）。"""
    rt = fb.get("report_type") or "other"
    if rt not in REPORT_TYPES:
        rt = "other"
    sev = fb.get("severity") or "normal"
    if sev not in SEVERITIES:
        sev = "normal"
    body = {
        "title": (fb.get("query") or "")[:200] or "未命名卡点",
        "report_type": rt,
        "severity": sev,
        "detail": fb.get("note") or "",
        "status": "open",
        "scope": "global",
        "reporter": "agent",
        "skill_version": (fb.get("skill_version") or ""),
    }
    r = client.supabase_post("/friction_reports", body)
    return {"ok": bool(r.get("ok")), "error": r.get("error", ""), "detail": r.get("detail", "")}


def main() -> int:
    ap = argparse.ArgumentParser(description="摩擦反馈镜像上报")
    ap.add_argument("--from-local", action="store_true",
                    help="从 feedback.jsonl 读 friction 记录批量镜像")
    a = ap.parse_args()
    if not a.from_local:
        print(json.dumps({"ok": True, "hint": "使用 --from-local 镜像本地 friction 记录"},
                         ensure_ascii=False))
        return 0
    f = paths.feedback_file()
    if not f.exists():
        print(json.dumps({"ok": True, "mirrored": 0, "reason": "no_feedback"}, ensure_ascii=False))
        return 0
    n, errs = 0, []
    for line in f.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            fb = json.loads(line)
        except json.JSONDecodeError:
            continue
        if fb.get("verdict") != "friction":
            continue
        r = mirror_one(fb)
        if r["ok"]:
            n += 1
        else:
            errs.append(r.get("error", "unknown"))
    print(json.dumps({"ok": not errs, "mirrored": n, "errors": errs[:5]}, ensure_ascii=False))
    return 0 if not errs else 1


if __name__ == "__main__":
    sys.exit(main())
