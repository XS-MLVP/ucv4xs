
# stash_prefetcher 验证规格

## 范围与依据状态

本规格绑定本轮 `l2/stash_prefetcher`、真实 RTL top `StashPrefetcher`、香山公开主线 `public-9b0eeb0a5` / 提交 `9b0eeb0a578200b0cff50e0f03f10d459adef1ab` / `DefaultConfig` 及当前五份 RTL。行为族、14 条要求和检查点沿用 [设计主规格](../design/stash_prefetcher.md)。当前 `input_inventory.json` 的 `documents` 为空，没有可独立确认要求的外部接口、协议或设计意图文件，因此本规格不把 RTL 推断提升为 `confirmed`，也不以 DUT 的实际输出作为正确性 oracle。

`behavior_matrix.status=planned` 表示已安排合法激励、观察相位、独立判据和完成义务，并不表示场景已经执行或通过。`gap`、`na`、`out-of-domain` 均写明缺失项、影响与承接边界；`scenarios.status=active` 表示可在当前叶级闭包按本规格实现和取证，`deferred` 表示缺少外部独立合同，`out-of-domain` 表示应由集成层观察。本阶段只细化计划，不填写尚未执行的 `pass` / `fail`，不沿用任何旧收据。

## 硬件事务、采样相位与身份

| 通道 | 生产者、接收端与实际端口 | 资格、载荷与观察语义 |
|---|---|---|
| 控制 | 时钟/复位源驱动 `clock`、`reset`；队列、条目和仲裁器接收 | `reset` 为高有效异步电平，可在两个上升沿之间断言。观察点区分断言前、传播稳定且下一上升沿前、以及解除后的首个受控合格沿；复位解除的精确生产约束仍待独立确认。 |
| 提示 | 上游提示源驱动 `io_recv_addr[63:0]`、`io_recv_addr_valid`、`io_recv_pf_en`；DUT 入口接收 | 入口无 ready。只有非复位上升沿前 `io_recv_addr_valid && io_recv_pf_en` 同时为 1 才记录一次提示事件；持续高电平若跨多个上升沿，每沿建立独立 UID。源在沿前稳定地址，观察保存原始 64 位值。 |
| 请求 | DUT 输出 `io_txreq_valid` 与 `io_txreq_bits_*`；父级接收端驱动 `io_txreq_ready` | 只有沿前 `io_txreq_valid && io_txreq_ready` 才在上升沿交付一笔，使用同一沿前稳定的完整 16 字段载荷。`ready=0` 的等待拍不消费候选；`valid=0` 时载荷不参与请求正确性比较。组合候选可在等待中变化，实际接受历史只由握手沿更新。 |
| 响应 | 父级返回角色驱动 `io_rxrsp_valid`、`io_rxrsp_bits_txnID[11:0]`；DUT 输出 `io_rxrsp_ready` | `ready` 是由当前沿前已发未清偿资格和完整 12 位 ID 匹配得到的组合传播，不依赖 `valid`。只有上升沿前 `valid && ready` 才消费一笔；`valid` 是需保持到握手或撤回的输入电平，`valid=0` 的匹配探测只观察组合 `ready`，不得记作消费。 |

单元测试只代驱上述上游和父级端口角色，不把上游整机行为或父级外发完成当成本叶观察。每个合格提示在输入侧预编独立 UID，并保存复位纪元、原 64 位地址、低 48 位字面值、完整 12 位局部 ID 和该 ID 的使用代次。每次上升沿先对同一沿前快照独立计算提示事件、请求接受、响应消费和复位状态，再原子更新账本；沿后稳定值仅用于后续沿或传播核对，不能回填当沿握手。

## 独立判据与适用范围

| 判据 | 来源、适用域与限制 | 检查落点和错误对照 |
|---|---|---|
| O1 · 独立事务性质 | 独立于 DUT 实现数据路径的预编输入、父级许可、完整 UID、接受/消费账和本地握手约定。适用于提示资格、单次交付、同源地址/ID、在途唯一、先请求后响应、精确一次、复位取消和禁止副作用。 | 由计划构造和沿前快照独立推导应发生的事件，再与实际握手表逐项比较。代表性错误包括只看 `valid`、等待拍记发送、地址/ID 串项、只看低四位、提前响应、重复响应、漏清一项和用 DUT 当前输出改写旧账。 |
| O2 · 当前实现刻画 | 当前 `inputs/rtl/StashPrefetcher.sv#L129-L217,L443-L769`、`OverwriteQueue.sv#L72-L161`、`StashPrefetchEntry.sv#L61-L79,L103-L107`、`TwoLevelRRArbiter_11.sv#L391-L401`、`FastArbiter_23.sv#L213-L308`。只刻画空旁路、容量、覆盖、精确 ID、固定字段、仲裁历史和复位行为。 | 用运行前冻结的 UID、字面向量和受控历史核对叶级外显行为，不从 live DUT 读取内部队列、掩码或输出生成 expected。O2 不是独立产品合同；即使与 DUT 一致，也只证明实现刻画而非设计意图正确。 |
| O3 · 未取得的独立合同 | 上游地址域、满队列/重复策略、父级转换与响应过滤、CHI、系统进度和跨复位隔离。没有启动时提供且不变的独立文件，当前均由 `open` 项和 deferred 场景跟踪。 | 取得可追溯合同及对应观察后再补独立 expected、正反控制和 completion；在此之前不得以 RTL 同源模型自证关闭。 |

请求字段统一使用 `io_txreq_bits_` 前缀。O1 检查同一次真实请求握手沿上 48 位 `addr`、完整 12 位 `txnID` 与同一 UID 同源；待发 ID 不建立响应资格。O2 当前固定候选为 `qos=0`、`tgtID=0`、`opcode=7'h22`、`size=6`、`likelyshared=0`、`allowRetry=0`、`order=0`、`pCrdType=0`、`memAttr_allocate=1`、`memAttr_cacheable=1`、`memAttr_device=0`、`memAttr_ewa=1`、`snpAttr=1`、`expCompAck=0`。这些常量只作为当前实现刻画；协议编码、目标路由及父级转换仍由 O3 承接。

## 独立模型实现与自检

模型实现位于 `model.py` 的 `Pending`、`TransactionLedger` 与 `FIXED_REQUEST`，比较逻辑位于 `checker.py` 的 `LeafChecker`，隔离 fixture 位于 `conftest.py`，快照自检位于 `tests/test_model_controls.py`。适用配置固定为当前 `public-9b0eeb0a5` / `DefaultConfig` 叶级闭包；模型只消费场景预编输入和受控沿前快照，不读取 live DUT 输出或内部状态。

身份与粒度明确分层：`uid` 由场景在提示输入侧预编，`epoch` 表示复位纪元，`generation` 表示同一完整 `txnID` 的使用代次；请求地址使用低 48 位字面字节地址，响应资格与消费以完整 12 位 `txnID` 为键。状态分别记录 offered、pending、inflight、completed、dropped 与 cancelled；只有沿前真实请求握手建立 inflight，只有同纪元真实响应握手消费一次，复位取消全部未清偿项并递增纪元，`finish` 不自动补响应。

`modelcheck` 负对照覆盖冻结 16 字段向量、错属性、缺字段、低 48 位映射及多种错误地址算法、完整 ID 与低位别名、首发同沿资格、同沿旧响应并发、等待拍不建立归属、漏响应、重复响应、复位取消及同 ID 复用代次。它们只证明模型与检查器的自检能力，不计入 DUT 功能覆盖，也不关闭 O3 的协议、队列意图、父级或跨纪元隔离缺口。

## 需求、行为族与场景承接

| 行为族 | 要求 → 检查点 | 等价类、结果域与场景 |
|---|---|---|
| `G-HINT` | `P-RECV → CK-RECV`；`P-ADDR-DOMAIN → CK-ADDR-DOMAIN` | 双资格组合、禁能期间旧项、连续高电平与空旁路见 `S-HINT-GATE`、`S-HINT-STREAM`；64→48 位字面及高位别名诊断见 `S-HINT-BITS`；合法系统地址和父级重建缺口见 deferred `S-ADDR-DOMAIN`。 |
| `G-QUEUE` | `P-QUEUE → CK-QUEUE`；`P-QUEUE-INTENT → CK-QUEUE-INTENT` | 无空位留存、非满追加、保持、单出见 `S-QUEUE-HOLD`；非满同沿入出见 `S-QUEUE-SWAP`；满覆盖、沿 N/N+1 释放边界和绕回见 `S-QUEUE-FULL`；生产可达性和允许丢弃/合并策略见 deferred `S-QUEUE-INTENT`。 |
| `G-LOCAL-ID` | `P-ENTRY → CK-ENTRY`，交叉 `P-QUEUE-INTENT`、`P-RESET-EPOCH` | 0 至 15 的完整域、单一及多空位见 `S-ID-ALLOC`；消费同沿与已有空位的复用边界见 `S-ID-REUSE`；重复地址和仅高位别名的独立身份见 `S-ID-REPEAT`。跨层重复策略和纪元隔离分别由 deferred 场景承接。 |
| `G-LEAF-TX` | `P-TX → CK-TX`；`P-TX-ARB → CK-ARB`，交叉 `P-TX-PARENT` | 完整 16 字段、同源地址/ID 和无效拍屏蔽见 `S-TX-PAYLOAD`；无候选、等待、待发响应资格和开放沿见 `S-TX-WAIT`；组界、双组切换与单组历史见 `S-ARB-GROUP`；同候选异历史、等待、回退和跨组交叉见 `S-ARB-HISTORY`；父级外发转换见 deferred `S-TX-PARENT`。 |
| `G-LEAF-RSP` | `P-RSP → CK-RSP`，交叉 `P-ENTRY`、`P-RSP-PARENT` | 全宽匹配、`valid=0` 组合 ready、乱序清偿见 `S-RSP-MATCH`；未拥有、仅待发、越域和高位别名拒绝见 `S-RSP-REJECT`；首发同沿、撤回无缓存和保持至 N+1 见 `S-RSP-EARLY`；同沿发送与旧响应并发见 `S-RSP-CONCURRENT`；消费后和再发前重复见 `S-RSP-DUP`；合法响应源归属与设施负对照见 `S-RSP-SOURCE`。 |
| `G-PARENT-TX` | `P-TX-PARENT → CK-TX-PARENT`；`P-ADDR-DOMAIN → CK-ADDR-DOMAIN` | 父级等待、换选、载荷转换和真实外发见 deferred `S-TX-PARENT`；系统地址域与重建见 deferred `S-ADDR-DOMAIN`。 |
| `G-PARENT-RSP` | `P-RSP-PARENT → CK-RSP-PARENT`；`P-RESET-EPOCH → CK-RESET-EPOCH` | 外部过滤、类型、逆映射和再发后旧副本见 deferred `S-RSP-PARENT`；跨复位同 ID 再发后的返回隔离见 deferred `S-RESET-EPOCH`。 |
| `G-CHI` | `P-CHI-COMP → CK-CHI-COMP`，交叉 `P-TX-PARENT`、`P-RSP-PARENT` | Stash 编码、排序与 Home Comp 见 deferred `S-CHI-COMP`；最终缓存填充和 snoop 由 out-of-domain `S-CHI-CACHE-EFFECT` 承接。 |
| `G-PROGRESS` | `P-TX-ARB → CK-ARB`；`P-PROGRESS → CK-PROGRESS` | 给定许可脚本下的受控容量排空与漏响应可检见 `S-PROGRESS-DRAIN`；系统负载、信用和服务上界见 deferred `S-PROGRESS-CONTRACT`。 |
| `G-RESET` | `P-RESET → CK-RESET`；`P-RESET-EPOCH → CK-RESET-EPOCH` | 异步取消空闲、积压、待发、已发及混合状态见 `S-RESET-CANCEL`；复位内撤回和跨解除保持见 `S-RESET-HINT`；历史清除与再发前资格见 `S-RESET-RESTART`；再发后的跨层旧响应隔离见 deferred `S-RESET-EPOCH`。 |

14 条要求均至少由一个场景承接；其中 23 个 `active` 场景覆盖当前叶级可观察行为，7 个合同缺口保持 `deferred`，1 个缓存/snoop 结果域保持 `out-of-domain`。`S-ARB-HISTORY` 的“保存首选在未接受且未复位时自行失效”保留矩阵 `gap`，不因实现有相应内部掩码就假定顶层可达。

## 等价类、抽样与关键历史

- 提示类穷举四种门控组合，并定向覆盖相邻合格沿、空且有条目旁路、所有 64 位字面边界及仅高位变化的端口诊断；生产端合法地址空间不从这些向量反推。
- 队列类使用沿前占用 0、1、15、16，构造保持、单项释放、非满同沿出入、满且无释放、满且有响应释放、释放后 N+1 同沿出入和超过一圈回绕。答案为输入 UID 顺序及实际握手历史，不读取物理槽号。
- ID 类覆盖完整 0 至 15、单一与多空位、无既有空位与已有另一空位时的响应同沿、重复地址、高 8 位及仅低位别名；身份按 UID 和接受因果区分，不按数值 ID 合并。
- 请求类分开无候选、等待、等待中新增候选、同沿单许可和连续许可；两级仲裁构造单组、双组、复位初态、同候选异历史、等待沿和跨组交叉，确保错误优先级会改变实际获选项。
- 响应类分开 `valid=0` 组合探测、真实握手、首发同沿、撤回后重呈、持续保持到下一沿、同沿另一 ID 发送、消费后重复、再分配未发送重复、越域和高位别名，并始终保留旁观 UID 与后续现有资格。
- 复位类分开空闲、仅队列、仅待发、仅已发、混合前态，以及复位内撤回和跨解除保持；断言稳定点与下一上升沿前分别观察，恢复后用新哨兵和完整 ID 静默探测防止漏清。
- 地址空间、12 位别名空间和任意长混合历史很大，本规格采用固定区分向量与高风险交叉，不要求全笛卡尔积。后续实现阶段只在已有定向覆盖稳定后，对尚未证明的组合使用固定种子约束抽样，并保存实际选择；系统地址、父级语义和进度上界仍不能由抽样关闭。

## 完成义务 D

1. 每条子轨迹在运行前固定前态构造、提示日程、请求许可、响应延迟、取消或允许丢弃项及预算。定向前态和编排段最多使用 256 个上升沿；到期未能通过端口历史核实前态时记“未达到”，不得继续假定前态成立。拒绝、等待和诊断窗逐沿检查零意外交付、零误消费及旁观 UID 保持。
2. 排空自脚本声明的服务恢复沿起最多使用 128 个上升沿。停止新提示，按脚本开放请求许可，并在先前已比较的真实请求握手之后最早下一沿返回响应，消费前保持完整 ID。逐 UID 分类为已交付且清偿、仍待发、已发待响应、本地复位取消或有明确规则的候选丢弃；非法资格拍不得静默补记为真实清偿，未分类或差异保留原判。
3. 排空后插入独立新哨兵，在其请求许可持续开放下最多 128 沿内完成一次请求和合法响应。再保持无合格提示、无有效响应且请求许可为 1，连续 16 个上升沿分别以完整 ID 0 至 15 探测响应资格，检查无额外请求或旧资格。窗口内任何应保留 UID 未交付、未比较或未清偿都记未完成；这些窗口只是受控轨迹观察预算，不构成 O3 系统级进度保证。

## 场景与结果域矩阵

下面 YAML 是当前验证规格的结构化场景和结果域矩阵。`behavior_matrix` 共 46 项：未执行的可观察路径为 `planned`，另有端口不适用的 `na`、可达性/合同缺口 `gap` 和缓存/snoop 出域项；`scenarios` 共 31 项，每条含唯一 requirement、硬件事务式 stimulus、独立或刻画性 expected、oracle 适用范围、completion 与 status。

```yaml
kind: verification
dut: stash_prefetcher
behavior_matrix:
- scenario: S-HINT-GATE
  outcome: 合格提示留存，无资格拍无新增
  status: planned
- scenario: S-HINT-GATE
  outcome: 有效但禁能与无效但使能均零新提示
  status: planned
- scenario: S-HINT-GATE
  outcome: 持续禁能期间已接收提示真实交付并清偿
  status: planned
- scenario: S-HINT-STREAM
  outcome: 连续合格采样及空有位旁路
  status: planned
- scenario: S-HINT-BITS
  outcome: 低位直传及仅高位改变的叶口诊断
  status: planned
- scenario: S-QUEUE-HOLD
  outcome: 无空位留存、非满追加、保持及单独出队
  status: planned
- scenario: S-QUEUE-HOLD
  outcome: 无入无出保持及单出后余项仍在
  status: planned
- scenario: S-QUEUE-SWAP
  outcome: 非满同沿出入取旧首并保留新尾
  status: planned
- scenario: S-QUEUE-FULL
  outcome: 满竞争的替换、保留与绕回
  status: planned
- scenario: S-QUEUE-FULL
  outcome: 满时 N+1 同沿出入保留旧首和新尾
  status: planned
- scenario: S-ID-ALLOC
  outcome: 空闲选择、全 ID 宽度及在途唯一
  status: planned
- scenario: S-ID-REUSE
  outcome: 消费同沿无另一沿前空位
  status: planned
- scenario: S-ID-REUSE
  outcome: 已有另一空位可同沿分配且不复用刚释放 ID
  status: planned
- scenario: S-ID-REPEAT
  outcome: 重复地址的独立身份及高位别名诊断
  status: planned
- scenario: S-TX-PAYLOAD
  outcome: 同源字段和固定值的实际握手交付
  status: planned
- scenario: S-TX-PAYLOAD
  outcome: 无效拍载荷值
  status: na
  reason: io_txreq_valid=0 时不存在可交付请求；父级仅在实际握手沿取载荷，checker 对无效拍载荷屏蔽。
- scenario: S-TX-WAIT
  outcome: 无候选、等待与开放后的一次交付
  status: planned
- scenario: S-ARB-GROUP
  outcome: 组边界、双组交替及单组历史偏好
  status: planned
- scenario: S-ARB-HISTORY
  outcome: 组内历史首选、回退及插入背压
  status: planned
- scenario: S-ARB-HISTORY
  outcome: 其他组真实接受不推进本组历史
  status: planned
- scenario: S-ARB-HISTORY
  outcome: 历史首选非空而自行失效时回退
  status: gap
  reason: 叶级未发候选持续有效，响应只改变已发项，复位同时清历史；当前闭包未证明可使保存首选未接受而自行失效的前态可达。需仲裁组件契约和可达刺激后补检。
- scenario: S-RSP-MATCH
  outcome: 全宽匹配、valid 独立及合法乱序清偿
  status: planned
- scenario: S-RSP-MATCH
  outcome: 匹配但无 valid，组合 ready 有效且零消费
  status: planned
- scenario: S-RSP-MATCH
  outcome: 叶端错误码和响应数据比较
  status: na
  reason: 当前响应输入只有 valid 与 12 位 txnID，没有错误码或数据字段；协议类型和真实来源由 deferred 场景承接。
- scenario: S-RSP-REJECT
  outcome: 未拥有、仅候选及全宽高位别名的端口拒绝
  status: planned
- scenario: S-RSP-EARLY
  outcome: 首发同沿拒绝、撤回无缓存与后续重新呈现
  status: planned
- scenario: S-RSP-EARLY
  outcome: 撤回后不缓存，重新呈现后才消费
  status: planned
- scenario: S-RSP-EARLY
  outcome: 持续呈现后在 N+1 首次可消费
  status: planned
- scenario: S-RSP-CONCURRENT
  outcome: 新发与另一已发 ID 响应同沿独立完成
  status: planned
- scenario: S-RSP-DUP
  outcome: 消费后及同 ID 再发前拒绝重复
  status: planned
- scenario: S-RSP-DUP
  outcome: 旧 ID 再分配但尚未发送时的重复拒绝
  status: planned
- scenario: S-RSP-SOURCE
  outcome: 测试响应源的合法归属与保持
  status: planned
- scenario: S-PROGRESS-DRAIN
  outcome: 给定许可下的容量排空与漏项可检
  status: planned
- scenario: S-RESET-CANCEL
  outcome: 沿间异步取消空闲、积压、待发和已发资格
  status: planned
- scenario: S-RESET-CANCEL
  outcome: 传播稳定且下一上升沿前无旧资格
  status: planned
- scenario: S-RESET-HINT
  outcome: 复位内撤回与保持到解除首合格沿
  status: planned
- scenario: S-RESET-HINT
  outcome: 跨解除后首个合格沿产生且仅产生新 UID
  status: planned
- scenario: S-RESET-RESTART
  outcome: 清除仲裁历史并划分同 ID 再发前资格
  status: planned
- scenario: S-ADDR-DOMAIN
  outcome: 生产地址合法域、单位和父级重建
  status: gap
  reason: OPEN-PROTOCOL-01：缺提示生产者合法地址域、对齐/单位及父级重建合同，叶口位测试无法闭合系统地址义务。
- scenario: S-QUEUE-INTENT
  outcome: 允许覆盖、必须保留和可合并的系统策略
  status: gap
  reason: OPEN-INTENT-01：缺独立丢弃、合并、可达性与准入合同，需设计负责人明确策略后补正反轨迹。
- scenario: S-TX-PARENT
  outcome: 父级等待消费和外发字段转换
  status: gap
  reason: OPEN-PROTOCOL-01：缺父级接线、等待保持/换选规则、QoS 与目标映射，无法绑定叶接受到真实外发。
- scenario: S-RSP-PARENT
  outcome: 类型与归属过滤、保持及常规再发后的旧副本
  status: gap
  reason: OPEN-PROTOCOL-01：叶口无外部来源、类型和完整 ID，需父级过滤、逆映射和保持合同。
- scenario: S-CHI-COMP
  outcome: 独立 Stash 编码、排序及 Home 完成
  status: gap
  reason: OPEN-PROTOCOL-01：缺适用 CHI 原文、配置绑定、真实外发/Home 观察；叶级字段值和局部 ID 消费不能证明协议完成。
- scenario: S-PROGRESS-CONTRACT
  outcome: 给定负载、信用与服务假设的系统上界
  status: gap
  reason: OPEN-FAIR-01：无负载、信用、服务间隔和进度上界合同，受控脚本排空不能外推系统级有界完成。
- scenario: S-RESET-EPOCH
  outcome: 跨纪元旧响应隔离与实际新请求清偿
  status: gap
  reason: OPEN-RESET-01：缺父级复位同步、排空/屏蔽和同 ID 复用隔离证据，再发后叶端口位级相同。
- scenario: S-CHI-CACHE-EFFECT
  outcome: 最终缓存填充和 snoop 完成
  status: out-of-domain
  reason: 最终填充及 snoop 不在当前叶级 26 端口闭包，由缓存和一致性集成负责人使用对应端口、合同与运行证据承接。
scenarios:
- id: S-HINT-GATE
  requirement: P-RECV
  stimulus: 从非复位空态开始，提示源在 io_recv_addr 驱动互异地址，使 io_recv_addr_valid 与 io_recv_pf_en 的 00、01、10、11 四种组合各跨一个上升沿。另在父级保持 io_txreq_ready=0
    时，于沿 N 以 11 接收地址 A；沿 N+1 保持 valid=1、使能 io_recv_pf_en=0 并呈现异址 B 一个沿。随后继续保持 pf_en=0，开放 io_txreq_ready，并在 A 实际请求握手后的较晚沿，由父级返回角色在
    io_rxrsp_bits_txnID 与 io_rxrsp_valid 上提交 A 的完整 12 位 ID，保持至采到响应握手。
  expected: 只有非复位上升沿前 valid&&pf_en 为 1 才建立一个提示事件。禁能只阻止新提示，不取消已记录的 A；A 不得在请求 ready=0 的等待沿交付，开放后的真实 valid&&ready 沿恰好交付一次，并在
    pf_en=0 期间的真实响应握手沿清偿一次。B 无 UID、无请求且无响应债务；任一看资格位的实现会多发。
  oracle: O1：独立输入事件账按互异地址、资格拍、父级许可和完整 ID 归属逐 UID 对账；O2：提供双资格采样与禁能仅作用于新入口的实现刻画；提示生产时序和禁能可达性仍见 O3。
  completion: 逐沿在沿前保存 valid、pf_en、地址、ready、response valid/ID；在真实请求与响应握手沿比较 A 的地址、完整 ID 和次数，确认这两个沿均处于 pf_en=0。随后在无新提示且仍禁能的窗口检查无
    B、无额外请求及 A 旧资格消失，再恢复资格发送新哨兵并执行完成义务 D。
  status: active
- id: S-HINT-STREAM
  requirement: P-RECV
  stimulus: 复位解除后的空态中，提示源在相邻上升沿 N、N+1 保持 valid=1、pf_en=1，依次驱入可区分地址 A、B；父级保持 io_txreq_ready=1。对照轨迹在 N+1 将 valid 拉低插入一个无效拍，再于
    N+2 接收 B。
  expected: 持续高电平上的每个合格上升沿各建立一个 UID，不把高电平只解释为一次边沿。空态旁路支中 A 最早在后续沿 N+1 交付、连续 B 最早在 N+2 交付；插入无效拍后 B 最早在 N+3 交付。空态额外入队会重发 A，抓边沿而非采样沿会漏
    B。
  oracle: O1：由输入资格拍和互异地址建立 UID，只按真实 valid&&ready 握手签署交付；O2：刻画空旁路、每沿采样与候选首次可见相位；生产端连续驱动条件仍属 O3。
  completion: 逐沿记录 N、N+1、N+2、N+3 的沿前提示与原请求、沿后候选及实际握手；比较相邻 UID 的顺序和交付拍，各由同纪元合法反馈清偿一次，无额外请求后执行 D。
  status: active
- id: S-HINT-BITS
  requirement: P-RECV
  stimulus: 逐笔隔离单个合格提示，待前一 UID 清偿后再由提示源在 io_recv_addr 驱动以下 64 位字面值并令 valid=pf_en=1 跨一个上升沿：0、0x0000_FFFF_FFFF_FFFF、A=0x0000_0012_3456_7800、A
    的最低位翻转值、以及仅高 16 位翻转但低 48 位仍为 A 的低位值。
  expected: 按 O2 当前输入映射，请求握手沿的 48 位 io_txreq_bits_addr 依次为 0、0xFFFF_FFFF_FFFF、0x0012_3456_7800、0x0012_3456_7801、0x0012_3456_7800；仅高位变化与同低位别名诊断可区分截取规则。强制对齐或错误拼接会改变字面输出。
  oracle: O2：当前 RTL 的低 48 位位级刻画；固定向量在运行前独立冻结。O3：当前没有提示地址种类、单位、对齐和高 16 位语义合同，因此这些只是叶端口诊断，不证明系统地址合法或父级重建正确。
  completion: 保存每个合格沿的完整 64 位地址，在实际请求握手沿比较对应 UID 的 48 位地址和次数；逐项合法反馈清偿，确认零额外请求后执行 D。
  status: active
- id: S-QUEUE-HOLD
  requirement: P-QUEUE
  stimulus: 父级先对 16 个不同请求完成真实握手但扣住响应，使全部条目占用。提示源在无沿前空位时以有效且使能的上升沿逐次建立互异积压提示，使待分配数量依次达到 1、15、16；在 1 和 15 子轨迹插入无提示、无响应、请求 ready=1
    的保持沿。对照支从已发项目队列中先对一个旧请求完成合法响应，在后续沿不送新提示并开放请求许可。
  expected: 等待沿不得消费条目或产生新请求；非满追加和相邻追加顺序由独立 UID 清单保持。单独释放项目后，只在后续沿将旧队首送往请求端口，后续请求按输入顺序各出现一次。空态误旁路、无操作沿清项或一次出队多项会改变序列或计数。
  oracle: O1：输入 UID 顺序、请求握手守恒和已发项目保持；O2：仅刻画 16 槽容量、队列顺序及不可直接读的内部占用。
  completion: 每沿同时保存提示资格、完整响应 ID 与请求握手；在保持沿核对无新请求，在释放后首个实际请求沿比较旧首地址和完整 ID。每消费一个已发项后才允许下一项真实交付，逐 UID 核对全部积压顺序和原在途项，各清偿一次并执行
    D。
  status: active
- id: S-QUEUE-SWAP
  requirement: P-QUEUE
  stimulus: 先让父级真实接受 16 个不同 ID 并暂不响应；提示源在全部条目占用时分别建立 1 个或 15 个地址互异的积压 UID。父级返回角色在上升沿 N 以 io_rxrsp_valid 和完整 ID 消费一个已发 UID。沿
    N+1 的沿前已有一个由上一沿释放形成的空位，提示源在该沿额外送合格新提示 X；相同前态的控制支只在 N+1 保持 valid=0。之后逐次释放条目并保持请求许可。
  expected: 非空同沿入出使用沿前积压状态：N+1 的实际请求握手取旧队首，同时 X 作为新尾保留，不能旁路 X 或覆盖旧首。沿前已释放的条目 ID 可用于 N+1 的旧首分配，X 在全部旧积压之后才在真实请求握手出现。控制支只交付原积压集合；漏留旧首、丢
    X 或改变顺序应可区分。
  oracle: O1：按提示输入顺序、真实响应消费和请求握手维护独立 UID 账；O2：刻画同沿旧首优先与旧、新项留存；1 与 15 分别覆盖单项和非满边界。
  completion: 用同一沿前快照记录 N 的完整响应消费和 N+1 的提示/请求控制，再采 N+1 沿后候选及后续真实握手。父级在每个请求握手沿比较完整 ID 与对应地址；逐项清偿新旧 UID，确认未响应旧 ID 保持资格、无漏发重发或误清偿，再执行
    D。
  status: active
- id: S-QUEUE-FULL
  requirement: P-QUEUE
  stimulus: 父级先真实接受 16 个不同 ID 并扣住响应，提示源再以 valid=pf_en=1 的 16 个上升沿建立互异积压 UID Q0 至 Q15。新提示 X 各以单个合格沿分别落在：无响应释放的满沿；沿 N 有合法完整
    ID 响应消费但沿前仍满；以及释放后的 N+1 沿。绕回支在确认满态后继续追加超过一圈的互异提示，再逐项释放。
  expected: 无释放沿与沿 N 入队沿在沿前均为满且无空闲分配，O2 预期保留 Q1 至 Q15 与 X，并丢弃旧 Q0；沿 N 刚消费的条目最早只能供 N+1 使用，不能在 N 提前复用。N+1 沿从队列取旧首 Q0，并追加 X，之后顺序为
    Q1 至 Q15、X；超过一圈后只保留最后 16 个待分配 UID。已分配在途项目不得被覆盖。
  oracle: O1：从资格事件、实际请求握手和响应消费沿检查每个 UID 及未分配积压，禁止已发 UID 被改写；O2：以冻结的 Q0 至 Q15/X 清单刻画覆盖、同沿边界与绕回。O3 的 P-QUEUE-INTENT 保留生产可达性和丢弃策略未决。
  completion: 沿前同步采提示、全宽响应和请求握手，严格区分 N 的真实释放与 N+1 可用空位；逐槽消费后核对实际请求地址顺序、完整 ID、弃项零交付和已发项仍具响应资格。保留项各交付并清偿一次，确认无跨项污染后执行 D。
  status: active
- id: S-ID-ALLOC
  requirement: P-ENTRY
  stimulus: 从复位后空态由提示源逐项送入可区分提示，父级对每个实际请求给 ready 并扣住响应，至少覆盖完整 ID 0 至 15。随后通过合法匹配响应增加一个空位，并构造两个可区别空位（如 2 与 11）且其余 ID 仍在途的前态，再由父级给新提示一次请求许可。
  expected: 每个实际请求握手的 12 位 txnID 必须处于 12'h000 至 12'h00F，高 8 位为 0，且在途 ID 不重复；已有单空位时只能复用该完整 ID，多空位时 O2 候选选择最低空位（2 而非 11），覆盖
    0、7/8 组界与 15。待发 ID 不能具有响应资格。
  oracle: O1：输入 UID、实际握手和分离的接受时序建立独立在途集合，检查唯一身份和地址/ID 同源；O2：提供 16 槽域和精确最低空闲候选的实现刻画，策略是否满足产品意图仍属 O3。
  completion: 在实际请求握手沿比较完整 txnID、48 位地址、高 8 位和对应 UID；原有 ID 继续保有响应资格，新请求只交付一次。为每个在途 UID 安排合法匹配响应并逐笔清偿，随后执行 D。
  status: active
- id: S-ID-REUSE
  requirement: P-ENTRY
  stimulus: 父级先真实接受 ID 0 至 15 并扣住响应。对照支先合法消费 12'h007，形成沿前既有空位；主支保持全占用。两支均无待发或积压提示且保持 io_txreq_ready=1。在上升沿 N，提示源以 valid=pf_en=1
    送异址新提示 X，同时父级返回角色以 io_rxrsp_valid 和完整 ID 12'h000 对旧请求完成一次响应握手；N+1 不新增提示、不释放其他条目。
  expected: 沿 N 消费的 12'h000 在该沿前仍占用，不得同沿重新分配。全占用支沿 N 无候选，N+1 才分配刚释放的 0x000，最早 N+2 在请求握手出现；已有 0x007 空位支在 N 即分配原空位，沿后可见 X，最早
    N+1 交付。统一延迟会漏掉已有空位的同沿分配，提前复用会抢到刚释放的 0x000。
  oracle: O1：独立保存 X 与旧 0x000 的 UID、ID 使用代次和接受/消费因果，核对在途唯一性；O2：刻画沿前空位、沿后候选和最早交付拍，精确分配策略仍属 O3。
  completion: 同一沿前快照核实 N 的合格提示、真实响应消费和零新请求握手；分别观察 N、N+1 沿后候选及 N+1、N+2 请求握手，比较 X 的地址与完整 ID。X 只在其新接受后建立响应资格并由新凭证清偿一次，旧 0x000
    无二次清偿，其他在途 ID 保持资格，之后执行 D。
  status: active
- id: S-ID-REPEAT
  requirement: P-ENTRY
  stimulus: 保持父级请求许可，先让地址 A 的 UID1 由真实请求握手接受并扣住响应，再由提示源发送完全相同 64 位地址 A 的 UID2。对照支发送低位不同的地址；另以只改变高 16 位而保留低 48 位的地址作叶端口诊断。每次仅保留一笔待发提示以消除接受归属歧义。
  expected: O2 当前实现不按地址合并或覆盖，UID1 与 UID2 各在真实请求握手交付一次，并占用不同在途 ID；仅高位不同的诊断仍按低位映射显示为与 A 相同。按地址去重会漏一次交付，第二次覆盖旧项会破坏 UID1 的地址/身份和清偿。
  oracle: O1：提示源在输入侧建立独立 UID，并以分离的接受时序消除同址归属歧义；O2：提供不合并和低 48 位映射的当前实现刻画；O3：重复提示是否允许合并或丢弃尚无设计合同。
  completion: 记录 UID1、UID2 的真实请求握手，分别保存完整 ID 与地址；先以 UID2 的新接受凭证清偿 UID2，再用 valid=0 与有效匹配确认 UID1 仍有资格，随后清偿 UID1。核对无额外请求，执行 D。
  status: active
- id: S-TX-PAYLOAD
  requirement: P-TX
  stimulus: 提示源先建立一个隔离候选，再建立两个地址相同的候选并令父级先保持 io_txreq_ready=0，随后只在一个既定上升沿开放 ready，之后再次阻塞。另以合成载荷位翻转作为检查器错误对照，不改变真实激励合法性。
  expected: 只有沿前 io_txreq_valid&&io_txreq_ready 同时为 1 才发生交付；每个实际握手沿的全部 16 个请求字段必须同源，48 位地址、12 位 txnID 与同一 UID 配对。O2 固定字段为
    qos=0、tgtID=0、opcode=7'h22、size=6、likelyshared=0、allowRetry=0、order=0、pCrdType=0、memAttr_allocate=1、memAttr_cacheable=1、memAttr_device=0、memAttr_ewa=1、snpAttr=1、expCompAck=0。任一字段错配或地址/ID
    串项应被拒绝。
  oracle: O1：独立输入 UID、地址、许可和实际握手检查同源及精确交付；O2：当前 RTL 的 14 个固定字段和低 48 位映射为冻结实现刻画，不证明协议语义；协议编码与父级转换由 O3 的场景承接。
  completion: 保存每个沿前 valid/ready 与完整候选；仅在真实握手沿逐字段比较 16 项和 UID 对应地址/ID，等待沿不计请求。先核对接受再签发响应归属，逐 UID 完成 D。
  status: active
- id: S-TX-WAIT
  requirement: P-TX
  stimulus: 分别从空账、仅一个待发 UID、以及 16 个已发未响应 UID 三种前态构造轨迹。父级将 io_txreq_ready 保持为 0 跨多个上升沿；等待期间用待发的已知完整 ID 和 io_rxrsp_valid=0 观察组合
    ready，并同时探测旧已发 ID。另在等待中由提示源新增可区分候选，之后只在既定沿开放一次请求许可。
  expected: 空账与全已发态无请求；全已发态有响应债务，恰好一笔待发时 valid 可因候选存在而拉高但 ready=0，故零交付、不建立响应资格。待发 ID 的组合 ready 为 0，已发未清偿 ID 在 valid=0 时仍可显示组合
    ready。等待沿不消费候选、不更新仲裁历史；开放沿只交付沿前被选中的那一笔，候选组合可在等待中变化。
  oracle: O1：用提示 UID、父级许可和已核对的接受/消费历史区分三种前态并拒收等待误消费；O2：刻画等待候选、响应资格和组合可见相位；父级是否允许候选换选由 O3 的 S-TX-PARENT 承接。
  completion: 逐沿保存请求 valid、ready、实际候选地址/ID，以及完整响应 ID、valid、ready。等待窗逐沿核对零请求握手、待发零响应资格和旁观已发项保持；仅在真实开放握手沿签署请求，之后才允许为相应 UID 响应。所有候选逐项交付清偿并执行
    D。
  status: active
- id: S-ARB-GROUP
  requirement: P-TX-ARB
  stimulus: 父级在 io_txreq_ready=0 时由提示源建立低组 ID 0 至 7 与高组 ID 8 至 15 的候选。先做复位后双组候选并连续给请求许可，保证相关接受沿前两组均有候选；另分别构造最后一次实际接受仅来自低组或仅来自高组的历史，再在背压中建立同一
    {0,8} 候选集合，随后只开放一次许可。
  expected: 复位后双组均有候选时 O2 先选高组；持续双组时按真实接受在组间切换。仅低组上次接受后，下一次双组首选低组；仅高组上次接受后首选高组。固定高优先或单组接受后无条件翻转至少会在一个对照中不符。等待沿不改变已选组，只有实际请求握手更新偏好。
  oracle: O1：核对每次真实握手所选 UID 属于沿前候选集合、地址/ID 同源且只接受一次；O2：刻画组界、复位初选和实际接受后的组偏好；O3 未提供系统公平性、服务上界或产品仲裁意图。
  completion: 沿前证明双组样本确实两组有效并记录候选集合，退化到单组的沿单独标记。每个真实请求握手沿比较组别、完整 ID、地址及先后序列，逐项合法反馈清偿后执行 D。
  status: active
- id: S-ARB-HISTORY
  requirement: P-TX-ARB
  stimulus: 在低组构造两支沿前候选均为 {0,1} 但历史不同的轨迹：A 在 ID1 已待发时先实际接受旧 ID0，响应旧 0 后再补新 0；B 仅旧 ID0 在等待时先实际接受，随后 ID1 才到达，再响应旧 0 并补新 0。补项阶段保持
    io_txreq_ready=0，并在许可前插入 0 个或 3 个以上等待沿。另构造接受后只剩 0 的回退支、高组 8/9 镜像支，以及低组历史期间插入一次高组真实接受的交叉支。
  expected: 相同当前候选集合下，历史保留项会影响下一次选择：A 在 ID1 曾与旧 0 同时在场时优先 ID1，随后再送新 0；B 在旧 0 接受时 ID1 尚未在场，因此先送新 0，再送 ID1。仅剩 0 时可直接回退；等待沿不得推进历史。低组历史期间的真实高组接受不应推进低组历史，之后的双组选择与未插入交叉的对照不同。
  oracle: O1：核对实际获选 UID 在当前候选集合内、地址/ID 同源且仅交付一次；O2：根据实际接受沿的候选历史给出当前实现刻画。保存首选在后续未接受且未复位时自行失效的叶级前态未证明可达，单独保留 gap。
  completion: 在每次请求许可前沿前对账两支确有相同候选集合与可区分历史；镜像支先占住另一组并在末段清偿，避免无意引入跨组候选。记录等待前后候选和全部实际请求握手，逐 UID 清偿后执行 D。
  status: active
- id: S-RSP-MATCH
  requirement: P-RSP
  stimulus: 父级先真实接受至少 ID0、ID15 和第三个旁观 ID，扣住响应。响应源先在 io_rxrsp_valid=0 时以完整 ID15 驱动 io_rxrsp_bits_txnID，随后在后续上升沿以 valid=1 提交
    ID15，再提交 ID0；第三个已发 ID 保持未反馈。
  expected: io_rxrsp_ready 仅由沿前已发未清偿的完整 12 位 ID 匹配决定，不依赖 valid：valid=0 且 ID15 匹配时 ready 为 1 但不发生消费；valid=1 的真正握手沿各精确消费对应 UID。合法反馈可乱序，ID15
    与 ID0 各清偿一次，第三个旁观 ID 始终保有资格。
  oracle: O1：以先前真实请求握手建立全宽 ID 资格集合，按沿前账本核对 ready 与握手，禁止把 valid=0 计为消费；O2：刻画 ready 的 valid 独立传播与消费后撤销；响应类型和来源语义仍属 O3。
  completion: 每个沿同时保存 valid、完整 ID、ready，以及沿后同 ID 的有效和无效探测；先从观察证明 valid=0 支零消费，再核对乱序清偿只移除目标 UID，旁观项仍可匹配。逐笔完成并执行 D。
  status: active
- id: S-RSP-REJECT
  requirement: P-RSP
  stimulus: 以受控单沿 io_rxrsp_valid=1 和完整 io_rxrsp_bits_txnID 逐一驱动以下无归属输入：从未发送的 ID、仅已分配但尚未请求握手的待发 ID、ID 0x010、ID 0xFFF，以及已发边界
    ID0 或 ID15 各自置 bit11 后形成的高位别名。每次探针后保留旁观真实在途项，并最终用精确合法响应确认其仍未清偿。
  expected: 任何未发送、仅待发、越出 0x000 至 0x00F、或仅低位相等而高位不同的 ID 都不得使 ready 为 1，也不得消费或缓存为未来资格；原已发边界 ID 仍仅由完整精确匹配清偿。只比较低 4 位或把待发当已发会错误释放边界身份。
  oracle: O1：由真实请求握手而非分配或待发建立全宽资格账，逐探针确认无目标被清除且旁观债务保留；O2：刻画完整 12 位比较的叶级行为。压力探针不是生产反馈覆盖。
  completion: 沿前保存 valid、完整 ID、ready 和沿后资格；每个拒绝探针记录零消费，随后以合法的 ID0/ID15 匹配证明原在途项仍存在并各消费一次。确认无缓存副作用，所有真实请求结清后执行 D。
  status: active
- id: S-RSP-EARLY
  requirement: P-RSP
  stimulus: 先由提示源留下唯一待发 UID，沿前已发账中没有它。父级在上升沿 N 将 io_txreq_ready 拉高，使请求首次真实握手；同时响应源在 N 沿前驱动 io_rxrsp_valid=1，并将 io_rxrsp_bits_txnID
    设为该待发 UID 的完整预期 ID。脉冲支在 N 后拉低 valid，保持 ID 到至少下一沿，再在 L≥N+2 重新驱动 valid=1；保持支从 N 到 N+1 连续保持 valid 与 ID。
  expected: N 沿前的资格账尚无该请求，因此 io_rxrsp_ready 必须为 0 且响应零消费；N 的真实请求握手后，组合 ready 才建立，允许 N+1 起消费。脉冲支在每次 valid=0 时仍显示组合资格但不消费，L
    才消费一次；保持支最早在 N+1 消费一次。用沿后发送状态回填 N 会错误提前消费，隐藏缓存会在撤回时记完成。
  oracle: O1：只用 N 沿前已发未清偿账判定响应，把 N 的请求握手在该沿后加入资格；O2：刻画发送后才建立资格、valid 独立和消费后撤销的无缓存传播；首发同沿是受控端口诊断，独立正向并发见 S-RSP-CONCURRENT。
  completion: 同拍保存 N 沿前的请求与响应完整 ID、valid/ready 及两个握手，另在传播稳定后观察同 ID ready。核对脉冲每个撤回沿零消费、保持支 N+1 一次消费、两支沿后资格正确，再以 valid=0 证明已失效。按真实消费更新唯一终态并执行
    D。
  status: active
- id: S-RSP-CONCURRENT
  requirement: P-RSP
  stimulus: 先让旧请求 A 完成真实握手并扣住响应，再由提示源建立一个不占用 A 当前 ID 的新待发请求 B。父级在上升沿 N 对 B 给出 io_txreq_ready=1，同时响应源以 io_rxrsp_valid=1 和 A
    的完整 ID 提交旧响应。诊断对照在相同前态下，N 对 B 的预期 ID 提前给单沿响应；随后仍按合法账本应答 A 与 B。
  expected: 合法支在 N 同时发生 B 请求握手和 A 响应握手；沿后 A 失去响应资格，B 才获得资格，因此 N 沿前对 B 的响应必须不 ready。诊断支只接受 B，A 仍待响应；整通道互斥会吞掉一个合法事件，先序更新发送账会在诊断支误消费
    B。
  oracle: O1：在同一沿前账本上独立求请求和响应事件，再原子更新，使用不同 UID 区分两通道；O2：刻画同沿发送另一 ID 与消费已发 ID 的资格边界。
  completion: 保存 N 沿前两通道完整 ID/handshake 和沿后 A、B 的 valid=0 ready 探测；核对合法支一收一发、诊断支仅接受 B 且 A 仍可清偿。按真实消费逐笔完成，任选第三旁观 UID 保持不变，随后执行
    D。
  status: active
- id: S-RSP-DUP
  requirement: P-RSP
  stimulus: 父级先以合法匹配响应精确消费 A。随后响应源用完整 A ID 和单沿 valid=1 发送重复反馈。之后提示源分配与 A 相同物理 ID 的新 UID B，但父级保持 io_txreq_ready=0，使 B 仅待发；再次发送同一旧
    ID 的单沿探针。最后撤去探针，开放请求许可让 B 实际握手，再由响应源提交 B 的新合法响应。
  expected: A 消费后及 B 仅待发时均无响应资格，重复旧 ID 的 ready 必须为 0，不消费也不缓存；B 仍须在其真实请求握手沿交付一次，并由新的合法响应清偿一次。旧 ready 粘滞、把分配视同发送或缓存旧反馈会错误释放
    B。
  oracle: O1：以 UID、完整 ID 和使用代次分离 A/B 两代，不把同数值 ID 当同一身份；O2：刻画消费后和再发前无资格；再发后外部旧副本的过滤由 O3 的 P-RSP-PARENT 承接。
  completion: 每次重复探针在沿前核 ready=0、沿后证实 A 已完成且 B 仍待发；B 实际握手后再核对沿后资格和新响应的一次清偿。检查无额外 UID 副作用并执行 D。
  status: active
- id: S-RSP-SOURCE
  requirement: P-RSP
  stimulus: 父级返回角色仅从已经检查并确认的真实请求握手账中选取一个当前已发未清偿 UID，驱动 io_rxrsp_valid=1 与完整 io_rxrsp_bits_txnID，并保持线值至上升沿采到 io_rxrsp_ready=1。另在环境自检中使用候选冒充实发、重复调度、消费前改
    ID 三类合成注入，作为设施错误对照。
  expected: 正常正向源每次呈现都可归属到唯一在途 UID，且从首次 valid 到真实握手保持完整 ID；不得替未接受候选制造响应债务。三类设施控制必须被归属或保持检查拒绝；它们不计入 DUT 功能失败或功能覆盖。真实叶端对匹配输入可立即组合
    ready，不要求人为制造握手等待。
  oracle: O1：先前真实请求握手、全宽 ID 账和响应源发射约束；环境负对照用于验证 checker，不是 RTL 反例。O3 继续保留上游父级实际反馈的生产契约缺口。
  completion: 正向保存首次呈现到真实握手的 valid、完整 ID、ready 与稳定期，无悬空保持或双发，清偿后执行 D；设施负对照必须在同一 checked 路径被拒绝并保留设施自检记录。
  status: active
- id: S-PROGRESS-DRAIN
  requirement: P-TX-ARB
  stimulus: 提示源用互异地址分别构造至多 16 个已发未响应和 16 个待分配提示的容量历史；父级和响应源按运行前声明的有限阻塞、开放许可和响应延迟脚本服务，不依赖默认无限许可。控制支在相同请求接受历史中故意不返回最后一个已接受请求的响应，其余事件保持一致。
  expected: 在给定的脚本服务条件满足时，每个仍存活 UID 必须最终完成一次真实请求握手并收到一次合法匹配响应；省略最后一笔响应时，该 UID 即使请求已静默也必须保留为已发待响应而未完成。受控排空只说明该脚本内的有限进度，不能外推系统级等待或服务上界。
  oracle: O1：由输入、父级许可和已检查握手约束每个 UID 的终态与守恒；O2：用于构造容量和候选留存；O3 的 P-PROGRESS 仍需独立负载、信用与上界合同。
  completion: 在新提示停止、许可按脚本开放时运行完成义务 D；逐 UID 区分已交付并清偿、仍待发、已发待响应、明确取消或覆盖丢弃。控制支必须留下那笔可见债务，不能因请求静默而误记完成。
  status: active
- id: S-RESET-CANCEL
  requirement: P-RESET
  stimulus: 控制端在两个上升沿之间拉高异步 reset，分别从空闲、仅队列积压、仅待发、仅已发未响应和同时含队列/待发/已发的混合前态进入。断言前以 valid=0 和旧完整 ID 探测响应资格；对照轨迹不拉复位，并用相同许可与服务流程处理旧项。
  expected: 复位传播稳定后且下一上升沿前，请求 io_txreq_valid 必须为 0，所有旧已发 ID 的响应 ready 必须为 0；恢复后旧队列、待发和已发 UID 不得重现，也不能被新 ID 误清偿。同步清除错误会在下一沿前仍保留资格，漏清局部状态会在恢复排空时暴露。条目地址寄存器可保持旧值，只要状态不构成有效事务。
  oracle: O1：从断言前实际事件建立旧纪元 UID 账，逐项核对断言后无旧资格、恢复后无旧交付；O2：刻画异步清除的叶级范围与无效载荷屏蔽；精确解除约束和外部旧请求终态仍属 O3。
  completion: 在断言前和沿间传播稳定点保存 reset、请求 valid、旧 ID/ready；解除后在新纪元受控服务下确认旧 UID 零重现、零旧响应消费，随后完成新哨兵及 16 个完整 ID 静默探测。旧项只记本地取消，不能记完成；执行
    D。
  status: active
- id: S-RESET-HINT
  requirement: P-RECV
  stimulus: 复位保持为 1 时，提示源先以 valid=1、pf_en=1 在 io_recv_addr 呈现唯一地址 A 并跨过一个上升沿，然后在 reset 解除前撤回 valid。另一支在复位内开始驱动唯一地址 B，保持 valid=pf_en=1
    直到受控解除后的首个上升沿。控制端在非上升沿采样相位解除 reset。
  expected: 复位有效时 A 不建立新事务、零请求、零响应债务；B 只在复位解除后的首个合格上升沿建立一个新 UID，不得因复位内持续有效而重复或提前登记。A 或 B 在复位内错误建账会造成多发，错误禁止首沿会漏掉 B。复位后无效条目中残留地址无需清零。
  oracle: O1：按复位纪元、复位期间资格屏蔽和解除后首个有效沿建立 UID；O2：刻画复位屏蔽与后续有效请求；生产端复位解除时序仍属 O3。
  completion: 分别保存复位内上升沿、解除时点和解除后首个合格沿的 reset、valid、pf_en、地址；实际请求握手与合法反馈确认 B 恰交付和清偿一次，A 零出现，零额外请求，随后执行 D。
  status: active
- id: S-RESET-RESTART
  requirement: P-RESET
  stimulus: 先建立复位前历史：父级只实际接受低组 ID0 的旧请求 A 并扣住响应，使旧低组偏好形成；控制端在上升沿间断言 reset，故 A 成为旧纪元本地取消。按受控相位解除后，在旧 ID 0x000 尚无新发送时先用 valid=0
    探测并施加一次无效诊断响应，再确认其零资格、零缓存。随后提示源以互异新地址从空态建立双组候选，使新 UID B 分配到 ID0；父级先保持 io_txreq_ready=0，再开放一次。另以无旧历史的干净复位相同候选作对照。
  expected: 旧 A 本地取消，ID0 在 B 实际再发前无任何响应资格，旧探针不消费也不缓存。复位清组间和组内历史；恢复后的首个双组真实请求握手按 O2 选择高组，与保留旧低组历史的错误结果可区分；B 在实际请求握手后才获得新响应资格，并只由当前
    B 的合法反馈清偿一次。
  oracle: O1：为旧 A 与新 B 保存不同纪元、UID、地址和接受因果，同数值 ID 不合并身份；O2：刻画异步清除、无效载荷屏蔽与复位后初始仲裁；再发后旧新线值相同的隔离由 O3 的 P-RESET-EPOCH 承接。
  completion: 保存复位稳定点、再发前两类响应探针、恢复后候选与实际请求握手，比较高组初选和新地址/完整 ID。A 记本地取消，B 由新接受后反馈清偿一次；确认旧请求不重现、探针无误消费，其余新 UID 按 D 结清。
  status: active
- id: S-ADDR-DOMAIN
  requirement: P-ADDR-DOMAIN
  stimulus: 取得当前生产者与父级合同后，由提示源在 io_recv_addr 和双资格沿提交合同规定的合法边界值、对齐值、两个按地址单位或重建规则应可区分的异址以及同址控制；同时观察叶请求 48 位地址和父级实际外发地址。
  expected: 按独立地址映射核对有效位、单位、对齐、高 16 位语义、截取及父级重建。应可区分的合法地址不得别名化；错误移位、未授权截断、同址多义或跨项地址污染应被独立判据拒绝。当前叶端口位级诊断不能代替这项系统地址义务。
  oracle: O3：需要当前版本提示生产者地址合同、父级消费映射和配置绑定。当前五份 RTL 只能提供 observed characterization，不能独立确认合法地址域。
  completion: 待生产者、父级和协议负责人提供可追溯合同后，逐 UID 对账 64 位提示、叶 48 位请求、父级实际外发地址、单位、身份及无未授权别名；取得依据前保持 deferred，不计通过。
  status: deferred
  reason: OPEN-PROTOCOL-01：缺提示生产者合法地址域、对齐/单位及父级重建合同，叶端位测试无法关闭系统地址义务。
- id: S-QUEUE-INTENT
  requirement: P-QUEUE-INTENT
  stimulus: 设计方确认正常可达的满载竞争和重复提示后，由提示源在 io_recv_addr 与双资格沿送入必须保留、允许丢弃、可合并或不得合并的成对 UID；父级按合法许可与响应脚本驱动请求和反馈，并沿竞争时点及逐槽排空观察每个提示终态。
  expected: 独立策略应唯一规定每个 UID 必须保持、合并、保留新项或允许丢弃的终态。多发应合并项、丢失应保留项和覆盖已分配项均应可区分；不能用当前 RTL 的覆盖行为倒推产品要求。
  oracle: O3：需要设计负责人提供本配置的容量、并发、重复提示、合并及丢弃合同；当前 RTL 只作实现刻画。
  completion: 待获得独立合同后，逐 UID 对照真实请求握手、响应消费、明确丢弃及无副作用终态，并补生产可达性正反对照；依据缺失前保持 deferred。
  status: deferred
  reason: OPEN-INTENT-01：缺合法并发、重复提示合并/留存和满队列丢弃策略，无法独立判定当前覆盖行为是否符合设计意图。
- id: S-TX-PARENT
  requirement: P-TX-PARENT
  stimulus: 取得当前父级合同后，用来源、地址、身份和属性可区分的合法提示驱动叶端，构造父级不 ready 的等待、等待期候选变化、真实叶接受与随后外发；同步观察叶 io_txreq 端口、父级交接、外层仲裁和实际外发端口。
  expected: 未被叶请求握手接受的候选不得外发；等待期是否允许换选按父级合同判定。按独立映射核对身份、地址、QoS、目标、属性、接收时机和次数，禁止错路由、漏发、重复或等待候选被抢收。
  oracle: O3：需要当前父级接线、ready 来源、等待保持/换选规则、QoS、目标路由和字段转换合同；叶端口只提供交接起点。
  completion: 父级与集成负责人提供合同时，对齐叶接受、父级交接、外层仲裁和实际外发各沿，逐 UID 核对完整载荷、恰好一次和取消终态；取得前保持 deferred。
  status: deferred
  reason: OPEN-PROTOCOL-01：缺当前父级接线、等待稳定/换选规则、QoS 策略和目标映射，无法从叶口证明父级转换与真实外发。
- id: S-RSP-PARENT
  requirement: P-RSP-PARENT
  stimulus: 按当前配置的真实外发账本生成合法外部反馈，并设置错源、错响应类型、以及仅局部低位相同而外部身份不同的对照。先清偿旧 A，再以相同叶局部 ID 实际外发新 B；在 B 再发前和再发后分别呈现旧 A 的反馈及外部独立归属的
    B 新反馈。
  expected: 父级只应接受归属当前已外发请求的合法响应，恢复正确完整 12 位局部 ID 并在 io_rxrsp 上恰好交付一次。错误来源、错误类型、同低位他源及旧重复不得提前释放、延后缓存或清偿 B；反馈等待保持按合同核对。
  oracle: O3：需要父级响应过滤、类型判断、外部完整 ID 到叶局部 ID 的逆映射、来源保持和重发归属合同；叶口没有这些元数据。
  completion: 父级接收负责人提供合同后，关联外部外发/响应和叶端沿前资格、消费沿，逐 UID 证明授权响应一次、拒绝项零副作用；取得前保持 deferred。
  status: deferred
  reason: OPEN-PROTOCOL-01：叶口缺来源、类型和外部完整 ID，无法证明父级过滤及同 ID 再发后的旧响应隔离。
- id: S-CHI-COMP
  requirement: P-CHI-COMP
  stimulus: 取得适用 CHI 版本、配置和真实集成路径后，由父级实际外发请求并获协议接受，构造同址请求序列、异址控制及 Home 放弃提示对照；观察实际 flit、Home 处理、响应类型和完成返回，不以叶口 io_rxrsp 握手推定
    Comp。
  expected: 按独立 CHI 条款核对 Stash 编码、地址、size、属性、允许的 Retry 行为和同址排序；若 Home 放弃提示，仍须按条款检查适用的 Comp 返回。叶端固定字段和局部 ID 消费只能覆盖叶交接，不能替代协议完成。
  oracle: O3：需要当前配置绑定的可读 CHI 条款、父级外发路径、Home 状态响应表和实际集成观察；当前 RTL 与叶口不足以独立确认。
  completion: 协议、父级和 Home 负责人提供合同与观察后，在实际外发、协议接受、Home 处理和响应返回沿逐外部 UID 对账编码、排序、类型及完成；取得前保持 deferred。
  status: deferred
  reason: OPEN-PROTOCOL-01：缺当前 CHI 原文、配置绑定、真实外发/Home 响应观察，叶级 allowRetry 和 ID 消费不能证明协议完成。
- id: S-PROGRESS-CONTRACT
  requirement: P-PROGRESS
  stimulus: 父级和对端在合同明确后分别构造满足与违背负载、信用、许可和响应假设的轨迹，保持双组竞争并记录真实服务许可、叶请求握手、外层外发和响应返回；计时起点与取消条件按合同设置。
  expected: 适用假设成立时按独立上界检查每项等待、请求交付和响应完成，区分超时、饥饿、合法取消、协议阻塞及未清偿。假设不成立的控制只验证前提是否满足，不能把受控排空预算外推为系统保证。
  oracle: O3：需要父级仲裁、响应源和性能负责人提供合法并发、服务间隔、信用及进度上界；S-PROGRESS-DRAIN 只给给定脚本下的叶级有限完成。
  completion: 合同提供后配合集成测量或独立证明，逐 UID 核对计时端点、上界和未完成义务；取得前保持 deferred。
  status: deferred
  reason: OPEN-FAIR-01：没有负载、信用、服务间隔和进度上界合同，受控排空不能证明系统级有界完成。
- id: S-RESET-EPOCH
  requirement: P-RESET-EPOCH
  stimulus: 按集成合同在复位前保留一笔已外发未完成的旧请求 A，控制源跨层断言并解除复位；恢复后实际接受并外发复用相同叶 12 位 ID 的新请求 B。对端分别在 B 再发前和再发后呈现 A 的旧反馈，再呈现外部独立归属的 B 新反馈作为正对照，注入许可遵守复位和返回合同。
  expected: 旧 A 具有合同规定的唯一旧终态，旧反馈不得清偿 B，也不得在隔离窗口缓存后转送；B 只由外部可归属的新反馈清偿一次。叶级再发前无资格只能证明本地状态，无法区分再发后位级相同的旧、新反馈。
  oracle: O3：需要父级复位同步、旧请求排空或屏蔽、接收链路隔离、外部身份和 ID 复用合同；叶口没有复位纪元或外部完整 ID。
  completion: 父级、接收链路和对端负责人提供合同后，绑定复位断言/解除、A/B 外部身份、父级过滤和叶消费沿，证明 A 按合同终态且 B 仅被新反馈完成；取得前保持 deferred。
  status: deferred
  reason: OPEN-RESET-01：缺跨层复位隔离及同 ID 复用合同，再发后旧新响应在叶口引脚上相同，无法仅由叶端判定。
- id: S-CHI-CACHE-EFFECT
  requirement: P-CHI-COMP
  stimulus: 若集成合同要求验证最终缓存填充或 snoop 完成，则由父级实际外发并由 Home 处理对应 Stash，在相关缓存接口和 snoop 端观察最终状态与完成事件。
  expected: 最终缓存填充、snoop 响应及一致性终态由适用缓存与协议合同决定；叶端请求握手和局部 ID 响应消费仅表示叶级交接与释放，不是缓存或 snoop 完成证明。
  oracle: O3：需要缓存和一致性集成的独立合同及对应端口证据；这些状态不在当前 StashPrefetcher 顶层闭包的可观察域内。
  completion: 缓存/一致性集成负责人以其实际端口、合同和时限逐项对账；该行为由集成域承接，本叶级场景保持 out-of-domain。
  status: out-of-domain
  reason: 最终缓存填充和 snoop 不在当前叶级 26 端口闭包内，由缓存与一致性集成负责人承接。
```


## 未决项与退出边界

本阶段交付的是可执行验证计划，不是硬件通过结论。以下独立依据和后续执行工作继续保持未决：

| 未决项 | 当前缺口与影响 | 关闭条件 |
|---|---|---|
| `OPEN-BASELINE-DIFF` | 当前 2,347 行与历史 2,346 行的差异只在已知记录中指向 `FastArbiter_23.sv`，本轮没有历史 RTL 字节，不能据行数推断逻辑等价或节点对应。 | 后续静态复核按当前文件指纹定位真实差异；在本轮原生构建和运行中重新证明受影响仲裁行为，不沿用旧结果。 |
| `OPEN-PROTOCOL-01` | 缺可读 CHI 条款、提示生产地址合同、父级接线、字段转换、响应过滤、外部身份与逆映射。`S-ADDR-DOMAIN`、`S-TX-PARENT`、`S-RSP-PARENT`、`S-CHI-COMP` 保持 deferred，`S-CHI-CACHE-EFFECT` 由集成域承接。 | 提供与当前基线绑定的独立合同和对应端口观察，逐 UID 补齐正反对照及 completion。 |
| `OPEN-INTENT-01` | 缺满队列竞争、重复提示合并/留存、准入与正常生产可达性策略，无法判定 `P-QUEUE-INTENT`。 | 设计负责人明确每类 UID 的许可终态并给出可达轨迹；补齐 `S-QUEUE-INTENT` 后关闭。 |
| `OPEN-FAIR-01` | 缺负载、信用、服务间隔和系统进度上界；受控 `S-PROGRESS-DRAIN` 不能证明系统有界完成。 | 性能、父级和对端负责人提供假设与计时合同，完成 `S-PROGRESS-CONTRACT`。 |
| `OPEN-RESET-01` | 缺跨层复位同步、旧请求排空或屏蔽、同 ID 再发后的旧响应隔离；叶端口没有复位纪元。 | 集成层提供隔离合同与旧/新响应正反对照，完成 `S-RESET-EPOCH`。 |
| `OPEN-EXEC-01` | 本阶段未构建、未运行；尚无当前基线的签名冒烟、定向、稳定全量和同轮证据。所有 `planned` 行保持计划而非 PASS。 | 后续受管阶段以新结果目录完成构建、真实叶级比较、稳定全量、原生及功能覆盖审阅和证据复核。 |

矩阵中的 `S-ARB-HISTORY` 候选自行失效项在没有仲裁组件契约和可达顶层前态时继续保持 `gap`；`S-TX-PAYLOAD` 的无效拍载荷和 `S-RSP-MATCH` 的错误码/数据分别因端口语义和多字段缺失标为 `na`，不得计作通过。任何 deferred、gap、na、out-of-domain 都不被 `planned` 或场景标签自动关闭。

## 覆盖与证据约束

后续实现继续执行 `COVERAGE-POLICY.json`：原生 line 99%、branch 99%、toggle 90%，每个正权重功能 group、point 和 cross 默认 100%，并满足任务额外要求的最终原始行覆盖率严格大于 60%。本规格不删除分箱、不降低目标、不扩大排除、不以场景标签代替实际采样，也不以 DUT 输出自证 expected。缺少观察或独立判据的行为保持 gap/deferred/out-of-domain；合法输入下暴露的真实失败必须原样保留。

后续测试以 `pytest.mark.scenario` 关联这里唯一的场景 ID，真实比较与完成义务由环境、独立账本和 checker 落实。最终报告必须区分验证报告交付与硬件验收，列出当前基线实际执行和未执行的用例、通过/失败/错误/跳过/不确定数量、同轮 run 与 nodeid、波形窗口、原生及功能覆盖、规格缺口和残余；本阶段不预填这些运行结论。
