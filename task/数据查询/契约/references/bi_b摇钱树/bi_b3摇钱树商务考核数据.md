# 摇钱树商务考核数据 · API 文档

> 系统：观远BI ｜ 大板块：摇钱树业务线 ｜ 本看板（板）：摇钱树商务考核数据

> pageId：`u084ec3e72324428b9182ad0` ｜ 路由：`https://bi.leyopharm.com/page/u084ec3e72324428b9182ad0` ｜ 卡片 9 ｜ 数据源 2

> 六章结构：文档信息 / 信息查询 / 业务操作 / 数据导出 / 字段对照 / 问题处理；章内按本看板真实前端名称分类。


---

## 0. 快速开始（Agent 拿着即用）


> 本看板 pageId=`u084ec3e72324428b9182ad0`，路由 `https://bi.leyopharm.com/page/u084ec3e72324428b9182ad0`。Cookie 用登录器 `bi_0登录器.py --status` 取。


### 0.1 三步决策

1. **查什么**：在 §0.2 表按卡片中文名找到 `cdId`。
2. **取数**：`POST /api/card/<cdId>/data`，body 用 §0.3（有真实样例的卡片直接复制，改筛选值即可）。
3. **导出**：`POST /api/batchExportCardExcel`，body 用 §0.4（填目标 cdId + 筛选值），轮询 `/api/task/{taskId}` 拿 `exportPath` 下载。


### 0.2 卡片名 → cdId 速查（★=有真实请求样例；字段见 `结构查询.py`）
| 卡片名（前端显示） | cdId | 取数样例 | 导出样例 | action |
|---|---|---|---|---|
| 绩效 | `n0b88b4ab6c894c3dab05b7a` | ★ | ★ | `card_01` |
| 提成 | `k60c6237f22c749119dfe569` | ★ | ★ | `card_02` |
| 提成_分摊_本外仓销售 | `s6e6901975998456c8eaf136` | - | ★ | `card_03` |
| 提成_分摊_边额 | `g0be68262ba914517940cee9` | - | ★ | `card_04` |
| 未命名的文本卡片 2024-09 17:36_副本 | `q52d56daea9de4aa0b5bf14a` | - | - | `card_05` |
| 商务考核数据 | `k841328c83e2d47b6b6eec5f` | - | - | `card_06` |
| 出库月份 | `j5b899f883ec2407fb6db514` | - | - | `card_07` |
| 运营商务 | `mc45f44f8dd5343f995f1d73` | - | - | `card_08` |
| 公司名 | `sad0d6e8534c444bfabf2755` | - | - | `card_09` |

### 0.3 一键取数（POST /api/card/<cdId>/data）

以「绩效」为例，body（真实抓取，改 `filterValue` 即可换日期/条件）：

```json

{
 "filters": [
  {
   "name": "出库月份",
   "fdId": "nde0c223767cb4308be1767d",
   "dsId": "sd101dc3b2d874ea1ab2a979",
   "cdId": "n0b88b4ab6c894c3dab05b7a",
   "fdType": "DATE",
   "filterType": "IN",
   "originFilterType": "IN",
   "sourceCdId": "j5b899f883ec2407fb6db514",
   "filterValue": [
    "2026-11-01"
   ],
   "displayValue": []
  }
 ],
 "treeFilters": [],
 "dynamicParams": [],
 "dynamicFieldFilters": [],
 "combinationFilters": [],
 "layerTreeFilters": [],
 "refresh": true,
 "view": "GRAPH",
 "isUniversalStructure": false,
 "offset": 0,
 "limit": 200
}

```

- 无筛选取全量：`filters:[]`；要按日期筛：filters 里 `fdId` 取 §5 字段表的日期字段，`filterType` 用 `BT`(区间两值) 或 `IN`(单值)。
- 取表格全部数据：`offset` 从0起、每页1000，靠 `hasMoreData` 翻页拼 `chartMain.row.values`(维度)+`chartMain.data[].v`(度量)。


### 0.4 一键导出指定卡片（POST /api/batchExportCardExcel）

导出某卡片（示例含真实参数，把 `cards[].cdId` 换成目标卡、`filters/dynamicParams` 换筛选值）：

```json

{
 "pgId": "u084ec3e72324428b9182ad0",
 "cards": [
  {
   "cdId": "n0b88b4ab6c894c3dab05b7a",
   "saveFilters": false,
   "filters": [
    {
     "name": "出库月份",
     "fdId": "nde0c223767cb4308be1767d",
     "dsId": "sd101dc3b2d874ea1ab2a979",
     "cdId": "n0b88b4ab6c894c3dab05b7a",
     "fdType": "DATE",
     "filterType": "IN",
     "originFilterType": "IN",
     "sourceCdId": "j5b899f883ec2407fb6db514",
     "filterValue": [
      "2026-11-01"
     ],
     "displayValue": []
    }
   ],
   "treeFilters": [],
   "dynamicParams": [],
   "dynamicFieldFilters": [],
   "combinationFilters": [],
   "layerTreeFilters": []
  },
  {
   "cdId": "k60c6237f22c749119dfe569",
   "saveFilters": false,
   "filters": [
    {
     "name": "出库月份",
     "fdId": "nde0c223767cb4308be1767d",
     "dsId": "sd101dc3b2d874ea1ab2a979",
     "cdId": "k60c6237f22c749119dfe569",
     "fdType": "DATE",
     "filterType": "IN",
     "originFilterType": "IN",
     "sourceCdId": "j5b899f883ec2407fb6db514",
     "filterValue": [
      "2026-11-01"
     ],
     "displayValue": []
    }
   ],
   "treeFilters": [],
   "dynamicParams": [],
   "dynamicFieldFilters": [],
   "combinationFilters": [],
   "layerTreeFilters": []
  }
 ],
 "exportType": "PIVOT",
 "saveType": "MANY_SHEET"
}

```

- 导出多卡：在 `cards[]` 追加多个上例对象；`saveType=MANY_SHEET`=一个工作簿多sheet（推荐），`MANY_EXCEL`=每卡一个文件。
- 轮询 `GET /api/task/{taskId}`：`status=FINISHED` 时取 `result.exportPath`(zip)，内含每卡一个 xlsx sheet。
- ⚠️ 筛选值：静态筛选改 `filters[].filterValue`；动态参数改 `dynamicParams[].defaultValue`（值来自页面筛选器（见 `结构查询.py`））。

---
## 1. 文档信息


### 1.1 站点信息

| 项 | 值 |
|---|---|
| 系统 | 观远 BI（Guandata） |
| 板块名称 | 摇钱树商务考核数据（摇钱树业务线） |
| 页面 URL | `https://bi.leyopharm.com/page/u084ec3e72324428b9182ad0` |
| 账号权限 | 仅摇钱树（摇钱树项目部账号；运营部账号返回 1004 无权限） |
| 登录鉴权 | `python auth/bi_0登录器.py --reuse`（Cookie 通道；凭证已含 `x-dom-id`/`uIdToken`，执行器自动注入，无需手工拼头） |
| CLI 执行命令 | `python scripts/bi_b摇钱树/bi_b3摇钱树商务考核数据执行器.py --list-actions`（查 action）<br>`... --action card_01 --set filters=json:[...]` 取数；`--action export` 导出 |
| 说明 | 观远 BI 摇钱树看板「摇钱树商务考核数据」；pageId `u084ec3e72324428b9182ad0`；卡片与接口见 §0.2 与 §2 |

### 1.2 文档全景图（本看板真实层级）

```
摇钱树商务考核数据

  └─ （主视图/顶层） [4卡]

       ├─ 绩效

       ├─ 提成

       ├─ 提成_分摊_本外仓销售

       ├─ 提成_分摊_边额

  └─ （辅助卡片：筛选器/文本/下钻） [5卡]

       ├─ 未命名的文本卡片 2024-09 17:36_副本

       ├─ 商务考核数据

       ├─ 出库月份

       ├─ 运营商务

       ├─ 公司名

```


---
## 2. 信息查询（按真实前端名称分类）


### 2.0 通用接口

| 接口 | 方法 | 用途 |
|---|---|---|
| `/api/page-v3` | GET | 页面树 |
| `/api/page/u084ec3e72324428b9182ad0` | GET | 本看板配置(cards/dsInfos/meta) |
| `/api/card/{cdId}/data` | POST | 卡片取数(核心) |
| `/api/selector/{cdId}/data` | POST | 筛选器候选 |


取数请求体：`{"filters":[...],"treeFilters":[],"dynamicParams":[],"dynamicFieldFilters":[],"combinationFilters":[],"layerTreeFilters":[],"isUniversalStructure":false,"rowExpand":null,"name":"卡片名"}`

成功判定 HTTP200+含 `chartMain`；分页 count/limit1000/offset/hasMoreData。


### 2.x （主视图/顶层）（4卡）

| 卡片 | 类型 | cdId |
|---|---|---|

| 绩效 | CHART | `n0b88b4ab6c894c3dab05b7a` |

| 提成 | CHART | `k60c6237f22c749119dfe569` |

| 提成_分摊_本外仓销售 | CHART | `s6e6901975998456c8eaf136` |

| 提成_分摊_边额 | CHART | `g0be68262ba914517940cee9` |


### 2.x （辅助卡片：筛选器/文本/下钻）（5卡）

| 卡片 | 类型 | cdId |
|---|---|---|

| 未命名的文本卡片 2024-09 17:36_副本 | TEXT | `q52d56daea9de4aa0b5bf14a` |

| 商务考核数据 | CHART | `k841328c83e2d47b6b6eec5f` |

| 出库月份 | SELECTOR | `j5b899f883ec2407fb6db514` |

| 运营商务 | SELECTOR | `mc45f44f8dd5343f995f1d73` |

| 公司名 | SELECTOR | `sad0d6e8534c444bfabf2755` |


---
## 3. 业务操作（按真实前端名称分类）


本看板为只读看板，业务操作=下钻/筛选/收藏。

| 操作 | 接口 | 方法 |
|---|---|---|
| 下钻 | `/api/drill/{datasetId}` | POST |
| 筛选候选 | `/api/selector/{cdId}/data` | POST |
| 收藏 | `/api/favorite/add`、`/api/favorite/list` | POST/GET |
| 书签 | `/api/bookmarks/{pageId}/list` | GET |


#### （辅助卡片：筛选器/文本/下钻）

- 筛选器：出库月份, 运营商务, 公司名


---
## 4. 数据导出（按真实前端名称分类）


### 4.0 通用导出接口

`POST /api/batchExportCardExcel` body：`{"pgId":"<pageId>","cards":[{"cdId":..,"saveFilters":false,"filters":[...],"dynamicParams":[...],"dynamicFieldFilters":[...],"treeFilters":[],"combinationFilters":[],"layerTreeFilters":[]}],"exportType":"PIVOT","saveType":"MANY_SHEET"}`

轮询 `GET /api/task/{taskId}` → FINISHED → `result.exportPath`(zip)。


本看板可导出 4 张卡片。


#### （主视图/顶层）
可导出卡片：绩效, 提成, 提成_分摊_本外仓销售, 提成_分摊_边额


---
## 5. 字段口径与坑

> 全量字段（含 `fdId` / `fdType` / 是否可筛选）已入索引源，按需查询：
>
> `python task/数据查询/查询引擎/结构查询.py --doc d_bi_摇钱树商务考核数据`　　`python task/数据查询/查询引擎/结构查询.py <关键词>`

#### 5.0 字段获取机制速查

**静态字段**（字段名固定，直接按名取）：
见本文各接口的返回字段说明。

**动态字段**（随账号/配置/页签变化）：
本文标注「**动态**」的字段项，需先调该行注明的字典/枚举接口取值后再用；
**不要硬编码**取值集合。

> 本速查只做索引，字段的完整含义与示例以正文各表为准。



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


### 5.1 不可筛选字段

`src=卡片计算` 的字段只能用于取数返回，放进 `filters[]` 会返回 `1012`。
本看板 30 个卡片计算字段；只看可筛选字段：`结构查询.py --doc d_bi_摇钱树商务考核数据 --filterable`。

### 5.2 字段与响应的对应

`data.chartMain.records[].values[]` 的顺序与 `zoneData.row` + `zoneData.metric` 的顺序一一对应。
按名称取值需先读 `zoneData` 建立下标映射，**不要按下标硬编码**。

### 5.3 跨卡片同名字段

同名不同 `fdId` 属正常（一个数据源字段、一个卡片计算字段）。按 `cdId` 区分，**不要跨卡复用 `fdId`**。

### 5.4 关键口径（人工补充区）

> 以下是易错口径，按需补充；留空表示暂无特殊说明。补完即生效（字段以本文档为准）。

| 字段 | 口径 | 易错点 |
|---|---|---|
| （待补） | | |

## 6. 问题处理


### 6.1 基本说明
遇无法解决问题用 Scrapling 逆向：下载源码→梳理依赖→前端拆解→延伸后端→梳理静态/动态内容与控件接口参数→建会话记录→分析计划→自审→编写→设计测试验证六章完整性与易读易用→多维评分完善→交付。


### 6.2 核心原则
①多思考不放弃缺啥补啥；②优先源码注意多次跳转内容；③源码不可解则UI实测不遗漏子界面；④不重复/按需精准分析；⑤需登录告知用户；⑥用户单独要求优先；⑦第一性原理有轻重计划多维测试严格校验；⑧100%把握再交付。


### 6.3 本看板踩坑
- 无权1004换项目部账号；- fdId错1012查`结构查询.py`；- 复杂报表5001非调用错误；- 401/1017重扫；- 导出参数 exportType=PIVOT/saveType=MANY_SHEET；- 表格数据取row.values+data；- 大卡offset分页。


### 6.4 自检
六章✓ 层级真实名✓ 接口参数✓ 易读✓ Agent易用✓ 链路优异✓。