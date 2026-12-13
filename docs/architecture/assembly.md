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

工具集合拥有成员实例，按显式工具列表和动态目录选择创建成员，在 prepare 返回前完成接线。重复工具 ID 合并一次，显式配置优先；exclude 作用于目录选择。创建或接线失败时逆序关闭已创建成员，错误返回宿主。

## 生命周期

宿主建立实例图并恢复业务快照后，依次推进 `config → prepare → start`：加载校验配置、创建资源、开放工作入口。每一阶段遵守实例的 `depends_on`。

关闭先停止接收，再推进 `stop → clean`，依赖者先结束任务，提供者随后释放资源，宿主最后落盘并关闭存储。运行期任务和借用关系各有明确拥有者，方便处理部分启动失败和正常关闭。

## 静态信息与运行信息

插件清单和发行目录可在不启动资源时读取。MCP 工具成员在连接和目录读取后出现，实际实例图随准备阶段补齐。配置保存后重启应用，当前装配在一次宿主运行内固定。

实现入口：[Host](../../packages/aurora_host/src/aurora_host/runtime.py)、[装配器](../../packages/aurora_host/src/aurora_host/assembly.py)、[工具集合](../../packages/aurora_tools/src/aurora_tools/collection.py)。
