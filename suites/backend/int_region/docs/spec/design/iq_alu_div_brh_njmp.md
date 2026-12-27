
# IssueQueueAluDivBrhNjmp 设计规格

## 本次对象与输入边界

本次验证的导出顶层是 `IssueQueueAluDivBrhNjmp`，逻辑身份为 `int_region/iq_alu_div_brh_njmp`。任务输入登记的基线为 `public-9b0eeb0a5` / `DefaultConfig`；相关独立资料记录上游提交为 `9b0eeb0a578200b0cff50e0f03f10d459adef1ab`，源码位置为 `src/main/scala/xiangshan/backend/issue/IssueQueue.scala:70`。这一身份、基线和切点由任务启动时提供的 `IssueQueueAluDivBrhNjmp/README.md` 与 `IssueQueueAluDivBrhNjmp/design.md` 给出，状态为 `confirmed`。

可观察对象是 `IssueQueueAluDivBrhNjmp/rtl/IssueQueueAluDivBrhNjmp.sv` 及其提取闭包。端口包含时钟、复位、flush、两个入队有效端口共享的 ready 控制、旧一代响应/取消输入、WB/IQ/Exu 唤醒输入、LRQ 取消输入、两个解码或发射输出，以及唤醒和计数器旁路输出。接口方向、位宽和组合依赖以本轮 RTL 盘点为准；这些 RTL 事实只作为实现与观察准备，不单独成为已确认的功能合同。

## 责任边界

本 DUT 是 `Alu/Div/Brh/Njmp` 共享整数发射队列的集成实例，负责在合法入队条件、唤醒和 flush/redirect 条件下保存未发射 uop 的队列状态，筛选可发射项，按实例配置选择至多两个出队通道，并生成对应发射载荷与 wakeup 侧带信息。它的本层承诺覆盖队列占用、源操作数就绪、发射资格、通道分配、响应/取消、flush 后的可见状态以及 `deqDelay`、`deqOg1Payload`、`wakeupToIQ`、`validCntDeqVec` 等导出结果。

跨队列唤醒网络、寄存器堆实际读数据、执行单元功能结果、ROB 提交顺序、上游 uop 编码的合法性以及下游消费者是否正确使用这些侧带信息，不由该切点独占证明；涉及这些交互时只验证本 DUT 的输出与状态后果，并明确责任承接。端口没有直接导出的内部状态只在有端口级可观察结果时判定，否则保持未证明。

## 参数、主要风险与覆盖目标

导出 RTL 已固定为本次 `DefaultConfig` 的具体参数化结果，没有可覆盖的 Verilog parameter。后续规格必须按实际导出端口逐项确认其中有界容量、两类队列项数量、双出队通道、WAKEUP 来源、响应与取消路径、flush 级联及特殊 payload 宽度，不能从逻辑无关的其他 IssueQueue 实例外推。

主要风险包括：两个入队源共享 `enq_0_ready` 时的接受语义；同拍入队、出队、flush、响应和取消的优先级；源状态更新与唤醒旁路；旧/新 ROB/flush 比较；队列满与空洞下的编码策略；两个出队通道的稳定互斥与无重复发射；以及导出端对可能有用字段的裁剪。行为覆盖目标按后续确认的 FG/FC/CK 建立，至少覆盖正常吞吐、源未就绪到唤醒、填满与回绕、双宽发射、flush/redirect、取消/重发、同拍竞争、两路入队源及所有支持的功能类型；实现覆盖需逐项解释未命中原因，不能自行删减目标。

## 退出条件与交付方式

本轮采用“真实 RTL 实测后如实交付”的退出方式：所有 active 场景必须在本次构建的真实 DUT 上执行，使用独立于 DUT 内部的预期和检查点比较；正常通过保留运行、节点与覆盖证据，真实设计失败保留 FAIL 并归入 `docs/bugs/open/`，验证设施错误则修复后复验。若缺少独立资料而只能从 RTL 推断，相关要求标为 `inferred` 或 `open` 并写清补证动作，不能宣称已确认。

硬件通过的条件是：全部必验 active 场景实际执行并通过，所有确认的需求均有可观察检查，覆盖目标达到或每个缺口有明确依据，且当前构建、用例和证据一致。报告交付不等同于硬件通过；若保留真实 FAIL、缺少外部独立依据、未覆盖项或工具阻塞，最终报告必须明确标为未通过/未完成并给出影响、证据位置和可继续的下一步。当前阶段只约定范围，不声称任何设计或功能已经验证。

## 接口与观察精度

导出接口是固定的扁平端口，没有可调 Verilog 参数。时钟为 `clock`，复位为 `reset`；导出包含 1 个 `io_enq_0_ready`、2 组 `io_enq_[0..1]` 载荷、1 组 flush、两路 `og0Resp`/`og1Resp` 响应、WB/IQ/Exu 唤醒输入、`og0Cancel`/`ldCancel`、两个发射输出 `io_deqDelay_[0..1]`、两个 `io_deqOg1Payload_[0..1]`、1 路 `io_wakeupToIQ_0` 与两个 `io_validCntDeqVec_[0..1]`。`io_enq_0_ready` 是两个入队源共同使用的顶层 ready；入队双方的合法握手必须按下文共同 ready 判断。

| 观察组 | 实际导出字段 | 可证明的内容 | 不能单独证明的内容 |
|---|---|---|---|
| 入队控制 | `io_enq_0_ready`, `io_enq_[0..1]_valid` | 上游看到何时允许接受；需要同时核对 valid、ready 与 flush | 内部逐槽占用；须由出队、计数与后续行为交叉确认 |
| flush | `io_flush_valid` 及 `level`/ROB 指针 | 按 ROB 指针选择取消范围、同拍抑制入队 | 无输出时内部每个槽的精确状态 |
| 发射通道 0/1 | `io_deqDelay_[0..1]_*` | 选中条目的类型、来源、ROB 身份、载荷与是否发射 | 未发射条目在内部槽中的精确索引 |
| 响应与取消 | `io_og0Resp_*`, `io_og1Resp_*`, `io_og0Cancel_*`, `io_ldCancel_*` | 失败后是否重发射、成功是否退休、取消是否抑制发射 | 未被顶层导出或未被选择路径覆盖的内部支路 |
| 唤醒侧带 | `io_wakeupToIQ_0_*` | 发射后应传播的目的寄存器、依赖和复制信息 | 下游是否正确消费；由上游合同承接 |
| 计数观测 | `io_validCntDeqVec_[0..1]` | 每个通道的可发射有效项计数和扣除关系 | 精确槽位分布；不能替代逐项发射证据 |

生成顶层的 `validVec`、`issuedVec`、`canIssueVec`、`srcReadyVec` 和 `fuTypeVec` 没有导出，只保留了 `validCntDeqVec` 与发射输出。因此凡需判断某一 uop 是否被选中，必须从给定输入历史、响应状态和真实发射载荷反查；不能声称直接观察了内部向量。`og0Resp_1_failed`、`og1Resp_1_finalSuccess` 与 port 0 的失败/成功路径不对称，属于后续必须动态确认的观察风险。

## 行为要求

以下要求先由上游设计意图快照推导，再用本轮 RTL 核对可观察性。除对象身份与基线外，当前没有接口负责人签认的独立队列协议条款，故行为合同均标为 `inferred`，执行前仍需通过系统级消费者编码和负责人复核收紧合法域。

```yaml
kind: design
dut: IssueQueueAluDivBrhNjmp
behavior_groups:
  - id: FG-ADMISSION
    behavior: 合法入队事务的控制、保存与有界容量
    source: IssueQueueAluDivBrhNjmp/chisel.md
    responsibility: 本层 IssueQueue 负责共享 ready、两入队源和 18 项存储；ROB 指针生成和上游 uop 合法性由 producer 承接
    requirements: [FC-ENQ-ADMISSION, FC-ENQ-CAPACITY]
  - id: FG-READY-ISSUE
    behavior: 源就绪判定、发射资格、功能通道分配与候选选择
    source: IssueQueueAluDivBrhNjmp/chisel.md
    responsibility: 本层 IssueQueue 负责依赖来源过滤、唤醒解除阻塞、按功能类型选路和年龄策略；实际执行结果及跨队唤醒注入由 Exu/WB 上游承接
    requirements: [FC-SRC-READY, FC-ISSUE-ELIGIBILITY, FC-FU-PORT, FC-AGE-ORDER]
  - id: FG-ISSUE-OUTPUT
    behavior: 发射载荷、IQ wakeup 侧带与通道计数观测的一致性
    source: IssueQueueAluDivBrhNjmp/chisel.md
    responsibility: 本层 IssueQueue 负责 deqDelay、deqOg1Payload、wakeupToIQ 和 validCntDeqVec；下游消费者是否按侧带读寄存器与写回不由本层证明
    requirements: [FC-DEQ-PAYLOAD, FC-WAKEUP, FC-COUNTER]
  - id: FG-LIFECYCLE
    behavior: 发射后响应、失败重试、执行/load/flush 取消、ROB 范围 flush 与复位生命周期
    source: IssueQueueAluDivBrhNjmp/chisel.md
    responsibility: 本层 IssueQueue 负责响应驱动的 issued/valid 状态、取消及重置；重定向范围判断、LQ/Exu 取消生成由对应上游模块承接
    requirements: [FC-RESPONSE-RETIRE, FC-FLUSH, FC-CANCEL, FC-RESET]
requirements:
  - id: FC-ENQ-ADMISSION
    statement: 当队列 ready 为真且未处于 flush 时，每个 valid 入队源在上升沿形成接受，并保存其 ROB 身份、来源状态、功能类型与发射载荷；flush 同拍不得接受新 uop
    precondition: reset 已释放，输入符合上游 RegionInUop 编码，ready 和 flush 值由顶层真实引脚提供
    observation: 入队后后续 deqDelay/deqOg1Payload、validCntDeqVec 与响应/取消行为
    timing: 在 enq_valid 与 enq_0_ready 同时为真的上升沿接受；flush 有效时同拍不接受
    source: IssueQueueAluDivBrhNjmp/chisel.md
    basis: inferred
    next_action: 请上游接口负责人确认两个 enq 源共享 io_enq_0_ready 时的同时接受和 ready 时序合同
  - id: FC-ENQ-CAPACITY
    statement: 本实例提供 18 项存储，前 2 项为入队暂存项，之后为 6 个 simple 与 10 个 complex 项；可接受性随有效空间和已发射状态变化且有界
    precondition: 队列状态来自本轮导出 RTL，不施加未确认的后端配置自定义
    observation: 满队列时 ready 行为、持续占用与逐步发射/退休释放
    timing: ready 在连续压力下必须最终限制而不溢出；精确有效空间阈值由本轮 RTL 与运行确认
    source: IssueQueueAluDivBrhNjmp/rtl/IssueQueueAluDivBrhNjmp.sv
    basis: inferred
    next_action: 从上游 IssueBlockParams/getIQName 配置确认 18/2/6/10 参数并形成独立合同
  - id: FC-SRC-READY
    statement: 仅当所有实际依赖源均已就绪时条目才可发射；立即数/零寄存器或初始 srcState=rdy 的依赖无需等待，阻塞寄存器源在匹配 psrc 的 WB/IQ 唤醒到达后解除阻塞
    precondition: srcType/psrc/srcState 组合来自合法 RegionInUop，唤醒信号携带相应 rfWen、pdest 和依赖信息
    observation: 阻塞期间 deqDelay 不发射，唤醒后后续周期可发射，且发射载荷保留来源和 loadDependency 侧带
    timing: 唤醒对源就绪的组合旁路和寄存更新在真实上升沿后核对；不默认无界完成
    source: IssueQueueAluDivBrhNjmp/chisel.md
    basis: inferred
    next_action: 从上游 producer 合同确认 srcType、srcState 与 WB/IQ wakeup 的合法编码、同拍旁路时序和 load dependency 合法域
  - id: FC-ISSUE-ELIGIBILITY
    statement: 只有 valid 且尚未退休、所有源就绪的条目可被选中；已发射未完成的条目不得重复发射，响应失败后可重新满足发射资格
    precondition: 无 flush 或取消阻断，响应输入满足已发射条目的时序关系
    observation: 每个 deqDelay_valid、ROB 身份、fuType 和首错后的重复发射
    timing: 发射选择发生在上升沿采样前组合区，deqDelay_valid 在对应输出周期有效
    source: IssueQueueAluDivBrhNjmp/chisel.md
    basis: inferred
    next_action: 向设计负责人确认 issued/issueTimer 的响应阶段约束和重发射可达条件
  - id: FC-FU-PORT
    statement: 发射通道 0 只服务 ALU/Div 功能类型，通道 1 只服务 Brh/Njmp 功能类型；两通道可在同拍独立发射不同合法类别
    precondition: 入队 fuType 为上游 FuType one-hot 枚举中的 alu/div/brh/jmp 之一
    observation: 两路 deqDelay_valid、deqDelay_bits_fuType 与对应 ROB 身份
    timing: 任一合法功能类型只能在配置到对应功能的通道出现，禁止跨通道和同一条目双通道重复发射
    source: IssueQueueAluDivBrhNjmp/chisel.md
    basis: inferred
    next_action: 确认当前 DefaultConfig 下 port 0 的 alu/div 映射、port 1 的 jmp/brh 映射及同时发射合法性
  - id: FC-AGE-ORDER
    statement: 对同一通道的多个可发射候选，按配置的年龄策略选择最老条目；不同类别的优先级由真实选择策略决定，但不能遗漏合法可发射项或无限饿死
    precondition: 多个有效且满足源就绪与通道约束的条目共存
    observation: 连续发射的 ROB 身份集合、顺序与有界完成
    timing: 每个发射周期逐拍观察；在有界激励窗口内逐条结清
    source: IssueQueueAluDivBrhNjmp/chisel.md
    basis: inferred
    next_action: 取得最老选择、complex/simple 优先级与入队槽旁路的独立微架构合同；运行前仅按可区分行为设计成对样本
  - id: FC-DEQ-PAYLOAD
    statement: deqDelay 与 deqOg1Payload 必须保持被选中条目的身份和载荷字段，至少包括 fuType、ROB、chanelIdx、来源、rfWen/pdest、ftq/立即数及相应配置域
    precondition: 条目由合法 enq 输入产生且未被 flush 取消
    observation: 真实 deqDelay/deqOg1Payload 各导出字段与原始输入及中间唤醒状态的逐项比较
    timing: 在 deqDelay_valid 为真的周期连同旁路输出采样；未发射时不得产生虚假的已发射身份
    source: IssueQueueAluDivBrhNjmp/chisel.md
    basis: inferred
    next_action: 补消费者对每个侧带字段的独立合同，确认端口裁剪字段是否全部需要
  - id: FC-WAKEUP
    statement: 条目发射后，io_wakeupToIQ_0 在配置的延迟语义内发布对应 wakeup；目的寄存器、写寄存器资格、loadDependency、is0Lat 与复制到 7 个消费者的字段应由发射条目和 replaceRCIdx 决定
    precondition: 该实例配置了可产生 IQ wakeup 的执行单元，输入 uop 写寄存器字段合法
    observation: 发射后 wakeupToIQ_valid 与 rfWen/pdest/copy/loadDependency/rcDest 字段
    timing: 按执行单元延迟队列的真实有效周期观察；不确定执行单元还受 og0 响应取消约束
    source: IssueQueueAluDivBrhNjmp/chisel.md
    basis: inferred
    next_action: 取得该实例 wakeup 延迟配置及 og0Cancel/flush 取消语义的负责人确认
  - id: FC-RESPONSE-RETIRE
    statement: 已发射条目的 og0/og1 失败响应取消该次发射并允许重试；og1 finalSuccess 在对应 issueTimer/deqPortIdx 条件下使条目退休并释放容量；响应不得错误结清另一通道或另一 ROB
    precondition: 响应按已发射通道与阶段关系输入，issueTimer/deqPortIdx 由真实周期保持
    observation: 发射后是否重发、validCntDeqVec 变化、队列腾空后 ready 恢复
    timing: 响应失败对下一周期状态生效，成功在匹配的 og1 阶段退休；同拍响应和新入队的交互单独核对
    source: IssueQueueAluDivBrhNjmp/rtl/EntriesAluDivBrhNjmp.sv
    basis: inferred
    next_action: 确认 port 0/1 的 og0/og1 响应组合、失败重发次数和 finalSuccess 的合法阶段；当前资料不足以把响应序列视为已确认合同
  - id: FC-FLUSH
    statement: flush 有效时按 ROB 指针范围取消尚未退休条目，抑制同拍入队并阻止被取消项发射；范围外条目保留且之后仍可发射
    precondition: flush 的 level/robIdx 指针组合来自合法 ROB 重定向，条目携带可比较 ROB 身份
    observation: flush 前后 deqDelay 的 ROB 身份、剩余项的后续发射和 validCntDeqVec 变化
    timing: flush 在有效上升沿生效，对被取消条目形成可见取消/清空后果
    source: IssueQueueAluDivBrhNjmp/chisel.md
    basis: inferred
    next_action: 取得 Redirect/ROB 指针环绕及 level 比较的独立合同，并确认在途响应与 flush 的同拍优先级
  - id: FC-CANCEL
    statement: og0/iq-flush/load 取消条件命中在途发射时，不得把已取消条目当成成功完成；对应取消应影响 wakeup sideband、issued 状态和重发射资格
    precondition: 取消信号与已发射条目的 exu/loadDependency 对应，合法取消时序由执行单元和 LQ 产生
    observation: deqDelay 后续有效性、wakeupToIQ 取消/缺省行为、条目是否能再次发射或退休
    timing: 按 cancel 输入的阶段定义在真实周期采样；不能把 tag 不匹配的取消当作该条目的副作用
    source: IssueQueueAluDivBrhNjmp/chisel.md
    basis: inferred
    next_action: 请执行单元与 LQ 负责方确认 og0Cancel、ldCancel 的编码、exu 索引和同拍优先级
  - id: FC-COUNTER
    statement: validCntDeqVec_0/1 按各通道可接受的有效条目数生成，并在当前配置下扣除已发射但尚未最终成功及同拍最终响应，用于下游调度观测
    precondition: DefaultConfig 启用 dispatch IQ balance optimization 的导出逻辑与响应时序一致
    observation: 每个稳定周期两路 validCntDeqVec 与由逐项事务推导的期望计数
    timing: 与 enq/deq/response 同拍变化按真实上升沿后的组合/保存值核对
    source: IssueQueueAluDivBrhNjmp/rtl/IssueQueueAluDivBrhNjmp.sv
    basis: inferred
    next_action: 确认 EnableDispatchIQBalanceOpt 的当前配置值及计数下溢/饱和合同
  - id: FC-RESET
    statement: reset 生效清除队列有效状态、发射保持与入队 ready；复位释放后不得泄出复位前条目，并应在容量允许且非 flush 时恢复接受
    precondition: reset 可在空闲或在途状态下施加，复位后输入从合法初态开始
    observation: 复位后多周期的 deqDelay_valid、wakeupToIQ_valid、validCntDeqVec 与 ready 恢复
    timing: 在 reset 有效沿采样清除结果，复位释放后的首次 ready 接受按真实节拍核对
    source: IssueQueueAluDivBrhNjmp/chisel.md
    basis: inferred
    next_action: 确认 async/sync reset 的使用约定及复位释放后这一周期 ready 的消费者预期
checkpoints:
  - id: CK-ENQ-ADMISSION
    requirement: FC-ENQ-ADMISSION
    stimulus: reset 后分别在 enq 0、enq 1 及两路同时送入 ROB 身份不同的立即数/就绪 uop，并在另一拍保持 valid 同时置 flush
    observation: 在 ready=1 的上升沿后逐拍采样 deqDelay、deqOg1Payload 与 validCntDeqVec；flush 拍不产生被接受项
    comparison: 用独立输入历史核对每个被接受身份恰好出现一次、字段不变，flush 拍送入项不得出现
  - id: CK-ENQ-CAPACITY
    requirement: FC-ENQ-CAPACITY
    stimulus: 保持目标类型源均就绪并持续合法入队，达到填满阶段；随后逐项发射但不立即退休，再发 finalSuccess 释放
    observation: 连续采样共享 ready、deqDelay_valid、validCntDeqVec 和最终退休后的 ready/发射结果
    timing: 在有界窗口内检查 ready 最终阻止溢出、所有已接受未退休项仍可逐条结清
    comparison: 独立容量模型核对已接受数不超过 18；满时 0 溢出，退休后容量可复用
  - id: CK-SRC-READY
    requirement: FC-SRC-READY
    stimulus: 对同一通道分别送入 srcState=busy 的寄存器依赖、立即数/零寄存器源、以及带匹配/不匹配 pdest 的 WB/IQ 唤醒序列
    observation: ready 后持续采样 deqDelay_valid 与该条目的来源/loadDependency 字段；匹配唤醒后观察首个发射周期
    comparison: 独立依赖状态机预测阻塞、唤醒解除和发射字段；不匹配唤醒不得解除依赖，立即数源不得等待
  - id: CK-ISSUE-ELIGIBILITY
    requirement: FC-ISSUE-ELIGIBILITY
    stimulus: 发射一条可完成的 uop 后不立即给成功响应，再分别提供响应失败和 finalSuccess；同时保持新的可发射项
    observation: 在每次 deqDelay_valid 上升沿记录 ROB/fuType；失败响应后的后续周期是否重发，成功响应后该身份是否永久消失
    comparison: 独立 issued/outstanding 模型：未决项不得并发重复，失败后至多一次重试，成功后不再发射
  - id: CK-FU-PORT
    requirement: FC-FU-PORT
    stimulus: 分别及成对入队 alu、div、brh、njmp 四类合法 uop，确保源均就绪
    observation: 同拍采样两路 deqDelay_valid、fuType 与 ROB 身份
    comparison: alu/div 只能由 port 0 发射，brh/njmp 只能由 port 1；同一条目不得双路出现，成对输入可在同一周期各出现一次
  - id: CK-AGE-ORDER
    requirement: FC-AGE-ORDER
    stimulus: 在单通道建立多条可发射候选，按插入身份轮换顺序并覆盖 simple/complex 类与同拍新入队旁路
    observation: 连续发射序列的 ROB 身份，直到独立模型中的所有候选均已结清或无合法候选
    comparison: 与独立年龄/优先级模型逐项比较；只接受能由声明策略区分的顺序，并检查无丢失、无重复、无饿死
  - id: CK-DEQ-PAYLOAD
    requirement: FC-DEQ-PAYLOAD
    stimulus: 送入具有非零且彼此不同的 fuType、fuOpType、ROB、chanelIdx、psrc/pdest、ftq、imm、RAS、rfWen 与依赖字段的合法 uop
    observation: 在 deqDelay_valid 为真的同拍读取对应 deqDelay_* 与 deqOg1Payload_*，并读取 validCntDeqVec
    comparison: 按身份逐字段对比原始输入和已发生的源变化；无效拍不得把历史载荷误记为一次发射
  - id: CK-WAKEUP
    requirement: FC-WAKEUP
    stimulus: 发射 rfWen=1 的 alu/div uop，给出非零 pdest/依赖/replaceRCIdx；覆盖正常完成与匹配 og0Cancel/清除条件
    observation: 在配置延迟的有效周期采样 wakeupToIQ_0_valid、rfWen、pdest、is0Lat、依赖、rcDest 含义之间先核对合法延迟
    comparison: 独立 wakeup 延迟/侧带预期核对主字段和 7 份 copy 字段；取消后不得继续发布已被取消的成功 wakeup
  - id: CK-RESPONSE-RETIRE
    requirement: FC-RESPONSE-RETIRE
    stimulus: 分别让 port 0、port 1 发射，按候选阶段给出 og0/og1 failed 与 og1 finalSuccess，并混入另一通道响应和不同 ROB 的响应
    observation: 响应后的后续 deqDelay、validCntDeqVec 与 ready 恢复；按真实计时确认首次重发或消失
    comparison: 独立 outstanding 表仅按匹配通道/阶段结清；失败项必须可重试，成功项不得重发，其他项不受影响
  - id: CK-FLUSH
    requirement: FC-FLUSH
    stimulus: 先建立多个带不同 ROB 指针的未发射/已发射条目，再以合法 level/robIdx 施加一次范围性 flush；覆盖 flush 同拍 enq 和 flush 后新条目
    observation: flush 前后每拍采样 deqDelay_valid、ROB 身份、validCntDeqVec 与新入队接受结果
    comparison: 独立 ROB 范围模型判断应取消/保留集合；被取消身份永久不发射，范围外项仍发射，flush 当拍 enq 不被计入
  - id: CK-CANCEL
    requirement: FC-CANCEL
    stimulus: 让已发射 uop 携带非零 exu source/loadDependency，在合法 og0 或 load 阶段施加匹配取消，再插入 tag 不匹配的对照取消
    observation: 取消拍及后续数拍采样 deqDelay、wakeupToIQ、validCntDeqVec 和该 uop 的再次发射/退休
    comparison: 独立取消阶段模型：匹配取消影响该未决项且不误伤其他项，不匹配取消无副作用；不得把取消项记为最终成功
  - id: CK-COUNTER
    requirement: FC-COUNTER
    stimulus: 顺序构造空队列、单/多可发射项、已发射未退休、失败重发、成功退休、flush 与复位边界
    observation: 在每个稳定上升沿后采样 io_validCntDeqVec_0/1，并与同拍独立模型可发射/未决集合比较
    comparison: 独立计数模型按通道可接受性和 issued/finalSuccess 扣减计算；差值必须与可解释运行事务一致，不把饱和/下溢当作通过
  - id: CK-RESET
    requirement: FC-RESET
    stimulus: 在空队列和有未决条目的两种前态下施加 reset，复位后保持无输入数拍，再恢复合法入队/响应
    observation: 复位有效沿后的 deqDelay_valid、wakeupToIQ_valid、validCntDeqVec、enq_0_ready 与复位后首项行为
    comparison: 独立复位模型要求旧条目全部消失、无虚假 wakeup/发射；容量允许且非 flush 时 ready 在真实契约节拍恢复
```
