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

初始化只补齐缺失文件，已有文件继续保留。更改配置后正常重启后端。备份时先停止后端，再保存整个数据目录；环境文件单独妥善保存。

## 选择完整预设

| 预设 | 适合的用途 |
| --- | --- |
| default | 基础交流，工具集合为空 |
| mcp | 交流与 MCP 工具 |
| world | 交流与世界事件视图 |
| mcp-world | MCP 工具与事件来源 |
| bot | MCP、世界事件、主动引导与界面连接 |
| memory | 基础交流、记忆、输入预算与历史压缩 |
| full | Bot 加笔记、动作证据、计划唤醒、记忆与压缩 |

首次使用可让安装助手根据目标生成配置。正式 `aurora bot` 在数据目录尚未初始化时生成 bot 预设；外部服务仍需填写。memory 需要向量模型，full 还需配置决策模型。

需要直接初始化 MCP 组合时，在根目录执行：

```sh
uv run --locked python -m aurora_bot.mcp_preset data --api
```

需要 MCP 事件来源时加 `--world`。已有装配不同时，命令返回退出码 2 并提供候选文件。审阅后在 `host.toml` 中选择需要的文件：

```toml
assembly_file = "assembly.toml"
```

## 调整配置

日常修改集中在[模型](./models.md)、[工具](./tools.md)、[上下文](./context.md)和[记忆](./memory.md)。增加一项能力需要选择包含它的组合；仅新增参数文件不会启用能力。

TUI 可编辑后端明确开放的业务 TOML，详见[界面指南](./clients.md#编辑配置)。完整装配、环境文件和数据目录仍在本机管理。跨基线升级前保留备份，并按对应版本说明建立配置。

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
