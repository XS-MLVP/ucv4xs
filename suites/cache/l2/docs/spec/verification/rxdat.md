# rxdat 验证规格

## public-9b0eeb0a5 增量合同

`DefaultConfig` · `RXDAT` · [来源、回归与未命中桶](../../../manifest/rxdat.json)

两个有效半行位置分别对应 DataID 0 和 2。对有效输入要同时检查响应与回填写候选，不能由 last 直接推断父级消费了响应。对 DERR、NDERR 和数据校验或 Poison 的组合检查本地 corrupt 输出。当前叶端没有真实存储写入和读回接口。

本次比对完整的 RTL 闭包，排除生成器首行版本注释后未发现字节差异。旧收据仍归属原基线，当前证据来自新构建。

### 回归与阶段 32 的边界

复用 `task-000103` 最近签名全量的 91 个节点，增加 4 个定向节点。使用种子 1、单 worker 完整运行 95 例，得到 95 PASS。原始行命中 3/5（60.00%），功能覆盖率 59.7917%。原有功能组定义与零命中集合均保持一致。阶段 32 仍有 16 个未命中桶，`UT_FUNCTIONAL_COVERAGE_INCOMPLETE` 仍有效。资产验收只确认代码、规格和来源的一致性。

新增四个响应码的交叉检查。在 DataID 0、2 上使用低八位相同而高位不同的事务号，分别翻转字节 0、15、16、31 的校验位，叠加对应半区 Poison，再送清洁恢复拍。输入侧计算响应、掩码与数据期望，核对每个稳定窗口并在撤回后结清计数。

端点合法性、ID 和位宽绑定、错误优先级、父级接受与完成、实际写入和零掩码副作用需要端点与消费者证据。原始错误码和 Poison 位型仅证明本地组合逻辑。仍需同版本源端发射记录、准入条件、按身份关联的消费沿及写前写后存储状态。保留原有适用性过滤。

运行 `ucv run l2 --dut rxdat --workers 1 --seed 1` 前，按主仓库流程完成原生构建。父级回放依赖 `pywellen==0.25.7`。将本地配置 `historical_roots.l2` 指向包含 `rxdat/operator_inputs/` 和 `rxdat/inputs/` 的证据根，保留原文件布局与哈希。

## 原工程依据（task-000103）

以下保留原基线的合同、来源及结论边界。历史路径通过来源清单追溯。

## 范围与基线

本阶段细化 `dut:l2/rxdat` 的计划期规格，绑定 `public-292ba8ef6 / DefaultConfig`、`RXDAT` 和既有 `ut_project/tests`。以已验收的 4 个行为族、23 条要求、23 个检查点及来源逐行索引为输入。YAML 场景的 requirement 对应设计合同中的唯一主检查点。正文给出跨场景共用的事务、判据和交叉。 [设计合同](../design/rxdat.md) · [来源逐行索引](../../../manifest/rxdat.json)

`planned` 表示已有检查方案，`gap` 表示合同、对位或观察仍缺，`na` 表示前提排除该结果域，`out-of-domain` 表示指定事务超出所选合同。场景用 `active`、`deferred` 和 `out-of-domain` 处置。标为 **结构诊断** 的 active 场景用于核对可驱动的固定端口行为，单独记录激励资格及结果。协议场景逐个记录生产者、配置、Opcode、历史和特性前提。条件未证实的样本只能执行相应结构场景，并保留协议缺口。

## 事务、采样和完成义务

- **入口呈现。** CHI DAT 接收端生产者角色在 `io_out_valid` 上给出有效电平，同时在 `io_out_bits_*` 上给出 `dataID`、完整 `txnID`、`data`、`homeNID`、`opcode`、`respErr`、`resp`、`dbID`、`traceTag`、`dataCheck` 和 `poison`。开始于 valid=0 的已知二态稳定向量。每一步保持整个向量直到组合传播稳定且取样完成。下一向量可紧接，也可先撤销 valid。叶端无时钟、复位、ready、局部存储和握手沿。驱动步编号和完整源身份在输入侧建立并保存，跨半拍的源事务历史也在输入侧独立建账。
- **响应通知。** 在同一稳定窗口读 `io_in_valid`，同时记录 `io_in_mshrId` 和 `io_in_respInfo_*` 的 last、corrupt、chiOpcode、homeNID、dbID、resp、respErr、traceTag。叶级观察者在该路期望和实测都有效时逐字段比较。父级响应消费者的实际消费沿和使能归 `S-PARENT-RESP`。
- **回填写候选。** 与响应取同一稳定快照，读 `io_refillBufWrite_valid` 及 `io_refillBufWrite_bits_*` 的 id、data_data、beatMask。叶级观察者在该路期望和实测都有效时逐字段比较，包括分别比较数据的两个 256 位切片。父级回填目标的接受、写入或提交时刻归 `S-PARENT-WRITE` 和 `S-PARENT-ZERO`。
- **逐路对账。** 每步先取齐双路快照再分类。每一路独立检查期望/实测 valid 的组合。1/1 必须有一次载荷比较，1/0 记缺失，0/1 记多余，0/0 只进无效诊断。双路同时有效产生两个各自的观察义务。仅写有效时仍须拒绝多余响应。保存每路期望数、实测数、比较数和不匹配步号，拒绝同一步重复取样计数。每个有限向量序列以撤销 valid 收尾，稳定终止步要求两路有效增量均为零，核对没有欠账或额外记录。保持同一有效电平只形成该驱动步的一项本地观察。跨步的实际接受、消费及写入按各自对端合同计数。

| io_out_valid | DataID | 响应路义务 | 写候选路义务 |
| --- | --- | --- | --- |
| 0 | 任意，四码分别检查 | valid=0。载荷可变，例如空闲 10 的 last 可为 1，诊断单列。 | valid=0。数据、索引和掩码可变，诊断单列。 |
| 1 | 00 | valid=1，last=0，比较索引、元数据和 corrupt。 | valid=1，mask=01，比较索引和两半当前数据。 |
| 1 | 10 | valid=1，last=1，比较索引、元数据和 corrupt。 | valid=1，mask=10，比较索引和两半当前数据。 |
| 1 | 01、11，分别取样 | valid=0。last=0 仅用于结构诊断。 | valid=1，mask=00，仍比较索引和两半当前数据。 |

## 组合事务环境

根 `conftest.py` 按用例注册单个原生 DUT，并在关闭环境和 Execution 后释放模拟器。`env.exchange` 接收不可变 `DatBeat`，以驱动步序号、源事务标识和完整 TxnID 建立观察义务。`RxdatBundle` 校验 Picker 端口形状并将全部入口交给唯一驱动。`RxdatDriver` 写完整输入电平，`Execution` 使用无时钟 `MemoryBackend(on_comb=dut.RefreshComb)` 驱动真实 RTL 求值，`RxdatMonitor` 在 `CombStable` 返回时一次读取实际输入、响应和回填。此叶模块没有握手沿或独立的异步返回流，因此在稳定触发点直接取样，避免为同一窗口引入额外的时钟、轮询或消费队列。

`model.py` 从呈现向量构造期望。半行位置与逐字节奇校验、Poison 区域及 RespErr 码义取自 CHI E.b 已提供条款。通知筛选、局部索引、损坏汇总及复制数据为固定叶端结构比较。通过 `checker.py` 核对输入关联、双路 valid 及各自有效载荷，回填两个 256 位切片分别比较。`coverage.py` 消费经该路径比较的同一份不可变观察，保留比较结果，并沿用既有分桶和适用条件。测试通过显式撤销得到无有效输出的终止窗口，收尾检查未完成窗口及逐路数量。源端许可、叶端结构诊断与实际 Slice 接受、消费、写入或完成的区别沿用 OPEN-001 和 OPEN-002，运行证据沿用 OPEN-003。

## 基础事务 API 契约

`DatBeat` 的 12 个字段均为必填无符号二态整数，位宽来自本基线叶端声明。缺失或拼错的字段由构造器报 `TypeError`，字段值越界或无法表示为整数时报带字段名的 `ValueError`。读取原生端口时沿用 Bundle 的完整形状检查。 `DatBeat.idle()` 明确构造全零无效向量。

`await env.exchange(beat, source_id=None, coverage=None, structural=False)` 接收完整的 `DatBeat`。未指定 `source_id` 时按窗口编号生成，指定时须为非空字符串。可选覆盖选择须绑定已登记的场景与检查点。错误参数、未登记选择或默认入口越域在登记观察义务和驱动前拒绝。准入分为以下两种。

| 入口 | 可呈现范围及证据边界 |
| --- | --- |
| 默认 | valid=1 的正常叶端形态采用 256 位接口下 64 字节整行的位置码 `00/10`，RespErr 为 `00`。valid=0 时其余无符号字段可以保留或改变，只产生空闲观察。上游许可由对应 Opcode、响应编码和完整历史另行建立。 |
| `structural=True` | 显式呈现位宽内诊断，包括 DataID `01/11`、历史未证实的 EXOK/DERR/NDERR、无许可的 Opcode/RespErr 配对及引脚扰动。仍走同一驱动、采样和比较路径，可采结构覆盖。该模式拒绝附带协议适用性证据的覆盖选择。 |

`EXOK` 须有对应 Opcode 和同身份独占成功历史，`DERR/NDERR` 须有各自允许的错误响应和历史，且两码下 DataCheck 与 Poison 均不适用。对于合法非错误码，按端点实际启用条件分别解释 DataCheck 和 Poison。启用 DataCheck 时每个数据字节连同对应校验位共为奇数个 1，叶端结构比较使用 `data_check[i]` 对应 `data[8*i+7:8*i]`。启用 Poison 时每位关联 8 字节，叶端单比特 `corrupt` 只能观察汇总。实际启用、关闭值、源端至 Picker 的校验位号和 Poison 区域位号仍归 OPEN-001。缺少这些证据时，校验位的单错或 Poison 位的扰动用于检查叶端结构。 [CHI E.b 整行位置、校验和 RespErr 摘录](../../../manifest/rxdat.json) · [设计合同](../design/rxdat.md#结构化设计合同)

`exchange` 成功返回时，已在该次驱动后的首个稳定窗口核对完整实测输入、两路 valid 及各自有效载荷。窗口标识保留完整 TxnID、源身份和步号，一个有效电平在这一窗口中只计一次。 `idle()` 呈现全零无效向量并核对两路 valid 均为 0。 `finish()` 只在活跃会话内对账，要求已观察无效尾窗、无未完成窗口、无重复或失配且逐路期望、实测和比较计数相等。成功后禁止继续呈现，并允许 fixture 重复收尾。RXDAT 本层的响应 valid、last 和回填写 valid 各表示当前组合输出。父级真实入口接受、响应消费、目标写入和完成须分别按其使能、采样沿及事务历史取证，统归 OPEN-002。

### 后续基础 API 用例的最小向量

最小合法叶端事务是一笔带完整字段的低半呈现和显式撤销。选择 `source_id="api-min"`，使用下列固定输入。数据按低字节在前打包，依次为 16 组 `01 03`。使用该向量取得生产者协议验收之前，仍须由 OPEN-001 确认给定 Opcode/Resp/RespErr 搭配、分配、特性启用及实际历史。

| 输入字段 | 固定值 |
| --- | --- |
| `valid`, `txn_id`, `data_id` | `1`, `0x05a`, `LineHalf.LOW` |
| `opcode`, `home_nid`, `db_id`, `resp`, `resp_err`, `trace_tag` | `0x4`, `0x012`, `0x127`, `0`, `ResponseError.OK`, `1` |
| `data`, `data_check`, `poison` | `int.from_bytes(bytes([0x01, 0x03]) * 16, "little")`, `0xaaaaaaaa`, `0` |

- **独立协议预期。** 整行偏移 0–31 对应 DataID `00`。校验适用时 `01` 有一个 1，配校验值 0，`03` 有两个 1，配校验值 1，因此从位 0 起交替得到固定码字 `0xaaaaaaaa`。Poison 启用时四个区域均未标记。固定值从输入字节和 CHI 条款直接得出。 [已提供的 CHI E.b 摘录第 10、12–14 行](../../../manifest/rxdat.json)
- **固定叶端期望。** 完整实测输入等于提交向量，首笔 key 为 `WindowKey(1, "api-min", 0x05a)`。响应为 `valid=1, mshr_id=0x5a, last=0, corrupt=0, opcode=0x04, home_nid=0x012, db_id=0x127, resp=0, resp_err=0, trace_tag=1`。回填候选为 `valid=1, mshr_id=0x5a, beat_mask=0b01`，两个 256 位切片均等于固定输入 Data。索引截取、字段传递、损坏汇总和候选复制按设计合同作结构比较。用例可直接断言固定值和性质。 [设计合同的行为要求](../design/rxdat.md#结构化设计合同)
- **完成与对照。** `idle()` 后断言双路 valid 均为 0，再调用 `finish()`。含初始化共三次稳定窗口，各路恰有一次有效观察和一次载荷比较。增加第二个高半位置对照时，用 `LineHalf.HIGH`、同一源身份和完整 TxnID、32 个 `0x80` 字节、`data_check=0`，预期 `last=1`、`beat_mask=0b10` 且两切片均为当前高半。双路各结清两次比较。另可固定低半其余输入、仅换 DataID `01/11`，默认调用拒绝，显式结构诊断下观察响应 valid=0、回填 valid=1、mask=00。低半独立或两半连续的本地完成都不填补父级证据。

上述用例计划用于后续基础 API 功能阶段。阶段 9 的执行证据限于接口、环境和诊断对照，正式功能场景与全量运行仍由后续阶段提供，保留 OPEN-001、OPEN-002、OPEN-003。

## 行为族与结果域

| 行为族 | 常规呈现与映射 | 边界、替代结果与诊断 | 待关闭的跨界义务 |
| --- | --- | --- | --- |
| G-BEAT | planned · 整行位置、同拍双路通知、连续当前向量（S-LINE-POS、S-BEAT、S-COMB） | planned · 空闲双无效与 01/11 仅写有效（S-VALID-SNAPSHOT、S-DATID-DIAG）。out-of-domain · 01/11 的 256 位整行语义（S-DATID-LINE-OOD）。无效路有效载荷比较为 na。 | gap · 实际端点发射/拍序、亚拍、组合许可、父级真实接受/复位和消费/完成（S-ENDPOINT-DOMAIN、S-PARENT-ACCEPT、S-PARENT-RESP）。 |
| G-META | planned · 同拍响应元数据、两路固定索引位段、接口形状对照（S-META、S-TXN-SLICE、S-PORT-SHAPE） | planned · 逐字段非对称边界、固定低位换高位和固定高位换低位的结构诊断。写路响应元数据观察为 na，端口无该载荷。 | gap · 真实 TxnID 分配、别名、槽位复用及消费者所需宽度（S-ID-CONTRACT、S-WIDTH-CONTRACT）。 |
| G-CHECK | planned · 前提成立时的非错误码、奇校验和 Poison 输入语义（S-RESPERR-OK、S-CHI-DATACHECK、S-CHI-POISON） | planned · 32 位校验与四位 Poison 的叶端结构、四个错误码的原样映射及当前 OR 的清洁/单源/多源/恢复（S-CHECK-PINS、S-CORRUPT、S-RESPERR-DIAG）。DERR/NDERR 下独立 DataCheck/Poison 语义为 na。 | gap · EXOK、DERR、NDERR 的实际合法历史，特性启用/关闭值及物理对位，独立汇总与处置（S-RESPERR-EXOK、S-RESPERR-DERR、S-RESPERR-NDERR、S-CHECK-BINDING、S-CORRUPT-CONTRACT）。 |
| G-REFILL | planned · 当拍数据复制、id 与高低半掩码（S-REFILL） | planned · 01/11 的两个有效零掩码候选（S-DATID-DIAG）。空闲真正的写候选为 na，仍须检查 valid=0。 | gap · 目标实际接受、地址及掩码效果、组装/提交、零掩码副作用和父级完成（S-PARENT-WRITE、S-PARENT-ZERO、S-PARENT-RESP）。 |

未归入已知合法类的亚拍、01/11 的其他事务语义、任意未获准 Opcode/RespErr 配对及端口极值组合由 S-ENDPOINT-DOMAIN 逐类记录许可或缺口。位宽内的刻意刺激可以单列结构诊断。X/Z 传播、父级复位隔离、真实接受及连续拍许可交 S-PARENT-ACCEPT 与 S-ENDPOINT-DOMAIN。其他配置或接口宽度无此基线的观察面，由相应集成规格承接。

## 定向样本与独立预期

| 场景与判据来源 | 成对样本及可区分的错误 |
| --- | --- |
| **位置、连续和空闲**（S-LINE-POS、S-BEAT、S-COMB、S-VALID-SNAPSHOT）。CHI E.b §2.10.4、§2.10.7–2.10.8、§13.10.50 以字节位置解释 DataID。叶端 valid/last 及掩码编码取固定接口结构基准。 | 在输入侧预存同一身份的 64 字节，拍内字节 0 对应 `data[7:0]`。对拍内偏移 i=0..31，低半取 `0x20+i`，高半取 `0xc0+((7*i+3) mod 32)`。00 关联低 32 字节，10 关联高 32 字节。在许可的完整历史中各出现一次并按偏移重建预存整行。低→高为常规对照。高→低先作为本地位置和无前序依赖对照，端点许可核实后才计真实历史。以到达次序当位置、互换掩码或借用上一拍数据均改变比较结果。另在有效 10 前后插入 valid=0 的 10，改变数据及元数据。last 可仍为 1，但两路计数停增，可识别 last 充当事件、残留 valid 和错相位。孤立低半、孤立高半只各结清本地观察，父级缺半终态保持缺口。 |
| **候选格式与零掩码**（S-REFILL、S-DATID-DIAG）。独立整行字节偏移供参考，复制与掩码位为捕获结构基准。 | 对低半期望两个候选数据切片均为低半、mask=01，对高半两切片均为高半、mask=10。用选中和未选中候选切片分别比较，识别只填一半或用前次半部拼接。另用全零、全一和端点位边界构造结构样本。01/11 使用不同 id 和数据，两者各产生 mask=00 的有效候选。每个编码再仅撤销 valid，写观察由一变零，识别以掩码非零代替候选有效以及将任意 DataID 通知响应。混合 00→10→01→11→空闲产生 5 个快照、2 个响应和 4 个候选，整段单列诊断。 |
| **身份及元数据**（S-TXN-SLICE、S-META、S-PORT-SHAPE）。独立驱动记录保存完整 12 位身份，捕获端口表是本地映射基准。 | 固定低位 0x5a 扫 16 个高四位，典型 0x05a/0xf5a 的两路索引同为 0x5a。固定高位 0xf，扫低 8 位，重点 0x00、0x7f、0x80、0xa5、0xff。索引各等于低位，输入侧仍为不同全宽身份，可区分错切、符号扩展、截断和两路绑定错误。元数据取不同数值，例如 HomeNID=0x5a3、DBID=0xa6c、Resp=0x5、TraceTag=1，并逐字段独立切换。Opcode 结构探针 0x7/0x8 对应 0x07/0x08，可区分符号扩展和高位连错。绑定端点认可的 Opcode 才是合法事务样本。按字段轮测零、最大值及高位，分别落在两个有效位置，核对全部响应字段。 |
| **DataCheck 奇校验与字节对位**（S-CHI-DATACHECK、S-CHECK-PINS）。CHI E.b §9.6、§13.10.52 规定 256 位数据对应 32 个校验位。参考值用输入字节与对应校验位的置位数模 2 等于 1 构造，叶端结构假定引脚 i 对应 `data[8*i+7:8*i]`。 | 合法非错误 RespErr 且 DataCheck 启用时，0x01 配 0、0x03 配 1 均为干净码字。固定数据只翻校验位、固定校验只翻数据位，各令该字节失配。同时翻两者恢复奇校验，再恢复原向量。隔离保持 Poison 清零及其他字节干净。使用错位会改变预期的非对称奇偶向量。对每个字节索引 i，用其五位索引各位作五组位置签名，选该位为 1 的字节用奇数置位值，为 0 的用偶数置位值，再用五组的互补极性作对照。每个位置有唯一签名且经历两种极性，任何两个位置互换至少破坏一组干净码字。另逐 i 做单校验位翻转并恢复，锚定 0、31 和相邻组边界，识别恒零、漏位、反向编号或偶校验实现。最低字节 i=0 和最高字节 i=31 的对照在两个有效 DataID 上保留。实际源端、导出和比较器的对位仍按 S-CHECK-BINDING 取证。 |
| **Poison 区域**（S-CHI-POISON、S-CHECK-PINS）。CHI E.b §9.5、§13.10.53 在启用时给出四个 8 字节区域，包括拍内字节 0–7、8–15、16–23、24–31。 | 合法非错误 RespErr 下保持 DataCheck 正确，四个区域的源数据互异。依次用全清→单一区域标记→全清。结构探针分别用 `0001/0010/0100/1000`，能区分漏位、恒置或全位才置。用 7/8、15/16、23/24 的源字节标识和区域打包证据判定相邻组界线。同一个 corrupt 对任何单置都可能为 1，换位可产生同答。区域身份要沿生产者打包、叶级引脚和导出逐组核对，两个不同区域的标记都保留原始位号与 8 字节范围。 |
| **RespErr 码义和适用性**（S-RESPERR-OK、S-RESPERR-EXOK、S-RESPERR-DERR、S-RESPERR-NDERR、S-RESPERR-DIAG）。CHI E.b §9.2 表 9-1、§9.4、§9.8。 | 00=OK 用定义允许该码的正常数据响应。01=EXOK 要同身份的独占请求、独占成功历史和准许的响应 Opcode。10=DERR 选协议允许的相应数据错误事务，11=NDERR 选允许的相应非数据错误事务，分别核对源历史与经认可的错误终态。DERR/NDERR 的 DataCheck、Poison 不适用，单靠其位值变化无法支持独立错误结论。保持其他引脚干净的四码叶端对照应逐个原样输出。结构 corrupt 对前两码为 0、后两码为 1，可识别把 EXOK 当成损坏、合并或漏掉一种错误码。未经许可的 Opcode/RespErr 配对独立标注结构诊断。 |
| **损坏聚合**（S-CORRUPT）。独立 CHI 判据只定义合条件的输入语义，以下叶端判据来自当前固定结构。 | 在 00 和 10 上分别做三个来源的布尔表。包含清洁 000，单源 100/010/001，双源 110/101/011，三源 111，再恢复 000。三列顺序为 RespErr 错误、逐字节失配、Poison。期望清洁/恢复的 corrupt=0，其余结构值为 1，同时逐路 valid 保持且 RespErr 原样。用干净→单校验错→干净、干净→单 Poison→干净区分漏源或滞留，双源可区分 XOR 与 OR。RespErr 错误源分别取 10 与 11。同拍切动校验/Poison 的组合另标受遮蔽诊断。有效且前提成立的非错误码才可隔离后两源的协议输入语义，策略与优先级由 S-CORRUPT-CONTRACT 承接。 |

输入预期保留原始事务记录、固定样本和条款位置。实现时用输入记录独立计算参考值，经独立比较器核对实际快照。将半行互换、偶校验/错字节映射、错误符号扩展、丢一条有效路及增加一条无效路记录作为后续比较器的错误对照。干净对照与错误变体走同一比较路径。需要源数据或接线才能区分的错误以对应缺口承接。 [本地 CHI E.b 摘录](../../../manifest/rxdat.json) · [固定端口表](../../../manifest/rxdat.json) · [结构 RTL](../../../manifest/rxdat.json)

优先穷举直接改变判定的小域，包括 valid × 四 DataID、四种 RespErr 的结构码、16 个高位与固定低位、256 个低位与固定高位、32 个校验位置、四个 Poison 输入位，以及两有效位置上的三源布尔表。保留关键交叉，包括位置 × 非对称数据 × 连续/撤销，字节位置 × 奇偶 × 单错和清除，位号 × 区域边界，合法 RespErr × 适用特性。在 256 位数据、整组元数据及完整 TxnID 的大空间用非对称字样、字段轮换、边界和单扰动分离错误，后续约束抽样只能补充已证明合法的剩余组合，并记录选择和种子。端点许可未知的历史逐条留缺口，不通过端口随机化推断生产可达性。

## 剩余范围与移交

| OPEN / 承接方 | 关闭条件与应交证据 |
| --- | --- |
| OPEN-001 · CHI 端点负责人 | 用同基线生产者类型、Opcode/RespErr 合法表、`CCF_Wrap_Order` 配置及发射证据核对低→高和高→低、亚拍和可达异常历史。EXOK 须有同身份独占成功依据。未证明的组合保持 gap。 |
| OPEN-001 · CHI 端点、RXDAT、导出绑定负责人 | 给出 DataCheck、Poison 启用及关闭时的输入合同，从原始 DAT 逐项追踪 32 个字节和四个 8 字节区域到物理引脚、生成包及 Picker 位号，使用非对称、单翻转和区域边界对照核对。 |
| OPEN-001 · 事务分配、MSHR、响应及回填消费者负责人 | 给出独立 TxnID 分配、真实索引域和复用合同，按完整身份跟踪分配、消费、写地址、占用和释放，核实准许的同低位历史无误配。另按生产者合法值、生成类型与下游实际读位证明固定宽度足够。 |
| OPEN-001 · RXDAT 与错误消费者负责人 | 提供独立的损坏汇总、特性关闭策略、错误优先、候选资格及下游处置合同。对合法单源、多源、清除和异常终态观察叶端通知、真实消费与写入决策，逐身份结清义务。若无可区分优先级的观察点，保留该缺口。 |
| OPEN-002 · 上游与 Slice 集成负责人 | 提供源发射和真实接收使能、采样边沿、稳定窗、连续呈现许可及系统复位隔离合同。按真实沿逐身份对账空闲、连续、被隔离和恢复历史。 |
| OPEN-002 · Slice 响应消费者与 MSHR 负责人 | 提供真实消费使能、合格完成条件、终态时限及释放规则。在允许的低→高、高→低、缺半以及错误历史中逐半核对接受、消费和写入。按合同检查无提前或重复完成、无错释放及有效终态结清。 |
| OPEN-002 · Slice 与回填目标负责人 | 证明真实目标使能、接受和提交的边沿及写地址/槽位。以两半及邻槽均有不同初值作对照，检查选中半部更新、未选半部和邻槽保留，并分别核对两半组装以及完成状态。对有效零掩码先确认合法路径，再与非零写样本逐项比较接受、存储、有效位、占用、完成或错误状态。经审查的不可达证明可关闭集成路径，叶端 01/11 结构诊断仍保留。 |
| OPEN-003 · 本工作流后续阶段及交付复核 | 绑定当前源码、RTL、原生构建身份、工具、种子、精确 nodeid、实际比较及完成计数，保存必要波形和同轮覆盖。RTL2Spec 中的综合、SVA 编译与 formal 分别依赖各自实际工件。 |

## 覆盖与退出

沿用原生 line ≥ 99%、branch ≥ 99%、toggle ≥ 90%，功能覆盖对每个有正权重的覆盖组、覆盖点和交叉分别应用默认目标 100%。保持所有既定必验场景和缺口审阅。后续在既有 coverage 与 tests 自检中对账行为族、结果域、场景 ID、真实 collection 和比较/完成记录。覆盖在实际适用观察及比较处记录，并把合法协议信用、结构诊断与无效快照分开。签名完整运行后的原生缺口按精确计数器审阅。 [覆盖策略](../../../manifest/rxdat.json)

## 补充生产者观察的资格与等价类

已接受的固定 OpenLLC/OpenNCB 普通 64 字节读取复核记录了 DataCheck 与 Poison 启用配置、两拍 CompData、DataID 0 后 2、RespErr=OK、Poison 清零，以及低半后高半的 RXDAT 本地观察。该记录可约束本 DUT 的观测候选，包括两种整行位置、正常码结构类和配置启用事实；它不单独定义本轮所有 Opcode/RespErr 组合、独占或错误响应历史，也不证明 DataCheck/Poison 从原始 DAT 到 Picker 的物理位号映射。对应独立协议判据仍来自已接受的 CHI E.b 摘录，适用性以各场景列出的生产者前提为条件。

该回放的 DAT TgtID=0x080，而请求 SrcID=0x000；CHI E.b 的该读取规则要求响应目标匹配请求源。故此记录不是端到端身份合格的协议样本，也不证明 RXDAT TxnID 到 MSHR 的分配、切片或别名。它只作为 `S-ENDPOINT-DOMAIN` 的待核资格证据。该场景仍为 deferred，`S-LINE-POS` 对高低半部的独立字节位置判据仍可作计划，但此回放不给其合法协议历史或覆盖信用。关闭前须取得目标身份合格的生产发射记录，并按同一完整事务身份核对端点顺序与本地位置。

等价类按可观察规则分层取样。整行位置类为 DataID 00/10 与低先、高先历史，位置预期由 CHI E.b 字节偏移表独立计算，许可次序由 `S-ENDPOINT-DOMAIN` 另证。错误结果类为 OK、EXOK、DERR、NDERR，分别绑定普通响应、同身份独占成功、获准数据错误和获准非数据错误历史；后 3 类没有生产合同前保持 gap，DERR/NDERR 下 DataCheck 与 Poison 的协议语义为 na。校验类按 32 个字节位置、奇偶极性、单数据/校验翻转及恢复定向覆盖，Poison 类按四个 8 字节区域单置和清除覆盖；独立规则来自 CHI E.b，启用状态和物理位号由 `S-CHECK-BINDING` 保留缺口。身份类以完整 12 位源 TxnID 独立留档，扫描高 4 位和低 8 位用于区分结构切片错误，不据此推出合法槽位复用。该分层覆盖关键边界与可区分错误，不声称完整笛卡尔积；保留的 OPEN 项及功能覆盖目标不变。

第 4 阶段的验收范围为场景规划、独立判据来源、逐项观察和范围移交。真实 DUT 构建、冒烟、节点执行、签名记录、覆盖、FAIL 归因及最终硬件验收由后续阶段产生。前提不明、独立判据或实际观察缺失的范围保持未证明。

## 结构化场景及结果域

```yaml
kind: verification
dut: rxdat
behavior_matrix:
  - scenario: "S-LINE-POS"
    outcome: "整行位置与本地顺序无关"
    status: planned
  - scenario: "S-ENDPOINT-DOMAIN"
    outcome: "实际端点合法域和拍序"
    status: gap
    reason: "OPEN-001。CHI 端点负责人提供生产者类型、合法组合表、CCF_Wrap_Order 与发射证据后逐类核对。"
  - scenario: "S-COMB"
    outcome: "当前向量、无空挡更新及撤销"
    status: planned
  - scenario: "S-BEAT"
    outcome: "两有效位置的同拍双路 valid 与 last"
    status: planned
  - scenario: "S-VALID-SNAPSHOT"
    outcome: "逐路有效、无效与无效字段扰动"
    status: planned
  - scenario: "S-DATID-DIAG"
    outcome: "结构诊断，01 和 11 各给有效零掩码"
    status: planned
  - scenario: "S-DATID-LINE-OOD"
    outcome: "01/11 作为 256 位整行位置"
    status: out-of-domain
    reason: "CHI E.b 该整行条件只定义 00/10。CHI 端点负责人另行关闭亚拍和其他事务域取证，叶端诊断由 S-DATID-DIAG 承接。"
  - scenario: "S-PARENT-ACCEPT"
    outcome: "真实入口接受、稳定窗和复位隔离"
    status: gap
    reason: "OPEN-002。Slice 与上游负责人提供同基线连接、使能、采样和复位合同，并在集成层观察实际接受。"
  - scenario: "S-PARENT-RESP"
    outcome: "真实响应消费、整行完成及释放"
    status: gap
    reason: "OPEN-002。Slice 响应及 MSHR 负责人提供消费、完整性、时限和错误终态合同及对应集成证据。"
  - scenario: "S-PORT-SHAPE"
    outcome: "固定顶层及真实导出形状"
    status: planned
  - scenario: "S-TXN-SLICE"
    outcome: "结构诊断，两路索引位片及低位边界"
    status: planned
  - scenario: "S-ID-CONTRACT"
    outcome: "真实身份分配、别名与槽位复用"
    status: gap
    reason: "OPEN-001。L2 事务分配、MSHR 和消费者负责人提供编码、真实索引域、并发及复用合同，再以可达样本结清。"
  - scenario: "S-META"
    outcome: "有效响应逐字段映射和固定表示"
    status: planned
  - scenario: "S-WIDTH-CONTRACT"
    outcome: "生成位宽及消费语义充分性"
    status: gap
    reason: "OPEN-001。RXDAT、CHI 生产者和 Slice 消费者负责人提供类型、编码与读侧合同，再逐字段关闭。"
  - scenario: "S-CHI-DATACHECK"
    outcome: "前提成立时的逐字节奇校验输入"
    status: planned
  - scenario: "S-CHI-POISON"
    outcome: "前提成立时的单个 8 字节区标记"
    status: planned
  - scenario: "S-CHECK-PINS"
    outcome: "结构诊断，32 个校验引脚与四个 Poison 输入位"
    status: planned
  - scenario: "S-CHECK-BINDING"
    outcome: "实际特性状态和从原始 DAT 到导出位号"
    status: gap
    reason: "OPEN-001。CHI 端点、RXDAT 与导出绑定负责人提供启用/关闭及物理接线依据，以原始 DAT 到比较器的追踪关闭。"
  - scenario: "S-RESPERR-OK"
    outcome: "正常事务的 OK 码及适用性"
    status: planned
  - scenario: "S-RESPERR-EXOK"
    outcome: "成功独占历史的 EXOK"
    status: gap
    reason: "OPEN-001。CHI 端点负责人确认合法响应配对并提供同身份独占成功及真实发射证据。"
  - scenario: "S-RESPERR-DERR"
    outcome: "获准数据错误事务的 DERR"
    status: gap
    reason: "OPEN-001。CHI 端点负责人提供准许的 DERR 发射条件和样本，Slice 消费者按 OPEN-002 确认错误终态。"
  - scenario: "S-RESPERR-NDERR"
    outcome: "获准非数据错误事务的 NDERR"
    status: gap
    reason: "OPEN-001。CHI 端点负责人提供准许的 NDERR 发射条件和样本，Slice 消费者按 OPEN-002 确认错误终态。"
  - scenario: "S-RESPERR-DIAG"
    outcome: "结构诊断，固定其余引脚的四码遍历"
    status: planned
  - scenario: "S-CORRUPT"
    outcome: "结构诊断，清洁、单源、多源与恢复"
    status: planned
  - scenario: "S-CORRUPT-CONTRACT"
    outcome: "独立损坏策略、资格与异常处置"
    status: gap
    reason: "OPEN-001。RXDAT 设计及响应/回填消费者负责人提供策略和可区分观察，按合法成对历史关闭。"
  - scenario: "S-REFILL"
    outcome: "两半复制、写索引及掩码方向"
    status: planned
  - scenario: "S-PARENT-WRITE"
    outcome: "真实回填接受、选半写入与提交"
    status: gap
    reason: "OPEN-002。Slice 和回填缓冲负责人提供使能、真实采样、地址及掩码合同，给出非对称初值的集成写入证据。"
  - scenario: "S-PARENT-ZERO"
    outcome: "有效零掩码的实际接受和副作用"
    status: gap
    reason: "OPEN-002。回填目标及 Slice 负责人证明合法到达并给出成对集成记录，或提供经审查的不可达证明。"
  - scenario: "S-RESPERR-DERR"
    outcome: "在该错误历史中独立解释 DataCheck 或 Poison"
    status: na
    reason: "CHI E.b 明确 DERR 时两个字段不适用。位值扰动只归 S-RESPERR-DIAG 或 S-CORRUPT 的结构诊断。"
  - scenario: "S-RESPERR-NDERR"
    outcome: "在该错误历史中独立解释 DataCheck 或 Poison"
    status: na
    reason: "CHI E.b 明确 NDERR 时两个字段不适用。位值扰动只归 S-RESPERR-DIAG 或 S-CORRUPT 的结构诊断。"
  - scenario: "S-VALID-SNAPSHOT"
    outcome: "比较无效路的有效载荷"
    status: na
    reason: "各路 valid 分别限定自身有效载荷。仍核对 valid 及有效记录无增量，并允许诊断快照变化。"
scenarios:
  - id: "S-LINE-POS"
    requirement: "RXDAT-CHI-LINE"
    stimulus: "对已知初态，由 CHI DAT 接收端角色稳定呈现一个 64 字节整行的两个非对称 256 位半拍，保持同一完整源事务身份。每个端点历史须有相应许可，另记录高半先呈现的本地结构对照。"
    expected: "00 的源字节对应整行偏移 0–31，10 对应 32–63。改变呈现次序仍按 DataID 归位。关联同快照的 last 和 mask，分别由 S-BEAT、S-REFILL 判叶端格式。"
    oracle: "inputs/docs/rxdat-chi-eb.md#L10-L11，独立输入整行与位置表。实际端点许可见 S-ENDPOINT-DOMAIN。"
    completion: "用源身份和位置逐半核对合法整行对照各出现一次，按位置重建预存的 64 字节，并完成两路有效及字段比较。仅本地乱序或孤立半拍单独结清本地观察。实际消费及完成归 S-PARENT-RESP。"
    status: active
  - id: "S-ENDPOINT-DOMAIN"
    requirement: "RXDAT-ENDPOINT-DOMAIN"
    stimulus: "待合同齐备后，真实 CHI 生产者在当前实例上发射允许的低→高、高→低、亚拍及 Opcode/RespErr 历史，记录原始 DAT 和 CCF_Wrap_Order。"
    expected: "根据同基线端点配置和规则区分可达、禁止及未证明。CHI 许可重排不单独决定本端点顺序。"
    oracle: "inputs/docs/rxdat-chi-eb.md#L10-L14 界定协议范围，缺实际生产者和端点合同。"
    completion: "对每类样本取得发射和父级接受中的身份、字段、顺序与许可依据。未证明类保持 gap。"
    status: deferred
    reason: "OPEN-001。CHI 端点负责人提供生产者类型、合法组合表、CCF_Wrap_Order 与发射证据后逐类核对。"
  - id: "S-COMB"
    requirement: "RXDAT-COMB"
    stimulus: "入口从稳定空闲起接续呈现各字段可区分的 00→10，维持 valid 为 1 更新向量，再撤销 valid 并改字段。另分开执行 00→10→01→11→空闲结构诊断。"
    expected: "两路在每步稳定后反映当步对应字段，无旧拍残留或额外响应。混合诊断应有五份快照、两个有效响应、四个有效候选。"
    oracle: "inputs/rtl/RXDAT.sv#L31-L80 的固定组合结构与独立逐步输入记录。"
    completion: "同一稳定窗口逐步匹配双路输出和当步输入，核对各路缺失、多余、比较数与终止步。父级连续拍许可另取证。"
    status: active
  - id: "S-BEAT"
    requirement: "RXDAT-BEAT"
    stimulus: "DAT 生产者角色在稳定空闲后分别以 io_out_valid=1 呈现 00 和 10，使用可辨识数据，最后撤销 valid 并保留 DataID=10。"
    expected: "按响应 valid、写 valid、last 排列，00 得 1/1/0，10 得 1/1/1。空闲 10 时两路 valid 为 0，last=1 仅供诊断。"
    oracle: "inputs/rtl/RXDAT.sv#L31-L35 和 #L77-L80 给出本地格式。inputs/docs/rxdat-chi-eb.md#L10 确立位置。"
    completion: "两有效向量各核对一次双路有效及各路载荷，撤销后两路有效记录无增量。last 关联位置。"
    status: active
  - id: "S-VALID-SNAPSHOT"
    requirement: "RXDAT-VALID-SNAPSHOT"
    stimulus: "对已知前态输入 valid 两值与四种 DataID，空闲时改变索引、数据、元数据及错误字段。01/11 的活动观察独立标记结构诊断。"
    expected: "每步独立检查两路 valid。双有效有两项比较义务，仅写有效保留写比较，空闲两路均无有效增量。无效路变化归诊断。"
    oracle: "inputs/rtl/RXDAT.sv#L31-L35 和 #L71-L80 的端口结构，独立驱动步骤。"
    completion: "逐路核对 1/0 缺失及 0/1 多余，记录各路有效与比较数和步号。两路均按自身 valid 分类，终止空闲无额外记录。"
    status: active
  - id: "S-DATID-DIAG"
    requirement: "RXDAT-DATID-DIAG"
    stimulus: "从稳定空闲分别以 01、11 呈现不同 TxnID 和 256 位数据，每个编码均做有效和仅撤销 valid 对照。"
    expected: "有效时响应 valid=0、写 valid=1、mask=00，写索引及两半数据遵循当前拍。无效响应的 last=0 仅作诊断。"
    oracle: "inputs/rtl/RXDAT.sv#L31-L35 和 #L77-L80，仅结构基准。"
    completion: "两个编码各比较一项写候选和零条响应有效记录，撤销后双路都无有效增量。真实目标接受及副作用归 S-PARENT-ZERO。"
    status: active
  - id: "S-DATID-LINE-OOD"
    requirement: "RXDAT-DATID-DIAG"
    stimulus: "假设在 256 位 DAT 的 64 字节整行中把 01 或 11 当成一个完整 32 字节半部编码。"
    expected: "该整行合同只定义 00 和 10 作为两个位置。01/11 归入结构诊断及独立端点域调查。"
    oracle: "inputs/docs/rxdat-chi-eb.md#L10-L11。"
    completion: "整行样本的准入账本标明排除原因。亚拍或其他可能事务的合法性由 S-ENDPOINT-DOMAIN 确认。"
    status: out-of-domain
    reason: "CHI E.b 该整行条件只定义 00/10。CHI 端点负责人另行关闭亚拍和其他事务域取证，叶端诊断由 S-DATID-DIAG 承接。"
  - id: "S-PARENT-ACCEPT"
    requirement: "RXDAT-PARENT-ACCEPT"
    stimulus: "待确认合同后由已连接上游呈现合法的空闲、连续、系统复位隔离与恢复向量，并记录源身份。"
    expected: "以合同接受使能、采样边沿、稳定窗和复位状态判定可接受步，隔离窗口内按合同观察无意外接受。"
    oracle: "缺同基线 Slice 入口使能、采样与复位独立合同。"
    completion: "按完整源身份把实际发射和实际接受逐步对账，检查缺失、多余及连续/恢复窗口。"
    status: deferred
    reason: "OPEN-002。Slice 与上游负责人提供同基线连接、使能、采样和复位合同，并在集成层观察实际接受。"
  - id: "S-PARENT-RESP"
    requirement: "RXDAT-PARENT-RESP"
    stimulus: "生产者在批准的历史中按同一完整身份呈现低→高、高→低、缺半或错误对照，Slice 消费者按实际使能采样。"
    expected: "根据独立合同判断每半接受、消费、写入与合格终态。高半先到或欠半时核对无提前完成，错误路径套用单列终态。"
    oracle: "缺 Slice 响应、MSHR 完成资格、时限和释放合同。CHI 位置和重排条款界定历史。"
    completion: "逐身份观察实际使能/采样和终态，核对两半的接受、消费、写入、完成和释放。检查无提前、重复或错身份释放。"
    status: deferred
    reason: "OPEN-002。Slice 响应及 MSHR 负责人提供消费、完整性、时限和错误终态合同及对应集成证据。"
  - id: "S-PORT-SHAPE"
    requirement: "RXDAT-PORT-SHAPE"
    stimulus: "对当前基线 RXDAT 声明、捕获端口表、将来生成的原生 DUT 和 Picker 绑定位逐项比对。"
    expected: "12 输入、14 输出的名称、方向、无符号位宽与位序一致。Data、DataCheck、Poison 宽 256、32、4，写数据、mask 宽 512、2。"
    oracle: "inputs/rtl/RXDAT.sv#L2-L29 和 inputs/rtl2spec/evidence/ports.csv 是结构基准。"
    completion: "实际导出后核对全部 26 项并记录差异，缺位不可补值掩盖。下游语义宽度由 S-WIDTH-CONTRACT 承接。"
    status: active
  - id: "S-TXN-SLICE"
    requirement: "RXDAT-TXN-SLICE"
    stimulus: "已知当前输入独立保存 12 位 TxnID，在 00 和 10 对固定低 0x5a 扫全高四位，另固定高位 0xf 扫全低八位，覆盖 0x00、0x7f、0x80、0xff。"
    expected: "当步有效的响应 mshrId 和写 id 都等于该输入的低 8 位，间距和位置变化不改变位片定义。"
    oracle: "inputs/rtl/RXDAT.sv#L34 和 #L78 的位片结构与独立输入身份记录。"
    completion: "每个有效步两路各比较索引并对账，固定低位换高位和固定高位换低位分别统计。完整身份匹配和槽位安全归 S-ID-CONTRACT。"
    status: active
  - id: "S-ID-CONTRACT"
    requirement: "RXDAT-ID-CONTRACT"
    stimulus: "取得合同后从当前基线分配合法在途事务，按许可选同低位异高位及槽位合法复用历史。"
    expected: "独立身份分配决定实际消费及回填地址，合法复用时仍保持逐身份匹配，按合同检查无提前或重复释放。"
    oracle: "缺当前基线 TxnID 域、MSHR 槽位、并发分配和复用规则。"
    completion: "对每个源完整身份关联分配、占用、实际消费、地址、写入和释放事件并检查合同窗口。"
    status: deferred
    reason: "OPEN-001。L2 事务分配、MSHR 和消费者负责人提供编码、真实索引域、并发及复用合同，再以可达样本结清。"
  - id: "S-META"
    requirement: "RXDAT-META"
    stimulus: "生产者均在 00 和 10 送可区分的字段并独立轮换。边界 Opcode 0x7/0x8、零与最大值作为结构探针，真实事务只用获准组合。"
    expected: "响应有效时 HomeNID、DBID、Resp、RespErr、TraceTag 各按输入原样，chiOpcode 高三位 000、低四位与源 Opcode 一致。"
    oracle: "inputs/rtl/RXDAT.sv#L71-L76 和固定端口表。inputs/docs/rxdat-chi-eb.md#L14 给出合前提的 RespErr 码义。"
    completion: "同窗口比较每个有效通知的所有元数据、索引、last、corrupt 以及写路义务，逐字段轮换和边界分账。无效载荷单列诊断。"
    status: active
  - id: "S-WIDTH-CONTRACT"
    requirement: "RXDAT-WIDTH-CONTRACT"
    stimulus: "取得实际生产者类型、合法域与下游读位策略，针对 Opcode、元数据与回填字节和掩码逐字段追踪。"
    expected: "合法输入均可在生成端口表达，响应及回填消费者所需字段与语义在采样点完整可辨。"
    oracle: "缺同基线生产者类型、生成条件，及响应与回填消费者实际读位的独立证据。"
    completion: "核对类型及接线，并在真实消费使能点核实所需信息，按字段记录无法证明的范围。"
    status: deferred
    reason: "OPEN-001。RXDAT、CHI 生产者和 Slice 消费者负责人提供类型、编码与读侧合同，再逐字段关闭。"
  - id: "S-CHI-DATACHECK"
    requirement: "RXDAT-CHI-DATACHECK"
    stimulus: "DataCheck 启用且对位得到确认后，DAT 生产者角色在许可非错误 RespErr 下构造两种字节极性和单错/恢复对照，Poison 保持干净。"
    expected: "每个数据字节与对应校验位的总置位数为奇数时码字干净，单翻校验位或数据位使目标字节失配。独立结果登记到输入字节。"
    oracle: "inputs/docs/rxdat-chi-eb.md#L12-L14 独立定义奇校验与适用性。真实端点启用及物理对位由 S-CHECK-BINDING 承接。"
    completion: "对 0..31 的两种极性记录码字、目标字节、当步有效响应及配套结构汇总比较。启用/对位证据缺失的样本归 S-CHECK-PINS 诊断，协议义务保留。"
    status: active
  - id: "S-CHI-POISON"
    requirement: "RXDAT-CHI-POISON"
    stimulus: "Poison 启用且对位得到确认后，合法非错误响应中用四个不同 8 字节区，保持校验正确，逐区给出全清、单区标记和再清除。"
    expected: "每个原始 Poison 标记对应 8 字节区域，且该区才被源标为损坏。叶级输出只观察汇总。"
    oracle: "inputs/docs/rxdat-chi-eb.md#L13-L14 独立定义粒度和适用性。区域位号证据由 S-CHECK-BINDING 承接。"
    completion: "记录四区域的源边界、原标记和实际位号，按合条件的打包合同核对，关联本地有效快照。仅有 corrupt 时保留区域对位 gap。"
    status: active
  - id: "S-CHECK-PINS"
    requirement: "RXDAT-CHECK-PINS"
    stimulus: "从干净的当前二态向量出发，在非错误码下用独立奇校验位置签名及互补对照，每次只翻一个校验位或一个 Poison 位并恢复。"
    expected: "叶级当前捕获映射下单错对应有效通知的 corrupt=1，干净及恢复值为 0。位置签名干净向量检测字节接线错位。"
    oracle: "inputs/rtl/RXDAT.sv#L36-L70 的结构映射。用于生成样本的置位计数算法源自 inputs/docs/rxdat-chi-eb.md#L12-L13。"
    completion: "逐位核对校验 i 与低位起算字节、Poison 四个单置和清除及双路有效。单一汇总无法区分 Poison 位的互换，交 S-CHECK-BINDING。"
    status: active
  - id: "S-CHECK-BINDING"
    requirement: "RXDAT-CHECK-BINDING"
    stimulus: "取得当前 256 位配置及关闭值合同，沿真实源打包、叶级接线和 Picker 绑定呈现逐字节、逐区域标记。"
    expected: "启用、关闭时的约束和观察到的物理编号与独立生产者及导出合同一致。"
    oracle: "缺同基线端点特性配置和关闭值、原始 DAT 与 Picker 物理位映射。"
    completion: "核对全部 32 个字节、四个区域及有效采样窗，记录逐项对位和正反对照。"
    status: deferred
    reason: "OPEN-001。CHI 端点、RXDAT 与导出绑定负责人提供启用/关闭及物理接线依据，以原始 DAT 到比较器的追踪关闭。"
  - id: "S-RESPERR-OK"
    requirement: "RXDAT-CHI-RESPERR"
    stimulus: "DAT 生产者角色在源记录已证明允许 OK 的 Opcode 与正常历史中，令 respErr=00，保留实际特性启用条件。"
    expected: "00 的独立语义为 OK。有效通知的原错误码应为 00。校验及 Poison 各在相应启用条件成立时检查独立输入语义。"
    oracle: "inputs/docs/rxdat-chi-eb.md#L14 及已确认的实际生产许可。原样位值依据 S-META。"
    completion: "记录源历史、许可证据、适用字段及同拍原样码比较。缺合法依据时可单列 S-RESPERR-DIAG 结构样本，并保留协议缺口。"
    status: active
  - id: "S-RESPERR-EXOK"
    requirement: "RXDAT-CHI-RESPERR"
    stimulus: "待端点认可后，用同完整身份的独占请求及独占成功历史，呈现合同允许的响应 Opcode 和 respErr=01。"
    expected: "01 表示 EXOK，响应有效时原样报 01。校验和 Poison 只在各自启用条件适用时解释。"
    oracle: "inputs/docs/rxdat-chi-eb.md#L14 定义码义，缺当前端点的合法 Opcode 与独占成功历史。"
    completion: "保留请求、响应身份、成功依据、实际发射/采样和父级消费。与允许的 OK 历史区分并核对原样码。"
    status: deferred
    reason: "OPEN-001。CHI 端点负责人确认合法响应配对并提供同身份独占成功及真实发射证据。"
  - id: "S-RESPERR-DERR"
    requirement: "RXDAT-CHI-RESPERR"
    stimulus: "待端点核准相应 Opcode 和出错历史后，由生产者呈现 respErr=10 的数据错误响应。"
    expected: "10 表示 DERR，有效通知原样转出。DataCheck 与 Poison 在该历史不适用。"
    oracle: "inputs/docs/rxdat-chi-eb.md#L14 定义码义及适用性，缺同基线获准的 DERR 响应历史。"
    completion: "在合法历史对账源类型、原样码、适用性及父级错误终态，终态合同见 S-PARENT-RESP。"
    status: deferred
    reason: "OPEN-001。CHI 端点负责人提供准许的 DERR 发射条件和样本，Slice 消费者按 OPEN-002 确认错误终态。"
  - id: "S-RESPERR-NDERR"
    requirement: "RXDAT-CHI-RESPERR"
    stimulus: "待端点核准相应 Opcode 和出错历史后，由生产者呈现 respErr=11 的非数据错误响应。"
    expected: "11 表示 NDERR，有效通知原样转出。DataCheck 与 Poison 在该历史不适用。"
    oracle: "inputs/docs/rxdat-chi-eb.md#L14 定义码义及适用性，缺同基线获准的 NDERR 响应历史。"
    completion: "在合法历史对账源类型、原样码、适用性及父级错误终态，与 DERR 分账。"
    status: deferred
    reason: "OPEN-001。CHI 端点负责人提供准许的 NDERR 发射条件和样本，Slice 消费者按 OPEN-002 确认错误终态。"
  - id: "S-RESPERR-DIAG"
    requirement: "RXDAT-CHI-RESPERR"
    stimulus: "按已知叶端结构，保持当前拍数据/校验和 Poison 干净、两路有效并轮换两位 RespErr。无生产者合法依据的配对标为结构诊断。"
    expected: "四码均原样转出。当前捕获结构对 00/01 汇总为 0，对 10/11 汇总为 1，两路有效不受错误码改变。"
    oracle: "inputs/rtl/RXDAT.sv#L31-L36 和 #L71-L80 提供结构基准。inputs/docs/rxdat-chi-eb.md#L14 界定协议条件。"
    completion: "逐码比较原样值、corrupt、两路 valid 及有效字段，确认清洁恢复。DERR/NDERR 时的校验/Poison 输入变化不取得独立协议信用。"
    status: active
  - id: "S-CORRUPT"
    requirement: "RXDAT-CORRUPT"
    stimulus: "在 00 与 10 的稳定候选上按三源布尔表呈现合法前提已知的隔离向量及单列结构组合。DERR 与 NDERR 各做对照。"
    expected: "按当前结构，任意源出现时 corrupt=1。清洁及恢复时为 0，RespErr 原样，两路 valid 和候选映射按当步条件。"
    oracle: "inputs/rtl/RXDAT.sv#L31-L80 仅定义本地 OR 结构。独立输入判定使用 inputs/docs/rxdat-chi-eb.md#L12-L14。"
    completion: "分别核对两个有效位置的清洁、全部单源/双源/三源及恢复，取完整双路快照。错误码下另两源的影响被遮蔽，独立优先和消费归 S-CORRUPT-CONTRACT。"
    status: active
  - id: "S-CORRUPT-CONTRACT"
    requirement: "RXDAT-CORRUPT-CONTRACT"
    stimulus: "取得规则后由同基线生产者呈现合同允许的无错、单源/多源及启用/关闭历史，跟踪后续消费和回填决策。"
    expected: "根据独立合同检查汇总、优先、候选资格、异常去向及实际副作用。一个汇总位无法归因到某区域或区分所有优先策略。"
    oracle: "缺评审后的 RXDAT 聚合/优先/关闭策略及消费者错误处理合同。"
    completion: "按身份在叶端及父级决策窗比较输出、实际资格、写入或异常终态。无法区分的优先级仍待证。"
    status: deferred
    reason: "OPEN-001。RXDAT 设计及响应/回填消费者负责人提供策略和可区分观察，按合法成对历史关闭。"
  - id: "S-REFILL"
    requirement: "RXDAT-REFILL"
    stimulus: "从已知空闲呈现 00 和 10，选非对称半行和边界数据，确保相邻当前数据不同。补 01/11 的独立零掩码结构诊断。"
    expected: "写有效时 id 为源低 8 位，两个 256 位数据切片均等于当步 Data。00 的 mask=01，10 的 mask=10，01/11 的结构 mask=00。"
    oracle: "inputs/rtl/RXDAT.sv#L77-L80 提供本地格式，inputs/docs/rxdat-chi-eb.md#L10 提供整行位置及字节对照。"
    completion: "逐步在同一稳定窗口核对写 valid、id、两个数据切片和掩码，按两路观察规则核对撤销。真实目标接受、存储与组装归 S-PARENT-WRITE。"
    status: active
  - id: "S-PARENT-WRITE"
    requirement: "RXDAT-PARENT-WRITE"
    stimulus: "合同具备后，用当前基线真实 Slice 和回填目标，从两半及邻槽均有区分值的初态给合法低半、高半和完整历史。"
    expected: "以独立目标规则判断地址、槽位、使能和实际提交。按合同核对选中半更新、未选半及邻槽保留，两半组装与完成状态。"
    oracle: "缺同基线目标接受/采样边沿、地址、掩码作用及提交合同。"
    completion: "分别观察实际目标接受和提交的边沿、写前后存储及状态，逐身份及半部对账。"
    status: deferred
    reason: "OPEN-002。Slice 和回填缓冲负责人提供使能、真实采样、地址及掩码合同，给出非对称初值的集成写入证据。"
  - id: "S-PARENT-ZERO"
    requirement: "RXDAT-PARENT-ZERO"
    stimulus: "确认合法到达后，同一可区分初态构造有效零掩码与非零掩码对照，直接观察写目标。"
    expected: "依据目标合同判定实际接受、存储更新与否、有效位、占用、完成及错误状态。零掩码和无效候选都按各自合同判定。"
    oracle: "缺合法零掩码路径及同基线写目标处理合同。"
    completion: "在实际接受和提交窗口逐项检查存储和其他状态，或用经审查的不可达证据关闭集成路径。继续保留叶端诊断。"
    status: deferred
    reason: "OPEN-002。回填目标及 Slice 负责人证明合法到达并给出成对集成记录，或提供经审查的不可达证明。"
```

## 受控普通读与写回重叠

原始 gap-10 的对齐 `ReadNotSharedDirty` 由实际生产者发出两条未经修改的 `CompData_UC/OK`，原请求目标/源/事务为 2/0/0，两拍目标/源/事务为 0/2/0。冷目录与 MSHR 前态支持初态 I。CHI E.b 表 4-33、4-25、9-1、9-2 许可此组合。按 §2.10.4、§2.10.6–2.10.8，地址 `0x80000000` 的 `CCID=0`，256 位 DataID 0→2 满足本笔关键块先行。 [CHI 适用条款](../../../manifest/rxdat.json) · [错误码许可](../../../manifest/rxdat.json) · [目录前态](../../../manifest/rxdat.json)

`test_writeback_overlap_read_projection` 依据原始 REQ、DAT 和独立 AXI R 记录比较两半位置及字节。`test_writeback_overlap_ok_response` 比较同一合法历史的实测原码 00。`test_writeback_overlap_clean_datacheck` 按原 AXI R 字节独立计算奇校验，比较两拍实测码字，固定 E.b 构建和生成接线支持这一清洁码字适用性。`test_writeback_overlap_datacheck_link_fault` 先独立确认未改动的两个源包，在叶端输入边界仅翻转高半校验位 31，保持数据、身份、OK 和 Poison 不变。对照应只定位字节 31，高半应报本地 corrupt，低半保持清洁。四例均在窗口 1、2 检查双路有效和各自完整有效载荷，用实测掩码及字节偏移重组成原整行，在窗口 3 撤销并结清 2/2。DataCheck 信用限于清洁及这一受控传输故障。其他字节的端点故障路径、Poison 区域适用性、其他端点顺序及全局保序继续跟踪 OPEN-001。原 `0x080`、gap 19/20 和单字段编辑仍为错目标记录及对照。 [真实叶端测试](../../../manifest/rxdat.json) · [原始发射](../../../manifest/rxdat.json) · [冻结配置](../../../manifest/rxdat.json)

`test_writeback_overlap_history` 从只读同基线外部 FST 检查实际 MSHR 双拍消费、半行提交、同槽未选半及另 15 槽不变、写路 1 静默、读回和相同 Get 的有序双拍 D 结清。以已接受 Get、前置分配的槽 0、独立源字节和 CHI 位置核对该次状态，错掩码、错槽、漏拍、未选半及邻槽修改为检查器负控。在这个已绑定且没有额外回填写许可的 Get 中，第二次提交后至第二拍 D 被接受，逐个回填时钟沿比较沿前及沿上的全 16 槽。槽 0 两半按独立 AXI R 数据核对，其余槽按事务写前状态核对。读回后、首拍 D 前的瞬时邻槽与目标槽变化，以及中间采样缺失，均为观测记录负控。S-PARENT-WRITE 保留原独立目标采样、地址和掩码合同及当前父级执行的缺口。该受控分段复核保留目录所有权、其他拍序、身份复用、端点特性及错误终态缺口。 [检查与回执](../../../manifest/rxdat.json)

## 阶段 14.1 用例追溯

测试入口位于 `ut_project/tests`。下表的每个 active 场景有实际交易入口。参数化节点 ID、真实结果及起始和终止窗口诊断见签名定向运行。用例保留提交前的源身份和完整输入，在首个 CombStable 比较实测输入、两路 valid 和每路完整有效载荷。独立场景期望来自表列输入历史、CHI 输入规则及本地捕获结构。各序列显式撤销，并通过 `finish()` 结清逐路预期、观察及比较。

| Active 场景 | 交易入口 | 实际比较及适用范围 |
| --- | --- | --- |
| S-LINE-POS | [test_line_position_by_data_id](../../../manifest/rxdat.json)、[test_seeded_line_payload_and_two_positions](../../../manifest/rxdat.json) | 各执行一次低半先到和高半先到。两例均按完整源身份和 CHI 字节位置从实际掩码选择候选，重建预存 64 字节。各比较两次响应和两次回填。随机节点按 `toffee_ut_seed` 预存 8 条 64 字节源数据，固定 OK、无 Poison，按 00、10 顺序检查实测输入、奇校验、响应和回填，按实测掩码重建各行。撤销后结清 16 次响应和 16 次回填。[test_ordinary_read_projection](../../../manifest/rxdat.json) 从 [run.log](../../../manifest/rxdat.json) 提取两条原始 RN DAT，按独立的 AXI R 字节和奇校验核对实际低高半、双路载荷及撤销，预期结清 2/2。保留 0x080 错目标负例，结构呈现仅计本地比较。端点次序许可待证明，协议覆盖保持未采样。 |
| S-COMB | [test_consecutive_halves](../../../manifest/rxdat.json)、[test_valid_matrix_and_changed_idle](../../../manifest/rxdat.json)、[test_mixed_contiguous_leaf_windows](../../../manifest/rxdat.json) | 检查变更字段的空闲窗和连续当前向量。混合序列为 00→10→01→11→撤销，共五个受测窗，结清 2 响应和 4 回填。 |
| S-BEAT | [test_minimum_low_half](../../../manifest/rxdat.json)、[test_consecutive_halves](../../../manifest/rxdat.json)、[test_valid_matrix_and_changed_idle](../../../manifest/rxdat.json) | 比较两个有效位置的同窗双路 valid、last、完整有效载荷及撤销。孤立半拍的父级终态待证明。 |
| S-VALID-SNAPSHOT | [test_valid_matrix_and_changed_idle](../../../manifest/rxdat.json)、[test_mixed_contiguous_leaf_windows](../../../manifest/rxdat.json) | 核对全部八个 valid × DataID 组合。逐个编码先呈现字段可区分的空闲，随后有效，再变更字段并撤销。两路分别按 valid 结清。 |
| S-DATID-DIAG | [test_zero_mask_leaf_diagnostic](../../../manifest/rxdat.json)、[test_mixed_contiguous_leaf_windows](../../../manifest/rxdat.json) | 不同身份和数据的 01、11 各保留默认入口拒绝、结构零掩码候选和原码撤销。混合序列补充相邻有效位置之后的连续诊断。 |
| S-PORT-SHAPE | [test_native_port_shape_against_captured_interface](../../../manifest/rxdat.json) | Bundle 将 26 个实际 Picker 导出名称、方向及归一化宽度与捕获声明核对。事务用例检查 Data 的 0/255 位、对应校验和 Poison 端点、两个实测回填切片及两个位置的掩码。 |
| S-TXN-SLICE | [test_full_txn_id_to_both_leaf_indexes](../../../manifest/rxdat.json) | 每个位置分别扫 16 个高四位和 256 个低八位，保留完整输入身份且同时比较两路载荷。完整身份分配和槽位安全仍待证明。 |
| S-META | [test_minimum_low_half](../../../manifest/rxdat.json)、[test_metadata_one_field_at_a_time](../../../manifest/rxdat.json) | 在两个位置以独立向量比较 Opcode 0x7/0x8、每字段零值、最大值和可区分高位，另遍历原始 RespErr。每个位置结清 20/20。组合资格仍待证明。 |
| S-CHI-DATACHECK | [test_chi_odd_parity_on_presented_bytes](../../../manifest/rxdat.json) | 独立规则核对实测输入的奇校验字节及失配位置。两位置各 320 个双路比较，覆盖 32 个字节、互补极性、单翻数据/校验位、双翻和恢复。仅向 S-CHECK-PINS 记结构覆盖。特性及端点对位待证明。 |
| S-CHI-POISON | [test_chi_poison_by_source_region](../../../manifest/rxdat.json) | 两个位置分别比较四个可区分的 8 字节区域、相邻边界、实际置位及清除。各 9 个双路比较，向 S-CHECK-PINS 记结构覆盖。启用条件和外部源至引脚对位待证明。 |
| S-CHECK-PINS | [test_check_pin_byte_signatures_and_isolated_poison](../../../manifest/rxdat.json) | 两个位置各有五组索引签名及互补、32 个校验位独立翻转及恢复、四个 Poison 位独立置位和清除。各结清 83/83。 |
| S-RESPERR-OK | [test_normal_ok_response_with_applicability](../../../manifest/rxdat.json) | CHI 条款给出 00 的码义。默认 API 范围内核对 00/10 两位置的原码 00 和完整有效双路载荷，向 S-RESPERR-DIAG 记结构覆盖。端点 Opcode、历史及特性适用性待证明。 |
| S-RESPERR-DIAG | [test_resperr_four_leaf_codes_and_recovery](../../../manifest/rxdat.json) | 两位置分别核对四个原始码及 corrupt=0/0/1/1 后回到 00。每个位置结清五次响应及五次回填。DERR/NDERR 中的检查和 Poison 位不产生独立协议判定。 |
| S-CORRUPT | [test_corrupt_three_sources_and_clearing](../../../manifest/rxdat.json) | 按两位置和两个错误码组合成四个节点，各执行完整真值表、单源清洁对照及恢复，各结清 11/11。端点许可及独立的聚合、优先和消费策略待证明。 |
| S-REFILL | [test_consecutive_halves](../../../manifest/rxdat.json)、[test_refill_data_boundaries](../../../manifest/rxdat.json)、[test_mixed_contiguous_leaf_windows](../../../manifest/rxdat.json) | 比较实际两切片、掩码、索引和 valid，包含非对称连续数据、全零、全一和两端单置。01/11 零掩码按本地候选比较。实际存储待证明。 |

本轮种子 1 的定向运行共 32 PASS，含 23 个新节点、四个原 API 节点和五个 Bundle 设施正反对照。原 API 节点分别比较 1/1、2/2、0/1、0/1 次响应/回填，其中两种 DataID 诊断在默认入口拒绝后走同一真实交易路径。Bundle 自检的缺端口、错误宽度、错误方向和别名是设施的错误对照。已验收 checker 的缺失、多余、错字段和重复窗口对照沿用原入口。 [本轮签名回执](../../../manifest/rxdat.json) · [逐节点结果](../../../manifest/rxdat.json) · [覆盖工件清单](../../../manifest/rxdat.json)

阶段 12 种子 1 的签名定向运行记录四个原 API 节点的 4 PASS，响应/回填比较数同上。 [原 API 回执](../../../manifest/rxdat.json)

同一普通 gap-10 读的两个原始未改动 CompData 为 `S-CHI-POISON` 提供全清对照。独立 AXI R 给出两个 32 字节数据字，每拍四个可区分的 8 字节区域均为清洁源数据。CHI E.b §9.5/§13.10.53 规定区域语义，§9.8 界定与 DataCheck 的独立适用性。真实叶端节点检查每拍 Poison 四位全清、原身份、双路有效载荷及撤回，并在同一历史的高拍仅反转 DataCheck[31]，对照高拍单校验失配与清洁低拍。签名比较覆盖 `applicable_clear` 及交叉的 `clean`、`check_only`。逐区域生产者标记、真实混合来源和父级错误终态仍缺独立证据。 [实际证据](../../../manifest/rxdat.json)

12 个 deferred 和 1 个 out-of-domain 场景沿用结构化合同中的处置。OPEN-001 跟踪端点许可、配置、物理对位、身份和局部策略。OPEN-002 跟踪父级接受、消费、目标写入和完成。OPEN-003 跟踪完整运行、覆盖及最终交付证据。
