

# IssueQueueStdMoud_1 设计规格

## 对象、版本与盘点

本次验证对象是 `IssueQueueStdMoud_1`，任务基线标记为 `public-9b0eeb0a5 DefaultConfig`。输入盘点见 `ut_project/results/input_inventory.json`；该清单记录了启动时提供的七份文档快照及十份 RTL 文件的内容哈希。工程入口为 `ut_project/`，唯一 pytest fixture 注册点是 `ut_project/conftest.py`，用例入口为 `ut_project/tests/`。

从当前导出的 RTL 可确认的实例参数为：16 个队列项（2 个入队项、2 个简单项、12 个复杂项）、2 个入队端口、1 个出队端口、1 个整数源操作数、3 个 load dependency 槽位。导出 `fuType` 仅保留 bit 17 和 bit 18，对应 `FuType.scala.md` 中的 `stu` 和 `mou`；该约束来自 RTL 与提供的编码快照，不把其他 FU 类型当作本实例合法输入。

## 依据与资料边界

`IssueQueueStdMoud_1/chisel.md` 是 `IssueQueue.scala` 的设计意图快照，`FuType.scala.md`、`Opcode.scala.md`、`package.scala.md` 提供相关编码定义；这些资料和当前 RTL 都是启动时提供且内容仍一致的输入。但 `IssueQueueStdMoud_1/design.md` 与 `verification.md` 仍明确标注为待设计确认，未给出独立协议合同或生产者许可表。因此，涉及接受条件、唤醒、flush/cancel、响应和 busy-table 的精确时序，后续只能先标为 `inferred` 或 `open`，不能冒充 `confirmed` 需求。

## 责任边界

本 DUT 接收上游提交的 `stu`/`mou` 微操作，维护其有效、已发射、源就绪和依赖状态，并在具备发射条件时选择一个最老可发射项，经 `deqDelay` 输出。队列项来源包括同时入队的两个端口、简单项和复杂项；外部负责提供合法微操作编码、匹配的寄存器/load 依赖、响应及取消条件。

`deqDelay` 的 valid 与 payload 是本层对外可见的发射结果；`wakeupToLRQ` 向相关队列提供唤醒信号。内存访问、执行结果、寄存器写回、父级调度和跨队列全局顺序不由本 DUT 单独证明。内部 `entries` 状态不直接导出，因此不能只凭端口波形断言每个内部存储槽的行为；对内部状态的结论必须通过公开输出、后续可观察行为或明确记录观察边界。

## 观察精度与未证明义务

| id | 字段或行为 | 内部语义 | 导出观察面 | 判断与关闭条件 | 影响 |
|---|---|---|---|---|---|
| OBS-01 | 发射 payload | `deqEntry` 含 ROB、channel、fuType、源状态及缓存索引 | `io_deqDelay_0_*` 导出 valid、ROB、fuType、channel、rcIdx、数据源、依赖 | 可逐字段比较公开 payload；内部存储槽索引不作为要求 | 可证明公开字段与顺序，不能直接定位物理槽 |
| OBS-02 | Og1 旁路 payload | 选中项的 `og1Payload` | `io_deqOg1Payload_0_*` 导出 isRVC、fuOpType、psrc、sqIdx | 与同一发射拍对齐比较；未导出字段保持未证明 | 不能证明未导出 payload 字段 |
| OBS-03 | 队列占用与年龄 | 16 项、入队/简单/复杂分层及内部年龄 | 无 `validVec`、`issuedVec`、`canIssueVec` 端口 | 通过接受/发射历史和背压间接核对；内部槽号不作为 oracle | 不能仅凭波形断言具体内部槽状态 |
| OBS-04 | 响应阶段 | `og0/s0/s1` failed 与 `s1` finalSuccess 按 issue timer 作用 | 仅响应输入与后续发射/重试可观察 | 通过失败后重发和成功后不再重发关闭；无阶段回执 | 需避免把未重发误判为成功 |
| OBS-05 | 取消与唤醒来源 | WB/IQ/delayed wakeup 与 og0/load cancel 作用于内部源状态 | 仅有输入和后续 `deqDelay` 可观察 | 用正反 wakeup、cancel 后是否发射验证；不能区分内部来源位时保留边界 | 复杂来源交叉仅能作有界外部证明 |
| OBS-06 | 性能/调试向量 | 源码有 `validVec`、`issuedVec`、`srcReadyVec`、`topdown` 等 | 当前顶层未导出 | 不作为本实例功能检查点；由上层调试或后续导出承接 | 不将内部 perf 输出视为已验证 |

本实例顶层未导出 `wbBusyTableRead/Write` 或 `validCntDeqVec`；相关内部结构只能按当前 RTL 实际存在与否核查，不能把源码中可选接口当作可驱动端口。

## 主要风险与覆盖目标

重点风险包括：双入队端口与单 ready 的接受语义；源操作数未就绪与唤醒后的可发射性；简单/复杂项和入队项的年龄优先级；同拍入队与发射；队列满/背压；flush/redirect 对在途项的清除；`og0/s0/s1` 响应、`og0/load` 取消及 busy-table 对发射的抑制；复位后状态和输出。覆盖目标是为每个 active 功能点建立真实 DUT 的激励、独立期望、逐拍比较和有界完成义务，并记录原生覆盖缺口；不以端口出现或测试标题代替正确性证据。

## 退出条件

1. 设计规格、验证规格、静态审阅、环境、参考期望和测试代码完成并通过对应阶段检查。
2. 所有 `active` 场景在当前真实 RTL 构建和记录种子下执行；每个 planned 检查单元调用真实 `ut_check`，失败与设施错误分开归因。
3. 任何合法输入下观察到的设计失败保留为 FAIL 并记录可复现节点；不通过删断言、放宽比较或伪造常量期望取得绿色结果。
4. 原生覆盖按配置采集并审阅可定位零点；未覆盖或证据不足的范围写入验证规格残余，保持未验证或 INCOMPLETE。
5. 交付报告区分“已测且通过”“已测失败”“未运行/未证明”，并列出测试记录位置与下一步。只有没有未解决失败、必验项和证据缺口时才可声称硬件满足验收条件；否则如实交付报告，不冒充硬件通过。

```yaml
kind: design
dut: IssueQueueStdMoud_1
behavior_groups:
- behavior: 复位后的可接受状态、双端口接受与 16 项容量/背压。
  id: FG-RESET-ADMIT
  requirements:
  - FC-RESET
  - FC-ENQ-ACCEPT
  - FC-CAPACITY
  responsibility: 本 DUT 负责入队握手、槽位占用和复位初态；上游负责在 ready 为高时提供合法微操作。
  source: IssueQueueStdMoud_1/rtl/IssueQueueStdMoud_1.sv#375-376,579-589,1019
- behavior: 已接受项在发射和 LRQ 唤醒路径上的公开字段保持与对齐。
  id: FG-PAYLOAD
  requirements:
  - FC-PAYLOAD
  - FC-LRQ-WAKEUP
  responsibility: 本 DUT 负责保留并输出公开 payload 和 sqIdx；内存/ROB 语义由上层消费者负责。
  source: IssueQueueStdMoud_1/chisel.md#315-357,953-965
- behavior: 源状态门控、WB/IQ 唤醒与 load cancel 的可发射边界。
  id: FG-READY-WAKEUP
  requirements:
  - FC-SOURCE-GATE
  - FC-WAKEUP
  - FC-CANCEL-LOAD
  responsibility: 本 DUT 根据输入源状态、wakeup 与 cancel 更新可发射性；上游负责生成匹配的寄存器/依赖事件。
  source: IssueQueueStdMoud_1/chisel.md#219-224,382-405
- behavior: 多可发射项的分层年龄选择、单口每拍一项及无重复发射。
  id: FG-SELECT
  requirements:
  - FC-ORDER
  - FC-ISSUE-ONCE
  responsibility: 本 DUT 负责当前配置下的复杂/简单/入队分层选择和 issued 状态；执行器负责响应与最终完成。
  source: IssueQueueStdMoud_1/chisel.md#533-553; IssueQueueStdMoud_1/rtl/IssueQueueStdMoud_1.sv#451-457,991-1018
- behavior: 发射后的分阶段失败重试与最终成功清除。
  id: FG-RESPONSE
  requirements:
  - FC-RESPONSE-RETRY
  responsibility: 本 DUT 消费 og0/s0/s1 响应并维护 issued/valid；执行器负责按协议在正确阶段给出响应。
  source: IssueQueueStdMoud_1/rtl/EntriesStdMoud.sv#1528-1530; IssueQueueStdMoud_1/rtl/EnqEntry_22.sv#424-427,961-966
- behavior: redirect flush 对在途项的命中清除以及跨 ROB 指针边界。
  id: FG-FLUSH
  requirements:
  - FC-FLUSH-MATCH
  - FC-FLUSH-BOUNDARY
  responsibility: 本 DUT 负责按 RobPtr 比较清除命中项；ROB 指针比较规则需由独立合同确认。
  source: IssueQueueStdMoud_1/chisel.md#312-314; IssueQueueStdMoud_1/rtl/EnqEntry_22.sv#362-374
requirements:
- basis: inferred
  id: FC-RESET
  next_action: 独立复位协议或上层集成合同未提供；当前按生成 RTL 的复位时序验证并保留来源限制。
  observation: io_deqDelay_0_valid、io_wakeupToLRQ_0_valid 与 io_enq_0_ready。
  precondition: reset 有效，输入无非法 X/Z；复位释放后等待 ready。
  source: IssueQueueStdMoud_1/rtl/IssueQueueStdMoud_1.sv#579-589
  statement: 复位有效并使 DUT 到达稳定时钟沿后，未完成项和发射有效输出为低；释放复位后队列可重新接受合法项。
  timing: 复位在时钟沿清除有效状态；释放后 ready 由下一拍状态更新决定。
- basis: inferred
  id: FC-ENQ-ACCEPT
  next_action: 缺少独立生产者接口合同；若取得需确认双端口共用 ready 和同拍接受规则。
  observation: 接受后由 io_deqDelay_0_valid 和 payload 观察，不把内部 valid 向量当 oracle。
  precondition: 已退出复位；合法 stu/mou 编码、字段无 X/Z。
  source: IssueQueueStdMoud_1/chisel.md#208-212; IssueQueueStdMoud_1/rtl/IssueQueueStdMoud_1.sv#375-376,579-589,1019
  statement: 当 io_enq_0_ready 为高且 io_flush_valid 为低时，每个 io_enq_*_valid 为高的端口在上升沿被接受；ready 为低或 flush 有效时不接受。
  timing: 在 ready&&valid&&!flush 的上升沿接受；发射只能在后续选择拍出现。
- basis: inferred
  id: FC-CAPACITY
  next_action: 缺少独立容量/背压合同；当前按导出 RTL 的 16 项实例边界验证。
  observation: io_enq_0_ready 下降；释放发射或 flush 后 ready 可恢复。
  precondition: 所有在途项保持有效且不可发射，持续向两个入队端口提交合法项。
  source: IssueQueueStdMoud_1/rtl/IssueQueueStdMoud_1.sv#583-588; IssueQueueStdMoud_1/rtl/EntriesStdMoud.sv#1005-1073
  statement: 本实例最多容纳 16 个未完成项；当 2 个入队槽和其余存储槽都不能继续接受/转移时，io_enq_0_ready 为低，避免覆盖未完成项。
  timing: ready 依据下一拍有效/发射状态寄存更新，不保证组合即时反压。
- basis: inferred
  id: FC-PAYLOAD
  next_action: 缺少独立 payload 字段合同；未导出的内部字段不纳入公开比较。
  observation: io_deqDelay_0_bits_robIdx_*、chanelIdx、fuType、dataSources、loadDependency、rcIdx，以及 io_deqOg1Payload_0_*。
  precondition: 合法 stu(bit17) 或 mou(bit18) one-hot fuType，输入字段在端口宽度内。
  source: IssueQueueStdMoud_1/chisel.md#315-357; IssueQueueStdMoud_1/rtl/IssueQueueStdMoud_1.sv#643-705,964-982
  statement: 已接受项发射时，公开的 ROB 标识、channel、fuType、源寄存器、isRVC、fuOpType、sqIdx 与接受时对应字段保持一致；非法/未知编码不作为合法激励。
  timing: valid 与 payload 在同一发射拍对齐；deqOg1Payload 使用延迟选择寄存器。
- basis: inferred
  id: FC-SOURCE-GATE
  next_action: 缺少上游源状态/唤醒时序合同；当前以 srcState 和匹配 wakeup 的 RTL 语义作候选 oracle。
  observation: io_deqDelay_0_valid 及对应 payload；观察窗口内不得出现该 ROB 的提前发射。
  precondition: 项已接受且未被 flush/cancel；srcType 与 psrc 为合法编码。
  source: IssueQueueStdMoud_1/chisel.md#219-224; IssueQueueStdMoud_1/rtl/EnqEntry_22.sv#718-770,1012-1016
  statement: 未发射项只有在源状态就绪，或匹配的合法 wakeup 使其就绪后，才允许被选中发射；忙源且无匹配唤醒时必须保持不发射。
  timing: srcState 在入队沿写入；匹配 wakeup 后在后续时钟沿更新并允许选择。
- basis: inferred
  id: FC-WAKEUP
  next_action: 缺少独立唤醒总线合同；本轮验证 WB 正反匹配并覆盖可选 IQ 输入，不声称全部来源交叉。
  observation: 匹配后出现发射；非匹配窗口内不出现发射。
  precondition: 在途项 srcType 指示整数寄存器源；wakeup 字段与合法寄存器编号对齐。
  source: IssueQueueStdMoud_1/chisel.md#382-400; IssueQueueStdMoud_1/rtl/EnqEntry_22.sv#764-770,1012-1016
  statement: 与在途项 psrc 匹配且写使能有效的 wakeupFromWB 或 wakeupFromIQ 可解除忙源；pdest 不匹配或写使能无效时不得解除忙源。
  timing: wakeup 在时钟沿影响源状态，随后进入可发射集合。
- basis: inferred
  id: FC-ORDER
  next_action: 缺少独立调度优先级合同；该分层顺序仅适用于当前生成参数，需设计 owner 确认。
  observation: 连续 io_deqDelay_0_valid 拍的 ROB 标识顺序。
  precondition: 队列中同时存在多个可发射且未被取消/刷新的项。
  source: IssueQueueStdMoud_1/rtl/IssueQueueStdMoud_1.sv#451-457,991-1018; IssueQueueStdMoud_1/chisel.md#533-553
  statement: 单发射口每拍至多输出一个项；在多个可发射项中按复杂项、简单项、入队项的分层优先，各层内按最老优先，同拍入队的 enq_0 早于 enq_1。
  timing: 每拍一次选择，结果经一拍寄存器在 io_deqDelay_0 输出。
- basis: inferred
  id: FC-ISSUE-ONCE
  next_action: 缺少独立响应/完成合同；以外部重复发射计数和有限静默窗口验证。
  observation: 每次 ROB 标识的 io_deqDelay_0_valid 次数，以及完成后的无响应窗口。
  precondition: 同一项无重复入队，响应输入按合法时序提供。
  source: IssueQueueStdMoud_1/chisel.md#219-224,953-965; IssueQueueStdMoud_1/rtl/EnqEntry_22.sv#424-427,961-966
  statement: 项一旦被发射，在成功完成或明确取消/重试之前不得再次发射；完成或移除后不得留下额外响应。
  timing: 发射后 issued 状态保持到失败/取消或最终成功清除。
- basis: inferred
  id: FC-RESPONSE-RETRY
  next_action: 缺少独立响应阶段协议；需由上层/设计 owner 确认 stage 编号和 finalSuccess 清除边界。
  observation: 失败后再次出现同一 ROB 的 io_deqDelay_0_valid；finalSuccess 后不再出现。
  precondition: 项已发射且保持有效；响应在对应计时阶段到达。
  source: IssueQueueStdMoud_1/rtl/EntriesStdMoud.sv#1528-1530; IssueQueueStdMoud_1/rtl/EnqEntry_22.sv#424-427,961-966
  statement: 在途项按发射后计时阶段消费响应：og0 失败、s0 失败或 s1 失败可清除 issued 状态使项重试；s1 finalSuccess 清除已发射项并阻止后续发射。
  timing: RTL 计时 0 对应 og0，2 对应 s0，3 对应 s1；s1 finalSuccess 在计时 3 生效。
- basis: inferred
  id: FC-FLUSH-MATCH
  next_action: 独立 ROB needFlush 规则未提供；本要求只覆盖完全匹配边界，跨 flag/旧新比较保持 open。
  observation: 命中后 io_deqDelay_0_valid 不再出现该 ROB；队列可继续接受新项。
  precondition: 在途项已接受且未完成；flush 携带与其完全相同的 ROB 指针并置 level=1。
  source: IssueQueueStdMoud_1/rtl/EnqEntry_22.sv#362-374,424-427,1012-1016
  statement: flush_valid 且 level=1 命中在途项的 robIdx_flag/value/isFormer 时，该项不得再被发射，并在后续观察窗口内从队列移除。
  timing: flush 在时钟沿影响条目有效性和可发射性。
- basis: open
  id: FC-FLUSH-BOUNDARY
  next_action: 向设计 owner 获取 RobPtr.needFlush 或 redirect flush 合同，确认 flag 与 value 的比较规则后再设为 active。
  observation: 需要独立 ROB 指针合同定义应清除集合，再以命中/不命中对照验证。
  precondition: flush 与在途项的 robIdx flag/value/isFormer 不相同，且属于合法 ROB 比较域。
  source: pending-rob-pointer-contract; IssueQueueStdMoud_1/chisel.md#312-314
  statement: flush 对跨 ROB flag、旧于或新于 flush 指针的精确清除边界尚未由独立资料确认。
  timing: 待确认。
- basis: inferred
  id: FC-CANCEL-LOAD
  next_action: 缺少独立 load cancel 协议；当前仅验证外部可观察的负向保持与恢复边界。
  observation: ldCancel 脉冲后不出现发射；后续合法 wakeup 后才出现发射。
  precondition: 项已接受，srcLoadDependency 对应位在入队后被置为活跃，源状态仍未就绪。
  source: IssueQueueStdMoud_1/rtl/EnqEntry_22.sv#414-427,764-792
  statement: 携带 load dependency 的项在对应 ldCancel 到来时不得因该依赖被错误唤醒；取消后的项只有获得新的合法就绪条件才可发射。
  timing: ldCancel 在时钟沿作用于内部依赖/源状态，不产生组合发射。
- basis: inferred
  id: FC-LRQ-WAKEUP
  next_action: 缺少 LRQ 消费侧合同；当前验证有效拍和 sqIdx 字段对应关系。
  observation: io_wakeupToLRQ_0_valid 与 io_wakeupToLRQ_0_bits_sqIdx_*，并与同拍 deq 历史对齐。
  precondition: 项被选中发射且未被 cancelDeq/flush 抑制。
  source: IssueQueueStdMoud_1/chisel.md#43-45,953-965; IssueQueueStdMoud_1/rtl/IssueQueueStdMoud_1.sv#476-483,577,1020-1025
  statement: 未取消的发射同时通过 wakeupToLRQ_0 发出唤醒，其有效拍和 sqIdx 三元字段对应被发射项的公开 payload。
  timing: wakeupToLRQ 与 deqDelay 同一发射拍寄存输出。
checkpoints:
- comparison: 复位稳定后不得出现未接受项的发射/唤醒；释放后 ready 可恢复，接受项最多发射一次；在固定窗口内无发射即报告超时。
  id: CK-RESET
  observation: reset 后及释放后的每个上升沿观察 io_deqDelay_0_valid、io_wakeupToLRQ_0_valid、io_enq_0_ready；接受后观察发射 payload。
  requirement: FC-RESET
  stimulus: 先施加 reset 若干拍并在合法输入下释放，再提交一个 ready 项。
- comparison: 仅 ready&&valid&&!flush 的端口进入预期集合；未接受项不得发射；双端口均接受时不得丢失任一 ROB。
  id: CK-ENQ-ACCEPT
  observation: 在接受拍记录 ready/valid/flush，在后续 io_deqDelay_0_valid 拍读取 ROB 标识与 payload。
  requirement: FC-ENQ-ACCEPT
  stimulus: 分别驱动单端口、双端口有效及 ready=0 的非法反压场景；flush 与 valid 同时置位做负对照。
- comparison: 队列满时 ready 为低且第 17 项不被接受；释放后 ready 恢复；已接受 16 项不得被覆盖，背压解除后均可按规则发射。
  id: CK-CAPACITY
  observation: 持续观察 io_enq_0_ready，并统计所有已接受 ROB 的唯一发射记录。
  requirement: FC-CAPACITY
  stimulus: 用不可发射项填满 16 项，再在下一拍提交额外合法项；随后 flush 或唤醒发射释放一项。
- comparison: 逐字段与输入历史中的对应项比较，不允许位宽裁剪或常量补齐；每个接受项必须对应一个有效拍，未知字段不填入期望。
  id: CK-PAYLOAD
  observation: 在 io_deqDelay_0_valid 的同一上升沿读取全部公开 payload，并同拍读取 io_deqOg1Payload_0_*。
  requirement: FC-PAYLOAD
  stimulus: 接受字段互异的 stu/mou 项，包含不同的 ROB、channel、fuType、rcIdx、isRVC、fuOpType、psrc、sqIdx 和 loadDependency。
- comparison: 忙源静默窗口内不得发射；匹配 wakeup 后只允许发射该 ROB 一次；超时未发射则报告超时而非通过。
  id: CK-SOURCE-GATE
  observation: 每拍观察 io_deqDelay_0_valid 与 ROB；从接受拍到匹配 wakeup 后首个发射拍统计。
  requirement: FC-SOURCE-GATE
  stimulus: 先接受 srcState=0 的忙源项并在无匹配 wakeup 下保持若干拍；再用合法匹配 wakeup 解除。
- comparison: 只有匹配且写使能有效的 wakeup 可以产生发射；负对照不得解除忙源；匹配后不得重复发射，未出现则判超时。
  id: CK-WAKEUP
  observation: 每次 wakeup 后固定窗口内观察 io_deqDelay_0_valid 与 ROB。
  requirement: FC-WAKEUP
  stimulus: 对同一忙源依次施加写使能无效、pdest 不匹配、写使能有效且 pdest 匹配的 WB wakeup；另选可用的 IQ wakeup 做匹配对照。
- comparison: 每拍最多一个有效项；顺序与独立期望模型比较：复杂层优先于简单层、简单层优先于入队层，层内最老，同拍 enq_0 早于 enq_1；所有预期项最终恰好出现一次。
  id: CK-ORDER
  observation: 每个有效 io_deqDelay_0_valid 拍的 ROB 序列及相邻拍间隔。
  requirement: FC-ORDER
  stimulus: 构造多个同时可发射项，包含复杂/简单/入队层和同拍双入队，并保持单发射口连续观察。
- comparison: 未收到重试条件前同一 ROB 只能出现一次；最终成功后不得再出现；窗口内无额外发射且完成项全部结清才判定通过。
  id: CK-ISSUE-ONCE
  observation: 统计同一 ROB 的 io_deqDelay_0_valid 次数及最终成功后的静默窗口。
  requirement: FC-ISSUE-ONCE
  stimulus: 接受一个可发射项，允许其发射后在无失败/取消响应下保持有界观察窗口，再给合法最终成功。
- comparison: 每个对应失败阶段应允许且仅允许一次重发，阶段错位响应不得触发重发；s1 finalSuccess 后该 ROB 不再出现，有限窗口内无重发即完成。
  id: CK-RESPONSE-RETRY
  observation: 按发射后计时观察同一 ROB 的重发次数；finalSuccess 后继续观察若干拍。
  requirement: FC-RESPONSE-RETRY
  stimulus: 依次构造 og0、s0、s1 失败响应使同一项重试，最后在 s1 阶段给出 finalSuccess。
- comparison: 命中项不得在 flush 后发射或唤醒；后续新项仍可正常接受和发射；无额外发射才判定清除生效。
  id: CK-FLUSH-MATCH
  observation: flush 拍后观察 io_deqDelay_0_valid、io_wakeupToLRQ_0_valid 及队列能否接受新项。
  requirement: FC-FLUSH-MATCH
  stimulus: 接受忙源项后，用 level=1 且 robIdx flag/value/isFormer 完全相同的 flush 命中；随后解除源忙。
- comparison: 当前没有独立 expected；合同确认前不得以 RTL 结果定义期望，也不得将此检查点记为已通过。
  id: CK-FLUSH-BOUNDARY
  observation: flush 后逐拍观察各 ROB 是否仍可发射，并记录清除集合。
  requirement: FC-FLUSH-BOUNDARY
  stimulus: 待独立 ROB 指针合同确认后，构造 flag 不同、value 新于/旧于 flush 指针的在途项。
- comparison: 仅凭 ldCancel 不得发射；恢复前保持静默；恢复后对应 ROB 恰好发射一次，缺失或提前发射均报告。
  id: CK-CANCEL-LOAD
  observation: ldCancel 后与恢复 wakeup 后分别观察 io_deqDelay_0_valid。
  requirement: FC-CANCEL-LOAD
  stimulus: 接受忙源项并置活跃 load dependency，先施加对应 ldCancel，再用独立匹配 wakeup 恢复。
- comparison: 未取消发射拍 wakeupToLRQ 必须有效且 sqIdx 与接受历史逐字段一致；无对应发射时 wakeupToLRQ 不得有效。
  id: CK-LRQ-WAKEUP
  observation: 在同一发射拍读取 io_deqDelay_0_valid 与 io_wakeupToLRQ_0_valid、sqIdx 三个字段。
  requirement: FC-LRQ-WAKEUP
  stimulus: 接受带非零且可区分 sqIdx 的项并使其发射，同时排除 flush/cancel。
```
