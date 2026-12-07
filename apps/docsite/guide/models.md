# 模型与凭证

每个模型 profile 记录一组供应商参数。模型配置位于数据目录的 `config/org.aurora.model/profiles.toml`，从初始化生成的模板填写最方便。

## 填写主模型

模板默认提供 `primary`。保留模板结构，填写：

| 字段 | 填写内容 |
| --- | --- |
| `provider` | 供应商名称 |
| `model` | 供应商支持的模型名称 |
| `base_url` | 需要自定义端点时填写 |
| `credential` | 保存密钥的环境变量名 |

主模型需要支持工具调用和流式输出。思考模式、reasoning_effort 等选项按供应商能力配置；选择不支持的参数会导致请求失败。

## 提供密钥

安装助手和正式 Bot 默认读取项目根目录 `.env`；`--env-file` 可选择另一文件。进程中已有环境变量优先。

```dotenv
AURORA_MODEL_API_KEY=你的密钥
```

profile 中的 `credential` 对应 `AURORA_MODEL_API_KEY`。多个模型可以使用不同变量。通用 `aurora run/serve` 使用进程环境，需自行设置凭证。

## 按能力准备模型

| 用途 | 预设需要的 profile |
| --- | --- |
| 交流、工具调用、历史压缩 | `primary` |
| 长期记忆的写入与检索 | memory/full 的 `embedding` |
| 主动引导的模型判断 | full 的 `decision` |

更换模型后重启后端。更换向量模型或端点后，按[长期记忆](./memory.md#更换向量模型)重建索引；轮换密钥或仅重命名 profile 通常无需重建。

## 观察用量

后端的“模型用量”日志区分推理、摘要、决策和向量调用，并记录供应商返回的 token 数据及完成状态。供应商未报告的字段保持缺失，计费仍以供应商账单为准。当前没有累计费用熔断，长期运行时留意供应商用量。
