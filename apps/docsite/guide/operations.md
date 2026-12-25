# 启动与停止

安装助手和正式 Bot 使用不同的端口与数据目录。让安装助手完成配置后，在独立终端启动正式 Bot。

## 启动正式 Bot

先在项目根目录 `.env` 设置 `AURORA_API_TOKEN`，使用至少 32 位 URL 安全字符。可在本机生成：

```sh
uv run --locked python -c "import secrets; print(secrets.token_urlsafe(32))"
```

模型配置和凭证准备好后执行：

```sh
uv run --locked aurora bot
```

默认数据目录为 `data`，后端地址为 `http://127.0.0.1:10270`。目录尚未初始化时生成 `default` 预设，已有配置则继续使用。MCP 服务和事件来源按自己的需求填写。

## 常用启动选项

| 选项 | 作用 |
| --- | --- |
| `--data-dir` | 使用独立的数据目录 |
| `--bot` | 在数据根目录下选择指定 ID 的 Bot |
| `--env-file` | 选择环境文件 |
| `--port` | 修改监听端口 |
| `--allowed-origin` | 允许的浏览器来源，可重复指定 |
| `--allowed-host` | 允许的 Host，可重复指定 |
| `--edit-config` | 开放已声明业务 TOML 的编辑 |

指定 Origin/Host 选项会替换默认名单。默认浏览器来源为 `http://127.0.0.1:5173` 与 `http://localhost:5173`。环境文件变更后重启后端，进程中已有环境变量优先。

正式快捷入口使用 `default` 的 API 和状态。`simple` 的启动命令见[选择产品预设](./configuration.md#选择产品预设)。自定义宿主可通过 `aurora --help` 与 `aurora serve --help` 查看可用入口，路径选项放在子命令前。通用入口从进程环境读取凭证。

## 连接界面

后端就绪后，另开终端运行 `uv run --locked aurora tui` 或 `uv run --locked aurora panel`。界面操作和安装助手连接见 [TUI 与 Panel](./clients.md)。

## 正常关闭

在后端终端按 Ctrl+C，等待当前运行清理和最终保存完成。关闭客户端只结束界面连接。重新启动后会读取历史，未完成任务需要核实后继续。

## 备份和迁移单个 Bot

以下示例把 Alice 从 `data` 迁到 `new-data`。**先停止 Alice，等待后端退出，并暂停对她的配置和数据文件的编辑。** Bob 可以继续运行。先用 `list` 查到实际 ID；下面的 `3bc51062973c458d` 对应显示名 `Alice`。

```sh
uv run --locked aurora bot list --data-dir data
uv run --locked aurora bot backup 3bc51062973c458d backups/alice-01 --data-dir data
```

备份目标选在所有 Bot 目录之外，使用尚不存在的目录名。若旧布局的 `data/config/host.toml` 直接位于根目录且没有 `bot.toml`，先停机并另存旧目录，再用 `uv run --locked aurora bot migrate Alice --data-dir data` 分配身份。已有 ID 的 Bot 跨根迁移使用 `backup` 和 `restore`。

把**整个备份目录**带到目标机器，安装匹配的插件和依赖。保留 `manifest.json` 和 ID 子目录的原有结构，不要直接从备份中启动后端。备份与恢复需要文件系统支持无覆盖的原子目录改名，目前使用 Windows 的目录改名或 Linux 的 `renameat2`；缺少支持时操作会失败。先恢复到新根目录，核对 `list` 输出的 ID 和显示名：

```sh
uv run --locked aurora bot restore backups/alice-01 --data-dir new-data
uv run --locked aurora bot list --data-dir new-data
```

恢复保留原身份，不覆盖已有目录或同名 Bot。若需在原机器上核对旧备份，也请使用新根目录。备份与恢复不会启动后端，源目录继续保留。**同一 Bot 只能运行一份**；关闭源机器上的自动重启服务，确认源端已停，再启用新位置。跨机器或不同系统用户之间没有共享锁。

备份包含 `bot.toml`、`config/`、`framework/` 和 `namespaces/`，其中可能有对话原文、私有记忆、事件和工具返回值。妥善保管，只恢复可信来源的备份。文件校验可以发现损坏，不能证明来源可信。日志和环境文件需单独管理；请勿把密钥写进配置、提示词或业务数据，备份不会对正文脱敏。

在新机器上重新设置环境凭证，检查模型、MCP 命令、外部文件路径和事件来源。核对未确认的动作、到期计划和旧备份之后发生的操作，再启动：

```sh
uv run --locked aurora bot --data-dir new-data --bot 3bc51062973c458d
```

恢复只保留备份时已保存的经历。异常退出时，最新的消费位置或计划状态可能尚未写入快照；回滚旧备份也可能再次遇到已处理的事件。先对照工具证据与外部系统确认结果，避免重复发送消息或修改文件。详见[取消、关闭和恢复](./context.md#取消、关闭和恢复)。
