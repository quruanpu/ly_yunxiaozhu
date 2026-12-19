# 摇钱树货主利润表-商务 · API 文档

> 系统：观远BI ｜ 大板块：摇钱树业务线 ｜ 本看板（板）：摇钱树货主利润表-商务

> pageId：`d79881bb917ff48ae97ff328` ｜ 路由：`https://bi.leyopharm.com/page/d79881bb917ff48ae97ff328` ｜ 卡片 22 ｜ 数据源 8

> 六章结构：文档信息 / 信息查询 / 业务操作 / 数据导出 / 字段对照 / 问题处理；章内按本看板真实前端名称分类。


---

## 0. 快速开始（Agent 拿着即用）


> 本看板 pageId=`d79881bb917ff48ae97ff328`，路由 `https://bi.leyopharm.com/page/d79881bb917ff48ae97ff328`。Cookie 用登录器 `bi_0登录器.py --status` 取。


### 0.1 三步决策

1. **查什么**：在 §0.2 表按卡片中文名找到 `cdId`。
2. **取数**：`POST /api/card/<cdId>/data`，body 用 §0.3（有真实样例的卡片直接复制，改筛选值即可）。
3. **导出**：`POST /api/batchExportCardExcel`，body 用 §0.4（填目标 cdId + 筛选值），轮询 `/api/task/{taskId}` 拿 `exportPath` 下载。


### 0.2 卡片名 → cdId 速查（★=有真实请求样例；字段见 `结构查询.py`）
| 卡片名（前端显示） | cdId | 取数样例 | 导出样例 | action |
|---|---|---|---|---|
| 货主净利润 | `ea6bc6c111ba24410aba0ad8` | - | ★ | `card_01` |
| 货主近期数据 | `hc04d154abc4641289d14647` | - | ★ | `card_02` |
|   | `w0890cbf3b50c48b3b8c74af` | - | ★ | `card_03` |
|   | `o8421bd92b8764023af85004` | - | ★ | `card_04` |
| 活动类型净利润 | `dc89c6232d38148178762f40` | - | ★ | `card_05` |
| 品种净利润 | `l40c8e74f45804f81812a7cc` | - | ★ | `card_06` |
| 销售曲线 | `v9c23bcf1c8794fa180b1ccb` | ★ | ★ | `card_07` |
| 客户类型净利润 | `l2f2d18fe72ef4b8b8851ed0` | - | ★ | `card_08` |
| 时间选择 | `hcea82ee355624105adf8fdc` | - | - | `card_09` |
| 子公司名称 | `hc3c7c89de095498498a4f11` | - | - | `card_10` |
| 摇钱树货主名称 | `a2dbfc383a53446bcb961132` | - | - | `card_11` |
| 商品名称 | `i1805095a0ba04845879e018` | - | - | `card_12` |
| 客户类型 | `x52169347744c401fa4eac70` | - | - | `card_13` |
| 活动类型分类 | `q76547603eb944316b17b0f1` | - | - | `card_14` |
| 客户是否支付运费 | `l1ffa33d3cfaa4f29a0dc4dc` | - | - | `card_15` |
| 商务经理 | `u49129990e4b14728ab14751` | - | - | `card_16` |
| 历史销售峰值 | `qf28fe2e89f6742e6a3554fb` | - | - | `card_17` |
| 历史销售峰值 | `kc476e3b6eb2e43e38313c6f` | - | - | `card_18` |
| 商务经理销售峰值前五名 | `wb60f1578e5f84cb0a56d2c7` | - | - | `card_19` |
| 对应品种 | `h15abed23f2494d158d12e12` | - | - | `card_20` |
| 金钱豹销售平台 | `mbba7b56b27f545caa4c6acf` | - | - | `card_21` |
| 金钱豹标签 | `l6a04d3e32bbc49098ae579a` | - | - | `card_22` |

### 0.3 一键取数（POST /api/card/<cdId>/data）

以「销售曲线」为例，body（真实抓取，改 `filterValue` 即可换日期/条件）：

```json

{
 "filters": [
  {
   "name": "出库日期",
   "fdId": "k9abc831d15004b2bb63a716",
   "dsId": "n4ca17e62a51c4e8f849c6cf",
   "cdId": "v9c23bcf1c8794fa180b1ccb",
   "fdType": "DATE",
   "filterType": "BT",
   "originFilterType": "BT",
   "sourceCdId": "hcea82ee355624105adf8fdc",
   "filterValue": [
    "2026-11-01",
    "2026-11-19"
   ],
   "macroName": "本月到昨天",
   "displayValue": []
  }
 ],
 "treeFilters": [],
 "dynamicParams": [],
 "dynamicFieldFilters": [
  {
   "key": "GEHhqqTcDSKstnmBnaNDGtFy",
   "sourceCdId": "v9c23bcf1c8794fa180b1ccb",
   "dzId": "TwAMPKTYKEzTCwBDnBPBAFty"
  }
 ],
 "combinationFilters": [],
 "layerTreeFilters": [],
 "isUniversalStructure": true,
 "rowExpand": null,
 "name": "销售曲线"
}

```

- 无筛选取全量：`filters:[]`；要按日期筛：filters 里 `fdId` 取 §5 字段表的日期字段，`filterType` 用 `BT`(区间两值) 或 `IN`(单值)。
- 取表格全部数据：`offset` 从0起、每页1000，靠 `hasMoreData` 翻页拼 `chartMain.row.values`(维度)+`chartMain.data[].v`(度量)。


### 0.4 一键导出指定卡片（POST /api/batchExportCardExcel）

导出某卡片（示例含真实参数，把 `cards[].cdId` 换成目标卡、`filters/dynamicParams` 换筛选值）：

```json

{
 "pgId": "d79881bb917ff48ae97ff328",
 "cards": [
  {
   "cdId": "v9c23bcf1c8794fa180b1ccb",
   "saveFilters": false,
   "filters": [
    {
     "name": "出库日期",
     "fdId": "k9abc831d15004b2bb63a716",
     "dsId": "n4ca17e62a51c4e8f849c6cf",
     "cdId": "v9c23bcf1c8794fa180b1ccb",
     "fdType": "DATE",
     "filterType": "BT",
     "originFilterType": "BT",
     "sourceCdId": "hcea82ee355624105adf8fdc",
     "filterValue": [
      "2026-11-01",
      "2026-11-19"
     ],
     "macroName": "本月到昨天",
     "displayValue": []
    }
   ],
   "treeFilters": [],
   "dynamicParams": [],
   "dynamicFieldFilters": [
    {
     "key": "GEHhqqTcDSKstnmBnaNDGtFy",
     "sourceCdId": "v9c23bcf1c8794fa180b1ccb",
     "dzId": "TwAMPKTYKEzTCwBDnBPBAFty"
    }
   ],
   "combinationFilters": [],
   "layerTreeFilters": []
  },
  {
   "cdId": "dc89c6232d38148178762f40",
   "saveFilters": false,
   "filters": [
    {
     "name": "出库日期",
     "fdId": "k9abc831d15004b2bb63a716",
     "dsId": "n4ca17e62a51c4e8f849c6cf",
     "cdId": "dc89c6232d38148178762f40",
     "fdType": "DATE",
     "filterType": "BT",
     "originFilterType": "BT",
     "sourceCdId": "hcea82ee355624105adf8fdc",
     "filterValue": [
      "2026-11-01",
      "2026-11-19"
     ],
     "macroName": "本月到昨天",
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
| 板块名称 | 摇钱树货主利润表商务（摇钱树业务线） |
| 页面 URL | `https://bi.leyopharm.com/page/d79881bb917ff48ae97ff328` |
| 账号权限 | 仅摇钱树（摇钱树项目部账号；运营部账号返回 1004 无权限） |
| 登录鉴权 | `python auth/bi_0登录器.py --reuse`（Cookie 通道；凭证已含 `x-dom-id`/`uIdToken`，执行器自动注入，无需手工拼头） |
| CLI 执行命令 | `python scripts/bi_b摇钱树/bi_b4摇钱树货主利润表商务执行器.py --list-actions`（查 action）<br>`... --action card_01 --set filters=json:[...]` 取数；`--action export` 导出 |
| 说明 | 观远 BI 摇钱树看板「摇钱树货主利润表商务」；pageId `d79881bb917ff48ae97ff328`；卡片与接口见 §0.2 与 §2 |

### 1.2 文档全景图（本看板真实层级）

```
摇钱树货主利润表-商务

  └─ 货主净利润 [1卡]

       ├─ 货主净利润

  └─ 货主近期表现 [1卡]

       ├─ 货主近期数据

  └─ 销售趋势 [1卡]

       ├─  

  └─ 具体利润数据 [1卡]

       ├─  

  └─ （主视图/顶层） [4卡]

       ├─ 活动类型净利润

       ├─ 品种净利润

       ├─ 销售曲线

       ├─ 客户类型净利润

  └─ （辅助卡片：筛选器/文本/下钻） [14卡]

       ├─ 时间选择

       ├─ 子公司名称

       ├─ 摇钱树货主名称

       ├─ 商品名称

       ├─ 客户类型

       ├─ 活动类型分类

       └─ ...另8卡

```


---
## 2. 信息查询（按真实前端名称分类）


### 2.0 通用接口

| 接口 | 方法 | 用途 |
|---|---|---|
| `/api/page-v3` | GET | 页面树 |
| `/api/page/d79881bb917ff48ae97ff328` | GET | 本看板配置(cards/dsInfos/meta) |
| `/api/card/{cdId}/data` | POST | 卡片取数(核心) |
| `/api/selector/{cdId}/data` | POST | 筛选器候选 |


取数请求体：`{"filters":[...],"treeFilters":[],"dynamicParams":[],"dynamicFieldFilters":[],"combinationFilters":[],"layerTreeFilters":[],"isUniversalStructure":false,"rowExpand":null,"name":"卡片名"}`

成功判定 HTTP200+含 `chartMain`；分页 count/limit1000/offset/hasMoreData。


### 2.x 货主净利润（1卡）

| 卡片 | 类型 | cdId |
|---|---|---|

| 货主净利润 | CHART | `ea6bc6c111ba24410aba0ad8` |


### 2.x 货主近期表现（1卡）

| 卡片 | 类型 | cdId |
|---|---|---|

| 货主近期数据 | CHART | `hc04d154abc4641289d14647` |


### 2.x 销售趋势（1卡）

| 卡片 | 类型 | cdId |
|---|---|---|

|   | CHART | `w0890cbf3b50c48b3b8c74af` |


### 2.x 具体利润数据（1卡）

| 卡片 | 类型 | cdId |
|---|---|---|

|   | CHART | `o8421bd92b8764023af85004` |


### 2.x （主视图/顶层）（4卡）

| 卡片 | 类型 | cdId |
|---|---|---|

| 活动类型净利润 | CHART | `dc89c6232d38148178762f40` |

| 品种净利润 | CHART | `l40c8e74f45804f81812a7cc` |

| 销售曲线 | CHART | `v9c23bcf1c8794fa180b1ccb` |

| 客户类型净利润 | CHART | `l2f2d18fe72ef4b8b8851ed0` |


### 2.x （辅助卡片：筛选器/文本/下钻）（14卡）

| 卡片 | 类型 | cdId |
|---|---|---|

| 时间选择 | SELECTOR | `hcea82ee355624105adf8fdc` |

| 子公司名称 | SELECTOR | `hc3c7c89de095498498a4f11` |

| 摇钱树货主名称 | SELECTOR | `a2dbfc383a53446bcb961132` |

| 商品名称 | SELECTOR | `i1805095a0ba04845879e018` |

| 客户类型 | SELECTOR | `x52169347744c401fa4eac70` |

| 活动类型分类 | SELECTOR | `q76547603eb944316b17b0f1` |

| 客户是否支付运费 | SELECTOR | `l1ffa33d3cfaa4f29a0dc4dc` |

| 商务经理 | SELECTOR | `u49129990e4b14728ab14751` |

| 历史销售峰值 | CHART | `qf28fe2e89f6742e6a3554fb` |

| 历史销售峰值 | CHART | `kc476e3b6eb2e43e38313c6f` |

| 商务经理销售峰值前五名 | CHART | `wb60f1578e5f84cb0a56d2c7` |

| 对应品种 | DRILL | `h15abed23f2494d158d12e12` |

| 金钱豹销售平台 | SELECTOR | `mbba7b56b27f545caa4c6acf` |

| 金钱豹标签 | SELECTOR | `l6a04d3e32bbc49098ae579a` |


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

- 下钻：对应品种

- 筛选器：时间选择, 子公司名称, 摇钱树货主名称, 商品名称, 客户类型, 活动类型分类, 客户是否支付运费, 商务经理, 金钱豹销售平台, 金钱豹标签


---
## 4. 数据导出（按真实前端名称分类）


### 4.0 通用导出接口

`POST /api/batchExportCardExcel` body：`{"pgId":"<pageId>","cards":[{"cdId":..,"saveFilters":false,"filters":[...],"dynamicParams":[...],"dynamicFieldFilters":[...],"treeFilters":[],"combinationFilters":[],"layerTreeFilters":[]}],"exportType":"PIVOT","saveType":"MANY_SHEET"}`

轮询 `GET /api/task/{taskId}` → FINISHED → `result.exportPath`(zip)。


本看板可导出 8 张卡片。


#### 货主净利润
可导出卡片：货主净利润


#### 货主近期表现
可导出卡片：货主近期数据


#### 销售趋势
可导出卡片： 


#### 具体利润数据
可导出卡片： 


#### （主视图/顶层）
可导出卡片：活动类型净利润, 品种净利润, 销售曲线, 客户类型净利润


---
## 5. 字段口径与坑

> 全量字段（含 `fdId` / `fdType` / 是否可筛选）已入索引源，按需查询：
>
> `python task/数据查询/查询引擎/结构查询.py --doc d_bi_摇钱树货主利润表商务`　　`python task/数据查询/查询引擎/结构查询.py <关键词>`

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
本看板 62 个卡片计算字段；只看可筛选字段：`结构查询.py --doc d_bi_摇钱树货主利润表商务 --filterable`。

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