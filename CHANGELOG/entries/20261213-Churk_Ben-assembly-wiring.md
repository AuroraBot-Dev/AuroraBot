# 收敛 Bot 产品预设和装配接线

- 日期：2026-12-13
- 贡献者：Churk_Ben
- 关联 PR：待创建

## 行为变化

- Bot 发行包只提供 default 和 simple。default 保留正式启动的 MCP、世界来源、主动调度和 API，脚本启用的 aurora_control 也由文件显式列出。simple 提供基础对话和空工具集合。
- 初始化直接复制装配原文，按文件中列出的插件补缺失模板。已有装配不同时保留原选择，输出差异并生成独立候选。集成夹具继续验证记忆、压缩、决策和资源收尾。

## 兼容性与迁移

- 原 bot 对应 default，原 default 对应 simple。使用 `python -m aurora_bot.preset DATA --preset default` 或 `--preset simple`，移除原 mcp_preset 模块及 --world、--api 选项。MCP 安装选项不再附带 tomli-w。
- 已落盘的版本 2 装配仍可使用，公共 ID、快照和配置地址不变。原有自定义组合继续使用自己的完整文件。直接引用发行目录中旧文件的脚本需调整路径，新增组合在独立数据目录验证。

## 验证

- `uv run --locked pytest packages/aurora_bot/tests/unit/test_preset.py tests/e2e/test_product_presets.py tests/e2e/test_mcp_tools_bridge.py tests/e2e/test_mcp_product.py tests/e2e/test_mcp_shared.py tests/e2e/test_bot_entry.py tests/e2e/test_cli_inspection.py -q -x --tb=short` 通过 32 项。复用已有测试验证发行清单、原文复制及独立启用 MCP，未新增用例。
