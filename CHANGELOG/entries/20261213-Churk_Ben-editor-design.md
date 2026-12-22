# 明确 Aurora Editor 的产品边界与首期验收

- 日期：2026-12-13
- 贡献者：Churk_Ben
- 关联 PR：[#116](https://github.com/AuroraBot-Dev/AuroraBot/pull/116)

## 行为变化

- [Editor 设计提案](../../docs/architecture/editor.md)以主动节律的资源绑定、推理调用顺序和共享状态为例，说明独立工作区的只读浏览任务，区分静态计划、宿主连接和执行证据。[项目文档索引](../../docs/INDEX.md)新增提案入口。

## 兼容性与迁移

- 仅更新文档。未新增应用、依赖或服务，公共 ID、装配、用户配置和快照均无需迁移。

## 验证

- 执行提案中的四条 `uv run --locked aurora` 查询，解析 `plugin list`、`plugin show aurora_bot.cadence` 和两份预设的 `assembly plan` JSON。当前环境查到 29 个插件，正式预设 18 个实例，基础预设 10 个。核对节律资源、推理优先级、共享地址和工具集合待展开状态，均与示例一致。
- CLI 提示 `org.aurora.cli:configs/default` 登记接收方缺席（`unconnected`），四份 JSON 均可读取。未启动 Bot，界面验收留待实现。
- 用 PowerShell `Test-Path` 核对变更文档中的仓库相对链接，运行 `git diff --cached --check`，均通过。
