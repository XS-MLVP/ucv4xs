# spec_miss_a_buffer 设计规格

## public-9b0eeb0a5 增量合同

`DefaultConfig` · `SpecMissABuffer` · [来源与回归证据](../../../manifest/spec_miss_a_buffer.json)

当前顶层移除了 io_committed_0、1、2。保留独立的事务模型和三路 notice 比较，实际值来自两槽六个原生 resolveMatches 信号及对应 commit 位。该观测只说明内部匹配，不能证明外部通知或父级路由。每次有效出队均要求新增 echo_isKeyword 为零。

## 历史合同与证据范围（task-000018）

以下沿用原任务记录。旧版本、端口、路径、计数及开放问题保留历史含义，当前变化以上文为准。

## 1. 验证对象与输入

本轮覆盖 ToffeeUT 全部已配置阶段。对象为香山 `dut:l2/spec_miss_a_buffer`，模块 ID `M-9c9cb7655858`，基线 `public-292ba8ef6 / DefaultConfig`，提交 `292ba8ef6aa8095595a480d08030cbfbd1947259`。单文件闭包以 `inputs/rtl/SpecMissABuffer.sv:46` 的 `SpecMissABuffer` 为 top，原仓库 `ucv.json` 登记的导出名为 `SpecMissABufferDut`。原仓库 `workspace.json` 登记 Chisel 声明 `src/main/scala/xiangshan/SpecMissABuffer.scala:14` 与实例样本 `XSTop.core_with_l2.l2top.inner_l1_l2_fabric.buffer`。旧 `public-e716c7658` 切点仅作身份参考。

- `ut_project/results/input_inventory.json` 由 `UTProject` 生成，记录 `provided` 模式及登记的两份 RTL2Spec 文档和一份 RTL。启动 RTL 与 `INPUT-PROVENANCE.json`、接受清单及 RTL2Spec 原始证据副本的 SHA-256 一致，均为 `d03434327446802c0016133a4a69ab8b56adb4f48b091f21bc09cb2849024d8b`。本次构建使用 `ucagent-ut.yaml` 的登记配方，源文件和 top 如上，无附加文件、宏或 include 目录，`timing=false`，jobs=2，构建预算 1800 秒。登记的运行种子和 worker 数均为 1。
- `INPUT-PROVENANCE.md/json` 把交付绑定到文档任务 `task-000043`。已核对本地 `inputs/rtl2spec/validation.json` 的签名字段与交接记录，以及其九项工件摘要与实际文件。`inputs/context/` 中五份启动材料与历史捕获 manifest 的相应摘要一致。历史捕获配置 `rtl2spec.json` 仅在 manifest 中登记。
- RTL2Spec 中的 `Generic` 是叶块捕获标签，当前 UT 配置以派工和基线为准。RTL2Spec 的七项 `P-*` 用于定位静态行为。接受回执记录语义证明、仿真与形式化均为 `Unrun`。前序任务 `task-000110` 交接固定 RTL 和已接受文档，未产生原生构建。
- 启动输入不含父级源码。操作者于 2026-12-24 补充 `operator_inputs/specmiss-owner-resolve-20261224/`（下文简称“补充包”）。已核对 `SHA256SUMS` 的全部 11 项以及 `provenance.json` 中七份 Scala 原件的仓库路径及摘要。`bindings.json` 中提交与启动来源一致，076 的父级 RTL 摘要为 `7f4fa1fa2e2f440cf8c6bc5c6e573f5754a00fb4bb02d46e21d9491bec21c7ba`，076/018 叶 RTL 共用摘要与本轮实际文件相符。父级 RTL 的第 1638、1778、1918、2058 行分别实例化 `buffer`、`buffer_1`、`buffer_2`、`buffer_3`。
- 补充包 `review.md:3–9` 的结论逐项对照下文所列原件。当前启动盘点仍登记原两份文档与叶 RTL。补充源码提供与叶实现独立的激励来源和集成约束，在结构化条目中以 `inferred` 标注并列出待确认动作。叶结构诊断也标为 `inferred`，各自保留来源。启动草稿及 RTL2Spec 的文档验收不足以确认独立功能语义。

## 2. 工程入口与 DUT 边界

托管工程采用 `ut_project/workspace.json` 的 schema 2 单 DUT 入口，DUT 键与 testbench 均为 `spec_miss_a_buffer`，bench 根为 `ut_project`。使用 `ut_project/tests`、`ut_project/conftest.py`、`ut_project/env/__init__.py` 和 `ut_project/docs/spec/{design,verification}/spec_miss_a_buffer.md`，保留 env、transactions、model、checker、coverage、tests 的职责边界。启动根目录的 `workspace.json` 和上下文 README 记录原仓库 `testbenches/spec_miss_a_buffer` 的路径。后续派发 6.2 前，按托管配置复核 `ut_project/conftest.py` 和 `ut_project/env/__init__.py`，当前两者均未实现。将缺失的环境入口纳入同一托管计划，由 fixture 调用其中可复用的原生 reset/idle 助手。按登记种子构造 DUT，在第一次推进仿真前登记实例，并确保各退出路径完成清理。事务驱动、监控和独立校验仍在各自后续阶段实现。

叶块每拍从父级接收至多一项，维护本切片的待决和可交付请求。MissQueue 负责选择预约及产生消解决定。父级负责选路、winner 元数据、跨切片广播与唯一性，并向请求源汇总提交指示。叶块观察截止于目标 A 接受及本地提交指示。原请求方 A 通道的接受、目标服务、返回路由和原请求方响应消费需要集成证据。

### 物理接口与采样

逐项核对 `inputs/rtl/SpecMissABuffer.sv:47–88` 与 `inputs/rtl2spec/evidence/ports.md:8–49`，名称、方向、位宽、行号全部一致，共 42 个端口，27 输入、15 输出。生成 top 无运行参数，结构上有两个存储项。占用在时钟上升沿更新，高有效 reset 异步清零，占用资格与数据寄存器的物理内容分开观察。

| 接口 | 方向、宽度与对端 | 采样和观察边界 |
| --- | --- | --- |
| clock、reset | 各 1 位输入，由系统驱动 | 常规事务在复位低的采样沿记录，复位断言另记录传播稳定点 |
| 入口 `io_enq` | 父级输入 valid、十字段 payload、speculative 1、committed 1、owner 2、ID 4，叶输出 ready | 上升沿的 valid 与 ready 同为 1 才记录本地接受，元数据在该握手有效 |
| 出口 `io_deq` | 叶输出 valid 和十字段 payload，目标输入 ready | valid 高时可逐字段比较，只有 valid 与 ready 同为 1 的上升沿才记目标接受 |
| `io_resolve_{0,1,2}` | 父级广播的三路输入，每路 valid 1、预约 ID 4、commit 1 | 以通道号标识 owner，无 ready。仅 valid 高才使用 ID 与 commit |
| `io_committed_{0,1,2}` | 叶输出给父级的三路 1 位组合指示 | 独立于目标 A ready。与本拍决定一起采样，无消费握手或待决/命中计数 |
| payload（入口、出口同形） | opcode 4、param 3、size 3、source 8、address 48、reqSource 5、alias 2、vaddr 44、needHint 1、corrupt 1 | address 为物理字节地址，候选 vaddr 是块粒度编码。十字段出口与已接受入口逐项匹配，资格低时 payload 不参与事务判定 |

驱动本拍输入后等待组合稳定，在更新该拍寄存状态的上升沿前取同一份快照。快照包含入口握手信号和有效数据、三路决定和指示、出口握手信号和有效数据。边沿后更新独立事务账并在下一拍比较后果。设 `N` 为候选实际接受的采样沿，消解在接下来的周期呈现并于 `N+1` 沿采样，提交指示也取这个决定周期的稳定值。可交付但受阻的项待真实出口握手结清。

### 生产者的合法输入和决定

- **预约和实收。** `DCacheWrapper.scala:971–987` 定义候选及消解的通道和预约 ID。`MissQueue.scala:1674–1718` 和 `SpecMissReservation.scala:28–94` 从实际空闲项选择预约，按物理块检查冲突并为普通请求预留分配次序。候选带块对齐 paddr，通道由请求地址和预约 ID 的选择函数给出。`CustomL1L2Fabric.scala:137–159,175–184` 限制有效通道，普通 A 与该通道候选仲裁，真实 `candidate.fire` 才进入预约账。只宣告 valid、输掉仲裁或下游入口拒收的候选，均未实收。
- **winner 与本地接受。** `CustomL1L2Fabric.scala:186–205` 对每切片使用已 fire 且与仲裁输出同 paddr 的候选形成 winner，请求确已入本地叶口才登记身份。获选的 `(speculative, committed)=(1,0)`，owner 为 0、1 或 2，ID 为对应预约 ID。无 winner 时标记为 `(0,1)` 且 owner/ID 为零。锁定父级 RTL 第 1157–1166、1638–1676 行印证第一切片三路选择。受阻期的入口元数据可呈现无 winner，检查仅在实际握手时锁存 winner 身份。owner=3 及标记 00/11 超出此正常生产者域。
- **候选字段。** `CustomL1L2Fabric.scala:137–154`、`MissQueue.scala:1700–1708` 分别给出组包和原字段。`Bundles.scala:18–28,119–123` 给出 AcquireBlock opcode=6 和按权限前史选择的 Grow 编码 NtoB=0、NtoT=1、BtoT=2。`BusKeyField.scala:24–29` 的 `CPULoadData` 编码为 2。父级 RTL 第 487–500、561–595、670–705 行印证当前生成值，块长 64 字节，size=6，候选 paddr 低六位为零，vaddr 取原字节虚址的 [49:6]，alias 取生产者 alias 的低两位，needHint 来自 prefetch，候选 corrupt 为 0（例如父级该切片第 1667–1669 行）。这些值限定候选用例。普通 A 的字段合法域仍需其来源和消费方合同。
- **两种 ID。** 候选在仲裁前用本地 ID 生成 TL source，TLXbar 按输入端口的 source 空间进行映射（`CustomL1L2Fabric.scala:52–65,141–145,184`）。当前生成父级见第 487–500、715–726 行，候选路径分别用前缀 `2'h1` 或 `2'h0` 与零扩展后的本地 ID 组成 8 位 source。向叶出口比较完整 source，决定匹配使用 4 位预约 ID 与 owner。合法正例可选带非零路由前缀的候选，使两者数值可区分。切片与输入通道的相容性需由父级选路前史确认，例如生成 RTL 第 777–786 行。
- **下一拍消解。** `MissQueue.scala:1316–1342,1640–1669` 和 `SpecMissReservation.scala:102–130` 以 `candidate.fire` 为 `N` 沿 capture 的有效性，逐 owner 寄存预约 ID 与行信息。无复位跨越时，`N+1` 沿按同 owner/ID 采样有效 resolve。有效预约是消解前提。授权还要求 S2 是持此预约的准确新分配，满足请求有效、SpecMiss 身份、ID、块、alias 和目标可用的配对，并满足无拒绝、无已有块或合并、冲突组胜出、无 WBQ 阻塞、未取消且无 WFI。若该预约已实收而授权条件不成立，例如 S2 取消，同拍发出 valid 的 `commit=0` 撤销。复位低的合法历史只允许此一拍延迟。多拍背压场景可让已经提交且尚未交付的项等待，不能用延迟若干拍的消解决定制造生产者合法性。

### 四切片义务与叶级可观察性

`CustomL1L2Fabric.scala:188–218` 给每个输出切片各建一份缓冲，按 owner 把三个 resolve 槽广播给四个切片。对每路有效决定，四切片 `matched` 合计恰一，`committed` 至多一，由父级按 owner 做 OR（生成父级第 2389–2403 行）。`SpecMissABuffer.scala:48–56` 单独声明每片同 owner 至多匹配一项，两侧约束合起来才排除有效决定的重复命中。各切片可并行接受候选，同一个叶每拍仍只接受一项。

当同 owner/ID 在别的切片有实际预约前史，本切片的相同广播可以合法无命中。此时不得造成该 owner 的本地提交脉冲或影响本地无关事务。整体无预约的孤立决定只有诊断用途。`SpecMissABuffer.scala:18–28,48–56` 声明的 `matched` 和 `pending` 未出现在叶 RTL 第 77–88 行的导出端口。父级 Scala 读取 matched 来约束命中，生成父级只暴露 committed 汇聚。叶试验可用实收前史和后续出队后果核对行为。本地 committed=0 也可能是有效撤销，单凭这一位无法辨别实际命中、撤销或命中笔数。父级唯一性需要可观测四切片 matched 或所有相关切片的独立事务轨迹，并核对消解输入及所有生存后果。`pending` 同理只能由明确前史支持其推定状态，或由另有身份绑定的外部观测支持。

## 3. 叶行为候选与对照设计

| 行为族 | 本地期望和观察 | 依据边界 |
| --- | --- | --- |
| 入口与容量（P-ENQUEUE） | 只有有效入口握手入账。分别观察空、单项、满时释放与下一拍接受，核对拒收数据没有交付 | 两项结构、拍前满时无当拍补入及无入口直通为叶静态候选。容量策略和受阻稳定性保留 OPEN |
| 队头和交付（P-HEAD） | 目标只接受已具资格的最老幸存项，比对十个字段。用可区分的头尾和 target ready 控制比较等待、顺序及禁止越头 | 锁定父级说明候选等待 S2。具体 FIFO 策略、被阻塞队头与背压规则保留为叶候选 |
| 决定、撤销和放行（P-RESOLVE、P-COMMIT-BYPASS） | 已实收的本地候选遇到对应决定，授权使其可交付，撤销禁止其交付。比较目标可收时的存量头当拍放行，以及背压后撤去决定仍能交付 | 生产者限定合法决定的对象和时间。叶同拍放行、尾项资格及并发优先级仍是静态候选 |
| 提交指示（P-COMMIT-NOTIFY） | 独立核对决定拍的 owner 指示和目标握手，比较授权和撤销、本地命中和有其他切片证据的本地无命中 | MissQueue 以指示核对其授权，父级做 OR。仅从叶输出不能证明父级 A 接受或端到端去重 |
| 释放与压紧（P-COMPACT） | 对旧项出队、撤销、尾项授权与新项接受核对存活和交付次序 | 仅用符合实收至消解时钟关系的组合主张生产可达。两笔旧待决项在同一叶同时消解若无可达前史，保留为局部诊断 |
| 复位和恢复（P-RESET） | 稳定复位后观察空状态、无旧项交付和复位后首笔。无效拍的 payload 不用于判定 | 叶结构有高有效异步占用清零。解除相位和跨复位行为仍待集成合同 |

### 待实现的成对检查

1. **实收与仅 valid。** 以独立仲裁/接受事件指定候选实收，例中记录一个本地获选候选及其有效元数据。对照组在 `N` 沿输掉仲裁（例如实收为普通请求）或未获 ready，记录真实接受的身份。该候选在 `N+1` 没有由此次尝试派生的有效消解。在较早和无关决定都被隔离的历史下只应看见实际握手对应的输出。能同时观察 `candidate.fire` 和 `enq.fire` 的父级证据用于验证二者对应，纯叶用例只消费已给定的生产者历史。
2. **同预约授权与撤销。** 复位后从空叶开始，在 `N` 沿实际接受同一候选，在 `N+1` 沿给同 owner/ID 的有效决定。授权组独立准备无冲突的准确 S2 分配，另一组仅令该 S2 请求取消。令目标在决定拍停收并保持一个或多个周期。授权组在决定拍仅对应 owner 发出指示，目标接受计数仍为零。撤去决定后，ready 恢复时按原十字段恰收一笔。撤销组无提交指示，恢复后不得交付该候选，一个可区分的新合法请求可检查后续进度。目标常 ready 的补充对照单独核对存量头在决定拍立即出队的候选规则。expected 由入队前史和 S2 条件给出，不由 actual committed 倒推。
3. **本地授权与远端授权。** 对照 A 将候选路由至本切片并实际接受，对照 B 将该 owner 的合法候选实际接受于另一切片，记录独立的路由和 `N` 沿外部接受历史。两组的 `N+1` 均有合法授权，明确记录各自有效 ID。A 本地指示应置位，B 的相同 owner 本地指示应为零。本地可另有可区分的普通项，两组均对账其实际接受和唯一交付，核对 B 的决定无本地副作用。在纯叶用例中，远端预约是标注的外部前提，父级动态唯一性仍需四切片证据。故意施加错 owner、错 ID、迟到或重复决定时区分可由远端合法历史构造的情况与故障注入。
4. **判据的错误对照。** 用同一比较路径分别注入把 8 位 source 当预约 ID、忽略 owner、仅看 valid 即接受、背压后丢失已提交项、撤销后仍交付等单错误观察或模型变体。要求合法基准可通过，错误对照因指定的身份、时序或完成义务失败。每个实际叶测试都核对入口握手、决定拍的全部指示、有效出口字段、最终出口握手及在途结清。在有限观测窗内检查多余响应，窗口长度只用于测试收尾。

## 4. 待补独立依据

沿用接受文档「Sign-off 与开放项」中的全部 ID。

| OPEN ID | 关闭依据与承接方 |
| --- | --- |
| OPEN-CONTRACT-01 | 接口负责人确认普通 A 完整编码、corrupt 语义、无效/保留输入义务和预约 ID 合法复用边界。补充包限定了正常候选编码，owner=3、标记 00/11、重复匹配和同代重发仍无正常行为判据 |
| OPEN-INTENT-01 | 设计负责人确认容量和满时补入等性能策略、队头限制、同拍提交放行、背压保持和并发优先级，按条款补齐独立判据 |
| OPEN-PARENT-01 | 集成负责人把已核对的生产者及父级约束纳入正式输入，补四切片真实轨迹，以确认入口受阻稳定性、标签跨代隔离、跨切片唯一性及合法本地无命中 |
| OPEN-NOTICE-01 | 父级 OR 已有静态绑定。集成负责人提供原请求方 A ready 的实际驱动、A valid/ready 握手、允许延迟和去重合同及正反轨迹 |
| OPEN-RESPONSE-01 | 下游与集成负责人提供目标接受到最终响应及原请求方消费的配对、路由、错误和复位合同及轨迹 |
| OPEN-WAIT-01 | 正常消解的一拍约束不跨复位。父级和下游负责人确认仲裁和目标 ready 的公平性、适用等待上界，再建立有界检查。场景自身超时只用于执行收尾 |
| OPEN-RESET-01 | 复位与集成负责人提供解除相位、复位期间对端行为、旧标签/决定隔离和已交付请求/旧响应的处置规则及证据 |
| OPEN-EXEC-01 | UT 负责当前构建、独立模型与检查器对照、实际执行和功能/原生覆盖证据。形式化与其他超出本运行证据的义务保留各自状态 |

若取得缺失权威规格，按启动输入规则纳入版本化交付并重启后复核对应要求。独立规格残余与验证执行进度分别跟踪。

## 5. 覆盖目标与退出约定

按 `COVERAGE-POLICY.json`，原生 line 99%、branch 99%、toggle 90%。功能覆盖每个正权重组、点及交叉默认目标均为 100%，其他目标须由正式验证合同明确声明。保留必验场景和缺口审阅，按真实观察与比较采样。缺口须逐项说明缺需求、缺用例、缺观察或有独立依据的不适用，并保留受影响范围、承接方和关闭条件。

- **工作流和报告交付**要求所有已配置阶段通过各自 Checker，获得当前原生构建回执、实际测试运行及同轮功能/原生覆盖。逐项区分已触达、已比较、具备独立 oracle、已结清和仍缺证据。报告绑定当前 RTL、构建/工具、测试选择及精确 nodeid、实际使用的种子和覆盖归档，记录冒烟、功能、覆盖及缺口各自的结果，保留真实 FAIL、ERROR、UNCERTAIN 及原始证据。真实失败可随归因和证据如实交付，设施错误按门槛修复。
- **硬件验收**要求适用必验要求由合法场景、独立正确性依据、实际比较及完成义务支撑，配置的覆盖目标和审阅义务均满足。合法输入下的设计失败保留 FAIL，缺独立依据、未执行必验项、未结清义务或门槛未达到保留 INCOMPLETE。已有 OPEN 条目只可凭对应独立材料和运行证据关闭。

## 6. 检查点的观察与结清

`C-CANDIDATE-ACCEPT` 至 `C-OPEN-RESET-01`、`C-RESOLVE-DIAGNOSTIC` 和 `C-WAIT-LOCAL` 是待实施方案。叶环境以同一拍的稳定快照记录 `io_enq_{valid,ready}`、有效入口元数据、`io_resolve_{0,1,2}_{valid,bits_id,bits_commit}`、`io_committed_{0,1,2}` 和 `io_deq_{valid,ready}`。出口 `io_deq_bits_*` 十字段只在 valid 高时比较。入口 valid 高可记录刺激数据，只有握手才写入事务账并锁定身份。决定的 id/commit 由同通道 valid 限定。复位稳定点单独采样，常规事务只采复位低的上升沿。

每次接受分配测试侧唯一身份。比较器从预定的生产者前史和已采入口握手建立待偿义务，先独立预测提交资格、三路指示、输出身份与有效 payload，再和同拍观察比较。用下一拍的真实结果核对状态后果。撤销需要后续无交付证据，授权需要唯一真实交付，背压续拍仍需比较，正常排空后保留有界无多发观察。对实际走过的比较路径用身份、时序、内容和结清错误作成对自检。叶策略缺少独立依据的比较保持候选状态。

`MissQueue.scala:1328–1330` 断言同时有效的预约使用不同的 MSHR ID。`C-IDENTITY` 的合法同 ID 异 owner 对照使用各自独立的分配前史。连续复用时须有独立的旧预约结清和 ID 重新可用证据。忽略 owner 的单错误对照使用有区分力的错误观察或端口诊断，绝不把同一生产者同时持有同 ID 的两个决定登记为合法动态覆盖。合法的本地无命中由另一切片的实收历史给出，与同一叶的无关项允许并存。

无复位跨越且每笔实收候选都下一拍消解时，一个叶实例每个采样沿最多一个旧待决项。本地并发可用已授权的旧头与上一拍实收的候选尾。不同 owner 并不能让两笔旧待决项同拍在同叶合法消解。原静态质量复核对这类并发的描述作为端口诊断线索，受当前补充包的合法前史约束。三位指示只能观察当前输出，`matched` 和 `pending` 需依据前史或集成证据。对每类检查，后续验证规格须区分待实现、叶候选、集成承接和缺正式独立条款。

输入、功能检查和追溯均属设计阶段证据。当前构建、冒烟、功能与覆盖均待执行，执行义务保留在 OPEN-EXEC-01。

```yaml
kind: design
dut: spec_miss_a_buffer
behavior_groups:
- id: G-ADMISSION
  behavior: 候选预约、仲裁与叶入口接受，含普通 A 无 winner 的有效身份和本地容量背压
  source: operator_inputs/specmiss-owner-resolve-20261224/CustomL1L2Fabric.scala#L175-L205
  responsibility: MissQueue 预约，父级完成仲裁与有效 winner 编码，叶按实际握手记账并提供 ready。任意受阻元数据、满时补入策略按 OPEN 条目处理。
  requirements:
  - P-CANDIDATE-ACCEPT
  - P-WINNER
  - P-ENQUEUE
  - OPEN-PARENT-01
  - OPEN-INTENT-01
- id: G-PAYLOAD
  behavior: 候选组包、预约身份与 post-xbar TL source 的保留
  source: operator_inputs/specmiss-owner-resolve-20261224/CustomL1L2Fabric.scala#L137-L159
  responsibility: 生产者和父级定义字段及映射，叶只负责保存和转发实际接收的十字段，并按独立预约键关联决定。普通 A 字段许可保留待证。
  requirements:
  - P-CANDIDATE-PAYLOAD
  - P-IDENTITY
  - OPEN-CONTRACT-01
- id: G-RESOLUTION
  behavior: 接受后一拍的同 owner/预约 ID 授权或撤销及越域决定诊断
  source: operator_inputs/specmiss-owner-resolve-20261224/MissQueue.scala#L1640-L1669
  responsibility: MissQueue 确定时序、对象和授权条件，叶只作用于本地待决身份。出域编码、重复或错期决定须以单独的诊断边界承接。
  requirements:
  - P-PRODUCER-RESOLVE
  - P-IDENTITY
  - P-RESOLVE
  - OPEN-CONTRACT-01
- id: G-DISTRIBUTION
  behavior: 跨切片广播、局部无命中和全体唯一性
  source: operator_inputs/specmiss-owner-resolve-20261224/CustomL1L2Fabric.scala#L188-L218
  responsibility: 父级负责选路、广播及全体唯一性。叶通过本地提交和交付后果判定无关项隔离，matched/pending 须有前史或外部证据。
  requirements:
  - P-CROSS-SLICE
  - P-RESOLVE
  - OPEN-PARENT-01
- id: G-DELIVERY
  behavior: 队头资格、决定拍放行与背压后有序交付
  source: inputs/rtl/SpecMissABuffer.sv#L136-L145
  responsibility: 叶负责本地头项资格、十字段保持及真实目标 A 交付。队头策略尚待独立确认，系统进度依赖消费者 ready 及仲裁。
  requirements:
  - P-HEAD
  - P-COMMIT-BYPASS
  - OPEN-INTENT-01
  - OPEN-WAIT-01
- id: G-NOTICE
  behavior: 叶按 owner 输出提交指示，父级汇聚并影响原请求方 A
  source: operator_inputs/specmiss-owner-resolve-20261224/CustomL1L2Fabric.scala#L207-L218
  responsibility: 叶负责决定拍三路指示。父级负责按 owner 汇聚，原请求方 A 接受和去重由集成证据负责。
  requirements:
  - P-COMMIT-NOTIFY
  - P-CROSS-SLICE
  - OPEN-NOTICE-01
- id: G-COMPACTION
  behavior: 已交付或撤销项释放、旧幸存项保序及新实收项追加
  source: inputs/rtl/SpecMissABuffer.sv#L146-L211
  responsibility: 叶负责本地可达并发的存活、次序和交付。双待决和特殊并发须论证生产前史，尚待独立规定优先级。
  requirements:
  - P-COMPACT
  - P-ENQUEUE
  - OPEN-INTENT-01
- id: G-RESET
  behavior: 本地异步占用清空、有效性恢复和跨复位边界
  source: inputs/rtl/SpecMissABuffer.sv#L207-L212
  responsibility: 叶负责复位后无旧项提交及首笔新项可观察后果。上下游复位相位及旧决定、标签、响应由集成合同承接。
  requirements:
  - P-RESET
  - OPEN-RESET-01
- id: G-RETURN
  behavior: 真实目标 A 接受后的目标服务、回程路由和原请求方消费
  source: inputs/rtl2spec/SpecMissABuffer_design_document_zh.md#开放项
  responsibility: 叶观察截止于目标 A 接受。服务、错误和 TL source 回程对应关系由下游及父级按事务轨迹负责。
  requirements:
  - OPEN-RESPONSE-01
requirements:
- id: P-CANDIDATE-ACCEPT
  statement: 候选只有在所选有效通道上完成 candidate.fire 才产生预约；本切片入口以实际 enq.fire 记录一项。
  precondition: 复位低，合法空闲 ID、无占用块冲突，候选参与通道仲裁。
  observation: 父级采候选 valid/ready、选路及本地入口握手；叶单测只消费已知的生产者前史并采实际入口。
  timing: 同一接受沿记录身份；仅有 valid 的尝试不建立下一拍决定的义务。
  source: operator_inputs/specmiss-owner-resolve-20261224/MissQueue.scala#L1674-L1718
  basis: inferred
  next_action: 将锁定生产者约束纳入正式启动合同并复核，保留实收与仅 valid 的区分。
- id: P-WINNER
  statement: 供本切片实收的同址获选候选以 (speculative, committed)=(1,0) 携带 owner 0–2 和对应预约 ID。无 winner 的普通输入为 (0,1)，owner 和 ID 为零。
  precondition: 父级仲裁输出有效，本切片完成入口握手，至多一个 candidate.fire 且地址相符。
  observation: 父级采实际 winner 前史和叶入口位；叶单测在握手沿比较有效元数据及后续身份效果。
  timing: 受阻期不要求预先呈现获选者身份；每叶每拍最多接受一项。
  source: operator_inputs/specmiss-owner-resolve-20261224/CustomL1L2Fabric.scala#L175-L205
  basis: inferred
  next_action: 将锁定生产者约束纳入正式启动合同并复核，保留实收与仅 valid 的区分。
- id: P-CANDIDATE-PAYLOAD
  statement: 获选候选为 AcquireBlock，opcode=6，64B 块、size=6，reqSource=CPULoadData(2)，param 为适合权限前史的 Grow。保留对齐 paddr、块粒度 vaddr、alias、prefetch
    对应的 needHint 和候选 corrupt=0。
  precondition: 使用有锁定组包、路由及权限前史的有效候选。普通 A 的全字段合同另见 OPEN-CONTRACT-01。
  observation: 从生产者前史组装预期并对照实收快照，在有效出口逐项比较十字段。
  timing: 入口按实际接受沿捕获信息，出口 valid 低时无数据判定。
  source: operator_inputs/specmiss-owner-resolve-20261224/CustomL1L2Fabric.scala#L137-L154
  basis: inferred
  next_action: 用正文对应 Bundles.scala、BusKeyField.scala、MissQueue.scala 和锁定父级 RTL 校验组包例，纳入正式启动合同后复核。
- id: P-IDENTITY
  statement: 消解决定按 owner 和 4 位预约 ID 关联。8 位 post-xbar TL source 是传输字段，保留完整重映射值。
  precondition: 有实际接受的候选及通道/source 映射，选可由非零路由前缀区分这两个值的对照。
  observation: 实收的 owner、ID 与 source，决定通道和 ID，最终出口完整 source。
  timing: 入口握手绑定身份，决定拍按预约键关联，出口有效时比较 source。
  source: operator_inputs/specmiss-owner-resolve-20261224/CustomL1L2Fabric.sv#L715-L726
  basis: inferred
  next_action: 复核同父级 Scala 52–65、141–145、184 行和父级 RTL 487–500 行的绑定，将规则纳入正式启动合同并建立 ID/source 错换反对照。
- id: P-PRODUCER-RESOLVE
  statement: 实收候选在下一拍按同 owner/预约 ID 发出有效消解。准确的新 S2 分配满足授权条件才 commit=1，已有预约而未授权时发出有效撤销。
  precondition: 从 candidate.fire 建立预约且无复位跨越。授权需有效 SpecMiss 请求、相符 ID/块/alias、可用目标，以及通过冲突、取消、拒绝、合并、WBQ 和 WFI 等准入条件。
  observation: 父级采候选 fire、预约配对和 S2 分配条件以独立判定 commit 位；叶采有效决定、同拍指示和后续目标接受。
  timing: 接受于 N 沿，决定于 N+1 沿采样；合法未实收的候选不产生其决定。
  source: operator_inputs/specmiss-owner-resolve-20261224/MissQueue.scala#L1640-L1669
  basis: inferred
  next_action: 对照 MissQueue.scala 1316–1342、1674–1718 行和 SpecMissReservation.scala 102–130 行，建立授权、取消和未实收对照，纳入正式启动合同。
- id: P-CROSS-SLICE
  statement: 有效决定广播四切片，合计匹配恰一，提交至多一。若实际预约在其他切片，本切片应无该决定的提交或交付副作用。
  precondition: 各决定拥有对应的生产者接受和选路前史，切片内部和跨切片满足唯一性。
  observation: 叶有三路 committed 及出队后果；四片 matched/独立轨迹、各片通知及父级 OR 由集成采集。
  timing: 每路 valid 的决定拍核对四切片并行结果；再以目标恢复后的实际接受结清叶义务。
  source: operator_inputs/specmiss-owner-resolve-20261224/CustomL1L2Fabric.scala#L188-L218
  basis: inferred
  next_action: 确认 SpecMissABuffer.scala 48–56 行每片至多一项的约束在集成运行中成立；提供四切片轨迹及正式启动合同。
- id: P-ENQUEUE
  statement: 本地候选容量为两项，拍前满时即使当拍释放也不接受新项，空叶新项没有同拍直接交付。
  precondition: 复位低，用可区分的条目建立空、单项、满的握手历史。
  observation: 同一快照比较入口实际接受和出口接受，在释放后观察下一拍许可并排除被拒数据。
  timing: 对比填满、释放当拍与下一拍，区分上升沿前握手和边沿后状态。
  source: inputs/rtl/SpecMissABuffer.sv#L136-L152
  basis: inferred
  next_action: 以独立条款确认容量、满时补入和空时旁路策略，保留生产者受阻元数据边界。
- id: P-HEAD
  statement: 待决项不得在授权前成为可交付请求；候选叶策略为由最老幸存合资格头项驱动出口，按接受身份交付全部十字段。
  precondition: 实际接受的普通项或候选，有明确决定和目标 ready 历史；无复位跨越。
  observation: 有效出口比较预期项十字段和身份。背压检查有效数据，握手时才结清；待决头未放行时验证无提前或越头交付。
  timing: 组合稳态采出口，逐沿核对有序接受。
  source: inputs/rtl/SpecMissABuffer.sv#L136-L145
  basis: inferred
  next_action: 按生产者批准与撤销合同构造前史，由设计负责人独立确认精确队头策略和背压保证。
- id: P-RESOLVE
  statement: 本地决定选择本拍前已接受、尚待决定且同 owner/预约 ID 的请求，撤销后禁止交付。
  precondition: 无复位跨越，有实际本地或远端预约。单叶压力对照另标合法性。
  observation: 对账先前实收、决定三路和后续目标握手；已撤销项须无出口接受，无关项仍保留其义务。
  timing: 合法消解在实收后下一拍；当拍才入队的新项不参与先前预约的决定。
  source: inputs/rtl/SpecMissABuffer.sv#L119-L146
  basis: inferred
  next_action: 用锁定 MissQueue/GrantRegister 的独立生产者前史建立叶对照，确认叶级匹配、取消及标签世代合同。
- id: P-COMMIT-BYPASS
  statement: 匹配授权可当拍开放已入队头项，目标受阻时已提交项跨拍保留资格和完整 payload。
  precondition: 复位低，先实收候选，下一拍精确授权；分组驱动目标可收或停收。
  observation: 对照决定与出口 stable snapshot、目标恢复时的十字段和唯一握手。
  timing: 连采决定拍、决定撤去后的停收拍和最后接受沿。
  source: inputs/rtl/SpecMissABuffer.sv#L136-L145
  basis: inferred
  next_action: 以独立条款确认头项即时放行、提交后的保持和允许的取消边界。
- id: P-COMMIT-NOTIFY
  statement: 本地授权命中在相应 owner 通道产生组合提交指示，支持目标停收情形；撤销或合法本地无命中不会产生该指示。
  precondition: 本拍有独立生产者历史支持的一路或多路决定，按 owner 将有效预约区分。
  observation: 一次快照采全三路指示和目标握手；远端本地无命中用独立前史支持，零指示单独不能判定 matched。
  timing: 决定输入稳定后的同拍比较，不把当拍指示计为目标接受。
  source: operator_inputs/specmiss-owner-resolve-20261224/MissQueue.scala#L1640-L1669
  basis: inferred
  next_action: 用同拍提交和撤销、可收和背压、远端与本地前史独立对照。独立确认本地时序及按 owner 聚合后的 A 接受。
- id: P-COMPACT
  statement: 本地保留未撤销且未交付的旧项，按旧次序先于实际接受的新项。
  precondition: 以实收、及时消解及目标 ready 构成并发前史。无法给出真实前史的双撤销等组合按端口压力单列。
  observation: 比较边沿前后可观察头项、全通道决定和最终交付序列，核对无丢失、无重复。
  timing: 边沿结束后以存活身份描述状态变化，再逐后续目标接受结清。
  source: inputs/rtl/SpecMissABuffer.sv#L136-L211
  basis: inferred
  next_action: 独立确认并发优先级，并用父级实收历史筛查生产可达组合。
- id: P-RESET
  statement: 结构候选为高有效异步清空占用，稳定后无有效出口和提交指示，复位后新接受项可正常交付。
  precondition: 先在复位低构造空、已提交或候选在途前态，跨复位对端规则另见 OPEN-RESET-01。
  observation: 复位前后对比握手及全部提交指示，复位后追踪可区分的首个真实接受，避免将残留数据当事务。
  timing: 复位传播稳定点单独采样，常规握手账只采复位低时钟沿。
  source: inputs/rtl/SpecMissABuffer.sv#L207-L212
  basis: inferred
  next_action: 复核稳定状态的叶行为和复位协议，取得跨复位独立合同后再裁定异常轨迹。
- id: OPEN-CONTRACT-01
  statement: 完整 payload 合法域、早到或迟到决定、owner=3、标记 00/11、重复匹配和同代重发的行为边界待确认。
  precondition: 候选组有已知字段约束，普通 A 或越出正常预约前史另列。
  observation: 比较外部握手和结果，仅把超域探针作为结构诊断。
  timing: 标签复用和同代重发的许可、时点及后果待确认。
  source: inputs/rtl2spec/SpecMissABuffer_design_document_zh.md#开放项
  basis: open
  next_action: 请接口负责人交付版本化字段、权限、异常与标签世代合同，再补合法正反对照。
- id: OPEN-INTENT-01
  statement: 两条目容量、满时补入、待决头限制、放行、保持和释放优先级的独立设计要求待确认。
  precondition: 合法请求和决定，有并发、阻塞或边界历史。
  observation: 比较候选行为的不同目标/入口序列，保留静态诊断。
  timing: 容量刷新和同拍优先级以独立合同确定。
  source: inputs/rtl2spec/SpecMissABuffer_design_document_zh.md#开放项
  basis: open
  next_action: 由设计负责人确认策略与时序条款，然后绑定对应叶级可区分证据。
- id: OPEN-PARENT-01
  statement: 父级跨切片唯一、受阻入口行为与预约生命周期仍需正式合同和集成轨迹闭环。
  precondition: 有可区分的多切片实收、合法空闲/复用预约及按 owner 决定历史。
  observation: 对比实际候选与各叶接受、各切片匹配和提交，并独立核对路由及冲突条件。
  timing: 按接受、下一拍消解以及后续复用分别采样。
  source: inputs/rtl2spec/SpecMissABuffer_design_document_zh.md#开放项
  basis: open
  next_action: 由集成负责人提供锁定合同和四切片可回放轨迹；叶级前史模拟无全系统运行信用。
- id: OPEN-NOTICE-01
  statement: 本地提交指示后的原请求方 A ready 时序、实际接受、去重和错 owner 防护待确认。
  precondition: 合法确定的本地提交，也覆盖目标背压或原请求方无 valid。
  observation: 采四切片指示、父级按 owner OR、原请求方 A valid/ready 和实际握手。
  timing: 区分决定拍、汇聚、原请求方 A 接受和目标 A 接受。
  source: inputs/rtl2spec/SpecMissABuffer_design_document_zh.md#开放项
  basis: open
  next_action: 集成负责人提供请求方 A 消费合同、绑定和正反轨迹，核对允许延迟及去重。
- id: OPEN-RESPONSE-01
  statement: 目标 A 接受后的服务、返回归属、错误处理和原请求方消费待确认。
  precondition: 已实际观察目标接受并能独立跟踪 TL source 等回程身份。
  observation: 叶外采下游产生、父级路由和原请求方响应握手，逐身份对账。
  timing: 响应及消费的时序和复位保证待确认。
  source: inputs/rtl2spec/SpecMissABuffer_design_document_zh.md#开放项
  basis: open
  next_action: 集成及下游负责人明确服务、路由及复位约束并交付配对轨迹。
- id: OPEN-WAIT-01
  statement: 正常候选实收至决定已有一拍的生产者约束。仲裁等待和目标 ready 公平性、有限交付义务待确认。
  precondition: 无复位跨越，有未接受候选或已具资格但被目标阻塞的请求。
  observation: 用实际握手、等待长度和终态区分安全性与进度义务。
  timing: 不从测试超时推导设计上界。
  source: inputs/rtl2spec/SpecMissABuffer_design_document_zh.md#开放项
  basis: open
  next_action: 由父级和消费方确认适用公平性和有界时延，再建立相应完成检查。
- id: OPEN-RESET-01
  statement: 跨复位的对端行为、复位解除、旧决定/标签/响应隔离与已交付事务处置待确认。
  precondition: 存在待决项、已提交项、已交付项或旧决定时发生复位。
  observation: 叶观察占用后果与有效出口，集成观察请求方与下游后续事务。
  timing: 本地异步清零稳定点与系统复位解除/跨越事件分别采样。
  source: inputs/rtl2spec/SpecMissABuffer_design_document_zh.md#开放项
  basis: open
  next_action: 由复位与集成负责人提供解除相位、旧事务/标签隔离规范和相应正反轨迹。
checkpoints:
- id: C-CANDIDATE-ACCEPT
  requirement: P-CANDIDATE-ACCEPT
  stimulus: 独立选路上对比空闲 ID 的候选实收、输给普通 A 和入口受阻。先使其他申请和旧决定可区分。
  observation: N 沿记录候选 valid/ready、实际选路、叶 io_enq_valid/ready 和仅握手时有效的身份。N+1 核对对应 io_resolve 槽。候选侧仅父级采集。
  comparison: 用候选和仲裁的独立前史给出实收身份及下一拍义务。成功组在对应叶收一次，未收组不新增该候选决定；逐实际入口事件结清，不得凭 valid 创建项。
- id: C-WINNER
  requirement: P-WINNER
  stimulus: 选择三种合法 owner 的同址获选候选，配对无 winner 的普通 A 和入口受阻。
  observation: N 沿入口握手才锁存 payload.address、speculative、committed、owner、id，集成另采候选 fire 与 paddr。
  comparison: 按锁定父级仲裁和同址绑定比较胜出时 (1,0,owner,id) 及无 winner 时 (0,1,0,0)。受阻组不锁存受阻元数据。随后由有效决定与目标交付对账。
- id: C-CANDIDATE-PAYLOAD
  requirement: P-CANDIDATE-PAYLOAD
  stimulus: 选择有效候选及权限/路由前史，覆盖合法 Grow 的可区分样本、块对齐地址、alias、字节虚址到块号和 hint。普通 A 的边界变值待 OPEN-CONTRACT-01。
  observation: 入口握手采十个有效 payload 字段；出口 valid 高逐拍取同十字段，valid 与 ready 同为 1 的采样沿才记目标接受。
  comparison: 从上游 Bundles/BusKeyField、MissQueue 与父级组包推导 AcquireBlock(6)、权限 param、size=6、CPULoadData(2)、重映射 source、48 位对齐 address、alias[1:0]、vaddr[49:6]、needHint、corrupt=0。与入口实收及每个有效出口逐字段比较，以唯一交付或合法撤销结清。
- id: C-IDENTITY
  requirement: P-IDENTITY
  stimulus: 用非零路由前缀使 TL source 与预约 ID 可区分。对两次独立合法前史使用相同可用数值 ID 和不同 owner；同一前史 wrong-owner 单错误作为 checker 错误样本或叶级端口诊断。
  observation: N 沿实收 owner[1:0]、id[3:0]、source[7:0]；N+1 采三路决定及指示；出口有效时比较完整 source。
  comparison: 按 (owner,预约 ID) 配对，按生产者/互连映射比较 8 位 source。合法前史各自结清，错用 source 或忽略 owner 的错误变体必须被对照区分。同拍两个活预约使用同一 ID 超出已锁定生产者域。
- id: C-PRODUCER-RESOLVE
  requirement: P-PRODUCER-RESOLVE
  stimulus: 成对固定真实候选实收及 S2 预约键、块、alias 和目标资源，只改变 S2 取消或一项授权条件。另设输仲裁/未获 ready。
  observation: 父级 N 沿采 candidate.fire、通道和 ID；N+1 采 reservation、S2 分配条件和 valid/id/commit 三路。叶读取输入决定、三位指示和目标握手。
  comparison: 从 MissQueue 1316–1342、1640–1669 和 SpecMissGrantRegister 的一拍交接独立构造预期。实收每项下一拍精确决定一次，未获授权的实收项收到有效撤销，未实收不生此次决定。叶只验证给定前史的消费后果。
- id: C-CROSS-SLICE
  requirement: P-CROSS-SLICE
  stimulus: 本地实收与其他切片同键实收成对，远端组保存独立选路及 N 沿外部接受记录；可在本地放可区分普通项，或同拍另一个 ID 的候选。
  observation: N+1 采三路决定及 io_committed_0/1/2，记全部有效出口与真实握手。集成另采每片匹配证据、通知并核对父级 OR。
  comparison: 同 owner 的本地授权通知=1，远端授权本地通知=0；无关身份原样到达且恰好一笔。全体有效 resolve 匹配总数=1、提交总数≤1 需四片输入与匹配证据或可判定的完整事务轨迹。
- id: C-ENQUEUE
  requirement: P-ENQUEUE
  stimulus: 复位低，以正常实收建立空、单项、满。旧项在满时于同沿被目标接受，在选定合法驱动模式下让可辨新请求持续提出，直至下一拍实际接受。
  observation: 每个采样沿前稳定取 io_enq_valid/ready、io_deq_valid/ready 和相应有效数据，下一拍再测 ready。
  comparison: 按候选策略比较空时不直通、满时不补入、释放后恢复。入口只记真实握手，逐已接受身份排空，核对受阻尝试未多记一笔，未接受的数据未出现在出口。
- id: C-HEAD
  requirement: P-HEAD
  stimulus: 构造空、普通或已授权的头、下一拍决定前的待决头、正常双项排队和目标背压。合资格尾被待决头长期阻塞需要超出一拍消解域的诊断。
  observation: 组合稳态取 io_deq_valid/ready 及有效时的 opcode、param、size、source、address、reqSource、alias、vaddr、needHint、corrupt。
  comparison: 从独立接受/决定账检查资格与最老项，逐有效拍比较十字段，同一阻塞项连续比较至恢复。每项只由真实握手或独立取消原因结清。独立队头/保持规则保留 OPEN-INTENT-01。
- id: C-RESOLVE
  requirement: P-RESOLVE
  stimulus: N 沿接受候选，N+1 同键决定分别授权和撤销。用真实远端预约增加不同 owner/ID 的无关决定。valid=0 的标签只是无效数据；错 owner 同 ID 的并存刺激单列诊断。
  observation: 采实际入口、N+1 三路 resolve valid/id/commit 与三位提交、同拍及后续出口有效数据和真实握手。
  comparison: 用预录合法前史和 S2 决定关联拍前项。撤销身份禁止交付且无对应通知，授权身份唯一交付，无关项保留。配对同拍新实收的可辨身份验证旧决定无提前副作用，逐身份排空幸存项，在有界观察窗检查撤销身份和额外响应。
- id: C-COMMIT-BYPASS
  requirement: P-COMMIT-BYPASS
  stimulus: 单个存量待决头在 N+1 收合法提交，目标组分别 ready=1 及 ready=0。受阻组一拍后撤去决定，继续背压后恢复。另用正常旧已提交头与候选尾区分尾项授权。
  observation: 保存 N+1 稳态决定、出口 valid/ready、十字段与三位指示，再采下一拍和恢复沿。
  comparison: 以实收头和主动输入决定为基准比较即时放行候选规则。ready=1 当沿恰一笔，ready=0 当沿零笔，移除决定后仍逐拍保有相同有效头，恢复时恰一笔。尾项不得越过旧头，检查无多发。
- id: C-COMMIT-NOTIFY
  requirement: P-COMMIT-NOTIFY
  stimulus: 逐 owner 做授权与撤销，本地与有真实远端前史的无命中、目标 ready=0/1。
  observation: 在同一次决定拍稳定快照取三路 io_resolve 与三位 io_committed、目标 valid/ready；随后再次取三位。
  comparison: 由实际本地待决身份和给定决定给出三位期望。合法单叶同拍最多一个本地待决项，授权当拍仅相应 owner 有指示，撤销及远端无指示。核对无延迟/重复指示及真实目标交付，按 owner 的上层消费另见 C-OPEN-NOTICE-01。
- id: C-COMPACT
  requirement: P-COMPACT
  stimulus: 用较早已授权且背压的旧头和刚实收的候选尾，做头接受+尾撤销、头接受+尾授权、头阻塞+尾撤销。单项时对照旧项释放+新项实收。
  observation: 采决定沿前入口 ready/握手、三路决定与指示及出口有效头；更新后逐拍采新头和最终出口。
  comparison: 以独立身份账移除已交付及合法撤销的项，按顺序保留幸存项并追加真实新实收。尾项自身的授权须随该身份保留。按场景排空，无重复、遗漏、越头或错数据。双旧待决的同拍消解仅作为诊断。
- id: C-RESET
  requirement: P-RESET
  stimulus: 在空、受阻已提交及刚接受候选的前史分别施加高有效复位，异步组放在边沿之间。解除后先以新可辨身份实收。
  observation: 在断言传播稳定点比较 io_enq_ready、io_deq_valid 和三位 io_committed，不读无效数据；复位低后采首个真实入口及出口。
  comparison: 按本地占用清零候选规则，稳定后 ready=1、出口与指示无效，复位期间不建普通握手账。恢复后用新项唯一交付和无旧项响应作结清；跨复位旧决定及已交付义务需独立合同。
- id: C-OPEN-CONTRACT-01
  requirement: OPEN-CONTRACT-01
  stimulus: 正式字段和异常协议交付后，建立普通 A 边界和异常决定的合法前史；此前异常只设诊断对照。
  observation: 观察有效入口字段、决定和后续交付；必要时采生产者权限及世代。
  comparison: 接口负责人确认完整合法域及异常处理后才可以赋予独立正误判据。
- id: C-OPEN-INTENT-01
  requirement: OPEN-INTENT-01
  stimulus: 取得 FIFO/容量、保持和并发优先级条款后，以同一可区分前史对照代表性替代时序。
  observation: 采满时释放、待决头、已授权与撤销、出口背压及边沿前后握手。
  comparison: 以设计负责人独立条款裁定叶策略，已有静态候选比较不关闭此项。
- id: C-OPEN-PARENT-01
  requirement: OPEN-PARENT-01
  stimulus: 用可区分的多切片实收建立全局唯一性、阻塞和合法局部无命中轨迹。只在确认旧预约已结清且 ID 可重新分配后构造同 ID 复用。
  observation: 采各候选 fire 与各叶口实收、按 owner 广播的决定、匹配证据及后果。单独记录原请求源和叶入口的多拍阻塞。
  comparison: 集成负责人确认全局唯一、受阻和复用规则及可回放轨迹后，逐命中及事务收支结清。
- id: C-OPEN-NOTICE-01
  requirement: OPEN-NOTICE-01
  stimulus: 按 owner 产生实际本地提交，同时覆盖目标背压和原请求方 A 无 valid。
  observation: 分别采汇聚三位、原请求方 A valid/ready 和握手及目标 A 握手。
  comparison: 从集成正式消费时序验证允许延迟、去重和错 owner 防护，经真实握手结清。 同拍有通知但原请求方 A valid 低须记录零接受，取消或合法远端对照用全部切片的按 owner 汇聚期望验证。
- id: C-OPEN-RESPONSE-01
  requirement: OPEN-RESPONSE-01
  stimulus: 让可区分 TL source 的请求在目标 A 实收，并构造正常和错误返回。
  observation: 采目标 A、回程产生与路由、原请求方响应握手。
  comparison: 以集成路由/服务合同关联同一请求和最终消费；叶出口不得代替响应轨迹。
- id: C-OPEN-WAIT-01
  requirement: OPEN-WAIT-01
  stimulus: 对存在候选仲裁等待或已授权目标背压的轨迹，按待确认公平性提供服务。
  observation: 采接受、决定、目标 ready 的前史和等待至终态的拍数。
  comparison: 以版本化等待合同检查有界进度。测试收尾窗口只用于报告执行义务。
- id: C-OPEN-RESET-01
  requirement: OPEN-RESET-01
  stimulus: 在待决、已授权及已交付状态构造复位跨越，包含复用预约或旧回程。
  observation: 分别采本地稳定状态和上下游旧决定、新身份、实际响应。
  comparison: 依据正式跨复位时序和代际隔离合同核对后果，现有叶级复位观察不足以关闭。 空叶旧决定只可作为隔离后的端口诊断，不把相邻样本当复位协议证明。
- id: C-RESOLVE-DIAGNOSTIC
  requirement: P-RESOLVE
  stimulus: 分别测 owner=3、00/11、双旧待决、错键、同拍早到、迟到或持续/重复有效决定。各项标记越域原因，保留合法 N+1 对照。
  observation: 采同沿有效入口和决定、三位指示及后续出口，键复用记录原请求和新请求前史。
  comparison: 依据静态候选关系仅描述实现响应。早到单沿要在下一沿前撤去；持续输入和已复用标签另行记录。无正式异常合同前无功能正确性信用。
- id: C-WAIT-LOCAL
  requirement: P-HEAD
  stimulus: 构造空叶、已实收但未放行的头、目标背压、满时入口背压。待决头正例可在 N+1 给同键撤销且目标 ready=1，于取消沿前取得稳定的无选择快照。受待决头阻挡的已合资格尾及跨多拍未消解的轨迹单列诊断。
  observation: 用全通道稳定快照区分入口 valid 且无 ready、出口 valid 且无 ready、目标 ready 且无有效出口。空叶与待决头从实收前史区分。
  comparison: 每个等待点核对相应当拍无接受。实际被阻的有资格头逐字段保持，恢复后按后续义务结清。完全空闲的轨迹核对无额外响应，等待采样与进度门槛分开。
- id: C-INPUT-STABILITY
  requirement: OPEN-PARENT-01
  stimulus: 以两项实收建立受阻期。对约定持续请求的驱动模式，逐拍呈现同一新请求直至接受，做一个仅在相邻受阻沿改变 payload 的错误驱动对照。需独立父级数据确认真实上游保持条款。
  observation: 在各复位低的采样沿读 valid、ready 及 valid 高时的完整 payload；集成分别采原请求源与叶入口。winner 标记和身份只在实际入队后判定。
  comparison: 用驱动声明及授权保持字段检查相邻沿，记录故意篡改为输入诊断并验证监视器能拒绝。保持合同未确认前不把受阻 winner 元数据变化当硬件错。检查受阻期无接受记录，释放后按真实握手结清。
```
