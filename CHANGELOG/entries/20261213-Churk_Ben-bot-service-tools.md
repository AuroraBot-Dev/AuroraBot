# 统一借用产品服务的工具构造方式

- 日期：2026-12-13
- 贡献者：Churk_Ben
- 关联 PR：待创建

## 行为变化

- 工作笔记、行动证据、事件归档、自身控制共用工具工厂，使用装配分配的实例 ID 和输入输出绑定。插件各自保留执行插头、服务选择与业务错误处理。分页偏移、笔记版次和条数复用指定整数字段的转换逻辑。
- 世界视图与归档参数解析共用一份事件读取定义，归档实例由组件工厂直接构造，在绑定阶段接收世界记录。

## 兼容性与迁移

- 公共 ID、工具参数、实例资源归属及快照不变。直接组装工具可从登记的 `ToolSpec.factory` 取得工厂，工作笔记集成用例也改为使用公开登记入口。

## 验证

- `uv run --locked pytest packages/aurora_bot/tests tests/e2e/test_work_notes_integration.py tests/e2e/test_action_evidence_integration.py tests/e2e/test_event_archive_integration.py tests/e2e/test_self_control.py tests/e2e/test_context_view_integration.py -q` 通过 169 项。
- `uv run --locked python -` 比对 29 个插件的定义和 default、simple、full 夹具与 onboarding 的 69 个实例导出，摘要一致。
