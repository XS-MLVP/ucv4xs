
# NewPipelineConnectPipe_1 设计规格

## 范围与退出条件

按 NewPipelineConnectPipe_1/README.md 的 public-9b0eeb0a5 DefaultConfig 验收固定展开的同名 top，无可调参数。design.md 的 public-e716c7658 实例 pipeToBJU0 仅作历史定位。输入清单见 results/input_inventory.json，使用 env/__init__.py 和 tests。两份规格草稿未给出当前父级协议。

本层检查单槽事务的有效期、保持、交接和取消，以及有效时全部 17 个字段的逐位一致性。上游负责发射许可和编码，下游负责消费通知，父级负责年龄仲裁及冲刷生成。按 chisel.md 的设计意图暂以空槽或同步消费时允许写入构造历史。端口缺 ready 和 isOlder，满槽强写和任意编码仅作端口压力，不能证明系统可达。重点防止同拍换入丢失、冲刷后旧项复现和字段错拍。

功能覆盖目标为逐项命中并核查空满转换、连续换入、停顿、复位与冲刷竞争和字段边界，分别审阅行、分支、翻转缺口。硬件通过要求本基线真实运行、每项必测行为有独立依据与正反对照、逐拍比较通过、所有事务在约定窗口内消费或取消且无残留，无未决必测缺口。报告可披露 FAIL 或 INCOMPLETE，列明逐例证据、未测范围及补证责任。当前未构建、未执行。

## 端口约束

按 NewPipelineConnectPipe_1/rtl/NewPipelineConnectPipe_1.sv 的端口和事件表，clock 上升沿采样，reset 高有效异步清 valid。输入 io_in_valid、io_rightOutFire、io_isFlush 和输出 io_out_valid 均为一位。发射指许可历史下输入有效，消费指旧项有效且 rightOutFire，取消指复位或冲刷。冲刷沿旧项是否在父级提交未定。io_in_bits 到 io_out_bits 成对传输 ctrl 下 fuType 32、fuOpType 12、rasAction 2、isRVC 1、ftqIdx flag/value 1/6、ftqOffset 5、predictInfo target/predTaken 50/1，data 下双源各 64、imm 64、pc 50、nextPcOffset 7，以及 robIdx flag/value/isFormer 1/8/1。无效数据不作架构承诺。chisel.md 第 44 行仅说明初始化值，异步相位取自 SV 的 posedge reset。第 46–47 行的 fire 在裁剪后仅按前述许可假设解释，第 49–51 行顺序对应消费、换入及最终冲刷。

```yaml
kind: design
dut: NewPipelineConnectPipe_1
behavior_groups:
- id: FG-CANCEL
  behavior: 取消边界
  responsibility: 清除有效性，上层决定冲刷来源
  requirements:
  - FC-RESET
  - FC-FLUSH
  source: NewPipelineConnectPipe_1/chisel.md#NewPipelineConnect.connect
- id: FG-TRANSFER
  behavior: 单槽传递与驻留
  responsibility: 保持事务身份和占用，上层决定许可及消费时机
  requirements:
  - FC-LOAD
  - FC-HOLD
  - FC-POP
  - FC-SWAP
  source: NewPipelineConnectPipe_1/chisel.md#NewPipelineConnect.connect
requirements:
- id: FC-RESET
  statement: 立即清空，释放后无新发射不复活
  precondition: 任何占用状态拉高 reset
  observation: 异步置位期间及释放空拍 io_out_valid=0
  timing: reset 上升后稳定时及释放后首个时钟上升沿后
  source: NewPipelineConnectPipe_1/chisel.md#NewPipelineConnect.connect
  basis: inferred
  next_action: 由设计方提供本基线 RESET 时序及父级发射许可协议，重启核对
- id: FC-LOAD
  statement: 完整保存新事务并置有效
  precondition: 空槽发射且无取消
  observation: io_out_valid=1 且 17 字段等于发射快照
  timing: clock 上升沿前核对旧项，沿后稳定时核对结果
  source: NewPipelineConnectPipe_1/chisel.md#NewPipelineConnect.connect
  basis: inferred
  next_action: 由设计方提供本基线 LOAD 时序及父级发射许可协议，重启核对
- id: FC-HOLD
  statement: 保持原占用和有效数据
  precondition: 无发射无消费且无取消
  observation: io_out_valid 与前态相同，驻留时 17 字段不变
  timing: clock 上升沿前核对旧项，沿后稳定时核对结果
  source: NewPipelineConnectPipe_1/chisel.md#NewPipelineConnect.connect
  basis: inferred
  next_action: 由设计方提供本基线 HOLD 时序及父级发射许可协议，重启核对
- id: FC-POP
  statement: 移除旧项且不重复交付
  precondition: 满槽仅消费且无取消
  observation: io_out_valid=0 直至新发射
  timing: clock 上升沿前核对旧项，沿后稳定时核对结果
  source: NewPipelineConnectPipe_1/chisel.md#NewPipelineConnect.connect
  basis: inferred
  next_action: 由设计方提供本基线 POP 时序及父级发射许可协议，重启核对
- id: FC-SWAP
  statement: 旧项只消费一次，输出换为新项
  precondition: 满槽同步消费及发射且无取消
  observation: io_out_valid=1 且全部字段对应新身份
  timing: clock 上升沿前核对旧项，沿后稳定时核对结果
  source: NewPipelineConnectPipe_1/chisel.md#NewPipelineConnect.connect
  basis: inferred
  next_action: 由设计方提供本基线 SWAP 时序及父级发射许可协议，重启核对
- id: FC-FLUSH
  statement: 丢弃驻留与同时输入，禁止后续复活
  precondition: 非复位时冲刷，可伴随发射或消费
  observation: io_out_valid=0 直至冲刷后重新发射
  timing: clock 上升沿前核对旧项，沿后稳定时核对结果
  source: NewPipelineConnectPipe_1/chisel.md#NewPipelineConnect.connect
  basis: inferred
  next_action: 由设计方提供本基线 FLUSH 时序及父级发射许可协议，重启核对
checkpoints:
- id: CK-RESET
  requirement: FC-RESET
  stimulus: 写 A 后在两沿间拉高复位，跨沿再释放
  observation: reset 上升后稳定时及释放后首个时钟上升沿后，异步置位期间及释放空拍 io_out_valid=0
  comparison: 注销全部身份并检查释放空拍。当拍不符即失败，剩余项下一拍消费，再查两空拍。父级许可待证
- id: CK-LOAD
  requirement: FC-LOAD
  stimulus: 空槽写入非对称 A
  observation: clock 上升沿前核对旧项，沿后稳定时核对结果，io_out_valid=1 且 17 字段等于发射快照
  comparison: 用输入快照逐字段比对唯一队首。当拍不符即失败，剩余项下一拍消费，再查两空拍。父级许可待证
- id: CK-HOLD
  requirement: FC-HOLD
  stimulus: 空槽等待再装 A，输入无效改变数据并停顿三拍
  observation: clock 上升沿前核对旧项，沿后稳定时核对结果，io_out_valid 与前态相同，驻留时 17 字段不变
  comparison: 每拍对照未出队快照或空队。当拍不符即失败，剩余项下一拍消费，再查两空拍。父级许可待证
- id: CK-POP
  requirement: FC-POP
  stimulus: 写 A 后只给一次 rightOutFire
  observation: clock 上升沿前核对旧项，沿后稳定时核对结果，io_out_valid=0 直至新发射
  comparison: 移除 A 后确认无第二次有效。当拍不符即失败，剩余项下一拍消费，再查两空拍。父级许可待证
- id: CK-SWAP
  requirement: FC-SWAP
  stimulus: 写 A 后同时消费并送不同 B
  observation: clock 上升沿前核对旧项，沿后稳定时核对结果，io_out_valid=1 且全部字段对应新身份
  comparison: 先核对旧队首 A 再出队入 B，比对 B 全字段。当拍不符即失败，剩余项下一拍消费，再查两空拍。父级许可待证
- id: CK-FLUSH
  requirement: FC-FLUSH
  stimulus: 驻留 A 时冲刷，另测冲刷与消费及写 B 重合
  observation: clock 上升沿前核对旧项，沿后稳定时核对结果，io_out_valid=0 直至冲刷后重新发射
  comparison: 撤销全部候选项，后续仅允许新发射。当拍不符即失败，剩余项下一拍消费，再查两空拍。父级许可待证
```
