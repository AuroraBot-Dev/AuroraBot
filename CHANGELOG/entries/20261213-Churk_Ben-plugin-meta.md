# 在插件清单和装配图中说明调用方向与资源职责

- 日期：2026-12-13
- 贡献者：Churk_Ben
- 关联 PR：[#116](https://github.com/AuroraBot-Dev/AuroraBot/pull/116)

## 行为变化

- [插件清单](../../docs/reference/plugin-manifest.md)支持用表同时声明状态和资源角色及其说明。内置组件补充调用时机、读写状态和资源职责。发行目录提供 `role_descriptions`，生成的 Python 声明只使用角色名。
- [目录查询](../../docs/reference/public-ids.md)的 `plugin show` 默认按组件展示调用方向、资源供需与登记关系。装配计划及实际图的文本和 Mermaid 调用边从槽指向插头，待展开的集合也使用这一方向。

## 兼容性与迁移

- 保留版本 2、角色名称列表、公共 ID、实例接线、配置与快照。运行时没有新增检查。使用角色表构建发行包时需要本轮生成器。已安装环境需刷新对应发行包才能读取新目录。
- 解析命令输出的脚本请使用 `--format json`。文本不再附带整份 JSON。JSON 连接字段及各类角色列表不变，新增说明可以缺省。预设和启动入口保持原样。

## 验证

- `uv run --locked aurora-meta generate --check` 通过。对照本地 nightly 的发行目录，除说明外的既有字段相同，生成的 `_meta.py` 不变。
- `uv run --locked pytest tests/contract/test_plugin_metadata.py tests/e2e/test_cli_inspection.py tests/e2e/test_product_presets.py -q` 通过 8 项。核对 29 个插件、33 个组件、110 个角色以及七份预设和 onboarding 的文本与 Mermaid 调用边。
- `uv build tooling/aurora_meta_build --wheel --out-dir build/meta`、`uv build --all-packages --wheel --find-links build/meta --out-dir build/wheels` 通过。比对 wheel 与本地静态目录，通过 `uv run --no-project --isolated --offline` 指定本地 wheel，验证 control 和 agent 独立导入及模型调用组件的资源说明。
- `uv run --locked aurora check --full` 通过，用时 50.07 秒，包含 1223 项 Python、134 项前端与 6 项原生终端测试。文档相对链接与差异检查通过。
