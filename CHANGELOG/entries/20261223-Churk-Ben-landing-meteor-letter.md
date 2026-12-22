# 为 AuroraBot 添加《流星来信》落地页

- 日期：2026-12-23
- 贡献者：Churk-Ben
- 关联 PR：[#117](https://github.com/AuroraBot-Dev/AuroraBot/pull/117)

## 行为变化

- 访客可用中文、日文或英文阅读四幕故事，展开各幕的能力说明，翻看明信片、选择回信、切换 Aurore 的六种表情和下载设定集。回信只在当前页面展示。
- 独立天空层随滚动渐变，首屏提供视差和只看风景模式。页面遵循减少动态效果偏好，背景音乐由访客手动开启。启动操作统一链接项目文档。

## 兼容性与迁移

- `@aurorabot/landing` 使用工作区已有的 Vue、KunUI、Lucide 和 Vite 版本。构建产物位于 `apps/landing/dist`，支持静态子路径。第三方许可和录音来源收录在 `public/licenses.txt`。
- 不改变运行时、配置、公共 ID 或部署流程。无需迁移数据。

## 验证

- `pnpm install --frozen-lockfile` 和 `pnpm --filter @aurorabot/landing build` 通过。
- `apps/landing` 的 Prettier、ESLint、Oxlint、Stylelint 检查及 `artbook.py` 的 Ruff 检查通过。执行 `python artbook.py` 重建四页 PDF，提取文字与提交版本一致。
- 桌面 Chromium 在 `/landing/` 下验证了首屏、背景音乐播放与暂停、章节切换、夜间星轨和表情台词。未实测移动端，未运行全仓完整检查。
