#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""资产完整性校验：确认 L2 核心资产在位（注册前守门）。

职责边界（与 install/SKILL §3 的两步守门对齐）：
- 本脚本只守「资产在位」：契约文档 / 执行器 / 登录器 / 查询引擎 / 方法论。
- 结构库（数据区 结构库.db + schema.sql）的校验由
  `task/数据查询/查询引擎/结构库.schema.sql` 专管（DDL 单一源），
  `task/数据查询/查询引擎/建结构库.py --check` 专管（版本/结构/DDL指纹/数据就绪），
  与此处职责分离、不重复检查。
- v6.0.0 结构库重构后，旧检索机制（11py+2sql）已移出包外；查询引擎现为
  5 个核心 py（基础/建结构库/执行器核心/文件解密/结构查询），阈值随之对齐。
"""
from __future__ import annotations
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
TASK = HERE.parent.parent / "task"

# 资产在位的下限：对齐 v6.0.0 结构库重构后的真实包结构（非迁就，见模块 docstring）
_MIN = {
    "契约文档(板块main)": 15,
    "执行器": 40,
    "登录器": 4,
    "查询引擎": 5,   # 基础/建结构库/执行器核心/文件解密/结构查询
    "方法论": 1,     # 此前只报告不守，纳入判定
}


def main() -> int:
    checks = {
        "契约文档(板块main)": list((TASK / "数据查询" / "契约" / "references").glob("*/main.md")),
        "执行器": list((TASK / "数据查询" / "契约" / "scripts").rglob("*执行器.py")),
        "登录器": list((TASK / "数据查询" / "契约" / "auth").glob("*_0登录器.py")),
        "查询引擎": list((TASK / "数据查询" / "查询引擎").glob("*.py")),
        "方法论": list((TASK / "扩展资源" / "方法论").glob("*.md")),
    }
    report = {k: len(v) for k, v in checks.items()}
    ok = all(report[name] >= minimum for name, minimum in _MIN.items())
    print(json.dumps({"ok": ok, "counts": report, "minimums": _MIN}, ensure_ascii=False, indent=1))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
