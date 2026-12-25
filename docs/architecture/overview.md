# 系统边界

Aurora 通过公共 ID、共享 ctx 和显式连接组合能力。插件提供定义和组件，宿主创建实例并连接端口；产品层组合执行、模型、工具与长期运行能力。

产品设计以 **Bot** 为独立运行个体。一个 Bot 可以使用多个 Agent 执行任务，拥有自己的世界、计划、行动和记忆。个体之间的逻辑边界及数据目录规划见 [Bot 个体与独立空间](bot.md)。

## 依赖方向

执行主线为 `bot → agent → tools → control → core`。agent 同时使用 core/model，host 仅依赖 core/config/control，按装配文件创建选定能力。

| 层 | 职责 |
| --- | --- |
| core | 身份、登记、ctx、连接、调用、生命周期和持久化机制 |
| config | 配置声明、校验、TOML 模板与加载 |
| control | 执行身份、状态绑定及 Serial、Branch、While、Parallel |
| tools | 工具契约、执行器和静态 / 动态集合 |
| model / MCP | 模型协议与资源；MCP 客户端及工具、世界桥 |
| agent | ReAct、模型调用、默认阶段、输入预算、压缩和运行调度 |
| world / memory | 世界来源与记录；长期记忆及可选压缩归档 |
| host | 实例创建、状态与资源绑定、连接和生命周期编排 |
| bot | 运行入口、交流、命令、笔记、动作证据、自身控制、世界视图、节律 |
| CLI / API / 客户端 | 命令、HTTP/WS 传输、共享连接与界面 |

## 安装与启用

发行包决定依赖和可安装性，插件决定可选能力和公开定义，组件实例决定运行对象。模型 SDK、配置桥、MCP 世界桥等按 extra 安装；装配文件再选择插件和实例。

已有两个 Bot 可分别通过 `pnpm bot --bot <bot_id> --port <端口> --token-env <令牌环境变量名>` 启动，再运行 `pnpm panel`，在连接管理中逐个添加 API 地址和对应令牌。目录选择、浏览器来源及凭证边界见 [Panel 启用步骤](panel.md#分别启动两个已有-bot)。

基础 control 可以独立执行；tools 可用于模型之外的工具调用；基础 agent 可以在没有 Bot、CLI/API 和供应商 SDK 的环境使用。拆包依据与安装验收见 [ADR-001](../decisions/001-package-boundaries.md)。

## 主要关系

- 执行端口传递控制：ReAct 调用阶段槽，模型调用与工具执行器提供插头。
- 状态绑定传递地址：消息和运行状态由产品分配，执行组件按角色访问。
- 资源绑定传递对象：模型、数据库、MCP 客户端由提供者创建，消费者借用。
- 传输层开放选定操作：TUI 和 Panel 共用客户端语义，后端拥有运行与持久状态。[Panel](panel.md)按地址显式连接多个独立宿主，以 Bot 身份区分同名 Agent；切换只改变当前观察和操作目标。

继续阅读[装配与生命周期](assembly.md)、[执行与状态](execution.md)及[上下文与记忆](context.md)。
