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
uv run --locked aurora plugin list
uv run --locked aurora plugin show aurora_agent.react
uv run --locked aurora plugin show aurora_agent.react --format json
uv run --locked aurora-meta catalog aurora-agent
```

`plugin list/show` 只读取已安装发行包中的静态目录，不导入能力插件、启动模型或 MCP，也不需要供应商 SDK。两者支持 text/json。show 默认按组件展示发起调用的槽、被调用的插头、资源供需和状态角色，同时列出登记关系、其他公开定义及动态定义范围。用 `--format json` 读取完整发行信息、可选依赖、契约正文和[角色说明](plugin-manifest.md#给角色写说明)。没有静态目录的第三方插件不会出现在列表中，指定缺失或歧义名称会报错。

entry point 分组为 `aurora.plugins`，名称与 `Plugin.name` 一致。core/CLI 使用宿主目录；查看整个发行包（含宿主目录）可用开发工具 `aurora-meta catalog`。

## 查询装配计划与实际图

全局选项放在命令前；使用 `--assembly-file PATH`，或通过 `--data-dir` 下的 config/host.toml 选择文件：

```sh
uv run --locked aurora --data-dir build/onboarding assembly plan --format json
uv run --locked aurora --assembly-file build/onboarding/config/assembly.toml assembly plan --format mermaid
uv run --locked aurora --data-dir build/onboarding assembly graph --format json
```

两个命令均支持 text（默认）、json、mermaid。plan 读取文件与静态目录，显示实例参数、状态地址、资源引用、端口、生命周期依赖、静态连接和标为 pending 的集合规则。它不创建数据目录、不加载能力实现，也不验证运行资源是否可连接；不是一次成功启动的证明。

graph 使用当前命令创建的宿主，完成恢复、config、prepare、start 后导出实际实例、端口连接、动态成员和资源拥有者，再正常停止、关闭和落盘。它需要独占数据目录及所选插件的运行依赖，会按配置启动 MCP、模型资源和后台来源；启动失败时直接报错，不输出静态计划代替实际图。它不连接另一个已运行的后端，`--connect` 仍只支持 ctx 命令。

图中的 resources 按 `{ instance, export }` 标出资源提供方，exports 列出实例实际导出的资源名；不序列化资源对象、运行凭证或业务状态值。JSON 保留完整结构，Mermaid 用实线展示执行、资源、生命周期及成员关系；计划中的集合边标明待展开。Python 使用 `Host.graph` 读取同一运行记录，`aurora_host.inspection.describe_graph` 可生成纯数据快照。

文本和 Mermaid 中的调用箭头从槽实例指向被调用的插头实例。计划中的集合调用先指向待展开的集合，实际图中指向具体成员。资源从提供方指向借用方，生命周期从前置实例指向依赖者，成员关系从集合指向成员。JSON 连接继续使用 `slot`、`plug` 和 `priority`。图表示接线，运行时是否触发由调用方决定。

## 查询选定运行定义

```sh
uv run --locked aurora --data-dir build/onboarding id list
```

该命令登记所选插件，要求安装其运行依赖，但不执行 prepare/start。MCP 动态工具在读取服务目录后出现，ID 使用 `org.aurora.mcp:tools/<本地工具名>`；需要查看动态成员时使用实际图。

CLI 本地查询无需 API/aiohttp。单独安装 CLI 后，使用 serve 或远程 ctx 需要安装 `aurora-cli[api]`；统一安装包已包含 API。

## 修改与对账

修改所属 `plugin.meta.toml`，运行 `aurora-meta generate` 和 `aurora-meta generate --check`。生成与安装验收见[开发指南](../development/workflow.md)。更改公开 ID 同时检查装配、配置引用、客户端和快照影响，数据处理方式写入变更说明。

迁移前定义与去向保存在[能力盘点](../archive/2026-11-27/plugin-capability-boundaries.md)及[回归基线](../../tests/fixtures/metadata/baseline_ids.json)。
