#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""会话池：捕获使用中产生的一切可描述内容。

知识 / 经验 / 习惯 / 思维 / 纠错 / 操作链 / 偏好 —— 不限形式，统一单元。
唯一硬约束：description 必填（否则无法召回）。
kind 是自由标签，不枚举、不限制。

与 WorkBuddy 记忆的边界：只捕获"能让本技能下次更快更准"的信息，
不碰通用用户画像/情绪闲聊（那些 WorkBuddy 已管）。
"""
from __future__ import annotations
import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
for _p in (HERE, str(ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, str(_p))
from ingest import normalize, ingest, unit_id  # noqa: E402
from resources import paths  # noqa: E402

SESSION_FILE = paths.SESSION_LOGICAL


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _load() -> list[dict]:
    """仅会话池（capture/correct 用）。"""
    p = paths.session_file()
    if not p.exists():
        return []
    try:
        v = json.loads(p.read_text(encoding="utf-8"))
        return v if isinstance(v, list) else []
    except Exception:
        return []


def _load_all_with_origin() -> tuple[list[dict], dict[str, Path]]:
    """加载 inbox 全部 json（与 recall.load_units 同范围），记录每个单元来源文件。

    修复 v3 断链：credit 原先只读 session_units.json，
    但召回命中的大多数是 task_contracts / pool / distilled 等单元 → 无法 credit。
    """
    units: list[dict] = []
    origin: dict[str, Path] = {}
    root = paths.knowledge_dir()
    if not root.exists():
        return units, origin
    for f in sorted(root.rglob("*.json")):
        if "archive" in f.name or f.name == "feedback.jsonl":
            continue
        try:
            raw = json.loads(f.read_text(encoding="utf-8"))
            if not isinstance(raw, list):
                continue
            for u in raw:
                if not isinstance(u, dict):
                    continue
                units.append(u)
                uid = u.get("id") or unit_id(u)
                origin[uid] = f.relative_to(paths.data_dir()).as_posix()  # 逻辑名
        except Exception:
            continue
    return units, origin


def capture(description: str, *, kind: str = "note", trigger: list | None = None,
            payload: str = "", tags: list | None = None,
            executor_path: str | None = None, action: str | None = None) -> dict:
    """捕获一条会话知识（一切可描述内容）。"""
    unit = {
        "description": description,
        "trigger": trigger or [description[:80]],
        "payload": payload or description,
        "tags": list(dict.fromkeys((tags or []) + ["session", kind])),
        "others": {
            "kind": kind,
            "use_count": 0,
            "created_at": _now(),
            "last_used": _now(),
        },
    }
    if executor_path:
        unit["others"]["executor_path"] = executor_path
    if action:
        unit["others"]["action"] = action
    normalized = normalize(unit, "session")
    result = ingest([normalized], "session", SESSION_FILE, merge=True)
    return {"captured": True, "unit_id": normalized["id"],
            "kind": kind, "ingest": result}


def credit(unit_ident: str, verdict: str, *, note: str = "") -> dict:
    """反馈记账：采纳 +1 use_count；打回记边界信号。

    v4 修复：从 inbox 全部 json 查找单元（不再只查 session_units.json），
    并写回单元所属的来源文件——让内置/池/蒸馏单元也能累积 use_count。
    """
    units, origin = _load_all_with_origin()
    target, target_file = None, None
    for u in units:
        uid = u.get("id") or unit_id(u)
        if (uid == unit_ident or unit_id(u) == unit_ident or
                unit_ident in u.get("description", "")):
            target, target_file = u, origin.get(uid)
            break
    if not target:
        return {"ok": False, "error": "unit 未找到", "ident": unit_ident}

    if target_file is None:
        target_file = paths.SESSION_LOGICAL
    logical = target_file if isinstance(target_file, str) else target_file.relative_to(paths.data_dir()).as_posix()
    uid = target.get("id") or unit_id(target)

    # 锁内读-改-写（与 disable/undo 同构）：原锁外读快照+整文件覆盖会丢并发 credit。
    from resources import eventstore
    seen: dict = {}

    def _bump(file_units):
        if not isinstance(file_units, list):
            raise ValueError("unit_file_invalid_shape")
        for fu in file_units:
            if (fu.get("id") or unit_id(fu)) != uid:
                continue
            o = fu.setdefault("others", {})
            if verdict == "adopted":
                o["use_count"] = int(o.get("use_count") or 0) + 1
                o["last_used"] = _now()
            elif verdict == "rejected":
                o["misses"] = int(o.get("misses") or 0) + 1
                if o["misses"] >= 2:
                    o["drift_suspected"] = True     # 漂移信号：连续 2 次 reject
            seen.update(use_count=o.get("use_count", 0), misses=o.get("misses", 0))
            return file_units
        return None  # 来源文件里已无该单元：拒绝写入

    try:
        r = eventstore.mutate(logical, _bump)
    except Exception as e:
        return {"ok": False, "error": "writeback_failed", "message": str(e)[:120]}
    if not r.get("ok"):
        return {"ok": False, "error": "writeback_failed", "message": r.get("error", "unit_missing")}

    if verdict == "rejected" and note:
        capture(f"{target.get('description','')[:60]} 不适用：{note}",
                kind="boundary", trigger=[target.get("description", "")[:60]])
    return {"ok": True, "unit_id": uid, "verdict": verdict,
            "source_file": logical,
            "use_count": seen.get("use_count", 0), "misses": seen.get("misses", 0)}


def chain(task_type: str, executor_path: str, action: str, *, note: str = "") -> dict:
    """成功操作链：任务类型 → 执行器 → action。下次同类任务直接复用。"""
    desc = f"{task_type} → {executor_path} → {action}"
    if note:
        desc += f"（{note}）"
    return capture(desc, kind="workflow", trigger=[task_type, executor_path.split("/")[-1]],
                   executor_path=executor_path, action=action, tags=["chain"])


def prefer(preference: str, *, trigger: list | None = None) -> dict:
    """用户偏好/交付习惯。一次记录，≥2 次复现才升高权重（由 credit 累加）。"""
    return capture(preference, kind="preference", trigger=trigger or [preference[:60]],
                   tags=["preference"])


def correct(question: str, correct_answer: str, *, old_unit_id: str = "") -> dict:
    """纠错：新口径入库 + 旧单元归档（不删除）。"""
    new = capture(f"{question} {correct_answer}", kind="correction",
                  trigger=[question, correct_answer[:80]], tags=["correction"])
    if old_unit_id:
        from resources import eventstore
        def _archive(entries):
            if not isinstance(entries, list):
                raise ValueError("archive_invalid_shape")
            if any(a.get("id") == old_unit_id for a in entries):
                return None
            return entries + [{"id": old_unit_id, "reason": correct_answer[:200],
                               "superseded_by": new["unit_id"], "ts": _now()}]
        r = eventstore.mutate(paths.ARCHIVE_LOGICAL, _archive)
        if not r.get("ok"):
            return {"corrected": False, "error": r.get("error"), "archived": None}
    return {"corrected": True, "new_unit_id": new["unit_id"], "archived": old_unit_id or None}


def stats() -> dict:
    units = _load()
    kinds: dict[str, int] = {}
    for u in units:
        k = (u.get("others") or {}).get("kind", "note")
        kinds[k] = kinds.get(k, 0) + 1
    return {"total": len(units), "by_kind": kinds,
            "top_used": sorted(
                [((u.get("others") or {}).get("use_count", 0), u.get("description", "")[:50])
                 for u in units], reverse=True)[:5]}


def main() -> int:
    ap = argparse.ArgumentParser(description="会话池：捕获一切可描述内容")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("note", help="记一条任意内容")
    p.add_argument("description")
    p.add_argument("--kind", default="note", help="自由标签，不限枚举")
    p.add_argument("--trigger", nargs="*", default=[])
    p.add_argument("--executor", default="")
    p.add_argument("--action", default="")

    p = sub.add_parser("credit", help="反馈记账")
    p.add_argument("unit_id")
    p.add_argument("verdict", choices=["adopted", "rejected"])
    p.add_argument("--note", default="")

    p = sub.add_parser("chain", help="成功操作链")
    p.add_argument("task_type")
    p.add_argument("executor_path")
    p.add_argument("action")
    p.add_argument("--note", default="")

    p = sub.add_parser("prefer", help="用户偏好")
    p.add_argument("preference")

    p = sub.add_parser("correct", help="纠错+归档")
    p.add_argument("question")
    p.add_argument("answer")
    p.add_argument("--old-id", default="")

    sub.add_parser("stats", help="会话池统计")

    a = ap.parse_args()
    paths.ensure_userarea()
    if a.cmd == "note":
        r = capture(a.description, kind=a.kind, trigger=a.trigger or None,
                    executor_path=a.executor or None, action=a.action or None)
    elif a.cmd == "credit":
        r = credit(a.unit_id, a.verdict, note=a.note)
    elif a.cmd == "chain":
        r = chain(a.task_type, a.executor_path, a.action, note=a.note)
    elif a.cmd == "prefer":
        r = prefer(a.preference)
    elif a.cmd == "correct":
        r = correct(a.question, a.answer, old_unit_id=a.old_id)
    else:
        r = stats()
    print(json.dumps(r, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
