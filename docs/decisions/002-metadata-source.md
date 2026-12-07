# ADR-002：公开定义以清单为唯一来源

状态：已采纳。整理日期：2026-12-01，据当前实现记录。

## 背景

运行登记、离线查询和客户端需要一致的公共 ID、组件角色与契约。多处手写会使声明和实际导出偏离。

## 决策

每个公开插件维护相邻的 `plugin.meta.toml`；发行版本、依赖和 entry point 工厂路径归 `pyproject.toml`。清单生成 `_meta.py` 与 `plugin.meta.json`，实现引用生成符号并导出真实端口。

契约通过纯数据导出或文件引用共享。core/CLI 直接提供宿主目录，静态目录读取无需初始化运行资源。

## 影响

构建可核对声明与生成物，查询可以脱离供应商 SDK。公开定义变更需重新生成并验证目录；行为和控制算法继续在组件实现中维护。

依据：[清单参考](../reference/plugin-manifest.md)、[元信息契约](../../tests/contract/test_plugin_metadata.py)、[分发验收](../../tests/e2e/test_metadata_distribution.py)。
