# 明确 Bot 的个体身份和独立空间

- 日期：2026-12-22
- 贡献者：Churk_Ben
- 关联 PR：[#116](https://github.com/AuroraBot-Dev/AuroraBot/pull/116)

## 行为变化

- 新增 [Bot 个体与独立空间](../../docs/architecture/bot.md)，明确 Bot、内部 Agent 和宿主的职责，记录按名称创建个体目录的目标、世界与行为的逻辑隔离要求，以及 Editor 和 Panel 的分工。
- 说明个体身份与执行身份的关系、Bot 生命周期、内部 Agent 协作与跨 Bot 交互的区别，列出[建议开发阶段](../../docs/architecture/bot.md#开发路线)及 Editor 的入口规划。
- 补充同一预设创建两个 Bot、观察同一事件、同名 Agent 访问私有记忆、独立启停和单独恢复备份的验收场景。

## 兼容性与迁移

仅更新设计文档。当前默认数据根目录仍为 `data/`，未创建或迁移任何 Bot 目录。公共 ID、装配、快照和数据库格式均不变。

## 验证

- 核对正式启动入口、预设初始化和框架目录分配实现，确认文档区分现状与设计目标。
- 对本次修改的 Markdown 文件运行 `pnpm exec prettier --check` 和 `git diff --cached --check`，均通过。另用脚本核对相对链接与标题锚点，均可定位。纯文档变更未运行应用测试。
