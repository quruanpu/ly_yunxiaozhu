# 默认信息库
线上知识自动拉取落盘与回池核验的唯一入口。
用法：python -S task/默认信息库/sync.py ； python -S task/默认信息库/read.py --pool-id <id>
配置 registry.json；网络 client.py；落盘经 ingest（统一入口）→ resources/eventstore。
