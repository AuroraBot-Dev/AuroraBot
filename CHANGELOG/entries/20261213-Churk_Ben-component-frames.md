# 迁移内置组件到调用帧，用串行组件组织完整预设启动

- 日期：2026-12-13
- 贡献者：Churk_Ben
- 关联 PR：[#116](https://github.com/AuroraBot-Dev/AuroraBot/pull/116)

## 行为变化

- [执行插槽](../../docs/architecture/execution.md)支持对已选择的连接发起子调用。内置控制组件、ReAct 及默认阶段、模型、工具执行器、产品工具、记忆和 MCP 工具通过函数插头执行。工具调用传入完整的 `call` 并返回 JSON 值，跨阶段、流式和恢复所需的状态继续使用绑定地址。
- `bootstrap()` 登记临时调用空间，直接创建的 Context 和宿主均可使用。定义、实例、运行和执行身份共同定位一次调用。调用帧和在途控制状态不写入持久快照，旧快照中的临时控制进度不再恢复。
- [宿主生命周期](../../docs/architecture/assembly.md)可连接普通回调和执行插头。完整预设的 start 由 startup 串行调用 runtime、records、cadence 和 sources，共用入口超时。其余四个阶段保留逐实例接线。全部清理完成后再拆线，避免清理子调用丢失。

## 兼容性与迁移

- 同步升级相关包。既有直接生命周期接线仍可使用。公共 ID 保留，不自动改写用户装配或快照。内置组件的程序化激活改用 `await component.plug(request)` 或直接调用实例导出的插头。
- 按[工具集合迁移说明](../../docs/reference/assembly-file.md#工具集合)删除集合的 `options.location_field`、`states.input` 和 `states.output`，手动装配的记忆工具也删除输入输出绑定。执行器仍保留批次绑定。工具工厂移除 `input_state` 和 `output_state`，返回函数插头。

## 验证

- 扩展现有文件装配契约用例，验证清理阶段经 Serial 调用已遍历实例时，资源确实关闭且调用父子身份对应。并发控制用例验证在途状态可观察且不会落盘。
- `pnpm exec uv run --locked aurora check` 用时 11.7 秒，`pnpm exec uv run --locked aurora check --full` 用时 56.2 秒。Python 1225 项、Vitest 134 项、原生终端 6 项通过。CLI 仍提示 `org.aurora.cli:configs/default` 登记接收方缺席。
- `uv run --locked aurora-meta generate --check` 分别检查 `packages/aurora_tools` 和 `packages/aurora_memory` 通过。`uv build tooling/aurora_meta_build --wheel --out-dir build/meta` 和 `uv build --all-packages --wheel --find-links build/meta --out-dir build/wheels` 通过。干净环境仅装 core 和 control，执行文档示例返回 5。另一环境可独立导入 agent，无需 bot、CLI、API 和供应商 SDK。
