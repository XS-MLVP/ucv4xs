

## 2026-12-27 新基线接入

本次绑定 `public-9b0eeb0a5 / DefaultConfig`，顶层为 `TXSNP`。已核对完整叶级 RTL，仅第一行生成工具版本注释不同。构建选项除并发数与超时外一致。复用范围限于此叶模块，父级行为需另行确认。

原任务 `task-000004` 在 `public-292ba8ef6` 完成，原始行覆盖率 3/5（60%），全选 30 PASS。保留 **INCOMPLETE** 和全部开放义务。详见[来源清单](../../../manifest/txsnp.json)。下文的版本、运行及验收描述均按原任务日期理解，未将旧结果计作新基线实测。

# TXSNP 设计规格

## 本次对象与版本

本轮验证对象是 LLC 发往下游的 snoop 任务适配叶模块 `dut:llc/txsnp`。逻辑 DUT 和 testbench 均为 `txsnp`，RTL top 为 `TXSNP`，跨基线模块 ID 为 `M-12ccfc6d5d17`。

| 来源 | 核对结果及用途 |
|---|---|
| INPUT-PROVENANCE.json (归档路径：`../../../../INPUT-PROVENANCE.json`)、派工 (归档路径：`../../../../inputs/context/assignment.md`)、基线元数据 (归档路径：`../../../../inputs/context/baseline.json`) | 本轮锁定 `public-292ba8ef6 / DefaultConfig`，XiangShan commit 为 `292ba8ef6aa8095595a480d08030cbfbd1947259`。来源清单记录闭包回执 SHA256 `4e52f5c6539b76f5cd3947928041f64291f23cafe0b47818f469c58e1c5341df`。闭包回执原件未随本轮输入提供。 |
| 本次 RTL (归档路径：`../../../../inputs/rtl/TXSNP.sv`)、工具输入清单 (归档路径：`../../../results/input_inventory.json`) | 单文件闭包，共 38 个物理行，头部标识 CIRCT firtool-1.149.0。实读 SHA256 为 `de476d00911d2accd114d3984b735f1449258c93edfb03e024249383f4e7bd63`，与来源清单、`UTProject inspect` 和盘点 JSON 一致。该 top 没有显式 RTL 参数，下面的位宽取自本次生成端口。 |
| 根 workspace.json (归档路径：`../../../../workspace.json`)、历史设计草稿 (归档路径：`../../../../inputs/context/current_design_spec.md`) | `public-e716c7658 / DefaultConfig / 单核 / CHI E.b / OpenLLC` 是历史绑定样本，带 `--fpga-platform --reset-gen`。样本为 `XSTop.chi_openllc_opt.slices_0.txsnpUp`，记录的直接父级为 `Slice_4.txsnpUp`（生成 RTL 第 1029 行），Chisel 声明为 `XSCache/src/main/scala/openLLC/chi/TXSNP.scala:26`。本次只提供叶模块闭包，当前基线的实际父实例、完整生成选项和协议参数有待源码证据复核。 |
| 输入来源说明 (归档路径：`../../../../INPUT-PROVENANCE.md`)、历史验证草稿 (归档路径：`../../../../inputs/context/current_verification_spec.md`)、历史 testbench README (归档路径：`../../../../inputs/context/current_testbench_README.md`) | 盘点采用 `derive`，`documents` 和 `document_paths` 为空。派工、根脚手架和 `inputs/context/` 的五份文件用于范围与集成背景。退役的独立规格任务 `task-000055`、旧 Excel 状态和历史运行结论仅为历史记录。启动时没有已登记的独立行为文档。 |

## 启动后补充材料及适用范围

操作者于启动后提供只读材料 leaf-contract-research-2026-12-10.md (归档路径：`../../../../leaf-contract-research-2026-12-10.md`)，SHA-256 `75d1ae310ecafc80786c4ef3ee479312de5fcf833d10afcc90e5083251980484`。材料标明基线 `public-292ba8ef6`、XiangShan `292ba8ef6aa8095595a480d08030cbfbd1947259`、Utility `eb8e12b00a33e4716e7778175f6dd45b7a3a9ede`、XSCache `a041f0750e8aa2a831298977e3fac3fbdde7c93b`，并引用 CHI E.b IHI 0050E.b §4.3、§4.9–4.10、A.4 表 A-10。该摘要指出普通和转发 snoop 的合法字段涉及 FwdNID、FwdTxnID、DoNotGoToSD、RetToSrc；但表格原文及 XSCache 固定提交的源码文件未在本工作区提供，不能从摘要恢复具体 opcode、字段有效组合或发布许可。本材料是启动后补充，不能回填为启动时盘点输入或 `confirmed` 要求。交接时在唯一 `source_manifest` 记录材料路径、上述 SHA-256、提交号和相关验证证据。

对本地只读 RTL `inputs/rtl/TXSNP.sv`，已按 SHA-256 `de476d00911d2accd114d3984b735f1449258c93edfb03e024249383f4e7bd63` 复核：L27 ready 反向直通，L28 valid 正向直通，L33 地址按 `{tag,set,bank,3'b000}` 组合，L36 单路 mask 直通。其位级结构与补充材料描述相符，可用于叶端组合探针 expected；XSCache producer/consumer 连接是否属于当前闭包及真实生产可达性仍需固定源码和当前基线集成接线证明。CHI 字段合法性、opcode 高位语义、父级接受包装、mask 路由、重发与 credit 保持 OPEN。


## 工程入口

`UTProject scaffold` 为本轮生成单 DUT 工程 `ut_project`（Python 包 `workspace.ut_project`）。其 [schema2 登记](../../../workspace.json) 中 DUT `txsnp` 对应 testbench `txsnp`，盘点的 bench 是工程根 `.`。登记入口为 `env/__init__.py`、`tests/` 和唯一 fixture 注册点 `conftest.py`，后续阶段在这些位置接入真实环境和用例。[pytest.ini](../../../pytest.ini) 选择 `tests`，`toffee.toml` 指向原生包目录 `dut`。设计和验证主规格分别位于 `docs/spec/design/txsnp.md` 和 `docs/spec/verification/txsnp.md`。根脚手架的 `testbenches/txsnp/` 路径和 ucv.json (归档路径：`../../../../ucv.json`) 中的 `TxsnpDut` 导出名记录原仓接入背景。

后续构建沿用 ucagent-ut.yaml (归档路径：`../../../../ucagent-ut.yaml`) 登记的原生配方：`inputs/rtl/TXSNP.sv`、top `TXSNP`、2 jobs、1800 秒预算、`timing: false`、空附加文件列表、宏与 include 目录。运行配置为 seed 1、1 worker。构建和运行均留待授权阶段。

## 责任、接口与合法域边界

按本次叶模块的端口划定 UT 切点。上游 LLC 任务生产者负责形成有效 snoop 任务、选择目标并提供地址分量、事务身份及控制字段。TXSNP 在任务入口与 snoop 输出之间适配握手、负载和目标掩码。下游消费者通过 `io_snp_ready` 提供接收许可，父级和 CHI 链路承接仲裁、路由、链路进度、响应和全系统一致性。生产者接受条件、消费者约束及当前基线的准确接线仍需各接口负责人确认。

| 可观察面 | 本轮 RTL 观察与候选解释 | 仍需确认的合同或承接 |
|---|---|---|
| 接受、背压与时间关系 | 第 27–28 行将下游 ready 接到任务 ready，将任务 valid 接到 snoop valid，候选行为为组合直通（inferred）。本叶块无时钟、复位、存储和取消端口。 | 上游在阻塞期间何时须保持负载与掩码，以及父级在哪一相位计入接受，保持 OPEN。复位、撤销和跨拍完成由集成层定义并验证。 |
| 事务字段、转发身份和控制位 | 第 29–31、34–35 行组合传递 txnID（12 位）、fwdNID（11 位）、fwdTxnID（12 位）及两个 1 位控制字段（inferred）。 | opcode 对这些字段的有效条件、允许组合、身份生命周期及消费者可忽略的字段保持 OPEN。 |
| opcode 及地址 | 第 32–33 行输出 5 位 opcode，取 7 位输入的低 5 位。45 位 snoop 地址由 tag（27 位）、set（13 位）、bank（2 位）和 3 个低位零拼接（inferred）。 | 合法 CHI 编码及输入高两位约束、地址单位和对齐、拼接顺序是否满足消费者预期，保持 OPEN。 |
| 目标掩码 | 第 36 行将单路 `io_task_bits_snpVec_0` 接到 `io_snpMask_0`（inferred）。 | 全零掩码是否合法、掩码相对 valid 的消费时机及多目标拓扑由生产者和父级合同确认。本轮端口观察范围为一路。 |

## 验证风险与覆盖目标

- 优先核对 opcode 截断与输入合法域、地址单位与边界位、事务身份和转发字段互换、控制位与掩码关联、组合采样相位和背压下的接受义务。端口极值或高位翻转可以用于结构探查；生产可达性须另有依据。后续将提交给 checker 的事务与真实 DUT 的接受和比较逐项对账，防止空比较、重复或遗漏。
- 依 COVERAGE-POLICY.json (归档路径：`../../../../COVERAGE-POLICY.json`) 和运行配置，原生 line 目标 **99%**，branch **99%**，toggle **90%**。后续按真实构建的物理计数器核对分母、零点和实际覆盖。未采集的指标、未命中点和有依据的不适用项分别记录。
- 功能覆盖使用 Toffee 默认目标，每个正权重 cover group、point 和 cross 各为 **100%**，仅在验证合同明确另定时遵循其目标。必验场景、覆盖缺口审阅和退出门槛按原工作流执行。

## 报告交付与硬件验收

- **报告交付**要求完成已配置的完整 stock ToffeeUT 流程并通过各阶段 Checker，分别报告本基线的构建、冒烟、功能判定和覆盖。后续报告引用当前输入与配方匹配的构建回执、签名全量运行、实际种子、精确 nodeid、必要波形窗口及同轮覆盖。允许披露残余并按原状态交付，保留真实 FAIL、ERROR、UNCERTAIN 及其他实际状态，逐项列出覆盖缺口、未运行或不可观察范围、独立规格 OPEN、证据、影响和关闭条件。真实设计失败保留并按要求归因，验证设施问题由验证侧修复后复验。
- **硬件验收**要求本基线的全部适用必验行为以合法输入到达真实 DUT，完成有效观察、独立预期比较和事务义务对账，并满足原生及功能覆盖目标和原工作流门槛。真实失败、未完成的必验比较和完成义务、未满足的覆盖目标或影响判定的独立规格 OPEN 均阻塞对应硬件通过。未达条件时保留 FAIL 或 INCOMPLETE 等真实结论。
- **残余关闭**由 LLC 任务生产者、snoop 消费者及父级接口负责人提供当前基线的版本化设计/协议、接线和参数依据。验证侧在取得独立资料后请操作者将其作为只读输入登记并重启，再核对受影响的要求和合法域，补齐独立判据、用例与运行证据。状态按 `inferred`、`open` 和有独立来源才适用的 `confirmed` 记录。发生规格与实现差异时保留两侧原件。
- **阶段完成范围**涵盖此前的输入盘点、验证规划和 DUT 功能理解，以及本轮的行为分组、功能点、检查方案和来源复核。场景实现、构建与仿真留待对应的授权阶段。本范围执行用例数为 0，功能和覆盖判定均待执行。

## 本基线端口全量对账

本次 `inputs/rtl/TXSNP.sv` 第 3–24 行列出 22 个端口，其中 12 个输入、10 个输出，全部为定宽无符号位向量或标量。下表从当前闭包读取方向、位宽及连接关系，尚未对生成的 Python DUT 封装执行检查。输入为叶模块的驱动面，输出为叶模块的观察面。每一项关联下方稳定需求 ID，供后续行为分组使用。

| 叶模块输入（方向、宽度） | 叶模块输出（方向、宽度） | RTL 赋值位置及观察对应 | 需求 |
|---|---|---|---|
| `io_snp_ready`（in, 1） | `io_task_ready`（out, 1） | L27，反向许可直通 | TXSNP-READY |
| `io_task_valid`（in, 1） | `io_snp_valid`（out, 1） | L28，正向有效直通 | TXSNP-VALID |
| `io_task_bits_txnID[11:0]`（in, 12） | `io_snp_bits_txnID[11:0]`（out, 12） | L29，任务事务身份 | TXSNP-TXNID |
| `io_task_bits_fwdNID[10:0]`（in, 11） | `io_snp_bits_fwdNID[10:0]`（out, 11） | L30，转发节点身份 | TXSNP-FWDNID |
| `io_task_bits_fwdTxnID[11:0]`（in, 12） | `io_snp_bits_fwdTxnID[11:0]`（out, 12） | L31，转发事务身份 | TXSNP-FWDTXNID |
| `io_task_bits_chiOpcode[6:0]`（in, 7） | `io_snp_bits_opcode[4:0]`（out, 5） | L32，输入 [4:0] 投影，高两位无对应输出 | TXSNP-OPCODE |
| `io_task_bits_tag[26:0]`（in, 27）、`io_task_bits_set[12:0]`（in, 13）、`io_task_bits_bank[1:0]`（in, 2） | `io_snp_bits_addr[44:0]`（out, 45） | L33，addr[44:18] 对应 tag，addr[17:5] 对应 set，addr[4:3] 对应 bank，addr[2:0] 为 0 | TXSNP-ADDR |
| `io_task_bits_doNotGoToSD`（in, 1） | `io_snp_bits_doNotGoToSD`（out, 1） | L34，控制位直通 | TXSNP-DONOTGOTOSD |
| `io_task_bits_retToSrc`（in, 1） | `io_snp_bits_retToSrc`（out, 1） | L35，控制位直通 | TXSNP-RETTOSRC |
| `io_task_bits_snpVec_0`（in, 1） | `io_snpMask_0`（out, 1） | L36，一路目标选择位 | TXSNP-MASK |

## 采样、输入域与责任交接

- **叶模块时间关系。** 第 27–36 行均为连续赋值。当前闭包没有时钟、复位、内部寄存器、缓冲、撤销、异常报告或响应端口。叶模块的检查前提为所有相关输入稳定在指定二态向量，完成组合求值后于同一稳定观察点采齐输入和所有输出。后续测试环境需以实际封装的组合求值方式确认采样相位。当前规格尚无动态样本。对于握手，仅能观察同一快照中的 `io_task_valid && io_task_ready` 与 `io_snp_valid && io_snp_ready` 是否一致。父级接收沿、每拍身份记账、跨拍保持、撤销和响应完成均需集成合同与相应观察。
- **端口可编码域。** N 位输入可表达 0 至 2^N−1 的二态编码，各 1 位输入可取 0 或 1。opcode 可表达 0–127，输出宽度可表达 0–31。tag、set、bank 分别可表达 0–2^27−1、0–8191、0–3。三分量合成的编码输出低三位为零。该性质描述的是编码位位置，地址在 CHI 中的单位、物理地址有效范围和对齐粒度须独立确认。
- **结构探查域。** 可用独立变化的 ready/valid 四种组合、字段极值、可区分的事务身份和转发字段、两个控制位的四种组合、opcode 高位翻转、地址各分量边界位及掩码 0/1 来检查当前连接候选关系。即使 valid 为 0 或 ready 为 0，当前连续赋值仍有组合观察值。这些组合探查不自行赋予它们系统协议语义。允许的无效周期负载、背压时字段变化是否合法以及控制位和掩码与 opcode 的联合约束尚未确定。
- **系统合法可达域。** 尚缺本次 `public-292ba8ef6 / DefaultConfig` 真实父实例的 producer、consumer 接线及协议资料。允许的 snoop opcode、字段有效条件、地址和目标拓扑、在途身份及背压序列等合法约束保留 OPEN。结构探查的未确认编码不能作为已确认协议场景或合法输入下的设计失败依据。
- **观察精度。** 本叶端口可完整观察表中的 10 项输出。opcode 高两位、地址其他语义位、额外目标或完整 CHI flit 所需字段是否在上层产生、是否被裁剪或是否由消费者使用，需要沿真实 writer/reader 及协议逐项核对。当前只能确定高两位无 opcode 输出对应以及目标位只有一路，语义上必需而缺失的观察仍待确认。没有父级接受事件、保持历史、下游响应与最终路由的直接观察路径。若合同要求这些信息，需由对应父级或消费者提供版本化接线、必要观察点及集成验证证据，并明确承接条件。当前未发现独立依据可将这些缺口关闭。

## 行为族与来源责任

任务生产者形成 snoop 任务并提供编码，TXSNP 适配端口，snoop 消费者按接口语义接收。按各行为的发生条件与可观察后果分族。正向由生产者发布、下游接收和路由需求核对本层可比较性质，反向由本次 22 个端口及 L27–36 的十个赋值逐项追到下表及结构化需求。父实例和具体接线只在历史资料有样本，本基线的责任移交位置待确认。

| 行为族 | 任务源、叶责任及观察 | 消费者或父级承接 |
|---|---|---|
| G-TXSNP-HANDOFF 任务发布和许可回传 | 上游发布 valid，下游提供 ready。L27–28 约束两条独立的组合投影，叶端可比两侧许可、有效及其合取。 | 生产者的任务准入和合法域、父级实际接受事件、阻塞保持、撤销及复位仍 OPEN。合法域同时约束其余各族。 |
| G-TXSNP-IDENTITY 当前与转发身份传递 | 上游供给当前 txnID、转发节点和转发事务身份。L29–31 分别传出 12、11、12 位，叶端可辨完整编码和字段互换。 | 身份分配、配对与生命周期由生产者和消费者承接，转发字段何时有意义受 TXSNP-CONSUME 约束。 |
| G-TXSNP-OPCODE 指令编码适配 | 上游供给 7 位任务编码。L32 仅暴露低五位结果，可区分低位损失与高位进入输出的候选错误。 | 生产者高位约束、协议允许编码及消费者解码充分性仍 OPEN。 |
| G-TXSNP-ADDRESS 地址编码适配 | 上游供给 tag、set、bank。L33 给出 45 位输出各分量的位置和低位填充，可比较每个编码位。 | 本基线的原始地址宽度、单位、对齐和重构由地址生成者及消费者提供，语义充分性仍 OPEN。 |
| G-TXSNP-ATTRIBUTES 属性传递与字段消费 | 上游供给两个控制字段。L34–35 在叶端分别给出一个可比较位；同一快照可结合 opcode、身份及两侧握手观察字段。 | 各 opcode 的控制、转发及其他负载有效条件、允许忽略条件和读取事件由下游合同确定，TXSNP-CONSUME 横跨多个族。 |
| G-TXSNP-TARGET 目标选择交接 | 上游提供一路目标选择；L36 只给出该选择位的叶输出。 | 父级路由握点、零掩码语义、多目标拓扑、未暴露 flit 字段、目标到达和后续响应的观察均仍 OPEN。 |

反查未发现本闭包中失去归属的端口或赋值。未能归类的是当前父级真实发布路径、消费者读取和路由路径中的具体行为变体，原因是独立合同、真实父级 writer/reader 和拓扑缺失。这些来源待核对项保留在 TXSNP-LEGAL-DOMAIN、TXSNP-ACCEPT-HOLD、TXSNP-CONSUME 和 TXSNP-ROUTE-OBSERVATION，编码层另有 TXSNP-OPCODE-PRECISION 与 TXSNP-ADDR-PRECISION。历史资料可指引定位，但无法确定本基线的实例路径、合法组合或完整行为域。父级的仲裁、地址生成、路由与协议进度需有对应的集成观察，叶输出比较只支撑本层结论。

## 检查方案与完成义务

对 C-TXSNP-READY 至 C-TXSNP-MASK 的结构检查，每次记录一次驱动向量标识和全部 12 个输入，给实际封装完成组合求值的机会，再在同一稳定观察点一次采齐全部 22 个端口。该叶没有 DUT 时钟，实际封装的求值与采样路径由后续环境阶段确认。每个输入向量绑定恰好一份完整快照，输入观测须与本次提交向量一致。观察缺项、重复快照、旧向量结果或未稳定时采样均应由设施显式判错。全字段宽度与存在性核对结合端口清单和实际封装，出现裁剪、缺失或参数变化时重新核对，比较器不得补零、截短 actual 或跳过字段。结构计划中的 invalid 和阻塞快照可用于区分组合选择错误，生产合法场景一律按 TXSNP-LEGAL-DOMAIN 的独立许可规则选取。

结构 expected 由记录的驱动向量和结构候选规则预先求出，比较器逐项记录字段、向量标识、expected、actual、位宽、快照和依据。输入只能标识本次激励，actual 或 DUT 内部值不得充当 expected。下表的变换来自当前 RTL 观察，逐位比较可检验结构候选，但独立合同的 oracle 尚待提供。应增加同一路径的配对对照，使正确值、单字段错误、缺样及错误相位能够区分。

| 检查点 | 同一稳定快照的逐字段比较与对照 | 结构完成条件 |
|---|---|---|
| C-TXSNP-READY、C-TXSNP-VALID | 分别比较 snp ready 输入与 task ready 输出、task valid 输入与 snp valid 输出。独立覆盖 00、01、10、11 并配以负载变化，额外比较两侧 valid ∧ ready，区分交叉接错或以另一握手位作门控。 | 四种组合各完成两项逐值比较与一次合取对账。合取为真的观察不建立集成接受账本。 |
| C-TXSNP-TXNID、C-TXSNP-FWDNID、C-TXSNP-FWDTXNID | 从向量分别取当前事务 12 位、转发节点 11 位、转发事务 12 位作结构 expected，逐字段比较对应全宽值。使用不同当前与转发事务编码、非对称节点编码及各字段高位，以识别交换、截断或误接。快照同时保留 opcode 与握手。 | 每个指定向量按同一标识完成三项全宽比较。转发有效条件和真实身份生命周期由 CONSUME 与生产者合同决定。 |
| C-TXSNP-OPCODE | 保存输入 7 位和输出 5 位，对输入可计算模 32 的结构 expected。分别单改低位、仅改位 5、仅改位 6，并保留相同低五位的配对样本。 | 完成低位传播和高位不变性各自的比较并贴结构探查标识。高位不同而输出相同属于候选映射现象，合法域与高位语义由 PRECISION 条目处理。 |
| C-TXSNP-ADDR | 对输出全 45 位核对 tag [44:18]、set [17:5]、bank [4:3] 和 [2:0] 零，使用各分量单独边界位与非对称交叉。比较器同时记录全宽差异和具体错段，以发现偏移、串段、截位或低位非零。 | 每个向量完成全宽和各段比较。此处比较编码位置，地址字节单位、地址有效位与实际对齐由 PRECISION 条目处理。 |
| C-TXSNP-DONOTGOTOSD、C-TXSNP-RETTOSRC | 分别比较对应的一位输入输出，两个属性四种组合并与至少有区分性的 opcode、握手背景配对。快照同时取得两控制位，区分交换、同源驱动与组合门控。 | 指定向量两位均完成比较。合法控制组合、下游读取或允许忽略条件由 CONSUME 确认。 |
| C-TXSNP-MASK | 直接比较 snpVec_0 与 snpMask_0，对照 0/1 以及可区分的 valid、ready 背景。即使掩码为 0，也必须记录并比较此位。 | 每个向量完成一路位比较。零掩码含义、其他目标位及后续路由和响应不得从该比较记为完成。 |

每个检查点记录三种独立的判定信息。**到达**表示在实际引脚观察到指定输入及合规采样点。**实际比较**需要有完整输出、执行过适用比较并记录匹配或失配。**合同比较**还须证明激励合法、观察覆盖语义有效字段，且 expected 可追到本基线的独立资料或独立性质。每次计划的结构比较都应完成或产生可定位的设施错误，最终按向量标识核对提交、采样、比较与结果，缺项不得计作合同比较。真实协议义务另按实际接受或消费事件及事务身份计数，检查重复、漏交付、错误消费和已确认禁止的副作用，按合同规定的终态与时间窗结清。接受沿、期限、取消与复位规则未获得前保留 OPEN。

| OPEN 检查点 | 目前影响与可观察缺口 | 承接证据与关闭条件 |
|---|---|---|
| C-TXSNP-LEGAL-DOMAIN | 任意端口编码只证明可表示性。叶端无法判断生产者状态和任务许可，也无法确认哪些 opcode、身份配对、地址、控制或目标组合能实际发布。 | LLC 生产者和协议负责人提供本基线父实例 writer、任务类型和独立合法性条款。验证侧用实际发布事件及同一任务的完整编码作为观察，按独立许可规则逐项审核已选场景，记录对未分类编码与历史的处置。 |
| C-TXSNP-ACCEPT-HOLD | L27–28 可对账组合握点，父级时钟、接受、保持历史以及复位撤销均无叶观察，无法计入实际接受一次或完成。 | 父级和生产者提供实际接线、接受相位、阻塞保持范围、恢复及复位撤销合同。集成侧观察有效任务跨阻塞直到合同规定终态，按真实事件和身份比较完整 payload、mask、接受次数，以及合同规定的禁止副作用。 |
| C-TXSNP-CONSUME | L29–35 的编码和字段值可读，含义何时有效及消费者何时读取无法从叶输出获知，尤其是转发身份及两个控制位。 | 消费者提供每个适用 opcode 的有效字段、允许忽略条件和 reader 路径。依据独立有效矩阵，对相同身份逐项比较实际读取、完整字段及合同禁止的读取或副作用。 |
| C-TXSNP-OPCODE-PRECISION | L32 后无高两位对应输出，五位比较无法确认语义宽度及相同低位编码在解码处是否冲突。 | 协议及上下游负责人提供适用 snoop 编码表、writer 高位限制和实际 reader 解码。比较同低五位的适用编码，证明消费不需高位，或提供保留所需位的观察及修正后复验，记录未许可编码的适用范围。 |
| C-TXSNP-ADDR-PRECISION | L33 可观察 42 位分量和 45 位编码。原始物理地址与下游重构结果不可见，低三位填零不足以确定单位、完整语义宽度或实际对齐。 | 地址生成者和消费者给出版本化分解参数、读写路径及地址单位。用独立原始地址向量核对组成与消费重构，完成合法域、边界位和对齐比较。 |
| C-TXSNP-ROUTE-OBSERVATION | L36 只有一路位。其余目标是否存在、零掩码、实际路由、完整 flit 与响应终态无叶证据，不能据一路位判路由正确。 | 父级路由和 CHI 消费者给出版本化掩码拓扑、有效与接受约定、实际路由观察及完成合同。比较选中与未选中目标、必要 flit 字段与合同规定终态，按身份核对实际送达及禁止的额外交付。 |

各个 OPEN 当前待合同和对应观察路径，不标为不适用。三向核对已经覆盖生成端口及本闭包写读连接，源码层父实例、实际 writer 和 reader 与独立协议条款均需补交。后续验证规格应安排具有依据的场景，或按上述缺口逐项处置。

## 功能要求及依据

`inferred` 条目记录本次 RTL 投影的候选行为，供后续分组、检查点和结构比较使用。`open` 条目保留尚无独立依据的系统约束与观察责任。所有条目均待后续验证，当前 `documents` 为空，没有 `confirmed` 条目。取得版本化独立资料时，依上文残余关闭约定登记只读输入并重启，复核合法域、实际接线及所有受影响场景。下面的 `next_action` 明确每项所需确认及承接证据。

各可观察功能点按可单独失败的承诺定义。许可和有效有各自的判定，三个身份字段及两个控制位各有全宽检查，opcode 取位、地址编码与单路选择各自单列。对于已具有观察面的编码承诺，稳定输入是结构探查前提，观察结果是同次组合求值后的输出。是否形成了合规有效任务、是否发生实际接受及是否按协议消费，则分别需要生产者、父级、消费者独立证据。

其中 TXSNP-OPCODE 与 TXSNP-OPCODE-PRECISION 分别回答五位输出如何变化及截断是否满足解码需要。TXSNP-ADDR 与 TXSNP-ADDR-PRECISION 分别回答编码怎样装入 45 位及消费者是否能得到正确单位和完整地址。TXSNP-FWDNID、TXSNP-FWDTXNID 和两项属性可分别观察投影，实际有效条件归 TXSNP-CONSUME。TXSNP-MASK 可比较一路值，TXSNP-ROUTE-OBSERVATION 仍追查真实目标和终态。TXSNP-ACCEPT-HOLD 保留真实接受和历史，组合握点只支持两接口合取一致这一候选性质。

```yaml
kind: design
dut: txsnp
behavior_groups:
  - id: G-TXSNP-HANDOFF
    behavior: 任务有效发布到 snoop 接口，接收许可反向返回，父级据合同决定接受与阻塞处理
    source: inputs/rtl/TXSNP.sv#L27-L28
    responsibility: 叶端比较两向组合投影和合取，任务形成、真实接受、保持、撤销及复位由生产者与父级承接且合同待补
    requirements: [TXSNP-READY, TXSNP-VALID, TXSNP-LEGAL-DOMAIN, TXSNP-ACCEPT-HOLD]
  - id: G-TXSNP-IDENTITY
    behavior: 交付当前事务、转发节点和转发事务的独立身份编码
    source: inputs/rtl/TXSNP.sv#L29-L31
    responsibility: 叶端观察三种完整编码和字段归属，身份分配、有效条件、配对及生命周期由生产者与消费者定义
    requirements: [TXSNP-TXNID, TXSNP-FWDNID, TXSNP-FWDTXNID]
  - id: G-TXSNP-OPCODE
    behavior: 将任务指令适配至下游 snoop 编码，观察位宽投影
    source: inputs/rtl/TXSNP.sv#L32
    responsibility: 叶端可比较输出五位，生产者编码限制、高两位处置与消费者解码由接口与协议合同确定
    requirements: [TXSNP-OPCODE, TXSNP-OPCODE-PRECISION]
  - id: G-TXSNP-ADDRESS
    behavior: 由任务地址分量形成 snoop 地址编码
    source: inputs/rtl/TXSNP.sv#L33
    responsibility: 叶端比较全部地址编码位，原始地址域、地址单位及重构由地址生成者与消费者提供证据
    requirements: [TXSNP-ADDR, TXSNP-ADDR-PRECISION]
  - id: G-TXSNP-ATTRIBUTES
    behavior: 传递 snoop 控制属性并界定下游字段何时有效
    source: inputs/rtl/TXSNP.sv#L34-L35
    responsibility: 叶端比较两控制位并关联握手和负载，消费者负责定义各字段有效矩阵、读取事件及允许忽略条件
    requirements: [TXSNP-DONOTGOTOSD, TXSNP-RETTOSRC, TXSNP-CONSUME]
  - id: G-TXSNP-TARGET
    behavior: 将上游目标选择交接给 snoop 路由层
    source: inputs/rtl/TXSNP.sv#L36
    responsibility: 叶端比较已导出的一路目标位，父级与消费者承接目标拓扑、实际到达、完整 flit 字段和响应
    requirements: [TXSNP-MASK, TXSNP-ROUTE-OBSERVATION]
requirements:
  - id: TXSNP-READY
    statement: 下游接收许可正反两值传回任务生产者，组合投影与任务 valid 及负载无关
    precondition: 二态稳定输入，io_snp_ready 可取 0 或 1，系统合法序列待确认
    observation: io_snp_ready 与 io_task_ready 两个 1 位端口逐值比较
    timing: 输入稳定并完成组合求值后同一快照，叶模块不记录接受事件
    source: inputs/rtl/TXSNP.sv#L27
    basis: inferred
    next_action: LLC 父级和上下游接口负责人提供本基线 ready 传递与接受合同，验证侧据此补独立判据并比较四种 ready/valid 组合
  - id: TXSNP-VALID
    statement: 上游任务有效指示正反两值传到 snoop 消费者，组合投影与下游 ready 及负载无关
    precondition: 二态稳定输入，io_task_valid 可取 0 或 1，任务合法有效条件待确认
    observation: io_task_valid 与 io_snp_valid 两个 1 位端口逐值比较，同时采两侧 ready
    timing: 输入稳定并完成组合求值后同一快照，两侧 valid 与 ready 合取一致
    source: inputs/rtl/TXSNP.sv#L28
    basis: inferred
    next_action: 上游任务生产者及下游消费者提供本基线有效指示与接受规则，验证侧据此补独立判据并逐组合对账
  - id: TXSNP-TXNID
    statement: 当前任务事务身份完整投影到输出 txnID，保持其 12 位编码
    precondition: 结构观察可使用任意稳定 12 位 txnID，合法事务分配及有效条件待确认
    observation: io_task_bits_txnID[11:0] 与 io_snp_bits_txnID[11:0]，同时观察有效和许可
    timing: 组合求值后同一快照，不跨事务记忆
    source: inputs/rtl/TXSNP.sv#L29
    basis: inferred
    next_action: 生产者与消费者提供当前事务身份分配及使用合同，验证侧对可区分的身份和位边界独立比较
  - id: TXSNP-FWDNID
    statement: 当前任务携带的转发节点身份完整投影到输出 fwdNID，保持其 11 位编码
    precondition: 结构观察可使用任意稳定 11 位 fwdNID，允许节点域和转发 opcode 待确认
    observation: io_task_bits_fwdNID[10:0] 与 io_snp_bits_fwdNID[10:0]，同时采 opcode 与 valid
    timing: 组合求值后同一快照，实际消费相位待确认
    source: inputs/rtl/TXSNP.sv#L30
    basis: inferred
    next_action: 生产者与消费者提供当前转发节点编码和字段有效条款，验证侧补合法样本与跨字段错接区分比较
  - id: TXSNP-FWDTXNID
    statement: 当前任务的转发事务身份完整投影到输出 fwdTxnID，保持其 12 位编码及与 txnID 的区分
    precondition: 结构观察可使用任意稳定 12 位 fwdTxnID，身份配对及转发有效条件待确认
    observation: io_task_bits_fwdTxnID[11:0] 与 io_snp_bits_fwdTxnID[11:0]，同时采 txnID 和 fwdNID
    timing: 组合求值后同一快照，身份生命周期由上层承接
    source: inputs/rtl/TXSNP.sv#L31
    basis: inferred
    next_action: 生产者与消费者提供当前转发身份配对及生命周期合同，验证侧以不同 txnID 与 fwdTxnID 比较完整编码
  - id: TXSNP-OPCODE
    statement: 7 位任务 opcode 到 5 位 snoop opcode 的候选投影取输入低 5 位，输入位 6 和 5 不出现在叶输出 opcode
    precondition: 任意稳定 7 位编码仅用于结构探查，合法编码集合及高位含义待确认
    observation: io_task_bits_chiOpcode[6:0] 与 io_snp_bits_opcode[4:0]，可观察全部输入及输出低五位
    timing: 组合求值后同一快照，可分别改变低五位和高两位
    source: inputs/rtl/TXSNP.sv#L32
    basis: inferred
    next_action: 获取本基线生产者编码与适用协议 opcode 表及消费者解码合同，确定高两位处置是否满足语义后补独立映射比较
  - id: TXSNP-ADDR
    statement: 45 位 snoop 地址的候选投影按 tag 27 位、set 13 位、bank 2 位及低三位零组合，所有输入分量保留其编码
    precondition: 三分量各自位宽内稳定二态输入供结构探查，系统合法地址域与单位待确认
    observation: io_task_bits_tag[26:0]、io_task_bits_set[12:0]、io_task_bits_bank[1:0] 与 io_snp_bits_addr[44:0]，分别核对输出 [44:18]、[17:5]、[4:3] 和 [2:0]
    timing: 组合求值后同一快照，低三位恒零候选性质适用于各结构向量
    source: inputs/rtl/TXSNP.sv#L33
    basis: inferred
    next_action: 由当前 LLC 地址分解参数及消费者地址单位独立推导编码与对齐，验证侧补各分量边界位、交叉与低位比较
  - id: TXSNP-DONOTGOTOSD
    statement: 当前任务的 doNotGoToSD 控制位完整投影到对应 snoop 控制位
    precondition: 结构观察可取 0 或 1，真实与 opcode 及其他控制位的允许组合待确认
    observation: io_task_bits_doNotGoToSD 与 io_snp_bits_doNotGoToSD，采集另一控制位及 opcode 区分错接
    timing: 组合求值后同一快照，消费者使用条件待确认
    source: inputs/rtl/TXSNP.sv#L34
    basis: inferred
    next_action: 获取版本化 snoop 属性合同及消费者读取条件，以独立规则核对两控制位允许组合及各位投影
  - id: TXSNP-RETTOSRC
    statement: 当前任务的 retToSrc 控制位完整投影到对应 snoop 控制位
    precondition: 结构观察可取 0 或 1，真实与 opcode 及其他控制位的允许组合待确认
    observation: io_task_bits_retToSrc 与 io_snp_bits_retToSrc，采集另一控制位及 opcode 区分错接
    timing: 组合求值后同一快照，消费者使用条件待确认
    source: inputs/rtl/TXSNP.sv#L35
    basis: inferred
    next_action: 获取版本化 snoop 返回路径合同及消费者读取条件，以独立规则核对两控制位允许组合及各位投影
  - id: TXSNP-MASK
    statement: 当前单路 snoop 目标选择编码完整投影到一路输出掩码
    precondition: io_task_bits_snpVec_0 稳定取 0 或 1 用于结构观察，零掩码和任务有效联合条件待确认
    observation: io_task_bits_snpVec_0 与 io_snpMask_0，同时采两侧 ready 和 valid
    timing: 组合求值后同一快照，掩码被路由级消费的事件待确认
    source: inputs/rtl/TXSNP.sv#L36
    basis: inferred
    next_action: 父级生产者及路由消费者提供当前配置目标拓扑和掩码合同，验证侧比较合法掩码并由集成层检查目标到达
  - id: TXSNP-LEGAL-DOMAIN
    statement: 生产者应提供满足当前基线 snoop 任务合同的编码与字段组合，具体允许域尚未确定
    precondition: 真实上游形成或发布任务，特别是 valid 为 1 的情况
    observation: 叶入口全量字段与 ready/valid 可以采样，生产者状态和选择原因无叶端口观察
    timing: 合法编码形成及发布的实际父级时序待确认
    source: pending-versioned-producer-and-protocol-contract
    basis: open
    next_action: LLC 生产者负责人提供当前父实例、任务类型定义、opcode 允许表、身份与控制位联合约束及实际赋值记录，按合同分类生产合法与结构探查样本
  - id: TXSNP-ACCEPT-HOLD
    statement: 父级实际接受事件、背压时负载与掩码保持责任、撤销及复位边界尚未确定
    precondition: 有效任务等待下游许可、许可恢复或集成层事件发生
    observation: 叶模块可观察 ready/valid 及所有负载和掩码的稳定快照，父级时钟、复位、接受、取消与在途状态无叶观察
    timing: 叶模块采样为组合观察，接受沿、阻塞持续时间、保持开始和解除条件由父级合同确定
    source: pending-versioned-parent-handshake-contract
    basis: open
    next_action: 父级及生产者负责人提供版本化握手、保持、撤销与复位条款和实际父实例接线，验证侧在相应集成层逐身份验证阻塞到恢复的接受和保持义务
  - id: TXSNP-CONSUME
    statement: 下游各 snoop 字段和掩码的语义有效条件、允许忽略条件及实际消费义务尚未确定
    precondition: 消费者收到有效 snoop 指示或父级满足其接受条件
    observation: 叶输出的 txnID、fwdNID、fwdTxnID、opcode、addr、doNotGoToSD、retToSrc、mask 与 valid/ready 可组合采样，消费者解码及消费事件无叶观察
    timing: 下游接受时机及何时读取各字段待确认，叶端值在 invalid 或背压时仍可探查
    source: pending-versioned-consumer-field-contract
    basis: open
    next_action: snoop 消费者负责人交付当前接口类型、各 opcode 的字段有效矩阵及读者接线，确定每项独立期望与消费条件并补集成检查
  - id: TXSNP-OPCODE-PRECISION
    statement: opcode 7 到 5 位的语义充分性和高两位应如何处理、是否存在非法编码尚未确定
    precondition: 任务带有需要消费者解释的 opcode
    observation: 输入 [6:0] 和输出 [4:0] 可观测，输出无高两位的独立对应，无法从叶输出判断高位的语义保留情况
    timing: 组合投影可探查，合法编码生成及消费者解码阶段待确认
    source: pending-versioned-opcode-encoding-and-decoding-contract
    basis: open
    next_action: 协议及接口负责人提供适用 CHI 版本的 snoop 编码表、producer 高位约束及 consumer 解码路径，证明高位无需传递或确定所需观察与修正，复核相冲突的编码
  - id: TXSNP-ADDR-PRECISION
    statement: 地址语义宽度、分量顺序、地址单位、对齐要求及未导出地址信息的处置尚未确定
    precondition: 生产者从真实 snoop 地址生成 tag、set 和 bank
    observation: 叶输入 42 位分量和输出 45 位编码可观察，原始物理地址及消费者重构地址无叶观察
    timing: 组合编码可观察，生产者地址分解和消费者地址重构时序待确认
    source: pending-versioned-address-layout-and-consumer-contract
    basis: open
    next_action: LLC 地址计算与 snoop 消费者负责人提供本基线地址参数、分解与重构位置及协议地址单位，明确是否需要其他位和实际对齐并建立独立比较
  - id: TXSNP-ROUTE-OBSERVATION
    statement: 单路掩码对实际目标选择的充分性、零掩码语义以及完整 snoop 消费所需的其他未暴露字段或响应观察尚未确定
    precondition: 真实父级向消费者交付 snoop 任务并选择目标
    observation: 叶模块只有 snpVec_0 输入和 snpMask_0 输出及表列字段，无更多目标位、路由终点、完整 flit 或响应观察端口
    timing: 组合掩码投影可观察，父级路由及下游长期完成义务发生条件待确认
    source: pending-versioned-routing-and-integration-contract
    basis: open
    next_action: 父级与 CHI 消费者负责人提供当前真实拓扑、掩码定义、完整 flit 字段生产及消费接线和协议完成条款，逐项确定必要观察点和上层承接，补齐集成证据
checkpoints:
  - id: C-TXSNP-READY
    requirement: TXSNP-READY
    stimulus: 稳定驱动四种 ready 和 valid 组合，独立改变负载
    observation: 同一稳定快照取得两侧 ready 和 valid
    comparison: 拟逐值比较下游 ready 到上游 ready，检查 valid 与负载的变化不会改写许可投影
  - id: C-TXSNP-VALID
    requirement: TXSNP-VALID
    stimulus: 稳定驱动四种 ready 和 valid 组合，独立改变负载
    observation: 同一稳定快照取得两侧 valid 和 ready
    comparison: 拟逐值比较上游 valid 到下游 valid，并对账两侧合取
  - id: C-TXSNP-TXNID
    requirement: TXSNP-TXNID
    stimulus: 给当前和转发事务不同编码，覆盖 txnID 边界位
    observation: 同一快照取得输入和输出 txnID 全 12 位及握手、转发编码
    comparison: 拟用记录的当前事务身份比较 12 位，辨别与转发字段的互换
  - id: C-TXSNP-FWDNID
    requirement: TXSNP-FWDNID
    stimulus: 改变转发节点及边界位，并使其他身份有区分度
    observation: 同一快照取得 fwdNID 输入输出全 11 位及 opcode 和 valid
    comparison: 拟用记录的节点编码逐位比较，消费有效条件待独立依据
  - id: C-TXSNP-FWDTXNID
    requirement: TXSNP-FWDTXNID
    stimulus: 转发事务身份与当前身份取可区分编码，覆盖 12 位边界
    observation: 同一快照取得 fwdTxnID 输入输出全 12 位及其他身份字段
    comparison: 拟用记录的转发事务身份比较 12 位，区分截断及身份混用
  - id: C-TXSNP-OPCODE
    requirement: TXSNP-OPCODE
    stimulus: 配对翻转 opcode 低五位与高两位，编码仅用于结构探查
    observation: 同一快照取得输入七位及输出五位
    comparison: 拟核对低五位投影，并分别比较仅翻转输入位 5 或位 6 时输出保持不变，语义充分性待独立规则
  - id: C-TXSNP-ADDR
    requirement: TXSNP-ADDR
    stimulus: 分别变化 tag、set、bank 的边界位并组合非对称分量
    observation: 同一快照取得三个输入分量及 addr 全 45 位
    comparison: 拟逐段及逐位比较分量编码和低三位零，待独立合同确认地址单位与范围
  - id: C-TXSNP-DONOTGOTOSD
    requirement: TXSNP-DONOTGOTOSD
    stimulus: 两控制位独立取 0 或 1，并改变 opcode 和握手作为结构对照
    observation: 同一快照取得两控制位的输入与输出及 opcode
    comparison: 拟比较 doNotGoToSD 对应位，区分条件遮蔽和交换
  - id: C-TXSNP-RETTOSRC
    requirement: TXSNP-RETTOSRC
    stimulus: 两控制位独立取 0 或 1，并改变 opcode 和握手作为结构对照
    observation: 同一快照取得两控制位的输入与输出及 opcode
    comparison: 拟比较 retToSrc 对应位，区分条件遮蔽和交换
  - id: C-TXSNP-MASK
    requirement: TXSNP-MASK
    stimulus: snpVec_0 取 0 与 1，配对不同 ready 和 valid
    observation: 同一快照取得 snpVec_0 和 snpMask_0，以及两侧握手
    comparison: 拟比较一路掩码投影，零掩码语义留待路由合同
  - id: C-TXSNP-LEGAL-DOMAIN
    requirement: TXSNP-LEGAL-DOMAIN
    stimulus: 取得生产者规则后，从真实父级任务发布构造边界和合法联合编码
    observation: 父实例 writer 和叶入口完整任务，包括发布前态及实际 valid
    comparison: 待比较实际发布记录与独立许可矩阵，当前端口编码只够判断可表示性
  - id: C-TXSNP-ACCEPT-HOLD
    requirement: TXSNP-ACCEPT-HOLD
    stimulus: 取得时序合同后构造有效任务受阻、许可恢复和规定的复位撤销序列
    observation: 父级接受相位、持续稳定的负载及掩码、在途身份和终态，辅以叶端快照
    comparison: 待按真实接受事件逐身份检查保持及终态，叶端合取只支持组合对账
  - id: C-TXSNP-CONSUME
    requirement: TXSNP-CONSUME
    stimulus: 取得有效矩阵后按 opcode 选实际读与允许忽略的字段条件
    observation: 真实消费者读取事件及字段全宽值，按身份与叶端同一事务对应
    comparison: 待按独立字段矩阵比较每项实际消费和禁止的读取或副作用
  - id: C-TXSNP-OPCODE-PRECISION
    requirement: TXSNP-OPCODE-PRECISION
    stimulus: 取得编码与解码合同后选相同低五位而高两位有区分的编码
    observation: 生产者生成的七位值、叶输出五位及消费者实际解码结果
    comparison: 待证明高两位受约束或无需用于解码，若必须保留则需对应观察与复验
  - id: C-TXSNP-ADDR-PRECISION
    requirement: TXSNP-ADDR-PRECISION
    stimulus: 取得地址分解和单位合同后从真实地址覆盖分量边界和对齐
    observation: 原始地址、叶编码与下游重构地址及其单位
    comparison: 待由基线参数和协议独立计算完整地址，逐位和按单位比较重构结果
  - id: C-TXSNP-ROUTE-OBSERVATION
    requirement: TXSNP-ROUTE-OBSERVATION
    stimulus: 取得拓扑和完成合同后，从生产者选择全部适用的目标和掩码
    observation: 路由入口及各目标事件、完整需要的 flit 字段与终态，按身份对应叶观察
    comparison: 待按目标集合和完成规则对账，不从一路掩码推断其他目标或响应
```

## 来源适用性与规格复核

本次盘点采用 `derive`，`UTProject inspect` 和输入清单均给出 `documents={}`、`document_paths=[]`。工作流在 3.3 验收后直接进入 3.4.2，3.4.1 的独立文档物理行映射不适用。`inputs/context/` 的派工、旧草稿、README 与基线记录只用于确认任务范围、查找历史绑定线索和说明资料缺口，旧设计草稿中的合同仍为待评审状态。已绑定的 `inputs/rtl/TXSNP.sv` 只提供可追溯的实现观察，与来源锁定的 SHA256 一致。

3.4.2 核对了生成声明 L3–24 的方向及宽度、L27–36 的所有十个赋值、六个行为族、16 条要求和对应的 16 个检查点。L27–28 的 ready 回传和 valid 发布分别有独立的结构比较，再核对组合合取。L29–31 的三类身份分别比较全宽，消费条件由 TXSNP-CONSUME 承接。L32 的高位无叶输出对应，C-TXSNP-OPCODE 的仅高位变化对照用于验证输出不变的结构候选，C-TXSNP-OPCODE-PRECISION 则仍需真实解码证据。L33 的 45 位编码和低位填充分开比较，原始地址单位、完整宽度与重构由 TXSNP-ADDR-PRECISION 承接。L34–35 的两个属性分别比较且覆盖交叉对照，L36 的一路选择位同实际目标观察分别立项。复核中同步更新了设计规格的阶段说明与 opcode 比较描述。要求 ID、来源状态均沿用原记录，共 10 项 inferred、6 项 open、0 项 confirmed。

关闭 OPEN 所需资料为同基线的真实父实例接线、生产者允许编码与发布规则、父级接受和背压历史条款、消费者字段有效矩阵、协议编码表、地址单位和分解重构规则，以及路由拓扑与交付终态。把版本化的独立资料作为只读输入登记并重启后，再复核适用条款和合法激励。收到可逐物理行审阅的文本后执行原文映射。此前结构检查设计和本次静态对账只支撑规格分析，运行证据及硬件验收仍待其相应阶段。


## 既有规格记录

以下保留入库前的规格、基线观察及独立依据。旧状态描述属于其原记录，当前本轮交付及未闭环范围以正文和来源清单为准。

### TXSNP — Design spec

状态：草稿，待设计确认。基线：由工程 ucv.json 继承。

#### 职责与上下游

TODO

#### 接口、配置与合法输入

TODO

#### 行为要求、时序与并发

为每条要求分配稳定 ID；记录 reset/redirect/异常及不变量。

#### 依据与待确认问题

TODO：规格来源、设计 owner 与 review 结论。
#### 切分与硬件绑定（2026-11-16）

逻辑身份：`llc/txsnp`；生成 top：`TXSNP`。

源码位置：`XSCache/src/main/scala/openLLC/chi/TXSNP.scala:26`。

实例样本：`XSTop.chi_openllc_opt.slices_0.txsnpUp`。

绑定样本为 `public-e716c7658 / DefaultConfig / 单核 / CHI E.b / OpenLLC`，含 `--fpga-platform --reset-gen`。父实例和源码位置登记在 workspace.json。

当前只确认设计身份、来源与切点；上面的接口、合法域和独立行为合同仍待评审。同名类型、参数复用或父级包含关系均不构成覆盖证据。
