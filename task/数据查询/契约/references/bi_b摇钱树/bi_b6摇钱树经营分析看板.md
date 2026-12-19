# 摇钱树经营分析看板 · API 文档

> 系统：观远BI ｜ 大板块：摇钱树业务线 ｜ 本看板（板）：摇钱树经营分析看板

> pageId：`vfab00567d6564534a037484` ｜ 路由：`https://bi.leyopharm.com/page/vfab00567d6564534a037484` ｜ 卡片 94 ｜ 数据源 2

> 六章结构：文档信息 / 信息查询 / 业务操作 / 数据导出 / 字段对照 / 问题处理；章内按本看板真实前端名称分类。


---

## 0. 快速开始（Agent 拿着即用）


> 本看板 pageId=`vfab00567d6564534a037484`，路由 `https://bi.leyopharm.com/page/vfab00567d6564534a037484`。Cookie 用登录器 `bi_0登录器.py --status` 取。


### 0.1 三步决策

1. **查什么**：在 §0.2 表按卡片中文名找到 `cdId`。
2. **取数**：`POST /api/card/<cdId>/data`，body 用 §0.3（有真实样例的卡片直接复制，改筛选值即可）。
3. **导出**：`POST /api/batchExportCardExcel`，body 用 §0.4（填目标 cdId + 筛选值），轮询 `/api/task/{taskId}` 拿 `exportPath` 下载。


### 0.2 卡片名 → cdId 速查（★=有真实请求样例；字段见 `结构查询.py`）
| 卡片名（前端显示） | cdId | 取数样例 | 导出样例 | action |
|---|---|---|---|---|
| 边际利润率分类品种 | `l8f0188622e704273928028b` | - | ★ | `card_01` |
| 边际利润额分类品种 | `bda8486bcc74e4ba5adcf625` | - | ★ | `card_02` |
| 品种明细 | `gddbf6313a1924f1484d0a77` | - | ★ | `card_03` |
| 货主明细 | `x1d6fc682d04d438faab6fcd` | - | ★ | `card_04` |
| 省份明细 | `x4f34e348ad624bd78786fff` | - | ★ | `card_05` |
| 品种7天增掉量情况 | `k6c3ea8f4f7a0425bb937955` | - | ★ | `card_06` |
| 品种30天增掉量情况 | `n24049f734cd748629eef993` | - | ★ | `card_07` |
| 货主30天增掉量情况 | `w1b410cb116d84386b482b60` | - | ★ | `card_08` |
| 增掉量参数 | `c65e2b1d299c3463ab109679` | - | - | `card_09` |
| 货主7天增掉量情况 | `qef367f422bfe442393d87ba` | - | ★ | `card_10` |
| 未动销品种 | `n688f9543634d4edd9efe049` | - | ★ | `card_11` |
| 周销售结构分类 | `b156bce545a0146fdbc4226b` | - | ★ | `card_12` |
| 本外仓货主销售流向 | `laf47030824db4e58bb31a83` | - | ★ | `card_13` |
| 含税销售金额-除集采50% | `af1fa8ca75ff448008154935` | ★ | ★ | `card_14` |
| 仓库人工费率-除集采50% | `p3b20df500c3d443d9a49b9c` | - | ★ | `card_15` |
| 边际利润率-除集采50% | `p67c77ff4e53d445f8ce7acb` | - | ★ | `card_16` |
| 毛利率-除集采50% | `m19e38f20371a4fa38506b9b` | - | ★ | `card_17` |
| 配送费率-除集采50% | `b5c2bd792e04948369d78093` | - | ★ | `card_18` |
| 公司名称 | `mc4e04a8480f24497b7b3041` | - | - | `card_19` |
| 活动类型 | `hb786983ae51c4627994529c` | - | - | `card_20` |
| 品种明细 | `jf75e48a7b3e14c598f530be` | - | - | `card_21` |
| 客户类型 | `ve6d6f991f3114f8cb8414e9` | - | - | `card_22` |
| 品种明细 | `w54a4452f61bd4fbd8ef29fc` | - | - | `card_23` |
| 本仓外仓销售 | `s90e3bfe86ef84596827762c` | - | - | `card_24` |
| 价格带分层 | `r170d1716f8df4996b2bfda4` | - | - | `card_25` |
| 品种明细 | `fb757b751cad24bcd9535eb6` | - | - | `card_26` |
| 边际利润率分层 | `j6511159ff4e94328a1ab955` | - | - | `card_27` |
| 月份选择 | `n71de3fc24fc141bb8791c4a` | - | - | `card_28` |
| 不含税平台费率 | `sd6a1c4613ac140a4a7e3cd8` | - | ★ | `card_29` |
| 摇钱树货主名称 | `l572a34f53850433f9fd4703` | - | - | `card_30` |
| 商品名称 | `bfcf06b939ace4de58981d32` | - | - | `card_31` |
| 乐药编码 | `p91ac9208d04b4d1583f0590` | - | - | `card_32` |
| 省内外 | `ib13d4074904b4d8f9586366` | - | - | `card_33` |
| 指标变化趋势 | `qdf3aebb5872a46b3adc7164` | - | ★ | `card_34` |
| 时间区间 | `iff1fe185a68e43d9b3ae7e2` | - | - | `card_35` |
| 品种维度 | `ld92e4ad91b9849688064857` | - | - | `card_36` |
| 活动类型-省内外 | `qb1f252b3808a41428e64db4` | - | - | `card_37` |
| 商品编码 | `ecba873bef2a84002b623767` | - | - | `card_38` |
| 品种明细 | `ma52297d280534d1faf7a221` | - | - | `card_39` |
| 品种明细 | `t7d0790c7122d49c79030713` | - | - | `card_40` |
| 未命名的文本卡片 2026-09 15:48 | `l8b4332012cc142fc8e8a984` | - | - | `card_41` |
| 含税金额 | `gae7d900289c1433185017d9` | - | ★ | `card_42` |
| 分析维度 | `d4abe6f9d592d40d88019e14` | - | - | `card_43` |
| 毛利率 | `a238097a47e744dbeba52eb3` | - | - | `card_44` |
| 未命名的文本卡片 2026-09 16:57 | `w0829859674cc4120aeceb87` | - | - | `card_45` |
| 是否本仓 | `h9a0b5026ce314faaa2044d7` | - | - | `card_46` |
| 2026-04-09 18:02:11-drill-本仓外仓-省内外 | `e7357bdda0ba346a08a31b26` | - | - | `card_47` |
| 2026-04-09 18:04:30-drill-2026-04-09 18:02:11-drill-本仓外仓-省内外 | `p4bf2e8fea07d4e2591fd5d9` | - | - | `card_48` |
| 2026-04-09 18:05:33-drill-2026-04-09 18:04:30-drill-2026-04-09 18:02:11-drill-本仓外仓-省内外 | `a9fa6b2a5f0944975a42d5b5` | - | - | `card_49` |
| 2026-04-09 18:47:57-drill-毛利率 | `daf574c871b3248ceb37f532` | - | - | `card_50` |
| 品种明细 | `o070eb7928bde45eab260053` | - | - | `card_51` |
| 品种明细 | `w1eedd8c1f0b54c37888473a` | - | - | `card_52` |
| 销售&品种占比 | `kbe7ae8ffe2cf4519bc83c5f` | - | ★ | `card_53` |
| 品种明细 | `n0c26a82d5f2249e7a73598c` | - | - | `card_54` |
| 品种数 | `ab7204fb0e12c47b4a197447` | - | ★ | `card_55` |
| 品种明细 | `t426e5344a8a54e65afc49e9` | - | - | `card_56` |
| 配送费率 | `mfccaa5144a3f480ebb710cb` | - | ★ | `card_57` |
| 品种明细 | `he252fdbb4b7a40faa96c4ca` | - | - | `card_58` |
| 边际利润率 | `t0acb9bce5be54323a4e1313` | - | ★ | `card_59` |
| 品种明细 | `me99b8bdac81844c89840cf0` | - | - | `card_60` |
| 人工费率 | `x083106acc2a7458da819991` | - | ★ | `card_61` |
| 品种明细 | `g055f52bbff03474ab0b955f` | - | - | `card_62` |
| 毛利率 | `f9c74990d707a443b8118c9d` | - | ★ | `card_63` |
| 品种明细 | `ccd1bc552f8f246638ad8ee7` | - | - | `card_64` |
| 具体信息 | `of0312712317247529894588` | - | ★ | `card_65` |
| 药品id | `q5b6cc44e93144658bafe1c1` | - | - | `card_66` |
| 当前仓库存金额 | `i546a3cfb2bbb461d828f9f1` | ★ | ★ | `card_67` |
| 当前仓月销售目标 | `id3edc0b8bb9442cab7fd8fc` | ★ | ★ | `card_68` |
| 销售&库存 | `ee8cdf13773e341e2a2ec9f6` | ★ | ★ | `card_69` |
| 销售&库存_副本 | `xb185d37846594ecba135393` | ★ | ★ | `card_70` |
| 活动类型 | `taf241f244590412c881cae4` | - | - | `card_71` |
| 客户类型 | `b2cc06c72bb004274a53c30c` | - | - | `card_72` |
| 未动销品种明细 | `v9e773f713008410a832ee3c` | - | - | `card_73` |
| 品种明细 | `q0bdfed6d97eb4867b4a3b48` | - | - | `card_74` |
| 品种明细 | `g0d86a21b85f54d50b297d9f` | - | - | `card_75` |
| 品种明细 | `n5cbcfb1c150844a781af25f` | - | - | `card_76` |
| 活动分类 | `pc6cb3efb75ec403cbd362f5` | - | - | `card_77` |
| 品种明细 | `e5056cf54a17c45d1ac99b84` | - | - | `card_78` |
| 活动分类 | `s7b2768d5d1fb4a568d8c7c9` | - | - | `card_79` |
| 品种明细 | `b15e4b22d648f4b63bbbcb29` | - | - | `card_80` |
| 周销售结构趋势 | `qd42ceecb69e24645b4d8d66` | - | ★ | `card_81` |
| 周销售日期区间 | `n1e24de888f8344c3b2c1d1e` | - | - | `card_82` |
| 货主明细 | `k863c4647f27f479894e8cb2` | - | - | `card_83` |
| 货主明细 | `a982a92ab53eb4600b4855bd` | - | - | `card_84` |
| 品种明细 | `d850ab827f6464703982d5f3` | - | - | `card_85` |
| 商务经理 | `k714cc33abfd24badb320641` | - | - | `card_86` |
| 商务总监 | `caea28f67e94442f0858ee51` | - | - | `card_87` |
| 公司编码 | `wd0e42b3e89714db5a2b529d` | - | - | `card_88` |
| 出库日期 | `r42389253d3c942fabd6a7bd` | - | - | `card_89` |
| 品种维度 | `g7096ef55e5434dcabc5115c` | - | - | `card_90` |
| 品种明细 | `w0d69d837fc2f4e25a5f5ffa` | - | - | `card_91` |
| 省份明细_副本 | `t41a998b8638a4f24a909f18` | - | - | `card_92` |
| 当前仓边际利润额目标 | `c8d3805c153624731ad7fda1` | ★ | ★ | `card_93` |
| 是否金钱豹订单 | `l35887930f7d54c7094e41cd` | - | - | `card_94` |

### 0.3 一键取数（POST /api/card/<cdId>/data）

以「含税销售金额-除集采50%」为例，body（真实抓取，改 `filterValue` 即可换日期/条件）：

```json

{
 "filters": [
  {
   "name": "出库日期",
   "fdId": "a98b0457d2c174976a01fe60_month",
   "dsId": "adaa03de09dd84a74a5c19e5",
   "cdId": "af1fa8ca75ff448008154935",
   "fdType": "SUB_DATE",
   "parentFdName": "出库日期",
   "granularity": "MONTH",
   "filterType": "IN",
   "originFilterType": "IN",
   "sourceCdId": "n71de3fc24fc141bb8791c4a",
   "filterValue": [
    "2026-11"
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
 "name": "含税销售金额-除集采50%"
}

```

- 无筛选取全量：`filters:[]`；要按日期筛：filters 里 `fdId` 取 §5 字段表的日期字段，`filterType` 用 `BT`(区间两值) 或 `IN`(单值)。
- 取表格全部数据：`offset` 从0起、每页1000，靠 `hasMoreData` 翻页拼 `chartMain.row.values`(维度)+`chartMain.data[].v`(度量)。


### 0.4 一键导出指定卡片（POST /api/batchExportCardExcel）

导出某卡片（示例含真实参数，把 `cards[].cdId` 换成目标卡、`filters/dynamicParams` 换筛选值）：

```json

{
 "pgId": "vfab00567d6564534a037484",
 "cards": [
  {
   "cdId": "ee8cdf13773e341e2a2ec9f6",
   "saveFilters": false,
   "filters": [],
   "treeFilters": [],
   "dynamicParams": [],
   "dynamicFieldFilters": [],
   "combinationFilters": [],
   "layerTreeFilters": []
  },
  {
   "cdId": "af1fa8ca75ff448008154935",
   "saveFilters": false,
   "filters": [
    {
     "name": "出库日期",
     "fdId": "a98b0457d2c174976a01fe60_month",
     "dsId": "adaa03de09dd84a74a5c19e5",
     "cdId": "af1fa8ca75ff448008154935",
     "fdType": "SUB_DATE",
     "parentFdName": "出库日期",
     "granularity": "MONTH",
     "filterType": "IN",
     "originFilterType": "IN",
     "sourceCdId": "n71de3fc24fc141bb8791c4a",
     "filterValue": [
      "2026-11"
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
| 板块名称 | 摇钱树经营分析看板（摇钱树业务线） |
| 页面 URL | `https://bi.leyopharm.com/page/vfab00567d6564534a037484` |
| 账号权限 | 仅摇钱树（摇钱树项目部账号；运营部账号返回 1004 无权限） |
| 登录鉴权 | `python auth/bi_0登录器.py --reuse`（Cookie 通道；凭证已含 `x-dom-id`/`uIdToken`，执行器自动注入，无需手工拼头） |
| CLI 执行命令 | `python scripts/bi_b摇钱树/bi_b6摇钱树经营分析看板执行器.py --list-actions`（查 action）<br>`... --action card_01 --set filters=json:[...]` 取数；`--action export` 导出 |
| 说明 | 观远 BI 摇钱树看板「摇钱树经营分析看板」；pageId `vfab00567d6564534a037484`；卡片与接口见 §0.2 与 §2 |

### 1.2 文档全景图（本看板真实层级）

```
摇钱树经营分析看板

  └─ 边际利润率分层 [1卡]

       ├─ 边际利润率分类品种

  └─ 负边际利润额分层 [1卡]

       ├─ 边际利润额分类品种

  └─ 品种细表 [1卡]

       ├─ 品种明细

  └─ 货主细表 [1卡]

       ├─ 货主明细

  └─ 省份细表 [1卡]

       ├─ 省份明细

  └─ 品种增掉量情况 [2卡]

       ├─ 品种7天增掉量情况

       ├─ 品种30天增掉量情况

  └─ 货主增掉量情况 [3卡]

       ├─ 货主30天增掉量情况

       ├─ 增掉量参数

       ├─ 货主7天增掉量情况

  └─ （主视图/顶层） [3卡]

       ├─ 未动销品种

       ├─ 周销售结构分类

       ├─ 本外仓货主销售流向

  └─ （辅助卡片：筛选器/文本/下钻） [81卡]

       ├─ 含税销售金额-除集采50%

       ├─ 仓库人工费率-除集采50%

       ├─ 边际利润率-除集采50%

       ├─ 毛利率-除集采50%

       ├─ 配送费率-除集采50%

       ├─ 公司名称

       └─ ...另75卡

```


---
## 2. 信息查询（按真实前端名称分类）


### 2.0 通用接口

| 接口 | 方法 | 用途 |
|---|---|---|
| `/api/page-v3` | GET | 页面树 |
| `/api/page/vfab00567d6564534a037484` | GET | 本看板配置(cards/dsInfos/meta) |
| `/api/card/{cdId}/data` | POST | 卡片取数(核心) |
| `/api/selector/{cdId}/data` | POST | 筛选器候选 |


取数请求体：`{"filters":[...],"treeFilters":[],"dynamicParams":[],"dynamicFieldFilters":[],"combinationFilters":[],"layerTreeFilters":[],"isUniversalStructure":false,"rowExpand":null,"name":"卡片名"}`

成功判定 HTTP200+含 `chartMain`；分页 count/limit1000/offset/hasMoreData。


### 2.x 边际利润率分层（1卡）

| 卡片 | 类型 | cdId |
|---|---|---|

| 边际利润率分类品种 | CHART | `l8f0188622e704273928028b` |


### 2.x 负边际利润额分层（1卡）

| 卡片 | 类型 | cdId |
|---|---|---|

| 边际利润额分类品种 | CHART | `bda8486bcc74e4ba5adcf625` |


### 2.x 品种细表（1卡）

| 卡片 | 类型 | cdId |
|---|---|---|

| 品种明细 | CHART | `gddbf6313a1924f1484d0a77` |


### 2.x 货主细表（1卡）

| 卡片 | 类型 | cdId |
|---|---|---|

| 货主明细 | CHART | `x1d6fc682d04d438faab6fcd` |


### 2.x 省份细表（1卡）

| 卡片 | 类型 | cdId |
|---|---|---|

| 省份明细 | CHART | `x4f34e348ad624bd78786fff` |


### 2.x 品种增掉量情况（2卡）

| 卡片 | 类型 | cdId |
|---|---|---|

| 品种7天增掉量情况 | CHART | `k6c3ea8f4f7a0425bb937955` |

| 品种30天增掉量情况 | CHART | `n24049f734cd748629eef993` |


### 2.x 货主增掉量情况（3卡）

| 卡片 | 类型 | cdId |
|---|---|---|

| 货主30天增掉量情况 | CHART | `w1b410cb116d84386b482b60` |

| 增掉量参数 | SELECTOR | `c65e2b1d299c3463ab109679` |

| 货主7天增掉量情况 | CHART | `qef367f422bfe442393d87ba` |


### 2.x （主视图/顶层）（3卡）

| 卡片 | 类型 | cdId |
|---|---|---|

| 未动销品种 | CHART | `n688f9543634d4edd9efe049` |

| 周销售结构分类 | CHART | `b156bce545a0146fdbc4226b` |

| 本外仓货主销售流向 | CHART | `laf47030824db4e58bb31a83` |


### 2.x （辅助卡片：筛选器/文本/下钻）（81卡）

| 卡片 | 类型 | cdId |
|---|---|---|

| 含税销售金额-除集采50% | CHART | `af1fa8ca75ff448008154935` |

| 仓库人工费率-除集采50% | CHART | `p3b20df500c3d443d9a49b9c` |

| 边际利润率-除集采50% | CHART | `p67c77ff4e53d445f8ce7acb` |

| 毛利率-除集采50% | CHART | `m19e38f20371a4fa38506b9b` |

| 配送费率-除集采50% | CHART | `b5c2bd792e04948369d78093` |

| 公司名称 | SELECTOR | `mc4e04a8480f24497b7b3041` |

| 活动类型 | CHART | `hb786983ae51c4627994529c` |

| 品种明细 | DRILL | `jf75e48a7b3e14c598f530be` |

| 客户类型 | CHART | `ve6d6f991f3114f8cb8414e9` |

| 品种明细 | DRILL | `w54a4452f61bd4fbd8ef29fc` |

| 本仓外仓销售 | CHART | `s90e3bfe86ef84596827762c` |

| 价格带分层 | CHART | `r170d1716f8df4996b2bfda4` |

| 品种明细 | DRILL | `fb757b751cad24bcd9535eb6` |

| 边际利润率分层 | CHART | `j6511159ff4e94328a1ab955` |

| 月份选择 | SELECTOR | `n71de3fc24fc141bb8791c4a` |

| 不含税平台费率 | CHART | `sd6a1c4613ac140a4a7e3cd8` |

| 摇钱树货主名称 | SELECTOR | `l572a34f53850433f9fd4703` |

| 商品名称 | SELECTOR | `bfcf06b939ace4de58981d32` |

| 乐药编码 | SELECTOR | `p91ac9208d04b4d1583f0590` |

| 省内外 | SELECTOR | `ib13d4074904b4d8f9586366` |

| 指标变化趋势 | CHART | `qdf3aebb5872a46b3adc7164` |

|   时间区间 | SELECTOR | `iff1fe185a68e43d9b3ae7e2` |

| 品种维度 | DRILL | `ld92e4ad91b9849688064857` |

| 活动类型-省内外 | DRILL | `qb1f252b3808a41428e64db4` |

| 商品编码 | SELECTOR | `ecba873bef2a84002b623767` |

| 品种明细 | DRILL | `ma52297d280534d1faf7a221` |

| 品种明细 | DRILL | `t7d0790c7122d49c79030713` |

| 未命名的文本卡片 2026-09 15:48 | TEXT | `l8b4332012cc142fc8e8a984` |

| 含税金额 | CHART | `gae7d900289c1433185017d9` |

| 分析维度 | SELECTOR | `d4abe6f9d592d40d88019e14` |

| 毛利率 | CHART | `a238097a47e744dbeba52eb3` |

| 未命名的文本卡片 2026-09 16:57 | TEXT | `w0829859674cc4120aeceb87` |

| 是否本仓 | SELECTOR | `h9a0b5026ce314faaa2044d7` |

| 2026-04-09 18:02:11-drill-本仓外仓-省内外 | DRILL | `e7357bdda0ba346a08a31b26` |

| 2026-04-09 18:04:30-drill-2026-04-09 18:02:11-drill-本仓外仓-省内外 | DRILL | `p4bf2e8fea07d4e2591fd5d9` |

| 2026-04-09 18:05:33-drill-2026-04-09 18:04:30-drill-2026-04-09 18:02:11-drill-本仓外仓-省内外 | DRILL | `a9fa6b2a5f0944975a42d5b5` |

| 2026-04-09 18:47:57-drill-毛利率 | DRILL | `daf574c871b3248ceb37f532` |

| 品种明细 | DRILL | `o070eb7928bde45eab260053` |

| 品种明细 | DRILL | `w1eedd8c1f0b54c37888473a` |

| 销售&品种占比 | CHART | `kbe7ae8ffe2cf4519bc83c5f` |

| 品种明细 | DRILL | `n0c26a82d5f2249e7a73598c` |

| 品种数 | CHART | `ab7204fb0e12c47b4a197447` |

| 品种明细 | DRILL | `t426e5344a8a54e65afc49e9` |

| 配送费率 | CHART | `mfccaa5144a3f480ebb710cb` |

| 品种明细 | DRILL | `he252fdbb4b7a40faa96c4ca` |

| 边际利润率 | CHART | `t0acb9bce5be54323a4e1313` |

| 品种明细 | DRILL | `me99b8bdac81844c89840cf0` |

| 人工费率 | CHART | `x083106acc2a7458da819991` |

| 品种明细 | DRILL | `g055f52bbff03474ab0b955f` |

| 毛利率 | CHART | `f9c74990d707a443b8118c9d` |

| 品种明细 | DRILL | `ccd1bc552f8f246638ad8ee7` |

| 具体信息 | CHART | `of0312712317247529894588` |

| 药品id | SELECTOR | `q5b6cc44e93144658bafe1c1` |

| 当前仓库存金额 | CHART | `i546a3cfb2bbb461d828f9f1` |

| 当前仓月销售目标 | CHART | `id3edc0b8bb9442cab7fd8fc` |

| 销售&库存 | CHART | `ee8cdf13773e341e2a2ec9f6` |

| 销售&库存_副本 | CHART | `xb185d37846594ecba135393` |

| 活动类型 | SELECTOR | `taf241f244590412c881cae4` |

| 客户类型 | SELECTOR | `b2cc06c72bb004274a53c30c` |

| 未动销品种明细 | DRILL | `v9e773f713008410a832ee3c` |

| 品种明细 | DRILL | `q0bdfed6d97eb4867b4a3b48` |

| 品种明细 | DRILL | `g0d86a21b85f54d50b297d9f` |

| 品种明细 | DRILL | `n5cbcfb1c150844a781af25f` |

| 活动分类 | DRILL | `pc6cb3efb75ec403cbd362f5` |

| 品种明细 | DRILL | `e5056cf54a17c45d1ac99b84` |

| 活动分类 | DRILL | `s7b2768d5d1fb4a568d8c7c9` |

| 品种明细 | DRILL | `b15e4b22d648f4b63bbbcb29` |

| 周销售结构趋势 | CHART | `qd42ceecb69e24645b4d8d66` |

| 周销售日期区间 | SELECTOR | `n1e24de888f8344c3b2c1d1e` |

| 货主明细 | DRILL | `k863c4647f27f479894e8cb2` |

| 货主明细 | DRILL | `a982a92ab53eb4600b4855bd` |

| 品种明细 | DRILL | `d850ab827f6464703982d5f3` |

| 商务经理 | SELECTOR | `k714cc33abfd24badb320641` |

| 商务总监 | SELECTOR | `caea28f67e94442f0858ee51` |

| 公司编码 | SELECTOR | `wd0e42b3e89714db5a2b529d` |

| 出库日期 | SELECTOR | `r42389253d3c942fabd6a7bd` |

| 品种维度 | DRILL | `g7096ef55e5434dcabc5115c` |

| 品种明细 | DRILL | `w0d69d837fc2f4e25a5f5ffa` |

| 省份明细_副本 | CHART | `t41a998b8638a4f24a909f18` |

| 当前仓边际利润额目标 | CHART | `c8d3805c153624731ad7fda1` |

| 是否金钱豹订单 | SELECTOR | `l35887930f7d54c7094e41cd` |


---
## 3. 业务操作（按真实前端名称分类）


本看板为只读看板，业务操作=下钻/筛选/收藏。

| 操作 | 接口 | 方法 |
|---|---|---|
| 下钻 | `/api/drill/{datasetId}` | POST |
| 筛选候选 | `/api/selector/{cdId}/data` | POST |
| 收藏 | `/api/favorite/add`、`/api/favorite/list` | POST/GET |
| 书签 | `/api/bookmarks/{pageId}/list` | GET |


#### 货主增掉量情况

- 筛选器：增掉量参数


#### （辅助卡片：筛选器/文本/下钻）

- 下钻：品种明细, 品种明细, 品种明细, 品种维度, 活动类型-省内外, 品种明细, 品种明细, 2026-04-09 18:02:11-drill-本仓外仓-省内外, 2026-04-09 18:04:30-drill-2026-04-09 18:02:11-drill-本仓外仓-省内外, 2026-04-09 18:05:33-drill-2026-04-09 18:04:30-drill-2026-04-09 18:02:11-drill-本仓外仓-省内外, 2026-04-09 18:47:57-drill-毛利率, 品种明细, 品种明细, 品种明细, 品种明细, 品种明细, 品种明细, 品种明细, 品种明细, 未动销品种明细, 品种明细, 品种明细, 品种明细, 活动分类, 品种明细, 活动分类, 品种明细, 货主明细, 货主明细, 品种明细, 品种维度, 品种明细

- 筛选器：公司名称, 月份选择, 摇钱树货主名称, 商品名称, 乐药编码, 省内外,   时间区间, 商品编码, 分析维度, 是否本仓, 药品id, 活动类型, 客户类型, 周销售日期区间, 商务经理, 商务总监, 公司编码, 出库日期, 是否金钱豹订单


---
## 4. 数据导出（按真实前端名称分类）


### 4.0 通用导出接口

`POST /api/batchExportCardExcel` body：`{"pgId":"<pageId>","cards":[{"cdId":..,"saveFilters":false,"filters":[...],"dynamicParams":[...],"dynamicFieldFilters":[...],"treeFilters":[],"combinationFilters":[],"layerTreeFilters":[]}],"exportType":"PIVOT","saveType":"MANY_SHEET"}`

轮询 `GET /api/task/{taskId}` → FINISHED → `result.exportPath`(zip)。


本看板可导出 33 张卡片。


#### 边际利润率分层
可导出卡片：边际利润率分类品种


#### 负边际利润额分层
可导出卡片：边际利润额分类品种


#### 品种细表
可导出卡片：品种明细


#### 货主细表
可导出卡片：货主明细


#### 省份细表
可导出卡片：省份明细


#### 品种增掉量情况
可导出卡片：品种7天增掉量情况, 品种30天增掉量情况


#### 货主增掉量情况
可导出卡片：货主30天增掉量情况, 货主7天增掉量情况


#### （主视图/顶层）
可导出卡片：未动销品种, 周销售结构分类, 本外仓货主销售流向


#### （辅助卡片：筛选器/文本/下钻）
可导出卡片：含税销售金额-除集采50%, 仓库人工费率-除集采50%, 边际利润率-除集采50%, 毛利率-除集采50%, 配送费率-除集采50%, 不含税平台费率, 指标变化趋势, 含税金额, 销售&品种占比, 品种数, 配送费率, 边际利润率, 人工费率, 毛利率, 具体信息, 当前仓库存金额, 当前仓月销售目标, 销售&库存, 销售&库存_副本, 周销售结构趋势, 当前仓边际利润额目标


---
## 5. 字段口径与坑

> 全量字段（含 `fdId` / `fdType` / 是否可筛选）已入索引源，按需查询：
>
> `python task/数据查询/查询引擎/结构查询.py --doc d_bi_摇钱树经营分析看板`　　`python task/数据查询/查询引擎/结构查询.py <关键词>`

#### 5.0 字段获取机制速查

**静态字段**（字段名固定，直接按名取）：
见本文各接口的返回字段说明。

**动态字段**（随账号/配置/页签变化）：
本文标注「**动态**」的字段项，需先调该行注明的字典/枚举接口取值后再用；
**不要硬编码**取值集合。

> 本速查只做索引，字段的完整含义与示例以正文各表为准。


### 5.1 不可筛选字段

`src=卡片计算` 的字段只能用于取数返回，放进 `filters[]` 会返回 `1012`。
本看板 272 个卡片计算字段；只看可筛选字段：`结构查询.py --doc d_bi_摇钱树经营分析看板 --filterable`。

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
遇无法解决问题用 Scrapling 逆向：下载源码→梳理依赖→前端拆解→延伸后端→梳理静态/动态内容与控件接口参数→建会话记录→分析计划→自审→编写→设计测试验证六章完整性与易读易用→多维评分完善→交付。


### 6.2 核心原则
①多思考不放弃缺啥补啥；②优先源码注意多次跳转内容；③源码不可解则UI实测不遗漏子界面；④不重复/按需精准分析；⑤需登录告知用户；⑥用户单独要求优先；⑦第一性原理有轻重计划多维测试严格校验；⑧100%把握再交付。


### 6.3 本看板踩坑
- 无权1004换项目部账号；- fdId错1012查`结构查询.py`；- 复杂报表5001非调用错误；- 401/1017重扫；- 导出参数 exportType=PIVOT/saveType=MANY_SHEET；- 表格数据取row.values+data；- 大卡offset分页。


### 6.4 自检
六章✓ 层级真实名✓ 接口参数✓ 易读✓ Agent易用✓ 链路优异✓。