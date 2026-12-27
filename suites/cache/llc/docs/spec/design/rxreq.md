# rxreq 设计规格

## public-9b0eeb0a5 增量合同

`DefaultConfig` · `RXREQ` · [来源、回归与未命中桶](../../../manifest/rxreq.json)

仅用已核实生产来源的请求计入协议域。普通流量在固定切片的握手沿分配本地请求号，低九位按接受次数回绕。地址位 7 至 6 确定切片号。为避免随机初值导致启动相位漂移，在向 Picker 注册时钟前先驱动低电平。保留初始化阶段的两次非边沿比较。

本次比对完整的 RTL 闭包，排除生成器首行版本注释后未发现字节差异。旧收据仍归属原基线，当前证据来自新构建。

## 原工程依据（task-000112）

以下保留原基线的合同、来源及结论边界。历史路径通过来源清单追溯。

本工作规格适用于 `public-292ba8ef6 / DefaultConfig` 的捕获闭包，记录功能与端口理解、行为归属、可观察功能点和检查计划。工程执行及验收证据按后续阶段采集。

## 当前 DUT、版本与工程入口

| 项目 | 本轮绑定 |
| --- | --- |
| 逻辑身份 | `llc/rxreq`（工作项 `dut:llc/rxreq`），模块 `M-538d5e65bba0`，RTL top `RXREQ` |
| 当前基线 | `public-292ba8ef6 / DefaultConfig`，XiangShan commit `292ba8ef6aa8095595a480d08030cbfbd1947259`，由派工、基线上下文和输入 provenance 共同定位 |
| 实际闭包 | `inputs/rtl/RXREQ.sv`，CIRCT firtool 1.149.0，单文件 138 行，SHA-256 `9426a94d8d866a7c59e0d11fcdee3b751fc4c04e6e49f1c2e122bc59ae55e085` |
| 登记配方 | `ucagent-ut.yaml` 使用上述文件和 top，无额外 HDL、include 目录、外加宏或参数覆盖，`timing: false`。原生冒烟已有定向记录，完整执行证据见 `OPEN-EXEC-01` |
| 实际 UT 入口 | `ut_project/workspace.json` 的 schema 2 将 `duts.rxreq` 映射到 `testbench: rxreq`，bench 为工程根。`pytest.ini` 的 `testpaths = tests` 与映射一致。工程已有 `env/__init__.py`、`conftest.py` 和 `tests/`。原生 API 用例的 fixture 修复与执行由各自阶段负责 |
| 实际规格入口 | `ut_project/docs/spec/design/rxreq.md` 与 `ut_project/docs/spec/verification/rxreq.md`，均来自工程映射和输入盘点 |

根 `ucv.json` 记录仓库侧 `RXREQ` / `RxreqDut`，根 `workspace.json` 记录 schema 2 的模块身份、Chisel 路径和仓库侧 `testbenches/rxreq/` 入口。该文件中 `public-e716c7658` 的 `XSTop.chi_openllc_opt.slices_0.rxreqUp`、`Slice_4` 父实例及行位属于 2026-11-16 的绑定观察。历史 spec 和 README 所述的生成选项、smoke 占位及旧 Excel 结果都按原基线解释。本轮执行入口以 `ut_project` 登记为准。

`ut_project/results/input_inventory.json` 的模式为 `provided`。本轮 `UTProject inspect` 返回的映射、四份输入的路径和 SHA-256 与现有清单逐项一致。`UTProject scaffold` 复用现有工程，保留 `workspace.json` 和 `pytest.ini`，创建文件数为零。三份登记资料为 RTL2Spec 设计稿、质量复核和 CHI 身份合同。`validation.json`、`semantic_review.json` 和 `inputs/context/` 提供来源核对与历史背景。盘点中 RTL 与 `INPUT-PROVENANCE.json`、`inputs/rtl2spec/validation.json` 的原始捕获摘要相符，CHI 文件摘要与 provenance 相符。设计稿、质量复核和 `semantic_review.json` 摘要与 validation 记录相符，validation 内记录的签名值与 provenance 相符。`Generic` 是 RTL2Spec 的解析标签，`DefaultConfig` 是本轮闭包的工程生成配置。RTL2Spec 验收覆盖文档、端口与源码证据的一致性，validation 中语义证明、仿真及形式化均为 `Unrun`。

接受输入的身份按 `INPUT-PROVENANCE.md`、`INPUT-PROVENANCE.json` 和输入清单核对。实际闭包与 `inputs/rtl2spec/evidence/RXREQ.sv` 的 SHA-256 相同。已复核 `validation.json` 所列九份工件的摘要，包括预处理视图、源码行映射及两份端口表。行映射将捕获时的 `inputs/RXREQ/RXREQ.sv` 第 1–138 行对应到当前 `inputs/rtl/RXREQ.sv` 的同号行。端口方向、名称、位宽和声明行逐项对照当前 RTL、`inputs/rtl2spec/evidence/ports.csv`、`ports.md` 及设计稿附录 A，结果一致。原生绑定及实际运行以受管原生运行回执为准。

## 叶级责任、参数与观察边界

RXREQ 将一个请求通道组合转接到一个任务通道。输出任务地址与字段基于当前请求，唯一状态是一份实例内共享的九位接受计数。叶级请求与响应缓存均为零槽位。顶层接口固定为 40 个无符号逻辑端口（19 入、21 出），没有可覆盖的顶层参数或运行时模式。

方向以 RXREQ 为基准，括号表示位宽。payload 缩写分别使用 `io_req_bits_` 和 `io_task_bits_` 前缀。声明见 `inputs/rtl/RXREQ.sv:46–87`。

| 接口 | 输入到 RXREQ | 从 RXREQ 输出 | 对端 |
| --- | --- | --- | --- |
| 控制 | `clock` (1)、`reset` (1) | 无 | 时钟与复位源。两侧交接取同一 `clock` 上升沿。高有效 `reset` 断言可离沿生效 |
| 请求握手 | `io_req_valid` (1) | `io_req_ready` (1) | RNXbar 经 Slice 侧提供 valid 与请求字段，并读取 ready |
| 任务握手 | `io_task_ready` (1) | `io_task_valid` (1) | RequestBuffer 入端提供 ready，读取 valid 与任务字段 |
| 地址 | `addr` (48) | `tag` (27)、`set` (13)、`bank` (2)、`off` (6) | 生产者提供字节地址，任务消费者读取四段 |
| 外部身份 | `tgtID` (11)、`srcID` (11)、`txnID` (12) | 同名同宽三字段 | 请求者提供外部 CHI 身份，任务消费者读取原值 |
| 内部身份 | 无 | `reqID` (12) | RXREQ 生成，RequestBuffer 接收，派发及生命周期由父级承接 |
| 其他 payload | `opcode` (7)、`size` (3)、`pCrdType` (4)、`order` (2)、`expCompAck`、`allowRetry`、`memAttr_allocate`、`memAttr_cacheable`、`memAttr_device`、`memAttr_ewa`、`snpAttr`（末七项各 1） | `chiOpcode` (7) 及其余同名同宽字段 | 生产者提供属性，任务消费者读取 |

下表记录捕获 RTL 可用于后续核对的实现观察。

| 观察项 | 固定参数与可观察关系 | 证据 |
| --- | --- | --- |
| 交接、空闲与背压 | `io_req_ready` 跟随 `io_task_ready`，`io_task_valid` 跟随 `io_req_valid`。复位低时，两端在共同上升沿分别按各自 valid && ready 记账。合格的接受在同沿一对一交接，连续就绪且有效时可每拍一笔，空闲和等待沿无交接 | `inputs/rtl/RXREQ.sv:46–87,116–117` |
| 地址 | 48 位地址的低六位是字节偏移 `off[5:0]`，其余按 `bank = addr[7:6]`、`set = addr[20:8]`、`tag = addr[47:21]` 分解（2/13/27 位）。四段须指向同一笔请求并可重建原地址 | `inputs/rtl/RXREQ.sv:56,68–71,118–121` |
| 任务字段 | `tgtID/srcID` 各 11 位，`txnID` 12 位，`opcode → chiOpcode` 7 位，`size` 3 位且独立于地址低位，`pCrdType` 4 位，`order` 2 位。还可观察 `allowRetry`、`expCompAck`、四个 `memAttr` 位和 `snpAttr` 的逐字段映射 | `inputs/rtl/RXREQ.sv:51–86,122–136` |
| 内部编号 | 12 位 `reqID = {1'b0, addr[7:6], 9 位序号}`。显式复位后序号从零起，接受沿使用更新前的值，普通接受后按模 512 递增，空闲和背压保持低九位。从零计第 512 笔携带 511，第 513 笔携带 0 | `inputs/rtl/RXREQ.sv:89–95,123` |
| 复位 | 高有效异步断言清低九位并优先于递增，释放本身无状态更新。复位高时握手、地址、任务字段和 reqID 的 bank 仍按当前输入组合传播。复位高的双线同高沿单独记为电气观察，产品交接资格待确认 | `inputs/rtl/RXREQ.sv:89–136` |

**独立身份依据**来自本轮提供的本地文件 `inputs/docs/rxreq-chi-identity.md` 的“协议规定与叶级职责”一节，引用 Arm IHI 0050E.b §2.5.1–2.5.2。叶级对同一已接受请求逐字段检查 TgtID、SrcID 和完整 12 位外部 TxnID。TgtID 标识目标，SrcID 标识来源。CHI 请求者在其 SrcID 作用域内用 TxnID 关联在途事务，通常等待旧事务的所需响应全部到达，或收到其 RetryAck 后方可复用同号。PrefetchTgt 的 TxnID 不适用，该例外只说明协议条款，当前配置的请求支持范围仍待确认。内部 reqID 属于叶实例的本地编号，用途和生命周期受父级接收与派发合同约束。

**实现观察**来自当前 RTL 和 RTL2Spec 的 P-ACCEPT、P-ADDRESS、P-ID、P-PAYLOAD，适用于捕获视图。结构比较可依据明确的输入、公开握手历史与复位事件建立预期。其余从实现推得的行为保留为候选（`inferred`），其中的产品合法域、生命周期与复位协作仍为 OPEN。验收用的 `confirmed` 依据须指向启动时提供并保持原字节的独立本地资料，适用范围以其条款为限。

## 集成责任与激励适用域

下列父级定位取自 `inputs/docs/rxreq-chi-identity.md` 的当前基线集成说明，并与 RTL2Spec 质量复核的来源限制对照。本轮单元验证 HDL 闭包仅含叶级。下文的独立接收回放对一笔普通请求观察到缓冲入端接受。更广的父级行为仍需对应集成证据。

| 层级 | 交接、责任与证据边界 |
| --- | --- |
| OpenLLC / RNXbar | `OpenLLC.sv:2026–2043,2639–2659,2752–2772,2865–2885,2978–2998` 定位四路到 `Slice_4` 的连接，`RNXbar.sv:650–652,713–715,776–778,839–841` 按地址 `[7:6]` 分流。按实例路由约束选择固定对应 bank。单叶扫四 bank 或跨 bank 序列用于隔离诊断 |
| RXREQ / RequestBuffer | `Slice_4.sv:1053–1093,1300–1356` 定位 task 到 `RequestBuffer_4.io_in` 及 ready 返回，`RequestBuffer_4.sv:255–276` 定位八项空位逻辑。叶级任务端的 fire 对应缓冲入端接受。缓冲占用及独立出端的出队由父级观察 |
| RequestArb | 独立接收缓冲出端并决定派发。`RequestArb_4.sv:516–531,555–570,620–662,835–836` 给出有效在途 reqID 的同号派发门控线索。旧项仍有效时同号新项可否到达缓冲、何时阻塞和派发、何时释放，需在父级按合法历史跟踪 |
| CHI 请求者及父级协作 | 请求者承担外部 TxnID 的分配、响应关联和复用时机。响应产生与返回、请求者消费、RetryAck、资源释放与复位代际需在父级及 CHI 对端分别观察。叶级没有响应、完成、取消、重放或在途查重接口 |

普通叶级激励从显式复位建立已知历史，提供已知两态输入，在上升沿前等待组合稳定，并在同一份沿前样本比较双端握手及任务 payload。沿后或离沿复位传播稳定后另取样，用于比较后继序号。普通沿按沿前 `(io_req_valid, io_task_ready)` 分类，`00`、`01` 是空闲，`10` 是等待，`11` 才记一次叶级交接。先分别从两侧握手信号形成事件并对账，再比较同一输入与输出快照。上升沿后的 `reqID[8:0]` 用于观察状态更新，已交接任务使用沿前编号。普通等待以生产者持续保持 valid 和完整 payload 为暂定激励约束，恢复场景由消费者明确提供 ready。组合电平在无效、等待和复位窗口可作结构观察。叶级无最终就绪或最大等待时限的独立保证。

复位比较在非零接受历史后覆盖离沿断言、复位保持跨上升沿、释放和首笔普通接受。捕获代码的条件初始化仅在保留初始化块且初始 reset 为高时将序号置零，随机赋值在无外加宏的证据视图中未启用（`inputs/rtl/RXREQ.sv:96–115`），因此测试以显式复位建立历史。沿间取样指数字逻辑传播稳定后的窗口，物理复位时序、四态和综合性质留待相应证据。

叶级能从 `io_task_bits_reqID[8:0]` 间接观察寄存器的编号后果（`RXREQ.sv:89–95,123`）。两侧外部身份逐位可读，地址四段重拼能覆盖全部 48 位。端口清单不含合法性或错误返回、缓冲占用与出队、派发和在途标志、响应消费与释放、取消/重放或复位代际。对应的判定和状态分别归入 `OPEN-DOMAIN-01`、`OPEN-REUSE-01` 和 `OPEN-RESET-01`，观察位置与关闭证据见下文。生产者实际保持或撤回许可由 `OPEN-STABLE-01` 跟踪。叶级观察可在父级合同确认后复用为交接证据。

全零、全一、单位置位、未知合法性的编码或属性组合、刻意破坏保持、四 bank 扫描和复位高同高沿均按隔离诊断使用。正常路由的固定 bank 只是产品合法域的一项前提，定向 `CK-CHI-IDENTITY` 的生产见证在下文只绑定一个完整向量及其首次分配历史。更广的 opcode、地址范围、对齐、属性组合及历史许可归 `OPEN-DOMAIN-01`。结构结果只支持对应端口性质。两态仿真范围也须与四态性质分别记录。

## 主要验证风险

- 双端采样相位不一致会造成漏接、重复记账，或把等待和父级派发误算成叶级交付。后续比较须逐笔对账，并在有放行前提的有界窗口内清点交付、缺失、重复与额外任务。
- 地址边界 5/6、7/8、20/21、最高位与命名字段易发生错位、裁剪或交叉连线。须逐段及逐字段检查，并用独立变化、重建与针对性错误对照验证比较器的区分能力。
- 将外部 TxnID、内部 reqID 和验证事务身份混用，会掩盖真重复或误报合法回卷。须覆盖等待和空闲对编号的影响、接受沿前后、模边界、固定 bank 与隔离跨 bank 的差异，并把父级同号安全留在对应观察层。
- 同拍复位与交接、离沿复位、释放后首笔存在不同状态和时序义务。复位前非零历史可区分异步清零与首笔自然为零。父级隔离和旧请求终态需要独立确认。
- 只检查 bin 命中、旧 PASS 或 RTL 同源预期会掩盖验证缺口。覆盖需关联有效观察，关键判定需对账独立来源、实际比较、完成义务和能识别代表性错误的对照。

## 开放项、承接层与关闭证据

| ID | 影响 | 承接与关闭条件 | 状态 |
| --- | --- | --- | --- |
| `OPEN-DOMAIN-01` | 产品合法请求集合及非法输入的接受、拒绝或应答义务未定。已有一笔普通读的输入适用性证据，范围见 `CK-CHI-IDENTITY` 定向见证 | OpenLLC 接口负责人及 CHI 请求者提供适用于该基线的 opcode、地址、对齐、属性及异常处置合同，再用合法和非法正反事务在实际接收、拒绝或应答点核对 | OPEN |
| `OPEN-STABLE-01` | 普通等待的保持、撤回许可及复位例外未确认，保持仅是当前正常激励的前提 | RNXbar / 上游生产者给出等待时序、保持与撤回规则及例外，并用当前基线的波形或已检查属性证明保持、接受和允许撤回 | OPEN |
| `OPEN-REUSE-01` | 叶级 sequence 回卷可观察，内部同号新旧项的安全复用及释放时机未证明 | RequestBuffer、RequestArb、响应消费和回收责任层给出身份与资源生存期合同。用合法历史在固定 bank 跨环回，使同号新项到达缓冲，在旧项有效时核对阻塞、释放后核对实际派发身份，并跟踪背压、响应消费及复位代际 | OPEN |
| `OPEN-RESET-01` | 复位高的同高沿如何隔离、已接收旧项是否取消或重放、复位释放后的身份代际未定 | 父级复位控制、Slice、RequestBuffer / RequestArb 及请求者共同明确断言和释放时序及每笔在途终态。用集成检查记录复位前后交接、旧项处置和恢复后首笔 | OPEN |
| `OPEN-EXEC-01` | [`rxreq-runs.json`](../../../manifest/rxreq.json) 登记原生冒烟与自检的定向记录，当前 `full` 为 `null`。定向身份用例的受管 API 原生签名运行、完整回归、覆盖与产品 Checker 证据仍待补齐 | 叶级 ToffeeUT 后续阶段提供登记配方的构建与冒烟记录、可执行独立判据和针对性对照、完整回归、覆盖与失败归因，绑定 RTL、构建、工具、实际种子和 nodeid。若需四态、综合、断言编译或 formal 信用，须有各自执行证据 | OPEN |

各项关闭须核对关闭证据的版本和适用范围。新增独立资料需由操作者纳入受控输入并重启以确认其身份。其余有依据的叶级规划可继续推进。

## 覆盖目标与退出约定

| 指标 | 门槛 |
| --- | --- |
| Native line | 99% |
| Native branch | 99% |
| Native toggle | 90% |
| 功能覆盖 | 每个正权重 group、point 和 cross 默认 100%，仅验证合同显式另设目标的项按该合同执行 |

目标来自 `COVERAGE-POLICY.json`（`ucagent-default-coverage-v1`），native 门槛与 `ucagent-ut.yaml` 一致。必验场景与缺口审阅按原协议执行。若有差距，逐项记录可复核位置、原因、影响和处置，区分缺要求、缺场景、缺观察和有依据的不适用。诊断样本的覆盖适用范围随其来源和场景保留。

**阶段流程验收。** 第 2 阶段核对 DUT 合同、来源和接口观测。第 3 大阶段核对行为归属、功能点、检查方案与来源追溯。各步的实际 Checker 记录绑定对应工作及残余范围。构建、冒烟、行为检查和覆盖由后续阶段提供执行证据。

**产品验收与验证任务关闭。** 只有最终实际 Checker 在同一次验收中同时返回 `ok=true` 和 `verification_status=PASS`，才可关闭产品验收并计为完成本次验证任务。硬件验收要求在当前版本与配置上，以真实 DUT 执行、独立判据、实际比较和针对性对照逐项核验必验行为，结清完成义务，并达到覆盖门槛。

**阶段性证据。** 产品验收条件未满足时，产品验收与验证任务保持未关闭。报告保留实际 FAIL、INCOMPLETE、OPEN 和其他真实结果，列明构建与冒烟、实际执行的用例及结果、功能判定、覆盖和未测范围。真实 FAIL 保留原判和可回放证据，ERROR 记录设施首错及修复或阻塞，已运行但依据不足的 UNCERTAIN 保持独立状态。未执行或不可观察的范围留在规格中，连同 OPEN 和覆盖缺口注明责任与关闭条件。正式结论引用同轮签名运行、精确 nodeid、实际种子、覆盖，以及需要时的失败波形时间窗口。

## 行为族与来源归属

从 CHI 身份合同的叶级义务及集成边界出发，回查设计稿四项功能和捕获闭包的全部端口、唯一计数状态与复位事件。族内的 OPEN 项指向对应责任层及关闭证据。执行缺口独立挂接到全部叶级行为。

| 行为族 | 需求归属 | 依据范围 |
| --- | --- | --- |
| `G-HANDOFF` | `P-ACCEPT`、`P-ACCEPT-WAIT`、`OPEN-STABLE-01` | inferred；保持与撤回 open |
| `G-ADDRESS` | `P-ADDRESS` | inferred |
| `G-CHI-IDENTITY` | `P-PAYLOAD-CHI-IDENTITY` | confirmed，仅三字段同笔透传 |
| `G-ATTRIBUTES` | `P-PAYLOAD` | inferred |
| `G-LOCAL-ID` | `P-ID`、`OPEN-REUSE-01` | 编号 inferred；父级复用 open |
| `G-RESET` | `P-ID-RESET`、`P-ID-RESET-INTERFACE`、`OPEN-RESET-01` | 叶级 inferred；父级处置 open |
| `G-REQUEST-DOMAIN` | `OPEN-DOMAIN-01` | open |
| `G-VERIFICATION-EVIDENCE` | `OPEN-EXEC-01` | open |

反向检查按声明端口计数。时钟及复位 2 项由 G-HANDOFF、G-LOCAL-ID、G-RESET 按采样和状态阶段共同解释；双端握手 4 项归 G-HANDOFF；地址输入及四段输出 5 项归 G-ADDRESS；双侧外部身份 6 项归 G-CHI-IDENTITY；内部编号 1 项归 G-LOCAL-ID；双侧命名字段 22 项归 G-ATTRIBUTES。复位高期间这些组合观察复用各字段归属，并由 G-RESET 指定采样资格。内部编号的 bank 绑定另回查 G-ADDRESS。四类 RTL2Spec 结构结论、独立 CHI 条款与三份来源中的 OPEN 说明均有归属。初始化宏和初始化块属于 G-RESET 的实现观察，物理复位、四态、综合及属性执行证据留 G-VERIFICATION-EVIDENCE。其他生产编码、对端许可、处置与执行证据保留在五项 OPEN 的关闭条件中。

## 功能点与证据等级

沿用 `requirements` 中的 13 个 ID。每个叶级功能点有可区分的行为、前提、观察和时序。每个 OPEN 项有对应的候选检查入口，须满足原有的合同和观察关闭条件后才能核验其产品行为。普通定向身份场景使用下文见证的固定 bank 和首次分配历史。其他普通历史仍需各自的生产证据。未知合法性的位型、跨 bank、故意破坏保持及复位高同高样本只作隔离诊断。

| 要求 / 功能点 | 区分前提与结论 | 检查入口 |
| --- | --- | --- |
| `P-ACCEPT` | 普通稳定沿，两端分别记账，交接一对一且连续有序。inferred | `CK-ACCEPT` |
| `P-ACCEPT-WAIT` | 空闲或有保持的等待沿无交接且编号保持。消费者放行后检查原笔恢复。inferred | `CK-WAIT` |
| `P-ADDRESS` | 已知字节地址按四段映射并可重建，生产地址域与对齐待确认。inferred | `CK-ADDRESS` |
| `P-PAYLOAD-CHI-IDENTITY` | 对同一笔已接受且 TxnID 适用的 CHI 请求，分别比较目标 TgtID（11 位）、来源 SrcID（11 位）及其作用域中的外部 TxnID（12 位）。confirmed，限叶级透传 | `CK-CHI-IDENTITY` |
| `P-PAYLOAD` | 同笔操作码、大小及属性各自等值。inferred | `CK-PAYLOAD` |
| `P-ID` | 自显式复位的普通接受历史决定沿前编号及沿后后继，含自然环回。inferred | `CK-ID` |
| `P-ID-RESET` | 非零历史分辨离沿清零和高窗口优先级，释放后首笔携零。inferred | `CK-RESET` |
| `P-ID-RESET-INTERFACE` | 复位高时组合字段仍随输入变化，同高沿仅作电气观察。inferred | `CK-RESET-INTERFACE` |
| `OPEN-DOMAIN-01` | 产品准入、拒绝及异常应答仍需接收合同与对照。open | `CK-REQUEST-DOMAIN` |
| `OPEN-STABLE-01` | 保持、撤回及复位例外仍需生产者时序合同与证据。open | `CK-ENV-HOLD` |
| `OPEN-REUSE-01` | 缓冲出队、派发与在途有效、响应消费及资源释放各有观察点，仍需父级生命周期合同和逐笔证据。open | `CK-PARENT-REUSE` |
| `OPEN-RESET-01` | 父级隔离、旧项终态和新代际仍需集成合同与观察。open | `CK-PARENT-RESET` |
| `OPEN-EXEC-01` | 真实执行及验收仍需同轮证据。open | `CK-EXEC-EVIDENCE` |

## 检查器约定与完成边界

驱动方保存独立的输入事务快照和测试 UID，以及消费者提供的 ready。监视器在同一时钟上升沿前、组合稳定后一次采齐全部实际端口。入口事件用本侧 `io_req_valid && io_req_ready`，任务事件用本侧 `io_task_valid && io_task_ready`。每个普通沿都把两份独立事件账和源驱动意图对账，禁止用任务侧结果回填入口或预期。测试 UID 独立于外部 TxnID 与内部 reqID，可以区分同值环回、重复和错序。接受后待逻辑更新稳定，再从同一组公开端口采后继编号。每笔交付均用沿前值。

比较失败保留 UID、沿、相位、字段、源值及观测值。未采到、超出有明确放行前提的有界窗口、少比较或未结清均需报告；等待场景的上限由测试调度控制。隔离诊断和复位高电气样本使用独立账。覆盖在适用观察完成比较后取样。

外部身份比较的独立依据是 `inputs/docs/rxreq-chi-identity.md:7–14` 和原始输入历史，限同一已接受且 TxnID 适用的请求。握手、地址、属性、计数和复位的比较器从源输入或独立事件历史计算候选结果，规则来自捕获 RTL 的结构观察，独立产品合同仍待确认。比较器不读取 `id_pool` 或以 DUT 输出推导预期。允许保存内部状态供归因。地址四段和身份端口均覆盖完整所述位宽，消费者所需地址配置、额外语义及无端口义务仍由五项 OPEN 跟踪。预计关系仅在后续真实执行和针对性对照均完成时才可记录实际比较结果。

`CK-BITPATTERN` 和 `CK-COVER-WRAP` 是分别挂接属性和编号功能点的辅助检查，其相关握手与地址、主编号检查按下文结构化关联共用。

## 来源与检查点复核

对照输入盘点中的三份不变资料、`inputs/rtl/RXREQ.sv:46–136` 及逐行映射 `../verification/rxreq-line-map.md`，复核来源到功能点、功能点到观察及从检查点反查来源。表中“设计稿”与“质量复核”指盘点内对应的两份 RTL2Spec 文件，“CHI 合同”指 `inputs/docs/rxreq-chi-identity.md`。行号为源文件物理行。

| 功能点 | 来源与本轮复核结论 | 检查点 |
| --- | --- | --- |
| `P-ACCEPT` | 设计稿 50、52、100–114、203、433–447，质量复核 27，CHI 合同 27–30。分别比较反向 ready 和正向 valid，再用各自端口记入口及目标 fire。目标 fire 定位到八项 `RequestBuffer_4` 入端。缓冲出队、派发、响应生成和消费及释放另循 `CK-PARENT-REUSE`。RTL 116–117 提供连线绑定。 | `CK-ACCEPT`、`CK-PARENT-REUSE`（后续生命周期，OPEN） |
| `P-ACCEPT-WAIT` | 设计稿 49–50、110、207、495–507。等待无交接和沿后低九位保持分别比较；稳定输入是暂定环境条件，放行后原笔必须结清。 | `CK-WAIT` |
| `P-ADDRESS` | 设计稿 116–130、204、449–463，CHI 合同 22–26。四段逐位与重拼共同约束 48 位值，独立最高位和跨界对照均有检查入口。固定 bank 是路由前提。 | `CK-ADDRESS` |
| `P-PAYLOAD-CHI-IDENTITY` | CHI 合同 9–15，RTL 51–53、74–76、124–126。第 13–14 行分别要求保留 TgtID、SrcID 及外部 TxnID。TgtID 以同笔入口目标为期望，SrcID 以同笔入口来源为期望，TxnID 以同笔适用的完整 12 位原值为期望。第 9–12 行的作用域、复用与 PrefetchTgt 例外分别约束对端及样本资格。已核对一笔普通读的生产见证，其他合法向量与支持范围仍待确认。 | `CK-CHI-IDENTITY` |
| `P-PAYLOAD` | 设计稿 150–164、206、210、479–493、523–535。分开操作码改名、size 独立性和属性映射；其中的独立身份翻位可走隔离结构快照，合法已接受身份另走主 CHI 检查。 | `CK-PAYLOAD`、`CK-BITPATTERN` |
| `P-ID` | 设计稿 132–146、205、211、465–477，CHI 合同 16–18。九位实例共享历史、沿前序号、沿后更新、空档与 511 到 0 比较，和父级安全复用分别处置。 | `CK-ID`、`CK-COVER-WRAP` |
| `P-ID-RESET` | 设计稿 136–146、208、509–521，质量复核 18，RTL 89–115。事件控制为 `posedge clock or posedge reset`，质量复核的“双边沿”措辞有歧义。工作规格按 RTL 绑定为两个上升沿事件源，下降沿不触发该过程。显式初始化、离沿断言、优先级与首笔恢复均可区分。 | `CK-RESET` |
| `P-ID-RESET-INTERFACE` | 设计稿 53、62、208、222、247、517–521，质量复核 17、19、50。高窗口分别比较 ready/valid、地址四段、三个身份端口、十一项命名字段以及 reqID 的 bank 和常零位。同高沿只进入电气观察账，低九位清零、优先级与恢复归 `CK-RESET`，产品交接、隔离及旧项归 `CK-PARENT-RESET`。 | `CK-RESET-INTERFACE` |
| `OPEN-DOMAIN-01` | 设计稿 271、533，质量复核 47，CHI 合同 12、15。单笔读的见证已确认定向身份激励适用性。更广的准入与处置合同、合法和非法生产样本及父级拒绝或应答观察仍待补齐。 | `CK-REQUEST-DOMAIN` |
| `OPEN-STABLE-01` | 设计稿 49、209、255、272、505，质量复核 48，CHI 合同 36–37。补生产者保持、撤回与复位例外合同及当前基线观测。 | `CK-ENV-HOLD` |
| `OPEN-REUSE-01` | 设计稿 21、52、106、144、273、403–404，质量复核 27–28、49，CHI 合同 27–34。区分缓冲入端、缓冲出端、RequestArb 实际派发、旧项在途有效、响应产生及消费、释放资源和释放后新项派发。回放观察止于缓冲入端，后续事件各需合同和逐笔证据。 | `CK-PARENT-REUSE` |
| `OPEN-RESET-01` | 设计稿 53、274、521，质量复核 50，CHI 合同 36–37。补隔离、生效沿、旧项取消或重放与代际终态的集成合同及检验。 | `CK-PARENT-RESET` |
| `OPEN-EXEC-01` | 设计稿 275、281–285，质量复核 51、59–65、83–91。文档和端口结构通过范围已定位，执行仍需原生构建、运行、完整义务以及适用覆盖、波形与属性证据。 | `CK-EXEC-EVIDENCE` |

保留第 2 阶段 13 项要求的原文，依据仍为一项 confirmed、七项 inferred、五项 OPEN。3.4.2 双向核对了 8 个行为族、13 项要求、15 个检查点、40 个叶级端口以及三份登记资料的 468 个非空物理行（设计稿 374、质量复核 63、CHI 合同 31）。已验收的逐行映射保留原字节，混合义务按上表和下述补充关联分别追溯。质量复核的复位事件措辞以捕获 RTL 的两个上升沿事件源明确绑定。

本阶段补齐了双侧握手电平与 fire 的独立比较，将三项身份及其结构位型分别回指主检查与诊断，并将缓冲入端、派发、响应和释放落到各自观察点。设计稿 `COV-PAYLOAD` 的十一项命名字段由 `CK-PAYLOAD` 支撑，身份翻位的结构义务由 `CK-BITPATTERN` 支撑，合格同笔身份由 `CK-CHI-IDENTITY` 检查。`COV-RESET` 的非零清零、保持与恢复首笔对应 `CK-RESET`，高窗口握手及字段对应 `CK-RESET-INTERFACE`。原稿同时涉及父级处置的义务归 `CK-PARENT-RESET`。这些关联描述比较与取样条件，覆盖仍由实际运行审阅。

本次复核交付工作规格和阶段证据。定向见证的适用范围见下节。其余生产者和接口独立合同、父级可执行观测及受管同轮运行原件仍待补齐，五项 OPEN 的关闭条件继续适用。覆盖仍按 Native line/branch/toggle 99%/99%/90% 和每个正权重功能 group/point/cross 默认 100% 执行。产品验收维持同一最终 Checker 的 `ok=true` 与 `verification_status=PASS` 条件。

## `CK-CHI-IDENTITY` 定向输入见证

适用范围为 `public-292ba8ef6 / DefaultConfig`（XiangShan `292ba8ef6aa8095595a480d08030cbfbd1947259`，XSCache `a041f0750e8aa2a831298977e3fac3fbdde7c93b`）的一笔普通 `ReadNotSharedDirty`。本阶段按 [review.md](../../../manifest/rxreq.json) 核对 [witness.sha256](../../../manifest/rxreq.json) 中六份直接证据的 SHA-256。路由基线清单第 33 行的 `RXREQ.sv` 摘要与 `input_inventory.json` 中接受的原始捕获一致，清单还定位 OpenLLC 闭包及 XSTop 路由源。见 [release-rtl.sha256](../../../manifest/rxreq.json)。

1. **生产端捕获。** 实际 L2Top 生产者在 `build-20261207T071716Z-490650fe`（种子 1）从空历史接受一个冷的、64 字节对齐且可缓存的 Get，无排他权限。复位在 12 ps 释放，目录在 2065 ps 初始化完成，唯一的分配为生产端 slice 0 MSHR 0（2129 ps，2131 ps 变为有效）。2135 ps（驱动周期 1056）出现唯一一次 TX REQ valid 脉冲。路由前原始 flit 为 `0x803a04000080000000c9800000000000000e`，其中 TgtID 为 0。见 [emitted.fst](../../../manifest/rxreq.json)、[allocation.log](../../../manifest/rxreq.json)、[emit.json](../../../manifest/rxreq.json) 第 10564–10597 行。
2. **独立接收回放。** 回放按 `XSTop.sv:920–956` 的精确地址路由表达式计算目标，并按 `XSTop.sv:2631–2677` 的发射接线仅替换 flit 的 TgtID 位 `[14:4]` 为 2，得到 `0x803a04000080000000c9800000000000002e`。RN0 在链路应答及真实信用可用后于回放周期 5 发射一次。地址 `[7:6]` 为 0，OpenLLC 经 RNXbar 将该笔请求送达 slice 0。该 slice 的 RXREQ 入口和 `RequestBuffer_4` 入端在周期 6 各接受一次。回放比较了 RXREQ 输入的全部 15 字段，任务观察为 bank 0、本地 reqID 0、外部 TgtID/SrcID/TxnID 为 2/0/0。见 [replay.sv](../../../manifest/rxreq.json) 第 6–47、114–169、175–184 行和 [replay-run.log](../../../manifest/rxreq.json) 第 1–19 行。

定向身份用例在 RXREQ 入口使用以下精确元组，列内字段按端口命名。

| 字段 | 值 | 字段 | 值 | 字段 | 值 |
| --- | --- | --- | --- | --- | --- |
| `tgtID` | `0x002` | `srcID` | `0x000` | `txnID` | `0x000` |
| `opcode` | `0x26`（ReadNotSharedDirty） | `size` | `6`（64 字节） | `addr` | `0x000080000000` |
| `allowRetry` | `1` | `order` | `0` | `pCrdType` | `0` |
| `memAttr_allocate` | `1` | `memAttr_cacheable` | `1` | `memAttr_device` | `0` |
| `memAttr_ewa` | `1` | `snpAttr` | `1` | `expCompAck` | `1` |

生产捕获与接收回放是两次实验，由原始 flit 和 XSTop 路由切点关联。见证只为这个定向 `CK-CHI-IDENTITY` 用例提供输入适用性证据，范围止于首次分配后的一次缓冲入端接受。其他编码、身份高位生产样本、派发、响应、RetryAck、完成后复用、环回、生产背压及复位历史仍各需证据。该向量三字段的最高位均为零，截断检出能力由独立的区分性对照核验。

独立判据仍来自启动时接受的 [CHI 身份合同](../../../manifest/rxreq.json) 第 9–15 行。受管 API 后续须在独立分配的测试 UID 上用原请求形成三个预期，在复位低的实际同沿双端交接中分别比较完整的 11 位 TgtID、11 位 SrcID 和 12 位 TxnID，并结清该笔义务。原生结果须由签名回执绑定精确 nodeid、RTL/构建、实际种子和 Checker 检查结果。见证中的回放通过仅对应上述观察；既有运行及失败证据沿用各自的原始回执。

## 结构化行为要求

`P-ACCEPT`、`P-ADDRESS`、`P-ID` 与 `P-PAYLOAD` 沿用接受设计稿的功能 ID。等待、复位和外部身份单列，以便分别追溯前提和观察。条目中的 `inferred` 表示当前生成 RTL 所支持的候选行为，叶级位级比较可先规划。唯一 `confirmed` 条目来自本轮独立 CHI 身份文档的叶级条款，其 RTL 观察位于 `inputs/rtl/RXREQ.sv:51–53,74–76,124–126`。该条目的信用只覆盖所述外部身份，逐笔完整性仍需后续实际比较。五项 `open` 同时关联上文的责任层、证据与关闭条件。

```yaml
kind: design
dut: rxreq
behavior_groups:
  - id: G-HANDOFF
    behavior: 普通同沿交接、空闲、下游等待与放行
    source: "inputs/rtl2spec/RXREQ_design_document_zh.md#P-ACCEPT"
    responsibility: RXREQ 转接双侧握手，叶级零槽位；RequestBuffer 仅承接入端，RNXbar 或请求者承接保持和撤回合同
    requirements: [P-ACCEPT, P-ACCEPT-WAIT, OPEN-STABLE-01]
  - id: G-ADDRESS
    behavior: 48 位字节地址的四段映射与实例 bank 边界
    source: "inputs/rtl2spec/RXREQ_design_document_zh.md#P-ADDRESS"
    responsibility: RXREQ 映射当前地址；RNXbar 按 bank 路由，实际地址与对齐许可由 OpenLLC 接口合同承接
    requirements: [P-ADDRESS]
  - id: G-CHI-IDENTITY
    behavior: 同一已接受且 TxnID 适用的请求的外部身份透传
    source: "inputs/docs/rxreq-chi-identity.md#协议规定与叶级职责"
    responsibility: RXREQ 保留外部三字段；CHI 请求者承接 TxnID 分配、在途关联及响应后的外部复用
    requirements: [P-PAYLOAD-CHI-IDENTITY]
  - id: G-ATTRIBUTES
    behavior: 同笔请求的操作码、大小和属性连线
    source: "inputs/rtl2spec/RXREQ_design_document_zh.md#P-PAYLOAD"
    responsibility: RXREQ 转接字段；消费者和项目合同解释字段语义，合法组合与异常处置归 G-REQUEST-DOMAIN
    requirements: [P-PAYLOAD]
  - id: G-LOCAL-ID
    behavior: 实例共享的接受编号、bank 拼接与环回后的生存期边界
    source: "inputs/rtl2spec/RXREQ_design_document_zh.md#P-ID"
    responsibility: RXREQ 为叶端分配内部编号；RequestBuffer、RequestArb 及响应回收层承接同号生命周期
    requirements: [P-ID, OPEN-REUSE-01]
  - id: G-RESET
    behavior: 复位清编号、复位高组合电平和恢复后的交接
    source: "inputs/rtl2spec/RXREQ_design_document_zh.md#P-ID"
    responsibility: RXREQ 的局部状态复位和组合输出可观察；父级复位控制、Slice 与请求者承接隔离及旧项终态
    requirements: [P-ID-RESET, P-ID-RESET-INTERFACE, OPEN-RESET-01]
  - id: G-REQUEST-DOMAIN
    behavior: 合法请求准入和非法请求处置边界
    source: "inputs/docs/rxreq-chi-identity.md#协议规定与叶级职责"
    responsibility: OpenLLC 接口负责人和 CHI 对端定义生产合法域及拒绝或应答；RXREQ 仅提供交接和位映射观察
    requirements: [OPEN-DOMAIN-01]
  - id: G-VERIFICATION-EVIDENCE
    behavior: 真实执行、覆盖及最终验收义务
    source: "inputs/rtl2spec/RXREQ_document_quality_review.md#未执行验证"
    responsibility: 跨行为族的证据责任由叶级 ToffeeUT 承接；这一项是验证义务，不是 DUT 运行行为
    requirements: [OPEN-EXEC-01]
requirements:
  - id: P-ACCEPT
    statement: 入口 ready 组合跟随任务 ready，任务 valid 组合跟随入口 valid。每笔普通入口接受须在同一上升沿交出恰好一笔任务，连续接受保持顺序。
    precondition: reset 为低，生产者驱动已知请求及 valid，任务消费者驱动已知 ready，沿前两侧信号已经稳定。产品请求合法域见 OPEN-DOMAIN-01。
    observation: 同一沿前的 io_req_valid、io_req_ready、io_task_valid、io_task_ready 及双方关联的 payload。两端各以本端 valid && ready 独立记账并逐笔对账。
    timing: 握手组合直通，交接在共同的 clock 上升沿生效。连续有效且就绪时可每拍交一笔，叶端交接完成于该沿。
    source: "inputs/rtl/RXREQ.sv#L46-L87,L89-L95,L116-L117"
    basis: inferred
    next_action: 取得该基线两侧接口时序合同，确认采样沿与无缓存交接规则，在真实叶端对照四种 valid/ready 组合、连续不同请求与额外交接检查。
  - id: P-ACCEPT-WAIT
    statement: 空闲或下游等待不产生叶级交接，内部序号保持，叶级零槽位。等待解除且仍有有效请求时才交接该请求。
    precondition: 显式复位后 reset 保持低。普通等待按暂定激励让生产者保持 valid 与完整 payload；保持和撤回的产品规则见 OPEN-STABLE-01。
    observation: 双端握手事件、等待期 task 字段、reqID[8:0] 的沿前沿后值，以及恢复时双方同拍的请求与任务字段。
    timing: 普通沿上 valid 为低或 ready 为低即无交接，解除等待后的首个同高沿交接。恢复由消费者给出 ready，叶级无等待上限的依据。
    source: "inputs/rtl/RXREQ.sv#L89-L95,L116-L136"
    basis: inferred
    next_action: 核对生产者等待合同及 RequestBuffer 许可，使用多拍背压、相邻空拍和明确放行比较零额外交付与计数保持，上游违例另作隔离诊断。
  - id: P-ADDRESS
    statement: 将同笔 48 位字节地址分解为 tag=addr[47:21]、set=addr[20:8]、bank=addr[7:6]、off=addr[5:0]，四段按该顺序重拼须恢复原地址。reqID 的 bank 取同一地址。
    precondition: 输入地址各位已知。正常实例使用匹配其路由的固定 bank，合法地址范围与对齐见 OPEN-DOMAIN-01。边界位、极端位型和单叶四 bank 扫描可作结构诊断。
    observation: io_req_bits_addr 与任务 tag(27)、set(13)、bank(2)、off(6)、reqID[10:9]。逐段比对并重建，覆盖位 5/6、7/8、20/21 及最高位。
    timing: 组合稳定后四段同时反映当前地址；普通事务在同一接受沿前比较。等待或复位高期间的变化可作结构观察。
    source: "inputs/rtl/RXREQ.sv#L56,L68-L73,L118-L123"
    basis: inferred
    next_action: 获取锁定配置的地址字段和路径合同并核对 RequestBuffer 消费精度，比较合法固定 bank 样本和隔离边界位型。
  - id: P-PAYLOAD-CHI-IDENTITY
    statement: 对同一笔已接受的请求，任务交接须逐字段保留标识目标的 TgtID、标识来源的 SrcID 及完整 12 位外部 TxnID。TxnID 适用时由 SrcID 所标识的请求者关联其在途事务。
    precondition: 使用当前配置支持、外部 TxnID 适用，且源、目标及事务身份满足请求者合同的普通 CHI 请求。PrefetchTgt 的 TxnID 不适用，其配置支持范围见 OPEN-DOMAIN-01。
    observation: 比较同一沿前快照中请求与任务的 tgtID(11)、srcID(11)、txnID(12)，包括各最高位。外部身份与内部 reqID 分别记录。
    timing: 入口与任务端各自确认本次普通交接时，以该沿对应的原请求字段为期望。
    source: "inputs/docs/rxreq-chi-identity.md#协议规定与叶级职责"
    basis: confirmed
  - id: P-PAYLOAD
    statement: 原样传递 size、pCrdType、order、allowRetry、expCompAck、四个 memAttr 位和 snpAttr，并将 opcode 位值传至 chiOpcode；size 取独立的输入字段。
    precondition: 请求字段已知且沿前稳定。结构诊断可独立改变字段或与地址低位交叉，产品合法的 opcode 和属性组合见 OPEN-DOMAIN-01。
    observation: 使用端口表逐字段比较输入和任务输出，包括 opcode/chiOpcode(7)、size(3)、pCrdType(4)、order(2) 及各一位属性。
    timing: 组合路径无寄存延迟，有效比较取普通接受沿前同一份快照；无效、等待和复位高可另取结构快照。
    source: "inputs/rtl/RXREQ.sv#L51-L86,L122-L136"
    basis: inferred
    next_action: 从该版 CHI 请求合同和 RequestBuffer 的消费字段核对语义、位宽与合法组合，再用各字段独立变化的正反样本检查布线。
  - id: P-ID
    statement: 任务 reqID[11] 为零，reqID[10:9] 取当前地址 bank，reqID[8:0] 取该叶实例自显式复位以来的普通接受次数模 512。一次接受增一，空闲和背压保持。
    precondition: 已显式复位，普通接受期间 reset 为低。以真实接受历史自然建立回卷前态，正常路由用固定 bank，跨 bank 建账仅作隔离诊断。
    observation: 从公开双端握手与复位历史推算序号，比较 reqID 所有 12 位。计数状态通过公开低九位间接观察，外部 txnID 另行比对。
    timing: 接受沿用更新前的序号，沿后稳定时观察后继序号。从零开始，第 512 笔携带 511，第 513 笔携带 0，穿插空闲或背压不改变接受编号。
    source: "inputs/rtl/RXREQ.sv#L73,L89-L95,L116-L123"
    basis: inferred
    next_action: 取得本地编号分配与消费合同。用固定 bank 的自然回卷、等待历史及隔离跨 bank 核对实例共享序列；父级同号安全见 OPEN-REUSE-01。
  - id: P-ID-RESET
    statement: 高有效 reset 异步清序号，并在 reset 为高的时钟上升沿压过递增。复位释放本身保持序号，首个普通接受携带低九位零。
    precondition: 显式复位初始化后用普通接受建立非零历史，另在两个时钟上升沿之间断言 reset，并让 reset 为高的阶段跨过握手线同高的时钟上升沿。
    observation: 观察 reset、clock、两侧握手和 reqID[8:0]，覆盖离沿清零、保持、释放和首笔接受。以复位前已知非零和同高沿作区分。
    timing: 离沿断言后传播稳定即清零，早于下一时钟上升沿。复位高的上升沿保持零；释放后首笔沿前为零、正常递增后为一。
    source: "inputs/rtl/RXREQ.sv#L47-L48,L89-L115,L123"
    basis: inferred
    next_action: 核对配置对应的复位接口合同，以不依赖上电值的离沿复位和优先级样本执行真实 DUT 检查；父级处置见 OPEN-RESET-01。
  - id: P-ID-RESET-INTERFACE
    statement: reset 高期间两侧握手、地址分段、任务 payload 和 reqID 的 bank 仍组合反映当前输入；该期间同高沿仅登记电气观察。
    precondition: reset 已断言并稳定，在高窗口改变可观察的已知输入。复位高的 valid/ready 同高样本按隔离诊断使用。
    observation: 对照双端握手、输入地址与四段、任务字段及 reqID[10:9]；并核对 reqID[8:0] 保持为零。
    timing: 在每次输入变化后的组合稳定窗口观察，另记录复位高的上升沿。电气观察不进入普通交付与编号账。
    source: "inputs/rtl/RXREQ.sv#L89-L95,L116-L136"
    basis: inferred
    next_action: 从父级复位隔离和采样合同确认高窗口电平如何解释，先按叶端位级诊断核对现有组合关系。
  - id: OPEN-DOMAIN-01
    statement: 当前配置的合法请求全集和非法输入的接受、拒绝或应答规则待确认。
    precondition: 请求拟作为当前基线产品场景，包含常规、边界及可能非法的 opcode、字节地址、对齐、size、属性与身份历史。
    observation: 核对真实生产者编码、固定 bank 到达、两端接收以及父级拒绝或 CHI 应答。叶端只暴露握手与映射。
    timing: 在发起、路由、入口接受和适用应答边界核对。拒绝或错误应答时限待合同。
    source: "inputs/docs/rxreq-chi-identity.md#协议规定与叶级职责"
    basis: open
    next_action: 由 OpenLLC 接口负责人和 CHI 请求者提供锁定基线的操作、地址、属性及异常处置合同，再使用合法和非法正反事务核对相应接收或应答点。
  - id: OPEN-STABLE-01
    statement: 上游生产者在等待期间的保持、合法撤回条件与复位例外待确认。
    precondition: 请求 valid 为高且消费者 ready 为低，包括多拍等待、恢复和可能的复位边界。
    observation: 同拍记录生产者 valid、完整输入 payload、两侧 ready/valid 与最终接受事件，核实保持或有合同依据的撤回。
    timing: 从首次有效且未就绪的沿追踪到接受或允许撤回，例外生效点待生产者合同。
    source: "inputs/docs/rxreq-chi-identity.md#当前基线的集成定位"
    basis: open
    next_action: 由 RNXbar 或上游生产者提供保持、撤回和复位例外条款，用锁定基线的波形或已执行属性核对。
  - id: OPEN-REUSE-01
    statement: 内部同号新旧任务的安全复用、派发阻塞、释放和在途生命周期待确认。
    precondition: 对应固定 bank 有旧任务仍有效，合法普通请求经足够接受次数后使同号新任务到达 RequestBuffer。
    observation: 追踪缓冲入端和出端、RequestArb 派发、有效在途身份、响应消费与释放，逐笔对账外部身份和内部编号。
    timing: 比较旧项有效期间与旧项释放之后的实际派发，覆盖背压、响应到达与消费、复位代际的边界。
    source: "inputs/docs/rxreq-chi-identity.md#当前基线的集成定位"
    basis: open
    next_action: 由 RequestBuffer、RequestArb、响应消费与回收责任层给出生命周期合同，用真实父级合法历史证明旧项有效时阻塞及释放后新项的派发身份。
  - id: OPEN-RESET-01
    statement: 父级如何隔离复位期间的交接、处理已接收旧项并开始新身份代际待确认。
    precondition: 存在已接收或被背压的请求时断言并释放 reset，包含复位高时两侧握手线同高的历史。
    observation: 记录父级隔离、缓冲与在途项、取消或重放、响应与释放，以及恢复后首笔普通交接的身份。
    timing: 从断言前已接收事件追踪到复位隔离窗口、释放和首笔恢复，产品生效沿与旧项终态待合同。
    source: "inputs/docs/rxreq-chi-identity.md#当前基线的集成定位"
    basis: open
    next_action: 由父级复位控制、Slice、RequestBuffer、RequestArb 和请求者确认时序和每类在途终态，再提供同版本集成检查。
  - id: OPEN-EXEC-01
    statement: 当前版本的真实 DUT 构建、执行、覆盖与逐项完成义务尚待运行证据。
    precondition: 依登记配方构建真实 DUT，建立事务环境、可执行独立判据与能区分正误的对照，并按本规格和验证规格执行必验范围。
    observation: 绑定当前 RTL、构建、工具、实际选择、种子及 nodeid 的签名回执、比较结果、覆盖数据和必要的失败波形。
    timing: 后续阶段先构建和冒烟，再执行、复核并审阅覆盖。最终以同次 Checker 的 ok=true 和 verification_status=PASS 判定产品验收。
    source: "inputs/rtl2spec/RXREQ_document_quality_review.md#未执行验证"
    basis: open
    next_action: 由叶级 ToffeeUT 按后续阶段补齐并核对执行证据，保留真实失败和未完成义务；四态、综合、断言编译或形式化信用各自需要执行证据。
checkpoints:
  - id: CK-ACCEPT
    requirement: P-ACCEPT
    stimulus: 显式复位并释放；沿前稳定驱动入口 valid 和消费者 ready，遍历 00、01、10、11 及背靠背不同请求
    observation: 同一沿前快照取 io_req_valid、io_req_ready、io_task_valid、io_task_ready 和双方 payload，分别形成入口与任务事件
    comparison: 每个稳定样本分别比较 io_req_ready 与驱动的 io_task_ready、io_task_valid 与驱动的 io_req_valid。复位低的每个上升沿再以驱动意图判定当沿预期，独立对账入口及任务的实测 fire 与 UID。每个应交接沿恰交一笔且 UID 一致，其他沿无交付。窗口末检查无缺失、重复、错序或额外任务。任务交付止于对应 RequestBuffer 入端，后续生命周期归 CK-PARENT-REUSE
  - id: CK-WAIT
    requirement: P-ACCEPT-WAIT
    stimulus: 复位低且上游保持完整有效请求，插入单拍或多拍 ready 低、相邻空闲，再显式给 ready
    observation: 每个普通沿前记录双端握手、完整输入与任务字段、io_task_bits_reqID[8:0]，沿后稳定时再取低九位
    comparison: 等待比较器以驱动历史和 P-ACCEPT-WAIT 候选规则检查等待和空闲期间交接为零、编号不变；按当前输入另比组合字段。放行沿核原 UID 及字段恰一次并结清，保持前提违例归环境诊断；无放行时无产品等待上限
  - id: CK-ADDRESS
    requirement: P-ADDRESS
    stimulus: 地址位已知；候选普通请求约束到实例对应 bank。另用 5/6、7/8、20/21、47 位独立变化及全零、全一、四 bank 作隔离诊断
    observation: 普通接受沿前同一快照取 io_req_bits_addr[47:0]、io_task_bits_tag[26:0]、set[12:0]、bank[1:0]、off[5:0] 及 reqID[10:9]，隔离组合样本须先稳定
    comparison: 地址比较器依据输入地址和候选字段图逐段比较，并反拼 48 位与原地址等值，核对 reqID 的 bank。错位、裁剪或交换的对照须被拒绝；每笔已接受样本完成全字段，隔离样本只完成结构义务
  - id: CK-CHI-IDENTITY
    requirement: P-PAYLOAD-CHI-IDENTITY
    stimulus: 定向原生 API 场景使用本规格定向见证的精确 15 字段普通 ReadNotSharedDirty 向量和从空历史的新分配前提。其他变化需有各自生产依据；全宽高位区分另用已注明适用边界的对照
    observation: 先用双端事件和独立测试 UID 对准同一普通接受沿，在同一沿前快照分别读 io_req_bits 与 io_task_bits 的 tgtID[10:0]、srcID[10:0]、txnID[11:0]
    comparison: 以 inputs/docs/rxreq-chi-identity.md 第 9–15 行为独立依据，从同一合格 UID 的不可变原请求分别构造目标 TgtID、来源 SrcID、外部 TxnID 预期，完整比较 11、11、12 位。对账双端实际接受并结清该 UID 的三项比较。用配对的错误对照识别截断、换位和错绑 UID。定向见证仅支持输入适用性，产品证据要求受管 API 签名原生运行及 Checker。其他真实合法向量仍归 OPEN-DOMAIN-01
  - id: CK-PAYLOAD
    requirement: P-PAYLOAD
    stimulus: 普通交接的输入字段已知且稳定。分别改变命名字段，并设置 size 与地址低位不同的组合；合法域未知的样本隔离运行
    observation: 同一接受沿前记录两侧 size[2:0]、pCrdType[3:0]、order[1:0]、allowRetry、expCompAck、memAttr_allocate、memAttr_cacheable、memAttr_device、memAttr_ewa、snpAttr，以及输入 opcode[6:0] 和输出 chiOpcode[6:0]
    comparison: 命名字段比较器从原请求按候选映射形成全部 11 个期望；拒绝互换、漏位及从地址派生 size 的对照。每个普通交接逐字段完成，隔离模式仅核对接线；消费者属性语义待查合同
  - id: CK-ID
    requirement: P-ID
    stimulus: 显式复位后建立至少 513 笔固定 bank 普通接受，穿插空闲和等待；隔离跨 bank 历史单独运行并独立记账
    observation: 普通沿前取双端握手、io_req_bits_addr 和 io_task_bits_reqID[11:0]；普通沿后组合稳定时读 reqID[8:0] 观察后继
    comparison: 历史比较器用独立采集的入口与任务事件对账，以入口普通接受数模 512 产生候选低九位，期望高位零及同笔地址 bank。提交后才更新历史，必须对账第 512、513 笔的 511、0 和空档保持；拒绝提前推进、分 bank 计数和漏环回。未结清的 UID 报告为缺失
  - id: CK-RESET
    requirement: P-ID-RESET
    stimulus: 显式复位后经普通接受形成非零编号；离开 clock 上升沿断言 reset，然后在复位高时提供同高和非同高沿，释放后交接一笔
    observation: 记录 clock、reset、四个握手信号及 io_task_bits_reqID[8:0]，在断言前、离沿传播稳定且下一上升沿之前、复位高沿后、释放后和首笔沿前沿后取样
    comparison: 复位时序比较器以非零历史及驱动的 reset 事件为输入，按候选异步优先规则检查零、保持零、首笔由零到一。复位高的同高沿另记，拒绝同步清零、复位中递增和释放误增；旧任务终态留 CK-PARENT-RESET
  - id: CK-RESET-INTERFACE
    requirement: P-ID-RESET-INTERFACE
    stimulus: 复位稳定为高时改变已知握手输入、地址和 payload，包含等待与同高沿，按隔离电气诊断驱动
    observation: 组合稳定后读取四个握手信号、CK-ADDRESS 四段、CK-CHI-IDENTITY 的相同物理字段、CK-PAYLOAD 全部字段及完整 io_task_bits_reqID；记录复位高的上升沿
    comparison: 组合比较器按捕获候选规则从当前输入生成各字段预期，检查无额外复位门控、bank 跟随，最高位和低九位为零。结清全部电气快照且普通账无增量；身份端口的复位高电平不授予独立 CHI 交接信用
  - id: CK-REQUEST-DOMAIN
    requirement: OPEN-DOMAIN-01
    stimulus: 取得锁定版本的 CHI/OpenLLC 准入和异常处置合同后，从真实上游构造合法与非法正反对照
    observation: 在生产发起、RNXbar 路由、RXREQ 双端及父级拒绝、应答点采样编码、地址、属性、身份与时序
    comparison: 以锁定合同判定准入及异常终态，逐笔结清接受、拒绝或已规定应答。叶级没有拒绝或应答端口。定向身份见证仅支持一笔普通读，完整合同、其余生产样本和集成观测未齐，保持 OPEN
  - id: CK-ENV-HOLD
    requirement: OPEN-STABLE-01
    stimulus: 暂定普通等待驱动保持；故意改变 valid 或一个 payload 字段在隔离负对照中施加。产品撤回与复位例外须先取得 RNXbar 或生产者合同
    observation: 从首个 valid 高且 ready 低的普通沿跨每个后续沿记录 io_req_valid、全部 io_req_bits、双侧握手到放行、撤回或复位
    comparison: 环境监视器先据暂定前提识别破坏保持的对照；产品监视以独立合同逐等待历史对账到接受或明确允许撤回，时限及复位例外待约定；当前 OPEN
  - id: CK-PARENT-REUSE
    requirement: OPEN-REUSE-01
    stimulus: 取得父级生命周期合同和观测后，合法固定 bank 历史让同号新项到缓冲时旧项仍有效；覆盖背压、响应到达和消费及复位代际
    observation: 分开记录 RequestBuffer 入端 fire、出端出队和 RequestArb 派发 fire，追踪旧项在途有效、响应产生及返回、请求者消费、资源释放和新项派发。用独立 UID 关联各事件，并分别保存外部三字段和内部 reqID
    comparison: 父级生命周期比较器按独立合同和逐笔历史核对旧项有效期间阻塞、释放后新项的实际派发和终态。父级观测在本闭包不可得；当前 OPEN
  - id: CK-PARENT-RESET
    requirement: OPEN-RESET-01
    stimulus: 取得父级复位、请求者和在途处置合同后，构造已接收、背压和复位高同高历史，随后恢复交接
    observation: 从断言前到释放后首笔采集父级隔离、有效旧项、缓冲与重放或取消、响应与释放及恢复身份
    comparison: 按独立父级合同为各旧 UID 给出允许终态和生效时刻，核验无错误交接或跨代际副作用，按新 UID 核恢复首笔。叶端无这些观察；当前 OPEN
  - id: CK-EXEC-EVIDENCE
    requirement: OPEN-EXEC-01
    stimulus: 后续按登记配方构建真实 DUT，使用已核对的合法激励、独立判据、错误对照和完整必验选择
    observation: 构建与冒烟记录、对应真实 RTL 的签名运行、实际种子、精确 nodeid、逐项比较、覆盖和必要的失败波形
    comparison: 证据审阅器依据本规格的退出约定核验同轮运行身份、选择、完成义务、保留原始失败及覆盖门槛；产品关闭须最终 Checker 同次 ok=true 和 verification_status=PASS。当前 OPEN
  - id: CK-BITPATTERN
    requirement: P-PAYLOAD
    stimulus: 已知但产品合法性未分类的全一 opcode、属性交错和非零 off，另独立翻转外部身份的位型及最高位，在隔离模式切换 ready
    observation: 组合稳定后保存双端握手、CK-ADDRESS 和 CK-PAYLOAD 字段以及两侧 tgtID、srcID、txnID，记录同高沿的隔离接受外形
    comparison: 从源位型按候选规则逐字段比较和清点结构快照，联合 CK-ACCEPT 验证握手。隔离身份走结构比较；独立同笔身份信用归 CK-CHI-IDENTITY，产品准入及错误应答归 CK-REQUEST-DOMAIN
  - id: CK-COVER-WRAP
    requirement: P-ID
    stimulus: 按 CK-ID 构造自然 511 到 0 接受序列，中间可插入无接受沿；固定 bank 与隔离跨 bank 分开
    observation: 在后一个普通接受沿前取两个相邻已接受 UID 的低九位及各自 bank，复位清空前序样本
    comparison: 按输入接受历史判断环回，且只有两笔均已由 CK-ID 比较后才记录候选覆盖；不得以分箱替代逐笔对账或父级复用安全证据
```
