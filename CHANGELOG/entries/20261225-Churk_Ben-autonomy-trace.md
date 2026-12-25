# 从环境变化追查 Bot 的决定、计划、行动与记忆

- 日期：2026-12-25
- 贡献者：Churk_Ben
- 关联 PR：[#128](https://github.com/AuroraBot-Dev/AuroraBot/pull/128)

## 行为变化

- Panel 的「自主行为」按当前 Bot 和 Agent 展示最近 64 条记录。可从来源、消息或记录 ID 查找，单独筛选明确选择继续观察的记录。忙碌、暂停、没有材料和失败分别显示。
- 从实际观察的引用核对投递和接纳，再按运行、工具轮次和调用身份追查行动。计划按创建调用关联，唤醒后继续追到新运行。成功的 `memory_write` 留下记忆 ID 和版本；共享运行中的工具可能与多条输入有关。
- 轨迹不收录事件正文、模型推理、工具参数或记忆正文。材料及关联记录有数量上限，缺少记录时应查阅原始证据。

## 兼容性与迁移

`aurora_bot.runtime` 新增按 `instance_id` 保存的 `org.aurora.bot:state/autonomy_trace`，正式启动入口只读开放。旧快照无需迁移，不回填历史；回退到未登记该状态的旧版前请保留升级前备份。默认预设、配置、调度和工具权限不变，不自动写记忆或重试外部动作。完整链路需[显式接入相关能力](../../apps/docsite/guide/context.md#启用主动能力)。

## 验证

- `uv run --locked pytest tests/e2e/test_bot_isolation.py tests/e2e/test_cadence_decision.py tests/e2e/test_cadence.py tests/e2e/test_self_control.py tests/e2e/test_bot_entry.py packages/aurora_bot/tests/unit/test_action_evidence.py -q`：83 项通过。扩展双 Bot 场景核对同一事件的沉默与介入、到期唤醒后的工具证据和记忆版本、隔离与重启；复用忙碌运行和窗口裁剪用例核对真实接纳与保留顺序。
- `pnpm exec vitest run apps/aurora_panel/tests/app.test.ts apps/aurora_panel/tests/workbench.test.ts`：29 项通过。新增页面交互用例核对单独筛选沉默、投递与接纳差异、切换目标和断线清理。
- Chrome 连接隔离演示宿主，以模拟群聊和假模型核对[登记计划、到期唤醒并写入和读回记忆](../../docs/architecture/images/panel-autonomy.png)及[窄屏筛选主动沉默](../../docs/architecture/images/panel-autonomy-silence.png)。未调用真实模型供应商。
- `uv run --locked aurora check`：通过，墙钟 11.30 秒；`uv run --locked aurora check --full`：通过，墙钟 53.44 秒（Python 1249 项、Vitest 146 项、原生终端 6 项）。
- `pnpm --filter @aurorabot/panel build`、`pnpm --filter @aurorabot/docsite build`、`uv run --locked aurora-meta generate --check`、`uv run --locked aurora donk verify` 均通过。
- `uv build tooling/aurora_meta_build --wheel --out-dir build/autonomy-meta`、`uv build --all-packages --wheel --find-links build/autonomy-meta --out-dir build/autonomy-wheels`、`uv run --locked python scripts/verify_wheels.py --wheels build/autonomy-wheels --python 3.12`：构建、隔离安装、代表运行与恢复验收通过。
