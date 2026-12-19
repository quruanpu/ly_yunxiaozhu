#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""建立包内只读结构库（一次性开发期脚本，非运行时）。

用法：
  python -S 建结构库.py --build          # 按 DDL 建空库 + 写 meta + 自检
  python -S 建结构库.py --build --force  # 已存在时先备份再重建
  python -S 建结构库.py --check          # 校验 meta/结构/DDL指纹/数据就绪，不写
  python -S 建结构库.py --build-guard-index  # 从契约执行器重建 eval 守门锚点

设计：DDL 是结构 SSOT（结构库.schema.sql）；--build 只建空骨架（开发期），
随包交付的是满库（v7.2 全量字段），故 --check 校验"关键表非空"。满库数据无包内生成器，
损坏须换包恢复，不要对随包库执行 --build --force。
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import importlib.util
import json
import sqlite3
import sys
import time
from pathlib import Path

# 中文文件名不能普通 import，沿用查询引擎统一范式
_here = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("yb_base", _here / "基础.py")
P = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(P)
from resources import paths  # 路径唯一权威（本模块只委托，不拼路径字面量）  # noqa: E402

NEW_TABLES = ("system", "board", "result_field", "query_field",
              "param_value", "alias", "fts", "meta")


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write_meta(con, schema_path: Path):
    """写库身份信息（前轮终审指出的'meta无写入者'在此闭环）。"""
    con.execute("INSERT OR REPLACE INTO meta(k,v) VALUES('schema_version','6')")
    con.execute("INSERT OR REPLACE INTO meta(k,v) VALUES('built_at',?)",
                (time.strftime("%Y-%m-%dT%H:%M:%S+08:00"),))
    con.execute("INSERT OR REPLACE INTO meta(k,v) VALUES('schema_sha256',?)",
                (_sha256(schema_path),))
    con.commit()


def _self_check(con) -> list[str]:
    """空库自检：结构齐全 + 约束生效（用假数据测，测完删）。"""
    problems = []
    names = {r[0] for r in con.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")}
    # fts 的 shadow 表要排除，只看主表
    missing = [t for t in NEW_TABLES if t not in names]
    if missing:
        problems.append(f"缺表:{missing}")
    if con.execute("PRAGMA user_version").fetchone()[0] != 6:
        problems.append("user_version!=6")
    # 约束探针：插一个非法 is_dynamic 必须被拦
    try:
        con.execute("INSERT INTO system(id,name) VALUES('ai测试_s','测试')")
        con.execute("INSERT INTO board(id,system_id,name) VALUES('ai测试_b','ai测试_s','测试')")
        con.execute("""INSERT INTO result_field(system_id,board_id,name_zh,name_en,doc_path,exe_path,permission,is_dynamic)
                       VALUES('ai测试_s','ai测试_b','测试','ai测试_f','r','e','通用',999)""")
        con.commit()
        problems.append("CHECK失效:is_dynamic=999竟可插")
    except sqlite3.IntegrityError:
        pass
    finally:
        # 清理探针（无论成败）
        con.execute("DELETE FROM result_field WHERE name_en='ai测试_f'")
        con.execute("DELETE FROM board WHERE id='ai测试_b'")
        con.execute("DELETE FROM system WHERE id='ai测试_s'")
        con.commit()
    return problems


def build(force: bool = False):
    db = P.STRUCT_DB
    schema = P.STRUCT_SCHEMA
    if not schema.exists():
        return P.out_err("SCHEMA_MISSING", "DDL 不存在", schema=str(schema))
    if db.exists() and not force:
        return P.out_err("ALREADY_EXISTS", "库已存在", db=str(db), hint="加 --force 重建（会先备份）")
    if db.exists() and force:
        backup = db.with_suffix(".db.bak")
        import shutil
        shutil.copy2(db, backup)   # 先留回滚备份
        db.unlink()                # 再删旧库，避免 executescript 撞已存在的表
    db.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(db)
    con.executescript(schema.read_text(encoding="utf-8"))
    con.execute("PRAGMA foreign_keys=ON")
    _write_meta(con, schema)
    problems = _self_check(con)
    # 清掉自检可能留下的空探针计数，确保交付是真空库
    for t in NEW_TABLES:
        if t != "meta":
            con.execute(f"DELETE FROM {t}")
    con.execute("DELETE FROM sqlite_sequence")  # 清自检探针留下的自增计数，交付100%空库
    con.commit()
    meta = dict(con.execute("SELECT k,v FROM meta").fetchall())
    con.close()
    if problems:
        return P.out({"ok": False, "action": "build", "problems": problems}, code=4)
    return P.out({"ok": True, "action": "build", "db": str(db),
                  "tables": list(NEW_TABLES), "meta": meta})


def check():
    """真校验：结构齐全 + 版本 + DDL指纹 + 数据就绪 + 完整性；异常不崩。

    v7.2 起结构库随包分发为满库（54子功能字段全量入库），结构查询须有数据才能
    三级定位；故校验"关键表非空"而非"空库纯净"。--build 仅建空骨架，是开发期脚本。
    """
    db = P.STRUCT_DB
    schema = P.STRUCT_SCHEMA
    if not db.exists():
        return P.out_err("DB_MISSING", "结构库不存在", db=str(db))
    problems = []
    meta, counts = {}, {}
    try:
        con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
        # 完整性
        if con.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            problems.append("integrity_check失败")
        names = {r[0] for r in con.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")}
        missing = [t for t in NEW_TABLES if t not in names]
        if missing:
            problems.append(f"缺表:{missing}")
        else:
            meta = dict(con.execute("SELECT k,v FROM meta").fetchall())
            counts = {t: con.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in NEW_TABLES}
        con.close()
    except (sqlite3.DatabaseError, sqlite3.OperationalError) as e:
        return P.out_err("DB_CORRUPT", "结构库损坏或不可读", detail=str(e))
    if meta.get("schema_version") != "6":
        problems.append("schema_version!=6")
    # DDL 指纹比对（终审P1-2：原实现从不比对）
    if schema.exists():
        actual = hashlib.sha256(schema.read_bytes()).hexdigest()
        if meta.get("schema_sha256") != actual:
            problems.append("schema_sha256不符:DDL被改")
    # 数据就绪：v7.2 起随包满库，关键表须非空（结构查询依赖）；空库是 --build 骨架，不可用于检索
    required = ("system", "board", "result_field", "query_field", "alias", "fts")
    empty = [t for t in required if counts.get(t, 0) == 0]
    if empty:
        problems.append(f"关键表为空(结构查询不可用):{empty}")
    return P.out({"ok": not problems, "action": "check", "meta": meta,
                  "counts": counts, "problems": problems}, code=0 if not problems else 4)


def build_guard_index():
    """从契约执行器重建 eval 守门锚点（索引源.json），落到用户区。

    eval.py:483 读 <用户区>/data/index/索引源.json 做 ACTIONS 守恒。
    旧生产者已移出，此函数让新机制原生接管该职责（不碰冻结锚 eval.py）。
    """
    contract = paths.skill_root() / "task" / "数据查询" / "契约"
    scripts = contract / "scripts"
    docs, cards = [], []
    for exe in sorted(scripts.rglob("*执行器.py")):
        md = exe.stem.replace("执行器", "") + ".md"
        rel = exe.relative_to(contract).as_posix().replace("\\", "/")  # scripts/...
        doc_id = "d_" + exe.parent.name + exe.stem.replace("执行器", "")
        raw = exe.read_bytes()
        sha = "sha1:" + hashlib.sha1(raw).hexdigest()
        docs.append({"id": doc_id, "exe": rel, "exe_hash": sha, "md": "references/" + exe.parent.name + "/" + md})
        try:
            tree = ast.parse(raw.decode("utf-8"))
            acts = []
            for n in tree.body:
                if isinstance(n, ast.Assign) and any(
                        isinstance(t, ast.Name) and t.id == "ACTIONS" for t in n.targets):
                    try:
                        acts = list(ast.literal_eval(n.value).keys())
                    except Exception:
                        acts = []
                    break
        except Exception:
            acts = []
        for a in acts:
            cards.append({"doc": doc_id, "action": a, "name": a, "group": "", "cd_id": "", "nfield": 0})
    idx = {"schema": "guard-index-1", "format": "json", "generated_at": P.now_iso(),
           "generated_from": "契约/scripts/*执行器.py（建结构库.py --build-guard-index）",
           "docs": docs, "cards": cards}
    out = paths.index_source_file()
    out.parent.mkdir(parents=True, exist_ok=True)
    P.jdump(out, idx)
    return P.out({"ok": True, "action": "build-guard-index", "out": str(out),
                  "docs": len(docs), "cards": len(cards)})


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--build", action="store_true")
    g.add_argument("--check", action="store_true")
    g.add_argument("--build-guard-index", action="store_true",
                   help="从契约执行器重建 eval 守门锚点（用户区索引源.json）")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    if a.build:
        return build(a.force)
    elif a.build_guard_index:
        return build_guard_index()
    else:
        return check()


if __name__ == "__main__":
    sys.exit(main())
