
# l_credit2_decoupled 验证规格

本规格细化 `dut:l_credit2_decoupled`（RTL top `LCredit2Decoupled`）在 `public-9b0eeb0a5 / DefaultConfig` 下的验证场景、行为矩阵、独立判据、真实观察点和完成义务。需求、检查点与 11 个行为族沿用 [设计规格](../design/l_credit2_decoupled.md) 的稳定 ID。当前输入只有三份 RTL 和由 `UTProject(action="inspect")` 生成的盘点；`document_mode=derive`，没有独立协议、发送端、消费者或父级合同，因此 8 条本层候选要求仍为 `inferred`，6 条外部边界仍为 `open`，没有任何 `confirmed` 功能依据。

原交付 `previous_project` 的 `CASE-*` 划分仅作为场景复用线索；本轮已按当前设计规格的 11 个行为族、当前检查点 ID 和 RTL 闭包重新核对场景边界，不沿用旧基线运行、旧回执、旧覆盖率或旧判定。本阶段只形成可执行计划与缺口，不运行 DUT，不把 `planned` 写成 `PASS`，也不把实现候选写成独立正确性证明。

## 端口事务与采样相位

所有 `inferred` 场景均从公开端口构造历史；内部信号只可在后续实现阶段作事件诊断，不得生成 expected。

| 接口事件 | 生产者和接收端事务语义 | 沿前、沿后及完成相位 |
| --- | --- | --- |
| 登记发放 `io_in_lcrdv` | 链路控制代驱 `io_state_state[1:0]`；叶块根据沿前状态、池和占用决定并登记发放。该口没有 ready 或逐笔确认，每个登记为高的周期表示一份本地通知。 | 在非复位上升沿后传播稳定时读取 `io_in_lcrdv`，并在下一沿前复查保持。连续高周期逐周期计数；编码异步变化不得改写已登记输出。真实发送端取样属于 `CASE-SOURCE-CREDIT`。 |
| 入口提交 `io_in_flitv` / `io_in_flit[114:0]` | 发送端代驱在沿前稳定 valid 与完整 115 位 flit；正常发送必须使用同一复位区间内先前登记且尚未使用的额度。入口没有 ready 或逐笔确认。 | 在非复位上升沿前由独立账本判定资格并固定输入身份；实际写入发生在该沿。`accept`、写请求和 RAM 写使能若可绑定只作诊断，后续唯一身份交付或零项推进提供公开后果。 |
| 非零目标交付 `io_out_valid` / `io_out_ready` | 叶块组合呈现有效非零队首和十四个字段；下游代驱 ready 并消费。真实交付只在两者沿前同高时发生。 | 在非复位上升沿前同步采样 valid、ready 和全部字段；反压期间逐沿保持同一身份，握手沿销账一次，沿后才可呈现下一项。无效输出字段无事务语义。 |
| 零 opcode 本地消费 | 有效零 opcode 队首由叶块在内部移除，不形成外部 valid/ready 交付；下游 ready 不定义其完成。 | 沿前必须能区分队列有效、内部 opcode 和零项选择；移除在该沿至多发生一次。空队列残留 RAM 零值不得触发移除。仅见公开 valid 为低不足以证明内部消费。 |
| 额度结清 `io_reclaimLCredit` | 叶块组合表达本地已发未用额度是否为零；父级如何采样并结合 FIFO 排空执行回收或切换由 `CASE-PARENT-RECLAIM` 承接。 | 在事件沿更新传播后、异步复位传播后和无事件稳定周期读取。expected 来自独立额度账本，不由队列空、ready、状态或外部交付替代。 |
| 异步复位 `reset` | 高有效复位异步清除本地额度历史、发放登记和 FIFO 逻辑有效状态；旧未消费身份与未用额度按本地候选规则撤销。 | 在两个时钟沿之间断言，传播稳定后无需等待时钟即可读取 `io_in_lcrdv=0`、`io_reclaimLCredit=1`、`io_out_valid=0`；保持沿禁止接受、写入或旧项交付。释放本身不产生事务，恢复后只能使用新区间额度。 |

## 事务 API 与最小合法历史

### 稳定接口与输入准入

本层事务入口只由 `ut_project/transactions.py` 和 `ut_project/env/__init__.py` 提供；后续功能测试不得直接写 Driver、Bundle、DUT 引脚，也不得在 Execution 内自行推进额外时钟沿。`Flit(word, fields)` 与 `Flit.from_fields(word, **fields)` 在发射前冻结一个 115 位无符号原始输入字和按 `OUTPUT_FIELDS` 顺序排列的十四个字段期望：未知字段、缺失字段、布尔值、负值、越宽值、可变字段序列和字段数不足均立即报错。原始字是发送端的实际待驱输入，字段向量是独立比较依据，二者由调用方显式提供，比较器可以识别二者不一致，驱动路径不得用实际输出回填期望。

`env.set_controls` 与 `env.set_reset` 只改变稳定控制而不跨时钟沿；`env.cycle` 通过唯一 Driver 提交可选 flit，并把下一次上升沿交回唯一 Execution，返回同一次沿前/沿后快照；`env.drain` 和 `env.finish` 只在调用者保持的入口静默控制下完成有界尾部观察，不自动复位、补发或清债。公开方法使用显式关键字，未知参数、类型错误、越界控制、复位期间提交、没有旧额度的普通提交、在已有额度存在时错误声明零余额探针，以及同时给出 `flit=None` 与 `no_credit_probe=True` 的冲突输入，都必须在写入原生引脚、分配 UID 或推进时钟前被拒绝。省略 `set_controls` 中的单个控制表示保持现值；`cycle()` 不传 `flit` 表示一个合法的入口静默沿，而不是缺失字段。

事务阶段必须分开记账：

| 阶段 | 事务 API 证据 | 语义边界 |
| --- | --- | --- |
| 请求发射 | `CycleResult.offered`、`flit_driven` 和 `before.flit_word` | `offered` 是提交意图的本地 UID；只有沿前实际驱动有效端口及冻结原字后才能参与接受比较。发射不等于接受。 |
| 端口接受 | `CycleResult.accepted` 或 `rejected`；`ingress_eligible` 仅描述沿前资格候选 | 当前顶层没有入口 ready 或逐笔确认，故接受以独立账本决策及同沿可绑定实际写入事件共同记录。提交沿新登记的发放不能倒用于本沿，普通零余额提交在环境分配 UID 前拒绝。 |
| 可观察响应 | `after.valid`、`after.fields` 以及下一沿的 `before.valid`/`before.fields` | 非零队首在写入后的传播相位呈现；`io_out_valid=0` 时字段无事务语义。此层没有独立逐 flit 响应端口，呈现本身不等于交付完成。 |
| 事务结清 | `CycleResult.completed`、`zero_removed`，以及 `ledger`/`pending` 的 UID 状态 | `completed` 只由真实 `valid && ready` 上升沿的沿前握手产生；有效零项只在唯一内部移除时记 `zero_removed`；复位传播确认后未终结身份记 `cancelled` 且未用额度同步撤销。`finish` 只有在数据、UID 和未用额度均结清并核对至少两个静默尾沿后才成功。 |

内部余额、占用、写使能、读使能、指针和零项选择只用于事件观察或诊断，不得生成 expected。若所需内部观察缺失，`missing_observations` 与未决义务必须保留，不能从公开 `valid` 低电平推断零项已经完成，也不能以等待上限、复位清理或异常退出抹去原始欠账。

### 基础 API 的最小固定历史与独立判据

下一阶段的基础 API 正例计划复用 `CASE-GRANT`、`CASE-ACCEPT`、`CASE-NORMAL` 与 `CASE-RECLAIM` 各自适用于单笔历史的义务。调用前独立冻结非零入口字 `0x602580000000000857292d402c019`，并按 `OUTPUT_FIELDS` 顺序冻结十四个期望字段：

```text
(0x9, 0x401, 0x805, 0x25A, 0x5CA, 0x01, 0x100000000001, 1, 0, 1, 0, 1, 0x101, 0)
```

该向量由设计规格的入口位片表独立打包，反转打包顺序即可得到 115 位原始输入字；不来自 DUT 实际输出或运行时模型。非对称值分别覆盖等宽身份字段、地址高位和 MPAM 标志，可用于发现字段换序、截断、错误扩展和用 actual 自证。物理位序仅是本层 `inferred` 候选依据，`open` 的协议与字段语义仍由 `CASE-FLIT-SEMANTICS` 承接。

| 公开 API 操作 | 沿前到沿后的独立固定预期 |
| --- | --- |
| fixture 建立复位后空区间 | `latest.reset` 为假，发放和外部 valid 为假，结清为真，无 pending UID 或未用额度。 |
| `await env.cycle(link_state=2)` | 沿前入口静默且无旧额度；沿后登记一份发放，结清变低，仍无外部有效响应。该步只登记额度，本沿不接受 flit。 |
| `await env.set_controls(link_state=0)` | 不跨沿且保留已登记发放高电平及唯一旧额度；`link_state=0` 是候选禁发/隔离探针，不称为已确认生产状态。 |
| `write = await env.cycle(flit, ready=True)` | 沿前实际输入 valid 与原字匹配，旧额度为一，`flit_driven` 为真且 `ingress_eligible` 为真；沿前空队列不旁路呈现。沿后显示冻结的十四个字段，唯一 `offered` UID 被记为 `accepted` 并仍待交付，结清变高。 |
| `delivery = await env.cycle()` | 沿前 `valid && ready` 用同一字段向量完成真实握手，`completed` 等于先前 UID；沿后无有效响应且无新发放。`pending` 清空，账本只将该 UID 标为 `completed`。 |
| `await env.finish(timeout_cycles=0, observe_cycles=2)` | 不推进入口、不再复位；两个静默尾沿均无新的呈现、移除或发放，UID 与未用额度保持结清。 |

最小合法事务只使用“复位释放、先登记旧额度、后续沿用完整 flit 消耗该额度”的本地可达候选历史；`no_credit_probe=True` 仅作为独立越域/隔离对照，不纳入正常正例。准备实施的基础 API 测试还必须保留四组成对控制：只翻转冻结 QoS 期望最低位而保持实际输入原字不变，应在首次呈现处报告字段差异；保持 `ready=False` 并设置有限 `finish` 预算时，UID 必须保持 `accepted` 欠账；零余额普通提交必须在分配 UID 或推进时钟前拒绝；在两个独立空区间用显式单沿零余额探针与有旧额度正例对照，确认本沿新发放不能授权本沿提交。非法宽度、未知/缺失字段和冲突模式由现有环境自检覆盖，不重复借仿真结果制造信用。

上述调用序列是下一阶段待执行计划，不是本轮通过记录。端口可达性来自复位、实际登记发放和随后消耗的顺序；链路状态、发送端采样、字段协议、父级回收和跨端点复位仍缺独立合同，因此即使后续匹配也只能形成叶块候选结论，相关工作保持 `inferred`/`open`，五项原 `OPEN` 不得关闭。

## 行为族与结果域矩阵

矩阵仅使用 `planned`、`gap` 和 `out-of-domain`。`planned` 表示尚待执行的有限场景，不是通过；`gap` 表示缺少独立依据、观察或普遍证明；`out-of-domain` 表示由其他层或另一个授权验证对象承接。

| 行为族 | 正常完成与响应 | 边界、并发与背压 | 复位或取消 | 外部边界与残余 |
| --- | --- | --- | --- | --- |
| `G-CREDIT-DISBURSEMENT` | `planned`：`CASE-GRANT` 覆盖连续登记、同沿发放与接受及净余额转移。 | `planned`：`CASE-GRANT` 覆盖池等于占用时饱和；`CASE-GRANT-STATE-PROBE` 覆盖禁发编码和登记保持。 | `planned`：`CASE-RECOVERY` 覆盖复位撤销未用额度和复位后首发。 | `gap`：`CASE-LEAF-RULE-BASIS` 缺独立发放/状态/源端合同；`CASE-SOURCE-CREDIT` 由真实发送端承接。 |
| `G-CREDIT-SOURCE-BOUNDARY` | `gap`：`CASE-LINK-STATE` 缺合法状态表和转换规则。 | `gap`：`CASE-SOURCE-CREDIT` 缺发送端采样、连续计数、禁发保留和跨复位作废合同。 | `gap`：`CASE-SOURCE-CREDIT` 与 `CASE-RESET-COORDINATION` 缺对端旧额度作废证据。 | 由 LinkMonitor、发送端和复位负责人承接；叶块输出不能证明对端收到或使用额度。 |
| `G-INPUT-ADMISSION` | `planned`：`CASE-ACCEPT` 覆盖已有额度下的连续入口捕获和写入。 | `planned`：`CASE-ACCEPT-NO-CREDIT` 覆盖零余额无副作用；`CASE-CAPACITY` 覆盖满时拒绝。 | `planned`：`CASE-RECOVERY` 覆盖复位后旧身份不得重试。 | `gap`：`CASE-FIFO-EVENT-BINDING` 跟踪未导出的 accept/写请求/RAM 写使能。 |
| `G-FIFO-STORAGE` | `planned`：`CASE-BOUNDARY` 覆盖空首写、四槽满等待和首次释放；`CASE-FIFO-WRAP` 覆盖有序回绕。 | `planned`：`CASE-FIFO-WRAP` 覆盖非满同沿写读、净占用不变和模四回绕。 | `planned`：`CASE-RECOVERY` 覆盖逻辑有效状态撤销。 | `out-of-domain`：`CASE-FIFO-LOCAL-FULL` 的局部满且移除路径不能由顶层公开端口合法到达；`gap`：`CASE-FIFO-EVENT-BINDING`。 |
| `G-CAPACITY-INVARIANT` | `planned`：`CASE-CAPACITY` 覆盖空、满、满首次释放、并发和回绕的有限轨迹。 | `planned`：`CASE-CAPACITY` 核对 `I+P=4`、`Q<=P<=4`、`I+Q<=4` 与释放只影响后续采样。 | `planned`：`CASE-RECOVERY` 从四种 `(I,Q)` 前态重建复位起点。 | `gap`：`CASE-CAPACITY-PROOF` 缺跨周期普遍归纳和正式事件绑定。 |
| `G-NONZERO-DELIVERY` | `planned`：`CASE-NORMAL` 与 `CASE-DELIVERY-FIELDS` 覆盖单次握手、反压保持和全 115 位字段。 | `planned`：`CASE-NORMAL` 覆盖等待中写入后项、恢复后逐项交付；`CASE-BOUNDARY` 覆盖满队列背压。 | `planned`：`CASE-RECOVERY` 覆盖旧项不得在新区间交付。 | `out-of-domain`：`CASE-PER-FLIT-RESPONSE` 无独立响应/重放/错误端口；`gap`：`CASE-FLIT-SEMANTICS` 与 `CASE-SINK-PROGRESS`。 |
| `G-FLIT-PROTOCOL` | `gap`：`CASE-FLIT-SEMANTICS` 缺 opcode 合法域、字段语义、地址单位、保留位和 MPAM 合同。 | `gap`：`CASE-FLIT-SEMANTICS` 缺生产端打包与消费者重组；物理位片只支持局部表征。 | `gap`：`CASE-FLIT-SEMANTICS` 缺零编码协议依据；`CASE-RECOVERY` 只覆盖本地撤销后果。 | 协议、生产端和消费者共同承接；不以端口形状或 RTL 切片自证。 |
| `G-ZERO-CONSUME` | `planned`：`CASE-ZERO` 覆盖零项顺序、ready 高低、连续零项和并发写；`CASE-ZERO-EMPTY` 覆盖空读残留零。 | `planned`：`CASE-ZERO` 覆盖前项阻挡与零项同沿写入。 | `planned`：`CASE-RECOVERY` 覆盖未消费零项被复位撤销。 | `gap`：零 opcode 生产合法性由 `CASE-FLIT-SEMANTICS` 承接；`CASE-ZERO-EMPTY` 缺直接内部观察时保留分辨力残余。 |
| `G-RECLAIM-BOUNDARY` | `planned`：`CASE-RECLAIM` 区分 `I>0,Q=0`、`I=0,Q>0`、仅移除及同沿补发。 | `planned`：`CASE-RECLAIM` 覆盖禁发驻留、同沿发放/接受与最后一份使用。 | `planned`：`CASE-RECOVERY` 覆盖异步复位后结清为高。 | `gap`：`CASE-PARENT-RECLAIM` 缺父级取样、排空和切换合同。 |
| `G-RESET-BOUNDARY` | `planned`：`CASE-RECOVERY` 覆盖四种本地前态、无时钟沿断言、保持和新区间首笔事务。 | `planned`：`CASE-RECOVERY` 覆盖未用额度、未消费条目和两者并存；RAM 残留值不作 expected。 | `planned`：`CASE-RECOVERY` 核对复位传播后控制输出及释放后首个合格沿。 | `gap`：`CASE-RESET-COORDINATION` 缺父级时钟、同步释放、跨域及对端旧历史作废。 |
| `G-SINK-PROGRESS` | `gap`：`CASE-SINK-PROGRESS` 缺下游 ready 生成、公平性、等待上界和关闭合同。 | `planned`：`CASE-NORMAL` 只覆盖本测试主动施加并解除的有限反压轨迹。 | `planned`：`CASE-RECOVERY` 只覆盖本地复位撤销；关闭时未完成项由父级合同承接。 | 有限恢复不等于系统最终交付保证；等待期间不得未握手销账。 |

未分类项只有两类：115 位全组合、任意长度交错和真实双方生产历史属于大空间残余，由上述边界定向与后续确认后的抽样策略承接；协议字段合法集合、零项系统语义、父级回收/复位协调和下游进展尚未取得独立合同，分别保留在 `CASE-FLIT-SEMANTICS`、`CASE-PARENT-RECLAIM`、`CASE-RESET-COORDINATION` 与 `CASE-SINK-PROGRESS`，不并入“其他”兜底。

## 独立 oracle、对照与观察

当前所有本层候选场景的 oracle 都来自独立整数额度账本、输入身份 FIFO、冻结的 115 位输入和复位起点，而不是 DUT 内部 `I/P/Q`、指针、写使能或 RAM 数据。独立账本只在消费真实握手、确认有效零项内部移除或复位撤销时终结身份；`io_in_lcrdv` 和 `io_reclaimLCredit` 也不终结数据条目。由于原始协议合同缺失，这些账本只能执行 characterization：实跑匹配不能把 `inferred` 候选升级为 `confirmed`；遇到相位或字段差异时保留 FAIL，不改 expected 迁就实现。

代表性错误对照如下：

| 场景 | 正确候选规则 | 可区分的错误规则 | 观察点 |
| --- | --- | --- | --- |
| `CASE-GRANT` | 连续为高的每个登记周期分别计数；同沿发放与接受净额保持。 | 把连续高合并为一份，或让本沿新发放立即授权同沿入口。 | 沿后 `io_in_lcrdv`、后续 `io_reclaimLCredit` 和唯一身份交付。 |
| `CASE-BOUNDARY` / `CASE-FIFO-WRAP` | 四槽顺序 FIFO；空无旁路；满时拒绝；非满并发净占用不变；指针模四。 | 写入直通、覆盖满槽、释放槽位在同沿提前授权或回绕跳槽。 | 沿前 valid/ready/字段、沿后新队首及逐身份真实握手。 |
| `CASE-NORMAL` / `CASE-DELIVERY-FIELDS` | 反压保持同一非零队首；仅握手沿消费；全部 115 位按物理位片传递。 | 反压时撤低 valid、字段被后写覆盖、字段移位/串换或重复交付。 | 逐沿十四个输出字段、valid/ready 与输入冻结向量。 |
| `CASE-ZERO` / `CASE-ZERO-EMPTY` | 有效零队首每沿至多内部移除一次且不受 ready 门控；空队列残留零无效。 | 按 ready 决定零消费、同沿跨过多个零项或把空槽残留零再次消费。 | 后继身份推进、有效性与实际内部移除诊断；无绑定时记录公开后果分辨力。 |
| `CASE-RECLAIM` | 结清只预测 `I=0`，不预测 `Q=0`。 | 用 FIFO 空、ready 或一次交付代替额度账本。 | 空队列有额度、非空队列额度用尽、仅移除和同沿补发。 |
| `CASE-RECOVERY` | 复位异步清空本地历史；释放本身无事务；旧额度/旧身份不得重现。 | 只在时钟沿复位、释放即发放或旧 RAM/额度泄漏到新区间。 | 无时钟沿传播后、保持沿、释放后首沿、新区间首笔交付。 |

### 模型、实现位置与离线自检

独立模型实现在 `ut_project/model.py::ResourceModel`：`credits` 表示同复位区间内已登记但尚未使用的本地额度 `I`，每个单位为一份发放；`queue` 是逻辑 FIFO，每个单位为一份已接受的 115 位 flit，容量固定四槽。`Offer.uid` 使用 `(epoch, ordinal)`，序号在输入侧 `offer()` 分配，复位只递增 epoch，不从输出标签或物理 RAM 槽号反推身份。预测只接受调用方提供的 offer、ready 与 link_state，不读取 DUT actual、内部 RAM 或运行时状态。

比较与完成义务实现在 `ut_project/checker.py::CreditChecker`。它按同一次沿前/沿后快照比较 valid、十四字段、发放、结清和容量后果，并以 `offered`、`accepted`、`completed`、`zero-removed`、`rejected`、`cancelled` 分阶段记账；只有真实 `valid && ready`、确认的有效零项移除或复位撤销才能终结 UID。内部计数、写使能、写数据和指针只作带类型的诊断观察，缺绑定时保持未知，不能生成 expected。

`ut_project/tests/test_reference_model.py` 用固定原始字、RAM 字与字段向量完成离线正负对照：合法 FIFO/额度/复位历史应完成且无欠账；代表性错误包括借用本沿新发放、丢失同沿补发、反序 FIFO、越过队首消费零项、一次跨过多个零项、零项误受 ready 门控、截断 opcode、释放槽位提前授权、复位状态泄漏、十四字段逐一翻转及写地址未随实际写入推进。该定向模型自检在 `results/20261226T152232Z-5233f74d` 执行 31 项并全部通过；收据记录 `full_selection=false`、`native_duts=[]`，各项角色为 `selftest/modelcheck`。这证明模型可接受合法固定结果并拒绝上述错误规则，不是 DUT 功能、原生覆盖或独立协议合同的通过证据，`OPEN-SPEC-01` 与其余 `OPEN` 保持不变。

## 大空间与抽样策略

本 DUT 的控制空间可做边界定向，数据空间则不适合无意义笛卡尔积。额度与队列只覆盖四槽：空、未满、满、满首次释放、非满并发、连续发放至饱和、池等于占用及两次以上读写回绕。状态输入覆盖编码 `2` 的正常门控和 `0/1/3` 的隔离端口探针，但在 `CASE-LINK-STATE` 关闭前不把这些探针称为生产合法历史。字段空间使用一组非对称基准 115 位向量、逐字段单比特/单字段差分、地址高位、三项 MPAM、opcode 最高位零/非零对照；所有字段组合、协议保留位和真实生产者打包仍需 `CASE-FLIT-SEMANTICS` 合同。后续若取得协议与合法发送域，再在边界定向之上增加约束随机样本；随机命中不能替代合同确认，也不用于扩大非法激励。

## 完成义务与残余

每个非零身份必须且只能在实际 `io_out_valid && io_out_ready` 的上升沿沿前快照中销账一次；每个有效零身份必须在唯一内部移除沿销账一次；复位断言传播后，未消费的本地身份和未用额度统一标记为撤销；未用额度也可由合法消费耗尽。排空场景停止新入口并持续提供 ready，按起始账本中的剩余项逐沿结清，再观察至少两个无额外事件的采样沿。任何被驱动但既无真实交付、有效零移除、复位撤销，也无明确 `UNCERTAIN` 归因的身份都保持未完成，不得用超时、覆盖命中或退出码 0 代替。

本阶段结构化矩阵的所有 `planned` 条目仍是待执行计划。当前保留的关键缺口为：独立协议/状态/源端合同（`OPEN-SPEC-01`）、父级连接与跨域/进展证据（`OPEN-ENV-01`）、容量普遍性证明（`OPEN-REACH-01`）和未导出内部事件的可观察性（`OPEN-CHECKER-01`）。这些缺口在后续阶段分别由 active 有限轨迹、`deferred` 场景和 `out-of-domain` 边界承接；它们不会被本阶段文档或任何覆盖命中自行关闭。

## 结构化场景与矩阵

```yaml
kind: verification
dut: l_credit2_decoupled
behavior_matrix:
- scenario: CASE-GRANT
  outcome: 连续登记、非满饱和、同沿发放与接受及净余额转移
  status: planned
- scenario: CASE-GRANT-STATE-PROBE
  outcome: 禁发编码门控与 io_in_lcrdv 登记保持
  status: planned
- scenario: CASE-ACCEPT
  outcome: 已有额度下的连续入口接受与实际写入
  status: planned
- scenario: CASE-ACCEPT-NO-CREDIT
  outcome: 零余额 valid 无副作用且无延后重试
  status: planned
- scenario: CASE-BOUNDARY
  outcome: 空无旁路、四槽满等待与满后首次释放
  status: planned
- scenario: CASE-FIFO-WRAP
  outcome: 非满并发同沿写读及双向模四回绕
  status: planned
- scenario: CASE-CAPACITY
  outcome: 额度池、占用与总量约束的有限轨迹
  status: planned
- scenario: CASE-NORMAL
  outcome: 非零队首组合呈现、反压保持与恢复握手
  status: planned
- scenario: CASE-DELIVERY-FIELDS
  outcome: 十四字段全宽与单字段差分辨别
  status: planned
- scenario: CASE-ZERO
  outcome: 前项阻挡、相邻零项、ready 高低及并发写入
  status: planned
- scenario: CASE-ZERO-EMPTY
  outcome: 空槽残留零无效且不推进读指针
  status: planned
- scenario: CASE-RECLAIM
  outcome: 额度结清与 FIFO 排空分离及同沿补发
  status: planned
- scenario: CASE-RECOVERY
  outcome: 四种本地前态异步撤销并仅以新区间额度恢复
  status: planned
- scenario: CASE-LEAF-RULE-BASIS
  outcome: 本层候选发放、FIFO、交付、零项、结清与复位规则的独立正确性
  status: gap
  reason: OPEN-SPEC-01、OPEN-VERIFY-01。当前只有当前闭包和历史线索，缺独立合同；取得合同后须用独立期望复验受影响对照。
- scenario: CASE-CAPACITY-PROOF
  outcome: 顶层复位可达性与容量不变量普遍证明
  status: gap
  reason: OPEN-REACH-01。有限轨迹不能关闭普遍性，需同配置顶层归纳证明、实际事件绑定和非空见证。
- scenario: CASE-FIFO-EVENT-BINDING
  outcome: 直接观察接受、实际写入、零项移除及指针事件
  status: gap
  reason: OPEN-CHECKER-01。内部事件未导出，需原生绑定或等价同配置观察与独立 source map；公开后果只能支撑可区分部分。
- scenario: CASE-LINK-STATE
  outcome: 生产状态编码、合法转换与在途历史保留
  status: gap
  reason: OPEN-SPEC-01。缺 LinkMonitor 状态表、采样窗口、真实驱动路径和当前基线集成轨迹。
- scenario: CASE-SOURCE-CREDIT
  outcome: 真实发送端取样、使用、禁发保留与跨复位作废
  status: gap
  reason: OPEN-SPEC-01、OPEN-ENV-01。缺发送端合同、时钟连接和对端实际累计证据，叶块无对端确认口。
- scenario: CASE-FLIT-SEMANTICS
  outcome: 合法 opcode、字段语义、地址/MPAM 与消费者重组
  status: gap
  reason: OPEN-SPEC-01。缺协议修订、生产打包器和消费者合同，物理端口形状不能确认语义。
- scenario: CASE-PARENT-RECLAIM
  outcome: 父级结清取样、排空、回收或切换决策
  status: gap
  reason: OPEN-SPEC-01、OPEN-ENV-01。缺 LinkMonitor 连接、取样轨迹、回收许可和排空合同。
- scenario: CASE-RESET-COORDINATION
  outcome: 父级时钟、复位同步、释放次序与两端旧历史作废
  status: gap
  reason: OPEN-ENV-01。缺时钟/复位连接、同步释放和两端端点账本轨迹。
- scenario: CASE-SINK-PROGRESS
  outcome: 下游公平性、等待上界与链路关闭时未完成项终态
  status: gap
  reason: OPEN-ENV-01。缺下游 ready 生成、进展界限和关闭责任合同或证明。
- scenario: CASE-FIFO-LOCAL-FULL
  outcome: 支撑 FIFO 局部满且移除就绪的同沿换槽
  status: out-of-domain
  reason: 局部压力超出当前顶层复位可达流量，强制内部状态不能形成顶层见证；由支撑 FIFO 验证承接。
- scenario: CASE-PER-FLIT-RESPONSE
  outcome: 独立逐笔响应、重放或错误回执
  status: out-of-domain
  reason: 当前切点没有响应、重放或错误端口；响应类事务由上层接口负责人承接。
scenarios:
- id: CASE-GRANT
  requirement: LC2D-CREDIT
  stimulus: 链路控制代驱 io_state_state=2。复位后空队列且 io_in_flitv=0，逐沿观察四份登记发放及第五沿容量饱和。另从空区间只等沿 1 的首次发放，发送端在沿 2 使用这份先前额度并置 io_in_flitv=1、io_out_ready=0，容量仍许可发放；以沿
    2 保持 io_in_flitv=0 作对照，随后切到禁发编码并使用最后一份以辨别净余额。
  expected: DUT 沿后 io_in_lcrdv 在第一组依次为 1、1、1、1、0，连续高每周期登记一份。第二组沿 2 同时登记新发放并接受旧额度时 I 保持 1，对照组 I 变为 2；随后仅使用一份时，同沿组结清，对照组仍有一份。禁止把连续高合并、让本沿新发放授权同沿入口或在
    P=Q 时增发。
  oracle: CK-CREDIT。四槽固定配置与预定输入历史上的独立整数额度账本，从复位初值计算每次候选发放、接受和余额转移；不读取 DUT 内部 I/P/Q 作为 expected。状态编码和余额规则仍是 inferred 候选。
  completion: 逐沿比较沿后 io_in_lcrdv、保持相位和 io_reclaimLCredit；每个实际写入身份经真实握手、零项内部移除或复位撤销结清，未用额度由合法消费耗尽或复位撤销。
  status: active
- id: CASE-GRANT-STATE-PROBE
  requirement: LC2D-CREDIT
  stimulus: 从复位后的空队列和一份已登记额度开始，分别在非采样相位将 io_state_state 从 2 切到 0、1、3 中的一个，三个值各独立重建前态；入口保持无提交，分别采切换后但未到沿、禁发沿后、切回 2 后但未到沿及恢复沿后。保持编码
    2 的同历史作对照。
  expected: 禁发切换后至下一沿前 io_in_lcrdv 保持先前登记电平，禁发沿后为低；切回 2 在新沿前仍低，有空位的下一沿后才变高。无提交时禁发保持原额度，禁止状态切换自行清账或插入发放。
  oracle: CK-CREDIT。由复位初值、一次预定发放和无提交历史计算固定余额；编码 0/1/3 及其转换仅作端口探针，不当作生产合法状态表。
  completion: 观察三个编码各自进出编码 2 的相位及结清保持，逐沿对账高周期；结束时复位撤销未用额度。生产状态合法性另由 CASE-LINK-STATE 承接。
  status: active
- id: CASE-ACCEPT
  requirement: LC2D-ACCEPT
  stimulus: 复位后沿 1、2 保持 io_state_state=2 且无入口，取得两份额度。发送端代驱 io_in_flit[114:0] 与 io_in_flitv，在下游 io_out_ready=0 时连续两个上升沿送不同身份
    A、B，每沿一条。主组保持编码 2；对照历史在同样已有额度下切到禁发编码并保持反压。
  expected: 沿前已有额度时每沿发生一次入口接受、一次写请求及一次实际写入，连续两个 valid 沿是两项独立提交；禁发状态和下游反压均不直接挡住旧额度。禁止漏写、同沿双写、等待 ready 才写或合并相邻沿。
  oracle: CK-ACCEPT。由已预定且单独核对的旧额度、A/B 原始 115 位和发射次序计算事件；资格只使用沿前 I，不以本沿新发放或实际输出回填 expected。
  completion: 沿前记录资格、请求和输入身份，沿后若能绑定则记录实际写入及地址，随后恢复 ready 依次比较 A、B 的真实握手并观察空闲尾部；无内部绑定时保留直接写入相位的分辨力残余。
  status: active
- id: CASE-ACCEPT-NO-CREDIT
  requirement: LC2D-ACCEPT
  stimulus: 各从独立复位空区间开始，沿前 I=0，发送端代驱单沿脉冲 io_in_flitv 和独有身份 X。分别令该沿禁发和满足首发条件，io_out_ready=1；下一沿清 valid，若探针沿禁发则随后切到编码 2。两组均在已有登记发放的后续沿以旧额度资格送不同的合法对照项
    A。
  expected: 探针沿没有入口接受、实际写入或外部握手。允许发放的一组沿后照常登记首份且 I=1，禁发组不发。弃用 X 后无重试、延后写入或外部交付，实际有效交付仅 A 一次。
  oracle: CK-ACCEPT。由复位零余额、单沿 X 和后续合规 A 的历史形成判据；沿前余额为零阻止同沿使用新发放是当前候选规则，X 明确属于端口压力探针。
  completion: 核对探针沿和首发沿的写请求及写使能，持续观察至 A 握手和随后空闲沿；若只能观察公开端口，则记录 X 无公开副作用的证明边界。
  status: active
- id: CASE-BOUNDARY
  requirement: LC2D-FIFO
  stimulus: 从复位保持 io_state_state=2，源端不提交并先等四份逐沿发放。空队列时下游置 io_out_ready=1，发送端随后在同样 ready 下写入 A；首写沿后将 ready 拉低，用其余三份连续写入 B、C、D，保持满态至少两沿且禁止新入口。释放组提高
    ready 一沿，等待对照仍保持低一沿；释放后一沿拉低 ready 并保持编码 2。
  expected: 空队列时无读推进，A 首写沿无外部握手，沿后才呈现 A。满等待沿 Q=4 并保持 A 且无写读；释放沿只移除沿前 A，沿后 Q=3 且登记发放为低，下一沿才可登记新的发放并等待 B。持续阻塞对照无移除或新发放。禁止空旁路、覆盖、提前计入释放或重复交付。
  oracle: CK-FIFO。由预定 A-D 输入身份和四次额度许可建立独立 FIFO 与整数占用账本；四槽容量来自当前固定配置，空/满/释放顺序按当前候选规则预测。
  completion: 沿前记录实际写读和握手，沿后核对新队首与额度后果；用释放后登记的额度补写 E 并复核满边界，再持续提供 ready 按 B、C、D、E 的真实握手逐笔结清并检查无额外事件。
  status: active
- id: CASE-FIFO-WRAP
  requirement: LC2D-FIFO
  stimulus: 从复位空区间在编码 2 下取得四份额度，io_out_ready=0 时写 A、B，此时独立账本 I=2、Q=2。随后连续四个上升沿保持 ready=1 且入口 valid=1，依次提交 C、D、E、F；另保留一次只读和一次只写对照以区分净占用变化。
  expected: 四个并发沿依次实际握手 A、B、C、D 并写入 C、D、E、F，每沿读写各前进一槽，沿后 Q 均为 2。六次实际写入和后续六次移除覆盖读写地址 3 到 0 的回绕；只读/只写分别使 Q 减一/增一。禁止把新写项当旧队首、指针停留或跳项，也不得让满前释放提前增加本沿发放。
  oracle: CK-FIFO。以累计写入与消费次数模四独立预测物理槽次序，并以输入身份 FIFO 预测每沿旧队首和整数净占用；不读取 DUT 指针作为 expected。
  completion: 记录沿前写读事件与沿后新队首，比较 A-F 六个真实目标握手及空闲尾部；公开端口验证跨回绕顺序，精确物理指针若不可见则保留绑定缺口。
  status: active
- id: CASE-CAPACITY
  requirement: LC2D-CAPACITY
  stimulus: 复用 CASE-BOUNDARY、CASE-FIFO-WRAP、CASE-ZERO 的独立端口前态，逐沿同步采发放、入口请求及写入和队首移除。通过 CASE-BOUNDARY 构造四槽满且零余额的首次释放，另单列一次满时额外
    valid 探针并与合法满释放历史对照。
  expected: 从复位到排空逐沿比较 I+P=4、0<=Q<=P<=4、I+Q<=4，以及有额度接受与实际写入同沿。满时无接受或新发放，释放槽位只影响后续采样沿；额外探针不得扣额、形成新身份或延迟出现。
  oracle: CK-CAPACITY。由固定四槽容量、复位初值和公开历史维护独立 I/P/Q 账本，expected 独立于实际内部读数；该不变量当前仍是 inferred 候选和待证性质。
  completion: 逐沿对账全部观察事件与队列终态，保留空、满、并发和回绕的有限见证；跨全部可达历史的普遍归纳另由 CASE-CAPACITY-PROOF 承接。
  status: active
- id: CASE-NORMAL
  requirement: LC2D-DELIVERY
  stimulus: 从已核对旧额度写非零 A，沿后待其有效。下游代驱 io_out_ready=0，分别保持一个或多个采样沿；多沿组在等待中另用已发额度写非零 B。恢复前比较等待快照，随后提高 ready；另设无反压同字段单项作为交付相位对照。
  expected: 等待沿 io_out_valid=1，十四个字段等于 A，写 B 后仍为 A，等待期间无移除。恢复沿真实握手只取沿前 A，沿后才可呈现 B；禁止撤回 valid、改变字段、等待时丢项、抢先交付或重复。
  oracle: CK-DELIVERY。以写入前冻结的 A、B 完整字段向量和独立输入身份 FIFO 为比较来源；物理位序与有效规则当前为 inferred 候选。
  completion: 沿前同步采 valid、ready 和全部字段，分别比较 A、B 的真实握手及移除；停止入口并持续提供 ready 完成定向排空，再观察至少两个无额外事件的采样沿。
  status: active
- id: CASE-DELIVERY-FIELDS
  requirement: LC2D-DELIVERY
  stimulus: 测试实现前按设计规格的当前位片表冻结一组非对称 115 位基准输入和十四个期望字段，再为每个字段构造仅改变该字段的单比特/单字段差分输入；由发送端代驱在取得旧额度后送入，包含地址高位与三项 MPAM。相邻身份使用不同 opcode
    非零模式，并选一对在反压中写后项后恢复 ready。
  expected: 真实非零握手沿的十四个字段逐项全宽等于冻结输入向量，单字段对照只改变对应输出字段。禁止移位、字段串换、符号扩展、边界位丢失、读取后项或使用实测输出回填期望；无效输出字段无事务语义。
  oracle: CK-DELIVERY。独立测试侧按已冻结的 115 位输入和物理位片表生成期望，不从 DUT 或运行时模型回填；该 oracle 只表征物理传递，生产合法性和消费者语义由 CASE-FLIT-SEMANTICS 承接。
  completion: 保留原始 115 位和每个沿前真实握手的全部字段，按失败字段报告差异；核对每个输入身份恰好交付一次，等待样本另核对字段保持，排空后观察静默尾部。
  status: active
- id: CASE-ZERO
  requirement: LC2D-ZERO
  stimulus: 编码 2 从空队列取得四份额度。io_out_ready=0 时先用三份发送非零 A，再发送相邻零 opcode 身份 Z1、Z2，零项其他字段不同。保持 A 阻塞至少一沿，随后 ready=1 交付 A；Z1 成为队首时拉低
    ready，并用第四份同时写非零 B。下一沿 Z2 成为队首且 ready=1；第二轮互换两个零队首沿的 ready 值。另把给定零项改为非零 opcode 作为同位型对照。
  expected: A 未移除时两个零项不得越序。A 握手后的相邻沿分别消费 Z1、Z2，均无外部 valid 或握手，且消费与 ready 取值无关；零项与 B 写入同沿时净占用不变，B 随后才握手。非零对照在 ready=0 时保持等待。禁止跳零、同沿消费两个、按
    ready 门控零消费或把零项当目标交付。
  oracle: CK-ZERO。用独立分配的 A、Z1、Z2、B 身份和冻结 opcode 位型维护 FIFO 顺序；零分支和释放相位当前为 inferred 候选，零编码合法性仍为 open。
  completion: 逐沿记录公开 valid/ready 与后继身份推进，若能绑定则记录有效队首、opcode、零选择和实际移除；A、B 按真实握手销账，Z1、Z2 按实际内部移除销账，无法直接观察时保留分辨力残余。
  status: active
- id: CASE-ZERO-EMPTY
  requirement: LC2D-ZERO
  stimulus: 从空区间取得四份额度，连续四沿写入首项为零且其余为非零的不同身份序列，保持 ready=1 直到四项都移除。沿后读位置回到曾存零项的首槽，保持无入口并分别以 ready=0、1 观察空读残留零；有效首零沿作为对照，随后再送新非零
    B 核对读位置和输出未被空读推进。
  expected: 有效首零有且仅有一次内部移除。空读返回同样 opcode 时逻辑队首无效，不触发零选择、实际移除、读指针推进或目标握手。禁止把残留 RAM 数据值作为有效身份或产生额外消费。
  oracle: CK-ZERO。由四个输入身份顺序及独立计数构造空且回读首槽的软件 FIFO；队列有效性和零项规则当前为 inferred 候选，不以 RAM 数据作 oracle。
  completion: 若能绑定则以实际内部有效、原始 opcode、零选择、移除和读位置对比两种历史，并核对 B 交付；若仅公开端口可见，则记录空读零无内部推进的直接观察缺口。
  status: active
- id: CASE-RECLAIM
  requirement: LC2D-RECLAIM
  stimulus: 空队列从复位取得一份额度，链路控制代驱禁发编码并在无提交窗口停留；下游 ready=0，随后发送端使用最后一份写非零 A。继续禁发且无入口，之后下游仅移除 A。另设成对历史：使用最后一份的同沿保持编码 2 且槽位许可，形成同沿发放与接受。
  expected: 空队列且 I>0 时 io_reclaimLCredit 为低，禁发不改变已有额度；最后一份用尽后即使 Q>0 也应为高，实际仅移除 A 时仍为高；同沿补发则沿后保持低。禁止把 FIFO 空、ready、状态变化或单次移除直接当作额度结清。
  oracle: CK-RECLAIM。仅用独立账本中的预期发放数和预定接受数计算 I，并用输入身份与实际握手后果区分 Q；零检测规则当前为 inferred 候选。
  completion: 在状态切换后未到采样沿、余额改变前后和仅移除前后检查组合电平；A 按真实握手销账，未用额度在试验尾部合法使用或由复位撤销。
  status: active
- id: CASE-RECOVERY
  requirement: LC2D-RESET
  stimulus: 独立建立四种前态 (I,Q)=(0,0)、(1,0)、(0,1)、(1,1)：从复位发放一份后禁发可建仅余额；使用最后一份且 ready=0 可建仅数据；先发两份后保持禁发并写一份可建并存。部分样本在最近沿后 io_in_lcrdv
    仍高时，在两个时钟沿之间拉高 reset，保持至少一个上升沿，下游在断言后可置 ready=1；保持期可给单沿 valid 探针 R，释放前清 valid。避开时钟沿释放，保持编码 2，首发沿不提交正常入口，之后仅用新区间先前登记的额度送新身份
    N。
  expected: 无时钟沿的传播后 io_in_lcrdv、io_reclaimLCredit、io_out_valid 为 0、1、0；复位保持沿禁止接受、有效移除、RAM 写入和旧身份交付。释放至首沿前仍无新发放或有效数据，首合格沿后只登记一份且沿前余额为零；首个新区间有效目标握手必须为
    N。禁止只等时钟才复位、释放即发、旧额度或旧条目泄漏。RAM 残留或无效 payload 允许保留旧值或未知。
  oracle: CK-RESET。以固定复位起点、预置的新旧区间身份和独立额度/队列账本预测撤销与恢复，不读取 RAM 清零或 DUT 内部状态作为 expected；异步本地复位规则当前为 inferred 候选。
  completion: 核对断言前、无时钟沿传播后、保持沿前后、释放到首沿前、首发沿后和 N 握手沿；将旧未用额度与未消费身份按本地规则各撤销一次，R 不获资格且不交付，继续观察无旧项重现。
  status: active
- id: CASE-LEAF-RULE-BASIS
  requirement: LC2D-CREDIT
  stimulus: 复用上述本层 active 场景的复位前态和端口事件；取得受控独立合同后，对照其适用域补齐能区分当前候选规则与合同的输入历史。
  expected: 由独立条款确定发放与消费先后、有效条目保持、零选择、余额指示和本地复位终态；记录实际差异，禁止以 DUT 输出或沿后内部状态生成应答。
  oracle: CK-CREDIT 为代表，其余本层语义分别追溯 CK-ACCEPT、CK-FIFO、CK-DELIVERY、CK-ZERO、CK-RECLAIM 和 CK-RESET；当前没有 confirmed 独立依据。
  completion: 每个由独立条款覆盖的义务须有实际观察、比较和对应终态；缺失条款或观察的子义务继续保留 gap，不能因候选测试匹配而关闭。
  status: deferred
  reason: OPEN-SPEC-01、OPEN-VERIFY-01。现有本层规则主要来自当前闭包与历史线索，设计/接口负责人须提供适用独立合同，验证负责人再用独立期望复验受影响对照。
- id: CASE-CAPACITY-PROOF
  requirement: LC2D-CAPACITY
  stimulus: 在真实顶层限定复位已传播且非复位上升沿控制值已知，覆盖空写、满首次释放、未满并发和读写回绕见证；正常发送的额度约束与单列端口探针分别说明适用范围。
  expected: 对所有受约束历史证明 I+P=4、0<=Q<=P<=4、I+Q<=4、请求与实际写入同沿以及满时不可接受；实际移除不可提前成为本沿可发资源。
  oracle: CK-CAPACITY。由固定四槽、输入历史规则和独立账本建立归纳候选；形式化绑定和独立合同仍待取得，不能以有限轨迹代替。
  completion: 保留同配置可复核的跨周期性质证明、实际事件绑定和空/满/并发/回绕非空见证，覆盖零项与非零项移除。
  status: deferred
  reason: OPEN-REACH-01。有限轨迹不能关闭普遍性；验证负责人需提供同配置顶层归纳证明、事件绑定和非空见证。
- id: CASE-FIFO-EVENT-BINDING
  requirement: LC2D-FIFO
  stimulus: 复用 CASE-ACCEPT、CASE-BOUNDARY、CASE-FIFO-WRAP、CASE-ZERO-EMPTY 与 CASE-RECOVERY 的输入历史，专门观察公开端口无法直接区分的事件相位。
  expected: 沿前分别辨认 accept、写请求、实际 RAM 写、队首有效和实际移除，沿后辨认指针推进、占用和复位传播；禁止把公开 valid 为低当作任一内部条件已成立。
  oracle: CK-FIFO。使用各场景已冻结的输入历史、独立 FIFO 与额度账本；待同配置原生层级观察和独立源码绑定确认精确采样点。
  completion: 出具同一执行的精确信号、位宽、采样相位及有区分力的写读事件；若无法绑定，则只保留公开后果能够区分的子义务并保留残余。
  status: deferred
  reason: OPEN-VERIFY-01、OPEN-CHECKER-01。内部事件未从顶层导出，需原生绑定或等价同配置观察及独立 source map。
- id: CASE-LINK-STATE
  requirement: LC2D-LINK-STATE
  stimulus: 取得正式合同后，在当前基线由真实 LinkMonitor 状态生产端驱动合法驻留与转换，并预留未用额度和排队身份；同步采生产端变化相位、叶块沿前 io_state_state、入口控制及沿后发放。
  expected: 按获批状态表比较允许编码、转换时序以及旧额度和条目的保留、交付或撤销；禁止把编码探针当生产合法证据，也不得由 RTL 分支反推状态机。
  oracle: CK-LINK-STATE。待独立状态表、真实连接和接口条款；当前无合同，不能形成通过判定。
  completion: 每次合法转换都对账额度与在途身份终态并取得父级集成证据；合同缺失前保持 deferred。
  status: deferred
  reason: OPEN-SPEC-01。LinkMonitor 与链路控制负责人需提供当前基线状态表、采样窗口和真实驱动路径。
- id: CASE-SOURCE-CREDIT
  requirement: LC2D-SOURCE-CREDIT
  stimulus: 取得发送端合同后，由真实链路和发送端运行首发、连续登记高周期、禁发期间保留、逐笔使用及跨复位历史；同时采 DUT 登记沿后 io_in_lcrdv、发送端实际取样点、余额、入口沿前 valid 和完整 flit。
  expected: 按独立取样、累计、许可和作废条款逐周期逐笔对账，禁止重复计数、提前使用本沿新通知、超额发送、禁发时错误清零或使用旧复位区间额度。
  oracle: CK-SOURCE-CREDIT。待独立发送端取样、同步、额度使用和跨复位合同；叶块端口无对端确认。
  completion: 每笔本地发放与上游提交必须对上对端账本和入口交接，并结清实际写入后的交付、零消费或复位撤销；缺少合同或连接证据前保持 deferred。
  status: deferred
  reason: OPEN-SPEC-01、OPEN-ENV-01。发送端与集成负责人需提供合同、时钟连接及对端实际累计证据。
- id: CASE-FLIT-SEMANTICS
  requirement: LC2D-FLIT-SEMANTICS
  stimulus: 取得协议后，由真实生产端生成合同允许的非零及适用零类别，交叉 opcode、地址高位、对齐边界、三项 MPAM 和保留位规则；保存生产者原始打包编码、沿前入口 115 位、真实有效目标握手沿全部字段及消费者重组结果。
  expected: 按独立协议修订核对合法 opcode 集合、字段位宽与位序、地址单位、对齐、保留位、MPAM 语义和零编码含义；禁止由端口形状补零、截断、扩展或放行任意可表示位型。
  oracle: CK-FLIT-SEMANTICS。待独立协议版本、生产打包器和消费者解释合同；当前端口映射只支持物理表征。
  completion: 逐身份对账生产者编码到实际消费者终态，适用的零类别须有独立终态和对应事件证据；物理映射通过也不能关闭协议语义。
  status: deferred
  reason: OPEN-SPEC-01。协议、生产端和消费者负责人需提供受控本地规格、打包路径及重组观测。
- id: CASE-PARENT-RECLAIM
  requirement: LC2D-PARENT-RECLAIM
  stimulus: 依待取得的父级合同，分别建立 I=0 且 Q>0、Q=0 且 I>0、I>0 且 Q>0 的前态，再由真实 LinkMonitor 发起回收或切换；在父级实际取样点同时记录 io_reclaimLCredit、FIFO
    排空证据、决策和此前排队身份的后续终态。
  expected: 按独立决策、排空和切换条款比较许可条件与先后顺序；禁止凭单一结清电平宣告排空、回收完成或旧项终止，也不能用父级行为反推本地 RTL。
  oracle: CK-PARENT-RECLAIM。待独立回收协议、LinkMonitor 连接和消费时序；叶块没有父级动作输出。
  completion: 逐请求对账实际决策及每个未交付身份的交付、保留或取消终态；父级合同缺失前保持 deferred。
  status: deferred
  reason: OPEN-SPEC-01、OPEN-ENV-01。LinkMonitor 负责人需提供连接、取样轨迹、回收许可和排空合同。
- id: CASE-RESET-COORDINATION
  requirement: LC2D-RESET-COORDINATION
  stimulus: 在仅余额、仅排队、两者并存及恢复握手前，由待确认的真实复位树重置两端，覆盖同域或跨域连接；同步记录双方时钟、断言与释放、同步链输出、两端余额和第一笔新收发。
  expected: 按独立复位树和端点协议预测释放次序、旧额度作废、未交付条目撤销及恢复前禁发边界；禁止由叶块本地复位成功推定对端停止使用旧额度或首笔新事务属于同一区间。
  oracle: CK-RESET-COORDINATION。待独立时钟/复位连接、同步链、释放许可和两端端点合同。
  completion: 对账两端旧身份撤销或约定终态及首笔新事务的新区间归属，并取得父级控制点证据；合同缺失前保持 deferred。
  status: deferred
  reason: OPEN-ENV-01。时钟、复位及两端负责人需提供当前基线连接、时序条款和端点账本轨迹。
- id: CASE-SINK-PROGRESS
  requirement: LC2D-SINK-PROGRESS
  stimulus: 真实下游按待确定的 ready 合同施加并解除反压，以同一非零身份记录首次有效、逐沿等待、实际交付或撤销，并覆盖接近公平性或等待上界的前态及链路关闭请求；有限叶块轨迹由 CASE-NORMAL 主动恢复 ready。
  expected: 按合同给定的公平性、起算相位、等待界限和关闭规则比较进展及未完成义务；禁止把有限试验窗口当作系统等待上界，也禁止未实际握手就销账。
  oracle: CK-SINK-PROGRESS。待目标及 LinkMonitor 的 ready 生产、计时、公平性和关闭合同；当前只有有限轨迹候选。
  completion: 逐身份记录已交付、合同撤销或未结项，并在父级实际控制点取得界限及关闭证据；合同缺失前保持 deferred。
  status: deferred
  reason: OPEN-ENV-01。下游及集成负责人需提供公平性或有界等待条件、关闭责任和对应轨迹或证明。
- id: CASE-FIFO-LOCAL-FULL
  requirement: LC2D-FIFO
  stimulus: 支撑 Queue4_CHISNP 的独立接口可讨论局部满且移除就绪时的写请求；当前叶块无法从公开端口构造该内部请求的合法历史。
  expected: 局部同沿换槽的接受和身份顺序由支撑 FIFO 合同规定；叶块顶层仍按 CK-CAPACITY 核对满时不可接受和满首次释放。
  oracle: CK-FIFO。局部路径仅见当前实现定位，顶层可达性由 OPEN-REACH-01 承接，不能以强制内部状态自证。
  completion: 若另行授权支撑模块检查，由其负责人观察实际写移除、占用和有序交付；本 DUT 场景不把该局部路径计入顶层通过。
  status: out-of-domain
  reason: 局部端点压力超出当前顶层复位可达流量；强制内部指针或写使能无法提供顶层见证，由支撑 FIFO 验证承接。
- id: CASE-PER-FLIT-RESPONSE
  requirement: LC2D-DELIVERY
  stimulus: 当前叶块接口只有入口提交、登记额度、目标交付、结清和复位控制；逐笔响应、重放或错误回执由支持这些结果域的上层事务接口定义和驱动。
  expected: 本层非零握手、零项内部消费和复位撤销分别按对应场景终结；禁止把登记发放或结清电平当作逐笔应答，也不为无响应端口强加响应结果域。
  oracle: CK-DELIVERY。依据当前设计规格的端口清单和职责边界；响应语义由上层独立合同定义。
  completion: 若上层纳入后续验证，在该层核对请求与响应身份；当前只对已声明本层结果域结清，响应类别明确由上层承接。
  status: out-of-domain
  reason: 该切点没有逐笔响应、重放或错误端口，响应类事务由上层接口负责人承接。
```
