# 每月销售目标 API（自营）

## 1. 文档信息

### 1.1 站点信息

| 项 | 值 |
|---|---|
| 系统 | 观远 BI（Guandata） |
| 板块名称 | 每月销售目标 |
| 页面 URL | `https://bi.leyopharm.com/page/id937d8832c7848fcb70a339` |
| 账号权限 | 仅自营 |
| 登录鉴权 | `python auth/bi_0登录器.py --reuse`（Cookie 通道；凭证已含 `x-dom-id`/`uIdToken`，执行器自动注入，无需手工拼头） |
| CLI 执行命令 | `python scripts/bi_a运营线/bi_a1每月销售目标执行器.py --list-actions`（查 action）<br>`python scripts/bi_a运营线/bi_a1每月销售目标执行器.py --action <name> --set k=v [--dry-run] [--out f]` |
| 说明 | 每月销售目标（bi_a运营线）；完整参数与限制见下文各章节 |

**补充**

> 仅自营可用。页面：`https://bi.leyopharm.com/page/id937d8832c7848fcb70a339`。  
> Cookie：`uIdToken`、`uIdToken.sig`；失效重定向 `/auth/index`。默认请求头：`x-dom-id: Z3VhbmJp`、`raw-backend-response: TRUE`、`content-type: application/json`。

### 1.2 文档全景图

| 层级 | 位置 | 内容 |
|---|---|---|
| 一级 | §2 | 信息查询 |
| 二级 | §2.1 | 页面初始化 |
| 二级 | §2.2 | 筛选器字典 |
| 二级 | §2.3 | 默认月份 |
| 二级 | §2.4 | 月度考核目标（复杂报表） |
| 二级 | §2.5 | 普通 CHART 卡取数 |
| 一级 | §3 | 业务操作 |
| 一级 | §4 | 数据导出 |
| 一级 | §5 | 字段对照 |
| 二级 | §5.1 | 筛选对象模板 |
| 二级 | §5.2 | 限制与错误 |
| 二级 | §5.3 | 辅助端点 |
| 一级 | §6 | 问题处理 |
| 二级 | §6.1 | 基本说明 |
| 二级 | §6.2 | 核心原则 |
| 二级 | §6.3 | 快速路由 |

## 2. 信息查询


### 2.1 页面初始化
| 接口 | 方法 | 用途 |
|---|---|---|
| `/api/page-v3?` | GET | 页面树 |
| `/api/page/id937d8832c7848fcb70a339` | GET | 页面完整定义：`cards/filterLayout/canExport`，本页 `canExport=true` |
| `/api/validate-token` | GET | 登录态校验 |
| `/api/bookmarks/{pgId}/list` | GET | 取数模板列表，本页当前为空 |

卡片总数 31：复杂报表 1、CHART 18、SELECTOR 7、TEXT 5。

### 2.2 筛选器字典
统一请求：

```json
{"fieldQuery":{"offset":0,"limit":1000,"search":""},"dynamicParams":[],"treeFilters":[],"filters":[],"layerTreeFilters":[]}
```

统一响应取 `response.count / exceedLimit / result[].value / displayValue / dvt`。

> **表说明**：本表是「标识 → ID」映射，**右列都是 ID（24 位十六进制），不是字段名**。
> `sourceCdId` = 选择器卡片 ID、`fdId` = 字段 ID、`目标卡` = 卡片 ID。
> 要**字段名**请查本节字段对照；ID 与字段名的对应见 `SKILL.md §标识符类型对照`。
| UI | sourceCdId | fdId | fdType | 候选数 | 目标卡 |
|---|---|---|---|---:|---|
| 主月份 | `ua071d4006e8b48aaa26706d` | `d7eae48bd61734138aa332d1` | STRING | 55 | `v1342...`、`g9a438...`、`a935...` |
| 店铺 | `nccb67a92434a4e759f763de` | `qb5f80c51566146148334c4a` | LONG | 1 | `g9a438...` |
| 项目 | `b0a8930ed34fe482595b49a3` | `a54bc05d51fca44bcb5606cc` | STRING | 7 | `i3ef4...` |
| 维度 | `q6e0665f9ac474198a07704f` | `j1a66b79f96954ee1b3ceb86` | STRING | 9 | `i3ef4...`、`g530...` |
| 子公司 | `cc97fdfdee0df4d729e2809f` | `jfd400b51cd53414ab8de56c` | LONG | 1 | `i3ef4...`、`g530...` |
| 普品月份 | `hd07e6c66d3474ce7b186819` | `e415592d094c942879326e4a` | STRING | 7 | `xc92...`、`m9bd...` |
| 集采月份 | `tdce077817e324bfb9c55645` | `a496ba70464934dcab34f70c` | DATE | 7 | `o95...`、`m3af...` |

候选值样例：主月份按报表期取；店铺取当前账号可见公司 id/名称（运行时从候选接口拿）；项目 `不含税收入/不含税边际利润额/占比分布`；维度 `KA-3000重点/KA-NKA/LKA/公司整体`。

### 2.3 默认月份
`POST /api/page/first-pick`

请求：`selectInfos[].cdId` + 六个空数组 `filters/treeFilters/dynamicParams/dynamicFieldFilters/combinationFilters/layerTreeFilters`。

返回：
- `ua071d...` → `["2026-11"]`
- `hd07e6...` → `["2026-11"]`
- `tdce077...` → `["2026-11-01"]`

### 2.4 月度考核目标（复杂报表）
`POST /api/complex-report-pro/v17ef9291c70d4a30afdfcc7/data`

请求骨架：

```json
{
  "childFilters": {
    "v1342b7a6a5534b2381bf56f": [{
      "name":"月份","fdId":"d7eae48bd61734138aa332d1",
      "dsId":"p77bc64fa3c0d4e42a210b4e",
      "cdId":"v1342b7a6a5534b2381bf56f",
      "fdType":"STRING","filterType":"IN","originFilterType":"IN",
      "sourceCdId":"ua071d4006e8b48aaa26706d",
      "filterValue":["2026-11","2026-10"],
      "displayValue":["2026-11","2026-10"]
    }]
  },
  "childTreeFilters": {},
  "dynamicParams": [],
  "childCombinationFilters": {},
  "rowExpand": null,
  "name": "月度考核目标"
}
```

响应是 xlsx 二进制：`content-type=application/vnd.openxmlformats-officedocument.spreadsheetml.sheet`，`content-disposition=attachment; filename="report.xlsx"`。

多月份：`filterValue/displayValue` 同步写数组，如 `["2026-11","2026-10"]`。  
月份+店铺：店铺写入 `childFilters` 的 `g9a438...` 目标，映射为 `name="店铺ID"`、`fdId=qb5f80c51566146148334c4a`、`fdType=LONG`、`filterValue=["<当前账号公司id>"]`、`displayValue=["<当前账号公司名>"]`。

### 2.5 普通 CHART 卡取数
所有 18 张 CHART 卡统一走：

`POST /api/data/{cdId}/data`

```json
{
  "filters": [], "treeFilters": [], "dynamicParams": [],
  "dynamicFieldFilters": [], "combinationFilters": [], "layerTreeFilters": [],
  "view": "GRAPH", "isUniversalStructure": false,
  "offset": 0, "limit": 200
}
```

| 场景 | cdId |
|---|---|
| 每月绩效考核目标 | `v1342b7a6a5534b2381bf56f` |
| P4边际利润率目标逻辑及测算1 | `g9a4387a410fe499f8b6576f` |
| 35客户2026年每月细分目标 | `i3ef4a98ae53c4c258a30c8d` |
| 35客户2026年汇总目标 | `g530790c0e9b04d82b4e78fb` |
| 集采年度目标-店铺指标 | `e552b491d288743dba05cb05` |
| 26年集采重点增长20厂牌 | `u78db0193c8c64e509c199eb` |
| 26年集采重点品目标 | `qb973438f7b82419fb4b4a22` |
| 26年4月集采重点品目标 | `n1eaa88c4c6b340c98de394c` |
| 26年4月集采重点20厂牌目标 | `t80bcc9f3d4db4e1389e34e9` |
| 普品50月度目标 | `xc92a667cbe20410791caad1` |
| 普品50月度目标-汇总 | `m9bdf3659aeca40d7a32b4e3` |
| 35重点客户月度目标 | `rcb0ac260053d4e31947b050` |
| 每月考核目标(新) | `a935affffd9f8426c809c0cf` |
| 26年5月集采重点20厂牌目标 | `c74a8f8b57e72440cbb7b7f1` |
| 26年5月集采重点品建议目标 | `k66bb5403e13f4575b956f8f` |
| 集采重点品建议目标 | `o95aa29fcb9d0484486fa528` |
| 集采重点20厂牌目标 | `m3afd12d758664ab0b1990da` |
| 20厂牌11月每周目标 | `m7e7fa20e05b44c94ac94f24` |

响应：`result=ok`；`response.chartMain`；`chartType=DATA_GRID/PIVOT_TABLE/DETAIL_TABLE`；`row.values/column.values/data[]`；`count/offset/limit/hasMoreData`；`limitInfo.dataLimit=20000`、`colLimit=100`；`hitCache`。计算用 `raw`，展示用 `display`。

## 3. 业务操作


| 操作 | 结果 |
|---|---|
| 月份多选 | 写 `childFilters[*].filterValue/displayValue`，点击查询后重发复杂报表 |
| 查询 | 重发当前复杂报表或 data/data |
| 清空 | 前端状态，无独立请求 |
| 快捷查询/筛选栏 | 前端状态，无独立请求 |
| 写操作 | 本页无业务写接口；不要直接写后台目标表 |

## 4. 数据导出


| 路线 | 接口 | 说明 |
|---|---|---|
| 月度考核目标 | `POST /api/complex-report-pro/v17ef9291c70d4a30afdfcc7/data` | 直接返回 xlsx，样本 11,644 字节 |
| 18 张 CHART 卡 | `POST /api/write/file/{cardId}?typeOp=EXCEL` | 全部支持；返回 `taskId/fileName/status` |
| 类型 | `typeOp=EXCEL/PDF/IMAGE/WORD` | 四种均成功提交任务 |
| 轮询 | `GET /api/task/{taskId}` | `PROCESSING → FINISHED`，取 `result.exportPath` |
| 预检 | `GET /api/export/file/excel/isFullData/{fileName}` | UI 预检 |
| 下载 | `POST /api/export/file/common/{taskId}` | 或直接用 `exportPath` |

导出菜单：`批量导出Excel / 导出为PDF / 导出图片 / 导出为Word`。菜单点击本身无独立请求。

#### 5.0 字段获取机制速查

**静态字段**（字段名固定，直接按名取）：
见 「5. 字段对照」。

**动态字段**（随账号/配置/页签变化）：
本文标注「**动态**」的字段项，需先调该行注明的字典/枚举接口取值后再用；
**不要硬编码**取值集合。

> 本速查只做索引，字段的完整含义与示例以正文各表为准。


## 5. 字段对照



> **字段定位**：本节字段可按名定位（语义以文档字段章节为准）：
> `python task/数据查询/查询引擎/结构查询.py --doc d_bi_a1每月销售目标 --limit 60`
> 筛选类字段（`src=数据源`）可直接放进 `filters[]`；卡片计算字段只用于取数返回（放 `zoneData`）。


##### 5.0.1 卡片字段数由**卡片设计**决定（不是裁剪）

> **关键事实**：BI 的 `/api/card/{cdId}/data` 返回的列数 = **该卡片在设计器里配的列数**。
> 执行器**不做任何裁剪**，但卡片本身就是有宽有窄。

| 卡片类型 | 典型字段数 | 例子 |
|---|---|---|
| **指标卡**（单值） | **1 ~ 3** | 「本月销售额」只有 1 个数字 |
| **轻表格** | 4 ~ 15 | 分区域小表 |
| **明细表** | 20 ~ 80 | 完整业务明细 |

**实测分布**（本技能 174 个有字段记录的 action）：
```text
min=1  P25=3  中位=8  P75=15  max=161
字段 ≤3 的 action：61 个
字段 ≤10 的 action：101 个
```

**看到字段少时怎么办**：
1. 先看文档里该 action 的**字段表**（本文档已列），确认上游本来就只有这些列
2. **不要**误判为「技能丢字段」，也不要为了"看起来完整"去补空字段
3. 需要更多维度时，用同看板下**列更多的卡片**（如明细卡），或换板块（SCM/PMS 列表接口是完整行）

**字段库（`结构查询.py`）的定位**：
它返回的是**字段元数据**（字段名/类型/所属卡片），**不含业务数据**，
**也不限制执行器返回哪些字段**——取数与字段库互不影响。


### 5.1 筛选对象模板

```json
{
  "name":"<targetField.name>","fdId":"<targetField.fdId>",
  "dsId":"<targetField.dsId>","cdId":"<targetCard.cdId>",
  "fdType":"<targetField.fdType>","metaType":"<targetField.metaType>",
  "filterType":"IN","originFilterType":"IN",
  "sourceCdId":"<selectorCdId>",
  "filterValue":["v1","v2"],"displayValue":["v1","v2"]
}
```

### 5.2 限制与错误

| 项 | 结论 |
|---|---|
| `view` | 省略 / `GRAPH` / `GRID` 均 200；`TABLE` → 500 / `5001` |
| `limit` | `1/200/10001` 均 200；默认 200；`dataLimit=20000`、`colLimit=100` |
| 空数组 | 可省；空 body `{}` 不规范 |
| 批量值 | 复杂报表 `1/2/10/55/5000/50000` 个值均 200；`50000` 安全边界 |
| `5001` | 非法 `filterType`、`view=TABLE` 可触发；响应 `error.status/message/detail.notifyType` |
| `1002` | 无效卡片 → `找不到相关卡片` |
| `40001` | 本页无真实证据，不是有效成功码 |
| 登录失效 | 重定向 `/auth/index`，重新扫码 |

### 5.3 辅助端点
`GET /api/domain/setting/operations`、`GET /api/user/profile`、`GET /api/resource-authenticate/batch-get-resource-permission` 可用；非取数主链。

## 6. 问题处理


### 6.1 基本说明

若遇多轮思考且询问用户依旧无法解决的问题，则使用 GitHub 上的 **Scrapling** 项目对**目标站点**进行逆向分析：优先下载其源码，梳理其依赖以及被依赖的全景链路；然后从其前端开始拆解，逐步延伸到后端服务器、数据库等，梳理整个网页默认加载的、以及需要进一步跳转才能加载的静态与动态文本，和所有交互控件（查询按钮、分类按钮、导出按钮等各类功能按钮）对应的接口及其参数与限制。

同时建立本次用户、Agent 的会话记录文档：一边记录关键点，一边设计分析计划，一边自我审查；然后按分析计划进行分析，并规划、编写 API 文档；进一步设计测试，测试所编写 API 文档的接口与参数是否完整（按「站点信息、信息查询、业务操作、数据导出、字段对照、问题处理」六段核对），并按「用户易读、Agent 易用、链路优异」进行多维度评分与完善，最后交付用户。

### 6.2 核心原则

1. **鼓励多思考，不轻易放弃**：缺什么补什么，包括环境依赖、辅助工具等，都可自行规划。
2. **优先下载源码分析**：特别注意需要二次、三次等多次跳转才能获取的内容。
3. **源码无法分析时直接调起浏览器做 UI 实测**：不要遗漏任何界面及其子界面（二级、三级等）与多次跳转界面的功能。
4. **不重复分析，避免全量分析**：按需精准分析——仅在证实某部分不完善或确有问题时，才针对该部分取证。
5. **需要登录时告知用户**：不擅自绕过鉴权或伪造凭证。
6. **用户有单独要求时，按用户要求处理**。
7. **第一性原理**：具备针对性，有轻重、有计划执行，多维测试、严格校验。
8. **直到有 100% 把握**：保证 100% 接口及参数清晰、完善，再交付。


### 6.3 快速路由


| 用户意图 | 直接看 | 主接口 |
|---|---|---|
| 页面/卡片有哪些 | 1.1 | `GET /api/page/{pgId}` |
| 月份/店铺/项目/维度/子公司候选值 | 1.2 | `POST /api/selector/{cdId}/data` |
| 默认月份 | 1.3 | `POST /api/page/first-pick` |
| 月度考核目标查询/多月份查询 | 1.4 | `POST /api/complex-report-pro/v17ef9291c70d4a30afdfcc7/data` |
| 其它卡片取数 | 1.5 | `POST /api/data/{cdId}/data` |
| 筛选/查询/清空 | 2 | 前端状态 + 1.4/1.5 |
| 导出 xlsx/PDF/图片/Word | 3 | 1.4 直出或 `write/file` 任务链 |
| 字段/错误码/限制 | 4 | — |
