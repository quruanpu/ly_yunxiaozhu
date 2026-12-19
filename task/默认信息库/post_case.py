#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""案例候选写入：把多轮才解决的经验写入线上 case_library（status=candidate）。

R0 采集无口令；晋升 approved 由人带口令 RPC（dev_approve_case）完成。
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


def propose(*, title: str, scene: str, path: str, hint: str, category: str = "taskchain") -> dict:
    """写一条案例候选到线上（显式 status/scope/source，符合 RLS WITH CHECK）。"""
    payload = ("【解决路径】" + path[:150] + "\n"
               "【复用提示】" + hint[:100])
    if len(payload) > 350:
        payload = payload[:350]  # recall 输出 payload[:400]，留余量防截断
    body = {
        "title": title[:200],
        "category": category,
        "tags": ["case", "candidate"],
        "status": "candidate",
        "scope": "global",
        "source": "agent",
        "payload": {"fields": {"description": {"type": "text", "value": scene}},
                    "resolution_path": path, "reuse_hint": hint, "body": payload},
        "confidence": 0.7,
        "evidence_count": 1,
    }
    return client.supabase_post("/case_library", body)


def main() -> int:
    ap = argparse.ArgumentParser(description="案例候选上报")
    ap.add_argument("--title", required=True)
    ap.add_argument("--scene", required=True, help="什么场景（用户想做什么）")
    ap.add_argument("--path", required=True, help="解决路径/工具顺序")
    ap.add_argument("--hint", default="", help="复用提示")
    ap.add_argument("--category", default="taskchain")
    a = ap.parse_args()
    r = propose(title=a.title, scene=a.scene, path=a.path, hint=a.hint, category=a.category)
    print(json.dumps(r, ensure_ascii=False))
    return 0 if r.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
