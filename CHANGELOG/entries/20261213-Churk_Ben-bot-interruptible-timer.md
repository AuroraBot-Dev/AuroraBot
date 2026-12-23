# 让计划唤醒与主动决策支持可中断的异步计时

- 日期：2026-12-13
- 贡献者：Churk_Ben
- 关联 PR：[#116](https://github.com/AuroraBot-Dev/AuroraBot/pull/116)

## 行为变化

- 两个调度入口共用事件与计时器的等待逻辑。时钟按签名返回协程、`Future` 等可等待对象均可使用。状态改变、计时到期或外层等待取消后，收回未完成的任务。

## 兼容性与迁移

- 保留各自的等待时长、暂停语义和资源边界。注入的计时函数应为每次调用创建独立的等待对象，调度方持有其取消权。无公共 ID、配置和快照变化。

## 验证

- 使用 `uv run --locked python -` 复现原实现把 `Future` 传给 `create_task` 导致的 `TypeError`，修改后分别验证到期、事件打断、等待取消与计时失败均无任务残留。
- 计划唤醒的既有可控时钟改为返回 `Future`，主动决策继续覆盖协程时钟。`uv run --locked pytest tests/e2e/test_self_control.py tests/e2e/test_cadence_decision.py tests/e2e/test_cadence.py -q` 通过 49 项。
- `uv run --locked aurora check` 通过，耗时 10.81 秒。`uv run --locked aurora check --full` 通过，耗时 55.52 秒，包含 1223 项 Python、134 项 Vitest 和 6 项原生终端测试。
- `uv build tooling/aurora_meta_build --wheel --out-dir "$out/meta"`、`uv build --all-packages --wheel --find-links "$out/meta" --out-dir "$out/wheels"` 和 `uv run --locked python scripts/verify_wheels.py --wheels "$out/wheels" --python 3.12` 通过。`$out` 为独立构建目录，16 个 wheel 构建成功，12 组隔离安装及代表性运行和恢复通过。
