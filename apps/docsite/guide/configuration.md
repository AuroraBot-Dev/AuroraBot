# 配置与数据目录

先选择需要的能力，再填写模型和外部服务参数。完整预设已经包含配套连接，适合作为首次配置的起点。

## 独立数据目录

安装助手默认使用 `build/onboarding`，正式 Bot 默认使用 `data`。每个目录由一个后端使用，历史和配置相互独立。

| 位置（相对数据目录） | 内容 |
| --- | --- |
| `config/host.toml` | 选择使用哪份完整装配 |
| `config/assembly.toml` | 选用的能力组合 |
| `config/org.aurora.model/profiles.toml` | 模型与凭证变量名 |
| `config/org.aurora.mcp/plugin.config.toml` | MCP 服务与工具选择 |
| `config/` 下其他 TOML | 已选能力的业务参数 |
| `framework/ctx.json` | 对话与业务快照 |
| `namespaces/` | 记忆、事件等能力数据 |
| `logs/` | 后端日志 |

初始化只补齐缺失文件，已有文件继续保留。更改配置后正常重启后端。已有 `bot.toml` 的个体可以[停机备份并迁移](./operations.md#备份和迁移单个-bot)，环境文件单独妥善保存。

## 选择产品预设

| 预设 | 已接入的能力 | 启动方式 |
| --- | --- | --- |
| `default` | 基础对话、MCP 工具与事件来源、世界视图、主动引导和本机 API | `aurora bot`，可连接 Panel 和 TUI |
| `simple` | 基础对话、ReAct 和空工具集合 | 通用 CLI，适合从最小接线开始 |

`aurora bot` 在数据目录缺少 `config/host.toml` 时初始化 `default`。两份预设都使用 `primary` 聊天模型。MCP 服务与世界来源按需配置。长期记忆、压缩和模型决策需要另外装配。

也可以在项目根目录先生成文件，这一步不会启动模型或外部服务。

```sh
uv run --locked python -m aurora_bot.preset data --preset default
uv run --locked python -m aurora_bot.preset build/simple --preset simple
```

使用 `simple` 时，在 `build/simple/config/org.aurora.model/profiles.toml` 填写[模型配置](./models.md)。将凭证放入进程环境后，下面的命令会调用模型。

```sh
uv run --locked aurora --data-dir build/simple org.aurora.bot:commands/run/submit "你好" --instance-id main
```

已有装配与预设不同时，初始化命令返回退出码 2，显示差异并在 `config/` 下保存 `assembly.default.toml` 或 `assembly.simple.toml`。现有选择保持不变。切换能力组合时建议用独立数据目录，避免用缺少相应插件的装配读取旧快照。

## 调整配置

日常修改集中在[模型](./models.md)、[工具](./tools.md)、[上下文](./context.md)和[记忆](./memory.md)。增加一项能力时，在装配文件里启用插件、声明实例并接好状态、资源与端口。仅新增参数文件不会启用能力。

在装配文件里看到 `states.output = "model_output"` 时，可到同一文件的 `[state_addresses]` 查找完整地址。修改该地址会影响所有引用它的实例。已有内联地址仍能使用，初始化会保留等价的已有装配。

TUI 可编辑后端明确开放的业务 TOML，详见[界面指南](./clients.md#编辑配置)。完整装配、环境文件和数据目录仍在本机管理。跨基线升级前保留备份，并按对应版本说明建立配置。

## 为不同 Agent 配置提示词

为每个 Agent 的默认阶段组件绑定独立的配置地址。例如 Alice 使用以下字段。

```toml
[instances.alice_defaults]
states.config = { key = "org.aurora.agent:state/react_defaults/config", scope = "instance", location = { config = "alice" } }
```

启动时会补齐 `config/instances/alice/org.aurora.agent/react_defaults.toml`。在这个文件里设置 `system_prompt`，重启后生效。Bob 使用 `config = "bob"` 时会得到独立文件。两者都用 `config = "alice"` 时共享配置。未指定分组的实例继续使用全局文件。

## 查看插件与装配关系

查看当前环境已安装的插件及其能力说明：

```sh
uv run --locked aurora plugin list
uv run --locked aurora plugin show aurora_agent.react
uv run --locked aurora plugin show aurora_agent.react --format json
```

默认输出按组件列出发起调用的槽、被调用的插头、提供和借用的资源以及状态角色。需要完整契约时加 `--format json`。

检查数据目录选择的装配文件：

```sh
uv run --locked aurora --data-dir build/onboarding assembly plan --format json
uv run --locked aurora --data-dir build/onboarding assembly plan --format mermaid
```

计划查询不启动模型、工具或后台来源。输出包含实例、状态地址、资源引用、连接与生命周期依赖。文本和 Mermaid 的调用箭头从发起调用的槽指向被调用的插头，工具集合先显示待展开的成员。缺少所选插件的安装目录时会报错。

需要查看启动后实际展开的工具成员和连接时，在后端停止后执行：

```sh
uv run --locked aurora --data-dir build/onboarding assembly graph --format json
```

该命令会正常启动所选宿主、导出实际图，然后关闭并落盘。它会连接配置中的外部服务、启动后台来源，需要独占数据目录；不能通过它查询另一个正在运行的后端。两个装配命令都支持 text、json、mermaid，默认输出 text。
