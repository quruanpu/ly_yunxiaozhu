# Ultra_出库统计 API（自营）

## 1. 文档信息

### 1.1 站点信息

| 项 | 值 |
|---|---|
| 系统 | 观远 BI（Guandata） |
| 板块名称 | Ultra_出库统计 |
| 页面 URL | `https://bi.leyopharm.com/` |
| 账号权限 | 仅自营 |
| 登录鉴权 | `python auth/bi_0登录器.py --reuse`（Cookie 通道；凭证已含 `x-dom-id`/`uIdToken`，执行器自动注入，无需手工拼头） |
| CLI 执行命令 | `python scripts/bi_a运营线/bi_a2Ultra_出库统计执行器.py --list-actions`（查 action）<br>`python scripts/bi_a运营线/bi_a2Ultra_出库统计执行器.py --action <name> --set k=v [--dry-run] [--out f]` |
| 说明 | Ultra_出库统计（bi_a运营线）；完整参数与限制见下文各章节 |

**补充**

> 仅自营可用。页面：`a71ab51244ebd4a9296aa4de`；卡片：`v37695c5612944a7baa0c6fa`；数据集：`ebc37edf77c8540cdad40b62`。  
> Cookie：`uIdToken/uIdToken.sig`；请求头：`x-dom-id: Z3VhbmJp`、`raw-backend-response: TRUE`、`user-id: TFkxMTE0MTk=`（如需）。

### 1.2 文档全景图

| 层级 | 位置 | 内容 |
|---|---|---|
| 一级 | §2 | 信息查询 |
| 二级 | §2.1 | 核心取数 |
| 二级 | §2.2 | 普通筛选器字典 |
| 二级 | §2.3 | 区域树 |
| 一级 | §3 | 业务操作 |
| 一级 | §4 | 数据导出 |
| 一级 | §5 | 字段对照 |
| 二级 | §5.1 | 40 个筛选项 |
| 二级 | §5.2 | 聚合维度（50，速查） |
| 二级 | §5.3 | 计算指标（33，速查） |
| 二级 | §5.4 | zoneFilter 契约 |
| 二级 | §5.5 | 字段口径速查 |
| 二级 | §5.6 | 限制、错误与裁决 |
| 一级 | §6 | 问题处理 |
| 二级 | §6.1 | 基本说明 |
| 二级 | §6.2 | 核心原则 |
| 二级 | §6.3 | 快速路由 |

## 2. 信息查询


### 2.1 核心取数
`POST /api/card/v37695c5612944a7baa0c6fa/data`

最小骨架：

```json
{
  "offset":0,"limit":50,
  "filters":[{"name":"出库日期","fdId":"t4115ca5bb1574cb39287216","dsId":"ebc37edf77c8540cdad40b62","cdId":"v37695c5612944a7baa0c6fa","fdType":"DATE","filterType":"BT","originFilterType":"BT","sourceCdId":"m9783f8136104467aae363d3","filterValue":["2026-11-01","2026-11-17"],"macroName":"本月到昨天","displayValue":[]}],
  "treeFilters":[],"dynamicParams":[],"dynamicFieldFilters":[],"combinationFilters":[],"layerTreeFilters":[],
  "headerSortings":null,"rowExpand":null,"sorting":[],
  "name":"自助查询结果-每天9点前更新至昨天数据",
  "zoneFilter":{"zoneData":{"row":[{"fdId":"t4115ca5bb1574cb39287216","name":"出库日期","fdType":"DATE","metaType":"DIM"}],"column":[],"metric":[{"fdId":"j0e16b46f641d4dfa9dd7a3c","name":"含税金额","fdType":"DOUBLE","metaType":"METRIC","aggrType":"SUM"}],"sorting":[]}},
  "taskRequestId":"<随机串>"
}
```

> **默认日期（必带）**：用户未指定日期时，注入「出库日期 本月第一天 → 昨天」（闭区间，上海时区）。执行器已用动态占位 `@month_start`/`@yesterday` 自动计算，禁止写死固定日期。
>
> **`zoneData.row/metric` 不能为空**：两者皆空即走明细，数据量会冲到 100MB+ 并返回 `14001 卡片查询数据量已超 120MB 限制`。执行器默认取「出库日期 × 含税金额」聚合视图；跨度 >31 天时建议把 `row` 换成月粒度维度（`出库月份`）以进一步降算力。
>
> **超时**：本卡 `slowTaskFlag=true`（服务端预计 ~168s），执行器默认 `timeout=130`；服务端仍返回 `40002 TASK.cancelTimeout` 时按 `agent_narrow` 缩小日期或维度。

响应：`result=ok`；`response.chartMain`；`row.values/column.values/data[]`；`count/offset/limit/hasMoreData`；`limitInfo.colLimit=100`；`hitCache`。计算用 `raw`，展示用 `display`。

**真实样例（2026-12-02 实测，默认聚合视图 出库日期 × 含税金额）**：
- `chartMain.row.meta[]` = `[{title:"出库日期", fdType:"DATE"}]`
- `chartMain.row.values[]` = `[[{title:"总计",isGrandtotal:true}], [{title:"2026-12-01"}]]`
- `chartMain.data[][].v` = `[[3707675.65],[3707675.65]]`（即昨天含税金额）
- `count=2 / hasMoreData=false / hitCache=true / limitInfo.colLimit=100`

⚠ **本板是透视表结构**（`row.values`+`column.meta`+`data[][].v`），**与 bi_b 摇钱树的 `meta.series[].cols[].value` 不同**，解析别套错。

**账号隔离（实测 1004）**：本卡有**卡级授权**——运营部权限可取（`data`/`selectors` ok）；摇钱树项目部权限取本卡返回 `error.status=1004 无权访问`（即使该账号能取 bi_b 项目部看板）。网上的"任何 BI 凭证都能取通用卡"说法不成立——**按账号权限类型选板块**：通用出库→本板+运营部权限；项目部看板→bi_b+项目部权限。

### 2.2 普通筛选器字典
`POST /api/selector/{cdId}/data`

```json
{"fieldQuery":{"offset":0,"limit":1000,"search":""},"dynamicParams":[],"treeFilters":[],"filters":[],"layerTreeFilters":[]}
```

响应取 `response.count/exceedLimit/result[].value/displayValue/dvt`。  
`search/limit/offset` 当前生效；候选字典单次最多 1000，`count/exceedLimit` 仍按全量口径。

### 2.3 区域树
`POST /api/treeSelector/oe30aa7b5f0424f8791873ce/data`

- 空体：200，`count=1000`、`exceedLimit=true`。
- `{"search":"重庆"}`：200，`count=51`。
- 主卡过滤不要塞 `filters[]`，用 `treeFilters[]`：
  `values=[[省,市,区],...]`；`fields` 三层来自页面定义；实测 2 条路径成功。
- 直辖市路径：`["重庆市","重庆市","渝中区"]`。

## 3. 业务操作


| 操作 | 契约 |
|---|---|
| 日期快捷 | `BT` 两值 + `macroName`；如“本月到昨天/昨天/最近7天/最近30天/最近90天/本周到昨天/本年到昨天”；支付日期同理但只有 5 项 |
| 普通多选 | `列表全选/排除/已选/查看/批量粘贴/确定`；写 `filterValue[] + displayValue[]` |
| 布尔单选 | 是否3K/5W/3K5W：`全部/0/1`；是否促销补贴：`全部/否/是`；UI 单选，API 可容忍数组 |
| 字段配置 | 弹窗内 83 个 `checkbox_*`；配置不单独发请求，最终写入 `zoneFilter.zoneData.row/metric` |
| 高级排序 | 左侧字段 + 齿轮菜单（升序/降序）+ 确定；新增排序项写入 `zoneFilter.zoneData.sorting`，如 `ordering='asc'` |
| 查看详情 | 前端读取卡片文本，无独立接口 |
| 清空 | 前端状态，无独立请求 |
| 取数模板 | 应用模板会改写 filters/zoneData；写接口族见下 |

模板接口族：`GET /api/bookmarks/{pgId}/list`；`POST /api/bookmarks/add|rename|update|reorder|default|public-change|{bmId}/delete`。  
创建模板：`resourceId=a71ab51244ebd4a9296aa4de`、`resourceType=CUSTOM_REPORT`、`setting`、`isPublic=false`；`add → list 7→8 → delete → list 8→7` 已闭环验证。写操作执行前需用户确认。

## 4. 数据导出


四步：

1. `POST /api/write/file/v37695c5612944a7baa0c6fa?typeOp=EXCEL`  
   请求体与 card/data 基本相同，额外 `saveFilters:false`；返回 `taskId/fileName/status`。
2. `GET /api/task/{taskId}`：`PROCESSING → FINISHED`，取 `result.exportPath`。
3. `GET /api/export/file/excel/isFullData/{cardId}_{taskSuffix}`：返回 `fullNormal/fullPivot/fullCSV`；`normalLimit=800000`、`pivotLimit=500000`、`csvLimit=800000`。
4. `POST /api/export/file/common/{taskId}`：`downloadFileName/time/fileNameWithTime`；或直接下载 `exportPath`。

规则：
- 本卡禁止无筛选导出：全量 50×33 透视会长时间 `PROCESSING`。
- 带日期筛选约 90s `FINISHED`；带 `filters + zoneFilter` 自选聚合也约 90s `FINISHED`。
- 明细导出剥离 `zoneFilter`；聚合导出复用完整 `zoneFilter.zoneData`。
- 多值导出实测：`filterValue=["星期一","星期二"]` → `FINISHED` → 下载 69,464 字节 xlsx。

#### 5.0 字段获取机制速查

**静态字段**（字段名固定，直接按名取）：
见 「5. 字段对照」。

**动态字段**（随账号/配置/页签变化）：
本文标注「**动态**」的字段项，需先调该行注明的字典/枚举接口取值后再用；
**不要硬编码**取值集合。

> 本速查只做索引，字段的完整含义与示例以正文各表为准。


## 5. 字段对照


> **字段定位**：本节字段可按名定位（语义以文档字段章节为准）：
> `python task/数据查询/查询引擎/结构查询.py --doc d_bi_a2Ultra_出库统计 --limit 60`
> 筛选类字段（`src=数据源`）可直接放进 `filters[]`；卡片计算字段只用于取数返回（放 `zoneData`）。

### 5.1 40 个筛选项

规则：34 个多选/树多选 + 4 个布尔单选 + 2 个日期快捷。  
`IN`：普通多选，`filterType=IN`。`BT`：日期区间，2 个边界值。`TREE`：区域树。

> **表说明**：本表是「标识 → ID」映射，**右列都是 ID（24 位十六进制），不是字段名**。
> `sourceCdId` = 选择器卡片 ID、`fdId` = 字段 ID、`目标卡` = 卡片 ID。
> 要**字段名**请查本节字段对照；ID 与字段名的对应见 `SKILL.md §标识符类型对照`。
| 控件 | sourceCdId | 类型 |
|---|---|---|
| 出库日期 | `m9783f8136104467aae363d3` | BT |
| 支付日期 | `d07a25ed6817d42a98f4747a` | BT |
| 省份-城市-区 | `oe30aa7b5f0424f8791873ce` | TREE |
| 省内外 | `u6359e3dc59334e7ca7db24d` | IN |
| 客户类型 | `d9e4ee1942f5747babcc7cee` | IN |
| 业务类型 | `ee97e898a34434fd0ba17be9` | IN |
| 活动类型 | `u308da1e08a3843af8c17f8f` | IN |
| 环数标签 | `uba63a7866c8748da8915ce0` | IN |
| 单据类型 | `x73ba0e92f4f14e48ab8471b` | IN |
| 子公司 | `l829dbf4a20044693ab88cc9` | IN |
| ERP商品编码 | `qdcc22aa399934e0b80209ff` | IN |
| 批次 | `c92a864e61a1c4a0d8fa671d` | IN |
| spuid | `ra8865866e3f0420d84a3628` | IN |
| 厂牌 | `r91aebc112bac4a30bb49813` | IN |
| 乐药编码 | `o77289361d4514b42a6c73c9` | IN |
| 仓库名称 | `dfca9dc1e9e0b4388ad28078` | IN |
| 商品名称 | `d0c349f33cf574513b2fd071` | IN |
| 通用名 | `tb000c70893c04608b5a9a9a` | IN |
| 药店id | `c4b94d5e3cc3145ce8c905d1` | IN |
| 客户编码 | `ff17ebcf885dd4f74aaf80dd` | IN |
| 客户名称 | `cec3399458be84b7e870088b` | IN |
| 出库单号 | `i9aee01e841f1466aaa0d8c9` | IN |
| 药师帮ID | `p0f0623b3d4494ab4b39753f` | IN |
| 活动id | `t75b519e5998f4bc7bb4ea32` | IN |
| 星期几（支付日期） | `s9b1e01469fe04d9f92d8657` | IN |
| 省份 | `eda7d7112113e4879b4d6fdc` | IN |
| 是否3K | `h6ce185ff8f7e43bdb01efd9` | 单选 0/1 |
| 是否5W | `k4d71cbc2995e4c1aa6970c3` | 单选 0/1 |
| l标签 | `pdfaa321c5e2c452fbe34c7b` | IN |
| 是否3K5W | `f8aa3c202c1794b76bfd3195` | 单选 0/1 |
| 运单号 | `ce6e963438c7846598be0c90` | IN |
| 快递公司 | `x8337edbee1cd4e6e9c40614` | IN |
| 销售开票单号 | `me777f798301d47098f5dc25` | IN |
| 药师帮单号 | `v422969979441400191de89d` | IN |
| 自动化运营标签 | `nbe03890ec2f44aac88fbc08` | IN |
| 品种负责人 | `a27ccf75ce54548eda95e5b1` | IN |
| 运营负责人 | `r17a48978432c4513b2f13a2` | IN |
| 是否促销补贴 | `ncc0919d2482d4b119e3441a` | 单选 否/是 |
| 采购大类 | `q39f4b4f5a98c4d248c0909c` | IN |
| 采购亚类 | `off7b78c4d489417fb45dcc2` | IN |

### 5.2 聚合维度（50，速查）
`月（出库）、出库日期、月（支付）、支付日期、星期几（支付日期）、子公司id、子公司名称、仓库名称、ERP商品编码、乐药编码、药师帮ID、spuid、商品名称、商品规格、商品类别、处方分类、采购大类、采购亚类、采购小类、通用名、厂牌、品种负责人、运营负责人、业务类型、省内外、环数标签、省份、城市、区new、药店id、客户编码、客户名称、客户类型、活动id、活动类型、单据类型、批次、批号、快递公司、快递单号、出库单号、销售开票单号、药师帮单号、是否3K、是否5W、是否3K5W、l标签、自动化运营标签、周、省内排名`。

默认行维度：`fdId=u9c320c996de34c62a6c8a59_month`、`name=月`、`fdType=SUB_DATE`、`granularity=MONTH`；默认排序 `ordering=desc`。  
两个「月」同名不同口径：`u9c320c996de34c62a6c8a59_month` 父字段「出库月份」= 出库月（默认行维度）；`h8052c3c2934345ac89563ab_month` 父字段「支付日期」= 支付月。括号仅为口径标注，字段真实 `name` 均为「月」，取数按 fdId 区分。

### 5.3 计算指标（33，速查）
`含税金额、不含税金额、销售数量、含税p1毛利额、不含税p1毛利额、含税p4毛利额、不含税p4毛利额、含税实收毛利额、不含税实收毛利额、不含税仓库人工费、含税配送费、不含税配送费、不含税平台费、优惠金额、不含税边际利润、不含税P4毛利率、不含税人工费率、不含税配送费率、不含税平台费率、不含税边际利润率、客户名称、ERP商品编码、spuid、出库日期、支付日期、条目单价、5W金额、L1金额、L2金额、L3金额、省内单三金额、促销补贴金额、出库条目数`。

默认指标 fdId：含税金额 `c9f48b04a6c94a7cb1cb4f9d1d5e6f12`；不含税边际利润率 `f1f06f56a7015406a821e343`；不含税P4毛利率 `wf551b20e6bba4a03a214005`；不含税配送费率 `nde764f4ca9fa498f8d0aafe`；不含税人工费率 `mb6f3f3f8785f4b2dab1acaa`。

比率类页面真实写法：`isAggregated=true`、`calculationType="aggregation"`、`fieldFormat.numberFormat.formatType="PERCENTAGE"`；复测 normal/PERCENTAGE 数据一致，不能宣称其它写法必错。

### 5.4 zoneFilter 契约
`zoneData` 必须整对象克隆，保留 `row/column/metric/sorting`；`column` 默认 `{"name":"度量名","metaType":"MPH"}` 必须原样保留。手拼部分字段会 `None.get`。  
`view` 省略/GRAPH/GRID 均 ok；TABLE/RAW → 500 / `5001`。`isUniversalStructure=true` 会改变响应结构。

### 5.5 字段口径速查
基础字段定义：出库日期按出库动作落点；支付日期按付款且出库的业务日期；出库/支付月、周为粒度子层级；药品id/药师帮ID为平台商品码，乐药编码为集团质管码，ERP商品编码为子公司维护码，spuid归并一品多码，通用名用于跨品牌归并；客户类型区分单三/连锁；省内外相对经营主体核心省份；三类单号（药师帮/销售开票/出库单）不保证一一对应；快递公司可为多承运组合值；「月」有出库月与支付月两个同名字段，口径与 fdId 见 §5.2，不可互换。

指标定义：含税金额含增值税；不含税金额是统一费率基础，多税率逐条换算，不能默认 `/1.13`；P1=协议底价，P4=扣预计返利后的成本，实收=已兑现返利，P1/P4不能当已兑现利润；不含税边际利润在P4基础上再扣仓库人工费、配送费、平台费；比率类指标不能相加或平均；客户数、商品编码/spuid去重计数跨分组不能相加；L1/L2/L3、5W金额、省内单三金额按对应标签口径，以BI卡片定义为准。

#### 5.5.1 业务标签语义（吸收原技能字段定义）
| 标签 | 业务含义 |
|---|---|
| 客户类型 | `单三`=零售单体/第三终端/连锁加盟/民营医院；`连锁`=纯连锁总部/批零一体连锁总部/商业公司 |
| 环数标签 | 客户与核心经营圈层的距离（一环最近）——做区域渗透分析用 |
| 省内外 | 相对当前经营主体核心省份的归属，不是相对客户所在大区 |
| 是否3K / 5W / 3K5W | 集团 3000 重点连锁 / 50000 重点单三 / 两者组合标签（1=是）|
| l标签 | 平台金额与自营占比分层：L1/L2/L3，`其他`=未分层 |
| 自动化运营标签 | 标识能否用集团工具自动运营（自动/手动/定价模式细分）|
| 单据类型 | 销售出库单=正向履约；销售退回入库=逆向退货/冲销；退补价单=价格调整——**分析须区分，别混算** |
| 业务类型 | 普通/集采/首推/控销/摇钱树等业务归属 |
| 活动类型 | 一口价/特价/拼团/整件购/批购包邮/连锁优选/其它 |
| 是否促销补贴 | 该出库行是否含促销补贴（2026-09 新增筛选项）|
| 出库条目数 | 出库明细的条目行数——**非销售数量、非去重商品数** |

#### 5.5.2 取数口径规则（吸收原技能"取数口径 AI 必遵守"）
1. **时间默认**：未指定时用出库日期（本月 1 日→昨天）；仅当分析明确涉及付款/回款才用支付日期——日期口径是真实歧义，只问这一项，不自行替换字段。
2. **地区默认**：涉及省份/地区，默认指**当前子公司**在该地区的销售，而非该地区所有公司；要跨子公司对比才切换并说明。
3. **字段映射**：限定数据→`filters`，分组对比→`dimensions`，计算数值→`metrics`；汇总用空 dimensions，Top N 用 sort+desc/asc。
4. **最小充分口径**：能完成用户需求的最小取数口径，不过度规划也不减少实现。
5. **查询 vs 导表**：并发查询能快速出结果优先查询；大批量明细/多页拼装/需再透视的交付，导表后本地分析更省时——按复杂度选，不预设。

### 5.6 限制、错误与裁决

| 项 | 结论 |
|---|---|
| 批量值 | `2/100/1000/5000/50000` 均 200；`50001` → `ECONNRESET`；单值 >2,000,000 字符 → `5001` |
| selector | `limit=1000` 是候选上限，不是 `filterValue` 上限；`search/limit/offset` 当前生效 |
| 大 IN 护栏 | 无维度纯汇总可能截断到约前 3500 值；超过时注入时间维度或按 3000 分批 |
| `1012` | 用筛选器自身 fdId 而非主卡运行时 fdId 时触发；必须按主卡字段映射 |
| `1002` | page 类 → `找不到相关页面`；card 类 → `找不到相关卡片` |
| `5001` | 非法 filterType/键名/树筛选旧写法/TABLE view |
| `1004` | `dynamic-parameter/data` 当前账号无权；不纳入主链路 |
| `40001` | 无真实证据，不是有效成功码 |
| `40002/14001` | 查询/导出超时或超 120MB；缩日期、减维度指标、降低 limit |
| 身份 | `401/1018` 登录过期；`1017` 被顶号；`403` 无权限；`429` 限流 |
| 口径 | 仅筛选销售类型=线上销售；每天9点前更新截止昨天数据；比率不可相加；客户数跨组不可相加 |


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


辅助端点：`GET /api/page/{pageId}`（页面定义）、`GET /api/validate-token`（登录态）、`GET /api/task-offline/guandata/history?offset=0&limit=20&exportAsyncResourceType=CARD`（找回 taskId）。凭证窗口只消费 `uIdToken/uIdToken.sig`，本板不实现登录。

| 用户意图 | 直接看 | 主接口/字段 |
|---|---|---|
| 默认取数/查询 | 1.1 | `POST /api/card/v37695c5612944a7baa0c6fa/data` |
| 打开筛选项拿候选值 | 1.2 | `POST /api/selector/{cdId}/data` |
| 省份-城市-区 | 1.3 | `POST /api/treeSelector/{id}/data` + `treeFilters` |
| 传筛选值/批量值 | 4.1 | `filters[].filterValue/displayValue` |
| 挑选聚合维度/计算指标 | 4.2-4.3 | `zoneFilter.zoneData.row/metric` |
| 排序/字段配置 | 2 | 前端配置 → `sorting/zoneData` |
| 导出 xlsx | 3 | `write/file → task → isFullData → export/file/common` |
| 取数模板 | 2.3 | `/api/bookmarks/*` |
| 错误码/限制/冲突裁决 | 4.5 | — |
