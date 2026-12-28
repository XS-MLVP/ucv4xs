
# IssueQueueAluI2fBrhNjmp 验证规格

## 1. 范围与假设

本验证针对 `IssueQueueAluI2fBrhNjmp`（基线 `public-9b0eeb0a5 DefaultConfig`，18 entry，
2 enq / 2 deq，deq0 接受 alu/i2f、deq1 接受 brh/njmp）。合法输入域按设计规格：
`fuType` 为 32bit one-hot 且仅置位 bit6/bit3/bit2/bit0 之一；`srcType` 使用
`0001`(xp)/`0000`(imm) 等合法编码；`srcState` 使用 1=ready、0=busy；复位后输入遵守
valid/ready 与无 X 约束。本层只验证单 IQ 的入队、维护、发射、唤醒、取消和输出，不证明
上游译码正确性与 EXU 真实执行语义。

独立依据说明：本次盘点为 provided 模式，但提供的 7 份文档中只有设计源码拷贝、编码表与
草稿骨架，没有独立接口协议/微架构合同。因此以下 expected 分为两类：

- **独立语义 oracle**：由输入事务历史、FIFO/年龄顺序、布尔/计数不变量推导（用于入队
  接受、字段保真、FuType 分流、单次发射、计数、忙表移位等）。
- **RTL 推导 / inferred 对照**：flush needFlush 比较、busy table 内部位映射、
  MultiWakeupQueue 延迟/copy 规则、og0/og1 响应时序等目前只能从 `chisel.md` 与 RTL
  推导，标为 inferred 或 open；结果不能冒充独立合同已确认。

## 2. 行为划分与结果域

| 行为族 × 结果域 | 正常完成 | 阻塞/边界 | 取消/异常 | 观察缺口 |
|---|---|---|---|---|
| 复位与空闲 | S-RESET-IDLE | 复位后 ready=0 首拍 | — | deqDelay 无复位 |
| 入队/迁移 | S-ENQ-SINGLE-PORTS, S-ENQ-TRANSITION | S-ENQ-SHARED-READY, S-ENQ-BACKPRESSURE | S-ENQ-FLUSH-GATE | enq_1_ready 未导出 |
| 发射选择 | S-ISSUE-FUTYPE-SPLIT, S-ISSUE-PRIORITY-AGE, S-ISSUE-DUAL, S-VALIDCNT | S-ISSUE-CANISSUE | S-ISSUE-ONCE | deq 无 ready 背压端口 |
| 完成/取消 | S-RESP-OG0-OG1 | — | S-FLUSH, S-CANCEL-LOAD, S-CANCEL-OG0 | needFlush 独立合同待补 |
| 唤醒/忙表 | S-WAKEUP-SRC, S-WAKEUP-TO-IQ, S-BUSYTABLE-I2F | S-BUSYTABLE | S-BUSYTABLE(og0 failed), S-WAKEUP-TO-IQ(cancel) | wakeupFromExu/I2F/F2I 未导出 |
| 输出负载 | S-OUT-PAYLOAD | — | — | deq1 imm[31:20] 不可观察 |

## 3. 场景与行为矩阵

场景状态 `active` 表示将在后续实现与真实 DUT 上执行；`planned` 表示该结果单元必须在
对应真实比较点调用 `ut_check("M-xxx", ...)`；`gap` 表示当前配置缺独立依据或观察端口，
不冒充 PASS。

```yaml
kind: verification
dut: IssueQueueAluI2fBrhNjmp
behavior_matrix:
  - id: M-RESET-IDLE-STATE
    scenario: S-RESET-IDLE
    checkpoint: CK-RESET
    outcome: 复位释放后 entry/validCnt/busyTableI2F/wbBusyTableWrite 清零且 enq ready 序列符合复位后空闲状态
    status: planned
  - id: M-RESET-NO-SPURIOUS
    scenario: S-RESET-IDLE
    checkpoint: CK-RESET
    outcome: 无真实 entry 时 deqDelay_*_valid 不表示有效事务
    status: planned
  - id: M-RESET-RECOVER
    scenario: S-RESET-IDLE
    checkpoint: CK-RESET
    outcome: 复位释放后的合法入队可正常发射并结清
    status: planned
  - id: M-ENQ-PORT0
    scenario: S-ENQ-SINGLE-PORTS
    checkpoint: CK-ENQ-ACCEPT
    outcome: enq0 单事务被接受并在正确端口发射一次
    status: planned
  - id: M-ENQ-PORT1
    scenario: S-ENQ-SINGLE-PORTS
    checkpoint: CK-ENQ-ACCEPT
    outcome: enq1 单事务被接受并在正确端口发射一次
    status: planned
  - id: M-ENQ-PAYLOAD-KEEP
    scenario: S-ENQ-SINGLE-PORTS
    checkpoint: CK-ENQ-ACCEPT
    outcome: 入队 payload 关键字段在 deqDelay 输出中保真
    status: planned
  - id: M-ENQ-SHARED-BOTH
    scenario: S-ENQ-SHARED-READY
    checkpoint: CK-ENQ-SHARED-READY
    outcome: io_enq_0_ready=1 且 flush=0 时两路 enq 同拍均被接受
    status: planned
  - id: M-ENQ-SHARED-LOW
    scenario: S-ENQ-SHARED-READY
    checkpoint: CK-ENQ-SHARED-READY
    outcome: io_enq_0_ready=0 时两路 enq 均不被接受
    status: planned
  - id: M-ENQ1-READY-OBS-GAP
    scenario: S-ENQ-SHARED-READY
    checkpoint: CK-ENQ-SHARED-READY
    outcome: 端口 1 独立 ready 时序不可单独观察
    status: out-of-domain
    reason: 本 DUT 顶层仅导出共享 io_enq_0_ready，无 io_enq_1_ready；独立端口 ready 时序属于父级接口/扩展配置范围，当前配置以共享 ready 语义验证
  - id: M-ENQ-BP-REJECT
    scenario: S-ENQ-BACKPRESSURE
    checkpoint: CK-ENQ-BACKPRESSURE
    outcome: ready=0 期间保持 valid 不新增接受
    status: planned
  - id: M-ENQ-BP-RESUME
    scenario: S-ENQ-BACKPRESSURE
    checkpoint: CK-ENQ-BACKPRESSURE
    outcome: ready 恢复后保持中的请求只被接受一次并最终发射一次
    status: planned
  - id: M-ENQ-FLUSH-SUPPRESS
    scenario: S-ENQ-FLUSH-GATE
    checkpoint: CK-ENQ-FLUSH-GATE
    outcome: flush 与 enq 同拍时 enq 被抑制且后续不发射
    status: planned
  - id: M-ENQ-FLUSH-CONTROL
    scenario: S-ENQ-FLUSH-GATE
    checkpoint: CK-ENQ-FLUSH-GATE
    outcome: flush=0 的成对 enq 对照正常接受并发射
    status: planned
  - id: M-ENQ-TRANS-NO-LOSS
    scenario: S-ENQ-TRANSITION
    checkpoint: CK-ENQ-TRANSITION
    outcome: 连续入队超过入口槽容量时无丢失、无重复
    status: planned
  - id: M-ENQ-TRANS-AGE
    scenario: S-ENQ-TRANSITION
    checkpoint: CK-ENQ-TRANSITION
    outcome: 池迁移后保持事务身份与相对年龄顺序
    status: planned
  - id: M-FUTYPE-FULL-SWEEP
    scenario: S-ENQ-TRANSITION
    checkpoint: CK-ENQ-TRANSITION
    outcome: 双入队端口填满 16 项阻塞队列后，四类合法 FuType 均按输入顺序无丢失发射
    status: planned
  - id: M-CANISSUE-BLOCK-BUSY
    scenario: S-ISSUE-CANISSUE
    checkpoint: CK-ISSUE-CANISSUE
    outcome: srcState=0 且无有效 wakeup 时不发射
    status: planned
  - id: M-CANISSUE-WAKE-ISSUE
    scenario: S-ISSUE-CANISSUE
    checkpoint: CK-ISSUE-CANISSUE
    outcome: 匹配 wakeup 使源就绪后下一拍可发射
    status: planned
  - id: M-CANISSUE-BUSY-MASK
    scenario: S-ISSUE-CANISSUE
    checkpoint: CK-ISSUE-CANISSUE
    outcome: busy table mask 命中的 FuType 不发射
    status: planned
  - id: M-CANISSUE-FLUSH-BLOCK
    scenario: S-ISSUE-CANISSUE
    checkpoint: CK-ISSUE-CANISSUE
    outcome: flush 命中或已 issued 的 entry 不发射
    status: planned
  - id: M-FUTYPE-DEQ0
    scenario: S-ISSUE-FUTYPE-SPLIT
    checkpoint: CK-ISSUE-FUTYPE-SPLIT
    outcome: alu/i2f 仅出现在 deq0
    status: planned
  - id: M-FUTYPE-DEQ1
    scenario: S-ISSUE-FUTYPE-SPLIT
    checkpoint: CK-ISSUE-FUTYPE-SPLIT
    outcome: brh/njmp 仅出现在 deq1
    status: planned
  - id: M-PRIORITY-CLASS
    scenario: S-ISSUE-PRIORITY-AGE
    checkpoint: CK-ISSUE-PRIORITY-AGE
    outcome: 同端口候选按 complex > simple > enq 优先级选择
    status: planned
  - id: M-PRIORITY-OLDEST
    scenario: S-ISSUE-PRIORITY-AGE
    checkpoint: CK-ISSUE-PRIORITY-AGE
    outcome: 同池内 oldest eligible entry 先发射
    status: planned
  - id: M-PRIORITY-PORT-FILTER
    scenario: S-ISSUE-PRIORITY-AGE
    checkpoint: CK-ISSUE-PRIORITY-AGE
    outcome: 两个 deq 端口独立按各自 FuType 集合选择
    status: planned
  - id: M-ISSUE-ONCE-NODUP
    scenario: S-ISSUE-ONCE
    checkpoint: CK-ISSUE-ONCE
    outcome: issued=1 后同一 entry 不重复发射
    status: planned
  - id: M-ISSUE-DONE-CLEAR
    scenario: S-ISSUE-ONCE
    checkpoint: CK-ISSUE-ONCE
    outcome: og1Resp finalSuccess=1 后 entry 失效且不再发射
    status: planned
  - id: M-ISSUE-FAIL-RETRY
    scenario: S-ISSUE-ONCE
    checkpoint: CK-ISSUE-ONCE
    outcome: og0Resp failed=1 后 issued 清除并允许重发
    status: planned
  - id: M-DUAL-BOTH
    scenario: S-ISSUE-DUAL
    checkpoint: CK-ISSUE-DUAL
    outcome: 两侧各有 eligible entry 时 deq0/deq1 同拍有效
    status: planned
  - id: M-DUAL-SINGLE
    scenario: S-ISSUE-DUAL
    checkpoint: CK-ISSUE-DUAL
    outcome: 仅一侧有候选时另一端口保持无效
    status: planned
  - id: M-DEQ-READY-GAP
    scenario: S-ISSUE-DUAL
    checkpoint: CK-ISSUE-DUAL
    outcome: deq 下游背压不可驱动
    status: out-of-domain
    reason: 本配置顶层无 io_deqDelay_*_ready 端口且 RTL 将下游 ready 恒置 1；下游背压属于消费者配置范围，当前配置按始终接收验证
  - id: M-VALIDCNT-EMPTY
    scenario: S-VALIDCNT
    checkpoint: CK-VALIDCNT
    outcome: 空队列时 io_validCntDeqVec_0/1 均为 0
    status: planned
  - id: M-VALIDCNT-TYPE
    scenario: S-VALIDCNT
    checkpoint: CK-VALIDCNT
    outcome: 计数按各端口可接受 FuType 分别过滤
    status: planned
  - id: M-VALIDCNT-ISSUED
    scenario: S-VALIDCNT
    checkpoint: CK-VALIDCNT
    outcome: 计数按 issued 与同拍 finalResp 扣减且与模型一致
    status: planned
  - id: M-FLUSH-LEVEL
    scenario: S-FLUSH
    checkpoint: CK-FLUSH
    outcome: level=1 时同 robIdx/flag 命中项被冲刷且不再发射
    status: planned
  - id: M-FLUSH-ORDER
    scenario: S-FLUSH
    checkpoint: CK-FLUSH
    outcome: level=0 时按 ROB 指针顺序比较冲刷命中项
    status: planned
  - id: M-FLUSH-KEEP
    scenario: S-FLUSH
    checkpoint: CK-FLUSH
    outcome: 未命中冲刷条件的事务被保留并继续发射
    status: planned
  - id: M-FLUSH-HIGH-ROB
    scenario: S-FLUSH
    checkpoint: CK-FLUSH
    outcome: ROB 指针 bit6 置位的 level=0 flush 正确保留匹配项并冲刷更年轻项
    status: planned
  - id: M-LDCANCEL-BLOCK
    scenario: S-CANCEL-LOAD
    checkpoint: CK-CANCEL-LOAD
    outcome: ld2Cancel 命中依赖时抑制当拍发射并清除源 ready
    status: planned
  - id: M-LDCANCEL-RECOVER
    scenario: S-CANCEL-LOAD
    checkpoint: CK-CANCEL-LOAD
    outcome: 取消解除后匹配 wakeup 可使事务重新就绪并发射
    status: planned
  - id: M-LDCANCEL-ALL-CHANNELS
    scenario: S-CANCEL-LOAD
    checkpoint: CK-CANCEL-LOAD
    outcome: 三个 ld2Cancel 通道、两个源槽和两个入队端口均阻断取消拍并在唤醒后恢复
    status: planned
  - id: M-OG0CANCEL-BLOCK
    scenario: S-CANCEL-OG0
    checkpoint: CK-CANCEL-OG0
    outcome: og0Cancel 命中时 is0Lat IQ wakeup 不产生发射 bypass
    status: planned
  - id: M-OG0CANCEL-CONTROL
    scenario: S-CANCEL-OG0
    checkpoint: CK-CANCEL-OG0
    outcome: 无 og0Cancel 的成对对照可正常发射
    status: planned
  - id: M-OG0CANCEL-ALL-LANES
    scenario: S-CANCEL-OG0
    checkpoint: CK-CANCEL-OG0
    outcome: 六个导出 og0Cancel 通道均抑制其对应 0-latency complex wakeup bypass
    status: planned
  - id: M-RESP-FAILED
    scenario: S-RESP-OG0-OG1
    checkpoint: CK-RESP-OG0-OG1
    outcome: og0Resp failed=1 后 entry 可重发
    status: planned
  - id: M-RESP-FINAL-SUCCESS
    scenario: S-RESP-OG0-OG1
    checkpoint: CK-RESP-OG0-OG1
    outcome: og1Resp finalSuccess=1 后 entry 清除且不重发
    status: planned
  - id: M-RESP-FINAL-ZERO
    scenario: S-RESP-OG0-OG1
    checkpoint: CK-RESP-OG0-OG1
    outcome: og1Resp finalSuccess=0 时 entry 保持已发射状态
    status: planned
  - id: M-WAKE-NOMATCH
    scenario: S-WAKEUP-SRC
    checkpoint: CK-WAKEUP-SRC
    outcome: 不匹配 pdest 或 rfWen=0 的 wakeup 不置 ready
    status: planned
  - id: M-WAKE-IQ-READY
    scenario: S-WAKEUP-SRC
    checkpoint: CK-WAKEUP-SRC
    outcome: 匹配 IQ wakeup (rfWen=1) 使 integer 源就绪并可发射
    status: planned
  - id: M-WAKE-WB-READY
    scenario: S-WAKEUP-SRC
    checkpoint: CK-WAKEUP-SRC
    outcome: WB valid=1+rfWen=1+匹配 pdest 唤醒，valid=0 不唤醒
    status: planned
  - id: M-WAKE-NONINT
    scenario: S-WAKEUP-SRC
    checkpoint: CK-WAKEUP-SRC
    outcome: 非 integer srcType 不因 IQ/WB wakeup 置 ready
    status: planned
  - id: M-WAKE-OPTIONAL-GAP
    scenario: S-WAKEUP-SRC
    checkpoint: CK-WAKEUP-SRC
    outcome: wakeupFromExu/I2F/F2I 与 busyTableF2I 可选路径不可观察
    status: out-of-domain
    reason: 本配置未导出/实例化这些可选唤醒端口；属 exuBlockParams 父级配置范围，扩展配置需提供绑定后再验证
  - id: M-BUSY-EXT-I2F
    scenario: S-BUSYTABLE
    checkpoint: CK-BUSYTABLE
    outcome: 外部 io_wbBusyTableRead_0_fpWbBusyTable[3]=1 屏蔽 i2f
    status: planned
  - id: M-BUSY-EXT-OTHERBITS
    scenario: S-BUSYTABLE
    checkpoint: CK-BUSYTABLE
    outcome: 外部 read 的 bit0/bit2 置位不影响 alu/i2f 屏蔽（当前 Read_21 语义）
    status: planned
  - id: M-BUSY-WRITE-SHIFT
    scenario: S-BUSYTABLE
    checkpoint: CK-BUSYTABLE
    outcome: deq0 发射 fpWen=1 的 i2f 后 write 置 bit2 并按拍右移
    status: planned
  - id: M-BUSY-OG0-CLEAR
    scenario: S-BUSYTABLE
    checkpoint: CK-BUSYTABLE
    outcome: og0Resp failed 且 fuType[3]=1 时 write 忙状态按 RTL 清除
    status: planned
  - id: M-BUSY-BITMAP-DIFF
    scenario: S-BUSYTABLE
    checkpoint: CK-BUSYTABLE
    outcome: write 置 bit2 与外部 read 查 bit3 的位映射对照
    status: planned
  - id: M-I2F-BUSY-WINDOW
    scenario: S-BUSYTABLE-I2F
    checkpoint: CK-BUSYTABLE-I2F
    outcome: deq0 fpWen 发射后 io_busyTableI2F 依次为 100/010/001/000
    status: planned
  - id: M-I2F-BUSY-NOFP
    scenario: S-BUSYTABLE-I2F
    checkpoint: CK-BUSYTABLE-I2F
    outcome: fpWen=0 发射不置位 busyTableI2F
    status: planned
  - id: M-WAKEIQ-ALU
    scenario: S-WAKEUP-TO-IQ
    checkpoint: CK-WAKEUP-TO-IQ
    outcome: alu 发射后 lat=0 唤醒有效且字段/副本匹配
    status: planned
  - id: M-WAKEIQ-I2F
    scenario: S-WAKEUP-TO-IQ
    checkpoint: CK-WAKEUP-TO-IQ
    outcome: i2f 发射后 lat=3 唤醒有效且字段/副本匹配
    status: planned
  - id: M-WAKEIQ-NO-RFWEN
    scenario: S-WAKEUP-TO-IQ
    checkpoint: CK-WAKEUP-TO-IQ
    outcome: rfWen=0 的发射仍产生 wakeup 总线事件，但 rfWen 及全部 rfWenCopy 保持 0，不形成写使能
    status: planned
  - id: M-WAKEIQ-CANCEL
    scenario: S-WAKEUP-TO-IQ
    checkpoint: CK-WAKEUP-TO-IQ
    outcome: 唤醒窗口内 flush/ldCancel/og0Fail 命中的排队唤醒不输出
    status: planned
  - id: M-OUT-DEQ0
    scenario: S-OUT-PAYLOAD
    checkpoint: CK-OUT-PAYLOAD
    outcome: deq0 deqDelay payload 字段与入队记录逐项一致
    status: planned
  - id: M-OUT-DEQ1
    scenario: S-OUT-PAYLOAD
    checkpoint: CK-OUT-PAYLOAD
    outcome: deq1 deqDelay payload 字段与入队记录逐项一致
    status: planned
  - id: M-OUT-OG1
    scenario: S-OUT-PAYLOAD
    checkpoint: CK-OUT-PAYLOAD
    outcome: deqOg1Payload 在与 deqDelay 对齐的有效拍反映对应 entry 字段
    status: planned
  - id: M-OUT-RFBANKREN
    scenario: S-OUT-PAYLOAD
    checkpoint: CK-OUT-PAYLOAD
    outcome: 就绪整数源的 deq0/deq1 rfBankRen 按 psrc[1:0] 输出 one-hot bank，零寄存器源不置位
    status: planned
  - id: M-OUT-RFBANKREN-BEATS
    scenario: S-OUT-PAYLOAD
    checkpoint: CK-OUT-PAYLOAD
    outcome: 每个 rfBankRen 场景在对应 deq 端口产生恰好一个有效拍
    status: planned
  - id: M-OUT-IMM-HIGH-GAP
    scenario: S-OUT-PAYLOAD
    checkpoint: CK-OUT-PAYLOAD
    outcome: deq1 OG1 imm[31:20] 正确性不可观察
    status: out-of-domain
    reason: 本配置顶层仅导出 io_deqOg1Payload_1_imm[19:0]，高 12 位不属于当前导出端口；BRH/NJMP 消费者是否需要高位由接口合同另行确认
scenarios:
  - id: S-RESET-IDLE
    requirement: FC-RESET
    stimulus: >-
      驱动 reset 有效若干拍后释放；release 后保持 enq/flush/wakeup/cancel 全 0 至少 3 拍，
      再在 io_enq_0_ready=1 时由上游向 enq0 送一条合法事务。
    expected: >-
      复位后首个采样拍 io_enq_0_ready=0，随后空队列 ready=1；validCnt=0、busyTableI2F=0、
      wbBusyTableWrite=0；无真实 entry 时无可归因的 deqDelay 事务；恢复入队可正常发射。
    oracle: >-
      固定复位值与独立空队列模型（inferred：deqDelay 无复位，需动态核实首拍）。
    completion: >-
      复位释放后空跑、无伪发射检查和一次恢复入队均在真实 DUT 完成并比较。
    status: active
  - id: S-ENQ-SINGLE-PORTS
    requirement: FC-ENQ-ACCEPT
    stimulus: >-
      flush=0、ready=1 时分别向 enq0 与 enq1 送一条 srcState=1 的事务（alu 与 brh 等），
      配置唯一 robIdx/chanelIdx/pdest/imm/ftqPtr 并使两路字段互异；等待 deq 输出。
    expected: >-
      两条事务均被接受且各自在正确 deq 端口出现一次；deqDelay 与 deqOg1Payload 的导出字段
      与入队记录一致（deq1 imm 比较低 20 位）。
    oracle: 独立输入事务历史 + 端口 FuType 分流规则。
    completion: 两路入队均被观察，所有 accepted 身份结清且无额外发射。
    status: active
  - id: S-ENQ-SHARED-READY
    requirement: FC-ENQ-SHARED-READY
    stimulus: >-
      分别驱动 enq0 only、enq1 only、两路同拍 valid；在 ready=1 与 ready=0 两种状态下重复。
    expected: >-
      仅当共享 io_enq_0_ready=1 且 flush=0 时接受 valid 端口；ready=1 时两路可同拍接受，
      ready=0 时两路均不接受。
    oracle: 以 io_enq_0_ready 为共享接受条件的独立接收模型。
    completion: 单路、双路同拍、ready=0 拒绝均覆盖，接受集合与后续发射一致。
    status: active
  - id: S-ENQ-BACKPRESSURE
    requirement: FC-ENQ-BACKPRESSURE
    stimulus: >-
      先令入队事务 srcState=0 或 busy table mask 以阻止发射，连续提供合法 enq 直到
      io_enq_0_ready 为 0；保持 valid 并继续若干拍，再释放阻塞并观察 ready 恢复。
    expected: >-
      ready=0 期间不新增接受；valid 保持到 ready 恢复后首个接受拍只接受一次；随后事务
      按模型发射一次，无丢失重复。
    oracle: 独立 ready/queue 接受模型与输入历史。
    completion: 观察到 ready 变低、拒绝接受、恢复后接受与发射；全部身份结清。
    status: active
  - id: S-ENQ-FLUSH-GATE
    requirement: FC-ENQ-FLUSH-GATE
    stimulus: >-
      在 ready=1 时令 io_flush_valid=1 并同时驱动 enq0_valid=1；再在 flush=0 跑同字段
      对照事务。
    expected: >-
      flush 同拍 enq 不被写入且其身份在后续 deq 不出现；flush=0 对照正常发射。
    oracle: 独立入队接受条件（valid && ready && !flush）。
    completion: 抑制与对照两侧均完成并比较。
    status: active
  - id: S-ENQ-TRANSITION
    requirement: FC-ENQ-TRANSITION
    stimulus: >-
      在 ready 允许时连续多拍入队超过 2 笔（如 8 笔）带唯一 robIdx 的事务，混合 alu/i2f/
      brh/njmp 与 srcState 状态，使 entry 在 enq/simple/复杂池间迁移；随后释放发射条件。
    expected: >-
      所有 accepted 事务在有限拍内按模型发射一次，身份/payload 保持，无丢失重复，
      io_validCntDeqVec_* 与模型一致。
    oracle: 独立 FIFO/年龄队列模型与 FuType 端口过滤。
    completion: 入队数 >2 且覆盖池迁移；全部 accepted 身份结清。
    status: active
  - id: S-ISSUE-CANISSUE
    requirement: FC-ISSUE-CANISSUE
    stimulus: >-
      入队 srcState=0 的 entry 并保持无 wakeup 若干拍；随后发匹配 wakeup 使其就绪；另跑
      busy table mask、flush 命中与已 issued 状态的阻塞对照。
    expected: >-
      busy 时无发射；匹配 wakeup 后下一拍可发射；busy mask/flush/issued 条件均阻止发射。
    oracle: 独立 eligibility 模型（valid & !flushed & !issued & srcReady & !busymask）。
    completion: 阻塞、唤醒后发射及三类阻塞对照均执行并与模型比较。
    status: active
  - id: S-ISSUE-FUTYPE-SPLIT
    requirement: FC-ISSUE-FUTYPE-SPLIT
    stimulus: >-
      入队 FuType 分别为 alu/i2f/brh/njmp 的四条 srcState=1 事务，使用唯一 robIdx/chanelIdx。
    expected: >-
      alu/i2f 只在 deq0 出现，brh/njmp 只在 deq1 出现；每条在正确端口恰好发射一次。
    oracle: 独立 FuType 端口集合规则（one-hot bit6/3->deq0, bit2/0->deq1）。
    completion: 四种类型均接受并结清，错误端口没有对应身份。
    status: active
  - id: S-ISSUE-PRIORITY-AGE
    requirement: FC-ISSUE-PRIORITY-AGE
    stimulus: >-
      阻塞发射后按已知顺序入队跨池、跨年龄的多条可区分事务（同池至少两条）；释放阻塞并
      观察两端口的选择顺序；另跑单端口候选对照。
    expected: >-
      每端口优先 complex oldest，其次 simple oldest，再 enq oldest；同池 oldest 先选；
      两端口独立过滤且同一条目至多被一端口选中。
    oracle: 独立年龄/类优先级模型，基于入队顺序与 class 语义。
    completion: 跨池优先级、同池 oldest、双端口独立选择全部被观察并结清。
    status: active
  - id: S-ISSUE-ONCE
    requirement: FC-ISSUE-ONCE
    stimulus: >-
      入队一条可发射事务并记录首次 deq；保持 og1Resp finalSuccess=0 若干拍观察是否重发；
      再置 finalSuccess=1；另起一条事务置 og0Resp failed=1 后观察重发。
    expected: >-
      首次发射后 issued=1 不重发；finalSuccess=0 保持；finalSuccess=1 清除 entry；
      failed=1 清 issued 后允许再次发射。
    oracle: 独立 entry 生命周期状态机。
    completion: 一次发射、成功完成、失败重发三条路径均完成。
    status: active
  - id: S-ISSUE-DUAL
    requirement: FC-ISSUE-DUAL
    stimulus: >-
      入队一条 alu/i2f 与一条 brh/njmp 且均 srcState=1，观察同拍两个 deqDelay 输出；
      再跑仅一侧有候选的对照。
    expected: >-
      两侧均有 eligible 时同一有效拍 deq0/deq1 均为 1 且身份独立；仅一侧候选时仅该侧
      valid=1。
    oracle: 独立双端口 eligibility/仲裁模型。
    completion: 双发射拍与两侧单发射对照均被观察到。
    status: active
  - id: S-VALIDCNT
    requirement: FC-VALIDCNT
    stimulus: >-
      依次构造空队列、单条各 FuType、多条混合、已 issued 及同拍发射状态，每拍采样
      io_validCntDeqVec_0/1。
    expected: >-
      每拍计数等于独立模型的
      count(valid & deqCanAccept) - min(count(valid & issued & deqCanAccept),3) - finalResp。
    oracle: 独立计数公式与输入历史（inferred：公式来自 chisel.md，需确认配置开关）。
    completion: 空/非空、类型过滤、issued 扣减与同拍发射均逐拍比较。
    status: active
  - id: S-FLUSH
    requirement: FC-FLUSH
    stimulus: >-
      入队 robIdx/flag/isFormer 不同的在途事务；发射前分别施加 level=1 与 level=0 的
      flush，覆盖同 robIdx 与不同 robIdx；随后检查冲刷项与保留项发射。
    expected: >-
      按 needFlush 规则命中的 entry 不再发射；未命中项保留并继续发射。
    oracle: >-
      RTL 推导的 Redirect/needFlush 比较语义（inferred/open；独立 Redirect 合同待确认）。
    completion: level=1/level=0 以及冲刷/保留两侧均执行并比较。
    status: active
  - id: S-CANCEL-LOAD
    requirement: FC-CANCEL-LOAD
    stimulus: >-
      入队 srcLoadDependency[1]=1 且 srcState=1 的事务；在待发射拍施加匹配
      io_ldCancel_k_ld2Cancel=1，随后撤销取消并发送匹配 wakeup。
    expected: >-
      取消拍不被发射且源状态清为未就绪；取消解除后需新 wakeup 才可重新发射。
    oracle: 独立 cancel 屏蔽与源状态机模型。
    completion: 未取消可发射、取消抑制、取消后重新唤醒发射均覆盖。
    status: active
  - id: S-CANCEL-OG0
    requirement: FC-CANCEL-OG0
    stimulus: >-
      入队 complex 事务且至少一源 busy；同拍给出匹配 is0Lat=1/rfWen=1 的 IQ wakeup 和
      对应 io_og0Cancel，随后跑无 og0Cancel 对照。
    expected: >-
      有 cancel 时该 wakeup 不生效、不凭 bypass 发射；无 cancel 对照正常发射。
    oracle: 独立 cancel 与 wakeup bypass 条件模型。
    completion: 取消与对照两侧均执行。
    status: active
  - id: S-RESP-OG0-OG1
    requirement: FC-RESP-OG0-OG1
    stimulus: >-
      入队可发射事务并先观察首次发射；分别驱动 og0Resp failed=1、og1Resp finalSuccess=0/1，
      覆盖 deq0/deq1 响应端口。
    expected: >-
      failed=1 清 issued 允许重发；finalSuccess=1（无 load cancel）使 entry 失效；
      finalSuccess=0 保持 entry 已发射状态。
    oracle: 独立响应 lifecycle 状态机。
    completion: 三种响应结果均执行并沿同一身份核对后续发射。
    status: active
  - id: S-WAKEUP-SRC
    requirement: FC-WAKEUP-SRC
    stimulus: >-
      入队 srcState=0、srcType[0]=1 的 entry；先送不匹配 pdest 或 rfWen=0 的 IQ wakeup；
      再送匹配 IQ wakeup；另跑 WB valid=0/1 与 srcType 非 integer 对照。
    expected: >-
      仅匹配 pdest、rfWen=1 且 srcType=integer 的有效 wakeup 将源置 ready；其余保持 busy。
    oracle: 独立源状态/wakeup 匹配模型（inferred：IQ valid 以 rfWen 代替）。
    completion: 无效/非匹配不触发、IQ/WB 有效唤醒、非整数对照均覆盖。
    status: active
  - id: S-BUSYTABLE
    requirement: FC-BUSYTABLE
    stimulus: >-
      入队可发射 alu/i2f；将外部 io_wbBusyTableRead_0_fpWbBusyTable 的 bit3/bit2/bit0 分别
      置位；再让 deq0 发射 fpWen i2f 并观察 write 与 og0 failed 清除，同时记录内部 busy
      mask 对 canIssue 的影响。
    expected: >-
      外部 read 仅 bit3 屏蔽 i2f；write 在 fpWen i2f 发射后置 bit2 并按拍右移；failed
      按 RTL 清除；记录写 bit2/读 bit3 与内部 18 模块位映射疑点。
    oracle: 当前 RTL busy table 接线（inferred）与独立移位/屏蔽记录。
    completion: 外部 mask、write 移位、failed 清除及内部 mask 观察均覆盖。
    status: active
  - id: S-BUSYTABLE-I2F
    requirement: FC-BUSYTABLE-I2F
    stimulus: >-
      复位后让 deq0 发射一条 fpWen=1 的 i2f；连续采样 5 拍 io_busyTableI2F；再跑
      fpWen=0 对照事务。
    expected: >-
      fpWen=1 发射后依次输出 3'b100、3'b010、3'b001、3'b000；fpWen=0 不置位。
    oracle: 独立 3bit 移位寄存器模型（方向按 RTL 连线：新位移入 bit2）。
    completion: 完整 3 拍窗口、清零恢复与 fpWen=0 对照均覆盖。
    status: active
  - id: S-WAKEUP-TO-IQ
    requirement: FC-WAKEUP-TO-IQ
    stimulus: >-
      入队 rfWen=1、pdest 唯一、robIdx 可区分的 alu 与 i2f，设置 replaceRCIdx_0；观察
      io_wakeupToIQ_0 的 valid 与字段；另跑 rfWen=0 及 flush/ldCancel/og0Fail 取消。
    expected: >-
      alu lat=0/is0Lat=1、i2f lat=3/is0Lat=0 按 MultiWakeupQueue 管线输出对应 pdest/rfWen/
      rcDest/*Copy* 字段；rfWen=0 对照仍携带该总线事件但 rfWen 与全部 rfWenCopy 为 0，
      不形成写使能；被 flush/ldCancel/og0Fail 取消的排队唤醒不输出。
    oracle: >-
      当前 RTL 顶层连线与 MultiWakeupQueue_2 行为、`chisel.md` 中
      `wakeUpQueue.io.enq.valid := deqBeforeDly(i).valid` 与字段传递规则（inferred）；
      独立延迟/副本合同待补。
    completion: alu/i2f 唤醒、rfWen=0 对照与三类取消对照均执行。
    status: active
  - id: S-OUT-PAYLOAD
    requirement: FC-OUT-PAYLOAD
    stimulus: >-
      入队覆盖 deq0 的 alu/i2f 与 deq1 的 brh/njmp 的多条字段互异事务；在每个
      deqDelay_*_valid 拍采样全部 payload 与 deqOg1Payload 字段。
    expected: >-
      每拍负载与独立入队历史中对应身份逐项一致；deq1 imm 仅比较低 20 位并记录高位缺口。
    oracle: 独立入队事务历史与字段映射。
    completion: 所有有效拍负载结清；无有效拍不产生不可归因负载。
    status: active
```

## 4. 独立 oracle、比较与覆盖

- **入队/发射比较**：环境保存每条被接受事务的完整输入快照（身份、FuType、payload、源
  状态）作为参考历史；checker 在真实 `deqDelay_*_valid` 拍按端口身份与输入快照比较，
  并跟踪 issued/completed/remaining 集合，禁止重复/丢失。
- **队列与年龄**：参考模型维护输入顺序与 class 优先级，产生每个 deq 端口的预测 oldest
  eligible 身份；比较器比较预测与实测的 `robIdx/chanelIdx/fuType`，并单独检查双端口未
  选中同一条目。
- **源状态/唤醒**：参考模型维护每个 entry 两路源的 ready/busy 状态；WB wakeup 需
  `valid && rfWen && pdest_match && srcType[0]`，IQ wakeup 当前按 `rfWen && pdest_match &&
  srcType[0]` 处理；load cancel 清除对应源状态。模型与 DUT 状态仅在独立判据上比较。
- **busy table**：`io_busyTableI2F` 与 `io_wbBusyTableWrite_0_fpWbBusyTable` 使用独立
  移位模型比较；外部 read 屏蔽按当前 `FuBusyTableRead_21` 行为比较并登记 bit 映射疑点。
- **flush/响应**：按 inferred/open 的 RTL 语义建模；任何与模型不符的结果保留原始 FAIL，
  不通过修改期望来消除差异。
- **覆盖模型计划**：覆盖组按 `enq_port`、`fu_type`、`src_ready_transition`、`deq_port`、
  `issue_priority_class`、`dual_issue`、`flush_level`、`cancel_kind`、`response_kind`、
  `busy_table_shift`、`wakeup_path` 采样；只统计真实观察到且已由 `ut_check` 比较的事件。

### 4.1 覆盖采样入口与比较位置

| coverage.py 组（实例） | 关联 CK | 采样入口与真实相位 | 对应比较位置 |
|---|---|---|---|
| `issueq_reset` / `.reset` | CK-RESET | `sample_reset`：复位保持、释放后空闲首拍、恢复入队发射拍 | CK-RESET 的 `M-RESET-*` 比较 |
| `issueq_enq_accept` / `.enq_accept` | CK-ENQ-ACCEPT | `sample_enq_accept`：真实 `enq_*_valid && io_enq_0_ready && !flush` 上升沿接受拍 | `M-ENQ-PORT0/1/PAYLOAD-KEEP` |
| `issueq_enq_shared_ready` / `.enq_shared_ready` | CK-ENQ-SHARED-READY | `sample_enq_shared_ready`：驱动 enq 请求的每个采样拍，记录请求组合与当前共享 ready | `M-ENQ-SHARED-BOTH/LOW` |
| `issueq_enq_backpressure` / `.enq_backpressure` | CK-ENQ-BACKPRESSURE | `sample_enq_backpressure`：ready=0 保持 valid 拍、恢复接受拍与拒绝拍 | `M-ENQ-BP-REJECT/RESUME` |
| `issueq_enq_flush_gate` / `.enq_flush_gate` | CK-ENQ-FLUSH-GATE | `sample_enq_flush_gate`：flush 与 enq 同拍及 flush=0 对照拍 | `M-ENQ-FLUSH-SUPPRESS/CONTROL` |
| `issueq_enq_transition` / `.enq_transition` | CK-ENQ-TRANSITION | `sample_enq_transition`：连续入队长度分类与观察到的池路径（根据已接受/已发射身份） | `M-ENQ-TRANS-NO-LOSS/AGE`, `M-FUTYPE-FULL-SWEEP` |
| `issueq_issue_canissue` / `.issue_canissue` | CK-ISSUE-CANISSUE | `sample_issue_canissue`：在真实 deq 选择/阻塞拍按原因分类 | `M-CANISSUE-*` |
| `issueq_issue_futype_split` / `.issue_futype_split` | CK-ISSUE-FUTYPE-SPLIT | `sample_issue_futype_split`：deqDelay valid 拍按端口与 FuType 采样 | `M-FUTYPE-DEQ0/DEQ1` |
| `issueq_issue_priority_age` / `.issue_priority_age` | CK-ISSUE-PRIORITY-AGE | `sample_issue_priority_age`：多候选释放后的选择拍按预测/实测类别采样 | `M-PRIORITY-*` |
| `issueq_issue_once_resp` / `.issue_once_resp` | CK-ISSUE-ONCE, CK-RESP-OG0-OG1 | `sample_issue_once_resp`：首次发射、response failed/finalSuccess 生效拍 | `M-ISSUE-ONCE-*`, `M-RESP-*` |
| `issueq_issue_dual` / `.issue_dual` | CK-ISSUE-DUAL | `sample_issue_dual`：每拍 deq0/deq1_valid 组合（双发/单发） | `M-DUAL-BOTH/SINGLE` |
| `issueq_valid_cnt` / `.valid_cnt` | CK-VALIDCNT | `sample_valid_cnt`：每个采样拍读 io_validCntDeqVec_0/1 与独立模型计数 | `M-VALIDCNT-*` |
| `issueq_flush` / `.flush` | CK-FLUSH | `sample_flush`：level=1/level=0 冲刷施加拍及后续发射/保留拍 | `M-FLUSH-LEVEL/ORDER/KEEP/HIGH-ROB` |
| `issueq_cancel` / `.cancel` | CK-CANCEL-LOAD, CK-CANCEL-OG0 | `sample_cancel`：ldCancel/og0Cancel 命中拍及对照拍 | `M-LDCANCEL-*`, `M-OG0CANCEL-*` |
| `issueq_wakeup_src` / `.wakeup_src` | CK-WAKEUP-SRC | `sample_wakeup_src`：WB/IQ wakeup 输入施加拍与后续发射/阻塞拍 | `M-WAKE-*` |
| `issueq_busy_table` / `.busy_table` | CK-BUSYTABLE | `sample_busy_table`：busy read 设置拍、deq0 发射 write 拍与 og0 failed 拍 | `M-BUSY-*` |
| `issueq_busytable_i2f` / `.busytable_i2f` | CK-BUSYTABLE-I2F | `sample_busytable_i2f`：i2f/fpWen 发射后 4 个观察拍及 fpWen=0 对照 | `M-I2F-BUSY-WINDOW/NOFP` |
| `issueq_wakeup_to_iq` / `.wakeup_to_iq` | CK-WAKEUP-TO-IQ | `sample_wakeup_to_iq`：deq0 发射及后续 wakeup 窗口；取消输入命中拍 | `M-WAKEIQ-*` |
| `issueq_out_payload` / `.out_payload` | CK-OUT-PAYLOAD | `sample_out_payload`：每个 deqDelay/deqOg1Payload 有效拍按端口与 FuType 采样 | `M-OUT-DEQ0/DEQ1/OG1`, `M-OUT-RFBANKREN*` |

以上采样均来自真实 DUT 输出或真实接受事件；覆盖计数仅表示该情况被观察到，是否通过仍由
对应 `ut_check("M-...")` 的比较结果决定。

## 5. 完成条件与残余范围

- 所有 `planned` 单元必须在真实构建的 `IssueQueueAluI2fBrhNjmp` 上执行，并在同轮运行中
  记录通过 `ut_check("M-xxx", ...)` 的比较；仅结果计数的覆盖不能替代比较与断言。
- 当前 `out-of-domain` 观察边界（`M-ENQ1-READY-OBS-GAP`、`M-DEQ-READY-GAP`、
  `M-WAKE-OPTIONAL-GAP`、`M-OUT-IMM-HIGH-GAP`）不得写成 PASS；它们对应未导出的接口/
  配置范围，需由接口或配置负责人确认并补齐端口后另行验证，当前硬件通过结论不包含这些边界。
- FC-FLUSH 的独立 Redirect/needFlush 合同、busy table 位映射（`_18`/`_21` 内部与外部
  接线）及 wakeup latency/copyNum 独立依据仍待确认；即使动态比较通过，也保持 inferred
  说明，不宣称独立合同已确认。
- 本规格只声明上述 21 场景与矩阵单元；未列举的跨 IQ 全局调度、完整 EXU 执行与整核
  flush/ROB 语义属于上层范围，不在本 DUT 通过结论内。
