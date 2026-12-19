#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""摩擦反馈分流：从本地 feedback.jsonl 汇总 friction 记录，按类型分组给出建议出路。

人每周手动跑（agent 无状态，不做定时）。读出路由人执行：
- knowledge 可解 → feedback reject --note + distill（复用本地闭合链）
- taskchain/doc 可解 → post_case 写候选 → 口令晋升 → case_sync
- skill_code → 版本改造（大版本+盲测）
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
for _p in (str(HERE), str(ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from resources import paths  # noqa: E402

ROUTE = {
    "text_gap": "knowledge",     # 口径/术语缺失 → 补知识
    "caliber": "knowledge",
    "doc_error": "doc",          # 文档错 → 改文档
    "executor_error": "skill_code",  # 执行器报错 → 改代码
    "task_chain": "taskchain",   # 任务链不清 → 补流程知识
    "skill_logic": "skill_code", # 机制缺陷 → 改代码
    "other": "knowledge",
}


def collect(since_days: int) -> list[dict]:
    f = paths.feedback_file()
    if not f.exists():
        return []
    cutoff = datetime.now(timezone.utc) - timedelta(days=since_days)
    out = []
    for line in f.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            fb = json.loads(line)
        except json.JSONDecodeError:
            continue
        if fb.get("verdict") != "friction":
            continue
        ts = fb.get("ts") or ""
        if since_days > 0:
            try:
                if datetime.fromisoformat(ts) < cutoff:
                    continue
            except ValueError:
                pass  # 无有效时间则保留
        rt = fb.get("report_type") or "other"
        out.append({"query": fb.get("query") or "", "note": fb.get("note") or "",
                    "report_type": rt, "severity": fb.get("severity") or "normal",
                    "ts": ts, "suggested_route": ROUTE.get(rt, "knowledge")})
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="摩擦反馈分流清单")
    ap.add_argument("--since", type=int, default=7, help="只统计最近N天（0=全部）")
    a = ap.parse_args()
    items = collect(a.since)
    by_type = Counter(i["report_type"] for i in items)
    by_route = Counter(i["suggested_route"] for i in items)
    report = {"ok": True, "since_days": a.since, "total": len(items),
              "by_report_type": dict(by_type), "by_suggested_route": dict(by_route),
              "items": items}
    out = paths.user_home() / "telemetry" / "triage.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    report["written"] = str(out)
    print(json.dumps(report, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
