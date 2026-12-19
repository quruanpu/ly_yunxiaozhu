# -*- coding: utf-8 -*-
"""技能内唯一的基础设施模块：运行时路径 + 通用 IO 工具。

其他脚本统一这样引入（3 行，不重复定义工具）：
    import importlib.util as _iu
    _s = _iu.spec_from_file_location("yb_base", Path(__file__).resolve().parent / "基础.py")
    P = _iu.module_from_spec(_s); _s.loader.exec_module(P)

之后用 P.DB / P.jload / P.jdump / P.out / P.sha1_of ...

设计约束：
- 技能目录只放「源」；所有派生物（.db/向量/缓存/备份/基线/模型）在用户数据目录。
- 本模块不 import 任何第三方库（只用标准库）。
"""
import hashlib
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from resources import paths  # noqa: E402

# ============ 一、路径 ============

def skill_root() -> Path:
    """数据查询层根（含 契约/查询引擎/数据区 的那一层：task/数据查询/）"""
    return Path(__file__).resolve().parents[1]


def runtime_dir() -> Path:
    """用户区运行时目录（供迁移/守门核对）。路径权威在 resources/paths.py，本层只委托。

    L2 以独立子进程运行，模块级常量在进程内固定；env 变更由新一轮进程生效。
    """
    return paths.index_dir()


SKILL    = skill_root()

# 包内只读结构库（路径唯一权威在 paths.py，本层只委托）
STRUCT_DB     = paths.struct_db()
STRUCT_SCHEMA = paths.struct_schema()


def describe() -> dict:
    return {
        "skill": str(SKILL),
        "struct_db": str(STRUCT_DB), "struct_db_exists": STRUCT_DB.exists(),
        "struct_schema": str(STRUCT_SCHEMA), "struct_schema_exists": STRUCT_SCHEMA.exists(),
    }


# ============ 二、通用工具 ============

def jload(path, default=None):
    """读 JSON；失败返回 default（默认 {}）"""
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return default if default is not None else {}


def jdump(path, obj):
    """写 JSON（UTF-8、2 空格保持、ensure_ascii=False）"""
    Path(path).write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")


def out(obj, code=0):
    """打印 JSON 到 stdout 并返回退出码（CLI 统一输出）"""
    print(json.dumps(obj, ensure_ascii=False))
    return code


def sha1_of(path):
    """文件 sha1，形如 sha1:<40hex>；失败返回空串"""
    try:
        return "sha1:" + hashlib.sha1(Path(path).read_bytes()).hexdigest()
    except Exception:
        return ""


def now_iso():
    """本地时间 ISO8601（带时区偏移）"""
    return time.strftime("%Y-%m-%dT%H:%M:%S+08:00")


def out_err(code, message, **extra):
    """结构化错误输出"""
    obj = {"ok": False, "error": code, "message": message}
    obj.update(extra)
    return out(obj, 2)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    print(json.dumps(describe(), ensure_ascii=False, indent=1))
