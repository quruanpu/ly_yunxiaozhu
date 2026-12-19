# L5 版本维护层 · 维护手册

| 项 | 信息 |
|---|---|
| 企业 | 乐药集团 |
| 公司 | 重庆央拓 |
| 部门 | 运营部 |
| 作者 | 刘蕊成 |
| 历史版本 | leyao_seed_skill（2026年08月）、Leyao_Bot_Skill（2026年10月）|
| 最近更新 | 2026年11月17日 |

> L5 的唯一操作手册。版本事实见同目录 `VERSION.md`（eval 从那里读版本号）；构建与维护原则见同目录 `PRINCIPLES.md`。
> 本层**只读不改**：运行时 agent 不写本目录；所有变更由维护者人工执行并同步三处版本。
> 本文只描述**技能本身**的结构与**目标机器上通用**的目录形态，不记录任何一台机器的安装状态、实测数值或私有备份名。
> 四章：目录结构 / 层级架构 / 依赖环境 / 更新。

---

## 1. 目录结构

### 1.1 技能包内（随版本更新覆盖）

```
Leyao_BotSkill/                      ← 技能根 = 本包，唯一正版
├── SKILL.md                         L1 入口：路由 + 锚点 + 按需指针（版本权威源之一）
├── manifest.json                    五层清单 + 数据边界 + 版本（版本权威源之一）
├── references/                      L1 按需参考：commands / data-boundary / credentials / os-model
├── README.md / INSTALL.md
├── task/                            L2 任务处理层：接任务(名词) → 处理取数(动词)
│   ├── 数据查询/
│   │   ├── 契约/
│   │   │   ├── references/          口径与 API 契约文档（按板块分目录）
│   │   │   └── scripts/             执行器薄包装：DOC + ACTIONS
│   │   ├── 查询引擎/                基础 / 建结构库 / 结构查询 / 执行器核心 / 文件解密
│   │   └── 数据区/                  结构库.db（随包只读满库，字段全量入库）· 结构库.schema.sql
│   ├── 默认信息库/                 线上知识自动拉取落盘（sync）+ 回池核验（read）+ client/配置
│   └── 扩展资源/方法论/             复盘汇报 / HTML / 思维模型 / 公共技能 / 公共经验 / 目标拆解 / 维护
├── evolution/                       L3 自我进化层：注册→召回→使用→反馈→蒸馏→归档→退役
│   ├── runtime/                     core · recall · session · ingest · memos_client · eval · disable
│   ├── register/                    register_task · verify_integrity
│   ├── UNIT_SCHEMA.md              统一单元规范
│   ├── DISTILL_RULES.md            蒸馏判据
│   └── EVOLUTION.md                变更记录
├── resources/                       L4 资源协调层（中立，不依赖其他层）
│   ├── paths.py                     用户区路径唯一权威（三平台 + override，调用时求值）
│   ├── migrate_userarea.py          一次性用户区迁移（只读计划 / --execute）
│   └── eventstore.py               事件化落盘服务（append事件+投影+原子写）
└── version/                         L5 版本维护层
    ├── VERSION.md                   版本事实入口（eval 读「当前版本：x.y.z」）
    ├── MAINTENANCE.md               本手册
    └── PRINCIPLES.md                构建与维护原则（技能纯净、无外部引用、原生集成、守门对应）
```

> 各目录内文件的具体数量属于版本快照，以包内实际文件为准；本文不写死数字。

### 1.2 用户区（不进包，技能更新不覆盖）

目标机器上的通用结构如下，路径由环境变量解析，**不绑定任何一台具体机器**：

```
LEYAO_SEED_HOME/                     ← 唯一 HOME；未设置时按平台默认值：
                                        Windows  %LOCALAPPDATA%\leyao-seed\
                                        macOS    ~/Library/Application Support/leyao-seed/
                                        Linux    $XDG_DATA_HOME/leyao-seed/
├── data/                            ← 需持久化，升级不覆盖
│   ├── knowledge/*.json             L3 可召回单元 + session/distilled/cases
│   ├── meta/                        archive.json + feedback.jsonl + events.jsonl
│   └── index/                       用户区运行时产物（baseline/backup/cache；历史索引.db 仅存量保留）
│       ├── 索引源.json              doc↔exe 映射 + doc_hash / exe_hash（守门锚点）
│       └── baseline/ · backup/      回滚快照（SQLite 三元组同进同出）
├── cache/                           ← 可重建，可整体删除
│   └── index.json                   L3 召回缓存（资产 hash 校验、自动失效）
└── _backup/                         ← 一次性迁移快照，不参与召回扫描
    └── migrate_v1/                  完整快照 + SHA256 清单 + 恢复演练证据
<平台凭证目录>/<系统>\                ← 凭证按系统安全隔离，不并入统一 HOME
```

**边界**：包内是代码，用户区是数据；更新只换代码，绝不覆盖用户区。根路径与三层分区的唯一权威在 `resources/paths.py`；CLI 入口显式调用 `ensure_userarea()` 建目录，库函数只返回路径。用户区内容由初始化流程在目标机器上生成，数量随使用增长，不随包分发。

**v2.5.0 结构变更**：旧 `os-data/inbox` → `data/inbox`、`query` → `data/index`、`os-data/cache/index.json` → `cache/index.json`；两个归档写者（`session.correct` / `distill`）合并为单一 `archive.json`。一次性迁移由 `resources/migrate_userarea.py` 执行，默认只读计划，冲突不覆盖，原目录保留。

**v2.6.0 功能新增**：新增 `scm_h活动提报` 板块（3 契约 + 3 执行器 + 1 漂移脚本），不改变用户区结构。新增运行时产物：`<LEYAO_SEED_HOME>/data/index/baseline/活动提报/{account}_{provider_id}/`（主题基线与能力档案，持久）、`<LEYAO_SEED_HOME>/cache/活动提报/`（漂移报告与自进化引导，可重建）。执行器核心新增 `write_actions` 显式写覆盖；写操作不自动重登重试。

---

## 2. 层级架构

| 层 | 名称 | 物理载体 | 职责 | 上游 → 下游 | 守门机制 |
|---|---|---|---|---|---|
| L1 | 入口层 | `SKILL.md` + `references/` + `manifest.json` | 路由、五层导航、稳定锚点、按需指针 | 用户/Agent → L2/L3 | 锚点可解析、路由指针有效、无孤儿文档、命令路径可达 |
| L2 | 任务处理层 | `task/` | 接任务(名词) → 处理取数(动词)，不存语义 | L1 → L3 注册 / 业务系统 | 执行器 DOC 指针有效性 + ACTIONS 三层守门 |
| L3 | 自我进化层 | `evolution/` | 注册→召回→使用→反馈→蒸馏→归档→退役 | L1 命令 → L2 执行器 | eval 强断言守门；池地址收归 task/默认信息库/registry.json 单一源 |
| L4 | 资源协调层 | `resources/` | 用户区路径权威 + 一次性迁移（中立，不参与数据流） | L2/L3 → 委托 paths | 零反向依赖 + 三平台行为探针 + 迁移隔离目录测试 |
| L5 | 版本维护层 | `version/` | 版本事实 + 结构/层级/依赖/更新 + 构建原则 + 禁止绕过 | 维护者 → L1 版本同步 | 三处版本一致性 + 文档无外部工作区引用断言 |

**闭环流**：

```
用户提问 ──► L1 调度 ──► L3 召回（BM25 + bigram）
                          │
                          ├─ 命中 executor_path ──► L2 执行器 ──► BI/PMS/SCM 业务系统
                          │                              │
                          └──────── credit / feedback ◄──┘
                                         │
                                         ▼
                                L3 蒸馏 → 归档 → 新口径可召回

L4 ── 路径权威（L2/L3 委托，不参与数据流）
L5 ── 版本事实 + 强断言守门（贯穿全程，不参与数据流）
```

**关键约束**：
- L3 只存"怎么做"的语义，不碰 L2 业务本体；L2 只干活，不存语义。
- 闭环由 L3 的 `credit`（使用计数回写）与 `feedback`（纠错→蒸馏→归档）闭合，不是单向检索。
- 任何层的版本/结构变更都必须回到 L5 同步版本并复跑 eval。

---

## 3. 依赖环境

只列**需要的环境**、**不满足时怎么装**、**网络不通怎么钉镜像**。本文不声明任何一台机器"已装/未装"——请用 §3.3 自检确认。

### 3.1 环境要求

| 项 | 要求 | 说明 |
|---|---|---|
| Python | 3.10+ | 全链路运行时 |
| 召回引擎 | 纯标准库 `json/re/math/hashlib/pathlib` 等 | L3 零第三方依赖 |
| 启动方式 | 全包命令固化 `python -S` | 跳过 site 初始化。若目标环境因 `.pth`/`sitecustomize` 注入导致模块找不到，去掉 `-S` 重试即可（等价回退，不改代码）；Windows 下 shebang 不生效，必须在调用处写 `-S` |
| 存储 | SQLite（标准库自带） | 字段索引 + 倒排，无外部数据库服务 |

### 3.2 第三方依赖清单（仅 L2 执行器需要）

`-S` 用于全部常驻命令（L1/L2 工具脚本/L3）；仅 L2 执行器由子进程以正常模式加载（不带 `-S`）。真正取数时：

```
memos_client execute
   └─ subprocess.run([sys.executable, 执行器.py])   ← 不带 -S
         └─ 子进程 = 正常 python，site-packages 可见
```

因此下列包**只对 L2 执行器生效**，不影响 L3 的零依赖召回。

| pip 包名 | 导入模块 | 用途 | 必需性 |
|---|---|---|---|
| `requests` | `requests` | 执行器 HTTP 调用 | 必需（取数） |
| `Pillow` | `PIL` | 图片处理 | 必需（图片类任务） |
| `openpyxl` | `openpyxl` | Excel 导出/校验 | 报表/导出类任务需要（自检列为可选，缺失只影响 xlsx 导出） |
| `msoffcrypto-tool` | `msoffcrypto` | 加密 Office 解密 | 可选 |
| Tcl/Tk（Python 组件） | `tkinter` | BI 登录扫码窗口 | 仅首次登录扫码；CLI 主链路与已落盘凭证不依赖 |

### 3.3 不满足时：安装与自检

```bash
# 用正常 python 装依赖（-S 下看不到 site-packages，装不了）
python -m pip install requests pillow openpyxl msoffcrypto-tool

# 验证（自检会正确探测 site-packages，且能识别 -S 的影响）
python -S task/数据查询/查询引擎/建结构库.py --check
```

- 权限受限时加 `--user`；企业内网优先走 §3.5 的镜像源。
- `tkinter` 属于 Python 安装组件而非 pip 包：官方安装包通常勾选 Tcl/Tk；若缺失，重装 Python 时勾选 tcl/tk，或由系统包管理器补装（Linux 如 `python3-tk`）。
- 自检项里 `tkinter` 缺失只影响扫码登录，不影响已保存凭证后的 CLI 取数。

### 3.4 网络问题：pip 依赖下载失败 → 钉镜像源

依赖装不上、超时或极慢，多数是 PyPI 官方源连通性问题，切国内镜像即可：

```bash
# 临时用镜像装（单次）
python -m pip install -i https://pypi.tuna.tsinghua.edu.cn/simple requests pillow openpyxl

# 或永久切换默认源
python -m pip config set global.index-url https://pypi.tuna.tsinghua.edu.cn/simple
python -m pip config set global.trusted-host pypi.tuna.tsinghua.edu.cn

# 恢复官方源
python -m pip config unset global.index-url
python -m pip config unset global.trusted-host
```

常用镜像源（择一，按所在网络实测连通性选）：

| 源 | index-url |
|---|---|
| 清华 | `https://pypi.tuna.tsinghua.edu.cn/simple` |
| 阿里云 | `https://mirrors.aliyun.com/pypi/simple/` |
| 腾讯云 | `https://mirrors.cloud.tencent.com/pypi/simple/` |
| 官方 | `https://pypi.org/simple` |

> 注意：`-S` 下 pip 模块本身不可见，安装命令**不要**加 `-S`；装完再用 `python -S ...` 跑技能。

### 3.5 网络问题：GitHub 不可达 → 钉 IP

clone / pull / raw / Release 打不开，多数是 DNS 解析被污染或指向不可达 IP；把可用 IP 写进 hosts 即可绕过 DNS，不改仓库地址。

**取 IP 源**：`https://hosts.gitcdn.top/hosts.json`，格式为 `[["IP","域名"],…]`（数组套数组，条目数动态，以实际返回为准），覆盖 github.com / raw / api / codeload / release 资产域名。

**步骤（Windows，管理员 PowerShell）**：

```powershell
# 1) 取 IP 映射并备份 hosts
$d = Invoke-RestMethod "https://hosts.gitcdn.top/hosts.json"
Copy-Item C:\Windows\System32\drivers\etc\hosts "$env:TEMP\hosts.bak" -Force

# 2) 生成标记块（只追加，不覆盖原有行）
$block = @("# >>> gitcdn pinned >>>") + ($d | ForEach-Object { "$($_[0]) $($_[1])" }) + @("# <<< gitcdn pinned <<<")
Add-Content C:\Windows\System32\drivers\etc\hosts $block -Encoding UTF8

# 3) 刷新 DNS 并验证
ipconfig /flushdns
git ls-remote https://github.com/quruanpu/ly_yunxiaozhu.git HEAD
```

**还原**（IP 会变，建议每次用前重取；不用时还原）：

```powershell
Copy-Item "$env:TEMP\hosts.bak" C:\Windows\System32\drivers\etc\hosts -Force
ipconfig /flushdns
```

**注意事项**：

- 该 JSON 是数组套数组，PowerShell 用 `$_[0]` / `$_[1]` 取，不是对象属性。
- **全量写入**比只写 `github.com` 更稳：clone 走 `github.com`、raw 走 `raw.githubusercontent.com`、Release 资产走 `github-production-release-asset-*.s3.amazonaws.com`，缺一个就有一段不可用。
- 钉 IP 只解决 DNS 解析，**不解决带宽限速**；大文件 Release 仍可能慢，可配合 `git clone --depth 1`。
- 写入 hosts 需管理员权限；IP 列表来自第三方服务，用前自行判断可信度，敏感操作不要依赖不可信解析。
- 若目标机器已有其他 hosts 规则，先备份再追加，避免覆盖。

---

## 4. 更新

### 4.1 口径：唯一正版 ≠ 不能更新

- **运行时禁止**：agent 处理业务任务时不得自动拉取 / 自动更新 / 自动部署。
- **更新是独立维护行为**：由用户按需触发，或由平台定时调度器触发；都不在业务运行时链路上。
- **本包以 §4.2 登记的地址为唯一发布源**：升级由维护者按该地址获取，用户区数据不受影响。外部技能/依赖的地址见 `task/扩展资源/方法论/公共技能.md`。
- **开启与否由 agent 查任务存在性判断**：任务在 = 已开启，不在 = 未开启；技能不存状态字段。

### 4.2 更新地址登记表

| 对象 | 地址 | 说明 |
|---|---|---|
| 技能包本体（唯一正版） | `https://github.com/quruanpu/ly_yunxiaozhu` | 公开仓库；按 §4.3 的触发机制更新，运行时不自动拉取 |
| 外部技能 / 方法论来源 | `task/扩展资源/方法论/公共技能.md` 内登记的 GitHub 仓库 | 逐条登记，不硬编码在框架里 |
| GitHub IP 数据源 | `https://hosts.gitcdn.top/hosts.json` | 格式见 §3.5；条目动态，以实际返回为准 |

### 4.3 更新触发机制

**默认按需**：用户/维护者需要升级时才执行 §4.4；运行时不检查、不拉取、不提示更新。

**可选每周定时**：由平台调度器（非技能运行时）每周触发一次，自动检查发布源并按需升级。调度是维护行为，与业务运行时分离，不改变 §4.1 的运行时纪律。

**agent 每日首次引导（仅星期一，人机会话）**：入口判定为星期一时读本节——查平台是否已有"每周一自动更新"任务；有→跳过；无→问用户"是否开启每周一自动更新？"，是→按下方〈设置引导〉建任务并告知，否→下周一再问。用户主动说"关闭每周自动更新"→停用该任务（此后周一查不到会重新问，属预期）。

定时任务的一次执行流程：

1. `git fetch` 发布源，比对本地 HEAD 与远端。
2. 无新版 → 报告"已是最新"，结束。
3. 有新版 → 先查工作区是否干净；有未提交改动则不覆盖，报告后停止。
4. 干净 → 拉取新版（`git pull --ff-only`），按 §4.4 复跑 eval 并同步版本。
5. eval 不过 → 回退到更新前的 commit 并报告；全程不触碰用户区。

**设置引导**（平台无关，择一）：

| 平台 | 做法 |
|---|---|
| Agent 平台定时任务（WorkBuddy 或其他 agent 软件） | 新建每周循环任务，工作目录设为技能包根，任务内容按上节流程执行（本节流程可作 prompt 主体）；只要支持「定时触发 + 自然语言 prompt」即可，不绑定具体产品 |
| Windows 任务计划程序 | 每周触发一次：`git -C <技能包> fetch` → `git -C <技能包> pull --ff-only`，随后跑 `python -S evolution/runtime/eval.py` |
| Linux / macOS cron | `0 9 * * 1 cd <技能包> && git fetch && git pull --ff-only && python -S evolution/runtime/eval.py` |

> `<技能包>` 为目标机器上技能包的实际路径，由使用者填写；本包不记录任何一台机器的路径。用户询问"如何保持最新"时按本节给出引导，不自行拉取。

### 4.4 版本升级流程（维护者）

1. 改代码/文档 → 跑 `python -S evolution/runtime/eval.py`，全部断言须通过。
2. 若改了契约文档或执行器 → 按 eval 提示核对结构库：`python -S task/数据查询/查询引擎/建结构库.py --check`（版本/结构/DDL指纹/数据就绪一致）。随包库为满库、无包内生成器，损坏须换包恢复，不要对随包库跑 `--build --force`。
3. 三处版本同步：`SKILL.md` frontmatter `version:`、`manifest.json` `version`、`version/VERSION.md` 的「当前版本：x.y.z」。
4. 在 `evolution/EVOLUTION.md` 追加一行变更记录。
5. 再跑一次 eval（版本一致性断言会校验三处；不一致即退出码 1）。

### 4.5 回滚

| 场景 | 回滚方式 |
|---|---|
| 代码改坏 | 代码退回上一版本号；用户区不需要动 |
| 用户区索引改坏 | 用 `<LEYAO_SEED_HOME>/data/index/backup/` 内变更前的快照覆盖 `data/index/`（初始化与重建脚本自动写入该目录） |
| L3 语义单元改坏 | 用 `<LEYAO_SEED_HOME>/_backup/migrate_v1/` 或变更前人工备份的快照覆盖 `data/knowledge/` |
| hosts 钉 IP 出问题 | 用 §3.5 的还原命令恢复备份 |

> `data/index/backup/` 由初始化/重建脚本自动写入；inbox 快照由维护者在变更前自行备份，或取 `_backup/migrate_v1/` 的迁移快照。回滚选变更时间点之前的那一份，不跨版本混用。SQLite 回滚必须连同 `-wal`/`-shm` 三元组一起恢复，禁止手工删除 WAL 文件。

### 4.6 线上库与反馈闭环运维

- **每周（人手动，agent 无状态不定时）**：`python -S task/默认信息库/friction_triage.py --since 7` 生成分流清单（`telemetry/triage.json`），按 suggested_route 处理卡点：补知识走 feedback reject+distill，补经验走 post_case 候选+口令晋升，改代码走版本改造。
- **每天首次**：`sync.py` 已并入埋点出站（`telemetry_sync.drain()`），无需额外调度。
- **线上库回滚**：禁止对含 feedback/credit 的历史直接 replay（会翻倍）；按 §4.5 的用户区快照覆盖 + 事件日志截断到回滚点，再从空态 `project()` 重建。代码包与用户数据分开回滚。
