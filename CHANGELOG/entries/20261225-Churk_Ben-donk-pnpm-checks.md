# 核对 pnpm 工作区内部依赖并整理开发命令

- 日期：2026-12-25
- 贡献者：Churk_Ben
- 关联 PR：[#140](https://github.com/AuroraBot-Dev/AuroraBot/pull/140)

## 行为变化

- `aurora donk` 按 pnpm 返回的成员核对前端工作区。`verify` 和版本写入前检查成员遗漏、内部依赖协议与悬空引用；独立版本的工具包也参与依赖检查。
- `pnpm editor` 调用 Editor 包内的 `dev`，`pnpm generate:ctx` 复用现有生成器并支持 `--check`。在[开发与验证](../../docs/development/workflow.md)中列出统一检查、专项工具和分目录构建及验收 wheel 的用法。

## 兼容性与迁移

- 混合工作区需要安装项目指定的 pnpm。请先修复缺失的工作区成员或错误的 `workspace:*` 声明，再执行版本升级。工具包版本和前端依赖协议保持原样。
- 不变更版本号、锁文件、公共 ID、业务配置、快照、普通 CI 或发布通道。

## 验证

- `uv sync --locked --all-packages`、`uv lock --check`、`pnpm install --frozen-lockfile` 通过。
- `pnpm editor --help`、`pnpm generate:ctx --help` 和 `pnpm generate:ctx --check` 通过；指定 `--output` 生成的两份文件与仓库产物一致。`pnpm exec vitest run scripts/__tests__/check-plan.test.ts` 通过 7 项。
- `pnpm exec uv run --locked pytest -q tests/contract/test_ctx_contract.py tests/contract/test_plugin_metadata.py tests/e2e/test_package_boundaries.py` 通过 20 项。
- `uv run --locked aurora donk show` 列出 16 个 Python 项目与 7 个同版前端项目；`donk verify`、`donk verify --help`、`donk bump --help` 和 `aurora-meta generate --check` 通过。CLI 仍会提示 `org.aurora.cli:configs/default` 登记接收方缺席。
- `uv run --locked pytest packages/aurora_cli/tests/unit/test_cli_tools.py tests/e2e/test_cli.py::test_donk_updates_versions_and_real_uv_lock -q` 通过 21 项。扩展版本事务夹具，验证独立工具包保持原样，以及成员遗漏、错误协议和悬空引用在写入前被拒绝。
- 在临时工作区用 pnpm 12.15.0 和 uv 验证四类依赖声明、额外目录下的受管包升级、锁定失败后逐字节回滚。成员查询使用 `--no-lockfile`，在无前端锁文件时未创建 `pnpm-lock.yaml`。
- Windows、Python 3.12、依赖已安装，`TEMP` 和 `TMP` 指向与 uv 缓存同盘的独立目录。`uv run --locked aurora check` 用时 12.24 秒，`uv run --locked aurora check --full` 用时 59.88 秒，均通过（完整档 pytest 1302 项、Vitest 148 项、原生终端 6 项）。系统默认跨盘临时目录下快档 12.59 秒、完整档 72.22 秒，带 `--durations=25` 复测完整档 67.43 秒，均通过但完整档超预算。
- 按开发文档用 `uv build` 构建 16 个 wheel 用时 4.38 秒，`uv run --locked python scripts/verify_wheels.py --wheels $wheelDir --python 3.12` 通过 12 组隔离安装和运行验收，用时 37.77 秒。另以独立输出目录执行 `pnpm --filter @aurorabot/editor build`、`pnpm --filter @aurorabot/landing build`，分别通过，单次耗时 5.60 和 0.80 秒。
