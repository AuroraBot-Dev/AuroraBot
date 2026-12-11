# ADR-006：按实际模型身份管理记忆索引

状态：已采纳。整理日期：2026-12-01，据当前实现记录。

## 背景

不同模型的向量空间可能具有相同维数。仅比较 profile 名称或维数，无法识别检索已混用了不同空间。

## 决策

索引指纹包含实际模型的 adapter、model、provider、base_url，以及分块设置、embedding_id 与 index_version。模型资源提供明确的 ModelIdentity；profile 名称和凭证可独立更改。

指纹变化后通过 memory_reindex 显式重建，重建完整成功才提交新索引，原文和版本继续保留。供应商在同一身份下更新向量空间时，由使用者更新索引标记。

## 影响

索引可识别实际模型和端点变更，同时允许凭证轮换。更换向量模型需要一次有成本的重建；存储和模型之间共享身份协议。

依据：[模型资源](../../packages/aurora_model/src/aurora_model/resources.py)、[记忆存储](../../packages/aurora_memory/src/aurora_memory/store.py)、[2026-11-27 验收](../../CHANGELOG/legacy/CHANGELOG.md#修复记忆索引缺少实际模型身份)。
