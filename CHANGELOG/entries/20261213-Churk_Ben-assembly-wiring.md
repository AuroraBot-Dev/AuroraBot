# 收敛 Bot 产品预设和装配接线

- 日期：2026-12-13
- 贡献者：Churk_Ben
- 关联 PR：[#116](https://github.com/AuroraBot-Dev/AuroraBot/pull/116)

## 行为变化

- Bot 发行包只提供 default 和 simple。default 保留正式启动的 MCP、世界来源、主动调度和 API，脚本启用的 aurora_control 也由文件显式列出。simple 提供基础对话和空工具集合。
- 版本 2 装配用点号键与行内表并列实例的状态及资源，连接从槽读到插头，保留公共 ID 和优先级。
- 两份预设和 onboarding 各用 7 个具名状态地址表达 16 处绑定。宿主在 `AssemblyPlan.parse` 展开 `state_addresses`，查询和执行仍使用完整地址。
- 初始化直接复制装配原文，按文件中列出的插件补缺失模板。按展开后的计划比较，装配不同时保留原选择，输出差异并生成独立候选。集成夹具继续验证记忆、压缩、决策和资源收尾。

## 兼容性与迁移

- 原 bot 对应 default，原 default 对应 simple。使用 `python -m aurora_bot.preset DATA --preset default` 或 `--preset simple`，移除原 mcp_preset 模块及 --world、--api 选项。MCP 安装选项不再附带 tomli-w。
- 使用具名地址前需同步更新宿主，旧版解析器不识别新字段。已落盘的内联版本 2 装配仍可使用，公共 ID、快照和配置地址不变。原有自定义组合继续使用自己的完整文件。直接引用发行目录中旧文件的脚本需调整路径，新增组合在独立数据目录验证。

## 验证

- `uv run --locked pytest packages/aurora_bot/tests/unit/test_preset.py tests/e2e/test_product_presets.py tests/e2e/test_mcp_tools_bridge.py tests/e2e/test_mcp_product.py tests/e2e/test_mcp_shared.py tests/e2e/test_bot_entry.py tests/e2e/test_cli_inspection.py -q -x --tb=short` 通过 32 项。复用已有测试验证发行清单、原文复制及独立启用 MCP，未新增用例。
- `uv run --locked pytest tests/e2e/test_default_assembly.py tests/e2e/test_input_budget_integration.py -q -x --tb=short` 通过 60 项。共享夹具按需创建空资源表。临时目录依次初始化 simple、default、simple，返回码 0、2、0，原选择和文件内容保持不变。
- `uv run --locked pytest tests/contract/test_plugin_metadata.py tests/e2e/test_product_presets.py tests/e2e/test_cli_inspection.py tests/e2e/test_onboarding.py tests/e2e/test_mcp_tools_bridge.py tests/e2e/test_default_assembly.py -q -x --tb=short` 通过 60 项。沿用控制组合契约用例，验证具名绑定在多个组件间展开一致且实际运行保留实例与执行作用域。预设初始化单测另通过 4 项。
- 对照 `b730fc8e` 验证三份装配展开前后计划等价。在临时目录以两份旧内联预设初始化，均保留原文件且未生成候选，修改模型 profile 后返回 2 并另存候选。
- `uv run --locked aurora-meta generate --check` 通过。用 `AssemblyPlan.parse` 对照原启动组合和基础对话，插件、实例顺序、状态、资源、依赖及连接一致。
- `uv run --locked aurora check` 通过，墙钟 8.39 秒。完整命令 `uv run --locked aurora check --full` 通过，墙钟 44.83 秒，Python 1221 项、前端 134 项。仅使用模拟模型及本机服务。
- `uv build tooling/aurora_meta_build --wheel --out-dir build/meta`、`uv build --all-packages --wheel --find-links build/meta --out-dir build/wheels` 与 `uv run --locked python scripts/verify_wheels.py --wheels build/wheels --python 3.12` 通过。Bot wheel 仅含两份产品预设，内容与源码一致。
- `pnpm --filter @aurorabot/docsite build` 通过，核对修改文档中的相对链接与装配示例。
