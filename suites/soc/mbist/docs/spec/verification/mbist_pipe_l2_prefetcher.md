# mbist_pipe_l2_prefetcher 验证规格

## public-9b0eeb0a5 · DefaultConfig

`MbistPipeL2Prefetcher` · [来源和运行证据](../../../manifest/mbist_pipe_l2_prefetcher.json)

该工程保留 17 路 SRAM 对接、零时钟边沿身份检查，以及生产入口闲置时读写使能的受限断言。逐项核对历史合同、旧 RTL 和父级连线，再独立验证本次闭包与原生包的源文件、实际加载路径及哈希。两版叶级 RTL 除生成器版本首行外相同。生产入口绑低，主动测试位型无法证明真实产品授权或阵列活动，未将其计为生产功能命中。

### 实测范围

独立构建后用种子 1 和 1 个 worker 运行全部 26 个节点，含环境自检。结果为 26 PASS。原始行命中 65/75（86.67%），功能覆盖率 14.2857%，零命中桶 205 个。非通过用例及覆盖缺口见来源清单，资产验收不等同于产品功能签核。

将本机 historical_roots.mbist 指向含 mbist_pipe_l2_prefetcher 原任务工作区的证据根。任务 079 的 inputs、operator_inputs、原始签名和构建材料需按原布局提供。未覆盖的功能路径仍需独立的活动激励合同及合法来源。

## 原工程合同与历史边界（task-000079）

旧基线的路径、端口与结论仅适用于记录版本。当前行为及变化以上文为准。

## 适用基线与判据来源

本规格对应 `dut:mbist/mbist_pipe_l2_prefetcher`、`M-5159a0e4adcc`、top `MbistPipeL2Prefetcher`、`public-292ba8ef6 / DefaultConfig`。七项 REQ/CP 及其责任边界见 [设计规格](../design/mbist_pipe_l2_prefetcher.md)，候选条款的位置见 [原文逐行映射](../../../manifest/mbist_pipe_l2_prefetcher.json)。场景字段与矩阵按 [设计合同与验证场景](../../../manifest/mbist_pipe_l2_prefetcher.json) 登记。

| 证据 | 版本或定位 | 支持的比较范围 |
|---|---|---|
| 派工、接受清单与闭包字节 | 当前派工第 3–10 行，接受的 DUT SHA-256 为 `0d63e9bb99b99afcf68f0726b806f68cb526e64c0df24f40414dd304661ef8bd` | 独立于 DUT 输出的工程归属约束。设计中的 `REQ-IDENTITY` 仍为 `inferred`。 [派工](../../../manifest/mbist_pipe_l2_prefetcher.json) · [接受清单](../../../manifest/mbist_pipe_l2_prefetcher.json) |
| 当前父级接线、端口表与 RTL2Spec | 固定发行版的 `inner_l2cache.prefetcher.mbistPl`、183 项端口、17 个 `childBd` 对端，P-* 候选与原文复核 | 支持端口名、方向、位宽、对端及探针定位。样本中的候选输出用于辨别现实现象，独立功能 expected 仍待合同。 [当前绑定](../../../manifest/mbist_pipe_l2_prefetcher.json) · [端口表](../../../manifest/mbist_pipe_l2_prefetcher.json) · [原文](../../../manifest/mbist_pipe_l2_prefetcher.json) |
| MBIST 生产者、接收方、wrapper/SRAM、SoC/L2 复位 | 当前基线的独立条款待提供并登记 | 分别确定合法码与命令历史、采样和消费、逐路字段单位与目标终态、复位及 CDC。六项功能 REQ 保持 `open/deferred`。 |

## 本层事务和观察时点

上游 MBIST 命令生产方经父级 Prefetcher 的 `bd_*` 驱动 `mbist_req`、`mbist_all`、`mbist_array`、`mbist_readen`、`mbist_writeen`、`mbist_addr`、`mbist_addr_rd`、`mbist_be` 和 `mbist_indata`，并经 `bd_*` 接收 `mbist_ack` 与 `mbist_outdata`。当前结构证据定位到该接口，控制器的具体发送许可、稳定窗和接收事件由 `OPEN-CONTRACT`、`OPEN-PARENT` 承接。Prefetcher 向实例提供 `clock/reset`。目标侧 `toSRAM_i_*` 接至 `childBd`（路 0）及 `childBd_1` 至 `childBd_16`。对应目标接口供给 `toSRAM_i_rdata`，接收本路两地址、使能、数据、掩码、阵列、回显和选择旁带。单元环境代驱这些接口角色，命令发送、目标保持和读回均在实际 DUT 端口观察。

`pre(n)` 是 `clock` 第 n 个上升沿前的稳定快照，`post(n)` 是该沿更新与组合传播稳定后的同拍全端口快照。沿间刺激另记变化前后稳定点。命令比较候选覆盖沿采样、连续保持电平与下一有效沿替换。读回候选是组合传播，沿间两次扰动需分别观察。沿外复位按独立事件记录。DUT 无独立 ready/valid、接受、完成、错误或消费端口。18 路 `ack` 的采样候选是回显电平，连续为高的两个观察点仍须逐沿核对，目标握手与消费的判别事件待接口合同。选择旁带、分发、目标接受也各自对账。

按输入沿序号、写方及固定物理路号记录本地义务，以沿前输入和已查证的前态绑定身份。上游 5 位阵列码、`childBd_i` 的物理身份、目标 `array` 的局部编码及实际操作身份各有自己的映射。地址按分别记录的两份编码比较，字节/字/行单位、容量以及掩码的目标粒度待确认。收到独立条款后由条款和冻结的输入历史生成 expected，保留正负对照的同路径差分。候选位值、live DUT 内部状态、生成 RTL 以及 RTL2Spec 均只用于定位实现现象。

### 事务 API 准入与本地结清

`Command` 的九个字段均必填，构造时拒绝未知字段、缺字段、越宽值和非整数。范围为控制位 1、阵列码 5、两个独立地址各 9、掩码 64、写数据 256 位。`LaneReturn` 以 0–16 的物理路号和对应返回口宽度验证，`set_returns` 另外拒绝空更新和重复路号。上述检查只依据端口编码。控制位组合、保留码、地址单位与范围、掩码粒度、前态、保持窗、复位后的发射许可仍由真实生产者和消费者合同定义。

| 事件 | 事务 API 与证据 |
|---|---|
| 生产者请求发射 | `offer(Command)` 对当前基线先核对类型，再以 `ProducerContractUnavailable` 报告 `OPEN-CONTRACT`、`OPEN-PARENT`。此路径在驱动和采样之前退出。任何可编码命令均缺少已确认的生产者许可。 |
| 本地驱动及端口观测 | 场景在 `env.run` 内调用 `drive`、`set_returns`、`set_reset`、`sample` 和 `tick`。`drive` 经唯一 driver 写出请求等九个电平，`Phase.COMMAND` 记录同一沿间时点的前后输入，`tick` 记录下一上升沿前后的全通道快照。序号定位本地观察，不能作为产品操作身份。后续场景只经该 API，Execution 内由现有后端调度相位。 |
| 目标接受 | 需要 wrapper/SRAM 的实际接受事件、物理路和操作身份。输出使能、`selectedOH`、18 路回显及覆盖命中均只能提供端口观察，`Completion.accepted` 为 `None`。 |
| 响应与消费 | `Snapshot.read_data` 和逐路返回口是电平。有效返回和上游消费需分别关联已接受身份和合同相位，`Completion.responded` 为 `None`。 |
| 结清 | `finish(observations=..., edges=...)` 对账经 checker 核验的本地事件数和上升沿数，不额外推进时钟。端到端完成、取消和未结操作分别保持 `None`。等待时长不构成接受或结清证据；以后须按已证实身份核对接受、返还、消费、取消及禁止副作用。 |

已接受文档的验收覆盖结构及来源，RTL2Spec 的候选输入与输出从实现派生；随附设计与验证草稿仅有旧切点及待填写条款。固定发行版的当前绑定补齐实例、`bd_*` 和 17 路 `childBd` 接线，原生构建记录绑定同一 RTL 字节。查验这些来源后，当前仍缺一笔具备生产者合法历史、独立固定 DUT 结果或性质、以及可观察终态的最小功能事务。后续功能 API 用例须先取得适用于该基线的条款并记录操作前态、接受与响应比较及终态。 [接受回执](../../../manifest/mbist_pipe_l2_prefetcher.json) · [原文局限](../../../manifest/mbist_pipe_l2_prefetcher.json) · [设计草稿](../../../manifest/mbist_pipe_l2_prefetcher.json) · [验证草稿](../../../manifest/mbist_pipe_l2_prefetcher.json) · [当前绑定](../../../manifest/mbist_pipe_l2_prefetcher.json) · [原生构建](../../../manifest/mbist_pipe_l2_prefetcher.json)

可独立比较的最小设施序列为本地 fixture 的显式空闲输入，沿间通过 API 写入 `request=1, array_code=31, read_enable=write_enable=0`，随后撤回空闲。固定答案来自调用方提供的九字段输入图样与 bootstrap，依次观察空闲、编码送达和撤回，并核对三个观察、零上升沿。与同一编码的 `offer` 拒绝配对，核对拒绝未改变端口或本地计数。该序列限于编码和输入送达，阵列 31 的生产许可仍未知。设施上的路号、位图、相位及错位对照继续复用 `MbistChecker`、单一 monitor 和原有设施自检。 [环境自检](../../../manifest/mbist_pipe_l2_prefetcher.json) · [已验收设施回执](../../../manifest/mbist_pipe_l2_prefetcher.json)

| 保留的功能要求 / 检查点 | 生产与终态的未证明范围 |
|---|---|
| REQ-INGRESS / CP-INGRESS-CONTRACT | 控制器的许可码、控制位及组合、保持窗，以及上游如何消费回显，见 `OPEN-CONTRACT`、`OPEN-PARENT`。 |
| REQ-CAPTURE / CP-CAPTURE-HISTORY | 能否形成非零旧历史，无操作、同时读写、撤请求与保持是否允许，以及旧使能会否被目标消费，见 `OPEN-CONTRACT`、`OPEN-PARENT`、`OPEN-TARGET`。 |
| REQ-EGRESS / CP-EGRESS-CONTRACT | 单选与广播映射及许可、旁带解释、实际目标接受与禁止额外接受、仲裁、存储副作用和释放，见 `OPEN-CONTRACT`、`OPEN-TARGET`。 |
| REQ-FIELD-PRECISION / CP-FIELD-PRECISION | 两地址的单位与有效域、路 9 和其他异宽目标的需用位、写掩码粒度及实际存储改变，见 `OPEN-CONTRACT`、`OPEN-TARGET`。 |
| REQ-READ / CP-READ-CONTRACT | 匹配、空选及换码的合法历史，返回有效、位宽、身份、消费和有界终态仍需上游与目标条款，见 `OPEN-PARENT`、`OPEN-TARGET` 及码域的 `OPEN-CONTRACT`。 |
| REQ-RESET / CP-RESET-CONTRACT | 系统断言、保持、同步释放与 CDC、首个合法沿、初始化及在途取消、恢复或提交，见 `OPEN-RESET`、`OPEN-TARGET`。 |

这六项继续沿用 `open/deferred` 状态。候选 `S-MBIST-HOLD-WE` 和 `S-MBIST-READ-RESELECT` 保持待证，完整生成及闭包提取继续由 `OPEN-PROVENANCE` 承接，功能执行及覆盖由 `OPEN-VERIFICATION` 承接。 [静态复核](../../../manifest/mbist_pipe_l2_prefetcher.json) · [覆盖政策](../../../manifest/mbist_pipe_l2_prefetcher.json)

### 独立设施模型与性质

本节限定于 XiangShan `public-292ba8ef6 / DefaultConfig`、commit `292ba8ef6aa8095595a480d08030cbfbd1947259` 的 `M-5159a0e4adcc`，top 为 `MbistPipeL2Prefetcher`。启动派工固定基线和 DUT 身份，接受清单及原生 manifest 对齐同一 leaf RTL 字节。两份已接受的 RTL2Spec 文档提供结构与候选行为。当前父级绑定是操作员提供的结构观察，独立产品合同仍待按启动约定登记。物理路 `i` 对应 `toSRAM_i_rdata` 和 `childBd_i`，路 0 对应 `childBd`。调用方沿该物理路号给出输入。观察序号从 1 开始，沿号从 0 开始，两者都用于定位本地事件。产品操作身份以及上游阵列码到物理路、目标局部阵列码的映射仍待合同。 [启动派工](../../../manifest/mbist_pipe_l2_prefetcher.json) · [输入清单](../../../manifest/mbist_pipe_l2_prefetcher.json) · [设计规格](../design/mbist_pipe_l2_prefetcher.md#固定配置端口核对) · [当前绑定](../../../manifest/mbist_pipe_l2_prefetcher.json) · [端口表](../../../manifest/mbist_pipe_l2_prefetcher.json)

| 判据与来源 | 状态与真实比较位置 |
|---|---|
| Fixture 明确驱动九个命令电平和 17 路返回为零，完成本地 bootstrap 后将 reset 驱为零。 | `Stimulus.bootstrap` 仅以这些驱动电平建立本地前态。fixture 内的初始化步发生在 ledger 建立之前，事件计数从 `0/0` 开始。DUT 内部状态、输出和读回初值仍待独立合同。 [Fixture](../../../manifest/mbist_pipe_l2_prefetcher.json) · [设施模型](../../../manifest/mbist_pipe_l2_prefetcher.json) |
| 调用方给定九字段命令或指定物理路的返回。控制位 1 位、阵列码 5 位、两地址各 9 位、掩码 64 位、写数据 256 位。路 0、9 的返回为 13 位，路 14 为 100 位，路 15、16 为 256 位，其余为 64 位。 | `StimulusLedger.plan` 以刚通过比较的本地输入状态为前帧，替换整个命令、指定复位电平或指定路返回，其余输入沿用前态。Driver 从同一组调用参数按显式物理 pin 名写入。Checker 在两个快照上分别比较复位脚、九字段、17 路总数、物理路身份及全宽返回。64 位命令掩码作为整段输入编码比较。单位为无符号端口位向量，地址的字节/字/行单位、容量、目标掩码粒度及数据有效位由 `OPEN-TARGET` 承接。 [事务](../../../manifest/mbist_pipe_l2_prefetcher.json) · [驱动](../../../manifest/mbist_pipe_l2_prefetcher.json) · [比较](../../../manifest/mbist_pipe_l2_prefetcher.json) |
| 调用方安排 `sample`、命令、返回、复位写入或 `tick`。 | 计划在采样前生成。稳定事件在同一沿间取前、后快照，时钟对可为 `(0,0)` 或 `(1,1)`，只增加观察数。上升沿事件在沿前稳定点及沿后稳定点冻结全通道快照，时钟对须为 `(0,1)`，同时增加观察数与沿数。复位断言、跨沿保持、释放及释放后首沿由调用顺序与已核验本地电平确定，实际电平由快照比较。 [运行路径](../../../manifest/mbist_pipe_l2_prefetcher.json) · [监视器](../../../manifest/mbist_pipe_l2_prefetcher.json) |
| 场景显式传入 `finish` 所需的观察数和沿数。 | Agent 先让 `MbistChecker.check_plan` 核对序号、沿号、前后输入和实际时钟。比较成功后，Monitor 记录观察，ledger 提交计划中的 `after`、观察序号和沿号。比较拒绝时，调用在记录与提交前退出。采样、DUT 输出和 RTL 派生规则没有进入下一次 expected。最终由 `check_completion` 对比调用方计数与 Monitor 已核验计数，`finish` 不推进时钟。接受、响应、完成、取消、未结数均为 `None`，六个 OPEN 检查点随结果返回。 [状态提交](../../../manifest/mbist_pipe_l2_prefetcher.json) · [结清比较](../../../manifest/mbist_pipe_l2_prefetcher.json) · [设计结清规则](../design/mbist_pipe_l2_prefetcher.md#比较器输入与结清规则) |

固定样本由调用顺序和端口位图写出独立快照。命令输入的写地址为 `0x181`、读地址为 `0x109`、掩码位 63 置一、写数据位 255 置一。先将路 15 设为 7，再将路 16 设为 `2**255 + 9`。第三次观察的沿号是 0，路 15 保持 7，路 16 从 0 变为 `2**255 + 9`。固定帧直接构造命令、物理路和计数，独立于 `plan.before`、`plan.after` 和 Monitor 解码。正例及七个单项错例都从 `check_plan` 进入同一 `Scoreboard.check`。跳过观察与额外沿在 `check_plan` 直接比较，错物理路、丢返回位 255、丢掩码位 63、漏整路及沿间时钟变化经 `check_observation` 比较。固定帧的回显和读数仅作为占位电平，设施性质不比较这些产品输出。结清样本走同一 Scoreboard，按调用方提供的 `8` 次观察、`2` 个沿逐项拒绝计数缺失。 [固定样本](../../../manifest/mbist_pipe_l2_prefetcher.json) · [结清样本](../../../manifest/mbist_pipe_l2_prefetcher.json) · [共用比较点](../../../manifest/mbist_pipe_l2_prefetcher.json)

当前签名定向回执 `results/20261209T023027Z-28d3ad01` 绑定了本节复核的 fixture、事务、模型、checker、驱动、监视器和样本源码。其请求 seed 为 1，六个 envcheck 节点通过，其中五个绑定真实 DUT。`test_native_snapshot_and_phases` 从调用方的 17 路图样核对全宽输入、掩码高位和复位相位。`test_expected_return_bit_at_same_monitor_comparison[matching]` 与 `[wrong-bit]` 使用相同的原生刺激和采样，错例仅翻转期望返回的最高位，由同一字段比较点拒绝，并在记录观察前退出。该回执的 `functional_groups=0`，六项功能检查点的资格集合为空。历史模型定向回执记录九个 Python 自检 PASS，当前阶段复核这些固定样本，执行由后续模型自检阶段负责。SDK 接口自检的历史原始 FAIL 继续按其独立回执保留。 [当前设施回执](../../../manifest/mbist_pipe_l2_prefetcher.json) · [实际节点](../../../manifest/mbist_pipe_l2_prefetcher.json) · [原生 manifest](../../../manifest/mbist_pipe_l2_prefetcher.json) · [历史模型回执](../../../manifest/mbist_pipe_l2_prefetcher.json) · [历史失败日志](../../../manifest/mbist_pipe_l2_prefetcher.json)

当前生产入口绑零和回复悬空的证据只支持复位后的静态空闲边界。六项未决范围沿用上表和设计规格选择器。控制器及 L2 Prefetcher 集成方通过 `OPEN-CONTRACT`、`OPEN-PARENT` 提供生产许可、采样及回显或读数消费条款。目标集成、wrapper/SRAM 通过 `OPEN-TARGET` 提供输出映射与有效位、真实接受、储存及禁止副作用、响应有效窗和有界终态。SoC/L2 复位及 CDC 集成方通过 `OPEN-RESET` 提供释放、首个合法沿、初始化和在途操作的终态，目标与上游补充各自接受和消费证据。回显、选择与使能、沿后输出值、SRAM 存储效果和端到端复位恢复仍缺独立可执行的产品期望。六项继续为 `open/deferred`，产品判定保持 `INCOMPLETE`。 [生产入口证据](../../../manifest/mbist_pipe_l2_prefetcher.json) · [未决合同及责任方](../design/mbist_pipe_l2_prefetcher.md#风险与未决项)

## 类别与适用结果域

每格引用下方结构化场景。局部完成指有界观察窗口中逐点比较和对账。端到端完成须有相应层的接受、消费或终态证据。标为 `out-of-domain` 的对象超出单 DUT 观察边界，关联功能缺口仍保留。

| 历史或对象 | 本层观察结果域 | 来源或接口交接结果域 |
|---|---|---|
| 当前身份及固定配置 | `planned` IDENTITY-BINDING，静态归属核对 | `planned` IDENTITY-NATIVE，发布、闭包、构建与实际加载链及端口观测。控制器采样和消费超出身份场景 |
| 请求跳变、持续及许可对照 | `gap` INGRESS-ECHO、INGRESS-PERMIT，18 路采样与历史独立性 | `gap` 仍由这两场景承接生产许可、稳定窗及 ack 消费 |
| 先建历史、抑制更新、无操作、连续覆盖 | `gap` CAPTURE-HOLD、CAPTURE-NOOP、CAPTURE-REPLACE，三层更新或保持 | `gap` 这三场景的发射前提及旧使能、读写并发消费依生产者和目标条款 |
| 单选、广播和回显低的延续 | `gap` EGRESS-SINGLE、EGRESS-BROADCAST，同拍分发及旁带 | `out-of-domain` EGRESS-TARGET，wrapper/SRAM 实际接受、禁止额外接受、仲裁、存储副作用和释放 |
| 两地址与异宽负载的截界 | `gap` FIELD-ADDRESS、FIELD-PAYLOAD，导出位及门控 | `gap` 两场景仍承接目标需用位、地址单位及掩码粒度，真实存储效果在 EGRESS-TARGET 取证 |
| 匹配或已采空选择、沿间及换码 | `gap` READ-LIVE、READ-EMPTY，选择、隔离及 256 位结果 | `out-of-domain` READ-CONSUME，wrapper 返回有效与上游绑定身份的消费 |
| 本地复位及恢复 | `gap` RESET-PHASES，四相位、路 0 组合读数与首沿对照 | `out-of-domain` RESET-SYSTEM，系统释放、CDC、初始化及在途操作结局 |

## 定向样本、区分点与结清

下表的样本是待确认前提下的本地观察设计。位图与历史均从输入侧构造。条款确认后冻结合法正样本与单一错误变体，用同一比较路径检查错相位、错路或错位能否被拒绝。错误变体针对 expected 或观测副本，生产域依据仍来自接口合同。

| 场景 | 等价类取样与可区分的错法 | 计划比较点 |
|---|---|---|
| IDENTITY-BINDING、IDENTITY-NATIVE | 静态核对名称、版本、端口、父级接线及配方。加载后核对生成、闭包、编译、实际库与导出端口。用同名异基线、异字节、同型错对端和少一位的快照对照。 | 对 183 个导出逐项比较名、方向、位宽，经导出 wrapper 与父实例对账 17 路，保留精确运行节点。 |
| INGRESS-ECHO、INGRESS-PERMIT | 取 `0→1→1→0` 的候选序列并在相邻沿间改变输入。以先采 `req=0` 的非零历史插入未匹配单选 `req=1`，再对照先前 `req=1` 的同类历史。匹配边界 0/16、未匹配候选 17/31、无请求广播分别判许可，错把回显视为匹配许可、单周期脉冲或组合直通时有不同观察。 | 每沿及沿间稳定点取 `mbist_ack` 与 17 路 `ack`，随同记录 `re/we/selectedOH`。 |
| CAPTURE-HOLD、CAPTURE-NOOP、CAPTURE-REPLACE | 单路与广播分别种入不同的非零旧字段及使能，分别插入撤请求、未匹配单选。无操作候选要使新路由可辨认，操作字段输入也变化。相邻读、写和获准的双使能各给不同地址与负载。这样可区分撤请求误清、无操作误写负载、只更新某一地址或跨拍滞留。 | 先冻结输入和前史，再逐沿核对三层更新。读取所有接收路的字段及沿间保持，逐事件核对变化和保持项。 |
| EGRESS-SINGLE、EGRESS-BROADCAST | 逐路单选覆盖固定路号，全部 17 路同拍采样。比较回显低的历史单路与无请求广播，候选均可旁带全一，两地址和使能分布却不同。匹配广播与已捕获未匹配广播分别观察。逐路签名与非零字段可区分错路、漏路、附加路及旁带误当分发门控。 | 检查 `addr/addr_rd/re/we/ack/selectedOH/array` 和持续导出的负载。目标是否接受或改存储由对应层的独立观测结清。 |
| FIELD-ADDRESS、FIELD-PAYLOAD | 两地址固定为不同的可辨别编码，再分别改变每个截界两侧的位。地址 6/7/9 位，写数据 13/64/100/256 位，掩码 1/4/64 位，阵列 1–5 位；路 9 是 9/9 位地址、13 位数据、1 位掩码、4 位阵列，独立于同为 13 位数据的路 0。错源、偏一裁切、错用路号为阵列、误屏蔽未分发负载须可区分。 | 对照分发与未分发的同拍全字段、换路及负载保持。已全宽字段查最高保留位。 |
| READ-LIVE、READ-EMPTY | 用路 0、1、14、16 代表 13/64/100/256 位，另沿固定映射逐路核身份。不同非零返回图样、未命中扰动、两次命中扰动、单选与广播匹配对照，区分错路、符号扩展、寄存读回、读使能门控和未选数据泄漏。已稳定的匹配历史上暂放未匹配码、抑制采样的未匹配单选，以及真正采入未匹配广播，分别观察；另从空选回到匹配。 | 沿间和换码沿后用同一快照比较全部 17 路输入和上游 256 位输出。空选候选以各路非零数据区分真正读零和恰遇零返回。 |
| RESET-PHASES | 从非零旧历史、旧选路与路 0 不同的读数起步。沿外断言、复位跨沿、释放到首沿前及首沿后分别观察。重建旧历史后给不同首沿命令，对照匹配操作与仅采回显的未匹配候选。区分同步误清、复位期间误采、释放即采、首沿迟采和读数错误归零。 | 四相位同步观察命令全字段、18 路回显及读回。复位期间沿间改变路 0 的数据，确认清历史与读数路径是两个比较对象。 |

阵列 0–16 出现在实现候选的匹配集合，17–31 出现在候选空选择；四个控制位与 0/16/17/31 的 64 个组合来自 RTL2Spec 第 617–627 行的探测计划。生产者许可决定实际合法域，当前未判定的组合、保留码、连续停留长度和双使能仍归 `OPEN-CONTRACT`。定向样本优先隔离采样条件、前史、回显和同拍分发的高风险交叉。逐路身份是有限集合，逐路核对。宽度等价只复用位映射的边界图样，每条路仍核对自身字段。针对 6/7 位地址可考虑位 5/6、6/7 的独立变化，9 位选位 8；写数据在 12/13、63/64、99/100 及位 255，掩码在 0/1、3/4 及位 63，阵列对源中实际存在的截界位和最高保留位采样。变化须落在获准域内。许可尚未证明的高位刺激仅有探针意义，位宽不能定义地址许可或掩码语义。连同变化前的基线图样和零/非零、相异/互补组合，边界样本可辨别常见选路和裁切错误。地址、数据、掩码和所有合法序列的全笛卡尔积仍未证明。

端口观察先对每个计划内沿和沿间稳定点结清所有应变及应保持的字段。本地观察窗口按规定相位结束。逐 UID 的端到端完成需另外依据上游和目标合同，记录实际接受、应有及禁止的副作用、返回和消费身份及在途复位结局。提交本阶段时，场景关联和矩阵状态均为规格记录，实际 checker/模型位置、nodeid、覆盖观察和执行结果由相应阶段建立。后续一致性检查须回查 REQ/CP、场景 ID、矩阵及测试收集与已比较证据。覆盖政策沿用原门槛及必验范围。 [覆盖政策](../../../manifest/mbist_pipe_l2_prefetcher.json)

## 功能覆盖定义与装配约定

`coverage.py` 中每个组由一次实例化的 `MbistCoverage` 管理。通过 `snapshot(dut)` 冻结全部 183 项实际导出端口，Monitor 在同一比较消费路径中调用 `observe(pre, post, rising=True, eligible=...)` 或沿间稳定事件的 `observe(before, after, rising=False, eligible=...)`。`rising` 来自实际时钟事件，`eligible` 由调用方按本事件已有独立合法性及比较依据给出 CP ID。缺证据时可保存诊断快照，功能组不采样。每个组只使用 Monitor 手工采样路径，`groups` 为后续 Execution 装配提供实例集合，不另绑定触发器。辅助自检实例使用 `capture=False` 并用本地 report 核对，不能进入正式功能覆盖。 身份采样使用独立入口 `observe_identity`。它消费经已接受端口表、原生导出/加载与父级绑定比较通过的 XPort 枚举和对端集合。此观察包含两次相同的已绑定端口读出，在构造后没有引脚写入、bootstrap 或时钟沿。

环境 fixture 在已登记 native bootstrap 后取得唯一时钟所有权。一个 Toffee Execution 管理 SignalDriver 和 RisingEdge SamplingMonitor。当前 Picker 包经 XCommClockBackend 读取组合结果时在 SWIG 向量取值中止，证据见 [试跑 stderr](../../../manifest/mbist_pipe_l2_prefetcher.json)。fixture 使用 Toffee MemoryBackend 的相位回调推进真实时钟引脚，并经 `RefreshComb()` 求值同一原生 DUT。沿前、沿间及复位转换另取稳定快照。Agent 首先用 Scoreboard 比较独立输入计划和实际输入快照，再由 Monitor 消费同一对快照。未取得生产者合法性和独立输出比较依据的事件使用空资格集。事务结清摘要保留接受、完成、取消为未知，六个功能 CP 的具体责任沿用设计规格的 OPEN 条目。

| REQ / CP | 覆盖组与实际字段 | 激励入口和相位 | 同一消费路径的计划比较及保留义务 |
|---|---|---|---|
| REQ-IDENTITY / CP-IDENTITY | `identity` 的 observed_port_count、observed_lane_count | IDENTITY-BINDING 核对静态归属。IDENTITY-NATIVE 在登记 fixture 构造后完成两次稳定读出，零沿、零写入。 | 核对发布及提取凭据、构建输入、已加载库及哈希，逐一比较 183 项名字/方向/宽度与 170 个 SRAM 信号的物理对端。正例比较和结清后单次采样，两项负对照只检验比较器。静态场景的资格仍为空。 |
| REQ-INGRESS / CP-INGRESS-CONTRACT | `ingress` 的 req_transition、ack_count、boundary_code、history_joint、permit_joint | INGRESS-ECHO、INGRESS-PERMIT，前一已核对沿的 req、当前 pre 命令、同一 post 的全部 ack，旧驱动范围与旧回显联合分桶，未匹配请求的旧/新回显及无请求广播联合观察 | 比较沿及沿间 18 路回显、使能与旁带；OPEN-CONTRACT、OPEN-PARENT 未关闭 |
| REQ-CAPTURE / CP-CAPTURE-HISTORY | `capture` 的 operation、prior_drive、update_joint、hold_history_joint | CAPTURE-HOLD、CAPTURE-NOOP、CAPTURE-REPLACE，历史单路/广播旧负载及新旧可区分输入，post 的路 16 全宽 wdata、路 1 全宽 wmask 变化 | 全路两地址、使能、旁带、负载和回显应变/保持须另外逐字段比较；联合 bin 记录实际负载差分及单路/广播与抑制输入的区分，OPEN-CONTRACT、OPEN-PARENT、OPEN-TARGET 未关闭 |
| REQ-EGRESS / CP-EGRESS-CONTRACT | `egress` 的 single_lane、drive_extent、ack_drive_joint、selected_extent、broadcast_joint | EGRESS-SINGLE、EGRESS-BROADCAST，post 同拍实际非零地址/使能识别物理路号，18 路回显与实际驱动范围交叉，selectedOH 单独计数，匹配/未匹配广播与实际回显联合分桶 | 按独立逐路映射比较分发及禁止驱动；EGRESS-TARGET 的真实接受、仲裁、提交留在目标层 |
| REQ-FIELD-PRECISION / CP-FIELD-PRECISION | `field_precision` 的 address_boundary、payload_boundary、lane_drive_joint、lane9_field | FIELD-ADDRESS、FIELD-PAYLOAD，同一路有可区分驱动的连续获准沿，单输入位跨截界，对全宽字段查最高保留位；逐物理路对照 driven/quiet | 观察两地址及数据、掩码、阵列的全部导出位。边界取自当前端口宽度，许可与语义由 OPEN-CONTRACT、OPEN-TARGET 承接；目标实际效果另取证 |
| REQ-READ / CP-READ-CONTRACT | `read_return` 的 perturbed_lane、return_width、perturb_effect、lane_effect_joint、drive_effect_joint、selection_history_joint | READ-LIVE、READ-EMPTY，命令保持的单路沿间扰动与输出实际变化/稳定，结合单路/广播实际驱动历史，换码沿上及暂态未采码、实际零结果和恢复观察 | 逐点比较 17 路 rdata 与全 256 位结果；READ-CONSUME 的有效窗口、响应身份及消费有界终态另取证 |
| REQ-RESET / CP-RESET-CONTRACT | `reset` 的 phase、first_edge_class、reset_read_effect | RESET-PHASES，非零旧驱动与负载及异于路 0 的旧路读数，按实际断言、保持沿、释放、首沿及复位期单路返回扰动 | 每相位逐字段比较全端口和读回；RESET-SYSTEM 的 CDC、初始化及在途终态另取证 |

上述联合 bin 采用显式有限组合（输入/回显/历史与实际观察结果），避免无意义全笛卡尔积；它们的正权重目标与其他功能点同为默认 100%。对照 `COVERAGE-POLICY.json`，未更改组、点、联合 bin 的 weight、goal 或命中门槛，无 ignore/exclude。修正 reset_read_effect 的初始分类为 `lane0:changed`、`other:stable`，因为当前场景要求命中路和隔离路分开扰动，不能要求在独立的单路 0 扰动中同时出现稳定和变化。候选码和 bit 边界均属待确认的覆盖义务，后续不能为了达标发未经许可的命令或将覆盖定义提升为 oracle。18 条矩阵状态及 17 场景原始字段继续有效。现有 `MbistAgent._observe` 先对 `MbistMonitor.pair` 生成的同一组冻结帧执行 `MbistChecker.check_plan`，比较成功后才由 Monitor 调用 `MbistCoverage.observe`。当前 checker 只比较设施输入、物理路身份和相位，返回空检查点集合。归属仍需绑定证据。时钟相位须与帧内实际电平一致，复位历史和首沿分桶分别要求已取得相应资格的断言和释放。设施自检使用 `capture=False` 检查局部计数和汇总隔离。后续取得独立条款后，在真实用例中核对比较资格、完成义务及签名功能覆盖 JSON。 [Monitor](../../../manifest/mbist_pipe_l2_prefetcher.json) · [Checker](../../../manifest/mbist_pipe_l2_prefetcher.json) · [覆盖实现](../../../manifest/mbist_pipe_l2_prefetcher.json)

`public-292ba8ef6 / DefaultConfig` 的生产入口在复位后为静态空闲。`CoupledL2.sv:6353–6375` 将 `l2MbistIntf` 的九个命令输入绑零，回显及读数没有接收方。经 `MbistIntfL2.sv:27–37`、`L2Cache.sv:194–218,294–303`、`Prefetcher.sv:490–501,1461–1474,1902–1903` 可追到本 DUT。操作员记录与现场复核的父级和 DUT 字节指纹一致。该证据限定此发行版的生产接线。单元端口探针仍须遵守上述采样资格，六项功能要求及目标与消费义务仍按 OPEN/deferred 跟踪。 [生产入口证据](../../../manifest/mbist_pipe_l2_prefetcher.json)

## 未分类输入与交接

| 缺口 | 关闭材料与承接方 |
|---|---|
| `OPEN-CONTRACT`、`OPEN-PARENT` | MBIST 控制器及 L2 Prefetcher 集成提供准许的编码、组合、历史及稳定窗。回显和读数接收方提供真实消费相位、身份和完成规则。许可未知的刺激保持 `gap/deferred`。 |
| `OPEN-PROVENANCE`、`OPEN-VERIFICATION` | 发布方提供了当前配置的生成参数和闭包原件，支撑登记基线的原生身份对账。全量 RTL 逐文件重现与发布归档的独立验签未纳入此节点。验证方在取得独立功能条款后补六项活动及复位要求的可执行证据。 [生成参数](../../../manifest/mbist_pipe_l2_prefetcher.json) · [闭包提取](../../../manifest/mbist_pipe_l2_prefetcher.json) |
| `OPEN-RESET` | SoC/L2 时钟与复位/CDC 负责人交付拓扑、断言/释放、首个合法沿、初始化和 X/Z 域。控制器与 wrapper 联合对账在途操作的取消、恢复或完成。 |
| `OPEN-PROVENANCE`、`OPEN-VERIFICATION` | 生成/发布方提供配置、工具、完整 RTL 生成及闭包提取回执。现有原生构建与签名设施自检已绑定当前输入和原生包。验证方在取得独立功能条款后补功能执行，以对应签名结果复核覆盖和交付。 |

## 结构化场景与矩阵

```yaml
kind: verification
dut: mbist_pipe_l2_prefetcher
behavior_matrix:
- scenario: IDENTITY-BINDING
  outcome: 派工及当前闭包静态归属
  status: planned
- scenario: IDENTITY-BINDING
  outcome: 控制器采样与消费事件
  status: na
  reason: 此场景核对静态归属和结构，处于上电与命令发射之前。事务义务由 INGRESS-ECHO、INGRESS-PERMIT 和 READ-CONSUME 承接。
- scenario: IDENTITY-NATIVE
  outcome: 完整生成与实际原生执行归属
  status: planned
  reason: 按发布原件核对本基线的完整 RTL 生成参数、闭包、登记构建与实际加载，端口与对端以已接受端口表及固定父实例核验。仅限当前原生身份。
- scenario: INGRESS-ECHO
  outcome: 请求上升、持续和下降在 18 路可见
  status: gap
  reason: OPEN-CONTRACT 与 OPEN-PARENT 缺许可历史、采样稳定窗和回显消费定义。由控制器与回显接收方确认后补比较。
- scenario: INGRESS-PERMIT
  outcome: 回显采样与命令激活分离
  status: gap
  reason: OPEN-CONTRACT 与 OPEN-PARENT 缺匹配边界、未匹配单选、无请求广播等合法编码与回显含义。由控制器和接收方给定许可及消费规则。
- scenario: CAPTURE-HOLD
  outcome: 抑制激活后的请求、控制与负载三层保持对照
  status: gap
  reason: OPEN-CONTRACT、OPEN-PARENT 与 OPEN-TARGET 缺撤请求、未匹配与旧使能消费规定。控制器和 wrapper 须确认保持期及目标行为。
- scenario: CAPTURE-NOOP
  outcome: 无操作激活更新控制且保留负载的对照
  status: gap
  reason: OPEN-CONTRACT 与 OPEN-TARGET 尚未规定无操作激活的许可、路由和字段保持，以及无使能对目标的含义。由生产者与目标负责人确认。
- scenario: CAPTURE-REPLACE
  outcome: 连续读、写及条件性双使能的分层覆盖
  status: gap
  reason: OPEN-CONTRACT、OPEN-PARENT 与 OPEN-TARGET 缺背靠背和双使能许可、字段更新、同址仲裁及有界终态。由生产者、接收方及 wrapper 确认。
- scenario: EGRESS-SINGLE
  outcome: 逐路单选与同拍应有及禁止的分发
  status: gap
  reason: OPEN-CONTRACT 与 OPEN-TARGET 缺 17 路的合法阵列码域、目标映射和旁带解释。由生产者、L2 目标集成及 wrapper 确认。
- scenario: EGRESS-BROADCAST
  outcome: 广播与回显低的历史单路对照
  status: gap
  reason: OPEN-CONTRACT 与 OPEN-TARGET 缺广播码域、无请求广播、历史延续及旁带消费条款。由 MBIST 控制器、L2 目标集成与 wrapper 确认。
- scenario: EGRESS-TARGET
  outcome: 目标接受、仲裁、存储副作用及有界终态
  status: out-of-domain
  reason: 单 DUT 只导出目标驱动和接收 rdata，观察不到真实接受、仲裁与存储提交。由 L2 目标集成及 wrapper/SRAM 按 OPEN-TARGET 在目标层取证，REQ-EGRESS 保持 OPEN。
- scenario: FIELD-ADDRESS
  outcome: 两地址各自取源、截界及分发门控
  status: gap
  reason: OPEN-TARGET 缺读写地址映射、单位、有效位及范围，OPEN-CONTRACT 缺前态与高位激励许可。由生产者和目标 wrapper 确认。
- scenario: FIELD-PAYLOAD
  outcome: 异宽数据、掩码与阵列字段及路 9
  status: gap
  reason: OPEN-TARGET 缺需用位、掩码粒度、阵列局部编码和高位需求，OPEN-CONTRACT 缺高位图样许可。由目标集成、wrapper/SRAM 与控制器提供。
- scenario: READ-LIVE
  outcome: 匹配及广播匹配的逐路身份、组合隔离和异宽扩展
  status: gap
  reason: OPEN-PARENT、OPEN-TARGET 与 OPEN-CONTRACT 缺读源映射、读宽及有效位、许可历史、返回/消费相位。由控制器、wrapper 和消费者补齐。
- scenario: READ-EMPTY
  outcome: 真实已采空选择、未被采入的码及恢复
  status: gap
  reason: OPEN-CONTRACT 缺未匹配/保留码与广播历史许可。OPEN-PARENT、OPEN-TARGET 缺空选和恢复的结果与消费条款，由控制器、wrapper 和接收方确认。
- scenario: READ-CONSUME
  outcome: 响应有效、身份与上游实际消费
  status: out-of-domain
  reason: 单 DUT 无返回有效、事务 ID 或消费事件。由 wrapper 与 MBIST 消费者依 OPEN-PARENT、OPEN-TARGET 在各自接口补证，REQ-READ 保持 OPEN。
- scenario: RESET-PHASES
  outcome: 沿外断言、复位跨沿、释放至首沿前及首沿后
  status: gap
  reason: OPEN-RESET 与 OPEN-TARGET 缺断言、保持、释放、首个合法沿、复位期读回和旧操作处置条款。由 SoC/L2 集成、控制器和 wrapper 确认。
- scenario: RESET-SYSTEM
  outcome: 系统复位释放、CDC、初态及在途操作处置
  status: out-of-domain
  reason: 本地 clock/reset 无系统拓扑、目标提交或上游消费状态。SoC/L2 复位/CDC、控制器及 wrapper 按 OPEN-RESET、OPEN-TARGET 提供集成闭环，REQ-RESET 保持 OPEN。
scenarios:
- id: IDENTITY-BINDING
  requirement: REQ-IDENTITY
  stimulus: 验证侧在构建前使用登记的工程和配方，核对派工、当前接受清单、DUT 源副本、端口清单与当前父级记录。无时钟或命令激励。
  expected: 对象和模块 ID、top、基线和配置、闭包指纹、183 项端口及 17 路物理对端与登记一致。
  oracle: 静态归属以 inputs/context/assignment.md#L3-L10 和 ut_project/results/input_inventory.json 为约束，以接受的端口表及当前绑定记录核对结构。REQ-IDENTITY
    依据仍为 inferred。
  completion: 按 CP-IDENTITY 逐项对账名称、版本、字节和连接。独立记录各来源并比较，包括拒绝同名异基线或异指纹的对照。此场景结清静态核对。
  status: active
- id: IDENTITY-NATIVE
  requirement: REQ-IDENTITY
  stimulus: 以登记 pytest fixture 构造实际 native DUT，复用登记构建。bootstrap 前零沿零写入，对 XPort 两次稳定读出。
  expected: 当前派工的生成版本、闭包字节、编译输入、产物哈希及进程实际加载路径一致。183 个端口的名称、方向、位宽及 17 路全部物理对端逐项匹配。
  oracle: 已接受 RTL2Spec 端口表、派工和登记配方给出身份预期。发布方 source.json、BUILD-PARAMETERS.json、binding.json 及固定父级接线支持当前基线的结构映射。REQ-IDENTITY
    保持 inferred。
  completion: tests/test_identity.py::test_loaded_native_identity 逐项核对加载链和稳定读出。逐字段比较拒绝路 16 错对端和 256 到 255 位截窄。成功后仅采一次 CP-IDENTITY，绑定精确
    nodeid、seed 和签名回执。产品义务仍 OPEN。
  status: active
- id: INGRESS-ECHO
  requirement: REQ-INGRESS
  stimulus: 上游 MBIST 生产方经 Prefetcher bd_* 送 mbist_req/all/array/readen/writeen。已知复位及许可的非零控制历史后，沿前稳定发送请求 0→1→1→0，并在两沿间单改 req
    观察传播。
  expected: 候选观察为 18 路电平仅随沿采样变化，连高应分别归属相邻采样点。正确的生效沿和保持窗依独立采样条款。
  oracle: 待控制器与 L2 接口负责人提供当前基线的采样及 ack 条款，结合冻结的沿前请求历史。P-SAMPLE 仅定位候选。
  completion: 按 CP-INGRESS-CONTRACT 冻结 pre、post 和沿间快照，对账 bd_* 接收的 mbist_ack 和 17 个 childBd 所收 ack，并记录同拍 re/we/selectedOH。实际消费由上游与相关目标按条款在其观察窗对账。
  status: deferred
  reason: OPEN-CONTRACT 与 OPEN-PARENT 缺许可历史、采样稳定窗和回显消费定义。由控制器与回显接收方确认后补比较。
- id: INGRESS-PERMIT
  requirement: REQ-INGRESS
  stimulus: MBIST 生产方通过 bd_* 在沿前给 req/all/array/readen/writeen。候选在已知非零单路历史先撤 req 建立低回显，再给 req 高、all 低的未匹配请求，对照旧回显已高的同类历史、边界
    0/16 和无请求广播。17/31 与这些组合的许可待确认。
  expected: 候选中未匹配单选可改 18 路回显且保留旧控制和负载，无请求广播可更新分发并保持回显低。可用低回显起点区分回显重采和旧高值保持。
  oracle: 等待生产者许可表、回显规则及接收方定义。原文 621–627 行讨论的组合用于定位探针。
  completion: 按 CP-INGRESS-CONTRACT 在同一个沿后稳定点观察所有回显和 17 路使能、旁带及历史字段，区分匹配、回显与激活。上游按获准事件对账回显消费，无消费证据时功能缺口仍保留。
  status: deferred
  reason: OPEN-CONTRACT 与 OPEN-PARENT 缺匹配边界、未匹配单选、无请求广播等合法编码与回显含义。由控制器和接收方给定许可及消费规则。
- id: CAPTURE-HOLD
  requirement: REQ-CAPTURE
  stimulus: MBIST 生产方经 bd_* 依次建立可区分的非零单路和广播历史。各自重建前态后，在上升沿前分别给撤请求和未匹配单选候选，改变 mbist_addr/addr_rd/be/indata 与当前控制，且保持复位无效。
  expected: 候选为沿后独立采 req，控制及四个负载保持，旧路由和使能仍可见。撤请求和未匹配前态分别对账，区分错误清除、错误替换及只剩回显的模型。
  oracle: 等待控制器许可与保持表、目标 wrapper 旧控制和旧负载消费条款。P-CAPTURE 只用于给对照定位。
  completion: 按 CP-CAPTURE-HISTORY 逐沿比较 18 路 ack 和 17 路两地址、re/we、wdata/wmask/array/selectedOH 的应变与应保持项目。旧驱动是否形成额外操作，须在 wrapper
    按操作身份及接受窗核对。
  status: deferred
  reason: OPEN-CONTRACT、OPEN-PARENT 与 OPEN-TARGET 缺撤请求、未匹配与旧使能消费规定。控制器和 wrapper 须确认保持期及目标行为。
- id: CAPTURE-NOOP
  requirement: REQ-CAPTURE
  stimulus: 上游经 bd_* 先建立有操作的非零旧历史，再在获准的上升沿前给不同阵列或广播控制、两使能为低且两地址与数据掩码均不同的候选。
  expected: 候选为路由可变化，两使能清零，四个操作字段仍由旧历史导出。新路地址及未分发路仍导出的切片须有可辨别的旧值。
  oracle: 等待独立无操作编码、分层更新及目标适用条款。旧字段从先前冻结的输入取值，候选来源 P-CAPTURE。
  completion: 按 CP-CAPTURE-HISTORY 观察沿前与沿后全 17 路及回显并核对保留与更新，随后用已许可的操作区分恢复替换。目标未接受或无存储副作用须由 wrapper 按合同核验。
  status: deferred
  reason: OPEN-CONTRACT 与 OPEN-TARGET 尚未规定无操作激活的许可、路由和字段保持，以及无使能对目标的含义。由生产者与目标负责人确认。
- id: CAPTURE-REPLACE
  requirement: REQ-CAPTURE
  stimulus: 在已知复位与许可历史之后，MBIST 生产方通过 bd_* 在相邻获准沿分别送读、写和获准时的双使能，mbist_addr/addr_rd/be/indata 分别带不同图样，并在沿间改变命令以区分提前透传。
  expected: 候选为各激活操作沿独立替换路由、使能及全部四个字段，回显可持续为高。读及写分别用来区分只更新对应地址或跨拍混合数据的错法。
  oracle: 等待读写许可、保持及更新条款，配合冻结的逐沿输入和逐路字段表。RTL2Spec 629–639 行仅定位候选。
  completion: 按 CP-CAPTURE-HISTORY 逐沿结清三层采样及全 17 路字段，比较沿间保持。端到端按实际接受身份对账读、写及条件性双操作的冲突、提交和响应。
  status: deferred
  reason: OPEN-CONTRACT、OPEN-PARENT 与 OPEN-TARGET 缺背靠背和双使能许可、字段更新、同址仲裁及有界终态。由生产者、接收方及 wrapper 确认。
- id: EGRESS-SINGLE
  requirement: REQ-EGRESS
  stimulus: 已知复位或有区分力的旧路由后，上游经 bd_* 送合法表对应的阵列码、单选控制、使能及非零两地址。按 17 个物理路号分别由该表选取匹配候选，沿前稳定并记录。
  expected: 对应的分发路与其他 16 路的 addr/addr_rd/re/we 可用非零图样区分。候选为同拍仅一条分发路，selectedOH、ack、array 各按其自己的条款检查。
  oracle: 待取得逐路阵列到目标的独立映射及门控、旁带和接受条款。childBd 接线用于固定物理身份。
  completion: 按 CP-EGRESS-CONTRACT 在 post 同时冻结 17 路控制与字段，逐路核对应有与禁止驱动及路号。目标实际接受另按 EGRESS-TARGET 取证。
  status: deferred
  reason: OPEN-CONTRACT 与 OPEN-TARGET 缺 17 路的合法阵列码域、目标映射和旁带解释。由生产者、L2 目标集成及 wrapper 确认。
- id: EGRESS-BROADCAST
  requirement: REQ-EGRESS
  stimulus: 建立非零单路历史后，MBIST 生产方在 bd_* 送 req 与 all 皆低的延续候选，另外从可辨别历史送匹配和未匹配广播候选，各自对照 req 高低。沿前同步带两地址和获准使能。
  expected: 候选中历史单路与 req 低的广播均可见 17 路 selectedOH 为一，驱动分别保留单路、分发全 17 路。以两地址和使能检出旁带误当分发条件、漏路、额外路或错用实时命令。
  oracle: 等待独立广播、旁带及历史消费规则，P-SPREAD 仅定位可观察差异。
  completion: 按 CP-EGRESS-CONTRACT 在同一 post 点逐路比较 addr/addr_rd/re/we/selectedOH/ack/array，检查应有及禁止的变化。目标接受及有界终态交由 EGRESS-TARGET。
  status: deferred
  reason: OPEN-CONTRACT 与 OPEN-TARGET 缺广播码域、无请求广播、历史延续及旁带消费条款。由 MBIST 控制器、L2 目标集成与 wrapper 确认。
- id: EGRESS-TARGET
  requirement: REQ-EGRESS
  stimulus: 集成层由控制器经 bd_* 发获准命令，目标 wrapper 在各自 childBd 按独立接收相位消费相应的驱动。覆盖获准的同址、并发及禁止额外接受的对照。
  expected: 按目标合同确定各路接受、仲裁、读写提交、掩码作用、保持和释放结果，并约束未经许可的副作用。
  oracle: 待提供的逐路 wrapper/SRAM 接口、仲裁与存储合同，结合外部接受和提交事件。
  completion: 由目标层按 CP-EGRESS-CONTRACT 对账每项操作身份的要求及禁止接受、存储改变或保持及有界终态。
  status: out-of-domain
  reason: 单 DUT 只导出目标驱动和接收 rdata，观察不到真实接受、仲裁与存储提交。由 L2 目标集成及 wrapper/SRAM 按 OPEN-TARGET 在目标层取证，REQ-EGRESS 保持 OPEN。
- id: FIELD-ADDRESS
  requirement: REQ-FIELD-PRECISION
  stimulus: 在已知历史后，MBIST 生产方通过 bd_* 分别改变 mbist_addr 和 mbist_addr_rd，各用不同非零图样。对 6/7/9 位目标分别选许可的截界前后位，另冻结同一对地址作换路和未分发对照，含 9
    位路 0 和路 9。
  expected: 候选为各路两地址分别从对应采样源导出，分发的地址可见，未分发两地址为零。独立条款须定义保留精度、是否应截和目标实际解码单位。
  oracle: 等待 wrapper/SRAM 逐路读写地址映射、有效域和消费规则。当前端口宽度表与 P-SLICE 只用于选择比较位置。
  completion: 按 CP-FIELD-PRECISION 在 post 同时比较全部 17 路两个整字段，并以换源、换路和保持窗口区分。由目标对账地址解码及禁止访问的位置。
  status: deferred
  reason: OPEN-TARGET 缺读写地址映射、单位、有效位及范围，OPEN-CONTRACT 缺前态与高位激励许可。由生产者和目标 wrapper 确认。
- id: FIELD-PAYLOAD
  requirement: REQ-FIELD-PRECISION
  stimulus: MBIST 生产方经 bd_* 送 mbist_indata/be/array，按 13/64/100/256 位数据、1/4/64 位掩码和 1–5 位阵列选获准的截界及全宽最高位。建立非零旧负载，再取换路/未分发对照。路
    9 独立对照 13 位数据、1 位掩码和 4 位阵列，与两条 9 位地址关联。
  expected: 候选为 wdata/wmask/array 按各自采样字段的相应位导出且未分发路仍可见非零切片。需要高位、编码不同或掩码粒度不同均由独立目标条款决定。
  oracle: 等待逐路字段单位和映射、掩码效果、需保留高位与阵列含义合同。P-SLICE 和绑定表提供观察点，阵列期望从已采输入和合同推出。
  completion: 按 CP-FIELD-PRECISION 在同一沿后冻结全 17 路全字段，检查各截界及保持；目标层观察应改与应保持的存储位置。消费者需要但未导出的位继续留 OPEN。
  status: deferred
  reason: OPEN-TARGET 缺需用位、掩码粒度、阵列局部编码和高位需求，OPEN-CONTRACT 缺高位图样许可。由目标集成、wrapper/SRAM 与控制器提供。
- id: READ-LIVE
  requirement: REQ-READ
  stimulus: MBIST 生产方经 bd_* 先在获准上升沿建立匹配历史，固定后由各 childBd 对端在沿间驱动不同的 toSRAM_i_rdata。先扰动未命中路，再于同一对时钟沿间两次改命中路。选择路 0/1/14/16 代表四宽并分别核验
    17 路身份，另对照匹配广播、获准的无操作及换码。
  expected: 组合候选为仅命中路反映至 mbist_outdata，13/64/100 位各有 243/192/156 个高位零，256 位全宽保留。候选读回独立于广播和读使能。按合同确定真正有效窗口与高位。
  oracle: 等待目标与上游提供独立返回源、响应有效位及消费条款，expected 由冻结的逐路输入和独立映射产生。P-LIVE 只定位候选。
  completion: 按 CP-READ-CONTRACT 于每个沿间稳定点及换码 post 冻结 17 路返回和 256 位输出，检查匹配扰动、未命中隔离及当沿换路。上游消费和有界终态依 READ-CONSUME。
  status: deferred
  reason: OPEN-PARENT、OPEN-TARGET 与 OPEN-CONTRACT 缺读源映射、读宽及有效位、许可历史、返回/消费相位。由控制器、wrapper 和消费者补齐。
- id: READ-EMPTY
  requirement: REQ-READ
  stimulus: 从获准的匹配历史出发，MBIST 生产方经 bd_* 沿间暂放未匹配码，再对照未匹配单选能否被采入。另在许可时以广播在沿上建立 17/31 的已采未匹配历史，从各 childBd 给非零不同的 rdata，分别扰动并换回匹配历史。
  expected: 候选中未被采入的码保留原读源。真正已采空选择可与全路广播分发共存，mbist_outdata 候选为零并隔离所有目标变化；换回匹配后取对应输入。空选语义和码域以独立条款为准。
  oracle: 等待控制器、目标及上游的独立码域、采样与空选合同。RTL2Spec 657–663 行用于定位候选空选和非空对照。
  completion: 按 CP-READ-CONTRACT 对账沿间、未匹配单选沿后、已采空选择及恢复统一快照，比较全 256 位并记录此前真实采样历史。只有上游独立证据可结清其消费义务。
  status: deferred
  reason: OPEN-CONTRACT 缺未匹配/保留码与广播历史许可。OPEN-PARENT、OPEN-TARGET 缺空选和恢复的结果与消费条款，由控制器、wrapper 和接收方确认。
- id: READ-CONSUME
  requirement: REQ-READ
  stimulus: 目标 wrapper 在约定延迟及窗口经对应 childBd 返回 rdata，上游经 bd_* 接收 mbist_outdata。集成实验从已接受读操作开始并让非目标返回可区分。
  expected: 按独立合同确定有效结果、错路或额外响应的禁止条件和消费相位。将上游消费同实际已接受的读操作关联。
  oracle: 等待 wrapper 返回与 MBIST 消费合同，使用目标接受、有效返回和上游消费观测。
  completion: 按 CP-READ-CONTRACT 以端到端操作身份对账应有、额外或缺失的返回和消费，以及有界完成。
  status: out-of-domain
  reason: 单 DUT 无返回有效、事务 ID 或消费事件。由 wrapper 与 MBIST 消费者依 OPEN-PARENT、OPEN-TARGET 在各自接口补证，REQ-READ 保持 OPEN。
- id: RESET-PHASES
  requirement: REQ-RESET
  stimulus: Prefetcher 给实例 clock/reset。先由 MBIST 生产方经 bd_* 建立非零两地址、负载、使能及非路 0 选择，目标侧给旧路和路 0 不同读数。沿外断言高电平，带变更命令保持跨沿，再沿外释放。各自重建历史后，在首沿对照获准的匹配操作与未匹配单选候选。
  expected: 候选为沿外即清历史、保持期命令受抑、释放自身不采样、首沿按许可替换或只采回显。清历史后 18 路回显、地址及使能和负载皆零，旁带可全一，读数仍组合反映路 0。首沿判据及在途操作结局待独立条款。
  oracle: 等待独立 SoC/L2 复位与本地接口条款确认固定值、相位、首沿及读回语义，P-RESET 与 P-LIVE 仅指导观察。
  completion: 按 CP-RESET-CONTRACT 逐相位对账 reset/clock 与所有命令输出、18 路回显、17 路目标输出和 256 位读回。沿间验证路 0 读数扰动，另检查恢复操作的旧历史义务。跨域与在途终态由 RESET-SYSTEM
    取证。
  status: deferred
  reason: OPEN-RESET 与 OPEN-TARGET 缺断言、保持、释放、首个合法沿、复位期读回和旧操作处置条款。由 SoC/L2 集成、控制器和 wrapper 确认。
- id: RESET-SYSTEM
  requirement: REQ-RESET
  stimulus: 在系统批准的时钟和复位拓扑中从在途状态发起断言、同步释放与后续命令。单独在适用构建配置核验上电、初始化和 X/Z 域。
  expected: 按确认的跨域和恢复规则确定各接口释放与首个合法沿，区分已接受操作取消、完成或恢复，观察应有及禁止的副作用。
  oracle: 等待 SoC/L2 复位拓扑、同步规则、初始化及在途处置的独立合同与对应层观测。
  completion: 按 CP-RESET-CONTRACT 在集成层串起释放、首个合法命令和每项在途操作的允许终态及恢复时限。
  status: out-of-domain
  reason: 本地 clock/reset 无系统拓扑、目标提交或上游消费状态。SoC/L2 复位/CDC、控制器及 wrapper 按 OPEN-RESET、OPEN-TARGET 提供集成闭环，REQ-RESET 保持 OPEN。
```
