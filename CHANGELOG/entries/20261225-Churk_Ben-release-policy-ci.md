# 按改动范围运行 CI，并用 CLI 统一发布校验

- 日期：2026-12-25
- 贡献者：Churk_Ben
- 关联 PR：[发布规则与 CI #134](https://github.com/AuroraBot-Dev/AuroraBot/pull/134)、[一次性同步 #135](https://github.com/AuroraBot-Dev/AuroraBot/pull/135)

## 行为变化

- 日常贡献合入 nightly，nightly → dev 承接预发布与稳定候选；预发布从 dev 打标签并手动发布，稳定就绪后 dev → main，再从 main 打稳定标签并发布。
- 不创建专门发布分支或要求版本 PR，不在发版后跨分支回传版本号。日常可按需 bump，不要求不同分支版本一致。
- 发布准入集中于 Release validate 的标签、历史归属、全部 Python 工作区基础版本及完整摘要检查；固定同一 SHA 完成全套验证，正文使用完整说明。
- `aurora ci classify` 按 Git 差异区分说明、Python、前端和全量；`aurora ci docs` 核对文档格式及本地链接。Docs 保留站点构建；`aurora check --full --scope python|frontend` 分别执行对应检查，混合、共享配置、不确定范围、手动运行及 Release 全量检查。`donk verify` 用于本地和发布调用。
- `aurora release validate` 读取标签提交生成完整正文；`aurora release preflight` 只读复核远端标签和已有 Release。工作流负责调用命令、传递产物和创建 GitHub Release。用法见[开发与发布流程](../../docs/development/workflow.md#ci-与发布)。

## 兼容性与迁移

- 新增 `org.aurora.cli:commands/ci/classify`、`ci/docs`、`release/validate`、`release/preflight` 四个项目命令，不需要启动 Bot。原有 `check` 不指定范围时行为不变，无需迁移用户配置和快照。

## 验证

- 核对 GitHub ruleset 与传统分支保护，`main` 和 `dev` 均无必需状态检查。保留原有 Python 作业名，未修改仓库保护设置。
- 在仅安装 `aurora-cli` 及其依赖的独立环境中，`release validate` 复核 `v0.9.0-alpha.1`，解析出 `f8866779` 和预发布标记，正文与线上发布说明逐字一致；`release preflight` 只读调用 GitHub API，按预期拒绝已有 Release。未重复发布。
- `aurora ci classify --event push --base f8866779 --head f9693400` 将回填记录判为 `docs`，`aurora ci docs` 核对本次 8 份说明通过。actionlint v1.7.12 检查三份工作流通过（未启用 ShellCheck），`aurora-meta generate --check`、`aurora donk verify` 和 `git diff --check` 通过。
- 临时 Git 仓库回归覆盖 PR 与 push 差异、改名、缺失基线、说明链接、标签归属、包版本和固定快照正文；模拟 GitHub API 验证附注标签、标签变动及已有草稿。检查规划回归验证两个范围保留各自任务以及前端所需的跨端回归。
- `pnpm exec uv run --locked aurora check --full --scope frontend` 通过（148 项 Vitest、6 项原生终端、7 项跨端回归），`--scope python` 通过（1299 项 pytest）。
- Windows、Python 3.12、已安装依赖，临时目录与 uv 缓存同盘。`uv run --locked aurora check` 墙钟 12.31 秒，`uv run --locked aurora check --full` 59.93 秒，均通过（1299 项 pytest、39 条警告，148 项 Vitest、6 项原生终端）。
- [规则 PR 的 CI](https://github.com/AuroraBot-Dev/AuroraBot/actions/runs/51778779728) 和[同步 PR 的 CI](https://github.com/AuroraBot-Dev/AuroraBot/actions/runs/51779246219) 均选择全量，两版 Python、前端、wheel 构建和独立安装通过。一次性集成提交 `edd0dc01` 的双亲为 `2a2936a3` 与 `f435d492`，文件树与后者一致。
- [手动 CI](https://github.com/AuroraBot-Dev/AuroraBot/actions/runs/51779298487) 在 `f435d492` 上执行全量检查通过。[仅修改变更记录的提交](https://github.com/AuroraBot-Dev/AuroraBot/actions/runs/51779756979) 仅执行分类和说明检查，用时 9 秒，未运行 Python 矩阵、前端测试或构建 wheel。
