# 补齐 default 的显式自主能力启用路径

- 日期：2026-12-25
- 贡献者：Churk_Ben
- 关联 PR：[#130](https://github.com/AuroraBot-Dev/AuroraBot/pull/130)

## 行为变化

- 上下文指南提供基于全新 default 的增量 TOML：插件增项、既有工具集合与 cadence 的资源修改、新增 choice / embedding / memory / control 实例，以及插入 default 五个串行入口的生命周期连接。无需复制 full 装配或新增产品预设。
- 指南包括依赖、初始化、模型 profile 与记忆参数、凭证边界、静态计划查询、首次启动与同目录重启验收；记忆指南链接同一路径，并说明仅使用记忆的裁剪范围。
- cadence 在 prepare 阶段拒绝显式启用 `[decision]` 却缺 choice / view，不静默退回原样转发。不新增隐藏连接。

## 兼容性与迁移

- default / simple 文件及默认行为不变，公开 ID 与配置状态地址不变。决策、自控、记忆继续显式选择；未接决策的自控 / 记忆不受影响。
- 原样转发游标不自动转换为决策消费状态；保留旧数据目录，首次启用采用新目录。不修改 ctx / pending 或已有快照，也不自动重放不确定动作。
- 保留仅绑定 choice、不配置 `[decision]` 时的原样转发语义，避免把资源接线当作默认开关；指南明确不能漏写该配置表。

## 验证

- `uv run --locked pytest tests/e2e/test_default_autonomy.py tests/e2e/test_cadence_decision.py tests/e2e/test_cadence.py tests/e2e/test_product_presets.py -q --tb=line`：43 项通过，包含发行预设和 full 夹具的既有原样转发验收。
- `uv run --locked ruff check packages/aurora_bot/src/aurora_bot/cadence/forwarder.py tests/e2e/test_default_autonomy.py`、同范围 `ruff format --check` 均通过；所改已有文件的 `git diff --check` 通过。
- 新增代表集成用例直接解析指南五个标记 TOML 片段，叠加初始化生成的真实 default；仅将模型适配器换为假实现，MCP / 来源保持为空，不调用真实供应商。验证沉默 / 介入、实际工具集合中的记忆写入与自控计划 / 暂停、正常关闭及重启保留，以及四类必要缺配在后台运行前被拒绝。现有转发 / 决策快照模式冲突用例继续验证不转换旧游标。
- 既有 full 夹具和双 Bot 隔离用例不覆盖 default 的串行生命周期和指南片段。`pnpm --filter @aurorabot/docsite build` 通过。未验证真实凭证或供应商端点。
- `uv run --locked aurora check` 12.20 秒、`uv run --locked aurora check --full` 56.36 秒，均通过。
