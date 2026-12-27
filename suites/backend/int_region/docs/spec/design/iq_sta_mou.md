
# IssueQueueStaMou 设计规格

## 范围与基线

- DUT：`IssueQueueStaMou`，对应 `int_region/iq_sta_mou`，由 `IssueQueueImp` 在 `public-9b0eeb0a5`、`DefaultConfig` 下生成。
- 工程：`ut_project`；真实 RTL 位于 `IssueQueueStaMou/rtl/`，顶层为 `IssueQueueStaMou`。
- 本次提供的独立资料包括 `IssueQueueStaMou/README.md`、`chisel.md`、`design.md`、`verification.md`、`FuType.scala.md`、`Opcode.scala.md` 和 `package.scala.md`。其中行为资料标为设计草稿或实现 intent；完整协议合同和设计 owner 确认仍缺失。

## 责任边界

本 DUT 是 `mou` 功能类别的静态发射队列切片。它接受两个入队口，维护 16 个条目，通过收发端依赖、唤醒、取消、flush 和 single dequeue 端口决定可发射条目，并输出发射 payload、状态计数和 store-queue 唤醒。上游负责产生合法 uop 与准确的依赖状态，下游负责执行和返回响应；跨模块一致性与完整处理器正确性不由本 DUT 单独证明。

## 接口与合法域

- 时钟/复位：`clock`、同步高有效 `reset`；复位撤除后的首个周期不保证可入队，需以 `io_enq_0_ready` 握手。
- 入队：两个输入口 `io_enq_0_*`、`io_enq_1_*`，共同使用 `io_enq_0_ready`。合法事务在上升沿 `valid && ready && !io_flush_valid` 时被接受；未握手轮的 payload 不作为已接受状态。
- 发射：唯一导出出口 `io_deqDelay_0_valid/bits_*` 与 `io_deqDelay_0_ready`。观察 payload 在 valid 周期的上升沿；`ready` 只作为下游消费/通知条件，不改变已选择条目的时序。
- 状态/唤醒：`io_validCntDeqVec_0` 是 5 位余量计数；`io_wakeupToLRQ_0_valid/bits_*` 是 store-queue 侧通知；二者与发射相应周期采样。
- 控制：`io_flush_*` 按 ROB 指针和 level 表示重定向；`io_og0Cancel_*`、`io_ldCancel_*` 表示撤销/加载依赖取消；多源 `wakeupFrom*` 与响应 `og0Resp/s0Resp/s2Resp` 是上游/执行单元给出的合法事件。未连接的内部字段无法由顶层证明。

## 主要风险

- `chisel.md` 是实现摘录而非独立协议合同，精确的 flush、取消、唤醒优先级和同拍入出队行为需要以 RTL 对照并保留 `inferred/open` 依据。
- 顶层仅有 single dequeue 口，原本部分状态和调试输出未导出；只能对导出端口能证明的行为下结论。
- RTL 规模较大，Entry 状态机含随机初始化、响应重试和多种 wakeup 来源；未覆盖分支不能据结构或简单冒烟宣称完成。
- 生成的 16 条目队列需要区分 entry 字段保持、ready/wakeup 解除依赖、取消回滚、满队列反压和单目标发射仲裁。

## 行为要求

下列要求的来源和顺序来自启动时已提供的输入资料及真实 RTL。资料没有给出独立协议合同，因此功能规则都保留为 `inferred`，不冒充 `confirmed`；每项 `next_action` 指明确认所有权的下一步。合法激励必须遵守真实上游的编码和握手，不能用非法随机探针代替功能反例。

```yaml
kind: design
dut: IssueQueueStaMou
behavior_groups:
  - id: "FG-ACCEPT"
    behavior: "复位和合法入队后维护条目的身份、payload、可用空间与唯一发射"
    source: "IssueQueueStaMou/rtl/IssueQueueStaMou.sv#L398-L399,L590-L706,L770-L870"
    responsibility: "本层 IssueQueueStaMou 负责入队 accept、shared ready、条目字段保持和 single-dequeue payload"
    requirements: ["FC-RESET", "FC-ENQ", "FC-PAYLOAD"]
  - id: "FG-ELIGIBILITY"
    behavior: "来源依赖就绪、匹配 wakeup 与 stu/mou fuType 共同决定可发射资格，状态计数反映余量"
    source: "IssueQueueStaMou/rtl/IssueQueueStaMou.sv#L424-L493,L887-L998,L1168-L1199"
    responsibility: "本层负责依赖、唤醒、fuType 门控和可见计数；上游 producer 提供合法键和状态"
    requirements: ["FC-DEPENDENCY", "FC-WAKEUP", "FC-STATUS"]
  - id: "FG-ISSUE"
    behavior: "单发射口按优先级和 age 选择条目，并在 downstream ready 握手后通知 LRQ"
    source: "IssueQueueStaMou/rtl/IssueQueueStaMou.sv#L490-L496,L583-L695,L1125-L1167"
    responsibility: "本层负责单目标仲裁、issued 去重、deq/LRQ 相位；执行器负责真正消费和响应"
    requirements: ["FC-ARB", "FC-DEQ-HANDSHAKE"]
  - id: "FG-EXCEPTION"
    behavior: "flush/redirect、cancel 和 failed response 对在途条目进行清除、撤销或重试"
    source: "IssueQueueStaMou/chisel.md#L19-L70;IssueQueueStaMou/rtl/EntriesStaMou.sv#L2275-L2350"
    responsibility: "本层负责队列侧清除/取消状态与禁止错误发射；ROB/执行器负责生成合法控制"
    requirements: ["FC-FLUSH", "FC-CANCEL"]
requirements:
  - id: "FC-RESET"
    statement: "复位后队列清空，io_enq_0_ready 为 0，io_deqDelay_0_valid 为 0，且不保留旧条目的发射"
    precondition: "同步 reset=1，所有外部控制与入队 valid 可同时存在"
    observation: "reset 周期及逐周期采样 io_enq_0_ready、io_deqDelay_0_valid 与状态计数"
    timing: "在 clock 上升沿采样复位后状态；复位撤除后只接受 ready 握手"
    source: "IssueQueueStaMou/rtl/IssueQueueStaMou.sv#L697-L706"
    basis: "inferred"
    next_action: "设计 owner 确认同步复位及复位后 ready/valid 的验收合同"
  - id: "FC-ENQ"
    statement: "合法输入在 io_enq_0_ready && valid && !flush 时进入队列；双口同拍 valid 时均按其编码被接受（受队列可用空间约束）"
    precondition: "reset 已撤除，io_enq_0_ready 为高；输入 payload 满足 uop 编码和依赖状态"
    observation: "入队握手计数、后续单发射口的条目身份及 io_enq_0_ready 反压"
    timing: "在上升沿计入接受；入队后的状态在下一次采样观察"
    source: "IssueQueueStaMou/rtl/IssueQueueStaMou.sv#L398-L399,L770-L823"
    basis: "inferred"
    next_action: "上游接口 owner 确认 shared ready、双入队竞争和同拍满队列边界"
  - id: "FC-PAYLOAD"
    statement: "条目被发射时，导出的身份和 payload 与最初受令接受的条目逐字段一致，且只发射一次"
    precondition: "条目经合法握手接受且未被 flush/cancel 清除"
    observation: "在 io_deqDelay_0_valid 的真实周期读取 fuType、robIdx、ftq、pdest、rfWen、bank/source、loadDependency 和 og1 payload"
    timing: "发射结果按 single dequeue 的已选择周期在下一拍对外可见；比较只在受令发射周期"
    source: "IssueQueueStaMou/rtl/IssueQueueStaMou.sv#L590-L695,L1161-L1227"
    basis: "inferred"
    next_action: "设计 owner 确认顶层裁剪后应保留的字段及 dequeue 输出时序"
  - id: "FC-DEPENDENCY"
    statement: "条目仅在来源状态就绪或对应 wakeup 解除依赖且 fuType 属于本队列可接收的 stu/mou 位时具备发射资格被选择"
    precondition: "合法 uop 的 srcState、psrc、rfWen、pdest、rcDest 和 fuType 编码满足输入合同"
    observation: "在发射有效沿核对 fuType、dataSources、loadDependency 及等待/放行的相对周期"
    timing: "srcState 或匹配 wakeup 在上升沿更新后，选择/发射按寄存器时序在后续采样观察；不把本轮组合链当成既成结果"
    source: "IssueQueueStaMou/rtl/IssueQueueStaMou.sv#L424-L493,L887-L903"
    basis: "inferred"
    next_action: "需求 owner 确认 fuType 位 17/18 的接受条件及 IQ/WB/Exu wakeup 的优先级"
  - id: "FC-WAKEUP"
    statement: "匹配 rfWen/pdest 或 rcDest 的 WB/IQ/IQ-delayed wakeup 能解除等待条目的来源依赖，并可携带 loadDependency 信息"
    precondition: "已接受条目正在等待匹配来源；wakeup 来源提供合法匹配键和有效值"
    observation: "在 wakeup 后的有限周期内核对发射资格变化、输出 loadDependency 和最终发射"
    timing: "在 clock 上升沿采样 wakeup；依赖解除和发射结果按 DUT 寄存器时序观察"
    source: "IssueQueueStaMou/rtl/IssueQueueStaMou.sv#L131-L238,L887-L998"
    basis: "inferred"
    next_action: "设计 owner 提供多 wakeup 来源冲突、同拍新 wakeup 与条目选择的明确合同"
  - id: "FC-ARB"
    statement: "单发射口每周期最多选择一个可发射条目；complete 组（4-15）优先于 simple 组（2-3），再优先于入队组（0-1），各组内按 age 选择，已发射条目不重复选择"
    precondition: "队列内存在多个同时满足 fuType 与依赖就绪条件的条目"
    observation: "连续 valid 周期的发射身份、io_validCntDeqVec_0 和候选条目的可选择性"
    timing: "选择候选来自当前状态，发射结果在下一拍持有；无候选时 valid=0"
    source: "IssueQueueStaMou/rtl/IssueQueueStaMou.sv#L490-L496,L583-L590,L1125-L1160"
    basis: "inferred"
    next_action: "设计 owner 确认优先级、age 定义、同拍入队参与选择和取消选择规则"
  - id: "FC-DEQ-HANDSHAKE"
    statement: "io_deqDelay_0_valid 表示本拍提交 downstream，只有 valid && io_deqDelay_0_ready 才产生 LRQ wakeup；dequeue ready 不撤销已保持的已选择结果"
    precondition: "合法的 downstream ready 与有资格条目"
    observation: "在 rising edge 读取 valid/ready 和 io_wakeupToLRQ_0_valid，核对 payload 和 sqIdx"
    timing: "dequeue 结果与 LRQ wakeup 均有寄存器相位；wakeup 在握手后下一拍观察"
    source: "IssueQueueStaMou/rtl/IssueQueueStaMou.sv#L590-L695,L1161-L1167"
    basis: "inferred"
    next_action: "下游 owner 确认 ready 反压契约以及 LRQ wakeup 的相位和只对 store 生效的边界"
  - id: "FC-FLUSH"
    statement: "合法 flush/redirect 会清除被其 ROB 范围和 level 覆盖的队列条目，未覆盖条目仍可按原状态发射"
    precondition: "flush 的 robIdx flag/value/isFormer 与 level 编码合法，队列内有被覆盖与不被覆盖条目"
    observation: "flush 后有限窗口内的发射集合、ready 反压和后续新条目的接受"
    timing: "flush 在上升沿生效；按实际 flush 编码与 ROB 指针关系判断保留/清除"
    source: "IssueQueueStaMou/chisel.md#L19-L70;IssueQueueStaMou/rtl/EntriesStaMou.sv#L2343-L2350"
    basis: "inferred"
    next_action: "设计 owner 确认 level、flag、isFormer 的完整比较规则及在途已发射条目处理"
  - id: "FC-CANCEL"
    statement: "og0/load cancel 及响应失败不会使被取消条目产生错误的 downstream valid；合法取消后条目状态按合同回收或重试"
    precondition: "取消信号与对应已发射/依赖条目匹配，输入仍满足协议"
    observation: "取消/失败前后的 io_deqDelay_0_valid、状态计数和后续可发射身份"
    timing: "取消与失败响应在上升沿采样，后续采样判断是否仍输出或重试"
    source: "IssueQueueStaMou/rtl/IssueQueueStaMou.sv#L243-L251,L870-L873;IssueQueueStaMou/rtl/EntriesStaMou.sv#L2275-L2285"
    basis: "inferred"
    next_action: "设计 owner 确认 cancel 与 response 失败的重试/丢弃矩阵，以及是否只在 specific issue timer 生效"
  - id: "FC-STATUS"
    statement: "io_validCntDeqVec_0 反映当前有效且 fuType 可接受条目的计数扣除已发射后的余量，不因仅入队未可发射而错误增加"
    precondition: "队列内有有效条目、issued 状态和 stu/mou fuType 的组合"
    observation: "在每个稳定采样周期读取 5 位计数，并与独立追踪的 eligible/issued 数量比较"
    timing: "计数由当前寄存器状态组合产生，在 rising edge 后稳定采样"
    source: "IssueQueueStaMou/rtl/IssueQueueStaMou.sv#L1168-L1199"
    basis: "inferred"
    next_action: "设计 owner 确认 validCntDeqVec 的精确公式、饱和边界和是否包含被取消条目"
checkpoints:
  - id: "CK-RESET"
    requirement: "FC-RESET"
    stimulus: "在队列非空或已有发射结果时拉高同步 reset，并保持一至两个周期；复位撤除后发一条合法条目"
    observation: "在 reset 周期和撤除后的上升沿采样 io_enq_0_ready、io_deqDelay_0_valid、validCnt 及新条目发射"
    comparison: "复位后 io_enq_0_ready 与 io_deqDelay_0_valid 必须为 0，旧条目不得发射；新条目按 ready 握手接受"
  - id: "CK-ENQ"
    requirement: "FC-ENQ"
    stimulus: "以合法 stu/mou uop 分别驱动单口、双口同拍和满队列；用唯一 robIdx/ftq/ssid 区分条目"
    observation: "每个上升沿采样 ready 与入队 valid，随后在 dequeue valid 周期读取实际条目身份"
    comparison: "只有 valid&&ready&&!flush 的条目进入 oracle；接受集合与最终发射集合逐身份对账，满队列时未 ready 不得重复或丢失"
  - id: "CK-PAYLOAD"
    requirement: "FC-PAYLOAD"
    stimulus: "接受带非默认字段值的单个合法条目，覆盖 stu/mou、rfWen/pdest、robIdx flag/value/isFormer、ftq、imm 和 sqIdx"
    observation: "在发射 valid 周期的真实输出端口逐字段采样 payload"
    comparison: "与接受时保存的独立事务对象逐字段相等，并核对同一身份只出现一次"
  - id: "CK-DEPENDENCY"
    requirement: "FC-DEPENDENCY"
    stimulus: "分别接受源状态 ready 与 busy 的条目，覆盖 fuType stu/mou 及非 stu/mou 编码"
    observation: "在有限窗口内逐周期看 dequeue valid，等待条件满足后再看发射顺序"
    comparison: "busy 条目在匹配 wakeup 前不得发射；非 stu/mou 不得发射；满足依赖与 fuType 条件后在完成窗口内发射"
  - id: "CK-WAKEUP"
    requirement: "FC-WAKEUP"
    stimulus: "接受来源状态为 busy 的条目，然后注入与其 psrc/pdest 匹配的 WB、IQ 或 IQ-delayed wakeup，并保留一个不匹配对照"
    observation: "在 wakeup 后的每个 rising edge 采样 dequeue valid、dataSources、loadDependency 与身份"
    comparison: "匹配 wakeup 后条目在有限周期内变为可发射并携带对应依赖；不匹配 wakeup 不改变等待状态"
  - id: "CK-ARB"
    requirement: "FC-ARB"
    stimulus: "先填充多条相同 fuType 的可发射条目，再逐条触发或保持候选；覆盖 complete/simple/enq 类别以及同组不同到达顺序"
    observation: "连续上升沿采集 dequeue valid 和身份，记录每次选择后的 validCnt"
    comparison: "每拍至多一条；优先级 complete>simple>enq、组内 oldest；一个接受条目最多被选中一次，终态无候选时 valid=0"
  - id: "CK-DEQ-HANDSHAKE"
    requirement: "FC-DEQ-HANDSHAKE"
    stimulus: "接受带唯一 sqIdx 的合法条目，分别在 deqDelay ready=0 和 ready=1 时消费 valid"
    observation: "在 valid 周期和 ready 周期采样 dequeue payload、ready 与下一拍 io_wakeupToLRQ_0_valid/bits_*"
    comparison: "dequeue 结果按寄存器相位呈现；仅在 valid&&ready 后的对应拍出现 LRQ wakeup，sqIdx 与已发射条目一致"
  - id: "CK-FLUSH"
    requirement: "FC-FLUSH"
    stimulus: "队列中放入不同 ROB 身份的条目，施加与其中一个范围匹配的合法 flush，并保留范围外对照条目"
    observation: "flush 后连续上升沿观察 dequeue valid、ready 与后续新条目"
    comparison: "被覆盖条目不得发射，未覆盖对照按原状态继续；若 oracle 范围规则尚不明确，保留两侧证据并标为 inferred"
  - id: "CK-CANCEL"
    requirement: "FC-CANCEL"
    stimulus: "在已发射条目对应的周期施加合法 og0/load cancel，并在另一例施加响应 failed/finalSuccess 对照"
    observation: "取消/失败前后采样 dequeue valid、状态计数、LRQ wakeup 和后续同身份条目"
    comparison: "取消/失败不得造成未经授权的重复发射；成功或重试边界按当前推断记录，合同冲突保留为 open"
  - id: "CK-STATUS"
    requirement: "FC-STATUS"
    stimulus: "分别构建空、仅不可发射、可发射、已发射和被 flush/cancel 的条目集合，覆盖 5 位边界"
    observation: "在每个稳定 rising edge 采样 io_validCntDeqVec_0，并与独立追踪的 valid/eligible/issued 集合计算值比较"
    comparison: "计数与独立集合的余量公式一致；不把未 ready 或已清除条目算作可发射余量"
```
