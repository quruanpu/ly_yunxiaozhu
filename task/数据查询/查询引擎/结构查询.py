#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""字段定位查询（包内只读结构库）。

用法：
  python -S 结构查询.py "含税销售额"          # 定位字段→系统/板块/执行器/文档
  python -S 结构查询.py "客户" --json         # 同上（JSON 输出，默认即 JSON）

职责：只做定位，不做语义。definition/口径读契约文档。
降级：空库或未命中时返回 fallback 引导（读 SKILL 路由 → 契约 → 执行器），不报错。
三级检索：别名精确 → FTS5 长词 → 主表 LIKE 短词。
"""
from __future__ import annotations

import argparse
import importlib.util
import sqlite3
import sys
from pathlib import Path

_here = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("yb_base", _here / "基础.py")
P = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(P)

FALLBACK = "未命中：按 SKILL 路由表读对应契约md → 执行器 --list-actions（库仅为加速层，未命中照常可用）"


def _connect():
    if not P.STRUCT_DB.exists():
        return None
    con = sqlite3.connect(f"file:{P.STRUCT_DB}?mode=ro&immutable=1", uri=True, timeout=3)
    con.execute("PRAGMA foreign_keys=ON")
    return con


def _to_hit(con, fid, table, reason):
    row = con.execute(
        f"""SELECT system_id, board_id, name_zh, name_en, doc_path, exe_path
            FROM {table} WHERE id=?""", (fid,)).fetchone()
    if not row:
        return None
    return {"name_zh": row[2], "name_en": row[3], "system": row[0], "board": row[1],
            "doc": row[4], "exe": row[5], "reason": reason}


def search(q: str, limit: int = 50) -> dict:
    """三级都查 + 合并去重 + 分层排序（v7.3.0）。

    职责不变：只定位不语义。返回所有相关候选，由 agent 自行判断选哪个。
    ① alias 精确 → ② FTS5 长词 → ③ 主表 LIKE，三级全查不短路。
    去重：按输出内容键去重，同字段保留最高优先级 reason（alias>fts>like）。
    排序：alias 组 → fts 组 → like 组，组内保持库返回顺序。
    limit<=0 表示返回全部；默认 50。
    """
    con = _connect()
    if con is None:
        return {"ok": True, "q": q, "hits": [], "degraded": True, "fallback": FALLBACK}
    seen = set()  # 输出内容键：输出契约无id，内容相同即重复
    tiers = [[], [], []]
    # ① 别名精确（含 result_id / query_id 两类）
    for rid, qid in con.execute(
            "SELECT result_id, query_id FROM alias WHERE text=?", (q,)):
        for fid, table in ((rid, "result_field"), (qid, "query_field")):
            if fid is None:
                continue
            h = _to_hit(con, fid, table, "alias")
            if h:
                ck = (h["name_zh"], h["name_en"], h["board"], h["doc"], h["exe"])
                if ck in seen:
                    continue
                seen.add(ck)
                tiers[0].append(h)
    # ② 长词走 FTS5（field_id 可能指向 result 或 query 表，两表回退）
    if len(q) >= 3:
        try:
            for (fid,) in con.execute(
                    "SELECT field_id FROM fts WHERE fts MATCH ?", (q,)):
                h = _to_hit(con, int(fid), "result_field", "fts") or \
                    _to_hit(con, int(fid), "query_field", "fts")
                if h:
                    ck = (h["name_zh"], h["name_en"], h["board"], h["doc"], h["exe"])
                    if ck in seen:
                        continue
                    seen.add(ck)
                    tiers[1].append(h)
        except sqlite3.OperationalError:
            pass
    # ③ 主表 LIKE（短词及补充召回）
    for table in ("result_field", "query_field"):
        for (fid,) in con.execute(
                f"SELECT id FROM {table} WHERE name_zh LIKE ?", (f"%{q}%",)):
            h = _to_hit(con, fid, table, "like")
            if h:
                ck = (h["name_zh"], h["name_en"], h["board"], h["doc"], h["exe"])
                if ck in seen:
                    continue
                seen.add(ck)
                tiers[2].append(h)
    con.close()
    hits = [h for tier in tiers for h in tier]
    if limit and limit > 0:
        hits = hits[:limit]
    empty = not hits
    return {"ok": True, "q": q, "hits": hits, "degraded": empty,
            "fallback": FALLBACK if empty else None}


def detail(doc_id: str, filterable: bool = False) -> dict:
    """按文档ID取字段清单（库未填充时引导读契约文档）。"""
    con = _connect()
    if con is None or con.execute(
            "SELECT count(*) FROM result_field").fetchone()[0] == 0:
        if con:
            con.close()
        return {"ok": True, "doc": doc_id, "fields": [],
                "fallback": "库未填充：字段细节读对应契约文档 §字段 章节"}
    # doc_path/exe_path 存的是路径，doc_id 命中取其文件名
    rows = con.execute("""SELECT name_zh,name_en,permission,doc_path FROM result_field
                          WHERE doc_path LIKE ? UNION
                          SELECT name_zh,name_en,permission,doc_path FROM query_field
                          WHERE doc_path LIKE ?""", (f"%{doc_id}%", f"%{doc_id}%")).fetchall()
    con.close()
    fields = [{"name_zh": r[0], "name_en": r[1], "permission": r[2]}
              for r in rows if not filterable or "数据源" in (r[2] or "")]
    return {"ok": True, "doc": doc_id, "fields": fields}


def main():
    ap = argparse.ArgumentParser(description="字段定位（包内结构库）")
    ap.add_argument("q", nargs="?", help="要定位的字段名/别名")
    ap.add_argument("--doc", help="按文档ID列字段")
    ap.add_argument("--filterable", action="store_true", help="配合 --doc，只列可筛选字段")
    ap.add_argument("--json", action="store_true", help="JSON 输出（默认即 JSON）")
    ap.add_argument("--limit", type=int, default=50, help="返回上限；0=全部")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if a.doc:
        return P.out(detail(a.doc, a.filterable))
    if not a.q:
        ap.error("需给查询词，或用 --doc")
    return P.out(search(a.q, a.limit))


if __name__ == "__main__":
    sys.exit(main())
