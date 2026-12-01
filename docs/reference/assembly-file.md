# 版本 2 装配文件

`config/host.toml` 的 `assembly_file` 指向完整装配文件，相对路径以 config 目录为起点。宿主读取以下结构：

| 字段 | 含义 |
| --- | --- |
| `schema_version` | 固定为 2 |
| `plugins` | 明确启用的插件名称 |
| `instances.<name>.plugin/component` | 组件来源与实例名 |
| `options` | 该实例的静态参数，按组件契约解释 |
| `states.<role>` | key、scope（instance/run）及可选 location |
| `resources.<role>` | `{ instance, export }`；resource_maps 可使用具名映射 |
| `depends_on` | 生命周期前置实例 |
| `connections` | 插头与插槽各自的 instance/id，以及 priority |
| `collection_connections` | 工具集合展开后的执行成员目标槽 |

run 作用域由执行身份定位；资源引用按实例与导出名查找。依赖顺序和执行连接分别声明。

## 连接示例

以下是 [default 完整预设](../../packages/aurora_bot/src/aurora_bot/presets/default.toml)的局部片段：

```toml
[[connections]]
plug = { instance = "model_call", id = "org.aurora.agent:handlers/model_call/execute" }
slot = { instance = "main", id = "org.aurora.agent:react/infer" }
priority = 0
```

ReAct 的 main 实例调用 infer 槽时执行 model_call。请求与结果使用相应状态绑定，聊天模型由 resource 引用提供。完整文件还需包含这些实例、资源和生命周期连接。

## 工具集合

集合按 tools 显式列表及目录 include/exclude 选择成员。相同 ID 合并，显式配置保留，排列先显式列表再目录新增成员。成员名称、状态位置和 owner 由集合 options 决定，prepare 阶段展开成员并按 collection_connections 接线。

## 查询依据

使用 `aurora --assembly-file PATH assembly plan --format json` 读取静态计划；使用 `aurora --data-dir DATA assembly graph --format mermaid` 正常启动后导出实际图并关闭。资源、成员与生命周期边的含义见[查询参考](public-ids.md)。

[装配 schema 与解析器](../../packages/aurora_host/src/aurora_host/assembly.py)定义完整字段约束；[发行预设](../../packages/aurora_bot/src/aurora_bot/presets/)提供可运行组合；[产品预设回归](../../tests/e2e/test_product_presets.py)验证初始化、资源就绪与关闭。架构关系见[装配与生命周期](../architecture/assembly.md)。
