#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""用户区与包内路径的唯一权威。

零副作用：import 时不建目录、不写文件、不缓存 env。
所有 *_dir() 只返回路径；目录由 CLI 入口显式调用 ensure_userarea() 创建。

解析语义（刻意偏离 XDG 的"相对路径静默忽略"）：
- LEYAO_SEED_HOME 绝对路径 → 采用（先 expanduser）
- 相对路径 → 报错退出（静默忽略会让 L2/L3 再次分叉）
- 未设置 / 空 / 空白 → 平台默认
- 平台默认无法解析 → 报错退出，不回落包内
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ENV_OVERRIDE = "LEYAO_SEED_HOME"
APP_NAME = "leyao-seed"


def skill_root() -> Path:
    """技能包根（只读）。"""
    return Path(__file__).resolve().parents[1]


def _expand_absolute(raw: str, label: str) -> Path:
    """expanduser 后必须是绝对路径；否则显式报错，不静默忽略。"""
    p = Path(raw.strip()).expanduser()
    if not p.is_absolute():
        raise RuntimeError(f"{label} 必须是绝对路径（expanduser 后），当前值：{raw!r}")
    return p


def user_home() -> Path:
    """唯一用户区根：调用时读 env + 三平台分支，无缓存。"""
    raw = os.environ.get(ENV_OVERRIDE)
    if raw is not None and raw.strip():
        return _expand_absolute(raw, ENV_OVERRIDE)

    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        p = Path(base).expanduser() / APP_NAME
    elif sys.platform == "darwin":
        p = Path.home() / "Library" / "Application Support" / APP_NAME
    else:
        xdg = os.environ.get("XDG_DATA_HOME")
        base = Path(xdg).expanduser() if xdg and xdg.strip() else Path.home() / ".local" / "share"
        if not base.is_absolute():
            raise RuntimeError(f"XDG_DATA_HOME 必须是绝对路径，当前值：{xdg!r}")
        p = base / APP_NAME

    if not p.is_absolute():
        raise RuntimeError(f"无法解析平台默认用户区（platform={sys.platform!r}）")
    return p


def data_dir() -> Path:
    return user_home() / "data"


def knowledge_dir() -> Path:
    """可召回单元分区（逻辑名 knowledge/*）。"""
    return data_dir() / "knowledge"


def meta_dir() -> Path:
    """元数据分区：archive / feedback / 事件日志（逻辑名 meta/*）。"""
    return data_dir() / "meta"


def normalize_logical(logical: str) -> str:
    """逻辑名规范化：\→/，拒空段/./..，保证同一文件只有一种规范写法（多key写同文件防护）。"""
    s = logical.replace("\\", "/")
    segs = s.split("/")
    if any(seg in ("", ".", "..") for seg in segs):
        raise ValueError(f"非规范逻辑名: {logical!r}")
    return "/".join(segs)

def canonical_key(logical: str) -> str:
    """eventstore 规范 key：与 file_path 同源的唯一写法。"""
    return normalize_logical(logical)

def file_path(logical: str) -> Path:
    """逻辑名（相对 data 根的路径，如 meta/archive.json）→ 物理路径。

    唯一入口，直接拼接，不查表。安全校验：非绝对、无 ..、纯相对路径。
    """
    logical = normalize_logical(logical)
    p = Path(logical)
    # p.anchor 补洞：Windows 下 "/abs.json" / "\abs.json" 的 is_absolute()==False，
    # 但带盘符根/UNC 锚点，data_dir()/p 会逃出 data 根，必须一并拒绝。
    if (p.is_absolute() or p.anchor or ".." in p.parts or not p.name
            or logical.endswith(("/", "\\"))):
        raise ValueError(f"file_path: 非法逻辑名: {logical!r}")
    return data_dir() / p


# 逻辑名常量：单一权威，写者/消费者共用，杜绝各自拼文件名
ARCHIVE_LOGICAL = "meta/archive.json"
FEEDBACK_LOGICAL = "meta/feedback.jsonl"
EVENTS_LOGICAL = "meta/events.jsonl"
INDEX_SOURCE_LOGICAL = "index/索引源.json"
SESSION_LOGICAL = "knowledge/session_units.json"
DISTILLED_LOGICAL = "knowledge/distilled_units.json"
CASES_LOGICAL = "knowledge/cases_approved.json"
ONLINE_KNOWLEDGE_LOGICAL = "knowledge/online_knowledge.json"


def index_source_file() -> Path: return file_path(INDEX_SOURCE_LOGICAL)

def index_dir() -> Path:
    return data_dir() / "index"


# ---- 包内只读结构库（唯一投影入口；继承原数据区位置，原生落位） ----
def struct_dir() -> Path:
    """结构库所在目录＝既有数据区（旧库文件移出后由本库继承，无新增旁支）。"""
    return skill_root() / "task" / "数据查询" / "数据区"


def struct_db() -> Path:
    """包内预构建结构库文件（只读）。"""
    return struct_dir() / "结构库.db"


def struct_schema() -> Path:
    """结构库 DDL 源文件。"""
    return struct_dir() / "结构库.schema.sql"


def cache_dir() -> Path:
    return user_home() / "cache"


def backup_dir() -> Path:
    return user_home() / "_backup"


# ---- 写者统一取路径入口（A1：写者侧文件名在此收敛） ----
# 说明：读侧仍有历史字面量（recall.py 的 archive.json / feedback.jsonl、
# resources/migrate_userarea.py 的 index.json 等），因 recall 属冻结锚且
# 架构守门 #10 要求其含 archive.json，故读侧保留；本入口覆盖全部写者。
def events_file() -> Path:
    """append-only 事件日志（meta 分区）。"""
    return file_path(EVENTS_LOGICAL)


def archive_file() -> Path:
    """唯一归档文件（correct / distill / disable 三写者共用）。"""
    return file_path(ARCHIVE_LOGICAL)


def feedback_file() -> Path:
    return file_path(FEEDBACK_LOGICAL)


def distilled_file() -> Path:
    return file_path(DISTILLED_LOGICAL)


def session_file() -> Path:
    return file_path(SESSION_LOGICAL)


def cases_file() -> Path:
    """案例共享读本地镜像（knowledge 分区，recall 通配加载覆盖）。"""
    return file_path(CASES_LOGICAL)


def online_knowledge_file() -> Path:
    """线上知识库官方镜像（knowledge 分区，recall 通配加载覆盖）。"""
    return file_path(ONLINE_KNOWLEDGE_LOGICAL)


def invocation_log_file() -> Path:
    """埋点带外队列：user_home/telemetry，不在 data 根，避免触发 recall 缓存失效。"""
    return user_home() / "telemetry" / "invocation.jsonl"


def supabase_credential_dir() -> Path:
    """线上库凭证目录（§5.5：平台凭证目录，不进包、不进统一 HOME）。"""
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    else:
        base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(base).expanduser() / "leyao-seed-supabase"


def index_cache_file() -> Path:
    return cache_dir() / "index.json"


def ensure_userarea() -> None:
    """显式建三类分区（幂等）。POSIX mode=0700；Windows 靠 LocalAppData ACL，不强 chmod。"""
    kwargs: dict = {"parents": True, "exist_ok": True}
    if sys.platform != "win32":
        kwargs["mode"] = 0o700
    for d in (data_dir(), knowledge_dir(), meta_dir(), index_dir(), cache_dir(), backup_dir()):
        d.mkdir(**kwargs)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    print("\n".join(f"{k}={v()}" for k, v in (
        ("skill_root", skill_root), ("user_home", user_home), ("data", data_dir),
        ("knowledge", knowledge_dir), ("meta", meta_dir), ("index", index_dir), ("cache", cache_dir),
        ("backup", backup_dir), ("archive", archive_file),
        ("feedback", feedback_file), ("distilled", distilled_file),
        ("session", session_file), ("index_cache", index_cache_file))))
