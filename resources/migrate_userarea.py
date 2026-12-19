#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""一次性用户区迁移（migrate_v1）：os-data/query/cache → data/cache/_backup。

安全契约：
- 默认只打印计划（只读），显式 --execute 才写。
- 只复制不删除；目标已存在且内容不同 → 停止并报告，绝不覆盖。
- SQLite 三元组（.db / .db-wal / .db-shm）同进同出，禁止手工删 -wal/-shm。
- 快照是同盘副本，只防误操作，不防硬件故障。

用法：
  python resources/migrate_userarea.py                     # 只读计划
  python resources/migrate_userarea.py --execute          # 执行迁移
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from resources import paths  # noqa: E402

VERSION = "migrate_v1"
LEGACY_BACKUPS = ("v42", "v423", "v424", "v4.2", "v4.2.3", "v4.2.4")
DB_NAME = "索引.db"
DB_TRIPLET = (DB_NAME, DB_NAME + "-wal", DB_NAME + "-shm")
ORPHANS = ("bench.db-wal", "bench.db-shm")


# ---------- 基础工具 ----------

def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def manifest(root: Path) -> dict[str, str]:
    """目录下所有文件的 sha256 清单（排除 _backup，防递归）。"""
    out: dict[str, str] = {}
    if not root.exists():
        return out
    for p in sorted(root.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(root).as_posix()
        if rel.split("/")[0] == "_backup":
            continue
        out[rel] = sha256_file(p)
    return out


def jlist(p: Path) -> list:
    try:
        v = json.loads(p.read_text(encoding="utf-8"))
        return v if isinstance(v, list) else []
    except Exception:
        return []


def unit_count(inbox: Path) -> int:
    """inbox 内所有可描述单元数（feedback/archive 不计）。"""
    if not inbox.exists():
        return 0
    n = 0
    for p in sorted(inbox.glob("*.json")):
        if "archive" in p.name:
            continue
        n += len(jlist(p))
    return n


def db_stats(db: Path) -> dict:
    """只读打开，返回 quick_check 与各表行数；禁止手工删 -wal/-shm。"""
    if not db.exists():
        return {"exists": False}
    try:
        uri = "file:" + str(db).replace("\\", "/") + "?mode=ro"
        con = sqlite3.connect(uri, uri=True, timeout=5)
        try:
            check = con.execute("PRAGMA quick_check").fetchone()[0]
            tables = [r[0] for r in con.execute(
                "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
            counts = {}
            for t in tables:
                try:
                    counts[t] = con.execute(f'SELECT count(*) FROM "{t}"').fetchone()[0]
                except Exception:
                    counts[t] = -1
            return {"exists": True, "quick_check": check, "counts": counts}
        finally:
            con.close()
    except Exception as e:
        return {"exists": True, "error": str(e)[:200]}


def legacy_home(explicit: str | None) -> Path:
    """复刻旧 L3 根解析（无跨平台分支）：override 优先，否则 LOCALAPPDATA。"""
    if explicit and explicit.strip():
        p = Path(explicit.strip()).expanduser()
        if not p.is_absolute():
            raise RuntimeError(f"--legacy-home 必须是绝对路径：{explicit!r}")
        return p
    raw = os.environ.get(paths.ENV_OVERRIDE)
    if raw and raw.strip():
        p = Path(raw.strip()).expanduser()
        if not p.is_absolute():
            raise RuntimeError(f"{paths.ENV_OVERRIDE} 为相对路径，请显式传 --legacy-home 绝对路径")
        return p
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    return Path(base).expanduser() / paths.APP_NAME


def legacy_query_home(explicit: str | None, l3: Path) -> Path:
    """复刻旧 L2 根解析：darwin 用 Application Support，其他平台与 L3 同根。"""
    if explicit and explicit.strip():
        p = Path(explicit.strip()).expanduser()
        if not p.is_absolute():
            raise RuntimeError(f"--legacy-query-home 必须是绝对路径：{explicit!r}")
        return p
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / paths.APP_NAME
    return l3


# ---------- 计划 ----------

def build_plan(old3: Path, old2: Path, new_home: Path) -> dict:
    src_inbox = old3 / "os-data" / "inbox"
    src_query = old2 / "query"
    src_cache_idx = old3 / "os-data" / "cache" / "index.json"
    dst_inbox = paths.knowledge_dir()
    dst_index = paths.index_dir()
    dst_cache = paths.cache_dir() / "index.json"

    files: list[dict] = []
    if src_inbox.exists():
        for p in sorted(src_inbox.glob("*.json")):
            if "archive" in p.name:
                continue  # 归档单独合并
            files.append({"src": str(p), "dst": str(dst_inbox / p.name),
                          "kind": "unit", "sha": sha256_file(p)})
    if src_query.exists():
        for name in DB_TRIPLET:
            p = src_query / name
            if p.exists():
                files.append({"src": str(p), "dst": str(dst_index / name),
                              "kind": "db_triplet", "sha": sha256_file(p)})
        for p in sorted(src_query.iterdir()):
            # bench 无主库伴随文件不进正常索引区，只作为孤儿留证到快照
            if p.is_file() and p.name not in DB_TRIPLET and p.name not in ORPHANS:
                files.append({"src": str(p), "dst": str(dst_index / p.name),
                              "kind": "index_file", "sha": sha256_file(p)})
    if src_cache_idx.exists():
        files.append({"src": str(src_cache_idx), "dst": str(dst_cache),
                      "kind": "cache", "sha": sha256_file(src_cache_idx)})

    backups = []
    for name in LEGACY_BACKUPS:
        d = old3 / name
        if d.is_dir():
            backups.append({"src": str(d), "dst": str(paths.backup_dir() / "legacy" / name)})

    conflicts = []
    for f in files:
        dst = Path(f["dst"])
        if dst.exists():
            same = dst.is_file() and sha256_file(dst) == f["sha"]
            f["status"] = "already_same" if same else "conflict"
            if not same:
                conflicts.append(f["dst"])
        else:
            f["status"] = "to_copy"

    archives = [str(p) for p in (src_inbox / "archive.json",
                                 src_inbox / "distilled_archive.json") if p.exists()]

    return {
        "version": VERSION,
        "legacy_home": str(old3), "legacy_query_home": str(old2), "new_home": str(new_home),
        "snapshot": str(paths.backup_dir() / VERSION),
        "files": files,
        "archives": archives,
        "backups": backups,
        "orphan_candidates": [str(p) for p in (
            old2 / "query" / n for n in ORPHANS) if p.exists()],
        "bench_main_exists": (old2 / "query" / "bench.db").exists(),
        "conflicts": conflicts,
        "counts": {"src_units": unit_count(src_inbox),
                   "src_db_rows": db_stats(src_query / DB_NAME)},
        "can_execute": not conflicts,
    }


# ---------- 执行 ----------

def _copy_files(files: list[dict]) -> dict:
    copied = skipped = 0
    for f in files:
        src, dst = Path(f["src"]), Path(f["dst"])
        if dst.exists():
            if sha256_file(dst) == f["sha"]:
                skipped += 1
                continue
            raise RuntimeError(f"目标已存在且内容不同，拒绝覆盖：{dst}")
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        copied += 1
    return {"copied": copied, "skipped": skipped}


def _merge_archives(sources: list[str], dst: Path) -> int:
    """按 id 合并；同 id 保留先到者并用后来者补空缺字段，不丢条目/字段。"""
    merged: dict[str, dict] = {}
    order: list[str] = []
    all_sources = ([str(dst)] if dst.exists() else []) + sources
    for s in all_sources:
        for a in jlist(Path(s)):
            if not isinstance(a, dict) or not a.get("id"):
                continue
            aid = str(a["id"])
            if aid not in merged:
                merged[aid] = dict(a)
                order.append(aid)
            else:
                for k, v in a.items():
                    merged[aid].setdefault(k, v)
    if not merged:
        return 0
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(json.dumps([merged[i] for i in order], ensure_ascii=False, indent=1),
                   encoding="utf-8")
    return len(merged)


def _verify(plan: dict) -> dict:
    files_ok = all(Path(f["dst"]).exists() and
                   sha256_file(Path(f["dst"])) == f["sha"]
                   for f in plan["files"])
    units = unit_count(Path(plan["legacy_home"]) / "os-data" / "inbox")
    got_units = unit_count(paths.knowledge_dir())
    src_db = db_stats(Path(plan["legacy_query_home"]) / "query" / DB_NAME)
    got_db = db_stats(paths.index_dir() / DB_NAME)
    db_ok = (src_db.get("quick_check") == got_db.get("quick_check") == "ok"
             and src_db.get("counts") == got_db.get("counts"))
    triplets = [n for n in DB_TRIPLET
                if (Path(plan["legacy_query_home"]) / "query" / n).exists()]
    triplet_ok = all((paths.index_dir() / n).exists() for n in triplets)
    return {"files_sha_ok": files_ok, "units_src": units, "units_dst": got_units,
            "units_ok": units == got_units, "db_src": src_db, "db_dst": got_db,
            "db_ok": db_ok, "db_triplet_ok": triplet_ok,
            "ok": files_ok and units == got_units and db_ok and triplet_ok}


def _restore_drill(snapshot: Path) -> dict:
    """从快照恢复到临时目录并读回，验证快照可用（不是完整灾备）。"""
    if not snapshot.exists():
        return {"ok": False, "error": "快照不存在"}
    tmp = Path(tempfile.mkdtemp(prefix="migrate-restore-"))
    try:
        dst = tmp / "restored"
        shutil.copytree(snapshot / "legacy", dst, dirs_exist_ok=True)
        q = snapshot / "legacy_query"
        if q.exists():
            shutil.copytree(q, tmp / "restored_query", dirs_exist_ok=True)
        inbox = dst / "os-data" / "inbox"
        n = unit_count(inbox)
        db = db_stats(tmp / "restored_query" / DB_NAME)
        if not db["exists"]:
            db = db_stats(dst / "query" / DB_NAME)
        return {"ok": n > 0 and db.get("quick_check") == "ok",
                "units": n, "db": db, "restored_to": str(dst)}
    except Exception as e:
        return {"ok": False, "error": str(e)[:200]}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def execute(plan: dict) -> dict:
    if not plan["can_execute"]:
        return {"ok": False, "error": "存在冲突目标，拒绝执行", "conflicts": plan["conflicts"]}

    new_home = Path(plan["new_home"])
    snap_root = paths.backup_dir() / VERSION
    snap_root.mkdir(parents=True, exist_ok=True)
    # 快照：只复制用户区已有内容，排除 _backup 自身，防递归。
    old3, old2 = Path(plan["legacy_home"]), Path(plan["legacy_query_home"])
    if old3.exists():
        shutil.copytree(old3, snap_root / "legacy", dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns("_backup"))
    if old2.exists() and old2.resolve() != old3.resolve():
        shutil.copytree(old2, snap_root / "legacy_query", dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns("_backup"))
    (snap_root / "SHA256SUMS.json").write_text(
        json.dumps(manifest(snap_root), ensure_ascii=False, indent=1), encoding="utf-8")
    (snap_root / "PLAN.json").write_text(
        json.dumps(plan, ensure_ascii=False, indent=1), encoding="utf-8")

    copied = _copy_files(plan["files"])
    merged = _merge_archives(plan["archives"], paths.archive_file())
    moved = 0
    for b in plan["backups"]:
        src, dst = Path(b["src"]), Path(b["dst"])
        if not src.exists() or dst.exists():
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(src, dst)
        moved += 1
    # bench 残留：只复制到 orphan 目录留证，绝不删除源文件。
    orphaned = []
    p = paths.backup_dir() / VERSION / "orphan"
    for s in plan["orphan_candidates"]:
        src = Path(s)
        if not src.exists():
            continue
        p.mkdir(parents=True, exist_ok=True)
        dst = p / src.name
        if not dst.exists():
            shutil.copy2(src, dst)
        orphaned.append(str(dst))

    verify = _verify(plan)
    drill = _restore_drill(snap_root)
    return {"ok": verify["ok"] and drill["ok"], "version": VERSION,
            "copied": copied, "archives_merged": merged, "legacy_backups": moved,
            "orphan_copied": orphaned, "verify": verify, "restore_drill": drill,
            "snapshot": str(snap_root), "note": "原目录未删除，人工确认后再清理"}


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="用户区一次性迁移（只读计划 / --execute 执行）")
    ap.add_argument("--legacy-home", default=None, help="旧 L3 根绝对路径（默认自动解析）")
    ap.add_argument("--legacy-query-home", default=None, help="旧 L2 根绝对路径（默认自动解析）")
    ap.add_argument("--execute", action="store_true", help="实际写入（默认只读计划）")
    a = ap.parse_args()

    try:
        old3 = legacy_home(a.legacy_home)
        old2 = legacy_query_home(a.legacy_query_home, old3)
        new_home = paths.user_home()
        plan = build_plan(old3, old2, new_home)
    except Exception as e:
        print(json.dumps({"ok": False, "error": str(e)}, ensure_ascii=False, indent=1))
        return 2

    if not a.execute:
        print(json.dumps({"mode": "plan", **plan}, ensure_ascii=False, indent=1))
        return 0
    result = execute(plan)
    print(json.dumps({"mode": "execute", **result}, ensure_ascii=False, indent=1))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
