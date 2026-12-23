# MCP 工具

MCP 将外部工具提供给 Bot。先选用 `default` 预设，再配置服务地址或启动命令，以及允许使用的工具。

## 安装助手的终端工具

安装助手已配置 terminal MCP，支持创建、发送、交互、读取、列举、关闭和等待终端会话。首次启动会下载固定版本依赖。

终端在后端用户权限下运行，可以修改文件和启动进程。任务涉及配置已有项目时，先要求助手检查文件并说明修改范围。关闭后端会结束其自有 MCP 进程，旧会话不能在重启后继续使用。

## 连接远程服务

在数据目录的 `config/org.aurora.mcp/plugin.config.toml` 中配置，例如：

```toml
schema_version = 2

[servers.service]
type = "remote"
url = "http://127.0.0.1:8000/mcp"
required_capabilities = ["tools"]

[servers.service.tools]
include = ["echo"]
aliases = { echo = "service_echo" }
```

把地址和工具名改为实际服务提供的值。`include` / `exclude` 控制目录选择，`aliases` 为工具提供本地名称。修改后重启，并检查后端是否成功读取目录。

## 连接本地服务

本地服务使用 `type = "local"`，通过参数数组 `command` 启动，可设置 `cwd` 和 `environment`。可以沿用安装助手生成的终端模板，再按目标工具服务的说明调整。

子进程只继承基础环境和明确传入的变量。需要密钥时，使用环境引用，例如 `APP_TOKEN = "{env:APP_TOKEN}"`；远程服务的认证通过其 headers 配置提供。

MCP 事件来源还需在世界来源配置中选择具体资源。成功连接工具服务后，再逐项增加需要的来源。工具结果未确认时先核实实际状态，详见[故障排查](./troubleshooting.md)。
