# 支持同一配置声明绑定多份实例文件

- 日期：2026-12-13
- 贡献者：Churk_Ben
- 关联 PR：[#116](https://github.com/AuroraBot-Dev/AuroraBot/pull/116)

## 行为变化

- 宿主向配置组件提供装配实际引用的固定状态地址。已登记的配置状态可用 `location = { config = "alice" }` 选择独立文件，多个消费者绑定同一个地址时共用文件。组名只用于定位，组件名称不参与推断。
- 配置加载、列表、编辑和关联校验按文件分别处理。分组文件沿用同一声明的模板和表单，标题显示组名。所有配置仍使用全量修订号，保存后重启生效。
- [双 Agent 夹具](../../tests/e2e/test_product_presets.py)从 simple 装配出两个拥有独立提示词、上下文和运行所有者的 Agent。两者共用聊天模型和空工具目录。当前 LiteLLM 客户端只支持顺序调用。

## 兼容性与迁移

- 原装配、全局配置路径、公共 ID 和业务快照不变。宿主与配置包需同步更新，配置组件新增 `instance_addresses` 注入项。
- 分组文件位于 `config/instances/<组名>/<原配置相对路径>`，从发行模板独立初始化。编辑时使用列表返回的文件 ID，格式为原配置 ID 追加 `/instances/<组名>`。已有全局值不会自动复制或合并到分组文件。

## 验证

- `uv run --locked pytest packages/aurora_config/tests tests/e2e/test_configuration_editor.py tests/e2e/test_product_presets.py -q --tb=short -x` 通过原有 38 项。新增的双 Agent 用例随后随 `uv run --locked pytest tests/e2e/test_product_presets.py -q` 通过 3 项。该用例验证同一模型实际收到两个隔离的请求，编辑一个分组不改写另一组或当前运行状态，配置不进入快照。
- 使用临时目录验证模型 profile 与绑定的同组校验，跨组误引用保存失败且文件未改动。
- 经授权用 `run_cli(... serve ...)` 与独立临时数据目录运行 DeepSeek Flash。两个实例通过同一宿主的会话接口顺序回答相同问题，返回各自预设的不同标记。两次推理分别消耗 22、24 tokens。检查了客户端释放、配置未进入快照及目录无凭证明文。常规测试均用假模型。
- `uv run --locked aurora-meta generate --check` 和 `pnpm --filter @aurorabot/docsite build` 通过。
- `uv build tooling/aurora_meta_build --wheel --out-dir build/meta`、`uv build --all-packages --wheel --find-links build/meta --out-dir build/wheels` 和 `uv run --locked python scripts/verify_wheels.py --wheels build/wheels --python 3.12` 通过。
- `uv run --locked aurora check` 墙钟 10.93 秒，`uv run --locked aurora check --full` 墙钟 47.64 秒，均通过。完整检查含 1222 项 Python 测试和 134 项前端测试。
