# 版本维护

- 当前版本：7.6.3（发布源改至 quruanpu/ly_yunxiaozhu；版本维护层新增作者信息；纯元数据，行为不变）
- 上一版：7.6.2（技能改名"乐药运小助"，当前形态3文件（SKILL/manifest/README）同步；纯改名，行为不变）
- 上一版：7.6.1（清理历史说明与死代码：代码注释中的"旧实现/vX.Y修复/曾/原按"改为陈述当前规则；删 adapter 5个零调用函数与 registry 3个死字段；订正6处过时描述（旧名/两池/两库/四类）；保留方法论知识本身的历史与维护手册的版本记录。纯清理，行为不变）
- 上一版：7.6.0（技能改名"乐药小助理"；清理 lyzsk 公共池全部残留——删 client.py 旧客户端函数族(406→136行)、删 registry ops-pool 与 pool-api.md、eval 守门改"无旧端点残留"更严断言；旧行为全保留，仅更干净）
- 上一版：7.5.2（精简 §3.1 高频歧义裁决表：保留8行歧义词→候选板块骨架（确定性兜底），字段级细节回归对应板块 main.md §2；经独立盲测验证 recall 4/4 仍正确裁决、细节未丢失；冻结锚人发布，行为不变）
- 上一版：7.5.1（修复 eval 行为探针：hub空结果断言的 mock 对象从已停用的 fetch_by_ids 改为 supabase_get，经独立盲测验证探针有效——注入坏逻辑时 eval 正确 FAIL；只改测试探针，不改产品行为）
- 上一版：7.5.0（线上库全面迁移：移除 lyzsk 公共池活跃调用，线上知识统一走 Supabase knowledge_items，新增 knowledge_sync 增量拉取落 knowledge/online_knowledge.json（merge_file 保历史、source=online 参与召回）；read 改走 supabase；ops-pool 标 enabled=false 软删除；旧行为兼容保留，召回算法与路由裁决零改）
- 上一版：7.4.1（新增交付物验收 rubric：把用户 40+ 轮迭代的验收标准——逻辑链闭环/数据支撑/方法导向/极简/三行式——显性化为独立规范文档，供 agent 自评与评估 agent 使用；纯文档新增，不改行为）
- 上一版：7.4.0（复现级审查修复：sync 拦截失败/空池响应防两池清空；undo/credit/ingest 写者改 mutate 锁内读改写根治并发丢更新；execute 加路径 containment 护栏；eventstore 常量回归 paths 单一权威；3 处文档订正。旧行为全保留，召回算法与路由裁决零改）
- 上一版：7.3.1（全技能审查修复：建结构库.py --check 判据由"空库纯净"改为"数据就绪"——随包满库不再误判exit=4；同步用户区物理分区文档 knowledge/meta；清当前态幽灵引用；行为纠错，召回算法与路由裁决零改）
- 上一版：7.3.0（检索改造：结构查询三级都查+合并去重+分层排序，agent可见全部相关候选自行选择；输出契约不变）
- 上一版：7.2.0（结构库v6：result/query表新增interface_type多值标记(query/result/export/write)，支持按意图快速定位；54子功能字段全量入库1827result+694query）
- 上一版：7.1.1（SCM登录器健壮性修复：缺依赖明确报错+worker异常回传，消除验证码"加载中"假死）
- 上一版：7.1.0（线上库接入：新增 Supabase 线上知识/反馈/案例/调用记录/通用兜底五表读写；埋点带外队列；反馈合入现有 feedback 链；案例经 eventstore merge_file 落本地供 recall 消费）
- 上一版：7.0.0（线上库独立：线上库访问收敛到 task/默认信息库；eventstore 下沉 L4 资源协调层；sync/read/client 从进化层移出；eval 守门与文档同步）（阶段B全量事件化：append-only事件日志+纯函数投影+O_EXCL退避锁+os.replace原子落盘+schema upcast；evolution_bridge；七环闭环）
- 版本权威源：`SKILL.md` frontmatter / `manifest.json` / 本文件三处平级，eval 强校验一致（eval 从本行读版本号）
- 完整维护说明：见同目录 `MAINTENANCE.md`（结构 / 层级 / 依赖 / 更新 / 回滚）
- 本包为唯一正版：运行时不拉取 / 不更新 / 不部署；默认按需升级，可选平台每周定时调度，详见手册 §4.3
- 禁止绕过：先读 SKILL.md 入口与路由再动手；已绕过立即回补
- 事件驱动：使用前每天首次做两池同步 + 完整性校验；使用后回写 feedback

## v6.0.0（2026-12-16）
- 用户区与L4全面重构：统一逻辑名模型（file_path唯一入口），目录即命名空间，天然免疫重名
- 用户区重排：8可召回json→data/knowledge/，archive→data/meta/，index/cache原样保留
- 删除inbox_dir/inbox_file兼容别名，无兼容层、无残留
- 冻结锚（recall/ingest/session/eval）纯路径委托，算法/判据/GOLDEN零改
- eval 79/79 strict76/76 + 6项端到端验证全过
