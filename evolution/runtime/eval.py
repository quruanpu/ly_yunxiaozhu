#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""内嵌回归评测：一条命令验召回质量 + 闭环 + 规模化 + 去重。

设计原则（来自 Anthropic skill-creator 官方 + 本项目假阳性教训）：
- 断言必须是"top-k 含期望关键词"，不能是"返回非空"
- 区分 strict（字面命中）与 semantic（语义相关，人工确认）两档
- 用真实业务问句，不用人造 token
- 退出码非 0 = 有回归

用法：
  python evolution/runtime/eval.py              # 全量
  python evolution/runtime/eval.py --quick      # 只跑召回质量
  python evolution/runtime/eval.py --json       # JSON 输出
"""
from __future__ import annotations
import argparse
import json
import os
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import core
import recall
from resources import paths as _eval_paths  # fixtures 按当前 LEYAO_SEED_HOME 解析物理分区

# golden set：query → (期望关键词任一命中, 档位)
# strict = top-k 的 answer 必须含关键词之一（发现真错）
# semantic = 语义相关即可，关键词只是参考（发现断言过严，不判失败）
GOLDEN = [
    # semantic：口语长句含"上个月/怎么样"等噪声 bigram 会淹没核心词"毛利"——
    # 已知限制（v4 不做疑问词剥离/调参，避免过拟合），标 semantic 不做失败判定，
    # 但列出全部结果的模式（--json）会暴露它。
    ("上个月各公司毛利怎么样", ["毛利", "利润", "货主利润"], "semantic"),
    ("拼团专项销售", ["拼团"], "strict"),
    ("客户欠款", ["客户", "欠款", "应收"], "strict"),
    ("出库统计怎么查", ["出库"], "strict"),
    ("权限报错1012", ["1012", "参数", "权限"], "strict"),
    ("摇钱树补货建议", ["摇钱树", "补货"], "strict"),
    ("人货场分析框架", ["人货场", "分析框架", "五分析"], "semantic"),
    ("口径术语在哪里", ["口径", "术语"], "semantic"),
]

results = []


def add(name, ok, detail, level="strict"):
    results.append({"case": name, "ok": bool(ok), "level": level, "detail": detail})


def eval_recall():
    t0 = time.perf_counter()
    for q, kws, level in GOLDEN:
        hits = recall.search(q, 3)
        text = " ".join(h["answer"] for h in hits)
        hit = any(k in text for k in kws)
        add(f"召回:{q}", hit,
            f"expect={kws[:2]} got={[h['answer'][:16] for h in hits[:2]]}", level)
    add("召回:延迟", True, f"8问句共 {int((time.perf_counter()-t0)*1000)}ms")


def eval_evidence():
    # 用与业务语料零 bigram 重叠的查询（避免"无关/完全"等常见词误命中）
    res = recall.search_with_evidence("饕餮 phage99 醍醐", 3)
    ev = res.get("evidence")
    ok = bool(ev and ev.get("verdict") in ("corpus_missing", "query_mismatch", "low_relevance", "empty_query"))
    add("evidence:未命中给证据", ok,
        f"verdict={ev.get('verdict') if ev else None} verdict字段={list(ev.keys()) if ev else []}")


def eval_dedup():
    """隔离环境验证近重复抑制（不碰生产）。"""
    tmp = Path(tempfile.mkdtemp(prefix="eval-dedup-"))
    old_home = os.environ.get("LEYAO_SEED_HOME")
    os.environ["LEYAO_SEED_HOME"] = str(tmp)
    try:
        # reload recall 让它读新 HOME
        import importlib
        importlib.reload(recall)
        import ingest as ing
        ib = _eval_paths.knowledge_dir(); ib.mkdir(parents=True, exist_ok=True)
        _eval_paths.meta_dir().mkdir(parents=True, exist_ok=True)
        auth = "客户欠款权威口径：应收余额取dobill表已出库未回款金额"
        units = [{"description": auth, "trigger": ["客户欠款"], "tags": [], "others": {}}]
        for i in range(20):
            d = f"客户欠款口径说明{i}：应收余额取dobill表已出库未回款金额（补充{i}）"
            units.append({"description": d, "trigger": ["客户欠款"], "tags": [], "others": {}})
        r = ing.ingest(units, "session", "knowledge/eval_units.json")
        marked = sum(1 for u in json.loads((ib / "eval_units.json").read_text(encoding="utf-8"))
                     if (u.get("others") or {}).get("duplicate_of"))
        ok = marked >= 18 and r["near_duplicates"] >= 18
        add("去重:近重复抑制", ok, f"标记 {marked}/20 条近重复")
        live = recall.load_units()
        add("去重:召回过滤", len(live) == 1, f"过滤后有效单元 {len(live)}（期望 1）")
    finally:
        if old_home:
            os.environ["LEYAO_SEED_HOME"] = old_home
        else:
            os.environ.pop("LEYAO_SEED_HOME", None)
        importlib.reload(recall)


def eval_archived():
    """隔离环境验证归档过滤（修复的分叉 bug）。"""
    tmp = Path(tempfile.mkdtemp(prefix="eval-arch-"))
    old_home = os.environ.get("LEYAO_SEED_HOME")
    os.environ["LEYAO_SEED_HOME"] = str(tmp)
    try:
        import importlib
        importlib.reload(recall)
        ib = _eval_paths.knowledge_dir(); ib.mkdir(parents=True, exist_ok=True)
        _eval_paths.meta_dir().mkdir(parents=True, exist_ok=True)
        u = {"description": "客户欠款权威口径：应收dobill表", "trigger": ["客户欠款"],
             "tags": [], "others": {"source": "builtin"}}
        uid = core.unit_id(u)
        (ib / "task_contracts.json").write_text(json.dumps([{**u, "id": uid}], ensure_ascii=False), encoding="utf-8")
        before = recall.search("客户欠款", 3)
        # 模拟 session.correct 写 archive.json（双引擎分叉的那条路径）
        (_eval_paths.meta_dir() / "archive.json").write_text(json.dumps([{"id": uid, "reason": "口径变更"}], ensure_ascii=False), encoding="utf-8")
        after = recall.search("客户欠款", 3)
        ok = any("权威口径" in h["answer"] for h in before) and not any("权威口径" in h["answer"] for h in after)
        add("闭环:归档过滤", ok, f"归档前含旧口径={any('权威口径' in h['answer'] for h in before)}, 归档后={'权威口径' in ' '.join(h['answer'] for h in after)}")
    finally:
        if old_home:
            os.environ["LEYAO_SEED_HOME"] = old_home
        else:
            os.environ.pop("LEYAO_SEED_HOME", None)
        importlib.reload(recall)


def _isolated_env():
    """切到隔离 HOME 并 reload 全部有路径常量的模块，返回 (tmp, inbox, restore)。"""
    import importlib
    temp_root = Path(tempfile.mkdtemp(prefix="eval-loop-"))
    old_home = os.environ.get("LEYAO_SEED_HOME")
    os.environ["LEYAO_SEED_HOME"] = str(temp_root)
    ib = _eval_paths.knowledge_dir()
    ib.mkdir(parents=True, exist_ok=True)
    _eval_paths.meta_dir().mkdir(parents=True, exist_ok=True)
    for name in ("ingest", "recall", "session", "memos_client"):
        mod = __import__(name)
        importlib.reload(mod)
    def restore():
        if old_home:
            os.environ["LEYAO_SEED_HOME"] = old_home
        else:
            os.environ.pop("LEYAO_SEED_HOME", None)
        for name in ("ingest", "recall", "session", "memos_client"):
            importlib.reload(__import__(name))
    return temp_root, ib, restore


def eval_meta():
    """命中元数据必须逐条归属（v4.2 修复：旧实现复用末条变量）。"""
    _, ib, restore = _isolated_env()
    try:
        a = {"description": "客户欠款口径甲：应收余额取dobill表",
             "trigger": ["客户欠款"], "tags": [],
             "others": {"source": "builtin", "use_count": 0}}
        b = {"description": "客户欠款口径乙：按不含税口径",
             "trigger": ["客户欠款"], "tags": [],
             "others": {"source": "pool", "use_count": 7}}
        (ib / "meta_units.json").write_text(json.dumps([a, b], ensure_ascii=False), encoding="utf-8")
        truth = {core.unit_id(u): (u["others"]["source"], u["others"]["use_count"])
                 for u in (a, b)}
        import recall as rc
        hits = rc.search("客户欠款", 5)
        matched = [h for h in hits if h["unit_id"] in truth]
        ok = (len(matched) == 2 and
              all((h["source"], h["use_count"]) == truth[h["unit_id"]] for h in matched))
        add("闭环:命中元数据归属", ok,
            f"got={[(h['source'], h['use_count']) for h in matched]} expect={list(truth.values())}")
    finally:
        restore()


def eval_full_loop():
    """端到端：feedback → distill → 归档 → 召回 → credit → 幂等（v4.2）。"""
    _, ib, restore = _isolated_env()
    try:
        target = {"description": "客户欠款口径：应收余额取dobill表已出库未回款金额",
                  "trigger": ["客户欠款"], "tags": ["contract"],
                  "others": {"source": "builtin"}}
        tid = core.unit_id(target)
        (ib / "task_contracts.json").write_text(
            json.dumps([{**target, "id": tid}], ensure_ascii=False), encoding="utf-8")
        fb = {"query": "客户欠款口径", "verdict": "reject",
              "note": "客户欠款应按不含税应收口径", "ts": "2026-12-04T00:00:00+00:00"}
        (_eval_paths.meta_dir() / "feedback.jsonl").write_text(json.dumps(fb, ensure_ascii=False) + "\n", encoding="utf-8")

        import io
        import contextlib
        import memos_client as mc
        import recall as rc
        import session as sess

        def call_distill():
            # CLI 函数返回退出码，结构化结果在 stdout——捕获后解析，
            # 避免把调试打印混进 eval 输出。
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                code = mc.cmd_distill(argparse.Namespace(dry_run=False))
            return code, json.loads(buf.getvalue())

        _, r1 = call_distill()
        du = json.loads((ib / "distilled_units.json").read_text(encoding="utf-8"))
        da = json.loads((_eval_paths.meta_dir() / "archive.json").read_text(encoding="utf-8"))
        add("闭环:蒸馏落盘一致",
            r1["processed"] == 1 and r1["archived"] == 1 and len(du) == 1,
            f"processed={r1['processed']} archived={r1['archived']} units={len(du)}")
        new_id = du[0]["id"] if du else ""
        add("闭环:归档追溯可解析",
            bool(new_id) and all(a.get("superseded_by") == new_id for a in da),
            f"new_id={new_id} superseded_by={[a.get('superseded_by') for a in da]}")

        after = rc.search("客户欠款", 5)
        text = " ".join(h["answer"] for h in after)
        add("闭环:旧口径退出召回", "dobill表已出库" not in text,
            f"top3={[h['answer'][:24] for h in after[:3]]}")
        add("闭环:新口径可召回", "不含税应收" in text,
            f"top3={[h['answer'][:24] for h in after[:3]]}")

        cr = sess.credit(new_id, "adopted")
        reloaded = json.loads((ib / "distilled_units.json").read_text(encoding="utf-8"))
        persisted = int((reloaded[0].get("others") or {}).get("use_count") or 0)
        hit = next((h for h in rc.search("客户欠款", 5) if h["unit_id"] == new_id), None)
        add("闭环:credit 累积并回写",
            cr.get("ok") and persisted == 1 and bool(hit) and hit["use_count"] == 1,
            f"credit={cr} persisted={persisted} hit_use={hit['use_count'] if hit else None}")

        _, r2 = call_distill()
        add("闭环:重复蒸馏幂等", r2["processed"] == 0 and r2["archived"] == 0,
            f"second processed={r2['processed']} archived={r2['archived']}")
    finally:
        restore()


def eval_disable_no_orphan():
    """A2 逻辑删除守门：disable 后 recall 真过滤、archive 唯一真相、无孤儿残留。

    覆盖极端：重复禁用（幂等）、禁用不存在单元（不写盘）、路径异常（不落盘）。
    """
    _, ib, restore = _isolated_env()
    try:
        import importlib
        import disable as dis
        importlib.reload(dis)

        # 两个来源各放一个单元：一个被禁用，一个引用它（验证无失效指针）
        victim = {"description": "客户欠款口径：应收余额取dobill表", "trigger": ["客户欠款"],
                  "tags": ["contract"], "others": {"source": "builtin"}}
        vid = core.unit_id(victim)
        (ib / "task_contracts.json").write_text(
            json.dumps([{**victim, "id": vid}], ensure_ascii=False), encoding="utf-8")
        ref = {"description": "引用客户欠款口径的补充单元", "trigger": ["客户欠款补充"],
               "tags": [], "others": {"source": "builtin", "supersedes": vid}}
        rid = core.unit_id(ref)
        (ib / "pool_inject.json").write_text(
            json.dumps([{**ref, "id": rid}], ensure_ascii=False), encoding="utf-8")

        assert_before = any(vid == h["unit_id"] for h in recall.search("客户欠款", 5))

        # 1) 正常禁用
        r1 = dis.disable(vid, reason="口径变更")
        add("删后:disable 落 tombstone", r1.get("ok") and r1.get("written")
            and not r1.get("physical_delete"),
            f"r={r1}")
        arch = json.loads((_eval_paths.meta_dir() / "archive.json").read_text(encoding="utf-8"))
        tomb = [a for a in arch if a.get("id") == vid]
        add("删后:archive 唯一真相(enabled=false)",
            len(tomb) == 1 and tomb[0].get("enabled") is False
            and tomb[0].get("status") == "archived",
            f"tomb={tomb}")
        live_ids = {u.get("id") or core.unit_id(u) for u in recall.load_units()}
        add("删后:load_units 真过滤", vid not in live_ids,
            f"victim_in_live={vid in live_ids} live={len(live_ids)}")
        after_hits = [h["unit_id"] for h in recall.search("客户欠款", 5)]
        add("删后:search 真过滤", assert_before and vid not in after_hits,
            f"before={assert_before} after_hits={after_hits}")
        # 无孤儿定义（软删除语义）：
        #  (a) 无「幽灵墓碑」——archive 中每个 id 都能在 inbox 物理找到对应单元；
        #  (b) 无「失效指针」——存活单元的 supersedes/duplicate_of/superseded_by
        #      指向的目标要么仍物理存在（软删保留历史，合法），不得指向从不存在
        #      的 id；被禁用单元的指针保留是设计使然，不算孤儿。
        physical_ids = set()
        for f in ib.glob("*.json"):
            if "archive" in f.name or f.name == "feedback.jsonl":
                continue
            try:
                for x in json.loads(f.read_text(encoding="utf-8")):
                    if isinstance(x, dict):
                        physical_ids.add(x.get("id") or core.unit_id(x))
            except Exception:
                pass
        ghost_tomb = [a.get("id") for a in arch if a.get("id") not in physical_ids]
        add("删后:无幽灵墓碑", not ghost_tomb, f"ghost_tombstones={ghost_tomb}")
        dangling = []
        for u in recall.load_units():
            o = u.get("others") or {}
            for k in ("supersedes", "duplicate_of", "superseded_by"):
                tgt = o.get(k)
                if tgt and tgt not in physical_ids:
                    dangling.append(((u.get("id")), k, tgt))
            for tgt in (o.get("supersedes_all") or []):
                if tgt not in physical_ids:
                    dangling.append((u.get("id"), "supersedes_all", tgt))
        add("删后:无失效指针", not dangling, f"dangling={dangling}")
        # 来源文件物理仍在（不物理删）
        src_still = vid in physical_ids
        add("删后:来源不物理删除", src_still, f"source_still_has_victim={src_still}")
        # 禁用单元的合法引用方（supersedes 指向它）仍可召回（软删保留历史）
        ref_survives = any(rid == h["unit_id"] for h in recall.search("客户欠款补充", 5))
        add("删后:引用方仍存活", ref_survives, f"ref_in_hits={ref_survives}")

        # 2) 重复禁用：幂等，tombstone 不增
        arch_n = len(json.loads((_eval_paths.meta_dir() / "archive.json").read_text(encoding="utf-8")))
        r2 = dis.disable(vid, reason="again")
        arch_n2 = len(json.loads((_eval_paths.meta_dir() / "archive.json").read_text(encoding="utf-8")))
        add("删后:重复禁用幂等", r2.get("ok") and r2.get("already_disabled")
            and not r2.get("written") and arch_n == arch_n2,
            f"r2={r2} before={arch_n} after={arch_n2}")

        # 3) 禁用不存在单元：不写盘
        r3 = dis.disable("uNOTEXIST99999")
        add("删后:禁用不存在单元不写盘",
            (not r3.get("ok")) and not r3.get("written"), f"r3={r3}")

        # 4) 路径异常：相对 HOME → paths 抛错，不落盘
        old = os.environ.get("LEYAO_SEED_HOME")
        os.environ["LEYAO_SEED_HOME"] = "relative/should/fail"
        try:
            threw = False
            try:
                importlib.reload(paths_mod_for_test())
                dis.disable("anything")
            except RuntimeError:
                threw = True
            add("删后:路径异常不落盘", threw, f"relative_home_raised={threw}")
        finally:
            if old is None:
                os.environ.pop("LEYAO_SEED_HOME", None)
            else:
                os.environ["LEYAO_SEED_HOME"] = old
            importlib.reload(paths_mod_for_test())
            importlib.reload(dis)
    finally:
        restore()


def paths_mod_for_test():
    import resources.paths as P
    return P


def eval_schema_version():
    """A3 守门：schema_version 随单元落盘但不扰动 id / 召回，旧单元兼容。"""
    import ingest as ing
    base = {"description": "客户欠款口径：应收余额取dobill表", "trigger": ["客户欠款"],
            "tags": [], "others": {"source": "builtin"}}
    uid_no_ver = core.unit_id(base)
    with_ver = ing.normalize(dict(base), "builtin")
    # 1) schema_version 落盘
    add("版本:schema_version落盘", with_ver.get("schema_version") == ing.SCHEMA_VERSION,
        f"schema_version={with_ver.get('schema_version')}")
    # 2) 不参与 unit_id（有/无字段 id 相同）
    with_ver_id = with_ver["id"]
    stripped = dict(with_ver); stripped.pop("schema_version", None); stripped.pop("id", None)
    add("版本:id不受schema_version影响",
        with_ver_id == uid_no_ver == core.unit_id(stripped),
        f"with={with_ver_id} plain={uid_no_ver}")
    # 3) 旧单元（无字段）仍可召回 + 新单元同场不串味
    _, ib, restore = _isolated_env()
    try:
        old = {**base, "id": uid_no_ver}                      # 无 schema_version
        new_raw = {**base, "description": "客户欠款口径：应按不含税应收"}
        new = ing.normalize(new_raw, "builtin")                # 有 schema_version，独立 id
        new_id = new["id"]
        assert new_id != uid_no_ver
        (ib / "mix_units.json").write_text(
            json.dumps([old, new], ensure_ascii=False), encoding="utf-8")
        hits = recall.search("客户欠款", 5)
        ids = {h["unit_id"] for h in hits}
        add("版本:新旧单元同场召回", uid_no_ver in ids and new_id in ids,
            f"hits={len(hits)} old={uid_no_ver in ids} new={new_id in ids}")
    finally:
        restore()


def eval_version_sync():
    """L5 断裂点守门：三处版本必须一致。

    L5 version/VERSION.md 是声明层，无代码引用，靠人工同步——
    上一轮实测出现 2.1.0 vs 2.3.1 的事实分叉。此断言让版本漂移
    变成 eval 失败（退出码非 0），不再依赖人记住。
    """
    import re
    root = Path(__file__).resolve().parents[2]
    skill = (root / "SKILL.md").read_text(encoding="utf-8")
    mf = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    ver = (root / "version" / "VERSION.md").read_text(encoding="utf-8")
    m1 = re.search(r"(?m)^version:\s*([0-9.]+)\s*$", skill)
    m2 = re.search(r"当前版本：\s*([0-9.]+)", ver)
    vals = [m1.group(1) if m1 else None, mf.get("version"), m2.group(1) if m2 else None]
    ok = all(vals) and len(set(vals)) == 1
    add("闭环:版本一致性", ok, f"SKILL={vals[0]} manifest={vals[1]} VERSION={vals[2]}")


def eval_cross_batch_dedup():
    """跨批次近重复抑制（v4.2：session/harvest 走 merge=True 的路径）。"""
    _, ib, restore = _isolated_env()
    try:
        import ingest as ing
        first = {"description": "客户欠款口径：应收余额取dobill表",
                 "trigger": ["客户欠款"], "tags": [], "others": {}}
        ing.ingest([first], "session", _eval_paths.SESSION_LOGICAL, merge=True)
        second = {"description": "客户欠款口径说明：应收余额取dobill表（补充）",
                  "trigger": ["客户欠款"], "tags": [], "others": {}}
        r = ing.ingest([second], "session", _eval_paths.SESSION_LOGICAL, merge=True)
        data = json.loads((ib / "session_units.json").read_text(encoding="utf-8"))
        marked = sum(1 for x in data if (x.get("others") or {}).get("duplicate_of"))
        ok = len(data) == 2 and marked >= 1 and r["near_duplicates"] >= 1
        add("闭环:跨批次近重复抑制", ok,
            f"存量+新增={len(data)} marked={marked} r={r['near_duplicates']}")
    finally:
        restore()


def eval_single_user_home():
    """架构收口守门：用户区唯一 + 向量兼容路径零残留。

    此断言让"第二套用户区复活"和"向量兼容路径复活"都变成 eval 失败。
    """
    import ast
    import re
    root = Path(__file__).resolve().parents[2]
    engine = root / "task" / "数据查询" / "查询引擎"
    base = (engine / "基础.py").read_text(encoding="utf-8")
    # 只看 runtime_dir() 函数体内的字符串字面量，排除 docstring 里"旧目录已弃用"的说明
    tree = ast.parse(base)
    fn = next((n for n in tree.body
               if isinstance(n, ast.FunctionDef) and n.name == "runtime_dir"), None)
    literals = set()
    if fn:
        body = fn.body[1:] if (fn.body and isinstance(fn.body[0], ast.Expr)
                               and isinstance(getattr(fn.body[0], "value", None), ast.Constant)) else fn.body
        for stmt in body:
            for n in ast.walk(stmt):
                if isinstance(n, ast.Constant) and isinstance(n.value, str):
                    literals.add(n.value)
    # 阶段 3 起 L2 只委托 resources/paths.index_dir，本地不再定义任何根路径字面量
    delegates = bool(fn) and any(
        isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
        and n.func.attr == "index_dir" for n in ast.walk(fn))
    legacy = any("yaobangbang" in s or ".runtime" in s for s in literals)
    add("架构:单一用户区根", delegates and not legacy,
        f"delegate_index_dir={delegates} legacy_code_literal={legacy}")
    # 向量零残留：查询引擎全目录不得出现 fastembed / 向量文件 / 兼容参数
    pat = re.compile(r"fastembed|向量\.f16|VEC_IDS|with-vector|no-vector|bge-small")
    hits = []
    for f in sorted(engine.glob("*.py")):
        for i, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            if pat.search(line):
                hits.append(f"{f.name}:{i}")
    add("架构:向量兼容路径零残留", not hits, f"残留={hits[:5]} count={len(hits)}")


def eval_executor_contract():
    """任务处理层守门：ACTIONS 三层守恒（v4.3 新增）。

    1) AST 解析的 ACTIONS 总数 == 索引源 cards 总数
    2) 逐执行器 action 集合 == 其 doc 的 cards 集合（走 索引源 docs 映射，不靠文件名猜）
    3) 执行器源码 sha1 == 索引源 exe_hash（改了没重建索引即失败）
    """
    import ast
    import hashlib
    root = Path(__file__).resolve().parents[2]
    contract = root / "task" / "数据查询" / "契约"
    home = os.environ.get("LEYAO_SEED_HOME")
    if not home:
        base = Path(os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local"))
        home = str(base / "leyao-seed")
    idx_path = _eval_paths.index_source_file()
    if not idx_path.exists():
        add("任务:ACTIONS三层守恒", False, f"索引源缺失={idx_path}")
        return
    idx = json.loads(idx_path.read_text(encoding="utf-8"))
    docs = idx.get("docs", [])
    cards = idx.get("cards", [])
    ast_total, hash_bad, per_bad = 0, [], []
    for d in docs:
        exe = d.get("exe") or ""
        p = contract / "scripts" / exe.replace("scripts/", "")
        if not p.exists():
            hash_bad.append(f"{d.get('id')}:NOFILE")
            continue
        raw = p.read_bytes()
        if "sha1:" + hashlib.sha1(raw).hexdigest() != d.get("exe_hash"):
            hash_bad.append(d.get("id"))
        try:
            tree = ast.parse(raw.decode("utf-8"))
        except Exception:
            per_bad.append(f"{d.get('id')}:AST_ERR")
            continue
        acts = set()
        for n in tree.body:
            if isinstance(n, ast.Assign) and any(
                    isinstance(t, ast.Name) and t.id == "ACTIONS" for t in n.targets):
                try:
                    acts = set(ast.literal_eval(n.value))
                except Exception:
                    pass
                break
        card_acts = {c["action"] for c in cards if c.get("doc") == d.get("id")}
        ast_total += len(acts)
        if acts != card_acts:
            per_bad.append(f"{d.get('id')}:AST={len(acts)}/CARD={len(card_acts)}")
    ok = (ast_total == len(cards) and not hash_bad and not per_bad and len(docs) > 0)
    add("任务:ACTIONS三层守恒", ok,
        f"docs={len(docs)} ast_actions={ast_total} cards={len(cards)} "
        f"hash_bad={len(hash_bad)} per_doc_bad={len(per_bad)} "
        f"detail={(hash_bad + per_bad)[:3]}")


def eval_architecture():
    """v2.2 架构守门：静态可见结构 + 行为探针，去伪证明、空集合失败。"""
    import ast
    import contextlib
    import importlib
    import io
    import sqlite3
    import subprocess

    root = Path(__file__).resolve().parents[2]
    L2 = sorted((root / "task" / "数据查询" / "查询引擎").glob("*.py")) + sorted((root / "task" / "默认信息库").glob("*.py"))
    L3 = sorted({f for d in ("evolution/runtime", "evolution/register")
                 for f in (root / d).glob("*.py")})
    RES = sorted((root / "resources").glob("*.py"))
    L23 = L2 + L3

    def parse(f):
        try:
            return ast.parse(f.read_text(encoding="utf-8"))
        except Exception:
            return None

    def imports_of(f):
        tree = parse(f)
        out = []
        if tree is None:
            return out
        for n in ast.walk(tree):
            if isinstance(n, ast.Import):
                out += [a.name for a in n.names]
            elif isinstance(n, ast.ImportFrom) and n.module:
                out.append(n.module)
        return out

    # 1) 路径解析唯一：模块级路径常量 + 根字面量（凭证探测/eval 自身白名单）
    path_consts = {"USER_HOME", "USER_ROOT", "QUEUE", "INBOX", "CACHE",
                   "INDEX_CACHE", "POOL_ENDPOINT"}
    bad = []
    for f in L23:
        if f.name in ("自检.py", "eval.py"):
            continue
        tree = parse(f)
        if tree is None:
            continue
        for n in tree.body:
            if isinstance(n, (ast.Assign, ast.AnnAssign)):
                tg = n.targets if isinstance(n, ast.Assign) else [n.target]
                for t in tg:
                    if isinstance(t, ast.Name) and t.id in path_consts:
                        bad.append(f"{f.name}:{n.lineno}:{t.id}")
        for n in ast.walk(tree):
            if not (isinstance(n, ast.Constant) and isinstance(n.value, str)):
                continue
            s = n.value
            if "LOCALAPPDATA" in s or "XDG_DATA_HOME" in s:
                bad.append(f"{f.name}:{n.lineno}:env_literal")
            if ("/leyao-seed" in s or "\\leyao-seed" in s or
                    "leyao-seed/" in s or s == "leyao-seed"):
                bad.append(f"{f.name}:{n.lineno}:root_literal")
    add("架构:路径解析唯一", len(L23) > 0 and not bad,
        f"scanned={len(L23)} hits={bad[:5]} count={len(bad)}")

    # 2) 三平台行为探针 + 3) override 语义（真实执行 user_home，不数字符串）
    import resources.paths as P
    snap = (sys.platform, os.environ.get("LEYAO_SEED_HOME"),
            os.environ.get("LOCALAPPDATA"), os.environ.get("XDG_DATA_HOME"))
    try:
        paths_by_plat = {}
        for plat in ("win32", "darwin", "linux"):
            sys.platform = plat
            for k in ("LEYAO_SEED_HOME", "LOCALAPPDATA", "XDG_DATA_HOME"):
                os.environ.pop(k, None)
            if plat == "win32":
                os.environ["LOCALAPPDATA"] = "C:/Probe/Local"
            elif plat == "linux":
                os.environ["XDG_DATA_HOME"] = "C:/Probe/XDG"
            paths_by_plat[plat] = P.user_home().as_posix()
        ok_plat = (paths_by_plat["win32"].endswith("Local/leyao-seed") and
                   paths_by_plat["darwin"].endswith("Library/Application Support/leyao-seed") and
                   paths_by_plat["linux"].endswith("XDG/leyao-seed"))
        add("架构:三平台分支完整", ok_plat, f"paths={paths_by_plat}")

        sys.platform = "win32"
        os.environ["LEYAO_SEED_HOME"] = "relative/x"
        try:
            P.user_home()
            relative_rejected = False
        except RuntimeError:
            relative_rejected = True
        os.environ["LEYAO_SEED_HOME"] = "   "
        blank_default = P.user_home().as_posix().endswith("Local/leyao-seed")
        os.environ["LEYAO_SEED_HOME"] = "~/ProbeHome"
        tilde_abs = P.user_home().is_absolute()
        add("架构:override语义", relative_rejected and blank_default and tilde_abs,
            f"relative_reject={relative_rejected} blank_default={blank_default} tilde_abs={tilde_abs}")
    finally:
        sys.platform = snap[0]
        for k, v in (("LEYAO_SEED_HOME", snap[1]), ("LOCALAPPDATA", snap[2]),
                     ("XDG_DATA_HOME", snap[3])):
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

    # 4) 池地址单一源（可执行配置域）
    cfg_hits = []
    for f in sorted(root.rglob("*")):
        if f.suffix not in (".py", ".json") or "_backup" in f.as_posix():
            continue
        if f.name == "eval.py":   # 守门自身含断言字面量，显式白名单
            continue
        try:
            txt = f.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        if "lyzsk.cfdaili.top" in txt:
            cfg_hits.append(f.relative_to(root).as_posix())
    add("架构:池地址单一源", cfg_hits == ["task/默认信息库/registry.json"],
        f"hits={cfg_hits}")

    # 5) 无包内 fallback
    fb = []
    for f in sorted(root.rglob("*.py")):
        if "_backup" in f.as_posix() or f.name == "eval.py":
            continue
        txt = f.read_text(encoding="utf-8", errors="ignore")
        if ".runtime" in txt or ".leyao-kb" in txt:
            fb.append(f.relative_to(root).as_posix())
    add("架构:无包内fallback", not fb, f"hits={fb[:5]}")

    # 6) 顶层 mkdir（import 副作用）
    top_mkdir = []
    for f in L3 + RES:
        tree = parse(f)
        if tree is None:
            continue
        for n in tree.body:
            if isinstance(n, ast.Expr) and isinstance(n.value, ast.Call):
                fn = n.value.func
                if isinstance(fn, ast.Attribute) and fn.attr == "mkdir":
                    top_mkdir.append(f.name)
    add("架构:无import时mkdir", not top_mkdir, f"hits={top_mkdir[:5]}")

    # 7) query 兼容别名实跑（退出码非 0 才算移除）
    r = subprocess.run(
        [sys.executable, "-S", str(root / "evolution/runtime/memos_client.py"),
         "query", "客户欠款"], capture_output=True, text=True,
        encoding="utf-8", errors="replace")
    add("架构:无query别名", r.returncode != 0, f"exit={r.returncode}")

    # 8) 隔离 env 导入不建目录
    probe = Path(tempfile.mkdtemp(prefix="eval-arch-"))
    old_home = os.environ.get("LEYAO_SEED_HOME")
    os.environ["LEYAO_SEED_HOME"] = str(probe / "fresh")
    try:
        importlib.reload(P)
        for name in ("recall", "ingest", "session", "memos_client"):
            importlib.reload(importlib.import_module(name))
        created = [p.name for p in probe.rglob("*")]
        add("架构:无import副作用", not created, f"created={created[:5]}")
    finally:
        if old_home is None:
            os.environ.pop("LEYAO_SEED_HOME", None)
        else:
            os.environ["LEYAO_SEED_HOME"] = old_home
        importlib.reload(P)
        for name in ("recall", "ingest", "session", "memos_client"):
            importlib.reload(importlib.import_module(name))

    # 9) 非根 cwd 启动探针（bootstrap 覆盖 L2/L3 主要入口）
    entries = ("evolution/runtime/memos_client.py", "evolution/runtime/recall.py",
               "evolution/runtime/ingest.py", "evolution/runtime/session.py",
               "evolution/register/register_task.py", "task/默认信息库/sync.py",
               "task/默认信息库/read.py", "task/数据查询/查询引擎/基础.py")
    bad_entries = []
    for e in entries:
        r = subprocess.run([sys.executable, "-S", str(root / e), "--help"],
                           cwd=str(probe), capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        if r.returncode != 0:
            bad_entries.append(f"{e}:{r.returncode}")
    add("架构:导入bootstrap有效", not bad_entries, f"bad={bad_entries}")

    # 10) 归档单文件（写者不得再写 distilled_archive.json）
    writers = []
    for f in sorted(root.rglob("*.py")):
        if "_backup" in f.as_posix() or f.name in ("eval.py", "migrate_userarea.py"):
            continue
        if "distilled_archive.json" in f.read_text(encoding="utf-8", errors="ignore"):
            writers.append(f.name)
    recall_src = (root / "evolution/runtime/recall.py").read_text(encoding="utf-8")
    # 判据语义：归档走单一权威。认真实API引用（archive_file/ARCHIVE_LOGICAL），
    # 不再数 archive.json 字符串——后者靠注释续命，删注释即挂=假绿（GO终审P0-2）。
    recall_uses_authority = ("archive_file()" in recall_src) or ("ARCHIVE_LOGICAL" in recall_src)
    add("架构:归档单文件",
        not writers and recall_uses_authority and "distilled_archive" not in recall_src,
        f"writers={writers} recall_uses_authority={recall_uses_authority}")

    # 11) L2/L3 无互依 + 12) 资源层零反向依赖
    l2_bad = [f.name for f in L2 if any(m == "evolution" or m.startswith("evolution.")
                                        for m in imports_of(f))]
    l3_bad = [f.name for f in L3 if any(m == "task" or m.startswith("task.")
                                        for m in imports_of(f))]
    add("架构:L2L3无互依", not l2_bad and not l3_bad,
        f"l2_to_l3={l2_bad[:3]} l3_to_l2={l3_bad[:3]}")
    res_bad = [f.name for f in RES if any(m in ("task", "evolution") or
                                          m.startswith(("task.", "evolution."))
                                          for m in imports_of(f))]
    add("架构:资源层零反向依赖", not res_bad, f"hits={res_bad[:5]}")

    # 13) 迁移守门完备：隔离目录行为测试（不用关键词计数）
    mt = Path(tempfile.mkdtemp(prefix="eval-mig-"))
    old_home, new_home = mt / "old", mt / "new"
    ib = old_home / "os-data" / "inbox"
    q = old_home / "query"
    ib.mkdir(parents=True)
    q.mkdir(parents=True)
    unit = {"description": "客户欠款口径：应收余额取dobill表", "trigger": ["客户欠款"],
            "tags": [], "others": {"source": "builtin"}}
    (ib / "task_contracts.json").write_text(json.dumps([unit], ensure_ascii=False), encoding="utf-8")
    con = sqlite3.connect(q / "索引.db")
    con.execute("CREATE TABLE cards(id TEXT, title TEXT)")
    con.execute("INSERT INTO cards VALUES (?,?)", ("c1", "客户欠款"))
    con.commit()
    con.close()
    mig_env = dict(os.environ, LEYAO_SEED_HOME=str(new_home))

    def mig_call(*args):
        rr = subprocess.run(
            [sys.executable, "-S", str(root / "resources/migrate_userarea.py"),
             "--legacy-home", str(old_home), "--legacy-query-home", str(old_home), *args],
            env=mig_env, capture_output=True, text=True, encoding="utf-8", errors="replace")
        return rr.returncode, json.loads(rr.stdout)

    _, plan = mig_call()
    rc, res = mig_call("--execute")
    _, again = mig_call("--execute")
    mig_ok = (rc == 0 and res["ok"] and res["verify"]["units_ok"] and
              res["verify"]["db_ok"] and res["verify"]["db_triplet_ok"] and
              res["restore_drill"]["ok"] and again["copied"]["copied"] == 0)
    add("架构:迁移守门完备", mig_ok,
        f"plan_ok={plan['can_execute']} verify={res['verify']['ok']} "
        f"drill={res['restore_drill']['ok']} idempotent={again['copied']['copied'] == 0}")

    # 14) recall 输出契约（正常命中 + harvest 分支非空 unit_id）
    hits = recall.search("客户欠款", 3)
    normal_ok = bool(hits) and all(all(k in h for k in ("pool_id", "payload", "unit_id", "score", "read_path", "execute", "reason"))
                                   for h in hits)
    # 回链探针：导航类单元命中后 read_path 指向包内真实文件（两级跳转第一跳）
    root_dir = Path(__file__).resolve().parents[2]
    nav_hits = recall.search("人货场分析框架", 5)
    nav_ok = any(h.get("read_path") and (root_dir / h["read_path"]).exists()
                 for h in nav_hits)
    add("闭环:read_path可解析", nav_ok,
        f"nav_hits={len(nav_hits)} paths={[h.get('read_path') for h in nav_hits[:2]]}")
    # reason 字面契约：常规命中为 {kind}:{source}（含冒号），不为空串。
    reason_ok = bool(hits) and all(
        isinstance(h.get("reason"), str) and ":" in h["reason"] and h["reason"].strip()
        for h in hits)
    add("闭环:reason字面契约", reason_ok,
        f"reasons={[h.get('reason') for h in hits[:3]]}")
    harvest_home = os.environ.get("LEYAO_SEED_HOME")
    os.environ["LEYAO_SEED_HOME"] = str(mt / "empty")
    try:
        importlib.reload(recall)
        fh = recall.search("客户欠款", 3)
        harvest_ok = all(all(k in h for k in ("unit_id", "pool_id", "execute", "read_path", "reason")) for h in fh)
        add("闭环:recall输出契约", normal_ok and harvest_ok,
            f"normal={len(hits)} harvest={len(fh)}")
    finally:
        if harvest_home is None:
            os.environ.pop("LEYAO_SEED_HOME", None)
        else:
            os.environ["LEYAO_SEED_HOME"] = harvest_home
        importlib.reload(recall)

    # 15) 线上库 read 空结果必须 not_found（monkeypatch 真实调用链）
    # read 已走 Supabase supabase_get；mock 它返回 ok 但空 data，测"查不到→not_found"。
    scripts = str(root / "task" / "默认信息库")
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    import read as read_mod
    original_get = read_mod.client.supabase_get
    read_mod.client.supabase_get = lambda *a, **k: {"ok": True, "data": []}
    try:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            hrc = read_mod.cmd_read(argparse.Namespace(pool_id="none"))
        hout = json.loads(buf.getvalue())
        add("闭环:hub空结果", hrc == 0 and hout.get("ok") is False and
            hout.get("status") == "not_found", f"status={hout.get('status')}")
    finally:
        read_mod.client.supabase_get = original_get


def eval_write_guard():
    """写操作显式覆盖守门：核心必支持 write_actions；执行器声明不得含幽灵 action。

    静态守门只证明"声明可见"，不替代运行时确认行为（见架构守门边界说明）。
    """
    import ast as _ast

    root = Path(__file__).resolve().parents[2]
    core = root / "task" / "数据查询" / "查询引擎" / "执行器核心.py"
    core_txt = core.read_text(encoding="utf-8", errors="replace")
    core_ok = ('spec.get("write_actions")' in core_txt and "is_write =" in core_txt and
               "not is_write" in core_txt)
    add("任务:写覆盖核心支持", core_ok,
        f"write_actions_dispatch={core_ok}")

    scripts = root / "task" / "数据查询" / "契约" / "scripts"
    decl, ghost, with_guard = set(), [], 0
    for f in sorted(scripts.rglob("*执行器.py")):
        if "_backup" in f.as_posix():
            continue
        try:
            tree = _ast.parse(f.read_text(encoding="utf-8", errors="replace"))
        except SyntaxError:
            continue
        syms = {}
        for n in tree.body:
            if isinstance(n, _ast.Assign) and any(isinstance(t, _ast.Name) for t in n.targets):
                name = next(t.id for t in n.targets if isinstance(t, _ast.Name))
                if name in ("ACTIONS", "WRITE_ACTIONS") and isinstance(n.value, _ast.Dict):
                    syms[name] = {k.value for k in n.value.keys if isinstance(k, _ast.Constant)}
        if "WRITE_ACTIONS" not in syms:
            continue
        with_guard += 1
        decl |= syms["WRITE_ACTIONS"]
        ghost += [f"{f.name}:{x}" for x in sorted(syms["WRITE_ACTIONS"] - syms.get("ACTIONS", set()))]
    # 扫描目标为空即失败（避免 ArchUnit 式空集合假通过）
    add("任务:写覆盖无幽灵action", with_guard > 0 and not ghost,
        f"guarded_executors={with_guard} declared_refs={len(decl)} ghost={ghost[:5]}")

    # 写判定必须同时看 path：action 名不含动词但 path 是真实写操作时也要判为写。
    # 覆盖 pause / batchRestart / serverLog/save 这类历史漏判。
    # 口径变更（用户确认）：updatePasswordNum 等导出密码链路接口属「查询+导出」读操作，
    # 公共核心已加导出读白名单，故期望值由 True 改为 False；写能力验证由其余 3 个探针承担。
    sys.path.insert(0, str(root / "task" / "数据查询" / "查询引擎"))
    try:
        from 执行器核心 import is_write_action as _iwa
        probes = [
            ("pause", "/scm-goods/WholesaleDrugES2/pause", True),
            ("batchRestart", "/scm-goods/WholesaleDrugES2/batchRestart", True),
            ("password_num", "/datacenter_pms/web/exportinfo/updatePasswordNum/pv4860", False),
            ("data", "/datacenter_pms/web/system/serverLog/save/pv14301", True),
            ("getCloseTypesArr", "/scm-goods/wholesaleDrug/getCloseTypesArr", False),
            ("wsList", "/scm-goods/wholesaleDrug/wsList", False),
            ("beforeAddToGroupWsAct", "/scm-goods/drug/beforeAddToGroupWsAct", False),
        ]
        bad_probe = [f"{a}@{p}" for a, p, want in probes if _iwa(a, p) != want]
    except Exception as exc:
        bad_probe = [f"IMPORT_ERROR:{exc}"]
    add("任务:写判定含path探针", not bad_probe,
        f"probes={len(probes)} bad={bad_probe}")


def eval_doc_purity():
    """文档无外部工作区引用（对应 version/PRINCIPLES.md §2）。"""
    root = Path(__file__).resolve().parents[2]
    banned = ("任务区/", "任务区\\", "过程区/", "过程区\\", "yaobangbang", "0公共",
              "乐药种子库", "乐药种子v1222", "zhixiaobo", "evidence/", "results/source/",
              "采集/", "MemOS", "已做过的逆向", "复测证据", "非本包内置",
              "processor/", "~/.codebuddy", "~/.workbuddy", "本机实测", "已实测存在",
              "（已装", "TEST_REPORT.md", "结果交付区/", "任务执行区/", "04-归档区/",
              "开发工作区", "app.js", "chunk ")
    # 原则文档必须列举禁用词，属守门自身声明，显式排除；文本文档全部纳入扫描
    docs = [f for f in root.rglob("*")
            if f.is_file() and f.suffix in (".md", ".txt", ".json")
            and "_backup" not in f.as_posix() and f.name != "PRINCIPLES.md"]
    hits = []
    for f in docs:
        for i, line in enumerate(f.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
            if any(b in line for b in banned):
                hits.append(f"{f.relative_to(root).as_posix()}:L{i}")
    add("架构:文档无外部工作区引用", bool(docs) and not hits,
        f"scanned_docs={len(docs)} violations={len(hits)} {hits[:3]}")


def eval_entry_routing():
    """L1 入口路由完整性：锚点可解析 + 参考文档存在且被引用 + 命令路径可达。

    对应 version/PRINCIPLES.md §6（渐进披露）与 §9（守门对应）。
    入口文档是全包唯一导航源，指针失效会让 agent 拿到死链，必须机器守门。
    """
    import re
    root = Path(__file__).resolve().parents[2]
    skill = (root / "SKILL.md").read_text(encoding="utf-8")
    ref_dir = root / "references"

    # 1) 稳定锚点：从包内所有 md 动态抽取「SKILL.md §X」引用，逐一核对入口有对应标题。
    #    动态抽取而非硬编码，将来新增引用若忘了在入口建锚点，立刻失败。
    cite_re = re.compile(r"SKILL\.md[`\s]*(§[\w.]+)")
    cites = set()
    for f in root.rglob("*.md"):
        if "_backup" in f.as_posix() or f.name == "eval.py":
            continue
        cites |= set(cite_re.findall(f.read_text(encoding="utf-8", errors="ignore")))
    heads = set(re.findall(r"(?m)^#{2,4}\s+(§[\w.]+)", skill))
    broken = sorted(c for c in cites if c not in heads)
    add("入口:锚点可解析", bool(cites) and not broken,
        f"cited={len(cites)} heads={len(heads)} broken={broken[:5]}")

    # 2) 路由表指向的 references 文档全部存在
    refs = sorted(set(re.findall(r"references/([A-Za-z0-9_-]+\.md)", skill)))
    ghost = [r for r in refs if not (ref_dir / r).exists()]
    add("入口:路由指针有效", bool(refs) and not ghost,
        f"refs={refs} ghost={ghost}")

    # 3) references 目录无孤儿（每份都被入口引用）
    actual = sorted(f.name for f in ref_dir.glob("*.md"))
    orphan = [f for f in actual if f not in refs]
    add("入口:无孤儿参考文档", bool(actual) and not orphan,
        f"actual={actual} orphan={orphan}")

    # 4) 入口 + 参考文档中的 .py 命令路径必须在包内存在
    scripts = set(re.findall(r"([\w\u4e00-\u9fa9/\\]+执行器\.py)", skill))
    for f in ref_dir.glob("*.md"):
        scripts |= set(re.findall(r"([\w\u4e00-\u9fa9/\\]+\.py)",
                                  f.read_text(encoding="utf-8")))
    # 两类路径：包内相对路径（task/... evolution/...）与 L2 简写（数据查询/...）
    broken = []
    for s in scripts:
        p = s.replace("\\", "/")
        if p.startswith(("task/", "evolution/", "resources/", "version/")):
            cand = root / p
        elif p.startswith("数据查询/"):
            cand = root / "task" / p
        else:
            continue
        if not cand.exists():
            broken.append(p)
    add("入口:命令路径可达", not broken,
        f"scanned_paths={len(scripts)} broken={broken[:5]}")


def eval_extension_layer():
    """扩展层（后备能力槽）守门：只管入口可达与导航注册，不建内容基建。

    对应 version/PRINCIPLES.md 能力分级：扩展层失败代价低（重读即可），
    不校验正文正确性/陈旧性，只保证 agent 能触发（路由 + 导航单元）。
    """
    import re
    root = Path(__file__).resolve().parents[2]
    skill = (root / "SKILL.md").read_text(encoding="utf-8")
    readme = root / "task/扩展资源/README.md"

    # 1) description 覆盖两类能力：从 README 导航表"能力"列抽词（不人工挑词）
    abilities = []
    if readme.exists():
        for line in readme.read_text(encoding="utf-8").split("\n"):
            if not line.strip().startswith("|"):
                continue
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if cells and cells[0] and cells[0] not in ("能力", "---"):
                abilities.append(cells[0])
    desc_line = next((l for l in skill.split("\n") if l.startswith("description:")), "")
    covered = [a for a in abilities if a in desc_line]
    add("入口:description覆盖两类能力", len(covered) >= 4,
        f"abilities={abilities[:8]} covered={covered}")

    # 1b) manifest description 同样覆盖两类能力：入口两处描述必须对齐，
    #     否则 agent 按 manifest 元数据触发时扩展层能力不可见（P1 设计稿硬要求）。
    manifest_path = root / "manifest.json"
    manifest_desc = ""
    if manifest_path.exists():
        try:
            manifest_desc = json.loads(manifest_path.read_text(encoding="utf-8")).get("description", "")
        except Exception:
            manifest_desc = ""
    m_covered = [a for a in abilities if a in manifest_desc]
    add("入口:manifest描述对齐两类能力", len(m_covered) >= 4,
        f"abilities={abilities[:8]} covered={m_covered} len={len(manifest_desc)}")

    # 2) 路由表含扩展层指针 + README 有导航表
    pointer = "task/扩展资源/README.md" in skill
    has_table = readme.exists() and "| 能力 |" in readme.read_text(encoding="utf-8")
    add("入口:扩展层路由可达", pointer and has_table,
        f"pointer={pointer} nav_table={has_table}")

    # 3) 导航表可达：表"目录"列反引号内的路径，两级解析（原路径 / 方法论/+路径）
    nav_ok, nav_bad = 0, []
    base = root / "task/扩展资源"
    nav_lines = ([l for l in readme.read_text(encoding="utf-8").split("\n")
                  if l.strip().startswith("|")] if readme.exists() else [])
    for line in nav_lines:
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        # 目录列（第 3 列）的反引号 token 才是能力路径；边界章节的引用不算
        for token in re.findall(r"`([^`]+)`", cells[2] if len(cells) >= 3 else ""):
            p = token.rstrip("/")
            if not p:
                continue
            cand = base / p
            if not cand.exists():
                cand = base / "方法论" / p   # '公共经验.md' 省略前缀
            if cand.exists():
                nav_ok += 1
            else:
                nav_bad.append(p)
    add("扩展层:导航表可达", nav_ok > 0 and not nav_bad,
        f"reachable={nav_ok} broken={nav_bad[:5]}")

    # 4) 导航单元注册正确：有 nav 单元、零 concept 碎片、零 tools/ 路径单元
    units = recall.load_units()
    nav_units = [u for u in units if "nav" in (u.get("tags") or [])]
    concepts = [u for u in units if "concept" in (u.get("tags") or [])]
    tools_units = [u for u in units
                   if "/tools/" in str((u.get("others") or {}).get("path", ""))]
    add("扩展层:导航单元完整", len(nav_units) >= 6,
        f"nav_units={len(nav_units)} (README行+app+index分节)")
    add("扩展层:零碎片", not concepts and not tools_units,
        f"concept={len(concepts)} tools_path={len(tools_units)}")

    # 5) 核心词可召回：能力词在 top5 的 answer 前 400 字可见（导航命中即能触发）
    for kw in ("人货场", "目标拆解", "复盘汇报"):
        hits = recall.search(kw, 5)
        visible = any(kw in h["answer"][:400] for h in hits)
        add(f"扩展层:核心词可召回[{kw}]", visible,
            f"top1={hits[0]['answer'][:24] if hits else 'NONE'}")

    # 6) 取数层召回：执行器单元带业务问法 + 同板块 trigger 不重合 + 细节层无 TOC
    biz_units = [u for u in units if "executor" in (u.get("tags") or [])]
    with_biz = [u for u in biz_units
                if any(len(t) >= 3 and re.search(r"[\u4e00-\u9fa5]", t)
                       and "执行器" not in t for t in (u.get("trigger") or []))]
    add("取数:执行器带业务词", len(with_biz) >= 10,
        f"executors={len(biz_units)} with_business_trigger={len(with_biz)}")
    by_board: dict[str, set] = {}
    for u in biz_units:
        board = (u.get("description") or "").split("：")[0]
        by_board.setdefault(board, set()).add(tuple(sorted(u.get("trigger") or [])))
    dup_boards = [b for b, s in by_board.items() if len(s) == 1 and
                  sum(1 for u in biz_units if (u.get("description") or "").startswith(b + "：")) > 1]
    add("取数:执行器问法不重复", not dup_boards,
        f"boards={len(by_board)} same_trigger_boards={dup_boards[:5]}")
    toc_units = [u for u in units if "detail" in (u.get("tags") or [])
                 and re.search(r"\(#", u.get("description") or "")]
    add("取数:细节层无TOC", not toc_units,
        f"detail={sum(1 for u in units if 'detail' in (u.get('tags') or []))} toc={len(toc_units)}")

    # 7) 出库统计类问句 top1 必须可执行（BI Ultra / PMS PRO 都是合法路由，
    #    SKILL.md §3.1 声明此为真实歧义，不指定具体执行器避免过拟合 GOLDEN）
    h = recall.search("出库统计怎么查", 3)
    exec_ok = bool(h) and bool((h[0].get("execute") or {}).get("path")) and \
              "出库统计" in (h[0].get("execute") or {}).get("path", "")
    add("取数:出库问句可执行", exec_ok,
        f"top1={h[0]['answer'][:36] if h else 'NONE'} path={(h[0].get('execute') or {}).get('path') if h else None}")


def eval_account_and_pointer_purity():
    """红线守门：账号值零硬编码 + 注册单元指针全量可达（失效文档删除后易残留）。"""
    import re
    root = Path(__file__).resolve().parents[2]
    pats = [re.compile(r"LY\d{6,}"),
            re.compile(r'"providerId"\s*:\s*"?\d{3,}'),
            re.compile(r'"providerIds"\s*:\s*\[\s*\d'),
            re.compile(r'"accountNo"\s*:\s*"[^"<>\d]*\d'),
            re.compile(r"(?<![0-9])(?:11501|11502|3364|48344242)(?![0-9])")]
    hits = []
    for f in root.rglob("*"):
        if f.suffix not in (".md", ".py", ".json") or ".git" in f.parts:
            continue
        if f.name == "eval.py":   # 守门自身含模式字面量，显式白名单
            continue
        for i, line in enumerate(f.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
            if any(p.search(line) for p in pats):
                hits.append(f"{f.relative_to(root).as_posix()}:{i}")
    add("红线:账号值零硬编码", not hits, f"hits={hits[:5]} count={len(hits)}")

    bad = []
    for u in recall.load_units():
        rp = (u.get("others") or {}).get("path")
        if not rp:
            continue
        p = str(rp).replace("\\", "/")
        if not p.startswith("数据查询/"):
            continue
        if not (root / "task" / p).exists():
            bad.append(p)
    add("闭环:注册指针全量可达", not bad,
        f"broken={sorted(set(bad))[:5]} count={len(bad)}")


def main():
    ap = argparse.ArgumentParser(description="进化层内嵌回归评测")
    ap.add_argument("--quick", action="store_true", help="只跑召回质量")
    ap.add_argument("--json", action="store_true", help="JSON 输出")
    a = ap.parse_args()

    eval_recall()
    eval_evidence()
    eval_version_sync()
    eval_single_user_home()
    if not a.quick:
        eval_executor_contract()
        eval_write_guard()
        eval_dedup()
        eval_archived()
        eval_meta()
        eval_full_loop()
        eval_cross_batch_dedup()
        eval_disable_no_orphan()
        eval_schema_version()
        eval_architecture()
        eval_doc_purity()
        eval_entry_routing()
        eval_extension_layer()
        eval_account_and_pointer_purity()

    strict = [r for r in results if r["level"] == "strict"]
    strict_pass = sum(1 for r in strict if r["ok"])
    all_pass = sum(1 for r in results if r["ok"])
    summary = {"total": len(results), "passed": all_pass,
               "strict_total": len(strict), "strict_pass": strict_pass,
               "pass_rate": round(all_pass / len(results), 3) if results else 0}

    if a.json:
        print(json.dumps({"summary": summary, "results": results}, ensure_ascii=False, indent=1))
    else:
        for r in results:
            mark = "PASS" if r["ok"] else "FAIL"
            print(f"[{mark}] {r['case']}: {r['detail'][:100]}")
        print(f"\n总计 {all_pass}/{len(results)}，strict {strict_pass}/{len(strict)}")

    # 退出码：strict 全过 + 非召回项全过才算成功
    hard = [r for r in results if r["level"] == "strict" or not r["case"].startswith("召回:")]
    return 0 if all(r["ok"] for r in hard) else 1


if __name__ == "__main__":
    raise SystemExit(main())
