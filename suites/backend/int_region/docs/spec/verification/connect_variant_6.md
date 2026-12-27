
# NewPipelineConnectPipe_6 验证规格

待测。上游在上升沿前稳定 io_in_valid 和 io_in_bits，接收端用单周期 io_rightOutFire 消费。无许可端口，暂限空槽或消费同拍送新事务。model 按输入快照维护单项账本，checker 沿前查旧项，沿后查占用及有效时13字段，结束排空两拍。coverage 按场景记录控制组合。不同源值和互补载荷区分串线、旧值和漏写，零与全一只作位域压力，不穷举指令编码。空消费及满槽强写生产合法性待 intRegion 负责人提供接线和许可协议。

```yaml
kind: verification
dut: NewPipelineConnectPipe_6
behavior_matrix:
- id: M-RESET-0
  scenario: S-RESET
  checkpoint: CK-RESET
  outcome: 异步清空
  status: planned
- id: M-RESET-1
  scenario: S-RESET
  checkpoint: CK-RESET
  outcome: 释放无复活
  status: planned
- id: M-LOAD-0
  scenario: S-LOAD
  checkpoint: CK-LOAD
  outcome: 沿后有效
  status: planned
- id: M-LOAD-1
  scenario: S-LOAD
  checkpoint: CK-LOAD
  outcome: 完整载荷
  status: planned
- id: M-HOLD-0
  scenario: S-HOLD
  checkpoint: CK-HOLD
  outcome: 占用不变
  status: planned
- id: M-HOLD-1
  scenario: S-HOLD
  checkpoint: CK-HOLD
  outcome: 有效数据稳定
  status: planned
- id: M-POP-0
  scenario: S-POP
  checkpoint: CK-POP
  outcome: 沿前旧项身份
  status: planned
- id: M-POP-1
  scenario: S-POP
  checkpoint: CK-POP
  outcome: 消费后无重复
  status: planned
- id: M-SWAP-0
  scenario: S-SWAP
  checkpoint: CK-SWAP
  outcome: 交付A
  status: planned
- id: M-SWAP-1
  scenario: S-SWAP
  checkpoint: CK-SWAP
  outcome: 接续B
  status: planned
- id: M-FLUSH-0
  scenario: S-FLUSH
  checkpoint: CK-FLUSH
  outcome: 当沿失效
  status: planned
- id: M-FLUSH-1
  scenario: S-FLUSH
  checkpoint: CK-FLUSH
  outcome: 取消项不复现
  status: planned
- id: M-OVER-0
  scenario: S-OVER
  checkpoint: CK-OVER
  outcome: 满槽写入归属
  status: gap
  reason: 父级需补满槽覆盖许可合同并重启复核，之后确定A或B
scenarios:
- id: S-RESET
  requirement: FC-RESET
  stimulus: 上游经 io_in_valid 与 io_in_bits 单拍送数，接收端以 io_rightOutFire 标记消费。空或满时 reset 拉高。在两沿间置位并跨沿保持，同时送B
  expected: 立即为空，释放后空两拍。除压力探针外按单槽事务账本当拍判丢失，消费或取消后再查两空拍无重复。
  oracle: 单槽事务守恒与上游输入历史，取消优先级为候选假设，待本版协议确认
  completion: 异步置位后及释放后空拍检查io_out_valid 及有效时全部 io_out_bits 字段和事务顺序。消费或取消后再查两空拍无重复
  status: active
- id: S-LOAD
  requirement: FC-LOAD
  stimulus: 上游经 io_in_valid 与 io_in_bits 单拍送数，接收端以 io_rightOutFire 标记消费。空槽且 io_in_valid=1、io_rightOutFire=0，无复位和冲刷。送具有不同源操作数的A
  expected: 本沿后须见输入快照A，逐位相等。除压力探针外按单槽事务账本当拍判丢失，消费或取消后再查两空拍无重复。
  oracle: 单槽事务守恒与上游输入历史，取消优先级为候选假设，待本版协议确认
  completion: 上升沿后检查io_out_valid 及有效时全部 io_out_bits 字段和事务顺序。消费或取消后再查两空拍无重复
  status: active
- id: S-HOLD
  requirement: FC-HOLD
  stimulus: 上游经 io_in_valid 与 io_in_bits 单拍送数，接收端以 io_rightOutFire 标记消费。无输入无消费，输入数据可扰动，无复位和冲刷。连续三拍扰动无效输入
  expected: 逐拍与扰动前占用及有效快照相同。除压力探针外按单槽事务账本当拍判丢失，消费或取消后再查两空拍无重复。
  oracle: 单槽事务守恒与上游输入历史，取消优先级为候选假设，待本版协议确认
  completion: 每个等待沿后检查io_out_valid 及有效时全部 io_out_bits 字段和事务顺序。消费或取消后再查两空拍无重复
  status: active
- id: S-POP
  requirement: FC-POP
  stimulus: 上游经 io_in_valid 与 io_in_bits 单拍送数，接收端以 io_rightOutFire 标记消费。满槽 rightOutFire 且无输入，无复位和冲刷。先装A再单拍消费
  expected: 沿前为A，沿后立即为空。除压力探针外按单槽事务账本当拍判丢失，消费或取消后再查两空拍无重复。
  oracle: 单槽事务守恒与上游输入历史，取消优先级为候选假设，待本版协议确认
  completion: 消费沿前后与下一空拍检查io_out_valid 及有效时全部 io_out_bits 字段和事务顺序。消费或取消后再查两空拍无重复
  status: active
- id: S-SWAP
  requirement: FC-SWAP
  stimulus: 上游经 io_in_valid 与 io_in_bits 单拍送数，接收端以 io_rightOutFire 标记消费。满槽消费同时有效输入，无复位和冲刷。先装A再送互补B
  expected: 沿前A沿后B，均按输入快照逐字段核对。除压力探针外按单槽事务账本当拍判丢失，消费或取消后再查两空拍无重复。
  oracle: 单槽事务守恒与上游输入历史，取消优先级为候选假设，待本版协议确认
  completion: 沿前旧值，沿后新值检查io_out_valid 及有效时全部 io_out_bits 字段和事务顺序。消费或取消后再查两空拍无重复
  status: active
- id: S-FLUSH
  requirement: FC-FLUSH
  stimulus: 上游经 io_in_valid 与 io_in_bits 单拍送数，接收端以 io_rightOutFire 标记消费。非复位时 isFlush，可并发消费或输入。分别空槽及装A后冲刷并送B
  expected: 本沿后为空，后续空拍无A或B。除压力探针外按单槽事务账本当拍判丢失，消费或取消后再查两空拍无重复。
  oracle: 单槽事务守恒与上游输入历史，取消优先级为候选假设，待本版协议确认
  completion: 冲刷沿后至重新接收检查io_out_valid 及有效时全部 io_out_bits 字段和事务顺序。消费或取消后再查两空拍无重复
  status: active
- id: S-OVER
  requirement: FC-OVER
  stimulus: 上游经 io_in_valid 与 io_in_bits 单拍送数，接收端以 io_rightOutFire 标记消费。满槽无消费仍给有效输入，仅端口压力，无复位和冲刷。装A后强送B
  expected: 记录A或B或其他，待父级许可协议确认，不能据此判硬件通过。除压力探针外按单槽事务账本当拍判丢失，消费或取消后再查两空拍无重复。
  oracle: 单槽事务守恒与上游输入历史，取消优先级为候选假设，待本版协议确认
  completion: 上升沿前后检查io_out_valid 及有效时全部 io_out_bits 字段和事务顺序。消费或取消后再查两空拍无重复
  status: deferred
  reason: 父级需补满槽覆盖许可合同并重启复核，之后确定A或B
```
