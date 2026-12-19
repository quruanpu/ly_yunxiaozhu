# 数据边界

> 何时读：涉及数据存放、用户区、HOME 覆盖时。

| 类别 | 位置 | 更新行为 |
|---|---|---|
| 内置（代码+文档）| 技能包 `task/` `evolution/` `resources/` `references/` | 技能更新可覆盖 |
| 外置（持久化数据）| `LEYAO_SEED_HOME/data/`：`knowledge/`（可召回单元）、`meta/`（archive/feedback/事件）、`index/`（L2 索引） | 永不覆盖 |
| 外置（可重建缓存）| `LEYAO_SEED_HOME/cache/index.json`（资产 hash 校验、自动失效，可整体删除） | 永不覆盖 |
| 外置（一次性迁移快照）| `LEYAO_SEED_HOME/_backup/migrate_v1/`（同盘快照，只防误操作，不防硬件故障） | 永不覆盖 |
| 凭证 | `%LOCALAPPDATA%\<系统>\`（各登录器自管，不并入统一 HOME） | 永不覆盖 |

用户区默认 `%LOCALAPPDATA%\leyao-seed\`（Windows）/ `~/Library/Application Support/leyao-seed`（macOS）/ `$XDG_DATA_HOME/leyao-seed`（Linux），可用 `LEYAO_SEED_HOME`（**必须绝对路径**）覆盖。根路径与分区物理布局的唯一权威在 `resources/paths.py`（`data_dir/knowledge_dir/meta_dir/file_path`）；CLI 入口调用 `ensure_userarea()` 显式建目录，库函数不建目录。更多见 `version/MAINTENANCE.md`。

## 用户区逻辑地图（v6.0.0 物理分区）

v6.0.0 起用户区按物理目录分区（不再是单一 `inbox/` + 语义分区）。逻辑名相对 `data/` 根，统一经 `resources/paths.py::file_path` 解析，写者不拼路径字面量。

| 分区（物理） | 文件 | 语义 | 主要读写 |
|---|---|---|---|
| `data/knowledge/` | `task_*.json`（builtin）、`pool_*.json`（线上池）、`session_units.json`、`distilled_units.json`、`cases_approved.json` | 可召回知识单元 + 会话/蒸馏/案例沉淀 | register_task / 默认信息库 sync / session / distill / case_sync 写，recall 读 |
| `data/meta/` | `archive.json`（全局墓碑）、`feedback.jsonl`、`events.jsonl`+`.lock` | 纠错反馈 / 退出墓碑 / append-only 事件溯源 | eventstore / disable / bridge 写，recall 读/跳过 |
| `data/index/` | `索引源.json`、`baseline/` | eval 守门锚点 / L2 主题基线 | 建结构库.py --build-guard-index / L2 漂移脚本 |
| `cache/`（用户区根下） | `index.json` | 召回索引缓存（资产 hash 校验、自动失效，可整体删） | recall 读写 |
| `_backup/`（用户区根下） | `structure库.db.bak`、`migrate_v1/` | 备份快照（只防误操作，不防硬件故障） | 迁移/重建时写 |

**三方友好说明**：
- **agent**：只需 `python -S evolution/runtime/memos_client.py recall "<问题>"`（见 `commands.md`）——不读物理文件，靠输出契约（path/source/reason）判断来源
- **路由**：`SKILL.md` 路由不含物理路径，统一走 recall；本页是"涉及数据时"的按需参考
- **进化层**：`recall` 读 `knowledge/*.json`（按单元 `others.source` 加权）+ `meta/` 的 archive/feedback；新增数据来源无需改消费者（§3.1 扩）

**两个已知边界（不是缺陷，是设计取舍）**：
1. `meta/archive.json` 是**跨类型全局墓碑**，不专属于 evolution——knowledge/meta 各分区都可能引用它，故 recall 显式读它（架构守门要求）
2. `harvested` 单元来自包内文档实时扫描（未走 ingest），是"知识数据全在用户区"的唯一例外——它是低权重兜底碎片，不计入持久化知识

**按需生成说明**：`feedback.jsonl`（首次 reject 反馈时生成）、`events.jsonl`（首次事件写入时生成）、`index/baseline/`（首次主题基线时生成）——未触发前目录里可能没有这些文件，属正常，不是缺失。

**历史遗留目录**（`os-data/`、`query/`、`query_backup_v424/`、`_backup/`）：一次性迁移产物，当前技能不读写；已留档，清理属用户裁决，不影响运行。
