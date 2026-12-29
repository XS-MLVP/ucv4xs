# request_buffer 设计规格

## public-9b0eeb0a5 增量合同

`DefaultConfig` · `RequestBuffer` · [来源与回归证据](../../../manifest/request_buffer.json)

新增 isKeyword 输入和合并通知位。对合并输出逐字段比较，覆盖置位传递和 BtoT 遇 NtoB 在途项禁止合并。旧轨迹严格验证原有 251 个输入和文件摘要，展开时新增提示位固定为零。仲裁器仍按有效向量和下游就绪推进。

## 历史合同与证据范围（task-000017）

以下沿用原任务记录。旧版本、端口、路径、计数及开放问题保留历史含义，当前变化以上文为准。

## 本轮范围与版本

本轮对象为 `l2/request_buffer`（模块 `M-208ae61adffb`），RTL top 为 `RequestBuffer`。配置为 `public-292ba8ef6 / DefaultConfig`，XiangShan commit 为 `292ba8ef6aa8095595a480d08030cbfbd1947259`，配套 XSCache 源码为 `a041f0750e8aa2a831298977e3fac3fbdde7c93b`。启动工程登记的样本实例为 `XSTop.core_with_l2.l2top.inner_l2cache.slices_0.reqBuf`。补充规格中的 `public-e716c7658` 和早期 Excel 结论仅对应历史切点。当前生成闭包有四个源文件、4512 个物理行。叶级有四个请求槽、一个引用已有槽的候选项及 16 路 MSHR 反馈。顶层按 30 位 tag、10 位 set 比较地址，sourceId 为 8 位。身份账本还须区分复位纪元及合法的 sourceId 重用。

| 文件 | SHA-256 |
| --- | --- |
| `FastArbiter_39.sv` | `c5b9006a50866b16b7f464f651286109c349a2aa6ba583711587f32203a51d02` |
| `Queue1_ChosenQBundle.sv` | `5869120d46b6738e733b802006219383bd3c6e88e816e3443e6c93938ad194e5` |
| `RequestBuffer.sv` | `6b816b9bbea8cfeb59f88bc6994b4e4701995cfec036a64975105a0c87b70ce6` |
| `TwoLevelRRArbiter_18.sv` | `e91e31982132cc30dbcfd12d4035913ed19c811f2e72bdbd67d3b951ee747e1c` |

以上摘要与 `INPUT-PROVENANCE.json`、`ut_project/results/input_inventory.json` 和父级历史 `binding.json` 一致。已登记配方见 `ucagent-ut.yaml`，使用 `inputs/rtl/RequestBuffer.sv` 为主文件、其余三份为依赖，无额外 include 目录、宏或 timing 选项，构建并行度 2、预算 1800 秒。回归配置为 seed 1、单 worker。启动根 `ucv.json` 中的仓库导出名为 `RequestBufferDut`。启动根 schema2 登记仓库中的 `testbenches/request_buffer/`，本轮受管 schema2 由 `ut_project/workspace.json` 登记 `request_buffer`，项目内的入口为 `conftest.py`、`env/__init__.py`、`tests` 及两份主规格。6.2 阶段应在同一受管任务中授权根 fixture 与已登记的环境入口，接入实际 reset/idle helper，在仿真推进前注册带种子的 native DUT，并保证所有路径收尾。正式事务环境、模型、检查器和测试按后续阶段实现。

## 输入来源与证据等级

- `INPUT-PROVENANCE.md/json` 锁定 `task-000037` 的 RTL2Spec 来源。根设计规格 `docs/spec/design/request_buffer.md` 与 `inputs/rtl2spec/RequestBuffer_design_document_zh.md` 同字节。已验收原文、质量报告、`semantic_review.json` 均与 `inputs/rtl2spec/validation.json` 所列摘要一致。七项 P-* 提供候选行为、源码追溯与观察位置。RTL2Spec 的配置标签是 Generic，工作区交付的实际闭包是上述 DefaultConfig，动态验证和形式化在该回执中均为 Unrun。
- `inputs/docs/request_buffer.md` 是仓库设计说明副本。`inputs/context/` 记录派工、基线、旧说明及接入骨架。启动根规格、原文和上下文按只读来源引用。本轮独立预期须追到适用的独立规范或生产者/消费者合同。实现和静态复核可说明当前结构及候选行为，单凭这些来源的产品规则保留 inferred/open。
- `operator_inputs/request-buffer-slot-history-20261224/sink-a-tilelink-acceptance.md` 记录 TileLink 1.8.1 §4.1 的原始 A 通道流控。组合稳定后的采样点上 valid 与 ready 同为有效才接受一个 beat。未接受的单拍或首拍可在下一窗口撤回或替换，已接受 burst 首拍后的约束在 A 通道层处理。该 A 通道规则仅用于适用的协议边界。操作员副本的摘要与历史包 SHA256SUMS 一致，当前启动资料盘点未收录此副本为独立合同，故 RB-TL-A-01 的正式依据登记为 open。SinkA 到叶级的内部 task 保持、合法编码与 Hint 生产者策略仍需各自合同。
- 父级历史包的 9 份 FST 与对应输入 JSON 均核对绑定与摘要，文件大小和 nodeid 对得上对应 receipt/cases。两轮均是 `l2top`、seed 1，轨迹提取记录 1400 个沿，每个上升沿前重建 251 个非时钟输入。第 269 轮 `results/20261224T031001Z-628c33f2` 保留 `tests/test_l3_stash_first_request.py::test_l3_stash_first_request[one]` 的真实 FAIL。slot 对照见 `269-dut-95` 第四笔直通、`269-dut-96` 长驻留，以及第 271 轮 `results/20261224T043545Z-d467f4e6` 的 `271-dut-0` 短驻留。后者提供叶级接受 1088、对应 DAT 1089/1090、依赖清除 1097、普通转交 1099 和槽位释放 1100 的复现线索。父级记录用于建立可达前态及选择对照。本轮叶级预期须从合法输入历史和适用合同独立建立，硬件结论须绑定当前构建与运行。
- `operator_inputs/request-buffer-slot-id-20261224/review.md` 及其源码副本支持索引追溯。`MSHRCtl.scala:134–153` 的实例号与 `msInfo` 向量位置相同，`Slice.scala:111` 原序接入。`MSHR.scala:371`、`CoupledL2.scala:597–611,742–762` 给出普通切片请求的 TxnID 路径。父级用已收 Get 地址、普通请求类、slice、同代在用且未重用的请求账关联 MSHR 槽号。只有排除其它同时有效的地址冲突后才可断言全向量唯一，用错索引的负对照须能被检出。

## 职责、合法历史与主要风险

| 行为范围 | 叶级责任与观察 | 输入约束及父级责任 |
| --- | --- | --- |
| 入口接受、直通、暂存、释放 | 同一沿分别记录入口 `in.valid && in.ready` 和普通目标 `out.valid && out.ready`。按沿前容量、资格和接受历史核对身份与有效 payload，包括 corrupt 传递，并区分满槽释放、下一拍准入和地址实时镜像 | SinkA 提供编码合法的 task。RequestArb 由真实资源、目录、其它输入优先级及流水条件产生目标 ready 和 s1/s2 反馈。地址镜像为旁路观察，实际目标接受由握手决定 |
| 地址冲突、同 set 资源、等待和恢复 | 分别核对请求 tag、有效替换依赖与同 set 资源。以有效释放与仅撤 valid 作对照，区分沿前 s2、s3 历史及新 s1，检查阻塞期间无目标接受和正确恢复后的唯一转交 | `Slice.scala:96–116` 绑定 SinkA、RequestArb、MSHRCtl、MainPipe。MSHRCtl 提供同一事务代次的 valid 与释放历史。7/8 资源边界和重新计算窗口的独立产品依据待核 |
| Hint 限流与重复 | 区分入口占用 1/2 与注册拥塞 12/13，分别观察新 Hint、已有候选和普通 Demand。重复分类、普通接受和目标转交各自记账 | 实际流水状态由 RequestArb/MainPipe 提供。重复 Hint 的产品处置与合法重叠范围待父级确认 |
| Demand 合并 | 独立观察 `aMergeTask.valid`、16 位掩码及有效的六个载荷字段。另记入口和普通目标事件，保留错位、重复及多目标风险 | `Slice.scala:151` 将合并通知交给 MSHRCtl。按 `MSHR.scala:1306–1308,1351–1358`，有效同一路的 willFree 蕴含两个 Grant 位均已满足，和该路 Demand 合并所需条件互斥。反例注入归为叶级诊断。目标唯一性、合法重叠和实际合并提交由父级证明 |
| 候选选择、取消与复位 | 检查资格、候选队列事件、目标接受和源槽释放的先后。背压或撤回后检查已接受身份在持续合法服务前提下的恢复。异步复位与静默反馈采样分开观察，核对旧身份隔离和新事务完成 | 目标服务、复位隔离及首个合法请求窗口由父级给出。RequestArb 接受之后的流水处理、D 响应与原请求方消费由 Slice/L2 和请求方负责 |

叶级检查计划在同一稳定采样窗口取得入口、普通目标、合并和相关反馈，再更新独立的事务账本，区分同拍事件与沿后效果。面向场景的测试使用事务 API，物理端口只由环境绑定。比较按有效性解释字段，并用身份和结束义务查漏发、重复、错发及旧请求污染。独立依据不足的定量规则待后续确立。用超出父级生产约束的反馈做边界诊断时保留标签和观察，父级合法覆盖只采用有生产者依据的历史。内部槽和等待位可辅助归因，判据所需的身份、许可、依赖和完成义务来自独立输入历史与适用合同。

## 接口宽度、单位与有效窗口

按名称、方向和位宽逐项核对 `inputs/rtl/RequestBuffer.sv:47–407` 与 `inputs/rtl2spec/evidence/ports.csv`，本配置共 361 个端口，252 个输入含时钟和复位，109 个输出。表中位数为展开后单字段宽度。

| 接口及方向 | 字段与单位 | 有效窗口及生产者或消费者 |
| --- | --- | --- |
| `clock`、`reset` → DUT | 均为 1 位，正沿时钟，高有效异步复位 | 正沿消费握手及反馈，沿前组合稳定后取快照。分别观察低相复位生效和静默反馈的正沿采样 |
| SinkA → 入口 valid/payload，DUT → ready | valid/ready 各 1 位。14 个输入载荷字段为 set 10、tag 30、off 6、alias 2、vaddr 44、opcode 4、param/size 各 3、sourceId 8、reqSource 5、cdpPfDepth 2，以及各 1 位的 corrupt/fromL2pft/needHint | 沿前 valid 与 ready 同为 1 时记入叶级接受。外部 A beat 与内部 task 分账，内部拒绝时的保持或替换仍属 OPEN-INGRESS-01 |
| DUT → RequestArb 普通 valid/payload，RequestArb → ready | valid/ready 各 1 位。普通输出携带上述 14 字段及 `channel[2:0]` 等 TaskBundle 字段。普通 A 的通道编码为 1，`mshrTask` 与 `denied` 的当前实现默认值是 0。`corrupt` 按真实传入及选中身份比较 | 入口任务携带的字段在对应普通握手采样。沿前 valid=1 且 ready=0 可记录呈现和背压，不记为接受。RequestArb 按目录、在途资源及其它来源优先级产生 ready，见 `RequestArb.scala:134–155` |
| DUT → RequestArb 地址旁路 | `ATag[29:0]`、`ASet[9:0]` 是当前入口地址的组合镜像，无 valid | 组合稳定后可分别比较旁路与当前输入，包括入口被阻挡或无有效请求的诊断。RequestArb 在 `status_s1.tags/sets` 使用此对信号，在 `sinkA.bits` 使用真实普通载荷，见 `Slice.scala:96–98`、`RequestArb.scala:134,291–292`。有暂存请求发射时允许旁路与该请求地址不同 |
| MSHRCtl → DUT MSHR 反馈 | 16 路按物理索引编号，逐路 valid 1、channel/param 各 3、set 10、reqTag/metaTag 各 30，其余 willFree、needRelease、dirHit、isAcqOrPrefetch、isPrefetch、mergeA、w_grantlast、w_grant 各 1 位 | 当前组合谓词以 valid 限定相应字段。地址冲突与合并分别使用不同条件。已存依赖的有效释放事件取 `valid && willFree` 同沿采样。来源为 `MSHR.scala:1336–1358` 经 `MSHRCtl.scala:134–156`、`Slice.scala:111` 原序连入 |
| RequestArb/MainPipe → DUT 流水反馈 | `mainPipeBlock_0/1`、`pipeStatusVec_0/1_valid` 各 1 位。s1Entrance 有 valid 和 set 10。taskFromArb_s2 有 valid、channel 3、set 10、mshrTask 1 | `Slice.scala:112–116` 指定生产者。MainPipe 两路阻塞为 s2/s3，另两路 valid 用于拥塞采样。地址资源计数的 s3 是上一沿采样的 s2 资格及 set，和拥塞的 s3 valid 属于不同观察 |
| DUT → MSHRCtl 合并通知 | `aMergeTask.valid` 1、`idOH` 16、off 6、alias 2、vaddr 44、opcode 4、param 3、sourceId 8，无 ready | 只在 valid 时按当前输入及独立目标身份比较掩码和六字段。MSHRCtl 按掩码逐位门控各 MSHR 的 valid。实际提交及其后 Grant 属于父级，见 `Slice.scala:151`、`MSHRCtl.scala:155–156`、`MSHR.scala:721–725,811–830` |

地址用字节单位，`off` 是 64 字节块内偏移，`size` 为以字节计的二进制对数，样本的整块 `size=6`。按 `CoupledL2.scala:228–232,239–247` 分解父级实际请求地址，块内偏移上方先处理切片位，再取 10 位 set 和 30 位 tag。比较同一切片内的块地址用 (tag, set)。输入 opcode 和 param 依合法生产者解释。当前实现对 Hint 编码 5、AcquireBlock/AcquirePerm 编码 6/7，合并排除入口 NtoT 编码 1 与预取 MSHR NtoB 编码 0 的组合。普通 Get、Acquire、Hint 有各自合法字段域，4 位端口的其余组合需生产者合同授权。sourceId 表示任务源身份的一部分，reqSource 是来源分类。

普通输出未在入口导出的字段要区分有效消费字段、实现固定编码和父级产生的字段。实际 `io_out_bits_aMergeTask_*` 属于普通 payload 中的嵌套字段，独立 `io_aMergeTask_bits_task_*` 才是合并通知。Chisel 的通知携带完整 TaskBundle，生成独立通知只有六个 payload 字段。MSHR 以本槽的 reqTag/set 及事务代次保存地址身份，并从通知取 off、alias、vaddr、opcode、param、sourceId。可选 isKeyword 的消费者路径见 `MSHR.scala:819`，本闭包的独立通知没有对应位。需由父级在本配置确认该位的有效消费或裁剪依据。普通输出另有可见的 isKeyword，不能用它代表合并通知中的值。叶级未导出 `wayMask`，已供应的 RequestArb 源码在构造目录读时自行生成 wayMask，见 `RequestArb.scala:186`。这条结构依据的适用范围是 RequestArb 的目录读。无法由六字段检查的其它元数据、corrupt 在合并后的语义及响应去向保留在 OPEN-MERGE-01 和 OPEN-CONSUME-01，父级以真实 consumer 关账。源码中存在的多匹配和保留时间断言需另有实际编译启用证据，叶级比较独立检查身份、交付和完成。

低相断言复位后先观察旧槽与候选资格异步清除，再在生产者和目标隔离的窗口让 s2 valid、两路拥塞反馈 valid 及 16 路 MSHR valid 静默跨一个上升沿。s3 资格及注册拥塞通过该沿采样归零，s3 set 可保留旧值并受资格门控，候选的未复位 payload 也受有效位门控。这两类观察须分开。复位期组合 ready、旁路与由输入产生的直通及合并仍可变化。首个合法窗口由 OPEN-RESET-01 约束，测试恢复后用新身份核对旧请求隔离。当前叶级无独立 flush/redirect 入口，多拍数据也不经过此接口。

## 行为归属与待确认输入

结构化行为组按 SinkA 接受、叶级普通路径、反馈依赖、Hint、合并、候选发射、复位、跨级消费和当前验收证据分配责任。普通 Get 与 Acquire 的普通路径共享入口及目标检查，AcquireBlock 与 AcquirePerm 的合并另行判定，Hint 的新入、已存及重复分别观察。16 路反馈的地址、资源和合并资格各有用途，不能仅按端口名称分类。

当前未分类的内部任务包括生产者尚未确认的 opcode/param 组合、自定义 Hint、corrupt 的有效域及源 ID 重用，待 SinkA 与 Hint 生产者给出合法例和边界后分类（OPEN-INGRESS-01）。多目标及通知和普通交付同时出现时，仍缺父级合法域和最终消费归属（OPEN-MERGE-01、OPEN-CONSUME-01）。可保持资格的历史及可保证的目标服务时间待 RequestArb/Slice 确认（OPEN-LIVENESS-01）。多拍 A 和 D 数据、CHI DAT 内容及父级重用由其各自的上下游接口承接，DAT 在叶级方案中用于建立身份和释放前态。叶级并无独立 flush/redirect 接口，复位取消另有明确责任。

## 第四笔请求的父级身份与依赖

父级三个绑定样本来自 `operator_inputs/request-buffer-slot-history-20261224/review.md` 对应的 269/271 cases、FST 与输入投影。投影记录每个上升沿严格之前的取值，变更列表未列字段沿用前值。下面的沿号是父级记录的观测点。

| 样本 | 父级前态和结局 | 当前验证义务 |
| --- | --- | --- |
| `269-dut-95` | 同 set 三个低编号槽仍在用，第四笔 Acquire W 在 1094 入口实收并普通直通，第四槽仍空。此前 Get W 的数据已在 1074/1075 返回，原事务代次已退出 | 用相同地址和不同反馈时序区分直通、暂存，核对普通目标当沿取得 W 且没有第四槽驻留或二次交付 |
| `271-dut-0` | Acquire W 在 1088 叶级实收，第四槽（索引 3）在 1089 观测到驻留。匹配 Get W 的 DAT 在 1089/1090 两拍，叶级反馈投影在 1096 已看到索引 1 的有效 willFree，1097 该路退出且父级记录观察到依赖消失。普通转交 1099，1100 观察到第四槽释放 | 核对 Get W 的实际已收地址、同代 TXREQ 和两拍返回，按沿前快照推导入槽后的位掩码。跟踪释放与流水窗口，在此身份的普通目标真实握手后核对释放及仅一次交付 |
| `269-dut-96` | 同一组地址重新建立前态，第四笔在 1088 实收，1089 起第四槽驻留，Get W 的 DAT 延至 1134/1135，记录峰值 timer 83 | 在较长历史中逐身份核对等待及随后完成。驻留时长、释放和响应到达间隔仅是该前态的线索 |

索引通过父级生产者链推导。先从外部 A 的真实接受事件记下 Get W 的字节地址 `0x80100000`，其本切片 tag/set/off 为 `0x2004/0/0`。用同地址、切片、普通读请求类及在途代次关联 1071 已发出的 CHI TXREQ。依 `operator_inputs/request-buffer-slot-id-20261224/CoupledL2.scala:597–611,742–762`，普通 12 位 TxnID 的 `[11]` 是 0，`[10:9]` 是实际切片，`[8]` 是 0，`[7:0]` 是 entry。此例切片 0，entry 为 1。需排除 Stash/MMIO，验证 entry 在 0–15 并绑定尚未完成、尚未重用的同一代请求。DAT 关联同代 TxnID 并保留 DataID 0 和 2 的两拍完整性，其他在途地址和后续重用另记账。L1 sourceId、返回 DBID、请求序号、叶级 slot 编号均各有自己的命名空间。

`MSHR.scala:371,396,1336–1358` 将实例 id 写入普通 TXREQ 并提供该实例反馈。MSHRCtl 将实例 i 的 `m.io.id` 和 `msInfo(i)` 绑定为同一索引，Slice 原序交给叶级。因此索引 1 对应的依赖位期望是 `1 << 1 = 0x0002`，由已知输入历史和父级身份得到。单 bit 检验只断言该位存在。全向量唯一性还要求逐路排除其它有效且未 willFree 的同 set reqTag 匹配，以及 needRelease 为真时的同 set metaTag 匹配。对照 `271-dut-0.json` 的 1088 输入快照，有效路为 0/1/2/3，其 reqTag 依次为 `0x2001/0x2004/0x2002/0x2003`，四路 needRelease 均为 0，故该快照可期望整向量 `0x0002`。在另一合法历史只能确认单路时保留其它位的待证状态。错位负对照至少让同一个比较器拒绝非零的 `0x0008`（把叶级第四槽当成 MSHR 3），并将检查绑定到该身份的真实入槽事件和随后的寄存观察窗。实际 `waitMS` 及槽索引只能作为观察或定位信息。

地址依赖与合并 Grant 门槛分别解释。有效 willFree 指输入 valid 与 willFree 同拍同时成立，此时生产者两位 Grant 状态均已完成，未必在两位首次齐备时立即释放。对已存槽，单纯撤销 valid 与有效释放是不同历史。按候选实现，在沿前 `waitMP[1:0]=01` 时用该沿的合法反馈重算整份 waitMS，可能新增或消除冲突，其余等待沿只清有效释放位。复现须沿级核对这一窗口、DAT、有效释放、后续唯一转交和源槽释放的各自事件。父级历史支撑这些前态的可达性，本轮结果仍需当前叶级运行和独立比较。

## 检查点的采样与判定

事务测试经正常 agent API 建立历史。驱动和监视环境负责真实端口绑定，监视器从同一沿前稳定快照发布入口、普通目标、合并和反馈，随后发布有明确相位的沿后状态。从入口事件建立 UID 与载荷账，UID 包括复位纪元、接受序号与源身份。背压、候选取消和普通目标握手分别记账。每次比较依次核实实际接受、字段与身份、状态变化、全部应结义务及有界排空内的额外事件。用于实验的排空时限按明确刺激与目标服务约定设置，父级产品时限由 OPEN-LIVENESS-01 承接。

`inputs/rtl2spec/evidence/ports.csv` 第 343–350 行确认独立合并通知只有 valid、16 位掩码和六字段。普通输出的嵌套合并字段及 isKeyword 属于另一个观察面。比较器不得以零补齐缺失字段。OPEN-MERGE-01 与 OPEN-CONSUME-01 需 MSHRCtl/MSHR 的实际消费合同与运行证据；RequestArb 自行生成目录读 wayMask 的结构证据只适用该请求。waitMS、waitMP、槽和候选是内部状态，允许用有版本绑定的受管原生观测或波形诊断。若实际构建无法观察，交付和恢复仍可从端口检查，精确掩码或取消相位保持未证明。字段存在性、宽度、路径及有效相位应在配置变更后复核。

检查点区分两类期望。接受载荷、事务身份、握手计数和父级索引由输入账与已提供的生产者连接证据推导。阈值、选择顺序、waitMP 重算及重叠等候选设计语义用于可区分正确路径与代表性错误的诊断，当前依据状态沿用 inferred/open。原始 A 的协议来源未登记为启动独立输入。原 RTL2Spec 中同时设置同一路 willFree 和 Grant 未齐的 Demand 合并构造保留为对照来源。依据 `inputs/docs/request_buffer.md:31` 的实际父级生产约束，该构造不进入合法流量。多位通知、重叠与父级消费者真实提交分别待证。

## 来源复核结论

按 `ut_project/docs/spec/verification/request_buffer-line-map.md` 核对三个登记原件及七个 P-* 的行为、I/O 约束、CK 和场景条目。复核补入同 set s1 对直通与入槽的不同作用、合并目标 0/1/15 的独立身份对照、两级仲裁局部历史、复位 in-flight 细分和第四笔跨接口相位。原文列出的源端保持、复位隔离、重叠消费和进展条件分别保留在对应开放项，历史示例和静态性质作为场景或诊断依据。功能点保持 16 项 inferred 和 8 项 open，其中七项沿用 RTL2Spec 的 OPEN-* ID。源码额外统计和计时器只支撑诊断。叶级导出未提供预取统计通道，性能与系统统计须向父级独立取证。

## 覆盖与退出约定

`COVERAGE-POLICY.json` 和锁定运行配置要求原生 line ≥ 99%、branch ≥ 99%、toggle ≥ 90%。每个正权重功能组、点和交叉默认各自达到 100%，仅采用已签验证合同明确约定的例外。后续逐场景核对真实到达、实际比较、独立依据和完成义务，并为未覆盖项记录精确选择器、原因与后续动作。保留必验范围和目标。

| 保持开放的项 | 关闭所需证据 |
| --- | --- |
| `OPEN-INGRESS-01` | SinkA 内部 task 的编码、复用、稳定性、自定义 Hint 与 corrupt 语义，及对应的合法正反对照 |
| `OPEN-FEEDBACK-01` | Slice 生产者合同与可达反馈，覆盖有效释放、仅撤 valid、s1/s2/s3 窗口及 7/8 的区分 |
| `OPEN-MERGE-01` | 父级明确合并与去重策略，并逐身份对账合法目标、普通接受和 MSHRCtl 实际提交 |
| `OPEN-CONSUME-01` | 父级逐身份关联普通目标接受或合并提交、响应进入缓冲和请求方消费 |
| `OPEN-RESET-01` | 父级复位隔离、静默反馈沿和首个合法窗口的合同与对照 |
| `OPEN-LIVENESS-01` | 持续资格与目标服务的明确前提和服务界限，以及组内、跨组、取消重选的动态证据 |
| `OPEN-EXEC-01` | 本配置有效的原生构建及当前签名回归、功能/原生覆盖和最终 Checker 结论，未纳入本轮执行的活动单列 |

工作流完成与硬件验收分别报告。按约定可以交付如实披露缺口的验证报告。硬件通过须有当前构建的签名全量回执、已确认要求的独立比较及完成义务、达标覆盖、残余处置和最终产品 PASS。真实 FAIL、ERROR、UNCERTAIN 和独立规格 OPEN 逐项保留，实际结论按相应证据评定。本阶段完成源码与功能规格复核。当前构建、冒烟、功能比较及覆盖采样均待执行。

```yaml
kind: design
dut: request_buffer
behavior_groups:
- id: G-INGRESS
  behavior: SinkA 原始 A beat 与内部任务接受边界
  source: inputs/docs/request_buffer.md#L7-L11,L27
  responsibility: 叶级核对 task 握手、沿前容量和特殊准入；SinkA 承接原始 A burst、编码、拒绝时保持或替换、源身份复用。外部 A 的正式依据待登记。
  requirements:
  - RB-TL-A-01
  - RB-IN-01
  - OPEN-INGRESS-01
- id: G-ORDINARY
  behavior: 普通请求直通、驻留和地址旁路
  source: inputs/rtl2spec/RequestBuffer_design_document_zh.md#L99-L114
  responsibility: 叶级区分真握手、暂存和地址镜像；RequestArb 按资源产生 ready，并分别取当前 A 地址与实际交付载荷。
  requirements:
  - RB-FLOW-01
  - RB-STORE-01
  - RB-BYPASS-01
  - RB-TARGET-01
- id: G-DEPENDENCY
  behavior: 块地址冲突、同 set 资源、等待更新和 MSHR 代次
  source: inputs/rtl2spec/RequestBuffer_design_document_zh.md#L115-L130,L163-L178
  responsibility: 叶级按沿前反馈及已存窗口记录依赖和资格；Slice/MSHRCtl/MainPipe 承接反馈合法性与跨级因果，独立身份按地址、切片和代次关联 MSHR 索引。
  requirements:
  - RB-ADDR-01
  - RB-RESOURCE-01
  - RB-WAIT-01
  - RB-SLOT-ID-01
  - OPEN-FEEDBACK-01
- id: G-HINT
  behavior: 新 Hint 限流、已存 Hint 资格及重复分类
  source: inputs/rtl2spec/RequestBuffer_design_document_zh.md#L131-L162
  responsibility: 叶级区分新入、已存、重复及非 Hint；SinkA/Hint 生产者负责合法编码，重复处理与消费由父级明确。
  requirements:
  - RB-HINT-THROTTLE-01
  - RB-HINT-DUP-01
- id: G-MERGE
  behavior: Demand 对预取目标匹配、Valid 通知和分支重叠
  source: inputs/docs/request_buffer.md#L20,L29-L31
  responsibility: 叶级观察掩码和六字段、普通握手与是否入槽；MSHRCtl 承接实际提交，目标唯一性、裁剪的消费字段与合法重叠仍开放。
  requirements:
  - RB-MERGE-01
  - RB-HINT-DUP-01
  - OPEN-MERGE-01
- id: G-ISSUE
  behavior: 局部双级选择、候选资格取消和源槽退休
  source: inputs/rtl2spec/RequestBuffer_design_document_zh.md#L179-L194
  responsibility: 叶级区分候选入队、内部出队与目标握手，检查并发替换及唯一释放；RequestArb/Slice 承接服务假设和上界。
  requirements:
  - RB-CHOOSE-01
  - RB-WITHDRAW-01
  - RB-RELEASE-01
  - RB-TARGET-01
  - OPEN-LIVENESS-01
- id: G-RESET
  behavior: 复位纪元与静默反馈重建
  source: inputs/rtl2spec/RequestBuffer_design_document_zh.md#L195-L209
  responsibility: 叶级低相观察资格失效并在静默沿重建反馈；父级承接输入输出隔离、取消归属及首个合法窗口。
  requirements:
  - RB-RESET-01
  - OPEN-RESET-01
- id: G-CONSUMPTION
  behavior: 分支交接后响应及原请求方消费
  source: inputs/rtl2spec/RequestBuffer_design_document_zh.md#L45-L51,L313-L319
  responsibility: 叶级交付与合并通知是边界事件；父级承接实际提交、D 响应入缓冲及原请求方握手，逐身份闭合。
  requirements:
  - RB-TARGET-01
  - RB-MERGE-01
  - OPEN-CONSUME-01
- id: G-SIGNOFF
  behavior: 当前版本的功能、覆盖及最终验收证据
  source: COVERAGE-POLICY.json
  responsibility: 验证运行负责人绑定当前原生构建、真实节点、功能和原生覆盖及 Checker；七项 OPEN 不随工作流推进自动关闭。
  requirements:
  - OPEN-EXEC-01
requirements:
- id: RB-TL-A-01
  statement: SinkA 外部 TileLink A 接受一个 beat 需要 valid 与 ready 同时有效。未接受的单拍或首拍可在下一采样窗口撤回或替换，禁止同一拍由 ready 组合驱动发送方 valid 或载荷。burst
    首拍已接受之后不得交织其它消息
  precondition: 适用 TileLink 1.8.1 §4.1 的原始 A 通道，双方按各自许可驱动
  observation: 父级 A valid/ready、beat 和身份。只有真正接收的拍改变 A 事务账
  timing: 组合稳定后的采样点；多拍约束在外部 A 通道处理
  source: operator_inputs/request-buffer-slot-history-20261224/sink-a-tilelink-acceptance.md#独立预期
  basis: open
  next_action: 由操作者在后续启动时将本地 TileLink 1.8.1 §4.1 或其独立接口合同纳入输入清单并锁定摘要，取得启动来源记录后确认。内部 task 的产品约束仍由 OPEN-INGRESS-01 单列
- id: RB-IN-01
  statement: P-ALLOC。叶级入口以 valid 和 ready 接受一个内部 task，分别区分普通直通、保留、合并指示和重复分类。沿前满槽会阻挡普通准入，释放所得容量进入下一组合窗口
  precondition: SinkA 驱动合法 task，复位已隔离，输入与反馈历史已知；用于满槽对照的普通任务无重复或合并资格
  observation: 独立入口事件账及普通目标、合并通知、槽驻留的相邻观测
  timing: 同一正沿按稳定的沿前值取握手，沿后观察新占用
  source: inputs/docs/request_buffer.md#行为要求时序与并发
  basis: inferred
  next_action: 确认内部 task 保持、编码及入口特殊分支的产品规则，对应 OPEN-INGRESS-01 和 OPEN-MERGE-01
- id: RB-FLOW-01
  statement: P-ALLOC。普通直通需要沿前有空槽、候选为空、地址无冲突、两路 MainPipe 未阻塞、同 set 资源未满且新任务通过 Hint 限流。目标许可时当沿交付，沿后无该身份驻留
  precondition: 同一普通合法身份，排除合并与去重，比较目标许可和背压两种历史
  observation: 直通时同一身份的入口及普通目标握手和沿后容量。背压下的 valid 只记呈现
  timing: 无额外寄存拍；目标 ready 在稳定窗口决定目标交付
  source: inputs/rtl2spec/RequestBuffer_design_document_zh.md#p-alloc入口接受地址镜像和普通直通
  basis: inferred
  next_action: 使用生产者与消费者合同核对门控，随后用 269-dut-95 和 271-dut-0 的前态作可区分实验
- id: RB-STORE-01
  statement: P-ALLOC/P-WAIT。未走直通、合并或重复分支的已接受普通请求暂存一份完整入口载荷并占用一个空槽。当前实现优先最低编号空槽。沿前有空槽时可与不同槽的普通退休并发
  precondition: 合法入口 task、有沿前空槽且普通入槽条件成立，例如目标背压
  observation: 基于沿前入口身份和载荷核对沿后新增占用、有效 payload 及最终同身份交付
  timing: 接受沿写槽，沿后状态在下个稳定窗口观察
  source: operator_inputs/request-buffer-slot-id-20261224/RequestBuffer.scala#L225-L249
  basis: inferred
  next_action: 确认容量、分配规则及并发承诺，动态核对新身份入槽、不同身份同沿释放和满转非满
- id: RB-BYPASS-01
  statement: P-ALLOC。ATag/ASet 镜像当前入口地址。普通目标 payload 从有效路径取值，直通来自当前入口，暂存来自有效候选快照
  precondition: 输入与反馈稳定。地址旁路对照采用当前入口与已存候选不同地址
  observation: 按当拍入口比较旁路，按真正交付的身份比较 out.tag/set/off，区分无效默认值与消费者使用
  timing: 旁路在组合稳定窗观察，普通目标在 valid 且 ready 的沿前采样
  source: inputs/rtl/RequestBuffer.sv#L3281-L3314
  basis: inferred
  next_action: 与 RequestArb 对照同时捕获 status_s1 的 tag/set 和实际普通 payload，确认有效消费窗口
- id: RB-TARGET-01
  statement: P-ALLOC/P-ISSUE。普通目标交付按 out.valid 与 out.ready 同时有效的沿计数。逐身份检查 14 个管脚可承载的入口字段，包括 corrupt，并按独立普通 A task 合同解释附加字段。背压不推进目标账
  precondition: 已有可交付普通身份，目标服务符合 RequestArb 接口约束
  observation: 普通输出握手与载荷，逐字段及身份对账，检查重复、错发、漏发和旧身份污染
  timing: 握手以沿前快照解释，资格或选中变化在相应沿后观察
  source: operator_inputs/request-buffer-slot-history-20261224/RequestArb.scala#L134-L155
  basis: inferred
  next_action: 确认合法 corrupt 与附加字段消费，建立有界终止条件和真实目标握手证据
- id: RB-ADDR-01
  statement: P-CONFLICT。候选地址依赖逐路取有效未释放 MSHR，set 相同且 reqTag 匹配或在 needRelease 时 metaTag 匹配
  precondition: 关联反馈属于同一切片且事务代次合法；对照完全同址、同 set 异 tag、异 set 及替换待释放
  observation: 分开观察入口接受、直通、等待和恢复，同 set 资源阻塞独立记账
  timing: 入口组合评价，分配沿快照；已存项按 RB-WAIT-01 的窗口更新
  source: operator_inputs/request-buffer-slot-id-20261224/RequestBuffer.scala#L110-L124
  basis: inferred
  next_action: 由 Slice 生产者确认请求地址及待释放替换地址的适用域，补同地址正反及近失配对照，关联 OPEN-FEEDBACK-01
- id: RB-RESOURCE-01
  statement: P-CONFLICT。当前资源门槛为同 set 反馈计数跨 7/8，计入有效 A 侧 MSHR 和分别符合条件的 s2/s3。仍有效的 willFree 项可计资源。s2/s3 仅计 A 侧非 mshrTask
  precondition: 可区分资源阻塞、地址阻塞和拥塞，s3 资格由前一沿 s2 反馈建立
  observation: 核对无直通和后续恢复，分别改变 channel 低位、mshrTask、有效反馈、地址及 s2/s3 来源
  timing: 当前 s2 取沿前组合值，s3 取上一沿采样值；既有槽下一沿资格采用更新后的等待记录
  source: operator_inputs/request-buffer-slot-id-20261224/RequestBuffer.scala#L165-L178
  basis: inferred
  next_action: 确认阈值、有效释放计数和 s2/s3 同拍历史的产品规则及合法轨迹，关联 OPEN-FEEDBACK-01
- id: RB-WAIT-01
  statement: P-WAIT。入槽时捕获 16 位 MSHR 冲突及 4 位流水窗口。窗口初值从高到低为同 set s1 事件、两路 MainPipe 阻塞和 0。已存项窗口右移并可由新同 set s1 事件加入 bit 2。沿前低两位
    01 时用当前冲突重算，其他沿只清 valid 且 willFree 的位
  precondition: 普通身份已入槽，反馈由已知 s1、s2/s3 及 MSHR 代次产生。s1 包括同 set 的实际普通目标握手或有效 s1Entrance
  observation: 观察有效释放、仅撤 valid、重算捕获新冲突和释放叠加新 s1 的区分；记录等待资格和后续同身份目标握手
  timing: 入槽沿后观察快照，重算及释放用各自沿前快照。无需持续要求首值；资格还取沿前流水窗口和同 set 资源
  source: operator_inputs/request-buffer-slot-id-20261224/RequestBuffer.scala#L230-L309
  basis: inferred
  next_action: 确认生产者生命周期和窗口合同，并用合法历史证明清位、替换与一次交付；叶级探针另记
- id: RB-SLOT-ID-01
  statement: P-WAIT/P-ALLOC/P-ISSUE。MSHR 依赖按父级实际地址与同代普通 CHI 入口解码的索引确定单 bit。全向量仅在其它所有合法冲突排除后唯一
  precondition: 先取得实际被接受的 Get 地址、普通 TXREQ 的有效握手和切片，验证该 entry 仍在用且未重用，按正文确认 reqTag/metaTag/needRelease
  observation: 在真实第四笔入口接受后核对 waitMS，271-dut-0 的索引 1 对应 0x0002。错位 0x0008 须被同一路比较拒绝，跟踪两拍 DAT、有效释放、普通交付与容量恢复
  timing: 入槽沿前推导，下一稳定窗口比较。逐沿区分 waitMP 重算、有效释放和随后输出握手及源槽释放
  source: operator_inputs/request-buffer-slot-id-20261224/review.md
  basis: inferred
  next_action: 在当前构建复现三组可达前态并绑定回执，以父级索引、代次和跨接口消费证据确认要求的适用域
- id: RB-HINT-THROTTLE-01
  statement: P-THROTTLE。新 Hint 的占用门槛区分 1/2，拥塞采样门槛区分 12/13。已有 Hint 的选择和资格只使用其槽资格及注册拥塞。普通 Demand 有自身资源和地址门限
  precondition: 合法 A Hint 或普通 Demand，同类对照独立控制容量、重复分类、地址冲突与 MainPipe
  observation: 分别记录新 Hint 的普通准入、背压候选、撤回与恢复，比较非 Hint 需求及重复 Hint 例外
  timing: 占用来自沿前槽，拥塞来自最近采样的两路流水 valid 加 16 路 MSHR valid。在变化边界分开旧值与沿后新值
  source: operator_inputs/request-buffer-slot-id-20261224/RequestBuffer.scala#L180-L195
  basis: inferred
  next_action: 确认门槛和生产者限流策略，补 1/2、12/13 双向与 Demand 对照
- id: RB-HINT-DUP-01
  statement: P-MERGE/P-THROTTLE。重复 Hint 候选按有效同地址槽，或按有效且 isAcqOrPrefetch 的同 reqTag/set MSHR 分类。当前实现可因此开放入口并抑制入槽
  precondition: 合法 Hint 编码及反馈，分开槽匹配、MSHR 匹配、近失配和普通竞争
  observation: 以入端接受、不同路径的普通目标身份、后续容量及合并 valid 对账。无独立重复指示端口
  timing: 以当前入口和沿前反馈/槽观察；后续排空排查额外普通交付
  source: operator_inputs/request-buffer-slot-id-20261224/RequestBuffer.scala#L198-L229
  basis: inferred
  next_action: 确认可合法重叠的情形、父级重复处置和最终消费，保留 OPEN-MERGE-01 与 OPEN-CONSUME-01
- id: RB-MERGE-01
  statement: P-MERGE。候选合并通知面向合法 A Acquire。目标应为有效未合并、目录未命中、同 reqTag/set 的预取 MSHR，其两个 Grant 位尚未同时满足。过滤 NtoT 对 NtoB。当前 valid
    来自入口 valid 与非零掩码，合并抑制入槽
  precondition: 合法 Acquire 与同切片反馈。有效 willFree 与同路合并资格互斥；矛盾输入与未有合法依据的多匹配仅作探针
  observation: 比较 valid、索引掩码和六个有效载荷字段，另记入口及普通目标事件。父级实际合并通知交给相应 MSHR
  timing: Valid 通知无 ready，在同一稳定窗与入口及普通出端一起采样；实际提交和响应另对账
  source: operator_inputs/request-buffer-slot-id-20261224/RequestBuffer.scala#L153-L163
  basis: inferred
  next_action: 由父级确认匹配唯一性、有效字段及后续提交。合并与普通重叠须有合法前态和逐身份的父级消费证据
- id: RB-CHOOSE-01
  statement: P-ISSUE。有效且就绪的槽通过两级仲裁将身份和载荷送入单项候选。候选队列空时先寄存，满时可同沿出入。当前两个组内和组间历史随各自成功入队更新
  precondition: 已存槽有效且资格成立，分别建立空选择和组内或两组争用，记录候选占用
  observation: 观察候选选择及后续真实目标接受，区分两级仲裁历史、候选重新入队及普通交付
  timing: 以候选入队沿推进局部选择历史；空选择与有效背压按各自历史解释
  source: inputs/rtl/TwoLevelRRArbiter_18.sv#L214-L312
  basis: inferred
  next_action: 取得仲裁顺序与公平性合同；核对组内、组间和候选同沿替换
- id: RB-WITHDRAW-01
  statement: P-ISSUE。已选槽失去资格时可撤回普通 valid 并使候选内部出队，保留源槽及待交付身份。资格恢复可重选
  precondition: 曾有有效候选，改变寄存资格或 Hint 拥塞，保持可区别的身份和目标服务历史
  observation: 分开 valid 撤回、内部出队、未发生普通握手及源槽保留，恢复后核对一次交付
  timing: 已选资格变化进入下一组合窗口，资格失效时 ready 为 0 或 1 均可取消
  source: operator_inputs/request-buffer-slot-id-20261224/RequestBuffer.scala#L312-L329
  basis: inferred
  next_action: 确认内部输出的可撤回约定及持续恢复前提，补 ready 两值的取消与重选对照，对应 OPEN-LIVENESS-01
- id: RB-RELEASE-01
  statement: P-ISSUE/P-ALLOC。正常暂存路径只有有效候选仍有资格且发生普通目标握手才按候选标识释放源槽。并发同槽候选快照不可产生额外目标交付
  precondition: 合法已存身份已成为候选，区分成功转交、背压、取消和同时入队
  observation: 沿前目标握手记录后观察对应位的释放及后续容量，按身份查重复与旧快照污染
  timing: 同一握手沿提交释放，沿后稳定窗观察槽空，后续准入依据新的沿前容量
  source: operator_inputs/request-buffer-slot-id-20261224/RequestBuffer.scala#L312-L330
  basis: inferred
  next_action: 用独立身份账验证同槽重选、异槽并发和取消无释放，再确认有界恢复
- id: RB-RESET-01
  statement: P-RESET。高有效异步复位清除叶级挂账、候选有效及仲裁历史。非复位的反馈状态在静默沿重新采样
  precondition: 时钟低相断言 reset，父级隔离 valid 和目标消费并在反馈静默时跨上升沿
  observation: 分别比较旧有效资格消失、静默沿后拥塞及 s3 资格和首个新身份的唯一交付
  timing: 低相先检查异步效果，再以稳定的静默上升沿采样反馈，恢复时使用新纪元
  source: inputs/rtl/RequestBuffer.sv#L1402-L2695
  basis: inferred
  next_action: 确认初始化、复位隔离及首个合法入口窗口，补空、在途及有候选对照，关联 OPEN-RESET-01
- id: OPEN-INGRESS-01
  statement: SinkA 内部 task 的编码合法域、背压保持或替换、sourceId 复用、自定义 Hint 和 corrupt 语义待独立合同
  precondition: 原始 A beat 进入 SinkA 或由内部生产者发起合法 task
  observation: 父级 A 与叶级 task 分账，观察合法替换、撤回、接受和消费者收到的字段
  timing: 按两接口各自稳定窗及身份有效期追踪
  source: inputs/docs/request_buffer.md#接口配置与合法输入
  basis: open
  next_action: 请 SinkA 及 Hint 生产者提供独立合同与合法边界对照，继续兑现已确认的 A 协议范围
- id: OPEN-FEEDBACK-01
  statement: Slice 反馈合法域、地址替换释放、资源上限和流水历史需要独立确认
  precondition: 同切片有活动 MSHR、s1/s2/s3 流水历史或释放事件
  observation: 生产者代次账、逐路 valid、willFree、Grant、地址和两路流水状态
  timing: 区分沿前与沿后、重算与普通清位，分别验证 7/8
  source: inputs/docs/request_buffer.md#依据与待确认问题
  basis: open
  next_action: 由 Slice/MSHRCtl/MainPipe 确认接口合同，补有效释放、仅撤 valid、s1/s2/s3 及 7/8 的合法对照
- id: OPEN-MERGE-01
  statement: 合法 Demand 合并目标唯一性、各路径重叠和重复 Hint 产品处置待确认
  precondition: 有效预取 MSHR 或已接受槽在途，父级满足对应反馈前提
  observation: 同身份逐路核对入口、普通目标、掩码、有效字段和实际 MSHR 提交
  timing: 分别采样三类叶级事件及父级后续提交窗口
  source: inputs/docs/request_buffer.md#依据与待确认问题
  basis: open
  next_action: 由 Slice/MSHRCtl 确认合法重叠、通知裁剪字段及去重策略，以成对历史及逐身份消费对账
- id: OPEN-CONSUME-01
  statement: 普通目标接受或合并提交之后，最终响应入缓冲与原请求方消费仍待证明
  precondition: 由 RequestArb 或 MSHRCtl 承接已接受身份
  observation: 父级实际提交、D 响应和请求方消费，保留身份、代次及相关拍
  timing: 从分支交接追到实际最终消费及事务关闭
  source: inputs/rtl2spec/RequestBuffer_design_document_zh.md#open-consume-01
  basis: open
  next_action: 取得父级按身份关联记录，核对每个合法终态及重复或漏消费
- id: OPEN-RESET-01
  statement: 父级复位隔离、静默反馈采样沿与首个合法入口窗口待确认
  precondition: 低相断言复位，可能存在旧候选、有效反馈或在途身份
  observation: 父级隔离信号、叶级异步资格、静默沿前后反馈及新身份
  timing: 将复位低相诊断、反馈采样正沿及恢复首个窗口分账
  source: inputs/rtl2spec/RequestBuffer_design_document_zh.md#open-reset-01
  basis: open
  next_action: 请父级确认复位责任与允许边界，完成跨纪元对照
- id: OPEN-LIVENESS-01
  statement: 候选局部公平与端到端服务上界待独立承诺
  precondition: 已接受合法请求持续有资格且下游按合同持续提供服务，无复位
  observation: 组内、跨组及撤回后重选的逐身份交付和服务时间
  timing: 上界以明确的服务起点和条件限定
  source: inputs/rtl2spec/RequestBuffer_design_document_zh.md#open-liveness-01
  basis: open
  next_action: 请 RequestArb/Slice 给出服务前提和界限，补持续与间歇服务的正反轨迹
- id: OPEN-EXEC-01
  statement: 本配置的硬件功能、覆盖及签收证据待当前 build 和运行
  precondition: 版本固定且测试、独立比较和受管构建入口就绪
  observation: 当前签名回执、真实节点及功能/原生覆盖与最终 Checker
  timing: 实际执行及证据复核后根据结果关闭
  source: COVERAGE-POLICY.json
  basis: open
  next_action: 取得有效构建、签名完整回归与要求比较，按原阈值及真实 FAIL/ERROR/UNCERTAIN 给出产品结论
checkpoints:
- id: CP-TL-A
  requirement: RB-TL-A-01
  stimulus: 受控的原始 A 单拍、被阻首拍与已接受首拍后的多拍消息 在父级起一笔合法消息 A，首窗拒绝并改为合法 B。另取已接受多拍消息 A 后试验错误交织作为比较器负对照。
  observation: 父级 A valid、ready、beat、消息身份和拍次 在外部时钟有效沿之前记录控制字段与本拍载荷，按拍身份关联后续接受，组合依赖另由生产者连接证据复核。
  comparison: 按 TileLink 1.8.1 §4.1 分配拍账，撤回与交织对照分开；启动来源未登记，保持 open 从独立协议规定和发送账预期拒绝的 A 不改变接受账、已收首拍后只收同一消息拍，直到完结；检测把呈现当接受或将此规则套到内部
    task 的错误。
- id: CP-IN
  requirement: RB-IN-01
  stimulus: 空、部分占用、满槽以及满槽与不同普通身份退休同沿 用四个不同身份填满并制造可交付候选，第五个合法非合并/非重复任务两窗呈现。另以合法特殊路径测试 ready 例外。
  observation: 叶级入口和三个分支事件，沿前容量与沿后恢复 稳定沿前同时取 io_in_valid/ready、io_out_valid/ready 与 io_aMergeTask_valid，沿后复查占用及第五笔实际接受。
  comparison: 按输入身份及沿前容量账确认普通接受，禁止把本沿释放当作本沿容量 用已接受未退休身份计算容量，检查满槽当沿拒绝和下窗重新准入；漏记或多记一笔须报错，特殊路径的消费继续跟踪。
- id: CP-FLOW
  requirement: RB-FLOW-01
  stimulus: 合法普通任务，在空候选时配对目标许可与背压 同一合法前态无冲突、候选空、两路 MainPipe 开放，以 269-dut-95 可达历史和目标背压变体区分。另取 271-dut-0 的同地址背景阻断直通。 另以同 set
    的 s1Entrance 做成对试验。保持可直通资格时验证 s1 不会独立阻断直通，再保持目标背压以核对真实入槽的 s1 初态。
  observation: 当沿两端握手、out 载荷、随后占用 在入口接受沿取 io_out_valid/ready 及同一 UID 载荷，沿后以槽有效位或后续容量证明是否入槽。
  comparison: 按同一输入身份核对直通无驻留或背压下暂存 期望从输入身份账得到，零寄存拍与直通门控是候选设计语义；若发生直通后再次交付或仍占用，比较器拒绝。 配对中错误地将 s1 直接并入直通门控会吞掉本可同沿交付的 UID。
- id: CP-STORE
  requirement: RB-STORE-01
  stimulus: 普通任务在背压或等待时入槽，另建不同身份同沿释放 先建立一个可退休身份与一个沿前空槽，再提交新任务，比较异槽并发和沿前满槽两种历史。
  observation: 沿后新占用、候选及随后 out 实际交付 取沿前输入载荷、旧候选 UID 及目标握手；沿后读取匹配身份的占用或以容量及随后交付间接验证。
  comparison: 逐身份储存并保持完整载荷，禁止覆盖已有身份 以接受沿拷贝的 14 字段构造账本，检测覆写一个未退休身份、同沿吞掉新身份或排空漏发；最低空槽优先仍是推断。
- id: CP-BYPASS
  requirement: RB-BYPASS-01
  stimulus: 使入口地址与一个已选候选地址不同，切换入口有效 在普通目标有候选且地址与入口不同的同窗变更入口 A 地址，分别采集入口 valid 的两值。
  observation: 组合 ATag/ASet 与实际 out tag/set/off 检查 io_ATag[29:0]、io_ASet[9:0] 的稳定组合值和 io_out_bits_tag/set/off 的握手值；父级 status_s1
    与 sinkA.bits 分处。
  comparison: 旁路与当前输入比较；普通目标与已交付身份比较 由两套不同输入地址作直接比较，串用候选地址做旁路必须失败；父级消费窗口另取 RequestArb 证据。
- id: CP-TARGET
  requirement: RB-TARGET-01
  stimulus: 不同身份改变所有入口承载字段，比较目标背压与许可 合法生产者允许时使 corrupt 等可携字段逐位或成对变化，使用同源 ID 不同纪元的独立事务。
  observation: 真实普通握手、14 个入口承载字段及普通附加字段 只在沿前 out.valid && out.ready 比较 set/tag/off、alias、vaddr、opcode、param、size、sourceId、reqSource、cdpPfDepth、corrupt、fromL2pft、needHint。通道及附加字段按有效消费者另采。
  comparison: 按入口快照及目标接受账一一核对；固定编码为候选，消费语义待合同 以已接受输入快照、复位纪元和序号构建 UID，背压时账不减，比较后且实际握手才结清。用交换两个身份或翻转 corrupt 检查比较器；corrupt 的生产/消费合法性保持开放。
- id: CP-ADDR
  requirement: RB-ADDR-01
  stimulus: 单冲突、多冲突、同 set 异 tag、异 set、有效替换、无效与释放 独立变化 reqTag、metaTag、needRelease、set、valid 及有效 willFree，保持同 set 资源在门槛以下，对照只改变一项的近失配。
  observation: 逐路索引、有效地址和入槽掩码、直通及恢复 沿前采逐路 io_mshrInfo_* 与入口地址，实际入槽后才比较 waitMS[15:0]，同时核实 out 握手及恢复。
  comparison: 用合法生产者身份及地址重建期望，区分资源另一路 由地址拆分和上游代次账预期匹配索引，不从 waitMS 反推；needRelease=0 的 metaTag 命中不得当作同址依赖。只有合法同时冲突才可作功能样本。
- id: CP-RESOURCE
  requirement: RB-RESOURCE-01
  stimulus: 构造无地址冲突的同 set 7/8 和 s2/s3 迁移，有效 willFree 单独对照 用同 set 不同 tag 的合法活动项使资源位跨 7/8；s2 资格配对 channel A 位、mshrTask、set、valid，显式让上一沿留下
    s3 资格。
  observation: 逐沿 s2/s3 资格、阻断、暂存及恢复 同一稳定窗取 io_taskFromArb_s2_* 与 MSHR valid/channel/set/willFree，上一沿 s2 独立记 s3；io_pipeStatusVec_*
    只用于拥塞。
  comparison: 用上游各来源独立计数，检错跨拍、通道或 mshrTask 过滤 从生产者侧槽与流水账计数，配对把有效 willFree 排除的错误和使用当前 s2 替代上一沿的错误；出端恢复后结清普通身份。
- id: CP-WAIT
  requirement: RB-WAIT-01
  stimulus: 单槽合法等待，配对仅撤 valid 与有效释放，安排同 set s1 与重算窗口 分别用两个 MainPipe 反馈位、同 set 普通 out.fire 与 s1Entrance 建立初值；配对低两位 01 的重算捕获新冲突和普通等待沿，另测有效释放与新
    s1 同沿。
  observation: 入槽等待、沿前低两位和沿后掩码、资格及实际交付 观察入槽后 waitMP[3:0] 和 waitMS[15:0]，用沿前窗口和反馈比较沿后状态。重算前后记录 set、tag、valid、needRelease、willFree，另看普通握手、候选资格。
  comparison: 按合法因果账区分重算与普通清位，终态逐身份结清 用输入历史建立预计窗口和在途地址集合；重算与仅清位均为候选语义。沿前 01 重算含新冲突或消旧位，其它沿只清有效释放；仅撤 valid 的预期须按窗口区分。源槽在真正交付后清除；内部不可导出时明确保留掩码观察缺口。
- id: CP-SLOT
  requirement: RB-SLOT-ID-01
  stimulus: 三条父级输入历史分别建立第四笔直通、短驻留、长驻留 以对应投影复现三组合法上游前态。Get W 地址 0x80100000，短驻留普通 TXREQ 为切片 0、entry 1，排除 Stash/MMIO 及槽代次重用。短与长历史均使第四笔
    Acquire W 入口 sourceId=67，保持三个在用槽及其它 reqTag/metaTag 不匹配。 用已收 A 建立外部源身份，在叶级以单独接受账绑定相同地址和请求族；原始 A source 3 与叶级 task sourceId
    67 分属各自命名空间。
  observation: 实际第四笔握手、沿后槽、依赖、两拍 DAT、释放和普通目标 269-dut-95 在 1094 真入口与同沿普通转交，1095 观察无新增第四槽。271-dut-0 检查沿前 1088 真接受、1089 新占用及首份
    waitMS，1089/1090 同代 DAT 的 DataID 0、2，1096 valid && willFree 且两个 Grant 位有效，1097 依赖消失，1099 out.fire，1100 源槽释放。269-dut-96
    观察 1089 后较长驻留，DAT 于 1134/1135 到，仍以本次实际释放和交付闭账。沿号来自历史，不是普遍时限。 用短驻留样本 1065 Get W 的 A 接受、1071 普通 TXREQ、1087 Acquire W 的 A
    接受及 1088 叶级接受作关联点。1089 表示 1088 沿后的下一稳定窗口。
  comparison: 从 Get 地址与同代普通 TXREQ 解码 MSHR，短驻留整向量 0x0002，错位 0x0008 必须拒绝 由 MSHRCtl 实例与向量原序、普通 TxnID 编码和独立已收地址账推导 1<<1；1088 输入快照逐路排除其它冲突才比较全
    0x0002。同一路比较器对错位 0x0008 取失败。waitMP 01 重算另设可区分合法前态，检查释放与重算因果、无提前交付、只交付一次及恢复容量。 对长驻留同样按实际地址和同代反馈重新推导，禁止从短驻留重复使用未核实的索引或服务时间。
- id: CP-THROTTLE
  requirement: RB-HINT-THROTTLE-01
  stimulus: 正常 Hint 与 Demand 配对，独立跨占用 1/2 与拥塞 12/13 用互不冲突的 set/tag 建占用，保持目标反馈稳定。改变两个 pipeStatus valid 与 16 路 MSHR valid 的计数跨
    12/13，再独立跨占用 1/2；已有 Hint 前置有效候选。
  observation: 沿前准入、沿后采样变化、旧 Hint 资格撤回及恢复 各窗采入口与普通握手、沿前占用历史及上一沿输入计数，记录旧 Hint 资格取消、源槽仍有效及恢复。
  comparison: 用已接受历史与输入计数比较，区分两个门槛与新旧任务 从独立事件账区分占用和拥塞，检查提前使用当拍未采样拥塞或让存量 Hint 被入口占用门槛挡住；以非 Hint 对照并逐身份结清。
- id: CP-DUP
  requirement: RB-HINT-DUP-01
  stimulus: 依次建立槽内同址、MSHR 同址、未命中和满槽场景 比较同地址有效槽、同地址且 isAcqOrPrefetch 的有效 MSHR、谓词近失配；另以满槽将普通准入和重复例外区分。
  observation: 入口、合并通知、普通目标身份、占用及排空 采同沿入口、通知和普通目标，再查沿后槽与排空身份。重复由合法前态和出端行为间接观察。
  comparison: 以配对历史区分重复分类与普通路径，父级去重消费待确认 录入对照定义的输入身份与地址，比较有无新增驻留；普通与重复重叠按各事件分账，父级重复处置尚无独立结论。
- id: CP-MERGE
  requirement: RB-MERGE-01
  stimulus: 合法 Acquire 和可区分的预取 MSHR，单项近失配与 Grant 位组合 对 AcquireBlock/AcquirePerm 配对检查同 set 的 reqTag、valid、isPrefetch、dirHit、mergeA、NtoT
    对 NtoB 及 Grant 四组合。有效 willFree 由父级同时保证两 Grant 位已完成。 目标 0、1、15 分别用生产者可达的单目标历史，并以无目标、入口无效及错误目标位做对照。
  observation: 同窗入口、通知 valid/掩码/六字段和普通目标事件 同一沿前快照读 io_in_*、io_out_* 与 io_aMergeTask_valid/ bits_idOH 和 task_off/alias/vaddr/opcode/param/sourceId；通知无
    ready。入口无效只检查通知有效门控，零/多位组合掩码仅作分层诊断。
  comparison: 从生产者身份与入口快照得出目标候选和字段，真实提交由父级核对 由上游在用地址与代次推出索引，六字段用当前入口输入直接比较；错误索引或字段串用须失败。有效 willFree 且 Grant 未齐的旧文重叠只能作非法端口探针，不能充合法覆盖；多位和合法重叠须经父级合同并核实际提交。
    单目标须比较完整 16 位 one-hot；探针的组合掩码与合法通知完成分账。
- id: CP-CHOOSE
  requirement: RB-CHOOSE-01
  stimulus: 组内争用、组间争用、空选和队列同沿出入 空候选后安排无就绪槽、有单个候选、组内竞争及两个组持续竞争，设置不同 UID，观察满候选同沿出入。 组内分别选择 0/1 或 2/3 两槽，组间用至少一槽持续代表每组。每次选择用不同
    UID。
  observation: 局部入队和普通接受分别观察，记录各参与槽身份 区分队列入队握手、内部出队、源槽资格与实际 out.fire；内部事件若无受管可见路径记录观察缺口。 以分配后的下一有效沿观察空候选首次入队，目标只能取此前已有的候选；满队列成功出队时可同沿接收新候选。
  comparison: 用已接受身份与独立竞争历史比较，禁止空选交付 清点资格身份集和队列事件历史，检测选到无资格、空选交付、把外部 ready 当成仲裁推进。精确轮转顺序和服务上界需要独立合同。 组间持续双组有资格时逐成功候选入队比较交替，分别检验组内仅本组真正入队才更新。交替是原文实现候选，产品公平性仍需合同。
- id: CP-WITHDRAW
  requirement: RB-WITHDRAW-01
  stimulus: 已选槽随后失去资格，目标 ready 两值成对，再恢复资格 由已选 Hint 的已采样拥塞变化或已存资格失效建立，分别配目标 ready=0/1；另做同窗口资格保持的有效背压对照。
  observation: 普通 valid、内部出队、源槽、恢复后的真实握手 沿前比较 out.valid/out.ready、候选有效和源槽身份；沿后观察内部候选撤销、保留和再选。
  comparison: 取消无目标交付与源槽释放，恢复后同身份一次交付 依据接受账保留原 UID，失格窗不得计目标交付；只在恢复后一次实际交付结清。检测把内部撤回记为取消整个事务的错误。
- id: CP-RELEASE
  requirement: RB-RELEASE-01
  stimulus: 同槽再选、异槽同沿替换、背压、取消和成功交付 建立同槽重选后退休和异槽同沿正常替换；背压与取消作两份独立对照。
  observation: 目标握手前后对应槽有效与容量，连续对账出端 正沿前取实际目标握手及候选槽定位，沿后观察源槽有效位和容量；继续一次空窗/排空查额外转交。
  comparison: 只有普通真实接受释放源槽，并检出过期快照产生的额外交付 用目标事件账将退休绑定同一 UID；多清、早清、晚清和旧快照重复交付均须可区分。
- id: CP-RESET
  requirement: RB-RESET-01
  stimulus: 空、在途及已有候选时低相断言复位，静默反馈跨沿 分别隔离空、存量、已选候选，复位前建立非零拥塞和有资格 s2；低相拉高 reset，使静默反馈跨正沿。 分别保留部分满、满槽和具体等待原因的历史。
  observation: 低相旧资格、静默沿反馈及首个新纪元普通握手 低相观察旧槽、候选有效及仲裁资格，沿后观察注册拥塞和 s3 资格，首个合法窗用新 UID 核对 I/O。 低相确认有受管内部观察时可查槽的注册 payload 和等待清零。普通无效载荷及候选快照无须清零，沿后诊断注册历史。
  comparison: 分别核对异步清除与同步采样，禁旧身份跨纪元交付 以复位纪元和静默反馈输入作独立账。无效 payload 不比较，无复位反馈不得假定低相立即清零；检出旧身份继续交付。 目标持续背压时可用无重复 Hint 探测已采样拥塞，明确探测与实际接受的区别。
- id: CP-OPEN-INGRESS
  requirement: OPEN-INGRESS-01
  stimulus: 父级正常发射与被阻的 A/内部 task，对照新旧 sourceId 及合法编码 在第一手合同可用后建立真实 producer 的合法正反例。
  observation: A 与内部 task 分账、字段和后续消费 观察原始 A beat 及内部 task 的时间对应，按真实接受与取消分账。
  comparison: 待 SinkA/Hint 生产者提供各自规则及合法正反例后检查 未取得启动登记的独立源码/合同及可达输入域前保持开放，不能把 A 规则移植到内部通道。
- id: CP-OPEN-FEEDBACK
  requirement: OPEN-FEEDBACK-01
  stimulus: 父级构造实际 MSHR 退出与仅撤 valid、流水迁移及 7/8 用父级真实请求、响应及退役驱动反馈，补纯叶级压力例的可达性说明。
  observation: MSHR 代次、各级反馈及叶级资格恢复 分离 s2/s3、拥塞及 MSHR 索引，采有效释放前后与仅撤 valid，核 Grant 和替换代次。
  comparison: 待 Slice/MSHRCtl/MainPipe 合同确认起止与生产可达性 Slice、MSHRCtl、MainPipe 补可验证合同与成对证据后关闭。
- id: CP-OPEN-MERGE
  requirement: OPEN-MERGE-01
  stimulus: 父级提供可达的唯一、可能多目标及分支重叠历史 只有 producer 允许的重叠才进入合法用例；冲突性 willFree/Grant 组合若保留则单列探针。
  observation: 入口、普通目标、实际 MSHR 提交、裁剪字段和重复处置 从 MSHRCtl 真正消费合并通知处记录掩码、消费的元数据及源 UID。
  comparison: 待父级确认目标唯一性与字段规则，违反生命周期的组合单列端口探针 等消费方给出多位、重叠、裁剪字段和重复 Hint 的处置，遮掉正常普通消费或重复消费都需可检出。
- id: CP-OPEN-CONSUME
  requirement: OPEN-CONSUME-01
  stimulus: 父级分别接受普通任务与实际提交合并任务 用父级一次普通交付和一次真正合并提交的可区分身份。
  observation: 分支事件、响应入缓冲、D 握手与原请求方消费 观察受理、响应进入缓冲、握手及原发起者完成分账，并保留重复、额外或漏项证据。
  comparison: 按事务代次和响应身份关闭全部义务，父级证据未备 用独立关联规则合并各层账，叶级通知或普通握手本身不关闭父级义务。
- id: CP-OPEN-RESET
  requirement: OPEN-RESET-01
  stimulus: 父级在途复位，隔离、静默及恢复首窗分别取样 父级给出允许的首个合法接受窗及复位期旧义务归属。
  observation: 父级有效和许可、实际取消归属、新旧纪元 检查隔离状态、静默反馈沿及跨纪元 D 响应，衔接叶级复位观察。
  comparison: 待父级确认隔离及首窗，联查叶级与父级旧响应 只有契约证明的取消才豁免旧身份；辅以首窗与延后一窗对照。
- id: CP-OPEN-LIVENESS
  requirement: OPEN-LIVENESS-01
  stimulus: 持续资格对照间歇服务、取消重选与真实两级竞争 记录连续合格和连续/间歇目标服务各自前态及起算点。
  observation: 持续资格起点、服务许可、手握及最终交付 组内、组间、取消重选均逐身份记录从可服务起点到真实转交。
  comparison: 仅按独立服务前提与界限判超时，缺界限继续 open 可以用局部实验诊断缺进展，只有合同给出界限后才能作产品超时裁决。
- id: CP-OPEN-EXEC
  requirement: OPEN-EXEC-01
  stimulus: 锁定构建配方、种子和完整当前测试选择 当前阶段只建立方案。
  observation: 原生构建、实际节点、签名回执、覆盖及 Checker 后续按启用阶段取得真实运行并按 nodeid 绑定独立比较与完成义务。
  comparison: 逐项核对配置和阈值，保留 FAIL/ERROR/UNCERTAIN 与未验证范围 核对当前全量的 native line 99%、branch 99%、toggle 90% 及每个正权重功能项默认 100%；工作流和硬件验收分开。
```
