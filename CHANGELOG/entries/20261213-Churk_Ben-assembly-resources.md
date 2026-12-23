# 标明装配资源查找失败的接线两端

- 日期：2026-12-13
- 贡献者：Churk_Ben
- 关联 PR：[#116](https://github.com/AuroraBot-Dev/AuroraBot/pull/116)

## 行为变化

- 宿主在绑定时统一解析普通资源和具名映射。找不到提供方实例或导出时，异常包含消费实例、角色、映射成员和目标实例及导出。状态地址转换与端口连接各有独立入口。

## 兼容性与迁移

- 保留 `KeyError` 类型，原始缺失键可从异常链获取。组件自身绑定异常原样传播。继续先创建实例再绑定，支持前向引用和准备阶段发布成员。装配文件、公共 ID 和快照无需迁移。

## 验证

- `uv run --locked pytest -q tests/e2e/test_product_presets.py tests/e2e/test_event_archive_integration.py --tb=short` 通过 8 项。
- `uv run --locked python -` 在临时目录分别替换 simple 的模型导出和 default 的工具映射提供方，确认异常指向两端并保留原异常。将模型实例移至末尾仍能装配，模拟组件绑定抛出的异常保持原对象。
