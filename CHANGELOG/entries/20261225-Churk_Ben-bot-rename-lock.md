# 修复 Bot 改名未互斥运行身份

- 日期：2026-12-25
- 贡献者：Churk_Ben
- 来源：[集成 PR #131 的改名风险评审](https://github.com/AuroraBot-Dev/AuroraBot/pull/131#discussion_r5054457471)
- 关联 PR：[发布准备 #132](https://github.com/AuroraBot-Dev/AuroraBot/pull/132)

## 行为变化

- `rename_bot` 在读取 Bot 元数据、校验目录及执行写入、移动前，按 ID 排序获取新旧身份的既有非阻塞 `bot_lock`；任一身份被占用时拒绝改名，并释放已获取的锁。
- 两把锁覆盖改名和失败回滚；成功或异常退出均释放锁。目录移动或元数据替换失败时保留原目录与原元数据；目录回滚本身失败仍显式报错，不掩盖恢复失败。

## 兼容性与迁移

- 不改变公开 ID、插件、配置、快照或依赖，无需迁移数据。运行中或正执行离线操作的新旧身份现在会拒绝改名，须等待占用结束后重试。

## 验证

- `uv run --locked pytest packages/aurora_bot/tests/unit/test_bots.py -q`：22 项通过，pytest 报告耗时 1.80 秒。
- `uv run --no-sync ruff check packages/aurora_bot/src/aurora_bot/bots.py packages/aurora_bot/tests/unit/test_bots.py`：通过。
- `uv run --no-sync ruff format --check packages/aurora_bot/src/aurora_bot/bots.py packages/aurora_bot/tests/unit/test_bots.py`：通过，2 个文件无需调整。
- 改名用例使用隔离用户目录。扩展既有成功与回滚用例，在同一份数据上依次验证新旧身份占用时拒绝、文件内容不变及释放后重试成功；分别验证目录移动和元数据替换失败、回滚期间两把锁仍被占用及退出后的锁释放。
- Windows、Python 3.12、依赖已安装，`TEMP` 和 `TMP` 指向与 uv 缓存同盘的独立目录。`uv run --locked aurora check` 墙钟 12.46 秒，`uv run --locked aurora check --full` 独立运行 58.46 秒，均通过（Python 1265 项、38 条警告，Vitest 146 项，原生终端 6 项）。
- 耗时存在波动：首次系统临时目录快速检查 35.81 秒；同盘目录合并重复夹具前完整检查 67.95 / 62.90 秒，合并后与其他操作并行时 60.90 秒，均通过但超预算。未增加 worker 或减少检查范围。
