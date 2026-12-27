
# NewPipelineConnectPipe_2 验证规格

按空满历史交叉提交、消费与冲刷。复位在时钟间断言并跨沿，保持跨多拍扰动无效输入，交替不同源操作数及全零全一检测串线与截位。数据仅透明传递，按位抽样，无需枚举全部位串。满槽无消费提交仅作压力。复位和冲刷后重新提交以识别旧值复现。所有场景待执行。

```yaml
kind: verification
dut: NewPipelineConnectPipe_2
behavior_matrix:
- id: M-RESET-V
  scenario: S-RESET
  checkpoint: CK-RESET
  outcome: 高有效异步复位立即清空的当拍有效性
  status: planned
- id: M-RESET-E
  scenario: S-RESET
  checkpoint: CK-RESET
  outcome: 结束后无额外响应
  status: planned
- id: M-RESET-P
  scenario: S-RESET
  checkpoint: CK-RESET
  outcome: 父级协议独立确认
  status: out-of-domain
  reason: 父级接线及异步复位约定属于整数区接口规格负责人；提供 public-9b0eeb0a5 DefaultConfig 父级连线与独立接口协议后复核 FC-RESET。本 DUT 端口不能独立确认该协议，缺口继续使交付为 INCOMPLETE。
- id: M-LOAD-V
  scenario: S-LOAD
  checkpoint: CK-LOAD
  outcome: 登记输入并逐位保留九字段的当拍有效性
  status: planned
- id: M-LOAD-D
  scenario: S-LOAD
  checkpoint: CK-LOAD
  outcome: 存活事务九字段逐位一致
  status: planned
- id: M-LOAD-E
  scenario: S-LOAD
  checkpoint: CK-LOAD
  outcome: 结束后无额外响应
  status: planned
- id: M-LOAD-P
  scenario: S-LOAD
  checkpoint: CK-LOAD
  outcome: 父级协议独立确认
  status: out-of-domain
  reason: 父级提交许可及九字段约定属于整数区接口规格负责人；提供 public-9b0eeb0a5 DefaultConfig 父级连线与独立接口协议后复核 FC-LOAD。本 DUT 端口不能独立确认该协议，缺口继续使交付为 INCOMPLETE。
- id: M-HOLD-V
  scenario: S-HOLD
  checkpoint: CK-HOLD
  outcome: 空态保持空或满态保持原事务的当拍有效性
  status: planned
- id: M-HOLD-D
  scenario: S-HOLD
  checkpoint: CK-HOLD
  outcome: 存活事务九字段逐位一致
  status: planned
- id: M-HOLD-E
  scenario: S-HOLD
  checkpoint: CK-HOLD
  outcome: 结束后无额外响应
  status: planned
- id: M-HOLD-P
  scenario: S-HOLD
  checkpoint: CK-HOLD
  outcome: 父级协议独立确认
  status: out-of-domain
  reason: 父级保持许可约定属于整数区接口规格负责人；提供 public-9b0eeb0a5 DefaultConfig 父级连线与独立接口协议后复核 FC-HOLD。本 DUT 端口不能独立确认该协议，缺口继续使交付为 INCOMPLETE。
- id: M-POP-V
  scenario: S-POP
  checkpoint: CK-POP
  outcome: 消费后清空且不重复交付的当拍有效性
  status: planned
- id: M-POP-E
  scenario: S-POP
  checkpoint: CK-POP
  outcome: 结束后无额外响应
  status: planned
- id: M-POP-P
  scenario: S-POP
  checkpoint: CK-POP
  outcome: 父级协议独立确认
  status: out-of-domain
  reason: 父级消费通知时序属于整数区接口规格负责人；提供 public-9b0eeb0a5 DefaultConfig 父级连线与独立接口协议后复核 FC-POP。本 DUT 端口不能独立确认该协议，缺口继续使交付为 INCOMPLETE。
- id: M-SWAP-V
  scenario: S-SWAP
  checkpoint: CK-SWAP
  outcome: 消费旧项并登记不同新项的当拍有效性
  status: planned
- id: M-SWAP-D
  scenario: S-SWAP
  checkpoint: CK-SWAP
  outcome: 存活事务九字段逐位一致
  status: planned
- id: M-SWAP-E
  scenario: S-SWAP
  checkpoint: CK-SWAP
  outcome: 结束后无额外响应
  status: planned
- id: M-SWAP-P
  scenario: S-SWAP
  checkpoint: CK-SWAP
  outcome: 父级协议独立确认
  status: out-of-domain
  reason: 父级并发消费与提交许可属于整数区接口规格负责人；提供 public-9b0eeb0a5 DefaultConfig 父级连线与独立接口协议后复核 FC-SWAP。本 DUT 端口不能独立确认该协议，缺口继续使交付为 INCOMPLETE。
- id: M-FLUSH-V
  scenario: S-FLUSH
  checkpoint: CK-FLUSH
  outcome: 丢弃存量及同拍输入且恢复后不重现的当拍有效性
  status: planned
- id: M-FLUSH-E
  scenario: S-FLUSH
  checkpoint: CK-FLUSH
  outcome: 结束后无额外响应
  status: planned
- id: M-FLUSH-P
  scenario: S-FLUSH
  checkpoint: CK-FLUSH
  outcome: 父级协议独立确认
  status: out-of-domain
  reason: 父级冲刷生成及优先级约定属于整数区接口规格负责人；提供 public-9b0eeb0a5 DefaultConfig 父级连线与独立接口协议后复核 FC-FLUSH。本 DUT 端口不能独立确认该协议，缺口继续使交付为 INCOMPLETE。
- id: M-OVER-V
  scenario: S-OVER
  checkpoint: CK-OVER
  outcome: 满槽未消费时新输入覆盖旧值的当拍有效性
  status: planned
- id: M-OVER-D
  scenario: S-OVER
  checkpoint: CK-OVER
  outcome: 存活事务九字段逐位一致
  status: planned
- id: M-OVER-E
  scenario: S-OVER
  checkpoint: CK-OVER
  outcome: 结束后无额外响应
  status: planned
- id: M-OVER-P
  scenario: S-OVER
  checkpoint: CK-OVER
  outcome: 父级协议独立确认
  status: out-of-domain
  reason: 父级满态提交许可属于整数区接口规格负责人；提供 public-9b0eeb0a5 DefaultConfig 父级连线与独立接口协议后复核 FC-OVER。本 DUT 端口不能独立确认该协议，缺口继续使交付为 INCOMPLETE。
scenarios:
- id: S-RESET
  requirement: FC-RESET
  stimulus: 上游复位建空，满态先以io_in_valid送A，空或满时拉高reset并跨沿保持，按需以io_in_bits送互补B，下游以io_rightOutFire单拍消费
  expected: 高有效异步复位立即清空
  oracle: 按单槽事务生命周期从输入序列预先列出存活身份，高有效异步复位立即清空为待确认假设
  completion: 下游复位拉高后沿前及上升沿后检查io_out_valid及有效九字段，消费余项后再等一拍必须为空
  status: active
- id: S-LOAD
  requirement: FC-LOAD
  stimulus: 上游复位建空，满态先以io_in_valid送A，空槽有效输入无冲刷，按需以io_in_bits送互补B，下游以io_rightOutFire单拍消费
  expected: 登记输入并逐位保留九字段
  oracle: 按单槽事务生命周期从输入序列预先列出存活身份，登记输入并逐位保留九字段为待确认假设
  completion: 下游在上升沿后检查io_out_valid及有效九字段，消费余项后再等一拍必须为空
  status: active
- id: S-HOLD
  requirement: FC-HOLD
  stimulus: 上游复位建空，满态先以io_in_valid送A，无输入无消费无冲刷且扰动输入数据，按需以io_in_bits送互补B，下游以io_rightOutFire单拍消费
  expected: 空态保持空或满态保持原事务
  oracle: 按单槽事务生命周期从输入序列预先列出存活身份，空态保持空或满态保持原事务为待确认假设
  completion: 下游在上升沿后检查io_out_valid及有效九字段，消费余项后再等一拍必须为空
  status: active
- id: S-POP
  requirement: FC-POP
  stimulus: 上游复位建空，满态先以io_in_valid送A，满态仅rightOutFire，按需以io_in_bits送互补B，下游以io_rightOutFire单拍消费
  expected: 消费后清空且不重复交付
  oracle: 按单槽事务生命周期从输入序列预先列出存活身份，消费后清空且不重复交付为待确认假设
  completion: 下游在上升沿后检查io_out_valid及有效九字段，消费余项后再等一拍必须为空
  status: active
- id: S-SWAP
  requirement: FC-SWAP
  stimulus: 上游复位建空，满态先以io_in_valid送A，满态消费与输入并发无冲刷，按需以io_in_bits送互补B，下游以io_rightOutFire单拍消费
  expected: 消费旧项并登记不同新项
  oracle: 按单槽事务生命周期从输入序列预先列出存活身份，消费旧项并登记不同新项为待确认假设
  completion: 下游在上升沿后检查io_out_valid及有效九字段，消费余项后再等一拍必须为空
  status: active
- id: S-FLUSH
  requirement: FC-FLUSH
  stimulus: 上游复位建空，满态先以io_in_valid送A，空满冲刷并交叉输入和合法消费，按需以io_in_bits送互补B，下游以io_rightOutFire单拍消费
  expected: 丢弃存量及同拍输入且恢复后不重现
  oracle: 按单槽事务生命周期从输入序列预先列出存活身份，丢弃存量及同拍输入且恢复后不重现为待确认假设
  completion: 下游在上升沿后检查io_out_valid及有效九字段，消费余项后再等一拍必须为空
  status: active
- id: S-OVER
  requirement: FC-OVER
  stimulus: 上游复位建空，满态先以io_in_valid送A，满槽仅输入的端口压力，按需以io_in_bits送互补B，下游以io_rightOutFire单拍消费
  expected: 满槽未消费时新输入覆盖旧值
  oracle: 按单槽事务生命周期从输入序列预先列出存活身份，满槽未消费时新输入覆盖旧值为待确认假设
  completion: 下游在上升沿后检查io_out_valid及有效九字段，消费余项后再等一拍必须为空
  status: active
```
