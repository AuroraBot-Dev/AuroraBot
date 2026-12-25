# 固定共享夹具子进程的仓库工作目录

- 日期：2026-12-25
- 贡献者：Churk_Ben
- 来源：[PR #129](https://github.com/AuroraBot-Dev/AuroraBot/pull/129) 回顾
- 关联 PR：[#130](https://github.com/AuroraBot-Dev/AuroraBot/pull/130)

## 行为变化

- 为 e2e 中通过 runpy 加载 runtime_apps、MCP/world 共享夹具及默认装配测试模块的 11 处子进程启动调用显式设置仓库根 cwd，避免从仓库外运行 pytest 时 `tests.fixtures` 导入受父进程目录影响。
- 保留包隔离断言、离线模型及现有启动器行为；不修改夹具或其 sys.path。不依赖仓库包导入的 tools/memory 独立夹具，以及进程内 runpy 调用保持不变。

## 兼容性与迁移

- 仅调整测试子进程的工作目录；数据目录仍由测试显式指定。公共 ID、插件、配置、快照和分发均无变化，无需迁移。

## 验证

- 在仓库外的临时目录执行以下命令（`$repo` 为仓库绝对路径），17 项通过（pytest 报告 25.42 秒）；全部使用工作区现有依赖，未调用真实模型：

```powershell
& "$repo\.venv\Scripts\python.exe" -m pytest `
  "$repo\tests\e2e\test_control_flow_example.py" `
  "$repo\tests\e2e\test_react_defaults_example.py" `
  "$repo\tests\e2e\test_live_workshop.py" `
  "$repo\tests\e2e\test_package_boundaries.py" `
  "$repo\tests\e2e\test_default_assembly.py::test_bot_cli_sigint_returns_130_after_stream_cleanup" `
  "$repo\tests\e2e\test_mcp_lifecycle.py::test_mcp_roundtrip_without_execution_world_or_product_packages" `
  "$repo\tests\e2e\test_mcp_tools_bridge.py" `
  "$repo\tests\e2e\test_mcp_world_bridge.py" `
  "$repo\tests\e2e\test_world_persistence.py::test_world_runs_and_restores_without_execution_or_host_packages" -q
```

- 上述九个文件的 Ruff、Pyright 和 `git diff --check` 通过。
