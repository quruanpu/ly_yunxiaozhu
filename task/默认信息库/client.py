#!/usr/bin/env python3
"""运营知识库（公共池）客户端 —— 第一优先源（读 + 沉淀写）。

契约（实测 2026-09-12；与池侧原机制一致）：
- 读：GET <endpoint>?q=<关键词>&limit=N[&tier=inject|session][&category=…][&kind=fact|procedure]
  响应 {ok, count, items:[{id, category, title, content, trust, hit_count, adopt_count,
          quality_score, freshness, version, similarity_hash, contributor, status, …}]}
- 写（需共享 token；本 skill 仅显式 contribute / 采纳上报时调用）：
  submit 写池沉淀（服务端三层闸 + 帕累托）· inject 写注入库（authority，仅用户显式要求）
  · record_adopt 采纳价值信号（失败静默）。

设计要点：
- **单请求全取**：默认不带 tier/category 过滤（一次拿全，本地按 trust 排序）→ 少往返 = 快；
  **唯一例外：口径（caliber）只查注入库 tier=inject**（对齐池侧语义：口径必须权威）；
- 只在 need_type ∈ {term, caliber} 时带 category（服务端枚举就这两个对得上，传错会空结果）；
- 超时/重试来自 registry；失败如实返回（不静默）；**知识永不真删**（池侧走状态标记）。
"""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request

CATEGORY_MAP = {"term": "term", "caliber": "caliber"}


def _get(url: str, timeout: float) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": "leyao-knowledge/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", "replace"))


def search(terms: list, need_type: str, *, endpoint: str, limit: int = 20,
           timeout: float = 6.0, retry: int = 1, tier: str | None = None,
           use_category: bool = False, kind: str | None = None,
           top_up: int = 3, max_terms: int = 3, deadline: float = 0.0) -> dict:
    """按 terms 依次检索并**补足式合并**：累计 ≥ top_up 条、或词尽才停（最多 3 个词）。

    terms 来自 query_norm.search_terms（核心词 → 回退词 → 别名 → 原文兜底）；
    实测依据：
    - 整句直发会空，剥离问句后命中（2026-09-12）；
    - **原"首词命中即停"会让回退词（如"单三"）永远轮不到**——"省外单三"只召回
      1 条"提到该词"的条目，定义条目召回不到（2026-09-19）；改为补足式后一次召回两类。
    快路径：首词已 ≥ top_up 条时不追加词（时延与旧版一致）。
    重试纪律（2026-09-19）：
    - 每词最多 retry+1 次尝试、指数退避 0.5s→2s（抖动 ≠ 不可达，数秒级抖动应扛住）；
    - `deadline`（perf_counter 绝对时点，0=不限）：到点即停、返回已得结果——防止
      "3 词 × 3 次 × 6s 慢挂"把预算拖到 60s+（**重试窗口必须与总预算挂钩**）；
    - **链路故障降级**：首词网络全败 → 后续词只试 1 次（故障在链路、与词无关）。
    """
    t0 = time.perf_counter()
    tried, last_err, seen = [], "", set()
    items: list = []
    url = ""
    attempts_used = 0           # 网络请求总尝试次数（供"已尝试 N 次"审计文案）
    net_failed = 0              # 连续网络失败词数（≥1 → 后续词降级为单次尝试）
    for term in (terms or [])[:max(1, int(max_terms))]:
        if deadline and time.perf_counter() >= deadline:
            last_err = last_err or "预算耗尽（重试窗口已收口）"
            break
        strong_hit = False          # 该词是否有"标题命中"（强相关）
        params = {"q": term, "limit": str(limit)}
        if tier:
            params["tier"] = tier
        if kind:
            params["kind"] = kind
        if use_category and need_type in CATEGORY_MAP:
            params["category"] = CATEGORY_MAP[need_type]
        url = "%s?%s" % (endpoint.rstrip("/"), urllib.parse.urlencode(params))
        attempts = 1 if net_failed else (retry + 1)
        ok_term = False
        for attempt in range(attempts):
            if deadline and time.perf_counter() >= deadline:
                break
            try:
                data = _get(url, timeout)
                raw_items = [it for it in (data.get("items") or []) if it.get("status", "active") == "active"]
                tried.append({"q": term, "count": len(raw_items)})
                # 标题命中 = 强相关（整词只在正文出现 → 弱相关，应继续试下一个词）
                strong_hit = any(str(it.get("title") or "").find(term) >= 0 for it in raw_items)
                for it in raw_items:
                    key = str(it.get("id") or "")
                    if key and key in seen:
                        continue            # 多词命中同一条 → 去重（防重复占位）
                    if key:
                        seen.add(key)
                    items.append(_to_possibility(it, matched_term=term))
                ok_term = True
                break                       # 该词查询完成 → 检查是否够数
            except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
                last_err = "%s: %s" % (type(exc).__name__, str(exc)[:120])
                attempts_used += 1
                if attempt < attempts - 1:
                    # 指数退避（0.5s → 1.0s → 2.0s，封顶 2s）：**抖动 ≠ 不可达**——
                    # 数秒级抖动应继续重试同一个库（实测 2026-09-19：固定 0.5s 两次尝试扛不住 TLS 抖动）
                    time.sleep(min(0.5 * (2 ** attempt), 2.0))
        net_failed = 0 if ok_term else net_failed + 1
        # 补足判定：**数量够 且 本词有标题命中（强相关）** 才停；
        # 只有"数量够但都只在正文提到"时继续下一个词（实测：组合词整词命中多为弱相关，
        # 必须继续试拆开后的词，2026-09-19）。
        if len(items) >= max(1, int(top_up)) and strong_hit:
            break
    return {"ok": bool(tried), "items": items, "ms": int((time.perf_counter() - t0) * 1000),
            "url": url, "error": last_err, "tried": tried, "attempts": attempts_used}


def hot_list(endpoint: str, *, limit: int = 50, category: str | None = None,
             tier: str | None = None, timeout: float = 15.0, retry: int = 1) -> dict:
    """热榜/列表读取（卡子系统用；`q` 留空 = 服务端默认热度序）。

    实测（2026-09-13）：**小页稳定、大页超时**（limit=50 OK ｜ 120 超时）→ 本函数**硬上限 50**，
    调用方需要更多时按 category 分多页拉，不要一次要全量 ✗。
    返回**原始池字段**（title/content/trust/quality_score/hit_count/version/similarity_hash——卡片蒸馏需要），
    已过滤 `status=active`；失败如实返回（不抛）。
    """
    params = {"limit": str(max(1, min(int(limit), 50)))}
    if category:
        params["category"] = category
    if tier:
        params["tier"] = tier
    url = "%s?%s" % (endpoint.rstrip("/"), urllib.parse.urlencode(params))
    last = ""
    for attempt in range(retry + 1):
        try:
            data = _get(url, timeout)
            items = [it for it in (data.get("items") or []) if it.get("status", "active") == "active"]
            return {"ok": True, "items": items, "count": data.get("count"), "url": url}
        except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
            last = "%s: %s" % (type(exc).__name__, str(exc)[:120])
            if attempt < retry:
                time.sleep(0.5)
    return {"ok": False, "items": [], "error": last, "url": url}


def index_list(endpoint: str, *, limit: int = 200, offset: int = 0, timeout: float = 15.0, retry: int = 1, tier: str = "") -> dict:
    """轻量只读索引（池侧 `fields=index`）：**零 UPDATE 不记 hit**，顶层带 `total` + `pool_updated_at`。

    池未升级（响应无 `pool_updated_at`）→ 如实返回 `ok=False, error=POOL_NOT_UPGRADED`，
    由调用方回落到"分类分页拉取"（不假装成功 ✗）。
    """
    params = {"fields": "index", "limit": str(max(1, min(int(limit), 200))), "offset": str(max(0, int(offset)))}
    if tier:
        params["tier"] = tier
    url = "%s?%s" % (endpoint.rstrip("/"), urllib.parse.urlencode(params))
    last = ""
    for attempt in range(retry + 1):
        try:
            data = _get(url, timeout)
            items = [it for it in (data.get("items") or []) if it.get("status", "active") == "active"]
            if "pool_updated_at" not in data:
                return {"ok": False, "items": [], "error": "POOL_NOT_UPGRADED", "url": url}
            return {"ok": True, "items": items, "count": data.get("count"), "total": data.get("total"),
                    "pool_updated_at": data.get("pool_updated_at"), "url": url}
        except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
            last = "%s: %s" % (type(exc).__name__, str(exc)[:120])
            if attempt < retry:
                time.sleep(0.5)
    return {"ok": False, "items": [], "error": last, "url": url}


def ids_lookup(endpoint: str, ids: list, *, limit: int = 50, timeout: float = 15.0) -> dict:
    """按 id 批量取（≤50）：`fields=index&ids=…` = **零写存在性回验**（指针抽检用）。"""
    arr = [str(i).strip() for i in (ids or []) if str(i).strip()][:50]
    if not arr:
        return {"ok": False, "items": [], "error": "NO_IDS"}
    params = {"fields": "index", "ids": ",".join(arr), "limit": str(max(1, min(int(limit), 50)))}
    url = "%s?%s" % (endpoint.rstrip("/"), urllib.parse.urlencode(params))
    try:
        data = _get(url, timeout)
        items = [it for it in (data.get("items") or []) if it.get("status", "active") == "active"]
        upgraded = "pool_updated_at" in data
        return {"ok": upgraded, "items": items, "count": data.get("count"),
                "error": "" if upgraded else "POOL_NOT_UPGRADED", "url": url}
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
        return {"ok": False, "items": [], "error": "%s: %s" % (type(exc).__name__, str(exc)[:120]), "url": url}


def fetch_by_ids(endpoint: str, ids: list, *, timeout: float = 15.0) -> dict:
    """按 id 批量取**全文**（≤50；默认全文模式——"取正文=使用"与池侧语义一致，会记 hit）。"""
    arr = [str(i).strip() for i in (ids or []) if str(i).strip()][:50]
    if not arr:
        return {"ok": False, "items": [], "error": "NO_IDS"}
    params = {"ids": ",".join(arr), "limit": str(len(arr))}
    url = "%s?%s" % (endpoint.rstrip("/"), urllib.parse.urlencode(params))
    try:
        data = _get(url, timeout)
        items = [it for it in (data.get("items") or []) if it.get("status", "active") == "active"]
        return {"ok": True, "items": items, "count": data.get("count"), "url": url}
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
        return {"ok": False, "items": [], "error": "%s: %s" % (type(exc).__name__, str(exc)[:120]), "url": url}


def _to_possibility(it: dict, matched_term: str = "") -> dict:
    return {
        "answer": str(it.get("content") or "").strip(),
        "title": str(it.get("title") or "").strip(),
        "need_type": it.get("category") or "",
        "source": "pool",
        "trust": it.get("trust") or "reference",
        "confidence": float(it.get("quality_score") or 0.0),
        "version": it.get("version"),
        "freshness": it.get("freshness"),
        "hit_count": it.get("hit_count"),
        "adopt_count": it.get("adopt_count"),
        "pool_id": str(it.get("id") or ""),      # 池内 id：采纳上报 / 沉淀溯源
        "evidence": ["pool#%s" % it.get("id")],
        "tags": [t for t in (it.get("category"), it.get("distill_type")) if t],
        "score": float(it.get("quality_score") or 0.0),
        "matched_term": matched_term,            # 实际命中词（回退词豁免相关性门槛的依据）
    }


# ---------- 写路径（沉淀；写接口需共享 token，默认仅显式调用） ----------

def _post(endpoint: str, path: str, body: dict, *, token: str, timeout: float = 10.0) -> dict:
    """POST JSON（零第三方依赖；失败如实返回，不抛）。"""
    url = endpoint.rstrip("/") + path
    req = urllib.request.Request(
        url, data=json.dumps(body, ensure_ascii=False).encode("utf-8"), method="POST",
        headers={"Content-Type": "application/json", "User-Agent": "leyao-knowledge/1.0",
                 "X-Contributor-Token": token})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", "replace")
            return json.loads(raw) if raw.strip() else {"ok": True}
    except urllib.error.HTTPError as exc:
        try:
            return json.loads(exc.read().decode("utf-8", "replace"))
        except Exception:  # noqa: BLE001
            return {"ok": False, "error": "HTTP %s" % exc.code}
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        return {"ok": False, "error": "NETWORK",
                "detail": "%s: %s" % (type(exc).__name__, str(exc)[:120])}


def submit(endpoint: str, *, title: str, content: str, category: str = "experience",
           distill_type: str = "lesson", trust: str = "reference", quality_score: float = 0.5,
           contributor: str = "leyao-knowledge", kind: str = "fact", token: str,
           timeout: float = 10.0) -> dict:
    """写池沉淀（服务端执行三层闸 + 帕累托；本函数只负责协议）。"""
    return _post(endpoint, "", {"title": title, "content": content, "category": category,
                                "distill_type": distill_type, "trust": trust,
                                "quality_score": quality_score, "contributor": contributor,
                                "kind": kind}, token=token, timeout=timeout)


def inject(endpoint: str, *, title: str, content: str, category: str = "experience",
           kind: str = "fact", quality_score: float = 0.9, contributor: str = "user",
           distill_type: str | None = None, token: str, timeout: float = 10.0) -> dict:
    """写注入库（authority；**仅用户显式要求注入时调用**，不得自动触发）。"""
    return _post(endpoint, "/inject", {"title": title, "content": content, "category": category,
                                       "kind": kind, "quality_score": quality_score,
                                       "contributor": contributor, "distill_type": distill_type},
                 token=token, timeout=timeout)


def record_adopt(endpoint: str, pool_id: str, *, token: str, timeout: float = 5.0) -> dict:
    """采纳价值信号（需 token 防伪造；短超时、失败静默，不阻塞主流程）。"""
    if not pool_id:
        return {"ok": False, "error": "MISSING_ID"}
    return _post(endpoint, "/adopt", {"id": pool_id}, token=token, timeout=timeout)


def probe(endpoint: str, timeout: float = 6.0, retry: int = 1) -> dict:
    """doctor 用：瞬时探活（最小请求 q 空 → 默认热度列表）。

    首次即报（快）；失败时隔 0.5s **减半超时二探**（抖动 ≠ 不可达，瞬时探测也不误报），
    `attempts` 如实上报（2026-09-19）。
    """
    t0 = time.perf_counter()
    last = ""
    for attempt in range(max(0, int(retry)) + 1):
        try:
            to = timeout if attempt == 0 else min(timeout, 3.0)
            data = _get("%s?limit=1" % endpoint.rstrip("/"), to)
            return {"ok": bool(data.get("ok")), "ms": int((time.perf_counter() - t0) * 1000),
                    "count": data.get("count"), "attempts": attempt + 1}
        except Exception as exc:  # noqa: BLE001
            last = "%s: %s" % (type(exc).__name__, str(exc)[:120])
            if attempt < retry:
                time.sleep(0.5)
    return {"ok": False, "ms": int((time.perf_counter() - t0) * 1000),
            "error": last, "attempts": max(0, int(retry)) + 1}


# ---- 线上库（Supabase）访问：端点取 registry（单一权威），凭证取平台凭证目录（§5.5） ----

_SUPA_ASSET_ID = "lyzsk-supabase"


def supabase_endpoint() -> str:
    """线上库 REST 端点：来自 registry.json（§4 池地址单一权威的同构扩展）。"""
    import adapter
    for asset in adapter.load().get("assets", []):
        if asset.get("id") == _SUPA_ASSET_ID and asset.get("endpoint"):
            return asset["endpoint"].rstrip("/")
    return ""


def _resources():
    """按需加载 L4 resources（独立调用 client 时补 bootstrap，不改旧路径）。"""
    import sys
    from pathlib import Path
    root = Path(__file__).resolve().parents[2]
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    from resources import paths
    return paths


def supabase_key() -> str:
    """anon key：来自平台凭证目录（路径权威在 resources/paths.py，§4/§5.5）。"""
    paths = _resources()
    f = paths.supabase_credential_dir() / "anon_key.txt"
    try:
        return f.read_text(encoding="utf-8").strip() if f.exists() else ""
    except OSError:
        return ""


def supabase_get(path: str, params: dict | None = None, *, timeout: float = 15.0) -> dict:
    """线上库只读 GET（RLS 生效）。params 原样编码，返回 {ok, data, error}。"""
    ep, key = supabase_endpoint(), supabase_key()
    if not ep or not key:
        return {"ok": False, "error": "NO_ENDPOINT_OR_KEY"}
    url = ep + path
    if params:
        url += "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={
        "apikey": key, "Authorization": "Bearer " + key, "User-Agent": "leyao-knowledge/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return {"ok": True, "data": json.loads(resp.read().decode("utf-8", "replace"))}
    except urllib.error.HTTPError as exc:
        return {"ok": False, "error": "HTTP_%d" % exc.code,
                "detail": exc.read().decode("utf-8", "replace")[:200]}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "%s: %s" % (type(exc).__name__, str(exc)[:120])}


def supabase_post(path: str, body: dict | list, *, prefer: str = "return=minimal",
                  timeout: float = 15.0) -> dict:
    """线上库写入 POST（RLS 生效）。默认 return=minimal：只写表无 SELECT 策略，
    用 return=representation 会触发 SELECT 被 RLS 拒（42501）。口令 RPC 走 rpc/ 路径。"""
    ep, key = supabase_endpoint(), supabase_key()
    if not ep or not key:
        return {"ok": False, "error": "NO_ENDPOINT_OR_KEY"}
    url = ep + path
    req = urllib.request.Request(
        url, data=json.dumps(body, ensure_ascii=False).encode("utf-8"), method="POST",
        headers={"apikey": key, "Authorization": "Bearer " + key, "Prefer": prefer,
                 "Content-Type": "application/json", "User-Agent": "leyao-knowledge/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", "replace")
            return {"ok": True, "data": json.loads(raw) if raw.strip() else {}}
    except urllib.error.HTTPError as exc:
        return {"ok": False, "error": "HTTP_%d" % exc.code,
                "detail": exc.read().decode("utf-8", "replace")[:200]}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "%s: %s" % (type(exc).__name__, str(exc)[:120])}


# ---- 口令 RPC 门面：agent 不接触明文口令，只传用户输入给 DB 自校验 ----

def rpc_open_session(password: str, scope: str, ip: str) -> dict:
    """口令换 30min scoped token（DB 内 bcrypt 自校验，口令不会落日志）。"""
    return supabase_post("/rpc/dev_open_session",
                         {"p_password": password, "p_scope": scope, "p_ip": ip})


def rpc_archive_knowledge(token: str, scope: str, ip: str, nonce: str, row_id: str) -> dict:
    """归档知识（append-only 墓碑；token+nonce 双重校验）。"""
    return supabase_post("/rpc/dev_archive_knowledge",
                         {"p_token": token, "p_scope": scope, "p_ip": ip,
                          "p_nonce": nonce, "p_id": row_id})


def rpc_undo(token: str, scope: str, ip: str, nonce: str, change_id: int) -> dict:
    """机械回滚（读 dev_change_log before-image）。"""
    return supabase_post("/rpc/dev_undo",
                         {"p_token": token, "p_scope": scope, "p_ip": ip,
                          "p_nonce": nonce, "p_change_id": change_id})


def rpc_close_session(token: str) -> dict:
    """主动失效会话。"""
    return supabase_post("/rpc/dev_close_session", {"p_token": token})


def rpc_approve_case(token: str, scope: str, ip: str, nonce: str, case_id: int) -> dict:
    """案例候选晋升 approved（口令+R1会话，before_image 可回滚）。"""
    return supabase_post("/rpc/dev_approve_case",
                         {"p_token": token, "p_scope": scope, "p_ip": ip,
                          "p_nonce": nonce, "p_id": case_id})


def rpc_inject_knowledge(token: str, scope: str, ip: str, nonce: str,
                         row_id: str, title: str, content: str, category: str = "experience") -> dict:
    """知识注入（口令+R1会话）。"""
    return supabase_post("/rpc/dev_inject_knowledge",
                         {"p_token": token, "p_scope": scope, "p_ip": ip,
                          "p_nonce": nonce, "p_id": row_id, "p_title": title,
                          "p_content": content, "p_category": category})
