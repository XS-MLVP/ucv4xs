# p_best_offset_prefetch 设计规格

## public-9b0eeb0a5 · DefaultConfig

`PBestOffsetPrefetch` · [来源和运行证据](../../../manifest/p_best_offset_prefetch.json)

训练请求经评分表和最近请求表传递。测试要观察真实的 7 位偏移、48 位地址、请求有效位和接收就绪位，比较实际选行、返回相位、命中以及查询指针。旧包虽列出 testOffset 名称，底层条目为空。通过根配置 build_options.public_flat_rw 对该 DUT 启用 Verilator 的可见性选项，保持原 RTL 不变。测试只读这些内部信号，拒绝延迟赋值或翻转覆盖临时变量。首轮查询的独立预期来自复位后尚无 TRAIN 的历史，对应偏移 −32。以训练块 3 为例，预期访问行 0x23。指针不能替代实际偏移观测。

## 原工程合同与历史边界（task-000063）

旧基线的路径、端口与结论仅适用于记录版本。当前行为及变化以上文为准。

## 验证对象与输入依据

本次验证对象为 L2 的 `dut:l2/p_best_offset_prefetch`（模块 ID `M-8af4b636f75e`），真实 RTL 顶层为 `PBestOffsetPrefetch`。当前输入基线由 `baseline.json:2-26` 给出：`public-9b0eeb0a / DefaultConfig`，香山 commit 为 `9b0eeb0a578200b0cff50e0f03f10d459adef1ab`；`ucagent-ut.yaml:59-85` 的构建配方以 `inputs/rtl/PBestOffsetPrefetch.sv` 为源文件、其余 18 个 SV 为依赖，宏和额外 include 目录均为空。当前顶层 RTL 摘要为 `1d124a67aaf051a282b95133cb3e2a9fddf59ad171c30cae0d8ba8e77e2d100f`。

`baseline.json:27-61` 与 `rtl-delta.json:1-11` 记录本轮是对旧任务 task-000080（`public-292ba8ef6 / DefaultConfig`、commit `292ba8ef6aa8095595a480d08030cbfbd1947259`、旧结论 `INCOMPLETE`）的增量续验。`rtl-delta.json` 标记 `same_rtl=false`、无增删文件，功能变化清单为 `OffsetScoreTable.sv`、`PBestOffsetPrefetch.sv`、`StudentCoverageLearner.sv`、`StudentFilterTable.sv`；旧、新供给闭包的原始摘要均已逐项重绑，因此旧编译产物与旧运行只可作为历史线索，不能直接当作当前基线证据。旧工程、旧结论及其原始文件在只读备份 `previous_project/` 中保留，不将其中历史 PASS 或未决项改写为当前结论。

`UTProject(inspect)` 当前识别 `document_mode=derive`、`documents={}`，返回的 19 个 RTL 摘要与 `baseline.json` 和 `ut_project/results/input_inventory.json:8-27` 一致；`UTProject(scaffold)` 采用并保留已有 `ut_project/workspace.json`、`conftest.py`、`pytest.ini`，未重建工程。当前启动输入没有独立设计合同或原 rtl2spec 文档，只有 RTL、基线/增量记录和继承验证工程；因此下文 `basis: inferred` 只表示由当前 RTL 推断的实现语义，`basis: open` 表示仍需独立输入的规则。任何条目升级为 `confirmed` 都必须引用启动时已提供且内容未变的独立输入文件；HTTP(S) 地址和本轮自写文档不构成独立依据。

| 当前变化文件 | task-000080 旧摘要 | 当前摘要 | 受影响行为与要求 |
| --- | --- | --- | --- |
| `inputs/rtl/PBestOffsetPrefetch.sv` | `95c9e1074f030aca692fab2ada11aef8214cff1618d2d807ad7a4db31b8ab7ff` | `1d124a67aaf051a282b95133cb3e2a9fddf59ad171c30cae0d8ba8e77e2d100f` | 顶层许可、候选生成、控制门控与连接；复核 `P-INGRESS`、`P-GENERATE`、`P-RETIRE`、`P-CFG` |
| `inputs/rtl/OffsetScoreTable.sv` | `7193a905aab4c73f4f2f5b3c036362a567a5b3e34d88a89c0c47ab84dce2aaec` | `561fb6e368303c1cc48a4cfe172a8a91581509992e0c63cf3e2c70e9bcd83b4f` | 教师轮询、饱和计分、提交与公开时序；复核 `P-TEACHER` |
| `inputs/rtl/StudentCoverageLearner.sv` | `0532998b172626c52167ee1bc2757261cb601b50e3b76fcc7e1d45dc4e14d474` | `6579c31fbeb6029baa61dbe52944c133fc19588c632afb20f94a2acab8da0afc` | 候选池、置信、排序代际与相位更新；复核 `P-STUDENT` |
| `inputs/rtl/StudentFilterTable.sv` | `35fe99382e917d38d599bff0890c91ff7332766d14a4394148675fce6fb66962` | `c4a7d50c2bd73b847cab1dbb4cc01f0bc6836ae6e9f9aabc5e30bcbef4548606` | 学生查询、同行页更新、首写/重写与清理阻塞；复核 `P-STUDENT`、`P-RESET`、`P-DFT` |

采用的工程根为 `ut_project`，DUT 映射为 `p_best_offset_prefetch`，环境入口登记为 `env/__init__.py`，fixture 登记为 `conftest.py`，pytest 入口为 `tests`，验证规格为 `docs/spec/verification/p_best_offset_prefetch.md`。已有环境、模型、检查器、覆盖和测试从上一轮预置并保留；本阶段只核对接口、来源与规格，不把预置实现或历史运行视为当前基线已经通过。来源为 `ut_project/workspace.json:1-15`、`ut_project/pytest.ini:1-6` 和 `baseline.json:27-61`。

## 本层职责与上下游

本层消费 L2 块访问训练及预取控制，管理延迟历史、最近请求表（RRT）、教师评分和学生覆盖学习，在候选满足发送资格时生成并缓冲同页预取请求。顶层有 173 个端口。供给 RTL 的 TRAIN 和 REQ 使用 32 位 tag、10 位 set、1 位 needT 和 8 位 source，REQ 还提供 44 位 vaddr、5 位 pfSource 和 2 位 cdpPfDepth。实例采用 48 位字节地址、64 B 块、4 KiB 页和 7 位有符号块偏移，包含 1 个生成寄存项、1 个弹性槽、16 槽延迟历史、256×13 单口 RRT、37 个教师候选和 8 个 32×64 学生存储 bank。控制端提供发送使能、2 位反馈等级和 10 位历史延迟，平台提供时钟和复位，测试控制端提供 BORE 和 SRAM 控制。当前结构由 `inputs/rtl/PBestOffsetPrefetch.sv:46-219,245-292,325-397,535-558`、`inputs/rtl/OffsetScoreTable.sv:131-177,311-373,744-771,888-897`、`inputs/rtl/StudentCoverageLearner.sv:195-318,389-586,732-766,1039-1041` 和 `inputs/rtl/StudentFilterTable.sv:227-450,547-798` 核对；`ut_project/docs/reviews/p_best_offset_prefetch-static-review.md` 的逐源段落作为当前派生审查线索，仍不替代独立合同。

| 边界 | 本层可观察责任 | 上下游承接与观察限制 |
| --- | --- | --- |
| TRAIN 与配置 | 在时钟上升沿按 TRAIN 的 valid 与 ready 同时为高记录接受，追踪接受后的候选登记、历史和学习；按实际采样点观察控制值 | L2 训练生产者需给出字段编码、对齐、等待期间有效与载荷约束，控制提供者需给出更新时机及各配置值的合法域 |
| REQ | 按外部 REQ 的 valid 与 ready 同时为高记录可见退休，核对载荷与身份；候选登记、弹性槽接受和内部消费是独立事件 | 父级预取仲裁及下游承担请求路由、取数、缓存填充和系统收益。顶层无完成响应端口，REQ 退休只证明请求交接 |
| 历史、RRT 与学习 | 追踪历史插入、实际读写接受、响应消费、相位归属及选择变化；顶层端口只直接呈现训练与请求，内部事件须依靠可得的只读观察或有区分力的输出轨迹 | 学习设计负责人需提供算法、并列规则和跨相位时序，消费者需确认字段和可见结果的语义 |
| 复位与阵列测试 | 核对复位对在途资格和学习状态的影响，区分启动扫写、物理写保持、接管与读回 | 父级和 SRAM/DFT 负责人需确认正常绑值、接管时序及合法并发。公开接口未提供 flush、replay 或错误应答，父级对应行为需在集成层另取证 |

## 优先风险与待确认事项

下表保留 task-000080 的 P-INGRESS 至 P-DFT 继承线索，并已与当前供给 RTL 和 `ut_project/docs/reviews/p_best_offset_prefetch-static-review.md` 的逐源条款交叉核对；它们仍是实现派生假设，不是独立合同。后续按独立合同、生成 RTL 和可观察面建立双向追溯，并用能区分正确与代表性错误的向量确认边界。

| 开放项 | 主要风险和待确认事项 | 承接方与关闭证据 |
| --- | --- | --- |
| `OPEN-HANDSHAKE` | 背压下生产者保持义务，以及动态关门时内部消费但 REQ 不可见的请求终态；另查弹性槽满与同拍出队 | 上下游接口负责人提供当前 valid/ready、开关和取消合同；用真实握手及关门前后成对轨迹核对丢失、重复和有界交付 |
| `OPEN-FIELDS` | 有符号偏移、同页边界和地址拆装；needT、source、pfSource、vaddr、cdpPfDepth 的合法值及下游含义；延迟和反馈更新策略 | 生产者、消费者与寄存器负责人提供字段编码和配置合同；用合法正负偏移、页边界及属性样本逐字段比较 |
| `OPEN-HISTORY` | 队满插入丢弃、头部成熟、RRT 单口读写争用及截断标签别名，启动与迟到响应可能改变历史和相位归属 | 设计负责人确认丢弃、仲裁、匹配和消费规则；从合法复位历史建立满队、冲突及跨相位对照，并取得可区分的观察 |
| `OPEN-LEARN` | 教师末次响应、计分饱和、并列及提交时序；学生排序索引与计数/池的代际配对、暖机和清理 | 学习算法负责人给出独立的选择与时序规则；以末次响应、并列、不同代际和清理向量检查选择及副作用 |
| `OPEN-DFT` | 复位期间接管或写保持可造成扫写缺行，读回无完成握手；功能与测试并发的合法性待定 | 父级及 SRAM/DFT 负责人确认绑定、复位初始化和测试协议；在确认的条件下核对写入、屏蔽、读回和恢复 |
| `OPEN-PROVENANCE` | 供给闭包字节身份已核对，当前父级实例及完整生成配方仍缺独立复建证据 | 基线操作者提供本基线实例、生成回执和配置清单；后续使用登记配方和构建回执绑定本次仿真包，父级推广另行核对 |
| `OPEN-ORACLE` | 从 RTL 派生的算法和时序预期可能重复实现错误，内部状态只可作为观察证据 | 设计与验证负责人确认独立合同或参考模型；以同一路径的合法与单错误对照验证 checker，保留实际运行证据 |

## 覆盖与退出约定

原生覆盖验收按当前 `COVERAGE-POLICY.json:1-18` 与 `ucagent-ut.yaml:92-95`：原始行覆盖率最低 **60%**，恰好 60% 即满足比例；分支和翻转只保留采集与审阅报告，不设百分比门槛，也不为提升比例追加重跑。Toffee 的每个正权重 cover group、point 和 cross 默认目标为 **100%**，其他目标须由验证合同显式声明。必验场景和缺口审阅按既有约定执行。缺口记录需求、用例、观察或有依据的不适用，以及复验所需的证据与范围。

- **硬件通过条件**。本基线须有匹配配方的真实构建、冒烟、功能和覆盖证据。逐项核对必验行为的合法激励、实际接受与观察、独立预期、字段或性质比较及完成义务。可见请求以对外握手结清，在途取消或抑制及禁止副作用按合同核对。运行须保留实际选择、种子、签名回执和必要的波形。真实失败、必验范围的 OPEN、未执行或不可观察项、尚未结清的事务及未达标覆盖均影响硬件验收。
- **报告交付条件**。派工要求当前基线可追溯的构建、冒烟、功能和覆盖，并要求保留真实结果。任务配置要求完整工作流保留真实失败与 OPEN。最终报告可披露已归因的真实设计失败及未证明范围，同时保留实际 FAIL/ERROR/XFAIL/XPASS/SKIP，列出未覆盖范围、责任人和关闭证据。报告可供验收时，硬件结论仍按证据记为 FAIL 或 INCOMPLETE（如适用），各阶段仍须满足实际 Checker 门禁。来源为 `ucagent-ut.yaml:16-21`、`baseline.json:60-61` 和 task-000080 的 inherited `previous_project/docs/delivery-summary.json`。
- **需要外部确认的交付条件**。如果验收方要求硬件签核，训练/退休合法域、学习判据及相应复位和阵列边界须取得上表列出的独立合同并完成复验。如果到交付时仍有阻塞项，请任务负责人确认是否接收标为 FAIL 或 INCOMPLETE 的报告，或要求相应合同、复验或缺陷修复完成后再结项。涉及缩小必验范围、改变覆盖目标或批准排除时，由验收方明确批准并记录依据。现有派工允许如实保留问题，未给出对任何具体必验缺口的豁免。

输入盘点和初始验证范围沿用已验收记录。此规格的行为族和检查点定义设计分析范围。场景、实际执行和覆盖证据由后续验证阶段登记。

## 端口与观察边界

供给顶层和 `inputs/rtl2spec/evidence/ports.md:8-180` 的 173 项逐项匹配名称、声明行、方向及位宽，共 155 输入、18 输出。下表以 DUT 为方向参照。E 表示相关事件的 `clock` 上升沿。握手、读写控制及资格采用沿前采样，寄存结果采用沿后观察。正常功能刻画使用已复位且可从顶层历史建立的前态，驱动确定值，并保持相关阵列的 BORE 选择和写保持关闭。地址、来源、控制值及切换条件的生产可达性由 `OPEN-FIELDS`、`OPEN-HANDSHAKE` 和 `OPEN-DFT` 承接。

| 端口与方向 | 导出宽度及读写关系 | 解释与承接 |
| --- | --- | --- |
| CLK、RESET（IO-000–001） | `clock`、`reset` 各 1 位输入。寄存器和阵列使用上升沿，资格寄存器按高有效复位异步清除或回到初值。 | P-RESET。平台负责时钟与复位约束。RRT 需时钟扫写，顶层无启动完成端口。 |
| CFG（IO-002–004） | `io_enable` 1 位、`io_pfCtrlOfDelayLatency` 10 位、`io_fdbkDegree` 2 位，均为输入。生成、对外请求屏蔽和历史装载各有采样条件。 | P-CFG。控制提供者负责允许值、切换及稳定窗口。 |
| TRAIN（IO-005–010） | `io_train_ready` 1 位输出。输入为 `io_train_valid` 1 位及 `io_train_bits_{tag,set,needT,source}`，宽度依次为 32／10／1／8 位。顶层拼出 42 位块号，隐含的低 6 位补零得到 48 位字节地址。 | P-INGRESS、P-GENERATE。补零来自 RTL 拼接，生产者仍需确认地址域、字段编码及等待行为。 |
| REQ（IO-011–019） | `io_req_ready` 1 位输入，`io_req_valid` 1 位输出。输出 `io_req_bits_{tag,set,vaddr,needT,source,pfSource,cdpPfDepth}` 分别为 32／10／44／1／8／5／2 位。地址重拆为 tag/set，属性和 source 取自 TRAIN。连接和弹性槽给出 `vaddr=0`、`pfSource=9`、`cdpPfDepth=0`，内部 7 位偏移无单独输出。 | P-GENERATE、P-RETIRE。逐字段观察可以复核导出值。路由、常量编码的适用性、是否需要虚地址或其他元数据，以及取数和填充结果由父级仲裁及消费者确认，见 OPEN-FIELDS。 |
| BORE（IO-020–109） | 无后缀组对应 RRT，组 1–8 对应学生 bank 0–7。RRT 的 `addr/addr_rd` 各 9 位输入，`wdata/rdata` 为 13 位输入／输出，`wmask` 与 `array` 各 1 位输入。学生各组的 `addr/addr_rd` 各 6 位输入，`wdata/wmask/rdata` 为 64 位输入／输入／输出，`array` 在组 1 为 1 位、组 2–3 为 2 位、组 4–7 为 3 位、组 8 为 4 位输入。各组的 `re/we/ack/selectedOH` 各 1 位输入。 | P-DFT。只用 `addr_rd` 的低 8 位（RRT）或低 5 位（学生）选择物理行。`ack` 由测试控制端驱动，`rdata` 无独立完成有效。高位裁剪、辅助字段及读回的集成义务见 OPEN-DFT。 |
| SRAM-CFG（IO-110–172） | 与 BORE 同样的九组，每组 `ram_hold/ram_bypass/ram_bp_clken/ram_aux_clk/ram_aux_ckbp/ram_mcp_hold/cgen` 各 1 位输入。模板用 `ram_hold` 压写，两个阵列包装接收 bypass 与时钟旁路输入，实际阵列实例无对应连线。 | P-RESET、P-DFT。辅助广播字段在供给闭包上未见对这些物理操作的驱动。父级绑值及真实宏所需行为尚待确认。 |

生成寄存项有效、弹性槽目标接受／内部消费、历史实际插入、RRT 逻辑读写接受、阵列使能／地址／写模式／位掩码、学习响应消费和相位提交都需要各自的观察。它们没有等价的顶层状态或事务 ID。历史或学习预期应按合法输入历史建立，待确认生成包可提供哪些只读观察。仅有 REQ 活动时只能归因到可区分的外部结果，BORE 读回也只能在已知触发及接管条件下证明相应行的内容。闭包没有公开 flush、replay、错误应答或下游预取完成。父级如需这些语义，须用实际连接和消费者合同确认。

### 跨实例追溯

| 要求 | 本层写者、读者与关键锚点 |
| --- | --- |
| P-INGRESS、P-GENERATE、P-RETIRE、P-CFG | 顶层形成 TRAIN 许可、备选地址及生成资格，REQ 将下游 ready 直接交给弹性槽，再独立屏蔽外部 valid。对照 `inputs/rtl/PBestOffsetPrefetch.sv:245-292,325-345,367-395,535-558`、`inputs/rtl/Queue1_PBestOffsetReq.sv:69-89,114-122`、`inputs/rtl/DelayQueue.sv:159-180,235-246`。 |
| P-HISTORY、P-RRT | 延迟队列先登记 42 位块号，再重建 48 位写地址。RRT 根据当前测试有效仲裁，并从 SRAM 数据导出匹配。扫写状态、测试选择与写保持在模板控制物理阵列。对照 `inputs/rtl/DelayQueue.sv:331-350,476-477`、`inputs/rtl/RecentRequestTable.sv:82-109,137-171`、`inputs/rtl/SRAMTemplate_308.sv:78-109,143-165`。 |
| P-TEACHER、P-STUDENT | 评分态由教师本地控制。指针更新及提交来自 `inputs/rtl/OffsetScoreTable.sv:744-770,888-897`，相位结果接入学生见 `inputs/rtl/PBestOffsetPrefetch.sv:386-397`。学生的 best 按较大当前覆盖、较大有符号置信、较小绝对偏移、较小有符号偏移依次比较。worst 的前两项取较小，后两项仍取较小。victim 依次取较小有符号置信、较小上相位覆盖、较大绝对偏移、较小有符号偏移。有效候选优于无效，字段全等时比较节点选右，最终没有单独导出的排序有效。三个选择器见 `inputs/rtl/SelectByFn.sv:128-306`、`inputs/rtl/SelectByFn_1.sv:128-306`、`inputs/rtl/SelectByFn_2.sv:128-308`。查询接受到更新及清理见 `inputs/rtl/StudentCoverageLearner.sv:732-766`、`inputs/rtl/StudentFilterTable.sv:235-450,547-798`。 |
| P-RESET、P-DFT | 顶层将 RRT 与各学生 bank 的 BORE 和 SRAM 控制直连至对应子实例。对照 `inputs/rtl/PBestOffsetPrefetch.sv:336-365,386-534`、`inputs/rtl/SRAMTemplate_308.sv:78-165`、`inputs/rtl/SRAMTemplate_309.sv:77-145`、`inputs/rtl/SRAMTemplate_310.sv:77-145`、`inputs/rtl/SRAMTemplate_312.sv:77-145`、`inputs/rtl/SRAMTemplate_316.sv:77-145`。实际行宽、使能、掩码与返回由 `inputs/rtl/array_256x13.sv:60-78,99`、`inputs/rtl/array_32x64.sv:60-78,228` 定义。bypass 与时钟旁路的连接边界见 `inputs/rtl/sram_array_1p256x13m13s1h0l1b_l2_pftch_rrt.sv:2-20`、`inputs/rtl/sram_array_1p32x64m1s1h0l1b_l2_pftch.sv:2-12,142-214`。 |

下列 `P-*` 沿用 rtl2spec 功能条目标识，补充 `P-CFG` 承接跨路径控制。行为锚点见 `inputs/rtl2spec/PBestOffsetPrefetch_design_document_zh.md:103-248`，静态复核见 `inputs/rtl2spec/PBestOffsetPrefetch_document_quality_review.md:13-40`。生成闭包及两份资料均为实现证据。供给的 `inputs/context/current_design_spec.md:3-30` 保留历史切点和待评审说明，当前派工明确要求独立依据，故当前功能项登记为 `inferred`，原七项保留 `open`。

### 检查点采样与证据

用测试端为每次真实 TRAIN 接受分配编号，并记录复位代际。没有顶层事务 ID 时，依靠可区分载荷、同沿事件及缓冲顺序关联身份。沿前取该沿许可、控制和载荷，沿后取登记状态。顶层字段以端口表为准。内部名称是供给 RTL 的只读观察候选，后续在实际生成包确认可取性。任何间接观察须能区分需要比较的两条轨迹。

地址算术、事件守恒、由已知写入计算读回值及稳定期间的载荷比较可由激励历史构造预期。功能条目中的具体政策目前均从闭包推断。若需要用观察到的偏移、资格或响应作为局部比较的输入，只能判该局部变换，整条选择、仲裁或学习路径仍由对应 OPEN 承接。所有检查点均是设计方案。

### 来源复核

按两份登记原稿复核 11 个行为组、10 项 `inferred` 功能要求、7 项 `open` 要求及 34 个检查点。附录 A 的 173 个端口与 155 入、18 出的统计一致，BORE `array` 组宽依实际顶层声明。表内行号分别对应设计原稿和质量报告。[逐行映射](../../../manifest/p_best_offset_prefetch.json)

| 原稿物理行 | 本层要求及检查办法 | 待确认责任 |
| --- | --- | --- |
| 106–152、292–295、679–683；报告 15–17 | `P-INGRESS` 在真实接受沿检查三方许可和扇出，并单计满队未插入。`P-GENERATE` 按实收地址与沿前偏移比较页界、旧置信和登记，跨页样本检查沿后无生成资格。`P-RETIRE` 按身份分别核对穿透、存槽、内部消费、外部握手及请求属性。 | `OPEN-HANDSHAKE` 由上下游裁定保持和屏蔽终态。`OPEN-FIELDS` 由生产者和消费者裁定地址可达性与字段编码。 |
| 61、118、134、150、166、378–380、560、564；报告 37 | `P-CFG` 分开核对生成沿使能、REQ 实时反馈门控及历史装载沿的延迟，核对既有倒计时不随配置改值。 | 配置提供者确认更新许可与稳定窗口，由 `OPEN-FIELDS` 承接。 |
| 154–184、296–297、689–695；报告 18–19 | `P-HISTORY` 按接受历史核对 15/16 槽、计数、满时并发释放和 FIFO 顺序。`P-RRT` 分开核对读压写、实存写字、截断别名、教师发出、E 沿读登记、E+1 响应和最早 E+2 消费。接管组另核物理访问。 | `OPEN-HISTORY` 由历史和学习负责人裁定满丢、别名及迟到响应归属。缺内部观察时只保留可区分的轨迹。 |
| 186–216、298–300、703–707；报告 20–21、38 | `P-TEACHER` 按实际消费序列核对轮询、计分及 T/T+1 提交发布。`P-STUDENT` 追踪查询、更新、T+1 捕获的旧排名和较新计数、T+2 旧池选择、清理及无 bank 写等待，分别结清。 | `OPEN-LEARN` 需要独立并列、阈值、代际及替换规则和可取的内部观察。 |
| 218–248、301–302、713–731；报告 22–23、39 | `P-RESET` 分开核对异步撤销、正常扫写、单沿抑制的缺行及复位后新身份。`P-DFT` 分开核对选择、实际地址、整字或位写及 E+1 读回，按已知初值和掩码判定写后字。 | `OPEN-DFT` 由平台、父级及 SRAM/DFT 负责人确认绑值、时序和合法并发。 |
| 354–370、581–599；报告 6–9、40、46–53、90–96 | 供给闭包的摘要可核对。文档结论是静态实现证据。检查计划使用输入历史推导可区分的局部预期。 | `OPEN-PROVENANCE` 需要当前父级绑定和独立复建回执。`OPEN-ORACLE` 需要适用于当前实例的独立合同和实际正反对照。 |

### 行为族与闭包边界

由训练生产、请求消费、控制配置、复位及测试接管的责任分配出发，再沿顶层扇出、队列、阵列模板、教师与学生状态反查。历史插入尝试和实际插入、学生更新级占用和物理写、教师测试发出和 RRT 逻辑接受各有独立归属。父级仲裁、缓存填充、系统收益以及可能存在的 flush、replay 和错误响应由父级验证承接。当前待分类的外部条款分别登记为生产者及消费者协议（OPEN-HANDSHAKE、OPEN-FIELDS）、学习政策（OPEN-HISTORY、OPEN-LEARN）、平台／宏绑值（OPEN-DFT）和配置证据及独立判据（OPEN-PROVENANCE、OPEN-ORACLE）。下列十组行为的结果依据均为 inferred，外部证据组为 open。

```yaml
kind: design
dut: p_best_offset_prefetch
behavior_groups:
  - id: G-TRAIN
    behavior: 训练准入与同沿分发
    source: inputs/rtl/PBestOffsetPrefetch.sv#L245-L292
    responsibility: 父级生产者负责有效、字段及保持规则。本层合成许可，将实收训练交给生成、历史和两条学习路径。
    requirements: [P-INGRESS, OPEN-HANDSHAKE, OPEN-FIELDS]
  - id: G-GENERATE
    behavior: 学习结果选择、偏移加法、同页校验与候选登记
    source: inputs/rtl/PBestOffsetPrefetch.sv#L245-L292
    responsibility: 本层按沿前选择和置信登记候选。地址域及字段含义由上下游确认，算法依据由学习负责人提供。
    requirements: [P-GENERATE, OPEN-FIELDS, OPEN-LEARN]
  - id: G-RETIRE
    behavior: 弹性槽接收、内部消费、REQ 交接与属性转交
    source: inputs/rtl/Queue1_PBestOffsetReq.sv#L69-L122
    responsibility: 本层跟踪缓冲和输出身份。父级仲裁与消费者承接请求后的取数和填充及取消合同。
    requirements: [P-RETIRE, OPEN-HANDSHAKE, OPEN-FIELDS]
  - id: G-CONTROL
    behavior: 发送控制、反馈等级与历史延迟的不同采样点
    source: inputs/rtl/PBestOffsetPrefetch.sv#L245-L292
    responsibility: 本层在候选、输出和延迟装载处应用不同控制。寄存器提供者承接编程合法域和切换时机。
    requirements: [P-CFG, OPEN-FIELDS, OPEN-HANDSHAKE]
  - id: G-HISTORY
    behavior: 历史插入、满丢、成熟与 FIFO 出队
    source: inputs/rtl/DelayQueue.sv#L159-L350
    responsibility: 本层保有接受块的延迟历史和队头身份。历史负责人确认丢弃及同拍优先级。
    requirements: [P-HISTORY, OPEN-HISTORY]
  - id: G-RRT
    behavior: 单口仲裁、截断匹配与读响应交接
    source: inputs/rtl/RecentRequestTable.sv#L78-L171
    responsibility: 本层区分写接受、物理写、读接受、响应及教师消费。历史及学习负责人确认别名和响应相位。
    requirements: [P-RRT, OPEN-HISTORY, OPEN-DFT]
  - id: G-TEACHER
    behavior: 教师轮询、评分、相位提交与公开结果
    source: inputs/rtl/OffsetScoreTable.sv#L311-L373
    responsibility: 本层维护候选评分及两种时间点的结果。学习负责人承接排序及迟到响应规则。
    requirements: [P-TEACHER, OPEN-LEARN, OPEN-HISTORY]
  - id: G-STUDENT
    behavior: 学生位图查询与更新、覆盖反馈、候选池与相位选择
    source: inputs/rtl/StudentCoverageLearner.sv#L389-L586
    responsibility: 本层跟踪 bank 物理访问、响应消费、排序和候选更替。学习负责人确认索引、计数和选择的代际约束。
    requirements: [P-STUDENT, OPEN-LEARN, OPEN-DFT]
  - id: G-RESET
    behavior: 复位撤销在途资格、学习恢复与正常启动清写
    source: inputs/rtl/SRAMTemplate_308.sv#L89-L165
    responsibility: 本层复位有效状态并驱动 RRT 扫写。平台与 SRAM 负责人承接释放、绑值及扫写缺行规则。
    requirements: [P-RESET, OPEN-DFT, OPEN-HANDSHAKE]
  - id: G-DFT
    behavior: 测试端阵列接管、物理写保持与读回
    source: inputs/rtl/SRAMTemplate_309.sv#L77-L145
    responsibility: 本层暴露九组测试接口及本闭包物理后果。父级与 DFT 负责人承接接管并发和电气时序。
    requirements: [P-DFT, OPEN-DFT]
  - id: G-INTEGRATION
    behavior: 当前父级实例与独立依据的适用边界
    source: inputs/rtl2spec/PBestOffsetPrefetch_document_quality_review.md#L6-L9
    responsibility: 本层结论绑定供给闭包。基线操作者承接复建及实例证明，设计与验证负责人承接独立判据。
    requirements: [OPEN-PROVENANCE, OPEN-ORACLE]
requirements:
  - id: P-INGRESS
    statement: >-
      TRAIN 接受在教师、学生与生成级同时许可时发生。该事件向教师发出测试、向学生接受查询及更新请求、向历史提出插入，
      并为生成级提供候选输入。历史满不回压 TRAIN，教师发出也不等待 RRT 接受。只有 TRAIN 有效且就绪才记一次接受。
    precondition: >-
      正常功能复位释放后，上游提供已知的块地址和属性。保持有效及载荷直到接受可用作暂定激励约束，
      当前生产者的实际保持和撤回规则由 OPEN-HANDSHAKE 确认。
    observation: >-
      顶层直接观察 TRAIN valid、ready 和四字段。待确认只读观察 s0_fire、教师测试 valid、
      学生过滤查询接受和历史实际插入，分别计数。
    timing: >-
      三方许可组合汇成 ready，沿 E 同拍接受和扇出。生成寄存项为空或弹性槽可接收时生成侧许可。
      弹性槽满且生成寄存项有效时拒绝新 TRAIN，单看 valid 不记事务。
    source: inputs/rtl/PBestOffsetPrefetch.sv#L245-L392
    basis: inferred
    next_action: 随 OPEN-HANDSHAKE 核对当前父级 TRAIN 发射条件及受阻时的载荷约束，再绑定三路只读观察。

  - id: P-GENERATE
    statement: >-
      学生选择使能时取其偏移，否则取教师偏移。以 48 位字节地址加 7 位有符号块偏移乘 64，按 48 位求模并比较新旧
      [47:12]。仅在同 4 KiB 页、允许发送、学生使能或教师未禁用且 4 位置信低于 14 时登记有效候选。
      跨页和门控失败仍可登记无效载荷，TRAIN 仍可进入历史及学习。
    precondition: >-
      TRAIN 在 E 真正接受，选择及置信由合法复位和训练历史建立。端口可编码的首尾地址及回绕仅说明可刻画的边界，
      生产可达性和地址政策见 OPEN-FIELDS。
    observation: >-
      顶层核对接受的 tag/set、needT、source 和对应有效 REQ。内部待观察沿前偏移、选择使能、教师禁用、
      置信和沿后生成项有效及地址。没有 REQ 的轨迹单独无法区分生成抑制、缓冲和对外屏蔽。
    timing: >-
      E 沿前值决定 E 沿后生成项。旧项在目标等待期间保留。同沿接受新 TRAIN 时可用新项替换被弹性槽接受的旧项，只有旧项接受时清除生成有效。
      教师相位脉冲沿按旧的公开禁用更新置信，禁用时加 2 并在上溢时置 15，否则非零减 1。
      同沿生成使用更新前的置信，复位初值为 0。
    source: inputs/rtl/PBestOffsetPrefetch.sv#L245-L292
    basis: inferred
    next_action: 向地址与学习负责人确认页边界、地址回绕、偏移来源优先级及置信策略，取得可区分正负偏移和置信 13／14 的独立依据。

  - id: P-RETIRE
    statement: >-
      一项弹性槽空时穿透有效生成项，下游不就绪时存槽。槽满时保持存项，下游就绪可内部消费，满槽同沿无法接收替换项。
      REQ 对外交接以外部 valid 与 ready 同沿为准。开门稳定期间保持输出字段及交付次序。
      若门控关闭且下游 ready 为高，当前闭包允许旧项无外部握手地被内部消费。
    precondition: >-
      槽状态从合法训练和背压历史建立。按开门稳定条件刻画正常交付，动态关门作为待确认协议边界，
      覆盖有无下游就绪及空穿透或满槽的不同前态。
    observation: >-
      直接采 REQ valid、ready 及 tag、set、vaddr、needT、source、pfSource、cdpPfDepth。
      有效项应呈现生成地址、TRAIN 的 needT/source 以及当前实现赋值 vaddr=0、pfSource=9、cdpPfDepth=0。
      内部另观生成项到弹性槽接受、满标志及 deq 消费。顶层没有下游完成响应。
    timing: >-
      E 接受 TRAIN 后可组合发布新候选，空槽开门时最早 E+1 对外交接。
      满槽消费后最早下一沿接受等待项。关门且 ready 低可留槽再曝光。缺少下游就绪和门控保持条件时无法给出固定退休上限。
    source: inputs/rtl/Queue1_PBestOffsetReq.sv#L69-L122
    basis: inferred
    next_action: 按 OPEN-HANDSHAKE 比较有无 ready 的关门轨迹，并让消费者确认顺序、终态与字段解释。

  - id: P-CFG
    statement: >-
      io_enable 在候选登记时参与有效条件，并实时与非零 io_fdbkDegree 一起屏蔽顶层 REQ valid。
      反馈 1、2、3 对此门控等价。开关和反馈不直接禁止 TRAIN 接受、历史或学习。
      延迟控制非零时直接装载，零映射为 300 拍。
    precondition: >-
      稳态功能刻画使用已知且稳定的控制值。动态切换只作供给闭包的边界刻画，合法值、缺省值与原子更新规则见 OPEN-FIELDS。
    observation: >-
      顶层直接采三个控制输入及 TRAIN／REQ 交接。需要只读确认生成有效、内部 deq 消费和历史尾槽计数装载。
    timing: >-
      发送开关在 TRAIN 接受沿决定新项有效。REQ 发布的开关与反馈实时作用且不冻结内部出队。
      历史在实际插入且所选槽旧计数为零的沿装载延迟，变更不重写在途计数。
    source: inputs/rtl/PBestOffsetPrefetch.sv#L245-L292
    basis: inferred
    next_action: 取得寄存器提供者的值域和更新时间合同，按生成、等待交接、历史插入三个采样点区分相邻控制值。

  - id: P-HISTORY
    statement: >-
      16 槽历史按接受的块号尝试插入。沿前已满时丢该次插入，即使同沿头项弹出也不补插。
      4 位头尾指针环绕，指针相等且第 15 槽有效时判满。每槽 10 位非零计数逐拍递减，仅允许成熟的有效队头以 48 位重建地址呈交 RRT。
      RRT 逻辑写接受才弹头，等待期间稳定呈交头地址，后入先成熟也不能越过队头。
    precondition: >-
      由复位和实际 TRAIN 接受建立环队，延迟值及 RRT 冲突由可追溯输入历史形成。需要对物理写作结论时关闭测试接管和写保持。
    observation: >-
      顶层 TRAIN 交接仅给出插入尝试。待观察头尾指针、槽有效与计数、插入、out valid/ready、逻辑弹出和实际阵列写。
    timing: >-
      E 插入并装载 L 后，若该项已在队头，最早在 E+L 沿后呈交、E+L+1 上升沿写接受。
      单口读和启动扫写可继续延长等待，测试接管或写保持下可能已逻辑弹出而无对应物理写。复位清历史有效和指针。
    source: inputs/rtl/DelayQueue.sv#L159-L350
    basis: inferred
    next_action: 向设计负责人确认满丢及同拍优先级，从合法复位历史区分最后一槽、满时同拍释放、回绕与后入先成熟。

  - id: P-RRT
    statement: >-
      单口 256×13 RRT 的教师读呈交优先于历史写，即使读在启动期尚未获准。写入有效位和 12 位截断标签并用同一 8 位哈希选行。
      读在低 26 位减去有符号块偏移乘 64 后，用 [13:6] XOR [21:14] 作索引并比较有效位和 [25:14] 标签。
      同索引异标签为 miss，截断别名可能 hit，响应随 6 位候选指针交给教师。
    precondition: >-
      从复位、扫写和已接受的功能历史建立已知内容。正常读写比较排除 BORE 接管和写保持，并区分启动期的受阻读。
    observation: >-
      顶层无功能 RRT 读写或响应端口。待观察教师测试发出、逻辑读接受和写接受、物理单口访问、
      s1／s2 响应及教师实际评分沿。顶层 BORE 读回只在可归因的阵列读触发下作物理内容观察。
    timing: >-
      E 逻辑读接受时登记比对上下文，正常路径同沿登记阵列行。E+1 沿后发布匹配结果，教师最早 E+2 在评分许可时采样。
      无教师读就绪反馈、重试或响应相位标签。接管可能改掉物理读来源而不取消逻辑返回资格。
    source: inputs/rtl/RecentRequestTable.sv#L78-L171
    basis: inferred
    next_action: 向历史及学习负责人确认截断别名、读写冲突和迟到响应归属，再用同索引异标签及截断别名的成对历史区分。

  - id: P-TEACHER
    statement: >-
      教师轮询 37 个候选，测试发出推进指针并在 36 回绕时增轮数。评分态的有效命中增加 5 位饱和分数，严格更高才换胜者。
      新分达到 31 或沿前轮数超过 49 时提交，相位末沿的新胜者可进入本次提交，提交发出许可取决于胜者分数非零。
    precondition: >-
      经复位和合法训练进入教师评分态，按 RRT 实际接受及返回历史建立候选得分。启动期测试发出仍可能推进指针。
    observation: >-
      顶层可观察训练和后续请求。待以只读方式区分测试有效与指针、命中消费、胜者、phaseEndPulse、
      phaseBestOffsetCommitted、phaseIssueEnable 及公开 prefetchOffset／prefetchDisable。
    timing: >-
      T 提交沿后登记一拍相位脉冲和相位结果。T+1 沿前学生看到本次提交，顶层置信取旧公开禁用。
      T+1 沿后公开教师结果刷新。复位公开偏移为 +2、禁用为 0，复位后建立评分前公开禁用可变为 1。
    source: inputs/rtl/OffsetScoreTable.sv#L311-L373
    basis: inferred
    next_action: 随 OPEN-LEARN 获取独立候选及排序合同，用并列、末次胜者、轮数阈值和跨相位迟到响应对照。

  - id: P-STUDENT
    statement: >-
      查询按地址 [16:6] XOR [27:17] 的高 5 位选行、低 6 位选位，八个 32×64 bank 并读。
      更新只发往有效候选且预测同页的 bank。无效行首写清除其他位，有效行写仅置目标位。
      相位末捕获 best/worst/victim 及训练数。教师允许发出且池中无匹配时才注入，优先最低空槽，满池时替换 victim。
      选择使能取所选旧槽有效且 11 位覆盖至少为捕获训练数向下整除 32，阈值可为零。
      训练数在合资格查询响应消费沿加一，无命中也计数。有效槽只在各自命中时增覆盖。两类 11 位计数均按位宽回绕。
    precondition: >-
      经正常复位和合法训练建立候选池与位图，只有应计入的有效查询响应作为学习输入。
      物理比较要求相关 bank 无测试接管与写保持，生产可达性由真实查询、相位和更新历史约束。
    observation: >-
      顶层只有 TRAIN 接受、等待及 REQ 结果，待观察查询握手、八 bank 的逻辑命令与物理操作、响应消费、
      行有效、排序索引、候选池、训练和覆盖计数及最终偏移/使能。功能写命令置行有效，需另证物理写。捕获的匹配及空槽信息与旧池选择分别跟踪。
    timing: >-
      E 接受查询，E+1 可消费响应。预测更新 E 捕获、E+1 登记命令、E+2 有效 bank 写入。
      更新级占用可在没有任何有效 bank 写时回压。教师 T 提交后学生 T+1 捕获排序索引和计数，
      索引对应 T−1 沿前排序输入，计数可含 T 沿消费。T+2 沿读旧池更新选择、置信与相位计数，
      同沿注入不参与此次选择。T+2 沿更新相位覆盖，保留存续槽旧当前覆盖作为上一相位值，注入槽清其上一相位覆盖。
      T+1、T+2 的清理抑制查询、更新和响应消费，清行有效而无 RAM 扫写。
    source: inputs/rtl/StudentCoverageLearner.sv#L389-L586
    basis: inferred
    next_action: >-
      向学习负责人确认排序字段和优先级、索引与计数是否须同代、阈值、替换及清理责任，
      取得末次响应改变排序、无 bank 写仍回压、旧槽与新注入可区分的依据。

  - id: P-RESET
    statement: >-
      高有效复位异步清请求资格与弹性槽占用，清历史、置信和响应资格，恢复教师、学生学习初值。
      学生清候选池和过滤行有效，选择初值为 +1 且禁用，学生 RAM 不扫写。普通启动路径对 RRT 扫写无效字，测试接管或 hold 可抑制物理清写但不暂停索引。
    precondition: >-
      平台在已知时钟条件下施加复位，正常扫写以无 BORE 接管和写保持为前提。
      同时发生测试控制或在途活动时按 OPEN-DFT、OPEN-HANDSHAKE 确认合法域。
    observation: >-
      顶层观测 reset、REQ valid 及恢复后的新 TRAIN/REQ。无效载荷与 BORE rdata 无清零要求。
      TRAIN ready 不代表复位或扫写完成。待观察资格、扫写索引、物理整字清写和学生行有效。
    timing: >-
      在复位断言传播后观察资格失效。RRT 有时钟时可在保持期写行 0，释放后的第 1 至 256 个上升沿依次扫行 0 至 255。
      被抑制的行无自动补写。无新接受时旧待发项不再成为对外交接，平台的最小脉宽及释放约束另取证。
    source: inputs/rtl/SRAMTemplate_308.sv#L89-L165
    basis: inferred
    next_action: 获取平台复位协议及 SRAM 绑值，核对在途资格取消、256 个实际扫写沿及学生首次有效数据来源。

  - id: P-DFT
    statement: >-
      各组 BORE ack 实时选择阵列操作来源。接管读写共用 addr_rd 的低位行号，RRT 整 13 位写，学生按
      selectedOH 与 64 位 wmask 门控写位。ram_hold 抑制最终写使能，保留读触发。学生零掩码无物理位写，
      但仍可登记地址。RRT 整字写不受选通或测试掩码影响。接管能改变物理阵列操作，功能侧逻辑就绪或资格不随接管变成物理确认。
    precondition: >-
      用已知写入建立可判定数据，在选中且无复位中断时分开驱动读和写。
      同沿读写、功能并发、扫写期间接管、辅助信号切换及高位地址别名的生产合法性由父级／DFT 合同确认。
    observation: >-
      顶层观察九组接管输入和 rdata。物理使能、写模式、地址与位掩码待只读确认。
      辅助 addr、array 无行选择效果。供给阵列不接 bypass 与时钟旁路控制，真实宏要求仍为 OPEN-DFT。
    timing: >-
      E 读触发登记地址，E+1 更新顶层 rdata，无返回握手。不接管时功能读也可触发该更新，单独写入不触发。
      若选中的读与有效写同沿，供给阵列在 E 写、E+1 可读回 E 沿后该行值。此项只刻画当前闭包。
    source: inputs/rtl/SRAMTemplate_309.sv#L77-L145
    basis: inferred
    next_action: 按 OPEN-DFT 核实 写入与读触发的合法顺序与绑值，分别核对 RRT 整字、学生部分及零掩码、hold 下仍可读和恢复路径。

  - id: OPEN-HANDSHAKE
    statement: TRAIN 背压时有效与载荷保持、动态关门时内部消费的终态和有界交付义务仍需当前生产者／消费者合同。
    precondition: 已驱动待接受 TRAIN，或生成项／弹性槽存在待交接 REQ，且可能发生背压、门控切换或复位。
    observation: 对齐 TRAIN/REQ 对外握手、弹性槽实际接受和内部释放，按输入和请求身份核对丢失、重复及再曝光。
    timing: 保持／撤回窗口、取消生效沿及最大等待条件待确认。
    source: inputs/rtl2spec/PBestOffsetPrefetch_design_document_zh.md#L354
    basis: open
    next_action: 上下游接口负责人提供 valid/ready、开关和取消合同，再用关门前后正反轨迹及满槽同拍释放核对。

  - id: OPEN-FIELDS
    statement: >-
      当前地址域、needT、source、pfSource、vaddr、cdpPfDepth 的合法值和消费者含义，以及反馈、开关和延迟的编程约束待定。
      当前导出宽度、常量和截断均有实现位置，消费者语义仍须独立确认。
    precondition: 使用能从当前父级发射的对齐地址、属性和配置组合，待获得 producer／consumer 编码表。
    observation: 逐字段比较合法 TRAIN 与 REQ，核对父级取值、拼接和常量处理以及配置源的写入。
    timing: 地址及属性按握手采样，配置域与合法切换窗口待确认。
    source: inputs/rtl2spec/PBestOffsetPrefetch_design_document_zh.md#L355
    basis: open
    next_action: 生产者、消费者与寄存器负责人提供地址、字段编码及配置合同，再比较正负偏移、页边界和不同属性。

  - id: OPEN-HISTORY
    statement: 满队丢弃、读写仲裁、截断匹配、启动和迟到响应的相位归属仍需独立设计规则。
    precondition: 由合法复位历史到达满队、冲突、扫写末尾或教师相位末沿。
    observation: 将插入、逻辑读写接受、物理读写、响应与消费逐项关联，区分相同索引不同标签及低位别名。
    timing: 确认满队同沿释放、扫写与训练重叠、迟到结果消费或丢弃的边沿。
    source: inputs/rtl2spec/PBestOffsetPrefetch_design_document_zh.md#L356
    basis: open
    next_action: 设计负责人确认丢弃、仲裁、匹配及消费规则，再建立满队、冲突和跨相位的区分性对照。

  - id: OPEN-LEARN
    statement: 教师末次评分、并列及提交规则，学生排序索引与计数／池的代际配对、阈值、暖机、替换及清理仍需独立算法。
    precondition: 从可达训练历史建立可区分的候选分数、覆盖、池状态和末次响应。
    observation: 对齐最后响应、教师提交、公开教师结果、学生排序捕获、旧池和最终选用偏移。
    timing: 确认 T、T+1、T+2 的相位归属及 T−1 排序输入是否符合规格。
    source: inputs/rtl2spec/PBestOffsetPrefetch_design_document_zh.md#L357
    basis: open
    next_action: 学习算法负责人给出独立选择和时序规则，再用末次响应、并列、不同代际和清理向量核对。

  - id: OPEN-DFT
    statement: 父级及 SRAM/DFT 的正常绑值、复位扫写缺行处置、测试接管与功能并发和电气时序仍需确认。
    precondition: 已定位当前基线的 BORE、SRAM 控制及实际阵列宏连接。
    observation: 对照父级绑值、物理写地址和掩码、预期读回及接管解除后的功能恢复。
    timing: 核准复位保持及释放、接管进入和退出、读回触发、hold 生效和允许的并发窗口。
    source: inputs/rtl2spec/PBestOffsetPrefetch_design_document_zh.md#L358
    basis: open
    next_action: 父级及 SRAM/DFT 负责人提供绑定、初始化和测试协议，在已批准条件下核对写入、屏蔽、读回和恢复。

  - id: OPEN-PROVENANCE
    statement: 供给闭包的字节身份已核对，当前父级实例、完整生成选项与外部复建回执仍待独立核对。
    precondition: 匹配 public-292ba8ef6 / DefaultConfig 派工、顶层身份和已盘点的 19 个 RTL。
    observation: 比对当前父级实例端口连接、生成清单和可验证回执，并以登记运行配方及构建回执绑定原生包。
    timing: 在将本层结论推广至当前父级或不同配置前核对，历史基线观察不作当前证据。
    source: inputs/rtl2spec/PBestOffsetPrefetch_document_quality_review.md#L6-L9
    basis: open
    next_action: 基线操作者提供当前实例、生成回执和配置清单，验证侧在构建阶段记录配方与闭包身份。

  - id: OPEN-ORACLE
    statement: 现有行为和时序预期均由供给 RTL 及其派生资料推断，关键预期仍需独立合同或经批准的参考模型。
    precondition: 独立资料须适用当前基线及合法输入域。新增资料由负责人提供并在重启后核对启动输入及其指纹。
    observation: 核对独立预期、实际输出、内部只读证据与有区分力的合法正对照和单错误对照。
    timing: 在功能签核前完成来源核定与对照运行，沿事件义务保留真实结论。
    source: inputs/context/assignment.md#L26-L33
    basis: open
    next_action: 设计与验证负责人取得独立合同或模型，纳入验收输入后复核 checker 并保留实际运行及失败证据。
checkpoints:
  - id: C-TRAIN-FIRE
    requirement: P-INGRESS
    stimulus: 复位后送有区别的对齐块和属性，逐种资源许可及受阻后恢复。
    observation: >-
      沿前 TRAIN 四字段及三方许可，核对沿后历史尝试及两条学习分发。
      s0_fire、_scoreTable_io_req_ready、_student_io_train_ready、s1_ready 取沿前，记录 io_train_{valid,ready} 和 io_train_bits 四字段。
    comparison: 统计实收输入，每沿至多一次，受阻沿无新事务。
    prohibited: 受阻沿不得生成新身份。
    completion: 将每次上升沿接受分配独立编号并关联各分发事件。
    missing_evidence: 顶层可判握手，三路原因需只读导出。
  - id: C-TRAIN-FANOUT
    requirement: P-INGRESS
    stimulus: 形成历史满、RRT 扫写和学生独立忙的输入历史。
    observation: >-
      并采实际测试发出、RRT 接受、历史尝试及实际插入、学生查询接受。
      沿前同时采 s0_fire、教师 io_test_req_valid、学生过滤 queryReq valid/ready 和历史 io_in_valid。沿后确认历史 tail 与槽状态。
    comparison: 与同一 TRAIN 身份对账，分开叶块的准入与反压。
    prohibited: 历史满或 RRT 读被拒不能凭端口观测补记一次实际插入或物理访问。
    completion: 每次接受解释三路去向及历史尝试是否落槽。
    missing_evidence: 需要子实例许可、测试及槽信号。
  - id: C-GEN-ADDR
    requirement: P-GENERATE
    stimulus: 用合法训练轨迹建立正负偏移 d。对 0<d<64 比较页内块号 63−d 和 64−d，对 −64≤d<0 比较可表达的 −d 和 −d−1。零偏移只比较同页。地址域两端和不可达组合单记。
    observation: >-
      接受沿的 tag、set、选择及 7 位偏移，沿后生成地址、属性、有效。
      E 沿前取 issueOffset 和两种选择输入，E 后读 s1_req_{tag,set,needT,source,valid}。REQ 沿用完整身份对照。
    comparison: 按 48 位地址算术及新旧页比较定位差异，缺独立算法和地址域。
    prohibited: 跨页或抑制项不得成为可见有效请求。
    completion: 每项归为有效登记或抑制，有效登记交由 C-GEN-OWN 和 C-REQ-SLOT 对账。
    missing_evidence: 地址政策和独立偏移规则由 OPEN-FIELDS、OPEN-LEARN 承接。
  - id: C-GEN-GATE
    requirement: P-GENERATE
    stimulus: 由复位或学习产生不同教师禁用、学生使能和置信，含 13/14。
    observation: >-
      同沿采选择、旧置信、旧公开禁用、相位脉冲和沿后新资格。
      沿前取 issueGate_conf、_scoreTable_io_phaseEndPulse、_scoreTable_io_prefetchDisable 和 _student_io_selectedEnable，沿后取置信与资格。禁用时旧值大于 12 则置 15。
    comparison: 比较优先级、同页/发送门控、置信加减饱和和同沿旧值。
    prohibited: 禁止新置信提前影响同沿候选，禁止非脉冲沿更改置信。
    completion: 分别结清 13/14 资格差异和脉冲更新差异。
    missing_evidence: 须有可达阈值历史及内部观察。
  - id: C-GEN-OWN
    requirement: P-GENERATE
    stimulus: 安排旧候选未接受、单独接受及与新 TRAIN 同沿。
    observation: >-
      采生成项有效、槽 enq、TRAIN 接受及新旧载荷。
      E 沿前取 s1_req_valid、_reqSkidBuffer_io_enq_ready、s0_fire 及候选字段，E 后核对 s1 归属。
    comparison: 旧项等待期间保有身份，接受一次后清除或同时换成新项。
    prohibited: 禁止待发有效项在无目标接受时被覆盖或重复送入。
    completion: 旧项持有、接收或复位失效逐项记账，新项用独立身份。
    missing_evidence: 不见槽接收时，外部 REQ 轨迹仅可证明已交接身份。
  - id: C-REQ-SLOT
    requirement: P-RETIRE
    stimulus: 发送门开放，建立槽空穿透、反压存入、满槽消费和等待生成项。
    observation: >-
      上升沿内部 enq/deq、槽满、外部握手和全载荷。
      沿前采 maybe_full、io_enq_valid/ready、io_deq_valid/ready 及 REQ 是否握手，沿后采 maybe_full。实际存入以 do_enq 为准。
    comparison: 用待发身份账比较顺序、稳定和唯一消费。
    prohibited: 稳定开门时无丢失、乱序、重复或满槽同拍换项，背压期间有效载荷保持。
    completion: 在提供足够 ready 的窗口排空生成项和槽并确认无额外握手。
    missing_evidence: 缺内部事件则只能对账外部顺序，有限窗口由激励保证。
  - id: C-REQ-MASK
    requirement: P-RETIRE
    stimulus: 按批准的切换规则建立槽满或空槽穿透后关闭发送，分别使下游 ready 高或低。
    observation: >-
      沿前门控、内部 deq、外部 valid/ready，全程追踪待发身份。
      沿前同采 io_enable、io_fdbkDegree、槽 deq valid/ready 和顶层 REQ valid/ready，沿后观槽和生成资格。
    comparison: 分别标记内部吸收、保留再曝光和外部交接，终态合法性待确认。
    prohibited: 禁止把屏蔽消费记成对外退休，或把保留身份和新身份混记。
    completion: 对每项记录内部消费、再曝光交接或复位撤销，切换是否合法由 OPEN-HANDSHAKE 判定。
    missing_evidence: 待协议确认的组合只作闭包表征，内部消费需可辨证据。
  - id: C-REQ-FIELDS
    requirement: P-RETIRE
    stimulus: 接受字段各异的同页候选并让下游按允许条件交接。
    observation: >-
      在每个可见 REQ 握手采 tag、set、vaddr、needT、source、pfSource、cdpPfDepth。
      对每个有效 REQ 在握手上升沿取 32/10/44/1/8/5/2 位完整字段，分别覆盖穿透和存槽。
    comparison: 以接受身份与候选算术比较字段，验证闭包常量，消费者解释留 OPEN。
    prohibited: 禁止比较无效时载荷，禁止将 vaddr 零值解释成完整虚地址或下游完成。
    completion: 最后一个预期身份交接后确认无额外可见交接。
    missing_evidence: 字段的消费者解释与地址转换规则仍待 OPEN-FIELDS。
  - id: C-CTRL-SEND
    requirement: P-CFG
    stimulus: 以稳定发送开关和反馈 0/1/2/3 建立正反轨迹，再安排合法切换。
    observation: >-
      TRAIN 沿的发送使能、REQ 沿的实时门控、历史和学习资格。
      E 沿前取 s0_fire、io_enable、io_fdbkDegree 和槽输出资格，E 后取 s1_req_valid。另采历史插入尝试、教师测试、查询接受。
    comparison: 比较生成及发布两处作用和三个非零反馈等价，核对学习仍可发生。
    prohibited: 禁止将反馈零视为禁止候选登记，或将发送关闭视为禁止训练。
    completion: 对照每个反馈值完成候选资格、可见资格及训练副路径三类比较。
    missing_evidence: 切换合法性待接口合同，内部资格待导出。
  - id: C-CTRL-DELAY
    requirement: P-CFG
    stimulus: 比较入队前后切换延迟，覆盖 0、1、1023 和尾槽已占用的反例。
    observation: >-
      插入沿延迟配置、尾槽旧/新计数及在途各计数。
      沿前取 io_pfCtrlOfDelayLatency 和实际插入尾槽旧计数，沿后取新计数，再按边沿追踪减至零。
    comparison: 零映射为 300，仅新装载采配置，既有倒计时连续。
    prohibited: 禁止因寄存器切换改写既有倒计时。
    completion: 每次实际装载都核对当沿的 10 位值及成熟时间。
    missing_evidence: 需要计数观察或可区分的排队和写接受轨迹。
  - id: C-HIST-FIFO
    requirement: P-HISTORY
    stimulus: 从复位建立 15/16 槽、满同沿写接受、指针回绕和不同成熟顺序。
    observation: >-
      插入尝试、实际插入、full、头尾、有效位和实际出队沿。
      沿前取 head/tail、valids_15、io_in_valid、io_out_valid/ready，沿后用指针和有效位辨别插入与弹出。
    comparison: 用延迟 FIFO 序列核对满丢和无越头，逐一解释尝试的去向。
    prohibited: 满分支禁止补插同沿释放槽，后入先成熟时仍不得绕过队头。
    completion: 将每次尝试登记为落槽或满丢，每个落槽登记为保持、弹出或复位失效。
    missing_evidence: 满丢无顶层回执，需要指针及有效位等内部证据。
  - id: C-HIST-DELAY
    requirement: P-HISTORY
    stimulus: 在队头设不同延迟并由合法教师读阻塞成熟头，随后恢复写许可。
    observation: >-
      E 装载、E+L 后队头 valid，写接受沿地址与物理写。
      采 E 装载、E+L 后的 io_out_valid 和沿前地址，最早 E+L+1 比较 io_out_valid/ready，另采阵列 RW0 物理写。
    comparison: 用时钟计数和头地址对账，等待稳定，逻辑弹出与物理写分开。
    prohibited: 禁止未成熟、被拒写时弹出，禁止等待中修改队头载荷。
    completion: 已去除争用后核对首次逻辑接受，正常路径逐项匹配物理写。
    missing_evidence: 有持续争用时不套固定上限，接管期物理义务按 OPEN-DFT。
  - id: C-RRT-ARB
    requirement: P-RRT
    stimulus: 从已知历史形成成熟写与教师读同沿，覆盖启动扫写期及正常期。
    observation: >-
      沿前读有效、读/写许可及启动状态，沿后阵列地址和使能。
      采 RecentRequestTable.io_r_req_valid、_rrTable_io_r_req_ready、io_w_valid/ready、模板 _resetState 与阵列 RW0_en、RW0_wmode、RW0_addr。
    comparison: 读有效压写，扫写可拒读，正常功能许可下最多一次物理访问。
    prohibited: 读有效抑制功能写，启动期无正常功能读写接受。
    completion: 退避的写保留，释放争用后与对应逻辑及物理写对账。
    missing_evidence: 顶层无仲裁或物理端口，需要只读路径。
  - id: C-RRT-MATCH
    requirement: P-RRT
    stimulus: 用已知功能写形成同标签和无效字。对换算后地址同时翻转 bit 14 与 bit 6 保留索引并改变标签，单独翻转 bit 26 建立截断别名。顶层可达性与子块隔离证据分别记录。
    observation: >-
      E 读地址及候选指针、E+1 结果和 E+2 实际教师采样。
      E 采 48 位读地址、7 位偏移、6 位 ptr 和实际阵列使能/行，E+1 后采 io_r_resp_{valid,bits_hit,bits_ptr}，E+2 沿前采评分许可。
    comparison: 以已写整字历史、截断索引标签算式及实际读序列核对命中和身份。
    prohibited: 异标签不得误命中，指针不得跨事务错配，抑制响应不得计分。
    completion: 当响应到达时对账匹配值及身份，后续教师消费由 C-RRT-RETURN 结清。
    missing_evidence: RTL 哈希为刻画依据，独立别名策略待 OPEN-HISTORY。
  - id: C-RRT-RETURN
    requirement: P-RRT
    stimulus: 构造读接受后靠近相位边界的响应，正常物理访问和测试接管分开。
    observation: >-
      跟踪读登记、物理读地址、响应 valid/hit/ptr、教师评分态和改分。
      E 取 s1_valid 登记和物理读源，E+1 后取 s2_valid 与 io_r_resp_bits_{hit,ptr}，E+2 沿前取评分 state，沿后核对目标分数。
    comparison: 每项区分接受、返回、有效消费或抑制，归属规则待独立依据。
    prohibited: 无返回资格不生成有效响应，拒绝的测试无隐式重试，miss 不改分。
    completion: 读发出、逻辑接受、响应发布、评分消费按身份或拍位逐项结清。
    missing_evidence: 既无顶层响应也无相位标签，需只读探针与独立归属规则。
  - id: C-TEACH-ROUND
    requirement: P-TEACHER
    stimulus: 从复位持续合法 TRAIN，区分启动被阻读、指针 36 回绕、轮数阈值。
    observation: >-
      发出沿的测试 valid、偏移和指针，沿后 ptr/round 值。
      发出沿采 io_test_req_valid、io_test_req_bits_{ptr,testOffset} 和 6 位 round，沿后核对 ptr 和 round。
    comparison: 以测试发出计数和候选表比较，读受阻不重复或冻结扫描。
    prohibited: 禁止以 RRT ready 作为扫描推进条件，非发出沿不得误进一项。
    completion: 比对至少一个完整候选轮次和复位后首项。
    missing_evidence: 候选表来自 OffsetScoreTable，独立候选集合仍由 OPEN-LEARN 承接。
  - id: C-TEACH-SCORE
    requirement: P-TEACHER
    stimulus: 以区分性合法 RRT 历史建立无命中、并列、饱和与末次新胜者。
    observation: >-
      评分沿的 state、响应 ptr/hit，沿后分数、胜者和相位提交。
      沿前采 state、respHit、io_test_resp_bits_ptr、st_i_score、bestScore、round，沿后采分数、胜者及 phaseEndPulse。
    comparison: 按实际消费的响应历史比较严格更高、31 或轮阈值提交。
    prohibited: 禁止无效、miss、非评分态更新分数，禁止并列换胜者及饱和回绕。
    completion: 评分次数、提交触发与末次胜者按每个相位对账。
    missing_evidence: 需要可区分的合法历史及独立得分、并列和阶段规则。
  - id: C-TEACH-PUBLISH
    requirement: P-TEACHER
    stimulus: 触发有分和无分相位结束，并在公开切换前后送可区分训练。
    observation: >-
      T、T+1 沿前后脉冲、相位偏移/许可、公开偏移/禁用及学生捕获。
      T 后采 phaseBestOffset、phaseIssueEnable 及 io_phaseEndPulse_REG，T+1 沿前取学生输入与旧公开禁用，沿后采公开结果。
    comparison: 各阶段按其发布时刻核对，置信采用旧公开禁用。
    prohibited: 禁止相位提交被计成 TRAIN 或 REQ 终态，禁止置信使用新公开禁用。
    completion: 用同一相位身份关联 T 后相位结果、T+1 更新及 T+2 学生选用。
    missing_evidence: 内部公开教师结果为子块接口，顶层顶多间接区分。
  - id: C-STUD-QUERY
    requirement: P-STUDENT
    stimulus: 用已知历史建立八 bank 的可辨命中和 miss，保持正常功能阵列模式。
    observation: >-
      E 查询接受与哈希，E 后八 bank 数据，E+1 响应消费和计数。
      E 沿前采 StudentFilterTable io_queryReq valid/ready、行位哈希及各 bank 物理读，E+1 沿采 io_queryResp_valid/bits_0..7、pool valid、清理及计数。
    comparison: 由更新历史重建位图并比较行、位、响应资格及覆盖增量。有效消费无论是否命中都增加训练分母，各有效槽仅在命中时增加覆盖。两类计数按 11 位回绕。
    prohibited: 禁止无效行或无效槽产生覆盖增量，禁止清理边界消费。
    completion: 每条接受查询关联有效响应及被消费或明确抑制。
    missing_evidence: 缺八 bank、消费或位图证据时仅记录外部轨迹，独立算法尚缺。
  - id: C-STUD-UPDATE
    requirement: P-STUDENT
    stimulus: 用合法历史形成无候选、跨页、首写及同一行重写。
    observation: >-
      E 捕获、E+1 命令、E+2 每 bank 地址、掩码、物理写与逻辑有效。
      E、E+1、E+2 追踪更新级，E+2 沿前采 s2_writeEnable 与各 bank 逻辑有效、行、数据/掩码、RW0 使能，沿后采行有效。无写等待须同沿 TRAIN valid=1、ready=0、清理低且八路写命令皆低。对照 TRAIN valid=0 及更新不占用。
    comparison: 比较页内资格、首写与保留位规则，空更新仍可占用和回压。
    prohibited: 禁止跨页或无候选写入，禁止重写破坏其余位，禁止用行有效代替物理写确认。
    completion: 每次更新解释 bank 写或空操作及占用释放，正常模式核对写后内容。
    missing_evidence: 需要逐 bank 观察，涉及接管时另登记实际物理结果。
  - id: C-STUD-RANK
    requirement: P-STUDENT
    stimulus: 形成不同覆盖、置信、偏移及并列样本，令 T 沿末响应能区分排序代际。
    observation: >-
      T−1、T、T+1 沿前排序输入、索引、计数和响应消费。
      T−1 至 T+1 采三选择器输入和 chosen_bits、phaseTrainCount、endBestIdx、endWorstIdx、endVictimIdx、endTrainCount。
    comparison: 依 best/worst/victim 元组和流水拍对照，捕获索引与计数分别记账。
    prohibited: 禁止假定捕获计数和索引同代，禁止给无独立 valid 的索引补出资格。
    completion: 对账每个排序比较和末响应是否进排序、分母及旧槽覆盖。
    missing_evidence: 排序与代际预期目前来自 RTL，须独立规则和可见索引。
  - id: C-STUD-SELECT
    requirement: P-STUDENT
    stimulus: 建立无效池、命中、空槽、满池和训练数 31/32 两侧的可达历史。
    observation: >-
      T+1 捕获规则和旧计数，T+2 读旧槽、注入、选择、置信及清理。
      T+1 后采 endHasMatch、endHasFree、endFreeIdx、endBestIdx、endVictimIdx、endIssueEn 及捕获训练数。T+2 前后采旧池、新池、选择和计数。
    comparison: 比较旧池选择、阈值、匹配不注入及最低空槽/替换，核对取消副作用。
    prohibited: 禁止匹配时重复注入，禁止新注入参与同沿选择，禁止边界响应消费或偷偷扫学生 RAM。
    completion: 选择、置信、替换和计数清除各有终态。以已消费有效响应数构造 31 和 32 的阈值对照，空选择在 T+2 以旧槽无效判定。
    missing_evidence: 需独立学习政策和只读旧池与捕获字段。
  - id: C-RESET-STATE
    requirement: P-RESET
    stimulus: 复位覆盖空闲、候选等待、槽满、延迟历史及过滤响应。
    observation: >-
      断言传播后读资格和初值，释放后首项及更新。
      异步断言传播后观察 s1_req_valid、maybe_full、历史槽有效、RRT s1/s2_valid、学生查询和池有效，后续按沿观测顶层。
    comparison: 用复位 epoch 对账，旧身份不泄漏，无效载荷不作为比较依据。
    prohibited: 禁止旧有效身份重现，禁止对无效载荷及 BORE rdata 强加清零。
    completion: 复位前未结项进入撤销记录，释放后以新 epoch 的实收身份开始。
    missing_evidence: 断言和释放的生产窗口由平台合同确认。
  - id: C-RESET-SWEEP
    requirement: P-RESET
    stimulus: >-
      正常模式下保持及释放复位，确认扫写访问及学生 RAM 保留。对照组先预置非零 RRT 行，仅在释放后该行应被扫写的沿拉高 hold，
      扫尾后用受控读回核对该行与相邻行。测试接管另由 C-DFT-SELECT 和 OPEN-DFT 约束。
    observation: >-
      保持期时钟和释放第 1–256 沿的 RRT 物理行、字、写使能及清表状态。
      采 _resetState、_resetSet 及实际 RW0_en/wmode/addr/wdata，学生侧采 row-valid 和物理写使能。
    comparison: >-
      正常组逐沿比较 RRT 实际零写；hold 对照核对当沿无物理写、索引下一沿仍推进、该行保持预置字且相邻行已清零。
      学生只清逻辑有效，TRAIN ready 不作 done。依据为原稿第 228、716–717 行及 inputs/rtl/SRAMTemplate_308.sv:89-108,143-159。
    prohibited: 正常条件下禁止漏清任何 RRT 行，学生不发 RAM 扫写。
    completion: 对保持期行 0 和释放后 256 行对账，记录抑制沿造成的缺行及无自动补写。
    missing_evidence: 需物理探针或可判定读回，宏和绑值由 OPEN-DFT 承接。
  - id: C-DFT-SELECT
    requirement: P-DFT
    stimulus: 在批准测试顺序下以可辨数据刺激各组接管，分开读写，比较地址别名。
    observation: >-
      沿前 ack、addr_rd、测试和功能资格，沿上实际阵列使能/行。
      分别采九组 bore_ack 与 bore_addr_rd，测试/功能控制及对应 RW0_en、RW0_addr、RW0_wmode。
    comparison: 九组分别核对低位选择、辅助信号及功能资格与物理路径。
    prohibited: 测试附加 addr、array 和被裁高位不能改变当前闭包行号，禁止将功能准入计为物理确认。
    completion: 逐组对账选中、未选及低位别名，并验证转回功能路径。
    missing_evidence: 高位别名、并发和辅助控制的合法性待父级。
  - id: C-DFT-WRITE
    requirement: P-DFT
    stimulus: 先写已知字，再覆盖 RRT 整字、学生部分与零掩码、selectedOH 和 hold。
    observation: >-
      写沿物理写模式、位掩码、行地址，随后合法读回。
      E 沿前采 bore_we/wdata/wmask/selectedOH、ram_hold 及实际位写，后续按 C-DFT-READ 读回。
    comparison: 用已知字和位掩码算出更新，未选择位及其他行保持。
    prohibited: hold 压写，学生零掩码不写位，未选位与邻行保持。
    completion: 每次测试写由观测行值确认实际写入、屏蔽或空掩码，RRT 判整 13 位。
    missing_evidence: 物理事件与可判定读回缺一时不能证明完整写路径。
  - id: C-DFT-READ
    requirement: P-DFT
    stimulus: 执行分离读写、功能读后读回及已批准的并发条件。
    observation: >-
      E 读地址和触发，E+1 rdata；并采 hold、实际写和复位。
      E 沿取实际读触发及地址，E+1 后采 13 位 RRT 或 64 位学生 bore_rdata。条件性并发另记同沿写实际值。
    comparison: >-
      独立读、未选中的功能读和 hold 下的读按触发地址及已知字比较 E+1 返回。仅写且无前次读在途时比较旧返回保持。
      选中读写并发的闭包表征若观测到 E 实写且无复位中断，E+1 用 E 后字比较。期望由预置字、写数据及该阵列的整字或位掩码规则计算。
      依据为原稿第 240、725–729 行及 inputs/rtl/SRAMTemplate_308.sv:89-114、inputs/rtl/SRAMTemplate_309.sv:87-103。并发合法性由 OPEN-DFT 承接。
    prohibited: 只有写且无读触发时禁止更新读回，hold 时不能据写被压断言读也被压。
    completion: 按每次触发核对 E+1 和返回保持，功能读与测试读都明确来源。
    missing_evidence: 无读回 valid 或握手，复位中断及并发政策由 OPEN-DFT。
  - id: C-OPEN-HS
    requirement: OPEN-HANDSHAKE
    stimulus: 取得当前生产者与消费者协议后，建立背压、关门和复位在途组合。
    observation: >-
      沿前两端握手和槽事件，逐身份追踪载荷与取消。
      同沿保留 TRAIN、REQ、门控、槽 enq/deq 与候选身份。
    comparison: 用批准的保持/撤回规则和有界公平条件关闭。
    prohibited: 禁止重复退休或擅自丢弃要求保持的身份。
    completion: 接口负责人批准终态及公平上限后，每个待处理项须在该规则下结清。
    missing_evidence: 缺当前上下游 valid/ready、撤回及动态切换合同。
  - id: C-OPEN-FIELDS
    requirement: OPEN-FIELDS
    stimulus: 取得当前字段与控制表后选合法端点、属性和切换。
    observation: >-
      按真实交接和装载沿采连续端口字段及父级连接。
      观测字段宽度、常量、上下游编码和 48 位地址拼回，采实际控制使用沿。
    comparison: 由编码表与消费者约定判定完整字段、裁剪及合法控制值。
    prohibited: 禁止通过补零或截断默认填补消费者仍可能需要的字段。
    completion: 取得字段、配置及地址合同后，逐一比较已接受的合法端点与实际交接。
    missing_evidence: 缺当前编码表和消费者解释，尤其 vaddr、pfSource、cdpPfDepth 及配置更新。
  - id: C-OPEN-HIST
    requirement: OPEN-HISTORY
    stimulus: 取得历史规则后，从合法历史形成满、争用、别名和跨相位。
    observation: >-
      沿实际插入、许可、物理访问、响应和消费跟踪。
      采沿前满状态、同沿实际头释放、RRT 许可和阵列数据，按发出及评分的不同相位观察。
    comparison: 以独立的仲裁、别名和相位规则裁定负面对照。
    prohibited: 禁止把满丢未归因、物理写缺失或迟到误消费解释为正常。
    completion: 历史及学习责任方确认规则后，分别结清写、读及相位的边界对照。
    missing_evidence: 缺独立队列、仲裁和截断及迟到响应政策。
  - id: C-OPEN-LEARN
    requirement: OPEN-LEARN
    stimulus: 取得独立算法后建立暖机、并列、末次更新及池替换轨迹。
    observation: >-
      按 T−1 至 T+2 的沿前后检查排序、计数、池、结果。
      观察实际最后消费、phaseEndPulse、捕获索引和计数、旧池比较及新选择。
    comparison: 以独立算法裁定 winner、代际、阈值、清理和替换。
    prohibited: 禁止接受算法同源自比对或把 `chosen_bits` 当独立参考。
    completion: 算法负责人给出适用规则后，核对正、反向量并闭合每项学习义务。
    missing_evidence: 缺独立教师及学生算法与时序合同。
  - id: C-OPEN-DFT
    requirement: OPEN-DFT
    stimulus: 取得平台、父级和宏绑定与时序合同后，在许可窗内进入退出接管。
    observation: >-
      复位及接管前后采功能和物理资格、写掩码和定时读回。
      采复位边界、模板选择、功能就绪、物理读写和 E+1 rdata，并核对宏实连。
    comparison: 对照批准的绑值、清理、回读与恢复责任。
    prohibited: 禁止以逻辑资格推定物理写成功，禁止扩展到未批准并发。
    completion: 由平台、父级及 SRAM/DFT 负责人确认清写、抑制、读回和恢复的终态。
    missing_evidence: 缺父级绑值、合法测试时序和宏行为资料。
  - id: C-OPEN-PROV
    requirement: OPEN-PROVENANCE
    stimulus: 以当前基线实例、完整配方和供给清单组织静态核对。
    observation: >-
      核对父级真实绑定、19 个闭包成员指纹及后续构建回执。
      无时钟采样。以输入盘点摘要、当前实例连线、完整生成配置和原生构建回执对照。
    comparison: 验证同一基线和实例链，静态检查无时钟采样。
    prohibited: 禁止混用历史基线、顶层同名包或配置标签。
    completion: 基线操作者提供实例和独立复建证据后，建立从来源到实际运行的版本链。
    missing_evidence: 缺当前父级实例和完整生成回执。
  - id: C-OPEN-ORACLE
    requirement: OPEN-ORACLE
    stimulus: 取得适用于当前实例的独立条款或模型，构造成对合法规则及单错误对照。
    observation: >-
      采和各功能点一致的真实资格、字段、沿和结清事件。
      逐项保持驱动历史、沿前握手、沿后状态、比较输入及最后义务。
    comparison: 对照独立 expected 和 checker 变异对照，源码及只读探针仅作观察。
    prohibited: 禁止用 DUT 状态修补期望，禁止用只命中覆盖或未判定轨迹作通过证据。
    completion: 设计与验证负责人核准独立依据后，用区分性对照验证比较器并结清实际执行结果。
    missing_evidence: 当前供给文件与其派生文档不提供独立算法证明。
```
