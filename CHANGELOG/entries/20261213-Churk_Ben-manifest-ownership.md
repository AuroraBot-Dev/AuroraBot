# 从单插件清单推导定义与组件的归属

- 日期：2026-12-13
- 贡献者：Churk_Ben
- 关联 PR：[#116](https://github.com/AuroraBot-Dev/AuroraBot/pull/116)

## 行为变化

- 29 份清单删除 215 条重复的插件归属和 69 个空列表。构建工具按本文件唯一插件展开定义、动态定义与组件的归属，统一处理显式归属冲突。生成文件统一写入 LF。

## 兼容性与迁移

- 旧清单中相同的显式 `plugin` 仍可用。新简写需使用本次更新的构建工具。发行目录保留插件归属、依赖和端口列表。29 处未使用的状态与资源角色字段从空列表改为缺省，读取方应按空列表处理。
- 公共 ID、装配接线、用户配置与快照不变。

## 验证

- `uv run --locked aurora-meta generate --check` 和 `uv run --locked pytest tests/contract/test_plugin_metadata.py -q` 通过，后者 4 项。
- `uv run --locked python -` 对照 3eb4f498，31 个生成模块的语法树一致，静态目录除上述空角色字段外语义一致。抽查模型插件旧写法与简写结果相同，错误归属仍被拒绝。
- `uv run --locked aurora check` 通过，耗时 12.72 秒。`uv run --locked aurora check --full` 通过，耗时 56.29 秒，包含 1223 项 Python、134 项 Vitest 和 6 项原生终端测试。
- `uv build tooling/aurora_meta_build --wheel --out-dir "$out/meta"`、`uv build --all-packages --wheel --find-links "$out/meta" --out-dir "$out/wheels"` 和 `uv run --locked python scripts/verify_wheels.py --wheels "$out/wheels" --python 3.12` 通过。`$out` 为独立构建目录，16 个 wheel 构建成功，12 组隔离安装及代表性运行和恢复通过。
