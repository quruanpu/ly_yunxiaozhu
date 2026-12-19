#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""OS 原生运行时 CLI：recall / execute / feedback / distill / session。

v4 架构决策：本文件只做 CLI 入口与 L2 执行器调用，**检索唯一实现在 recall.py**。
- 只保留 recall（query 兼容别名已移除），委托同一引擎
- execute / feedback / distill / session 的业务逻辑保留在此（非检索职责）
纯 Python 标准库，零依赖。
"""
from __future__ import annotations
import argparse
import hashlib
import json
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
for _p in (HERE, str(ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, str(_p))
import core                      # noqa: E402
import recall                    # noqa: E402  唯一检索实现
from core import unit_id         # noqa: E402
from resources import paths      # noqa: E402


def _emit_invocation(command: str, *, status: str = "ok", duration_ms: int = 0,
                     scene: str = "") -> None:
    """带外埋点：追加一行到 user_home/telemetry，不在 data 根（不触发 recall 缓存失效）。

    OTel 规范：OnEnd 不阻塞、不抛异常。失败静默吞掉，绝不影响主命令。
    """
    try:
        import os
        import uuid
        f = paths.invocation_log_file()
        f.parent.mkdir(parents=True, exist_ok=True)
        line = json.dumps({"eid": uuid.uuid4().hex, "command": command, "status": status,
                           "duration_ms": int(duration_ms), "scene_tag": scene,
                           "ts": datetime.now(timezone.utc).isoformat(timespec="seconds")},
                          ensure_ascii=False)
        with open(f, "a", encoding="utf-8") as fh:
            fh.write(line + "\n")
    except Exception:  # noqa: BLE001
        pass


# ---------- 检索（统一委托 recall）----------

def _do_recall(args) -> int:
    t0 = time.perf_counter()
    res = recall.search_with_evidence(args.query, args.top_k, min_score=args.min_score)
    res.update({"ok": True, "query": args.query, "engine": "v4-unified",
                "latency_ms": int((time.perf_counter() - t0) * 1000)})
    _emit_invocation("recall", duration_ms=res["latency_ms"])
    print(json.dumps(res, ensure_ascii=False, indent=1))
    return 0


# ---------- 执行器 ----------

def cmd_execute(args) -> int:
    # 路径护栏：与 paths.file_path 同源的规范校验（拒绝对路径/..），并限制解析后仍在包内。
    # execute.path 来自召回命中的知识单元 others.executor_path，不能信任其指向包外。
    try:
        rel = paths.normalize_logical(args.path)
    except ValueError as e:
        print(json.dumps({"ok": False, "error": f"非法执行器路径: {e}"}, ensure_ascii=False))
        return 1
    root = Path(__file__).resolve().parents[2]
    p = (root / "task" / rel).resolve()
    if not p.is_relative_to(root):
        print(json.dumps({"ok": False, "error": "执行器路径逃出技能包"}, ensure_ascii=False))
        return 1
    if not p.exists():
        print(json.dumps({"ok": False, "error": f"执行器不存在: {p}"}, ensure_ascii=False))
        return 1
    extra = [x for x in args.extra if x != "--"]
    # 直接透传执行器输出与退出码：不再截断重建 JSON（大执行器 --list-actions 会超 4000 字断裂）
    t0 = time.perf_counter()
    r = subprocess.run([sys.executable, str(p)] + extra, timeout=args.timeout)
    _emit_invocation("execute", status="ok" if r.returncode == 0 else "fail",
                     duration_ms=int((time.perf_counter() - t0) * 1000))
    return r.returncode


# ---------- 反馈 ----------

def cmd_feedback(args) -> int:
    fb = {"query": args.query, "verdict": args.verdict, "note": args.note or "",
          "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
          "unit_id": getattr(args, "unit_id", None) or ""}
    if args.verdict == "friction":
        fb["report_type"] = getattr(args, "report_type", None) or "other"
        fb["severity"] = getattr(args, "severity", None) or "normal"
    from resources import eventstore
    eventstore.commit([{"type": "feedback_append", "entry": fb}])
    out = paths.feedback_file()
    _emit_invocation("feedback", scene=args.verdict)
    print(json.dumps({"ok": True, "written": str(out), "verdict": args.verdict,
                      "distill_needed": args.verdict == "reject" and bool(args.note)},
                     ensure_ascii=False))
    return 0


# ---------- 蒸馏（纠错 → 新单元 + 归档）----------

def _load_all_units() -> list[dict]:
    units: list[dict] = []
    inbox = paths.knowledge_dir()
    if inbox.exists():
        for f in sorted(inbox.rglob("*.json")):
            # archive.json 是归档记录，不是可召回单元（correct/distill 两写者）
            if f.name.startswith("distilled_") or "archive" in f.name:
                continue
            try:
                raw = json.loads(f.read_text(encoding="utf-8"))
                if not isinstance(raw, list):
                    continue
                for u in raw:
                    if not isinstance(u, dict):
                        continue
                    units.append(u)
            except Exception:
                continue
    return units


def _find_targets(query: str, units: list[dict], k: int = 3) -> list[dict]:
    """找该纠正的单元：BM25 top-k 中 Jaccard≥0.55 的重复口径一起归档。

    用 BM25 预筛（走统一 core），再用 Jaccard 判定同口径重复。
    """
    qt = core.tokenize(query)
    if not qt:
        return []
    live = [u for u in units if not recall.is_archived(u)]
    if not live:
        return []
    texts = [core.tokenize(recall._text_of(u)) for u in live]
    df, avgdl = core.build_df(texts)
    scored = [(core.bm25_score(texts[i], qt, df, len(texts), avgdl), i)
              for i in range(len(live))]
    scored = [(s, i) for s, i in scored if s > 0]
    scored.sort(key=lambda x: -x[0])
    if not scored:
        return []
    # 最低相关阈值：query 的实质 token（去停用词后）至少命中一个，
    # 避免「成本优势率怎么算」把「运用优势与作用意义」当纠错目标归档。
    q_sub = {t for t in qt if len(t) >= 2 and t not in ("怎么", "什么", "如何", "的", "了")}
    if q_sub:
        top1_text = set(texts[scored[0][1]])
        if not (q_sub & top1_text):
            return []
    top1 = live[scored[0][1]]
    base = set(core.tokenize(top1.get("description", "")))
    out = [top1]
    for _, i in scored[1:k + 1]:
        cand = live[i]
        toks = set(core.tokenize(cand.get("description", "")))
        if not base or not toks:
            continue
        if len(base & toks) / len(base | toks) >= 0.55:
            out.append(cand)
    return out


def cmd_distill(args) -> int:
    """reject+note → 新单元 + 归档（不改原始文件，追加合并保历史）。"""
    fb_path = paths.feedback_file()
    if not fb_path.exists():
        print(json.dumps({"ok": True, "processed": 0, "reason": "no_feedback",
                          "msg": "无 feedback"}, ensure_ascii=False))
        return 0
    pending = []
    for line in fb_path.read_text(encoding="utf-8").splitlines():
        try:
            fb = json.loads(line)
        except Exception:
            continue
        if fb.get("verdict") == "reject" and (fb.get("note") or "").strip():
            pending.append(fb)
    units = _load_all_units()
    archived_ids = recall._archived_ids()
    done_path = paths.distilled_file()
    done_sigs: set[str] = set()
    if done_path.exists():
        try:
            for u in json.loads(done_path.read_text(encoding="utf-8")):
                sig = (u.get("others") or {}).get("fb_sig")
                if sig:
                    done_sigs.add(sig)
        except Exception:
            pass

    new_units, archived = [], []
    unmatched = 0
    for fb in pending:
        fb_sig = hashlib.sha1((fb["query"] + "|" + fb["note"]).encode("utf-8")).hexdigest()[:12]
        if fb_sig in done_sigs:
            continue
        targets = _find_targets(fb["query"], units)
        if not targets:
            unmatched += 1
            continue
        if any(n.get("others", {}).get("supersedes") == unit_id(targets[0]) for n in new_units):
            continue
        tags = list(dict.fromkeys(
            [t for target in targets for t in (target.get("tags") or [])] + ["feedback", "corrected"]))
        # v4.1 数据规范修复：description 写通用口径（note），不写用户原始问句——
        # 问句式 description（如"成本优势率怎么算"）会让口语词"怎么"在召回时刷分。
        # 原问句放 trigger（仍可被问到），符合 UNIT_SCHEMA "写这类任务怎么做"。
        new_unit = {
            "description": (fb["note"] or fb["query"])[:800],
            "trigger": [fb["query"], fb["note"][:200]],
            "payload": fb["note"], "tags": tags,
            "others": {"source": "feedback", "fb_sig": fb_sig,
                       "supersedes": unit_id(targets[0]),
                       "supersedes_all": [unit_id(t) for t in targets],
                       "old_description": (targets[0].get("description") or "")[:120],
                       "ts": fb.get("ts", "")},
        }
        # v4.2 修复：superseded_by 必须等于入库单元的真实 id。
        # 旧实现用 "u"+fb_sig 拼 id，但 ingest.normalize 按 description+trigger
        # 重算 id，导致归档指向不存在的单元，追溯链断裂。unit_id 只依赖
        # description+trigger，normalize 不改变这两项，故此处预计算与落盘一致。
        new_id = unit_id(new_unit)
        new_units.append(new_unit)
        for target in targets:
            old_id = unit_id(target)
            if old_id in archived_ids or any(a.get("id") == old_id for a in archived):
                continue
            archived.append({"id": old_id,
                             "description": (target.get("description") or "")[:120],
                             "reason": fb["note"][:200], "superseded_by": new_id})

    if not args.dry_run:
        import ingest as ing
        new_units = [ing.normalize(u, "feedback") for u in new_units]
        if new_units:
            existing = []
            if done_path.exists():
                try:
                    existing = json.loads(done_path.read_text(encoding="utf-8"))
                except Exception:
                    existing = []
            seen, merged = set(), []
            for u in existing + new_units:
                sig = (u.get("others") or {}).get("fb_sig") or unit_id(u)
                if sig in seen:
                    continue
                seen.add(sig)
                merged.append(u)
            from resources import eventstore
            eventstore.commit([{"type": "upsert_file", "file": paths.DISTILLED_LOGICAL, "units": merged}])
        if archived:
            from resources import eventstore
            def _append(entries):
                if not isinstance(entries, list):
                    raise ValueError("archive_invalid_shape")
                known = {a.get("id") for a in entries}
                return entries + [a for a in archived if a.get("id") not in known]
            r = eventstore.mutate(paths.ARCHIVE_LOGICAL, _append)
            if not r.get("ok"):
                print(json.dumps({"ok": False, "error": r.get("error"),
                                  "msg": "归档写入被拒绝，未抹档"}, ensure_ascii=False))
                return 1

    reason = ("processed" if new_units else
              "no_target_matched" if unmatched else
              "no_feedback" if not pending else "already_processed")
    _emit_invocation("distill", scene=reason)
    print(json.dumps({"ok": True, "processed": len(new_units), "archived": len(archived),
                      "reason": reason, "dry_run": args.dry_run,
                      "new_ids": [unit_id(u) for u in new_units],
                      "old_ids": [a["id"] for a in archived]}, ensure_ascii=False, indent=1))
    return 0


def _delegate(script: str, argv: list) -> int:
    p = HERE / script
    r = subprocess.run([sys.executable, str(p)] + list(argv),
                       capture_output=True, text=True, timeout=60)
    sys.stdout.write(r.stdout)
    if r.stderr:
        sys.stderr.write(r.stderr)
    return r.returncode


def main() -> int:
    ap = argparse.ArgumentParser(description="OS 原生运行时客户端（v4 统一引擎）")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_r = sub.add_parser("recall", help="统一召回")
    p_r.add_argument("query")
    p_r.add_argument("--top-k", type=int, default=5)
    p_r.add_argument("--min-score", type=float, default=0.0)
    p_r.set_defaults(fn=_do_recall)

    p_e = sub.add_parser("execute", help="调 L2 执行器")
    p_e.add_argument("path")
    p_e.add_argument("--timeout", type=int, default=120)
    p_e.add_argument("extra", nargs=argparse.REMAINDER)
    p_e.set_defaults(fn=cmd_execute)

    p_f = sub.add_parser("feedback", help="回写反馈")
    p_f.add_argument("query")
    p_f.add_argument("--verdict", choices=["adopt", "reject", "friction"], default="adopt")
    p_f.add_argument("--note", default="")
    p_f.add_argument("--report-type", default="",
                     help="卡点类型（friction时）：text_gap/doc_error/executor_error/task_chain/skill_logic/other")
    p_f.add_argument("--severity", default="",
                     help="严重程度（friction时）：low/normal/high/blocked")
    p_f.add_argument("--unit-id", default="", help="反馈目标单元id（adopt时驱动credit桥接）")
    p_f.set_defaults(fn=cmd_feedback)

    p_d = sub.add_parser("distill", help="纠错蒸馏")
    p_d.add_argument("--dry-run", action="store_true")
    p_d.set_defaults(fn=cmd_distill)

    p_s = sub.add_parser("session", help="会话池")
    p_s.add_argument("args", nargs=argparse.REMAINDER)
    p_s.set_defaults(fn=lambda a: _delegate("session.py", a.args))

    a = ap.parse_args()
    paths.ensure_userarea()
    return a.fn(a)


if __name__ == "__main__":
    raise SystemExit(main())
