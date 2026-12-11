
# stash_prefetcher 设计规格

## 本轮对象与绑定

本轮工作项为 `dut:l2/stash_prefetcher`，持久模块 ID 为 `M-6b67f0e62d76`。范围限定为 `public-292ba8ef6 / DefaultConfig`，XiangShan 提交 `292ba8ef6aa8095595a480d08030cbfbd1947259`，真实 RTL top 为 `StashPrefetcher`。源工程 `workspace.json` 将 schema2 的 DUT 键与同名 testbench 一对一登记，当前绑定样本为 `XSTop.core_with_l2.l2top.inner_l2cache.prefetcher.stashPrefetcher`。登记的直接父级是 `Prefetcher`，实例名 `stashPrefetcher`，父实例位置为生成源第 644 行，Scala 声明指向 `XSCache/src/main/scala/coupledL2/prefetch/StashPrefetcher.scala:98`。`ucv.json` 登记源工程导出名 `StashPrefetcherDut`。父级和完整层次来自当前绑定记录，本次五文件闭包可静态核实叶级 top 及其子实例。历史 `public-e716c7658` 的层次样本和旧 Excel 状态保留各自基线，当前动态判定待执行。

工作流使用 `ut_project/workspace.json` 的 schema2 登记，`bench=.`，fixture 入口为 `ut_project/conftest.py`，环境入口为 `ut_project/env/__init__.py`，pytest 选择根为 `ut_project/tests`。`UTProject(scaffold)` 已生成登记与规格骨架，fixture 和环境入口待实现。源工程根的 `conftest.py`、`testbenches/stash_prefetcher/env.py` 与原 smoke node 保持原状，现有 smoke 是待实现的显式失败占位。后续阶段沿用工作流登记入口与原生配方。原生配方使用 `inputs/rtl/StashPrefetcher.sv` 及四项显式依赖，top 为 `StashPrefetcher`，2 个构建 jobs，1800 秒构建预算，timing 关闭，无额外宏、include 目录或参数覆盖。`ut_dut_package` 为空，当前原生包的类、导出路径和端口绑定留待真实构建及 wrapper 检查。

## 输入盘点与证据等级

清单由 `UTProject` 维护，见 input_inventory.json (归档路径：`../../../results/input_inventory.json`)。`INPUT-PROVENANCE.md` 和 `INPUT-PROVENANCE.json` 记录 Master 对 `task-000015` 的文档验收。provenance 中的 `validation_signature` 与本地 `inputs/rtl2spec/validation.json` 的 `signature` 值一致，为 `0ba5680d371de28be901b7554ef949f0086c8908c3a865fbdf55d7ce425e2b5f`；回执 SHA-256 `437545f651ec1b1f0441affe5a5173489d2de8d2735a03cdc4d34291be496034` 与源工程验证规格登记一致。逐项复算并比对回执的 9 个产物、provenance 的 5 个 RTL 及补充设计文档、manifest 的 5 个上下文文件及 semantic review 可定位的源文件摘要。语义复核中六项行为的指纹与其 baseline 索引一致。源映射的 2,346 项按原文件连续覆盖五个 RTL 模块，端口 CSV、Markdown、已接受设计附录与顶层声明的 26 项方向及位宽一致。报告中的 `Generic` 是 RTL2Spec 解析标签，`04b00252180ba14c4423be70961f0359a61e1046d6e2fa6c2f061afde5ea9fec` 是其 source-state 摘要，生成配置以本轮派工记录为准。

本轮核对了本地回执字段和可读取文件的字节身份。原始 Master 回执及缓存 `rtl/source.json` 处于工作区外，`GetFileInfo` 返回绝对路径不可读。本地缺少签名独立验证入口和旧包的 `rtl2spec.json` 原件，无法重新验签或重新推导全套旧包身份。现有回执覆盖文档结构和源码复核，`semantic_proof`、`simulation`、`formal` 均为 `Unrun`。

- **独立规范线索**。补充规格 `inputs/docs/stash_prefetcher.md` 引用 Arm IHI 0050E.b，2021-08-16，§7.3 及第 13 章。其条款摘述可定位独立 Stash、Home 即使放弃提示仍需 Comp 及地址排序义务。正式协议原文副本、父级接口合同和设计方验收依据未随本轮输入提供，原文摘要值无法就地复核。该引用及 RTL2Spec 文档均不足以将相应候选要求提升为 `confirmed`。
- **锁定源码表达的设计意图**。补充规格引用 XSCache `a041f0750e8aa2a831298977e3fac3fbdde7c93b` 的 `StashPrefetcher.scala:42–56,68–95,112–145` 和 `CoupledL2.scala:612–634,734–755,779–782`，描述 StashOnceShared、禁止 RetryAck、局部 ID 的生命周期、队列策略和父级身份转换。其 `CoupledL2.sv:2846–2873,5486–5490` 引用指出父级仲裁输入 5、响应过滤及身份恢复。本轮输入中没有这些原始源码，后续按引文追查实际提示生产者、父级请求消费者和返回链路，独立确认规则仍待提供。
- **实际 RTL 可观察事实**。五份原生构建输入与 provenance、RTL2Spec manifest 和工作流清单一致。下表为源码静态结论，供后续设计依据和对照实验使用。仅由实现得到的候选保持 `inferred`，缺关键规则的保持 `open`。

| 构建输入 | 物理行 | 闭包位置 |
|---|---:|---|
| `inputs/rtl/StashPrefetcher.sv` | 771 | 顶层端口 3–28，实例化 `l3PftQueue`、`stashPrefetchEntries_0` 至 `_15`、`stash_prefetch_txreq_arb` |
| `inputs/rtl/OverwriteQueue.sv` | 224 | 一个 16 槽提示队列，保留地址低 48 位 |
| `inputs/rtl/StashPrefetchEntry.sv` | 109 | 16 个条目，每个保存一个 48 位地址及发送资格 |
| `inputs/rtl/TwoLevelRRArbiter_11.sv` | 794 | 两组各 8 路，组内实例 `lowArb`、`highArb` |
| `inputs/rtl/FastArbiter_23.sv` | 448 | 两个组内选择器 |
| 合计 | 2346 | 五份 RTL，顶层无可覆盖参数，未见外部 include |

## 责任边界、合法激励与主要风险

DUT 消费上游预取地址提示，管理队列和本地事务条目，向父级请求仲裁器发出 Stash 请求，按局部 ID 完成和释放。提示来源、有效系统地址、外部 CHI 路由与响应类型过滤、请求接受后的系统完成以及跨复位旧响应隔离由父级和对端承担。本层输出握手表示父级接受。叶级响应只有 ID，因此不具备判定 Comp 类型、最终缓存填充或 snoop 完成的观测面。队列占用、仲裁历史和条目状态没有顶层读口，规划用可区分的端口事务历史和后续外显行为对账。

| 行为族 | 当前 RTL 的采样与可观察行为 | 正常激励边界和主要风险 |
|---|---|---|
| `P-RECV` 提示 | 64 位提示在非复位上升沿满足 valid 与 enable 时采样，无 ready，低 48 位进入队列或空旁路；禁能只阻止新提示。见顶层 178–201。 | 驱动已知值并满足采样时序，按拍记录提示身份。地址是否合法、对齐与高位是否可能非零仍需生产者合同，位宽边界可单独作端口诊断。 |
| `P-QUEUE` 容量 | 16 槽，满且当拍无出队时覆盖队首，非空队列同拍出队和入队时取旧队首并保留新提示，空且有沿前空闲条目时允许旁路。 | 用有区分的地址和受控积压做守恒对账。响应释放沿与下一沿分开，防止将合法分配、丢弃和时序错误互相掩盖。 |
| `P-ENTRY` 分配 | 16 个局部 ID，合法发出 ID 0–15，接口宽 12 位。按沿前最低空闲分配，每沿至多一个。重复地址可独立分配，响应释放的条目从下一沿可分配。 | 地址、验证事务身份、物理 ID 与复位纪元分开。复用前后用可区分历史检查错误释放和误合并。重复地址应否合并待设计方确认。 |
| `P-TX` 请求 | 只在 valid 与 ready 同拍为 1 的上升沿交付。两级仲裁历史由握手更新，背压中新候选可能换选。观察值包括 48 位地址、12 位 ID、opcode `0x22`、size `6`、属性及其余固定字段。 | 等待窗口独立观察，完整载荷只在实际握手时比较，无效拍屏蔽载荷。父级是否容许等待期间换选以及合法流量下的等待界限保持 OPEN。 |
| `P-RSP` 响应 | ready 与 valid 独立，由当前完整 12 位 ID 与已发未完成条目组合决定。消费按 valid 与 ready 的上升沿判定。同一 ID 首次发送沿前无响应资格，不同 ID 可同沿发送和消费。见顶层 753–769。 | 正常反馈以本复位纪元的真实发送握手和归属账本生成，每笔发送至多一个匹配响应。等待时保持 valid 和 ID 是当前激励约束，生产者实际保持义务待核实。提前、重复、未拥有或高位不匹配 ID 独立用于端口诊断，相关结果单列。 |
| `P-RESET` 恢复 | 高有效异步断言清除本地队列和事务资格。地址寄存器无复位，观察复位传播稳定后的 valid、ready 与后续新事务历史。 | 解除后重新记账，检查同 ID 再发前的旧响应无资格。ID 再发后，叶端无法区分旧响应与新响应，隔离须由父级合同及集成证据支持。 |


## 端口与实际交接

对照已接受设计附录 A、端口清单与当前顶层第 3–28 行，核对 IO-000–025 共 8 输入、18 输出。下表的请求字段后缀均以 `io_txreq_bits_` 展开，字段名区分大小写。

| 接口 | 精确端口或字段后缀及方向/位宽 | 交接与叶内读写 |
|---|---|---|
| 控制 IO-000–001 | `clock` 入 1，`reset` 入 1 | 同一信号传给队列、16 个条目及两级仲裁的各级。事务在时钟上升沿更新，复位高有效异步断言。 |
| 提示 IO-002–004 | `io_recv_addr` 入 64，`io_recv_addr_valid` 入 1，`io_recv_pf_en` 入 1 | 上游驱动，叶内将 valid 与 enable 合取，队列只读取地址位 47:0。入口无 ready 或反向完成回执。 |
| 请求控制 IO-005–006 | `io_txreq_ready` 入 1，`io_txreq_valid` 出 1 | 叶级仲裁器呈现候选，父级提供接受许可。沿前两信号同时有效才交付。 |
| 请求身份与操作 IO-007–012 | `qos` 出 4，`tgtID` 出 11，`txnID` 出 12，`opcode` 出 7，`size` 出 3，`addr` 出 48 | 条目提供同一候选的 ID 和地址，其余来自固定接线。父级外发的地址、目标和身份需在父级外发口核对。 |
| 请求属性 IO-013–022 | `likelyshared` 出 1，`allowRetry` 出 1，`order` 出 2，`pCrdType` 出 4，`memAttr_allocate`、`memAttr_cacheable`、`memAttr_device`、`memAttr_ewa`、`snpAttr`、`expCompAck` 各出 1 | 顶层固定驱动，各仲裁级与所选地址和 ID 一起传递。协议意义需当前配置的父级接口和 CHI 条款。 |
| 响应 IO-023–025 | `io_rxrsp_ready` 出 1，`io_rxrsp_valid` 入 1，`io_rxrsp_bits_txnID` 入 12 | 父级驱动 valid 和恢复后的 ID。叶内根据全 12 位和已发资格产生 ready，在消费沿释放对应条目。无响应类型、来源、地址、错误、数据或纪元字段。 |

直接父级 `Prefetcher` 的实例位置来自根 `workspace.json` 第 17–33 行。更外层 `CoupledL2` 的请求仲裁输入 5、身份转换、响应过滤与 ID 恢复来自补充规格引文。提示生产者的赋值、父级逐字段消费和过滤后返回直接父级的接线仍待当前原件核实。闭包能核实的交接止于本顶层引脚。队列占用、分配及仲裁历史可由可区分的端口序列间接推断。覆盖丢弃和复位取消没有显式通知，依靠提示及实际发送历史对账。叶端无单独 flush、redirect、retry 或错误回执接口，相关系统规则由集成层承接。

## 行为归属与来源处置

从提示生产者、父级交接和 CHI 摘述向内推导采样、留存、本地身份、外发及完成义务。从五模块闭包反查队列满竞争、仲裁更新、全宽响应匹配及异步复位。下方 `behavior_groups` 汇总这两路的归属，跨层义务同时关联叶级和承接方。六个原始 P-* 及八个细化要求均有归属。

当前盘点三份输入文档。补充规格提供系统职责及合同线索，RTL2Spec 设计文档和质量复核提供同源实现观察及计划。物理端口及源码位置随相关行为追溯，绑定、版本、构建和文档验收元数据在本规格的绑定与证据章节处理。尚无法按当前原件归类的外部线索是提示生产者地址及许可、Prefetcher 与 CoupledL2 的逐字段接线和响应归属、CHI 原文、系统进度界限、跨复位终态。分别留在对应开放项。生成配置与历史绑定证据各自限定版本。动态和形式化证据缺口由 `OPEN-EXEC-01` 承接。

## 需求与来源复核

补充规格第 8–23 行给出叶级职责、入口资格、地址截取、局部 ID 和六个 `P-*` 行为线索。六个 ID 沿用。第 27–32 行的 CHI 摘述指向独立 Stash、按地址处理排序及 Home 即使放弃提示仍须返回 Comp 的义务。锁定 XSCache 与父级生成源码的引文提供设计意图和接线定位。摘要缺当前配置的地址编码、等待保持、父级归属与复位隔离条款。`inputs/context/assignment.md` 和 `baseline.json` 给出本轮身份、范围和验收约束。`current_design_spec.md` 的历史 CHI E.b 样本只适用于其原基线，`current_verification_spec.md` 和 `current_testbench_README.md` 提供工程现状与入口。

已接受 RTL2Spec 正文、端口清单、质量复核及 `semantic_review.json` 源自同一 RTL，支持切点、位宽及实现行为复核。当前没有可升为 `confirmed` 的行为项。资料线索与实现观察分别保留。外部协议原文、父级原始接线及旧来源回执的可读边界沿用前文。

| 稳定需求 | 合法前提、预期及禁止副作用 | 观察、时序与证据边界 |
|---|---|---|
| `P-RECV` · inferred | 非复位且引脚满足采样时序时，每个 valid 和 enable 同为 1 的沿接收一条提示，保留位 47:0。禁能或无效拍不产生新提示，禁能不撤销存量。空队列且沿前有空位时同沿分配，无第二份排队副本。 | 直接记录 64 位输入和资格，按请求接受地址间接核对留存。沿 N 空旁路分配，隔离单候选且 ready 开放时最早沿 N+1 交付。顶层 178–217、队列 72–99/221–222、条目 61–79。 |
| `P-QUEUE` · inferred | 有待分配提示且可出队时取队首。无出队时，非满队列追加，满队列只替换最旧待分配项。非空同沿出入时取旧队首、保存新尾且占用不变。仅出队移除一项，无入无出保持。无其他丢失、重复交付或覆盖已分配条目。 | 无占用或丢弃引脚，以不同地址、单槽串行排空推断留存。条目全占用时，沿 N 响应释放不能给同沿入队制造出队机会，沿 N+1 有新的沿前空位。队列 72–161/221–222、顶层 178–201。 |
| `P-ENTRY` · inferred | 有可分配提示且沿前有空位时，每沿最多分配一个，取最低空闲 ID，用 12 位编码表达 0–15。重复地址独立分配，不改写其他在用条目。 | 以提示、实际请求地址和 ID、响应历史间接核对。沿 N 消费释放，最早 N+1 沿分配该 ID，沿后可见新候选，最早 N+2 接受新请求。若沿 N 已另有空位，可在同沿分配该既有空位。顶层 129–161/183–442、条目 61–79/103–107。 |
| `P-TX` · inferred | 非复位且有待发项时呈现候选。只在 valid 与 ready 同为 1 的上升沿交付一个同源的 ID 和地址，附带固定字段。等待拍不得消费或产生新的响应资格。无效载荷不参与事务判定。 | 16 个载荷字段均在实际握手沿可查。`opcode=0x22`、`size=6`，`memAttr_allocate/cacheable/ewa` 和 `snpAttr` 为 1。`qos/tgtID/likelyshared/allowRetry/order/pCrdType/memAttr_device/expCompAck` 为 0。目标、大小与地址排序的协议解释仍需独立条款。顶层 443–752、条目 61–79。 |
| `P-TX-ARB` · inferred | 候选分为 ID 0–7 和 8–15。单组有效时选该组，接受后该组成为双组偏好。两组均有效时按偏好选择，接受后偏好转向另一组，复位后双组初选高组。组内先从上次接受沿仍待发且高于该次获选 ID 的集合取最低 ID。仅当该历史首选当前仍有效时采用，否则回退到当前最低有效项。 | 直接检查等待及接受时的 ID 和地址，历史只能间接推断。只有接受更新组选择和获选组内的历史。背压期间新增候选可换选，无额外消耗。两级仲裁 391–401/422–754、组内仲裁 213–307/331–447。 |
| `P-RSP` · inferred | 正向响应来自同纪元已真实接受且未清偿的请求，每笔仅一次。ready 由当前完整 12 位 ID 和沿前已发未完成资格组合产生，独立于 valid。仅 valid 与 ready 同沿消费，释放匹配条目。无 valid、未拥有、早到、再发前重复或高位别名不得误释放，早到响应无缓存。 | 沿 N 首次发送的同 ID 沿前无资格，沿后稳定可出现 ready，最早 N+1 消费。另一已发 ID 可在 N 消费，合法在途 ID 可乱序响应。直接观察 ID/ready/valid，以后续资格和复用间接查释放。顶层 162–177/203–442/753–769、条目 61–79/103–107。 |
| `P-RESET` · inferred | 两时钟上升沿间拉高 reset，异步清空队列、条目资格与各级仲裁历史。复位中撤去的提示不产生有效请求，解除后仍在首个合格沿成立的提示是新事件。 | 断言传播稳定后、下一上升沿前观察请求 valid=0 及已知 ID 的响应 ready=0。条目 `req_addr` 未复位，可在复位有效期间由空旁路在时钟沿写入，观察其资格和后续新事务。叶端无对外取消输出。队列 99–161、条目 61–79、两级仲裁 391–401、组内仲裁 290–307。 |
| `P-ADDR-DOMAIN` · open | 须明确合法提示的地址种类、单位、有效位域、高 16 位语义、低位对齐和父级重建规则，避免将不同合法地址静默合并。 | 已见低 48 位原样传递，无高位转发或额外对齐。64 位输入的物理宽度不能确定系统地址类型或有效宽度。高位别名、未确认对齐只作诊断。由提示生产者和父级提供当前地址类型、赋值与消费映射，影响 `P-RECV`、`P-TX`。 |
| `P-QUEUE-INTENT` · open | 满载或地址重复时，设计合同须确定可丢提示、合并条件及必须保留的身份，避免丢失必须保留的提示或多发须合并的请求。 | 当前实现满时可覆盖且不合并。按竞争沿及随后排空核对。由设计负责人提供满载和重复提示合同，影响 `P-QUEUE`、`P-ENTRY`。 |
| `P-TX-PARENT` · open | 父级须按当前合同接受、转换有效请求，防止取用未交付候选、错重编码或丢字段。等待稳定性和转换条款待确认。 | RTL2Spec 给出等待换选观察。若接收合同规定等待锁定，须与该观察对照。需当前 `Prefetcher` 接线、`CoupledL2` 输入 5、ID/目标/地址和属性赋值、ready 产生及等待条款，影响 `P-TX`、`P-TX-ARB`。 |
| `P-RSP-PARENT` · open | 只有归属于本叶当前在途请求的合资格响应才应转发。防止错送、重复或将 RetryAck 等类型冒充完成。呈现时序和等待保持义务待实际生产者确认。 | RTL2Spec 的 valid/ID 保持目前是正向环境约束。叶端只能看到恢复后的 ID 和握手。需当前 `Prefetcher` 返回接线及 `CoupledL2` 过滤条件、身份还原赋值和源时序，影响 `P-RSP`。 |
| `P-CHI-COMP` · open | 对已外发并获协议接受的合法独立 Stash，引用摘要给出按地址处理排序及 Home 即使放弃提示也须返回 Comp 的义务。需确认版本、StashOnceShared 编码、size/属性及 RetryAck/Comp 适用规则。 | 叶端只见父级接受和 ID 消费。外部 flit、Home 完成、协议排序及缓存填充/snoop 由 CHI 集成与对端承接。需可读 IHI 0050E.b §7.3、相关字段/状态响应表、第 13 章及本配置绑定，影响两个父级交接需求。 |
| `P-PROGRESS` · open | 系统公平性、合法并发及有界响应依赖负载、信用与服务保证。需确定在其中哪些已接受且未取消的工作须在何上界结清，避免积压被误报完成。 | 引脚事件可计数等待与结清。受控排空窗口不能外推系统上界。需父级仲裁与性能负责人提供进度假设和界限，影响 `P-QUEUE`、`P-TX-ARB`、`P-RSP`。 |
| `P-RESET-EPOCH` · open | 有复位前已外发未完成请求时，父级须避免旧响应完成复用同 ID 的新请求。需确认复位传播、排空/屏蔽、旧事务终态及复用许可。 | 叶端可查再发前旧响应无资格。新发送后同 ID 的旧、新响应位级相同，需父级复位和返回链路提供身份或纪元合同及跨复位交接观察，影响 `P-RSP-PARENT`、`P-RESET`。 |

逐项复核后保留 14 个稳定 ID 及原依据等级。`P-TX` 定义接受和字段原子性，`P-TX-ARB` 定义候选选择与历史推进，`P-PROGRESS` 则需上层有界服务条件。`P-ENTRY` 的释放后复用以沿前空位为准，`P-RSP` 的完成以沿前匹配资格为准。`P-RESET` 的本地取消留存为实现候选，跨纪元归属另由 `P-RESET-EPOCH` 承接。源码、父级接线引文和协议摘要各有独立的证据边界，未取得正式材料的功能点仍保留关闭条件。

正常事务以同一上升沿前稳定的提示、发送、响应快照判定事件。沿后更新的资格用于下一采样窗。提示身份按采样事件记录，地址、局部 ID 和纪元分别记账。对未获生产者合同支持的异常或压力输入，只记录叶端局部行为。动态结果和属性执行仍由 `OPEN-EXEC-01` 跟踪。

## 3.4.2 来源与检查点复核

按逐行映射 (归档路径：`../verification/stash_prefetcher-line-map.md`)对照三份盘点原件，先由生产者、父级和 Home 责任推回叶级交接，再由五文件闭包与 26 项端口反查采样、竞争、身份和恢复。表中“设计”和“质量”是 RTL2Spec 同源材料，“补充”是工程设计规格。2026-12-11 的叶级常量复核 (归档路径：`../../../../operator_inputs/stash-leaf-constants-20261211/review.md#L7`)列明 `public-292ba8ef6 / DefaultConfig`、原生 build `6503e875cd7f8e915ef8cd0b32b3dc55ea12335640e0ef485169103dc9474aab` 和 XSCache `a041f0750e8aa2a831298977e3fac3fbdde7c93b`。复核的五份 RTL 摘要 (归档路径：`../../../../operator_inputs/stash-leaf-constants-20261211/input-sha256s.txt`)与本轮盘点一致，可核对生成接线与叶级常量的适用范围。该材料中 IHI 0050E.b 的副本摘要与补充 29 一致。CHI 原文、XSCache Scala 及父级生成接线在当前工作区缺原件，所列条款和位置用作来源线索。Master 的 RTL2Spec 验收记录覆盖文档。

| 原文与独立子义务 | 要求和检查点的复核结果 |
|---|---|
| 补充 8、12、18，设计 32、111–121、175、193、257、270、472–474，质量 17。资格、无 ready、位截取、相邻合格提示、空旁路与禁能后旧事务。 | `G-HINT` 的 `P-RECV → CK-RECV` 核对连续合格提示、位截取及禁能期间不同地址的负对照。已入账提示在禁能期间的后续交付和清偿分别用 `P-TX → CK-TX`、`P-RSP → CK-RSP` 的握手判定。`P-ADDR-DOMAIN → CK-ADDR-DOMAIN` 在生产者合格沿、叶交付沿和父级外发口对账地址。地址种类、单位、对齐、有效位、高位别名及重建规则待生产者与父级确认。 |
| 补充 19–20、32、34，设计 73–74、129–139、149–155、258–259、491–492，质量 18–19。排队留存、同沿竞争、ID 分配与复用、重复提示。 | `G-QUEUE` 的 `P-QUEUE → CK-QUEUE` 补入非满追加、空且无可分配条目的留存、保持、单出队及非空非满同沿出入。与已规划的满载沿 N/N+1 对照共同按不同 UID 排空核对。`G-LOCAL-ID` 的 `P-ENTRY → CK-ENTRY` 用已有其他空位与沿前全占用的成对历史，区分同沿分配与刚释放 ID 的隔沿复用。`P-QUEUE-INTENT → CK-QUEUE-INTENT` 仍需设计 owner 定义允许丢弃和合并。 |
| 补充 8、12、21、32，设计 62、167–175、260–261、273–274、509–514，质量 20、39。固定载荷、接受时更新、两级选择、等待、父级 QoS 和路由。 | `G-LEAF-TX` 的 `P-TX → CK-TX` 在真实握手比较同源 ID、地址和 14 个固定字段。当前 `StashPrefetcher.sv:443–752` 的 16 路接线均给出 `qos=0`、`tgtID=0`、`opcode=0x22`、`size=6`、`allowRetry=0` 及其余固定属性。`qos` 和 `tgtID` 的叶顶层零值另由 Yosys 单步 SAT (归档路径：`../../../../operator_inputs/stash-leaf-constants-20261211/fixed.log#L168`)交叉核对，队列为黑盒且输出无约束。QoS 绑 1 的独立对照日志 (归档路径：`../../../../operator_inputs/stash-leaf-constants-20261211/negative.log#L174`)记录反例。`CK-WAIT` 查等待换选及零交付，`P-TX-ARB → CK-ARB` 查握手推进历史、组内历史首选和回退。`G-PARENT-TX` 的 `P-TX-PARENT → CK-TX-PARENT` 在叶交付、Prefetcher 交接、CoupledL2 仲裁（引文指向输入 5）和实际外发分别追踪 ready、等待规则、身份、QoS、目标、地址及各属性。补充复核引用 XSCache 默认 SAM `AddressSet.everything → 0` 和按地址选目标的函数，提供叶 TgtID 的配置线索。父级实际 QoS 策略、目标映射及等待合同保持 OPEN。 |
| 补充 8、12、22、32，设计 63、76、183–193、262、264、293–294、527–532，质量 21。全宽资格、早到不缓存、跨 ID 并发、反馈呈现及保持。 | `G-LEAF-RSP` 的 `P-RSP → CK-RSP` 用前序真实接受和消费建集合。沿 N 首发的同 ID 在沿前无资格。撤掉早到脉冲的 valid 并保持 ID 时，沿后稳定的 ready 表示已发资格，持续观察无消费，重新呈现 valid 后才可消费。另一已发 ID 可与新发送同沿独立消费。`CK-ENV` 校验测试源保持与归属。`G-PARENT-RSP` 的 `P-RSP-PARENT → CK-RSP-PARENT` 以补充 32 和常量复核所列 CoupledL2 位置定位过滤及逆映射，由实际外发账本和返回链路核对响应类型、来源、身份恢复、首次呈现、保持以及常规复用后的重复响应归属。 |
| 补充 27–32，设计 169、316，质量 39。StashOnceShared、按地址处理排序、放弃提示仍有 Comp，源码另述禁止 RetryAck。 | `G-CHI` 的 `P-CHI-COMP → CK-CHI-COMP` 以 IHI 0050E.b §7.3 和相关响应表为线索，在实际外发与协议接受处查请求编码，在 Home 查同址排序及放弃提示后的 Comp，在返回链路查实际响应类型和身份。叶级 `opcode=0x22`、`size=6`、`allowRetry=0` 属于 `CK-TX` 的位值观察。外发属性、禁止 RetryAck 的适用条件及 Home 完成仍需当前集成证据和正式条款。缓存填充与 snoop 另需对端观察。 |
| 补充 34，设计 33、173、225、286、318，质量 41。等待、公平性、系统时间及有限排空。 | `G-PROGRESS` 的 `P-PROGRESS → CK-PROGRESS` 要求负载、信用、服务假设和上界。叶端在给定许可下可检查 `CK-ARB`，并按提示、接受、响应或取消逐 UID 对账有限排空。父级实际优先级、饥饿边界和对端响应上界仍需各自合同。 |
| 补充 8、23、34，设计 55、191、201–211、263、319、544–550，质量 22、42。本地异步取消、复位期间提示边界和跨纪元隔离。 | `G-RESET` 的 `P-RESET → CK-RESET` 在复位传播后采请求 valid 与旧 ID 的响应 ready，分别跟踪复位中撤回的提示和保持到首个合格沿的新提示，并核对新纪元收发与初始仲裁。复位中可能发生的地址写入保留为静态观察。`P-RESET-EPOCH → CK-RESET-EPOCH` 在父级与对端追踪已外发旧工作的终态，并用同 ID 再发前后及真实新响应的独立身份轨迹核对隔离。 |

源文档规划中的分箱、SVA、formal、综合和动态结果分别由 `OPEN-EXEC-01` 跟踪，并以各自正式工件核对。叶级常量复核在本阶段仅支撑当前配置的局部接线和组合常量，覆盖候选及采样窗口属于其各自的执行审阅。七个合同需求保持 OPEN。地址域由提示生产者和父级提供编码与重建规则，父级交接由接口负责人提供实际 QoS、目标路由及双向握手和身份转换合同，Home 完成由协议负责人提供可读条款并由集成与对端给出排序和 Comp 证据。队列意图、系统进度、复位隔离和叶级候选的独立判据继续沿用现有关闭动作。

## 开放项与关闭条件

| ID | 待确认范围及影响 | 承接与关闭条件 |
|---|---|---|
| `OPEN-PROTOCOL-01` | CHI 适用版本及编码、地址域与对齐、父级 QoS/目标路由及响应归属、响应源保持、等待换选约束及 Home 排序和完成。影响合法域、外发字段及端到端义务。 | 由协议和接口负责人提供可读正式条款、当前 producer/consumer 接线及字段策略，再用父级和 Home 的实际交接轨迹逐项复核。 |
| `OPEN-INTENT-01` | 满覆盖是否允许、重复提示是否需合并，影响积压与重复地址的正确性判定。 | 设计负责人确认丢弃与合并合同，以独立判据复核边界。沿用静态发现安排实验，结论保留依据等级。 |
| `OPEN-FAIR-01` | 无独立公平性、合法并发、响应与等待上界，影响进度签核。 | 父级与性能负责人提供进度假设、负载限制及可验上界，再做有条件的测量或证明。当前排空限制只用于受控测试。 |
| `OPEN-RESET-01` | 父级旧响应隔离及同 ID 复用合同未提供，跨复位系统正确性未证明。 | 父级复位和接收链路负责人提供隔离合同及复用正反轨迹，结合集成观察判定。 |
| `OPEN-EXEC-01` | 规格复核核对来源和检查计划。检查器、RTL 仿真、综合、断言、formal 和覆盖的验收分别依赖对应的正式执行证据。 | 在相应 ToffeeUT 阶段核对授权范围，分别绑定构建回执、运行与覆盖审阅。其他执行义务按最终合同明确承接和证明范围。 |

## 检查点共用观察与完成约定

以一份沿前稳定快照判定同拍各通道的事件。在非复位上升沿，提示以 valid 与 enable 为资格，发送及响应各以 valid 与 ready 为接受。沿后组合稳定值只用于观察新资格，不能回填此前握手。复位异步传播观察单独标记时间，在稳定后且下一上升沿前读取。响应探测即使 valid 为 0 也驱动已知 12 位 ID。等待快照保留候选与许可，比较有效载荷时区分等待观察和实际交付。

驱动历史给每个提示分配独立 UID，监视快照记录实际合格、发送和响应消费。UID、地址、局部 ID、纪元分别保持。可从事件独立核对握手计数、完整 ID 的账本归属、重复消费、待发项和已发项之间的资格差别，以及未涉及身份未被错误清偿。以已观察发送建立响应源资格时，要同时独立核查该次发送的地址、身份和发送许可，避免错误发送成为后续比较的依据。选择优先级、地址截取、固定码值、覆盖策略和精确复位效果来自当前实现，按静态候选比对级别记录。取得外部依据后才能判定这些策略本身，并复核具体配置与合法输入条件。

每个受控轨迹在启动前约定各次接受许可、反馈呈现延迟和有限观察预算。达到预算时仍待发送、待响应或未比较的 UID 记未完成。所有应保留 UID 必须交付并清偿，明确取消和候选丢弃分别记终态。覆盖、复位、禁能和负向响应不得暗中清偿其他 UID。进入静默窗前可加一个可识别的新提示、核对其响应，再禁止新提示并开放接受，观察是否有额外请求或旧 ID 资格。轨迹窗口支撑该历史下的完成性，不给出系统时间上界。本节定义检查和完成条件，检查点实际执行状态以相应运行证据为准。七项 OPEN 的关闭动作见其 `next_action`，动态验证继续由 `OPEN-EXEC-01` 跟踪。

## 实现责任与退出约定

本规格维护行为组、需求来源、检查点与观察边界。后续在 [验证规格](../verification/stash_prefetcher.md) 建场景、判据及有界完成义务。实现阶段让 tests 通过事务表达历史。transactions 定义带身份的提示、请求、响应与控制事件，env 绑定端口与时钟，agent 暴露事务执行及排空接口，driver 唯一驱动并记发射，monitor 采集同拍各通道及握手，model 从允许的输入历史和独立合同产生预期，checker 作逐字段与逐身份比较并对账终态与禁止副作用，coverage 统计实际观察及已完成比较的类别，tests 选择场景及正反对照。复用已启用的 Toffee 组件及根 fixture 入口，后续阶段复核实际端口、采样相位和真实执行链。队列覆盖、复位取消与正常完成分别对账，受控排空给所有在途事务明确终态。

- **工作流及报告交付**。完成 full configured scope 中启用的门槛，分别提交或说明真实构建、冒烟、功能检查、原生及功能覆盖、失败归因和结论。报告绑定源码、构建身份、实际种子、签名完整运行、确切 nodeid 和同轮覆盖。保留原始 FAIL、ERROR 及其他 pytest 状态，设施错误先修复并复验，合法激励下的真实失败保留并以实际波形和独立预期归因。已执行但依据不足的条目可记 UNCERTAIN。未运行、观察不到或缺合同的条目保持未证明，列出责任和关闭条件。按原门槛如实交付 FAIL 或 INCOMPLETE 及残余范围。
- **硬件通过**。必验行为须有当前配置的合法激励、真实到达、独立 oracle、实际比较、完成性检查及必要的正反对照。必验范围中的 FAIL、ERROR、UNCERTAIN 或必验缺口会阻塞通过；开放项按其影响范围得到独立依据并关闭。达到覆盖目标、记录残余、完成工作流均各有对应证据，硬件通过还需满足上述功能义务。
- **覆盖目标**。按 `COVERAGE-POLICY.json` 及本轮运行配置，原生 line 99%、branch 99%、toggle 90%。功能覆盖逐个正权重 group、point、cross 默认 100%，仅当验证合同明确给出其他目标时采用其约定，必验场景及缺口审阅要求照常执行。2,346 为源文件物理行数，实际原生分母来自签名运行的计数器。逐项说明缺要求、缺场景、观察限制或有依据的不适用，保留原计数与证据。

```yaml
kind: design
dut: stash_prefetcher
behavior_groups:
  - id: G-HINT
    behavior: "入口 valid/enable 采样、空旁路与 64→48 位地址交接"
    source: "inputs/docs/stash_prefetcher.md#L8-L18"
    responsibility: "叶级观察采样、旁路和低 48 位。提示生产者定义时序、地址单位及对齐，父级确认地址消费与高位语义。静态候选与地址域 OPEN 分别保留。"
    requirements: [P-RECV, P-ADDR-DOMAIN]
  - id: G-QUEUE
    behavior: "满载覆盖、同沿入出与积压留存"
    source: "inputs/rtl/OverwriteQueue.sv#L72-L161"
    responsibility: "叶级维护 16 项待分配存量，禁止额外丢失或覆写在途项。设计负责人确认允许丢弃的身份，端口排空可间接辨别留存。"
    requirements: [P-QUEUE, P-QUEUE-INTENT]
  - id: G-LOCAL-ID
    behavior: "分配与复用局部 ID，区分重复地址的事务"
    source: "inputs/rtl/StashPrefetcher.sv#L129-L177"
    responsibility: "叶级按沿前空闲分配并保留事务身份，设计负责人确认重复提示的合并策略，父级承接外部 ID 与本地复用隔离。"
    requirements: [P-ENTRY, P-QUEUE-INTENT, P-RESET-EPOCH]
  - id: G-LEAF-TX
    behavior: "候选地址与请求字段的握手交付，以及组内和组间选择"
    source: "inputs/rtl2spec/StashPrefetcher_document_quality_review.md#L20"
    responsibility: "叶级在实际接受沿交付完整同源载荷，等待无消费且不更新历史。父级决定许可并确认等待期间的消费规则。"
    requirements: [P-TX, P-TX-ARB, P-TX-PARENT]
  - id: G-PARENT-TX
    behavior: "父级接受、转换身份和请求外发"
    source: "inputs/docs/stash_prefetcher.md#L27-L32"
    responsibility: "直接父级 Prefetcher 和外层 CoupledL2 承接 ready、外部事务身份、QoS 策略、目标路由、地址及属性转换。叶级可采实际请求交付与本地位值。仲裁输入 5 为待核实的当前接线位置。"
    requirements: [P-TX-PARENT, P-ADDR-DOMAIN]
  - id: G-LEAF-RSP
    behavior: "按完整 ID 匹配已发事务、消费与释放"
    source: "inputs/rtl2spec/StashPrefetcher_document_quality_review.md#L21"
    responsibility: "叶级只在合资格的响应握手释放对应条目，不消费早到或别名输入。父级须交付有真实外发归属的反馈。"
    requirements: [P-RSP, P-ENTRY, P-RSP-PARENT]
  - id: G-PARENT-RSP
    behavior: "外部响应归属过滤及局部 ID 逆映射"
    source: "inputs/docs/stash_prefetcher.md#L27-L34"
    responsibility: "CoupledL2 与 Prefetcher 承接来源、类型、归属过滤、保持和身份恢复。叶级可核对 ID 与握手，外部属性及纪元由父级观测。"
    requirements: [P-RSP-PARENT, P-RESET-EPOCH]
  - id: G-CHI
    behavior: "外部独立 Stash 的编码、地址排序与 Home 完成"
    source: "inputs/docs/stash_prefetcher.md#L25-L32"
    responsibility: "CHI 集成与 Home 承接外发接受、适用编码、按地址排序和 Comp。叶级无外部响应类型或缓存填充与 snoop 完成观测。"
    requirements: [P-CHI-COMP, P-TX-PARENT, P-RSP-PARENT]
  - id: G-PROGRESS
    behavior: "竞争下的接受、排空和最终响应义务"
    source: "inputs/docs/stash_prefetcher.md#L34"
    responsibility: "叶级可在给定许可历史下观察仲裁和有限排空，父级、对端及性能负责人提供流量、信用与有界服务合同。"
    requirements: [P-TX-ARB, P-PROGRESS]
  - id: G-RESET
    behavior: "本地异步取消、新纪元初态与跨层隔离"
    source: "inputs/rtl2spec/StashPrefetcher_document_quality_review.md#L22"
    responsibility: "叶级清本地资格及历史，父级和对端决定旧外发终态并防止旧响应误用已复用 ID。旧、新响应引脚相同时需要集成区分证据。"
    requirements: [P-RESET, P-RESET-EPOCH]
requirements:
  - id: P-RECV
    statement: "只有合格沿接收一条提示并保留位 47:0。空队列有沿前空位时旁路至条目，不额外排队。无效或禁能不得产生新提示，禁能不得取消旧事务。"
    precondition: "复位无效，地址及资格在上升沿前稳定。端口采样条件为 valid 与 enable 同为 1，系统地址合法性见 P-ADDR-DOMAIN。"
    observation: "直接采集 64 位提示和资格。通过后续 48 位请求地址及交付次数间接核对提示留存和空旁路。"
    timing: "采样沿 N 即可空旁路分配。隔离单候选且目标给许可时最早 N+1 交付，入口无 ready。"
    source: "inputs/rtl/StashPrefetcher.sv#L178-L217"
    basis: inferred
    next_action: "向提示生产者核实有效时序及地址类型。用独立合同复核资格，地址映射依 P-ADDR-DOMAIN 关闭。"
  - id: P-QUEUE
    statement: "16 项待分配队列按队首先取。无出队时，未满则追加，已满则仅覆盖最旧等待项。非空同沿出入取旧首并留新尾，占用保持。仅出队时去队首，无入无出时保持。不得额外丢失、重复交付或覆盖已分配条目。"
    precondition: "非复位且输入历史已知。入队须为合格提示，出队须有沿前空闲的条目；空队列的合格提示同沿可分配时按 P-RECV 旁路。"
    observation: "队列无读口。通过不同提示地址、实际发送与单槽串行排空历史间接核查留存、丢弃及顺序。"
    timing: "使用入队沿前队列占用和可分配状态。全占用时，响应 N 沿释放只为 N+1 沿提供空位。"
    source: "inputs/rtl/OverwriteQueue.sv#L72-L161"
    basis: inferred
    next_action: "取得 P-QUEUE-INTENT 的设计策略，再复核溢出、环回和满队列同拍入出的留存判据。"
  - id: P-ENTRY
    statement: "从沿前空闲条目中取最低 ID，每沿最多分配一个，按 12 位编码提供 ID 0–15。重复地址独立分配，不改写其他占用条目，也不在响应消费同沿重用该条目。消费沿若另有沿前空位，可以同时分配该既有空位。"
    precondition: "非复位，存在待分配的提示，沿前有本地空位。重复提示在系统上的合法性与合并策略见 P-QUEUE-INTENT。"
    observation: "按实际请求的地址与完整 ID 配对、提示和响应历史间接检查分配、独立身份与复用。"
    timing: "消费沿 N 释放，最早 N+1 分配，沿后稳定可见新候选，最早 N+2 交付该新请求。"
    source: "inputs/rtl/StashPrefetcher.sv#L129-L161"
    basis: inferred
    next_action: "请设计负责人确认分配优先级和同沿边界，父级负责人确认局部 ID 复用边界。"
  - id: P-TX
    statement: "一个发送握手仅交付同一条目的 48 位地址、12 位 ID 和固定请求字段。等待不得消费、产生响应资格或造成重复交付。"
    precondition: "非复位且有待发候选。父级实际接受必须给出 ready，字段的协议语义和系统合法域见 P-TX-PARENT、P-ADDR-DOMAIN、P-CHI-COMP。"
    observation: "实际握手直接比较全部字段。opcode 为 0x22、size 为 6，memAttr_allocate/cacheable/ewa 和 snpAttr 为 1，qos/tgtID/likelyshared/allowRetry/order/pCrdType/memAttr_device/expCompAck 为 0。无效拍屏蔽载荷。"
    timing: "用上升沿前稳定的 valid、ready 和载荷判定接受。valid 为 1、ready 为 0 时只观察候选。"
    source: "inputs/rtl/StashPrefetcher.sv#L443-L752"
    basis: inferred
    next_action: "核对当前父级采样和属性转换合同，并以适用 CHI 条款独立复核字段。"
  - id: P-TX-ARB
    statement: "两组择一。单组接受后偏好本组，双组接受后偏好另一组，复位初始双组偏好高组。各组从上次接受时仍待发且高于该次获选 ID 的集合取最低一项。该项当前有效才优先采用，否则回退到当前最低有效项。一次接受只更新获选路径，等待不推进仲裁历史。"
    precondition: "非复位且沿前有待发候选。组别为 ID 0–7 和 8–15，观察双组交替须保证每个相关接受沿均有两组候选。"
    observation: "直接记录等待及接受的地址和 ID，间接核对选中组、组内顺序和历史。背压中候选可变。有限观察只核对给定历史。"
    timing: "候选组合选择，只有非复位有效接受沿更新历史。"
    source: "inputs/rtl/TwoLevelRRArbiter_11.sv#L391-L401"
    basis: inferred
    next_action: "对照 FastArbiter_23.sv 第 213–307 行的组内规则，请设计方确认优先策略，向父级核实 P-TX-PARENT 与 P-PROGRESS。"
  - id: P-RSP
    statement: "ready 独立于 valid，要求完整 12 位 ID 与已发未完成条目匹配。仅握手释放该条目。无 valid、未拥有、未发送、再发前重复及高位别名均不得释放或缓存响应。"
    precondition: "正常反馈须归属于同纪元内此前真实发送的未完成请求，每请求一次。等待保持是当前激励约束。越界和早到按端口诊断。"
    observation: "直接采样完整输入 ID、valid 和 ready。由后续 ready 与重新分配到该 ID 的地址间接检查释放及未误释放。"
    timing: "沿 N 首次发送该笔请求时，同 ID 的沿前 ready 为 0。沿后传播稳定且 ID 仍匹配时 ready 可变为 1，最早在 N+1 沿消费。N 沿可同时消费另一已发 ID。按消费沿更新资格。"
    source: "inputs/rtl/StashPrefetcher.sv#L753-L769"
    basis: inferred
    next_action: "对照同文件第 162–177、203–442 行和条目状态转移，请父级确认过滤、呈现时序及归属保证。"
  - id: P-RESET
    statement: "高有效异步断言取消叶端排队和条目资格并清仲裁历史。复位中已撤去的提示不得形成有效请求，恢复后合格提示建立新历史。当前条目地址寄存器无复位，依据资格与后续有效事务检查本地取消。"
    precondition: "可有排队、待发或已发未完成记录。复位在时钟沿间断言，按时序解除，已知输入用于判断资格。"
    observation: "直接观察复位传播后的请求 valid=0 及已知 ID 的响应 ready=0。通过旧请求不再发送与新事务正常推进间接核对本地取消。无外部取消输出。"
    timing: "断言后无需等时钟上升沿更新资格，待传播稳定采样。恢复后的首个合法沿可接受新提示。"
    source: "inputs/rtl/StashPrefetchEntry.sv#L61-L79"
    basis: inferred
    next_action: "向复位负责人确认恢复约束和本地取消合同，跨纪元交接由 P-RESET-EPOCH 处理。"
  - id: P-ADDR-DOMAIN
    statement: "须确定提示地址种类、有效位、单位、对齐和父级映射。不同合法系统地址不得因未确认的截取规则发生无定义别名。"
    precondition: "上游地址必须来自本配置许可的提示源，合法位域及对齐条款待提供。仅受控探针可驱动未经确认的高位或未对齐值。"
    observation: "叶端可直接见 64 位提示、48 位原样截取的实际请求，无法看到外部重建地址与高位在父级的使用。"
    timing: "在提示合格沿记录原值，在后续真实发送和父级外发交接核对映射。"
    source: "inputs/docs/stash_prefetcher.md#L8-L12"
    basis: open
    next_action: "请提示源和父级负责人提供当前生产者类型、地址生成与父级消费的赋值/合同，确认高位、地址域及对齐。关联 OPEN-PROTOCOL-01。"
  - id: P-QUEUE-INTENT
    statement: "须确定提示可丢失、可合并和必须保留的条件，防止实现静默丢失应保留提示或多发应合并请求。"
    precondition: "正常生产者产生队列满、同沿出入竞争或重复提示。可达性和策略需设计方确认。"
    observation: "以受控的分配及发送历史检查留存项与重复项。实际 RTL 满可覆盖，未做地址合并。"
    timing: "在满载竞争沿判定取舍，以随后排空历史对账。"
    source: "inputs/docs/stash_prefetcher.md#L34"
    basis: open
    next_action: "请设计负责人提供本配置溢出和重复提示策略，明确每个提示的许可终态。关联 OPEN-INTENT-01。"
  - id: P-TX-PARENT
    statement: "父级须只接受真实交付项，按适用合同转换外发身份、地址、QoS、目标路由及其余属性。须核实等待载荷规则，禁止使用未被接受的候选。"
    precondition: "有效叶请求经实际 Prefetcher 实例交接到 CoupledL2，生产接口属于本配置。父级读写细节待核实。"
    observation: "叶端可见候选变化、握手和全部载荷。父级仲裁输入、外发 flit、被替换或增补的字段需集成观测。"
    timing: "比较背压期间与接受沿，追踪接受后至实际外发。等待锁定及保持窗口需合同明确。"
    source: "inputs/docs/stash_prefetcher.md#L32"
    basis: open
    next_action: "请提供当前 Prefetcher 接线、CoupledL2.scala 第 612–634、734–756 行及对应生成接线和配置，核实仲裁输入 5、ready、等待规则、QoS 如何继承或重设、SAM 或其他目标映射及其余字段转换。关联 OPEN-PROTOCOL-01。"
  - id: P-RSP-PARENT
    statement: "父级须过滤响应类型和归属并恢复正确 12 位局部 ID。禁止他源、错误类型、重复响应释放本层或将其误归给已复用 ID 的请求。"
    precondition: "有效外部响应属于已外发的本层请求，归属、来源和类型须由父级判定。回复呈现及等待保持规则待确认。"
    observation: "本层直接看到恢复后的 ID 和握手。外部类型、来源、父级重新编码的事务 ID 及过滤和逆映射由父级接收链路观测。"
    timing: "沿前 ready 使用先前本地接受历史。父级须明确首次呈现、等待保持及消费后防重复的时序。"
    source: "inputs/docs/stash_prefetcher.md#L32"
    basis: open
    next_action: "请提供当前 Prefetcher 返回路径、CoupledL2.scala 对应返回逻辑及 CoupledL2.sv 第 2846–2873、5486–5490 行的过滤、身份恢复和保持规则。关联 OPEN-PROTOCOL-01。"
  - id: P-CHI-COMP
    statement: "协议摘述要求合法独立 Stash 按地址处理排序，并由 Home 返回 Comp，即使放弃提示也不能漏发 Comp。实际适用条款及编码仍待复核。"
    precondition: "请求已被父级外发并在适用 CHI 配置下获协议接受。适用版本、地址域、属性和响应种类须由独立条款确认。"
    observation: "叶端仅有请求交付和 ID 消费。外部 flit、Comp、Home 地址排序和缓存填充/snoop 各需集成或对端证据。"
    timing: "沿父级接受、外发、Home 处理及返回逐环节对账。协议完成时限和排序以原条款为准。"
    source: "inputs/docs/stash_prefetcher.md#L27-L30"
    basis: open
    next_action: "请协议负责人提供可读 Arm IHI 0050E.b §7.3、相关字段及状态响应表、第 13 章和配置绑定，由集成层查 StashOnceShared、RetryAck、Comp 及地址排序。关联 OPEN-PROTOCOL-01。"
  - id: P-PROGRESS
    statement: "需在明确的负载、信用和服务条件下定义等待、接受和响应上界。已接受且未取消的义务不能因持续积压被记为完成。"
    precondition: "合法并发、目标服务和响应进度假设需由父级及对端提供。"
    observation: "可按叶端提示、等待、实际接受和响应消费历史测量局部延迟。控流排空不能证明系统上界。"
    timing: "起点、终点、复位/覆盖处置及适用的周期数以进度合同为准。"
    source: "inputs/docs/stash_prefetcher.md#L34"
    basis: open
    next_action: "请父级仲裁、响应源和性能负责人提供流量/信用假设及有界服务合同。关联 OPEN-FAIR-01。"
  - id: P-RESET-EPOCH
    statement: "跨复位时父级须防止旧响应释放同 ID 的新事务。须明确旧事务终态、隔离机制和新纪元复用许可。"
    precondition: "复位前存在已外发未完成请求，复位后可能重新发送同一局部 ID。"
    observation: "在隔离历史中，叶端可探测未重新发出的旧 ID 无资格。相同 ID 再发之后，旧响应与新响应位级相同，由父级及对端提供独立归属证据。"
    timing: "在复位断言和解除、复用前及再发后分别检查。纪元切换与旧响应排空/屏蔽窗口待确认。"
    source: "inputs/docs/stash_prefetcher.md#L6-L8"
    basis: open
    next_action: "请父级复位和接收链路负责人提供跨层复位同步、旧响应隔离、已接受请求终态及同 ID 复用合同，并在父级记录跨复位交接。关联 OPEN-RESET-01。"
checkpoints:
  - id: CK-RECV
    requirement: P-RECV
    stimulus: "复位解除且空历史，输入时序稳定，驱动 valid/enable 四组合及相邻两拍不同地址的连续合格提示。另在资格采样后维持 ready=0、降 enable 并驱动不同地址，继续保持 enable=0 并开放 ready，直至旧提示的请求和匹配响应各自握手。位级诊断用低 48 位零、全一、单独变最低位及只变高 16 位的成对地址；生产地址需 CK-ADDR-DOMAIN 许可。"
    observation: "在沿前快照记录 reset、64 位 io_recv_addr、io_recv_addr_valid、io_recv_pf_en，与后续真实请求的 48 位地址、完整 12 位 ID 和计数关联。隔离空旁路的 N 采样、N+1 接受。禁能轨迹同时记录实际响应握手及完整 ID。"
    comparison: "从驱动事件独立编号并按两资格位组合建提示集合。以驱动侧原始地址、连续 UID 与实际握手配对。按静态候选比较低 48 位、位诊断别名及隔离时延。无效且 enable=1 对照 valid=1 且禁能，再与合格拍比较，可排除只看任一资格位。连续合格 UID 和禁能前已接受 UID 均须各发送一次并清偿，无资格拍无额外请求。"
  - id: CK-QUEUE
    requirement: P-QUEUE
    stimulus: "用 16 个唯一已发且未响应的 ID 建立阻塞，追加互异低地址至 1、15、16 项并做绕回。分别构造非满追加、无入无出的保持、单独出队、非空非满同沿出入和满载竞争。满时分别在响应消费沿 N、下一沿 N+1、以及无释放时追加唯一 UID。逐次只释放一个已发 ID，等新请求接受后再释放下一项。人工满载的生产可达性待确认。"
    observation: "统一沿前采提示输入、响应 ID/valid/ready、发送 valid/ready/地址/ID。仅由满前态与随后单槽接受的地址次序反推留存，队列占用和丢弃无直接端口。"
    comparison: "按输入事件建立有序 UID 清单，守恒及在途不被覆盖从提示与握手历史核对。以静态候选比对空队列无空位后应留存、非满追加和等待保持。非空同沿出入须交付旧首并留新尾，单独出队须完整留下其余项。对满前态区分在沿 N 追加导致旧首被替换与沿 N+1 追加取旧首、留新尾，捕捉提前复用、丢新尾或丢两项。逐槽排空后核对每个 UID 的发送、响应或候选丢弃，下一哨兵完成且无额外发送。允许丢弃的系统意图待 CK-QUEUE-INTENT。"
  - id: CK-ENTRY
    requirement: P-ENTRY
    stimulus: "用时序稳定的隔离历史分别形成多空闲、唯一空闲及 16 个已发 ID 全占用。成对构造全占用和已有另一空位，在两种前态消费真实匹配响应并同时送入新提示。相同 64 位地址和只差高 16 位而低位相同的位级诊断分别给独立 UID。生产许可待 CK-ADDR-DOMAIN 与 CK-QUEUE-INTENT。"
    observation: "记录每沿完整 ID 及 48 位请求地址、提示资格、响应消费。沿 N 消费后观察稳定候选。若沿前已另有空位，则检查沿 N+1 的接受机会及该空位对应的完整 ID 与地址。若沿前全占用，则沿 N 后仍无新候选，沿 N+1 分配后才观察复用 ID 和新地址，最早沿 N+2 接受。"
    comparison: "用提示 UID 与纪元内在途账本检查 ID 域、无在途 ID 重复、逐次释放及无跨项地址污染。最低空闲、重复不合并与最早沿是静态候选。多空闲可区分错误优先级。全占用对照最早 N+1 分配，已有空位对照允许沿 N 分配该空位，均禁止在沿 N 复用刚消费的 ID。逐身份排空，未匹配响应的旧 ID 继续有资格。"
  - id: CK-TX
    requirement: P-TX
    stimulus: "复位后构造单一已知候选，以及地址独立可区分的多候选历史。接收方提供稳定许可，先等待再接收。"
    observation: "在每个真实 valid 且 ready 的上升沿采完整快照。字段是 addr、txnID、qos、tgtID、opcode、size、likelyshared、allowRetry、order、pCrdType、memAttr_allocate、memAttr_cacheable、memAttr_device、memAttr_ewa、snpAttr、expCompAck，位宽见端口表。屏蔽无效载荷。"
    comparison: "先凭提示 UID、独立形成的候选历史和沿前许可核对完整 ID 与地址同源，分别以两候选交叉地址和 ID 作负对照。固定 14 字段按 P-TX 的静态接线值逐字段比较，协议意义待 CHI 合同。等待不入发送账，所有实际接受项逐 UID 消费同纪元匹配响应，禁止重复和额外请求。"
  - id: CK-WAIT
    requirement: P-TX
    stimulus: "在独立轨迹建立空闲、单候选持续 ready=0、等待中新增高组候选、16 个已发 ID 都未获响应四种前态。检测等待资格时给已知响应 ID，响应 valid=0 或另编诊断。"
    observation: "逐沿前记录请求 valid/ready 及有效时全载荷，采完整响应 ID/valid/ready。区分无候选、等待及无可分配条目。记录等待换选前后的地址与 ID。"
    comparison: "用有效接受历史核对等待拍零交付、待发 ID 无响应资格。空闲与已发满占用即使 valid 同为 0 也由账本区分。一个候选受阻后开放许可，应仅交付一次并完成响应。换选仅评估静态候选，父级同意换选待 CK-TX-PARENT。"
  - id: CK-ARB
    requirement: P-TX-ARB
    stimulus: "先让两组均有候选，然后在双组持续有效时开放许可。另做仅低或仅高组先接受再达双组的成对历史。组内预置 0、1，接受 0 时保留 1，应答 0 后补不同地址的 0，再以接受 1 后仅有 0 对照回退。额外插入 ready=0 的等待沿。"
    observation: "每个沿前从提示、已接受请求和响应建立候选历史，采请求 valid/ready 及完整 ID 和地址。对照两组持续有效的每个接受沿，避免把单组退化算成双组轮转。"
    comparison: "以表列静态观察判别初始高、双组高低高、单组接受后的组偏好、历史 1 压过新 0 及回退到 0。与固定优先或仅看当前最低值、在等待沿推进历史等错误分别对照。接受一次只推进获选路径，未选地址和身份按受控服务逐项送达和清偿。策略正确性及系统进度独立判据未齐。"
  - id: CK-RSP
    requirement: P-RSP
    stimulus: "按同纪元先前真实接受且未清偿的请求构造合法响应，覆盖 ID 0/15、乱序、发送新 ID 同沿消费另一已发 ID。受控诊断另驱动未拥有、仅候选、首发同沿、已消费未再发、0x010、0xFFF 及与在途 ID 低四位相同的高位别名。"
    observation: "每沿同时采完整 12 位响应 ID、valid、ready 和请求握手及 ID。首次发送 N 沿前同 ID 无资格，另采沿后稳定的 ready，N+1 才可消费持续呈现的诊断输入。匹配但 valid=0 独立观察。"
    comparison: "用之前已接受且未消费的全宽 ID 集合算沿前匹配，沿上至多移除当前一个，首次发送在该沿后入账。对照同 ID 与另一已发 ID 同沿，高位别名与原全宽 ID，无 valid 与有 valid。首发同沿的单脉冲撤回后，检查没有消费且该 ID 仍有资格。随后重新呈现 valid，才允许该 ID 由真实握手清偿。核对未涉及 ID 始终可匹配、消费后无二次释放，合法义务按 UID 完成。"
  - id: CK-ENV
    requirement: P-RSP
    stimulus: "正向轨迹用已知稳定输入并仅向同纪元真实接受的未清偿请求提供一次响应。若尚未消费，测试源保持 valid/完整 ID。早到等压力探针分别标诊断。"
    observation: "采实际通道快照、纪元和驱动日志，从首次呈现到接受按沿观察。任何 backpressure 或 wait 的比较均保留完整 ID。"
    comparison: "每个正向响应应能从先前请求实收账本独立归属，环境持有义务检查到消费。把误用候选作已接受或等待中改 ID 的负对照归设施或诊断，不能给 DUT 功能记账。结束时逐 UID 检查每项接受响应已消费且无悬空呈现。实际生产者保持与归属合同仍由父级提供。"
  - id: CK-RESET
    requirement: P-RESET
    stimulus: "在非采样沿断言高有效复位，空闲、积压、背压待发和已发未响应分别建前态。复位内送后撤的提示与保持至解除后首个合格沿的提示成对。使用当前测试恢复约束。"
    observation: "断言传播稳定后且下一上升沿前，独立采 reset、io_txreq_valid 和已知旧 ID 对应 io_rxrsp_ready。解除后采提示、请求及响应完整身份，旧 ID 探测限定到同 ID 再发前。"
    comparison: "用纪元账本区分旧的排队、待发、已发取消与新的提示采样。旧请求不得在排空窗口重现，复位中撤回的提示不得形成新义务。保持到解除后合格沿的新提示精确交付并消费，另对照复位后的初始组选择。检查资格无需地址寄存器清零。复用后旧响应的隔离由 CK-RESET-EPOCH 关闭。"
  - id: CK-ADDR-DOMAIN
    requirement: P-ADDR-DOMAIN
    stimulus: "取得生产者类型、时序和父级地址使用合同后，对照域边界、合法对齐与两个合法不同源地址。未确认的高位或不对齐值继续作为位级诊断。"
    observation: "记录合格沿 64 位源地址、实际交付沿 48 位请求和父级外发的重建地址、单位及身份。叶端没有传递高 16 位的独立字段。"
    comparison: "以生产者合同和父级消费映射算系统地址，用合法不同地址与同址对照捕捉 alias 或单位错误。逐身份追踪至父级外发且无串地址。当前只能对照静态截取，未获合同不能关闭。"
  - id: CK-QUEUE-INTENT
    requirement: P-QUEUE-INTENT
    stimulus: "在设计方确认正常提示的重复、满载和并发可达性与允许终态后，选择可合并与不可合并、允许丢与必须保留的对照。"
    observation: "在满载竞争沿采提示 UID 和同时收发，按单槽排空及完整请求地址/ID 追踪全部提示终态。"
    comparison: "独立策略须决定每个 UID 的合法终态与是否需要持续履约。多发必须合并项、丢失必须保留项和覆盖已分配项均应被区分。当前仅能观察实现可覆盖和不合并，合同仍 OPEN。"
  - id: CK-TX-PARENT
    requirement: P-TX-PARENT
    stimulus: "从当前父级合同构造叶候选变化、接受及拒收历史。用来源、身份和地址可区分的合法对照，区分 QoS 保留或重写、目标映射正确或错路由。叶口背压用于局部候选观察。"
    observation: "在叶接受沿、Prefetcher 交接、CoupledL2 仲裁（来源指向输入 5）、父级接受及实际外发沿捕获 valid/ready、来源和完整载荷。逐笔追踪重编码 ID、QoS、TgtID、地址和其余属性。"
    comparison: "用当前父级合同独立计算 QoS 与外发目标并对照实际值，逐项验证身份、地址及其余字段转换，禁止在未接受时取用候选、拆错字段、漏发或重复。对账所有已收且未取消 UID 的外发终态。关闭需父级接线、QoS 和目标映射规则、等待规则及相应集成观测，当前 OPEN。"
  - id: CK-RSP-PARENT
    requirement: P-RSP-PARENT
    stimulus: "从实际外发账本挑选合资格响应，对照错源、错类型、同局部低位的他源 ID、常规释放后同局部 ID 再发时的旧重复响应及合法等待历史。各类测试许可和区分依据需父级合同确认。"
    observation: "关联外部接受沿的类型、来源、完整外部 ID、父级过滤/逆映射与叶端 12 位 ID/valid/ready，记录等待的首次呈现及稳定性。叶端无外部来源和类型。"
    comparison: "按待提供父级合同独立算归属和全宽逆映射。授权响应恰好导致一次合法消费，拒绝项不得释放、缓存后误交付或误归于复用身份。无外部采样和身份合同，保持 OPEN。"
  - id: CK-CHI-COMP
    requirement: P-CHI-COMP
    stimulus: "取得独立 IHI 0050E.b 适用条款和配置后，构造已外发且获 CHI 接受的合法同地址操作与 Home 放弃提示对照，另以不同地址作为区分。"
    observation: "在父级外发和 CHI 接受沿采外部地址、属性、类型和身份，观察 Home 处理顺序、实际 Comp 与返回链路终态。叶端仅见握手和局部 ID。"
    comparison: "按正式状态响应表和排序规则比较，错误类型、遗漏 Comp 或违反同址顺序应可区分。StashOnceShared 的字段与完成种类须查正式表。设计源码引文中的禁止 RetryAck 须与协议和当前集成配置对照，不能由叶级 allowRetry=0 或 ID 响应单独判定。每笔已获协议接受工作按适用时限对账。缓存填充与 snoop 需对应层独立证据，当前 OPEN。"
  - id: CK-PROGRESS
    requirement: P-PROGRESS
    stimulus: "由父级与对端提供合法并发、流量、信用、服务间隔和响应假设后，选择持续双组竞争与违反假设的控制。叶端先做许可和响应可控的有限排空。"
    observation: "逐 UID 采资格沿、等待沿、请求接受沿、响应消费沿及明确取消沿，同时记录实际服务许可和在途积压。"
    comparison: "在假设成立窗口依独立合同确认进度起止与有限上界，漏发、饥饿、无响应或到时仍有积压需要可区分。有限排空的失败报未完成，受控时限不外推为系统承诺。仍 OPEN。"
  - id: CK-RESET-EPOCH
    requirement: P-RESET-EPOCH
    stimulus: "集成层构造复位前已外发未完成请求，复位后复用相同 12 位本地 ID。旧响应在再发前及再发后分别呈现，与真实新响应形成两纪元对照。"
    observation: "在复位边界和各实际交接沿观测旧/新外发身份、父级排空或屏蔽、恢复的本地 ID 和叶端消费。叶的同 ID 引脚无法在再发后区分两纪元。"
    comparison: "按待提供的复位、身份隔离与复用合同核对旧工作终态。旧响应不可使新 UID 清偿，合法新响应须恰好完成一次，无孤儿义务。当前叶可查再发前资格，集成判定仍 OPEN。"
```


## 既有规格记录

以下保留入库前的规格、基线观察及独立依据。旧状态描述属于其原记录，当前本轮交付及未闭环范围以正文和来源清单为准。

### StashPrefetcher — Design spec

状态：`public-292ba8ef6 / DefaultConfig` 的 RTL2Spec 已由 Master 验收。
动态验证与待确认合同见[验证规格](../verification/stash_prefetcher.md)。

#### 职责与上下游

接收上游的预取提示，排队并向父级 CHI 请求仲裁器提交独立 Stash 请求，维护本地事务身份直到收到合资格响应。父级负责外部路由、协议响应种类、系统地址合法域及跨复位隔离。

#### 接口、配置与合法输入

入口无 ready，valid 与 enable 同时成立的提示按低 48 位地址采样。发送接口以 valid/ready 握手交付请求；响应接口提供完整 12 位局部 ID。当前生成 `StashPrefetcher.sv` SHA-256 为 `69f3806cde1929371f2932278166435fe8acb6a90d7fa42cb46075a0161155c7`。

#### 行为要求、时序与并发

| ID | 当前配置的静态行为 |
|---|---|
| `P-RECV` | 合格提示采样，空队列有可用条目时同沿分配，禁能只影响新提示。 |
| `P-QUEUE` | 16 项有界队列，满而无出队时覆盖最旧提示；同沿入出保留新尾。 |
| `P-ENTRY` | 16 个局部 ID，最低空闲优先分配；重复地址独立，释放条目从下一沿可用。 |
| `P-TX` | 两级请求仲裁，发送握手更新选择历史；等待拍按当前候选观察。 |
| `P-RSP` | 只有已发送且未完成的匹配 ID 可以消费响应；消费后释放。 |
| `P-RESET` | 清除本地在途资格和队列，恢复时重新建立事务历史。 |

#### 依据与待确认问题

Arm《AMBA 5 CHI Architecture Specification》IHI 0050E.b，2021-08-16，
[发布原件](https://documentation-service.arm.com/static/6295e03db334256d9ea8ae86)，
本地核验副本 SHA-256 `02c120e91b28b93d115341ed63c3a3fd83b5e4fb30e6ceb8f0f2df7a2b1431a2`。
§7.3（7-297）定义独立 Stash 请求及 Home 的完成响应义务；请求完成须遵守该地址的处理排序，且即使 Home 放弃提示也须返回 Comp。独立协议中 StashOnceShared 的完成以 Comp 表达（状态响应表，opcode 表见第 13 章）。叶级发送握手只代表父级接受，Comp 不能证明最终缓存填充或 snoop 已完成。

锁定 XSCache `a041f0750e8aa2a831298977e3fac3fbdde7c93b` 的 `coupledL2/prefetch/StashPrefetcher.scala:42–56,68–95,112–145` 描述条目生命周期、StashOnceShared、禁止 RetryAck、OverwriteQueue 和响应匹配。`CoupledL2.scala:612–634,734–755,779–782` 描述父级事务身份转换和接收路径。当前 `CoupledL2.sv:2846–2873,5486–5490` 确认仲裁输入 5、响应过滤和身份恢复。正常响应账本依据真实请求接受事件与归属建立。协议约束和源码设计依据分别记录；父级端到端行为仍需运行证据。

提示覆盖策略、地址合法域、实际公平性、复位隔离和动态执行均待审查，见 `OPEN-INTENT-01`、`OPEN-PROTOCOL-01`、`OPEN-FAIR-01`、`OPEN-RESET-01`、`OPEN-EXEC-01`。本次规格验收未包含设计 owner 的独立产品签核。
#### 切分与硬件绑定（2026-11-16）

逻辑身份：`l2/stash_prefetcher`；生成 top：`StashPrefetcher`。

源码位置：`XSCache/src/main/scala/coupledL2/prefetch/StashPrefetcher.scala:98`。

实例样本：`XSTop.core_with_l2.l2top.inner_l2cache.prefetcher.stashPrefetcher`。

绑定样本为 `public-e716c7658 / DefaultConfig / 单核 / CHI E.b / OpenLLC`，含 `--fpga-platform --reset-gen`。父实例和源码位置登记在 workspace.json。

上述为历史绑定观察；当前基线的规格及未证明范围见前文。同名类型、参数复用或父级包含关系均不构成覆盖证据。
