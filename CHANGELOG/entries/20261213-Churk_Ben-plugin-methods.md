# 统一内建组件的普通方法导出和资源绑定

- 日期：2026-12-13
- 贡献者：Churk_Ben
- 关联 PR：[#116](https://github.com/AuroraBot-Dev/AuroraBot/pull/116)

## 行为变化

- 19 个组件通过 `ComponentFactory.from_methods` 显式列出普通插头，登记和实例导出共用同一份方法列表。按名称绑定资源的组件可复用 `bind_by_name`。会话、归档与自身控制组件的绑定逻辑回到实例自身。

## 兼容性与迁移

- 组件需要按原方法名取得绑定方法。别名、执行插头、插槽和自定义绑定可继续使用显式工厂。保留动态工具集合、可选依赖和装配顺序，无公共 ID、配置或快照迁移。

## 验证

- `uv run --locked pytest -q tests/contract/test_plugin_metadata.py tests/e2e/test_product_presets.py tests/e2e/test_event_archive_integration.py tests/e2e/test_self_control.py tests/e2e/test_browser_conversation.py --tb=short` 通过 28 项。
- `uv run --locked python -` 对照改动前后的 29 个公开插件及 default、simple、集成夹具、安装助手共 69 个实例。登记 ID、实现名称、端口、资源及停止接纳回调的摘要均一致。
