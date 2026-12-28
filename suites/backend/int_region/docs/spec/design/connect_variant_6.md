
# NewPipelineConnectPipe_6 设计规格

本轮按 NewPipelineConnectPipe_6/README.md 的 public-9b0eeb0a5 DefaultConfig 验收 int_region/connect_variant_6。design.md 的 public-e716c7658 pipeToALU3 仅为历史切点样本。以 input_inventory.json 登记的单一 SV top 为界，检查单槽有效状态、13 个载荷字段传递、消费与替换、冲刷和复位。上游调度许可、下游执行与 ROB 年龄判定由父级负责。chisel.md 只提供意图，ready 和 isOlder 在此变体不可见，不能据此确认满槽覆盖合法。重点防范同拍丢失、旧值复现及字段错配。

目标为每个必测行为和关键并发均有真实命中、独立预期、逐拍比较及终态证据，正反对照能区分错误，复核原生行、分支、翻转缺口。硬件通过要求本基线真实回归满足上述目标且无未决必测项或失败。报告可披露 FAIL 或 INCOMPLETE，列明缺证、责任和复验条件。当前尚未执行。

clock、异步高有效 reset、io_in_valid、io_rightOutFire、io_isFlush 均为单比特输入，io_out_valid 为单比特输出。io_in_bits_ 输入与 io_out_bits_ 输出逐项同宽，ctrl_fuType/ctrl_fuOpType/ctrl_rfWen/ctrl_vlWen 为 32/12/1/1，data_src_0/data_src_1/data_vl/data_imm 为 64/64/8/64，robIdx_flag/value/isFormer 为 1/8/1，toRF_pdest/pdestVl 为 8/5。无效拍不判载荷。空槽消费及编码可达性缺父级证据。

```yaml
kind: design
dut: NewPipelineConnectPipe_6
behavior_groups:
- id: FG-CANCEL
  behavior: 复位与冲刷取消
  responsibility: 清除有效性，上游负责冲刷决策
  source: NewPipelineConnectPipe_6/chisel.md#NewPipelineConnect.connect
  requirements:
  - FC-RESET
  - FC-FLUSH
- id: FG-TRANSFER
  behavior: 单槽保存和交付
  responsibility: 维持数据一致及交接顺序，下游负责消费许可
  source: NewPipelineConnectPipe_6/chisel.md#NewPipelineConnect.connect
  requirements:
  - FC-LOAD
  - FC-HOLD
  - FC-POP
  - FC-SWAP
- id: FG-PRESSURE
  behavior: 满槽写冲突
  responsibility: 记录替换结果，父级确认可达性
  source: NewPipelineConnectPipe_6/chisel.md#NewPipelineConnect.connect
  requirements:
  - FC-OVER
requirements:
- id: FC-RESET
  statement: 异步清除 io_out_valid，复位期间输入不产生释放后响应
  precondition: 空或满时 reset 拉高
  timing: 异步置位后及释放后空拍
  observation: io_out_valid 及有效时全部 io_out_bits 字段和事务顺序
  source: NewPipelineConnectPipe_6/chisel.md#NewPipelineConnect.connect
  basis: inferred
  next_action: 补齐本基线 intRegion 生产许可及 ALU3 接收、取消时序协议，重启核对取消槽内事务，释放后不得复活
- id: FC-LOAD
  statement: 保存输入全字段并标有效
  precondition: 空槽且 io_in_valid=1、io_rightOutFire=0，无复位和冲刷
  timing: 上升沿后
  observation: io_out_valid 及有效时全部 io_out_bits 字段和事务顺序
  source: NewPipelineConnectPipe_6/chisel.md#NewPipelineConnect.connect
  basis: inferred
  next_action: 补齐本基线 intRegion 生产许可及 ALU3 接收、取消时序协议，重启核对保存输入全字段并标有效
- id: FC-HOLD
  statement: 保持占用和原载荷，空槽保持空
  precondition: 无输入无消费，输入数据可扰动，无复位和冲刷
  timing: 每个等待沿后
  observation: io_out_valid 及有效时全部 io_out_bits 字段和事务顺序
  source: NewPipelineConnectPipe_6/chisel.md#NewPipelineConnect.connect
  basis: inferred
  next_action: 补齐本基线 intRegion 生产许可及 ALU3 接收、取消时序协议，重启核对保持占用和原载荷，空槽保持空
- id: FC-POP
  statement: 仅移除当前条目，不再返回
  precondition: 满槽 rightOutFire 且无输入，无复位和冲刷
  timing: 消费沿前后与下一空拍
  observation: io_out_valid 及有效时全部 io_out_bits 字段和事务顺序
  source: NewPipelineConnectPipe_6/chisel.md#NewPipelineConnect.connect
  basis: inferred
  next_action: 补齐本基线 intRegion 生产许可及 ALU3 接收、取消时序协议，重启核对仅移除当前条目，不再返回
- id: FC-SWAP
  statement: 交付旧条目并接续新条目
  precondition: 满槽消费同时有效输入，无复位和冲刷
  timing: 沿前旧值，沿后新值
  observation: io_out_valid 及有效时全部 io_out_bits 字段和事务顺序
  source: NewPipelineConnectPipe_6/chisel.md#NewPipelineConnect.connect
  basis: inferred
  next_action: 补齐本基线 intRegion 生产许可及 ALU3 接收、取消时序协议，重启核对交付旧条目并接续新条目
- id: FC-FLUSH
  statement: 冲刷后 io_out_valid=0，旧项及并发新输入均不得在后续空拍出现
  precondition: 非复位时 isFlush，可并发消费或输入
  timing: 冲刷沿后至重新接收
  observation: io_out_valid 及有效时全部 io_out_bits 字段和事务顺序
  source: NewPipelineConnectPipe_6/chisel.md#NewPipelineConnect.connect
  basis: inferred
  next_action: 补齐本基线 intRegion 生产许可及 ALU3 接收、取消时序协议，重启核对取消旧条目和并发输入
- id: FC-OVER
  statement: 未消费时新输入能否替换旧条目待定
  precondition: 满槽无消费仍给有效输入，仅端口压力，无复位和冲刷
  timing: 上升沿前后
  observation: io_out_valid 及有效时全部 io_out_bits 字段和事务顺序
  source: NewPipelineConnectPipe_6/chisel.md#NewPipelineConnect.connect
  basis: open
  next_action: 补齐本基线 intRegion 生产许可及 ALU3 接收、取消时序协议，重启核对未消费时新输入能否替换旧条目待定
checkpoints:
- id: CK-RESET
  requirement: FC-RESET
  stimulus: 空或满时 reset 拉高。在两沿间置位并跨沿保持，同时送B
  observation: 异步置位后及释放后空拍检查io_out_valid 及有效时全部 io_out_bits 字段和事务顺序
  comparison: 立即为空，释放后空两拍。除压力探针外按单槽事务账本当拍判丢失，消费或取消后再查两空拍无重复。
- id: CK-LOAD
  requirement: FC-LOAD
  stimulus: 空槽且 io_in_valid=1、io_rightOutFire=0，无复位和冲刷。送具有不同源操作数的A
  observation: 上升沿后检查io_out_valid 及有效时全部 io_out_bits 字段和事务顺序
  comparison: 本沿后须见输入快照A，逐位相等。除压力探针外按单槽事务账本当拍判丢失，消费或取消后再查两空拍无重复。
- id: CK-HOLD
  requirement: FC-HOLD
  stimulus: 无输入无消费，输入数据可扰动，无复位和冲刷。连续三拍扰动无效输入
  observation: 每个等待沿后检查io_out_valid 及有效时全部 io_out_bits 字段和事务顺序
  comparison: 逐拍与扰动前占用及有效快照相同。除压力探针外按单槽事务账本当拍判丢失，消费或取消后再查两空拍无重复。
- id: CK-POP
  requirement: FC-POP
  stimulus: 满槽 rightOutFire 且无输入，无复位和冲刷。先装A再单拍消费
  observation: 消费沿前后与下一空拍检查io_out_valid 及有效时全部 io_out_bits 字段和事务顺序
  comparison: 沿前为A，沿后立即为空。除压力探针外按单槽事务账本当拍判丢失，消费或取消后再查两空拍无重复。
- id: CK-SWAP
  requirement: FC-SWAP
  stimulus: 满槽消费同时有效输入，无复位和冲刷。先装A再送互补B
  observation: 沿前旧值，沿后新值检查io_out_valid 及有效时全部 io_out_bits 字段和事务顺序
  comparison: 沿前A沿后B，均按输入快照逐字段核对。除压力探针外按单槽事务账本当拍判丢失，消费或取消后再查两空拍无重复。
- id: CK-FLUSH
  requirement: FC-FLUSH
  stimulus: 非复位时 isFlush，可并发消费或输入。分别空槽及装A后冲刷并送B
  observation: 冲刷沿后至重新接收检查io_out_valid 及有效时全部 io_out_bits 字段和事务顺序
  comparison: 本沿后为空，后续空拍无A或B。除压力探针外按单槽事务账本当拍判丢失，消费或取消后再查两空拍无重复。
- id: CK-OVER
  requirement: FC-OVER
  stimulus: 满槽无消费仍给有效输入，仅端口压力，无复位和冲刷。装A后强送B
  observation: 上升沿前后检查io_out_valid 及有效时全部 io_out_bits 字段和事务顺序
  comparison: 记录A或B或其他，待父级许可协议确认，不能据此判硬件通过。除压力探针外按单槽事务账本当拍判丢失，消费或取消后再查两空拍无重复。
```
