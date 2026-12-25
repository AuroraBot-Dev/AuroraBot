# 修复行动证据末页预算的非单调边界

- 日期：2026-12-25
- 贡献者：Churk_Ben
- 来源：[PR #129](https://github.com/AuroraBot-Dev/AuroraBot/pull/129) 回顾
- 关联 PR：[#130](https://github.com/AuroraBot-Dev/AuroraBot/pull/130)

## 行为变化

- `ActionEvidence.read` 先检查完整候选页；可容纳时直接返回，否则只在不包含完整候选页的单调前缀区间二分。避免末页 `next_offset` 从长整数变为 `null` 后序列化反而变短，导致误截断或提前报告元数据超预算。
- `_budget_search.py` 明确调用方须保证判定单调、空前缀可用；不改变通用二分算法。
- 扩展既有持久化分页测试，以十万字符证据和长调用身份构造六位偏移，核验剩余 64 字符、1 字符及 EOF。前两者均验证完整末页恰好满足预算、少一字符却超预算；1 字符场景同时覆盖空页超预算但完整页可用。

## 兼容性与迁移

- 返回结构、错误码、预算配置、数据库版本、公共 ID 和插件均不变，无需迁移。可容纳的完整末页不再被多余拆分或拒绝；未容纳的页仍受原预算约束。

## 验证

- `.venv\Scripts\python.exe -m pytest packages/aurora_bot/tests/unit/test_action_evidence.py tests/e2e/test_action_evidence_integration.py -q`：28 项通过（pytest 报告 3.74 秒）。
- 对照原实现运行扩展后的 `test_result_is_durable_bounded_and_independent_of_notes`，成功复现多余截断。Ruff 与生产代码 Pyright 通过；单独将测试文件加入 Pyright 时仍报告两处既有的 `ContextViewConfig` 类型错误。
- `uv run --locked aurora check` 12.20 秒、`uv run --locked aurora check --full` 56.36 秒，均通过。
