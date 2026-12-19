#!/usr/bin/env python3
"""线上库（Supabase PostgreSQL）客户端 —— 读写与口令 RPC。

端点取 registry.json 的 lyzsk-supabase 资产（§4 单一权威）；anon key 取平台凭证目录，
不进包；RLS 控制各表权限。supabase_post 默认 return=minimal（只写表无 SELECT 策略，
return=representation 会触发 42501）。口令 RPC 由 agent 收集用户输入传给 DB 自校验，
明文口令不落库、不进包。
"""
from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request

# ---- 线上库（Supabase）访问：端点取 registry（单一权威），凭证取平台凭证目录（§5.5） ----

_SUPA_ASSET_ID = "lyzsk-supabase"


def supabase_endpoint() -> str:
    """线上库 REST 端点：来自 registry.json（§4 池地址单一权威的同构扩展）。"""
    import adapter
    for asset in adapter.load().get("assets", []):
        if asset.get("id") == _SUPA_ASSET_ID and asset.get("endpoint"):
            return asset["endpoint"].rstrip("/")
    return ""


def _resources():
    """按需加载 L4 resources（独立调用 client 时补 bootstrap，不改旧路径）。"""
    import sys
    from pathlib import Path
    root = Path(__file__).resolve().parents[2]
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    from resources import paths
    return paths


def supabase_key() -> str:
    """anon key：来自平台凭证目录（路径权威在 resources/paths.py，§4/§5.5）。"""
    paths = _resources()
    f = paths.supabase_credential_dir() / "anon_key.txt"
    try:
        return f.read_text(encoding="utf-8").strip() if f.exists() else ""
    except OSError:
        return ""


def supabase_get(path: str, params: dict | None = None, *, timeout: float = 15.0) -> dict:
    """线上库只读 GET（RLS 生效）。params 原样编码，返回 {ok, data, error}。"""
    ep, key = supabase_endpoint(), supabase_key()
    if not ep or not key:
        return {"ok": False, "error": "NO_ENDPOINT_OR_KEY"}
    url = ep + path
    if params:
        url += "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={
        "apikey": key, "Authorization": "Bearer " + key, "User-Agent": "leyao-knowledge/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return {"ok": True, "data": json.loads(resp.read().decode("utf-8", "replace"))}
    except urllib.error.HTTPError as exc:
        return {"ok": False, "error": "HTTP_%d" % exc.code,
                "detail": exc.read().decode("utf-8", "replace")[:200]}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "%s: %s" % (type(exc).__name__, str(exc)[:120])}


def supabase_post(path: str, body: dict | list, *, prefer: str = "return=minimal",
                  timeout: float = 15.0) -> dict:
    """线上库写入 POST（RLS 生效）。默认 return=minimal：只写表无 SELECT 策略，
    用 return=representation 会触发 SELECT 被 RLS 拒（42501）。口令 RPC 走 rpc/ 路径。"""
    ep, key = supabase_endpoint(), supabase_key()
    if not ep or not key:
        return {"ok": False, "error": "NO_ENDPOINT_OR_KEY"}
    url = ep + path
    req = urllib.request.Request(
        url, data=json.dumps(body, ensure_ascii=False).encode("utf-8"), method="POST",
        headers={"apikey": key, "Authorization": "Bearer " + key, "Prefer": prefer,
                 "Content-Type": "application/json", "User-Agent": "leyao-knowledge/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", "replace")
            return {"ok": True, "data": json.loads(raw) if raw.strip() else {}}
    except urllib.error.HTTPError as exc:
        return {"ok": False, "error": "HTTP_%d" % exc.code,
                "detail": exc.read().decode("utf-8", "replace")[:200]}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "%s: %s" % (type(exc).__name__, str(exc)[:120])}


# ---- 口令 RPC 门面：agent 不接触明文口令，只传用户输入给 DB 自校验 ----

def rpc_open_session(password: str, scope: str, ip: str) -> dict:
    """口令换 30min scoped token（DB 内 bcrypt 自校验，口令不会落日志）。"""
    return supabase_post("/rpc/dev_open_session",
                         {"p_password": password, "p_scope": scope, "p_ip": ip})


def rpc_archive_knowledge(token: str, scope: str, ip: str, nonce: str, row_id: str) -> dict:
    """归档知识（append-only 墓碑；token+nonce 双重校验）。"""
    return supabase_post("/rpc/dev_archive_knowledge",
                         {"p_token": token, "p_scope": scope, "p_ip": ip,
                          "p_nonce": nonce, "p_id": row_id})


def rpc_undo(token: str, scope: str, ip: str, nonce: str, change_id: int) -> dict:
    """机械回滚（读 dev_change_log before-image）。"""
    return supabase_post("/rpc/dev_undo",
                         {"p_token": token, "p_scope": scope, "p_ip": ip,
                          "p_nonce": nonce, "p_change_id": change_id})


def rpc_close_session(token: str) -> dict:
    """主动失效会话。"""
    return supabase_post("/rpc/dev_close_session", {"p_token": token})


def rpc_approve_case(token: str, scope: str, ip: str, nonce: str, case_id: int) -> dict:
    """案例候选晋升 approved（口令+R1会话，before_image 可回滚）。"""
    return supabase_post("/rpc/dev_approve_case",
                         {"p_token": token, "p_scope": scope, "p_ip": ip,
                          "p_nonce": nonce, "p_id": case_id})


def rpc_inject_knowledge(token: str, scope: str, ip: str, nonce: str,
                         row_id: str, title: str, content: str, category: str = "experience") -> dict:
    """知识注入（口令+R1会话）。"""
    return supabase_post("/rpc/dev_inject_knowledge",
                         {"p_token": token, "p_scope": scope, "p_ip": ip,
                          "p_nonce": nonce, "p_id": row_id, "p_title": title,
                          "p_content": content, "p_category": category})
