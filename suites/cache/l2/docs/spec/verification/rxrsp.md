

## 2026-12-27 新基线接入

本次绑定 `public-9b0eeb0a5 / DefaultConfig`，顶层为 `RXRSP`。已核对完整叶级 RTL，仅第一行生成工具版本注释不同。构建选项除并发数与超时外一致。复用范围限于此叶模块，父级行为需另行确认。

原任务 `task-000003` 在 `public-292ba8ef6` 完成，原始行覆盖率 3/5（60%），全选 24 PASS。保留 **INCOMPLETE** 和全部开放义务。详见[来源清单](../../../manifest/rxrsp.json)。下文的版本、运行及验收描述均按原任务日期理解，未将旧结果计作新基线实测。

# rxrsp 验证规格

## 验证对象与依据

沿用 [rxrsp 设计主规格](../design/rxrsp.md) 的 7 个行为族、14 个稳定要求及 14 个检查点。工程使用 stock `ut_project`，真实测试入口为 `tests`。对应 `public-292ba8ef6 / DefaultConfig` 的登记闭包仅有 `inputs/rtl/RXRSP.sv`。输入盘点 `ut_project/results/input_inventory.json` 为 `derive`，`documents: {}`、`document_paths: []`。RTL 第 3–20 行用于核对端口方向与位宽，第 23–31 行用于定位候选接线。两者共同限定本轮可观测范围。独立协议依据缺失，设计的 9 项 inferred 和 5 项 OPEN 保持原状态。

| 用途 | 本阶段采用的依据 | 证据范围 |
|---|---|---|
| 激励与身份 | 测试侧预先登记稳定位置、九个原始输入值、相邻位置唯一变更的字段或指定交叉，随后从实际输入引脚回读核对 | 样本编号和完整入口 TxnID 来自输入侧。编号代表一次观察，TxnID 的 12 位是输入位模式，mshrId 的 8 位是出口视图 |
| 采样与结清 | 端口声明与原生包装的组合求值能力。输入回读与计划相符、组合求值后保持输入、同组读齐九个输出，再独立对账预定样本和已采样记录 | 可核验样本已实驱、已在稳定条件下观测、已逐项处理。此依据不需要协议许可或映射关系 |
| 候选关系比较 | 驱动前的原始值、手定边界答案和成对变更关系，设计检查点提供 inferred 比较假设 | 记录实际值与候选关系是否一致。候选关系的正确性仍待独立合同，差异留证并按设施或设计依据归因 |
| 生产与消费语义 | 待登记适用的 CHI RSP、生产端、slice/MSHR 和字段或信贷消费者合同 | 发射许可、身份分配、字段解释和实际完成分别留在五个 OPEN 场景。材料经操作者重新启动登记后，核对配置、条款和实际观察点 |

## 事务、采样与完成

外侧 RSP 生产者角色驱动 `io_out_valid` 及 `io_out_bits_{txnID,opcode,srcID,dbID,resp,pCrdType,respErr,traceTag}`。当前闭包由单元环境代驱这些入口，真实生产端实例和许可前态待确认。输入使用匹配端口位宽的稳定二进制；在这一物理驱动域内，两个 valid 电平以及指定字段变化都可施加。valid=1 的位模式、valid=0 期间字段变化以及连续两个 valid=1 的快照都没有当前配置的协议许可证明。保留码、跨字段约束和实际可达历史由生产者合同分类，不能用物理驱动域扩充协议合法域。

叶块面向 slice 的出口观察为 `io_in_valid`、`io_in_mshrId` 与 `io_in_respInfo_{chiOpcode,srcID,dbID,resp,pCrdType,respErr,traceTag}`。现有环境先写入完整输入组，再由唯一的 `Execution` 执行一次真实 `CombStable`。监视器核对求值前后的输入回读，按同组输入采集九个出口。完整性或稳定性异常由设施报错。叶块接口没有时钟、复位、ready 或接受/完成事件。真实 slice 的采样与终态相位由其合同确定。

每个位置登记场景、输入顺序号、原始值、实际入口回读和同时取得的九个出口。每项计划样本有一次完成记录，成对及相邻历史中的每个位置分别计账，即使输入值相同。对满足采样条件的完整记录执行对应候选比较，统计缺样、重复、陈旧样本、额外记录和不一致。字段碰巧相同或同一次缓存读值不能替代新的组合采样。叶块完成以计划位置与完整观测逐项对账为界；消费、路由、释放与信贷更新由集成合同对应的实际事件结清。

## 基础事务 API

功能用例用已进入的 `env` fixture，构造不可变的 `RxrspRequest` 和预先固定的 `RxrspResponse`，调用 `await env.transact(request, expected=expected)` 并取得完整的 `RxrspResponse`。用 `env.finish()` 读取 `RxrspLedger`。场景只提交事务、比较响应和检查账本。设施自检和故障定位仍可使用 `exchange` 的 `RxrspSnapshot` 查看位置和物理回读。两个入口共用同一个 checker、驱动、监视和 coverage 路径。

- 两种记录在 `valid=0` 时同样要求九个字段。构造器对缺失、未知或重复参数报 `TypeError`。字段须为无符号整数，既有布尔值按 0/1 处理。非整数、负值或超宽值报含字段名的 `ValueError`。调用时遗漏 `expected`、传未知参数或以字典等代替规定记录报 `TypeError`，在该次计划与写入之前拒绝。期望值的 `chi_opcode` 为七位，因而可以用宽度合法的错值验证比较。
- checker 先封存请求、期望和软件位置。驱动成功写完整组才记为实际驱动。监视器在首个 `CombStable` 后交付同组观察，checker 验证回读和全部响应字段，为该位置结清。一笔成功调用返回稳定观察中的事务响应，`valid` 是叶块电平。上游协议的发射许可和接受、下游实际路由和完成仍归集成观察。
- 同一事件循环内按到达锁的顺序串行处理。前一笔完成采样和比较后，后一笔才可写入。仅排队时取消的调用无计划、驱动或观察记录。计划后若写入、观测或比较失败（含活动调用取消），原异常立即传播，后续事务报带首错因果链的 `RuntimeError`。宽度合法的错误期望由比较器报 `RxrspComparisonError`。未初始化或已关闭的环境拒绝事务。
- 调用方须在 `finish()`、`start_history()` 或退出 fixture 前等到参与本段历史的调用结束。活动或排队时结账和切换历史均报 `RuntimeError`。静止时 `finish()` 核对计划、实驱、观测与结清位置一一对应，并核对非初始化位置的采样与比较次数。它可以重复检查账本，既有响应比较失败仍计入 `response_failures`。成功用例同时要求完整响应通过比较、账本守恒和 `response_failures == 0`。初始化 idle 占一个位置，计计划、实驱、观测与结清，该位置省略响应比较和覆盖采样。用例显式提供的 `valid=0` 则仍比较并采样。

## 后续最小 API 用例与协议前提

补充研究记录 (归档路径：`../../../../leaf-contract-research-2026-12-10.md`) 第 12–25 行将本配置标为 `public-292ba8ef6 / DefaultConfig`、单核、CHI E.b、OpenLLC，引用 Arm IHI 0050E.b（ID081621）§2.5、§2.11、附录 A.2 表 A-8。记录给出 Arm 原件 SHA-256 `02c120e91b28b93d115341ed63c3a3fd83b5e4fb30e6ceb8f0f2df7a2b1431a2`，摘要列出需核对的字段条件。实际条文和表格逐行取值不在当前锁定输入中。补充研究有助于定位适用条款和构造前提，启动盘点仍为 `derive` 且没有登记的独立规格文件。[Arm 发布原件](https://documentation-service.arm.com/static/6295e03db334256d9ea8ae86#page=488)

补充研究引用 XSCache 提交 `a041f0750e8aa2a831298977e3fac3fbdde7c93b` 的 `src/main/scala/coupledL2/RXRSP.scala:27–55` 与 `Slice.scala:147,263`。前者定位组合叶块，后者定位 CHI RSP 至 MSHRCtl 的交接。与设计规格的实例路径及锁定 `inputs/rtl/RXRSP.sv:23–31` 核对，当前闭包可以观察 valid 和响应位关系、五位 opcode 的七位表示及 TxnID 的低八位视图。Scala 引用来自研究记录。完整身份匹配、同低位在途别名、信用授予和重试配对、消费者采样与终态仍需同基线集成证据。

最小的 CHI 候选采用一笔 `CompDBIDResp`，以一笔满足该响应条件的在途请求和生产端分配的 DBID 为前提。取得表 A-8 的该行、编码来源和绑定到本配置的合法生产历史后，按以下条件冻结完整输入。表中有定义的字段取该响应和历史对应的合法值，要求置零的字段明确填零，其余字段按适用条款及实际生产端取值处理。叶块 API 仍需要完整的九字段记录。

| 请求字段（位宽） | 构造 CHI 候选时的前提 |
|---|---|
| `valid`（1） | 取 1，前提是同基线生产端按已核实的发射及保持条件呈现完整响应。独立核对 CHI flit 和此叶块的 valid 电平绑定。 |
| `opcode`（5） | 从 E.b 的 RSP 编码及此配置输入绑定确定 `CompDBIDResp` 的数值。摘要只给出消息名，不能用探针的数值代填。 |
| `src_id`（11） | 由该生产端合法节点 ID 及配置约束确定，核对表中用法及切点表示。 |
| `txn_id`（12） | 绑定到有独立分配记录且允许接收该响应的在途请求，保留完整 TxnID。另选 `PCrdGrant` 须查其自身 TxnID 限制。 |
| `db_id`（12） | 取该 `CompDBIDResp` 对应的已分配 DBID，核对表中有效条件与生产端赋值。 |
| `resp`（3） | 按该行的有效性和原请求允许的响应状态选择，按要求填写未使用字段。 |
| `resp_err`（2） | 独立于 Resp 核对该行的有效性、允许的错误或无错误取值及相关限制。 |
| `pcrd_type`（4） | 按 `CompDBIDResp` 自己的字段条件确定。另选 `RetryAck` 时须查其信用类型条件及实际信用历史。 |
| `trace_tag`（1） | 按该行和适用的跟踪规则确定，核对实际生产端的标记来源。 |

协议候选的独立判据由已核对的 CHI 条件和真实发射侧的预先登记字段给出。它能检查适用字段的取值，并用测试在驱动前封存的同字段相等关系检查叶块透明性。七位 opcode 格式和八位身份映射仍按设计的 inferred 候选单独判断。当前材料不足以冻结该 CHI 候选的完整数字向量或证明真实协议终态，协议候选保留为待补证计划。

现有证据足以冻结一对**位宽合法的合成叶块 RSP**，作为后续基础 API 用例。沿用 `RXRSP-S-TXNID-VIEW` 的 I2，固定 valid=1，除 TxnID 高位外均相同。以下字段顺序与事务名绑定，用例构造时使用具名参数。

| 类型与字段顺序 | 第一个位置 | 第二个位置 |
|---|---|---|
| `RxrspRequest(valid, src_id, txn_id, opcode, resp_err, resp, db_id, pcrd_type, trace_tag)` | `(1, 0x415, 0x05A, 0x10, 1, 4, 0xA69, 8, 0)` | `(1, 0x415, 0x15A, 0x10, 1, 4, 0xA69, 8, 0)` |
| `RxrspResponse(valid, mshr_id, chi_opcode, src_id, db_id, resp, pcrd_type, resp_err, trace_tag)` | `(1, 0x5A, 0x10, 0x415, 0xA69, 4, 8, 1, 0)` | `(1, 0x5A, 0x10, 0x415, 0xA69, 4, 8, 1, 0)` |

先固定完整字面答案再驱动，分别比较，每个位置都须与相同的固定响应相等。测试的答案生成不读取实测数据、RTL 或 RTL 派生参考实现。高位无影响是该对照检验的局部性质。固定的非零字段能区分常量零、字段错接等结果，`0x10` 的候选七位答案可区分错误的符号扩展。低位视图及格式写入候选答案的依据仍是 inferred 叶块假设。此处的数字没有 CHI opcode 命名或合法在途身份承诺。

新 fixture 中两次 `transact` 都返回完整响应后，`finish()` 须报告 `planned = driven = observed = settled = 3`（含启动 idle）、`sampled = response_checks = 2`、`response_failures = 0`。可在正对照前加入一个缺字段、未知字段或超宽请求的准入负对照，核对账本仍等于仅初始化时的账本，再执行正对照。逻辑上的两笔样本各自结清，归于同一叶级性质。协议合法域、生产历史、身份匹配、逐字段消费和消费者终态继续由原有五项 OPEN 承接。正式用例、全量覆盖与运行证据留在后续阶段。

## 等价类、边界及错误对照

A 和 B 是预定的两套稳定字段向量。按 `TxnID, opcode, SrcID, DBID, Resp, PCrdType, RespErr, TraceTag` 的顺序，A 为 `(0x9C3, 0x10, 0x415, 0xA69, 4, 8, 1, 0)`，B 为 `(0x16E, 0x0F, 0x26A, 0x356, 1, 7, 2, 1)`。valid 单独施加。单变量步固定所有非目标字段。两次位置间变量相同时仍分别验证采样义务，之后的异值快照检出沿用前值。

| 计划 | 稳定入口历史 | 需要区分的观测 |
|---|---|---|
| H1 | `0A → 1A → 0A`，只改 valid | 出口有效指示候选为 0、1、0。数据出口应保持同一快照，区分固定或反相的 valid、陈旧输出及 valid 门控数据 |
| H2 | `0A → 0A → 0B → 0A`，valid 恒低 | 复测相同输入并检查字段变更和恢复。各出口记录本组值，零清除或保留前值的候选错误在非零异值下可见 |
| H3 | `1A → 1A → 1B → 1A`，valid 恒高 | 检查字段能在 valid 不变时更新。将 `0B → 1B → 1A → 0A` 作为交叉，区分等 valid 翻转才更新与组合传播 |
| I1 | 两种 valid 下先测 TxnID `0x000, 0x001, 0x07F, 0x080, 0x0FF, 0x100, 0xFFF` 及低八位逐一置位 | 手定候选八位值依次为 `00, 01, 7F, 80, FF, 00, FF`。`0x080` 区分低七位裁剪，`0x100` 与 `0x0FF` 过界区分错切片 |
| I2 | 固定低字节 `0x5A`，从 `0x05A` 分别变为 `0x15A, 0x25A, 0x45A, 0x85A`，逐次回到基点。对两个 valid 电平重复 | 四对各改变一个高位。候选关系要求九个出口在对内相同。输入全宽身份仍分别记录，别名是否可在途并存留待匹配合同 |
| O1 | 两种 valid 下枚举 32 个五位模式，关注 `00, 0F, 10, 1F` 和 bit 4 跨越历史 | 手定七位候选值为 `0x00, 0x0F, 0x10, 0x1F`。将 `0x10` 符号扩展会读到 `0x70`。枚举覆盖物理编码表示，其中哪些属于可发响应仍待协议分类 |
| F1 | 每种 valid 下测 SrcID、DBID 的零、满值、各位 one-hot 与异值背景，低值 ↔ 最高位置位的相邻对照 | `SrcID=0x400`、`DBID=0x800` 检出丢高位。不同的 TxnID、SrcID 和 DBID 背景用于检出串接。同组出口另查非目标字段保持 |
| F2 | 每种 valid 下逐字段枚举 Resp 8 值、PCrdType 16 值、RespErr 4 值。固定 RespErr 改 Resp，再固定 Resp 改 RespErr，辅以不同值的成对历史 | `Resp=4`、`RespErr=1` 以及 `Resp=1`、`RespErr=2` 区分串接、位宽裁剪和位交换。PCrdType 的 `7 → 8 → 15 → 7` 检查高位、满值和陈旧值 |
| F3 | `(valid,TraceTag) = (0,0) → (0,1) → (1,1) → (1,0) → (0,0)` | 观察两路输出各自随唯一变化项改变，反值组合区分误接 valid、反相和常量 |

小域枚举只针对单字段与 valid 的交叉。宽字段及 12 位 TxnID 保留零、满值、单比特、高位差分、投影边界和异值背景。全接口有 51 个输入位，其中八个数据字段共 50 位。定向向量用于定位错接、串位和陈旧更新。后续可用固定记录种子的二进制位模式抽样补查多字段同时变化，优先保留异值背景并复用上述高风险交叉。记录种子和逐组实驱向量，按端口刻画单独统计。抽样只覆盖实际比对过的向量及相邻位置，尚未展开的高阶组合和生产可达历史继续留作残余。

## 独立参考模型与观察义务

`model.py` 适用于 `public-292ba8ef6 / DefaultConfig` 的无时钟 RXRSP 叶块。场景在提交前用 `plan_history(requests, first_position=...)` 冻结完整有序请求，得到不可变的观察义务。每项义务携带 `Drive(position, request)`，保留九个字段和入口完整的 12 位 `txn_id`。`position` 是逐次提交的软件观察位置，以一组输入后的首次稳定快照为单位。新 fixture 初始化占位置 0，测试提交从 1 开始。分段时由场景给出下一位置，并按计划顺序串行提交，使模型位置与实际 checker 位置对齐。8 位 `mshr_id` 只记录出口视图。两个完整 TxnID 不同的请求各占一个位置，即使它们的九字段响应相同。

| 模型产物 | 独立输入依据与适用范围 |
|---|---|
| 完整请求与逐位置观察义务 | `RxrspRequest` 构造时检查字段完整性和宽度。计划按提交顺序逐项保留完整入口，并要求每项有一次输入回读和首次组合稳定响应。包括显式 `valid=0` 和重复请求。实际回读、稳定相位和结清由现有 driver、monitor 及 checker 核对。 |
| `repeat_of` | 本段输入历史中，完整请求首次出现的位置。组合稳定条件下，相同的九字段输入在各自位置的完整稳定响应应相等。每个位置仍须独立实驱、采样及结清。该性质允许任意一致的稳定响应值，绝对值由适用的固定答案另行检查。 |
| `expected` | 只对上述 I2 的 `0x05A/0x15A` 固定对，以及 H1–H3 的 A/B 在两个 valid 电平下提供完整的预存候选答案。六个表项按全部入口字段精确匹配。I2 两项均为 `mshr_id=0x5A`，A/B 的视图分别为 `0xC3/0x6E`。A/B 的七位 opcode 字面答案分别为 `0x10/0x0F`。这些字面答案及局部相等关系都标记为 characterization，适用范围为相应的合成叶块刺激。 |

模型只在一次 `plan_history` 调用内记录完整请求的首次位置，调用结束即释放查找状态。它没有 DUT 句柄、采样状态或硬件在途状态。固定表之外返回 `expected=None`，仍产生完整请求、逐位置观察和适用的重复输入义务。公开 `env.transact` 始终需要完整的预发 `RxrspResponse`。后续用例若提交表外向量，须先提供适用于该向量的完整预发答案。输入和响应比较、稳定快照、实际守恒与覆盖采样继续由现有设施处理。对新 fixture 的完整 N 笔历史，现有 `finish()` 须对齐 N+1 个计划、实驱、观察和结清位置，其中 N 笔测试提交各采样和比较一次，成功路径的响应失败数为 0。

后续模型自检可使用以下成对控制，将正例和单一错误送到相同的预定检查点。这里只冻结控制的判别条件。

| 正例 | 错误变体及预期判别 |
|---|---|
| I2 对照在位置 1、2 保留完整的 `0x05A`、`0x15A`，两个固定响应均含 `mshr_id=0x5A` | 在位置 2 把入口回读换成 `0x05A`，保留相同响应。逐位置完整入口比较应报告 `txnID` 不符。把位置 2 的八位视图改为 `0x15`，则应报告 `mshr_id` 不符。 |
| A 的预存七位 `chi_opcode=0x10`、`resp=4`、`resp_err=1` | 把七位表示替换成符号扩展值 `0x70`，或单独把 `resp` 改为 `1`。两种宽度合法的替代值应分别在对应字段被拒绝。 |
| `0A → 0A → 0B → 0A` 每一步独立观察。若从位置 1 开始，位置 2、4 的 `repeat_of` 都指向位置 1 | 把 `0B` 的响应替换成前一位置的 `0A`，期望逐字段比较拒绝陈旧响应。省略、重复或重用位置 2 的观测记录，期望位置对账拒绝，即使两个 `0A` 响应逐字段相等。另用相同的表外完整请求重复两次，核对两个位置仍有义务且无固定字面答案。 |

后补 CHI/XSCache 笔记的版本和条款见上文。CHI 摘要用于定位编码和字段适用条款，XSCache 引用用于定位交接边界。启动盘点仍为 `derive`。设计主规格保留 `RXRSP-PROTOCOL-LEGALITY`、`RXRSP-PRODUCER-VALID`、`RXRSP-IDENTITY-CONTRACT`、`RXRSP-FIELD-SEMANTICS` 和 `RXRSP-CONSUMER-COMPLETION` 五项 OPEN。当前模型的出口值与关系只用于叶级刻画，协议签核需要真实生产合法域和历史、完整身份匹配以及消费者字段使用和终态证据。

## 行为族与适用结果域

以下短名在表中均指 `RXRSP-S-` 前缀的结构化场景 ID。组合位关系列对应本层结果，集成语义列对应真实生产或消费者结果。两列分别列出计划、待补证或责任承接。

| 设计行为族 | 叶块样本及可见结果 | 发射、匹配或消费结果 |
|---|---|---|
| `RXRSP-G-VALID` | planned · VALID-LEVEL，稳定 0/1 及相邻变化 | 真实发射与 slice 采样承接到 PRODUCER-HISTORY，叶块电平记录为该项提供对照 |
| `RXRSP-G-VISIBLE-IDENTITY` | planned · TXNID-VIEW，低字节变化与固定低字节的高位差分 | 真实分配和匹配承接到 INFLIGHT-IDENTITY，出口只供比较可见视图 |
| `RXRSP-G-OPCODE-FORMAT` | planned · OPCODE-WIDTH，低位表示及高位边界 | 编码许可承接到 PRODUCER-ENCODING，七位译码对应到 CONSUMER-TERMINAL 的实际路由对照 |
| `RXRSP-G-RESPONSE-FIELDS` | planned · SRCID-BITS、DBID-BITS、RESP-BITS、PCRDTYPE-BITS、RESPERR-BITS、TRACETAG-BIT，分别记录原宽比较和关键交叉 | 有效条件与读位精度承接到 FIELD-CONSUMPTION，消费副作用承接到 CONSUMER-TERMINAL |
| `RXRSP-G-PRODUCER-ADMISSION` | 叶块入口记录可关联生产证据，许可及发射相位需生产层观察 | gap · PRODUCER-ENCODING、PRODUCER-HISTORY，缺配置适用的编码和发射/采样合同及真实发射点 |
| `RXRSP-G-IDENTITY-OWNERSHIP` | 入口全宽与出口窄视图可观测，真实匹配及高位承接需 slice/MSHR 读点 | gap · INFLIGHT-IDENTITY，缺身份分配、别名、实际匹配及释放证据 |
| `RXRSP-G-CONSUMER-HANDOFF` | 字段和有效位是本层观察，字段读使能、路由与终态须在接收端采集 | gap · FIELD-CONSUMPTION、CONSUMER-TERMINAL，缺独立语义及实际读点、路由和终态证据 |

未分类项逐一归入上述 gap：保留或受限编码与组合归 PRODUCER-ENCODING，保持、连续响应和无效期约束归 PRODUCER-HISTORY，同低位身份的合法承接归 INFLIGHT-IDENTITY，字段未定义及有效读位归 FIELD-CONSUMPTION，适用的错误、信贷和生命周期终态归 CONSUMER-TERMINAL。确认这些分类前，不为未定义值指定协议答案，也不把缺证的组合标为协议出域。

```yaml
kind: verification
dut: rxrsp
behavior_matrix:
  - scenario: RXRSP-S-VALID-LEVEL
    outcome: "两种有效电平、双向变化与字段变化时的稳定有效电平"
    status: planned
    reason: "端口位模式刻画可执行，计划走组合采样与候选关系比较。协议适用性及消费结果按对应 OPEN 场景承接。"
  - scenario: RXRSP-S-TXNID-VIEW
    outcome: "低字节可见、高四位差异及其跨 valid 的组合观察"
    status: planned
    reason: "端口位模式刻画可执行，计划走组合采样与候选关系比较。协议适用性及消费结果按对应 OPEN 场景承接。"
  - scenario: RXRSP-S-OPCODE-WIDTH
    outcome: "低五位保留与高两位边界表示"
    status: planned
    reason: "端口位模式刻画可执行，计划走组合采样与候选关系比较。协议适用性及消费结果按对应 OPEN 场景承接。"
  - scenario: RXRSP-S-SRCID-BITS
    outcome: "11 位 SrcID 当前输入及相邻变化"
    status: planned
    reason: "端口位模式刻画可执行，计划走组合采样与候选关系比较。协议适用性及消费结果按对应 OPEN 场景承接。"
  - scenario: RXRSP-S-DBID-BITS
    outcome: "12 位 DBID 当前输入及相邻变化"
    status: planned
    reason: "端口位模式刻画可执行，计划走组合采样与候选关系比较。协议适用性及消费结果按对应 OPEN 场景承接。"
  - scenario: RXRSP-S-RESP-BITS
    outcome: "响应状态位的原宽表示及与错误位的区分"
    status: planned
    reason: "端口位模式刻画可执行，计划走组合采样与候选关系比较。协议适用性及消费结果按对应 OPEN 场景承接。"
  - scenario: RXRSP-S-PCRDTYPE-BITS
    outcome: "信贷类型位的边界与当前值"
    status: planned
    reason: "端口位模式刻画可执行，计划走组合采样与候选关系比较。协议适用性及消费结果按对应 OPEN 场景承接。"
  - scenario: RXRSP-S-RESPERR-BITS
    outcome: "两位错误字段各位变化及与响应状态的区分"
    status: planned
    reason: "端口位模式刻画可执行，计划走组合采样与候选关系比较。协议适用性及消费结果按对应 OPEN 场景承接。"
  - scenario: RXRSP-S-TRACETAG-BIT
    outcome: "TraceTag 二值及其与 valid 的完整交叉"
    status: planned
    reason: "端口位模式刻画可执行，计划走组合采样与候选关系比较。协议适用性及消费结果按对应 OPEN 场景承接。"
  - scenario: RXRSP-S-PRODUCER-ENCODING
    outcome: "生产端许可编码、保留码及字段组合"
    status: gap
    reason: "CHI 接口负责人和 RSP 生产端需补独立条款、配置绑定和发射条件，并定位发射观察点。叶块五位穷举只能刻画表示；取得材料后在生产端验证许可及保留行为。"
  - scenario: RXRSP-S-PRODUCER-HISTORY
    outcome: "真实发射、保持、空闲及连续响应的采样关系"
    status: gap
    reason: "RSP 生产端和 slice 集成负责人需给出合法历史、保持窗口、空闲约束与实际采样点。取得合同后在集成层核对发射和采样。"
  - scenario: RXRSP-S-INFLIGHT-IDENTITY
    outcome: "完整身份分配、同低位别名许可及实际匹配"
    status: gap
    reason: "L2 接口及 MSHR 分配和匹配负责人需提供独立身份合同，说明同低位是否可并存并定位承接读点；按合同在分配及集成层观察匹配与释放。"
  - scenario: RXRSP-S-FIELD-CONSUMPTION
    outcome: "按 opcode 和前态判断六字段的有效及实际读取"
    status: gap
    reason: "CHI 协议和各字段消费者负责人需补有效性、读取条件、含义及位宽定义，并定位实际读点。义务在消费者层核对。"
  - scenario: RXRSP-S-CONSUMER-TERMINAL
    outcome: "实际接收、路由及正常、错误和信贷情形的终态"
    status: gap
    reason: "slice 集成、MSHR 与信贷消费者负责人需给合同并定位接收及完成观察点；在集成层按身份核对路由、适用终态与副作用。"
scenarios:
  - id: RXRSP-S-VALID-LEVEL
    requirement: RXRSP-VALID
    checkpoint: RXRSP-CP-VALID
    behavior_group: RXRSP-G-VALID
    stimulus: "外侧响应生产者角色在 H1 驱动 io_out_valid 为 0→1→0，字段固定为 A。在 H2/H3 固定 io_out_valid，分别驱动字段变化，覆盖首次稳定位置与相同输入重评估。"
    expected: "记录同组 io_in_valid 与八个数据出口。分别比对预存的 0/1 电平，检查仅 valid 变化时数据出口不变、仅字段变化时 valid 出口不变。"
    oracle: "驱动前的 H1/H2/H3 电平记录、实驱回读和稳定采样对账独立于 DUT 输出。0/1 透传候选来自设计检查点，证据止于叶块可见电平。"
    completion: "H1/H2/H3 每个稳定位置有完整九出口记录与本次电平比较，完成相邻对照与快照总账。发射及实际采样由 RXRSP-PRODUCER-VALID 承接。"
    status: active
  - id: RXRSP-S-TXNID-VIEW
    requirement: RXRSP-MSHR-PROJECTION
    checkpoint: RXRSP-CP-MSHR-PROJECTION
    behavior_group: RXRSP-G-VISIBLE-IDENTITY
    stimulus: "外侧响应生产者角色在 io_out_bits_txnID 驱动表中低字节边界与单比特模式，再固定低字节 0x5A 单独切换四个高位。valid 分别保持 0 和 1，其余字段固定为 A。"
    expected: "记录完整 12 位入口、8 位 io_in_mshrId 及同组出口。比较定向样本手定的低字节候选值；高位对照逐一比较九个出口的相等关系。"
    oracle: "预存输入、固定对照表和仅一位变化的配对关系由测试侧独立建立。预期视图是 inferred 候选；完整身份许可、路由和匹配精度仍待独立合同。"
    completion: "两种电平下逐项完成低字节及高位成对观察，按输入位置对账，保留完整入口 TxnID 与实际出口八位。匹配及释放由 RXRSP-IDENTITY-CONTRACT 承接。"
    status: active
  - id: RXRSP-S-OPCODE-WIDTH
    requirement: RXRSP-OPCODE-EXTENSION
    checkpoint: RXRSP-CP-OPCODE-EXTENSION
    behavior_group: RXRSP-G-OPCODE-FORMAT
    stimulus: "外侧响应生产者角色在 io_out_bits_opcode 依次驱动 0x00–0x1F 的位模式，valid 各保持 0、1。在非零字段背景下，另做 0x0F→0x10→0x1F→0x0F 的相邻稳定观察。"
    expected: "记录 io_in_respInfo_chiOpcode 完整七位，逐次分别记低五位比对与高两位为零的候选比对，用 0x10 区分零扩展与符号扩展。"
    oracle: "预先固定的数值样本与手写边界答案独立于实际读值；七位格式为 inferred 候选，编码许可和下游译码仍需独立来源。"
    completion: "每种电平下 32 个稳定样本及边界历史均记录完整出口与分段比较。合法发射由 RXRSP-PROTOCOL-LEGALITY 承接，七位消费者译码由 RXRSP-CONSUMER-COMPLETION 的实际路由对照承接。"
    status: active
  - id: RXRSP-S-SRCID-BITS
    requirement: RXRSP-SRCID
    checkpoint: RXRSP-CP-SRCID
    behavior_group: RXRSP-G-RESPONSE-FIELDS
    stimulus: "外侧响应生产者角色在 io_out_bits_srcID 驱动零、满值、各单比特和异值背景，保持 TxnID=0x9C3、DBID=0xA69。两种 valid 电平分别执行，另做顶部位变化后回到原值。"
    expected: "记录 11 位 io_in_respInfo_srcID；逐位对照预存本组 SrcID 的候选值。单字段配对复核同次其他出口保持，区分高位裁剪及串接。"
    oracle: "驱动前保留的 11 位输入、异值背景及独立回读用于定位变化来源。比较只检验候选接线，字段有效条件及消费者所需宽度保持 OPEN。"
    completion: "两种 valid 电平下的定向或枚举位置与成对历史逐项取得九出口快照并按输入账本核对，记录目标字段的实际值与候选比较及影响隔离。实际字段消费由 RXRSP-FIELD-SEMANTICS 承接。"
    status: active
  - id: RXRSP-S-DBID-BITS
    requirement: RXRSP-DBID
    checkpoint: RXRSP-CP-DBID
    behavior_group: RXRSP-G-RESPONSE-FIELDS
    stimulus: "外侧响应生产者角色在 io_out_bits_dbID 驱动零、满值、各单比特和异值背景，保持 TxnID=0x9C3、SrcID=0x415。两种 valid 电平分别执行，另做顶部位变化后回到原值。"
    expected: "记录 12 位 io_in_respInfo_dbID，与预存本组 DBID 的候选值比较；单字段配对检查其余出口保持，区分高位丢失和与 TxnID、SrcID 串接。"
    oracle: "驱动前保留的 12 位输入及异值 TxnID、SrcID，配对回读核查唯一变更。比较只检验候选接线，DBID 的协议语义保持 OPEN。"
    completion: "两种 valid 电平下的定向或枚举位置与成对历史逐项取得九出口快照并按输入账本核对，记录目标字段的实际值与候选比较及影响隔离。实际字段消费由 RXRSP-FIELD-SEMANTICS 承接。"
    status: active
  - id: RXRSP-S-RESP-BITS
    requirement: RXRSP-RESP
    checkpoint: RXRSP-CP-RESP
    behavior_group: RXRSP-G-RESPONSE-FIELDS
    stimulus: "外侧响应生产者角色在 io_out_bits_resp 施加 0–7，两种 valid 电平都执行；再使用 Resp=4、RespErr=1 和 Resp=1、RespErr=2 的区分性对照，增加每次只改其中一项的配对。"
    expected: "记录三位 io_in_respInfo_resp 且同时记录 io_in_respInfo_respErr，分别用原始独立字段记录比对候选值，并核对单字段变化的隔离。"
    oracle: "预存的三位 Resp、两位 RespErr 及配对变更独立于输出。对照检验位值关系；状态及错误的协议解释保持 OPEN。"
    completion: "两种 valid 电平下的定向或枚举位置与成对历史逐项取得九出口快照并按输入账本核对，记录目标字段的实际值与候选比较及影响隔离。实际字段消费由 RXRSP-FIELD-SEMANTICS 承接。"
    status: active
  - id: RXRSP-S-PCRDTYPE-BITS
    requirement: RXRSP-PCRDTYPE
    checkpoint: RXRSP-CP-PCRDTYPE
    behavior_group: RXRSP-G-RESPONSE-FIELDS
    stimulus: "外侧响应生产者角色在 io_out_bits_pCrdType 施加 0–15，两种 valid 电平都执行；固定其他字段，重复 7→8→15→7 并在 H3 观察更新。"
    expected: "记录四位 io_in_respInfo_pCrdType 并比对预存的候选值，观察最高位、回换及单字段隔离。"
    oracle: "预存的四位模式和相邻配对独立于输出。证据只及可见位值，信贷发放、更新或结清由消费者合同确定。"
    completion: "两种 valid 电平下的定向或枚举位置与成对历史逐项取得九出口快照并按输入账本核对，记录目标字段的实际值与候选比较及影响隔离。实际字段消费由 RXRSP-FIELD-SEMANTICS 承接。"
    status: active
  - id: RXRSP-S-RESPERR-BITS
    requirement: RXRSP-RESPERR
    checkpoint: RXRSP-CP-RESPERR
    behavior_group: RXRSP-G-RESPONSE-FIELDS
    stimulus: "外侧响应生产者角色在 io_out_bits_respErr 施加 0–3，两种 valid 电平都执行；以固定 Resp=4 的 1→2→1 和固定 RespErr 的 Resp 变化为配对。"
    expected: "记录两位 io_in_respInfo_respErr 及独立的三位 Resp 出口，比对预存两字段候选值与各自的配对变化。"
    oracle: "预存的两位及独立三位向量、单字段配对与实驱回读可核验。错误分类、触发条件和实际处理保持 OPEN。"
    completion: "两种 valid 电平下的定向或枚举位置与成对历史逐项取得九出口快照并按输入账本核对，记录目标字段的实际值与候选比较及影响隔离。实际字段消费由 RXRSP-FIELD-SEMANTICS 承接。"
    status: active
  - id: RXRSP-S-TRACETAG-BIT
    requirement: RXRSP-TRACETAG
    checkpoint: RXRSP-CP-TRACETAG
    behavior_group: RXRSP-G-RESPONSE-FIELDS
    stimulus: "外侧响应生产者角色在 io_out_bits_traceTag 与 io_out_valid 施加 00、01、11、10、00（顺序为 valid、TraceTag），其余字段固定为 A，每个稳定位置只有一个入口位变化。"
    expected: "同时记录 io_in_respInfo_traceTag 与 io_in_valid，逐项对照两路原始电平的候选值，区分反相、固定值及误接 valid。"
    oracle: "预先排定的二值交叉和输入侧回读独立于输出。比较仅及跟踪标志可见位，跟踪消费者的语义保持 OPEN。"
    completion: "两种 valid 电平下的定向或枚举位置与成对历史逐项取得九出口快照并按输入账本核对，记录目标字段的实际值与候选比较及影响隔离。实际字段消费由 RXRSP-FIELD-SEMANTICS 承接。"
    status: active
  - id: RXRSP-S-PRODUCER-ENCODING
    requirement: RXRSP-PROTOCOL-LEGALITY
    checkpoint: RXRSP-CP-PROTOCOL-LEGALITY
    behavior_group: RXRSP-G-PRODUCER-ADMISSION
    stimulus: "取得本配置 CHI RSP 合同后，由真实 RSP 生产端按已确认的发射前态送响应到 io_out_valid 及相关 io_out_bits_*。按条款划分可发、保留及条件不满足的编码组合，并只在合同许可的边界安排负对照。"
    expected: "按独立条款判定各类发射是否许可，用生产端发射记录与叶块入口快照逐项核对编码、字段组合与发射前态。"
    oracle: "适用于本配置的独立 CHI RSP 条款、配置绑定和生产端发射合同待提供。"
    completion: "在实际发射观察点及合同规定的采样相位对账许可类别、实发输入、保留码和适用的发射约束。"
    status: deferred
    reason: "CHI 接口负责人和 RSP 生产端需补独立条款、配置绑定和发射条件，并定位发射观察点。叶块五位穷举只能刻画表示；取得材料后在生产端验证许可及保留行为。"
  - id: RXRSP-S-PRODUCER-HISTORY
    requirement: RXRSP-PRODUCER-VALID
    checkpoint: RXRSP-CP-PRODUCER-VALID
    behavior_group: RXRSP-G-PRODUCER-ADMISSION
    stimulus: "取得同基线生产端及 slice 合同后，由真实生产端构造合同允许的发射、保持、空闲与连续不同响应，标注实际输入 valid 电平及可见字段。"
    expected: "在合同指定相位用独立发射记录对照实际 slice 采样与字段，将电平保持、不同消息和实际采样事件分别对账。"
    oracle: "同基线生产端发射和空闲规则及 slice 采样合同待提供。"
    completion: "按实际发射和对应的 slice 样本计账，核对保持窗口与空闲约束，并检查合同允许的连续响应是否在相应窗口被观察。"
    status: deferred
    reason: "RSP 生产端和 slice 集成负责人需给出合法历史、保持窗口、空闲约束与实际采样点。取得合同后在集成层核对发射和采样。"
  - id: RXRSP-S-INFLIGHT-IDENTITY
    requirement: RXRSP-IDENTITY-CONTRACT
    checkpoint: RXRSP-CP-IDENTITY-CONTRACT
    behavior_group: RXRSP-G-IDENTITY-OWNERSHIP
    stimulus: "取得 TxnID 分配规则后，从实际分配账本构造有已知归属的在途响应；按合同安排合法的同低位异高位对照，或在分配端检查该并存情形的限制。"
    expected: "以分配账本选定实际匹配目标，在同基线上对齐 12 位入口、八位视图、高位或等价上下文的读点及 slice/MSHR 的实际匹配。"
    oracle: "独立的 TxnID 分配、复用、MSHR 匹配精度与释放合同待提供。"
    completion: "在合同规定的相位逐身份核对匹配与释放，验证所需区分精度及高位或等价上下文的实际承接。"
    status: deferred
    reason: "L2 接口及 MSHR 分配和匹配负责人需提供独立身份合同，说明同低位是否可并存并定位承接读点；按合同在分配及集成层观察匹配与释放。"
  - id: RXRSP-S-FIELD-CONSUMPTION
    requirement: RXRSP-FIELD-SEMANTICS
    checkpoint: RXRSP-CP-FIELD-SEMANTICS
    behavior_group: RXRSP-G-CONSUMER-HANDOFF
    stimulus: "取得独立字段合同后，由生产端送满足有效条件的响应；对 SrcID、DBID、Resp、PCrdType、RespErr、TraceTag 分别安排合同允许的读取、无须读取或未定义对照。"
    expected: "以 opcode×字段有效表及消费者读字段合同逐项对照实际读取条件、相位和位精度。合同禁止的读行为作单独对照，未定义值留待其适用条款处理。"
    oracle: "适用 CHI 逐 opcode 的有效性表和同基线消费者读字段合同待提供。"
    completion: "在合同规定的读取相位对账六字段应读、禁止读取及未定义情形，保留实际读使能和读位证据。"
    status: deferred
    reason: "CHI 协议和各字段消费者负责人需补有效性、读取条件、含义及位宽定义，并定位实际读点。义务在消费者层核对。"
  - id: RXRSP-S-CONSUMER-TERMINAL
    requirement: RXRSP-CONSUMER-COMPLETION
    checkpoint: RXRSP-CP-CONSUMER-COMPLETION
    behavior_group: RXRSP-G-CONSUMER-HANDOFF
    stimulus: "依据消费者合同建立在途、路由及信贷前态。生产端送合法且可追踪身份的响应，按合同分别行使适用的正常、错误和信贷路径。"
    expected: "以独立合同和发射账本比对消费者对七位 opcode 的实际译码、路由、接收身份、适用副作用及终态，并按合同判定漏交、重复或错交。"
    oracle: "同基线 slice/MSHR 和信贷消费者的独立接收、路由、状态更新及完成合同待提供。"
    completion: "在合同规定相位及范围内从发射对账到真实消费与终态，核查适用的限时、信贷或生命周期义务及禁止的副作用。"
    status: deferred
    reason: "slice 集成、MSHR 与信贷消费者负责人需给合同并定位接收及完成观察点；在集成层按身份核对路由、适用终态与副作用。"
```

## 后续实现与验收

- 在 `env` 核对原生引脚方向、位宽、组合求值与同组采样，在 `transactions` 保存预登记输入和位置标识。候选比较参考与原生观测分开，`checker` 对完整快照、实际目标字段、成对隔离和完成账本分别检查，`tests` 绑定场景 ID 与实际节点。后续的 nodeid、原生构建、实际种子和运行结果按签名证据填写。
- 先用受控正确样本和代表性错误变体走同一比较路径。保留一位改错、截断或错切片、Opcode 符号扩展、字段串接、valid 门控或陈旧快照的区分性对照，同时验证缺样、重复和提前结清会被拒绝。错误变体用于检查判据和观测链，可对固定快照或替代比较关系施加，保留真实 DUT 读数。对照检出同源风险和比较路径缺陷，候选规则的协议依据仍须由独立合同提供。
- 在 coverage 或 tests 的后续一致性自检中双向核对 7 个行为族、14 个要求与检查点、场景和矩阵结果域，核对 active 场景有真实 collection、执行后结论可追到实际 run/nodeid，gap 具有责任人和关闭依据。覆盖仅根据实到且已取得有效观察的样本记账，同时记录是否完成比较。结构自检、命中和候选比较各有独立的证据边界。
- 沿用 `COVERAGE-POLICY.json`。原生 line **99%**、branch **99%**、toggle **90%**。正权重功能 group、point、cross 的默认目标均为 **100%**。缺口区分要求、用例、观察与有依据的不适用，保留现有验收范围、目标和关键交叉。
- 本阶段交付场景与矩阵规划。各矩阵项按 planned 或 gap 登记。后续执行应保留真实 FAIL 和原始证据。只有真实运行、适用的独立判据及完成义务证据才能支持相应硬件结论。OPEN 和必验缺口依各自责任与关闭条件追踪。


## 既有规格记录

以下保留入库前的规格、基线观察及独立依据。旧状态描述属于其原记录，当前本轮交付及未闭环范围以正文和来源清单为准。

### RXRSP — Verification spec

状态：草稿，尚未实现验证。

#### 范围与假设

TODO

#### 要求到验证项

| 设计要求 ID | 场景与合法前态 | 独立预期依据 | 观察与 checker | 用例/覆盖 |
|---|---|---|---|---|

#### 完成条件与缺口

TODO
#### 接入状态（2026-11-16）

`l2/rxrsp` 当前为显式失败骨架，尚未完成真实 DUT 环境、合法激励、独立 oracle、checker 或覆盖。源码和 RTL 的绑定见对应设计规格及 `ucv info`。

本 DUT 负责自身合同，父级负责跨接口协作。参数变体逐一记录实际选择与结果；先审查合同是否一致，再决定完整 testbench 的复用。未执行的构建、冒烟及功能回归保持未验证。

## Schema2 入库与复验

- 来源：Master `8801` / `task-000003` / `e8cc170725e34b58936dd721c3c4d5f1`，签名全量 `results/20261210T052522Z-1a6600af`。
- Master 项目语义：`INCOMPLETE`；功能覆盖 100.0% 仅适用于已登记计分范围。未确认要求和排除项保持原结论。
- [来源清单](../../../manifest/rxrsp.json) 保存收据哈希、逐节点结果和迁移关系。测试入口为当前 suite 的 `ucv run --dut`，历史单项目入口仅用于说明原运行。
