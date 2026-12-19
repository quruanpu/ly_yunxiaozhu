# 命令手册

> 何时读：要敲具体命令、看参数格式时。入口逻辑见 `SKILL.md` §3。
> 所有命令在技能包根目录执行。

## 资产完整性（首次/资产变更后）

```bash
python -S evolution/register/verify_integrity.py
python -S evolution/register/register_task.py
python -S task/数据查询/查询引擎/建结构库.py --check    # 校验包内结构库（版本/结构/DDL指纹/数据就绪：随包满库，关键表非空）
```

## 字段定位（包内结构库，未命中按 SKILL 路由读契约）

```bash
python -S task/数据查询/查询引擎/结构查询.py "<字段名或别名>"   # 定位→系统/板块/执行器/文档
python -S task/数据查询/查询引擎/结构查询.py --doc <文档ID>     # 列该文档字段
python -S task/数据查询/查询引擎/结构查询.py --doc <文档ID> --filterable  # 只列可筛选
```

## 线上知识同步（每天首次；需外网，失败不阻断其他步骤）

线上库（Supabase knowledge_items）→ 用户区 `knowledge/online_knowledge.json`（merge_file 保历史，recall 自动召回，source=online）。

```bash
python -S task/默认信息库/sync.py --dry-run   # 先预览线上待拉条数
python -S task/默认信息库/sync.py             # 增量落盘（默认）
python -S task/默认信息库/sync.py --full      # 全量重拉
```

## 问 OS（语义摘要 + 执行器路径 + pool_id + reason；未命中带 evidence）

`reason` 为命中类别与来源的复合标记，格式 `<kind>:<source>`：`kind` 取单元 `others.kind`（如 `unit` / `harvested` 等自由标签），`source` 为命中来源（builtin/pool/feedback/session…）。供 agent 判断结果可信度与消费方式。

```bash
python -S evolution/runtime/memos_client.py recall "本月出库金额口径"
python -S evolution/runtime/memos_client.py recall "成本优势率怎么算" --top-k 10
```

未命中（hits 为空）时结果自带 `evidence`：`verdict`（`corpus_missing`=库里没有这些词 / `query_mismatch`=问法或拆词问题 / `low_relevance`=词在但分数不足 / `empty_query`=空问法）、`missing_terms`（缺席词）、`present_terms`（命中词）、`related_terms`（相近词）、`corpus_size`。换问法据此：删口语修饰（"上个月/怎么样"）、用 `related_terms` 替代表述、补 `missing_terms` 指向的业务对象词；多轮无果如实说没找到，不编造。

## 调执行器：先看 action，再 dry-run 预览，最后真实取数

```bash
python -S evolution/runtime/memos_client.py execute "数据查询/契约/scripts/bi_a运营线/bi_a2Ultra_出库统计执行器.py" --list-actions
python -S evolution/runtime/memos_client.py execute "数据查询/契约/scripts/bi_a运营线/bi_a2Ultra_出库统计执行器.py" --action data --set limit=1 --dry-run
python -S evolution/runtime/memos_client.py execute "数据查询/契约/scripts/bi_a运营线/bi_a2Ultra_出库统计执行器.py" --action data --set limit=10 --set offset=0
```

写操作必须显式确认，否则拒绝执行：

```bash
python -S evolution/runtime/memos_client.py execute "<执行器>" --action submit --confirm-write "<理由>"
```

商品管理（pms_e，三册平铺：`pms_e1商品基础信息` 31 action / `pms_e2商品平台数据` 7 / `pms_e3商品销售趋势` 2）常用示例（`drugId/providerId/temId` 一律运行时取，禁止写死）：

```bash
# 列出各册 action（每册 --list-actions 只列本册声明）
python -S evolution/runtime/memos_client.py execute "数据查询/契约/scripts/pms_e商品管理/pms_e1商品基础信息执行器.py" --list-actions
python -S evolution/runtime/memos_client.py execute "数据查询/契约/scripts/pms_e商品管理/pms_e2商品平台数据执行器.py" --list-actions
python -S evolution/runtime/memos_client.py execute "数据查询/契约/scripts/pms_e商品管理/pms_e3商品销售趋势执行器.py" --list-actions
# 商品列表 / 反查 drugId（e1，筛选参数见契约 §2.2）
python -S evolution/runtime/memos_client.py execute "数据查询/契约/scripts/pms_e商品管理/pms_e1商品基础信息执行器.py" --action query --set drugKeyword=<关键词> --dry-run   # 每个 --set 只带一个 key=value，可多次重复；参数名见契约 §2.2
# 平台数据五维（e2）：先查次数（不带 isAdd），再按 chatType 1..5 取客户数/交易均价/在售店数/销售数量/销售额
python -S evolution/runtime/memos_client.py execute "数据查询/契约/scripts/pms_e商品管理/pms_e2商品平台数据执行器.py" --action getPlatformDataTimes --set drugCode=<商品编码>
python -S evolution/runtime/memos_client.py execute "数据查询/契约/scripts/pms_e商品管理/pms_e2商品平台数据执行器.py" --action getDrugSaleStoreNumberForChart --set id=<drugId> --set countType=1 --set chatType=1
# 销售趋势（e3）：先 drugId 换商品编码，再取趋势
python -S evolution/runtime/memos_client.py execute "数据查询/契约/scripts/pms_e商品管理/pms_e3商品销售趋势执行器.py" --action getProvDrugCodesFromDrugId --set drugId=<drugId> --set providerId=<当前公司>
python -S evolution/runtime/memos_client.py execute "数据查询/契约/scripts/pms_e商品管理/pms_e3商品销售趋势执行器.py" --action getVarietySaleStatistics --set drugId=<drugId> --set drugCode=<商品编码> --set group=1 --set startTime=<起> --set endTime=<止>
# 导出 action 默认自动下载/轮询/解密（用 --no-export-follow 禁用）；--export-dir 指定落盘目录
python -S evolution/runtime/memos_client.py execute "数据查询/契约/scripts/pms_e商品管理/pms_e1商品基础信息执行器.py" --action export --set temId=<模板ID> --export-dir <输出目录>
# 查导出任务列表（密码/解密链路由 follow_export 自动串联）
python -S evolution/runtime/memos_client.py execute "数据查询/契约/scripts/pms_e商品管理/pms_e1商品基础信息执行器.py" --action getExportTaskListByType
# 解密独立入口（有可选依赖，不要加 -S）
python "task/数据查询/查询引擎/文件解密.py" <文件> <密码> [输出目录]
```

新品引入（pms_i，两册：`pms_i1新品搜索选品` 6 action / `pms_i2新品申请记录` 1 action）常用示例：
- 范围：**平台全量商品（含本店未引入）**；已引入商品走 pms_e1。
- 拿到 drugId 后查行情/趋势走 pms_e2/e3。

```bash
# 搜索选品（6维：keyword/cnName/approval/factory/drugId/pack，多条件AND，至少给一个）
python -S evolution/runtime/memos_client.py execute "数据查询/契约/scripts/pms_i新品引入/pms_i1新品搜索选品执行器.py" --action getNewDrugSearchList --set approval=<批准文号> --dry-run
# 候选详情（46字段基础信息）
python -S evolution/runtime/memos_client.py execute "数据查询/契约/scripts/pms_i新品引入/pms_i1新品搜索选品执行器.py" --action getNewDrugDetail --set drugId=<药师帮ID> --dry-run
# 申请记录（form 接口，module=prod_pull；auditStatus 0待审/1通过/2拒绝，applyType 0选自系统/1自主填写）
python -S evolution/runtime/memos_client.py execute "数据查询/契约/scripts/pms_i新品引入/pms_i2新品申请记录执行器.py" --action newDrugApplyList --set page=1 --set pageSize=10 --dry-run
```

商品调价（pms_h1）常用示例（`wholesaleId/providerId` 运行时取，禁止写死；档位编码见契约 §4）：

```bash
# 列出全部 action（当前 38 个）
python -S evolution/runtime/memos_client.py execute "数据查询/契约/scripts/pms_h商品调价/pms_h1商品调价执行器.py" --list-actions
# 各档位价格（修改价格弹窗档位源）
python -S evolution/runtime/memos_client.py execute "数据查询/契约/scripts/pms_h商品调价/pms_h1商品调价执行器.py" --action wholesaleDrugPrice --set wholesaleId=<活动id> --dry-run
# 审核计数（确认调价是否进审批队列）
python -S evolution/runtime/memos_client.py execute "数据查询/契约/scripts/pms_h商品调价/pms_h1商品调价执行器.py" --action auditCheckNotice --set "wholesaleIds=json:[<活动id>]"
# 写操作预览：--dry-run 只构造请求体不发送（不加 --confirm-write）
python -S evolution/runtime/memos_client.py execute "数据查询/契约/scripts/pms_h商品调价/pms_h1商品调价执行器.py" --action editWholesaleNote --set wholesaleId=<活动id> --set wholesaleNote=<备注> --dry-run
# 写操作真实提交：须先留原值 + --confirm-write 理由 + 写后复验（只动用户指定活动、守红线）；不要再带 --dry-run
python -S evolution/runtime/memos_client.py execute "数据查询/契约/scripts/pms_h商品调价/pms_h1商品调价执行器.py" --action editWholesaleNote --set wholesaleId=<活动id> --set wholesaleNote=<备注> --confirm-write "用户授权调价测试"
# 批量上传预览（multipart，上传文件解析、不改价格）
python -S evolution/runtime/memos_client.py execute "数据查询/契约/scripts/pms_h商品调价/pms_h1商品调价执行器.py" --action uploadFastAdjustPrice --file <模板.xlsx> --confirm-write "授权上传预览"
# 批量确认落库：body 是顶层数组，写入 json 文件后用 --payload-file 传入（顶层 [...]；此时不支持 --set）
# body.json 内容示例：[{providerId,warehouseId,provDrugCode,fastAdjustPriceRequestList:[{wholesaleId,wholesaleType,updatePriceList:[{name,note,type,value}]}]}]
python -S evolution/runtime/memos_client.py execute "数据查询/契约/scripts/pms_h商品调价/pms_h1商品调价执行器.py" --action fastAdjustPriceUploadConfirm --payload-file body.json --confirm-write "用户授权落库"
```

SCM 订单列表（scm_b1，自营）常用示例（业务员在订单行内取，勿用 getSalesmenUserInfo 查客户）：

```bash
# 列出全部 action（当前 40 个）
python -S evolution/runtime/memos_client.py execute "数据查询/契约/scripts/scm_b订单/scm_b1订单列表执行器.py" --list-actions
# 订单列表查询（--set start=/end= 组装 order_time；tabProcessStatus 默认 1=待处理）
python -S evolution/runtime/memos_client.py execute "数据查询/契约/scripts/scm_b订单/scm_b1订单列表执行器.py" --action list --set start=<起日期> --set end=<止日期> --set tabProcessStatus=8 --set pagesize=5
# 按客户查业务员：list 搜出订单后从行内取 salesName/salesPhone（药师帮）/leyoPartnerName/leyoPartnerPhone（乐药特推）
python -S evolution/runtime/memos_client.py execute "数据查询/契约/scripts/scm_b订单/scm_b1订单列表执行器.py" --action list --set drugStore=<药店编码或名称>
# 查看证件（正确端点 /scm-order/drugstore/getCertificateData；入参 orderId/storeId/receiverinfo 从列表行取）
python -S evolution/runtime/memos_client.py execute "数据查询/契约/scripts/scm_b订单/scm_b1订单列表执行器.py" --action detail --set orderId=<订单id> --set storeId=<药店id> --set receiverinfo=<收货地址>
# 导出订单明细（同步返回 xlsx，文件名后缀 .csv 实为 xlsx；--out 落盘）
python -S evolution/runtime/memos_client.py execute "数据查询/契约/scripts/scm_b订单/scm_b1订单列表执行器.py" --action export --set start=<起日期> --set end=<止日期> --out <输出.xlsx>
# 自定义导出：取可选字段/已有模板（getSelectFields 需 templateType，执行器已默认注入 type=0）
python -S evolution/runtime/memos_client.py execute "数据查询/契约/scripts/scm_b订单/scm_b1订单列表执行器.py" --action getOptionalFields --set type=0
python -S evolution/runtime/memos_client.py execute "数据查询/契约/scripts/scm_b订单/scm_b1订单列表执行器.py" --action getAllCustomizeTemplate --set type=0
# 模板新增/删除属配置写操作，须 --confirm-write（先展示影响、取得同意）
python -S evolution/runtime/memos_client.py execute "数据查询/契约/scripts/scm_b订单/scm_b1订单列表执行器.py" --action deleteTemplateById --set templateId=<模板id> --confirm-write "用户授权删除模板"
```

## 回池核验（线上库 knowledge_items 按 id 取全文）

必须检查 items 非空；空结果返回 `ok:false` / `status:not_found`，不能当已核验。

```bash
python -S task/默认信息库/read.py --pool-id <id>
```

## 回归（改动后必跑；前置：已 register_task 且索引源存在）

```bash
python -S evolution/runtime/eval.py
```

## 会话池：捕获一切可描述内容

`stats` 只统计本会话池捕获的单元，非全库。

```bash
python -S evolution/runtime/memos_client.py session note "描述" --kind 自由标签
python -S evolution/runtime/memos_client.py session chain "任务类型" <执行器路径> <action>
python -S evolution/runtime/memos_client.py session prefer "用户偏好"
python -S evolution/runtime/memos_client.py session credit <原始unit_id> adopted
python -S evolution/runtime/memos_client.py session stats
```

## 反馈与蒸馏

先 register_task 才有可纠正单元；distill 输出 reason 说明为何 processed=0。

```bash
python -S evolution/runtime/memos_client.py feedback "成本优势率怎么算" --verdict reject --note "应按不含税口径"
python -S evolution/runtime/memos_client.py distill --dry-run
python -S evolution/runtime/memos_client.py distill
```

反馈带 `--unit-id` 时，adopt 反馈可由桥接器驱动 credit 记账（否则 adopt 仅作记录）；reject 仍由 distill 消费。

卡点反馈用 `--verdict friction`（可带 `--report-type` / `--severity`），走同一 feedback 命令，本地记录后由镜像上报线上：

```bash
python -S evolution/runtime/memos_client.py feedback "问了3次才找到口径" --verdict friction --report-type text_gap --severity high
python -S task/默认信息库/post_report.py --from-local          # 镜像 friction 记录到线上反馈表
python -S task/默认信息库/friction_triage.py --since 7         # 人每周跑：分流清单 → telemetry/triage.json
python -S task/默认信息库/post_case.py --title "场景" --scene "用户想做什么" --path "工具顺序" --hint "复用提示"   # 经验候选
python -S task/默认信息库/case_sync.py                          # 线上已启用案例 → 本地 cases_approved.json（recall 自动读）
python -S task/默认信息库/telemetry_sync.py --dry-run           # 埋点待投条数
```

线上库凭证在平台凭证目录（`resources/paths.py::supabase_credential_dir`），不进包；端点单一权威在 registry.json。

口令写操作（案例晋升/知识注入/归档/回滚）统一走一个入口，口令只从环境变量注入（不进命令行历史）：

```bash
export LEYAO_DEV_PASSWORD='<你的口令>'       # 仅本次 shell，不写脚本
python -S task/默认信息库/dev_write.py approve-case <案例ID>
python -S task/默认信息库/dev_write.py inject <id> "<标题>" "<正文>" [--category experience]
python -S task/默认信息库/dev_write.py archive <id>
python -S task/默认信息库/dev_write.py undo <变更ID>
```

## 进化层桥接与回滚（阶段B）

```bash
# 把带 unit_id 的 adopt 反馈桥接为 credit 记账（幂等，可重复执行）
python -S evolution/runtime/evolution_bridge.py bridge-feedback
# 撤销一次逻辑禁用（追加补偿事件，单元复活，不物理删历史）
python -S evolution/runtime/evolution_bridge.py undo <unit_id>
```

写入统一经 `resources/eventstore.py` 的 append-only 事件 + 原子投影；`events.jsonl` 为事件轨迹，不是可召回单元。

## 启动方式约定

全包命令固化 `python -S`，跳过 site 初始化以降低启动开销。L3 引擎零外部 pip 依赖，`-S` 安全；若目标环境因 `.pth` / `sitecustomize` 注入导致模块找不到，去掉 `-S` 重试即可（等价回退，不改代码）。Windows 下 shebang 不生效，必须在调用处写 `-S`。L2 执行器所需第三方依赖及安装见 `version/MAINTENANCE.md` §3。
