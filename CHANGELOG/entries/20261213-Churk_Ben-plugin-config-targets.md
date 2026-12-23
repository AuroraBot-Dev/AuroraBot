# 统一内建插件的配置和状态登记

- 日期：2026-12-13
- 贡献者：Churk_Ben
- 关联 PR：[#116](https://github.com/AuroraBot-Dev/AuroraBot/pull/116)

## 行为变化

- 公开插件通过 `ConfigSpec.targets` 一次提供配置及对应的非持久状态。CLI 和程序化登记共用 `ConfigSpec.state_key()`，CLI 也复用配置自身的 schema。工具配置直接声明唯一的执行器模板。

## 兼容性与迁移

- 保留清单、配置模板、关联校验、公共 ID 和配置包可选依赖边界。第三方原有显式登记仍然有效，无需迁移用户数据。

## 验证

- `uv run --locked pytest packages/aurora_config/tests tests/contract/test_plugin_metadata.py tests/e2e/test_configuration_editor.py tests/e2e/test_product_presets.py -q --tb=short` 通过 43 项。
- `uv run --locked python -` 加载 29 个公开入口及 CLI 定义，核对 15 份配置的状态均为非持久，校验方法均来自对应的配置 schema。
