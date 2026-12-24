# 项目文档

使用说明见[文档站](../apps/docsite/index.md)，首次运行见[启动指南](../examples/START.md)。本目录面向维护者：架构说明当前关系，决策记录解释选择依据，参考文档给出查询和扩展入口。

## 架构

| 文档                                       | 回答的问题                                               |
| ------------------------------------------ | -------------------------------------------------------- |
| [系统边界](architecture/overview.md)       | 各层负责什么，依赖如何组织                               |
| [Bot 个体与独立空间](architecture/bot.md)  | Bot 与 Agent 如何区分，已有目录管理与运行隔离的实现边界  |
| [装配与生命周期](architecture/assembly.md) | 实例、状态和资源怎样连接与释放                           |
| [执行与状态](architecture/execution.md)    | 输入如何变成一次运行，如何取消和恢复                     |
| [Panel 运行工作台](architecture/panel.md)  | 两个独立后端如何同页添加和切换，凭证、草稿和重连如何隔离 |
| [上下文与记忆](architecture/context.md)    | 模型输入、证据、压缩和长期记忆怎样协作                   |

## 决策记录

以下记录从已实现行为中整理，每篇只保留一个决策的背景、约定和代价。改变决策时新增记录，并在原记录标注替代关系。

| 记录                                            | 决策                         |
| ----------------------------------------------- | ---------------------------- |
| [ADR-001](decisions/001-package-boundaries.md)  | 按独立安装与复用价值划分包   |
| [ADR-002](decisions/002-metadata-source.md)     | 以清单作为公开定义的唯一来源 |
| [ADR-003](decisions/003-explicit-assembly.md)   | 由宿主文件显式选择实例和连接 |
| [ADR-004](decisions/004-configuration-state.md) | 分离文件配置、业务状态与凭证 |
| [ADR-005](decisions/005-run-ownership.md)       | 由单一所有者管理运行和恢复   |
| [ADR-006](decisions/006-memory-identity.md)     | 按实际模型身份管理记忆索引   |

## 开发参考

- [以 Bot 为中心的开发路线](architecture/bot.md#开发路线)列出建议阶段和双 Bot 隔离验收场景。
- [Aurora Editor](architecture/editor.md)从「我的 Bots」新建或选择 Bot，编辑工作流程、资产和提示词，预览并保存装配。独立开发入口可下载装配副本。
- [插件清单](reference/plugin-manifest.md)：声明区域、组件角色与真实示例。
- [装配文件](reference/assembly-file.md)：版本 2 字段、绑定和连接。
- [配置模板与表单](reference/configuration-forms.md)：从插件模板提供配置标题、字段说明和控件提示。
- [公共 ID 查询](reference/public-ids.md)：身份规则、静态目录与运行定义；完整条目从清单查询。
- [开发与验证](development/workflow.md)：检查、生成、分发和发布。
- [代码可读性审阅](development/code-review.md)沿调用链分析附件回执、测试夹具、装配和调度。
- [维护文档站](development/docsite.md)：VitePress 构建、内容边界和复用来源。
- [变更与验收](../CHANGELOG/INDEX.md)：按独立变更保存结果与验证证据，并提供版本汇总约定。

## 历史与待定项

[配置、插件自描述与装配接线](architecture/configuration-and-wiring.md)记录三种 TOML 的职责、运行时检查边界和待验证的设计选择。

[插件能力盘点](archive/2026-11-27/plugin-capability-boundaries.md)和[新基线实施计划](archive/2026-11-27/plugin-new-baseline-plan.md)保留迁移依据。W01–W10 的实现与验收已收口，完成记录见[变更记录](../CHANGELOG/legacy/CHANGELOG.md)；历史正文中的拟议接口以当前查询参考为准。[更早资料](archive/2026-11-09/)保留当时语境。

独立 harness 和热装配仍属规划。命令行插件和装配查询见[公共 ID 查询](reference/public-ids.md)。

## 维护边界

文档站解释用户目标、配置和可观察行为，仅在使用方式改变时更新；项目文档解释职责、契约和决策，在相应边界改变时更新。源码路径、字段全集与生成目录集中在参考文档中，内部实现调整留在代码及测试。新增内容先选择所属主题，避免再建立一份综合设计或过程记录。
