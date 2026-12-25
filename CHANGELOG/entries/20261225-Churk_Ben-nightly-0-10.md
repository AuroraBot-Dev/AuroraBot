# 将开发工作区基础版本提升到 0.10.0

- 日期：2026-12-25
- 贡献者：Churk_Ben
- 关联 PR：[开发版本 #136](https://github.com/AuroraBot-Dev/AuroraBot/pull/136)

## 行为变化

在 `nightly` 完成本次[发布规则和修复的集成](20261225-Churk_Ben-release-policy-ci.md)后，用 `uv run --locked aurora donk bump 0.10.0` 选择 0.9 系列之后的下一个次版本，区分后续功能开发与 `dev` 上的 0.9 候选。此次调整不创建标签或 Release。

## 兼容性与迁移

工作区内 16 个 Python 项目、7 个前端项目、12 份插件目录及 `uv.lock` 同步更新。内部 Python 运行依赖范围为 `>=0.10.0,<0.11.0`，构建工具精确匹配 `0.10.0`。切换分支后按对应锁文件安装，避免混用不同次版本的 wheel。已发布的 `v0.9.0-alpha.1` 保持原样。

## 验证

- `uv sync --locked --all-packages`、`pnpm install --frozen-lockfile`、`uv run --locked aurora donk verify`、`uv run --locked aurora-meta generate --check` 通过。CLI 显示 `0.10.0`，36 个工作区文件只变更版本和依赖约束。
- `uv build --package aurora-meta-build --wheel --out-dir build/nightly-010/meta`、`uv build --all-packages --wheel --find-links build/nightly-010/meta --out-dir build/nightly-010/wheels` 成功，核对 16 个 wheel 的包名和元数据版本。`uv run --locked python scripts/verify_wheels.py --wheels build/nightly-010/wheels --python 3.12` 通过 12 组隔离安装、代表运行与恢复验收。
- 在 `0.10.0` 工作区用 `aurora release validate` 复核 `v0.9.0-alpha.1`，以 `dev` 快照 `f435d492` 校验出原标签提交 `f8866779` 和预发布标记。
