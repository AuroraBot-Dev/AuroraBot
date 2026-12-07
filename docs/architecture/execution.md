# 执行与状态

一个 agent 实例由一个运行所有者调度。直接交流、世界引导和计划唤醒汇入同一入口。

## 身份与地址

| 身份 | 用途 |
| --- | --- |
| 定义 ID | 标识公开状态、操作、端口或资源类型 |
| 实例 ID | 标识装配创建的具体组件 |
| run_id | 标识一次被调度的运行 |
| execution_id | 标识运行中的执行调用 |
| 状态 ID + location | 定位 ctx 中的一项状态 |

实例把 input、output、messages 等状态角色绑定到具体地址。产品拥有消息、引导、运行和工作状态；agent/control 使用注入的地址。资源对象通过资源引用传递。

## 一次运行

运行所有者接纳输入并安排执行；ReAct 按阶段组织准备输入、模型推理、工具调用和观察。常用预设将默认阶段、模型调用、工具执行器的五条连接接入 prepare/infer/act/observe，finish/error 槽可按应用需要连接。

运行期间追加的输入在推理边界接纳。`execute` 等待激活与清理完成，`is_executing` 覆盖整个占用期。接纳回执用于确认投递，运行结果用于确认执行结束，外部动作结果由工具证据核实。

## 取消与恢复

等待者取消只结束自身等待。显式取消指定 run_id，并等待任务清理；关闭先收束自有任务，再释放工具与模型。

恢复后保留历史和已落盘状态，将未完成运行标记为中断。运行所有者按所属状态范围裁剪；未完成外部动作留给调用方核实。记忆后台索引等可恢复任务使用自身协议继续处理。

客户端断线后恢复观察。结果未确认的消息通过原请求身份核对，明确重试保持原内容；宿主重启使旧会话过期。

决策见 [ADR-005](../decisions/005-run-ownership.md)。实现入口：[AgentRuntime](../../packages/aurora_agent/src/aurora_agent/runtime.py)、[产品运行所有者](../../packages/aurora_bot/src/aurora_bot/runtime.py)、[交流契约](../../packages/aurora_bot/src/aurora_bot/conversation_contract.py)。
