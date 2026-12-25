# 区分预发布与稳定发布通道

- 日期：2026-12-25
- 贡献者：Churk_Ben
- 关联 PR：[发布准备 #132](https://github.com/AuroraBot-Dev/AuroraBot/pull/132)

## 行为变化

- Release 保持手动：alpha/beta/rc 仅允许从 dev 运行，稳定版仅允许从 main 运行；标签格式、触发时分支快照归属及标签提交上的根项目和全部 uv workspace 成员基础版本不符时失败。
- 固定标签 commit SHA 复用 CI 与 wheel；发布前重新核对远端确切标签，拒绝覆盖已有 Release（含草稿），不创建或移动标签，不上传 PyPI。Release 内使用 Node24 兼容的 checkout、上传及下载 action。
- Release 正文来自同一 SHA 的版本摘要全文，仅去掉独立 `**待发布**` 行，将行内相对链接固定到该 SHA；拒绝缺失、空白和仍有待补内容的说明，不执行正文内容。
- 发布准备按预发布 dev / 稳定版 main 分流，发布说明格式同步写入开发文档。

## 兼容性与迁移

- 使用新版工作流时，先将预发布准备合回 dev，再为 dev 历史中的提交打标签并手动发布。稳定版仍走 main。各分支运行自身版本的工作流，main 在集成新版前仍使用旧规则。
- 版本摘要须位于标签提交的 `CHANGELOG/releases/<完整标签>.md`，引用文档使用约定的行内链接。已有标签与 Release 保持原样；公共 ID、配置及用户快照不变。
- 远端核对与创建并非原子操作，需要维护者保护标签并避免并行改写或创建 Release。

## 验证

- `pnpm exec prettier --check .github/workflows/release.yml docs/development/workflow.md CHANGELOG/INDEX.md AGENTS.md CHANGELOG/entries/20261225-Churk_Ben-release-channels.md`：通过；`git diff --check`：通过。
- 使用 actionlint v1.7.12 检查 `.github/workflows/release.yml` 通过，未启用 ShellCheck。
- 在隔离临时 Git 仓库执行工作流内 Python，30 个场景通过：稳定版与三种预发布、错分支 / 错引用 / 错格式 / 缺失标签、分支历史及触发快照、根项目 / 构建工具 / 模式成员版本、缺失 / 空 / 待补说明、全文保留、链接与锚点转换、代码不执行及成员 exclude。
- 使用 Git Bash、jq 与模拟 gh 执行发布 shell，11 个场景通过：轻量 / 附注 / 嵌套附注标签、稳定版标记、标签移动 / 删除 / 仅同名分支、已有 Release / 第二页草稿、列表失败及空正文；拒绝场景均未调用创建。
