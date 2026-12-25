# 停机备份、恢复和迁移单个 Bot

- 日期：2026-12-25
- 贡献者：Churk_Ben
- 关联 PR：[#130](https://github.com/AuroraBot-Dev/AuroraBot/pull/130)

## 行为变化

- `aurora bot backup <bot_id> <备份目录>` 和 `aurora bot restore <备份目录>` 分别用 `--data-dir` 指定源根和目标根。按原身份保留 `bot.toml`、配置、框架存储及插件数据，排除环境文件、日志和临时文件。备份不加密，不脱敏业务内容，须妥善保管。
- 目录备份通过版本清单核对身份、目录与文件 SHA-256。复制到临时目录、校验后发布。冲突和损坏均拒绝，不覆盖已有目录或同名个体，不删除源目录。
- `aurora_bot.runtime` 的 `operations` 实例通过 `storage` 持有当前系统用户的 Bot 身份锁，覆盖最终落盘。备份、恢复和同 ID 的另一份装配不能同时持锁。其他 Bot 可继续运行。

## 兼容性与迁移

- 公共 ID、预设选择和快照格式不变。旧单根布局继续可用；使用单 Bot 备份前须停机并显式 `migrate` 分配身份。不同用户或机器之间须自行停用源端，避免同时运行。参见[迁移步骤](../../apps/docsite/guide/operations.md#备份和迁移单个-bot)。
- 已保存的未确认工具轮次随原快照恢复，后续输入不会自动重放原调用。保留既有 ctx 合并写入机制。异常退出及旧备份可能缺失较新的消费位置或计划，外部结果须人工核对，见[取消与恢复](../../docs/architecture/execution.md#取消与恢复)。

## 验证

- `uv run --locked pytest tests/e2e/test_bot_entry.py tests/e2e/test_bot_isolation.py tests/e2e/test_bot_workspace.py tests/e2e/test_product_presets.py packages/aurora_core/tests/unit/test_storage.py tests/contract/test_plugin_metadata.py -n 4 --dist worksteal --tb=line -q`：34 项通过。按用例隔离用户目录，保留真实跨进程锁竞争。
- 扩展双 Bot 回归：在写入生效但确认失败后停止 Alice，保持 Bob 运行，跨根迁移 Alice，再推进原计划和重启。核对双方身份、计划、记忆、轨迹、事件游标及证据；实际写入次数为 1，原批次未开始项为 0。补充离线命令、文件损坏与发布失败的拒绝验证。
- 隔离目录实跑 `uv run --locked aurora bot` 的 `create`、`backup`、`restore`：只迁移 Alice，源保留；日志和环境文件未带入，重复操作和损坏备份拒绝。未调用真实供应商。
- `uv run --locked aurora check` 12.20 秒、`uv run --locked aurora check --full` 56.36 秒，通过。`uv run --locked aurora donk verify`、文档站构建、16 个 wheel 构建与 `uv run --locked python scripts/verify_wheels.py --wheels build/long-running/wheels --python 3.12` 的 12 组隔离安装验收通过。
