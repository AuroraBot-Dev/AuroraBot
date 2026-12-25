# 在 CI 中验证 Editor 和 Landing 构建

- 日期：2026-12-25
- 贡献者：Churk_Ben
- 关联 PR：[#141](https://github.com/AuroraBot-Dev/AuroraBot/pull/141)

## 行为变化

- 前端检查和常规全量检查分别运行 Editor、Landing 的包内 `build`。两个步骤独立显示失败位置，包名未匹配也会失败。全量检查只在 Python 3.12 作业中构建一次。
- 两个应用的构建结果没有下游消费方，CI 不上传或部署。复现命令见[CI 与发布](../../docs/development/workflow.md#ci-与发布)。

## 兼容性与迁移

- 纯说明、纯 Python 和 Release 固定提交验证沿用原有范围。`aurora check` 快慢档、Panel 和 wheel 产物保持不变。无依赖、配置或数据迁移。

## 验证

- 本地运行 `pnpm --filter @aurorabot/editor --fail-if-no-match build` 和 `pnpm --filter @aurorabot/landing --fail-if-no-match build`，分别追加 `--outDir` 指向独立目录，均生成 `index.html`。使用不存在的包名验证返回非零。
- `uv run --locked pytest packages/aurora_cli/tests/unit/test_ci.py -q` 通过 18 项。核对 Editor 和 Landing 的 Vue 文件均归入前端范围，纯文档和纯 Python 分别归入对应范围。
- `pnpm exec prettier --check .github/workflows/ci.yml`、`pnpm exec eslint --no-ignore .github/workflows/ci.yml --max-warnings 0`、`aurora ci docs` 和 `git diff --check` 通过。
