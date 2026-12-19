# 自我进化层 · 原生开放进化底座

> 以下按版本编年记录历次变更；所述脚本/路径为当时版本史实，当前形态以各模块现状为准。
> v4（2026-12-03）：统一引擎 + 反馈闭环修复 + 近重复抑制 + 真缓存 + evidence + 内嵌 eval。
> v4.1（2026-12-04）：CLI 统一 `python -S`；执行器结构先验 EXECUTOR_PRIOR=1.4；distill 描述规范化。
> v4.2（2026-12-04 终审）：修复召回命中 `source/use_count` 归属错位、蒸馏归档 `superseded_by` 悬空；存量 id 回填；补强闭环强断言。

## 定位
不是"从经验中学几条规定"，而是**开放进化底座**——一切可描述的内容（用户行为、偏好、知识、工具、链路、口径、教训……）都在这里注册、召回、蒸馏、记忆。零 Docker、零模型、零第三方库，纯 Python 标准库实现。

## 统一模型
见 `UNIT_SCHEMA.md`：`{ description · trigger · payload · tags[] · others{} }`
- tags 自由标注，类型涌现，不预设分类
- 语义进 OS，本体留 L2（执行器 py 代码 / 字段精确表 / 原文不搬）

## 目录
- `UNIT_SCHEMA.md` — 统一单元规范
- `DISTILL_RULES.md` — 沉淀判据 + 纠错归档
- `register/` — register_task（L2 语义注册）/ verify_integrity（完整性守门）；两池同步已迁至 `task/默认信息库/sync.py`
- `runtime/` — core.py（共享纯函数：tokenize/jaccard/unit_id/BM25）；recall.py（**唯一检索引擎**：权重+缓存+evidence，命中元数据逐条归属）；memos_client.py（CLI 入口：recall/execute/feedback/distill）；session.py（会话池，credit 全池定位回写）；eval.py（内嵌回归）
- 事件日志已下沉 `resources/eventstore.py`（L4）；线上库访问在 `task/默认信息库/`（L2）——原 loader 层已并入这两处

## 检索能力
- 引擎：core.py 单一 BM25+bigram 实现，recall.py 唯一入口（兼容别名已移除）
- 数据：统一语义单元（L2 契约/执行器/细节 + 两池 + 会话/蒸馏），数量随使用增长
- 效果：eval 全项通过（断言条数以实际 eval 输出为准）
- 零依赖：纯 Python 标准库，无 Docker / 模型 / 向量库 / LLM API

## 闭环状态
| 环节 | 实现 |
|---|---|
| 使用反馈 | session.credit 全池定位 + 回写来源文件（修复 v3 断链）|
| 纠错蒸馏 | feedback reject+note → distill → 新单元 + 归档（幂等）|
| 归档过滤 | recall 统一读单一 archive.json；correct / distill / disable 三写者经 resources/eventstore 合并到同一文件（锁内读改写）|
| 归档追溯 | superseded_by = 入库单元真实 id，归档按 id 去重合并 |
| 命中元数据 | v4.2：source/use_count 逐条取自当前命中单元（修复末条变量串味）|
| 近重复 | ingest Jaccard≥0.58 标 duplicate_of（不物理删），recall 过滤 |
| 缓存 | cache/index.json 带资产 hash，变更自动失效 |
| evidence | 未命中返回 corpus_missing / query_mismatch / low_relevance / empty_query + missing_terms（四种 verdict，以 commands.md 为准）|
| 回归 | `python -S evolution/runtime/eval.py` 强断言（含元数据/追溯/跨批次/端到端/版本一致性/架构行为探针/迁移隔离测试/ACTIONS三层守恒），退出码非 0 即阻断 |

## v2.4.0 架构收口（2026-12-04）

| 项 | 内容 |
|---|---|
| 单一用户区 | L2/L3 共用 `LEYAO_SEED_HOME`，L2 用 `data/index/`、L3 用 `data/inbox/`，路径权威在 `resources/paths.py` |
| BM25 唯一实现 | BM25 + 字段兜底为唯一检索实现；保留 `-S` 启动 |
| ACTIONS 守门 | AST↔cards 数量守恒 + 逐执行器 doc 对齐 + 源码 sha1 与 exe_hash 锚定 |
| 路径统一 | 建索引.py / 改造校验.py / 初始化.py 的 ROOT 统一；自检.py 在 -S 下正确探测依赖 |
| 索引重建 | 全量重建后 docs/cards/fields 与执行器守恒，exe_hash 对齐；已 import + dump |

## v2.4.1 → v2.4.2 L4 维护手册（2026-12-04）
- 新增 `version/MAINTENANCE.md`：目录结构（包内 + 目标机器用户区通用形态）/ 层级架构（L1-L4 + 闭环流 + 守门）/ 依赖环境（环境要求 + 依赖清单 + 安装自检 + pip 钉镜像 + GitHub 钉 IP）/ 更新（口径、地址表、升级与回滚）
- **技能纯净原则**：手册只描述技能本身与目标机器通用结构，不写安装状态、实测数值或私有备份名。
- GitHub 钉 IP 数据源 `https://hosts.gitcdn.top/hosts.json`（`[["IP","域名"],…]`，条目动态），pip 镜像源给出清华/阿里/腾讯/官方四选一；明确只解决 DNS / 下载源，不解决限速
- `VERSION.md` 保留 eval 读取的「当前版本：x.y.z」格式并指向手册；SKILL.md / manifest.json 的 L4 描述同步；SKILL.md 与 README.md 的快照段一并清除
- 回归 | `python -S evolution/runtime/eval.py` 全部断言通过，版本一致性断言通过

## v2.4.3 文档去过程化（2026-12-04）
- 原则：发布后的 agent 是纯使用方，技能文档只陈述「当前是什么、怎么用」，不写开发取舍与对比解释（如「明确不做 Docker/向量」「不再各起用户区」「无兼容路径」「待登记」「防止绕过」）。
- 清除：L4 手册的「明确不做」行、历史备份目录行、待登记行、理由解释；SKILL.md 的两处对比式表述；Python 要求里的「无需 Docker」。
- 保留：能力边界与使用规则本身（如「L3 零第三方依赖」「运行时不得自动拉取/更新/部署」）——这些是使用方需要知道的事实，不是过程记录。

## v2.4.4 更新触发机制与引导（2026-12-04）
- L4 手册 §4 登记发布源为公开仓库 `https://github.com/18875216268/Leyao_BotSkill`（唯一发布源，运行时不自动拉取）。
- §4.3 新增更新触发机制：默认按需升级；可选平台调度器每周定时检查并升级（fetch→比对→查工作区干净→ff-only pull→eval→版本同步，eval 不过回退，不碰用户区）。
- 设置引导平台无关：Agent 平台定时任务（WorkBuddy 或其他 agent 软件，只要支持「定时触发 + 自然语言 prompt」）/ Windows 任务计划程序 / Linux-macOS cron 三种写法，`<技能包>` 路径由使用者填写，不写本机路径。
- SKILL.md 加「更新引导」节，指向手册 §4.3；三处版本同步（2.4.5 把定时任务引导从 WorkBuddy 单一产品泛化为任意 agent 平台）。

## v2.4.6 四层全量审查与整改（2026-12-04）
- L1：SKILL.md 删除不存在的 `--evidence` 参数、修正 `hub.py` 完整路径、数据边界去掉旧 `kb/`/`auth/`；recall hit 暴露 `pool_id`，打通「命中→回池核验」链路。
- L2：修复 `结构查询.py` 写回旧路径与假成功、`改造校验.py --snapshot-all` 恒真；`索引源.schema.json` 的 login pattern 对齐真实 `auth/` 路径；查询引擎 `data/` 旧称、未用 import、字段库契约残缺一并清理；契约/扩展资源失效旧路径清零。
- L3：删除断链死模块 `contribute.py`/`source_loader.py`（import 指向不存在的 memory/sources/query_norm，且无调用者），loader 收敛为 `hub sync/read` 只读两命令；清理 common.py 死相似度函数与 embedding 过程描述；UNIT_SCHEMA 引擎归属、EVOLUTION eval 数字、DISTILL_RULES 实测快照统一为当前形态。
- L4：MAINTENANCE 回滚路径、Python 版本口径、openpyxl 必需性、`-S` 作用范围、模块列表与代码对齐；自检 Python 判定统一为 3.10+。
- 复测：语法、JSON、版本一致性与完整性守门通过。

## v2.5.0 资源协调层与用户区重构（2026-12-04）
- 新增中立 `resources/`：paths.py 为 L2/L3 唯一路径权威（三平台默认 + 绝对路径 override + 调用时求值，无 import 副作用）；migrate_userarea.py 为一次性迁移，默认只读计划，冲突不覆盖。
- L2/L3 全部消费模块删除本地路径常量，改为动态委托 paths；删除包内 fallback 与第二套用户区（common.py 死路径代码清理），凭证目录独立解析不并入统一用户区。
- 用户区统一为 `data/inbox`（L3 单元）、`data/index`（L2 索引）、`cache/index.json`（可重建缓存）、`_backup/migrate_v1`（一次性快照）；归档合并为单一 archive.json，correct 与 distill 两个写者共用。
- 池地址收归 `evolution/loader/registry.json` 单一源：`registry.endpoint` 供 hub 与 sync_pool 委托，代码内硬编码地址清零。
- 守门扩展：新增行为探针、override 语义、作用域白名单、空集合失败、导入探针、迁移隔离目录行为测试与输出契约；守门通过。

## v2.6.0 新增活动提报板块（2026-12-05）
- 新增 `scm_h活动提报`：总纲/拼团/批购包邮契约 + main.md + 配套执行器 + 主题漂移检测入口，全部按技能规范移植，无源库私有路径与兼容层。
- 执行器核心补 `write_actions` 显式写覆盖：真实写操作（`pause`/`confirm`/`import` 等未命中关键字）必须 `--confirm-write`；写操作不自动重登重试，避免幂等风险。未声明的 action 仍走关键字规则。
- 漂移脚本基线/能力档案入统一用户区 `data/index/baseline/活动提报/{account}_{provider_id}/`，报告入 `cache/活动提报/`；凭证门面与执行器 `ACCOUNT_TYPE="自营"` 同源，token 解析复用核心。
- 索引重建完成；语义注册覆盖既有板块与执行器，新增写覆盖核心支持与无幽灵 action 两条守门。

## v2.6.1 文档纯净与原则固化（2026-12-05）
- 清除包内全部指向包外工作区的路径引用与证据出处（工作区目录、证据目录、采集目录、前端带哈希源码文件名等），契约文档只保留参数/字段/边界/口径等当前结论；含本机绝对路径与实测快照的整机测试报告移出技能包。
- 清除旧结论对照、逆向过程叙述、生成过程记录等开发解释；修正删节后的章节目录与示例脚本导入路径。
- 新增 `version/PRINCIPLES.md`：技能纯净、无外部引用、原生集成、单一权威、分层解耦、agent 友好、证据可复现、变更纪律、守门对应，登记入 L4 手册。
- 守门扩展：新增「文档无外部工作区引用」断言（守门自身显式白名单、空扫描失败），守门通过。

## v2.7.0 层级体系五层化（2026-12-05）
- 资源协调层正式列为 L4（`resources/`），原 L4 版本维护升为 L5（`version/`）；SKILL.md / manifest.json / MAINTENANCE.md / PRINCIPLES.md / README.md 的层级表、目录树、闭环流与注释同步为五层。
- L4 中立承担路径权威与一次性迁移，不参与数据流、不依赖其他层；池地址仍归 L3 `registry.json` 单一源。
- 撤销 scm_h活动提报 main.md 的「自营账号」误判：适用账号改为药师帮店铺通用（自营/摇钱树均可），账号差异按运行时能力档案适配；区分写操作授权（权限边界）与账号类型（非限制）。

## v2.7.1 多 agent 实测整改（2026-12-05）
- 写操作判定改为 action 名与接口 path 双判定，覆盖历史漏判；保留只读前缀短路与显式写覆盖。
- 两个商品生命周期执行器补写动作显式声明；BI 1004 分支与初始登录分支禁止写操作自动重登重试。
- SKILL.md 修正 dry-run 示例参数与标准调用链（补建索引/初始化步骤）；memos_client execute 改为透传执行器输出，去掉 4000 字截断。
- 蒸馏纠错目标增加最低相关阈值，避免无关单元被归档；文档纯净词表扩展并清除公共技能.md 的本机快照与幽灵引用。
- 多 agent 覆盖入口链路、架构一致性、安全边界与业务召回四个维度，守门通过。

## v2.8.0 入口层标准化（2026-12-05）
- SKILL.md 按标准 skill 规范重构：收敛为路由表 + 五层导航 + 稳定锚点，细节命令/数据边界/更新/凭证/OS 模型迁入 references/ 按需载入。
- 恢复契约文档引用的 §3/§3.1/§4/§5/§5.5/§标识符类型对照 六个稳定锚点，修复历史失效交叉引用；description 强化触发词前置。
- 新增入口路由守门：锚点可解析、路由指针有效、无孤儿参考文档、命令路径可达；manifest 登记 references/ 为入口层资产。

## v2.9.0 能力分级与召回回链（2026-12-05）
- PRINCIPLES 固化能力分级：取数层失败代价高走重基建，扩展层失败代价低只保留入口触发；分级依据是失败代价不是更新频率。
- 入口 description 覆盖两类能力词，路由表指向扩展层导航表；命中导航单元返回 `read_path`，两级跳转到正文全文。
- 执行器单元继承板块 main.md §2 业务问法作 trigger（零人工词表）；扩展层注册从 concept 碎片收敛为导航单元；细节层过滤 TOC 锚点行。
- eval 新增扩展层入口守门、read_path 探针、取数业务词/TOC/可执行路由断言；不新增 BM25 参数调参。
- 设计稿逐项复核：manifest description 与入口对齐，新增守门断言；补做 ID 快照、跨文件冲突扫描与跳转探针。

## v2.10.0 每周自动更新引导原生嵌入（2026-12-06）
- 纯文档改动：零代码、零字段、零脚本、零新 eval 断言；不写本机路径与任务 id。
- SKILL §3 调用链「每天首次」挂一行星期一判定：是→读维护层 §4.3，否→跳过；判定由 agent 自行完成，非周一零维护层开销。
- MAINTENANCE §4.1 补口径"任务在=已开启、不在=未开启，技能不存状态"；§4.3 补 agent 引导段（查任务→问→建→否下周一→主动关闭停用），复用原有平台无关〈设置引导〉表，不重写模板。
- 路由两路径直达 §4.3：agent 主动走 §3 调用链判星期一才读；用户主动问/开关走路由表直指 §4.3。删除 update-guide 薄指针（无意义中间层，底层重构不留兼容残留）。description 补"更新/定时升级"能力词提升主动问命中。

## v2.11.0 移除索引路由.py（2026-12-06）
- 全维度比对：路由层准确率低于 L3 召回，无独有价值，已移除；L3 recall 为唯一召回入口。
- 依赖判定：路由.py 是纯叶子（全仓零 import、eval 守门不检查它）；其消费的 search_text/words 由建索引.py/初始化.py/字段库.py 共用，非专属资产。只删脚本不动索引库。
- 只删脚本 + 清 4 处文档引用（SKILL §4、问题处理开头+Q9、MAINTENANCE 目录树）；§4 与 Q9 改为 recall→evidence→§4 表→§3.1→问用户的原生链路，无新概念无钩子。
- 验证：全仓无残留、守门与独立盲测通过。
- 路由裁决与数据留存于包外，不入包。

## v2.11.1 无缝抹平补丁（2026-12-07）
- v2.11.0 只清显式"路由.py"引用，两轮独立瑕疵盲测发现隐藏痕迹（判定"有明显瑕疵"）：数据区 README 仍是路由.py docstring 复刻（RRF/动态截断，全包无实现）、data-boundary"查询引擎为 BM25+字段兜底"指向不存在的命令、schema 注释"文档（路由单元）"、自检.py"字段库不可用"收窄失准、公共经验"BI 侧 BI 侧索引检索"、问题处理 Q9 与开头顺序矛盾、§4 表无自然语言→板块映射支撑。
- 无缝修复：清理字节码、改写数据区 README、删孤儿句与旧路径、去重复与不准提示。
- 教训：无缝修复必须由独立盲测判定，不能自证；避免引入幻影参数。
- eval 守门通过。

## 边界
- 蒸馏按 `DISTILL_RULES.md` 判据：纠错类自动蒸馏，非纠错类由 agent 判断写入
- 口语长句噪声 bigram 仍影响部分问句（如含"上个月/怎么样"的长句），不做疑问词剥离/调参（避免过拟合），这类问句保留在 semantic 档如实披露
- 同板块多执行器共用 §2 问法表（如 scm_a商品 15 个），执行器选择靠 trigger 册名/权限后缀区分，无法完全精确到单一执行器
- "出库统计"存在 BI Ultra / PMS PRO 双执行器，属真实歧义，按 §3.1 裁决不强行指定
- 扩展层正文正确性/陈旧性无守门（低代价后备层，重读即可）；捕获仍靠 agent 主动（宿主无 hook）


## v3.0.0（2026-12-07）数据层五层重构
- 结构：旧 docs/cards/fields/words/id_types + 8 处碎片语义 → 五层（物理 doc/field/identifier · 概念 concept/field_concept · 词法 alias/stopword · 检索 fts_concept · 元数据 meta）。SSOT：业务语义只在 concept，别名只在 alias，物理字段只存技术属性。
- 全量概念按规范名归一挂载，消除冗余实体。
- 沉睡词表接线：words 六类（doc_kw/field_alias/whole/root/expand/stop）→ alias/stopword；whole/root/expand 作为 term 词法项由 `--term` 消费，不再造 field_count=0 的孤儿概念。
- FTS5：external content + 官方三触发器；中文短词检索走 alias 精确→FTS5 长词→LIKE 兜底三级；查询串做特殊字符转义。
- 删除：`--from-bi`（旁路写库致漂移，需外网凭证）、`--retranslate`（缺译名表时英文覆盖中文）；`--rename-field` 改为改 concept.canonical_name 并旧名转 synonym。
- dyn 归一为 field.dynamic_spec；数据校验接入自检验真。
- 权威源：索引源.json 比旧库多出的文档以新库为准修复漂移。
- 索引源定点清洗：删除无消费者字段并更新契约哈希，索引检查 stale=false；业务别名词表原样保真。
- 真实切换：一次性从旧库切到新库；切换前库级备份留在用户区。
- 验证：新库结构与覆盖率守门通过，schema restore 与隔离全量 restore 一致。

## v3.1.0（2026-12-07）概念层级原生化（榫卯版）
- 定位：场别名此前无法绑定概念映射，根因是业务术语层未建模；本轮建立概念层级。
- 结构：concept 表零改动，新增 concept_link 边表（SKOS broader/narrower，多值 DAG，只存直接边、传递闭包查询时算）。对照 W3C SKOS 三要素：prefLabel=canonical_name、altLabel=alias、broader/narrower=concept_link，至此完备。W3C Reference 明确 broaderTransitive 供 query expansion 提升召回——本轮下钻即此用途。
- 三类术语统一走一段代码（无 if 分支）：跨字段上位（出库金额→12字段）建上位 concept + 层级边；字段级（批号）复用已有 concept；纯口径（让利率/欠款金额，0 字段）建 concept 不建边，检索层返回概念+altLabel。
- 稳定 ID：新业务概念用 `c_biz_<sha1(norm键)[:8]>`，追加在 c_0001..c_0949 之后，不打乱现有 ID；canonical_name 精确等于词表键（含"联系 人"空格原样），保证 load_words_from_db 反推闭合。
- 检索：`检索.py` 加 `_descendants` 递归 CTE，命中上位概念时聚合下位字段；命中末端概念时 descendants 为空，行为与改造前完全一致（回归安全）。入口三级不变，无第四级补丁。
- 修复既有未绑定别名重挂业务概念，并新增两项守门。
- 审查补充：dump 的 INSERT_ORDER 纳入 concept_link，自检与字段库同步计数。
- schema_version 升级；SKILL/manifest/VERSION 三处版本同步（eval 版本一致性守门）。
- 榫卯判据与审查方案记录于包外，不入包。
- 收官验收：禁字节码隔离复验，eval 与自检通过，数据层校验全绿，restore 一致性通过。
- 残余清理：`建结构库.py` 对索引型执行器合法空 ACTIONS 不再误报告警；开发备份目录移出包外，包内字节码残留清零。

## v3.1.1（2026-12-08）业务名词解释与中英对照原生化
- 缺口：概念定义为空、业务名词层无定义与英文入口；本轮补建术语权威源。
- 依据：主包路由映射、平台原生定义与界面原文共同构成术语口径来源。
- 结构：术语源.json 为业务语义唯一权威源，重构建库原生消费，英文译名与源码标识写入对应字段，新概念用稳定 ID。
- 回写：main.md 作人读导航层、术语源为检索权威，两层职责分离互不覆盖。
- 验收：verify 全绿、自检就绪、data.sql 与库同步、隔离 restore 一致。
- 术语挖掘产物留存于包外，不入包。

## v3.1.2（2026-12-08）以 agent 为中心的名词查询闭环
- 复核发现两处问题：中英对照节与术语源重复且不被 agent 读取；概念定义无读取出口。
- agent 视角：名词精确定义存在识别与返回两环缺失，需补名词出口。
- 改动：撤回冗余对照节、恢复板块引导文档；检索输出新增定义与英文标识；入口路由补齐名词查询。
- 残留处理：`write_main.py` 改为只输出停用提示（不再写 main.md，杜绝冗余回流）；schema 注释补 `term` 取值；版本三处同步。
- 明确不做：不扩 recall 语料（口径层已有，避免双源）、不臆造 12 条无口径业务定义、不加 schema 表/版本、不把 evidence 塞进任何返回、不改 `--term` 词根词典语义。
- 验收：见本轮测试结论（eval / 改造校验 / 自检 / dump / 隔离 HOME restore / 名词与英文大小写实测）。
- 八原则审计收尾：清理字节码残留，消除文档口径歧义。

## v3.1.2 补丁（2026-12-09）TMS 前端逆向 + 真实环境端到端实测
- 手段：线上接口逆向与真实环境直调取证（账号信息由登录器运行时解析，不入包）。
- 实测闭环：跨费用创建、查证与完结接口全链路打通。
- 修复补齐执行器缺失的前端确证动作。
- 接口核验：编辑类端点与上传介质按真实环境确认，执行器据此校正。
- 新增实测教训入文档：新增活动必填 `activityScopeType`/`availableAmount`（否则 40004），且 goodsItems.erpCode 必须来自费用 `prepare-expense` 的 expenseGoodsRows（否则 40012）。
- 已知未修（记录不扩大改动面）：执行器 `--path` 显式覆盖调用稳定触发 `'ascii' codec can't encode'`（疑 headers 中文）；本次通过补内置 action 规避，留待专项修复。
- 索引连锁：新增 action 后按官方链路重建，守门恢复通过。

## v3.1.2 补丁 2（2026-12-09）TMS 三板块穷尽式逆向（源码 + 真实 UI 双路）
- 手段：线上前端资源逆向与真实界面流量抓取，提取业务路径与口径；证据留存包外，不入包。
- 接口核验：编辑接口拆为专用端点，参数按真实契约固化。
- c3 文档纠错：修正汇总卡端点与字段名，补齐请求体。
- 精确枚举/规则入 c2 文档 §5.6：客户圈选 userType 3/0/1/2/5、客户类型 9 码、活动类型 9 码、参与活动类型编辑态只读、商品搜索 6 种输入、客户标签两接口辨析（labelList=标签 / provider/list=公司列表）。
- 执行器动作增补，索引重建后守门通过。
- 覆盖度结论：三板块核心路径已覆盖，未纳入项均不在范围内。

## v3.1.2 补丁 3（2026-12-10）PMS 商品调价板块原生集成
- 新增板块 pms_h商品调价：契约与执行器原生接入，写操作显式确认。
- 权限边界：仅自营账号可用；摇钱树/SCM 等非自营账号编辑由使用者自行处理，技能不代操作；首推调价/首推批量调价为用户红线禁区，不提供该 action。
- 核心增强（向后兼容）：执行器核心支持顶层数组 body（`--payload-file body.json`）、二进制导出直接落盘；审核族 4 个只读 action 显式覆盖为 False，避免被启发式误判为写操作。
- 索引重建，守门与自检通过，零账号明文。
- 交付前多轮交叉审计，召回补近义问法，核心正例零退化。

> 补记：verdict 现为四种（含 empty_query），以 references/commands.md 为准。

## v3.1.3（2026-12-12）榫卯改造阶段A落地
- A1 写者路径单点化：6 类文件名（inbox/archive/feedback/distilled/session/index_cache）收敛到 `resources/paths.py` 统一函数；写者侧全改、读侧 recall 冻结锚不动。
- A2 逻辑删除工具：新增 `evolution/runtime/disable.py`，tombstone 写 archive.json（本工具的过滤真相）、不物理删、无孤儿、可复活；幂等/不存在/dry_run/歧义全过。
- A3 schema_version 加性字段：经 ingest.normalize 唯一漏斗落盘，不参与 unit_id、存量不回填。
- 打分链未改动，召回零差异；新增删后与版本断言。

## v3.2.0（2026-12-12）路径与归档安全加固
- `paths.inbox_file` 限定纯 basename，阻断绝对路径与上级目录逃逸。
- `disable` 归档写入改为解析失败即停止、非数组拒绝；空标识拒绝、非字符串描述安全跳过。
- 清理未使用常量与变量；订正路径与归档注释。
- PRINCIPLES §8.1 增加版本号纪律（三段语义、每次变更必升版本）。

## v3.3.0（2026-12-12）归档防护覆盖与例外登记
- `session.correct` / `memos_client.cmd_distill` 归档写入补齐与 `disable` 一致的损坏拒绝逻辑，三个写者行为统一。
- PRINCIPLES §5 登记守门器读取取数核心的例外，标注静态守门覆盖范围。

## v3.4.0（2026-12-12）输出契约与文档纯净整改
- 检索结果增加 `reason` 字段，与 §6 输出契约一致。
- 变更记录按「改了什么、当前是什么」重写，去除实测快照数值、方案对比与包外路径引用。

## v3.5.0（2026-12-12）文档纯净整改闭环
- 变更记录只保留改了什么与当前形态。
- 文档守门扫描范围扩展至 .txt，补齐路径禁用词表。
- 检索输出与收割分支统一补齐输出契约字段，评测断言同步覆盖。

## v3.6.0（2026-12-12）变更记录全面纯净整改
- 历史条目只保留改了什么与当前形态。
- 收割分支与评测断言补齐输出契约字段。

## v3.7.0（2026-12-12）契约纯净整改收尾
- 契约与变更记录去除证据出处、快照数值与旧新对照，保留参数、字段、边界、口径等当前结论。

## v3.7.1（2026-12-12）纯净收尾
- 执行器元数据与变更记录去除取证出处与快照计数，索引重建收敛。

## v3.7.2（2026-12-12）执行器元数据出处清理
- 清除执行器 source 字段残留的取证出处标注。

## v3.7.3（2026-12-12）终审瑕疵清理
- 清理未用变量与伪注释；补全维护目录树与输出字段说明；文档守门覆盖 .json。

## v3.7.4（2026-12-12）文档字段示例对齐
- reason 字段示例与检索输出字面精确对齐。

## v3.8.0（2026-12-12）终审证据链补强
- eval 新增 reason 字面契约断言（78→79）；变异测试脚本与结果落盘可复现。

## v4.0.0（2026-12-12）阶段B全量事件化 · 七环闭环
- 新增 eventstore：append-only 事件日志、锁内读改写、纯函数投影、os.replace 原子落盘、schema upcast、全量重放。
- 新增 evolution_bridge：feedback→credit 桥接、disable 的 undo 回滚。
- 五写者改走事件通道；archive 三写者锁内读改写根治并发丢失；打分链未改。

> v4.1→v7.3 演进摘要（完整细节见 `version/VERSION.md`）：loader 层删除并入 L2 默认信息库 / L4 eventstore；结构库 v6 满库全量字段；三级检索改造；用户区物理分区 knowledge/meta。以下仅记本次审查修复。

## v7.3.1（2026-12-19）全技能审查修复
- 修 `建结构库.py --check`：判据由"空库纯净"改为"数据就绪"（随包满库不再误判 exit=4）；同步 5 处文档表述。
- 用户区物理分区文档订正：`data/inbox/` 单目录模型 → `data/knowledge/` + `data/meta/`（与 `resources/paths.py` 对齐）。
- 清当前态幽灵引用：adapter/sync 注释、EVOLUTION 目录与闭环状态节。
- 行为纠错，召回/路由/执行器零改；eval 79/79、check exit=0。

## v7.4.0（2026-12-19）复现级审查修复
- 隔离复现确证 8 项问题后修复（非推测）：sync 失败响应被当成功→两池清空；undo/credit/ingest 锁外读+整文件覆盖→并发丢更新；execute 路径无护栏→逃逸。
- 榫卯改造：四个写者统一走 `eventstore.mutate` 锁内读改写（与 disable 同构，不新增机制）；execute 复用 `paths.normalize_logical` + containment；eventstore 常量回归 paths 单一权威。
- 每项改动均隔离复现→修复→复测通过；eval 79/79、check exit=0。召回算法与路由裁决零改。

## v7.5.0（2026-12-19）线上库全面迁移
- 移除 lyzsk 公共池活跃调用（sync/read 改走 Supabase knowledge_items）；ops-pool 标 enabled=false 软删除，pool-api.md 留档停用。
- 新增 knowledge_sync.py（与 case_sync 同构）：增量拉取线上知识落 knowledge/online_knowledge.json，merge_file 保历史、source=online 参与召回；recall 冻结锚零改（宽松发现）。
- registry priority 改 supabase 优先；adapter.endpoint() 逻辑卸载返回线上库地址；文档同步；版本小版本升级。

## v7.6.0（2026-12-20）改名 + lyzsk 残留彻底清零
- 技能改名"乐药小助理"（SKILL.md name / manifest / README 三处一致）。
- 清理 lyzsk 公共池全部残留：client.py 删旧客户端函数族（406→136行，仅剩 Supabase/RPC）；registry.json 删 ops-pool 资产；删 pool-api.md（描述的函数已不存在）；eval 守门从"池地址单源"改为"无旧端点残留"（更严）。
- 旧行为全保留（被删均为零调用方死代码），仅更干净。
