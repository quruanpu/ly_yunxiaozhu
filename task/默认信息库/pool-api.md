# 运营知识库（公共池）API 契约

> **已停用（历史留档）**：本页描述的原 lyzsk 公共池端点已由线上库 Supabase 全面替代；
> 运行时不再调用。当前线上库读写契约见 `task/默认信息库/client.py`（`supabase_get` / `supabase_post`），
> 端点由 `registry.json` 的 `lyzsk-supabase` 资产声明。本页仅作历史追溯，不作为现行契约。

> ⚠️ **必须带 `User-Agent` 请求头**：裸请求（无 UA）会被边缘层拒绝 403；
> `task/默认信息库/client.py` 统一带 `User-Agent: leyao-knowledge/1.0`，手工 curl 或其它程序直连时也须带上。
> **失败重试（抖动 ≠ 不可达）**：连接类错误（`URLError` / 超时 / JSON 截断）按**指数退避**自动重试
> （0.5s → 1.0s → 2.0s 封顶；尝试次数 = `adapter` 配置的重试次数 + 1，当前 2+1 = 3 次）——
> 数秒级抖动会继续重试**同一个库**；重试耗尽才是真不可达（如实报错 + 建议稍后重试，不静默）。

## 端点

> **地址唯一可改点**：`task/默认信息库/registry.json` 的 `ops-pool.endpoint`。`task/默认信息库/read.py` 与 `sync.py` 均委托 `adapter.endpoint()` 读取，代码内不保留第二份地址。本页 URL 是契约说明性引用，不是配置源。

```text
GET https://lyzsk.cfdaili.top/api/pool
  ?q=<关键词>            # 关键词检索（留空 = 默认热度列表）
  &limit=<N>             # 返回条数（**服务端钳制 1–200**）
  &offset=<N>            # 分页偏移；响应顶层带 total → 可精确判定是否截断
  &fields=index          # **轻量只读索引**：不含 content/history、**零 UPDATE 不记 hit**，
                         #   顶层带 total + `pool_updated_at`（同步 / 版本探测 / 全池 diff 专用）
  &ids=<id,id,…>         # 按 id 批量取（≤50）；`fields=index&ids=…` = 零写存在性回验（指针抽检）
  [&tier=inject|session] # 可选：注入库（authority）/ 会话库（reference）；口径查询固定 inject
  [&category=term|caliber|method|experience]
  [&kind=fact|procedure] # 可选：程序环独立检索（工作流/工具模式）
```

> 响应顶层：`count`（本页条数）· **`total`**（同条件总数）· `pool_updated_at`（仅 `fields=index`）· `items[]`。
> 排序含稳定决胜键（`created_at DESC, id DESC`）→ 分页不漂移；全文模式保持"读取即命中"（1 次批量 `UPDATE`），
> **索引模式零写**（同步读不再自增热度——顺带解掉"零热度新条目永沉底"）。

## 响应

```json
{"ok": true, "count": 3, "items": [
  {"id":"5e5edca2-e48","category":"term","title":"术语：缺货率",
   "content":"缺货率：缺货品种数/考核品种数……","trust":"authority",
   "hit_count":74,"adopt_count":0,"quality_score":0.9,"freshness":1,
   "version":1,"similarity_hash":"8000b88e","contributor":"seed-import","status":"active"}
]}
```

| 字段 | 用途（本 skill） |
| --- | --- |
| `content` | 答案正文（→ `possibilities[].answer`） |
| `title` | 展示标题（用于冲突归并） |
| `trust` | 信任级：`authority` 优先（**口径校验只认它**） |
| `quality_score` | 置信度（排序参考） |
| `hit_count` / `adopt_count` | 热度/采纳（与本地反馈口径一致，可对齐） |
| `version` / `freshness` | 时效与版本（缓存失效与"陈旧"提示用） |
| `status` | 只取 `active`（非 active 过滤掉） |

## 写入（沉淀路径；需共享 token，写接口校验）

> 与读路径同源（同端点，`X-Contributor-Token` 头）；**令牌只在本地配置**：数据区 `config.local.json`
> → `pool.write_token`（不入包/不入仓）。未配置时：显式写动作返回 `NO_WRITE_TOKEN`（不发请求，含配置指引），
> 当前实现**只读**：`task/默认信息库/client.py` 仅用 `index_list`（sync）与 `fetch_by_ids`（read 回池核验），不写池。下表为池服务的写契约，供需要时参考。

| 动作 | 端点 | 字段 | 说明 |
| --- | --- | --- | --- |
| 沉淀提交 | `POST /` | title · content · category · distill_type · trust · quality_score · contributor · kind | 服务端执行**三层闸 + 帕累托**；`kind=fact|procedure`（程序环与事实检索区分） |
| 权威注入 | `POST /inject` | title · content · category · kind · quality_score · contributor · distill_type | **仅用户显式要求注入**（authority；不经蒸馏门槛） |
| 采纳上报 | `POST /adopt` | id | 价值信号（需 token 防伪造；响应含最新 hit/adopt 计数） |

**知识永不真删**：池侧废弃走状态标记（维护者操作）。

## 自建服务说明

公共池由用户方运营。换地址只改 `registry.json` 的 `endpoint`。
