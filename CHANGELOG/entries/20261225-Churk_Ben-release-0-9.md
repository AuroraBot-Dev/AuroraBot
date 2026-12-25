# 同步 0.9.0 工作区版本并整理首个预发布版

- 日期：2026-12-25
- 贡献者：Churk_Ben
- 关联 PR：[集成 #131](https://github.com/AuroraBot-Dev/AuroraBot/pull/131)、[发布准备 #132](https://github.com/AuroraBot-Dev/AuroraBot/pull/132)、[发布验收 #133](https://github.com/AuroraBot-Dev/AuroraBot/pull/133)

## 行为变化

使用 `uv run --locked aurora donk bump 0.9.0` 同步 16 个 Python 项目、7 个前端项目、12 份插件目录与 `uv.lock`。从 `v0.8.0-alpha.1` 起核对实际纳入的变更，整理 [v0.9.0-alpha.1 发布说明](../releases/v0.9.0-alpha.1.md)。上版发布记录的回填不重复计入本版功能。

## 兼容性与迁移

内部 Python 运行依赖范围为 `>=0.9.0,<0.10.0`，构建工具精确匹配 `0.9.0`。预发布后缀只用于 Git 标签和 GitHub Release，wheel、包元数据与 CLI 使用基础版本；同一基础版本的不同批次请分目录保存并整套安装。升级和回退前请核对发布说明中的数据备份与状态兼容要求。

## 验证

- `uv sync --locked --all-packages`、`pnpm install --frozen-lockfile`、`uv run --locked aurora donk verify` 通过；`uv run --locked aurora --version` 显示 `0.9.0`。`uv.lock` 仅变更 16 个工作区项目的版本。CLI 仍提示 `org.aurora.cli:configs/default` 登记接收方缺席。
- `uv build --package aurora-meta-build --wheel --out-dir build/release-090a1/meta` 和 `uv build --all-packages --wheel --find-links build/release-090a1/meta --out-dir build/release-090a1/wheels` 构建成功；全部 16 个 wheel 的包名与版本匹配。`uv run --locked python scripts/verify_wheels.py --wheels build/release-090a1/wheels --python 3.12` 通过 12 组隔离安装、代表运行和恢复验收。
- 以版本分支提交在临时仓库验证实际说明，移除待发布状态并转换 14 个链接后逐字比对通过。源码检查与运行环境见[改名修复验收](20261225-Churk_Ben-bot-rename-lock.md#验证)。
- 2026-12-25，[dev CI](https://github.com/AuroraBot-Dev/AuroraBot/actions/runs/51774620290) 与 [Release](https://github.com/AuroraBot-Dev/AuroraBot/actions/runs/51775012985) 在 `f8866779` 通过。已核对 [v0.9.0-alpha.1](https://github.com/AuroraBot-Dev/AuroraBot/releases/tag/v0.9.0-alpha.1) 为公开预发布，线上正文与标签提交中的说明按规则转换后全文一致，14 个绝对链接均指向该提交。
- `gh release download v0.9.0-alpha.1 --pattern '*.whl' --dir build/release-090a1/github-wheels` 下载 16 个附件，逐项核对 GitHub 记录的大小与 SHA-256、ZIP 完整性、包名及元数据版本 `0.9.0`，全部通过。
- 使用下载的发行附件执行 `uv run --locked python scripts/verify_wheels.py --wheels build/release-090a1/github-wheels --python 3.12`，12 组隔离安装、代表运行及恢复验收全部通过。
