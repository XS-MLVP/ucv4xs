
# IssueQueueAluDivBrhNjmp 验证规格

## 行为划分与预期来源

本 DUT 的行为按四条任务线展开：入队与容量、源就绪与发射选择、发射输出与 wakeup 侧带、响应/取消/flush/复位生命周期。场景均以真实端口事务描述：上游在 `io_enq_*` 送合法 RegionInUop 字段，根据共享 `io_enq_0_ready` 和 `io_flush_valid` 判定接受；DUT 通过 `io_deqDelay_*`、`io_deqOg1Payload_*`、`io_wakeupToIQ_0_*` 和 `io_validCntDeqVec_*` 输出；测试侧按真实响应端口返回 `og0/og1`，并仅在真实采样沿建立预期和比较。

独立预期来源是输入事务历史、FuType/SrcType/SrcState 枚举快照、ROB 顺序规则及每个场景明示的协议不变量，不读取 DUT 内部信号作为答案。由于启动资料中的设计意图没有接口负责人签认的正式队列协议，行为依据仍为 `inferred`；涉及响应相位、取消编码、最老选择和 ready 精确阈值的期望只断言可独立确定的性质，其余在运行中按真实周期记录并保留未确认边界，不能宣称已确认。

| 行为族 × 结果域 | 正常接受/发射 | 阻塞、背压与容量 | 响应/退休/重试 | 干扰或取消 |
|---|---|---|---|---|
| 入队与容量 | `planned`：单/双源接受 | `planned`：满队列阻塞与释放 | — | `planned`：flush 同拍禁止入队 |
| 源与选择 | `planned`：就绪立即源、双通道发射 | `planned`：源未就绪、年龄顺序 | — | `planned`：未决去重 |
| 发射输出 | `planned`：载荷与 wakeup 字段保持 | `planned`：计数扣减 | `planned`：成功退休释放 | `planned`：取消/wakeup 边界 |
| 生命周期 | `planned`：reset 后恢复 | `planned`：满前态 reset | `planned`：失败重发与跨通道隔离 | `planned`：ROB 范围 flush、匹配/不匹配 cancel |

## 场景矩阵

```yaml
kind: verification
dut: IssueQueueAluDivBrhNjmp
behavior_matrix:
  - id: M-ENQ-ACCEPT
    scenario: SC-ENQ-ADMISSION
    checkpoint: CK-ENQ-ADMISSION
    outcome: 单源和双源在 ready 且非 flush 拍被接受并保留身份
    status: planned
  - id: M-ENQ-FLUSH-BLOCK
    scenario: SC-ENQ-ADMISSION
    checkpoint: CK-ENQ-ADMISSION
    outcome: flush 同拍的 valid 入队不得成为已接受事务
    status: planned
  - id: M-CAP-FULL-BLOCK
    scenario: SC-CAPACITY
    checkpoint: CK-ENQ-CAPACITY
    outcome: 连续满载时 ready 最终阻止溢出且已接受项不丢失
    status: planned
  - id: M-CAP-RELEASE
    scenario: SC-CAPACITY
    checkpoint: CK-ENQ-CAPACITY
    outcome: 成功退休释放容量后新条目可接受并发射
    status: planned
  - id: M-SRC-BLOCK
    scenario: SC-SOURCE-READY
    checkpoint: CK-SRC-READY
    outcome: 未匹配唤醒的 busy 源保持阻塞且不发射
    status: planned
  - id: M-SRC-WAKE-READY
    scenario: SC-SOURCE-READY
    checkpoint: CK-SRC-READY
    outcome: 匹配 WB/IQ 唤醒解除依赖并在有界周期内发射
    status: planned
  - id: M-SRC-IMMEDIATE
    scenario: SC-SOURCE-READY
    checkpoint: CK-SRC-READY
    outcome: 立即数和零寄存器源无需等待即可满足发射资格
    status: planned
  - id: M-ELIG-NO-DUP
    scenario: SC-ISSUE-DEDUP-RETRY
    checkpoint: CK-ISSUE-ELIGIBILITY
    outcome: 已发射未获终态响应时同一身份不得被重复发射
    status: planned
  - id: M-ELIG-RETRY
    scenario: SC-ISSUE-DEDUP-RETRY
    checkpoint: CK-ISSUE-ELIGIBILITY
    outcome: 失败响应后同一未完成身份重新满足资格并重发
    status: planned
  - id: M-ELIG-RETIRE
    scenario: SC-ISSUE-DEDUP-RETRY
    checkpoint: CK-ISSUE-ELIGIBILITY
    outcome: finalSuccess 后该身份永久退出且不再发射
    status: planned
  - id: M-FU-ALU
    scenario: SC-FU-ROUTING
    checkpoint: CK-FU-PORT
    outcome: alu 仅从 port 0 发射且身份保持
    status: planned
  - id: M-FU-DIV
    scenario: SC-FU-ROUTING
    checkpoint: CK-FU-PORT
    outcome: div 仅从 port 0 发射且身份保持
    status: planned
  - id: M-FU-BRH
    scenario: SC-FU-ROUTING
    checkpoint: CK-FU-PORT
    outcome: brh 仅从 port 1 发射且身份保持
    status: planned
  - id: M-FU-NJMP
    scenario: SC-FU-ROUTING
    checkpoint: CK-FU-PORT
    outcome: njmp 仅从 port 1 发射且身份保持
    status: planned
  - id: M-FU-DUAL
    scenario: SC-FU-ROUTING
    checkpoint: CK-FU-PORT
    outcome: alu/div 与 brh/njmp 在同拍各发射一次且无重复
    status: planned
  - id: M-AGE-ORDER
    scenario: SC-AGE-ORDER
    checkpoint: CK-AGE-ORDER
    outcome: 多条合法候选按年龄策略有界结清且不丢失或重复
    status: planned
  - id: M-PAYLOAD-PORT0
    scenario: SC-PAYLOAD
    checkpoint: CK-DEQ-PAYLOAD
    outcome: port 0 发射载荷与独立输入记录逐字段一致
    status: planned
  - id: M-PAYLOAD-PORT1-OG1
    scenario: SC-PAYLOAD
    checkpoint: CK-DEQ-PAYLOAD
    outcome: port 1 发射载荷和 deqOg1Payload 分支字段逐项一致
    status: planned
  - id: M-WAKE-NORMAL
    scenario: SC-WAKEUP
    checkpoint: CK-WAKEUP
    outcome: 写寄存器发射产生正确的主 wakeup 目的、资格和依赖字段
    status: planned
  - id: M-WAKE-COPY
    scenario: SC-WAKEUP
    checkpoint: CK-WAKEUP
    outcome: wakeup 七份 copy、is0Lat 与 replaceRCIdx 映射一致
    status: planned
  - id: M-RESP-FAIL-RETRY
    scenario: SC-RESPONSE
    checkpoint: CK-RESPONSE-RETIRE
    outcome: 失败响应不错误退休并允许重发
    status: planned
  - id: M-RESP-SUCCESS
    scenario: SC-RESPONSE
    checkpoint: CK-RESPONSE-RETIRE
    outcome: 最终成功响应结清正确条目并释放容量
    status: planned
  - id: M-RESP-CROSS-ISOLATION
    scenario: SC-RESPONSE
    checkpoint: CK-RESPONSE-RETIRE
    outcome: 另一通道或不同 ROB 的响应不结清当前未决项
    status: planned
  - id: M-FLUSH-CANCEL
    scenario: SC-FLUSH
    checkpoint: CK-FLUSH
    outcome: flush 范围内的未退休条目不再发射
    status: planned
  - id: M-FLUSH-KEEP
    scenario: SC-FLUSH
    checkpoint: CK-FLUSH
    outcome: flush 范围外条目保留并在之后正常发射
    status: planned
  - id: M-CANCEL-MATCH
    scenario: SC-CANCEL
    checkpoint: CK-CANCEL
    outcome: 匹配 og0/load 取消影响对应在途发射且不错误记成功
    status: planned
  - id: M-CANCEL-MISMATCH
    scenario: SC-CANCEL
    checkpoint: CK-CANCEL
    outcome: tag 不匹配的取消不对未决条目或无关条目产生副作用
    status: planned
  - id: M-COUNTER-ELIGIBLE
    scenario: SC-COUNTER
    checkpoint: CK-COUNTER
    outcome: 两通道计数反映可接受且未扣完的有效条目
    status: planned
  - id: M-COUNTER-RESPONSE
    scenario: SC-COUNTER
    checkpoint: CK-COUNTER
    outcome: issued、失败与最终成功按独立事务表扣减计数
    status: planned
  - id: M-RESET-IDLE
    scenario: SC-RESET
    checkpoint: CK-RESET
    outcome: 空队列复位后无虚假发射并恢复 ready
    status: planned
  - id: M-RESET-INFLIGHT
    scenario: SC-RESET
    checkpoint: CK-RESET
    outcome: 有未决项复位后旧身份全部不泄出
    status: planned
scenarios:
  - id: SC-ENQ-ADMISSION
    requirement: FC-ENQ-ADMISSION
    stimulus: 复位释放后，在 enq 0、enq 1 及两路同时由上游提供 ready 就绪且 ROB 身份互异的合法 uop；在另一拍保持 valid 同时置 flush 有效
    expected: 非 flush 且共享 ready 为真的上升沿记录为接受，后续发射集合包含且仅包含这些身份；flush 同拍提议不进入队列
    oracle: 独立输入历史与显式 flush 屏蔽规则，不读取内部 valid 向量
    completion: 所有非 flush 接受项在有限窗口中各发射一次，flush 拍提议永不出现，且计数器与接受历史一致
    status: active
  - id: SC-CAPACITY
    requirement: FC-ENQ-CAPACITY
    stimulus: 保持功能类型合法且源就绪，由上游连续向目标队列填充；随后只发射不退休，再逐条给最终成功响应以释放容量
    expected: 接受数有界为 18，满载时 ready 不再允许额外接受且无覆盖；释放后 ready 恢复并可接受、发射新身份
    oracle: 独立容量账本记录 accept、issue、finalSuccess 和已退休数量
    completion: 覆盖填满、阻塞和至少一次释放后复用，最终所有接受项结清且没有超额接受
    status: active
  - id: SC-SOURCE-READY
    requirement: FC-SRC-READY
    stimulus: 由上游送入 busy 寄存器源、立即数/零寄存器源，并在后续周期分别提供匹配和不匹配 pdest 的 WB/IQ wakeup
    expected: busy 源在匹配唤醒前不发射，不匹配唤醒不解除依赖，匹配唤醒后有界发射；立即数/零源不受寄存器唤醒阻塞
    oracle: 独立每源状态机，从输入 srcType/psrc/srcState 和 wakeup 历史推导 ready
    completion: 三类样本均实际到达并完成发射或明确的阻塞负例观察，无未偿还允许项
    status: active
  - id: SC-ISSUE-DEDUP-RETRY
    requirement: FC-ISSUE-ELIGIBILITY
    stimulus: 发射一个可完成 uop 后延迟响应，期间保留其他可发射项；先对所选通道施加失败响应观察重发，再对最终未决项施加 finalSuccess
    expected: 响应前同一身份不并发重复；失败后该身份可重发且其他身份不丢失；成功后同一身份永久不再发射
    oracle: 独立 outstanding 身份集合与响应结果表，不使用内部 issued 信号
    completion: 每个测试身份经历唯一发出、失败、重发和最终退休的声明路径，记录首响应相位而不假定未确认周期
    status: active
  - id: SC-FU-ROUTING
    requirement: FC-FU-PORT
    stimulus: 分别以及同拍向已就绪队列送入 alu、div、brh、njmp 四类合法 FuType，记录两路发射输出
    expected: alu/div 只由 port 0 输出，brh/njmp 只由 port 1 输出；同拍不同类样本各有一次发射，同一身份不得双路出现
    oracle: FuType 枚举语义与本实例端口类别映射的独立路由表
    completion: 四类各至少发射一次、双通道同拍样本被记录，所有注入身份按预期结清
    status: active
  - id: SC-AGE-ORDER
    requirement: FC-AGE-ORDER
    stimulus: 在同一功能通道预置多条可发射且身份、年龄不同的候选，并加入同拍新入队旁路；逐步退休已发射项
    expected: 同一候选集合中外层优先级策略确定的选择不丢失、不重复，全部合法候选在有限窗口内结清；未确认的老化顺序只作为观察记录
    oracle: 独立年龄账本与声明的类别优先级；对未确认规则使用不变量而非实现分支顺序
    completion: 预置候选和旁路项全部发射或指出首错阻断，形成可判定的顺序观察
    status: active
  - id: SC-PAYLOAD
    requirement: FC-DEQ-PAYLOAD
    stimulus: 向两通道送入所有可区分字段均非零且唯一的合法 uop，覆盖 ALU 与 BRH 两类及不同 fuOpType、ROB、chanelIdx、来源、ftq、imm、RAS 和写回字段
    expected: 每笔真实 deqDelay 有效发射保留其身份、功能、位置与载荷；port 1 的 deqOg1Payload 字段与原始输入逐项相同
    oracle: 独立输入事务表按 ROB 身份保存原始字段，仅更新已明示的唤醒派生字段
    completion: 两路至少各发射一次并逐字段比较，所有注入身份结清，未确认的垃圾字段不作过严比较
    status: active
  - id: SC-WAKEUP
    requirement: FC-WAKEUP
    stimulus: 发射 rfWen=1 的 alu/div uop，提供非零 pdest、loadDependency 和 replaceRCIdx；保持合法响应直到 wakeup 路径观察到，并包含一项取消对照
    expected: 对应有效周期发布一条目的正确的主 wakeup 和七份 copy，资格、is0Lat 与 rcDest 一致；被取消事务不得被当作成功完成
    oracle: 独立 wakeup 事件表从发射身份、pdst、写资格、替换索引和取消条件推导
    completion: 正常主/副本字段完成逐项比较，覆盖一项匹配取消，记录实际延迟相位
    status: active
  - id: SC-RESPONSE
    requirement: FC-RESPONSE-RETIRE
    stimulus: 分别让 port 0 与 port 1 发射，按阶段向对应 og0/og1 输入失败和最终成功，同时输入另一通道及另一 ROB 的对照响应
    expected: 失败响应不结清未决项并可触发重发，最终成功只结清匹配未决项，错误通道/身份的响应不改变目标状态
    oracle: 独立按通道、阶段和身份维护的 outstanding 表；成功与失败结果由测试激励决定
    completion: 覆盖失败、重试成功、跨通道隔离和空队列保持，所有注入身份有明确终态或保留首错
    status: active
  - id: SC-FLUSH
    requirement: FC-FLUSH
    stimulus: 预置多个绑定不同 ROB 指针的未发射和已发射条目，再施加可区分范围的 ROB flush；另拍在 flush 同拍保持 enq valid，并在 flush 后送入新身份
    expected: 范围内未退休身份不再发射，范围外身份保留并发射；flush 同拍新入队不被接受；flush 后新身份正常
    oracle: 独立 ROB 范围比较模型、输入身份表和 flush 拍禁用规则
    completion: 至少一个取消身份、一个保留身份、一个 flush 后身份分别完成；不把 level 语义未确认的情形冒充已确认
    status: active
  - id: SC-CANCEL
    requirement: FC-CANCEL
    stimulus: 让已发射事务携带非零 exu source/loadDependency，在合法取消阶段施加匹配 og0/load cancel，并加入 tag 或时序不匹配的取消对照
    expected: 匹配取消影响该事务且不得形成最终成功，不匹配取消不误伤当前事务或其他身份；后续可观察状态与独立取消表一致
    oracle: 独立 exu/load tag 和阶段表；仅在已确认输入域上作正对照，其他组合只记录观察
    completion: 匹配和不匹配各至少一次，若合法编码或阶段未能确认则保留 gap 和首错，不删除对照
    status: active
  - id: SC-COUNTER
    requirement: FC-COUNTER
    stimulus: 按空队列、单/多可发射、已发射未退休、失败重发、最终成功、flush 和 reset 顺序驱动真实事务
    expected: 每拍 validCntDeqVec_0/1 对应通道可接受的有效未扣减集合；不会因丢项、重复或错误响应产生无法解释的计数
    oracle: 独立逐项事务账本按两通道功能和 accepted/issued/finalSuccess/flush 状态计算计数
    completion: 上述状态转换均观察到计数，剩余差值若来自未确认下溢/饱和规则须保留证据
    status: active
  - id: SC-RESET
    requirement: FC-RESET
    stimulus: 在空队列以及存在未发射和已发射未退休条目的两种前态下施加 reset；复位后无输入观察数拍，再送入合法新 uop
    expected: 至少一侧复位响应使旧身份全部消失、无旧 deqDelay 或 wakeup 泄出；释放后 ready 恢复且新身份正常发射
    oracle: 独立复位账本清空所有未退休身份，并记录旧/新身份集合
    completion: 空闲和在途两种 reset 均执行；若复位类型或 ready 首周期存在未确认边界，记录实际观察和残余
    status: active
```

## 抽样与退出范围

最老选择和复杂队列的内部优先级存在大状态空间，采用定向的最小可区分集合而不是全笛卡尔积：每类功能类型、同拍双发射、源忙到唤醒、失败重发、ROB flush、取消对照和容量边界均取独立身份样本；响应与唤醒的具体阶段在首轮真实运行中记录并冻结为后续回归基线，但不能把 RTL 当前行为反过来标为 confirmed。

本轮计划执行上述全部 active 场景。执行时每个 `planned` 单元必须在真实 DUT 输出比较位置调用 `ut_check`；某个场景的错误可能阻止该节点后续比较，未被到达的矩阵单元保持缺证据，不能算作 PASS。任何真实设计失败保留原始日志、波形和 CASE 报告；如果接口负责人资料仍缺失，最终硬件验收保持 INCOMPLETE。
