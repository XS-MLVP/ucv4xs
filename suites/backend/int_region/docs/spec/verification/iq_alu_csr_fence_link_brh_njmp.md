
# IssueQueueAluCsrFenceLinkBrhNjmp 验证规格

## 范围、方法与独立预期

本验证针对 `public-9b0eeb0a5` / `DefaultConfig` 的生成 top `IssueQueueAluCsrFenceLinkBrhNjmp`。DUT 消费两路入队事务、响应/取消/唤醒事件，维护 18 个条目槽位，并在两个发射端口输出 deq payload、valid count 和端口 0 的 IQ wakeup。设计依据与来源状态见 `docs/spec/design/IssueQueueAluCsrFenceLinkBrhNjmp.md`。

本轮所有行为要求均来自提供资料或生成 RTL 的推断，除 DUT 身份/基线外没有已确认的独立行为合同。因此验证场景使用独立的输入历史模型、端口资格模型、源状态模型、响应/重放模型和计数模型作为 oracle；这些 oracle 只声明当前推断范围，不能把实现本身变成正确答案。实际 PASS/FAIL 必须在真实 DUT 运行后写入 `docs/reviews/` 或交付报告，不回填本规格。

测试在真实上升沿观察：入队仅在 `valid && io_enq_0_ready && !io_flush_valid` 时记为接受；deq 在 `io_deqDelay_*_valid` 时采样完整 payload 与 `io_deqOg1Payload`；wakeup 在 `io_wakeupToIQ_0_valid` 时采样全通道及 copy 字段；valid count 每个上升沿比较。场景标签不代替采样和比较。

## 行为族 × 结果域矩阵

| 行为组 | 正常/正对照 | 边界/背压 | 负对照/结果域 | 未决 |
|---|---|---|---|---|
| FG-ENQUEUE | `M-RESET`、`M-ENQ-ACCEPT` | `M-ENQ-CAPACITY` | `M-ENQ-FLUSH` | — |
| FG-ISSUE-SELECT | `M-DEQ-ELIG-P0`、`M-DEQ-ELIG-P1`、`M-PAYLOAD-0`、`M-PAYLOAD-1` | `M-DEQ-MUTEX` | `M-VALID-COUNT` | — |
| FG-SOURCE-WAKEUP | `M-WAKEUP-IN-MATCH` | — | `M-WAKEUP-IN-MISS` | — |
| FG-EXU-WAKEUP-OUT | `M-WAKEUP-OUT-EVENT` | `M-EXU-SUPPRESS` | `M-WAKEUP-OUT-IDLE` | — |
| FG-RESPONSE-REPLAY | `M-REPLAY-FAIL` | — | `M-REPLAY-FINAL` | — |
| FG-FLUSH | — | — | — | `M-FLUSH-CANCEL`（gap） |

大空间（全部 fuType、ROB/FTQ 值、唤醒源、取消组合）不展开笛卡尔积。定向场景选择可区分端口、顺序、字段来源和正负结果的边界；后续随机场景在相同合法域内补组合。未确认的 flush 规则和端口 1 失败/唤醒归属保持残余，不以随机样本替代合同确认。

## 场景与完成义务

| 场景 | 要求 | 合法前态与刺激 | 独立预期 | 完成义务 |
|---|---|---|---|---|
| Q-RESET | FC-RESET-QUIESCE | 复位至少一个沿后释放，保持无入队 | 释放后无新 deq/wakeup；ready 按容量规则恢复 | 观察至少一个释放后沿并完成输出检查 |
| Q-ENQ-HANDSHAKE | FC-ENQ-HANDSHAKE | ready 时驱动可区分的 enq0/enq1 payload；另做 flush 同拍入队 | 被接受条目可发射且字段一致；flush 同拍条目不进入义务集合 | 对账所有接受条目与 flush 排除项 |
| Q-ENQ-CAPACITY | FC-ENQ-CAPACITY | 连续入队并推进简单槽/enq 槽到 5/6 valid 与 issued 边界，再释放容量 | ready 按 next-state 模型撤销/恢复，已接受条目不丢失不重复 | 观察到 ready 低、恢复并完成条目结清 |
| Q-DEQ-ELIGIBILITY | FC-DEQ-ELIGIBILITY | 分别提交端口 0/1 fuType 且源就绪，再构造同拍可发射 | 各端口只选自己的类别，同一合法条目同拍不双发 | 两端口均出现正确发射并检查互斥 |
| Q-DEQ-PAYLOAD | FC-DEQ-PAYLOAD | 提交多个唯一 ROB/FTQ/payload，允许发射并返回成功 | 所有导出字段与输入历史一致，端口专属裁剪正确 | 所有已接受条目结清且无额外 deq |
| Q-WAKEUP-IN | FC-WAKEUP-IN | 以 srcState=0 入队，发送匹配和不匹配的合法唤醒 | 匹配唤醒解除阻塞，不匹配唤醒不造成伪发射 | 观察匹配发射与不匹配负对照 |
| Q-EXU-PRIORITY | FC-EXU-PRIORITY | 端口 0 可发射条目与 EXU0 valid 同拍，端口 1 独立 | deq0 被抑制，EXU 数据进入 wakeup，端口 1 不受影响 | 观察抑制拍、wakeup 拍和被抑制条目后续义务 |
| Q-WAKEUP-OUT | FC-WAKEUP-OUT | 发射非 CSR（fuType[5]）的端口 0 条目并设置 replaceRCIdx0；另跑空闲拍 | 事件后一拍恰好一次 wakeup，主字段/copy 一致；空闲无伪有效 | 完成正对照与无事件负对照 |
| Q-RESP-REPLAY | FC-RESP-REPLAY | 发射后注入 failed/load cancel 再注入 finalSuccess | 失败/取消后同身份重发，最终成功后不再发射 | 观察重发与最终释放，并对账无额外输出 |
| Q-VALID-COUNT | FC-VALID-COUNT | 组合入队、发射、失败、取消、成功和 flush 历史 | 两个 5 位计数与独立 valid/issued/response 模型逐拍一致 | 覆盖所有状态变化并完成最终对账 |
| Q-FLUSH-CANCEL | FC-FLUSH-CANCEL | 待合同确认后构造不同 ROB 指针、level/isFormer 与同拍 deq | 尚无独立依据定义 exact/older-than 删除集合 | 取得合同并补正反对照后才能关闭 |

## 退出与残余

全部 active 场景必须在真实构建 DUT 上执行并保留运行原件。若某 active 场景的实际比较为 FAIL，保留首错和逐例 CASE，不删断言、不降低目标；若某场景因缺观察、设施错误或首错阻断未执行，保持未验证。`Q-FLUSH-CANCEL` 在合同确认前保持 deferred，不能写成 PASS。端口 1 失败/wakeup 归属、复位断言期间输出旧值、valid count 消费者上限及所有 inferred 要求的独立确认仍是残余，最终报告需明确列出。

```yaml
kind: verification
dut: IssueQueueAluCsrFenceLinkBrhNjmp
behavior_matrix:
  - id: M-RESET
    scenario: Q-RESET
    checkpoint: CK-RESET
    outcome: 复位释放后无伪 deq/wakeup 且 ready 按容量恢复
    status: planned
  - id: M-ENQ-ACCEPT
    scenario: Q-ENQ-HANDSHAKE
    checkpoint: CK-ENQ-HANDSHAKE
    outcome: ready 非 flush 时接受两路可区分入队并保留 payload
    status: planned
  - id: M-ENQ-FLUSH
    scenario: Q-ENQ-HANDSHAKE
    checkpoint: CK-ENQ-HANDSHAKE
    outcome: flush 同拍入队不进入义务集合
    status: planned
  - id: M-ENQ-CAPACITY
    scenario: Q-ENQ-CAPACITY
    checkpoint: CK-ENQ-CAPACITY
    outcome: 容量边界撤销 ready、恢复后无丢失或重复
    status: planned
  - id: M-DEQ-ELIG-P0
    scenario: Q-DEQ-ELIGIBILITY
    checkpoint: CK-DEQ-ELIGIBILITY
    outcome: 端口 0 仅发射 ALU/CSR/Fence/Link 合格条目
    status: planned
  - id: M-DEQ-ELIG-P1
    scenario: Q-DEQ-ELIGIBILITY
    checkpoint: CK-DEQ-ELIGIBILITY
    outcome: 端口 1 仅发射 Branch/Jump 合格条目
    status: planned
  - id: M-DEQ-MUTEX
    scenario: Q-DEQ-ELIGIBILITY
    checkpoint: CK-DEQ-ELIGIBILITY
    outcome: 同一合法条目同拍不被两个端口重复发射
    status: planned
  - id: M-PAYLOAD-0
    scenario: Q-DEQ-PAYLOAD
    checkpoint: CK-DEQ-PAYLOAD
    outcome: 端口 0 deq 与 og1 payload 字段完整匹配输入历史
    status: planned
  - id: M-PAYLOAD-1
    scenario: Q-DEQ-PAYLOAD
    checkpoint: CK-DEQ-PAYLOAD
    outcome: 端口 1 deq 与 og1 payload 字段及专属位宽匹配输入历史
    status: planned
  - id: M-WAKEUP-IN-MATCH
    scenario: Q-WAKEUP-IN
    checkpoint: CK-WAKEUP-IN
    outcome: 匹配源唤醒使条目可发射并保留 source/load dependency
    status: planned
  - id: M-WAKEUP-IN-MISS
    scenario: Q-WAKEUP-IN
    checkpoint: CK-WAKEUP-IN
    outcome: 不匹配源唤醒不造成伪发射
    status: planned
  - id: M-EXU-SUPPRESS
    scenario: Q-EXU-PRIORITY
    checkpoint: CK-EXU-PRIORITY
    outcome: EXU0 优先抑制 deq0 且不丢失条目义务
    status: planned
  - id: M-WAKEUP-OUT-EVENT
    scenario: Q-WAKEUP-OUT
    checkpoint: CK-WAKEUP-OUT
    outcome: 端口 0 发射后一拍产生一次字段一致的 wakeup
    status: planned
  - id: M-WAKEUP-OUT-IDLE
    scenario: Q-WAKEUP-OUT
    checkpoint: CK-WAKEUP-OUT
    outcome: 无发射/EXU 事件时无伪 wakeup
    status: planned
  - id: M-REPLAY-FAIL
    scenario: Q-RESP-REPLAY
    checkpoint: CK-RESP-REPLAY
    outcome: failed/load cancel 后同身份条目可重发
    status: planned
  - id: M-REPLAY-FINAL
    scenario: Q-RESP-REPLAY
    checkpoint: CK-RESP-REPLAY
    outcome: finalSuccess 且无取消后条目释放且不再发射
    status: planned
  - id: M-VALID-COUNT
    scenario: Q-VALID-COUNT
    checkpoint: CK-VALID-COUNT
    outcome: 两个 valid count 与独立状态模型逐拍一致
    status: planned
  - id: M-FLUSH-CANCEL
    scenario: Q-FLUSH-CANCEL
    checkpoint: CK-FLUSH-CANCEL
    outcome: flush 匹配范围及同拍取消语义
    status: gap
    reason: exact/older-than ROB 比较、level/isFormer 和同拍优先级缺少独立合同；取得设计负责人确认后补正反对照
scenarios:
  - id: Q-RESET
    requirement: FC-RESET-QUIESCE
    stimulus: 施加至少一个高电平复位沿后释放，随后保持无入队并运行有限个上升沿。
    expected: 复位释放后不出现新 deq 或 wakeup；ready 在容量允许时恢复。
    oracle: 独立空队列状态模型与复位时序合同；当前复位输出相位保持 inferred。
    completion: 至少观察一个释放后上升沿并比较 ready、deq、wakeup 和 valid count。
    status: active
  - id: Q-ENQ-HANDSHAKE
    requirement: FC-ENQ-HANDSHAKE
    stimulus: 在 ready 为高时分别和同时向 enq0/enq1 送可区分合法条目；另在 flush 有效同拍送条目。
    expected: 非 flush 接受条目进入队列并可由正确端口发射；flush 同拍条目不进入队列。
    oracle: 独立输入历史与握手谓词 valid && ready && !flush。
    completion: 对所有接受条目和 flush 排除项完成逐身份对账。
    status: active
  - id: Q-ENQ-CAPACITY
    requirement: FC-ENQ-CAPACITY
    stimulus: 连续合法入队并推进条目到简单槽 5/6 valid、enq 槽 valid/issued 边界，再通过发射/响应释放容量。
    expected: ready 与独立 next-state 容量模型一致，已接受条目不丢失、不重复、不被覆盖。
    oracle: 独立条目集合与容量规则模型；容量公式来自推断并保留 next_action。
    completion: 观察到 ready 撤销与恢复，并完成全部已接受条目结清。
    status: active
  - id: Q-DEQ-ELIGIBILITY
    requirement: FC-DEQ-ELIGIBILITY
    stimulus: 提交端口 0 ALU/CSR/Fence/Link 与端口 1 Branch/Jump 合法条目，覆盖同拍可发射和源未就绪对照。
    expected: 各端口只发射本端口类别且同一合法条目同拍不双发。
    oracle: 独立 fuType 分类和两端口 oldest/资格模型，不读取 DUT 内部向量。
    completion: 两端口均出现正确发射，并检查互斥和有限窗口内无错误端口发射。
    status: active
  - id: Q-DEQ-PAYLOAD
    requirement: FC-DEQ-PAYLOAD
    stimulus: 入队多个唯一 ROB/FTQ/payload 的合法条目，允许发射并返回成功响应。
    expected: deqDelay 与 deqOg1Payload 的导出字段逐项等于输入历史，端口专属字段和位宽正确。
    oracle: 独立输入事务历史与生成端口字段映射；当前依据为 inferred。
    completion: 所有已接受条目被成功结清，且有限观察窗口内无额外 deq。
    status: active
  - id: Q-WAKEUP-IN
    requirement: FC-WAKEUP-IN
    stimulus: 以未就绪 srcState 入队，随后发送与 psrc 匹配和不匹配的合法 WB/IQ/EXU 唤醒。
    expected: 匹配唤醒解除源阻塞并传播 source/load dependency；不匹配唤醒不造成伪发射。
    oracle: 独立源状态和寄存器匹配模型，不读取 DUT 内部 srcStatus。
    completion: 完成匹配发射和不匹配负对照，并对账全部条目。
    status: active
  - id: Q-EXU-PRIORITY
    requirement: FC-EXU-PRIORITY
    stimulus: 构造端口 0 可发射条目并与 io_wakeupFromExu_0_valid 同拍，同时保持端口 1 独立事件。
    expected: 同拍 deq0 被抑制，EXU 数据进入 wakeup 路径，端口 1 不受影响，被抑制条目义务保留。
    oracle: 独立优先权模型和输入事件历史。
    completion: 观察抑制拍、后续 wakeup 与条目重发/结清，不静默丢失义务。
    status: active
  - id: Q-WAKEUP-OUT
    requirement: FC-WAKEUP-OUT
    stimulus: 发射非 CSR（fuType[5]）端口 0 条目并设置 replaceRCIdx0；再运行无事件周期作为负对照。
    expected: 事件后一拍恰好一次 wakeup，主字段、7 组 copy 与 rcDest 一致；无事件不产生伪 wakeup。
    oracle: 独立发射/EXU 事件队列与 copy 字段规则。
    completion: 完成正事件和空闲负对照，确认次数与全部导出字段。
    status: active
  - id: Q-RESP-REPLAY
    requirement: FC-RESP-REPLAY
    stimulus: 发射后依次注入 failed、load cancel 和 finalSuccess 响应，保持条目身份可追踪。
    expected: 失败/取消后同身份重发，finalSuccess 且无取消后释放并不再发射。
    oracle: 独立响应状态机与输入响应历史。
    completion: 观察到重发与最终释放，并对账有限窗口内无额外输出。
    status: active
  - id: Q-VALID-COUNT
    requirement: FC-VALID-COUNT
    stimulus: 组合执行入队、发射、失败、取消、最终成功和 flush 历史，覆盖两个端口余额变化。
    expected: io_validCntDeqVec_0/1 与独立 valid/issued/response 模型逐拍一致。
    oracle: 独立条目状态和端口可接受集合模型；上限/饱和语义保留 inferred。
    completion: 覆盖所有状态变化并完成最终入队/响应/取消对账。
    status: active
  - id: Q-FLUSH-CANCEL
    requirement: FC-FLUSH-CANCEL
    stimulus: 合同确认后提交不同 ROB 指针、level/isFormer 组合并构造 flush 同拍 deq。
    expected: 等待独立合同定义 exact/older-than 删除集合和同拍优先级。
    oracle: 尚无独立依据；仅有 RTL 与 RedirectLevel 编码线索。
    completion: 取得设计负责人合同并补匹配/未匹配正反对照后才能关闭。
    status: deferred
    reason: flush ROB 比较、level/isFormer 与同拍优先级未确认，本轮不把该行为判为 PASS。
```
