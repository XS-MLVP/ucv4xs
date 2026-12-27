# p_best_offset_prefetch 验证规格

## public-9b0eeb0a5 · DefaultConfig

`PBestOffsetPrefetch` · [来源和运行证据](../../../manifest/p_best_offset_prefetch.json)

训练请求经评分表和最近请求表传递。测试要观察真实的 7 位偏移、48 位地址、请求有效位和接收就绪位，比较实际选行、返回相位、命中以及查询指针。旧包虽列出 testOffset 名称，底层条目为空。通过根配置 build_options.public_flat_rw 对该 DUT 启用 Verilator 的可见性选项，保持原 RTL 不变。测试只读这些内部信号，拒绝延迟赋值或翻转覆盖临时变量。首轮查询的独立预期来自复位后尚无 TRAIN 的历史，对应偏移 −32。以训练块 3 为例，预期访问行 0x23。指针不能替代实际偏移观测。

### 实测范围

独立构建后用种子 1 和 4 个 worker 运行全部 87 个节点，含环境自检。结果为 87 PASS。原始行命中 1384/1423（97.26%），功能覆盖率 92.7767%，零命中桶 9 个。非通过用例及覆盖缺口见来源清单，资产验收不等同于产品功能签核。

原 063 的 offset-cfg-20261227 记录和本次零基址元数据复核都显示旧包四个目标不可读。当前评分表和 RRT 的 testOffset 各为 7 位。比较只使用激励或预加载历史生成的独立预期，两个端口同源，不互作参考。三种初态下的索引检查和全部功能测试均已完整复跑。

## 原工程合同与历史边界（task-000063）

旧基线的路径、端口与结论仅适用于记录版本。当前行为及变化以上文为准。

## 适用范围与状态

当前增量基线为 `public-9b0eeb0a / DefaultConfig`（commit `9b0eeb0a578200b0cff50e0f03f10d459adef1ab`），DUT 为 `dut:l2/p_best_offset_prefetch`，供给顶层为 `PBestOffsetPrefetch`。19 个 RTL 的 SHA-256 与 [当前基线](../../../manifest/p_best_offset_prefetch.json)、[RTL 增量清单](../../../manifest/p_best_offset_prefetch.json) 和 [输入盘点](../../../manifest/p_best_offset_prefetch.json) 一致；需求、端口和检查点与 [设计规格](../design/p_best_offset_prefetch.md) 保持同一版本，继承的原稿行号见 [来源逐行映射](../../../manifest/p_best_offset_prefetch.json)。`rtl-delta.json` 标记 4 个功能变化文件且无增删文件；下表只重挂已有要求、检查点和场景，不新增平行计划。

任务 task-000080 的交付绑定旧基线 `public-292ba8ef6 / DefaultConfig`，其结论仍为 `INCOMPLETE`。旧基线的只读资产和 [交付摘要](../../../manifest/p_best_offset_prefetch.json) 只作历史来源：其中 84 条 PASS 记录不能证明当前基线，旧结论也不能因本轮阶段结束而改写为 PASS。当前启动盘点没有独立设计合同或原 rtl2spec 文档，现有行为线索只来自供给 RTL、基线／增量记录和继承规格；本文继续保留 10 条 `inferred` 功能要求和 7 条 `open` 要求，不提升依据状态。

行为矩阵的 `planned` 描述设计阶段定义的可执行结果域，实际执行判定必须由后续同轮签名回执给出。`gap` 记录待取证的前态、观察或规则，`na` 和 `out-of-domain` 用于本层合同不适用的结果。隔离 BORE 对照刻画供给件端口，生产合法域由对应 OPEN 项承接。

### 本轮增量校准

| 当前变化文件 | 受影响要求与检查点 | 沿用场景与结果域 | 保留的 gap 或边界 |
| --- | --- | --- | --- |
| `inputs/rtl/PBestOffsetPrefetch.sv` | P-INGRESS、P-GENERATE、P-RETIRE、P-CFG；C-TRAIN-FIRE/FANOUT、C-GEN-ADDR/GATE/OWN、C-REQ-SLOT/MASK/FIELDS、C-CTRL-SEND/DELAY | S-TRAIN-ACCEPT、S-TRAIN-FANOUT、S-GEN-PAGE、S-GEN-GATE、S-GEN-OWN、S-REQ-SLOT、S-REQ-FIELDS、S-CTRL-SEND、S-CTRL-DELAY 为 active 计划；S-REQ-MASK 继续 deferred | 关门消费与重开终态、生产字段编码及动态配置窗口由 OPEN-HANDSHAKE／OPEN-FIELDS 承接，不把上游整机行为写入本层 expected |
| `inputs/rtl/OffsetScoreTable.sv` | P-TEACHER、P-RRT、P-GENERATE；C-TEACH-ROUND/SCORE/PUBLISH、C-RRT-RETURN、C-GEN-GATE | S-TEACH-ROUND、S-TEACH-SCORE、S-TEACH-PUBLISH、S-RRT-PHASE、S-GEN-GATE 为 active 计划 | 并列、末次响应、轮数阈值、发布和学生相位归属均由 OPEN-LEARN／OPEN-HISTORY 承接；独立算法不足时不得从 RTL 或 `chosen_bits` 自证 |
| `inputs/rtl/StudentCoverageLearner.sv` | P-STUDENT、P-TEACHER、P-GENERATE；C-STUD-QUERY/UPDATE/RANK/SELECT、C-TEACH-PUBLISH | S-STUD-QUERY、S-STUD-UPDATE、S-STUD-RANK、S-STUD-SELECT、S-TEACH-PUBLISH 为 active 计划 | 11 位计数回绕、31/32 阈值、排序代际、旧池与新注入优先级仍为 OPEN-LEARN 缺口 |
| `inputs/rtl/StudentFilterTable.sv` | P-STUDENT、P-RESET、P-DFT；C-STUD-QUERY/UPDATE、C-RESET-SWEEP、C-DFT-SELECT/WRITE/READ | S-STUD-QUERY、S-STUD-UPDATE、S-RESET-SWEEP、S-RESET-HOLD、S-DFT-SELECT、S-DFT-WRITE、S-DFT-READ 为 active 计划；S-DFT-READWRITE 继续 deferred | 功能期 hold、逻辑有效与物理写差异、复位中断学生读及获准并发仍由 OPEN-DFT／OPEN-HANDSHAKE 承接；获准前只用隔离已知字和实际读写事件约束局部结果 |

上表的 active 只表示有明确刺激、独立局部判据和有限 completion 的已选场景，不表示已执行或通过。当前行为矩阵仍只使用 `planned`、`gap`、`na` 和 `out-of-domain`，没有填入未经执行的 pass/fail。

## 驱动、观察和有限结清

- 平台驱动 `clock`、高有效 `reset`。E 表示相关 `clock` 上升沿，T 表示教师提交沿。控制、地址、资格和握手统一在沿前取同一快照，沿后待组合稳定再读登记值。异步复位在断言传播后且下一上升沿前检查资格。
- L2 训练源驱动 `io_train_valid` 和 `io_train_bits_{tag,set,needT,source}`，按 `io_train_ready` 接受资格。等待段暂定保持载荷和有效。下游在 `io_req_valid && io_req_ready` 的沿接收 `io_req_bits_{tag,set,vaddr,needT,source,pfSource,cdpPfDepth}`，并可通过保持 `io_req_ready` 低提供受控背压。沿前同采两个通道，实际 TRAIN 握手生成测试端身份与复位代际；按已接受地址、属性和顺序关联 REQ。槽 enq、内消费、输出握手分别记账。观察组合 `valid` 只能确定当时电平。
- 配置源驱动 `io_enable`、`io_fdbkDegree` 和 `io_pfCtrlOfDelayLatency`。稳态对照只改变指定值，动态切换先核准时机。普通功能保持相关九组 BORE 接管、读写使能及写保持低，其余控制驱动固定确定值。功能静默指停止 TRAIN 并按所涉探针或有区分力的已知历史排尽功能在途。仅停止发送后出现外部沉默无法证明内部空闲。
- BORE 前缀在 RRT 为 `boreChildrenBd_bore_`，学生 bank 0–7 为 `boreChildrenBd_bore_1_` 至 `boreChildrenBd_bore_8_`。场景中的 `ack/re/we/addr_rd/addr/array/wdata/wmask/selectedOH/rdata` 按组使用该前缀。写保持来自对应 `sigFromSrams_bore_ram_hold` 或 `sigFromSrams_bore_1_ram_hold` 至 `sigFromSrams_bore_8_ram_hold`。ack 和 hold 是保持电平，常规测试 re/we 为单沿事件，选择是组合传播，rdata 是登记输出。逐次按读触发对账 E+1，不等待不存在的完成握手。
- 生成项、阵列、历史和学习状态在实际仿真包中只读观察，表中名称取自设计规格的候选路径。凡需要确认物理操作、内部消费或代际，须观察该事件或提供足以区分替代结果的证据。阻塞被移除且已建立前态后，用场景内的有限窗口结清。寻找可达历史的预算由用例单列，耗尽记为未到达或未结项，不能将其解释成硬件规定的超时或取消。

### 真实环境接入

`conftest.py` 的 `env` 使用登记的 `native_dut`，由单一 `Execution` 退出组件后释放 backend，再交给原生 fixture 释放 DUT。平台时钟由 backend 独占。事务 Driver 一次 claim 其余全部 154 个输入，预置保留控制与未使用字段处于确定的 idle。用例通过 `TrainOffer`、`Control` 和 `DftAccess` 指定事务，`SamplingMonitor` 在低电平驱动稳定后及下一上升沿稳定后各采一次全通道快照。Checker 比较实采与驱动，REQ 在首个有效沿用预先声明的 O1/O2 输出逐字段比较；只在沿前握手计交接。`finish` 使用有限预算等待自主事件并检查静默尾部。它不发射未经接受的计划，也不以复位消除欠账。身份使用测试端 UID 与复位代际。

隔离 BORE 的预期字来自已知预置、掩码或显式给出的跨复位预测。选中读在 E+1 比较目标字。分离模式结束后，`accept_after_isolated_dft` 先在无未决事务时踩一沿使全部 BORE 控制回到 idle，再由同一 driver 发射 TRAIN。同一 monitor 只读采集候选资格、槽占用、扫写状态及物理阵列接口。使用这些信号约束结果的适用前提，O2 地址、O4 行号和 O6 数据仍由输入及参考规则计算。生产并发、学习策略和消费者编码继续由 OPEN-DFT、OPEN-LEARN 和 OPEN-FIELDS 承接。

## 基础事务 API 与最小对照

测试通过根 fixture 使用 `PrefetchEnv`。先 `reset()` 建立复位代际，再用 `step(control=..., req_ready=...)` 配置沿前条件。`offer(TrainOffer(...))` 返回 `(epoch, uid)` 并排队。`step()` 通过同一 Driver 保持待发载荷，`accept(offer, within=N)` 封装排队及有限沿等待，返回实际接受的成对快照。`train_progress(identity)` 只读查询以下里程碑。

| 里程碑 | 证据 |
| --- | --- |
| 排队 | `offer` 返回身份；此时尚可无有效输入沿。 |
| 发射与接受 | `issued` 是第一份见 TRAIN valid 的沿前快照；`accepted` 另要求同沿 ready，沿前四字段已与原始事务比较。 |
| 可见 REQ 与交接 | `first_req` 是首个有效、逐字段通过比较的沿前样本；`retired` 另要求沿前 ready。两者可同沿发生。REQ 交接不含取数或填充结果。 |
| 结清 | `RequestExpectation` 的 `within` 从接受沿起计，约束外部交接。显式静默以 `finish` 的静默尾部检验。复位撤销需要显式列出尚欠交接的身份，由 `cancelled` 记录；关门后的内部终态继续由 OPEN-HANDSHAKE 承接。 |

准入按供给顶层的 TRAIN、控制和 BORE 端口宽度及隔离前态校验，见设计规格的端口表和 `inputs/rtl/PBestOffsetPrefetch.sv:245-292`。构造器拒绝缺失必填字段、未知关键字、越宽载荷和同沿读写。`DftAccess.selected` 表示测试控制端驱动的 `ack`，读回没有完成握手。TRAIN 和 BORE 使用独立复位代际，RRT 接管前要求已过 256 个释放沿。选中读及有部分位写入的学生字须有独立已知历史，在驱动前验证；未选、写保持和零有效掩码仍可作有界对照。施加已知整字后，`read_dft(access)` 单沿发射一笔选中读，返回 E 前、E 后、E+1 后及 E+2 后的观测。Checker 使用预置及掩码推导的字检查 E+1 与安静尾部。当前闭包没有同基线的父级 TRAIN 生产者、REQ 消费者或平台 DFT 合同；`inputs/context/current_design_spec.md:9-11,20-30` 保留草稿和历史实例位置。这里的端口激励和有界等待用于当前闭包的接口刻画，生产编码、许可和在途策略继续按 OPEN-FIELDS、OPEN-HANDSHAKE、OPEN-DFT 承接。

| 后续基础对照 | 最小历史与独立判据 |
| --- | --- |
| TRAIN 实际接受与发送关闭 | 复位释放并建立空闲沿，稳定 `enable=0`、`feedback=1` 和 `req_ready=1`。保持一笔对齐块及可区分的 needT/source 到实际接受，O1 比较输入四字段、单次接受和至少两个静默尾沿。发送关闭时预期无可见 REQ，依据 P-CFG 的局部门控性质。 |
| 复位空闲对照 | 在无在途身份时低相断言复位，沿前已稳定且 native tick 未推进，REQ valid 为低。释放后无新 TRAIN 的边沿检查静默，再用新代际接受一笔训练。此序列没有建立旧 REQ 在途的取消前态。 |
| 学生字读回与部分掩码 | 不发 TRAIN，隔离在 bank 1 的 `addr_rd=7` 做选通整字写入 0x5A，`addr=8` 作不同的辅助地址。先读旧字，再用字 0xC3、掩码 0x0F 写同一行。O6 由输入预期 E 后仍见 0x5A，E+1 与 E+2 见 0x53。未知初始字的读和部分写在进入 Driver 前拒绝，可用后一合法沿的周期号核对。 |

接口自检节点为 `tests/test_env.py::test_train_monitor_phase_and_coverage`、`tests/test_env.py::test_unaccepted_offer_not_issued_by_finish` 与 `tests/test_env.py::test_dft_api_checks_history_before_drive`。

## Active 场景与 pytest 入口

下表的 `tests/` 路径以工程根为基准，是沿用既有实现登记的精确场景与自检入口，不代表当前基线已执行或通过。截至本次规格校准，`ut_project/results` 只有输入盘点，尚无当前构建或运行回执。[继承交付摘要](../../../manifest/p_best_offset_prefetch.json) 保留旧基线 84 条 PASS 记录和 `INCOMPLETE` 终态，但原定向回执路径在当前结果目录中已不可取，RTL 指纹也已变化，因此这些记录只用于定位原比较和失败边界，不能复用为当前证据。当前结果必须在后续运行阶段由新的签名回执绑定。

| 场景 | 精确 nodeid | 沿用比较及边界 |
| --- | --- | --- |
| S-TRAIN-ACCEPT | `tests/test_api.py::test_train_accepts_with_sending_disabled`、`tests/test_scenarios.py::test_send_control_feedback_matrix` | 实采有效、等待和握手。闭门实收保持外部静默。训练学习历史、流动与响应测试按 UID 区分接受和状态结清。 |
| S-GEN-PAGE | `tests/test_scenarios.py::test_generation_at_page_boundary` | 真实 TRAIN 建立 +2 和 −2，E 前确认偏移、置信和选择许可。O2 对比相邻页内/跨页及正负端点回绕。E 后比较候选和有效载荷，E+1 至 E+3 比交付或抑制。零、极端偏移和生产地址域仍待证。 |
| S-REQ-SLOT | `tests/test_scenarios.py::test_request_slot_waits_and_drains_in_order` | 空路径 E+1 交付。A 经真实存槽并保持至少两沿，B 在候选级待发。A 交付沿槽由满变空、B 仍待发，B 下一沿旁路，两项各交付一次并完成静默尾窗。 |
| S-REQ-FIELDS | `tests/test_scenarios.py::test_request_fields_on_empty_and_stored_paths` | 空路径和实际存槽分别交叉 needT 0/1。O1/O2 在每个有效沿比较七字段，包括高位 tag/set/source 和闭包常量，按 UID 交付及结清。消费者对常量的解释接续 OPEN-FIELDS。 |
| S-CTRL-SEND | `tests/test_api.py::test_train_accepts_with_sending_disabled`、`tests/test_scenarios.py::test_send_control_feedback_matrix` | 闭门与反馈 0 外部静默，反馈 1/2/3 各交付一笔。观察到 enable=1、反馈=0 时仍登记候选。三路副作用及变更许可仍待证。 |
| S-RESET-EPOCH | `tests/test_api.py::test_idle_reset_releases_into_new_train_epoch`、`tests/test_scenarios.py::test_reset_revokes_two_pending_requests` | 空闲、满槽加候选两种复位。两笔在途时保持外部发送门，采异步断言后沿前资格与部分初值。扫尾后 3 沿无旧交付，复用 UID 在新代际实收。历史和过滤在途复位仍待证。 |
| S-RESET-SWEEP | `tests/test_scenarios.py::test_reset_sweeps_rrt_and_preserves_student_words` | 预置非零首尾和内部行。独立计保持期间行 0、释放后 256 个 RRT 物理零写及首个安静沿。在 E+1 读完 256 行并对照八组学生各一个保留字，监视学生物理写模式。学生有效行从已置位转为清零的历史另建。 |
| S-RESET-HOLD | `tests/test_scenarios.py::test_one_reset_sweep_hold_preserves_only_target_row` | 组间同样预置三行，试验只在释放第 129 沿驱动 RRT hold。行 128 同沿无物理写，索引照常前进，邻行有零写，扫尾后结果从 0/0/0 变为 0/0x1357/0。父级许可继续为 OPEN-DFT。 |
| S-DFT-SELECT | `tests/test_scenarios.py::test_bore_select_and_read_address_across_nine_groups` | 九组分别比较选中/未选的实际命令、异地址、低位选择、E 至 E+2 返回和其他组保持。高位别名以叶级探针观察。撤掉 ack 后用实收 TRAIN 检查 RRT 的实际读源和读回，生产接管及退出时机仍待确认。 |
| S-DFT-WRITE | `tests/test_api.py::test_student_partial_mask_returns_on_e_plus_one`、`tests/test_scenarios.py::test_bore_write_guards_and_read_with_hold` | 既有部分掩码和邻行对照。新增 RRT 整字及学生零掩码、selectedOH 低、hold 和部分掩码，比较 RW0 实际地址、写模式和掩码，按读回核对目标与邻行。逐组位写泛化及并发仍待证。 |
| S-DFT-READ | `tests/test_api.py::test_student_partial_mask_returns_on_e_plus_one`、`tests/test_scenarios.py::test_bore_write_guards_and_read_with_hold`、`tests/test_scenarios.py::test_bore_select_and_read_address_across_nine_groups` | 写沿保持、分离读 E+1、hold 仍读，以及隔离模式退出后 RRT 功能读。已知旧、新字及 E+2 尾沿区分提前或迟到；复位打断未决读仍待证。 |

任务 task-000080 的 [继承验证规格](../../../manifest/p_best_offset_prefetch.json) 记载首轮 S-RESET-SWEEP 的原始 FAIL：首错来自 `FunctionalCoverage._sample` 的去重键冲突，发生在逐沿和读回断言通过后；该旧轨迹以独立观察键区分 RRT 读回与学生保持，并用 `test_reset_sweep_collects_two_independent_readbacks_once` 核对重复提交只采一次。这里保留该历史反例及失败边界，但它属于旧基线且原始回执不在当前结果目录，不计为当前运行结果。

后续增补场景在下表及行为矩阵中保留各自局部结果域和缺口；这些表项是沿用实现与比较入口，不是当前基线的已执行证据。其余 `deferred` 场景的缺证、承接方及恢复条件以各自的 `reason` 为准。其中 `S-OPEN-HS`、`S-OPEN-FIELDS`、`S-OPEN-HIST`、`S-OPEN-LEARN`、`S-OPEN-DFT`、`S-OPEN-PROV`、`S-OPEN-ORACLE` 仍承接七项 OPEN。`S-REQ-DOWNSTREAM` 维持 `out-of-domain`，由父级集成核对下游义务。

### 继承的阶段 15 定向节点

以下节点沿用原基线 task-000080 的定向入口，仅用于说明需要迁移到当前基线的比较和结清方式，不代表本轮已重新执行。节点使用已登记的原生 fixture、事务 Driver、两相 Monitor 和 O1 外部账本。只读绑定按 RTL 层次排除 Verilator 的 `__Vdly__` 赋值临时信号；O4 的队列来自已接受的块与装载时钟，RRT 来自已核对的物理写历史；O5 的分数来自独立算出的命中，排序对照使用较早一拍的实采候选值和设计规格的排序键。算法政策仍为推断。

| 场景 | 精确 nodeid | 比较与结清 |
| --- | --- | --- |
| S-TRAIN-FANOUT、S-CTRL-DELAY、S-HIST-FIFO、S-HIST-MATURE、S-RRT-ARB | `tests/test_scenarios.py::test_history_delay_and_full_fifo` | E 前核教师发出、学生查询实收、历史尝试。E 后核实际装载/满丢、15/16 槽和头尾。按独立到期时钟及物理行/字逐队头结清，含早熟年轻项与扫写拒写。 |
| S-RRT-MATCH、S-RRT-ARB、S-TEACH-ROUND | `tests/test_scenarios.py::test_rrt_word_identity_and_conflict` | 已核对整字历史配四类读，E 读行、E+1 后 hit/ptr，正常同沿读压写后核延迟写字及有界清队。 |
| S-GEN-OWN、S-GEN-GATE | `tests/test_scenarios.py::test_generation_ownership_on_wait_and_replacement`、`tests/test_scenarios.py::test_generation_confidence_boundary` | O2 算出 A/B/C 字段，核槽接收、实际候选字段及待发顺序。另从连续真实相位构造 14/13，比较已接受同页样本的抑制和一次交接。发布脉冲处单独核旧公开禁用决定置信变化。 |
| S-TEACH-ROUND、S-TEACH-SCORE、S-TEACH-PUBLISH、S-RRT-PHASE、S-STUD-SELECT | `tests/test_scenarios.py::test_teacher_commits_then_publishes[no-hits]`、`tests/test_scenarios.py::test_teacher_commits_then_publishes[last-hit-new-winner]` | 比较 E+2 评分、相位 T 末次胜者、T+1 计分复位和公开结果、T+2 旧池选择及首次注入。零分相位以迟到真实命中作反向对照。 |
| S-RRT-PHASE | `tests/test_scenarios.py::test_reset_filters_an_accepted_rrt_read` | 已接受未返回的读在 E+1 前异步撤销。新代际扫尾完整核对，无旧响应，另一地址的新读正常返回。 |
| S-STUD-QUERY、S-STUD-UPDATE | `tests/test_scenarios.py::test_student_query_updates_and_empty_busy` | 用 BORE 已读证实的旧字建立无效行；正常 TRAIN 按预测块算掩码与逐位参考字。在 E+1 核全 miss 与命中消费，E+2 核写入或无写仍阻塞，待发 TRAIN 再接受并对账。 |
| S-STUD-QUERY、S-STUD-RANK、S-STUD-SELECT、S-GEN-GATE | `tests/test_scenarios.py::test_student_full_pool_and_each_bank_query` | 八组物理写按实际注入区分，递减查询排除先前更新制造的命中。T−1 排序快照与 T+1 捕获对账，T+2 核匹配、满池替换和清理。另检查学生偏移与教师偏移可区分的真实 REQ。 |

已有 [静态审查](../../../manifest/p_best_offset_prefetch.json) 可作为变化线索，其文件头仍绑定旧基线，且 `rtl-delta.json` 的 4 个变化文件需要正式增量复核；本阶段不以其历史行号直接替代当前证据。当前基线尚无全量或通过结论；仍待证的精确行为域以本验证规格各场景的 `reason` 和 `behavior_matrix` 为准，待后续同轮回执与覆盖审阅补入。

## 独立预期及适用条件

参考值从驱动输入、接受历史、整数算术及位掩码构造。观察到的选择、接受或响应只可绑定局部变换的前提与实际身份；凡以它们为比较输入的局部检查，选择、仲裁和消费是否正确仍由独立场景裁定。下表“原稿”行号继承自旧基线 rtl2spec 派生文档；当前启动盘点未提供该文件，故这些编号只作历史定位，不能作为当前 `confirmed` 来源。当前候选边界已按 [当前设计规格](../design/p_best_offset_prefetch.md) 及供给 RTL 复核，依据状态仍为 `inferred` 或 `open`。

| 引用 | 计算或固定样本 | 来源及适用边界 |
| --- | --- | --- |
| O1 | `PrefetchChecker` 用 `offer` 登记的身份与载荷核对实采 TRAIN，按预先声明的响应义务检查 REQ 的次序、有效载荷和交接期限。 | P-INGRESS、P-RETIRE、P-RESET 及原稿 106–152、218–232。保持性质适用于发送门稳定开放的窗口。动态撤回、屏蔽终态和三路就绪政策仍需独立合同。 |
| O2 | `translated_request` 将 42 位块号换为 48 位字节地址，将有符号 7 位块偏移换为字节后加到页内位置。只保留结果仍在原 4 KiB 页内的地址，再按块拆分 tag/set。 | P-GENERATE、C-GEN-ADDR 和原稿 122–136。在当前位宽下整个地址域是 4 KiB 的整数倍，且位移绝对值至多一页，因此域两端回绕也属于跨页。给定偏移和预期元数据，实际生产地址域和偏移来源待 OPEN-FIELDS、OPEN-LEARN。 |
| O3 | 对照选用、门控及阈值的布尔表，分别标记 E 沿前输入与 E 沿后更新。 | 原稿 118、122–150 及设计 C-GEN-GATE、C-CTRL-SEND。表达当前候选政策，独立编程和语义合同尚缺。 |
| O4 | 按写入历史维护 FIFO、装载沿和物理行参考账，分别核对逻辑接受、物理事件及返回。 | 原稿 154–184、218–232 与设计相应检查点。顺序和给定事件的计时可由输入重建。具体丢弃、哈希、截断和迟到处理候选政策仍待裁定。 |
| O5 | 从已确认范围内的消费事件按相位独立计数、排序元组和比较旧槽快照。 | 原稿 186–216、703–707 及设计跨实例追溯。键顺序、候选表、代际、阈值、提交及清理规则仅用于刻画当前闭包，算法证据仍是 OPEN。 |
| O6 | `DftWords` 用输入预置和掩码维护已知物理行字，`PrefetchChecker` 对触发沿安排 E+1 比较并检查已知返回保持。扫写及单沿跳过另按 C-RESET-SWEEP 设计取证。 | P-DFT、C-DFT-SELECT、C-DFT-WRITE、C-DFT-READ 及原稿 218–248、713–731。适用于隔离、已知行、受控时钟和无复位中断的窗口。并发、宏模型及平台绑值的生产政策待 OPEN-DFT。 |
| O7 | 比对已提供文件指纹、配置、父级实例及运行包的回执。 | 设计规格的输入依据及 `UTProject(inspect)` 盘点。目前只锁供给件字节，当前父级实例和复建仍是 OPEN。 |

### 参考状态、采样和比较

- 本实现限定于 `public-9b0eeb0a / DefaultConfig` 的当前供给闭包。O1 的局部握手性质、O2 的整数运算、O6 的已知字计算可独立于 DUT 输出求值。端口格式、发送门、页约束、阵列几何及返回沿来自设计 P-INGRESS／P-GENERATE／P-RETIRE／P-RESET／P-DFT 及上表的派生条款，适用状态仍为 `inferred`。
- TRAIN 的逻辑身份由 `offer` 在驱动前登记为 `(epoch, uid)`。同一身份可保持 valid 多沿，第一笔沿前 valid 记发射，实采 valid 与 ready 同高的沿记唯一接受。同一 UID 可在新 epoch 重用。同一块可由多个不同 UID 训练。对同拍旧 REQ 与新 TRAIN，先用沿前快照结算旧 REQ，再给新接受项建义务。输入端的就绪位置不由模型预测。
- 场景在 TRAIN 发射前指定静默或独立 REQ 载荷及窗口。首个 valid 及其后所有有效沿均按期望 FIFO 的队首比对七字段，稳定开门时受阻 valid 必须保持。每笔义务只在沿前 valid 与 ready 同高时交接，按各自接受沿和窗口检查最迟交接，窗口需覆盖场景给定的背压。显式复位只取消声明的未结身份，静默以有限尾窗检查。无效载荷无固定值，REQ 交接只证明本层外部握手。动态屏蔽后不从端口沉默推断内部消费或取消。
- O2 的 set 与 tag 表示 64 B 块坐标，低 6 个块号位定位 4 KiB 页内位置。O6 的键是 `(BORE 组, 物理行)`，来自 `addr_rd` 低 8 位（RRT）或低 5 位（学生），与 TRAIN 身份无关。RRT 写整 13 位，学生 `wmask` 每一位对应 64 位字中的一个数据位，`selectedOH` 低或零掩码不更新学生字。未选或写保持不更新字，选中读不受写保持阻挡。
- 字账仅从已知驱动写更新，复位时丢弃账内知识。选中读用独立字账登记 E+1 的返回值。已知的旧 `rdata` 在 E 前、E 后和 E+1 前都应保持，E+1 后换为目标字，E+2 后应保持。首次读前的未知返回不作为固定答案。后续相位对照先读 A，给返回寄存器建立已核对的基准，再读不同的 B；一次写命令只有后续读回可以核对其行内容，物理写事件另取证。

### 后续模型自检样本

以下固定值与单错误轨迹供模型自检。合成边沿限于检查器性质自检；在真实 DUT 上使用 REQ 向量前，场景须独立建立候选资格、稳态开门和足够的 ready 窗口。以下登记不计真实 DUT 覆盖。

| 判据 | 正样本及固定预期 | 只改变一项的错误对照 |
| --- | --- | --- |
| O1 TRAIN 事件账 | 序列为排队、E valid/ready=1/0、E+1 仍受阻、E+2 实收。预期发射 E、接受 E+2。给另一笔相同载荷但不同 UID，按各自握手入账。显式复位后相同 UID 可在新 epoch 建账。 | 将 E 的 valid 当接受，或把新 epoch 的沿配给仍登记在旧 epoch 的身份。前者应在事件进度断言中被区分，后者应在 epoch 比较处失败。 |
| O1 REQ 背压与结清 | 给两笔已接受的可区分响应 A、B，A 在 ready=0 时已可见。A 保持到 ready=1 的沿，B 后续交接。预期 A 的 `first_req` 早于 `retired`，最终两 UID 各交接一次，尾窗安静。复位对照仅撤销显式列出的未交接 UID。 | 分别试 A 等待时短暂撤去 valid、用 B 提前替换 A、ready 始终为 0 却算交接、交接后再出现 A。再给排在后的 B 较短的脚本期限，验证 B 超期时不能只检查 A 的期限。 |
| O2 地址与单位 | `tag=0x12, set=61, d=+2` 得同 tag 的 set 63；只把 set 改为 62 应拒绝。另用 `set=0x42, d=-2` 得 0x40，改为 0x41 应拒绝。传入不同的 needT/source 和显式元数据核对字段保留。 | 把偏移当字节会错误保留正向跨页样本；把 −2 当作无符号 126 会错误拒绝负向页内样本。按 tag 相等判断同页也会错误保留正向跨页样本。 |
| O6 学生位掩码和行 | 在 TRAIN 静默的独立代际用组 1 的 `addr_rd=7, addr=8` 预置 A=`0x80000000000000A5`，把相邻行 8 写成另一字并先读 A。用同一目标行部分写 `0x5A` 和掩码 `0x8000000000000003` 后，选中读在 E 后仍见 A，E+1 与 E+2 后读 `0xA6`。重复行 8 读回答案应保持。选通低、零掩码或 hold 下写应分别保留已知字。 | 把按位掩码当按字节覆盖，把 `addr` 当物理行号，或在 E 提早发布新字。可分别由保留位、邻行差值、A/B 相位向量区分。 |
| O6 RRT 整字和未知历史 | 扫尾后在组 0 隔离写入 `0x1234`，令掩码和选通均为 0，随后读出完整 13 位。学生行缺已知整字时，部分写和选中读应在驱动前被拒。 | 将 RRT 错按学生掩码处理，或把未知学生字当作零，用同一序列区分。 |

## 定向样本和覆盖结算

- 生成及交接按地址边界、正负偏移、候选资格、空槽/满槽、稳态反馈和实际交接拆开。先定向判页边、跨页、无可见退休和保留，再补配对交叉。地址、属性和回压长度空间按合同约束抽样，保留不同合法 tag/set、needT 和 source 以及不同等待长度。端口位宽、保留编码和驱动穷举不能相互替代。
- 历史和学习优先做资源及相位交叉，分别选 15/16 槽与同沿释放、行冲突与启动、真实命中/异标签/截断、末次响应改变胜者、计数/排序代际和旧池选择。受约束随机只补已证实可达的 TRAIN 序列、地址分布和间隔；不代替这组定向比较。对无法构造的历史记录缺哪项许可、输入或观察。
- 九个测试接管组逐组验证，RRT 正常扫写按 256 行核对。其余行/位/掩码空间按首尾行、相邻行、首尾位、全/部分/零掩码、单独 hold/选通做定向分层，使用每组可分辨的已知字。只对可批准的并发补整字或位写与读回的交叉。未获批准的动态控制或内部不可见事件保留具体缺口。
- 后续在现有 coverage/tests 对照 requirement、checkpoint、场景和适用结果域，核对真实 collection 与比较点；覆盖仅在采到对应事件并比较且兑现完成义务时记账。首错遮挡的检查单列，场景标签和观察到的事件不代表已比较。原生覆盖按当前 `COVERAGE-POLICY.json:2-18` 执行：原始行覆盖率最低 60%，恰好 60% 达标；分支和翻转保留采集与审阅报告，不设百分比门槛，也不为提升比例追加重跑。每个正权重 Toffee cover group、point 和 cross 仍为 100% 功能目标。

## 场景与行为矩阵

```yaml
kind: verification
dut: p_best_offset_prefetch
behavior_matrix:
  - scenario: S-TRAIN-ACCEPT
    outcome: "TRAIN 未接受与单次握手接受"
    status: planned
  - scenario: S-TRAIN-FANOUT
    outcome: "三路同沿资格、历史落槽/满丢和扫写拒读"
    status: planned
  - scenario: S-TRAIN-FANOUT
    outcome: "生产合同或未达到的结果域"
    status: gap
    reason: >-
      上游须确认启动期发射和三路许可的生产政策。
  - scenario: S-GEN-PAGE
    outcome: "页内登记与紧邻跨页抑制的条件算术"
    status: planned
  - scenario: S-GEN-PAGE
    outcome: "负偏移生产可达性及 48 位地址端点、回绕政策"
    status: gap
    reason: >-
      +2/−2 与端点子结果已有叶级条件比较。OPEN-FIELDS 和 OPEN-LEARN 尚需确认生产地址域和偏移来源，零及极端偏移另需可达历史。
  - scenario: S-GEN-GATE
    outcome: "教师/学生选择优先级及候选置信 13/14"
    status: planned
  - scenario: S-GEN-GATE
    outcome: "生产合同或未达到的结果域"
    status: gap
    reason: >-
      T+1 仍比较旧公开状态对置信的影响。同沿实收 TRAIN 需要教师和学生同时许可，现闭包在发布脉冲时均关闭。生产阈值与确认政策由 OPEN-LEARN 承接。
  - scenario: S-GEN-OWN
    outcome: "候选保持、移交和接收新 TRAIN 的同沿换代"
    status: planned
  - scenario: S-REQ-SLOT
    outcome: "开门穿透、有效等待及顺序排空"
    status: planned
  - scenario: S-REQ-SLOT
    outcome: "满槽出队的同沿禁止替换"
    status: planned
  - scenario: S-REQ-MASK
    outcome: "关门内消费、保留再曝光及协议终态"
    status: gap
    reason: >-
      接口负责人须提供切换/撤回规则及终态，验证环境须确认内部 deq 观察。
  - scenario: S-REQ-FIELDS
    outcome: "穿透及存槽的完整导出字段"
    status: planned
  - scenario: S-REQ-FIELDS
    outcome: "消费者对常量、虚地址和来源编码的解释"
    status: gap
    reason: >-
      消费者须给出实际路由、元数据编码和所需地址位后补对照。
  - scenario: S-CTRL-SEND
    outcome: "四个稳态反馈及发送禁用的外部门控"
    status: planned
  - scenario: S-CTRL-SEND
    outcome: "反馈零下的历史、查询和学习副作用"
    status: gap
    reason: >-
      已比较反馈零时的候选登记，需继续绑定历史尝试及查询/测试接受，确认生产配置转换时机。
  - scenario: S-CTRL-DELAY
    outcome: "配置 0、1、1023 实际尾槽装载及旧倒计时独立"
    status: planned
  - scenario: S-CTRL-DELAY
    outcome: "生产合同或未达到的结果域"
    status: gap
    reason: >-
      配置负责人仍须确认寄存器的生产切换窗和独立缺省政策。
  - scenario: S-HIST-FIFO
    outcome: "15/16 槽、普通满丢、逐笔排空和回绕"
    status: planned
  - scenario: S-HIST-FIFO
    outcome: "生产合同或未达到的结果域"
    status: gap
    reason: >-
      训练发出与教师读共用资格，读有效压功能写。因此当前顶层不能同时发生满槽插入尝试及正常出队。独立历史政策由 OPEN-HISTORY 承接。
  - scenario: S-HIST-MATURE
    outcome: "实际成熟、正常读争用及年轻项先熟不越头"
    status: planned
  - scenario: S-HIST-MATURE
    outcome: "生产合同或未达到的结果域"
    status: gap
    reason: >-
      长期仲裁承诺及生产配置权限继续由 OPEN-HISTORY、OPEN-FIELDS 承接。
  - scenario: S-RRT-ARB
    outcome: "常态读优先和扫写期拒绝功能物理访问"
    status: planned
  - scenario: S-RRT-ARB
    outcome: "生产合同或未达到的结果域"
    status: gap
    reason: >-
      启动期生产发射许可和仲裁政策继续由 OPEN-HISTORY 承接。
  - scenario: S-RRT-MATCH
    outcome: "命中、异标签、无效和截断别名正反对照"
    status: planned
  - scenario: S-RRT-MATCH
    outcome: "生产合同或未达到的结果域"
    status: gap
    reason: >-
      独立地址别名规则及生产地址域继续由 OPEN-HISTORY、OPEN-FIELDS 承接。
  - scenario: S-RRT-PHASE
    outcome: "读拒绝、实际消费、迟到命中和新旧代际复位隔离"
    status: planned
  - scenario: S-RRT-PHASE
    outcome: "生产合同或未达到的结果域"
    status: gap
    reason: >-
      迟到与已接受未返回操作的生产处置由 OPEN-HISTORY、OPEN-HANDSHAKE 承接。
  - scenario: S-TEACH-ROUND
    outcome: "拒读仍推进、37 候选完整扫描及轮 49/50"
    status: planned
  - scenario: S-TEACH-ROUND
    outcome: "生产合同或未达到的结果域"
    status: gap
    reason: >-
      候选表与启动许可由 OPEN-LEARN、OPEN-HISTORY 承接。
  - scenario: S-TEACH-SCORE
    outcome: "并列保留、严格超越、31 分提前提交、末次换胜者"
    status: planned
  - scenario: S-TEACH-SCORE
    outcome: "生产合同或未达到的结果域"
    status: gap
    reason: >-
      独立打分政策由 OPEN-LEARN 承接。
  - scenario: S-TEACH-PUBLISH
    outcome: "有分/零分提交、下一沿公开更新及学生再下一沿选择"
    status: planned
  - scenario: S-TEACH-PUBLISH
    outcome: "生产合同或未达到的结果域"
    status: gap
    reason: >-
      独立发布与相位政策由 OPEN-LEARN 承接。
  - scenario: S-STUD-QUERY
    outcome: "八 bank 的实际命中、全 miss 消费与无效行屏蔽"
    status: planned
  - scenario: S-STUD-QUERY
    outcome: "生产合同或未达到的结果域"
    status: gap
    reason: >-
      当前教师相位最多 1851 次训练，无法在单相位生成 2048 次消费。独立回绕政策及允许单测的接口由 OPEN-LEARN 承接。
  - scenario: S-STUD-UPDATE
    outcome: "首写清行、同一行次写保留、无候选和跨页阻塞"
    status: planned
  - scenario: S-STUD-UPDATE
    outcome: "生产合同或未达到的结果域"
    status: gap
    reason: >-
      独立预测策略和生产取消语义由 OPEN-LEARN 承接。
  - scenario: S-STUD-RANK
    outcome: "已建立现态下的 best/worst/victim、带符号比较与末响应相位"
    status: planned
  - scenario: S-STUD-RANK
    outcome: "生产合同或未达到的结果域"
    status: gap
    reason: >-
      排序键、旧代际及选择策略仍由 OPEN-LEARN 承接。
  - scenario: S-STUD-SELECT
    outcome: "首空槽/匹配/满池替换、旧池选择和清理"
    status: planned
  - scenario: S-STUD-SELECT
    outcome: "生产合同或未达到的结果域"
    status: gap
    reason: >-
      32 门槛对照要求相位分母 31/32。顶层每笔实收训练同时推进教师轮询和一个学生查询。31 分最快需要 1111 次测试发出，轮上限也不能在 32 次内提交。需要独立阈值合同及有权限的学生子模块入口。
  - scenario: S-RESET-EPOCH
    outcome: "异步外部资格失效与新旧身份隔离"
    status: planned
  - scenario: S-RESET-EPOCH
    outcome: "过滤响应、历史资格及学习初值"
    status: gap
    reason: >-
      需复位及在途只读信号；平台和接口负责人确认合法断言/释放、撤回义务与学习初值。
  - scenario: S-RESET-SWEEP
    outcome: "正常扫尾后 RRT 内容清零和学生预置字保持"
    status: planned
  - scenario: S-RESET-SWEEP
    outcome: "保持期与释放逐沿物理扫写及学生写模式静默"
    status: planned
  - scenario: S-RESET-SWEEP
    outcome: "已有学生逻辑有效位的清除"
    status: gap
    reason: >-
      BORE 预置确立字值。需经合法学习和更新建立已置位学生行，通过行有效清除前后的实际观察验证逻辑状态。
  - scenario: S-RESET-HOLD
    outcome: "单沿 hold 导致目标字保留、两邻行清零及扫尾无补写"
    status: planned
  - scenario: S-RESET-HOLD
    outcome: "E 物理无写和 E 后索引推进"
    status: planned
  - scenario: S-RESET-HOLD
    outcome: "生产复位期间允许 hold 或测试接管"
    status: gap
    reason: >-
      平台、父级和 SRAM/DFT 负责人需给出绑值、时序及缺行处置；隔离顶层样本只刻画供给闭包。
  - scenario: S-DFT-SELECT
    outcome: "九组单独接管、地址选择、未选测试静默"
    status: planned
  - scenario: S-DFT-SELECT
    outcome: "裁高位别名与撤选后 RRT 功能读的隔离对照"
    status: planned
  - scenario: S-DFT-SELECT
    outcome: "高位、辅助控制和功能恢复的生产许可"
    status: gap
    reason: >-
      需 DFT/父级确认高位、辅助控制和恢复序列，其他配置与并发条件待独立依据。
  - scenario: S-DFT-WRITE
    outcome: "RRT 全字、学生部分/零掩码、selectedOH 与 hold 的字值"
    status: planned
  - scenario: S-DFT-WRITE
    outcome: "RRT 和第一个学生组的物理写模式、地址及位掩码"
    status: planned
  - scenario: S-DFT-WRITE
    outcome: "其余学生组的逐位物理写和并发副作用"
    status: gap
    reason: >-
      需各组实际物理写观察和父级并发许可。
  - scenario: S-DFT-READ
    outcome: "分离读 E+1、hold 仍可读及仅写返回保持"
    status: planned
  - scenario: S-DFT-READ
    outcome: "撤选后的 RRT 功能读触发及 E+1 返回"
    status: planned
  - scenario: S-DFT-READ
    outcome: "学生功能读、复位中断和恢复边界"
    status: gap
    reason: >-
      需实采学生读源和复位覆盖在途读的对照，生产恢复条件由 OPEN-DFT 承接。
  - scenario: S-DFT-READWRITE
    outcome: "同沿选中读写的条件性 E+1 返回 E 后字"
    status: gap
    reason: >-
      父级及 SRAM/DFT 负责人确认并发合法性，环境须有实际触发、写、掩码观察。此前保留条件预期，禁止用同沿闭包表征替代集成验收。
  - scenario: S-DFT-READWRITE
    outcome: "功能与测试竞争、扫写接管的量产协议"
    status: gap
    reason: >-
      父级及 SRAM/DFT 负责人需提供允许窗口、仲裁、回读和清表义务，批准后补正常/抑制对照。
  - scenario: S-REQ-DOWNSTREAM
    outcome: "下游返回、填充、重放或错误"
    status: out-of-domain
    reason: >-
      顶层无下游返回、flush 或 replay 端口；父级仲裁、缓存消费者及集成验证承接。
  - scenario: S-REQ-DOWNSTREAM
    outcome: "当前 DUT 的独立返回握手"
    status: na
    reason: >-
      REQ 是本层最终输出握手，闭包无下游返回端口；集成消费者承接。
  - scenario: S-OPEN-HS
    outcome: "上下游协议、门控终态及有界交付"
    status: gap
    reason: >-
      上下游接口负责人负责当前合法域、终态与上限，验证环境负责槽事件探针；缺项影响生产握手、缓冲和复位撤销验收。
  - scenario: S-OPEN-FIELDS
    outcome: "生产地址和字段域、配置编程窗、消费者语义"
    status: gap
    reason: >-
      生产者、消费者与寄存器负责人提供编码、配置值域和时序；缺项影响当前端点、常量与地址回绕的签核。
  - scenario: S-OPEN-HIST
    outcome: "满丢、冲突、截断和跨相位独立政策"
    status: gap
    reason: >-
      历史及学习设计负责人提供策略，验证侧证明合法前态和观察；缺项影响 RRT、历史与评分关联。
  - scenario: S-OPEN-LEARN
    outcome: "选择、评分、替换及清理的算法依据"
    status: gap
    reason: >-
      学习算法负责人提供适用于当前配置的独立算法及相位合同，环境补可读状态；缺项影响教师、学生及生成策略验收。
  - scenario: S-OPEN-DFT
    outcome: "复位绑值、测试并发、宏和恢复协议"
    status: gap
    reason: >-
      平台、父级及 SRAM/DFT 负责人交付当前配置的绑定和测试协议；缺项影响复位缺行以及并发合法性。
  - scenario: S-OPEN-PROV
    outcome: "供给件至当前父级实例和原生包的完整证据链"
    status: gap
    reason: >-
      基线操作者提供父级接线、生成选项及独立复建回执，验证侧绑定实际构建；缺项影响当前集成基线可复建性。
  - scenario: S-OPEN-ORACLE
    outcome: "独立算法确认和 checker 区分性验证"
    status: gap
    reason: >-
      设计与验证负责人提供适用于当前配置的独立合同或参考模型并安排复验；缺项影响试验结果的功能正确性结论。
scenarios:
  - id: S-TRAIN-ACCEPT
    requirement: P-INGRESS
    checkpoints: [C-TRAIN-FIRE]
    stimulus: >-
      扫尾后，L2 训练源在 io_train_valid 和 io_train_bits_{tag,set,needT,source} 上送两笔不同的对齐块，受阻时保持该组字段至接受。先给一个 valid=0 的空闲沿，再用 io_req_ready、已生成的待发项或已证实的学习忙建立 valid=1、ready=0，随后释放阻塞。
    expected: >-
      以同一份上升沿前快照比较 valid=0、有效受阻和有效获准三种结果。只有 valid 与 ready 同为 1 才在 E 登记一个新身份；把 valid 单独作接受会使受阻段重复记账。
    oracle: >-
      握手事件账本（O1），由顶层采样定义接收身份；对 ready 的因果和扇出另取证。
    completion: >-
      每笔以第一次实际接受结清。解除激励阻塞后用预定有界窗口确认接受，超窗保留待接受身份并分诊；安静一个上升沿核对无新身份。
    status: active
  - id: S-TRAIN-FANOUT
    requirement: P-INGRESS
    checkpoints: [C-TRAIN-FIRE, C-TRAIN-FANOUT]
    stimulus: >-
      用连续已接受 TRAIN 建立历史满和生成两级均占用，另从复位扫写和学生忙形成不同轨迹。在 E 比较相同 TRAIN 有效下三路分别受阻或放行；RRT 读拒与满历史放在不同对照。
    expected: >-
      暂定同沿一笔实收可有教师测试发出、学生查询接受和历史插入尝试，但满队无实际落槽，扫写可拒物理读。沿前采 s0_fire、三个许可、测试 valid、queryReq valid/ready、历史 io_in_valid，沿后采槽及指针；把拒绝当作未发或把尝试当作写均改变计数。
    oracle: >-
      输入身份的事件守恒（O1）。三路布线、许可及复位期的可达性仅按原稿 106–121 和设计 C-TRAIN-FANOUT 刻画。
    completion: >-
      按受阻/接受的 E 当沿及沿后一次快照核每条去向，旧身份保持至恢复；所需前态或观察缺失时留缺口。
    status: active
    reason: >-
      真实执行范围为三路同沿资格、历史落槽/满丢和扫写拒读。上游须确认启动期发射和三路许可的生产政策。
  - id: S-GEN-PAGE
    requirement: P-GENERATE
    checkpoints: [C-GEN-ADDR]
    stimulus: >-
      控制端稳定开启 io_enable 且反馈非零，消费者持续给 io_req_ready=1。复位和 TRAIN 历史建立可辨的偏移 d。固定其他资格和属性，分别在 4 KiB 页边两侧给 L2 训练地址；例如 d=+2 用页内块 61/62，d=−2 用 2/1。偏移需由真实历史建立；用沿前只读值作输入时仅验证局部地址变换。 在可达时补 d=0、+63 的块 0/1 及 d=−64 的全页跨页，最小地址下溢和最大地址上溢单列为端点政策缺口。
    expected: >-
      对接受块计算有符号位移与新旧页号，页内边界分别得到块 63/0，紧邻的跨页项在 E 后无生成资格。把偏移当无符号会错判负偏移页内样本，错一块的页比较会颠倒临界之一。比较 E 后候选和后续有效 REQ 的地址与属性。
    oracle: >-
      整数加法、按 64 B/4 KiB 换算（O2）；页限制及 48 位模域来自原稿 122–136 的候选合同。偏移正确性归 C-GEN-GATE 和 OPEN-LEARN。
    completion: >-
      每对从空生成项和空槽开始；E 后归为登记或抑制，允许项最早 E+1 交接；停止输入并保持 ready，单笔在 E+1 至 E+3 对账一次或零次。内部生成抑制须有资格或消除其他原因的轨迹。
    status: active
  - id: S-GEN-GATE
    requirement: P-GENERATE
    checkpoints: [C-GEN-GATE]
    stimulus: >-
      从复位及真实学习相位建立教师禁用、学生选择和沿前置信 13/14。定向找相位脉冲上旧值 13 且更新后 15、同页 TRAIN 被接受；配沿前 14 与无脉冲的同页训练。另一对须让教师和学生给出不同且可辨偏移。
    expected: >-
      按候选规则，学生选择有效时优先学生，旧置信 13 可登记、14 抑制；若脉冲沿禁用且旧值 13，同沿仍可用旧值而沿后变 15。比较沿前 issueGate_conf、选择与旧公开禁用及沿后置信、s1_req_valid；提前采用新值会把 13 对照压掉。
    oracle: >-
      阈值、饱和、选择和相位规则仅为实现刻画（O3），需要独立学习政策。
    completion: >-
      当取得可达历史时按脉冲沿前后比较；每个有效登记归入槽交接义务，每个抑制沿无新有效项。不用强制内部状态建立阈值。
    status: active
    reason: >-
      真实执行范围为教师/学生选择优先级及候选置信 13/14。T+1 仍比较旧公开状态对置信的影响。同沿实收 TRAIN 需要教师和学生同时许可，现闭包在发布脉冲时均关闭。生产阈值与确认政策由 OPEN-LEARN 承接。
  - id: S-GEN-OWN
    requirement: P-GENERATE
    checkpoints: [C-GEN-OWN]
    stimulus: >-
      门开，从 TRAIN 形成旧候选并用 io_req_ready=0 填满槽，使生成项等待。比较旧项仅被槽接收与旧项被接收同沿实收新 TRAIN。新旧源、地址可区分。
    expected: >-
      沿前取 s1_req_valid、槽 enq_ready、s0_fire 及载荷，沿后取生成项。等待时旧项稳定；旧项移交一次后清除，若同沿有新接受则可换成新项。提前覆盖会丢旧项，被移交后不清会重复。
    oracle: >-
      输入身份守恒（O1）；具体生成项替换规则按原稿 132–136 暂定。
    completion: >-
      逐个 E 区分等待、移入槽和登记新项，最后停止 TRAIN 并保持 ready 检查足以排两级的 3 沿；无内部观察仅可判可见身份。
    status: active
  - id: S-REQ-SLOT
    requirement: P-RETIRE
    checkpoints: [C-REQ-SLOT]
    stimulus: >-
      发送全程开启，L2 训练源分别从空路径建立一笔及两笔可确认有资格的候选。消费者在第一组持续 ready，第二组用 io_req_ready=0 形成至少两个上升沿有效等待及槽占用，然后持续 ready。
    expected: >-
      空路径可在接受 TRAIN 后首个可用上升沿交接；阻塞期间有效 REQ 保持全字段并且无握手；准许后按身份顺序各交接一次。用旧项 A、等待项 B 区分覆盖 A、重复 A 和 B 越序。槽已满且上下两级都有项时，满槽消费沿不可同时接收替换，内部检查另列。
    oracle: >-
      输入身份 FIFO 和等待稳定性（O1），适用原稿 138–152 的稳态开门候选规则；槽细节归 C-REQ-SLOT。
    completion: >-
      停止 TRAIN 后，确认两级待发已建立再给 3 个连续 ready 上升沿核对全部待发，接着 2 个安静沿检查多发；若候选资格无证据不以沉默判结清。
    status: active
  - id: S-REQ-MASK
    requirement: P-RETIRE
    checkpoints: [C-REQ-MASK]
    stimulus: >-
      待接口批准后从不同 TRAIN 建立已确认候选和满槽，按允许边界改变 io_enable 或 io_fdbkDegree。仅改变关门期间 io_req_ready=0/1 的配对复用同一历史，重开前停止 TRAIN；空槽穿透另配。
    expected: >-
      落在关闭窗口的沿即使 ready 高也不能计外部握手。闭包候选轨迹为 ready 高可内部消费，ready 低的已存项保留并可再曝光；把屏蔽等价为冻结会让本应已内部消费的身份重开后出现。并采槽 deq 和 REQ 决定两账的终态。
    oracle: >-
      外部握手定义（O1）；屏蔽消费政策只由实现和原稿 144–150 暗示，生产合法性待 OPEN-HANDSHAKE。
    completion: >-
      每笔记录内部消费、保留再交接或复位撤销；待合同给出终态后用重开持续 ready 的有限排空窗及无额外响应哨兵沿核对。
    status: deferred
    reason: >-
      接口负责人须提供切换/撤回规则及终态，验证环境须确认内部 deq 观察。
  - id: S-REQ-FIELDS
    requirement: P-RETIRE
    checkpoints: [C-REQ-FIELDS]
    stimulus: >-
      在稳态开门下提交两笔已证实会产生同页候选的 TRAIN，地址让 tag/set 各位域可区分，needT 为 0/1 且 source 不同；消费者分别从空槽和存槽接收。
    expected: >-
      每个 REQ 实收沿比较 io_req_bits_{tag,set,vaddr,needT,source,pfSource,cdpPfDepth} 全宽 32/10/44/1/8/5/2。地址由已接受块与已确定偏移计算，needT/source 由输入身份提供；闭包外露常量期望为 0/9/0。不比较无效字段；错接上一笔、少比高位或地址字段串接不能通过所选对照。
    oracle: >-
      输入身份与地址算术（O1、O2）；常量取设计 P-RETIRE 和原稿 138–152 的闭包候选固定值，消费者语义仍由 OPEN-FIELDS 承接。
    completion: >-
      每个有效候选在稳态 ready 排空窗由一次实收的七字段结清，最后加 2 个安静沿；REQ 交接终止本层义务。
    status: active
  - id: S-CTRL-SEND
    requirement: P-CFG
    checkpoints: [C-CTRL-SEND]
    stimulus: >-
      配置源按独立复位历史分别稳定驱动 io_enable=1 且 io_fdbkDegree=0/1/2/3，再以 io_enable=0、反馈非零作对照。每组提交相同的候选合资格 TRAIN，REQ 消费者持续给 ready；动态关门由 S-REQ-MASK 承接。
    expected: >-
      在各组核对 TRAIN 实收与顶层发布。闭包预期 enable=1 时反馈 0 无可见有效，1/2/3 同类；enable=0 也无可见有效，训练仍可接受。若误将反馈低位作布尔门，2 会错误抑制；若错把发送关闭当 TRAIN 禁止，受控空闲资源下不会实收。反馈 0 是否仍登记候选须采 E 后 s1_req_valid 和三条学习副路。
    oracle: >-
      外部采样 O1，生成沿与 REQ 组合门的具体布尔政策为 O3（原稿 118、134、150）；寄存器编程域仍 OPEN。
    completion: >-
      每组用相同上电前态和输入，计 E 的接受与 E+1 至 E+3 开门交接或抑制；先核对正常组有实际候选，内部判断在 E 及 E 后结清。
    status: active
  - id: S-CTRL-DELAY
    requirement: P-CFG
    checkpoints: [C-CTRL-DELAY]
    stimulus: >-
      配置源在实际尾槽插入的前后驱动 io_pfCtrlOfDelayLatency=0、1、1023。先从空历史形成确定落槽和尾旧计数为零的样本，再让前一项尚未成熟时更新配置；尾槽非空或满的切换仅在真实可达时列入。
    expected: >-
      沿前采实际插入与尾计数，沿后比较装载，预期 0→300、1→1、1023→1023。切换只改随后装载，不改既有倒计时；1 与 0 的首个成熟沿可区分把 0 当立即成熟和把新配置写入旧槽。
    oracle: >-
      从真实装载沿计时（O4）；零映射及装载谓词取原稿 166、378–380 和设计 C-CTRL-DELAY 的候选规则。
    completion: >-
      从 E 按参考 L 比较 E+L 的成熟，若有已建立的空闲写时隙则核对首个合资格接受沿；逐插入对账，没看到实际装载不判。
    status: active
    reason: >-
      真实执行范围为配置 0、1、1023 实际尾槽装载及旧倒计时独立。配置负责人仍须确认寄存器的生产切换窗和独立缺省政策。
  - id: S-HIST-FIFO
    requirement: P-HISTORY
    checkpoints: [C-HIST-FIFO]
    stimulus: >-
      关闭接管及 hold，配置长延迟，用实收 TRAIN 的不同块地址建立 15、16 项及头尾回绕。等待头成熟后，从实收轨迹找到与 RRT 写接受同沿的插入尝试，另做仅有 15 项时的同沿插入。
    expected: >-
      沿前采 head/tail、valids_15、io_in_valid 和 io_out_valid/ready，沿后检查尾指针与槽有效。在 15 项的样本新项落槽，满 16 项即便同沿弹头也丢新项；错误的先弹再判满会让后一新项出现在排空序列。
    oracle: >-
      按输入身份建容量受限 FIFO（O1、O4），满时丢弃优先级是原稿 154–169 的候选政策。
    completion: >-
      每次尝试归为入槽或满丢。提供已知写机会后逐头排空至多 16 个仍在途项，确认回绕后无幽灵项；无许可不从墙钟推定丢失。
    status: active
    reason: >-
      真实执行范围为15/16 槽、普通满丢、逐笔排空和回绕。训练发出与教师读共用资格，读有效压功能写。因此当前顶层不能同时发生满槽插入尝试及正常出队。独立历史政策由 OPEN-HISTORY 承接。
  - id: S-HIST-MATURE
    requirement: P-HISTORY
    checkpoints: [C-HIST-DELAY]
    stimulus: >-
      先以长延迟装载队头 A，再由后续实收 TRAIN 以短延迟装载 B，使后入先成熟。另一对保持同一已成熟 A，用正常 TRAIN 导出的教师读形成拒写沿，随后停止形成读争用。
    expected: >-
      按装载 E 起数，若项在队头，E+L 后可呈交，最早 E+L+1 接受。B 先成熟不能越头；拒写时 A 维持同一地址，不弹出。分别采沿前 io_out_valid/ready、物理 RW0 写与沿后头指针。按计数完成即弹出的错误在拒写沿会丢 A。
    oracle: >-
      独立逐沿计数及输入顺序（O1、O4）；成熟相位和读写许可来自原稿 154–184 的候选协议。
    completion: >-
      在控制激励停止争用后，逐个给定可写沿核对逻辑弹出与物理写一次；若持续争用由历史承接，保持未结。
    status: active
    reason: >-
      真实执行范围为实际成熟、正常读争用及年轻项先熟不越头。长期仲裁承诺及生产配置权限继续由 OPEN-HISTORY、OPEN-FIELDS 承接。
  - id: S-RRT-ARB
    requirement: P-RRT
    checkpoints: [C-RRT-ARB]
    stimulus: >-
      经实收 TRAIN 形成成熟历史写与教师读同沿 E 待发，固定写头及地址，配正常期有读/无读，再从复位建立启动尾端同样竞争。正常路径保持 BORE ack 和 hold 为 0。
    expected: >-
      采教师发出、RRT io_r_req_valid/ready、io_w_valid/ready、_resetState 及 RW0_{en,wmode,addr}。正常冲突沿读优先，退避的写随后可接受；扫写沿教师测试可发，功能读写均无接受。误让写优先会先改写行；以 read ready 才压写会混淆启动竞争。
    oracle: >-
      单口互斥与逐事件账本（O1、O4）；读有效优先及启动行为取原稿 170–184 的候选政策。
    completion: >-
      当沿匹配至多一次物理操作，第一可用后续写沿核退避项一次且地址不变；扫写末沿和首个释放后的功能接受分别归账。
    status: active
    reason: >-
      真实执行范围为常态读优先和扫写期拒绝功能物理访问。启动期生产发射许可和仲裁政策继续由 OPEN-HISTORY 承接。
  - id: S-RRT-MATCH
    requirement: P-RRT
    checkpoints: [C-RRT-MATCH, C-RRT-RETURN]
    stimulus: >-
      从复位扫尾后，以实收 TRAIN、历史成熟写入已知有效字，经真实教师请求试原地址。以已减偏移后的地址为基准，翻转 bit 14 与 bit 6 得同索引异标签，另只翻 bit 26 得截断别名；分别比较从未写的无效行。不能从顶层建立的组合留待可达性证明。
    expected: >-
      用已写字账和整数块坐标比较 hit/ptr。E 采接受的 48 位地址、7 位候选偏移和 6 位 ptr；E+1 后比较 io_r_resp_{valid,bits_hit,bits_ptr}。原字与截断别名按候选规则 hit，异标签与无效字 miss；只比索引会误命中异标签，比全地址会错拒截断别名。 低 26 位地址先减块偏移的字节量，行号取 [13:6] XOR [21:14]，标签取 [25:14]；参考 word 从功能写账生成。
    oracle: >-
      输入写字账、独立地址运算（O2、O4）。低 26 位、哈希和截断政策取原稿 170–184 与设计 C-RRT-MATCH 的候选规则，需独立裁定。
    completion: >-
      每次实收读在 E+1 比较匹配与指针，最早 E+2 的消费单独结清，拒读无响应义务。
    status: active
    reason: >-
      真实执行范围为命中、异标签、无效和截断别名正反对照。独立地址别名规则及生产地址域继续由 OPEN-HISTORY、OPEN-FIELDS 承接。
  - id: S-RRT-PHASE
    requirement: P-RRT
    checkpoints: [C-RRT-RETURN]
    stimulus: >-
      复位后用历史建立相邻两笔指针和 hit 不同的教师读，定向使其中一笔接近阶段切换。另比较 E 未获接受的启动发出，或时序确认后复位断言使在途读无效。
    expected: >-
      在 E 采读接受和实际行，在 E+1 后采 s2_valid/hit/ptr，在 E+2 沿前采教师 state 和评分资格、沿后核分数；拒读不应隐式重试，miss 不应改分。将发出等同消费或以响应当沿 ptr 会在两笔不同指针时错账。迟到 hit 的相位归属待裁定。
    oracle: >-
      读、回送和消费身份账本（O1、O4）；E+1/E+2 相位候选来自设计 C-RRT-RETURN，不足以决定跨相位政策。
    completion: >-
      每次发出分别标拒绝或接受。已接受读在规定两级相位核返回与实际消费/抑制；若复位或跨相位终态未裁定，继续开放。
    status: active
    reason: >-
      真实执行范围为读拒绝、实际消费、迟到命中和新旧代际复位隔离。迟到与已接受未返回操作的生产处置由 OPEN-HISTORY、OPEN-HANDSHAKE 承接。
  - id: S-TEACH-ROUND
    requirement: P-TEACHER
    checkpoints: [C-TEACH-ROUND]
    stimulus: >-
      从已知复位启动给稳定的 L2 TRAIN；比较扫写读拒时的一次真实测试发出和正常可读时的一次发出，再收集一轮有效发出及包含 49/50 轮数边界的可达历史。
    expected: >-
      采发出沿 io_test_req_valid 和 ptr/testOffset，沿后比 ptr、round。按候选轮表索引 0–36，36 后回 0 且增轮；有发出即推进。配合一个无发出的上升沿区别每个时钟推进，扫写中仅被拒的读区别以 ready 推进。
    oracle: >-
      实际测试发出次数构成独立模 37 序列（O1、O5）；具体轮表、顺序和长度是当前候选，未证实策略。
    completion: >-
      由首个发出起比较 37 次有效发出并看到第一次回绕；轮阈值样本以实际完整轮数计，不以固定墙钟周期代替。
    status: active
    reason: >-
      真实执行范围为拒读仍推进、37 候选完整扫描及轮 49/50。候选表与启动许可由 OPEN-LEARN、OPEN-HISTORY 承接。
  - id: S-TEACH-SCORE
    requirement: P-TEACHER
    checkpoints: [C-TEACH-SCORE]
    stimulus: >-
      用可区分 RRT 写读历史累计两个不同候选 A/B。安排评分态 A=1 胜出后 B 首次命中成 1 的并列，再一条 B 命中成 2；另在相位末沿形成 30→31 或轮 49/50 的阈值对，并配 miss、无有效响应及迟到响应。
    expected: >-
      沿前采评分 state、respHit、ptr、当前分数及轮数，沿后比较分数、winner 和 phaseEndPulse。候选规则只计实际有效评分命中，严格更高才改胜者，31 饱和或沿前轮数>49 提交；末次新胜者可进入本次提交。两次 B 的结果区分 >= 比较和遗漏末次消费。
    oracle: >-
      按响应身份对实际消费做独立计数和比较（O1、O5）；饱和、阈值、并列及末拍归属是原稿 186–201 的候选规则。
    completion: >-
      命中在该沿后结清计分，提交关联同一相位身份和胜者，后续公开边界按 S-TEACH-PUBLISH。
    status: active
    reason: >-
      真实执行范围为并列保留、严格超越、31 分提前提交、末次换胜者。独立打分政策由 OPEN-LEARN 承接。
  - id: S-TEACH-PUBLISH
    requirement: P-TEACHER
    checkpoints: [C-TEACH-PUBLISH]
    stimulus: >-
      用两条可达 TRAIN 轨迹触发有分和无分相位结束。测试选取旧公开偏移/禁用与提交值不同的相位，并在公开切换前后送有区分力的同页训练。
    expected: >-
      T 后采 phaseBestOffset、phaseIssueEnable 与单拍 phaseEndPulse；T+1 沿前比较学生输入及旧公开禁用，沿后比较公开结果。候选规则无分不发新许可，置信同沿取旧公开禁用。错误在 T 早发布或在 T+1 用新禁用会改变对应候选或置信。
    oracle: >-
      相位事件与身份账（O1、O5）；明确的旧值、发布延迟和分数资格来自设计 C-TEACH-PUBLISH，属闭包刻画。
    completion: >-
      每个 T 在 T+1 核对公开结果与学生捕获，在 T+2 核对同身份学生选用；脉冲计一拍，无缺失或重复提交。
    status: active
    reason: >-
      真实执行范围为有分/零分提交、下一沿公开更新及学生再下一沿选择。独立发布与相位政策由 OPEN-LEARN 承接。
  - id: S-STUD-QUERY
    requirement: P-STUDENT
    checkpoints: [C-STUD-QUERY]
    stimulus: >-
      用真实候选注入和接受 TRAIN 的有效更新历史，在不同 bank、行及位上形成可辨字；再由训练源分别查询已命中位、同一行相邻未置位和逻辑无效行。定向找合格响应计数边界 2047/0，排除清理窗口。
    expected: >-
      E 采 queryReq 握手、行位哈希和各 bank 实读，E+1 沿采 queryResp_valid/bits、槽有效和实际计数。11 位坐标高 5 位选行、低 6 位选位。有效消费的全 miss 也使训练数加一，只有有效槽命中才加覆盖；把 ANY-hit 作分母许可或交换行位会在配对中不同。 覆盖物理行 0/31 和位 0/63，训练地址按 [16:6] XOR [27:17] 映射。
    oracle: >-
      已知输入更新历史建立 bank 位图，逐响应计数（O4、O5）；哈希及 11 位回绕规则来自设计 C-STUD-QUERY，缺独立算法。
    completion: >-
      每笔实收查询在 E+1 对账响应和消费或者有证据的抑制，观察计数沿后一次，清理边界另查。
    status: active
    reason: >-
      真实执行范围为八 bank 的实际命中、全 miss 消费与无效行屏蔽。当前教师相位最多 1851 次训练，无法在单相位生成 2048 次消费。独立回绕政策及允许单测的接口由 OPEN-LEARN 承接。
  - id: S-STUD-UPDATE
    requirement: P-STUDENT
    checkpoints: [C-STUD-UPDATE]
    stimulus: >-
      从实收 TRAIN 形成池无候选或预测跨页的空更新，并与同页有效候选做配对。对同一 bank/行先置位 a，再预测命中 b，预先区分行逻辑无效与有效；E+1/E+2 期间再比较 TRAIN valid=1 的受阻与 valid=0、更新级空闲。
    expected: >-
      跟踪 E 捕获、E+1 命令、E+2 物理写、掩码和行有效。无候选/跨页八路不得实写；空更新仍可能占用、令有 valid 的 TRAIN 无 ready，须观察清理低和八路命令低。逻辑无效行首写只留 a，有效行次写 a 和 b 都保留；误作整字覆盖会在次写丢 a。
    oracle: >-
      用更新地址和输入位构造期望掩码/字（O2、O4）；预测、占用及首次写策略为设计 C-STUD-UPDATE 的候选规则。
    completion: >-
      每笔 E 开启的更新在 E+2 对账实写或无操作、阶段释放；有读回则按独立参考字比较，行有效仅作逻辑证据。
    status: active
    reason: >-
      真实执行范围为首写清行、同一行次写保留、无候选和跨页阻塞。独立预测策略和生产取消语义由 OPEN-LEARN 承接。
  - id: S-STUD-RANK
    requirement: P-STUDENT
    checkpoints: [C-STUD-RANK]
    stimulus: >-
      用有区别的候选池及查询消费形成有效/无效、覆盖、带符号置信、绝对偏移和符号偏移对。定向在其余较高优先级量相同时比较 +2/−2、−1/+1 的置信，及 T 末响应只改变一个候选覆盖从而翻转排名的样本。
    expected: >-
      按设计 C-STUD-RANK 暂定次序比较 best（覆盖、置信降序，绝对偏移、偏移升序）、worst（四项升序）和 victim（置信、上一相位覆盖升序，绝对偏移降序，偏移升序）；有效优先。完全相等时仅刻画比较节点取右。比较 T−1 沿前排序输入、T 的末响应和 T+1 捕获的索引与较新计数。错用无符号置信或同代排序会在正负值及末响应对照中给出不同索引。
    oracle: >-
      独立元组排序和沿前输入快照（O5）；键次序、全等择右和代际源自设计跨实例追溯，均待独立合同确认。
    completion: >-
      每相位在 T+1 结清索引、分母和槽覆盖的各自身份和历史，T+2 的选择单独判断；索引自身无有效语义。
    status: active
    reason: >-
      真实执行范围为已建立现态下的 best/worst/victim、带符号比较与末响应相位。排序键、旧代际及选择策略仍由 OPEN-LEARN 承接。
  - id: S-STUD-SELECT
    requirement: P-STUDENT
    checkpoints: [C-STUD-SELECT]
    stimulus: >-
      从真实相位形成空池、已有匹配、最低空槽和满池。令某旧有效候选覆盖为 0，用已消费响应数 31/32 做阈值对；匹配与无匹配、允许与禁止教师注入分别配对，选新偏移与旧候选不同的相位，并在 T+1/T+2 留合格查询或更新以查清理。
    expected: >-
      T+1 比较捕获的匹配/空槽/victim/分母及教师结果；T+2 前后比较旧池选择与新池注入、置信、逻辑行有效和物理写。31/32 的参考阈值 0/1 对覆盖 0 分别开/关，空旧槽仍禁用。匹配不重复注入，最低空槽或 victim 接收，不能同沿用新注入做选择。清理压查询、更新及消费并清行有效，无 RAM 扫写。
    oracle: >-
      独立整数阈值、输入响应计数和旧池账（O4、O5）；注入、保留上一相位覆盖及清理策略取设计 C-STUD-SELECT 的候选规则。
    completion: >-
      T+1/T+2 逐相位对账旧槽选择、替换及存续者覆盖迁移，确认注入槽上一相位覆盖清零；同沿核禁消费、禁扫写及清理后首个新有效查询。
    status: active
    reason: >-
      真实执行范围为首空槽/匹配/满池替换、旧池选择和清理。32 门槛对照要求相位分母 31/32。顶层每笔实收训练同时推进教师轮询和一个学生查询。31 分最快需要 1111 次测试发出，轮上限也不能在 32 次内提交。需要独立阈值合同及有权限的学生子模块入口。
  - id: S-RESET-EPOCH
    requirement: P-RESET
    checkpoints: [C-RESET-STATE]
    stimulus: >-
      平台在时钟低电平预留传播窗口断言高有效 reset，功能测试关闭接管/hold。成对从空闲和已见有效 REQ 等待、候选及槽均占用的轨迹断言；历史或学生响应在途另建。旧与新 TRAIN 选择可区分载荷。
    expected: >-
      断言传播后且下一上升沿前，旧有效 REQ 应撤销；释放并等待正常扫尾，在无 TRAIN 的观察窗不得交接旧身份，随后按真实新接受记新代际。把 reset 只作同步生效会在第一时钟沿前留下旧有效；无效 payload 和 BORE rdata 无清零义务。内部资格和教师/学生复位初值单取证。 若可读，再比较教师公开 +2/禁用 0、学生 +1 且禁用、置信 0、生成和相关响应无有效；公开教师结果离开复位后可能更新，初值只在复位传播后比较。
    oracle: >-
      按驱动 reset 时刻及实收输入建复位代际（O1），候选撤销及初值依据为原稿 218–232、713–717 的闭包刻画。
    completion: >-
      断言后在下一沿前取一次稳定快照，释放后收集 256 个扫写沿，再以至少 3 个 ready 安静沿查无旧项。后续新训练记独立身份；不要求第一笔必有请求。
    status: active
  - id: S-RESET-SWEEP
    requirement: P-RESET
    checkpoints: [C-RESET-SWEEP]
    stimulus: >-
      在已扫尾、功能静默且无复位时，测试控制者按隔离 BORE 整字写预置 RRT 的已知非零第 0/255 行和内部行，并预置不同学生 bank 字。平台关闭所有 BORE ack、ram_hold，断言 reset 跨至少一个上升沿后释放，期间无 TRAIN；扫尾后分离读回。
    expected: >-
      保持期上升沿行 0 可物理零写；释放第 k=1…256 沿应清行 k−1，随后停止清写。独立读回比对 RRT 全部 256 行为零及学生已预置字保持。第 255 行的非零预置可辨最后一行漏写；保持期若已清第 0 行，终值无法判释放首沿是否实际写第 0 行。逐沿用 _resetState、_resetSet 和 RW0_{en,wmode,addr,wdata} 区分保持期行 0、释放首沿行 0、末沿行 255 和扫尾后停止写，学生行有效清除及无扫写另取证。
    oracle: >-
      由 reset 释放沿独立生成行序列与零字，按输入写账比较（O4、O6）；扫写长度、学生 RAM 保留源自原稿 218–232、713–717 及 C-RESET-SWEEP。
    completion: >-
      计保持期及释放后 256 沿，再用下一沿确认无扫写，随后各个受控读触发按 E+1 结清。读回只证明终值；TRAIN ready 不是扫写 done。
    status: active
  - id: S-RESET-HOLD
    requirement: P-RESET
    checkpoints: [C-RESET-SWEEP]
    stimulus: >-
      复用两次预置相同的隔离 BORE 写，在 RRT 行 127/128/129 放入 0x113、0x1357、0x357，读回预置成立后关 ack。平台相同地断言和释放 reset。控制组 hold 始终低，试验组只在释放第 129 个上升沿 E 拉高 sigFromSrams_bore_ram_hold，其前后沿均为 0；停止 TRAIN，扫尾后读三行。
    expected: >-
      E 沿前 _resetSet=128 且扫写活跃，控制组实际写零，试验组沿前 RW0 无写（在本隔离条件下 RW0_en=0、RW0_wmode=0），E 沿后索引照常变 129。E+1 随即零写 129；127 也应清。控制组最终字为 0/0/0，hold 组为 0/0x1357/0；暂停/补写的替代规则都会改变索引轨迹或把 128 清掉，误抑制相邻沿会残留邻字。
    oracle: >-
      原稿 228、716–717 及 SRAMTemplate_308.sv:89–108,143–159 界定供给闭包的候选时序；独立计边沿和预置地址字账（O4、O6），不读 DUT 状态作答案。
    completion: >-
      从释放第 128、129、130 沿分别核查邻行和目标，同两组观察到第 256 沿及下一安静沿，再以受控 E+1 回读三行，证明在该窗口无补写。单沿物理缺写及索引推进须分别取得探针证据。
    status: active
  - id: S-DFT-SELECT
    requirement: P-DFT
    checkpoints: [C-DFT-SELECT]
    stimulus: >-
      扫尾后关 TRAIN，保持九组无先前读在途。测试端用 BORE 隔离写预置同号行和邻行，九组各用不同字并串行轮选 ack。设置 addr 与 addr_rd 指向不同低位行。选中和未选中分别对相同测试读使能脉冲；恢复功能先关 ack 再由实收 TRAIN 建立读。 未选组先用独立读建立一个不同的旧 rdata，以便未选误触发也可分辨；其他辅助位保持固定，切换其值的结论另留缺口。
    expected: >-
      所选组由 addr_rd 低位取行，未选的测试 re 在功能静默时无读回更新，其他组保留先前已知返回。典型对照为 RRT 低位 0x23、学生低位 0x13，另以 0x123/0x33 翻被裁高位观察候选别名；错误选用 addr 或错连 bank 会返回不同预置字。账本区分功能就绪与阵列来源。
    oracle: >-
      隔离输入及预置字账（O6）；九组绑定、位宽和地址选择是设计 C-DFT-SELECT 及原稿 234–246 的闭包刻画，父级合法域待定。
    completion: >-
      每组在 E 单周期读触发、E+1 比字，未选控制含无功能读的同长度窗。关 ack 后以一个有证据的功能读核恢复，必要时读取实际阵列源。
    status: active
  - id: S-DFT-WRITE
    requirement: P-DFT
    checkpoints: [C-DFT-WRITE]
    stimulus: >-
      扫尾且 TRAIN 静默，测试端用分离写/读建立目标、邻行及其他 bank 字。每次仅选目标组 ack=1、re=0、we 单沿；RRT 对比 wmask/selectedOH 为 0 或 1。学生先写全掩码建立字，再比较部分、全零、selectedOH=0 和单次 hold，其他条件固定。
    expected: >-
      RRT 用 0x1357→0x0A6C 验整字，测试掩码低或选通低均不改变该闭包的整字写。学生例如旧低字节 0x5A，新 0xC3，掩码低字节 0x0F，则写后低字节 0x53，其他位保留；零掩码、选通低或 hold 保留原字。全覆盖错误得到 0xC3；看到模板地址登记也不能计作位写。
    oracle: >-
      由驱动载荷和已知旧字逐位合并（O6），字宽、RRT 整字、学生选通和 hold 为原稿 236–246 和设计 C-DFT-WRITE 的闭包条件。
    completion: >-
      每次写后发单独读，在触发 E+1 比目标与邻行、核隔离的 bank 不变。物理写窗口另核沿上使能、模式与掩码，有效数据和地址分开记。
    status: active
  - id: S-DFT-READ
    requirement: P-DFT
    checkpoints: [C-DFT-READ]
    stimulus: >-
      完成扫尾并保持功能静默，分离写和读预置 A/B 两行不同字，并先确定当前 rdata=A。选中后在 E 单周期 re=1、we=0 读 B，hold=0/1 各一组。仅写 对照在上次 E+1 已结清且无任何读触发时脉冲 we，写入与 A 不同的字。未选功能读用可证历史另建。 每条对照先重建已知旧 rdata=A。
    expected: >-
      读 E 记实际触发和地址，E 后 rdata 仍为 A，E+1 后切为 B，hold 组相同。仅写无先前读在途时，E 与 E+1 后读回保持 A。比较实际 13 位/64 位，选择 A/B 不同以拒绝早一拍、迟一拍、hold 同时压读或把写当读的错误。ack=0 的功能读如实际触发，同按 E+1 处理。
    oracle: >-
      已知预置字与延迟账（O6）。E+1 条款来自原稿 240、725–729 与设计 C-DFT-READ，读触发和回读相位是当前闭包候选规则。
    completion: >-
      每次 E 后及 E+1 后分别比较，E+2 安静沿检查保持。不等待读回 valid 或握手，复位打断样本单列。
    status: active
  - id: S-DFT-READWRITE
    requirement: P-DFT
    checkpoints: [C-DFT-WRITE, C-DFT-READ]
    stimulus: >-
      使用与 S-DFT-READ 相同隔离前态及已读证实的目标旧字，先核无在途读。父级许可并能见物理读写后在 E 驱动选中 ack=1、re=we=1，保持行地址已知并且 E 至 E+1 无复位。配对用仅读、hold 抑制写或学生零掩码；非选 bank 保持静默。
    expected: >-
      先核 E 的实际写模式与位掩码。若读触发且 E 有有效物理写，则 E+1 后与 E 后参考字相等：RRT 用 13 位写入字，学生以 (old & ~M) | (wdata & M) 按 64 位求值，M 为获准写的测试掩码。选旧低字节 0x5A/新 0xC3/M=0x0F 时应回 0x53，能区分旧字 0x5A 与误整写 0xC3；hold 或零掩码若仍实触发读则回旧字。E+1 采之前另核 E 后没有提前更新至预期新字。
    oracle: >-
      输入参考字与掩码算式（O6），原稿 240、725–729 及 SRAMTemplate_308.sv:89–114、SRAMTemplate_309.sv:87–103 解读为条件性的闭包行为，不能裁定父级并发合法性。
    completion: >-
      E 记实触发与写资格，E+1 后比较返回并以随后分离读回检查邻行不变。E 有触发而无实写时比较旧字；E 无触发且无前次读在途时比较返回保持。复位中断单列，未知实际事件时保留缺口。
    status: deferred
    reason: >-
      父级及 SRAM/DFT 负责人确认并发合法性，环境须有实际触发、写、掩码观察。此前保留条件预期，禁止用同沿闭包表征替代集成验收。
  - id: S-REQ-DOWNSTREAM
    requirement: P-RETIRE
    checkpoints: [C-REQ-FIELDS]
    stimulus: >-
      本闭包止于 io_req_valid && io_req_ready 的真实交接沿；集成环境另从父级仲裁及缓存端发起下游监测。
    expected: >-
      取数、缓存填充、错误或重放响应及预取性能由真实下游消费者合同判断。
    oracle: >-
      设计规格的本层责任以及导出端口清单（O1）。
    completion: >-
      本层按外部 REQ 握手结清；父级集成回归按自己的响应端口和合同结清。
    status: out-of-domain
    reason: >-
      顶层无下游返回、flush 或 replay 端口；父级仲裁、缓存消费者及集成验证承接。
  - id: S-OPEN-HS
    requirement: OPEN-HANDSHAKE
    checkpoints: [C-OPEN-HS]
    stimulus: >-
      待接口合同确认后，由当前 TRAIN 生产者在 valid=1、ready=0 连续等待中保持或按批准窗撤回；由消费者切换 io_req_ready，配置端切 io_enable/反馈；用相同可辨候选在开门、关门且 ready 高/低、复位撤销配对。
    expected: >-
      对实际 TRAIN/REQ 握手、槽 enq/deq 与复位代际逐身份比较，核对持续等待、内部消费、再曝光或取消和禁止副作用；关门的无外部握手只记外部结果。
    oracle: >-
      当前握手账本（O1）可复用；合法保持、关门/复位终态和公平上限缺当前上下游接口规范。
    completion: >-
      接口负责人提供保持、撤回、动态门控和公平合同后，按批准窗口跑满槽同沿释放及关门对照，为每笔给唯一终态。
    status: deferred
    reason: >-
      上下游接口负责人负责当前合法域、终态与上限，验证环境负责槽事件探针；缺项影响生产握手、缓冲和复位撤销验收。
  - id: S-OPEN-FIELDS
    requirement: OPEN-FIELDS
    checkpoints: [C-OPEN-FIELDS]
    stimulus: >-
      取得当前地址、属性和配置表后，由合法 TRAIN 源在页两端发正负偏移对、needT/source 属性对；配置源在生成、发布和历史装载各允许窗给 io_enable、反馈及延迟端点。
    expected: >-
      比较接收沿全字段、地址重建、下游编码及供给常量/裁剪；在功能 REQ 交接验证消费者所需的地址、来源、虚地址和深度语义。
    oracle: >-
      算术 O2 可复用。缺 producer 地址域、消费者常量/编码及寄存器合法域的独立合同。
    completion: >-
      分别闭合每个有生产含义的字段与配置采样点，记录宽度损失、禁止域和应由集成层验证的字段。
    status: deferred
    reason: >-
      生产者、消费者与寄存器负责人提供编码、配置值域和时序；缺项影响当前端点、常量与地址回绕的签核。
  - id: S-OPEN-HIST
    requirement: OPEN-HISTORY
    checkpoints: [C-OPEN-HIST]
    stimulus: >-
      基于当前复位和实收 TRAIN 到达 15/16 槽、满同沿释放、成熟与教师读同沿、启动扫尾、同索引异标签以及迟到响应边界。
    expected: >-
      沿每次尝试/插入、逻辑接受、RW0 实访问、返回及教师消费判断满丢、别名、仲裁与相位归属；用同输入历史的边界对照检验错误优先级。
    oracle: >-
      历史及响应账 O4 可复用；缺独立满丢、仲裁、匹配和迟到消费规则。
    completion: >-
      取得独立规则及逐事件探针后按配对历史结清队项、读写及评分相位，登记仍无法从顶层到达的组合。
    status: deferred
    reason: >-
      历史及学习设计负责人提供策略，验证侧证明合法前态和观察；缺项影响 RRT、历史与评分关联。
  - id: S-OPEN-LEARN
    requirement: OPEN-LEARN
    checkpoints: [C-OPEN-LEARN]
    stimulus: >-
      取得独立学习规则后，用实收 TRAIN 与实际消费形成教师并列/末次胜者、置信 13/14、学生暖机、旧池替换及阈值 31/32 对。
    expected: >-
      对照 T−1 至 T+2 各相位和旧/新池，独立决定排序、计数、阈值、替换、清理及最终偏移，加入遗漏末响应或提前采用新池的错误对照。
    oracle: >-
      算术和相位输入账 O2、O5 可复用；当前资料缺独立算法及代际规则。
    completion: >-
      由算法负责人确认可达域、正确规则和有限相位义务，验证侧逐相位比较并验证错误对照被拒绝。
    status: deferred
    reason: >-
      学习算法负责人提供适用于当前配置的独立算法及相位合同，环境补可读状态；缺项影响教师、学生及生成策略验收。
  - id: S-OPEN-DFT
    requirement: OPEN-DFT
    checkpoints: [C-OPEN-DFT]
    stimulus: >-
      按确认的平台时序复位，按父级绑值调九组测试选择与 SRAM 控制；复核正常扫写、单沿抑制、实际读写、E+1 读回以及接管进退的允许窗口。
    expected: >-
      比较父级和宏连接、实际写入/抑制、历史与学生行有效、读回及功能恢复。未批准的功能/测试并发或扫写接管单独保留缺证。
    oracle: >-
      预置字比较 O6 可复用；缺父级绑值、电气时序、宏行为、并发与缺行恢复策略。
    completion: >-
      平台、父级及 SRAM/DFT 负责人核准协议后，按允许窗获得物理和顶层双证据，逐项检查 E 物理写、E+1 返回及恢复。
    status: deferred
    reason: >-
      平台、父级及 SRAM/DFT 负责人交付当前配置的绑定和测试协议；缺项影响复位缺行以及并发合法性。
  - id: S-OPEN-PROV
    requirement: OPEN-PROVENANCE
    checkpoints: [C-OPEN-PROV]
    stimulus: >-
      输入盘点已锁当前供给 19 个 RTL，后续收齐本基线真实父级实例、DefaultConfig 生成选项、独立复建回执和登记原生构建回执。
    expected: >-
      逐工件比较签名指纹、实例路径、源与构建参数，从 commit、配置、真实绑定一直绑定至实际测试包。
    oracle: >-
      已提供的派工、基线、签名清单及 UTProject 盘点（O7）只能确认供给闭包字节。
    completion: >-
      静态责任，无采样沿。收齐回执并比对全部闭包成员与真实实例后才可推广本层结果。
    status: deferred
    reason: >-
      基线操作者提供父级接线、生成选项及独立复建回执，验证侧绑定实际构建；缺项影响当前集成基线可复建性。
  - id: S-OPEN-ORACLE
    requirement: OPEN-ORACLE
    checkpoints: [C-OPEN-ORACLE]
    stimulus: >-
      将适用当前基线的独立条款或经确认模型纳入重启后的输入盘点。沿同一激励和检查路径，给各关键比较正常样本及只改变一个规则的错误参考，例如把页内末块误成跨页或把部分写当整写。
    expected: >-
      独立 expected 只读输入历史、批准的合同和约束模型。只读探针作为实际观察，用同样的接口、采样沿、字段及完成义务比较正常和错误参考，不能据 DUT 实测修改期望。
    oracle: >-
      O1 至 O6 仅支持所列局部比较。当前供给 RTL、基线／增量记录和继承派生规格均不能独立裁定功能政策。
    completion: >-
      设计与验证负责人核准独立依据后执行正常和单错误对照，记录实际 nodeid、检查结果、回执与未结义务。
    status: deferred
    reason: >-
      设计与验证负责人提供适用于当前配置的独立合同或参考模型并安排复验；缺项影响试验结果的功能正确性结论。
```


## 功能覆盖定义与监视器接入

覆盖定义在 [coverage.py](../../../manifest/p_best_offset_prefetch.json)。下表中的检查点沿用上述场景、行为矩阵和 O1 至 O6。每个正式组及其点使用 Toffee 默认权重和 100% 目标，默认一次命中即可满足单个 bin。符号偏移 × 页边、等待来源 × needT、九组 × 接管选择等高风险组合使用明确的组合 bin。没有 ignore、exclude 或目标例外。待证的正式 bin 仍留在定义中。

每个实际用例的 monitor 使用同一环境绑定的 `FunctionalCoverage`。driver 发射合法激励，monitor 观察实际相位，checker 用驱动账和场景规则独立比较并结清。用例把已比较的实际快照传给有语义的采样入口。自检使用 `capture=False`。

`Edge` 同采 TRAIN/REQ 资格、有效 REQ 七字段和稳态控制，`Snapshot.probes` 另含只读探针。复位在低电平比较断言传播前后。多拍观察关联真实上升沿及代际。去重键含覆盖组、点、代际、事件沿、BORE 组和独立观察类别。同一复位的 RRT 全行与学生字读回各有独立观察键，同一事实只采一次，键内分类不一致时报告设施错误。无效载荷、未知或未结清分支按场景保留缺口。

| 要求 / 检查点 / 场景 | 采样入口与实际相位 | bin 的区分条件与比较责任 |
| --- | --- | --- |
| P-INGRESS / C-TRAIN-FIRE / S-TRAIN-ACCEPT | `sample_train`，扫尾和进入有效场景后在 E 沿前同采 TRAIN valid、ready。 | 空闲、有效受阻、实收。O1 逐个沿给接受身份，释放阻塞并结清，不用三路内部许可填顶层计数。 |
| P-GENERATE / C-GEN-ADDR / S-GEN-PAGE | `sample_generated`，E 实收的块、实际沿前有符号偏移、沿后新登记资格。 | 按真实固定偏移取页边相邻两块，分别形成正/负 × 同页/跨页。先证明初始为空、非页资格已开，O2 对登记项地址和属性独立比较，再结清请求或抑制窗口。零偏移、−64、端点和生产可达性按场景单列。 |
| P-RETIRE / C-REQ-SLOT、C-REQ-FIELDS / S-REQ-SLOT、S-REQ-FIELDS | `sample_request` 关联实际实收、被阻和交接，`sample_ordered_drain` 记录两笔的实际顺序，`sample_full_slot_release` 比较满槽交付沿前后的存槽和候选资格。 | 空路径 E+1、连续至少两沿等待、有序两笔排空及满槽释放无同沿替换。空路径和实存路径各交叉 needT 0/1，O1/O2 比较全部有效字段与安静尾沿。 |
| P-CFG / C-CTRL-SEND / S-CTRL-SEND | `sample_send_control`，E 实收及 ready 持续为 1 的 E+1 至 E+3 同相位快照。 | 能区分反馈 0、1、2、3 和禁用且非零。比较相同前态的对照，先证明正常组有资格，开门必须交接一次，关门全窗无外部 REQ valid。O1/O3 检查顶层窗口，内部副作用另取证。 |
| P-RESET / C-RESET-STATE / S-RESET-EPOCH | `sample_reset_assertion` 采低电平传播窗，`sample_reset_qualifiers` 采同窗的候选、槽和发射资格，`sample_reset_recovery` 的 release_cycle 指释放后首个上升沿。 | 空闲、待发旧资格在下一沿前撤销、256 沿后至少 3 个 ready 安静沿及新的实际接受。O1 核对旧 UID 撤销及新代际实收。 |
| P-RESET / C-RESET-SWEEP / S-RESET-SWEEP、S-RESET-HOLD | `sample_reset_sweep` 和 `sample_reset_hold` 核已比较的 E+1 读回，`sample_physical_sweep` 使用释放首末沿以及单沿 hold 前后的实际快照。 | O4/O6 按独立计沿核 RRT 全行物理扫写和读回，观察学生写模式静默与已知字保持，核单沿跳写、邻行清除和无补写。 |
| P-DFT / C-DFT-SELECT / S-DFT-SELECT | `sample_bore_selection` 消费每 bank 的实际选中/未选配对，两次各读 E 前、E 后、E+1、E+2 稳定返回。 | RRT 和每个学生 bank 各有选中、未选 bin。O6 确认两地址及旧返回可辨，只有选中按 addr_rd 低位返回。功能静默且无前次在途，并检查其他组保持。 |
| P-DFT / C-DFT-WRITE / S-DFT-WRITE | `sample_bore_write` 关联 E 实采写命令与分离读的 E+1 比较，`sample_physical_bore_write` 采 RRT 或首个学生组的 RW0。 | 整字、部分/零掩码、选通低、hold。O6 对照目标和邻行，比较实际写模式及数据。获准并发另取证。 |
| P-DFT / C-DFT-READ / S-DFT-READ | `sample_bore_return` 使用分离命令及 E 至 E+2 返回，`sample_functional_bore_read` 关联撤去 ack 后实收 TRAIN、实际 RRT 读触发和 E+1 字。 | RRT/学生分离读、hold 仍读、仅写返回保持及撤选后的 RRT 功能读。O6 以不同的已知旧、新字区分相位错误。 |

下表给出待证定义的后续采样位置。缺合法前态、实际探针或独立政策的路径暂不接采样。七项 OPEN 由代码中的 `OPEN_CHECKPOINTS` 映射回原设计条目和对应 S-OPEN-* 场景，由场景记录独立材料、接收方和复验条件。映射是静态追溯。

| 要求 / 检查点 / 场景 | 拟采相位、实际事件及比较入口 |
| --- | --- |
| P-INGRESS / C-TRAIN-FANOUT / S-TRAIN-FANOUT | E 拉通实收 TRAIN、教师测试发出、学生接受、历史插入尝试；E 后看落槽，RRT 物理拒绝沿另记。需要分发探针并按 O1 分开三路记账。 |
| P-GENERATE / C-GEN-GATE、C-GEN-OWN / S-GEN-GATE、S-GEN-OWN | E 前旧禁用、置信与选择，E 后登记；另用 E 同采生成项、槽实际接收和新 TRAIN，E 后比较保持或替换。分别由 O3 门控对照和 O1 身份账裁定，仍需真实历史和只读探针。 |
| P-RETIRE / C-REQ-MASK / S-REQ-MASK | 关门仍内部消费或暂存后重曝需要实际 enq/deq 和公开 REQ，按 O1 逐身份跟至重开或取消，等待接口批准切换窗。 |
| P-CFG / C-CTRL-DELAY / S-CTRL-DELAY | E 实际装载与沿后尾计数，随后观察旧头和新项成熟。O4 对 0/1/1023 与旧项隔离独立计沿，缺真实装载观察和配置语义。 |
| P-HISTORY / C-HIST-FIFO、C-HIST-DELAY / S-HIST-FIFO、S-HIST-MATURE | E 前 15/16 槽、头尾、实际写争用与插入，E 后同拍释放、落槽、回绕，后续检查拒写和禁止越头。O4 逐身份核查，满丢与争用需政策和实际写观察。 |
| P-RRT / C-RRT-ARB、C-RRT-MATCH、C-RRT-RETURN / S-RRT-ARB、S-RRT-MATCH、S-RRT-PHASE | E 分逻辑请求与物理 RD/WR，E+1 取响应、E+2 核教师消费及迟到/复位过滤；O4 用已知写历史、地址对和相位判断。须证明实际行、冲突许可和响应代际。 |
| P-TEACHER / C-TEACH-ROUND、C-TEACH-SCORE、C-TEACH-PUBLISH / S-TEACH-ROUND、S-TEACH-SCORE、S-TEACH-PUBLISH | 按实际发出与轮转观察扫写拒读，沿末响应计分；T 比发布，T+1 核学生消费相位。O5 以独立候选顺序、评分和末次对照比较，需要可达历史及算法。 |
| P-STUDENT / C-STUD-QUERY、C-STUD-UPDATE / S-STUD-QUERY、S-STUD-UPDATE | E 实际查询或更新，后续分别核物理读取、返回与消费计数，以及 E+1 命令、E+2 实际位写。O4/O5 比较已知位图及每 bank、全 miss、首次、增位和忙而无写的交叉。 |
| P-STUDENT / C-STUD-RANK、C-STUD-SELECT / S-STUD-RANK、S-STUD-SELECT | T−1 捕获排序输入、T 末响应、T+1 比索引和计数代际、T+2 比旧池和注入/清理。O5 以比较键、分母边界和槽史分开裁定，保留合法暖机和可读状态缺口。 |
| P-RESET / C-RESET-STATE、C-RESET-SWEEP / S-RESET-EPOCH、S-RESET-SWEEP、S-RESET-HOLD | 需在历史、过滤响应和学生有效行真正处于在途或有效时，比较复位后的清理和新旧代际隔离。生产 hold 条件待平台合同。 |
| P-DFT / C-DFT-WRITE、C-DFT-READ / S-DFT-WRITE、S-DFT-READ、S-DFT-READWRITE | 待父级确认获准的并发与切换窗后，按 O6 对照仅读、完整写和抑制写，观察实际物理操作、邻行、终态及未结清读的复位中断。 |

签名定向覆盖是对应结清窗口的观察。使用实际偏移为前态条件的局部结果只裁定地址变换，学习算法按 OPEN-LEARN 单独追溯。功能目标与其余覆盖缺口按当前定义进入后续汇总复核。
