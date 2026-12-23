# 复用参数契约生成显式装配选项

- 日期：2026-12-13
- 贡献者：Churk_Ben
- 关联 PR：[#116](https://github.com/AuroraBot-Dev/AuroraBot/pull/116)

## 行为变化

- 删除 Agent、工具执行器和世界视图的 7 个选项转换函数。组件参数契约用 `omit_defaults = true` 复用配置契约，在生成时移除顶层属性的默认值。未指定的参数保持缺省，显式传入的值和配置文件的默认值均保留。

## 兼容性与迁移

- 使用新写法时须更新构建工具。静态目录的 `export` 指向原始契约，读取生成结果应使用 `content`。直接引用旧选项转换函数的代码可从对应组件的 `options` 契约取得同一结构。运行期不引入新检查，用户装配、配置、公共 ID 与快照保持不变。

## 验证

- `uv run --locked aurora-meta generate --check` 通过。`uv run --locked python -` 对照 3eb4f498，全部 71 份契约内容及 31 个生成模块语法树一致。逐个验证 7 份选项的空输入和显式赋值，包含关闭流式输出。比对 29 个插件和 4 份装配中 69 个实例的导出摘要，结果一致。
- 刷新本地 6 个目录有差异的发行包后，使用 `read_catalog` 比对 12 份安装目录与源码生成结果，全部一致。
- `uv run --locked aurora check` 通过，耗时 12.72 秒。`uv run --locked aurora check --full` 通过，耗时 56.29 秒，包含 1223 项 Python、134 项 Vitest 和 6 项原生终端测试。
- `uv build tooling/aurora_meta_build --wheel --out-dir "$out/meta"`、`uv build --all-packages --wheel --find-links "$out/meta" --out-dir "$out/wheels"` 和 `uv run --locked python scripts/verify_wheels.py --wheels "$out/wheels" --python 3.12` 通过。`$out` 为独立构建目录，16 个 wheel 构建成功，12 组隔离安装及代表性运行和恢复通过。
