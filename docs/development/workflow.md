# 开发与验证

本页面向维护者，使用说明见[文档站](../../apps/docsite/index.md)。

## 环境与检查

Python 使用 uv workspace，版本以各包 pyproject.toml 为准。Node / pnpm 以根 package.json 为准；pnpm 会按声明准备项目 Node 运行时，根脚本和 `pnpm exec` 使用该运行时，系统全局 Node 不随之修改。以下工作区命令均在仓库根目录运行，先准备两套依赖：

```powershell
uv sync --locked --all-packages
pnpm install --frozen-lockfile
uv run --locked aurora check
uv run --locked aurora check --full
```

### 根快捷入口

| 用途 | 入口与范围 |
| --- | --- |
| 产品与界面 | `pnpm bot`、`pnpm panel`、`pnpm tui` 调用对应 Python 工作区脚本；`pnpm editor` 委托 `@aurorabot/editor` 的 `dev` |
| ctx 契约生成 | `pnpm generate:ctx`，只读核对使用 `pnpm generate:ctx --check` |
| 统一检查 | `pnpm check`；完整范围使用 `pnpm check --full` |
| 前端测试 | `pnpm test` 运行 Vitest，不包含 Python 与原生终端测试 |
| lint 与格式 | `pnpm lint` 组合 `lint:oxlint`、`lint:eslint`、`lint:style`；`pnpm format` 写入格式，`pnpm format:check` 只读检查；Python Ruff 由统一检查执行 |
| 类型检查 | `pnpm typecheck` 组合 `typecheck:python` 与 `typecheck:typescript`，也可分别执行 |

根快捷入口面向源码工作区。直接调用包内脚本使用 `pnpm --filter <包名> <脚本>`，工作目录为该包。需要项目 Node 的 Python 脚本或跨端测试使用 `pnpm exec uv run --locked ...`。

`aurora check` 将参数转发给 `pnpm check`，检查计划统一由 `scripts/check.ts` 维护。默认检查包含格式、lint、Python / TypeScript 类型与快速边界测试；`--test` 跳过静态检查，`--full` 运行全部保留的包内单测、契约、前端、原生终端和集成测试；`--coverage` 也使用完整测试范围。

在依赖已安装的开发环境中，日常检查目标不超过 15 秒，完整检查目标不超过 60 秒，按整个 `uv run --locked aurora check` 命令的墙钟时间验收。只读检查并行执行，按任务集中输出日志；--fix 顺序执行，避免格式修复与其他检查竞争文件。完整档与覆盖率档的 Python 测试使用 pytest-xdist 的 4 个 worker 和 worksteal 调度，快速档及直接调用 pytest 仍为单进程。

按影响范围先验证。涉及生命周期、跨包契约或配置行为时再完成完整检查。纯文档只需检查链接、内容与差异。普通回归使用假模型或本机模拟传输，不调用真实供应商。

```powershell
pnpm exec uv run --locked pytest tests/e2e/test_onboarding.py tests/e2e/test_package_boundaries.py -q
```

### wheel 本地验收

依赖或分发内容变化时，在干净环境安装 wheel，确认 control 无需 agent / 模型，agent 无需 bot / CLI / API；工作区导入不能替代验收。以下 PowerShell 命令先构建工作区的元信息构建工具，再用它构建全部 wheel，最后调用现有验收脚本。每轮使用全新的隔离输出路径，避免混入旧版本或上次构建产物；任一步失败即停止，不继续验收残缺产物。

```powershell
$wheelRun = Join-Path (Get-Location).Path ("build/wheel-check-" + [guid]::NewGuid().ToString("N"))
$metaDir = Join-Path $wheelRun "meta"
$wheelDir = Join-Path $wheelRun "wheels"
uv build --package aurora-meta-build --wheel --out-dir $metaDir
if ($LASTEXITCODE -ne 0) { throw "元信息构建工具 wheel 构建失败" }
uv build --all-packages --wheel --find-links $metaDir --out-dir $wheelDir
if ($LASTEXITCODE -ne 0) { throw "工作区 wheel 构建失败" }
uv run --locked python scripts/verify_wheels.py --wheels $wheelDir --python 3.12
if ($LASTEXITCODE -ne 0) { throw "wheel 安装验收失败" }
```

`scripts/verify_wheels.py` 在工作区外的临时环境安装本轮 wheel，复用现有夹具验证 control/tools/model/agent/host、MCP 三种安装组合、memory、无 API 的 CLI、最小 Bot、onboarding、两份产品预设和记忆集成夹具；不会调用真实供应商。此分发验收单独执行，不加入 `pnpm check`，不计入源码检查的 60 秒预算；构建与安装仍需可用的依赖源。

## 测试与夹具

包内 unit / contract 位于 packages 下；跨包契约在 tests/contract，真实进程及跨包集成在 tests/e2e。tests/fixtures/runtime_apps 保留五组离线回归应用，供持久化、取消、包边界与常驻宿主测试使用，不再承担用户教学入口。

用户示例仅为 examples/onboarding。它提供完整装配文件，复用通用宿主、模型工具执行和现有界面，不复制 ReAct 调度。初始化不启动模型或 MCP；普通验收通过假模型与本机 stdio 覆盖配置、工具回填和历史恢复。固定版本 terminal MCP 可单独检查目录与工具调用，不需真实模型。

测试优先验证可观察结果、数据隔离、资源释放和故障恢复；跨层验收选择能覆盖不同路径的代表组合，协议与校验细节集中在所属包，避免在每个宿主重复参数笛卡尔积。不要通过删除有效断言或放宽容错掩盖失败；运行夹具需要的配置资源随夹具一起保留。涉及原生终端的针对性 pytest 命令也通过 pnpm exec 使用工作区 Node。

## 清单生成与静态目录

### ctx 传输契约

```powershell
pnpm generate:ctx
pnpm generate:ctx --check
```

根入口委托 `uv run --locked python scripts/generate.py`，并由 pnpm 提供项目 Node 供脚本调用 Prettier。它从 `aurora_api`、`aurora_bot` 和 `aurora_config` 的显式传输契约生成 `packages/aurora_client/src/generated/ctx-contract.json` 与 `ctx-contract.ts`。`--check` 透传给生成脚本，不写产物，文件缺失或过期时返回非零；修改契约后先生成，再核对。此命令不生成插件清单产物，也不启动宿主、模型或 MCP。

### 插件元信息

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

`nightly → dev` 是预发布与稳定候选的集成通道。在 `dev` 打预发布标签并从 `dev` 手动运行 Release；稳定就绪后合并 `dev → main`，在 `main` 打稳定标签并从 `main` 发布。不创建 `release/<版本>` 分支，不要求专门版本 PR，不在发版后跨分支回传版本号。

新架构继续使用 `0.x`。不同次版本之间可能调整公共接口。预发布标签 `v0.9.0-alpha.1` 使用基础版本 `0.9.0` 校验工作区，GitHub Release 标记为预发布。wheel 和 CLI 显示基础版本，保存构建产物时请按完整标签分目录，复现问题时记录完整标签及提交。

## 工作区版本

在仓库根目录安装开发依赖后，使用 `aurora donk` 管理版本。日常开发不必追随发布版本，可随时按需要 bump；不同分支允许使用不同版本，不做跨分支版本一致性检查。以下命令列出版本、修改基础版本并只读检查当前工作区。

```powershell
uv run --locked aurora donk show
uv run --locked aurora donk bump 0.10.0
uv run --locked aurora donk verify
```

目标使用 `X.Y.Z`，不含标签前缀。也可以用 `donk patch`、`donk minor` 或 `donk major` 递增对应部分。版本不一致时先按 `show` 的输出核对各包。命令不会提交、创建标签或发布。

- 根安装包、uv 工作区成员、前端根项目和 pnpm 工作区内的 `@aurorabot/*` 共用版本。`@vben/*` 等工具包保留各自版本，仍参与内部依赖检查。
- 在混合工作区中，`donk` 通过 `pnpm -r list --depth -1 --json --no-lockfile` 读取成员。根项目及 `apps/*`、`packages/*` 下的自有包必须纳入工作区。`verify` 和版本写入前会核对 `dependencies`、`devDependencies`、`peerDependencies`、`optionalDependencies`：引用成员须使用 `workspace:*`，使用 `workspace:` 的引用必须指向现有成员。发现错误时先修正成员声明或依赖，不自动改写协议。
- 内部运行依赖包含可选功能，最低版本为本次版本，上界为下一个次版本。例如 `0.9.0` 使用 `>=0.9.0,<0.10.0`。同一系列的补丁须保持向后兼容。构建和开发使用的 `aurora-meta-build` 精确匹配工作区版本。
- 命令从清单重新生成受影响的 `plugin.meta.json`，使用工作区 Prettier 格式化，再执行 `uv lock`。写入、格式化或锁定失败时恢复原文件。前端内部依赖保留 `workspace:*`，通过 `pnpm install --frozen-lockfile` 验证现有锁文件。
- `donk verify` 核对当前工作区各包版本、内部依赖范围、插件产物与 `uv.lock`，用于本地检查和发布调用，不是普通 CI 的硬门槛。版本调整涉及分发时，仍需按影响范围检查并验收 wheel；发布始终执行全套验证。

## CI 与发布

GitHub 的 `CI` 工作流面向 `nightly`、`dev`、`main` 的 push 和 PR，按影响范围选择检查：

- `docs/`、`apps/docsite/`、README、CHANGELOG 等说明类变更只做轻量格式和本地链接检查。文档站的类型检查、构建和死链检查由独立 `Docs` 工作流负责。
- Python 源码改动运行 Ruff、Python 类型检查、Python 3.12 / 3.13 全部 pytest 和 3.12 的 wheel 验收。跨端测试需要 Node 和 pnpm。
- 前端应用和共享客户端源码改动运行格式、lint、TypeScript 类型、Vitest、原生终端和跨端回归，构建 Panel、Editor 和 Landing，不构建 wheel。
- 随代码提交的说明仍会检查，不会单独扩大代码检查范围。前后端混合、共享配置、工作流、未知路径、无法确定差异、手动运行及 Release 调用均执行全量验证。

全量验证使用锁定环境，包含 Python 3.12 / 3.13 的 `aurora check --full`、原生 TUI 验收，以及 Python 3.12 下的全部 wheel 和 Panel 构建、工作区外安装矩阵与产物保存。普通 CI 不以 `donk verify` 为硬门槛。当前 `main` / `dev` 未配置 required status checks；工作流运行不等于 GitHub 已强制保护合并。

CI 在前端检查和常规全量检查中分别验证 Editor、Landing 能否构建。全量检查只在 Python 3.12 作业中执行这两步，Release 指定提交的验证跳过这两步。任一应用构建失败或未匹配到包，CI 都会失败。

这两个应用的构建结果目前没有下游消费方，CI 不上传也不部署。`aurora check` 的快速档和完整档均不包含这两项构建。在仓库根目录安装依赖后，可分别运行：

```powershell
pnpm --filter @aurorabot/editor --fail-if-no-match build
pnpm --filter @aurorabot/landing --fail-if-no-match build
```

`apps/docsite` 使用 VitePress 2.x，独立维护使用指南；`docs/` 维护架构、决策和开发参考。根目录执行 `pnpm --filter @aurorabot/docsite dev` 启动文档站，`pnpm --filter @aurorabot/docsite build` 构建静态产物到 `apps/docsite/.vitepress/dist`。独立 `Docs` 工作流在相关 PR 中验证构建，合入 `main` 后自动发布到 GitHub Pages；支持从 `main` 手动重新发布，未绑定自定义域名。部署路径、环境设置与维护说明见[维护文档站](docsite.md)。

### 在本地复现 CI

PR 比较共同祖先到 head 的改动；push 直接比较推送前后两个提交。改名同时检查新旧路径。以下命令在仓库根目录运行，将基线替换为实际目标分支或提交。`classify` 输出 `scope` 和 `docs`，`docs` 按相同差异检查当前工作区中仍存在的文件，也可在 `--` 后指定文件。

```powershell
uv run --locked aurora ci classify --event pull_request --base origin/nightly --head HEAD
uv run --locked aurora ci docs --event pull_request --base origin/nightly --head HEAD
uv run --locked aurora ci docs -- README.md docs/INDEX.md
uv run --locked aurora ci classify --event push --base f8866779 --head f9693400
pnpm exec uv run --locked aurora check --full --scope python
pnpm exec uv run --locked aurora check --full --scope frontend
```

文档检查读取 UTF-8 文本，核对末尾换行、合并冲突标记和 Markdown 本地链接目标，不请求外部地址或验证锚点。`--scope` 仅与 `--full` 单独配合；省略范围时保留原有完整检查。工作流另行构建并保存产物。

### 发布通道

发布前将目标基础版本与完整摘要纳入对应通道的提交，不要求单独版本 PR，也不要求其他分支同步版本。创建尚未使用的标签后手动运行 Release：

- `vX.Y.Z-alpha.N`、`vX.Y.Z-beta.N`、`vX.Y.Z-rc.N`：标签提交须属于 `dev` 的历史，在 Actions 中选择 `dev` 手动运行 `Release`。
- `vX.Y.Z`：标签提交须属于 `main` 的历史，在 Actions 中选择 `main` 手动运行 `Release`。
- 数字不允许前导零（单独的 `0` 除外）。错分支、从标签触发、格式错误、缺失标签均明确失败，不静默跳过。归属以触发时 `GITHUB_SHA` 固定的分支快照判断，不随执行期间分支前进改变。

发布准入集中在 Release 的 `validate`：校验标签格式、通道与历史归属，读取标签提交的根 `pyproject.toml` 与 `tool.uv.workspace.members` 全部成员（包括构建工具，支持成员模式及 exclude），核对基础版本 `X.Y.Z` 和 `CHANGELOG/releases/<完整标签>.md`。工作流从触发分支的固定提交运行 CLI，将标签上的清单与说明作为数据读取。

流程从标签解析固定 commit SHA，复用 CI 的 `ref` 输入对同一 SHA 执行全套验证（发布调用包含 `donk verify`），并使用该轮 CI 的 wheel。发布前通过远端确切的 `refs/tags/<tag>` 对象逐层解析附注标签，确认最终 commit 仍是该 SHA；已有 Release（包括草稿）一律拒绝覆盖。只创建附带 wheel 的 GitHub Release，不上传 PyPI，不自动创建或移动标签。检查与创建之间不能原子锁定远端引用，维护者应同时保护发布标签、禁止并行手动改写或创建 Release。

### 在本地复核发布

在包含标签及完整分支历史的仓库中，使用与工作流相同的命令。以下示例复核已发布的 `v0.9.0-alpha.1`，无需切换工作区版本。`--ref` 指定运行通道，`--sha` 是该分支在触发时的完整提交 SHA。`validate` 会写入指定的正文文件，并输出标签实际指向的提交和预发布标记。

```powershell
$repo = 'AuroraBot-Dev/AuroraBot'
$tag = 'v0.9.0-alpha.1'
$snapshot = git rev-parse refs/remotes/origin/dev
uv run --locked aurora release validate --tag $tag --ref refs/heads/dev --sha $snapshot --repository $repo --notes-file "$env:TEMP/aurora-release.md"
```

发布前用 `preflight` 核对远端，需要已登录的 GitHub CLI。这里传入上一步解析出的**标签提交**。示例标签已有公开 Release，因此预期被拒绝。两个命令都不会创建或修改标签及 Release。

```powershell
$target = git rev-parse "refs/tags/$tag^{commit}"
uv run --locked aurora release preflight --tag $tag --sha $target --repository $repo
```

### Release 说明格式

说明全文来自标签提交上的 `CHANGELOG/releases/<完整标签>.md`，例如 `CHANGELOG/releases/v0.9.0-alpha.1.md`，须在打标签前纳入该提交。工作流直接使用该文件生成正文。

- 可以有独立一行 `**待发布**` 作为仓库状态；上传正文时仅移除此行。其他正文保留，不截取标题或摘要；缺失、移除状态后为空，或仍含“待发布 / 待补 / 待填写 / 待完善 / TODO / TBD / FIXME”占位内容时拒绝发布。
- 文档引用使用 Markdown 行内链接：`[条目](../entries/文件.md)`、`[指南](../../docs/文件.md#锚点)`。相对路径按摘要文件所在目录解析，转换为 GitHub `blob/<固定 SHA>/...` 的绝对链接；仓库根路径、纯 `#锚点`、尖括号包裹的目标及双引号标题也支持。既有绝对链接保留，代码块与行内代码不作链接转换。
- 使用上述行内格式，不使用引用式链接或 HTML 链接；路径中的空格应百分号编码。普通目标支持一层括号，复杂目标请编码括号。摘要中的命令、代码和 shell 特殊字符只作为文本传给 `--notes-file`，不会被执行。

历史标签和 Release 保持原样。`archive/pre-next` 保存历史接入前的旧主线，`archive/next/*` 原样保存 AuroraBot-next 的各分支引用，未合并分支的保留不表示其功能被并入 `main`。历史接入 PR 必须选择 merge commit，不能 squash 或 rebase。
