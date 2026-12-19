#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""阶段B核心：append-only事件日志 + 纯函数投影 + 原子落盘。纯标准库、Windows兼容。

设计原则（榫卯）：
- 写者只调 commit(事件)，不碰文件路径（路径知识单点在此）
- 投影器纯函数(events+state→state)，产出与现状字节一致的 inbox json
- 消费者(recall)零改动：读同样的 knowledge/*.json
- 5硬约束：锁内读seq不缓存/upcast按事件版本索引/批量写盘/os.replace原子/投影纯函数
"""
from __future__ import annotations
import json, os, time
from pathlib import Path
from resources import paths

# 单一权威：逻辑名常量定义在 resources/paths.py，这里只取别名（不重复字面量）
LOGICAL_ARCHIVE = paths.ARCHIVE_LOGICAL
LOGICAL_FEEDBACK = paths.FEEDBACK_LOGICAL

class _Lock:
    """跨平台独占锁（退避重试版；Windows删除挂起会短暂Access Denied）。"""
    def __init__(self, path: Path, retries: int = 500):
        self.path = path; self.retries = retries; self.fd = None
    def __enter__(self):
        for i in range(self.retries):
            try:
                self.fd = os.open(self.path, os.O_CREAT|os.O_EXCL|os.O_WRONLY)
                return self
            except (FileExistsError, PermissionError):
                time.sleep(min(0.0005*(i+1), 0.02))
        # 超时：清理疑似残留锁（进程崩溃遗留），重试一次后仍失败才抛错
        try:
            if self.path.exists():
                self.path.unlink()
            self.fd = os.open(self.path, os.O_CREAT|os.O_EXCL|os.O_WRONLY)
            return self
        except OSError:
            raise RuntimeError(f"lock timeout (stale cleared, still locked): {self.path}")
    def __exit__(self, *a):
        if self.fd is not None:
            os.close(self.fd)
            try: self.path.unlink()
            except OSError: pass

def _events_path() -> Path:
    return paths.events_file()

def append(events: list[dict], *, locked: bool = False) -> int:
    """append事件（锁内读尾部seq+批量+fsync），返回起始seq。
    locked=False 时自行加锁；locked=True 时由调用方(commit)持锁，避免嵌套锁死锁。"""
    p = _events_path(); p.parent.mkdir(parents=True, exist_ok=True)
    def _do():
        # 崩溃残行修复：若尾部有不完整JSON行，先截断，避免新事件粘连被跳过
        if p.exists():
            raw = p.read_text(encoding='utf-8')
            lines = raw.splitlines(keepends=True)
            if lines:
                last = lines[-1]
                if last.strip() and not last.endswith(('\n', '\r')):
                    try: json.loads(last)
                    except json.JSONDecodeError:
                        p.write_text(''.join(lines[:-1]), encoding='utf-8')
        seq = _tail_seq(p)
        with p.open('a', encoding='utf-8') as f:
            for e in events:
                seq += 1
                row = {**e, 'seq': seq, 'ts': e.get('ts') or time.strftime('%Y-%m-%dT%H:%M:%S')}
                f.write(json.dumps(row, ensure_ascii=False) + '\n')
            f.flush(); os.fsync(f.fileno())
        return seq - len(events) + 1
    if locked:
        return _do()
    with _Lock(p.with_suffix('.lock')):
        return _do()

def _tail_seq(p: Path) -> int:
    if not p.exists(): return 0
    for line in reversed(p.read_text(encoding='utf-8').splitlines()):
        if not line.strip(): continue
        try: return json.loads(line).get('seq', 0)
        except json.JSONDecodeError: continue
    return 0

def read_all() -> list[dict]:
    p = _events_path()
    if not p.exists(): return []
    out = []
    lines = p.read_text(encoding='utf-8').splitlines()
    for i, line in enumerate(lines, 1):
        if not line.strip(): continue
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError as e:
            # 仅尾部残行（崩溃写入中断）跳过；中间坏行严格报错（防静默吞错）
            if i == len(lines):
                continue
            raise ValueError(f"line {i}: {e}")
    return out

def atomic_write(path: Path, data):
    """os.replace原子落盘：JSON数组 indent=1 / JSONL 每行一条，与现状字节一致。

    统一模型：path 由 file_path(逻辑名) 产出，此处只做"必须落在 data 根内"的护栏。
    """
    root = paths.data_dir().resolve()
    try:
        path.resolve().relative_to(root)
    except ValueError:
        raise ValueError(f"atomic_write: 非法目标路径(越出 data 根): {path}")
    if path.name != Path(path.name).name:
        raise ValueError(f"atomic_write: 非法文件名: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix('.tmp')
    if path.name.endswith('.jsonl'):
        tmp.write_text(''.join(json.dumps(x, ensure_ascii=False) + '\n' for x in data), encoding='utf-8')
    else:
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding='utf-8')
    os.replace(tmp, path)

# ---- 投影处理器注册表 ----
_HANDLERS = {}
_UPCASTS = {}
def when(t):
    def deco(fn): _HANDLERS[t] = fn; return fn
    return deco

def upcast(schema_version):
    """按事件自带 schema_version 注册版本迁移（硬约束2：按源版本索引）。"""
    def deco(fn): _UPCASTS[schema_version] = fn; return fn
    return deco

def _apply_upcast(e):
    v = e.get('schema_version', '1.0')
    fn = _UPCASTS.get(v)
    return fn(dict(e)) if fn else e

@when('upsert_file')
def _upsert_file(st, e):
    st[e['file']] = e['units']

@when('merge_file')
def _merge_file(st, e):
    """按 id 增量合并（G-Set ∪ LWW-Register）：保留历史、幂等、回放字节一致。

    - 合并键：others.case_id 优先，其次 id。
    - 版本键：event 的 ver（确定性字符串，调用方给 updated_at#hash）；禁止 time.time()。
    - 同键：取版本较大者；相同版本取内容 sha256 较大者（确定性 tie-break，不用内置 hash）。
    - 结果按 id 排序，保证任意到达顺序回放字节一致。
    """
    import hashlib
    key = lambda u: str((u.get('others') or {}).get('case_id') or u.get('id') or '')
    digest = lambda u: hashlib.sha256(
        json.dumps(u, ensure_ascii=False, sort_keys=True).encode('utf-8')).hexdigest()
    inc = e.get('units') or []
    cur = list(st.get(e['file']) or [])
    idx = {key(u): u for u in cur}
    for u in inc:
        k = key(u)
        if not k:
            continue
        old = idx.get(k)
        if old is None:
            idx[k] = u
            continue
        ov = str(e.get('ver') or (u.get('others') or {}).get('version') or '')
        oldv = str((old.get('others') or {}).get('version') or '')
        if ov > oldv or (ov == oldv and digest(u) >= digest(old)):
            idx[k] = u
    st[e['file']] = [idx[k] for k in sorted(idx)]

@when('archive_append')
def _archive_append(st, e):
    cur = st.get(LOGICAL_ARCHIVE, [])
    ids = {a.get('id') for a in cur}
    for a in e['entries']:
        if a.get('id') not in ids: cur.append(a); ids.add(a.get('id'))
    st[LOGICAL_ARCHIVE] = cur

@when('feedback_append')
def _feedback_append(st, e):
    st.setdefault(LOGICAL_FEEDBACK, []).append(e['entry'])

@when('mutate')
def _mutate(st, e):
    if 'data' in e:
        st[e['file']] = e['data']

@when('delete_file_units')
def _delete_file_units(st, e):
    cur = st.get(e['file'], [])
    st[e['file']] = [u for u in cur if u.get('id') not in set(e['ids'])]

def project(events: list[dict]) -> dict:
    """纯函数：events→{filename: data}。批量内存投影，由调用方一次落盘。"""
    st = {}
    for e in events:
        e = _apply_upcast(e)
        h = _HANDLERS.get(e['type'])
        if h: h(st, e)
    return st


@when('credit_apply')
def _credit_apply(st, e):
    """投影：把 use_count 增 1 写回来源文件（按 unit_id 定位）。"""
    uid = e["unit_id"]
    for name, data in list(st.items()):
        if not name.endswith(".json") or name == paths.ARCHIVE_LOGICAL:
            continue
        if not isinstance(data, list):
            continue
        for u in data:
            if isinstance(u, dict) and u.get("id") == uid:
                others = u.setdefault("others", {})
                others["use_count"] = int(others.get("use_count") or 0) + 1
                return

def _load_current() -> dict:
    """从 data 根递归加载所有 json/jsonl 作为投影基线，key=逻辑名（相对 data 根路径）。

    逻辑名自带目录命名空间，同名文件在不同目录不互相覆盖。
    """
    st = {}
    root = paths.data_dir()
    if not root.exists():
        return st
    for f in root.rglob('*'):
        if not f.is_file() or f.suffix not in ('.json', '.jsonl'):
            continue
        if f.is_symlink():  # G7: 拒绝符号链接，防逃逸出用户区
            continue
        logical = f.relative_to(root).as_posix()
        if logical.startswith('index/'):  # 索引分区不是投影单元
            continue
        try:
            if f.name.endswith('.jsonl'):
                st[logical] = [json.loads(l) for l in f.read_text(encoding='utf-8').splitlines() if l.strip()]
            else:
                st[logical] = json.loads(f.read_text(encoding='utf-8'))
        except Exception: pass
    return st

def replay():
    """全量重放：从当前状态出发应用全部事件（保留未事件化的存量）。"""
    st = _load_current()
    evs = read_all()
    for e in evs:
        e = _apply_upcast(e)
        h = _HANDLERS.get(e['type'])
        if h: h(st, e)
    for name, data in st.items():
        atomic_write(paths.file_path(name), data)
    return len(evs)

def mutate(filename: str, fn, *, dry_run: bool = False):
    """锁内读-改-写：fn(data)->new_data，整个操作在同一把锁内。

    根治"锁外读全量快照+锁内全量替换"的丢失更新（8并发disable曾只存活1/8）。
    fn 是纯函数：接收当前文件数据，返回修改后的数据。
    """
    p = _events_path(); p.parent.mkdir(parents=True, exist_ok=True)
    target = paths.file_path(filename)  # 统一模型：逻辑名直接拼路径
    with _Lock(p.with_suffix('.lock')):
        st = _load_current()
        cur = st.get(filename, [] if filename.endswith('.jsonl') else [])
        try:
            new = fn(cur)
        except ValueError as e:
            return {"ok": False, "error": str(e), "written": False}
        if new is None:  # fn 显式拒绝写入
            return {"ok": False, "error": "mutate_rejected", "written": False}
        if dry_run:
            return {"ok": True, "dry_run": True, "changed": new != cur}
        st[filename] = new
        atomic_write(target, new)
        append([{"type": "mutate", "file": filename, "data": new}], locked=True)
        return {"ok": True, "changed": new != cur}

def commit(events: list[dict]):
    """写者统一入口：append事件 + 增量投影落盘（同一把锁内，防并发覆盖）。"""
    p = _events_path(); p.parent.mkdir(parents=True, exist_ok=True)
    with _Lock(p.with_suffix('.lock')):
        append(events, locked=True)
        # 增量投影：只重放新事件到当前状态
        before = _load_current()
        import copy
        st = copy.deepcopy(before)
        for e in events:
            e = _apply_upcast(e)
            h = _HANDLERS.get(e['type'])
            if h: h(st, e)
        # 通用写回：只写投影后真正变化的文件（正确处理 credit_apply 无 file 字段的情况）
        for name, data in st.items():
            if data != before.get(name):
                atomic_write(paths.file_path(name), data)
