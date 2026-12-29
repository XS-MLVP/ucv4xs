# mshr_ctl 验证规格

## public-9b0eeb0a5 增量合同

`DefaultConfig` · `MSHRCtl` · [来源与回归证据](../../../manifest/mshr_ctl.json)

MSHR 接收合并任务的 isKeyword。增加输入绑定和宽度校验，在无效合并请求上驱动高电平检查隔离。旧轨迹校验 198 个原输入后只将新增位补零。保留 SourceB 探测、背压与容量回放。有效合并的全链路关键字传递仍待独立证明。

使用 UCV 的原生构建，种子 1，单 worker，选择该 DUT 的全部测试。按物理行汇总原始行及分支计数，门槛 60%，保留分支与翻转原始统计。功能组按原有目标登记。未闭合项保留，资产验收不代表硬件签核。

父级回放需要 `pywellen==0.25.7` 和历史证据。将本地配置 `historical_roots.l2` 指向包含 `mshr_ctl/operator_inputs/` 与 `mshr_ctl/inputs/` 的证据根，数据来自 `task-000014`。输入仅作刺激来源，运行结果由当前 RTL 重新生成。

### 本次 UCV 回归范围

本次保留前次交付摘要中的 88 个用例节点，当前完整选择共 115 个，包含环境自检。相对前次摘要增加 27 个节点，其中包括预置工程已有的增量。原始行命中 1138/1238（91.92%），未排除生成封装。功能覆盖率为 100.00%。用例统计为 115 PASS。

## 历史合同与证据范围（task-000014）

以下沿用原任务记录。旧版本、端口、路径、计数及开放问题保留历史含义，当前变化以上文为准。

基线为 `public-292ba8ef6 / DefaultConfig`，顶层为 `MSHRCtl`。本规格据 12 个行为分组、19 项要求和 31 个检查点规划。启动文档的 CASE/CK/COV 在下表保留，拆分项沿用原覆盖归属。机器块按 `scenario + outcome` 细分每格。计划级证据来自真实输入盘点、端口及源行追溯。设计要求的依据分级仍为 10 项 inferred、9 项 OPEN。 [设计规格](../design/mshr_ctl.md) · [逐行追溯](../../../manifest/mshr_ctl.json) · [启动设计资料](../../../manifest/mshr_ctl.json) · [质量复核](../../../manifest/mshr_ctl.json)

## 事务采样与账本

令 c 为非复位时的上升采样沿。驱动在低相位建立并稳定，沿前在一次快照里读取同拍所有输入、公开 valid/ready 和各自满足有效条件的载荷。随后推进一个沿，稳定后另读状态及组合结果。先保留同拍所有路的样本，再处理账本，避免一路推进影响另一条路的沿前资格。复位断言稳定窗单列，可在下一时钟沿之前观察。无效输出载荷屏蔽。测试通过事务 API 描述生产者及消费者角色，物理信号由环境绑定，向监视器交付同批样本。 [端口原件](../../../manifest/mshr_ctl.json)

| 接口角色 | DUT 物理观察与义务 |
| --- | --- |
| MainPipe 与 ReqArb 的准入流水 | `io_fromMainPipe_mshr_alloc_s3_valid` 是分配输入事件，无 ready。沿前确认候选前态，合法有效沿建立新的事务 UID，沿后查写入。 `io_toMainPipe_mshr_alloc_ptr` 与 `io_toReqArb_block{A,B}_s1` 为组合投影，`io_pipeStatusVec_{0,1}_valid` 为实时输入。S1 真实接受位于父级。 |
| CHI TXREQ/TXRSP、MainPipe、probe 下游 | `io_toTXREQ`、`io_toTXRSP`、`io_mshrTask`、`io_toSourceB` 均以本路沿前 valid 和 ready 同真接受。等待与实际接受分别记账。MSHR 到 SourceB 的内部入槽独立于公开 probe，后续 C 回执再单列。 |
| CHI RX、SinkC、替换及合并生产者 | `io_resps_{rxrsp,rxdat,sinkC}_valid`、`io_replResp_valid`、`io_aMergeTask_valid` 均无 ready；在有效沿带完整字段按合法历史及对应资格入账。接受的回执只冲销其适用义务。 |
| 信用与 grant 管理 | `io_pCrd_<i>_query_valid` 是逐槽查询通知，`io_pCrd_<i>_grant` 是独立授权输入。GrantBuffer 的 `io_grantStatus_<i>_{valid,set,tag}` 是实时依赖状态。依赖解除、信用到达和实际发送分别观察。 |
| 元数据缓冲与观测端 | `io_nestedwb_*` 由地址及操作位构成，无总 valid。 `io_nestedwbDataId_valid` 与 `io_dataRefill_valid` 为无 ready 的有效通知，按用途取沿前索引或延迟。 `io_releaseBufWriteId` 无自身有效位，只是组合索引。 `io_msInfo_<i>_valid` 保护槽快照。 `io_l2Miss` 是组合电平，`io_perf_{0,1,3}_value` 是有历史的流水统计。 |

在输入侧维护逻辑 UID、沿前物理槽与分配代际、任务类别及各待发/待回义务。4 位槽、8 位入口 ID、12 位 CHI txnID/DBID、11 位节点号和地址归属分开保存。地址的 set、tag、字节偏移，以及 SourceB grant 索引和父级缓冲索引分别有不同粒度和生命周期。实际指针、获选身份、内部状态、公开 willFree 与收到的响应均作为比较对象。期望只从已确认约定、独立输入历史或下述可论证的不变量生成。反馈无代际字段时，旧流隔离需要生产者证据。

## 空历史 Q 与独立判据

Q 由复位控制器在 clock 低时建立高有效复位并保持两个已知上升沿，随后低相位释放。MainPipe 分配 valid、两个流水 valid、RXRSP/RXDAT/SinkC valid、替换与合并 valid、16 路 pCrd grant 及 GrantBuffer valid、六个嵌套操作位均持续为 0。其余输入初始化到确定值，场景仅改写各自列出的无效载荷、无操作地址或消费 ready。任何一项产生真实事件都要停止使用 Q 的零义务判据，重新建立合法非空历史。

空账本足以推出公开接受、在途入口、信用查询、嵌套索引通知和回填通知不得凭空产生。ready 只表达接收能力。无总 valid 的嵌套通路以操作位表达动作。统计的源事件仍需本身有效，故无效的 `last` 不生事件。性能等到两次已知无事件采样后比较零贡献，避开未初始化历史。此判据不需要 selector 次序、协议 opcode、地址变换、固定候选、默认无效载荷、退避或非零计数公式。Q 的观察窗用来检出指定的可见副作用，活跃事务的复位、合法服务时间和跨代隔离由各自缺口承接。

合法对照为同一 Q 历史下默认载荷和无效非零扰动。每个扰动记录真实驱动值和有效位，先隔离一路再测定向同拍。将单个假有效、假握手或统计误计注入同一 checker 的样本作拒绝对照，并用合法样本证实可接收。注入用于 checker 自检，后续真实 DUT 运行仍需分别观察实际端口。Q 只认领空历史的对应检查点投影。

## 基础事务 API 合同

基础用例通过根 `env` fixture 取得 `MSHRCtlAgent`。fixture 建立 Q 后，最小场景调用 `await env.reset()` 观察高有效稳定窗和两个复位上升沿，在低相位释放。随后以 `await env.cycle()` 和 `await env.cycle(QuietCycle(ready=ALL_READY))` 观察两个非复位上升沿。两次调用均关闭所有生产者，第二次提高四路接收能力。调用方只提交 `QuietCycle` 及其逻辑记录，由环境独占驱动和采样时钟。构造器拒绝未知字段、显式缺失所需的逻辑子记录及越宽的值，保留无效载荷和 ready 的声明默认值。驱动器在写入前核对完整向量的必需字段和所有权，每次按 c 沿配对返回不可变的 `ObservedCycle.pre` 和 `.post`。

| 事件 | 条件与义务 |
| --- | --- |
| API 向量已发射 | Driver 在低相位写入完整向量并等待组合稳定，沿前快照逐字段核对实际输入。该向量建立一次边沿观察义务。 |
| DUT 接受输入事务 | 由真实生产者的有效事件和合法历史判定。MainPipe 分配无 ready，反馈还受对应活跃身份和条件约束。Q 没有有效生产者，输入接受数为零。 |
| 公开响应或交付 | 有效响应取本路 valid 及其限定载荷，无 ready 的通知取独立有效条件。四路握手从 `ObservedCycle.accepted_sends` 取同一个 c 沿的沿前 valid 与 ready。沿后快照用于观察状态。 |
| 完成观察 | 每个已发射的向量都须采到紧接的上升沿、完成实际比较并在下一低相位返回。`await env.finish(observe_cycles=1)` 追加且检查一个安静沿，再核对已发射与已检查的计数并关闭会话。该预算只限定 Q 的观察窗。 |

独立期望来自空生产者账本。沿前沿后均无活动槽、有效发送、信用查询、嵌套索引和回填，miss 为低，四路在 c 沿零交付。第一个非复位沿后和第二个非复位沿前屏蔽性能历史，第二个非复位沿后比较 `(0, 0, 0)`。ready、无效载荷或向量完成均不新增事务身份。环境自检 `test_native_phase_and_quiet_completion`、`test_quiet_checker_rejects_single_fault` 和 `test_wrong_input_cannot_establish_q_history` 提供合法、错误采样和准入拒绝对照。

生产者角色与实际方向取启动 RTL2Spec 的接口表，MainPipe 和 ReqArb 的父级绑定取附录 C 的静态摘要。非空场景仍需对应版本的 S1/S3 准入与目录/待办编码（`OPEN-ALLOC-ENV`）、合法反馈与代际（`OPEN-RSP-ENV`）、对端等待或复位终态（`OPEN-STALL-RESET`）及父级数据和任务消费规则。当前输入缺少这些受认可的合同或轨迹，保留上述缺口及其他既有 OPEN。扩展时先取得相应独立依据，再建立非空前态并逐身份核对接受、有效响应和终态。 [启动接口表及附录 C](../../../manifest/mshr_ctl.json)

## 类别与结果域

| 分组 | 可规划的窄检查 | 需补合同或观察的结果域 |
| --- | --- | --- |
| G-ALLOC | 全无分配属于 Q 公共前态 | 空洞、仅 15 空与满表，A/B 阈值，S2/S3 等合计异组成，父级准入 |
| G-LIFETIME | Q 无活动身份 | 待发与待回、结清、异槽同沿写入、清除后同槽复用、旧代隔离 |
| G-DISPATCH | 无候选及 ready 变化下零交付 | 单候选、同组/跨组、四路接收、真等待及恢复 |
| G-PROBE | Q 的无公开 probe 纳入空选择 | 0/1/3/4 槽、满槽出而未同沿入、异槽双事件、无/单 grant 冲突、对端 C |
| G-RESP | 空历史下无效 RXRSP/RXDAT/SinkC 不生回填或确认 | 正常或错误响应、完整 ID/地址投影、单拍多拍、同拍与跨拍、trace 与确认来源 |
| G-CREDIT | 空历史下无授权、无有效反馈时无查询或任务 | 等待与授权、同沿 Ack/grant、背压下重发及后续响应 |
| G-PIPE-FEEDBACK | 空历史的无效替换/合并不生任务 | 正常替换、retry 计数与退避、位图与投影、合并真实消费 |
| G-DATA-SOURCE | 空历史无操作时无索引通知 | hit/withData 分支、索引与状态差别、嵌套操作冲突、父级数据本体 |
| G-RESET | 空复位前后零有效与零交付 | 部分占用、排队 probe、父级停发和在途取消、恢复后实际新事务 |
| G-ERROR | Q 仅支持无事务时的零可见副作用 | 同类健康/单错/组合、错误去向和实际写抑制 |
| G-MONITOR | 无有效事件、空集合和已初始化性能流水 | refill 资格与截取、miss 分类、门限与回绕、可达并发和消费 |
| G-EVIDENCE | 已建立计划级追溯 | 当前构建/回归/覆盖/适用证明与父级证据，变体执行另归其工程 |

## 来源、场景与区分样本

下表逐项落到机器块中的 outcome。active 只对应 planned 格。deferred 对应 gap，由每格的依据与场景的关闭条件确定所需证据。na 仅用于该前态没有相应义务的两格，关联有义务的场景继续保留。out-of-domain 只移交另一 DUT 变体的执行。全满强送、旧代复用后非法驱动、未确认的 grant 多匹配和向空槽发送合并/信用/替换均按条件保留为隔离表征。其合法性和功能结论需各 OPEN 所列来源。

| 场景 | 要求与分组 | 检查点 | 原覆盖归属 | 处置 | 合法对照或拟检出的错误 |
| --- | --- | --- | --- | --- | --- |
| CASE-RESET-QUIET | P-RESET · G-RESET | CK-RESET | COV-RESET | active | 把一个无效槽改为有效，checker 应拒绝；正常零有效样本应接受。 |
| CASE-WAIT-EMPTY | P-ARB · G-DISPATCH | CK-ARB CK-WAIT | COV-WAIT | active | 让错误 checker 把 ready 当接受，或将 ready 直接变成发送 valid。全高与单热对照均应检出。 |
| CASE-RSP-INVALID-IDLE | P-RSP · G-RESP | CK-RSP CK-SINKC CK-REFILL | COV-RSP | active | 注入一个伪回填或伪确认 valid 的采样作为 checker 负对照。不能用本场景证明活跃入口漏检查 valid 的缺陷一定可见。 |
| CASE-RETRY-INVALID-IDLE | P-RETRY · G-CREDIT G-PIPE-FEEDBACK | CK-RETRY CK-REPLACE CK-MERGE | COV-RETRY | active | 伪造单槽 query.valid 或伪造 TXREQ/MainPipe valid 时 checker 应拒绝。 |
| CASE-BYPASS-NOOP-IDLE | P-BYPASS · G-DATA-SOURCE | CK-NESTED | COV-BYPASS | active | 伪造地址驱动即产生索引 valid，checker 应拒绝。 |
| CASE-TELEMETRY-IDLE | P-TELEMETRY · G-MONITOR | CK-REFILL CK-MISS CK-TELEMETRY | COV-TELEMETRY | active | 只用 last 计数的错误算法将给出非零性能样本。零活动仍发出 miss 或回填也应被拒绝。 |
| CASE-ALLOC | P-ALLOC · G-ALLOC | CK-ALLOC | COV-ALLOC | deferred | 错兜底 14 或覆盖已有请求应与合法两个空洞/仅 15 空和满表只观察分开。 |
| CASE-ALLOC-CAPACITY | P-ALLOC · G-ALLOC | CK-CAPACITY | COV-ALLOC | deferred | 比较 14→15→16，可检出 A/B 混接或单侧偏一。 |
| CASE-FREE | P-FREE · G-LIFETIME | CK-FREE CK-ENTRY-GUARDS | COV-ALLOC | deferred | 将空槽 willFree 或单个接受当作结束会过早清除；将 guard 当握手会重复结算。 |
| CASE-ARB | P-ARB · G-DISPATCH | CK-ARB CK-TX-FIELDS | COV-ARB | deferred | 同一路两个不同地址或跨路相似低位 ID，能区分串路、重复胜者与错误优先级。 |
| CASE-WAIT | P-ARB · G-DISPATCH G-PROBE | CK-WAIT CK-PROBE-GRANT | COV-WAIT | deferred | 把 valid 当握手会在 ready=0 时错记消费，将空选择报等待也需被拒绝。 |
| CASE-PROBE | P-PROBE · G-PROBE | CK-PROBE | COV-PROBE | deferred | 透明直通、把入槽当公开接受、别名或地址串线应由区别性的任务历史检出。 |
| CASE-PROBE-GRANT | P-PROBE · G-PROBE | CK-PROBE-GRANT | COV-PROBE COV-WAIT | deferred | 每拍按当前地址重新选依赖或在仍有效时提前发出，需由保持与释放轨迹区分。 |
| CASE-RSP | P-RSP · G-RESP | CK-RSP CK-RSP-FIELDS | COV-RSP | deferred | 截成四位、沿后才判断活跃、把 trace 与确认 ID 同一优先链三类错误均需可区分。 |
| CASE-SINKC | P-RSP · G-RESP | CK-SINKC | COV-RSP | deferred | 将索引 15 一概视为命中，或把无效地址传播当 C 接受，均应被拒绝。 |
| CASE-RETRY | P-RETRY · G-CREDIT | CK-RETRY | COV-RETRY | deferred | 把 query 当授权、旁观槽借信用或认为 grant 已经出请求，都会在真实接受账本中暴露。 |
| CASE-REPLACE | P-RETRY · G-PIPE-FEEDBACK | CK-REPLACE | COV-RETRY | deferred | 只数经过的墙上周期、错误地更新非目标槽或把 retry 当成功都须分别检出。 |
| CASE-MERGE | P-RETRY · G-PIPE-FEEDBACK | CK-MERGE | COV-RETRY | deferred | 混淆 global valid 和 per-slot bit 或将目标 opcode 直接截断可能同错，需选择独立合同下可区分字段。 |
| CASE-BYPASS | P-BYPASS · G-DATA-SOURCE | CK-BYPASS | COV-BYPASS | deferred | 同类任务使用不同可追踪来源和索引，可区分默认选 probe 或忽略有数据位。 |
| CASE-NESTED | P-BYPASS · G-DATA-SOURCE | CK-NESTED | COV-BYPASS | deferred | 若把发布索引直接等同写 dirty，或混淆权限操作的合并，会在对应的沿前/沿后对照中暴露。 |
| CASE-RESET | P-RESET · G-RESET | CK-RESET | COV-RESET | deferred | 只清入口保留 probe 槽或仅按 ID 接受旧流，需用区别的任务和恢复历史检出。 |
| CASE-ERROR | P-ERROR · G-ERROR | CK-ERROR | COV-ERROR | deferred | 互换 denied/corrupt、因仅 corrupt 误关三类写使能或错槽更新须分别检出。 |
| CASE-REFILL | P-TELEMETRY · G-MONITOR | CK-REFILL | COV-TELEMETRY | deferred | 把任意 input last 当作成功回填，或把无效 latency 纳入比较，应由切分样本暴露。 |
| CASE-MISS | P-TELEMETRY · G-MONITOR | CK-MISS | COV-TELEMETRY | deferred | 将电平按每拍计为新事件或只看单槽会错报，使用不同退出顺序区分。 |
| CASE-TELEMETRY | P-TELEMETRY · G-MONITOR | CK-TELEMETRY | COV-TELEMETRY | deferred | 错一拍、阈值包不包含 200、错把回填当原始事件等用独立时点与异结果样本区分。 |
| CASE-NORMAL | OPEN-ALLOC-ENV · G-ALLOC | CK-ENV | COV-NORMAL COV-ALLOC | deferred | 若环境只检查叶级输入合法，会漏掉 S1 已放行而 S3 没有空入口的设计错误。 |
| CASE-RSP-ENV | OPEN-RSP-ENV · G-LIFETIME G-RESP G-CREDIT G-PIPE-FEEDBACK G-RESET | CK-OPEN-RSP | COV-NORMAL COV-RSP COV-RETRY | deferred | 先保留两个同物理编码不同 UID 的生产者历史，避免仅从端口等值认领旧反馈。 |
| CASE-PROBE-ENV | OPEN-PROBE-ENV · G-PROBE | CK-OPEN-PROBE | COV-NORMAL COV-PROBE COV-WAIT | deferred | 保持 index valid 改地址与真正释放后复用必须有独立轨迹区分。 |
| CASE-STALL-RESET | OPEN-STALL-RESET · G-DISPATCH G-RESET | CK-OPEN-STALL | COV-WAIT COV-RESET | deferred | 连续 ready 不足以证明已清所有路径，必须逐路逐身份核对。 |
| CASE-BYPASS-PARENT | OPEN-BYPASS-ENV · G-DATA-SOURCE | CK-OPEN-BYPASS | COV-BYPASS | deferred | 用固定相同数据会遮蔽错源，须以不同缓冲指纹和掩码区分。 |
| CASE-ERROR-PARENT | OPEN-ERROR-ENV · G-ERROR | CK-OPEN-ERROR | COV-ERROR | deferred | 比较相同任务条件下健康、仅 denied、仅 corrupt，可识别错误合并或不当静默。 |
| CASE-OBSERVE | OPEN-OBSERVE · G-DISPATCH G-PROBE G-PIPE-FEEDBACK G-ERROR | CK-OPEN-OBSERVE | COV-ARB COV-PROBE COV-WAIT COV-RETRY COV-ERROR | deferred | 公开无 valid 可同时对应无候选或内部等待，需一个同输出异历史的对照证明观察能区分。 |
| CASE-TELEMETRY-ENV | OPEN-TELEMETRY · G-MONITOR | CK-OPEN-TELEMETRY | COV-TELEMETRY | deferred | 比较两个低位相同而历史不同的事件样本，确认消费者合同是否需要区分。 |
| CASE-EXECUTION | OPEN-EXECUTION · G-EVIDENCE | CK-OPEN-EXECUTION | 执行证据 | deferred | 只有节点退出码或覆盖命中会漏掉未比较的场景，须核对逐身份义务。 |
| CASE-OTHER-SLICE | OPEN-EXECUTION · G-EVIDENCE | CK-OPEN-EXECUTION | 执行证据 | out-of-domain | 当前同名接口仅作关联，结论须按实例绑定。 |

## 取样和关闭

优先定向检查有独立意义的有限边界：物理入口 0/7/8/14/15、容量 14/15/16/18、SourceB 0/1/3/4、完整 ID 高位差异、retry 1/2/3 和计时 199/200/201。复用需跨沿，重点取同沿异槽分配和后续同槽新代。协议多结果按同类合法前态改变单项结果，选择健康、错误、重试、等待和真实交付可以区分的历史。对已确认合法的大空间，可在这些定向用例之外按来源约束抽样地址、载荷、旁观入口和 ready 序列，抽样不替代同拍、阈值、复用及复位历史。没有合法域或独立 oracle 的格保留缺口。此处列名仅为测试划分，具体数值规则仍取决于相应合同。

后续场景实现须将稳定 ID 对账到实际 pytest collection、当拍比较及有界完成。每个 active 的对照至少证明选择到正确场景、真实驱动到达、有效性正确且检查实际执行。定向和回归经同轮签名运行后才能写实际判定。对于非空事务，若未取得等待或交付时限，有限观察只提供诊断；报告保留身份及最后可见义务。父级协议和数据处理有对应场景承接。历史 selector 证明只引用已有的 15 位映射摘要，证明原件及父级运行证据待补。九项 OPEN 及其关闭责任见上表 CASE-NORMAL、CASE-RSP-ENV、CASE-PROBE-ENV、CASE-STALL-RESET、CASE-BYPASS-PARENT、CASE-ERROR-PARENT、CASE-OBSERVE、CASE-TELEMETRY-ENV、CASE-EXECUTION。

原生目标为 line 99%、branch 99%、toggle 90%；每个正权重功能 group、point、cross 默认目标为 100%。覆盖沿、有效性、已执行的独立比较与结清按各格记账，等待、空候选、内部入槽与真实交付分别计数。规划、表征和 OPEN 无覆盖豁免。 [覆盖政策](../../../manifest/mshr_ctl.json)

```yaml
kind: verification
dut: mshr_ctl
behavior_matrix:
- scenario: CASE-RESET-QUIET
  outcome: 空闲复位的稳定窗口清空和无流恢复
  status: planned
- scenario: CASE-WAIT-EMPTY
  outcome: 空选择
  status: planned
- scenario: CASE-WAIT-EMPTY
  outcome: ready 独立变化时无交付
  status: planned
- scenario: CASE-RSP-INVALID-IDLE
  outcome: 空历史无效反馈的隔离
  status: planned
- scenario: CASE-RETRY-INVALID-IDLE
  outcome: 空历史无信用查询或任务
  status: planned
- scenario: CASE-BYPASS-NOOP-IDLE
  outcome: 空历史无操作无索引通知
  status: planned
- scenario: CASE-TELEMETRY-IDLE
  outcome: 无有效事件与空集合
  status: planned
- scenario: CASE-ALLOC
  outcome: 合法空洞与唯一写入
  status: gap
  reason: 缺独立 selector 次序和合法请求/目录/待办编码，补匹配的 producer 轨迹和候选独立判据。
- scenario: CASE-ALLOC
  outcome: 仅 15 空和满表的区别
  status: gap
  reason: 指针 15 复用两类前态，补合法满表及空槽 15 轨迹，满表强送无功能信用。
- scenario: CASE-ALLOC
  outcome: 同沿异槽写入
  status: gap
  reason: 缺 c 沿真正结清及沿前可用槽合同，联合 CASE-FREE 逐 UID 验证。
- scenario: CASE-ALLOC-CAPACITY
  outcome: A/B 预警阈值两侧
  status: gap
  reason: 确认独立阈值政策、S2/S3 两类状态的消费沿及代表组可达历史。仅有叶级合成组合或静态摘要时保留 gap。
- scenario: CASE-ALLOC-CAPACITY
  outcome: 同合计异来源与合计 18
  status: gap
  reason: 确认独立阈值政策、S2/S3 两类状态的消费沿及代表组可达历史。仅有叶级合成组合或静态摘要时保留 gap。
- scenario: CASE-ALLOC-CAPACITY
  outcome: 非分配与真实写入分账
  status: gap
  reason: 确认独立阈值政策、S2/S3 两类状态的消费沿及代表组可达历史。仅有叶级合成组合或静态摘要时保留 gap。
- scenario: CASE-FREE
  outcome: 未收齐与真正结清
  status: gap
  reason: 补入口结束条件、MainPipe guard/迟滞解释及跨代协议归属。由两个具体不同阶段的有效快照与早回收/晚回执对照关闭。
- scenario: CASE-FREE
  outcome: 同沿回收异槽分配
  status: gap
  reason: 补入口结束条件、MainPipe guard/迟滞解释及跨代协议归属。由两个具体不同阶段的有效快照与早回收/晚回执对照关闭。
- scenario: CASE-FREE
  outcome: 后续新代复用
  status: gap
  reason: 补入口结束条件、MainPipe guard/迟滞解释及跨代协议归属。由两个具体不同阶段的有效快照与早回收/晚回执对照关闭。
- scenario: CASE-FREE
  outcome: release 等待/回执与有效快照
  status: gap
  reason: 补入口结束条件、MainPipe guard/迟滞解释及跨代协议归属。由两个具体不同阶段的有效快照与早回收/晚回执对照关闭。
- scenario: CASE-ARB
  outcome: 单候选逐路交付
  status: gap
  reason: 取得四路字段与调度消费合同、允许的候选集及只读授权。未确认固定胜者顺序和公平界前，不将静态轮询复刻作 oracle。
- scenario: CASE-ARB
  outcome: 同组/跨组竞争与候选变化
  status: gap
  reason: 取得四路字段与调度消费合同、允许的候选集及只读授权。未确认固定胜者顺序和公平界前，不将静态轮询复刻作 oracle。
- scenario: CASE-ARB
  outcome: 异路同沿接受和任务字段
  status: gap
  reason: 取得四路字段与调度消费合同、允许的候选集及只读授权。未确认固定胜者顺序和公平界前，不将静态轮询复刻作 oracle。
- scenario: CASE-WAIT
  outcome: 固定和变化候选下的公开背压
  status: gap
  reason: 对端提供保持与恢复约束，补可区分真实候选和 SourceB 阻塞的观察。仅有空历史的 CASE-WAIT-EMPTY 已规划独立检查。
- scenario: CASE-WAIT
  outcome: 内部冲突/满槽等待
  status: gap
  reason: 对端提供保持与恢复约束，补可区分真实候选和 SourceB 阻塞的观察。仅有空历史的 CASE-WAIT-EMPTY 已规划独立检查。
- scenario: CASE-WAIT
  outcome: 恢复后的实际接受
  status: gap
  reason: 对端提供保持与恢复约束，补可区分真实候选和 SourceB 阻塞的观察。仅有空历史的 CASE-WAIT-EMPTY 已规划独立检查。
- scenario: CASE-PROBE
  outcome: 空/低占用、3 槽与满 4 槽
  status: gap
  reason: 缺合法入槽前态及只读槽位观察。
- scenario: CASE-PROBE
  outcome: 满槽出而未同沿入与异槽双事件
  status: gap
  reason: 缺满槽互斥约束和异槽实际绑定。
- scenario: CASE-PROBE
  outcome: 公开编码和随后 SinkC 结清
  status: gap
  reason: 缺 TL 解码和 C 返回归属合同，补公开出槽至匹配 C 的轨迹。
- scenario: CASE-PROBE-GRANT
  outcome: 无冲突与单匹配索引边界
  status: gap
  reason: GrantBuffer 和 TL 补地址唯一性、改址/复用合法性、清低边界及对端进度，环境补槽内等待绑定。
- scenario: CASE-PROBE-GRANT
  outcome: 保持索引与采到低后解阻
  status: gap
  reason: GrantBuffer 和 TL 补地址唯一性、改址/复用合法性、清低边界及对端进度，环境补槽内等待绑定。
- scenario: CASE-PROBE-GRANT
  outcome: 多匹配/复用的父级合法性
  status: gap
  reason: GrantBuffer 和 TL 补地址唯一性、改址/复用合法性、清低边界及对端进度，环境补槽内等待绑定。
- scenario: CASE-RSP
  outcome: 完整 ID 单目标消费
  status: gap
  reason: 缺完整 ID 映射、合法拍序及端到端身份消费合同。
- scenario: CASE-RSP
  outcome: 高位异号/空槽/同沿分配诊断
  status: gap
  reason: 空槽有效响应与高位异常的合法性由父级裁定，同沿分配必须保留沿前空快照。
- scenario: CASE-RSP
  outcome: 异槽与同槽并发及字段来源
  status: gap
  reason: 补同 ID/异 ID 并发和分别取 trace/确认事务号的独立资格与来源。
- scenario: CASE-RSP
  outcome: 正常与错误响应的归属
  status: gap
  reason: 适用错误反馈、未清偿后续任务和拒绝终态需 CHI/TL 和 MainPipe 的协议矩阵。
- scenario: CASE-SINKC
  outcome: 请求 tag 与目录 tag 合法匹配
  status: gap
  reason: 取得该基线 SinkC 单目标、替换/请求 tag 选择、末拍及 release 消费有效门控；多目标/早到只能在合同裁定后升级。
- scenario: CASE-SINKC
  outcome: 无匹配与无 valid 的组合索引
  status: gap
  reason: 取得该基线 SinkC 单目标、替换/请求 tag 选择、末拍及 release 消费有效门控；多目标/早到只能在合同裁定后升级。
- scenario: CASE-SINKC
  outcome: 多匹配或重复的合法性
  status: gap
  reason: 取得该基线 SinkC 单目标、替换/请求 tag 选择、末拍及 release 消费有效门控；多目标/早到只能在合同裁定后升级。
- scenario: CASE-RETRY
  outcome: 仅 Ack 和缺授权等待
  status: gap
  reason: 补 CHI 信用类别、目标标识、重复授权/同沿许可及进度界。错信用和空槽授权维持环境诊断，不能按 RTL 推断接口拒收。
- scenario: CASE-RETRY
  outcome: 延后授权重发与背压
  status: gap
  reason: 补 CHI 信用类别、目标标识、重复授权/同沿许可及进度界。错信用和空槽授权维持环境诊断，不能按 RTL 推断接口拒收。
- scenario: CASE-RETRY
  outcome: 同沿 Ack/grant 合法性
  status: gap
  reason: 补 CHI 信用类别、目标标识、重复授权/同沿许可及进度界。错信用和空槽授权维持环境诊断，不能按 RTL 推断接口拒收。
- scenario: CASE-REPLACE
  outcome: 非 retry 的成功投影
  status: gap
  reason: 由 MainPipe 确认 retry 的字段更新、重试次数/计时单位、哪些沿计入和恢复准入。验证环境补可区分计数绑定。
- scenario: CASE-REPLACE
  outcome: retry 1/2/3 和退避边界
  status: gap
  reason: 由 MainPipe 确认 retry 的字段更新、重试次数/计时单位、哪些沿计入和恢复准入。验证环境补可区分计数绑定。
- scenario: CASE-REPLACE
  outcome: 等待与 MainPipe 阻塞
  status: gap
  reason: 由 MainPipe 确认 retry 的字段更新、重试次数/计时单位、哪些沿计入和恢复准入。验证环境补可区分计数绑定。
- scenario: CASE-MERGE
  outcome: 零/单 bit 和无 valid
  status: gap
  reason: 补合并生产者的目标资格和 MainPipe 消费/编码条款。候选多目标、分配同沿、给空入口仅按相应证据处置。
- scenario: CASE-MERGE
  outcome: 多 bit、分配同沿的合法性
  status: gap
  reason: 补合并生产者的目标资格和 MainPipe 消费/编码条款。候选多目标、分配同沿、给空入口仅按相应证据处置。
- scenario: CASE-MERGE
  outcome: 更新与消费的 opcode 投影
  status: gap
  reason: 补合并生产者的目标资格和 MainPipe 消费/编码条款。候选多目标、分配同沿、给空入口仅按相应证据处置。
- scenario: CASE-BYPASS
  outcome: 未命中/命中无数据/命中有数据
  status: gap
  reason: 补独立数据源优先级与任务类型合法域。完成配对后才进入功能比较，父级实际访问保留独立缺口。
- scenario: CASE-BYPASS
  outcome: 任务类别、错误与来源交叉
  status: gap
  reason: 补独立数据源优先级与任务类型合法域。完成配对后才进入功能比较，父级实际访问保留独立缺口。
- scenario: CASE-NESTED
  outcome: 无操作、异址、同址的单独操作
  status: gap
  reason: 取得父级嵌套操作语义、优先级、与替换同沿的组合约束，必要时补消费者绑定。
- scenario: CASE-NESTED
  outcome: 置 dirty 与清 dirty 的区分
  status: gap
  reason: 取得父级嵌套操作语义、优先级、与替换同沿的组合约束，必要时补消费者绑定。
- scenario: CASE-NESTED
  outcome: 权限到 B/N、toClean 与同沿争用
  status: gap
  reason: 取得父级嵌套操作语义、优先级、与替换同沿的组合约束，必要时补消费者绑定。
- scenario: CASE-RESET
  outcome: 在途入口与已排队 probe
  status: gap
  reason: 复位控制和 CHI/TL/MainPipe 补合法停发、复位持有/释放、旧流隔离和取消终态；需真实排队/在途前态及对应观察。
- scenario: CASE-RESET
  outcome: 实时状态与复位时序
  status: gap
  reason: 复位控制和 CHI/TL/MainPipe 补合法停发、复位持有/释放、旧流隔离和取消终态；需真实排队/在途前态及对应观察。
- scenario: CASE-RESET
  outcome: 首个合法新任务和旧义务终态
  status: gap
  reason: 复位控制和 CHI/TL/MainPipe 补合法停发、复位持有/释放、旧流隔离和取消终态；需真实排队/在途前态及对应观察。
- scenario: CASE-ERROR
  outcome: 同类健康与目录两类单错
  status: gap
  reason: 协议及 MainPipe 确认编码、优先级、错误位正交性和消费者写使能；补本地判断绑点或可区分的间接对照及父级处置。
- scenario: CASE-ERROR
  outcome: CHI/SinkC denied 与 corrupt
  status: gap
  reason: 协议及 MainPipe 确认编码、优先级、错误位正交性和消费者写使能；补本地判断绑点或可区分的间接对照及父级处置。
- scenario: CASE-ERROR
  outcome: 合法错误并发和任务写控制
  status: gap
  reason: 协议及 MainPipe 确认编码、优先级、错误位正交性和消费者写使能；补本地判断绑点或可区分的间接对照及父级处置。
- scenario: CASE-REFILL
  outcome: 独立首末拍与完成通知
  status: gap
  reason: 由 CHI 和 MainPipe 确认拍序、延迟单位与截取语义，并提供消费者观察。
- scenario: CASE-REFILL
  outcome: 错误 ID 或仅 raw last 的区分
  status: gap
  reason: 由 CHI 和 MainPipe 确认拍序、延迟单位与截取语义，并提供消费者观察。
- scenario: CASE-REFILL
  outcome: 延迟宽度与可达回绕
  status: gap
  reason: 由 CHI 和 MainPipe 确认拍序、延迟单位与截取语义，并提供消费者观察。
- scenario: CASE-MISS
  outcome: 源类别加入/退出
  status: gap
  reason: 父级监视器确认分类口径及消费时点，取得相应合法请求类别。
- scenario: CASE-MISS
  outcome: 两个活动身份仅一者退出
  status: gap
  reason: 父级监视器确认分类口径及消费时点，取得相应合法请求类别。
- scenario: CASE-TELEMETRY
  outcome: 原始反馈 last 与真实消费
  status: gap
  reason: 原始 last 与真正完成消费须有各自独立资格。
- scenario: CASE-TELEMETRY
  outcome: 199/200/201 与计时回绕
  status: gap
  reason: 时间单位、严格阈值与回绕由消费方确认。
- scenario: CASE-TELEMETRY
  outcome: 可达并发数和输出裁剪
  status: gap
  reason: 补可达并发历史和 6 位端口实际有效宽度/溢出定义。
- scenario: CASE-NORMAL
  outcome: 父级资源保证和 15/16 边界
  status: gap
  reason: ReqArb/MainPipe 提供 S1→S3 准入/预留和 C 路语义、合法目录/状态域、两支父级原件及阈值两侧动态轨迹或证明。
- scenario: CASE-NORMAL
  outcome: 非分配、C 路、复位和后续复用
  status: gap
  reason: ReqArb/MainPipe 提供 S1→S3 准入/预留和 C 路语义、合法目录/状态域、两支父级原件及阈值两侧动态轨迹或证明。
- scenario: CASE-RSP-ENV
  outcome: 合法 opcode/拍序与输入映射
  status: gap
  reason: 取得本基线适配合同与可审计生产者轨迹，补响应拍序、并发、失效拒收、替换/合并/信用限制及 SinkC 唯一性。
- scenario: CASE-RSP-ENV
  outcome: 迟到/重复/并发和跨代隔离
  status: gap
  reason: 取得本基线适配合同与可审计生产者轨迹，补响应拍序、并发、失效拒收、替换/合并/信用限制及 SinkC 唯一性。
- scenario: CASE-RSP-ENV
  outcome: 地址重叠与反馈归属
  status: gap
  reason: 取得本基线适配合同与可审计生产者轨迹，补响应拍序、并发、失效拒收、替换/合并/信用限制及 SinkC 唯一性。
- scenario: CASE-PROBE-ENV
  outcome: grant 唯一性和索引复用
  status: gap
  reason: 取得 GrantBuffer 规则及 TL 输出字段合同、合法历史和内部观察。禁止把重复匹配诊断归为正常失败。
- scenario: CASE-PROBE-ENV
  outcome: 对端地址/alias 解码与实际 C
  status: gap
  reason: 取得 GrantBuffer 规则及 TL 输出字段合同、合法历史和内部观察。禁止把重复匹配诊断归为正常失败。
- scenario: CASE-STALL-RESET
  outcome: 背压稳定与有界进度
  status: gap
  reason: 需各对端和复位负责人明确稳定/公平界、恢复许可及旧响应隔离，并核对反压前后入口/公开交付与父级处置。
- scenario: CASE-STALL-RESET
  outcome: 复位取消与旧流隔离
  status: gap
  reason: 需各对端和复位负责人明确稳定/公平界、恢复许可及旧响应隔离，并核对反压前后入口/公开交付与父级处置。
- scenario: CASE-BYPASS-PARENT
  outcome: 父级数据来源和最终读写
  status: gap
  reason: MainPipe 与缓冲/阵列负责人提供独立数据选择和并发合同及真实父级观察轨迹。
- scenario: CASE-BYPASS-PARENT
  outcome: 同沿冲突及掩码
  status: gap
  reason: MainPipe 与缓冲/阵列负责人提供独立数据选择和并发合同及真实父级观察轨迹。
- scenario: CASE-ERROR-PARENT
  outcome: 协议错误组合和映射
  status: gap
  reason: CHI/TL 与 MainPipe 负责人交付映射和合法组合条款，附父级实际写入及处置轨迹。
- scenario: CASE-ERROR-PARENT
  outcome: 父级阵列禁止写与最终处置
  status: gap
  reason: CHI/TL 与 MainPipe 负责人交付映射和合法组合条款，附父级实际写入及处置轨迹。
- scenario: CASE-OBSERVE
  outcome: 候选和组内授权
  status: gap
  reason: 环境负责人提供经审阅只读绑定或父级监视，并保留非侵入性、自检及相位证据。
- scenario: CASE-OBSERVE
  outcome: SourceB 双接受与等待
  status: gap
  reason: 环境负责人提供经审阅只读绑定或父级监视，并保留非侵入性、自检及相位证据。
- scenario: CASE-OBSERVE
  outcome: 退避和本地标签错误
  status: gap
  reason: 环境负责人提供经审阅只读绑定或父级监视，并保留非侵入性、自检及相位证据。
- scenario: CASE-TELEMETRY-ENV
  outcome: 性能/回填时间与裁剪口径
  status: gap
  reason: 消费方给出口径、截取判定、源身份和并发可达证据，补阈值两侧、回绕和真实消费轨迹。
- scenario: CASE-TELEMETRY-ENV
  outcome: 合法并发和父级消费
  status: gap
  reason: 消费方给出口径、截取判定、源身份和并发可达证据，补阈值两侧、回绕和真实消费轨迹。
- scenario: CASE-EXECUTION
  outcome: 当前构建和冒烟
  status: gap
  reason: 验证负责人完成真实环境、构建、回归、证据及覆盖复核。缺父级、独立规格、观测或断言证据继续开放。
- scenario: CASE-EXECUTION
  outcome: 功能、覆盖与适用断言/证明
  status: gap
  reason: 验证负责人完成真实环境、构建、回归、证据及覆盖复核。缺父级、独立规格、观测或断言证据继续开放。
- scenario: CASE-EXECUTION
  outcome: 保留原判及签核残余
  status: gap
  reason: 验证负责人完成真实环境、构建、回归、证据及覆盖复核。缺父级、独立规格、观测或断言证据继续开放。
- scenario: CASE-OTHER-SLICE
  outcome: 独立 MSHRCtl_1 执行
  status: out-of-domain
  reason: 当前受管 top 为 MSHRCtl，不执行 MSHRCtl_1；其父级容量证据仍由 CASE-NORMAL 承接。
- scenario: CASE-WAIT-EMPTY
  outcome: 无候选时真实挂起或恢复交付
  status: na
  reason: 无前置待偿任务，真实挂起及恢复单列 CASE-WAIT，空选择只计零候选。
- scenario: CASE-BYPASS-NOOP-IDLE
  outcome: 无操作历史的阵列数据比较
  status: na
  reason: 无嵌套操作或缓冲交易，不存在待比较数据；有操作的叶级和父级残余见 CASE-NESTED 与 CASE-BYPASS-PARENT。
scenarios:
- id: CASE-RESET-QUIET
  requirement: P-RESET
  status: active
  stimulus: 采用正文的 Q 空历史与采样约定。 复位控制器在 clock 低且各生产者停发时断言 reset，高电平保持两次上升沿，再在低电平阶段解除。MainPipe、CHI TX、probe 接收端在本对照均给 ready=1。
  expected: 首次时钟沿之前的复位稳定窗及每个沿后，16 个 io_msInfo_<i>_valid 为 0，四个公开发送 valid 为 0。解除后的无流量窗口仍无入口、无任务和无实际交付。
  oracle: 独立空账本。初始化后的端口若允许凭空表示一个活跃入口或待接收任务，消费者将收到从未分配的身份。使用输入复位和停发历史构造空账本，具体默认 payload、alloc 指针、仲裁偏好与在途取消协议不进入判据。
  completion: 观察断言后的首沿前窗、复位两沿及释放后连续四个完整沿前/沿后样本。逐槽比较有效位，逐路确认零有效及零握手，空账本收尾。漏复位导致仍宣称有效的实现可见；在途残留另由 CASE-RESET 判定。
- id: CASE-WAIT-EMPTY
  requirement: P-ARB
  status: active
  stimulus: 采用正文的 Q 空历史与采样约定。 释放复位后，CHI TXREQ、TXRSP、MainPipe、probe 四路依次驱动各自 ready 为 0000、1111、1000、0100、0010、0001。MainPipe
    分配与所有产生任务的反馈继续无效。
  expected: 沿前四个 io_toTXREQ_valid、io_toTXRSP_valid、io_mshrTask_valid、io_toSourceB_valid 均为 0，沿后保持零。消费计数始终为零；空选择具备独立的无候选前态。只有
    valid=1 且 ready=0 才可能记公开等待。
  oracle: ready 表示消费者许可。无已提交工作，消费者许可不可创建任务。所有预期来自初始空账本及代驱输入历史。
  completion: 六个 ready 组合逐拍在同一批样本中全路比较。另采两个 ready 全高的上升沿及沿后，确认无伪交付或未偿身份。真实候选的等待、稳定及恢复另见 CASE-WAIT。
- id: CASE-RSP-INVALID-IDLE
  requirement: P-RSP
  status: active
  stimulus: 采用正文的 Q 空历史与采样约定。 CHI 接收端驱动 io_resps_rxrsp_* 与 io_resps_rxdat_* 的无效载荷。保持各 valid=0，分别改变 8 位 mshrId、7 位 chiOpcode
    和 12 位 dbID，RXDAT 另切 last，SinkC 分别改变无效 set/tag 与 last。每类单独激励后做一组同沿组合。
  expected: MainPipe 见全部入口 valid 保持为 0。io_dataRefill_valid 沿前为 0，沿后无新增有效；CHI TXRSP 的 valid 为 0，ready=1 时也无确认接受。io_releaseBufWriteId
    是无独立 valid 的组合索引，屏蔽其值。
  oracle: 因果与 valid 资格。三名生产者均未发送有效通知且无已发请求，故无可清偿回填或确认义务。无效值不解释为某个合法、错误或重试 opcode。
  completion: 每类使用全零与合法位宽内可区分的非零载荷各一拍，同沿组合一拍，再观察四拍安静样本，沿前/沿后比较并确认零回填、零确认、零活动身份。完整 ID 的有效路由待 CASE-RSP。
- id: CASE-RETRY-INVALID-IDLE
  requirement: P-RETRY
  status: active
  stimulus: 采用正文的 Q 空历史与采样约定。 CHI RXRSP 保持 valid=0，交替驱动 opcode=0x3 和其它位模式、有区分的 srcID/pCrdType；信用管理将全部 io_pCrd_<i>_grant 置
    0。MainPipe 替换 valid 与合并 valid 都为 0，分别变化 io_replResp_bits_retry/mshrId 和 io_aMergeTask_bits_idOH/载荷，再同沿组合。
  expected: 信用管理在沿前及沿后见全部 io_pCrd_<i>_query_valid=0，CHI TXREQ 与 MainPipe 均无出任务、无交付。无效 query/任务载荷不比较。
  oracle: 查询、替换及合并的有效动作必须有归属的真实输入，无已发身份、无授权、无有效反馈的历史导出零义务。使用 0x3 作为无效载荷扰动，与协议合法编码无关。
  completion: 逐输入族比较安静基线与单族扰动，组合一拍后再监视四拍。逐槽 query 与两路公开交付对账为零；等待、授权、重发和活跃入口的反馈效果保持缺口。
- id: CASE-BYPASS-NOOP-IDLE
  requirement: P-BYPASS
  status: active
  stimulus: 采用正文的 Q 空历史与采样约定。 父级在 io_nestedwb_set/tag 驱动两组不同地址，全部 c_set_dirty、c_set_tip、b_inv_dirty、b_toB、b_toN、b_toClean
    保持 0；MainPipe 分配 valid 保持 0。
  expected: 缓冲控制端在沿前及沿后见 io_nestedwbDataId_valid=0。入口保持无效，MainPipe 亦无任务。无效索引载荷不比较。
  oracle: 嵌套通路没有总 valid。无任何操作位时仅地址变化不表达动作，且空账本无目标身份。由输入表达的无操作语义推出无索引通知。
  completion: 在两组地址各采一次完整沿前/沿后样本，再留一拍无操作排空观察窗口。对账零索引通知和零 MainPipe 交付；活动入口的元数据不变性与父级读写仍待 CASE-NESTED 和 OPEN-BYPASS-ENV。
- id: CASE-TELEMETRY-IDLE
  requirement: P-TELEMETRY
  status: active
  stimulus: 采用正文的 Q 空历史与采样约定。 CHI RXDAT 保持 io_resps_rxdat_valid=0 且单独令 io_resps_rxdat_respInfo_last=1 一个沿，另作 last=0 基准。MainPipe
    不分配，事务监视器的活动集合为空。
  expected: MainPipe 见 io_dataRefill_valid=0，父级观测端见 io_l2Miss=0；连续两个已知安静事件采样沿后，基线及扰动窗口的 io_perf_0_value、io_perf_1_value、io_perf_3_value
    均为 0，latency 无效时屏蔽。
  oracle: 零事件守恒。空活动集合无活动 miss 或回收贡献，无效 RXDAT 的 last 不形成事件。在两次已知安静采样前不要求性能输出复位值。非零事件、准确时延、源分类和阈值仍待独立合同。
  completion: 在两次已知安静事件采样后取得基线，再观察包含 last 扰动及其后四个上升沿的窗口。比较每沿的回填、miss 与已初始化的性能采样，逐事件对账无贡献。四拍是测试观察窗。
- id: CASE-ALLOC
  requirement: P-ALLOC
  status: deferred
  stimulus: MainPipe 用 io_fromMainPipe_mshr_alloc_s3_valid 与 bits_task/dirResult/state 建立不同 set/tag 和待办的事务。先用合法历史建立空表、多个空洞、仅
    15 空及满表。满表保持分配 valid=0。对照索引 0/7/8/14/15，另与回收入口形成隔槽同沿分配。
  expected: 沿前分别记录 io_toMainPipe_mshr_alloc_ptr、16 个 io_msInfo_<i>_valid 和 S3 valid；无 ready，沿后核对唯一写入的有效槽及地址/初始字段。仅 15 空与满表的相同候选指针无法证明相同写入。满表强送或与
    15 回收重叠仅作隔离表征。
  oracle: 真实生产者的初始任务和输入身份账本可给目标写入内容。槽次序与 one-hot 仍需独立 selector 合同或完整证明原件。历史 Yosys 摘要范围仅为 15 位已定义输入的组合映射。
  completion: 每个有效分配以 c 沿登记新代际并在 c 沿后核对唯一占用变化，生命周期移交 CASE-FREE；满表观测取沿前快照，无分配义务。
  reason: ReqArb/MainPipe 补独立命令、目录和待办合法域，设计端确认 selector 规则并提供证明原件或独立预期；补可区分输入的一槽/两孔对照。
- id: CASE-ALLOC-CAPACITY
  requirement: P-ALLOC
  status: deferred
  stimulus: ReqArb/MainPipe 分别驱动 io_pipeStatusVec_0_valid 与 io_pipeStatusVec_1_valid，保留 c 沿前 0/14/15/16 个有效入口的历史。定向还原 14/15/16/18、等合计异构成、S3
    计入但未分配及 S3 计入且分配。
  expected: ReqArb 在 S1 消费 io_toReqArb_blockA_s1/blockB_s1。沿前比较组合预警，沿后用新占用重采；S3 valid 是另一个事件，预警电平不直接门控叶级分配。C 通路无相应叶级输出。
  oracle: 计数成分可由合法输入与已建账历史独立计数。15/16 阈值和两类定额需要 ReqArb 准入合同。静态表达上限 18 仅为叶级表征范围。
  completion: 每个计数组合在稳定窗比较两条电平并独立记录本沿是否发生 S3 写入。父级 S1 身份到达 S3 的保证由 CASE-NORMAL 接续。
  reason: 确认独立阈值政策、S2/S3 两类状态的消费沿及代表组可达历史。仅有叶级合成组合或静态摘要时保留 gap。
- id: CASE-FREE
  requirement: P-FREE
  status: deferred
  stimulus: MainPipe 分配明确的 A、C 身份，B 保持沿前空闲。按合法发送与 SinkC/CHI 等回执链在 A 构造待发 release、已接受待回执、已回执仍待其他义务及结清四段。C 保持独立未结清。A 回收沿 MainPipe
    S3 分配 B，后续才尝试复用 A。
  expected: 按各路 valid/ready 实际接受 release 任务，反馈按各自 valid 独立记录；沿前只在 io_msInfo_<i>_valid 有效时读 willFree、reqTimer 和 needRelease/blockRefill/s_release/w_releaseack/replaceData/releaseToClean。围绕实际派发与回执沿连续看至少前两拍快照，沿后分别跟踪
    A/B/C。
  oracle: 从已确认任务义务、实际接受和预期回执构建每代际待发/待回账本。willFree 仅参与实测，不能用实际 willFree 生成期望回收。计时、阻塞窗口与 guard 类别须由 MainPipe 独立确认。
  completion: 回收必须在独立义务全部结清且按确认的界限后检查，逐身份确认 A 在回收沿后失效，B 新建立、C 未被误清。后续复用创建 A 的新代际，保留旧流量隔离 OPEN；未获界限前不规定 DUT 回收超时。
  reason: 补入口结束条件、MainPipe guard/迟滞解释及跨代协议归属。由两个具体不同阶段的有效快照与早回收/晚回执对照关闭。
- id: CASE-ARB
  requirement: P-ARB
  status: deferred
  stimulus: 真实入口待发历史产生各路单候选、同组两候选与 7/8 跨组。CHI TXREQ/TXRSP、MainPipe、probe 消费者独立给 ready；SourceB 入槽 ready 来源于内部空槽。定向增加/撤走候选及两个公开路同沿接受。
  expected: 同一沿前冻结四公开通道的 valid/ready 与有效 payload，再在 c 沿分别登记交付。分别核 io_toTXREQ_bits_txnID/addr、io_toTXRSP_bits_tgtID/txnID/traceTag、io_mshrTask_bits_mshrId/任务字段，probe
    对照 CASE-PROBE。沿后读每路推进与适用入口历史。
  oracle: 独立输入候选账本判定任务属于该路且同一义务至多交付一次。TXREQ 的 12 位事务号及 TXRSP 的 11 位目标/12 位 DBID 各来自不同已确认身份映射。固定字段、组内与组间胜者次序仍待合同，内部选择需补观察。
  completion: 持续 ready 的限定历史按对端确认的进度界逐路清偿每个任务。实际接受带身份，按不同路义务分别结账；SourceB 实际入槽单列，超时保留待偿身份及最近一次候选/ready 证据。
  reason: 取得四路字段与调度消费合同、允许的候选集及只读授权。未确认固定胜者顺序和公平界前，不将静态轮询复刻作 oracle。
- id: CASE-WAIT
  requirement: P-ARB
  status: deferred
  stimulus: 使某一路有独立历史已证明的真实候选，CHI、MainPipe 或 probe 消费者延迟 ready，多拍保持或按合同引入候选变化；另让旁路保持 ready。GrantBuffer 按 CASE-PROBE-GRANT
    构造冲突，SourceB 按 CASE-PROBE 满槽。
  expected: 公开沿前单独采 valid&&!ready、零候选与 valid&&ready；内部冲突和满槽采用绑定或可区分的独立队列历史。沿后核无未接受任务被误清，解阻后的实际交付另记。
  oracle: 握手只在 valid 与 ready 同真沿消费。稳定时长、候选存续与最大等待来自对端合同；其它路非受阻义务由独立历史确认。
  completion: 在已确认等待期内逐沿比较零本路消费及旁路交付；恢复后按合法进度界逐身份完成，保留内部入槽、公开接受与 C 回执的区别。
  reason: 对端提供保持与恢复约束，补可区分真实候选和 SourceB 阻塞的观察。仅有空历史的 CASE-WAIT-EMPTY 已规划独立检查。
- id: CASE-PROBE
  requirement: P-PROBE
  status: deferred
  stimulus: 从合资格的入口任务建立 SourceB 0/1/3/4 槽历史，probe 接收端以 io_toSourceB_ready 反压，逐任务用不同 set/tag/alias 编码。定向安排满槽出槽、部分占用异槽同沿入出和随后可归属的
    SinkC。
  expected: 沿前记录内部入槽授权和 io_toSourceB_valid/ready；公开接受时采 3 位 opcode、2 位 param、48 位 address、256 位 data。沿后看槽状态。地址和 data[2:1]
    的 alias 投影须由消费者确认。外部 probe 接受后再等对应 io_resps_sinkC_* 有效反馈。
  oracle: 输入任务账本和 GrantBuffer/TL 对端普适编码及生命周期条款可定义候选、各阶段身份。入槽最低空槽、满槽同沿互斥和最早 c+1 发送目前仅候选。
  completion: 逐笔用内部入槽、外部接受、后续合法 C 消费三本账清偿。等待窗口内禁止提前/重复公开接受，界限须对端合同；无只读内部采样时同沿入出仍未证明。
  reason: 补 GrantBuffer/TL 合同和 SourceB 状态的只读绑定。用 3 槽与 4 槽、同沿出槽与下沿新入对照关闭相应格。
- id: CASE-PROBE-GRANT
  requirement: P-PROBE
  status: deferred
  stimulus: GrantBuffer 在 io_grantStatus_<i>_valid/set/tag 构造无匹配与单匹配 0/15，保持已记录索引 valid 若干拍再清低。保持 valid 改地址、重复地址与索引早复用只在相应独立合同允许时进入功能样本，否则归隔离表征。
  expected: c 沿前记录入口待入、grant 身份及 probe ready，c 沿后用经审阅的绑定核对槽保存的等待依赖。随后记录清低的采样沿、解阻状态和实际 io_toSourceB_valid&&ready 接受；同沿新增 grant
    与已绑定索引分开。
  oracle: 对照 GrantBuffer 的独立唯一性、活跃期、索引复用与 probe 对端进度规则。读取内部 index 仅用于 actual，expected 的 grant 目标由独立已接收 grant 账本建立。
  completion: 分别结清入槽、依赖解除、公开接受、SinkC 消费。直到确认公平界前，用有限诊断窗口保留未送身份与最近依赖状态。
  reason: GrantBuffer 和 TL 补地址唯一性、改址/复用合法性、清低边界及对端进度，环境补槽内等待绑定。
- id: CASE-RSP
  requirement: P-RSP
  status: deferred
  stimulus: 以两个可区分的活动入口及各自已接受的正确任务建历史。CHI 在 io_resps_rxrsp_* / io_resps_rxdat_* 送 valid、8 位 mshrId、7 位 opcode 和独立 srcID/homeNID、dbID、traceTag。比较
    0/15、完整 ID 与同低四位高位非零、空槽、空槽同沿分配及合法异槽/同槽并发。
  expected: 反馈无 ready。沿前记录资格、ID、首拍/拍序与在途账本，沿后观察目标 io_msInfo_<i>_bits_*、旁观入口无误写。对确有确认义务的交易，在 io_toTXRSP 真接受分别比较 11 位 tgtID、12
    位 txnID 和 traceTag。RXRSP、RXDAT 的读确认字段资格与 trace 路径分别核对，写确认按自身资格。
  oracle: 用 CHI 独立译码、父级 ID 变换和相应输入响应历史生成读/写确认与副作用。不得由 actual 的 txnID 或有效槽反推合法身份；高位不同与空槽有效驱动的合法性分项评审。
  completion: 匹配反馈在 c 沿只冲销同一代际的一项拍义务，确认在后续实际接受沿单独结算；同沿竞争如独立合同允许则按确认界限等到对应有效快照/通知并结清。异常样本按合同明确拒收或其他终态。
  reason: 由 CHI 适配层确认完整 ID 投影、并发、trace 与读/写确认优先以及拍序；提供两个不同数据源都可辨的对照。
- id: CASE-SINKC
  requirement: P-RSP
  status: deferred
  stimulus: SinkC 只在前序 probe 已公开交付且仍需 C 响应时形成合法反馈。用 io_resps_sinkC_valid/set/tag/respInfo_* 区分请求 tag、替换目录 tag、单目标及不同地址，另取地址匹配但
    valid=0。多匹配和旧反馈单独审查合法性。
  expected: 沿前读取等待历史、10 位 set、30 位 tag 和 io_releaseBufWriteId。release 索引无独立 valid，可能在输入无效时组合变化且 15 可为兜底；该电平不计消费。沿后在受影响的 io_msInfo
    快照和后续真实任务中核对各入口副作用。
  oracle: 由 SinkC 消费协议和父级 release buffer 的地址/资格合同定义目标。按输入地址与等待身份配对，叶级静态优先级只用来确定诊断比较位置。
  completion: 有效 C 的实际采样只清偿其对应回执或拍义务，适用后续任务仍按握手结清。无 valid/无目标的合法对照检查无副作用；待回事项必须通过独立界限收尾。
  reason: 取得该基线 SinkC 单目标、替换/请求 tag 选择、末拍及 release 消费有效门控；多目标/早到只能在合同裁定后升级。
- id: CASE-RETRY
  requirement: P-RETRY
  status: deferred
  stimulus: CHI TXREQ 先真实接受原发任务。CHI RX 在 io_resps_rxrsp_* 送匹配 RetryAck（候选 opcode 0x3），信用管理在 io_pCrd_<i>_grant 延迟授权；以另入口不同信用为旁观，另做合同允许的
    Ack/grant 同沿与重发背压。
  expected: 沿前读 16 路 query.valid/srcID/pCrdType 和各自 grant 电平。采样沿分别记 Ack 与授权，沿后核可见查询和重发候选；以 io_toTXREQ_valid&&ready 比较 txnID、tgtID、pCrdType、allowRetry
    等适用字段。
  oracle: 输入原发账本、独立信用归属规则和 PCI/CHI 适配合同定义等待及重发。授权与查询没有共同握手；候选同沿授权可能无查询窗，待合同确认。
  completion: 一笔原发 UID 的 Ack、等待、授权与重发分别结账。无授权期零重发，真实 TXREQ 接受后冲销唯一重发义务，后续正常或异常回执仍留账。进度界由信用方和发送端确认。
  reason: 补 CHI 信用类别、目标标识、重复授权/同沿许可及进度界。错信用和空槽授权维持环境诊断，不能按 RTL 推断接口拒收。
- id: CASE-REPLACE
  requirement: P-RETRY
  status: deferred
  stimulus: MainPipe 根据真实已接收替换任务送 io_replResp_valid、8 位 mshrId、retry、30 位 tag、3 位 way、meta。比较同类非 retry 与 retry 1/2/3、满足与不满足退避资格、非目标活动入口。
  expected: 沿前取反馈与已接受义务，沿后取有效 io_msInfo 快照，后续观察 io_mshrTask 握手及独立任务内容。退避 2 位重试数/5 位计时仅可经只读绑定取得。负荷之一保持 MainPipe ready=0。
  oracle: 取 MainPipe 的替换结果和独立义务协议预测成功、重试或待办，不从现行 RTL 复制 retry=3 后资格计时 20 的规则。
  completion: 反馈采样清偿已确认的该次替换回执，重发资格与真实任务接受分开。取得计时和进度界后对 19/20/21 等合资格边界核对；超时保留身份、非资格窗口和最后一次接受，旁观入口保持。
  reason: 由 MainPipe 确认 retry 的字段更新、重试次数/计时单位、哪些沿计入和恢复准入。验证环境补可区分计数绑定。
- id: CASE-MERGE
  requirement: P-RETRY
  status: deferred
  stimulus: 合并生产者在可追踪活动入口上提供 io_aMergeTask_valid、16 位 idOH、6 位 off、2 位 alias、44 位 vaddr、4 位 opcode、3 位 param、8 位 sourceId。比较零位图、单
    bit、valid=0 的非零位图；多 bit 和分配同沿视生产者许可。
  expected: c 沿前采 valid/位图，沿后跟踪合并标记；MainPipe 后续实际接受 io_mshrTask 时比较 mergeA 和 bits_aMergeTask_*，其 opcode 仅 3 位。普通任务真实接受与合并字段消费单独记录。
  oracle: 独立合并事务账本决定所有者及源数据。消费者须确认 4→3 位 opcode 的编码覆盖、标记保持和真正消费，未定义的高位不自行裁剪成 expected。
  completion: 按分配代际对适用 MainPipe 任务作一次有界清偿；零位图或无 valid 的合法对照不产生合并义务。各身份在普通任务接受后的终态依合同判定。
  reason: 补合并生产者的目标资格和 MainPipe 消费/编码条款。候选多目标、分配同沿、给空入口仅按相应证据处置。
- id: CASE-BYPASS
  requirement: P-BYPASS
  status: deferred
  stimulus: 沿可追踪的父级 release 历史向 MainPipe 分配送 io_fromMainPipe_mshr_alloc_s3_bits_task_snpHitRelease*。对同类任务隔离未命中、命中无数据、命中有数据及探测数据源，使用区分的
    8 位索引与目录状态。
  expected: 分配采样沿记录 hit/withData/ToClean/ToInval、索引和 meta。沿后携带有效任务，MainPipe 在 io_mshrTask 真接受比较 bits_useProbeData、bits_readProbeDataDown、bits_snpHitRelease*
    等控制，结合错误资格和对应任务。
  oracle: 独立父级数据来源历史和任务优先级合同可导出期望选择。源索引关联数据对象，入口槽号与 release 缓冲索引不同；无法从索引推出数据本体。
  completion: 实际 MainPipe 任务接受时结清叶级控制交付，后续缓冲/阵列访问逐 UID 移交 CASE-BYPASS-PARENT。等待边界由 MainPipe 的消费合同提供。
  reason: 补独立数据源优先级与任务类型合法域。完成配对后才进入功能比较，父级实际访问保留独立缺口。
- id: CASE-NESTED
  requirement: P-BYPASS
  status: deferred
  stimulus: 父级驱动 io_nestedwb_set/tag 与六个独立操作位。在可追踪活动入口上分开构造无操作、匹配/异址、c_set_dirty/c_set_tip、b_inv_dirty、b_toB、b_toN、b_toClean；同时替换、重叠操作及多匹配待合同允许。
  expected: 沿前记录入口目录和操作位，缓冲控制端采 io_nestedwbDataId_valid 与 8 位 bits 而无 ready；沿后核不同入口的 io_msInfo 有效快照 dirty/state/dirHit。索引事件与最终
    dirty 分开，b_toB/b_toN 以及 c_set_tip/c_set_dirty 各有对照。
  oracle: 由父级元数据事务/权限合同及输入账本决定资格和状态。多匹配最低索引、重叠优先级和若干权限具体编码仅有实现候选。
  completion: 每笔在已确认适用沿分别对账索引通知和各目标元数据变化，旁观入口不误写。跨事件父级缓冲读写接 CASE-BYPASS-PARENT。
  reason: 取得父级嵌套操作语义、优先级、与替换同沿的组合约束，必要时补消费者绑定。
- id: CASE-RESET
  requirement: P-RESET
  status: deferred
  stimulus: 复位控制器在独立停发窗口，对比部分占用、在途 CHI 背压及已排队 probe，低相位断言 reset，再在允许时解除。流水状态 io_pipeStatusVec_0/1_valid 另作实时对照。恢复后由 MainPipe
    送可区分的新 S3 身份。
  expected: 断言稳定后首沿前与各沿后取 io_msInfo/四路 valid、pCrd 查询、nested/refill valid、miss 与 alloc_ptr/两路预警；屏蔽不具有有效历史的 payload 与性能流水。释放后在实际分配和各路任务接受处追新代际，不把旧
    valid 误作结清。
  oracle: 以独立复位协议、生产者停发和取消账本构建许可。重新开始的下一代不借旧反馈；具体在途取消、完成及异步恢复时刻缺对端合同。
  completion: 按合同将每条旧 UID 分类为允许取消、已交付或仍待回，由父级明确处置。稳定释放后首个新 UID 完成可见事务，禁止无归属旧任务；有界恢复时限待确认。
  reason: 复位控制和 CHI/TL/MainPipe 补合法停发、复位持有/释放、旧流隔离和取消终态；需真实排队/在途前态及对应观察。
- id: CASE-ERROR
  requirement: P-ERROR
  status: deferred
  stimulus: MainPipe 分配合法同类任务，配对健康、仅目录 error、仅 meta.tagErr；CHI 与 SinkC 根据已有有效任务独立送健康、仅 denied、仅 corrupt 和合同允许的组合。错 ID/地址、无
    valid 与不适用任务另记。
  expected: 沿前采对应分配字段与 io_resps_* 的 opcode/respErr/denied/corrupt。沿后看有效 io_msInfo 目录 tagErr/dataErr，并在 MainPipe 接受沿比较 io_mshrTask_bits_denied/corrupt/metaWen/tagWen/dsWen。与反馈同沿已成任务观察沿前旧值，后续适用任务观察新值。本地标签错误仅间接观察。
  oracle: 从独立 CHI/TL 与 MainPipe 的错误影响矩阵给 expected，单错和健康用相同资格。真实写禁止和系统处置由父级观察。本地寄存器布尔式、竞争优先和编码保持 inferred。
  completion: 将每个错误或健康反馈和对应 MainPipe 接受结算到目标 UID，逐时点禁止错误污染到旁观。若错误阻断完成，按独立协议规定的错误终态或允许取消记录，在确认的期限内核对。
  reason: 协议及 MainPipe 确认编码、优先级、错误位正交性和消费者写使能；补本地判断绑点或可区分的间接对照及父级处置。
- id: CASE-REFILL
  requirement: P-TELEMETRY
  status: deferred
  stimulus: 根据真实已接受的原发任务，让 CHI 在 io_resps_rxdat_* 送不同首拍/末拍历史、合法 opcode 及完整 8 位 mshrId，另定向对照尚无首拍和只有 last 的输入，错误 ID 的合法性另判。
  expected: 反馈采样沿前取 io_dataRefill_valid 与有效时的 16 位 latency；同时记录 7 位 opcode、raw last 和先前拍义务。回填通知无 ready；沿后读取入口快照，性能另按各自流水相位观察。
  oracle: 独立协议拍序及输入时间账本给回填资格。latency 的 64→16 投影、单位与基准及消费者解释需独立确认。opcode 4/B 的适用末拍逻辑属于候选。
  completion: 每笔合资格 RXDAT 从提供方到采样沿对一次回填通知与既有身份；保持有效期间逐沿比较，禁止多记。后续真实消费由父级监视器确认。
  reason: 由 CHI 和 MainPipe 确认拍序、延迟单位与截取语义，并提供消费者观察。
- id: CASE-MISS
  requirement: P-TELEMETRY
  status: deferred
  stimulus: MainPipe 按合同先后分配不同 3 位 channel、5 位 reqSource 的请求，围绕 2/3/其他、低位变化及两个同类活跃入口仅一个退出，保留各代际合法任务历史。
  expected: 父级监视 io_l2Miss 组合电平，沿前和沿后与活动身份变更对齐。保持电平无 ready，持续为 1 不代表新增事件。
  oracle: 独立消费者说明什么是被监控的 miss；输入类别和生命周期账本决定集合是否为空。实际分类表达式只是候选。
  completion: 在每次分配或结清导致的集合成员变化的沿后核对，未退出身份不得丢失；每条 UID 的任务仍按其正常路径结清。
  reason: 父级监视器确认分类口径及消费时点，取得相应合法请求类别。
- id: CASE-TELEMETRY
  requirement: P-TELEMETRY
  status: deferred
  stimulus: CHI 接收端提供有区分的 io_resps_rxdat_valid/respInfo_last 序列；在合法生命周期安排 199/200/201 计时及可达回绕的回收。错误 ID 的原始事件与实际入口消费拆开，16 入口同沿回收需先证生产可达。
  expected: 沿前记原始 valid/last、独立已结清身份与采样时点，c+1 沿后采 io_perf_0_value/1_value/3_value，三路各 6 位，候选有效宽度分别 1/1/4。回填和 miss 走各自观察路径。
  oracle: 独立输入事件账本给身份、时间和数量；阈值、10 位回绕、模 16、各输出解释与流水相位须由消费方确认。观测 actual 不补缺少的期望。
  completion: 连续两次已知采样后才比较性能，每源事件在确认的采样沿按独立定义只计一次，监视到事件流水排空。统计值不清偿真实任务。
  reason: 取得性能消费者的事件定义、严格阈值、截断/溢出与两级相位合同，并评审可达并发。
- id: CASE-NORMAL
  requirement: OPEN-ALLOC-ENV
  status: deferred
  stimulus: 父级 ReqArb 接受 A/B/C 的 S1 请求，追真实 S2/S3（io_pipeStatusVec_0/1_valid）、有效非分配任务/重放和 io_fromMainPipe_mshr_alloc_s3_valid，并安排回收、复位以及
    S3 合法恢复；覆盖 Slice/Slice_2 与 Slice_1/Slice_3 两组绑定。原 CASE-NORMAL 中合法响应、grant 与恢复分别续接 CASE-RSP-ENV、CASE-PROBE-ENV、CASE-STALL-RESET。
  expected: 在父级记录原请求实际接受、两级状态、分配及沿前空闲和沿后唯一写入。叶级只观测实际输入和公开候选/预警，不以叶级强造全满分配证明父级问题。
  oracle: 取得启动时认可的独立容量与字段合同和当前基线父级路径证据。叶级空槽前提在父级变成待证明义务。历史静态源码行与摘要用于定位。
  completion: 通过准入的每条身份结清为合法空槽写入或认可的非分配去向。对两组绑定分别提供有界可审计的轨迹或证明。
  reason: ReqArb/MainPipe 提供 S1→S3 准入/预留和 C 路语义、合法目录/状态域、两支父级原件及阈值两侧动态轨迹或证明。
- id: CASE-RSP-ENV
  requirement: OPEN-RSP-ENV
  status: deferred
  stimulus: 由真实 CHI/TL/SinkC、信用端及 MainPipe 先建立发送、grant、替换或合并历史，再选择合法重复/并发、旧回应、过早和重叠地址。分别追 TXREQ/TXRSP、RX、io_pCrd/合并/替换端口的映射。
  expected: 保留所有适用采样沿的 8 位入口 ID、4 位槽编码、12 位 txnID/DBID、11 位节点与输入账本 UID，核对进入当前代际前的父级转换或过滤；从端口无法直接观测同 ID 跨代的发端身份。
  oracle: CHI/TL 适配、信用管理及 MainPipe 合同，含接受判定、拍序、并发和单目标要求；当前固定闭包仅可表征候选行为。
  completion: 对每条合法反馈取得消费、许可拒收或进一步父级终态。过期事件须由正确边界在约定期限隔离，不能强迫叶级识别端口没携带的代际。
  reason: 取得本基线适配合同与可审计生产者轨迹，补响应拍序、并发、失效拒收、替换/合并/信用限制及 SinkC 唯一性。
- id: CASE-PROBE-ENV
  requirement: OPEN-PROBE-ENV
  status: deferred
  stimulus: GrantBuffer 按独立生命周期驱动 io_grantStatus_* 地址和索引 valid，定向无冲突/单匹配/同地址重叠/有效期内索引再用。probe 对端以 io_toSourceB_ready 建接受及合法
    SinkC 反馈。
  expected: 同时对齐真实 grant UID 与公开 probe 的 48 位地址和 256 位数据（alias），并以绑定观察 SourceB 入槽、等待解除及公开接受；SinkC 消费按反馈有效沿另采。
  oracle: GrantBuffer 和 TL 对端独立定义唯一性、索引生命期、下游解码及时间约束，判别哪些刺激进入合法覆盖。
  completion: 逐 grant/probe UID 在确认期限内追生产、两次接受、依赖解除及 C 终态。异常组合如果不合法，仅记环境诊断。
  reason: 取得 GrantBuffer 规则及 TL 输出字段合同、合法历史和内部观察。禁止把重复匹配诊断归为正常失败。
- id: CASE-STALL-RESET
  requirement: OPEN-STALL-RESET
  status: deferred
  stimulus: CHI TX、MainPipe、probe 接收端分别在真实候选下持续反压再恢复；复位控制与各上游在合法窗口停发、复位与隔离旧流。候选稳定和变化分别安排。
  expected: 以沿前 io_toTXREQ/io_toTXRSP/io_mshrTask/io_toSourceB 的 valid/ready/payload 记录交付和等待，复位稳定前后另取入口与公开有效；父级将新旧身份、取消或流量过滤与实际消费对应。
  oracle: 对端握手稳定合同、合法候选变化与独立公平界；复位控制和 CHI/TL 适配提供跨域取消/恢复口径。
  completion: 每笔在途工作按合同交付、允许取消或仍待回分类。有界时间以对端承诺计，环境监视器显式辨识仍因对端保持不就绪而未完成的义务。
  reason: 需各对端和复位负责人明确稳定/公平界、恢复许可及旧响应隔离，并核对反压前后入口/公开交付与父级处置。
- id: CASE-BYPASS-PARENT
  requirement: OPEN-BYPASS-ENV
  status: deferred
  stimulus: 父级 release/probe buffer 和 MainPipe 使用可区分数据、索引及掩码，构造同任务的来源对照和被允许的同时操作。连接叶级 io_mshrTask 数据控制与 io_nestedwbDataId
    有效通知。
  expected: 在实际缓冲和阵列读写采样沿观察索引、使能、掩码和数据；叶级接受沿和嵌套通知按身份对齐。叶级闭包无法读取父级数据内容。
  oracle: 父级真实数据来源历史和独立选择/读写合同生成期望，包含同时操作和优先级。
  completion: 逐 UID 将追溯的来源数据与实际读写及被禁止的无效写对账，在父级实际消费界内关闭。
  reason: MainPipe 与缓冲/阵列负责人提供独立数据选择和并发合同及真实父级观察轨迹。
- id: CASE-ERROR-PARENT
  requirement: OPEN-ERROR-ENV
  status: deferred
  stimulus: 协议适配由真实合法任务生成健康/目录错/CHI 与 SinkC 单错、组合，MainPipe 实际接受 io_mshrTask 及其 denied/corrupt 与三种写使能。
  expected: 配对叶级有效快照和接受沿，另在父级观测阵列实际写、最终响应或许可终止，以及跨协议编码。
  oracle: 协议规范和 MainPipe 的独立错误归类和处置矩阵，父级读写数据经真实观察。部署前确认错误码、资格和优先级。
  completion: 同类健康、单错和确认的组合逐 UID 在规定窗核对正确响应及禁止副作用，并结清最终处置。
  reason: CHI/TL 与 MainPipe 负责人交付映射和合法组合条款，附父级实际写入及处置轨迹。
- id: CASE-OBSERVE
  requirement: OPEN-OBSERVE
  status: deferred
  stimulus: 用来自公共 io_* 的合法动作生成公开表现相同而内部前态有别的任务，例如满槽待入/无待入、真实退避/无候选、标签错误/其它数据选择。
  expected: 只读绑定分别于沿前采内部候选及各授权、SourceB 入槽/依赖/出槽，沿后采退避和本地标签错误状态，并与公开接受时点关联。缺绑定时仅用隔离历史给可区分的外部事实。
  oracle: 只读绑定提供 actual；其信号身份、方向与相位可从源码/端口证据复核。功能预期仍来自对应独立合同。
  completion: 逐内部事件对齐公开 UID 和采样沿，验证绑定分辨率后逐项关闭。无法区分的内部事件保持 gap，即便公开任务已经完成。
  reason: 环境负责人提供经审阅只读绑定或父级监视，并保留非侵入性、自检及相位证据。
- id: CASE-TELEMETRY-ENV
  requirement: OPEN-TELEMETRY
  status: deferred
  stimulus: 由 CHI/MainPipe 合同提供真实首末拍、分配/回收时间、并发与可达回绕。父级消费端驱动与采样其正常监视接口。
  expected: 逐沿关联 io_dataRefill_valid/bits_latency、io_l2Miss 与 io_perf_{0,1,3}_value 到真实消费，保留有效性、单位、总数及源身份。
  oracle: 由消费者独立确认延迟截取与时间坐标、事件类型、计数宽及溢出语义，而 RTL 可表示范围仅定位观察。
  completion: 在经确认的边界和采样期逐事件对账消费，有效事件与层外义务分别关闭。
  reason: 消费方给出口径、截取判定、源身份和并发可达证据，补阈值两侧、回绕和真实消费轨迹。
- id: CASE-EXECUTION
  requirement: OPEN-EXECUTION
  status: deferred
  stimulus: 后续使用登记的 MSHRCtl native 配方与 tests 入口，在固定 baseline 上按独立合同实现并驱动活跃场景，按输入轨迹记录真实生产者角色和全部对应 DUT 事件。
  expected: 由验证端分别取得当前构建、真实节点、种子、签名 RUN、功能及原生覆盖、应用的断言/证明。按用例的实际采样沿读取 DUT，保留失败和不确定原始判定。
  oracle: 验证输入的独立合同及各检查点的实际比较与完成义务，配方和签名回执用于绑定。文档验收和历史 selector 摘要仅定位范围。
  completion: 由后续 Checker 和签名完整运行核对逐节点 reached/checked/独立预期/完成四项及残余，确认目标和证据齐备后才判定相应硬件结论。
  reason: 验证负责人完成真实环境、构建、回归、证据及覆盖复核。缺父级、独立规格、观测或断言证据继续开放。
- id: CASE-OTHER-SLICE
  requirement: OPEN-EXECUTION
  status: out-of-domain
  stimulus: 对应 Slice_1/Slice_3 的 MainPipe_2 与 MSHRCtl_1 按其实际父级与 DUT 实例驱动。
  expected: 该实例的真实交易、接受和完成均由 L2 父级或独立 DUT 构建观察。
  oracle: 依该变体的独立合同和本基线闭包身份。
  completion: 交由对应父级/变体验证，单独绑定构建、激励、结清与回归。
  reason: 当前受管 top 为 MSHRCtl，不执行 MSHRCtl_1；其父级容量证据仍由 CASE-NORMAL 承接。
```
