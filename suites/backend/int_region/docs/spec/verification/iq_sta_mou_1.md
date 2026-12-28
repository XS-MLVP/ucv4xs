
# IssueQueueStaMou_1 验证规格

## 验证目标与独立预期边界

本规格把 `docs/spec/design/IssueQueueStaMou_1.md` 中的 11 条 FC 和 11 个 CK 展开为可执行场景与逐结果矩阵。每个事务以唯一、非零的身份字段（ROB、FTQ、uop、pdest、SQ）建立独立输入账本；比较器不读取 DUT 内部条目作为 expected。复位、完成和超时后的静默由有限观察窗口及未结账本共同判定。

输入盘点没有提供与当前基线一致、内容完整的独立微架构或接口协议合同：`design.md`、`verification.md` 为 TODO，`chisel.md` 首行要求补充独立协议预期。因此所有正向预期目前都只是同版本设计意图与独立输入账本推导的 `inferred` 预期；已执行结果只能作为候选行为证据，整体硬件验收仍因缺少 `confirmed` 合同保持 `INCOMPLETE`。开放边界以 `gap` 或 `deferred` 明示，不伪造通过。

## 等价类与区分性设计

| 场景 | 合法前态与历史 | 合并/拆分依据 | 区分性正反对照 | 核心比较 | 状态 |
|---|---|---|---|---|---|
| `S-RESET` | 等待条目或已发射条目存在时断言异步复位 | 等待与已发前态都可能留下残余 valid/issued 状态，合在同一场景但分别构造 | 复位前有事务、复位后无旧输出、新事务可完成 | 输出 valid/ready 与身份账本 | active |
| `S-ENQ` | 空队列、单通道、同拍双通道、满容量、释放后重试 | 接受、并发与背压共享同一容量账本，但逐结果分开 | enq0/enq1/双发、ready 低保持、空间释放 | 接受集合、输出身份、无重复 | active |
| `S-ENQ1-READY` | 父级对 enq1 ready 的独立端口绑定 | 顶层仅导出共享 ready，缺父级绑定证据 | 待父级连接确认 | 独立 ready 绑定与背压合同 | deferred |
| `S-ISSUE-ELIG` | 源就绪/未就绪、同拍匹配唤醒、取消信号 | 资格与唤醒旁路/取消互为对照，不能由端口名推断 | 未就绪静默、已就绪发射、匹配旁路、取消阻断 | deq valid/payload 与输入账本 | active |
| `S-ARB` | 多 ready 条目跨 comp/simp/enq 区及区内不同年龄 | 精确优先级和年龄分别为独立承诺 | 成对交换候选身份 | 输出顺序与唯一性 | active |
| `S-PAYLOAD` | Stu/Mou 多条目共存、字段图案相互冲突 | 两种 FuType 和字段身份可分别暴露串扰 | Stu、Mou、低位与全字段身份 | deq/og1 与输入原件 | active |
| `S-PAYLOAD-IMM-HIGH` | imm[31:12] 与仅导出 imm[11:0] 的边界 | 缺下游 Sta/Mou 对高位用途的独立合同 | 尚无可判定的高位正反样本 | 待 immediate 消费者合同 | deferred |
| `S-OUTPUT` | 单条和连续可发事务，ready=1 正常输出 | 输出登记相位可由 ready=1 候选合同判定 | 单条与连续两笔有效输出 | valid 相位、载荷、LRQ fire | active |
| `S-OUTPUT-READY0` | deqDelay ready=0 的保持或丢弃边界 | 缺下游 ready/valid 协议确认 | 尚未形成独立预期 | 待 ready=0 消费合同 | deferred |
| `S-RESP` | og0/s0/s2 failed 后重试，随后 s2 finalSuccess | 三个失败阶段和最终清除可能独立出错 | 无响应、逐级失败、成功后静默 | 同身份输出次数与状态回收 | active |
| `S-RESP-CONFLICT` | failed 与 finalSuccess 同拍冲突 | 缺执行单元响应协议和同拍优先级 | 尚无可判定的冲突样本 | 待响应冲突合同 | deferred |
| `S-WAKEUP` | srcState=0；WB/IQ/延迟唤醒匹配、错配、0 延迟与 load cancel | 匹配、来源、取消分别可改变是否发射 | 正匹配、不匹配、取消命中、无关活跃条目 | deq 输出与独立匹配账本 | active |
| `S-FLUSH` | 多 ROB 指针条目，无 flush 与全清除式 flush，同拍 enq | 否决/清除与同拍 enq 优先级是可观察结果 | 无 flush 保留、flush 清项、flush 拍拒绝 enq | deq/LRQ 静默与新事务 | active |
| `S-FLUSH-PARTIAL` | ROB 环边界与 level/isFormer 组合的部分命中 | 独立成员规则缺失，不能由 RTL 表达式冒充 oracle | 尚未形成可判定的正反样本 | 待 `Redirect.needFlush` 合同 | deferred |
| `S-LRQ` | 不同 SQ 字段的事务在 ready=1 fire 后观察 LRQ 与空拍 | fire 后一拍的 valid 与字段可独立比较 | ready=1 正向与空拍静默 | 下一拍 wakeup valid/sqIdx | active |
| `S-LRQ-READY0` | deqDelay ready=0 是否为合法生产压力 | 同 OB-DEQ-READY，缺下游 ready/fire 合同 | 尚未形成独立预期 | 待 ready=0 与 fire 合同 | deferred |
| `S-COUNT` | 空、单/双 enq、1..3 个 issued、失败回退、成功回收 | 计数在各状态边界变化不同 | 入队增、发射减、失败/成功恢复、空队列下溢 | `io_validCntDeqVec_0` 与独立状态账本 | active |
| `S-COUNT-OVER3` | issued 大于 3 的折扣上限与同拍可见性 | 缺父级 dispatch 对 cap=3 与 feasibility 的消费合同 | 尚未形成独立预期 | 待 dispatch 消费合同 | deferred |

## 结果矩阵与退出约定

- 所有 `planned` 单元必须在真实 DUT 的对应场景中通过 `ut_check` 以独立账本 expected 与当前端口采样 actual 比较。未运行、被首错阻断或只有 bin 命中不算通过。
- `gap` 只说明资料、合法域或观察合同不足；不删除要求、不降低已有目标。关闭后必须补场景和 `planned` 单元并重新运行。
- 当前有机运行只允许写 `docs/reviews/` 或交付报告，不回填本规格。最终结论须区分结构就绪、构建成功、测试执行和硬件合同通过。

```yaml
kind: verification
dut: IssueQueueStaMou_1
behavior_matrix:
- id: M-RESET-QUIET
  scenario: S-RESET
  checkpoint: CK-RESET
  outcome: 复位期间及释放后无旧事务输出
  status: planned
- id: M-RESET-RECOVER
  scenario: S-RESET
  checkpoint: CK-RESET
  outcome: 复位释放后新事务可正常发射
  status: planned
- id: M-ENQ-ACCEPT-ONE
  scenario: S-ENQ
  checkpoint: CK-ENQ
  outcome: 单通道接受并按共享 ready 保存
  status: planned
- id: M-ENQ-DUAL
  scenario: S-ENQ
  checkpoint: CK-ENQ
  outcome: 同拍双通道均被接受且身份不串扰
  status: planned
- id: M-ENQ-BACKPRESSURE
  scenario: S-ENQ
  checkpoint: CK-ENQ
  outcome: 满容量 backpressure 与释放后恢复
  status: planned
- id: M-ENQ-SHARED-GAP
  scenario: S-ENQ1-READY
  checkpoint: CK-ENQ
  outcome: enq1 的独立 ready 端口绑定合同
  status: gap
  reason: 'OB-ENQ1-READY 缺父级对 enq1.ready 的绑定证据，需父级集成确认'
- id: M-ELIG-READY
  scenario: S-ISSUE-ELIG
  checkpoint: CK-ELIG
  outcome: 源就绪事务进入发射
  status: planned
- id: M-ELIG-BLOCKED
  scenario: S-ISSUE-ELIG
  checkpoint: CK-ELIG
  outcome: 源未就绪事务保持静默
  status: planned
- id: M-ELIG-BYPASS
  scenario: S-ISSUE-ELIG
  checkpoint: CK-ELIG
  outcome: 匹配唤醒可在旁路路径使事务可发
  status: planned
- id: M-ELIG-CANCEL
  scenario: S-ISSUE-ELIG
  checkpoint: CK-ELIG
  outcome: 0 延迟取消或 load cancel 阻止错误发射
  status: planned
- id: M-ARB-COMP
  scenario: S-ARB
  checkpoint: CK-ARB
  outcome: comp 候选优先于 simp/enq
  status: planned
- id: M-ARB-SIMP
  scenario: S-ARB
  checkpoint: CK-ARB
  outcome: simp 候选优先于 enq
  status: planned
- id: M-ARB-AGE
  scenario: S-ARB
  checkpoint: CK-ARB
  outcome: 同区内较早入队候选先发
  status: planned
- id: M-PAYLOAD-STU
  scenario: S-PAYLOAD
  checkpoint: CK-PAYLOAD
  outcome: Stu 发射全字段保真
  status: planned
- id: M-PAYLOAD-MOU
  scenario: S-PAYLOAD
  checkpoint: CK-PAYLOAD
  outcome: Mou 发射全字段保真且与 Stu 不串扰
  status: planned
- id: M-PAYLOAD-IMM-HIGH-GAP
  scenario: S-PAYLOAD-IMM-HIGH
  checkpoint: CK-PAYLOAD
  outcome: 输入 imm[31:12] 的消费者用途
  status: gap
  reason: 'OB-IMM12 只有 RTL 切片和设计注释，缺少下游 Sta/Mou 对 immediate 位段的独立合同'
- id: M-OUTPUT-REGISTER
  scenario: S-OUTPUT
  checkpoint: CK-ISSUE-OUTPUT
  outcome: 选择后下一拍至多一笔 deqDelay valid
  status: planned
- id: M-OUTPUT-READY0-GAP
  scenario: S-OUTPUT-READY0
  checkpoint: CK-ISSUE-OUTPUT
  outcome: deqDelay ready=0 时 valid/payload 保持或丢弃规则
  status: gap
  reason: 'OB-DEQ-READY 缺少下游 ready 保证或通用 valid/ready 协议确认；当前仅能保留观测，不能判通用背压通过'
- id: M-RESP-OG0-FAIL
  scenario: S-RESP
  checkpoint: CK-ISSUE-RESP
  outcome: og0 failed 允许同身份重发
  status: planned
- id: M-RESP-S0-FAIL
  scenario: S-RESP
  checkpoint: CK-ISSUE-RESP
  outcome: s0 failed 允许同身份重发
  status: planned
- id: M-RESP-S2-FAIL
  scenario: S-RESP
  checkpoint: CK-ISSUE-RESP
  outcome: s2 failed 允许同身份重发
  status: planned
- id: M-RESP-SUCCESS
  scenario: S-RESP
  checkpoint: CK-ISSUE-RESP
  outcome: s2 finalSuccess 后同身份彻底清除
  status: planned
- id: M-RESP-CONFLICT-GAP
  scenario: S-RESP-CONFLICT
  checkpoint: CK-ISSUE-RESP
  outcome: failed 与 finalSuccess 同拍冲突的优先级
  status: gap
  reason: 缺少执行单元响应协议，未确认两种响应能否同拍有效及优先级；需执行响应 owner 确认
- id: M-WAKEUP-WB-MATCH
  scenario: S-WAKEUP
  checkpoint: CK-WAKEUP
  outcome: 匹配 WB 唤醒使等待项可发
  status: planned
- id: M-WAKEUP-IQ-MATCH
  scenario: S-WAKEUP
  checkpoint: CK-WAKEUP
  outcome: 匹配 IQ 唤醒使等待项可发
  status: planned
- id: M-WAKEUP-MISMATCH
  scenario: S-WAKEUP
  checkpoint: CK-WAKEUP
  outcome: 错配 pdest 唤醒不使等待项发射
  status: planned
- id: M-WAKEUP-CANCEL
  scenario: S-WAKEUP
  checkpoint: CK-WAKEUP
  outcome: is0Lat 加 og0Cancel 命中时不错误发射
  status: planned
- id: M-WAKEUP-LOAD-CANCEL
  scenario: S-WAKEUP
  checkpoint: CK-WAKEUP
  outcome: loadDependency 命中 ldCancel 时取消源就绪
  status: planned
- id: M-FLUSH-NO-ENQ
  scenario: S-FLUSH
  checkpoint: CK-FLUSH
  outcome: flush 有效拍不接受 enq
  status: planned
- id: M-FLUSH-CLEAR
  scenario: S-FLUSH
  checkpoint: CK-FLUSH
  outcome: flush 命中的在途条目不再发射或唤醒 LRQ
  status: planned
- id: M-FLUSH-PARTIAL-GAP
  scenario: S-FLUSH-PARTIAL
  checkpoint: CK-FLUSH
  outcome: ROB 环边界与 level/isFormer 的部分成员判定
  status: gap
  reason: 缺少独立 Redirect.needFlush 合同；父级 redirect/ROB owner 需提供 level、isFormer、flag/value 环语义
- id: M-LRQ-FIRE
  scenario: S-LRQ
  checkpoint: CK-LRQ-WAKEUP
  outcome: deqDelay fire 后一拍产生一次带正确 SQ 的 LRQ wakeup
  status: planned
- id: M-LRQ-QUIET
  scenario: S-LRQ
  checkpoint: CK-LRQ-WAKEUP
  outcome: 无 fire 及后续空拍不重复产生 LRQ wakeup
  status: planned
- id: M-LRQ-READY0-GAP
  scenario: S-LRQ-READY0
  checkpoint: CK-LRQ-WAKEUP
  outcome: deqDelay ready=0 是否为合法生产压力
  status: gap
  reason: 同 OB-DEQ-READY；缺少下游 ready 与 fire 合同，不能把 ready=0 观测当作通用协议通过
- id: M-COUNT-ENQ
  scenario: S-COUNT
  checkpoint: CK-VALID-COUNT
  outcome: 单/双 enq 后 valid count 增加且符合独立账本
  status: planned
- id: M-COUNT-ISSUED
  scenario: S-COUNT
  checkpoint: CK-VALID-COUNT
  outcome: 1..3 个 issued 时余额扣减正确
  status: planned
- id: M-COUNT-RECOVER
  scenario: S-COUNT
  checkpoint: CK-VALID-COUNT
  outcome: 失败回退和成功回收后计数恢复且不下溢
  status: planned
- id: M-COUNT-OVER3-GAP
  scenario: S-COUNT-OVER3
  checkpoint: CK-VALID-COUNT
  outcome: issued 大于 3 的折扣上限和同拍可见性
  status: gap
  reason: 缺少父级 dispatch 对 validCntDeqVec 折扣上限 3 与同拍 feasibility 的消费合同
scenarios:
- id: S-RESET
  requirement: FC-RESET
  stimulus: 先通过 enq 接受具有唯一身份且处于等待或已发射状态的事务，异步拉高 reset；保持若干拍后释放，再通过 enq0 送入一笔不同身份的新事务。
  expected: reset 高期间 io_enq_0_ready、io_deqDelay_0_valid、io_wakeupToLRQ_0_valid 均为 0；释放后在无新事务时不发射旧身份，新事务最终只发射一次。
  oracle: 独立输入身份账本加同版本 IssueQueue 设计意图；该候选无独立 reset 合同，不作为 confirmed 预期。
  completion: 等待态和已发态两种复位前态均观察，释放后覆盖有限静默窗口并确认新事务或记录超时。
  status: active
- id: S-ENQ
  requirement: FC-ENQ
  stimulus: 从空队列分别用 enq0、enq1 以及同拍双通道送入载荷互异的合法元素；继续入队直到共享 ready 拉低，保持 ready 低时 valid，再通过发射和最终成功释放容量后重试。
  expected: 仅在非复位、flush 低且 io_enq_0_ready 为高时接受 valid；每笔接受事务恰好发射一次且载荷正确，ready 低期间不丢项、不覆盖，容量恢复后重试被接受。
  oracle: 独立按周期记录 accepted 身份的软件账本；两通道共享 ready 的语义仍为 inferred。
  completion: 单通道、同拍双通道、填满背压和恢复后接受均闭环，所有已接受身份结清或有有限窗口超时记录。
  status: active
- id: S-ENQ1-READY
  requirement: FC-ENQ
  stimulus: 待取得父级对 enq1 ready 的真实绑定后，构造 enq1 有效且共享或独立 ready 变化的背压前态。
  expected: 尚不能定义；需明确 enq1 是否复用 io_enq_0_ready 或存在独立 ready 绑定及许可条件。
  oracle: 当前无父级端口绑定证据，不把顶层只导出共享 ready 当作消费者合同。
  completion: 取得父级绑定或集成测试合同后补充合法握手和背压对照，再转为 active。
  status: deferred
  reason: OB-ENQ1-READY 缺父级对 enq1.ready 的绑定证据；由父级集成 owner 确认。
- id: S-ISSUE-ELIG
  requirement: FC-ISSUE-ELIG
  stimulus: 接受源就绪和源未就绪的可区分事务；对未就绪项分别给错配唤醒、同拍匹配 IQ/WB 唤醒、带 is0Lat 的取消及对应 ldCancel 组合。
  expected: 源未就绪且未获得合法旁路、已发射未失败或被取消命中的事务不出现；已就绪及匹配未取消的事务在合同时序内只发射一次。
  oracle: 独立源状态/唤醒/取消匹配账本与同版本设计意图；精确旁路与取消优先级仍待独立合同。
  completion: 就绪、未就绪、匹配旁路和取消四类都真实比较，所有账本事务结清或记录未就绪原因。
  status: active
- id: S-ARB
  requirement: FC-ARB
  stimulus: 填充 comp、simp、enq 三区并让候选同时可发；对跨区候选互换身份，构造两组区内不同入队年龄的候选并依次完成成员。
  expected: inferred 顺序为 comp 先于 simp、simp 先于 enq，区内较早入队者先发；成对置换导致首个可区分身份相应改变，且无重复。
  oracle: 独立 FIFO/年龄计数模型，实现为同版本设计意图；若外部合同只要求 progress，则精确顺序项仍开放。
  completion: comp/simp、simp/enq 边界与至少一组区内年龄反向对照均比较，所有候选最终发射或记录超时。
  status: active
- id: S-PAYLOAD
  requirement: FC-PAYLOAD
  stimulus: 让 Stu 与 Mou 两类合法事务在队列中共存，为每笔设置相互冲突的 ROB、channel、FTQ、uop、psrc/src metadata、rfWen/pdest、SQ 与 immediate 低位图案，使其逐一发射。
  expected: 每次 io_deqDelay_0_valid 时，deqDelay 与 deqOg1Payload 的全部已导出字段均等于同一被选事务的输入原件；immediate 只比较 12 位低位。
  oracle: 独立输入原件账本逐字段比较；高位位段消费者合同缺失，保留 OB-IMM12。
  completion: Stu 和 Mou 各至少一笔且存在多条目共存，每条有效输出完成字段身份比较，无缺失字段被补零。
  status: active
- id: S-PAYLOAD-IMM-HIGH
  requirement: FC-PAYLOAD
  stimulus: 待取得下游 Sta/Mou 对输入 imm[31:12] 的用途合同后，构造高位不同而低位相同的合法事务并观察消费端。
  expected: 尚不能定义；需确认高位是否应保留、截断或由其他路径传递。
  oracle: 当前只有 RTL 切片和设计注释，不把切片现状当作独立消费者合同。
  completion: 取得 immediate 位段合同后补充正反对照并转为 active。
  status: deferred
  reason: OB-IMM12 缺少下游 Sta/Mou 对 immediate 高位的独立用途合同；由下游 owner 确认。
- id: S-OUTPUT
  requirement: FC-ISSUE-OUTPUT
  stimulus: 对唯一可发事务设置 io_deqDelay_0_ready=1，再补连续两笔可发事务，记录每拍 valid、payload 与 LRQ 输出。
  expected: 选择后下一拍至多产生一笔 deqDelay valid；ready=1 时按实现候选同拍 fire 并允许下一拍 LRQ wakeup。
  oracle: 单事务事件账本验证至多一次和寄存相位；ready=0 的消费规则不在本 active 场景内。
  completion: ready=1 单笔输出和连续输出有真实比较；ready=0 交由 S-OUTPUT-READY0 保持 deferred。
  status: active
- id: S-OUTPUT-READY0
  requirement: FC-ISSUE-OUTPUT
  stimulus: 待取得下游 deqDelay ready/valid 协议后，在唯一可发事务输出拍拉低 ready 并保持或恢复。
  expected: 尚不能定义；需确认 ready=0 时 valid/payload 必须保持、允许丢弃还是由上游保证不拉低。
  oracle: 当前无独立下游 ready 合同，不把实现中 ready 只门控 LRQ wakeup 当作通用背压合同。
  completion: 取得 ready 合同后补充保持、释放与丢弃边界对照，再转为 active。
  status: deferred
  reason: OB-DEQ-READY 缺少下游 ready 保证或通用 valid/ready 协议确认；由下游消费 owner 确认。
- id: S-RESP
  requirement: FC-ISSUE-RESP
  stimulus: 对唯一身份事务分别在其对应的 og0、s0、s2 对齐拍注入 failed，等待同身份重试后注入 s2 finalSuccess；另保留无响应负对照。
  expected: failed 后同一有效条目在未 flush/未取消时允许重发；最终成功后该身份不再出现在 deq 或 LRQ，且余额回收。
  oracle: 独立发射次数/响应账本和同版本 issueTimer 设计意图；阶段规则仍无独立合同。
  completion: 三个失败阶段各有重发证据，最终成功后在有限窗口结清；同拍冲突交由 S-RESP-CONFLICT 保持 deferred。
  status: active
- id: S-RESP-CONFLICT
  requirement: FC-ISSUE-RESP
  stimulus: 待取得执行单元响应协议后，构造 failed 与 finalSuccess 同拍作用于同一在途身份的合法冲突样本。
  expected: 尚不能定义；需确认两种响应是否允许同拍有效以及优先级。
  oracle: 当前缺少执行单元响应协议，不把实现 timer 选择结果当作独立优先级合同。
  completion: 取得响应冲突合同后补充同拍正反样本并转为 active。
  status: deferred
  reason: 缺少执行单元响应协议，未确认 failed 与 finalSuccess 能否同拍有效及优先级；由执行响应 owner 确认。
- id: S-WAKEUP
  requirement: FC-WAKEUP
  stimulus: 接受 srcState=0 且 pdest/rcDest/SQ 已知的事务；先发错配 pdest，再分别发匹配 WB、匹配 IQ 与延迟唤醒；另令匹配信号带 is0Lat 并拉起 og0Cancel，或触发对应 ldCancel。
  expected: 错配或取消命中的项不因该唤醒变为可发；匹配且未取消的等待项变为可发并只发射一次，无关已就绪条目的载荷与发射不受影响。
  oracle: 独立 Wakeup/Cancel 账本按 source 类型、pdest、rcDest、loadDependency 与时间匹配；编码与优先级来自 inferred 设计意图。
  completion: WB、IQ、错配、0 延迟取消和 load cancel 均完成正反对照，全部已接受项结清或指出保持未就绪的原因。
  status: active
- id: S-FLUSH
  requirement: FC-FLUSH
  stimulus: 接受多笔具有唯一 ROB 指针的合法事务，先在无 flush 下逐笔发射作为对照；再在在途条目的条件下断言 flush，并在 flush 有效拍同时给 enq valid，之后送入新事务。
  expected: 无 flush 对照正常；flush 有效拍不接收 enq；flush 命中条目不再发射或产生 LRQ wakeup，释放后新事务正常。
  oracle: 独立 ROB 身份账本加同版本设计意图；部分命中成员规则缺少 Redirect.needFlush 合同。
  completion: 无 flush、flush 拍拒绝 enq、全清除候选和新事务恢复均有真实输出证据；部分命中交由 deferred 场景。
  status: active
- id: S-FLUSH-PARTIAL
  requirement: FC-FLUSH
  stimulus: 待取得独立 Redirect.needFlush 合同后，在 ROB flag/value 环边界和 isFormer 变化处构造部分命中 flush，并同时监视被命中与保留下来的身份。
  expected: 尚不能定义；必须由独立 Redirect 合同给出 level、flag、value、isFormer 的成员谓词和 flush 拍握手规则。
  oracle: 当前无独立合同，不读取或复刻 RTL 的 needFlush 表达式作为 golden。
  completion: 取得合同并补正反样本、合法域和完成窗口后转为 active。
  status: deferred
  reason: OB-FLUSH 合同缺失：未提供 Redirect.needFlush 的环顺序、level/isFormer 语义；由父级 redirect/ROB owner 确认。
- id: S-LRQ
  requirement: FC-LRQ-WAKEUP
  stimulus: 发射两笔 SQ 三字段不同的合法事务，在 deqDelay 输出拍给 ready=1，随后保留空拍。
  expected: deqDelay fire 的下一拍恰好产生一次 wakeupToLRQ valid，sqIdx 三字段等于该 fire 项的输入值；后续空拍不产生额外 wakeup。
  oracle: 独立 deq fire 到 LRQ 的一拍流水账本与 SQ 原件；通用 ready 合法域仍为 inferred。
  completion: 两次 ready=1 的不同 SQ 正向与空拍静默均记录；ready=0 交由 S-LRQ-READY0 保持 deferred。
  status: active
- id: S-LRQ-READY0
  requirement: FC-LRQ-WAKEUP
  stimulus: 待取得下游 deqDelay ready 与 fire 合同后，在输出拍保持 ready=0 并随后恢复。
  expected: 尚不能定义；需确认 ready=0 是否为合法生产压力以及未 fire 是否必须阻止 LRQ wakeup。
  oracle: 同 OB-DEQ-READY，当前无独立下游 ready/fire 合同。
  completion: 取得合同后补充 ready=0 与恢复对照并转为 active。
  status: deferred
  reason: 同 OB-DEQ-READY；缺少下游 ready 与 fire 合同，不能把 ready=0 观测当作通用协议通过。
- id: S-COUNT
  requirement: FC-VALID-COUNT
  stimulus: 从空队列依次单笔 enq、同拍双 enq，在保持合法 FuType 下连续发射至 1、2、3 个 issued，随后发 failed 并 finalSuccess；每拍采样 io_validCntDeqVec_0。
  expected: 在 issued 不超过 3 的候选合法域内，计数等于独立账本中的未发有效条目数且空队列不下溢。
  oracle: 独立 accepted/issued/completed 状态账本；折扣上限 3 来自实现设计意图，需 dispatch 合同确认。
  completion: 空、1、2、3、失败回退和成功回收均比较；issued>3 交由 S-COUNT-OVER3 保持 deferred。
  status: active
- id: S-COUNT-OVER3
  requirement: FC-VALID-COUNT
  stimulus: 待取得父级 dispatch 对 validCntDeqVec 折扣上限和同拍 feasibility 的消费合同后，构造 issued 大于 3 且同拍选择发生的合法前态。
  expected: 尚不能定义；需确认 cap=3、issued 计数与组合可见性的消费者规则。
  oracle: 当前缺少父级 dispatch 合同，不把实现 min(issued,3) 当作独立预期。
  completion: 取得消费合同后补充 issued>3 与同拍可见性对照并转为 active。
  status: deferred
  reason: 缺少父级 dispatch 对 validCntDeqVec 折扣上限 3 与同拍 feasibility 的消费合同；由 dispatch owner 确认。
```
