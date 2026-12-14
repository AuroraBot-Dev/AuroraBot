# 新增 AuroraBot 项目首页

- 日期：2026-12-14
- 贡献者：Aurore
- 关联 PR：[#115](https://github.com/AuroraBot-Dev/AuroraBot/pull/115)

## 行为变化

- 在 `apps/landing` 提供中文响应式首页；参考 [pre-next 旧版首页](https://github.com/AuroraBot-Dev/AuroraBot/tree/70397ce679d6301138f5c9fe55c6bbb540f45509/apps/landing) 和 [Kami](https://github.com/tw93/Kami) 的落地页设计，沿用纸色、衬线标题、墨蓝和事件轨迹。
- 新增项目入口、首次初始化命令和使用文档链接；运行轨迹明确标记为示意，页面不会运行命令或调用模型。

## 兼容性与迁移

- 不新增依赖，不改配置格式、运行接口或发布流程。静态构建支持放在站点子路径下。

## 验证

- `pnpm --filter @aurorabot/landing build` 通过；静态资源使用相对路径。
- 页面 HTML、CSS 和脚本通过 Prettier、Stylelint、ESLint 与 Oxlint 的定向检查。
- 使用 Chromium 在 320、375、480、768、880、881、1280、1440 像素宽度验证静态子路径加载、无横向溢出、键盘跳转、快速开始锚点和命令复制。
