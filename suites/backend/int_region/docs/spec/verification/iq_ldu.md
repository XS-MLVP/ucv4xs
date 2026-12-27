
# IssueQueueLdu 验证规格

## 行为划分与等价类

本轮把验证对象限定为 `public-9b0eeb0a5 / DefaultConfig` 的 20-entry、2 入队、1 出队
`IssueQueueLdu`。合法刺激来自上游 LDU uop 的公开字段域：两个入队口共享 `enq_0_ready`，
只有 `valid && ready` 才形成接受；发射由 `deqDelay_0.valid` 观察。输入和输出都在上升沿
采样，`flush`、cancel、reset 和 busy 响应的精确边界在缺少独立合同时保留为缺口。

| 行为族 × 结果域 | 正常完成 | 反压/容量 | 不匹配/负对照 | 未决合同 |
|---|---|---|---|---|
| FG-INGRESS | `planned`：M-ENQ-SINGLE、M-ENQ-DUAL | `planned`：M-CAPACITY-FULL、M-CAPACITY-RECOVER | — | — |
| FG-ISSUE | `planned`：M-DEQ-READY-ONLY、M-DEQ-OLDEST、M-PAYLOAD-FIELDS、M-COUNT-INCREMENT、M-COUNT-DECREMENT | — | `planned`：M-PAYLOAD-IDENTITY | — |
| FG-WAKEUP | `planned`：M-SOURCE-MATCH、M-WAKEUP-VALID、M-BUSY-BLOCK | — | `planned`：M-SOURCE-NOMATCH、M-WAKEUP-INVALID | `gap`：busy 精确时序待补合同 |
| FG-REDIRECT | `planned`：M-RESET-CLEAR、M-RESET-NEW-TXN | — | — | `gap`：M-FLUSH-ROBPTR、M-CANCEL-OG0 缺独立阶段合同 |

expected 不读取 DUT 内部状态。输入历史、已接受身份、源状态和队列容量由独立软件账本
计算；输出只在真实 `deqDelay_0.valid`、`wakeupToIQ_0` 采样沿或 reset 后周期比较。有限
观察窗口用于判定丢失、重复或伪响应，未确认的 flush/cancel 阶段语义不转成猜测性 expected。

## 独立 oracle 与适用域

| oracle ID | 来源/版本 | 适用对象 | 独立算法或性质 | 不覆盖 |
|---|---|---|---|---|
| O-INGRESS | 输入历史 + `IssueQueueLdu/rtl/IssueQueueLdu.sv` 的公开 ready/enq 端口 | 已接受 LDU uop、共享 ready、20-entry 容量 | 记录每次 `valid&&ready` 的输入；容量账本按已接受未发射数计算，不读内部 valid 向量 | 未提供上游真实保持规则；不把端口压力当作整机可达 |
| O-ISSUE | `IssueQueueLdu/chisel.md` 的 FIFO/oldest 设计意图 + `FuType.scala.md` 的 LDU 过滤 | 可发射 LDU 条目与 payload | 独立有序集合按接受顺序选择；LDU 必须 bit16=1；发射只消费一次 | 未确认仲裁优先级时只比较可判定 oldest 分支 |
| O-WAKEUP | `IssueQueueLdu/chisel.md` 的 wakeup 连接 + `package.scala.md` 的 SrcState | 源就绪与 load wakeup 输出 | 维护每源 busy/ready 状态；memIO valid 按一拍寄存关系预测输出 | 不把未导出内部向量作为答案 |
| O-COUNT | `IssueQueueLdu/chisel.md` 的 validCntDeqVec 设计意图 | 计数输出 | 从接受/发射事件做加减账本，检查 5-bit 不回绕 | 优化开关未独立确认的派生值保持待决 |
| O-RESET | `IssueQueueLdu/rtl/IssueQueueLdu.sv` 的 reset 与公开输出 | 复位清理 | reset 后旧身份不得再次发射；释放后新身份可接受 | 未显式复位寄存器的 X/随机相位不当作功能 PASS |

## 场景与完成义务

```yaml
kind: verification
dut: IssueQueueLdu
behavior_matrix:
  - id: M-ENQ-SINGLE
    scenario: S-ENQ-BASIC
    checkpoint: CK-ENQ
    outcome: 单口合法握手被接受并最终返回一次
    status: planned
  - id: M-ENQ-DUAL
    scenario: S-ENQ-BASIC
    checkpoint: CK-ENQ
    outcome: 同拍双口接受两个不同身份且均不丢失
    status: planned
  - id: M-CAPACITY-FULL
    scenario: S-ENQ-CAPACITY
    checkpoint: CK-ENQ-CAPACITY
    outcome: 队列达到容量边界时 ready 撤销且不接受未握手事务
    status: planned
  - id: M-CAPACITY-RECOVER
    scenario: S-ENQ-CAPACITY
    checkpoint: CK-ENQ-CAPACITY
    outcome: 释放槽位后 ready 恢复并继续接受可区分条目
    status: planned
  - id: M-DEQ-READY-ONLY
    scenario: S-DEQ-ELIGIBLE
    checkpoint: CK-DEQ
    outcome: 只有满足 LDU 过滤和源就绪的条目产生 deqDelay_0
    status: planned
  - id: M-DEQ-OLDEST
    scenario: S-DEQ-ELIGIBLE
    checkpoint: CK-DEQ
    outcome: 多个可发射条目中先返回接受较早的身份
    status: planned
  - id: M-PAYLOAD-FIELDS
    scenario: S-PAYLOAD-MATCH
    checkpoint: CK-PAYLOAD
    outcome: deqDelay_0 与 deqOg1Payload_0 的全部可观察字段匹配被选中条目
    status: planned
  - id: M-PAYLOAD-IDENTITY
    scenario: S-PAYLOAD-MATCH
    checkpoint: CK-PAYLOAD
    outcome: 不同身份条目不会被混入同一发射结果
    status: planned
  - id: M-SOURCE-MATCH
    scenario: S-SOURCE-WAKEUP
    checkpoint: CK-SOURCE-READY
    outcome: 匹配目标身份的 wakeup 使 busy 源条目可发射
    status: planned
  - id: M-SOURCE-NOMATCH
    scenario: S-SOURCE-WAKEUP
    checkpoint: CK-SOURCE-READY
    outcome: 不匹配目标身份的 wakeup 不错误释放 busy 源条目
    status: planned
  - id: M-WAKEUP-VALID
    scenario: S-WAKEUP-OUT
    checkpoint: CK-WAKEUP-OUT
    outcome: 合法 memIO.loadWakeUp 在定义拍产生对应 wakeupToIQ_0 字段
    status: planned
  - id: M-WAKEUP-INVALID
    scenario: S-WAKEUP-OUT
    checkpoint: CK-WAKEUP-OUT
    outcome: 无效 memIO.loadWakeUp 不产生伪 wakeup
    status: planned
  - id: M-BUSY-BLOCK
    scenario: S-BUSY-RESPONSE
    checkpoint: CK-BUSY-RESPONSE
    outcome: 失败响应后的受阻塞 LDU 不在错误拍发射
    status: planned
  - id: M-BUSY-RECOVER
    scenario: S-BUSY-RESPONSE
    checkpoint: CK-BUSY-RESPONSE
    outcome: busy 清理或允许窗口后后续条目恢复发射
    status: planned
  - id: M-FLUSH-ROBPTR
    scenario: S-FLUSH-ROBPTR
    checkpoint: CK-FLUSH
    outcome: flush 对匹配 RobPtr 条目与保留条目的精确集合
    status: gap
    reason: 缺少独立 RobPtr.needFlush 匹配/生效沿合同；需取得接口负责人确认后补定向比较
  - id: M-CANCEL-OG0
    scenario: S-CANCEL-OG0
    checkpoint: CK-CANCEL
    outcome: og0/ld cancel 对在途发射结果的精确阶段副作用
    status: gap
    reason: 缺少独立 cancel 阶段合同；需确认目标身份、生效沿和与 deq 的优先级
  - id: M-COUNT-INCREMENT
    scenario: S-COUNT-ACCURATE
    checkpoint: CK-COUNT
    outcome: 合法入队使 validCntDeqVec_0 按接受数量增加且不回绕
    status: planned
  - id: M-COUNT-DECREMENT
    scenario: S-COUNT-ACCURATE
    checkpoint: CK-COUNT
    outcome: 发射/清理后 validCntDeqVec_0 与未偿账本一致
    status: planned
  - id: M-RESET-CLEAR
    scenario: S-RESET-CLEAR
    checkpoint: CK-RESET
    outcome: reset 后复位前条目不再发射
    status: planned
  - id: M-RESET-NEW-TXN
    scenario: S-RESET-CLEAR
    checkpoint: CK-RESET
    outcome: reset 释放后新条目可接受并在有界窗口内结清
    status: planned
scenarios:
  - id: S-ENQ-BASIC
    requirement: IQ-ENQ
    stimulus: 复位后由上游在 enq_0/enq_1 分别驱动单口和同拍双口合法 LDU uop，身份与 payload 互异，仅在 ready=1 时接受。
    expected: 每次有效握手都被记录；单口与双口接受的不同身份最终各返回一次，未握手输入不产生响应。
    oracle: O-INGRESS 与输入事务账本
    completion: 所有已接受身份在有限窗口内于 deqDelay_0.valid 比较并结清，额外响应计数为零。
    status: active
  - id: S-ENQ-CAPACITY
    requirement: IQ-ENQ-CAPACITY
    stimulus: 从空队列连续驱动不同身份 LDU uop，触发 enq_0_ready=0；随后让至少一个条目发射并继续驱动恢复输入。
    expected: 队列内未发射条目不超过 20；ready=0 的输入不进入账本；恢复后接受并最终结清后续条目。
    oracle: O-INGRESS 容量账本与 20-entry 配置
    completion: 满前、满时、释放和恢复四个阶段均有采样，所有已接受身份均被比较。
    status: active
  - id: S-DEQ-ELIGIBLE
    requirement: IQ-DEQ
    stimulus: 依次接受源 ready 与 busy 的 LDU 条目及一个 fuType[16]=0 的对照条目，再释放 busy 源并观察发射顺序。
    expected: 非 LDU 不发射；busy 源不提前发射；就绪后按可判定的 oldest 规则一次返回一个条目。
    oracle: O-ISSUE 的独立有序集合与 FuType 过滤
    completion: 每个可发射身份至多出现一次；不可发射对照在观察窗口内不产生 deqDelay_0.valid。
    status: active
  - id: S-PAYLOAD-MATCH
    requirement: IQ-PAYLOAD
    stimulus: 通过两个入队口送入 identity、imm、fuOpType、pdest、写使能、ftq 和访存元数据均不同的 LDU 条目，让它们先后发射。
    expected: 每个 deqDelay_0.valid 对应的身份和 deqOg1Payload_0 字段逐项等于该身份的接受值，不混入另一条目。
    oracle: O-ISSUE 输入事务字段历史
    completion: 所有被接受身份至少完成一次全字段比较，重复身份检测为零。
    status: active
  - id: S-SOURCE-WAKEUP
    requirement: IQ-SOURCE-READY
    stimulus: 接受 srcState_0=busy 的条目；先发送 pdest 不匹配的 wakeupFromIQ，再发送 pdest 匹配且 rfWen=1 的 wakeupFromIQ。
    expected: 不匹配 wakeup 不使条目提前发射；匹配 wakeup 后条目在有限窗口内变为可发射并被唯一返回。
    oracle: O-WAKEUP 的独立源状态账本
    completion: 不匹配窗口和匹配后窗口均有真实 deqDelay_0 采样，条目最终结清。
    status: active
  - id: S-WAKEUP-OUT
    requirement: IQ-WAKEUP-OUT
    stimulus: 在连续周期驱动 memIO.loadWakeUp 的 valid/invalid 交替，使用不同 pdest、rfWen、fpWen 与 replaceRCIdx_0。
    expected: 有效输入按一拍寄存关系在 wakeupToIQ_0 输出对应有效位、pdest、写使能和 copy 字段；无效输入下一拍不产生伪 valid。
    oracle: O-WAKEUP 的一拍寄存模型
    completion: 至少一个有效和一个无效周期完成全字段比较，copy 字段无静默跳过。
    status: active
  - id: S-BUSY-RESPONSE
    requirement: IQ-BUSY-RESPONSE
    stimulus: 发射一个 LDU 条目后向 og0Resp/og1Resp 驱动合法失败响应，同时保留同 fuType 的后续条目，并在允许窗口后观察恢复。
    expected: 受阻塞 LDU 在 busy 生效窗口内不发射；成功或清理后后续条目在有限窗口恢复。
    oracle: O-ISSUE/O-WAKEUP 的 busy-table 状态与响应账本
    completion: 失败阻塞窗口和恢复窗口均有真实 deqDelay_0 采样；若外部响应编码仍无合同，保留为待确认而非伪造 PASS。
    status: active
  - id: S-FLUSH-ROBPTR
    requirement: IQ-FLUSH
    stimulus: 队列中构造可区分 RobPtr 的前后条目，施加 flush.valid 与指定 level/robIdx/isFormer，并在之后注入新条目。
    expected: 精确清理集合和生效沿等待独立 flush/redirect 合同；当前只记录实际前后行为。
    oracle: 尚无独立 RobPtr.needFlush 合同
    completion: 取得合同后以匹配/不匹配 RobPtr 对照完成比较；当前不能关闭。
    status: deferred
    reason: 缺少独立 RobPtr 匹配规则、生效沿和同拍 deq/enq 优先级合同
  - id: S-CANCEL-OG0
    requirement: IQ-CANCEL
    stimulus: 在条目可发射或已发射后阶段施加 og0Cancel/ldCancel 的匹配与不匹配组合，并保留未取消对照条目。
    expected: 精确取消阶段和副作用等待独立 cancel 合同；当前只记录真实发射/唤醒是否继续出现。
    oracle: 尚无独立 cancel 阶段合同
    completion: 取得合同后验证被取消事务无有效交付、未取消事务保留；当前不能关闭。
    status: deferred
    reason: 缺少 og0/ldCancel 目标身份、生效沿、与 deq 优先级和重复取消规则
  - id: S-COUNT-ACCURATE
    requirement: IQ-COUNT
    stimulus: 从空队列执行单入队、双入队、发射和清理，逐拍记录 validCntDeqVec_0 与公开事件。
    expected: 计数与独立未偿账本一致，空队列为 0，不出现 5-bit 回绕或非 LDU 计入。
    oracle: O-COUNT 事件账本
    completion: 入队增加、发射/清理减少和空队列稳定均完成比较。
    status: active
  - id: S-RESET-CLEAR
    requirement: IQ-RESET
    stimulus: 在队列非空时拉高 reset 至少一个采样沿，释放后检查首个周期并注入新的可区分条目。
    expected: 复位前身份不再发射；复位释放后新条目可接受并在有限窗口内结清。
    oracle: O-RESET 复位性质
    completion: reset 期间、释放首拍和新事务结清均有真实采样；未定义 X/随机寄存器不冒充功能 PASS。
    status: active
```

## 实现与检查计划

tests 将通过唯一 fixture 取得真实 DUT，使用 env 事务 API 驱动 enq、wakeup 和 reset；monitor
逐拍采样公开输出。model 只根据输入历史计算预期；checker 在真实输出有效拍调用 `ut_check`
并记录未偿身份。coverage 只统计实际采样且被比较的事件，场景标签不代替采样。

## 退出与残余

active 场景全部执行且所有 planned 单元有同轮 `ut_check` 比较，才能把对应功能记为已验证。
`M-FLUSH-ROBPTR` 与 `M-CANCEL-OG0` 在取得独立合同前保持 gap；内部性能向量不可直接观察
的范围保持残余。即使 active 全绿，也不能据此声称 flush/cancel 或内部逐 entry 状态已通过。
