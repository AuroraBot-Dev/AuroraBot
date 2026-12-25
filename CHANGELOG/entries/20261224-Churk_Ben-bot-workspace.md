# 实现 Bot 身份与独立数据目录

- 日期：2026-12-24
- 贡献者：Churk_Ben
- 关联 PR：[#124](https://github.com/AuroraBot-Dev/AuroraBot/pull/124)

## 行为变化

- 新增 `aurora_bot.bots`，按显示名的稳定哈希管理 Bot 个体：显示名规范化（NFC、去除首尾空白）后取 SHA-256 前 16 位小写十六进制作为 `bot_id` 和 `data/<bot_id>/` 目录名，目录内 `bot.toml` 保存 `schema_version`、`bot_id` 和 `display_name`。加载时核对三者一致，拒绝手工改动导致的不一致。
- 显示名按 NFC + casefold 去重；创建先在临时目录复用预设初始化与框架目录分配，完成后一次性改名为目标目录，不覆盖或复用已有目录；失败清理临时目录。改名会重新计算 `bot_id` 并迁移目录，元数据替换或目录移动失败时回滚到原路径。
- `scripts/bot.py` 增加 `--bot <bot_id>` 选择个体目录：存在多个 Bot 时要求显式选择，只有一个新 Bot 时自动选择；直接传入带 `config/host.toml` 的根目录（含旧布局）和空目录原行为保持不变。
- 增加 Bot 管理命令 `aurora bot create <显示名>`、`list`、`rename <bot_id> <新显示名>`、`migrate <显示名>`（对应 `scripts/bot.py`），不加载环境文件或启动运行资源。旧数据不自动迁移；显式迁移时把旧根目录内容暂存后一次性移入新身份目录，失败恢复原位置，保留配置、快照和数据库，并跳过其他 Bot 目录。
- 补充[Bot 个体与独立空间](../../docs/architecture/bot.md)中的身份规则、迁移边界和当前实现状态。

## 兼容性与迁移

现有 `data/` 旧布局在显式运行 `aurora bot migrate <显示名>` 前保持可用，不被移动或改写；`scripts/bot.py --data-dir` 原用法不变。公共 ID、装配、快照和 SQLite 结构均未改变。改名或迁移会改变 Bot 目录路径，依赖旧路径的外部脚本需按新 `bot_id` 或目录调整。`aurora bot` 的 CLI 摘要同步说明管理子命令。

## 验证

- 新增 `packages/aurora_bot/tests/unit/test_bots.py`：锁定哈希与元数据契约，覆盖创建不覆盖、发现选择、改名回滚和旧数据迁移失败回滚；新增 `tests/e2e/test_bot_workspace.py`：覆盖脚本选择个体目录，以及同一预设创建的两个 Bot 各自独立宿主启动、停止、重启时提示词、快照和运行状态隔离。现有用例无法覆盖哈希身份、目录迁移回滚及双宿主生命周期，故单独验证。
- `uv run --locked pytest packages/aurora_bot/tests/unit/test_bots.py tests/e2e/test_bot_workspace.py -q`：14 passed，1.52 秒。
- `uv run --locked aurora check`：通过，实测 10.44 秒。
- `uv run --locked aurora check --full`：通过，实测 55.68 秒。
- 冒烟 `uv run --locked aurora bot create Alice --preset simple --data-dir <临时目录>`、`aurora bot list` 及无旧数据的 `migrate` 报错路径；未在仓库现有用户 `data/` 上执行迁移。
