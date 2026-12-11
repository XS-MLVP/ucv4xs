
# Queue4_PrefetchTrain 设计合同

## 当前接入（2026-12-09）

`l2/queue` 使用 `public-292ba8ef6 / DefaultConfig`，模块 ID
`M-9e6e1d19fbc2`，生成 top `Queue4_PrefetchTrain`。UCAgent task88 的
完整设计正文、六职责实现和测试节点已合入唯一的 schema2 DUT 目录
`testbenches/queue/`。任务终态、签名结果、覆盖数据、来源散列和迁移映射见
[来源与验收索引](../../../manifest/queue-ucagent-v2.json)。

以下“UCAgent 接受正文”保留任务执行时的路径、阶段状态和证据边界；其中
`inputs/`、`ut_project/`、`tests/` 及“Unrun”只描述对应历史阶段，不是当前
仓库接入状态。当前代码和测试分别位于 `testbenches/queue/` 及其 `tests/`。
叶级测试通过不替代生产者合法输入、父级流控、复位窗口、物理 RAM 副作用或
系统签核合同；最终语义结论保持 `INCOMPLETE`。

### 当前版本补充依据

- XiangShan `292ba8ef6aa8095595a480d08030cbfbd1947259` 锁定 Chisel 7.13.0。
  Chisel `Queue` 的 `entries=4`，且本实例 `flow=false`、`pipe=false`，支持四槽、
  空时不直通和按接受顺序保存的叶级预期。
- XSCache `a041f0750e8aa2a831298977e3fac3fbdde7c93b` 的 `Prefetcher.scala`
  定位 `vbop_train_buf` 与 `pbop_train_buf` 两个实例。父级在入口不就绪时记录
  丢弃而不保持重试；出口分别交给 VBOP/PBOP 训练流水线。
- 五个持久字段的叶级逐位保真已由签名回归检查。业务编码、两实例可达组合、
  下游最终语义、父级复位保护窗和 RAM 物理义务仍按 `Q-OPEN-*` 保留。

## UCAgent 接受正文

当前规格记录已验收的输入和验证范围，以及 DUT 功能、端口、行为分组、要求和计划检查点。场景实现与执行留待后续授权阶段。当前构建、冒烟、功能回归、覆盖及属性验证状态均为 Unrun。

## 当前 DUT 与工程入口

| 项目 | 已核对的绑定 |
| --- | --- |
| 工作项、模块 ID | `dut:l2/queue`，`M-9e6e1d19fbc2` |
| Toffee 工作区键、testbench、RTL top、Python 导出 | `queue`，`queue`，`Queue4_PrefetchTrain`，`QueueDut` |
| 本轮基线 | `public-292ba8ef6 / DefaultConfig`，XiangShan commit `292ba8ef6aa8095595a480d08030cbfbd1947259` |
| 编译闭包 | `inputs/rtl/Queue4_PrefetchTrain.sv` 为顶层，`inputs/rtl/ram_4x95.sv` 为其存储依赖。共 2 文件、239 物理行 |
| 构建配方 | `ucagent-ut.yaml` 登记上述顶层和显式 RAM filelist，`timing: false`，无外加宏、包含目录或参数覆盖 |
| Toffee 工程入口 | `ut_project/workspace.json` 为 schema2，`queue` 一对一绑定单一 testbench。根 `conftest.py` 为登记的 fixture 入口，`env/__init__.py` 为登记的环境入口，`pytest.ini` 的 `testpaths = tests` 指向 `ut_project/tests`，`toffee.toml` 从 `dut` 查找原生包。fixture、环境实现和原生包等待后续阶段 |
| 规格与结果 | `ut_project/docs/spec/design/queue.md`、`ut_project/docs/spec/verification/queue.md`，`ut_project/results/`，问题归入 `ut_project/docs/bugs/` |

工程身份来自派工、基线和根映射。根 `workspace.json` 登记了样本 `XSTop.core_with_l2.l2top.inner_l2cache.prefetcher.vbop_train_buf`、直接父级 `Prefetcher` 的 `vbop_train_buf` 与 `pbop_train_buf`，以及锁定依赖中的 `src/main/scala/chisel3/util/Queue.scala`。这些记录给出当前集成复核的定位点。历史设计草稿中的 `public-e716c7658 / DefaultConfig / 单核 / CHI E.b / OpenLLC` 和旧 Excel 基点只用于追溯背景。根映射的仓库测试路径与历史 smoke 节点也只作接入参考，本轮使用当前登记的 `ut_project/tests`。当前父级连接、两处实例的实际生产与消费语义以及参数变体的适用性仍需当前基线证据。来源见 [派工](../../../manifest/queue-ucagent-v2.json)、[基线](../../../manifest/queue-ucagent-v2.json)、[根工作区映射](../../../manifest/queue-ucagent-v2.json)、[生成与导出映射](../../../manifest/queue-ucagent-v2.json)、[历史设计草稿](../../../manifest/queue-ucagent-v2.json)、[历史验证草稿](../../../manifest/queue-ucagent-v2.json)与[仓库入口背景](../../../manifest/queue-ucagent-v2.json)。

## 资料盘点与依据

`UTProject(inspect)` 和 `UTProject(scaffold)` 的 provided 输入、两份登记资料、两份 RTL 指纹和生成工程入口已与盘点回执对照。RTL2Spec 验收回执中的签名字段与 Master 提供的来源记录一致，九个工件 SHA-256 与接受副本逐一匹配，两份实际编译 RTL SHA-256 均与来源记录及盘点匹配。五份背景副本也与 RTL2Spec manifest 的源指纹匹配。预处理 RTL 和 239 条源映射用于定位顶层与 RAM 原文，实际构建采用锁定的两份 RTL。依据见 [输入盘点](../../../manifest/queue-ucagent-v2.json)、[来源记录](../../../manifest/queue-ucagent-v2.json)、[RTL2Spec 验收回执](../../../manifest/queue-ucagent-v2.json)与[源清单](../../../manifest/queue-ucagent-v2.json)。

RTL2Spec 的 `Generic` 是文档工具标签。最终回执验收文档结构、源证据和复核记录，`semantic_proof`、`simulation` 和 `formal` 均为 `Unrun`。设计资料、质量报告、端口导出和语义复核提供身份、静态观察及候选行为。仅由实现推断的行为保留为 `inferred`，缺少独立定义的义务保留为 `open`。关键正确性预期需追溯至启动时已提供且内容未变的独立来源方可标为 `confirmed`。资料见 [RTL2Spec 设计文档](../../../manifest/queue-ucagent-v2.json)、[质量复核](../../../manifest/queue-ucagent-v2.json)与[语义复核](../../../manifest/queue-ucagent-v2.json)。

## 责任边界、参数和观察面

| 层次 | 责任与当前证据 | 待确认或承接 |
| --- | --- | --- |
| 当前叶级 `Queue4_PrefetchTrain` | 两文件闭包支持对本地训练记录的存取、队首有效、出队与复位隔离做静态分析。固定四槽，每槽 95 位，读写地址各两位，最多每沿写入一项并消费一项。RAM 上升沿写、组合读。 | 顶层无可覆盖参数、运行时配置，也无独立响应、错误、flush 或 replay 通道。叶级结论的适用对象为本闭包。 |
| 当前父级与训练数据交接 | 根映射为当前基线登记 `XSCache/src/main/scala/coupledL2/prefetch/Prefetcher.scala`，样本为 `XSTop.core_with_l2.l2top.inner_l2cache.prefetcher.vbop_train_buf`。直接父级登记 `Prefetcher` 的 `vbop_train_buf`（1399 行）和 `pbop_train_buf`（1430 行）。队列类型声明登记为锁定依赖 `src/main/scala/chisel3/util/Queue.scala`（60 行）。 | 这些是集成定位记录。当前接受输入未提供父级、生产者、消费者或依赖声明的源码。需按两实例分别定位谁写入口、谁读五字段、谁驱动出口就绪和复位，并核对字段赋值、接线与实例适用性，见 `Q-OPEN-PARENT`。 |
| 历史背景 | 历史设计草稿的父级样本属于 `public-e716c7658`，接口和合法域留有待办。历史验证草稿将跨接口协作交给父级，派工记录说明当前状态为骨架。 | 训练产生与选择、编码、满时抑制或重试、下游训练算法和复位协调由相应系统层提供现行约束。历史绑定、旧 Excel 和验收的 RTL 派生文档均无当前独立行为合同的地位。 |

来源见 [派工与验收要求](../../../manifest/queue-ucagent-v2.json)、[根工作区映射](../../../manifest/queue-ucagent-v2.json)、[历史设计草稿](../../../manifest/queue-ucagent-v2.json)、[历史验证草稿](../../../manifest/queue-ucagent-v2.json)和[已验收质量复核的范围](../../../manifest/queue-ucagent-v2.json)。

### 顶层端口与字段可见性

原始顶层声明与端口 CSV 逐项一致。**20 个输入**由时钟、复位、入口有效、16 个入口载荷字段和出口就绪组成。**6 个输出**由出口有效和五个载荷字段组成。表中方向均相对于 DUT，位宽为当前闭包的物理宽度。

| 端口 | 方向 | 位宽 | 当前闭包的作用 |
| --- | --- | ---: | --- |
| `clock` | 输入 | 1 | 事务在上升沿提交，RAM 在上升沿写入 |
| `reset` | 输入 | 1 | 高有效，置高异步清逻辑状态 |
| `io_enq_valid` | 输入 | 1 | 沿前为高表示本沿提出一项 |
| `io_enq_bits_tag` | 输入 | 32（`[31:0]`） | 被接受项写入存储字 `[94:63]` |
| `io_enq_bits_set` | 输入 | 10（`[9:0]`） | 被接受项写入存储字 `[62:53]` |
| `io_enq_bits_needT` | 输入 | 1 | 被接受项写入存储字 `[52]` |
| `io_enq_bits_source` | 输入 | 8（`[7:0]`） | 被接受项写入存储字 `[51:44]` |
| `io_enq_bits_vaddr` | 输入 | 44（`[43:0]`） | 被接受项写入存储字 `[43:0]` |
| `io_enq_bits_hit` | 输入 | 1 | 仅入口声明，见 `Q-FIELDS-ISOLATION` 与 `Q-OPEN-FIELDS` |
| `io_enq_bits_prefetched` | 输入 | 1 | 仅入口声明，见 `Q-FIELDS-ISOLATION` 与 `Q-OPEN-FIELDS` |
| `io_enq_bits_pfsource` | 输入 | 4（`[3:0]`） | 仅入口声明，见 `Q-FIELDS-ISOLATION` 与 `Q-OPEN-FIELDS` |
| `io_enq_bits_reqsource` | 输入 | 5（`[4:0]`） | 仅入口声明，见 `Q-FIELDS-ISOLATION` 与 `Q-OPEN-FIELDS` |
| `io_enq_bits_evict_tag` | 输入 | 32（`[31:0]`） | 仅入口声明，见 `Q-FIELDS-ISOLATION` 与 `Q-OPEN-FIELDS` |
| `io_enq_bits_evict_set` | 输入 | 10（`[9:0]`） | 仅入口声明，见 `Q-FIELDS-ISOLATION` 与 `Q-OPEN-FIELDS` |
| `io_enq_bits_cdp_vpn_train_valid` | 输入 | 1 | 仅入口声明，见 `Q-FIELDS-ISOLATION` 与 `Q-OPEN-FIELDS` |
| `io_enq_bits_cdp_filter_train_hit` | 输入 | 1 | 仅入口声明，见 `Q-FIELDS-ISOLATION` 与 `Q-OPEN-FIELDS` |
| `io_enq_bits_cdp_filter_train_evict` | 输入 | 1 | 仅入口声明，见 `Q-FIELDS-ISOLATION` 与 `Q-OPEN-FIELDS` |
| `io_enq_bits_is_cdp_train` | 输入 | 1 | 仅入口声明，见 `Q-FIELDS-ISOLATION` 与 `Q-OPEN-FIELDS` |
| `io_enq_bits_is_other_train` | 输入 | 1 | 仅入口声明，见 `Q-FIELDS-ISOLATION` 与 `Q-OPEN-FIELDS` |
| `io_deq_ready` | 输入 | 1 | 消费者给定，参与本沿出口消费判定 |
| `io_deq_valid` | 输出 | 1 | 由逻辑非空组合产生，有效时出口载荷有意义 |
| `io_deq_bits_tag` | 输出 | 32（`[31:0]`） | 从队首存储字 `[94:63]` 返回，有效时逐位比较 |
| `io_deq_bits_set` | 输出 | 10（`[9:0]`） | 从队首存储字 `[62:53]` 返回，有效时逐位比较 |
| `io_deq_bits_needT` | 输出 | 1 | 从队首存储字 `[52]` 返回，有效时逐位比较 |
| `io_deq_bits_source` | 输出 | 8（`[7:0]`） | 从队首存储字 `[51:44]` 返回，有效时逐位比较 |
| `io_deq_bits_vaddr` | 输出 | 44（`[43:0]`） | 从队首存储字 `[43:0]` 返回，有效时逐位比较 |

16 个入口载荷字段中，五个进入 RAM 的 95 位字，按相同边界从有效队首还原。剩余 11 个在顶层仅声明，无逻辑引用，未连接到 RAM 写数据或队列控制，亦无对应出口。在相同控制历史和五字段输入下，仅改变其中一个字段可以对照公开的有效、握手和有效载荷轨迹。这个对照只观察该字段对叶级轨迹的影响。字段业务编码、位宽需求、保留或裁剪是否符合两处下游合同，以及任意位型的生产可达性仍为 `OPEN-001`。

端口、存储及预处理定位见 [顶层声明](../../../manifest/queue-ucagent-v2.json)、[端口 CSV](../../../manifest/queue-ucagent-v2.json)、[顶层连接与切片](../../../manifest/queue-ucagent-v2.json)、[RAM 实现](../../../manifest/queue-ucagent-v2.json)和[源映射](../../../manifest/queue-ucagent-v2.json)。

### 周期前态、沿上动作与沿后观察

普通事务采样以有效复位或已知排空历史为起点。UT 选择已知且在观察窗口内稳定的控制和有效入口载荷，复位与时钟沿错开。以下是当前闭包的候选规则。系统允许的字段组合、持续 valid 或满时提议，以及 setup/hold 和复位释放等窗口仍由 `OPEN-001` 确认。

1. **沿前快照。** 在 `clock` 上升沿之前稳定采样同一拍的 `reset`、`io_enq_valid`、有效入口载荷、`io_deq_ready`、`io_deq_valid` 和有效出口载荷。用此前的提议、就绪、复位及候选队列规则维护参考历史。令 `n` 为本沿动作前的模型占用，`v` 为入口有效，`r` 为出口就绪。
2. **沿上对账。** 公开入口 `io_enq_valid` 只表示提议。顶层没有入口 ready、接受、拒绝或占用端口。接受、满拒绝及占用按历史和沿前状态预测，随后用被接受标记的有序出口、计数、被拒标记的缺席和最终排空对账。内部 `io_enq_ready`、指针与 RAM 写入可辅助诊断。正常运行中，只有沿前实测 `io_deq_valid && io_deq_ready` 同高的上升沿计一次出口消费，握手指向该沿的旧队首并释放一槽。比较预期的有效和载荷，保留实际握手事件用于对账。
3. **沿后观察。** 等状态和组合输出稳定后观察下一队首或无效。沿后出现的有效项最早由下一上升沿消费。有效且未就绪期间，比较各稳定观察点的队首有效和全部五字段，消费计数保持不变。出口无效时仍核对有效状态和无消费，载荷不比较，也无清零、持稳或具体位型约定。

| 沿前模型占用 `n` | 预测入口接受 | 预期沿前出口有效 | 预期沿上消费 | 沿后队列与端口结果 |
| --- | --- | --- | --- | --- |
| 0 | `v` | 0 | 0 | 无提议时保持空。有效提议于本沿入队，稳定后才可见，故无空旁路。 |
| 1–3 | `v` | 1 | `r` | 可分别入队或出队。两者同拍时消费旧首，新项入尾，占用不变。原有一项时新项随后成为队首。 |
| 4 | 0 | 1 | `r` | 满时提议在本沿拒绝，两种就绪取值均适用。就绪时消费旧首，沿后从占用 3 开始，后续沿可接受新提议。拒绝项无自动重放。 |

上述普通边沿的预测占用按 `n + 接受数 - 消费数` 更新，两项计数均为 0 或 1。到达空、满或跨槽位回绕均通过公开出口轨迹间接对账。在无复位区间，已消费轨迹应为预测接受序列的有序前缀。在停送且持续就绪的有限排空窗口内，核对全部尚存项各消费一次，随后回到出口无效。下游最终就绪属于系统约束，本叶级范围内无固定等待时限。控制与数据证据见 [满空判定和上升沿更新](../../../manifest/queue-ucagent-v2.json)及[出口赋值](../../../manifest/queue-ucagent-v2.json)。

### 两沿间复位与重新开始

从可区分的非空历史开始，在两次时钟上升沿之间将 `reset` 由低置高，在异步逻辑和组合输出稳定后、下一时钟上升沿前检查 `io_deq_valid=0`。空、部分和满前态适用同一逻辑清空候选规则。复位优先于指针和满空状态的普通推进，未消费项从逻辑历史取消。复位持稳期间不计入口接受或出口消费。释放稳定后先看到空，随后用可区分的新标记核对首项提交沿无消费、沿后可见以及后续唯一消费，旧项与复位期提议均应不出现在新纪元的有效消费中。常规 UT 可在保护窗保持入口静默，复位持稳时的入口提议属于独立叶级边界刺激。

RAM 没有清零路径，且 `W0_en=do_enq` 没有显式复位门控。复位持稳使逻辑已空，此时若入口持续有效，时钟上升沿仍可写 RAM。公开出口的无效状态和新旧事务隔离只能说明逻辑效果。物理写入、单元清零或保留、无效载荷及复位与时钟重合时的采样行为均超出该公开判据。父级复位驱动、脉宽及释放窗口、跨模块清空和 RAM 是否有额外义务由 `Q-OPEN-RESET` 跟踪。证据见 [顶层异步清空分支](../../../manifest/queue-ucagent-v2.json)、[RAM 写使能连接](../../../manifest/queue-ucagent-v2.json)和[RAM 写与读](../../../manifest/queue-ucagent-v2.json)。

## 功能要求与来源追溯

稳定的 `Q-*` ID 在本文件正文和唯一设计合同中共用。静态条款的来源包含 RTL 与据其派生的已验收行为记录，依据为 `inferred`。覆盖阈值、绑定和端口形状属于已核对的范围事实。当前输入缺可确认业务行为的独立合同。带 `Q-OPEN-*` 的条款记录缺少的定义、责任和确认动作，均关联 `OPEN-001`。`OPEN-002` 继续跟踪验证实现和执行证据。

| 稳定 ID | 对应行为及候选要求 | 原始实现定位与依据状态 |
| --- | --- | --- |
| `Q-SAMPLE` | 事务产生、接受、完成和有效保护。公开提议及消费按相位记账，内部接纳由后果对账。 | [设计资料第 43–62 行](../../../manifest/queue-ucagent-v2.json)，[出口有效与载荷](../../../manifest/queue-ucagent-v2.json)，`inferred` |
| `Q-FIELDS`、`Q-FIELDS-ISOLATION` | [P-FIELDS](../../../manifest/queue-ucagent-v2.json) 追溯五字段逐位传输，以及 11 个仅入口字段对有效事务轨迹的隔离。 | [Queue 声明](../../../manifest/queue-ucagent-v2.json)、[Queue 拼接和拆分](../../../manifest/queue-ucagent-v2.json)、[RAM 存取](../../../manifest/queue-ucagent-v2.json)，`inferred` |
| `Q-EMPTY` | [P-EMPTY](../../../manifest/queue-ucagent-v2.json) 追溯空等待和无同沿空旁路。 | [Queue 满空及出口控制](../../../manifest/queue-ucagent-v2.json)、[出口有效](../../../manifest/queue-ucagent-v2.json)，`inferred` |
| `Q-FULL` | [P-FULL](../../../manifest/queue-ucagent-v2.json) 追溯按沿前满拒绝、同沿可消费旧首、后续沿复用槽位。 | [Queue 接受和消费使能](../../../manifest/queue-ucagent-v2.json)，`inferred` |
| `Q-MIDDLE` | [P-MIDDLE](../../../manifest/queue-ucagent-v2.json) 追溯占用 1–3 时旧首和新尾的同沿入出。 | [Queue 时序更新](../../../manifest/queue-ucagent-v2.json)、[RAM 地址及载荷](../../../manifest/queue-ucagent-v2.json)，`inferred` |
| `Q-STALL` | [P-STALL](../../../manifest/queue-ucagent-v2.json) 追溯有效等待保持及随后的首笔消费。 | [Queue 读位置控制](../../../manifest/queue-ucagent-v2.json)、[组合读](../../../manifest/queue-ucagent-v2.json)，`inferred` |
| `Q-FIFO` | [P-FIFO](../../../manifest/queue-ucagent-v2.json) 追溯同纪元的顺序与唯一消费，包括跨回绕及最终排空。 | [Queue 指针与状态](../../../manifest/queue-ucagent-v2.json)、[RAM 深度和存取](../../../manifest/queue-ucagent-v2.json)，`inferred` |
| `Q-RESET` | [P-RESET](../../../manifest/queue-ucagent-v2.json) 追溯异步逻辑清空、取消未消费项和新纪元隔离。 | [Queue 复位过程](../../../manifest/queue-ucagent-v2.json)、[RAM 实现](../../../manifest/queue-ucagent-v2.json)，`inferred` |
| `Q-OPEN-DOMAIN`、`Q-OPEN-FIELDS` | 合法位型、组合与历史、字段业务规则和下游观察精度。关联 `P-FIELDS` 并约束其余正常事务。 | [历史待确认条款](../../../manifest/queue-ucagent-v2.json)、[已验收复核的依据边界](../../../manifest/queue-ucagent-v2.json)，`open` |
| `Q-OPEN-FLOW`、`Q-OPEN-PARENT` | 当前父级生产、消费、就绪、连线与无入口反馈时的义务。关联 `P-FULL` 及两实例交接。 | [根工作区映射](../../../manifest/queue-ucagent-v2.json)、[已验收复核的依据边界](../../../manifest/queue-ucagent-v2.json)，`open` |
| `Q-OPEN-RESET` | 父级复位义务、保护窗、取消与物理存储边界。关联 `P-RESET`。 | [已验收复核的依据边界](../../../manifest/queue-ucagent-v2.json)，`open` |

## 主要风险与后续验证

| 候选行为 | 风险与计划观察 |
| --- | --- |
| `P-FIELDS` | 字段截断、串位或其它入口字段干扰。计划比较有效五字段，保持控制历史只改变一个额外字段做成对对照，区分已确认合法激励和端口压力。 |
| `P-EMPTY`、`P-FULL` | 空时首项提前消费、满时覆盖旧项或同拍误接收。计划区分空的提交沿与首次消费沿，以及满且不就绪、满且就绪和随后槽位复用，通过不同标记和完整排空找出误进队项。 |
| `P-MIDDLE`、`P-STALL`、`P-FIFO` | 中间占用同拍误消费新项、背压改变有效队首、回绕重复或丢失。计划核对占用 1–3 的旧首/新尾、等待长短与是否填满的交叉，以及带唯一标记的跨槽复用和有界排空。 |
| `P-RESET` | 采样相位把异步行为误判为同步，复位后旧项或复位期提议进入新纪元。计划检查空、部分和满三类前态，隔离常规静默和持稳入口提议对照，核对下一时钟前无效及新项的唯一消费。 |

后续先用登记配方构建真实 DUT、核对导出和端口，再通过根 fixture 执行独立冒烟。保持六项职责和单一测试入口。`transactions` 表达提议、就绪、复位、载荷和验证身份。`env` 提供事务 agent API，复用 Toffee 组件，由 driver 独占物理驱动和时序，monitor 在约定相位取完整快照。`model` 以经确认的合同和输入历史独立推导期望，不读取 DUT 内部状态或输出作为答案。`checker` 比较握手及字段，逐身份核对等待、交付、拒绝、取消和有界收口。`coverage` 根据实际观察与比较状态采样。`tests` 通过事务 API 描述场景，物理端口映射留在环境内。正对照与单错负对照沿同一采样、比较及结束路径验证设施，随后执行定向与完整真实 DUT 回归。执行证据绑定实际构建、选择、种子、精确 nodeid，适用时引用失败波形窗口。

## 覆盖、退出与开放项

原生覆盖阈值为 line **99%**、branch **99%**、toggle **90%**。功能覆盖对每个正权重覆盖组、点和交叉分别应用默认 **100%** 目标，仅明确的验证合同例外适用。覆盖与真实检查分别记账，保证必验场景和缺口审阅范围。缺口须定位到要求、场景、观察或有依据的不适用，覆盖记录与所引用执行结果须能追溯至同一有效全量回执。依据见 [覆盖政策](../../../manifest/queue-ucagent-v2.json)及[运行配置](../../../manifest/queue-ucagent-v2.json)。

工作流交付以所选阶段 Checker 验收和可追溯的验证报告为准，允许交付如实披露未完成范围或真实设计失败的报告。最终逐项报告实际执行状态、失败处置、覆盖缺口、独立规范 OPEN 及其影响，保留真实 `FAIL`、`ERROR`、`UNCERTAIN`、`XFAIL`、`XPASS`、`SKIP` 及未运行范围。硬件签核需要当前绑定的真实构建、冒烟和功能执行证据，适用独立判据下的实际比较与事务完成义务已闭合，必验项满足覆盖目标，并有足够证据处理影响该范围的失败和 OPEN。真实失败或必验范围未证明时，以适用的 FAIL 或 INCOMPLETE 报告硬件结论。

| 开放项 | 当前缺口及影响 | 关闭条件与承接 |
| --- | --- | --- |
| `OPEN-001` | 当前基线缺经评审的独立接口与行为合同。父级连接、无公开入口接受信号时的合法提议与满边界规则、字段含义和合法编码/组合、复位源与释放和采样窗口均待确认。影响激励合法性、预期正确性及集成签核。 | 设计与验证负责人核对当前基线的生产者、消费者、父级连线与复位，提供并签署可引用的独立事务合同。按工作流接入不可变来源并重启复核，补齐适用的场景和判据。 |
| `OPEN-002` | 当前盘点和文档验收已有证据，独立模型、checker、事务环境及本轮 DUT 执行、覆盖和适用属性仍待接通。影响真实功能与覆盖签核。 | 验证负责人实现并评审环境、模型、checker、场景与正反对照，保存当前绑定的真实构建、冒烟、完整回归、功能和原生覆盖、缺口审阅与适用属性的编译和执行工件。完成结果对账和失败归因，逐项核对充分证据及 `OPEN-001` 对正确性结论的限制。 |

## 行为族与责任归属

先按原始资料的事务阶段、冲突结果和恢复义务归类，再由公开端口、队列状态变化和 RAM 副作用反查。下表可从来源定位责任与要求。结构化分组中的 `requirements` 提供反向索引。同一信号跨行为族时按其实际作用关联，例如 `ready` 同时参与同拍竞争、等待保持及出口消费。

| 行为族 | 来源条款 | 叶级归属与父级承接 |
| --- | --- | --- |
| `G-SAMPLE` 提议、有效与消费记账 | 设计资料第 43–62、218、228–236、284–289 行 | 记录公开提议、有效与消费；有效保护和相位用于区分队首与完成。生产者与消费者提供独立采样和合法域定义。 |
| `G-FIELDS` 五字段存取与附加字段隔离 | `P-FIELDS` 第 102–116 行，I/O 表第 349–364、367–371 行 | 保存并呈现五个字段，观察 11 个额外字段对公开轨迹的影响。业务编码、裁剪和消费者所需精度由两实例的上下游确认。 |
| `G-EMPTY` 空等待与首项 | `P-EMPTY` 第 118–132 行 | 叶级区分无提议等待、首项出现和首次消费。 |
| `G-FULL` 满时拒绝与释放 | `P-FULL` 第 134–148 行 | 叶级处理沿前满和旧首消费；生产者承接满时许可及重试或丢弃。 |
| `G-MIDDLE` 中间占用的同拍入出 | `P-MIDDLE` 第 150–164 行 | 叶级在 1–3 项时维持旧首和新尾的顺序。 |
| `G-STALL` 背压保持与恢复 | `P-STALL` 第 166–180 行 | 叶级保持有效队首并在就绪恢复时先交付该项；消费者承接系统等待条件。 |
| `G-FIFO` 有序消费与回绕 | `P-FIFO` 第 182–196 行 | 叶级对同纪元的记录顺序、唯一消费及可控排空负责。槽位复用由出口历史间接核对。 |
| `G-RESET` 异步逻辑取消与新纪元 | `P-RESET` 第 198–212 行 | 叶级观察逻辑取消和恢复；复位源与接口负责人确认释放窗、跨层取消及物理存储义务。 |
| `G-PARENT` 两实例的事务交接 | 设计资料第 10–19、43–60、329、414 行，质量复核第 38–41 行 | 根映射定位两实例。生产许可、字段消费、就绪、复位和实例适用性由当前父级及上下游证据确认。 |

反查保留以下范围。顶层无独立响应、错误、flush、replay 或占用端口，消费以公开出口握手为准，归 `G-SAMPLE`。空时无效载荷和复位期间 RAM 写入的可能性归 `G-SAMPLE` 和 `G-RESET` 的观察边界。来源中的覆盖、属性和工具复核记录是证据义务，归对应行为及 `OPEN-002`；当前范围内无未分配的事务族，当前父级源码和合同缺口仍由 `OPEN-001` 承接。来源见 [设计资料](../../../manifest/queue-ucagent-v2.json)、[质量复核](../../../manifest/queue-ucagent-v2.json)及[根工作区映射](../../../manifest/queue-ucagent-v2.json)。

```yaml
kind: design
dut: queue
behavior_groups:
  - id: G-SAMPLE
    behavior: 提议、出口有效与消费事件按稳定采样相位记账
    source: "inputs/rtl2spec/Queue4_PrefetchTrain_design_document_zh.md#L43-L62"
    responsibility: 候选叶级事件语义；两端接口与验证负责人确认系统采样、合法域及监视保护
    requirements: [Q-SAMPLE, Q-OPEN-DOMAIN]
  - id: G-FIELDS
    behavior: 保存五字段并隔离十一项仅入口字段
    source: "inputs/rtl2spec/Queue4_PrefetchTrain_design_document_zh.md#P-FIELDS"
    responsibility: 叶级候选五字段位保真及公开轨迹对照；两处上下游确认字段解释和裁剪
    requirements: [Q-FIELDS, Q-FIELDS-ISOLATION, Q-OPEN-FIELDS]
  - id: G-EMPTY
    behavior: 空时等待且首项沿后可见
    source: "inputs/rtl2spec/Queue4_PrefetchTrain_design_document_zh.md#P-EMPTY"
    responsibility: 叶级空边界、首项展示及最早消费相位
    requirements: [Q-EMPTY]
  - id: G-FULL
    behavior: 依据沿前满拒绝且释放后可复用
    source: "inputs/rtl2spec/Queue4_PrefetchTrain_design_document_zh.md#P-FULL"
    responsibility: 叶级满边界与旧首消费；父级生产者确认满时许可及拒绝处置
    requirements: [Q-FULL, Q-OPEN-FLOW]
  - id: G-MIDDLE
    behavior: 中间占用同拍消费旧首并接受新尾
    source: "inputs/rtl2spec/Queue4_PrefetchTrain_design_document_zh.md#P-MIDDLE"
    responsibility: 叶级中间占用的同拍竞争与后续相对顺序
    requirements: [Q-MIDDLE]
  - id: G-STALL
    behavior: 背压时保持有效队首且恢复先消费该项
    source: "inputs/rtl2spec/Queue4_PrefetchTrain_design_document_zh.md#P-STALL"
    responsibility: 叶级保持和恢复；消费者定义系统级等待条件
    requirements: [Q-STALL]
  - id: G-FIFO
    behavior: 同纪元按接受顺序唯一消费且跨回绕可排空
    source: "inputs/rtl2spec/Queue4_PrefetchTrain_design_document_zh.md#P-FIFO"
    responsibility: 叶级顺序与公开排空对账；内部地址只用于定位
    requirements: [Q-FIFO]
  - id: G-RESET
    behavior: 两沿间异步逻辑清空并隔离新旧事务纪元
    source: "inputs/rtl2spec/Queue4_PrefetchTrain_design_document_zh.md#P-RESET"
    responsibility: 叶级逻辑取消、隔离和恢复；复位与接口负责人确认系统窗口及物理存储义务
    requirements: [Q-RESET, Q-OPEN-RESET]
  - id: G-PARENT
    behavior: 两处 Prefetcher 实例的训练事务生产、消费与控制交接
    source: "workspace.json#L17-L39"
    responsibility: 当前父级与两端接口负责人；叶级仅提供可观测的交接证据
    requirements: [Q-OPEN-PARENT, Q-OPEN-DOMAIN, Q-OPEN-FIELDS, Q-OPEN-FLOW, Q-OPEN-RESET]
requirements:
  - id: Q-SAMPLE
    statement: "正常事务以同拍稳定的公开出口有效和就绪为消费条件；入口有效记录为提议，出口载荷比较由出口有效限定。"
    precondition: "已建立复位后的历史，普通采样窗口内控制与有效输入已知并保持稳定；复位观察单独采样。"
    observation: "沿前记录 reset、入口有效及对应载荷、出口有效和就绪；有效时比较五字段。无效时核对无消费。入口接纳、拒绝、内部占用和独立响应均无公开事件。"
    timing: "在上升沿按沿前快照记录一次实际消费；沿后稳定队首用于后续上升沿。"
    source: "inputs/rtl2spec/Queue4_PrefetchTrain_design_document_zh.md#L43-L62"
    basis: inferred
    next_action: "请接口负责人确认独立的采样、有效保护和事务交接合同。验证负责人随后用有效、无效、等待和消费的成对监视器对照及适用属性核对，执行证据归 OPEN-002。"
  - id: Q-FIELDS
    statement: "接受的训练记录到达有效队首时，tag、set、needT、source、vaddr 五字段逐位与该项提交时的值相同。"
    precondition: "正常运行，已建立队列历史，控制和五字段在采样窗口内稳定。用于逐项对账的有效载荷可区分。系统位型合法性见 Q-OPEN-FIELDS 与 Q-OPEN-DOMAIN。"
    observation: "匹配输入历史中该项的五字段与公开有效队首，记录真实握手。出口无效时仅核对有效状态和无消费。"
    timing: "在预测接受的上升沿绑定入口载荷。在队首有效的稳定观察点比较。仅在出口有效且就绪的上升沿结清该项。"
    source: "inputs/rtl2spec/Queue4_PrefetchTrain_design_document_zh.md#P-FIELDS"
    basis: inferred
    next_action: "由当前两处消费者及接口负责人确认字段保真、位宽、采样及有效限定。取得独立合同后复核。"
  - id: Q-FIELDS-ISOLATION
    statement: "当前闭包的其余 11 个入口字段仅声明。相同控制和五字段历史下，单独改变任一额外字段应保持相同的公开事务轨迹。"
    precondition: "两段历史具有同一初始化、控制和五字段，只改变一个额外字段。未经生产合法性确认的变化为端口压力。"
    observation: "对照出口有效、消费事件及有效五字段。额外字段没有对应出口，其值和业务用途只能由当前上下游资料确认。"
    timing: "沿前记录所变字段。按相同周期、沿上握手及沿后稳定相位对照。"
    source: "inputs/rtl2spec/Queue4_PrefetchTrain_design_document_zh.md#P-FIELDS"
    basis: inferred
    next_action: "取得两个父级实例的实际字段生产与消费路径及独立裁剪说明，核对 11 字段的合法取值与适用域。"
  - id: Q-EMPTY
    statement: "空队列出口无效并等待。空时提交一项可建立队首，同沿无消费。"
    precondition: "复位释放且稳定，或已知历史排空。沿前占用预测为 0，入口有效及出口就绪稳定。"
    observation: "公开沿前无效与无握手，沿后无提议时仍为空或有提议时看到新队首，后续核对首次有效消费。"
    timing: "接受沿发生写入并更新逻辑状态。新项沿后稳定可见，最早于下一上升沿且就绪时消费。"
    source: "inputs/rtl2spec/Queue4_PrefetchTrain_design_document_zh.md#P-EMPTY"
    basis: inferred
    next_action: "请接口负责人以独立合同确认空边界接受、无直通及首次有效消费相位。"
  - id: Q-FULL
    statement: "沿前满时，新提议不进入队列。出口就绪时可在同沿消费旧首并释放槽位，后续沿可接受新项。"
    precondition: "正常运行且由历史建立四个存活项，入口提出可区分的标记。分别观察就绪低与高。满时提议的系统合法性待 Q-OPEN-FLOW 确认。"
    observation: "直接核对有效旧队首及实际握手。以释放后新提议和有限排空的顺序、计数、被拒标记缺席及最终无效间接核对拒绝和槽位复用。"
    timing: "拒绝依据本沿前占用，就绪对消费同沿生效。释放在沿后反映为下次接受机会。先前提议无自动重放。"
    source: "inputs/rtl2spec/Queue4_PrefetchTrain_design_document_zh.md#P-FULL"
    basis: inferred
    next_action: "请接口负责人确认满且同拍出队时的接受策略和后续槽位可用时序，生产者处置由 Q-OPEN-FLOW 跟踪。"
  - id: Q-MIDDLE
    statement: "沿前占用 1–3 时可独立接受和消费。同拍入出时消费旧首，新项排在原有存活项之后，占用不变。"
    precondition: "正常运行，分别建立 1、2、3 项的可区分历史。沿前入口有效和出口就绪同高可触发并发。"
    observation: "本沿握手及五字段对应旧首。核对沿后新队首，排空核对余项和新尾的相对顺序与计数。"
    timing: "同一上升沿完成入尾和消费。沿前仅一项时，沿后稳定队首为新项，可从下一沿消费。"
    source: "inputs/rtl2spec/Queue4_PrefetchTrain_design_document_zh.md#P-MIDDLE"
    basis: inferred
    next_action: "取得当前独立的同拍入出及队首可见性合同，复核三个占用边界。"
  - id: Q-STALL
    statement: "复位隔离期外，有效队首在未就绪期间保持有效和五字段不变。恢复时首次消费仍交付该队首。"
    precondition: "由历史建立非空，出口就绪为低且无复位干预。等待期间可无提议，也可在容量允许时增加尾项直至满。"
    observation: "比较等待阶段各稳定快照的有效及五字段，确认未消费。恢复后核对首次握手的相同队首及后续接受项的顺序。"
    timing: "跨等待上升沿和稳定采样点持续比较。恢复就绪时在真实握手沿结清。等待期间无固定完成时限。"
    source: "inputs/rtl2spec/Queue4_PrefetchTrain_design_document_zh.md#P-STALL"
    basis: inferred
    next_action: "请消费者负责人确认有效载荷保持义务、采样窗口和任何系统层等待界限。"
  - id: Q-FIFO
    statement: "同一无复位区间的消费序列是预测接受序列的有序前缀。排空后，每个预测接受项恰好消费一次，跨四槽回绕保持顺序。"
    precondition: "按复位后的可区分历史建立记录，输入与就绪按正常窗口稳定。完整排空时停止提议并持续驱动就绪。"
    observation: "只以真实出口握手累计消费，逐身份比较有效五字段和顺序。排空后核对计数、缺席或额外项及出口无效。占用由历史间接对账。"
    timing: "以正常上升沿确定提议和消费先后。内部地址回绕用于定位。叶级安全性不依赖下游最终就绪。"
    source: "inputs/rtl2spec/Queue4_PrefetchTrain_design_document_zh.md#P-FIFO"
    basis: inferred
    next_action: "取得独立 FIFO 顺序、唯一性、完成条件和复位纪元合同后复核。"
  - id: Q-RESET
    statement: "高有效复位异步清空逻辑状态，取消未消费项并隔离复位期间的提议。释放后仅交付新纪元的接受项。"
    precondition: "从空、部分或满的已知历史进入复位，以非空前态观察异步效果。将复位置高和释放与时钟上升沿错开。持稳入口提议为边界刺激。"
    observation: "两沿间观察稳定的出口无效。释放后核对首项、已取消旧项和复位期标记的有效轨迹，检查新项唯一消费。该公开轨迹无 RAM 写入、清零或保留判据。"
    timing: "复位置高并稳定后、下一时钟上升沿前应无效。复位持稳期间不计事务。释放稳定后的首个空队列提交沿无消费，首项沿后可见且最早下一沿消费。"
    source: "inputs/rtl2spec/Queue4_PrefetchTrain_design_document_zh.md#P-RESET"
    basis: inferred
    next_action: "取得当前独立逻辑取消与恢复义务。父级复位窗口和物理 RAM 义务见 Q-OPEN-RESET。"
  - id: Q-OPEN-DOMAIN
    statement: "系统合法的训练提议、字段组合和控制历史尚未定义完整。"
    precondition: "当前仅有叶级可驱动物理位宽和 UT 采样前提。任意位型、满时提议和复位内提议的系统合法性仍待确认。"
    observation: "公开端口可记录原始提议以及出口结果。生产许可、组合约束和可达性需当前生产者证据。"
    timing: "普通沿前稳定、边界刺激及复位保护窗作为 UT 条件。系统采样窗、许可与稳定范围待确认。"
    source: "inputs/context/current_design_spec.md#L9"
    basis: open
    next_action: "由设计与验证负责人提供当前生产者编码、许可、互斥和可达历史的独立合同，接入不可变来源后重启复核。"
  - id: Q-OPEN-FIELDS
    statement: "五个可观察字段及其余 11 个入口字段的业务编码、宽度和消费者义务尚未获独立确认。"
    precondition: "分别按两处父级实例的生产类型、字段赋值及消费者合同判断。"
    observation: "五字段有逐位出口。11 字段可记录入口及其对公开有效轨迹的影响，业务消费证据需在相应父级观察。"
    timing: "字段何时提供、保持或被下游业务读取，由当前交接合同定义。"
    source: "inputs/rtl2spec/Queue4_PrefetchTrain_design_document_zh.md#P-FIELDS"
    basis: open
    next_action: "由两实例的生产者和消费者负责人核对语义、单位、合法编码和组合、所需精度及字段裁剪，提供现行独立依据后重启复核。"
  - id: Q-OPEN-FLOW
    statement: "无公开入口接受反馈时，父级如何限制提议及满时生产者保持、重试、丢弃或切换的义务尚未确定。"
    precondition: "在两实例的真实连接和生产许可下复核，包含已满且同拍出口就绪的边界。"
    observation: "叶级直接观察提议和出口握手，并以排空结果间接核对接纳。重试或丢弃由父级提议历史和交接证据判断。"
    timing: "跨沿提议的保持、再提议及拒绝处置时序待确认。"
    source: "inputs/rtl2spec/Queue4_PrefetchTrain_design_document_zh.md#P-FULL"
    basis: open
    next_action: "沿当前输入生产路径追到许可和满时流控，取得独立入口规则并明确拒绝项的承接方，接入后重启复核。"
  - id: Q-OPEN-PARENT
    statement: "两个 Prefetcher 实例的具体生产者、消费者、就绪驱动、连线和行为适用范围待当前源码及合同确认。"
    precondition: "按 public-292ba8ef6 / DefaultConfig 的 vbop_train_buf 和 pbop_train_buf 分别核对。"
    observation: "根映射提供层次定位。实际生产、消费、赋值以及就绪和复位驱动需当前父级或相关系统接口证据。"
    timing: "父级的组合传递、寄存阶段、跨实例及下游协作时序待查。"
    source: "workspace.json#L17"
    basis: open
    next_action: "请设计负责人提供锁定基线的 Prefetcher、两端生产与消费路径和 Queue 依赖声明，逐实例核对并提供评审通过的独立边界合同后重启复核。"
  - id: Q-OPEN-RESET
    statement: "父级复位驱动、时钟关系、释放、输入隔离、取消交接和任何物理存储义务尚未独立定义。"
    precondition: "区分叶级两沿间异步观察、复位持稳和释放历史，以及父级真实可达的复位序列。"
    observation: "叶级可直接观察有效和复位前后有效消费。物理存储副作用或共享复位承诺需相应内部证据或系统合同。"
    timing: "复位宽度、与时钟重合的采样、释放前后窗和重新启用时点待确认。"
    source: "inputs/rtl2spec/Queue4_PrefetchTrain_design_document_zh.md#P-RESET"
    basis: open
    next_action: "由复位与接口负责人提供当前父级复位协议及必需的取消、静默和 RAM 义务。接入不可变来源后重启复核。"
checkpoints:
  - id: C-SAMPLE
    requirement: Q-SAMPLE
    stimulus: "从复位或排空建立已知历史，分别取空且就绪、非空且未就绪、非空且就绪；保持有效入口载荷和控制跨采样窗稳定。"
    observation: "沿前同拍快照记录 reset、io_enq_valid、有效入口字段、io_deq_ready、io_deq_valid 和有效出口五字段；沿后另记稳定结果。"
    comparison: "沿前有效与参考历史比较；仅在实测有效且就绪的上升沿登记一次消费，核对是否如期发生且匹配旧首。沿后有效属于下一沿；无效载荷变化忽略，不能增加消费计数。"
  - id: C-FIELDS
    requirement: Q-FIELDS
    stimulus: "在预测有容量的正常前态提交可区分条目，分别翻转五个字段的低位和高位（needT 取 0 和 1），并覆盖五字段组合。未经生产合同确认的编码标为端口压力。"
    observation: "关联有效入口的五字段与沿前、沿后稳定有效队首的对应端口，并在实际握手记下同一快照。"
    comparison: "以该项输入的五个无符号位向量逐字段比较，保留字段名、宽度、周期、相位、期望值与实测值。有效队首可比较多次，握手只能结清一次；停送持续就绪后全部对账。"
  - id: C-ISOLATION
    requirement: Q-FIELDS-ISOLATION
    stimulus: "重复相同复位、控制和五字段历史，对端口表中全部 11 个额外字段逐个做单变量成对试验，中间不改变其它字段。未确认生产合法性的变化标为端口压力。"
    observation: "沿前核对实际输入差异恰为目标字段，按相同沿编号与相位比较有效、有效五字段、实际消费和最终空状态。"
    comparison: "两段公开轨迹相同且分别满足自身参考历史；缺少配对、未消费完或出域样本均单列。下游对额外字段的需求及合法裁剪由 C-FIELD-CONTRACT 处置。"
  - id: C-EMPTY
    requirement: Q-EMPTY
    stimulus: "复位释放稳定或排空后，保持出口就绪；分别给一个空闲沿和一个携带唯一标记的首项提议沿。"
    observation: "两沿的沿前有效、实际握手、提议沿后稳定首项和下一就绪上升沿；最后观察回空。"
    comparison: "空闲沿及首项提交沿均无握手；首项只从沿后可见，在下一就绪沿逐字段比较且唯一结清。额外就绪沿无消费。"
  - id: C-FULL
    requirement: Q-FULL
    stimulus: "就绪保持低时依序提交 A、B、C、D 建立满前态；仍未就绪时提议 X，下一拍仍满但就绪时提议 Y，释放后下一拍另提 Z，随后停送并保持就绪。七个标记互异。满时提议在独立流控合同确认前属于叶级端口压力。"
    observation: "沿前有效及旧首、实测就绪和握手，释放沿及新提议沿的编号，直至全段旧项和新项的公开消费轨迹及最终空状态。"
    comparison: "未就绪分支不消费且旧首保持；就绪分支同沿只消费旧首。以含释放沿在内的完整消费序列逐项核对 A、B、C、D、Z 各一次，X、Y 不出现在任何有效交付，结尾无效且无额外握手；同沿接纳、覆盖或隐式重放均会改变该序列。"
  - id: C-MIDDLE
    requirement: Q-MIDDLE
    stimulus: "从 1、2、3 个已知可区分存活项分别构造仅入、仅出和同拍入出；并发时提议不同的新项且出口就绪。"
    observation: "沿前有效五字段与实测握手；沿后稳定队首；后续排空中每次握手与最终空状态。"
    comparison: "并发时本沿恰消费旧首，余旧项在新项之前，沿后存活数维持原先 n；n=1 时新首最早下一就绪沿消费。仅入和仅出作对照，均按输入历史核对顺序及结清数。"
  - id: C-STALL
    requirement: Q-STALL
    stimulus: "建立非空且无复位的历史，等待 1 拍或至少 2 拍，各与无提议或入尾填至满组合成四组。单拍填满从三项起步，多拍填满可从两项起步，随后恢复就绪。"
    observation: "各等待沿前与沿后稳定的 io_deq_valid、五个出口字段和就绪；记录恢复时首次实测握手与后续排空。"
    comparison: "四组分别登记等待见证，等待期间每个观察点保持同一有效首项且实际消费为零；恢复时先比较、结清此项，尾项依接受顺序结清。收口只在明确停送且持续就绪后计时。"
  - id: C-FIFO
    requirement: Q-FIFO
    stimulus: "同一纪元从空起进行两轮填充与释放，采用八个互异五字段标记。允许插入等待，最终停送并持续就绪。"
    observation: "逐沿记录提议和实测握手的五字段，用入出历史标记第 4 笔和第 5 笔的跨轮交接；最后观察空状态和无额外握手。"
    comparison: "每次实测握手匹配参考历史的最早存活项，及时发现错序、重复、额外项；排空末要求八次预测接纳与八次匹配消费全部对账，并观察最终无效及无额外握手。回绕由跨槽复用的公开结果间接对账，八笔计划见证单独跟踪。"
  - id: C-RESET
    requirement: Q-RESET
    stimulus: "空、部分、满前态分别在两上升沿间置高 reset；非空历史带有未清项作异步对照。比较两组历史。一组在复位期间保持入口静默，另一组使独有提议标记在复位持稳时跨一个上升沿。两组在释放前均将入口置为无效。于两沿间释放并稳定后，先停送且保持就绪核对一个空闲沿，再提交新标记。"
    observation: "记录两沿间置高前后的稳定有效值、复位持稳期间的外部控制和无效状态，以及释放后的空闲就绪沿、首项提交沿前、沿后及首次握手。"
    comparison: "非空必须在下一上升沿之前由有效变无效；旧纪元在途项逐个登记取消，复位期提议不生成接纳义务。释放后空闲就绪沿无效无消费；新纪元首项提交沿无消费、沿后有效，下一就绪沿唯一消费。整个新纪元的有效观察中均没有旧项或复位期标记，并排空。此比较仅覆盖逻辑隔离。"
  - id: C-DOMAIN
    requirement: Q-OPEN-DOMAIN
    stimulus: "由当前生产者提供字段编码、许可、控制历史和采样窗，分别定位两实例的实际驱动。"
    observation: "对照原始入口字、驱动相位、生产许可和前态来源。"
    comparison: "逐项关联生产可达、端口压力和待确认项；缺独立合同的场景保留 OPEN，验证负责人随后在验证规格中处置刺激范围。"
  - id: C-FIELD-CONTRACT
    requirement: Q-OPEN-FIELDS
    stimulus: "由两实例的生产者和消费者提供当前字段类型、连接、赋值和独立业务合同。"
    observation: "逐字段追查两实例的生产位宽、截取或拼接、实际导出和消费位置；11 个额外字段仅可在入口直接观察。"
    comparison: "对账单位、编码、组合、消费者所需精度和裁剪依据；超出导出的义务由相应父级承接。得到独立合同前保留 OPEN。"
  - id: C-FLOW-CONTRACT
    requirement: Q-OPEN-FLOW
    stimulus: "由两实例当前生产路径建立满、满且同拍释放、随后的提议历史并提供独立流控定义。"
    observation: "定位生产许可、抑制或重复提议、可用反馈及下游接收，区分叶级可观察的消费与只能由历史预测的入口接纳。"
    comparison: "逐提议对照允许、保持、重试、丢弃、切换与最终承接方；未取得独立规则时只能保留 OPEN。"
  - id: C-PARENT
    requirement: Q-OPEN-PARENT
    stimulus: "取得锁定基线和配置下的当前父级与依赖证据，分别复核 vbop_train_buf 和 pbop_train_buf。"
    observation: "定位实例类型与参数、入口生产与字段赋值、出口消费与就绪、时钟和复位路径。"
    comparison: "逐实例对照源码、实际绑定与独立边界合同；只有定位记录时保留 OPEN，两个实例分别确认适用范围。"
  - id: C-RESET-CONTRACT
    requirement: Q-OPEN-RESET
    stimulus: "由复位与接口负责人提供两处父级的复位断言、释放、重合沿、输入隔离、取消及物理储存规则。"
    observation: "追查父级复位驱动和取消承接；如合同要求物理副作用，取得针对写使能或存储的独立观测路径。"
    comparison: "分别对账叶级逻辑隔离、父级取消交接和物理存储义务。释放窗、重合采样和 RAM 约束仍待依据，保留 OPEN。"
```

## 比较器、采样相位与收口

后续环境的监视器在同一稳定沿前窗口取全量快照，将该快照与将要发生的上升沿关联。沿后稳定快照、两沿间复位断言和释放观察各带独立相位标记。事务计账限普通上升沿。正常快照总是比较 `io_deq_valid`。未知有效值或实测与预期不一致立即报告；实测与预期均有效时比较 `io_deq_bits_tag[31:0]`、`io_deq_bits_set[9:0]`、`io_deq_bits_needT`、`io_deq_bits_source[7:0]`、`io_deq_bits_vaddr[43:0]`。输入侧同名字段在提议窗口绑定到条目标记。按端口表核对字段存在性和全宽，缺字段或位宽错误直接报告。无效窗口检查无消费。字段和方向以原始顶层与端口清单定位，语义适用性由 `Q-OPEN-FIELDS` 跟踪。[Queue 端口与存取](../../../manifest/queue-ucagent-v2.json) · [端口 CSV](../../../manifest/queue-ucagent-v2.json)

参考判据用按输入顺序排列的记录列表，逐项保存测试分配的 UID、纪元和五字段原始值。对当前候选规则，用沿前列表深度及输入提议、就绪与复位推导预测接受、预期有效和预期消费。在同沿入出时先以沿前首项构造期望，再更新参考列表。比较器将预期有效及预期消费分别与实测有效和实测握手比较，并用沿前期望的字段与有效快照比较。实测消费单独记账。入口预测由后续公开轨迹间接核对。判据的计算独立于 DUT 输出、指针、`maybe_full` 和 RAM 的实现。行为依据仍为候选条款，独立接口和业务语义由 `OPEN-001` 跟踪。完整五字段组合用来区分针对顺序、重复或缺失的标记。相同载荷可验证字段保真和计数，其公开值无法区分两个验证 UID 的先后。

每个预测接受项在纪元末须且仅须得到一次有效握手并比对通过，或由复位在途取消。每个满拒绝标记和复位期标记均记录为禁止交付项，且场景中不重用这些标记。保持窗口逐拍核对首项与零消费，出队等待长短由场景驱动。对停送且连续就绪的收口，让 `m` 为窗口开始时的参考存活数，比较接下来的 `m` 个正常上升沿的完整逐项交付，再在额外一个就绪沿检查出口无效且无额外握手。任何漏交、提前或额外交付、首次不匹配或未清 UID 均报告到对应相位。这个界限来自该叶级候选规则和受控就绪，系统等待上限待消费者确认。

设施正对照使用已知的有效等待与正常消费轨迹。负对照分别改变单字段最高位、消费相位、旧首顺序、漏一项、重复一项或复位后泄漏旧标记，要求由同一比较与收口路径检出。无效载荷变化是保持结果不变的对照。后续由验证负责人在验证规格中关联场景及残余，执行证据归 `OPEN-002`。本节记录计划中的快照和比较，当前状态为 Unrun。

## 功能规格复核

对照两份盘点原文的 440 个非空行、当前 Queue 和 RAM 源码、导出端口以及九个行为族，逐项核对 14 个要求的前提、结果、相位、禁止副作用和对应检查点。分组保留已验收的归属。九条为 `inferred`，五条为 `open`。逐行索引对一行多义务保留代表关系和补充关联。[来源逐行映射](../../../manifest/queue-ucagent-v2.json) · [输入盘点](../../../manifest/queue-ucagent-v2.json)

| 原始义务 | 复核与检查方案 |
| --- | --- |
| 事务及观察相位，设计资料 L43–62、L72–80、L218、L228–236 | `C-SAMPLE` 区分提议、预测接纳、实测消费和沿后新首。沿前的有效与就绪共同定义本沿消费。实际出口有效异常独立报告。无效载荷和复位窗口各有有效保护；顶层无独立完成和异常通道。 |
| 五字段与额外字段，设计资料 L102–114、L259、L349–371、L470–478 | `C-FIELDS` 逐位比较全部五字段；`C-ISOLATION` 独立对照 11 个额外字段。`C-DOMAIN` 与 `C-FIELD-CONTRACT` 承接合法编码、组合、消费精度和裁剪。 |
| 空、满及中间占用，设计资料 L118–164、L260–262、L484–520 | `C-EMPTY` 比较无旁路和最早消费；`C-FULL` 先未就绪拒绝 X，再在同拍出队时拒绝 Y，追到下一沿 Z 的有序结清；`C-MIDDLE` 对 1、2、3 占用验证旧首、剩余项和新尾。生产者对满时提议的处置另归 `C-FLOW-CONTRACT`。 |
| 等待、恢复及回绕，设计资料 L166–194、L263–266、L526–548 | `C-STALL` 对四组交叉分别观察有效队首、无消费以及恢复首项和尾项排空；`C-FIFO` 借八笔互异记录核对两轮复用、顺序、唯一性和最终空。等待分箱取样与后续完成的处置各自保留。 |
| 异步复位及恢复，设计资料 L198–210、L265、L286–289、L554–562 | `C-RESET` 核对两沿间由有效转无效、旧项取消、持稳提议隔离、释放后空闲沿和新项唯一消费。物理 RAM 与父级时钟重合、释放窗和取消交接由 `C-RESET-CONTRACT` 承接。 |
| 两实例边界与执行状态，设计资料 L329–340、L414–417，质量复核 L32、L38–41、L75–83 | `C-PARENT`、`C-DOMAIN`、`C-FIELD-CONTRACT`、`C-FLOW-CONTRACT` 和 `C-RESET-CONTRACT` 对应 OPEN-001。`OPEN-002` 跟踪真实 fixture、独立语义评审、模型与比较器、验证和适用属性的执行证据。 |

来源中自动验收的 Pass 适用于静态端口和文档一致性。签名回执的 `semantic_proof`、`simulation` 与 `formal` 均为 Unrun。后续按验证规格逐场景兑现检查与完成义务，保留当前两项 OPEN 及其对硬件验收的影响。[设计资料](../../../manifest/queue-ucagent-v2.json) · [质量复核](../../../manifest/queue-ucagent-v2.json) · [签名回执](../../../manifest/queue-ucagent-v2.json)
