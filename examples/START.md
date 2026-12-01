# 首次启动：安装配置助手

准备 Python 3.12+ 和 uv，在仓库根目录执行：

```sh
uv sync --locked --all-packages
uv run --locked python examples/onboarding/main.py --init
```

编辑 `build/onboarding/config/org.aurora.model/profiles.toml`，填写支持工具调用与流式输出的模型。在根目录 `.env` 中提供 `AURORA_MODEL_API_KEY`，配置里的 `credential` 填变量名。

发送第一条消息：

```sh
uv run --locked python examples/onboarding/main.py --text "请检查我的环境，告诉我首次启动 Aurora 还缺什么。"
```

真实对话会调用模型，助手通过 terminal MCP 操作本机终端。首次启动需要联网下载工具依赖。助手使用独立的 `build/onboarding`，不要让多个后端共用同一数据目录。

连续对话与界面连接见[首次启动](../apps/docsite/guide/getting-started.md)和[TUI / Panel](../apps/docsite/guide/clients.md)。正式 Bot 见[配置指南](../apps/docsite/guide/configuration.md)与[启动与停止](../apps/docsite/guide/operations.md)；开发资料见[项目文档](../docs/INDEX.md)。
