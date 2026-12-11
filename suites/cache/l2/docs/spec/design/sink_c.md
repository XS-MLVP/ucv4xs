# SinkC 设计规格

适用 `public-292ba8ef6 / DefaultConfig` 的 SinkC 叶级三文件闭包，模块 ID
`M-ea8e9bd30415`。仓库 schema2 已通过工程门检，产品验收仍为 `INCOMPLETE`。
下方结构化规格采用[批准的叶级合同](#leaf-acceptance-contract)，包含七个行为组、
十二条叶级要求和十三个检查点。`confirmed` 指获批的叶级要求，不覆盖父级行为；
`open` 为待裁定的合同或观察义务。原 RTL 刻画用于实现对照，不替代合同。来源路径以
[交付清单](../../../manifest/sink-c-ucagent-v2.json)登记的任务工作区为根，
仓库实测结果见[验证规格](../verification/sink_c.md#当前仓库验收)。

```yaml
kind: design
dut: sink_c
behavior_groups:
  - id: BG-SC-INGRESS
    behavior: C 入口按已有占用和拍历史准入，接收数据并分配物理槽
    source: docs/spec/design/sink_c.md#叶级条款
    responsibility: 叶级计算 ready、记录接受、维护拍史与写槽。生产者承担编码、阻塞保持及不交织，待独立确认。
    requirements: [SC-C-ADMIT, SC-C-BEAT, SC-C-STORE]
  - id: BG-SC-TASK
    behavior: 任务末拍形成描述符，候选经两级仲裁后与目标握手
    source: docs/spec/design/sink_c.md#叶级条款
    responsibility: 叶级登记、投影、选择并交接任务。目标方裁定停顿、排序、进展、地址与元数据语义并承接后继调度。
    requirements: [SC-TASK-FORM, SC-TASK-FIELDS, SC-TASK-SELECT]
  - id: BG-SC-PROBE
    behavior: 非任务输入拍产生组合响应通知
    source: docs/spec/design/sink_c.md#叶级条款
    responsibility: 叶级提供当拍通知有效及投影字段。响应消费者负责识别目标、补足必要身份及实际消费。
    requirements: [SC-PROBE]
  - id: BG-SC-RELEASE
    behavior: opcode 5 保存共享首拍并在末拍旁路拼接写通知
    source: docs/spec/design/sink_c.md#叶级条款
    responsibility: 叶级负责两半的时序与数据归属。父层 release 缓冲负责目的选择及实际写提交。
    requirements: [SC-RELEASE]
  - id: BG-SC-READ
    behavior: 任务接受驱动两半回读和延迟拍有效释放
    source: docs/spec/design/sink_c.md#叶级条款
    responsibility: 叶级按接受历史给回读并释放本地资源。读消费者按约定窗口配对，局部拍有效与物理数据分别观察，实际下游消费留父级。
    requirements: [SC-READ-DATA, SC-READ-FREE]
  - id: BG-SC-REFILL
    behavior: 任务接受时查实时 MSHR 状态并条件性登记 refill 写通知
    source: docs/spec/design/sink_c.md#叶级条款
    responsibility: 叶级完成匹配、编码和有效通知。MSHR 与 refill 对端承担键范围、互斥、ID 生命周期和写提交。
    requirements: [SC-REFILL]
  - id: BG-SC-RESET
    behavior: 异步复位本地资源并以新代际恢复接受和交付
    source: docs/spec/design/sink_c.md#叶级条款
    responsibility: 叶级按实际资源复位及恢复。系统与对端承担合法复位窗口、在途取消和消费屏蔽。
    requirements: [SC-RESET]
requirements:
  - id: SC-C-ADMIT
    statement: >-
      Release 或 ReleaseData 的新事务在满槽时等待，已接受首拍的续拍保持原槽并可在满槽继续。批准域的 ProbeAck/ProbeAckData 有效拍走旁路；只在 C 真正握手时计接受。
    precondition: 静默复位后，用不同 UID 的 Release 和成对 ReleaseData 建立空、非满、满及已有首拍的前史。受阻期间保持 C 有效和本拍完整字段。
    observation: 记录 io_c_valid、io_c_bits_opcode、io_c_ready 与同沿 io_task_valid/ready。占用由定向历史和 ready 后果间接判断。
    timing: ready 随输入与当前状态组合稳定。只在上升沿前快照 valid 与 ready 同高时记入口接受，边沿后出现的 ready 用于下一沿。
    source: docs/spec/design/sink_c.md#叶级条款
    basis: confirmed
  - id: SC-C-BEAT
    statement: >-
      Release 接受一拍。ReleaseData 和 ProbeAckData 接受同一 64 字节块的两拍，每拍 256 位，控制字段和身份一致。只有实际 C 接受推进拍史，允许停顿和拍间空泡。
    precondition: 使用批准的 6/7/5 编码及正常整块 data 拍，按已接受的首末拍计划驱动，复位后开始且不交织。
    observation: 以 io_c_* 接受历史关联 io_resp_respInfo_last、release 写 valid、后续任务登记和入口 ready。H 与任务末拍位无独立输出。
    timing: B 每拍由输入组合重算。边沿前 last 属当前拍，只有接受边沿更新 H。以连续和插空两拍区分计拍行为。
    source: docs/spec/design/sink_c.md#叶级条款
    basis: confirmed
  - id: SC-C-STORE
    statement: >-
      已接受的 ReleaseData 首拍保存低半及其本地槽，续拍写原槽高半，即使其间另一槽释放。首拍不建立任务描述符，不接受的输入不得使事务提前写入或登记。
    precondition: 以有空间的前史接受 opcode 7 首拍，提交控制一致、数据可区分的两拍，中间可空泡或释放他槽。
    observation: 观察接受拍、竞争前态下 ready、task_valid 和后续 bufIdx、关联读回两半。槽号保存和各拍有效为内部状态。
    timing: 槽号和数据随入口接受沿写入，描述符登记在末拍。清拍冲突按 SC-READ-FREE，奇数短拍登记读旧槽号的诊断单列。
    source: docs/spec/design/sink_c.md#叶级条款
    basis: confirmed
  - id: SC-TASK-FORM
    statement: >-
      合法 Release 或 ReleaseData 的实际接受末拍恰登记一个本地描述符，原首拍槽归属保持。ProbeAck、ProbeAckData、数据首拍和无 C 握手不登记。同沿接受旧任务仍须保留合法的新描述符。
    precondition: 使用复位后的合法单拍 Release、配对 ReleaseData 和 ProbeAck 路径，另设数据首拍与未握手负窗。
    observation: 以入口握手和末拍历史配对 io_task_valid、io_task_bits_bufIdx 与 io_task_valid/ready。用后续接受账本检查无额外任务。
    timing: C 末拍实接后登记，目标在后续 T 握手沿接受。只在不同槽的合法并行前史要求两个 UID 各自结清。
    source: docs/spec/design/sink_c.md#叶级条款
    basis: confirmed
  - id: SC-TASK-FIELDS
    statement: >-
      真实 T 接受时，该描述符保留已接受末拍的 source、opcode、size、属性和地址投影，bufIdx 为对应物理槽，channel=4，wayMask=255。有效 ReleaseData 的数据错误对应 corrupt。比较有效载荷；无数据错误和非业务侧带的编码探针按历史投影诊断保存。
    precondition: 合法 Release 或配对 ReleaseData 已登记且仍有效，目标真实接受。末拍数据的属性、地址、源和其他入口变化均可区分。
    observation: 完整采集 io_task_bits_* 的 98 个公开字段。按独立的已接受事务身份关联末拍，sourceId 和 bufIdx 各自比较。
    timing: 末拍入槽沿锁存。目标握手沿前比较该次选中描述符，后续入口变化不改写该项。无效 payload 无事务意义。
    source: docs/spec/design/sink_c.md#叶级条款
    basis: confirmed
  - id: SC-TASK-SELECT
    statement: >-
      只有登记有效的描述符参选。槽 0/1、2/3 为两组，复位偏高组，两组竞争时按真实接受调整偏好。组内初始偏低元，选低元且高元已待选时给高元下一次优先。一次真实 T 接受恰消费一个 UID，停顿可组合重选且不推进历史。
    precondition: 静默复位后用批准域 Release 或完整 ReleaseData 建立待选队列，区分候选先到或同沿注册，并配对有无真实 T 接受。
    observation: 沿前比较 io_task_valid/ready、bufIdx 和候选描述符字段，逐身份对账。待选期间观察选择变化和无接受。组内和全局偏好寄存器未导出。
    timing: 选择为组合，可能随新增候选改变。全局历史和被接受组的历史只在真实目标握手沿推进。
    source: docs/spec/design/sink_c.md#叶级条款
    basis: confirmed
  - id: SC-PROBE
    statement: >-
      合法 ProbeAck 或 ProbeAckData 的有效拍在沿前给响应通知，比较对应输入的地址投影、opcode 与 last。ProbeAckData 首拍和末拍分别保留通知资格，任务类和无效拍无该通知。
    precondition: 使用正常 ProbeAck 单拍或同一 64 字节块的配对 ProbeAckData，控制字段与身份一致。
    observation: 比 io_resp_valid 及有效时全部 io_resp_* 字段，与当拍 io_c_* 一同快照。无消费者 ready 或接收反馈。
    timing: 在真正 C 接受沿之前的稳定窗比较当前拍的有效通知，不按后沿已变化的拍史重算。
    source: docs/spec/design/sink_c.md#叶级条款
    basis: confirmed
  - id: SC-RELEASE
    statement: >-
      合法配对 ProbeAckData 仅于末拍给整块写通知，低半为本事务已接受首拍，高半为当拍末拍。同拍 probe 通知独立核对，首拍及空泡不得写，ReleaseData 作为负对照。
    precondition: opcode 5 正常同块两拍，无交织，采用可区分的两半和安静复位后的已接受前史。
    observation: 同拍观察 io_releaseBufWrite_valid、有效时的 io_releaseBufWrite_bits_data_data 全宽、io_resp_valid 及入口握手。无写目标端口或消费反馈。
    timing: 只在当拍 N− 比末拍写通知与实际接受身份。短拍旧低半的沿前后差异保留在历史记录。
    source: docs/spec/design/sink_c.md#叶级条款
    basis: confirmed
  - id: SC-READ-DATA
    statement: >-
      真实 T 接受沿 E 启动对应槽回读。正好在下一上升沿后比较该数据 UID 的两半，连续 T 接受也各自配对。无数据任务、无义务窗口的未限定值只作诊断。
    precondition: E 确实交接已写完整两拍的 ReleaseData，在指定 E+1 窗内无复位。
    observation: 沿前采 io_task_valid/ready、io_task_bits_bufIdx，沿后采 io_bufResp_data_0/1 各 256 位。读口无请求、valid、槽标签或消费反馈。
    timing: E 后不是本任务回读窗。E+1 同一边沿仍可能接受下一任务，稳定后读值归 E。输出变化不能充当读事件。
    source: docs/spec/design/sink_c.md#叶级条款
    basis: confirmed
  - id: SC-READ-FREE
    statement: >-
      回收槽能再接受完整两拍并恰好交付一次新 UID。检验相邻及延后一沿首拍、带空泡的配对前史、随后的占用和复满，区分局部有效状态及物理数据。旧清拍不得丢新首拍、错配末拍或漏掉正常回读。
    precondition: 以批准 Release 和 ReleaseData 建立满槽或他槽并行前史，比较不同半拍图样和实际 C/T 接受。
    observation: 满槽时以 io_c_ready 和下次实际接受区分释放时机，后续关联回读检查新半拍。拍有效、清拍脉冲与资源位图仅内部可见。
    timing: E 和 E+1 分别比较沿前准入与沿后空槽后果。E+1 复用时不能用后续读到新数据反推拍有效置位。
    source: docs/spec/design/sink_c.md#叶级条款
    basis: confirmed
  - id: SC-REFILL
    statement: >-
      真实 T 接受 ReleaseData 时取当沿稳定的实时有效并允许嵌套的 MSHR 匹配，正常刺激限零或一路同 set/reqTag。零命中无写，单命中在登记后的稳定窗给该路 ID 和本 UID 的两半。匹配但无接受、错键及无数据 Release 不写。
    precondition: 待选 ReleaseData 已配对登记，M 每沿按零或至多一路给独立键与 lane；叶级不裁定父层分配互斥和多命中应答。
    observation: 沿前记录 T 和全部 16 路 io_msInfo_*，包含有候选但未接受的边沿。沿后比较 io_refillBufWrite_valid，及有效时的 8 位 id 和 512 位 data。
    timing: T 接受沿前采全 16 路 M 与 T，沿后比登记有效，只有有效才比较 8 位 ID 和 512 位数据；相邻有效按沿分别记账。
    source: docs/spec/design/sink_c.md#叶级条款
    basis: confirmed
  - id: SC-RESET
    statement: >-
      静默复位清除旧拍史、未交接的本地描述符和带有效的流水通知。恢复后按新代际核对首末拍、接受、回读和通知。已交接者的系统终态、有效输入下的门控和跨模块取消由父级承接。
    precondition: 空闲、旧首拍、排队或刚交接前史中的静默复位。C 无效、M 无效，目标不接受，跨静默沿后投递新 UID。
    observation: 记录 clock/reset、复位稳定后的任务和 refill valid、入口 ready、两路组合 valid 与新代际握手/回读。无效数据和复位期输入压力仅作相应诊断。
    timing: 断言稳定后比有效位，本地未复位的事件流水通过无接受的静默沿刷新。新代际不继承旧 UID。
    source: docs/spec/design/sink_c.md#叶级条款
    basis: confirmed
checkpoints:
  - id: CP-SC-ADMIT
    requirement: SC-C-ADMIT
    stimulus: 空、非满和满槽中尝试新任务、续拍及旁路，对照同期出队，另在相同入口和占用前史下改变 MSHR 匹配。
    observation: 沿前记录 C ready、C/T 握手和 MSHR 输入。
    comparison: 依据预置槽前史逐沿比较许可和接受，核对 MSHR 匹配与失配时入口判定一致。
  - id: CP-SC-BEAT
    requirement: SC-C-BEAT
    stimulus: 对比连续、插空、未接受和旁路共享历史。
    observation: 拟采 last、写有效及后续登记事件。
    comparison: 用外部拍序列和独立的首末标记核对推进。
  - id: CP-SC-STORE
    requirement: SC-C-STORE
    stimulus: 以可区分数据和受控槽前态形成两拍，并做非写路径对照。
    observation: 拟关联准入、任务槽号及读数据两半。
    comparison: 以预定槽和输入图样核对公开后果。
  - id: CP-SC-FORM
    requirement: SC-TASK-FORM
    stimulus: 任务类首末拍、旁路及与旧任务出队并行。
    observation: 拟采任务有效、槽号和接受事件。
    comparison: 每个合格末拍对应一项且无额外任务。
  - id: CP-SC-FIELDS
    requirement: SC-TASK-FIELDS
    stimulus: 批准 Release/ReleaseData 与适用数据错误，历史投影编码及其错误侧带分开记录，跨事务采用不同末拍字段。对照投影各段的零、全一和可区分图样，末拍登记后在目标停顿时输入另一事务。
    observation: 关联入口末拍接受沿前的 C 和目标接受沿前全部 98 个任务 payload 字段。
    comparison: 按外部末拍身份、预置槽、投影规则及接线常值逐字段等值。
  - id: CP-SC-SELECT
    requirement: SC-TASK-SELECT
    stimulus: 构造 0/1/2/4 个描述符候选及仅有数据首拍的前态，改变组内和组间竞争前史，并正交改变 MSHR 命中。
    observation: 沿前采任务 valid、ready、选中身份与同沿 C 和 MSHR 输入。
    comparison: 按预置描述符集及两级接受历史分别比资格、次序和接受次数，逐 UID 对账。
  - id: CP-SC-WAIT
    requirement: SC-TASK-SELECT
    stimulus: 无候选时给 ready，有候选时停顿，停顿期加入竞争者。用有无额外停顿的成对前史检查两级历史。
    observation: 沿前采等待或空选择当拍的 T，另记随后接收的 T。
    comparison: 逐沿比等待或空选择的有效谓词和零接受，后续竞争选择只按此前实际发生的合格接受推算。
  - id: CP-SC-PROBE
    requirement: SC-PROBE
    stimulus: 批准 ProbeAck/ProbeAckData 单拍与配对拍、通知字段与空满对照，另加任务类与无效输入。
    observation: 拟采当拍响应有效和七个字段。
    comparison: 对照输入投影、错误映射和首末拍标记。
  - id: CP-SC-RELEASE
    requirement: SC-RELEASE
    stimulus: 两拍 5 在空或满槽发送，做 7、空泡和首拍反例。另以无配对首拍的短 5 比较复位清零及已知旧暂存，仅作诊断。
    observation: 在沿前采写有效及有效时的两半，并关联 probe 与入口、任务事件。
    comparison: 正常两拍对照先前已接受低半和当拍高半，逐拍核对有效次数。短拍诊断比较沿前旧低半。
  - id: CP-SC-READ
    requirement: SC-READ-DATA
    stimulus: 有数据任务连续或间隔接受，无数据任务做窗口对照。
    observation: 拟采 E 前任务接受和 E+1 后两份回读。
    comparison: 对照外部账本的两半图样与身份。
  - id: CP-SC-FREE
    requirement: SC-READ-FREE
    stimulus: 分别建满槽且 H=0 的带拍/无拍出队前史，持有新任务。另做非满他槽并发写、无拍槽出队后 E+1 同槽接受新首拍的两拍对照。
    observation: 采 E 与 E+1 沿前的 C/T 和沿后 ready，另记复用任务的末拍接受、目标身份及 E+1 回读窗。
    comparison: 分别比实际可接受时机、预置槽号及复用任务的两半。内部有效位的冲突优先级须单独取证。
  - id: CP-SC-REFILL
    requirement: SC-REFILL
    stimulus: 让待选 opcode 7 在等待期分别由未命中变为命中、由命中变为未命中，再安排接受并在接受沿后改变匹配。另构造等待仍命中、索引边界、各因素独立失配、非 7 和连续接受。
    observation: 每沿前采 T 与全路状态，每沿后采写 valid 及有效时的 ID 和数据。接受后改变 MSHR 的组合稳定窗再采 ID 和 valid。
    comparison: 依预置 UID 的地址键和两半图样逐沿核对资格、全宽 ID、数据和无写反例。零命中与仅路 0 命中按 valid 区分，两例均核对任务接受及关联回读。
  - id: CP-SC-RESET
    requirement: SC-RESET
    stimulus: 空闲、半包、积压和刚接受任务时复位，静默后送新事务，复位期主动输入按父级诊断另记。
    observation: 拟采异步稳定后的有效位和 ready，关联恢复后的新代际事件。
    comparison: 比较所清资源的公开后果及新代际义务。
```

## 八项父级 OPEN 与原检查点

以下保留原父级需求和检查点，由 [Slice0](../verification/slice0.md) 和
[L2Top](../verification/l2top.md) 承接。它们不计入当前叶级验收，仍须分别验证。

```text
  - id: OPEN-SINKC-CONTRACT
    statement: C 发送方的合法 opcode/size/param、地址单位与对齐、source 使用、跨拍归属和阻塞保持，以及 DUT 的错误语义有待独立协议和接口合同确认。
    precondition: 当前 DefaultConfig 的生产者/适配器及目标实际路径。已知值、阻塞保持、无交织和跨拍控制一致暂用于构造受控候选前态。
    observation: 对照父层送达叶级的全部 io_c_* 字段和 ready，与下游 task/resp 的错误位及接受历史逐拍关联。
    timing: 须确认阻塞周期与接受沿的保持范围、首末拍约束和非法或取消时的处理。暂不把奇数短拍、非法编码、交织当作正常功能反例。
    source: inputs/rtl2spec/SinkC_design_document_zh.md#开放项
    basis: open
    next_action: C 发送方、总线与 L2 owner 交付本地版本化协议、能力配置及 producer 约束。重启纳入盘点后逐条核对允许/禁止输入与错误义务，并采真实接受沿对照。相关合同子项仍分别开放。
  - id: SC-OPEN-TASK
    statement: 任务消费者是否需要 stall 整包保持、排序、公平、进展界限以及接受后的调度时序尚未确认。
    precondition: 有候选且目标背压，或持续竞争且目标可接受，生产允许的到达与 ready 前提须由父层确认。
    observation: 逐沿观察 io_task_valid/ready 与所有 payload，关联父层真实接受和后继阶段。选择变化可见，消费者等待义务需另取证。
    timing: 区分有候选等待、无候选、真实接受和后继完成。等待上限及生效起点待合同。
    source: inputs/rtl2spec/SinkC_document_quality_review.md#OPEN-与限制
    basis: open
    next_action: 请求实际任务目标的版本化接口合同及 ready 生成和字段消费路径。用背压中新候选加入及有条件持续竞争的双向对照验证经确认的义务。
  - id: SC-OPEN-ADDR
    statement: 消费者是否需要输入地址全精度及 probe 的 off、source、size，能否由父层通道补足，仍待确认。
    precondition: 在当前银行和地址映射中选取地址投影相同但被省略字段不同的可区分样本，合法性先由 producer 合同确认。
    observation: 对照 C 地址 48 位与 task 的 set/tag/off 46 位、resp 的 set/tag 40 位，另比 addr[7:6]、resp 无 off/source/size 的父层补接路径。
    timing: task 关联接受末拍与目标握手窗口，resp 关联同拍组合窗口。父层补接必须同事务且同有效窗口。
    source: inputs/rtl/SinkC.sv#L49-L72,L158-L165,L968-L1038,L3108-L3117
    basis: open
    next_action: L2 地址译码和消费者 owner 提供银行/地址单位、join key 和必需位宽的合同。用当前父层连线或结构证明核对重拼，再比较合法可区分样本的下游接收字段。
  - id: SC-OPEN-META
    statement: 目标对 task 的常零或缺源元数据是否有独立业务义务尚未确认，尤其是宽字段的非零传递和各使能的含义。
    precondition: 当前目标接受 C 路径描述符。先确认各字段在哪类合法事务及配置下必须有业务值。
    observation: 公开任务字段全宽可比。沿生成连线追查常量、登记清零以及是否存在父层补接或覆盖，不能观察该叶口未携带的业务值。
    timing: 在任务接受沿比较叶级字段，按消费者合同核对后继关联和采样。
    source: inputs/rtl/SinkC.sv#L60-L157,L1039-L1793,L2595-L3101
    basis: open
    next_action: 由任务类型定义和实际消费者合同说明 vaddr、alias、meta、merge、snoop、CHI 等字段何时读、需要多少位。以配置及连线证明无义务，或补齐对应上层观测再检查。
  - id: OPEN-SINKC-OBSERVE
    statement: 读数据有效及消费者配对、同槽拍有效位和任务描述符有效位的清写优先关系、通知实际消费均须额外证明。公开数据与接受历史仅覆盖可见后果。
    precondition: 有接受、复用或通知历史且义务属于对应复位代际。内部观察须按本轮允许的绑定或父层集成方案取得。
    observation: io_bufResp_data_0/1、ready 与后续任务身份可作外部佐证。独立读有效、每拍有效、每槽描述符有效及实际写入/消费见正文检查方案和复核记录。
    timing: 分别关联目标接受 E 的描述符清写、E+1 回读及拍有效清写、各通知有效窗，保留对照以及消费者采样边沿证据。
    source: inputs/rtl2spec/SinkC_design_document_zh.md#开放项
    basis: open
    next_action: 获取当前读消费者合同并确认时序或补内部采样，以可区分数据和接受史复核配对。分别证明同槽清写在合法生产域不可达，或取得合法内部观测或结构证明并核对公开后果。实际消费另需 SC-OPEN-DELIVERY 的父层证据。
  - id: SC-OPEN-MSHR
    statement: 匹配键精度、允许的命中组合、索引到缓冲 ID 的范围及生命周期需由 MSHR 生产者和 refill 消费者共同裁定。
    precondition: E 前存在符合真实分配约束的 16 路状态，且目标接受相关任务。多命中仅用作端口诊断直至证明生产可达。
    observation: E 前全路状态与任务键，E 后有效通知的全 8 位 ID，再关联父层目标条目。单个 ID 无法表明命中集合或证明唯一性。
    timing: 合同须定义匹配状态有效期、占用与 ID 回收时序，并与 E 的接受采样对齐。
    source: inputs/rtl2spec/SinkC_design_document_zh.md#开放项
    basis: open
    next_action: 获取 MSHR 分配互斥与 refill ID 映射规则，追查当前父层读写代码。核对唯一/零命中与 ID 范围，裁定多命中语义后按合法域更新场景。
  - id: SC-OPEN-DELIVERY
    statement: probe 通知、release 与 refill 写的目的、使能、消费确认和数据实际更新需在父层交接中建立证据。
    precondition: 叶口输出有效且父层处于允许消费的状态。消费是否可阻塞、如何识别目的和无效窗口须由对端定义。
    observation: 叶口可比较全宽有效通知。release 无地址/ID，probe 与两路写无反向 ready/ack。需父层监视实际采样、目的选择和通知或写入提交。
    timing: 分别核对 probe/release 的组合稳定窗与 refill 的登记有效窗，并与父层消费边沿和复位代际关联。
    source: inputs/rtl/SinkC.sv#L158-L172,L3108-L3126
    basis: open
    next_action: 由当前接收模块与缓冲 owner 提供端口映射、目的选择、消费窗口、取消及连续写合同，再以同拍双通知和相邻有效周期的正负对照关联实际副作用。
  - id: SC-OPEN-RESET
    statement: 系统复位时的合法输入静默、最小脉宽、在途项取消/完成及对端跨代际屏蔽规则仍待确认。
    precondition: 真实父层允许在空闲、半包、排队或已交接待消费时发复位，具体合法前态待复位合同。
    observation: 核对 reset、时钟、叶口有效窗、进入新代际的首次接受，以及父层实际消费或取消。叶口无 flush、cancel、replay 或 reset-done 端口。
    timing: 复位断言传播和解除相位、是否需静默时钟、有效写是否已消费的界线均须从当前对端合同取得。
    source: inputs/rtl2spec/SinkC_design_document_zh.md#开放项
    basis: open
    next_action: 由系统复位和上下游 owner 提供同版本时序与终态规则，按各前态保存复位前后叶口和父层关联证据，复核合法取消、不可撤回副作用和新代际无串扰。
  - id: CP-SC-INPUT-CONTRACT
    requirement: OPEN-SINKC-CONTRACT
    stimulus: 取得 C 合同后构造允许编码、阻塞及拍归属样本。
    observation: 拟对照生产者全部 C 字段和叶口接受。
    comparison: 等待独立合同确认合法域、保持和错误义务后裁定。
  - id: CP-SC-TASK-CONTRACT
    requirement: SC-OPEN-TASK
    stimulus: 经确认许可的停顿中新候选和持续竞争。
    observation: 拟采目标接受与等待全字段及下游调度证据。
    comparison: 以待交付任务消费合同核对排序、保持与进展。
  - id: CP-SC-ADDR-CONTRACT
    requirement: SC-OPEN-ADDR
    stimulus: 确认合法后配对发送 task 投影相同而地址 [7:6] 不同的事务，以及 resp 投影相同而低位、source 或 size 不同的通知事务。
    observation: 采 C 全地址及 source、size，分别关联 task 接受和 resp 同拍有效窗，另采父层补接与消费事件。
    comparison: 叶级投影逐字段比对。地址重拼及身份消歧待独立地址映射和对端规则确认后逐 UID 核对。
  - id: CP-SC-META-CONTRACT
    requirement: SC-OPEN-META
    stimulus: 根据任务类型及消费者合同选择元数据有业务义务的事务。
    observation: 拟采任务全字段及实际读者相关字段。
    comparison: 以待交付字段语义确认常值适用性及所需补接。
  - id: CP-SC-OBSERVE-CONTRACT
    requirement: OPEN-SINKC-OBSERVE
    stimulus: 分别构造可区分读回及通知交接前史。同槽清写只在合法性确定后进入功能检查，区分 E 的描述符冲突和 E+1 的拍有效冲突。
    observation: 拟补读有效、消费事件、描述符有效和拍有效的内部证据。
    comparison: 对照独立读窗口与同槽优先级合同，现有端口仅作佐证。同槽冲突若在合法域不可达，须有生产约束及可达性证明。
  - id: CP-SC-MSHR-CONTRACT
    requirement: SC-OPEN-MSHR
    stimulus: 等待确认分配规则后构造零、单及许可的命中组合。
    observation: 拟采全路输入键、登记写 ID 和父层目标索引。
    comparison: 以待交付互斥、编码和 ID 生命周期合同核对。
  - id: CP-SC-DELIVERY-CONTRACT
    requirement: SC-OPEN-DELIVERY
    stimulus: 取得对端合同后构造同周期双通知、连续写及相应反例。
    observation: 拟关联叶口通知与父层目的、采样和提交。
    comparison: 以待交付父层消费规则逐事件核对副作用。
  - id: CP-SC-RESET-CONTRACT
    requirement: SC-OPEN-RESET
    stimulus: 按独立复位合同确认允许的在途历史和断言窗口。
    observation: 拟采各代际的叶口与父层完成、取消或屏蔽。
    comparison: 以待交付系统复位合同核对每项终态。
```

## 验证对象与原始输入

本轮仅规划 `l2/sink_c`（模块 ID `M-ea8e9bd30415`）：工程 DUT 键为 **`sink_c`**，原生 RTL top 为 **`SinkC`**；根 `ucv.json` 登记 Python 导出名 `SinkCDut`，这不是已生成的 Toffee DUT 包证据。定向对象是 `public-292ba8ef6 / DefaultConfig`（XiangShan commit `292ba8ef6aa8095595a480d08030cbfbd1947259`）提交给本任务的三文件 RTL 快照。不扩展到任意配置、整片 L2 或全核。

| 资料 | 身份与证据界限 |
| --- | --- |
| `INPUT-PROVENANCE.md`（根目录） | 交付来源说明：RTL2Spec `task-000039`、accepted client `b18c6ca1a4654cac8b2ce48662b83cdf`、Master 接收及不可变输入约定。只发现这份 provenance Markdown，无同名 provenance JSON。 |
| `inputs/context/assignment.md:3-11,14-33`、`inputs/context/baseline.json:2-10` | 派工目标、owner、基线/commit 及三文件闭包的上游引用。`closure_source_receipt` 是上游缓存绝对路径，原件未随包交付；缓存键不是 RTL2Spec 闭包摘要，不能用它确认当前父层连线或独立复现生成链。旧 Excel 状态与 PASS 不继承。 |
| `inputs/rtl2spec/validation.json:2-28` | RTL2Spec 文档工作流终态回执，不是 provenance 清单，也不是 UT 运行回执。`Generic` 是已提供快照的捕获标签，不是重新生成的 DefaultConfig 证明或另一待测变体。`checks.ok=true`、`phase=final`、`warnings=[]`，回执所载签名字段与 provenance 一致；`semantic_proof`、`simulation`、`formal` 均为 `Unrun`。本阶段核对字段与本地字节摘要，不宣称独立验签。 |
| `inputs/rtl2spec/` 的设计说明、质量复核与证据附件 | 两份登记 Markdown 和 `semantic_review.json` 的本地 SHA-256 与 `validation.json:18-19,26` 一致。`evidence/{manifest.json,ports.csv,ports.md,source_map.json}` 均在本地，其字节摘要与 `validation.json:22-25` 一致。清单包含原签名字段且三份 RTL 摘要与本轮库存一致。预处理文件 `evidence/SinkC.preprocessed.sv` 仍只有回执引用。复核中的 `asserted` 表示结构化 RTL 赋值事实。设计说明和复核用于追踪设计意图与候选检查，独立正确性仍依赖适用合同。根 `docs/spec/design/sink_c.md` 与接收设计文档同摘要，根验证规格仍为草稿。 |
| 根 `workspace.json:17-49` | `observed_baseline=public-e716c7658`；样本 `XSTop.core_with_l2.l2top.inner_l2cache.slices_0.sinkC`、`Slice`/`Slice_1`/`Slice_2`/`Slice_3` 与 `XSCache/src/main/scala/coupledL2/SinkC.scala:36` 仅历史结构绑定，`verification_state=scaffold`。不把历史实例路径、译码/配置参数或结构 PASS 当作当前证据。 |

该快照的闭包在源码可定位：`inputs/rtl/SinkC.sv:46` 声明 `SinkC`，`:2595` 实例化 `TwoLevelRRArbiter_17 taskArb`；`inputs/rtl/TwoLevelRRArbiter_17.sv:46,780,1114` 声明二级仲裁并实例化 `FastArbiter_37 lowArb/highArb`；叶模块声明在 `inputs/rtl/FastArbiter_37.sv:46`。三份源码的本地 SHA-256 对得上 `semantic_review.json:8-14` 的对应原始源码（top 也对得上 `validation.json:21`）。未看到另一个源模块或字面 include；这是静态闭包核对，不是当前构建。三份当前文件共 5,502 物理行，对应根 `COVERAGE-POLICY.json` 的输入规模。

当前可确认的是这个叶级展开快照：三个模块声明无可覆盖的 SV 参数；四槽、2 位物理槽索引、每拍 256 bit（32 字节）、两拍数据共 512 bit（64 字节）、地址宽 48 位、set/tag/off 宽 10/30/6 位、C 源 ID 8 位、16 路 MSHR 状态，refill ID 端口 8 位而当前索引编码为低 4 位（`SinkC.sv:46-237,512-524,576-581,1890-1903,3122-3126`）。RTL 地址投影为 `[17:8]`、`[47:18]`、`[5:0]`；`[7:6]` 与父层银行/地址映射的关系不由本单元端口裁定。RTL2Spec 复核报告记载扁平端口 75 入、115 出、无 inout。这些位宽、实例与接线不是可推广的 Scala/SoC 配置证明，也不确定未来 wrapper 的实测导出。确切 `DefaultConfig` 生成参数、当前父层实例路径及各 slice 的实例对应关系待同 commit 父层、生成清单和上游闭包回执。

## 来源盘点与工程入口

- 操作者重启并配置 60 秒后端启动探测预算后，`UTProject(inspect)` 返回 `ok=true`、`document_mode=provided`、DUT/testbench `sink_c`、`project=ut_project`、`bench=.`。两份登记文档是 `inputs/rtl2spec/SinkC_design_document_zh.md` 和 `inputs/rtl2spec/SinkC_document_quality_review.md`。三份登记 RTL 是 `inputs/rtl/SinkC.sv`、`inputs/rtl/FastArbiter_37.sv` 和 `inputs/rtl/TwoLevelRRArbiter_17.sv`。以上路径、SHA-256、环境、测试及规格映射均与工具写入的 `ut_project/results/input_inventory.json` 一致（库存 SHA-256 `126979c05096ab01e7cda68d00f09a3e5cc7019282a85445a408485078c6470b`）。
- `UTProject(scaffold)` 返回 `ok=true`、`adopted=true`、`package=workspace.ut_project`、`created=[]`，并列出保留的 `ut_project/workspace.json` 和 `ut_project/pytest.ini`。已确认 `ut_project` 为隔离工程及唯一 fixture root。schema 2 的路径均相对于它。fixture 注册路径为 `conftest.py`，环境为 `env/__init__.py`，测试入口为 `tests`（`pytest.ini` 的 `testpaths=tests`），规格为 `docs/spec/design/sink_c.md` 与 `docs/spec/verification/sink_c.md`，`toffee.toml` 指向 `dut`。fixture 与环境入口在本轮盘点时尚未实现，`tests` 为空，真实接线由后续授权阶段验收。
- 初始仓库根 schema2 shell 与显式失败 smoke 仅描述来源任务启动时的状态。当前仓库由既有
  `ucv.json` 和 `workspace.json` 映射 `testbenches/sink_c`，事务 smoke 使用
  `tests/test_api.py::test_release_one`。运行时由 suite 根登记 fixtures，采用锁定 release
  实际构建的 `DUTSinkCDut`。
- 生效的 `ucagent-ut.yaml` 与 `.ucagent/runtime_config.json` 登记同一原生配方。`source_file=inputs/rtl/SinkC.sv`，`top=SinkC`，显式依赖以上两个仲裁模块，`jobs=2`、`timing=false`、`build_timeout=1800` 秒，宏及 include 目录列表均为空，未指定预置 DUT 包。测试配置为 seed=1、单 worker、1800 秒，启用 reference model 和 native coverage，禁用 mock。60 秒用于启动探测，两项 1800 秒分别为构建与测试预算。阶段 0 未构建或执行仿真。

## 当前接口与采样约定

阶段 1 的 `UTProject(inspect)` 复核与已验收库存一致。下文 RTL 坐标均引用 `inputs/rtl/` 原始文件。当前叶内连接由 `SinkC.sv:2595-3101` 及 `TwoLevelRRArbiter_17.sv:780-990,1114-1324` 建立。`SinkC.taskArb.lowArb` 消费槽 0/1，`SinkC.taskArb.highArb` 消费槽 2/3。三层共用叶级 `clock`、`reset`。目标 `io_task_ready` 送入 `taskArb`，再按被选组和被选槽回传，用于清各槽描述符有效。当前上层实例和对端读写源码未随闭包提供。表中对端是按叶口作用确定的责任承接方，具体实例、接线和系统协议由 `OPEN-BASELINE-PROVENANCE` 与相关合同项跟踪。

方向相对 `SinkC`，宽度单位为 bit。`SinkC.sv:47-236` 对照 `inputs/rtl2spec/evidence/ports.csv` 的 190 条记录及中文设计附录 A 的 `IO-000` 至 `IO-189`。CSV 捕获坐标比原始坐标大 651 行。表中端口族按声明分段，可定位每个精确端口的方向与位宽。合计 75 入、115 出、0 inout。

| 端口族及原始行 | 实际方向与宽度 | 读写者、交接与采样 |
| --- | --- | --- |
| `clock`, `reset`（47–48） | I 各 1 | 系统驱动。接受及流水取 `clock` 上升沿。`reset` 高有效，异步清有复位的资源。无其他时钟或 reset-done 端口。复位期输入约束见 `SC-OPEN-RESET`。 |
| `io_c_*`（49–57） | O `ready` 1。I `valid` 1、`bits_opcode/param/size` 各 3、`bits_source` 8、`bits_address` 48、`bits_data` 256、`bits_corrupt` 1。 | C 发送方给整拍，DUT 用占用与计拍状态给组合 ready。在接受沿捕获全部字段。未接受拍保持与后续归属由发送方合同定义，见 `OPEN-SINKC-CONTRACT`。 |
| `io_task_*`（58–157） | I `ready` 1。O `valid` 1 及 98 个 payload 端口。12 个业务投影的宽度为 `channel` 3、`set` 10、`tag` 30、`off` 6、`opcode` 4、`param/size` 各 3、`sourceId` 8、`bufIdx` 2、`denied/corrupt` 各 1、`wayMask` 8。其余 86 个端口精确宽度见原始声明 61、65–67、73、76–99、101–157 和附录 A。 | `taskBuf` 与 `taskArb` 给 valid/payload，目标给 ready。接受沿交接描述符，之后的调度与一致性由目标承接。`SC-TASK-FIELDS` 覆盖完整公开 payload，`SC-OPEN-TASK` 跟踪停顿和进展语义。 |
| `io_resp_*`（158–165） | O `valid` 1、`set` 10、`tag` 30、`respInfo_opcode/param` 各 3、`respInfo_last/denied/corrupt` 各 1。 | DUT 从当前 C 拍和计拍状态组合输出。响应消费者按父层合同取值，无反向握手。 |
| `io_releaseBufWrite_*`（166–167） | O `valid` 1、`bits_data_data` 512。 | DUT 用当前 C 拍与旧低半暂存组合输出。release 缓冲的目的选择、采样与实际写入由父层承接。 |
| `io_bufResp_data_0/1`（168–169） | O 各 256。 | DUT 读流水按任务接受驱动数据。消费者须关联历史窗口，实际读请求、读有效及消费确认均无叶级端口。 |
| `io_refillBufWrite_*`（170–172） | O `valid` 1、`bits_id` 8、`bits_data_data` 512。 | DUT 登记有效与 ID，并从登记槽引出数据。父层缓冲负责写入与 ID 生命周期。无反向握手。 |
| `io_msInfo_{0..15}_*`（173–236） | I 每路 `valid` 1、`bits_set` 10、`bits_reqTag` 30、`bits_blockRefill` 1，共 64 个端口。 | MSHR 生产者提供实时属性，DUT 在目标接受时匹配。无独立接受或背压通道，父层承担状态生命周期和可能的互斥义务。 |

正常采样约定如下。E 是某项任务被目标接受的 `clock` 上升沿，E+1 是紧接的下一上升沿。每沿前在输入和组合输出稳定后同时记录 C 拍、目标选择、16 路状态与两路组合通知。入口和任务分别以各自 `valid && ready` 在该沿记账。E 后稳定时采 refill 通知和新的准入状态。E+1 后稳定时采与 E 关联的回读。连续高 valid 可以对应多个通知周期。非有效窗的负载可以是旧值。`reset` 单独观察断言传播，并切分事务代际。父层最终采样窗仍以独立合同为准。

以复位代际和入口接受序列标识事务，利用经前史确认的物理槽归属关联目标接受。`sourceId` 是 C 源字段，`bufIdx` 是可复用槽号，refill ID 是匹配编码。需要检查槽选择时，由受控前史和独立预期推出槽号。`bufIdx` 实测值用于比较，错误索引不能形成新的预期。用可区别的地址投影与两半数据检查关联和交换。验证计划的 32 字节拍、64 字节两拍块来自数据宽度换算。`size>=6` 是结构译码，地址单位、对齐和生产可达的 size 由总线与生成配置定义。

## 功能点与原 P/CK 追溯

`CP-SC-*` 同时标识可判定功能点与其检查方案。每点的行为、前提、时间及证据等级由 `requirement` 回链。选择与等待分点，分别以真实接受和当拍非接受判定。开放要求关联的检查点登记待取证义务，不计叶级功能通过。

| 原 P / CK | 稳定检查点 |
| --- | --- |
| P-INGRESS / CK-INPUT | CP-SC-INPUT-CONTRACT |
| P-INGRESS / CK-INGRESS | CP-SC-ADMIT、CP-SC-BEAT、CP-SC-STORE |
| P-TASK / CK-TASK | CP-SC-FORM、CP-SC-FIELDS、CP-SC-SELECT。目标义务见 CP-SC-TASK-CONTRACT、CP-SC-ADDR-CONTRACT、CP-SC-META-CONTRACT。同槽描述符有效位的优先级见 CP-SC-OBSERVE-CONTRACT。 |
| P-TASK / CK-TASK-WAIT | CP-SC-WAIT、CP-SC-TASK-CONTRACT |
| P-PROBE / CK-PROBE | CP-SC-PROBE、CP-SC-ADDR-CONTRACT、CP-SC-DELIVERY-CONTRACT |
| P-RELEASE / CK-RELEASE | CP-SC-RELEASE、CP-SC-INPUT-CONTRACT、CP-SC-DELIVERY-CONTRACT |
| P-READ / CK-READ | CP-SC-READ、CP-SC-FREE、CP-SC-OBSERVE-CONTRACT |
| P-REFILL / CK-REFILL | CP-SC-REFILL、CP-SC-MSHR-CONTRACT、CP-SC-DELIVERY-CONTRACT |
| P-RESET / CK-RESET | CP-SC-RESET、CP-SC-RESET-CONTRACT |

## 检查方案、采样和完成义务

下表细化同名 `checkpoints`。正常候选前史采用已知值、合法待确认的编码、稳定的阻塞输入、同一事务不交织、跨拍控制一致及静默复位。每一前史都须先核对真实驱动和接受记录。奇数短拍、size 7 的生产域、交织、多命中及复位期有效输入单列结构诊断。独立输入图样、预先标注的事务身份、首末拍和排程是数据、归属及顺序检查的外部来源。结构规则（准入、仲裁、投影、错误译码、精确流水、匹配和复位等）仍是 `inferred` 签名快照候选。独立语义来源缺失，见各 `*-CONTRACT` 项。待取得同版本合同后以合同定 expected，复核与候选冲突。

`N−` 为上升沿 N 前的组合稳定快照，`N+` 为该沿更新完成后的稳定快照。`C` 表示 N− 时 `io_c_valid`、`io_c_ready` 和 `io_c_bits_{opcode,param,size,source,address,data,corrupt}`，`T` 表示 N− 时 `io_task_valid`、`io_task_ready` 和完整 `io_task_bits_*`。全部检查点使用同一沿的 C/T/MSHR/通知快照。只有 `valid && ready` 记相应接受，外部账本按复位代际和预置事务 UID 更新，实际 `bufIdx`、通知 ID、last 和回读值均为比较对象。启动期或无有效关联的负载无事务判定。每个义务记录预期窗口、实际身份和字段比较、重复或无匹配响应、欠账及合同允许的取消。定向前史通过可控 ready 安排排空，计数直到所有预期事件比较并核对尾窗无多余事件。场景超时是设施界限，协议进展上界待合同。

| 检查点 | 实际观察和相位 | 比较器、外部预期与完成 |
| --- | --- | --- |
| `CP-SC-ADMIT` | C、T N−，保持候选输入不变时另看 N+ `io_c_ready`；MSHR 扰动取同一沿全路输入。 | 用预置占用（描述符或任一有效拍）、新拍/续拍与独立停顿安排判 ready 和接受次数。分别比较空、部分占用、满，满槽同沿 E 出队仍拒绝新任务，满槽允许续拍和旁路。配对固定占用、H 和入口拍的匹配及失配前史，逐沿比较相同的许可与入口接受结果。每个受阻 UID 在许可后的接受沿记一次，核对旧出队和新接受的先后。 |
| `CP-SC-BEAT` | C、T、`io_resp_valid`、有效 `io_resp_respInfo_last` 与 `io_releaseBufWrite_valid` N−，之后的任务登记以后续 N− 的 T 判定。 | 用预先标注的输入首末拍和真实接受序列对比连续/空泡/阻塞和跨路径共享历史。逐拍比较 last 与通知/登记数量，首拍不能多登记，空泡和未接受不前移账本。已接受的非任务双拍先检查 probe last=0，再插空或连续接受同一事务末拍并查 last=1。size=5/6 的奇数结构分界以适用路径正反对照，奇数短任务及 size=7 仅作诊断。H 内部无单独比较。 |
| `CP-SC-STORE` | 以 C、T N− 捕获入拍和目标接受，`io_c_ready` 核对占用后果，T `bufIdx` 比槽，目标接受 E 后的 E+1+ 比 `io_bufResp_data_0`、`io_bufResp_data_1`。 | 用强制空槽前史选定期望槽及测试生成的两份不同 256 位图样。仅首拍前史可占槽、无任务。偶数、未接受或旁路作不写对照，用已有数据完整性与随后资源行为限定可见结论。双拍 UID 的槽身份与两半各结清一次，拍有效冲突留 `CP-SC-OBSERVE-CONTRACT`。 |
| `CP-SC-FORM` | C、T N−。末拍入槽 N 后的 T 先观察可见性，最早在下一沿接受。使用 `bufIdx` 和可辨主字段关联，并同时看旧 UID。 | 从预置事务类别与输入末拍账本生成一条合格登记预期。偶数取预置最低空槽，两拍奇数取先前预置槽；检查旁路、仅数据首拍、无接受时无额外登记。并发另槽旧项出队不吞掉新项。比较 drain 结果，无重无漏。 |
| `CP-SC-FIELDS` | E− 捕获 T 全 98 payload 字段，连到入口末拍 N− 的 C。见下方字段集合。 | 逐名逐位宽等值。预期业务透传取输入图样，物理槽来自预置排程，候选投影/常值/错误映射来自 `SC-TASK-FIELDS` 的 RTL 观察。用停顿时新入口变化与可区分末拍属性检验锁存。每次接受对应且完全比较一个存量 UID。 |
| `CP-SC-SELECT` | T、同期 C 与用来改变命中的 MSHR 输入均在 N− 采样。接受身份用 `bufIdx` 与至少 `set/tag/off/opcode/param/size/sourceId`，字段全比见 `CP-SC-FIELDS`。 | 用入口历史预置候选 UID 集。仅有数据首拍时，即使驱动与该输入地址同键的 MSHR 状态也应无任务 valid。已登记描述符在匹配与不匹配时均须参与选择。用复位首双组、单组后双组、双组接受后双组分别比较组间偏好。组内比较接受低槽时高槽已候选与随后才加入的两种历史，低槽复用后比较先选谁。另在已建立组内高槽偏好时先接受另一组，再回到本组双候选，确认本组偏好仍在。只按真实合格接受推进预期，保留错误接受原始差异，逐 UID 检查漏项和重复。 |
| `CP-SC-WAIT` | 每个 N− 观察 T，分别记录有候选 && !ready、无候选 && ready、等待中新增候选。 | 用预置候选集比 valid 及选中 UID 的资格，逐沿比零接受。保持相同的已接受历史和候选到达顺序，对比插入等待和未插入等待后首次可区分的组内、组间接受次序。等待分箱当拍比较，已有候选义务在后续接受窗口单独结清。整包 stall 保持与进展界限由目标合同裁定。 |
| `CP-SC-PROBE` | 当拍 N− 的 C、`io_resp_valid` 和有效时 `io_resp_set`、`io_resp_tag`、`io_resp_respInfo_{opcode,param,last,denied,corrupt}`。同步留 T 和 release valid 作独立事件关联。 | 每沿比较 valid 充要条件及七个字段全宽，输入图样给投影与参数，外部拍标记给 last。候选错误表为输入 corrupt=1 时 4 仅 denied、5 仅 corrupt；0/1 与输入 corrupt=0 均零。按同拍 UID 比首末、空满、无效和 2/3/6/7 反例，无额外通知。局部通知义务按该沿结清。 |
| `CP-SC-RELEASE` | N− 抓 C、T、`io_resp_valid`、`io_releaseBufWrite_valid` 和有效时 `io_releaseBufWrite_bits_data_data[511:0]`。 | 用之前已接受首拍图样和当拍末拍图样，分别比 `[255:0]` / `[511:256]`。正常两拍 5 仅末拍有写且同拍有 probe，无新任务。满槽和 task 背压样本仍须两拍实际接受。以不同图样的 valid=0 空泡检查无通知且随后低半保持。用 7 的末拍检查无 release 写通知。短拍诊断比较复位后的零低半、已有旧暂存，以及插入非 5 事务后的旧暂存。都在短拍 N− 取值。逐拍结清通知，目的和提交转 `CP-SC-DELIVERY-CONTRACT`。 |
| `CP-SC-READ` | E− 用 T 建立关联，E+1+ 采 `io_bufResp_data_0` 和 `io_bufResp_data_1` 各 256 位，可同时有下一 UID 的 E− 事件。 | 每条数据任务用输入图样按接受 UID 排期，分别比低高半；连续不同图样区分早一沿、晚一沿或串槽，隔拍还能比已知历史延续。每条数据义务在指定窗比较一次；无数据任务仅产生释放义务，数据变化或保持均不能充当消费事件。 |
| `CP-SC-FREE` | E−/E+ 与 E+1−/E+1+ 比 `io_c_ready`，T 与 C 分别记出队和入拍。复用 UID 的末拍登记后，用后继 T 的 `bufIdx` 及该任务接受后一沿的两半回读核对。 | 满槽且无续拍时在 E− 同拒新任务，并停住后续出队。无拍槽 E+ 可用且新拍可在 E+1 接受，带拍槽 E+1+ 才可用且新拍最早 E+2 接受。分别查非满他槽并发写和 E+1 紧邻同槽复用。用随后的两拍接受历史及新图样比槽与两半，拍有效位的清写优先级由 `CP-SC-OBSERVE-CONTRACT` 单独取证。 |
| `CP-SC-REFILL` | N− 同采 T 与 `io_msInfo_{0..15}_{valid,bits_blockRefill,bits_set,bits_reqTag}` 四字段/路（各 1/1/10/30 位），N+ 采 `io_refillBufWrite_valid`，有效时比 `io_refillBufWrite_bits_id[7:0]` 与 `io_refillBufWrite_bits_data_data[511:0]`。在 E 后改变匹配输入，待组合稳定且未跨下一沿时再采 valid 与有效 ID。 | 用外部 UID 的预置 set/tag 与当沿全路输入判断零/单命中，比较等待中无→有、有→无两种历史在 E 的不同结果。即使命中，未接受也只在该等待沿判新通知为零。非 7 和各条件单独失配分别比较。对路 0 单命中和零命中逐沿比较 valid，并通过 `CP-SC-READ` 核对两例均有随任务接受的回读。对路 15 和内部索引全宽比 ID，连续高按沿对账。用不同槽图样逐位比 `{高半,低半}`，实际槽号不参与生成预期。登记槽号后组合读数由源码支持，有效窗等值只检查数据归属。多命中以如 1 与 2 得 3 的 OR 结果作结构诊断，实际 ID 映射和写提交分别留 `CP-SC-MSHR-CONTRACT` 与 `CP-SC-DELIVERY-CONTRACT`。 |
| `CP-SC-RESET` | 记录 `clock/reset`，异步断言传播稳定且下个时钟沿前看 `io_task_valid` 与 `io_refillBufWrite_valid`、`io_c_ready`，同步抓 `io_resp_valid`、`io_releaseBufWrite_valid`（诊断有效时按对应全字段比较）。跨静默沿后采恢复 C、T 与各通知/回读窗口。 | 按独立预置旧/新 UID 及图样比复位候选结果，不能用旧输出作新预期。逐前态检查新代际任务、通知和回读按各自窗口结清且无旧响应。区别复位直接清的有效位与静默沿刷新流水。局部观察器隔离旧代际，系统取消或不可撤回写入由合同裁定。 |

`CP-SC-FIELDS` 的字段集合以 `SinkC.sv:60–157` 一端口一字段为准。`io_task_bits_` 后缀和位宽如下。定宽数值比较前先核对导出形状。缺口、未知或位宽不符单记，禁止默认补零。

| 后缀集合 | 比较值 |
| --- | --- |
| `channel(3), set(10), tag(30), off(6), opcode(4), param(3), size(3), sourceId(8), bufIdx(2), denied(1), corrupt(1), wayMask(8)` | `4, addr[17:8], addr[47:18], addr[5:0], {0, C.opcode}, C.param, C.size, C.source, 预置槽, (6 且 C.corrupt), (7 且 C.corrupt), 255`，C 取该 UID 的入口末拍。 |
| `txChannel(3), alias(2), vaddr(44), isKeyword(1), needProbeAckData(1), mshrTask(1), mshrId(8), aliasTask(1), useProbeData(1), mshrRetry(1), readProbeDataDown(1), fromL2pft(1), needHint(1), cdpPfDepth(2), dirty(1), way(3), metaWen(1), tagWen(1), dsWen(1), replTask(1), cmoTask(1), cmoAll(1), reqSource(5), mergeA(1)` | 各全宽零。 |
| 对 `meta_`、`aMergeTask_meta_`、`snpHitReleaseMeta_` 三个前缀各展开 `dirty(1), state(2), clients(1), alias(2), prefetch(1), prefetchSrc(4), accessed(1), tagErr(1), dataErr(1), cdpPfDepth(2)` | 30 项各全宽零。 |
| `aMergeTask_off(6), aMergeTask_alias(2), aMergeTask_vaddr(44), aMergeTask_isKeyword(1), aMergeTask_opcode(3), aMergeTask_param(3), aMergeTask_sourceId(8), snpHitRelease(1), snpHitReleaseToInval(1), snpHitReleaseToClean(1), snpHitReleaseWithData(1), snpHitReleaseIdx(8)` | 各全宽零。 |
| `tgtID(11), srcID(11), txnID(12), homeNID(11), dbID(12), fwdNID(11), fwdTxnID(12), chiOpcode(7), resp(3), fwdState(3), pCrdType(4), retToSrc(1), likelyshared(1), expCompAck(1), allowRetry(1), memAttr_allocate(1), memAttr_cacheable(1), memAttr_device(1), memAttr_ewa(1), traceTag(1)` | 各全宽零。 |

| 开放检查点 | 当前可采范围和独立关闭义务 |
| --- | --- |
| `CP-SC-INPUT-CONTRACT` | C 每个阻塞和接受 N− 全字段比较，另关联 T 与 resp 错误位。确认独立编码、合法性、源身份、保持和错误语义后，按实际生产记录核对每个受阻 UID 后续接受或合法终态。 |
| `CP-SC-TASK-CONTRACT` | 等待与接受 N− 比 T；消费方需给保持/公平条件、边界及完成事件，逐 UID 核对实接、后继完成和超期。 |
| `CP-SC-ADDR-CONTRACT` | 采 C 的 48 位，T 的 46 位投影、resp 的 40 位投影及各自有效窗。消费者用独立地址/身份规则逐 UID 比重拼值和遗漏的 source/size；以父层合法成对样本或结构证明关闭。 |
| `CP-SC-META-CONTRACT` | 可在 E− 比全 98 字段。任务类型及读者明确业务位宽、字段消费条件和来源，与后继读者实际有效位逐名等值或证明不需要。 |
| `CP-SC-OBSERVE-CONTRACT` | 读值在 E+1 后可见，释放可比 ready。读消费者需给真实读有效、配对窗口和采样证据。分别确认 E 的同槽描述符清写、E+1 的旧清拍与新首拍写入能否由真实生产者触发。若合法可达，按独立优先级合同对照沿前清写条件及沿后各有效位。对 E+1 同槽冲突，现 RTL 候选是两拍有效清零而低半物理值更新。需内部合法观察或等价结构证明，并关联公开后果。实际通知消费由 `CP-SC-DELIVERY-CONTRACT` 支持。 |
| `CP-SC-MSHR-CONTRACT` | 可采 E− 全路与 E+ 有效、ID、数据。用生产者分配历史确认键范围、命中集合及互斥性。再按独立 ID 映射检查父层目标条目及其生命周期。若生产者允许多命中，须先取得对该命中集合的合同处理规则。 |
| `CP-SC-DELIVERY-CONTRACT` | probe/release 用 N−，refill 用 N+ 比相应公开字段，承接方给父层接收使能、目的选择及提交事件。每个合格通知按独立合同对账一次，排查遗漏、重复、无通知副作用。 |
| `CP-SC-RESET-CONTRACT` | 可沿前后记录叶口及异步传播。系统与各消费者提供最小脉宽、取消与屏蔽合同，按独立终态规则核对各代际叶口和父层证据，包含已经提交且不可撤销的旧义务。 |

## 直接观察与观察缺口

叶口可以采集所有公开输入及有效输出。入口 data 256 位、任务 sourceId 8 位和主字段、probe 全部已接字段、release/refill 的 512 位及回读的两份 256 位都有全宽采样路径。任务还有两类可直接核对的零值。四路 `taskArb` 输入中 `txChannel`、`vaddr`、`alias`、`mshrId`、`way` 和多位 CHI/附带字段为固定连线。`isKeyword`、`needProbeAckData`、`mshrTask`、若干 `meta`、写使能、`mergeA`、snoop 标志、`traceTag` 等由槽记录复位或登记时置零（`SinkC.sv:653-896,1039-1793,2595-2997`）。这些公开零值的比较只能核对叶级赋值。消费义务与补接情况见下表。

| 关联要求 | 源码读写与可观察范围 | 缺口、承接方和关闭条件 |
| --- | --- | --- |
| `SC-OPEN-ADDR` | C 地址 `[47:0]` 完整可驱动。`taskBuf` 只保存 tag/set/off 共 46 位，省略 `[7:6]`。`io_resp_*` 只发送 tag/set 共 40 位，省略 `[7:0]`，也无 source/size 导出。MSHR 匹配读 task 的 set/tag 投影。见 `SinkC.sv:525-575,968-1038,1868-1870,3104-3117`。 | 这是可定位的投影裁剪。银行位是否由实例语境补足、响应方是否需要源身份或低位仍开放。L2 映射、响应和任务消费者需给出版本化键及重拼规则，用当前父层连接和投影相同但遗漏位不同的合法前史验证。关闭前只能判断投影位正确性。 |
| `SC-OPEN-META` | 例如 44 位 `vaddr` 端口可读全宽，四路输入固定为零，C 口无 vaddr/alias 数据来源。meta、合并、snoop、CHI 字段分别有常零或清零路径。见 `SinkC.sv:49-157,1039-1793,2595-2997`。 | 已知为常值接线或登记，是否需要业务接线仍开放。任务类型和消费方需提供语义宽度及字段消费条件，定位当前读者是否忽略、补接或依赖该值。有义务的字段须核对上层实际数据，不把零值监视当作语义关闭。 |
| `SC-OPEN-MSHR` | 16 路键及控制位完整可采。匹配编码寄存 4 位，ID 端口 8 位且高 4 位固定为零。内部命中集合未导出。多命中可相互 OR 生成未命中索引，例如 1 和 2 输出 3。见 `SinkC.sv:525-581,1851-1903,3122-3126`。 | 此处为编码与零扩展，源状态无独立完整 ID 输入。唯一性和消费者 ID 高位的语义仍开放。MSHR 与 refill owner 需给分配互斥/范围和映射，查实际索引或重拼并与有效通知关联。valid=1 且 ID=0 必须和零命中区分。 |
| `OPEN-SINKC-OBSERVE`，`SC-READ-DATA`，`SC-READ-FREE` | `beatValids_*`、`taskValids_*`、`bufValids`、保存槽指针和清拍流水未导出。`dataBuf` 可在清有效时仍写物理内容，读输出没有独立有效位或身份标签。见 `SinkC.sv:252-267,512-524,630-633,912-967,1825-1848,1904-1911,3120-3121`。 | 满槽 ready 仅能证明特定前态的分配后果，复用后读到新半拍无法裁定拍有效优先级。L2 与验证方需提供消费者的读有效/配对规则和实际采样，以及定向冲突的内部合法观察或结构证明。缺证据时拍有效状态及父层读回义务保持开放。 |
| `SC-OPEN-DELIVERY` | release 无地址/ID/写确认。probe 与 release、refill 均无消费 ready 或 ack。refill 的 512 位全宽由登记槽组合取出，未作 512 位额外登记。见 `SinkC.sv:158-172,1849-1850,1903,3108-3126`。 | 路由目的、接收使能、写提交和实际状态更新不在叶口反馈中。对端缓冲与响应 owner 需明确当前连线及采样合同，并提供父层按同一事务、窗口和复位代际的消费/目的/写入证据或独立结构证明。 |

此闭包未发现可用于上述义务的原生断言语句。RTL2Spec 草案中的 `Assert` 是计划，结构化 `asserted` 是赋值提取记录。后续构建须按库存和端口表核对实际导出形状，任何缺字段、宽度变化或新增字段均回报规格复核，在确认绑定前保留观察缺口。将来的导出若缺字段，不能由默认补零充当实测值。

## DUT 责任、观察边界与主要风险

接收设计文档的 P-* 和 CK-* 为当前快照的派生资料，源码行用于确定实现行为。质量复核、端口表和签名回执支撑材料一致性及静态结构观察。历史实例、根验证草稿、通用 TileLink/Decoupled 名称只供定位，未交付适用于该实例的独立协议和对端合同。`inputs/context/assignment.md:26-33` 与 `COVERAGE-POLICY.json` 约束验证交付。12 条 `inferred` 要求均有静态 RTL 佐证，待取得独立判据及运行证据。8 条 `open` 要求登记待证义务。没有足以把任一硬件行为标为 `confirmed` 的独立输入。

| 派生文档行为和检查线索 | 叶内要求及逆向检查 | 对端义务与证据状态 |
| --- | --- | --- |
| `P-INGRESS`，`CK-INPUT`、`CK-INGRESS`，中文设计 101–115、254–255 | `SC-C-ADMIT`、`SC-C-BEAT`、`SC-C-STORE`。检查资源占用、共享计拍和拍写在入口接受、空泡、背压及复用中的后果。 | 发送方承担编码、阻塞保持和非交织前提，仍待 `OPEN-SINKC-CONTRACT`。奇数短任务 H=0 时物理写当前空槽，末拍描述符却用旧保存槽，需不同槽前态的结构对照和合法性裁定。 |
| `P-TASK`，`CK-TASK`、`CK-TASK-WAIT`，117–131、256–257 | `SC-TASK-FORM`、`SC-TASK-FIELDS`、`SC-TASK-SELECT`。检查描述符生成、可达错误映射和选择接受，覆盖无候选、仅数据、真实等待和不同竞争历史。 | 目标确定 `SC-OPEN-TASK`、`SC-OPEN-ADDR`、`SC-OPEN-META`，后继调度和一致性由目标及父层承担。 |
| `P-PROBE`，`CK-PROBE`，133–147、258 | `SC-PROBE`。保留首拍通知、有效错误位和无通知反例。 | 响应方确立实时字段消费和下游关联，见 `SC-OPEN-ADDR`、`SC-OPEN-DELIVERY`。 |
| `P-RELEASE`，`CK-RELEASE`，149–163、259 | `SC-RELEASE`。检查共享暂存、满槽旁路和同拍 probe 与 release，短拍另作陈旧半拍诊断。 | 父层 release 缓冲负责目标选择和写入，见 `SC-OPEN-DELIVERY`。 |
| `P-READ`，`CK-READ`，165–179、260 | `SC-READ-DATA`、`SC-READ-FREE`。区分数据关联、资源释放与同槽拍有效冲突。 | 读消费者承担有效窗配对，内部优先级与父层采样见 `OPEN-SINKC-OBSERVE`。 |
| `P-REFILL`，`CK-REFILL`，181–195、261 | `SC-REFILL`。检查实时匹配、条件、登记、有效负载和连续通知，单独标记多命中诊断。 | MSHR 与缓冲 owner 承担匹配状态和 ID 生命周期及写入，见 `SC-OPEN-MSHR`、`SC-OPEN-DELIVERY`。 |
| `P-RESET`，`CK-RESET`，197–211、262 | `SC-RESET`。分别核对空闲、半包、积压、已接受待读/写及复位期间的组合行为。 | 取消、采样屏蔽和恢复窗口由系统及对端确定，见 `SC-OPEN-RESET`。独立重放、非法输入响应、flush 和端到端完成口在本叶无对应接口。 |

七个行为族按本层事件和后果归属 12 条候选要求及 8 条开放要求。跨族引用表示共享前提或交接义务。两份 RTL2Spec 文档及其签名附件提供派生线索、静态观察和资料身份。未归入叶级行为的来源单列如下。

| 来源范围 | 处置及承接 |
| --- | --- |
| 生成与版本证据、质量复核的接收状态、历史实例 | `OPEN-BASELINE-PROVENANCE` 跟踪当前父层、生成参数与血缘。工作流接收状态仅属于原文档。 |
| CK/COV/CASE、formal、覆盖与交付计划 | 按关联行为追溯设计检查。实现、运行、证明及覆盖证据由 `OPEN-SINKC-DYNAMIC` 跟踪。 |
| 目标后继调度、响应路由、缓冲实际提交、MSHR 生命周期 | 随各交接行为归属独立合同 OPEN。当前闭包没有父层生产者或消费者源码。 |
| 独立 flush、cancel、replay、专用非法输入应答、端到端完成 | 当前叶口无对应事件或反馈。系统是否需要并由谁承接，保留在生产域、复位和消费合同项。 |

发现新来源、合法域或观察路径变化时，回补原要求和相关引用。来源任务早期输入盘点和运行
历史留在其原始档案。当前运行采用来源任务 order 105 和仓库独立全量两套证据。

| OPEN 项 | 影响及关闭依据/承接 |
| --- | --- |
| `OPEN-BASELINE-PROVENANCE` | 已核对三文件字节及叶级实例；XiangShan/L2 生成负责人需提供本 commit 的父层连接、生成配置/参数和闭包原件，才能确认系统实例与复现。 |
| `OPEN-SINKC-CONTRACT` | 协议及上下游 owner 需提供版本化独立条款或等价接口合同：各 opcode/size/错误字段与地址单位、对齐和能力；多拍不交织、稳定性与接受窗口；MSHR 匹配唯一性/多命中策略；停顿选择、进展前提/界限与复位取消、组合通知/写的消费窗口。未提供前，奇数短拍、交织、多命中等只作标明假设的端口压力，不计合法域正确性。获得本地资料后重启并逐条建立独立判据；现有 RTL 或复刻其模型只能核对一致性，不能消除此 OPEN。 |
| `OPEN-SINKC-OBSERVE` | 读消费者提供有效窗口和配对证据。生产者与叶级设计方分别提供同槽描述符和拍有效位清写的可达性及优先级证据。写入和通知消费方提供父层采样及实际写入证据。各项关闭条件见 `CP-SC-OBSERVE-CONTRACT` 与 `CP-SC-DELIVERY-CONTRACT`。 |
| `OPEN-SINKC-DYNAMIC` | 已取得条件性叶级事务回归和覆盖证据。未导出的内部状态、未执行的 formal 及系统消费者终态仍需适用的观察或证明。 |

## 保留的模型与协议目标

- 保留已启用的 reference model。后续模型用独立条款与外部接受历史建立事务账本，分别记录 C 拍、任务出队、两路组合通知、回读和 refill 的义务。关键 expected 须有独立依据。RTL2Spec 的 CK-INPUT、CK-INGRESS、CK-TASK、CK-TASK-WAIT、CK-PROBE、CK-RELEASE、CK-READ、CK-REFILL、CK-RESET 保留为后续追溯线索。
- 协议检查保留合法准入、阻塞保持与跨拍归属、目标握手、对端采样窗口及复位代际隔离。验证方逐项区分生产者保证、DUT 承诺和消费者责任。实际接受、字段比较、无额外响应以及合法取消分别对账。具体合法域和时间保证按 `OPEN-SINKC-CONTRACT` 取得独立依据后关闭，端口压力与正常域分开统计。

## 覆盖目标与退出约定

- 以 `COVERAGE-POLICY.json:5-15` 为合同：原生 line / branch / toggle **99% / 99% / 90%**；每个正权重功能 cover group、point、cross 默认 **100%**，仅显式验证合同另有规定时例外。保持必验场景与缺口审阅；不删 bin、不降权/降目标、不缩交叉、不擅增排除。按真实观察采样，分别登记 reached、checked、独立依据、完成义务；命中不是检查通过。覆盖缺口按精确选择器区分缺要求、合法场景、观察/实现或有证据的不适用。未证明不可达不作排除；覆盖未闭合原样披露。
- **验证报告交付**允许披露未完成范围，并按证据交付 `FAIL` 或 `INCOMPLETE` 结论。报告逐项列明已检查范围、真实 FAIL/ERROR/XFAIL/SKIP/UNCERTAIN、OPEN、未运行或不可观察的义务、覆盖缺口及影响，记录各项证据、承接方和关闭条件。已执行结论绑定同轮 RTL、原生构建、实际 seed、精确 pytest nodeid、签名运行回执、波形和覆盖。设施 ERROR 先修复和复验，真实 DUT FAIL 保留原始证据并按门禁归因。带缺口的报告仍履行适用的阶段门禁。
- **产品通过**要求当前快照匹配已登记配方且有当前有效的完整原生运行。各必验项须有适用的独立条款、合法接受、实际字段和副作用比较、必要正负对照及逐身份义务结清。所有必验用例须通过，覆盖须达标，必验范围内的失败、不确定项及缺口须关闭。完成账本区分接受、应交付、合法取消及额外响应。进展时限以合同为准。当前最终 Checker 如实保留 `INCOMPLETE`。

<a id="leaf-acceptance-contract"></a>
## 叶级验收合同（增量任务并入）

以下内容原为 `sink-c-leaf-acceptance-v1.md`，SHA-256 为
`84aa9d6fbdb41249ca8a1bd4d7fbd9707f2b784d617593256eb8872aee780477`。
它是 `task-000086` 的历史输入身份；现并入本 DUT 唯一设计规格，原哈希继续用于核对签名任务输入。

2026-12-06，依据任务操作者在本次验证会话中授权选择验收范围，采用本版叶级验收合同。
适用 `public-292ba8ef6 / DefaultConfig`、`l2/sink_c`、
`M-ea8e9bd30415`，XiangShan `292ba8ef6aa8095595a480d08030cbfbd1947259`。
三份 RTL 和原生构建以 [task-000081 交付清单](../../../manifest/sink-c-ucagent-v2.json)
绑定。SinkC.sv 的 SHA-256 为
`f7f37584e04e3a4c7a18523935c3067fff78566c4b5e1ed2b56b2ecd3b64f033`。
原签名 order 105 保留。下列条款是所选叶级范围的新启动输入。引用的源码用于核对适用性，
实现与条款相抵触时，保留实测反例。八项跨模块义务仍由父级及对应生产者/消费者承接。

## 叶级条款

| 需求 ID | 预期与适用域 |
| --- | --- |
| SC-C-ADMIT、SC-C-BEAT、SC-C-STORE | 复位释放后，Release 按一拍、ReleaseData 和 ProbeAckData 按同一 64 字节块的两拍交付。两拍控制字段和身份一致，叶级允许拍间空泡以及停顿。只在沿前 C 握手时计接受；ReleaseData 首拍无空间可等待，已接受首拍的续拍写回同一槽。用不同的半拍数据和竞争前态检查误选槽、漏接和重复接受。保留原用例中的额外编码与字段探针，单列为叶口投影诊断，并单独核对其对正权重分箱的贡献。 |
| SC-TASK-FORM、SC-TASK-FIELDS | Release 或 ReleaseData 的合法末拍登记一个任务。任务保留已接受末拍的源 ID、操作、大小、属性和地址投影，`bufIdx` 对应本地实际槽，`channel=4`、`wayMask=255`。data 类的错误标为 corrupt，无 data 类的相应逻辑编码诊断单列。均在真实目标接受沿比较完整有效负载，不依赖无效载荷；首拍、ProbeAck 路径和无握手作为负对照。 |
| SC-TASK-SELECT | 局部候选由描述符有效决定。一次真实任务接受恰消耗一项，只在接受沿推进仲裁历史。槽 0/1 与 2/3 分组，复位偏高组，两组等待时交替偏好；组内初始低元，低元出队且高元当时待选时给高元下次优先。停顿期间可组合重选，新的显示项没有提交义务。仍须逐 UID 核对首次实接、无提前消费和尾窗结清。 |
| SC-PROBE、SC-RELEASE | 合法 ProbeAck 或 ProbeAckData 的有效拍在沿前通知，比较地址投影、操作和末拍状态。ProbeAckData 只在成对末拍提供整块写通知，按首拍低半、末拍高半比较，放入独立图样检查陈旧数据；实际 MSHR 匹配、目的 ID 和写提交由 Slice 承接。 |
| SC-READ-DATA、SC-READ-FREE | 在任务的实际接收沿启动该槽回读，下一上升沿后比较两半。回收后的槽能接收下一笔完整两拍，并交付该笔新数据。相邻与延后一沿复用均须真实检查，包括带空泡的配对前史和随后的槽占用控制。首拍数据不得被旧任务清拍丢弃，下一拍不得错配或漏接，完整新任务恰好回读一次。局部有效位与物理数据分别观察并记录，最终以实际接受、数据及 UID 守恒裁定其叶级影响。 |
| SC-REFILL | 在 ReleaseData 真实接受沿取当前有效且允许嵌套的匹配项。约定的叶级正常刺激为零命中或一个 `set,reqTag` 匹配。零命中无写通知，单命中下一稳定窗给对应槽 ID 和整块数据；匹配但未接受及错 key 为负对照。实际分配互斥和多命中可达性留在父级义务，保留异常候选。 |
| SC-RESET | 静默输入条件下复位清除旧拍史、未交接本地描述符和带有效的流水通知。复位释放后新事务使用新代际，检查半包、排队任务、已交接任务的本地观测以及新流量。系统输入门控、已交接者的终态和跨模块取消由父级验证。 |

## 旧 ID 的交接与关闭条件

| 历史场景或候选 | 需完成的验证或处置 |
| --- | --- |
| S-SC-INPUT-CONTRACT、S-SC-SHORT-TASK、S-SC-SHORT-RELEASE、SR-SC-SHORT-TASK、SR-SC-SHORT-RELEASE | 将正常成对比较映射回原叶级覆盖。DCache C 发送方和 Slice 继续证明本基线许可、块大小、保持、不交织和真实交付。短 data 拍是否生产可达仍待核实。若找到合法短拍，保留候选并执行短拍与成对的对照。 |
| S-SC-TASK-CONTRACT、SR-SC-STALLED-TASK | 用现有等待场景比较真实接受和等待时的组合重选。Slice/RequestArb 负责证明 C 任务进入 s2 的资格和后续推进，保留目录与其他任务造成背压的控制。 |
| S-SC-ADDR-CONTRACT、S-SC-META-CONTRACT | 叶级继续比较地址投影、字段常量、动态字段和源 ID。Slice/MainPipe/请求消费者负责银行地址重拼、字段适用性和实际消费。 |
| S-SC-OBSERVE-CONTRACT、S-SC-SAME-DESC、S-SC-SAME-BEAT、SR-SC-SAME-BEAT | 复用相邻和延后用例补同窗信号对照，单列内部有效位差异。同槽描述符冲突关联短拍生产域。父级对齐实际接收 UID、s3 使用条件和后继数据消费。 |
| S-SC-MSHR-CONTRACT、S-SC-MULTI-HIT、SR-SC-REFILL-MULTI-HIT | 保留零、单命中及 ID 负对照。MSHRCtl/分配与回收路径负责证明多匹配是否可达；只有实际适用规则支持时才对多命中给产品应答。禁止用 MSHRBuffer 其他仲裁断言代替此项唯一性证明。 |
| S-SC-DELIVERY-CONTRACT | 比较叶口三类有效通知、数据、相位。Slice 的 MSHRCtl、releaseBuf、refillBuf 分别承接匹配、真实写使能、ID 和提交，检查同沿多写及直接消费者。 |
| S-SC-RESET-CONTRACT、S-SC-RESET-DRIVEN、S-SC-SYSTEM-TERMINAL | 保留静默复位的原检查。Slice 和系统复位负责有输入的复位边界、上下游门控和已交接 UID 的实际终态。 |

上述八组父级合同对应原设计规格的八个 OPEN 需求。须在可执行的
叶级规格中把每个旧 ID 映射到有证据的叶级后继或在父级合同登记的义务。父级义务保持
OPEN，原回执和原判据保留。叶级适用且尚无证据的风险须继续补测和裁定。

## 已取得的新增证据

- XSCache 锁定提交 `a041f0750e8aa2a831298977e3fac3fbdde7c93b` 的
  `src/main/scala/coupledL2/SinkC.scala:32–43,65–67,149–192` 记录了 Release/
  ProbeAck 的分流、对整块两拍的设计假设以及数据路径。它说明设计意图，DCache 实际能发
  什么仍需发送方证据。
- 同提交 `Slice.scala:99–123,142–178` 和锁定 RTL `Slice.sv:2287–2438,
  4764–4777,7587–7589,9084` 对应出任务到 RequestArb、回读到 MainPipe、ProbeAck
  到 MSHRCtl，以及两类缓冲写。releaseBuf ID 由 MSHRCtl 的匹配结果提供。
  `RequestArb.scala:136–197` 区分组合候选和实际 `sinkC.fire`。
  `MSHRCtl.scala:126–153,187–188` 是 ProbeAck 匹配和 releaseBuf ID 路径，
  与 SinkC 产生 refill 通知所用的匹配不同。
- 从 order 105 下保存的两个 `test_free_reuse` FST 读取内部信号。相邻首拍在
  FST 刻度 19 被接受，沿前延迟清拍指向槽 2，沿后 `beatValids_2_0/1=00`；
  延后首拍的刻度 19 没有清拍资格，沿后有效位为 `10`（低位列在前）。
  两例低半数据均实际写入，刻度 21 完成高半后分别为 `01` 和 `11`，
  原用例的两半回读均通过。相邻和延后波形 SHA-256 分别为
  `e55a1e56dcca13ca19706573f8166f047d43c3b4da97bd8f24d92b7a517b10c8` 与
  `e787922f7fa861525ad2d5d7d8b1ca729ad3d233cc64b5d4279a9f568e3642b2`。
  两份 FST 未被原回执逐件签名。将此作为已定位的物理现象，须在增量运行中把确切观测
  随受管定向用例记录。它不能单独裁定生产可达性或预期优先级。
- 有效位读者的结构判断可缩小动态观测范围。SinkC.sv:517–520 将两半有效与描述符有效
  合并成占用，:582 的续拍 ready 由拍史放行，:920–923 的续拍写使用已保存的槽号。
  因此仅改变低半有效位，在不交织的配对候选前史里，可以改变首末拍之间的占用显示，
  但该前史的续拍仍有 ready 并写同一槽。末拍使高半有效且登记描述符，两种占用状态
  随后会合。应加拍间空泡和后续满槽控制，检查该解释的作用边界；不据此推广到短拍和
  父级复位行为。

## 验收门槛

每组功能覆盖 100%，原生行、分支、翻转维持 99/99/90。
保留现有 145 个计分分箱及其原始命中。若批准的合法域影响计分资格，逐项记录历史
判据、证据等级和受检后继，由真实场景取得命中。单独核对定向、当前签名全量、原生
逐点审阅和最终 Checker 的 `ok=true`、`verification_status=PASS`。
此合同面向叶级范围，父级端到端结论依其自己的版本化合同行为和实际观测发布。
