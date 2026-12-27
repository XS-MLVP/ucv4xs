
# IssueQueueStdMoud_1 验证规格

## 范围与策略

本验证规格以 `docs/spec/design/IssueQueueStdMoud_1.md` 的 13 个 FC 和 13 个 CK 为基线。输入事务是合法 `stu`/`mou` 微操作；观察面是 `io_deqDelay_0_*`、`io_deqOg1Payload_0_*`、`io_wakeupToLRQ_0_*` 和 `io_enq_0_ready`。内部槽位号、年龄状态和未导出的性能向量不作为 oracle。

验证分为正反对照和边界组合：复位/双入队/背压、公开 payload 保持、忙源门控与 WB/IQ 唤醒、多发射项排序、单次发射与最终完成、og0/s0/s1 失败重试、完全匹配 flush、load cancel 以及 LRQ 唤醒。对于每个可独立出错的结果拆成单独矩阵单元；未确认的跨 ROB flag flush 边界保留为 `gap`，不借用相同输入名制造通过。

| 行为族 | 干净完成 | 失败/重试 | 负对照或边界 | 未证明 |
|---|---|---|---|---|
| 复位与接受 | `M-RESET-RECOVER`、`M-ENQ-DUAL` | — | `M-RESET-QUIESCE`、`M-ENQ-FLUSH-REJECT` | 独立生产者合同 |
| 容量 | `M-CAP-RECOVER` | — | `M-CAP-FULL` | 独立容量合同 |
| Payload | `M-PAYLOAD-DEQ`、`M-PAYLOAD-OG1` | — | — | 未导出内部字段 |
| 源就绪与唤醒 | `M-SOURCE-RELEASE`、`M-WAKEUP-POS` | — | `M-SOURCE-BLOCK`、`M-WAKEUP-NEG` | 全来源交叉 |
| 选择与单次发射 | `M-ORDER-PRIORITY`、`M-ORDER-NO-LOSS`、`M-ISSUE-FINAL-CLEAR` | — | `M-ISSUE-NO-DUP` | 独立优先级合同 |
| 响应 | `M-RESP-FINAL` | `M-RESP-OG0`、`M-RESP-S0`、`M-RESP-S1` | — | 独立阶段协议 |
| Flush | `M-FLUSH-NO-ISSUE`、`M-FLUSH-REMOVE` | — | `M-FLUSH-BOUNDARY` | 跨 flag/年龄比较合同 |
| Load cancel | `M-CANCEL-RECOVER` | — | `M-CANCEL-HOLD` | 独立 cancel 协议 |
| LRQ 唤醒 | `M-LRQ-VALID`、`M-LRQ-FIELDS` | — | — | LRQ 消费侧合同 |

## 独立预期与完成义务

expected 来自输入历史、固定配置和设计规格中明确标注为 `inferred` 的候选规则：接受拍记录每个端口的 ROB、channel、fuType、源寄存器、opcode、sqIdx 和依赖；后续在有效发射拍按身份比较公开字段与顺序。比较器不读取 DUT 内部 `entries` 状态，也不把波形中的实际值反写成 expected。参考模型和 checker 必须保留接受/发射历史、每项最多一次、失败重试次数、最终完成和无额外响应等完成义务。

每个 planned 单元必须在当前真实 RTL 构建下调用一次 `ut_check`，并在有限观察窗口内完成比较；超时、未到预期发射、重复发射或字段不匹配都保留为失败。测试不通过删 bin、放宽字段或降低 goal 取得绿色结果。

## 退出与残余

全部 12 个 active 场景应在当前完整选择中运行，26 个 planned 矩阵单元均需实际比较。`S-FLUSH-BOUNDARY` 在取得独立 RobPtr.needFlush 合同前保持 deferred；所有 `inferred/open` 需求也必须在最终报告中保留来源限制。实际 run、nodeid、原生覆盖和逐例问题写入 `docs/reviews/`、`docs/bugs/` 和 `docs/Report.md`，不回填为规格通过。

```yaml
kind: verification
dut: IssueQueueStdMoud_1
behavior_matrix:
- checkpoint: CK-RESET
  id: M-RESET-QUIESCE
  outcome: 复位稳定窗口内无残留发射或 LRQ 唤醒
  scenario: S-RESET
  status: planned
- checkpoint: CK-RESET
  id: M-RESET-RECOVER
  outcome: 释放复位后 ready 恢复且接受项恰好发射一次
  scenario: S-RESET
  status: planned
- checkpoint: CK-ENQ-ACCEPT
  id: M-ENQ-DUAL
  outcome: 双端口同拍接受时两个合法项均被保留
  scenario: S-ENQ-ACCEPT
  status: planned
- checkpoint: CK-ENQ-ACCEPT
  id: M-ENQ-FLUSH-REJECT
  outcome: flush 有效或 ready 为低时有效输入不被接受
  scenario: S-ENQ-ACCEPT
  status: planned
- checkpoint: CK-CAPACITY
  id: M-CAP-FULL
  outcome: 16 项满时 ready 为低且第 17 项不被接受
  scenario: S-CAPACITY
  status: planned
- checkpoint: CK-CAPACITY
  id: M-CAP-RECOVER
  outcome: 释放入队槽中的项后 ready 恢复且既有项无覆盖丢失
  scenario: S-CAPACITY
  status: planned
- checkpoint: CK-PAYLOAD
  id: M-PAYLOAD-DEQ
  outcome: 发射拍 deqDelay 公开字段与接受历史一致
  scenario: S-PAYLOAD
  status: planned
- checkpoint: CK-PAYLOAD
  id: M-PAYLOAD-OG1
  outcome: 发射拍 deqOg1Payload 字段与接受历史一致
  scenario: S-PAYLOAD
  status: planned
- checkpoint: CK-SOURCE-GATE
  id: M-SOURCE-BLOCK
  outcome: 忙源且无匹配唤醒时不发射
  scenario: S-SOURCE-GATE
  status: planned
- checkpoint: CK-SOURCE-GATE
  id: M-SOURCE-RELEASE
  outcome: 匹配唤醒后忙源恰好发射一次
  scenario: S-SOURCE-GATE
  status: planned
- checkpoint: CK-WAKEUP
  id: M-WAKEUP-NEG
  outcome: 写使能无效或 pdest 不匹配的 wakeup 不解除忙源
  scenario: S-WAKEUP
  status: planned
- checkpoint: CK-WAKEUP
  id: M-WAKEUP-POS
  outcome: 匹配且写使能有效的 wakeup 解除忙源并触发一次发射
  scenario: S-WAKEUP
  status: planned
- checkpoint: CK-ORDER
  id: M-ORDER-PRIORITY
  outcome: 复杂、简单、入队分层及层内年龄顺序与独立模型一致
  scenario: S-ORDER
  status: planned
- checkpoint: CK-ORDER
  id: M-ORDER-NO-LOSS
  outcome: 每拍至多一个发射且所有预期项无丢失无重复
  scenario: S-ORDER
  status: planned
- checkpoint: CK-ISSUE-ONCE
  id: M-ISSUE-NO-DUP
  outcome: 未收到失败或取消前同一 ROB 不重复发射
  scenario: S-ISSUE-ONCE
  status: planned
- checkpoint: CK-ISSUE-ONCE
  id: M-ISSUE-FINAL-CLEAR
  outcome: 最终成功后该项被清除且不再发射
  scenario: S-ISSUE-ONCE
  status: planned
- checkpoint: CK-RESPONSE-RETRY
  id: M-RESP-OG0
  outcome: og0 阶段失败响应使同一项重试一次
  scenario: S-RESPONSE-RETRY
  status: planned
- checkpoint: CK-RESPONSE-RETRY
  id: M-RESP-S0
  outcome: s0 阶段失败响应使同一项重试一次
  scenario: S-RESPONSE-RETRY
  status: planned
- checkpoint: CK-RESPONSE-RETRY
  id: M-RESP-S1
  outcome: s1 阶段失败响应使同一项重试一次
  scenario: S-RESPONSE-RETRY
  status: planned
- checkpoint: CK-RESPONSE-RETRY
  id: M-RESP-FINAL
  outcome: s1 finalSuccess 清除该项且不再重发
  scenario: S-RESPONSE-RETRY
  status: planned
- checkpoint: CK-FLUSH-MATCH
  id: M-FLUSH-NO-ISSUE
  outcome: 完全匹配 flush 命中后该项不再发射或唤醒
  scenario: S-FLUSH-MATCH
  status: planned
- checkpoint: CK-FLUSH-MATCH
  id: M-FLUSH-REMOVE
  outcome: flush 命中项被移除且后续新项仍可接受发射
  scenario: S-FLUSH-MATCH
  status: planned
- checkpoint: CK-FLUSH-BOUNDARY
  id: M-FLUSH-BOUNDARY
  outcome: 跨 ROB flag 与 value 边界的清除集合
  reason: 缺少独立 RobPtr.needFlush 合同；取得合同并补齐正反对照前不能判定。
  scenario: S-FLUSH-BOUNDARY
  status: gap
- checkpoint: CK-CANCEL-LOAD
  id: M-CANCEL-HOLD
  outcome: 仅 ldCancel 不解除忙源也不触发发射
  scenario: S-CANCEL-LOAD
  status: planned
- checkpoint: CK-CANCEL-LOAD
  id: M-CANCEL-RECOVER
  outcome: 取消后独立 wakeup 恢复并恰好发射一次
  scenario: S-CANCEL-LOAD
  status: planned
- checkpoint: CK-LRQ-WAKEUP
  id: M-LRQ-VALID
  outcome: 未取消发射拍 wakeupToLRQ 有效且无发射时不有效
  scenario: S-LRQ-WAKEUP
  status: planned
- checkpoint: CK-LRQ-WAKEUP
  id: M-LRQ-FIELDS
  outcome: wakeupToLRQ 的 sqIdx 三元字段与发射项一致
  scenario: S-LRQ-WAKEUP
  status: planned
scenarios:
- completion: 复位窗口及发射后有限静默窗口内无额外有效输出，且接受项已结清。
  expected: 复位稳定期间无未接受项的发射或 LRQ 唤醒；释放后 ready 恢复，接受项恰好发射一次。
  id: S-RESET
  oracle: FC-RESET 候选规则与输入历史；不读取内部 valid 向量。
  requirement: FC-RESET
  status: active
  stimulus: 在真实 DUT 上保持 reset 并等待稳定沿，释放复位后等待 ready，再提交一个合法 ready stu 项。
- completion: 接受集合与发射集合逐身份对账，负对照在固定窗口内保持无发射。
  expected: 仅 ready&&valid&&!flush 的端口被接受；双端口同拍接受时两个 ROB 均被保留且各发射一次，未接受项不发射。
  id: S-ENQ-ACCEPT
  oracle: 接受拍端口握手历史与 FC-ENQ-ACCEPT 候选规则。
  requirement: FC-ENQ-ACCEPT
  status: active
  stimulus: 复位后在 ready=1 时分别驱动单端口和双端口合法项，并在 ready 为低或 flush 有效时提供有效项作为负对照。
- completion: 所有接受项在释放后唯一发射，未接受项永不出现，背压解除后 ready 恢复。
  expected: 满队列时 ready 为低且第 17 项未被接受；释放后 ready 恢复，已接受的 16 项不被覆盖。
  id: S-CAPACITY
  oracle: 16 项实例边界、ready 候选规则与接受历史。
  requirement: FC-CAPACITY
  status: active
  stimulus: 用忙源项持续填满 16 项，再在 ready 状态下尝试第 17 项；随后 flush 或唤醒释放一项并观察 ready 与后续发射。
- completion: 两项均出现有效发射，所有公开字段完成逐字段比较。
  expected: 发射拍 io_deqDelay_0_* 与 io_deqOg1Payload_0_* 逐字段等于输入历史中的对应项，fuType 保持对应 one-hot 位。
  id: S-PAYLOAD
  oracle: 输入事务历史、FuType/Opcode 编码快照和 FC-PAYLOAD 候选规则。
  requirement: FC-PAYLOAD
  status: active
  stimulus: 接受字段互异的 stu 与 mou 项，设置不同 ROB、channel、rcIdx、isRVC、fuOpType、psrc、sqIdx 和 loadDependency。
- completion: 静默窗口无提前发射，唤醒后有限窗口内完成一次发射。
  expected: 忙源窗口内不发射；匹配 wakeup 后对应 ROB 恰好发射一次。
  id: S-SOURCE-GATE
  oracle: 输入 srcState、wakeup 历史与 FC-SOURCE-GATE 候选规则。
  requirement: FC-SOURCE-GATE
  status: active
  stimulus: 接受 srcState=0 的忙源项，在无匹配 wakeup 下保持数拍，再用匹配 wakeup 解除。
- completion: 负对照窗口静默，匹配后有限窗口内完成一次发射。
  expected: 负对照不解除忙源；匹配 wakeup 后只发射一次。
  id: S-WAKEUP
  oracle: wakeup 字段与忙源身份匹配的输入历史，以及 FC-WAKEUP 候选规则。
  requirement: FC-WAKEUP
  status: active
  stimulus: 对同一忙源依次施加写使能无效、pdest 不匹配的负对照，再施加写使能有效且 pdest 匹配的 WB 或 IQ wakeup。
- completion: 期望序列全部出现一次，且之后静默窗口无额外发射。
  expected: 每拍最多一个有效发射；复杂层优先于简单层、简单层优先于入队层，层内最老优先，同拍 enq_0 早于 enq_1，所有项无丢失。
  id: S-ORDER
  oracle: 独立软件年龄/分层队列模型与接受顺序历史；不使用 DUT 实际顺序反写期望。
  requirement: FC-ORDER
  status: active
  stimulus: 先以受控顺序填入多个忙源项，随后用不同匹配唤醒使多层多项同时可发射，连续观察单发射口。
- completion: 同一 ROB 的发射计数为 1，最终成功后静默窗口无额外响应。
  expected: 收到重试条件前不重复发射；最终成功后该项不再出现。
  id: S-ISSUE-ONCE
  oracle: 接受/发射历史和 FC-ISSUE-ONCE 候选规则。
  requirement: FC-ISSUE-ONCE
  status: active
  stimulus: 接受一个 ready 项并允许发射，在无失败/取消响应下观察若干拍，再在合法阶段给出最终成功。
- completion: 初始发射加三次重试各恰好出现一次，最终成功后有限静默窗口无重发。
  expected: 每个对应失败阶段使同一项重试一次，最终成功清除该项且不再发射。
  id: S-RESPONSE-RETRY
  oracle: 阶段编号候选规则、响应序列与独立发射计数模型。
  requirement: FC-RESPONSE-RETRY
  status: active
  stimulus: 接受 ready 项，按发射后阶段依次施加 og0、s0、s1 失败响应，最后施加 s1 finalSuccess。
- completion: 命中项在有限窗口无发射，新项完成一次发射。
  expected: 命中项不再发射或唤醒，队列仍可接受并发射后续新项。
  id: S-FLUSH-MATCH
  oracle: flush 完全匹配条件、输入历史和 FC-FLUSH-MATCH 候选规则。
  requirement: FC-FLUSH-MATCH
  status: active
  stimulus: 接受忙源项，用 level=1 且 flag/value/isFormer 完全相同的 flush 命中，随后解除源忙并提交新项。
- completion: 合同确认并补齐正反对照后才可关闭。
  expected: 等待独立合同定义应清除集合。
  id: S-FLUSH-BOUNDARY
  oracle: 尚无独立 RobPtr/redirect 合同。
  reason: 缺少 RobPtr.needFlush/redirect flush 独立合同，不能从当前 RTL 猜测跨 flag 边界。
  requirement: FC-FLUSH-BOUNDARY
  status: deferred
  stimulus: 待取得 RobPtr.needFlush 合同后，构造跨 flag 及 value 新于/旧于 flush 指针的在途项。
- completion: 取消后保持静默，恢复后有限窗口内完成一次发射。
  expected: 仅 ldCancel 不使项发射；恢复 wakeup 后恰好发射一次。
  id: S-CANCEL-LOAD
  oracle: 依赖输入历史、cancel 与 wakeup 候选规则。
  requirement: FC-CANCEL-LOAD
  status: active
  stimulus: 接受带活跃 load dependency 的忙源项，先施加对应 ldCancel，再用独立匹配 wakeup 恢复。
- completion: 发射拍完成 valid 与三个 sqIdx 字段比较，无对应发射时不得出现唤醒。
  expected: 同一发射拍 io_wakeupToLRQ_0_valid 有效，sqIdx 三元字段与接受项一致。
  id: S-LRQ-WAKEUP
  oracle: 输入 sqIdx 历史和 FC-LRQ-WAKEUP 候选规则。
  requirement: FC-LRQ-WAKEUP
  status: active
  stimulus: 接受带非零且可区分 sqIdx 的 ready 项并使其发射，排除 flush/cancel。
```
