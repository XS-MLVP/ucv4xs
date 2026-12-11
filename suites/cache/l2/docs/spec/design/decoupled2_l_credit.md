
# decoupled2_l_credit 设计规格

## 本次验证范围与实例

本次验证对象为 `dut:l2/decoupled2_l_credit`（模块 ID `M-34fd83a68963`），绑定到 `public-292ba8ef6 / DefaultConfig`、香山提交 `292ba8ef6aa8095595a480d08030cbfbd1947259`。`inputs/context/assignment.md` 与 `inputs/context/baseline.json` 记录当前派工、提交及单文件闭包。根 `workspace.json` 记录实例样本 `XSTop.linkMonitor_1.Decoupled2LCredit_txreq`，并列出 `LinkMonitor`、`TransmitterLinkMonitor` 与 `SNLinkMonitor` 下的同名实例。类声明位置登记为 `XSCache/src/main/scala/xscache/chi/LinkLayer.scala:256`。当前输入没有父级源码或完整生成层次，其他实例的参数等价性、接线及行为仍待核对。历史 `public-e716c7658` 样本和旧 Excel 结论仅供定位。

当前原生构建入口为 `ucagent-ut.yaml` 登记的 `inputs/rtl/Decoupled2LCredit.sv`，顶层为 `Decoupled2LCredit`。根 `ucv.json` 的仓库导出名为 `Decoupled2LCreditDut`，实际 Toffee 原生包装类与构建输出留待构建阶段核对。RTL 由 CIRCT firtool 1.149.0 生成，共 186 个物理行，无模块参数覆盖。构建配方的外部依赖文件、宏定义和 include 目录均为空，`timing=false`。当前闭包固定为 2 位链路状态输入、4 位内部信用余额、29 个请求字段及 162 位发送载荷。4 位余额的表示上界为 15，协议额度仍待确认。

## 输入盘点与工程入口

| 输入及来源 | 核对结果与适用范围 |
| --- | --- |
| `INPUT-PROVENANCE.md`、`INPUT-PROVENANCE.json` | 本地副本来自 RTL2Spec 任务 `task-000056`。其 `validation_signature` 字段与本地 `inputs/rtl2spec/validation.json` 的 `signature` 一致。此处核对交接元数据与字节指纹，前序验收范围为文档。其回执将语义证明、仿真和形式化标为 `Unrun`。 |
| `inputs/rtl2spec/validation.json`、`inputs/rtl2spec/evidence/manifest.json` | 已核对回执列出的九份文档与证据及 manifest 对应的五份本地上下文副本，SHA-256 均相符。原任务的 `rtl2spec.json` 仅见于 manifest 条目，本次没有该文件副本。 `Generic` 是 RTL2Spec 对所供 RTL 的捕获标签，派工中的 DUT 生成配置为 `DefaultConfig`。 |
| `inputs/rtl/Decoupled2LCredit.sv`、`inputs/rtl2spec/evidence/` | 实际构建输入与证据目录中的原始 RTL 字节相同，SHA-256 为 `62208083fbfc90e7c861ad2fc1fe58415276a49ed150031092812d42a6e5c1ba`。预处理副本、186 项源映射、端口表及语义复核用于静态定位。已逐项对照 RTL 与 `ports.csv` 的 38 个端口的名称、方向和宽度，含 34 个输入和 4 个输出。 |
| `inputs/rtl2spec/Decoupled2LCredit_design_document_zh.md`、`inputs/rtl2spec/Decoupled2LCredit_document_quality_review.md`、`inputs/rtl2spec/semantic_review.json` | 提供设计意图、四项叶端行为的实现线索、位段映射和原有 OPEN 项。具体叶端逻辑与字段顺序的依据追溯到本次 RTL，现阶段作为 `inferred` 观察基线。 |
| `inputs/context/` | 派工和基线清单用于确认当前范围和模块身份，历史设计草稿、验证草稿及 README 用于追溯工程接入与既有缺口。 |

`ut_project/results/input_inventory.json` 为 `UTProject` 生成的实际输入清单，记录本轮配置的两份文档、一个 RTL 文件及 DUT 工程映射。活动工程为 `ut_project`，其中 `workspace.json` 使用 schema 2。环境入口登记为 `env/__init__.py`，根 fixture 入口登记为 `conftest.py`，测试根为 `tests`，与 `pytest.ini` 的 `testpaths` 一致。当前仅有目录与配置骨架，环境和 fixture 实现留待后续。设计及验证主规格沿用已登记的 `docs/spec/design/`、`docs/spec/verification/` 路径。根配置中的 `testbenches/decoupled2_l_credit/` 提供原工程绑定与历史接入位置，本任务的测试从 `ut_project/tests` 执行。

## DUT 责任和预期依据

| 行为族 | 叶端责任与可观察边界 | 输入前提与责任承接 |
| --- | --- | --- |
| `P-READY` 入口准入 | 采样沿前由已有信用和当前状态决定 ready。普通请求以稳定非复位上升沿前的 valid 与 ready 同时有效为接受事件。首份信用记入后才影响后续接受，等待事件在受阻沿观察。 | 上游管理尚未接受的请求。等待期间保持有效和字段作为局部实验的稳定输入约束，真实保持义务及状态准入由协议与上游合同确认。 |
| `P-POOL` 本地信用 | 一个有效流入事件记入一份信用，一次本地发送扣一份。同沿净变化与最后一份信用可由后续 ready 和有界排空间接比较。编码 0 丢弃流入，编码 1 可收信用但屏蔽入口，编码 2、3 在旧余额非零时允许接受，这些为 RTL 候选行为。 | 信用的授予、总额度、状态转换及流入与返还的真实许可由父级或对端承担。编码变化和 15→0、15→15 历史可用于端口诊断，其生产可达性保留 OPEN。 |
| `P-FLIT` 本地发送 | 同一接受沿更新后的 flitv 标识普通请求本地发送，比较全部 162 位及顺序。编码 3、有旧信用并且无入口请求时的零载荷 flit 是候选信用返还行为。事务采样用 flitv 定界，连续高电平逐拍计数。已知载荷后的非复位静默窗可另查原始总线保持。 | 沿前事件区分普通请求与空 flit。字段协议意义、远端采样及对空 flit 的解释由版本化协议和对端合同确认。叶端没有目标 ready、远端确认和响应消费端口。 |
| `P-RESET` 本地复位 | 单独观察异步断言传播稳定后的 ready、flitpend、flitv 及首个未复位时钟沿，随后核对从零余额到新事务发送的恢复序列。复位局部控制清零、flitpend 在首个未复位沿置位以及载荷无直接复位为候选行为。 | 父级负责跨复位在途归宿、信用重同步、释放时序及屏蔽。上电和复位与时钟同刻的原始载荷需要四态观察。端口没有 flush、replay、cancel 或错误反馈通道。 |

独立依据按条款管理。派工和基线清单支撑实例范围，RTL2Spec 文档和语义复核的行为依据追溯到同一份生成 RTL。现有独立输入未给出 CHI 请求字段、信用授还、父级状态或复位采样合同，因此结构化合同中的四个 `P-*` 条款均为 `inferred`，四个 `OPEN-*` 条款保留 `open`。后续从输入历史、外部信用账本、独立的事务事件和区分性字段向量构造局部 RTL 一致性预期。实际 ready、flit 及内部余额各自只能充当观察量或定位线索，预期不得从待比较量反推。将版本化的独立规则作为启动时已提供且未变化的输入后，才能确认对应正确性条款。

### 固定 TXREQ 实例与端口对账

当前样本为 `XSTop.linkMonitor_1.Decoupled2LCredit_txreq`。根 `workspace.json` 将同名实例登记在 `LinkMonitor`（行 307）、`TransmitterLinkMonitor`（行 259）和 `SNLinkMonitor`（行 216）下。登记的父实例用于定位集成核查。当前 manifest 的 `related_sources` 为空，父级赋值、状态机和对端解包均缺少同版本源码，样本之外的接线及参数等价性待证。此叶端接收 Decoupled TXREQ、处理链路信用、登记发送。产生请求及保持未接受项由上游承担，链路编码由父级提供，信用授予和远端消费由集成层与对端承担。未提供输出 ready、远端接受确认、响应、flush、replay、cancel 或 error 接口。

以构建 RTL `inputs/rtl/Decoupled2LCredit.sv:47–84`、`inputs/rtl2spec/evidence/ports.csv` 和验收设计附录 A 逐项对照，得到 38 个无符号端口，34 入、4 出，无双向或非打包维度。载荷位段由 RTL 第 112–146 行的实际拼接复算，共 29 段，完整覆盖 `[161:0]` 且互不重叠。下表中的接口归属来自验收输入的设计概览，物理方向、宽度和叶端写入位置由 RTL 核实。

| 精确端口 | 方向 | 位宽 | RTL 行 | 叶端角色或普通 flit 输出位段 |
| --- | --- | ---: | ---: | --- |
| `clock` | 输入 | 1 | 47 | 系统时钟 → 叶端正沿过程，定义本地事务采样沿 |
| `reset` | 输入 | 1 | 48 | 系统复位 → 叶端异步清信用与标志，系统释放与屏蔽见 `OPEN-RESET-01` |
| `io_in_ready` | 输出 | 1 | 49 | 叶端组合输出 → 请求生产者准入 |
| `io_in_valid` | 输入 | 1 | 50 | 请求生产者 → 叶端发送选择，与沿前 ready 定义本地接受 |
| `io_in_bits_qos` | 输入 | 4 | 51 | `3:0` |
| `io_in_bits_tgtID` | 输入 | 11 | 52 | `14:4` |
| `io_in_bits_srcID` | 输入 | 11 | 53 | `25:15` |
| `io_in_bits_txnID` | 输入 | 12 | 54 | `37:26` |
| `io_in_bits_returnNID` | 输入 | 11 | 55 | `48:38` |
| `io_in_bits_stashNIDValid` | 输入 | 1 | 56 | `49` |
| `io_in_bits_returnTxnID` | 输入 | 12 | 57 | `61:50` |
| `io_in_bits_opcode` | 输入 | 7 | 58 | `68:62` |
| `io_in_bits_size` | 输入 | 3 | 59 | `71:69` |
| `io_in_bits_addr` | 输入 | 48 | 60 | `119:72` |
| `io_in_bits_ns` | 输入 | 1 | 61 | `120` |
| `io_in_bits_likelyshared` | 输入 | 1 | 62 | `121` |
| `io_in_bits_allowRetry` | 输入 | 1 | 63 | `122` |
| `io_in_bits_order` | 输入 | 2 | 64 | `124:123` |
| `io_in_bits_pCrdType` | 输入 | 4 | 65 | `128:125` |
| `io_in_bits_memAttr_allocate` | 输入 | 1 | 66 | `132` |
| `io_in_bits_memAttr_cacheable` | 输入 | 1 | 67 | `131` |
| `io_in_bits_memAttr_device` | 输入 | 1 | 68 | `130` |
| `io_in_bits_memAttr_ewa` | 输入 | 1 | 69 | `129` |
| `io_in_bits_snpAttr` | 输入 | 1 | 70 | `133` |
| `io_in_bits_lpIDWithPadding` | 输入 | 8 | 71 | `141:134` |
| `io_in_bits_snoopMe` | 输入 | 1 | 72 | `142` |
| `io_in_bits_expCompAck` | 输入 | 1 | 73 | `143` |
| `io_in_bits_tagOp` | 输入 | 2 | 74 | `145:144` |
| `io_in_bits_traceTag` | 输入 | 1 | 75 | `146` |
| `io_in_bits_mpam_perfMonGroup` | 输入 | 1 | 76 | `157` |
| `io_in_bits_mpam_partID` | 输入 | 9 | 77 | `156:148` |
| `io_in_bits_mpam_mpamNS` | 输入 | 1 | 78 | `147` |
| `io_in_bits_rsvdc` | 输入 | 4 | 79 | `161:158` |
| `io_out_flitpend` | 输出 | 1 | 80 | 叶端控制寄存器 → 链路发送侧，实际用途见 `OPEN-PARENT-01` |
| `io_out_flitv` | 输出 | 1 | 81 | 叶端有效寄存器 → 链路发送侧，有效窗的实际采样见 `OPEN-PARENT-01` |
| `io_out_flit` | 输出 | 162 | 82 | 叶端载荷寄存器 → 链路发送侧，全部物理位可在叶端读取 |
| `io_out_lcrdv` | 输入 | 1 | 83 | 对端信用经父级连接 → 叶端记账，方向为输入 |
| `io_state_state` | 输入 | 2 | 84 | 父级 → 叶端实时准入、信用入账及空 flit 选择 |

### 局部历史与消费者观察精度

对局部检查，先用复位和外部信用驱动建立前态。二值控制及有效请求字段在需要它们的沿前稳定。用测试侧事务身份或接受序号关联普通请求，`txnID` 仍作为 12 位载荷字段逐位比较，系统唯一性按协议确认。单位是一沿一次本地发送事件及一份链路信用。`pCrdType` 是请求载荷的 4 位编码，本地信用只由 `lcrdv` 和发送事件记账。待发请求的保持是当前实验约束，生产者的真实保持义务、撤回条件和字段合法组合由 `OPEN-PROTOCOL-01` 按版本确认。

| 实时状态编码 | 旧余额非零时的 ready | 对沿前 `lcrdv=1` 的记账资格 | 沿前 `valid=0` 时发送空 flit |
| ---: | ---: | --- | --- |
| 0 | 0 | 忽略 | 否 |
| 1 | 0 | 纳入 | 否 |
| 2 | 1 | 纳入 | 否 |
| 3 | 1 | 纳入 | 仅旧余额非零时 |

表中规则适用于已知二值和稳定的非复位采样沿。旧余额为零时各编码均屏蔽 ready 和两类发送，首份可计信用在沿后才形成可用余额。编码 1 可先积累信用再切换编码做端口观察。连续流入到 15 再触发 15→0 或 15→15 的历史只覆盖表示边界，真实生产可达性和并发许可仍须由协议和父级轨迹证明。

| 条款 | 叶端写者、读者与实际可观察精度 | 消费者精度、证据缺口与承接 |
| --- | --- | --- |
| `P-READY` | RTL 87–91、95–111、181 行。寄存余额和实时状态生成组合 ready，入口 valid 和同一 ready 决定本地普通发送。上游接口可读一位 ready，等待沿仍可同时观察 valid。 | 上游实际采样沿、受阻保持与撤回合同待确认。端口可观察本地握手，等待时限和端到端进展由父级及对端合同和集成观测关闭。 |
| `P-POOL` | RTL 88、90–91、95–111 行。4 位寄存器由复位、信用流入和发送驱动，由准入和发送选择读取。余额无输出，ready 只在编码 2、3 反映余额是否非零。停止流入并在编码 2 连续给定已知请求，可用后续有效窗、排空发送次数和最终 ready 比较净额。 | 单拍 ready 只能给出有无信用。在状态屏蔽窗须通过后续合法或诊断历史区分余额。协议负责人提供真实额度、授还规则和并发许可，父级验证信用源与同步。 |
| `P-FLIT` | RTL 89–90、108–109、112–146、182–184 行。普通 flit 的全部输入位均由输出寄存器保留，空 flit 写全零。沿后 flitv 界定事务有效，已知载荷后的非复位静默窗可单独查原始总线保持。 | 叶端 162 位可全量比较。尤其 `addr[47:0]`、三个 11 位节点 ID、两个 12 位事务 ID、`lpIDWithPadding[7:0]`、MemAttr、MPAM 和 `rsvdc[3:0]` 均有物理位段。协议语义宽度、地址单位与高位/对齐、ID 别名、填充及保留位规则待独立字段表。父级和对端须追溯实际切片、重拼接、扩展和采样使能，才可裁定是否存在系统级裁剪、缺接或消费者确实无需某位。当前无父级证据可关闭这些疑点。 |
| `P-RESET` | RTL 95–111、112–146、171–175、181–184 行。余额、flitpend 和 flitv 有异步清零，ready 随余额组合变化。原始载荷仅由时钟过程写入，载荷过程没有 reset 门控。两沿间断言且传播稳定时可分别观察控制与先前已知载荷。 | 事务仅在有效窗比较载荷，消费者实际无效窗屏蔽、系统释放和跨复位同步由父级、对端和复位合同核实。上电未知值、同刻断言的载荷与四态传播须另取证据。 |

本地安全检查按沿前事件预测沿后有效窗和载荷。同一轮比较接受与登记的一一对应，覆盖相邻有效窗、受阻沿无发送、无请求的空 flit 及禁止额外发送。持续无信用的窗口只检查等待安全性质。有限恢复与排空在人为给定信用和状态历史下比较，系统 liveness 仍由 `OPEN-PARENT-01` 承接。叶端没有独立的错误、取消或重放响应，当前闭包也没有可作为检查证据的已启用功能断言。前序拟定的属性与实际运行状态见 `OPEN-EXEC-01`。

## 关键风险与残余责任

| 事项 | 风险与影响 | 承接和关闭条件 |
| --- | --- | --- |
| `OPEN-PROTOCOL-01` | 首信用同拍误旁路、同拍收发净额错误、最后一份信用、回绕、编码 3 的正常发送与空 flit 竞争以及全 162 位字段错位。现有输入不足以裁定合法编码及轨迹、额度、授还许可与保留位语义。 | 协议及接口负责人提供当前版本的字段、额度与合法历史条款。纳入不变输入后复核来源，再执行可区分的正反对照。端口诊断保留独立分类，生产协议验收仍受阻。 |
| `OPEN-PARENT-01` | 本地发送只完成叶端义务，系统接受、响应消费、等待界限、跨复位在途归宿及信用同步证据缺失。 | 父级集成负责人提供当前基线连线与采样合同，再以对应集成观测验证接受、响应和信用恢复。 |
| `OPEN-RESET-01` | 复位稳定窗与时钟同刻混读会误判载荷或控制。无效载荷的上电值、四态行为及父级屏蔽仍待证明。 | 复位及集成负责人提供断言、释放和屏蔽合同。验证侧分别观察异步稳定窗和同刻事件，并补足所需四态证据。 |
| `OPEN-EXEC-01` | 尚未建立本轮构建、真实仿真、独立判据自检、回归及覆盖证据。前序文档所列断言编译、综合和形式化仍为 `Unrun`。 | 验证侧按授权实现并以本轮构建、签名回执和可复现的正反对照关闭 UT 执行子项。对其余证据维持实际状态并注明责任。 |

## 实现与采样约定

后续由 `transactions` 表达请求身份、字段、状态/信用刺激和可观察事件。环境内 agent 提供事务 API，driver 唯一持有物理驱动，monitor 分别采集同一上升沿前后的全接口快照和异步复位稳定窗。独立 model 根据输入历史产生期望。checker 比较准入、有效及全字段，按事务身份核对接受与本地登记的一一对应，检查无丢失、重复、额外发送及未结清义务。信用阻塞期间只在明确的局部历史及时间界限下评估完成。coverage 按实际观察采样，分别记录到达和有效检查。tests 只通过事务 API 描述场景。复用已登记的工程入口、根 fixture 与 Toffee 组件。

## 覆盖目标与退出条件

- 原生覆盖遵循 `COVERAGE-POLICY.json` 与登记配置，line 至少 99%、branch 至少 99%、toggle 至少 90%。物理源码行数用于输入盘点，后续可执行计数以当前签名全量的原生计数器为准。
- 功能覆盖默认对每个正权重 group、point、cross 各要求 100%。当前阶段未指定其他目标。必要场景及缺口复核范围继续适用。缺口按缺需求、缺场景、缺观察或有依据的不适用归因并列出关闭条件。
- 硬件通过要求当前版本的有效构建和签名全量，在所需范围内以合法输入运行、实际采样、独立比较并结清完成义务，保留能区分预期与错误的对照。所有必验要求与覆盖目标须闭合。真实设计 FAIL 阻塞通过，设施 ERROR 须纠正并保留事实。必验 OPEN、UNCERTAIN、未运行、不可观察或未关闭缺口保持 INCOMPLETE。按 DUT 范围给出硬件结论，父级系统验收由对应合同承担。
- 工作流交付以阶段 Checker 和证据要求为准。可以提交披露未完成范围或真实失败的报告，保留精确 nodeid、实际种子、输入与构建绑定、签名 run、同轮覆盖及失败所需波形。保留实际 FAIL、ERROR、UNCERTAIN 和既有规格 OPEN。验收资料与既有运行原件保持原字节。若出现设施错误，记录首错并修复受影响范围。报告状态与硬件结论分别给出。

## 行为族与来源归属

交接设计的 `FG-LINK` 下四条功能线分别归入 `G-READY`、`G-POOL`、`G-FLIT`、`G-RESET`。OPEN 各有归属，其中 `G-EVIDENCE` 是验证签核义务。两份 RTL2Spec 输入针对同一 RTL，质量复核第 14–17 行可交叉定位四条功能线，不能提供独立行为预期。

从端口反查，入口 ready/valid 属于准入与普通发送交界，29 个输入字段和 flit 属于发送及字段交接，状态与 lcrdv 横跨准入、记账和空 flit 选择，reset、clock 与 flitpend 属于时序及局部恢复。flitv 是发送登记观察点，也是信用消费的交叉核对点。接口未导出远端接受、响应、flush、replay 或 error 通道。外部在途事务如何取消或继续由 `G-PARENT` 承接。

尚无可分类的当前基线上下游实现证据来确定合法状态轨迹、字段语义、真实授还许可或远端采样。已有实例名与父实例名仅能定位取证。若不同父实例使用不同参数、接口切片或采样机制，归属与适用范围需分别核对。当前四个候选局部族只适用于所选固定 TXREQ 叶端。

## 可观察功能点

以下功能点按各自能独立判定的结果划分，沿用四个 `P-*` 需求。检查点是规划，当前基线只提供 RTL 派生的候选语义。拟用的独立依据与其仍待提供的部分见各项 OPEN。

| 要求 | 局部承诺及禁止副作用 | 合法域与分界 |
| --- | --- | --- |
| `P-READY` | 在非复位稳定窗，以本沿前态判定组合准入与交接（`CK-READY`）。有待发请求而被屏蔽、或旧余额为零且首信用同沿到达时，本沿无普通登记（`CK-COVER-WAIT`）。 | 已知二值与预置前史可做端口诊断。生产保持、许可和可达编码由 `CK-OPEN-PROTOCOL`、`CK-OPEN-PARENT` 确认。 |
| `P-POOL` | 一份流入或一次发送分别改变一份余额，并发按净收支且最后一份可耗尽（`CK-POOL`）。另查只收回绕和并发对照（`CK-POOL-WRAP`）。 | 用公开事件和后续排空间接观察旧余额。数值表达边界可诊断，协议额度及授还资格待 `CK-OPEN-PROTOCOL`。 |
| `P-FLIT` | 普通交接同沿登记一次完整载荷，连续请求逐拍保持顺序（`CK-FLIT`）。有旧信用的编码 3 中无请求才候选生成零空 flit（`CK-FLIT-EMPTY`）。静默沿无额外有效窗，已知原始载荷的保持单查（`CK-FLIT-QUIET`）。 | 物理位段可见。地址单位、ID 语义、保留位合法性及接收端消费精度待 `CK-OPEN-PROTOCOL` 和 `CK-OPEN-PARENT`。 |
| `P-RESET` | 两沿间断言后局部控制在传播稳定时清零（`CK-RESET`）。释放不自行登记，首个未复位沿的 flitpend 与真实发出分别检查，恢复请求必须来自新的接受窗（`CK-RESET-RECOVER`）。 | 已知局部前史与分相采样可观察。上电及同刻四态、消费者门控由 `CK-OPEN-RESET` 承接。系统在途归宿仍属 `CK-OPEN-PARENT`。 |

四个开放检查点分别对应协议适用域、父级与对端、系统复位和执行证据。各项的刺激与可观察结果在其证据或环境可用后才能兑现，当前继续保留为未完成义务。

## 比较器范围与完成义务

每条历史以统一的沿编号或异步窗编号保存三份记录。**驱动历史**保存计划与实际施加的 reset、编码、信用、valid、字段和测试侧身份，两者先逐项核对。**预定事件**在看 DUT 输出之前，由固定输入计划及候选规则生成每窗预期的准入、普通接受、流入、普通／空／静默登记、载荷和净额。**实际观察**冻结沿前和同沿更新稳定后的快照，再从非复位沿前的实际 `io_in_valid && io_in_ready` 记录交接，从沿后实际 `io_out_flitv` 记录登记，按沿号和输入侧身份与预定账双向对账。实际 `ready`、`flitv`、载荷和内部 `lcreditPool` 不回填预定账。沿后 `ready` 是下一采样点的候选准入信息，采样前若有组合输入变更须重新取沿前快照。

稳定的非复位沿记录 `reset`、`io_state_state[1:0]`、`io_out_lcrdv`、`io_in_valid`、`io_in_ready` 和全部有效请求字段，沿后记录 `io_out_flitpend`、`io_out_flitv`、`io_out_flit[161:0]` 和稳定后的 `io_in_ready`。异步断言与释放另外各给不含上升沿的稳定窗。有效快照缺字段、位宽不符或存在未知有效位时给出明确差异。原始无效总线读数属于指定的保持诊断。固定的试验观察窗结束时核对漏交接、漏登记、意外登记、顺序和未结义务。等待或排空的界限由输入计划给定，系统进展时限仍为 OPEN。

| 判定面 | 可比较内容与依据 | 限制及下一证据 |
| --- | --- | --- |
| 验证设施与输入证据 | 验证实际驱动等于计划、沿前沿后快照完整，以及比较器拒绝提前一沿、漏记入账或多扣、位段互换与高位丢失、伪造有效窗及旧载荷冒充新发送。正负对照走同一个比较入口。 | 设施自检只支持实际走到的比较路径。端口形状或基线变更时，先重核 38 个端口及 29 个位段，有缺段或位宽变化即要求重新审阅。 |
| 叶端候选一致性 | 合法前史在此指对当前叶端可以从稳定复位和真实施加的输入边沿重建的局部前态。相同前史的正反对照用于定位差异。信用计数由候选资格和预定发送生成，停收后固定在编码 2 以预期余额限制探针次数，并另给一个有效请求查额外发送。 | 当前没有受版本化生产合同支持的场景。任意状态切换、四位回绕、高位或保留位压力和无效总线保持都须保留端口诊断标签；局部一致性仅支持 `inferred`。 |
| 独立行为验收 | 从版本化字段表、信用规则、producer 许可与消费者采样合同生成合法轨迹和预期，再逐字段、逐身份和逐时间窗核对。 | 现有同源资料提供物理位映射和局部候选规则。四项 OPEN 保留其关闭条件、承接方与结论影响，叶端全位可见性只覆盖当前接口。 |

**复位余额区分性对照。** 先在编码 `2`、`valid=0` 下给两次可计流入，再停流入，以可区分的非零请求消费一次。计划余额为一份，实际须观察本次普通接受及其有效登记，同时确认沿后 `ready=1`。断言前把 `valid` 和 `lcrdv` 置零，编码保持 `2`，记录断言前仍可准入。两上升沿之间断言 reset 并等传播稳定，检查 `ready/flitpend/flitv` 全为零，原始已知载荷在该无时钟沿窗单查。保持跨沿后分相释放，编码继续为 `2` 且全程无新授信，释放后送不同的新请求并跨首个未复位上升沿观察。应无交接或登记，首沿只置 `flitpend`。同一前史在不施加第二次复位的对照中可直接接受该新请求。该对照能拒绝状态屏蔽假清零和仅在 reset 高时屏蔽的残余额。随后单独送首份新信用，检查该沿仍无交接，下一允许沿才登记新请求。

## 来源逐行处置

原始资料以 `ut_project/results/input_inventory.json:7–10,20–23` 为边界。下表中的“设计原文”指 `inputs/rtl2spec/Decoupled2LCredit_design_document_zh.md`，“质量复核”指 `inputs/rtl2spec/Decoupled2LCredit_document_quality_review.md`。行号为原文物理行。逐行索引覆盖设计原文 339 个非空行和质量复核 52 个非空行，按 逐行索引 (归档路径：`../verification/decoupled2_l_credit-line-map.md`) 给每行一个主检查点或具体的 `IGNORE` 理由。下表补充同行多义和责任分界。表中候选局部行为对应 `inferred`，承接和缺口仍为 OPEN。

| 来源与物理行 | 适用条款和同行代表关系 | 处置 |
| --- | --- | --- |
| 设计原文 10、14–16、20–21、25–26、30–31、45、49–53、59–64、70–72、74、76、80–85、89–104、286–287、320–321 | `CK-READY` / `CK-COVER-WAIT` 对应准入与保持，`CK-POOL` 对应组态、入账和消费，`CK-FLIT` / `CK-FLIT-EMPTY` 对应打包与互斥，`CK-RESET` 对应控制清零。 | L286–287 定位入口握手，L320–321 定位流入资格与实时状态。L45 以 `CK-OPEN-PARENT` 代表边界，保留同段的三个局部族。L50、59、72 涉及未接受请求由 producer 持有的协议义务；L52、60、64、71、104 的远端采样、无远端确认及响应义务由 `CK-OPEN-PARENT` 承接；L53 另关联 `CK-OPEN-PARENT`、`CK-RESET-RECOVER`。L85 的等待与首信用之外还有 `CK-POOL`、`CK-FLIT`、`CK-FLIT-EMPTY`，覆盖沿后可用量、连续有效和空 flit 的最早发送沿。 |
| 设计原文 109、111、113、115、117、119、121、199、208、213、219、224、241、245、393、402、407、411、415、417、419–421、423；质量复核 14 | `G-READY` → `P-READY` → `CK-READY`、`CK-COVER-WAIT` | 准入基于原有余额及沿前编码，首信用和后续接受分窗。L119 的局部新请求恢复另关联 `CK-RESET-RECOVER`。持有义务、编码轨迹及真实采样合同留给 `CK-OPEN-PROTOCOL`、`CK-OPEN-PARENT`。 |
| 设计原文 125、127、129、131、133、135、137、200、209、212、220、223、242、394、403、406、425、429、431、433–435、437、467、471、473、475–477、479；质量复核 15 | `G-POOL` → `P-POOL` → `CK-POOL`、`CK-POOL-WRAP` | L131 同时要求净额、末份耗尽与四位表示回绕。L133 和质量复核 L15 另由 `CK-FLIT-EMPTY` 检查首份信用不立即返还。并发及回绕的协议许可和额度由 `CK-OPEN-PROTOCOL` 裁定，L135 的跨复位信用同步由 `CK-OPEN-PARENT` 承接。 |
| 设计原文 141、143、145、147、149、151、153、181、201、210、221、243、288–319、323、339、395、404、439、443、445、447–449、451；质量复核 16 | `G-FLIT` → `P-FLIT` → `CK-FLIT`、`CK-FLIT-EMPTY`、`CK-FLIT-QUIET` | L145、147、210、221、443、448–449 分别含普通全位、空事件或静默原始保持中的多个义务，按三个检查点共同分解。L317 的首沿 pending 单归 `CK-RESET-RECOVER`。L151、323 及质量复核 L16 的消费精度与空 flit 解释仍由 `CK-OPEN-PROTOCOL`、`CK-OPEN-PARENT` 承接。 |
| 设计原文 157、159、161、163、165、167、169、202、211、222、232–233、244、284–285、332、363、396、405、453、457、459、461–465；质量复核 17 | `G-RESET` → `P-RESET` → `CK-RESET`、`CK-RESET-RECOVER` | L159、163、165、211、222、244、457、461–464 共同追溯到断言稳定窗与恢复两个检查点。L165、167、169、233 的上电、同刻、宏分支适用性及消费者释放分别由 `CK-OPEN-RESET` 和 `CK-OPEN-EXEC` 保留。L167、465 的系统在途与同步由 `CK-OPEN-PARENT` 承接。复位余额的编码 2 定向探针细化 L163 的清余额与准入关系。 |
| 设计原文 35、39、177、182–183、189–193、234–235、249、253、257、265–268、274–277、331、338、360–362、369–376、378–379；质量复核 13、26、32–35、41–47、51、57、67、71–73 | 外部及证据义务按 `G-PROTOCOL`、`G-PARENT`、`G-RESET-SYSTEM`、`G-EVIDENCE` 归属 | L39 列出四项 OPEN，L265–268 与质量复核 L32–35 顺序直接对应各自的关闭义务。L177、189、249 先按许可和依据处置，checker 反例与正式执行关联 `CK-OPEN-EXEC`。L182、253、257 和 L369–376 代表多族的计划或实现定位，具体准入、信用、发送和复位由各局部 CK 同查。L274、质量复核 L51、67、71–73 的 Pass 限于静态文档与端口核对。L275 与 L193 的计划、L276–277 与质量复核 L41–47、73 的 Unrun 由 `CK-OPEN-EXEC` 跟踪。L338 的编码驱动和复位关系另见 `CK-POOL`、`CK-RESET`。 |

纯格式或文档管理行在逐行索引中记 `IGNORE`。功能性标题、数据表行、图的接口关系及运行状态另有检查点归属。

| 设计原文行 | 质量复核行 | 非功能文字的处置理由 |
| --- | --- | --- |
| 2–6、41–43、47、107、173–175、195、247、251、255、280、409 | 2–4、11、49、55、65 | 文档标题、版本或纯导航层级，具体条款由邻近行单独关联。 |
| 8、12、18、23、28、33、37、179 | — | 只标示相邻段落用途，行为由随后的条款行关联。 |
| 55–58、66–69、78–79、185–188、204–207、215–218、226–231、237–240、259–264、270–273、282–283、325–330、334–337、341–346、358–359、365–368、381–382、387–392、398–401、413–414、427–428、441–442、455–456、469–470 | 19–22、28–31、37–40、69–70 | 表头与排版分隔线，表中各数据行单独处置。 |
| 87–88、105 | — | 图表代码围栏，仅有格式意义。 |
| 123、139、155、171、278、347–356、377 | 6–9、23–25 | 文档来源、静态版本或生成配置身份，供绑定追溯。 |
| 197、481 | 53、59–63、75 | 生成器索引、工件识别或段界标记，供文档工具使用。 |
| 383–385 | — | 文档编辑历史而非新增行为条款，当期语义见正文的相应检查点。 |

### 规格复核与场景规划移交

从原文的事务生命周期、具体行为、附录 A 端口和附录 D/E 查到本合同的八个行为族、八项要求和十三个检查点，再由实际端口、状态变化及无端口的外部义务反查出处。原文 `CASE-*`、`COV-*` 和拟定属性是来源追溯标识，实际 pytest 节点、比较记录和覆盖留待后续阶段建立。局部规则保持 `inferred`，其作用域为已登记的固定 TXREQ 叶端。

| 反查对象 | 当前处置与待规划义务 |
| --- | --- |
| 入口、等待与首次可用信用 | `G-READY/P-READY` 对照设计原文 L50、L76、L85、L109–123 和 L419–423。分别规划准入矩阵、受阻且无流入、受阻且首信用同沿到达、以及同一身份实际交接与同沿登记的连续窗。拒绝提前一沿及额外登记。没有指定恢复刺激的等待只判有限安全。 |
| 流入、普通和空发送的信用交叉 | `G-POOL/P-POOL` 对照 L70、L125–139 和 L431–479。规划编码 0 忽略、编码 1 暂存后探测、独立小额净额与最后一份扣减、普通与空发送分别同沿流入，以及固定次数排空。表示上界与回绕、并发保留两个诊断历史。L129 的复位优先另外安排持有复位时尝试在编码 2 流入，再释放且无新授信探测，关联 `CK-RESET`。 |
| 发送类别、边沿与消费者精度 | `G-FLIT/P-FLIT` 对照 L141–155、L210、L221 和 L288–319。规划每个接受身份的 29 字段逐位比较、相邻位段错位与高位丢失反例、背靠背有效、编码 3 普通与空 flit 的同前史对照，以及已知非零载荷后的静默保持。普通零字仍按普通身份比较，空 flit 还须对账一次信用消费。 |
| 异步清除与局部恢复 | `G-RESET/P-RESET` 对照 L157–171、L211、L222 和 L457–465。空闲及非空前史分开，从编码 2 中预置两份信用、消费一份构造断言前非零余额和已登记已知载荷。断言、持有、分相释放、无新授信的首个未复位沿、首信用和后续实际接受分别核对。用无第二次复位的对照验证余额探针有区分能力。 |
| 跨层与执行证据 | 四项 OPEN 从 L265–268 和质量复核 L32–35 反查到承接方、关闭证据和影响，见「关键风险与残余责任」。在验证主规格里为协议、父级和系统复位保留待补或外层承接的场景处置。待有独立来源时，确认地址单位及消费精度、真实可达历史、远端逐事务终态和四态释放规则。执行义务按登记覆盖政策和同轮证据复核。 |

## 结构化设计合同

四条局部要求保留 inferred，四项开放义务保留 open。YAML 记录各行为族的来源与责任及其要求引用。

```yaml
kind: design
dut: decoupled2_l_credit
behavior_groups:
  - id: G-READY
    behavior: 入口准入、等待与首信用生效
    source: "inputs/rtl2spec/Decoupled2LCredit_design_document_zh.md#L109-L123"
    responsibility: 叶端按实时编码与既有信用给出准入。请求身份与待发保持由 producer 负责，合法保持历史与实际采样沿仍待确认。
    requirements: [P-READY]
  - id: G-POOL
    behavior: 本地信用收支、同沿净额、最后一份消费与表示边界
    source: "inputs/rtl2spec/Decoupled2LCredit_design_document_zh.md#L125-L139"
    responsibility: 叶端维护单份信用的收支及复位后的局部余额。父级与对端负责授还许可、额度、信用来源及重同步。表示回绕属于端口诊断。
    requirements: [P-POOL]
  - id: G-FLIT
    behavior: 普通请求登记、空 flit 选择、逐位载荷与静默窗
    source: "inputs/rtl2spec/Decoupled2LCredit_design_document_zh.md#L141-L155"
    responsibility: 叶端通过有效窗交出普通或空 flit，并维持本地顺序。对端取样、空 flit 解释及实际字段切片由父级及接收端承接。
    requirements: [P-FLIT]
  - id: G-RESET
    behavior: 局部异步清控制与重新建立信用后的发送
    source: "inputs/rtl2spec/Decoupled2LCredit_design_document_zh.md#L157-L171"
    responsibility: 叶端清余额和标志，并根据复位后的输入历史恢复本地准入。集成负责复位释放、无效窗屏蔽、外部在途归宿及信用同步。
    requirements: [P-RESET]
  - id: G-PROTOCOL
    behavior: 字段语义精度、编码轨迹、额度及并发许可的适用域
    source: "inputs/rtl2spec/Decoupled2LCredit_design_document_zh.md#L265"
    responsibility: 协议及接口负责人确认版本化规则并核对上游实际编码。现有单叶闭包只能给出物理字段与编码观察。
    requirements: [OPEN-PROTOCOL-01]
  - id: G-PARENT
    behavior: 目标接受、空 flit 解释、响应消费、进展及外部在途恢复
    source: "inputs/rtl2spec/Decoupled2LCredit_design_document_zh.md#L266"
    responsibility: 父级与对端负责人核查当前 TXREQ 的连接、切片、采样、信用同步与目标事务完成。叶端只交付本地登记证据。
    requirements: [OPEN-PARENT-01]
  - id: G-RESET-SYSTEM
    behavior: 上电、同刻四态及系统复位释放与屏蔽
    source: "inputs/rtl2spec/Decoupled2LCredit_design_document_zh.md#L267"
    responsibility: 复位和集成负责人定义系统时序与消费者屏蔽，验证侧取得独立复位窗及同刻四态观察。
    requirements: [OPEN-RESET-01]
  - id: G-EVIDENCE
    behavior: 本轮执行与签核证据义务
    source: "inputs/rtl2spec/Decoupled2LCredit_design_document_zh.md#L268"
    responsibility: 验证侧分别记录构建、独立判据、真实运行、覆盖和未执行的属性编译、综合或形式化工作。
    requirements: [OPEN-EXEC-01]
requirements:
  - id: P-READY
    statement: 仅在有旧信用且状态编码为 2 或 3 时准许入口交接。受阻请求本沿既不接受也不登记发送，首份可计信用无同沿旁路。
    precondition: 从复位或可重建的输入前史得到旧信用状态。时钟上升沿前 reset 为 0，状态、流入信用和 valid 已知且稳定。待发保持是局部实验约束，生产许可见 OPEN-PROTOCOL-01。
    observation: 同窗比较沿前 io_in_ready、io_in_valid 和沿后 io_out_flitv。等待窗检查 valid 为高且 ready 为低时无发送。首信用窗与后续有旧信用窗成对区分。
    timing: ready 随余额和实时状态组合变化。以非复位上升沿前的两信号同高确定接受，该沿稳定后观察登记。有首信用的沿后 ready 仅供后续采样。
    source: "inputs/rtl/Decoupled2LCredit.sv#L87-L111"
    basis: inferred
    next_action: 取得版本化的状态准入、producer 保持及采样合同，以零余额首信用和非零余额合法接受作正反对照。实际父级时序见 OPEN-PARENT-01。
  - id: P-POOL
    statement: 每个有资格的流入事件加入一份信用，每次普通或空 flit 登记消耗一份旧信用。同沿二者俱有或俱无时保持，编码 0 忽略流入，编码 1 可积累信用。仅流入时四位表示可能从 15 回绕到 0。
    precondition: 复位后用外部历史建立旧余额，非复位沿前状态、入口和 lcrdv 稳定。编码跳转、连续授信和表示边界未经协议许可时仅作端口诊断。
    observation: 用外部输入历史记账，在编码 2 无新信用的受控排空窗比较可发送次数与最终 ready，区分只收、只发、同沿和无事件。对照最后一份扣减、上界只收和上界并发。内部余额供定位。
    timing: 资格与发送皆用同一沿前快照。入账、扣减或保持形成沿后余额。旧余额为零时首份流入最多形成一次入账，该沿无普通或空 flit。复位优先清零。
    source: "inputs/rtl/Decoupled2LCredit.sv#L87-L111"
    basis: inferred
    next_action: 取得当前基线的独立信用额度、授还资格、并发规则与父级状态轨迹，分类诊断历史，并用不同起始余额和同沿收发对照验证净额。
  - id: P-FLIT
    statement: 普通接受按固定映射登记一笔保留全部 29 个字段的 162 位 flit。编码 3、有旧信用且无入口 valid 时登记一笔全零空 flit。两类发送互斥。无事件的非复位沿将 flitv 置低并保持已存载荷。
    precondition: 非复位沿前控制已知且稳定，普通请求的所有物理字段已知。空 flit 从沿前正常请求与旧余额前史区分。原始总线保持检查须先写入已知载荷。
    observation: 按同沿稳定后的 io_out_flitv 判定发送窗，逐位比较 io_out_flit 和接受顺序。连续有效高电平逐拍计数。根据沿前事件给空 flit 分类，零值本身不能确定事务类型。静默窗独立观察已知原始总线。
    timing: 沿前决定发送类别。普通接受或空 flit 与登记有效和载荷在同一上升沿更新，后续接受可在下一沿登记。
    source: "inputs/rtl/Decoupled2LCredit.sv#L87-L146"
    basis: inferred
    next_action: 取得版本化 TXREQ 字段与空 flit 规则及实际接收切片和采样证据，用区分性字段向量和编码 3 的互斥对照复核。远端接受和消费保留 OPEN-PARENT-01。
  - id: P-RESET
    statement: 高有效复位清零信用、flitpend 和 flitv，ready 随零余额落低。释放本身无登记，首个未复位沿置位 flitpend。恢复后重新依旧信用准入。载荷寄存器无直接复位赋值。
    precondition: 分别从空闲和有已知非零载荷及信用的前史开始，两上升沿间断言并留出传播稳定窗，保持跨沿，释放与时钟沿分开。上电未知及同刻边界由 OPEN-RESET-01 处理。
    observation: 断言前后比较 ready、flitpend、flitv，并间接核对清零余额后的恢复。对已有载荷可独立读两沿间的原始保持，事务比较仍由有效限定。记录首个未复位沿与首信用后新请求的本地登记。
    timing: 控制在复位断言传播稳定后可观察清零，无需等时钟。flitpend 在首个未复位上升沿后置位，与发送无关。复位同刻的原始载荷需另行判定。
    source: "inputs/rtl/Decoupled2LCredit.sv#L95-L185"
    basis: inferred
    next_action: 取得当前基线的复位断言、释放、无效窗屏蔽和系统恢复合同，分开验证稳定窗、同刻边界和跨复位信用同步。
  - id: OPEN-PROTOCOL-01
    statement: TXREQ 字段语义精度、状态编码及真实可达轨迹、信用额度、授还规则和同拍许可需要独立确认。
    precondition: 对任意位型、四种编码、信用表示上界、空 flit 或同时收发作协议级裁决。
    observation: 将字段表、上游编码及合法驱动轨迹与叶端端口和对端解码逐项对照，复核地址高位、填充、保留位和并发许可。
    timing: 独立条款需给出允许的转换、信用生效沿及发送和归还的时序边界。
    source: "inputs/rtl2spec/Decoupled2LCredit_design_document_zh.md#L265"
    basis: open
    next_action: 由协议与接口负责人提供对应版本的本地独立字段和信用状态合同，重新盘点后按条款执行可区分的合法正反对照。
  - id: OPEN-PARENT-01
    statement: 目标实际接受、空 flit 解释、响应消费、有限进展和跨复位在途与信用重同步由父级及对端负责。
    precondition: 在所绑定 TXREQ 实例经过真实 producer、父级状态和对端链路完成集成事务，包含停顿与在途复位。
    observation: 对照同基线的父级连线与接收端实际解包，观测字段消费、获取信用、目标接受、响应身份和复位前后信用同步。
    timing: 远端采样、有效门控、完成窗口和取消边界需要集成合同给出。叶端同沿登记只界定本地事件。
    source: "inputs/rtl2spec/Decoupled2LCredit_design_document_zh.md#L266"
    basis: open
    next_action: 由父级及对端负责人提供当前实例的连接、采样和进展合同，再用同基线集成证据逐项核对消费精度、接受和恢复。
  - id: OPEN-RESET-01
    statement: 上电与复位同时钟同刻的四态行为、无效载荷屏蔽和系统复位断言释放边界需要确认。
    precondition: 上电后未建立已知载荷，或断言与时钟沿重合，或系统复位释放及消费者恢复采样。
    observation: 分别记录异步稳定窗与同刻四态波形、控制和原始载荷，以及父级实际屏蔽和释放门控。
    timing: 稳定窗与同刻窗分别评估。断言释放相位及首个系统合法采样沿由复位与集成合同确定。
    source: "inputs/rtl2spec/Decoupled2LCredit_design_document_zh.md#L267"
    basis: open
    next_action: 由复位及父级负责人提供当前配置的复位与屏蔽合同，配套四态环境取证并核对实际消费者。
  - id: OPEN-EXEC-01
    statement: 当前基线的构建、真实 DUT 运行、独立判据自检及功能和原生覆盖证据待建立。前序记录的断言编译、综合和形式化仍为 Unrun。
    precondition: 按登记配方构建对应 RTL，并在明确合法域及判据来源后执行授权范围。
    observation: 当前构建身份、签名运行、精确节点、实际种子、结果、覆盖和必要波形，并保留负对照及真实失败。
    timing: 先核验输入和构建，执行后用同轮证据核对结果与覆盖，随后审阅残余。各项按执行事实关闭。
    source: "inputs/rtl2spec/Decoupled2LCredit_design_document_zh.md#L268"
    basis: open
    next_action: 验证侧补齐当前基线的环境、判据、正反对照和签名全量，再复核覆盖与缺口。断言编译、综合和形式化按各自证据状态记录。
checkpoints:
  - id: CK-READY
    requirement: P-READY
    stimulus: 从稳定复位后的零余额及单份信用预置后的非零余额出发，交叉编码 0、1、2、3 和入口 valid。两沿间改状态后等组合稳定，保持同一余额做对照。编排的编码切换按端口诊断记账。
    observation: 取两沿间编码与 ready 的稳定变化。取非复位沿前 io_state_state[1:0]、io_out_lcrdv、io_in_valid、io_in_ready 及同沿更新稳定后的 io_out_flitv。
    comparison: 以预定旧余额和编码矩阵比较沿前 ready，再分别核对实际交接和同沿登记。四种编码的准入是 RTL 候选，生产编码与生效规则待独立条款。
    completion: 每个预定普通接受在对应沿后恰有一笔普通登记。无交接窗逐沿核对约定的空或静默事件。首信用仅改变后续准入，提前一沿的对照须被拒绝。
  - id: CK-COVER-WAIT
    requirement: P-READY
    stimulus: 编码 2 下从零余额构造无流入等待、首信用到达、后续允许沿三个窗。另以非零余额重建编码 0、1 的屏蔽对照。待发身份及字段稳定属于局部实验约束。
    observation: 沿前取 reset、io_in_valid、io_in_ready、io_out_lcrdv 与 io_state_state，沿后取 io_out_flitv，并单记稳定后的 io_in_ready 和下一实际沿前快照。
    comparison: 受阻窗必须观察到沿前 valid 高且 ready 低，并检查同沿后 flitv 低。首份信用到达沿仍为等待，随后实际有旧信用且编码允许才核对交接。前史许可和生产保持规则待独立确认。
    completion: 持续无授信时只结清有限窗口内的无交接、无发送。安排恢复时以同一输入侧身份结清随后一次交接及对应登记，等待分箱以实际受阻窗为证。
  - id: CK-POOL
    requirement: P-POOL
    stimulus: 每组从稳定复位及已编定的小额信用历史开始。对照编码 0 忽略和编码 1 暂存，普通和空发送各自有或无同沿流入，并含只收和无事件、旧额 1 的耗尽组。停流入后以编码 2 和已知普通请求排空，未证实的编码切换及授信组合标诊断。
    observation: 沿前同时采 io_out_lcrdv、io_state_state、io_in_valid、io_in_ready，同沿后采 io_out_flitv 和稳定后的 ready。逐个记录排空的有效窗及末次扣减后的 ready。
    comparison: 外部账对每份预定的合资格输入加一，对每笔预定普通或空发送减一，净额为零时保持。用不同初额的固定排空计划区分漏入账、重复扣减、并发误加和误减。actual 只用于比较。单位与资格仍是候选。
    completion: 逐沿结清排空前的流入与登记对照、每个排空探针、耗尽后的 ready 以及额外仍给 valid 的无发送窗。内部 lcreditPool 仅作差异定位。
  - id: CK-POOL-WRAP
    requirement: P-POOL
    stimulus: 从复位在编码 2、valid 为零时预置 15 次信用流入。重建同一前史，在第 16 个受控沿分别只收和同时接受已知普通请求。回绕组再给单份新信用。
    observation: 沿前看 io_out_lcrdv、io_state_state、io_in_valid、io_in_ready，沿后看 io_out_flitv、io_in_ready 与停收后的排空有效窗。
    comparison: 只收预期 15→0 且当沿无发送，并发预期 15→15 且当沿正好一份普通登记。固定排空次数和恢复窗口分别拒绝错误饱和、错误回绕及并发误扣。四位是表示边界，协议额度与可达性待独立裁定。
    completion: 回绕后用无新信用的有效请求证实零余额，再检查首信用沿无旁路及随后发送。并发组需另完成 15 次有效排空与耗尽后无发送。两组保留诊断标签。
  - id: CK-FLIT
    requirement: P-FLIT
    stimulus: 已知信用前史下安排彼此可区分的普通请求、背靠背接受和编码 3 下 valid 为高的竞争对照。使用输入侧身份和按位差分向量。全零普通载荷及高位、保留位压力的协议许可待分类。
    observation: 冻存沿前全部 29 个 io_in_bits_*、io_in_valid、io_in_ready、io_out_lcrdv、io_state_state；同沿稳定后采 io_out_flitv 与 io_out_flit[161:0]。连续高有效每沿采一次。
    comparison: 按端口表逐一提取 29 个物理位段，与沿前已核对的输入逐字段比较全部 162 位。检查相邻位段互换、首尾位和地址高位截断等反例。该位表同源，独立 TXREQ 字段表和实际消费切片待取证。
    completion: 各接受身份须在同沿正好登记一次，全部位段各比一次，按序核清，拒绝旧身份、延迟、多发和漏发。有效位未知或缺段单列为未完成比较。本地登记结清后仍保留远端义务。
  - id: CK-FLIT-EMPTY
    requirement: P-FLIT
    stimulus: 编码 3 且同一旧信用非零前史下，成对驱动无请求和带身份的普通请求。另测零余额时 valid 为零且首信用流入，下一沿在条件持续时应发送空 flit。编码 0、1、2 各有无请求对照。
    observation: 冻存沿前 io_in_valid、io_in_ready、io_state_state、io_out_lcrdv，将沿后 io_out_flitv、io_out_flit[161:0] 与预定分类同窗关联。
    comparison: 预定空 flit 要求沿前无请求且有旧信用，沿后有效并全零。预定普通仍以接受身份和全字段比较，普通零字依然按普通核对。预定静默须无有效。对端解释与协议触发规则待确认。
    completion: 每沿只结清一种预定事件，普通和空各消费一份候选信用。零余额首信用沿须静默，后续空 flit 的扣减用无流入余量对照核对。
  - id: CK-FLIT-QUIET
    requirement: P-FLIT
    stimulus: 先登记并全字段比较已知非零载荷，再用编码 2、valid 为零且无流入构造非复位静默窗，随后以已备信用登记不同新载荷。
    observation: 静默沿前取 reset、io_state_state、io_in_valid、io_out_lcrdv 和 io_in_ready，同沿后读 io_out_flitv，另取原始 io_out_flit[161:0]。
    comparison: 分别判断 flitv 为零及原始总线仍等于输入侧保存的先前载荷。已知值保持是一个 RTL 诊断，消费者无效窗屏蔽仍待独立证据。
    completion: 拒绝静默窗多余有效与隐蔽载荷改写。后续正对照须登记并比较新载荷；未知初值和远端消费不进入保持诊断。
  - id: CK-RESET
    requirement: P-RESET
    stimulus: 分别从空闲和编码 2 下送两份信用、停收后发一笔非零载荷并留一份信用的前史开始。保持编码 2 及无新流入，在两上升沿之间断言 reset 并持有跨沿。另建端口诊断组，等断言稳定后在编码 2 给一个跨上升沿的流入脉冲，在释放前撤去。
    observation: 确认非空前史有实际普通登记及断言前 ready 高。取 reset、编码、lcrdv、ready、flitpend、flitv 的断言前和无时钟稳定后快照。有已知载荷时另取原始 162 位值。诊断组另采持有复位的沿及在编码 2、无新授信的释放后准入与登记窗。
    comparison: 稳定窗期望 ready、flitpend 和 flitv 清零，已有原始值在无时钟沿窗保持。固定准入编码可检出状态屏蔽假清零，释放后探针可检出临时屏蔽。诊断组的复位内流入应被丢弃，释放后仍不可接受；协议是否允许该次驱动待确认。系统时序及同刻四态保持 OPEN。
    completion: 两类前态均须结清无时钟稳定窗和复位持有沿的控制检查。非零前态须与恢复检查的无新授信窗绑定，原始保持只在指定窗口结清。诊断组用有效新请求在释放后证实无交接、无登记。外部旧事务交父级处理。
  - id: CK-RESET-RECOVER
    requirement: P-RESET
    stimulus: 复用有一份信用的复位前史，远离时钟沿释放，保持编码 2、lcrdv 为零，先给一笔与旧载荷不同的新请求。以同前史无第二次复位为可接受对照。复位组完成无新授信窗后才单独送首份新信用。
    observation: 取释放后至首沿的 ready、flitpend、flitv；同时记录首个未复位沿、首信用沿及随后允许沿的沿前握手和沿后登记，有效窗比较 io_out_flit[161:0]。
    comparison: 复位组预期释放无自行登记，无新授信的首个未复位沿只置 flitpend，首信用沿依旧等待，下一允许沿只登记新的接受身份。无第二次复位组在同一准入编码无新授信时可接受，由此区分清余额与临时屏蔽。
    completion: 无新授信窗口和首信用沿均须结清无交接、无有效，后来只结清新身份的普通登记和全字段比较，拒绝 flitpend 或旧载荷被误计。真实取消、系统释放与信用归宿仍 OPEN。
  - id: CK-OPEN-PROTOCOL
    requirement: OPEN-PROTOCOL-01
    stimulus: 协议与接口负责人提供本地版本化字段、状态与信用合同后，以实际 producer 编码和许可构造配对的合法及违规历史。
    observation: 核对上游实际写值和许可、叶端 29 字段及控制、协议要求的接收精度、合法状态轨迹和信用额度。
    comparison: 以独立条款分别裁定字段的语义宽度、地址单位、高位、填充与保留位，以及普通或空 flit、授还资格、额度、并发和生效沿。
    completion: 各约束绑定独立条款、实际驱动和可区分的正反对照。逐个分类未决端口诊断。证据缺失时生产合法性及协议正确性保持 OPEN。
  - id: CK-OPEN-PARENT
    requirement: OPEN-PARENT-01
    stimulus: 父级及对端负责人提供绑定 TXREQ 实例的赋值、切片及采样合同后，按同基线集成约束驱动停顿、普通或空发送及带外部在途事务的复位。
    observation: 追实际消费者的切片、扩展、重拼接和采样使能，监视远端目标接受及身份、响应消费、同步信用和在途终态。
    comparison: 以真实消费者的独立字段精度与允许时限逐身份对账，从生产许可串接叶端登记、目标接受、响应消费和跨复位取消或恢复。
    completion: 每笔系统义务有独立规则、实际观察及明确终态后关闭。缺连线、消费观测或时限时，字段消费精度和端到端完成保持 OPEN。
  - id: CK-OPEN-RESET
    requirement: OPEN-RESET-01
    stimulus: 复位与集成负责人提供系统复位合同，四态设施可用后分开安排上电、两沿间稳定断言、断言与时钟同刻及系统释放。
    observation: 同步记录四态控制、原始载荷、调度相位、父级无效窗屏蔽及首个真实消费者采样沿。
    comparison: 依独立复位条款和实际消费者门控逐窗裁定值与未知性。两沿间局部二值结果只供对照，同刻原始值按独立的调度与四态证据评估。
    completion: 上电、同刻及释放各有相位明确的四态与消费者证据后关闭对应义务，外部在途归宿与信用同步关联父级检查。系统复位和屏蔽目前保持 OPEN。
  - id: CK-OPEN-EXEC
    requirement: OPEN-EXEC-01
    stimulus: 验证侧按已登记原生配方构建当前 RTL，后续分阶段执行真实节点、正反对照及签名全量。
    observation: 收集构建指纹、精确 nodeid、实际种子、各结果状态、必要波形以及功能和原生覆盖。属性编译、综合和形式化各记录实际工件状态。
    comparison: 对照登记选择和签名回执核实各证据的输入、构建和运行绑定，分别复核达到、有效比较、独立判据拒错能力与完成义务。
    completion: 各执行项由本轮实际证据逐项关闭。签核还要求必验范围闭合并达到登记覆盖目标。当前阶段保留 OPEN、Unrun 和实际 FAIL 或 ERROR 的处置要求。
```


## 既有规格记录

以下保留入库前的规格、基线观察及独立依据。旧状态描述属于其原记录，当前本轮交付及未闭环范围以正文和来源清单为准。

### Decoupled2LCredit — Design spec

适用基线：`public-292ba8ef6 / DefaultConfig`。逻辑身份
`l2/decoupled2_l_credit`（`M-34fd83a68963`）。静态行为来自 Master 已验收
的 `task-000056`；独立 CHI 产品合同仍需登记。

#### 职责与上下游

这是 CHI 请求发送的信用适配器。上游给 Decoupled valid 和字段，叶端给 ready；
下游给信用脉冲，叶端登记输出请求或返还信用的空 flit。当前 RTL 在
`LinkMonitor`、`TransmitterLinkMonitor` 和 `SNLinkMonitor` 中均发现
`Decoupled2LCredit_txreq`。共享生成 top 不证明各父级状态切换和对端消费等价。

#### 接口、配置与合法输入

入口是 `io_in_valid/ready` 和 29 个 `io_in_bits_*` 字段；出口是
`io_out_flitpend`、`io_out_flitv` 和 162 位 `io_out_flit`，
输入 `io_out_lcrdv` 为一位信用脉冲。`io_state_state[1:0]` 由集成侧驱动。
叶级的四个已知状态编码可用于结构对照，状态含义、有效转换及信用额度
以待登记的独立协议为准。无下游 ready、发送队列或独立完成反馈。

#### 行为要求、时序与并发

| ID | 当前基线的结构行为 |
|---|---|
| `P-READY` | 旧信用非零且状态为 2 或 3 时 ready 有效。沿前 valid 与 ready 均为 1 才接受；同沿首次收到的信用不能用来接受本沿请求。 |
| `P-POOL` | 非复位沿，状态非 0 且 `lcrdv` 有效时入账一个信用；普通或空 flit 扣一个。同沿收发保持旧余额；状态 0 忽略流入。4 位余额没有饱和或溢出报告；15→0 是单独记录的诊断，不是合法轨迹。 |
| `P-FLIT` | 普通请求在接受沿登记为 162 位载荷并置 flitv；状态 3、有旧信用且入口 valid 为 0 时登记全零空 flit。无发送的沿使 flitv 为 0，已有载荷不因静默改写。空 flit 身份由输入事件区分，不能只看总线是否全零。 |
| `P-RESET` | 高有效异步复位清信用、flitpend 和 flitv。载荷寄存器没有复位分支。首个未复位沿即置 flitpend，该标志不代表已发送。 |

沿前观察入口接受、状态和流入信用，沿后观察已登记的出口。叶端不判定
远端接收、系统 flush、上电 X/Z 或时钟与复位同刻的原始总线值。

#### 依据与待确认问题

- 生成 RTL：`Decoupled2LCredit.sv:46–145`，端口、信用记账和打包均以
  当前锁定 release 为准，SHA-256
  `62208083fbfc90e7c861ad2fc1fe58415276a49ed150031092812d42a6e5c1ba`。
- Chisel 意图：XSCache `a041f0750e8aa2a831298977e3fac3fbdde7c93b`，
  `XSCache/src/main/scala/xscache/chi/LinkLayer.scala:256` 的泛型适配器；
  不把其他通道的字段映射套到当前请求 top。
- 独立协议：当前字段布局、合法状态、授还额度和父级恢复均待签核。
  见[验证规格](../verification/decoupled2_l_credit.md)。

#### 切分与硬件绑定（2026-11-16）

逻辑身份：`l2/decoupled2_l_credit`；生成 top：`Decoupled2LCredit`。

源码位置：`XSCache/src/main/scala/xscache/chi/LinkLayer.scala:256`。

实例样本：`XSTop.linkMonitor_1.Decoupled2LCredit_txreq`。

绑定样本为 `public-e716c7658 / DefaultConfig / 单核 / CHI E.b / OpenLLC`，含 `--fpga-platform --reset-gen`。父实例和源码位置登记在 workspace.json。

当前只确认设计身份、来源与切点；上面的接口、合法域和独立行为合同仍待评审。同名类型、参数复用或父级包含关系均不构成覆盖证据。
