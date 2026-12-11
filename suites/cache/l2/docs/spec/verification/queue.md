
# Queue4_PrefetchTrain 验证合同

## 当前接入（2026-12-09）

UCAgent task88 的最终 attempt 为 `succeeded`，39/39 阶段完成，Master 保存
accepted 快照，进程 exit 0 并以 `mission_completed` 关闭。签名完整选择
`results/20261209T084935Z-6f410c4c`，order 59、seed 1、signature
`593e7d4473086cd203338e4f860e150d2314993b884872dac404155d3a383bf3`。
该轮为 74 PASS，其中 51 个功能节点、23 个设施自检；八个功能覆盖组均为
100%。原生 line 为 24/26，两个生成 wrapper 生命周期点经审阅后有效
24/24；branch 12/12，toggle 714/714，分别满足 99/99/90 门槛。

当前仓库将原 74 个节点全部保留，并增加一个公开事务 smoke；fixture 使用
`queue_` 前缀，由工程唯一 `conftest.py` 注册。迁移只包含 transactions、env、
model、checker、coverage、tests 六职责，不纳入任务生成 RTL、原生库、波形或
完整结果目录。具体来源和迁移后散列见
[来源与验收索引](../../../manifest/queue-ucagent-v2.json)。

仓库受管构建在同一基线重新提取 Queue 与 RAM 闭包，build + smoke 通过；随后
`results/queue-task88-integration-smoke-20261209` 为 1 PASS，
`results/queue-task88-integration-final-20261209` 以 seed 1、单 worker 完成全部
75 个节点，`run_status=PASS`、所选节点的 `hardware_verdict=PASS`，8 个功能覆盖组
完整并保存原生覆盖输入。该运行摘要没有把下述 OPEN 条款登记成仓库 issue，因此
它只证明当前 schema2 叶级选择，不替代本规格的产品合同结论。

任务内功能节点均记录过 `Native DUT produced no waveform`，最终 receipt 的
`waveforms` 为空。该问题不改变已签收的实测比较和覆盖结果，但波形不可作为
本轮复核证据；仓库 fixture 已显式请求临时 FST/DAT，但上述 smoke 和完整结果目录
仍未保存波形工件，因此该限制继续保留。

交付状态仍为 `INCOMPLETE`。`Q-SAMPLE`、`Q-FIELDS`、`Q-FIELDS-ISOLATION`、
`Q-EMPTY`、`Q-FULL`、`Q-MIDDLE`、`Q-STALL`、`Q-FIFO`、`Q-RESET` 仅在
RTL 派生的叶级候选合同下通过；`Q-OPEN-DOMAIN/FIELDS/FLOW/PARENT/RESET`
及父级策略、静态候选仍未由独立 owner 合同关闭。因此本规格记录叶级执行
通过和工件完整，不把它改写为产品或系统硬件 PASS。

## UCAgent 接受正文

本规格对应 `public-292ba8ef6 / DefaultConfig` 的 `Queue4_PrefetchTrain`。设计规格的九条 `inferred` 要求用于规划叶级候选行为检查，五条 `open` 要求保留待确认范围。功能覆盖定义及采样接口已实现。设施链路在定向自检中核对。正式场景执行和覆盖计数仍待验证。输入、行为族与检查点追溯见 [设计规格](../design/queue.md)和[原始资料逐行映射](../../../manifest/queue-ucagent-v2.json)。

## 端口事务与观察

- 时钟源驱动 `clock`。复位源在两次上升沿之间驱动高有效 `reset`（下文记 `RST`）。常规初始化在 `RST=1` 期间跨至少一个上升沿，训练记录生产者和消费者分别保持 `io_enq_valid=0` 与 `io_deq_ready=0`，在两沿间释放至 `RST=0` 并稳定后开始事务。
- 训练记录生产者通过 `io_enq_valid`（`EV`）和 `io_enq_bits_*` 提出条目。写作 `EV=1:T` 时，生产者在指定上升沿前驱动 `EV=1` 和条目 `T` 的实际位向量并跨采样窗口保持。该沿是一次提议事件，`EV=0` 则无提议。若同一电平跨多个普通沿，逐沿记录提议。叶级无公开入口 ready 或接纳脉冲，接纳由前态预测并经出口轨迹间接对账。
- 训练记录消费者在沿前驱动 `io_deq_ready`（`R`），于同一 `clock` 上升沿按沿前稳定的 `io_deq_valid`（`V`）和 `R` 采纳有效队首。仅 `V=R=1` 的普通上升沿产生一次出口握手。背压期间 `R=0` 是保持电平，在每个沿前和沿后稳定采样点检查 `V` 与预期队首。`V` 和有效载荷是状态或 RAM 变化后的组合传播结果，沿后观察与上升沿握手单独编号。沿后新首最早下一上升沿消费。
- 入口条目及出口队首均按 `(tag[31:0], set[9:0], needT, source[7:0], vaddr[43:0])` 记作五字段元组。入口依次对应 `io_enq_bits_tag`、`io_enq_bits_set`、`io_enq_bits_needT`、`io_enq_bits_source`、`io_enq_bits_vaddr`。出口依次对应 `io_deq_bits_tag`、`io_deq_bits_set`、`io_deq_bits_needT`、`io_deq_bits_source`、`io_deq_bits_vaddr`。每次正常快照均比较 `V`。未知或与预期不符直接报差异，实测与预期都有效时逐字段比较全宽位向量，双方无效时只核对无握手。
- 默认 `RST=0`。除隔离成对对照外，11 个额外入口字段保持 0。标记 `A,B,C,D,E,F,G,H,X,Y,Z,P,N` 分别取互异输入编号 `i=1,2,…,13`，原始位向量为 `(0x100+i, 0x20+i, i mod 2, 0x40+i, 0x800+i)`。条目编号和复位纪元由输入侧分配，公开输出通过互异元组与输入义务匹配。字段相同的条目可做位保真或计数对照，其真实 UID 顺序无法从公开端口区分。
- 下文“建立 n 项”指从初始化或已知排空开始，生产者连续 n 个上升沿 `EV=1` 送互异条目，消费者保持 `R=0`。下文“排空”指生产者保持 `EV=0`、消费者保持 `R=1`，以起始预测存活数 `m` 为限，消费者在随后 `m` 个上升沿逐字段比对并各结清一个预期条目，在额外一个上升沿检查 `V=0`、无额外握手、无未结清 UID。场景明列已经发生的握手时，`m` 仅计还在途的条目。

上述位型、工具可驱动端口及稳定窗口定义本轮叶级试验域。满时提议、复位持稳期间提议、尚无生产编码依据的合成位型及附加字段差分均为叶级端口压力。每个定向轨迹保留具体前态及位宽限制。父级许可、编码、就绪、复位宽度与释放窗等待 `OPEN-001` 的独立依据。正常功能激励排除复位重合沿、未知控制值、越宽值、已知非法编码和任意控制抖动。

## 判据来源、身份与反对照

| 判据 | 来源和用法 | 条件与残余 |
| --- | --- | --- |
| 输入记录逐位保真 | 将沿前已驱动的五个原始位向量按字段保存并直接比较，参照设计 `C-FIELDS`。以相同轨迹下单个额外输入改变做关系式对照，再分别独立检查两段。 | 单位为原始位向量，五字段组合标识条目。生产业务含义、编码单位及额外字段是否可裁剪由 `Q-OPEN-FIELDS` 承接。 |
| 输入历史列表与固定轨迹 | 将 `C-SAMPLE`、`C-EMPTY`、`C-FULL`、`C-MIDDLE`、`C-STALL`、`C-FIFO` 转成输入历史规则。每沿先从旧列表取首项、依据沿前容量判断提议，再更新列表。独立计算预期有效及消费，将实测握手单独记账。满场景用固定答案 `A,B,C,D,Z` 交叉核对，回绕用八笔固定顺序。 | 列表仅由输入和候选规则计算，适用固定容量四的本叶级。当前没有基线内独立行为合同，规则仍为 `inferred`。模型无需 DUT 输出、内部 ready、指针、RAM 地址或 RTL 拼接来生成答案。 |
| 两沿间复位与纪元边界 | 按设计 `C-RESET` 预期断言后稳定 `V=0`，将旧纪元在途 UID 标为取消，记录复位期提议为禁止交付。释放后用已知空闲沿、新项与固定唯一消费轨迹核对。 | 仅确定计划中的逻辑轨迹。复位的独立取消语义、父级释放时序及物理写入/保留判据在 `Q-OPEN-RESET`。 |

后续比较与完成逻辑走同一真实采样路径。设施正对照采用空、等待、正常握手的已知轨迹。负对照逐次改变最高位、把沿后新首挪到当前消费沿、对调旧首和新尾、漏交或重复交付、让被取消标记在新纪元出现。再对无效载荷变化做结果恒定的对照。分别记录预期差异出现的相位、实际比较和结束义务。设施反对照由后续 model/checker/tests 阶段实现，执行与归因证据归 `OPEN-002`。

## 行为类别、结果域与区分样本

下表按来源分组。场景的结构化矩阵给出每个适用结果及处置。无效载荷的固定值和空队列复位前的旧项取消属于 `na`。叶级出口没有独立的错误、重放或完成通道，完成域采用 `V/R` 握手，另列无消费、等待、满拒绝的后果、复位取消及恢复。训练接收后的预测和路由属父级消费端，适用范围承接见 `S-Q-PARENT-POLICY`。

| 设计组 / 检查点 | 有限历史及关键结果域 | 代表性错误和可区分观察 | 规划场景或承接 |
| --- | --- | --- | --- |
| `G-SAMPLE / C-SAMPLE` | 空且就绪、非空未就绪、非空就绪。同拍快照及下一沿交接 | 用 `R` 单独记账会在空沿多计，用 `V` 单独记账会在等待沿多计，沿后值冒充沿前会提前消费。 | `S-Q-SAMPLE`。生产许可见 `S-Q-DOMAIN` |
| `G-FIELDS / C-FIELDS, C-ISOLATION` | 五字段零值、低位和高位、组合位型。相同历史单变每个额外字段 | 截断导致高位样本失配，串位导致单字段或组合失配，额外端口误接会改变配对轨迹。 | `S-Q-FIELDS`、`S-Q-ISOLATION`。业务精度见 `S-Q-FIELD-CONTRACT` |
| `G-EMPTY / C-EMPTY` | 空闲、空时提交、首项沿后有效、上升沿唯一握手、回空 | 空旁路使提交沿 `V=1` 或多一个握手，晚显现则错过沿后有效和下一沿首次握手。 | `S-Q-EMPTY` |
| `G-FULL / C-FULL` | 满且未就绪拒 X。仍满同沿消费 A 并拒 Y。下一沿消费 B 并收 Z | 覆盖破坏旧首/尾，按沿后空位接纳或缓存双占会泄漏 X/Y，延迟释放会漏 Z。 | `S-Q-FULL`。生产许可和重试见 `S-Q-FLOW-CONTRACT` |
| `G-MIDDLE / C-MIDDLE` | `n=1,2,3` 分别做仅入、仅出、同沿入出 | 新项旁路会交付 Z 取代 A，丢写使 Z 缺席，丢读使 A 重复。只用单条不能区分余旧项与新尾相对顺序。 | `S-Q-MIDDLE` |
| `G-STALL / C-STALL` | 一沿或多沿等待，各与不追加或追加到满交叉。恢复优先消费旧首 | 背压下错误移动读位置会改变 V 或当前五字段，写干扰在追加的组可见，恢复越过旧首改变首个握手。 | `S-Q-STALL` |
| `G-FIFO / C-FIFO` | 同纪元两轮先填满再释放，跨第 4/5 笔，八笔全部交付 | 使用旧槽值、错序或重复在互异标记下区别于固定轨迹，结束后多一次握手也可见。 | `S-Q-FIFO` |
| `G-RESET / C-RESET` | 空/部分/满的静默断言。部分/满有在途对照。复位持稳提议跨沿，释放空闲与新纪元 | 同步清空在下一时钟前会残留 V。取消或隔离失败会在新纪元泄漏旧标记/复位期 P。提前消费 N 会改变首项相位。 | `S-Q-RESET`、`S-Q-RESET-HELD`。父级复位和 RAM 见 `S-Q-RESET-CONTRACT` |
| `G-PARENT / C-PARENT, C-DOMAIN, C-FIELD-CONTRACT, C-FLOW-CONTRACT, C-RESET-CONTRACT` | 当前两实例赋值、生产许可、消费及复位协作尚缺现场合同。 | 叶级值和握手能给出接口快照。接收后的业务选择由集成证据检查。 | 五条 deferred 合同场景及 `S-Q-PARENT-POLICY` |

## 大空间的选择与退出义务

占用边界采用定向组合，优先测不同结果的空、部分、满与同拍竞争。等待至少两沿用两沿见证，覆盖前后稳定快照和恢复的差异。确定性的两轮八笔覆盖回绕见证，继续增加相同的顺序循环不能替代插入新的竞争与取消历史。五字段的 95 位组合选择每字段独立低/高位和多字段混合样本，11 个额外字段逐个成对变化。这样能直接区分常见截断、字段串位和单变量干扰。更长历史及多字段联动有合同依据时，可在物理位宽、合法前态和控制边界内做可复现的约束抽样，逐笔仍使用相同判据。抽样余量包括多位联动、较长等待与跨多轮复杂交错。当前未分类范围为两实例的生产编码与字段关联、许可/重试与复位组合。由对应 gap 承接，获得现行独立资料后先分类再补样本。

后续在单一已登记工程的 `transactions`、`env`、`model`、`checker`、`coverage`、`tests` 中落实。每个 active 场景及其定向子类需追到实际 collection 的精确 nodeid，覆盖按观察、实际比较及完成分别记账。实现时在 coverage 或 tests 自检场景、行为类、结果域和真实节点的双向关联。关闭运行义务需绑定同一轮的构建、回执和实际比较，保留真实失败。原生目标 line 99%、branch 99%、toggle 90%，功能覆盖保留设计规格的目标。OPEN-001 由当前基线的两端接口和复位负责人提供独立合同并复核，OPEN-002 继续跟踪验证设施、真实构建与测试覆盖证据。

## 功能覆盖采样与比较

[覆盖实现](../../../testbenches/queue/coverage.py)按八个叶级行为族定义 11 个覆盖点和 53 个 bin。下表中 `queue.` 后接行为组名，点与分箱名保持稳定。全部活跃点保留 Toffee 默认的 100% 目标、正常计权和至少一次有效样本的命中门槛。中间占用和等待使用显式的有限交叉分箱。没有 ignore、零权重或目标例外。原生目标分别为 line 99%、branch 99%、toggle 90%。

环境通过已登记的 `native_dut` fixture 获取真实 DUT。事务 driver 持有时序，Monitor 在同拍稳定沿前采输入、复位、就绪、有效和有效载荷，在沿后稳定点采队首。有效位为 0 时将对应载荷转为 `None`。采样对象 `QueueEdge` 的占用和纪元由输入历史提供，沿号由 Monitor 提供。两沿间的 `ResetTransition` 分别保留断言或释放前后的实际复位、有效队首及最近上升沿编号。Monitor 的同一消费路径随后进行独立比较和功能采样，每个普通沿交给 `sample_edge` 一次，每段有界历史交给对应的序列入口一次。沿前占用仅用于分类；入口接纳没有公开脉冲，仍需通过独立轨迹和 UID 义务对账。

| 覆盖点与追溯 | 采样入口及触发条件 | 独立比较与收口 |
| --- | --- | --- |
| `sample.phase` · `Q-SAMPLE / C-SAMPLE / S-Q-SAMPLE` | `sample_edge`。普通沿的空且就绪、提交后可见、等待保持及真实握手。 | 同拍 V/R 计数和沿后新首分离，最后无额外消费。 |
| `fields.payload` · `Q-FIELDS / C-FIELDS / S-Q-FIELDS` | `sample_edge`。空前态、消费者未就绪。由有效入口的固定零、各字段低位、四个多位字段最高位和混合位型分箱，沿后观察有效五字段。 | 每个样本沿后和消费时分别比较五字段全宽，并各结清一笔。 |
| `fields.isolation` · `Q-FIELDS-ISOLATION / C-ISOLATION / S-Q-ISOLATION` | `sample_isolation`。从相对沿号对齐的两段实际监控记录取得基线和单变字段，在提交、等待、消费、回空后的快照复核有效轨迹。 | 11 对各核对实际单变量，分别与固定 A 对账，再比较两段。 |
| `empty.origin` · `Q-EMPTY / C-EMPTY / S-Q-EMPTY` | `sample_empty`。历史账给出复位释放或排空起点，连续四沿分别观察空闲、提交、消费、回空。 | 提交沿无握手，沿后首项有效，下一沿唯一消费。让提交沿提前出现有效头可区分错误的空旁路。 |
| `full.pressure` · `Q-FULL / C-FULL / S-Q-FULL` | `sample_edge`。沿前满时分别观察背压及旧首交付，再用相邻沿的实际提议与有效队首观察释放后的复用。 | 对账 `A,B,C,D,Z`，监视有效轨迹未出现 X 或 Y。若按沿后空位接纳 Y，后续固定交付序列出现差异。 |
| `middle.occupancy_x_operation` · `Q-MIDDLE / C-MIDDLE / S-Q-MIDDLE` | `sample_edge`。占用 1–3 分别交叉仅提交、仅消费、同沿交接。实际沿前 V/R/EV 决定操作类别，沿后观察新首或空。 | 检查旧首、下一首及尾部 Z 的位置。占用 1 的同沿交接应在沿后看到 Z，占用 2–3 应先看到余旧项。 |
| `stall.duration_x_append` · `Q-STALL / C-STALL / S-Q-STALL` | `sample_stall`。在同一纪元用连续的一沿或多沿观察，不追加或追加到满，随后按真实恢复沿取样。 | 每个等待相位都复核原队首，首个恢复消费必须为 A，逐步排空余项。 |
| `fifo.history` · `Q-FIFO / C-FIFO / S-Q-FIFO` | `sample_fifo`。同一纪元监视两轮填满排空，分记首轮完成、第 4/5 笔槽复用及第二轮结清。 | 八笔互异记录按输入顺序消费，回空且无重复或遗漏。第 5 笔若读到旧槽记录，能与第 2 轮固定输入区分。 |
| `reset.async_assert`、`reset.recovery`、`reset.held_offer` · `Q-RESET / C-RESET / S-Q-RESET, S-Q-RESET-HELD` | `sample_reset_assertion` 在同一两沿间窗口观察空、部分、满的断言。 `sample_reset_recovery` 观察静默持稳、释放、空闲沿和新项交付。 `sample_held_offers` 配对静默和跨沿提议的实际窗口。 | 持稳和释放后无旧项或 P 交付，旧 UID 明确取消，新项 N 唯一交付。同步清空引起的断言后有效残留、跨到下一沿的采样均有可区分对照。 |

`QueueCoverage(capture=False)` 留存本地计数供 `check_local_sampling()` 核对。该函数使用合成快照区分正确的空边界和异步复位与各自错误相位，留待环境自检调用。正式采集使用默认 `capture=True`，后续以同轮签名全量中的 `coverage_reports.functional` 核对正式组计数与辅助采样隔离。定向设施自检见 [阶段证据](../../../manifest/queue-ucagent-v2.json)。正式场景的实际节点、字段比较、完成义务和覆盖命中仍需要同轮证据。

`C-DOMAIN`、`C-FIELD-CONTRACT`、`C-FLOW-CONTRACT`、`C-PARENT`、`C-RESET-CONTRACT` 保留在以下矩阵的 deferred 场景与 gap 中。仍需父级实例绑定及独立的编码、交接、流控、复位和物理存储义务。训练和路由结果由父级消费端承接。叶级端口压力的适用范围及 `OPEN-001`、`OPEN-002` 保留。

## 场景与结果矩阵

矩阵中的 `planned` 指计划中的候选叶级比较。`gap` 同时列出适用但缺少的独立规则或观察，保留原有场景及其可执行范围。

```yaml
kind: verification
dut: queue
behavior_matrix:
  - scenario: S-Q-SAMPLE
    outcome: "空且就绪无消费"
    status: planned
  - scenario: S-Q-SAMPLE
    outcome: "提议沿与沿后有效相位分离"
    status: planned
  - scenario: S-Q-SAMPLE
    outcome: "有效未就绪保持与恢复握手"
    status: planned
  - scenario: S-Q-SAMPLE
    outcome: "无效出口载荷固定值"
    status: na
    reason: "C-SAMPLE 在 V=0 时只检查无消费。接口没有指定无效五字段的值。"
  - scenario: S-Q-SAMPLE
    outcome: "独立交接相位与有效保护合同"
    status: gap
    reason: "当前 V/R 记账是候选规则，当前生产者与消费者需签署交接相位和有效保护合同，与 S-Q-DOMAIN 的输入采样窗一并核对。"
  - scenario: S-Q-FIELDS
    outcome: "零与各字段低位保真"
    status: planned
  - scenario: S-Q-FIELDS
    outcome: "各字段最高位保真"
    status: planned
  - scenario: S-Q-FIELDS
    outcome: "多字段混合保真"
    status: planned
  - scenario: S-Q-ISOLATION
    outcome: "11 个单变量变化的公开轨迹一致"
    status: planned
  - scenario: S-Q-ISOLATION
    outcome: "仅入口字段的逐位出口回读"
    status: na
    reason: "这 11 个字段无对应出口，直接回读不适用。真实业务消费和裁剪依据仍归 S-Q-FIELD-CONTRACT 的 gap。"
  - scenario: S-Q-EMPTY
    outcome: "复位释放后空等与沿后首项"
    status: planned
  - scenario: S-Q-EMPTY
    outcome: "排空后空等与沿后首项"
    status: planned
  - scenario: S-Q-EMPTY
    outcome: "下一就绪上升沿唯一交付并回空"
    status: planned
  - scenario: S-Q-EMPTY
    outcome: "独立空边界及首项时序判定"
    status: gap
    reason: "当前无旁路仅有推断依据。两端接口负责人需确认空时接受及第一笔最早可消费的上升沿，随后复核候选结果。"
  - scenario: S-Q-FULL
    outcome: "满且未就绪拒绝并保持"
    status: planned
  - scenario: S-Q-FULL
    outcome: "仍满且就绪仅旧首交付"
    status: planned
  - scenario: S-Q-FULL
    outcome: "释放后下一沿接纳和完整清算"
    status: planned
  - scenario: S-Q-FULL
    outcome: "独立满且同沿出队的接纳优先级"
    status: gap
    reason: "固定压力序列给出候选答案。独立接纳优先级由接口负责人确认，和 S-Q-FLOW-CONTRACT 的生产许可分别对账。"
  - scenario: S-Q-MIDDLE
    outcome: "占用 1–3 分别仅接纳"
    status: planned
  - scenario: S-Q-MIDDLE
    outcome: "占用 1–3 分别仅消费"
    status: planned
  - scenario: S-Q-MIDDLE
    outcome: "占用 1–3 分别同沿交接"
    status: planned
  - scenario: S-Q-MIDDLE
    outcome: "独立同沿旧首与新尾时序规则"
    status: gap
    reason: "固定对照覆盖候选序列。取得接口负责人确认的同时入出与新首可见性条款后复核三种占用。"
  - scenario: S-Q-STALL
    outcome: "单沿等待且不追加，恢复旧首"
    status: planned
  - scenario: S-Q-STALL
    outcome: "多沿等待且不追加，恢复旧首"
    status: planned
  - scenario: S-Q-STALL
    outcome: "单沿等待且追加到满，恢复有序"
    status: planned
  - scenario: S-Q-STALL
    outcome: "多沿等待且追加到满，恢复有序"
    status: planned
  - scenario: S-Q-STALL
    outcome: "独立等待保持和允许等待界限"
    status: gap
    reason: "叶级在受控窗口观测推断的保持规则。消费者负责人需确认有效五字段的保持义务和系统等待边界。"
  - scenario: S-Q-FIFO
    outcome: "第一轮四笔并回空"
    status: planned
  - scenario: S-Q-FIFO
    outcome: "跨第 4/5 笔的槽复用顺序"
    status: planned
  - scenario: S-Q-FIFO
    outcome: "两轮八笔全结清"
    status: planned
  - scenario: S-Q-FIFO
    outcome: "独立有序性、唯一性与结束合同"
    status: gap
    reason: "固定八笔轨迹检查候选规则。接口负责人需确认当前基线的 FIFO 顺序、唯一交付、完成与纪元合同。"
  - scenario: S-Q-RESET
    outcome: "空时异步窗口与新纪元恢复"
    status: planned
  - scenario: S-Q-RESET
    outcome: "部分占用异步取消"
    status: planned
  - scenario: S-Q-RESET
    outcome: "满时异步取消"
    status: planned
  - scenario: S-Q-RESET
    outcome: "释放后空闲、首项沿后可见及唯一交付"
    status: planned
  - scenario: S-Q-RESET
    outcome: "空前态有旧项可取消"
    status: na
    reason: "沿前没有在途 UID。该前态仅观察无效与释放后恢复。"
  - scenario: S-Q-RESET-HELD
    outcome: "复位持稳提议跨上升沿而无有效交付"
    status: planned
  - scenario: S-Q-RESET-HELD
    outcome: "静默配对及释放后的首项恢复"
    status: planned
  - scenario: S-Q-DOMAIN
    outcome: "生产编码、许可、合法历史及稳定窗"
    status: gap
    reason: "设计与验证负责人提供两实例编码、许可、互斥和可达历史的独立合同。接入不可变来源并重启复核后，补具体验证。"
  - scenario: S-Q-FIELD-CONTRACT
    outcome: "五字段独立编码、单位与消费精度"
    status: gap
    reason: "两实例生产者、消费者与设计负责人提供锁定基线的字段赋值、读者和独立语义，确认实际裁剪或导出要求，接入后重启。"
  - scenario: S-Q-FIELD-CONTRACT
    outcome: "11 项合法组合及业务保留或裁剪"
    status: gap
    reason: "两实例生产者、消费者与设计负责人提供锁定基线的字段赋值、读者和独立语义，确认实际裁剪或导出要求，接入后重启。"
  - scenario: S-Q-FLOW-CONTRACT
    outcome: "满/同拍释放时的生产许可与反馈"
    status: gap
    reason: "生产者和接口负责人按两实例提供满时许可、反馈、维持或重试规则和最终承接。独立规则冻结后重启复核。"
  - scenario: S-Q-FLOW-CONTRACT
    outcome: "被拒提议的父级保持、重试、丢弃与承接"
    status: gap
    reason: "生产者和接口负责人按两实例提供满时许可、反馈、维持或重试规则和最终承接。独立规则冻结后重启复核。"
  - scenario: S-Q-PARENT
    outcome: "两处实例实际绑定、生产与接收交接"
    status: gap
    reason: "设计负责人交付锁定基线的父级和依赖声明，接口负责人补充独立交接合同。逐实例确认真实绑定后补证。"
  - scenario: S-Q-RESET-CONTRACT
    outcome: "父级复位窗、重合采样、取消承接及恢复"
    status: gap
    reason: "复位源、接口及存储负责人给出当前复位保护窗、取消责任和物理存储要求。按合同提供集成及必要的内部观察并接入后重启。"
  - scenario: S-Q-RESET-CONTRACT
    outcome: "物理 RAM 副作用的独立要求与观察"
    status: gap
    reason: "复位源、接口及存储负责人给出当前复位保护窗、取消责任和物理存储要求。按合同提供集成及必要的内部观察并接入后重启。"
  - scenario: S-Q-PARENT-POLICY
    outcome: "叶级交付后的训练算法和路由结果"
    status: out-of-domain
    reason: "算法、路由及跨模块协作由对应训练消费者及父级集成验证负责。两实例的实际交接与观察缺口仍由 S-Q-PARENT 承接。"
scenarios:
  - id: S-Q-SAMPLE
    requirement: Q-SAMPLE
    stimulus: "初始化得到空前态。生产者先保持 EV=0，改变无效 io_enq_bits_tag 从 0 到 A.tag，消费者保持 R=1 跨一个空闲上升沿。生产者下一沿 EV=1:A，消费者保持 R=1。随后生产者撤 EV=0，消费者先保持 R=0 跨一沿，再恢复 R=1。提议、等待与消费按各自上升沿记账。"
    expected: "空闲沿和提议沿沿前 V=0、无握手。提议沿后组合呈现 V=1、A。等待沿保持 V=1、A 且无握手。恢复沿恰消费 A。"
    oracle: "C-SAMPLE（inferred）。固定输入控制时间表及 A 五字段独立给出沿前和沿后答案，实测 V 和 R 仅用于实际账。"
    completion: "消费者在空闲、提交、等待、恢复的各上升沿关联同拍快照。要求四个沿的握手次数依次为 0、0、0、1。提交沿后及等待沿前后采样 V=1 及出口 A。恢复沿逐字段比较 A，保持 EV=0、R=1 再过一沿，观测 V=0、无额外握手。"
    status: active
  - id: S-Q-FIELDS
    requirement: Q-FIELDS
    stimulus: "从空开始，生产者在每个样本的提交上升沿置 EV=1 并保持样本五字段，消费者保持 R=0。然后生产者 EV=0、消费者 R=1 消费并回空后再发下一样本。输入样本为零元组、单字段 1（五字段各一次）、四个多位字段分别置 1<<31、1<<9、1<<7、1<<43（其他字段为零），以及组合 (0xA5C35A81, 0x2D3, 1, 0x96, 0xA123456789B)。未确认业务合法性的样本标为端口压力。"
    expected: "每个样本在提交沿后组合呈现 V=1 及原五字段，逐字段无截断、串位或交换。每个样本只有一个出口握手。"
    oracle: "C-FIELDS（inferred）。由输入端五个固定位宽的无符号向量逐字段直接比较，跨样本的顺序由输入编号和已知排空历史确认。"
    completion: "消费者在每笔提交沿检查 V=0、无握手，在沿后稳定点比较 V=1 和五字段。随后于 R=1 的上升沿比较同一五字段且恰消费一次，保持 R=1 再过一沿见 V=0、无额外握手。逐字段低/高位及组合各独立结清。"
    status: active
  - id: S-Q-ISOLATION
    requirement: Q-FIELDS-ISOLATION
    stimulus: "每个配对从同一初始化空前态开始。生产者在 EV=1:A 的提交沿分别驱动额外字段基线全零和仅改变一项目标字段，其他端口值和沿号完全一致。目标为 io_enq_bits_hit、io_enq_bits_prefetched、io_enq_bits_cdp_vpn_train_valid、io_enq_bits_cdp_filter_train_hit、io_enq_bits_cdp_filter_train_evict、io_enq_bits_is_cdp_train、io_enq_bits_is_other_train（0→1），io_enq_bits_pfsource（0→0xF）、io_enq_bits_reqsource（0→0x1F）、io_enq_bits_evict_tag（0→0xFFFFFFFF）、io_enq_bits_evict_set（0→0x3FF）。提交和随后一个 EV=0 的等待沿各保持 R=0。之后消费者置 R=1 排空。各变量对照均为端口压力。"
    expected: "同一上升沿和沿后稳定相位的 V、有效 A 五字段、等待零消费和最终握手序列在配对间一致。两段分别符合已知 A 输入的唯一交付。"
    oracle: "C-ISOLATION（inferred）。用相同输入历史的关系式断言和各段固定输入 A 双重比较。对照差异从输入快照取值。"
    completion: "接收端先核对两次提交的沿前输入只差指定字段，再对齐各沿前和沿后稳定快照，比较 V、有效五字段和实际握手事件。两段在等待沿无消费，恢复 R=1 的上升沿各消费 A 一次，额外 R=1 沿均无效无握手。11 对逐一完成。"
    status: active
  - id: S-Q-EMPTY
    requirement: Q-EMPTY
    stimulus: "分别以初始化释放稳定和已知排空建立空前态。排空历史先在 R=0 时以 EV=1:B 提议一次，再保持 EV=0、R=1 结清 B 并见回空。消费者持续 R=1。生产者给 EV=0 的空闲沿和下一 EV=1:A 的提交沿，跨沿持稳有效载荷，随后 EV=0。"
    expected: "空闲与提交两沿均 V=0、无握手。A 仅在提交沿后组合可见，下一 R=1 上升沿唯一消费 A。"
    oracle: "C-EMPTY（inferred）。各起点的固定输入历史及无旁路的候选时间表，不使用输出寄存值决定首项相位。"
    completion: "消费者比较空闲和提交沿前 V=0，提交沿后稳定 V=1、A 五字段，提交沿无消费。下一 R=1 上升沿比对 A 并恰握手一次，再下一沿核对 V=0 且无额外消费。两种起点均对账。"
    status: active
  - id: S-Q-FULL
    requirement: Q-FULL
    stimulus: "从空前态由生产者在 R=0 的连续四沿 EV=1:A、B、C、D 建立满。下一沿保持 R=0，生产者 EV=1:X。再下一沿仍从满出发，消费者将 R=1，生产者 EV=1:Y。再下一沿保持 R=1 且生产者 EV=1:Z。随后 EV=0、R=1 排空。X/Y 是满时端口压力，不再提议相同标记。"
    expected: "X 沿 V=1、A 保持而无握手。Y 沿仅握手 A，随后显示 B。Z 沿握手 B 且沿前有槽可入 Z，随后显示 C。整段实际交付为 A、B、C、D、Z，X/Y 从有效轨迹缺席。"
    oracle: "C-FULL（inferred）。输入历史的沿前容量四与固定五笔顺序交叉核对，区分沿后空位、覆盖及隐式重放三种错误。"
    completion: "消费者在 X 沿前后采样 V=1、A，并核对 R=0、零消费。Y、Z 的 R=1 上升沿分别逐字段结清 A、B，沿后稳定比较 B、C。停送持续就绪的三个上升沿结清 C、D、Z，额外沿见 V=0 且无握手。所有有效快照不得出现 X 或 Y。"
    status: active
  - id: S-Q-MIDDLE
    requirement: Q-MIDDLE
    stimulus: "对 n=1、2、3 分别重建 A、A/B 或 A/B/C 的沿前存活历史，再独立做三个分支。生产者 EV=1:Z 且消费者 R=0（仅入），EV=0 且 R=1（仅出），EV=1:Z 且 R=1（同沿入出）。分支输入跨同一上升沿稳定，随后 EV=0、R=1 排空。"
    expected: "仅入沿不消费，沿后保留旧首 A 并在旧记录后出现 Z。仅出沿消费 A，沿后队首 B（n≥2）或 V=0（n=1）。同沿入出消费 A，沿后首为 Z（n=1）或 B（n≥2），余旧项在 Z 之前且存活数仍为 n。"
    oracle: "C-MIDDLE（inferred）。由旧记录有序列表与独立标记 Z 给出固定分支顺序，先取旧首再更新。n=1 区分新首可见相位，n≥2 区分新尾位置。"
    completion: "消费者在分支上升沿按沿前 V/R 记账，R=0 零消费、R=1 比对并结清 A。沿后稳定比较各分支的 V 与对应队首。随后各自以 m=n+1、n−1、n 做受控排空。预期序列分别为全部旧项后接 Z、去掉 A 的余旧项、去掉 A 的余旧项后接 Z。逐字段对账，并在额外就绪沿见无效无握手。"
    status: active
  - id: S-Q-STALL
    requirement: Q-STALL
    stimulus: "分别用四段无复位历史保持消费者 R=0。从仅 A 起生产者 EV=0 等待一沿或两沿。从 A/B/C 起以 EV=1:D 一沿填满。从 A/B 起以 EV=1:C 后 EV=1:D 两沿填满。随后生产者 EV=0，消费者置 R=1 并保持至排空。"
    expected: "四组每个稳定等待观察点均呈 V=1、A 五字段，等待零消费。R 恢复后首个握手仍交付 A。填满两组随后 B、C、D，未追加两组回空。"
    oracle: "C-STALL（inferred）。固定首项 A 和输入尾部顺序给出等待不变量与恢复答案，分别区分写干扰和等待误推进。"
    completion: "消费者在每个 R=0 上升沿的沿前及沿后稳定点逐字段比 V=1、A，记零握手。首个 R=1 上升沿比对并结清 A。保持 EV=0、R=1，在填满组继续结清 B、C、D，各组末尾额外就绪沿见 V=0、零额外握手。"
    status: active
  - id: S-Q-FIFO
    requirement: Q-FIFO
    stimulus: "同一复位纪元从空起，两轮均由生产者在 R=0 下连续四沿 EV=1 送互异记录，第一轮 A/B/C/D、第二轮 E/F/G/H。每轮送完转 EV=0 并由消费者跨沿保持 R=1 排空，第二轮从已知空前态开始。"
    expected: "公开交付序列固定为 A、B、C、D、E、F、G、H，每笔一次。第一轮回空后第二轮只呈现新的记录，旧槽数据不会出现在有效轨迹。"
    oracle: "C-FIFO（inferred）。八个输入记录的固定时间顺序与唯一身份，使用物理容量事实选取跨轮见证，不以读写地址作为 expected。"
    completion: "消费者在两轮各四个 R=1 上升沿比对 V=1、预期五字段并逐笔结清。特别核对第 4 笔 D、轮间 V=0/无握手和第 5 笔 E 的交接。最后保持 EV=0、R=1 多观测一沿，核对八次预测接纳和实测匹配消费、无额外握手或未结清 UID。"
    status: active
  - id: S-Q-RESET
    requirement: Q-RESET
    stimulus: "由初始化建立空、部分（A/B）、满（A/B/C/D）三类前态。生产者 EV=0、消费者 R=0。复位源于两上升沿之间从 RST=0 切为 1，在下一上升沿前待稳，再持稳跨一上升沿。两沿间释放 RST=0，保持 EV=0，消费者 R=1 过一个空闲上升沿，之后生产者 EV=1:N 提议一沿再撤 EV=0。"
    expected: "非空前态从 V=1、A 在下一上升沿前变为 V=0，旧在途项逻辑取消。空前态 V 保持 0。复位持稳和释放后的空闲沿无消费。N 提交沿无握手，沿后 V=1、N，下一就绪沿唯一交付 N。"
    oracle: "C-RESET（inferred）。独立的输入纪元列表和两沿间固定 V=0 轨迹。异步窗口区分同步清空，空起点作为对照。"
    completion: "消费者在断言前和断言后稳定且尚未到上升沿时采样 V，非空时先比 A、再见 V=0。持稳沿与释放后空闲沿核对无效、无消费，逐项登记旧 UID 取消。N 提交沿前见 V=0、沿后比 N 五字段，下一 R=1 上升沿仅结清 N，额外沿无效无握手，整个新纪元不出现旧项。"
    status: active
  - id: S-Q-RESET-HELD
    requirement: Q-RESET
    stimulus: "从同一 A/B 非空历史作成对对照。生产者 EV=0、消费者 R=0，复位源在两上升沿间置 RST=1 并等到稳定。静默组维持 EV=0，持稳提议组由生产者置 EV=1:P 及 P 五字段并跨一个完整上升沿稳定，消费者 R=0。释放前均撤 EV=0。两沿间释放 RST=0 后消费者 R=1，先过一个 EV=0 空闲沿，再由生产者 EV=1:N 提议一个上升沿并撤 EV=0。复位持稳提议属于端口压力。"
    expected: "两组断言后 V=0。持稳期间无逻辑接受或消费。释放后空闲沿无有效条目，N 仅在提交沿后可见，并在下一就绪沿只交付一次。旧项和 P 不出现在任何新纪元有效快照。"
    oracle: "C-RESET（inferred）。预置的旧项、从输入端确认跨沿的独有 P、固定新纪元 N 及静默配对。公开轨迹比较仅约束逻辑隔离。"
    completion: "消费者在下一时钟前采样断言稳定的 V=0。持稳上升沿核对 RST=1 和 V=0，输入监视见 P 跨沿。释放后第一个 R=1 上升沿仍 V=0、无握手，N 提交沿后才见 V=1 和 N 五字段，下一就绪沿逐字段结清 N，额外沿 V=0、无额外握手。两组旧 UID 均取消，P 零有效交付。"
    status: active
  - id: S-Q-DOMAIN
    requirement: Q-OPEN-DOMAIN
    stimulus: "计划在合同确认后，由两实例真实生产者在 RST=0 且从已知合法空或部分占用起，于 clock 上升沿前驱动 io_enq_valid=1 和供应方指定的实际 io_enq_bits_* 合法值。许可不满足时应由源合同给定 EV 的行为。消费者按现行规则驱动 io_deq_ready=0 或 1。具体允许编码、前态与 EV 持续沿数待确认，当前不驱动未知的系统组合。"
    expected: "区分生产许可与叶级端口压力。合同给出哪一提议可发生、如何稳定及其预期有效和消费轨迹。"
    oracle: "当前启动输入缺少两实例的独立生产编码、许可与稳定规则。设计 C-DOMAIN 为追溯入口。"
    completion: "取得冻结合同后，逐实例由接口接收端在每个上升沿关联真实 EV、原始位向量、R、V 及有效五字段，分开记录提议、组合 V 和 V/R 握手。先复核实际发射是否获许可，再按独立轨迹对账至规定终态。完成前保持 gap。"
    status: deferred
    reason: "设计与验证负责人提供两实例编码、许可、互斥和可达历史的独立合同。接入不可变来源并重启复核后，补具体验证。"
  - id: S-Q-FIELD-CONTRACT
    requirement: Q-OPEN-FIELDS
    stimulus: "获得当前位型合同后，两实例各从复位释放且有容量起，由真实生产者在稳定的 EV=1 提议上升沿送合同给定的 io_enq_bits_* 原始编码。出口消费者先给 R=0 观察，随后以 R=1 的有效握手取记录。待确认的编码、精度值、字段组合和处理单位留给对应合同定义。"
    expected: "有独立依据时核对五字段的业务语义和精度，按各实例实际消费点核对其余 11 个字段应保留、裁剪或承接的义务。"
    oracle: "当前缺少生产类型和消费者独立所需精度，C-FIELD-CONTRACT 只提供核查路径。公开五字段位保真是单独的叶级候选判据。"
    completion: "各实例接收端记录输入提交沿的原始 io_enq_bits_* 与 V=R=1 上升沿消费的五个出口值，追踪仅入口字段至父级实际读者。按合同的单位、编码和精度对账，缺少消费路径或可核对值时相应结果继续 gap。"
    status: deferred
    reason: "两实例生产者、消费者与设计负责人提供锁定基线的字段赋值、读者和独立语义，确认实际裁剪或导出要求，接入后重启。"
  - id: S-Q-FLOW-CONTRACT
    requirement: Q-OPEN-FLOW
    stimulus: "合同确认后，从两实例实际生产者与消费者的可达历史建立四项前态。在 RST=0，消费者分别保持 R=0 或在下一上升沿给 R=1，记录生产者依据许可在 io_enq_valid 给 EV=0 或 EV=1 及当前标记，并记录后续各沿原标记保持、再提议或切换。当前只规划设计 C-FULL 的叶级受控压力。"
    expected: "独立定义父级满边界何时抑制或允许提议，反馈不可见时如何处理未交接条目，按条目确认承接方及终态。"
    oracle: "C-FLOW-CONTRACT 所需的当前父级流控、丢弃与重试合同尚未提供。S-Q-FULL 的固定叶级压力答案不定义父级义务。"
    completion: "沿真实生产端记录每个上升沿 EV、所提标记、许可及后续动作。消费者在 V=R=1 上升沿记录有效五字段与交付。按原 UID 对账每笔抑制、正常交接、保持、重试、丢弃或切换，并检查合同要求的最终去向。"
    status: deferred
    reason: "生产者和接口负责人按两实例提供满时许可、反馈、维持或重试规则和最终承接。独立规则冻结后重启复核。"
  - id: S-Q-PARENT
    requirement: Q-OPEN-PARENT
    stimulus: "以当前基线的 vbop_train_buf、pbop_train_buf 分别为对象，锁定实例类型和参数及生产、消费、时钟与复位路径。合同和连接核对后，从各自允许的已知前态由实际源在 RST=0 及有效上升沿前驱动 EV=1 与已确认的五字段原始值，真实就绪源驱动 R=0/1 并保留相位。"
    expected: "明确每实例的入口赋值、实际出口读者、就绪和复位路径，及当前叶级场景在该实例的适用义务。"
    oracle: "C-PARENT 与根 workspace 映射只定位实例。当前父级与生产/消费路径源码、Queue 类型声明及独立交接合同尚未作为接受输入提供。"
    completion: "逐实例在真实接收点追到从生产者的 EV/载荷上升沿提议、DUT 的组合 V/有效五字段，到消费者 V=R=1 的上升沿接收，并关联复位及实际类型。当前只有定位记录，不能复核父级的相位、接收值或最终交接。"
    status: deferred
    reason: "设计负责人交付锁定基线的父级和依赖声明，接口负责人补充独立交接合同。逐实例确认真实绑定后补证。"
  - id: S-Q-RESET-CONTRACT
    requirement: Q-OPEN-RESET
    stimulus: "在取得两处父级复位合同后，由实际复位源按确定的时钟关系驱动 reset=1 至合同脉宽后释放为 0。在合同适用时覆盖合法的空与在途历史及其定义的重合沿。生产者和消费者按接口隔离规则驱动 EV、R 为确定值，只有规则许可时才施加有效提议。未知复位窗与重合沿当前不进入叶级场景。"
    expected: "明确父级断言、释放、输入隔离和被取消条目的承接。由独立合同决定是否要求 RAM 禁写、清零或保留及其可观察时点。"
    oracle: "C-RESET-CONTRACT 所需父级复位及存储义务未提供。公开 V 和有效消费可以观察叶级逻辑隔离，不能辨认实际 RAM 写入或清零。"
    completion: "由消费者在合同定义的两沿间稳定相位和指定上升沿采样 reset、V、R 与有效五字段，逐项观察旧项是否取消、释放后哪一沿重新握手及去向。存在物理存储义务时由责任方另取对应写使能或存储观察，独立对账后才能关闭该义务。"
    status: deferred
    reason: "复位源、接口及存储负责人给出当前复位保护窗、取消责任和物理存储要求。按合同提供集成及必要的内部观察并接入后重启。"
  - id: S-Q-PARENT-POLICY
    requirement: Q-OPEN-PARENT
    stimulus: "从叶级初始化空前态，代驱训练生产者 RST=0、EV=1:A 跨提交上升沿，消费者 R=0。生产者下一沿 EV=0，消费者置 R=1，从组合 V=1 和 A 五字段处消费。"
    expected: "叶级交界为一次 A 的有效握手。接收后的训练预测、路由和跨模块任务另由真实消费者负责。"
    oracle: "设计规格责任边界与 C-PARENT。叶级五字段和 V/R 可核对交付，当前闭包无训练算法结果、路由结果或独立完成端口。"
    completion: "叶级接收端在 V=R=1 的上升沿对 A 五字段及一次消耗完成对账，继续一个 EV=0、R=1 上升沿见 V=0、无额外握手。握手后的业务结果由父级拥有真实输出、指定采样条件和独立判据时核对。"
    status: out-of-domain
    reason: "算法、路由及跨模块协作由对应训练消费者及父级集成验证负责。两实例的实际交接与观察缺口仍由 S-Q-PARENT 承接。"
```

## 基础事务 API 与终态

场景从已登记的 `env` fixture 建立复位后的空队列，用 `async with env` 持有输入所有权。环境复用已验收的唯一 driver、逐拍 monitor、历史模型和 checker，由同一原生时钟推进。场景通过 [事务类型](../../../testbenches/queue/transactions.py)和 [环境入口](../../../testbenches/queue/env/__init__.py)使用这些能力。

| 入口与返回 | 调用约定与证据 |
| --- | --- |
| `Offer(uid, payload, extras)` 或 `Offer.from_fields(uid, payload=..., extras=...)` | UID 是该环境内唯一的非负整数尝试编号，跨复位仍唯一。位置格式要求完整的五字段载荷和 11 项额外输入组。命名格式按端口后缀匹配，组内缺项、未知键、越宽或非整数值在驱动前报错。省略整个额外组表示主动选择全部为零的叶级激励。 |
| `await env.step(offer, ready=...)` | 执行一个上升沿。省略 offer 则 EV=0。空闲变化可用完整的 `idle_payload` 在 EV=0 时驱动，并在沿前及沿后复核实际输入。返回的 `offered_uid` 由该沿实测的 EV 与完整输入位型绑定，`expected_accepted_uid` 和 `expected_rejected_uid` 来自沿前输入历史。 |
| `QueueCycle.before`、`after`、`transfer`、`delivered_uid` | `before` 和 `after` 分别呈现沿前和首个沿后稳定队首。仅普通上升沿的沿前 V/R 握手产生 `transfer`。经五字段比较后将该次公开交付归到历史队首 UID。有效载荷相同的记录需要互异样本补证 UID 顺序。 |
| `await env.set_reset(asserted)` | 在低相位改变复位，记录同一两沿间窗口的实际队首及复位值。`cancelled_uids` 是断言时清算的叶级逻辑在途项，释放返回空取消集。复位持稳沿和释放后的观察由场景显式调用 `step`。 |
| `await env.drain(limit=n)` 与 `env.finish()` | `drain` 只在复位释放时允许最多 n 个 EV=0、R=1 上升沿，再检查清算。预算不足时保留其余在途义务并报错。场景按下表额外观察一个就绪沿。`finish` 在当前沿核对所有 UID 分类和终态及已观测握手次数，保持时钟和输入处于当前状态。原生推进、采样或比较发生首错后，该环境拒绝再推进，以免未对账的边沿继续进入历史。 |

顶层没有原生接纳输出。`io_enq_ready` 是闭包内部信号。逻辑接纳和满时拒绝依照候选叶级前态规则预测，由首个可见队首、最终有序交付或被拒标记在公开有效轨迹中缺席共同对账。满时和复位持稳时的 EV=1，以及生产编码未证实的合成位型，属于叶级端口压力。锁定基线映射定位 `Prefetcher.vbop_train_buf` 与 `Prefetcher.pbop_train_buf`，启动输入只有叶级和 RAM 闭包。生产者的字段关联、满时许可和最终重试或承接、消费者终态、父级复位窗口与物理 RAM 义务均保留在 `OPEN-001`。相应负责人需提供当前基线两实例的赋值、实际读者、入口许可和复位合同，接入后逐实例复核。参见 [绑定登记](../../../manifest/queue-ucagent-v2.json)、[顶层 RTL](../../../manifest/queue-ucagent-v2.json)及[接受输入的质量复核](../../../manifest/queue-ucagent-v2.json)。

## 后续基础 API 用例

用本规格的合成记录 A = `(0x101, 0x21, 1, 0x41, 0x801)`、B = `(0x102, 0x22, 0, 0x42, 0x802)`、N = `(0x10D, 0x2D, 1, 0x4D, 0x80D)`。按已知空前态和下表固定答案检查实测轨迹。候选规则的依据为 `inferred`。固定比较值来自测试输入及其规定递交时序，无需读取模型队首、输出反推 expected 或用 RTL 指针推导顺序。

| 最小事务与范围 | 独立 expected 与清算 |
| --- | --- |
| `C-SAMPLE / C-EMPTY`。空前态给一个就绪空闲沿，随后保持就绪提议 A 一次，再以 R=0 等待一沿。最后给 R=1。 | 空闲沿无有效项。A 提议沿实测 EV=1、无握手，沿后立即呈现 A 五字段。等待沿前后均为 A、无握手，恢复沿才交付 A 一次。额外就绪沿见空且无消费，再调用 `finish`。可区分空旁路、等待时误消费和首响应迟到。 |
| `C-MIDDLE`。R=0 提议 A 后，下一沿 R=1 且提议 B，然后以预算 1 排空。 | 同拍交付旧首 A，沿后才呈现 B。排空沿交付 B，额外就绪沿无效且无消费。逐字段和按 UID 检查 A、B 各一次，调用 `finish`。可区分新首提前交付和新尾漏写。 |
| `C-RESET`。R=0 提议 A 并保留在途，断言复位、显式跨一沿后释放，保持 EV=0、R=1 跨一沿，再提议 N 并消费。 | 断言前有效 A，断言后在相同沿号已无效，A UID 仅取消。释放空闲沿无消费，N 提议沿后才显现，下一就绪沿逐字段交付 N 一次。额外就绪沿无效且无消费，调用 `finish`。可区分同步清空和旧纪元泄漏。 |
| `C-FULL` 的最小拒绝对照。常规控制为从空送 A 后排空。压力控制为从空在 R=0 连续送 A/B/C/D，再从沿前满状态以 R=1 提议 X。 | 压力控制实测 X 跨沿，预测拒绝 X。该沿仅交付 A，随后预算 3 排空时依序交付 B/C/D。额外就绪沿无效且无消费，系列有效快照中没有 X，`finish` 结清所有 UID。可区分沿后空位被误用于本沿接纳。 |
| 准入和结束的设施反对照。合法控制送完整 A。各自改变一个条件，构造缺项、未知键、未知值、越宽值、重复 UID 或不足以清算 A 的预算。 | 准入错误在驱动前报错，后续合法尝试保留原计划沿号。预算不足报告尚未交付的 UID，显式允许下一就绪沿后才可交付并清算。设施自检不计入正式功能结果。 |

基础 API 的五个真实 RTL 节点及各自的定向通过范围见[阶段 12 证据](../../../manifest/queue-ucagent-v2.json)。正式场景执行、独立语义复核和覆盖证据继续由 `OPEN-002` 跟踪。

## 活跃场景与测试入口

下表列出全部 10 个 active 场景。已有 API 列引用阶段 12 的精确节点，结果以该轮签名回执为准。正式场景入口位于 [tests/test_queue_scenarios.py](../../../testbenches/queue/tests/test_queue_scenarios.py)，括号中的数量为参数节点数。阶段 14.1 参数级精确选择与固定预期见[阶段证据](../../../manifest/queue-ucagent-v2.json)。

| 场景 | 已有 API 节点与实测范围 | 正式场景入口与检查域 |
| --- | --- | --- |
| `S-Q-SAMPLE` | `tests/test_queue_api.py::test_empty_offer_wait_and_delivery`。已比较空闲、提议、等待、恢复四沿和额外空沿。 | 复用该节点。独立的交接相位及有效保护合同仍由 `OPEN-001` 承接。 |
| `S-Q-FIELDS` | API 节点已比较所用载荷的五字段。 | `test_payload_fields_preserve_bits`（11）。零、五字段单低位、四个多位字段最高位和混合位型各自比较并结清。 |
| `S-Q-ISOLATION` | 阶段 12 的定向选择未涉及。 | `test_extra_field_has_no_leaf_effect`（11）。每个额外字段各做一次全零基线与单变配对。 |
| `S-Q-EMPTY` | `tests/test_queue_api.py::test_empty_offer_wait_and_delivery`。已比较复位释放后的空前态、首项沿后有效及等待后的唯一交付。 | `test_empty_origin_with_continuous_ready`（2）。复位释放和已知排空两种起点均保持连续就绪，核对紧邻提交的下一沿唯一交付。 |
| `S-Q-FULL` | `tests/test_queue_api.py::test_capacity_control_accepts_and_drains_one` 和 `tests/test_queue_api.py::test_full_rejects_offer_even_on_dequeue_edge`。已比较单项常规接纳及满时同沿仅交付旧首的压力对照。 | `test_full_pressure_and_next_edge_reuse`（1）。串联未就绪满拒 X、同沿消费且满拒 Y、下一沿接纳 Z，核对固定顺序 A/B/C/D/Z。 |
| `S-Q-MIDDLE` | `tests/test_queue_api.py::test_same_edge_offer_delivers_old_head`。已比较占用 1 的 A/B 同沿换首。 | `test_middle_occupancy_and_operation`（9）。按规格以独立 Z 覆盖占用 1–3 与仅入、仅出、同沿入出，复用已有占用 1 轨迹作基础对照。 |
| `S-Q-STALL` | `S-Q-SAMPLE` 的 API 节点已比较一次空闲等待和恢复，关联保留在该节点的原始场景下。 | `test_stall_duration_and_append`（4）。一沿及两沿分别交叉不追加与追加到满。 |
| `S-Q-FIFO` | 阶段 12 的定向选择未涉及两轮历史。 | `test_fifo_two_rounds_in_one_epoch`（1）。同纪元两轮，核对第 4/5 笔的边界及八笔完整顺序。 |
| `S-Q-RESET` | `tests/test_queue_api.py::test_async_reset_cancels_old_uid_and_delivers_new_uid`。已比较单项在途的立即取消与新纪元恢复。 | `test_async_reset_from_each_occupancy`（3）。空、A/B 部分占用及 A/B/C/D 满三种断言前态均核对取消和唯一恢复交付。 |
| `S-Q-RESET-HELD` | 阶段 12 的定向选择未涉及持稳提议。 | `test_offer_during_held_reset_and_quiet_control`（1）。从相同 A/B 历史配对静默与跨沿提议 P，核对旧 UID 取消及仅 N 恢复交付。 |

43 个新增参数节点及 3 个既有对照均经定向执行，`results/20261209T075800Z-b857a9c7` 实测 46 PASS、0 FAIL、0 ERROR。新增场景从已知前态出发，用提交五字段和固定交付顺序独立核对监视器的沿前队首、有效握手及首个沿后稳定队首。待结清 UID 来自实际发射记录和历史预测，并由有界排空、取消及末尾空沿对账。复位持稳提议在低相位先撤回并采样，随后保持同一沿号释放复位。定向通过限于候选叶级判据。[逐节点原件](../../../manifest/queue-ucagent-v2.json)

`S-Q-DOMAIN`、`S-Q-FIELD-CONTRACT`、`S-Q-FLOW-CONTRACT`、`S-Q-PARENT`、`S-Q-RESET-CONTRACT` 保持 deferred，`S-Q-PARENT-POLICY` 保持 out-of-domain。这六项的证据依赖和承接方见场景矩阵。`OPEN-001` 保留独立父级合同及物理 RAM 义务，`OPEN-002` 保留正式执行与覆盖义务。合成位型、满时提议和复位持稳提议均按矩阵的叶级端口压力范围解释。

## 约束随机补充

固定场景继续承担空旁路、边界及单变量对照。新增随机节点从已知空前态驱动已登记的真实叶级 DUT，输入五字段按物理位宽取样，低 tag 字节区分提议，额外字段保持零。各沿的 expected 仍由输入历史生成，比较实际沿前和沿后队首及有效消费。

| 场景 | 新增抽样 | 可区分错误及完成义务 |
| --- | --- | --- |
| `S-Q-FIELDS`、`S-Q-FULL`、`S-Q-MIDDLE`、`S-Q-STALL`、`S-Q-FIFO` | `tests/test_queue_random.py::test_random_fifo_history`。初始 1–3 项，等待 5–10 沿并在抽样位置追加至满。满且不出与满且同沿出各施加一次端口压力。随后在占用 3、2、1 时各连续交接 5–8 笔，跨多次槽复用。 | 背压前后队首逐位持稳且零消费，满时压力项不进入有效轨迹，下一沿复用释放容量，有效交付按独立输入顺序逐字段核对。最后只余一笔，以一沿预算交付，再查额外就绪空沿和 UID 终态。 |
| `S-Q-RESET` | `tests/test_queue_random.py::test_random_reset_after_partial_delivery`。每次先持续交接 5–8 笔，再建立抽样在途数，两沿间静默断言并保持 1–4 沿。每个节点经历两次不同在途数的取消和恢复。 | 已交付前缀保持结清，仅在途后缀被取消。断言即时清空，持稳及释放后固定空闲沿均无消费，新纪元输入仅在提交沿后可见，随后一沿唯一交付并再查空沿。 |

随机样本只代表按位宽和稳定窗口约束的候选叶级历史。满时压力和合成编码的生产可达性、复位重合沿、系统时限、字段业务组合和 RAM 物理义务仍由既有 deferred、OPEN-001/002 和父级承接。逐场景适用性及实际签名见[阶段证据](../../../manifest/queue-ucagent-v2.json)。

## 独立参考模型与待自检样本

模型适用于 `public-292ba8ef6 / DefaultConfig` 的固定四项 `Queue4_PrefetchTrain` 叶级闭包。每次正常上升沿最多提议一条、消费一条。模型算法和样本答案只使用输入命令、已知历史和下列候选条款。已接受的 RTL2Spec 资料提供叶级条款的追溯，行为依据仍为 `inferred`。当前父级合同及生产可达性仍为 `open`。[设计规格](../design/queue.md#周期前态沿上动作与沿后观察) · [输入行为条款](../../../manifest/queue-ucagent-v2.json) · [独立依据缺口](../../../manifest/queue-ucagent-v2.json)

| 判据 | 条款与适用域 | 实现与比较 |
| --- | --- | --- |
| 接纳与顺序 | `Q-SAMPLE`、`Q-EMPTY`、`Q-FULL`、`Q-MIDDLE`、`Q-STALL`、`Q-FIFO`。从有效复位后的空态或可追溯的排空历史开始，驱动沿前稳定的 EV、R 和有效载荷。 | `QueueModel.predict` 从沿前列表求出接受、拒绝、完成及沿前和沿后队首。容量依据沿前存活数，完成项是就绪时的旧首。`commit` 按预测移除已消费项并追加被接纳项。沿后新首从下一上升沿起可消费。槽位回绕、读写指针与 RAM 实现不进入答案。 |
| 身份与数据 | `Q-FIELDS`、`Q-FIELDS-ISOLATION`。一笔提议分配一个测试侧 UID，跨复位仍唯一。有效队首的 `tag`、`set`、`needT`、`source`、`vaddr` 分别为 32、10、1、8、44 位原始无符号位向量。 | 模型保存输入 Offer 的 UID 和字段值。以字段为粒度精确比较 95 个有效载荷位，保留所有高位。这里没有地址单位换算、枚举语义或字段重编码。11 个额外输入参与驱动准入与采样校对，叶级模型的队首和消费预测对其取值不敏感。 |
| 复位与纪元 | `Q-RESET`。在两次上升沿之间断言或释放，稳定后观察。 | `set_reset(True)` 在一次断言转换上返回原队列的有序 UID，清除逻辑存活项并推进一次纪元。高电平持稳沿没有逻辑接纳或消费。释放从空开始，已取消项及持稳期间的提议均不得出现在恢复后的有效消费中。物理 RAM 内容和写入以及重合沿行为不受此判据约束。 |
| 公开观察与完成 | `C-SAMPLE`、`C-FIFO`、`C-RESET`。有效时检查沿前和首个沿后稳定队首，正常沿只以实测沿前 V/R 计公开握手。 | `QueueEnv.step` 在驱动和读 DUT 前调用模型。监视器采集 actual，`QueueChecker` 比较 EV、R、复位、有效队首与消费，通过后才提交预测和归属 UID。无效时检查 V 与无消费，输出载荷位可取任意值。公开接口没有接纳或 UID，引入互异载荷核对顺序，停送并持续就绪时按存活数排空，再观察一沿没有额外握手。 |

实现见 [历史模型](../../../testbenches/queue/model.py)、[事务类型](../../../testbenches/queue/transactions.py)、[实测比较及 UID 清算](../../../testbenches/queue/checker.py)和[环境调用链](../../../testbenches/queue/env/__init__.py)。同载荷的不同 UID 仍分别记账，公开值只能支持内容及消费次数的核对。记录满时或复位持稳时的提议属于叶级压力。锁定映射只定位两处父级实例。生产者许可和重试、消费者所需字段与交付后结果、父级复位及 RAM 义务继续由 `OPEN-001` 跟踪。模型自检、正式功能场景、回归及覆盖证据继续由 `OPEN-002` 跟踪。

### 固定答案及单一错误规则

各样本从已知空态开始，除表中明确说明外复位已释放。A、B、N 沿用基础 API 五字段值，分别分配 UID 10、11、19。另用 C（UID 12）=`(0x80000103, 0x203, 1, 0x83, 0x80000000803)`、D（UID 13）=`(0x104, 0x24, 0, 0x44, 0x804)`、X（UID 14）=`(0x105, 0x25, 1, 0x45, 0x805)`。每个子轨迹使用自己的环境，省略的额外字段组为零。表中预测元组顺序为（沿前队首、沿后队首、接纳、拒绝、消费、沿前占用），`∅` 表示对应事件或有效队首缺席。这些常量可直接比较模型预测，预期列表也可在自检中按比较后的模型提交逐沿核对。

| 正常历史或合法叶级对照 | 应得到的固定答案 | 应被区分的错误规则 |
| --- | --- | --- |
| 空队列、R=1，提议 A。下一沿保持 A 在途且 R=0，无提议。再以 EV=0、R=1 消费。 | 提议沿为 `(∅, A, A, ∅, ∅, 0)`。等待沿为 `(A, A, ∅, ∅, ∅, 1)`。恢复沿为 `(A, ∅, ∅, ∅, A, 1)`，随后一个 R=1 沿保持空。 | 空旁路会把消费提前到提议沿。等待时误消费会提前移除 A。两种错误各在首次分歧沿比较。 |
| 以 R=0 预置 A，再在 R=1 时提议 B。另以相同方式预置 A、B，再在 R=1 时提议 C。 | 两个目标沿分别为 `(A, B, B, ∅, A, 1)`、`(A, B, C, ∅, A, 2)`。各自排空序列为 B 和 B/C。 | 若优先消费新提议，在目标沿会交付 B 或 C。若把新提议置于旧尾之前，第二组沿后或排空顺序会变。 |
| 以 R=0 预置 A/B/C，对照组在 R=1 提议 X。压力组从同样前缀再以 R=0 接纳 D 后，在 R=1 提议同样的 X。 | 未满目标沿为 `(A, B, X, ∅, A, 3)`，排空 B/C/X。满目标沿为 `(A, B, ∅, X, A, 4)`，排空 B/C/D。两组都再观察一个就绪空沿。 | 若用先出队后的深度授权接纳，未满组答案相同，满组会额外接纳 X，最终应为空的沿仍会交付 X。 |
| R=0 预置 A/B/C/D，连续两个 EV=0、R=1 沿消费，再以 R=0 提议 X/N 并排空。配对轨迹仅把 A/B/C/D/X/N 的 UID 改为 90/3/70/4/60/1。 | 前两次交付 A/B，随后排空 C/D/X/N，再观察一个就绪空沿。两个轨迹的可见五字段序列相同，各自按提交顺序清算对应 UID。 | 依数值排序 UID 会打乱配对轨迹。把槽位序号当年龄会在复用后提前呈现 X 或 N。 |
| R=0 预置 C，下一 R=0 沿无提议并等待，再以 R=1 消费 C。 | 等待和消费处的有效载荷逐字段等于 C。有效时清除 `tag[31]`、`set[9]`、`needT[0]`、`source[7]` 或 `vaddr[43]` 中任一位，均与固定答案不符。 | 分别用单个位截断的错误投影同完整值对照。失效的输出样本容许任意位型，比较规则应继续判为无队首。 |
| 以 R=0 预置 A/B，两沿间断言复位，持稳期间以 R=1 提议 X，再释放。以 R=1 提议 N，下一就绪沿排空。 | 断言立即报告取消 `(10, 11)`、队首空、占用 0、纪元从 0 到 1。持稳沿为 `(∅, ∅, ∅, X, ∅, 0)`。释放不新增取消或纪元。N 提议沿为 `(∅, N, N, ∅, ∅, 0)`，下一就绪沿只消费 N，随后就绪空沿无消费。 | 延迟清空会在断言后仍留 A/B。保留持稳提议或恢复旧队首会使释放后非空或交付额外 UID。漏取消 B 或按持稳沿推进纪元均应被固定答案检出。 |
| 复位取消范围对照。R=0 预置 A/B，先在 EV=0、R=1 沿交付 A，再在两沿间断言复位。 | A 的 UID 10 已交付，断言只返回取消 `(11,)`，队首立即为空。 | 清算整个纪元而非复位前仍在途的集合会错误地取消 A。 |

其中满时侧和持稳提议侧只用于叶级区分。错误规则应以固定错误预测变体逐项复核，现有监视器翻转对照只能说明比较路径会发现输入输出差异。本表为后续模型自检准备，当前阶段未执行这些成对样本。
