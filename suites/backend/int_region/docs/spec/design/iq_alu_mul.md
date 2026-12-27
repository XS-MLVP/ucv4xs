
# IssueQueueAluMul 设计规格

## 范围与来源

本次验证对象是由 `IssueQueueAluMul/rtl/IssueQueueAluMul.sv` 导出的生成顶层 `IssueQueueAluMul`，基线为 `public-9b0eeb0a5`、`DefaultConfig`。设计身份来自启动时提供的 `IssueQueueAluMul/README.md`、`IssueQueueAluMul/design.md` 和 `IssueQueueAluMul/chisel.md`；上游功能编码来自 `IssueQueueAluMul/FuType.scala.md`、`IssueQueueAluMul/Opcode.scala.md` 与 `IssueQueueAluMul/package.scala.md`。RTL 只用于确认实际端口、位宽、实例参数和实现观察，不能单独充当独立行为依据。

本 DUT 是整数域 ALU/MUL 发射队列，负责接收最多两个入队通道的微操作，保存条目及其源操作数就绪状态，在操作数、发射端口和功能单元忙状态允许时选择条目，产生经一级延迟的发射请求，并维护唤醒、忙碌表和取消/冲刷后的条目状态。取指、译码、重命名、执行单元运算、寄存器堆读写、ROB 提交与跨队列调度不由本 DUT 证明；测试环境必须按真实 producer/consumer 合同提供合法输入，并明确哪些外围状态是驱动假设。

生成的端口和参数将作为实现绑定证据：两个 `io_enq_*` 入队端口、一个 `io_deqDelay_0` 发射端口、20 个条目（2 个入队槽、6 个简单条目、12 个复杂条目），功能类型位对应 `FuType.alu` 和 `FuType.mul`。`io_flush`、唤醒源、`og0Resp`/`og1Resp`、忙碌表、`og0Cancel` 与 `ldCancel` 均属于本层可观察或需要解释的外部事件；具体合法域与时序在后续需求阶段逐条核实。

| 行为族 | 本层责任 | 独立来源 | 当前状态 |
|---|---|---|---|
| 入队与容量 | 仅在 ready 握手时接收，保持合法条目字段 | `IssueQueueAluMul/chisel.md` 的 `IssueQueueIO` 与 IssueQueueImp | 已规格化，FC-ENQ-* 为 confirmed |
| 源就绪与唤醒 | 按源状态、唤醒源和依赖更新可发射性 | `IssueQueueAluMul/chisel.md` 的条目/唤醒连接；RTL 仅辅助定位 | 源就绪已规格化；精确唤醒为 inferred |
| 选择与发射 | 从可发射条目按年龄和功能类别选出至多一条，并在一拍后输出 | `IssueQueueAluMul/chisel.md` 的 `deq` 选择路径 | 已规格化，FC-AGE-SELECT/FC-DEQ-* 为 confirmed |
| 忙表与响应 | 根据发射响应维护忙碌状态，未完成/失败时约束后续发射 | `IssueQueueAluMul/chisel.md` 的 busy-table 与 response 路径 | 已规格化，精确时序为 inferred |
| 冲刷与取消 | 在合法 flush/redirect、响应失败和 load cancel 条件下移除或阻止发射 | `IssueQueueAluMul/chisel.md` 的 flush、og/ld cancel 路径 | 已规格化，精确边界为 inferred |
| 复位 | 复位后队列为空、ready/valid 与内部年龄状态回到确定值 | `IssueQueueAluMul/chisel.md` 与生成 RTL 的 reset 行为 | 已规格化，精确范围为 inferred |

## 责任边界与风险

本 DUT 的验收重点是：接受/拒绝事务、条目字段保持、源就绪与唤醒、年龄选择、发射 payload、忙表/响应反馈、冲刷与取消，以及复位后的可观察状态。外围模块必须保证输入编码落在合法域内；若独立资料不足以定义某个边界，则该边界保持 `inferred` 或 `open`，不能用 RTL 当前行为反过来宣称规格正确。

主要风险包括：

- `io_enq_*_bits_fuType` 是 32 位独热编码，而生成的 `deqDelay_0_bits_fuType` 只保留当前配置选择的位；若测试只比较输出功能码而不核对输入身份和字段保持，会漏掉宽度裁剪或编码错误。
- 队列有简单/复杂条目分区和年龄仲裁；只测单条或单一功能类型无法证明满队列、双入队、两类同时可发和背压后的顺序。
- `io_deqDelay_0_valid` 是寄存后的发射结果；必须把接受沿、选择拍和输出拍区分开，并核对取消/冲刷是否阻止或撤销输出。
- 唤醒与忙表是跨模块状态；把外围输入任意拉高会制造非法激励，必须按 producer 的真实编码和依赖历史构造。
- 现有公开文档来自设计意图快照，未必规定所有取消、异常和复位竞争；这些规则在独立依据补齐前只能作为候选，不得写成 confirmed。

## 覆盖目标与退出条件

本轮按启用工作流完成设计规格、实现、真实构建、真实运行、覆盖审阅和交付报告。退出分为两种交付口径：

1. **硬件通过**：所有 active 场景均使用真实 DUT 执行，逐例通过独立 oracle/checker，必要的正反对照和自检通过，功能覆盖达到验证规格约定的目标，且没有未解释的真实 FAIL、ERROR、UNCERTAIN 或必测缺口。
2. **报告交付**：若真实 RTL 在合法输入下失败，保留该 FAIL 及原始波形、构建和逐例 CASE 证据并归因；若独立资料不足导致必测项无法判定，明确标为 `open`/`inferred`/待测并说明影响。报告交付不等于硬件通过。

本规格只定义要求和检查办法，不把尚未执行的设计检查写成验证结果。后续实现必须把每条可确认要求落到独立来源、功能组、检查点和场景；未运行、不可观察或仍待确认的范围在最终报告中保持未证明。

## 接口与观察精度

实际顶层包含两个 `DecoupledIO` 入队端口（`io_enq_0/1`，由共享的 `io_enq_0_ready` 控制）、一个没有外部 backpressure 的发射端口（`io_deqDelay_0`）、一个伴随的 `io_deqOg1Payload_0`、一个 `io_wakeupToIQ_0` 唤醒输出、一个 `io_wbBusyTableWrite_0_intWbBusyTable` 忙碌表输出和 `io_validCntDeqVec_0` 计数输出。输入侧的 `io_flush`、`io_og0Resp_0`、`io_og1Resp_0`、`io_wbBusyTableRead_0_intWbBusyTable`、唤醒与取消端口必须由外围按当前实例配置驱动。

可观察性边界如下：发射有效、发射身份/数据源/负载和源寄存器号可从 `io_deqDelay_0` 与 `io_deqOg1Payload_0` 观察；唤醒可从 `io_wakeupToIQ_0` 观察；忙碌状态只有输出位和下一拍发射行为可用于间接核对。条目内部年龄、简单/复杂槽位选择和未被导出的内部响应状态不能直接观察，不能用读取 DUT 内部信号替代独立 oracle。未由本 DUT 导出的上游编码含义、执行结果和跨队列仲裁属于环境或上层责任。

## 功能要求

下列要求按行为族组织。`confirmed` 只引用启动时提供的独立设计资料；`inferred` 的精确位级行为来自生成 RTL 或公开源码中未完整展开的子模块，必须由后续场景和对照验证，不能仅凭实现反向改写成独立合同。

## 规格复核结论

已将 7 份输入文本的物理行映射到 12 个检查点或具体 `IGNORE` 理由。复核确认：入队握手、字段映射、源就绪、年龄优先级、一拍发射和可见负载由提供的 Chisel/编码资料直接支持；精确唤醒匹配、忙表延迟、响应生命周期、flush/cancel 与复位竞争仍只有生成 RTL 或未展开子模块依据，继续保持 `inferred`，并已在对应要求和检查点中写明待确认动作。原文中未展开的子模块语义没有被伪造成 `confirmed`，也未将性能计数器或未启用功能族纳入本 DUT 的验收信用。

```yaml
kind: design
dut: IssueQueueAluMul
behavior_groups:
  - id: FG-ENQ
    behavior: 合法微操作经共享 ready 握手进入队列并保持字段，容量不足时背压
    source: IssueQueueAluMul/chisel.md
    responsibility: 本层 IssueQueueAluMul；上游负责提供合法 ALU/MUL 编码和字段
    requirements: [FC-ENQ-HANDSHAKE, FC-ENQ-PAYLOAD, FC-ENQ-CAPACITY]
  - id: FG-ISSUE
    behavior: 根据源就绪、唤醒和年龄选择发射最老候选，并在一拍后输出对应负载
    source: IssueQueueAluMul/chisel.md
    responsibility: 本层 IssueQueueAluMul；执行运算和下游消费由执行单元负责
    requirements: [FC-SRC-READY, FC-WAKEUP, FC-AGE-SELECT, FC-DEQ-LATENCY, FC-DEQ-PAYLOAD]
  - id: FG-RESPONSE
    behavior: 忙碌表与执行响应约束已发射条目的后续状态，支持失败重试和最终结清
    source: IssueQueueAluMul/rtl/OthersEntry_72.sv
    responsibility: 本层 IssueQueueAluMul；外围提供符合时序的 og0/og1 响应和 WB 忙碌表
    requirements: [FC-BUSY-TABLE, FC-RESPONSE-LIFECYCLE]
  - id: FG-CONTROL
    behavior: flush/redirect、og/load cancel 与 reset 清除或阻止受影响的在途工作
    source: IssueQueueAluMul/rtl/EntriesAluMul.sv
    responsibility: 本层 IssueQueueAluMul；上游提供合法 ROB/load dependency 控制编码
    requirements: [FC-FLUSH-CANCEL, FC-RESET]
requirements:
  - id: FC-ENQ-HANDSHAKE
    statement: 入队事务仅在对应通道 valid、共享 ready 有效且没有有效 flush 时被接受；未握手或 flush 有效时不得改变已保存的队列内容。
    precondition: 复位已释放；io_enq_* 的字段满足当前 ALU/MUL 编码和合法 producer 约束。
    observation: io_enq_0_ready、io_enq_0_valid、io_enq_1_valid 与后续发射有效/负载。
    timing: 在时钟上升沿采样 valid 与 ready；flush 有效期间抑制同拍入队。
    source: IssueQueueAluMul/chisel.md
    basis: confirmed
  - id: FC-ENQ-PAYLOAD
    statement: 被接受的条目应保持其 ROB/通道身份、源寄存器号、目的寄存器号、rfWen、fuOpType、selImm、imm 和源类型，并在发射时按保存值输出；源数据来源按 zero/imm/reg 规则分类，初始 load dependency 按接口约定进入条目状态。
    precondition: 入队握手成立；源类型与源寄存器号使用合法组合。
    observation: 发射时的 io_deqDelay_0 字段与 io_deqOg1Payload_0 字段。
    timing: 输入字段在入队接受沿保存，发射有效拍输出同一身份；源状态可在后续唤醒中更新。
    source: IssueQueueAluMul/chisel.md
    basis: confirmed
  - id: FC-ENQ-CAPACITY
    statement: 队列在可用条目不足或前一拍已发射条目的占用尚未释放时通过 ready 背压，不能静默覆盖尚未发射的条目；满队列释放空间后应重新允许合法入队。
    precondition: 队列已复位；输入满足合法域；不把 ready 当作每拍必为高的承诺。
    observation: 连续入队、满载时的 io_enq_0_ready、已接受条目的发射结果。
    timing: ready 是寄存后的容量许可，在上升沿前决定握手；释放和下一次 ready 存在确定的寄存延迟。
    source: IssueQueueAluMul/chisel.md
    basis: confirmed
  - id: FC-SRC-READY
    statement: 条目只有在有效、未发射且所需源操作数就绪时才可成为发射候选；未就绪条目必须保持等待，直到源状态满足或有合法唤醒命中。
    precondition: 条目已接受；源状态和 srcType 编码合法；未发生会取消该条目的 flush/cancel。
    observation: 等待期间 io_deqDelay_0_valid 的抑制，以及源就绪后的发射出现。
    timing: 源状态在时钟沿更新，候选选择使用更新后的组合状态；具体同拍唤醒优先级由 FC-WAKEUP 约束。
    source: IssueQueueAluMul/chisel.md
    basis: confirmed
  - id: FC-WAKEUP
    statement: 来自 WB 或 IQ 的合法唤醒若匹配条目的源寄存器和写使能，应使对应源变为就绪并允许发射；发射后 io_wakeupToIQ_0 应携带该发射条目的目的寄存器与写使能。被取消或未匹配的唤醒不得错误解除等待。
    precondition: 唤醒输入符合 producer 的 pdest、rfWen、rcDest 和依赖编码；条目未被 flush。
    observation: 条目从等待到 io_deqDelay_0_valid 的变化、发射字段和 io_wakeupToIQ_0 的后续传播。
    timing: 唤醒匹配和条目源状态在采样沿生效；同拍唤醒对候选选择的可见性按公开路径和定向对照核对。
    source: IssueQueueAluMul/chisel.md
    basis: inferred
    next_action: 用合法的匹配/不匹配/被取消唤醒对照实验核对条目的同拍可发射性和唤醒流水时序，并补独立 Entries 合同来源。
  - id: FC-AGE-SELECT
    statement: 每拍最多选择一个可发射条目；候选同时存在时优先选择复杂条目，其次简单条目，最后入队槽条目；同一类别按年龄选择最老候选，不能重复发射或丢失仍有效的条目。
    precondition: 多个条目同时可发射；队列和年龄状态已经由合法入队建立。
    observation: 连续 io_deqDelay_0_valid 的顺序、负载身份与最终结清。
    timing: 年龄状态在入队/发射沿更新，选择结果在同一拍进入发射延迟寄存器，下一拍出现在 io_deqDelay_0。
    source: IssueQueueAluMul/chisel.md
    basis: confirmed
  - id: FC-DEQ-LATENCY
    statement: 被选中的条目经过一拍寄存后以 io_deqDelay_0_valid 输出；没有合法候选时输出 valid 为低；发射路径不提供外部 backpressure，且不能因未就绪条目而产生伪有效。
    precondition: 队列存在有效条目或为空；输入、响应与取消均处于合法域。
    observation: io_deqDelay_0_valid 与相邻拍的输入/唤醒/响应事件。
    timing: 选择拍为组合仲裁，输出拍为下一时钟沿后的寄存结果；响应和唤醒不得被误当作同拍发射结果。
    source: IssueQueueAluMul/chisel.md
    basis: confirmed
  - id: FC-DEQ-PAYLOAD
    statement: io_deqDelay_0 有效时，其身份、功能类型、源数据来源、exu 来源和 load dependency 必须对应被选中的条目；io_deqOg1Payload_0 的 fuOpType、selImm、imm 与 psrc 字段必须与该条目的保存值一致。
    precondition: 一个合法条目在候选拍被选中，且没有被取消；输出拍未插入无关条目。
    observation: 同一事务在入队接受、候选选择和 io_deqDelay_0/io_deqOg1Payload_0 输出拍的全部可见字段。
    timing: deqDelay 的负载与 valid 同拍对齐；deqOg1Payload 在输出拍对应同一选中条目。
    source: IssueQueueAluMul/chisel.md
    basis: confirmed
  - id: FC-BUSY-TABLE
    statement: 功能单元忙碌表与发射响应共同约束后续发射，忙碌的 ALU/MUL 功能类型不得被错误地同时发射；失败响应应释放相应的阻塞状态，成功响应不应造成永久阻塞。
    precondition: 外围提供的 intWbBusyTable 与 og0/og1 响应符合配置和时序；发射的 fuType 为 alu 或 mul。
    observation: io_wbBusyTableWrite_0_intWbBusyTable、io_deqDelay_0_valid 的抑制与恢复、响应后的后续发射。
    timing: 发射沿写入忙表，读掩码作用于后续候选拍；具体 0/2 拍映射待以独立 FuConfig 合同核对。
    source: IssueQueueAluMul/rtl/FuBusyTableWrite_35.sv
    basis: inferred
    next_action: 获取本配置的 FuConfig 忙表映射或由负责人确认时序，并用 ALU/MUL 成对发射与失败/成功响应验证。
  - id: FC-RESPONSE-LIFECYCLE
    statement: 已发射条目在最终成功响应前保持不可再次发射；最终成功响应释放该条目，失败响应清除已发射状态使其可重新成为候选，响应作用于该发射端口当前尚未结清的条目。
    precondition: 条目已被选中并发出发射；响应来自对应执行端口；无冲突 flush/cancel。
    observation: 响应前后的 io_deqDelay_0_valid、同一身份是否重发，以及条目最终结清。
    timing: 响应在采样沿作用于对应条目的 valid/issued 状态；最终成功与失败具有不同后续结果。
    source: IssueQueueAluMul/rtl/OthersEntry_72.sv
    basis: inferred
    next_action: 获取 Entries/entry 的独立生命周期合同，或由负责人确认成功释放、失败重试和响应匹配规则后再标为 confirmed。
  - id: FC-FLUSH-CANCEL
    statement: 合法 flush/redirect 应按 ROB 指针及 level/former 规则移除受影响条目；og0 失败、og0 取消和 load cancel 应阻止或撤销不应继续发射/唤醒的工作，且不得留下重复或幽灵发射。
    precondition: flush 与 cancel 的 ROB/load dependency 编码由真实 producer 提供；请求作用在合法队列状态。
    observation: 冲刷/取消前后 io_deqDelay_0_valid、io_wakeupToIQ_0、同身份是否再次出现以及后续新事务。
    timing: flush/cancel 在采样沿生效；对于已经寄存的发射或唤醒，需核对被取消拍与后续拍，不能只检查最终空队列。
    source: IssueQueueAluMul/rtl/EntriesAluMul.sv
    basis: inferred
    next_action: 用带可区分 ROB 指针的合法冲刷和带 load dependency 的取消场景核对精确边界；补独立取消协议来源。
  - id: FC-RESET
    statement: 复位期间及复位释放后，队列不得保留旧有效条目，发射/唤醒有效输出应回到无效，ready 在容量允许后恢复；复位后新入队事务不得与复位前身份混淆。
    precondition: reset 为同步或异步生效的 DUT 复位条件按实际端口时序驱动；复位释放后输入合法。
    observation: reset 前后的 io_enq_0_ready、io_deqDelay_0_valid、io_wakeupToIQ_0_valid 及新条目发射结果。
    timing: 复位有效沿清除状态；释放后的首个合法入队与发射按寄存器时序出现。
    source: IssueQueueAluMul/rtl/IssueQueueAluMul.sv
    basis: inferred
    next_action: 用复位前在途条目、复位后新条目的对照确认清除范围和 ready/valid 相位，并补独立复位合同。
checkpoints:
  - id: CK-ENQ-HANDSHAKE
    requirement: FC-ENQ-HANDSHAKE
    stimulus: 复位后分别在 ready 为高、ready 为低及 flush 有效时施加带唯一 ROB/pdest 的合法入队，并在每个条件后继续观察若干拍。
    observation: 每个上升沿记录 io_enq_0_ready、io_enq_0_valid、io_enq_1_valid、io_flush_valid 和后续 io_deqDelay_0_valid/负载。
    comparison: 独立输入历史仅在 valid 且 ready 且未 flush 的沿记账；未接受事务不得出现在发射输出，接受事务在完成义务内必须可追踪至一次发射或合法取消。
  - id: CK-ENQ-PAYLOAD
    requirement: FC-ENQ-PAYLOAD
    stimulus: 接受携带互异 ROB、chanelIdx、pdest、rfWen、fuOpType、selImm、imm、psrc、srcType 和依赖位的 ALU/MUL 条目。
    observation: 在对应 io_deqDelay_0_valid 拍比较身份、fuType、pdest、rfWen、源来源与 loadDependency，并同拍读取 io_deqOg1Payload_0 的 fuOpType/selImm/imm/psrc。
    comparison: 与入队接受沿保存的不可变字段逐项比较；zero/imm/reg 数据来源按公开映射核对，且输出有效必须对应一个已接受且未被取消的条目。
  - id: CK-ENQ-CAPACITY
    requirement: FC-ENQ-CAPACITY
    stimulus: 以未就绪源填满条目，持续施加新入队并记录 ready；随后通过合法唤醒/响应释放条目并继续入队。
    observation: 连续上升沿的 io_enq_0_ready、已接受输入历史、io_validCntDeqVec_0 与所有后续发射身份。
    comparison: 接受数不得超过已观察容量且旧条目不得被覆盖；容量释放后合法入队应恢复，所有已接受且未取消条目在有限完成窗口内逐身份结清。
  - id: CK-SRC-READY
    requirement: FC-SRC-READY
    stimulus: 接受一个 srcState=0 的条目，在无匹配唤醒的窗口内保持输入稳定；再提供合法匹配唤醒使源就绪。
    observation: 等待窗口每个上升沿的 io_deqDelay_0_valid；唤醒后发射有效拍及其身份/负载。
    comparison: 独立就绪模型在源未就绪时禁止候选、就绪后允许候选；若出现提前发射或就绪后有限窗口内无发射即失败，同时核对无额外伪事务。
  - id: CK-WAKEUP
    requirement: FC-WAKEUP
    stimulus: 对等待条目依次施加匹配 pdest/rfWen 的 WB 与 IQ 唤醒、不匹配 pdest、rfWen=0 和被 cancel 的唤醒；每个对照从干净队列开始。
    observation: 每个唤醒沿后的 io_deqDelay_0_valid、发射负载、io_wakeupToIQ_0_valid 与相关身份/依赖字段。
    comparison: 匹配且未取消唤醒应在独立模型预测的拍允许发射；不匹配、无写使能或取消唤醒不得解除等待。对同拍/后续拍的差异保留波形，不以最终是否发射替代时序比较。
  - id: CK-AGE-SELECT
    requirement: FC-AGE-SELECT
    stimulus: 以可区分身份和目的寄存器建立复杂、简单及入队槽候选项，并制造同拍多个可发射及不同到达年龄的条目。
    observation: 每次 io_deqDelay_0_valid 的身份、fuType、pdest 和相邻选择拍；连续记录到所有未取消条目结清。
    comparison: 独立年龄/类别模型按复杂优先于简单、简单优先于入队槽、同类最老的顺序预测；每拍最多一项，无重复或丢失，全部结清。
  - id: CK-DEQ-LATENCY
    requirement: FC-DEQ-LATENCY
    stimulus: 从空队列开始分别保持无候选、接受单个就绪候选、再保持无候选，并插入一个未就绪候选作对照。
    observation: 每个上升沿后的 io_deqDelay_0_valid；将入队/源就绪事件、选择拍和输出拍分别编号。
    comparison: 独立周期模型预测空队列/未就绪时 valid=0，合法候选在选择的下一拍出现且不依赖外部 ready；任何提前、延后或伪有效均判失败。
  - id: CK-DEQ-PAYLOAD
    requirement: FC-DEQ-PAYLOAD
    stimulus: 让 ALU 与 MUL、不同源来源和不同依赖/目的寄存器的条目依次发射，并为每项保留入队字段快照。
    observation: io_deqDelay_0_valid 拍的全部发射字段以及同拍 io_deqOg1Payload_0 字段。
    comparison: 与独立输入记录中由年龄规则选中的唯一条目逐字段比较；输出 fuType 只允许对应 alu/mul 独热位，其他位不得伪造，字段不得错配到另一事务。
  - id: CK-BUSY-TABLE
    requirement: FC-BUSY-TABLE
    stimulus: 在队列中预置多个 ALU/MUL，先发射一项并在不同拍提供成功/失败 og0/og1 响应，同时观察 io_wbBusyTableWrite_0_intWbBusyTable。
    observation: 忙表输出每一位、io_deqDelay_0_valid 的抑制/恢复拍以及被选中功能类型；保留成功与失败对照。
    comparison: 将输出与配置化忙表生命周期模型比较，并验证忙碌时禁止对应功能类型、失败后释放、成功后不永久阻塞。精确 0/2 拍映射缺少独立 FuConfig 来源时保持待确认，不能把 RTL 当前值直接当 oracle。
  - id: CK-RESPONSE-LIFECYCLE
    requirement: FC-RESPONSE-LIFECYCLE
    stimulus: 发射一个带唯一身份的条目，先保持响应缺省，再分别施加失败响应和最终成功响应；对 ALU/MUL 各做一组。
    observation: 响应前是否保持不再发射；失败响应后的重发拍；最终成功响应后的额外发射/唤醒。
    comparison: 独立生命周期模型预测响应前不重复、失败后同身份可重试、最终成功后条目释放且有限窗口内无幽灵输出；所有比较绑定同一身份和响应拍。
  - id: CK-FLUSH-CANCEL
    requirement: FC-FLUSH-CANCEL
    stimulus: 在等待与已发射条目并存时施加覆盖部分 ROB 指针的合法 flush，并分别施加匹配/不匹配的 og0Cancel 与 ldCancel。
    observation: 控制沿前后 io_deqDelay_0_valid、io_wakeupToIQ_0_valid、同身份再次出现和未受影响条目的后续发射。
    comparison: 独立 ROB 顺序/level/former 和 load dependency 模型预测保留集合与禁止输出；受影响条目不得再发射或唤醒，未受影响条目仍应完成，不留下重复/幽灵事务。
  - id: CK-RESET
    requirement: FC-RESET
    stimulus: 先在队列中建立等待和已发射条目，施加复位并释放，再接受带全新身份的新条目。
    observation: reset 期间及释放后的 io_enq_0_ready、io_deqDelay_0_valid、io_wakeupToIQ_0_valid，以及新条目的发射输出。
    comparison: 复位后旧条目输出必须消失，ready 按容量恢复，新条目按独立队列模型发射且不混入旧身份；完成义务包含有限窗口内无旧有效输出。
```
