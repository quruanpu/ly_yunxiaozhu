#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""L2 任务层语义 → OS 注册

把契约/执行器/方法论的"语义"转成统一可描述单元写入 OS inbox。
本体（py 代码/SQL 精确表/原文）留在 L2，OS 只存描述+指针。
"""
from __future__ import annotations
import argparse
import ast
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
TASK = ROOT / "task"
from resources import paths  # noqa: E402


def parse_frontmatter(text: str) -> tuple[str, str]:
    """从 main.md/契约文档抽 description（§2 适用）和 procedure（§4 名词）。"""
    m = re.search(r"## 2\.[^\n]*\n(.*?)(?=\n## 3\.)", text, re.S)
    desc = re.sub(r"[|\-`>#*]", " ", m.group(1)).strip()[:300] if m else ""
    m2 = re.search(r"## 4\.[^\n]*\n(.*?)(?=\n## 5\.)", text, re.S)
    proc = re.sub(r"[|\-`>#*]", " ", m2.group(1)).strip()[:2000] if m2 else ""
    return desc, proc


def make_unit(name: str, desc: str, proc: str, path: str, tags: list) -> dict:
    return {
        "description": desc or name,
        "trigger": [name],
        "payload": proc,
        "tags": tags,
        "others": {"source": "task-layer", "path": path},
    }


def collect_contracts() -> list:
    """板块 main.md → textual 单元（自动扫描，新增板块无需改代码）。"""
    units = []
    for f in sorted((TASK / "数据查询" / "契约" / "references").glob("*/main.md")):
        board = f.parent.name
        desc, proc = parse_frontmatter(f.read_text(encoding="utf-8", errors="replace"))
        units.append(make_unit(f"{board}_口径", desc, proc, str(f.relative_to(TASK)), ["contract", "口径", board]))
    return units


def _board_questions(board: str) -> list[str]:
    """从板块 main.md §2「典型问法」表格第 2 列抽业务问法（去引号、按 / 拆细）。"""
    f = TASK / "数据查询" / "契约" / "references" / board / "main.md"
    if not f.exists():
        return []
    m = re.search(r"## 2\.[^\n]*\n(.*?)(?=\n## 3\.)",
                  f.read_text(encoding="utf-8", errors="replace"), re.S)
    if not m:
        return []
    out = []
    for line in m.group(1).split("\n"):
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 2 or cells[0] in ("信号", "---"):
            continue
        q = cells[1].strip().strip('"\'“”')
        for part in re.split(r"[/、]", q):
            part = part.strip().strip('"\'“”')
            if len(part) >= 3 and not part.startswith("<"):
                out.append(part)
    return list(dict.fromkeys(out))[:20]


def _has_actions(path: Path) -> bool:
    """导航型执行器（ACTIONS 为空）不注册为可执行单元，避免召回指向无 action 的死链。"""
    try:
        tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
    except Exception:
        return True
    for n in tree.body:
        if isinstance(n, ast.Assign) and any(
                isinstance(t, ast.Name) and t.id == "ACTIONS" for t in n.targets):
            return isinstance(n.value, ast.Dict) and bool(n.value.keys)
    return False   # 无 ACTIONS 声明＝导航型执行器


def collect_executors() -> list:
    """执行器 → 语义单元：继承板块 main.md §2 的业务问法作为 trigger。

    执行器描述原本只有内部文件名，业务口语词（出库统计/成本优势率）
    不在语料里——这是口径类问句 top1 失准的根因。问法从契约原文
    §2 表格自动提取，新增板块自带表格即生效，零人工词表。
    """
    units = []
    scripts = TASK / "数据查询" / "契约" / "scripts"
    cache: dict[str, list[str]] = {}
    for f in sorted(scripts.rglob("*执行器.py")):
        if not _has_actions(f):
            continue
        text = f.read_text(encoding="utf-8", errors="replace")
        doc = re.search(r'DOC\s*=\s*["\']([^"\']+)', text)
        name = doc.group(1).replace(".md", "") if doc else f.stem
        # 板块定位：优先 FOLDER 常量；无则用 scripts/ 下第一段目录
        fm = re.search(r'^FOLDER\s*=\s*["\']([^"\']+)', text, re.M)
        board = fm.group(1) if fm else str(f.relative_to(scripts)).split("/")[0].split("\\")[0]
        if board not in cache:
            cache[board] = _board_questions(board)
        questions = cache[board]
        # 执行器可用 TRIGGERS 常量声明专属问法（平铺多文档板块按册区分）：
        # 有则用专属列表替代板块共用问法，避免同 board 多执行器 trigger 雷同导致并列串板。
        tm = re.search(r'^TRIGGERS\s*=\s*\[([^\]]*)\]', text, re.M)
        if tm:
            own = [x.strip().strip('"\'') for x in tm.group(1).split(",") if x.strip()]
            questions = [x for x in own if len(x) >= 2]
        # 同板块多执行器共用 §2 表，补册名/权限后缀区分（scm_a商品 15 个执行器）
        stem = f.stem.replace("执行器", "")
        suffix = re.sub(r"^scm(zy|qs)_", "", stem).replace("_", "")
        parent = f.parent.name
        distinct = [suffix, parent] if parent != board else [suffix]
        triggers = [name] + questions + [s for s in distinct if s and len(s) >= 2]
        # description = 板块 + 第一问法 + 执行器名：
        # - 业务词进 description（answer 可见，口径类问句才能 top1 命中）
        # - 执行器名保留去重差异（只塞共享问法会让 49 个合并成 14 个）
        q0 = questions[0] if questions else name
        desc = f"{board}：{q0} → {name} 执行器"
        u = make_unit(name, desc, "", str(f.relative_to(TASK)),
                      ["executor", f.stem.split("执行器")[0]])
        u["trigger"] = list(dict.fromkeys(triggers))
        units.append(u)
    return units


def collect_resources() -> list:
    """扩展资源只注册「导航入口」，不注册内容正文。

    扩展层是后备能力槽：更新快、使用低频、失败代价低（重读一遍即可）。
    这些文档自带「命中导航→读全文」协议，正文不进召回库；注册正文只会
    稀释业务召回（实测 1127 个 concept 碎片使口径类问句 top1 失准）。
    导航表本身含能力名/术语名（如"人货场"在 index.md 表格行），必须进
    description 才能命中——所以 overview 的 description 用导航表文本，不是 H1+前200字。
    """
    units = []
    base = TASK / "扩展资源"
    nav_files = [
        base / "README.md",
        base / "方法论" / "app.md",
        base / "方法论" / "html汇报" / "app.md",
        base / "方法论" / "分析复盘汇报" / "app.md",
        base / "方法论" / "经典思维模型" / "app.md",
    ]
    for f in nav_files:
        if not f.exists():
            continue
        text = f.read_text(encoding="utf-8", errors="replace")
        rel = str(f.relative_to(TASK))
        if f.name == "README.md":
            # README 导航表按「能力行」拆：整表塞 1 单元会让"目标拆解"被
            # 800 字长文档稀释（实测进不了 top10），拆行后 top1 命中。
            for line in text.split("\n"):
                cells = [c.strip() for c in line.strip().strip("|").split("|")]
                if len(cells) < 3 or not cells[0] or cells[0] in ("能力", "---"):
                    continue
                ability = cells[0]
                desc = " ".join(cells[:3]).replace("`", "")[:400]
                u = make_unit(f"nav-{ability}", desc, " ".join(cells), rel,
                              ["methodology", "nav"])
                u["trigger"] = [ability, cells[1][:30]]
                units.append(u)
        else:
            table = " ".join(line.strip() for line in text.split("\n")
                             if line.strip().startswith("|") and len(line.strip()) > 12)
            desc = (table + " " + text[:200].replace("\n", " ")).strip()[:800]
            u = make_unit(f.stem, desc, text[:1500], rel, ["methodology", "nav"])
            abilities = [cells[0].strip() for cells in
                         (line.strip().strip("|").split("|") for line in text.split("\n"))
                         if cells and cells[0].strip() and len(cells[0].strip()) <= 20]
            u["trigger"] = [f.stem] + abilities[:20]
            units.append(u)

    # index.md 按 ## 分节拆单元；每节 >100 条再分批（300 条/2800 字塞单单元
    # 违反 ≤800 字上限，且术语名被截断会让"人货场"这类核心词搜不到）。
    # description 只取术语名列（第 2 列）——整行含描述+页码，800 字只能装 43 条；
    # 术语名列 100 条约 700 字，可完整容纳并让锚点词进入 answer 可见区。
    idx = base / "方法论" / "经典思维模型" / "index.md"
    if idx.exists():
        rel = str(idx.relative_to(TASK))
        sections = re.split(r"(?m)^##\s+", idx.read_text(encoding="utf-8", errors="replace"))
        for sec in sections[1:]:                      # [0] 是 H1 前的引言
            head = sec.split("\n", 1)[0].strip()
            names = []
            for line in sec.split("\n"):
                cells = [c.strip() for c in line.strip().strip("|").split("|")]
                if len(cells) >= 2 and cells[0].isdigit() and cells[1]:
                    names.append(cells[1])
            batches = [names[i:i + 100] for i in range(0, len(names), 100)] or [[]]
            for j, batch in enumerate(batches):
                desc = (head + " " + " ".join(batch)).strip()[:800]
                u = make_unit(f"index-{head[:10]}-{j}", desc, desc[:1500],
                              rel, ["methodology", "nav", "index"])
                # 术语名进 trigger：BM25 对 description 长文本里单次出现的词
                # 打分偏低（实测"目标拆解"输给 detail 高频词），trigger 补权。
                u["trigger"] = [head[:12]] + batch[:40]
                units.append(u)
    return units


def collect_contract_details() -> list:
    """契约全文细节层：自动提取高价值段落，零人工维护。

    解决"口语表述搜不到"的通用方案：不写同义词表，而是把原文里所有
    术语定义/错误码/强制规则/字段口径段落都注册进来。新增板块或功能时，
    重跑本脚本即自动覆盖——不需要手工维护任何映射。

    细节层写入 task_details.json，与主层分离，避免稀释概念级召回。
    """
    # 高价值行特征（通用规则，不针对任何具体词）
    PATTERNS = [
        r"术语[:：]", r"定义[:：]", r"口径", r"错误码|\b\d{5}\b",
        r"强制|必须|不能|禁止|注意|⚠", r"公式|\s=\s", r"`[a-zA-Z_]{4,}`",
    ]
    units, seen = [], set()
    for f in sorted((TASK / "数据查询" / "契约" / "references").rglob("*.md")):
        board = f.parent.name
        rel = str(f.relative_to(TASK))
        for line in f.read_text(encoding="utf-8", errors="replace").split("\n"):
            s = line.strip()
            if len(s) < 12 or len(s) > 300:
                continue
            if s.startswith(("#", "---", "```", "|")):
                continue
            # TOC 锚点列表行（- [金额口径](#金额口径)）不是知识，是目录——
            # 注册后"本月出库金额口径"top1 曾是它（无 execute 的死链）。
            if re.match(r"^\s*[-*]\s*\[.+\]\(.+\)", s):
                continue
            if re.search(r"\b[0-9a-f]{20,}\b", s):  # 卡片ID行，无语义
                continue
            if not any(re.search(p, s) for p in PATTERNS):
                continue
            clean = re.sub(r"[|`*]", " ", s).strip()
            if clean in seen:
                continue
            seen.add(clean)
            units.append(make_unit(clean[:40], clean[:300], clean, rel,
                                   ["detail", board]))
    return units


def main() -> int:
    ap = argparse.ArgumentParser(description="L2 语义注册到 OS")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    paths.ensure_userarea()
    groups = {
        "contracts": collect_contracts(),
        "executors": collect_executors(),
        "resources": collect_resources(),
        "details": collect_contract_details(),  # 全文细节层，自动随资产更新
    }
    # 统一走 ingest 入口：内置知识 = 预先跑过 ingest 的种子，与使用沉淀同机制
    import sys
    sys.path.insert(0, str(HERE.parent / "runtime"))
    from ingest import ingest as do_ingest
    ingest_stats = {}
    for name, units in groups.items():
        ingest_stats[name] = do_ingest(units, "builtin", f"knowledge/task_{name}.json",
                                       dry_run=a.dry_run)
    print(json.dumps({"ok": True,
                      "counts": {k: len(v) for k, v in groups.items()},
                      "ingest": {k: {"written": v["written"], "source": v["source"]}
                                 for k, v in ingest_stats.items()},
                      "queue": str(paths.knowledge_dir())}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
