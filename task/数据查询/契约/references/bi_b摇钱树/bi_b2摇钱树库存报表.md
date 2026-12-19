# 摇钱树库存报表 · API 文档

> 系统：观远BI ｜ 大板块：摇钱树业务线 ｜ 本看板（板）：摇钱树库存报表

> pageId：`oc0649dcfa4654d72ac1307d` ｜ 路由：`https://bi.leyopharm.com/page/oc0649dcfa4654d72ac1307d` ｜ 卡片 19 ｜ 数据源 4

> 六章结构：文档信息 / 信息查询 / 业务操作 / 数据导出 / 字段对照 / 问题处理；章内按本看板真实前端名称分类。


---

## 0. 快速开始（Agent 拿着即用）


> 本看板 pageId=`oc0649dcfa4654d72ac1307d`，路由 `https://bi.leyopharm.com/page/oc0649dcfa4654d72ac1307d`。Cookie 用登录器 `bi_0登录器.py --status` 取。


### 0.1 三步决策

1. **查什么**：在 §0.2 表按卡片中文名找到 `cdId`。
2. **取数**：`POST /api/card/<cdId>/data`，body 用 §0.3（有真实样例的卡片直接复制，改筛选值即可）。
3. **导出**：`POST /api/batchExportCardExcel`，body 用 §0.4（填目标 cdId + 筛选值），轮询 `/api/task/{taskId}` 拿 `exportPath` 下载。


### 0.2 卡片名 → cdId 速查（★=有真实请求样例；字段见 `结构查询.py`）
| 卡片名（前端显示） | cdId | 取数样例 | 导出样例 | action |
|---|---|---|---|---|
| 各子公司库存金额 | `v7ecfbc9779dd4f93a088e7b` | - | ★ | `card_01` |
| 各子公司品种数 | `f8537637f1d3346ce9e7a518` | - | ★ | `card_02` |
| 各商务库存金额 | `o887f5d9d8a7d458e9ea2e54` | - | ★ | `card_03` |
| 近30天动销金额>=3000品种库存金额变化_分子公司 | `oe8525ab33e5348adab3558d` | - | ★ | `card_04` |
| 低效品种占比_分子公司 | `c66a81dc9d2294083908e26e` | - | ★ | `card_05` |
| 今日库存金额百分比堆积面积图_分子公司 | `kde4bae6d34184ca7a361e5c` | - | ★ | `card_06` |
| 今日在库品种数百分比堆积面积图_分子公司 | `ge8cdf459786e413ea1e7c7a` | - | ★ | `card_07` |
| 本月入库金额 | `f5e528b3bbdfb477eb1fbf17` | - | ★ | `card_08` |
| 库存金额指标卡 | `g0afe070225ee4c6d857d474` | ★ | ★ | `card_09` |
| 日期 | `c86ab2970ac9747faa0681c7` | - | - | `card_10` |
| 低效品种库存金额指标卡 | `r713e3852371d4bae8d4c6d8` | ★ | ★ | `card_11` |
| 低效品种数指标卡 | `t292b8767a3794b358d06726` | ★ | ★ | `card_12` |
| 动销>=3000品种指标卡 | `h2a66e75d9e4b4c10b565595` | ★ | ★ | `card_13` |
| 库存金额百分比堆积面积图_单子公司 | `t81acd235302545419bd78f9` | - | ★ | `card_14` |
| 公司名称 | `l361af44d61f149cd9eaf5be` | - | - | `card_15` |
| 在库品种数百分比堆积面积图_单子公司 | `e1d7e298f4f1d49ecb1949f7` | - | ★ | `card_16` |
| 日期 | `ea06d203bb0a34d8e9e4a9b1` | - | - | `card_17` |
| 在途金额指标卡 | `hbbcbeab9704b4c448dd214a` | ★ | ★ | `card_18` |
| 库存金额目标 | `l202ce74bde1e4bef919d78d` | ★ | ★ | `card_19` |

### 0.3 一键取数（POST /api/card/<cdId>/data）

以「库存金额指标卡」为例，body（真实抓取，改 `filterValue` 即可换日期/条件）：

```json

{
 "filters": [
  {
   "name": "日期",
   "fdId": "pf53227b788034f9485cb8af",
   "dsId": "e793470f623d14c2b9cf135a",
   "cdId": "g0afe070225ee4c6d857d474",
   "fdType": "DATE",
   "filterType": "EQ",
   "originFilterType": "EQ",
   "sourceCdId": "c86ab2970ac9747faa0681c7",
   "filterValue": [
    "2026-11-20"
   ],
   "displayValue": []
  }
 ],
 "treeFilters": [],
 "dynamicParams": [],
 "dynamicFieldFilters": [],
 "combinationFilters": [],
 "layerTreeFilters": [],
 "isUniversalStructure": false,
 "rowExpand": null,
 "name": "库存金额指标卡"
}

```

- 无筛选取全量：`filters:[]`；要按日期筛：filters 里 `fdId` 取 §5 字段表的日期字段，`filterType` 用 `BT`(区间两值) 或 `IN`(单值)。
- 取表格全部数据：`offset` 从0起、每页1000，靠 `hasMoreData` 翻页拼 `chartMain.row.values`(维度)+`chartMain.data[].v`(度量)。


### 0.4 一键导出指定卡片（POST /api/batchExportCardExcel）

导出某卡片（示例含真实参数，把 `cards[].cdId` 换成目标卡、`filters/dynamicParams` 换筛选值）：

```json

{
 "pgId": "oc0649dcfa4654d72ac1307d",
 "cards": [
  {
   "cdId": "l202ce74bde1e4bef919d78d",
   "saveFilters": false,
   "filters": [
    {
     "name": "日期",
     "fdId": "pf53227b788034f9485cb8af",
     "dsId": "e793470f623d14c2b9cf135a",
     "cdId": "l202ce74bde1e4bef919d78d",
     "fdType": "DATE",
     "filterType": "EQ",
     "originFilterType": "EQ",
     "sourceCdId": "c86ab2970ac9747faa0681c7",
     "filterValue": [
      "2026-11-20"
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
   "cdId": "g0afe070225ee4c6d857d474",
   "saveFilters": false,
   "filters": [
    {
     "name": "日期",
     "fdId": "pf53227b788034f9485cb8af",
     "dsId": "e793470f623d14c2b9cf135a",
     "cdId": "g0afe070225ee4c6d857d474",
     "fdType": "DATE",
     "filterType": "EQ",
     "originFilterType": "EQ",
     "sourceCdId": "c86ab2970ac9747faa0681c7",
     "filterValue": [
      "2026-11-20"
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
| 板块名称 | 摇钱树库存报表（摇钱树业务线） |
| 页面 URL | `https://bi.leyopharm.com/page/oc0649dcfa4654d72ac1307d` |
| 账号权限 | 仅摇钱树（摇钱树项目部账号；运营部账号返回 1004 无权限） |
| 登录鉴权 | `python auth/bi_0登录器.py --reuse`（Cookie 通道；凭证已含 `x-dom-id`/`uIdToken`，执行器自动注入，无需手工拼头） |
| CLI 执行命令 | `python scripts/bi_b摇钱树/bi_b2摇钱树库存报表执行器.py --list-actions`（查 action）<br>`... --action card_01 --set filters=json:[...]` 取数；`--action export` 导出 |
| 说明 | 观远 BI 摇钱树看板「摇钱树库存报表」；pageId `oc0649dcfa4654d72ac1307d`；卡片与接口见 §0.2 与 §2 |

### 1.2 文档全景图（本看板真实层级）

```
摇钱树库存报表

  └─ 子公司库存金额 [1卡]

       ├─ 各子公司库存金额

  └─ 子公司品种数 [1卡]

       ├─ 各子公司品种数

  └─ 商务库存金额 [1卡]

       ├─ 各商务库存金额

  └─ （主视图/顶层） [5卡]

       ├─ 近30天动销金额>=3000品种库存金额变化_分子公司

       ├─ 低效品种占比_分子公司

       ├─ 今日库存金额百分比堆积面积图_分子公司

       ├─ 今日在库品种数百分比堆积面积图_分子公司

       ├─ 本月入库金额

  └─ （辅助卡片：筛选器/文本/下钻） [11卡]

       ├─ 库存金额指标卡

       ├─ 日期

       ├─ 低效品种库存金额指标卡

       ├─ 低效品种数指标卡

       ├─ 动销>=3000品种指标卡

       ├─ 库存金额百分比堆积面积图_单子公司

       └─ ...另5卡

```


---
## 2. 信息查询（按真实前端名称分类）


### 2.0 通用接口

| 接口 | 方法 | 用途 |
|---|---|---|
| `/api/page-v3` | GET | 页面树 |
| `/api/page/oc0649dcfa4654d72ac1307d` | GET | 本看板配置(cards/dsInfos/meta) |
| `/api/card/{cdId}/data` | POST | 卡片取数(核心) |
| `/api/selector/{cdId}/data` | POST | 筛选器候选 |


取数请求体：`{"filters":[...],"treeFilters":[],"dynamicParams":[],"dynamicFieldFilters":[],"combinationFilters":[],"layerTreeFilters":[],"isUniversalStructure":false,"rowExpand":null,"name":"卡片名"}`

成功判定 HTTP200+含 `chartMain`；分页 count/limit1000/offset/hasMoreData。


### 2.x 子公司库存金额（1卡）

| 卡片 | 类型 | cdId |
|---|---|---|

| 各子公司库存金额 | CHART | `v7ecfbc9779dd4f93a088e7b` |


### 2.x 子公司品种数（1卡）

| 卡片 | 类型 | cdId |
|---|---|---|

| 各子公司品种数 | CHART | `f8537637f1d3346ce9e7a518` |


### 2.x 商务库存金额（1卡）

| 卡片 | 类型 | cdId |
|---|---|---|

| 各商务库存金额 | CHART | `o887f5d9d8a7d458e9ea2e54` |


### 2.x （主视图/顶层）（5卡）

| 卡片 | 类型 | cdId |
|---|---|---|

| 近30天动销金额>=3000品种库存金额变化_分子公司 | CHART | `oe8525ab33e5348adab3558d` |

| 低效品种占比_分子公司 | CHART | `c66a81dc9d2294083908e26e` |

| 今日库存金额百分比堆积面积图_分子公司 | CHART | `kde4bae6d34184ca7a361e5c` |

| 今日在库品种数百分比堆积面积图_分子公司 | CHART | `ge8cdf459786e413ea1e7c7a` |

| 本月入库金额 | CHART | `f5e528b3bbdfb477eb1fbf17` |


### 2.x （辅助卡片：筛选器/文本/下钻）（11卡）

| 卡片 | 类型 | cdId |
|---|---|---|

| 库存金额指标卡 | CHART | `g0afe070225ee4c6d857d474` |

| 日期 | SELECTOR | `c86ab2970ac9747faa0681c7` |

| 低效品种库存金额指标卡 | CHART | `r713e3852371d4bae8d4c6d8` |

| 低效品种数指标卡 | CHART | `t292b8767a3794b358d06726` |

| 动销>=3000品种指标卡 | CHART | `h2a66e75d9e4b4c10b565595` |

| 库存金额百分比堆积面积图_单子公司 | CHART | `t81acd235302545419bd78f9` |

| 公司名称 | SELECTOR | `l361af44d61f149cd9eaf5be` |

| 在库品种数百分比堆积面积图_单子公司 | CHART | `e1d7e298f4f1d49ecb1949f7` |

| 日期 | SELECTOR | `ea06d203bb0a34d8e9e4a9b1` |

| 在途金额指标卡 | CHART | `hbbcbeab9704b4c448dd214a` |

| 库存金额目标 | CHART | `l202ce74bde1e4bef919d78d` |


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

- 筛选器：日期, 公司名称, 日期


---
## 4. 数据导出（按真实前端名称分类）


### 4.0 通用导出接口

`POST /api/batchExportCardExcel` body：`{"pgId":"<pageId>","cards":[{"cdId":..,"saveFilters":false,"filters":[...],"dynamicParams":[...],"dynamicFieldFilters":[...],"treeFilters":[],"combinationFilters":[],"layerTreeFilters":[]}],"exportType":"PIVOT","saveType":"MANY_SHEET"}`

轮询 `GET /api/task/{taskId}` → FINISHED → `result.exportPath`(zip)。


本看板可导出 16 张卡片。


#### 子公司库存金额
可导出卡片：各子公司库存金额


#### 子公司品种数
可导出卡片：各子公司品种数


#### 商务库存金额
可导出卡片：各商务库存金额


#### （主视图/顶层）
可导出卡片：近30天动销金额>=3000品种库存金额变化_分子公司, 低效品种占比_分子公司, 今日库存金额百分比堆积面积图_分子公司, 今日在库品种数百分比堆积面积图_分子公司, 本月入库金额


#### （辅助卡片：筛选器/文本/下钻）
可导出卡片：库存金额指标卡, 低效品种库存金额指标卡, 低效品种数指标卡, 动销>=3000品种指标卡, 库存金额百分比堆积面积图_单子公司, 在库品种数百分比堆积面积图_单子公司, 在途金额指标卡, 库存金额目标


---
## 5. 字段口径与坑

> 全量字段（含 `fdId` / `fdType` / 是否可筛选）已入索引源，按需查询：
>
> `python task/数据查询/查询引擎/结构查询.py --doc d_bi_摇钱树库存报表`　　`python task/数据查询/查询引擎/结构查询.py <关键词>`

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
本看板 13 个卡片计算字段；只看可筛选字段：`结构查询.py --doc d_bi_摇钱树库存报表 --filterable`。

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