# 从调用链看代码可读性

2026-12-13，审阅基线为 `db4c2bbc`。规模统计、原始代码片段和问题复现均以该版本为准。前五节已补充实施结果，末尾的跨包建议供后续评审参考。

两处容易误读的约定都和省略名字有关。Panel 通过删字段来构造回执查询，新增附件后查询就会失败。集成测试用八个位置传递一套环境，读者得翻回定义才能知道第五项是模型客户端。

## 审阅范围

按 `git ls-files` 统计源码物理行，含空行和注释。用 Python AST 定位函数和解包用法，再按装配、运行、持久化和客户端请求抽读各包。未逐行审计全部源码，文档站和落地页未做交互审查。

| 范围 | 文件 | 行数 |
| --- | ---: | ---: |
| 14 个 Python 包的 src | 148 | 16,058 |
| 共享客户端、Panel、TUI 的 src | 54 | 6,169 |
| 包内、应用及根目录测试 | 133 | 26,584 |
| tests/fixtures | 22 | 3,542 |
| 生成的 Python 和 TS 源码 | 32 | 2,717 |

生成物单列。测试和夹具合计 30,126 行，值得把测试也当作开发者阅读产品行为的入口。以下排序看实际后果和改动范围，行数只用来定位阅读成本。

## 1. 先修附件回执查询

[Panel 提交](../../apps/aurora_panel/src/services/workbench.ts#L184)会保存原始请求用于重试。原先[刷新回执](../../apps/aurora_panel/src/services/workbench.ts#L314)时只去掉了正文。

```ts
const { text: _text, ...query } = message.request;
const result = await client.conversation.query(query);
```

只发文字时，剩下的恰好是三个身份字段。带附件时，`files` 也会被[客户端编码](../../packages/aurora_client/src/transport.ts#L64)并再次发送。[会话端点](../../packages/aurora_bot/src/aurora_bot/conversation.py#L63)拒绝多余字段，Panel 会把 `ready` 置为 `false`。此时服务端已经接纳了消息，界面却无法核对执行状态。

用真实 `PanelWorkbench` 捕获提交和查询参数，查询经过 `encodeRequest`，再将两次请求依次交给同一 Python `ConversationEndpoint.handle`。传输和业务提交使用替身，回执保持 pending。下表是处理函数返回的状态码，未启动浏览器或 HTTP 服务。

| 输入 | 提交 | 修复前查询 | 仅传三个身份字段 |
| --- | ---: | ---: | ---: |
| 文字 | 200 | 200 | 200 |
| 文字和一个模拟附件 `sample.pdf` | 200 | 400 | 200 |

[共享客户端](../../packages/aurora_client/src/conversation.ts#L25)现在只选取三个身份字段。[TUI](../../apps/aurora_tui/src/state/workbench.ts#L191)和 Panel 都把原始请求交给客户端，重试仍能使用完整正文和附件。

```ts
query({ session_id, instance_id, request_id }: ConversationQueryRequest, signal?: AbortSignal) {
  return this.transport.request('conversationQuery', { session_id, instance_id, request_id }, signal);
}
```

[工作台测试](../../apps/aurora_panel/tests/workbench.test.ts#L22)继续验证重试内容。[假客户端](../../apps/aurora_panel/tests/fake-client.ts#L36)只按 `request_id` 查找，无法发现多传字段，因此在[共享客户端用例](../../packages/aurora_client/src/__tests__/client.test.ts#L204)核对编码后的提交和查询请求。结果见[附件回执验收](../../CHANGELOG/entries/20261213-Churk_Ben-conversation-query.md)。

## 2. 让测试直接说出用到了什么

原先 `test_default_assembly.py` 中的定义和用法隔了两百多行，更多调用来自其他文件。

```python
return host, assembly, ctx, registry, clients, model_calls, events, entered
```

```python
host, assembly, ctx, _, _, _, _, _ = setup(tmp_path)
```

16 个测试文件中有 81 处直接把 `setup(...)` 拆成八项。每处至少丢弃两项，45 处丢弃四项以上。测试作者想看一次模型调用，也得先数清它的位置。

[共用夹具](../../tests/fixtures/bot.py)现在直接返回已有的 `FixtureHost`。在[恢复用例](../../tests/e2e/test_default_assembly.py#L174)中，两次启动各自持有自己的调用记录。

```python
host = setup(tmp_path)
await host.start(configure=lambda: seed(host, credential=True))
```

读取 `host.clients` 和 `restored.clients` 就能区分重启前后的客户端。配置直接写入 `host.bot_options`。[FixtureHost](../../tests/fixtures/bot_graph.py) 的 `declaration()` 返回装配声明与待预置配置，`start()` 在恢复后写入 ctx，再构建运行图。结果见[夹具验收](../../CHANGELOG/entries/20261213-Churk_Ben-bot-fixtures.md)。

[双 Agent 用例](../../tests/e2e/test_product_presets.py#L206)的构造函数约 30 行，直接展示了哪些实例复制、哪些资源共享，当前没有必要再发明一套装配语法。

## 3. 让接线失败时能沿原路找到 TOML

沿用[配置、插件自描述与装配接线](../architecture/configuration-and-wiring.md)的分工。装配写连接，插件清单说明可用定义，配置模板提供值和展示信息。Python 保留到实际使用时解析动态组合的空间。

审阅时，把 [simple 预设](../../packages/aurora_bot/src/aurora_bot/presets/simple.toml)的 `instances.model_call.resources.chat.export` 改成 `missing_chat`，只得到 `KeyError: 'missing_chat'`。在有多个模型调用实例的装配里，很难找出哪个实例请求了这个导出。

[宿主](../../packages/aurora_host/src/aurora_host/assembly.py#L145)先创建所有实例，再[解析资源](../../packages/aurora_host/src/aurora_host/assembly.py#L204)并调用组件的 `bind`。普通资源和具名映射共用查找逻辑。缺失提供方或导出时，报错会带上接线两端。

| 故障 | 错误中的接线路径 |
| --- | --- |
| 普通资源缺失导出 | `model_call.resources.chat → chat.missing_chat` |
| 映射成员找不到提供方 | `collection.resources.tools['clients'] → missing_mcp.clients` |

原始缺失键保留在异常链中，组件自身的绑定异常原样传播。仍可引用后声明的实例和准备阶段才发布的[工具集合成员](../../packages/aurora_tools/src/aurora_tools/collection.py#L55)。详见[接线验收](../../CHANGELOG/entries/20261213-Churk_Ben-assembly-resources.md)。

### 同一份配置分组只解释一次

[配置文件枚举](../../packages/aurora_config/src/aurora_config/files.py#L65)和[表单标题](../../packages/aurora_config/src/aurora_config/files.py#L28)使用[同一条规则](../../packages/aurora_config/src/aurora_config/files.py#L42)。只有单独使用 `config` 定位的固定地址才生成独立配置文件。文件 ID 用于读写接口，状态地址用于注入 ctx。

[关联校验](../../packages/aurora_config/src/aurora_config/files.py#L101)按状态键覆盖全局配置，组内同名配置整体替换。[保存前复读](../../packages/aurora_config/src/aurora_config/files.py#L169)可发现校验期间的外部编辑。详见[分组与修订冲突验收](../../CHANGELOG/entries/20261213-Churk_Ben-config-locations.md)。

## 4. 把数据构造移出调度流程

[主动决策 `_evaluate`](../../packages/aurora_bot/src/aurora_bot/cadence/forwarder.py#L339)原先把模型请求、引导内容和证据引用穿插在调度逻辑中。[数据构造函数](../../packages/aurora_bot/src/aurora_bot/cadence/inputs.py#L13)现在只依赖输入。沿主流程可以直接看到每次等待和状态写入的顺序。

1. 收集事件并等待决策返回。
2. 复查停止和暂停状态，仍在运行才记录已观察范围。
3. 需要行动时先保存 pending，再向运行时提交引导。若运行时明确拒绝，清除 pending，保留材料供下次决策。
4. 接纳成功后写回执并清除 pending。业务是否完成由运行所有者确认。

[决策用例](../../tests/e2e/test_cadence_decision.py)覆盖暂停、忙碌、重启和投递结果不明等路径。六种场景的请求及写入顺序对照见[主动决策验收](../../CHANGELOG/entries/20261213-Churk_Ben-cadence-decisions.md)。

## 5. 内建插件的共同写法与例外

对照 31 份清单，其中 29 份有公开插件入口，core 和 CLI 提供宿主目录。33 个组件的 110 个状态、资源角色均有说明。主要重复集中在 Python 工厂，尤其是清单已经给出 ID 后，作者还需要手工保持多处映射一致。

| 问题 | 统一后的入口 | 保留的差异 |
| --- | --- | --- |
| 配置与状态分别指定校验器，CLI 还构造了两份 schema | [配置声明](../../packages/aurora_config/src/aurora_config/declarations.py)为 15 份配置提供同源校验器和非持久状态 | CLI 直接绑定宿主定义，模型角色配置保留跨文件校验 |
| 普通插头在类方法列表和实例导出字典各写一次 | 19 个组件使用 [from_methods](../../packages/aurora_core/src/aurora_core/components.py) | 9 个组件构造专用执行端口，另 5 个只导出资源 |
| 同样的关键字转发分散在多个工厂，少数组件通过 setattr 接收资源 | 22 个组件使用 `bind_by_name` | [模型调用](../../packages/aurora_agent/src/aurora_agent/plugins/model/__init__.py)把装配的 `chat` 传给现有的 `bind(client)`，保留调用方参数名 |
| Serial 独立进入执行上下文，工厂重复组装执行插头 | [控制组合](../../packages/aurora_control/src/aurora_control/components.py#L73)共用执行与清理逻辑，工厂复用 `instance.plug` | 四个组合各自保留 `@plug` 入口和调度行为 |

这些写法都是插件作者可以选择的普通 Python 接口。宿主只消费导出结果，不扫描方法，也不为插件补接线。例子见[插件清单](../reference/plugin-manifest.md)。

## 其他包中值得保留的写法和局部改进

[内核调用](../../packages/aurora_core/src/aurora_core/invocation.py#L10)是值得沿用的例子。普通函数、异步函数、返回可等待对象的普通函数都走同一路径，调用结果本身就能回答是否需要等待。

```python
result = target(*args, **kwargs)
return await result if inspect.isawaitable(result) else result
```

| 阅读入口 | 判断和建议 |
| --- | --- |
| [core 生命周期](../../packages/aurora_core/src/aurora_core/lifecycle.py#L115) | 启动失败时，进入过 prepare和已完成清理的组件集合可以不同。合并标记前先核对部分失败和取消路径。 |
| [agent 循环](../../packages/aurora_agent/src/aurora_agent/react.py#L187)与[调度](../../packages/aurora_agent/src/aurora_agent/runtime.py#L201) | 走到行动分支才要求 act 和 observe，允许只生成回答的组合。运行等待和取消收尾继续由调度者负责。 |
| [tools 调用](../../packages/aurora_tools/src/aurora_tools/execution.py#L310) | 可单独提取参数解码。保留调用前的记录和 finally 清理，超时时工具可能已经产生外部效果。 |
| [model 适配器](../../packages/aurora_model/src/aurora_model/litellm.py#L205) | 多个实例可以引用同一客户端。并发调用还涉及使用状态和用量归属，保留占用保护。 |
| [memory 写入](../../packages/aurora_memory/src/aurora_memory/store.py#L184) | 建索引期间发生 await，事务内需要再查版本。可改的是 SQL 省略列名又展开 `*row.values()`，建议列出列名并按名称绑定参数。 |
| [world 归档](../../packages/aurora_world/src/aurora_world/records.py#L292) | 持久追加与[刷新可见记录](../../packages/aurora_world/src/aurora_world/records.py#L408)有不同保留范围。可以单独提取展示计算，保留归档顺序。 |
| [MCP 客户端](../../packages/aurora_mcp/src/aurora_mcp/clients.py#L204) | 停止和清理阶段都可能需要回收借出的客户端，保留重复进入清理路径的能力。 |
| [API 应用](../../packages/aurora_api/src/aurora_api/server.py#L65) | 先分开访问策略和 WebSocket 订阅处理。队列、任务和取消仍归单次订阅所有。 |
| [CLI 入口](../../packages/aurora_cli/src/aurora_cli/commander.py#L45) | 两轮命令解析让静态查询可以免启动宿主。可给首次判断命名，保留加载插件后解析扩展命令的机会。 |
| [logging 配置](../../packages/aurora_logging/src/aurora_logging/__init__.py#L30) | 根日志处理器属于进程。若要解决文件占用，先明确进程退出时由谁关闭，避免任一宿主退出都关闭共享日志。 |
| [清单生成器](../../tooling/aurora_meta_build/src/aurora_meta_build/__init__.py#L66) | `definitions[name]` 单独成句是在确认符号存在。可在生成处补上清单和端口名，错误就能指回作者编辑的文件。 |

下一次评审可以直接问三个问题。读调用点能否知道传了什么？出错能否定位到自己写的那一行配置？读主流程能否看清每次等待和落盘的先后？这三个问题比给函数设统一行数上限更适合这里的代码。
