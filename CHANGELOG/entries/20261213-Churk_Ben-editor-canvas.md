# 支持 Editor 装配草稿和资源接线

- 日期：2026-12-13
- 贡献者：Churk_Ben
- 关联 PR：[#116](https://github.com/AuroraBot-Dev/AuroraBot/pull/116)

## 行为变化

- [Editor](../../docs/architecture/editor.md) 默认打开正式预设的节律局部画布。可移动节点、拖入已启用插件的组件、改接单个资源输入、修改标量选项和撤销重做。检查器、关系视图和诊断跟随草稿。
- 允许保留未接完的实例。预览从源文件生成 TOML，先核对文件指纹，保留具名状态地址，重新解析后可下载副本。开发服务不写入源文件。

## 兼容性与迁移

- 前端使用 `@xyflow/vue` 2.1.0，安装包标注 MIT。运行 `pnpm install --frozen-lockfile` 更新工作区依赖。公共 ID、插件契约、装配格式和快照无需迁移。
- 页面内的草稿可包含缺失输入或类型不匹配的资源。静态查询不启动宿主。资源映射、状态、生命周期和执行连接继续以查看为主。

## 验证

- `pnpm install --offline --frozen-lockfile`、`pnpm --filter @aurorabot/editor build`、`pnpm exec pyright apps/aurora_editor/dev/query.py` 通过。
- `pnpm editor` 启动后用 Chromium 和 Playwright 验证拉线、Delete 断开、撤销重做、添加并绑定第二个节律实例、切换预设前取消与放弃草稿。下载副本后用 `tomllib` 比对三处编辑与原装配的其他字段，结果一致。临时文件变更后旧指纹预览被拒绝。
- `pnpm exec uv run --locked aurora check --full` 通过，墙钟 55.4 秒。Python 1223 项、Vitest 134 项和原生终端 6 项通过。CLI 仍提示 `org.aurora.cli:configs/default` 登记接收方缺席。
