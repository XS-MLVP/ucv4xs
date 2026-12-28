
# MbistIntfFrontend 验证规格

各场景待测。控制器与流水线同时保持输入直到组合稳定，首次及连续换值均无复位前提。用全零、全一、逐位单热和反码区分短接、截断和旧值，以控制组合和相异载荷检测门控及方向互换。宽数据不穷举组合。每次同时检查全部输出。正对照保持向量，负对照逐字段破坏快照测试比较器。端口二态域之外的 X/Z、实际生产许可和物理建立时间未证明。设计方补齐本版协议后重新盘点并复核场景。

```yaml
kind: verification
dut: MbistIntfFrontend
scenarios:
  - id: S-CMD
    requirement: FC-CMD
    stimulus: MBIST 控制器从全零开始在mbist_array[7:0]、all、req、writeen、readen施加独立翻转和控制组合，另一方向同时驱动
    expected: toPipeline_0_ 同名选择与控制保持同名输入的位序与全宽，无其他字段干扰
    oracle: 驱动前事务原值按 FC-CMD 透传假设直接比较，独立于输出，规格依据仍属推断
    completion: 每个向量组合稳定后流水线立即采集toPipeline_0_ 同名选择与控制一次并逐字段比较，序号与发出记录一一对应，无跨拍等待
    status: active
  - id: S-DATA
    requirement: FC-DATA
    stimulus: MBIST 控制器从全零开始在mbist_be[75:0]、addr[9:0]、addr_rd[9:0]、indata[191:0]施加单热及反码，双地址相异，另一方向同时驱动
    expected: toPipeline_0_ 同名掩码、双地址和写数据保持同名输入的位序与全宽，无其他字段干扰
    oracle: 驱动前事务原值按 FC-DATA 透传假设直接比较，独立于输出，规格依据仍属推断
    completion: 每个向量组合稳定后流水线立即采集toPipeline_0_ 同名掩码、双地址和写数据一次并逐字段比较，序号与发出记录一一对应，无跨拍等待
    status: active
  - id: S-RETURN
    requirement: FC-RETURN
    stimulus: 流水线从全零开始在toPipeline_0_ack、toPipeline_0_outdata[191:0]施加应答高低与异于写值的读数据，另一方向同时驱动
    expected: mbist_ack 和 mbist_outdata[191:0]保持同名输入的位序与全宽，无其他字段干扰
    oracle: 驱动前事务原值按 FC-RETURN 透传假设直接比较，独立于输出，规格依据仍属推断
    completion: 每个向量组合稳定后控制器立即采集mbist_ack 和 mbist_outdata[191:0]一次并逐字段比较，序号与发出记录一一对应，无跨拍等待
    status: active
  - id: S-PROTOCOL-CMD
    requirement: FC-CMD
    stimulus: 取得 public-9b0eeb0a5 生产许可后，按已确认的 array、all、req、writeen、readen 编码和有效相位驱动 MBIST 控制器
    expected: 仅在合同许可的相位接受并向下游呈现命令，具体有效性和采样许可待合同确认
    oracle: 尚无独立生产者或消费者合同，不按 RTL 推断作为验收 oracle
    completion: 设计负责人提供合同后建立合法前态并逐笔比较；当前不执行且不计 PASS
    status: deferred
    reason: 缺 public-9b0eeb0a5 DefaultConfig array、all 选择编码与 req、读写使能并发许可；设计负责人补齐后重评
  - id: S-PROTOCOL-DATA
    requirement: FC-DATA
    stimulus: 取得 public-9b0eeb0a5 生产许可后，按已确认的 be 粒度、双地址与写数据有效窗口及保持要求驱动 MBIST 控制器
    expected: 仅在合同许可的相位呈现有效掩码、双地址和写数据，具体合法性待合同确认
    oracle: 尚无独立生产者或消费者合同，不按 RTL 推断作为验收 oracle
    completion: 设计负责人提供合同后建立合法前态并逐笔比较；当前不执行且不计 PASS
    status: deferred
    reason: 缺 public-9b0eeb0a5 DefaultConfig be 粒度、双地址与写数据有效窗口及保持要求；设计负责人补齐后重评
  - id: S-PROTOCOL-RETURN
    requirement: FC-RETURN
    stimulus: 取得 public-9b0eeb0a5 生产许可后，按已确认的 ack 与 req 关系、读数据有效相位和消费者采样条件驱动流水线返回
    expected: 仅在合同许可的相位消费应答与读数据，具体有效性和采样条件待合同确认
    oracle: 尚无独立生产者或消费者合同，不按 RTL 推断作为验收 oracle
    completion: 设计负责人提供合同后建立合法前态并逐笔比较；当前不执行且不计 PASS
    status: deferred
    reason: 缺 public-9b0eeb0a5 DefaultConfig ack 与 req 关系、读数据有效相位和消费者采样条件；设计负责人补齐后重评
behavior_matrix:
  - id: M-ARRAY-CMD
    scenario: S-CMD
    checkpoint: CK-CMD
    outcome: array 同次全宽相等
    status: planned
  - id: M-ALL-CMD
    scenario: S-CMD
    checkpoint: CK-CMD
    outcome: all 同次全宽相等
    status: planned
  - id: M-REQ-CMD
    scenario: S-CMD
    checkpoint: CK-CMD
    outcome: req 同次全宽相等
    status: planned
  - id: M-WRITEEN-CMD
    scenario: S-CMD
    checkpoint: CK-CMD
    outcome: writeen 同次全宽相等
    status: planned
  - id: M-READEN-CMD
    scenario: S-CMD
    checkpoint: CK-CMD
    outcome: readen 同次全宽相等
    status: planned
  - id: M-PROTOCOL-CMD
    scenario: S-PROTOCOL-CMD
    checkpoint: CK-CMD
    outcome: 生产协议下的有效性与采样许可
    status: gap
    reason: 缺 public-9b0eeb0a5 DefaultConfig array、all 选择编码与 req、读写使能并发许可；设计负责人提供合同后复核许可与观察窗口
  - id: M-BE-DATA
    scenario: S-DATA
    checkpoint: CK-DATA
    outcome: be 同次全宽相等
    status: planned
  - id: M-ADDR-DATA
    scenario: S-DATA
    checkpoint: CK-DATA
    outcome: addr 同次全宽相等
    status: planned
  - id: M-ADDR_RD-DATA
    scenario: S-DATA
    checkpoint: CK-DATA
    outcome: addr_rd 同次全宽相等
    status: planned
  - id: M-INDATA-DATA
    scenario: S-DATA
    checkpoint: CK-DATA
    outcome: indata 同次全宽相等
    status: planned
  - id: M-PROTOCOL-DATA
    scenario: S-PROTOCOL-DATA
    checkpoint: CK-DATA
    outcome: 生产协议下的有效性与采样许可
    status: gap
    reason: 缺 public-9b0eeb0a5 DefaultConfig be 粒度、双地址与写数据有效窗口及保持要求；设计负责人提供合同后复核许可与观察窗口
  - id: M-ACK-RETURN
    scenario: S-RETURN
    checkpoint: CK-RETURN
    outcome: ack 同次全宽相等
    status: planned
  - id: M-OUTDATA-RETURN
    scenario: S-RETURN
    checkpoint: CK-RETURN
    outcome: outdata 同次全宽相等
    status: planned
  - id: M-PROTOCOL-RETURN
    scenario: S-PROTOCOL-RETURN
    checkpoint: CK-RETURN
    outcome: 生产协议下的有效性与采样许可
    status: gap
    reason: 缺 public-9b0eeb0a5 DefaultConfig ack 与 req 关系、读数据有效相位和消费者采样条件；设计负责人提供合同后复核许可与观察窗口
```
