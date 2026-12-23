# 统一工作区版本和内部依赖

- 日期：2026-12-23
- 贡献者：Churk_Ben
- 关联 PR：[#120](https://github.com/AuroraBot-Dev/AuroraBot/pull/120)

## 行为变化

- [工作区版本命令](../../docs/development/workflow.md#工作区版本)支持 `aurora donk bump X.Y.Z` 指定目标，`donk verify` 只读核对版本、依赖范围、插件目录和 uv 锁文件。原有版本查看和递增命令覆盖自有前端项目。
- 运行依赖限定到当前次版本系列，保留 extras，构建工具精确锁定。自动更新插件目录和 `uv.lock`，写入或外部命令失败时恢复原文件。
- 16 个 Python 发行包和 7 个自有前端项目的声明已统一为 `0.8.0`，12 份插件目录同步更新。CI 在完整检查前运行 `donk verify`。版本声明不触发标签或 Release。

## 兼容性与迁移

新增 `org.aurora.cli:commands/donk/bump` 和 `org.aurora.cli:commands/donk/verify`。原命令及公共 ID 保留。版本管理在已安装开发依赖的工作区执行，不更改用户配置、装配或快照。

旧的 `0.1.0` 内部包不再满足运行依赖。升级时使用同一批 wheel，或者在源码工作区运行 `uv sync --locked --all-packages`。内部运行依赖使用 `>=0.8.0,<0.9.0`，构建工具使用 `aurora-meta-build==0.8.0`。前端沿用 `workspace:*`，四个 `@vben` 工具包的版本和 `pnpm-lock.yaml` 保持不变。

## 验证

- `uv run --locked pytest packages/aurora_cli/tests/unit/test_cli_tools.py tests/e2e/test_cli.py::test_donk_updates_versions_and_real_uv_lock tests/contract/test_plugin_metadata.py -q` 通过 17 项。扩展原有版本事务和真实锁文件用例，验证跨次版本升级、可选依赖、构建工具、前端同步和失败回滚。
- `uv run --locked aurora donk bump 0.8.0`、`uv sync --locked --all-packages`、`pnpm install --frozen-lockfile`、`uv run --locked aurora donk verify` 和 `uv run --locked aurora-meta generate --check` 通过。临时副本中模拟锁定失败，36 个文件原样恢复。分别改动前端版本、依赖上界和插件目录，核对命令均拒绝且不改写文件。
- `pnpm exec uv run --locked aurora check` 用时 11.3 秒。`pnpm exec uv run --locked aurora check --full` 用时 52.0 秒，Python 1226 项、Vitest 134 项、原生终端 6 项通过。CLI 仍提示 `org.aurora.cli:configs/default` 登记接收方缺席。
- `uv build tooling/aurora_meta_build --wheel --out-dir build/release-0.8.0/meta` 和 `uv build --all-packages --wheel --find-links build/release-0.8.0/meta --out-dir build/release-0.8.0/wheels` 通过。核对了 16 个 wheel 的版本、52 处内部运行依赖、12 份打包目录及源码中的 13 处构建工具约束。
- `uv run --locked python scripts/verify_wheels.py --wheels build/release-0.8.0/wheels --python 3.12` 通过独立安装、代表运行与恢复验收。`pnpm -r --if-present run build` 构建 Editor、Panel、文档站和落地页通过。预发布范围和安装注意事项见 [v0.8.0-alpha.1 摘要](../releases/v0.8.0-alpha.1.md)。
- 2026-12-23，[Release 工作流](https://github.com/AuroraBot-Dev/AuroraBot/actions/runs/51340128438)在提交 `9055584e` 上通过 Python 3.12 和 3.13 检查并发布 [v0.8.0-alpha.1](https://github.com/AuroraBot-Dev/AuroraBot/releases/tag/v0.8.0-alpha.1)。重新下载 16 个 wheel，逐项核对大小与 SHA-256。全新 Python 3.12 环境中安装统一包后，`uv pip check` 通过，`simple` 和 `default` 分别解析出 15、23 个实例。`uv run --locked python scripts/verify_wheels.py --wheels build/v0.8.0-alpha.1/wheels --python 3.12` 通过全部安装与恢复验收。
