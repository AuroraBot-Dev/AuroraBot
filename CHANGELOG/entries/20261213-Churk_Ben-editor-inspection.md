# 提供 Aurora Editor 只读装配工作区

- 日期：2026-12-13
- 贡献者：Churk_Ben
- 关联 PR：待创建

## 行为变化

- [本地查询](../../apps/aurora_editor/dev/query.py)读取已安装插件目录，按选择生成静态计划。可切换正式预设、基础对话、安装助手及启动前指定的仓库内 TOML。装配无效时仍可浏览目录。

## 兼容性与迁移

- 复用现有宿主的静态查询接口，不改变插件入口、公共 ID、装配文件、配置或快照。查询不启动宿主或调用模型。

## 验证

- 执行 `uv run --no-sync --no-env-file python -I -B -X utf8 apps/aurora_editor/dev/query.py catalog`，查到 29 个插件。将末尾选择改为 `default`、`simple`、`onboarding` 分别获得 18、10、13 个实例。指定工作区外路径时拒绝解析，保留插件目录。
- `pnpm exec pyright apps/aurora_editor/dev/query.py` 通过。
