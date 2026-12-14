# 新增 AuroraBot 项目首页

- 日期：2026-12-14
- 贡献者：Aurore
- 关联 PR：[#115](https://github.com/AuroraBot-Dev/AuroraBot/pull/115)

## 行为变化

- 在 `apps/landing` 提供中文响应式首页，介绍自托管、模型和 MCP 工具选项，以及 TUI 和 Web Panel。
- 新增项目入口、首次初始化命令和使用文档链接；终端对话明确标记为示意，页面不会运行命令或调用模型。

## 兼容性与迁移

- 不新增依赖，不改配置格式、运行接口或发布流程。静态构建支持放在站点子路径下。

## 验证

- `pnpm --filter @aurorabot/landing build` 通过；静态资源使用相对路径。
- 页面 HTML、CSS 和脚本通过 Prettier、Stylelint、ESLint 与 Oxlint 的定向检查。
- 使用 Chromium 在 320、390、768、1440 像素宽度验证静态子路径加载、无横向溢出、键盘跳转、快速开始锚点和命令复制。
