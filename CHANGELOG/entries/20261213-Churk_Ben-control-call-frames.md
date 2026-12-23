# 支持执行插槽通过独立调用帧传参和返回结果

- 日期：2026-12-13
- 贡献者：Churk_Ben
- 关联 PR：[#116](https://github.com/AuroraBot-Dev/AuroraBot/pull/116)

## 行为变化

- [匿名调用](../../docs/architecture/execution.md#通过插槽传参和取回结果)通过 `ExecutionSlot.call` 调用唯一连接的函数插头。调用者传具名参数，插头用 Python 函数签名返回值，或用 `CallFrame` 读写本次输入和输出。支持同步函数、异步函数与绑定方法。
- 每次调用创建子执行。ctx 按运行和执行身份隔离输入、输出及状态，终态通知后删除临时记录。写入输出后仍要等待插头结束，失败和取消传递给调用者。

## 兼容性与迁移

- core 宿主清单新增非持久状态 `org.aurora.core:state/ctx/call`。使用本功能时同步更新 core 与 control。独立程序用 `install_context` 安装，不依赖控制组件插件。现有装配、公共 ID、快照与运行级状态绑定无需迁移。
- 原有 `invoke` 调用函数插头时传空参数并丢弃返回值。多个目标仍由控制组件编排。输入输出对 ctx 订阅者可见，不传凭证或不可复制的资源对象。

## 验证

- `uv run --locked pytest packages/aurora_control/tests/unit packages/aurora_core/tests/unit/test_ctx.py tests/contract/test_plugin_metadata.py -q` 通过 49 项。新增两个用例验证同一运行内嵌套调用的并发隔离、取消清理、持久快照排除，以及写入结果后失败时的传播。两个用例单独运行共 0.04 秒。
- `uv run --locked aurora-meta generate --check packages/aurora_core`、`uv build tooling/aurora_meta_build --wheel --out-dir build/meta` 和 `uv build --all-packages --wheel --find-links build/meta --out-dir build/wheels` 通过。干净环境仅安装 core 与 control，文档示例返回 5，验证零连接、多连接、输入副本和缺失输出。另一个环境可导入 agent，无需 bot、CLI、API 或模型供应商 SDK。
- `pnpm exec uv run --locked aurora check` 最终通过，用时 11.3 秒。`pnpm exec uv run --locked aurora check --full` 首次通过耗时 65.4 秒，最终通过耗时 52.9 秒，Python 1225 项、Vitest 134 项和原生终端 6 项通过。CLI 仍提示 `org.aurora.cli:configs/default` 登记接收方缺席。
