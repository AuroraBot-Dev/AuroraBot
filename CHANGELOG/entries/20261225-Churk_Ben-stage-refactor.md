# 整理回归夹具、参数校验、预算裁剪与 Editor 展示逻辑

- 日期：2026-12-25
- 贡献者：Churk_Ben
- 关联 PR：[AuroraBot-Dev/AuroraBot#129](https://github.com/AuroraBot-Dev/AuroraBot/pull/129)

## 行为变化

- MCP 与世界回归脚本共用生命周期接线，删除两份未调用的世界来源初始化函数。四组 Bot 集成测试统一解析模型请求中第一条用户消息。
- 配置编辑统一使用 256 KiB 上限，模型绑定检查及 CLI `serve` 的 ID 数组解析保留各入口的校验顺序和错误。API 契约测试共用宿主工厂并直接核对错误码；简化 control 重复比较，修正 world 测试将依赖检查误写成断言消息的问题。
- 行动证据、事件归档与上下文视图共用预算内前缀长度搜索。各自保留编码、分页、元数据检查和错误处理。
- Editor 统一文件标题和草稿底栏选择，保留无文件时的插件标题、配置排序及底栏折叠状态。
- CI 的检出、uv、pnpm、Node 安装和产物上传步骤使用原生支持 Node.js 24 的 Action 版本，消除 GitHub 强制切换运行时的弃用告警。保留项目 Node.js 版本、缓存配置、检查矩阵及产物名称和路径。

## 兼容性与迁移

公共导出、ID、命令参数、插件、项目依赖、配置、快照及产品版本不变，无需迁移。独立验收脚本仍可直接运行，配置与可选能力按需导入。

## 验证

- `go run github.com/rhysd/actionlint/cmd/actionlint@v1.7.12 .github/workflows/ci.yml`、`pnpm exec prettier --check .github/workflows/ci.yml` 通过。工作流差异仅含六处 `uses` 版本更新。
- `uv run --locked ruff check tests packages`、`uv run --locked ruff format --check tests packages`：通过。
- `uv run --locked pytest -q` 分组运行已有用例：MCP、世界与 Bot 集成 39 项，配置、模型、CLI、API、control 和 world 相关测试 231 项，预算与归档回归 65 项，均通过。各组有交集。
- `pnpm run lint:oxlint`、`pnpm --filter @aurorabot/editor build`、`pnpm exec vitest run` 通过（146 项）。另用 Chrome 和 Playwright 打开 Editor 构建产物，在临时目录通过实际编辑服务创建演示 Bot，核对系统提示词、普通配置标题与编辑弹窗，确认添加缺少绑定的组件后底栏保持折叠，展开后显示问题。
- `uv build tooling/aurora_meta_build --wheel --out-dir build/refactor/meta`、`uv build --all-packages --wheel --find-links build/refactor/meta --out-dir build/refactor/wheels` 构建成功；`uv run --locked python scripts/verify_wheels.py --wheels build/refactor/wheels --python 3.12` 通过 12 组隔离安装、代表运行和恢复验收。
- `uv run --locked aurora check` 通过，墙钟 11.23 秒；`uv run --locked aurora check --full` 通过，墙钟 53.13 秒（pytest 1249 项、Vitest 146 项、原生终端 6 项）。pytest 有 38 条警告，与基线数量一致。
