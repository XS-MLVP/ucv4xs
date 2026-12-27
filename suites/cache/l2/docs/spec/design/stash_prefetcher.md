
# stash_prefetcher 设计规格

## 本轮对象与基线绑定

本轮 DUT 为 `l2/stash_prefetcher`，真实 RTL top 为 `StashPrefetcher`。基线以工作区根 [baseline.json](../../../manifest/stash_prefetcher.json) 为准：香山公开主线 `public-9b0eeb0a5`、提交 `9b0eeb0a578200b0cff50e0f03f10d459adef1ab`、`DefaultConfig`。本次未提供父级生成源、Scala 源码、模块持久 ID 或独立接口文档，因此不引用历史任务中的层次、导出名和模块 ID 作为本轮事实。

`UTProject(action="inspect")` 和 `UTProject(action="scaffold")` 已生成并核对 [input_inventory.json](../../../manifest/stash_prefetcher.json)。当前 schema2 工程使用 `workspace.json` 的 `stash_prefetcher` 登记，测试入口为 `tests`，设计规格为本文件，验证规格为 `docs/spec/verification/stash_prefetcher.md`。原生配方登记 top `StashPrefetcher`、主文件 `inputs/rtl/StashPrefetcher.sv` 及四份显式依赖；本阶段不提前构建或宣称仿真结果。

## 实际输入与历史对应

当前 RTL 文件指纹与 `baseline.json`、`input_inventory.json` 完全一致：

| 当前输入 | 物理行 | SHA-256 | 静态闭包位置 |
|---|---:|---|---|
| `inputs/rtl/StashPrefetcher.sv` | 771 | `42f082a1664568d4986b4531534663ec63686fd83253cf9a85d1c799a30f6d99` | 顶层端口 3–28；提示队列 178–202；16 个条目；请求仲裁 443–752；响应释放 753–769 |
| `inputs/rtl/OverwriteQueue.sv` | 224 | `9d86737e07fed2382769387d5891319a6c6cae78fa7a2122fbff9d581cc1faed` | 16 槽提示队列，状态更新 99–161，空旁路与覆盖判定 75–98 |
| `inputs/rtl/StashPrefetchEntry.sv` | 109 | `f94b8b03cd71488785cb55ea3be88904b2fcd4ff7fd108df20b742c73f67b410` | 条目状态机 61–79，输出 103–107 |
| `inputs/rtl/TwoLevelRRArbiter_11.sv` | 794 | `60834493b8b2405027e6c91ca77f37b5bc71a338d2d6f99c17ee23cd9510c155` | 两组各 8 路，组间偏好 391–401 |
| `inputs/rtl/FastArbiter_23.sv` | 449 | `c2c2b35a018919f355988f52fe079fc9cab2e455ff32e31bd941c17298c93998` | 组内选择 213–308 |

合计 2,347 个源文件物理行，与 `COVERAGE-POLICY.json` 一致；顶层没有可覆盖参数，五份输入未见外部 include。只读 `previous_project` 记录历史任务 `task-000092` 与 `prior_verdict: INCOMPLETE`，历史规格绑定另一公开基线和 2,346 行。按当前文件行数与历史规格静态记录比较，仅 `FastArbiter_23.sv` 增加 1 行，其余四份行数相同。本轮没有历史 RTL 字节，不能据此断言逻辑等价或定位具体节点变化；后续静态复核须保留这一差异，并用当前源码、原生构建和真实运行重新取证。

当前 `input_inventory.json` 的 `documents` 为空，未提供可独立确认的协议、父级接口或设计意图文件。本规格没有 `confirmed` 要求：从 RTL 推导的行为一律为 `inferred`，需要上游、父级、协议或设计负责人补齐的规则保持 `open`。只读历史规格仅用于复用行为候选和检查思路，不作为当前正确性 oracle。

## 责任边界与合法输入

DUT 消费上游预取地址提示，管理 16 项待分配提示和 16 个本地事务条目，向父级请求仲裁器发出 Stash 请求，并按完整局部 ID 的响应握手释放条目。提示生产者、父级 `Prefetcher`、外层 CHI 路由与响应过滤均不在当前闭包内；叶级输出握手只表示父级接受，不表示 Home 已处理、缓存已填充或 snoop 已完成。叶级响应端口只有完整 12 位 ID，没有响应类型、来源、地址、错误或复位纪元字段。

顶层共有 26 个端口，其中 8 个输入、18 个输出：

| 接口 | 端口与位宽 | 叶内读写与合法激励边界 |
|---|---|---|
| 控制 | `clock` 入 1，`reset` 入 1 | 时序状态在上升沿更新；`reset` 为高有效异步断言，传入队列、条目和两级仲裁。复位解除相位尚缺独立合同。 |
| 提示 | `io_recv_addr` 入 64，`io_recv_addr_valid` 入 1，`io_recv_pf_en` 入 1 | 无 ready；非复位上升沿满足 `valid && pf_en` 时记录一个提示事件。当前实现只把低 48 位送入队列或条目，高 16 位语义与地址对齐待生产者合同确认。 |
| 请求控制 | `io_txreq_ready` 入 1，`io_txreq_valid` 出 1 | 仅沿前 `valid && ready` 计为实际请求交付；等待只表示候选存在，不建立已发响应义务。父级等待期间是否允许候选换选待合同确认。 |
| 请求载荷 | 16 字段均输出：`qos[3:0]`、`tgtID[10:0]`、`txnID[11:0]`、`opcode[6:0]`、`size[2:0]`、`addr[47:0]`；`likelyshared`、`allowRetry`、`order[1:0]`、`pCrdType[3:0]`、`memAttr_allocate`、`memAttr_cacheable`、`memAttr_device`、`memAttr_ewa`、`snpAttr`、`expCompAck` 共 10 个属性字段、14 位 | 当前实现固定 `qos=0`、`tgtID=0`、`opcode=0x22`、`size=6`、`likelyshared=0`、`allowRetry=0`、`order=0`、`pCrdType=0`、`memAttr_allocate/cacheable/ewa=1`、`memAttr_device=0`、`snpAttr=1`、`expCompAck=0`；`txnID` 与 `addr` 来自同一条目。这些数值仅为 `inferred` 候选，协议含义待独立依据。 |
| 响应 | `io_rxrsp_ready` 出 1，`io_rxrsp_valid` 入 1，`io_rxrsp_bits_txnID` 入 12 | 当前实现以完整 12 位 ID 与已发未完成条目匹配产生 ready；`valid && ready` 的上升沿释放对应条目。正常反馈须归属此前真实接受的同纪元请求；提前、重复、未拥有和高位别名输入仅作受控诊断。 |

叶内静态候选为：提示队列容量 16；空队列在沿前存在空闲条目时旁路且不占用存储，满且同沿无出队时丢弃最旧等待项并保留新项为队尾，满且同时出入时保留旧 15 项与新项；当前实现不按地址去重。条目 ID 为 0–15 的 12 位编码（高 8 位恒为 0），按沿前最低空闲分配，每沿至多一个，重复地址占用独立条目。两级仲裁的低组为 ID 0–7、高组为 8–15；复位后双组均有候选时先选高组，组内无历史时选当前最低有效 ID；某组实际接受后，优先选择上次接受时仍在场且组内索引更高的最低有效项，若没有则回退到当前最低有效项；顶层接受后，若另一组同沿也有候选则下次偏好另一组，否则保留该组。只有实际 `valid && ready` 握手更新仲裁历史，等待沿不更新，候选集合变化可使等待中的输出换选。复位异步清空队列状态、条目资格和仲裁历史；条目地址寄存器不复位，状态为 0 时不得把其值当作有效请求。

## 行为族、来源与残余

| 行为族 | 本层责任与观察 | 上层承接或未证明范围 |
|---|---|---|
| `G-HINT` | 核对 valid/enable 采样、空旁路、64→48 位地址交接和请求次数。 | 地址种类、有效位、对齐、高 16 位语义及父级重建由提示生产者和父级合同承接，当前 `open`。 |
| `G-QUEUE` | 通过可区分地址与重复地址、受控排空和历史账本核对 16 槽留存、满覆盖、同沿入出和保持。 | 满载竞争与重复提示在生产侧的可达性、允许丢弃或合并策略尚未确认。 |
| `G-LOCAL-ID` | 核对 12 位 ID 的 0–15 取值、最低空闲分配、每沿至多一次分配、响应后下一沿才可复用及无跨项串地址。 | 重复地址是否应合并、跨复位同 ID 隔离由设计及父级合同承接。 |
| `G-LEAF-TX` | 在真实握手沿比较完整载荷、固定字段、ID/地址同源性和两级仲裁历史；等待拍不计交付。 | 字段的协议正确性、等待期间候选稳定性及父级转换规则尚未独立确认。 |
| `G-LEAF-RSP` | 独立账本只允许此前真实接受且未清偿的同纪元完整 ID 被消费一次；禁止提前、重复、未拥有或高位别名释放。 | 外部响应类型/来源过滤、父级逆映射、反馈保持与旧响应隔离不在叶口。 |
| `G-PARENT-TX` | 叶口可观察真实交付、候选变化和固定载荷。 | 父级实际接线、QoS、目标路由、身份转换、拒绝/等待规则及外发完成需父级集成证据，当前 `open`。 |
| `G-PARENT-RSP` | 叶口可观察恢复后的 12 位 ID 与消费握手。 | 外部响应归属过滤、同低位 ID 区分和跨纪元隔离需父级及对端证据，当前 `open`。 |
| `G-CHI` | 叶口只证明请求被父级接受以及本地 ID 被响应消费。 | CHI 编码、地址排序、Home 返回 Comp、缓存填充和 snoop 完成需协议与集成证据，当前 `open`。 |
| `G-PROGRESS` | 在给定 ready 和响应历史下核对有限排空与未完成义务，不能把受控时限外推为系统上界。 | 合法并发、流量、信用、服务间隔和进度上界需父级及性能合同，当前 `open`。 |
| `G-RESET` | 核对异步断言后本地请求资格和已知 ID 响应资格撤销，旧队列/待发项不重现，新纪元提示正常建立并完成。 | 已外发旧请求的终态、父级排空或屏蔽窗口、同 ID 再发后的旧响应隔离需集成合同，当前 `open`。 |

## 端口与观察精度

请求载荷在 `io_txreq_valid` 为 0 时屏蔽比较，在真实握手沿保存同拍完整快照；响应探测即使 `io_rxrsp_valid=0` 也驱动已知完整 12 位 ID，以观察组合 ready。每个提示分配独立 UID，分别保存复位纪元、原 64 位地址、低 48 位值、完整 12 位局部 ID 和使用代次。沿前快照决定同拍提示、请求和响应事件，沿后组合值只供后续沿使用，不能回填当前握手。

队列占用、仲裁历史、条目状态没有顶层读口，只能通过互异地址、实际请求、响应和后续状态对账。丢弃和异步复位取消没有显式通知，不能把“未观察到请求”单独当作已正确取消；必须有旧 UID、新哨兵和静默窗口对照。缺少外部生产者/父级端口的行为不能由叶级 PASS 替代。

### 观察字段与缺口

| id | 字段或行为 | 内部语义与物理面 | 顶层可观察 | 判断与关闭条件 | 关联要求 |
|---|---|---|---|---|---|
| OBS-ADDR-HIGH | 系统地址高位、单位与对齐 | 提示入口为 64 位；队列和条目只保存低 48 位，请求 `addr` 为 48 位 | 输入可见完整 64 位，输出只见低 48 位；父级如何重建不可见 | 本层截取是静态事实，高位语义与是否允许别名未有独立依据；提示生产者、父级合同和外部映射观察共同关闭 | P-ADDR-DOMAIN、P-TX-PARENT |
| OBS-QUEUE-STATE | 16 槽待分配队列 | 16×48 位地址、4 位头尾指针和满标志 | 无直接读口；通过后续请求地址、顺序、数量与 UID 账本间接核对 | 可用受控积压、同沿出入和排空区分保持、覆盖与错误丢失；不得把内部槽值当 expected | P-QUEUE、P-QUEUE-INTENT |
| OBS-ENTRY-STATE | 16 个本地条目及其地址 | 每项 2 位状态与 48 位地址；地址寄存器无复位 | 只能观察请求 `valid`、ID、地址及响应 `ready`；无效拍载荷屏蔽 | 通过沿前资格、发送账本、合法响应和后续复用间接核对；不要求复位后无效地址为零 | P-ENTRY、P-TX、P-RSP、P-RESET |
| OBS-ARB-HISTORY | 组间偏好与组内优先集 | `selLow` 以及两组各自的 8 位待选掩码和授权掩码 | 无直接读口；由等待和实际接受序列的 ID、地址间接观察 | 以当前源码静态候选和受控候选历史核对；策略是否满足产品意图仍待设计合同 | P-TX-ARB、P-PROGRESS |
| OBS-REQ-PAYLOAD | 请求有效性与完整载荷 | 16 个输出字段连同 `valid`、`ready` 均在顶层 | 完全可观察；握手沿采沿前快照，等待和无效拍单列 | 可逐字段核对；字段协议含义仍由父级与 CHI 条款确认 | P-TX、P-TX-PARENT、P-CHI-COMP |
| OBS-RSP-MATCH | 响应匹配与单次消费 | 每项仅有 `waitResp=state==2` 资格；入口含 `valid` 和完整 12 位 ID | 完全可观察；`ready` 可不依赖 `valid` 而呈现 | 可由已接受未消费账本核对全宽匹配、精确一次和无非法释放；合法反馈保持规则待父级确认 | P-RSP、P-RSP-PARENT |
| OBS-RSP-META | 响应类型、来源、错误和外部身份 | 叶口没有类型、来源、错误、数据或外部完整 ID 字段 | 不可观察；只有恢复后的 12 位局部 ID | 父级过滤、逆映射和 CHI/Home 终态须在父级及对端观测，叶级结果不能关闭该义务 | P-RSP-PARENT、P-CHI-COMP |
| OBS-RESET-EPOCH | 复位纪元与旧响应隔离 | 复位清本地状态，但端口没有纪元标记；局部 ID 可再次使用 | 复位本身可见；同 ID 再发后旧、新响应在叶口具有相同引脚值 | 再发前可检查旧 ID 无资格；再发后的来源隔离须由父级排空、屏蔽或纪元合同及集成轨迹关闭 | P-RESET、P-RESET-EPOCH |

该表把“已由顶层完整观察”和“端口缺失但上层承接”分开；现有端口形状不用于缩小上游或父级应提供的语义，也不把未观察项写成不适用。

## 规格复核记录

2026-12-26 对照当前五份 RTL 与 `input_inventory.json` 复核了 10 个 behavior groups、14 条 requirements 和 14 个 checkpoints。当前 `documents` 为空，因此不创建或补造逐行来源映射；实现推导继续保持 `inferred`，缺少独立合同的事项继续保持 `open`。

复核确认提示采样与空旁路、16 槽覆盖与同沿出入、最低空闲 ID 及响应后复用、完整载荷与两级仲裁历史、全宽响应匹配、异步复位和各上层承接边界在分组、要求与检查点中表达一致。实际修正包括补齐 `P-RECV`、`P-ENTRY`、`P-TX`、`P-RSP` 以及 `G-HINT`、`G-LOCAL-ID`、`G-LEAF-TX`、`G-LEAF-RSP`、`G-RESET` 的来源行段，使其覆盖旁路分配、全部 16 个条目、请求字段来源、响应 ID 解码和复位范围；并在 `CK-QUEUE` 的刺激中显式加入重复地址，在 `CK-RECV` 中明确先建立旧 UID，在 `CK-TX` 中明确等待期响应探测，使刺激与对应比较规则一致。未发现需要删除或重命名既有 ID 的错链。

仍未独立确认的事项保留在下方未决项，包括历史基线差异、地址与父级/CHI 协议、队列溢出与重复策略、系统进度、跨层复位隔离及后续执行证据；本复核不构成运行或硬件通过结论。

## 未决项

| 未决项 | 缺失依据与影响 | 关闭条件 |
|---|---|---|
| `OPEN-BASELINE-DIFF` | 历史规格记录 2,346 行，本轮 2,347 行；仅知 `FastArbiter_23.sv` 多 1 行，无历史 RTL 字节。可能影响仲裁节点和用例对应。 | 后续静态复核按当前源码记录实际变更节点；以本轮原生构建和运行重新证明受影响行为。 |
| `OPEN-PROTOCOL-01` | 无独立地址域、父级接线、请求字段、响应过滤、ID 逆映射和 CHI 条款文件。系统地址、外部路由、Comp、缓存与 snoop 完成不能由叶级自证。 | 提供可追溯的当前版本协议、生产者和父级接口合同及配置，逐项建立独立 expected 和集成观察。 |
| `OPEN-INTENT-01` | 无设计方确认的队列满覆盖、重复提示合并/丢弃和正常生产可达性策略。 | 设计负责人明确每个提示的合法终态及是否允许覆盖，再以成对 UID 验证。 |
| `OPEN-FAIR-01` | 无负载、信用、服务间隔和进度上界合同。有限排空只能证明受控轨迹。 | 父级和性能负责人提供假设与可验上界，再执行条件化进度检查。 |
| `OPEN-RESET-01` | 无跨层复位同步、旧响应隔离和同 ID 复用合同。叶口在 ID 再发后无法区分纪元。 | 父级与接收链路提供隔离机制及正反集成轨迹。 |
| `OPEN-EXEC-01` | 本阶段仅完成输入盘点和设计边界，未构建、未运行、未采集覆盖。 | 后续受管阶段完成真实构建、环境、独立 oracle、定向与稳定全量、覆盖审阅及证据复核。 |

## 检查点与退出约定

检查点以独立 UID 账本、输入历史和父级接受许可核对：每个应保留提示须最终对应一次真实请求和一次合法响应，或具有合同允许的明确丢弃/复位取消终态；窗口结束时仍有待发、待响应或未比较 UID 必须记为未完成。正反对照至少覆盖只看 valid、地址/ID 错配、只看低四位、提前响应、重复响应、漏清条目和把错误发送当作后续 expected 来源。

本轮要求完整 ToffeeUT 复验并交付报告，不允许沿用旧收据或旧包判新基线通过。报告交付必须真实列出执行用例、通过/失败/未运行项、原生与功能覆盖、证据位置和残余；允许在保留真实 FAIL/ERROR/XFAIL/SKIP/UNCERTAIN/INCOMPLETE 的前提下交付，但不得把报告交付等同于硬件通过。硬件通过还要求所有必验 active 场景在当前基线上完成合法刺激、独立 expected、实际比较、完成义务和正反对照，且不存在未解决的必验 FAIL/ERROR/UNCERTAIN 或合同缺口。

覆盖目标以 `COVERAGE-POLICY.json` 和本轮配置为准：原生 line 99%、branch 99%、toggle 90%，每个正权重功能 group、point、cross 默认 100%。任务额外要求最终原始行覆盖率严格大于 60%，该下限不放宽也不替代 99/99/90 和功能目标。任何覆盖缺口须区分缺要求、缺场景、缺观察或有依据的不适用，不能用删 bin、降低 goal、扩大排除或 DUT 自证取得绿色结果。

```yaml
kind: design
dut: stash_prefetcher
behavior_groups:
  - id: G-HINT
    behavior: "提示 valid/enable 采样、空旁路与 64 到 48 位地址交接"
    source: "inputs/rtl/StashPrefetcher.sv#L129-L217; inputs/rtl/OverwriteQueue.sv#L75-L98"
    responsibility: "叶级核对提示采样、旁路和低 48 位；生产者定义合法地址域，父级确认高位语义与重建规则。"
    requirements: [P-RECV, P-ADDR-DOMAIN]
  - id: G-QUEUE
    behavior: "16 槽队列的追加、保持、满覆盖、同沿入出与重复提示留存"
    source: "inputs/rtl/OverwriteQueue.sv#L72-L161"
    responsibility: "叶级维护待分配存量并通过端口历史对账；设计负责人确认满载和重复提示的允许终态。"
    requirements: [P-QUEUE, P-QUEUE-INTENT]
  - id: G-LOCAL-ID
    behavior: "0 到 15 局部 ID 分配、唯一在途身份、响应释放与后续复用"
    source: "inputs/rtl/StashPrefetcher.sv#L129-L442; inputs/rtl/StashPrefetchEntry.sv#L61-L79"
    responsibility: "叶级按沿前空闲条目分配并保留事务身份；父级承接外部 ID 与跨复位复用隔离。"
    requirements: [P-ENTRY, P-QUEUE-INTENT, P-RESET-EPOCH]
  - id: G-LEAF-TX
    behavior: "候选载荷握手、等待不消费及两级仲裁选择"
    source: "inputs/rtl/StashPrefetcher.sv#L443-L752; inputs/rtl/StashPrefetchEntry.sv#L103-L107"
    responsibility: "叶级在实际接受沿交付同源载荷并维护仲裁历史；协议字段和等待规则待独立合同确认。"
    requirements: [P-TX, P-TX-ARB, P-TX-PARENT]
  - id: G-LEAF-RSP
    behavior: "按完整 12 位 ID 匹配已发未完成事务并精确释放一次"
    source: "inputs/rtl/StashPrefetcher.sv#L162-L177; inputs/rtl/StashPrefetcher.sv#L753-L769; inputs/rtl/StashPrefetchEntry.sv#L61-L74"
    responsibility: "叶级只消费合资格的响应握手；父级须交付具有真实外发归属的反馈。"
    requirements: [P-RSP, P-ENTRY, P-RSP-PARENT]
  - id: G-PARENT-TX
    behavior: "父级接受后的身份、地址、QoS、目标和属性转换"
    source: "pending-owner-confirmation"
    responsibility: "当前叶级只能观察交接；父级接线、外发与字段策略尚未提供。"
    requirements: [P-TX-PARENT, P-ADDR-DOMAIN]
  - id: G-PARENT-RSP
    behavior: "外部响应过滤、归属判定、ID 逆映射与跨纪元隔离"
    source: "pending-owner-confirmation"
    responsibility: "当前叶级只观察恢复后的 ID 和握手；父级及对端须提供独立证据。"
    requirements: [P-RSP-PARENT, P-RESET-EPOCH]
  - id: G-CHI
    behavior: "独立 Stash 的协议编码、地址排序、Comp 及缓存和 snoop 完成"
    source: "pending-owner-confirmation"
    responsibility: "CHI 集成与 Home 承接；叶级没有外部 flit、响应类型或缓存状态观察口。"
    requirements: [P-CHI-COMP, P-TX-PARENT, P-RSP-PARENT]
  - id: G-PROGRESS
    behavior: "给定负载与服务假设下的等待、接受、响应和最终排空"
    source: "pending-owner-confirmation"
    responsibility: "叶级可测受控轨迹的有限排空；父级、对端和性能负责人提供系统进度合同。"
    requirements: [P-TX-ARB, P-PROGRESS]
  - id: G-RESET
    behavior: "异步本地取消、新纪元初态和跨层旧响应隔离"
    source: "inputs/rtl/OverwriteQueue.sv#L99-L161; inputs/rtl/StashPrefetchEntry.sv#L61-L79; inputs/rtl/TwoLevelRRArbiter_11.sv#L396-L401; inputs/rtl/FastArbiter_23.sv#L291-L307"
    responsibility: "叶级核对本地资格清除与新事务推进；父级和对端承接旧外发请求及同 ID 再发后的隔离。"
    requirements: [P-RESET, P-RESET-EPOCH]
requirements:
  - id: P-RECV
    statement: "复位传播稳定后，上升沿仅在 io_recv_addr_valid 与 io_recv_pf_en 同为 1 时记录一个提示，保留地址低 48 位；入口无 ready，当前实现不提供丢弃回执。无效或禁能不得产生新提示，禁能不得取消旧事务。"
    precondition: "复位无效，地址和两个资格位在采样沿前稳定；系统地址合法性另见 P-ADDR-DOMAIN。"
    observation: "记录 64 位提示、两个资格位及后续请求的 48 位地址、完整 ID、握手与交付次数。"
    timing: "合格沿 N 可写入队列或在沿前存在空闲条目时旁路分配；若沿 N 完成分配，隔离单候选且沿 N+1 前许可有效时最早沿 N+1 交付，沿 N 本身不构成交付。"
    source: "inputs/rtl/StashPrefetcher.sv#L129-L217; inputs/rtl/OverwriteQueue.sv#L75-L98"
    basis: inferred
    next_action: "向提示生产者确认资格时序与不可控丢弃的合法规则；地址域由 P-ADDR-DOMAIN 关闭。"
  - id: P-QUEUE
    statement: "16 项待分配队列按队首处理；非满追加、无入无出保持、仅出队去首、非空同沿入出取旧首并保留新项、满且同沿无出队时丢弃最旧等待项并把新项保留为队尾，不得覆盖已分配条目；当前实现不按地址去重，重复提示仍占独立项。"
    precondition: "非复位且输入历史已知；出队仅在沿前存在可分配条目时发生，空队列合格提示可旁路。"
    observation: "队列无直接读口，以可区分地址及重复地址、受控单槽排空后的请求握手历史核对留存、顺序、丢弃和重复。"
    timing: "使用沿前占用和沿前可分配状态；响应沿释放的条目只为后续沿提供空位，不在该响应沿直接复用。"
    source: "inputs/rtl/OverwriteQueue.sv#L72-L161"
    basis: inferred
    next_action: "取得 P-QUEUE-INTENT 后确认满覆盖和重复提示的正常判据。"
  - id: P-ENTRY
    statement: "从沿前空闲条目中选择最低局部 ID，每沿至多分配一项，输出 ID 域为 0 到 15（高 8 位为 0）；重复地址可分配不同 ID。响应释放的条目不得在同沿复用，已有其他空位可在同沿分配；不得改写其他占用条目的地址或身份。"
    precondition: "非复位且存在待分配提示和沿前空闲条目；重复提示的产品策略另见 P-QUEUE-INTENT。"
    observation: "以提示、实际请求的完整 12 位 ID 与 48 位地址配对，以及响应后重新分配历史核对身份、最低空闲顺序和复用。"
    timing: "若沿 N 的响应消费释放一项，该条目沿后空闲并于最早沿 N+1 重新分配，分配后最早沿 N+2 交付该新请求；沿前已有的其他空位可在沿 N 分配，但不改变刚消费 ID 的复用边界。"
    source: "inputs/rtl/StashPrefetcher.sv#L129-L442; inputs/rtl/StashPrefetchEntry.sv#L61-L79"
    basis: inferred
    next_action: "设计负责人确认分配优先级与同沿边界，父级确认 ID 复用隔离。"
  - id: P-TX
    statement: "实际 io_txreq_valid 与 io_txreq_ready 握手沿原子交付同一条目的 48 位地址、12 位 ID 及固定请求字段：qos=0、tgtID=0、opcode=0x22、size=6、likelyshared=0、allowRetry=0、order=0、pCrdType=0、memAttr_allocate=1、memAttr_cacheable=1、memAttr_device=0、memAttr_ewa=1、snpAttr=1、expCompAck=0。等待拍不得消费、建立响应资格或导致重复交付。"
    precondition: "非复位且存在待发候选；父级给 ready 才发生实际接受。字段的协议语义及等待期候选规则另见开放的父级和 CHI 要求。"
    observation: "握手沿采 valid、ready 与全部 16 个请求字段并逐字段比较；无效拍屏蔽载荷，等待沿单列，完整 ID 与 48 位地址必须属于同一 UID。"
    timing: "以沿前 valid、ready 和载荷判定接受；等待沿不推进条目或仲裁历史，候选集合变化可能使等待中的输出换选，父级不得把等待拍候选当作已接受。"
    source: "inputs/rtl/StashPrefetcher.sv#L443-L752; inputs/rtl/StashPrefetchEntry.sv#L103-L107"
    basis: inferred
    next_action: "取得父级字段转换和 CHI 字段表，独立确认 opcode、size、属性、目标及等待期间可换选规则。"
  - id: P-TX-ARB
    statement: "两级仲裁把 ID 0–7 分给低组、8–15 分给高组。复位后双组均有候选时先选高组；组内无历史或优先集为空时选当前最低有效项。某组在沿 N 实际接受一项后，只记录该沿仍在场且未获选的组内候选项；随后从这些记录项中优先选高于刚获选组内索引的最低有效项，若没有则回退到当前最低有效项。顶层接受后，若另一组在同沿也有候选则下次偏好另一组，否则保留已选组。等待沿不更新任何仲裁历史。"
    precondition: "非复位且沿前有一个或多个待发候选；双组切换观察须保证相关接受沿两组均有候选，单组保留观察须保证另一组同沿无候选。"
    observation: "逐沿从提示、响应和已接受请求建立候选集合，记录 valid、ready、实际接受的完整 ID、地址、组别及等待沿选择变化；不读取内部掩码作为 expected。"
    timing: "所选输出组合传播；只有非复位实际接受沿更新获选组的优先集和顶层组偏好，未选组及等待沿保持历史；等待中新增条目可改变组合候选而不更新历史。"
    source: "inputs/rtl/TwoLevelRRArbiter_11.sv#L391-L401; inputs/rtl/FastArbiter_23.sv#L213-L308"
    basis: inferred
    next_action: "设计负责人确认仲裁策略与父级等待规则；验证侧以当前源码候选做受控历史对照，并保留历史 FastArbiter 行数差异为 OPEN-BASELINE-DIFF，不能据行数推断等价。"
  - id: P-RSP
    statement: "io_rxrsp_ready 是由已发未完成条目的资格与完整 12 位 ID 相等组合得到的观察，不依赖 io_rxrsp_valid；只有沿前 io_rxrsp_valid 与 io_rxrsp_ready 同为 1 时才释放匹配条目。有效未完成 ID 域为 12'h000–12'h00F；未发送、仅待发、无 valid、未拥有、重复及高位别名响应不得释放、缓存或造成后续误消费。"
    precondition: "正常反馈归属同纪元此前真实发送且未完成的一笔请求；受控诊断允许提前、重复和高位别名输入，但必须单独标记且不能计入合法正向轨迹。"
    observation: "逐沿采样完整响应 ID、valid、ready、请求 valid/ready 与 ID；valid 为 0 时仍用已知 ID 观察组合 ready，不将其计作消费。"
    timing: "首次发送沿前该 ID 无响应资格；发送沿后若外部已以同一 ID 探测，ready 可立即可见但该沿不消费，最早下一沿握手释放；同沿可发送另一 ID 并消费既有已发 ID。消费后资格撤销，重新发送前重复响应不再匹配。"
    source: "inputs/rtl/StashPrefetcher.sv#L162-L177; inputs/rtl/StashPrefetcher.sv#L753-L769; inputs/rtl/StashPrefetchEntry.sv#L61-L74"
    basis: inferred
    next_action: "父级确认响应呈现、保持和归属保证；跨纪元隔离由 P-RESET-EPOCH 关闭。"
  - id: P-RESET
    statement: "高有效异步复位取消叶端队列、待发和已发未完成资格并清组间与组内仲裁历史；复位传播稳定后请求 valid 为 0、所有已知 ID 的响应 ready 为 0。复位中已撤回的提示不得形成请求，恢复后合格提示建立新历史；条目地址寄存器无复位不构成有效事务。"
    precondition: "前态可包含队列、待发或已发记录；复位在时钟沿间断言并按受控相位解除。"
    observation: "传播稳定后且下一上升沿前观察 reset、请求 valid 和已知旧 ID 的响应 ready；解除后核对旧 UID 不重现、新 UID 正常交付和清偿，并检查恢复后的仲裁初始组偏好。"
    timing: "断言后异步清除状态，不等待下一上升沿；解除后的首个合格沿可建立新提示，条目分配沿与该请求的最早交付沿相隔一个后续上升沿；解除约束待独立确认。"
    source: "inputs/rtl/OverwriteQueue.sv#L99-L161; inputs/rtl/StashPrefetchEntry.sv#L61-L79; inputs/rtl/TwoLevelRRArbiter_11.sv#L396-L401; inputs/rtl/FastArbiter_23.sv#L291-L307"
    basis: inferred
    next_action: "复位负责人确认恢复约束；外部旧工作终态由 P-RESET-EPOCH 关闭。"
  - id: P-ADDR-DOMAIN
    statement: "须确定提示地址种类、有效位、单位、对齐和父级重建映射；合法不同系统地址不得因未确认的 64 到 48 位截取发生错误别名。"
    precondition: "合法地址必须来自当前配置许可的提示源；未确认高位或不对齐值只能作为位级诊断。"
    observation: "叶级可观察 64 位输入与 48 位请求；外部地址重建、单位和最终系统地址需父级及对端观察。"
    timing: "在提示合格沿保存原值，在请求接受及父级外发沿追踪映射。"
    source: "pending-owner-confirmation"
    basis: open
    next_action: "提供提示生产者地址生成合同和父级地址消费映射，确认高位、单位和对齐。"
  - id: P-QUEUE-INTENT
    statement: "须确定正常提示可丢弃、可合并和必须保留的条件，防止静默丢失应保留提示或多发应合并请求。"
    precondition: "正常生产者能够产生队列满、同沿出入或重复提示；生产可达性和策略待设计方确认。"
    observation: "通过受控满覆盖、重复地址和排空历史检查每个 UID 的实际终态。"
    timing: "在竞争沿判定策略，以随后请求和响应历史对账。"
    source: "pending-owner-confirmation"
    basis: open
    next_action: "设计负责人提供溢出、重复提示和合法并发策略，明确每个提示的允许终态。"
  - id: P-TX-PARENT
    statement: "父级须只接受真实交付项，并按当前合同转换外发身份、地址、QoS、目标路由和其余属性；不得使用未被接受的候选或在等待期错误改变语义。"
    precondition: "有效叶请求经直接父级和外层仲裁进入实际外发路径；父级源码和配置待提供。"
    observation: "叶口记录候选变化与接受载荷；父级交接、仲裁和外发口记录完整字段与身份。"
    timing: "比较等待期与接受沿，追踪接受后到实际外发和系统完成的终态。"
    source: "pending-owner-confirmation"
    basis: open
    next_action: "提供当前父级接线、字段转换、QoS、目标映射和等待规则，并执行集成观察。"
  - id: P-RSP-PARENT
    statement: "父级须过滤响应类型和归属并恢复正确 12 位局部 ID；他源、错误类型或重复响应不得释放本层或误归给已复用 ID 的事务。"
    precondition: "外部响应归属已外发的本层请求；父级过滤、保持和逆映射合同待提供。"
    observation: "叶口观察恢复后的 ID 与握手；外部类型、来源、完整外部 ID 和过滤结果由父级接收链路观察。"
    timing: "父级明确首次呈现、等待保持和消费后防重复时序，并与叶端沿前资格对应。"
    source: "pending-owner-confirmation"
    basis: open
    next_action: "提供当前响应过滤、身份恢复和保持逻辑及集成正反轨迹。"
  - id: P-CHI-COMP
    statement: "合法独立 Stash 的协议编码、地址排序和 Home 完成须符合适用 CHI 条款，包括 Home 放弃提示时仍返回 Comp；叶级 allowRetry=0 不能单独证明协议规则。"
    precondition: "请求已获父级和协议层接受；协议版本、配置、地址域、属性和响应类型须由独立条款确认。"
    observation: "叶级只见请求交付和 ID 消费；外部 flit、Comp、Home 排序、缓存填充与 snoop 需集成或对端证据。"
    timing: "按协议规定追踪父级接受、外发、Home 处理和返回终态。"
    source: "pending-owner-confirmation"
    basis: open
    next_action: "提供适用 CHI 原文、配置绑定和集成观察，独立核对 Stash 编码、RetryAck、Comp 与地址排序。"
  - id: P-PROGRESS
    statement: "须在明确的负载、信用和服务条件下定义等待、接受和响应上界；已接受且未取消的义务不能因持续积压被记为完成。"
    precondition: "合法并发、目标服务、响应和取消假设由父级及对端提供。"
    observation: "叶级可测量提示、等待、实际接受和响应消费历史；系统级公平与有界完成需父级证据。"
    timing: "起点、终点、复位/覆盖处置及周期上界按进度合同。"
    source: "pending-owner-confirmation"
    basis: open
    next_action: "父级仲裁、响应源和性能负责人提供流量、信用假设和有界服务合同。"
  - id: P-RESET-EPOCH
    statement: "跨复位时父级须防止旧响应释放同 ID 的新事务，并明确旧事务终态、隔离机制和新纪元 ID 复用许可。"
    precondition: "复位前存在已外发未完成请求，复位后可能重新使用相同局部 ID。"
    observation: "叶级可查同 ID 再发前的旧响应资格；再发后旧新引脚相同，须由父级及对端提供归属证据。"
    timing: "在复位断言、解除、ID 复用前和再发后分别观察。"
    source: "pending-owner-confirmation"
    basis: open
    next_action: "父级复位和接收链路负责人提供跨层隔离、旧工作终态及同 ID 复用合同和集成轨迹。"
checkpoints:
  - id: CK-RECV
    requirement: P-RECV
    stimulus: "从空态驱动 valid/enable 四组合、相邻沿不同地址，并先建立旧 UID 再禁能后恢复；用低位和高位可区分的地址作诊断，合法地址域待确认。"
    observation: "记录每沿 64 位地址、资格位、请求 valid/ready、地址/ID 和响应消费，并关联独立提示 UID。"
    comparison: "仅 valid 与 enable 同为 1 才建新 UID；禁能不得取消旧 UID，无效拍不得产生额外请求；合格沿 N 可分配但最早沿 N+1 交付，实际交付地址低 48 位须与对应 UID 一致。"
  - id: CK-QUEUE
    requirement: P-QUEUE
    stimulus: "以 16 个已发未响应 ID 阻塞，追加互异地址覆盖 1、15、16 和绕回，并追加重复地址；另做保持、单出、非空同沿出入及满载竞争。"
    observation: "统一采提示、请求和响应；在逐槽排空时关联完整地址、ID 与 UID。"
    comparison: "独立有序账本核对追加、保持、旧首优先、同沿留新项、满时丢最旧而留新尾和已分配项不被覆盖；重复地址不去重；逐 UID 对账请求、响应或合同允许丢弃。"
  - id: CK-ENTRY
    requirement: P-ENTRY
    stimulus: "构造多空闲、唯一空闲和全占用前态；在消费真实匹配响应时同时送新提示，并用重复地址及仅高位不同的诊断。"
    observation: "记录沿前空闲账本、消费 ID、沿后候选及后续请求的完整 ID/地址。"
    comparison: "ID 必须落在 0 到 15 且高 8 位为 0，无在途 ID 重复；最低空闲与每沿一次为静态候选；沿 N 消费的 ID 最早沿 N+1 分配、沿 N+2 交付，沿前已有其他空位可在沿 N 分配；逐项地址与 UID 同源。"
  - id: CK-TX
    requirement: P-TX
    stimulus: "复位后构造单一及多候选，接收方先等待再接受，在等待中新增候选并以候选 ID 探测响应 ready，同时设置地址/ID 可区分的负对照。"
    observation: "仅在真实 valid 与 ready 握手沿采完整 16 个请求字段，等待沿单列并保存候选变化。"
    comparison: "逐字段与独立候选历史比较，地址和完整 ID 必须同源；等待不得计发送、建立响应资格或推进仲裁；固定字段逐项核对 P-TX 所列静态值，协议正确性保持开放。"
  - id: CK-ARB
    requirement: P-TX-ARB
    stimulus: "复位后先形成 ID 0 与 8 的双组候选再接受；构造双组持续有效的连续接受、仅一组存在时的接受，以及组内 0/1、8/9 的历史优先与回退，并插入等待沿和新到候选。"
    observation: "记录每个沿的候选 ID 集合、实际接受 ID/地址、组别和等待变化，不读取内部掩码作为 expected。"
    comparison: "以当前源码静态候选和独立历史模型核对复位初始高组、双组接受后切换、单组接受后保留、组内优先上次仍在场且更高的最低项、无优先项时回退最低，以及仅握手更新历史；新到候选和等待换选单列，历史 FastArbiter 行数差异保持 OPEN-BASELINE-DIFF。"
  - id: CK-RSP
    requirement: P-RSP
    stimulus: "只对同纪元真实接受且未清偿的请求生成合法响应，覆盖 ID 0/15、乱序、发送另一 ID 同沿消费；另设 valid=0、提前、重复、未拥有、首发同沿和高位别名诊断。"
    observation: "每沿同时采完整响应 ID、valid、ready 与请求握手；valid=0 时也探测 ready，发送后再采稳定资格。"
    comparison: "沿前资格仅来自此前实际接受且未消费的全宽 ID；合法响应精确消费一次，非法输入不释放、不缓存；valid=0 不计消费，首发同沿单脉冲不得消费。"
  - id: CK-RESET
    requirement: P-RESET
    stimulus: "从空闲、队列积压、等待待发和已发未响应四类前态，在非采样沿异步断言复位；复位内放撤去与保持至恢复后的两类提示。"
    observation: "传播稳定后且下一上升沿前采 reset、请求 valid 和已知旧 ID 的响应 ready；解除后采旧/新 UID 的请求与响应。"
    comparison: "旧 UID 不得重现，旧 ID 再发前不得有响应资格；复位内撤去提示无义务，恢复后合格提示恰好交付并清偿；地址寄存器非零不算有效请求。"
  - id: CK-ADDR-DOMAIN
    requirement: P-ADDR-DOMAIN
    stimulus: "取得生产者与父级合同后，提交合法边界、对齐和两个应保持可区分的异址，并设置同址控制。"
    observation: "记录 64 位提示、48 位请求和父级实际外发地址、单位及身份。"
    comparison: "按独立映射计算系统地址，核对高位语义、对齐和重建，禁止未授权别名；当前无合同不得关闭。"
  - id: CK-QUEUE-INTENT
    requirement: P-QUEUE-INTENT
    stimulus: "合同确认后，在正常可达的满载竞争和重复提示中选择允许丢弃、必须保留及可/不可合并的成对 UID。"
    observation: "采竞争沿、后续请求和响应，按 UID 追踪每个提示终态。"
    comparison: "独立策略决定每 UID 必须合并、保留或允许丢弃；多发应合并项、丢失应保留项及覆盖已分配项须可区分，当前保持 OPEN。"
  - id: CK-TX-PARENT
    requirement: P-TX-PARENT
    stimulus: "由当前父级合同构造叶候选变化、接受、拒绝和外发历史，使用来源、身份、地址和 QoS 可区分的对照。"
    observation: "在叶接受、父级交接、外层仲裁和实际外发沿采完整载荷与 valid/ready。"
    comparison: "独立计算身份、地址、QoS、目标与属性转换，禁止未接受候选外发、错路由、漏发和重复；当前父级证据缺失，保持 OPEN。"
  - id: CK-RSP-PARENT
    requirement: P-RSP-PARENT
    stimulus: "从真实外发账本生成合法响应，并设置错源、错类型、同局部低位他源 ID、常规释放后重复和跨复位旧响应。"
    observation: "关联外部接受、类型、来源、完整外部 ID、父级过滤/逆映射与叶端 12 位 ID/valid/ready。"
    comparison: "独立判定归属与全宽映射；授权响应恰好消费一次，拒绝项不得释放或缓存，当前外部观察和合同缺失，保持 OPEN。"
  - id: CK-CHI-COMP
    requirement: P-CHI-COMP
    stimulus: "取得独立 CHI 条款和当前配置后，构造获协议接受、Home 放弃提示和不同地址排序对照。"
    observation: "在父级外发和 CHI 接受沿采地址、属性、类型、身份，并追踪 Home Comp、缓存填充和 snoop 终态。"
    comparison: "按协议状态响应表和排序规则核对编码与完成；叶级握手或 allowRetry=0 不能替代，当前 OPEN。"
  - id: CK-PROGRESS
    requirement: P-PROGRESS
    stimulus: "取得合法并发、信用和服务间隔假设后，执行持续双组竞争、正常服务和违反假设的受控对照。"
    observation: "逐 UID 采提示、等待、请求接受、响应消费和取消沿，同时记录实际服务许可与积压。"
    comparison: "在假设成立窗口依独立合同核对进度上界和未完成义务；有限排空失败报未完成，不外推系统承诺，当前 OPEN。"
  - id: CK-RESET-EPOCH
    requirement: P-RESET-EPOCH
    stimulus: "集成层在复位前保留已外发未完成请求，复位后复用相同 12 位局部 ID，并在再发前和再发后分别呈现旧响应。"
    observation: "观测旧/新外发身份、父级排空或屏蔽、本地 ID 恢复和叶端消费；同 ID 再发后须有外部区分信息。"
    comparison: "旧响应不得清偿新 UID，合法新响应恰好完成一次且无孤儿义务；叶级可查再发前资格，集成判定当前 OPEN。"
```
