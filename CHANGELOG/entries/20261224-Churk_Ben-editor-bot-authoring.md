# 在 Editor 中选择 Bot 并保存工作流程与资产

- 日期：2026-12-24
- 贡献者：Churk_Ben
- 关联 PR：[#126](https://github.com/AuroraBot-Dev/AuroraBot/pull/126)

## 行为变化

- `pnpm editor` 打开「我的 Bots」。可选已有个体，或用正式预设、基础对话预设命名并新建 Bot。顶栏显示当前名称和 ID，返回列表前确认未保存的装配草稿归属。
- 本机开发服务复用 `aurora_bot.bots` 与宿主装配查询，每次按 Bot 身份和 `config/host.toml` 定位装配。工作流程、资产、提示词和试排使用同一份选择，切换后清空草稿和导航记录，丢弃过期查询结果。
- 在 Bot 工作区预览差异并确认后，可将草稿保存到该 Bot 的装配文件。服务端根据结构化改动生成 TOML，静态解析并复核文件选择和磁盘版本后原子替换。保存成功重新读取，冲突时保留草稿。资产仍单独保存。
- [Editor 指南](../../docs/architecture/editor.md)补充「我的 Bots」和 Agent 工作区实拍图。[开发约定](../../AGENTS.md)要求所有涉及 UI 的 PR（含 TUI、Web UI）在描述中提供改后截图或可直接打开的稳定图片链接。

## 兼容性与迁移

- 旧项目、预设、安装助手、自选装配和插件库保留在开发入口，装配仍只下载副本。编辑预设资产会修改发行模板。浏览器整页刷新返回 Bot 列表。
- Bot 工作区要求装配位于该 Bot 的 `config/` 内，支持子目录。未更改公共 ID、装配格式、快照、依赖或 CLI 行为，不自动迁移旧数据。保存不会重启宿主，运行兼容性需另行验证。

## 验证

- `uv run --locked pytest tests/e2e/test_configuration_editor.py tests/e2e/test_bot_workspace.py packages/aurora_bot/tests/unit/test_bots.py -q --durations=3`：19 项通过。新增一条开发服务回归，验证同预设双 Bot 间不能互用装配或资产修订，嵌套装配仍从所属配置根目录读取资产，并拒绝过期、越界保存。
- `pnpm --filter @aurorabot/editor build` 通过。Playwright 和 Chromium 在独立临时工作区按[双 Bot 保存与重开](../../docs/architecture/editor.md#双-bot-保存与重开)实测：修改 Alice 的提示词，将 `main.infer` 中调用模型的优先级从 `0` 改为 `5`。两项改动重开可见，预览与落盘相同，Bob 的 15 个文件逐字节不变。重名拒绝、草稿取消与放弃、资源解绑预览与撤销、磁盘冲突保留编辑、返回列表后迟到响应隔离均通过。
- 在与 uv 缓存同盘的独立临时目录设置 `TEMP`、`TMP`，`pnpm exec uv run --locked aurora check` 墙钟 11.56 秒，`pnpm exec uv run --locked aurora check --full` 墙钟 58.65 秒，均通过（完整检查 Python 1245 项、Vitest 134 项、原生终端 6 项）。系统临时目录下完整检查也通过，墙钟 61.15–65.51 秒，超过 60 秒预算。
