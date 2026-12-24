# 在 Panel 切换运行中的 Bot

- 日期：2026-12-24
- 贡献者：Churk-Ben
- 关联 PR：[#127](https://github.com/AuroraBot-Dev/AuroraBot/pull/127)

## 行为变化

Panel 可在同页添加多个运行中的后端，按 Bot 选择 Agent。输入、附件草稿、运行记录、停止、重试与状态观察归属各自连接。切换保留其他连接，断开不停止宿主。交流端点装配时通过存储服务定位目录并复用 Bot 身份校验。正式启动入口只开放已登记的白名单只读键，支持基础对话预设。

## 兼容性与迁移

`/conversation/info` 新增可选 `bot`，只含 `bot_id` 与 `display_name`。无元数据的旧后端按地址区分，错误元数据拒绝装配。既有会话请求、公共 ID、配置和快照无需迁移。手动连接与草稿仅在本页保留。重连发现 Bot ID 改变时须移除后重加；若同址替换的两个旧后端都没有 ID，须主动移除旧连接再添加。详见 [Panel 运行指南](../../docs/architecture/panel.md)。

## 验证

- `uv run --locked pytest packages/aurora_bot/tests/unit/test_conversation.py tests/e2e/test_bot_entry.py tests/contract/test_plugin_metadata.py -q`：21 项通过。`pnpm exec vitest run packages/aurora_client/src/__tests__`：51 项通过。覆盖装配身份、旧目录及未登记键问题。
- `uv run --locked python scripts/generate.py --check`、`uv run --locked aurora-meta generate packages/aurora_bot --check`、Pyright 及工作区 wheel 构建通过；隔离安装核对 control、agent 边界及 Bot 契约。
- `pnpm --filter @aurorabot/panel typecheck` 和 Panel oxlint 通过。`pnpm exec vitest run apps/aurora_panel/tests packages/aurora_client/src/__tests__` 共 102 项通过。新增回归核对重连快照、同名 Agent 的操作与异步附件归属、同 ID 配置切换及放弃草稿确认。
- Chromium 实测两个独立宿主和 FakeModel：Alice、Bob 的 `main` 对话与草稿隔离，错误令牌不影响已有连接，并发运行可定向停止，断开 Alice 的 WebSocket 后重新订阅并恢复状态且 Bob 保持在线。公开状态、390px 窄屏及卸载复验通过，无页面异常。
- `uv run --locked pytest tests/e2e/test_bot_entry.py --durations=6 -q`：9 项通过。根入口复用本机 HTTP MCP 夹具，避免两次独立进程启动；CLI/API 产品测试仍覆盖 stdio。首次运行等到假模型收到请求再查询状态，避免 API 先就绪时误报 404。
- Windows、Python 3.12，依赖已安装，`TEMP`、`TMP` 指向仓库外与 uv 缓存同盘的独立目录：`pnpm exec uv run --locked aurora check` 通过，墙钟 11.23 秒；`pnpm exec uv run --locked aurora check --full` 通过，墙钟 52.53 秒（Python 1249、Vitest 145、原生终端 6）。
- 重启后首次使用系统临时目录的两档检查通过，墙钟 25.77 / 68.19 秒，超过预算。中间两次完整复测分别遇到 MCP 清理、记忆归档超时，两项单独复跑及最终全量均通过，未放宽超时或减少检查范围。
