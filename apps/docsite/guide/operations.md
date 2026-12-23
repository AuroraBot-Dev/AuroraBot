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

迁移或备份前停止使用同一数据目录的后端，再复制整个目录。原有配置不会随预设更新自动覆盖，升级时按版本说明检查差异。
