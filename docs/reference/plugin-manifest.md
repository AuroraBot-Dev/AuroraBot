# 插件清单

每个公开插件维护一份 `plugin.meta.toml`，使用 `schema_version = 2`。清单描述公开定义与组件角色，生成运行符号和发行静态目录，见 [ADR-002](../decisions/002-metadata-source.md)。

## 声明区域

| 区域 | 内容 |
| --- | --- |
| `plugins.<symbol>` | entry_point、展示说明、requires 和可选 provider |
| `host` | core/CLI 等宿主目录；与 plugins 二选一 |
| `definitions.<SYMBOL>` | id、kind、说明、register_to 和可选契约 |
| `contracts.<name>` | format 与 file/export，二者选一 |
| `dynamic.<SYMBOL>` | 动态定义的 id_root、kind 与登记目标 |
| `components.<name>` | 实例注入参数、端口、状态与资源角色 |

`entry_point` 引用 pyproject 中的 `aurora.plugins` 项，由该项提供工厂路径。`register_to` 使用 `{ local = "符号" }` 或 `{ id = "完整 ID" }`。契约文件相对清单目录；导出使用 `模块:函数`，返回纯数据。

一份插件清单只有一个 `plugins.<symbol>`。定义、动态定义和组件都归它所有，生成器在发行目录补齐各项的 `plugin`。已有清单可以保留同名字段。装配文件仍需为每个实例指定实际使用的插件。

没有依赖、端口或某类角色时可省略对应字段。发行目录保留 `requires`、`plugs` 和 `slots` 列表。读取状态和资源角色时，将缺省字段视为空列表，例如 `component.get("inputs", [])`。

## 组件角色

| 字段 | 用途 |
| --- | --- |
| `inject` | ctx、instance_id、states、options、registry、storage 等创建参数 |
| `plugs` / `slots` | 实例应导出的端口定义符号 |
| `states` / `optional_states` | 必需或可选状态角色 |
| `resources` | 本实例提供的资源名 |
| `inputs` / `optional_inputs` | 借用资源角色 |
| `resource_maps` | 一组具名资源引用 |
| `options` | 组件参数契约 |

配置文件和组件 `options` 可以引用同一个参数契约。配置需要填充默认值，而组件只需接收装配者显式填写的参数时，在组件引用的契约上声明 `omit_defaults = true`。

```toml
[contracts.model_options]
format = "json-schema"
export = "aurora_agent.parameters:model_call"
omit_defaults = true
```

生成器只移除这份契约顶层 `properties` 各字段的 `default`，保留嵌套字段、约束及其他契约。这样，省略 `streaming` 时组件收到空参数表，可以读取配置状态。显式传入 `streaming = false` 时该值会保留。

`ComponentFactory` 通过 create 创建实例、export 导出真实端口和资源、bind 接入借用资源。方法用 `@plug(生成 ID)` 标识，目标槽由装配指定。资源提供者负责生命周期，消费方按角色借用。

## 描述一次调用

从组件自身的视角写说明。槽的 `summary` 说明何时发起调用、返回后读取什么结果。插头的 `summary` 说明被调用时做什么、读写哪些状态。需要补充失败或取消语义时可使用 `description`。在 `definitions` 中声明 ID，在组件的 `slots` 和 `plugs` 中引用本清单符号。无需在清单填写对端或重复 Python 方法路径。

以 [ReAct](../../packages/aurora_agent/src/aurora_agent/plugins/react/plugin.meta.toml) 和[模型调用](../../packages/aurora_agent/src/aurora_agent/plugins/model/plugin.meta.toml)为例，`INFER` 是循环发起推理的槽，`EXECUTE` 是模型调用组件的入口。模型调用写入 `output`，解释响应的入口再读取对应状态并写入 `decision`。一个槽可以触发多个入口，具体顺序和共享地址由[装配](assembly-file.md)确定。

### 给角色写说明

`resources`、`inputs`、`optional_inputs`、`resource_maps`、`states` 和 `optional_states` 可使用名称列表或 TOML 表。每一类选一种写法。下例是模型调用组件的局部片段，表键就是装配引用的角色名。

```toml
[components.model_call.inputs]
chat = "借用聊天模型完成普通或流式请求"

[components.model_call.states]
input = "读取本次模型请求及可用工具定义"
output = "写入文本、工具调用、结束原因和执行状态"
```

资源提供方宜注明何时就绪、由谁关闭，借用方说明用途。状态角色可以写明读取、写入或清理时机。没有说明时仍可写 `inputs = ["chat"]`。角色表需放在所属组件的普通字段之后，含点的角色名需加引号。

生成器保留版本 2 目录中的角色名称列表，另外把表中的说明放入同一组件的 `role_descriptions`，例如 `role_descriptions.inputs.chat`。该字段由生成器产生。运行时代码只接收原有的角色名称，说明不参与绑定或准入。编写第三方目录消费者时应允许说明缺省。用本工作区的 `aurora-meta` 重新生成和构建，刷新安装后可用 `aurora plugin show aurora_agent.model` 查看结果。

## 绑定实例方法和资源

普通方法插头可以用 `ComponentFactory.from_methods`。例如 [world 来源组件](../../packages/aurora_world/src/aurora_world/sources.py)只列出一次生命周期方法。

```python
from aurora_core.components import ComponentFactory, bind_by_name

factory = ComponentFactory.from_methods(
    WorldSources,
    plugs=(WorldSources.prepare, WorldSources.start, WorldSources.stop, WorldSources.clean),
    resources=lambda instance: {"sources": instance},
    stop_accepting=WorldSources.stop_accepting,
    bind=bind_by_name,
)
```

插件登记时从显式列出的 `@plug` 方法读取 ID。实例创建后，工厂按方法名取得绑定方法，调用 `resources` 导出资源引用。`stop_accepting` 也使用同名实例方法。组件的资源角色与 `bind` 的关键字参数一致时，可以用 `bind_by_name`。绑定发生在所有实例创建之后。

如果方法使用别名、需要构造执行插头或导出插槽，直接用 `ComponentFactory` 和 `InstanceExport` 指定导出内容，见 [ReAct 组件](../../packages/aurora_agent/src/aurora_agent/react.py)。动态集合成员仍在准备阶段发布。两种工厂都由装配文件指定连接目标。

## 绑定配置与状态

清单分别声明配置 ID 和状态 ID。Python 端用 `ConfigSpec.targets(配置 ID)` 一次提供两项实现。文件加载与直接写入 ctx 共用同一份 schema，配置状态不进入业务快照。

```python
config = ConfigSpec(CONFIG_STATE, ConfigTemplate("aurora_world"), SOURCE_CONFIG)
targets = config.targets(CONFIGURATION)
```

完整用法见 [world 配置插件](../../packages/aurora_world/src/aurora_world/configuration.py)。同一插件的其他定义可以和这组实现合并。宿主直接绑定生成的定义时可以使用 `config.state_key()`，独立程序化登记继续使用 `config_entries`。

## 最小阅读示例

配置服务的三个文件展示完整链路：

1. [plugin.meta.toml](../../packages/aurora_config/src/aurora_config/plugin.meta.toml) 声明配置目录、LOAD 插头、编辑端点及 configuration 资源。
2. [service.py](../../packages/aurora_config/src/aurora_config/service.py) 用生成符号绑定实际方法与组件工厂。
3. [assembly.toml](../../packages/aurora_config/src/aurora_config/assembly.toml) 创建实例，将 LOAD 接到 core 的 config 生命周期槽。

这些文件作为可执行示例维护，文档只解释职责。修改后按[开发流程](../development/workflow.md)生成目录并运行元信息契约检查。
