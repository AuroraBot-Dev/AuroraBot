# 新增 AuroraBot 项目首页

- 日期：2026-12-14
- 贡献者：Aurore
- 关联 PR：[#115](https://github.com/AuroraBot-Dev/AuroraBot/pull/115)

## 行为变化

- 在 `apps/landing` 提供中文响应式首页；参考 [pre-next 旧版首页](https://github.com/AuroraBot-Dev/AuroraBot/tree/70397ce679d6301138f5c9fe55c6bbb540f45509/apps/landing) 和 [Kami](https://github.com/tw93/Kami) 的落地页设计，沿用纸色、衬线标题、墨蓝和事件轨迹。
- 对照 [MiaoYan](https://miaoyan.app/) 和 [Mole](https://mole.fit/) 的产品页层级：首屏用大字标和一句话说明定位，下方通过一次计划唤醒示意运行轨迹。页面不会运行命令或调用模型。
- 主操作和复制操作使用与 Panel 同版的 KunUI Button；关闭 JavaScript 后仍可导航、阅读和手动复制初始化命令。

## 兼容性与迁移

- 首页复用工作区 catalog 中的 Vue、KunUI、Tailwind 与 Vite 版本。KunUI npm 包标注 AGPL-3.0-only；本次不部署，不修改仓库许可证、运行接口或发布流程。静态构建支持站点子路径。

## 验证

- `pnpm --filter @aurorabot/landing build` 通过；静态资源使用相对路径。
- 页面 HTML、CSS 和脚本通过 Prettier、Stylelint、ESLint 与 Oxlint 的定向检查。
- 使用 Chromium 在 320、375、480、768、880、881、1280、1440 像素宽度验证静态子路径加载、无横向溢出、键盘跳转、快速开始锚点和命令复制；另验证关闭 JavaScript 时内容与导航可用。
