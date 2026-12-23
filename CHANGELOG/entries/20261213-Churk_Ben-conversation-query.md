# 修复带附件消息的回执查询

- 日期：2026-12-13
- 贡献者：Churk_Ben
- 关联 PR：[#116](https://github.com/AuroraBot-Dev/AuroraBot/pull/116)

## 行为变化

- Panel 提交带附件消息后，查询回执不再携带附件导致 400。共享客户端只发送会话、实例和请求 ID，Panel 和 TUI 均可直接使用原提交对象，重试保留原文和附件。

## 兼容性与迁移

- 查询接口和服务端契约保持不变。无公共 ID、配置或快照迁移。

## 验证

- 扩展现有客户端用例，核对两个实际出站请求体，覆盖工作台假客户端只按请求 ID 返回回执时漏掉的多余字段。修复前断言失败，修复后 `pnpm exec vitest run packages/aurora_client/src/__tests__/client.test.ts apps/aurora_panel/tests/workbench.test.ts apps/aurora_tui/tests/workbench.test.ts` 通过 63 项。
- `pnpm exec node --input-type=module` 将 Panel 和共享客户端编码的请求交给本地 Python 会话端点，纯文本和附件的提交、查询均返回 200。使用模拟传输和业务提交。
- `uv run --locked aurora check` 通过，墙钟 8.46 秒。`uv run --locked aurora check --full` 通过，墙钟 44.54 秒，包括 1222 项 Python、134 项 Vitest 和 6 项原生终端测试。
