# TUI 与 Panel

先启动后端，再连接终端或浏览器界面。首次使用先按[启动指南](./getting-started.md)安装依赖。

## 连接安装助手

助手默认端口为 10271、实例为 onboarding、数据为 build/onboarding。单次消息用 `--text`；省略时启动持续后端，等待 TUI 或 Panel 提交输入。后端就绪不自动激活模型。

```powershell
uv run --locked python examples/onboarding/main.py
```

另一个终端运行：

```powershell
pnpm --filter @aurorabot/tui start --connect http://127.0.0.1:10271 --instance onboarding
```

需要 Panel 时，先在根目录 `.env` 配置至少 32 位 URL 安全字符的 `AURORA_API_TOKEN`；可以用 `uv run --locked python -c "import secrets; print(secrets.token_urlsafe(32))"` 本机生成。再启动：

```powershell
uv run --locked python examples/onboarding/main.py --token-env AURORA_API_TOKEN --allowed-origin http://127.0.0.1:5173
```

另一个终端运行 `uv run --locked aurora panel`，在页面连接设置填入 `http://127.0.0.1:10271` 与令牌；或在 `.env` 设置 `AURORA_API_URL=http://127.0.0.1:10271` 后重启 Panel 开发服务器，使用自动连接。访问地址使用已允许的 Origin。

助手不开放 TOML 编辑端点；由 terminal 工具协助用户配置。助手自己的模型或 MCP 配置变更后也须重启。

## TUI

工作区先执行 `pnpm install --frozen-lockfile`。正式产品可用 `uv run --locked aurora tui` 或 `pnpm tui`，读取根目录环境中的令牌；最小无认证助手使用上面的直接 TUI 命令。

| 操作 | 快捷键 |
| --- | --- |
| 交流 / 状态页 | Tab、F1、F2 |
| 发送 / 换行 | Enter / Shift+Enter 或 Alt+Enter |
| 展开工具 | Ctrl+T |
| 取消当前运行 | Ctrl+X |
| 翻阅 / 回到底部 | PgUp、PgDn / F3 |
| 核对 / 明确重试未确认消息 | F5 / F4 |
| 帮助 | F12；输入为空时也可按 ? |
| 退出 TUI | Ctrl+C，后端仍继续运行 |

状态页显示当前实例与全局状态，按 ID / location 筛选。用 ↑↓ 选择地址、PgUp / PgDn 翻阅当前值；超过 8000 个字符时仅预览开头。F6 编辑选中地址，Ctrl+N 新建。编辑器 F5 读取、F8 准备保存、Ctrl+D 准备删除、F9 确认、Esc 返回。默认只读开放的地址不能写入。

`--save-preferences` 显式保存连接选择并退出；正常退出保存页面和全局工具展开偏好。草稿、消息、凭证与请求身份不保存。Windows 默认偏好在 `%APPDATA%/AuroraBot/tui.json`，其他平台在 XDG 配置目录下；`--preferences` 可选择独立文件。

## 编辑配置

后端启动时加 `--edit-config` 后，可按 F7 打开业务 TOML 配置。服务端只允许已声明的业务配置文件，不能编辑 host.toml、assembly.toml、.env 或任意路径。单文件上限 256 KiB，保存检查全部声明文件的读取修订；冲突后先重读。保存后重启后端生效，不改变当前运行。

## Panel

`uv run --locked aurora panel` 或 `pnpm panel` 启动本机开发服务器。默认地址为 `http://127.0.0.1:5173`，前端不会自动启动后端。

开发服务器可读取根目录环境文件中的 AURORA_API_TOKEN 和可选 AURORA_API_URL，通过本机同源接口提供运行期连接默认值；生产构建和 preview 保持手动连接。令牌不写浏览器存储或静态构建。

在侧栏选择 Bot 实例。「最近对话」可跳转到当前实例最近的运行记录。交流页按 Ctrl / ⌘ + F 查找消息，Enter 和 Shift+Enter 切换匹配项，Esc 关闭查找。

键盘默认 Enter 发送、Shift+Enter 换行，触屏默认使用发送按钮或 Ctrl / ⌘ + Enter。输入法选词不会误发送。可发送图片、PDF 和 UTF-8 文本文件，每条最多 8 个、合计 10 MiB，实际模型能力决定能否处理。附件草稿只在页面内存，发送后内容进入后端历史和快照。模型思考独立折叠展示。

点左下角「设置」或按 Ctrl / ⌘ + 逗号，调整主题、侧栏风景、状态值换行、输入框高度和发送快捷键。偏好在当前页面生效。点侧栏底部的连接状态可直接进入连接管理。

后端启用 `--edit-config` 时，设置目录按当前宿主登记的配置生成，不随聊天实例切换。插件模板提供标题、说明和表单字段，可按这些内容、配置 ID 或文件路径查找。表单只编辑文件中已存在且可识别的标量。缺少表单描述的旧后端、未匹配的配置和复杂结构仍可查看 TOML 原文，需要时通过 TUI 或本机文件编辑。先检查修改再确认保存，重启后端后生效。配置可能由多个实例共享，清单中的配置不一定被当前实例使用。

上翻阅读时暂停跟随输出，点击「回到最新」恢复。公开状态默认展示当前实例与全局状态，勾选「显示所有实例」可跨实例查看。按 ID 或位置筛选，聚焦列表后用 ↑↓ 切换地址，列表与详情可分别滚动。

安装 `aurora-cli` 后，使用 `aurora` 命令。单独安装命令行包时，如需使用 `serve` 或 `--connect`，请安装 `aurora-cli[api]`。项目统一安装已包含 API 依赖。
