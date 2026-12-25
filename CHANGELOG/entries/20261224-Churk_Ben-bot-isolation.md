# 补齐双 Bot 隔离验收并修正管理命令错误输出

- 日期：2026-12-24
- 贡献者：Churk_Ben
- 关联 PR：[#125](https://github.com/AuroraBot-Dev/AuroraBot/pull/125)

## 行为变化

- 新增 `tests/e2e/test_bot_isolation.py`，用模拟群聊来源、假模型和假嵌入覆盖 [Bot 个体与独立空间](../../docs/architecture/bot.md) 的 v0.9 双 Bot 验收场景 2–4：
  - 两个 Bot 订阅同一模拟群聊；Alice 消费并处理第一条事件后暂停，Bob 独立判断、安排并执行计划唤醒，第二条事件到来后两者消费位置仍互不推进。
  - 两个 Bot 都装配名为 `main` 的 Agent；Alice 写入私有记忆并由她自己检索命中，Bob 的记忆检索结果、模型上下文、快照及数据目录中均不出现该内容；同一世界事件和记忆数据库分别落在各自 `data/<bot_id>/namespaces/` 下。
  - 复用既有启停隔离用例的结论，并补充分别停止、重启后核对 Bot 身份、事件消费位置、计划唤醒、私有记忆归属，以及重启期间另一 Bot 继续处理事件。
- 场景 5 所需的备份与恢复能力尚未实现，在文档和本条目中明确标为后续，不提供模拟备份实现。
- `scripts/bot.py` 的 `create`、`list`、`rename`、`migrate` 管理命令出错时，`main()` 改为直接向标准错误输出错误信息并返回非零退出码，不再记录为宿主「启动失败」；正常启动错误处理不变。
- 更新 [Bot 个体与独立空间](../../docs/architecture/bot.md) 的「实现现状与迁移边界」，记录已完成的双 Bot 隔离验收和后续备份恢复范围。

## 兼容性与迁移

无生产数据或公共接口变更。`scripts/bot.py` 仅调整管理命令失败时的输出与日志方式；公共 ID、插件、装配、配置、快照和 SQLite 结构均保持不变，不需要迁移。

## 验证

- 新增 `tests/e2e/test_bot_isolation.py`（3 个场景用例）与 `tests/e2e/test_bot_workspace.py` 的管理命令错误用例：覆盖现有用例无法验证的共享来源独立消费与唤醒、同名 Agent 记忆隔离及重启后的游标/计划归属，并防止管理命令错误再被记录为启动失败。
- `uv run --locked pytest tests/e2e/test_bot_isolation.py tests/e2e/test_bot_workspace.py -q`：6 passed，3.05 秒（命令墙钟 3.81 秒）。
- `uv run --locked aurora check`：通过，实测 11.01 秒。
- `uv run --locked aurora check --full`：通过，1244 passed，实测 55.15 秒。
