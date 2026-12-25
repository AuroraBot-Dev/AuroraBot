# 开发与验证

本页面向维护者，使用说明见[文档站](../../apps/docsite/index.md)。

## 环境与检查

Python 使用 uv workspace，版本以各包 pyproject.toml 为准。Node / pnpm 以根 package.json 为准；pnpm 会按声明准备项目 Node 运行时，通过 pnpm exec 使用，系统全局 Node 不随之修改。

```powershell
uv sync --locked --all-packages
pnpm install --frozen-lockfile
uv run --locked aurora check
uv run --locked aurora check --full
```

默认检查包含格式、lint、Python / TypeScript 类型与快速边界测试；--test 跳过静态检查，--full 运行全部保留的包内单测、契约、前端、原生终端和集成测试；--coverage 也使用完整测试范围。

在依赖已安装的开发环境中，日常检查目标不超过 15 秒，完整检查目标不超过 60 秒，按整个 `uv run --locked aurora check` 命令的墙钟时间验收。只读检查并行执行，按任务集中输出日志；--fix 顺序执行，避免格式修复与其他检查竞争文件。完整档与覆盖率档的 Python 测试使用 pytest-xdist 的 4 个 worker 和 worksteal 调度，快速档及直接调用 pytest 仍为单进程。

按影响范围先验证。涉及生命周期、跨包契约或配置行为时再完成完整检查。纯文档只需检查链接、内容与差异。普通回归使用假模型或本机模拟传输，不调用真实供应商。

```powershell
pnpm exec uv run --locked pytest tests/e2e/test_onboarding.py tests/e2e/test_package_boundaries.py -q
uv build tooling/aurora_meta_build --wheel --out-dir build/meta
uv build --all-packages --wheel --find-links build/meta --out-dir build/wheels
uv run --locked python scripts/verify_wheels.py --wheels build/wheels --python 3.12
```

依赖或分发内容变化时，在干净环境安装 wheel，确认 control 无需 agent / 模型，agent 无需 bot / CLI / API；工作区导入不能替代验收。verify_wheels 在临时目录安装指定 wheel，复用现有夹具验证 control/tools/model/agent/host、MCP 三种安装组合、memory、无 API 的 CLI、最小 Bot、onboarding、两份产品预设和记忆集成夹具；不会调用真实供应商。此分发验收单独执行，不计入源码检查的 60 秒预算。

## 测试与夹具

包内 unit / contract 位于 packages 下；跨包契约在 tests/contract，真实进程及跨包集成在 tests/e2e。tests/fixtures/runtime_apps 保留五组离线回归应用，供持久化、取消、包边界与常驻宿主测试使用，不再承担用户教学入口。

用户示例仅为 examples/onboarding。它提供完整装配文件，复用通用宿主、模型工具执行和现有界面，不复制 ReAct 调度。初始化不启动模型或 MCP；普通验收通过假模型与本机 stdio 覆盖配置、工具回填和历史恢复。固定版本 terminal MCP 可单独检查目录与工具调用，不需真实模型。

测试优先验证可观察结果、数据隔离、资源释放和故障恢复；跨层验收选择能覆盖不同路径的代表组合，协议与校验细节集中在所属包，避免在每个宿主重复参数笛卡尔积。不要通过删除有效断言或放宽容错掩盖失败；运行夹具需要的配置资源随夹具一起保留。涉及原生终端的针对性 pytest 命令也通过 pnpm exec 使用工作区 Node。

## 清单生成与静态目录

每个插件的公开身份和组件角色以 `plugin.meta.toml` 为源，发行信息与入口工厂以 pyproject.toml 为源。修改后生成并检查一致性：

```powershell
uv run --locked aurora-meta generate
uv run --locked aurora-meta generate --check
uv run --locked aurora-meta catalog aurora-agent
```

生成器更新清单相邻的 `_meta.py` 和发行根目录 `plugin.meta.json`，不要手改生成物。契约使用纯导出或包内文件；构建工具不安装业务运行依赖。按项目格式工具处理生成物后，再执行检查。

catalog 读取已安装发行包的静态目录，不导入插件或创建资源；无需模型供应商 SDK。公开 ID、组件角色及运行定义查询见[查询参考](../reference/public-ids.md)，完整条目由清单与生成目录提供。

只更新清单和生成文件时，已安装的发行目录可能仍是旧副本。可用 `uv sync --locked --all-packages --reinstall-package aurora-agent` 刷新目标发行包，再用 `uv run --locked aurora plugin show aurora_agent.react` 查验。按改动替换发行包名和插件名。

## 文档与提交

当前入口集中在 [项目索引](../INDEX.md)，START.md 保持为首次启动短指南。文档描述职责、公共约定和使用行为；实现步骤、私有方法与算法细节留在代码及测试。公开接口、配置或行为变化时同步主题文档，内部重构不要求重写使用指南。配置、操作、上下文与架构分别维护，旧计划和讨论保留归档标记；每项独立变更与验收写入 `CHANGELOG/entries/YYYYMMDD-<author>-<topic>.md`，随代码在同一 PR 中提交，同一任务更新原条目。文件名跨分支保持稳定，发布摘要链接原条目；格式与汇总规则见 [CHANGELOG 约定](../../CHANGELOG/INDEX.md)，历史记录保留在 [CHANGELOG/legacy/CHANGELOG.md](../../CHANGELOG/legacy/CHANGELOG.md)。

按项目 AGENTS.md 使用中文注释、docstring 与提交说明，小步提交，在功能分支验证后通过 PR 合并。README.md 和 AGENTS.md 的修改遵守用户确认规则；不改写用户数据来适配示例或测试。

日常开发从 `nightly` 切出短期分支，验证后合并回 `nightly`；阶段性集成按 `nightly → dev → main` 推进。仓库保留同名历史 `nightly` 标签，命令中需要明确分支时使用 `refs/heads/nightly`，例如 `git switch -c feat/<功能名> refs/heads/nightly`。

发布准备使用 `release/<目标版本>`，隔离该版本的验收与必要修复：预发布（alpha/beta/rc）从 `dev` 切出并合回 `dev`，稳定版从 `main` 切出并合回 `main`。在对应的 `dev` / `main` 分支打标签并手动运行 Release，不从 release 分支直接发布。分支名不等于已发布版本，不得借发布准备夹带下一周期功能；修复按需同步至后续集成分支。

新架构继续使用 `0.x`。不同次版本之间可能调整公共接口。以 `release/v0.9.0-alpha.1` 为例，预发布标签 `v0.9.0-alpha.1` 使用基础版本 `0.9.0` 校验工作区，GitHub Release 标记为预发布。wheel 和 CLI 显示基础版本，保存构建产物时请按完整标签分目录，复现问题时记录完整标签及提交。

## 工作区版本

在仓库根目录安装开发依赖后，使用 `aurora donk` 管理版本。以下示例先列出当前版本，再指定发布目标，最后只读检查工作区。

```powershell
uv run --locked aurora donk show
uv run --locked aurora donk bump 0.9.0
uv run --locked aurora donk verify
```

目标使用 `X.Y.Z`，不含标签前缀。也可以用 `donk patch`、`donk minor` 或 `donk major` 递增对应部分。版本不一致时先按 `show` 的输出核对各包。命令不会提交、创建标签或发布。

- 根安装包、uv 工作区成员、前端根项目和 `apps/`、`packages/` 下的 `@aurorabot/*` 共用版本。外部工具链保留各自版本。
- 内部运行依赖包含可选功能，最低版本为本次版本，上界为下一个次版本。例如 `0.9.0` 使用 `>=0.9.0,<0.10.0`。同一系列的补丁须保持向后兼容。构建和开发使用的 `aurora-meta-build` 精确匹配工作区版本。
- 命令从清单重新生成受影响的 `plugin.meta.json`，使用工作区 Prettier 格式化，再执行 `uv lock`。写入、格式化或锁定失败时恢复原文件。前端内部依赖保留 `workspace:*`，通过 `pnpm install --frozen-lockfile` 验证现有锁文件。
- `donk verify` 核对各包版本、内部依赖范围、插件产物与 `uv.lock`。更新后还需按上文执行完整检查、构建 wheel 并在独立环境验收。

## CI 与发布

GitHub 的 `CI` 工作流对 `nightly`、`dev`、`main` 和 `release/**` 的 push 及目标为这些分支的 PR 执行 Python 3.12 / 3.13 完整检查。工作流使用 `.node-version`、`packageManager` 与锁文件安装环境，先运行 `aurora donk verify`，再执行 `aurora check --full`，其中包含原生 TUI 验收。Python 3.12 作业额外构建全部 wheel 和 Panel、运行工作区外安装矩阵，并保存 Actions 产物。

`apps/docsite` 使用 VitePress 2.x，独立维护使用指南；`docs/` 维护架构、决策和开发参考。根目录执行 `pnpm --filter @aurorabot/docsite dev` 启动文档站，`pnpm --filter @aurorabot/docsite build` 构建静态产物到 `apps/docsite/.vitepress/dist`。独立 `Docs` 工作流在相关 PR 中验证构建，合入 `main` 后自动发布到 GitHub Pages；支持从 `main` 手动重新发布，未绑定自定义域名。部署路径、环境设置与维护说明见[维护文档站](docsite.md)。

维护者先在版本 PR 中同步工作区基础版本与发布摘要，合回对应通道后创建尚未使用的标签：

- `vX.Y.Z-alpha.N`、`vX.Y.Z-beta.N`、`vX.Y.Z-rc.N`：标签提交须属于 `dev` 的历史，在 Actions 中选择 `dev` 手动运行 `Release`。
- `vX.Y.Z`：标签提交须属于 `main` 的历史，在 Actions 中选择 `main` 手动运行 `Release`。
- 数字不允许前导零（单独的 `0` 除外）。错分支、从标签或 release 分支触发、格式错误、缺失标签均明确失败，不静默跳过。归属以触发时 `GITHUB_SHA` 固定的分支快照判断，不随执行期间分支前进改变。

流程从标签解析固定 commit SHA，读取该提交的根 `pyproject.toml` 与 `tool.uv.workspace.members` 全部成员（包括构建工具，支持成员模式及 exclude），核对基础版本 `X.Y.Z`；不会执行标签中的说明或校验脚本。复用 CI 的 `ref` 输入验证同一 SHA，并使用该轮 CI 的 wheel。发布前通过远端确切的 `refs/tags/<tag>` 对象逐层解析附注标签，确认最终 commit 仍是该 SHA；已有 Release（包括草稿）一律拒绝覆盖。只创建附带 wheel 的 GitHub Release，不上传 PyPI，不自动创建或移动标签。检查与创建之间不能原子锁定远端引用，维护者应同时保护发布标签、禁止并行手动改写或创建 Release。

### Release 说明格式

说明全文来自标签提交上的 `CHANGELOG/releases/<完整标签>.md`，例如 `CHANGELOG/releases/v0.9.0-alpha.1.md`，须与版本准备一起合入。工作流直接使用该文件生成正文。

- 可以有独立一行 `**待发布**` 作为仓库状态；上传正文时仅移除此行。其他正文保留，不截取标题或摘要；缺失、移除状态后为空，或仍含“待发布 / 待补 / 待填写 / 待完善 / TODO / TBD / FIXME”占位内容时拒绝发布。
- 文档引用使用 Markdown 行内链接：`[条目](../entries/文件.md)`、`[指南](../../docs/文件.md#锚点)`。相对路径按摘要文件所在目录解析，转换为 GitHub `blob/<固定 SHA>/...` 的绝对链接；仓库根路径、纯 `#锚点`、尖括号包裹的目标及双引号标题也支持。既有绝对链接保留，代码块与行内代码不作链接转换。
- 使用上述行内格式，不使用引用式链接或 HTML 链接；路径中的空格应百分号编码。普通目标支持一层括号，复杂目标请编码括号。摘要中的命令、代码和 shell 特殊字符只作为文本传给 `--notes-file`，不会被执行。

历史标签和 Release 保持原样。`archive/pre-next` 保存历史接入前的旧主线，`archive/next/*` 原样保存 AuroraBot-next 的各分支引用，未合并分支的保留不表示其功能被并入 `main`。历史接入 PR 必须选择 merge commit，不能 squash 或 rebase。
