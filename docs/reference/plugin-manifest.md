# 插件清单

每个公开插件维护一份 `plugin.meta.toml`，使用 `schema_version = 2`。清单描述公开定义与组件角色，生成运行符号和发行静态目录，见 [ADR-002](../decisions/002-metadata-source.md)。

## 声明区域

| 区域 | 内容 |
| --- | --- |
| `plugins.<symbol>` | entry_point、展示说明、requires 和可选 provider |
| `host` | core/CLI 等宿主目录；与 plugins 二选一 |
| `definitions.<SYMBOL>` | id、kind、所属 plugin、说明、register_to 和可选契约 |
| `contracts.<name>` | format 与 file/export，二者选一 |
| `dynamic.<SYMBOL>` | 动态定义的 id_root、kind、plugin 与登记目标 |
| `components.<name>` | 实例注入参数、端口、状态与资源角色 |

`entry_point` 引用 pyproject 中的 `aurora.plugins` 项，由该项提供工厂路径。`register_to` 使用 `{ local = "符号" }` 或 `{ id = "完整 ID" }`。契约文件相对清单目录；导出使用 `模块:函数`，返回纯数据。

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

`ComponentFactory` 通过 create 创建实例、export 导出真实端口和资源、bind 接入借用资源。方法用 `@plug(生成 ID)` 标识，目标槽由装配指定。资源提供者负责生命周期，消费方按角色借用。

## 最小阅读示例

配置服务的三个文件展示完整链路：

1. [plugin.meta.toml](../../packages/aurora_config/src/aurora_config/plugin.meta.toml) 声明配置目录、LOAD 插头、编辑端点及 configuration 资源。
2. [service.py](../../packages/aurora_config/src/aurora_config/service.py) 用生成符号绑定实际方法与组件工厂。
3. [assembly.toml](../../packages/aurora_config/src/aurora_config/assembly.toml) 创建实例，将 LOAD 接到 core 的 config 生命周期槽。

这些文件作为可执行示例维护，文档只解释职责。修改后按[开发流程](../development/workflow.md)生成目录并运行元信息契约检查。
