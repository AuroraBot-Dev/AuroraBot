# 修正贡献指南、客户端命令和协作模板

- 日期：2026-12-25
- 贡献者：Churk_Ben
- 关联 PR：[main #137](https://github.com/AuroraBot-Dev/AuroraBot/pull/137)、[dev #138](https://github.com/AuroraBot-Dev/AuroraBot/pull/138)、[nightly #139](https://github.com/AuroraBot-Dev/AuroraBot/pull/139)

## 行为变化

- 中、英、日三语贡献指南指向安装助手生成的 `build/onboarding/config/org.aurora.model/profiles.toml`，补全执行依赖链，分别说明模型和 MCP 的接入包。
- 客户端指南区分发行包 `aurora-cli` 与命令 `aurora`。功能建议模板更新模块分类，PR 模板提醒界面变更附上使用演示数据的截图或稳定图片链接。

## 兼容性与迁移

- 仅修正文档和协作模板。命令、配置路径、公共 ID、依赖和快照均无变更，无需迁移。

## 验证

- 对照安装助手模板和 `aurora-cli` 的 `pyproject.toml` 核对配置路径、命令入口及可选依赖；Markdown 本地链接检查、`git diff --check` 和 `pnpm exec prettier --check .github/ISSUE_TEMPLATE/feature.yml` 通过。
- `pnpm --filter @aurorabot/docsite typecheck` 和 `pnpm --filter @aurorabot/docsite build` 通过，构建使用 `DOCS_BASE=/AuroraBot/`。
- 三个分支的勘误补丁经 `git patch-id --stable` 核对一致。dev 和 nightly 的 `aurora ci docs` 均检查了 6 份 Markdown，全部通过。
