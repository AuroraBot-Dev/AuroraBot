# 显式编排五个生命周期阶段并保留收尾进度

- 日期：2026-12-13
- 贡献者：Churk_Ben
- 关联 PR：[#116](https://github.com/AuroraBot-Dev/AuroraBot/pull/116)

## 行为变化

- [两份发行预设和安装助手](../../docs/architecture/assembly.md#生命周期)的五个阶段各接一个 Serial，子插头按优先级执行。移除这三份装配中用于排序的 `depends_on`，保留资源引用和原有执行顺序。
- 宿主按槽归属配对 config 与 clean、prepare 与 stop。唯一串行入口中途失败或取消，配对收尾只执行已进入的直接子实例。停止和清理重试会跳过已成功的直接子调用，普通串行调用不共享进度。
- [Editor](../../docs/architecture/editor.md#从生命周期追到插头) 的生命周期视图在唯一串行入口旁显示子调用数，点击步数可展开调用顺序，再通过工具栏返回五个阶段。

## 兼容性与迁移

- 沿用版本 2、现有公共 ID 及快照。已复制的装配不会自动改写，逐实例入口仍可使用。迁移时启用 `aurora_control`，同步替换阶段接线并检查子调用顺序。每个入口共用一次超时，默认为 10 秒。嵌套组件自行处理内部部分失败，多入口装配保留逐入口收尾。
- 根据基础预设添加 MCP 工具时，按[装配参考](../../docs/reference/assembly-file.md#只接入-mcp-工具)将五条子连接接入对应序列。

## 验证

- `pnpm --filter @aurorabot/editor build` 通过。用 Playwright 检查三份装配的入口步数，逐一展开完整预设的五个序列并检查顺序、实例定位和返回操作，同时复查 ReAct 的 infer 插槽。Editor 集成后再次运行完整检查，用时 57.5 秒，全部通过。
- 用独立临时宿主在三个配置子调用中的第二项等待时取消启动。实际顺序为加载 A、加载 B、清理 B、清理 A，宿主进入 stopped。
- 扩展现有失败用例，通过调用帧确认工具创建失败时未停止尚未准备的运行所有者，模型关闭失败时重试不会重复调用已清理的插头。MCP 集成用例验证已准备的共享客户端先停止再关闭，并按新接线独立停止世界来源。
- `pnpm exec uv run --locked aurora check` 用时 11.5 秒，`pnpm exec uv run --locked aurora check --full` 用时 56.6 秒。Python 1225 项、Vitest 134 项、原生终端 6 项通过。CLI 仍提示 `org.aurora.cli:configs/default` 登记接收方缺席。
- `uv build tooling/aurora_meta_build --wheel --out-dir build/meta` 和 `uv build --all-packages --wheel --find-links build/meta --out-dir build/wheels` 通过。核对 Bot wheel 内的两份预设与源码一致。独立安装 core、control 后运行调用示例返回 5，另一个环境可导入 agent，无需 Bot、CLI、API 或供应商 SDK。
