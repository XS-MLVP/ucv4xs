

## 跨基线复用范围

本工程绑定 `public-9b0eeb0a5 / DefaultConfig`。以下正文保留 `public-292ba8ef6` 上 `task-000090` 的原始规格及结论。两个基线的 `PrefetchReceiver.sv` 仅首行生成器版本注释不同，顶层与原生构建选项一致。复用仅覆盖该叶级 RTL，父级行为和产品合同仍需独立确认。

原任务全选 31 PASS，原始行覆盖率 3/5（60%），验证结论为 **INCOMPLETE**，保留 7 项未确认要求。该覆盖率来自旧任务。原件哈希、收据及用例映射见[来源清单](../../../manifest/prefetch_receiver.json)。

# prefetch_receiver 验证规格

## 范围与证据边界

本规格承接 [已复核设计规格](../design/prefetch_receiver.md) 的八个行为组、七条要求和八个检查点，适用于 `dut:l2/prefetch_receiver`、`public-292ba8ef6 / DefaultConfig` 的组合叶级 `PrefetchReceiver`。`UTProject(inspect)` 受理一个叶级 RTL 文件及两份 RTL2Spec 派生文档。三项候选要求的 basis 为 `inferred`。四项独立合同、集成、系统四态和执行证据要求保持 OPEN。叶级二态位型的可编码性、生产者是否能在某段历史中发出该向量、该向量是否符合产品合同，分别取证。

### 叶级端口事务和完成事件

| 环节 | 端点、信号和时点 | 事务形态与条件 |
| --- | --- | --- |
| 使能声明 | 集成侧控制生产者在 DUT 输入 `io_enable` 提供 0 或 1 | 每个窗口保持实时电平至稳定采样。叶级前提为完整已知二态输入。 |
| 入口声明 | 上游入口生产者在 DUT 输入 `io_recv_addr_valid` 提供 0 或 1，并在 `io_recv_addr_bits_addr[63:0]` 提供当前无符号位向量，在 `io_recv_addr_bits_pfSource[4:0]` 提供当前来源 0–31 | 控制和载荷都保持至本窗采样。入口有效是电平，叶级无 ready 或接受沿。低有效时仍提交完整向量用于结构观察。 |
| 请求呈现 | DUT 将 `io_req_valid`、`io_req_bits_tag[31:0]`、`io_req_bits_set[9:0]`、`io_req_bits_pfSource[4:0]` 呈现在叶级输出边界。叶级观察端同时记录四个输入和这四个输出。 | 电平与载荷随当前输入组合传播。变化后在首个稳定窗口读取，无 DUT 时钟采样沿。候选激活条件为双控制高时资格为 1。载荷在四格均传播并比较。资格高只呈现请求资格。 |
| 窗口结清 | 叶级观察端以输入向量及窗序号关联实测结果，核对原样输入、同窗身份和全部四个输出字段。 | 观察的是稳定电平。窗口结清是比较义务，无硬件握手、单周期接收脉冲、延迟确认或在途条目。下一窗可保持或替换任一输入。 |

初窗由首次完整驱动建立。下一窗可改变控制、地址和来源，各窗均先稳定再采样。一个控制保持跨多个稳定窗仍是电平，不计为多个硬件接受。输入缺失、错窗或未建立稳定采样是设施或证据问题。给定已知稳定输入，任何可观察的输出 X/Z 或字段不符应保留为比较失败。处于转换中的物理电平、毛刺、建立保持和父级实际采样沿各需相应证据。

### 来源与责任承接

| 来源或行为 | 叶级映射与适用范围 | 追溯与关闭责任 |
| --- | --- | --- |
| 集成使能与入口有效 | `io_enable`、`io_recv_addr_valid` 控制稳定 `io_req_valid`，不改变三项候选载荷 | `FC-VALID` / `P-VALID` / `CK-VALID` |
| 上游地址 | `io_recv_addr_bits_addr` 映射到 tag 和 set。操作者旁证的高 16 位补零限于所指 L1 stream/stride、Berti、SMS 路径。叶级继续检查这 16 位和低 6 位的候选不变性。 | `FC-ADDRESS` / `P-ADDRESS` / `CK-ADDRESS`。地址单位、范围、对齐及消费者精度由合同和集成侧确认。 |
| 上游来源 | `io_recv_addr_bits_pfSource` 映射到五位输出。操作者给出 16 路结构上界 `{0x0A,0x0B,0x0C,0x0E,0x11}`，对应 `MemReqSource` SMS、Stream、Stride、Berti、Unknown fallback。`PfSource` 为另一套枚举。叶级继续检查全部 32 个二态位型。 | `FC-SOURCE` / `P-SOURCE` / `CK-SOURCE`。结构上界不证明各码可达、fallback 合法或其他码非法。 |
| 相邻稳定窗 | 两控制位与当前载荷可共同变化，比较每一个端点。双低可跨窗保持，新载荷仍逐窗呈现。 | `FC-CONCURRENT` / `CK-COVER-CONCURRENT` 同时关联三项候选要求。 |
| 产品准入与独立语义 | 资格、地址语义、来源编码、生产历史及非法处置的产品依据缺失。 | `G-CONTRACT` / `OPEN-CONTRACT-01` / `CK-OPEN-CONTRACT`，由产品或接口负责人提供当前版本条款。 |
| 父级捕获与交付 | 叶级只呈现稳定资格和三项载荷。所指父级两级 valid、复位及入队结构为取证定位。 | `G-PARENT` / `OPEN-PARENT-01` / `CK-OPEN-PARENT`，由集成侧验证采样、接受与消费。 |
| 系统四态 | 叶级本轮只施加已知二态。未知控制、载荷与接收端比较规则待确认。 | `G-X` / `OPEN-X-01` / `CK-OPEN-X`，旧验证矩阵称 `G-FOUR-STATE`。 |
| 构建、执行与覆盖 | 已签名叶级运行按各自选择和指纹复用。当前全量发布、原生验收和适用属性证据各自待核对。 | `G-EXEC` / `OPEN-EXEC-01` / `CK-OPEN-EXEC`，由验证及覆盖策略负责人承接。 |

父级原文未受理。以上生产旁证只定位当前基线所指路径，其他生产路径、逐码历史和 fallback 的适用条件尚无受理依据，保留在合同缺口。产品准入和父级运行时事件仍需独立合同及集成取证。[父级结构旁证](../../../manifest/prefetch_receiver.json) (public-292ba8ef6-父级结构旁证)

## 候选判据与独立性

| 检查点 | 发射前 expected 来源、单位与适用域 | 成对对照及代表性错误 |
| --- | --- | --- |
| `CK-VALID` | 受理 RTL2Spec 第 90–104 行的候选四格表。按使能、入口 valid 的顺序，00、01、10、11 分别期望 0、0、0、1。输入快照确定本窗控制格。 | 固定非零载荷跨四格。01、10 分别暴露 OR 或单路门控，00 和 11 区分常量。再在各格改变载荷，要求资格恒定且三载荷按当前向量更新。 |
| `CK-ADDRESS` | 受理 RTL2Spec 第 106–120 行的位号表。对无符号输入图样先以 64 作整除，再以 1024 求商和余数，余数为 set，所得商对 `2^32` 取余为 tag。这是在候选字节偏移坐标下的分解。产品地址单位由独立合同确认。独热固定答案另外核对 tag 位 0、31 及 set 位 0、9。 | 对 5/6/15/16/47/48 分别施加独热，期望 `(tag,set)` 依次为 `(0,0)`、`(0,1)`、`(0,0x200)`、`(1,0)`、`(0x80000000,0)`、`(0,0)`。基准与忽略位变体比较全部四输出，可区分偏移、字段互换、截断和位泄漏。 |
| `CK-SOURCE` | 受理 RTL2Spec 第 122–136 行的候选等值关系。逐位比较本窗输入中的五位来源编码，编码值是透明位向量。 | 固定控制与地址时成对比较 `0x00` 和 `0x10`，来源只差最高位，其他三输出相等。全域含零和最大值，区分截断、位序变换、重编码、默认值和串扰。 |
| `CK-COVER-CONCURRENT` | 受理 RTL2Spec 第 387–399 行和设计规格固定五窗向量。以输入决定窗身份和三载荷是否变化，每窗单独计算，反对照使用上一窗固定 expected。 | 低资格和各重开窗均使用当前新载荷。保留正确五窗作为正对照，再对每个转换后窗把任一载荷期望换为上一窗对应字段。要求明确拒绝该窗该字段，可识别一窗滞后、旧值保持、清零或混合配对。 |
| `CK-OPEN-X` | 一位按位与的语言性质可独立限定 `0 & X/Z = 0`，无已知零且含 X/Z 时结果为 X。系统是否允许未知、载荷逐位传播与接收比较依据仍待确认。 | 按未来合同选择已知零、已知一与 X/Z 对照，并为地址和来源设置可辨识的已知/未知位，要求采样保留每位状态。 |

固定答案、位号核对、算术分解和成对性质均从输入建立。当前叶级模型在 `ut_project/model.py` 发射前求 expected，`ut_project/checker.py` 用实测输入和输出进行定位比较。RTL2Spec 受理文档提供的三项映射语义源于 RTL，候选比较的信用限于 characterization。`OPEN-CONTRACT-01` 仍需启动时已受理、字节未变并适用于该基线的独立产品材料，取得后按受理流程复核。负对照修改预期或核对关系，检验观察和比较的区分力。当前规格无 RTL mutation 结果。

## 公开组合事务 API

场景通过登记的 `env` fixture 调用 `await env.check_window(request, expected=expected)`，取得 `StableWindow`。事务类型从 `ut_project.transactions` 导入，环境从 `ut_project.env` 加载。工程的 `pytest.ini` 将其父目录加入 pytest 导入路径，fixture、checker、覆盖和用例共享同一个工程命名空间。原生实例由 fixture 从工具登记的 `dut.prefetch_receiver` 加载。

| API 阶段 | 义务与观察 |
| --- | --- |
| 准入 | `WindowInputs(enable, recv_valid, address, source)` 要求完整的无符号已知二态字段，宽度依次为 1、1、64、5。关键字缺失或未知由构造器报 `TypeError`。调用时必须传入完整的 `WindowInputs` 与 `WindowOutputs(valid, tag, set_index, source)`，预期字段宽度依次为 1、32、10、5。任一字段为负、越宽或未知，如 `"X"`、`"Z"`，以字段及位宽 `ValueError` 拒绝。两组宽度在分配窗索引和驱动之前核对。 |
| 发射 | 绑定输入的唯一 Driver 写入当次全部四个字段，调用一次原生 `RefreshComb` 求值。每次调用提交一份完整向量，包括与上一窗相同的字段。 |
| 首个稳定窗 | 原生求值返回后立即采样一次，Monitor 把四入四出及窗索引封装在同一份不可变快照；该快照交给唯一的比较和覆盖链。测试通过事务 API 驱动，时序推进和物理引脚写入属于环境。 |
| 比较与 API 完成 | checker 先校验窗索引，再逐字段比较实测输入对 request、实测输出对 expected，低 valid 时仍比较三项载荷。通过后在同一个消费路径采样覆盖并返回 `StableWindow`。失败按窗号、方向和字段报告，过期样本报告期望与实测窗号，可观察未知值报告窗号与原生端口。失败的已发射窗占用索引且不计成功覆盖，后续相邻关系不能跨该窗。 |
| 生命周期 | 每个 Agent 只在一次 `run()` 上下文内接收窗口。未运行调用、嵌套运行和已关闭后重新进入分别给出 `RuntimeError`；退出释放 Driver 的输入所有权并关闭 checker。 |

叶级没有可观察的入口或目标握手、延迟响应或在途清账。观察到 `valid=1` 只表示该窗的候选请求资格，父级接受和消费仍由 `OPEN-PARENT-01` 跟踪。上述准入覆盖叶级可编码的二态域，包括全部 64 位地址位型和 0–31 的来源编码。生产可达性、合法地址范围和对齐、有效来源码及非法值处置由 `OPEN-CONTRACT-01` 跟踪。四态验证由 `OPEN-X-01` 跟踪。

### 基础 API 测试的最小叶级窗口与对照

单个 A 窗构成最小完整叶级事务，使用非零载荷且能检查 tag 高位。A→B 是最小有区分性的相邻对照，检查撤销资格后的新载荷，B 的来源同时置高位。固定样本取自设计规格的 `CK-COVER-CONCURRENT` 窗 0 和 1。

| 窗口 | request `(enable, recv_valid, address, source)` | expected `(valid, tag, set_index, source)` |
| --- | --- | --- |
| A | `(1, 1, 0x0123800000010055, 0x01)` | `(1, 0x80000001, 0x001, 0x01)` |
| B | `(0, 1, 0x4567400000024082, 0x12)` | `(0, 0x40000002, 0x102, 0x12)` |

- 正向对照在发射前创建固定 expected，逐窗核对返回快照索引、原样输入和四个输出。B 的三个字段与 A 各自不同，可区分保持上一窗、滞后一窗、低 valid 清零及来源高位截断。
- 比较负对照在 A 成功后，对同一个 B request 仅将 expected 的一个字段改成 A 的对应固定值。每个字段分别可用作单错对照，应在 B 的指定字段比较处报错。
- 准入负对照可从 A 单独移除或拼错一个字段，或提供 `address=1<<64`、`source="X"`、`expected.tag=1<<32`。错误请求应在发射前失败，随后合法 A 应取得同一个 Agent 的首个窗口索引 0。边界正向可使用同宽最大值，例如 `address=0xFFFFFFFFFFFFFFFF`、`source=31` 配双高控制，候选 expected 为 `(1, 0xFFFFFFFF, 0x3FF, 31)`。

固定样本、发射前的输入快照计算和成对性质均可建立独立于 DUT 输出的 expected。样本与性质的行为来源为当前 RTL 派生的候选关系，所得证据属于 characterization。产品合法域和独立产品 expected 仍为 OPEN。此节定义后续基础 API 测试，正式场景执行与覆盖复核继续由 `OPEN-EXEC-01` 跟踪。

## 计划场景、合法历史与完成义务

下表的低、高分别指稳定的 `io_req_valid=0`、`1`。每个计划窗口均遵循共同端口事务，由叶级观察端在组合稳定后比较四项输出。active 场景的历史只约束结构可编码的稳定窗。数据和控制可共同变化，也可保持某些字段用来隔离影响。

| 场景与处置 | 合法结构边界及历史 | 低资格结果 | 高资格结果 | 完成与覆盖义务 |
| --- | --- | --- | --- | --- |
| `CASE-VALID` / active | 集成使能与上游入口有效分别取 0、1，构成 00、01、10、11。给每格同一非零载荷作跨格对照，格内再选两组上游地址和来源，使 tag、set、来源三项均有可区分取值，四格共 12 窗。无前置接受或待偿。 | 00、01、10 都为 0，仍呈现当前三载荷。 | 11 为 1，呈现当前三载荷。 | 核对各格资格及独立载荷变化，同一载荷跨格保持三字段相同。保存全部窗口清单和比较义务，四格各有同窗四字段比较通过的样本才取得 `COV-VALID` 信用。 |
| `CASE-ADDRESS` / active | 上游在地址端口施加 0、`2^64−1`、64 个独热位型。在四格控制中以固定来源逐格扫描，随后同格比较忽略位对全零及非零保留位背景的影响。非零保留位背景及其高段、低段忽略位变体各一窗，四格共补 12 个定向窗。 | 三格各 66 个基本窗，比较完整 tag、set，切片外位不影响四项输出。 | 11 的 66 个基本窗，同样核对字段与切片外不变性。 | 264 个基本窗口均逐字段比较，并判定边界两侧及忽略位对照。保留 `COV-ADDRESS` 的 264 个有效组合凭据。额外混合背景只作为补充比较，分箱目标不变。 |
| `CASE-SOURCE` / active | 上游在来源端口逐格提供 0–31。地址固定为设计规格五窗中的第 0 窗地址，候选 tag 为 `0x80000001`，set 为 `0x001`。同格取邻窗或 `0x00/0x10` 对照来隔离来源变化。 | 三格各 32 码，来源完整传播，资格和地址字段不随来源变化。 | 11 的 32 码，来源完整传播，资格和地址字段不随来源变化。 | 四格共 128 个窗口，每窗比较全部字段，同格的非来源三字段相等。仅完整比较通过的窗计入 `COV-SOURCE`，保存 128 格对应证据。 |
| `CASE-CONCURRENT` / active | 由双高稳定窗起步，保持入口有效时撤销和恢复使能，然后保持使能时撤销和恢复入口有效。控制序列为 `11→01→11→10→11`。每步上游同时替换地址和来源，使三项预期载荷均区别于前窗。 | 撤销两窗资格为 0，呈现各自新载荷。补充双低历史要求保持双低期间仍逐窗更新。 | 初窗和两次重开均为 1；重开载荷区别于撤销窗及先前打开窗。 | 五窗全部同窗比较，保存四个转换的双端快照。每个目标转换的双端均比较通过且三载荷按输入预期变化才计入 `COV-CONCURRENT`，目标仍为四种有方向的转换。每个转换后窗逐一替换三个字段，共核对 12 个旧值反对照及其窗口、字段诊断。 |

`CASE-CONCURRENT` 的初始打开与两次重开的检查条件以设计规格的固定五窗为准。四种目标转换的条件分别为 `io_enable:1→0` 和 `0→1` 且入口 valid 为 1，以及 `io_recv_addr_valid:1→0` 和 `0→1` 且使能为 1。转换的两个端点各自稳定后检查。某个物理输入先到达、脉冲宽度和毛刺均未由端点比较证明。对照窗改错的是 expected，同一次 DUT 输入仍属于叶级结构范围，拒绝窗不得计入正式功能分箱或连接相邻转换。

### 大空间的定向与采样

- 资格四格和五位来源可在固定条件下全枚举。地址空间有 `2^64` 种位向量，四格扫描全零、全一和独热基底优先区分每一位的定位错误，混合非零背景另查依赖其他位的错误。已有补充场景的计划是每控制格选 8 个混合 tag/set 背景，每背景使用原样、高段掩码、低段掩码和两段联合掩码四窗，合计 128 个窗。各变体比较全部字段，并与原样窗比较四输出不变性。随机选择记录种子和实际窗口。
- 相邻历史先定向检查两路各自的撤销与恢复。补充抽样从 11 进入连续 2–5 个 00 窗，随后直接回 11 或分别经 01、10 回 11。各历史中每个载荷字段取可区分且互异的值，区分第一窗、双低中的当前值和重开时误用旧资格窗载荷。持续双低取样表示多次稳定观察，没有 DUT 周期长度含义。
- 这些补充样本覆盖混合位交互及两路都撤销的常见窗序。未枚举地址、来源、门控与任意长历史的全笛卡尔积。现有覆盖信用仍限于登记的四组分箱和实际检查条件，物理时序、生产可达历史及产品异常行为由相应范围承接。

### 结果域处置

- `planned` 为规格中的待检查义务。功能结果仍由实际签名运行的逐例判定给出。四个主动场景的共同结果是稳定组合输出，高低资格均比较四项输出。
- `na` 用于本叶级的协议终态。完整叶级无队列状态及 clock、reset、ready、response、error 端口，因此没有叶级握手接受、消费、背压、复位取消、排队、重放或错误响应。父级的接受、队列与复位义务独立保留为 `OPEN-PARENT-01`。
- `CASE-PROPAGATION-TIMING` 为 out-of-domain。稳定端点间的瞬态、物理同时到达及毛刺无当前叶级稳定窗观察或时间合同，若产品需要，交由时序验证或集成负责人按版本化时序合同和适用观察取证。父级采样仍是独立 gap。
- 越宽、缺字段、非法类型及 X/Z 字符串是环境准入反对照。已规划的准入检查拒绝这些软件请求于发射之前。二态端口位型的产品合法性和真实四态信号许可分别留在合同及四态 gap。

## 缺口场景及关闭条件

- `CASE-OPEN-CONTRACT`（deferred）。产品或接口负责人须提供适用当前基线的独立门控规则、地址单位/范围/对齐、来源编码、单码生产可达性、fallback 条件和非法值处置，以及独立可核的 expected。以真实生产者的合法边界和历史确认哪些位型及结果适用，再按该合同补充正反对照和叶级四项比较。所指路径的补零和五来源码上界保留为结构旁证。
- `CASE-OPEN-PARENT`（deferred）。由集成侧按当前 `Prefetcher.pfRcv` 绑定取得父级、生产者及对端原文和合同。操作者旁证定位两级随 valid 捕获、复位清 valid 和使能复位值 1，以及 `pfRcv` 优先选择、按 `set[1:0]` 选 bank 的 `OverwriteQueue`。在确认合法的来件、间隔、竞争、复位、恢复序列后，集成侧应分别记录各级捕获及载荷配对、采样沿和保持条件、仲裁选择、目标 bank 实际接受、覆盖影响、后续交付及该笔消费、复位隔离及首笔恢复。每项用其真实接收端、取样沿和生效条件结清，并核对消费者所需地址精度。当前叶级用例只观察四输出。
- `CASE-OPEN-X`（deferred）。接口负责人确认未知控制和载荷许可、四态传播和接收端比较规则，验证侧取得保真 X/Z 观察。依据合同从完整已知稳定窗开始，保持其余输入，分别将允许的控制或载荷位变为 X/Z，再由叶级观察端在稳定窗逐位比较全部输出。涉及父级相位的要求由集成侧补实际采样。当前二态样本和语言级一位与性质均有各自证据范围。
- `CASE-OPEN-EXEC`（deferred）。复用已发布归档全量 `results/20261208T042636Z-1dbd4502` 和精确定向 `results/20261208T050711Z-d28379e8` 的签名证据，按各自源码、构建、实际 nodeid 选择及种子解释。当前选择的全量发布、同期功能和原生覆盖复核仍待完成，适用综合、断言编译及 formal 各自取证。真实 FAIL、ERROR、XFAIL、XPASS、SKIP 和已记录 UNCERTAIN 按原结果保留。此规格没有新增执行结果。硬件验收保持 INCOMPLETE。[归档全量回执](../../../manifest/prefetch_receiver.json) · [精确定向回执](../../../manifest/prefetch_receiver.json)

### 原生分支适用性

原生门槛仍为 line 99%、branch 99%、toggle 90%。构建 `b847b9131a496eacb4c8fb50cf5eea8348d3d0bc6437584451df535af3c04d09` 的归档和定向 DAT 都只有行与翻转计数，分支为 `not_collected`，有效百分比为空。操作者用同哈希叶 RTL、wrapper 及 Verilator 5.020 与既有覆盖参数复核生成，得到零枚分支计数。if/else 正对照生成分支计数，关覆盖的负对照无计数，Verilator 5.052 生成记录同向支持。该观察只支持精确构建的分支采集适用性判断，无 branch selector 可登记。正式阈值适用裁定、当前全量发布和对应 Checker 验收仍由 `OPEN-EXEC-01` 跟踪。构建或采集配置改变时需重新核对。功能分箱目标沿用现有合同，每个正权重组、点和交叉仍为 100%。[分阶段覆盖审阅](../../../manifest/prefetch_receiver.json) (原生覆盖与全量发布复核) · [操作者生成记录](../../../manifest/prefetch_receiver.json) (L30)

## 结构化追溯

```yaml
kind: verification
dut: prefetch_receiver
behavior_matrix:
  - scenario: CASE-VALID
    requirement: P-VALID
    behavior_group: FC-VALID
    outcome: 低资格三格与双高格的资格电平及全部当前载荷
    result_domain: stable-combinational-output
    status: planned
  - scenario: CASE-VALID
    requirement: P-VALID
    behavior_group: FC-VALID
    outcome: 叶级协议终态，包括握手接受、消费、排队、重放、复位和错误响应
    result_domain: leaf-protocol-terminal-event
    status: na
    reason: 叶级仅有组合输出，无时钟、复位、ready、响应、错误端口或在途状态。适用父级事件由 OPEN-PARENT-01 承接。
  - scenario: CASE-ADDRESS
    requirement: P-ADDRESS
    behavior_group: FC-ADDRESS
    outcome: 四格中的全宽地址切片、边界映射和忽略位不变性
    result_domain: stable-combinational-output
    status: planned
  - scenario: CASE-ADDRESS
    requirement: P-ADDRESS
    behavior_group: FC-ADDRESS
    outcome: 叶级协议终态，包括握手接受、消费、排队、重放、复位和错误响应
    result_domain: leaf-protocol-terminal-event
    status: na
    reason: 叶级仅有组合输出，无时钟、复位、ready、响应、错误端口或在途状态。适用父级事件由 OPEN-PARENT-01 承接。
  - scenario: CASE-SOURCE
    requirement: P-SOURCE
    behavior_group: FC-SOURCE
    outcome: 高低资格在四格控制下的全五位来源和非来源字段独立性
    result_domain: stable-combinational-output
    status: planned
  - scenario: CASE-SOURCE
    requirement: P-SOURCE
    behavior_group: FC-SOURCE
    outcome: 叶级协议终态，包括握手接受、消费、排队、重放、复位和错误响应
    result_domain: leaf-protocol-terminal-event
    status: na
    reason: 叶级仅有组合输出，无时钟、复位、ready、响应、错误端口或在途状态。适用父级事件由 OPEN-PARENT-01 承接。
  - scenario: CASE-CONCURRENT
    requirement: P-VALID
    behavior_group: FC-CONCURRENT
    outcome: 使能与入口有效各自撤销和重开的双端稳定结果，补充双低保持后重开
    result_domain: stable-combinational-output
    status: planned
  - scenario: CASE-CONCURRENT
    requirement: P-VALID
    behavior_group: FC-CONCURRENT
    outcome: 叶级协议终态，包括握手接受、消费、排队、重放、复位和错误响应
    result_domain: leaf-protocol-terminal-event
    status: na
    reason: 叶级仅有组合输出，无时钟、复位、ready、响应、错误端口或在途状态。适用父级事件由 OPEN-PARENT-01 承接。
  - scenario: CASE-OPEN-CONTRACT
    requirement: OPEN-CONTRACT-01
    behavior_group: G-CONTRACT
    outcome: 产品资格、合法结果域与非法值处置
    result_domain: product-legality
    status: gap
    reason: 缺适用当前基线的独立门控规则、地址单位与准入、编码及可达性、fallback 和非法值处置及独立期望。产品或接口负责人提供后方可据此选择合法历史和正反对照。
  - scenario: CASE-OPEN-PARENT
    requirement: OPEN-PARENT-01
    behavior_group: G-PARENT
    outcome: 两级捕获、复位隔离与恢复、优先选择、目标 bank 接受及后续交付消费
    result_domain: parent-integration
    status: gap
    reason: 缺当前父级及对端原文、采样和保持合同、实际入队及消费观察。集成侧持有验收责任。
  - scenario: CASE-OPEN-X
    requirement: OPEN-X-01
    behavior_group: G-X
    outcome: 系统未知输入许可、稳定传播和接收比较
    result_domain: four-state
    status: gap
    reason: 缺接口四态规则和可保留 X/Z 的实际观察，未知控制与载荷仍待接口负责人确认。
  - scenario: CASE-OPEN-EXEC
    requirement: OPEN-EXEC-01
    behavior_group: G-EXEC
    outcome: 当前全量发布、逐例证据、适用原生覆盖与综合及属性验证
    result_domain: execution-evidence
    status: gap
    reason: 有按各自范围可复核的已签名归档全量和定向运行。当前全量发布、精确构建的分支正式适用裁定及适用属性工件仍待完成。
  - scenario: CASE-PROPAGATION-TIMING
    requirement: P-VALID
    behavior_group: FC-CONCURRENT
    outcome: 稳定窗之间的物理到达先后、毛刺及传播时限
    result_domain: physical-transition-timing
    status: out-of-domain
    reason: 本轮只采集稳定端点，缺适用时序合同与信号瞬态观察。若适用则由时序或集成负责人取得独立合同和时序观察。父级实际采样仍由 OPEN-PARENT-01 跟踪。
scenarios:
  - id: CASE-VALID
    requirement: P-VALID
    status: active
    stimulus: 集成侧控制生产者在 io_enable 驱动 0 或 1。上游入口生产者在 io_recv_addr_valid 驱动 0 或 1，同时提供完整地址和五位来源。驱动 00、01、10、11，每格用固定非零载荷与两种使三项输出均可区分的变体。
    precondition: 完整已知二态输入，无在途前态。每个向量保持至组合传播稳定，格内固定控制或跨格固定载荷以隔离变量。
    expected: 资格按控制顺序 00、01、10、11 对应 0、0、0、1。三项载荷取当前输入，格内资格不受载荷变化影响，跨格相同输入载荷产生相同输出载荷。
    oracle: CK-VALID 候选四格表与发射前地址及来源快照，配合同格和跨格不变性。映射来源为受理 RTL2Spec，产品合同仍 OPEN。
    observation: 叶级观察端在每个组合稳定窗口同时采集四入四出。io_req_valid 为组合电平，叶级没有采样时钟沿或接受握手。
    completion: 逐窗核对输入、窗序及全部四项输出，结清预定窗口和资格错误对照。四格须各有完整比较凭据才计入 COV-VALID。
  - id: CASE-ADDRESS
    requirement: P-ADDRESS
    status: active
    stimulus: 上游入口生产者在 io_recv_addr_bits_addr 驱动全零、全一或任一位独热，配合使能与入口有效的四格和固定来源，共 264 个基本窗。保持其余输入时翻转高段或低段忽略位，补混合背景的组合掩码采样。
    precondition: 完整二态向量。在每个控制格内固定来源，比较忽略位时保持保留位。输入是结构位型，地址产品单位、范围、对齐和消费者精度仍待确认。
    expected: 按位表呈现地址 47–16 位和 15–6 位，分别构成 32 位 tag 及 10 位 set。仅改变 63–48 位或 5–0 位时全部输出相同。资格与来源仍按本窗输入分别比较。
    oracle: CK-ADDRESS 的 RTL2Spec 候选位号表、发射前算术分解、独热边界固定答案及忽略位变换。独立计算无需 DUT 输出，独立产品地址依据仍 OPEN。
    observation: 叶级观察端在完整向量组合传播稳定后记录四入四出，包括所有低资格窗。用窗序号关联配对，核查 5/6、15/16、47/48 边界。
    completion: 逐窗核对输入、窗序和所有四个输出，结清 264 基本窗、忽略位配对与边界检查。比较通过的基本窗按 COV-ADDRESS 原分箱计入。混合背景采样另记录其实际选择。
  - id: CASE-SOURCE
    requirement: P-SOURCE
    status: active
    stimulus: 上游入口生产者在 io_recv_addr_bits_pfSource 提供 0–31，固定一个产生非零且互异的 tag/set 的地址，集成使能与入口有效遍历四格。同格中用 0x00/0x10 隔离来源高位。
    precondition: 每格固定控制和地址，来源是叶级可编码值。五码结构上界及各码产品许可由 OPEN-CONTRACT-01 分别跟踪。
    expected: 本窗 io_req_bits_pfSource 与当前输入五位原值相等。仅修改来源时该格的资格、tag 和 set 不变，低资格载荷仍比较。
    oracle: CK-SOURCE 的来源输入五位快照、受理 RTL2Spec 候选等值关系和同格不变性。系统编码及产品传播规则仍 OPEN。
    observation: 叶级观察端在输入保持至稳定后比较四入四出及 0x00/0x10 配对。组合传播无硬件接收沿。
    completion: 128 个窗口逐个完成输入、窗序和四输出比较，保存资格与地址字段不受来源影响的对照。四输出比较通过才取得 COV-SOURCE 分箱信用。
  - id: CASE-CONCURRENT
    requirement: P-VALID
    related_requirements: [P-ADDRESS, P-SOURCE]
    status: active
    stimulus: 集成侧和入口生产者在两个控制端口建立 11、01、11、10、11 的连续稳定窗。每步在地址和来源端口提交新值，使当前 tag、set、来源区别于前窗。补充双低保持并直接或分路重开。
    precondition: 稳定 11 是起始窗。下一向量完整已知且保持至该窗稳定，变化涉及组合传播。邻接关系由输入窗序确定，无接受、排队或跨窗响应。
    expected: 五窗资格依次为 1、0、1、0、1，且各窗均为当前三项载荷。补充双低历史在首次打开和再次双高时资格为 1，中间均为 0，各窗仍呈现当前载荷。
    oracle: CK-COVER-CONCURRENT 固定五窗、发射前输入快照和输入决定的逐字段变化。以相同输入分别用正确和上一窗单字段预期核查区分力，产品语义仍 OPEN。
    observation: 叶级观察端在每一稳定窗比较同窗四入四出，四个相邻方向分别看双端。重开前后无 DUT 采样沿，实际消费须父级另证。
    completion: 五窗和四转换两端结清四项比较，确认旧值反对照定位字段及窗号。COV-CONCURRENT 的四种转换仅在双端比较通过且三载荷按预期均变化后计入。补充历史须逐窗比较并记录种子、保持窗数及重开路径。
  - id: CASE-OPEN-CONTRACT
    requirement: OPEN-CONTRACT-01
    status: deferred
    reason: 缺适用当前基线的独立门控规则、地址单位与准入、编码及可达性、fallback 和非法值处置及独立期望。产品或接口负责人提供后方可据此选择合法历史和正反对照。
    stimulus: 由当前版本合同确定生产者、地址和来源端口上的合法边界、有效条件、非法值处置和可观察结果。合同未确认时仅执行叶级二态结构场景。
    expected: 由产品合同、适用配置及独立 expected 确定。
    oracle: 当前缺独立来源。补零和五码上界的操作者旁证只定位已指明的生产结构。
    completion: 取得独立依据后确认适用范围，补充合法输入对照、实际结果和完成条件，再复核矩阵。
  - id: CASE-OPEN-PARENT
    requirement: OPEN-PARENT-01
    status: deferred
    reason: 缺当前父级及对端原文、采样和保持合同、实际入队及消费观察。集成侧持有验收责任。
    stimulus: 集成侧取得当前 Prefetcher.pfRcv 的真实端口与合同后，构造合法入口、valid 间隔、竞争、复位及恢复序列，并标定两级捕获、优先选择、目标 bank 和消费者的实际生效条件。
    expected: 对同笔请求按当前集成合同检查捕获及载荷配对、仲裁和 bank、接收事件、覆盖后果、后续交付消费与复位后首笔。
    oracle: 由独立产消合同确定。操作者的两级随 valid、复位清 valid、使能默认 1、优先及 set[1:0] 选 bank 仅为结构定位。
    completion: 由集成观察端在已确认的实际采样沿逐事件对账捕获、选择、目标接受、最终交付与消费，并检查复位隔离和恢复。叶级比较仅提供稳定切点。
  - id: CASE-OPEN-X
    requirement: OPEN-X-01
    status: deferred
    reason: 缺接口四态规则和可保留 X/Z 的实际观察，未知控制与载荷仍待接口负责人确认。
    stimulus: 按适用四态合同在合法已知前窗固定其余输入后，由相应生产角色在控制或载荷端口施加允许的 X/Z 位，再保持到稳定观察。
    expected: 由四态合同核对各位及其比较许可。对给定已知稳定二态输入，可观察未知输出按比较失败保留。
    oracle: 一位按位与语言性质只约束候选控制结果，系统四态语义及载荷许可仍缺独立证据。
    completion: 取得接口合同和 X/Z 保真采样后，由叶级观察端在稳定窗比较四输出，适用父级采样另按集成合同结清。
  - id: CASE-OPEN-EXEC
    requirement: OPEN-EXEC-01
    status: deferred
    reason: 有按各自范围可复核的已签名归档全量和定向运行。当前全量发布、精确构建的分支正式适用裁定及适用属性工件仍待完成。
    stimulus: 沿用已登记 RTL、构建配方及 tests 入口，按场景配置和明确选择运行或复用有效签名证据。
    expected: 按各场景判据保留真实结果，关联同窗比较与完成义务。按正式适用策略观察当前全量覆盖。
    oracle: 核对签名源及构建指纹、精确节点、种子、同轮结果及适用覆盖工件。精确构建零分支只支持采集适用性。
    completion: 完成当前全量与同轮覆盖审阅，保留原始 FAIL 与 UNCERTAIN 等处置。对适用综合、断言编译和 formal 分别核实工件。
  - id: CASE-PROPAGATION-TIMING
    requirement: P-VALID
    status: out-of-domain
    reason: 本轮只采集稳定端点，缺适用时序合同与信号瞬态观察。若适用则由时序或集成负责人取得独立合同和时序观察。父级实际采样仍由 OPEN-PARENT-01 跟踪。
    stimulus: 叶级稳定场景不安排物理相位和毛刺激励。适用时由承接方依合同确定输入变化及时间关系。
    expected: 由适用时序合同规定。
    oracle: 独立时序依据和时序观察待承接方依适用性建立。
    completion: 本轮无叶级稳定窗关闭条件。由时序或集成侧完成适用的瞬态证据。
```

## 后续复核与退出

场景 ID 关联实际用例和精确 nodeid。`tests/test_prefetch_receiver_scenarios.py` 对应四个 active 场景的主检查，`tests/test_prefetch_receiver_random.py` 补采样，`tests/test_prefetch_receiver_api.py` 检查局部事务。对照 `coverage.py` 的四组覆盖定义、`tests/test_coverage_selfcheck.py` 及实际收集，核对每个正权分箱对应的比较条件。场景标签和自检证明关联及设施行为，硬件结论依赖实际数据比较、独立依据和适用完成义务。

覆盖、模型、用例、驱动或观察方式变动时，以有效签名证据确定影响范围，按受影响用例复核比较及同轮覆盖。每一处缺失仍区分未确认合同、未执行场景、设施错误和可观察性缺失。保留正式失败原件及硬件 INCOMPLETE 的依据。
