# 首次启动

安装配置助手可以检查环境，并协助你配置正式 Bot。它使用独立的 `build/onboarding` 目录，配备终端工具。

## 准备环境

准备 Python 3.12+ 和 uv，在仓库根目录执行：

```sh
uv sync --locked --all-packages
uv run --locked python examples/onboarding/main.py --init
```

初始化只补齐缺失配置。助手首次启动时会通过 uvx 下载固定版本的 terminal MCP，需要联网。

## 配置模型

编辑 `build/onboarding/config/org.aurora.model/profiles.toml`，填写 `provider`、`model`，需要时填写 `base_url`。选择支持工具调用和流式输出的模型。

在根目录 `.env` 中填写：

```dotenv
AURORA_MODEL_API_KEY=你的密钥
```

也可以设置同名环境变量。配置中的 `credential` 填变量名，详细说明见[模型与凭证](./models.md)。

## 发送第一条消息

```sh
uv run --locked python examples/onboarding/main.py --text "请检查我的环境，告诉我首次启动 Aurora 还缺什么。"
```

助手处理消息后退出，输出运行回执和模型增量 JSON。再次运行会恢复历史。真实对话会调用模型；终端工具拥有启动后端用户的文件和进程权限。

## 连续交流

先启动后端：

```sh
uv run --locked python examples/onboarding/main.py
```

另开终端，按根 `package.json` 准备 Node / pnpm 后运行：

```sh
pnpm install --frozen-lockfile
pnpm --filter @aurorabot/tui start --connect http://127.0.0.1:10271 --instance onboarding
```

可以告诉助手：“帮我配置正式 Bot，先使用终端工具，配置前核对已有文件。”TUI 退出后，后端仍继续运行；在后端终端按 Ctrl+C 关闭。

`--data-dir` 可指定独立目录，`--env-file` 可指定环境文件。需要浏览器界面时见 [Panel 连接](./clients.md#连接安装助手)。准备正式 Bot 后，继续阅读[配置指南](./configuration.md)和[启动与停止](./operations.md)。
