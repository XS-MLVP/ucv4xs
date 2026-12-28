
# NewPipelineConnectPipe_4 设计规格

## 范围与退出条件

按 NewPipelineConnectPipe_4/README.md 的 public-9b0eeb0a5 DefaultConfig 核对固定生成顶层 NewPipelineConnectPipe_4，仅读取 input_inventory.json 登记的单个 SV。design.md 的 int_region/connect_variant_4 和 pipeToALU2 样本属 public-e716c7658，不能证明当前父级接线。两份输入规格仍为草稿，chisel.md 仅供解释意图。工程入口为 ut_project/env 与 tests。

本层检查单槽有效性和 13 字段共 260 位载荷传递，关注清空与写入冲突、连续替换、保持时串包及取消后重现。父级负责操作编码、调度许可、年龄选择和消费事件生成。导出接口缺少 ready 与 isOlder，满槽覆盖的生产可达性待确认。任意位型只作传输压力。

功能覆盖目标为逐项触发控制历史及有效载荷边界并完成独立比较，配对错误对照应被拒绝。按任务门槛复核行、分支、翻转及每个缺口，不自行设百分比。硬件通过要求本基线真实回归全部必测项有独立依据、时序和字段检查通过、事务逐笔消费或取消、覆盖达标且无未决必测缺口。报告交付允许如实列出 FAIL 和 INCOMPLETE，附运行定位、缺证与关闭动作。当前尚未构建或测试。

输入 clock 上升沿更新，reset 高有效异步清空资格。io_in_valid、io_rightOutFire、io_isFlush 和 io_out_valid 各一位，前三者为输入。io_in_bits_ 输入和 io_out_bits_ 输出同构，ctrl_fuType/ctrl_fuOpType 为 32/12 位，ctrl_rfWen、ctrl_fpWen、ctrl_fflagsWen 各一位，ctrl_frm 三位，data_src_0、data_src_1、data_imm 各 64 位，robIdx_flag/value/isFormer 为 1/8/1 位，toRF_pdest 八位。有效时逐字段比对，空槽不解释残值。以接受序号区分同 ROB 标签事务。

```yaml
kind: design
dut: NewPipelineConnectPipe_4
behavior_groups:
- id: FG-CLEAR
  behavior: 清空与取消
  source: NewPipelineConnectPipe_4/rtl/NewPipelineConnectPipe_4.sv
  responsibility: 本层检查清空与取消的输出，父级决定发射和消费合法性
  requirements:
  - FC-RESET
  - FC-FLUSH
- id: FG-TRANSFER
  behavior: 单槽交接与驻留
  source: NewPipelineConnectPipe_4/rtl/NewPipelineConnectPipe_4.sv
  responsibility: 本层检查单槽交接与驻留的输出，父级决定发射和消费合法性
  requirements:
  - FC-LOAD
  - FC-HOLD
  - FC-POP
- id: FG-PERMIT
  behavior: 满槽写入边界
  source: NewPipelineConnectPipe_4/rtl/NewPipelineConnectPipe_4.sv
  responsibility: 本层检查满槽写入边界的输出，父级决定发射和消费合法性
  requirements:
  - FC-OVER
requirements:
- id: FC-RESET
  statement: 复位清空槽且释放后无旧包
  precondition: 空或占用时拉高 reset
  timing: 异步稳定后及释放后首个空闲沿
  observation: io_out_valid 为零
  source: NewPipelineConnectPipe_4/rtl/NewPipelineConnectPipe_4.sv
  basis: inferred
  next_action: 补充 9b0eeb0a5 父级发射许可与单槽接口协议，重启核对复位清空槽且释放后无旧包
- id: FC-LOAD
  statement: 新包完整进入槽，消费同时写入时保留新包
  precondition: 无复位或冲刷，空槽或旧包消费时输入有效
  timing: 上升沿后立即可见
  observation: io_out_valid 为一且十三字段等于本沿输入
  source: NewPipelineConnectPipe_4/rtl/NewPipelineConnectPipe_4.sv
  basis: inferred
  next_action: 补充 9b0eeb0a5 父级发射许可与单槽接口协议，重启核对新包完整进入槽，消费同时写入时保留新包
- id: FC-HOLD
  statement: 保持原资格及有效载荷
  precondition: 无复位、冲刷、输入和消费
  timing: 每个空闲上升沿后
  observation: io_out_valid 与沿前一致，有效时十三字段不变
  source: NewPipelineConnectPipe_4/rtl/NewPipelineConnectPipe_4.sv
  basis: inferred
  next_action: 补充 9b0eeb0a5 父级发射许可与单槽接口协议，重启核对保持原资格及有效载荷
- id: FC-POP
  statement: 消费移除唯一旧包且不重复输出
  precondition: 满槽仅 io_rightOutFire 高
  timing: 消费沿后及下一空闲沿
  observation: io_out_valid 清零，无重复资格
  source: NewPipelineConnectPipe_4/rtl/NewPipelineConnectPipe_4.sv
  basis: inferred
  next_action: 补充 9b0eeb0a5 父级发射许可与单槽接口协议，重启核对消费移除唯一旧包且不重复输出
- id: FC-FLUSH
  statement: 清空资格，压过同沿写入和消费
  precondition: 无复位且 io_isFlush 高
  timing: 冲刷沿后及随后空闲沿
  observation: io_out_valid 清零，无被取消包
  source: NewPipelineConnectPipe_4/rtl/NewPipelineConnectPipe_4.sv
  basis: inferred
  next_action: 补充 9b0eeb0a5 父级发射许可与单槽接口协议，重启核对清空资格，压过同沿写入和消费
- id: FC-OVER
  statement: 未消费满槽接收新包是否许可待定，候选为替换
  precondition: 满槽无消费无清空且输入有效，仅端口压力
  timing: 写入沿后
  observation: 观察 io_out_valid 及新旧载荷身份，不作合法性结论
  source: NewPipelineConnectPipe_4/rtl/NewPipelineConnectPipe_4.sv
  basis: open
  next_action: 补充 9b0eeb0a5 父级发射许可与单槽接口协议，重启核对未消费满槽接收新包是否许可待定，候选为替换
checkpoints:
- id: CK-RESET
  requirement: FC-RESET
  stimulus: 装入A后在两沿之间置复位再释放
  observation: 异步稳定后及释放后首个空闲沿采样 io_out_valid 及有效包全字段
  comparison: 按输入顺序维护单槽事务账本，io_out_valid 为零。指定相位即判缺失，末尾排空并查一拍无残留。协议待确认。
- id: CK-LOAD
  requirement: FC-LOAD
  stimulus: 空槽装A再消费并写互补B
  observation: 上升沿后立即可见采样 io_out_valid 及有效包全字段
  comparison: 按输入顺序维护单槽事务账本，io_out_valid 为一且十三字段等于本沿输入。指定相位即判缺失，末尾排空并查一拍无残留。协议待确认。
- id: CK-HOLD
  requirement: FC-HOLD
  stimulus: 空槽等待或装A后撤有效并扰动数据两拍
  observation: 每个空闲上升沿后采样 io_out_valid 及有效包全字段
  comparison: 按输入顺序维护单槽事务账本，io_out_valid 与沿前一致，有效时十三字段不变。指定相位即判缺失，末尾排空并查一拍无残留。协议待确认。
- id: CK-POP
  requirement: FC-POP
  stimulus: 装A后单独消费再等待
  observation: 消费沿后及下一空闲沿采样 io_out_valid 及有效包全字段
  comparison: 按输入顺序维护单槽事务账本，io_out_valid 清零，无重复资格。指定相位即判缺失，末尾排空并查一拍无残留。协议待确认。
- id: CK-FLUSH
  requirement: FC-FLUSH
  stimulus: 装A后冲刷，交叉写B及消费
  observation: 冲刷沿后及随后空闲沿采样 io_out_valid 及有效包全字段
  comparison: 按输入顺序维护单槽事务账本，io_out_valid 清零，无被取消包。指定相位即判缺失，末尾排空并查一拍无残留。协议待确认。
- id: CK-OVER
  requirement: FC-OVER
  stimulus: 装A后无消费写B，许可待确认
  observation: 写入沿后采样 io_out_valid 及有效包全字段
  comparison: 按输入顺序维护单槽事务账本，观察 io_out_valid 及新旧载荷身份，不作合法性结论。指定相位即判缺失，末尾排空并查一拍无残留。协议待确认。
```
