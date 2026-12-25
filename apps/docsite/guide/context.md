# 上下文与运行

一轮对话可能包含多次模型调用和工具操作。界面显示“已接纳”后，可以继续观察运行结果；任务完成要以最终回复和实际工具结果为准。

## 对话与输入预算

模型读取系统提示、当前工作材料、保留对话和可用工具。工具返回会随历史再次进入模型输入，较大的文件或命令输出会占用上下文。

已启用输入预算时，可在 `config/org.aurora.agent/input_budget.toml` 调整 `max_chars`。它按字符计量，与供应商 token 限额不同。超出预算时较早交流可暂时省略，历史仍保留；最新交流本身过大时需要减少工具输出、分页读取或开始更小的任务。

## 长任务与摘要

接入历史压缩后，对话过长时会生成续接摘要并保留最近往返，这会增加模型调用。摘要可能遗漏细节，重要结论可存入[长期记忆](./memory.md)，任务执行情况应核对原始结果。

需要调整压缩时，使用 `config/org.aurora.agent/compaction.toml` 中的 `summary_chars`、`tool_result_chars` 与 `timeout_seconds`。摘要失败时保留原有状态，可根据日志检查模型或预算。

## 笔记、证据与主动引导

接入工作笔记和动作证据后，可记录当前进展，并分页读取较大的工具结果。长期事实适合保存到记忆，当前任务步骤适合保留在工作笔记。

配置世界来源后，`default` 可以接收事件。为主动引导绑定决策模型和视图并启用决策配置后，Bot 会使用模型判断是否需要处理。接入自控组件后还可设置计划唤醒，到期向 Bot 提交输入，实际处理受当前运行状态影响。

`bot_finish` 结束当前运行；`bot_autonomy(paused=true)` 暂停自动引导，包括计划唤醒，直接交流仍可使用。恢复后按当前材料继续判断。

## 查看自主行为

在 Panel 当前 Bot / Agent 的「自主行为」只读入口，按来源或消息 / 记录 ID 查询，也可单独筛主动沉默。记录展示实际观察的事件、环境与笔记引用及省略，接续决定、投递回执、同运行工具、计划唤醒和成功记忆写入的 ID / 版本。仅 `choice = "observe"` 且 `disposition = "observed"` 表示主动沉默，本次明确不提交引导；忙碌、暂停和失败需分别核对。

已接纳后才能关联实际运行中的工具；同一运行可能处理多条输入，关联不证明单条事件导致了全部动作。轨迹不收正文和推理，没有 `memory_write` 不会因此自动生成长期记忆。每个 Agent 近期至多 64 条，随当前 Bot 的业务快照保留，较早记录可能被裁剪。

## 启用主动能力

下列路径相对所选 Bot 的数据目录。`default` 仍按配置来源原样转发，`simple` 不含世界与主动引导；查看轨迹不会替你启用决策、自控或记忆。

| 能力 | 配置与装配 |
| --- | --- |
| 世界来源 | `config/org.aurora.world/plugin.config.toml` 选择来源；MCP 来源还需 `config/org.aurora.mcp/plugin.config.toml` 配置服务。装配显式启用相应来源插件与资源 |
| 模型决策 | `config/org.aurora.bot/cadence.toml` 显式添加 `[decision]`；在 `config/org.aurora.model/profiles.toml` 配置决策 profile，并将 cadence 的 `choice` 绑定到 choice 组件的 `model`、`view` 绑定到世界视图组件的 `view` |
| 自控与计划 | 装配启用 `aurora_bot.self_control`，control 组件绑定 runtime 和 agent；cadence 借用 `control`，工具集合显式选择自控工具并绑定 `resources.tools.control` |
| 长期记忆 | 装配启用 `aurora_memory`，接入 store、embedding 与记忆工具；在 `config/org.aurora.model/profiles.toml` 配置 embedding profile。业务参数位于 `config/org.aurora.memory/plugin.config.toml`，详见[长期记忆](./memory.md) |

例如决策节律可从以下配置开始：

```toml
[decision]
active_seconds = 5.0
idle_seconds = 180.0
```

在 `config/host.toml` 的 `assembly_file` 所指装配中同步完成实例、资源和生命周期连接，仅新增参数文件不会启用能力。仓库的 [full.toml](https://github.com/AuroraBot-Dev/AuroraBot/blob/main/tests/fixtures/full.toml) 是完整接线参考夹具，其中 choice 组件显式选择 `decision` profile；它不是可选产品预设。首次切换原样转发与决策模式使用独立数据目录，不自动转换已有消费快照。保存配置后正常重启所选后端。

验收使用两个隔离 Bot、模拟来源和假模型，核对沉默与介入分流、计划到期动作、成功写入的记忆 ID / 版本及重启保留；具体步骤和回归命令见[自主行为验收](https://github.com/AuroraBot-Dev/AuroraBot/blob/main/docs/architecture/bot.md#自主行为验收)。配置真实模型后启用决策或记忆写入会调用相应模型服务。

## 取消、关闭和恢复

在 TUI 中按 Ctrl+X 取消当前运行，并等待清理结果。退出客户端后，后端仍继续运行；在后端终端按 Ctrl+C 正常关闭。

重新启动会读取历史和已保存状态，未完成任务显示为中断。先核实外部动作结果，再决定如何继续，尤其是文件修改、消息发送和其他有副作用的工具调用。
