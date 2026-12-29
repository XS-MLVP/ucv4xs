# Directory 设计规格

## public-9b0eeb0a5 增量合同

`DefaultConfig` · `Directory` · [来源与回归证据](../../../manifest/directory.json)

标签 ECC 生成和校验的组合表达式重排。保留元数据隔离、并发回填和占用回放，增加零、最高位、全一及交替位标签的写后命中检查。干净读回不能证明所有多位错误均可检测，父级证据不足的用例仍按 UNCERTAIN 记录。

## 历史合同与证据范围（task-000013）

以下沿用原任务记录。旧版本、端口、路径、计数及开放问题保留历史含义，当前变化以上文为准。

## 验证对象与固定基线

本规格适用于 CoupledL2 的 `dut:l2/directory`（`M-1318d7bf94fa`），基线为 `public-292ba8ef6 / DefaultConfig`，XiangShan 提交为 `292ba8ef6aa8095595a480d08030cbfbd1947259`。原工程登记的 RTL top 为 `Directory`，预期 Python 导出名为 `DirectoryDut`，源码声明为 `XSCache/src/main/scala/coupledL2/Directory.scala:133`。同基线登记的实例样本为 `XSTop.core_with_l2.l2top.inner_l2cache.slices_0.directory`，直接父模块是 `Slice`，实例名为 `directory`。本次的静态绑定依据为原工程登记和已验收的上下文。早期 `public-e716c7658` 样本仅用于历史定位，`Generic` 是 RTL2Spec 的采集标签。LLC `Directory_4`、其他配置、其他 slice 的集成以及完整 L2 的一致性与前进性均需各自的证据。[当前派工](../../../manifest/directory.json) · [基线](../../../manifest/directory.json) · [原工程绑定](../../../manifest/directory.json) · [top 与导出名](../../../manifest/directory.json)

该实例有 1024 个 set、8 个 way，`set[0]` 选两个 bank，`set[9:1]` 选每 bank 的 512 行。tag 为 30 位，存储码字为 37 位，metadata 为每 way 16 位，替换值为每 way 2 位，origin 为每 way 1 位。叶端占用输入为 16 路 MSHR 信息。RTL 内部包含 tag、meta、替换值和 origin 四组本地数组及 `L2Directory` MBIST 分发模块，共 10 个 SRAM 模型实例。顶层声明含 734 个输入、55 个输出，无顶层参数覆盖。位宽定义了端口能表示的值域，编码与时序是否合法仍由协议和上游产生条件决定。[顶层 RTL](../../../manifest/directory.json) · [精确端口表](../../../manifest/directory.json) · [采集清单](../../../manifest/directory.json)

## 输入、构建与工程入口

- 输入模式为 `provided`。已对照来源清单、工具盘点和实际文件核对 18 个 RTL 文件（共 6,192 物理行）的 SHA-256。顶层 `Directory.sv` 的 SHA-256 为 `15a3e83ca95aadf06db8ed172b0aabe125b7f8aab0ad36b6aabaf0983d0f41e7`。原生配方以该文件为源，显式列出其余 17 个依赖（MBIST、SRAM 拆分层、存储模板、包装及数组模型）。配方使用 `jobs: 2`、`timing: false`、1800 秒构建预算，宏与 include 目录均为空。后续按原配方执行 `BuildToffeeDUT()`，由当前构建回执和 wrapper 核对实际导出与包身份。[输入来源](../../../manifest/directory.json) · [输入盘点](../../../manifest/directory.json) · [原生配方](../../../manifest/directory.json)
- 已验收的 RTL2Spec 主文档、质量复核、语义复核及采集证据的字节与随附 `validation.json` 登记相符，随附签名字段与启动来源清单一致。补充设计文档的哈希也与启动清单一致。验收覆盖文档及静态证据，原收据中的语义证明、仿真和 formal 均为 `Unrun`。随附质量复核和补充文档记录了同基线父级连线的静态观察，引用的父级原件 `operator_inputs/directory-parent-retry-binding-20261208.md` 和父级源码未随本次输入提供。[文档验收回执](../../../manifest/directory.json) · [验收范围说明](../../../manifest/directory.json) · [质量复核](../../../manifest/directory.json) · [补充设计文档](../../../manifest/directory.json)
- `ut_project/workspace.json` 是本轮托管的 schema2 登记，DUT 与 testbench 键均为 `directory`，验证入口为 `ut_project/tests`，唯一 fixture 注册点为 `ut_project/conftest.py`。两份规格分别位于 `docs/spec/design/directory.md` 与 `docs/spec/verification/directory.md`。原工程登记中的 `testbenches/directory/env.py` 和 legacy smoke 属于仓库上下文。托管工程在 6.2 需要的环境文件为 **`ut_project/env/__init__.py`**，应随 `ut_project/conftest.py` 纳入同一派工，供 fixture 调用真实的可复用 native reset/idle helper。托管登记、测试入口和现有源文件已保留。[托管工程登记](../../../manifest/directory.json) · [测试配置](../../../manifest/directory.json) · [原工程登记](../../../manifest/directory.json) · [历史接入说明](../../../manifest/directory.json)


## 追加的同基线生产者样本

2026-12-22 操作者交付两份只读证据。两包均对应 `public-292ba8ef6 / DefaultConfig`、XSCache `a041f0750e8aa2a831298977e3fac3fbdde7c93b`、076 L2Top `build-20261207T071716Z-490650fe` 和 seed 1。逐项重算两份清单的 39 个对象，含三份原始 FST。`SHA256SUMS` 自身摘要依次为 `949cdbc4297b1e2ec29f1148d8b0851844cbf5943fffa724553b397bbf19bf5e`、`b4ce1a98243bb72601facb6da7f891cd4cd4ddaaa7ddd30bb7425d095732e8e7`。三份 FST 的 SHA-256 按 cross、data0、data1 顺序为 `4660f69552c53bfefd617252d5e49f0e7bc9e458d297777121f04a7661965d5d`、`489993eff60671b8d6ba4a5bbc6358b4ee9765ac9a735ab7d6e7fbcf64460ab5`、`7db80c5fc2cb565471437dadaa834a9448610c2d7d2532833ab727467a2671ed`。两包的受验 Directory 均等于启动输入摘要；父包 `originals.sha256` 与该包清单的十个原件条目一致。dataErr 包以它的 `SHA256SUMS` 为原件清单。受管 WaveInfo 只读当前任务签名归档，外部 FST 的逐沿观察引用操作者对这些确切字节的审计及随附读数。追加样本限定生产者可达条件，启动验收及要求状态沿用原记录。[跨 bank 审阅](../../../manifest/directory.json) · [跨 bank 哈希](../../../manifest/directory.json) · [dataErr 审阅](../../../manifest/directory.json) · [dataErr 哈希](../../../manifest/directory.json)

- RequestArb 提供普通读，MainPipe 提供 meta/tag 写。生成的 L2 绑定为 `Slice.sv:7100` 的 `MainPipe_1`，父包无后缀同名模块属于 DCache。父级按沿 `n` 前最后稳定值采样，时间界标 `2*n+1`。1136/1149 依次接受读 set13/12，且对 set12/13 提交单 way0 meta 写。写方 C Release TtoN 先于同拍窗口两沿接受，元数据由 state=2、clients=1、accessed=1 转为 state=3、clients=0、accessed=1，其他字段全零。源端既有无 tag 写证据，也有 1149/1161 的目标再次接受和完整读回。末次 1404 缺目标后继读回。A AcquireBlock 为 tag 8256、channel 1、opcode 6、reqSource 2；C Release 为 channel 4、opcode 6、reqSource 0。普通路径取 wayMask 255、refill=0、cmoAll=0。[RequestArb](../../../manifest/directory.json) · [Slice](../../../manifest/directory.json) · [写生产者](../../../manifest/directory.json) · [沿号账](../../../manifest/directory.json) · [审计读法](../../../manifest/directory.json)
- ReleaseData 对照限定 set12、tag 8256、way1，邻项 tag 8257、way0。DCache 有数据且无 tag 错时，延迟的数据错误可经 WritebackQueue 置 C corrupt。SinkC 对 ReleaseData 形成 corrupt，denied 保持零。MainPipe 的非 MSHR C 路径保留 accessed，撤销 T 所有权，按带数据写置 dirty，再从该 C 的 corrupt 传到 dataErr。两次父级运行的 221 个非时钟端口在每个采样沿仅有 C corrupt 一项不同，有效沿是 1132、1133。1137 同一个单 way 写应形成 dirty=1、state=3、clients=0、accessed=1、dataErr 为该组位的完整更新，其他字段零；1143/1160 分别核目标与邻项响应。生产核未作 SRAM 故障注入；错误绝对分类、tagErr、NDERR、snoop/CMO 或系统错误处置仍需可靠性及消费方的独立证据。[DCache writeback](../../../manifest/directory.json) · [WritebackQueue](../../../manifest/directory.json) · [SinkC](../../../manifest/directory.json) · [L2 写生产者](../../../manifest/directory.json) · [全输入比较](../../../manifest/directory.json) · [逐沿审计](../../../manifest/directory.json)

- 冷回填写入样本移交自 076 的真实外端 reverse 场景，受管全量 order 187 登记 seed 1 和 L2Top 原生构建 `33fbf80674953a80ac3ac0a45888bc727c2799fa7c8f1ee74037807cdd68e787`。reverse 节点的 cases 记录绑定 `dut-51.fst`，声明种子字段为空，receipt 请求种子为 1。两份 history.json 摘要均为 `5e98eaeb7c31fbc3b0283bd0a19491654a4269e2b77212abfb3c95628e54f276`。父级从外端 0x811fffc0 起逐 64 字节反向访问 384 行。Slice0 的第 4j+3 笔产生 set1023−j 和 tag8263；(j=0..95)。按传入的高五位等于低五位、两者之和为 31、其余三个区域独立计算 PSEL 增、减、保持。候选仅限冷行、唯一 MSHR0、无阻塞或目录命中。沿 n+2 前父级读到的响应对应叶端 E1 后稳定值，MainPipe 在 n+2 沿驱动实际配对写；n+9 C Release 查询，n+11 沿前读回。先按实际 MainPipe 输出取得这份写输入，再用独立写账判断 013 回读。其余候选值、饱和和 OPEN-001 至 OPEN-006 均继续按原退出约定。 [187 回执与采样说明](../../../manifest/directory.json) · [187 原件摘要](../../../manifest/directory.json) · [185 源码和原时序说明](../../../manifest/directory.json)

## DUT 责任与生产侧输入域

在本切点，Directory 消费 RequestArb 的目录读和替换请求、MainPipe 路径的 tag/meta 写意图、MSHR 维护的占用信息，以及父级复位和 MBIST 控制。叶端负责查表和写回、输出普通查询结果和替换候选或 retry、维护本地替换历史，并把 MBIST 命令交给本地阵列。父级负责请求资格和撤回、响应消费、有效任务的 hint 取消、按 MSHR 身份调度和重发。数据阵列、完整 refill、Grant 和系统级错误上报由上层承接。以下准入条件用于限制首批场景，具体协议空白保留在 OPEN 项。[RTL2Spec 功能和父级绑定](../../../manifest/directory.json) · [补充设计文档](../../../manifest/directory.json)

| 行为范围 | 输入前提与叶端观察 | 父级责任与主要风险 |
| --- | --- | --- |
| 复位与清扫（P-RESET） | 常规功能刺激使用稳定功能模式和复位后静默窗口。用已知写入历史建立目标 tag/meta 状态，另外观察局部有效位失效及替换值、origin 清扫。 | 父级负责静默和重新准入。顶层 ready 的结构观察只能用来判读入口，清扫完成、首末行真写和 tag/meta 保留须另取证。 |
| 读入口与阵列争用（P-INGRESS、P-ARRAY） | E0 的 valid/ready 同时成立记录接受。分别观察同 bank 写冲突、跨 bank 访问和目标阵列实际读写。 | RequestArb 为正常读和已暂存 replacement 提供各自准入。背压期间保持或撤回的规范仍待签认。零掩码写意图仍可能影响入口，hold、清扫和 MBIST 也会影响真实访问。 |
| 查表、更新与 CMO（P-LOOKUP、P-WRITE、P-CMO） | 基础对照选初始化过的 set/way、已知 tag 和 metadata、单个目标 way 与唯一有效匹配。对照所选项和未选项读回，单独比较普通命中、CMO 指定 way 的结果和原始命中侧带。 | 上游需给出有效 state、请求编码、读/写掩码、写顺序和 CMO 适用域。重复 tag、全零或多位掩码及任意编码目前只能按待确认域或端口压力处理。普通 miss 的 way/tag/meta 与无独立 valid 的侧带需按消费合同取样。 |
| 响应、占用与替换（P-RESP、P-OCC、P-REPLACE） | 用已知前态、可区分的事务身份和 MSHR 历史，记录 E0 接受、E0 后 s2 快转和 E1 后 s3 响应。分别检查普通 valid、替换 valid、`mshrId` 与 `validHold`，并观察候选及替换写回后果。 | 父级另核对有效 s2 任务的 hint 取消、s3 MSHR 路由、匹配 retry 的调度更新及容量变化后的真实重发握手与掩码。全忙样本只计 retry，victim 和 Grant 完成义务需独立见证。合法 occupancy、跨 set 流水保留、PSEL 与 origin 策略均待独立依据。 |
| 错误及 MBIST（P-ERROR、P-MBIST） | 常规功能模式使用未注错的已知历史。分别观测码字错误、写入型 meta 错误位、消费门控，以及 MBIST ack、目标访问和回读。定向注错或模式交叠需要相应授权和合同。 | 父级/DFT 明确错误所有权和采样、MBIST 合法互斥、阵列 ID/广播和掩码。ack 本身只证实请求管线的观察。实时 hold 和行为 SRAM 的观察对物理宏 timing、低功耗与 DFT 签核的适用性有限。 |

E0/E1 与冲突、占用、错误的细节来自当前 RTL 静态描述，作为驱动、采样和对照的候选。有效字段逐项按入口历史与该字段适用窗口对账。功能观察优先使用端口事务和合法读回。需要局部阵列活动时，另用批准的层次观测定位写使能、行、掩码和实际访问拍。端口声明本身只证明可表示性，例如读 `wayMask` 在当前生成顶层声明后没有引用，其协议意义及父级重发掩码仍待确认。[RTL 证据索引](../../../manifest/directory.json) · [顶层 RTL](../../../manifest/directory.json)

## 端口与采样约定

按当前 `Directory.sv` 声明逐项比对 `ports.csv` 的名称、方向、位宽及声明行号，789 个端口全部一致。下表方向以 Directory 为准。业务请求与本地 SRAM 访问用 `clock` 上升沿，`reset` 高有效、异步清指定寄存状态，清扫由各模板时钟推进。SRAM/DFT 引脚独立列出。[RTL 端口声明，第 47–835 行](../../../manifest/directory.json) · [端口表](../../../manifest/directory.json)

| 接口与方向 | 字段位宽和生效条件 |
| --- | --- |
| 时钟/复位输入 | `clock`、`reset` 各 1 位。重置请求有效与开始清扫是不同事件。 |
| 读请求输入、ready 输出 | valid/ready 各 1 位。tag 30、set 10、wayMask 8、replacerInfo 的 channel/opcode 各 3、reqSource 5、refill_prefetch 1，另有 refill 1、mshrId 8、cmoAll 1、cmoWay 3。仅边沿前 valid/ready 同为高构成 E0 接受。 |
| tag/meta 写输入 | 各自有 valid 1、set 10、wayOH 8。tag 数据 30 位。meta 16 位由 dirty、clients、prefetch、accessed、tagErr、dataErr 各 1 位，state、alias、cdpPfDepth 各 2 位，prefetchSrc 4 位组成。实际写由目标访问和掩码判定。 |
| 普通与替换响应输出 | 两路各有 valid 1、set 10、tag 30、way 3、meta 16，均为 valid-only。普通另有 hit/error 各 1 位和同宽的 replacerInfo。替换另有 mshrId 8、retry/validHold 各 1 位。普通响应未导出 mshrId。 |
| MSHR 快照输入 | 16 路，每路 39 个顶层端口。实际占用计算读取各路 valid 1、set 10、way 3、blockRefill 1、dirHit 1，仅在 refill 的 E0 接受时采样。其余字段无本叶端占用判定用途。 |
| 侧带输出 | `metaOnHit` 共 16 位，`wayOH`、`replWayOH` 各 8 位，`errOnSnp`、`cmoHitInvalid`、`retryFastFwd` 各 1 位。这些端口无各自的 valid，按请求历史和适用 s2 或 s3 窗口归属。 |
| MBIST、SRAM/DFT | MBIST 输入 array 5、be 8、addr/addr_rd 各 10、indata 148，all、req、writeen、readen 各 1 位。输出 ack 1、outdata 148。另有十组 SRAM 控制，每组七个 1 位输入。功能闭包用 `clock` 驱动 SRAM，hold 在实际访问拍门控写。 |

入口接受以边沿前采样为准。监视账本按接受边沿和顺序分配验证身份，保留 set、tag、类型、replacerInfo 及替换请求的 mshrId。E0 后关联 s2 快转，E1 后分别关联两路 s3 响应、候选及旁路侧带。相邻有效时逐周期归属，避免把持续为高的 valid 当作同一个响应。写意图以通道、边沿、set、wayOH 关联实际访问。MBIST 以命令边沿、选中阵列和实际行关联 ack、访问及读回。需按上述源端窗口取样，任何读回还须核对所用阵列实际执行了读。[有效寄存与请求采样](../../../manifest/directory.json) · [普通及替换输出](../../../manifest/directory.json) · [MBIST 分发](../../../manifest/directory.json)

## 叶端观察与集成证据

| 行为与可见限制 | 承接及关闭条件 |
| --- | --- |
| P-RESET、P-ARRAY、P-WRITE：无清扫完成、目标 SRAM 接受或写确认输出。顶层 ready、计数推进和寄存地址变化只能分别见证入口、进度和地址。 | Directory/Slice 需用批准的访问探针或可归属读回确认各 bank 首末行清扫、目标实际访问及未选项保留。复位准入与 DFT 交叠仍受 OPEN-001、OPEN-006 约束。 |
| P-INGRESS、P-LOOKUP、P-OCC：8 位读 `wayMask` 仅出现在 RTL 声明，16 路 MSHR 的端口集合也宽于实际占用输入。仅凭叶端不能确认重发掩码或其它 MSHR 字段的协议义务。 | RequestArb/MSHR 需用生产者原件与实际重发握手上的掩码确认适用语义。额外字段须有具体消费者及动态证据方可签核（OPEN-002 至 OPEN-004）。 |
| P-RESP、P-CMO：普通响应未导出 mshrId，`validHold` 没有独立的 payload 寄存。普通 miss 的 tag/way/meta 和未门控侧带有可见值，独立消费域仍为空缺。 | MainPipe/MSHRCtl 需提供消费、身份与有效窗口合同，核对 bubble、相邻身份和 hold 尾拍。叶端 CMO 对照同时保留主选及原始命中来源（OPEN-002、OPEN-003、OPEN-005）。 |
| P-REPLACE、P-ERROR：全局 PSEL 10 位、每 way 替换值和 origin 无专用输出。普通 30 位 tag 裁掉 37 位存储码字的 7 位检查信息，error 是门控后的单比特。 | 策略状态需合法可区分历史、批准的 MBIST 或层次观测。错误分类、纠正和系统上报需独立合同与受控证据。比较器保留未观察范围（OPEN-004、OPEN-005）。 |
| P-MBIST：两个地址端口均 10 位，模板实际用 `addr_rd[8:0]` 作 512 行地址，物理 bank 随阵列 ID。tag 只用 `be[3:0]`，meta/origin 用全部 8 位，替换数组为 16 位整字写。148 位 outdata 是按登记 ID 选路的窄阵列结果零扩展，回读无独立 valid。 | MBIST/DFT 需分阵列证明实际访问、采样窗口与数据宽度。行为包装只给出 hold 对写的可追踪影响，bypass、bp_clken 及其余物理控制的功能需宏与集成证据（OPEN-006）。 |

父级静态参考按锁定 XSCache `a041f0750e8aa2a831298977e3fac3fbdde7c93b` 给出 RequestArb 资格及重发路径、MainPipe 的 `task_s2.valid` 限定 hint 取消与独立 hold 视图、MSHRCtl 的 s3 valid/ID 路由及 MSHR 的匹配 retry 调度更新。附录所引 `operator_inputs/directory-parent-retry-binding-20261208.md` 与父级代码原件未随本次启动输入交付，当前可追溯材料为随附静态描述及叶端 RTL。关闭 OPEN-002/004 需同基线原件、独立合同和父级动态轨迹，按同一身份见证快转、有效任务的 hint 取消、s3 路由、匹配调度更新、容量变化以及带实际 wayMask 的重发接受。全忙叶端只结算一次匹配 retry 和空选择，victim 与 Grant 完成计数为零。[已验收父级静态参考，第 1327–1328 行](../../../manifest/directory.json) · [补充设计文档](../../../manifest/directory.json)

## 独立要求与待确认条件

已验收资料用于识别行为、参数、静态连线和验证风险。独立正确性判据须引用在启动时已提供且内容未变化的独立协议或设计合同。当前静态资料中的候选行为保持 `inferred`，下列 independent-spec 缺口保持 `open`。需要独立协议的项目由相应负责人明确条款并将版本化原件作为启动输入重新接入，随后以受控实测关闭。对已知写历史的读回可按独立事务状态做有限对照，适用范围限于已建立的前态与所比较字段。[已验收设计文档开放项](../../../manifest/directory.json) · [质量复核开放项](../../../manifest/directory.json)

| 开放项 | 责任方与需提供的依据 | 关闭所需证据 |
| --- | --- | --- |
| OPEN-001 复位/清扫 | Slice 集成负责人提供复位发布、流量屏蔽、静默期、tag/meta 前态及 hold/MBIST 约定。 | 已知非零历史下的清扫首末行、跳写或清零观察、重复复位和 tag/meta 保留对照。 |
| OPEN-002 接受/响应 | RequestArb、MainPipe 与 MSHRCtl 负责人签认保持/撤回、普通 miss 载荷、侧带有效及消费域。 | 孤立、bubble 和相邻请求的接受、s2 取消门控、s3 有效与身份路由、hold 尾拍分别取证。 |
| OPEN-003 编码/更新/CMO | Directory 与请求/写入生产者负责人签认合法 state、channel/opcode/reqSource、重复 tag、读写掩码、两路更新一致性与 CMO 域。 | 唯一命中、无效/异 tag、独立写及未选项隔离对照。对批准的异常输入单列适用域与结论。 |
| OPEN-004 占用/策略/重发 | Directory 和 MSHR 调度负责人提供独立替换策略及 occupancy、跨 set 保留、PSEL/origin 和重发的合同。 | 对同一身份构造一空与全忙的合法历史，核对快转、替换响应、候选与更新，并在父级验证匹配调度和实际重发接受及 way mask。 |
| OPEN-005 错误 | 缓存可靠性与消费端负责人提供受控注错方案、独立分类、错误元数据来源、普通/snoop/CMO 消费和系统上报合同。 | 同一合法历史的干净、注错及屏蔽对照，各消费窗口的有效采样。 |
| OPEN-006 MBIST/DFT | MBIST、DFT 与宏集成负责人提供合法模式互斥、ID/广播、掩码、实时 hold 及回读合同。 | 逐数组检查 `addr_rd`、替换数组整字写、hold 和回读窗口。物理宏和 DFT 由对应实现证据验收。 |

## 覆盖目标与退出约定

依据已登记的覆盖政策，原生行覆盖目标 **99%**、分支 **99%**、翻转 **90%**。每个正权重的 uc-toffee 功能覆盖 group、point、cross 默认目标均为 **100%**，仅验证合同显式另定时使用该项的声明目标。功能覆盖以实际接受、适用观察及比较事件采样。原生未命中逐项回溯到缺需求、缺场景、缺观察或有独立依据的不适用范围。物理源行总数用于输入核对，原生指标以当前构建实际采集计数为准。[覆盖政策](../../../manifest/directory.json) · [运行配置](../../../manifest/directory.json)

- **报告交付**须追溯到当前 RTL、配方、原生构建、种子、签名完整运行、精确 nodeid 和同轮覆盖。报告可以披露真实 FAIL、ERROR、UNCERTAIN 或 INCOMPLETE，说明已运行与未运行范围、归因、剩余影响、承接方及关闭条件。阶段完成以工作流 Checker 为准。
- **硬件验收**须有当前构建和真实回归的通过证据。必验行为须可达、实际采样并对照独立预期，完成义务须逐身份结清，保留有区分力的正反对照并达到约定覆盖目标。适用的必验 OPEN、真实失败或证据缺失会阻塞对应硬件验收。父级集成、物理宏与其他配置的证据独立评审。
- **当前进度**为输入和范围约定。用例、冒烟、功能回归及覆盖目前均为未执行状态，设计判定留待后续阶段。[后续验证规格](../verification/directory.md)

```yaml
kind: design
dut: directory
behavior_groups:
- id: G-RESET
  behavior: 复位局部取消与替换历史清扫
  source: inputs/rtl/Directory.sv#L1441
  responsibility: Directory 清有关有效位；331/333 分 bank 清扫替换与 origin。Slice 提供静默及重新准入，DFT 提供 hold/MBIST 组合；清扫真实写与 tag/meta 保留待观察。
  requirements:
  - P-RESET
  - OPEN-001
  - OPEN-006
- id: G-ACCEPT
  behavior: 普通与暂存替换请求准入、冲突等待和实际接受
  source: inputs/rtl/Directory.sv#L1282
  responsibility: Directory 以请求有效和入口 ready 建立接受身份，区分同 bank 写意图和跨 bank 对照；RequestArb 负责发射资格、等待及撤回，当前缺同基线生产侧原件。
  requirements:
  - P-INGRESS
  - OPEN-002
  - OPEN-003
- id: G-ARRAY
  behavior: bank 路由与目标 SRAM 真实访问
  source: inputs/rtl/Directory.sv#L2034
  responsibility: Directory 及四类拆分/模板选择 bank、行与实际读写，门控前意图、地址寄存和宏访问分别观察。DFT/宏集成承接物理控制，Slice 承接准入。
  requirements:
  - P-ARRAY
  - P-WRITE
  - P-RESET
  - OPEN-001
  - OPEN-006
- id: G-RESPONSE
  behavior: 两路 s3 有效、事务归属和 validHold
  source: inputs/rtl/Directory.sv#L1540
  responsibility: Directory 输出普通及 refill valid-only 响应，按 E0 身份分流，替换带 mshrId，hold 独立取样。MSHRCtl 按 valid/ID 路由，MainPipe 承接 hold、普通
    miss 与未门控侧带消费，等父级合同及轨迹。
  requirements:
  - P-RESP
  - OPEN-002
- id: G-LOOKUP
  behavior: 普通读的可区分 tag/state 匹配与命中载荷
  source: inputs/rtl/Directory.sv#L1163
  responsibility: Directory 匹配已建立的 tag/state 并返回所选载荷；生产者提供 state、唯一 tag 和 wayMask 合法域，MainPipe 承接普通 miss 载荷消费。
  requirements:
  - P-LOOKUP
  - OPEN-002
  - OPEN-003
- id: G-UPDATE
  behavior: 独立 tag 与 metadata 更新和未选项隔离
  source: inputs/rtl/Directory.sv#L2233
  responsibility: Directory 分别落库 tag/metadata，靠目标访问及后续读回闭环。写入生产者负责合法掩码及两路更新顺序、中间态与一致性。
  requirements:
  - P-WRITE
  - OPEN-003
  - OPEN-005
  - OPEN-006
- id: G-CMO
  behavior: 指定 way CMO 主结果和原始匹配侧带
  source: inputs/rtl/Directory.sv#L1255
  responsibility: Directory 对指定 way 和原始匹配各给相应字段；生产者提供 CMO 适用组合，MainPipe/snoop 消费方提供适用侧带窗及错误义务。
  requirements:
  - P-CMO
  - P-ERROR
  - OPEN-002
  - OPEN-003
  - OPEN-005
- id: G-RETRY
  behavior: 占用采样、s2 快转、s3 匹配 retry 及父级重发链
  source: inputs/rtl2spec/Directory_design_document_zh.md#L213
  responsibility: Directory 冻结占用/流水保留并输出同一 refill 的快转和替换反馈；MainPipe 确认有效任务的 hint 取消，MSHRCtl/MSHR/RequestArb 分别证明按 ID 路由、调度及容量改变后实际重发握手与掩码。Grant
    与数据传输由父级另行证明。
  requirements:
  - P-OCC
  - P-RESP
  - OPEN-002
  - OPEN-004
- id: G-POLICY
  behavior: 替换候选、回退及按历史更新
  source: inputs/rtl/Directory.sv#L1171
  responsibility: Directory 选择候选并维护替换值、origin、PSEL；策略负责人确认优先级及更新资格，MSHR 提供合法历史。实际落库需读回或批准观察，策略仍是候选。
  requirements:
  - P-REPLACE
  - P-OCC
  - OPEN-003
  - OPEN-004
- id: G-ERROR
  behavior: 码字检查、写入型 metadata 标记和消费门控
  source: inputs/rtl/Directory.sv#L2903
  responsibility: Directory 提供主错误与原始命中 snoop 错误及 metadata 标记。可靠性和消费者负责合法注错、错误分类、有效窗、纠正及系统上报。
  requirements:
  - P-ERROR
  - P-CMO
  - OPEN-002
  - OPEN-005
- id: G-MBIST
  behavior: MBIST 分发、实际访问和选路回读
  source: inputs/rtl/L2Directory.sv#L217
  responsibility: L2Directory 和本地模板分发、访问并选路。DFT/MBIST 负责模式、ID、广播、掩码和完成合同；物理宏负责人承接 bypass/bp_clken、时序及低功耗。
  requirements:
  - P-MBIST
  - P-ARRAY
  - OPEN-005
  - OPEN-006
requirements:
- id: P-RESET
  statement: 高有效 reset 清请求有效与局部替换历史控制。复位释放后两 bank 的替换值和 origin 各遍历 512 行写零，tag/meta 存储无此清扫路径。
  precondition: 常规恢复对照使用已知 tag/meta 和非零历史，在复位与清扫期间静默，hold 释放且 MBIST 不接管。在途复位和控制交叠的集成合法性见 OPEN-001、OPEN-006。
  observation: 按复位轮次及 bank/array/row 记录旧请求普通、替换 valid 与 fastRetry/validHold 的消失，检查首末行实际零写和 tag/meta 保留。局部 payload 与辅助历史可能保留，使用空拍建立可判定前态。
  timing: 断言异步清已列有效位，释放后上升沿推进 0 至 511。计数可在 hold 压制或 MBIST 改写访问时照常推进，顶层 ready 无清扫完成语义。
  source: inputs/rtl/Directory.sv#L1441
  basis: inferred
  next_action: 对照 SRAMTemplate_331/333 的实际写使能与行，向 Slice/DFT 取得准入和清扫合同后执行已知前态、重复复位和边界对照。
- id: P-INGRESS
  statement: 读仅在 valid 与 ready 同为高的上升沿被接受。同 bank 的有效 tag、meta 或内部替换写意图可阻塞，bank 比较只用 set[0]，写掩码不参与该阻塞。
  precondition: RequestArb 的普通 sink 资格与已暂存 replacement 呈递分别跟踪。功能对照用已准入请求，分相同 set、同 bank 异 set 和异 bank。等待、撤回及重发规则见 OPEN-002。
  observation: 同拍记录资格、呈递、三类写意图、ready 及完整读请求。用每次接受的边沿/顺序及请求字段建立验证身份，阻塞拍不入账。
  timing: ready 组合判定，E0 前采样 valid、ready 与 payload。持续呈递的请求只有在后续实际握手时才取得接受身份。
  source: inputs/rtl/Directory.sv#L1282
  basis: inferred
  next_action: 核对 RequestArb 生产者原件与保持/撤回合同，再比较三类阻塞、冲突释放及异 bank 对照。
- id: P-ARRAY
  statement: 按 set[0] 选 bank、set[9:1] 选本地行。四类目标阵列分别仲裁，允许正常条件下跨 bank 访问和独立 tag/meta 写。入口接受与目标 RAM 实际访问分别判定。
  precondition: 功能对照要求完成清扫、功能模式、hold 释放和已知数据历史。MBIST、hold、清扫或零掩码并发单列适用域。
  observation: 按接受身份关联阵列、bank、行、enable、读写模式及有效掩码。寄存地址也可能由写模式或零掩码写意图捕获，需实际访问轨迹或可归属读回。局部 ready 无顶层反馈。
  timing: E0 捕获实际访问地址，寄存地址读回供 E1 采样。实际访问被覆盖时顶层响应仍可推进。E1 后形成的替换写意图可影响下一上升沿。
  source: inputs/rtl/Directory.sv#L2034
  basis: inferred
  next_action: 依据拆分层与 SRAMTemplate_325/329/331/333 复核目标访问，执行同 bank 与跨 bank、受控写屏蔽和已知相邻数据的对照。
- id: P-RESP
  statement: 每个被接受读产生一个 s3 普通 valid。每个被接受 refill 同窗产生替换 valid 并回送 mshrId。validHold 是由 refill 历史产生的 MainPipe 视图，payload 各有自己的驱动。
  precondition: 复位后以已知空拍确定辅助历史，使用可实际接受的普通/refill 请求、bubble 与相邻请求，选不同 set、replacerInfo 或 mshrId 区分。
  observation: 按 E0 事务身份核对 E1 普通 valid、set、replacerInfo 和适用 payload，以及替换 valid、set、mshrId、retry 和候选。输出为 valid-only。父级 MSHRCtl
    匹配 valid 与 ID，MainPipe 另采 hold。
  timing: E0 后为 s2，下一上升沿 E1 后为 s3。孤立 refill 且起始历史为空时，E1 valid 和 hold 同高，E2 仅 hold，E3 hold 清除。连续有效逐周期计数，hold 尾拍不增加 MSHR 完成计数。
  source: inputs/rtl/Directory.sv#L1540
  basis: inferred
  next_action: 按绝对边沿做孤立、bubble、相邻身份对照，并取得父级采样和消费原件及动态轨迹（OPEN-002、OPEN-004）。
- id: P-LOOKUP
  statement: 普通 lookup 在已知 set 中按所存 tag 低 30 位相等且 state 非零形成原始匹配。唯一有效匹配返回其 way、tag 和完整 metadata，无匹配时 hit 为零。
  precondition: 经合法 tag/meta 写建立目标及非目标 way，使用非 CMO 请求，对照唯一有效匹配、同 tag 无效 state 和异 tag 有效 state。
  observation: 用 E0 请求身份和独立写入历史比较 E1 的有效 hit、set、适用 tag/way/meta 和原始命中侧带。普通 miss 的 way/tag/meta 消费仍待确认，重复匹配的 OR 表现仅作结构记录。
  timing: E0 接受及实际读后，E1 比较对齐读回。读 wayMask 在顶层仅声明，普通 miss 的选择引用替换结果且普通读不刷新 refill 空闲掩码。
  source: inputs/rtl/Directory.sv#L1163
  basis: inferred
  next_action: 取得 state、掩码、重复 tag 与普通 miss 消费合同（OPEN-002、OPEN-003），构造可区分的读回比较。
- id: P-WRITE
  statement: tag、meta 独立写，分别按自身 set 和 wayOH 更新选中 lane。tag 写编码为 37 位，meta 每 way 存 16 位。
  precondition: 在清扫外且无接管的功能模式，用已知相邻前态、单 way 掩码和已批准的写时序。多位、全零及两路一致性规则见 OPEN-003。
  observation: 以写意图边沿、通道/set/mask 标识并见证实际写。用后续有效读回比较目标变化、另一字段及未选择 way/set 保留。写端无 ready、ack 或完成输出。
  timing: 写落在目标访问边沿，后续有效读经存储和 E1 响应观察。同 bank 写意图可挡读，即使掩码全零或实际写被 hold 抑制。
  source: inputs/rtl/Directory.sv#L2233
  basis: inferred
  next_action: 使用目标/邻项的独立历史做 tag-only、meta-only 和同拍写对照，取得生产者合法掩码及中间态合同。
- id: P-CMO
  statement: 在 CMO 模式下主 hit 置位并选 cmoWay；cmoHitInvalid 报指定 way 的 state 为零。metaOnHit 和 errOnSnp 仍来自原始 tag/state 匹配。
  precondition: 已知 set 中让原始唯一匹配 A 与指定 B 可区分，分别建立 B 有效/无效，以及 A=B、无原始匹配和非 CMO 对照。CMO/refill 组合及消费域见 OPEN-002、OPEN-003、OPEN-005。
  observation: 同一请求身份分别观察主 hit、wayOH、way/tag/meta、cmoHitInvalid、原始 metaOnHit/errOnSnp 和普通 error 的 CMO 屏蔽。侧带无独立 valid。
  timing: cmoAll/cmoWay 随 E0 请求进入流水，在 E1 普通 valid 与 CMO 请求历史对齐时比较；其它周期的侧带值不计作新事件。
  source: inputs/rtl/Directory.sv#L1255
  basis: inferred
  next_action: 取得 CMO 生产与消费合同，按 A/B 不同数据和 state 的对照验证各自来源。
- id: P-OCC
  statement: 已接受 refill 按 valid、完整 set、way、blockRefill 与 dirHit 合并 16 路同 set 占用，另外合并接受当拍 s3 保留。全忙产生 fastRetry 和同身份 s3 retry、空替换向量。
  precondition: 在可归属的 MSHR 历史中用同一已知请求做一空/全忙对照。另比较重复 way、异 set、无效项、接受后改变输入、前序 hit 或 refill。跨 set 保留和 production occupancy 合法性见
    OPEN-004。
  observation: 跟踪 E0 UID、mshrId、set、8 位占用和 s3 当拍身份。全忙 replWayOH=0，编码 way 与被选 tag/meta 的数值零不能表示 way 0 候选。叶端全忙只结算 retry 反馈，实际
    hint 取消、调度更新、重发和 Grant 需父级事件。
  timing: E0 冻结占用/空闲信息，E0 后 s2 fastRetry 受 refill 有效限定，E1 后替换 valid/retry 按 ID 归属。s3 保留静态表达式无 set 或 retry 比较；邻接和 bubble 按实际
    E0 当拍的 s3 来源区分。
  source: inputs/rtl/Directory.sv#L1680
  basis: inferred
  next_action: 以父级 task_s2.valid、匹配路由/调度、容量改变及实际 reissue 的握手和 wayMask 分段取证（OPEN-002、OPEN-004）。
- id: P-REPLACE
  statement: 静态候选先取最低无效 way，全有效时按最大两位替换值且平局取最低编号。首选不可用时回退最低空闲，全忙候选向量为零。成功 refill 或符合条件的命中可各自触发历史更新。
  precondition: 以已知合法历史准备多无效、同值、占用阻塞、仅一空及全忙样本；更新需要可辨的 channel/opcode、请求来源及预取/origin 前态。
  observation: 同一 s3 身份分别比较主选择、有效替换候选、retry、实际替换整行写及选中 origin 位。PSEL、每 way 两位替换值、origin 及真实写入须合法读回或层次证据。
  timing: 候选和写意图在 E1 后生成，落库经随后目标边沿及门控。retry 仅抑制成功 refill 更新，独立命中更新可触发。全局 10 位 PSEL 由复位及特定 set 分类的成功 refill miss 更新。
  source: inputs/rtl/Directory.sv#L1171
  basis: inferred
  next_action: 取得独立策略和合法历史合同（OPEN-003、OPEN-004），用同值、回退和更新后果区分错误策略，避免用候选公式自证。
- id: P-ERROR
  statement: 区分每 way 的 37 位 tag 码字检查错误、独立写入的 meta.tagErr/dataErr 及各消费者门控。主 error 由主选码字错误、有效、非 CMO 且所选 state 非零决定；snoop 错误用原始命中。
  precondition: 先用普通写产生干净码字和已知 metadata。码字注错仅在批准的 MBIST 或可定位探针下执行，比较位与检查位扰动分别建对照。
  observation: 按 E0 请求身份比较 E1 的 error、meta 错误标记、适用 errOnSnp 和 CMO 屏蔽。普通 error 表达式无单独 hit 门控。30 位返回 tag 无法表示 7 位检查信息或纠正证据。
  timing: E1 后按相应有效和类别窗口采样。errOnSnp 无独立 valid，系统错误处理、纠正及消费时机需另证明。
  source: inputs/rtl/Directory.sv#L2903
  basis: inferred
  next_action: 取得独立错误类别和消费合同（OPEN-005），用干净、注错、state/CMO 屏蔽及原始匹配对照，另确认 miss 使用域（OPEN-002）。
- id: P-MBIST
  statement: L2Directory 对 ID 0x11–0x1A 分发十路阵列，广播可分发多阵列。ack 来自 req 寄存值；模板读回经延迟寄存并按登记 ID 选路。实际行用 addr_rd[8:0]。
  precondition: 基线对照在清扫完成且功能端静默、控制稳定下使用单 ID 和独立读写；广播、非法 ID、模式交叠或注错保持合同限制（OPEN-005、OPEN-006）。
  observation: 按命令边沿、ID/广播、目标物理 bank/阵列、行、有效掩码和数据关联 ack、实际访问与 outdata。tag 每宏 4 位 be，meta/origin 8 位，替换整 16 位写。outdata 为 148
    位选路零扩展，本端无读回专用 valid。
  timing: M0 捕获命令并更新 ack，M1 观察实际读时，M2 检查延迟转存及仍选中 ID 的 outdata。hold 在实际访问拍抑制写；非法 ID 仍可出现 req 跟随 ack 并沿用旧选路。
  source: inputs/rtl/L2Directory.sv#L217
  basis: inferred
  next_action: 取得 DFT/MBIST 互斥、掩码、广播、完成窗口合同，按数组宽度做读写/读回分离与地址对照，物理宏行为由集成证据承接。
- id: OPEN-001
  statement: 父级复位/清扫的流量屏蔽、静默窗口、tag/meta 前态和控制组合尚待确认。
  precondition: 复位期间、释放及重新准入，含重复复位、hold 或 MBIST 交叠。
  observation: 按复位轮次核对父级屏蔽、两个 bank 首末行实际写和已知 tag/meta 保留。
  timing: 确认异步断言、释放后开始/结束及允许首个功能请求的边沿。
  source: inputs/rtl2spec/Directory_design_document_zh.md#开放项
  basis: open
  next_action: Slice 与 DFT 负责人提供版本化复位、清扫合同，随后用边界轨迹和前态对照关闭。
- id: OPEN-002
  statement: 请求保持/撤回、普通 miss 和未门控侧带消费、父级响应与 hold 的合同尚待确认。
  precondition: 对实际发射的普通、replacement、相邻与 bubble 请求，覆盖阻塞维持或撤回。
  observation: 关联 E0 接受、s2 任务有效与 hint、s3 两路 valid 与匹配 ID、MainPipe hold 和消费字段。
  timing: 分别确认等待期的许可、E0/E1 消费窗及 hold 尾拍，父级路由需独立轨迹。
  source: inputs/rtl2spec/Directory_design_document_zh.md#开放项
  basis: open
  next_action: RequestArb、MainPipe、MSHRCtl 提供同基线原件和签认条款，再核对父级动态消费。
- id: OPEN-003
  statement: 合法 state/channel/opcode/reqSource、读写掩码、重复有效 tag、两路更新一致性和 CMO 适用域尚待确认。
  precondition: 用生产可达编码和有区分力的 set/way 历史，异常组合需批准。
  observation: 按请求或写通道身份对照唯一命中、状态失效、写入隔离和 CMO 主选/原始匹配。
  timing: 确认写可见性、代码域和 CMO 组合的采样窗口。
  source: inputs/rtl2spec/Directory_design_document_zh.md#开放项
  basis: open
  next_action: Directory 与生产者签认编码、掩码、更新顺序与 CMO 条款，再做定向合法及超域对照。
- id: OPEN-004
  statement: 合法 occupancy、跨 set/前序 retry 保留、独立替换策略及父级重发的条件尚待确认。
  precondition: 同一已知 refill 身份，在独立可证明的占用历史下构造一空和全忙。
  observation: 核对候选、s2 fastRetry、s3 匹配 replResp、写回历史、匹配 MSHR 调度及实际重发握手和 wayMask。
  timing: 记录 E0/E1、调度更新、容量变化与后续真实重发的不同事件；系统完成单独取证。
  source: inputs/rtl2spec/Directory_design_document_zh.md#开放项
  basis: open
  next_action: Directory 与 MSHR 调度负责人给出独立策略、合法 occupancy 和重发合同，补父级原件、轨迹及策略正反对照。
- id: OPEN-005
  statement: 批准的码字注错途径、独立错误类别、meta 错误位生产者及普通/snoop/CMO 消费和上报义务尚待确认。
  precondition: 同一有效历史做干净、受控扰动和消费门控对照。
  observation: 观察独立错误分类所需的存储位及输出，按事务归属主 error、meta 错误标记、snoop 与上层处置。
  timing: 确定错误有效窗、恢复和系统消费边沿。
  source: inputs/rtl2spec/Directory_design_document_zh.md#开放项
  basis: open
  next_action: 可靠性和消费者负责人批准注错、分类和处置合同，随后执行带有效采样的成对比较。
- id: OPEN-006
  statement: MBIST 与功能/清扫互斥、ID/广播/掩码与 ack/回读消费、实时 hold 和 DFT/物理宏合法配置尚待确认。
  precondition: 遵守批准的阵列、模式和地址控制组合；单阵列隔离对照作为起点。
  observation: 按 MBIST 命令身份分别核对 ack、实际行/有效 be、整行替换写、outdata 与宏级控制证据。
  timing: 确认命令、实际访问、回读及模式转换边沿，hold 在访问拍取证。
  source: inputs/rtl2spec/Directory_design_document_zh.md#开放项
  basis: open
  next_action: DFT、MBIST 与宏集成负责人提供合法互斥和采样合同及物理证据，逐阵列完成受控对照。
checkpoints:
- id: CK-RESET
  requirement: P-RESET
  stimulus: 已知 tag/meta 前态，分别在空闲、普通读及 refill 在途断言复位。 空闲后刻意在 E0 与 E1 之间施加异步 reset，另做经过相同边沿而无复位的对照。
  observation: 观察两个 valid、`io_replResp_bits_validHold`、`io_retryFastFwd` 与复位后至少一个明确空拍，直到首条新请求的 E1。
  comparison: 取消义务按 epoch 分账，检查旧响应不冒领新 UID；独立存储历史核验 tag/meta 保留，清扫结果交 CK-SWEEP。未签认的在途重置仅作时序特征。
- id: CK-SWEEP
  requirement: P-RESET
  stimulus: 清扫前令两个 bank 的替换与 origin 可归属行具有可辨非零值，安排正常清扫与获准的 hold 或接管对照。 覆盖双方 bank 的四个 repl/origin 目标及行 0、1、511；重复清扫对照先准确定义非零前态。
  observation: 每个正常释放后的目标边沿采 `_resetState`、`_resetSet`、`RW0_en`、`RW0_wmode`、`RW0_addr`、写数据及有效 lane 掩码，记录当拍 hold/MBIST 来源。
  comparison: 行号推进与有效零写分别计数；用经批准轨迹或 CK-MBIST 的独立地址读回结算，原非零样本区分跳写和实际清零。
- id: CK-HOLD-REQ
  requirement: P-INGRESS
  stimulus: 同 bank 冲突阻塞后释放，驱动维持已知请求，记录普通 sink 与暂存 replacement 历史。 保持样本至少区分 1 拍和多拍等待；撤回样本只在生产者合同确认后驱动。
  observation: 记录边沿前 `io_read_valid`、`io_read_ready` 和 tag/set/wayMask/replacerInfo/refill/mshrId/cmoAll/cmoWay，独立记录父级普通资格和替换呈递。
  comparison: 在阻塞和放行相同 payload 的成对对照中，仅真实 E0 建立义务，等到对应 E1 结清；同拍仍可能有更早 UID 的合法响应。
- id: CK-BANK
  requirement: P-ARRAY
  stimulus: 以可区分行建立两 bank 前态，分别对照 tag、meta、替换写的同 set、同 bank 异 set、异 bank 和无竞争。 交叉读 bank 0/1、同 set、同 bank 异 set 和异 bank，并以非目标
    bank/邻行的不同数据排除旧地址假读。
  observation: 样本区分顶层 `io_read_valid/ready`、各拆分路局部 ready、`RW0_en/wmode/addr` 与各包装实际 mask。tag 每 bank 两个 4 lane 宏，meta/repl/origin
    各一个宏。
  comparison: 四类目标访问逐个以独立地址前态和实际使能对账。只有顶层读回可区分的路径凭读回结算，无法单独观察的实际访问需 approved probe（OPEN-006）。
- id: CK-RESPONSE
  requirement: P-RESP
  stimulus: 用不同 set、replacerInfo 与 mshrId 交错普通、孤立 refill、相邻及 bubble，起始历史静默。 令相邻 refill 的 mshrId 不同，普通读与 refill 的 set/replacerInfo
    也可区分。选择可接收历史，逐拍核实握手。
  observation: 同一 E1 快照采 `io_resp_valid`、`io_resp_bits_set`/四个 replacerInfo 字段及适用 hit/tag/way/meta/error；采 `io_replResp_valid`、对应
    set/mshrId/retry 与允许的候选字段。普通无 mshrId，以入账边沿/顺序匹配。
  comparison: 孤立样本候选窗口为 E1 valid+hold、E2 仅 hold、E3 清除，连续时逐周期对账。结算每个已接受读的一次普通响应及每个 refill 的一次替换反馈，额外有效或缺失均保留。父级 valid/ID 路由与
    hold 消费见 CK-OPEN-002。
- id: CK-HIT
  requirement: P-LOOKUP
  stimulus: 先写满可辨 way，分别驱动唯一有效匹配、同 tag 失效、有效异 tag 和相邻行控制。 普通非 CMO 读，已初始化目标全 way，覆盖 set 0/1023 和 way 0/7，通过相邻 way/set 的已知数据识别交叉污染。
  observation: E1 比较 `io_resp_bits_hit/tag/way/set`、`io_wayOH` 和有效唯一命中的 10 个 meta 字段；需在 E0 见真实阵列读，或用前态读回证实数据来源。
  comparison: 表键用完整 set 与 way，数据来自测试已知写入。两个 miss 对照只比较可判的 hit，普通 miss 的 way/tag/meta 无消费者合同，读 wayMask 仅声明，重复 tag 的 OR 仅为定位线索。
- id: CK-MASK
  requirement: P-WRITE
  stimulus: 单独写 tag、单独写 meta、同拍独立写各自目标，使用已知邻项和可区分遮罩。 单 way 选择覆盖 tag 两个宏的分组边界；分别对不同目标及同目标安排 tag/meta 同拍写。
  observation: 真正有效写按访问拍、通道、bank/row/lane 分账，再用不依赖未确认 CMO 域的普通合法命中读回逐项比较。
  comparison: 逐条结算 tag-only、meta-only、并行写及邻 set/way 保留。无读回或授权观察的写保持未结算；全零掩码写意图与底层写模式分开。
- id: CK-CMO
  requirement: P-CMO
  stimulus: 写入原始唯一匹配 A 和不同的指定 B，改变 B 的 state，并做 A=B、无原始匹配及普通对照。 A/B 的 tag、meta 和状态取可区分数据，原始无匹配和非 CMO 对照共用同一已知 set 历史。
  observation: E1 按 CMO UID 同拍采 `io_resp_bits_hit/tag/way/meta`、`io_wayOH`、`io_cmoHitInvalid`、`io_metaOnHit_*`、`io_errOnSnp`
    和 `io_resp_bits_error`，侧带无单独 valid。
  comparison: 主载荷对 B 的存储账，原始 meta 对 A 的匹配账。干净路径与批准注错分开，错误域和 CMO 旁路 semantics 仍待独立条款；各自结算主/侧带。
- id: CK-OCC
  requirement: P-OCC
  stimulus: 同一 refill 意图对照一空/全忙，改变有效、完整 set、标志、重复 way、相邻及 bubble 历史和 E0 后输入。 使用稳定合法生产侧占用历史，覆盖 0/1/7/8，另做每个标志改变、重复 way、完整 set
    改变而 bank 相同、E0 之后输入变化、不同身份的前序 s3 hit/refill。
  observation: E0 记录 16 路 valid/set/way/blockRefill/dirHit、请求 UID 和当拍 s3 状态；E0 后采 `io_retryFastFwd`，E1 采 `io_replResp_valid/bits_mshrId/bits_set/bits_retry`、`io_replWayOH`。
  comparison: 取证区分 E0 快转和 E1 同身份反馈，一空样本结算有效候选，全忙只结算 retry+空向量且不把编码 way 0 当候选。跨 set、前序 retry 和合法 occupancy 合同待确认，CK-OPEN-004
    接父级链。
- id: CK-CHOICE
  requirement: P-REPLACE
  stimulus: 准备独立可见的多无效、全有效唯一最大/平局、首选被挡、仅一空和全满历史。 各对照使默认首选与空闲回退结果可区分，最大值唯一/平局使用已证实的两位替换值。
  observation: E1 匹配 valid、set、mshrId 和 retry 后检查 `io_replWayOH[7:0]`，成功时核对 way/tag/meta 与选中 lane 的历史。
  comparison: 使用可证前态与独立签认的选路策略，拒绝用 DUT 候选或 RTL 公式作答案。无独立策略和该前态见证的样本保持候选。
- id: CK-POLICY
  requirement: P-REPLACE
  stimulus: 在已知历史对照成功/重试 refill、适用/不适用命中、miss、set 分区和 origin/预取差异。 用可辨的成功/重试 × 独立合格命中、channel/opcode/reqSource、equal/complement/other
    set、预取/origin 历史及 PSEL 边界。
  observation: E1 后看替换写意图和随后的真实目标 `RW0_en/wmode`，替换整 16 位及 origin 8 位有效掩码，必要时采内部 PSEL[9:0]。
  comparison: 由独立策略比较前后快照，包含合法不写对照及 retry 下独立命中更新。单靠后继 ready 阻塞只能说看到意图线索；无授权读回/探针继续留项。
- id: CK-METERR
  requirement: P-ERROR
  stimulus: 用正常写建立干净 tag，独立设置 meta.tagErr/dataErr 的四类组合及邻 way 对照。 四个标记组合在同一 clean tag 历史独立写入，分别检查所选 way 及带相反标记的未选 way。
  observation: E1 普通有效唯一命中采 `io_resp_bits_meta_tagErr/dataErr`、`io_resp_bits_error` 和同 UID 的 `io_errOnSnp`（仅适用窗）。
  comparison: 按 metadata 写入账本逐位比较，mark 改变对 clean 码字检查无因果期望。错误分类和消费者仍单独签认。
- id: CK-CODE
  requirement: P-ERROR
  stimulus: 取得批准后，以同一前态对照干净、翻检查位保留 tag 与翻数据位改变匹配。 批准后分别翻码字检查位和比较数据位，再做 state=0、无原始匹配、CMO 的负对照。
  observation: 注错后先见证实际 RAM 写/读回，按银行/行/way/bit 配对 E1；分别取主 error、原始 errOnSnp、meta 标志及 CMO/state 条件。
  comparison: 用独立错误规范的编码/综合征与消费门控比较；30 位普通 tag 缺 7 位检查信息，1 位 error 不能确认纠正/分类。无权威规则或不可见的结算仍 OPEN。
- id: CK-MBIST
  requirement: P-MBIST
  stimulus: 功能静默并在清扫外准备可辨两行，按 ID 分别执行写后读，addr/addr_rd 取不同值；hold、广播和非法 ID 分组。 使用无歧义单 ID 先做写再做独立读，分别初始化实际 `addr_rd[8:0]` 行与
    `addr` 对照行。覆盖十个物理目标与四类宽度。
  observation: M0 `mbist_req/ack` 及 array/all/be、两地址、读写和 indata；M1 逐宏记录地址/有效读写/hold；M2 后记录匹配 ID 的 148 位 outdata。tag 4×37（be
    低四位），meta 8×16、origin 8×1，repl 整 16 位。
  comparison: 目标、邻行和未选 lane 的已知数据与适用回读比较，窄数据检查零扩展。ack/读使能延迟/回读分账；广播 OR、非法 ID 沿用旧选路及并发按合同或独立探测登记，不计读完成。
- id: CK-OPEN-001
  requirement: OPEN-001
  stimulus: 由 Slice/DFT 确认复位、清扫静默和允许控制后，执行重复复位与已知非零历史。
  observation: 按复位轮次采父级流量屏蔽、释放首个合法握手、两 bank 真实清扫写与 tag/meta 保留。
  comparison: 签认的重启与清扫合同加边界轨迹后关闭，关联 CK-RESET、CK-SWEEP。
- id: CK-OPEN-002
  requirement: OPEN-002
  stimulus: 由 RequestArb/MainPipe/MSHRCtl 提供实际普通和 replacement 资格、保持/撤回及消费历史，交错 bubble 和相邻事务。 父级分别提供阻塞保持、允许撤回和普通 miss/CMO/snoop
    消费的合法用例，另含一个相邻异 ID 的替换序列。
  observation: 追踪 `task_s2.valid` 与 hint cancel、MSHRCtl 通道的有效及 mshrId、MainPipe 的独立 hold 与实际数据消费。
  comparison: Scala/生成父级原件及签认合同、动态轨迹齐备后，以边沿与 UID 对账；普通 miss 数据取用及 hold 尾拍不代结算替换反馈。
- id: CK-OPEN-003
  requirement: OPEN-003
  stimulus: 获得生产者 state、channel、opcode、reqSource、掩码、重复 tag、两路写与 CMO 合法域条款后构造正反场景。
  observation: 在真实写边沿和 E1 有效读归属中观察合法编码、目标更新、匹配和 CMO 主选/侧带。
  comparison: 用签认的编码/次序和独立存储历史比较。将未批准组合留在端口压力域；合同和见证齐备才关闭。
- id: CK-OPEN-004
  requirement: OPEN-004
  stimulus: 由占用生产者证实同一 refill 意图从一空/全忙到释放容量，准备相邻多身份及非匹配反馈对照。 固定逻辑身份/原 mshrId，确认合法全忙、匹配 retry、容量释放再发，并做有容量/非匹配反馈控制。
  observation: 保存原 E0 UID→s2 valid/fastRetry/hint→s3 valid/ID/retry→匹配 MSHR 调度→容量改变→实际后续 `valid && ready`、当拍 8 位 wayMask 和新接收
    UID。
  comparison: 按独立父级合同核对原身份和重试次数、掩码、接受边沿；队列入调度与呈递均只记中间事件。叶端 read wayMask 只有声明，真实重发的掩码和 Grant 必须从父级观察。
- id: CK-OPEN-005
  requirement: OPEN-005
  stimulus: 先签认可靠性允许的注错、错误分类和元数据写入来源，准备干净、扰动和消费门控对照。
  observation: 关联故障位置、实际存储码字、E1 多路错误及消费者处理事件。
  comparison: 需独立分类及上报/恢复合同、实际故障与消费观测后关闭。
- id: CK-OPEN-006
  requirement: OPEN-006
  stimulus: 由 DFT/MBIST 与宏集成负责人给出合法模式、ID、广播、掩码和 hold 条款后执行逐阵列对照。
  observation: 按命令 ID/物理 bank/行关联 ack、有效访问、回读与控制，另取物理宏和 DFT 绑值证据。
  comparison: 用独立 MBIST 控制与物理宏合同按命令核对；功能模型的无可见变化不代表物理无效。
```
