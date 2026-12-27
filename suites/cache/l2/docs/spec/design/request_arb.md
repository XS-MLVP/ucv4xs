
# request_arb 设计规格

## 对象、版本与输入盘点

- 验证对象为香山公开主线 `public-9b0eeb0a5` 的 `l2/request_arb`，顶层模块 `RequestArb`，配置 `DefaultConfig`。基线记录于 [baseline.json](../../../manifest/request_arb.json)，commit 为 `9b0eeb0a578200b0cff50e0f03f10d459adef1ab`。
- 本次唯一 RTL 输入为 [RequestArb.sv](../../../manifest/request_arb.json)，共 3,619 个物理行，SHA-256 为 `7d08a8cf322512adedcb18a0e5f479ab995eea11231dd63e412a08dd59630c1d`。顶层无 Verilog 参数覆盖，生成端口共 1,383 个，其中输入 1,044 个、输出 339 个。主要字段宽度为 set 10、tag 30、off 6、way 3、wayMask 8、MSHR ID 8、Refill/Release Buffer 读索引各 8。
- 托管工程为 `ut_project`，登记于 [workspace.json](../../../workspace.json)，fixture 为 `conftest.py`，环境入口为 `env/__init__.py`，唯一 DUT 测试入口为 `tests`，设计规格与验证规格分别为 `docs/spec/design/request_arb.md`、`docs/spec/verification/request_arb.md`。实际盘点结果见 [input_inventory.json](../../../manifest/request_arb.json)。
- [previous_project](../../../manifest/request_arb.json) 只作为只读的历史交付参考。其记录的是 `public-292ba8ef6 / DefaultConfig` 与另一份 RTL 哈希，不能作为本轮构建、运行、覆盖或签核证据。当前 commit 与 RTL SHA-256 均已变化；后续阶段须在新工作区建立新构建、新结果目录并核对节点与行为差异。
- 当前输入模式为 `derive`。启动时没有独立设计合同；RTL 只支持 `inferred` 候选，不能单独构成独立正确性证明。任何 `confirmed` 要求都必须来自启动时已提供且未变化的独立输入；目前没有可确认的独立行为条款。
- `input_inventory.json` 的 `documents` 为空，本轮没有可逐物理行审阅的原始文本规格，因此来源逐行映射不适用，未创建或伪造 `line_map`。本轮仍按当前 RTL、端口和上游/下游责任复核行为分组、要求和检查点；RTL 行号只定位实现线索，不提升为独立确认依据。

## 本层职责与责任边界

RequestArb 位于 CoupledL2 Slice 的叶级请求入口。它负责从 Sink A/B/C 与 MSHR 任务入口筛选候选，维持一个 MSHR 暂存项和一个流水线输出相位，产生目录读请求、入口通知、提示事件、Refill/Release Buffer 读索引以及分拍状态观察，并把选中的完整任务交给主流水线。

本层的本地接受边界是采样上升沿的 valid/ready 握手；MSHR 暂存与流水线输出在复位或推进时更新。Sink、MSHR 和目录接口先记录沿前组合候选、阻塞与握手，再核对沿后有效载荷和伴随输出。目录响应与实际 way、主流水线 s3 访问资格、DataStorage 实际请求、Hint 队列与 Refill/Release Buffer 的分配、返回数据、消费和释放、响应退役及系统级复位隔离均由父级或对应子模块承接，不能由叶级端口通过推断为已完成。

当前配置没有独立 flush、重放或取消输入。高有效异步复位清空本地状态并启动 Sink 开放计数；系统级取消、重送和父级在途事务终态仍属于未确认范围。

## 主要行为与风险

| 行为族 | 候选行为 | 主要风险与未证明范围 |
| --- | --- | --- |
| G-SINK | Sink 逐路筛选、C/B/A 优先级、逐源与共享阻塞、目录忙和旧 MSHR 暂存对入口的影响 | 无独立 producer 合同；需验证逐路递补、共享阻塞不递补、旧项占用、双入口以及大量未读反馈字段无本地副作用。 |
| G-MSHR | 单项 MSHR 暂存、旧项驻留和推进、空槽接受、同沿换入及替换读等待 | 需要区分旧项与新项的 UID、同沿释放/换入、替换任务目录等待及禁止替换项同沿覆盖。 |
| G-STALL | 相邻提交的 bank 冷却、两类 Hint 例外、提示满门控、流水线捕获与等待采样 | 银行规则只由紧邻前次推进驱动；Hint 编码与父级满来源缺独立合同；须验证空拍、异 bank、双阻塞和捕获相位。 |
| G-DIR | 普通或替换目录读、重试 wayMask、低三位 replacer opcode、实时 A 维护字段及入口通知 | 目录初始化、合法替换/重试、CMO 资格和低三位是否足够尚未确认；实时 A 的 `cmoAll`/`cmoWay` 直通是无条件选择的风险候选。 |
| G-BUFFER | 旧 MSHR/C 提示、Refill 与 Release 读资格、独立索引、双读以及 status 分相观察 | 叶级只输出有限提示和读索引；父级实际队列占用、retry 身份、缓冲分配、读数据与消费均未证明。 |
| G-RESET | 高有效异步复位、本地载荷清除、Sink 计数开放和 MSHR 提前准入 | 本地清除不等于系统取消；父级同步释放、目录初始化、入口隔离和外部在途终态待独立合同。 |

静态源码线索还显示 `io_dirRead_s1_bits_cmoAll` 与 `io_dirRead_s1_bits_cmoWay` 直接取自实时 `io_sinkA_bits_cmoAll`、`io_sinkA_bits_way`，与当前胜者无关。该线索来自 RTL，不能单独确认是设计缺陷；后续动态阶段应保留为未确认候选，并以消费者合同和合法正反控制判断。

## 端口、时序与观察精度

`RequestArb` 的唯一时序输入是 `clock`，唯一复位输入是高有效异步 `reset`（`always @(posedge clock or posedge reset)`）；接口没有独立 flush、cancel 或重放端口。Sink A/B/C 与 MSHR 入口各有 1 位 `valid` 输入、1 位 `ready` 输出和 98 个可区分载荷字段。目录入口有 1 位 `ready` 输入、1 位 `valid` 输出和 11 个字段输出，没有目录响应或重试返回端口。`io_taskToPipe_s2`、两路 Hint、入口通知、两路 Buffer 读和 status 均没有外部 `ready`；内部 `s2_ready` 只是本地捕获门控，不能当作缺失的下游背压合同。`io_status_s1_tags_2`/`sets_2` 来自独立的 `io_ATag`/`io_ASet`，不是 Sink A 载荷。

- **Sink 时序**：候选选择与 `ready` 是组合逻辑，`ready` 取决于当前 `valid`、逐源/共享阻塞、`resetFinish`、目录 `ready`、内部 `s2_ready` 和旧 MSHR 占用；只有采样沿 `valid && ready` 才记接受。`status_vec_0_valid` 表示 s1 候选而非握手，在 `s2_ready=0` 时仍可为高。
- **MSHR 时序**：单项暂存只在 `s0_fire` 沿写入；普通旧项 `s1_fire` 的同一沿可接收新项，但只要旧项是 `s1_needs_replRead` 候选，入口 `ready` 就被压低，不能同沿换入。
- **流水线时序**：`s1_fire` 在沿后更新 `task_s2_valid`、98 字段和两路 Buffer 读；`prev_ds_fire` 记录上一沿是否形成银行历史。`prev_ds_bank` 本身没有异步复位分支，但 `prev_ds_fire` 清零使其在复位后失效。
- **无 ready 输出**：两路 Hint、入口通知、Buffer 读和 status 只能观察叶级发出值，不能从这些端口证明父级接受、排队、返回数据或完成事务。

| id | 字段/行为 | 内部语义宽度与写读者 | 实际观察端口 | 消费者需要 | 当前判断 | 关闭条件 | 承接与影响 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| OBS-01 | 四源到 s2 的完整任务 | 98 个字段；s1 选择/旧 MSHR 暂存写，s2 寄存输出 | `io_sinkA/B/C_bits_*`、`io_mshrTask_bits_*`、`io_taskToPipe_s2_bits_*` | MainPipe 需要完整任务；当前每字段均有端口 | 本地字段观察闭合，合法域和保持规则仍为 inferred | 取得同基线 producer/consumer 合同并逐字段确认编码、保持和消费 | RequestArb/MainPipe；不能由端口齐全推出上游输入合法或下游已消费 |
| OBS-02 | opcode 精度 | `task_s1_bits_opcode` 为 4 位；目录 `replacerInfo_opcode` 取低 3 位，s2 保留 4 位 | `io_dirRead_s1_bits_replacerInfo_opcode[2:0]`、`io_taskToPipe_s2_bits_opcode[3:0]` | Directory 是否只需要低 3 位尚未证明 | open，保留位宽裁剪候选 | 由 Directory/MainPipe 合同确认 opcode 合法集合及高位语义，并用高低位不同对照验证 | Directory/MainPipe；当前不能确认低 3 位无损 |
| OBS-03 | CMO 维护字段 | `cmoAll` 1 位、`cmoWay` 3 位；组合逻辑直接读取实时 Sink A，不随候选胜者选择 | `io_dirRead_s1_bits_cmoAll`、`io_dirRead_s1_bits_cmoWay` | Directory 需要与当前目录请求同身份的维护范围 | open，且存在非胜者/无效 A 直通风险候选 | 取得 CMO 资格合同和父级连接，构造 A 无效及非 A 胜出时的合法正反控制 | Directory/MainPipe；不能用当前叶级端口形状关闭该风险 |
| OBS-04 | retry wayMask | MSHR `way` 3 位、`mshrRetry` 1 位；组合计算 8 位掩码 | `io_dirRead_s1_bits_wayMask[7:0]` | Directory 需要精确单 way 清除或默认 `0xFF` | 本地 8 位计算可观察；实际 way/响应未证明 | 取得替换与重试合同，核对 way 0 至 7、非 retry、响应和实际 way | Directory/MainPipe；不能由掩码正确推出目录命中或替换正确 |
| OBS-05 | Hint 交接 | 两路各 98 字段输出，无 ready；只有 1 位 `hint_s1QueueFull` 反馈 | `io_mshrHintQInfo_*`、`io_sinkCHintQInfo_*`、`io_hint_s1QueueFull` | Hint 队列需要占用、满来源、retry 身份和消费语义 | 发出字段可见，接收与队列生命周期 open | 取得 Hint/MainPipe 合同和真实队列/retry 轨迹，逐 UID 对齐入队、仲裁与消费 | Hint/MainPipe；不能把 valid 当作已被接受 |
| OBS-06 | Refill/Release 读索引 | 两路各 1 位 valid 和 8 位索引，无 ready、数据或释放端口 | `io_refillBufRead_s2_*`、`io_releaseBufRead_s2_*` | Buffer 需要按 ID 返回数据、消费并释放 | 本地请求索引可观察，资源生命周期 open | 取得 Buffer 分配/读返回/释放合同和逐 ID 轨迹，配对错索引与无响应对照 | Refill/Release Buffer；不能证明实际读取、数据正确或资源已结清 |
| OBS-07 | status 分相观察 | 四路 30 位 tag/10 位 set；两相 valid/channel 与 toTX 字段；组合/寄存输出 | `io_status_*` | 调试或父级诊断可能使用，不能代替握手 | 本地端口形状闭合；是否被消费者使用及其语义 inferred | 若消费者依赖 status，取得其合同并核对等待/提交分相；否则仅作诊断观察 | MainPipe/诊断；`vec_0` 为候选，不能作为 s2 提交证据 |
| OBS-08 | 未接线反馈 | 两个 `blockG` 输入及 16 组 `io_msInfo_*` 输入在当前 RTL 只有声明、无读者 | 仅对应输入端口，无输出派生 | 父级真实含义未知 | 当前叶级闭包内变化不应影响任何输出；不据此判断父级不需要它们 | 取得父级连接合同，确认这些端口是被裁剪、遗留还是上层仍需使用 | 父级 Slice/连接生成；当前测试可做无副作用对照，不能声称父级功能已覆盖 |
| OBS-09 | 本地复位与开放 | `resetIdx` 10 位、`resetFinish` 1 位、`prev_ds_fire` 1 位、暂存/s2 valid 与载荷 | `io_sinkA/B/C_ready`、`io_mshrTask_ready`、`io_taskToPipe_s2_valid` 等叶级输出 | 父级需要系统复位隔离与在途事务终态 | 本地异步清除和 1024 沿开放计数 inferred；系统语义 open | 取得父级复位树、目录初始化、隔离和取消/重送合同及逐 UID 轨迹 | 系统复位与父级；不能由本地清空推出外部在途事务已取消 |

## 覆盖目标与退出约定

- 原生覆盖不得降低或删分箱。`COVERAGE-POLICY.json` 规定的 line/branch/toggle 目标分别为 99%/99%/90%；本次用户要求最终原始行覆盖率必须严格大于 60%。两项约束同时保留，不能以超过 60% 替代 99% 的正式目标，也不能因未达 99% 而隐藏原始行计数。
- 功能覆盖沿用 Toffee 默认目标。每个正权重组、覆盖点和交叉的目标为 100%，除非后续验证合同明确给出独立依据；禁止通过删除 bin、缩小交叉或扩大豁免取得绿色结果。
- 必须使用本工作区的新受管构建、冒烟、定向、稳定全量运行及同轮覆盖证据；旧收据、旧原生包和旧 `previous_project` 结果不构成本轮通过证据。
- 报告交付与硬件验收分开判定。报告必须如实保留 FAIL、ERROR、XFAIL、SKIP、UNCERTAIN、未运行场景、OPEN 项、未确认要求和覆盖缺口，并给出证据位置与关闭条件。
- 硬件验收要求当前 RTL、参数、构建与全量选择可追溯，必验场景使用合法激励实际到达比较与完成义务，原始行覆盖严格大于 60%，并满足 99/99/90 与功能目标。任何真实失败、独立依据缺失、必验缺口未闭合或未偿还事务义务都会阻止对应范围的硬件通过。
- 本阶段只完成输入盘点、范围与责任边界约定，不编写全量用例，也不声称任何构建、仿真、覆盖或硬件行为已经通过。

## 行为分组与要求

所有 `P-*` 要求为基于当前 RTL 的 `inferred` 候选；所有 `OPEN-*` 要求保持 `open`，不得在取得同基线独立合同前降格为已确认要求。

```yaml
kind: design
dut: request_arb
behavior_groups:
  - id: G-SINK
    behavior: Sink A/B/C 逐源筛选、C/B/A 优先竞争、共享门控和入口交接
    source: inputs/rtl/RequestArb.sv#L1549-L1622
    responsibility: RequestArb 负责本地握手和候选选择；真实 Sink 生产者及父级任务消费不由本层证明。
    requirements: [P-SINK, OPEN-PARENT-01]
  - id: G-MSHR
    behavior: 单项 MSHR 暂存、旧项推进、空槽接受和同沿换入
    source: inputs/rtl/RequestArb.sv#L1534-L1548
    responsibility: RequestArb 管理一个本地 MSHR 暂存项；父级负责真实分配、取消和下游退役。
    requirements: [P-MSHR, P-DIR, OPEN-PARENT-01]
  - id: G-STALL
    behavior: 相邻提交 bank 冷却、Hint 例外与提示满门控、流水线捕获
    source: inputs/rtl/RequestArb.sv#L1622-L1637,L2070-L2072,L2757-L2760
    responsibility: RequestArb 负责候选门控与沿后流水线；MainPipe s3 和实际 DataStorage 访问由父级承接。
    requirements: [P-STALL, OPEN-PARENT-01, OPEN-BUF-01]
  - id: G-DIR
    behavior: 普通与替换目录读、重试掩码、维护字段和入口通知
    source: inputs/rtl/RequestArb.sv#L3188-L3222
    responsibility: RequestArb 负责目录请求端口和通知；目录/MainPipe 负责响应、重试、实际 way 与 CMO 消费。
    requirements: [P-DIR, OPEN-DIR-01]
  - id: G-BUFFER
    behavior: 旧 MSHR/C 提示、Refill/Release 读索引和分相状态观察
    source: inputs/rtl/RequestArb.sv#L3339-L3617
    responsibility: RequestArb 负责提示、读索引和 status 输出；父级 Hint/Buffer 负责实际队列、读数据和消费。
    requirements: [P-BUFFER, OPEN-BUF-01, OPEN-PARENT-01]
  - id: G-RESET
    behavior: 异步复位、本地状态清除、Sink 开放计数和 MSHR 提前准入
    source: inputs/rtl/RequestArb.sv#L1742-L1952
    responsibility: RequestArb 负责局部状态清除与开放计数；系统复位隔离、目录初始化和外部在途终态由父级承接。
    requirements: [P-RESET, OPEN-RESET-01]
requirements:
  - id: P-SINK
    statement: 三路 Sink 仅将 valid 且未被对应阻塞的源视为候选，再按 C、B、A 顺序选择；高优先候选因自身阻塞失格时允许低优先递补。resetFinish、目录 ready、内部 s2_ready 或旧 MSHR 暂存状态形成的共享门控会压低三路 ready，不得把无握手候选记作 Sink 接受。非复位且 Sink 开放后，每个采样沿至多接受一路 Sink，且接受与同一沿的目录读条件绑定。
    precondition: 已从复位释放并经过 Sink 开放窗口；三源使用独立 UID 与可区分载荷，分别构造空、单源、双源和三源竞争，并单变量切换逐路阻塞、共享门控、目录 ready 和 MSHR 暂存占用。当前缺少独立 producer 保持合同；动态场景应显式保持未接受载荷直到合法握手，但该保持只作为 inferred 测试约定。
    observation: 沿前采样 A/B/C/MSHR valid/ready、逐路阻塞、目录 valid/ready、status vec[0] 和两路提示；沿后采样 taskToPipe_s2 valid 与完整载荷。
    timing: Sink 接受仅在非复位上升沿 valid 与 ready 同时为高时记账；ready 是当前 valid、阻塞和共享门控的组合函数。status_vec_0_valid 仅表示 s1 候选，可在内部 s2_ready=0 时仍为高，不能替代握手。
    source: inputs/rtl/RequestArb.sv#L1549-L1622
    basis: inferred
    next_action: 取得同基线 Sink/MSHR producer 合同与父级连接，确认合法编码、保持规则和公平性。
  - id: P-MSHR
    statement: RequestArb 维持一个 MSHR 暂存项；空槽可接受新项，普通非替换旧项在 s1_fire 的同一沿也可按入口许可换入新项。只要当前旧项满足 s1_needs_replRead，入口 ready 即被压低，因此替换项不能与任何新 MSHR 同沿换入；替换项在目录未 ready 或 MainPipe blockG 时保持等待，非替换项不依赖替换目录接受。旧项有效的沿（包括其推进/释放沿）Sink ready 均被抑制，但普通项可在该沿与 MSHR 新项换入并存。
    precondition: 建立空槽、普通旧项驻留、普通旧项推进、替换旧项成功推进和替换旧项等待前态；新旧事务使用相异 UID，包含相同 mshrId 与不同 mshrId 的对照，并单变量切换目录 ready 与 MainPipe blockG。
    observation: 沿前采样 MSHR valid/ready、旧槽可观察输出、目录 valid/ready 与 blockG；沿后采样 s2 valid/UID、提示有效和旧项是否继续等待。
    timing: 槽位在采样上升沿更新；替换候选存在的整个周期都抑制入口 ready，等待期间旧项不得被覆盖，成功替换推进后也须下一沿才可接受新候选；普通项可在推进同沿换入。
    source: inputs/rtl/RequestArb.sv#L1534-L1548,L1952-L2069
    basis: inferred
    next_action: 取得 MSHRCtl 的真实任务分配、重试、取消及父级消费合同。
  - id: P-STALL
    statement: 上一沿本地推进记为 prev_ds_fire，但若该沿接受的是 Sink A 且 opcode=5 则不计入；下一候选若与历史同 set[0] bank 且不属于“非 MSHR、channel[0]、opcode=5”例外则被阻止。hint_s1QueueFull 只在旧 MSHR 候选满足 channel[0] 且（opcode∈{1,4,5,8} 或 mergeA 且 aMergeTask.opcode∈{4,5}），或无旧 MSHR 时的 Sink C 候选上形成门控。taskToPipe_s2 为寄存器输出，沿后 valid 与 98 字段仅在 s1_fire 更新。
    precondition: 构造相邻同 bank、异 bank、空拍，分别覆盖上一项为 Sink A opcode 5、Sink B/C opcode 5、其它 opcode；当前候选覆盖非 MSHR channel[0] opcode 5 例外及两类 MSHR Hint 条件，并单变量切换提示满、与 bank 同时阻塞。
    observation: 沿前采样四源、目录、提示满、候选 status 和两路提示；沿后采样 taskToPipe_s2 valid、完整 98 字段和两路缓冲读。
    timing: bank 历史只引用紧邻上一采样沿，复位后 prev_ds_fire 为零；prev_ds_bank 虽未显式异步清零也因历史无效而不参与门控。提示满为实时门控；流水线载荷只在 s1_fire 沿后更新。
    source: inputs/rtl/RequestArb.sv#L1622-L1637,L2070-L2072,L2757-L2760
    basis: inferred
    next_action: 取得 MainPipe s3 与实际 DataStorage 请求合同，核实 bank 规则、Hint 编码及提示满含义。
  - id: P-DIR
    statement: 普通 Sink 的目录 valid 与目录 ready 同沿门控，因此 ready=0 时不会先呈 valid；替换 MSHR 的目录 valid 可在 ready=0 时等待，但仅在目录接受且未被 MainPipe blockG 阻塞时推进。目录字段默认 wayMask 为 0xFF，旧项 mshrRetry 时清除其 way 对应位；opcode 取 4 位任务的低 3 位。入口通知的旧 MSHR 项为 mshr_valid && s2_ready && metaWen，不要求 s1_fire，C/B 项分别对应真实握手。
    precondition: 构造普通、替换、非替换、retry 与 way 0 至 7、opcode 2 与 dsWen、低三位相同但高位不同的 opcode，以及 A 无效或非 A 胜出时实时 A 维护字段的对照；另分别构造旧 MSHR metaWen 与目录等待、C/B 握手、无握手和共享门控。
    observation: 沿前采样目录 valid/ready 与全部字段、入口通知 valid/set、旧项 metaWen/s2_ready 和源握手；沿后采样同 UID 的 s2 载荷。
    timing: 目录 valid、字段和入口通知按组合沿前观察；只有目录自身 valid/ready 握手才记目录接受，旧 MSHR 入口通知不得被当作目录完成或 s1_fire 证据。
    source: inputs/rtl/RequestArb.sv#L3188-L3222
    basis: inferred
    next_action: 取得 Directory/MainPipe 的初始化、合法替换/重试、CMO 和低三位 opcode 消费合同。
  - id: P-BUFFER
    statement: 旧 MSHR 本地推进产生 mshrHintQInfo，C 真实接受产生 sinkCHintQInfo；s2 有效时按任务属性产生 Refill/Release Buffer 读有效与索引，两路读可同时有效。Refill id 恒取任务 mshrId；Release id 在 snpHitRelease=1 时取 snpHitReleaseIdx，否则取 mshrId，即使任务来自 MSHR。status 四路地址依次观察 C、B、独立 A 和旧 MSHR，vec_0 为候选相位，vec_1 为沿后 s2 相位。
    precondition: 使用真实接受的相异 UID、可区分 MSHR ID 和命中释放索引，覆盖 Refill 两分支、Release 三分支、单属性否定、双读、无读、空拍、索引边界，以及 status 候选等待与 s2 提交分离。
    observation: 沿前采样两路提示 valid 与完整载荷、源接受、旧项推进、四路 status 地址和 vec_0/TX_0；沿后采样 s2、两路读 valid/id 及 vec_1/TX_1。
    timing: 提示与当沿旧 MSHR/C 事件同相；Buffer 读资格与沿后有效 s2 同相；无效任务不得产生陈旧读。vec_0 在等待时仍可有效，不能据此记 s2 提交。
    source: inputs/rtl/RequestArb.sv#L3339-L3617
    basis: inferred
    next_action: 取得 Hint/MainPipe/Refill/Release Buffer 的真实队列、分配、读返回和消费合同。
  - id: P-RESET
    statement: 高有效异步复位清除 MSHR 暂存、流水线有效及载荷、prev_ds_fire 和开放状态，并把 resetIdx 置于 1023；prev_ds_bank 没有异步清零分支，但因 prev_ds_fire=0 而失效。释放后第 1024 个非复位上升沿使 Sink 开放，最早第 1025 沿可接受合格 Sink；复位有效时即使 MSHR valid/ready 双高也不得捕获任务。
    precondition: 在空闲、仅暂存、仅流水线和两者并存前态施加异步复位；另在复位内构造 MSHR valid/ready 双高，并在释放后固定其它准入条件。所有保证以已经实际施加复位为前提，不依赖未复位仿真初始随机值。
    observation: 复位稳定后采样 s2 valid、提示、两路读、Sink ready 与本地状态可见字段；释放后逐沿采样开放边界和 MSHR 接受，再检查旧身份不会重现。
    timing: 异步复位断言优先于时钟采样；Sink 开放以非复位上升沿计数，不以复位释放后的组合延迟推断。系统级复位释放、目录初始化和外部在途终态不由本要求证明。
    source: inputs/rtl/RequestArb.sv#L1742-L1952,L2070-L2072,L2757-L2760
    basis: inferred
    next_action: 取得系统复位负责人对极性、同步释放、目录初始化和在途取消/重送的独立合同。
  - id: OPEN-PARENT-01
    statement: 真实 Sink/MSHR producer 编码、合法字段组合、任务保持、阻塞连接、公平性、MainPipe s3 实际访存资格、DataStorage 请求与最终退役关系尚未独立确认。
    precondition: 提供同基线的父级连接源码、独立 producer/consumer 合同和带 UID 的真实运行轨迹。
    observation: 叶级可观察四源握手、候选和 s2；父级 s3、DataStorage、响应与最终消费不在本 DUT 端口内。
    timing: 各层按自身有效资格和真实周期建立因果链，端到端完成时限待合同定义。
    source: pending-independent-contract
    basis: open
    next_action: 由 Slice/接口负责人提供父级合同和合法正反轨迹，再补充跨层检查。
  - id: OPEN-DIR-01
    statement: 目录初始化、合法替换/重试、缓存维护资格、低三位 opcode 是否充分、等待稳定规则、响应、重试回送和原请求重发尚未独立确认。
    precondition: 提供同基线 Directory/MainPipe 合同、源码连接和合法查询响应轨迹。
    observation: 叶级可核目录握手与字段，但无目录响应、实际 way 和原请求重发确认。
    timing: 目录请求、响应、重试和重发按各自握手与身份采样，完成义务待合同定义。
    source: pending-independent-contract
    basis: open
    next_action: 由 Directory/MainPipe 负责人补齐合同与带身份轨迹，确认 opcode 裁剪、wayMask 和实时 A 字段消费。
  - id: OPEN-BUF-01
    statement: Hint 队列实际占用、满来源、有效 retry 身份、合并源与 C 任务、父级 s3 提示、Refill/Release Buffer 分配、读返回、消费和释放规则尚未独立确认。
    precondition: 提供同基线 Hint/Buffer/MainPipe 合同、真实队列与缓冲分配历史。
    observation: 叶级只观察一位满输入、两路提示和有限读索引；父级需另采队列占用、retry、读数据和最终消费。
    timing: 提示/仲裁/消费及索引请求到数据返回、释放的完成义务待合同定义。
    source: pending-independent-contract
    basis: open
    next_action: 由 Hint/Buffer/MainPipe 负责人提供实际分配与消费合同和逐 UID 轨迹。
  - id: OPEN-RESET-01
    statement: 父级复位同步与释放、复位内入口隔离、目录初始化和外部在途请求、响应、取消、重送及资源终态尚未独立确认。
    precondition: 提供同基线父级复位树、隔离合同和复位前后真实在途事务历史。
    observation: 叶级只能核对本地清除与开放计数，父级目录初始化、外部响应、资源释放和新旧身份隔离需外部轨迹。
    timing: 异步断言与父级同步释放、初始化及在途收敛时限待独立合同定义。
    source: pending-independent-contract
    basis: open
    next_action: 由系统复位与目录负责人提供同基线时序合同和按 UID 的复位前后轨迹。
checkpoints:
  - id: CK-SINK
    requirement: P-SINK
    stimulus: 在 Sink 已开放、空暂存且目录可接受时，用互异 UID 构造单源、双源和三源竞争，并单变量切换逐路阻塞与共享门控；未接受载荷按 inferred 约定保持到握手。
    observation: 沿前保存四源 valid/ready、阻塞、目录握手、status vec[0] 和提示；沿后保存 s2 valid 与完整载荷。
    comparison: 按独立输入历史和候选规则比较至多一个 Sink 接受、胜者身份及沿后 98 字段；失格或失选源不得产生额外接受或提交。status_vec_0 只与候选相位比较，即使 s2_ready=0 时仍为高也不得记成接受。
  - id: CK-SINK-WAIT
    requirement: P-SINK
    stimulus: 构造共享门控、目录忙、全部源阻塞、旧 MSHR 占用以及空槽时 Sink 与 MSHR 同沿接受的前态。
    observation: 沿前保存源与目录握手、候选和提示；沿后保存 s2 valid 与载荷。
    comparison: 检查阻塞时不发生递补或假接受，旧项释放沿仍禁止 Sink，双入口同沿时只提交 Sink 并登记新 MSHR。
  - id: CK-FEEDBACK-UNUSED
    requirement: P-SINK
    stimulus: 固定合法事务历史，分别独立扰动未接线的 `io_fromMSHRCtl_blockG_s1`、`io_fromGrantBuffer_blockSinkReqEntrance_blockG_s1`、16 组 `io_msInfo_*` 字段以及已接线阻塞反馈。
    observation: 对源 ready、目录、通知、s2、提示、读索引和 status 做同前态差分。
    comparison: OBS-08 中未读输入变化不得改变叶级观察；已用反馈变化必须出现预期差异。该结论只限当前叶级闭包，不证明父级不需要这些信号。
  - id: CK-MSHR
    requirement: P-MSHR
    stimulus: 构造空槽接受、普通旧项驻留、普通旧项推进、同沿释放换入、替换旧项成功推进及替换旧项等待，并加入相同和不同 mshrId 的 UID 对照。
    observation: 沿前采样 MSHR ready、旧槽输出、目录握手和 blockG；沿后采样 s2 UID、提示和新槽后续候选。
    comparison: 检查旧项不被覆盖、新项只在许可沿接受；普通旧项推进时仍先提交旧项并可同沿换入新项，旧项有效的释放沿禁止 Sink。替换候选存在的周期入口 ready 必须为零，替换成功或等待都不得同沿换入。
  - id: CK-MSHR-REPL
    requirement: P-MSHR
    stimulus: 捕获替换 MSHR 后切换目录 ready 与 MainPipe blockG，并加入非替换任务对照。
    observation: 沿前采样目录读 valid/ready、blockG、MSHR ready 与旧项；沿后采样 s2 valid/UID。
    comparison: 替换任务在等待条件成立时保持，替换候选周期入口 ready 均为零；条件释放后按同一 UID 提交，且成功替换沿后也须下一沿才可换入。非替换任务不依赖替换目录接受，普通推进沿允许新 MSHR 换入。
  - id: CK-STALL
    requirement: P-STALL
    stimulus: 构造相邻同 bank、异 bank、空拍；上一项分别取 Sink A opcode 5、Sink B/C opcode 5 和普通任务，当前候选覆盖非 MSHR channel[0] opcode 5 例外与两类 MSHR Hint 条件，并单变量切换提示满及双阻塞。
    observation: 沿前采样候选、上一沿来源/opcode、提示满和 status；沿后采样 s2 valid、载荷和读有效。
    comparison: 独立计算 prev_ds_fire 与同 bank 门控，核对 Sink A opcode 5 不建立历史而 Sink B/C opcode 5 会建立历史，当前例外候选不被 bank 阻止；按精确 MSHR/C Hint 条件核对提示满门控。双阻塞时保持原身份，解除后只推进一次。
  - id: CK-PIPE-CAPTURE
    requirement: P-STALL
    stimulus: 覆盖四类来源、连续推进、空拍和等待沿，并包含可区分全部字段的载荷。
    observation: 沿前记录源握手与候选；沿后记录 taskToPipe_s2 valid 及完整 98 字段。
    comparison: 沿后有效恰对应 s1_fire，有效载荷逐字段等于已接受源或旧 MSHR；无推进沿清 valid，不消费保留的无效载荷。
  - id: CK-DIR
    requirement: P-DIR
    stimulus: 构造普通 Sink、替换旧项和非替换旧项，单变量切换目录 ready、MainPipe blockG 与共享许可。
    observation: 沿前采样目录 valid/ready、源握手、候选、旧项 metaWen/s2_ready 和 status；沿后采样 s2 UID。
    comparison: 普通 Sink 的目录 valid 只在 ready=1 时与接受同沿出现，ready=0 不得先呈 valid；替换项在等待时可呈 valid，但仅在目录接受且未被 blockG 阻塞后推进；非替换项不依赖替换目录接受。
  - id: CK-DIR-FIELDS
    requirement: P-DIR
    stimulus: 覆盖 retry 与 way 0 至 7、opcode 2 与 dsWen、相同低三位不同高位的 opcode，以及 A 无效或非 A 胜出时改变实时 A 字段。
    observation: 沿前采样目录 11 个字段；沿后确认 s2 仍保留完整 4 位 opcode。
    comparison: 独立计算默认 0xFF 与清除单 way 的掩码，比较 tag、set、channel、reqSource、mshrId、prefetch、refill 和低三位 opcode；记录实时 A 字段直通风险，不据此确认消费者正确。
  - id: CK-ENTRANCE
    requirement: P-DIR
    stimulus: 构造旧 MSHR metaWen 在可推进、替换目录等待和 s2_ready=0 三种状态，另构造 B/C 真实握手、无握手及共享门控。
    observation: 沿前采样入口通知 valid/set、旧项 metaWen/s2_ready、源接受和目录握手；沿后采样 s2。
    comparison: 通知有效按旧 MSHR 的 mshr_valid&&s2_ready&&metaWen、C 真实握手或 B 真实握手核对；旧 MSHR 项不要求 s1_fire，因此替换等待时也可能为高。set 按旧 MSHR、C、B 优先，通知不得被计为目录完成、推进或重复消费。
  - id: CK-BUFFER
    requirement: P-BUFFER
    stimulus: 分别构造 Refill 两类分支、Release 三类分支、单属性否定、双读、无读、空拍和索引边界。
    observation: 沿后采样 s2 valid、Refill/Release 读 valid/id 以及相关任务字段。
    comparison: 由已接受任务载荷独立判断两路读资格；Refill 必须取 mshrId，Release 必须按 snpHitRelease 选择 snpHitReleaseIdx 或 mshrId。允许双读，无效任务禁止陈旧读，错索引或额外读应失败。
  - id: CK-HINT-EVENT
    requirement: P-BUFFER
    stimulus: 构造 C 接受、旧 MSHR 推进、普通同沿换入和无推进对照。
    observation: 沿前采样两路提示 valid 与完整载荷、源接受和旧项推进；沿后采样 s2 UID。
    comparison: C 提示对应 C 接受，MSHR 提示对应旧项推进；同沿换入时沿前仍报告旧项，不得漏报、多报或重复计账。
  - id: CK-STATUS
    requirement: P-BUFFER
    stimulus: 用地址和来源可区分的 C、B、独立 A、MSHR 任务制造候选、bank/提示等待和 s2 提交差异。
    observation: 沿前采样 status 四路地址、vec[0] 与 TX[0]；沿后采样 vec[1] 与 TX[1]。
    comparison: 从独立输入和旧槽历史比较 C/B/A/MSHR 地址顺序及各相位 valid/channel/txChannel/mshrTask；vec_0 在等待时仍可为高，只有 s1_fire 后的 vec_1 才能记 s2 提交。
  - id: CK-RESET
    requirement: P-RESET
    stimulus: 在四类本地前态异步断言复位，并在复位内构造 MSHR valid/ready 双高，释放后继续送入新身份。
    observation: 复位稳定后采样 s2 valid、提示、两路读、Sink ready、MSHR ready 与开放状态；释放后采样旧身份与新事务。
    comparison: 复位优先于捕获并清除本地有效状态、prev_ds_fire 与载荷；复位内 MSHR 双高不计接受，旧 UID 不得在后续有效输出或读中重现。prev_ds_bank 不作为独立复位值比较，只核对 prev_ds_fire=0 使银行历史失效。
  - id: CK-RESET-OPEN
    requirement: P-RESET
    stimulus: 控制复位释放，分别保持合格 Sink 和提前 MSHR 输入，并重复复位周期。
    observation: 按非复位上升沿计数，记录 Sink/MSHR 握手、目录读和 s2 UID。
    comparison: 第 1023 沿后仍关闭，第 1024 沿前不得接受 Sink、沿后开放，第 1025 沿可接受；MSHR 可按其它许可提前接受。父级初始化和隔离保持 OPEN。
  - id: CK-PARENT-BOUNDARY
    requirement: OPEN-PARENT-01
    stimulus: 取得同基线 producer/consumer 合同和父级真实捕获历史后，构造准入、相邻 bank 与响应退役正反对照。
    observation: 将源接受、叶级 s2、父级 s3、DataStorage 实际请求和最终消费逐 UID 对齐。
    comparison: 按独立合同核对字段、反馈、持有和取消；缺合同或父级观察时保持 OPEN。
  - id: CK-DIR-CONSUMER
    requirement: OPEN-DIR-01
    stimulus: 取得同基线目录合同、初始化、合法替换重试及维护轨迹后，构造合法与错误目录消费对照。
    observation: 采样目录查询接受、响应、CMO 消费、重试回送和结果。
    comparison: 逐 UID 核对请求与响应、实际 way 和在途终态；缺独立资料时保持 OPEN。
  - id: CK-HINT-CONSUMER
    requirement: OPEN-BUF-01
    stimulus: 取得同基线 Hint/MainPipe 合同后，构造有效 s2 retry、无 retry、无效 s2 retry 以及不同提示来源的历史。
    observation: 采样真实 s1 暂存占用、主 Hint 队列占用、retry 身份、仲裁、s3 提示和最终消费。
    comparison: 核对满反馈来源、有效 retry 弹出、无 retry 正常呈递及终态；缺父级轨迹时保持 OPEN。
  - id: CK-BUF-CONSUMER
    requirement: OPEN-BUF-01
    stimulus: 取得同基线 Buffer 分配、释放和读数据轨迹后，配对正确与错误索引及无响应对照。
    observation: 采样实际分配、读使能、返回数据、消费和资源释放。
    comparison: 按独立容量与 ID 生命周期逐 UID 结清请求、数据、消费和释放；叶级索引不能单独关闭该检查点。
  - id: CK-RESET-CONSUMER
    requirement: OPEN-RESET-01
    stimulus: 取得真实复位树、隔离合同和合法在途历史后，构造复位前后新旧任务对照。
    observation: 采样父级释放、目录初始化、跨系统响应、取消、重送和资源终态。
    comparison: 逐 UID 核旧请求取消、重送或完成及新请求首次可接受与退役；缺父级合同和轨迹时保持 OPEN。
```

## 规格复核记录

- 已逐项反查当前 RTL 中的候选选择、MSHR 捕获/推进、bank 与 Hint 门控、目录字段/入口通知、提示与 Buffer 读、status 分相和异步复位。六个行为族覆盖全部十条 requirements，每条要求至少关联一个 checkpoint，checkpoints 均指向已声明的 requirement。
- 复核中发现 P-STALL 对 `mergeA` 提示条件的括号关系存在歧义；RTL 要求旧 MSHR 候选先满足 `channel[0]`，再满足主 opcode 或 `mergeA` 子条件。已改写为同一合取关系，并保持 CK-STALL 的同一判定语义。
- 本阶段再次核对 Hint 主分支，RTL 集合为 `{1,4,5,8}`，`opcode=2` 不触发 `hint_s1QueueFull`；已将 P-STALL 中误含 `2` 的推断笔误与验证场景、覆盖定义对齐，未改变 RTL 或升级为 confirmed。
- 明确记录本轮无原始输入文档、逐行映射不适用及未创建 `line_map`；当前 derive 模式下没有可升级为 `confirmed` 的独立依据，跨层 producer/consumer、目录响应、Hint/Buffer 消费与系统复位范围继续为 `OPEN`。

## 本阶段边界

本规格只建立当前基线下的范围、责任边界、候选行为、风险和退出约定。后续阶段仍需建立验证矩阵、独立模型、检查器、覆盖定义和测试，并使用新结果目录执行受管构建与运行。以上 `inferred` 与 `open` 条目均未因文档完成而获得动态验证信用。
