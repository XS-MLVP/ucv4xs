
# l_credit2_decoupled 验证规格

本规格适用于 `public-292ba8ef6 / DefaultConfig` 的 RX SNP 叶块 `LCredit2Decoupled`。七个行为族、14 项要求和检查点沿用设计规格中的稳定 ID。接收文档附录 E 的七个 `CASE-*` 仍为必验场景，扩展项分开记录可区分的历史或观察义务。当前依据仍为 8 项 `inferred`、6 项 `open`。[设计规格](../design/l_credit2_decoupled.md) · 来源逐行映射 (归档路径：`l_credit2_decoupled-line-map.md`)

## 端口事务与采样

| 接口事件 | 驱动者、前态和比较相位 |
| --- | --- |
| 登记发放 | 链路控制代驱 `io_state_state[1:0]`。沿前检查该值和资源前态，上升沿更新，沿后传播稳定时读 `io_in_lcrdv`。每个登记为高的周期计一份通知，无 ready 和确认。发送代驱只有在随后采样沿才可使用已登记的额度。真实发送端另有取样义务。 |
| 入口单沿事件 | 发送端代驱在沿前稳定 `io_in_flitv` 与 `io_in_flit[114:0]`，正常提交需使用同区间的先前额度。相邻两沿 valid 高可各送一项。沿前分记 `accept`、`queue.io_enq_valid` 与 `queue.do_enq` 或 `queue.ram_ext.W0_en`，上升沿才捕获。入口无 ready 或逐笔确认。 |
| 有效目标与反压 | 叶块组合呈现有效非零队首及十四字段。下游代驱 `io_out_ready`，比较在同一沿前快照完成，valid 与 ready 同高才在该沿交付。反压每沿比较有效性和同一身份的十四字段，沿后新队首另作快照。 |
| 本地零消费 | 沿前仅有效零队首触发内部选择。对比 `queue.io_deq_valid`、内部 opcode、`_GEN`、`queue.io_deq_ready`、`queue.do_deq` 与公开 valid/ready，沿后核对占用和下一队首。仅真实移除沿终结零项，无外部握手。 |
| 组合结清 | `io_reclaimLCredit` 在额度状态传播后取样，比较账本中未用份数是否为零。报告记录此电平与沿前/沿后相位，同时保留队列义务。 |
| 异步撤销 | 复位控制在相邻采样沿之间断言高有效 `reset`，在时钟尚未推进时比较传播稳定的控制输出。另采保持沿、释放至首沿前、首次发放沿后和首个新区间握手沿。仅在独立集成合同允许时覆盖释放重合沿或跨域历史。 |

本文的叶块候选流量由实际端口从复位构造。输入和控制值在沿前已知，常规提交仅使用同一复位区间内已登记的未用额度。编码 2、非零/零分类和字段位置都限定在当前叶块观察。编码 0/1/3 及其切换、禁发后消耗旧额度、零余额或复位期间的单沿 valid、任意字段位型属于隔离的端口探针。零 opcode 历史可满足叶块预算与 FIFO 前态，生产端是否允许该类别仍待确认。未知控制、强制内部指针/余额或绕过顶层的局部写请求不提供复位可达见证。生产状态、源端许可及取样、字段语义、父级回收、复位协调和下游进展分别由对应缺口承接。

## 行为类别与结果域

每格列出能够区分正确和代表性错误的计划比较，精确的结果域与处置见下方 `behavior_matrix`。已登记的 COV/CASE 名用于追溯覆盖目标，实际采样须命中对应的事件或等待条件。

| 行为族与检查点 | 到达类别和对照 | 本层结果域及计划场景 | 缺口与边界承接 |
| --- | --- | --- | --- |
| P-CREDIT · COV-GRANT · CK-GRANT、CK-CAPACITY、CK-LINK-STATE、CK-SOURCE-CREDIT | 空起四个高周期对照一个持续高电平误记一份。先有一份的同沿发用对照仅发。满释放对照继续阻塞。编码变更相位对照保持 2。 | 登记发放、无新发放、发用净额及首次释放相位，`CASE-GRANT`、`CASE-GRANT-STATE-PROBE`、`CASE-CAPACITY`。 | `gap` 生产状态、源端取得、容量普遍性见 `CASE-LINK-STATE`、`CASE-SOURCE-CREDIT`、`CASE-CAPACITY-PROOF`。 |
| P-ACCEPT · COV-ACCEPT · CK-ACCEPT、CK-CAPACITY、CK-SOURCE-CREDIT、CK-FLIT-SEMANTICS | 两个相邻有额度沿对照单沿零余额。首发沿仅改变发放许可，辨别以本沿新发放错误放行。 | 有资格的请求与捕获、无资格的拒绝及无后续副作用，`CASE-ACCEPT`、`CASE-ACCEPT-NO-CREDIT`。 | `gap` 实际写绑定及真实许可/编码见 `CASE-FIFO-EVENT-BINDING`、`CASE-SOURCE-CREDIT`、`CASE-FLIT-SEMANTICS`。 |
| P-FIFO · COV-FIFO · CK-FIFO、CK-CAPACITY | 空时 ready 高与空首写相继采样。满等待对照首释放。未满同时写读对照单向推进。跨槽号 3→0 的各项身份不同。 | 空与满等待、无空旁路、首释放、同沿写读及顺序，`CASE-BOUNDARY`、`CASE-FIFO-WRAP`、`CASE-CAPACITY`。 | `gap` 精确写读及归纳见 `CASE-FIFO-EVENT-BINDING`、`CASE-CAPACITY-PROOF`。`out-of-domain` 支撑 FIFO 独立满换槽见 `CASE-FIFO-LOCAL-FULL`。 |
| P-DELIVERY · COV-DELIVER · CK-DELIVER、CK-FLIT-SEMANTICS、CK-SINK-PROGRESS | 直接交付与单沿/多沿反压，等待中写后项。有区分力的位型与单字段控制辨别新队首提前、截断和字段互换。 | 有效非零呈现、保持和实际握手交付，`CASE-NORMAL`、`CASE-DELIVERY-FIELDS`。 | `gap` 消费者语义及进展见 `CASE-FLIT-SEMANTICS`、`CASE-SINK-PROGRESS`。独立逐笔响应在本接口为不适用，响应路径承接见 `CASE-PER-FLIT-RESPONSE`。 |
| P-ZERO · COV-ZERO · CK-ZERO、CK-FIFO、CK-GRANT、CK-FLIT-SEMANTICS | 零项在受阻非零之后，相邻两零，交叉 ready 与写入。有效零对照空读残留零和同字段非零。 | 顺序等待、各沿一次内部移除、无外部交付、空无移除，`CASE-ZERO`、`CASE-ZERO-EMPTY`。 | `gap` 精确内部消费和零的生产语义见 `CASE-FIFO-EVENT-BINDING`、`CASE-FLIT-SEMANTICS`。 |
| P-RECLAIM · COV-RECLAIM · CK-RECLAIM、CK-PARENT-RECLAIM、CK-LINK-STATE | 空且有额度对照非空且最后一份用尽。最后一份同沿补发与单独用尽成对比较，单纯移除对照余额变化。 | 结清电平及驻留保持，`CASE-RECLAIM`。 | `gap` 父级消费结清与切换决策见 `CASE-PARENT-RECLAIM`、`CASE-LINK-STATE`。 |
| P-RESET · COV-RESET · CK-RESET、CK-RESET-COORDINATION | 空闲、仅余额、仅非空及并存。时钟静止断言与正常时钟更新相位对照。新身份与旧身份、探针标记各不同。 | 异步撤销、保持有效性屏蔽、首发相位和真实新交付，`CASE-RECOVERY`。 | `gap` 两端同步、旧账处置及父级释放见 `CASE-RESET-COORDINATION`。 |

## 独立输入历史、对照及完成

把每个预定输入条目标为“复位区间 × 提交序号”，输入原始位型、字段期望和发射沿在驱动前冻结。参考队列按身份记序，整数账本按一份额度及一个槽位计数。以固定四槽配置和明确的候选提交、发放、消费规则预测每个沿的事件和状态。对照的两条历史只变更指定的沿前条件，再比较可区分的结果。端口实际发放可作为允许继续送刺激的门槛，需先与预期发放单独核对。实际指针、计数、发放、写读、返回身份和字段均不反填 expected。一个输出观测失败时保留差异与当时未结身份。

当前可以独立于 DUT 读数构造事务历史、冻结字段向量和账本，并检查代表性的错误规则。规则正确性和字段布局仍仅基于接收文档的实现分析、已定位的 RTL 与固定实例配置。对这一适用范围执行 characterization，实际字段或时序失配仍由 checker 判定并保留原始 `FAIL` 或 `ERROR`。实跑匹配但协议依据或必要观察不足的结论保持 `UNCERTAIN`。`CASE-LEAF-RULE-BASIS` 跟踪七个叶块行为族的独立语义缺口。实体写入、移除及精确指针义务须有内部可见性。只有当后继身份或发放相位可区分错误时，公开后果才支撑该子义务。

非零身份只在实际目标握手沿销账，零身份只在实际且唯一的内部移除沿销账。复位断言传播撤销未终结的本地身份及未用额度。定向排空关闭入口、保持下游 ready 为高，以开始时账本中剩余 Q 项为进度预期，一个沿最多结束一项，并比较排空后的至少两个采样沿。没有可归属的实际事件时保持未结。未用额度另记为已使用或由测试结束复位撤销，通知和结清不结束数据条目。现有轨迹在该驱动窗口之外的持续等待、两端复位许可及正式关闭责任交由相应缺口承接。

### 字段位型及大空间抽样

选一组非对称基准字段值。表中的基准与对照是物理口位形，发布于本规格对应基线。依据设计规格的入口位序生成固定原始位串，比较使用预先写出的字段值和输入身份。单独核对单比特入口位置及该位进入的目标字段，避免同一转换函数同时生成 input 和 expected。基准原始位串为 `0x602580000000000857292d402c019`（115 位）。源位形和消费者语义的独立对照仍由 `CASE-FLIT-SEMANTICS` 承接。

| 输出字段 | 基准值 | 分辨性控制 |
| --- | --- | --- |
| `qos`、`srcID`、`txnID`、`fwdNID`、`fwdTxnID` | `0x9`、`0x401`、`0x805`、`0x25A`、`0x5CA` | 逐字段翻转最低位或最高位，其余固定。用逐字段控制构造第二身份，再交换两条的提交顺序。等宽字段仍各自可区分。 |
| `opcode[4:0]` | `0x01` | `0x01/0x11` 仅翻转 bit 4。另比较 `0x10` 与 `0x00`，两者共用其他字段，以高位非零实际握手和零项内部移除区分错误的 4 位判零。 |
| `addr[44:0]` | `0x100000000001` | 同一低位基准分别清 bit 44、清 bit 0，逐项核对保留的高低端和其余字段。这里只比较物理位。 |
| `ns`、`doNotGoToSD`、`retToSrc`、`traceTag` | `1`、`0`、`1`、`0` | 分别只翻转入口位 100、101、102、103，对照各自出现的单字段变化。 |
| `mpam_mpamNS`、`mpam_partID[8:0]`、`mpam_perfMonGroup` | `0`、`0x101`、`1` | 单独翻转入口位 104、105、113、114，区分两个标志互换、partID 首尾截断和越界串位。 |

有限控制域直接取预算空/非满饱和/满、所有 2 位状态门控探针、两种 ready、零/非零和四种复位前态。优先交叉会改变采样或结账的组合，如首发与入口、满释放与再发、未满写读与回绕、等待写后项、零移除与后项写及新旧区间。115 位全组合、任意长度交错和双方生产历史仍未遍历。后续大空间采样按已确认约束分层，固定种子留存原始向量与历史，补充字段交叉和不同反压长度。没有独立生产依据时采样限于端口物理表征，生产合法字段组合、未知控制和临界复位相位继续待分类或按责任承接。定向对照优先覆盖可使错误算法给出不同答案的点，抽样结果不替代容量归纳或下游进展证明。

## 覆盖与交付约定

按 `COVERAGE-POLICY.json` 执行原生 line ≥ 99%、branch ≥ 99%、toggle ≥ 90%，每个正权重 Toffee group、point、cross 默认目标 100%。继承 COV-GRANT、COV-ACCEPT、COV-FIFO、COV-DELIVER、COV-ZERO、COV-RECLAIM 与 COV-RESET 的必验边界、交叉与缺口审阅。等待、交付及内部消费分别依据实际采样归类。后续覆盖与测试实现对账场景 ID、要求、矩阵结果域、实际 collection 及签名 run/nodeid，并复核真实比较和完成义务。

`planned` 表示待执行的有限比较，`gap` 记录缺失依据或观察及承接，`out-of-domain` 指明其他端点的责任。后续执行阶段记录实际运行判定。OPEN-SPEC-01、OPEN-ENV-01、OPEN-VERIFY-01、OPEN-REACH-01 和 OPEN-CHECKER-01 继续按设计规格的责任与关闭证据追踪。[设计规格 OPEN 项](../design/l_credit2_decoupled.md#open-项与关闭条件)

## 覆盖采样接线

每个 DUT 执行各建一个 `CoverageSampler`。Monitor 在同一消费路径把实际采样交给覆盖和 checker。逐上升沿的 `sample_edge(before, after)` 接收同一沿的两个稳定快照。输入驱动后、上升沿前同时读 valid、ready、有效字段和内部事件。沿后读取登记发放、传播后的结清、占用和槽下标。状态切换和异步复位使用独立回调，并在各自两份快照之间保持时钟不推进。覆盖组采用手动采样，接线时避免给同一组再绑自动触发器。辅助自检用 `CoverageSampler(capture=False)`。

| 组与核对点 | 场景入口与实际采样 |
| --- | --- |
| COV-GRANT · CK-GRANT、CK-CAPACITY | CASE-GRANT 的空起连续登记发放按沿后高周期计。满等待及首次释放由 CASE-BOUNDARY 提供，覆盖分别取沿前容量与实际移除、沿后发放和下一沿的重新发放。CASE-GRANT-STATE-PROBE 单独观察编码切换后未过沿的发放保持和下个登记沿。 |
| COV-ACCEPT · CK-ACCEPT | CASE-ACCEPT 用先前额度构造相邻、可区分的入口。沿前分别采接受、写请求和实际 RAM 使能及数据。CASE-ACCEPT-NO-CREDIT 的单沿探针要求看到三项均低，借沿后实际发放区分首发组。后续未出现探针身份由 checker 持续比较。 |
| COV-FIFO · CK-FIFO、CK-CAPACITY | CASE-BOUNDARY 采空且 ready、实际首写、满等待和首次移除。CASE-FIFO-WRAP 采未满并发的实际写、目标握手及读写下标，物理回绕须同一操作沿前看到 3、沿后看到 0。公开顺序比较可另证明跨回绕长度的交付序列。 |
| COV-DELIVER · CK-DELIVER | CASE-NORMAL 由沿前有效且不 ready 的连续观察区分单沿和多沿反压，恢复采同一可见字段向量的握手，并单列等待中实际写后项。CASE-DELIVERY-FIELDS 在同一轨迹的实际握手之间采单字段变化及边界位对照。独立预写向量和 FIFO 身份由 checker 核对。 |
| COV-ZERO · CK-ZERO | CASE-ZERO 用实际写数据和槽下标记录排在受阻非零前项之后的零项。零消费要求沿前内部有效、原始 opcode 为零、实际移除且外部 valid 低，逐项交叉 ready 及实际写。CASE-ZERO-EMPTY 另采已知空、队首无效、opcode 为零且无实际移除。 |
| COV-RECLAIM · CK-RECLAIM | CASE-RECLAIM 比较实际事件及沿后结清电平，区分空时发放、禁发时用尽最后一个额度且队列仍有项、同沿补发及单独移除。checker 按独立账本对账，队列义务单独终结。 |
| COV-RESET · CK-RESET | CASE-RECOVERY 在断言前观察额度和占用的四种组合，分别采异步传播、保持沿、释放未过沿、首个登记发放和首笔实际握手。首笔握手 bin 只表示看到公共握手，checker 继续对账新旧身份和尾部无额外交付。 |

联合 bin 在真实 Toffee 覆盖点中列出可区分的有限组合，沿用正权重组、点和交叉的 100% 目标。没有绑定的内部信号使用 `None`；依赖它的 bin 保持未命中。后继队首或发放相位可作为 checker 的区分性证据，其适用范围由对应场景约束。后续环境自检要核对直接绑定和正反向采样，并用实际完整运行的功能覆盖 JSON 核对正式组计数、自检隔离及未命中项。当前实现只提供 reached 的采样路径；checked 需要同轮独立比较及完成证据。上表保留既有必验场景、矩阵的缺口和出域责任。

## 事务环境接口与实际观察

根 `conftest.py` 按例创建并登记原生实例，构造器 argv 携带请求 seed。当前 Picker
构建内的 DUT 与 XComm SWIG 模块共用迭代器注册。fixture 若发现事件向量被绑定到 DUT
迭代器，则在开启环境前恢复生成的 XComm 迭代器注册。环境使用单个 `Execution` 和
`XCommClockBackend` 管理时钟及 Toffee Agent。场景顺序等待公开 API，时序推进经
`env.cycle()` 交给 Execution，五个数据和控制输入由 Driver 独占。

| 场景调用 | 准入与实际观察 |
| --- | --- |
| `Flit(word, fields)` 或 `Flit.from_fields(word, **fields)` | `word` 是 115 位无符号整数，作为原始激励。字段期望必须完整，按 `OUTPUT_FIELDS` 顺序冻结为 14 项，各项按 `FIELD_WIDTHS` 检查。命名构造报告未知及缺失字段。拒绝布尔值、负值、越宽值和可变位置向量。原始字与字段期望由调用者分别给定，比较器可以识别两者不一致。 |
| `await env.set_controls(link_state=..., ready=...)` | `link_state` 为 0–3 的整数，`ready` 为布尔值，省略或传 `None` 表示保持。返回同一时钟位置的稳定快照。编码 2 用于候选发放，0/1/3 用于禁发或门控探针。生产状态及转换表待确认。 |
| `await env.set_reset(asserted)` | 参数必须为布尔值。入口在断言、保持及释放期间静默。返回未跨沿的稳定快照。断言后核对复位传播并撤销本地未终结身份和未用额度，下一次提交在新复位区间取新身份。 |
| `await env.cycle(flit=None, link_state=..., ready=..., no_credit_probe=False)` | 普通提交须为冻结的 `Flit`、处于释放复位区间并具有从先前比较过的发放事件结转的额度。调用返回一次上升沿的 `CycleResult`。零余额实验必须显式启用布尔 `no_credit_probe=True` 并给定 Flit；有旧额度时拒绝该模式。探针只发一个沿，无自动重试，首发沿的新额度只能用于后续沿。复位期间的 valid 压力留在本 API 范围外。 |

`env.cycle()` 先在 `CombStable` 后保存沿前镜像，再由 Toffee SamplingMonitor 在下一上升沿同步
冻结沿后镜像。原生沿订阅按事务启动并释放，环境以 native half tick 检验采样相位。
`offered` 是提交意图分配的本地 UID，`flit_driven` 和 `before.flit_word` 来自实际引脚。
`ingress_eligible` 根据沿前实测余额、valid 和复位确定该 flit 的资格。空闲沿或余额不可观察
时返回 `None`。模型余额承担准入和独立比较，实际沿前余额承担资格观察。该顶层无入口 ready
或逐笔确认。`accepted` 记录沿前三个内部使能（接受条件、入队请求和 RAM 写使能）均为高
并经该上升沿采样的 UID，写数据有绑定时还须比较。`rejected` 记录三者均为低的已驱动探针
UID。缺失事件或数据观察会保留未结义务。

沿后有效字段是队首呈现。由沿前实际 `valid && ready` 的上升沿才将对应 UID 记为
`completed`。隐藏的零项要观察到沿前有效内部队首、零 opcode 及实际移除才记为
`zero_removed`。复位传播确认后的撤销记录在 `ledger`，与交付和内部消费分别结账。
用 `latest` 查看最近快照，`pending` 和 `ledger` 查看仍待结清及已记录的 UID。
覆盖与比较使用同一对快照各采样一次。监视器按精确的 Picker 层级及位宽绑定内部观察，
缺项见 `missing_observations`，对应内部事件 bin 保持未命中。物理下标用于检查下标推进，
身份由输入顺序绑定。

调用者显式控制停止发放、排空以及需要的复位。`drain(timeout_cycles=...)` 有界等待数据义务
结清，`finish(timeout_cycles=4, observe_cycles=2)` 还要求未用额度为零并比较至少两个空闲
尾沿。两者只在调用者设定的控制下推进入口静默的采样沿。结清电平只表示余额状态，队列和 UID 另行对账。
正常退出要求已完成 `finish()`。fixture 遇到异常时释放 Execution、Backend 和原生实例，
保留用例原始失败。

### 基础 API 测试的单笔历史

本计划复用 `CASE-ACCEPT`、`CASE-NORMAL` 和 `CASE-RECLAIM` 的部分义务。
固定非零输入字 `0x602580000000000857292d402c019`，按 `OUTPUT_FIELDS` 顺序给出完整期望
`(0x9, 0x401, 0x805, 0x25A, 0x5CA, 0x01, 0x100000000001, 1, 0, 1, 0, 1, 0x101, 0)`。
调用者直接比较固定字段，期望独立于实测输出和运行时模型。向量区分等宽的身份字段、地址
高低端和 MPAM 标志。入口位序与叶块候选规则追溯到接收设计文档 P-CREDIT、P-ACCEPT、
P-FIFO、P-DELIVERY、P-RECLAIM（第 117–187、207–223 行）和同基线
`inputs/rtl/LCredit2Decoupled.sv` 第 77–98、126–165 行。

| 公开操作 | 沿前到沿后的固定预期 |
| --- | --- |
| fixture 建立复位后空区间 | `latest` 的 reset 为低，发放为低、结清为高、输出无效，且无未结 UID。 |
| `cycle(link_state=2)` | 沿前空闲、额度 0、未登记发放。沿后发放为高、额度 1、结清为低，仍无有效输出。 |
| `set_controls(link_state=0)` | 同一 half tick 内仍为已登记的发放高电平，保留唯一旧额度。编码 0 用于该叶块禁发实验。 |
| `cycle(flit, ready=True)` | 沿前实际输入 valid 和原字匹配、旧额度为 1、可观察入口资格为真，三个入口使能均高。沿前空且 ready，禁止旁路交付。沿后发放为低、额度 0、结清为高、首次有效呈现等于预写的完整字段向量。唯一 UID 已被接受，仍待交付。 |
| `cycle()` | 沿前用同一完整向量比较实际握手，交付上述唯一 UID。沿后无有效输出、无新发放且结清为高。 |
| `finish()` | 数据和余额自然结清，`pending` 为空、UID 为 `completed`，两个尾沿无额外呈现、移除或发放。期间无需额外复位。 |

关键成对对照沿用或核对既有设施自检。仅翻转预写 QoS 最低位、保持实际输入字相同，应在写入沿
后的首次有效呈现暴露字段错误。保持 ready 为低时应一直保留完整字段和 UID，两沿截止时仍有欠账，
恢复 ready 后才能结清。零余额普通提交须在推进或建立 UID 前被拒。另在独立空区间用显式探针
交叉首发沿，沿前无资格且无接受、请求或 RAM 写，沿后发放才可供后续合法提交。区分出域探针
与有旧额度的正对照，探针及未获独立确认的状态或字段位型均只提供叶块观察。

端口可达性来自复位、实际发放和随后使用该额度的顺序。生产编码、采样、复位协调与回收缺少独立
合同，匹配的候选规则结论仍为 `UNCERTAIN`，五项 OPEN 继续按设计规格追踪。以上为下一阶段
的基础功能测试计划，已有 `results/20261207T041806Z-39e574ab` 的设施自检提供接口对照。

### 稳态 RUN 的单笔 SnpShared API 正例

`tests/test_rxsnp_steady_run_api.py::test_snp_shared_uses_prior_credit_in_steady_run`
在 `public-292ba8ef6 / DefaultConfig` 上检查 `CASE-GRANT`、`CASE-ACCEPT` 与
`CASE-NORMAL` 各自适用于本笔的登记发放、入口捕获和唯一非零交付。

本节点依据设计规格“Stage 28 稳态 RUN 增量来源”。Master 恢复记录
`26a0701fae5242148cacbd63121fc9e9` 的批准限于此一节点。
`operator_inputs/chi-eb-rxsnp-contract-evidence.md` 的 SHA-256 为
`503b01b5c1c155366c7d9577fae6cd9c3002e721349e2feefc82c07a4cbae6ee`，
`operator_inputs/rxsnp-steady-run-approval.md` 的 SHA-256 为
`1ee946104ddbe8a4d0fc28290df788c8804cc0f830af96c5f50c1f6b972b83a9`。
Arm IHI 0050E.b (ID081621) PDF 的操作者核对摘要为
`02c120e91b28b93d115341ed63c3a3fd83b5e4fb30e6ceb8f0f2df7a2b1431a2`。
两份增量材料尚未进入启动输入账本。

在 fixture 建立的清洁复位区间，以编码 2 保持 RUN 并持续允许下游接收。最多等待
四个采样沿，只有沿后观察到真实登记 grant 才在随后沿提交。以固定单核绑定的
`SrcID=2`、非转发 opcode `0x01`、`TxnID=0x3A7` 及非 MMIO 的
64 字节对齐物理地址 `0x81234540` 构造输入，协议地址右移 3 位。
发射前独立给定 115 位输入字 `0x00000000812345404000001D38020` 和按
`OUTPUT_FIELDS` 顺序的完整期望
`(0, 2, 0x3A7, 0, 0, 0x01, 0x102468A8, 0, 0, 0, 0, 0, 0, 0)`。

节点由已登记的 `native_dut` fixture 和现有公开 `open_environment` 建立原生环境。
经同一 Driver、Monitor 和 Checker 核对沿前输入、资格、三项捕获使能和 UID，
比较写入沿后的首次有效呈现及下一上升沿的真实握手，两个相位都比较十四字段。
继续检查两个 RUN 尾沿无额外写入、呈现、移除或交付，经 `drain(timeout_cycles=0)`
核对唯一 UID 已交付、无未结数据或遗漏观察。每拍继续比较 credit 与结清电平，
持续 RUN 允许存在未用 credit。父级排空、FLITPEND、STOP、端到端响应、容量及复位
验收在此节点范围之外，五项 OPEN 与旧探针的 `UNCERTAIN` 沿用。

## 参考模型的依据和提交边界

适用对象为 `public-292ba8ef6 / DefaultConfig` 的单一 RX SNP 样本实例
`XSTop.core_with_l2.l2top.inner_l2cache.linkMonitor.LCredit2Decoupled_rxsnp`。
根 `workspace.json` 的 DUT 绑定和 `inputs/context/baseline.json` 确定实例及基线。
一份已发未用 credit 预留一个容量单位，一笔被接受的 115 位 flit 占一个槽位。
每次 flit 提交在源侧取得 `UID(epoch, ordinal)`。复位断言递增 epoch，提交序号从 1
重新开始，计入显式零余额探针。物理槽号可在 0–3 回绕，不参与 UID 或返回字段的匹配。

| 判据 | 来源、适用域及保留项 |
| --- | --- |
| 四个容量单位、信用与排队的守恒 | 设计规格“合法前态与观察边界”和接收文档第 73–86、117–169 行。以复位空历史为起点，令 I 为未用额度份数、Q 为逻辑队列条目数。发放占用一份空余，接受把一份旧预留转换为一个队列条目，移除释放一个队列条目。检查 `0 ≤ I`、`0 ≤ Q` 和 `I + Q ≤ 4`。有限轨迹的区分力及于所选前态，普遍可达性由 OPEN-REACH-01 承接。 |
| 沿前资格、登记发放、链路值与结清 | 接收文档 P-CREDIT、P-ACCEPT、P-RECLAIM（第 117–151、207–223 行）。候选规则按驱动编码 2 与沿前余量发放，只有沿前 I 非零才允许普通提交；沿后 I 为零可与沿后非空并存。编码、发用相位与结清极性的依据是叶块实现描述，生产状态表、上游实际取样及父级回收仍待 OPEN-SPEC-01、OPEN-ENV-01。 |
| 有序呈现、零分类和十四字段 | 接收文档 P-FIFO、P-DELIVERY、P-ZERO（第 153–205 行）及设计规格入口与 RAM 位片表。只处理旧队首，同沿接受的新项排在队尾。原始入口字与预写字段向量分别给定；字段向量的 opcode 只作候选分类，RAM 字按另一套布局由预写字段构造。端口位形、零 opcode 和字段抽样只支持本叶块的物理表征，OPEN-SPEC-01 保留实际编码和消费者语义。 |
| 本地撤销、完成及禁止副作用 | 接收文档 P-RESET（第 225–241 行）和本规格的端口事务与采样。比较异步断言稳定后的逻辑空状态及保持沿，旧 RAM 内容在输出无效时无字段比较义务。有限排空预算取决于测试提供的 ready；两端协调和一般进展归 OPEN-ENV-01。OPEN-VERIFY-01 与 OPEN-CHECKER-01 分别保留独立语义证据和内部事件定位的缺口。 |

`CreditEnvironment` 先驱动原始字和控制，再核对沿前及沿后实测输入镜像。
`ResourceModel.predict` 只用已提交的抽象余额与队列、冻结的 offer、驱动端 ready
及链路值计算候选下一状态。复位保持由驱动命令选择。每个非复位沿从同一旧状态决定
发放、接受和移除，先比较沿前呈现和沿后状态及事件，随后提交预测。
`CreditChecker` 分别比较实际发放、接受、写请求、RAM 写、队首和实际移除。
槽号检查用实测沿前槽号为相对起点，要求实测沿后槽号按**预测**事件保持或模四推进，
即使事件使能缺失也可比较这一关系。缺失的使能仍是单独的观察义务。实测位型、余额、
槽号和后继结果只用于比较、完成记账或归因。出现失配时留存已观察的接受及未结 UID，
模型保持最后一次通过比较的提交状态。真实非零握手、可绑定的零项内部移除、确认传播的
异步撤销分别终结义务。额度余额与 UID 在有界排空和至少两沿静默尾部各自对账。

### 模型自检用固定历史

以下为手工给出的下一阶段对照。每条轨迹从独立的已释放复位空区间开始，首沿前
`(I, Q) = (0, 0)`、发放低、结清高、输出无效。A 使用上文的固定原始字和十四字段。
Z 的固定原始字是 `0x602580000000000817292d402c019`，对应 opcode `0x00`。
H 的固定原始字是 `0x602580000000000c17292d402c019`，对应 opcode `0x10`。
Z 与 H 的其余十三字段均取 A 的固定值。在表中 G 是沿后登记发放，I 是沿后未用份数，
方括号内按队首到队尾列出沿后身份。队首为非零时比较全部十四字段；零项以内部队首和
移除观察为准。

| 沿 | 驱动 `(link_state, ready, offer)` | 沿后 `(G, I, 队列)` | 接受或结束事件 |
| --- | --- | --- | --- |
| 1 | `(2, 0, P)`，显式零余额 A 探针 | `(1, 1, [])` | P 拒绝，接受、写请求、RAM 写均低。 |
| 2 | `(2, 1, A)` | `(1, 1, [A])` | 接受 A；沿前为空，ready 高也无直通交付。 |
| 3 | `(2, 0, Z1)` | `(1, 1, [A, Z1])` | 接受 Z1，保持 A 的有效和完整字段。 |
| 4 | `(2, 0, Z2)` | `(1, 1, [A, Z1, Z2])` | 接受与 Z1 同字的 Z2；两个 UID 不同，两者均在 A 之后。 |
| 5 | `(0, 1, H)` | `(0, 0, [Z1, Z2, H])` | 接受 H 且实际交付 A；结清高，仍有三项。 |
| 6 | `(0, 0, —)` | `(0, 0, [Z2, H])` | 仅内部移除 Z1，外部无效。 |
| 7 | `(0, 1, —)` | `(0, 0, [H])` | 仅内部移除 Z2，无外部交付，沿后首次呈现 H。 |
| 8 | `(0, 0, —)` | `(0, 0, [H])` | 等待 H，比较 opcode 位 4 及其余十三字段。 |
| 9–11 | 每沿 `(0, 1, —)` | 每沿 `(0, 0, [])` | 仅沿 9 交付 H，后两个沿静默。 |

成对反例分别冻结一个错误规则。沿 1 允许借用同沿发放会错误接受 P；沿 2 是有旧份额的
正对照，且把沿 2 编码单独改为 0 得 `(0, 0, [A])`，单独花费与同沿补发可区分。
在沿 3–4 提前移除零项或以后写优先会破坏 A 的保持；在沿 6 合并移除相邻零项会提前
呈现 H，错误地要求 ready 则会留下 Z1。在沿 7–9 用四位 opcode 判零会把 H 错记为
内部移除。保持 A 原始字、只把预写 `qos` 从 `0x9` 改为 `0x8`，应首先在沿 2 的
沿后字段比较中报错。地址位 44 或 MPAM 标志的独立单字段对照可沿用上文位形表。检查槽号推进时，可对照
写使能缺失但两端槽号均可见的沿 2。正确的模四推进满足槽号关系，单独冻结沿后写槽号
应触发比较差异。两种观察仍缺实际写使能证据。

满容量对照从复位起让 `link_state=2`、`ready=0`。沿 1–4 无 offer，依次得到
`(G,I)=(1,1),(1,2),(1,3),(1,4)` 且 Q 恒为 0。沿 5–8 每沿提交一笔 A 形状的
新身份 F1–F4，G 恒为 0，I 依次为 3、2、1、0，Q 逐步增至 4。沿 9 只把 ready
改为 1，交付 F1 后得到 `(0, 0, [F2, F3, F4])`。沿 10 恢复 ready 为 0，
得到 `(1, 1, [F2, F3, F4])`。如果沿 9 保持反压，沿 9–10 都仍满且无发放。
错误地用沿后槽位做发放决定会提前一沿发放。沿 11 用 `(0, 1, F5)` 消耗唯一额度并
交付 F2；沿 12–14 保持编码 0、ready 高、入口静默，依序交付 F3、F4、F5，再检查
两个静默尾沿。

跨 epoch 对照先发放两份，再以编码 0、ready 低接受 A，得到 `(0, 1, [A])`。
时钟静止时断言复位，须立即清零额度及队列并将 `(E, 1)` 标为 cancelled，外部
`(grant, reclaim, valid)=(0,1,0)`。保持沿和无沿释放都无旧项事件。释放后先用编码 2
发放，再以编码 0、ready 高提交 H。首次写入沿只呈现 H，下一沿才交付 `(E+1, 1)`，
随后观察两个静默尾沿。对应的无复位对照在 ready 变高后交付旧 A，仍保留一份额度。
漏清旧项、把撤销记成交付、混用新旧余额或仅以 ordinal 对账均会违背上述固定义务。

这些固定答案用于区分模型或比较器的错误规则。计划中的轨迹及错误对照待模型自检阶段执行，
其通过只说明选定样本下的自检结果。独立协议正确性、生产可达域和覆盖结论另由原阶段证据承接。

## 结构化场景与矩阵

```yaml
kind: verification
dut: l_credit2_decoupled
behavior_matrix:
  - scenario: CASE-GRANT
    outcome: "连续通知、非满饱和、同沿发放与接受"
    status: planned
  - scenario: CASE-GRANT-STATE-PROBE
    outcome: "编码门控及登记相位"
    status: planned
  - scenario: CASE-ACCEPT
    outcome: "沿前有额度的入口事件与实际捕获"
    status: planned
  - scenario: CASE-ACCEPT-NO-CREDIT
    outcome: "零余额无副作用探针"
    status: planned
  - scenario: CASE-BOUNDARY
    outcome: "空无旁路、四槽满等待、首释放"
    status: planned
  - scenario: CASE-FIFO-WRAP
    outcome: "非空未满同沿写读及双向回绕"
    status: planned
  - scenario: CASE-CAPACITY
    outcome: "容量约束的有限轨迹"
    status: planned
  - scenario: CASE-NORMAL
    outcome: "非零组合呈现、单沿及多沿反压保持、恢复握手"
    status: planned
  - scenario: CASE-DELIVERY-FIELDS
    outcome: "十四字段位形辨别与单字段对照"
    status: planned
  - scenario: CASE-ZERO
    outcome: "前项阻挡、相邻零项、ready 高低及并发写入"
    status: planned
  - scenario: CASE-ZERO-EMPTY
    outcome: "空读残留零与有效零队首对照"
    status: planned
  - scenario: CASE-RECLAIM
    outcome: "结清与排空分离、同沿补发"
    status: planned
  - scenario: CASE-RECOVERY
    outcome: "异步撤销且仅以新额度恢复"
    status: planned
  - scenario: CASE-LEAF-RULE-BASIS
    outcome: "叶块候选资源及事务规则的独立正确性"
    status: gap
    reason: "OPEN-SPEC-01、OPEN-VERIFY-01。现有发放、FIFO 与撤销规则主要来自 RTL2Spec 和当前闭包。设计/接口负责人须给出适用的独立合同，验证负责人须用独立期望复验受影响的对照，逐项限定已确认语义和剩余缺口。"
  - scenario: CASE-CAPACITY-PROOF
    outcome: "顶层复位可达性与容量归纳证明"
    status: gap
    reason: "OPEN-REACH-01。有限轨迹不能关闭普遍性，验证负责人须交同配置顶层归纳证明、实际事件绑定与非空见证。"
  - scenario: CASE-FIFO-EVENT-BINDING
    outcome: "直接观察写入、空读零和指针事件"
    status: gap
    reason: "OPEN-VERIFY-01、OPEN-CHECKER-01。内部事件未从顶层导出，待原生绑定或等价同配置观察与独立 AST/source map，公开后果只能支撑可区分的子义务。"
  - scenario: CASE-LINK-STATE
    outcome: "生产状态编码、合法转换与在途保留"
    status: gap
    reason: "OPEN-SPEC-01。LinkMonitor 与链路控制负责人提供适用状态表、采样窗口和真实驱动路径，再以集成轨迹闭合。"
  - scenario: CASE-SOURCE-CREDIT
    outcome: "实际发送端取样、使用与跨复位作废"
    status: gap
    reason: "OPEN-SPEC-01、OPEN-ENV-01。发送端与集成负责人提供合同、时钟连接及对端实际累计证据，叶块缺对端确认口。"
  - scenario: CASE-FLIT-SEMANTICS
    outcome: "生产合法 opcode、字段语义与消费者重组"
    status: gap
    reason: "OPEN-SPEC-01。协议和两端负责人提供受控本地规格、生产路径与消费者重组观测。"
  - scenario: CASE-PARENT-RECLAIM
    outcome: "父级回收或切换决策"
    status: gap
    reason: "OPEN-SPEC-01、OPEN-ENV-01。LinkMonitor 负责人提供连接及取样轨迹、回收许可和排空合同。"
  - scenario: CASE-RESET-COORDINATION
    outcome: "父级和两端复位协调"
    status: gap
    reason: "OPEN-ENV-01。时钟、复位及两端负责人提供本基线连接、时序条款及端点账本轨迹。"
  - scenario: CASE-SINK-PROGRESS
    outcome: "下游进展界限及链路关闭终态"
    status: gap
    reason: "OPEN-ENV-01。下游及集成负责人提供公平性或有界等待的适用条件、关闭责任和对应轨迹或证明。"
  - scenario: CASE-FIFO-LOCAL-FULL
    outcome: "支撑 FIFO 局部满时写入并移除"
    status: out-of-domain
    reason: "局部端点压力超出当前顶层复位可达流量。强制内部指针或写使能不能提供顶层见证，支撑 FIFO 验证承接局部接口。"
  - scenario: CASE-PER-FLIT-RESPONSE
    outcome: "独立逐笔响应、重放或错误回执"
    status: out-of-domain
    reason: "该切点没有响应路径或重放及错误端口，响应类事务由上层接口负责人承接。"
scenarios:
  - id: CASE-GRANT
    requirement: LC2D-CREDIT
    stimulus: "链路控制代驱 io_state_state=2。复位后空队列且 io_in_flitv=0，逐沿观察四份发放及第五沿容量饱和。另从空区间只等沿 1 的首次发放，发送端在沿 2 用这份额度脉冲 io_in_flitv，io_out_ready=0，容量仍许可发放。以沿 2 保持 valid 低作对照，后续禁发并使用最后一份以辨别净余额。"
    expected: "DUT 沿后 io_in_lcrdv 在第一组依次为 1、1、1、1、0，连续高每周期一份。第二组沿 2 同时发放和捕获，I 保持 1，对照组 I 变为 2。后续只用一份时，同沿组结清，对照组仍有一份。禁止把发放高周期合并、把新发放优先抵扣旧额度或在 P=Q 时多发。"
    oracle: "CK-GRANT。四槽固定配置和预定输入历史上的独立整数账本。发放编码、登记相位和本地余额更新来自 CK-GRANT 的实现候选。"
    completion: "逐沿比较沿后发放和结清，内部可见时比对 I/P/Q 与实际接收。已写身份逐笔交付，剩余额度用完或由测试复位撤销。"
    status: active
  - id: CASE-GRANT-STATE-PROBE
    requirement: LC2D-CREDIT
    stimulus: "链路控制代驱先从空队列和一份已发额度开始，在非采样相位从编码 2 切到 0、1、3 中的一个，三个值各独立重建前态。低于四槽预算且入口保持无提交，分别采改变后但未到时钟沿、禁发沿后、切回 2 后但未到沿及恢复沿后。保持 2 的同历史为对照。"
    expected: "禁发切换后至下一沿前 io_in_lcrdv 保持先前高电平，禁发沿后为低。切回 2 在新沿前仍低，有空位的下一沿后才变高。无提交时禁发保持原额度，禁止切换自行清账或插入发放。"
    oracle: "CK-GRANT。从复位、一次预期发放和无提交历史固定余额。编码集合和输出登记相位依 CK-GRANT 候选，仅作 2 位端口探针。"
    completion: "观察三个编码各自进出 2 的相位及结清保持，逐沿对账高周期，结束时复位撤销未用额度。"
    status: active
  - id: CASE-ACCEPT
    requirement: LC2D-ACCEPT
    stimulus: "复位后沿 1、2 保持编码 2 且无入口以取得两份额度。发送端代驱 io_in_flit[114:0] 和 io_in_flitv，在下游 io_out_ready=0 时连续两个上升沿送不同的 A、B，每沿一条。主组保持 2。另在同样历史下切到禁发编码并保持反压，按端口探针对照。"
    expected: "沿前资格满足时每沿一个 accept、一个写请求及一次实际写入，连续高 valid 两沿是两个入口事件。禁发和反压均不直接挡住已具额度的接受。禁止漏写、同沿双写、等待 ready 才写或把两个沿合并。"
    oracle: "CK-ACCEPT。由已预定且单独核对的旧额度、A/B 原始位型和发射次序计算事件。接受和同沿写入规则依 CK-ACCEPT 候选。"
    completion: "核对沿前 accept、queue.io_enq_valid 与实际 queue.do_enq 或 RAM W0_en，补记写入地址及 W0_data。恢复 ready 后依次比较 A、B 的沿前握手，再检查空闲沿。仅可见交付时保留直接写入相位缺口。"
    status: active
  - id: CASE-ACCEPT-NO-CREDIT
    requirement: LC2D-ACCEPT
    stimulus: "各从独立复位空区间开始，沿前 I=0，发送端代驱单沿脉冲 io_in_flitv 和独有标记 X。分别让该沿禁发和满足首发条件，io_out_ready=1。下一沿清 valid。若探针沿禁发，清 valid 后切到编码 2。两组均在已有登记发放的后续沿以旧额度资格送不同的控制项 A。"
    expected: "探针沿无接受请求、无实际写入和外部握手。允许发放的一组沿后照常通知首份且 I=1，禁发组不发。弃用 X 后无重试、延后写入或外部交付，实际有效交付仅 A 一次。"
    oracle: "CK-ACCEPT。由复位零余额、事先指定的单沿 X 和合规对照 A 形成判据。首发不能供同沿使用是 CK-ACCEPT 的本地候选。探针超出候选发送许可。"
    completion: "核对探针沿和首发沿的写请求及写使能，持续观察至 A 握手及随后的空闲沿。仅凭公开端口可约束可观察副作用，直接未写入仍依赖绑定。"
    status: active
  - id: CASE-BOUNDARY
    requirement: LC2D-FIFO
    stimulus: "从复位保持编码 2，源端不提交并先等四份逐沿发放。空时下游置 io_out_ready=1，发送端随后在同样 ready 下写入 A。首写沿后将 ready 拉低，用其余三份连续送 B、C、D，保持满态至少两沿。禁止新入口。释放组提高 ready 一沿，等待对照仍保持低一沿。释放后一沿把 ready 拉低并保持编码 2。"
    expected: "空时无读推进。A 首写沿无外部握手，沿后才呈现 A。满等待沿 Q=4，保持 A 无写读。释放沿只移除沿前 A，沿后 Q=3 且发放为低。下一沿才登记新的发放，同时只等待 B。持续阻塞的对照没有移除或新发放。禁止旁路、覆盖、提前计入释放或重复交付。"
    oracle: "CK-FIFO。输入侧预定 A–D 及四次配额许可建立身份 FIFO，容量四槽来自当前配置。空、满、释放顺序依 CK-FIFO 与 CK-GRANT 候选。"
    completion: "沿前记录实际写读和握手，沿后核对计数、发放与新队首。用返还后登记的额度可补写 E 并复核满边界，再令 ready 保持高，按 B、C、D、E 的真实握手逐笔结清并检查无额外事件。"
    status: active
  - id: CASE-FIFO-WRAP
    requirement: LC2D-FIFO
    stimulus: "从复位空区间在编码 2 下取得四份，ready=0 时写 A、B，此时 I=2、Q=2。随后连续四个上升沿 ready=1 且入口 valid=1，分别提交 C、D、E、F。C、D 使用已存额度，后续不提前使用当沿发放。另对照一次只读或只写，采其占用差异。"
    expected: "四次并发在沿前依次握手 A、B、C、D，捕获 C、D、E、F。每沿两位置各前进，沿后 Q 均为 2。以六次实际写和后续第六次移除覆盖读写地址 3→0。只读/只写分别 Q 减一/增一。禁止按新写条目交付、指针停留或跳项，开始并发时 P=Q 的释放不给该沿增加发放。"
    oracle: "CK-FIFO。由写入及消费累计次数模四预测槽次序，以输入身份队列独立预测旧队首和整数净占用。FIFO、发放及回绕行为当前为 CK-FIFO 候选。"
    completion: "采沿前地址和写读使能与沿后占用，比较六个真实目标握手及空闲尾部。公开端口可验证跨回绕长度的顺序，精确物理指针停留或跳转须有内部地址绑定。"
    status: active
  - id: CASE-CAPACITY
    requirement: LC2D-CAPACITY
    stimulus: "共享 CASE-BOUNDARY、CASE-FIFO-WRAP、CASE-ZERO 的独立端口前态，逐沿同时采发放、入口请求及写入和队首移除。通过 CASE-BOUNDARY 的四槽满且首释放构造零余额，另可单列一次额外 valid 探针，并和合法满释放对照。"
    expected: "从复位到排空逐沿比较 I+P=4、0≤Q≤P≤4、I+Q≤4 和请求与实际写入同沿。预期满时无接受或新发放，移除只影响后续预算。禁止满时扣额却没有捕获，也禁止额外探针变成新身份。"
    oracle: "CK-CAPACITY。槽位容量与按历史计算的额度和队列账本，期望值独立于实际 I/P/Q 读数。CK-CAPACITY 的规则属于当前实现候选和待证明安全性质。"
    completion: "逐沿对账全部观察事件及队列终态，保留有限的空、满、并发、回绕见证。内部绑定缺失时只比较可见后果，顶层普遍性由 CASE-CAPACITY-PROOF 承接。"
    status: active
  - id: CASE-NORMAL
    requirement: LC2D-DELIVERY
    stimulus: "从已观察且核对的旧额度送非零 A，沿后待其有效。下游代驱 io_out_ready=0，分别保持一个或多个采样沿。多沿组在等待中另用已发额度写 B。两组均在恢复前比较等待快照，随后提升 ready。无反压的同字段单项作为交付相位对照。"
    expected: "等待沿 io_out_valid=1，十四字段等于 A，写 B 后仍为 A，等待期间无移除。恢复沿实际握手只能取沿前 A，沿后才可呈现 B。禁止 valid 撤回、字段改变、等待时丢项、抢先交付或重复。"
    oracle: "CK-DELIVER。以写入前冻结的 A、B 字段向量及输入身份 FIFO 为比较来源，物理位序和有效性规则属 CK-DELIVER 候选。"
    completion: "沿前同时采 valid、ready 和十四字段，分别比较 A 与 B 的真实握手及实际移除。主动停止入口并使 ready 连续为高完成定向排空，再观察至少两个无额外事件的采样沿。"
    status: active
  - id: CASE-DELIVERY-FIELDS
    requirement: LC2D-DELIVERY
    stimulus: "按正文固定向量和单字段对照，由发送端代驱已获额度后的 io_in_flit[114:0]，以本地 opcode 非零类别为主。相邻身份取不同模式。选一对重复在反压中写后项并恢复 ready。opcode 最高位的零对照走 CASE-ZERO 的内部路径。"
    expected: "真实非零握手沿全部十四字段逐项全宽等于冻结向量，单字段对照只允许指定字段相应变化。禁止移位、字段串换、符号扩展、边界位丢失或读到后项。无效输出字段无事务语义。"
    oracle: "CK-DELIVER。输入侧冻结的字段值与物理端口映射写成带版本的向量，CK-DELIVER 界定位传递表征。布局来源只支持此物理切点，实际生产合法性和消费者重组由 CASE-FLIT-SEMANTICS 承接。"
    completion: "保留原始 115 位和每个沿前实际握手的十四字段，按失败字段报告差异。控制间确认匹配所选身份和唯一交付，等待样本另核对字段保持。"
    status: active
  - id: CASE-ZERO
    requirement: LC2D-ZERO
    stimulus: "编码 2 从空取四份。ready=0 时用三份先送非零 A，再送相邻零 opcode Z1、Z2，零项的其他字段不同。保持 A 阻塞至少一沿，随后 ready=1 交付 A。第一轮 Z1 到队首时拉低 ready，用第四份同时写非零 B。下一沿 Z2 为首且 ready=1。第二轮互换零队首两沿的 ready 值，其余刺激保持。另把给定零项改为非零 opcode 作同位型控制。"
    expected: "A 未移除时两零项不越序。A 握手后的相邻两个沿分别消费 Z1、Z2，均无外部 valid 或握手，任一 ready 取值相同。与 B 写同沿净占用不变，B 随后才握手。非零控制在 ready=0 时保持并等待。禁止跳零、同沿消费两个、按 ready 门控零消费或把零项当作目标交付。"
    oracle: "CK-ZERO。用独立分配的 A、Z1、Z2、B 身份和冻结 opcode 位型追踪 FIFO 顺序。零分支和释放相位为 CK-ZERO 的本地实现候选。"
    completion: "逐沿观察有效内部队首、opcode、实际移除与 io_out_valid，沿后比较占用和下一队首。逐个在实际内部移除沿销账零项，A、B 用真实握手销账。无内部绑定时记录后继推进和发放后果，仅在分辨力范围内判定。"
    status: active
  - id: CASE-ZERO-EMPTY
    requirement: LC2D-ZERO
    stimulus: "从空区间取得四份额度，连续四沿写入首项为零且其余为非零的不同身份序列，保持 ready=1 直到四项都移除。沿后读位置回到存过零的第一槽。保持无入口并分别以 ready=0、1 观察空读零。有效首零沿作为对照，之后还可送新非零 B 核对读位置和输出未被空读推进。"
    expected: "有效首零有且仅有一次内部移除。空读返回同样 opcode 时内部队首无效，无零选择、实际移除、读指针推进及目标握手。禁止把残留数据值作为有效性或额外消费。"
    oracle: "CK-ZERO。从四个输入身份的顺序及独立计数构造空且回读首槽。队列零规则与无效语义来自 CK-ZERO 候选。"
    completion: "以实际内部有效、原始 opcode、零选择、移除及读位置对比两种历史，并核对 B 交付。仅公开 valid 低及 B 可见时保留空读零无内部推进的直接缺口。"
    status: active
  - id: CASE-RECLAIM
    requirement: LC2D-RECLAIM
    stimulus: "空队列从复位取得一份，链路控制代驱禁发编码并在无提交的指定窗口停留。下游 ready=0，随后发送端使用最后一份写 A。继续禁发且无入口，之后下游仅移除 A。成对历史在使用最后一份的同沿保持编码 2 且槽位许可，形成同沿补发。"
    expected: "空且 I>0 时 io_reclaimLCredit 为低，禁发不改变已有额度。最后一份用尽后非空也应为高，实际仅移除 A 时仍为高。同沿补发则沿后保持低。禁止将 empty、target ready、状态变化或单次移除直接解释为额度结清。"
    oracle: "CK-RECLAIM。使用预期发放和预定接受数量计算未用余额，以输入身份和实际握手后果区分占用。零检测的正确性依据仅为 CK-RECLAIM 实现候选。"
    completion: "在切换后未到采样沿、余额改变前后、仅移除前后检查组合电平。A 单独按握手销账，未用额度在试验尾部使用或复位撤销。"
    status: active
  - id: CASE-RECOVERY
    requirement: LC2D-RESET
    stimulus: "独立建四种前态 (I,Q)=(0,0)、(1,0)、(0,1)、(1,1)。从复位发一份后禁发可建仅余额，使用最后一份且 ready=0 可建仅数据，先发两份，随后保持禁发并写一份，建立并存。部分有额度样本在最近沿后 grant 仍为高时断言。复位控制在两个时钟沿之间拉高 reset，保持至少一个上升沿，下游在断言后可置 ready=1。保持期可在时钟稳定后驱动单沿仅复位探针 R，释放前清 valid。避开时钟沿释放，保持编码 2，首发沿不给正常入口，之后用新区间先前登记的额度送新身份 N。"
    expected: "无时钟沿的传播后 grant/reclaim/valid 为 0/1/0，复位保持沿禁止接受、有效移除、RAM 写入和旧身份交付。释放至首沿前仍无新发放或有效数据，首合格沿后仅登记一份，沿前余额为零。首个新区间有效目标握手必须为 N。禁止复位只等时钟才生效、释放即发、把旧额度或旧条目带入新区间。无效 payload 可保留旧值或未知。"
    oracle: "CK-RESET。固定复位起点和预置的新旧区间身份与预算，不读取 RAM 清零作为判据。异步叶块复位与恢复规则来自 CK-RESET 候选。"
    completion: "核对断言前、无时钟沿的传播后、保持沿前后、释放到首沿前、首发沿后和 N 握手沿的义务。将旧未用额度与未消费身份按本地规则各撤销一次，R 从未获资格，继续观察无旧项或 R 交付。两端同步与正式释放由 CASE-RESET-COORDINATION 承接。"
    status: active
  - id: CASE-LEAF-RULE-BASIS
    requirement: LC2D-CREDIT
    stimulus: "复用七个必验 CASE 的叶块前态和端口事件。取得受控合同后对照其适用域，补齐能区分原先候选规则与合同的输入历史。"
    expected: "由独立条款确定发放与消费先后、有效条目保持、零选择、余额指示和本地复位终态。记录实际差异，禁止以 DUT 输出或沿后状态生成应答。"
    oracle: "CK-GRANT 为代表。其余叶块语义分别由 CK-ACCEPT、CK-FIFO、CK-DELIVER、CK-ZERO、CK-RECLAIM、CK-RESET 追溯至各自待取得的独立依据。"
    completion: "由独立条款覆盖的每项义务须具实际观察、比较和对应终态。缺失条款或观察的子义务继续保留 gap。"
    status: deferred
    reason: "OPEN-SPEC-01、OPEN-VERIFY-01。现有发放、FIFO 与撤销规则主要来自 RTL2Spec 和当前闭包。设计/接口负责人须给出适用的独立合同，验证负责人须用独立期望复验受影响的对照，逐项限定已确认语义和剩余缺口。"
  - id: CASE-CAPACITY-PROOF
    requirement: LC2D-CAPACITY
    stimulus: "在真实顶层限定复位已传播和非复位上升沿控制值已知，覆盖空写、满首次释放、未满并发及读写回绕见证。正常发送的额度约束和另列的端口探针分别说明适用范围。"
    expected: "对所有受约束历史证明 I+P=4、Q≤P、请求与实际写入同沿以及满时不可接受。实际移除不可提前成为本沿可发资源。"
    oracle: "CK-CAPACITY。由固定四槽、输入历史规则及设计规格的归纳候选建立性质，验证用形式化绑定和适用合同仍待取得。"
    completion: "保留同配置可复核的性质证明及前态可达见证，涵盖零和非零移除。"
    status: deferred
    reason: "OPEN-REACH-01。有限轨迹不能关闭普遍性，验证负责人须交同配置顶层归纳证明、实际事件绑定与非空见证。"
  - id: CASE-FIFO-EVENT-BINDING
    requirement: LC2D-FIFO
    stimulus: "复用 CASE-ACCEPT、CASE-BOUNDARY、CASE-FIFO-WRAP、CASE-ZERO-EMPTY 和 CASE-RECOVERY 的输入历史。"
    expected: "沿前分别辨认写请求、真实 RAM 写、队首有效和实际移除，沿后辨认地址推进、计数和复位传播。禁止把单独低外部 valid 当作任一内部条件已经成立。"
    oracle: "CK-FIFO。使用各场景已冻结的历史及相关 CK-* 候选。待同配置原生层级观察及独立源码绑定确认实际采样点。"
    completion: "验证负责人须出具同一执行的精确信号、位宽、采样相位及有区分力的写读事件。"
    status: deferred
    reason: "OPEN-VERIFY-01、OPEN-CHECKER-01。内部事件未从顶层导出，待原生绑定或等价同配置观察与独立 AST/source map，公开后果只能支撑可区分的子义务。"
  - id: CASE-LINK-STATE
    requirement: LC2D-LINK-STATE
    stimulus: "获正式合同后在当前基线由真实 LinkMonitor 状态生产端驱动合法驻留与切换，预留未用额度和排队身份。分别采生产端变化相位和叶块沿前 state、入口及沿后 grant。"
    expected: "按获批状态表比较允许编码、切换时序与额度、条目处置。禁止把编码探针当生产合法证据，禁止擅自取消旧身份。"
    oracle: "CK-LINK-STATE。待独立状态表、连线及接口条款。"
    completion: "逐次对账生产转换及在途身份保留、交付或撤销边界。"
    status: deferred
    reason: "OPEN-SPEC-01。LinkMonitor 与链路控制负责人提供适用状态表、采样窗口和真实驱动路径，再以集成轨迹闭合。"
  - id: CASE-SOURCE-CREDIT
    requirement: LC2D-SOURCE-CREDIT
    stimulus: "获发送合同后由实际链路和发送端运行首发、连续通知、禁发残余及跨复位历史，采 DUT 登记沿后 io_in_lcrdv 与发送端实际累计相位、入口沿前 valid 和 payload、接受与写入。"
    expected: "依独立许可规则逐周期对账取得和逐笔花费，禁止重复计费、提前使用本沿新通知或跨区间使用已撤额度。"
    oracle: "CK-SOURCE-CREDIT。待独立发送端采样、同步、额度使用条款。"
    completion: "每笔对端收到的额度须用掉、保留或按合同撤销，合法入口交接实际写入和终态。"
    status: deferred
    reason: "OPEN-SPEC-01、OPEN-ENV-01。发送端与集成负责人提供合同、时钟连接及对端实际累计证据，叶块缺对端确认口。"
  - id: CASE-FLIT-SEMANTICS
    requirement: LC2D-FLIT-SEMANTICS
    stimulus: "获协议后由真实生产端生成合法非零及适用的零类别，交叉地址高位、MPAM 和保留位规则。保存生产端原始编码、沿前入口 115 位及真实目标握手沿的全部字段。"
    expected: "按适用修订核对位宽、位序、单位、对齐、重组及零项规则。禁止因叶块截取形状补零或放行任意可表示位型。"
    oracle: "CK-FLIT-SEMANTICS。待独立协议版本及生产端打包和消费者解释合同。"
    completion: "逐身份对账生产编码到实际消费者终态，适用的零类别须有独立终态及对应事件证据。"
    status: deferred
    reason: "OPEN-SPEC-01。协议和两端负责人提供受控本地规格、生产路径与消费者重组观测。"
  - id: CASE-PARENT-RECLAIM
    requirement: LC2D-PARENT-RECLAIM
    stimulus: "依待取得的父级合同，分别建立 I=0 且 Q>0、I>0 且 Q=0，再由真实 LinkMonitor 发起回收或切换。采父级取样点的结清、排空、决策与在途身份。"
    expected: "按独立决策与排空条款比较可否切换和先后顺序，禁止凭叶块结清一项信号宣告排空、回收或旧项终止。"
    oracle: "CK-PARENT-RECLAIM。待独立回收协议、父级连线与消费时序。"
    completion: "逐请求确认实际决策及各在途身份终态。"
    status: deferred
    reason: "OPEN-SPEC-01、OPEN-ENV-01。LinkMonitor 负责人提供连接及取样轨迹、回收许可和排空合同。"
  - id: CASE-RESET-COORDINATION
    requirement: LC2D-RESET-COORDINATION
    stimulus: "在仅有余额、仅有数据和并存前态，以待确认的真实复位树重启两端。分别记录两端实际时钟、断言、释放同步、余额历史和首笔新收发。"
    expected: "依独立条款比较释放、弃用旧额度及在途处置顺序，禁止使用旧区间余额或在恢复许可之前出现端点接受。重合沿规则由集成证据决定。"
    oracle: "CK-RESET-COORDINATION。待独立时钟与复位连接、同步和端点合同。"
    completion: "对账每一旧身份及额度的撤销或约定终态，并比较首笔真实新事务。"
    status: deferred
    reason: "OPEN-ENV-01。时钟、复位及两端负责人提供本基线连接、时序条款及端点账本轨迹。"
  - id: CASE-SINK-PROGRESS
    requirement: LC2D-SINK-PROGRESS
    stimulus: "真实下游按待确定的 ready 合同施加及解除反压，以同一非零身份记录首次有效、逐沿等待、实际交付或撤销。定向叶块轨迹由 CASE-NORMAL 主动恢复 ready。"
    expected: "用合同给定的公平性、起算相位与等待界限比较进展，并核对关闭时的未结义务。禁止把有限试验窗口当作系统等待上界，禁止未实际握手就销账。"
    oracle: "CK-SINK-PROGRESS。待目标及 LinkMonitor 的 ready 生成、计时与关闭规则。"
    completion: "逐身份记录已交付、合同撤销与未结项，取得界限及集成证据后关闭。"
    status: deferred
    reason: "OPEN-ENV-01。下游及集成负责人提供公平性或有界等待的适用条件、关闭责任和对应轨迹或证明。"
  - id: CASE-FIFO-LOCAL-FULL
    requirement: LC2D-FIFO
    stimulus: "支撑 Queue4_CHISNP 的独立接口可讨论局部满且移除就绪时的写请求。叶块无从公开端口直接驱动该内部请求的合法历史。"
    expected: "局部同沿换槽的接受与身份顺序由支撑 FIFO 合同规定。叶块顶层仍按 CK-CAPACITY 核对满时不可接受和满首次释放。"
    oracle: "CK-FIFO。局部可放行路径见设计规格 CK-FIFO 的实现定位，顶层可达性由 OPEN-REACH-01 承接。"
    completion: "如纳入另行授权的支撑模块检查，由其负责人观察实际写移除、占用和有序交付。"
    status: out-of-domain
    reason: "局部端点压力超出当前顶层复位可达流量。强制内部指针或写使能不能提供顶层见证，支撑 FIFO 验证承接局部接口。"
  - id: CASE-PER-FLIT-RESPONSE
    requirement: LC2D-DELIVERY
    stimulus: "叶块接口只有入口提交、登记额度、目标交付、结清及复位控制。支持逐笔响应的上层事务由其生产者与消费者合同定义。"
    expected: "本层的非零握手、本地零消费和复位撤销均按相应场景终结。禁止把 grant 或结清当成逐笔应答。"
    oracle: "CK-DELIVER。设计规格 P-DELIVERY 的职责和实际顶层端口清单。"
    completion: "待负责响应的上层有其独立合同与响应绑定时，在该层核对请求和响应身份。"
    status: out-of-domain
    reason: "该切点没有响应路径或重放及错误端口，响应类事务由上层接口负责人承接。"
```


## Stage 29 场景与测试入口核对

盘点登记的 `ut_project/tests` 与现有原生 API 测试。下表的两个既有节点指向
先前的定向签名记录，源文件 SHA-256 分别与对应回执一致。

- 稳态 RUN 节点为 `tests/test_rxsnp_steady_run_api.py::test_snp_shared_uses_prior_credit_in_steady_run`。
  seed 1，`PASS` 仅适用于操作者批准的单笔 SnpShared 叶级历史，包括先前额度、
  入口捕获、首次呈现及同一 UID 的唯一非零握手。两个尾沿均保持 RUN，允许剩余未用
  credit。父级排空、FLITPEND、STOP、端到端响应、容量和复位仍由原条目承接。
  签名回执 (归档路径：`../../../results/20261207T081650Z-f6e4d577/receipt.json`) · 逐例记录 (归档路径：`../../../results/20261207T081650Z-f6e4d577/cases.json`)
- 旧探针节点为 `tests/test_api.py::test_single_flit_uses_registered_credit_and_completes`。
  seed 1，`UNCERTAIN`。固定单笔核对同 half tick 切至禁发、三个写入使能及 RAM
  字、首次呈现及次沿握手、末份花费后结清以及两个静默尾沿。字段位置和候选规则
  的依据仍为 `inferred`。
  签名回执 (归档路径：`../../../results/20261207T043846Z-8aac0fba/receipt.json`) · 逐例记录 (归档路径：`../../../results/20261207T043846Z-8aac0fba/cases.json`)

Stage 29 为下表登记了待实现模板。14.1 通过登记的 `env` fixture 实现这 13 个入口。
完整 nodeid 由 `tests/test_leaf_scenarios.py::` 接函数名构成。入口、计划沿与断言
可在同一文件核对，定向执行证据见本节下方。场景源码 (归档路径：`../../../tests/test_leaf_scenarios.py`)

| Active 场景 | 既有入口与证据所及 | 14.1 入口及逐项义务 |
| --- | --- | --- |
| `CASE-GRANT` | 稳态 RUN 节点检查从空区间取到登记额度以及随后使用，尾沿继续经过 checker。 | `test_grant_streak_saturation_and_concurrent_spend` 比较固定五沿 `1,1,1,1,0`、逐周期计份和同沿发用与仅发的净余额。 |
| `CASE-GRANT-STATE-PROBE` | 旧探针有切到 0 的无沿快照，未声明此场景且只检查单向的子义务。 | `test_registered_grant_across_leaf_state_changes` 分别重建 2→0/1/3→2 和保持 2 的对照，比较无沿保持、禁发沿、首个恢复发放沿及余额。 |
| `CASE-ACCEPT` | 两个节点实际检查单笔旧额度与写入；旧探针另比较固定 RAM 字。 | `test_adjacent_credited_flits_capture_under_backpressure` 对照保持 2 与禁发，用连续两个有效沿在反压下写 A、B，核对各沿写入地址、RAM 字和按序交付。 |
| `CASE-ACCEPT-NO-CREDIT` | 环境自检检查首发沿零余额探针，功能入口尚缺。 | `test_zero_balance_probe_cannot_borrow_first_grant` 对照禁发与首发的 X 脉冲，检查实际未写、无后续副作用及仅 A 完成。 |
| `CASE-BOUNDARY` | 两个节点有单笔空首写的无旁路子对照，未声明此场景。 | `test_fifo_empty_full_and_first_release` 构造空读、满等待、首次释放与延迟再发，对照持续阻塞并以 E 检查恢复容量。 |
| `CASE-FIFO-WRAP` | 既有功能入口只写读单笔。 | `test_fifo_concurrent_read_write_and_two_pointer_wraps` 比较四个同沿写读、单向操作对照、读写各自 3→0 和六笔按序交付。 |
| `CASE-CAPACITY` | 稳态 RUN 批准范围不含容量，有限资源账本已有模型自检。 | `test_capacity_ledger_on_finite_leaf_histories` 对空、满、首释放、并发、回绕及零移除逐沿核对 I/P/Q、请求及实际写入，保留归纳证明缺口。 |
| `CASE-NORMAL` | 两个节点均比较无反压时的首次呈现和次沿唯一握手。 | `test_delivery_retains_head_under_backpressure` 比较单沿和多沿等待时的完整 A 向量、多沿中实际写 B、恢复沿只握手 A 及随后 B 的终态。 |
| `CASE-DELIVERY-FIELDS` | 两个节点比较各自固定的十四字段，未执行逐字段输入变化或身份顺序控制。 | `test_delivery_field_bit_controls_and_identity` 比较冻结的单字段及边界位对照、身份换序、反压写后项与真实握手。 |
| `CASE-ZERO` | 环境自检有一次零项移除同时写入。 | `test_zero_heads_remove_once_with_ready_and_write_controls` 检查受阻 A 后的相邻零项、两种 ready 排列、B 并发写入及相同字段的 opcode 位 4 非零控制。 |
| `CASE-ZERO-EMPTY` | 尚无空读回返至存过零值槽位的功能入口。 | `test_empty_stale_zero_read_never_consumes` 比较有效零移除与回绕后残留零的两种 ready 观察，检查读位置与新 B。直接零选择仍需同相位观察。 |
| `CASE-RECLAIM` | 旧探针检查空且有额度、禁发切换、非空且用尽及随后交付。 | `test_reclaim_tracks_credit_during_dwell_refill_and_removal` 补禁发驻留、最后一份同沿补发与单独花费对照，以及余额相反时仅移除前后的结清保持。 |
| `CASE-RECOVERY` | 环境自检检查 I/Q 并存时的异步取消，尚无四前态下的恢复功能入口。 | `test_reset_revokes_four_prestates_then_delivers_new_uid` 检查四种前态、无沿断言、保持、无沿释放、首发与新 UID 交付。保持复位的 valid 探针 R 为可选隔离刺激，当前公开 API 对复位中提交直接拒绝，该刺激仍缺 DUT 观察。 |

### 14.1 定向执行与适用域

13 个节点逐沿使用公开的 `env.cycle`、`set_controls` 和 `set_reset`。在驱动前安排旧余额、
预期登记发放、固定输入字、十四字段及身份移除事件。从该历史推算槽号、占用和各 UID 的终态。
原生沿前核对入口字、资格、接受、写请求、RAM 写使能和数据、读使能及有效握手。沿后比较首次
呈现、新队首、额度及槽号。源身份用复位区间和提交序号表示，结清后再核对两个静默沿。
所有这些节点均用相同的四槽候选合同进行叶块表征。生产域批准限于上文既有的单笔 SnpShared。

| 范围 | 适用依据及剩余项 |
| --- | --- |
| 有先前额度的提交、反压和容量序列 | 从复位和实测且已比较的逐沿发放形成前态。准入只用旧额度。多笔与字段变化是叶块可达历史或物理口位型，实际生产取样、发送方编码、消费者语义及普遍容量证明仍由对应 deferred 项承接。 |
| 编码切换、禁发后的旧额度、空/满时零余额 valid | 这些是 CK-GRANT、CK-ACCEPT 的隔离叶块探针。无额度提交只脉冲一沿。满首次释放采用带/不带探针的同沿匹配历史。父级 STOP、排空与回收决策仍 OPEN。 |
| 两零、空槽残留零及 opcode 位 4 | 零项使用已登记旧额度，实际内部读与目标交付按不同终态对账。零项生产合法性待独立协议条款。补充波形可见 dequeue-ready 和实际读，`_GEN` 本身在该 FST 信号目录中缺失。 |
| 异步复位 | 四种 I/Q 历史通过正常发放和已接受提交构造。断言时撤销本地身份和额度，释放后只用新区间额度。保持期间入口静默；复位 valid 探针和父级复位协调仍待证据。 |

定向回执 `results/20261207T083259Z-5169dc13` 覆盖表中全部 13 个精确 nodeid。
13 个节点均完成 setup、call、teardown 和预定断言，记录为 **UNCERTAIN**，0 PASS、
0 FAIL、0 ERROR。叶块规则的依据级别仍为 `inferred`。请求与各节点声明的 native seed
均为 1，fixture 构造原生 DUT 时传入 `+verilator+seed+1`。所用原生类为
`DUTl_credit2_decoupled`，构建 ID
`349bca26bbd0ecaa311cac0225580cf593dacc90f0d9f80c0d189ba50755852d`。
签名回执 (归档路径：`../../../results/20261207T083259Z-5169dc13/receipt.json`) · 逐例记录 (归档路径：`../../../results/20261207T083259Z-5169dc13/cases.json`) · 原生构建与覆盖产物 (归档路径：`../../../results/20261207T083259Z-5169dc13/manifest.json`)

- `CASE-ZERO` 的 `dut-9.fst` 在波形时间 `[20,24)` 和 `[50,54)` 对应两种 ready 排列。沿前
  20 与 52 的外部 ready 为 0，内部队首有效，opcode 为 0，内部 dequeue-ready 和实际读均为 1。
  20 的 RAM 写使能同时为 1。随后的上升沿分别推进到读位置 2 和 3。匹配的非零对照在
  `[80,82)` 的 opcode 为 `0x10`，沿前 ready 为 0 时 dequeue-ready 和实际读均为 0，
  即使该沿实际写入后项也保持原队首。原始波形 (归档路径：`../../../results/20261207T083259Z-5169dc13/waveforms/main/dut-9.fst`)
- `CASE-ZERO-EMPTY` 的 `dut-10.fst` 对照 `[12,14)`、`[20,24)`。沿前 12 有有效零项且实际读
  为 1，上升沿 13 读位置从 0 进到 1。读位置回到 0 后，沿前 20 和 22 都见到 opcode 为 0、
  内部队首无效、实际读为 0，dequeue-ready 分别随外部 ready 取 0、1。上升沿 21 和 23
  都保持读位置 0。原始波形 (归档路径：`../../../results/20261207T083259Z-5169dc13/waveforms/main/dut-10.fst`)

首轮 `results/20261207T083133Z-652adf7a` 的 10 FAIL、3 UNCERTAIN 保留原始判定。新测试
误把 RAM 位片用于入口翻位。以 `CASE-ACCEPT` 为例，先前在入口翻 bit 88 试图改变
txnID[0]，设计规格的入口列给出 bit 15，bit 88 实属地址字段。修正源位选择后用相同
节点与断言定向复验。首轮签名回执 (归档路径：`../../../results/20261207T083133Z-652adf7a/receipt.json`) · 首轮逐例记录 (归档路径：`../../../results/20261207T083133Z-652adf7a/cases.json`)

14.1 最终签名定向回执记录了同一组 13 个精确节点，seed 1，全部为 `UNCERTAIN`。
全量对账使用这份回执的节点和原始判定。上文引用的定向波形仍对应各自的原始运行。
最终定向回执 (归档路径：`../../../results/20261207T083632Z-60c9b34c/receipt.json`) · 逐例记录 (归档路径：`../../../results/20261207T083632Z-60c9b34c/cases.json`)

全量对账同时引用此前的环境运行自检、构造器 seed 和事务输入自检、参考模型自检记录。
环境运行回执 (归档路径：`../../../results/20261207T042927Z-56a7216c/receipt.json`) · 环境输入回执 (归档路径：`../../../results/20261207T042334Z-a806d51e/receipt.json`) · 参考模型回执 (归档路径：`../../../results/20261207T043425Z-99ec4b3e/receipt.json`)

结构化场景状态、覆盖目标、九个 deferred 与两个 out-of-domain 的责任和五项 OPEN 的
关闭条件沿用原规格。完整选择与综合失败审阅由父阶段执行。
[OPEN 项及关闭条件](../design/l_credit2_decoupled.md#open-项与关闭条件)


## 既有规格记录

以下保留入库前的规格、基线观察及独立依据。旧状态描述属于其原记录，当前本轮交付及未闭环范围以正文和来源清单为准。

### LCredit2Decoupled — Verification spec

状态：草稿，尚未实现验证。

#### 范围与假设

TODO

#### 要求到验证项

| 设计要求 ID | 场景与合法前态 | 独立预期依据 | 观察与 checker | 用例/覆盖 |
|---|---|---|---|---|

#### 完成条件与缺口

TODO
#### 接入状态（2026-11-16）

`l2/l_credit2_decoupled` 当前为显式失败骨架，尚未完成真实 DUT 环境、合法激励、独立 oracle、checker 或覆盖。源码和 RTL 的绑定见对应设计规格及 `ucv info`。

本 DUT 负责自身合同，父级负责跨接口协作。参数变体逐一记录实际选择与结果；先审查合同是否一致，再决定完整 testbench 的复用。未执行的构建、冒烟及功能回归保持未验证。

## Schema2 入库与复验

- [RTL2Spec 来源逐行映射](l_credit2_decoupled-line-map.md) 保留规格段落与原证据的对应关系。
- 来源：Master `8800` / `task-000087` / `5c509efd85f845d98616278f616a48d9`，签名全量 `results/20261207T101120Z-742e4984`。
- Master 项目语义：`INCOMPLETE`；功能覆盖 100.0% 仅适用于已登记计分范围。未确认要求和排除项保持原结论。
- [来源清单](../../../manifest/l_credit2_decoupled-ucagent.json) 保存收据哈希、逐节点结果和迁移关系。测试入口为当前 suite 的 `ucv run --dut`，历史单项目入口仅用于说明原运行。
