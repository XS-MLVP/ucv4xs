# request_buffer 验证规格

## public-9b0eeb0a5 增量合同

`DefaultConfig` · `RequestBuffer` · [来源与回归证据](../../../manifest/request_buffer.json)

新增 isKeyword 输入和合并通知位。对合并输出逐字段比较，覆盖置位传递和 BtoT 遇 NtoB 在途项禁止合并。旧轨迹严格验证原有 251 个输入和文件摘要，展开时新增提示位固定为零。仲裁器仍按有效向量和下游就绪推进。

使用 UCV 的原生构建，种子 1，单 worker，选择该 DUT 的全部测试。按物理行汇总原始行及分支计数，门槛 60%，保留分支与翻转原始统计。功能组按原有目标登记。未闭合项保留，资产验收不代表硬件签核。

父级回放需要 `pywellen==0.25.7` 和历史证据。将本地配置 `historical_roots.l2` 指向包含 `request_buffer/operator_inputs/` 与 `request_buffer/inputs/` 的证据根，数据来自 `task-000017`。输入仅作刺激来源，运行结果由当前 RTL 重新生成。

### 本次 UCV 回归范围

本次保留前次交付摘要中的 118 个用例节点，当前完整选择共 132 个，包含环境自检。相对前次摘要增加 14 个节点，其中包括预置工程已有的增量。原始行命中 762/764（99.74%），未排除生成封装。功能覆盖率为 100.00%。用例统计为 132 PASS。

## 历史合同与证据范围（task-000017）

以下沿用原任务记录。旧版本、端口、路径、计数及开放问题保留历史含义，当前变化以上文为准。

## 配置与验证边界

本计划针对 `l2/request_buffer` 的 `RequestBuffer`，固定 public-292ba8ef6 DefaultConfig。主规格及逐行来源见 [设计规格](../design/request_buffer.md) 与 [来源逐行映射](../../../manifest/request_buffer.json)。本文的结构化块是当前叶级场景及结果域目录。下表对账设计中的 9 个行为族、24 个要求和一对一的 24 个 CP。设计的 16 条 inferred、7 条 OPEN-* 与未登记的 RB-TL-A-01 均保留原依据状态。

### 采样及逐身份完成账

以正沿 n 前已稳定的同一份快照判事件，以沿后稳定结果查寄存效果。历史投影的 n 栏记录第 n 个正沿严格之前的输入，n+1 栏所处窗口可查 n 沿寄存效果。低相复位断言后另取快照。环境驱动与采样负责管脚映射，测试使用硬件事务和监视事件。

| 方向与角色 | 实际端口和事件 | 完成记账 |
| --- | --- | --- |
| SinkA 入口 | `io_in_valid` 与 `io_in_ready` 在同一稳定正沿前有效才接收 `io_in_bits_*`。试验采用预设的合法有效窗口与稳定背压样本 | 为每个实收项冻结 14 字段，登记复位纪元、实收序号和 sourceId 作为 UID。被阻呈现单列，源复用只在生产者允许运行的历史解释 |
| RequestArb 普通目标 | `io_out_valid` 与 `io_out_ready` 同有效才接收 `io_out_bits_*`。ready 可连续保持低或高。入口实收和 out.fire 可以同沿 | 对比分支的 UID 与字段。直通用该沿冻结入口，存量用已收账。多个可交付 UID 时先由合同和前态确定允许集合，实际输出用于匹配并扣账。普通附加字段按有依据的有效域比较。只呈现及内部取消均不扣账 |
| RequestArb 地址旁路 | `io_ATag[29:0]`/`io_ASet[9:0]` 随稳定的当前入口组合传播，无 valid | 对比当拍入口 tag/set。另查普通载荷的实际目标握手，允许旁路和该目标地址不同 |
| MSHRCtl 合并通知 | `io_aMergeTask_valid` 有效时采 `io_aMergeTask_bits_idOH[15:0]` 及六个 `io_aMergeTask_bits_task_*`。Valid-only，无 ready，连续有效时逐沿记录 | 将通知按输入和独立目标关联。入口、普通握手、通知及后续父级实际提交各自保留计数，允许观察到待裁决的重叠。重复 Hint 没有独立指示，凭对照前态查驻留和转交，父级去重仍未闭合 |
| MSHRCtl 与流水反馈 | 16 路 `io_mshrInfo_<i>_valid` 和 `io_mshrInfo_<i>_bits_*` 是持续反馈，只有该路 valid 时解释字段，`valid && willFree` 是该沿有效释放条件。RequestArb 的 `io_s1Entrance_valid` 和 set 表示当前有效事件，`io_taskFromArb_s2_*` 由上一沿建立登记的 s3 资格。MainPipe 的 `io_mainPipeBlock_0/1` 可持续阻塞，`io_pipeStatusVec_0/1_valid` 参与采样拥塞 | 记录生产者地址、MSHR 索引和事务代次。使持续电平与某一沿生效的依赖更新分别入账。资源的 s3 前态来自上一沿 s2 资格及 set，拥塞来自上一沿两路流水 valid 和 16 路 MSHR valid |
| 受管内部观察与复位 | 源槽有效、候选入队/内部出队和 `waitMS[15:0]`/`waitMP[3:0]` 取受管原生观测或当前构建波形，路径、位宽和相位在实现时核实。`reset` 高有效，低相观察异步资格消失，随后正沿检查静默反馈采样 | 源槽位置用于定位实际结果，UID 由输入和接受历史确定。只将接收、候选变化、源槽退休和复位纪元作为各自事件记账。缺少内部观察时仍能查真实端口交付及容量恢复，精确掩码、候选和退休相位保持 gap |

普通交付的 14 个入口字段是 set、tag、off、alias、vaddr、opcode、param、size、sourceId、reqSource、cdpPfDepth、corrupt、fromL2pft、needHint。在双路径或同沿窗口先采所有通道再更新账本，同一 UID 可依各路径分别产生应查义务。交付时比较冻结载荷和真实握手，再检查容量与有界排空后的额外交付。对于复位试验，隔离条件下旧叶级身份进入终止于本纪元的试验账，恢复后用新 UID 捕获泄漏。对合并、重复和父级在途复位的最终处置，保留对应父级义务到实际消费或有合同支持的取消。测试排空预算从反馈释放、目标服务脚本、候选流水与待结 UID 数给定，并在超时报告未结账和阻塞前态。

### 判据及其适用范围

| 判据来源 | 可以提前确定的量 | 仍待确认 |
| --- | --- | --- |
| 驱动前冻结的输入载荷、已收 UID、预置目标许可和复位纪元 | 普通目标字段守恒、有无真实握手、重复/丢失/串换、隔离试验中的旧 UID 泄漏 | 内部被阻 task 的保持或替换约定、未确认字段的消费语义 |
| 父级 A/TXREQ/DAT 输入历史、`MSHR.scala` 普通请求 ID、`MSHRCtl.scala` 的原序反馈、`Slice.scala` 的向量连线及 `CoupledL2.scala` 的普通 TxnID 编码 | 地址、切片、活动代次、目标 entry、已排除其他冲突时的单个依赖位，父级事件与叶级输入之间的时间线 | 只有实现线索的冲突筛选和更新窗口保留 inferred。父级完整消费者和未见合法历史继续开放 |
| 已验收的设计候选说明及受管输入快照 | 可在本配置区别 7/8、1/2、12/13、仲裁推进、复位与等待相位的 characterization。结果仍逐项比较并保留差异 | 产品规则的独立合同、反馈的生产可达性、精确选择顺序和服务界；相应矩阵格保持 gap |
| 操作员提供的 TileLink 1.8.1 §4.1 副本 | 为父级原始 A 的握手及消息拍归属设计对照 | 启动盘点未登记该副本，RB-TL-A-01 保持 open。SinkA 内部 task 须有自己的合同 |

对照运行使用同一比较器。错误变体取已知正确输入中的单个错误位、错 UID、错误事件计数或错误相位，例如退掉失格候选即减 UID、任何非零依赖都算命中、用当前 s2 代替上一沿 s2、只在目标握手时更新局部仲裁。错误变体只修改比较器测试的快照或冻结预期，合法 DUT 激励走正常事务路径。候选实现的具体策略用于刻画时明确记其依据等级。监视器从 DUT 取得实际接受和状态，预测的合格集合、掩码及载荷由输入侧账独立形成。


### 公开事务 API

- `Request(set, tag, sourceId, …)` 的三个身份和地址字段必填。其余默认值描述叶级最小 Get 夹具，即 `opcode=4`、`param=0`、`size=6`、`off=0`、`alias=0`、`vaddr=0`、`corrupt=0`、`fromL2pft=0`、`needHint=0`、`cdpPfDepth=0`、`reqSource=0`。还原已知 producer 样本时显式填写其余字段，包括实际的 `reqSource`。构造函数拒绝漏填必填项或未知键。驱动在任何写入前按受管端口绑定核对完整帧、字段类型和位宽。端口位宽只界定叶级输入表示。
- `Window` 提供 16 路按 MSHR 索引排序的反馈、两路 MainPipe block、两路流水 valid 及可选 s1/s2。未指定控制时反馈静默，目标 ready 为真，复位关闭。默认无入口请求，入口 valid 为零且载荷清零。用 `idle_payload` 可在 valid 为零时驱动明确载荷，作为 CP-BYPASS 的地址镜像对照。每个非静默反馈行带齐字段，valid 为零时仍校验字段表示，生产者关系只对有效行检查。
- `await agent.cycle(window, Expect(...))` 交付一个完整正沿观察。结果的 `offered`、`accepted`、`target` 和 `transferred` 分别表示发射、入口真实实收、普通出端有效呈现和普通目标真实交接。合并有效和掩码在同一快照单列。每个窗口都由调用方明确给出。保持是在下一窗重送同一载荷，撤回是去掉请求，重试继续使用未实收的代次。UID 为 `(复位纪元, sourceId, 该 sourceId 的实收代次)`，代次从零开始，只有实收推进；用沿号区分同 UID 的多次呈现。接口允许构造各自的历史，适用的内部保持、替换和源复用规则由 OPEN-INGRESS-01 承接。
- `agent.first_response(uid)` 返回该 UID 首个沿前普通 valid 快照的沿号、实际 14 字段及当沿是否交接。尚未有普通呈现时返回 `None`，合并通知走独立事件。该查询使用当时的快照，无需等 ready 或等到载荷等于 expected。测试按其预定的边数脚本逐沿推进，并以 `Expect` 和逐字段输入账判定。
- `await agent.finish(minimum=1, observe_cycles=n)` 先检查最低实收数及已收 UID 的守恒账，然后检查 n 个无额外交付的静默沿，最后再核一次账。待交付的 UID 由调用方在预定反馈和服务窗口内结清，超出预算时报告未结账及刺激前态。这个预算只适用于试验。普通目标交接、合并通知和试验内复位取消的叶级记账有各自适用域，OPEN-MERGE-01、OPEN-CONSUME-01、OPEN-RESET-01 和 OPEN-LIVENESS-01 继续承接父级终态与服务规则。

生产者位置依据为 `Slice.scala:96–116` 的 SinkA、RequestArb、MSHRCtl 和 MainPipe 连线、`MSHRCtl.scala:134–156` 的物理索引，以及 `MSHR.scala:1306–1308,1336–1358` 的反馈字段。对普通入口，有效同路 `will_free` 必须同时满足 `grant`、`grant_last` 且无 `need_release`，有效 `prefetch` 必须同时为 `acq_or_prefetch`。合法控制取同一有效请求的完整释放反馈，拒绝对照仅缺一位 Grant，或将 `need_release` 单独置真。OPEN-INGRESS-01 保留未归类 opcode/param、自定义 Hint、corrupt 有效域和内部 task 发射规则。反馈组合的其余生产可达性由 OPEN-FEEDBACK-01 承接。原始 TileLink A 的协议依据仍按 RB-TL-A-01 的登记状态适用。

普通场景用 `cycle` 进入实际功能事件采样。仅需观察出域组合时可在独立的 `capture=False` 环境调用 `diagnostic_cycle`，沿用同一执行、位宽检查和显式预期，跳过已知生产者关系的准入门槛。诊断沿和随后同环境沿不贡献功能覆盖。出域诊断的原生计数须从独立运行解释，合法覆盖缺口继续用合法历史补测。

### 后续基础 API 测试的最小对照

取 `Request(set=0, tag=0x2001, sourceId=144, reqSource=1)`。其 14 字段来自已知的普通 Get 样本 `operator_inputs/request-buffer-slot-history-20261224/271-dut-0.json` 的 1063 输入窗口。该样本为单笔载荷提供可达线索，以下两条目标服务脚本是叶级对照。将请求对象在发射前冻结，用其 14 字段、首次实收 UID `(0, 144, 0)` 和每沿独立设定的许可作为预期。

| 基础对照 | 刺激与沿级预期 | 完成义务 |
| --- | --- | --- |
| CP-IN、CP-FLOW、CP-TARGET，空且可服务 | 静默反馈、空初态、目标 ready 为真。第一个请求沿应同时实收和转交该 UID，首个响应也在该沿 | 对比 14 字段及 UID，合并通知静默。恰有一次入口实收和普通交接，再观察一个静默沿 |
| CP-STORE、CP-TARGET，背压与恢复 | 只把同一请求沿的目标 ready 改为假。实收后停止发送，目标再保持两个静默反馈沿。三沿均不得交接。记录首个普通 valid 快照并核对载荷和 UID。在第四沿恢复 ready，应交接该 UID | 在许可前比较首个呈现并核对 `transferred=False`，恢复沿对比相同 UID，仅一次实际交接，最后观察一个静默沿。第四沿是本夹具的服务窗口 |
| 驱动准入及比较器对照 | 在合法空窗间送入缺项、未知键、越界字段或仅缺一位 Grant 的有效释放反馈。另取已知实际响应的一份独立错字段预期或错 UID | 非法输入须在推进前报到相应字段，合法边界对照可正常推进。比较器在对应有效窗识别错误字段或身份 |


### 阶段 10 参考模型及准备自检

`model.py` 适用于 public-292ba8ef6 DefaultConfig。本切片内用 10 位 set 和 30 位 tag 标记 64 字节块，父级字节地址先分离低 6 位偏移和 2 位 slice，再取 set/tag。普通叶级 UID 为 `(复位纪元, sourceId, 该源实收代次)`。入口未实收时只记录发射，代次在同沿实收后递增。复位断言首沿取消旧叶级挂账并递增纪元，保持复位时沿用该纪元。在隔离恢复窗口用同 source、不同载荷验证旧任务隔离。同 source 且所有可见字段相同的旧任务与新任务无法仅凭叶级端口区分。

| 判据与实现 | 冻结输入或独立依据 | 适用检查和边界 |
| --- | --- | --- |
| CP-IN、CP-FLOW、CP-STORE、CP-TARGET，`RequestBufferModel.predict`、`Ledger.check` | 合法事务及调用方的逐沿实收、目标许可和可选时序预期。入口握手的记账条件见设计规格的接口有效窗口，原始 TileLink A 的依据状态仍为 RB-TL-A-01 open | 逐 UID 建立 14 字段冻结值。未预置精确实收条件时，用同沿入口握手登记义务。先由前态和本沿实收形成允许集合，再用实际普通 source 匹配，检查字段，最后在已比较的有效呈现遇目标许可时结清。合法多个不同 UID 可任选。仅有 valid、候选内部出队或只观察到 source 均不能结清。若同源同时挂账导致可见身份歧义，比较失败并交由生产者合同界定 |
| CP-MERGE、CP-DUP、CP-RESET，`RequestBufferModel.record`、`finish` | 用例预置通知掩码或同块 Hint 历史，复位隔离脚本及有限服务期限 | 通知验证 valid、掩码和六字段后才计为叶级完成。重复按显式用例条件及旧 UID 核查。两者的实际父级提交和响应仍待证。调用方提供排空窗，到期查最低实收数、未结清、重复及静默尾部；服务期限只适用其场景 |
| CP-ADDR、CP-SLOT，`dependency_expectation`、`check_dependency_mask` | 两份操作员 review 中的 MSHRCtl 实例/向量原序、普通 CHI TxnID 编码、已受理的 Get 地址及同代在途 TXREQ，加上逐路冻结反馈 | 校验普通类标志、slice、entry 范围、块地址和同代活动表。全 16 路都具备可用依据时比较全向量；有未知路时只比较已由地址和代次证实的目标 bit。实际寄存掩码及物理槽用于比较和定位。当前构建通过 MEM_DIRECT 只读元数据按实例名和位宽绑定槽及 wait 寄存量，沿前组合稳定与沿后正沿采样分别取样。信号缺失时不报告对应内部结果 |
| CP-WAIT，`effective_releases`、`next_dependency_mask` | 有效 `willFree` 来自同沿有效反馈，双方 Grant 已齐及无待释放义务来自 MSHR 生产者约束 | 普通等待沿由 `valid && willFree` 清相应旧位，孤立的 willFree 电平或撤 valid 不构成释放。重算对照由用例依据输入历史指定窗口，计算当前整组地址冲突，可新增依赖也可消去旧位。沿前 `waitMP[1:0]=01` 的精确触发、相位和反馈重叠域仍是 inferred；实际 waitMP 只用于比较。通用事务账本仅采用普通释放历史，不预测内部重算、仲裁、阈值或产品服务时限 |

后续受管 `modelcheck` 准备用同一独立输入账核对下列样本。错误对照只改变指定的预期、事件或观察，失败应落在相应判据。

| 正对照 | 区分性错误对照 |
| --- | --- |
| 空窗无接受及交付，随后一次普通 Get 同沿实收和转交，对比全部字段 | 将发射当实收，或将一次接受计两次；篡改 payload 的一个字段，或给同 source 的错误代次 |
| 按基础 API 服务脚本背压，同 UID 首次呈现后只在许可沿结清，允许同沿另一个 UID 入账 | 将 valid 当作转交、重复使用上一交付快照、或在有限服务窗后仍欠一个 UID |
| 隔离复位取消旧挂账，同 source 的新请求在下一纪元独立完成 | 重复复位沿反复递增纪元，恢复窗口拿旧载荷或用旧纪元完成 |
| 短驻留 1088 的完整输入，由 `0x80100000`、slice 0 的普通 TxnID 1 和未重用代次确认 entry 1。只有 0/1/2/3 路有效且其余地址均不冲突，整掩码为 `0x0002` | 同一比较拒绝套用第四槽编号的非零 `0x0008`，拒绝复用后的旧代 TXN 账。遮去其他路时只要求 bit 1，允许其他未证明位；同 set 不同 tag 与仅 metaTag 命中时的 needRelease 正反对照独立核查 |
| 普通窗的有效释放仅清原位，另构造有输入依据的重算窗，当前新索引命中而旧索引消失 | 把无效路的 willFree 或单纯撤 valid 当释放，或者对重算窗沿用旧掩码或只执行清位 |

这里的样本仅为后续自检及场景执行准备。当前阶段没有据此关闭 OPEN 项，也没有提升已登记的 inferred 状态。父级 CHI DAT 完整性、端到端消费、复位隔离合同、反馈并发合法域及产品公平性继续由现有要求和场景承接。

## 行为族与适用结果

结构化矩阵逐个场景和结果列出处置。下表给出行为族、要求与 CP 的对账，以及同一家族中需要区分的结果。普通交付、条件等待、分类与恢复分支各有检查。场景跨族复用时保留同一个场景标识。各格依据按 YAML 展开。

| 行为族 | 要求 → 检查点 | 结果域及场景 |
| --- | --- | --- |
| G-INGRESS | RB-TL-A-01 → CP-TL-A，RB-IN-01 → CP-IN，OPEN-INGRESS-01 → CP-OPEN-INGRESS | 普通实收、满槽拒绝和下一窗恢复 S-IN-CAPACITY，特殊实收 S-IN-SPECIAL。原始 A 协议与内部编码/稳定性 S-PARENT-A、S-PARENT-INGRESS 为 gap |
| G-ORDINARY | RB-FLOW-01 → CP-FLOW，RB-STORE-01 → CP-STORE，RB-BYPASS-01 → CP-BYPASS，RB-TARGET-01 → CP-TARGET | 直通、背压后保存、不同槽同拍更新、地址镜像及真实转交 S-FLOW、S-STORE、S-BYPASS、S-TARGET。独立旁路交付为 na，附加字段与物理优先级有 gap |
| G-DEPENDENCY | RB-ADDR-01 → CP-ADDR，RB-RESOURCE-01 → CP-RESOURCE，RB-WAIT-01 → CP-WAIT，RB-SLOT-ID-01 → CP-SLOT，OPEN-FEEDBACK-01 → CP-OPEN-FEEDBACK | 无冲突、候选地址及资源冲突、首窗口、清位重算、三条第四笔历史 S-ADDR、S-RESOURCE、S-WAIT、S-SLOT-FLOW、S-SLOT-SHORT、S-SLOT-LONG。直通没有源槽掩码义务，其余精确观察、生产可达与生命周期缺口见这些场景及 S-PARENT-FEEDBACK |
| G-HINT | RB-HINT-THROTTLE-01 → CP-THROTTLE，RB-HINT-DUP-01 → CP-DUP | 新 Hint 准入/拒绝、已存撤回/重选、重复/近失配 S-HINT-NEW、S-HINT-RESIDENT、S-HINT-DUP。策略和真实去重终态有 gap |
| G-MERGE | RB-MERGE-01 → CP-MERGE，RB-HINT-DUP-01 → CP-DUP，OPEN-MERGE-01 → CP-OPEN-MERGE | 单目标通知、字段透传及无匹配 S-MERGE，特殊去重 S-HINT-DUP。S-MERGE-INVALID 属出域旧构造。多目标、合法重叠和实际提交由 S-PARENT-MERGE 承接 |
| G-ISSUE | RB-CHOOSE-01 → CP-CHOOSE，RB-WITHDRAW-01 → CP-WITHDRAW，RB-RELEASE-01 → CP-RELEASE，RB-TARGET-01 → CP-TARGET，OPEN-LIVENESS-01 → CP-OPEN-LIVENESS | 空选、寄存候选、背压、局部推进、失格、重选和退休 S-CHOOSE、S-WITHDRAW、S-RELEASE、S-TARGET。精确内部相位、产品公平性与服务上界有 gap，父级见 S-PARENT-LIVENESS |
| G-RESET | RB-RESET-01 → CP-RESET，OPEN-RESET-01 → CP-OPEN-RESET | 空/在途的低相资格撤销、静默沿反馈、复位后新纪元 S-RESET。独立 flush/redirect 出域，父级隔离和在途处置 S-PARENT-RESET 为 gap |
| G-CONSUMPTION | RB-TARGET-01 → CP-TARGET，RB-MERGE-01 → CP-MERGE，OPEN-CONSUME-01 → CP-OPEN-CONSUME | S-TARGET 的普通交接与 S-MERGE 的通知均有计划。D 数据、CHI DAT 和原请求方消费由父级承接，S-PARENT-CONSUME 保持父级完成缺口 |
| G-SIGNOFF | OPEN-EXEC-01 → CP-OPEN-EXEC | S-CURRENT-EVIDENCE 承接当前构建、签名运行、覆盖及最终结果。该义务待实际执行 |

## 第四笔请求的三条叶级复现

运行输入使用 `operator_inputs/request-buffer-slot-history-20261224/binding.json` 绑定的三个 JSON 投影和对应的父级事件账。核对四件 RTL 摘要及端口表，按所选投影从复位开始恢复 251 个非时钟输入，初值完整，`changes` 未列字段承接上一沿。用能保留实际反馈时序的事务或回放适配器重建保持电平和事件，保持原来的沿前窗口。预先记录三个低位在用项及 W 的地址、源与任务族，普通目标由 `io_out_ready` 模拟其许可。后续按当前叶级真实入口、出端、通知和寄存快照核对齐全性。两份 operator review 说明前态与索引来源，父级相关输出和历史诊断沿用于定位。

| 当前场景及投影 | 独立识别及历史定位 | 当前端口与状态义务 |
| --- | --- | --- |
| S-SLOT-FLOW，269-dut-95 | Get W 的同代 DAT 在 1074/1075 完整到达。entry 1 随后由 1089 的 Get Z 请求重用，与 W 不同 tag。父级 Acquire W 在 1093 实收，叶级输入在 1094 呈现 sourceId 67 | 沿前检查三个低位项、W 无地址冲突且目标许可。核对 W 在对应沿真实入口和真实目标交付，下一稳定窗无 W 第四槽驻留，排空各身份及检查 W 无二次交付 |
| S-SLOT-SHORT，271-dut-0 | 父级 1065 实收 Get W，1071 发出同地址普通 TXREQ。1087 实收外部 Acquire W，原始 A source 3。叶级 1088 呈现 W，sourceId 67。父级输入 DAT DataID 0 和 2 分别在 1089/1090 | 证实入口实收且当沿 W 未交付，下一窗匹配 W 的槽 3 及首份掩码。1096 对应输入窗 entry 1 的 valid、willFree 与两 Grant 位均有效，1097 对应稳定窗核对依赖消失。1099 和 1100 对应窗口分别核对真实转交及源槽释放，随后查恢复容量且只交付一次 |
| S-SLOT-LONG，269-dut-96 | 重做 A、TXREQ 与活动代次关联。该历史自身亦记录 1071 的 W 普通 TXREQ，投影在 1088 仍给同地址有效 entry 1。DAT DataID 0 和 2 延至 1134/1135。1141 的有效 willFree 与同 set 的 s1 反馈相交 | 1088 对应沿核对实收，下一窗确认第四槽。独立重新核对掩码，等待期间按 UID 查无提前转交，随后逐拍跟踪释放、流水等待和其他身份的交接，真实转交后核对源槽和容量。历史 timer 83 仅定位长驻留 |

短驻留的 Get W 实收字节地址是 `0x80100000`，本配置拆为 slice 0、tag `0x2004`、set 0、off 0。先由同地址和未完成、未重用代次关联实际发出的普通 TXREQ。其 12 位 TxnID 的 [11]=0、[10:9] 是切片且为 0、[8]=0、[7:0]=1。按 MSHRCtl 的 `m.io.id` 与 `msInfo(i)` 共用 i 的连接，普通请求 entry 1 独立给出 `1 << 1 = 0x0002`。Stash/MMIO、DBID、L1 source 或叶级槽号分开解释。1088 沿前只有 0/1/2/3 路有效，四路同 set 的 reqTag 依次为 `0x2001/0x2004/0x2002/0x2003`，四路 needRelease 都为 0。该份快照因此可排除其它有效未释放的 reqTag 和已授权替换的 metaTag 冲突，预期全向量 `0x0002`。不能排除其他路的历史仅有单路位存在义务。使用同一比较路径拒绝 `0x0008` 的非零错位，测试同时保留 0x0002 的合法对照。

保留两拍父级 DAT 的代次和 DataID。叶级实际输入是 MSHR 与流水反馈。逐沿查普通等待窗的有效释放及受控重算对照。在预测 `waitMP[1:0]=01` 的重算窗，引入新索引冲突与旧索引释放，比较重新计算的位集合，在其他窗只消该沿有效释放位。另让新 s1 与有效释放同沿，区分位清除和 s1 流水等待的各自生效。三份父级投影各保留自己的释放历史，精确重算另由 S-WAIT 造可区分样本。源槽退休的检查使用真实目标握手后的窗口。

## 当前场景实现与观察范围

两批场景通过公开 `env.cycle` 运行原生 DUT。测试逐沿比较地址镜像、普通目标的冻结载荷和 UID、合并通知的有效及可用字段，并在有限服务窗内对账真实接受、传输和复位取消。入口容量、资源和 Hint 门槛、合并资格与候选行为的合成反馈交叉仍是叶级策略刻画。字段适用域、未证明生产者组合及父级合同按原 OPEN 项承接。

`env/replay.py` 校验三份 251 路原始输入投影及其父级记录的摘要。每例逐沿恢复全部 1400 个窗，并将复原事务重新编码与原始逐窗输入逐字段比较。父级记录只取 A 接受、普通 CHI TXREQ 和输入 DAT，交付比较使用本次 DUT 的握手和驱动时冻结的 14 字段。DAT 仅作为父级历史依据。

| 历史 | 同一受验构建的当前原生观察 |
| --- | --- |
| 269-dut-95 | 父级索引 1094 的沿前槽 0–2 分别关联已收的 source 64/65/66。source 67 当沿实收且交接，第四槽沿后仍空。 |
| 271-dut-0 | 1088 沿后第四槽为 source 67，`waitMP=0x0`，`waitMS=0x0002`。1096 沿前 entry 1 的有效释放与重算窗相交，`waitMP` 从 0x1 到 0x0，`waitMS` 从 0x0002 到 0x0000。1099 真实交接，沿后该 UID 已离槽。 |
| 269-dut-96 | 1088 沿后第四槽及首掩码同短例。1141 的有效释放、新同 set s1 和重算相交，`waitMP` 从 0x5 到 0x6，`waitMS` 从 0x0002 到 0x0000。后续等待和重算各自核对，1171 真实交接，沿后该 UID 已离槽。 |

两条驻留历史按普通 CHI slice 0、entry 1 与地址 0x80100000 的同代活动账推导完整 16 位掩码。三个用例各核对 8 个 UID 的一次实收和一次普通交付。短、长用例对 0x0008 使用同一掩码比较器作错位对照。上述值记录在精确节点的 `cases.json` call 诊断。FST 当前采集失败，事件相位采用本机只读采样与驱动边界，未做独立波形复核。

S-RESET 在同一低相分别捕获断言前的源槽及候选、断言后已清除的资格。另在正沿检查静默反馈使拥塞和 s3 资格归零、保持复位时纪元只推进一次，以及同源新载荷的真实交接。父级隔离和首个合法窗口仍属 OPEN。S-CHOOSE 从队列或仲裁器边界读取真实入队、内部出队及候选标识，对照输入侧的空选择、单槽与成组解锁历史，检查背压停留、组间交替和同沿替换；同槽快照的控制查后续静默并禁止二次交付。父级接收与产品公平性仍待独立合同。详细覆盖与逐场景义务见 [阶段 15 证据](../../../manifest/request_buffer.json)。

## 定向组合、抽样及核对

先在小结果域逐一取可区别样本。容量用 0/1/3/4 项并查满转有空、异槽同沿更新。地址用同块、同 set 异 tag、异 set、只 metaTag 命中并改变 needRelease。等待选择两个 MainPipe 位、同 set s1、重算窗和有效释放配对，优先补有效释放遇新 s1。资源阈值取 7/8 及恢复，分别由不同来源贡献临界一项。Hint 取占用 1/2 与注册拥塞 12/13 的边界四组合，拥塞转折加上升和下降。分别在入场的 Hint、已驻留 Hint、同等普通任务及重复 Hint 上检查适用结果。合并对 0/1/15 和四种 Grant 取值作定向单目标验证，再用逐项近失配区别字段过滤。相同反馈不能同时合法宣称同一路有效 willFree 和 Grant 未齐。局部仲裁用不同 UID 分别造 0/1、2/3 和跨组的成功入队历史，插入空窗、满候选背压与同沿替换，分别检查两种 ready 下的撤回并在恢复后查唯一转交。复位按空、部分占用、满且在等待、已选候选四类建立前态。

大空间使用约束抽样改变合法 tag/set 字节坐标、源及代次、反馈索引分布、服务间距和允许的输入并发。保留同组地址但改变其他 set 负载、索引和旧代次作为重点交叉。限定互斥规则、活动索引唯一代次、每拍已知输入、复位隔离及字段合法域。抽样凭区分效果选择，关键阈值、次序和首末位均由定向样本检查。若 7/8 或 12/13 的生产者合法组合尚无依据，按一致端口压力刻画，并把生产可达性单列 gap。随机种子与失败身份随实际运行保存；抽样不能关闭尚未确认的高阶并发或服务上界。

未分类的生产输入包括额外 opcode/param、定制 Hint、未确认的 corrupt 语义及重用规则。父级多目标、合法路径重叠、未知消费字段、未隔离复位及未知服务历史各有承接。候选期或 invalid 时的未定义载荷不作规格比较。后续实现以 `env` 绑定时钟及全部通道，`transactions` 描述合法事务，`model` 维护独立输入历史，`checker` 比较并关闭 UID 义务，`coverage` 采真实事件和结果类，`tests` 经 agent API 组合事务。届时在 coverage 或 tests 自检中对账行为族、要求与 CP、场景和结果格、deferred/out-of-domain 理由，以及实际 collection 中的场景和完成义务。为检查器准备合法对照和单项错误快照。标签、到达、实际比较和结清分别核对。

## 覆盖与退出

按 `COVERAGE-POLICY.json`，原生 line ≥ 99%、branch ≥ 99%、toggle ≥ 90%。每个正权重功能组、点和交叉默认各自达到 100%。各功能采样按真实有效窗口和资格历史，区分真实到达、实际比较、独立判据和完成义务。各 gap 由矩阵内的承接方及关闭证据维护，后续同轮签名结果逐场景绑定 build、nodeid、必要波形窗和覆盖。保留真实 FAIL、ERROR、UNCERTAIN 以及仍开放的依据。当前阶段的 planned 只表示待执行，工作流验收和硬件验收分别结论。

```yaml
kind: verification
dut: request_buffer
behavior_matrix:
- scenario: S-IN-CAPACITY
  outcome: 空、部分占用、沿前满槽、释放后的普通准入
  status: planned
- scenario: S-IN-SPECIAL
  outcome: 满槽时的特殊入口接受
  status: planned
- scenario: S-FLOW
  outcome: 当沿直通、普通背压转暂存与 s1 对照
  status: planned
- scenario: S-STORE
  outcome: 稳态入槽及异槽释放同沿保存
  status: planned
- scenario: S-BYPASS
  outcome: 组合镜像与不同地址的正常交付
  status: planned
- scenario: S-TARGET
  outcome: 背压呈现与真实交付的逐字段对账
  status: planned
- scenario: S-ADDR
  outcome: 同块冲突、替换冲突、异址和有效释放对照
  status: planned
- scenario: S-RESOURCE
  outcome: 同 set 资源 7/8、s2/s3 迁移与恢复
  status: planned
- scenario: S-WAIT
  outcome: 首窗、普通释放、重算和同 set 新 s1 并发
  status: planned
- scenario: S-SLOT-FLOW
  outcome: 第四笔直通且第四槽未新增
  status: planned
- scenario: S-SLOT-SHORT
  outcome: 第四笔短驻留、确定位和有效释放
  status: planned
- scenario: S-SLOT-LONG
  outcome: 第四笔长驻留与其他身份相交后释放
  status: planned
- scenario: S-HINT-NEW
  outcome: 新 Hint 占用边界、注册拥塞上升和下降
  status: planned
- scenario: S-HINT-RESIDENT
  outcome: 已存 Hint 的资格在拥塞变化后撤回和恢复
  status: planned
- scenario: S-HINT-DUP
  outcome: 重复命中、近失配和普通路径差异
  status: planned
- scenario: S-MERGE
  outcome: 唯一目标通知、过滤条件与近失配
  status: planned
- scenario: S-MERGE-INVALID
  outcome: 同路有效 willFree 且 Grant 未齐的旧重叠构造
  status: out-of-domain
  reason: 该同路状态与 MSHR 有效释放前提矛盾。由 Slice/MSHRCtl 提供合法重叠样本，合法重叠的义务仍由 OPEN-MERGE-01 承接。
- scenario: S-CHOOSE
  outcome: 空选、初选、两组局部历史与同沿替换
  status: planned
- scenario: S-WITHDRAW
  outcome: 失格、两种目标 ready、保留与重选
  status: planned
- scenario: S-RELEASE
  outcome: 正常退休、背压保留、取消保留与快照替换
  status: planned
- scenario: S-RESET
  outcome: 空、部分占用、满槽等待和有候选的复位纪元
  status: planned
- scenario: S-PARENT-A
  outcome: 原始 A 单拍或首拍撤回、多拍接受和不交织
  status: gap
  reason: 操作者需把本地 TileLink 适用条款纳入启动输入并锁定，SinkA 负责人需提供真实 A 接口轨迹。原始 A 接受、组合依赖和 burst 完成目前未证明。
- scenario: S-PARENT-INGRESS
  outcome: 内部编码、被阻 task 策略与源复用
  status: gap
  reason: SinkA 和 Hint 生产者须确认合法编码、稳定/撤回、sourceId 重用以及 corrupt 语义并提供边界样本。缺口限制任务族及字段功能信用。
- scenario: S-PARENT-FEEDBACK
  outcome: 生产可达的释放、替换、阈值和流水历史
  status: gap
  reason: Slice/MSHRCtl/MainPipe 提供合同及当前生产可达证据后关闭。压力刻画不能证明门槛组合和未见生命周期。
- scenario: S-PARENT-MERGE
  outcome: 重叠、多目标、重复和通知裁剪的实际消费
  status: gap
  reason: Slice/MSHRCtl 给出合法重叠及目标策略、裁剪和重复处置合同并提供真实提交证据后关闭。叶级通知不解决父级完成或多目标正确性。
- scenario: S-PARENT-CONSUME
  outcome: 普通目标接受或合并提交后的响应与最终消费
  status: gap
  reason: RequestArb、MSHRCtl 与请求方负责人提供可核对的父级跨层记录和消费规则。叶级没有 D 观察面，当前影响系统完成性结论。
- scenario: S-PARENT-RESET
  outcome: 父级复位隔离、旧义务归属和首合法窗
  status: gap
  reason: 父级及复位负责人明确允许窗口与取消归属，给同轮跨层证据后关闭。无法裁决复位中组合有效或旧响应。
- scenario: S-PARENT-LIVENESS
  outcome: 产品公平性与有界服务
  status: gap
  reason: RequestArb/Slice 明确持续资格、目标服务承诺及上界后补当前动态证据。局部历史刻画和实验时限不能关闭产品公平性。
- scenario: S-CURRENT-EVIDENCE
  outcome: 当前签名构建、执行、覆盖与最终判定
  status: gap
  reason: 后续构建、用例、执行和验收负责人须取得当前全量与覆盖并处理原门槛。计划阶段无硬件接受证据。
- scenario: S-IN-SPECIAL
  outcome: 满槽时重复 Hint 或合并的最终终态
  status: gap
  reason: Slice/MSHRCtl 和请求方须说明特殊实收后的关闭规则，并绑定同一 UID 的提交或消费。缺口影响特殊接受的端到端完成。
- scenario: S-STORE
  outcome: 精确物理分配位置及最低空槽优先承诺
  status: gap
  reason: 叶级观察负责人校验受管原生槽有效/载荷，接口负责人确认物理分配是合同还是诊断。只凭输出可关闭身份保存，无法证明物理分配。
- scenario: S-BYPASS
  outcome: 旁路作为单独带 valid 的交付
  status: na
  reason: 旁路没有交付握手。普通目标由 CP-TARGET 单独核对，RequestArb 负责旁路有效使用窗口。
- scenario: S-TARGET
  outcome: 普通输出附加字段的产品有效域
  status: gap
  reason: SinkA/RequestArb 提供 corrupt 的合法生产消费和非透传字段的有效条件，锁定可比较字段及上层生成值后补例。十四字段透传有独立输入账，额外语义仍缺。
- scenario: S-ADDR
  outcome: 两路同时冲突及替换地址可达性
  status: gap
  reason: Slice/MSHRCtl 提供重叠代次、pending release 和 reqTag/metaTag 双匹配的可达合法对照。无证据的同时命中无法获得功能信用。
- scenario: S-RESOURCE
  outcome: 7/8 与有效 willFree 的产品资源约束
  status: gap
  reason: Open 反馈承接方提供可达 7/8 前态并确认同一正确流水时间窗及资源统计语义。压力样本只说明本配置的可观测行为。
- scenario: S-WAIT
  outcome: 精确 waitMS 与 waitMP 观测、合法更新历史
  status: gap
  reason: 原生环境/波形负责人绑定槽及两个等待向量的实际路径，Slice/MSHRCtl 说明仅撤 valid 与重算并发是否合法。仅从目标接收不可判逐位更新和相位。
- scenario: S-SLOT-FLOW
  outcome: 直通样本的等待掩码或源槽退休
  status: na
  reason: 该历史 W 的结果是当沿交付且未入槽；已在用三槽仍各有独立账。短/长驻留另查掩码和退休。
- scenario: S-SLOT-SHORT
  outcome: 受管短驻留的精确内部位及当前跨级消费
  status: gap
  reason: 原生环境验证有效槽、waitMS/waitMP 在当前构建可观察，当前运行以身份绑定快照。两拍 DAT 仅属投影前态，父级消费需要另取证。精确位无法观测时保留缺口，即使端口交付匹配。
- scenario: S-SLOT-LONG
  outcome: 长驻留的精确阶段和产品时限
  status: gap
  reason: 原生观测需能绑定持续驻留和精确释放；RequestArb/Slice 给出产品时限后才能裁决是否超时。历史 timer 83 只定位。
- scenario: S-HINT-NEW
  outcome: Hint 精确阀值与 12/13 反馈组合的合法性
  status: gap
  reason: Hint 生产者和 Slice/MainPipe 确认阈值策略及组合可达；端口刻画不证明所有产品 Hint。
- scenario: S-HINT-RESIDENT
  outcome: 已选 Hint 精确撤回时点和父级服务
  status: gap
  reason: 原生环境绑定候选与源槽观测，RequestArb/Slice 给出可撤回和服务合同。外部记录仅证明没有目标握手及随后交接。
- scenario: S-HINT-DUP
  outcome: 合法重复的普通交付重叠及去重完成
  status: gap
  reason: Slice/MSHRCtl 确认哪些重复可以与普通交付重叠并给出请求方最终处置。无重复指示时无法直接确认分类或终态。
- scenario: S-MERGE
  outcome: 多目标、普通路径重叠、裁剪字段和提交
  status: gap
  reason: Slice/MSHRCtl 证明可达性、独立唯一性和消费规则，复核 MSHR 实际提交、isKeyword 与其他裁剪字段。叶级仅能比较 Valid 通知及其六字段。
- scenario: S-CHOOSE
  outcome: 精确局部轮转和产品公平
  status: gap
  reason: 环境需区分实际候选 enq/deq 与外部握手；RequestArb/Slice 需确认局部顺序、持续资格和服务约束。轮转刻画无法证明公平性。
- scenario: S-WITHDRAW
  outcome: 失格时的精确内部取消与外部契约
  status: gap
  reason: 环境负责人绑定候选及源槽状态，RequestArb/Slice 确认消费端可撤回的约定。只看到 out.valid 撤掉不能证明内部 deq。
- scenario: S-RELEASE
  outcome: 源槽退休及同槽快照的精确观测
  status: gap
  reason: 环境负责人校验当前原生候选槽 idOH、源槽有效与采样相位，证明同槽或异槽历史已出现。无内部路径时端口唯一交付和容量只能间接支持。
- scenario: S-RESET
  outcome: 复位期未隔离、内部异步精确观测
  status: gap
  reason: 父级给出未隔离情况的义务和首个合法窗口，原生环境提供低相槽/候选与静默沿反馈证据。只看复位后新 UID 无法裁决精确异步时序。
- scenario: S-RESET
  outcome: 独立 flush 或 redirect 取消
  status: out-of-domain
  reason: 当前叶级没有独立 flush/redirect 入口。若产品有该行为，由 Slice 和请求方接口承接。低相 reset 已另计划。
- scenario: S-PARENT-CONSUME
  outcome: 叶级 CHI DAT、D 数据及请求方最终消费
  status: out-of-domain
  reason: 物理端口没有 CHI 或 D 数据通道。DAT 提供父级预态来源，D 和请求方消费由父级验证承担；父级证据缺口仍单列。
scenarios:
- id: S-IN-CAPACITY
  requirement: RB-IN-01
  stimulus: SinkA 在 io_in_valid 和 io_in_bits_* 提供合法非重复 Get；RequestArb 把 io_out_ready 保持为 0，先从空槽接受四个可区分身份，再在候选已建立时提供第五笔。将第五笔稳定呈现到释放沿之后，作为本试验驱动纪律；目标恢复许可。
  expected: 候选边界为满槽时本沿拒绝第五笔，即使另一个 UID 当沿交付；下一稳定窗产生容量。各握手计数及载荷以输入账为准。
  oracle: CP-IN；沿前已接受身份与已退休身份差集；四槽及释放容量相位为设计推断。
  completion: 沿前同取 io_in_valid/ready、io_out_valid/ready、io_aMergeTask_valid；沿后查容量；第五笔只能实收一次，五个已收身份各交付一次。拒绝提前借用同沿释放、覆盖和额外通知。
  status: active
- id: S-IN-SPECIAL
  requirement: RB-IN-01
  stimulus: SinkA 用已验证的字段和历史呈现与在用项同块的 Hint 或存在唯一预取目标的 Acquire；以满槽、目标 io_out_ready=0、同样合法但不命中的任务作控制。先通过普通 io_in 握手形成占用，Acquire
    的同切片反馈由 MSHRCtl 在 io_mshrInfo_* 维持。
  expected: 按候选策略，特殊路径可能在满槽实收且不新增驻留；近失配普通任务在同一前态不接受。Hint 与 Acquire 分开保持其独有分支事件账。
  oracle: CP-IN 及 CP-DUP/CP-MERGE；提交前定义重复地址、单目标生产者身份和入口快照；特殊准入为 characterization。
  completion: 采同沿入口、普通目标、合并三份事件并观察已有身份仍在；单目标 Acquire 比较通知，重复 Hint 观察无新增驻留；已有普通身份全部结清。父级去重及提交继续挂账。
  status: active
- id: S-FLOW
  requirement: RB-FLOW-01
  stimulus: SinkA 提交合法普通 task；沿前有空槽、候选为空、无地址与资源冲突。RequestArb 在 io_out_ready 给定期许可或背压；独立切换同 set 的 io_s1Entrance_valid 和 set。MainPipe
    对 io_mainPipeBlock_0/1 单独取 0 或建立阻塞历史。
  expected: 在可直通前态有目标许可时，同一 UID 的入口和目标同沿握手，沿后无驻留；背压时已收任务驻留。s1 同 set 影响入槽时的流水窗口，候选语义允许无其他阻塞的直通。
  oracle: CP-FLOW；实收前锁定载荷和目标许可；具体直通门控为 characterization，269-dut-95 提供合法历史。
  completion: 核对沿前握手、沿后占用及背压后排空。分别检出将 s1 用作直通阻塞、漏暂存、直通后幽灵占槽及重复交付。
  status: active
- id: S-STORE
  requirement: RB-STORE-01
  stimulus: 先由 SinkA 连续提供不同合法任务使一笔成为候选并保留至少一个沿前空槽，再送不同 UID 的新任务。RequestArb 在同稳定窗许可旧候选；以保持背压及沿前满槽历史作控制。
  expected: 旧候选结清，新 UID 的接受快照保留一份且不改其他未退休身份。可观察时刻画最低编号空槽分配。
  oracle: CP-STORE；独立 UID 和 14 字段输入账；物理位置为实现候选。
  completion: 沿前记录两端事件、旧候选载荷及新任务载荷，沿后查旧槽释放、新槽占用；逐 UID 排空，检出误清、吞掉新 UID、覆写、变字段和二次分配。
  status: active
- id: S-BYPASS
  requirement: RB-BYPASS-01
  stimulus: 先令合法请求 X 暂存并成为有效候选。SinkA 在稳定窗把入口 io_in_bits_tag/set 改为与 X 不同的 Y，在两份快照分别驱动 io_in_valid=0 和 1。RequestArb 在 X 有效时恢复
    io_out_ready。
  expected: io_ATag 和 io_ASet 跟随当前入口 tag/set，组合镜像不按握手更新；X 的普通输出 tag/set/off 仍来自 X 的实收载荷。
  oracle: CP-BYPASS；两个端口各用不同且已知的输入地址；RequestArb.scala 的 status_s1 与 sinkA.bits 连接用于定位。
  completion: 在稳定窗查旁路，在目标真实握手比较 X；Y 若实收另记义务，检出把候选地址复用到旁路或把当前入口替换已选载荷。
  status: active
- id: S-TARGET
  requirement: RB-TARGET-01
  stimulus: 以 SinkA 支持的任务族及不同地址、源 ID 和有效元数据形成直通、暂存两类历史。RequestArb 将 io_out_ready 连续保持低若干沿再给许可；独立构造两个纪元相同 sourceId 的合法请求。
  expected: 只有 out.valid 和 out.ready 同时为 1 的沿结清普通目标账。每次交付的 14 个可携字段等于该 UID 的已收输入；附加字段按消费者合同或有限刻画解释。
  oracle: CP-TARGET；入口冻结载荷和 UID，不依赖输出寻 UID；字段语义未确认时只在已证合法域比较传递。
  completion: 同沿采全部出入口与通知，完成有效样本的逐字段比较并排空；背压不记交付，检查额外交付、串换身份或字段。corrupt 取已知合法值，翻转 actual 快照只用于 checker 负对照。
  status: active
- id: S-ADDR
  requirement: RB-ADDR-01
  stimulus: MSHRCtl 在 io_mshrInfo_i_* 维护同切片活跃代次；与 SinkA 同一合法入口分别组合 reqTag 同 set、同 set 异 tag、同 tag 异 set、仅 metaTag 匹配且 needRelease
    两值、valid=0、有效 willFree。保持非冲突资源低，已有可达轨迹优先。
  expected: 基于在途地址加入待匹配物理索引。只有合法的 pending replacement 才贡献 metaTag；失配或有效释放不构成新请求的地址依赖。同 set 资源另判。
  oracle: CP-ADDR；输入地址拆分和上游在用代次；替换/多冲突可达性由 OPEN-FEEDBACK-01 承接，受限样本标 characterization。
  completion: 用沿前反馈预先算位集合；实际入槽后的稳定窗检查全向量或明确单 bit，核对无提前目标握手及释放后唯一交付。用异 set、错误 metaTag 和另一活动路检出别名。
  status: active
- id: S-RESOURCE
  requirement: RB-RESOURCE-01
  stimulus: 以 MSHRCtl 同 set 异 tag 的活动反馈、RequestArb 合法 A 侧非 mshrTask 的 io_taskFromArb_s2_* 组成 7/8；独立改变 s2 valid、set、channel
    A 位和 mshrTask，前一沿保持有效 s2 建立 s3。用有效 willFree 且两 Grant 完成的反馈对照仍计资源。抑制地址冲突和 Hint 独立门槛。
  expected: 候选门限在 8 阻止直通且阻止存量资格，降回 7 后可恢复；有效 willFree 仍占本沿计数。s3 由输入历史的上一沿建立。
  oracle: CP-RESOURCE；以生产者的活动资源和流水账独立计数；8 与合法组合是 inferred。缺父级可达证据的边界历史限于一致端口压力刻画。
  completion: 沿前查入口、目标、反馈，沿后查暂存和恢复。检出将 s3 取当前 s2、把拥塞 valid 混入资源、排除本沿有效 willFree 或在 7 阻断，随后按 UID 排空。
  status: active
- id: S-WAIT
  requirement: RB-WAIT-01
  stimulus: SinkA 接受普通等待 UID，分别用 io_mainPipeBlock_0/1、同 set 的 io_s1Entrance_valid 或普通 out.fire 建初始窗口。MSHRCtl 用独立活动代次造普通等待沿的
    valid 撤销与 valid && willFree，并在沿前 waitMP 低两位候选值为 01 时提供新冲突与旧释放的区分性对照；另将有效释放和新 s1 同沿。
  expected: 入槽时比较窗口和索引集合。普通等待沿只消有效释放位，重算窗按当前合法地址依赖重新取全集，可新增或消旧；新 s1 可延长流水等待。两类更新条件分别由输入历史推导。
  oracle: CP-WAIT；源事件账与已知索引，窗口相位为 characterization；沿前模型窗口由输入历史维护，实际 waitMP 只作比较。仅撤 valid 的生产可达性另审。
  completion: 取入槽后首窗与各更新沿前后快照，仅在条件满足后允许恢复交付。检出把 valid 下降当释放、从不重算、冻结首值或提前退休；无内部观测时记录精确相位缺口并核对外部事件。
  status: active
- id: S-SLOT-FLOW
  requirement: RB-SLOT-ID-01
  stimulus: 以 269-dut-95 的 251 路非 clock 输入投影重建前态。三个同 set 异 tag 的低编号槽活跃，Get W 的原始代次已完成，entry 1 已给 Z；SinkA 在历史沿 1094 呈现 Acquire
    W，RequestArb 给 io_out_ready。
  expected: 按合同候选和独立入口账，入口与普通目标当沿交付 W；下一稳定窗第四槽仍无 W。Z 即使复用旧 MSHR entry 也不匹配 W。
  oracle: CP-SLOT；历史投影和父级 A/TXREQ/DAT 输入关联只提供前态，当前载荷源为实际输入，三个已接受 UID 分别记账。
  completion: 真实核对三低槽前态、1094 对应握手、全字段、下一窗和排空。检出误按 entry 历史 ID 阻滞 W、W 占槽或随后重复输出。
  status: active
- id: S-SLOT-SHORT
  requirement: RB-SLOT-ID-01
  stimulus: 使用 271-dut-0 的输入投影。由外部 Get W 实收地址 0x80100000、普通 CHI TXREQ 和切片 0 绑定未重用 entry 1 的代次。SinkA 在历史 1088 呈现叶级 sourceId=67
    的 Acquire W，MSHRCtl 保持 Get W 对应反馈，RequestArb 提供许可。保留父级输入时间轴 DAT 的 DataID 0 和 2。
  expected: 预先排除其他 15 路 reqTag/metaTag 冲突后，第四槽入槽首份 waitMS 全向量期望 0x0002，拒绝非零错位 0x0008。有效 willFree 清理同代依赖，沿窗口重算由同一输入账决定。仅真实交付一次
    W，随后释放该槽。
  oracle: CP-SLOT；两份 operator review、MSHRCtl 原序索引、实际 A 地址与普通 TXREQ 编码、1088 输入快照。无 DUT 输出作为期望来源。
  completion: 沿前证实 1088 实收且无 W 目标握手，1089 观察入槽和首向量，沿输入轴保留两拍 DAT；核对 1096 有效释放和 1097 依赖消失、1099 实际转交、1100 源槽释放对应窗口，再查其他 UID 及容量。内部点不可观测时保持缺口。
  status: active
- id: S-SLOT-LONG
  requirement: RB-SLOT-ID-01
  stimulus: 用 269-dut-96 重建从原始 A、同代普通 TXREQ 到第四个叶级 Acquire 的历史；在同 set 三槽活跃时接受 W，MSHRCtl 保持 W 的有效冲突，让外层 DAT 延至 1134/1135 并与其他忙项的反馈交错。
  expected: 按此历史重新解码索引、排除其他冲突及记录释放，保持冲突和实际等待期间无 W 目标握手。释放与流水阻塞解除且目标许可之后，W 恰交付一次，源槽随后为空。
  oracle: CP-SLOT；长样本本身的投影、A/TXREQ 与代次账；1134/1135 及历史 timer 仅用于定位。
  completion: 在 1088/1089 对应窗确认接受、驻留和独立掩码，逐拍关联迟到 DAT、同代有效释放、新同 set 反馈及其他 UID 交付；完成 W 与其余可服务身份排空、容量恢复及无提前或额外交付。
  status: active
- id: S-HINT-NEW
  requirement: RB-HINT-THROTTLE-01
  stimulus: SinkA 在不同块提供受支持的 Hint 与普通 Get 对照；在目标背压下用真实接受建立 1/2 项占用。分别以 MSHRCtl 的逐路 valid 及 MainPipe 的 io_pipeStatusVec_0/1_valid
    让总数跨 12/13 两方向；用其他 set 排除同 set 资源。
  expected: 候选策略的新非重复 Hint 在占用 1 与拥塞未注册时可正常准入，在占用 2 或已采样计数为 13 时限流。同条件 Demand 仍受普通资源及地址约束。
  oracle: CP-THROTTLE；用已收/已退休 UID 恢复占用，用上一沿反馈独立计数。精确阈值及缺乏父级可达历史的组合为 characterization。
  completion: 在变更反馈的稳定窗、采样沿及下一稳定窗核对拒绝、再次呈现和实收。检查不提前使用新信号、两个边界不串用，随后实际交付已收 UID。
  status: active
- id: S-HINT-RESIDENT
  requirement: RB-HINT-THROTTLE-01
  stimulus: 在低占用、低拥塞的合法窗实收 Hint，目标 io_out_ready 持续背压至 Hint 已选；用独立地址的普通事务使占用至少为 2。先保持 12，再由 MSHRCtl/MainPipe 采样进入 13，最后降回 12。
  expected: 候选行为中，已存 Hint 不受入口的占用限制。注册拥塞高可撤回候选，降回后可重选；撤回期间其 UID 仍在。
  oracle: CP-THROTTLE、CP-WITHDRAW；同一接受 UID、独立反馈账；存量门控为 characterization。
  completion: 核对背压期普通 valid 的维持或撤回、无早发、无取消释放；恢复后仅一次目标握手、原槽退出及其他普通身份结清。
  status: active
- id: S-HINT-DUP
  requirement: RB-HINT-DUP-01
  stimulus: 使合法旧请求在槽内滞留，或由 MSHRCtl 在 io_mshrInfo_i_* 给出有效 isAcqOrPrefetch 同块反馈。SinkA 用新 UID 呈现同块 Hint，与同 set 异 tag、同 tag 异
    set、无效或不具 isAcqOrPrefetch 的近失配成对。分别置于普通可准入与满槽/限流历史，阻止直通以隔离无驻留。
  expected: 候选分类对有效同块槽或符合反馈资格的同块 reqTag 命中开放特殊入口且不新增驻留；近失配遵循普通路径。分类本身无独立输出。
  oracle: CP-DUP；输入侧地址和有效前态配对，丢弃的合同、可直通重叠和消费归属仍 OPEN。
  completion: 同时快照入口、正常输出、合并有效与占用；排空旧身份查错误吞并、错误分配或重复转交。重复 UID 单列候选分类，等待父级消费决议。
  status: active
- id: S-MERGE
  requirement: RB-MERGE-01
  stimulus: SinkA 给支持域内的 AcquireBlock/AcquirePerm；MSHRCtl 经 io_mshrInfo_i_* 保持追溯为单个预取代次的目标。分别计划物理目标 0/1/15，用独立合法历史或标明为条件端口刻画。改变一项
    valid、set、reqTag、isPrefetch、dirHit、mergeA 或 NtoT 对 NtoB；两个 Grant 位按历史许可覆盖 00/01/10/11，单独检查 io_in_valid=0。
  expected: 在适用的唯一目标且入口 valid 时，通知 valid 及完整 16 位 one-hot 对应生产者 entry，六字段对应入口冻结快照；近失配无通知。按候选语义命中不新增槽。只有入口 valid 时才可能通知，通知输出无
    ready。
  oracle: CP-MERGE；目标索引由上游实例映射与活跃代次预先确定，六字段用同沿入口。精确匹配策略为 inferred，需生产者合同确认可达性。
  completion: 同一沿前取入口、普通和 io_aMergeTask_*；按每个有效窗口核对掩码和 off/alias/vaddr/opcode/param/sourceId，另查是否驻留及已有普通 UID。检出错位或误用普通输出嵌套字段；父级提交另留义务。
  status: active
- id: S-MERGE-INVALID
  requirement: RB-MERGE-01
  stimulus: 旧候选向量把 io_mshrInfo_i_valid 和 willFree 同时置 1，却保持至少一位 Grant 为 0。
  expected: 当前父级生产者约束排除该同路组合。
  oracle: CP-MERGE；inputs/docs/request_buffer.md 的生产者反馈约束与两份 operator review。
  completion: 将冲突在激励合法性检查中拒绝，或作为明确隔离的端口探针诊断。普通合法覆盖、产品合并完成和真实反例均单独记账。
  status: out-of-domain
  reason: 该同路状态与 MSHR 有效释放前提矛盾。由 Slice/MSHRCtl 提供合法重叠样本，合法重叠的义务仍由 OPEN-MERGE-01 承接。
- id: S-CHOOSE
  requirement: RB-CHOOSE-01
  stimulus: SinkA 通过合法普通任务和不同 UID 填槽，利用合法等待反馈和目标 io_out_ready 构造无资格、单资格、0/1 与 2/3 组内争用、两组连续有资格。先使候选队列为空，再让旧候选出队同时保留可入队身份，另插空窗与
    ready=0。
  expected: 空选不产生目标交付；首个可选身份先成为寄存候选。已有候选可和下一次入队同沿。局部组及组内推进只按实际候选入队，双组争用计划刻画组间交替及各组自己的历史。
  oracle: CP-CHOOSE；独立输入 UID、资格集合和候选事件序列；精确轮转与候选替换相位为 characterization。
  completion: 分别记录候选 enq、内部 deq 和目标 out.fire。构造 ready 空窗、单组推进和双组竞争能拒绝按 ready 或目标交付推进历史的变体；所有可服务 UID 交付一次。
  status: active
- id: S-WITHDRAW
  requirement: RB-WITHDRAW-01
  stimulus: SinkA 先实收 Hint，目标保持 io_out_ready=0 直到选中；以 MainPipe/MSHRCtl 输入驱动注册拥塞使候选失格。分别在失格窗令 io_out_ready=0 和 1，控制样本保持资格；再让拥塞下降。
  expected: 候选策略在失格窗撤回 out.valid、允许内部候选出队，且原槽仍有同一 UID。目标许可不能将失格事件变成目标握手。恢复后重选及转交。
  oracle: CP-WITHDRAW；输入状态与独立 UID 账；精确取消机制为 characterization，服务合同 OPEN。
  completion: 稳定窗采 out.valid/ready 及候选快照，沿后检查候选撤出且源槽仍在。恢复后仅在真实 out.fire 结清原 UID，检出取消被当成最终交付、提前清槽或重选重复交付。
  status: active
- id: S-RELEASE
  requirement: RB-RELEASE-01
  stimulus: SinkA 用持久的不同 UID 形成可选槽与正等待槽。RequestArb 配对不许可、已失格和真正握手，并在可行沿形成同源槽候选快照重选和异槽同拍替换；恢复目标服务。
  expected: 沿前仍合格的有效候选与目标握手后，才在沿后看到该源槽退出。旧候选快照不产生额外 UID 交付。其他在途槽按各自账保留。
  oracle: CP-RELEASE；冻结接受 UID 及真实目标事件关联；精确源槽相位待受管观察。
  completion: 沿前采候选身份/目标握手，沿后核对对应槽、容量及快照状态，先看连续两沿再排空。区分早清、误清、晚清和同槽旧快照重复。
  status: active
- id: S-RESET
  requirement: RB-RESET-01
  stimulus: 先分别用 SinkA 和 RequestArb 建空态、部分/满槽、等待和已选候选。复位控制端在 clock 低相拉高 reset，入口及目标隔离，MSHRCtl 与 RequestArb/MainPipe 的 valid
    静默跨一个正沿。另在复位前用 valid 建立非零拥塞和 s3 资格。
  expected: 候选语义下先异步撤掉旧有效身份及候选，然后以静默沿使未复位的反馈资格生效归零。解除复位后给新纪元合法 UID，合法输出属于新账。
  oracle: CP-RESET；独立复位纪元与静默反馈输入；产品隔离及首窗规则由 OPEN-RESET-01 承接。
  completion: 低相采资格、静默沿前后采反馈、恢复后观察新 UID 的真实握手与排空。区分旧 UID 泄漏、异步/同步相位混用。普通无效载荷和未用的 s3 set 只作诊断。
  status: active
- id: S-PARENT-A
  requirement: RB-TL-A-01
  stimulus: 父级的 TileLink 发送方和 SinkA 对原始 A valid/ready/beat 形成拒绝后撤回或替换，以及首拍已收后的同消息后续拍。
  expected: 按适用的 TileLink 1.8.1 §4.1 候选范围，只有有效且许可实际拍入账，已收首拍后的消息保持连续归属。
  oracle: CP-TL-A；operator 提供的 sink-a-tilelink-acceptance.md 尚未登记为启动独立合同，叶级只接内部 task。
  completion: 父级在沿前核对原始 A 拍与消息 UID，检查错误把呈现当接受或交织；再同 SinkA 内部入口按可证规则关联。
  status: deferred
  reason: 操作者需把本地 TileLink 适用条款纳入启动输入并锁定，SinkA 负责人需提供真实 A 接口轨迹。原始 A 接受、组合依赖和 burst 完成目前未证明。
- id: S-PARENT-INGRESS
  requirement: OPEN-INGRESS-01
  stimulus: SinkA/Hint 的真实生产者对外部 A 和 io_in 分别建立拒绝、保持或替换，使用合法 encoding、corrupt、自定义 Hint 和重用的 sourceId。
  expected: 待生产者合同给出具体有效域、被阻边界与源代次。
  oracle: CP-OPEN-INGRESS；当前启动材料无独立内部 task 合同。
  completion: 按端口和拍前条件分账 A 与叶级接受；同源 ID 按纪元及顺序重建，证明合法重用和字段消费后关闭。
  status: deferred
  reason: SinkA 和 Hint 生产者须确认合法编码、稳定/撤回、sourceId 重用以及 corrupt 语义并提供边界样本。缺口限制任务族及字段功能信用。
- id: S-PARENT-FEEDBACK
  requirement: OPEN-FEEDBACK-01
  stimulus: Slice/MSHRCtl/MainPipe 用真实分配、替换、响应、退役及仲裁，产生有效释放、仅撤 valid、地址替换、s1/s2/s3 迁移和资源 7/8 的成对输入。
  expected: 独立生产者合同确认反馈的合法生命周期及跨级事件关系。
  oracle: CP-OPEN-FEEDBACK；三条投影只支持各自实际到达的历史。
  completion: 按地址、entry 及代次跟踪生产者，逐拍绑定叶级同名反馈并核对更新、恢复和异常对照。
  status: deferred
  reason: Slice/MSHRCtl/MainPipe 提供合同及当前生产可达证据后关闭。压力刻画不能证明门槛组合和未见生命周期。
- id: S-PARENT-MERGE
  requirement: OPEN-MERGE-01
  stimulus: 父级建立唯一目标以及合同允许的可能多目标、与普通交付重叠或重复 Hint；抓取 io_aMergeTask_*、普通握手及 MSHRCtl 的实际提交和消费字段。
  expected: 待父级规定允许目标数、路径归属、重复终态及元数据裁剪，逐身份计算实际提交次数。
  oracle: CP-OPEN-MERGE；独立通知只有六载荷字段，现有源码用于定位可选 isKeyword 等缺口。
  completion: 配对无命中、普通交付和合法重叠，跟踪合并提交及目标；检出额外消费、吞掉普通身份或错误缺字段。
  status: deferred
  reason: Slice/MSHRCtl 给出合法重叠及目标策略、裁剪和重复处置合同并提供真实提交证据后关闭。叶级通知不解决父级完成或多目标正确性。
- id: S-PARENT-CONSUME
  requirement: OPEN-CONSUME-01
  stimulus: 父级用两组不同 UID 分别经 RequestArb 普通转交和 MSHRCtl 实际提交，记录后续响应入缓冲、D 许可及请求方消费。
  expected: 按生产者/消费者独立规则预测身份、响应拍与终态；每条应结义务由最终消费关闭。
  oracle: CP-OPEN-CONSUME；叶级只有交接数据，当前父级消费契约和同轮证据不足。
  completion: 从已收 UID 经分支关联各拍，分记通知、提交、响应入缓冲、D 握手及请求方实际关闭，检查漏项、额外和重复。
  status: deferred
  reason: RequestArb、MSHRCtl 与请求方负责人提供可核对的父级跨层记录和消费规则。叶级没有 D 观察面，当前影响系统完成性结论。
- id: S-PARENT-RESET
  requirement: OPEN-RESET-01
  stimulus: 由 Slice 与上下游真实接口在有在途 UID 时断言复位，记录隔离、反馈静默正沿和解除后可接受首窗，同延后一窗作对照。
  expected: 旧身份处置和首个有效窗口待合同约定。
  oracle: CP-OPEN-RESET；叶级复位诊断不会定义父级隔离或响应政策。
  completion: 按纪元核对隔离、实际接受、旧响应处置和第一笔新 UID 的最终消费。
  status: deferred
  reason: 父级及复位负责人明确允许窗口与取消归属，给同轮跨层证据后关闭。无法裁决复位中组合有效或旧响应。
- id: S-PARENT-LIVENESS
  requirement: OPEN-LIVENESS-01
  stimulus: 在父级真实目标的持续/间歇许可下建立持续资格、组内和跨组争用及撤回后重选，逐沿记录可服务起点。
  expected: 仅依据独立合同给出的服务前提与界限判活性、排序或超时。
  oracle: CP-OPEN-LIVENESS；输入/服务驱动的实验排空界限只用于测试。
  completion: 实测从合同起点到逐 UID 转交，核交替、重选和实际等待时间；按反例区分不合资格、无服务及漏发。
  status: deferred
  reason: RequestArb/Slice 明确持续资格、目标服务承诺及上界后补当前动态证据。局部历史刻画和实验时限不能关闭产品公平性。
- id: S-CURRENT-EVIDENCE
  requirement: OPEN-EXEC-01
  stimulus: 验证负责人按登记的 public-292ba8ef6 DefaultConfig 配方构建并以登记测试选择、种子执行真实叶级场景。
  expected: 结果依据当前签名 run、独立检查和完成义务判定，覆盖按原目标逐项比较。
  oracle: CP-OPEN-EXEC；COVERAGE-POLICY.json、受管构建和运行回执。
  completion: 待后续授权阶段绑定当前 build、真实 nodeid、同轮覆盖与 Checker；逐项复核真实 FAIL/ERROR/UNCERTAIN 和剩余范围。
  status: deferred
  reason: 后续构建、用例、执行和验收负责人须取得当前全量与覆盖并处理原门槛。计划阶段无硬件接受证据。
```
