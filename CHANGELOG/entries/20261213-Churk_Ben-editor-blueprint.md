# 聚焦 Editor 蓝图并从核心生命周期浏览插槽

- 日期：2026-12-13
- 贡献者：Churk_Ben
- 关联 PR：[#116](https://github.com/AuroraBot-Dev/AuroraBot/pull/116)

## 行为变化

- [Editor](../../docs/architecture/editor.md) 在装配模式下常驻蓝图。左侧按发行包分组展示组件积木，拖入蓝图可创建实例。插件说明和清单按需打开，检查器分组展示角色和前置依赖，依赖可在底栏反查。
- 默认暗色，可切换浅色。底栏可折叠、拖动上边缘或用键盘调整高度。浏览器记住主题、底栏高度和展开状态。
- 插槽视图从 core 定义的五个生命周期阶段展开，保留实际槽实例、插头实例和优先级。可切换到实例插槽、检查待展开集合、从插头反查同槽调用。

## 兼容性与迁移

- 开发服务的静态查询增加生命周期 ID 列表。装配、插件、公共 ID 和快照无需迁移。插槽视图只读，展示计划中的连接，不能据此判断实际调用次数。草稿仍只保存在当前页面。

## 验证

- `pnpm --filter @aurorabot/editor build` 与 `pnpm exec pyright apps/aurora_editor/dev/query.py` 通过。
- `pnpm editor` 启动后用 Chromium 和 Playwright 验证主题及底栏偏好恢复、从插槽视图拖入第二个节律实例、接线与撤销、预设切换和插件说明。用 `tomllib` 比对下载副本，只有选中的三项发生变化。
- 正式预设五个阶段依次显示 7、9、4、5、7 条静态连接。验证 `main.infer` 同槽优先级 0 和 10、从解释插头反查、共享状态的三个角色与 MCP 集合待展开提示。
- `pnpm exec uv run --locked aurora check --full` 通过，墙钟 56.1 秒。Python 1223 项、Vitest 134 项和原生终端 6 项通过。CLI 仍提示 `org.aurora.cli:configs/default` 登记接收方缺席。
