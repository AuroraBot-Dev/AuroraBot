# 上下文与运行

一轮对话可能包含多次模型调用和工具操作。界面显示“已接纳”后，可以继续观察运行结果；任务完成要以最终回复和实际工具结果为准。

## 对话与输入预算

模型读取系统提示、当前工作材料、保留对话和可用工具。工具返回会随历史再次进入模型输入，较大的文件或命令输出会占用上下文。

已启用输入预算时，可在 `config/org.aurora.agent/input_budget.toml` 调整 `max_chars`。它按字符计量，与供应商 token 限额不同。超出预算时较早交流可暂时省略，历史仍保留；最新交流本身过大时需要减少工具输出、分页读取或开始更小的任务。

## 长任务与摘要

接入历史压缩后，对话过长时会生成续接摘要并保留最近往返，这会增加模型调用。摘要可能遗漏细节，重要结论可存入[长期记忆](./memory.md)，任务执行情况应核对原始结果。

需要调整压缩时，使用 `config/org.aurora.agent/compaction.toml` 中的 `summary_chars`、`tool_result_chars` 与 `timeout_seconds`。摘要失败时保留原有状态，可根据日志检查模型或预算。

## 笔记、证据与主动引导

接入工作笔记和动作证据后，可记录当前进展，并分页读取较大的工具结果。长期事实适合保存到记忆，当前任务步骤适合保留在工作笔记。

配置世界来源后，`default` 可以接收事件。为主动引导绑定决策模型和视图并启用决策配置后，Bot 会使用模型判断是否需要处理。接入自控组件后还可设置计划唤醒，到期向 Bot 提交输入，实际处理受当前运行状态影响。

`bot_finish` 结束当前运行；`bot_autonomy(paused=true)` 暂停自动引导，包括计划唤醒，直接交流仍可使用。恢复后按当前材料继续判断。

## 查看自主行为

在 Panel 当前 Bot / Agent 的「自主行为」只读入口，按来源或消息 / 记录 ID 查询，也可单独筛主动沉默。记录展示实际观察的事件、环境与笔记引用及省略，接续决定、投递回执、同运行工具、计划唤醒和成功记忆写入的 ID / 版本。仅 `choice = "observe"` 且 `disposition = "observed"` 表示主动沉默，本次明确不提交引导；忙碌、暂停和失败需分别核对。

已接纳后才能关联实际运行中的工具；同一运行可能处理多条输入，关联不证明单条事件导致了全部动作。轨迹不收正文和推理，没有 `memory_write` 不会因此自动生成长期记忆。每个 Agent 近期至多 64 条，随当前 Bot 的业务快照保留，较早记录可能被裁剪。

## 启用主动能力

`default` 仍按配置来源原样转发，`simple` 不含世界与主动引导。下面从新建 Alice 开始，手工增加决策、自控和记忆，不修改旧 Bot，也不增加预设。

### 1. 初始化，但先不要启动

先确认 `build/autonomous` 是尚未使用的新目录；若已存在旧数据，换一个全新目录，并同步替换下面命令的路径。不要直接启动旧目录。在项目根目录执行（工作区依赖用 `uv sync --locked --all-packages` 准备）：

```sh
uv run --locked aurora bot create Alice --data-dir build/autonomous --preset default
```

该命令只创建文件，不启动服务。Alice 的 ID 为 `3bc51062973c458d`，目录为 `build/autonomous/3bc51062973c458d/`，其中 `bot.toml` 保存身份。后文的 `config/`、`framework/` 等路径都相对这个 **Alice 目录**，不是外层 `build/autonomous/`。静态查询和启动也明确指定这个目录，避免选中其他 Bot；停机备份时可按同一 ID 选择 Alice。

若使用分包安装，需另外安装同版本的 `aurora-bot[litellm,world,mcp-world,memory]` 和 `aurora-api`；安装依赖不等于启用插件。若旧 Bot 已有 `framework/ctx.json` 中的原样转发游标，切为决策模式会拒绝启动；不自动转换消费位置、不删除快照，也不自动重放旧事件。保留原目录继续使用，另建新目录走本路径；历史迁移需要另外人工设计。

### 2. 修改现有装配字段

打开 Alice 的 `config/assembly.toml`（由 `config/host.toml` 的 `assembly_file` 选择）。按下面三步修改，**不要用片段替换整个文件**：

- 在文件顶部的 `plugins` 数组末尾加上下面两个插件，保留原插件。
- 找到 `[instances.collection]`，替换 `options.tools`，再加上两条 `resources.tools` 配置；其余字段保持原样。
- 找到 `[instances.cadence]`，加上下面三条资源配置，保留原有 runtime / records。已有的表只在原位置编辑，不要在末尾重复粘贴表头。

```toml
# autonomy: 修改已有字段（plugins 为追加值，其余为覆盖或新增值）
plugins = ["aurora_memory", "aurora_bot.self_control"]

[instances.collection]
options.tools = [
    { id = "org.aurora.memory:tools/write" },
    { id = "org.aurora.memory:tools/search" },
    { id = "org.aurora.memory:tools/read" },
    { id = "org.aurora.memory:tools/delete" },
    { id = "org.aurora.memory:tools/reindex" },
    { id = "org.aurora.bot:tools/self_control/status" },
    { id = "org.aurora.bot:tools/self_control/autonomy" },
    { id = "org.aurora.bot:tools/self_control/finish" },
    { id = "org.aurora.bot:tools/self_control/schedule" },
    { id = "org.aurora.bot:tools/self_control/list" },
    { id = "org.aurora.bot:tools/self_control/cancel" },
]
resources.tools.embedding = { instance = "embedding", export = "model" }
resources.tools.control = { instance = "control", export = "control" }

[instances.cadence]
resources.choice = { instance = "choice", export = "model" }
resources.view = { instance = "view", export = "view" }
resources.control = { instance = "control", export = "control" }
```

### 3. 追加实例和生命周期连接

将下段完整粘贴到同一文件末尾，保留原有连接。它使用 default 已有的 `view`、`runtime`、`main` 和生命周期入口：先准备模型与资源，再准备使用它们的组件；关闭时先停任务和工具，再释放模型。保留下面的 priority 数值即可，不需要另加生命周期连接。

```toml
# autonomy: 追加实例与连接
[instances.choice]
plugin = "aurora_model"
component = "choice"
options.profile = "decision"
states.profiles = { key = "org.aurora.model:state/config", scope = "instance" }

[instances.embedding]
plugin = "aurora_model"
component = "embedding"
options.profile = "embedding"
states.profiles = { key = "org.aurora.model:state/config", scope = "instance" }

[instances.memory]
plugin = "aurora_memory"
component = "store"
options.owner = "main"
states.config = { key = "org.aurora.memory:state/config", scope = "instance" }
resources.embedding = { instance = "embedding", export = "model" }

[instances.control]
plugin = "aurora_bot.self_control"
component = "control"
options.owner = "main"
resources.runtime = { instance = "runtime", export = "runtime" }
resources.agent = { instance = "main", export = "agent" }

[[connections]]
slot = { instance = "preparation", id = "org.aurora.control:handlers/control/serial/children" }
plug = { instance = "embedding", id = "org.aurora.model:handlers/embedding/prepare" }
priority = 21

[[connections]]
slot = { instance = "preparation", id = "org.aurora.control:handlers/control/serial/children" }
plug = { instance = "memory", id = "org.aurora.memory:handlers/store/prepare" }
priority = 22

[[connections]]
slot = { instance = "preparation", id = "org.aurora.control:handlers/control/serial/children" }
plug = { instance = "control", id = "org.aurora.bot:handlers/self_control/prepare" }
priority = 25

[[connections]]
slot = { instance = "preparation", id = "org.aurora.control:handlers/control/serial/children" }
plug = { instance = "choice", id = "org.aurora.model:handlers/choice/prepare" }
priority = 65

[[connections]]
slot = { instance = "startup", id = "org.aurora.control:handlers/control/serial/children" }
plug = { instance = "control", id = "org.aurora.bot:handlers/self_control/start" }
priority = 15

[[connections]]
slot = { instance = "shutdown", id = "org.aurora.control:handlers/control/serial/children" }
plug = { instance = "control", id = "org.aurora.bot:handlers/self_control/clean" }
priority = 5

[[connections]]
slot = { instance = "cleanup", id = "org.aurora.control:handlers/control/serial/children" }
plug = { instance = "control", id = "org.aurora.bot:handlers/self_control/clean" }
priority = 5

[[connections]]
slot = { instance = "cleanup", id = "org.aurora.control:handlers/control/serial/children" }
plug = { instance = "choice", id = "org.aurora.model:handlers/choice/clean" }
priority = 15

[[connections]]
slot = { instance = "cleanup", id = "org.aurora.control:handlers/control/serial/children" }
plug = { instance = "memory", id = "org.aurora.memory:handlers/store/clean" }
priority = 41

[[connections]]
slot = { instance = "cleanup", id = "org.aurora.control:handlers/control/serial/children" }
plug = { instance = "embedding", id = "org.aurora.model:handlers/embedding/clean" }
priority = 42
```

记忆工具借用 embedding、各自持有同 owner 的数据库连接；store 资源和工具指向同一数据库。此路径不启用压缩归档桥、工作笔记或动作证据，不会将全部交流自动写入记忆；这不影响显式记忆工具与计划唤醒。

### 4. 填写业务配置与模型

将以下内容加入 `config/org.aurora.bot/cadence.toml`（文件已有 `[decision]` 时编辑原表）：

```toml
# autonomy: cadence 配置
[decision]
active_seconds = 5.0
idle_seconds = 180.0
```

**不要漏写 `[decision]`。** 模型和资源接线本身不启用决策；没有该表时仍按 default 原样转发，即使 choice 已接好也不会调用它。这是现有配置语义，不根据装配猜测开关。

在 `config/org.aurora.model/profiles.toml` 填好原 `primary`，再添加下面的两个 profile。下面使用 OpenAI 协议示例，按自己的服务修改 provider / model / base_url；凭证只写环境变量名。`decision` 必须是 choice 适配器，不是 chat 适配器；实例已通过 `options.profile` 直接选择，**不需要修改 bindings.toml**。

```toml
# autonomy: 模型 profiles（primary 仍由用户填写）
[decision]
adapter = "org.aurora.model:adapters/litellm/choice"
provider = "openai"
model = "gpt-4o-mini"
credential = "AURORA_DECISION_API_KEY"

[embedding]
adapter = "org.aurora.model:adapters/litellm/embedding"
provider = "openai"
model = "text-embedding-3-small"
credential = "AURORA_EMBEDDING_API_KEY"
```

新建 `config/org.aurora.memory/plugin.config.toml`：

```toml
# autonomy: 记忆配置
embedding_id = "embedding"
chunk_chars = 800
overlap_chars = 120
index_version = "1"
```

在 `config/org.aurora.world/plugin.config.toml` 选择需要观察的来源；MCP 来源还需填写 `config/org.aurora.mcp/plugin.config.toml` 的服务器。先不接外部服务也可以：保留空 MCP `servers` 和空世界 `sources`，启动后由直接交流安排计划、写入记忆。不要为检查装配而连接真实来源。

### 5. 检查、启动与重启

先静态查询（不启动模型 / 工具 / 来源；不能替代运行时配置校验）：

```sh
uv run --locked aurora --data-dir build/autonomous/3bc51062973c458d assembly plan --format json
```

按[模型与凭证](./models.md)在进程环境或独立 `.env` 中提供主模型、决策、向量密钥，以及 API 的 `AURORA_API_TOKEN`（32 至 256 位 URL 安全字符：字母、数字、`_`、`-`）。密钥不要写进业务 TOML、装配、ctx 或快照；`.env` 不属于 Bot 数据备份。正式入口加载环境文件，通用 CLI 只用进程环境。

以下启动会连接配置的真实服务并产生用量，确认后执行：

```sh
uv run --locked python scripts/bot.py --data-dir build/autonomous/3bc51062973c458d
```

缺少 profile 或 adapter 类型不符由模型资源准备拒绝；显式 `[decision]` 缺 choice / view 也会拒绝启动，不静默退回原样转发。凭证与端点能否实际使用不是静态查询或启动成功的保证：宿主按变量名查询进程环境，模型供应商可能直到首次请求才拒绝缺失 / 无效密钥，本地免鉴权服务也不要求密钥。正式启动前自行核对变量是否存在，不输出密钥值；发生鉴权错误时修正环境后重启，不写入 ctx 绕过错误。仅添加自控或记忆不要求决策模式。

在所选 Bot 的对话中要求保存一条有来源的事实，并要求登记一个未来计划，核对实际 `memory_write` 的 ID / 版本与 `wake_schedule` 结果，再查询 `bot_status` / `wake_list`。按 Ctrl+C 正常关闭后，用**相同命令、相同目录**重启；用 `memory_read` / `memory_search` 核对原 ID 与内容，用自控工具核对暂停状态与计划，用自主行为轨迹核对已有记录。尚未到期的计划保留；过期计划受迟到窗口限制；不确定投递不自动重试，不能把重启当作续跑。重启不要重新用 preset 命令覆盖装配；初始化若返回 2 只表示自定义装配与 default 不同，候选文件不是升级指令。

本路径的离线回归直接解析以上 TOML 片段，叠加实际 default，以假聊天 / 决策 / 向量模型验证启停、缺配拒绝和重启保留：

```sh
uv run --locked pytest tests/e2e/test_default_autonomy.py tests/e2e/test_cadence_decision.py -q
```

## 取消、关闭和恢复

在 TUI 中按 Ctrl+X 取消当前运行，并等待清理结果。退出客户端后，后端仍继续运行；在后端终端按 Ctrl+C 正常关闭。

重新启动会读取历史和已保存状态，未完成任务显示为中断。先核实外部动作结果，再决定如何继续，尤其是文件修改、消息发送和其他有副作用的工具调用。
