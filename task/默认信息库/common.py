#!/usr/bin/env python3
"""共享基础件：技能根 / JSON 读取 / 结构化输出（最小集）。

红线：本包只放规则、模板与脚本；运行数据与配置一律落用户区，
路径权威在 resources/paths.py，绝不写包内。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parents[2]


def load_json(path: Path, default=None):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return default


def emit(data: dict) -> None:
    # stdout 可能被测试/管道重定向为 StringIO（无 reconfigure）
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    json.dump(data, sys.stdout, ensure_ascii=False, indent=1)
    sys.stdout.write("\n")
