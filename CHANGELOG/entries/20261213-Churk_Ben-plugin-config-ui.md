# 由插件配置模板描述配置页面

- 日期：2026-12-13
- 贡献者：Churk_Ben
- 关联 PR：[#116](https://github.com/AuroraBot-Dev/AuroraBot/pull/116)

## 行为变化

- [配置与接线设计](../../docs/architecture/configuration-and-wiring.md)区分插件清单、实例装配、配置页面和运行时检查的职责。
- 配置列表从发行模板提供可选的 `ui` 描述。模板可以声明标题、分类、字段说明和具名表，简单模板可直接从顶层标量推断字段。宿主配置阶段和 Bot 预设初始化共用模板处理，仅复制业务内容。
- 14 份内置模板接入[表单约定](../../docs/reference/configuration-forms.md)。Panel 按描述编辑已有标量，保留注释、未知字段与并发冲突检查。TUI 在原文编辑器的目录中显示标题。

## 兼容性与迁移

- 保留版本 2 装配、公共 ID 与现有业务快照。
- `aurora-config` 新增 `tomlkit` 依赖，工作区执行 `uv sync --locked --all-packages` 即可。仅发行模板保留顶层 `__ui__` 表供展示使用。第三方业务模板使用该表名时需先调整。配套升级配置服务与模板，旧服务会把展示表复制进业务配置。
- 已有用户 TOML 无需迁移。编辑端点仍需显式开启，保存后重启生效。连接没有提供展示信息的旧后端时，Panel 可以预览原文，TUI 仍可编辑原文。

## 验证

- `uv run --locked pytest packages/aurora_config/tests tests/e2e/test_configuration_editor.py tests/e2e/test_product_presets.py tests/contract/test_ctx_contract.py tests/contract/test_plugin_metadata.py -q` 通过 52 项，`pnpm exec vitest run apps/aurora_panel/tests/app.test.ts` 通过 12 项。扩展已有用例验证打包模板剥离展示表、列表传输控件提示及第三方插件不依赖固定 ID 的编辑与冲突处理。
- `uv run --locked aurora-meta generate --check` 和 `uv run --locked python scripts/generate.py --check` 通过。核对默认预设的推理连接、文档链接、具名模型表的局部保存和普通模板的标量推断。
- `uv build tooling/aurora_meta_build --wheel --out-dir build/meta` 和 `uv build --all-packages --wheel --find-links build/meta --out-dir build/wheels` 通过。用 `uv venv` 和 `uv pip install --offline` 分步安装本地 wheel，验证 control、agent 独立导入与 5 份 Agent 配置模板加载。核对全部 14 份发行模板，生成的业务正文与改动前一致。
- 同一开发环境实测 `uv run --locked aurora check` 通过，用时 8.21 秒。`uv run --locked aurora check --full` 通过，用时 50.08 秒，含 1223 项 Python、134 项前端与 6 项原生终端测试。
