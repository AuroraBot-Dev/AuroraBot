# 公共 ID 与目录查询

完整定义由插件清单和生成目录维护。本文保留命名规则与查询入口，避免手写一份随实现漂移的全量 ID 表。

## 身份规则

ID 格式为 `<namespace>:<domain>/<local_path>`，例如 `org.aurora.agent:react/infer`。namespace 归拥有该定义的能力包；实例名、run_id 与 execution_id 分别表示实例和执行身份。

| 能力 | 命名空间 |
| --- | --- |
| 微内核、配置、控制 | `org.aurora.core`、`org.aurora.config`、`org.aurora.control` |
| 执行、工具、模型 | `org.aurora.agent`、`org.aurora.tools`、`org.aurora.model` |
| MCP、世界、记忆 | `org.aurora.mcp`、`org.aurora.world`、`org.aurora.memory` |
| 产品与传输 | `org.aurora.bot`、`org.aurora.cli`、`org.aurora.api` |

产品分配的消息、工作和运行地址归产品，通过角色绑定供执行组件使用。ctx 地址由状态 ID 与完整 location 共同确定；namespace 用于归属组织。

## 查询静态目录

在已安装工作区或发行包的环境中执行：

```sh
uv run --locked aurora-meta catalog aurora-agent
uv run --locked aurora-meta catalog aurora-bot
```

目录包含插件、定义、组件角色与端口，只读取发行数据。entry point 分组为 `aurora.plugins`，名称与 `Plugin.name` 一致。core/CLI 使用宿主目录。

## 查询选定运行定义

先按[首次启动](../../examples/START.md)初始化助手，再执行：

```sh
uv run --locked aurora --data-dir build/onboarding id list
```

该命令登记所选插件，要求安装其运行依赖，但不执行 prepare/start。MCP 动态工具在读取服务目录后出现，ID 使用 `org.aurora.mcp:tools/<本地工具名>`。Python `Host.graph` 可读取实际实例与连接。

独立 CLI 插件目录、装配计划和实际图命令仍在历史计划中，当前使用上述查询入口。

## 修改与对账

修改所属 `plugin.meta.toml`，运行 `aurora-meta generate` 和 `aurora-meta generate --check`。生成与安装验收见[开发指南](../development/workflow.md)。更改公开 ID 同时检查装配、配置引用、客户端和快照影响，数据处理方式写入变更说明。

迁移前定义与去向保存在[能力盘点](../archive/2026-11-27/plugin-capability-boundaries.md)及[回归基线](../../tests/fixtures/metadata/baseline_ids.json)。
