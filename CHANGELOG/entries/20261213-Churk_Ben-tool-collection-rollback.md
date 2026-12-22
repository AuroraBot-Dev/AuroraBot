# 保留工具集合准备和回滚的双重异常

- 日期：2026-12-13
- 贡献者：Churk_Ben
- 关联 PR：[#116](https://github.com/AuroraBot-Dev/AuroraBot/pull/116)

## 行为变化

- 创建成员或发布接线失败后，工具集合仍逆序关闭已创建的成员。若关闭也失败，按准备异常、关闭异常的顺序抛出异常组，宿主可从未关闭的成员继续清理。

## 兼容性与迁移

- 单独的准备失败仍抛出原始异常。双重故障的调用方可通过 `ExceptionGroup` 读取两个错误，涉及取消等非普通异常时使用 `BaseExceptionGroup`。公共 ID、配置、快照和资源归属未变。

## 验证

- 扩展原有集合用例，复现发布失败后第二次关闭操作报错，验证异常对象、关闭顺序和重试不会重复释放已关闭成员。修复前只捕获到关闭异常。`uv run --locked pytest packages/aurora_tools/tests -q` 通过 26 项。
- 使用 `uv run --locked python -` 模拟创建异常或取消与关闭失败同时发生，确认异常组保留两者，后续两次清理只重试一次未关闭的成员。
- `uv run --locked aurora check` 通过，耗时 10.16 秒。`uv run --locked aurora check --full` 通过，耗时 52.31 秒，包含 1223 项 Python、134 项 Vitest 和 6 项原生终端测试。
