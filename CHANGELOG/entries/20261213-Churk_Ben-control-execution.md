# 统一四种控制组合的执行和端口导出

- 日期：2026-12-13
- 贡献者：Churk_Ben
- 关联 PR：[#116](https://github.com/AuroraBot-Dev/AuroraBot/pull/116)

## 行为变化

- Serial 和 Branch、While、Parallel 共用 `Controller.execute` 的状态发布、取消、异常与终态清理。各组合显式引用生成的子槽 ID，工厂复用 `instance.plug`。分支选择和循环条件通过同名参数接收资源。

## 兼容性与迁移

- 四个公开执行插头、状态位置、子调用顺序与取消传播保持不变。移除仅供内部使用的 `_execution` 上下文，串行子调用在 `Serial._run` 中实现。无需修改装配或快照。

## 验证

- `uv run --locked pytest -q packages/aurora_control/tests tests/contract/test_plugin_metadata.py tests/e2e/test_plugin_assembly.py --tb=short` 通过 35 项。`pnpm exec pyright --project pyproject.toml` 通过。
- 连同[配置登记](20261213-Churk_Ben-plugin-config-targets.md)和[组件工厂](20261213-Churk_Ben-plugin-methods.md)在独立输出目录执行 `uv build tooling/aurora_meta_build --wheel --out-dir "$out/meta"`、`uv build --all-packages --wheel --find-links "$out/meta" --out-dir "$out/wheels"` 和 `uv run --locked python scripts/verify_wheels.py --wheels "$out/wheels" --python 3.12`。12 种安装隔离组合、代表运行及恢复验收均通过。
- 与 wheel 验收并发时日常检查耗时 20.77 秒，完整检查耗时 59.48 秒。安装结束后单独复测，`uv run --locked aurora check` 用时 10.46 秒，`uv run --locked aurora check --full` 用时 50.92 秒，1222 项 Python、134 项 Vitest 和 6 项原生终端测试通过。
