# 在 Panel 切换运行中的 Bot

- 日期：2026-12-24
- 贡献者：Churk-Ben
- 关联 PR：[#127](https://github.com/AuroraBot-Dev/AuroraBot/pull/127)

## 行为变化

Panel 可在同页添加多个运行中的后端，按 Bot 选择 Agent。输入、附件草稿、运行记录、停止、重试与状态观察归属各自连接。切换保留其他连接，断开不停止宿主。交流端点装配时通过存储服务定位目录并复用 Bot 身份校验。正式启动入口只开放已登记的白名单只读键，支持基础对话预设。

## 兼容性与迁移

`/conversation/info` 新增可选 `bot`，只含 `bot_id` 与 `display_name`。无元数据的旧后端按地址区分，错误元数据拒绝装配。既有会话请求、公共 ID、配置和快照无需迁移。手动连接与草稿仅在本页保留。

## 验证

- `uv run --locked pytest packages/aurora_bot/tests/unit/test_conversation.py tests/e2e/test_bot_entry.py tests/contract/test_plugin_metadata.py -q`：21 项通过。`pnpm exec vitest run packages/aurora_client/src/__tests__`：51 项通过。覆盖装配身份、旧目录及未登记键问题。
- `uv run --locked python scripts/generate.py --check`、`uv run --locked aurora-meta generate packages/aurora_bot --check`、Pyright 及工作区 wheel 构建通过；隔离安装核对 control、agent 边界及 Bot 契约。
- 使用独立宿主和 FakeModel 在 Chromium 验证 Alice、Bob 同名 `main` 的对话、草稿切换、并发运行与定向停止、公开状态及窄屏布局。页面卸载修正后待复验。
- `pnpm --filter @aurorabot/panel typecheck` 通过。`pnpm exec vitest run apps/aurora_panel/tests` 最近 50/51 通过，配置草稿切换用例未找到第二个连接按钮。新增回归用于核对重连快照、跨连接操作及异步附件归属。待完成 `uv run --locked aurora check` 和 `uv run --locked aurora check --full` 并记录墙钟时间。
