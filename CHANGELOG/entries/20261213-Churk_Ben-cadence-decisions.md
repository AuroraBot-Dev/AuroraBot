# 分离主动决策的数据构造与投递流程

- 日期：2026-12-13
- 贡献者：Churk_Ben
- 关联 PR：[#116](https://github.com/AuroraBot-Dev/AuroraBot/pull/116)

## 行为变化

- 将模型请求、引导和来源引用的构造移入 `cadence/inputs.py`。调度主流程保留等待决策、复查暂停状态、保存观察和待投递状态、提交引导与写入回执的顺序。回执从本次引导所选材料提取引用。

## 兼容性与迁移

- 决策选项、提示词、请求预算、忙碌和暂停处理、回执顺序与检查点格式保持不变。无需迁移装配、配置或快照。

## 验证

- `uv run --locked pytest -q tests/e2e/test_cadence_decision.py tests/e2e/test_cadence.py tests/e2e/test_qq_image_input.py tests/e2e/test_self_control.py --tb=short` 通过 51 项。
- `uv run --locked python -` 用固定时钟和决策 ID 对照 `e94c36c9`，模拟观察、回顾笔记、关注事件、忙碌拒绝、缺少材料和暂停。模型请求、每次检查点写入和提交内容及顺序一致。
- 连同[装配资源](20261213-Churk_Ben-assembly-resources.md)和[配置定位](20261213-Churk_Ben-config-locations.md)一起执行全仓验证。`uv run --locked aurora check` 通过，墙钟 10.69 秒。`uv run --locked aurora check --full` 通过，墙钟 55.32 秒，含 1222 项 Python、134 项 Vitest 和 6 项原生终端测试。
