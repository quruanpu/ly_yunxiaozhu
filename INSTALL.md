# 安装

1. 技能包放到 WorkBuddy skills 目录（本目录即技能根）
2. Python 3.10+；召回引擎基于纯标准库（BM25 + 中文 bigram），L3 零外部依赖
3. 执行器依赖 requests/PIL/openpyxl（结构库校验：`python -S task/数据查询/查询引擎/建结构库.py --check`）
4. 首次使用：`python -S evolution/register/verify_integrity.py` → `python -S evolution/register/register_task.py` → `python -S task/默认信息库/sync.py`（与 SKILL.md 一致；环境不兼容时去掉 `-S`）
5. 用户区默认 `%LOCALAPPDATA%\leyao-seed`，可用 `LEYAO_SEED_HOME` 覆盖；数据在此，技能更新不覆盖
6. 凭证由各登录器自管，落 `%LOCALAPPDATA%\<系统>\`；Agent 不索要 token、不代扫码

> 原生集成：统一单元规范见 `evolution/UNIT_SCHEMA.md`，沉淀判据见 `evolution/DISTILL_RULES.md`。
