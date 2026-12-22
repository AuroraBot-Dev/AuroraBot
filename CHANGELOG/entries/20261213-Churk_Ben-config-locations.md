# 统一实例配置文件和表单的分组规则

- 日期：2026-12-13
- 贡献者：Churk_Ben
- 关联 PR：[#116](https://github.com/AuroraBot-Dev/AuroraBot/pull/116)

## 行为变化

- 配置枚举和表单标题共用同一条分组规则。单独使用 `config` 定位的状态生成分组文件，文件 ID、状态地址和用户路径在同一处构造。

## 兼容性与迁移

- 全局文件、实例目录、标题、关联校验和全量修订检查保持不变。无需迁移用户 TOML、公共 ID 或业务快照。

## 验证

- `uv run --locked pytest -q packages/aurora_config/tests tests/e2e/test_configuration_editor.py tests/e2e/test_plugin_assembly.py tests/e2e/test_product_presets.py --tb=short` 通过 44 项。
- `uv run --locked python -` 在临时目录检查全局、alice、bob 的系统提示文件与表单标题。含其他定位字段的地址未生成额外文件。写入 alice 后，用旧修订保存 bob 触发冲突且文件未变。
