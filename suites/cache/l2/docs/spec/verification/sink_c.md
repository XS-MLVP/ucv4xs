
# sink_c 验证规格

## 范围与依据

本规格细化 `l2/sink_c`（原生 top `SinkC`）在 `public-9b0eeb0a5 / DefaultConfig` 下的验证场景与行为矩阵。当前 `UTProject(action="inspect")` 返回 `document_mode=derive`、`documents={}`，没有可在本轮升级为 `confirmed` 的独立协议、C producer、任务消费者、MSHR 或系统复位合同。因此，[设计规格](../design/sink_c.md) 中的 12 条 `inferred` 功能要求只形成待执行候选场景，8 条 `open` 要求及其诊断保持 `gap` 或 `deferred`。

本阶段只建立计划、独立比较方向、硬件完成义务和残余范围，不填写尚未执行的 `pass/fail`。`planned` 不等于 PASS；后续动态运行必须绑定当前基线的构建、具体节点、采样窗口和真实结果。历史工程的场景只作为结构参考，其旧构建、旧收据、旧覆盖和 PASS 不构成当前基线证据。

## 硬件事务与采样

| 生产者或消费者 | 实际端口与生效条件 | 检查窗口与完成义务 |
| --- | --- | --- |
| C producer | 驱动 `io_c_valid` 及 `io_c_bits_{opcode,param,size,source,address,data,corrupt}`。DUT 在 `io_c_valid && io_c_ready` 的上升沿接受一拍；受阻时 producer 持稳 valid 与整拍字段。 | `N-` 为上升沿 N 前的稳定组合快照，`N+` 为该沿更新后的快照。每拍按 `io_c_valid && io_c_ready` 记入外部 UID 账本；无握手不推进。 |
| Task consumer | 驱动 `io_task_ready`。DUT 输出 `io_task_valid` 与全部 98 个 `io_task_bits_*`；仅在 `io_task_valid && io_task_ready` 的上升沿交接描述符。 | 每个 `N-` 比较 valid、ready、`bufIdx` 与完整 payload。valid 但无 ready 只记录等待，不消费 UID；一次握手只能结清一个已登记 UID。 |
| MSHR provider | 驱动 16 路 `io_msInfo_{0..15}_{valid,bits_blockRefill,bits_set,bits_reqTag}`。状态是无握手的实时电平，DUT 在任务接受沿 E 前采样。 | E 前保存全 16 路状态，并与选中任务的 set/tag、opcode 和 blockRefill 独立关联；E 后的外部变化不得倒推 E 前匹配结果。 |
| Response consumer | 面对 `io_resp_valid`、`io_resp_set/tag` 和 `io_resp_respInfo_{opcode,param,last,denied,corrupt}`。该通知是当前拍组合传播，没有 ready/ack。 | 在有效通知的 `N-` 比较全字段；叶口有效不等于父层已经消费。父层目的、采样和提交由 `S-SC-DELIVERY-CONTRACT` 承接。 |
| Release buffer | 面对 `io_releaseBufWrite_valid` 与 512 bit `io_releaseBufWrite_bits_data_data`。该通知在 opcode 5 末拍的 `N-` 组合出现，没有地址、ready 或 ack。 | 两半按高半当前拍、低半已接受首拍暂存比较；每个正常 opcode 5 事务恰产生一个末拍通知。父层写入提交保持开放。 |
| Read consumer | 面对 `io_bufResp_data_0/1` 两路 256 bit 数据。接口没有独立 valid、槽标签或 ack；数据按任务接受历史在 E+1 稳定窗关联。 | E 前记录被接受的 `bufIdx` 与 UID，E+1 后按外部 UID 比较两半；输出变化本身不形成读事件。有效窗口和消费配对由 `S-SC-OBSERVE-CONTRACT` 承接。 |
| Refill buffer | 面对 `io_refillBufWrite_valid`、8 bit `bits_id` 和 512 bit `bits_data_data`。通知由真实 opcode 7 任务接受登记，E 后稳定窗观察；没有 ready/ack 或明确目的索引。 | E 前记录全 16 路 MSHR、任务接受和槽数据，E+ 比较 valid、全 8 bit ID 与 512 bit 数据；父层写入和 ID 生命周期保持开放。 |
| System reset driver | 驱动 `clock` 与高有效 `reset`。候选主状态在 reset 断言时异步清除；组合 resp/release 未被 reset 直接门控，读回和 refill 元数据流水也不在异步复位块内。 | 分别观察复位前、沿间异步传播、静默沿和释放后新代际。合法输入静默、最小脉宽、取消/完成和组合屏蔽须由 `S-SC-RESET-CONTRACT` 确认。 |

## 行为等价类与结果域

下表先按行为族和结果域处置有限矩阵；复杂状态空间不要求全笛卡尔积，但每个高风险交叉都必须有定向场景或明确缺口。

| 行为族 | 正常完成 | 历史、背压与边界 | 错误、父层或未确认结果域 |
| --- | --- | --- | --- |
| C 入口准入 | `planned`：空到满、任务续拍、非任务旁路 | `planned`：满槽等待、恢复、MSHR 正交对照 | `gap`：合法编码、对齐、保持、交织及短拍由 `S-SC-INPUT-CONTRACT` / `S-SC-SHORT-TASK` 承接 |
| 拍历史与槽数据 | `planned`：连续、插空、未握手与两半保存 | `planned`：四槽分配、保存槽续拍、其他槽并行释放 | `gap`：奇数短拍与跨拍变控制合法性待 C producer 合同 |
| 任务形成与字段 | `planned`：偶数单拍、奇数两拍、全 98 字段投影 | `planned`：停顿稳定、他槽并发、无握手零登记 | `gap`：地址补接、元数据业务义务及目标保持/公平由三个 open 场景承接 |
| 两级任务仲裁 | `planned`：0/1/2/4 候选、组内与组间接受历史 | `planned`：背压不消费、停顿中新增候选、无候选 | `gap`：消费者保持、排序、公平和进展上界未确认 |
| Probe 响应 | `planned`：非任务有效拍全字段投影 | `planned`：首末拍、空泡、满槽、任务类负对照 | `gap`：父层目的、采样和实际消费未确认 |
| Release 写 | `planned`：两拍低高半拼接、同拍 probe | `planned`：空满槽、间隔、未握手与非 5 负对照 | `gap`：无配对短拍及父层写提交未确认 |
| 任务后回读与释放 | `planned`：E+1 两半、连续/间隔接受、满槽恢复 | `planned`：他槽并行写、紧邻或延后同槽复用 | `gap`：读有效/槽身份、同槽清写优先级及内部观察未确认 |
| MSHR 匹配与 refill | `planned`：零/单命中、逐条件失配、连续通知 | `planned`：接受前状态变化、接受后扰动、无接受撤销 | `gap`：多命中、ID 生命周期、目的和实际提交未确认 |
| 复位 | `planned`：空闲、半包、在途流水、新代际隔离 | `planned`：异步断言、静默沿、释放后新 UID | `gap`：复位期有效输入、组合门控、取消/完成；系统终态为 `out-of-domain` |

当前声明范围内没有“其他”或未分类输入：C 非任务/任务族、MSHR 状态、复位以及三类通知均已归类。上游地址重拼、元数据消费者和系统级 flush/cancel/replay 不属于叶级可独立观察范围，已分别关联到 open 场景或 `out-of-domain` 承接，不借缺资料扩大合法输入域。

## Oracle 与区分性控制

| 依据 | 独立性边界 | 可区分正误的样本 |
| --- | --- | --- |
| O1：外部 UID、全宽地址、数据两半和错误位账本 | 由 producer 输入侧建立，不读取 DUT 内部状态；它提供身份与图样，但不能单独确认协议合法性。 | 两半取可区分图样，使低/高半互换、旧暂存、错槽或错 UID 必然产生不同观察。 |
| O2：实际 C/T 握手与预定槽历史 | 仅根据 `io_c_valid && io_c_ready`、`io_task_valid && io_task_ready` 和已接受的准入前提维护账本。 | 受阻拍不计接受；错误算法若按 valid 计数、提前推进拍历史或把停顿当作消费，将与账本分歧。 |
| O3：独立 MSHR lane 与任务键 | lane、set、tag、valid、blockRefill 由外部固定向量给定，不取 DUT 输出。 | 单命中、逐项失配、零命中及接受后扰动可区分“读取 E 前状态”与“读取 E 后状态”、漏匹配及错 ID。 |
| O4：当前设计规格中的 `inferred` 候选 | 来源是当前 RTL 结构刻画，不能提升为 confirmed 协议 oracle。 | 候选规则与显式错误算法成对比较，例如满槽误接收、保存槽丢失、低半旧值、忽略 E+1 释放或按 stall 消耗候选。 |

对 active 场景，`expected` 是当前候选合同下的可区分预测；运行失败可以暴露候选规则或 RTL 行为差异，但在取得独立协议前不能仅凭 RTL 同答把候选升级为确认语义。对 open 场景，当前不运行并宣称正确，先由相应 owner 提供同版本合同、父层连线或允许的内部观察证据，再决定改为 active、补缺陷或保留 out-of-domain。

## 定向抽样策略

不展开所有字段值、所有 16 路 MSHR 组合和全部多拍时序的笛卡尔积。固定采用以下组合原则：

- 入口以占用 0、1、3、4、续拍和非任务旁路为边界，再在相同入口历史上正交改变 MSHR，验证准入与匹配解耦。
- 槽数据使用至少四个互不相同的 256 bit 半块；组合覆盖最低空槽、首拍保存槽、他槽并行释放和 E+1/E+2 复用，避免只测连续同槽。
- 仲裁覆盖单候选、组内双候选、跨组三/四候选以及复位后和真实接受后的历史差异；停顿中加入候选用于区分组合重选和接受后历史推进。
- 字段投影以可区分的 set、tag、off、opcode、param、size、source、bufIdx 和错误位组合为主；每个真实任务仍比较全部 98 个公开字段，常值字段的业务适用性保持 open。
- refill 先覆盖零命中、16 个单路命中的边界与逐条件失配，再覆盖连续接受和接受后扰动；多命中不在合同确认前冒充合法功能刺激。
- 复位覆盖空闲、半包、满槽排队和刚接受 refill 四类前态；复位期仍驱动有效输入只作为 open 诊断，不混入静默复位候选的通过结论。

## 结构化场景与矩阵

以下 `behavior_matrix` 记录计划或缺口，`scenarios` 给出硬件刺激、预期、oracle、完成义务和状态。所有 active 项均为待执行计划，不包含本轮 PASS。

```yaml
kind: verification
dut: sink_c
behavior_matrix:
  - scenario: S-SC-ADMIT-LEVEL
    outcome: 空到满的准入边界且不受 MSHR 匹配影响
    status: planned
  - scenario: S-SC-ADMIT-FULL-PATH
    outcome: 满槽阻塞新任务但允许续拍与非任务旁路
    status: planned
  - scenario: S-SC-BEAT-HISTORY
    outcome: 连续、空泡和未握手不错误推进拍历史
    status: planned
  - scenario: S-SC-STORE-HALVES
    outcome: 首拍保存槽与两半数据在续拍和并行释放下保持归属
    status: planned
  - scenario: S-SC-FORM-HANDOFF
    outcome: 合格末拍登记一个任务且停顿、首拍和旁路零登记
    status: planned
  - scenario: S-SC-FIELDS-PROJECTION
    outcome: 任务握手时 98 个字段全宽投影及停顿稳定
    status: planned
  - scenario: S-SC-SELECT-ELIGIBILITY
    outcome: 仅已登记描述符参与选择并在一次真实握手消费
    status: planned
  - scenario: S-SC-SELECT-LOCAL
    outcome: 组内选择由真实接受时的候选与历史决定
    status: planned
  - scenario: S-SC-SELECT-GLOBAL
    outcome: 复位和单双组接受后的跨组选择
    status: planned
  - scenario: S-SC-WAIT-HISTORY
    outcome: 停顿和无候选不消费 UID 且不推进仲裁历史
    status: planned
  - scenario: S-SC-PROBE-PROJECTION
    outcome: 非任务有效拍的组合响应及任务类负对照
    status: planned
  - scenario: S-SC-RELEASE-PAIR
    outcome: 正常两拍低高半拼接且每事务一次 release 通知
    status: planned
  - scenario: S-SC-READ-PIPE
    outcome: 任务接受后 E+1 两半回读及连续接受窗口
    status: planned
  - scenario: S-SC-FREE-FULL
    outcome: 满槽任务接受后无拍与有拍槽的释放时机
    status: planned
  - scenario: S-SC-FREE-OTHER
    outcome: 释放旧槽与另一槽首末拍写入并行
    status: planned
  - scenario: S-SC-FREE-REUSE
    outcome: 刚释放槽的紧邻或延后复用及新数据读取
    status: planned
  - scenario: S-SC-REFILL-LIVE
    outcome: 接受沿前 MSHR 状态决定通知且接受后变化不追溯
    status: planned
  - scenario: S-SC-REFILL-QUAL
    outcome: 零命中、16 路单命中和逐条件失配
    status: planned
  - scenario: S-SC-REFILL-STREAM
    outcome: 连续任务接受的逐沿 refill 通知与撤销
    status: planned
  - scenario: S-SC-RESET-QUEUE
    outcome: 空闲与满槽积压的异步清理和新代际恢复
    status: planned
  - scenario: S-SC-RESET-HALF
    outcome: 半包复位后新代际首末拍归属与旧暂存隔离
    status: planned
  - scenario: S-SC-RESET-INFLIGHT
    outcome: 刚接受任务及 refill 流水与下一复位代际隔离
    status: planned
  - scenario: S-SC-INPUT-CONTRACT
    outcome: C producer 合法编码、地址、保持、拍归属和错误终态
    status: gap
    reason: 缺 C producer、总线与 L2 owner 的同版本合同和实际送达证据
  - scenario: S-SC-SHORT-TASK
    outcome: 奇数短任务的控制语义、写槽和登记槽
    status: gap
    reason: 奇数短拍合法性及允许前态未确认，不能把端口压力当作合法功能反例
  - scenario: S-SC-TASK-CONTRACT
    outcome: 目标停顿保持、排序、公平、进展和消费时序
    status: gap
    reason: 缺任务消费者合同和父层后继完成证据
  - scenario: S-SC-ADDR-CONTRACT
    outcome: 完整地址、缺失银行位及响应身份补接
    status: gap
    reason: 缺地址单位和 join key 合同及当前父层补接观察
  - scenario: S-SC-META-CONTRACT
    outcome: 98 个任务字段的业务义务和无义务证明
    status: gap
    reason: 缺任务类型定义、实际读者和父层字段消费证据
  - scenario: S-SC-OBSERVE-CONTRACT
    outcome: 读回有效、槽身份、清写优先级和 refill 数据读取索引
    status: gap
    reason: 公开端口缺少读 valid、槽标签和内部清写观察，且读消费合同未确认
  - scenario: S-SC-SAME-DESC
    outcome: E 同槽描述符清除与新登记同沿优先级
    status: gap
    reason: 合法可达性、优先级合同和允许的内部或结构证据尚未确认
  - scenario: S-SC-SAME-BEAT
    outcome: E+1 同槽延迟清拍与新首拍置位同沿优先级
    status: gap
    reason: 合法可达性、优先级合同和拍有效内部观察尚未确认
  - scenario: S-SC-MSHR-CONTRACT
    outcome: MSHR 分配互斥、ID 编码、生命周期和父层落点
    status: gap
    reason: 缺 MSHR 与 refill owner 的分配、回收和目的映射合同
  - scenario: S-SC-MULTI-HIT
    outcome: 多路匹配的合法性和 ID 组合语义
    status: gap
    reason: 是否允许匹配集合重叠及多命中应如何编码未确认
  - scenario: S-SC-DELIVERY-CONTRACT
    outcome: probe、release、refill 的目的、采样、提交与取消
    status: gap
    reason: 三类通知均无叶级 ready/ack，缺父层消费和写提交证据
  - scenario: S-SC-RESET-CONTRACT
    outcome: 合法复位窗口、组合门控和在途取消或完成
    status: gap
    reason: 缺系统复位合同和上下游实际取消、消费或提交证据
  - scenario: S-SC-SHORT-RELEASE
    outcome: 无配对首拍的 opcode 5 短拍及旧暂存语义
    status: gap
    reason: 缺配对错误合同和 release owner 对允许域及终态的定义
  - scenario: S-SC-RESET-DRIVEN
    outcome: reset 有效期间组合 resp/release 对有效输入的传播
    status: gap
    reason: 系统与接收方尚未确认复位期输入许可、屏蔽及消费规则
  - scenario: S-SC-SYSTEM-TERMINAL
    outcome: 系统级 flush、cancel、replay 和端到端完成确认
    status: out-of-domain
    reason: 当前叶级没有专用端口或完成反馈，由系统集成与终端消费者承接
scenarios:
  - id: S-SC-ADMIT-LEVEL
    requirement: SC-C-ADMIT
    stimulus: >-
      系统完成静默复位后，task consumer 保持 io_task_ready=0。C producer 依次以不同 UID 和地址接受四个单拍 Release 任务，建立占用 0 至 4；C 受阻时持稳原拍。分别在占用 1 和 4 时尝试 ReleaseData 首拍，并正交设置 MSHR provider 的零匹配和单路匹配，恢复 task ready 后补齐已接受首拍的末拍。
    expected: >-
      在占用 0、1、2、3 时新任务获得 io_c_ready，在占用 4 且无已保存续拍时被拒绝；对同一入口历史改变 MSHR 不改变 ready 或握手。恢复后每个已登记 UID 恰交付一次。
    oracle: >-
      外部 C 输入、UID 与接受历史账本，加上当前 design/sink_c.md 的 SC-C-ADMIT inferred 候选；协议合法性仍未 confirmed。
    completion: >-
      C producer 在每个 N- 比较 io_c_ready，并以 io_c_valid && io_c_ready 的上升沿确认接受；task consumer 在每次 T 握手前核对 UID。受阻拍在首次有效许可后恰接受一次，全部已接受任务经真实 T 握手结清，尾窗无额外任务。
    status: active
  - id: S-SC-ADMIT-FULL-PATH
    requirement: SC-C-ADMIT
    stimulus: >-
      task consumer 保持 io_task_ready=0。C producer 接受三个单拍 Release，再接受一个 ReleaseData 首拍占第四槽并提交同控制末拍；随后在满槽状态尝试 ProbeAck 与两拍 ProbeAckData，同时持稳一个新 Release 直到槽释放后获准。
    expected: >-
      ReleaseData 首拍计入容量，其续拍在满槽时仍获准；非任务 ProbeAck/ProbeAckData 旁路准入且不增加或替换任务候选；满槽新 Release 等待，释放后只接受一次。
    oracle: >-
      外部 C/T 接受账本、固定槽前史和 design/sink_c.md 的 SC-C-ADMIT inferred 候选；不是 confirmed producer 合同。
    completion: >-
      C producer 逐沿核对续拍、旁路和新任务的 io_c_ready 与真实握手；task consumer 在恢复后比较四条旧 UID、bufIdx 与新任务 UID，排空并检查无重复。旁路通知只在独立 probe/release 场景计其功能义务。
    status: active
  - id: S-SC-BEAT-HISTORY
    requirement: SC-C-BEAT
    stimulus: >-
      在静默复位后，C producer 对相同控制的 ProbeAckData 分别提交相邻两拍与中间插入 io_c_valid=0 空泡的两拍；另构造满槽阻塞后恢复接受的 ReleaseData 两拍。每个受阻首拍保持控制不变，并保留单拍 Release 作为历史对照。
    expected: >-
      正常两拍的首拍和末拍分别表现为未末拍与末拍；空泡及未接受拍不推进拍历史。ReleaseData 首拍不登记任务，末拍登记；ProbeAckData 首拍无 release 写，末拍产生对应末拍通知。
    oracle: >-
      外部拍序列账本和 design/sink_c.md 的 SC-C-BEAT inferred 候选；size 编码与两拍合法性仍随 OPEN-SINKC-CONTRACT。
    completion: >-
      response consumer 在 N- 比较 io_resp_valid 与 last，release buffer 在 N- 比较 io_releaseBufWrite_valid，task consumer 比较首拍后无候选和末拍后登记。每个接受拍恰归入一个事务，无效窗无额外通知或任务。
    status: active
  - id: S-SC-STORE-HALVES
    requirement: SC-C-STORE
    stimulus: >-
      task consumer 停顿并保持四槽可区分图样。C producer 用互不相同的 256 bit 两半构造多个 ReleaseData：首拍选择当前最低空槽并保存，随后释放较低槽或并行释放其他槽，再提交同 UID 续拍。另加 ProbeAck、未握手首拍和满槽阻塞作为无任务写对照。
    expected: >-
      ReleaseData 首拍保存的物理槽在续拍时保持不变，低半与高半按各接受沿归属同一 UID；他槽释放不改变保存槽。偶数任务、非任务和未握手拍不登记数据槽。
    oracle: >-
      外部 UID 与 256 bit 两半图样、实际 C/T 握手历史和 design/sink_c.md 的 SC-C-STORE inferred 候选。
    completion: >-
      C producer 核对 ready 与首末拍接受，task consumer 在真实握手前比较 bufIdx 和身份，read consumer 在对应 E+1 稳定窗比较 io_bufResp_data_0/1。全部合法任务两半结清且无槽串写；同槽清写冲突另见 gap 场景。
    status: active
  - id: S-SC-FORM-HANDOFF
    requirement: SC-TASK-FORM
    stimulus: >-
      task consumer 先停顿，C producer 分别提交单拍 Release、完整两拍 ReleaseData、ProbeAck、ProbeAckData 首拍以及未握手输入。随后持有一个低槽旧 Release，在另一槽提交 ReleaseData 末拍，并在同沿允许 task consumer 接受旧项。
    expected: >-
      仅合格任务末拍增加一个描述符；偶数任务使用新槽，奇数任务沿用首拍保存槽；首拍、旁路、未接受和停顿不登记。不同槽的旧任务接受不吞掉新 UID。
    oracle: >-
      外部已接受/已交付 UID 账本、预定槽历史和 design/sink_c.md 的 SC-TASK-FORM inferred 候选。
    completion: >-
      逐沿比较 C 与 T 握手，task consumer 在真实 T 握手前核对 bufIdx、sourceId 和主字段。排空后每个合格末拍恰对应一个 T 接受，无额外任务；E 同槽冲突不混入本场景。
    status: active
  - id: S-SC-FIELDS-PROJECTION
    requirement: SC-TASK-FIELDS
    stimulus: >-
      使用不同 UID 的实际 Release/ReleaseData 末拍改变 48 bit address、source、opcode、param、size、corrupt 和槽选择。task consumer 在旧描述符有效时保持 io_task_ready=0，C producer 再驱动另一 UID 的不同输入，随后释放 task ready 接受旧项。
    expected: >-
      真实任务握手时比较全部 98 个 io_task_bits_*。候选投影为 set=address[17:8]、tag=address[47:18]、off=address[5:0]、零扩 opcode、param、size、sourceId、bufIdx、channel=4、wayMask=255，并按候选错误映射核对 denied/corrupt；常值和其余字段的实际业务义务保持 SC-OPEN-META。
    oracle: >-
      外部 C 字段账本、固定槽历史、逐字段宽度清单和 design/sink_c.md 的 SC-TASK-FIELDS inferred 候选；不是 confirmed 元数据 oracle。
    completion: >-
      每个真实 T 握手前在同一 N- 采集并比较全部 98 字段，确认后续输入未改写等待中的描述符。无效或仅 valid 无 ready 的负载不形成事务；逐 UID 排空，剩余字段业务义务保留 open。
    status: active
  - id: S-SC-SELECT-ELIGIBILITY
    requirement: SC-TASK-SELECT
    stimulus: >-
      task consumer 保持 io_task_ready=1。C producer 从空闲发送一个 ReleaseData 首拍并停顿一沿，再发同 UID 末拍；MSHR provider 对相同任务键分别给零匹配和单路匹配，重放相同 C/T 排程。
    expected: >-
      无候选或仅有数据首拍时 io_task_valid=0，即使 MSHR 匹配也不产生任务；合格末拍登记后，描述符参与一次选择并在真实握手交付一次。
    oracle: >-
      外部 UID、固定槽和接受历史账本，加上 design/sink_c.md 的 SC-TASK-SELECT inferred 候选。
    completion: >-
      task consumer 比较空、仅首拍和登记后的 io_task_valid；在 E- 比较 bufIdx 与主字段，握手后检查无额外任务。伴随回读和 refill 分别在对应窗口结清。
    status: active
  - id: S-SC-SELECT-LOCAL
    requirement: SC-TASK-SELECT
    stimulus: >-
      使用不同 UID 的单拍 Release 建立低组槽 0/1 与高组槽 2/3 的竞争。先在低组接受一项，再将高组安排为已等待和同沿才登记两种历史；重填被接受组后继续竞争。另让另一组真实握手，检查是否改变被选组内部历史。
    expected: >-
      在当前 inferred 仲裁候选中，组内选择由该组尚未接受的真实竞争历史和候选存在性决定；目标背压不推进历史，一次真实握手只消费一个槽，另一组接受不改变本组候选账本。
    oracle: >-
      外部预定槽/UID 账本与 design/sink_c.md 的 SC-TASK-SELECT inferred 候选；停顿保持和公平仍由 SC-OPEN-TASK 承接。
    completion: >-
      每个 N- 比较 io_task_valid、io_task_ready、bufIdx 与 UID，只在真实握手结清候选。逐项排空所有登记 UID，记录组内候选变化与任何意外额外握手。
    status: active
  - id: S-SC-SELECT-GLOBAL
    requirement: SC-TASK-SELECT
    stimulus: >-
      复位后使用不同 UID 的单拍 Release 建立三候选、先接受孤立低组后建立同形候选，以及四槽全满三类前史；候选已登记后保持 task ready=0，再放行真实 T 握手直至排空。
    expected: >-
      在当前 inferred 候选中，复位后的跨组偏好、真实接受后的下一次组偏好以及四槽全满时的逐项选择均按外部接受历史确定；停顿本身不消费候选。
    oracle: >-
      外部候选账本、复位代际、真实握手历史和 design/sink_c.md 的 SC-TASK-SELECT inferred 候选。
    completion: >-
      task consumer 在每次 T 握手前比较 bufIdx 与 UID，冻结的等待窗零接受；排空后每个登记 UID 恰交付一次。公平和进展上界不得由本场景推断为 confirmed。
    status: active
  - id: S-SC-WAIT-HISTORY
    requirement: SC-TASK-SELECT
    stimulus: >-
      使用不同 UID 的单拍 Release 建立组内双候选、复位后双组候选以及已形成偏好的空候选历史。分别增加或删除稳定且 io_task_ready=0 的等待沿，并在停顿中加入另一组新候选，随后恢复 ready 完成握手。
    expected: >-
      所有等待沿和无候选沿不形成任务接受；恢复后的首个真实接受依据当前候选与之前真实接受历史确定。停顿中加入候选可以改变组合选择，但不消耗旧候选。
    oracle: >-
      外部候选/接受账本和 design/sink_c.md 的 SC-TASK-SELECT inferred 候选；消费者等待保持和进展仍为 open。
    completion: >-
      每个 N- 比较 io_task_valid、ready、bufIdx 与 UID；等待沿不结清 UID，恢复后在真实握手逐项结清。若等待期发生意外接受则保留首差异，不把等待上限或公平写成 PASS。
    status: active
  - id: S-SC-PROBE-PROJECTION
    requirement: SC-PROBE
    stimulus: >-
      在空槽、满槽且 task ready=0 时，C producer 发送非任务 opcode 0/1/4/5 的有效拍，覆盖首末拍、不同 address/param/source/size 与 corrupt 正反例，并插入无效拍和任务类 opcode 对照；两拍类型覆盖相邻与空泡。
    expected: >-
      每个有效非任务拍在当前 N- 产生一次 io_resp_valid，字段按当拍输入和拍历史投影；任务类与无效输入不产生响应。叶口 valid 只表示组合通知，不代表父层已消费。
    oracle: >-
      外部 C 拍与错误位账本、拍历史以及 design/sink_c.md 的 SC-PROBE inferred 候选；响应消费者合同仍 open。
    completion: >-
      response consumer 在同一 N- 比较 io_resp_valid、set/tag、opcode、param、last、denied、corrupt，并核对任务类/无效拍无额外 valid。每个合法候选非任务拍恰有一个预期窗口；父层消费由 S-SC-DELIVERY-CONTRACT 承接。
    status: active
  - id: S-SC-RELEASE-PAIR
    requirement: SC-RELEASE
    stimulus: >-
      在空槽与满槽前史下，C producer 对 opcode 5 发送两拍 L/U，两半为不同 256 bit 图样，控制一致；在间隔例插入 io_c_valid=0 且 data 改变的拍。另在正常 opcode 7 两拍和独立下一组 opcode 5 之间重放，确认暂存更新边界。
    expected: >-
      正常两拍均按 C 握手接受且不登记任务。首拍无 release 写，末拍组合 io_releaseBufWrite_valid=1，512 bit 数据为当前高半 U 与已接受首拍低半 L 的拼接；同拍仍产生 probe 响应。opcode 7 不产生 release 通知。
    oracle: >-
      外部两半图样、C 接受历史与 design/sink_c.md 的 SC-RELEASE inferred 候选；短拍和父层提交不在此确认。
    completion: >-
      release buffer 在同一 N- 比较 valid 与有效时完整 512 bit 数据，response consumer 比较同拍 probe，C producer 核对握手，task consumer 核对无新任务。每个正常 opcode 5 事务恰一次末拍通知，负窗无额外写。
    status: active
  - id: S-SC-READ-PIPE
    requirement: SC-READ-DATA
    stimulus: >-
      先真实交接一个完整 ReleaseData X 建立观察前态，再接受两组不同两半图样的 ReleaseData A/B。分别安排 A/B 连续接受、中间插入空泡以及夹入无数据 Release，所有 UID 和数据由 C producer 输入侧给定。
    expected: >-
      若任务在 E 接受，E+ 稳定窗仍可为前一 UID，E+1 上升沿后的稳定窗给出该 UID 的两路 256 bit 数据；连续接受逐沿保留各自 E+1 配对。无数据任务窗口不赋予新的读事务含义。
    oracle: >-
      外部 UID 与两半图样、真实 T 接受账本和 design/sink_c.md 的 SC-READ-DATA inferred 候选；有效窗口合同仍 open。
    completion: >-
      task consumer 在 E- 核对 UID 与 bufIdx，read consumer 在 E+、E+1 及必要的后续稳定窗比较 io_bufResp_data_0/1。每个带数据 UID 恰有一组对应两半且无串槽；读有效和父层消费保持 S-SC-OBSERVE-CONTRACT。
    status: active
  - id: S-SC-FREE-FULL
    requirement: SC-READ-FREE
    stimulus: >-
      用单拍 Release 或完整 ReleaseData 填满四槽，分别使预定出队槽为无拍项和带两拍项。C producer 持稳一个新 Release，task consumer 只在 E 放行旧项，随后立即停顿以观察 io_c_ready 和新任务实际接受沿。
    expected: >-
      在 E- 两例均因满槽拒绝新任务；无拍槽在 E 后释放并可于 E+1 接受新项，带拍槽需等待 E+1 延迟清拍后才会放开。新任务优先复用刚释放槽，其他旧 UID 不丢失。
    oracle: >-
      外部槽占用账本、实际 C/T 握手历史和 design/sink_c.md 的 SC-READ-FREE inferred 候选；内部清写优先级未作直接断言。
    completion: >-
      C producer 比较 E-、E+、E+1-、E+1+ 的 ready 和真实接受，task consumer 核对旧槽与新 UID，read consumer 比较 E+1 数据窗。随后排空并确认无额外接受或丢失；同槽冲突另列 gap。
    status: active
  - id: S-SC-FREE-OTHER
    requirement: SC-READ-FREE
    stimulus: >-
      预置槽 0 为完整 ReleaseData。C producer 在 E 前提交另一槽的新 ReleaseData 首拍，同时 task consumer 在 E 接受旧槽任务；E+1 提交新任务末拍并与旧槽延迟清拍并行。两组 256 bit 图样显著不同。
    expected: >-
      E 前新首拍获准，旧任务按槽 0 出队，新首拍落入其他槽，E+1 末拍仍写该槽；旧槽延迟清理不影响新任务描述符、回读两半或后续交付。
    oracle: >-
      外部 UID、槽图和实际接受历史，加上 design/sink_c.md 的 SC-READ-FREE inferred 候选。
    completion: >-
      C producer 在 E- 与 E+1- 核对 ready 和握手，task consumer 比较旧 UID/槽 0 与新 UID/新槽，read consumer 在各接受后一沿比较两半。排空后无少登记、重复任务或槽串写。
    status: active
  - id: S-SC-FREE-REUSE
    requirement: SC-READ-FREE
    stimulus: >-
      先建立四个单拍 Release，E 接受槽 2。分别重放三种历史：E+1 即提交新 ReleaseData 首拍、E+2 才提交首拍、E+1 首拍后插入空泡再提交末拍。每种均完成新两拍、再填满并排空。
    expected: >-
      槽 2 释放后新任务可复用该槽，首末拍保持同一 UID 与槽，并在新接受 E' 后 E'+1 给出新两半。相邻清拍窗与延后复用窗的差异不得造成旧数据冒充新数据。
    oracle: >-
      外部复用排程、UID、两半图样和 design/sink_c.md 的 SC-READ-FREE inferred 候选；E+1 同槽清写内部结果仍 open。
    completion: >-
      C producer 核对 ready 转移和首末拍握手，task consumer 在新 T 握手前比较 UID/bufIdx，read consumer 在 E'+1 比较两半。复满后排空且无漏、重或旧数据串扰；内部有效位由 S-SC-SAME-BEAT 承接。
    status: active
  - id: S-SC-REFILL-LIVE
    requirement: SC-REFILL
    stimulus: >-
      C producer 提交完整两拍 opcode 7，task consumer 先保持 ready=0。MSHR provider 在等待期将匹配从零切到某一路，再在真实 T 接受沿 E 后切到另一状态；另重放匹配但始终无 T 接受的对照。
    expected: >-
      仅在 E- 为 opcode 7 且 16 路中存在候选匹配时，E 后稳定窗登记 io_refillBufWrite_valid；ID 高 4 位为 0、低 4 位对应候选命中，512 bit 数据来自被接受任务槽。E 后 MSHR 变化不追溯；无接受不登记。
    oracle: >-
      外部 MSHR lane、E 前快照、任务键、UID 和两半图样，加上 design/sink_c.md 的 SC-REFILL inferred 候选；ID 生命周期仍 open。
    completion: >-
      task consumer 在 E- 比较任务接受，MSHR provider 记录全 16 路，refill buffer 在 E+ 比较 valid、全 8 bit ID 和 512 bit 数据，read consumer 在 E+1 核对数据来源。逐事件恰对应一个预期通知或零通知，实际写入留 delivery gap。
    status: active
  - id: S-SC-REFILL-QUAL
    requirement: SC-REFILL
    stimulus: >-
      对真实接受的配对 opcode 7，MSHR provider 依次给零命中、16 路各自唯一命中以及分别破坏 valid、blockRefill、set、reqTag 的失配；另构造无任务接受、任务未配对和非 7 对照。每例固定任务键与槽数据。
    expected: >-
      零命中、任一资格条件失配、无真实接受和非 7 均不登记 refill；每个单路命中在 E 后给出对应 8 bit ID 与被选槽两半。多命中不混入本场景。
    oracle: >-
      外部指定 lane 与 set/tag/blockRefill 向量、E 前任务键和 design/sink_c.md 的 SC-REFILL inferred 候选。
    completion: >-
      task consumer 核对 E- 接受，refill buffer 在 E+ 比较 valid、全宽 ID/data，read consumer 核对对应 E+1 两半。每个预期命中恰一次通知、每个失配零通知且无重复。
    status: active
  - id: S-SC-REFILL-STREAM
    requirement: SC-REFILL
    stimulus: >-
      C producer 登记两个不同键的完整 opcode 7，task consumer 先停顿至两项都在，MSHR provider 为两项提供不同单路唯一匹配。task consumer 随后连续两沿给 ready=1，再给一沿 ready=0 且无合格接受。
    expected: >-
      相邻 E 与 E+1 后分别出现与各 UID 对应的 refill valid、8 bit ID 和 512 bit 数据；第三个无接受沿之后 valid 撤销。连续高电平表示两个独立通知，不合并或遗漏。
    oracle: >-
      外部两项键、lane、UID、两半图样和 design/sink_c.md 的 SC-REFILL inferred 候选。
    completion: >-
      task consumer 逐沿确认两个真实接受，refill buffer 在每个 N+ 比较 valid、ID、data，read consumer 在各自 E+1 比较两半；第三沿确认撤销。每个 UID 恰一条通知，父层提交保持 open。
    status: active
  - id: S-SC-RESET-QUEUE
    requirement: SC-RESET
    stimulus: >-
      分别建立空闲和 task ready=0 的四槽积压前史，积压例先在真实 C 接受历史中形成组内/跨组偏好。系统 driver 在两个时钟沿之间断言 reset=1，同时 C producer 拉低 io_c_valid、task ready=0、MSHR 全无效；跨一个静默沿后解除 reset，再从新代际提交四个可区分任务并放行。
    expected: >-
      reset 异步传播稳定后 task/refill valid 清除，候选主状态不再保留旧描述符；释放后从空主状态接受新代际任务，新 UID 按其接受历史选择和交付，旧 UID 不形成新任务。
    oracle: >-
      外部复位代际、C/T UID 账本和 design/sink_c.md 的 SC-RESET inferred 候选；系统取消与组合通知屏蔽不在本场景确认。
    completion: >-
      系统监视器在异步稳定窗和下一上升沿前比较 task/refill valid、ready 与静默输入下的组合通知；恢复后 C producer 核对新接受，task consumer 在真实握手比较 bufIdx/UID，排空所有新代际任务。旧 UID 只作本地隔离记录，父层终态留给 RESET-CONTRACT。
    status: active
  - id: S-SC-RESET-HALF
    requirement: SC-RESET
    stimulus: >-
      分别真实接受一个 ReleaseData 或 ProbeAckData 的旧首拍，然后 C producer 静默并由系统 driver 异步断言 reset；跨无接受的静默沿后解除。复位后使用不同 UID 和不同数据提交完整新两拍，并保留未配对短拍为 open 诊断。
    expected: >-
      旧半包状态不跨代际延续；新首拍从首拍身份开始，ReleaseData 仅在新末拍登记任务，ProbeAckData 首拍无 release 写且末拍给出新代际 last 与两半。旧首拍不得与新末拍拼接。
    oracle: >-
      外部代际/UID/两半账本和 design/sink_c.md 的 SC-RESET inferred 候选；复位期有效输入与系统取消未确认。
    completion: >-
      异步稳定窗比较任务/写通知清除，恢复后 C producer 核对 ready/握手，task consumer 在 E- 比较新 UID/槽，read/release consumer 在相应窗口比较新两半和 last。尾窗确认无旧任务、旧 release 或跨代际拼接。
    status: active
  - id: S-SC-RESET-INFLIGHT
    requirement: SC-RESET
    stimulus: >-
      C producer 提交配对 opcode 7，MSHR provider 给单命中，task consumer 在 E 真实接受，使 E+ 存在 refill 通知样本。系统 driver 在 E 与 E+1 之间断言 reset=1，同时 C/MSHR 无效且 task ready=0；静默沿后解除。新代际复用同一物理槽但使用新 UID、不同数据和零/单命中分别重放。
    expected: >-
      E+ 旧通知可在断言前观察到；reset 异步稳定后 task/refill valid 清除。静默沿刷新流水，释放后的新任务、回读和 refill 仅关联新 UID 与新代际状态，旧写是否已被父层消费保持开放。
    oracle: >-
      外部旧/新 UID、数据、MSHR 状态和复位时序，加上 design/sink_c.md 的 SC-RESET inferred 候选。
    completion: >-
      refill/read/task consumer 保留旧 E+ 样本，系统监视器在异步稳定窗比较 valid/ready，新代际在 E' 与 E'+1 比较任务、回读和 refill。确认公开新代际无旧事件串扰；旧通知的实际消费或取消由 RESET-CONTRACT 和 DELIVERY-CONTRACT 承接。
    status: active
  - id: S-SC-INPUT-CONTRACT
    requirement: OPEN-SINKC-CONTRACT
    stimulus: >-
      取得同版本 C producer 合同后，由真实 producer 在空、非满、满槽和阻塞前史驱动全部 io_c_* 字段，覆盖允许 opcode/size/param、地址对齐、source、错误位、跨拍一致性和合同禁止输入。
    expected: >-
      待 C producer、总线与 L2 owner 定义合法编码、阻塞保持、首末拍/不交织、错误终态和禁止输入后果。
    oracle: >-
      当前缺独立协议和 producer 约束；CP-SC-INPUT-CONTRACT 与两条短拍场景只提供追踪线索，RTL 行为不能自证。
    completion: >-
      合同确认后，在每次阻塞/接受 N- 比较全部 C 输入，并在 T 握手或 resp/release 有效窗逐 UID 核对错误字段与终态；所有受阻项结清至接受、拒绝或合同允许的取消。
    status: deferred
    reason: 需 C producer、总线与 L2 owner 提供同 commit/DefaultConfig 的合法域、地址单位、保持、拍归属和错误合同及当前送达证据。
  - id: S-SC-SHORT-TASK
    requirement: OPEN-SINKC-CONTRACT
    stimulus: >-
      仅在 C producer 证明奇数短任务可达后，由真实 producer 先建立已保存槽、释放较低槽并保持目标停顿，再提交短奇数任务；与合法两拍任务及不可达证明成对。
    expected: >-
      待合同裁定短拍是否合法、使用哪个槽保存数据、何时登记描述符以及清除/置位优先级；当前结构只能形成诊断候选。
    oracle: >-
      缺奇数短拍合法性、控制一致性和槽归属合同；不得把端口直接驱动当作正常功能反例。
    completion: >-
      先以 producer 可达性与拍归属证明决定是否属于合法域。若合法，逐 UID 核对 C 接受、保存槽、T bufIdx、回读两半和禁止副作用；若不可达，保留独立生产约束证明并关闭该诊断。
    status: deferred
    reason: 需 C producer 与 L2 owner 裁定奇数 size 5/6/7 的合法性、跨拍控制及同槽保存/登记语义。
  - id: S-SC-TASK-CONTRACT
    requirement: SC-OPEN-TASK
    stimulus: >-
      合同确认后，C producer 提交组内和跨组竞争描述符，task consumer 在 io_task_ready 上保持停顿、允许新候选加入，再连续接受；按合同选择持续竞争和最大允许等待前态。
    expected: >-
      待任务消费者定义停顿期整包是否保持、可见排序、公平条件、进展上界和接受后的后继完成时序。
    oracle: >-
      缺当前任务消费者合同及父层后继调度证据；内部 pending/rr/selLow 只可作辅助诊断。
    completion: >-
      逐沿记录 valid/ready、全 payload、bufIdx、等待时长和真实接受，并关联父层后继完成。取得独立合同后逐 UID 核对保持、排序、公平、进展和完成；在此之前不作 confirmed 判断。
    status: deferred
    reason: 需任务消费者与父层调度 owner 提供保持、排序、公平、进展上限及接受后完成合同。
  - id: S-SC-ADDR-CONTRACT
    requirement: SC-OPEN-ADDR
    stimulus: >-
      在真实地址映射下，C producer 配对任务叶级投影相同但 address[7:6] 不同的事务，以及响应 set/tag 相同但 off/source/size 不同的事务；同时通过父层观察实际重拼、目的和 join key。
    expected: >-
      待合同定义完整 48 bit 地址、银行映射、对齐单位，以及响应缺失字段能否由父层通道和同拍通知消歧。
    oracle: >-
      缺 L2 地址译码、任务/响应消费者 join key 合同和当前父层连线；不能从叶级投影反推上层正确性。
    completion: >-
      同一事务关联 C 全地址、task/resp 叶级字段和父层补接/消费字段，逐 UID 证明重拼无歧义或形成具体缺陷候选。缺失位不得静默补值。
    status: deferred
    reason: 需 L2 地址/响应 owner 提供地址单位、银行映射、join key 和父层补接证据。
  - id: S-SC-META-CONTRACT
    requirement: SC-OPEN-META
    stimulus: >-
      在任务类型与消费者合同确认后，C producer 驱动需要业务元数据和无该义务的有效任务，task consumer 产生真实握手，父层记录实际读者与后继消费。
    expected: >-
      待合同逐字段说明 98 个 io_task_bits_* 中哪些必须有业务值、哪些固定常量/零值无义务，以及错误侧带含义。
    oracle: >-
      缺任务类型定义、实际读者合同和父层字段消费证据；当前常量/清零路径不能证明无义务。
    completion: >-
      对每个真实任务采集全部 98 字段、源写者、仲裁器接线和目标实际读者，按字段合同核对适用性与禁止错误侧带。任何缺位保持 open 或形成具体缺陷候选，不以端口全接即关闭。
    status: deferred
    reason: 需任务类型、消费者和父层 owner 提供逐字段业务义务及实际读取证据。
  - id: S-SC-OBSERVE-CONTRACT
    requirement: OPEN-SINKC-OBSERVE
    stimulus: >-
      在合法域确定后，C producer 和 task consumer 构造读回、槽复用、E 描述符清除、E+1 拍有效清除、同槽清写和 refill 数据读取前史；按获准方式观察内部有效、槽与索引。
    expected: >-
      待合同定义读回有效窗口、槽身份、消费反馈、清写优先级和 refill 数据索引；公开数据变化本身不构成有效读事件。
    oracle: >-
      当前读口缺少 valid/槽标签/ack，内部 beatValids、清写脉冲与 refill 索引未导出；需父层读合同或允许的内部绑定/结构证明。
    completion: >-
      区分直接观察与接受历史间接推断，逐 UID 核对公开 ready、bufIdx、回读数据和 refill 数据，并按合法前态证明清写优先级。通知实际消费另由 DELIVERY-CONTRACT 完成。
    status: deferred
    reason: 需读消费者与父层 owner 提供有效/配对规则和允许的内部观察，或对不可达同槽冲突给出独立约束证明。
  - id: S-SC-SAME-DESC
    requirement: OPEN-SINKC-OBSERVE
    stimulus: >-
      若生产规则允许，先登记一个预定被选择的描述符，task consumer 在 E 接受它；同一 E- 由 C producer 提交合格末拍意图登记同槽。与已确认合法的他槽并发历史成对。
    expected: >-
      待合同裁定同槽描述符清除与新登记的优先级及公开后果；当前结构候选不能作为独立正确性依据。
    oracle: >-
      缺同槽冲突合法性和优先级合同，且内部 taskValids 未直接导出。
    completion: >-
      验证方在 E- 对齐 C/T 握手和两条写入目标，E+ 用获准观察或独立结构证明核对描述符状态，再在后续任务握手核对公开后果。若不可达，提交输入归属、分配和出队约束的独立证明。
    status: deferred
    reason: 需 C producer 与 L2 owner 证明合法可达性或交付优先级，并允许相应内部或结构证据。
  - id: S-SC-SAME-BEAT
    requirement: OPEN-SINKC-OBSERVE
    stimulus: >-
      以已确认的槽复用前史让 task consumer 在 E 接受无拍槽，并在 E+1 由 C producer 对同槽提交 valid 首拍；与 E+2 才握手的无冲突历史成对。若 E+1 输入可能受阻，记录真实握手而非仅 valid。
    expected: >-
      待合同裁定 E+1 延迟清拍与新首拍写入同槽时 beatValids 的结果，以及后续两半和描述符的公开后果。
    oracle: >-
      缺合法可达性、优先级合同和 beatValids 内部观察；公开回读只能证明物理数据，不能单独证明有效位。
    completion: >-
      对齐 E+1- 的 C 握手、延迟清拍槽和 E+1+ 的有效/物理状态，辅以后续任务与回读；用获准内部采样或独立结构证明结清优先级，或证明该冲突不可达。
    status: deferred
    reason: 需 C producer、L2 owner 和验证方确认同槽清写可达性、优先级及允许的内部证据。
  - id: S-SC-MSHR-CONTRACT
    requirement: SC-OPEN-MSHR
    stimulus: >-
      取得 MSHR/refill 合同后，由真实分配器在零、单、合同许可多命中、边界 lane、连续匹配和生命周期变化前态驱动 16 路 io_msInfo_*，同时 C producer 形成 opcode 7 且 task consumer 在指定 E 接受。
    expected: >-
      待合同定义匹配键精度、允许命中集合、4 bit 索引到 8 bit refill ID 的映射、ID 生命周期、回收时序和父层目标条目。
    oracle: >-
      缺 MSHR 分配/回收和 refill 消费者合同；当前 OR 编码和固定高位只是实现观察。
    completion: >-
      E- 采全 16 路、任务键与接受，E+ 比较 valid、全 8 bit ID、512 bit 数据，并关联父层目标写入、消费和回收。逐事件结清编码、数据、目的和生命周期。
    status: deferred
    reason: 需 MSHR 与 refill owner 提供分配互斥、合法命中集合、ID 映射、回收和父层落点合同。
  - id: S-SC-MULTI-HIT
    requirement: SC-OPEN-MSHR
    stimulus: >-
      仅在 owner 确认多路同时匹配可能合法后，由真实分配器在 E 前提供合同允许的匹配集合，task consumer 在 E 接受 opcode 7；以单路命中和不同集合为对照。
    expected: >-
      待合同定义多命中的合法组合、ID 应表示单项还是集合、目标选择及写入语义。合同确认前不得把多命中当作正常合法刺激。
    oracle: >-
      当前只有端口状态和结构候选，缺独立互斥或多命中语义合同。
    completion: >-
      合同确认后逐 lane 记录 E 前状态，E+ 比较全 8 bit ID、512 bit 数据和父层实际目标；单路/多路对照必须区分 OR、优先和禁止行为。若合同排除多命中，保留可达性约束证明并关闭为不适用。
    status: deferred
    reason: 需 MSHR/refill owner 明确多路匹配可达性、允许集合、ID 组合和落点；在此之前仅保留诊断价值。
  - id: S-SC-DELIVERY-CONTRACT
    requirement: SC-OPEN-DELIVERY
    stimulus: >-
      取得父层合同后，C producer 构造同拍 probe+release、连续 refill 和合同允许的阻塞/背压/取消前史；父层接收侧处于合同定义的可消费状态，并记录目的选择与写入提交。
    expected: >-
      待合同定义三类通知的使能、目的、采样沿、是否可阻塞、连续/同拍竞争、取消以及实际提交确认；叶口 valid 不能替代父层消费。
    oracle: >-
      缺响应、release 缓冲和 refill 缓冲 owner 的端口映射、消费窗口与提交合同。
    completion: >-
      将叶口 valid/data 与父层采样、目的、提交/消费或取消事件逐 UID 关联，覆盖同拍 probe+release、相邻 refill、背压和无效窗。每个叶口通知闭合到父层副作用，未消费时不得计完成。
    status: deferred
    reason: 需响应与缓冲 owner 提供目的、使能、采样、阻塞、取消和实际写提交证据。
  - id: S-SC-RESET-CONTRACT
    requirement: SC-OPEN-RESET
    stimulus: >-
      按系统复位合同在空闲、半包、排队、任务已接受但通知待消费等合法前态改变 clock/reset；在合同允许的静默窗或有效输入窗驱动 C、task consumer 和 MSHR，并记录父层取消或提交。
    expected: >-
      待合同定义最小脉宽、断言/释放相位、允许输入、主状态终态、无复位读回/refill 元数据屏蔽、组合 resp/release 门控及在途取消/完成边界。
    oracle: >-
      缺系统复位及上下游 owner 的同版本时序和终态合同；当前异步清零与未复位流水只是候选结构。
    completion: >-
      对每类合法前态核对叶口 ready/valid/data/通知和新代际首事务，并关联父层实际取消、消费或提交。逐 UID 关闭跨代际串扰和副作用；复位期组合传播不得由 RTL 自行判定正确。
    status: deferred
    reason: 需系统与上下游 owner 提供复位窗口、合法输入、在途终态、屏蔽规则及父层取消/完成证据。
  - id: S-SC-SHORT-RELEASE
    requirement: SC-RELEASE
    stimulus: >-
      仅在 producer 合同允许无配对首拍时，C producer 在复位后、前一合法 opcode 5 保存低半后、以及插入其他完整事务后提交短 opcode 5，并与完整两拍首拍负窗口成对。
    expected: >-
      待合同裁定短拍合法性、应使用哪个暂存低半、是否应产生 release 通知及错误终态；当前结构候选不作正确性答案。
    oracle: >-
      缺 opcode 5 配对错误合同和 release owner 终态定义。
    completion: >-
      先确认短拍是否属于合法域。若合法，逐 N- 比较 io_releaseBufWrite_valid、全 512 bit 数据和父层提交；若禁止，提供 producer 约束并验证非法输入不得形成有效父层副作用，保留真实诊断差异。
    status: deferred
    reason: 需 C producer 与 release owner 裁定缺配对输入的允许域、暂存处理和通知终态。
  - id: S-SC-RESET-DRIVEN
    requirement: SC-RESET
    stimulus: >-
      仅在系统合同允许时，reset 保持有效并等待异步稳定，由 C producer 在组合采样窗驱动有效旁路事务、两拍事务和 valid=0 对照；task ready=0、MSHR 无效，并分别观察断言前、断言后与释放后。
    expected: >-
      待系统合同定义 reset 期间是否允许驱动、组合 resp/release 是否必须屏蔽、读回与 refill 元数据如何隔离，以及消费者能否采样。
    oracle: >-
      缺系统复位输入许可和接收方屏蔽合同；当前组合路径是否传播只能作为实现观察。
    completion: >-
      系统和叶口监视器在异步传播窗比较 ready、task/refill valid、resp/release valid 及有效字段，并关联父层是否采样或提交。按合同裁定适用性，不能把复位期压力自动视为合法功能反例。
    status: deferred
    reason: 需系统复位与响应/release owner 确认复位期输入许可、组合屏蔽和消费者采样规则。
  - id: S-SC-SYSTEM-TERMINAL
    requirement: SC-OPEN-RESET
    stimulus: >-
      系统集成层实施 flush、cancel、replay 或端到端完成时，按系统合同构造在途 C/T 事务和复位代际，并保留 SinkC 的 reset、io_c_*、io_task_*、resp/release/refill 有效窗作为关联证据。
    expected: >-
      系统终态由父层合同定义；SinkC 没有专用 flush/cancel/replay 命令口或端到端完成反馈，不能从叶级清空推定系统取消或完成。
    oracle: >-
      当前叶级端口清单与待交付系统合同；叶口证据只能用于关联，不能独立证明终端行为。
    completion: >-
      系统消费者按自身合同逐 UID 证明提交、取消或重放结果，并将叶口观察关联到同一系统事件。该项在叶级保持 out-of-domain，取得系统级验证范围后再另行验收。
    status: out-of-domain
    reason: 系统集成与终端消费者负责 flush、cancel、replay 和端到端确认，当前 SinkC 叶级无对应端口。
```


## 阶段 10：独立参考模型、适用范围与自检向量

本模型只对应 `public-9b0eeb0a5 / DefaultConfig` 的三文件 SinkC 展开快照。当前没有可在本轮升级为 `confirmed` 的外部协议、C producer、任务消费者、MSHR 或系统复位合同，因此 O1 使用外部输入身份与图样，O2/O3 保持版本绑定的 `inferred` 候选，不能作为跨版本或系统级正确性证明。

### 模型入口、身份、单位与状态

| 判据与来源 | 输入身份、单位与规则 | 比较窗口与实现边界 |
| --- | --- | --- |
| `c_accept`、`task_accept`；O1 固定排程与 `SC-C-ADMIT` / `SC-TASK-SELECT` 的 inferred 候选 | 输入侧 `(generation, uid)` 区分事务实例；同 UID 的拍序由接受账本给出。`Task.slot` 是 2 bit 物理槽，`sourceId` 是 8 bit 透传值，均不是事务身份。 | 在 N- 比较握手；只有实际 `valid && ready` 才推进账本。模型不计算仲裁、内部拍有效或任意停顿下的公平/进展。 |
| `task_payload`；O1 已接末拍透传，字段集合来自 `CP-SC-FIELDS` | 48 bit 叶口地址按 256 坐标单位取索引、每 1024 个索引进一个 tag；`off = address % 64`，故不投影 `[7:6]`。`channel=4`、`wayMask=255`、错误位映射和其余 86 个零侧带是当前版本候选规则。 | N- 有效时比较全部 98 字段；无效窗不比较负载。模型不读取 actual、监控器、DUT 或覆盖状态。 |
| `probe_payload`、`release_word`；O1 当拍/已接首拍与 `SC-PROBE` / `SC-RELEASE` | 非任务拍投影七字段；正常两拍 opcode 5 的末拍把首拍放低 256 bit、当拍放高 256 bit。只约定打包顺序，不推断系统字节序或地址步长。 | N- 比较 probe/release valid；有效时比较完整字段。短拍、旧暂存、交织或复位期有效输入不在模型正常域内。 |
| `refill_lane`、`refill_word`；O1 两半数据与 O3 外部单路 MSHR 向量 | 仅在 E- 的 opcode 7 任务实际接受且单路 `valid/blockRefill/set/tag` 匹配时产生 8 bit refill ID；lane 0 是有效 ID，不是缺失。数据仍按首低末高。 | E+ 比较 valid，有效时比较完整 8 bit ID 和 512 bit 数据；同沿 M 重采沿用 E- 固定答案。多命中、分配互斥、ID 生命周期和父层落点仍 open。 |
| `ReadExpectation`；O1 两半数据与 `SC-READ-DATA` | 在任务接受 E 前从已核对输入历史冻结 `(generation, uid, E+1, (first, last))`；该义务不随后续任务、槽复用或文本 UID 重用改变。 | 仅在 E+1+ 比较两路 256 bit；无独立 valid 时不以 E+ 数据或静默残值制造读事件。 |
| `QUIET_RESET`、`cancel`、`finish`；`SC-RESET` 的 inferred 候选与有限尾窗 | `model.py` 是无跨沿状态的纯规则；`SinkCChecker` 保存已核对拍、在途读、阻塞拍、半事务、通知和静默计数。静默复位检查通过后清在途义务、标本地隔离并递增 generation，历史已结记录保留。 | 复位稳定前后比较静默输出；`finish` 只检查欠债和尾窗，不步进、不补响应、不复位。该取消不是系统取消或完成证明。 |

实现位置为 `model.py`（纯规则）、`env/model.py`（计划到逐沿预期）与 `env/checker.py`（逐 UID 账本、比较、完成和清理）。`SinkCChecker.prepare()` 在驱动前冻结 `ExpectedEdge`；`observe()` 只以同一批原生快照作为 actual，所有通道通过后才推进账本。异常沿不授予进度，也不从 actual 反推 UID、槽、数据或 tag。

### 固定正例与错误规则对照

以下向量由 `tests/test_reference_model.py` 固定手算，不以模型函数生成常量。负对照只改变一条规则并重放相同观察，要求比较器在指定检查点拒绝且不授予进度。

| 样本 | 固定正例 | 可区分错误规则 |
| --- | --- | --- |
| M10-REL1 / M10-COORD | 单拍 opcode 6 在 E1 接受、E2 唯一任务交接，98 字段中的 `tag/set/off/sourceId/bufIdx` 固定为 `0x123/0x155/0/0x2A/0`；地址翻转 bit 6 后叶级投影不变。 | `source-is-slot`、`live-C`、`64-unit-set`、`bit6-in-off` 分别在 `T.payload` 拒绝。 |
| M10-REUSE | 同 source、同物理槽连续登记两个不同 UID；第二笔仍须独立交接并保留新 set。 | `source-dedup` 在 `T.valid`、`old-descriptor` 在 `T.payload` 拒绝。 |
| M10-PACK | opcode 5 首低半 `0x12`、末高半 `0xA5`，连续或插空均在末拍 N- 产生一次 release 写和一次 probe。 | `reverse-halves`、`32-bit-span` 在 `release.data`，`late-last` 在 `probe.payload` 拒绝。 |
| M10-PIPE | 两个 opcode 7 连续接受；A 在 E+1 后比较 `(0x12,0xA5)`，B 在下一沿比较 `(0x34,0xB6)`，尾窗无额外响应。 | `read-at-E`、`read-current-task`、`swap-read-halves`、`missing-read`、`missing-tail` 分别区分相位、身份、半序、欠读和缺尾窗。 |
| M10-M0 | E3 等待不写；E4 用 E- lane 0 匹配，E+ 与同沿 M 重采都保持 ID 0；把 `blockRefill` 改 0 时无写但读回不变。 | `write-on-wait`、`cached-row`、`zero-is-absent`、`live-resample` 分别区分等待误写、缓存行、零 ID 缺失和接受后重查。 |
| M10-GEN | 待读沿静默复位后旧 `(0,A)` 标 cancelled 且无读；新代际复用文本 UID `A`，只按新 `(1,A)` 的 E+1 数据结清。 | `cross-generation-read` 在 `read.E+1` 拒绝，旧代际 progress 保持不变。 |

### 已执行自检与残余

本轮受管定向运行 `RunToffee(targets=["tests/test_reference_model.py"], seed=1, waveforms=false)` 发布 [签名回执](../../../manifest/sink_c.json)，结果 **29 PASS、0 FAIL、0 UNCERTAIN**。29 个节点覆盖上述固定正例、错误规则拒绝、模型会话正常/异常清理；运行只消费合成快照，不实例化原生 DUT，不产生功能或原生覆盖信用，`full_selection=false`，不替代后续真实 DUT 定向与完整回归。

模型仍保留全部 OPEN 边界：producer 编码/对齐/保持/地址单位、任务消费者停顿/公平/字段业务义务、读有效与消费配对、MSHR 多命中和 ID 生命周期、三类通知的父层实际提交、系统复位取消与端到端终态。模型与 RTL 同答只说明当前版本候选刻画一致，不能关闭这些未确认项。
