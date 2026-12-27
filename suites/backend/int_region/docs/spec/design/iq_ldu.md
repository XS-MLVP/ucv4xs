
# IssueQueueLdu 设计规格

## 本次对象与版本

本轮验证对象是任务目标指定的 `public-9b0eeb0a5 / DefaultConfig` 生成 RTL 顶层
`IssueQueueLdu`。输入盘点登记了 12 个 RTL 文件和 7 份资料；RTL 是唯一可执行的实现输入。
当前生成顶层可见 20 个 entry、2 个入队端口、1 个出队端口，并对 LDU 的 `fuType[16]`
进行队列管理和调度。按 RTL 实例连接可读出的当前配置为：20 个 entry，其中 entry 0..1
为直接入队槽，entry 2..7 为 6 个 simple 槽，entry 8..19 为 12 个 complex 槽；只有
1 个 dequeue 端口。

提供的 `IssueQueueLdu/design.md` 仍记录 `public-e716c7658` 的接入样本，与任务目标和
`IssueQueueLdu/README.md` 的 `public-9b0eeb0a5` 不一致。本轮以任务目标和当前登记的
RTL 输入指纹为验证对象，同时保留该版本冲突，不能把旧接入说明当作当前基线的独立合同。

## 资料与依据边界

`UTProject(action="inspect")` 已登记以下资料：

- `IssueQueueLdu/README.md`、`design.md`、`verification.md`：给出职责概述、接入状态和版本线索，但没有完整端口合同、合法输入编码或时序验收条款。
- `IssueQueueLdu/chisel.md`：同基线 `IssueQueue.scala` 设计意图，说明 `IssueQueueImp` 的入队、发射、唤醒、冲刷和取消结构，但文件明确标注仅设计意图。
- `IssueQueueLdu/FuType.scala.md`、`Opcode.scala.md`、`package.scala.md`：给出功能单元、操作码、源类型和状态编码等背景，不等于本 DUT 的独立接口合同。

因此，本轮对 RTL 可观察行为的候选要求必须标为 `inferred`；没有独立资料支持的关键规则
保持 `open`，并在 `next_action` 中说明缺少哪份合同。`confirmed` 只用于启动时已提供且内容
未变化的直接来源；仅凭 RTL 或本轮整理文字不能标为 `confirmed`。

## 责任边界

本层 `IssueQueueLdu` 消费来自上游的 LDU uop，在 20-entry 队列中保存其身份、负载、
源就绪与依赖状态；根据 flush、wakeup、busy table、取消信号和队列状态决定入队接受与
发射，并通过出队端口、唤醒输出、计数和性能观察端口交付结果。

本层不负责 LDU 执行语义、寄存器值计算、访存数据正确性、ROB 提交或跨队列调度策略。
这些责任属于上游发射/重命名、LDU 执行单元和下游提交结构。只有在真实 producer/consumer
合同提供后才能确认跨层输入合法域；当前不得把端口压力样本当作生产可达输入。

## 时钟、复位与接口盘点

`clock` 为上升沿采样时钟；`reset` 为高有效复位。顶层为单时钟设计，没有独立使能时钟。
输入/输出接口按真实 RTL 分为：

| 接口组 | 方向与关键字段 | 说明 |
|---|---|---|
| `flush` | 输入：`valid`、`level`、`robIdx{flag,value[7:0],isFormer}` | redirect/flush 控制，精确匹配与生效沿见 `IQ-FLUSH`。 |
| `enq_0/1` | 输出 `ready`；输入 `valid`、uop 身份、fu/op、源类型与就绪、访存/向量元数据和 payload | 两端口共享同一个 `ready`；只有 `valid && ready` 才形成接受。 |
| `og0Resp/og1Resp/snResp` | 输入：失败/成功、`fuType`、LQ 指针 | 执行响应与 busy-table/清理相关，外部合法响应约束未提供。 |
| `wakeupFromWB/IQ` 及 delayed 版本 | 输入：`rfWen`、`pdest`、`rcDest`、部分端口含 `loadDependency[0..2]`、`is0Lat` | 源就绪广播；索引集合以 RTL 顶层端口为准。 |
| `og0Cancel`、`ldCancel`、`replaceRCIdx` | 输入：取消向量、3 路 load cancel、6-bit reg-cache 索引 | 取消副作用与阶段边界见 `IQ-CANCEL`。 |
| `memIO.loadWakeUp` | 输入：`valid`、`rfWen`、`fpWen`、`pdest[7:0]` | 输出 wakeup 的直接来源。 |
| `wakeupToIQ_0` | 输出：valid、写使能、pdest、rcDest、copy 字段 | 观测输出 wakeup；与输入的对应关系和时序由 `IQ-WAKEUP-OUT` 约束。 |
| `validCntDeqVec_0` | 输出 5-bit 计数 | 可观察队列有效/发射计数派生量；内部 `validVec/issuedVec` 未导出。 |
| `deqDelay_0` | 输出：valid、fuType、身份、pdest、写使能、data/exu sources、load dependency 等 | 当前配置唯一发射结果，无独立 ready 端口。 |
| `deqOg1Payload_0` | 输出：isRVC、fuOpType、imm、vtype、psrc、访存元数据等 | 与发射结果配套的 og1 负载观察面。 |

生成顶层未导出 `validVec`、`issuedVec`、`fuTypeVec`、`canIssueVec`、`srcReadyVec` 等
Chisel 内部/性能向量。它们只能通过 `validCntDeqVec_0`、`deqDelay_0`、`deqOg1Payload_0`
和外部行为间接核对，不能直接当作可观测端口；相关内部状态未证明的结论保持残余。

## 行为要求与时序

以下要求是后续行为分组和检查点的起点。所有 `source` 指向实际 RTL/设计意图文件；因为
资料只提供设计意图，`basis` 均为 `inferred` 或 `open`，不冒充独立合同。

```yaml
kind: design
dut: IssueQueueLdu
behavior_groups:
  - id: FG-INGRESS
    behavior: 合法 LDU uop 的接收入队、容量边界与恢复
    source: IssueQueueLdu/rtl/IssueQueueLdu.sv#enq-ready-and-entries; IssueQueueLdu/chisel.md#enqueue
    responsibility: IssueQueueLdu 本层负责保存已接受条目、产生共享 ready 并在容量恢复后继续接收；上游负责按 ready 保持或撤回未接受事务。
    requirements: [IQ-ENQ, IQ-ENQ-CAPACITY]
  - id: FG-ISSUE
    behavior: 从队列中选择可发射 LDU 条目并交付一致结果
    source: IssueQueueLdu/rtl/IssueQueueLdu.sv#deq-select; IssueQueueLdu/chisel.md#deq-and-age-detectors
    responsibility: IssueQueueLdu 本层负责 oldest/就绪/busy/LDU 过滤、唯一发射以及身份和 payload 交付；执行单元负责发射后的计算与结果。
    requirements: [IQ-DEQ, IQ-PAYLOAD, IQ-COUNT]
  - id: FG-WAKEUP
    behavior: 输入 wakeup、busy 响应与输出 wakeup 的源状态交互
    source: IssueQueueLdu/rtl/IssueQueueLdu.sv#wakeup-inputs; IssueQueueLdu/chisel.md#wakeup-connection
    responsibility: IssueQueueLdu 本层负责把合法源就绪、执行响应和 load wakeup 映射到队列门控与观察输出；上游/执行单元负责合法编码和响应时序。
    requirements: [IQ-SOURCE-READY, IQ-WAKEUP-OUT, IQ-BUSY-RESPONSE]
  - id: FG-REDIRECT
    behavior: flush、取消与复位的在途清理边界
    source: IssueQueueLdu/rtl/IssueQueueLdu.sv#flush-cancel-reset; IssueQueueLdu/chisel.md#flush-cancel
    responsibility: IssueQueueLdu 本层负责按合同撤销受影响条目并清除复位态；上层负责 redirect/cancel 身份与阶段语义，执行单元负责已发射事务的取消后处理。
    requirements: [IQ-FLUSH, IQ-CANCEL, IQ-RESET]
requirements:
  - id: IQ-ENQ
    statement: 当 enq_0/1 的 valid 与共享 ready 同拍成立且 flush 未撤销接受时，uop 应进入队列并保持其身份、payload 和源状态；两端口同时接受时两笔都应保留。
    precondition: reset 已释放，输入为满足上游字段域的 LDU uop；flush 不命中该 uop。
    observation: 入队后的 deqDelay_0、deqOg1Payload_0 身份/负载，以及 validCntDeqVec_0 的计数变化。
    timing: 在接受沿写入；首次可发射结果按 deq 选择与寄存边界出现，不能把同拍 ready 当作已经发射。
    source: IssueQueueLdu/rtl/IssueQueueLdu.sv#enq-ready-and-entries; IssueQueueLdu/chisel.md#enqueue
    basis: inferred
    next_action: 需要独立端口/时序合同确认 enq ready 的寄存语义、同拍双入队顺序和 flush 竞争优先级。
  - id: IQ-ENQ-CAPACITY
    statement: 队列容量为 20；当剩余空间和直接槽状态不足以接受时，enq ready 应撤销，且在空间恢复后允许后续入队，不得静默覆盖在途条目。
    precondition: 连续注入合法 LDU uop，直到触发容量边界；不依赖非法或未定义编码。
    observation: enq ready、validCntDeqVec_0、deqDelay_0 及是否出现丢失/覆盖/重复。
    timing: ready 为寄存输出，边界至少覆盖满前、满时、满后释放和恢复周期。
    source: IssueQueueLdu/rtl/IssueQueueLdu.sv#capacity; IssueQueueLdu/chisel.md#enq-ready
    basis: inferred
    next_action: 需要确认容量满时的生产者反压协议和允许同时入队/出队的吞吐规则。
  - id: IQ-DEQ
    statement: 队列中存在可发射 LDU 条目时，deqDelay_0 应输出唯一选中的有效条目；选择应符合当前配置的 oldest 规则、源就绪、busy-table 和 LDU 类型过滤，且不得输出非 LDU 或未就绪条目。
    precondition: 条目已合法入队，源状态与依赖在合法域内，响应/取消输入无未定义冲突。
    observation: deqDelay_0.valid、fuType、robIdx、chanelIdx、ftq、pdest、写使能、source 字段和 validCntDeqVec_0。
    timing: 入队后经过队列/仲裁与 deqDelay 寄存边界；同拍只能有一个 deqDelay_0 结果。
    source: IssueQueueLdu/rtl/IssueQueueLdu.sv#deq-select; IssueQueueLdu/chisel.md#deq-and-age-detectors
    basis: inferred
    next_action: 需要独立仲裁合同确认 simple/complex/direct 三类槽的优先级与 oldest 打破平局规则。
  - id: IQ-PAYLOAD
    statement: 发射结果的 og1 payload、身份、写使能和 source 描述应与被选中条目的接受值逐字段一致；不得把其他槽位的值混入。
    precondition: 条目由合法 enq 接受且未被 flush/cancel 清除。
    observation: deqDelay_0 与 deqOg1Payload_0 的全部可观察字段。
    timing: 在对应 deqDelay_0.valid 采样沿比较，并与条目入队历史逐身份关联。
    source: IssueQueueLdu/rtl/IssueQueueLdu.sv#payload-connect; IssueQueueLdu/chisel.md#entries-connection
    basis: inferred
    next_action: 需要独立字段合同确认内部更宽字段被导出端口裁剪时消费者仍需要的位宽。
  - id: IQ-SOURCE-READY
    statement: 合法 wakeupFromWB/IQ（含 delayed 版本）应按目标寄存器身份更新队列条目的源就绪；源从 busy 变为 ready 后，满足其他发射条件的条目应可发射，且不能错误唤醒不匹配的源。
    precondition: 队列条目存在，wakeup 携带合法 pdest/rcDest/loadDependency 和写使能。
    observation: 后续 deqDelay_0.valid、dataSources、loadDependency、validCntDeqVec_0；必要时用发射顺序间接观察。
    timing: wakeup 到可发射的延迟需按当前实现确认，不能仅以同拍结果推断。
    source: IssueQueueLdu/rtl/IssueQueueLdu.sv#wakeup-inputs; IssueQueueLdu/chisel.md#wakeup-connection
    basis: inferred
    next_action: 需要生产者合同确认哪些 wakeup 端口在 DefaultConfig 实际可达、pdest/rcDest 编码及延迟。
  - id: IQ-WAKEUP-OUT
    statement: 在合法 memIO.loadWakeUp 输入下，wakeupToIQ_0 应按已定义寄存关系输出有效标志、rfWen/fpWen、pdest 及对应 copy 字段，并由 replaceRCIdx_0 提供 rcDest；无效输入不得产生伪 wakeup。
    precondition: memIO 输入符合真实 load wakeup 编码，replaceRCIdx 在允许域内。
    observation: wakeupToIQ_0 全字段、valid 与 memIO.loadWakeUp 的跨拍关系。
    timing: 当前 RTL 将 wakeup 输出寄存一拍；在对应时钟沿逐字段比较，并检查无效周期。
    source: IssueQueueLdu/rtl/IssueQueueLdu.sv#wakeup-output; IssueQueueLdu/chisel.md#load-iq-wakeup
    basis: inferred
    next_action: 需要消费者合同确认 copy 端口是否要求逐位一致、fpWen 只在 copy_5/6 输出的理由和 rcDest 时序。
  - id: IQ-BUSY-RESPONSE
    statement: og0Resp/og1Resp 的失败响应应影响 busy-table 状态并阻止受影响的后续条目发射，直到允许的完成/清理条件出现；成功响应不得造成错误的长期阻塞。
    precondition: 响应携带合法 fuType 且与已发射条目对应；响应时序符合外部执行单元协议。
    observation: 后续 deqDelay_0.valid、validCntDeqVec_0 和是否出现被阻塞条目的有限完成。
    timing: 响应到 busy mask/发射门控的寄存关系按 RTL 推断，需覆盖同拍和后续拍。
    source: IssueQueueLdu/rtl/IssueQueueLdu.sv#busy-table; IssueQueueLdu/chisel.md#busy-table
    basis: inferred
    next_action: 需要执行单元响应合同确认 failed/finalSuccess 的编码、重放和清除时机。
  - id: IQ-FLUSH
    statement: flush 应撤销受 redirect 影响的队列条目，使它们不再产生 deqDelay_0 或 wakeup 副作用；不匹配的条目应保留其已接受状态。
    precondition: flush.valid 与合法 RobPtr/level/isFormer 字段输入，队列中存在可区分的前后条目。
    observation: flush 前后 deqDelay_0、validCntDeqVec_0、后续新条目；通过不同 RobPtr 验证保留项。
    timing: flush 生效沿和同拍 deq/enq 的优先级尚未独立确认，需要按合同比较。
    source: IssueQueueLdu/rtl/IssueQueueLdu.sv#flush; IssueQueueLdu/chisel.md#flush-entries
    basis: open
    next_action: 缺少独立 flush/redirect 合同，需确认 RobPtr.needFlush 的匹配规则、生效沿和同拍 deq/enq 优先级。
  - id: IQ-CANCEL
    statement: og0Cancel、ldCancel 对在途条目或发射结果的取消应阻止被取消事务继续产生有效发射/唤醒，并保留合法未取消事务。
    precondition: 已存在可发射或已发射条目，cancel 向量/load dependency 与目标事务匹配。
    observation: deqDelay_0.valid、loadDependency、wakeupToIQ_0 及后续条目状态。
    timing: 各 cancel 输入的阶段/寄存边界按真实 RTL 观察，不能假定所有端口同拍等效。
    source: IssueQueueLdu/rtl/IssueQueueLdu.sv#cancel; IssueQueueLdu/chisel.md#cancel
    basis: open
    next_action: 缺少独立 cancel 阶段合同，需确认 og0/ldCancel 的目标身份、生效沿、与 deq 的优先级及允许的重复取消。
  - id: IQ-COUNT
    statement: validCntDeqVec_0 应反映当前有效且可被发射端口接受的条目计数，并随入队、发射、响应/清理事件在寄存边界一致变化，不得出现负值回绕或把非 LDU 条目计入。
    precondition: 条目均为合法 LDU uop，输入计数相关事件无非法并发。
    observation: 5-bit validCntDeqVec_0 与 enq/deq/response 历史。
    timing: 每拍采样，与寄存后的 valid/issued 状态对齐；覆盖空、非空和接近满。
    source: IssueQueueLdu/rtl/IssueQueueLdu.sv#valid-count; IssueQueueLdu/chisel.md#valid-count
    basis: inferred
    next_action: 需要确认 EnableDispatchIQBalanceOpt 等配置开关及消费者如何解释该派生计数。
  - id: IQ-RESET
    statement: 高有效 reset 释放后，队列不保留复位前条目，enq ready 从复位状态恢复到可接受条件；复位期间不得产生有效发射或伪 wakeup。
    precondition: reset 拉高至少一个采样沿，随后释放并输入新事务。
    observation: reset 期间/释放后的 enq_0_ready、deqDelay_0.valid、wakeupToIQ_0.valid、validCntDeqVec_0 与新条目发射。
    timing: reset 采样沿及释放后的首个周期分别检查。
    source: IssueQueueLdu/rtl/IssueQueueLdu.sv#reset; IssueQueueLdu/chisel.md#reset-and-init
    basis: inferred
    next_action: 需要确认 reset 与 clock 的采样约定以及 deqDelay 等未显式复位寄存器的观察值是否属于协议禁止域。
checkpoints:
  - id: CK-ENQ
    requirement: IQ-ENQ
    stimulus: 复位后通过 enq_0/enq_1 送入可区分的合法 LDU uop，分别覆盖单口、双口和 ready=0 未接受。
    observation: 在 valid&&ready 的上升沿记录输入身份和 payload；随后在 deqDelay_0、deqOg1Payload_0 逐字段观察已接受条目。
    comparison: 用独立输入事务队列记录每次握手；仅在真实 deqDelay_0.valid 沿比较被选中条目，检查无丢失、重复或未握手事务混入；在有限窗口内等待每条已接受事务结清。
  - id: CK-ENQ-CAPACITY
    requirement: IQ-ENQ-CAPACITY
    stimulus: 合法持续注入不同身份 uop，直至 ready 撤销，再释放一个或多个槽并继续注入。
    observation: 每拍 enq_0_ready、validCntDeqVec_0、deqDelay_0.valid 与输入握手计数。
    comparison: 独立容量账本统计已接受未发射数；确认不超过 20、ready 撤销时未接受事务未入账、恢复后全部可区分条目按预期结清；完成义务是满、释放、恢复三段均有采样。
  - id: CK-DEQ
    requirement: IQ-DEQ
    stimulus: 在复位后构造多笔可发射与不可发射 LDU 条目，包含不同接受时间、源就绪和不同 fuType 位。
    observation: 每个时钟沿的 deqDelay_0.valid、fuType、robIdx/chanelIdx、写使能和 source 字段。
    comparison: 独立模型按当前配置计算可发射 oldest 集合，确认只在有可发射条目时 valid、不选非 LDU/未就绪条目、单拍至多一项；若模型只支持一个优先级分支，未确认分支保持 gap 而不伪造 PASS。
  - id: CK-PAYLOAD
    requirement: IQ-PAYLOAD
    stimulus: 通过两入队口送入 payload、身份、写使能和 source 描述均不同的条目，并让它们以不同顺序发射。
    observation: deqDelay_0 与 deqOg1Payload_0 全字段，连同 deqDelay_0.valid 相位。
    comparison: 用独立输入历史逐身份、逐字段比较；任一字段与对应接受值不符、或输出 valid 时混入另一条目即判 FAIL；完成后确认每个已接受条目恰好比较一次。
  - id: CK-SOURCE-READY
    requirement: IQ-SOURCE-READY
    stimulus: 先接受源状态为 busy 的条目，再向合法目标身份发送 wakeupFromWB/IQ（含可达 delayed 端口）；同时发送不匹配目标作为负对照。
    observation: 后续 deqDelay_0.valid、dataSources/loadDependency、validCntDeqVec_0 和发射顺序。
    comparison: 独立源状态账本在 wakeup 命中后将对应源标为 ready；命中后条目应在有限拍内可发射，不匹配 wakeup 不得使其提前发射；若具体延迟/编码未确认，只比较已知可观察承诺并保留 gap。
  - id: CK-WAKEUP-OUT
    requirement: IQ-WAKEUP-OUT
    stimulus: 在合法 memIO.loadWakeUp valid/invalid 周期驱动可区分 pdest、rfWen、fpWen，并改变 replaceRCIdx_0。
    observation: 每个时钟沿的 wakeupToIQ_0.valid、rfWen、fpWen、pdest、rcDest 及全部 copy 字段。
    comparison: 以独立的一拍延迟寄存模型比较有效位和所有导出字段；无效输入后确认无伪 valid，有效输入必须保留对应身份和写使能；未确认 copy 语义的字段不静默忽略。
  - id: CK-BUSY-RESPONSE
    requirement: IQ-BUSY-RESPONSE
    stimulus: 发射 LDU 条目后送入合法 og0Resp/og1Resp 失败或成功响应，并继续提交同 fuType 的后续条目。
    observation: 后续 deqDelay_0.valid、fuType、发射顺序、validCntDeqVec_0 与有限观察窗口。
    comparison: 独立 busy-table 模型按响应更新 busy mask；失败响应后受阻塞 fuType 不得在错误拍发射，成功/清理后应在有界窗口恢复；响应编码未确认时不得把冲突输入判成 DUT 失败。
  - id: CK-FLUSH
    requirement: IQ-FLUSH
    stimulus: 队列中同时存在可区分 RobPtr 的前后条目，施加 flush.valid 与指定 level/robIdx/isFormer，并在之后注入新条目。
    observation: flush 沿前后 deqDelay_0、validCntDeqVec_0、wakeupToIQ_0 及新条目发射。
    comparison: 独立 RobPtr 匹配规则尚缺；先记录实际被保留/清除集合和生效沿，若没有独立合同则保持 open/未决，不把按 RTL 推导的集合当作 PASS oracle。
  - id: CK-CANCEL
    requirement: IQ-CANCEL
    stimulus: 在条目可发射或已进入发射后阶段时施加匹配与不匹配的 og0Cancel/ldCancel，保留对照条目。
    observation: deqDelay_0.valid、loadDependency、wakeupToIQ_0 和后续条目状态。
    comparison: 独立 cancel 阶段模型尚未确定；检查被取消事务是否继续产生可观察有效发射/唤醒，并保留匹配/不匹配对照；缺少阶段合同前结论保持 open/未决。
  - id: CK-COUNT
    requirement: IQ-COUNT
    stimulus: 从空队列开始依次执行单入队、双入队、发射、响应/清理与接近容量，记录每拍事件。
    observation: validCntDeqVec_0 在时钟沿后的 5-bit 值，与 enq/deq 事件逐拍对齐。
    comparison: 独立账本按已接受有效 LDU 数减去已发射/清理数计算期望；检查计数不回绕、不把非 LDU 条目计入，并在空队列稳定为 0；对派生优化语义未确认的差异保持待决。
  - id: CK-RESET
    requirement: IQ-RESET
    stimulus: 队列非空时拉高 reset 至少一个采样沿，释放后检查首个周期并注入新条目；另设不复位对照。
    observation: reset 期间及释放后的 enq_0_ready、deqDelay_0.valid、wakeupToIQ_0.valid、validCntDeqVec_0 与新事务结果。
    comparison: 独立复位预期要求复位后旧身份不再发射；释放后新条目可被接受并在有界窗口内结清。未显式复位寄存器的 X/随机值只按合同允许域判定，不把未定义观察值当作功能 PASS。
```

## 观察精度与残余

| id | 字段/行为 | 内部语义或来源 | 实际导出端口 | 消费者需要 | 判断 | 关闭条件 | 承接 | 影响 |
|---|---|---|---|---|---|---|---|---|
| OBS-01 | 队列有效/发射向量 | `validVec`、`issuedVec`、`fuTypeVec`、`canIssueVec` | 未导出；仅 `validCntDeqVec_0` 与发射输出间接可见 | 外部调度/性能观察可能需要逐 entry 状态 | 留下 | 取得端口合同或找到等价可观察路径 | IssueQueueLdu 顶层/上层 | 不能声称逐 entry 内部状态已直接验证 |
| OBS-02 | wakeup 的复制字段 | Chisel 生成 `pdestCopy`、`rfWenCopy`、`fpWenCopy` | `wakeupToIQ_0` 的 copy_0..6 与 fpWenCopy_5/6 | 下游 IQ 需要与主字段一致 | 待动态核对 | 在 `IQ-WAKEUP-OUT` 中逐字段比较并覆盖无效/有效 | 本层输出与消费者 | 未核对前不能只凭 valid 宣称 wakeup 正确 |
| OBS-03 | payload 中未导出字段 | `deqDelay` 与 `deqOg1Payload` 分拆的 uop 字段 | 两组输出可见，部分内部调试/元数据不可见 | 取决于下游 LDU 消费者 | 留下 | 取得字段消费合同并逐项映射 | 上层/消费者 | 只能对当前导出字段下结论 |
| OBS-04 | flush/cancel 精确身份 | RTL 中 RobPtr/loadDependency 匹配逻辑 | 通过 `deqDelay_0`、计数和后续行为间接观察 | 精确撤销边界需独立合同 | 留下 | 取得独立时序合同并做前后条目对照 | 上层 redirect/执行单元 | 当前相关要求为 `open`，不得算作已确认 |

## 待补资料与复核

- 需要一份独立于 RTL 的 `IssueQueueLdu` 端口/时序合同，明确 enqueue 接受条件、
  deq 选择优先级、flush/redirect 生效沿、cancel 副作用、wakeup 更新时序以及 busy-table
  语义；在此之前，这些细节只能按 `inferred` 处理。
- 需要确认 `public-9b0eeb0a5` 与 `IssueQueueLdu/design.md` 中 `public-e716c7658`
  的版本关系；当前结论只绑定本次输入的 RTL 指纹。
- 需要确认内部性能向量未导出的接受方式：是上层承接、另加观察点，还是本轮明确不作为
  DUT 验收证据；本规格暂按残余处理，不把不可观察误写成不适用。

## 规格复核记录

本次复核将 7 份 provided 文本的逐行映射、4 个功能组、11 条要求和 11 个检查点对齐核对。
核对范围包括：接口方向/位宽与真实顶层端口、2 入队/1 出队及 20-entry 配置、LDU
`fuType[16]` 过滤、enqueue 容量与 ready、oldest 发射选择、payload 字段保持、输入/输出
wakeup、busy 响应、flush/cancel/reset 以及 `validCntDeqVec_0` 派生计数。

复核中确认并保留以下修正与边界：`validVec/issuedVec/fuTypeVec/canIssueVec/srcReadyVec`
虽然出现在 Chisel 设计意图中，但未由当前生成顶层导出，因此不能列为直接可观察端口；其
影响已转入 `OBS-01` 残余。`IssueQueueLdu/design.md` 的 `public-e716c7658` 与任务目标
`public-9b0eeb0a5` 冲突，已保留为版本问题而非按旧文档改平。`IssueQueueLdu/chisel.md`
只作为设计意图来源，故全部相关要求保持 `inferred`；缺少独立合同的 `IQ-FLUSH`、
`IQ-CANCEL` 以及依赖执行单元响应语义的边界保持 `open` 或检查点未决。

检查点与要求的对应关系已复核为一一覆盖：每个要求均有一个 CK，每个 CK 都指向本 DUT
真实可观察端口，并写明有界完成义务；未把 `IGNORE` 行、性能统计或端口形状当作功能
通过证据。后续若补齐独立端口/时序合同，需要同步更新 `IQ-FLUSH`、`IQ-CANCEL`、
`IQ-BUSY-RESPONSE` 的 basis、next_action、对应 CK 和逐行映射。
