
# stash_prefetcher 验证规格

## 适用范围与状态

本规格绑定 `dut:l2/stash_prefetcher`、`public-292ba8ef6 / DefaultConfig` 和真实 RTL top `StashPrefetcher`。范围止于直接父级 `Prefetcher` 实例的 26 个叶级引脚。行为组、需求和检查点沿用设计主规格；三份启动材料经输入盘点，逐行归属继续由行映射维护。计划入口为 `ut_project/tests`，环境使用登记的根 fixture 和原生配方。[设计主规格](../design/stash_prefetcher.md) · 来源逐行映射 (归档路径：`stash_prefetcher-line-map.md`)

`planned` 表示准备实现和执行的观察、比较及完成义务。每个 `active` 场景注明叶级计划可判定的性质、静态候选和诊断适用域。`deferred` 的合同义务使用 `gap`；`na` 表示结果域对该场景不适用；`out-of-domain` 指定实际承接层。阶段 12 已签名的两个 API 节点提供代表轨迹。阶段 13 的逐场景入口、待实现结果域和原件见“阶段 13 逐场景入口”。`OPEN-EXEC-01` 继续跟踪完整功能执行、实际比较和覆盖证据。

## 激励来源、接受相位与身份

| 通道 | 生产者、接收端与端口 | 资格、有效载荷与观察 |
|---|---|---|
| 控制 | 时钟/复位源驱动 `clock`、`reset`；叶队列、条目和仲裁接收 | 沿间高有效异步断言。标记断言前、传播稳定且下一上升沿前、以及解除后的首个受控合格沿。测试解除远离采样沿并等待稳定，具体生产约束由复位负责人确认。 |
| 提示 | 提示源驱动 `io_recv_addr[63:0]`、`io_recv_addr_valid`、`io_recv_pf_en`；叶入口接收 | 非复位上升沿的 valid 与 enable 合格即记录一个事件。无 ready。一次脉冲只跨一个采样沿，持续高电平的相邻合格沿各建独立 UID。地址在沿前稳定，位字段按原始 64 位保存。能否作为系统合法地址另按 `P-ADDR-DOMAIN`。 |
| 请求 | 叶输出 `io_txreq_valid` 和 `io_txreq_bits_*`，父级驱动 `io_txreq_ready` | 父级仅在 valid 和 ready 同时有效的上升沿接收一笔，使用沿前稳定的全部 16 个字段。等待时保存候选及许可观察，无效时屏蔽载荷。候选组合传播与实际请求接受分别记录。 |
| 响应 | 父级返回角色驱动 `io_rxrsp_valid` 和 `io_rxrsp_bits_txnID[11:0]`，叶输出 `io_rxrsp_ready` | ready 的组合观察使用已知的完整 ID，即使 valid=0。消费使用沿前 valid&&ready，消费后再观测资格。正向环境给先前实际接受、归属明确且未清偿的请求一次反馈；未消费时保留 valid 和 ID。实际父级呈现与保持条款待确认。 |

测试代驱相应端口角色。正常叶端轨迹采用已知 64 位输入、稳定相位、低 48 位互异的对齐代表值，响应只针对同纪元先前已比较的真实接受，许可按轨迹设置。连续满负载、反常位模式、重复地址、早到及无归属响应各有标签。位探针和提前或重复响应属于端口诊断，使用受控输入历史。生产地址、满载和重复提示的整机可达性由对应合同关闭。

以提示事件预先生成 UID，分别保存复位纪元、原 64 位地址、低 48 位字面值、完整 12 位局部 ID 和该 ID 的使用代次。同址场景串行提交待发提示而保留较旧的已发账，靠接受历史区分身份。每沿先快照所有通道，从同一份沿前数据独立求提示事件、请求接受、响应消费，再原子更新历史；先核对已观察请求的合法性、UID 和载荷，随后才允许它成为测试响应源的归属。沿后稳定的 valid/ready 只能给后来事务提供资格；不得回填当沿握手。预期与实采账不同步时保留分歧，不凭 DUT 的下一读数给此前错项改名或结账。

## 判据与字段

| 判据 | 来源、适用域与限制 | 检查落点和错误对照 |
|---|---|---|
| O1 · 独立局部性质 | 独立于 RTL 数据路径的预编输入、父级接受许可、全宽事务身份和统一采样历史。用于本叶事件计数、同源配对、在途唯一、先接受后反馈、精确一次和禁止副作用。叶端协议前提沿用设计切分，仍待真实生产合同确认。 | 计划在 checker 中比较 monitor 快照和独立事件账本。正向轨迹及单一错误控制共用比较路径，以只看 valid、交换地址/ID、比较低四位、提前记发送或漏清一项为代表。 |
| O2 · 静态实现候选 | `inputs/docs/stash_prefetcher.md` 第 12、18–23 行及源码定点。入口/分配为 `StashPrefetcher.sv` 129–217，队列 `OverwriteQueue.sv` 72–161，载荷与响应为顶层 443–769 及 `StashPrefetchEntry.sv` 61–79、103–107，仲裁为 `TwoLevelRRArbiter_11.sv` 391–401 和 `FastArbiter_23.sv` 213–307。空旁路周期、容量与覆盖、精确 ID 策略、固定常量、ready 精确相位、仲裁策略和复位效果作实现刻画。 | 计划用独立 UID 清单、明确历史和固定向量比较外显行为，内部掩码、队列槽和 DUT 输出不作为 expected 的输入。错候选对照区分实现差异，比较结果保留原判，策略的产品正确性依相应独立合同判定。 |
| O3 · 未取得的独立合同 | 补充规格第 8、12、27–34 行和设计主规格的 `next_action` 提供引文、责任与关闭线索。正式 CHI 版本/配置、真实生产者和接收者条款及设计确认缺失。 | 下文七个 `deferred` 场景逐项明确材料、承接人、成对检验和终态。取得可读原件并按工作流重新盘点后补独立 expected。 |

实现观察和测试侧独立局部性质的适用范围逐场景登记。目前保持设计主规格的 `inferred/open` 等级。提示生产采样时序、具体分配/仲裁策略以及生产复位解除约束也待负责人确认；分别由 `S-HINT-GATE`、`S-HINT-STREAM`、`S-ID-ALLOC`、`S-ID-REUSE` 与 `S-ARB-GROUP`、`S-ARB-HISTORY`、`S-RESET-HINT`、`S-RESET-RESTART` 保留候选轨迹及边界。

| 请求字段（统一前缀 `io_txreq_bits_`） | 本轮计划比较 |
|---|---|
| `addr`（48）、`txnID`（12） | 实际接受沿为同一预期候选的地址与完整 ID；0–15 及 bit 11:4 对照见 S-ID-ALLOC、S-RSP-REJECT。 |
| `opcode`（7）、`size`（3） | O2 固定候选 `0x22`、`6`。 |
| `memAttr_allocate`、`memAttr_cacheable`、`memAttr_ewa`、`snpAttr`（各 1） | O2 各为 1。 |
| `qos`（4）、`tgtID`（11）、`likelyshared`（1）、`allowRetry`（1）、`order`（2）、`pCrdType`（4）、`memAttr_device`（1）、`expCompAck`（1） | O2 各为 0。语义、外部编码和路由由 P-TX-PARENT、P-CHI-COMP 承接。 |

## 类别、结果域与检查点

下表顺向从来源和行为组定位要求、检查点和场景，反向可从场景找其唯一主要求及适用结果域。括号中的跨组要求沿用设计归属。每个适用子类在本页 YAML 有明确处置。来源的设计、质量、补充行号沿用行映射。

| 行为组及来源 | 要求 → 检查点 | 区分的历史、结果域及场景 |
|---|---|---|
| `G-HINT` · 补充 8、12、18；设计 111–121；质量 17 | `P-RECV → CK-RECV`；`P-ADDR-DOMAIN → CK-ADDR-DOMAIN` | 合格采样、无资格、禁能期间旧提示交付及清偿、连续采样 `S-HINT-GATE`、`S-HINT-STREAM`；位级传递、低位扰动/高位别名 `S-HINT-BITS`；合法地址和重建缺口 `S-ADDR-DOMAIN`。 |
| `G-QUEUE` · 补充 19、34；设计 129–139、149–155；质量 18 | `P-QUEUE → CK-QUEUE`；`P-QUEUE-INTENT → CK-QUEUE-INTENT` | 空但无槽留存、非满追加、静止和单出 `S-QUEUE-HOLD`；非满同沿入出 `S-QUEUE-SWAP`；满替换、出入竞争、绕回 `S-QUEUE-FULL`；系统留存/合并缺口 `S-QUEUE-INTENT`。 |
| `G-LOCAL-ID` · 补充 20、34；设计 33、492；质量 19 | `P-ENTRY → CK-ENTRY`（与 `P-QUEUE-INTENT → CK-QUEUE-INTENT`、`P-RESET-EPOCH → CK-RESET-EPOCH` 交叉） | 唯一槽/多槽和全 ID `S-ID-ALLOC`；满与已有不同空位的复用相位 `S-ID-REUSE`；重复地址身份及别名压力 `S-ID-REPEAT`；策略和跨纪元见 `S-QUEUE-INTENT`、`S-RESET-EPOCH`。 |
| `G-LEAF-TX` · 补充 12、21、32；设计 167–175、509–514；质量 20 | `P-TX → CK-TX`、`CK-WAIT`；`P-TX-ARB → CK-ARB`（与 `P-TX-PARENT → CK-TX-PARENT` 交叉） | 实收、等待与载荷有效性 `S-TX-PAYLOAD`、`S-TX-WAIT`；组间选择及组内历史/回退 `S-ARB-GROUP`、`S-ARB-HISTORY`；父级换选许可缺口 `S-TX-PARENT`。 |
| `G-PARENT-TX` · 补充 27–32 | `P-TX-PARENT → CK-TX-PARENT`；`P-ADDR-DOMAIN → CK-ADDR-DOMAIN` | 请求接受到外发的映射缺口 `S-TX-PARENT`；地址重建缺口 `S-ADDR-DOMAIN`。叶端接受只提供追溯起点。 |
| `G-LEAF-RSP` · 补充 8、12、22、32；设计 183–193、527–532；质量 21 | `P-RSP → CK-RSP`、`CK-ENV`（联查 `P-ENTRY → CK-ENTRY` 与 `P-RSP-PARENT → CK-RSP-PARENT`） | 匹配、无 valid 和乱序 `S-RSP-MATCH`；未拥有/高位别名拒绝 `S-RSP-REJECT`；早到撤回、重呈和持有 `S-RSP-EARLY`；同沿独立发送与消费 `S-RSP-CONCURRENT`；再发前重复 `S-RSP-DUP`；测试源归属检验 `S-RSP-SOURCE`。响应释放与复用见 `S-ID-REUSE`，父级归属见 `S-RSP-PARENT`。 |
| `G-PARENT-RSP` · 补充 27–34 | `P-RSP-PARENT → CK-RSP-PARENT`；`P-RESET-EPOCH → CK-RESET-EPOCH` | 外部过滤、保持与同纪元再发后的旧重复 `S-RSP-PARENT`；跨纪元隔离 `S-RESET-EPOCH`。 |
| `G-CHI` · 补充 27–32；设计 169、316；质量 39 | `P-CHI-COMP → CK-CHI-COMP`（联查 `P-TX-PARENT → CK-TX-PARENT`、`P-RSP-PARENT → CK-RSP-PARENT`） | 真实外发和返回交接见两个父级场景；Home 完成、顺序与类型缺口 `S-CHI-COMP`；最终填充和 snoop 归集成 `S-CHI-CACHE-EFFECT`。 |
| `G-PROGRESS` · 补充 34；设计 225、286、318；质量 41 | `P-TX-ARB → CK-ARB`；`P-PROGRESS → CK-PROGRESS` | 给定服务的受控排空 `S-PROGRESS-DRAIN`；系统时限及条件 `S-PROGRESS-CONTRACT`。 |
| `G-RESET` · 补充 8、23、34；设计 201–211、544–550；质量 22、42 | `P-RESET → CK-RESET`；`P-RESET-EPOCH → CK-RESET-EPOCH` | 空闲、积压、待发或已发的叶级取消 `S-RESET-CANCEL`；复位内提示的撤回和首沿 `S-RESET-HINT`；再发前资格与历史重置 `S-RESET-RESTART`；再发后旧响应隔离缺口 `S-RESET-EPOCH`。 |

上表将 14 条设计需求及其检查点落实到既有场景。`S-HINT-GATE` 以 `CK-RECV` 为主，禁能窗口内的实际收发联查 `CK-TX` 和 `CK-RSP`。队列与 ID 的竞争以不同 UID 区分未分配的队首、已发旧项和待发新项。叶端没有错误码、数据、重试或独立完成回执字段。协议类型、父级过滤和跨纪元归属分别由 `S-CHI-COMP`、`S-RSP-PARENT`、`S-RESET-EPOCH` 承接。

### 关键历史的构造与抽样

- 以实际接受且未清偿的 16 项构造条目全占用，再用 0/1/15/16 项提示区分空而受阻、单项、非满上界及满队列。保持输入和许可一致，仅把新尾 X 从释放沿 N 移到 N+1。两支实际首发应分别是 Q1 和 Q0，能区分提前复用、覆盖错误及错误的新提示旁路。再用已有另一空位的支路区分统一延迟分配。队列留存由输入 UID 和单槽排空的实际地址顺序判定，物理槽号不参与答案。
- `S-ARB-GROUP` 低组历史支先发低组 1–7 并保持已发，再让旧 0 成为仅低组候选并接受。ready 降低后补候选 8，再响应旧 0，于释放后的下一合格沿补新 0。可通过先发送 0–7、释放 0、再只补 0 来构造该起点。高组历史支使 0–7 已发，单独分配并接受旧 8；降 ready 后响应旧 0 和旧 8，待释放资格生效，再在相邻合格沿依次补新 0、8。两支首个双组竞争都为 `{0,8}`，地址可择同一对互异值。另用从复位直接攒满的双组轨迹检查初始高组与双组连续接受，记录实际候选未空的沿。
- `S-ARB-HISTORY` 同当前候选不同历史区分历史首选和回退。历史首选曾存在却在同组下一次接受前自行失效的分支尚无合法顶层构造：未发候选持续待发，响应只作用于已发项，复位同时清历史。该分支在矩阵单列观察缺口。仅在设计负责人给出可达历史时加叶级定向；否则由仲裁组件负责人在独立子模块契约和刺激下评估。
- 组间交叉也使用 `S-ARB-HISTORY`。先逐一接受低组 0–7，使最后一次为仅低组接受 7。响应 0、1，保持 ready=0 重新填入 0、1，并分配高组 8。双组首次接受低组 0 后重新阻塞，合法响应该 0 再补新的 0。此时低组候选 0、1 和高组候选 8 都在。下一次真实接受应为高组 8，再下一次应为低组 1；未选组在高组接受沿被错误推进历史时可能回退到低组 0。比较三个真实接受沿和每个沿前候选，剩余请求仍须逐 UID 交付和清偿。
- 小空间确定性遍历四种入口资格、16 个编码各一次、边缘 0/7/8/15、同 ID 与不同 ID、收发相位和复位子态。队列取 0/1/15/16 和跨一圈索引，竞争取单组、双组和相同候选异历史；请求字段逐项比较。重点交叉为满载×入队相位×响应释放、在途 ID 复用×待发/已发×重复响应、背压×候选历史、复位×存量阶段。地址、12 位别名和任意长的混合历史空间大，固定区分向量优先；执行阶段可对其余地址、许可间隔和反馈顺序进行固定种子约束抽样，保留实际选择和种子。样本须保有可判别地址和合法前态，未抽样组合和系统上界保持未证明。

### 完成义务 D

1. 每个子轨迹在运行前固定前态构造、单次提示及许可日程、响应延迟和预算。定向前态或编排段最多 256 个上升沿；到期未能从端口历史核实规定前态即记录未达到。定向等待及拒绝窗逐沿检查零意外交付、零误消费和旁观 UID 的资格。诊断探针结束后恢复正向响应源。
2. 排空自计划的服务恢复沿起最多 128 个上升沿。停止新提示，开启请求许可；响应按预声明顺序在先前已比较的接受后最早下一沿呈现，每沿最多一个，在消费前保持。单槽轨迹继续执行其显式的释放和再接受顺序。对每个 UID 分类为已发送且被准确消费、仍待发送、已发送待响应、本地复位取消、或在明确竞争规则下候选丢弃。非法资格拍无 UID，诊断不得静默补写真实清偿。只允许明确计划的取消或候选丢弃终态，差异单独报告。
3. 排空后插入一个易辨识的新哨兵，父级许可持续开放，同样在最多 128 个上升沿内完成其一次请求与响应。之后保持无合格提示、无 valid 响应、请求 ready=1，连续 16 沿分别以完整 ID 0–15 探测响应资格，检查无额外请求和旧资格。预算内任何应保留 UID 未比较、未交付或未清偿都记未完成。各窗口是受控轨迹的观察预算；系统起点、服务前提及时间上界留 `S-PROGRESS-CONTRACT`。复位取消只关闭叶级账。

## 场景与结果域矩阵

```yaml
kind: verification
dut: stash_prefetcher
behavior_matrix:
  - scenario: S-HINT-GATE
    outcome: "合格提示留存，无资格拍无新增"
    status: planned
  - scenario: S-HINT-GATE
    outcome: "有效但禁能与无效但使能均零新提示"
    status: planned
  - scenario: S-HINT-GATE
    outcome: "持续禁能期间已接收提示真实交付并清偿"
    status: planned
  - scenario: S-HINT-STREAM
    outcome: "连续合格采样及空有位旁路"
    status: planned
  - scenario: S-HINT-BITS
    outcome: "低位直传及仅高位改变的叶口诊断"
    status: planned
  - scenario: S-QUEUE-HOLD
    outcome: "无空位留存、非满追加、保持及单独出队"
    status: planned
  - scenario: S-QUEUE-HOLD
    outcome: "无入无出保持及单出后余项仍在"
    status: planned
  - scenario: S-QUEUE-SWAP
    outcome: "非满同沿出入取旧首并保留新尾"
    status: planned
  - scenario: S-QUEUE-FULL
    outcome: "满竞争的替换、保留与绕回"
    status: planned
  - scenario: S-QUEUE-FULL
    outcome: "满时 N+1 同沿出入保留旧首和新尾"
    status: planned
  - scenario: S-ID-ALLOC
    outcome: "空闲选择、全 ID 宽度及在途唯一"
    status: planned
  - scenario: S-ID-REUSE
    outcome: "消费同沿有无另一沿前空位"
    status: planned
  - scenario: S-ID-REUSE
    outcome: "已有另一空位可同沿分配且不复用刚释放 ID"
    status: planned
  - scenario: S-ID-REPEAT
    outcome: "重复地址的独立身份及高位别名诊断"
    status: planned
  - scenario: S-TX-PAYLOAD
    outcome: "同源字段和固定值的实际握手交付"
    status: planned
  - scenario: S-TX-PAYLOAD
    outcome: "无效拍载荷值"
    status: na
    reason: "io_txreq_valid=0 时无请求可交付；父级只在接受沿取载荷，checker 对无效载荷屏蔽。"
  - scenario: S-TX-WAIT
    outcome: "无候选、等待与开放后的一次交付"
    status: planned
  - scenario: S-ARB-GROUP
    outcome: "组边界、双组交替及单组历史偏好"
    status: planned
  - scenario: S-ARB-HISTORY
    outcome: "组内历史首选、回退及插入背压"
    status: planned
  - scenario: S-ARB-HISTORY
    outcome: "其他组真实接受不推进本组历史"
    status: planned
  - scenario: S-ARB-HISTORY
    outcome: "历史首选非空而自行失效时回退"
    status: gap
    reason: "闭包中未发项持续有效，响应只改变已发项，复位同时清历史，暂缺生产可达的叶级前态。设计和仲裁组件负责人需提供可达历史并在叶端补检，或在组件契约下独立核查；继续保留顶层观察边界。"
  - scenario: S-RSP-MATCH
    outcome: "全宽匹配、valid 独立及合法乱序清偿"
    status: planned
  - scenario: S-RSP-MATCH
    outcome: "匹配但无 valid，组合 ready 有效且零消费"
    status: planned
  - scenario: S-RSP-MATCH
    outcome: "叶端错误码和响应数据比较"
    status: na
    reason: "响应接口无错误字段或数据。真实协议类型由 S-CHI-COMP 承接，父级过滤见 S-RSP-PARENT。"
  - scenario: S-RSP-REJECT
    outcome: "未拥有、仅候选及全宽高位别名的端口拒绝"
    status: planned
  - scenario: S-RSP-EARLY
    outcome: "首发同沿拒绝、撤回无缓存与后续重新呈现"
    status: planned
  - scenario: S-RSP-EARLY
    outcome: "撤回后不缓存，重新呈现后才消费"
    status: planned
  - scenario: S-RSP-EARLY
    outcome: "持续呈现后在 N+1 首次可消费"
    status: planned
  - scenario: S-RSP-CONCURRENT
    outcome: "新发与另一已发 ID 响应同沿独立完成"
    status: planned
  - scenario: S-RSP-DUP
    outcome: "消费后及同 ID 再发前拒绝重复"
    status: planned
  - scenario: S-RSP-DUP
    outcome: "旧 ID 再分配但尚未发送时的重复拒绝"
    status: planned
  - scenario: S-RSP-SOURCE
    outcome: "测试响应源的合法归属与保持"
    status: planned
  - scenario: S-PROGRESS-DRAIN
    outcome: "给定许可下的容量排空与漏项可检"
    status: planned
  - scenario: S-RESET-CANCEL
    outcome: "沿间异步取消空闲、积压、待发和已发资格"
    status: planned
  - scenario: S-RESET-CANCEL
    outcome: "传播稳定且下一上升沿前无旧资格"
    status: planned
  - scenario: S-RESET-HINT
    outcome: "复位内撤回与保持到解除首合格沿"
    status: planned
  - scenario: S-RESET-HINT
    outcome: "跨解除后首个合格沿产生且仅产生新 UID"
    status: planned
  - scenario: S-RESET-RESTART
    outcome: "清除仲裁历史并划分同 ID 再发前资格"
    status: planned
  - scenario: S-ADDR-DOMAIN
    outcome: "生产地址合法域、单位和父级重建"
    status: gap
    reason: "OPEN-PROTOCOL-01。缺生产者合法域和父级重建依据，叶口位测试无法闭合系统地址义务；提示源和父级接口负责人承接上述成对核对。"
  - scenario: S-QUEUE-INTENT
    outcome: "允许覆盖、必须保留和可合并的系统策略"
    status: gap
    reason: "OPEN-INTENT-01。缺独立丢弃、合并及可达性约束；设计负责人给准入和终态合同后补正反轨迹。"
  - scenario: S-TX-PARENT
    outcome: "父级等待消费和外发字段转换"
    status: gap
    reason: "OPEN-PROTOCOL-01。缺当前父级接线、等待合同、QoS 策略及目标映射，需绑定叶接受到真实外发的逐 UID 证据。"
  - scenario: S-RSP-PARENT
    outcome: "类型与归属过滤、保持及常规再发后的旧副本"
    status: gap
    reason: "OPEN-PROTOCOL-01。同 ID 再发后单凭叶输入不能区分重复，父级须给可辨识的外部账本和过滤证据。"
  - scenario: S-CHI-COMP
    outcome: "独立 Stash 编码、排序及 Home 完成"
    status: gap
    reason: "OPEN-PROTOCOL-01。叶端无 flit 类型、Home 顺序及实际完成观测，需正式条款及集成路径证据。"
  - scenario: S-PROGRESS-CONTRACT
    outcome: "给定负载、信用与服务假设的系统上界"
    status: gap
    reason: "OPEN-FAIR-01。未知系统公平性与时间上界；不能用本轮排空测试预算外推。"
  - scenario: S-RESET-EPOCH
    outcome: "跨纪元旧响应隔离与实际新请求清偿"
    status: gap
    reason: "OPEN-RESET-01。必须有复位域及接收链的真实隔离证据，叶级再发前的无资格观察只覆盖局部。"
  - scenario: S-CHI-CACHE-EFFECT
    outcome: "最终缓存填充和 snoop 完成"
    status: out-of-domain
    reason: "最终填充及 snoop 不在本叶观测面，由缓存和一致性集成负责人用对应端口、规范和运行证据承接。"
scenarios:
  - id: S-HINT-GATE
    requirement: P-RECV
    stimulus: "从非复位空态开始。提示源在 io_recv_addr 放互异地址，让 io_recv_addr_valid/io_recv_pf_en 的四种组合各跨一个上升沿。另一支父级保持 io_txreq_ready=0，在 N 合格采样 A，在 N+1 令 valid=1、enable=0 呈现异址 B 一沿。随后保持 enable=0 并开放请求许可。父级返回角色在 A 真正被接受后的较晚沿呈现其完整 12 位 ID 和 io_rxrsp_valid，enable 持续为 0 至采到响应握手。"
    expected: "四组合只有 11 建立 UID。持续禁能支中，A 在等待期间无交付，开放后一次交付并在禁能期间一次清偿。B 无 UID、无请求，无响应需要归属 B。只看任一资格位会多发，禁能屏蔽旧请求或响应会在对应握手处留下 A 的债务。"
    oracle: "O1 以驱动计划的不同地址、资格沿、实际父级许可和完整 ID 归属逐 UID 对账。O2 给出双资格与禁能只阻新提示的静态候选。系统禁能策略的适用范围沿用设计主规格。"
    completion: "在每个相关沿记录 io_recv_pf_en 及提示资格。父级在实际请求握手采 A 的地址与完整 ID，随后在 io_rxrsp_valid&&io_rxrsp_ready 的上升沿清偿同一 UID，两沿均须实采 enable=0。先在无新提示且仍禁能的窗口核查无 B、无额外请求及 A 的旧资格已消失，再恢复提示资格执行 D 的新哨兵与静默检查。四组合支也执行 D。"
    status: active
  - id: S-HINT-STREAM
    requirement: P-RECV
    stimulus: "空且已复位恢复，提示源在相邻 N、N+1 沿保持 valid=enable=1，但依次送地址 A、B。父级保持 io_txreq_ready=1；对照在 N+1 插入 valid=0 的 B，再于 N+2 合格送 B。"
    expected: "连续高 valid 的 A、B 各建立 UID。空且有条目时 A 在 N 后成候选，最早 N+1 接受；连续 B 最早 N+2 接受，插空后最早 N+3。只抓 valid 上升沿会漏 B，空旁路额外写队列会重发 A。"
    oracle: "O1 的输入事件与唯一地址辨识 UID；O2 的旁路、确切候选和接受周期为静态候选，生产提示时序待确认。"
    completion: "父级在各接受沿验地址，再由同纪元响应源应答。逐拍记 N、N+1、N+2、N+3 的实际事件；两 UID 各交付清偿一次并执行 D。"
    status: active
  - id: S-HINT-BITS
    requirement: P-RECV
    stimulus: "隔离单提示，分别由测试代驱在合格沿送 0、0x0000_FFFF_FFFF_FFFF、地址 A=0x0000_0012_3456_7800、A 的最低位翻转、以及 A 的高 16 位翻转且低位相同。前一 UID 清偿后才送下一项。"
    expected: "O2 字面向量依次为 0、0xFFFF_FFFF_FFFF、0x0012_3456_7800、0x0012_3456_7801、0x0012_3456_7800。强制对齐会抹掉低位，错截位会改变高位对照输出。"
    oracle: "预设数值独立于 live DUT。O2 只给位级静态预期；O3 缺生产地址、单位和父级重建合同。全部向量作为端口诊断。"
    completion: "在各合格沿保留完整 64 位，比较请求实际接受沿的 48 位及该 UID；逐项清偿，零额外请求，执行 D。"
    status: active
  - id: S-QUEUE-HOLD
    requirement: P-QUEUE
    stimulus: "先让父级接受 16 个不同 UID 并扣住响应。提示源在无沿前空位时将待分配数按 0→1→15→16 建立，令载荷互异。在 1 和 15 的子轨迹插入若干无提示、无响应的沿。对照从 15 单独响应该纪元一个已发 ID，N+1 不送新提示，允许旧队首分配。"
    expected: "等到释放前无新请求；排空看到每个积压 UID 一次。静态预期单独出队只移除旧首，余项序列完整。若空且阻塞误当旁路、无操作沿清尾或一次出队多减一，后续 UID 或顺序不同。"
    oracle: "O1 的输入身份、握手守恒和已发项目保持；O2 的容量、FIFO 次序和占用间接推断。"
    completion: "同拍采提示资格、完整 ID 响应消费及请求接受。在无入无出沿检查零新请求接受，并在唯一空位恢复后于实际接受沿核对旧首地址和完整 ID。每次只消费一个已发项，等相应新请求被父级真实接受，再释放下一项。以逐槽交付顺序核对余项，原在途项和追加项各自结清，禁止丢失或重发，执行 D。"
    status: active
  - id: S-QUEUE-SWAP
    requirement: P-QUEUE
    stimulus: "让父级实际接受 16 个不同 ID 并暂不响应。提示源以 io_recv_addr_valid=io_recv_pf_en=1 分别建立 1 或 15 个地址互异的积压提示。父级返回角色在 N 以 io_rxrsp_valid 和完整 ID 清一个旧 UID。在已有唯一空位的 N+1，提示源额外合格送 X。相同前态的控制支在 N+1 保持提示 valid=0。请求保持许可，之后逐次释放一槽并等该槽新请求实际接受。"
    expected: "O2 预期 N+1 同沿取旧首并追加 X，沿后候选为旧首对应地址和释放的完整 ID，最早在 N+2 交付。X 在所有旧项之后仅交付一次。单出控制支只交付原有集合。旁路 X、漏保留旧首或丢新尾会改变首项、末项或计数。"
    oracle: "O1 由输入端 UID 顺序、互异地址和实际握手维护独立账本。O2 给出旧首、新尾和候选相位，队列无读口。1 和 15 分别区分单项交换与非满边界。"
    completion: "同一沿前快照记录 N 的全宽响应消费及 N+1 的提示和请求/响应控制，另采 N+1 后候选。父级在每个 io_txreq_valid&&io_txreq_ready 的上升沿比较完整 ID 和预期地址。逐个清偿新旧 UID，确认未响应的其他旧 ID 保持资格，无漏发、重发或误清偿，再执行 D。"
    status: active
  - id: S-QUEUE-FULL
    requirement: P-QUEUE
    stimulus: "父级先实际接受 16 个不同 ID，再暂扣响应。提示源在 io_recv_addr 带双资格建立 16 个互异积压 UID Q0…Q15。X 也只呈现一合格沿，分别选无释放沿、父级返回角色合法消费一个已发全宽 ID 的 N 沿、或释放后的 N+1 沿。无释放支随后再释放。绕回支在已核实的满前态继续追加超过一圈的互异提示，再逐个释放。"
    expected: "O2 预期无释放与 N 沿入队两支留 Q1…Q15、X，首个新请求为 Q1。N+1 入队支从队列取 Q0，首个新请求为 Q0，后续 Q1…Q15、X 均保留。绕回只保留最后 16 个未分配 UID。提前复用会使 N 沿入队支错误保留 Q0，错误的满交换会丢 X 或额外丢旧项。"
    oracle: "O1 从资格事件和真实接受、消费沿检查每个旧已发 UID 未被覆写。O2 用预编有界 UID 清单、竞争时点和留存次序刻画实现。生产可达的满载与许可丢弃由 O3 的 P-QUEUE-INTENT 承接。"
    completion: "沿前同步采 io_recv_*、全宽响应及请求握手，区分 N 的真实释放与 N+1 可用的旧 ID。每次仅消费一项后由父级采下一实际请求接受沿，以地址顺序和完整 ID 比较留存。原已发项仅清偿，保留待发项各交付后各清偿一次，候选丢弃项零交付，其他 ID 无误清偿。执行 D。"
    status: active
  - id: S-ID-ALLOC
    requirement: P-ENTRY
    stimulus: "将可区分提示逐项交付给父级并扣住响应，最少覆盖 ID 0–15。由合法响应形成一个空位，再另建两个不同空位（如 2、11）的前态，送可辨识的单提示；其他 ID 均已发且仍占用。"
    expected: "单空位必须复用该空位；多空位按静态候选先 2 而非 11。覆盖 7/8 的分组边界与 15，拒绝上位脏值和同纪元仍在途的重复 ID。"
    oracle: "O1 的投入身份和从已检查接受建立的账本检查唯一、完整字段及跨项污染；O2 给出 16 槽、ID 域与最低空闲优先候选。"
    completion: "采实际接受的完整 txnID、地址和后续精确匹配反馈。原有异 ID 继续有资格，新增只接受一次，逐 UID 清偿并执行 D。"
    status: active
  - id: S-ID-REUSE
    requirement: P-ENTRY
    stimulus: "先由父级实际接受完整 ID 0–15 并暂停响应。另一支先消费 ID 0x007，形成唯一已有空位。两支均无积压或待发候选，保持 io_txreq_ready=1。在 N，提示源用 io_recv_addr 及双资格送异址新 X，父级返回角色同时在 io_rxrsp_bits_txnID、io_rxrsp_valid 提交旧 0x000。N+1 不送提示，也不释放其他条目。"
    expected: "全占用支 N 后无新候选，N+1 分配后才呈现 X 和 0x000，最早 N+2 接受。已有空位支在 N 分配 0x007，沿后呈现 X，最早 N+1 接受。N 消费的 0x000 两支都不能在 N 重新分配。过早复用会抢到 0x000，统一推迟会漏掉已有空位支的 N+1。"
    oracle: "O1 独立保存 X、旧 0x000 的 UID 和 ID 代次，核对真实释放与在途唯一性。O2 给出沿前空位、沿后候选和最早接受沿的静态候选，精确分配策略仍待设计负责人。"
    completion: "用同一 N 沿前快照核实合格提示、真实响应消费和零新请求接受。分别采 N、N+1 沿后候选和 N+1、N+2 请求实际握手，比较 X 的地址和完整 ID。待发期间无新响应资格，随后仅以 X 的新接受归属清偿 X。旧 0x000 不得二次清偿，其他在途 ID 保持资格，执行 D。"
    status: active
  - id: S-ID-REPEAT
    requirement: P-ENTRY
    stimulus: "先交付地址 A 的 UID1 且不响应，再送相同 64 位地址 A 的 UID2。对照用不同低位地址送 UID2，另用只变高 16 位且低位相同的地址作端口诊断。各次仅一笔新提示待发。"
    expected: "静态候选下三支的 UID1、UID2 都各发送一次并占不同 ID。仅比较地址不能发现漏项，按地址合并或第二次覆盖旧项会漏一次交付或错误清偿。"
    oracle: "O1 在提示端建 UID 并用分离的接受时序消除同址归属歧义；O2 的不合并及截取是静态候选，O3 管理重复许可、合并策略与地址合法域。"
    completion: "采两次接受及响应，先清 UID2 再查 UID1 仍可匹配，再清 UID1；执行 D，保证地址相同也不合并完成账。"
    status: active
  - id: S-TX-PAYLOAD
    requirement: P-TX
    stimulus: "提示源建立一个隔离候选及地址可区分的两个候选，父级先延迟 io_txreq_ready 再给许可。对多候选只给一次单沿许可并在后续沿打开，保留候选地址和 ID 的独立输入历史。"
    expected: "实际接受每沿恰好一组同源 48 位地址及 12 位 ID。16 个字段按载荷表逐项比较，A 的地址配 B 的 ID、合法载荷只翻一固定字段的控制均须可识别。"
    oracle: "O1 用预编隔离历史建立 UID、地址及局部 ID 配对，独立查字段串项。O2 给出分配、截取及固定码值，设计主规格 3.4.2 的 2026-12-11 复核还提供同基线叶级 qos/tgtID 的组合常量证据及 QoS 绑 1 对照。O3 保留协议解释和父级实际 QoS/路由策略。"
    completion: "沿前 io_txreq_valid 与 io_txreq_ready 同时成立时，父级取全部有效载荷。先核对每个实际请求再用于响应归属，逐 UID 完成 D。"
    status: active
  - id: S-TX-WAIT
    requirement: P-TX
    stimulus: "分别构造空账、一个待发 UID、16 个真实已发且未应答的 UID。父级将 io_txreq_ready 保持为 0 跨多个上升沿。等待支用已知全宽待发 ID 及 io_rxrsp_valid=0 探资格，另比较旧已发 ID 的资格。换选诊断支由提示源继续在合格沿送不同地址，直至一个高组候选可出现。父级在预定沿前稳定开放一次请求许可，再恢复受控服务。"
    expected: "空闲和全已发时都无请求，只有后者有响应债务。valid=1 且 ready=0 的每沿零交付，待发 ID 无响应资格。新增候选可改变等待中的合法候选显示，换选行为按 O2 刻画。首次开放只能交付沿前实际选中的一项。把 valid 或沿后显示当交付会提前建账或错误归属。"
    oracle: "O1 用提示 UID、沿前许可及已比较的实际接受、消费历史辨别三类前态。O2 给出等待候选及换选的叶级候选行为。O3 的 S-TX-PARENT 承接父级采样和是否准许换选。"
    completion: "逐沿采全部请求控制及有效候选的地址、ID，同时采全宽响应 ID、valid、ready。等到真实开放沿才比较和签署该次请求接受。只有此后才为相应 UID 产生正向响应。旁观的旧已发 ID 保持原资格，未选候选按后续许可真实接受并清偿，无等待误消费、漏发或重发，执行 D。"
    status: active
  - id: S-ARB-GROUP
    requirement: P-TX-ARB
    stimulus: "父级在 ready=0 时建立 ID 0–15 双组候选，记录每次接受前两组仍有效，再开放 ready。另用正文两条仅低/仅高组最后一次接受的历史，在背压中分别重建相同候选集合 {0,8}，之后给一次许可。"
    expected: "同样初始双组候选在复位后高先，连续双组接受高、低、高。单组低/高先接受后，各自在随后双组首拍获选；固定高优先或单组接受后无条件翻转至少错一支。"
    oracle: "O1 位于候选集合内且同源、只实际接受一次；O2 的组偏好及更新来自静态候选。O3 未给系统公平性或设计优先策略。"
    completion: "沿前证明两组有效才计双组接受，明确区分退化为单组的沿。在请求实际接受沿比较组、完整 ID、地址并途经真实反馈，执行 D。"
    status: active
  - id: S-ARB-HISTORY
    requirement: P-TX-ARB
    stimulus: "低组构造两支同为当前 {0,1} 的历史。A 在 1 已待发时先接受旧 0，响应旧 0 后补新 0。B 仅旧 0 时先接受，旧 0 未清先分配 1，随后响应旧 0 再补新 0。两支补项过程中保持 io_txreq_ready=0，许可前插 0/3 个稳定等待沿。另在接受 1 后构造只剩 0 的回退子轨迹，以及正文的高组接受穿插于低组历史之间的交叉。"
    expected: "A 先选 1 再送新 0，B 先选新 0 再送 1，仅剩 0 时立即可送。当前最小算法错 A，按上次选择做无条件轮转错 B，等待推进历史可能破坏 A 的首选。高组用 8、9 镜像定向复核。组间交叉的 0→8→1 说明高组接受保留了低组历史，双组误更新会选出新的 0。"
    oracle: "O1 查实际获选 UID 与数据同源及余项留存；O2 以历史事件中的候选集合给实现刻画。未证明可令保存首选在未接受且未复位的顶层历史中自行失效。"
    completion: "沿前对账两支确有相同候选集合，并在许可前后检查 ID、地址。镜像高组时先占住低组且清偿工作安排在最后，确保不会引入低组候选。全部接受一次并反馈，运行 D。"
    status: active
  - id: S-RSP-MATCH
    requirement: P-RSP
    stimulus: "使父级先实际接受至少 ID 0、15 与第三个 UID，回应源在以后各沿驱动 io_rxrsp_bits_txnID，先在 valid=0 时探测 15，再以 valid=1 响应 15，后响应 0，第三个作为旁观控制。"
    expected: "valid=0 时匹配 ID 有组合 ready 但零消费。合法反馈可按 15→0 乱序，每次只移除相应 UID，第三个保持有资格。把 ready 与 valid 相与会错前一观察，按发送顺序释放会错归 UID。"
    oracle: "O1 以前序真实已检查发送的全宽 ID 集合推导匹配及归属；ready 的无 valid 组合特性由 O2 约束。O3 的真实响应类型与来源仍未知。"
    completion: "父级沿前查看 ready，monitor 只在响应握手扣除一笔。每次沿后再探测目标与无关 ID，比较后逐笔完成并执行 D。"
    status: active
  - id: S-RSP-REJECT
    requirement: P-RSP
    stimulus: "受控诊断驱动完整 ID 及单沿 valid，将无拥有 ID、待发尚未接受 ID、0x010、0xFFF 以及已发 ID i 的 i|0x800 分别与真实精确匹配配对。先逐项接受至 15 且维持 0、15 在途。响应 14 后，在尚无新分配时探测未拥有的 14；再补一个待发 14 并令 io_txreq_ready=0，探测待发资格。首尾别名各用仍在途的 0 或 15 对照。"
    expected: "各诊断支无响应消费，已发原 ID 仍可正常匹配。只比较低四位会错消费 0 或 15，待发当已发也会误清偿。"
    oracle: "O1 全宽因果账本给出未归属及旁观身份检查；O2 给出叶端 ready 实现候选。压力探针不计生产响应覆盖。"
    completion: "沿前采 valid、完整 ID 与 ready，逐探针保留在途项并用之后真实匹配证明其仍有资格。所有合法请求照常完成，执行 D。"
    status: active
  - id: S-RSP-EARLY
    requirement: P-RSP
    stimulus: "提示源已留下唯一待发 A，响应账中无 A。父级在 N 开放 io_txreq_ready 使 A 首次实际交付。诊断返回角色在同一沿前稳定驱动 io_rxrsp_valid=1 与 A 的完整预期 io_rxrsp_bits_txnID。脉冲支在 N 后撤 valid，保持 ID 跨至少一个上升沿，再在 L≥N+2 重新呈现。保持支从 N 到 N+1 不间断呈现相同 valid 和 ID。"
    expected: "两支 N 沿前 io_rxrsp_ready=0 且响应零消费，N 沿请求实际接受后同 ID 的 ready 组合稳定为 1。脉冲支在 valid=0 的每沿零消费且 ready 保持有资格，L 才清偿。保持支最早 N+1 清偿一次。沿后回填会错误清偿于 N，隐藏缓存会在脉冲撤回时错误清偿。"
    oracle: "O1 只用 N 沿前的已发未清偿账判定响应，将 N 的实际交付在该沿后入账。O2 给出沿后资格、valid 独立及无缓存候选。首发同沿刺激是受控端口诊断，正向独立并发见 S-RSP-CONCURRENT，实际父级许可留 O3。"
    completion: "同拍采 N 沿前两通道全宽 ID 及握手，另在传播稳定后、下一采样沿前采 ready。核对脉冲支每个撤回沿及 L，保持支核对 N+1。按对应实际消费沿清偿同一 UID 一次，另以 valid=0 探原 ID 已失资格。禁止无 valid 的隐式消费、重复消费或误影响其他 UID，执行 D。"
    status: active
  - id: S-RSP-CONCURRENT
    requirement: P-RSP
    stimulus: "先发旧 A 且扣住响应，再建立新候选 B。父级 N 给请求 ready 且响应 A；做相同前态的对照，N 单沿误呈现 B（诊断），以后才依账本应答两者。"
    expected: "合法支 N 接受 B 并消费 A，沿后 B 有资格、A 失资格。诊断支只接受 B，A 仍有资格。整个通道互斥会吞掉一个合法事件，先记新发送会在诊断支消费 B。"
    oracle: "O1 用同一沿前未清偿集合算两通道事件，再原子更新，并用不同 UID 区分；O2 给出叶级同沿资格。"
    completion: "比较 N 沿两通道以及沿后 A、B 探测，记录未参与的第三 UID 如有则持续有资格。按真实消费逐笔完成 D。"
    status: active
  - id: S-RSP-DUP
    requirement: P-RSP
    stimulus: "父级合法清偿 A 后，用单沿诊断对同 ID 重复呈现；另分配新 B 到该物理 ID 但保持 io_txreq_ready=0，再诊断同一旧 ID。撤去探针后实际接受 B，才由正向源给 B 的新响应。"
    expected: "两类再发前重复均零消费或缓存，待发 B 仍正确接受并完成。旧 ready 粘滞、分配视作发送或隐藏缓存会产生误释放。再发之后新响应是合法正对照，旧副本混入由父级过滤检查。"
    oracle: "O1 通过 UID 和 ID 的使用代次区分旧账、新账；O2 对再发前资格和拒绝作静态比对；O3 的 P-RSP-PARENT 承接再发后重复归属。"
    completion: "每次诊断在沿前检查 ready、沿后验证无改变，分别核对 A 已完成、B 仍待发及实际接受后的 B 新清偿，其他身份无副作用并执行 D。"
    status: active
  - id: S-RSP-SOURCE
    requirement: P-RSP
    stimulus: "代驱响应者只从已检查的真实请求接受账分配一次合法响应，在 io_rxrsp_valid 有效时送完整 ID 并持有至采到消费。同一路径以候选冒充已接受、重复调度或在一个带等待的监视器自检轨迹中改 ID 作为设施负对照。"
    expected: "正常源每个应答可归属一个在途 UID 且相位稳定。设施控制应被归属或保持检查拒绝。真实叶端若匹配即 ready，不要求正常 DUT 轨迹人工造出响应等待。"
    oracle: "O1 独立发射历史、前序接受日志和测试源输入约束；负对照走同一检查路径，只校验设施。O3 保留实际父级生产者合同。"
    completion: "正向记录首次呈现到真实握手，无悬空保持或双发，执行 D。设施负对照预期拒绝由后续环境自检验收，不入 DUT 功能计数。"
    status: active
  - id: S-PROGRESS-DRAIN
    requirement: P-TX-ARB
    stimulus: "经提示端构造 16 已发未应答或待发的分段历史和最多 16 未分配提示，使用互异地址。父级按事先声明的有限背压、恢复许可和响应延迟排空；控制支在设施重放中省去所有请求已接受后的最后一笔应答，保持其余事件一致。"
    expected: "服务条件满足时每个存活 UID 须交付并响应，省去最后一笔应答应留该 UID 未清偿，即便请求已静默。窗口只约束给定轨迹。"
    oracle: "O1 由输入及已检查交付账约束终态；O2 策略用于预估留存，O3 的 P-PROGRESS 无系统服务上界。"
    completion: "运行 D，分计每项等待、接受和消费沿。丢弃只在满覆盖已单列且有候选理由时入账。设施控制不得因只看请求 valid 而结束。"
    status: active
  - id: S-RESET-CANCEL
    requirement: P-RESET
    stimulus: "控制端在两上升沿之间拉高 reset，分别从空闲、排队积压、等待待发和有已发未应答进入；混合支同时保留队列、待发和已发。断言前用旧 ID 且 valid=0 探响应。无复位对照用同样历史服务旧项。"
    expected: "静态候选断言传播后、下一上升沿前请求 valid 与旧 ID ready 已撤销，旧未完成 UID 不在恢复时复现。同步清除错误会在有资格前态保留有效，漏清队列只在后续排空显现。"
    oracle: "O1 从已采事务创建旧纪元账并逐 UID 检查无旧交付。O2 给出异步清除范围及静态初值，精确恢复约束与外部旧工作终态仍待 O3。"
    completion: "跨断言前和沿间稳定点采请求 valid、完整旧 ID 与 ready，再在恢复后可控服务下查无旧项。旧未完成分别记本地取消，不能记完成；新哨兵正常清偿后执行 D。"
    status: active
  - id: S-RESET-HINT
    requirement: P-RESET
    stimulus: "复位有效期间提示源送唯一 A 并跨过一个上升沿，然后在解除前撤 valid；对照以另一唯一 B 在复位内起送并保持至按测试恢复约束解除后的第一个上升沿，enable=1。控制端在非时钟采样相位解除。"
    expected: "A 零发送及零新义务，B 仅在恢复后首个合格沿建立一个新 UID，并精确交付一次。错误登记复位内提示会让 A 或 B 多发，错误禁止首沿会漏 B。无效载荷或内部地址寄存器旧值无需为零。"
    oracle: "O1 根据复位纪元、资格沿与不同输入地址建账；O2 的资格与首沿行为作静态比对，外部解除约束待复位负责人。"
    completion: "分别采复位内上升沿、解除后首合格沿、后续请求及反馈，B 完成一次且无 A 或 B 的额外输出，执行 D。"
    status: active
  - id: S-RESET-RESTART
    requirement: P-RESET
    stimulus: "复位前从空态让父级只接受低组 A（完整 ID 0x000），保留 A 已发未响应以建立旧低组偏好。控制源沿间断言并按受控相位解除 reset。恢复后在旧 ID 尚无新接受时，先驱动同 ID 且 valid=0 探资格，再给一沿有效诊断并撤去。提示源以互异新地址和 UID 从恢复空态填入双组，使新 B 待发占用 0x000。父级先保持 io_txreq_ready=0，然后给真实许可。另以干净复位的相同新候选作对照。"
    expected: "旧 A 本地取消，0x000 在 B 的实际再发前无响应资格，旧探针零消费且无缓存。两支复位后的首个双组实际接受按 O2 取高组，保留旧低组历史可能先取低组。B 实际交付后才建立新响应资格，并只由当前接受归属清偿。"
    oracle: "O1 为 A 与 B 保存不同 UID、地址、纪元和实际接受因果；全宽 ID 相同不合并两笔账。O2 给出异步清除及复位后初始仲裁。再发后的旧新线值相同，O3 的 P-RESET-EPOCH 承接父级及对端隔离。"
    completion: "采复位稳定后的资格、再发前两类探测的响应控制、恢复后首个双组接受及 B 的实际接受沿。比较新地址与复用的完整 ID，随后由实际新接受生成响应并沿上清偿一次。A 保留为本地取消，零旧请求复现、无旧反馈消费或误结 B，所有其他新 UID 完成 D。"
    status: active
  - id: S-ADDR-DOMAIN
    requirement: P-ADDR-DOMAIN
    stimulus: "取得合同后，由真实提示源在 io_recv_addr 与双资格沿提交确认的合法边界、对齐值以及两个会区分地址单位或重建规则的合法异址，再取同址控制。采开始提示的 64 位值、叶接受沿 io_txreq_bits_addr 的 48 位值、父级实际外发地址和外部身份。"
    expected: "按独立地址映射核对有效位、单位、对齐、高 16 位语义和父级重建。合同要求区分的合法异址应保持可区分，移位、错误截位和串项须与合法同址分开。O2 的高位别名和未确认对齐留在 S-HINT-BITS 诊断。"
    oracle: "O3。inputs/docs/stash_prefetcher.md 第 8–12、34 行给职责和 O2 位截取候选。提示源具体赋值和地址域、父级实际消费映射仍缺独立合同。"
    completion: "提示源及父级接口负责人提供当前地址种类、有效位域、对齐、高位约束和逐位/单位重建规则，经本地资料重新确认后逐 UID 对账合格提示、叶接受和实际外发的地址与身份，确认无未授权别名和跨项污染。"
    status: deferred
    reason: "OPEN-PROTOCOL-01。缺生产者合法域和父级重建依据，叶口位测试无法闭合系统地址义务；提示源和父级接口负责人承接上述成对核对。"
  - id: S-QUEUE-INTENT
    requirement: P-QUEUE-INTENT
    stimulus: "设计方确认生产可达的满载竞争和重复提示后，由提示源在 io_recv_* 送允许丢、必须留和可/不可合并的成对 UID；父级给定响应和请求接受，按竞争沿及逐槽排空观察。"
    expected: "待确认的策略应明确每个 UID 的唯一许可终态。多发必须合并项、丢失必留项和覆盖已分配项各可区分。"
    oracle: "O3。inputs/docs/stash_prefetcher.md 第 19–20、34 行和同源 RTL2Spec 仅支持当前实现与问题定位。"
    completion: "设计负责人提供本配置丢弃、合并及可达并发合同，逐 UID 对比真实接受、响应及允许的终态，拒绝其他副作用。"
    status: deferred
    reason: "OPEN-INTENT-01。缺独立丢弃、合并及可达性约束；设计负责人给准入和终态合同后补正反轨迹。"
  - id: S-TX-PARENT
    requirement: P-TX-PARENT
    stimulus: "取得当前父级合同后，用来源、地址与身份可区分的合法提示，构造父级不给 ready 的等待、其间候选变化与真实接受。同步观察叶 io_txreq_valid/ready 和载荷、Prefetcher 交接、CoupledL2 仲裁输入 5 的对应交接及实际外发。按合同选择能区分 QoS 保留或重写、目标正确或错路由的对照。"
    expected: "未接受候选零外发。按合同核对等待稳定性或换选许可，独立计算外发 QoS、TgtID、重编码 ID、地址和其余属性并逐笔比较。设错源优先级、错目标和地址/ID 串项的对照。"
    oracle: "O3。补充规格第 32 行及设计主规格 3.4.2 提供接线路径与默认 SAM AddressSet.everything → 0 的线索。O2 的叶端 qos/tgtID=0 受当前闭包静态证据支持，父级实际优先级、地址选目标以及转换规则仍需独立合同。"
    completion: "Prefetcher、CoupledL2 接口负责人提供当前接线、ready 来源、等待保持条款、QoS 保留或重写规则、目标映射及逐字段转换。对齐叶接受、父级接受及外发各沿，每个已收且未取消 UID 的完整外发载荷匹配并恰好提交一次，无抢收、漏发、重复或错路由。"
    status: deferred
    reason: "OPEN-PROTOCOL-01。缺当前父级接线、等待合同、QoS 策略及目标映射，需绑定叶接受到真实外发的逐 UID 证据。"
  - id: S-RSP-PARENT
    requirement: P-RSP-PARENT
    stimulus: "按当前配置的实际外发账本生成正确外部反馈与错源、错类型、同低局部位的他源 ID。先清旧 A 再发相同叶 ID 的 B，分别从外部送旧重复和 B 的真实新响应，另选实际生产者允许的等待历史。"
    expected: "合资格反馈恢复全 12 位叶 ID，在 io_rxrsp_valid/ready 交付一次。旧重复、非本叶归属或错误类型不能提前释放、延后误送或给 B 清偿；valid/ID 保持以正式条件为准。"
    oracle: "O3。inputs/docs/stash_prefetcher.md 第 32 行的接收路径线索缺当前赋值与归属规则，叶端不具备外部 ID、类型及来源字段。"
    completion: "父级接收负责人提供过滤、逆映射、源等待规则并用外部接受沿及叶端沿前消费记录逐 UID 对账。B 只可由真实新响应完成且旧副本无副作用。"
    status: deferred
    reason: "OPEN-PROTOCOL-01。同 ID 再发后单凭叶输入不能区分重复，父级须给可辨识的外部账本和过滤证据。"
  - id: S-CHI-COMP
    requirement: P-CHI-COMP
    stimulus: "在当前 CHI 配置与独立条款确认后，构造父级实际外发并获协议接受的同址请求序列、异址控制与 Home 放弃提示对照。观察外发 flit、Home 接收和真实返回类型，不以 io_rxrsp 的局部 ID 推定 Comp。"
    expected: "按适用编码及状态响应表检查 StashOnceShared 的地址、size、属性和允许的响应类型，并复核源码所述禁止 RetryAck 的适用条件。在 Home 对比同址操作和异址控制的处理顺序，按条款核对放弃提示支仍产生适用 Comp。叶级 allowRetry=0 与局部 ID 消费分别只支撑位值和本地释放。"
    oracle: "O3。inputs/docs/stash_prefetcher.md 第 27–32 行为 IHI 0050E.b 2021-08-16 §7.3、相关字段和状态响应表、第 13 章的摘述和源码线索，正式可读原文及配置绑定待提供。"
    completion: "CHI 集成和 Home/协议负责人提供可读条款和当前配置。在实际外发沿、CHI 接受沿、Home 处理及 Comp 返回处按外部 UID 对账，在适用时限内比较排序、实际类型和返回映射，拒绝漏 Comp、错类型及违反同址排序。缓存与 snoop 义务由 S-CHI-CACHE-EFFECT 承接。"
    status: deferred
    reason: "OPEN-PROTOCOL-01。叶端无 flit 类型、Home 顺序及实际完成观测，需正式条款及集成路径证据。"
  - id: S-PROGRESS-CONTRACT
    requirement: P-PROGRESS
    stimulus: "父级和对端在合同明确后分别构造满足与违背所需负载、信用、响应假设的轨迹，保持两组竞争并记录真实许可、叶请求接受、外发及返回沿。"
    expected: "适用假设成立时按独立上界核对每项等待、交付及响应，超时、饥饿、待清偿与合法取消分开。假设不成立的控制仅验证适用性判定。"
    oracle: "O3。inputs/docs/stash_prefetcher.md 第 34 行明示待审，S-PROGRESS-DRAIN 的受控排空仅适用于已给定的环境脚本。"
    completion: "父级仲裁、响应源和性能负责人提供可执行负载、信用、服务界限及计时起止，配合集成测量或证明逐 UID 结清。"
    status: deferred
    reason: "OPEN-FAIR-01。未知系统公平性与时间上界；不能用本轮排空测试预算外推。"
  - id: S-RESET-EPOCH
    requirement: P-RESET-EPOCH
    stimulus: "按集成合同保留复位前一个已外发未完成的 A，控制源跨层断言、解除复位，恢复后实际接受并外发同 12 位叶 ID 的新 B。由对端在 B 再发前和再发后分别尝试呈现 A 的旧反馈，再呈现外部独立归属的 B 真实反馈作对照。各路注入许可由复位和返回合同决定。"
    expected: "A 有合同规定的唯一旧终态。旧反馈不得清偿 B，也不得在隔离窗口缓存后转送。B 只由真实的新反馈清偿一次。复位释放、链路排空或屏蔽窗口及复用许可由合同定义。"
    oracle: "O3。inputs/docs/stash_prefetcher.md 第 6–8、23、34 行给父级范围及开放问题，叶端的 ID 无纪元字段，复用后两个呈现位级相同。S-RESET-RESTART 的 O1/O2 仅覆盖叶级再发前的资格和真实新响应。"
    completion: "父级复位、接收链路和对端负责人提供跨层复位同步、旧操作终态、排空或屏蔽及 ID 复用条件。绑定复位边界、外部旧新身份、父级过滤、真实叶接受与消费沿，证明 A 已据合同处置且无孤儿义务，B 仅被新反馈清偿一次。"
    status: deferred
    reason: "OPEN-RESET-01。必须有复位域及接收链的真实隔离证据，叶级再发前的无资格观察只覆盖局部。"
  - id: S-CHI-CACHE-EFFECT
    requirement: P-CHI-COMP
    stimulus: "如果集成合同要求观察缓存填充或 snoop，使用父级实际外发并由 Home 处理的轨迹，在相关缓存接口和 snoop 端观察结果。"
    expected: "适用时由缓存/一致性合同决定结果，叶端握手只承担本地交接与释放。"
    oracle: "O3。inputs/docs/stash_prefetcher.md 第 30 行给出 Comp 与最终缓存状态之间的责任界面；叶级端口没有这些输出。"
    completion: "缓存及一致性集成负责人在适用的场景、端口和时限逐项对账，另行提交集成证据。"
    status: out-of-domain
    reason: "最终填充及 snoop 不在本叶观测面，由缓存和一致性集成负责人用对应端口、规范和运行证据承接。"
```

## 实现追溯、覆盖与交付边界

后续沿用现有工程职责。transactions 表达带 UID 的提示、请求候选/接受、响应呈现/消费、许可和复位纪元；env 和 driver 独占引脚驱动，monitor 同拍采样；model 基于输入身份、服务脚本和适用判据维护预期；checker 在实际观察点逐字段比较、记录反例、执行 D 和设施成对自检；coverage 根据真实达到、实际比较和结清的事实登记，tests 以 `pytest.mark.scenario` 关联唯一场景 ID 并选择事务历史。固定值对照、同源串项和漏账负对照进入相同检查路径。逐 UID 账、负向控制和实际采样的落点在实现阶段复核。

后续一致性自检比对设计的行为组成员、需求和检查点，本页的场景、结果域及状态，以及实际收集的 nodeid、比较位置和覆盖事件。多需求交叉的主要比较保持归属，未执行、未观察或缺判据分别记账。标签和分箱提供追溯与统计。

沿用 `COVERAGE-POLICY.json` 的原生 line 99%、branch 99%、toggle 90%，功能覆盖按各正权重 group、point、cross 默认 100% 及既有合同目标执行。必验场景和缺口审阅沿用原门槛。抽样计划、诊断适用域和 `na/out-of-domain` 处置不调整目标、权重或原生排除范围。

七项独立合同缺口继续 OPEN，各自的证据、关闭条件和承接方见 deferred 场景。`OPEN-EXEC-01` 由后续 ToffeeUT 阶段承接，分别核对真实构建、实际比较、签名完整运行及覆盖审阅，绑定真实 run、精确 nodeid 和所需波形窗口。保留合法激励下的实际失败及未证明义务。综合、formal 和系统集成范围各自需要相应证据。当前交付为场景、独立判据适用域和待执行的义务规划。


### 功能覆盖代码与消费入口

覆盖模块 (归档路径：`../../../coverage.py`)按设计主规格的 10 个行为族登记 14 项要求和 16 个检查点。叶端七组用 Toffee `CoverGroupDef` 实例化为 `stash_prefetcher.G-*`，组与点均使用 100% goal、默认正权重和单次命中门槛。关键交叉是同一 Toffee 点下的显式联合 bin，组合只在同一已核验的事件或相连历史上计算。联合点同样使用 100% goal。采用主动选择的有限交叉表，保留原生 line 99%、branch 99%、toggle 90% 及现有必验场景。下表给出的相位和范围同时约束后续 Monitor、checker 回调与报告解释。

| 行为族、检查点与场景 | Toffee 点、采样对象、相位与必要前态 |
|---|---|
| `G-HINT` · `CK-RECV` · `S-HINT-GATE`、`S-HINT-STREAM`、`S-HINT-BITS` | `sample_edge` 的 `hint_gate` 穷举非复位沿前四种 valid/enable 组合，只记录输入。由 checker 给出窗口清账及实际接受对照后，`hint_checked` 记录无额外身份、相邻提示身份、隔离 N→N+1 旁路及零/全一/最低位对照/高位别名。`disabled_old_uid` 由 `sample_disabled_hint_reconciled` 单独记录。`test_hint_gate` 从合格 A 的下一沿开始连续传入禁能异址 B、A 的实际接受、A 的实际响应消费和旧 ID 静默探测四份沿前快照。checker 比较每沿驱动值、实际 TX 字段和完整响应 ID，Trace 联结同一 UID 与一次清偿，并在恢复提示资格后执行 D。仅四沿实采 enable=0、完整 ID 握手匹配且禁能静默沿无额外请求或旧 ID 资格时计入。零/全一/最低位对照/高位别名为 64→48 位口级诊断，独立系统地址域仍由 `CK-ADDR-DOMAIN` 承接。 |
| `G-QUEUE` · `CK-QUEUE` · `S-QUEUE-HOLD`、`S-QUEUE-SWAP`、`S-QUEUE-FULL` | `sample_queue_reconciled` 在单槽排空已比对 UID 顺序及终态后，用事前账本的占用 0–16、沿前资格、已有空位和真实响应消费选联合 bin。空且阻塞、非满追加、保持、仅单出、非满同出入、满且无释放替换、满且 N 沿释放并追加、N+1 沿满交换、绕回分开。队列位置和候选丢弃由可区分历史推断，`CK-QUEUE-INTENT` 对应 `S-QUEUE-INTENT` 的原 gap。 |
| `G-LOCAL-ID` · `CK-ENTRY` · `S-ID-ALLOC`、`S-ID-REUSE`、`S-ID-REPEAT` | `accepted_id` 仅在真实请求握手记录 16 个完整局部 ID。已比较的分配前空位选唯一槽、最低空槽。重复地址与高位别名需要两笔已清偿 UID 的实际接受、可区分的占用 ID，以及第二笔被接受时第一笔仍在途。复用联合 bin 需要无等待队列及候选的沿 N 真实提示和响应消费、N/N+1 沿后稳定候选及其实际接受。全占用支最早 N+2 接受，已有空位支 N+1 接受且使用原先空位。重复策略与纪元隔离仍由相应 OPEN 场景承接。 |
| `G-LEAF-TX` · `CK-TX/CK-WAIT` · `S-TX-PAYLOAD`、`S-TX-WAIT` | `tx_phase` 记录无候选、等待、接受。比较入口仅在同一实际接受的 16 个字段均有 checker 匹配结果时记 `payload_checked`。`wait_checked` 分开空账、阻塞、阻塞换选、已发全满和开放后一次交付；等待前后信息由实际候选与已核验账本提供。无效拍载荷为 `na`。 |
| `G-LEAF-TX` · `CK-ARB` · `S-ARB-GROUP`、`S-ARB-HISTORY` | `arb_group_cross` 使用获选 ID、沿前候选集合和前次真实接受时的组历史，区分低/高单组、复位后双组初选高、低/高单组历史后的双组选择、双组两个轮转方向。`arb_history_cross` 分低/高组的历史首选胜出、当前最小和回退，区分 0/至少 3 个等待沿及其他组接受后的历史保留。层内用同候选异历史对照。历史首选自行失效未找到生产可达构造，保持原 gap。 |
| `G-LEAF-RSP` · `CK-RSP` · `S-RSP-MATCH`、`S-RSP-REJECT`、`S-RSP-EARLY`、`S-RSP-CONCURRENT`、`S-RSP-DUP` | `rsp_phase` 记录沿前实际 valid/ready。`rsp_result` 用已相比并完成核对的全宽 ID 及沿前账本分 0/15 匹配、乱序、有资格无 valid、无主、仅待发、0x010/0xFFF、高位别名、释放及重新分配后再发前的重复。`rsp_tx_cross` 需要同沿真实 TX、当沿响应及沿后资格，分首发同 ID 被拒与不同已发 ID 消费。`early_trace_checked` 须观察 N 后 ready、连续采样 N+1 或中途撤回再给以及真实一次消费。叶端错误码和数据为 `na`。 |
| `G-LEAF-RSP` · `CK-ENV` · `S-RSP-SOURCE` | `source_checked` 由测试源归属和持有比较结果触发。只在先前真实接受、完整 ID 连续呈现及最后真实消费后取正向 bin。诊断探针走叶端局部检查，故障注入走 `capture=False` 的设施自检。 |
| `G-PROGRESS` · `CK-ARB` 的受控排空，受 `CK-PROGRESS` 边界限制 · `S-PROGRESS-DRAIN` | `drain_checked` 要求容量历史达到 16 分配和 16 排队，明确受控服务、UID 全部核对、哨兵单独结清、16 个完整 ID 的静默探测。环境检查实际服务时序及 D 的期限。受控窗口待测，系统合同 `S-PROGRESS-CONTRACT` 仍 OPEN。 |
| `G-RESET` · `CK-RESET` · `S-RESET-CANCEL`、`S-RESET-HINT`、`S-RESET-RESTART` | `reset_cancel_cross` 采用同一无上升沿窗口的断言前后稳定取样、当前旧 ID 资格和恢复清账，分空闲、积压、待发、已发、混合。随后按复位内提示撤回/跨解除首沿、旧 ID 在再发前无资格及复位后双组初选高分别记录 `reset_restart_checked`。重新发送之后的旧新响应归属仍由 `CK-RESET-EPOCH` 承接。 |
| `G-PARENT-TX` · `CK-TX-PARENT/CK-ADDR-DOMAIN` · `S-TX-PARENT`、`S-ADDR-DOMAIN` | 父级采样、转换、地址重建和生产合法域缺观察或独立合同。沿用原 gap，叶级接受是将来跨层追踪的起点。 |
| `G-PARENT-RSP` · `CK-RSP-PARENT/CK-RESET-EPOCH` · `S-RSP-PARENT`、`S-RESET-EPOCH` | 类型过滤、同 ID 再发后旧副本及跨纪元隔离需要真实父级账本。沿用原 gap。 |
| `G-CHI` · `CK-CHI-COMP` · `S-CHI-COMP`、`S-CHI-CACHE-EFFECT` | 需要实际外发、Home 处理和版本匹配的协议合同。`S-CHI-COMP` 保持 gap，最终缓存填充和 snoop 仍由集成负责人承接。 |

每个环境实例创建一份 `Coverage`，在 Monitor 消费统一沿前快照时先调用 `sample_edge`。实际 mismatch 也可保留沿前输入与 DUT 观察的命中。checker 在完成指定比较后使用 `sample_*_compared`，完成跨拍结果及适用的逐 UID 账目后使用 `sample_*_reconciled`。`Stable` 用于显式沿后稳定或沿间复位观察，`Reconciled` 携带预期留存、实际接受、已比较、已清偿和禁止副作用的对账结果。等待期有效载荷的比较、受控完成期限与负对照仍在 checker 和 tests 实现。Monitor 标签只用于定位用例。功能 bin 计数和实际比较、终态及原始判定分别取证。

地址、完整别名域、响应时序及多轮混合事务空间按本规格的确定性边界和高风险交叉取样。联合 bin 只包含本表列出的合法或显式口级诊断组合。无效请求载荷、未导出响应数据和错误码保持 `na`；未证实的首选自行失效、外部域、真实系统上界和纪元隔离保留原处置。固定种子的后续补样扩展大空间观察，未选择组合仍未证明。

`check_contract` 对照解析后的两份合同块，核对组和 checkpoint 归属、场景结果状态基数及 OPEN 处置。`check_isolated_sampling` 使用 Toffee `capture=False`，检查复位屏蔽、输入组合、请求接受和字段比较的采样条件。定向运行 `results/20261211T031832Z-862be25d` 中，`tests/test_env_controls.py::test_coverage_adapter_isolated` 通过。`disabled_old_uid` 的 8 个合成拒绝样本均为零命中，1 个合成正样本命中一次。该轮清单 (归档路径：`../../../results/20261211T031832Z-862be25d/manifest.json`)记录正式功能组 0、原生输入 0。新禁能窗口的正式证据仍由 `OPEN-EXEC-01` 跟踪，须核对同次真实运行的 `tests/test_scenarios.py::test_hint_gate`、实际比较和终态、注册组及 bin 计数。


### 环境接线与完成检查

| 职责 | 实现与检查 |
|---|---|
| 引脚与所有权 | `env/bundle.py` 逐项检查实际 Picker 句柄、方向与宽度。登记入口用 Toffee Bundle 绑定 26 个逻辑字段。SignalDriver 管理七个事务和复位输入的 claim，XCommClockBackend 管理时钟。 |
| 整拍采样 | Agent 先驱动完整输入向量，等待 CombStable，要求 SamplingMonitor 固化同一沿前全部通道。Execution 推进一个上升沿，Agent 再取沿后传播快照。SamplingMonitor 订阅同一原生后端的 CombStable 事件。Checker 和 Coverage 由同一路径消费沿前快照，沿后状态只用于传播核对。 |
| 比较与身份 | `transactions.py` 保存预编提示 UID、地址及局部诊断。Checker 用 Scoreboard 比较固定候选字段、预编地址和显式提供的完整 ID。未提供精确 ID 时检查域、沿前占用和全宽响应归属，精确分配及仲裁由后续场景给出候选向量。Model 从同沿旧账核对响应和发送，再推进 UID、纪元和 ID 代次。 |
| 结束与释放 | 接受返回可用于后续响应的凭证。复位和候选丢弃需要显式声明受影响 UID。等待受场景预算约束。finish 先逐笔核对结束义务，再按指定窗口检查静默，且保持许可，不补响应、复位或提交提示。根 fixture 按 Scoreboard、Execution 与其组件、Backend、DUT 的顺序释放。 |

这套接线覆盖叶级候选及本地接受和响应。既有七项独立合同 OPEN 与 `OPEN-EXEC-01` 保留。


环境自检定向执行 `results/20261209T103610Z-b9cb87bf`。两个已登记测试文件共 10 个节点通过，9 个登记本次原生 DUT，1 个用隔离覆盖组核对采样。检查点覆盖同沿提示与发送、首发前后响应资格、不同 ID 同沿发送与消费、高位别名、错地址与错 12 位 ID、无接受和未响应、重复归属、复位纪元、claim 冲突及比较异常后的环境重入。辅助组 `capture=False`。运行节点、阶段与结果见 cases.json (归档路径：`../../../results/20261209T103610Z-b9cb87bf/cases.json`)，原生身份与清理见 manifest.json (归档路径：`../../../results/20261209T103610Z-b9cb87bf/manifest.json`)。正式覆盖目标与硬件验收范围沿用原合同。

当前 Picker 导出的 SWIG 事件迭代在 `results/20261209T102456Z-ddaf5c43/stderr.log` 中触发原生中止。应用内的 `env/backend.py` 用同一原生事件向量的索引读取委托 Toffee 后端现有转换，保留事件及其顺序。该接入取决于当前 SDK 的转换入口，升级原生包或 Toffee 时用同沿及异常关闭自检复核。稀疏事务采样使用 Toffee Iff 选择当拍有证据的点，原 bin、交叉及目标均沿用。


### 阶段 9 事务 API 与最小叶级闭环

当前基线为 `public-292ba8ef6 / DefaultConfig`，锁定 XSCache `a041f0750e8aa2a831298977e3fac3fbdde7c93b`。当前实例记录把叶端绑定在 `Prefetcher.stashPrefetcher`。已提供的补充规格第 12、18、22、32 行给出无 ready 的提示入口、对父级的请求交接和返回身份线索。其引用的 `CoupledL2.scala:612–634,734–755,779–782` 与 `CoupledL2.sv:2846–2873,5486–5490` 定位更外层请求仲裁输入 5、返回过滤和局部 ID 恢复。当前五文件闭包只包含叶端及其子模块。顶层 178–182 行确认 valid 与 enable 共同驱动入队资格，地址取位 47:0。顶层 162–177、213–215 行及条目 61–74 行给出全 12 位比较、发射后建立响应资格以及消费后释放的实现依据。补充规格、绑定记录和闭包均随已接受输入保留。提示源具体赋值和地址域、父级逐字段消费、返回路由与过滤条件及系统终态仍由 `S-ADDR-DOMAIN`、`S-TX-PARENT`、`S-RSP-PARENT`、`S-CHI-COMP`、`S-RESET-EPOCH` 承接。取得锁定版本的 producer/consumer 原件及适用 CHI 条款后再核实生产可达性和响应归属。

| 事务动作 | 准入和可观测结果 |
|---|---|
| 预编计划与提交 | `Hint(addr, uid, expected_id=...)` 是不可变计划。构造时校验地址、UID、布尔字段及可选预期的类型和位宽，构造器拒绝未知关键字或缺失地址，合格提示缺 UID 报错。顺序调用 `await env.offer(hint, tx_ready=...)` 提交一个输入沿。此入口选择已对齐的低 48 位代表地址、valid 和 enable 为真、非复位及显式局部预期 ID 0–15。64 字节对齐是本轨迹的取样条件，实际生产地址要求仍属于 `S-ADDR-DOMAIN`。 |
| 入口采样 | `CycleResult.sampled` 来自同一沿前快照与 checker 确认的 valid、enable、非复位条件，带 UID、纪元、沿号及完整实采 64 位地址。叶入口每个合格沿进入本地账；留存仍由后续交付或显式处置判定。 |
| 叶请求真正发射 | `CycleResult.accepted` 或 `await env.wait_for_accept(uid, timeout_cycles=...)` 给出同一 checked `Accepted`，关联实际 TxReq valid/ready 沿、全宽 ID、字段和 ID 代次。等待只在指定预算内向下一沿给许可。调用者可在整拍 `cycle(Cycle(accept_uid=...))` 预声明该沿应接受的已有待发 UID。历史发射凭证可查询，响应权限由当前在途归属独立校验。 |
| 合格响应 | `await env.respond(receipt)` 只接受 checker 签发且当前在途的那一对象，沿前 valid 和全宽 ID 与旧账比对，实际握手后才返回 `completed`。未拥有、重复或旧纪元凭证在驱动前拒绝。首发沿后的 ready 属于下一沿的资格。 |
| 端口压力 | `cycle(Cycle(...))` 保留整拍并发和精确相位控制。诊断可用原始 64 位提示、valid/enable 门控或 `ResponseProbe` 的全 12 位输入。有效探针仅可呈现给沿前无主 ID，避免真实消费已有工作。首发同沿早到以有效探针呈现，从下一合格沿用 checked `Accepted` 继续呈现相同的线值。带归属但 valid=0 的探针可测组合 ready。高位别名、非代表性对齐、无归属/提前或重复探针按叶口诊断解释。 |
| 取消与显式结清 | `assert_reset(cancel_uids=...)` 或 `reset(cancel_uids=...)` 须事先列出全部在途和待发 UID。候选丢弃由整拍脚本明确声明，适用性仍受 `S-QUEUE-INTENT` 限定。正常清偿、局部取消及候选丢弃逐 UID 登记。 `finish(timeout_cycles=..., observe_cycles=...)` 先要求债务已结清，再保持脚本的 TX 许可检查静默。需要检查 16 个局部 ID 时保持 ready=1，并使用 16 个连续观察沿。 |

后续基础 API 用例以 `S-TX-PAYLOAD` 隔离候选和 `S-RSP-MATCH` 单笔匹配为起点。复位释放并确认空态后，预编一个 UID、输入地址 `0x12345600` 和空态预期 ID `0x000`。从沿 N 的 `sampled` 核对 UID 和输入地址，沿 N 的发射应为空，沿后可见请求候选。在给许可条件下从 N+1 的沿前快照确认一次 TxReq 握手，比较该输入向量导出的地址、预先给定的全宽 ID 和 O2 的 14 个固定字段。发射后最早 N+2 才允许基于该凭证响应。该沿核对完整 ID、valid 和 ready 及恰好一次同 UID 清偿，沿后观察资格撤销。计划使用显式单沿预算，并按完成义务 D 另发一个地址和 UID 可区分的哨兵，再执行 16 沿静默。O1 的独立输入 UID、已发才可响应及逐 UID 守恒承担闭环判据。O2 固定向量承担叶级载荷及空态 ID 策略刻画，预期在运行前确定。测试通过事务 API 操作整拍与凭证。

定向设施对照登记在 `tests/test_env_controls.py::test_transaction_input_validation` 与 `tests/test_env_controls.py::test_public_api_separates_sampled_sent_and_completed`，覆盖缺项、未知项、类型和宽度、未建立发射历史、占用 ID 的有效探针、漏响应及重复反馈。原有错地址、错 12 位 ID、早到响应、背压释放和显式复位取消用例继续走同一比较路径。基础功能场景和签名全量证据由后续阶段取得。


### 阶段 10 独立参考模型与性质

模型绑定 `public-292ba8ef6 / DefaultConfig` 的 `Prefetcher.stashPrefetcher` 叶级接口。已验收的 `inputs/docs/stash_prefetcher.md` 第 8、12、18–23、27–34 行给出切分和依据线索，当前摘要与 `INPUT-PROVENANCE.json` 一致。叶级驱动计划、握手规则和逐 UID 守恒提供可以独立求值的测试侧判据。当前设计依据等级仍为 inferred/open。锁定 XSCache、CoupledL2 及 Arm IHI 0050E.b §7.3 和第 13 章的引文仍需要可读的生产者、消费者和协议原件。

| 判据 | 独立来源与适用范围 | 执行边界 |
|---|---|---|
| O1 · 握手、同源与唯一归属 | 来自预编的 `Hint`、`Cycle`、父级接受许可、适用窗口及设计主规格的叶级交接约定。合格提示有输入侧 64 位 UID。越过上升沿的请求凭证含该 UID、复位纪元、完整 12 位局部 ID、该 ID 本纪元的使用代次和接受沿。 | `checker.py` 在同一沿前快照核对驱动值和实际握手。计划指名 `accept_uid` 时要求指定 UID 真实交付。允许选择时，用预编候选关系核对，唯一匹配并实际握手才建立归属。等待中的不可区分候选只比较共同字段。不可区分的实际交付需要调整场景的身份判别输入。 |
| O1 · 精确一次、守恒及禁止副作用 | 每个合格 UID 在其轨迹中至多交付一次，已发未清偿的完整 ID 唯一。旧账中有主、凭证有效且同沿 valid 和 ready 才能清偿。明确的禁止发送窗口、允许丢弃和显式复位取消来自轨迹。 | `model.py` 分开待发、已发待响应、已清偿、候选丢弃和复位取消。沿前旧账确定响应资格，沿后传播只更新后续资格。一次响应只清自身 UID。显式完成检查对每个 UID 核对唯一终态及零债务，静默窗口再检查无意外交付或陈旧资格。 |
| O1 与 O2 · 字段、有效掩码和地址单位 | `Edge.tx` 以请求 valid 限定载荷。输入保存原始 64 位字节地址，输出按 O2 声明取低 48 位字节值。代表性对齐是脚本准入条件。O2 的 14 个固定字段见本规格字段表及 `StashPrefetcher.sv` 443–752。 | 仅在 valid 时要求齐全且比较字段。显式给定精确 ID 时逐一比较 16 个字段。允许分配自由度时，比较计划地址与 14 个常量，另查完整 ID 的 0–15 域和在途唯一性。覆盖的完整向量分箱需要 16 个固定期望字段全部匹配。 |
| O2 · 局部实现刻画 | `inputs/docs/stash_prefetcher.md` 第 12、18–23 行、顶层 129–217、443–769 及 `StashPrefetchEntry.sv` 61–79、103–107。涵盖低 48 位、局部编码域、固定向量、ready 的精确传播及叶级复位效果。 | 精确 ID、候选优先级、容量边界的留存或丢弃仅按场景预编的适用合同或 O2 刻画检查。模型不模拟内部槽、队列指针或仲裁历史。精确 ready 值沿前、沿后分别按已验证事件和分相账本核对。 |
| O3 · 独立合同缺口 | 生产者地址、提示许可及系统合法域，满载/重复策略，父级逐字段转换与反馈过滤，CHI 请求及 Comp 语义，有界进度和跨复位隔离。 | 继续保留 `P-ADDR-DOMAIN`、`P-QUEUE-INTENT`、`P-TX-PARENT`、`P-RSP-PARENT`、`P-CHI-COMP`、`P-PROGRESS`、`P-RESET-EPOCH` 七项 OPEN 及其 `next_action`。`OPEN-EXEC-01` 继续跟踪签名执行和剩余验证范围。 |

采样顺序为同拍输入和沿前旧账比较、实际接受和清偿核对、沿后同拍同 reset 与同响应 ID 传播核对、最后更新账本。完整观测值保留在原快照中。自由分配时，actual ID 仅在验证合法域、沿前无占用和候选比较后作为凭证的关联值。凭证载荷从已比较的计划字段构造。返回关联按该凭证及仍在途的全宽 ID 核对，时钟沿后形成的资格不能解释同沿的早到响应。取消清除在途资格并提升纪元，本纪元内复用同一 ID 提升代次。旧凭证在驱动前失败。叶级引脚无法区分两笔同 ID 的位级相同返回，父级的旧响应隔离仍由 `P-RESET-EPOCH` 承接。

#### 固定样本和成对错误规则

下列值在采样前冻结。基础向量采用 `UID=101`、地址 `0x0000_1234_5600`、单候选接收，脚本预编 O2 ID `0x000`。当前向量的全部请求字段为 `addr=0x0000_1234_5600, txnID=0x000, opcode=0x22, size=6, qos=0, tgtID=0, likelyshared=0, allowRetry=0, order=0, pCrdType=0, memAttr_allocate=1, memAttr_cacheable=1, memAttr_device=0, memAttr_ewa=1, snpAttr=1, expCompAck=0`。若在沿 N 收到合格提示，N+1 有许可并接受，N+2 使用该次凭证响应，则三沿的义务分别是待发、待响应和清偿，随后在无新工作窗口中没有额外请求。同一轨迹的 `allowRetry=1` 或漏报任一字段应在请求字段检查失败，且失败沿不得签发接受凭证。请求 valid 为 0 时任意引脚载荷没有比较资格。

| 区分点 | 合法或已知对照 | 冻结错误规则与应拒绝位置 |
|---|---|---|
| 字节与缓存行粒度 | 低位诊断输入 `0xABCD_0123_4567_89AB`，预期载荷地址 `0x0123_4567_89AB`。把最低位改为 0 时预期地址为 `0x0123_4567_89AA`。两条隔离轨迹使用各自预编 UID。 | 缓存行号 `0x0004_8D15_9E26` 或向下对齐 `0x0123_4567_8980` 都应在请求 `addr` 比较失败。此非对齐及高位刺激只核对候选叶级映射。 |
| 截断响应高位 | 先真实接受由 ID 域刻画允许的 `0x001`，用有效无归属探针 `0x101`，该沿前后均 unready，原账仍未清。下一沿以 `0x001` 的在途凭证清偿一次。 | 低四位或低八位比较都会给 `0x101` 误判 ready。沿前资格比较应先失败，账本仍保留该 UID。 |
| 首发同沿与独立并发 | UID 101 在 N+1 首发 ID `0x000`。同一沿有效 `0x000` 探针的沿前 ready=0、沿后 ready=1，完成数为零，N+2 的凭证成功一次。另一个配对历史在 N+1 同时给先前已发的 `0x001` 的有效凭证，只完成旧 UID，首发 UID 保持在途。 | 先登记首发再判断响应会使同 ID 沿前 ready 或完成错误。把首发同沿一律屏蔽也会错拒另一已发 ID。检查沿前 ready、授权清偿及沿后资格。 |
| 允许选择和唯一归属 | 两个待发 UID 地址不同且未预编 ID。任一匹配候选以空闲完整 ID 实际交付后仅该 UID 成为在途。另取两个地址相同且未预编 ID 的待发 UID，ready=0 时比较共同字段并保持两个待发。 | 死绑 FIFO 或某个 ID 会错拒第一组允许的选择。第二组只改为 ready=1 会得到不可唯一归属的交付，应拒绝签发凭证。需要精确选择的配对轨迹事先指定 `accept_uid`，同沿换为另一地址必须被拒绝。 |
| 重复、漏清与终态 | 一次合法反馈后执行显式结束检查并探测旧 ID 为 unready。复位取消轨迹在同一计划显式取消不同的一个待发与一个已发 UID，然后以新 UID 复用原 ID 并独立清偿。 | 原凭证重复提交或复用后的旧凭证在准入失败。遗漏一次反馈在 finish 报出待响应 UID。把已清 UID 再计作取消或丢弃，在唯一终态比较失败。取消少报一个 UID 在复位计划比较失败。 |
| 同纪元 ID 复用 | 旧 ID `0x000` 在本纪元第 1 代清偿，使用不同预编地址和 UID 再实际接受为第 2 代。再次呈现第 1 代凭证须被拒，第 2 代凭证可清偿一次。 | 仅比较数值 ID 的准入会让旧凭证清错 UID。检查凭证对象与当前归属，旧凭证失败时保留第 2 代债务。 |

后续模型自检可用冻结快照和独立字面值沿 `validate_stimulus`、`consume`、`assert_settled` 检查这些轨迹，先匹配合法对照，再使用代表性错误规则产生对照答案并定位首个拒绝点。单独翻转快照字段只能确认该比较路径。阶段 9 的真实设施对照继续保留在 `tests/test_env_controls.py`。本表提供样本及预期，实际模型自检、功能执行及父级验证分别取证。


### 阶段 13 逐场景入口

`workspace.json` 为 `stash_prefetcher` 登记 `tests`，pytest 根为 `ut_project`。下表列出相对该根的精确 nodeid。两份测试文件中的这些入口均为 `async (env)`，使用根 `conftest.py` 的真实叶级环境。每个模板的 `scenario` 标记指回本规格唯一场景 ID。用例文档串记录提示源、父级许可与响应角色或复位源，区分正常叶级轨迹与端口诊断，并明确实际沿前/沿后比较、O1 独立性质、O2 实现刻画及完成义务 D。[测试根登记](../../../workspace.json) · 阶段 13 测试模板 (归档路径：`../../../tests/test_scenarios.py`)

阶段 12 的签名定向运行选择下列两个 API 节点，登记 seed 为 1，结果 2 PASS、0 FAIL、0 ERROR。节点及波形属于该次运行的源版本。隔离样本使用冻结的 16 字段字面向量，沿前实际握手决定身份及消费，沿后观察资格传播。两节点均用新哨兵独立清偿，再探测完整 ID 0–15。阶段 11 的字段翻转、高位截断、漏账等模型对照隔离了比较路径，证据属于设施自检。API 测试 (归档路径：`../../../tests/test_api.py`) · API 运行用例记录 (归档路径：`../../../results/20261209T110525Z-da19a656/cases.json`) · 签名回执 (归档路径：`../../../results/20261209T110525Z-da19a656/receipt.json`) · 模型对照记录 (归档路径：`../../../results/20261209T105943Z-0916d145/cases.json`)

| 已执行 nodeid | 场景 | 代表轨迹和剩余结果域 |
|---|---|---|
| `tests/test_api.py::test_isolated_hint_request_response` | `S-TX-PAYLOAD` | 单候选实际接受沿比较 16 个有效字段。待实现双候选、单沿许可和字段串项。 |
| `tests/test_api.py::test_isolated_hint_request_response` | `S-RSP-MATCH` | 单候选匹配清偿，第二节点另观察 ID 1 无 valid 资格及 1→0 清偿。待实现 15→0、旁观 UID 及资格撤销。 |
| `tests/test_api.py::test_response_rejects_early_and_high_bit_aliases` | `S-RSP-REJECT` | ID 1 仍在途时拒绝 0x101、0x801。待实现空闲 ID、仅待发 ID、0x010、0xFFF 及 0、15 边界配对。 |
| `tests/test_api.py::test_response_rejects_early_and_high_bit_aliases` | `S-RSP-EARLY` | 首发沿拒绝消费、沿后建立资格、撤回后重呈才清偿。待实现 valid 和 ID 不间断、N+1 首次消费。 |

| Active 场景 | 待实现 nodeid | 阶段 13 状态 |
|---|---|---|
| `S-HINT-GATE` | `tests/test_scenarios.py::test_hint_gate` | 模板 |
| `S-HINT-STREAM` | `tests/test_scenarios.py::test_hint_stream` | 模板 |
| `S-HINT-BITS` | `tests/test_scenarios.py::test_hint_bits` | 模板 |
| `S-QUEUE-HOLD` | `tests/test_scenarios.py::test_queue_hold` | 模板 |
| `S-QUEUE-SWAP` | `tests/test_scenarios.py::test_queue_swap` | 模板 |
| `S-QUEUE-FULL` | `tests/test_scenarios.py::test_queue_full` | 模板 |
| `S-ID-ALLOC` | `tests/test_scenarios.py::test_id_alloc` | 模板 |
| `S-ID-REUSE` | `tests/test_scenarios.py::test_id_reuse` | 模板 |
| `S-ID-REPEAT` | `tests/test_scenarios.py::test_id_repeat` | 模板 |
| `S-TX-PAYLOAD` | `tests/test_scenarios.py::test_tx_payload_multiple_candidates` | 补充模板 |
| `S-TX-WAIT` | `tests/test_scenarios.py::test_tx_wait` | 模板 |
| `S-ARB-GROUP` | `tests/test_scenarios.py::test_arb_group` | 模板 |
| `S-ARB-HISTORY` | `tests/test_scenarios.py::test_arb_history` | 模板 |
| `S-RSP-MATCH` | `tests/test_scenarios.py::test_rsp_match_out_of_order` | 补充模板 |
| `S-RSP-REJECT` | `tests/test_scenarios.py::test_rsp_reject_unowned_pending_and_boundary_ids` | 补充模板 |
| `S-RSP-EARLY` | `tests/test_scenarios.py::test_rsp_early_held_to_next_edge` | 补充模板 |
| `S-RSP-CONCURRENT` | `tests/test_scenarios.py::test_rsp_concurrent` | 模板 |
| `S-RSP-DUP` | `tests/test_scenarios.py::test_rsp_dup_before_reissue` | 模板 |
| `S-RSP-SOURCE` | `tests/test_scenarios.py::test_rsp_source_receipt_ownership` | 模板 |
| `S-PROGRESS-DRAIN` | `tests/test_scenarios.py::test_progress_drain` | 模板 |
| `S-RESET-CANCEL` | `tests/test_scenarios.py::test_reset_cancel` | 模板 |
| `S-RESET-HINT` | `tests/test_scenarios.py::test_reset_hint` | 模板 |
| `S-RESET-RESTART` | `tests/test_scenarios.py::test_reset_restart` | 模板 |

上述 23 个模板各自保留 `assert False, "Not implemented"`，待阶段 14 批量接通真实采样、结果对照与完成义务。阶段 13 的 Checker 结果只用于确认模板登记和场景关联。默认复位释放会驱动空闲向量，`S-RESET-HINT` 的跨解除保持分支在实现阶段需要 Agent 支持受控保持，并沿用同一监视器和时钟所有权。

七条 `deferred` 场景和 `S-CHI-CACHE-EFFECT` 的出域责任沿用各自条目。仲裁历史首选自行失效的可达性缺口也沿用。七个独立合同缺口及 `OPEN-EXEC-01` 仍 OPEN，完整运行和正式覆盖结论留后续阶段。


## 既有规格记录

以下保留入库前的规格、基线观察及独立依据。旧状态描述属于其原记录，当前本轮交付及未闭环范围以正文和来源清单为准。

### StashPrefetcher — Verification spec

状态：`public-292ba8ef6 / DefaultConfig` 的 RTL2Spec 已由 Master 验收（`task-000015`，`output-master-20261208/validation.json` SHA-256 `437545f651ec1b1f0441affe5a5173489d2de8d2735a03cdc4d34291be496034`）。ToffeeUT 动态验收待执行。

#### 范围与假设

按[设计规格](../design/stash_prefetcher.md)分别记录提示、请求和响应事务。以接受历史、复位纪元和独立归属账本进行比较。正常场景遵守父级协议；接口诊断与系统合法场景分别报告。

#### 要求到验证项

| 设计要求 ID | 场景与合法前态 | 独立预期依据 | 观察与 checker | 用例/覆盖 |
|---|---|---|---|---|
| `P-RECV` / `FC-RECV` | 入口资格、地址类、禁能前后 | 接受历史和配置 | `CK-RECV` | `CASE-NORMAL` / `COV-RECV` |
| `P-QUEUE` / `FC-QUEUE` | 积压、容量、同沿入出 | 有界队列模型，覆盖策略待签核 | `CK-QUEUE` | `CASE-BOUNDARY` / `COV-QUEUE` |
| `P-ENTRY` / `FC-ENTRY` | 资源占用、分配及复用 | 独立事务身份账本 | `CK-ENTRY` | `CASE-BOUNDARY` / `COV-ENTRY` |
| `P-TX` / `FC-TX` | 仲裁候选、发送与等待 | 接受事件、当前设计仲裁策略 | `CK-TX`、`CK-WAIT` | `CASE-ARBITRATION` / `COV-TX`、`COV-WAIT` |
| `P-RSP` / `FC-RSP` | 合资格响应、跨 ID 并发及接口诊断 | CHI §7.3、实际接受历史 | `CK-RSP`、`CK-ENV` | `CASE-RESPONSE` / `COV-RSP` |
| `P-RESET` / `FC-RESET` | 空闲与在途复位、恢复 | 本地复位纪元，父级隔离待确认 | `CK-RESET` | `CASE-RECOVERY` / `COV-RESET` |

#### 完成条件与缺口

目标依据 Master 的原生 99/99/90 与正权重功能覆盖 100% 策略。需真实构建、签名全量、覆盖审阅与最终 Checker 产品 PASS。`OPEN-PROTOCOL-01`、`OPEN-INTENT-01`、`OPEN-FAIR-01`、`OPEN-RESET-01`、`OPEN-EXEC-01` 保持待确认；规格回执中的 simulation、formal 和 semantic_proof 为 Unrun。
#### 接入状态（2026-11-16）

`l2/stash_prefetcher` 当前为显式失败骨架，尚未完成真实 DUT 环境、合法激励、独立 oracle、checker 或覆盖。源码和 RTL 的绑定见对应设计规格及 `ucv info`。

本 DUT 负责自身合同，父级负责跨接口协作。参数变体逐一记录实际选择与结果；先审查合同是否一致，再决定完整 testbench 的复用。未执行的构建、冒烟及功能回归保持未验证。

## Schema2 入库与复验

- [RTL2Spec 来源逐行映射](stash_prefetcher-line-map.md) 保留规格段落与原证据的对应关系。
- 来源：Master `8800` / `task-000092` / `d0844e3e62f044ba8d3e9d02e1d6c4be`，签名全量 `results/20261211T041222Z-8188653b`。
- Master 项目语义：`INCOMPLETE`；功能覆盖 100.0% 仅适用于已登记计分范围。未确认要求和排除项保持原结论。
- [来源清单](../../../manifest/stash_prefetcher-ucagent.json) 保存收据哈希、逐节点结果和迁移关系。测试入口为当前 suite 的 `ucv run --dut`，历史单项目入口仅用于说明原运行。
