# GrantBuffer 设计主规格

## public-9b0eeb0a5 增量合同

`DefaultConfig` · `GrantBuffer` · [来源、回归与未命中桶](../../../manifest/grant_buffer.json)

分别保留 D 队列、待 E 确认槽和 H 预取响应的边界。普通入口对应 16、16、10 项，MSHR 入口分别早一项阻塞。计数包含同一观察沿的 S2 至 S5 在途预约。A 类阻塞综合三种资源，C 类只取 D 资源。当前实现对等于门槛的情况已经阻塞，旧资料中的严格大于描述与此存在差异。

本次比对完整的 RTL 闭包，排除生成器首行版本注释后仅 GrantBuffer.sv 存在已核实的排版差异。旧收据仍归属原基线，当前证据来自新构建。

## 原工程依据（task-000010）

以下保留原基线的合同、来源及结论边界。历史路径通过来源清单追溯。

## 本阶段范围与绑定

本规格登记 8801 的验证对象、输入、行为要求、独立依据分级、责任和退出约定。以锁定输入和静态核对维护行为分组、可观察功能点及检查方案。后续验证主规格组织场景、实现和执行证据。当前尚无原生构建、冒烟、功能比较、覆盖或硬件验收记录。

| 项目 | 当前登记与证据 |
|---|---|
| DUT 与版本 | `dut:l2/grant_buffer`，模块 ID `M-e00805948183`，`public-292ba8ef6 / DefaultConfig`，香山提交 `292ba8ef6aa8095595a480d08030cbfbd1947259`。见 `inputs/context/{assignment.md,baseline.json}` 和工作区根 `workspace.json`。 |
| RTL 身份与实例 | 真实顶层 `GrantBuffer` 在 `inputs/rtl/GrantBuffer.sv:46`，工程导出登记 `GrantBufferDut` 见工作区根 `ucv.json`。Chisel 定义登记为 `XSCache/src/main/scala/coupledL2/GrantBuffer.scala:59`，样本实例为 `XSTop.core_with_l2.l2top.inner_l2cache.slices_0.grantBuf`，直接父级登记为 `Slice`、`Slice_1`、`Slice_2`、`Slice_3` 的 `grantBuf`。父级层次以登记为据，当前 RTL 闭包的运行边界是叶级。 |
| 闭包与构建 | `inputs/rtl/GrantBuffer.sv`，`Queue16_GrantQueueTask.sv`，`Queue16_GrantQueueData.sv`，`Queue10_GrantBuffer_Anon.sv`，`ram_16x26.sv`，`ram_16x256.sv`。六份 SHA-256 与 `INPUT-PROVENANCE.json` 一致，物理行数合计 1,795。顶层例化一个任务 FIFO、两个半块数据 FIFO 和一个 H 队列。后续按 `ucagent-ut.yaml:19–32` 的配方使用 `BuildToffeeDUT()`，无宏或 include 路径覆盖，timing 关闭，登记构建预算 1,800 秒。 |
| ToffeeUT 工程入口 | `ut_project/workspace.json` 为 schema2，DUT 键及 testbench 均为 `grant_buffer`，bench 为工程根，唯一 fixture 入口 `ut_project/conftest.py`，环境入口 `ut_project/env/__init__.py`，pytest 入口 `ut_project/tests`。设计和验证主规格分别是 `docs/spec/design/grant_buffer.md` 与 `docs/spec/verification/grant_buffer.md`，均相对该工程。 |
| 原工程登记 | 工作区根 `workspace.json` 是源工程 schema2 快照，登记 `testbenches/grant_buffer/env.py` 和 `testbenches/grant_buffer/tests`，原 smoke 为占位。其根 `conftest.py` 注册原 L2 suite 插件。当前执行选择以 `ut_project/workspace.json` 为准，保留两处现有登记及原文件。 |

## 输入盘点与证据边界

`ut_project/results/input_inventory.json` 保留 `UTProject(inspect/scaffold)` 登记的三份文档、六份 RTL 的现行 SHA-256 与入口映射。另核对了如下启动资料。

| 本工作区输入 | 核对结果与使用边界 |
|---|---|
| `INPUT-PROVENANCE.md`、`INPUT-PROVENANCE.json`、`COVERAGE-POLICY.json` | 前两份记录 Master 的文档验收、来源任务、字节指纹、基线及保留 OPEN 的约束。覆盖政策 `ucagent-default-coverage-v1` 与 `ucagent-ut.yaml:38–43` 的原生目标一致。 |
| `inputs/rtl2spec/GrantBuffer_design_document_zh.md`、`GrantBuffer_document_quality_review.md`、`semantic_review.json`、`validation.json` | 当前本地三份文档/语义审阅产物的 SHA-256 与本地 `validation.json` 相符。语义审阅的闭包摘要与当前实际六份 RTL 相符。来源是 RTL2Spec `task-000023`，签名字段 `6a6059e6688e01215d6446566f91e9a57b5a4e6dac61216d235980e1a089661e` 与来源清单一致。此处复核了本地副本、摘要和签名字段的一致性。原件路径见来源清单，`ReadTextFile` 对其相对路径返回 `is not within the workspace`。该签名的 `Generic` 是文档流程标签，绑定的叶级字节对应该工程 DefaultConfig。语义证明、仿真和 formal 均为 `Unrun`。 |
| `inputs/docs/grant_buffer.md` | 补充设计文档摘要与来源清单匹配。第 22–31 行是静态行为，第 37–48 行给出发布意图与上游证据线索，第 50–60 行保留旧 `public-e716c7658` 切点。旧切点附带的配置及签核范围沿用其历史语境。 |
| `inputs/context/assignment.md`、`baseline.json`、`current_design_spec.md`、`current_verification_spec.md`、`current_testbench_README.md` | 已读派工、基线、原设计与验证草稿及 testbench 入口快照。派工与绑定支持当前对象和基线识别。草稿和 README 记录原骨架及历史切点，闭包缓存路径供追溯，当前构建信用由后续构建记录确认。 |

关键 expected 需要可定位、版本适用且启动时已锁定的独立规格条款。本地设计、质量和语义审阅描述 RTL 观察，并转述部分发布意图。其 `E-CONTRACT-01` 指向的操作者父级合同原文 `legacy-master/task-000023/workspace/operator_inputs/grant-buffer-parent-contract-review-20261208.md` 无本工作区副本，`ReadTextFile` 对其相对路径返回 `is not within the workspace`。发布页面 URL 和文档转述用于定位独立依据。本地补充规格第 14–16 行直接写明的按握手进展及使用实际接收 sink 的要求只在该合同范围内标为 `confirmed`。仅有实现或转述支撑的具体预期保持 `inferred`，缺规范或可达历史的要求保持 `open`。要将关键条款升为 `confirmed`，由操作者把适用版本的独立原文纳入启动输入后重启复核。

## 行为族与来源分配

下方合同的八个行为族将 19 条要求分到叶级可观察责任和父级承接边界。补充规格第 14–16 行只确认握手与实际收到的合法 sink。第 22–31 行和 RTL2Spec 提供静态候选。反向按顶层端口、D/H 控制和 E 跟踪对账，入口、各输出事件、查询、并发状态及复位均有归属。单独 flush/replay 在该闭包无接口，跨世代义务归复位。

| 来源未决项 | 当前处置与归属 |
|---|---|
| 独立 TileLink 原件与 MissQueue 当前配置条款 | 交接条款索引归 G-E-IDENTITY。通用协议与首拍最早 E 资格分别取证，保持 OPEN-TILELINK-HANDOFF 和本地候选的依据等级。 |
| 本地生产者完整编码和真实准入 | G-INGRESS、G-E-IDENTITY 与 G-RESOURCE 保留资格和并发预算缺口。MainPipe/MSHR、Slice E 路由及 ReqArb 提供实际发射和接收史。 |
| 参数高位、D size、内部元数据、H 归属及全程完成 | G-D-FIELDS、G-TRACK-QUERY、G-H-EVENT、G-D-DELIVERY 和 G-RESET 保留投影、缺观察和端到端义务。 |
| SourceB 释放与门限等号 | G-TRACK-QUERY 只承担叶级冲突反馈，待父级 Probe 证据。G-RESOURCE 记录等号实现观察与发布措辞差异，等待独立确认。 |
| 8800 task-000096 实现、测试及运行 | 交接索引指向 G-INGRESS、G-D-DELIVERY 和 G-E-IDENTITY 的历史工作。原件缺席，当前无可归到具体检查的历史运行证据。 |

## DUT 职责、可观察面与主要风险

实际参数来自顶层端口与子模块，并与接受文档附录 B 交叉核对。顶层共 178 个端口（116 入、62 出），上升沿采样，高有效异步复位。D 以 512 位数据行输入，对外每拍 256 位，任务 FIFO 及两半数据 FIFO 各深 16，任务字段存储投影为 26 位，另有一项第二拍保持。E 公开 16 槽的 valid、10 位 set、30 位 tag，D/E sink 公开宽度为 8 位，RTL 中槽索引为 4 位。D 的公开 opcode、param、source 分别为 4、2、8 位。H 为 10 项无载荷事件队列，具空态直通。容量比较有四个有效限定的流水阶段输入，三个资源的普通门限为 16/16/10，MSHR 前瞻为 15/15/9。本闭包无配置变体的执行证据。

| 范围 | 叶级责任与后续观察 | 关键风险与承接 |
|---|---|---|
| 入口分流与合并错误（P-INGRESS、P-MERGE-ERROR） | MainPipe 提供带地址和 512 位数据的已完成任务。按可核实的生产条件建立接受历史，观察 D/H 事件、E 跟踪及有效 D 字段，覆盖基础/合并身份投影、两半数据、denied/corrupt 和禁止副作用。 | 任务入口只有 valid，MainPipe/ReqArb 承担合法编码和预算。满时直驱、可疑 mergeA/fromL2pft 或错误字段组合单列端口诊断。宽度裁剪及错误传播先找独立消费者合同。 |
| D FIFO 与第二拍（P-D-FIFO、P-D-HELD） | 观察 D `valid && ready` 上升沿的有序交付、背压稳定、回绕和第二拍优先。比较首拍与第二拍身份及有效字段，区分两个可辨数据半块和关键字顺序。 | 首拍仅 valid、首拍 fire、E 清账和第二拍 fire 是独立事件。后续需在两种关键字次序下对照同 sink E、无 E、异合法 sink E，确认等待期零消费并在恢复 ready 后逐项结清。 |
| E 跟踪与 B 地址比较（P-E-TRACK） | 观察已接受任务对应的槽状态、set/tag 查询、定向清除和后续复用，检查无关槽稳定。正常 E 场景按候选父级协议从实际 D 首拍 fire 获取完整 sink，并独立比较 D 身份和槽状态。 | E 入口无局部 ready。上游负责 E 路由及有效历史。提前 E、高位别名和同槽压力另列诊断。叶级 B 输出能证明比较结果，SourceB 释放资格、实际 Probe 传输及客户端端到端行为由父级取证。 |
| 本地预取 H（P-PREFETCH） | 分别采样空直通、空且阻塞后的停车、积压、同拍入出、排空和空选择。D/H ready 独立，分别对账实际消费。 | H 同拍直通易被边沿后单通道采样漏掉。本地预取消费端负责 ready；H 的通知语义范围限叶级事件。 |
| 资源屏蔽（P-ADMISSION） | 在可重建的占用历史下观察 A/C/MSHR 公开比较，隔离 D/E/H 贡献，核对 valid 限定、同时分类与门限邻点。B 独立按有效地址匹配观察。 | RTL 在阈值等号触发，发布意图的转述使用“超过”。等号期望及父级满边界/阶段并发历史仍 OPEN。ReqArb/MainPipe 承担屏蔽消费和实际准入。 |
| 复位和取消（P-RESET） | 在输入隔离条件下用空闲和忙态对照观察公开有效和跟踪清理，确认旧 D/H/E 义务按合同取消、释放后新身份正常完成。 | 环境须撤销 task/E/阶段 valid 并隔离旧 E。H 直通可跟随复位窗口中的输入，未定义为应归零的无效载荷及 RAM 字节不作正确性预期。闭包没有单独 flush/replay 端口。 |

## 端口方向、采样及责任交接

方向以 GrantBuffer 为参照。下表依据锁定 `inputs/rtl/GrantBuffer.sv:46–224`。合法历史的来源是锁定的本地补充规格 `inputs/docs/grant_buffer.md:6–16,33–48`，其中的源码定位用于追查实际生产者和消费者。当前闭包只含 GrantBuffer 及其队列、RAM。

| 边界 | 实际信号与位宽 | 资格、采样和责任 |
|---|---|---|
| 时钟与复位 | 输入 `clock`、`reset` 各 1 位 | 工作状态在 clock 上升沿推进。reset 高有效异步断言，见顶层 407–465 行、任务队列 172–186 行、数据队列 63–77 行和 H 队列 64–78 行。RAM 没有复位口，正沿写、连续读。复位期间隔离 task、E 和阶段 valid，再由集成层隔离旧会话。 |
| MainPipe → task | `io_d_task_valid` 和 `io_d_task_bits_*` 均为输入。数据 512 位，主任务 `opcode[3:0]`、`param[2:0]`、`size[2:0]`、`sourceId[7:0]`、`channel[2:0]`、`set[9:0]`、`tag[29:0]`、`off[5:0]`、`vaddr[43:0]`。`mergeA`、`fromL2pft`、`isKeyword`、`denied`、`corrupt` 各 1 位。合并任务 opcode、param、sourceId、isKeyword 分别为 3/3/8/1 位。 | 入口没有 ready。在已确认父级预算且字段合法时，把该上升沿的 valid 和输入快照记为一个任务。MainPipe 提供回应任务、地址及数据，ReqArb/MainPipe 为后续实际到达预留资源。未证明预算的 valid 只说明送达端口。 |
| D → 上游 D 接收方 | 输入 `io_d_ready`。输出 `io_d_valid` 和 `io_d_bits_{opcode,param,source,sink,denied,echo_isKeyword,data,corrupt}`，依次为 4/2/8/8/1/1/256/1 位。 | 只在复位外的上升沿采到 `io_d_valid && io_d_ready` 才记录 `D.fire`。接收方提供 ready，消费每个实际接受拍。MissQueue 的 Grant 接收及 E 生成见锁定香山 `MissQueue.scala:1025–1028` 的出处说明。 |
| 上游 GrantAck → E | `io_e_valid` 和 `io_e_bits_sink[7:0]` 均为输入，叶级无 E ready。 | 父级负责 E 路由。本文的叶级 `E.fire` 专指复位外的上升沿实际采到 `io_e_valid` 及完整 sink。父级 E 接口若有握手，需在其切点另采 valid/ready 和路由结果。 |
| H → 本地预取消费者 | 输入 `io_prefetchResp_ready`，输出 `io_prefetchResp_valid`，各 1 位。 | `H.fire` 为复位外上升沿的 valid 与 ready 同时为高。H 可从本拍入口组合直通，采样须包含推进前的 H 状态。消费者提供 ready 并完成叶外归属，接口无载荷和身份字段。 |
| ReqArb 查询 / GrantBuffer 状态反馈 | 输入 `io_fromReqArb_status_s1_{sets,tags}_1`（10/30 位），无单独查询 valid。四项 `io_pipeStatusVec_{1..4}_{valid,bits_channel}` 为输入（每项 1/3 位）。输出 `io_toReqArb_blockSinkReqEntrance_block{A,B,C}_s1`、`io_toReqArb_blockMSHRReqEntrance` 各 1 位，另有 16 项 `io_grantStatus_{0..15}_{valid,set,tag}`，每项 1/10/30 位。 | 屏蔽为组合反馈。E 槽状态在接受沿更新，只对有效槽比较地址。ReqArb/MainPipe 消费资源反馈并做实际准入，SourceB/父级承接 Probe 资格寄存和传输。叶级没有实际 Probe 或上游准入的握手端口。 |

## D 首拍、E 确认与第二拍的合同

`inputs/docs/grant_buffer.md:14–16` 明确要求按各通道资格进展，并让 E 使用实际收到的合法 sink。第 37–41 行把本配置的首拍资格定位到公开昆明湖 V3 MissQueue 和锁定香山 `MissQueue.scala:1025–1028` 的 `mem_grant.fire`、sink 采样及 `w_grantfirst`。第 42–48 行用公开 GrantBuffer 说明第二拍优先，并以锁定 XSCache `a041f0750e8aa2a831298977e3fac3fbdde7c93b` 的 `coupledL2/GrantBuffer.scala:194–217,267–290` 定位 D 保持和 E 清账。当前以该本地合同限定叶级场景。首拍触发的具体消费者实现与一般 TileLink 时序的适用范围另按交接出处复核。 阶段 15 采用锁定 `operator_inputs/grant-buffer-parent-and-tilelink-evidence-public-292ba8ef6.md:3–31` 的 Correction 确定叶级预期。昆明湖 v3 MissQueue 设计把首个 D 接受作为 GrantAck 资格，把末拍接受作为 refill 完成。锁定 MissQueue.scala 807–817、831–838、1025–1028 行绑定这些事件。TileLink 1.8.1 §9.3.9 提供 E 的 sink 身份与序列化依据。实际集成 DCache 背压和消费者义务继续取证。

| 历史 | 应记录和独立校验的事件 |
|---|---|
| 首拍仅 valid 且背压 | 对尚无首拍接受历史的合法 Grant/GrantData，逐沿确认 `D.valid=1,D.ready=0`，D 接受计数保持为零，候选 FIFO 首拍及公开有效字段等待。即使已观察到 D sink 或已分配 E 槽，该历史仍无该事务的合法 E 资格。错把 valid 或预测槽号当已接受首拍，用 checker 差分或有来源许可的诊断对照。 |
| 首个合法 D 接受沿 | 在实际第一次 `D.fire` 的上升沿，将完整 8 位 D sink、opcode、source、有效数据和事务 UID 关联。用合法入口及独立 FIFO 历史先核对 D 拍的响应归属和字段，再将观测 sink 加入 E 可用历史。单拍无数据 Grant 到此结清 D 交付义务，仍有独立 E 义务。多拍 GrantData 还欠第二个已接受 D 拍。 |
| 第二拍背压期间接受合法 E | 首拍 `D.fire` 已发生，D 第二拍 `valid=1,ready=0`。实际 `E.fire` 时用采到的完整 E sink 查此前已接受、尚未确认且属于当前复位世代的 Grant 历史，核对 UID 和预期槽。沿后只目标槽的有效性被解除，其他槽按同拍合法输入独立更新。比较第二拍所有公开有效字段与等待前一致，D 消费计数仍不变，后续 D 项继续排队。B 查原地址只在没有其他同地址有效槽时随之解屏蔽。若槽在等待窗后续被合法复用，按新的 UID/代际登记，原保持拍仍须交付。 |
| 恢复 D ready | 原第二拍须先实际 `D.fire` 一次，以原响应身份、sink 和正确的另一个数据半块交付，随后按序消费排队项。无 E 时 D 仍可完成且目标 E 账保持未结。另一个已有合法首拍历史的 sink 的 E 只解除其自身槽。两种 isKeyword 取值均需这个对照。D 和 E 各自对账到接受、取消或明确未偿义务。 |

这里登记的是待观察的历史和判据。锁定 RTL 的静态锚点包括 318–329、384–390 行的 FIFO 选择和保存资格，468–563 行的 E 清槽，564–577 行的保持更新，以及 986–1008 行的 D 公开选择。它显示入口分配、D 首拍接受、E 清槽和 D 第二拍接受是四个事件。叶级 E 解码未检查首拍历史。RTL 以沿前有效位选择空槽，无空槽时索引落在槽 15。同沿强造同槽分配与 E 清除时，清有效位优先，地址仍可写入。此静态边界只用于诊断，分配预算不能依赖同沿释放沿前满槽。可辨后续项、两个不同且仍有效的 sink，以及可辨高低半块用于暴露误归属。实际 D sink 用于建立真实 E 路由刺激，D 的响应身份和槽映射仍要用独立入口历史与槽预期分别比较。

## 比较器、有效相位与完成约定

检查点的 `source_anchors` 中，“补充规格”指 `inputs/docs/grant_buffer.md`，“RTL”指锁定的 `inputs/rtl/GrantBuffer.sv`，“RTL2Spec”和“质量复核”分别指 `inputs/rtl2spec/GrantBuffer_design_document_zh.md` 和 `inputs/rtl2spec/GrantBuffer_document_quality_review.md`。任务 FIFO 和 H 队列分别指锁定的 `Queue16_GrantQueueTask.sv` 和 `Queue10_GrantBuffer_Anon.sv`。“TileLink 交接”指下文带摘要的本地交接副本。每个点沿用所属要求的依据等级，来源中的 RTL 和 RTL2Spec 候选规则可用于可复现的实现观察，独立正确性仍按各条待取证分界。

- **先采样，后更新。** 单一时钟执行器在每个上升沿前采齐入口、D/E/H、四阶段和查询。沿前稳定值与推进边沿组成事件记录，沿后再稳定并采槽和反馈。缺信号、位宽不符或采样断档直接报设施错误。禁止由沿后 D.valid 推回该沿已经消费，或只观察正在等待的通道。
- **按身份和有效性比较。** 入口记录不可变 UID 和复位世代，另存响应期望和候选槽账。完整实测 D sink 只用于后续合法 E 驱动及接受关联。比较器按独立入口记录检验 D 响应身份，按槽账核对定向副作用。E 刺激的目标 UID 取自路由计划，物理 E 口仅有 sink，另一个仍有效的合法 sink 是其自身的确认。复用相同的 8 位 sink 后，单靠叶级引脚无法区分迟到的旧 E 和新 E。世代突变对照使用带路由历史的记录，父级须证明隔离旧会话。D 背压期间比较已知有效字段，无数据 D 的 data、失效槽残留 set/tag 以及 H 的缺失身份按实际合同限域。
- **逐义务收尾。** 记录 D 各拍、测试计划要求的 E 确认和 H 事件，各自标记已观察、已比较、按复位取消或仍欠。场景明确让对端恢复 ready 和安排合法 E，以场景释放时刻、待交付拍数和有限尾部观测设运行预算。超时保留首个未结 UID/拍号/事件。合法无 E 对照应明示预期未结 E 账，确认 D 已完成且 E 在观察窗仍未清，随后按场景安排确认或登记该义务。结束检查校对重复、额外及遗漏事件，测试设施收尾保持原判定。
- **对照的归属。** 每个检查点的 `control` 指下一阶段应实现的区分性对照。负对照可在相同观察/比较路径替换一个字段、资格或消费事件，保留预期的拒绝位置及原始完整合法样本。未获协议许可的直驱单列诊断，合法通道比较以已经证实的生产前态为准。所有检查点均为设计方案，执行状态仍为待实现、待取证或待验证。

## 字段精度与缺观察

| 要求 | 源头、投影和消费边界 | 关闭所需证据 |
|---|---|---|
| `OPEN-WIDTH`，D param 与 opcode | `GrantBuffer.sv:58–60,100–102,741–757,987–994` 与 `Queue16_GrantQueueTask.sv:219–236`。MainPipe 的主/合并 param 都是 3 位，FIFO 和保持项保存 3 位，D 仅公开 [1:0]。合并 opcode 为 3 位并零扩展到 4 位，主 opcode 是 4 位。 | MainPipe/MSHR 与 D 接收方按合法 opcode 给出 param 高位可达性、合并 opcode 编码及 D 消费宽度。提供消费者扩展/重构的证据，或增加父级观察。低位相同且高位不同的端口探针只能检出投影事实。 |
| `OPEN-WIDTH`，sink 与地址域 | D/E 端口均为 8 位。D 任务的槽号由 4 位索引零扩展，E 的清除只解码 [3:0]。跟踪和查询公开 10 位 set、30 位 tag，取自主任务。见 `GrantBuffer.sv:287–317,468–563,729–740,945–957,993–994,1020–1052`。 | E 路由和 D 接收端给出 sink 的命名空间、所有高位的路由规则及复位世代隔离。ReqArb/SourceB 给出完整地址到切片内 set/tag 的映射。保留高位别名为诊断，正常 E 用完整实测 sink。 |
| `OPEN-OBSERVATION`，size 和任务元数据 | MainPipe 提供 size、off、alias、vaddr 及 meta 等字段。虽有队列接线，26 位任务 RAM 仅写入 isKeyword、opcode、param、sourceId、denied、corrupt 和 grantid。E 地址另存，D 无 size 输出。见 `GrantBuffer.sv:49–148,724–764,986–1008` 和 `Queue16_GrantQueueTask.sv:212–237`。 | 由 Slice/D 接收方逐项确认 size 及必要元数据是否由其他位置固定、重建或消费，给出实际绑定和消费者证据。叶级样本只比较可见且有语义的字段，缺失部分保留未证明。 |
| `OPEN-OBSERVATION`，H 归属、内部计数与握手 | H 只公开 valid/ready。E 无局部 ready。D/H 队列计数、真实父级接纳与释放均无独立叶级输出。可用受控占用历史、D/H 握手及公开槽状态检查事件数和部分间接效应。 | 预取接收方提供通知的实际匹配方式或观测点。ReqArb/MainPipe 和 D/E 路由方提供已接受/发出的边沿与身份，必要时增加父级观察。单个 H 事件不能证明具体预取请求的端到端完成。 |

## 历史任务与复用线索

| 历史资料 | 已尝试的读取与诊断 |
|---|---|
| `legacy-master/8800-handoff-contract-notes-2026-12-11.md` | `ReadTextFile` 对绝对路径返回 `must be relative to the workspace; absolute paths are not allowed`，对 `../../8800-handoff-contract-notes-2026-12-11.md` 返回 `is not within the workspace`。 |
| `legacy-master/task-000096/workspace` | `PathList` 对绝对路径返回 `must be relative to the workspace; absolute paths are not allowed`，对 `../../../ucagent-goucheng-master-public-292ba8ef6/task-000096/workspace` 返回 `is not within the workspace`。`ReadTextFile` 读取该目录下的候选 `ut_project/workspace.json` 遇到同样的路径限制。 |

本阶段在工作区读到两份新增只读交接副本。上表保留外部原路径的历史诊断。Master 对外部 `grant-buffer-tilelink-handoff-2026-12-11.md` 的绝对路径收到 `must be relative to the workspace`，对向上跳转的 `../../` 路径收到 `is not within the workspace`。本次工作区内的读取结果如下。

| 可读副本 | 已核对内容和适用范围 |
|---|---|
| `operator_inputs/legacy-handoff/grant-buffer-tilelink-handoff-2026-12-11.md:3–7`，SHA-256 `5be3ddd4ad3839d3b419a77ba1d2c69e0b239a2c2d3eb6bc0b120bd73dbcda2c` | 基线和任务号匹配。第 5 行指向 SiFive TileLink Specification 1.8.1 §4.1、§§9.3.7–9.3.9 和表 40，概述 ready/valid 接受、Grant/GrantData 到 GrantAck 的 sink 身份和多拍对账。第 7 行建议用完成 D 交付作为确认对照，未给出本地第二拍停顿窗口的最早 E 资格。该窗口由 `inputs/docs/grant_buffer.md:37–48` 的 MissQueue 和 GrantBuffer 线索单独支撑。交接明确本地 task 生成、mergeA、队列仲裁、Slice 消费和配置复位仍要另取证。工作区未找到协议 PDF 或独立原文。 |
| `operator_inputs/legacy-handoff/8800-handoff-contract-notes-2026-12-11.md:3,11,13–15`，SHA-256 `71d5430e27b21eb739332bc7bded3eaf8d0d06b0ae1115b35c73d422a9d3e63b` | 对应 `public-292ba8ef6 / DefaultConfig`、XSCache 锁定提交及 task-000096 → task-000023 的专用索引。指明 GrantBuffer.scala 与 Slice.scala 的交接范围及多拍/真实 sink 优先项。历史索引已读，task-000096 的实现、精确节点、签名运行原件与 OPEN 原文仍缺可读副本，复用前逐项核验。 |

后续 `ut_project/docs/spec/verification/grant_buffer.md` 的 D 首拍、E 身份和第二拍并发场景引用 `operator_inputs/legacy-handoff/grant-buffer-tilelink-handoff-2026-12-11.md:3–7`（见 §4.1、§§9.3.7–9.3.9、表 40 的出处及范围）、`inputs/docs/grant_buffer.md:14–16,37–48`（本地握手/实际 sink、MissQueue 首拍和 GrantBuffer 保持行为）以及锁定 RTL 的各观察点。新增交接文件不在启动盘点的三份原件内，作为查证索引使用。取得适用规范原件和配置证据后按现有来源锁定流程纳入并重启，再复核 `OPEN-TILELINK-HANDOFF` 和受影响场景。当前测试、签名和覆盖由 8801 自己取得。

当前可定位的复用候选来自本地 RTL2Spec 的验证架构与附录 E，以及 `guide_doc/ut_environment.md`。Agent 的事务提交与等待、Driver 的 task/E/查询写入和两路 ready 调度、Monitor 的同拍快照、Model 的 D 有序历史/H 事件账本/E 地址跟踪均可作为后续接口审查的切入点。场景线索包括 `CASE-D-HELD` 的两种关键字与三类 E 对照，`CASE-E-TRACK` 的 set/tag 近失配、异槽并发和复用，`CASE-E-DIAG` 的提前/别名诊断及合法同路径对照，`CASE-D-FIFO` 的回绕和满前态，`CASE-PREFETCH` 的空直通/停车及积压，`CASE-CAPACITY` 的六组邻界，以及 `CASE-RESET` 的忙态新旧身份隔离。实现或用例若取得历史原件，采用前须重新核对本基线端口、采样相位、合法历史、独立期望和有界完成。

## 来源复核记录

按 [逐行映射](../../../manifest/grant_buffer.json) 反查三份盘点文档的复合条款，再按八个行为族反查锁定端口、子模块及承接层。每个原需求均有检查点或专门的取证检查点。设计原文第 45、52 行的父级消费边界由 `CK-CONSUMER` 承接，配合 `CK-PROBE`、`CK-PARENT-ADMISSION` 和叶级各通道比较。TileLink 原件待查事项 `CK-TILELINK-SOURCE` 指向盘点外的只读交接副本，仍可经上表追到出处和摘要。

复核以原文的独立承诺为单位。设计原文第 326、344、375–379、774–778 行的先前实际 D 接受、E 路由、E 定向清槽、第二拍有效保持和恢复后交付，由不同的比较和完成步骤核对。第 238–258 行的算式和等号仅保留为当前实现观察，阶段历史和独立规则分别由 `CK-PARENT-ADMISSION` 与 `CK-CAPACITY-EQ` 关闭。第 615 行的复位槽地址零值已登记为可观察实现结果。加上无效槽地址正常比较时的有效位限定，复位观察和清账后的残留值具有各自适用相位。

两个 confirmed 要求仍限定在启动锁定补充规格第 14–16 行的 D 握手和合法 E 使用实测 sink。其余九条 inferred 和八条 open 仍按各自的来源与下一步处置。固定当前工程的覆盖门槛。来源映射中的历史静态签核、用例计划和缺失原件，均有其原始任务范围。

## 后续实现与 6.2 前置条件

- `transactions` 定义任务、独立 UID、D 拍、E 确认、H 事件和查询快照。 `env` 绑定当前 native 端口，由 Agent 提供事务、等待与复位接口，Driver 独占输入写入，Monitor 汇总同拍入口和 D/E/H 事件，再观察更新后的公开槽与屏蔽状态。优先复用 Toffee 的 Driver、Monitor、Scoreboard 和 Execution，由单一时钟执行器推进。
- `model` 从适用合同和已接受的输入历史生成独立预期，以事务身份而非物理槽作为账本主键。 `checker` 比较有效字段、等待稳定、空选择、资源查询和禁止副作用，逐 UID 核对接受、交付、取消和未偿义务，有限时间内完成并检查额外输出。实际 D sink 用于模拟合法 E 路由，比较时仍独立检查 D 的身份及 E 副作用。
- `coverage` 对同一观察快照记录到达和实际比较，功能采样以事务、历史、边沿和判定为据。 `tests` 只用事务 API 描述场景、断言目标及完成条件，物理端口绑定集中在 env。
- 6.2 开工前以届时实际 `ut_project/workspace.json` 复核 schema2 路径，在同一计划授权唯一工程根 `ut_project/conftest.py` 及确切环境入口（当前为 `ut_project/env/__init__.py`）。构建步骤先取得当前登记配方与输入匹配的 native 包。根 fixture 以请求 seed 构造实际 DUT（当前任务默认 1），在首次推进前调用 `toffee_register_dut(dut)`，然后从环境入口调用可复用的 native reset/idle。正常、初始化异常及场景异常路径均须收尾，按组件/Execution、backend、DUT 顺序清理，确保原生实例 `Finish()` 并保留首错；正常场景另显式结清记分板完成义务。两处工程文件目前待建，由后续阶段落实。

## 覆盖、未决条件与退出约定

**覆盖门槛。** 原生行覆盖 ≥99%、分支 ≥99%、翻转 ≥90%，以当前完整签名运行的实际 native 计数器衡量。正权重 Toffee 功能组、覆盖点、交叉各默认 100%，仅使用验证合同明确规定并可追溯的功能目标例外。缺失的度量、未命中的合法样本、缺观察与有依据的不适用分别记录，保留必验场景和缺口审阅。原生达到阈值与功能覆盖达标分别核对，命中与比较证据分别对账。

| 未决条件 | 影响、承接及关闭证据 |
|---|---|
| `OPEN-PARENT-ADMISSION` | 影响满边界并发、在途计数可达性和无损准入。由 MainPipe/ReqArb 负责人提供锁定版本的准入合同或集成轨迹，重建屏蔽到真实准入及资源占用，并补合法邻界比较。 |
| `OPEN-PROBE` | 影响父级 Probe 放行和实际传输，叶级 B 对照仍可规划。由 SourceB/集成负责人提供释放资格寄存和 B valid/ready 的父级证据。 |
| `OPEN-CAPACITY` | 影响 16/16/10 与 15/15/9 等号处的正确性判定。由设计负责人明确发布措辞、比较运算与适用配置，以合法阈值减一、等于、加一的对照复核。 |
| `OPEN-LEGAL-DOMAIN` | 影响 opcode、mergeA/fromL2pft、错误字段、channel 和 E 历史分箱。由相应 producer/consumer 负责人提供适用的版本化编码、组合和时序许可，复核代表性合法及非法对照。 |
| `OPEN-WIDTH` | 影响 param 高位、合并 opcode、sink 命名空间和切片地址精度。见字段精度表的生产者、路由与消费者关闭证据。 |
| `OPEN-OBSERVATION` | 影响 D size、必要元数据、H 归属与直接接受观测。以消费者接线、集成观测或独立不适用证明关闭。 |
| `OPEN-CONSUMER` | 影响 D 重组与实际完成、E 路由、H 消费和复位世代。由绑定的各层消费者提供对应的逐身份集成证据。 |
| `OPEN-TILELINK-HANDOFF` | 影响通用协议条款的原文确认及其适用范围。采用历史与复用章节给出的精确交接引用，在独立原件纳入启动输入后再核对。 |
| `OPEN-EXECUTION` | 8801 本阶段尚缺真实构建、冒烟、功能比较、两类覆盖和当前签名运行。由后续验证阶段补齐；原文中断言编译与 formal 的 Unrun 同样保留，分别引用实际产物后才可关闭各自范围。 |

**报告交付。** 全流程按授权范围交付实际状态。后续以登记配方的 `BuildToffeeDUT`、真实 `RunToffee` 完整运行、两类覆盖和原始运行记录为依据，核对当前配方、构建输入及包文件身份、当前签名回执、真实 seed、精确 nodeid、比较结果及缺口。已有 FAIL、ERROR、UNCERTAIN 和独立规格 OPEN 如实保留。合法输入下真实 FAIL 保留反例、分类和证据；设施 ERROR 优先修复并复验；已执行但依据不足的结果可记 UNCERTAIN，未运行或不可观察的条目列入未完成范围。报告允许披露未完成范围及其关闭依赖，分别列出构建、冒烟、执行、覆盖和硬件判定。

**硬件接受。** 当前配置的所有必验叶级要求须有独立依据、合法激励、可观察响应的实际比较、有界完成和必要的成对控制。须达到上述两类覆盖目标，并核对当前输入、构建、种子、节点与同轮签名证据。真实设计 FAIL、影响必验范围的 ERROR、UNCERTAIN、未完成义务、覆盖缺口或 OPEN 阻塞相应接受结论。父级准入和 Probe 集成由登记的承接层独立取证。当前验收范围为设计主规格和检查方案的静态审查。

```yaml
kind: design
dut: grant_buffer
behavior_groups:
  - id: G-INGRESS
    behavior: 生产任务到 D、E 跟踪或本地 H 的分流资格
    source: inputs/docs/grant_buffer.md#L6-L16
    responsibility: 叶级按合法入口记录 D、E 分配或 H 资格，保持未选路径无对应事件。MainPipe/MSHR 提供编码和互斥许可，ReqArb 保证入口预算。
    requirements: [P-INGRESS, OPEN-LEGAL-DOMAIN]
  - id: G-D-FIELDS
    behavior: 主任务与 mergeA 的 D 身份、数据和错误语义
    source: inputs/docs/grant_buffer.md#L24-L25
    responsibility: 叶级比较有效 D 字段及公开投影，MainPipe/MSHR 与 D 接收方承担高位、meta 和错误字段适用性的独立取证。
    requirements: [P-MERGE-ERROR, OPEN-WIDTH, OPEN-OBSERVATION]
  - id: G-D-DELIVERY
    behavior: D 的实际接受、有序缓冲及第二拍优先
    source: inputs/docs/grant_buffer.md#L26-L27
    responsibility: 叶级对账单拍与多拍 D.fire、等待与实际恢复，关注关键字顺序和 E 清账期间第二拍独立保持。上游接收方承担重组和消费。
    requirements: [P-D-FIRE, P-D-FIFO, P-D-HELD, OPEN-CONSUMER]
  - id: G-E-IDENTITY
    behavior: 基于先前实际 D 接受的 E 身份和资格
    source: inputs/docs/grant_buffer.md#L14-L16
    responsibility: 叶级采集实际 E.fire 及完整 sink，以先前实际 D 接受史校验目标。MissQueue 首拍资格与通用 TileLink 条款各自复核，Slice 负责 E 路由。
    requirements: [P-E-IDENTITY, P-D-FIRST-ACK, OPEN-TILELINK-HANDOFF, OPEN-LEGAL-DOMAIN, OPEN-CONSUMER]
  - id: G-TRACK-QUERY
    behavior: Grant 槽的分配、定向清账、复用与 B 地址查询
    source: inputs/docs/grant_buffer.md#L27-L28
    responsibility: 叶级观察有效槽、set/tag 与 B 匹配，验证清账限定目标。ReqArb/SourceB 承接地址映射、B 释放资格和 Probe 传输。
    requirements: [P-E-TRACK, OPEN-PROBE, OPEN-WIDTH]
  - id: G-H-EVENT
    behavior: 本地预取通知的直通、停车和有序事件义务
    source: inputs/docs/grant_buffer.md#L24-L29
    responsibility: 叶级同拍采样并对账 H 事件数与独立背压。预取消费者承接事件归属和请求完成。
    requirements: [P-PREFETCH, OPEN-OBSERVATION, OPEN-CONSUMER]
  - id: G-RESOURCE
    behavior: D/E/H 占用和有效在途项形成 A/C/MSHR 屏蔽
    source: inputs/docs/grant_buffer.md#L30-L44
    responsibility: 叶级观察六个资源门限邻点及有效限定的分类。门限等号规则由设计负责人确认，准入预算与真实推进归 ReqArb/MainPipe。
    requirements: [P-ADMISSION, OPEN-CAPACITY, OPEN-PARENT-ADMISSION]
  - id: G-RESET
    behavior: 复位隔离 D/H/E 的跨世代义务
    source: inputs/docs/grant_buffer.md#L31
    responsibility: 叶级核对控制状态清理、旧事件隔离和新历史恢复，父级负责复位窗口输入与旧 E 隔离。
    requirements: [P-RESET, OPEN-CONSUMER]
requirements:
  - id: P-INGRESS
    statement: 在已核实的生产许可下，把主任务分流到普通 D FIFO、独立的本地预取 H 路径及相应的 E 跟踪。无资格的路径保持无对应事件。
    precondition: 复位已释放，MainPipe 按当前配置发出有效且预算足够的任务。普通响应、合并响应、非本地 HintAck 及本地预取 HintAck 需有对应的合法生产历史。
    observation: 对账任务 UID、有效 D 拍、H 事件数和 grantStatus。静态入口选择见 GrantBuffer.sv 318–319、387–390、979–984 行。原始 opcode 为 2 且 mergeA、fromL2pft 同时成立可触发两个路径，生产可达性待查。
    timing: 入口在上升沿取样，D/E 的入口状态在沿后可见。H 可在入口同拍进展。
    source: inputs/docs/grant_buffer.md#行为要求时序与并发
    basis: inferred
    next_action: 核对锁定 MainPipe/Slice 的任务构造、提交、各分流资格和组合，补合法的单路径、无输出及可证明双路径对照。见 OPEN-LEGAL-DOMAIN 和 OPEN-PARENT-ADMISSION。
  - id: P-MERGE-ERROR
    statement: 按基本或合并任务选择 D 的 opcode、param、source 和 isKeyword。两路均使用共用数据及基本 denied，D corrupt 按候选规则包含基本 corrupt 与 denied。
    precondition: 仅取 MainPipe 已许可的响应 opcode、mergeA 和错误字段组合。带数据样本提供可区分的半块。
    observation: 比较真实 D 拍的公开字段和有效数据，区分基础和合并字段。静态核对见 GrantBuffer.sv 741–764、960–974、986–1008 行。param 高位和 opcode 扩展的正确性见 OPEN-WIDTH。
    timing: 入队时选定字段，等待时不重新选择。带数据的两拍均保留响应身份及错误位。
    source: inputs/docs/grant_buffer.md#行为要求时序与并发
    basis: inferred
    next_action: 取得 MainPipe/MSHR 合并依据及 D 接收方按 opcode 的 denied/corrupt、param、大小与数据有效约束，再以可区分字段作成对比较。
  - id: P-D-FIRE
    statement: D 交付以有效并被接收的拍为单位。首个接受沿以前的 valid、已呈现的 sink 或预分配槽均不能成立 D 交付历史。
    precondition: 复位外，当前响应可从合法任务接受历史归属，D 接收端独立驱动 ready。
    observation: 在实际 D.fire 对齐 UID 和完整公开字段，记录受理时间及 8 位 sink。对首拍背压的拍同时观察 valid 和 ready，确认接受计数未推进。
    timing: 仅在 valid 和 ready 同时为高的上升沿记一次接受。首个合法接受沿从实际事件求得。
    source: inputs/docs/grant_buffer.md#接口配置与合法输入
    basis: confirmed
  - id: P-D-FIFO
    statement: 预算内接受的 D 任务保持有序，任务元数据和两半数据不得错配、丢失或重复。空态无待发任务时无 D 交付。
    precondition: MainPipe 在预态有空位时提供合法任务。同拍进出、指针回绕和邻满比较使用独立可达历史，预态满强送只用于诊断。
    observation: 按入口 UID 比较 D 拍数、字段、数据和次序，观察背压、空/非空以及连续排空。任务 FIFO 与各数据 FIFO 的深度均为 16。锁定队列没有空直通，预态满时不接受写入。
    timing: D FIFO 队首在其首拍实际 fire 后出队。第二拍保持有效时延迟后续 FIFO 出队。无复位时等待本地输出资格稳定，环境恢复 ready 后核对完成。
    source: inputs/docs/grant_buffer.md#发布设计依据与边界
    basis: inferred
    next_action: 取得适用的 GrantBuffer 排队、合法近满历史及接收方背压合同，复核非满并发、首拍等待与排空。
  - id: P-E-IDENTITY
    statement: 合法 E 使用此前实际接收的同一 Grant 或 GrantData 的完整 sink。实际叶级 E.fire 必须对上当前会话唯一且尚未确认的响应历史。
    precondition: 父级路由送达叶级 E。存在该事务的实际 D 接受历史，且无复位、重复确认或过期槽代际。
    observation: 配对实际 D.fire 的响应 UID 和完整 D sink 与实际 E.fire 的 E sink，复核目标 slot 的沿后清账及无关槽状态。验证 E 刺激可复制实测 D sink，但仍须独立比较 D 归属和 E 清槽。
    timing: D 的合格接受历史在目标 E 之前，E 不等待 D ready。具体的首拍资格和第二拍并发适用条件见 P-D-FIRST-ACK 与 P-D-HELD。
    source: inputs/docs/grant_buffer.md#接口配置与合法输入
    basis: confirmed
  - id: P-D-FIRST-ACK
    statement: 锁定 Correction 支持本配置以第一个实际接受的合格 D 拍建立 GrantAck 资格，下一沿起可在叶级 D2 背压时送对应 E。首拍仅 valid 且背压时，当前事务没有合法 E。
    precondition: 锁定配置下由 MissQueue 消费、需要 E 的合法 Grant 或 GrantData。无复位且已核实父级 E 路由。
    observation: 对比只有 valid 的首拍与实际 D.fire。首个接受沿记录 UID 和完整 sink，随后的实际 E.fire 对该历史核对。提前或错 sink 使用 checker 差分或已获许可的诊断对照。
    timing: 在首拍接受后的合格 E 采样沿才可清账，首拍尚无先前接受历史的同沿 E 不计入该事务的合法场景。无固定的 D 到 E 周期数承诺。
    source: inputs/docs/grant_buffer.md#发布设计依据与边界
    basis: inferred
    next_action: 利用锁定 Correction 第 3–31 行做叶级首拍后 E 检查。集成 MissQueue 背压、Slice 实际交付及消费者完成义务另取同一 UID 轨迹。结合 OPEN-TILELINK-HANDOFF 复核独立通用条款范围。
  - id: P-D-HELD
    statement: 合法带数据响应的第一拍接受后，保持剩余半块和原响应字段并优先送第二拍。候选规则按 isKeyword 为 0 时先低后高，为 1 时先高后低，E 清槽期间 D 保持及交付义务独立。
    precondition: 已比较合法 GrantData 的首个 D.fire 和实测 sink。第二拍背压，存在可辨后续任务。异 sink 对照先建立另一条独立的合法未确认 D 历史。
    observation: 以同 sink E、无 E 和异合法 sink E 三组对照核对等待期间第二拍 valid 及全部有效字段、零 D 消费、目标/无关槽与 B 查询。恢复 ready 后逐身份比较原第二拍恰交付一次及后续 FIFO 顺序。
    timing: 首拍 fire 后保存，第二拍最快在下一上升沿 fire。E 在自己被接受的沿释放目标槽，第二拍等待一直由 D ready 决定，保持项在自身 D.fire 或复位时结束。
    source: inputs/docs/grant_buffer.md#发布设计依据与边界
    basis: inferred
    next_action: 核对公开 GrantBuffer 的第二拍优先、MissQueue 首拍确认、锁定 XSCache GrantBuffer.scala 194–217、267–290 行及消费者对关键字/半块的约束，再执行两种顺序乘三类 E 对照。
  - id: P-E-TRACK
    statement: 候选叶级规则对具资格的入口分配沿前最低空槽，保存主任务 set/tag 并随 D 交付 sink。合法 E 定向清有效位，B 查询仅匹配同时 set、tag 相同的有效槽。
    precondition: 合法任务合规分配且有沿前空槽，实际 E 与已接受 D 历史匹配。满时强送、过早 E、高位别名和无合法历史的同槽并发只作诊断。
    observation: 比较 16 个公开槽有效状态、有效地址、同地址与 set/tag 近失配、定向释放及后续复用。有条件的同拍分配和确认作用于不同槽，其他有效地址保持。
    timing: 入口已分配状态可早于 D 首拍，E 在实际接受沿清账，B 输出按当前地址和槽有效性组合更新。
    source: inputs/docs/grant_buffer.md#行为要求时序与并发
    basis: inferred
    next_action: 核对 GrantBuffer 槽分配及查询合同、父级 E 路由和重复地址合法性。逐槽比较实测 D sink，保留 OPEN-PROBE 的父级义务。
  - id: P-PREFETCH
    statement: H 独立传送本地预取完成的无载荷事件。在有预算的历史下，每个事件在 H.fire 交付一次，等待、积压及排空均独立于 D/E。
    precondition: 合法本地预取 HintAck，H 存储有预算。非本地 HintAck 和允许的普通 D 对照按各自生产合同。
    observation: 核对入口同拍空直通、空且阻塞后的停车、非满并发进出及排空的 H 握手数量。独立观察 D/E 的禁止副作用，叶级无单个 H 载荷和 UID。
    timing: 空且 ready 的直通可在入口当拍消费。阻塞时随后保留事件，直至 H 接受。预态满时即使同拍消费也不接新写是静态观察。
    source: inputs/docs/grant_buffer.md#发布设计依据与边界
    basis: inferred
    next_action: 取得本地预取生产资格、事件语义和消费对应。用独立事件计数与握手作叶级比较，归属证明由消费者承接。
  - id: P-ADMISSION
    statement: 叶级返回 A/C/MSHR 的资源屏蔽并独立返回 B 地址屏蔽。锁定实现以 D FIFO 项数、有效 E 槽数、H 积压为基数，加四个有效限定的阶段贡献。D 用 bit0 或 bit2 按阶段计一次，E/H 用 bit0。
    precondition: 阶段输入及存储占用可从可核对的合法父级历史重建。单资源邻界比较时其余资源低于相应门限。
    observation: A 看普通 D/E/H 的或，C 看普通 D，MSHR 看三种前瞻比较的或。D 保持项独立于 FIFO 计数，B 地址命中见 P-E-TRACK。RTL 观察为普通 16/16/10、前瞻 15/15/9 在等号即屏蔽。
    timing: 相关接受沿更新占用。阶段输入和槽/队列状态变化后，组合反馈在同周期可观察。
    source: inputs/docs/grant_buffer.md#发布设计依据与边界
    basis: inferred
    next_action: 用合法隔离历史分别核对六组邻点，取得阶段编码和准入规则，按 OPEN-CAPACITY 确认等号。超物理深度的组合比较须有真实在途贡献。
  - id: P-RESET
    statement: 复位隔离旧 D 等待拍、FIFO、H 积压及 E 账。恢复后仅按新历史收发，不遗留旧事务的有效交付债务。
    precondition: 空闲和忙态分别建立。复位窗口撤销入口、E 和阶段 valid，父级隔离旧会话的迟到 E，再使用不同的新身份。
    observation: 观察 D/H valid、E 槽 valid、资源与 B 反馈，以及复位释放后第一笔新实际交付。H valid 可跟随当前 H 类输入组合直通。无效载荷及 RAM 残留不比较为零。
    timing: clock 上升沿推进工作状态，高有效 reset 断言可异步清控制资格。恢复在解除后由首个合法上升沿开始。
    source: inputs/docs/grant_buffer.md#行为要求时序与并发
    basis: inferred
    next_action: 核对配置复位和父子隔离合同，保存空闲、忙态和恢复的新旧身份对照。父级时序和实际旧 E 隔离见 OPEN-CONSUMER。
  - id: OPEN-WIDTH
    statement: D param 从 3 位裁为 2 位、合并 opcode 的扩展、D/E sink 高位与切片地址域的语义正确性待证明。
    precondition: 生产者可发出有区别的语义值，或者路由需区分相同低 4 位的源域。
    observation: 对齐主/合并字段、公开 D 低位、完整 D/E sink 与有效槽地址。单独标记不能经叶级恢复的高位信息。
    timing: 从输入取样经 D 拍接受到后续 E 路由及 B 查询分别对账。
    source: inputs/rtl/GrantBuffer.sv#L741-L764
    basis: open
    next_action: 由 MainPipe/MSHR、D 接收方、ReqArb/SourceB 与 E 路由负责人提供合法位域、未使用位证明、重建映射或新增父级观测。详见字段精度与缺观察。
  - id: OPEN-OBSERVATION
    statement: 缺少 D size、部分任务元数据、单项 H 身份、队列计数和父级具体消费握手的直接叶级观察。仍需区分必要但不可见字段与有依据的本层投影。
    precondition: 场景涉及 D 字段完整性、H 归属、占用推断、或端到端接收。
    observation: 叶级可读 D 的公开字段、H 事件数、E 槽及屏蔽。对语义要求需要且端口缺失的字段，记录父级消费者的观测位置。
    timing: 对齐叶级接受沿、组合反馈及父级完整交付沿。
    source: inputs/rtl/GrantBuffer.sv#L149-L224
    basis: open
    next_action: 由 Slice/D 接收方与本地预取消费者提供 size 和元数据的接线、归属或独立不适用证明。必要时提供可绑定的父级端口和时序轨迹。
  - id: OPEN-CAPACITY
    statement: 发布措辞称超过门限，锁定 RTL 在普通 16/16/10 和 MSHR 前瞻 15/15/9 的等号位置已屏蔽。等号的规范期望待确认。
    precondition: 通过合法历史逐资源使比较基数在阈值减一、等于、加一，其他资源保持隔离。
    observation: 分别比较 A、C、MSHR 的本地结果，区分普通与前瞻三个资源的每个邻点。
    timing: 对稳定的同拍组合反馈判定，标出计数变化所在的接受沿。
    source: inputs/docs/grant_buffer.md#发布设计依据与边界
    basis: open
    next_action: 设计负责人确认发布 GrantBuffer 措辞、阈值、等号规则及适用配置，再用锁定 RTL 和合法父级邻界历史复核。当前保持冲突记录。
  - id: OPEN-PARENT-ADMISSION
    statement: 叶级反馈到 ReqArb/MainPipe 的实际准入、流水预算和满边界无损行为待证明。
    precondition: 父级存在竞争、在途项或预态近满。不同资源可在同一拍占用或释放。
    observation: 需要父级请求的实际接受、四阶段 valid/channel 及最终送达任务。同向核对 A/C/MSHR 屏蔽和 D/E/H 占用，叶级仅提供其中一段。
    timing: 对齐同拍组合反馈、父级仲裁/接受和跨阶段后来到的合法入口。
    source: inputs/docs/grant_buffer.md#职责与上下游
    basis: open
    next_action: MainPipe/ReqArb 负责人提供锁定 Slice 的屏蔽接线及准入合同或集成轨迹，闭合临界并发、已在途保留和上邻界可达性。
  - id: OPEN-PROBE
    statement: B 的 set/tag 组合匹配只说明叶级冲突。父级 SourceB 释放资格、保持与真实 Probe 交付待证明。
    precondition: 存在确实冲突的有效 Grant 地址，并有父级合法 Probe 待发。释放条件由目标 E 的实际接受触发或由父级合同明确。
    observation: 同时追踪 grantStatus、blockB、SourceB 的寄存释放资格、Probe 实际 B.valid 和 B.ready 以及一致的地址身份。
    timing: 分开对齐 E 清槽、叶级 blockB 组合去断言、父级资格更新和最终 B 上升沿握手。
    source: inputs/docs/grant_buffer.md#发布设计依据与边界
    basis: open
    next_action: SourceB/集成负责人提供锁定 XSCache SourceB.scala 77–95、112–116 行及父级传输证据，比较放行延迟、排序与背压。
  - id: OPEN-LEGAL-DOMAIN
    statement: MainPipe/MSHR 的响应 opcode、mergeA/fromL2pft、错误字段、阶段 channel 及 E 入口合法组合与历史仍需完整版本化许可。
    precondition: 使用带数据、无数据、本地预取、合并、错误、多槽和并发的生产历史，覆盖资格有差别的输入。
    observation: 追溯 producer 的编码、选择、互斥条件和实际发射，并与叶端接受、有效 D 字段和 E 历史对账。
    timing: 记录生产、准入、发射、实际交付及确认边沿，验证各项先后关系。
    source: inputs/docs/grant_buffer.md#接口配置与合法输入
    basis: open
    next_action: 获 MainPipe/MSHR/ReqArb 和 E 路由的锁定编码及正反前态。非法或未获许可的 opcode、组合、channel、提前或别名 E 保留为诊断。
  - id: OPEN-CONSUMER
    statement: 端到端消费者应正确消费每个挂起的有效 D 拍、路由同一响应的 E，识别 H 的本地预取归属并在复位世代间隔离旧事件。叶级可证明其边界效应，端到端责任仍待取证。
    precondition: 合法生产和接收轨迹涵盖单拍、双拍背压、预取及复位中断。父级与上游切片绑定在当前配置。
    observation: 从 D 实际接受至 MissQueue 数据重组与错误处理、E 从生成到叶端接受、H 到本地预取完成，逐身份对账。记录完整字段、消费者更新及旧会话取消。
    timing: 精确区分叶端接受、消费者完成、E 发射/到达及复位隔离的各自边沿。
    source: inputs/docs/grant_buffer.md#职责与上下游
    basis: open
    next_action: 分别由 D 接收方/MissQueue、Slice E 路由、本地预取与复位负责人提供绑定源码、实际消费者条件和集成观察，复核每段完成。
  - id: OPEN-TILELINK-HANDOFF
    statement: TileLink 1.8.1 原件和条款适用范围尚待核对。当前工作区交接副本提供通用接受与 sink 身份的出处索引，并保留本配置首拍 E 资格独立查证。
    precondition: 只将 TileLink 条款用于适用的链路消息。叶级 d_task、mergeA、仲裁、消费者及复位资格按各自证据查证。
    observation: 后续验证规格记录交接副本第 3–7 行的版本、条款及范围，另标注实际端口 D/E 采样和当前配置的 MissQueue 证据。
    timing: 复核 SiFive TileLink Specification 1.8.1 §4.1、§§9.3.7–9.3.9 和表 40 的全文语境，再用于判定多拍交付和 GrantAck 的先后。
    source: operator_inputs/legacy-handoff/grant-buffer-tilelink-handoff-2026-12-11.md#L3-L7
    basis: open
    next_action: 将可追溯的独立原件纳入启动输入并重启核对。后续验证规格引用可读交接及本地补充规格 37–48 行，标注限制、无资料的剩余条款及原件待取证。
checkpoints:
  - id: CK-INGRESS
    requirement: P-INGRESS
    stimulus: 已获许可的普通响应、非本地 HintAck、本地 HintAck 和合并任务
    observation: 合法入口 UID、各通道实际事件和沿后 E 槽
    comparison: 按生产资格对账各路径应有的接受数和无副作用。沿前采 io_d_task_valid 与原始 opcode/mergeA/fromL2pft，沿后读公开槽，并对账真实 D/H 事件。由具名上游许可给出预期路径集合。完成时排空应有各路，观察窗内无非目标事件。
    source_anchors: 补充规格 6–16、24 行；RTL 318–319、387–390、976–984 行
    control: 普通 D、获许可的预取 H 及非本地 HintAck 形成不同结果；改用合并后 opcode 做入口分类应被拒绝。双路条件无许可时留 OPEN。
  - id: CK-MERGE-ERROR
    requirement: P-MERGE-ERROR
    stimulus: 在已许可 opcode 上给主与合并身份不同值，使用可辨数据
    observation: D.fire 的 opcode、param、source、sink、isKeyword、有效 data
    comparison: 以入口历史比较所选来源和公共数据。每次 D.fire 比较 opcode[3:0]、param[1:0]、source[7:0]、sink[7:0]、echo_isKeyword、有效的 data[255:0]，并关联入口 UID。用输入侧已合法的主/合并字段样本及数据半块常量构建预期。
    source_anchors: 补充规格 25 行；RTL 741–764、960–974、986–1008 行；RTL2Spec 138–154 行
    control: 同类合法任务的两套身份不同；交换字段来源、截断 source 或改用其他 UID 的数据应失败。param[2] 和合并 opcode 语义由 CK-WIDTH 跟进。
  - id: CK-D-ERROR
    requirement: P-MERGE-ERROR
    stimulus: 分别使用合法的无错、corrupt 和 denied 组合
    observation: 首拍和第二拍的 denied、corrupt
    comparison: 比较基本 denied 与候选错误传播，覆盖可许可的差异。按合法 opcode 和字段组合比较所有有效 D 拍的 denied 与 corrupt。以候选规则比较基本 denied 和两种基本错误的并集；按 UID 结清每拍且观测无独立错误事件。
    source_anchors: 补充规格 25 行；RTL 760–764、995–1008 行；质量复核 17 行
    control: 合法无错和获许可的置位组合做对照；例如已许可的仅 denied 情形可拒绝遗漏 corrupt 传播的比较器。规范适用性及生产组合余项由 CK-INPUT-LEGAL 和 CK-CONSUMER 跟进。
  - id: CK-D-FIRE
    requirement: P-D-FIRE
    stimulus: 合法响应先背压再接受
    observation: 每沿 D valid/ready 和实际接受事件
    comparison: 只按真实 D.fire 记接受并对账 UID、拍号、完整 sink 和接受周期。复位外每上升沿先保存 io_d_valid、io_d_ready 及全部 D 字段，实际 D.fire 才比较和累加。对首拍写入世代、入口 UID、拍序、完整 8 位 sink、接受周期。
    source_anchors: 补充规格 14–16 行；RTL 329、384–386、986–1008 行
    control: 用仅 valid 的停顿与恢复后同一首拍接受作对照，拒绝 valid 计数、从预分配槽造接受史或重复计入同一沿。
  - id: CK-D-FIFO
    requirement: P-D-FIFO
    stimulus: 按预算建立可辨条目、非满并发和回绕
    observation: 每次 D.fire 的身份、有效字段和拍序
    comparison: 按独立输入顺序比较并结清，无丢失、重复或错配。以预算内入口 UID 的独立 FIFO 历史与 D.fire 拍数、字段及有效数据对账。分别使用空转非空、非满同时入出、回绕及邻满停止输入后排空，阶段结束校验序列和剩余未偿义务。
    source_anchors: 补充规格 26、42–43 行；RTL 318–329、724–974、986–1008 行；RTL2Spec 156–172 行
    control: 对可区分的两个或更多旧/新任务注入重新排序、遗漏、重放或元数据与半块错配，均应报告对应 UID。预态满强送与同拍读写诊断独立记录。
  - id: CK-WAIT-COVER
    requirement: P-D-FIFO
    stimulus: 空选择及已有合法队首但 D ready 低
    observation: 逐沿 D valid、ready 和有效字段
    comparison: 比较空态无有效以及等待期间的有效字段和接受计数稳定。空态比较 io_d_valid=0，有效等待窗每沿比较 valid 与该队首的已知字段及零 D.fire。隔离无 E 和后续任务变化条件后再放行并结清。
    source_anchors: 补充规格 26 行；RTL 329、986–1008 行；任务 FIFO 161–186、212–237 行；RTL2Spec 162–170 行
    control: 用相邻不同 UID 的合法任务和后续输入变化，拒绝等待期间 valid 消失或已有队首字段被覆盖。无效拍及无数据拍分别按字段有效性忽略。
  - id: CK-E-IDENTITY
    requirement: P-E-IDENTITY
    stimulus: 至少两个不同且尚未确认的合法已接受 D 响应，路由其中一个
    observation: 真实 D.fire 的完整 sink 及 UID，E.fire 的完整 sink、目标与无关槽
    comparison: 按当前世代和先前接受周期配对，校验目标和未确认义务。沿前保存 io_e_valid 和完整 io_e_bits_sink[7:0]，复位外实际叶级 E.fire 用先前同世代唯一未确认 D 首拍记录配对。与独立入口 UID/槽模型核对预期映射，再比较沿后目标槽撤销和无关有效槽。
    source_anchors: 补充规格 14–16、37–41 行；RTL 468–563、993–994 行；TileLink 交接 3–7 行
    control: 用不同合法 sink 和不同地址的两条历史，按明确路由目标驱动 E。交换目标身份、用当前周期首拍、匹配 sink 低四位或重复确认须被识别。异槽合法 E 按其自身 UID 通过。
  - id: CK-D-FIRST-ACK
    requirement: P-D-FIRST-ACK
    stimulus: 同一合法场景分别到达仅 valid 和首个 D.fire，后者允许 E
    observation: D 首拍接受历史与 E 沿及槽变化
    comparison: 在复位外快照上区分首拍 valid 等待与首个实际 D.fire，仅后者建立锁定 MissQueue 的 GrantAck 资格。实际 E.fire 必须严格晚于 D1.fire，并匹配对应 UID 的实测完整 sink。仅恢复 D ready 才可接受等待的 D2。
    source_anchors: "operator_inputs/grant-buffer-parent-and-tilelink-evidence-public-292ba8ef6.md:3–31；补充规格 37–41 行；TileLink 1.8.1 §9.3.9；RTL 384–386、468–563 行"
    control: 首拍背压不送该 UID 的 E，实际接受后以实测完整 sink 作合法对照。拒绝 valid-only、同沿首次接受、伪造或错误 sink 及重复确认。
  - id: CK-E-DIAG
    requirement: P-D-FIRST-ACK
    stimulus: 用合法确认对照或突变采样历史构造提前 E、别名 E
    observation: E 事件和历史查询以及诊断可见槽状态
    comparison: 检查合法域比较器能拒绝提前、别名和无归属事件。在相同比较路径用受控事件突变检验提前、重复、过期世代、未分配和低四位相同但完整 sink 不同的事件。若后续限定端口诊断，单独记录实际 E.fire 与沿后所有槽、blockB 和 D 保持表象。
    source_anchors: 补充规格 47–48 行；RTL 468–563 行；RTL2Spec 796–810 行；TileLink 交接 5–7 行
    control: 先通过合法同 sink 与异 sink 定向对照，再逐项突变并要求准确的资格或槽副作用错误。强送 E 的清槽表象只有实现观察意义。
  - id: CK-D-HELD
    requirement: P-D-HELD
    stimulus: 两个关键字取值均建立首拍已接受、第二拍等待和后续排队
    observation: 第二拍等待及恢复 D.fire 的全字段、完整 sink 和数据
    comparison: 比较独立半块次序、原 UID 和恢复后恰一次交付；紧随的后续 FIFO 有序交付。以入口两个独立常量半块和所选 isKeyword 建立首个及剩余拍预期，采等候窗每沿全部有效字段。恢复 ready 后首个实际 D.fire 以原 UID、完整 sink、原字段和余半块完成，随后才允许后续 UID；对账恰一次。
    source_anchors: 补充规格 27、37–46 行；RTL 384–386、564–577、960–1008 行；RTL2Spec 174–190 行
    control: 每种关键字取值给不同半块及不同后续项。拒绝半块调换、重发首拍、代入新 UID/槽代际、后续 FIFO 抢先，以及到期仍未交付。
  - id: CK-HELD-E
    requirement: P-D-HELD
    stimulus: 分别在第二拍等待窗采样同 sink E、无 E、异合法 sink E
    observation: 同沿 D/E 快照、沿后 16 个槽、B 与后来 D.fire
    comparison: 分别比较目标清账、保持拍独立稳定、等待零消费及最终交付。两种关键字各用同 sink E、无 E、异合法 sink E。沿前统一采实际 E.fire、第二拍 D valid/ready 与全字段，沿后核对槽和 B。等待零 D.fire，保持字段对独立余拍预期；恢复后独立结清 D 和测试计划内的 E。
    source_anchors: 补充规格 27、37–46 行；RTL 468–577、986–1008、1020–1052 行；RTL2Spec 766–780 行
    control: 同 sink 清目标而原拍稳定，无 E 保留两账，异 sink 只清其自身账。拒绝清错槽、多清、E 提前结束 D 或丢失等待数据。同地址仍有匹配槽时 B 应保持，合法复用按新 UID/代际建账。
  - id: CK-E-TRACK
    requirement: P-E-TRACK
    stimulus: 预算内分配多个可辨地址，合法确认后复用，独立异槽同拍更新
    observation: 沿前后 grantStatus 和 D.fire 交付 sink
    comparison: 从入口历史比较槽索引、地址、目标清除和其他槽稳定。用独立集合记录沿前占用、主 set/tag、UID 和代际。候选最小空槽规则在入口沿预测分配，沿后比较 16 项 valid、有效 set/tag 及 D.fire 报出的完整 sink。合法 E 更新和不同槽入口可同沿比较。
    source_anchors: 补充规格 28、45–48 行；RTL 287–317、387–405、468–563、945–957、993–994 行；RTL2Spec 192–208 行
    control: 预先占用低槽，制造洞并在释放后合法复用。拒绝选到已占槽、地址来自合并任务、误清另一槽或清一个地址的所有槽。满默认槽 15、同槽清优先及残留地址只作实现观察。
  - id: CK-B-QUERY
    requirement: P-E-TRACK
    stimulus: 同址、set 近失配、tag 近失配与清槽前后查询
    observation: 实际查询 set/tag 与组合 blockB
    comparison: 按有效槽和完整叶级地址比对 B；父级释放另列。稳定查询后采 10 位 set、30 位 tag 和 blockB，以独立有效地址集合判定。E 后延续比较目标和无关地址，有合法同址多槽时比较最后一个匹配槽生命周期。
    source_anchors: 补充规格 28、45–48 行；RTL 1020–1052 行；RTL2Spec 200–206 行
    control: 合法全命中、仅 set 同、仅 tag 同、失效槽残留及异槽保留对照，拒绝任一字段单独命中或以无效槽屏蔽；最终 Probe 由 CK-PROBE 核对。
  - id: CK-PREFETCH
    requirement: P-PREFETCH
    stimulus: 合法 H 事件在空态分别直通与停车、积压非满并发和排空
    observation: 推进前 H valid/ready、入口和 D/E 事件
    comparison: 对照独立叶级事件数、等待与禁止副作用。采沿前 io_prefetchResp_valid/ready、合法入口以及 D/E 事件，按独立通知计数核对空直通、停车、非满新旧同拍和完整排空，然后观察空且无事件。
    source_anchors: 补充规格 24、29、42–43 行；RTL 976–984 行；H 队列 54–64、100–109 行；RTL2Spec 210–226 行
    control: 空态 ready 高和低用同类合法入口对照，检查漏记直通、双计直通、漏掉后排积压或 D ready 错门控。叶级只比较无载荷事件和数量，归属由 CK-CONSUMER 跟进。
  - id: CK-CAPACITY
    requirement: P-ADMISSION
    stimulus: 六组可达门限邻界，每组隔离非目标资源
    observation: 稳定 A/C/MSHR 与同拍入口、阶段和消费观测
    comparison: 以独立历史核对候选阈值结果并保留等号 OPEN。以合法任务、首 D.fire、E.fire 和 H.fire 的独立事件史重建 D/E/H 占用。稳定后采 A/C/MSHR，隔离资源并按普通 16/16/10、前瞻 15/15/9 六组三邻点观察。
    source_anchors: 补充规格 30、42–44 行；RTL 330–383、1009–1019、1053–1100 行；RTL2Spec 228–260 行
    control: 每组使用已证明可达点，候选等号输出 0/1/1 只刻画实现。拒绝漏计资源、把 D 保持项计入 D FIFO 或把 B 当容量项。若需在途历史，由 CK-PARENT-ADMISSION 取证。
  - id: CK-PIPE-CLASS
    requirement: P-ADMISSION
    stimulus: 仅改变四阶段 valid 或许可的 channel 类别
    observation: 同周 A/C/MSHR 与四组完整 valid/channel
    comparison: 比较有效限定、bit0 或 bit2 的单次 D 贡献与 E/H bit0 贡献。用真实许可的四阶段记录分别启用一项再组合，采每组 valid/channel[2:0] 和反馈。固定占用，在足以区分的邻点比较候选 D 按 bit0 或 bit2 每阶段一次，E/H 按 bit0。
    source_anchors: 补充规格 30、42–44 行；RTL 330–383、1009–1019、1053–1100 行；RTL2Spec 232–258 行
    control: 对照仅改变 valid、阶段选择或许可的位类别。若允许两位同时置位，检测 D 重计；无该组合许可时只做端口诊断。
  - id: CK-RESET
    requirement: P-RESET
    stimulus: 空闲及忙态输入隔离后断言复位，以新身份恢复
    observation: 断言与释放前后 D/H valid、槽 valid、反馈和新 D/H 事件
    comparison: 对账旧取消及恢复的合法新交付。中止等待、排队、H 积压及 E 未结，撤销入口/E/阶段 valid 后拉高复位。在下一工作上升沿前比较异步稳定后的 D/H valid、16 槽 valid 和反馈，随后独立比较新 UID 的首拍及后续接受。复位使 16 槽的公开 set/tag 同时归零是 RTL 407–456、1101–1148 行及 RTL2Spec 615 行明确写明的实现观察，记录原始值，待独立消费者合同确认其是否为必验语义。
    source_anchors: 补充规格 31 行；RTL 407–465、986–1148 行；RTL2Spec 262–278 行
    control: 空闲复位与忙态复位对照。突变可检出保留旧有效项、旧 D 重发、新 D 漏收或旧 E 跨世代错账。按隔离前提关闭旧本地义务，无效 D 数据和 RAM 残值不比较。
  - id: CK-WIDTH
    requirement: OPEN-WIDTH
    stimulus: 取得合法高位、合并编码、源域及地址位域区分样本
    observation: 输入原始位、D 可见字段、完整 D/E sink、槽 set/tag
    comparison: 先核对公开投影；高位适用性由生产者和接线合同关闭。逐项观察 param[2:0] 的公开低两位、合并 opcode 扩展、地址宽度、D/E 全 sink 与槽低四位。用相同低位但高位不同的对照证明观察边界。
    source_anchors: RTL 58–60、100–102、741–764、987–994 行；任务 FIFO 212–237 行；补充规格 14–16、47–48 行
    control: 比较器拒绝缺字段或宽度错误。高位别名只可作诊断；以实际 MainPipe/MSHR、D 接收者及 E 路由证明合法编码、语义宽度或重建。
  - id: CK-OBSERVATION
    requirement: OPEN-OBSERVATION
    stimulus: 取得需要 size、元数据或 H 归属的适用绑定
    observation: 叶级公开字段和父级真实消费者观察
    comparison: 缺观察保持 OPEN，按独立重建或新增父级观察比较。D size、meta、H UID、内部计数及父级实际握手逐项登记为缺直接观察。D/H 可见事件及槽反馈只对账能推出的义务。
    source_anchors: RTL 49–224、724–764、979–1008 行；任务 FIFO 212–237 行；补充规格 6–16 行
    control: 字段存在时要求真正采样，缺字段时拒绝以默认值完成比较。取得 Slice/D 消费者与预取端接线、重建规则或独立不适用证明后关闭。
  - id: CK-CAPACITY-EQ
    requirement: OPEN-CAPACITY
    stimulus: 使用取得独立条件的六组可达等号与邻点
    observation: 隔离资源后的普通和前瞻屏蔽
    comparison: 取得版本化条文后比较等号，当前仅记录实现签名。保留公开发布措辞与锁定实现等号差异。对六组合法阈值邻点保留各自输入史和组合值。
    source_anchors: 补充规格 30、42–44 行；RTL2Spec 238–258 行；质量复核 22、40 行
    control: 同一等号条件比较超过与达到两种预期会得不同结果；当前差异只用于定位规则。由设计负责人提供绑定独立条文和合法邻界后判定。
  - id: CK-PARENT-ADMISSION
    requirement: OPEN-PARENT-ADMISSION
    stimulus: 取得锁定父级临界并发、竞争和已在途样本
    observation: 请求真实接受、四阶段、任务送达和叶级反馈
    comparison: 由父级准入合同核对保留资源和无损义务。锁定 ReqArb/MainPipe 父级后，在实际接受、四阶段和叶端任务送达位置逐 UID 核对容量保留、并发和满边界无损。
    source_anchors: 补充规格 6–16、30 行；RTL2Spec 228–260、391 行；质量复核 38 行
    control: 比较有/无预算和在途竞争的合法历史，误以叶端 valid 或 block 代表父级真实接受应被拒绝；当前缺父级观测。
  - id: CK-PROBE
    requirement: OPEN-PROBE
    stimulus: 取得冲突地址及有待发 Probe 的父级轨迹
    observation: E 清账、blockB、释放资格与 B 实际握手
    comparison: 依父级合同按地址对账资格和真正传输。未来同时采目标实际 E、叶级 blockB、SourceB 寄存资格及同地址 B valid/ready，追踪释放、等待、传输。
    source_anchors: 补充规格 8–10、45–48 行；RTL2Spec 200–204、392 行；质量复核 39 行
    control: 以冲突槽仍有效、目标解除后仍背压和实际 B.fire 作区分。拒绝把组合 blockB 解除计为 Probe 已交付；取得 SourceB.scala 77–95、112–116 行及锁定轨迹。
  - id: CK-INPUT-LEGAL
    requirement: OPEN-LEGAL-DOMAIN
    stimulus: 取得有版本的 MainPipe/MSHR/ReqArb 与 E 路由正反发射史
    observation: 生产决策、初始预算、任务快照和实际通道边沿
    comparison: 合法性判据区分已许可历史和端口诊断。版本绑定 MainPipe/MSHR opcode、mergeA/fromL2pft、错误字段、ReqArb channel 和 E 路由。逐笔追资格与预算、生产决策、实际发射、接受和完成。
    source_anchors: 补充规格 6–16、45–48 行；RTL2Spec 120–136、393 行；质量复核 41 行
    control: 拒绝超预算、未知编码、非法组合、提前和别名 E 的合法分类，保留代表性正样本走同一判断。
  - id: CK-CONSUMER
    requirement: OPEN-CONSUMER
    stimulus: 取得锁定 D/E/H 消费及复位跨世代轨迹
    observation: D 接受及重组、E 生成路由、H 消费和旧会话隔离
    comparison: 逐 UID 对账到实际消费者终态。从实际 D.fire 追到 MissQueue 重组及错误处理，从生成 E 到叶级 E.fire，从 H.fire 到实际预取完成，并核对复位隔离。
    source_anchors: 补充规格 6–16、37–48 行；RTL2Spec 43–53、174–208、262–278 行
    control: 用多拍背压、双 UID、独立 H 以及复位新旧轨迹拒绝错路由、旧会话污染和叶级接受即端到端完成的算法。各承接方提供独立消费者合同和实际轨迹。
  - id: CK-TILELINK-SOURCE
    requirement: OPEN-TILELINK-HANDOFF
    stimulus: 先阅读交接索引，取得锁定的 TileLink 1.8.1 原文再审
    observation: §4.1、§§9.3.7–9.3.9、表 40 的通用接受和 sink 范围及本地证据
    comparison: 逐条复核协议适用范围和本地早期 E 资格的独立证据。逐条复核 TileLink 1.8.1 §4.1、§§9.3.7–9.3.9 和表 40 的原文、版本及适用消息。以完整 D 响应已交付再 E 为通用保守对照，首拍后的本地 E 资格由配置证据单独复核。
    source_anchors: TileLink 交接 3–7 行；补充规格 14–16、37–48 行
    control: 用 valid-only、实际接受、完整 sink 以及多拍义务反查引用边界；独立原件未入启动资料时保留 OPEN，桥接文档只作来源定位。
```
