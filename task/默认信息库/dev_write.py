#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""线上库口令写操作统一入口：一次口令开会话 → 执行写 → 关会话。

写操作4种：approve-case（案例晋升）/ inject（知识注入）/ archive（归档）/ undo（回滚）。
口令只从环境变量 LEYAO_DEV_PASSWORD 注入（不经命令行参数，避免 shell 历史泄露）；
不落文件/日志；agent 只转交，不持有。
"""
from __future__ import annotations

import argparse
import json
import sys
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
for _p in (str(HERE), str(ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import client  # noqa: E402

SCOPE = "online.write"
IP = "127.0.0.1"  # 会话与校验用同一 mock IP（经 RPC 参数传递，非真实来源校验）


def _session(password: str) -> dict:
    r = client.rpc_open_session(password, SCOPE, IP)
    if not r.get("ok") or not r.get("data", {}).get("ok"):
        return {"ok": False, "error": (r.get("data") or {}).get("error") or r.get("error", "")}
    return {"ok": True, "token": r["data"]["token"]}


def _run(password: str, action: str, args) -> dict:
    s = _session(password)
    if not s.get("ok"):
        return s
    tok = s["token"]
    nonce = uuid.uuid4().hex
    try:
        if action == "approve-case":
            return client.rpc_approve_case(tok, SCOPE, IP, nonce, args.case_id)
        if action == "inject":
            return client.rpc_inject_knowledge(tok, SCOPE, IP, nonce,
                                               args.row_id, args.title, args.content, args.category)
        if action == "archive":
            return client.rpc_archive_knowledge(tok, SCOPE, IP, nonce, args.row_id)
        if action == "undo":
            return client.rpc_undo(tok, SCOPE, IP, nonce, args.change_id)
        return {"ok": False, "error": "UNKNOWN_ACTION"}
    finally:
        client.rpc_close_session(tok)


def main() -> int:
    ap = argparse.ArgumentParser(description="线上库口令写操作")
    sub = ap.add_subparsers(dest="action", required=True)
    p = sub.add_parser("approve-case"); p.add_argument("case_id", type=int)
    p = sub.add_parser("inject"); p.add_argument("row_id"); p.add_argument("title")
    p.add_argument("content"); p.add_argument("--category", default="experience")
    p = sub.add_parser("archive"); p.add_argument("row_id")
    p = sub.add_parser("undo"); p.add_argument("change_id", type=int)
    a = ap.parse_args()
    # 口令只从环境变量注入，不经命令行参数（避免进程列表/shell历史泄露明文）
    pwd = __import__("os").environ.get("LEYAO_DEV_PASSWORD", "")
    if not pwd:
        print(json.dumps({"ok": False,
                          "error": "PASSWORD_REQUIRED（请设环境变量 LEYAO_DEV_PASSWORD）"},
                         ensure_ascii=False))
        return 2
    r = _run(pwd, a.action, a)
    print(json.dumps(r, ensure_ascii=False))
    return 0 if (r.get("ok") and (r.get("data") or {}).get("ok", r.get("ok"))) else 1


if __name__ == "__main__":
    sys.exit(main())
