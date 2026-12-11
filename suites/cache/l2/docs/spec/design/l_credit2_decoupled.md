
# l_credit2_decoupled 设计规格

## DUT 与当前实例

本轮工作项为 `dut:l2/l_credit2_decoupled`，模块 ID 为 `M-ba5f0b952b70`。当前派工基线为 **public-292ba8ef6 / DefaultConfig**，XiangShan commit 为 `292ba8ef6aa8095595a480d08030cbfbd1947259`。交付闭包的 RTL top 为 `LCredit2Decoupled`，登记的 Python 导出名为 `LCredit2DecoupledDut`。根 `workspace.json` 在此基线登记的 RX SNP 实例为 `XSTop.core_with_l2.l2top.inner_l2cache.linkMonitor.LCredit2Decoupled_rxsnp`，直接父级为 `LinkMonitor`，实例绑定位置为生成父模块第 404 行，声明位置为 `XSCache/src/main/scala/xscache/chi/LinkLayer.scala:131`。所供闭包从子模块 top 开始，父级连接和端点行为仍待集成证据确认。见 `inputs/context/assignment.md:6-10`、`inputs/context/baseline.json`、根 `workspace.json:20-34` 和 `ucv.json:2-5`。

| 当前实例参数 | 取值与证据 |
| --- | --- |
| FIFO 与存储 | 4 槽 × 115 位，读写指针各 2 位，充满标志 1 位，占用计数 3 位。RAM 上升沿条件写、组合读，无复位清零端口。见 `Queue4_CHISNP.sv:83-107,134-173`、`ram_4x115.sv:60-75,90`。 |
| 本地 credit | 单位为一笔 flit 对应的一份槽位额度。两个 3 位计数分别记录已发未用额度 I 和池额度 P，复位后 I = 0、P = 4、FIFO 占用 Q = 0，登记的发放位为 0。见 `LCredit2Decoupled.sv:72-100`、`Queue4_CHISNP.sv:94-99`。 |
| 链路与数据端口 | 2 位链路编码，RTL 的发放门控编码为 2。115 位入口 flit，5 位 opcode，输出 14 个字段合计 115 位。固定生成的顶层共 23 个端口，6 个输入、17 个输出。见 `LCredit2Decoupled.sv:46-80,126-165` 和接收设计文档附录 A。 |

既有草稿的 `public-e716c7658` 实例样本和派工记录中的旧 Excel PASS 属历史上下文。RTL2Spec 的 `Generic` 是文档工具配置标签，其 RTL/source 内容摘要独立于工程 commit。当前实例参数由登记绑定与本次受控 RTL 闭包共同定位。

## 输入与工程入口

输入模式为 `provided`。工具盘点、直接文件 SHA-256 与接收清单相互核对，闭包层次为 `LCredit2Decoupled.queue: Queue4_CHISNP` → `ram_ext: ram_4x115`。三文件共 434 个物理行。物理行数是输入规模，原生覆盖分母取实际构建采集的计数。完整路径及指纹见 `ut_project/results/input_inventory.json`。

| 闭包文件 | SHA-256 |
| --- | --- |
| `inputs/rtl/LCredit2Decoupled.sv` | `7e834e845a34b9f681738a2f35890edd58b047e05818a23fc2ada52116add874` |
| `inputs/rtl/Queue4_CHISNP.sv` | `26daae5041d469c3deec7f763d8d209220d852fb30c82f9a40624fde3dbba286` |
| `inputs/rtl/ram_4x115.sv` | `4fce6053a818558839ecbd5a38464f4f1ac20189264e5b40503b7697fa32a3e2` |

`ucagent-ut.yaml` 登记上述主源和两份依赖，顶层固定为 `LCredit2Decoupled`，无附加 include 目录和外部宏定义，`timing: false`。本次 UT 的 schema2 入口为 `ut_project/workspace.json`，对应 bench 为工程根，登记唯一根 fixture 路径 `conftest.py`、环境入口 `env/__init__.py`、pytest 选择入口 `tests/` 和原生包目录 `dut/`。fixture 与环境的实现由各自后续阶段完成。外层仓库的 schema2 绑定和历史 `testbenches/` 路径保留作身份和接入上下文。

`INPUT-PROVENANCE.json` 将接收材料绑定到 RTL2Spec 任务 `task-000058`。两份接收 Markdown 和 `semantic_review.json` 的字节摘要与 `inputs/rtl2spec/validation.json` 相符，验收签名字段与来源清单一致。此验收涵盖文档结构、端口映射与源码复核，仿真、形式化和语义证明记录为 `Unrun`。源码给出的时序、位片和条件是实现观察，源码推导的行为按 `inferred` 理解。只有启动时接收且未变化的独立协议或接口材料可以支持 `confirmed`。当前资料未提供足以确认这些协议规则的独立条款，受影响义务保持 `open`。

## Stage 28 稳态 RUN 增量来源

Master 恢复记录 `26a0701fae5242148cacbd63121fc9e9` 的 operator reply 批准在
`public-292ba8ef6 / DefaultConfig` 上新增一个 RXSNP 叶块 API 节点。增量材料的原路径和
复核 SHA-256 如下。

| 材料 | SHA-256 |
| --- | --- |
| `operator_inputs/chi-eb-rxsnp-contract-evidence.md` | `503b01b5c1c155366c7d9577fae6cd9c3002e721349e2feefc82c07a4cbae6ee` |
| `operator_inputs/rxsnp-steady-run-approval.md` | `1ee946104ddbe8a4d0fc28290df788c8804cc0f830af96c5f50c1f6b972b83a9` |

协议依据为 Arm *AMBA 5 CHI Architecture Specification*，Arm IHI 0050E.b (ID081621)，
操作者核对的 PDF SHA-256 为
`02c120e91b28b93d115341ed63c3a3fd83b5e4fb30e6ceb8f0f2df7a2b1431a2`。
批准范围为 §2.5.7、§2.5.8、§2.9.1、表 13-8、表 13-15 和 §14.2.1 中适用于本笔的
非转发 `SnpShared` 编码、两项转发 ID 置零、协商后的 SNP 字段及原先已观察到的链路额度。
`SrcID=2` 来自固定单核基线的发送端绑定。RUN 编码 2 对照同基线
`operator_inputs/LinkMonitor.sv` 第 224–248、404–428 行的状态与叶块连接。
队列采样与首次呈现相位仍是叶块候选规则。

当前 `UTProject inspect` 只登记两份启动 RTL2Spec 文档和三份 RTL。以上两份增量材料
记录为经操作者批准、供本节点使用的证据，结构化需求的 `basis` 沿用当前账本，
待操作者通过受管输入重新接入后再确认。父级排空、FLITPEND、STOP、端到端 snoop 响应、
容量、复位验收及其余 OPEN 由原要求继续承接。

## 本地责任、对端责任与观察边界

DUT 管理本地 credit 池和已发未用额度，接收具备本地额度的入口 flit，经 FIFO 保存顺序，在有效非零队首与下游握手时交付。有效零 opcode 队首在本地消费。对外给出登记的发放位和当前额度结清指示。父级 `LinkMonitor` 负责连接链路控制、复位及两侧端点。发送端负责根据实际收到且仍有效的 credit 发出正确编码的 flit，下游负责驱动 ready 并消费握手条目，链路控制负责状态转换及如何使用结清指示。跨端点同步、旧额度作废、回收协调和系统进展由父级与对端合同承接。

| 本地行为或主要风险 | 实现观察及验证边界 |
| --- | --- |
| 发放与入口资格 | 入口由上游驱动 `io_in_flitv`、`io_in_flit[114:0]`，顶层无入口 ready。DUT 以沿前 I 非零判断入口接受请求。发放决策看沿前 P、Q 和实时链路编码，经上升沿登记到 `io_in_lcrdv`。满首次释放沿与其后可发放沿有相位差。发放与接受同沿时余额净变化为零。沿前无余额时新发放不能使本沿入口通过。禁发状态仍可能接受先前额度。生产合法状态、采样窗口及字段组合由 OPEN-SPEC-01 和 OPEN-ENV-01 确定。仅凭位宽可驱动的编码或无额度发送属于端口探针，其生产可达性需另行证明。 |
| FIFO 与并发 | 顶层入口接受请求与 RAM 实际写使能是两个事件。FIFO 局部的满时移除放行路径、顶层满时接受可达性、空队列首写的沿后可见性、未满并发和读写指针回绕都是检查风险。内部余额、占用、请求和实际写读均未作为顶层端口导出。可用内部绑定或有区分性的时序后果检验，但内部状态只能作观察或诊断，expected 须来自独立依据。 |
| 输出、零项与结清 | 非零队首以 `io_out_valid && io_out_ready` 的上升沿定义交付，反压时看 valid 和字段保持。有效零队首由内部移除，外部 valid 被屏蔽，空队列的残留零值无消费含义。输出字段仅在有效时具事务语义。逐字段检查尤其关注 opcode、地址和 MPAM。结清位 `io_reclaimLCredit` 只反映 I 是否为零，FIFO 此时可能仍有待交付条目。该位的用法及零 opcode 的协议语义均待独立确认。 |
| 复位与完成性 | 高有效异步复位断言清本地额度、发放位和 FIFO 指针历史，RAM 数据可残留。复位边界须验证取消后的有效屏蔽和后续新条目身份。复位释放相位、对端旧 credit 作废和下游 ready 等待上界须有集成合同。持续反压时仅凭叶块接口无法证明端到端最终交付。 |

## 顶层接口与字段承载

下表的方向均相对于 `LCredit2Decoupled`。6 个输入和 17 个输出逐项对照真实声明、接收文档附录 A 和 `inputs/rtl2spec/evidence/ports.csv`。当前仅核对生成 RTL 的顶层观察面。后续工具绑定阶段需核验实际 Python 导出的名称与宽度。

| 精确端口 | 方向/位宽 | 生产者、消费者及采样关系 |
| --- | --- | --- |
| `clock` | 输入/1 | 本地时钟的上升沿采样入口、发放决定、RAM 写入及队首移除。父级时钟和跨域关系见 LC2D-RESET-COORDINATION。 |
| `reset` | 输入/1 | 复位控制驱动，高电平有效。上升沿异步清理两级模块的逻辑状态，释放条件由父级确认。 |
| `io_in_flitv` | 输入/1 | 上游发送资格和入口取样见 LC2D-ACCEPT、LC2D-SOURCE-CREDIT。 |
| `io_in_flit[114:0]` | 输入/115 | 上游提供沿前稳定的 flit，入口接受且实际写入时捕获对应字段。 |
| `io_in_lcrdv` | 输出/1 | 发送端观察的登记发放位。上升沿后更新，无返回 ready 或确认，连续若干高周期在本地分别记录。实际上游采样窗口待确认。 |
| `io_out_ready` | 输入/1 | 下游驱动。对非零有效队首决定本沿是否移除并交付。 |
| `io_out_valid` | 输出/1 | 仅有效非零队首为高。在沿前与 ready 同高确定本沿向下游交付。 |
| `io_state_state[1:0]` | 输入/2 | 链路控制驱动。当前实现只在等于 2 时比较可用容量并允许发放，生产编码和转换见 LC2D-LINK-STATE。 |
| `io_reclaimLCredit` | 输出/1 | 组合指示当前 I = 0，无握手。父级使用条件见 LC2D-PARENT-RECLAIM。 |

下表的每个字段均为独立输出。顶层从入口切片到 FIFO，`Queue4_CHISNP` 重新打包到 115 位 RAM 并从相应位片解包。表格同时给出两套索引，防止把 RAM 打包顺序作为入口 flit 的位序。

| 顶层输出 | 位宽 | 入口 `io_in_flit` 位片 | RAM 位片 |
| --- | ---: | --- | --- |
| `io_out_bits_qos` | 4 | `[3:0]` | `[114:111]` |
| `io_out_bits_srcID` | 11 | `[14:4]` | `[110:100]` |
| `io_out_bits_txnID` | 12 | `[26:15]` | `[99:88]` |
| `io_out_bits_fwdNID` | 11 | `[37:27]` | `[87:77]` |
| `io_out_bits_fwdTxnID` | 12 | `[49:38]` | `[76:65]` |
| `io_out_bits_opcode` | 5 | `[54:50]` | `[64:60]` |
| `io_out_bits_addr` | 45 | `[99:55]` | `[59:15]` |
| `io_out_bits_ns` | 1 | `[100]` | `[14]` |
| `io_out_bits_doNotGoToSD` | 1 | `[101]` | `[13]` |
| `io_out_bits_retToSrc` | 1 | `[102]` | `[12]` |
| `io_out_bits_traceTag` | 1 | `[103]` | `[11]` |
| `io_out_bits_mpam_perfMonGroup` | 1 | `[114]` | `[10]` |
| `io_out_bits_mpam_partID` | 9 | `[113:105]` | `[9:1]` |
| `io_out_bits_mpam_mpamNS` | 1 | `[104]` | `[0]` |

本闭包的位片在两侧各覆盖全部 115 位，无重叠或遗漏。有效非零队首可以逐字段比较全宽，并在等待时比较稳定性。重点保留地址最高位、opcode 的 5 位及 MPAM 三字段的独立取值。字段实际协议宽度、地址单位或对齐、opcode 和字段组合合法性、父级打包及消费者重组，仍需 LC2D-FLIT-SEMANTICS 的独立依据。零 opcode 队首会屏蔽外部 valid，故该项完整数据只能靠内部观察，不能通过无效的外部字段获得交付证据。源码定位为 `inputs/rtl/LCredit2Decoupled.sv:46-80,126-165`、`inputs/rtl/Queue4_CHISNP.sv:134-173`、`inputs/rtl/ram_4x115.sv:60-75,90`。

## 合法前态与观察边界

叶块候选行为的公共前提是复位已经传播并正确建立本地区间，非复位采样沿控制值已知，入口有效时 payload 在采样窗口已知且稳定。仅通过公开端口驱动，从可见的先前登记发放建立该区间的发送账本，每笔正常入口发送消耗一份已获得且未用额度。等待、多个相邻发放周期和已获得额度后的入口流量可构造叶块前态。比如在本地允许发放的编码下，可从复位空队列建立四份额度，在下游保持反压时逐笔送入本地非零分类的 flit 得到满队列。该构造依赖本地候选规则，生产端实际会发何种 flit、在哪个相位取到额度，仍待接口确认。

I = 0 时入口 valid、包括首个可发放沿的 valid，是独立的无额度端口探针。编码 0、1、3 的发放门控以及编码切换可作为 2 位端口探针。编码 2 的门控作用同样只具本地实现依据。零与任意非零 opcode、任意 115 位组合、禁发后消费旧额度及具体链路转换，均不能仅凭叶块能产生相应轨迹判定为生产合法。凡直接预置指针或额度、强制满时写请求的实验，需按内部压力或支撑模块边界检查处置。预置历史不能作为顶层复位可达见证。

在每个非复位上升沿分别取沿前输入、已有额度、占用及队首事件，待状态更新和组合通路稳定后取沿后发放、结清及新队首。公开输出 `io_in_lcrdv` 直接观察登记结果，`io_out_valid && io_out_ready` 直接观察对外接受，`io_reclaimLCredit` 只暴露 I 的零检测。沿前 `lcreditOut`、`accept`、两个余额、FIFO 占用、指针、内部队首和 `queue.do_enq`、`queue.do_deq` 均未在真实顶层导出。观察实际 RAM 写入可在绑定阶段核对 `queue.ram_ext.W0_en` 与采样沿。公开后果可用有身份差异的输入和后续有序交付检查可见写入结果。空队列无消费和零项静默消费可能给出同样的外部无效电平。仅当后续队首推进等后果足以区分时才能做间接判断，其余内部义务保留到可绑定层级。内部观察用于核对事件或诊断，参考历史与预期需要独立构造。

I、P、Q 分别以一份额度或一个槽位为单位。由复位 (I, P, Q) = (0, 4, 0) 可逐沿推导候选容量关系 I + P = 4 且 0 ≤ Q ≤ P ≤ 4。仅发放时 P > Q 给出余量。仅接受时 P 增一而 Q 最多增一。发放、接受同沿时 P 不变，沿前 P > Q 仍给出一个可写槽。只移除不会增加 Q。因此 I > 0 时 Q < 4，FIFO 就绪可由未满推出，接受与实际写入有同沿关系。满时 Q = P = 4 且 I = 0，首次释放沿既不接受也不发放。释放只影响沿后状态，后续沿才能按降低后的 Q 发放。这一推导仍需明确复位及已知控制约束下的顶层性质证明和空、满释放、未满并发、回绕可达见证，见 LC2D-CAPACITY 与 OPEN-REACH-01。

## 接收文档追溯

| 接收行为及条款 | 本规格稳定 ID | 相关开放项 |
| --- | --- | --- |
| `P-CREDIT`，接收设计文档第 117–133 行 | LC2D-CREDIT、LC2D-CAPACITY、LC2D-LINK-STATE、LC2D-SOURCE-CREDIT | OPEN-SPEC-01、OPEN-ENV-01、OPEN-REACH-01、OPEN-CHECKER-01 |
| `P-ACCEPT`，第 135–151 行 | LC2D-ACCEPT、LC2D-SOURCE-CREDIT、LC2D-CAPACITY | OPEN-SPEC-01、OPEN-ENV-01、OPEN-REACH-01、OPEN-CHECKER-01 |
| `P-FIFO`，第 153–169 行 | LC2D-FIFO、LC2D-CAPACITY | OPEN-REACH-01、OPEN-CHECKER-01 |
| `P-DELIVERY`，第 171–187 行 | LC2D-DELIVERY、LC2D-FLIT-SEMANTICS、LC2D-SINK-PROGRESS | OPEN-SPEC-01、OPEN-ENV-01 |
| `P-ZERO`，第 189–205 行 | LC2D-ZERO、LC2D-FLIT-SEMANTICS | OPEN-SPEC-01 |
| `P-RECLAIM`，第 207–223 行 | LC2D-RECLAIM、LC2D-PARENT-RECLAIM | OPEN-SPEC-01、OPEN-ENV-01 |
| `P-RESET`，第 225–241 行 | LC2D-RESET、LC2D-RESET-COORDINATION | OPEN-ENV-01、OPEN-CHECKER-01 |

接收设计文档路径为 `inputs/rtl2spec/LCredit2Decoupled_design_document_zh.md`。以上关系继承其 P-* 语义线索。OPEN-VERIFY-01 贯穿全部 P-*，对应独立判据、实际执行和证明工件的缺口。OPEN-CHECKER-01 保留原质量报告的诊断及结构化复核限制，源码逐项定位仍可支持候选行为。CK/COV/CASE 是后续设计的来源线索，当前没有实跑记录。

## OPEN 项与关闭条件

沿用接收设计文档的开放项及质量复核诊断。以下五项保持 **OPEN**。

| ID | 缺口及影响 | 承接与关闭证据 |
| --- | --- | --- |
| `OPEN-SPEC-01` | 独立协议依据缺失，影响链路状态合法编码及切换、上游 credit 取样与使用、opcode 和字段定义、回收时机。 | 设计/接口负责人提供适用修订版和父级接口合同的本地材料，在重新启动的工作流中纳入受控输入，核对取样窗口、合法域和独立 expected。 |
| `OPEN-ENV-01` | 父级时钟及跨域处理、复位释放、两侧端点作废旧 credit、下游 ready 等待界限缺少证据。 | `LinkMonitor` 与两侧端点负责人提供当前基线的连接、同步、复位和余额管理合同，确认适用的公平性或等待界限，并复核集成交互。 |
| `OPEN-VERIFY-01` | 当前独立 oracle 及实际构建、冒烟、功能、覆盖、断言和形式化工件缺失。 | 后续验证阶段按已确认依据实现独立判据和正反对照，分别保留本基线的构建、实跑、覆盖及适用的断言/证明记录。 |
| `OPEN-REACH-01` | I + P = 4、Q ≤ P、入口接受与实际入队同沿、满时入口接受不可达，均是复位可达前态下的跨周期推导。 | 由 CK-CAPACITY 组织顶层归纳证明，绑定 CK-GRANT、CK-ACCEPT、CK-FIFO 的发放、请求、实际写入及移除，以明确的复位和已知控制值约束证明不变量。保留接收文档 COV-FIFO 所列空、满释放、未满并发和回绕可达见证。 |
| `OPEN-CHECKER-01` | RTL2Spec 的 `SPEC_ARTIFACT_INVALID` 诊断涉及声明驱动、完整复位事件及 FIFO `io_enq_ready` 的结构化赋值定位。 | 在同一配置取得独立 SV AST 或等价绑定证据，核对顶层第 77、79–98 行和 FIFO/RAM 对应 source map 的层级、事件、分支及驱动，并关联原行为记录。 |

## 覆盖目标与退出约定

按 `COVERAGE-POLICY.json`（`ucagent-default-coverage-v1`），本基线原生目标为 **line ≥ 99%、branch ≥ 99%、toggle ≥ 90%**。uc-toffee 每个正权重 **group、point、cross** 的默认目标均为 **100%**，仅验证合同明确另定某项时适用该项的目标。必验场景和缺口审阅义务保持有效。后续需分别核对实际到达、实际比较、独立 oracle 和事务完成，覆盖缺口要有补测、观察限制、责任交接或不适用的具体依据。

工作流可按合同交付如实披露缺口、实际结果与归因的验证报告。硬件验收要求当前基线的真实构建和执行证据、适用必验要求的独立依据、逐项比较及完成义务、覆盖门槛和失败处置。报告中保留实际 `FAIL`、`ERROR`、`XFAIL`、`XPASS` 和 `SKIP`。合法输入下的设计失败保留原始 FAIL，设施 ERROR 修复后复验。已执行但依据不足可记 `UNCERTAIN`，真实 FAIL/ERROR 优先，UNCERTAIN 不计为通过。OPEN、未运行、不可观察和必验覆盖未闭合的范围保留其原因及关闭条件，硬件结论保持 `INCOMPLETE` 或按实际更严重结果记录。

当前已核对输入、叶块行为及顶层观察。构建、冒烟、功能执行、覆盖和证明均待相应阶段。本规格用下方稳定 ID 维护行为分组、需求与检查点。可执行场景由后续阶段沿用这些 ID。

## 行为族与责任对账

下方七个行为族按实际事务影响分组。从接收文档的职责、事务模型与 P-* 条款追到本地要求，再从发放寄存位、接受及 RAM 写入、读位置、非零握手、零选择、结清位与复位状态反查其归属。十四个稳定要求均有归属。容量与同沿写入横跨发放、接受及 FIFO，零项释放影响未来发放，状态生产与读取结清跨越叶块和父级。

资料中的逐 flit 响应、请求配对与响应缓冲属于接口不适用项。该切点的完成事件是实际交付、本地消费或复位撤销。发放通知与本地结清是独立控制观察。未交付的来源按责任留项：生产状态、发送采样、字段语义与回收规则见 OPEN-SPEC-01，父级连接、复位同步、旧额度和下游进展见 OPEN-ENV-01，容量证明见 OPEN-REACH-01，独立判据和执行工件见 OPEN-VERIFY-01，结构化定位见 OPEN-CHECKER-01。附录表、质量复核和 RTL 均用于追溯或描述实现观察。

## 检查点的观察与结账规则

在同一个上升沿的沿前快照中同时记录入口、目标和内部事件，沿后稳定快照只记录新状态和登记输出。重新绑定生成包、配置或基线时逐项复查字段名称与宽度，缺失或缩窄要保留影响和承接，不能补零。内部余额、FIFO 队首及写读使能是实际观察，由原生可见性决定能否绑定。用可区分的后续身份作为间接证据时，须同时给出其能够区分的错误行为及剩余盲区。

参考身份由预定事务及复位区间建立。测试用已观察的发放来准入进一步刺激时，发放本身仍须与候选账本单独比较。逐笔比较后分别记录外部交付、内部消费或复位撤销，未终结与意外事件单独记账。测试给定的恢复窗口仅约束该轨迹。当前全部检查点为方案，独立条款和观察边界按五个 OPEN 条目处置。

## 来源与检查方案复核

逐行追溯使用盘点中的两份非空接收文件，覆盖 463 个非空物理行。七个 P-*、接口附录的 23 项端口和属性及场景计划均对照叶块、FIFO、RAM 与父级责任。对复合条款，复核了请求与实际写入、占用变化与发放相位、完成与源端额度使用、复位的本地和端点终态。逐行代表检查点及各条款的补充义务见 来源逐行映射 (归档路径：`../verification/l_credit2_decoupled-line-map.md`)。

复核后将容量归纳的主检查点定位为 CK-CAPACITY，保留请求与实际写入的分离观察和空满、并发、回绕的可达见证。明确仅后续采样沿可受先前移除影响，并为主动排空的测试窗口记账。待确认项为生产状态和发送许可、字段和零语义、父级回收和复位、下游等待界限、独立 oracle 及源码绑定。证据与关闭条件沿用五个 OPEN 条目。

## 结构化设计需求

`inferred` 表示有当前闭包支持的候选行为或推导。各项的源位置是主要实现定位，补充证据见上文端口、事件及接收文档追溯。对端及父级的 `open` 条目引用的是缺口位置，签核需在接收独立合同后重启并纳入受控输入。当前没有 `confirmed` 行为要求。

```yaml
kind: design
dut: l_credit2_decoupled
behavior_groups:
  - id: G-CREDIT
    behavior: 比较沿前预算和链路编码，逐周期登记发放并按接受事件更新额度
    source: inputs/rtl2spec/LCredit2Decoupled_design_document_zh.md#P-CREDIT
    responsibility: 叶块负责登记发放和本地预算。LinkMonitor 及链路控制承接状态生产与切换，发送端承接发放取样和计账。叶块行为为 inferred，生产范围为 open。
    requirements: [LC2D-CREDIT, LC2D-CAPACITY, LC2D-LINK-STATE, LC2D-SOURCE-CREDIT]
  - id: G-ACCEPT
    behavior: 以先前额度约束入口接受、提出写请求并核对实际捕获
    source: inputs/rtl2spec/LCredit2Decoupled_design_document_zh.md#P-ACCEPT
    responsibility: 叶块负责使用沿前额度判定请求及与 FIFO 写入交接。发送端负责合法取样、使用与编码，不以无额度或未知编码探针替代生产历史。
    requirements: [LC2D-ACCEPT, LC2D-SOURCE-CREDIT, LC2D-FLIT-SEMANTICS, LC2D-CAPACITY]
  - id: G-FIFO
    behavior: 有效条目按顺序存取，在空满、并发和回绕时保持身份及容量
    source: inputs/rtl2spec/LCredit2Decoupled_design_document_zh.md#P-FIFO
    responsibility: 叶块及其 Queue4_CHISNP 与 RAM 子层负责实际存取。FIFO 局部满且放行与顶层满时可达性分别处理，跨周期证明归 OPEN-REACH-01。
    requirements: [LC2D-FIFO, LC2D-CAPACITY]
  - id: G-DELIVERY
    behavior: 非零有效队首反压保持并在真正目标握手沿交付十四字段
    source: inputs/rtl2spec/LCredit2Decoupled_design_document_zh.md#P-DELIVERY
    responsibility: 叶块负责呈现、保持和消费。下游负责 ready、字段解释与接收，父级承接进展界限。叶块无逐 flit 响应路径，发放及结清独立于事务回执。
    requirements: [LC2D-DELIVERY, LC2D-FLIT-SEMANTICS, LC2D-SINK-PROGRESS]
  - id: G-ZERO
    behavior: 有效零队首不越过前项，按队列顺序内部移除并屏蔽外部交付
    source: inputs/rtl2spec/LCredit2Decoupled_design_document_zh.md#P-ZERO
    responsibility: 叶块负责有效性筛选、内部消费和释放槽位。协议及生产端承接零编码语义和使用条件。
    requirements: [LC2D-ZERO, LC2D-FLIT-SEMANTICS, LC2D-FIFO, LC2D-CREDIT]
  - id: G-RECLAIM
    behavior: 对外指示未用额度是否归零，并与 FIFO 排空区分
    source: inputs/rtl2spec/LCredit2Decoupled_design_document_zh.md#P-RECLAIM
    responsibility: 叶块负责结清电平。LinkMonitor 承接该信号的取样、回收及链路切换决策。
    requirements: [LC2D-RECLAIM, LC2D-PARENT-RECLAIM, LC2D-LINK-STATE]
  - id: G-RESET
    behavior: 异步断言撤销本地旧历史，释放后从新额度重新建立交易
    source: inputs/rtl2spec/LCredit2Decoupled_design_document_zh.md#P-RESET
    responsibility: 叶块负责本地额度与有效性的断言和恢复。父级及两侧端点承接释放、时钟或同步、旧额度作废和跨端点终态。
    requirements: [LC2D-RESET, LC2D-RESET-COORDINATION]
requirements:
  - id: LC2D-CREDIT
    statement: 沿前链路编码为 2 且 P > Q 时决定发放一份额度。仅发放时 I 加一、P 减一，仅接受时 I 减一、P 加一，同沿发放并接受或两者皆无时余额保持。P = Q 时禁止新发放，沿内释放不能提前计入，链路编码变化不能异步改写已登记的输出或单独撤销已发额度。发放口无 ready 和确认，连续为高的每个登记周期各代表一份本地额度。
    precondition: 复位已建立本地区间，控制值与沿前余额、占用已知。生产编码及转换另见 LC2D-LINK-STATE。
    observation: 比较沿前编码、余额与占用所对应的沿后 io_in_lcrdv，区分连续高周期与上升沿计数、首次释放沿与下一沿、以及编码改变后登记前后。余额更新用内部观察或可区分的后续额度行为核对。
    timing: 非复位上升沿捕获决定并记账，登记电平从沿后稳定至下一次上升沿更新或异步复位断言。
    source: inputs/rtl/LCredit2Decoupled.sv#L72-L100
    basis: inferred
    next_action: 取得独立发放和采样合同，后续核对登记相位、P = Q 与同沿发放和接受，保留有效周期与实际源端采样的边界。
  - id: LC2D-ACCEPT
    statement: 入口 valid 与沿前 I > 0 同时满足时接受一笔并发出 FIFO 写请求，消耗一份先前额度。链路编码及下游 ready 无直接接受门控。沿前无额度时，即使本沿会登记发放也不得接受、入队或建立待重试项。两个相邻非复位沿满足资格时可分别接受一笔，入口无独立握手或逐笔确认。
    precondition: 同一复位区间内已取得可用额度，入口 valid 与已知 flit 满足采样窗口。沿前 I = 0 的 valid 仅用于端口探针。
    observation: 分别观察沿前 accept、queue.io_enq_valid 及 queue.do_enq 或 RAM W0_en，写入结果可用随后交付的唯一入口身份部分核对。无入口 ready 或接受回执。
    timing: 资格使用非复位上升沿前值，RAM 只在实际写使能为高的该沿写入；可达前态下两事件同沿的推导见 LC2D-CAPACITY。
    source: inputs/rtl/LCredit2Decoupled.sv#L72-L100
    basis: inferred
    next_action: 由发送端合同确认取样和禁止超额发送的规则，在本基线同时复核入口资格、实际写使能及无额度探针的无副作用。
  - id: LC2D-FIFO
    statement: 实际写入的条目按顺序成为队首。每次移除只消费一个沿前队首。空时禁止读指针推进和同沿直通；非空未满同时写入和移除时读写位置各推进一槽，沿后占用保持且保序；满且未移除时 local FIFO 禁止写入。FIFO 局部满时有移除就绪放行写请求的路径，顶层满首次释放与后续可接受沿遵循 LC2D-CAPACITY。
    precondition: 完成复位，使用已有额度送入可区分条目，按队首分支提供移除就绪。满队列由实际入队历史构造。
    observation: 在可绑定层级核对实际写、实际移除、读写指针及占用，比较沿后 Q 与写入及移除数量。公开端口可比较首写的沿后可见性以及有区分数据的 FIFO 顺序、并发和回绕后身份。
    timing: 在非复位上升沿写入和移除沿前队首，沿后组合读更新。空队列首写最早在下一上升沿被消费。
    source: inputs/rtl/Queue4_CHISNP.sv#L83-L173
    basis: inferred
    next_action: 由验证层核对 RAM 写读和不同身份的保序结果，以复位可达事件覆盖空满、未满并发和回绕，同时保留独立 FIFO 依据和层级绑定缺口。
  - id: LC2D-CAPACITY
    statement: 从复位起的候选安全性质为 I + P = 4 且 0 ≤ Q ≤ P ≤ 4，故 I + Q ≤ 4。接受时应同沿实际写入，不得只扣额度而丢条目。若达到 Q = 4，则 I = 0，禁止该沿接受；满首次释放也不能在释放沿登记新发放。
    precondition: 复位传播后 I = 0、P = 4、Q = 0，非复位采样沿控制已知，前态来自真实端口历史。
    observation: 分别核对沿前 I、P、Q 和接受、写入、移除事件及沿后余额和占用。配合可达见证区分满首次释放、下一次发放及未满同沿写读。公开结清和交付只提供局部后果。
    timing: 每个非复位沿做归纳步，异步复位传播后重立起点。
    source: inputs/rtl/LCredit2Decoupled.sv#L74-L100
    basis: inferred
    next_action: 依 OPEN-REACH-01 在当前顶层绑定容量与事件性质，显式核对复位和已知控制约束，保留空、满释放、未满并发和回绕见证。有限轨迹无法关闭所有可达性的证明缺口。
  - id: LC2D-DELIVERY
    statement: 有效非零队首必须呈现 valid 和同一笔的十四字段，共 115 位。反压期间禁止移除、切换队首或改变有效字段，允许在可用槽写入后项。实际握手仅移除并交付当前队首一次，无丢失、重复或越过前项。链路编码不门控交付，切点无逐 flit 响应、响应配对或额外完成事件。
    precondition: 非复位、队首有效且本地 opcode 分类为非零。合法 opcode 和字段组合待 LC2D-FLIT-SEMANTICS 确认。
    observation: 沿前观察 io_out_valid、io_out_ready 和全部字段。用独立历史中的不同条目逐字段比较，核对地址最高位、opcode 与 MPAM，比较反压期间后项写入前后和恢复握手时的同一身份。无效时字段无交付语义。
    timing: 组合呈现当前沿前队首，仅在 valid 与 ready 同高的非复位上升沿完成下游接受。持续反压的进展义务见 LC2D-SINK-PROGRESS。
    source: inputs/rtl/LCredit2Decoupled.sv#L126-L165
    basis: inferred
    next_action: 取得独立字段与接收合同，后续以完整字段比较、反压和有序完成检验 DUT，并核验 Python 绑定的有效位宽。
  - id: LC2D-ZERO
    statement: 有效零 opcode 条目按 FIFO 顺序等待成为队首，随后仅在本地移除一次，即使外部 ready 为低。该项必须屏蔽外部 valid，不得产生下游握手或独立响应，也不得因空队列无效读为零而误消费。
    precondition: 非复位，零值来自实际写入且当前是有效队首。生产能否发送此类 flit 及其语义待 LC2D-FLIT-SEMANTICS 确认。
    observation: 同时观察内部队首有效、opcode、零项选择和实际移除，并核对公开 valid 为低。后续不同身份队首的推进可用于区分未消费，单看 valid 低无法区分空队列与静默消费。
    timing: 成为有效零队首后于下一个采样上升沿移除；每沿最多一项。本地零选择为固定比较，不受链路编码或外部过滤使能控制。零项移除可与后项写入同沿，且释放的占用只影响后续发放比较。
    source: inputs/rtl/LCredit2Decoupled.sv#L72-L80
    basis: inferred
    next_action: 取得零 opcode 的独立协议依据，后续验证 ready 两种取值、等待前项、空读零对照及消费后身份推进。
  - id: LC2D-RECLAIM
    statement: io_reclaimLCredit 只指示当前 I = 0。队列可以非空而结清，也可以为空仍有额度。只移除队首且无发放或接受时，结清值必须保持，禁止把结清当作排空或消费确认。禁发且剩余额度未被使用时，结清可持续为低，状态切换本身不驱动此输出。
    precondition: 从已复位的账本构造仅发放、用尽最后一份、同沿补发及仅队首移除的前态。
    observation: 直接比较 io_reclaimLCredit 与余额是否为零，结合不同的占用及交付后果区分错用 empty。观察最后一份用尽时与同沿补发时的差别。
    timing: 组合观察当前 I，在采样沿或异步复位更新传播后取值，无额外寄存级与握手。
    source: inputs/rtl/LCredit2Decoupled.sv#L165
    basis: inferred
    next_action: 后续以账本与队列结果进行有区别的对照，父级使用结清的依据另见 LC2D-PARENT-RECLAIM。
  - id: LC2D-RESET
    statement: 高有效异步断言清除额度历史与 FIFO 逻辑队首，建立 I = 0、P = 4、Q = 0。传播稳定后的复位区间保持 grant 为低、reclaimed 为高、out_valid 为低，入口接受与实际写入禁用。允许 RAM 保留旧值或 X，禁止旧额度和未交付条目在本地重新成为有效事件。闭包无单独 flush、replay、cancel 或 error 控制，本地有效历史的撤销由复位承接。
    precondition: 可由空闲或有余额及在途条目的本地区间在时钟沿之间断言 reset。复位释放及精确边沿重合条件由集成合同确认。
    observation: 在无时钟沿的断言传播后比较三项公开控制输出，复位期间允许 ready 为高。结合内部事件或复位后第一份新 grant 与第一笔不同身份的有效交付，区分等待时钟才复位及旧项泄露。
    timing: 断言异步生效；保持高电平时复位优先。释放本身无新事件，首个符合条件的上升沿可登记新 grant，沿前 I 为零阻止同沿接受。
    source: inputs/rtl/LCredit2Decoupled.sv#L81-L100
    basis: inferred
    next_action: 后续核对非时钟沿断言、复位区间和恢复身份；确认同步释放、两侧作废与接口时序所需的父级资料。
  - id: LC2D-LINK-STATE
    statement: 等待确定链路控制允许驱动的状态编码、合法前后序和切换时保留余额及在途数据的规则。编码或转换探针只有取得生产路径证据后才可计入生产合法域。
    precondition: 实际 LinkMonitor 状态驱动和对端状态满足本基线链路控制条件，这些条件尚未交付。
    observation: 在父级观察 state 的实际驱动序列、相关发放和接受，在适用状态转换下对照旧额度和队列处置。
    timing: 状态的生产有效窗与跨越发放/采样沿的次序待确认。当前只可观察本地按沿捕获编码。
    source: inputs/rtl2spec/LCredit2Decoupled_design_document_zh.md#OPEN-SPEC-01
    basis: open
    next_action: 链路控制负责人补当前基线状态表、状态机连接及适用接口条款，明确编码 0、1、2、3 与转换的生产适用域。
  - id: LC2D-SOURCE-CREDIT
    statement: 等待确认真实发送端如何采样 io_in_lcrdv、如何逐周期累计、最早何时可使用新份额及禁发后如何处理余额。生产端每笔发送须具有同一复位区间内的可用额度，精确许可条件待确认。
    precondition: DUT 出现登记发放，发送端在其真实时钟或同步后的采样窗口观察到发放，具体窗口待确认。
    observation: 父级同时观察 DUT 发放、发送端取样或余额及入口 flit 和 valid。叶块无上游确认，无法单独观察实际对端取得的额度。
    timing: 需确认登记沿后哪一个发送端边沿累计，以及最早合法发送沿和跨复位作废边界。
    source: inputs/rtl2spec/LCredit2Decoupled_design_document_zh.md#OPEN-SPEC-01
    basis: open
    next_action: 发送端与接口负责人补 credit 采样、使用、连续高周期及禁发时未用份额合同，同时核对 OPEN-ENV-01 的时钟和同步。
  - id: LC2D-FLIT-SEMANTICS
    statement: 等待确认可生产的 opcode 集合、零 opcode 的独立含义、全部字段语义与宽度、地址单位及保留位或字段组合。禁止用观察到的物理位宽降低消费者需要，或把任意可表示位型视作合法。
    precondition: 发送端按本基线适用协议打包、下游按接口约定消费，独立协议修订与两端实现绑定尚缺。
    observation: 比对真实生产编码、DUT 入口原始 115 位、有效期的十四个全宽输出与目标重组。对零分类需结合独立条款和实际生产路径。
    timing: 核对入口有效窗和沿前实际握手时的字段语义。零项的协议消费条件及副作用范围待确认。
    source: inputs/rtl2spec/LCredit2Decoupled_design_document_zh.md#OPEN-SPEC-01
    basis: open
    next_action: 协议、生产端和消费者负责人提供适用修订版、打包与重组依据、opcode 合法域及地址和 MPAM 语义，再据此建立独立 expected。
  - id: LC2D-PARENT-RECLAIM
    statement: 等待确定 LinkMonitor 何时读取结清并允许回收或切换链路，以及是否有独立的 FIFO 排空条件。只观察叶块结清电平不能给父级回收动作签核。
    precondition: 父级请求回收或切换，可能出现 I = 0 且 Q > 0，也可能 Q = 0 且 I > 0。
    observation: 观察实际父级信号连接和回收或切换决策，并比较 I、排空和未交付事务处置。叶块无父级回收动作输出。
    timing: 父级取样沿及其与在途项处理的先后待确认。
    source: inputs/rtl2spec/LCredit2Decoupled_design_document_zh.md#OPEN-SPEC-01
    basis: open
    next_action: LinkMonitor 负责人补回收及切换条件、排空义务与实际消费者连接，对照 OPEN-ENV-01 的集成时序。
  - id: LC2D-RESET-COORDINATION
    statement: 等待确定父级时钟与同步方式、复位释放许可、两端旧 credit 和旧事务的作废或终止责任。禁止在未确认恢复窗口内把旧区间的额度计入新的合法发送资格。
    precondition: 父级复位影响有未用额度或在途交易的端点，或者在重启时需要恢复握手，实际复位树与端点规则尚缺。
    observation: 集成层观察双方复位、同步链、credit 账本与复位后首笔真实收发。叶块复位输出只能表明本地状态。
    timing: 断言传播、释放同步、对端清帐及重新允许发送的次序待确认。
    source: inputs/rtl2spec/LCredit2Decoupled_design_document_zh.md#OPEN-ENV-01
    basis: open
    next_action: 时钟、复位与端点负责人提供同域或跨域连接、释放时序及作废规则，补同一复位区间的端到端证据。
  - id: LC2D-SINK-PROGRESS
    statement: 等待确认下游的 ready 责任、适用公平性或延迟上界及关闭链路时未完成条目的处置。禁止把有限等待或某次握手推广为所有合法环境的最终交付保证。
    precondition: 当前有有效非零队首，下游持续施加反压。是否存在解除反压的条件和界限尚待确定。
    observation: 叶块可观察等待和实际握手，父级需提供 ready 生产条件并检查入队到目标接受的逐笔义务。
    timing: 下游接受仍以有效握手采样沿为准；可承诺的等待上界和计时起点待确认。
    source: inputs/rtl2spec/LCredit2Decoupled_design_document_zh.md#OPEN-ENV-01
    basis: open
    next_action: 下游及 LinkMonitor 负责人给出 ready 生成、环境公平性与等待界限合同，或明确其由更高层验证承担的范围和依据。
checkpoints:
  - id: CK-GRANT
    requirement: LC2D-CREDIT
    stimulus: 复位后保持发放允许状态构造连续高周期，再改变链路编码并任选有余额的入口沿。用反压填满后释放一项，分开采样满首次释放与后续再发放沿。未知生产编码及转换作为端口探针。
    observation: 沿前记录 io_state_state、io_in_flitv、I、P、Q 和 accept，沿后稳定读取 io_in_lcrdv。编码改变和登记沿之间复测输出保持，内部余额只作实际观察。
    comparison: 使用从复位和测试输入推导的额度与槽位账本预测各采样沿，再分别核对已登记的每个高周期和候选余额状态。覆盖仅发、仅接受、同时及皆无。禁发或 P = Q 禁止新发放，消费释放不得在同沿为发放提供额外空间，编码变更到登记沿之间保持既有发放电平，当前相位和容量规则为实现推导，独立依据待 OPEN-SPEC-01。
    completion: 每个选定采样沿对账一个发放结果，连续高逐周期计数。旧额度用尽、同沿补发或复位作废分别记账。实际发送端取样另见 CK-SOURCE-CREDIT。
  - id: CK-ACCEPT
    requirement: LC2D-ACCEPT
    stimulus: 以复位后先前观察到的登记发放建立同一复位区间的刺激账本，在反压或禁发编码下以不同身份发送并覆盖相邻沿。首发同沿 valid 且无旧额度作为单列探针。
    observation: 沿前固定 io_in_flitv 和 io_in_flit 全宽，并分别观察 accept、queue.io_enq_valid 与 queue.do_enq 或 queue.ram_ext.W0_en。实际写入取该沿地址和 W0_data，沿后继续观察后续身份。
    comparison: 由测试预先安排的身份和旧额度预期接受资格，与每个实际事件独立对账。无额度探针不得扣额、请求、写入、建立重试或延后冒出身份。请求和实际写入缺一即不能给同沿关系信用。字段位序及发送许可依 OPEN-SPEC-01，内部绑定失败保留直接写入义务。
    completion: 同沿对账一笔请求与实际写入。已接收身份继续追到 CK-DELIVER、CK-ZERO 或 CK-RESET 的唯一终态。仅后续可辨身份可支持写入后果，无法区分请求与写入时保留未证明。
  - id: CK-FIFO
    requirement: LC2D-FIFO
    stimulus: 通过公开端口和既有额度构造空队列首写、空加 ready、满等待与首次释放、未满同时进出以及重复绕回。用互异条目跨越回绕。需要直接验证支撑 FIFO 的满时换槽路径时单列其层级，勿当作顶层复位可达历史。
    observation: 沿前分别观察 queue.do_enq、queue.do_deq、RAM W0_en、读写地址、队首有效和数据。沿后稳定读取 io_count、读写位置与组合读结果。顶层并行采样公开 valid、ready 和十四字段。
    comparison: 用独立身份 FIFO 与整数占用对比写入先进、移除取旧队首、指针模四推进及净占用。空下不得读推进或同沿直通，满无移除不得写或覆盖，未满并发不能跳项。FIFO 行为语义当前待独立输入确认，内部绑定或分辨力不足的项见 OPEN-VERIFY-01。
    completion: 首写沿只建立身份，最早下一沿按类别结束。每个写入最终逐笔对账外部交付、内部消费或复位撤销，比较完之后再检查无额外事件。
  - id: CK-CAPACITY
    requirement: LC2D-CAPACITY
    stimulus: 从完成复位的明确定义起点追踪所有发放、合法接受、非零及零项移除。分别构造空、满首次释放、未满并发和回绕；满时额外 valid 属探针。
    observation: 沿前和沿后观察 I、P、Q，沿前记录 grant 决定、accept、实际写入、移除与复位。发放结果使用沿后公开 io_in_lcrdv，RAM 写入用其使能观察。
    comparison: 从四槽容量和事务账本检验 I + P = 4、0 ≤ Q ≤ P ≤ 4、I + Q ≤ 4 及接受与写入同沿。Q = 4 时禁止接受及新发放，释放的 Q 不能提前用于本沿。观测的 I、P、Q 不生成预期。归纳证明及达到边界的见证留在 OPEN-REACH-01。
    completion: 每个非复位沿对账前态、事件和后态，独立核对首个复位起点。有限历史只关闭所见轨迹，证明义务需实际顶层绑定和可达见证。
  - id: CK-DELIVER
    requirement: LC2D-DELIVERY
    stimulus: 发送两个以上可区分的非零类别条目，在首项有效时压低 ready，保持期间用已获额度送后项，再恢复 ready。切换发放门控的对照仅按叶块可构造范围。
    observation: 在非复位上升沿前取 io_out_valid、io_out_ready 和规格字段表的全部十四个物理输出，共 115 位。对比反压开始、后项实际写入后、恢复握手沿的同一身份。握手用沿前样本，沿后队首独立记录。
    comparison: 按预先给定的发送字段和 FIFO 历史逐字段对比，包含 addr 最高位、完整 opcode 和三项 MPAM，保留原始入口位型。独立 pack/unpack 与合法字段组合待 OPEN-SPEC-01，关闭前只做物理传递候选检查。禁止阻塞时撤低 valid、修改字段、移除、错序、重复或旁路。
    completion: 每个非零身份只在真实 valid 与 ready 同高的沿完成交付，同时核对移除。测试主动恢复 ready 后在规定观察窗对账身份和额外响应。持续阻塞或复位分别处置，进展合同见 CK-SINK-PROGRESS。
  - id: CK-ZERO
    requirement: LC2D-ZERO
    stimulus: 以叶块可构造历史实际写入零 opcode 项，覆盖 ready 高低、反压非零前项、连续零项、与后项写入同沿及空读残留零。生产零语义保留 OPEN。
    observation: 沿前绑定 queue.io_deq_valid、内部 opcode、_GEN、queue.io_deq_ready、queue.do_deq 与公开 io_out_valid、io_out_ready，沿后观察 Q 和下一队首。若内部绑定不可见，使用紧随的区分性非零身份及恢复后发放作为间接线索。
    comparison: 按已写入的身份和候选零规则核对仅当前队首有效且 opcode 为零时执行该分支的本地移除，且每沿至多一项。前项未完成禁止越过，无效读为零禁止移除。有消费的沿禁止外部握手或逐笔响应；公开 valid 为低单独不足以判定内部移除。独立零语义待 OPEN-SPEC-01。
    completion: 对每个零身份在其实际移除沿只销账一次；后续非零项仍需真实交付。复位前未消费零项按撤销处理，内部事件精度不足的身份保持未证明。
  - id: CK-RECLAIM
    requirement: LC2D-RECLAIM
    stimulus: 仅发放建立空且 I > 0，禁发后用尽最后额度构造非空且 I = 0，再试同沿补发和仅队首移除。另保留禁发且不使用剩余额度的观测窗。
    observation: 在事件沿之前、沿更新传播后及异步复位传播后读取 io_reclaimLCredit，同时记录 io_in_lcrdv、入口取样、FIFO 占用或经证明可区分的队列后果。
    comparison: 由额度账本核对稳定电平等于当前 I 的零比较，分别检查最后一份用尽、同沿补发和仅移除。禁止把 FIFO 排空、下游 ready、编码或响应消费直接作为指示来源。独立父级用途和回收先后待 CK-PARENT-RECLAIM。
    completion: 每个指定相位需得到匹配的电平，允许无消费时持续保持低。结清采样不会销账任何队列身份，正常消费或复位终态照常继续。
  - id: CK-RESET
    requirement: LC2D-RESET
    stimulus: 从空闲、仅有余额、仅有在队数据及两者同时存在的前态，避开时钟沿断言高有效复位。ready 可持续为高。释放后用新额度发送与旧项不同的身份。
    observation: 采样断言前、无时钟沿的传播后、复位保持沿、释放至首个发放沿前、首个发放沿后及首次新输出握手。比较 io_in_lcrdv、io_reclaimLCredit、io_out_valid，并在可绑定处观察 I、P、Q、accept 和 RAM W0_en。
    comparison: 用初始四槽和新旧区间身份账本核对复位稳定后三个控制输出为 0、1、0，禁止稳定复位区间写入、消费或交付旧身份。允许无效输出有旧值或 X。释放本身无新发放或交付，首发沿无先前额度。精确释放和两端规则待 OPEN-ENV-01。
    completion: 把断言前未消费的本地身份及未用额度标为撤销，随后只用新区间额度。实际比较首笔新身份交付并观察旧项无泄漏。时钟重合与端点作废留给 CK-RESET-COORDINATION。
  - id: CK-LINK-STATE
    requirement: LC2D-LINK-STATE
    stimulus: 取得真实状态生产合同后，沿 LinkMonitor 驱动允许的驻留、切换和恢复历史，保留旧余额与队列身份。当前四种编码及切换只按叶块候选或端口探针处置。
    observation: 在父级实际状态生产沿和叶块上升沿前后采 state、发放、入口 valid、接受及在途身份。叶块只能直接观察 2 位输入和登记发放等后果。
    comparison: 待独立状态表、切换次序及门控合同提供后比较合法序列和保留规则。禁止凭任意可驱动编码证明生产合法，禁止由状态变更擅自宣告旧身份作废。承接方为链路控制和 LinkMonitor，见 OPEN-SPEC-01。
    completion: 逐次对账切换前后额度及条目应保留、交付或撤销的终态，规则与采样次序确认并取得集成踪迹后关闭。
  - id: CK-SOURCE-CREDIT
    requirement: LC2D-SOURCE-CREDIT
    stimulus: 待确认独立发送合同后，从同一复位区间产生首发、连续高、禁发仍有余额和跨复位作废的生产历史。
    observation: 分别取 DUT 登记沿后 io_in_lcrdv，发送端实际取样沿和账本，以及入口沿前 io_in_flitv、io_in_flit 和实际接受。公开端口无发送端确认。
    comparison: 用独立发放取样与许可合同判定逐周期增额和逐笔花费，区分本地输出高与对端实际获得。禁止重复计数、首发提前借用及使用旧区间额度。发送端、同步连接及合同当前缺失，见 OPEN-SPEC-01 和 OPEN-ENV-01。
    completion: 对每个实际发放与每笔提交分别对账对端取得、使用、保留或撤销。将合法发送与叶块请求和写入交接给 CK-ACCEPT。
  - id: CK-FLIT-SEMANTICS
    requirement: LC2D-FLIT-SEMANTICS
    stimulus: 待获批协议和当前生产路径后使用合法 opcode、区分性的十四字段、地址高位和三项 MPAM，另覆盖独立合同允许的零项。
    observation: 保留 producer 原始编码、入口沿前 115 位和实际目标握手的十四字段，并在消费者取样点核对目标重组。零项只经内部有效队首和移除观察。
    comparison: 以独立修订版、生产打包与消费者合同核对位宽、位序、地址单位和对齐、保留位及 opcode。不得静默补高位、把任意位型纳入合法域或以 RTL 位片作规范。资料和绑定关闭条件见 OPEN-SPEC-01。
    completion: 逐一对账已许可的非零交付身份和零项的实际合同终态。仅端口位形或无效输出不能关闭缺项。
  - id: CK-PARENT-RECLAIM
    requirement: LC2D-PARENT-RECLAIM
    stimulus: 按待补的 LinkMonitor 回收合同，在 I = 0 且 Q > 0、或 I > 0 且 Q = 0 时分别提出回收或切换。
    observation: 在父级实际取样点捕获结清输入、排空条件、切换及回收决策，并记录此前入队身份和后续交付或取消。叶块无回收动作输出。
    comparison: 按独立的回收先后和排空条件比较。禁止用单一结清电平自动确认已排空、回收许可或旧项终止。父级连接及约束见 OPEN-SPEC-01 和 OPEN-ENV-01。
    completion: 逐次确认合法切换的决策及所有在途身份的终态，等待独立条款与父级观察证据。
  - id: CK-RESET-COORDINATION
    requirement: LC2D-RESET-COORDINATION
    stimulus: 待父级合同后分别在仅余额、仅排队及两者并存时通过真实复位控制重启两端。
    observation: 记录实际时钟与同步链、复位断言及释放、两端余额和双方第一笔新收发的采样事件。
    comparison: 用独立复位树及端点协议决定释放次序、旧额度作废和在途条目归属。禁止以旧区间信用发送或在恢复许可前接收；仅叶块复位电平不足以证实两端协调。见 OPEN-ENV-01。
    completion: 对账旧身份在各端的撤销或规定终态，证明首笔新事务使用新版历史，待正式集成证据关闭。
  - id: CK-SINK-PROGRESS
    requirement: LC2D-SINK-PROGRESS
    stimulus: 用有效非零队首构造下游反压，按待确认的公平性和 ready 生成规则恢复并覆盖接近界限的前态。叶块有限轨迹可由测试明确驱动 ready。
    observation: 沿前逐沿观察 io_out_valid、io_out_ready、队首身份与字段；父级观察实际 ready 生产条件。记录等待起止，实际交付或复位撤销的沿。
    comparison: 有限轨迹可核对保持及恢复后实际接受。统一等待上界与链路关闭处置须来自下游独立合同。禁止用超时或单次握手臆定所有合法历史的进展；有等待上界前不宣告一般最终交付。见 OPEN-ENV-01。
    completion: 定向排空时停止新入口并持续置 ready，按沿前实际排队数设置候选检查窗口。复位外有效非零项用握手销账，零项用实际内部移除销账，途中遇复位按实际撤销。仍受阻的条目标为未结。集成有界完成需确定计时起点、上界和关闭处置。
```


## 既有规格记录

以下保留入库前的规格、基线观察及独立依据。旧状态描述属于其原记录，当前本轮交付及未闭环范围以正文和来源清单为准。

### LCredit2Decoupled — Design spec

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

逻辑身份：`l2/l_credit2_decoupled`；生成 top：`LCredit2Decoupled`。

源码位置：`XSCache/src/main/scala/xscache/chi/LinkLayer.scala:131`。

实例样本：`XSTop.core_with_l2.l2top.inner_l2cache.linkMonitor.LCredit2Decoupled_rxsnp`。

绑定样本为 `public-e716c7658 / DefaultConfig / 单核 / CHI E.b / OpenLLC`，含 `--fpga-platform --reset-gen`。父实例和源码位置登记在 workspace.json。

当前只确认设计身份、来源与切点；上面的接口、合法域和独立行为合同仍待评审。同名类型、参数复用或父级包含关系均不构成覆盖证据。
