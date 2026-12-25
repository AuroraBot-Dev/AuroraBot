# 维护文档站

`apps/docsite` 使用锁定的 VitePress `2.0.0-alpha.21`，属于根 pnpm workspace。2.x 当前为预发布版本，升级时验证构建、搜索和主题行为。

## 内容边界

文档站面向使用者，按首次启动、配置、连接界面、任务运行和故障处理组织。保留可操作的命令、配置路径与可观察结果，避免包依赖、源码位置、公共 ID 全集和开发阶段名。内部重构不影响用法时无需修改站点。

项目文档维护在 `docs/`：架构解释当前职责，ADR 记录单个选择的背景和代价，参考文档链接实际契约。`examples/START.md` 保持首次启动短入口，详细操作以站点对应主题为准。每个主题只在所属位置维护，移动时同步所有引用。

## 开发与构建

Node / pnpm 版本以根 `package.json` 为准。在仓库根目录执行：

```sh
pnpm install --frozen-lockfile
pnpm --filter @aurorabot/docsite dev
pnpm --filter @aurorabot/docsite typecheck
pnpm --filter @aurorabot/docsite build
pnpm --filter @aurorabot/docsite preview
```

静态产物位于 `apps/docsite/.vitepress/dist`，保留 `.html` URL，可使用普通静态服务器。现有工作区检查会运行站点类型检查；静态构建通过上述命令执行。

子路径部署在构建和预览时设置 `DOCS_BASE`，值以 `/` 开头和结尾。Bash 示例：

```sh
DOCS_BASE=/AuroraBot/ pnpm --filter @aurorabot/docsite build
DOCS_BASE=/AuroraBot/ pnpm --filter @aurorabot/docsite preview
```

PowerShell 可先设置 `$env:DOCS_BASE = '/AuroraBot/'`。

## 自动部署

文档站发布到 [GitHub Pages](https://aurorabot-dev.github.io/AuroraBot/)，使用仓库子路径 `/AuroraBot/`，未绑定自定义域名。[Docs 工作流](../../.github/workflows/docs.yml)读取根目录声明的 Node、pnpm 版本，以锁定依赖执行类型检查与生产构建，构建同时检查文档死链。

- 面向 `nightly`、`dev`、`main` 的 PR 修改站点、依赖、TypeScript 共享配置或部署工作流时，只执行构建验证。
- 对应改动合入 `main` 后，上传 `apps/docsite/.vitepress/dist` 并部署到 `github-pages` 环境。
- 需要重新发布时，在 Actions 中选择 `Docs` → `Run workflow`，分支选择 `main`。其他分支手动运行只验证构建。

说明类文档改动在普通 CI 中仅检查链接与格式，不因此运行前后端全套测试；`Docs` 仍保留文档站构建和死链检查。站点工程配置、共享依赖及无法确定影响的改动按代码范围选择 CI，手动 CI 与 Release 调用始终全量验证，详见[CI 与发布](workflow.md#ci-与发布)。文档站部署不等于产品 Release，不使用专门发布分支。

仓库 Settings → Pages → Build and deployment 的 Source 使用 `GitHub Actions`；`github-pages` 环境的部署分支规则允许 `main`。部署权限仅授予发布作业，使用 `GITHUB_TOKEN` 和 OIDC，无需额外密钥；部署串行执行，不取消正在发布的任务。Actions 的部署环境链接指向线上站点。

若以后绑定自定义域名，需同步调整工作流的 `DOCS_BASE` 并重新构建，不能直接复用仓库子路径产物。部署流程参考 [VitePress 官方指南](https://vitepress.dev/guide/deploy#github-pages)。

## 维护与验证

页面在站点目录直接编写 Markdown，导航与侧栏在 `.vitepress/config.ts`，品牌样式在 `.vitepress/theme/style.css`。编辑链接指向 GitHub 主线对应页面，功能分支内容合入后可访问。

内容更新检查链接和锚点；主题或配置更新运行类型检查与生产构建，验证桌面与窄屏导航、本地搜索和主题切换。构建启用死链检查。验收记录写入本次变更的独立条目，格式见 [CHANGELOG 约定](../../CHANGELOG/INDEX.md)。

## 复用来源

本站复用[旧文档站](https://github.com/AuroraBot-Dev/docs)的蓝色品牌方向、中文导航习惯与 `logo.svg`，并重新组织使用文档。旧站使用 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 授权；SVG 保留 Font Awesome 来源与许可声明。

本站使用 VitePress 自带的搜索与主题能力，不依赖旧站的 1.x 主题插件。
