

# decoupled2_l_credit 验证规格

## 范围与证据边界

本规格对应固定实例 `dut:l2/decoupled2_l_credit`，配置、输入摘要和端口/位段对账见设计主规格。当前唯一执行边界是叶端 `Decoupled2LCredit`。请求生产者角色驱动 `io_in_valid` 与 29 个 `io_in_bits_*` 输入，父级角色驱动 `io_state_state`，信用返回端角色驱动 `io_out_lcrdv`。本层接收端观察 `io_in_ready`，链路发送侧观察 `io_out_flitpend`、`io_out_flitv` 与 `io_out_flit[161:0]`。没有导出的目标 ready、远端接受、响应、取消或错误端口。

启动输入 `INPUT-PROVENANCE.json`、`INPUT-PROVENANCE.md`、`inputs/rtl2spec/*` 和设计原文由设计规格及其行索引记录。验收回执的范围是文档，不是协议、仿真或硬件正确性。设计原文、质量复核和 RTL 来自同一份 RTL2Spec 语义链，不能独立确认其描述的信用算法、字段语义或时序。故 `P-READY`、`P-POOL`、`P-FLIT`、`P-RESET` 保持 inferred，四个 OPEN 保持 open。

可以独立核验的验证设施性质限于输入计划与实际驱动相等、固定端口/位宽读取完整、身份账本不从 DUT 输出推导、预期账本不读取 DUT 输出，以及比较器能拒绝人为注入的错沿、错净额、字段互换、高位丢失、多发和旧值冒充新发送。它们只证明设施路径，不能证明信用规则、CHI 字段正确性或系统消费。凡候选期望来自设计规格/RTL 派生规则，均标为 characterization，不能作为独立 oracle。无执行记录的项目保持规划状态，不在本阶段填 pass/fail。

## 事务与采样约定

一份信用的单位是一次本地信用流入/发送记账事件，不等同于协议额度。请求身份由测试侧在生产者输入历史中分配，独立于 12 位 `txnID` 字段。普通请求的局部接受事件定义为非复位上升沿前稳定的 `io_in_valid && io_in_ready`。同沿登记在该上升沿后组合/寄存传播稳定时观察 `io_out_flitv` 和完整载荷。逐字段比较使用设计规格端口表列出的 29 个字段和物理位段，比较器不从 `io_out_flit` 反解身份。

CreditAgent 的事务入口仅接受完整 `Request`、`CycleStimulus` 和调用侧 `WindowExpectation`。具名请求字段按端口表精确匹配 29 个名字，拒绝未知/缺失字段并逐字段检查无符号宽度；状态限二位，信用输入为 bool，UID 是非负整数且同一历史不可重复发射。每次调用只记录本轮 `offered`，由沿前握手判定 `accepted`，沿后有效载荷判定 `registered`；本地 `completed` 仅在被比较的接受和完整载荷同时成立时登记。测试按固定计划预置 reset、状态、信用、字段和 expected，不从 actual 派生期望。有限结清只检查已接受 UID 与完成账本相等，以及所有发射义务已完成或显式取消，不自动驱动时钟、填补响应或声称父级终态。

二值输入及有效字段在采样沿前稳定。组合状态对照在两沿之间变更状态并等待稳定后观察 ready。异步复位使用远离上升沿的断言和释放窗口，等待传播稳定后采控制信号。复位与时钟同刻、上电未知态及四态传播不由二值窗口推断。普通事件、空 flit、静默和异步窗分别记录，不能把载荷为零当作空 flit 识别依据。

计划完成义务以预先确定的有限窗口为界。每个普通输入身份须对应恰好一次接受和一次同沿登记，全 29 字段逐项比较并按序结清；每个阻塞沿须确认无接受及无登记；无请求的空/静默窗口逐沿分类；信用历史须由输入事件账本与预定发送账本结算，窗口结束再检查额外发送。窗口长度只证明本地安全性，不声称系统进展。实际远端接收和响应义务由父级/对端负责。


## 阶段 10 参考模型与自检入口

`model.py` 将阶段 9 的 `CycleStimulus` 和调用侧的 `WindowExpectation` 绑定到不可变的 `PlannedWindow`。调用环境前构造 `ReferencePlan`，冻结窗口、输入身份及整段事件预期。适用范围为 `public-292ba8ef6 / DefaultConfig` 的 TXREQ 叶端、二值稳定窗与当前 `CreditAgent`。计划从 edge 0 的异步复位断言开始。每次 `cycle` 增加一个上升沿编号，`set_reset` 在上一沿编号上记录断言或释放，沿用该时刻的输入。模型状态只来自计划中的复位转换、沿号和生产者请求历史。

| 来源 | 可检查的 expected | 适用域 |
| --- | --- | --- |
| 阶段 9 事务/采样 API 与冻结的输入历史 | 身份、字段稳定性、顺序、逐沿输入事件；`WindowEvents` 对账能区分错沿、信用脉冲误入账及 UID 多记、漏记、错记。 | UID 由生产者分配。12 位 `txnID` 只是请求字段，允许测试侧以不同 UID 固定相同 `txnID`。授信粒度是一个上升沿采到的二值 `lcrdv`，包括复位保持沿；异步窗没有信用采样。 |
| 调用前显式声明的局部事务义务 | `hold` 允许在指定沿拒绝，须保持同一 UID 和全字段以供后续接受；`accept` 要求该沿前握手且沿后登记的 162 位值已比较。同一 UID 仅结清一次。复位断言仅可显式取消已提出而未接受的 UID。计划末尾须无待结 UID。 | 这些是当前叶端设施的有限窗口约束。无实时准入算法、余额、额度或跨复位信用同步模型。取消只结清本地 offer，系统在途终态仍由集成层承接。 |
| 设计主规格 `P-READY/P-POOL/P-FLIT/P-RESET` 对应的 RTL2Spec 同源规则 | 固定 `WindowExpectation` 的 ready、pending、valid、原始载荷/位段和局部序列均为 characterization。 | 生产状态许可、信用生效/回绕、空 flit、控制复位及无效载荷保持均无独立算法或字段语义依据。稳定等待窗口可设 `flit=None` 省略无效载荷比较。 |

后续 model fixture 可在首个环境调用前构造 `ReferencePlan`，逐窗将 `stimulus` 和 `characterization` 传给 `CreditAgent.cycle`，复位窗调用现有 `set_reset`。`CreditChecker` 仍负责两相位输入、控制及载荷比较。fixture 从成功比较后的真实采样记录和 checker 结清事件构造 `WindowEvents`，以 `ReferencePlan.reconcile` 核对完整、有序的回执，并调用 agent 的 `finish` 验证实际义务。回执的 offered/accepted 由采样的输入 UID 和沿前握手得到，completed 须有同沿登记与比较成功，取消从实际本地取消记录取得。回执不从 expected 复制。模型自检使用固定软件回执，待接入的 `@pytest.mark.modelcheck` 与 DUT 运行分别记证据。

正控制采用阶段 9 固定请求 A（UID 23，`txnID=0`，`qos=5`，`addr=(1<<47)|1`，`rsvdc=9`，其余字段为零）和请求 B（UID 24，沿用 A 的 `txnID`，仅将 `qos` 改为 6）。两次普通发送的固定物理载荷分别为 `(9<<158)|(1<<119)|(1<<72)|5` 和 `(9<<158)|(1<<119)|(1<<72)|6`，仅作为 characterization。复位窗与复位保持沿采用阶段 9 的 RESET。其余边沿均用 state=2、pending=True，ready/valid 在 hold 与末尾静默为 False，在 accept 为 True。

| 窗口 | 冻结的输入与义务 | 独立固定回执，按 credit / offered / accepted / completed 列出 |
| --- | --- | --- |
| assert 0 | 断言复位 | — / — / — / — |
| edge 1 | 复位保持，默认输入 | 0 / — / — / — |
| release 1 | 释放复位 | — / — / — / — |
| edge 2 | 授信脉冲与 A，hold | 1 / 23 / — / — |
| edge 3 | 授信脉冲与 A，accept，同沿同时有流入与本地完成 | 1 / 23 / 23 / 23 |
| edge 4 | 无授信脉冲，B，accept | 0 / 24 / 24 / 24 |
| edge 5 | 无授信脉冲，无请求，静默 | 0 / — / — / — |

每个错误对照单独从正控制修改，预期拒绝点如下。表中 0、1 对应回执 bool，破折号对应 None，全组 cancelled_uid 为 None。

| 单一改动 | 应触发的判据 |
| --- | --- |
| 将 edge 3 回执的沿号改为 2，其余字段保持 | `reconcile` 在第 5 窗拒绝错沿；不能只按完成 UID 总数核对。 |
| 将 edge 3 回执的 credit 改为 False，模拟收到与发出同沿时错误漏记流入 | 同窗脉冲不符；不会从发送成功反算 DUT 余额。 |
| 将 edge 4 回执的 completed UID 改为 23，模拟按相同 `txnID` 关联到 A | 在第 6 窗拒绝 UID 误配；A 的一次完成不能替代 B。 |
| 在 edge 3 计划中将仍持有的 A 的 `qos` 改为 6，UID 保持 23 | 构造计划时拒绝 held UID 字段变化。 |
| 只翻转 edge 4 固定载荷的 bit 158，输入和回执保持 | 后续设施对照由阶段 9 原有 checker 在同窗拒绝 `flit` 不符；这个对照验证比较路径。 |
| 删除最后一窗回执或额外追加一次已有回执 | 按有限计划的窗口数拒绝遗漏或重复。 |

`OPEN-PROTOCOL-01` 由接口负责人提供独立版本化字段、状态许可与信用合同，`OPEN-PARENT-01` 由父级和对端补消费者采样、响应和跨复位在途终态，`OPEN-RESET-01` 由复位与集成负责人补系统复位合同及四态观察。四条 `P-*` 维持 inferred。模型 fixture、自检及之后的实际执行证据继续由 `OPEN-EXEC-01` 承接。阶段 10 无新增 DUT 运行。当前定向记录、历史失败及证据边界见 环境审阅 (归档路径：`../../reviews/decoupled2_l_credit-environment-review.md`)。

## 行为矩阵

矩阵逐格覆盖设计合同的八项要求及十三个检查点。所有本轮相关状态均为计划或 gap，没有运行结果。正权重功能 group、point、cross 默认目标 100%；原生 line/branch/toggle 目标分别为 99/99/90%，遵循 `COVERAGE-POLICY.json`。覆盖目标不改变场景合法性或 oracle 证据状态。

| 行为族 × 结果域 | 普通/准入 | 信用记账 | 普通/空/静默发送 | 复位/恢复 | 外层完成 |
| --- | --- | --- | --- | --- | --- |
| G-READY / P-READY | gap：CK-READY；独立状态许可和 producer 保持合同缺失 | gap：CK-COVER-WAIT；首信用生效沿候选诊断 | na：本族不定义载荷字段判据，发送由 G-FLIT 覆盖 | gap：CK-RESET-RECOVER 关联首信用恢复 | gap：OPEN-PARENT-01 缺父级采样和完成合同 |
| G-POOL / P-POOL | na：准入响应见 G-READY | gap：CK-POOL、CK-POOL-WRAP；单位及规则来自 inferred，额度/许可未确认 | gap：普通、空发送均消费的候选记账需独立信用规则 | gap：复位清余额候选与无补信用探针 | gap：OPEN-PROTOCOL-01 缺真实授还/回绕适用域 |
| G-FLIT / P-FLIT | na：字段不改变输入握手判据的独立合同待确认 | gap：发送扣减交 G-POOL | gap：CK-FLIT、CK-FLIT-EMPTY、CK-FLIT-QUIET；协议字段/空语义与消费者精度未确认 | gap：复位期间消费者屏蔽由 OPEN-RESET/PARENT 承接 | gap：OPEN-PARENT-01 无远端接受和响应观察 |
| G-RESET / P-RESET | gap：异步清零和释放候选可做端口观察 | gap：CK-RESET 与 CK-RESET-RECOVER；复位内流入为诊断 | gap：无效窗载荷门控及同刻四态未证明 | gap：稳定异步清零、无补信用与补信用恢复 | gap：OPEN-RESET-01、OPEN-PARENT-01 缺系统合同 |
| G-PROTOCOL / OPEN-PROTOCOL-01 | gap：状态轨迹/准入合法性未知 | gap：额度、回绕和并发许可未知 | gap：字段语义、空 flit 规则未知 | gap：信用/状态复位规则未知 | deferred：协议及接口负责人提供当前版本合同后逐项裁定 |
| G-PARENT / OPEN-PARENT-01 | gap：真实 producer 与父级状态连线未知 | gap：信用来源和同步未知 | gap：接收切片、采样、响应未知 | gap：在途终态与跨复位恢复未知 | deferred：父级/对端负责人提供绑定实例的连线及消费合同 |
| G-RESET-SYSTEM / OPEN-RESET-01 | gap：系统释放对 ready 的门控未知 | gap：复位信用重同步未知 | gap：消费者无效窗屏蔽未知 | gap：上电、同刻四态及释放沿未知 | deferred：复位/集成负责人提供时序和屏蔽合同，并提供四态观测 |
| G-EVIDENCE / OPEN-EXEC-01 | gap：真实握手节点尚待后续运行 | gap：独立模型负对照尚待执行 | gap：全字段 DUT 比较尚待执行 | gap：真实复位波形尚待执行 | gap：同轮签名运行、覆盖及完成义务由执行阶段建立 |

矩阵中的 `na` 仅表示该行列交叉不由该行为族定义，不表示整个 DUT 或字段已验证。没有把任何未确认的状态、信用、字段、回绕或复位历史判为 `out-of-domain`。未知合法性的探针只能标为端口诊断，不得升级为生产协议反例。

## 场景与检查点

下列场景逐一承接设计主规格的八项要求和十三个检查点。每个 `expected` 都附来源、身份、单位/粒度及范围。场景状态 `active` 表示后续可以实现的叶端实验，`deferred` 表示需外部材料才能定义协议验收。矩阵的 `gap` 是当前证据状态，不能由 active/planned 推导成通过。

1. `SC-READY`，对应 `P-READY / CK-READY`。复位后以输入侧信用事件历史构造零信用和一份旧信用前态，稳定 reset=0、valid、字段、lcrdv 与状态。父级角色在两沿间依次提供编码 0/1/2/3，等待组合稳定采 ready；请求生产者提供 valid=1。沿前取 ready/valid，沿后取 flitv。候选 expected 是仅旧信用且编码 2/3 时可接受，每个接受沿同沿恰有一笔普通登记。expected 来源是设计主规格 P-READY 的 RTL 派生规则，身份为 producer 分配的输入序号，单位为一次上升沿交接，粒度为 ready 一位及一个登记事件。此项是 characterization，不能独立判定编码合法性。禁止受阻沿发送或重复登记。完成窗口覆盖每个预定编码的一次稳定观察及有限的无额外发送检查。状态 active，结果 gap。

2. `SC-WAIT-FIRST-CREDIT`，对应 `P-READY / CK-COVER-WAIT`。编码 2 下从零余额开始，生产者保持一个固定身份和字段有效，先无流入等待，再在某上升沿令 lcrdv=1，随后停止流入保持请求至下一允许沿。每沿沿前采 ready/valid/lcrdv，沿后采 flitv。候选 expected 是无流入及首信用沿均无接受/登记，下一沿只有存在旧余额才接受并同沿登记。来源同为 inferred 候选规则；身份是固定输入身份，单位一份信用/一沿，粒度是握手和有效事件。禁止提前一沿旁路、丢失、重复或额外发送。完成为对账首信用沿与随后接受/登记。生产者真实保持合同未独立确认，属于局部稳定激励约束。状态 active，结果 gap。

3. `SC-POOL-NET-LAST`，对应 `P-POOL / CK-POOL`。从可重建的小额余额开始，编码 2、停止流入，用有区分字段的请求逐份排空；另成对比较仅流入、仅普通发送、无事件、同沿一进一出及最后一份消费。每沿记录输入事件和沿后发送，之后以请求探针观察 ready。候选 expected 按输入历史做加一/减一、同沿净额不变、最后一份耗尽；余额不可直接观察，禁止用 ready 单拍反推精确余额。来源是 inferred 记账规则，身份是输入序号，单位单份信用，粒度为每个上升沿一次事件。禁止丢信用、多扣或无信用发送。固定排空和一个额外请求完成余量检查。协议额度与并发许可未知，端口压力不作合法轨迹结论。状态 active，结果 gap。

4. `SC-POOL-WRAP`，对应 `P-POOL / CK-POOL-WRAP`。诊断组分别建立 15 份旧信用，在编码 2 下仅流入一次得到候选 15→0，再在独立同前史组安排同沿一份流入和一次普通发送得到候选 15→15；随后停止流入并用最多 15 个区分性请求排空，最后以一个额外请求检查耗尽。沿前记 lcrdv、valid、ready，沿后记 flitv。expected 来源是四位表示和 inferred 记账候选，身份按 producer 序号，单位单份信用，粒度为 4 位状态所表达的事件计数，非协议额度。禁止错误饱和、丢失并发入账或多发。回绕与 15 份可达性未经确认，只是诊断。完成为两组各自排空及耗尽检查。状态 active，结果 gap。

5. `SC-FLIT-FIELDS-SEQUENCE`，对应 `P-FLIT / CK-FLIT`。预置信用并固定合法性仍未知的端口历史，生产者连续给出至少两笔字段可区分请求，valid 在相邻上升沿保持有效且 ready 允许。字段向量在 29 个字段间差异化，覆盖首尾位、地址高位、相邻位段及 MemAttr/MPAM 子字段。沿前记录全部输入和输入侧身份，沿后同窗采 flitv 与 162 位 flit。expected 来源是输入侧冻结字段与设计主规格物理拼接表，前者独立于 DUT，位段映射仍是同源物理证据；身份为独立序号，粒度为每身份每个字段位及 162 位载荷。只能确认设施逐位比较，不确认协议语义/消费者使用。禁止错拍、字段互换、截断、漏发、重复和额外有效。完成为所有接受身份同沿一次登记、全字段比较和按序结清，再观察有限静默窗。状态 active，结果 gap。

6. `SC-FLIT-EMPTY-ORDINARY`，对应 `P-FLIT / CK-FLIT-EMPTY`。编码 3 且有旧信用的同类前史成对运行：一组 valid=1、普通字段全零，另一组 valid=0；另设零余额 valid=0 且首信用到达、随后在信用仍旧有效时观察。沿前输入 valid/state/lcrdv，沿后采 flitv 与全载荷。候选 expected 区分普通零载荷身份与空事件：普通载荷零仍是普通事务，空事件预期全零且无 producer 身份；零余额首信用沿不应立即发送，后续空事件候选消费一份信用。来源为 inferred 事件分类，身份由生产者输入历史给出，单位一笔本地发送/一份信用，粒度为一个沿和 162 位字。禁止同沿普通与空双发、把普通零载荷归为空或空事件重复。完成为每窗恰好一个分类并结算信用。空 flit 协议语义未确认。状态 active，结果 gap。

7. `SC-FLIT-QUIET`，对应 `P-FLIT / CK-FLIT-QUIET`。先登记并逐字段核对已知非零载荷，之后编码 2、valid=0、lcrdv=0 构造非复位静默窗，再用已备信用发送不同载荷作正对照。沿前采控制，沿后采 flitv 和原始 flit。expected 的无额外发送可由预定输入事件历史建立，原始总线保持仅是 RTL characterization，不代表消费者有效窗语义。身份为先前输入序号，单位一沿，粒度为有效位和原始 162 位。禁止静默窗有效、多发和已知载荷被改写；后一项不作协议 correctness。完成为静默窗逐沿检查并结清后续新身份发送。状态 active，结果 gap。

8. `SC-RESET-ASYNC`，对应 `P-RESET / CK-RESET`。分别从空闲和编码 2 的非零信用前史开始，非空组完成一次已知普通登记并留有一份候选信用。断言前撤去 valid/lcrdv，时钟两沿间断言 reset 并等待稳定，保持跨沿后分相释放。采 reset、ready、flitpend、flitv；已知载荷另读原始 flit。候选 expected 为稳定异步窗 ready/flitpend/flitv 清零，载荷无时钟写入故保持；来源为 RTL 派生 inferred，身份是前史标记，单位异步稳定窗，粒度三控制位及原始 162 位。禁止把有余额状态仅被状态屏蔽误认为清零。完成为两类前态分别关闭断言稳定窗、保持沿和释放窗。载荷保持只是 characterization。状态 active，结果 gap。

9. `SC-RESET-RECOVER`，对应 `P-RESET / CK-RESET-RECOVER`。复位后先保持编码 2、lcrdv=0，生产者送新且区别于旧身份的请求，检查释放组合窗及首个未复位上升沿；然后独立施加首份信用并比较该沿与下一允许沿。成对控制从同一前史跳过第二次复位。候选 expected 是释放不自行登记、首个未复位沿只使 flitpend 置位，无新授信不得接受；首信用到达沿不旁路，后续沿方可登记新身份。来源 inferred，身份是新 producer 序号，单位一次上升沿/单信用，粒度握手与登记事件。禁止旧载荷被计为新事务、补信用或多发。完成为无信用窗、首信用窗、随后接受及同前史对照都结清。信用重同步及系统恢复仍 OPEN。状态 active，结果 gap。

10. `SC-RESET-INGRESS-DIAGNOSTIC`，归属 `P-RESET / CK-RESET` 的复位优先子检查。reset 稳定为高时，以编码 2 在一个上升沿给 lcrdv 脉冲，释放前撤去，再以无新信用请求探测。沿前后记录所有控制和信用输入。候选 expected 是复位优先清零且复位内流入不保留，释放后无接受/登记。身份为诊断信用事件与新请求序号，单位一个流入脉冲和一沿，粒度控制及握手。来源 inferred，不证明生产者允许复位内授信。禁止因脉冲产生补信用。完成到释放后无新信用的有限探针窗。状态 active，结果 gap。

11. `SC-OPEN-PROTOCOL`，对应 `OPEN-PROTOCOL-01 / CK-OPEN-PROTOCOL`。协议/接口负责人提供本地版本字段、信用与状态合同后才构造真实 producer 合法轨迹，对照端口注入的诊断轨迹。expected 来源必须是启动输入中的独立协议条款，身份、信用单位、字段语义宽度/地址粒度及适用版本逐项绑定。当前没有该输入，故不能给出协议 expected，也不把待确认轨迹判 out-of-domain。禁止以 RTL 自证。完成条件为每条规则有独立条款、实际生产驱动和能区分错误算法的对照。状态 deferred，结果 gap；缺口由协议及接口负责人关闭。

12. `SC-OPEN-PARENT`，对应 `OPEN-PARENT-01 / CK-OPEN-PARENT`。父级/对端负责人提供当前 TXREQ 实例的接线、切片、采样、信用同步和响应合同后，集成层沿真实 producer 到目标消费者追踪身份。expected 来源为独立协议与集成合同，单位/粒度按消费者字段和事务终态定义。当前叶端无目标接受及响应端口，不能推断系统完成。完成条件为逐字段消费、目标接受、响应和跨复位在途终态均有真实观测。状态 deferred，结果 gap；由父级及对端负责人承接。

13. `SC-OPEN-RESET` 与 `SC-OPEN-EXEC` 分别对应 `OPEN-RESET-01 / CK-OPEN-RESET` 和 `OPEN-EXEC-01 / CK-OPEN-EXEC`，作为两个独立场景记录。RESET 场景须有系统复位合同、四态仿真和实际消费者屏蔽观察，按上电、两沿间断言、同刻断言、释放分开定义 expected 与采样窗口；其单位是明确的调度窗而非一次同步沿。EXEC 场景须有当前构建绑定、真实精确节点、独立判据负对照、同轮覆盖及完成义务。当前均无对应执行证据，expected 分别来源于待提供复位合同和未来真实运行回执，身份/粒度按复位窗与 run/nodeid 绑定。状态均 deferred，结果 gap。RESET 由复位/集成负责人提供合同，EXEC 由验证执行阶段承接；不能把静态文档或设施自检当硬件通过。

## 来源逐行处置与残余

逐行来源主索引保存在设计规格关联的 `decoupled2_l_credit-line-map.md`，覆盖输入中的设计原文及质量复核物理行。设计规格「来源逐行处置」表列明同行代表、复合行的其他检查点、OPEN 承接和 IGNORE 规则。该表与本规格场景的对应关系如下：

| 来源组 | 场景/要求承接 | 处置 |
| --- | --- | --- |
| 设计原文 L109–123、L419–423 | SC-READY、SC-WAIT-FIRST-CREDIT / P-READY | 准入、等待、首信用和同沿/下一允许沿分窗。保持义务只作局部实验约束，生产合法性待协议合同。 |
| 设计原文 L125–139、L431–479 | SC-POOL-NET-LAST、SC-POOL-WRAP、SC-FLIT-EMPTY / P-POOL | 记账、末份消费、并发和表示回绕分别追踪。回绕及额度适用性不假定合法。 |
| 设计原文 L141–155、L210、L221、L288–319 | SC-FLIT-FIELDS-SEQUENCE、SC-FLIT-EMPTY-ORDINARY、SC-FLIT-QUIET / P-FLIT | 普通 29 字段、零载荷普通与空分类、静默保持分别检查。远端切片、空语义及消费精度保留 OPEN。 |
| 设计原文 L157–171、L211、L222、L457–465 | SC-RESET-ASYNC、SC-RESET-RECOVER、SC-RESET-INGRESS-DIAGNOSTIC / P-RESET | 空闲/非空、异步稳定、释放与新信用逐窗区分。复位内流入仅为优先级诊断。 |
| 设计原文 L265–268；质量复核 L32–35 | SC-OPEN-PROTOCOL、SC-OPEN-PARENT、SC-OPEN-RESET、SC-OPEN-EXEC | 协议、父级、系统复位、执行证据分别由对应负责人/阶段承接。 |
| 输入逐行索引中的格式、编辑历史和文档管理行 | 不构成功能场景 | 按行索引的明确 IGNORE 理由处置，不用作行为要求。 |

尚未分类为确认非法的字段组合、状态转换、信用压力、回绕或复位交互继续保留为适用域 gap。当前未覆盖的高维交互包括四种状态 × 所有并发信用历史 × 每种字段语义 × 复位相位。先用可区分成对历史覆盖首信用时序、状态屏蔽/余额耗尽、普通/空各自并发流入、末份消费、字段错位和恢复，再由合法合同收窄可执行组合；没有依据时不做全笛卡尔积或随机扩域。等价类按观察规则和错误差异划分，不因字段值相同就合并历史。

关闭协议 gap 需要协议/接口负责人提供版本化字段定义、状态轨迹、授还额度与许可；关闭 parent gap 需要同基线父级连接、真实消费者切片/采样及响应/取消终态；关闭 reset gap 需要复位断言释放、消费者屏蔽合同和四态波形设施；关闭执行 gap 需要当前构建、精确节点、同轮运行/覆盖、负对照与完成账本。证据到位后逐项更新本规格和受影响场景。当前规格是规划，不构成 RTL PASS、覆盖达标或硬件验收。


## 结构化验证合同

```yaml
kind: verification
dut: decoupled2_l_credit
behavior_matrix:
  - scenario: SC-READY
    outcome: P-READY 准入与状态编码候选
    status: gap
    reason: CK-READY 的状态合法域及独立准入条款未提供；当前只能作 RTL 派生 characterization。
  - scenario: SC-WAIT-FIRST-CREDIT
    outcome: P-READY 受阻、首信用沿与下一允许沿
    status: gap
    reason: CK-COVER-WAIT 的信用生效和 producer 保持合同未确认。
  - scenario: SC-POOL-NET-LAST
    outcome: P-POOL 同沿净额与最后一份消费
    status: gap
    reason: CK-POOL 记账规则来自 inferred 资料，真实授还及并发许可未确认。
  - scenario: SC-POOL-WRAP
    outcome: P-POOL 表示回绕和回绕并发诊断
    status: gap
    reason: CK-POOL-WRAP 的 15 份前态可达性、饱和/回绕规则和许可无独立依据。
  - scenario: SC-FLIT-FIELDS-SEQUENCE
    outcome: P-FLIT 普通请求连续登记及 29 字段比较
    status: gap
    reason: 输入到输出的设施比较可自检，但字段独立语义和消费者实际精度未确认。
  - scenario: SC-FLIT-EMPTY-ORDINARY
    outcome: P-FLIT 编码 3 普通零载荷与空 flit 分类
    status: gap
    reason: 普通/空选择与消费规则均为 RTL 派生候选，协议条款缺失。
  - scenario: SC-FLIT-QUIET
    outcome: P-FLIT 静默无发送和原始载荷保持诊断
    status: gap
    reason: 无额外有效可由输入历史判定；原始无效载荷保持仅 characterization，消费者屏蔽未知。
  - scenario: SC-RESET-ASYNC
    outcome: P-RESET 两沿间异步清控制和原始载荷保持
    status: gap
    reason: 局部二值观察规则由 RTL 推断，系统复位、四态及消费者无效窗合同缺失。
  - scenario: SC-RESET-RECOVER
    outcome: P-RESET 无补信用等待和补信用后恢复
    status: gap
    reason: 首信用时序与跨复位同步尚无独立规则。
  - scenario: SC-RESET-INGRESS-DIAGNOSTIC
    outcome: CK-RESET 复位内流入优先级诊断
    status: gap
    reason: 只表征复位优先候选，不确认复位期间流入属于生产合法域。
  - scenario: SC-OPEN-PROTOCOL
    outcome: OPEN-PROTOCOL-01 协议规则及合法历史
    status: gap
    reason: 缺少启动时已提供的版本化字段、状态和信用合同，禁止推定为出域。
  - scenario: SC-OPEN-PARENT
    outcome: OPEN-PARENT-01 目标消费、响应与系统完成
    status: gap
    reason: 缺绑定 TXREQ 实例的父级连接、消费者采样及事务终态证据。
  - scenario: SC-OPEN-RESET
    outcome: OPEN-RESET-01 上电、同刻四态及消费者复位屏蔽
    status: gap
    reason: 缺系统复位合同和四态/消费者实际观测。
  - scenario: SC-OPEN-EXEC
    outcome: OPEN-EXEC-01 本轮执行、独立判据和签名覆盖
    status: gap
    reason: 当前阶段是规划规格，本轮尚无执行回执或覆盖结果。
scenarios:
  - id: SC-READY
    requirement: P-READY
    stimulus: 复位后建立零或一份信用前态；producer 置 io_in_valid 并保持字段；父级角色在两沿间驱动各 state 编码并待组合稳定。
    expected: "候选：旧信用且 state 为 2/3 才接受；接受上升沿后同沿恰一笔普通 flit。来源：设计规格 P-READY/RTL 派生，inferred。身份：输入侧序号。单位：一次上升沿交接。粒度：ready 与 flitv 单事件。仅 characterization。"
    oracle: 输入驱动历史可独立核验身份与采样记录；准入规则不是独立 oracle。
    completion: 每个预定编码检查 ready、实际握手和同沿 flitv，有限窗核对无漏发、重复及额外发送。
    status: active
  - id: SC-WAIT-FIRST-CREDIT
    requirement: P-READY
    stimulus: state=2、零信用，producer 保持一个身份；先等待，再仅在首信用沿拉高 io_out_lcrdv，随后撤去并保持请求到下一沿。
    expected: "候选：等待和首信用沿无接受/发送，下一旧信用沿可接受并登记。来源：inferred。身份：固定输入序号。单位：一份信用/一沿。粒度：握手与 flitv。"
    oracle: 输入历史独立；信用生效相位属待确认协议规则。
    completion: 分别结清阻塞窗、首信用窗和下一允许沿，拒绝提前一沿和额外发送。
    status: active
  - id: SC-POOL-NET-LAST
    requirement: P-POOL
    stimulus: 小额余额下分别施加只流入、只普通发送、无事件、同沿一进一出及最后一份消费。
    expected: "候选：逐事件加减一，同沿净额为零，末份发送后耗尽。来源：P-POOL inferred。身份：输入序号。单位：单份本地信用。粒度：每上升沿事件。"
    oracle: 独立事件账本与身份可检查；余额算法需独立协议规则。
    completion: 固定次数排空后再探测一次，检查发送次数、顺序、耗尽和无额外发送。
    status: active
  - id: SC-POOL-WRAP
    requirement: P-POOL
    stimulus: 端口诊断组分别构造 15 份前态后只流入一次或同沿流入并发送，再停止流入并排空。
    expected: "候选：四位回绕组 15->0，并发组 15->15。来源：RTL 派生表示候选，非协议额度。身份：输入序号。单位：单份信用。粒度：一次沿事件和四位表示。"
    oracle: 输入事件独立，回绕结论仅 characterization。
    completion: 每组排空至耗尽并做额外请求探测；标签保持诊断。
    status: active
  - id: SC-FLIT-FIELDS-SEQUENCE
    requirement: P-FLIT
    stimulus: 预置信用，producer 连续发送至少两笔字段差异化请求，逐字段变化并保持 valid 跨允许的相邻沿。
    expected: "每个输入身份对应同沿一次登记并逐位等于 29 个被冻结字段的映射值。来源：输入字段独立保存；位段映射来自同源 RTL/设计规格。身份：独立序号而非 txnID。单位：每笔请求。粒度：29 字段及 162 物理位。字段语义仍未确认。"
    oracle: 输入与比较设施可独立自检位交换、截断、错沿和重复拒绝；不能证明消费者使用。
    completion: 逐身份、全字段、顺序结清，确认连续有效逐沿采样及有限窗无额外有效。
    status: active
  - id: SC-FLIT-EMPTY-ORDINARY
    requirement: P-FLIT
    stimulus: state=3 且有旧信用，成对驱动普通 valid=1 全零字段和 valid=0；另测零信用首信用沿及下一沿。
    expected: "候选：普通零字仍属输入身份；无请求空事件为零载荷；首信用沿不发送。来源：P-FLIT inferred。身份：普通输入序号或无 producer 身份的空事件。单位：一次发送/一份信用。粒度：一沿和 162 位。"
    oracle: 分类依据为输入历史可独立保存；空事件合法性和语义无独立来源。
    completion: 每沿只结清普通、空或静默一种类别，核对载荷与候选信用扣减。
    status: active
  - id: SC-FLIT-QUIET
    requirement: P-FLIT
    stimulus: 先发送已知非零载荷，再 state=2、valid=0、lcrdv=0 静默多个沿，最后发送不同载荷。
    expected: "输入历史预期静默窗 flitv=0；原始 flit 保持先前值为 RTL characterization。来源：输入计划及 inferred 规则。身份：先前输入序号。单位：一沿。粒度：flitv 与 162 原始位。"
    oracle: 无额外事件可按独立计划判断；无效载荷保持不代表消费者语义。
    completion: 静默每沿检查无有效/多发，之后新身份正常结清。
    status: active
  - id: SC-RESET-ASYNC
    requirement: P-RESET
    stimulus: 空闲与非空信用前史分开构造；非空组先登记已知载荷，两沿间断言 reset，稳定后保持跨沿并分相释放。
    expected: "候选：稳定异步窗 ready/flitpend/flitv 清零；载荷原始保持只作 characterization。来源：P-RESET/RTL 派生。身份：前史标记。单位：异步窗。粒度：三控制位及 162 位诊断。"
    oracle: 实际异步窗/载荷快照可独立核验，控制清零结论不是独立协议 oracle。
    completion: 空闲和非空前态分别检查断言稳定、复位持有和释放窗口。
    status: active
  - id: SC-RESET-RECOVER
    requirement: P-RESET
    stimulus: 释放后保持 state=2、lcrdv=0 并送新请求；另在独立相位补一份信用，观察首信用沿和下一允许沿；与无第二次复位控制组配对。
    expected: "候选：释放不自行发送，首未复位沿只置 flitpend，无补信用不接受；首信用沿不旁路，后续沿登记新身份。来源：inferred。身份：新 producer 序号。单位：一沿/一份信用。粒度：握手和登记。"
    oracle: 输入历史独立；跨复位信用规则待父级/协议合同。
    completion: 无信用、首信用、下一允许沿和成对控制均结清。
    status: active
  - id: SC-RESET-INGRESS-DIAGNOSTIC
    requirement: P-RESET
    stimulus: reset 稳定为高时 state=2 给单沿 lcrdv 脉冲，释放前撤去，释放后以无新授信请求探测。
    expected: "候选：复位优先，脉冲不补信用。来源：inferred RTL characterization。身份：诊断脉冲和请求序号。单位：单沿流入。粒度：复位控制及后续握手。生产许可未确认。"
    oracle: 仅核验输入事件和读回；复位期间生产合法性待证。
    completion: 探测有限窗口无接受/登记，保留诊断标签。
    status: active
  - id: SC-OPEN-PROTOCOL
    requirement: OPEN-PROTOCOL-01
    stimulus: 协议负责人提供本基线字段/信用/状态合同后，使用真实 producer 编码生成合法历史和成对错误控制。
    expected: "来源待补独立协议条款，必须绑定版本、身份、信用单位、字段语义与适用域；当前无协议 expected。"
    oracle: 缺独立合同，不得从 RTL 生成答案。
    completion: 每项条款均有实际合法驱动和能区分错误算法的比较。
    status: deferred
    reason: 协议及接口负责人需提供启动输入中的版本化规则，影响合法域和 P-READY/P-POOL/P-FLIT 判定。
  - id: SC-OPEN-PARENT
    requirement: OPEN-PARENT-01
    stimulus: 父级/对端负责人提供当前实例连接与采样合同后，集成测试追踪请求至目标及响应终态。
    expected: "来源待补同基线集成合同。身份为系统事务身份，单位为目标/响应事务，粒度按真实消费者字段和终态定义。"
    oracle: 叶端无远端接收与响应端口，需集成层独立观察。
    completion: 消费、接受、响应及跨复位在途归宿逐身份结清。
    status: deferred
    reason: 父级及对端负责人需提供连接、消费者切片/采样和事务终态，影响系统完成义务。
  - id: SC-OPEN-RESET
    requirement: OPEN-RESET-01
    stimulus: 复位/集成负责人给出合同后分别安排上电、两沿间断言、同刻断言和释放。
    expected: "来源待补复位合同与四态消费者观察。身份为复位窗，单位为调度窗口，粒度为控制/载荷四态与消费者屏蔽。"
    oracle: 当前仅二值稳定异步窗可观察，不推断四态或系统门控。
    completion: 各相位取得合同、四态波形和真实消费者屏蔽检查。
    status: deferred
    reason: 缺系统复位合同及四态/消费者观测，影响释放和无效载荷判定。
  - id: SC-OPEN-EXEC
    requirement: OPEN-EXEC-01
    stimulus: 后续执行阶段按登记配方构建并运行精确节点、独立判据对照和全量选择。
    expected: "来源为后续同轮真实回执；身份为 run/nodeid，粒度为节点结果、覆盖计数和完成义务。"
    oracle: 本规格阶段无 DUT 运行或覆盖证据，不能填写结果。
    completion: 以构建绑定、签名全量、负对照、覆盖和义务账本复核。
    status: deferred
    reason: 当前仅维护规划，执行与证据由后续授权阶段承接。
```


## 既有规格记录

以下保留入库前的规格、基线观察及独立依据。旧状态描述属于其原记录，当前本轮交付及未闭环范围以正文和来源清单为准。

### Decoupled2LCredit — Verification spec

状态：`public-292ba8ef6 / DefaultConfig` 的 RTL2Spec 已由 Master 验收
（`task-000056`，`output-master-20261208/validation.json` SHA-256
`05a733351e08e77646e3bb333fd2ce008723a82adf24bbdefb6296f35ba5db88`）。
以下是验收规格中的计划；对应 ToffeeUT 等候规格优先队列，不是执行结果。

#### 范围与假设

按[设计规格](../design/decoupled2_l_credit.md)，驱动器提交带身份的入口
提议和独立流入信用；监视器分别保存沿前状态、实际接受和沿后有效 flit。
参考余额从复位和外部事件推算，不读取设计寄存器作为预期；打包 checker
从已接受字段和冻结的位段表构造期望。当前结构表来自 RTL2Spec 的源证，
不是独立 CHI 协议签核。

#### 要求到验证项

| 设计要求 ID | 场景与合法前态 | 独立预期依据 | 观察与 checker | 用例/覆盖 |
|---|---|---|---|---|
| `P-READY` / `FC-READY` | 四编码 × 空/非空旧余额 × valid；另构造同沿首信用及等待 | 已登记沿前信用历史和门控表 | `CK-READY`、`CK-COVER-WAIT` 比较接受与无发送，拒绝提前一沿接受 | `CASE-READY` / `COV-READY`、`COV-WAIT` |
| `P-POOL` / `FC-POOL` | 只收、只发、同沿收发、均无及状态 0 忽略；另记录 15→0 和 15→15 的诊断 | 公开事件余额账与后续排空数；额度待签核 | `CK-POOL`、`CK-POOL-WRAP` 比较 ready/排空，区分错加、错减和错误饱和 | `CASE-POOL`、`CASE-POOL-WRAP` / `COV-POOL`、`COV-POOL-WRAP` |
| `P-FLIT` / `FC-FLIT` | 相邻字段用不同码型，含连续普通发送、空 flit 和静默 | 接受输入、位段表及发送选择的独立账本 | `CK-FLIT` 比较全部 162 位；静默仅在非复位且旧字已知时比较保持 | `CASE-FLIT` / `COV-FLIT` |
| `P-RESET` / `FC-RESET` | 空闲及发过非零载荷后在两沿间断言，跨沿保持、释放并重新入账 | 复位资格和新旧事务身份 | `CK-RESET` 比较清零、首沿 flitpend 和新请求；拒绝把旧载荷或 flitpend 当作发送 | `CASE-RESET` / `COV-RESET` |

#### 完成条件与缺口

- `OPEN-PROTOCOL-01`：登记版本化的字段、状态语义、信用额度、授还和非法行为；回绕诊断不计作产品合法一例。
- `OPEN-PARENT-01`：父级把握状态更新、对端接受、信用重新同步和跨复位的在途事务。
- `OPEN-RESET-01`：系统释放、四态上电和复位与时钟同刻的行为待核，叶级无效载荷不能用作验收。
- `OPEN-EXEC-01`：真实构建、冒烟、定向、签名全量、覆盖和最终 Checker 均待执行；形式化、综合也未执行。

功能命中以 checker 已通过的采样为准。最终产品验收同时要求
`ok=true` 和 `verification_status=PASS`；当前仅接入规格，仓库的
历史 smoke 占位 `test_decoupled2_l_credit_smoke.py`
仍保留。

#### 接入状态（2026-11-16）

`l2/decoupled2_l_credit` 当前为显式失败骨架，尚未完成真实 DUT 环境、合法激励、独立 oracle、checker 或覆盖。源码和 RTL 的绑定见对应设计规格及 `ucv info`。

本 DUT 负责自身合同，父级负责跨接口协作。参数变体逐一记录实际选择与结果；先审查合同是否一致，再决定完整 testbench 的复用。未执行的构建、冒烟及功能回归保持未验证。

## Schema2 入库与复验

- [RTL2Spec 来源逐行映射](decoupled2_l_credit-line-map.md) 保留规格段落与原证据的对应关系。
- 来源：Master `8800` / `task-000116` / `e50c46a291ef45d286cab7b4e98a075d`，签名全量 `results/20261210T063355Z-eab48826`。
- Master 项目语义：`INCOMPLETE`；功能覆盖 100.0% 仅适用于已登记计分范围。未确认要求和排除项保持原结论。
- [来源清单](../../../manifest/decoupled2_l_credit-ucagent.json) 保存收据哈希、逐节点结果和迁移关系。测试入口为当前 suite 的 `ucv run --dut`，历史单项目入口仅用于说明原运行。
