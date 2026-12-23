# 按 Agent 管理工作流程、公共 ID 和项目资产

- 日期：2026-12-22
- 贡献者：Churk_Ben
- 关联 PR：[#116](https://github.com/AuroraBot-Dev/AuroraBot/pull/116)

## 行为变化

- [Editor 工作区](../../docs/architecture/editor.md)默认打开当前装配中第一个 ReAct 实例。切换 Agent 时区分执行实例和运行身份，按显式接线显示关联实例、共享文件和引用方。工作流程支持改接、断开和调整优先级，并可反查端口与状态地址。
- 宿主蓝图、串行试排和插件库保留在项目入口。装配修改共用撤销记录和 TOML 副本预览。运行时交互仍由 Panel 承担。
- 支持查看并保存绑定的提示词、迭代上限、模型调用、预算、压缩及工具执行参数。保存校验配置声明和磁盘版本，冲突时可读取磁盘值并保留当前编辑。源码按 Agent、装配、共享逻辑和外壳分目录，本地服务分离入口、装配草稿和文件编辑。

## 兼容性与迁移

- 沿用装配版本 2、既有插件、公共 ID 和状态地址，无需迁移。启动仍用 `pnpm editor`。手动查询改用 `uv run --no-sync --no-env-file python -I -B -X utf8 apps/aurora_editor/dev default`。
- 文件保存直接写入弹窗所示路径，独立于装配草稿。正式和基础预设编辑发行模板，安装助手编辑示例文件，本地项目按 `data/config/host.toml` 定位装配，自选装配使用其所在目录作为配置根目录。不会改写装配源文件、初始化缺失配置、重启宿主或写入快照。

## 验证

- `pnpm --filter @aurorabot/editor build`、`pnpm exec pyright apps/aurora_editor/dev tests/e2e/test_configuration_editor.py tests/e2e/test_product_presets.py` 通过。
- `uv run --locked pytest tests/e2e/test_configuration_editor.py tests/e2e/test_product_presets.py -q` 六项通过。两组用例共用双 Agent 装配。工作区的配置编辑用例验证同内容的不同文件不能互用版本、提示词转义与注释保留、过期保存不覆盖外部修改。产品预设用例在独立安装环境验证共享模型与提示词隔离，无需导入 Editor 源码。
- `uv build tooling/aurora_meta_build --wheel --out-dir build/pr116-c795817e/meta`、`uv build --all-packages --wheel --find-links build/pr116-c795817e/meta --out-dir build/pr116-c795817e/wheels` 和 `uv run --locked python scripts/verify_wheels.py --wheels build/pr116-c795817e/wheels --python 3.12` 通过。工作区外安装、代表运行与恢复验收均通过。
- Playwright 验证正式、基础对话、安装助手、本地项目与目录切换，反查模型输出、调整顺序、断开、撤销、预览以及项目蓝图往返。用双 Agent 临时装配接入本地查询脚本，验证共享模型筛选、具名提示词隔离、保存和冲突对比。未调用真实模型。
- 同一环境实测 `pnpm exec uv run --locked aurora check` 通过，墙钟 12.9 秒。MCP 工具和分发元数据用例各出现一次失败，分别复跑通过。使用新的临时目录执行 `pnpm exec uv run --locked aurora check --full` 通过，墙钟 56.3 秒，Python 1226 项、Vitest 134 项、原生终端 6 项。CLI 仍提示 `org.aurora.cli:configs/default` 登记接收方缺席。
