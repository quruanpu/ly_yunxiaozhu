# scm_b订单 · SCM 订单列表（自营）

## 1. 基本信息

| 项 | 内容 |
|---|---|
| **适用权限** | 仅自营账号。摇钱树权限时 rows=0——那是账号不符，不是没数据 |
| **板块结构** | 1 份契约 `scm_b1订单列表.md`（订单列表业务对象）|
| **执行器结构** | `scripts/scm_b订单/scm_b1订单列表执行器.py`（40 action：查询/详情/发票/异常标签/导出/自定义导出/模板管理/证件/备注/快递等，详见契约与 `--list-actions`）|
| **字段规模** | 177 个顶层字段 + `orderDetails[]` 内 53 字段——用契约 §5 定位，别猜 |

## 2. 什么情况下使用

**业务本质**：客户在前端对链接下单或购物车付款后产生订单号，订单列表查**本店铺品种且已付款**的所有状态订单（实时——付款即入，未付款查不到）。既能查订单/客户/品种，也能查**业务员信息与客户联系方式**（药师帮业务员/乐药特推业务员——**只能在此查，其它板块查不到**）。默认按订单 ID、药店名称/客户编码、手机号、下单时间查；展开支持更多项，**药店 ID 默认不含，要查须显式勾选**。

| 信号 | 典型问法 | 用哪个 action |
|---|---|---|
| 订单列表/按状态筛 | "订单列表/待处理订单/订单数量统计/订单详情/订单导出明细" | `list` / `listCommon` |
| **客户业务员（唯一入口）** | "订单的药师帮业务员/KA业务员/业务BD/客户业务员" | `list` 搜客户 → **行内取** `salesName`/`salesPhone`（药师帮）、`leyoPartnerName`/`leyoPartnerPhone`（乐药特推）；点按钮零请求、纯弹窗展示行数据。**不要用 `getSalesmenUserInfo`**（那是当前商家自己的客服对接人）|
| 客户开票信息 | "开票信息/发票协议/电子发票/删除发票" | `getDrugstoreInvoiceInfo` / `getInvoiceAgreementInfo` |
| 订单数/详情 | "历史备注/查询快递/备注/申请报告未处理数" | `count` / `detail` |
| 行操作独立接口 | "查看证件/开票信息/电子发票/历史备注/查询快递/备注" | `getCertificateData` / `showInvoice` / `noteLog` / `orderNote` 等（见契约 §3.8）|
| 实时订单/融合状态 | "实时订单/发货仓列表/价格档位/查看药店证件" | `realTimeOrderInfo` / `fusedStatusInfo` |
| 发票信息/协议 | "自定义导出/导出模板有哪些/导出任务进度/取消导出任务" | `getDrugstoreInvoiceInfo` / `getInvoiceAgreementInfo` |
| 异常标签计数 | "超72小时未揽收/电汇待审核/异常标签" | `orderTopNums` / `getApplyDrugCheckData` 等 |
| 订单导出 | "导出订单明细/处理流水" | `export`（同步直接返回 xlsx，文件名叫 .csv 实为 xlsx）|
| 自定义导出/模板 | "自定义导出/导出模板/模板字段" | 先 `getEsQuery` 生成 `sqlParams` → `exportOrderData` 提交（异步 GBK CSV）→ `export_task_list` 轮询 → 下载；字段/模板用 `getOptionalFields` / `getSelectFields` / `getAllCustomizeTemplate` / `createTemplate` / `deleteTemplateById` / `getDefaultParamsDesc`。templateType：0订单明细/1处理流水/13快递信息/2自定义模板；支付方式 isDH：0全部/1电汇/155支付宝先采后付；模板字段见契约 §3.4 |
| 查看药店证件 | "查看药店证件/资质/执照" | `detail`（`/scm-order/drugstore/getCertificateData`）|
| 电汇待审核订单 | "电汇待审核订单/电汇审核" | `list` + `pay_on_cash=1`；计数 `getHandlingUrgeOrderCount` |
| 超72h/24h未揽收订单数 | "超72小时未揽收/超时订单/未揽收订单数" | `list` + `fast_status` 或 `orderTopNums`（返回 collectOver72h/collectOver24h）|
| 导出任务进度/取消 | "导出任务列表进度/取消导出任务" | `export_task_list` / `cancel_export_task` |
| 新增/删除导出模板 | "新增导出模板/删除导出模板" | `createTemplate` / `deleteTemplateById`（写操作须确认）|
| 发货仓列表 | "发货仓列表/仓库列表" | `getWarehouseListByProviderId` |
| 订单数量统计 | "订单数量统计/多少订单" | `count` / `list`（totalRecord）|
| 查看药店证件资质 | "查看药店证件/资质/营业执照" | `detail` |
| 超72h未揽收订单数 | "超72小时未揽收订单数/超时订单" | `list` + `fast_status` / `orderTopNums` |
| 导出模板清单 | "导出模板有哪些/导出模板列表" | `getAllCustomizeTemplate` |
| 申请报告未处理 | "申请报告未处理数/质检报告未上传" | `getApplyDrugCheckData` |
| 电汇待审核 | "电汇待审核订单/电汇审核" | `list` + `pay_on_cash` / `getHandlingUrgeOrderCount` |
| 价格档位 | "价格档位/价格类型" | `getPriceTypes` |

订单数量统计、多少订单、订单详情查询，走 scm_b订单板块。
客户业务BD/KA联系方式、药师帮业务员电话，走 scm_b订单列表行内字段。
查看药店证件资质、营业执照，走 scm_b订单的证件详情接口。
客户开票信息、发票协议查询，走 scm_b订单板块。
申请报告未处理数、异常订单标签计数，走 scm_b订单标签端点。
超72小时未揽收订单数、超时订单统计，走 scm_b订单 fast_status 与 orderTopNums。
电汇待审核订单查询，走 scm_b订单。
导出订单明细、导出订单处理流水，走 scm_b订单同步导出。
自定义导出订单、导出模板有哪些，走 scm_b订单自定义导出。
新增导出模板、删除导出模板、模板可选字段，走 scm_b订单模板管理。
导出任务列表进度、取消导出任务，走 scm_b订单导出任务端点。
实时订单融合状态查询，走 scm_b订单。
订单板块价格档位、发货仓列表查询，走 scm_b订单字典端点。

## 3. 什么情况下不能使用

| ❌ 本板块不适用 | 原因 |
|---|---|
| 摇钱树账号取订单 | 本板仅自营——摇钱树权限 rows=0 是权限隔离，不是数据缺失 |
| `total:0` 就判"没数据" | 先放宽 `--param start=`/`end=` 与 `tabProcessStatus`；实时账号无对应数据时为空属正常 |
| 凭字段名猜 178/54 字段语义 | 字段极多，按契约 §5 全量字段清单定位 |
| 把"导出订单明细"当"订单导出" | 两者是不同接口——别混用 |
| 以为所有导出都走任务链 | **导出订单明细/处理流水是同步直接返回 xlsx**（`export`，下载文件名后缀 .csv 但内容是 xlsx）；只有**自定义导出**（`exportOrderData`）才走异步任务链 |

## 4. 业务名词解释

> 两层：①核心名词（必懂）②主题词典（状态/发票/异常）。全量字段在契约 §5。

### 4.1 核心名词（必懂，取错就错）

| 名词 | 业务含义 / 口径边界 |
|---|---|
| **订单** | 药店向供应商下单并**付款**后的记录，含商品明细、收货、发票、物流；实时入表（付款即入），未付款/未下单查不到。查询日期范围很关键——默认**近 2 个月**（order_time 从 2 个月前到今天）|
| **药店 ID 查询** | 默认查询项**不含药店 ID**——要按药店 ID 查须显式勾选展开项，否则查不到（易错）|
| **融合状态（fusedStatusInfo）** | 供货融合状态（供货/待收/配送等）——是**状态信息**，不是列表筛选项 |
| **tabProcessStatus** | 订单内部状态页签 1~9：1待处理 2资质审核 3正在开单 4分拣中 5待配送 6配送中 8配送完成 9整单退款；**默认=1**。另有 `fast_status` 1~9 对应客户接受状态标签（超72h/超24h未揽收等）|
| **医械城拼团换购** | `insBundleDeputyFlag` 订单标志位，标识医械城拼团换购类型 |
| **营业执照名称 / 抬头** | 药店开票信息，发票相关字段 |
| **异步导出** | 自定义导出 `exportOrderData` 走任务链（GBK CSV），"导出订单明细"是同步 xlsx——两者形态与格式都不同；任务列表仅保留 24 小时，完成后 `qiniuUrl` 下载无需 Referer |

### 4.2 主题词典（状态/发票/异常）

| 词族 | 区别要点 |
|---|---|
| **状态页签** | tabProcessStatus 1~9，默认 1（待处理）——查不到先看是不是页签/时间范围太窄 |
| **发票信息** | getDrugstoreInvoiceInfo=开票信息、getInvoiceAgreementInfo=发票协议；营业执照名称/抬头是发票字段 |
| **异常标签** | getApplyDrugCheckData / getOrderInvApplyNotDoneCount / getOrderInvApplyPer / providerAbnormalOrderCount——异常与待处理计数 |

## 5. 未解答疑问（引导出口）

**什么情况才查**：
- 177 顶层字段 / 53 明细字段的精确定义 → 查 `scm_b1订单列表.md` §5（字段对照）
- 需要权威业务定义（订单状态/配送规则/发票制度）→ 查**乐药云智库**（`ly_b云智库/` 的 `search`）
- 字段定位 → `结构查询.py`（中英/别名定位）；字段语义以本文档字段章节为准

**护栏**：查文档是为了理解口径，不是跳过权限确认——本板仅自营、导出去任务链；查不到就如实说"未找到定义"，不凭字段名猜语义。
