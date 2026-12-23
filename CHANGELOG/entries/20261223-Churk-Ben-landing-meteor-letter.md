# 为 AuroraBot 添加《流星来信》落地页

- 日期：2026-12-23
- 贡献者：Churk-Ben
- 关联 PR：[#117](https://github.com/AuroraBot-Dev/AuroraBot/pull/117)

## 行为变化

- 访客可用中文、日文或英文阅读四幕故事，展开各幕的能力说明，翻看明信片、选择回信、切换 Aurore 的六种表情和下载设定集。回信只在当前页面展示。
- 独立天空层随滚动渐变，首屏提供视差和只看风景模式。页面遵循减少动态效果偏好，背景音乐由访客手动开启。导航和结尾可直接打开项目文档。
- 标题、台词和主要按钮使用本地字体「黑糖话梅」。首屏保留一个故事入口。
- 尾屏占满视口，结束语在导航栏与页脚之间居中。页脚右侧的三个图标分别用于阅读文档、返回顶部和查看本站信息。源码、项目仓库、贡献指引、许可和音乐出处收录在信息弹窗中。
- 读者可以翻开手账、查看海边天气、拍下抢镜的小焰和流星，或在第四幕播放十一秒的海风留言。播放期间背景音乐音量降低，离开该幕后留言暂停。

## 兼容性与迁移

- `@aurorabot/landing` 使用工作区已有的 Vue、KunUI、Lucide 和 Vite 版本。构建产物位于 `apps/landing/dist`，支持静态子路径。第三方许可和录音来源收录在 `public/licenses.txt`。
- 不改变运行时、配置、公共 ID 或部署流程。无需迁移数据。

## 验证

- `pnpm install --frozen-lockfile` 和 `pnpm --filter @aurorabot/landing build` 通过。
- `apps/landing` 的 Prettier、ESLint、Oxlint、Stylelint 检查及 `artbook.py` 的 Ruff 检查通过。执行 `python artbook.py` 重建四页 PDF，提取文字与提交版本一致。
- `pnpm check` 通过。使用 Chromium 从 `/landing/` 加载构建产物，在桌面和手机尺寸视口下验证三种语言、完整和减少动效模式、四幕互动、背景音乐与留言切换、翻面回信、表情画廊及页尾链接。未在手机真机上测试。
- 核对字体子集覆盖三语文案，设定集脚本读取的台词与故事摘录和现有 PDF 一致。
