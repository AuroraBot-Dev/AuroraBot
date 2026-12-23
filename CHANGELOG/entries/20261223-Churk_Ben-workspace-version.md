# 统一工作区版本和内部依赖

- 日期：2026-12-23
- 贡献者：Churk_Ben
- 关联 PR：待创建

## 行为变化

- [工作区版本命令](../../docs/development/workflow.md#工作区版本)支持 `aurora donk bump X.Y.Z` 指定目标，`donk verify` 只读核对版本、依赖范围、插件目录和 uv 锁文件。原有版本查看和递增命令覆盖自有前端项目。
- 运行依赖限定到当前次版本系列，保留 extras，构建工具精确锁定。自动更新插件目录和 `uv.lock`，写入或外部命令失败时恢复原文件。

## 兼容性与迁移

新增 `org.aurora.cli:commands/donk/bump` 和 `org.aurora.cli:commands/donk/verify`。原命令及公共 ID 保留。版本管理在已安装开发依赖的工作区执行，不更改用户配置、装配或快照。

## 验证

- `uv run --locked pytest packages/aurora_cli/tests/unit/test_cli_tools.py tests/e2e/test_cli.py::test_donk_updates_versions_and_real_uv_lock tests/contract/test_plugin_metadata.py -q` 通过 17 项。扩展原有版本事务和真实锁文件用例，验证跨次版本升级、可选依赖、构建工具、前端同步和失败回滚。
