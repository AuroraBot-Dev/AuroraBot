# 统一借用产品服务的工具构造方式

- 日期：2026-12-13
- 贡献者：Churk_Ben
- 关联 PR：[#116](https://github.com/AuroraBot-Dev/AuroraBot/pull/116)

## 行为变化

- 工作笔记、行动证据、事件归档、自身控制共用工具工厂，使用装配分配的实例 ID 和输入输出绑定。插件各自保留执行插头、服务选择与业务错误处理。分页偏移、笔记版次和条数复用指定整数字段的转换逻辑。
- 世界视图与归档参数解析共用一份事件读取定义，归档实例由组件工厂直接构造，在绑定阶段接收世界记录。

## 兼容性与迁移

- 公共 ID、工具参数、实例资源归属及快照不变。直接使用 `work_notes._factory` 或 `self_control.create_tool` 的代码应改为从相应工具 ID 登记的 `ToolSpec.factory` 取得工厂，无需再传动作名。工作笔记集成用例已使用该入口。

## 验证

- `uv run --locked pytest packages/aurora_bot/tests tests/e2e/test_work_notes_integration.py tests/e2e/test_action_evidence_integration.py tests/e2e/test_event_archive_integration.py tests/e2e/test_self_control.py tests/e2e/test_context_view_integration.py -q` 通过 169 项。
- `uv run --locked python -` 比对 29 个插件的定义和 default、simple、full 夹具与 onboarding 的 69 个实例导出，摘要一致。
- `uv run --locked aurora check` 通过，耗时 10.81 秒。`uv run --locked aurora check --full` 通过，耗时 55.52 秒，包含 1223 项 Python、134 项 Vitest 和 6 项原生终端测试。
- `uv build tooling/aurora_meta_build --wheel --out-dir "$out/meta"`、`uv build --all-packages --wheel --find-links "$out/meta" --out-dir "$out/wheels"` 和 `uv run --locked python scripts/verify_wheels.py --wheels "$out/wheels" --python 3.12` 通过。`$out` 为独立构建目录，16 个 wheel 构建成功，12 组隔离安装及代表性运行和恢复通过。
