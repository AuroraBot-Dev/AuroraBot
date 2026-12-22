# 提供 Aurora Editor 只读装配工作区

- 日期：2026-12-13
- 贡献者：Churk_Ben
- 关联 PR：[#116](https://github.com/AuroraBot-Dev/AuroraBot/pull/116)

## 行为变化

- [本地查询](../../apps/aurora_editor/dev/query.py)读取已安装插件目录，按选择生成静态计划。可切换正式预设、基础对话、安装助手及启动前指定的仓库内 TOML。装配无效时仍可浏览目录。
- `pnpm editor` 启动[独立工作区](../../docs/architecture/editor.md)。按插件名、标题或公共 ID 搜索声明，查看实例的角色说明、选项和绑定。在关系图与列表中双向查询资源、插槽调用、生命周期依赖、共享状态和待展开集合。切换装配清除旧计划和历史选择。

## 兼容性与迁移

- 复用现有宿主的静态查询接口，不改变插件入口、公共 ID、装配文件、配置或快照。查询不启动宿主或调用模型。
- 新增 pnpm 工作区应用，使用已有依赖版本。运行 `pnpm install --frozen-lockfile` 后使用本机开发服务，静态构建不含查询服务。仅展示声明和计划，不能保存或判断实际运行结果。

## 验证

- 执行 `uv run --no-sync --no-env-file python -I -B -X utf8 apps/aurora_editor/dev/query.py catalog`，查到 29 个插件。将末尾选择改为 `default`、`simple`、`onboarding` 分别获得 18、10、13 个实例。指定工作区外路径时拒绝解析，保留插件目录。
- `pnpm exec pyright apps/aurora_editor/dev/query.py` 通过。
- `pnpm install --offline --frozen-lockfile` 与 `pnpm --filter @aurorabot/editor build` 通过。运行 `pnpm editor` 后用 Playwright 和 Chromium 验证六个首期场景，含节律资源往返、推理优先级 0 和 10、三个模型输出角色、MCP 待展开规则及错误文件恢复。刷新保留端口，后退恢复范围与滚动位置。缺少同源请求标识的查询返回 403。
- 浏览前后三份装配的 SHA-256 及 `data` 下文件路径、大小和最后修改时间一致。
- `pnpm exec uv run --locked aurora check --full` 通过，墙钟 53.4 秒。Python 1223 项、Vitest 134 项、原生终端 6 项通过。CLI 启动时仍提示 `org.aurora.cli:configs/default` 的登记接收方缺席。检查未调用真实模型供应商。
