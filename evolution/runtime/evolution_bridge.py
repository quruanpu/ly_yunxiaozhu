#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""自我进化层断链修复桥（阶段B / B3）：feedback→credit 与 undo 回滚。

榫卯原则：
- 不修改任何既有写者；只新增本模块，走 eventstore 单一通道。
- feedback→credit：把 adopt 反馈桥接到 credit 记账（原 adopt 是死信，无消费者）。
- undo：disable 的逆操作，追加补偿事件（不是物理删历史），可真正回滚。

零依赖、纯标准库、Windows 兼容。
"""
from __future__ import annotations
import sys
import json
from pathlib import Path

# CLI 直跑时的 sys.path 引导（与 disable.py / session.py 同构）
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
for _p in (HERE, str(ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, str(_p))

from resources import eventstore  # noqa: E402
from resources import paths  # noqa: E402


def bridge_feedback_to_credit() -> dict:
    """把 feedback.jsonl 中带 unit_id 且 verdict=adopt 的记录桥接为 credit 事件。

    兼容性：旧反馈无 unit_id 则跳过（不臆造）；已桥接的按 q+unit_id 幂等去重。
    """
    fb_path = paths.feedback_file()
    if not fb_path.exists():
        return {"ok": True, "bridged": 0, "reason": "no_feedback"}
    lines = [l for l in fb_path.read_text(encoding="utf-8").splitlines() if l.strip()]
    events = eventstore.read_all()
    done = {e.get("sig") for e in events if e.get("type") == "credit_apply"}
    to_apply = []
    for line in lines:
        try:
            fb = json.loads(line)
        except json.JSONDecodeError:
            continue
        uid = fb.get("unit_id")
        if fb.get("verdict") != "adopt" or not uid:
            continue  # 旧反馈无 unit_id 或 reject：reject 仍由 distill 消费
        sig = f"{uid}|{fb.get('query','')}"
        if sig in done:
            continue
        to_apply.append({"type": "credit_apply", "unit_id": uid, "sig": sig,
                         "verdict": "adopted", "note": "feedback bridge"})
    if to_apply:
        eventstore.commit(to_apply)
    return {"ok": True, "bridged": len(to_apply)}



def undo_disable(unit_ident: str) -> dict:
    """disable 的逆操作：从 archive.json 移除对应 tombstone（逻辑删除，非物理删历史事件）。

    锁内读-改-写（与 disable/memos_client/session 三写者同构）：原锁外读快照+整文件
    覆盖会抹掉并发写者刚追加的 tombstone。缺目标返回 None 让 mutate 拒绝写入。
    """
    def _remove_one(entries):
        if not isinstance(entries, list):
            raise ValueError("archive_invalid_shape")
        if not any(a.get("id") == unit_ident for a in entries):
            return None  # 幂等/缺目标：不写盘
        return [a for a in entries if a.get("id") != unit_ident]

    r = eventstore.mutate(paths.ARCHIVE_LOGICAL, _remove_one)
    if not r.get("ok"):
        return {"ok": False, "error": r.get("error", "tombstone_not_found"), "ident": unit_ident}
    return {"ok": True, "undone": unit_ident, "physical_delete": False}


# unregister 对称别名
def redo_enable(unit_ident: str) -> dict:
    return undo_disable(unit_ident)


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="自我进化层断链修复桥")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("bridge-feedback")
    p_undo = sub.add_parser("undo")
    p_undo.add_argument("ident")
    a = ap.parse_args()
    r = bridge_feedback_to_credit() if a.cmd == "bridge-feedback" else undo_disable(a.ident)
    print(json.dumps(r, ensure_ascii=False, indent=1))
