# 装配与生命周期

宿主读取选定装配文件，将插件提供的组件变为实例图。装配说明结构，组件实现自己的行为。

## 建立实例图

1. `host.toml` 选择 `assembly_file`，宿主读取版本 2 装配，将角色引用的[具名状态地址](../reference/assembly-file.md#共享状态地址)展开为完整地址。
2. 登记明确启用的插件，检查其声明依赖。
3. 按组件工厂创建实例，绑定状态地址与借用资源。
4. 连接实际插头和插槽，记录实例、连接及集合成员。

`requires` 描述启用依赖，`register_to` 描述定义分类，`depends_on` 描述生命周期依赖，`connections` 描述执行连接。每种关系分别声明。字段说明见[装配文件](../reference/assembly-file.md)，选择依据见 [ADR-003](../decisions/003-explicit-assembly.md)。

## 资源与工具集合

资源由提供者创建和关闭。模型调用借用聊天模型；压缩与记忆借用各自模型资源；MCP 工具桥和世界桥可以借用同一客户端。

工具集合拥有成员实例，按显式工具列表和动态目录选择创建成员，在 prepare 返回前完成接线。重复工具 ID 合并一次，显式配置优先，exclude 作用于目录选择。

创建或接线失败时，集合逆序关闭已创建的成员，再向宿主抛出原始异常。若关闭也失败，集合将原始异常和关闭异常按顺序放入同一异常组。宿主执行 clean 时从关闭失败的成员继续，已关闭的成员不会再次关闭。

## 生命周期

宿主建立实例图并恢复业务快照后，依次推进 `config → prepare → start`：加载校验配置、创建资源、开放工作入口。各阶段的入口按实例的 `depends_on` 排序。

五个生命周期插槽都可以连接普通回调或执行插头。宿主为每个入口分配执行身份，子调用沿用同一运行身份。资源引用只提供对象，控制组件按自己的连接决定何时调用各个插头。

[完整预设](../../packages/aurora_bot/src/aurora_bot/presets/default.toml)、[基础对话](../../packages/aurora_bot/src/aurora_bot/presets/simple.toml)和 [onboarding](../../examples/onboarding/plugin.config.tomls/assembly.toml) 为每个阶段各接一个 Serial。查看入口的 `children` 即可按 `priority` 从小到大读出调用顺序。同级保持连接声明顺序。三个装配均不需要额外的 `depends_on` 排序。完整预设的调用如下。

| core 插槽 | 槽归属实例 | 入口插头实例 | 依次调用 |
| --- | --- | --- | --- |
| config | configure | configure | configuration → main → tools → defaults → mcp_clients → model_call → world_configuration |
| prepare | preparation | preparation | mcp_clients → mcp_catalog → chat → collection → runtime → records → view → cadence → sources |
| start | startup | startup | runtime → records → cadence → sources |
| stop | preparation | shutdown | sources → cadence → records → runtime → mcp_clients |
| clean | configure | cleanup | sources → cadence → records → runtime → collection → chat → mcp_clients |

宿主按生命周期连接设置超时，默认 10 秒。一个 Serial 入口内的所有子调用共用这段时间。关闭时先停止接收工作，等在途工作结束，再执行 stop 和 clean。全部清理完成后统一拆线，最后落盘并关闭存储。

### 失败与重试

- 槽归属决定宿主何时进入收尾。将 `config` 与 `clean` 归到同一实例，将 `prepare` 与 `stop` 归到同一实例。这样即使启动中途失败，宿主也已登记对应的收尾入口。
- 配对的两个槽各有唯一入口且都是 Serial 时，前一阶段中途失败或取消，配对的收尾序列只调用已经进入过的直接子实例，包括失败的实例。按子实例名匹配，无需正反序列长度相同。比如模型创建失败时会停止已准备的 MCP 客户端，跳过尚未准备的运行所有者。此时配置已成功，仍执行整个 clean 序列。
- stop 或 clean 的 Serial 入口执行失败，再次等待宿主停止时跳过已成功返回的直接子调用。进度按连接保存在当前宿主内，嵌套组件负责自己的部分失败处理。普通业务调用不共享这份进度。
- 既有逐实例接线仍可使用。自定义多个入口时，宿主按原有实例边界执行收尾，各入口自行负责部分启动时的资源检查。

## 静态信息与运行信息

插件清单和发行目录可在不启动资源时读取。MCP 工具成员在连接和目录读取后出现，实际实例图随准备阶段补齐。配置保存后重启应用，当前装配在一次宿主运行内固定。

实现入口：[Host](../../packages/aurora_host/src/aurora_host/runtime.py)、[装配器](../../packages/aurora_host/src/aurora_host/assembly.py)、[工具集合](../../packages/aurora_tools/src/aurora_tools/collection.py)。
