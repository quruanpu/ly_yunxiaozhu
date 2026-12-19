#!/usr/bin/env python3
"""注册表读取：线上库地址与元数据来自 registry.json（不改代码即可换源）。"""
from __future__ import annotations

from pathlib import Path
from common import load_json

REGISTRY_F = Path(__file__).resolve().parent / "registry.json"


def load() -> dict:
    data = load_json(REGISTRY_F, None)
    if not isinstance(data, dict) or not data.get("assets"):
        raise RuntimeError("registry.json 缺失或无效：%s" % REGISTRY_F)
    order = data.get("priority") or [a["id"] for a in data["assets"]]
    data["ordered_assets"] = sorted(data["assets"],
                                    key=lambda a: order.index(a["id"]) if a["id"] in order else 99)
    return data


def endpoint(data: dict | None = None) -> str:
    """线上库地址：registry.json 中 lyzsk-supabase 资产的 endpoint。"""
    data = data or load()
    a = next((x for x in data["assets"] if x.get("id") == "lyzsk-supabase"), None)
    if not a:
        raise RuntimeError("registry.json 无 lyzsk-supabase 资产")
    ep = str(a.get("endpoint") or "")
    if not ep:
        raise RuntimeError("registry.json 的 lyzsk-supabase 缺 endpoint")
    return ep
