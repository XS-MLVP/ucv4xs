

## 2026-12-27 新基线接入

本次绑定 `public-9b0eeb0a5 / DefaultConfig`，顶层为 `RXRSP`。已核对完整叶级 RTL，仅第一行生成工具版本注释不同。构建选项除并发数与超时外一致。复用范围限于此叶模块，父级行为需另行确认。

原任务 `task-000003` 在 `public-292ba8ef6` 完成，原始行覆盖率 3/5（60%），全选 24 PASS。保留 **INCOMPLETE** 和全部开放义务。详见[来源清单](../../../manifest/rxrsp.json)。下文的版本、运行及验收描述均按原任务日期理解，未将旧结果计作新基线实测。

# rxrsp 设计规格

本规格记录已锁定的输入、验收范围、DUT 行为族和检查方案。要求的依据状态按来源复核结果登记。

## 当前绑定与实际工程入口

| 项目 | 本次选择与证据 |
|---|---|
| 工作项与模块 | `dut:l2/rxrsp`，DUT 键 `rxrsp`，稳定模块 ID `M-e71f932aaf22`。启动派工、基线清单和仓库根 `workspace.json` 一致。 |
| 基线与版本 | `public-292ba8ef6 / DefaultConfig`，香山提交 `292ba8ef6aa8095595a480d08030cbfbd1947259`。 |
| RTL 与生成器 | `inputs/rtl/RXRSP.sv`，单文件闭包，33 个物理行。声明为 `module RXRSP`，文件头为 CIRCT `firtool-1.149.0`。导出的模块声明无可覆盖的 RTL 参数。 |
| RTL 字节身份 | SHA-256 为 `561d7cbd98fc8a15edb7a0db8d0104e8096f8317edf2d163ce9903054a8f137e`，文件工具、`UTProject inspect`、`ut_project/results/input_inventory.json` 和 `INPUT-PROVENANCE.json` 一致。 |
| 层次来源 | 仓库根登记源码 `XSCache/src/main/scala/coupledL2/RXRSP.scala:27`，样本实例 `XSTop.core_with_l2.l2top.inner_l2cache.slices_0.rxrsp`。根 `ucv.json` 登记 RTL top `RXRSP` 和仓库导出名 `RxrspDut`。这些是项目绑定信息，当前输入仅包含该叶模块的生成 RTL。 |
| 构建及运行配置 | 启动配方直接编译 `inputs/rtl/RXRSP.sv`，top 为 `RXRSP`，无附加 filelist、宏或 include 目录，`timing=false`，构建并发 2、预算 1800 秒。配置的测试种子为 1，worker 为 1，测试预算 1800 秒。构建、原生包导出和实际种子使用等待后续证据。 |
| Stock 工程 | `ucagent-ut.yaml` 与启动配置均选择 `ut_project`。`UTProject scaffold` 成功创建 `workspace.ut_project`，报告 `adopted=false`。生成的 `ut_project/workspace.json` 为 schema2，testbench 名为 `rxrsp`，bench 为 `.`。 |
| Stock 入口 | 路径相对 `ut_project`。环境登记为 `env/__init__.py`，唯一 fixture 注册点为 `conftest.py`，测试选择为 `tests`，与生成的 `pytest.ini` 一致。主规格分别登记为 `docs/spec/design/rxrsp.md` 和 `docs/spec/verification/rxrsp.md`。环境实现、fixture 与用例留待其 stock 阶段。 |

仓库根 schema2 骨架登记的 `testbenches/rxrsp/env.py`、`testbenches/rxrsp/tests` 及其显式失败 smoke 提供规划上下文。当前 stock 阶段采用工具在 `ut_project` 下登记的路径。盘点文件沿用工具原件。

## 可观察接口与责任边界

本切点接收外侧响应并向 L2 slice 提供组合响应视图。端口方向按 SystemVerilog 声明确认，`io_out_*` 由外部驱动，`io_in_*` 由本叶块驱动。下表列尽 9 个输入和 9 个输出，位宽以 bit 为单位。各项是锁定 RTL 上的候选行为，统一标记为 `inferred`。

| 要求 ID | 输入 | 输出 | 组合观察与来源 |
|---|---|---|---|
| `RXRSP-VALID` | `io_out_valid`（1） | `io_in_valid`（1） | 两种有效电平原样转发。RTL 第 3、12、23 行。 |
| `RXRSP-MSHR-PROJECTION` | `io_out_bits_txnID`（12） | `io_in_mshrId`（8） | 仅映射 `TxnID[7:0]`。RTL 第 5、13、24 行。 |
| `RXRSP-OPCODE-EXTENSION` | `io_out_bits_opcode`（5） | `io_in_respInfo_chiOpcode`（7） | 输出 [4:0] 保留输入，[6:5] 固定为 `2'b00`。RTL 第 6、14、25 行。 |
| `RXRSP-SRCID` | `io_out_bits_srcID`（11） | `io_in_respInfo_srcID`（11） | 原宽转发来源标识。RTL 第 4、15、26 行。 |
| `RXRSP-DBID` | `io_out_bits_dbID`（12） | `io_in_respInfo_dbID`（12） | 原宽转发 DBID。RTL 第 9、16、27 行。 |
| `RXRSP-RESP` | `io_out_bits_resp`（3） | `io_in_respInfo_resp`（3） | 原宽转发响应状态位。RTL 第 8、17、28 行。 |
| `RXRSP-PCRDTYPE` | `io_out_bits_pCrdType`（4） | `io_in_respInfo_pCrdType`（4） | 原宽转发信贷类型位。RTL 第 10、18、29 行。 |
| `RXRSP-RESPERR` | `io_out_bits_respErr`（2） | `io_in_respInfo_respErr`（2） | 原宽转发响应错误位。RTL 第 7、19、30 行。 |
| `RXRSP-TRACETAG` | `io_out_bits_traceTag`（1） | `io_in_respInfo_traceTag`（1） | 原宽转发跟踪标志。RTL 第 11、20、31 行。 |

RTL 第 2–32 行只有端口声明和连续赋值。观察条件是输入改变后等待组合输出稳定。在同一组输入下读取有效位和全部出口字段，无需等时钟沿，也无跨拍存储。此切点无时钟、复位、ready、取消端口或内部状态。复位生效、背压、接受握手、取消、排队和提交在此叶块不适用。组合稳定是观察条件，实际传播延迟及父级采样边沿没有从该 RTL 确定。

`io_out_valid=0` 时，`io_in_valid=0`，各字段仍随各自输入组合更新。物理可读性与协议有效性分别记录。有效位为 1 同样只证明该位被转发。端口可施加各自位宽内的任意二进制模式，包括保留编码候选、跨字段任意组合和仅改变 TxnID 高位的刺激。这些模式可用于观察接线，其生产可达性、保留编码处置、无效期间的约束和连续响应条件须由生产端合同确定。

`TxnID[11:8]` 仅在入口 12 位端口可见，出口没有独立 TxnID 或高位旁路。固定其余输入且仅改变这四位，所有出口均不变。具有相同低八位的不同 12 位模式在此叶块输出相同的 `mshrId`，因此无法从该口恢复完整身份，也无法判断该别名在合法在途响应中是否可达。Opcode 则保留入口全部五位，固定为零的输出 [6:5] 既不编码新信息，也无法据此确认下游只需要五位。

`workspace.json` 的 `binding` 将 `rxrsp` 绑定到 L2 slice，并登记样本实例和直接父级 `Slice`、`Slice_1`、`Slice_2`、`Slice_3`。锁定闭包只有叶块生成 RTL。可直接追踪的写入链是各 `io_out_*` 经连续赋值至相应 `io_in_*`，上游实际驱动模块、下游字段读者和采样点仍需同基线源码或接口交接资料确认。待确认项使用与下方 YAML 相同的 ID。

| OPEN 要求 ID | 责任与待确认规则 | 关闭所需材料和动作 |
|---|---|---|
| `RXRSP-PROTOCOL-LEGALITY` | CHI 接口负责人和上游 RSP 生产端负责本配置的合法 opcode、合法字段组合及保留编码约束。 | 取得适用的独立 CHI RSP 条款、配置绑定与生产端发射合同，逐条确定可发编码和合法前态。 |
| `RXRSP-IDENTITY-CONTRACT` | L2 接口及 MSHR 分配/匹配负责人需确定 12 位 TxnID 的编码、归属、在途复用与别名规则，以及匹配所需位数。 | 取得生产端分配规则和 slice/MSHR 匹配合同，对照同低位的在途事务能否并存，并定位高位或等价上下文的实际承接观察点。 |
| `RXRSP-FIELD-SEMANTICS` | 协议及下游字段消费者需确定各 opcode 下 SrcID、DBID、Resp、PCrdType、RespErr、TraceTag 的有效条件、错误/信贷语义和消费字段精度。 | 取得独立字段有效性表和消费者读字段合同，逐项确认何时有定义、所需位数及其实际读点。 |
| `RXRSP-PRODUCER-VALID` | 外侧响应生产端与 slice 集成负责人需确定 valid 的发射、保持、无效期间约束以及连续响应的合法条件。 | 取得同基线发射与采样合同并定位生产端输出及 slice 的实际采样点，再划定合法响应历史。 |
| `RXRSP-CONSUMER-COMPLETION` | Slice 集成、MSHR 和信贷消费者负责定义实际消费、路由和完成条件，包括适用的错误、信贷及生命周期副作用。 | 取得独立消费者合同，定位匹配、路由、信贷更新及完成的观察点，再在集成层核对相应责任。 |

仅凭本切点可描述当前输入到输出的值关系。响应产生与编码归上游，实际消费及端到端义务在 slice 和下游。配置或基线改变时应复核端口形状、位映射及交接合同。

## 来源与主要风险

`UTProject inspect` 和生成的输入盘点确认 `derive` 模式，登记的独立规格文件集合为空。启动时的 `INPUT-PROVENANCE.md`、`INPUT-PROVENANCE.json` 和 `inputs/context/` 提供版本、派工、历史骨架与绑定信息。保留有来源的稳定模块标识。上下文设计及验证草稿未给出可继承的独立行为要求 ID。草稿中的 `public-e716c7658` 样本参数及参数变体属于该历史样本。旧 Excel 与退役 RTL2Spec 任务 `task-000034` 的结论不计入当前证据。

- **事务身份。** 输入高四位在这个出口不可见。合法 TxnID 编码、MSHR 归属、低八位复用和可能的别名条件保持 OPEN。由 L2 接口负责人提供同基线的生产端分配规则与下游匹配合同后复核。
- **响应编码与字段。** Opcode 扩展、字段连线及有效指示只作为观察，作为预期规则时仍属推断。合法 opcode、各响应类型下的字段有效条件、错误与信用语义保持 OPEN。由协议及接口负责人提供适用于本配置的独立条款后复核。
- **采样与完成。** 合法历史、无效拍约束、下游消费及跨层完成保证保持 OPEN。需要同基线接口合同和消费者证据确定适用范围。字段在端口可见与端到端义务完成分别核对。

下方 YAML 为本主规格首次分配候选要求 ID。`inferred` 的 `source` 指向当前 RTL 的赋值，作为实现观察和后续核对线索。`open` 的 `source` 标识缺少的合同，这些规则及相关硬件正确性仍待独立证据。当前没有 `confirmed` 要求。标为 `confirmed` 需要本次启动提供、字节保持不变且适用的独立输入。缺失材料由对应负责人提供本地来源，经操作者重新启动登记后核对适用性，再更新依据状态。

## 行为族与来源归属

| 行为族 | 候选行为或跨层义务 | 来源与状态 | 关联要求 |
|---|---|---|---|
| `RXRSP-G-VALID` | 交接响应有效指示 | RTL 第 23 行，inferred | `RXRSP-VALID` |
| `RXRSP-G-VISIBLE-IDENTITY` | 向 slice 提供可见的响应身份 | RTL 第 24 行，inferred | `RXRSP-MSHR-PROJECTION` |
| `RXRSP-G-OPCODE-FORMAT` | 转换响应操作码表示 | RTL 第 25 行，inferred | `RXRSP-OPCODE-EXTENSION` |
| `RXRSP-G-RESPONSE-FIELDS` | 按原宽交接来源、缓冲标识、状态、信贷、错误和跟踪信息 | RTL 第 26–31 行，inferred | `RXRSP-SRCID`、`RXRSP-DBID`、`RXRSP-RESP`、`RXRSP-PCRDTYPE`、`RXRSP-RESPERR`、`RXRSP-TRACETAG` |
| `RXRSP-G-PRODUCER-ADMISSION` | 发射合法响应与有效历史 | 缺适用的 CHI 条款、生产端发射和 slice 采样合同，OPEN | `RXRSP-PROTOCOL-LEGALITY`、`RXRSP-PRODUCER-VALID` |
| `RXRSP-G-IDENTITY-OWNERSHIP` | 分配在途身份并匹配响应 | 缺 TxnID 分配及 slice/MSHR 匹配合同，OPEN | `RXRSP-IDENTITY-CONTRACT` |
| `RXRSP-G-CONSUMER-HANDOFF` | 按响应类型解释字段、路由并结清事务义务 | 缺字段有效性和消费者读点、路由及终态合同，OPEN | `RXRSP-FIELD-SEMANTICS`、`RXRSP-CONSUMER-COMPLETION` |

从九个入口和九个出口反查，上述四个叶块行为族覆盖锁定 RTL 中全部可见赋值。所有既有要求均有显式归属。协议允许发射哪些响应、保留码和字段组合如何分类、哪些 valid 历史可达、同低位身份能否并存、各字段何时有定义，以及具体消费者与完成路径均待独立来源分类。未分类内容分别沿表中五条 OPEN 要求追踪。启动清单和历史草稿只支持版本及层次绑定。

## 可观察功能点与拟检查

上表逐个出口定义九项可独立判定的叶块候选功能点。位宽匹配的稳定二进制模式是叶块接线观察的前提。合法编码、字段组合和发射历史待生产端合同确定，在途身份及下游消费前态还需相应的分配与消费者合同。叶块拟检查按输入快照对照组合稳定后的输出。同一快照的字段始终使用各自入端口的原始位值。两个 valid 电平下的字段变化可用来区分候选接线和错误门控。无效期可见位的改变不代表产生一条响应。

身份功能点的输出是八位 `mshrId` 视图。高四位不参与该投影这一候选性质可以用成对输入判断，实际在途匹配仍需要观察 slice/MSHR。操作码功能点的可比较结果是完整七位表示，合法编码和下游解释仍待核对。六个同宽字段各有独立比较项，字段有效性、错误、信贷或跟踪副作用的期望由其消费者合同确定。

检查点 `RXRSP-CP-*` 对应原有要求 ID。叶块检查保存驱动端预先确定的输入作为参考，待组合稳定后一次采集同组输入及九个出口。预期从输入记录与候选关系计算，与 DUT 输出分开。观察面来自已锁定的生成端口和连续赋值，包装后的实际采样留待环境阶段复核。当前独立规格集合为空，候选关系的比较只能检验端口接线与该候选是否相符。组合采样完成时结清该组端口比较，实际消费义务仍按合同在集成层对账。

按已登记的 slice 层次核对，当前只定位了叶块写者与对应的组合出口。三项观察限制仍需交接：

- `RXRSP-IDENTITY-CONTRACT`。12 位入口和 8 位出口可分别观察，高四位在此出口没有对应信号。MSHR 所需精度待明，实际匹配及等价上下文承接需要分配与匹配合同和对应读点共同确认。
- `RXRSP-FIELD-SEMANTICS`。六个字段有同宽出口，协议定义位、有效条件和消费者实际读位待明。由协议及消费者负责人补齐有效性表和读点，判断相应字段是否按适用条件消费。
- `RXRSP-CONSUMER-COMPLETION`。本切点没有接收、路由或完成指示。slice、MSHR 和信贷消费者的接收事件、终态及副作用须按独立合同定位和核对。

`RXRSP-PROTOCOL-LEGALITY` 和 `RXRSP-PRODUCER-VALID` 先约束生产可达的输入类别和历史。任意位型、无效期字段变化以及仅改变 TxnID 高位的成对输入按端口观察记录。合法响应与完成性判断待获得配置适用的条款、实际生产端证据及消费者合同时执行。

## 来源逐行审阅与规格复核

本次输入盘点为 `derive`，`documents: {}`、`document_paths: []`。没有已登记的独立原始规格或可逐物理行映射的文本来源，工作流跳过 3.4.1。生成 RTL 的行号保留在候选关系的实现引用中。启动清单、工程草稿和退役任务只提供绑定或历史上下文。若取得适用的独立原始规格，应由操作者重新启动并登记，再逐物理行复核及映射。

| 复核对象 | 对照与结论 |
|---|---|
| 有效指示 | RTL 第 23 行只转发电平。`RXRSP-CP-VALID` 覆盖两个电平及稳定快照间变化。`RXRSP-CP-PRODUCER-VALID` 单独约束生产端发射历史和消费者采样。 |
| 可见身份 | RTL 第 24 行只读取入口低八位。`RXRSP-CP-MSHR-PROJECTION` 对照低位并配对探察高位影响。`RXRSP-CP-IDENTITY-CONTRACT` 保留完整在途身份、别名许可和匹配精度。 |
| 操作码表示 | RTL 第 25 行的低五位与固定高两位在 `RXRSP-CP-OPCODE-EXTENSION` 分别比较。`RXRSP-CP-PROTOCOL-LEGALITY` 等待适用协议及生产端许可。 |
| 六个响应字段 | RTL 第 26–31 行分别写 SrcID、DBID、Resp、PCrdType、RespErr、TraceTag。六项检查逐个比较完整声明宽度。`RXRSP-CP-FIELD-SEMANTICS` 追踪独立有效条件及读点。 |
| 消费与完成 | 样本层次已绑定到 slice，闭包只含本叶块。`RXRSP-CP-CONSUMER-COMPLETION` 保留实际消费者路径、身份、适用副作用和终态。 |

7 个行为族中，4 个归属叶块可观测关系，3 个记录跨层义务。9 项 inferred、5 项 OPEN 各有一个行为归属和一个对应检查点。复核明确了生产合法域的合同边界，并将身份表述限定为可见的 `mshrId` 视图。当前没有 confirmed 要求。该复核用于设计工件验收，计划内用例尚待执行。

## 覆盖目标与退出约定

- 原生覆盖按 `COVERAGE-POLICY.json` 和启动配置执行，line **99%**、branch **99%**、toggle **90%**。缺口逐项区分缺要求、缺用例、缺观察和有依据的不适用。
- 功能覆盖中每个正权重 group、point、cross 默认目标 **100%**。验证合同明确声明的不同目标是唯一例外。必验场景执行和缺口审查继续适用。
- 工作流交付按已启用阶段的 Checker 验收。最终报告分别列出构建、冒烟、功能和覆盖证据，按实际结果披露 FAIL、ERROR、UNCERTAIN、独立依据 OPEN 与证据缺口，并绑定当前配置、原生构建、真实 nodeid、实际种子和对应运行记录。残余需写明影响、承接人与关闭条件，保留真实失败及归因。
- 硬件通过需要适用的必验场景实际到达并由独立判据检查，完成义务有证据，覆盖达到已定目标，且没有阻塞验收的真实失败或必验缺口。报告可以如实交付仍有 FAIL 或 INCOMPLETE 的范围，残余登记本身不产生硬件通过结论。本阶段形成输入、范围约定和静态功能理解，运行与硬件结论留待同轮签名证据。

```yaml
kind: design
dut: rxrsp
behavior_groups:
  - id: RXRSP-G-VALID
    behavior: 随入口有效指示更新叶块出口指示
    source: inputs/rtl/RXRSP.sv#L23
    responsibility: RXRSP 组合传递有效位。发射许可和 slice 采样由生产端与集成层承接。
    requirements: [RXRSP-VALID]
  - id: RXRSP-G-VISIBLE-IDENTITY
    behavior: 把外侧响应身份投影到本层可见的八位 mshrId 视图
    source: inputs/rtl/RXRSP.sv#L24
    responsibility: RXRSP 提供低八位视图。完整身份分配及路由由生产端与 slice/MSHR 承接。
    requirements: [RXRSP-MSHR-PROJECTION]
  - id: RXRSP-G-OPCODE-FORMAT
    behavior: 把外侧响应操作码表示转换为下游视图
    source: inputs/rtl/RXRSP.sv#L25
    responsibility: RXRSP 保留五位并补零。CHI 编码许可及下游译码由接口与消费者承接。
    requirements: [RXRSP-OPCODE-EXTENSION]
  - id: RXRSP-G-RESPONSE-FIELDS
    behavior: 将响应附带的来源、缓冲标识、状态、信贷、错误和跟踪信息交给下游视图
    source: inputs/rtl/RXRSP.sv#L26-L31
    responsibility: RXRSP 按原宽交接六个字段。各字段何时有定义和如何使用由协议及消费者承接。
    requirements: [RXRSP-SRCID, RXRSP-DBID, RXRSP-RESP, RXRSP-PCRDTYPE, RXRSP-RESPERR, RXRSP-TRACETAG]
  - id: RXRSP-G-PRODUCER-ADMISSION
    behavior: 形成当前配置允许发出的响应编码、字段组合与有效历史
    source: pending-chi-rsp-profile-and-rsp-producer-contracts
    responsibility: CHI 接口、上游 RSP 生产端和 slice 集成负责人确定可发域及采样关系。叶块只暴露位模式和有效指示。
    requirements: [RXRSP-PROTOCOL-LEGALITY, RXRSP-PRODUCER-VALID]
  - id: RXRSP-G-IDENTITY-OWNERSHIP
    behavior: 分配并匹配当前响应对应的在途身份
    source: pending-l2-txnid-allocation-and-mshr-match-contract
    responsibility: 生产端分配 TxnID，slice/MSHR 承接匹配。高四位或等价上下文的承接路径仍待证。
    requirements: [RXRSP-IDENTITY-CONTRACT]
  - id: RXRSP-G-CONSUMER-HANDOFF
    behavior: 按响应类别解释字段、选择消费者并结清对应义务
    source: pending-chi-field-validity-and-slice-consumer-contracts
    responsibility: 协议负责人确定字段语义，slice/MSHR 与信贷消费者承接路由、状态更新和完成。实际读点与终态尚待定位。
    requirements: [RXRSP-FIELD-SEMANTICS, RXRSP-CONSUMER-COMPLETION]
requirements:
  - id: RXRSP-VALID
    statement: 响应有效指示组合透传，入口 0 和 1 分别得到出口 0 和 1。
    precondition: 驱动 1 位 io_out_valid 的任一二进制电平。合法发射规则见 RXRSP-PRODUCER-VALID。
    observation: 同一组稳定输入下读 1 位 io_in_valid。
    timing: 输入变化后在组合结果稳定时观察，无采样边沿或跨拍延迟义务。
    source: inputs/rtl/RXRSP.sv#L23
    basis: inferred
    next_action: 取得生产端及 slice 的有效指示合同，核对极性、采样条件与用途。
  - id: RXRSP-MSHR-PROJECTION
    statement: 叶块将 12 位 TxnID 的低八位映射到 8 位 mshrId，其余四位不影响叶块输出。
    precondition: 驱动 12 位 io_out_bits_txnID，组合观察适用于两个 valid 电平。协议身份适用域见 RXRSP-IDENTITY-CONTRACT。
    observation: 对照 io_out_bits_txnID[7:0] 与 io_in_mshrId[7:0]。保持其余输入不变时，入口高四位的变化在出口不可见。
    timing: 输入变化后在组合结果稳定时观察，无采样边沿或跨拍延迟义务。
    source: inputs/rtl/RXRSP.sv#L24
    basis: inferred
    next_action: 向 L2 接口及 MSHR 负责人核对分配、匹配所需精度和高位承接合同，再确定该投影的适用域。
  - id: RXRSP-OPCODE-EXTENSION
    statement: 响应 opcode 从 5 位零扩展为 7 位，保留低五位并将输出 [6:5] 固定为零。
    precondition: 驱动 5 位 io_out_bits_opcode，组合观察适用于两个 valid 电平。合法编码见 RXRSP-PROTOCOL-LEGALITY。
    observation: 读取 io_in_respInfo_chiOpcode[6:0]，分别核对 [4:0] 与 [6:5]，可观察输入最高位为 0 或 1 时的扩展。
    timing: 输入变化后在组合结果稳定时观察，无采样边沿或跨拍延迟义务。
    source: inputs/rtl/RXRSP.sv#L25
    basis: inferred
    next_action: 与 CHI 接口和下游译码合同核对 5 位可发编码、7 位消费域及高两位的定义。
  - id: RXRSP-SRCID
    statement: 在响应视图中原宽转发 11 位 来源标识。
    precondition: 驱动 11 位 io_out_bits_srcID，组合观察适用于两个 valid 电平。字段有效条件见 RXRSP-FIELD-SEMANTICS。
    observation: 同一组稳定输入下读取 11 位 io_in_respInfo_srcID，逐位对照同宽输入。
    timing: 输入变化后在组合结果稳定时观察，无采样边沿或跨拍延迟义务。
    source: inputs/rtl/RXRSP.sv#L26
    basis: inferred
    next_action: 从独立 SrcID 字段定义及对应消费者读字段合同核对合法消费场合和来源身份所需宽度。
  - id: RXRSP-DBID
    statement: 在响应视图中原宽转发 12 位 DBID。
    precondition: 驱动 12 位 io_out_bits_dbID，组合观察适用于两个 valid 电平。字段有效条件见 RXRSP-FIELD-SEMANTICS。
    observation: 同一组稳定输入下读取 12 位 io_in_respInfo_dbID，逐位对照同宽输入。
    timing: 输入变化后在组合结果稳定时观察，无采样边沿或跨拍延迟义务。
    source: inputs/rtl/RXRSP.sv#L27
    basis: inferred
    next_action: 从独立 DBID 字段定义及对应消费者读字段合同核对哪些合法响应携带 DBID 及下游所需宽度。
  - id: RXRSP-RESP
    statement: 在响应视图中原宽转发 3 位 响应状态位。
    precondition: 驱动 3 位 io_out_bits_resp，组合观察适用于两个 valid 电平。字段有效条件见 RXRSP-FIELD-SEMANTICS。
    observation: 同一组稳定输入下读取 3 位 io_in_respInfo_resp，逐位对照同宽输入。
    timing: 输入变化后在组合结果稳定时观察，无采样边沿或跨拍延迟义务。
    source: inputs/rtl/RXRSP.sv#L28
    basis: inferred
    next_action: 从独立 Resp 字段定义及对应消费者读字段合同核对响应状态的适用编码及下游使用条件。
  - id: RXRSP-PCRDTYPE
    statement: 在响应视图中原宽转发 4 位 信贷类型位。
    precondition: 驱动 4 位 io_out_bits_pCrdType，组合观察适用于两个 valid 电平。字段有效条件见 RXRSP-FIELD-SEMANTICS。
    observation: 同一组稳定输入下读取 4 位 io_in_respInfo_pCrdType，逐位对照同宽输入。
    timing: 输入变化后在组合结果稳定时观察，无采样边沿或跨拍延迟义务。
    source: inputs/rtl/RXRSP.sv#L29
    basis: inferred
    next_action: 从独立 PCrdType 字段定义及对应消费者读字段合同核对信贷类型的解释条件与消费者所需宽度。
  - id: RXRSP-RESPERR
    statement: 在响应视图中原宽转发 2 位 响应错误位。
    precondition: 驱动 2 位 io_out_bits_respErr，组合观察适用于两个 valid 电平。字段有效条件见 RXRSP-FIELD-SEMANTICS。
    observation: 同一组稳定输入下读取 2 位 io_in_respInfo_respErr，逐位对照同宽输入。
    timing: 输入变化后在组合结果稳定时观察，无采样边沿或跨拍延迟义务。
    source: inputs/rtl/RXRSP.sv#L30
    basis: inferred
    next_action: 从独立 RespErr 字段定义及对应消费者读字段合同核对错误字段的适用响应及下游使用条件。
  - id: RXRSP-TRACETAG
    statement: 在响应视图中原宽转发 1 位 跟踪标志。
    precondition: 驱动 1 位 io_out_bits_traceTag，组合观察适用于两个 valid 电平。字段有效条件见 RXRSP-FIELD-SEMANTICS。
    observation: 同一组稳定输入下读取 1 位 io_in_respInfo_traceTag，逐位对照同宽输入。
    timing: 输入变化后在组合结果稳定时观察，无采样边沿或跨拍延迟义务。
    source: inputs/rtl/RXRSP.sv#L31
    basis: inferred
    next_action: 从独立 TraceTag 字段定义及对应消费者读字段合同核对跟踪标志的有效条件与读取用途。
  - id: RXRSP-PROTOCOL-LEGALITY
    statement: 本配置的 CHI 响应合法 opcode、保留编码处置及字段组合约束待确定。
    precondition: 上游拟在当前配置发出 RSP，候选编码和上下文的协议许可尚待核对。
    observation: 入口 5 位 opcode 与响应字段可读，出口 7 位 opcode 的高两位固定为零。叶块无编码许可指示。
    timing: 编码适用的发射及消费时机由接口合同确定。
    source: pending-chi-rsp-profile-and-producer-contract
    basis: open
    next_action: 由 CHI 接口负责人及 RSP 生产端提供适用的独立协议条款、配置绑定和发射合同，核对合法及保留编码、字段组合与发射前态。
  - id: RXRSP-IDENTITY-CONTRACT
    statement: 12 位 TxnID 的身份分配、归属、在途复用与别名规则，以及下游匹配所需的身份精度待确定。
    precondition: 上游发出带 TxnID 的响应且下游需要匹配在途事务。具体合法编码和在途前态待分配合同确认。
    observation: 入口可见全部 12 位。出口 mshrId 只有低 8 位，固定其余输入时不同高四位产生相同输出。真实匹配和高位承接须观察 slice/MSHR。
    timing: 分配、复用、匹配与释放的先后和有效期由生产端及消费者合同确定。
    source: pending-l2-txnid-allocation-and-mshr-match-contract
    basis: open
    next_action: 由 L2 接口及 MSHR 分配/匹配负责人提供独立分配和匹配合同，核对同低位身份是否可同时在途及正确匹配所需位数，并定位高位或等价上下文的承接点。
  - id: RXRSP-FIELD-SEMANTICS
    statement: 各响应 opcode 下六个转发字段的有效条件、消费精度及状态、错误、信贷等语义待确定。
    precondition: 合法响应进入且 opcode 和上下文满足相应字段的使用条件。具体条件待证。
    observation: 叶块出口可观察字段各自的位模式，字段是否有定义及其实际读点须与独立定义和消费者读路径对照。
    timing: 字段解释和消费的有效相位由适用协议与下游合同确定。
    source: pending-chi-field-validity-and-consumer-read-contract
    basis: open
    next_action: 由 CHI 协议负责人及下游字段消费者提供独立字段有效性表和读字段合同，对照 SrcID、DBID、Resp、PCrdType、RespErr、TraceTag 的有效场合、位宽和用途。
  - id: RXRSP-PRODUCER-VALID
    statement: 上游 valid 发射、保持、无效期间的输入约束和连续响应条件待确定。
    precondition: 生产端准备发出响应、间隔为空闲或连续提供响应。合法发射和空闲规则待接口合同确认。
    observation: 叶块两侧的 valid 电平和可见字段可观察。生产端发射事件及 slice 采样条件需要集成层观察。
    timing: 生产端保持窗口、无效期间约束、连续响应及 slice 采样关系待确认。
    source: pending-rsp-producer-valid-and-slice-sampling-contract
    basis: open
    next_action: 由上游 RSP 生产端及 slice 集成负责人提供同基线发射、空闲和采样合同，定位实际驱动与采样点，划定合法输入历史。
  - id: RXRSP-CONSUMER-COMPLETION
    statement: Slice/MSHR 路由、匹配、消费和完成义务，以及适用的错误、信贷或生命周期副作用待确定。
    precondition: 合法响应到达并满足某个下游消费者的接收条件。具体匹配与消费前态待确认。
    observation: 叶块输出只有组合响应视图。实际消费、信贷更新、退休等终态的观察点须在 slice 或下游定位。
    timing: 适用的消费时机、完成时限及重复或丢失判断待消费者合同确定。
    source: pending-slice-mshr-and-credit-consumer-contract
    basis: open
    next_action: 由 slice 集成、MSHR 与信贷消费者负责人提供同基线独立消费和完成合同，定位匹配、路由与终态的观察点，按合同在集成层核对。
checkpoints:
  - id: RXRSP-CP-VALID
    requirement: RXRSP-VALID
    stimulus: 在叶块端口位宽内固定其余字段，构造首次稳定快照及 0→1、1→0 的连续稳定快照。生产端保持与连续响应许可待 RXRSP-PRODUCER-VALID 确认。
    observation: 在组合稳定后记录 io_out_valid、io_in_valid 和同次响应字段快照。有效位采样无需时钟。
    comparison: 每个出口有效位必须等于本次保存的入口有效位。两个电平和转移区分固定值、取反以及沿用上一样本。
    completion: 每次驱动后组合稳定并取得完整快照，所有计划样本各自完成比较。此处记录叶块观察结清，接受、路由及终态由消费者合同规定。
    oracle: 样本驱动前保存的原始输入和该 inferred 要求定义的候选关系。锁定 RTL 定位赋值，独立接口规格仍缺。
  - id: RXRSP-CP-MSHR-PROJECTION
    requirement: RXRSP-MSHR-PROJECTION
    stimulus: 在 valid 为 0 和 1 的叶块端口域中，保持其余字段固定。让低字节各位独立变化，再固定非零低字节、逐一改变 TxnID[11:8] 四位。协议许可及同时在途前态待 RXRSP-IDENTITY-CONTRACT 确认。
    observation: 每个输入稳定后记录完整 io_out_bits_txnID、io_in_mshrId 的八位及当次全部出口。高位对照只改变入口高四位。
    comparison: 以驱动前保存的低字节逐位对照 mshrId。区分错切片、低位重排和截幅。仅改变任一高位的成对样本应有相同完整出口，用于识别高位串入；出口不补零重构 TxnID。
    completion: 每次驱动后组合稳定并取得完整快照，所有计划样本各自完成比较。此处记录叶块观察结清，接受、路由及终态由消费者合同规定。 该观测不提供完整身份匹配证据。
    oracle: 样本驱动前保存的原始输入和该 inferred 要求定义的候选关系。锁定 RTL 定位赋值，独立接口规格仍缺。 高位承接和低八位足够性需要独立的分配及消费者匹配合同。
  - id: RXRSP-CP-OPCODE-EXTENSION
    requirement: RXRSP-OPCODE-EXTENSION
    stimulus: 在两个 valid 电平下施加五位端口模式，使每位独立改变，包含 bit 4 为 1 的样本。保留编码及真实可发范围待 RXRSP-PROTOCOL-LEGALITY 确认。
    observation: 组合稳定后一次记录 io_out_bits_opcode 五位与 io_in_respInfo_chiOpcode 七位。
    comparison: 低五位逐位对照输入，高两位逐位核对为零。bit 4 为 1 区分零扩展与符号扩展，其余独立变化区分移位、错位及截断。
    completion: 每次驱动后组合稳定并取得完整快照，所有计划样本各自完成比较。此处记录叶块观察结清，接受、路由及终态由消费者合同规定。
    oracle: 样本驱动前保存的原始输入和该 inferred 要求定义的候选关系。锁定 RTL 定位赋值，独立接口规格仍缺。 生产合法性与七位消费者译码需要 CHI RSP profile 和下游译码合同。
  - id: RXRSP-CP-SRCID
    requirement: RXRSP-SRCID
    stimulus: 在两个 valid 电平下用各位独立变化的模式使目标字段与可能误接的字段可以区分。SrcID 的协议有效条件见 RXRSP-FIELD-SEMANTICS，当前样本只满足叶块端口位宽。
    observation: 组合稳定后保存 11 位 io_in_respInfo_srcID、对应 io_out_bits_srcID 及本次 valid。
    comparison: 以预存 SrcID 入值对照完整 11 位出口，样本可区分SrcID 高位丢失、字段串接，并检查 valid=0 时错误门控。
    completion: 每次驱动后组合稳定并取得完整快照，所有计划样本各自完成比较。此处记录叶块观察结清，接受、路由及终态由消费者合同规定。
    oracle: 样本驱动前保存的原始输入和该 inferred 要求定义的候选关系。锁定 RTL 定位赋值，独立接口规格仍缺。
  - id: RXRSP-CP-DBID
    requirement: RXRSP-DBID
    stimulus: 在两个 valid 电平下用各位独立变化的模式使目标字段与可能误接的字段可以区分。DBID 的协议有效条件见 RXRSP-FIELD-SEMANTICS，当前样本只满足叶块端口位宽。
    observation: 组合稳定后保存 12 位 io_in_respInfo_dbID、对应 io_out_bits_dbID 及本次 valid。
    comparison: 以预存 DBID 入值对照完整 12 位出口，样本可区分DBID 高位丢失以及与 TxnID、SrcID 的串接，并检查 valid=0 时错误门控。
    completion: 每次驱动后组合稳定并取得完整快照，所有计划样本各自完成比较。此处记录叶块观察结清，接受、路由及终态由消费者合同规定。
    oracle: 样本驱动前保存的原始输入和该 inferred 要求定义的候选关系。锁定 RTL 定位赋值，独立接口规格仍缺。
  - id: RXRSP-CP-RESP
    requirement: RXRSP-RESP
    stimulus: 在两个 valid 电平下用各位独立变化的模式使目标字段与可能误接的字段可以区分。Resp 的协议有效条件见 RXRSP-FIELD-SEMANTICS，当前样本只满足叶块端口位宽。
    observation: 组合稳定后保存 3 位 io_in_respInfo_resp、对应 io_out_bits_resp 及本次 valid。
    comparison: 以预存 Resp 入值对照完整 3 位出口，样本可区分Resp 位交换以及与 RespErr 的串接，并检查 valid=0 时错误门控。
    completion: 每次驱动后组合稳定并取得完整快照，所有计划样本各自完成比较。此处记录叶块观察结清，接受、路由及终态由消费者合同规定。
    oracle: 样本驱动前保存的原始输入和该 inferred 要求定义的候选关系。锁定 RTL 定位赋值，独立接口规格仍缺。
  - id: RXRSP-CP-PCRDTYPE
    requirement: RXRSP-PCRDTYPE
    stimulus: 在两个 valid 电平下用各位独立变化的模式使目标字段与可能误接的字段可以区分。PCrdType 的协议有效条件见 RXRSP-FIELD-SEMANTICS，当前样本只满足叶块端口位宽。
    observation: 组合稳定后保存 4 位 io_in_respInfo_pCrdType、对应 io_out_bits_pCrdType 及本次 valid。
    comparison: 以预存 PCrdType 入值对照完整 4 位出口，样本可区分PCrdType 的高位裁剪及字段串接，并检查 valid=0 时错误门控。
    completion: 每次驱动后组合稳定并取得完整快照，所有计划样本各自完成比较。此处记录叶块观察结清，接受、路由及终态由消费者合同规定。
    oracle: 样本驱动前保存的原始输入和该 inferred 要求定义的候选关系。锁定 RTL 定位赋值，独立接口规格仍缺。
  - id: RXRSP-CP-RESPERR
    requirement: RXRSP-RESPERR
    stimulus: 在两个 valid 电平下用各位独立变化的模式使目标字段与可能误接的字段可以区分。RespErr 的协议有效条件见 RXRSP-FIELD-SEMANTICS，当前样本只满足叶块端口位宽。
    observation: 组合稳定后保存 2 位 io_in_respInfo_respErr、对应 io_out_bits_respErr 及本次 valid。
    comparison: 以预存 RespErr 入值对照完整 2 位出口，样本可区分RespErr 位交换以及与 Resp 的串接，并检查 valid=0 时错误门控。
    completion: 每次驱动后组合稳定并取得完整快照，所有计划样本各自完成比较。此处记录叶块观察结清，接受、路由及终态由消费者合同规定。
    oracle: 样本驱动前保存的原始输入和该 inferred 要求定义的候选关系。锁定 RTL 定位赋值，独立接口规格仍缺。
  - id: RXRSP-CP-TRACETAG
    requirement: RXRSP-TRACETAG
    stimulus: 在两个 valid 电平下分别设置 0 和 1，并令 TraceTag 与 valid 取相反值作为对照。TraceTag 的协议有效条件见 RXRSP-FIELD-SEMANTICS，当前样本只满足叶块端口位宽。
    observation: 组合稳定后保存 1 位 io_in_respInfo_traceTag、对应 io_out_bits_traceTag 及本次 valid。
    comparison: 以预存 TraceTag 入值对照完整 1 位出口，样本可区分TraceTag 固定值、反相及与 valid 的串接，并检查 valid=0 时错误门控。
    completion: 每次驱动后组合稳定并取得完整快照，所有计划样本各自完成比较。此处记录叶块观察结清，接受、路由及终态由消费者合同规定。
    oracle: 样本驱动前保存的原始输入和该 inferred 要求定义的候选关系。锁定 RTL 定位赋值，独立接口规格仍缺。
  - id: RXRSP-CP-PROTOCOL-LEGALITY
    requirement: RXRSP-PROTOCOL-LEGALITY
    stimulus: 取得本配置适用的 CHI RSP 条款、配置绑定与生产端发射合同后，构造满足发射前态的各类许可响应。保留编码只按合同许可构造边界或受控负对照。
    observation: 在合同规定的发射/采样相位，记录实际生产端发出与叶块接到的 opcode、valid 和全部字段组合。实际生产端观察点待定位。
    comparison: 按独立编码表和发射条件区分允许发射、保留及不满足前态的组合。仅看到五位输入和七位出口相符无法判定协议许可。
    completion: 逐项对账计划类别与实际发射/接收观察及许可判定。当前缺独立依据，开放待验。
    oracle: 缺适用 CHI RSP 条款、配置绑定与生产端合同，由 CHI 接口负责人和 RSP 生产端补齐。
  - id: RXRSP-CP-IDENTITY-CONTRACT
    requirement: RXRSP-IDENTITY-CONTRACT
    stimulus: 合同确认后从实际分配记录构造有已知归属的在途响应。检查同低位、异高位是否可同时在途，按合同选取可达对照或核对分配约束。
    observation: 对齐分配、发射、slice/MSHR 匹配和释放的合同相位。收集完整输入 TxnID、八位出口、实际匹配目标以及高位或等价上下文的读点。
    comparison: 以独立分配身份及合同指定目标对照真实目标，区分别名导致的错匹配与合同允许的低位共享。相同 mshrId 无法区分两个完整输入身份。
    completion: 按身份对账适用的匹配及释放义务，证明每个被要求区分的身份不会错交或互相结清。当前缺观察点与合同。
    oracle: 缺完整 TxnID 分配/复用和 MSHR 消费精度合同，由 L2 接口与 MSHR 分配和匹配负责人补齐。
  - id: RXRSP-CP-FIELD-SEMANTICS
    requirement: RXRSP-FIELD-SEMANTICS
    stimulus: 依据适用条款为六个字段各安排满足有效条件的响应，以及合同允许的未定义或跳过消费对照。需要合法 opcode、字段组合及相应消费前态。
    observation: 在合同所规定的发射和读取相位对齐 opcode、字段值及实际读使能和读位宽。记录 SrcID、DBID、Resp、PCrdType、RespErr、TraceTag 各自的消费。
    comparison: 按独立有效性与读取表逐字段核对语义和所需位精度。区分应读时漏读及合同禁止时误读，保留合同未约束的组合。
    completion: 逐字段对账合同要求的消费及禁止副作用，连到对应消费者观察。当前缺字段有效性及消费定义。
    oracle: 缺独立逐 opcode 字段有效性表和下游实际读点合同，由 CHI 协议负责人及相应消费者补齐。
  - id: RXRSP-CP-PRODUCER-VALID
    requirement: RXRSP-PRODUCER-VALID
    stimulus: 按已确认的发射保持、合法空闲和连续响应前态构造有可区分字段的集成输入历史。
    observation: 按生产端及 slice 合同定位有效窗口和实际采样相位，对齐生产端发射、io_out_valid、io_in_valid、字段快照及 slice 采样事件。
    comparison: 按独立时序合同逐事件比对使用的 valid 和字段，区分合法连续响应、漏采、错相位与空闲误采。
    completion: 对账所有实际发射及合同规定的对应采样，核对空闲期约束。当前尚无合法历史及采样窗口的独立定义。
    oracle: 缺同基线的生产端发射、空闲规则与 slice 有效采样合同，由上游 RSP 生产端及 slice 集成负责人补齐。
  - id: RXRSP-CP-CONSUMER-COMPLETION
    requirement: RXRSP-CONSUMER-COMPLETION
    stimulus: 按消费者合同建立在途、路由和信贷前态。由生产端发出应交给特定消费者的可区分响应，按合同选择正常、错误和信贷路径。
    observation: 在消费者实际接收与终态相位记录可追踪身份、路由、接受、适用状态/信贷变化和完成。接收条件、观察点及限时待合同定位。
    comparison: 按独立消费者合同与输入事件账本比对真实目标和终态，按合同区分丢失、重复、错交及意外副作用。
    completion: 在合同规定的范围和时限内逐身份结清适用义务，同时核对禁止的额外状态变化。叶块有效位无法提供这些终态证据。
    oracle: 缺同基线的路由、消费、错误/信贷和完成合同，由 slice 集成、MSHR 与相关信贷消费者补齐。
```


## 既有规格记录

以下保留入库前的规格、基线观察及独立依据。旧状态描述属于其原记录，当前本轮交付及未闭环范围以正文和来源清单为准。

### RXRSP — Design spec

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

逻辑身份：`l2/rxrsp`；生成 top：`RXRSP`。

源码位置：`XSCache/src/main/scala/coupledL2/RXRSP.scala:27`。

实例样本：`XSTop.core_with_l2.l2top.inner_l2cache.slices_0.rxrsp`。

绑定样本为 `public-e716c7658 / DefaultConfig / 单核 / CHI E.b / OpenLLC`，含 `--fpga-platform --reset-gen`。父实例和源码位置登记在 workspace.json。

当前只确认设计身份、来源与切点；上面的接口、合法域和独立行为合同仍待评审。同名类型、参数复用或父级包含关系均不构成覆盖证据。
