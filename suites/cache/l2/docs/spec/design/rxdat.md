# rxdat 设计规格

## public-9b0eeb0a5 增量合同

`DefaultConfig` · `RXDAT` · [来源、回归与未命中桶](../../../manifest/rxdat.json)

两个有效半行位置分别对应 DataID 0 和 2。对有效输入要同时检查响应与回填写候选，不能由 last 直接推断父级消费了响应。对 DERR、NDERR 和数据校验或 Poison 的组合检查本地 corrupt 输出。当前叶端没有真实存储写入和读回接口。

本次比对完整的 RTL 闭包，排除生成器首行版本注释后未发现字节差异。旧收据仍归属原基线，当前证据来自新构建。

## 原工程依据（task-000103）

以下保留原基线的合同、来源及结论边界。历史路径通过来源清单追溯。

## 本次对象与工程绑定

本轮验证对象为香山 L2 的组合叶模块 `dut:l2/rxdat`。schema 2 使用 DUT 键 `rxdat`、testbench `rxdat` 和模块 ID `M-8fbfe12c21db`。生成 RTL top 为 `RXDAT`，工程配置为 `public-292ba8ef6 / DefaultConfig`，XiangShan 提交为 `292ba8ef6aa8095595a480d08030cbfbd1947259`。原工程登记了 `XSCache/src/main/scala/coupledL2/RXDAT.scala:27` 和实例 `XSTop.core_with_l2.l2top.inner_l2cache.slices_0.rxdat`。登记的直接父级为 `Slice`、`Slice_1`、`Slice_2`、`Slice_3`，实例名均为 `rxdat`。该登记用于定位集成责任，父级逻辑未进入本次叶模块 RTL 闭包。 [原工程 workspace.json](../../../manifest/rxdat.json) · [派工](../../../manifest/rxdat.json) · [基线](../../../manifest/rxdat.json)

当前 ToffeeUT 工程根为 `ut_project`。`UTProject inspect` 与 `results/input_inventory.json` 一致，`scaffold` 为同一 DUT 建立本地 schema 2 入口。以 `ut_project/workspace.json` 登记的根 fixture `conftest.py`、环境入口 `env/__init__.py` 和测试根 `tests` 为准，规格位于 `docs/spec/design/rxdat.md` 与 `docs/spec/verification/rxdat.md`。环境和 fixture 的实现由后续阶段完成。原工程上下文 README 的 `testbenches/rxdat/tests`、`RxdatDut` 及仓库级 `ucv` 命令描述原工程入口。 [本地 schema 2 配置](../../../manifest/rxdat.json) · [实际输入盘点](../../../manifest/rxdat.json) · [原工程入口](../../../manifest/rxdat.json)

构建配方绑定 `inputs/rtl/RXDAT.sv` 与 top `RXDAT`，附加源文件、宏和 include 目录均为空，`timing=false`。单文件闭包由 CIRCT firtool-1.149.0 生成，共 82 个物理行。实读 RTL 的 SHA-256 为 `6ecd3b777e5f9a579d2de1d50ab369eb3417fa1d83ef6e5c5983fc21294cb53a`，与盘点、来源记录及捕获副本一致。RTL2Spec 中的 `Generic` 是工具处理所供 RTL 的配置标签，`5fd551136aae3369700326ea8375c702790d76a9ccd8bdf560c17e095e8b886e` 是其源状态摘要。历史草稿中的 `public-e716c7658` 保留为历史切分样本。 [登记配方](../../../manifest/rxdat.json) · [实际 RTL](../../../manifest/rxdat.json) · [证据清单](../../../manifest/rxdat.json) · [历史草稿](../../../manifest/rxdat.json)

## 输入来源与证据等级

| 依据 | 本轮使用范围 |
| --- | --- |
| 独立协议依据 | 启动时提供的本地 CHI E.b 摘录给出 Arm IHI 0050E.b 的明确条款。对 256 位接口上传输 64 字节整行，DataID `00` 和 `10` 分别表示低、高 32 字节。协议允许重排，实际端点顺序约束须查 `CCF_Wrap_Order`。启用 DataCheck 时每字节连同其校验位为奇校验，启用 Poison 时每组 8 字节对应一个 Poison 位。RespErr 四码具有 OK、EXOK、DERR、NDERR 的协议含义，EXOK 受独占约束，DERR/NDERR 时 DataCheck 与 Poison 不适用。仅在这些明示条件下采用独立预期。 [CHI E.b 补充材料](../../../manifest/rxdat.json) |
| 设计意图与既有计划 | 已验收 RTL2Spec 说明接收拍向响应通知和回填写候选的设计切点，列出 `P-BEAT`、`P-META`、`P-CHECK`、`P-REFILL` 及计划中的检查、用例和覆盖。工程上下文给出身份、基线和历史骨架状态。后续将这些意图与独立规范逐项核对。 [RTL2Spec 设计文档](../../../manifest/rxdat.json) · [质量复核](../../../manifest/rxdat.json) · [原验证规格](../../../manifest/rxdat.json) |
| RTL 观察 | 顶层 RTL、捕获和预处理副本、同号源码映射、端口 CSV/表格、输入核验及结构化语义复核支撑本地组合观察。仅来自这些材料的行为作为实现观察或 `inferred` 候选，独立预期缺失的要求保留为 `open`。 [证据目录](../../../manifest/rxdat.json) · [结构化复核](../../../manifest/rxdat.json) |

已核对 RTL2Spec 回执列出的十项工件摘要、证据清单中当前工作区提供的原始 RTL 和五项工程上下文摘要，以及补充 CHI 文档的来源摘要。回执的签名字段与来源清单中的记录相符。历史回执验收的是文档、端口和静态复核，动态验证与形式化在该回执中为 `Unrun`。 [来源说明](../../../manifest/rxdat.json) · [来源清单](../../../manifest/rxdat.json) · [文档验收回执](../../../manifest/rxdat.json)

## 固定接口与责任边界

顶层有 12 个输入、14 个输出，全部为无符号。入口包含 1 位 valid、2 位 DataID、12 位 TxnID、11 位 HomeNID、4 位 Opcode、2 位 RespErr、3 位 Resp、12 位 DBID、1 位 TraceTag、256 位数据、32 位 DataCheck 和 4 位 Poison。响应出口包含 1 位 valid、8 位 MSHR 索引、1 位 last、1 位 corrupt、7 位 Opcode 和传递的响应元数据。回填出口包含 1 位写候选 valid、8 位索引、512 位数据和 2 位半行掩码。接口宽度固定，模块无可覆盖参数、时钟、复位、ready、运行时配置或本地状态。 [RTL 端口声明](../../../manifest/rxdat.json) · [端口表](../../../manifest/rxdat.json)

| 观察边界 | 当前 RTL 的本地可观察行为 | 责任交接 |
| --- | --- | --- |
| 入口呈现 | 上游驱动一组已知输入，`io_out_valid` 标记呈现。测试在组合传播稳定后对同一向量采样两路。相邻向量分别产生当前观察。无本地排队、背压、取消或复位沿。 | 上游和父级确定合法输入、实际入口接受、稳定窗口、连续拍以及系统复位隔离。 |
| 响应通知 | 入口有效且 DataID 为 `00` 或 `10` 时 `io_in_valid` 为 1。last 由 `10` 组合解码。索引取 TxnID 低 8 位，Opcode 零扩展，其他元数据逐位传递。按 RTL，DERR/NDERR、任一字节奇校验不匹配或任一 Poison 位会置位 corrupt。 | 父级响应消费者负责索引匹配、实际消费、错误处置与完成资格。高半先到时尤其需要父级证据。 |
| 回填写候选 | `io_refillBufWrite_valid` 跟随入口有效，两半 256 位各携带当前拍数据，写索引取 TxnID 低 8 位。DataID `00`、`10` 分别产生掩码 `01`、`10`，`01`、`11` 可产生有效的零掩码候选。 | 父级写目标负责实际接受、掩码写入和存储副作用，含零掩码、跨拍组装和资源释放。 |
| 无效与并发观察 | 两路有效可同时出现，也可只有写候选有效。无效路的字段仍随输入组合变化，测试可保留诊断快照。 | 各路有效电平只用于本地观察分类。入口接受、响应消费、目标接受及实际写入按各自对端的采样与使能合同核对。 |

以上组合关系用于界定可驱动和可观察范围。叶级检查以稳定输入和同一稳定输出快照为配对单位，逐路按各自有效位核对字段及观察数量。父级义务需要在集成边界获得实际采样和副作用证据。 [组合逻辑](../../../manifest/rxdat.json)

## 主要风险与 OPEN 项

| 项目 | 风险与当前状态 | 承接与关闭条件 |
| --- | --- | --- |
| `OPEN-001` 独立合法域和叶级策略 | CHI E.b 补充材料为明示的整行 DataID、奇校验、Poison 粒度及 RespErr 语义提供独立依据。亚拍与全部 Opcode/RespErr 组合的合法域、端点拍序、TxnID 高 4 位分配及低位别名约束、Picker 位号对位和 `corrupt` 聚合/优先策略仍待证明。DataID `01`/`11` 及无合法依据的组合只作结构诊断。重点防止半行互换、TxnID 截断误用、校验极性或字节错位，以及把 DERR/NDERR 下被遮蔽的校验现象计作独立错误源验证。 | 由 CHI 端点和 RXDAT 设计负责人提供同基线协议适用条件及已评审生产者和叶级合同。核对实际端口位号，按独立规则用非对称数据和单一错误翻转等成对对照验证。 |
| `OPEN-002` 父级接受、消费和写入 | 两路同时有效、连续输入、无效字段变化、有效零掩码及高半先到时的本地结果都可观察。入口接受、响应消费、目标接受、实际写入及完成资格仍缺本基线证据。 | 由 Slice 集成和各对端负责人提供同一 commit/config 的连接、使能、采样边沿、稳定窗口及复位契约。集成核对须同时观察身份、接受事件、写入副作用、占用释放和完成资格。 |
| `OPEN-003` 当前基线执行与交付证据 | 当前阶段只有输入和静态核对，真实构建、冒烟、功能用例结果及功能/原生覆盖待后续执行。RTL2Spec 另列的综合、SVA 编译和 formal 仍按各自实际证据记录。 | 本工作流后续阶段绑定 RTL、构建包、工具版本、实际种子、精确 nodeid、比较记录、必要波形和同轮覆盖，逐项对账已确认、未执行与未证明范围。 |

## 覆盖目标与退出约定

- **原生覆盖**保留 line ≥ 99%、branch ≥ 99%、toggle ≥ 90%。基于当前签名完整运行审阅精确计数器与缺口，分别记录激励缺口、观察限制和有证据的不适用项。 [覆盖策略](../../../manifest/rxdat.json) · [运行配置](../../../manifest/rxdat.json)
- **功能覆盖**对每个正权重覆盖组、覆盖点和交叉分别应用默认 100% 目标。验证合同明确另有目标时记录其范围和依据。后续按适用行为和场景登记实际观察、比较及完成义务，保留必验场景与缺口审阅。命中只能说明相应采样事件出现。
- **验证报告交付**要求同基线真实构建、冒烟和功能执行，以及功能与原生覆盖证据齐备。报告逐项披露真实 `FAIL`、`ERROR`、`UNCERTAIN`、未达覆盖、未测范围及尚未解决的要求。可修复的设施错误先排查，真实设计失败保留可追溯的原始运行与归因。
- **硬件验收**单独依据适用必验要求、实际到达、独立预期、实际比较、有界完成义务、必要成对对照和覆盖目标裁定。真实失败保留 FAIL，独立合同、必验场景或覆盖证据缺失的对应范围保留 INCOMPLETE。父级责任以集成证据裁定。

## 结构化设计合同

要求按如下三层使用。 `confirmed` 给出可独立构造的协议语义和适用条件。 `inferred` 给出本基线可复核的端口预期，动态比较可检查实现一致性。 `open` 给出业务或集成合同的缺口、责任方和关闭条件。这里登记的是后续分组和检查点的输入，均待执行。

| 来源行为族 | 本地观察及需求 ID | 独立语义与承接 |
| --- | --- | --- |
| 入口呈现与分拍通知（P-BEAT） | `RXDAT-COMB`、`RXDAT-BEAT`、`RXDAT-DATID-DIAG`、`RXDAT-VALID-SNAPSHOT` | `RXDAT-CHI-LINE` 确定 256 位 DAT 整行位置含义。端点许可、到达顺序、入口接受和响应消费见 `RXDAT-ENDPOINT-DOMAIN`、`RXDAT-PARENT-ACCEPT`、`RXDAT-PARENT-RESP`。 |
| 身份与元数据（P-META） | `RXDAT-TXN-SLICE`、`RXDAT-META`、`RXDAT-PORT-SHAPE` | 事务身份和消费者所需位宽分别见 `RXDAT-ID-CONTRACT`、`RXDAT-WIDTH-CONTRACT`。 |
| 错误语义与损坏通知（P-CHECK） | `RXDAT-CHECK-PINS`、`RXDAT-CORRUPT` | `RXDAT-CHI-DATACHECK`、`RXDAT-CHI-POISON`、`RXDAT-CHI-RESPERR` 给出协议前提。启用及对位见 `RXDAT-CHECK-BINDING`，损坏策略见 `RXDAT-CORRUPT-CONTRACT`。 |
| 回填写候选（P-REFILL） | `RXDAT-REFILL` 和 `RXDAT-DATID-DIAG` | 写目标接受、掩码副作用及完成见 `RXDAT-PARENT-WRITE`、`RXDAT-PARENT-ZERO`、`RXDAT-PARENT-RESP`。 |

协议正反对照应以区分性数据为准。整行两半用不同的 32 字节，保留各自的 DataID 和身份，按端点许可探索两种到达历史。DataCheck 以字节和校验位合计为奇数建立干净向量，再单独翻转一个校验位，分别覆盖最低和最高字节及两种数据奇偶。Poison 逐个置位，对应 8 字节组用可区分数据，校验仍正确。校验和 Poison 隔离均采用合法非错误 RespErr，常用基线是合法 OK。DERR/NDERR 下若切换 DataCheck 或 Poison，只归为结构诊断。 `01/11`、未证明合法的 Opcode/RespErr 组合、TxnID 高位碰撞和整端口极值按各自合法前提分开，端口可驱动性只说明结构探针可实现。 [CHI E.b 摘录](../../../manifest/rxdat.json) · [原设计功能点](../../../manifest/rxdat.json)

覆盖补测预检启用。若预检提示缺采集、投影不足或某些点需复核，后续以实际 native 构建身份、签名完整运行、原始覆盖 DAT 和精确计数器定位。当前阶段只记录复核入口，适用性和零点处置待原生覆盖阶段审阅，沿用上述覆盖目标和必验范围。 [运行配置](../../../manifest/rxdat.json) · [覆盖预检指引](../../../manifest/rxdat.json)

## 来源追溯与规格复核

以本轮输入盘点的 SHA-256 复核三份来源。逐行索引给出全部 408 个非空物理行的代表检查点或适用的忽略理由，并为包含多项承诺的行列出补充去向。由来源正查行为分组、现有 23 条要求及其检查点，反查检查点的要求、适用条件、实际端口和责任交接。4 条 confirmed、10 条 inferred、9 条 open 的 ID、正文、来源和状态均沿用已验收版本。 [逐行索引](../../../manifest/rxdat.json) · [输入盘点](../../../manifest/rxdat.json)

| 复核面 | 双向追溯与判定 |
| --- | --- |
| 整行位置、诊断和父级完成 | `G-BEAT` 下 `CP-CHI-LINE` 按 256 位 DAT 的整行位置比较可区分的高低数据，`CP-BEAT` 按本地定义比较 valid 和 last，`CP-DATID-DIAG` 单列 01/11，`G-REFILL` 的 `CP-REFILL` 比较两半数据与掩码方向。实际许可看 `CP-ENDPOINT-DOMAIN` 的端点配置与可达历史。高半先到时，`CP-PARENT-RESP` 需要真实消费、同身份的半拍状态及完成/释放证据。 [CHI 位置和拍序](../../../manifest/rxdat.json) · [本地解码](../../../manifest/rxdat.json) |
| 逐路有效、连续呈现和诊断相位 | `CP-COMB` 与 `CP-VALID-SNAPSHOT` 以输入驱动步作为叶级配对键，在组合稳定后取一份全路快照。预期有效但实测无效计为缺失，预期无效但实测有效计为多余，两个方向均需检查。逐路对账实际相位、有效载荷和计数，空闲和无效路的字段仅保留诊断记录。X/Z 系统语义、系统复位隔离与真实入口接受由 `CP-ENDPOINT-DOMAIN` 和 `CP-PARENT-ACCEPT` 跟进。 [事务与采样](../../../manifest/rxdat.json) · [原复核限制](../../../manifest/rxdat.json) |
| 身份、宽度和元数据 | `G-META` 下 `CP-PORT-SHAPE` 复核固定声明，`CP-TXN-SLICE` 与 `CP-META` 逐路核对低位索引和字段。源 TxnID 保留完整 12 位作为身份取证输入，两路 8 位索引用于观察映射。消费者真实读位、Opcode 的合法域及槽位别名/复用各归 `CP-WIDTH-CONTRACT`、`CP-ENDPOINT-DOMAIN` 与 `CP-ID-CONTRACT`。 [RTL 字段输出](../../../manifest/rxdat.json) · [端口表](../../../manifest/rxdat.json) |
| 校验、Poison 和响应错误 | `G-CHECK` 分开 `CP-CHI-DATACHECK`、`CP-CHI-POISON` 与 `CP-CHI-RESPERR`。用合法非错误 RespErr 及相关启用条件构造单错正反对照，EXOK 需独占前提，DERR/NDERR 下其他两个字段不适用。 `CP-CHECK-PINS` 和 `CP-CORRUPT` 按当前捕获设计结构诊断，沿 `CP-CHECK-BINDING` 查源端、生成及 Picker 位号，沿 `CP-CORRUPT-CONTRACT` 查独立聚合、优先级及消费者处置。 [CHI 错误条款](../../../manifest/rxdat.json) · [本地汇总](../../../manifest/rxdat.json) |
| 写候选、目标接受和副作用 | `G-REFILL` 沿 `CP-REFILL` / `CP-DATID-DIAG` 比较候选格式及有效零掩码，在 `CP-PARENT-WRITE` / `CP-PARENT-ZERO` 对照真实目标使能、实际存储前后值和占用、完成及异常状态。目标可达性和实际接受与父级完成分别取证。 [回填责任](../../../manifest/rxdat.json) · [回填输出](../../../manifest/rxdat.json) |

原 RTL2Spec 对四种 DataID、四个 RespErr 和三类聚合来源的遍历继续作为结构方案。复核时按 CHI E.b 条件标出独立协议检查的资格，在检查点逐项补入实际字段、成对区分条件、同一快照关联和完成义务。对 `CP-CHI-LINE`，每半各一次是所选完整对照历史的配对条件，端点真实重试、可重排的许可与父级完成规则仍待取证。计划属性编译、formal 和综合沿用来源的 Unrun 状态，按各自实际工件复核。

OPEN-001 仍需端点许可、校验/Poison 位号、完整身份与类型及独立聚合合同。OPEN-002 仍需同基线 Slice、响应消费者和写目标的真实使能、采样、完成及副作用证据。OPEN-003 仍需当前基线执行、比较、覆盖和交付工件。当前复核范围是规格和检查方案，后续执行按原门槛确认结果。

## 补充的生产者观察及资格边界

接受的 `operator_inputs/llc-ordinary-dat-20261211/review.md` 记录了固定 OpenLLC/OpenNCB 配置下的一次普通 64 字节读取。OpenLLC 发出两个不同数据半部的 CompData 拍，DataID 为 0、2，RespErr 为 OK，DataCheck 按独立逐字节奇校验核对，Poison 清零；该配置启用了 DataCheck 与 Poison。原 L2Top 回放记录了 Slice 0 的 RXDAT 两拍、掩码 1/2、last 0/1，以及后续 AccessAckData 和 CompAck 观察。这些是该来源所界定实验的外部观察，可用于说明相应生产者配置、输入拍和观察路径。

同一记录指出两拍 DAT 的 `TgtID=0x080`，而原始读取请求的 `SrcID=0x000`。所引 CHI E.b 事务规则给出的该读取响应目标 ID 应为 `0x000`。本地回放完成和将 DAT TgtID 改为 `0x000` 的独立诊断均不证明原返回拍符合端到端身份要求；完整 XSTop 连续执行及 TgtID 检查互连仍未测量。该差异限定 `RXDAT-ENDPOINT-DOMAIN` 的协议资格审查，不是 RXDAT `TxnID` 低位切片或 MSHR 别名证据，也不改变 `RXDAT-ID-CONTRACT` 的未决状态。来源及范围见 [生产者、消费者与身份复核](../../../manifest/rxdat.json)、[身份差异](../../../manifest/rxdat.json) 和 [CHI 事务目标规则及返回路径](../../../manifest/rxdat.json)。

```yaml
kind: design
dut: rxdat
behavior_groups:
  - id: G-BEAT
    behavior: 入口呈现、整行 DataID 位置及响应通知
    source: "inputs/rtl2spec/RXDAT_design_document_zh.md#L97-L120"
    responsibility: RXDAT 在当前稳定输入上形成两路有效和位置标志，分别记录每路观察。CHI E.b 第 10–11 行限定整行位置及可重排语义。01/11 单列结构诊断。端点决定可达拍序和发射条件，Slice 与响应消费者承担实际接受、消费和完成资格。
    requirements: [RXDAT-CHI-LINE, RXDAT-ENDPOINT-DOMAIN, RXDAT-COMB, RXDAT-BEAT, RXDAT-DATID-DIAG, RXDAT-VALID-SNAPSHOT, RXDAT-PARENT-ACCEPT, RXDAT-PARENT-RESP]
  - id: G-META
    behavior: 事务索引与响应元数据映射
    source: "inputs/rtl2spec/RXDAT_design_document_zh.md#L122-L138"
    responsibility: RXDAT 提供固定宽度字段和两路索引的当前拍映射。CHI 生产者和 Slice 消费者须确认高位身份分配、低位别名、合法 Opcode 域及读位需求。
    requirements: [RXDAT-PORT-SHAPE, RXDAT-TXN-SLICE, RXDAT-ID-CONTRACT, RXDAT-META, RXDAT-WIDTH-CONTRACT]
  - id: G-CHECK
    behavior: 错误字段适用性与损坏通知
    source: "inputs/rtl2spec/RXDAT_design_document_zh.md#L140-L156"
    responsibility: RXDAT 提供单一 corrupt、原 RespErr 及正常候选通路。CHI E.b 第 12–14 行给出有条件的独立奇校验、Poison 粒度和 RespErr 语义。端点和导出绑定负责人确认启用及位号，叶级设计和消费者确认聚合与错误处置。
    requirements: [RXDAT-CHI-DATACHECK, RXDAT-CHI-POISON, RXDAT-CHI-RESPERR, RXDAT-CHECK-PINS, RXDAT-CHECK-BINDING, RXDAT-CORRUPT, RXDAT-CORRUPT-CONTRACT]
  - id: G-REFILL
    behavior: 回填候选及掩码对应的目标写入责任
    source: "inputs/rtl2spec/RXDAT_design_document_zh.md#L158-L174"
    responsibility: RXDAT 产生当前拍写候选及位置掩码。零掩码也可带有效候选。写目标负责实际接受、分半写入、提交及副作用，响应完成另由父级消费者确认。
    requirements: [RXDAT-REFILL, RXDAT-DATID-DIAG, RXDAT-PARENT-WRITE, RXDAT-PARENT-ZERO, RXDAT-PARENT-RESP]
requirements:
  - id: RXDAT-CHI-LINE
    statement: 256 位 DAT 接口传输 64 字节整行时，DataID 00 标识低 32 字节，10 标识高 32 字节。CHI 允许按端点规则重排，位置含义在重排时保持。
    precondition: CHI E.b、256 位 DAT、64 字节整行且其他事务条件合法。亚拍与实际端点准入由 RXDAT-ENDPOINT-DOMAIN 承接。
    observation: 记录源拍的 DataID 与可区分数据，并关联叶级 last 和 beatMask。通知及写候选的本地编码分别见 RXDAT-BEAT 和 RXDAT-REFILL。
    timing: 逐拍解释位置，对每个稳定输入取样。事务顺序与消费资格按实际端点合同检查。
    source: "inputs/docs/rxdat-chi-eb.md#L10-L11"
    basis: confirmed
  - id: RXDAT-ENDPOINT-DOMAIN
    statement: 接受的 OpenLLC 实验观察到一组普通 64 字节读取的 DataID 0、2 顺序及启用的 DataCheck/Poison 配置；该事务返回 DAT 的 TgtID 与原请求 SrcID 不符，故不具备端到端协议合格证据。亚拍、其他 Opcode/RespErr 组合、其他拍序许可及高半先到的生产可达性仍待确认。
    precondition: 仅将接受的 OpenLLC 实验限定于其固定 public-292ba8ef6 / DefaultConfig 相关上下文；候选协议向量仍须满足对应 CHI 语义及请求/响应身份规则。
    observation: 核对源端请求身份、DAT TgtID、Opcode、RespErr、DataID、拍序和 CCF_Wrap_Order 配置。RXDAT 叶端自身不观察 TgtID 或完整请求身份。
    timing: 按源端真实发射与父级接受顺序核对同一身份的拍历史，先完成响应目标身份资格判定。
    source: "inputs/docs/rxdat-chi-eb.md#L10-L14; operator_inputs/llc-ordinary-dat-20261211/review.md#L12-L32; operator_inputs/llc-ordinary-dat-20261211/review.md#L47-L80"
    basis: open
    next_action: OPEN-001 由 CHI 端点负责人提供同基线生产者源码、端点顺序配置及评审后的合法事务表，逐类核对整行和亚拍准入及允许历史后关闭。
  - id: RXDAT-CHI-DATACHECK
    statement: 启用 DataCheck 的 256 位 DAT 具有 32 个校验位。每字节连同对应校验位的置位数为奇数，数据置位数为奇数时校验位为 0，偶数时为 1。
    precondition: 端点启用 DataCheck，呈现合法数据响应且 RespErr 为适用的非错误码。叶级对位另见 RXDAT-CHECK-BINDING。
    observation: 每拍记录 256 位 Data 和 32 位 DataCheck。用奇偶两类字节及单个位翻转验证输入语义，响应侧仅能观察聚合后的 corrupt。
    timing: 对同一呈现拍的数据和校验位计算，在组合稳定点配对记录。
    source: "inputs/docs/rxdat-chi-eb.md#L12"
    basis: confirmed
  - id: RXDAT-CHI-POISON
    statement: 启用 Poison 的 256 位 DAT 具有 4 个 Poison 位，每个位标记对应 8 字节损坏区域。
    precondition: 端点启用 Poison，呈现合法数据响应且 RespErr 为适用的非错误码。叶级区域位号另见 RXDAT-CHECK-BINDING。
    observation: 记录源拍的四位 Poison 与对应数据区域。叶端的单比特 corrupt 无法区分区域。
    timing: 在相应的数据拍呈现时解读对应区域，组合稳定后把输入标记与输出快照配对。
    source: "inputs/docs/rxdat-chi-eb.md#L13"
    basis: confirmed
  - id: RXDAT-CHI-RESPERR
    statement: RespErr 的 00、01、10、11 分别表示 OK、EXOK、DERR、NDERR。EXOK 受独占事务语义约束。DERR 表示数据错误，NDERR 表示非数据错误，两种情况下 Poison 和 DataCheck 均不适用。
    precondition: CHI E.b DAT 响应满足对应 Opcode、事务类型和历史要求。仅在满足适用独占条件时构造 EXOK。
    observation: 记录入站 RespErr 及合法性依据，并在响应有效时核对原错误码。独立校验和 Poison 场景使用合法非错误 RespErr。
    timing: 按每个稳定拍解释错误码和字段适用性，EXOK 的合法性结合相关独占请求及响应历史判断。
    source: "inputs/docs/rxdat-chi-eb.md#L14"
    basis: confirmed
  - id: RXDAT-PORT-SHAPE
    statement: 本生成闭包为固定无符号接口，含 12 个输入、14 个输出。输入 DAT、DataCheck、Poison 为 256、32、4 位，输出写候选数据和半行掩码为 512、2 位，其他字段按固定接口表核对。
    precondition: 仅适用于所登记 top RXDAT 和当前构建配方。
    observation: RTL 声明及 ports.csv 的全部外露端口、方向和宽度，后续与实际原生导出或 Picker 绑定逐项对照。
    timing: 静态形状可在编译前核对，实际绑定在生成 DUT 包后核对。
    source: "inputs/rtl/RXDAT.sv#L2-L29"
    basis: inferred
    next_action: DUT 包负责人核对本基线导出及实际 fixture 的方向与位宽。消费所需语义宽度由 RXDAT-WIDTH-CONTRACT 独立确认。
  - id: RXDAT-COMB
    statement: 当前已知输入经稳定的组合传播后决定两路当前输出。连续或撤销呈现由当前向量直接反映。叶级没有时钟、复位、ready、寄存器、暂存、背压或取消接口。
    precondition: 已知二态输入在测试采样窗口保持稳定。相邻输入使用可区分的值。
    observation: 成对比较每个源向量及同一时刻的两路完整输出，含无空挡更新和 valid 撤销。系统重置和采样要求见 RXDAT-PARENT-ACCEPT。
    timing: 在每次驱动后等待组合稳定，先后顺序由测试施加向量的顺序定义，采样不依赖 DUT 时钟沿。
    source: "inputs/rtl/RXDAT.sv#L2-L81"
    basis: inferred
    next_action: RXDAT 设计和验证负责人确认叶级相位约定，并用连续可区分输入、无效间隔及撤销呈现复核组合依赖。
  - id: RXDAT-BEAT
    statement: 对有效的 00 或 10 呈现，响应通知与回填写候选同时有效。响应 last 由 10 解码，00 时为 0。last 表示本地高半位置。
    precondition: io_out_valid 为 1，DataID 取 00 或 10。合法整行激励还须满足 RXDAT-CHI-LINE 及实际端点条件。
    observation: io_in_valid、io_refillBufWrite_valid、io_in_respInfo_last 同时采样。父级接受与完成不可由这三个电平判定。
    timing: 当前拍稳定后取样。任一半的叶级输出无前序半拍依赖。
    source: "inputs/rtl/RXDAT.sv#L31-L35"
    basis: inferred
    next_action: RXDAT 设计负责人确认通知筛选与 last 的本地含义。验证负责人按可区分当前拍做结构比较，父级完成保留 RXDAT-PARENT-RESP。
  - id: RXDAT-DATID-DIAG
    statement: 对 01 与 11 的结构探针，入口 valid 为 1 时响应无效、写候选有效、beatMask 为 00，last 的诊断值为 0。
    precondition: 输入已知且稳定，分别呈现 DataID 01 和 11。两种编码处于 256 位整行事务域之外，其他事务域的合法性待确认。
    observation: 同时比较两路 valid、写索引、写数据和零掩码。响应载荷只保留诊断快照。目标副作用见 RXDAT-PARENT-ZERO。
    timing: 每种编码独立驱动后在其组合稳定点采样。
    source: "inputs/rtl/RXDAT.sv#L77-L80"
    basis: inferred
    next_action: RXDAT 设计和验证负责人保留两种独立诊断并核对 RTL 第 31–35 行的通知筛选。协议域由 RXDAT-ENDPOINT-DOMAIN 另行确认。
  - id: RXDAT-VALID-SNAPSHOT
    statement: 入口 valid 为 0 时两路 valid 都为 0。每路只在自身 valid 为 1 时取有效载荷并分别计数。无效路的元数据、索引、last、corrupt、数据或掩码仍可组合变化，归入诊断快照。
    precondition: 对空闲、双路同时有效、仅写候选有效分别施加可区分稳定输入。仅写有效的 01/11 场景见 RXDAT-DATID-DIAG。
    observation: 始终读两路 valid 和同一稳定点快照。响应载荷为 mshrId 与全部 respInfo 字段，写载荷为 id、512 位数据和 beatMask。诊断计数与有效观察计数分开。
    timing: 每个稳定呈现取一次两路快照，valid 撤销后对应有效计数不再增长。父级消费时刻另行确认。
    source: "inputs/rtl/RXDAT.sv#L31-L80"
    basis: inferred
    next_action: RXDAT 验证负责人逐路比较有效字段，并以无效时改变输入和保留诊断值建立对照。父级实现的无效隔离见 RXDAT-PARENT-ACCEPT 和 RXDAT-PARENT-RESP。
  - id: RXDAT-TXN-SLICE
    statement: 响应 mshrId 和写候选 id 都取 12 位 TxnID 的低 8 位，TxnID 高 4 位未随这两路索引输出。
    precondition: 两路有效时可关联同一呈现。保持低 8 位并改变高 4 位的向量是结构对照，合法别名必须由生产者合同支撑。
    observation: io_out_bits_txnID、io_in_mshrId、io_refillBufWrite_bits_id 和各路 valid。
    timing: 在同一组合稳定快照比较两路索引与输入位段。
    source: "inputs/rtl/RXDAT.sv#L34"
    basis: inferred
    next_action: RXDAT 验证负责人结合 RTL 第 78 行验证两路位段及低位边界。身份映射必要性、可达性和别名安全由 RXDAT-ID-CONTRACT 承接。
  - id: RXDAT-ID-CONTRACT
    statement: TxnID 的分配域、低位到 MSHR 身份的映射、槽位复用与高位别名安全待确认。
    precondition: 源端存在当前基线分配的有效在途事务，涉及不同高位、相同低位或槽位重用时须先证明可达。
    observation: RXDAT 的 8 位索引只能显示本地切片。还需生产者的完整分配身份、在途记录、响应匹配及回填地址来源。
    timing: 从分配到响应消费、写入和槽位释放逐事务对账。
    source: "workspace.json#L22-L43"
    basis: open
    next_action: OPEN-001 由 L2 事务分配与 MSHR 负责人提供同基线编码、合法索引域、并发分配及复用约束和两个消费者的读侧逻辑。用可达在途记录证明无误配后关闭。
  - id: RXDAT-META
    statement: 有效响应将 4 位 Opcode 零扩展到 7 位，并逐位传递 HomeNID 11 位、DBID 12 位、Resp 3 位、RespErr 2 位和 TraceTag 1 位。写路不导出这些元数据。
    precondition: 响应通知有效。合法组合按适用 CHI 及端点合同选取，端口最大最小值的普遍可用性待确认。
    observation: 同时比较输入与对应的 io_in_respInfo_chiOpcode、homeNID、dbID、resp、respErr 和 traceTag。
    timing: 以当前响应有效的稳定拍为比较单位，无效变化归入诊断。
    source: "inputs/rtl/RXDAT.sv#L71-L76"
    basis: inferred
    next_action: RXDAT 验证负责人用各字段非对称值区分连错和错位。消费者位宽及语义需求见 RXDAT-WIDTH-CONTRACT。
  - id: RXDAT-WIDTH-CONTRACT
    statement: 本配置下入口字段范围、Opcode 的 4 至 7 位表示、其余元数据与回填宽度对实际生产者及消费者是否充分待确认。
    precondition: 使用本基线 CHI 端点、响应路径和回填目标。其他宽度或配置未纳入当前叶级闭包。
    observation: 对照 RTL 的全部固定宽度、Opcode 高三位固定值及下游实际读位。叶端无缺失高位或额外元数据的观察通道。
    timing: 在生成和接线时核对类型，在真实消费使能点确认所需字段完整可辨。
    source: "inputs/rtl2spec/RXDAT_document_quality_review.md#L12-L19"
    basis: open
    next_action: OPEN-001 由 RXDAT、CHI 生产者和 Slice 消费者负责人提供同基线类型、编码域、生成参数和读写连接。证明固定接口容纳所有合法值及消费者所需语义后关闭。
  - id: RXDAT-CHECK-PINS
    statement: 当前 RTL 对 i 为 0 至 31，将 DataCheck[i] 与 Data 的第 i 个低位起算字节对应。四位 Poison 都送入聚合，叶级未导出区域标识、DataCheck/Poison 启用信号或逐源出错位。
    precondition: 输入已知。逐位诊断隔离使用无其他错误源的当前拍，协议试验还须满足对应启用和 RespErr 前提。
    observation: DataCheck[i] 对照 data[8*i+7:8*i]，多个 Poison 输入位只共享一个 corrupt 观察点。
    timing: 当前拍稳定后记录所有输入和 corrupt，输出的有效或诊断分类按 io_in_valid。
    source: "inputs/rtl/RXDAT.sv#L36-L70"
    basis: inferred
    next_action: RXDAT 验证负责人用非对称字节、逐位 flip 与逐位 Poison 做区分性结构比较。实际端点和导出位号依据由 RXDAT-CHECK-BINDING 提供。
  - id: RXDAT-CHECK-BINDING
    statement: 接受的 OpenLLC 配置证据确认该实验启用 DataCheck 与 Poison；更广泛的当前端点适用范围、上游字段至叶端及 Picker 的位号映射，以及关闭时的字段约束仍待确认。
    precondition: 配置事实限于接受材料描述的固定 OpenLLC/OpenNCB 实验。独立奇校验和 Poison 语义仍分别依赖对应功能启用。
    observation: 需要端点特性配置、上游打包字节和区域次序、叶级接线及 Picker 位号。叶级引脚存在且翻转可见只能说明当前观察面。
    timing: 先核对静态连接与启用条件，再按实际合法呈现拍观察相同字节或区域。
    source: "operator_inputs/llc-ordinary-dat-20261211/review.md#L18-L32; inputs/docs/rxdat-chi-eb.md#L12-L14"
    basis: open
    next_action: OPEN-001 由 CHI 端点、RXDAT 和导出绑定负责人确认该配置事实的适用范围，并提供从生产者数据通路到叶端及 Picker 的完整字节/区域位号映射和关闭时输入合同。逐字节和逐区域对位并验证成对对照后关闭。
  - id: RXDAT-CORRUPT
    statement: 当前 RTL 在 RespErr 为 10 或 11、任一字节奇校验失配或任一 Poison 位为 1 时置 corrupt。它是这些来源的组合 OR，保持原 RespErr 且两路 valid 仍按既定输入条件产生。
    precondition: 已知二态输入。协议隔离用例使用合法非错误 RespErr 和适用特性。错误码下校验与 Poison 的切换仅作受遮蔽的结构探查。
    observation: 同取 RespErr、数据、DataCheck、Poison、corrupt、原样转出的 respErr 和两路 valid。单个 corrupt 位无法识别贡献来源或区域。
    timing: 按当前拍组合采样，响应有效时比较载荷，无效时只保留诊断。
    source: "inputs/rtl/RXDAT.sv#L31-L80"
    basis: inferred
    next_action: RXDAT 验证负责人保留奇偶与 Poison 的干净和单错对照，分别观察 DERR 与 NDERR。聚合与错误处置的正确性由 RXDAT-CORRUPT-CONTRACT 确认。
  - id: RXDAT-CORRUPT-CONTRACT
    statement: 独立的 RXDAT 损坏汇总、配置关闭时的处理、错误优先策略、是否允许继续给出候选以及消费者处置规则尚缺。
    precondition: 分别评审合法的无错、独立单源错误、多源错误和特性关闭情形，遵守 RXDAT-CHI-RESPERR 的字段适用性。
    observation: 叶端只导出 corrupt、原 RespErr 和候选端口。需要下游对错误类型、资格、写入、抑制及资源处置的实际读侧依据。
    timing: 先在叶级同拍比较，再在父级消费和写入决策事件观察影响。
    source: "inputs/rtl2spec/RXDAT_document_quality_review.md#L16"
    basis: open
    next_action: OPEN-001 由 RXDAT 设计和响应及回填消费者负责人提供已评审的汇总与优先规则、异常资格和副作用合同。按独立预期完成来源隔离与合法组合对照后关闭。
  - id: RXDAT-REFILL
    statement: 写候选 valid 等于入口 valid，id 为 TxnID 低 8 位，512 位数据的高低两半各复制当前 256 位。00 给出 beatMask 01，10 给出 10。01/11 的零掩码结构另见 RXDAT-DATID-DIAG。
    precondition: 已知当前向量。整行两半采用可区分数据，位级候选格式与真实写侧资格分别核对。
    observation: io_refillBufWrite 的 valid、id、两个 256 位半部及 2 位 beatMask。需要目标级证据才能判断是否组装或提交。
    timing: 当前向量组合稳定后比较各字段，后续不同半拍各自产生候选。
    source: "inputs/rtl/RXDAT.sv#L77-L80"
    basis: inferred
    next_action: RXDAT 设计负责人确认候选格式。验证负责人用不同的高低半行输入检查掩码方向与双半复制，目标的写入义务由 RXDAT-PARENT-WRITE 承接。
  - id: RXDAT-PARENT-ACCEPT
    statement: 入口呈现转为 Slice 实际接受的条件以及系统复位隔离、输入稳定窗口和连续呈现约束待确认。
    precondition: 同基线上游与 Slice 实际挂接，源端满足生产许可并产生可辨识输入。
    observation: 叶级仅可见 io_out_valid 和输入字段。接受证据需要实际使能、采样端、复位信号及对应身份。
    timing: 父级采样边沿、稳定窗口、相邻接受及复位恢复时机以集成合同为准。
    source: "workspace.json#L22-L43"
    basis: open
    next_action: OPEN-002 由 Slice 和上游负责人提供生成连接、使能和复位时序合同。在集成层对账合法源发射、实际接受及空闲和连续样本后关闭。
  - id: RXDAT-PARENT-RESP
    statement: 响应实际消费、整行完成资格和 MSHR 释放义务待确认。高半先到、半拍缺失以及错误响应的完成条件需要明确合同。
    precondition: 响应消费者绑定本基线，端点允许的整行历史或错误历史有生产依据。
    observation: 本地只看 io_in_valid、last、corrupt 和 mshrId。集成层同时观察真实消费、同身份半拍接收与写入、完成和占用释放。
    timing: 按消费者使能和其采样边沿观察，从首个实际接受跟踪到合同认可的终态。
    source: "inputs/docs/rxdat-chi-eb.md#L11"
    basis: open
    next_action: OPEN-002 由 Slice 响应消费者和 MSHR 负责人提供完成资格、观测窗口与错误终态，并对合法乱序和缺半对照逐身份核对无提前完成或错误释放后关闭。
  - id: RXDAT-PARENT-WRITE
    statement: 有效写候选是否被目标接受、掩码与实际存储半部的对应、组装及写入副作用待确认。
    precondition: 回填写目标绑定同基线，存在可达写槽和合法的整行独立半拍呈现。
    observation: RXDAT 导出候选 valid、id、数据与掩码。集成层补观察目标使能、写地址、命中槽、掩码实际作用与写前后存储值。
    timing: 按真实写目标接受和提交事件分别对账，关联两半及对应状态变化。
    source: "inputs/rtl2spec/RXDAT_document_quality_review.md#L17"
    basis: open
    next_action: OPEN-002 由 Slice 与回填缓冲负责人提供读写接线、接受条件和掩码语义。用写前后非对称半行及合法高低两半历史核对实际效果后关闭。
  - id: RXDAT-PARENT-ZERO
    statement: 有效零掩码候选是否被接受以及数据、占用、完成或其他状态的副作用待确认。
    precondition: 先确认目标合同对零掩码的处理与合法到达路径。叶级 01/11 结构探针本身只提供候选观察。
    observation: 叶端观察有效且掩码 00。集成另查目标接受、存储前后、有效位、占用和完成或错误状态。
    timing: 按目标采样和提交时刻核对掩码 00 的影响，覆盖合同涉及的后续状态窗口。
    source: "inputs/rtl2spec/RXDAT_document_quality_review.md#L17"
    basis: open
    next_action: OPEN-002 由回填目标和 Slice 负责人提供零掩码合法域及状态合同。用合法路径的成对集成证据或经审查的不可达证明关闭，分别保留接受与写入判定。
checkpoints:
  - id: CP-CHI-LINE
    requirement: RXDAT-CHI-LINE
    stimulus: 在 256 位 DAT 上准备低、高半部不同的 64 字节整行；在已确认许可的顺序中呈现。
    observation: 记源 DataID、完整事务身份与该拍 32 字节，关联同快照的 last、beatMask。
    comparison: 按 CHI E.b 第 10–11 行对照 00→低、10→高。叶级 last/beatMask 编码由 BEAT 与 REFILL 单查。
    oracle: "独立 CHI E.b，inputs/docs/rxdat-chi-eb.md#L10-L11。真实拍序许可由 CP-ENDPOINT-DOMAIN 约束。"
    completion: 以源事务身份和字节偏移对账 00/10。每个许可序列均要求两段各一，按位置还原 64 字节。低→高与高→低按各自许可记录。整行完成资格交 CP-PARENT-RESP。
  - id: CP-ENDPOINT-DOMAIN
    requirement: RXDAT-ENDPOINT-DOMAIN
    stimulus: 取得当前生产者配置后，挑选获准的整行拍序、亚拍及 Opcode/RespErr 组合。
    observation: 观察端点 CCF_Wrap_Order、原始请求身份、DAT TgtID、DAT 发射和接收历史。
    comparison: 依据同基线端点许可表及 CHI 请求/响应目标身份规则，先判定事务资格，再判定能否将各组输入列为协议场景；资格或许可缺失保持 OPEN-001。
    oracle: "CHI E.b 重排语义见 inputs/docs/rxdat-chi-eb.md#L10-L11。接受的 OpenLLC 普通读取观察及 TgtID 身份差异见 operator_inputs/llc-ordinary-dat-20261211/review.md#L12-L32、#L47-L80；仍缺完整端点许可表和各待测域的生产者证据。"
    completion: 分别记录低→高、高→低、亚拍及合法 Opcode/RespErr 的许可与真实发射依据，并先通过请求 SrcID 与响应 TgtID 的身份资格检查。现有 TgtID 不匹配的回放不得结清协议合格场景；未证明域保留，不能用叶级结果结清。
  - id: CP-CHI-DATACHECK
    requirement: RXDAT-CHI-DATACHECK
    stimulus: 确认启用和对位后，在合法非错误 RespErr 下以奇、偶两种非对称字节各构造干净向量，再单独翻转一位。
    observation: 保存当前 DAT 字节、校验字段和 RespErr，连到有效响应 corrupt。
    comparison: 按 CHI E.b 第 12、14 行对输入字节和其校验位的置位数取奇偶。输出汇总另见 CORRUPT 和 CORRUPT-CONTRACT。
    oracle: "独立 CHI E.b，inputs/docs/rxdat-chi-eb.md#L12-L14。物理字节绑定与启用由 CP-CHECK-BINDING 承接。"
    completion: 覆盖字节 0..31 与奇/偶两种数据极性。独立以置位计数期望 1 的奇偶余数，固定数据单翻校验位并恢复，另固定校验位单翻数据位。每对均记录适用性与输入码字判定。
  - id: CP-CHI-POISON
    requirement: RXDAT-CHI-POISON
    stimulus: 确认启用和对位后，在合法非错误 RespErr 下保持校验正确，以全清和逐位单置的向量标记不同 8 字节区。
    observation: 记录原始四位 Poison、各区域和有效响应 corrupt。
    comparison: 按 CHI E.b 第 13–14 行比较区域标记；单一输出 corrupt 的汇总检查另属 CORRUPT。
    oracle: "独立 CHI E.b，inputs/docs/rxdat-chi-eb.md#L13-L14。各位到实际字节区的接线由 CP-CHECK-BINDING 确认。"
    completion: 对四个区域分别核对全清、单区域置位、再清除，保持其他源干净。一个 corrupt 位提供汇总观察，区域身份以源/接线证据结清。
  - id: CP-CHI-RESPERR
    requirement: RXDAT-CHI-RESPERR
    stimulus: 按已知合法事务准备四个语义类别，EXOK 先确认独占成功，DERR 与 NDERR 分别构造。
    observation: 记录源历史、原始两位码、响应 respErr 与该历史的适用字段。
    comparison: 按 CHI E.b 第 14 行分别核对码义与适用性，DERR/NDERR 归为校验及 Poison 不适用。输出映射另见 META。
    oracle: "独立 CHI E.b，inputs/docs/rxdat-chi-eb.md#L14。实际 Opcode/响应合法组合由 CP-ENDPOINT-DOMAIN 确认。"
    completion: 四码逐个在成立前提的历史中对账。EXOK 需实际独占成功依据。DERR/NDERR 下只检查该码与相关响应义务，切换校验/Poison 不计独立错误源。任意位值遍历保留为结构诊断。
  - id: CP-PORT-SHAPE
    requirement: RXDAT-PORT-SHAPE
    stimulus: 在固定 RTL 和后续生成绑定中核对全量端口表。
    observation: 核对 12 输入、14 输出的名称、方向、位宽与位号。
    comparison: 按捕获 RTL 声明和 ports.csv 检查生成导出一致性，实际类型适用性由 WIDTH-CONTRACT 承接。
    oracle: "捕获 RTL 第 2–29 行及 ports.csv，作为静态绑定依据。"
    completion: 逐个对账 26 个端口的位宽、位号和方向，完整验证 Picker 导出后结清形状义务。缺接线或位宽差异保留，禁止静默补零高位。
  - id: CP-COMB
    requirement: RXDAT-COMB
    stimulus: 连续给出可区分的位置、身份、数据和错误字段，最后撤销呈现并更换输入。
    observation: 按驱动步记录组合稳定后的同一张双路快照。
    comparison: 对照当前步及前一步的区分性字段和有效位，查找陈旧载荷、错相位或额外观察。
    oracle: "RTL 组合连接与独立驱动步记录作为当前实现一致性依据。"
    completion: 每驱动步一次稳定全路快照，逐步与预存输入配对，写数据、索引和响应字段应跟随当步。合法连续对照和混合诊断分账。混合诊断 00→10→01→11 再空闲应有 5 份快照、2 个响应、4 个候选。
  - id: CP-BEAT
    requirement: RXDAT-BEAT
    stimulus: 入口有效时分别呈现整行位置 00 和 10。
    observation: 同次快照取 io_in_valid、io_refillBufWrite_valid 与 io_in_respInfo_last。
    comparison: 按当前组合格式逐格比较 00 得 1/1/0，10 得 1/1/1；位置语义见 CHI-LINE，完成见 PARENT-RESP。
    oracle: "CHI E.b 确定位置含义。RTL 第 31–35、77–80 行提供叶级编码表。"
    completion: 对 00 与 10 各确认一次同快照双路有效且 last 正确。再给空闲 10 观察 last 仍为 1、两路有效计数均不增加，区别位置编码与事件。
  - id: CP-DATID-DIAG
    requirement: RXDAT-DATID-DIAG
    stimulus: 分别驱动 01 和 11 的已知位向量，入口有效与无效均记录。
    observation: 同时取两路 valid、响应 last 诊断值、写候选 beatMask。
    comparison: 按结构表核对有效入口仅写候选有效且掩码 00，last 诊断值 0；零掩码目标效果由 PARENT-ZERO 承接。
    oracle: "RTL 第 31–35、77–80 行的已知位结构诊断。"
    completion: 01、11 分别有一条仅写有效且零掩码的诊断，响应无有效载荷，最后撤销 valid 确认两路有效增量为零。实际零掩码接受及副作用交 CP-PARENT-ZERO。
  - id: CP-VALID-SNAPSHOT
    requirement: RXDAT-VALID-SNAPSHOT
    stimulus: 覆盖入口 valid 两值与四种 DataID，另在空闲阶段改变诊断字段。
    observation: 稳定后同取 io_in_valid、io_refillBufWrite_valid 和完整载荷。检查双路 valid 后再按各路独立分类。
    comparison: 比对逐路有效数量，入口无效两路均为零；无效字段只进入诊断并按当拍比较。
    oracle: "RTL 第 31–35、71–80 行和端口表提供观察边界。"
    completion: 每步检查两路 valid，比较自身有效的载荷后分别计数。空闲与响应无效扰动只增诊断记录，终止步验证两路观察无额外记录；发布各路预期/实测数量及未匹配步。
  - id: CP-TXN-SLICE
    requirement: RXDAT-TXN-SLICE
    stimulus: 扫描 TxnID 高四位，另改变低八位以形成对照。
    observation: 取 io_out_bits_txnID[11:0]、io_in_mshrId[7:0] 和 io_refillBufWrite_bits_id[7:0]，按各自 valid 在同稳定快照分类。
    comparison: 按位片字面表比对双路索引，固定低位时高位扫描不改变输出。完整事务身份另见 ID-CONTRACT。
    oracle: "RTL 第 34、78 行提供位片观察。"
    completion: 固定低位 0x5a 扫高四位，再在同一高位下扫描低位，双路各按 valid 对账。两个源身份共用低位只证明映射关系，槽匹配由 CP-ID-CONTRACT 结清。
  - id: CP-ID-CONTRACT
    requirement: RXDAT-ID-CONTRACT
    stimulus: 取得身份分配/复用合同后，跟踪同低位的不同身份及合法槽位复用。
    observation: 观察完整源 TxnID、父级分配、消费身份、占用和释放。
    comparison: 按独立身份合同对账，待确认允许的别名与复用时机后才能关闭 OPEN-001。
    oracle: "缺同基线 TxnID 分配、槽位匹配、复用及释放合同。"
    completion: 为每个实际接受的完整身份建立义务，按定义的合法复用历史核对消费与释放窗口。要求无错配、提前或重复释放，未取证保持 OPEN-001。
  - id: CP-META
    requirement: RXDAT-META
    stimulus: 在两种有效位置分别给出字段的边界值与逐字段非对称对照。
    observation: io_in_valid 为 1 时，在同稳定快照比较 io_in_respInfo_chiOpcode[6:0]、homeNID[10:0]、dbID[11:0]、resp[2:0]、respErr[1:0]、traceTag。
    comparison: 用输入记录核对逐位直传和 Opcode 高三位 000，响应无效时仅诊断。
    oracle: "RTL 第 71–76 行及端口表提供位级传递关系，CP-CHI-RESPERR 提供独立码义。"
    completion: 每个有效响应逐字段相等，Opcode[6:4] 为 000，边界与非对称对照不可互相抵消。响应无效时同字段仅归诊断，实际读位充分性留 CP-WIDTH-CONTRACT。
  - id: CP-WIDTH-CONTRACT
    requirement: RXDAT-WIDTH-CONTRACT
    stimulus: 取得现基线生产者类型、合法操作域和消费者读位。
    observation: 追踪 Opcode、其余元数据与回填数据/掩码的生成、导出和实际读位。
    comparison: 逐字段证明合法取值可表达且消费者需要的位保留，待合同证据关闭 OPEN-001。
    oracle: "缺生产者类型、配置合成前定义及消费者实际读位。"
    completion: 为每字段证明其合法输入域在生成接口可表达、消费者所需语义未损失。观测的 4→7 零扩展、固定元数据和 512/2 位回填形状不足以结清。
  - id: CP-CHECK-PINS
    requirement: RXDAT-CHECK-PINS
    stimulus: 按低端到高端扫描 32 个校验位，采用成对数据变化；四个 Poison 位分别单独翻转。
    observation: 同快照记录 io_out_bits_dataCheck[i]、io_out_bits_data[8*i+7:8*i]、io_out_bits_poison[3:0]、io_in_respInfo_corrupt 与 io_in_valid。按响应有效区分载荷和诊断。
    comparison: 据当前 RTL/导出结构检查各输入位置的组合观察，真实字节及区域的生产者对位由 CHECK-BINDING 承接。
    oracle: "RTL 第 36–70 行和端口表提供结构映射，CHI 数位规则独立生成诊断输入。"
    completion: 用非对称字节构造每个目标字节与相邻字节奇偶相反的对照，扫描 0..31 防止位序错配，另逐个隔离 Poison 输入且每次清除。汇总位不能结清 Poison 区域接线。
  - id: CP-CHECK-BINDING
    requirement: RXDAT-CHECK-BINDING
    stimulus: 取得同基线特性配置和打包映射，以可信的逐字节/区域标记对照。
    observation: 沿原始 DAT、上游打包、RXDAT 引脚及 Picker 位号逐项取证。
    comparison: 按生产者与导出合同确认使能、关闭值和映射，缺失时保持 OPEN-001。
    oracle: "operator_inputs/llc-ordinary-dat-20261211/review.md#L18-L32 确认被记录的 OpenLLC 配置启用了 DataCheck 与 Poison，并对两拍 DataCheck 作逐字节独立校验；仍缺贯通到 RXDAT 和 Picker 的完整位号映射及更广配置适用性。"
    completion: 对当前证据覆盖的配置记载启用事实；仍须从原始 DAT 到 RXDAT 和比较器对齐 32 个字节与 4 个区域，并核对关闭时约束及有效事务相位。无完整上游/导出位号证据则只支持已记录输入观察，不结清字段绑定。
  - id: CP-CORRUPT
    requirement: RXDAT-CORRUPT
    stimulus: 构造清洁、各单源、组合和恢复向量，适用的校验/Poison 对照使用合法非错误 RespErr。
    observation: 同快照记录 io_out_bits_respErr、io_out_bits_data、io_out_bits_dataCheck、io_out_bits_poison 与 io_in_respInfo_corrupt、io_in_respInfo_respErr 及两路 valid。
    comparison: 按当前 RTL 诊断表核对任一源置位及干净清除；DERR/NDERR 下其他源切换只作受遮蔽结构观察。
    oracle: "RTL 第 31–80 行提供聚合结构诊断表。CHI E.b 的校验、Poison 和 RespErr 条款仅用于识别合条件的输入事件。"
    completion: 两种有效 DataID 上分别对账清洁、各单源、两源、三源和恢复，逐步比对 corrupt、原 respErr 和两路 valid。含 DERR/NDERR 的多源格只作受遮蔽结构诊断，验证策略正确性留 CP-CORRUPT-CONTRACT。
  - id: CP-CORRUPT-CONTRACT
    requirement: RXDAT-CORRUPT-CONTRACT
    stimulus: 取得独立策略后比较合法无错、单源和多源，含启用/关闭以及规范适用的错误组合。
    observation: 观察叶级 corrupt/RespErr 和消费者资格、异常去向及写入决策。
    comparison: 按独立策略对照汇总、优先、资格和副作用，当前保持 OPEN-001。
    oracle: "缺经评审的叶级聚合、优先与消费者错误处置合同。"
    completion: 在合同规定的决策窗口按身份对账本地输出和父级资格、写入或错误终态。无可区分的优先级观察则保留对应义务。
  - id: CP-REFILL
    requirement: RXDAT-REFILL
    stimulus: 以非对称半行和边界数据呈现低、高位置，补零掩码诊断。
    observation: io_refillBufWrite_valid 为 1 时，取 io_refillBufWrite_bits_id[7:0]、io_refillBufWrite_bits_data_data[511:256] 与 [255:0]、io_refillBufWrite_bits_beatMask[1:0]。
    comparison: 对照当前拍输入，两半都应等于该拍；按结构格式检查 00→01、10→10、诊断→00。
    oracle: "RTL 第 77–80 行提供候选格式，CHI E.b 的 00/10 位置含义辅助构造独立数据。"
    completion: 每个稳定写有效点按身份比较 id、两个 256 位半部与掩码。用不同高低输入区分掩码方向及前拍残留，00/10 和 01/11 分类对账。实际存储由 CP-PARENT-WRITE 检查。
  - id: CP-PARENT-ACCEPT
    requirement: RXDAT-PARENT-ACCEPT
    stimulus: 取得 Slice 入口合同后呈现合法连续、空闲及复位前后历史。
    observation: 观测源端呈现、父级接收使能与采样事件、身份、复位状态。
    comparison: 按独立入口合同判定并逐身份对账实际接受，合同缺失保持 OPEN-002。
    oracle: "缺同基线 Slice 使能、真实采样与复位隔离合同。"
    completion: 按约定边沿与稳定窗逐个匹配源发射与入口接受，覆盖被隔离端点、空闲和连续呈现的预期。入口 IO 有效记录不得结清该责任。
  - id: CP-PARENT-RESP
    requirement: RXDAT-PARENT-RESP
    stimulus: 取得许可后用同一身份准备正常整行、高半先到、缺半或错误的对照历史。
    observation: 跟踪每半拍实际接受、响应消费、写入、完成资格和 MSHR 释放。
    comparison: 按父级合同核对终态时限与无提前完成、重复完成或错误释放；高半位置标志只作关联观察。
    oracle: "缺同基线响应消费、MSHR 完成资格及释放规则。"
    completion: 按完整父级身份在合同窗口逐半匹配接受/消费/写入。允许的高半先到与缺半对照须观察无提前完成，符合终态的历史须结清完成及释放，错误终态单列。
  - id: CP-PARENT-WRITE
    requirement: RXDAT-PARENT-WRITE
    stimulus: 取得目标合同后以已知初态和可区分的高低半部检查单半及两半更新。
    observation: 采集目标接受事件、写地址、槽位、写掩码、写前后存储及提交。
    comparison: 按独立目标合同逐身份判断实际接受及写入，检查未选半部保留；欠缺证据时保持 OPEN-002。
    oracle: "缺同基线写目标采样、地址和掩码合同。"
    completion: 以已知写前值检查实际选中半部和未选中半部及其他槽，仅按真实接受和提交事件计数。完成前须对账同身份的写入和状态影响。
  - id: CP-PARENT-ZERO
    requirement: RXDAT-PARENT-ZERO
    stimulus: 确认合法到达后构造零掩码与非零掩码成对历史，使用已知目标初态。
    observation: 记录目标使能、接受、存储、有效位、占用、完成和错误状态。
    comparison: 按零掩码目标合同分别判接受及数据/其他状态副作用，或引用审查通过的不可达证明。
    oracle: "缺零掩码系统合法域和目标状态合同。"
    completion: 合法路径按目标的接受/提交窗口核对数据、有效位、占用和完成状态；若有审查通过的不可达证明则以其关闭集成路径，保留叶端可驱动诊断。
```


## gap-10 的普通读取边界

同基线 gap-10 的普通读取提供一个可核定的端点历史。E.b §2.3.1、§2.6.1、表 4-25/4-33 与表 9-1/9-2 允许冷行、`Excl=0` 的 `ReadNotSharedDirty` 由 Home 以 `CompData_UC/OK` 回原请求源。原请求为对齐的 64 字节 `0x80000000`，两拍 `CCID=0`、`DataID=0/2` 的先低后高符合该地址的关键块顺序。`ExpCompAck=1` 要求请求者以响应的 HomeNID 和 DBID 作为确认的目标和事务号。这笔事务支持本地整行、OK 和固定启用条件下的 DataCheck 比较。保留源包和源字节作为基准后，单独模拟高半传输校验位 31 错误，以 §9.6 检查对应字节。该变体用于本地错误检测，错误消费与终态仍由父级合同定义。其余顺序、亚拍、全局 `CCF_Wrap_Order`、错误历史、身份分配及父级终态仍按未决合同取证。 [原始上下游记录](../../../manifest/rxdat.json) · [状态表](../../../manifest/rxdat.json) · [错误码表](../../../manifest/rxdat.json) · [CompAck 规则](../../../manifest/rxdat.json)
