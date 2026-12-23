# 统一内建组件对实例级配置的读取

- 日期：2026-12-13
- 贡献者：Churk_Ben
- 关联 PR：[#116](https://github.com/AuroraBot-Dev/AuroraBot/pull/116)

## 行为变化

- `InstanceStateBinding.get(ctx)` 和 `address()` 可直接读取、定位固定地址。Agent、工具、Bot、记忆与模型的配置消费者使用绑定对象读取数据，各自原有的配置、准备或按需读取时机保持不变。
- ReAct、模型调用与工具执行器在构造时接收可选的 `configuration` 绑定。工作笔记和运行结束请求也直接读取实例状态。

## 兼容性与迁移

- 实例绑定仍接受执行请求。按运行隔离的 `StateBinding` 仍需传入请求。内建预设无需迁移，自定义装配若曾给固定配置角色指定 `scope = "run"`，应改为 `"instance"`。程序化调用方应传入支持固定地址读取的绑定。
- 未变更公共 ID、配置文件、执行端口、配置状态的持久性或业务快照。

## 验证

- `uv run --locked pytest packages/aurora_control/tests packages/aurora_agent/tests packages/aurora_tools/tests packages/aurora_bot/tests tests/e2e/test_default_assembly.py tests/e2e/test_react_file_assembly.py tests/e2e/test_host_configuration.py tests/e2e/test_memory_plugin.py tests/contract/test_memory_model_identity.py -q` 通过 317 项。
- 使用 `uv run --locked python -` 核对具名配置在不同运行中地址一致，运行级状态按真实 run_id 隔离。对照 29 个插件的登记及 default、simple、full 夹具和 onboarding 共 69 个实例的端口与资源导出摘要，结果一致。
- `uv run --locked aurora check` 通过，耗时 10.26 秒。`uv run --locked aurora check --full` 通过，耗时 53.50 秒，包含 1222 项 Python、134 项 Vitest 和 6 项原生终端测试。
