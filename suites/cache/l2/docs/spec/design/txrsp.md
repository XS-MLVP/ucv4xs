# txrsp 设计规格

## public-9b0eeb0a5 增量合同

`DefaultConfig` · `TXRSP` · [来源与回归证据](../../../manifest/txrsp.json)

旧版在四个状态位同时命中时丢失进位。当前规则按队列占用数加有效预约数计算，在 14 与 16 处分别阻塞 MSHR 和 Sink B。固定占用 13 时比较 0、1、2、3、4、3 次命中，四命中要求控制向量 011。反向检查翻转阻塞位。父级是否能同时形成四次命中仍未确认。

## 历史合同与证据范围（task-000009）

以下沿用原任务记录。旧版本、端口、路径、计数及开放问题保留历史含义，当前变化以上文为准。

## 本轮 DUT、基线与工程入口

8801 的验证对象为 `dut:l2/txrsp`（模块 `M-799f65c77553`），生成 RTL top 为 `TXRSP`。本轮 UT 固定使用 `public-292ba8ef6 / DefaultConfig`、XiangShan commit `292ba8ef6aa8095595a480d08030cbfbd1947259`。根目录 `workspace.json` 登记的样本实例为 `XSTop.core_with_l2.l2top.inner_l2cache.slices_0.txrsp`，直接父级为 `Slice`、`Slice_1`、`Slice_2`、`Slice_3`，Chisel 声明位置为 `XSCache/src/main/scala/coupledL2/TXRSP.scala:33`。`ucv.json` 的源工程导出名为 `TxrspDut`。早期设计草稿中的 `public-e716c7658` 仅记录历史切分和绑定观察。

来源仓库 schema 2 入口为 `testbenches/txrsp/env.py` 和 `testbenches/txrsp/tests`。本轮工具盘点及骨架登记 `ut_project/workspace.json` 为 schema 2，DUT 键及 testbench 均为 `txrsp`，bench 为 `.`，环境接入点为 `env/__init__.py`，根 fixture 入口为 `conftest.py`，pytest 选择为 `ut_project/tests`，设计与验证主规格位于 `ut_project/docs/spec/{design,verification}/txrsp.md`。登记路径用于后续接入，来源仓库的 smoke 当前为显式失败占位。依据为[工具输入盘点](../../../manifest/txrsp.json)、[本轮工程登记](../../../manifest/txrsp.json)、[来源工程登记](../../../manifest/txrsp.json)、[导出映射](../../../manifest/txrsp.json)和[基线记录](../../../manifest/txrsp.json)。

[登记构建配方](../../../manifest/txrsp.json)以 `inputs/rtl/TXRSP.sv` 为主文件，另外两份闭包文件为 filelist，未配置 RTL 宏或额外 include 目录，`timing=false`，原生构建并行数 2，构建及测试配置预算均为 1800 秒。运行登记默认种子为 1、单 worker，启用参考模型与原生覆盖。三模块无顶层参数覆盖，捕获实例的队列固定为 16 项 × 62 位，使用 4 位环形指针与 5 位占用量。MSHR 门限为 14 项，SinkB 阻塞由总计数 bit[4] 给出。顶层声明、端口 CSV 与 Markdown 表确认 51 个端口（35 入、16 出）。生成 RTL 标记为 CIRCT firtool-1.149.0。

三文件闭包共 376 物理行。逐文件 SHA-256 与实际读取、工具盘点、启动来源清单及 RTL2Spec 清单一致。

| RTL 文件 | SHA-256 |
| --- | --- |
| `inputs/rtl/TXRSP.sv` | `bfcc4750ad018dbbe820bf330224b6fa602ec79ff19e88dda5c9f5ece54bcae0` |
| `inputs/rtl/Queue16_CHIRSP.sv` | `4bbdd9a32dfac0b1f1788da51c0667f5c5c1c2e2dca222f60ee03c32622c853d` |
| `inputs/rtl/ram_16x62.sv` | `04b60ae5a1bd31d043a60a07fe503af663e719ca7777a7af212438fbef1fd386` |

## 依据范围与历史谱系

- [启动来源记录](../../../manifest/txrsp.json)、[派工说明](../../../manifest/txrsp.json)和[覆盖策略](../../../manifest/txrsp.json)确认本轮对象、来源身份与验收约定。协议编码、父级合法激励、复位处置和消费者行为须由启动时提供且未变化的独立合同确认。补充的独立材料须由操作者纳入启动输入并重启后复核，当前缺项保留 OPEN。
- [RTL2Spec 设计原件](../../../manifest/txrsp.json)及[质量复核](../../../manifest/txrsp.json)是已验收的源码说明。`Generic` 是 RTL2Spec 的文档及捕获标签，`source_baseline` 是捕获源状态摘要，UT 源码配置为上述 `public-292ba8ef6 / DefaultConfig`。文档签名归属 `task-000042`（client `31b97b635305424686673a7be082e2b0`）。[本地验收记录](../../../manifest/txrsp.json)中的签名字段与启动来源记录一致，所列九份工件的 SHA-256 均与本地内容相符。来源工程设计正文和设计原件字节一致。该次验收的语义证明、仿真和 formal 均为 `Unrun`。
- [语义复核](../../../manifest/txrsp.json)、[证据清单](../../../manifest/txrsp.json)、端口表和预处理来源映射用于确定实现事实及其适用版本。选择优先级、门限、字段映射、复位和队列时序由这批 RTL 推导为 `inferred` 候选。现有资料中的历史 Verilator 5.052 叶级探针记录了占用 13 时从三项命中变为四项命中解除阻塞，以及满队列首次出队同沿提交的新 Pipe 标签 17 未进入输出序列。原始运行与真实 Slice 激励均未在本轮核对。旧草稿、历史 Excel 状态和探针结果仅供定位。
- 8800 的 `task-000109`（`l2/txrsp`，client `0e468314dc984199be3f42c7071b6033`）承接了 `task-000042` 的 RTL2Spec，并为本轮 8801 提供历史谱系。当前可读的交接稿 SHA-256 为 `71d5430e27b21eb739332bc7bded3eaf8d0d06b0ae1115b35c73d422a9d3e63b`，第 3、10、13–15 行分别记录基线、TXRSP 查证位置、协议线索及交付约定。旧工作区仍在授权根外（`Path ... is not within the workspace`），旧实现、原始用例、签名回执、原始波形和覆盖原件仍无法读取。交接稿只提供历史索引，旧运行尚无可在本轮核验的原始证据。见[8800 交接稿](../../../manifest/txrsp.json)。
- 交接稿将 XSCache 固定到 `a041f0750e8aa2a831298977e3fac3fbdde7c93b`，并指向 `coupledL2/Slice.scala:81–82` 查证 MainPipe/MSHR 两路输入，以及 `coupledL2/TXRSP.scala:44–80` 查证两种准入阻塞信号、channel 断言与出队观察位置。当前工作区无上述 Scala 原件及完整父级接线可读。需在固定版本核对 writer、reader、断言的实际条件、生成 RTL 是否保留并启用断言，以及出口对端的消费边界。现有叶级闭包可核对 top 端口和子模块连线。见[质量复核第 42–43 行](../../../manifest/txrsp.json)。
- 独立协议查证线索为 Arm AMBA 5 CHI Architecture Specification IHI 0050E.b 附录 A，按 RSP opcode 核对字段适用条件。交接稿记载的本机原件 SHA-256 为 `02c120e91b28b93d115341ed63c3a3fd83b5e4fb30e6ceb8f0f2df7a2b1431a2`。当前盘点只有两份 RTL2Spec 文档，未提供可读、版本固定的独立条款。外部 URL、历史索引和源码行号是查证线索。本层出口握手可用于核对队列交付，实际链路消费、信贷、在途身份和错误语义由适用接口合同与集成证据逐层核实。见[交接稿所列协议原件](https://documentation-service.arm.com/static/6295e03db334256d9ea8ae86)。

## 本层责任与合法输入域

本轮验证切点包含 `TXRSP`、`Queue16_CHIRSP` 和 `ram_16x62`。主观察面为 top 端口。事务单位是一条响应，队列容量单位为条目。历史按测试自有的可区分事务身份记账，边沿前取得同拍全部接口快照。正常叶级基线先建立逻辑空态，复位释放后从合规端口驱动单源、容量内的请求，允许下游背压，并按输出握手消费。字段首先满足端口位宽，CHI 合法值和跨字段关系仍待独立合同。下表的叶级预期来自 RTL2Spec 与对应源码，供后续设计和验证阶段复核。

| 行为族 | 本层条件、结果与观察 | 父级或消费者边界 |
| --- | --- | --- |
| Pipe、MSHR 接受与竞争（`P-PIPE`、`P-MSHR`、`P-SELECT`） | Pipe 无 ready，复位释放且边沿前非满时，Pipe 提交形成一次写入。MSHR 在边沿前有效且 ready 时接受。Pipe valid 优先选负载并压低 MSHR ready。按输入历史、输出字段及握手核对丢失、重复和误接收。 | Slice/MainPipe 负责 Pipe 发出许可及满时保护，MSHR 生产者负责等待期间保持或撤回规则。双 valid 和满时 Pipe 发出在父级合法性确认前只作为叶级端口压力。 |
| 在途状态与阻塞（`P-FLOW`） | 从队列占用与四组状态形成组合总计数。状态 1–2 与 3–4 的命中条件不同，命中数只保留低两位，四命中贡献回到 0。后续同时观察 `mshrRsp_ready` 与两个 block 输出，重点检查 13/14、15/16 及 3→4 命中边界。 | Slice/RequestArb/MainPipe 负责状态编码、时序相关、可达组合及 block 消费。复核报告记载 RequestArb 产出第 1 组、MainPipe 产出第 2–4 组、两个 block 回接 RequestArb，连接及真实流量约束须按当前版本独立复核。 |
| Payload 与消费（`P-PIPE`、`P-MSHR`、`P-QUEUE`） | 在有效输出窗口观察字段，消费需边沿前 `out.valid && out.ready`。候选映射包括 Pipe opcode 从七位裁成低五位、denied 复制成两位 respErr、srcID 未进入队列打包、特定字段补零。观察非空背压下的队首稳定性。 | CHI/项目接口负责人确认编码与必要字段，生成及共享出口负责人确认 srcID 和常量字段的责任，消费者确认无效 payload 的观察规则及 valid 门控。 |
| 跨模块队列与复位（`P-QUEUE`） | 源码表明写入在上升沿发生，RAM 组合读。应检查空队列首次写入无同沿消费、满队列同沿出队不让出当拍入队资格、非空非满同拍读写、指针回卷及有效输出全量对账。高有效异步 reset 清逻辑队列状态，RAM 内容及组合 ready 与写使能另有观察边界。 | 系统 reset 负责人规定生效及释放边界、接受屏蔽、清理和重放，消费者承担跨复位的事务协调。子模块连线有源码证据，跨模块时序仍待独立验证。 |

优先风险为无回执 Pipe 的满时丢响应、四命中截断后的门限变化、队列边沿判定与 RAM 读写顺序、复位期间组合 ready 和 RAM 活动、字段静默裁剪，以及把无效 RAM 数据当作响应。后续用区分性对照和独立输入历史逐条检查，先证明激励的适用范围，再给生产可达场景的系统结论。测试保持端口驱动，占用和回卷由真实事务历史建立。

## 端口、观察点和采样

逐项核对了生成 RTL 声明、端口 CSV、端口 Markdown 表中的名称、方向和位宽。下表的字段位宽以位为单位，输入和输出方向均以 TXRSP 为基准。CSV 中的预处理声明行 168–218 通过来源映射对应闭包中 `TXRSP.sv:3–53`。见 [TXRSP RTL](../../../manifest/txrsp.json)、[端口 CSV](../../../manifest/txrsp.json)、[端口表](../../../manifest/txrsp.json)和[来源映射](../../../manifest/txrsp.json)。

| 端口组 | 方向与数量 | 精确端口或共同前缀下的字段及位宽 | 对端与观察 |
| --- | --- | --- | --- |
| 时钟与复位 | 2 入 | `clock`、`reset` 各 1 | 同一时钟连接到队列与 RAM。队列在时钟上升沿更新，高有效 reset 在上升沿异步清逻辑状态。 |
| Pipe | 11 入 | `io_pipeRsp_valid` 1；`io_pipeRsp_bits_` 下 `denied`、`traceTag` 各 1，`tgtID`、`srcID` 各 11，`txnID`、`dbID` 各 12，`chiOpcode` 7，`resp`、`fwdState` 各 3，`pCrdType` 4 | MainPipe 提交有效响应，叶级没有 Pipe ready。接收需结合沿前容量和后续输出历史核对。 |
| MSHR | 5 入、1 出 | `io_mshrRsp_valid`、`io_mshrRsp_ready` 各 1；`io_mshrRsp_bits_` 下 `tgtID` 11，`txnID` 12，`opcode` 5，`traceTag` 1 | 上游 MSHR 驱动输入，TXRSP 组合给出 ready，正常周期仅在沿前两者均高时记账。 |
| 出口 | 1 入、13 出 | `io_out_ready`、`io_out_valid` 各 1；`io_out_bits_` 下 `qos`、`pCrdType` 各 4，`tgtID` 11，`txnID`、`dbID` 各 12，`opcode` 5，`respErr`、`tagOp` 各 2，`resp`、`fwdState`、`cBusy` 各 3，`traceTag` 1 | 下游驱动 ready。观察全部有效字段，消费取沿前同拍快照。顶层没有 `io_out_bits_srcID`。 |
| 在途状态 | 16 入 | `io_pipeStatusVec_<i>_valid` 1；`io_pipeStatusVec_<i>_bits_` 下 `channel`、`txChannel` 各 3，`mshrTask` 1，其中 `i` 为 1、2、3、4 | 质量复核记录第 1 组由 RequestArb 提供，第 2–4 组由 MainPipe 提供。叶级只检查实际使用的 bit[1] 及门控。 |
| 准入阻塞 | 2 出 | `io_toReqArb_blockMSHRReqEntrance`、`io_toReqArb_blockSinkBReqEntrance` 各 1 | 质量复核记录两路输出回接 RequestArb。叶级可观测组合结果，真正阻止哪笔请求需父级证据。 |

`_queue_io_count`、`_inflightCnt_T_30`、队列内部 `io_enq_ready`、`do_enq`、`do_deq`、指针、空满标志与 RAM 地址、数据和写使能均为闭包内部信号。它们解释实现或辅助定位，顶层检查用输入历史、出口快照和两个 block 推断可观测后果。RAM 的 `R0_clk` 连到 `clock`，`R0_en` 接 1，读数据实际由地址组合选择。写数据在同一 `clock` 的上升沿且写使能有效时采样。见 [Queue16_CHIRSP RTL](../../../manifest/txrsp.json)与 [ram_16x62 RTL](../../../manifest/txrsp.json)。

控制输入变动后先等组合传播稳定。每个正常上升沿前在同一快照中采样 Pipe、MSHR、状态、两路阻塞、出口 valid/ready 和有效 payload，以该快照判定本沿接受与消费。沿后待寄存器、RAM 写入和组合读传播稳定，再观察新队首或空态。有效背压期间也可观察队首稳定性。复位断言另取 reset 上升沿前后快照，区分异步逻辑清空与随后时钟上升沿的 RAM 写入。无效期间的 payload 可能是 RAM 的初值、旧值或复位期间写入值。局部消费以有效握手为界，字段比较以 valid 为门控。

以 `Q` 表示沿前逻辑占用，`H` 表示符合条件的状态组数。固定闭包的组合总数 `T = Q + (H mod 4)`，范围 0–19。下表中的 MSHR ready 取 Pipe valid 为 0 的条件，Pipe valid 为 1 时 MSHR ready 始终为 0，两路 block 仍单独由 `T` 确定。从满队列出队后，新的容量及组合门限只影响沿后观察与后续接受。

| `T` | `io_mshrRsp_ready` | `blockMSHRReqEntrance` | `blockSinkBReqEntrance` |
| --- | --- | --- | --- |
| 0–13 | 1 | 0 | 0 |
| 14–15 | 0 | 1 | 0 |
| 16–19 | 0 | 1 | 1 |

区分占用和组合门限。占用 13 且 Pipe valid 为 0 时，状态命中数 0、1、2、3、4 分别得到 `T` 为 13、14、15、16、13，给出 13/14、15/16 和三项到四项的对照。占用 16 才是物理队列满，`T=16` 也可由非满加状态贡献得到。四项命中和满队列时的 Pipe 或双 valid 发出均可在顶层施压，生产可达性由 `OPEN-PARENT-01` 追踪。非满但门限阻塞 MSHR 时，Pipe 仍由物理容量决定是否写入。

## 开放要求与关闭条件

下列六项沿用[设计原件的签核开放项表](../../../manifest/txrsp.json)与[质量复核的 OPEN 与限制](../../../manifest/txrsp.json)，当前均为 OPEN。

| ID | 影响与关闭证据 |
| --- | --- |
| `OPEN-CHI-01` | 缺独立 CHI 字段合法域、opcode、响应和错误编码及通路语义。由协议/接口负责人提供适用版本合同，逐字段对照真实端口与生产者编码，再以合法样本复核字段预期。 |
| `OPEN-PARENT-01` | 缺 Pipe 满时发出保护、MSHR 等待保持、双 valid 合法性、四组状态同时计数的可达性和两个 block 消费规则。取得当前 Slice 连接及父级接口合同，核对 MainPipe、MSHR、RequestArb 的生产与消费关系，再用集成轨迹或可绑定属性验证这些约束。 |
| `OPEN-GEN-01` | srcID 省略、opcode 裁剪、常量补零及队列字段布局的生成意图待核。由生成及出口接口负责人提供上游生成逻辑和适用的独立字段合同，逐位确认映射及缺失字段的承接。 |
| `OPEN-RESET-01` | 复位期间 ready 与 RAM 活动可能影响接受和在途事务处置。取得系统 reset 合同，确定生效沿、释放、接受屏蔽、清理或重放，对照复位前后可区分的旧、新事务并验证恢复义务。 |
| `OPEN-VALID-01` | 空队列或无效窗口的 payload 随 RAM 内容变化，消费者的合法观察规则待确认。取得消费端合同并验证其遵循 valid，checker 对 payload 断言按 valid 门控，同时检查无效窗口无消费。 |
| `OPEN-QUEUE-01` | `P-QUEUE` 的 RTL2Spec 确定性赋值验证未覆盖两个子模块，源码复核已记录。验证侧以独立事务 FIFO 预期核对空、满、背压、同拍操作、回卷和约定复位，提供与当前构建绑定的带标签写入/消费轨迹，或提供可绑定队列子模块的独立赋值及时序验证证据。 |

## 覆盖目标与退出约定

[覆盖策略](../../../manifest/txrsp.json)规定原生 line ≥ 99%、branch ≥ 99%、toggle ≥ 90%，每个正权重功能 cover group、point 和 cross 的默认目标均为 100%。只有验证合同明确规定该功能条目的其他目标时才采用其指定值。覆盖及缺口按当前签名全量和实际选择器审阅，并记录缺要求、缺场景、缺观察或有依据的不适用及其影响。

输入盘点已确定验证范围。本阶段细化 DUT 功能、物理端口和开放要求。后续硬件验收要求逐项核对合法激励、实际到达、独立 oracle、真实采样与比较、逐事务完成义务和禁止副作用，绑定当前 RTL、构建、实际种子、精确 nodeid、签名运行与覆盖证据。构建、冒烟、功能判定和覆盖分别汇报。约定允许提交如实披露未完成范围的验证报告，同时保留真实 FAIL、ERROR、UNCERTAIN 和 OPEN。必验项缺证或未完成、未处置的设计失败及未达覆盖目标均继续影响硬件验收，按实际范围标记 FAIL 或 INCOMPLETE。本阶段尚无当前 2.3.0 原生构建、用例执行或覆盖判定。

## 检查点共同规则

`叶端事务不变量` 项从实际驱动的输入和已知空态构建参考有序列表。参考列表只保存测试生成的身份、源类型和逐字段预期。身份采用复位批次、源类型及提交序号，驱动时给每个可区分身份分配不同的可见 `txnID` 或 `tgtID/txnID` 组合。同一待发项跨等待沿保留身份，重新提交以及复位后的新项使用可区分标记。RTL 不导出测试身份，出口按可见标记、全字段和次序与参考队首配对。相同逻辑身份在不同历史的等价比较通过配对的输入轨迹完成。

在正常时钟上升沿前同时读取控制和有效输入输出字段。用先于该沿的参考列表判断是否有队首、容量是否允许、源提交是否形成写入，并将预期 MSHR ready 与实际 ready 单独比较；错误 ready 或实际输出不得回填参考预期。输出消费先对账旧队首，再把同沿预计接受的项追加。沿后待 RAM 和控制传播稳定再采下一队首及组合控制。物理指针、计数、地址和 RAM 用于诊断，参考列表及自然数操作序号由端口激励和合同候选规则给出。除复位的专用试验，任何未发出的项、被拒项以及未接受的等待周期都不能产生有效交付。

停止驱动新请求并保持 `out ready=1` 后，若预计有 N 项，计划在接下来的 N 个正常沿逐项对账，再保持至少两个空观测沿以查额外响应。这个界限来自已知测试历史与候选同步队列语义。它限定受控排空检查；父级进展、公平性、链路完成和无界背压由各自的合同证明。组合检查若在两沿间改变 valid，须在下一时钟沿前恢复，除非该沿明确纳入事务历史。复位期正常记账暂停。有效数据检查以 valid 为门控，实际移除以握手为门控。

| 可观察边界 | writer 与 reader | 当前判据与待取得的证据 |
| --- | --- | --- |
| Pipe `chiOpcode[6:5]`、`srcID[10:0]` | TXRSP.sv 86、89–90，Queue16_CHIRSP.sv 136–148，顶层仅有 5 位 opcode 且无 srcID 出口 | CP-TXRSP-PIPE-FIELDS、CP-TXRSP-PACKING 只判可见低位与未传播。CP-TXRSP-OPEN-CHI、CP-TXRSP-OPEN-GEN 需要适用编码和实际下游重构或省略依据。 |
| `respErr[1:0]`、源相关零值与公共常量 | TXRSP.sv 91–97 选择字段，Queue16_CHIRSP.sv 136–162 写入与读出 | 在有效窗口观察所有 12 个字段。按输入历史可独立比较透传字段，常量、裁剪、denied 转换的期望属于固定闭包诊断。 |
| `out valid`、无效 RAM 数据及消费者 | Queue16_CHIRSP.sv 83–87、150–162，ram_16x62.sv 71–90 | CP-TXRSP-INVALID 检查叶端无消费及检查器有效门控，CP-TXRSP-OPEN-VALID 需要真实消费者合同与集成观察。 |
| 组合总数、状态贡献、复位活动 | TXRSP.sv 56–83、112–117，Queue16_CHIRSP.sv 77–102、128–150 | 三位控制 tuple 验证边界后果；复位期间的状态分项及 RAM 地址写入无顶层直接观察。适用域、系统事务终态及必要的内部证据分别见 CP-TXRSP-OPEN-PARENT、CP-TXRSP-OPEN-RESET、CP-TXRSP-RESET-RAM。 |

各方案仍待后续实现和执行。`闭包诊断` 的门限表、选择表和映射表来自 RTL2Spec 与固定 RTL，可用于区分边界实现。可独立比较的顺序、守恒、稳定、无多余响应及有效透传使用输入历史。两类方案的依据等级均沿用对应要求，六项 OPEN 由独立合同、相关层的真实观察或当前签名执行证据关闭。

## 规格复核记录

复核覆盖两份启动文档的 450 个非空物理行。设计原件的 P、CK、COV、附录端口及案例与质量复核的更正逐项交叉对照。功能语义的代表与同行补充引用见[逐行映射](../../../manifest/txrsp.json)。逐项核对行为组的责任指派、要求的来源等级与检查点的可观察结论。当前 8 个行为族索引 19 项 inferred 和六项 OPEN，每项要求各有一个主检查点。

| 行为族 | 复核结果 |
| --- | --- |
| G-TXRSP-PIPE、G-TXRSP-MSHR、G-TXRSP-SELECT | 原件第 53–55、124、142、229–230、488–504 行与质量复核第 15–17 行区分请求、接受、写入和消费。Pipe 无回执，满且同沿消费只释放后续容量。MSHR 等待沿和解除后的接受沿分别采样，保持与撤回的生产义务留给父级。 |
| G-TXRSP-FLOW | 原件第 172–178、237、253、367–368、534 行与质量复核第 19、42–43 行分别支持两组公式、两位累加、两个独立门限及复位控制候选。13/14、15/16 用不同对照，17 至 19 的高区间另以已知满态及状态贡献建立。四命中的生产可达性仍需父级轨迹。 |
| G-TXRSP-PAYLOAD | 原件第 110、126、321–350、476 行与质量复核第 15、35、37 行按字段及源配对。直接观察 12 个有效出口字段，裁剪、错误映射与补零按闭包诊断。srcID 的下游承接及 opcode 高位处理仍需出口合同。 |
| G-TXRSP-DELIVERY、G-TXRSP-STORAGE | 原件第 86、156–160、231–235、247–251、530–533 行与质量复核第 18、40 行分别承接空态无旁路、背压稳定、满时拒绝、同沿旧头新尾、两向回卷与无效窗口。FIFO 判据独立于内部指针及 RAM，跨模块仍待当前签名轨迹。 |
| G-TXRSP-RESET | 原件第 88、130、162–164、236、546–550 行与质量复核第 18、38 行区分异步清空、复位保持期的组合 ready 及同步 RAM 写、释放后的新旧身份。系统接受屏蔽、取消与重放的终态仍需要独立复位合同和集成证据。 |

剩余依据按 `OPEN-CHI-01`、`OPEN-PARENT-01`、`OPEN-GEN-01`、`OPEN-RESET-01`、`OPEN-VALID-01`、`OPEN-QUEUE-01` 各自的关闭条件跟踪。8800 的历史稿提供来源位置，旧运行、用例及独立 CHI 条款等待原件。本复核的范围是规格及检查方案。

## 设计要求

同一份 YAML 记录本层可追溯的候选行为及六项开放要求。`inferred` 描述当前固定闭包的实现语义，`open` 保留待取得的合同或验证证据。当前独立资料不足以标为 `confirmed`。下方行为族双向索引本层要求与待证明的父级责任。组来源为 RTL2Spec 源级描述，各要求单列闭包中的实际依据和观察边界。既有 17 项候选与六项 OPEN 保持稳定 ID。对照空态字段直读和复位期组合输出，增列 `TXRSP-OUT-INVALID` 与 `TXRSP-FLOW-RESET`。前者区分叶端不消费和消费方如何观察，后者区分本层复位时的组合指示和系统接受。宏分支下 RAM 初始内容、物理宏延迟及系统公平性没有本轮可用的独立约定，分别由 `OPEN-QUEUE-01`、`OPEN-VALID-01` 及 `OPEN-PARENT-01` 承接其适用域查证。

```yaml
kind: design
dut: txrsp
behavior_groups:
  - id: G-TXRSP-PIPE
    behavior: Pipe 提交、无回执与独立于 MSHR 门限的容量准入
    source: inputs/rtl2spec/TXRSP_design_document_zh.md#L102-L118
    responsibility: 本层选取有效 Pipe 并在容量允许时入队。Slice/MainPipe 承接发出许可及满时无损保护。
    requirements: [TXRSP-PIPE-ADMIT, TXRSP-QUEUE-FULL, OPEN-PARENT-01]
  - id: G-TXRSP-MSHR
    behavior: MSHR 等待、恢复后握手与同沿落队
    source: inputs/rtl2spec/TXRSP_design_document_zh.md#L120-L134
    responsibility: 本层给出 ready 并在正常握手沿写入。MSHR 生产者承接等待期间的保持、撤回和重送。
    requirements: [TXRSP-MSHR-HANDSHAKE, TXRSP-FLOW-THRESHOLDS, OPEN-PARENT-01]
  - id: G-TXRSP-SELECT
    behavior: 双入口选择、竞争与单次写入边界
    source: inputs/rtl2spec/TXRSP_design_document_zh.md#L136-L150
    responsibility: 本层决定来源优先级并受沿前容量限制。Slice 承接竞争可达性及生产者发出约束。
    requirements: [TXRSP-SELECT-PRIORITY, TXRSP-PIPE-ADMIT, TXRSP-MSHR-HANDSHAKE, TXRSP-QUEUE-FULL, OPEN-PARENT-01]
  - id: G-TXRSP-FLOW
    behavior: 在途状态分组、有限位宽计数和两类请求入口阻塞
    source: inputs/rtl2spec/TXRSP_design_document_zh.md#L168-L182
    responsibility: 本层产生组合 ready 和两路 block。RequestArb 及 MainPipe 承接状态编码与可达性，RequestArb 承接阻塞的实际消费规则。
    requirements: [TXRSP-FLOW-STATUS-12, TXRSP-FLOW-STATUS-34, TXRSP-FLOW-HIT-COUNT, TXRSP-FLOW-THRESHOLDS, TXRSP-FLOW-RESET, OPEN-PARENT-01]
  - id: G-TXRSP-PAYLOAD
    behavior: 源相关字段投影、常量及出口字段边界
    source: inputs/rtl2spec/TXRSP_design_document_zh.md#L104-L134
    responsibility: 本层负责有效项可见的逐字段投影。生成逻辑、共享出口和 CHI 接口负责人承接合法编码、缺失字段与发包构造。
    requirements: [TXRSP-OUT-PIPE-FIELDS, TXRSP-OUT-MSHR-FIELDS, TXRSP-OUT-PACKING, OPEN-GEN-01, OPEN-CHI-01]
  - id: G-TXRSP-DELIVERY
    behavior: 有效队首、背压保持、有效握手与无效窗口
    source: inputs/rtl2spec/TXRSP_design_document_zh.md#L154-L166
    responsibility: 本层保证有效队首及叶端消费条件。出口消费者承接 valid 门控；集成及 CHI 接口承接链路交付、信贷、身份配对与错误语义。
    requirements: [TXRSP-OUT-CONSUME, TXRSP-OUT-INVALID, TXRSP-QUEUE-EMPTY, OPEN-VALID-01, OPEN-CHI-01, OPEN-QUEUE-01]
  - id: G-TXRSP-STORAGE
    behavior: 容量边界、同沿读写、环形回卷与存储时序
    source: inputs/rtl2spec/TXRSP_design_document_zh.md#L152-L166
    responsibility: 本闭包的 Queue16_CHIRSP 和 RAM 实现槽位更新与读写。独立验证侧承接跨模块 FIFO 的证据，父级承接满时发出约束。
    requirements: [TXRSP-QUEUE-EMPTY, TXRSP-QUEUE-FULL, TXRSP-QUEUE-CONCURRENT, TXRSP-QUEUE-WRAP, OPEN-QUEUE-01, OPEN-PARENT-01]
  - id: G-TXRSP-RESET
    behavior: 异步逻辑清空、复位期存储活动及旧新身份恢复
    source: inputs/rtl2spec/TXRSP_design_document_zh.md#L158-L166
    responsibility: 本层负责逻辑空态和复位后新队首。系统复位、生产者和消费者承接接受屏蔽、取消或重放及链路恢复。
    requirements: [TXRSP-RESET-LOGICAL, TXRSP-RESET-RAM, TXRSP-FLOW-RESET, TXRSP-OUT-INVALID, OPEN-RESET-01, OPEN-VALID-01, OPEN-QUEUE-01]
requirements:
  - id: TXRSP-PIPE-ADMIT
    statement: 叶级观察到的规则是复位释放且沿前队列非满时，每个有效 Pipe 提交写入一条响应。MSHR 的门限与两个 block 不直接门控该写入。
    precondition: 从已知逻辑空态以真实事务建立占用。沿前 Pipe valid 为 1 且负载满足位宽。以容量内单源发出作为叶级基线，父级发出许可见 OPEN-PARENT-01。
    observation: 顶层只提供 Pipe valid 与输入字段。按已观察的输入历史与后续有效响应逐身份对账，以不同标签辨别漏写、重复或误接收。内部队列 enq ready 只作定位。
    timing: 用上升沿前的容量与输入快照判定本沿写入。有效持续跨多个沿时逐沿判定。
    source: inputs/rtl/TXRSP.sv#L78-L99
    basis: inferred
    next_action: 结合 Queue16_CHIRSP.sv 第 77–102 行核对叶级写入，取得 MainPipe 发出许可、阻塞与满时保护合同。
  - id: TXRSP-MSHR-HANDSHAKE
    statement: MSHR 在 valid 与 ready 同为 1 的正常沿写入一条响应。ready 为 0 的 valid 不形成 MSHR 写入。
    precondition: reset 已释放，MSHR 提交位宽内字段。正常接受要求 Pipe valid 为 0 且组合总计数小于 14。同一待发身份跨等待沿保持，可作为区分误写及重试的受控样本。生产端保持、撤回和重新发出义务由 OPEN-PARENT-01 承接。
    observation: 顶层的 MSHR valid、ready、字段及之后的有效出口响应。等待周期只记录未接受，按不同身份确认没有误写。
    timing: 组合 ready 先稳定，在上升沿前采样 valid、ready 与字段，本沿只给已接受项记账。
    source: inputs/rtl/TXRSP.sv#L77-L97
    basis: inferred
    next_action: 对照第 114–115 行复核 ready，并从 MSHR 生产端确认等待时的保持和撤回规则。
  - id: TXRSP-SELECT-PRIORITY
    statement: 两路均无效时没有写入请求。双 valid 时选择 Pipe 字段并压低 MSHR ready，容量内仅写 Pipe，满时两路均无写入。
    precondition: reset 已释放，两路字段用可区分身份。双 valid 和满时 Pipe 发出属于叶级压力条件，父级是否允许见 OPEN-PARENT-01。
    observation: 同拍两路 valid、MSHR ready 和后续出口身份序列。若满且同时出队，可见旧队首消费，且竞争提交的身份未混入后续队列。
    timing: Pipe 优先在沿前完成组合选择。写入仍使用沿前容量，沿后的空位只改变后续资格。
    source: inputs/rtl/TXRSP.sv#L77-L97
    basis: inferred
    next_action: 按第 114–115 行及队列满门控复核竞争结果，向 Slice 接口负责人核实两路 valid 是否可同沿发出。
  - id: TXRSP-FLOW-STATUS-12
    statement: 状态组 1、2 各自在 valid 为 1 且所选位为 1 时命中。mshrTask 为 1 时选 txChannel[1]，为 0 时选 channel[1]。
    precondition: 在同一已知占用下控制其他组和 Pipe valid。通道字段为 3 位，任意可驱动组合的生产合法性由父级规则决定。
    observation: 组输入是顶层端口，单组命中和总计数是内部组合量。可从使门限两侧可区分的 ready 和 block 输出观察后果。
    timing: 状态变化后等组合稳定即可取样，状态对总计数的贡献无需寄存一拍。
    source: inputs/rtl/TXRSP.sv#L67-L77
    basis: inferred
    next_action: 从 RequestArb 和 MainPipe 确认第 1、2 组的来源和编码，核实 channel 与 txChannel 不同值的生产可达性。
  - id: TXRSP-FLOW-STATUS-34
    statement: 状态组 3、4 的每组命中要求 valid、txChannel[1] 及 channel[1] 与 mshrTask 的或项均为 1。
    precondition: 在同一已知占用下控制其他组和 Pipe valid，独立区分 valid、txChannel[1] 与或项。父级状态含义待确认。
    observation: 顶层 ready 与两个 block 的门限结果可间接观察条件命中。channel 和 txChannel 的其他位在当前计数公式中未参与。
    timing: 输入和沿后的占用稳定后取组合样本，按沿前快照归属当前接受资格。
    source: inputs/rtl/TXRSP.sv#L56-L66
    basis: inferred
    next_action: 结合 MainPipe 状态历史和固定版本 channel 断言确认第 3、4 组的合法组合。
  - id: TXRSP-FLOW-HIT-COUNT
    statement: 总计数为 5 位队列占用加四组命中数的低两位。零至三项分别贡献 0 至 3，四项全中贡献 0，稳定已知输入下总计数为 0 至 19。
    precondition: reset 已释放，按已接受和已消费历史建立已知占用。四项同时命中只具备叶级施压资格，父级可达性见 OPEN-PARENT-01。
    observation: 占用 13 且 Pipe valid 为 0 时，三项命中使两路 block 均高且 MSHR ready 低，四项命中使两路 block 均低且 ready 高。5 位总计数与占用均未导出。
    timing: 固定占用，连续改变状态输入，等组合稳定分别读取一组 ready 与两个 block，无需消费或写入。
    source: inputs/rtl/TXRSP.sv#L56-L77
    basis: inferred
    next_action: 核实父级是否排除四项同时命中，并取得状态贡献位宽与预留容量的独立设计约束。
  - id: TXRSP-FLOW-THRESHOLDS
    statement: 总计数 0–13 时两路 block 均低，14–15 时仅 blockMSHR 高，16–19 时两路均高。前一区间且 Pipe valid 为 0 才有 MSHR ready。
    precondition: reset 已释放，以真实输入历史建立队列占用，状态已知。分别辨别总计数 13/14、15/16 与物理占用 16。
    observation: 对照顶层 io_mshrRsp_ready、io_toReqArb_blockMSHRReqEntrance 和 io_toReqArb_blockSinkBReqEntrance。MSHR ready 受 Pipe valid 抑制，两路 block 仍由总计数决定。
    timing: 沿前用旧占用判断当前资格，沿后新占用与当前状态重新构成稳定的组合输出。
    source: inputs/rtl/TXRSP.sv#L112-L117
    basis: inferred
    next_action: 取得独立门限约定，在 RequestArb 验证各 block 的消费者及其阻止的请求类型。
  - id: TXRSP-OUT-PIPE-FIELDS
    statement: 已写入的 Pipe 响应保留 tgtID、txnID、dbID、resp、fwdState、pCrdType、traceTag。opcode 取 7 位 chiOpcode 的低 5 位，respErr 的两位均取 denied。
    precondition: 正常沿已接受可区分的 Pipe 负载。所用码点及跨字段关系的 CHI 合法性仍由 OPEN-CHI-01 确认。翻转被裁剪高位只可作为位宽压力对照。
    observation: 在有效输出中核对各物理字段。chiOpcode[6:5] 未传到出口，denied 为 0/1 时可观察的 respErr 分别为 00/11。
    timing: 沿前捕获写入字段。输出有效时观察，消费比较取实际握手沿前快照。
    source: inputs/rtl/TXRSP.sv#L84-L111
    basis: inferred
    next_action: 由生成与协议接口负责人确认 opcode 裁剪和错误编码是否满足适用的 CHI 和消费者合同。
  - id: TXRSP-OUT-MSHR-FIELDS
    statement: 已写入的 MSHR 响应保留 tgtID、txnID、5 位 opcode 和 traceTag，respErr、resp、fwdState、dbID、pCrdType 按当前映射写零。
    precondition: 正常沿发生 MSHR 握手，负载满足端口位宽。适用 opcode 与零值约定见 OPEN-CHI-01 和 OPEN-GEN-01。
    observation: 有效出口的四个传递字段和五个源相关补零字段都可见。比较时从已接受身份区分 MSHR 与 Pipe。
    timing: 沿前捕获接受的 MSHR 字段，消费比较取有效握手沿的沿前快照。
    source: inputs/rtl/TXRSP.sv#L84-L111
    basis: inferred
    next_action: 取得逐 opcode 的独立接口约定，确认 MSHR 生成端及出口补零的适用域。
  - id: TXRSP-OUT-PACKING
    statement: 当前 62 位 RAM 条目固定写零的公共字段是 qos[3:0]、cBusy[2:0] 和 tagOp[1:0]。Pipe 的 11 位 srcID 到达队列入口但未参与打包，顶层没有对应输出。
    precondition: 对照由有效写入形成的队首。srcID 影响探针保持其他字段及接收历史一致，合法 srcID 和出口承接待 OPEN-GEN-01。
    observation: 有效项可在出口比较三个常量字段和其余有效字段。队列 srcID 是内部层连接。该叶级观察只能说明当前打包无 srcID，完整发包所需 srcID 仍无本层观察路径。
    timing: 沿前选中的负载在写入沿形成 RAM 条目。有效窗口才能据该条目的布局判断字段，空态原始 RAM 内容不受补零约束。
    source: inputs/rtl/Queue16_CHIRSP.sv#L128-L162
    basis: inferred
    next_action: 核实 TXRSP.sv 第 86 行的 writer、队列无打包使用及出口下游是否重构该字段，按 OPEN-GEN-01 对照消费者合同。
  - id: TXRSP-OUT-CONSUME
    statement: 非空时输出有效的队首。正常周期只有 valid 与 ready 同高才消费一项，背压期间队首及其全部有效字段保持，恢复时按先入先出的身份顺序消费。
    precondition: 从已知历史建立队首，reset 已释放，下游可维持或释放 ready。无固定最大背压等待时间的独立依据。
    observation: 顶层 out ready、valid 和全部 payload。对未消费有效头检查稳定性，对有效握手从待交付历史删除恰好一个身份。无效窗口只检查无消费。
    timing: 沿前同拍确定当前队首是否消费，沿后状态与组合 RAM 输出稳定后取下一状态。下游持续 ready 时可逐沿推进。
    source: inputs/rtl/Queue16_CHIRSP.sv#L77-L102
    basis: inferred
    next_action: 由出口消费者确认 valid 门控规则，后续用独立身份 FIFO 对账局部消费。链路信贷与传输完成由集成层确认。
  - id: TXRSP-QUEUE-EMPTY
    statement: 空队列不消费。空态即使 ready 为 1，首个有效写入也无同沿直通，沿后才建立可消费队首。
    precondition: reset 已释放且逻辑占用为 0，使用可接受的位宽内响应，下游 ready 可在首写沿为 1。
    observation: 首个写入沿前 out valid 为 0，沿后稳定后才得到携带该身份的有效队首。内部读地址初值或与写地址相同均不构成空态消费。
    timing: RAM 在写入上升沿更新，组合读和 out valid 在沿后稳定。最早在之后的一个有效握手沿消费。
    source: inputs/rtl/Queue16_CHIRSP.sv#L77-L102
    basis: inferred
    next_action: 结合 Queue16_CHIRSP.sv 第 128–150 行及 RAM 第 71–90 行，以独立接受和消费历史核对无旁路边界。
  - id: TXRSP-QUEUE-FULL
    statement: 沿前占用 16 时队列阻止写入。即使同沿消费一个旧头，也只在沿后释放空间。此沿提出的 Pipe 请求没有本地回执且不会写入。
    precondition: 正常周期用端口历史建立 16 项且未消费。满态 Pipe 或双 valid 用作端口压力，生产许可见 OPEN-PARENT-01。
    observation: 对照出队沿前旧头、MSHR ready 及后续输出序列。检查未获准的新身份没有混入，释放容量后的下一笔成功写入可独立识别。
    timing: 同沿出队使用沿前队首，入队仍由沿前 full 判定。沿后占用降为 15，MSHR 仍受总计数门限，Pipe 可在后续非满沿写入。
    source: inputs/rtl/Queue16_CHIRSP.sv#L77-L102
    basis: inferred
    next_action: 复核沿前容量与沿后空位的区分，取得 MainPipe 满时不发或其他无损保障的父级证据。
  - id: TXRSP-QUEUE-CONCURRENT
    statement: 沿前占用在 1 至 15 且同时满足接收与消费条件时，同沿读出旧队首并写入新队尾，占用不变，每方向各发生一项。
    precondition: reset 已释放，已知队首和新负载的身份不同。若选 MSHR，还需它在此沿的握手成立。
    observation: 顶层沿前有效负载属于旧队首，新负载之后按队列顺序出现。读写访问不同内部槽位，后续占用影响通过门限和排空历史观察。
    timing: 消费比较采用沿前组合读值，写入采用同一上升沿捕获的数据。沿后稳定后查看新队首。
    source: inputs/rtl/Queue16_CHIRSP.sv#L77-L102
    basis: inferred
    next_action: 结合第 128–163 行及 RAM 读写，后续用不同身份和独立 FIFO 预期核对同沿读写和占用守恒。
  - id: TXRSP-QUEUE-WRAP
    statement: 16 槽环形队列中成功写入推进写位置，成功消费推进读位置，两个位置各自从 15 回到 0。回卷保持顺序，指针相等时区分空和满。
    precondition: 自已知空态以真实流量分别跨过累计第 16 次接受和消费，保持可区分的在途身份且无复位。
    observation: 通过输出握手顺序、空态 valid 和容量边界间接检查，指针、满标记及 5 位占用仅为内部定位信号。
    timing: 位置仅在相应成功操作的上升沿推进。沿后的读址变化与组合数据稳定后更新下一队首观察。
    source: inputs/rtl/Queue16_CHIRSP.sv#L77-L102
    basis: inferred
    next_action: 按第 163 行复核占用表达式，并以跨两个位置回卷的独立 FIFO 轨迹覆盖 OPEN-QUEUE-01。
  - id: TXRSP-RESET-LOGICAL
    statement: 高有效 reset 异步清除两指针与 maybe_full。逻辑占用归零且输出 valid 清低，释放后新写入才能建立有效队首。
    precondition: 从已知空态或有在途的叶级历史观察。复位期间先保持源 valid 为 0 以隔离逻辑清空，系统取消与重放见 OPEN-RESET-01。
    observation: 顶层 reset、clock、out valid 和释放后的有效身份。内部指针清零是结构事实，旧物理数据仍可能留在 RAM。
    timing: 在两个时钟上升沿之间拉高 reset，待异步寄存器与组合输出稳定后看 valid。释放后以正常写入和消费沿观察恢复。
    source: inputs/rtl/Queue16_CHIRSP.sv#L77-L102
    basis: inferred
    next_action: 向系统复位负责人核实复位断言、释放和已接收事务的终态，再用旧新身份对照检验。
  - id: TXRSP-RESET-RAM
    statement: reset 稳定为高时队列逻辑为空且内部 enq ready 高。顶层 MSHR ready 仍按组合门控，存在写入请求时 RAM 可在时钟上升沿写第 0 槽，逻辑占用仍为 0。
    precondition: 先证明 reset 已稳定且逻辑空。复位中驱动有效输入只用于叶级压力，系统是否屏蔽发出和接受见 OPEN-RESET-01。
    observation: 顶层 out valid 为 0。已知状态下 MSHR ready 随 Pipe valid 的反相。无效 payload 可能随 RAM 内容变化，RAM 写入只能用源码或辅助内部波形定位。
    timing: 将 reset 上升沿的逻辑清空和随后时钟上升沿的 RAM 写入分开观察，复位中的 valid/ready 组合不进入正常事务记账。
    source: inputs/rtl/ram_16x62.sv#L60-L90
    basis: inferred
    next_action: 核对 Queue16_CHIRSP.sv 第 77–102、128–150 行的写使能和地址，再由系统合同确认复位窗口的屏蔽与恢复。
  - id: TXRSP-OUT-INVALID
    statement: 空态及复位清空后，出口 valid 为 0，任意 ready 均不产生队列消费。无效 payload 直接来自 RAM 读数据，字段值和稳定性没有有效响应保证。
    precondition: 已知空态由已完成的排空、初始复位或有在途后的逻辑清空建立。用两种 ready 值和随后有效写入区分无效观察及真实消费。
    observation: 顶层采 out valid 和 ready，payload 只在 valid 为 1 时进入身份比较。检查已消费或复位前的旧标记不再形成消费，并在新有效身份到来时恢复完整字段核对。
    timing: 空态在正常沿前确认无消费。复位异步清空后待组合稳定观察 valid，再追踪释放后首个有效握手。
    source: inputs/rtl/Queue16_CHIRSP.sv#L77-L102
    basis: inferred
    next_action: 对照同文件第 128–162 行核对 RAM 直读和 valid；用独立端口历史检验本层无效窗口，按 OPEN-VALID-01 取得消费者合同。
  - id: TXRSP-FLOW-RESET
    statement: 复位使逻辑占用归零，四组在途状态仍实时参与组合计数。已知二值输入下复位稳定时两路 block 均为 0，MSHR ready 随 Pipe valid 取反。该 ready 不表明系统接受。
    precondition: 高有效 reset 稳定，控制输入已知。复位期间入口有效只用于叶级诊断，系统发出及接受约束见 OPEN-RESET-01。
    observation: 顶层观察 reset、状态、Pipe valid、MSHR ready 和两路 block。计数与复位期 RAM 写使能是内部辅助定位。
    timing: 在两 clock 上升沿之间断言 reset，采沿前占用的阻塞状态，待异步清空与组合输出稳定后取样。保持 reset 时改变输入可立即改变 ready，无须等待时钟。
    source: inputs/rtl/TXRSP.sv#L56-L83
    basis: inferred
    next_action: 结合 TXRSP.sv 第 112–117 行与队列复位核对本层控制输出；取得 RequestArb 和系统复位合同以确认真实使用范围。
  - id: OPEN-CHI-01
    statement: CHI RSP 字段的合法域、opcode、响应和错误编码及通路语义尚缺独立合同。
    precondition: 要把叶级位宽内响应判为适用 CHI 交易，须先确认 RSP opcode、当前配置和字段适用条件。
    observation: 从 MainPipe、MSHR 编码对照有效 io_out_bits 各字段，消费后的链路身份、信贷与错误语义需集成端证据。
    timing: 区分叶级出口握手与后续链路消费，在各自合同的有效事件处取样。
    source: inputs/rtl2spec/TXRSP_document_quality_review.md#L33-L35
    basis: open
    next_action: 协议及接口负责人提供适用的 IHI 0050E.b 版本化条款和本地配置合同作为启动输入，再按 opcode 逐字段核对生产编码、有效样本及链路消费证据。
  - id: OPEN-PARENT-01
    statement: Pipe 满时保护、MSHR 等待期规则、双 valid 和四项同时命中的生产可达性，以及两个 block 的真实消费规则待确认。
    precondition: 需要固定版本的 Slice、MainPipe、MSHR 和 RequestArb 合同、状态编码与真实实例连线。
    observation: 对照产生 valid 和状态的实际条件、顶层 MSHR ready 和 block，以及父级发出、等待和请求阻塞行为。
    timing: 从发出前的许可、同拍准入和有效握手追到下一拍的保持、重试或阻止。
    source: inputs/rtl2spec/TXRSP_document_quality_review.md#L36-L43
    basis: open
    next_action: Slice 及生产者/消费者负责人按交接稿的 Slice.scala 第 81–82 行与 TXRSP.scala 第 44–80 行取回固定版本原件，结合可绑定属性或集成轨迹证明可达性、等待和无损边界。
  - id: OPEN-GEN-01
    statement: srcID 省略、Pipe opcode 裁剪、补零和 62 位布局的生成意图及缺失字段的承接待确认。
    precondition: 固定生成配置，区分两类有效输入及出口消费者的逐字段需求。
    observation: 对照上游 writer、队列打包与出口 reader，检查 srcID 及 opcode 高位是否由集成层补足或被合同排除。
    timing: 比较正确配对的源响应与有效队首，若出口重构字段则在其实际消费事件继续核对。
    source: inputs/rtl2spec/TXRSP_design_document_zh.md#L295-L299
    basis: open
    next_action: 生成逻辑及出口接口负责人提供固定版本生成源和独立字段合同，出具逐位映射及下游字段承接证据。
  - id: OPEN-RESET-01
    statement: 系统在复位窗口的接受屏蔽、已接受事务取消或重放、释放和恢复义务待确认。
    precondition: 有可区分的在途响应且断言 reset，复位窗口内源是否允许活动须由系统规定。
    observation: 顶层 reset、入口 valid/ready、出口 valid/ready 及复位后的有效新旧身份。必要时用队列写使能及 RAM 波形定位副作用。
    timing: 分别对照异步断言、复位保持期间的时钟沿、释放后首个写入和消费沿。
    source: inputs/rtl2spec/TXRSP_document_quality_review.md#L38
    basis: open
    next_action: 系统复位及集成接口负责人提供复位合同，以确认窗口内接受屏蔽和旧事务终态的当前集成轨迹或属性及恢复对照关闭。
  - id: OPEN-VALID-01
    statement: 出口消费者是否遵守 valid 门控及对无效 payload 的合法观察约束待确认。
    precondition: 出口为空或因复位失效，下游 ready 可由适用接口条件决定。
    observation: 顶层无效 payload 可能反映当前 RAM 内容，需在实际消费方证明无效窗口不生成消费或有效记录，规格检查按 valid 门控字段比较。
    timing: 对照无效期及其到有效期的过渡，消费看时钟沿前的 valid 与 ready 同拍快照。
    source: inputs/rtl2spec/TXRSP_document_quality_review.md#L39
    basis: open
    next_action: 出口消费者及验证负责人提供有效性合同、消费门控的属性或集成轨迹，按无效内容可变的对照核对无消费及比较门控。
  - id: OPEN-QUEUE-01
    statement: 现有 RTL2Spec 的赋值校验未给出 Queue16_CHIRSP 与 ram_16x62 的完整跨模块时序证明，独立 FIFO 证据待补。
    precondition: 采用合规事务建立空、满、背压、同沿读写和回卷历史，复位采用已确认条件。叶级压力另标适用域。
    observation: 核对带身份的接受与有效输出序列、禁止副作用及结束时的在途项。在需要区分存储根因时再定位子模块读写。
    timing: 绑定写入沿、消费沿和沿后稳定点，复位断言与 RAM 写入单独定位。
    source: inputs/rtl2spec/TXRSP_document_quality_review.md#L40
    basis: open
    next_action: 队列验证负责人提供独立事务 FIFO 判据和绑定当前构建的签名写入/消费轨迹，或可绑定两个子模块的独立赋值及时序验证证据。
checkpoints:
  - id: CP-TXRSP-PIPE-ADMIT
    requirement: TXRSP-PIPE-ADMIT
    scope: 叶端事务不变量
    stimulus: 用真实写入和出队建立 Q=0、15。另取 Q=15、H=1、两路 block 均高。只提出容量内 Pipe，指定可区分的测试身份，覆盖连续两个非满沿的独立提交。
    observation: 沿前采 Pipe valid 及源字段、MSHR valid、两个 block、out valid/ready。每次有效消费取全量出口快照。Pipe 无回执针脚，内部 enq ready 仅作定位。
    comparison: 由提交历史及沿前容量预测一项写入。独立 FIFO 对账顺序和字段，含两种总数下等容量的对照。变化 block 不能在仍非满时漏掉 Pipe。
    completion: 停源、持续 ready 排空，每个预测身份恰好一次，空态留观察沿，无重复或未提交身份。
  - id: CP-TXRSP-MSHR-HANDSHAKE
    requirement: TXRSP-MSHR-HANDSHAKE
    scope: 叶端事务不变量，双 valid 子样本属于端口诊断
    stimulus: 分别在 Q=14、H=0 的门限等待和在门限允许但 Pipe valid=1 的竞争等待中，持续驱动同一 MSHR 可见标记至少两沿。前者让旧头消费使下沿 Q=13，后者撤去 Pipe 后让待发 MSHR 握手。准备另一次无等待对照。保持是试验前提。可另做撤下 valid 后按同一待发身份重新提交的叶级诊断，空窗内保持 ready 高。
    observation: 每个正常上升沿前同步采 MSHR valid/ready 和 tgtID、txnID、opcode、traceTag、Pipe valid、两个 block 与有效队首。记录沿前受阻和下一沿接受，分开统计等待和接受。
    comparison: 期望 ready 来自参考历史及组合诊断表，实测握手单独核对。等待期间零次写入，即使同沿释放容量。首次有资格的 valid 沿写一项。去掉 MSHR valid 后按 FIFO 及 CP-TXRSP-MSHR-FIELDS 核对。
    completion: 停源并排空。同一待发标记只在接受后的正确位置出现一次，其他已接受项齐全。撤回诊断中，valid=0 的空窗无写入，重新提交一次才新增一项，无等待期重复或自动重放。父级保持、撤回或重试时限仍走 CP-TXRSP-OPEN-PARENT。
  - id: CP-TXRSP-SELECT
    requirement: TXRSP-SELECT-PRIORITY
    scope: 叶端选择诊断，单源历史作为正常对照
    stimulus: 构造 00、01、10、11。01 分开门限允许、阻塞。双 valid 用不同 Pipe/MSHR 标记，分别给非满和满态，满态交叉 out ready=0、1。
    observation: 正常上升沿前采两个 valid、MSHR ready、两源 payload 与整个出口；在排空时用有效消费观察选择的字段。
    comparison: 00 零写，01 依握手，10 依沿前容量，11 压低 MSHR ready 且仅非满才选 Pipe 写入。满时 ready=1 只消费旧头。让 MSHR 后续单独获准，区分有效选择与误吞。
    completion: 逐分支有界排空，检查至多一项写入、无混合字段、无无效或被拒身份，后续允许的 MSHR 恰好一次。
  - id: CP-TXRSP-STATUS-12
    requirement: TXRSP-FLOW-STATUS-12
    scope: 闭包组合诊断
    stimulus: 以 13 个已接受且尚未消费的可区分项建立 Q=13，保持两入口无有效请求。逐个只激活组 1 或 2，使用 channel[1]/txChannel[1]=10、01 交叉 mshrTask=0、1，把 valid 翻为 0。另扰动通道其余位。
    observation: 两 clock 沿之间逐次稳定后采目标组字段、其余组、MSHR ready、blockMSHR 和 blockSinkB。占用与身份来自历史。
    comparison: 预置局部对照表，在 Q=13 时无命中输出 100，命中输出 010。交叉相反的两位可区分选择器的两支，valid 控制与无关位扰动各有成对样本。依据 RTL2Spec 候选真值表。
    completion: 每组所有对照均取样。保持源无提交，之后排空既有身份，无新增项。生产端编码仍缺 CP-TXRSP-OPEN-PARENT 的证据。
  - id: CP-TXRSP-STATUS-34
    requirement: TXRSP-FLOW-STATUS-34
    scope: 闭包组合诊断
    stimulus: 固定 Q=13，两源无请求。对组 3、4 分别覆盖以 valid=1、txChannel[1]=1、channel[1]/mshrTask=10 及 01 命中的两条路径，再令或项为 00，逐一关闭 valid 或 txChannel[1]，扰动其余位。
    observation: 在两沿之间采输入稳定快照与 MSHR ready、两路 block，保持其他组不命中。
    comparison: 候选表中命中输出 010，缺任一必需项时为 100。用仅 mshrTask 满足或项的对照区分误用组 1、2 选择器。
    completion: 各组所有对照有结果，固定窗口零提交。排空时仅有原身份。生产端适用性依赖 CP-TXRSP-OPEN-PARENT。
  - id: CP-TXRSP-HIT-COUNT
    requirement: TXRSP-FLOW-HIT-COUNT
    scope: 闭包组合诊断
    stimulus: 从真实写入建立 Q=13，out ready=0，两入口 valid=0。在两沿之间依次构造 0、1、2、3、4、3 个命中，两次三命中保留同一组合作为回返对照。
    observation: 每个状态组合稳定后同拍采四组输入及三位输出 tuple，顺序为 MSHR ready、blockMSHR、blockSinkB。
    comparison: 候选期望 tuple 序列为 100、010、010、011、100、011。3→4→3 区分低两位累加与全精度、钳位及粘滞输出。此表只用作实现边界诊断。
    completion: 完成全部相位，排空固定的 13 个 UID，无额外响应。四命中生产可达性和独立位宽意图仍 OPEN。
  - id: CP-TXRSP-THRESHOLDS
    requirement: TXRSP-FLOW-THRESHOLDS
    scope: 闭包组合诊断
    stimulus: 以 G-TXRSP-STORAGE 的有效事务历史分别建立 Q=13、14、15、16 且 H=0，补 Q=15、H=1。在 Q=16 时分别给 H=1、2、3，以未变化的队列历史建立 T=17、18、19。正常 MSHR 边界例在 Q=14 消费一条旧头，保留同一个等待身份。
    observation: 分别采状态与 Pipe valid 改变后的稳定三位 tuple。对 14→13 边界采消费沿前、沿后及下一上升沿的 ready 与 out valid/ready。Pipe valid 翻转样本在两沿间还原。
    comparison: T=13、14、15、16 且 Pipe=0 时逐项查表 100、010、010、011。T=17–19 维持 011。Pipe=1 时仅 ready 位可变。用相同 T=16 且 Q=15/16 的 Pipe 事务对照证明组合阻塞与物理准入分离。
    completion: 两条门限分别跨越并见到恢复。等待身份只能在下一合格沿入队。探针窗口无意外写入，实际事务逐笔排空。
  - id: CP-TXRSP-PIPE-FIELDS
    requirement: TXRSP-OUT-PIPE-FIELDS
    scope: 叶端载荷保真及裁剪、错误编码诊断
    stimulus: 容量内单源 Pipe，使用位宽内的非对称字段与独立可见标记。对 denied=0、1 配对，额外配同 chiOpcode[4:0] 而高两位不同的诊断，以及低位不同的阳性对照。
    observation: 沿前捕获所预测接受项的 Pipe 字段，out valid=1 时采 io_out_bits 全向量，沿前握手时绑定比较序号。
    comparison: 输入值直接比较 tgtID、txnID、dbID、resp、fwdState、pCrdType、traceTag。opcode 低 5 位和 respErr=00/11 是 RTL2Spec 局部诊断期望。核对 CP-TXRSP-PACKING 的三个公共常量。
    completion: 每一项有效输出及握手均对账。高位变动配对无可见变化，低位阳性有变化，非目标字段无串扰，无遗漏和重复。合法 opcode 与错误语义留给 CP-TXRSP-OPEN-CHI。
  - id: CP-TXRSP-MSHR-FIELDS
    requirement: TXRSP-OUT-MSHR-FIELDS
    scope: 叶端载荷保真及补零诊断
    stimulus: 真实握手接受 MSHR，前置和交错写入带非零 respErr、resp、fwdState、dbID、pCrdType 的 Pipe。让一笔 MSHR 在读写走过一轮后占用先前非零项的槽位。
    observation: MSHR 握手沿前采 tgtID、txnID、opcode、traceTag。有效出口逐字段观察，在握手沿前按参考 UID 对账。
    comparison: 4 个传递字段比输入。respErr、resp、fwdState、dbID、pCrdType 比零，另检查 qos、cBusy、tagOp。非零 Pipe 对照区分残留值泄漏。常量的协议适用性由 OPEN 跟踪。
    completion: 每个握手接收恰好对应一次消费，排空时无残留、串源或重复，全部有效窗口完整比较。
  - id: CP-TXRSP-PACKING
    requirement: TXRSP-OUT-PACKING
    scope: 闭包字段布局诊断
    stimulus: 两次建立同样历史，固定所有可见字段与时序，只改变 Pipe srcID。另改变可见字段的单一位作正对照；对两源负载用独立模式及相邻字段位变化。
    observation: 有效输出采 12 个字段。比较沿绑定各历史中的对应 UID。srcID 的 writer 是 TXRSP.sv 第 86 行，RAM 打包在 Queue16_CHIRSP.sv 第 136–148 行，顶层无 srcID reader。
    comparison: qos[3:0]、cBusy[2:0]、tagOp[1:0] 比零。仅变 srcID 的两轨迹有效向量相同，阳性对照只在目标可见位变化。按字段分别比较，可区分布局移位或相邻域串扰。
    completion: 对照均完整消费，零值仅检查有效项，无无效期常量断言。取得真实发包方重构或省略证据前保留 CP-TXRSP-OPEN-GEN。
  - id: CP-TXRSP-CONSUME
    requirement: TXRSP-OUT-CONSUME
    scope: 叶端事务不变量
    stimulus: 以容量内两类单源请求建立带可见差异的队列。对非空队首保持 ready=0 多沿，期间追加可区分项，随后停止生产并持续 ready。
    observation: 沿前同步采 out valid/ready、12 个 io_out_bits 字段；对背压窗口逐沿检查 valid 和 payload。沿后看下一稳定队首。
    comparison: 用仅由输入历史构建的有序列表，背压时队首与所有字段不变且无消费。ready 恢复首沿比较并移除旧头，后续按序。
    completion: 排空后的观察沿 valid=0、无握手、在途为零。有效握手失序、额外消费、幽灵头或未结清义务均报差异。
  - id: CP-TXRSP-EMPTY
    requirement: TXRSP-QUEUE-EMPTY
    scope: 叶端事务不变量
    stimulus: 复位后空态及自然排空后空态各做 ready=0/1 对照。令 ready=1，在没有旧项时提交第一个有标记的容量内请求。
    observation: 采首写上升沿前的 out valid/ready、源身份，沿后稳定的 valid 与 payload，及下一个消费沿前快照。
    comparison: 沿前无头，当前消费数为零。沿后新头匹配输入，下一沿可首消费；并与已非空、有旧头的 CP-TXRSP-CONCURRENT 区分。
    completion: 首项一次且仅在之后的沿消费，随后空态无额外项，空态 payload 不比较。
  - id: CP-TXRSP-FULL
    requirement: TXRSP-QUEUE-FULL
    scope: 满容量不变量及满时发出诊断
    stimulus: 以 Pipe 单源、out ready=0 连续建立 16 个不同身份。满时先 ready=0 提交拒绝标记 A，再 ready=1 与旧头消费同沿提交拒绝标记 B。沿后占用为 15，下一沿用 C 作可接受对照。
    observation: 各沿前采 Pipe valid 和可见标记、MSHR ready、两个 block、out valid/ready 与旧头全部字段；依赖真实出队顺序观察拒绝后果。
    comparison: A、B 均不改变接受历史，第二沿只有旧头消费，C 在下一沿追加。对比 Q=15 同沿正常入出队。DUT 无 Pipe 回执，不从 block 值推导确认。
    completion: 有界排空逐身份比较原 16 项和 C，A/B 均不得出现，旧头不得重复。满时刺激生产合法性留给 CP-TXRSP-OPEN-PARENT。
  - id: CP-TXRSP-CONCURRENT
    requirement: TXRSP-QUEUE-CONCURRENT
    scope: 叶端事务不变量
    stimulus: Q=1 与 Q=15 分别用真实单源写入建立前态。Pipe 新标记与 out ready 同沿，另在 Q 小于 14 且 H=0 的合格历史用 MSHR 重复。
    observation: 在正常上升沿前同步记录旧头及其全部有效字段、ready/valid、两源身份；取沿后新头，保留消费和接受两个事件。
    comparison: 参考列表先移除并比较旧头，再加新尾。Q 守恒。Q=1 时新尾沿后立即成为队首，Q=15 时仍需经过其余旧头。内部槽地址只辅助根因。
    completion: 消费及写入各计 1，随后按序排空。无新尾在写入沿直通、旧头被覆盖、占用漂移或多消费。
  - id: CP-TXRSP-WRAP
    requirement: TXRSP-QUEUE-WRAP
    scope: 叶端事务不变量
    stimulus: 从已知空态建立 Q=1 和 Q=15 带长串同沿入出队的历史。分别记录读写累计第 15、16、17 次以及后续第二次回卷；插入单侧操作打破两个边界的同拍重合。
    observation: 每个上升沿前按全端口快照记录接受、消费序数和有效字段。尾端排空看 valid，另填至 16 观察相等指针下的非空表现。
    comparison: 用有序列表及自然数计数，按可见标签逐笔对比，不使用 RTL 指针计算答案。读写回卷通过跨界完整序列直接检验，物理槽只能间接定位。
    completion: 跨过两类回卷的至少两轮并排空，区分空与满、无覆盖未读内容、无重复、缺失或错序。
  - id: CP-TXRSP-RESET-LOGICAL
    requirement: TXRSP-RESET-LOGICAL
    scope: 叶端复位行为检查，跨系统处置待合同
    stimulus: 空态和挂有未消费旧标签时各在两 clock 上升沿之间拉高 reset，源 valid=0；持高跨一沿，释放后以新 epoch 和新线可见标记写入。另保留相同历史无复位的旧项可读作阳性。
    observation: 采 reset 上升前、稳定后且下个 clock 上升沿前的 out valid，区分异步与同步清除。释放前后采有效握手和新首项字段。
    comparison: 叶端参考历史在异步窗口单独冻结旧项，释放后重新开始。旧、新可见标签均独立，旧项不再有效交付。无复位对照应交付旧项。
    completion: 新身份有界排空恰好一次，复位窗口无正常消费，旧项无回流。系统终态及重放依赖 CP-TXRSP-OPEN-RESET。
  - id: CP-TXRSP-RESET-RAM
    requirement: TXRSP-RESET-RAM
    scope: 闭包内部诊断
    stimulus: 先稳定高 reset 并确认逻辑空态。分别以无请求和仅 Pipe 请求跨 clock 上升沿，另以相同历史只变源 payload。复位期尝试写入的标签与复位前第 0 槽及释放后新标签均不同。释放前撤销源，随后独立写入新标签。
    observation: 沿前顶层看 reset、源 valid、MSHR ready 与 out valid；有可用原生内部信号时采 W0_en、W0_addr、W0_data 和沿后第 0 槽读结果。顶层无效 payload 仅为线索。
    comparison: 同一时钟上升沿按候选映射，关闭请求无写，开启时可写地址 0，out valid 仍为 0。无内部观察时只检查叶端可见控制及恢复，将直接 RAM 写证据保留为依赖。
    completion: 复位期间无正常账项，释放后只消费有效的新标签。区分异步清空与同步写入，勿用旧槽内容判断清零或系统接受。
  - id: CP-TXRSP-INVALID
    requirement: TXRSP-OUT-INVALID
    scope: 叶端事务不变量
    stimulus: 由初始复位、自然排空和有在途复位建立空态，各保持 ready 低、高两种状态，随后提交可见不同的新响应。采用不同旧内容或复位期写诊断制造可观察无效负载差异。
    observation: 沿前 out valid/ready 与上下文；不以无效字段作为结果。进入 valid 窗口后采完整字段与接受身份。
    comparison: 空态 valid=0 且无叶端消费，比较器只给真实有效窗口计入比较。内容稳定或变化均容许，新有效响应独立逐字段核对。
    completion: 多个无效沿消费计数保持零，重新有效后新项一次，已消费或已清空旧标记不出现。真实消费者门控留给 CP-TXRSP-OPEN-VALID。
  - id: CP-TXRSP-FLOW-RESET
    requirement: TXRSP-FLOW-RESET
    scope: 闭包组合诊断
    stimulus: 真实填至 Q=16、H=0，使两个 block 高。在两 clock 沿间异步断言，稳定后只在沿间拨动 Pipe valid 与四组状态；如需跨沿保持，分别记录无输入和诊断输入。
    observation: 采 reset 前、断言后无 clock 边沿的稳定点、保持窗口。观察 Pipe valid、四组普通控制及 ready/blockMSHR/blockSinkB。
    comparison: 由异步空历史和贡献上界得到两个 block 均低。Pipe valid=0/1 时三位 tuple 为 100/000，区别错误的复位全零门控或延迟阻塞。复位期间不从 pin 计算接受。
    completion: 观测两种 ready 情况，下一 epoch 从空态恢复，排空后仅有新项。内部计数仅可定位，状态本身复位期贡献的数值未导出。
  - id: CP-TXRSP-OPEN-CHI
    requirement: OPEN-CHI-01
    scope: 待独立合同及集成证据
    stimulus: 协议及接口负责人提供启动时固定的 IHI 0050E.b 适用条款、本地配置和 opcode 到源侧编码的关系，构造合法与禁用字段对照。
    observation: 真实源发出、叶端写入/消费沿及下游链路实际完成事件。查适用 opcode、tgtID/txnID、srcID、dbID、resp、respErr、信贷和响应配对。
    comparison: 按逐 opcode 的独立条款对比字段及信贷变化，按集成身份匹配叶端响应到实际链路。出口缺失字段须有下游重构或不适用依据。
    completion: 逐交易有正确的目标、匹配和终态，无额外响应、信贷误用或错误编码。所需协议原件和集成证据待提供。
  - id: CP-TXRSP-OPEN-PARENT
    requirement: OPEN-PARENT-01
    scope: 待父级合同、固定连线和可绑定证据
    stimulus: 核回 Slice.scala 81–82、TXRSP.scala 44–80、实际 MainPipe/MSHR/RequestArb 连线及断言是否启用。为满时 Pipe、两路 valid、等待行为、四命中和两个 block 单列允许或禁止路径。
    observation: 父级发出许可、当拍 valid/ready/状态、上游后续保持、撤回或重发，以及两个 block 导致的实际 RequestArb 接受事件。
    comparison: 按父级独立合同区分叶级压力与实际可达。用同一父级身份核对等待到再次获准、无回执 Pipe 的无损保障，以及被阻塞的真实请求类别。
    completion: 每笔请求有明确终态或有依据地证明不可达，无静默丢失、重复和误阻塞。8800 交接稿列出的旧用例及运行待取回原件，用于查证来源。当前结论须绑定本轮构建的集成证据。
  - id: CP-TXRSP-OPEN-GEN
    requirement: OPEN-GEN-01
    scope: 待生成源码及下游合同
    stimulus: 取得固定配置下源侧字段定义、生成变换和共享出口实际消费约定；按两个源和适用 opcode 选取输入。
    observation: 追踪源写者、叶端有效字段和下游重构事件，覆盖 srcID 11 位、chiOpcode 7→5、respErr 与补零常量。
    comparison: 逐位核对实际 reader/writer 与独立字段合同。按同一身份查缺失位是否由消费者按规则补足。
    completion: 所需字段在适用消费点均满足或有独立排除依据，无静默截断、零填充误义或相邻域串扰。
  - id: CP-TXRSP-OPEN-RESET
    requirement: OPEN-RESET-01
    scope: 待系统复位合同及集成证据
    stimulus: 取得生效和释放协议、屏蔽与取消/重放规则，覆盖有在途和窗口入口活动、新旧身份的对照。
    observation: 采复位断言、保持中 clock 沿、释放和真实接受/交付事件，以 epoch 及父级身份追踪。
    comparison: 按系统合同逐项核对允许活动、取消或重放、恢复，区分 reset 时的组合 ready 和真实系统接受。
    completion: 每一笔旧项的合同终态可追溯，新项正确完成，无幽灵响应、双重交付或错误接收。
  - id: CP-TXRSP-OPEN-VALID
    requirement: OPEN-VALID-01
    scope: 待出口消费者合同与集成证据
    stimulus: 取得消费者对无效负载和 ready 的独立限定，在不同 RAM 旧内容下制造无效窗口及后续有效新交易。
    observation: 对齐叶端 out valid/ready 与消费者真正接收、提交和可见副作用的事件。
    comparison: 独立消费者规则给出有效门控，按身份核对有效交易；记录无效期间具体禁止的状态变化。
    completion: 不同无效内容均无非法消费记录或副作用，随后合法项有界完成，实际消费方仍待证据。
  - id: CP-TXRSP-OPEN-QUEUE
    requirement: OPEN-QUEUE-01
    scope: 待当前构建的签名执行或独立属性证据
    stimulus: 按 CP-TXRSP-EMPTY、CP-TXRSP-FULL、CP-TXRSP-CONCURRENT、CP-TXRSP-WRAP、CP-TXRSP-CONSUME、CP-TXRSP-RESET-LOGICAL 构造历史，父级未知的样本单列诊断。
    observation: 绑定真实构建、选择、种子及精确节点的沿前接受/消费与沿后稳定结果。子模块内部用于写入或槽位归因。
    comparison: 用输入来源的意图与抽象 FIFO 审核同沿处理、回卷边界和字段稳定；替代证据需涵盖 Queue16_CHIRSP 与 RAM 的接口时序。
    completion: 覆盖全部适用历史，终态逐身份对账，检查无非法写入、旧项回流和超界。保留当前未提供的执行证据缺口。
```
