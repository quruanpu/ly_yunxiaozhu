# 乐药小助理

乐药业务智能技能：数据分析、销售复盘、系统自动化操作与业务知识问答。

五层架构：L1 入口（SKILL.md）/ L2 任务处理（task/）/ L3 自我进化（evolution/ OS 内核）/ L4 资源协调（resources/）/ L5 版本维护（version/）。

核心：以原生 BM25 + 中文 bigram 为零依赖检索引擎，统一注册与管理一切可描述内容（零 Docker / 零模型 / 零第三方库）；L2 保留业务资产本体（执行器 / 契约 / 字段字典 / 方法论），语义统一注册进 OS。目录结构、依赖环境与更新方式见 `version/MAINTENANCE.md`。

详见 SKILL.md。
