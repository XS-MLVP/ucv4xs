
# NewPipelineConnectPipe_2 设计规格

## 范围与退出条件

依据 NewPipelineConnectPipe_2/README.md，验证 public-9b0eeb0a5 DefaultConfig 固化的 NewPipelineConnectPipe_2 单级整数流水寄存器。design.md 的 e716c7658 实例仅供定位。上游负责调度和编码，下游负责消费通知，本层检查占用、九字段传递、同拍替换及冲刷。重点风险为旧值重现、取消泄漏和字段错位。

覆盖目标为逐个必测行为与关键并发命中并比较，复核原生行、分支和翻转缺口。硬件通过要求独立合同成立、全部必测通过、正反对照有效且无未决事务或未解释缺口。报告可保留 FAIL 和 INCOMPLETE，逐项列证据及补测条件。当前尚未执行。

## 端口与假设

clock 上升沿前稳定驱动。单比特输入 reset 异步置位，io_in_valid 提交，io_rightOutFire 通知消费，io_isFlush 同步取消。输出 io_out_valid 限定数据意义。io_in_bits_ 输入与 io_out_bits_ 输出同构，ctrl_fuType 32、ctrl_fuOpType 12、ctrl_rfWen 1、data_src_0/1 各64、robIdx_flag 1、robIdx_value 8、robIdx_isFormer 1、toRF_pdest 8 位。按不透明位串传递，测试序号区分同值事务。无 ready 或 isOlder 可观察，假定空槽或消费时可提交，消费限满槽，其他组合和任意编码只作端口压力。缺少本版父级连线和消费者字段需求，无法证明调度可达性或裁剪完整性。chisel.md 仅作设计意图，以下均待独立确认。

```yaml
kind: design
dut: NewPipelineConnectPipe_2
behavior_groups:
  - id: FG-CANCEL
    behavior: 异步复位与同步冲刷
    source: NewPipelineConnectPipe_2/chisel.md#connect
    responsibility: 本级取消占用，上层生成取消信号
    requirements: [FC-RESET, FC-FLUSH]
  - id: FG-TRANSFER
    behavior: 单槽提交、保留与消费
    source: NewPipelineConnectPipe_2/chisel.md#connect
    responsibility: 本级维持条目身份与数据，消费许可和满槽提交合法性归父级
    requirements: [FC-LOAD, FC-HOLD, FC-POP, FC-SWAP, FC-OVER]
requirements:
  - id: FC-RESET
    statement: 高有效异步复位立即清空
    precondition: 空或满时拉高reset并跨沿保持
    observation: io_out_valid及有效时全部io_out_bits_字段
    timing: 复位断言稳定后及释放后首沿
    source: NewPipelineConnectPipe_2/rtl/NewPipelineConnectPipe_2.sv#posedge-reset
    basis: inferred
    next_action: 补齐9b0eeb0a5整数区接口协议并确认高有效异步复位立即清空的适用条件
  - id: FC-LOAD
    statement: 登记输入并逐位保留九字段
    precondition: 空槽有效输入无消费无冲刷且reset低
    observation: io_out_valid及有效时全部io_out_bits_字段
    timing: 上升沿后稳定采样并追踪至下一空闲沿
    source: NewPipelineConnectPipe_2/chisel.md#connect
    basis: inferred
    next_action: 补齐9b0eeb0a5整数区接口协议并确认登记输入并逐位保留九字段的适用条件
  - id: FC-HOLD
    statement: 空态保持空或满态保持原事务
    precondition: 无输入无消费无冲刷且扰动输入数据且reset低
    observation: io_out_valid及有效时全部io_out_bits_字段
    timing: 上升沿后稳定采样并追踪至下一空闲沿
    source: NewPipelineConnectPipe_2/chisel.md#connect
    basis: inferred
    next_action: 补齐9b0eeb0a5整数区接口协议并确认空态保持空或满态保持原事务的适用条件
  - id: FC-POP
    statement: 消费后清空且不重复交付
    precondition: 满态仅rightOutFire且reset低
    observation: io_out_valid及有效时全部io_out_bits_字段
    timing: 上升沿后稳定采样并追踪至下一空闲沿
    source: NewPipelineConnectPipe_2/chisel.md#connect
    basis: inferred
    next_action: 补齐9b0eeb0a5整数区接口协议并确认消费后清空且不重复交付的适用条件
  - id: FC-SWAP
    statement: 消费旧项并登记不同新项
    precondition: 满态消费与输入并发无冲刷且reset低
    observation: io_out_valid及有效时全部io_out_bits_字段
    timing: 上升沿后稳定采样并追踪至下一空闲沿
    source: NewPipelineConnectPipe_2/chisel.md#connect
    basis: inferred
    next_action: 补齐9b0eeb0a5整数区接口协议并确认消费旧项并登记不同新项的适用条件
  - id: FC-FLUSH
    statement: 丢弃存量及同拍输入且恢复后不重现
    precondition: 空槽冲刷可带输入，满槽冲刷交叉有无输入和消费，reset低
    observation: io_out_valid及有效时全部io_out_bits_字段
    timing: 上升沿后稳定采样并追踪至下一空闲沿
    source: NewPipelineConnectPipe_2/chisel.md#connect
    basis: inferred
    next_action: 补齐9b0eeb0a5整数区接口协议并确认丢弃存量及同拍输入且恢复后不重现的适用条件
  - id: FC-OVER
    statement: 满槽未消费时新输入覆盖旧值
    precondition: 满槽仅输入的端口压力且reset低
    observation: io_out_valid及有效时全部io_out_bits_字段
    timing: 上升沿后稳定采样并追踪至下一空闲沿
    source: NewPipelineConnectPipe_2/chisel.md#connect
    basis: inferred
    next_action: 补齐9b0eeb0a5整数区接口协议并确认满槽未消费时新输入覆盖旧值的适用条件
checkpoints:
  - id: CK-RESET
    requirement: FC-RESET
    stimulus: 复位建空，按需预装A，空或满时拉高reset并跨沿保持，随后排空
    observation: 复位拉高后未到时钟沿及释放后读io_out_valid和有效时九字段，追踪至排空后一拍
    comparison: 输入事务账本预期立即为空，当拍不符即错，排空后禁止额外输出，协议待确认
  - id: CK-LOAD
    requirement: FC-LOAD
    stimulus: 复位建空，按需预装A，空槽有效输入无冲刷，随后排空
    observation: 沿前与本沿稳定后读io_out_valid和有效时九字段，追踪至排空后一拍
    comparison: 输入事务账本预期为新A，当拍不符即错，排空后禁止额外输出，协议待确认
  - id: CK-HOLD
    requirement: FC-HOLD
    stimulus: 复位建空，按需预装A，无输入无消费无冲刷且扰动输入数据，随后排空
    observation: 沿前与本沿稳定后读io_out_valid和有效时九字段，追踪至排空后一拍
    comparison: 输入事务账本预期与前态相同，当拍不符即错，排空后禁止额外输出，协议待确认
  - id: CK-POP
    requirement: FC-POP
    stimulus: 复位建空，按需预装A，满态仅rightOutFire，随后排空
    observation: 沿前与本沿稳定后读io_out_valid和有效时九字段，追踪至排空后一拍
    comparison: 输入事务账本预期为空，当拍不符即错，排空后禁止额外输出，协议待确认
  - id: CK-SWAP
    requirement: FC-SWAP
    stimulus: 复位建空，按需预装A，满态消费与输入并发无冲刷，随后排空
    observation: 沿前与本沿稳定后读io_out_valid和有效时九字段，追踪至排空后一拍
    comparison: 输入事务账本预期仅新B，当拍不符即错，排空后禁止额外输出，协议待确认
  - id: CK-FLUSH
    requirement: FC-FLUSH
    stimulus: 复位建空，按需预装A，空满冲刷并交叉输入和合法消费，随后排空
    observation: 沿前与本沿稳定后读io_out_valid和有效时九字段，追踪至排空后一拍
    comparison: 输入事务账本预期为空，当拍不符即错，排空后禁止额外输出，协议待确认
  - id: CK-OVER
    requirement: FC-OVER
    stimulus: 复位建空，按需预装A，满槽仅输入的端口压力，随后排空
    observation: 沿前与本沿稳定后读io_out_valid和有效时九字段，追踪至排空后一拍
    comparison: 输入事务账本预期仅新B（压力假设），当拍不符即错，排空后禁止额外输出，协议待确认
```
