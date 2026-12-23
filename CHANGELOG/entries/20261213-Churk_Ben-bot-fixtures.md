# 让 Bot 集成用例按名称访问夹具

- 日期：2026-12-13
- 贡献者：Churk_Ben
- 关联 PR：[#116](https://github.com/AuroraBot-Dev/AuroraBot/pull/116)

## 行为变化

- 默认装配的离线模型、回显工具和配置准备迁入 `tests/fixtures/bot.py`。共用的 `setup()` 直接返回 `FixtureHost`，通过宿主访问 Bot、上下文、注册表和调用记录，重启前后各自独立。同步调整主动调度、恢复和记忆等间接使用方。
- 保留原有用例和断言，明确区分模型请求中的 JSON 文本、文件和图片，避免把多模态消息直接当作字符串读取。
- `seed(host)` 直接设置宿主选项，删除从 ctx 反查宿主的全局表。装配声明返回配置数据，宿主在恢复后执行注入、装配、组件绑定和配置文件写入。主动调度的时钟、事件和决策客户端移入 `tests/fixtures/cadence.py`。

## 兼容性与迁移

- 仅改变测试夹具及调用方式。移除旧元组返回方式和从默认装配测试导入夹具的路径。产品配置、插件、公共 ID 和快照保持不变。

## 验证

- `pnpm exec pyright --project pyproject.toml` 通过。系统 Node 24 无法运行原生终端测试，使用 pnpm 提供的项目 Node 26 执行 `pnpm exec uv run --locked pytest -q -n 4 --dist=worksteal --tb=short @files`，17 个受影响的端到端测试文件共 144 项通过。
- `pnpm exec uv run --locked pytest -q tests/e2e/test_default_assembly.py -k cli --tb=short` 通过 11 项。确认复用工具工厂时，关闭回调写入实际运行宿主的 ctx。
- 最终 `uv run --locked aurora check` 通过，墙钟 8.57 秒。`uv run --locked aurora check --full` 通过，墙钟 49.11 秒，含 1222 项 Python、134 项 Vitest 和 6 项原生终端测试。
