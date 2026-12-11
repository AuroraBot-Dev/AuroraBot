# 调整开发分支入口与历史变更档案

- 日期：2026-12-11
- 贡献者：Churk_Ben
- 关联 PR：无；本轮沿用维护者要求，仅在本地操作。

## 行为变化

- 日常开发从 nightly 切出分支，验证后合并回 nightly，按 nightly、dev、main 逐级集成。AGENTS、三种语言贡献指南与开发流程同步约定，发布准备分支从 main 切出。
- 历史变更档案迁入 `CHANGELOG/legacy/CHANGELOG.md`，保留正文与章节锚点，更新文档引用并重定位档案内的相对链接。
- CI 检查覆盖 nightly、dev、main 和 release 分支；文档站对这些目标分支的相关 PR 执行构建，部署仍仅从 main 进行。
- 新架构继续采用 0.x，处于 pre-stable 阶段；下一版准备目标暂定 v0.8.0，发布准备分支从 main 切出。创建分支不等于修改包版本、打标签或完成发布验收。

## 兼容性与迁移

- 不修改运行代码、包版本、依赖约束、公共 ID、配置或快照；Release 工作流仍要求标签提交属于 main，独立包版本策略尚未实施。
- 外部链接需改用历史档案的新路径，原章节锚点保持可用；保留同名 nightly 历史标签，分支操作使用完整引用。

## 验证

- 20 份 Markdown 的 252 处本地链接与锚点通过；逐项比较迁移前后的正文、标题及相对链接解析目标，确认历史内容和引用语义保留。
- `actionlint 1.7.12` 校验两份修改的工作流通过（本机无 ShellCheck，本次未改 shell 步骤）；`pnpm exec prettier --check .github/workflows/ci.yml .github/workflows/docs.yml` 与 `git diff --check` 通过。
- 仅修改文档、分支触发范围，不新增测试、不运行无关业务回归，不触发云端 CI 或发布。
