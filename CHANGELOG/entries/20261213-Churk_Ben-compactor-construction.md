# 在输入预算就绪后创建历史压缩器

- 日期：2026-12-13
- 贡献者：Churk_Ben
- 关联 PR：待创建

## 行为变化

- 压缩资源在装配时导出稳定的 `apply` 入口，绑定时借用聊天模型、预算与可选记录器，在配置阶段创建完整的 `HistoryCompactor`。输入上限、摘要上限及超时默认值与参数契约共用。

## 兼容性与迁移

- 公共 ID、配置格式、快照和资源归属不变。直接构造 `HistoryCompactor` 的接口保持原样。插件消费者应调用压缩资源的 `apply`，资源对象本身不再继承 `HistoryCompactor`。

## 验证

- `uv run --locked pytest packages/aurora_agent/tests/unit/test_compaction.py tests/e2e/test_input_budget_integration.py tests/e2e/test_memory_plugin.py tests/contract/test_plugin_metadata.py -q` 通过 26 项。
- `uv run --locked python -` 分别检查显式参数和配置绑定。提前取得的调用入口在配置完成后可正常使用，摘要预算与最终输入上限的关联检查仍然生效。
