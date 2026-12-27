
# NewPipelineConnectPipe_4 验证规格

以下均待测。用空槽和已占用历史区分无条件清空与保持，用互补位型及不同源操作数检测截断和字段互换。260 位空间按位边界抽样，不穷举指令。按单槽假设开展条件性比较，生产合法域和独立协议缺口覆盖全部场景，硬件结论保持 INCOMPLETE。

```yaml
kind: verification
dut: NewPipelineConnectPipe_4
behavior_matrix:
- id: M-RESET-0
  scenario: S-RESET
  checkpoint: CK-RESET
  outcome: 复位异步失效
  status: planned
- id: M-RESET-1
  scenario: S-RESET
  checkpoint: CK-RESET
  outcome: 释放无复现
  status: planned
- id: M-LOAD-0
  scenario: S-LOAD
  checkpoint: CK-LOAD
  outcome: 装入及替换沿后有效
  status: planned
- id: M-LOAD-1
  scenario: S-LOAD
  checkpoint: CK-LOAD
  outcome: 每笔十三字段一致
  status: planned
- id: M-HOLD-0
  scenario: S-HOLD
  checkpoint: CK-HOLD
  outcome: 每拍资格保持
  status: planned
- id: M-HOLD-1
  scenario: S-HOLD
  checkpoint: CK-HOLD
  outcome: 有效数据保持
  status: planned
- id: M-POP-0
  scenario: S-POP
  checkpoint: CK-POP
  outcome: 消费后失效
  status: planned
- id: M-POP-1
  scenario: S-POP
  checkpoint: CK-POP
  outcome: 下一拍无重复
  status: planned
- id: M-FLUSH-0
  scenario: S-FLUSH
  checkpoint: CK-FLUSH
  outcome: 冲刷优先失效
  status: planned
- id: M-FLUSH-1
  scenario: S-FLUSH
  checkpoint: CK-FLUSH
  outcome: 取消无复现
  status: planned
- id: M-OVER-0
  scenario: S-OVER
  checkpoint: CK-OVER
  outcome: 覆盖许可及旧包终态
  status: gap
  reason: 需接口负责人补齐满槽发射许可和旧包终态，重新核对后执行
scenarios:
- id: S-RESET
  requirement: FC-RESET
  stimulus: 生产者在复位释放后通过 io_in_valid 和 io_in_bits 单拍送包，满槽时沿间拉高 reset 再释放
  expected: 复位清空槽且释放后无旧包
  oracle: 单槽抽象账本仅使用输入事件序号和载荷快照，取消销账，先取旧再存新。协议假设待确认
  completion: 接收端于异步稳定后及释放后首个空闲沿检查 io_out_valid 为零，存活包仅消费一次，清账后再查空一拍
  status: active
- id: S-LOAD
  requirement: FC-LOAD
  stimulus: 生产者在复位释放后通过 io_in_valid 和 io_in_bits 单拍送包，空槽装 A，随后 io_rightOutFire 与互补 B 同沿
  expected: 新包完整进入槽，消费同时写入时保留新包
  oracle: 单槽抽象账本仅使用输入事件序号和载荷快照，取消销账，先取旧再存新。协议假设待确认
  completion: 接收端于上升沿后立即可见检查 io_out_valid 为一且十三字段等于本沿输入，存活包仅消费一次，清账后再查空一拍
  status: active
- id: S-HOLD
  requirement: FC-HOLD
  stimulus: 生产者在复位释放后通过 io_in_valid 和 io_in_bits 单拍送包，空槽等待，装 A 后撤有效扰动载荷两拍
  expected: 保持原资格及有效载荷
  oracle: 单槽抽象账本仅使用输入事件序号和载荷快照，取消销账，先取旧再存新。协议假设待确认
  completion: 接收端于每个空闲上升沿后检查 io_out_valid 与沿前一致，有效时十三字段不变，存活包仅消费一次，清账后再查空一拍
  status: active
- id: S-POP
  requirement: FC-POP
  stimulus: 生产者在复位释放后通过 io_in_valid 和 io_in_bits 单拍送包，装 A 后单拍 io_rightOutFire
  expected: 消费移除唯一旧包且不重复输出
  oracle: 单槽抽象账本仅使用输入事件序号和载荷快照，取消销账，先取旧再存新。协议假设待确认
  completion: 接收端于消费沿后及下一空闲沿检查 io_out_valid 清零，无重复资格，存活包仅消费一次，清账后再查空一拍
  status: active
- id: S-FLUSH
  requirement: FC-FLUSH
  stimulus: 生产者在复位释放后通过 io_in_valid 和 io_in_bits 单拍送包，装 A 后脉冲 io_isFlush，交叉同拍 B 与 io_rightOutFire
  expected: 清空资格，压过同沿写入和消费
  oracle: 单槽抽象账本仅使用输入事件序号和载荷快照，取消销账，先取旧再存新。协议假设待确认
  completion: 接收端于冲刷沿后及随后空闲沿检查 io_out_valid 清零，无被取消包，存活包仅消费一次，清账后再查空一拍
  status: active
- id: S-OVER
  requirement: FC-OVER
  stimulus: 生产者在复位释放后通过 io_in_valid 和 io_in_bits 单拍送包，满槽不消费再写 B
  expected: 未消费满槽接收新包是否许可待定，候选为替换
  oracle: 单槽抽象账本仅使用输入事件序号和载荷快照，取消销账，先取旧再存新。协议假设待确认
  completion: 接收端于写入沿后检查 观察 io_out_valid 及新旧载荷身份，不作合法性结论，存活包仅消费一次，清账后再查空一拍
  status: deferred
  reason: 需接口负责人补齐满槽发射许可和旧包终态，重新核对后执行
```
