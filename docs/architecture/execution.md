# 执行与状态

一个 agent 实例由一个运行所有者调度。直接交流、世界引导和计划唤醒汇入同一入口。

## 身份与地址

| 身份               | 用途                               |
| ------------------ | ---------------------------------- |
| 定义 ID            | 标识公开状态、操作、端口或资源类型 |
| 实例 ID            | 标识装配创建的具体组件             |
| run_id             | 标识一次被调度的运行               |
| execution_id       | 标识运行中的执行调用               |
| 状态 ID + location | 定位 ctx 中的一项状态              |

实例把 input、output、messages 等状态角色绑定到具体地址。产品拥有消息、引导、运行和工作状态；agent/control 使用注入的地址。资源对象通过资源引用传递。

## 通过插槽传参和取回结果

一次调用独占的参数和返回值可以放进[调用帧](../../packages/aurora_control/src/aurora_control/calls.py)。调用方只需约定参数名和结果含义，调用 `await slot.call(parent, a=2, b=3)` 时无需指定插头实例。当前要求恰好一条有效连接，避免多目标调用隐含选择或合并规则。

下面的例子可在安装了 core 和 control 的环境中直接运行。外层插头读写调用帧，内层插头使用普通 Python 签名。两种方式可以分别替换，调用者无需改变。

```python
import asyncio

from aurora_control import (
    CallFrame,
    ExecutionPlug,
    ExecutionRequest,
    ExecutionSlot,
    component_entries,
    execution_slot_entry,
)
from aurora_core import Id, plug
from aurora_core.bootstrap import bootstrap
from aurora_core.ctx import install_context
from aurora_core.hooks import HookConnections

owner = Id("dev.example:handlers/program")
forward = Id("dev.example:handlers/forward")
add = Id("dev.example:handlers/add")
registry = bootstrap()
ctx = install_context(registry)
hooks = HookConnections(registry)
entry = ExecutionSlot(owner, hooks)
calculate = ExecutionSlot(forward, hooks)


@plug(Id(f"{add}/execute"))
def plus(a: int, b: int = 1) -> int:
    return a + b


@plug(Id(f"{forward}/execute"))
async def delegate(frame: CallFrame) -> None:
    frame.output = await calculate.call(frame.request, **frame.input)


registry.register(execution_slot_entry(entry.slot_id, provider="example"))
registry.register_many(component_entries(forward, delegate, delegate, provider="example", children=True))
registry.register_many(component_entries(add, plus, plus, provider="example"))
entry.connect(
    ExecutionPlug.from_function(forward, delegate, ctx=ctx, instance_id=calculate.instance_id, use_frame=True)
)
calculate.connect(ExecutionPlug.from_function(add, plus, ctx=ctx, instance_id="adder"))
try:
    print(asyncio.run(entry.call(ExecutionRequest("demo"), a=2, b=3)))  # 5
finally:
    hooks.close()
    ctx.close()
```

实际插件仍在清单声明端口，用 `@plug` 标记生成的 ID，在实例导出时用 `ExecutionPlug.from_function` 包装绑定方法，交给装配文件选择连接。`bootstrap()` 默认登记临时调用空间。独立程序可直接创建 `Context(registry)`，也可像宿主一样使用 `install_context` 同时登记 ctx 操作和变化事件。调用帧无需启用四个控制组件。

- 默认模式以关键字传参，Python 负责绑定和默认值，支持同步返回和可等待结果。类型注解不自动变成运行期校验。显式模式指定 `use_frame=True`，从 `frame.input` 读取具名参数，通过 `frame.output = value` 提交输出，允许显式写入 `None`。调用结束后不能再读写该帧。
- `call` 创建子执行，保留 `run_id`，用新 `execution_id` 隔离并发和嵌套调用。多目标插槽可通过 `call_link(link, parent, **inputs)` 对已选连接执行同样的子调用。
- 直接激活内置实例用 `await component.plug(request)`，已有导出插头可用 `await port(request, inputs={...})`。这两种方式和 `invoke(link, request)` 都保留传入的身份。底层 `execute` 方法由插头传入帧。串行、并行等控制组件通过它调用函数插头时传入空参数，不转发输出。共享的业务状态仍使用 `StateBinding`。
- 通过 `org.aurora.core:state/ctx/call` 和 `{definition_id, instance_id, run_id, execution_id}` 可观察端口、父调用、输入、输出和状态。等待插头正常结束后才能取回结果。失败和取消会向上传播。终态通知后删除帧，持久化快照不包含帧。订阅者能看到数据副本，参数和结果应能独立深拷贝，不应包含凭证或客户端等资源对象。

## 内置组件的数据流

ReAct、默认阶段、模型调用、工具执行器和四个控制组件使用显式调用帧。模型调用和工具执行器可以直接接收聊天请求、工具批次的具名字段并返回结果。装配中的 ReAct 仍通过状态绑定在多个阶段间共享消息、流式输出和批次进度。控制组件的在途状态与调用帧都不进入持久快照。

工具执行器根据工具名选中连接，执行 `await slot.call_link(link, request, call=call)`。记忆和 MCP 工具直接接收 `call` 并返回 JSON 值。需要执行身份的产品工具从 `frame.input["call"]` 和 `frame.request` 取值。单次工具调用结束后，批次记录仍可供后续阶段读取。

## 一次运行

运行所有者接纳输入并安排执行；ReAct 按阶段组织准备输入、模型推理、工具调用和观察。常用预设将默认阶段、模型调用、工具执行器的五条连接接入 prepare/infer/act/observe，finish/error 槽可按应用需要连接。

运行期间追加的输入在推理边界接纳。`execute` 等待激活与清理完成，`is_executing` 覆盖整个占用期。接纳回执用于确认投递，运行结果用于确认执行结束，外部动作结果由工具证据核实。

## 交流协议与多后端身份

Panel 对每个 API 来源建立独立客户端。后端交流端点只服务该宿主加载的数据根目录，不通过请求中的 Bot ID 路由到其他个体。请求先由地址和凭证选择后端，再由会话、实例与请求或运行身份限定目标；两端同名的 `main` 不共享请求作用域。

| HTTP 操作（均为 POST） | 请求与响应边界                                                                                                                   |
| ---------------------- | -------------------------------------------------------------------------------------------------------------------------------- |
| `/conversation/info`   | 请求为空对象；返回 session_id、instance_ids，以及可选的 bot（bot_id、display_name）                                              |
| `/conversation/submit` | 提交 session_id、instance_id、request_id、text 和可选 files；返回 accepted、guidance_id、sequence、run_id 等回执，不等待业务完成 |
| `/conversation/query`  | 用原 session_id、instance_id、request_id 查询；run_status 为 pending、completed、cancelled 或 failed                             |
| `/conversation/cancel` | 指定 session_id、instance_id、run_id，等待清理后返回 cancelled；关闭客户端不等同于此操作                                         |

公开 Bot 身份在交流端点装配时从数据根目录的 `bot.toml` 核对，只返回 ID 和显示名，不返回路径、配置或凭证。旧根目录没有元数据时省略 bot，Panel 保留地址并显示身份未提供；无效元数据拒绝装配。身份是可选响应字段，提交、查询和取消信封不增加 bot_id。

同一宿主会话内，request_id 按 instance_id 去重，重试必须保持原文本和附件；不同内容返回 `request_conflict`。回执只存在于该端点会话内，不进入快照。宿主重启后 session_id 改变，旧请求返回 `session_expired`，客户端核实结果后才能明确提交新请求。

Panel 在每次重连后先核对 info，再接纳新状态快照并查询未确认的回执。Bot ID 变化时关闭该连接、清空旧观察和请求，要求用户移除后重加，避免原端口被另一 Bot 使用时混入新状态。同一 Bot 仅会话变化时使旧请求过期，不自动重发。切换 Bot 保留其他连接与运行；聊天草稿按来源、Bot ID、Agent 分开，配置草稿另受连接与会话边界约束。完整操作与可复现检查见 [Panel 运行指南](panel.md)。

## 取消与恢复

等待者取消只结束自身等待。显式取消指定 run_id，并等待任务清理；关闭先收束自有任务，再释放工具与模型。

恢复后保留历史和已落盘状态，将未完成运行标记为中断。运行所有者按所属状态范围裁剪；未完成外部动作留给调用方核实。记忆后台索引等可恢复任务使用自身协议继续处理。

客户端断线后恢复观察。结果未确认的消息通过原请求身份核对，明确重试保持原内容；宿主重启使旧会话过期。

决策见 [ADR-005](../decisions/005-run-ownership.md)。实现入口：[AgentRuntime](../../packages/aurora_agent/src/aurora_agent/runtime.py)、[产品运行所有者](../../packages/aurora_bot/src/aurora_bot/runtime.py)、[交流契约](../../packages/aurora_bot/src/aurora_bot/conversation_contract.py)。
