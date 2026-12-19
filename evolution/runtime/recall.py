#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v4 统一召回引擎：BM25 + 来源权重 + 使用频率 + 衰减 + 真缓存 + evidence。

- 全代码库唯一检索实现（memos_client.query/recall 都委托到这里）
- 纯 Python 标准库，零依赖
- 索引缓存：cache/index.json（资产 hash 校验，自动失效）
- 未命中返回 evidence（corpus_missing / query_mismatch），不下武断结论
"""
from __future__ import annotations
import hashlib
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core import tokenize, unit_id, build_df, bm25_score
from resources import paths

SOURCE_WEIGHT = {"session": 1.3, "feedback": 1.3,
                 "pool": 1.1, "builtin": 1.0,
                 # P0 加固：harvested 是未走 ingest 的原文碎片，质量低于权威单元，
                 # 权重必须低于 builtin，否则兜底碎片会压制正式契约单元（污染正反馈）。
                 "harvested": 0.7}
# 文档侧结构先验：带 executor_path/action 的单元是"可执行取数答案"，
# 加权它等于补上"这是取数请求"的证据，无需查询侧停用词/同义词表。
# 权重经语料标定：低权重会使关键问句 top1 错；
# 不同语料状态的权重需求不同，取当前标定下限。
EXECUTOR_PRIOR = 1.4
DECAY_DAYS = 30
STALE_DAYS = 90
STALE_FACTOR = 0.1            # 退役降权
REVIEW_FACTOR = 0.5           # 连续 reject 降权


# ---------- 归档 / 单元加载 ----------

def is_archived(unit: dict) -> bool:
    o = unit.get("others") or {}
    return o.get("status") == "archived" or bool(o.get("superseded_by"))


def is_duplicate(unit: dict) -> bool:
    return bool((unit.get("others") or {}).get("duplicate_of"))


def _archived_ids() -> set[str]:
    """统一读单一归档文件 archive.json（correct/distill 两个合法写者）。"""
    p = paths.archive_file()
    if not p.exists():
        return set()
    try:
        return {a["id"] for a in json.loads(p.read_text(encoding="utf-8"))
                if isinstance(a, dict) and a.get("id")}
    except Exception:
        return set()


def load_units(*, include_duplicates: bool = False) -> list[dict]:
    """加载所有来源单元（统一结构，source 区分），带归档/重复过滤。"""
    archived = _archived_ids()
    units: list[dict] = []
    seen: set[str] = set()
    root = paths.knowledge_dir()
    if not root.exists():
        return units
    for f in sorted(root.rglob("*.json")):
        if "archive" in f.name or f.name == "feedback.jsonl":
            continue
        try:
            raw = json.loads(f.read_text(encoding="utf-8"))
            if not isinstance(raw, list):
                continue
            for u in raw:
                if is_archived(u):
                    continue
                if is_duplicate(u) and not include_duplicates:
                    continue
                uid = u.get("id") or unit_id(u)
                if uid in archived or uid in seen:
                    continue
                seen.add(uid)
                units.append(u)
        except Exception:
            continue
    return units


def _text_of(u: dict) -> str:
    parts = [u.get("description", "")]
    t = u.get("trigger", [])
    parts.extend(t if isinstance(t, list) else [t])
    parts.extend(str(x) for x in (u.get("tags") or []))
    return " ".join(str(p) for p in parts)


def _age_days(ts: str) -> float:
    try:
        d = datetime.fromisoformat(ts.replace("Z", "+00:00"))
        return max(0.0, (datetime.now(timezone.utc) - d).days)
    except Exception:
        return 0.0


# ---------- 真索引缓存 ----------

def _assets_version() -> str:
    """inbox 资产 hash + 索引代码指纹 → version。

    归档文件必须纳入：correct/distill 改归档后，被归档单元要立刻退出召回。
    代码指纹（A1 治理）必须纳入：core.tokenize / recall._text_of / 权重链一变，
    缓存里的 docs/df 就过期；旧实现只 hash 资产，改分词后静默沿用旧 token。
    """
    h = hashlib.sha1()
    root = paths.data_dir()
    if root.exists():
        for f in sorted(root.rglob("*.json")) + sorted(root.rglob("*.jsonl")):
            if f.is_dir():
                continue
            logical = f.relative_to(root).as_posix()   # 全量逻辑名做 hash：重名不同目录不撞
            try:
                st = f.stat()
                h.update(f"{logical}|{st.st_size}|{st.st_mtime_ns};".encode())
            except Exception:
                pass
    # A1：影响索引内容的代码文件按内容 hash（不是 mtime，避免无意义重建）。
    here = Path(__file__).resolve().parent
    for code in (here / "core.py", here / "recall.py"):
        try:
            h.update(b"|code|" + code.read_bytes())
        except Exception:
            pass
    return h.hexdigest()[:16]


def _load_index() -> dict:
    """构建或命中完整缓存：{units, docs, df, avgdl}。

    完整缓存（含 units + docs）一次读盘省掉 load+tokenize+df 三步——
    缓存命中后打分开销显著下降。
    version 校验覆盖全部 inbox json（含归档），资产变更即失效。
    """
    version = _assets_version()
    index_cache = paths.index_cache_file()
    try:
        c = json.loads(index_cache.read_text(encoding="utf-8"))
        if (c.get("version") == version and "units" in c and "docs" in c
                and len(c["units"]) == len(c["docs"])):
            return {"units": c["units"], "docs": c["docs"],
                    "df": c["df"], "avgdl": c["avgdl"]}
    except Exception:
        pass
    units = load_units()
    docs = [tokenize(_text_of(u)) for u in units]
    df, avgdl = build_df(docs)
    try:
        index_cache.parent.mkdir(parents=True, exist_ok=True)   # 写入时才建，import 无副作用
        index_cache.write_text(json.dumps({
            "version": version, "units": units, "docs": docs,
            "df": df, "avgdl": avgdl,
            "built_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }, ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass
    return {"units": units, "docs": docs, "df": df, "avgdl": avgdl}


# ---------- 现场现取（空框架兜底）----------

def _harvest(query: str, top_k: int) -> list[dict]:
    """空语料兜底：现场扫契约原文给候选。纯只读——不写盘、不污染正式语料。"""
    skill = Path(__file__).resolve().parents[2]
    refs = skill / "task" / "数据查询" / "契约" / "references"
    if not refs.exists():
        return []
    # P0 加固：质量门槛——过滤导航箭头、代码片段、裸 URL、纯注释等低质碎片。
    # 旧实现输出含导航提示、代码片段与裸 URL，已清理。
    import re as _re
    _bad = (_re.compile(r"^(→|<-|->|▶|▼|点击查看|详见)"),
            _re.compile(r"\b(def |import |row\.get\(|dict\(|self\.|=)"),
            _re.compile(r"https?://\S+"),
            _re.compile(r"^(注|备注|说明)[:：]"))
    corpus = []
    for f in sorted(refs.rglob("*.md")):
        board = f.parent.name
        for line in f.read_text(encoding="utf-8", errors="ignore").split("\n"):
            s = line.strip()
            if len(s) < 12 or len(s) > 300 or s.startswith(("#", "---", "```", "|")):
                continue
            if any(p.search(s) for p in _bad):
                continue
            corpus.append({"text": s, "description": s[:300], "board": board})
    if not corpus:
        return []
    docs = [tokenize(c["text"]) for c in corpus]
    qt = tokenize(query)
    df, avgdl = build_df(docs)
    scored = [(bm25_score(d, qt, df, len(docs), avgdl), i)
              for i, d in enumerate(docs)]
    scored = [(s, i) for s, i in scored if s > 0]
    scored.sort(reverse=True)
    out, seen = [], set()
    for _, i in scored:
        c = corpus[i]
        if c["board"] in seen:
            continue
        seen.add(c["board"])
        # harvest 是契约原文碎片，未走 ingest 打分链：score 不可与 BM25 分值直接比较。
        # unit_id 按 ingest.normalize 的 description+trigger 规则预计算，保证非空且与落盘一致。
        hid = unit_id({"description": c["description"],
                       "trigger": [c["description"][:60]]})
        out.append({"score": None, "score_semantic": "raw_bm25_not_comparable",
                    "source": "harvested", "hit_type": "harvested_fragment",
                    "answer": c["description"], "payload": c["description"][:400],
                    "execute": None, "unit_id": hid, "pool_id": None,
                    "use_count": 0, "kind": "harvested", "evidence": None,
                    # §6 输出契约：harvest 碎片无导航文档，read_path 为 None 但字段存在。
                    "read_path": None, "reason": "harvested:fragment"})
        if len(out) >= top_k:
            break
    # P0 加固：移除隐式写盘。旧实现在只读召回里 import ingest 写 harvested_units.json，
    # 且 except:pass 吞异常；碎片一旦写入永久参与召回（权重1.2>builtin），形成污染正反馈。
    # 现在 harvest 仅作一次性只读兜底，候选靠 score_semantic 标注为不可比，不进语料层。
    return out


# ---------- evidence（未命中给证据，不下结论）----------

def _evidence(query: str, units: list[dict], df: dict) -> dict:
    """未命中证据（A4 治理）：给 agent 可换问法的线索，不下武断结论。"""
    qt = tokenize(query)
    if not qt:
        # A4：空 query 单独判定，不误报 corpus_missing。
        return {"verdict": "empty_query", "missing_terms": [], "present_terms": [],
                "related_terms": [], "corpus_size": len(units)}
    present = [t for t in qt if t in df]
    missing = [t for t in qt if t not in df]
    if not present:
        verdict = "corpus_missing"     # 库里根本没有这些词
    elif len(missing) > len(present):
        verdict = "query_mismatch"     # 部分词有，可能是问法/拆词问题
    else:
        verdict = "low_relevance"
    # A4：related_terms 排除查询自身的完整 token（避免回显）。
    # 中文 bigram 下"前2/后2字"比较退化为精确相等，纯包含关系又因 df 多是
    # 长度2的 bigram 而恒空——改用"共享单字"作关联信号：两个 bigram 共享
    # 一个字即视为相关（如"欠款"↔"欠款额"、"客户"↔"客户名"），并按 df 排序。
    qset = set(qt)
    qchars = {c for c in "".join(qt) if not c.isascii()}
    related = sorted(
        [t for t in df if t not in qset and len(t) >= 2
         and t.isascii() == False  # ASCII 词（detail/pool/inject）非中文近义线索
         and (set(t) & qchars)],
        key=lambda t: -df[t])[:5]
    return {"verdict": verdict, "missing_terms": missing,
            "present_terms": present, "related_terms": related,
            "corpus_size": len(units)}


# ---------- 主检索 ----------

def search(query: str, top_k: int = 5, *, min_score: float = 0.0,
           dedup: bool = True) -> list[dict]:
    """统一召回：BM25 × 来源权重 × 使用频率 × 衰减 × 退役/纠错降权。"""
    qt = tokenize(query)
    if not qt:
        return []
    index = _load_index()
    units = index["units"]
    if not units:
        return _harvest(query, top_k)

    docs, df, avgdl, n = index["docs"], index["df"], index["avgdl"], len(units)
    if not n:
        return []

    scored = []
    for i, u in enumerate(units):
        o = u.get("others") or {}
        src = o.get("source", "builtin")
        w = SOURCE_WEIGHT.get(src, 1.0)
        # 文档侧结构先验：可执行取数单元优先（取数意图证据）
        if o.get("executor_path") or o.get("action"):
            w *= EXECUTOR_PRIOR
        uses = int(o.get("use_count") or 0)
        w *= 1 + min(uses, 10) * 0.05
        age = _age_days(o.get("ingested_at") or o.get("created_at") or "")
        if age > DECAY_DAYS:
            w *= 0.8
        if age > STALE_DAYS and uses == 0:
            w *= STALE_FACTOR                      # 退役
        if int(o.get("misses") or 0) >= 2:
            w *= REVIEW_FACTOR                     # 漂移/待复核
        if o.get("drift_suspected"):
            w *= REVIEW_FACTOR
        s = bm25_score(docs[i], qt, df, n, avgdl, w=w)
        if s > 0 and s >= min_score:
            scored.append((s, i))

    scored.sort(reverse=True)
    out, seen_keys = [], set()
    for s, i in scored:
        u = units[i]
        o = u.get("others") or {}
        # v4.2 修复：命中元数据必须逐条取自当前单元。
        # 命中元数据逐条取自当前单元，来源与计数按实际透传，避免误标。
        # 旧实现复用打分循环的 src/uses 会导致全部 hit 的来源与计数相同。
        hit_src = o.get("source", "builtin")
        hit_uses = int(o.get("use_count") or 0)
        # P0 加固：一个执行器可承载多个 action（如 scm_b 20+、pms_h1 38），
        # 旧键 executor_path or path or unit_id 会把同路径不同 action 的单元静默吞掉。
        # 改为复合键 (path, action)；无 action 的执行器单元退化为 path，文档单元用 unit_id。
        _ep = o.get("executor_path") or o.get("path")
        _ac = o.get("action")
        key = (_ep, _ac) if _ep else unit_id(u)
        if dedup and key in seen_keys:
            continue
        seen_keys.add(key)
        out.append({
            "score": round(s, 3),
            "source": hit_src,
            "answer": (u.get("description") or "")[:400],
            "payload": str(u.get("payload") or "")[:400],
            "execute": {
                "path": o.get("executor_path") or o.get("path"),
                "action": o.get("action"),
                "params_hint": o.get("params_hint"),
                "permission": o.get("permission_hint"),
            } if (o.get("executor_path") or o.get("action")) else None,
            # 导航类单元（如扩展资源 app.md）无执行器，命中后给可读全文路径。
            # 仅对有 path 且非执行器单元填充，保持与 execute 语义不混淆。
            # A6：path 统一 as_posix，消除 Windows 反斜杠与 execute.path 风格不一致。
            "read_path": ("task/" + Path(str(o["path"]).lstrip("/")).as_posix())
                         if (o.get("path") and not o.get("executor_path")) else None,
            "unit_id": unit_id(u),
            "pool_id": o.get("pool_id"),   # pool 来源单元回池核验用；builtin 为 None
            "use_count": hit_uses,
            "kind": o.get("kind"),
            # §6 输出契约：命中理由（单元类别 + 命中来源），供 agent 判断如何消费。
            "reason": f"{o.get('kind') or 'unit'}:{hit_src}",
            "evidence": None,
        })
        if len(out) >= top_k:
            break
    return out


def search_with_evidence(query: str, top_k: int = 5, *, min_score: float = 0.0) -> dict:
    """CLI 用法：返回 hits + 未命中 evidence。"""
    hits = search(query, top_k, min_score=min_score)
    if hits:
        return {"hits": hits, "count": len(hits), "evidence": None}
    index = _load_index()
    units = index["units"]
    if not units:
        fresh = _harvest(query, top_k)
        # A4 修正：复用 _evidence，空 query 得 empty_query、其它得 corpus_missing，
        # 不再硬编码 verdict（旧实现空 query+空语料误报 corpus_missing）。
        return {"hits": fresh, "count": len(fresh),
                "evidence": None if fresh else _evidence(query, units, {})}
    ev = _evidence(query, units, index["df"])
    return {"hits": [], "count": 0, "evidence": ev}


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="统一召回引擎")
    ap.add_argument("query")
    ap.add_argument("--top-k", type=int, default=5)
    ap.add_argument("--min-score", type=float, default=0.0)
    ap.add_argument("--evidence", action="store_true", help="未命中时输出 evidence")
    a = ap.parse_args()
    t0 = time.perf_counter()
    res = search_with_evidence(a.query, a.top_k, min_score=a.min_score) if a.evidence else {
        "hits": search(a.query, a.top_k, min_score=a.min_score)}
    res["latency_ms"] = int((time.perf_counter() - t0) * 1000)
    res["engine"] = "v4-unified"
    print(json.dumps(res, ensure_ascii=False, indent=1))
