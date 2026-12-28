
# NewPipelineConnectPipe_1 验证规格

上游在上升沿前稳定 io_in_valid 和 io_in_bits，单拍发射。下游对旧项发单拍 io_rightOutFire，父级按拍给 io_isFlush。每拍先对旧队首，再对沿后结果。以单槽所有权和输入副本预测，禁止读回输出生成答案。A、B 各字段取互异值以识别滞留，零、全一和分字段图样仅验证位传输，故无需穷举编码。停顿改变无效输入以检测误写。冲刷与换入对照区分优先级。

待测。计划由 checker 核查 model 的队列结果，coverage 记录六类事件。父级许可、编码可达性及异步时序的独立确认仍缺，须设计方提供当前集成协议后复核。无 ready 观察，不判上层仲裁。

```yaml
kind: verification
dut: NewPipelineConnectPipe_1
behavior_matrix:
- id: M-RESET-VALID
  scenario: S-RESET
  checkpoint: CK-RESET
  outcome: 逐拍有效性及清退后禁止额外响应
  status: planned
- id: M-RESET-DATA
  scenario: S-RESET
  checkpoint: CK-RESET
  outcome: 每笔有效数据全字段及顺序
  status: planned
- id: M-LOAD-VALID
  scenario: S-LOAD
  checkpoint: CK-LOAD
  outcome: 逐拍有效性及清退后禁止额外响应
  status: planned
- id: M-LOAD-DATA
  scenario: S-LOAD
  checkpoint: CK-LOAD
  outcome: 每笔有效数据全字段及顺序
  status: planned
- id: M-HOLD-VALID
  scenario: S-HOLD
  checkpoint: CK-HOLD
  outcome: 逐拍有效性及清退后禁止额外响应
  status: planned
- id: M-HOLD-DATA
  scenario: S-HOLD
  checkpoint: CK-HOLD
  outcome: 每笔有效数据全字段及顺序
  status: planned
- id: M-POP-VALID
  scenario: S-POP
  checkpoint: CK-POP
  outcome: 逐拍有效性及清退后禁止额外响应
  status: planned
- id: M-POP-DATA
  scenario: S-POP
  checkpoint: CK-POP
  outcome: 每笔有效数据全字段及顺序
  status: planned
- id: M-SWAP-VALID
  scenario: S-SWAP
  checkpoint: CK-SWAP
  outcome: 逐拍有效性及清退后禁止额外响应
  status: planned
- id: M-SWAP-DATA
  scenario: S-SWAP
  checkpoint: CK-SWAP
  outcome: 每笔有效数据全字段及顺序
  status: planned
- id: M-FLUSH-VALID
  scenario: S-FLUSH
  checkpoint: CK-FLUSH
  outcome: 逐拍有效性及清退后禁止额外响应
  status: planned
- id: M-FLUSH-DATA
  scenario: S-FLUSH
  checkpoint: CK-FLUSH
  outcome: 每笔有效数据全字段及顺序
  status: planned
scenarios:
- id: S-RESET
  requirement: FC-RESET
  stimulus: 复位释放后按上升沿驱动 io_in_valid 与下游消费事件，写 A 后在两沿间拉高复位，跨沿再释放
  expected: 异步置位期间及释放空拍 io_out_valid=0
  oracle: 单槽所有权假设和独立发射序列，立即清空，释放后无新发射不复活
  completion: 下游核对 reset 上升后稳定时及释放后首个时钟上升沿后 的 io_out_valid 和有效载荷，逐项消费或取消，再查两空拍
  status: active
- id: S-LOAD
  requirement: FC-LOAD
  stimulus: 复位释放后按上升沿驱动 io_in_valid 与下游消费事件，空槽写入非对称 A
  expected: io_out_valid=1 且 17 字段等于发射快照
  oracle: 单槽所有权假设和独立发射序列，完整保存新事务并置有效
  completion: 下游核对 clock 上升沿前核对旧项，沿后稳定时核对结果 的 io_out_valid 和有效载荷，逐项消费或取消，再查两空拍
  status: active
- id: S-HOLD
  requirement: FC-HOLD
  stimulus: 复位释放后按上升沿驱动 io_in_valid 与下游消费事件，空槽等待再装 A，输入无效改变数据并停顿三拍
  expected: io_out_valid 与前态相同，驻留时 17 字段不变
  oracle: 单槽所有权假设和独立发射序列，保持原占用和有效数据
  completion: 下游核对 clock 上升沿前核对旧项，沿后稳定时核对结果 的 io_out_valid 和有效载荷，逐项消费或取消，再查两空拍
  status: active
- id: S-POP
  requirement: FC-POP
  stimulus: 复位释放后按上升沿驱动 io_in_valid 与下游消费事件，写 A 后只给一次 rightOutFire
  expected: io_out_valid=0 直至新发射
  oracle: 单槽所有权假设和独立发射序列，移除旧项且不重复交付
  completion: 下游核对 clock 上升沿前核对旧项，沿后稳定时核对结果 的 io_out_valid 和有效载荷，逐项消费或取消，再查两空拍
  status: active
- id: S-SWAP
  requirement: FC-SWAP
  stimulus: 复位释放后按上升沿驱动 io_in_valid 与下游消费事件，写 A 后同时消费并送不同 B
  expected: io_out_valid=1 且全部字段对应新身份
  oracle: 单槽所有权假设和独立发射序列，旧项只消费一次，输出换为新项
  completion: 下游核对 clock 上升沿前核对旧项，沿后稳定时核对结果 的 io_out_valid 和有效载荷，逐项消费或取消，再查两空拍
  status: active
- id: S-FLUSH
  requirement: FC-FLUSH
  stimulus: 复位释放后按上升沿驱动 io_in_valid 与下游消费事件，驻留 A 时冲刷，另测冲刷与消费及写 B 重合
  expected: io_out_valid=0 直至冲刷后重新发射
  oracle: 单槽所有权假设和独立发射序列，丢弃驻留与同时输入，禁止后续复活
  completion: 下游核对 clock 上升沿前核对旧项，沿后稳定时核对结果 的 io_out_valid 和有效载荷，逐项消费或取消，再查两空拍
  status: active
```
