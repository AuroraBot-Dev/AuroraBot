# 版本 2 装配文件

`config/host.toml` 的 `assembly_file` 指向完整装配文件，相对路径以 config 目录为起点。宿主读取以下结构：

| 字段 | 含义 |
| --- | --- |
| `schema_version` | 固定为 2 |
| `plugins` | 明确启用的插件名称 |
| `instances.<name>.plugin/component` | 组件来源与实例名 |
| `options` | 该实例的静态参数，按组件契约解释 |
| `state_addresses.<name>` | 顶层声明的具名状态地址，包含 key、scope 和可选 location |
| `states.<role>` | 完整地址或 `state_addresses` 中的名称，作用域为 instance 或 run |
| `resources.<role>` | `{ instance, export }`；resource_maps 可使用具名映射 |
| `depends_on` | 生命周期前置实例 |
| `connections` | 插头与插槽各自的 instance/id，以及 priority |
| `collection_connections` | 工具集合展开后的执行成员目标槽 |

run 作用域由执行身份定位；资源引用按实例与导出名查找。依赖顺序和执行连接分别声明。

## 选择起点

通过 `uv run --locked python -m aurora_bot.preset DATA --preset simple` 初始化[基础对话](../../packages/aurora_bot/src/aurora_bot/presets/simple.toml)，将 `simple` 换成 `default` 可初始化[正式 Bot](../../packages/aurora_bot/src/aurora_bot/presets/default.toml)。命令只补齐缺失文件。已有装配与预设不同会输出差异、另存候选并返回 2。已有候选内容冲突时保留原文件并报错。

旧版的 `default` 对应当前 `simple`，原 `aurora bot` 的启动组合对应当前 `default`。已复制到数据目录的版本 2 文件可以继续使用。升级时检查脚本是否直接引用了包内的旧预设路径。切换插件组合建议使用独立数据目录，以免已有快照包含未登记的状态。

## 共享状态地址

以下片段展示模型响应怎样传给响应解释和运行管理组件。三个角色引用同一个局部名称，各实例的其他字段见 [simple 预设](../../packages/aurora_bot/src/aurora_bot/presets/simple.toml)。

```toml
[state_addresses]
model_output = { key = "org.aurora.bot:state/react_work", scope = "run", location = { instance_id = "main", part = "model_output" } }

[instances.model_call]
states.output = "model_output"

[instances.defaults]
states.model_output = "model_output"

[instances.runtime]
states.model_output = "model_output"
```

名称只在当前文件内有效，表中每项直接给出完整地址。字符串按名称精确查找，缺失时错误会指出实例、角色和名称。宿主不会按角色同名自动共享。`scope = "run"` 仍按执行身份隔离，`scope = "instance"` 可跨轮次使用。

现有内联地址可继续使用。迁移时把相同的地址提取到表中，逐个替换需要共享的角色即可。`assembly plan --format json` 展示展开后的完整地址，可用于核对迁移。初始化也按展开后的计划比较，等价的写法不会生成候选。使用具名地址前需要更新宿主，旧版宿主无法读取该字段。

## 实例级配置绑定

内建组件的配置角色使用 `scope = "instance"`。插件用 `binding.get(ctx)` 读取固定地址，在配置和准备阶段都无需创建执行请求。按运行隔离的状态仍用 `binding.get(ctx, request)` 读取，由实际请求提供 `run_id`。

两个 Agent 可以共用聊天模型，同时分别指定默认阶段的提示词。下面只列出配置角色，其他角色与调用连接仍由完整装配提供。

```toml
[instances.alice_defaults]
states.config = { key = "org.aurora.agent:state/react_defaults/config", scope = "instance", location = { config = "alice" } }

[instances.bob_defaults]
states.config = { key = "org.aurora.agent:state/react_defaults/config", scope = "instance", location = { config = "bob" } }
```

配置服务读取全局配置，并按实际绑定的地址加载以下文件。

- `config/instances/alice/org.aurora.agent/react_defaults.toml`
- `config/instances/bob/org.aurora.agent/react_defaults.toml`

每个文件从同一份发行模板独立初始化，只补缺失文件。具名文件使用自己的全部参数，不逐字段继承全局文件。要共享配置，两个角色可以引用同一个具名状态地址。省略 location 时使用全局文件。实例组名与 Agent 实例名没有隐式关联。

只有登记为配置的状态、`scope = "instance"` 且 location 仅含 `config` 时才会加载分组文件。组名为单个公共 ID 路径段，例如 `writer_1`。宿主只传递装配已引用的地址，未被使用的具名地址或磁盘目录不会触发加载。关联校验读取同组配置，其他声明沿用全局值。所有配置仍在 config 阶段一次性注入非持久状态。

## 连接示例

两份预设都使用下面的推理接线。每个端点由实例名和完整公共 ID 共同定位。

```toml
[[connections]]
slot = { instance = "main", id = "org.aurora.agent:react/infer" }
plug = { instance = "model_call", id = "org.aurora.agent:handlers/model_call/execute" }
priority = 0

[[connections]]
slot = { instance = "main", id = "org.aurora.agent:react/infer" }
plug = { instance = "defaults", id = "org.aurora.agent:handlers/react/interpret_response/execute" }
priority = 10
```

`main` 调用 `infer` 时，先由 `model_call` 请求聊天模型，再由 `defaults` 解释响应。沿着 `model_call.resources.chat` 可查到模型来自 `chat` 实例导出的 `model`。对照 `model_call.states.output` 和 `defaults.states.model_output`，两者角色名不同，但在同一次执行中读写同一结果地址。

## 工具集合

集合按 tools 显式列表及目录 include/exclude 选择成员。相同 ID 合并，显式配置保留，排列先显式列表再目录新增成员。成员名称和 owner 由集合 options 决定，prepare 阶段展开成员并按 collection_connections 接线。

工具集合的成员使用[调用帧](../architecture/execution.md#通过插槽传参和取回结果)传递完整的 `call` 和 JSON 返回值。迁移旧装配时删除集合的 `options.location_field`、`states.input` 和 `states.output`，手工装配记忆工具时也删除后两项。保留工具执行器的批次输入、输出与当前动作状态。

自定义 `ToolFactory` 删除 `input_state` 和 `output_state` 形参。使用 `ExecutionPlug.from_function` 导出带 `@plug` 的工具函数，接收关键字参数 `call` 并返回 JSON 值，或启用 `use_frame=True` 直接读写调用帧。

## 只接入 MCP 工具

从 `simple` 出发，对照 `default` 修改一份装配。需要安装 Bot 的 `mcp` 可选依赖。

1. 在 `plugins` 里加入 `aurora_mcp` 和 `aurora_mcp.tools`。
2. 复制 `mcp_clients` 与 `mcp_catalog` 两个实例。目录借用客户端，客户端通过配置阶段加载服务声明。
3. 用 `default` 的 `chat` 和 `collection` 实例替换对应实例。保留工具筛选规则和客户端资源引用。
4. 复制插头实例为 `mcp_clients` 或 `mcp_catalog` 的五条子连接，保留原优先级。检查[生命周期顺序](../architecture/assembly.md#生命周期)，`preparation` 应先调用客户端和目录，再创建模型与工具集合。`shutdown` 和 `cleanup` 最后调用客户端。已有的 `collection_connections` 保留一份。
5. 在 `config/org.aurora.mcp/plugin.config.toml` 配置服务。可用 `assembly plan` 检查静态接线，实际工具在准备阶段产生。

[工具桥回归夹具](../../tests/fixtures/mcp_tools_roundtrip.py)使用这个组合，独立验证工具发现和执行。整个过程无需启用世界来源、主动调度或 API。

## 查询依据

使用 `aurora --assembly-file PATH assembly plan --format json` 读取静态计划；使用 `aurora --data-dir DATA assembly graph --format mermaid` 正常启动后导出实际图并关闭。资源、成员与生命周期边的含义见[查询参考](public-ids.md)。

[装配 schema 与解析器](../../packages/aurora_host/src/aurora_host/assembly.py)定义完整字段约束；[发行预设](../../packages/aurora_bot/src/aurora_bot/presets/)提供可运行组合；[产品预设回归](../../tests/e2e/test_product_presets.py)验证初始化、资源就绪与关闭。架构关系见[装配与生命周期](../architecture/assembly.md)。
