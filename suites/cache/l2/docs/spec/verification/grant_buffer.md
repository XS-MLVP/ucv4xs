# GrantBuffer 验证主规格

## public-9b0eeb0a5 增量合同

`DefaultConfig` · `GrantBuffer` · [来源、回归与未命中桶](../../../manifest/grant_buffer.json)

分别保留 D 队列、待 E 确认槽和 H 预取响应的边界。普通入口对应 16、16、10 项，MSHR 入口分别早一项阻塞。计数包含同一观察沿的 S2 至 S5 在途预约。A 类阻塞综合三种资源，C 类只取 D 资源。当前实现对等于门槛的情况已经阻塞，旧资料中的严格大于描述与此存在差异。

本次比对完整的 RTL 闭包，排除生成器首行版本注释后仅 GrantBuffer.sv 存在已核实的排版差异。旧收据仍归属原基线，当前证据来自新构建。

### 回归与阶段 32 的边界

复用 `task-000010` 最近签名全量的 95 个节点，增加 3 个定向节点。使用种子 1、单 worker 完整运行 98 例，得到 97 PASS、1 UNCERTAIN。原始行命中 315/317（99.37%），功能覆盖率 97.7564%。原有功能组定义与零命中集合均保持一致。阶段 32 仍有 7 个未命中桶，`UT_FUNCTIONAL_COVERAGE_INCOMPLETE` 仍有效。资产验收只确认代码、规格和来源的一致性。

新增三组原生隔离实验分别填满 D、E、H，轮换四个流水预约输入，然后逐项排空。每次检查阻塞、释放和握手。E 确认来自先前实际接受的 D 响应。测试保留原资源模型，并对冻结实现的边界值增加直接比较。

普通 D、E、H 的 above 分别要求 17、17、11 项。冻结版本在等于门槛时阻塞入口，额外的叶端预约不能证明父级能够形成这些状态。H 的另四个桶需要在 D、E 未阻塞且银行仲裁和预取反馈均合法时观测 H=9、10。独立拉低 H ready 不能替代这一前提。因此压力实验单独运行，关闭其正式功能采集。原容量场景保留 UNCERTAIN，待独立生产者合同确认等值边界。

运行 `ucv run l2 --dut grant_buffer --workers 1 --seed 1` 前，按主仓库流程完成原生构建。父级回放依赖 `pywellen==0.25.7`。将本地配置 `historical_roots.l2` 指向包含 `grant_buffer/operator_inputs/` 和 `grant_buffer/inputs/` 的证据根，保留原文件布局与哈希。

## 原工程依据（task-000010）

以下保留原基线的合同、来源及结论边界。历史路径通过来源清单追溯。

本规格规划 `dut:l2/grant_buffer` 的 8801 task-000010 叶级 ToffeeUT 验证。绑定 `GrantBuffer`、`public-292ba8ef6 / DefaultConfig`、香山 `292ba8ef6aa8095595a480d08030cbfbd1947259` 和 XSCache `a041f0750e8aa2a831298977e3fac3fbdde7c93b`。沿用 [设计主规格](../design/grant_buffer.md) 的八个行为族、19 条要求及 25 个检查点，并经 [逐行来源映射](../../../manifest/grant_buffer.json) 追到三份盘点输入的 729 个非空行。场景以单一 `requirement` 和一个或多个 `checkpoints` 引用既有合同。当前分级为 2 条 confirmed、9 条 inferred、8 条 open，另有 `OPEN-EXECUTION`。

## 来源和 oracle 的适用域

| 依据 | 可用于什么比较 | 仍需确认的范围 |
|---|---|---|
| 启动锁定补充规格第 14–16 行 | 以实际 D 接受建账，E 使用实际收到的合法完整 sink。这是 `P-D-FIRE` 与 `P-E-IDENTITY` 的 confirmed 范围。 | 具体生产编码、父级预算、消费路径和最早 E 资格按各自条款取证。[补充规格](../../../manifest/grant_buffer.json) |
| SiFive TileLink Specification 1.8.1 §4.1、§§9.3.7–9.3.9、表 40 | 工作区 TileLink 交接第 3–7 行定位版本及条款，概述 D ready/valid 接受、Grant 或 GrantData 到 GrantAck 的 sink 传递和逐拍接受。完整 D 响应已实际交付后发 E 是保守链路对照。 | 当前可读输入只有交接说明和 PDF 定位链接，独立 PDF 或条款全文未列入启动盘点。独立原件需由操作者纳入启动输入并重启，按消息复核正文语境。`OPEN-TILELINK-HANDOFF` 保留。链路条款的适用域止于 TileLink 消息及握手。本地 d_task 许可、mergeA、队列仲裁、父级消费和配置复位分别取证。[TileLink 交接](../../../manifest/grant_buffer.json) |
| 锁定香山 MissQueue 首拍时序 | `operator_inputs/grant-buffer-parent-and-tilelink-evidence-public-292ba8ef6.md:3–31` 的 Correction 采用昆明湖 v3 MissQueue 设计的首个实际 D 接受后发 GrantAck 规则，区分末拍补齐 refill。锁定香山 `292ba8ef6aa8095595a480d08030cbfbd1947259` 的 `src/main/scala/xiangshan/cache/dcache/mainpipe/MissQueue.scala:807–817,831–838,1025–1028` 给出 D 接受、E 结账及 `w_grantfirst` 发射绑定，文件 SHA-256 为 `23f8620cd84a79498b8fd2312b800cd00de18d0edcb3309dde238ba3405c07ee`。TileLink 1.8.1 §9.3.9 给出 E 的完整 sink 身份及序列化角色。 | 据此采用该叶级正向域。启动输入的 formal basis 保持原分级。保留 `GB-E-FIRST-LOCAL-BINDING` 的集成 DCache 背压、跨 Slice 实际交付和消费者义务。[Correction](../../../manifest/grant_buffer.json) |
| 启动锁定补充规格第 24–31、42–48 行，RTL2Spec 和 RTL | 用输入固定值、有序历史、独立事件计数及地址集合比较可见字段、次序、保持、槽和反馈。锁定实现的候选规则用于 characterization。 | 具体错误域、准入、字段语义、门限等号和复位的父级适用性按设计分级保留。RTL 只定位端口、采样和实现观察，expected 由输入历史和所列规则独立计算。[设计主规格](../design/grant_buffer.md) |

## 端口、边沿与完成义务

所有工作事件以复位外 `clock` 上升沿的统一快照为准。先让输入和组合反馈稳定，采完整 task、D/E/H、查询和阶段输入，再推进一沿。沿后采稳定的 `io_grantStatus_{0..15}_{valid,set,tag}`、`io_toReqArb_blockSinkReqEntrance_block{A,B,C}_s1` 和 `io_toReqArb_blockMSHRReqEntrance`。D/H 沿前 ready/valid 均高才形成各自的接受事件，尤其要保留 H 空态直通的同拍值。`reset` 高有效异步断言，另取上升沿之前的稳定值。

| 边界 | 发起端、接收端和样本 |
|---|---|
| task | MainPipe 角色驱动 `io_d_task_valid`、`io_d_task_bits_task_*` 和 512 位 `io_d_task_bits_data_data`，叶级无 ready。沿前资格和预算可追溯时，才将该沿记为合法接受。输入侧先建不可变 UID、复位 epoch、地址、字段和两半块。 |
| D | 上游接收方驱动 `io_d_ready`，在每个 `D.fire` 沿接 `io_d_valid` 指定的 `io_d_bits_{opcode,param,source,sink,denied,echo_isKeyword,data,corrupt}`。完整 leaf sink 为 8 位。逐样本注明字段有效性，无数据消息忽略数据，失效输出不产生交付义务。 |
| E | Slice 角色把 GrantAck 送至 `io_e_valid` 与 `io_e_bits_sink[7:0]`。叶级无局部 ready，`E.fire` 定义为复位外上升沿采到 `io_e_valid=1`。需要父级 E 握手和路由证明时在父级单独观察。 |
| H | 本地预取消费端在 `io_prefetchResp_valid && io_prefetchResp_ready` 的上升沿接受无载荷事件。叶级只对账事件数量、等待和独立背压。 |
| 查询与阶段 | ReqArb 通过 `io_fromReqArb_status_s1_sets_1` 与 `io_fromReqArb_status_s1_tags_1` 组合查询，MainPipe/ReqArb 四组 `io_pipeStatusVec_{1..4}_{valid,bits_channel}` 提供候选在途贡献。接收端对稳定反馈和更新沿分别取样。 |

场景的合法前态由实际提交和接受的历史建立。`active` 是待落实的计划。前态、编码或消费资格若不能绑定至具名来源，相应子类与相应交叉保留 gap。预期使用入口字段和固定半块、独立 UID 顺序、地址集合和事件计数。沿前状态快照用于判定前态和收集 actual。实际 D sink 只用于构造下一笔合法的 E 路由以及关联接受史。D 的归属、字段及预计槽映射各自独立比较。仅有静态实现锚点的比较注明候选范围，并保留相应的 OPEN。

每个场景事先约定背压长度、ready 恢复沿、能发出的合法 E 和有限排空窗口。定向用例的默认本地 watchdog 可取 `2 × N + 4` 个工作沿，其中 `N` 是释放 ready 时计划尚欠的 D 拍、H 事件以及安排的 E 数。最后一个计划 E 若另有调度窗口则计入排空预算，按用例记录。排空后观察至少 3 个空闲沿检查额外输出。预算用于检出漏交付并定位首个超期 UID、拍号或事件，协议的固定延迟仅在有独立条款时比较。逐账标明已实际观察并比较、按隔离复位取消或仍未结。禁止只凭测试返回、valid 电平、槽变空或覆盖命中记完成。

## D 交付、E 身份与保持拍的区分性历史

1. MainPipe 有预算地送合法 Grant 或 GrantData。D 接收端先背压首拍。即使已经分配槽且 D 呈现 sink，背压期间每个沿的 D 消费数仍为零。验证环境对该 UID 禁止发 E，已有独立合法接受历史的另一个 UID 可正常确认。
2. 在首个实际 `D.fire` 沿根据入口顺序比较响应身份和有效字段，记录输入 UID、复位 epoch、分配代次、完整 8 位实测 sink、响应 opcode/source、拍号和接受周期。单拍 Grant 此时结束 D 义务，GrantData 另记余拍。完整 D 后 E 继续作对照。本配置的首拍后 E 在实际 D1.fire 后按锁定 MissQueue 时序送达，可跨 D2 背压观察。
3. 发 E 前按路由计划的目标 UID 验证已存在同复位 epoch、同分配代次且尚未确认的合格记录。把抽样到的完整 E sink 与该记录核对，并要求首个合格接受周期严格早于实际 E 周期。同沿仅取统一快照，首拍首次接受在该沿不能给同一事务的 E 提供先前历史。比较目标记录后才检查沿后定向清槽及所有无关槽。另一合法 sink 的 E 应使用它自己的路由目标。
4. 逐沿比较被背压第二拍的全部有效字段、原 sink 和余半块。`isKeyword=0` 定向使用低半块再高半块，`isKeyword=1` 用高半块再低半块。交叉六格是两种次序各配同 sink E、无 E、异合法 sink E。异 sink 先建立另一个独立且未确认的合法接受历史。同 sink E 清目标，异 sink E 只清自己的目标，无 E 保留原账。若查询地址还有匹配槽，blockB 保持。
5. 恢复 D ready 后，旧 UID 的余拍必须先从实际 D.fire 交付一次，随后才是已有后继。即使旧槽已清并获许可地分给新 UID，旧余拍仍使用原字段和完整 sink。新 UID 的 E 资格从它自己的实际 D 接受沿建立。

验证环境用上述历史阻止无先前首拍、错完整 sink、错路由目标、重复或过期返回。对合法事件快照做单处错误突变可校验拒绝原因。锁定 RTL 的 E 清槽会按 sink 低四位解码，叶级可比较其在合法 E 下的定向副作用。物理 E 引脚只提供 sink，同一个完整 sink 在槽复用或复位后重用时，旧 E 与新 E 的引脚值相同。只有带生成或路由来源的记录能区分两者。`GB-CONSUMER` 保留父级隔离和实际消费证明，`GB-E-NEGATIVE` 与 `GB-PORT-PRESSURE` 单列越界诊断。

## 行为类别与适用结果域

| 阶段 3 行为族 | 计划的类别和可比较结果 | 未决或范围处置 |
|---|---|---|
| `G-INGRESS` | `GB-INGRESS-PATHS` 区分 D、D 加跟踪、H、已许可的无叶级事件。 | `GB-INGRESS-DUAL` 和 `GB-LEGAL-DOMAIN` 为 gap。`GB-PORT-PRESSURE` 单列越界。 |
| `G-D-FIELDS` | `GB-D-MERGE-FIELDS`、`GB-D-ERROR-BITS` 覆盖基本/合并、有效字段及有许可的错误组合。 | `GB-WIDTH`、`GB-OBSERVATION` 和未证实的错误组合保留缺口。 |
| `G-D-DELIVERY` | `GB-D-FIRE`、`GB-D-FIFO`、`GB-D-WAIT`、`GB-D-HELD-BASE` 及三个 `GB-D-HELD-E-*`，覆盖等待、交付、优先、先前历史和余拍恢复。 | `GB-CONSUMER` 保留消费者重组、真实完成和世代。 |
| `G-E-IDENTITY` | `GB-E-AFTER-D` 有单拍和多拍的保守对照。`GB-E-FIRST` 检查锁定 MissQueue 时序下的首拍资格和叶级定向清账。 | `GB-E-FIRST-LOCAL-BINDING`、`GB-TILELINK-SOURCE`、`GB-LEGAL-DOMAIN`、`GB-CONSUMER` 保留 gap。`GB-E-NEGATIVE` 单列越界。 |
| `G-TRACK-QUERY` | `GB-E-TRACK`、`GB-B-QUERY` 比较分配、清账、复用及双字段命中。 | `GB-B-DUPLICATE`、`GB-WIDTH`、`GB-PROBE` 保留可达性、映射和父级 Probe 缺口。 |
| `G-H-EVENT` | `GB-H-FLOW` 比较空直通、停车、积压与排空。 | H 引脚的载荷逐字段比较为 na，H 的请求归属与消费另有 `GB-OBSERVATION`、`GB-CONSUMER`。 |
| `G-RESOURCE` | `GB-CAPACITY`、`GB-PIPE-CLASS` 刻画隔离的六组邻界和合法在途贡献。 | `GB-CAPACITY-EQUAL` 与 `GB-PARENT-ADMIT` 保留等号规范及真实准入。 |
| `G-RESET` | `GB-RESET` 比较空态、忙态取消与新身份恢复。 | `GB-CONSUMER` 承接父级旧会话隔离。单独 flush/replay 在此闭包无触发接口。 |

| 比较基数 | 模式与门限 | 邻点 | 对应叶级反馈及隔离 |
|---|---|---|---|
| D FIFO 项数加有效阶段贡献 | 普通 16 | 15 / 16 / 17 | 观察 A、C，其他普通资源低于各自门限。 |
| E 有效槽数加有效阶段贡献 | 普通 16 | 15 / 16 / 17 | 观察 A，C 依据独立 D 条件，D/H 低于普通门限。 |
| H 积压加有效阶段贡献 | 普通 10 | 9 / 10 / 11 | 观察 A，C 依据独立 D 条件，D/E 低于普通门限。 |
| D FIFO 项数加有效阶段贡献 | MSHR 前瞻 15 | 14 / 15 / 16 | 观察 MSHR，E/H 低于前瞻门限。 |
| E 有效槽数加有效阶段贡献 | MSHR 前瞻 15 | 14 / 15 / 16 | 观察 MSHR，D/H 低于前瞻门限。 |
| H 积压加有效阶段贡献 | MSHR 前瞻 9 | 8 / 9 / 10 | 观察 MSHR，D/E 低于前瞻门限。 |

可达的每组三点登记比较计数和稳定反馈，锁定等号行为与发布措辞分别记录。普通阈值的上邻点超过队列或槽深度，只能由合法阶段贡献形成，缺这种历史时保持 gap。考虑 B 位独立查询，控制其他 D/E/H 资源使其不掩盖单资源。组合测试中以实际许可事件建立在途项，同一在途项随阶段推进避免重复计数。

## 定向、抽样与后续实现对账

定向覆盖有限且改变因果的类别。关键字 × E 历史六格逐格保留。其它定向包含 D 单拍/双拍与首拍/余拍等待、有效地址双字段近失配、旧槽释放后复用、非满进出和回绕、H 同拍直通、六组邻点、四个阶段的 valid 开关、空闲/忙态复位。合并与错误样本覆盖合法差别，每种规范未知组合明确进入生产域缺口。负对照冻结一个合法样本，再替换一个资格、身份、字段或消费事件，预期沿同一检查路径定位首差。

大空间用有限的代表类补充固定边界。对 512 位数据选择两个不同半块和可辨 UID 的非对称模式，另外用交替位、单位置位和固定种子数据抽样，分别暴露半块交换、串项和位映射错误。地址按 set/tag 的高低位及一位近失配抽样，连同非零 sink 和槽洞定向验证。ready 时序从零等待、单沿等待、多沿等待和恢复邻沿组合采样。后续使用记录实际 seed 及约束的抽样，仅从已有合法编码和预算中选择，不用全笛卡尔积。缺许可的同址多槽、双路、错误组合、阶段多位、跨域高位及超深邻界继续记录具体 gap。

后续 `transactions`、`env`、`model`、`checker`、`coverage`、`tests` 沿用既有登记。测试通过场景标记追溯，采样、比较和完成从环境的同拍事务记录取得。实现阶段在既有 coverage 或 tests 增加机械对账，要求行为族和场景关联、25 个检查点、所有矩阵格与收集的 active 节点可追溯，合法到达、独立比较和完成义务分别标记。运行报告引用精确 nodeid、签名 run、种子和必要波形窗口。当前矩阵只记录 `planned`、`gap`、`na` 或 `out-of-domain`。

### 定向历史的观察边界

`tests/test_scenario_templates.py::test_stalled_head_and_reverse_grant_acks` 按 UID 43、44 的入口顺序检查两次首拍等待、两组有效数据半块和 44 先于 43 的实测 sink 确认。原单拍 Grant 回绕用例中的数据线模式只作叶级观察，不为有效载荷排序提供证据。合并字段及 AccessAck 错误位样本保留候选映射，生产端组合许可仍待核实。

`tests/test_grant_histories.py::test_reuse_middle_slot_on_unrelated_ack` 在三槽实收历史中先清中槽，再同沿确认槽 0 并送新任务。以沿前空槽集合和无关槽地址检查候选最低槽策略。通过叶级输入构造的并发窗口不能确认集成发射权限。

`tests/test_grant_histories.py::test_slice_get_release_overlap` 依据 [Slice 入口记录](../../../manifest/grant_buffer.json) 和 [探针](../../../manifest/grant_buffer.json) 建立五笔填充的叶级响应史。按父级 1390–1399 的相对沿重放有效阶段、1393–1396 四笔入口和 1394–1399 六拍交付。未记录的无效阶段编码置零。旧 `test_pipe_stage4_c_bit2_isolated_after_two_hot_gets` 把入口与交付分开，保留为叶级背压对照。低占用反馈不能区分各阶段接近门限时的计数，叶级也无法观测 CHI 和父级权限。H 停车和部分忙态复位仅为叶级观察，集成高压、完整忙态取消和门限等号保持 OPEN。

`GB-H-FLOW` 的 `tests/test_parent_h_projection.py::test_vbop_h_parent_projection[bank-0]` 至 `[bank-3]` 将同版父级的实际本地 HintAck 分银行投影到已登记叶级。FST 沿前记录给出请求资格、片内 tag/set、请求来源和 H ready。Oracle 沿用补充规格第 24、29 行的分流与直通合同，以合法入口与零积压计算每沿通知数。叶端检查实际入口字段、每沿 H.fire、D/E 静默、无有效槽与有界排空。H 输出无载荷，地址与来源在父级来源链及叶端输入侧核对。离线反例改动片内地址或请求来源、删除或重复实收边沿。该前缀的四个银行均观察到直通，H 阈值、竞争下的父级许可及其他 OPEN 保留。[父级复核](../../../manifest/grant_buffer.json) · [叶级场景](../../../manifest/grant_buffer.json)

同一场景的 `test_h_competition_projection[burst3-bank3]` 和 `[pressure1-bank2]` 分别回放真实竞争中的同沿替换和一次阻塞。驱动来自捕获的本地 HintAck 字段和叶边界 ready，逐沿计算已入账而待交付的通知数并比较实际 H.valid 与 H.fire。核对入口身份、D/E 和槽静默、四笔通知清账及三个额外空沿。比较器拒绝遗漏、重复和阻塞沿提前交付。H 无身份字段，父级分银行顺序由带地址的 SinkA/HintAck 与实际 H/arbiter 握手守恒建立。受控父级深度仅 0 与 1，H 压力邻点与上游整核可达性仍待验证。[父级与执行证据](../../../manifest/grant_buffer.json)

## 历史谱系与签名

8800 task-000096 → RTL2Spec task-000023 → 8801 task-000010 的适用线索来自交接第 3、11、13–15 行。基线 `public-292ba8ef6 / DefaultConfig` 和 XSCache 锁定提交与本任务登记相符。交接建议追 GrantBuffer.scala、Slice.scala 以及 D 多拍与 E 的实际 sink。可读工作区只有交接摘要，缺以前的精确场景、配置产物、节点选择和原始签名运行。[8800 交接](../../../manifest/grant_buffer.json)

| 证据 | 版本与用途 | 当前可用状态 |
|---|---|---|
| 8800 task-000096 原始验证签名 | 供核对历史测试选择、配置、合法激励、采样和旧结果。 | 未取得。当前可引用交接谱系，精确历史场景及运行仍待操作者提供可读原件。 |
| RTL2Spec task-000023 设计签名 | 设计主规格输入盘点所列的验收与闭包指纹。 | 本地来源记录可追溯，范围为设计来源及静态文档。 |
| 8801 task-000010 运行签名 | 当前构建、真实用例和覆盖的验收依据。 | `OPEN-EXECUTION`，等待后续真实运行。 |

## 覆盖门槛与退出

原生行覆盖 ≥99%、分支 ≥99%、翻转 ≥90%。正权重 Toffee 功能组、点、交叉各 100%。以当前登记构建的完整签名运行分别核对原生计数器和功能目标，保留必验场景及覆盖缺口审阅。缺度量、未命中、缺观察、未达前态和有依据的不适用按各自理由对账。[覆盖政策](../../../manifest/grant_buffer.json)

- **报告交付。** 按计划范围核对当前输入、登记配方、原生包、实际 seed、精确 nodeid、比较与完成记录、完整签名和两类覆盖。分别交付构建、冒烟、功能执行、覆盖和硬件判定。保留真实 FAIL 及原始反例，保留 ERROR、UNCERTAIN、尚未运行、不可观察和 OPEN 的各自证据与关闭条件。
- **硬件验收。** 当前配置的全部必验要求须具备版本适用的独立依据、生产合法的激励、真实 DUT 比较、区分性对照和无未偿义务的完成，并达到两类覆盖门槛。实际设计 FAIL、影响必验范围的 ERROR、UNCERTAIN、覆盖缺口、未完成与 OPEN 阻塞相应验收。父级准入、Probe 和消费者各有相应关闭证据。

阶段 4 登记场景、矩阵和取证条件。阶段 7 绑定下列覆盖定义与拟接入的监视器快照。用例判定、实际覆盖和硬件结论由后续阶段绑定当前签名证据。

## 功能覆盖实现与采样

[覆盖模块](../../../manifest/grant_buffer.json)按登记工程根放置。每例创建一个 `GrantBufferCoverage`，正式组名以 `grant_buffer.` 开头。八个行为组、各点和交叉使用 Toffee 默认正权重和每 bin 命中门槛，目标均为 100%，交叉保留全部六格。辅助自检实例传 `capture=False`。环境接入时，已登记的 `conftest.py` 提供真实 DUT，`env/__init__.py` 的监视器消费每个上升沿的统一实际快照。各组走这一条监视器采样路径。比较器在同一消费路径接收原始事实并独立对账，完成检查在场景的有界收尾执行。

| 行为族及场景 | 覆盖入口及命中依据 | 独立比较和完成 |
|---|---|---|
| `G-INGRESS` · `GB-INGRESS-PATHS` | `observe_edge` 的 `route` 关联具名合法入口和实际 D/H 接受事件。跟踪 D 还关联沿后曾实际建立的槽。 | 按入口分类表对账应有 D/H 事件、新槽及禁止副作用，排空后检查意外事件。缺非本地 HintAck 和双路生产许可时沿用场景中的取证条件。 |
| `G-D-FIELDS` · `GB-D-MERGE-FIELDS`、`GB-D-ERROR-BITS` | D.fire 的合法入口来源与实测 denied/corrupt 形成 `identity_source`、`error_bits`。 | 独立比较 opcode、param、source、sink、keyword、有效数据及错误位，结清每个 UID 的 D 拍和适用 E。宽度与未知错误组合保留原缺口。 |
| `G-D-DELIVERY` · `GB-D-FIRE`、`GB-D-WAIT`、`GB-D-FIFO`、`GB-D-HELD-*` | `observe_edge` 分别采首拍 valid-only、首个 D.fire、等待、非满并发和按实际首拍计数跨深度。保持交叉在真实余拍恢复 D.fire 上采一次。 | 比较 FIFO、每沿有效字段、等待期零消费、完整半块顺序与后继身份，核对恰一次交付并独立结清 E。 |
| `G-E-IDENTITY` · `GB-E-AFTER-D`、`GB-E-FIRST` | 叶级 E.fire 需实际 E valid 与完整 sink，并与先前上升沿的合法、唯一、未确认的 D 首拍历史关联。同世代的 UID、分配代次来自实际入口关联和 E 路由来源。按此前完成单拍、此前完成双拍或仅首拍区分。 | 校验资格、定向清槽、未受影响槽与 D 余拍义务。本配置首拍后 E 和完整 D 后 E 各自报告。实际 MissQueue/Slice 集成轨迹保持 OPEN。非法诊断仅在独立负对照路径取证。 |
| `G-TRACK-QUERY` · `GB-E-TRACK`、`GB-B-QUERY` | `observe_edge` 用沿前后 16 槽和合法 E 区分分配、清除、复用、异槽并发。 `observe_query` 用稳定实际查询、有效槽与 blockB 区分完整命中、单字段近失配、全失配及已清除地址。 | 以独立地址集合比较目标与非目标槽和 blockB，单独结清 D/E。缺同址多槽生产轨迹和父级 Probe 证据仍待取证。 |
| `G-H-EVENT` · `GB-H-FLOW` | `observe_edge` 同拍采 H valid/ready 和实际入口，结合实收事件历史区分空直通、停车、非满进出、最后一笔实际消费和空态。 | 以独立通知计数核对零重复、零遗漏及禁止的 D/E 副作用。H 叶级没有请求身份端口。 |
| `G-RESOURCE` · `GB-CAPACITY`、`GB-PIPE-CLASS` | `observe_resources` 同相位采实际 A/C/MSHR 反馈、四阶段 valid/channel 和合法事件据以重建的占用。隔离其余资源后按六组门限取下邻、等号、上邻，逐级取 valid 及位类别。 | 比较独立事件账及有效阶段贡献，按场景结清发射的任务。等号命中只记录候选实现可达性，等号的规范和缺合法历史的邻点继续留在原矩阵。 |
| `G-RESET` · `GB-RESET` | `observe_reset` 在隔离输入、异步稳定且下一工作沿之前观察实际清理，区分空闲和具有保持 D、另有队列项、待确认 E 及 H 积压的忙态。复位释放后在新世代分别采实际 D.fire、H.fire。 | 比较公开控制、槽、反馈和旧义务取消，独立结清新 D/E/H 并检查旧事件尾窗。 |

`half_order_x_held_e` 的两种次序由两次 D.fire 的 256 位实测数据与同一实际入口的可辨半块分类，并核对实测 keyword。三个历史取值来自余拍 valid/ready 背压窗口内的同拍观察。 `same` 和 `other` 各要求一类实际且合格的 E.fire，使用完整 sink 和 UID 区分。 `none` 要求整个等待及恢复窗口无 E，且该 UID 在进入窗口时仍待确认。保持窗口须有可观察的后继入队，跨窗口身份或字段不稳定的轨迹仍交给比较器诊断。提前确认是否获当前父级许可、沿后清槽是否正确、余拍之后的后继是否有序以及是否重复，分别由既有场景与独立账验收。

`CHECKPOINT_BINDINGS` 提供 checkpoint 到组、点或交叉和入口的映射。 `RESIDUALS` 将缺观察、待来源和越界项指回原场景及后续取证。本阶段的结构证据只及定义和采样接口，实际合法到达、独立字段比较及有界完成须分别记录。后续环境自检要核对辅助实例隔离及合法与错误对照，真实用例需以同轮签名的 `coverage_reports.functional` 核对组和计数。

```yaml
kind: verification
dut: grant_buffer
behavior_matrix:
  - scenario: GB-INGRESS-PATHS
    outcome: "已许可入口的 D、D 加 E 跟踪、H 或无叶级事件"
    status: planned
  - scenario: GB-INGRESS-DUAL
    outcome: "D 和 H 同一入口的双路资格"
    status: gap
    reason: "生产者尚无双路许可与并发预算证据。由 MainPipe/MSHR 和 ReqArb 提供配置绑定的发射轨迹或互斥规则。"
  - scenario: GB-D-MERGE-FIELDS
    outcome: "基本及 mergeA 的可区分字段投影"
    status: planned
  - scenario: GB-D-ERROR-BITS
    outcome: "无错及有许可的 D 错误传播"
    status: planned
  - scenario: GB-D-FIRE
    outcome: "首拍仅 valid 与首个实际接受"
    status: planned
  - scenario: GB-D-FIFO
    outcome: "合法有序、非满进出与回绕"
    status: planned
  - scenario: GB-D-WAIT
    outcome: "空态无 D 与非空等待稳定"
    status: planned
  - scenario: GB-E-AFTER-D
    outcome: "完整 D 交付后对两个不同 sink 定向确认"
    status: planned
  - scenario: GB-E-FIRST
    outcome: "锁定 MissQueue 时序下的叶级首拍后 E 资格"
    status: planned
  - scenario: GB-D-HELD-BASE
    outcome: "两个半块次序与第二拍恢复"
    status: planned
  - scenario: GB-D-HELD-E-SAME
    outcome: "第二拍等待时同 sink E 清账并独立恢复"
    status: planned
  - scenario: GB-D-HELD-E-NONE
    outcome: "第二拍等待时无 E 的稳定与独立恢复"
    status: planned
  - scenario: GB-D-HELD-E-OTHER
    outcome: "第二拍等待时另一个合法 sink 的定向清账"
    status: planned
  - scenario: GB-E-TRACK
    outcome: "定向清槽、分配洞、复用与异槽同沿"
    status: planned
  - scenario: GB-B-QUERY
    outcome: "组合地址双字段匹配与最后一个匹配解除"
    status: planned
  - scenario: GB-B-DUPLICATE
    outcome: "同址多槽最后匹配的生产可达性"
    status: gap
    reason: "同址重复分配的当前生产可达性未证实。由 MainPipe/MSHR 提供锁定编码和两路实际准入轨迹或互斥规则。"
  - scenario: GB-H-FLOW
    outcome: "空直通、停车、非满并发与排空"
    status: planned
  - scenario: GB-H-FLOW
    outcome: "叶级 H 载荷逐字段比较"
    status: na
    reason: "H 接口只携带无载荷事件。请求归属及真实消费由 GB-OBSERVATION 和 GB-CONSUMER 保留 gap。"
  - scenario: GB-CAPACITY
    outcome: "六组邻界的可达叶级实现刻画"
    status: planned
  - scenario: GB-PIPE-CLASS
    outcome: "四阶段的 valid 限定与合法 channel 类"
    status: planned
  - scenario: GB-RESET
    outcome: "空闲与忙态的公开控制清理及恢复"
    status: planned
  - scenario: GB-E-FIRST-LOCAL-BINDING
    outcome: "确认配置特有的首拍后且余拍前 E 资格"
    status: gap
    reason: "当前只有锁定消费者源码位置和发布转述。由 MissQueue 与 Slice 负责人提供适用原件和父级实际轨迹。"
  - scenario: GB-E-NEGATIVE
    outcome: "非法 E 记录拒绝与受控引脚诊断"
    status: out-of-domain
    reason: "这些记录违反先前实际接受、唯一未确认身份或完整路由身份。承接为验证设施负对照及获许可的端口诊断。"
  - scenario: GB-PORT-PRESSURE
    outcome: "孤立端口压力的锁定实现表象"
    status: out-of-domain
    reason: "未证明或违反生产准入、编码和路由约束。由 MainPipe/MSHR、ReqArb 和 Slice E 路由决定后续是否有生产场景。"
  - scenario: GB-WIDTH
    outcome: "高位、合并编码和真实地址映射"
    status: gap
    reason: "公开投影可观察，合法高位及切片消费者意义未确定。由 MainPipe/MSHR、Slice E 路由、D 接收方和 ReqArb/SourceB 取证。"
  - scenario: GB-OBSERVATION
    outcome: "缺端口字段和消费者身份"
    status: gap
    reason: "D size、部分 meta、H 的请求身份、内部计数和父级握手缺直接叶级观察。由绑定的消费者和集成负责人补证。"
  - scenario: GB-CAPACITY-EQUAL
    outcome: "普通与前瞻六个等号规范判定"
    status: gap
    reason: "发布措辞与锁定实现等号各自有据，缺适用独立条款及部分边界的合法在途轨迹。"
  - scenario: GB-PARENT-ADMIT
    outcome: "真实准入、并发保留与无损"
    status: gap
    reason: "当前缺锁定父级预算、仲裁接线和可观测的逐 UID 临界轨迹。由 ReqArb/MainPipe 和 Slice 负责人提供。"
  - scenario: GB-PROBE
    outcome: "Probe 真实放行与 B 传输"
    status: gap
    reason: "叶级能比较地址冲突，缺 SourceB 当前释放规则和真实 B 接受轨迹。由 SourceB/集成负责人补齐。"
  - scenario: GB-LEGAL-DOMAIN
    outcome: "生产者准入及可编码历史闭合"
    status: gap
    reason: "本地生产者的完整编码、预算、并发许可和 Slice E 路由原件待各承接方提供。"
  - scenario: GB-CONSUMER
    outcome: "D 重组、E 路由、H 归属和跨世代端到端完成"
    status: gap
    reason: "当前只有叶级边界可观测。缺消费者接线、发射与实际完成轨迹，叶级完整 sink 不能区分复用后的世代。"
  - scenario: GB-TILELINK-SOURCE
    outcome: "协议原件、完整 D 后 E 与本地候选范围"
    status: gap
    reason: "协议 PDF 或独立全文未列入启动输入，交接只定位通用条款。由操作者提供适用 SiFive 原件，配置消费者与路由由集成负责人提供。"
scenarios:
  - id: GB-INGRESS-PATHS
    requirement: P-INGRESS
    checkpoints: [CK-INGRESS]
    status: active
    stimulus: "复位已释放，MainPipe 在沿前有预算时分别送已许可的普通非跟踪 D 响应、Grant 或 GrantData、本地预取 HintAck 以及适用的非本地 HintAck。沿前取样 io_d_task_valid、主 opcode、mergeA、fromL2pft 和 set/tag。H 消费端分别就绪和停车，D 接收端独立控制 ready。"
    expected: "按生产许可由入口预先归类。普通非跟踪响应只形成 D 义务，Grant 类另分配 E 槽，本地 H 类只形成一个 H 事件。若取得不合并的非本地 HintAck 许可，比较该入口的零 D、零 H、零新 E 槽候选行为。双路生产条件另行取证。"
    oracle: "锁定补充规格 14–16、24 行和具名生产者许可。用入口分类表和事件守恒构造独立计算，具体分流为 inferred 候选。"
    observation: "D/H 消费者在各自上升沿接受，Monitor 在入口沿后查 16 槽。H 直通取同沿前快照。"
    completion: "放行应有 D/H，所选 E 账在合法 D 接受后结清，再检查禁止路径无额外事件或槽。"
    control: "用本地、已许可非本地 HintAck 与有 D 的响应交叉。用合并后 opcode 分类或漏建 E 跟踪的错误版本须产生不同事件数或槽状态。"
  - id: GB-INGRESS-DUAL
    requirement: P-INGRESS
    checkpoints: [CK-INGRESS]
    status: deferred
    stimulus: "待 MainPipe/MSHR 证明主 opcode=2、mergeA=1、fromL2pft=1 的同时发射许可和两路预算，再由 MainPipe 角色在 io_d_task_valid 上升沿提交。"
    expected: "若许可，按具名生产合同分别生成 D、H 和跟踪义务，核对同拍及后续消费。"
    oracle: "锁定补充规格 24、47–48 行及 RTL 318–319、387–390、976–984 行提供候选分流。需要具名生产者规则。"
    observation: "入口原始字段、同沿 D/H 事件和沿后 E 槽。"
    completion: "取得正反轨迹后，独立结清两路及 E，或者按独立互斥合同确认不适用。"
    control: "构造同一许可任务的双路事件，错误的互斥选择会漏一笔。"
    reason: "生产者尚无双路许可与并发预算证据。由 MainPipe/MSHR 和 ReqArb 提供配置绑定的发射轨迹或互斥规则。"
  - id: GB-D-MERGE-FIELDS
    requirement: P-MERGE-ERROR
    checkpoints: [CK-MERGE-ERROR]
    status: active
    stimulus: "选 MainPipe/MSHR 已许可的基本与合并任务。合法值中尽量让主、合并的 sourceId、param 低两位和 isKeyword 有差异，并以不同响应身份及两个不同半块填 io_d_task_bits_data_data。选择支持的 opcode 和数据拍数，经 io_d_task_valid 入口沿送入。"
    expected: "基本取主身份，mergeA 取 aMergeTask 的有效身份字段。D 的可见 param 为低两位，合并 opcode 候选为 3 位零扩展，共用数据和主 denied 与该 UID 同行。E 跟踪地址来自主任务。"
    oracle: "锁定补充规格 25 行及样本的生产许可，输入字段固定答案独立构造。位宽投影的正确性、错误语义和高位合法域保持 OPEN。"
    observation: "在 D 接收端每个 D.fire 比较 opcode/param/source、完整 sink、echo_isKeyword、错误位及有效 256 位数据，沿前等待窗比较有效字段。"
    completion: "结清该 UID 的所有 D 拍和适用 E，保留主/合并来源与每拍差异的记录。"
    control: "交换主/合并来源、截断 source 或用另一 UID 半块均应被检出。若某字段无法取两个不同合法值，单独记缺口。"
  - id: GB-D-ERROR-BITS
    requirement: P-MERGE-ERROR
    checkpoints: [CK-D-ERROR]
    status: active
    stimulus: "从 MainPipe/MSHR 具名许可选无错、corrupt 和 denied 的组合，区分带数据和无数据的合法 opcode。D 接收端对可用的双拍错误样本加入停顿。"
    expected: "候选比较为 (denied, corrupt) 入口的 00→00、01→01、10→11、11→11，逐项仅纳入实际获许可的组合，两拍保持同一错误语义。无数据拍按消息语义限定字段有效性。"
    oracle: "锁定补充规格 25 行为 inferred 范围。用入口错误类别的固定答案独立计算，真实消费者的消息错误规则和正反发射许可仍待取证。"
    observation: "在每个有效等待沿及 D.fire 比较 io_d_bits_denied、io_d_bits_corrupt，独立对齐数据和拍序。"
    completion: "各许可类按 UID 结清预计 D/E 并核对零额外错误响应。未许可或未证实组合保留在 GB-LEGAL-DOMAIN。"
    control: "已许可的仅 denied 数据响应可拒绝漏掉 corrupt 的错误版本。错误位置用合法输入与单字段突变对照。"
  - id: GB-D-FIRE
    requirement: P-D-FIRE
    checkpoints: [CK-D-FIRE]
    status: active
    stimulus: "MainPipe 从空闲和有预算的状态送合法单拍 Grant 或两拍 GrantData。D 接收端保持 io_d_ready=0 跨至少两个 io_d_valid=1 的上升沿，再使 ready=1。"
    expected: "背压窗口 D 消费计数为零。首次真实 D.fire 比较合法入口归属后建立 UID、复位世代、拍序、全 8 位 sink、opcode/source 和接受周期。无数据 Grant 只有一笔 D 义务，多拍 GrantData 尚有余拍。"
    oracle: "确认范围为启动锁定 inputs/docs/grant_buffer.md:14–16 的握手。独立入口记录定义 UID、预期拍数和字段，实际 sink 作为后续 E 路由证据。"
    observation: "沿前统一采 io_d_valid、io_d_ready 和全 D 输出，同一上升沿按两信号合取记录一次接受。"
    completion: "恢复 ready，比较并结清预计 D 拍，安排合法 E 并核对无重复。记录 E 资格建立前的零接受窗口。"
    control: "同一首拍先 valid-only 后 fire，拒绝按 valid 次数记账、按预分配槽冒充接受或重复记录同沿。"
  - id: GB-D-FIFO
    requirement: P-D-FIFO
    checkpoints: [CK-D-FIFO]
    status: active
    stimulus: "MainPipe 从复位空态送有预算的可辨 UID、地址、source 和数据。D 接收端等待后排空，并在沿前 D/E 均有预算时安排非满同拍入口与 D.fire。用至少 17 个首拍接受跨过深 16 的循环，分批释放 E 并维持占用预算。近满边界仅用可达历史。"
    expected: "按入口顺序返回完整任务，两个数据半块不串项。同拍入口可以增加后续义务。当前队首在实际首拍后离开 FIFO，有余拍时先交余拍再到下一 UID。"
    oracle: "锁定补充规格 26、42–43 行和设计 CK-D-FIFO。用独立有序 UID 历史和预定半块计算候选预期，深度与选路来自锁定配置。"
    observation: "逐上升沿取入口和 D valid/ready，按 D.fire 比较全部有效字段，E 沿和槽独立对账。"
    completion: "排空全部 D/H 义务并清本场景 E 槽，核对无新增、丢失、重放或者半块错配。"
    control: "比较可辨旧项和回绕后新项的次序。交换相邻 UID、复用旧数据或跳过一个 UID 应触发首个差异。"
  - id: GB-D-WAIT
    requirement: P-D-FIFO
    checkpoints: [CK-WAIT-COVER]
    status: active
    stimulus: "复位释放后先保留空闲，随后 MainPipe 提交两个不同合法队首及后继。D 接收端将 io_d_ready 保持低，等待期间改变未提交的入口值并在有预算时提交后继。"
    expected: "空态 io_d_valid=0。等待窗每沿 D 仍呈现首个 UID 的有效字段，D 消费为零，后来入口不能改变已呈现响应。"
    oracle: "锁定补充规格 26 行的候选 FIFO 行为和独立入口字段预期。无效 D 载荷或无数据消息的数据字段无比较义务。"
    observation: "D 接收端在沿前观察 D 有效电平及各有效字段，恢复后只在 D.fire 推进。"
    completion: "逐沿比较等待，再放行并按 UID 排空，配对适用 E，观测尾随空态。"
    control: "合法变化的后继字段与已等待首项区分。漏 valid 或选择更新后输入值的错误模型须被拒绝。"
  - id: GB-E-AFTER-D
    requirement: P-E-IDENTITY
    checkpoints: [CK-E-IDENTITY]
    status: active
    stimulus: "MainPipe 以足够预算提交两个不同地址和 UID 的合法 Grant 类任务。D 接收端先实际接受完整响应，包含单拍 Grant 与适用的多拍 GrantData 对照。上游 GrantAck 经 Slice 角色按明确目标 UID 送 io_e_valid 与实际已接受的完整 D sink，先确认后到达的 UID。"
    expected: "叶级 E.fire 按事先指定目标与接受周期严格早于 E 的唯一未确认记录匹配，目标和当前复位世代、槽分配世代均一致。沿后只清该目标有效位，其余有效槽和地址保持。"
    oracle: "锁定补充规格 14–16 行确认使用实际收到的合法 sink。保守时序取 TileLink 交接第 5–7 行，条款原件待查。目标选自独立路由计划，并用入口地址与 UID 槽账独立复核。"
    observation: "E 入口在上升沿无 ready 地取 io_e_valid、io_e_bits_sink[7:0]，同沿快照保留 D，沿后观察全部 grantStatus 与单独查询的 blockB。"
    completion: "核对两笔定向 E 的实际接受和各自清账，观察目标、非目标及尾部无额外 E。任何未交付 D 拍仍独立记账。"
    control: "交换目标 UID、截掉 sink 高位、把当前才接受的 D 当先前记录，或按地址多清一槽均应触发错误。异合法 sink 按它自己的目标正向通过。"
  - id: GB-E-FIRST
    requirement: P-D-FIRST-ACK
    checkpoints: [CK-D-FIRST-ACK, CK-E-DIAG]
    status: active
    stimulus: "在复位空态送一个指定 UID 的 GrantData。D1 先 valid-only 并保持，实际 D1.fire 时记录该 UID 的完整 8 位 sink 和接受沿。D2 保持 valid=1、ready=0 时送一次该 sink 的 E，之后恢复 D ready。"
    expected: "D1 只有 valid 时没有 E 资格。从实际 D1.fire 到 E.fire 严格跨沿。E 只解除该 UID 的确认义务与目标槽，D2 全字段和原余半块保持到实际接受。"
    oracle: "锁定 Correction 第 3–20 行的昆明湖 v3 MissQueue 首拍资格、绑定的 MissQueue.scala 与 TileLink 1.8.1 §9.3.9 sink 身份。补充规格 14–16、37–48 行和入口固定半块给出独立的 E 身份和 D2 期待值。"
    observation: "test_e_after_first_accepted_d_beat 由现有 agent 采实际 D/E，比较 D1 与 D2 拍号及元数据、D1 实测完整 sink 与 E.fire，沿后对账槽及 B。"
    completion: "D2 放行前零 D2.fire，放行后比较 D2 原 UID、sink、数据与元数据。该 UID 恰好两次 D.fire、一次 E.fire，排空并检查三个静默沿。"
    control: "禁止 D1.fire 前、同沿首次接受、猜测或错误完整 sink、重复或过期 E 进入正向 RTL 场景。场景在入口验证 valid-only 和重复令牌，既有 API 伪造令牌及模型观察错 sink 自检补充身份对照。"
  - id: GB-D-HELD-BASE
    requirement: P-D-HELD
    checkpoints: [CK-D-HELD]
    status: active
    stimulus: "MainPipe 送合法 GrantData，准备不同的低半块和高半块，分别使合法 isKeyword=0 和 1。D 接收端先实际接受首拍，再压低 ready。等待时 MainPipe 在预算内送可辨后继任务。"
    expected: "候选次序为 0 先低后高、1 先高后低。等待窗保持原 UID、完整 sink、全部有效字段和余半块，D.fire 为零。恢复 ready 后该余拍先交且恰一次。"
    oracle: "锁定补充规格 27、37–48 行及两个输入半块的固定值表。关键字语义和优先级仍按 inferred 范围。"
    observation: "在首个 D.fire 收全字段与周期。逐沿比第二拍 D valid/ready 和所有有效字段，恢复后按 D.fire 对比原 UID 及后续 FIFO。"
    completion: "以恢复边沿为界比较余拍和后继，分别结清 D 与计划内 E。重复或超时报告对应 UID 和拍。"
    control: "不同半块和不同后继任务可拒绝高低倒序、重发首拍、后项抢占和恢复后遗漏。"
  - id: GB-D-HELD-E-SAME
    requirement: P-D-HELD
    checkpoints: [CK-HELD-E]
    status: active
    stimulus: "两种 isKeyword 各建立 A 的实际 D1.fire 和完整 sink 令牌。D2 背压期间排入可辨后继 UID，再送一次 A 的实测完整 sink E。分别在 E 前、E 同沿和 E 后保持 D2 背压。"
    expected: "A 的 E.fire 仅撤销 A 槽，其他槽和 D2 公开有效字段稳定，放行前零 D2.fire。A 是原查询地址的唯一有效项，E 后 blockB 解除。"
    oracle: "首拍后 E 按锁定 Correction 第 3–27 行，sink 身份按 TileLink 1.8.1 §9.3.9，两个半块次序按输入固定值和补充规格 27、42–48 行。"
    observation: "test_same_uid_e_during_held_beat[low_high] 与 [high_low] 均经 agent/monitor 观察。在三个等待沿比较完整 D2 字段，在 E 沿对齐同 UID 完整 sink 和实际 E.fire。现有覆盖器只在检查后的实际 D2.fire 采 held_e_history.same 及对应 half_order_x_held_e。"
    completion: "恢复 ready 时 A 的 D2 以原 UID、实测 sink、独立半块和元数据恰好接受一次。对 A 对账两次 D.fire、一次 E.fire。随后按序交付并结清后继，检查三个静默沿。"
    control: "沿用 GB-D-HELD-E-NONE 和 GB-D-HELD-E-OTHER 对照。比较器拒绝 E 引起提前消费、丢失或改变 D2，清错槽及后继抢占。首拍前、错 sink 和重复 E 属于资格检查。"
  - id: GB-D-HELD-E-NONE
    requirement: P-D-HELD
    checkpoints: [CK-HELD-E]
    status: active
    stimulus: "两种 isKeyword 分别建立合法 GrantData 首拍已实际接受、次拍背压及后继排队，整个等待和恢复余拍窗口 Slice 令 io_e_valid=0。"
    expected: "D 第二拍字段及半块每沿稳定，等待无 D.fire。放行后只结清 D 余拍，A 的有效槽和 E 账仍在。同址查询保持拦截。"
    oracle: "锁定补充规格 14–16、27–28、37–48 行及独立 D/E 账和半块表。"
    observation: "同沿采 D 和 E，恢复后在 D.fire 比较原响应，并持续观察 16 槽与 blockB。"
    completion: "先确认 D 完成时 A 的 E 仍未结，再单独用先前实际 sink 合法确认并核对清账，结束后无额外 D。"
    control: "与同 sink 清账对照。二拍 D.fire 自动清 E，或等待 E 才允许恢复交付的错误模型须报告差异。"
  - id: GB-D-HELD-E-OTHER
    requirement: P-D-HELD
    checkpoints: [CK-HELD-E]
    status: active
    stimulus: "两种 isKeyword 分别先完成 B 的合法 D 交付并保留 E。随后接受不同地址和 sink 的 A 首拍，保持 A 第二拍背压并排入后继。Slice 对 B 送对应实际完整 sink。"
    expected: "B 的实际 E.fire 仅清 B。A 的槽和查询保持，A 的第二拍字段、数据和原身份稳定且零 D.fire。恢复时原 A 余拍先交。"
    oracle: "锁定补充规格 14–16、27–28、37–48 行。用预设路由目标 B、实际完整 sink 与独立入口槽和数据历史分开计算。"
    observation: "同沿采 B 的 E 和 A 的全部 D 字段，沿后检查所有槽和两地址查询，之后采接受 A 余拍与后继的 D.fire。"
    completion: "精确结清 B 的 E、A 的余拍及后继。随后单独确认 A，核对其 E 账只被自己的 E.fire 清除。"
    control: "用不同 UID、地址和 sink 区分按当前 D 头清槽、任意 E 清所有槽和 E 改写保持拍等错误。"
  - id: GB-E-TRACK
    requirement: P-E-TRACK
    checkpoints: [CK-E-TRACK]
    status: active
    stimulus: "MainPipe 以预算内入口给多个可辨地址，先完成各自合法 D，保留无关槽。Slice 送目标实际 sink 的 E 形成空洞，再送新 UID 验证复用。另用沿前已有空槽且与 E 目标不同的许可例安排同沿新入口和 E。"
    expected: "候选规则在沿前空槽集合选择最小索引并写入主 set/tag。E 仅撤销其目标有效位，新分配和无关槽用各自地址，D 的公开 sink 映射到对应 UID 的槽。"
    oracle: "锁定补充规格 28、45–48 行。用独立集合和每槽分配代次刻画候选实现。完整 E 身份源自已接受 D。具体分配政策保持 inferred。"
    observation: "沿前后比较 16 项 io_grantStatus_{0..15}_{valid,set,tag} 的有效性和有效地址，另比实际 D sink 与 E.fire。"
    completion: "比较形成洞、重用及异槽同拍前后，排尽各 UID 的 D/E 并核对新旧账彼此隔离。"
    control: "制造非零槽和中间空洞。选择高空槽、从合并任务取地址、清相邻槽或使用沿后快照做前态均应检出。"
  - id: GB-B-QUERY
    requirement: P-E-TRACK
    checkpoints: [CK-B-QUERY]
    status: active
    stimulus: "MainPipe 建合法 Grant 跟踪，ReqArb 角色依次送完整 set/tag 命中、同 set 异 tag、异 set 同 tag 与全失配。用实际合法 E 清目标并再查。若版本化生产史许可同地址多个槽，再分次清两个匹配。"
    expected: "候选 blockB 等于有效槽中完整地址匹配的存在性。单字段命中及失效槽残地址均为 0。许可的同址多槽一直保持到最后一个匹配清除。"
    oracle: "锁定补充规格 28、45–48 行和输入侧独立有效地址集合。父级 Probe 资格保持 OPEN。"
    observation: "稳定 io_fromReqArb_status_s1_sets_1、io_fromReqArb_status_s1_tags_1 后组合采 io_toReqArb_blockSinkReqEntrance_blockB_s1，另记 E 与槽更新沿。"
    completion: "比较查询变化及清槽后地址状态，结清 D/E。没有同址许可时保留对应 GB-B-DUPLICATE 缺口。"
    control: "单独翻一位 set 或 tag，保留另一个字段相同，拒绝 OR 匹配、忽略 valid 或首个同址槽离开即放行。"
  - id: GB-B-DUPLICATE
    requirement: P-E-TRACK
    checkpoints: [CK-B-QUERY]
    status: deferred
    stimulus: "待证明 MainPipe/MSHR 可在一个 Grant 的 E 未结时为同一完整 set/tag 分配第二个不同 sink，再依次完成实际 D 和各自合法 E。"
    expected: "两槽均有效时和仅清一槽后均匹配，清最后一个匹配才解除该地址的 blockB。"
    oracle: "锁定补充规格 28 行与独立有效地址多重集合。生产许可待当前父级合同。"
    observation: "沿前后两个槽有效、完整地址、各自 E.fire 和稳定的 io_toReqArb_blockSinkReqEntrance_blockB_s1。"
    completion: "取得合法两 UID 历史后分别清账，核对每次组合变化。"
    control: "正确规则输出 1、1、0，按地址一次清空的错误规则在中点输出 0。"
    reason: "同址重复分配的当前生产可达性未证实。由 MainPipe/MSHR 提供锁定编码和两路实际准入轨迹或互斥规则。"
  - id: GB-H-FLOW
    requirement: P-PREFETCH
    checkpoints: [CK-PREFETCH]
    status: active
    stimulus: "MainPipe 以预算内合法本地预取 HintAck 走 io_d_task_valid。H 消费者分别令 io_prefetchResp_ready 高以空态直通，低以停车，或在已有积压但未满时与新入口同沿消费。D ready 独立变化，允许的非本地 HintAck 作为独立对照。"
    expected: "每个合法 H 入口形成一笔无载荷通知。空且 ready 可同沿 H.fire，空且不 ready 保存到后续。非满同拍新旧进出后按独立事件数结余。隔离的 H 样本无 D/E 副作用。"
    oracle: "锁定补充规格 24、29、42–43 行及独立 H 事件守恒。候选队列深度 10。H 叶级没有请求身份。"
    observation: "入口与 H ready/valid 同一上升沿之前采样，D/E 同拍采集，沿后记录等待有效和槽。"
    completion: "恢复 H ready，累计实际 H.fire 等于合法输入通知数，排空后观察 H valid 低及零意外 D/E。"
    control: "同一合法 H 类对照 ready 高低，检测错过同沿、直通双计、D ready 门控或丢掉非满并发的后续积压。"
  - id: GB-CAPACITY
    requirement: P-ADMISSION
    checkpoints: [CK-CAPACITY]
    status: active
    stimulus: "ReqArb/MainPipe 角色建立有预算且可重放的独立 D FIFO、E 待确认或 H 积压，隔离其他资源。按邻点表施加合法阶段项及 D/E/H 握手，固定 B 查询另作独立对照。"
    expected: "候选普通 D 达标同时屏蔽 A/C，普通 E 或 H 达标屏蔽 A 且 C 随 D。MSHR 对三项前瞻取或。被保持的 D 余拍不占 FIFO。等号和不可达上邻点保持 gap。"
    oracle: "锁定补充规格 30、42–44 行与阶段 3 的候选关系。用任务与首 D.fire 差、跟踪分配与合法 E.fire 差、H 入口与 H.fire 差独立重建。阈值字符化不确立等号规范。"
    observation: "采沿前入口、D/E/H 和四阶段，沿后采稳定的 blockA_s1、blockC_s1、blockMSHRReqEntrance 与 B 的独立反馈。"
    completion: "各可达邻点保留完整先行事件及反馈，按六组分别标未到达或缺来源，退出前结清本地队列和 E。"
    control: "分别变动一项资源且其余低于相关比较阈值，可拒绝漏 E/H、将保持拍计入 D、B 参与容量等错误。"
  - id: GB-PIPE-CLASS
    requirement: P-ADMISSION
    checkpoints: [CK-PIPE-CLASS]
    status: active
    stimulus: "从合法在途历史建立四组 io_pipeStatusVec_{1..4}_{valid,bits_channel}。固定队列基数与其他阶段，逐级变动一项已许可编码的 valid，再组合独立合法的在途项。两个有效位同时置位需要具名许可。"
    expected: "候选 D 贡献来自每个 valid 的 bit0 或 bit2，单阶段计一次。E/H 只计 valid 的 bit0。valid=0 时保持的原编码没有阶段贡献。取足以分辨反馈的合法邻点。"
    oracle: "锁定补充规格 30 行及设计 CK-PIPE-CLASS 的候选类表。用许可的在途事务类型集合建账，具体 channel 发射和准入仍待 ReqArb/MainPipe。"
    observation: "稳定各阶段记录后组合读取 A/C/MSHR，沿前同时保存完整 valid 与 channel[2:0] 和相关占用史。"
    completion: "每个阶段有可区分的许可对照或缺口。最终所发任务与实际交付分别结清。"
    control: "保持 bits 改 valid 与更换 bit0/bit2 类。检测漏阶段、计入无效项、错误计入 bit2 的 E/H 及已许可时 D 重计。"
  - id: GB-RESET
    requirement: P-RESET
    checkpoints: [CK-RESET]
    status: active
    stimulus: "空闲对照和合法忙态分别建立。忙态含首 D.fire 后的第二拍背压、另一个排队 D、待 E 和 H 积压。环境撤销 task/E/四阶段 valid，隔离旧响应，在工作上升沿之间拉高 reset，再释放并送不同的新 UID。"
    expected: "候选异步稳定后 D/H valid 和 16 槽 valid 清零，隔离输入下 A/B/C/MSHR 回到空态。16 槽 set/tag 归零单列锁定实现观察。新合法 UID 可独立交付，尾窗旧事件为零。"
    oracle: "锁定补充规格 31 行与设计 CK-RESET 的复位观察。独立取消账和新入口固定值作比较。公开槽地址归零依据 RTL 407–456、1101–1148 行，父级复位隔离仍 OPEN。"
    observation: "在断言前、异步稳定后且下一工作上升沿之前、释放后分别观察 io_d_valid、io_prefetchResp_valid、槽、反馈及新 D/H/E 事件。"
    completion: "按隔离前提登记旧未交付债务已取消，结清新 D、合法 E 和 H。复位前已比较的首拍保留原历史。"
    control: "保留旧 valid、复用旧余拍、漏新 D 或把旧 E 记入新 epoch 都应触发错误。无效 D 载荷及 RAM 残值不作比较。"
  - id: GB-E-FIRST-LOCAL-BINDING
    requirement: P-D-FIRST-ACK
    checkpoints: [CK-D-FIRST-ACK, CK-HELD-E]
    status: deferred
    stimulus: "取得绑定位点的真实 MissQueue D 接收与停顿、GrantAck 发射、Slice 路由及 GrantBuffer 到达轨迹。"
    expected: "锁定 Correction 提供首拍后发 E 的时序依据。此处确认集成消费者的实际背压、E 送达和 refill/消费者义务。"
    oracle: "锁定 Correction 第 3–31 行及 inputs/docs/grant_buffer.md:37–41。端到端背压和实际消费由对应集成证据支持。"
    observation: "取实际 D 首拍、MissQueue 首拍状态与 sink、父级 E 生成及路由、叶级 E.fire 和 D 余拍。"
    completion: "同一 UID 对账跨层 D/E 接收和 refill 完成，检查实际路由和消费者最终义务。"
    control: "区分首拍受阻、已接首拍和已完成双拍，核对实际有效资格及接收轨迹。"
    reason: "叶级用例由测试端施加 D2 背压。仍需 MissQueue 与 Slice 负责人提供实际父级轨迹以及消费/回填的结束证据。"
  - id: GB-E-NEGATIVE
    requirement: P-D-FIRST-ACK
    checkpoints: [CK-E-DIAG]
    status: out-of-domain
    stimulus: "用 GB-E-AFTER-D、GB-E-FIRST 的正向合法跟踪作基准。逐次替换一个事件或资格，覆盖首拍仅 valid、缺首拍、同沿才首次接受、未分配 sink、错目标、低四位相同的高位别名、重复及过期分配或复位世代。负记录在验证设施比较前拦截。"
    expected: "资格检查拒绝每个突变并定位目标和原因。若另获端口诊断授权，采原样 E 输入及全部槽、blockB、D 保持表象，记录锁定实现如何响应。"
    oracle: "独立计划的目标 UID、前序真实 D 接受账、完整 sink 及路由世代。叶级仅提供 sink，硬件对非法输入的响应无独立协议预期。"
    observation: "比较入口资格错误位置。受控引脚观察按独立选择记录 E.fire 和沿后槽以及 D/B，功能证据保持分开。"
    completion: "每个突变走与合法样本相同的资格路径并被明确拒绝。端口诊断若实施按其范围收尾。"
    control: "合法异 sink 目标 B 应被接受。保持路由计划为 A 并把采样 sink 改成 B 应拒绝。只改有来源的世代才能区分完整 sink 相同的陈旧返回。"
    reason: "这些记录违反先前实际接受、唯一未确认身份或完整路由身份。承接为验证设施负对照及获许可的端口诊断。"
  - id: GB-PORT-PRESSURE
    requirement: OPEN-LEGAL-DOMAIN
    checkpoints: [CK-INPUT-LEGAL, CK-D-FIFO, CK-E-TRACK, CK-PREFETCH, CK-PIPE-CLASS, CK-WIDTH]
    status: out-of-domain
    stimulus: "仅在另有诊断授权时，由隔离叶级环境构造预态已满强送 D/H、满 E 槽强分配、同槽清分配、未知 opcode、未许可 mergeA/fromL2pft、channel 多位、param 高位或 sink 别名。记录与同路径合法非满、已知编码样本的差别。"
    expected: "记录静态候选表象及触发条件，例如沿前满状态、默认槽 15、同槽清 valid 优先、失效槽地址残留与投影。具体是否生产可达由各自 OPEN 项判定。"
    oracle: "锁定闭包 RTL、设计 CK-INPUT-LEGAL 和输入字段位宽只界定诊断表象。"
    observation: "采同沿 task、D/E/H/阶段及沿后槽反馈，保留完整原始位和未许可前态。"
    completion: "完成指定定向诊断后恢复隔离。记录刺激、可见结果、合法对照和适用边界。"
    control: "用有预算及合法映射样本证明相同观察路径可比较。未许可样本单独标诊断。"
    reason: "未证明或违反生产准入、编码和路由约束。由 MainPipe/MSHR、ReqArb 和 Slice E 路由决定后续是否有生产场景。"
  - id: GB-WIDTH
    requirement: OPEN-WIDTH
    checkpoints: [CK-WIDTH]
    status: deferred
    stimulus: "待 MainPipe/MSHR、Slice 路由和 D 接收方给出同低不同高位的合法场景，ReqArb/SourceB 提供跨地址映射样本。"
    expected: "按消费者合同逐项检查 param[2] 到公开 [1:0] 的意义、合并 opcode 扩展、8 位 D/E sink 及其命名空间、10 位 set 和 30 位 tag 的范围。"
    oracle: "锁定补充规格 14–16、45–48 行与 RTL 投影锚点。独立合法位域、扩展或重建条文待取证。"
    observation: "采入口原始位、D.fire 公开位、E.fire 全 sink 与槽/查询地址，并对齐父级重建。"
    completion: "取得版本化编码、编解码和消费规则，补区分样本或独立证明某高位无适用语义。"
    control: "保持低位相同仅变合法高位，错误截断和别名路由产生可辨消费者结果。"
    reason: "公开投影可观察，合法高位及切片消费者意义未确定。由 MainPipe/MSHR、Slice E 路由、D 接收方和 ReqArb/SourceB 取证。"
  - id: GB-OBSERVATION
    requirement: OPEN-OBSERVATION
    checkpoints: [CK-OBSERVATION]
    status: deferred
    stimulus: "待 Slice/D 接收者、本地预取端与 ReqArb 绑定必要的 D size、内部元数据、H 归属、队列计数和实际消费观测。"
    expected: "对适用的字段检查实际接线或重建值，按真实请求归属对账 H。叶级有效字段和事件数保留其独立比较。"
    oracle: "锁定 RTL 49–224、724–764、979–1008 行界定叶级可见性。实际需要的字段与重建规则由消费者提供。"
    observation: "结合叶级 D/H/E 事件、grantStatus、反馈和真实消费者字段或接受沿。"
    completion: "取得接线、重建/匹配规则和轨迹，或逐项取得独立不适用证明，确认缺位不会掩盖应比语义。"
    control: "用缺字段比较器或默认值替代实际样本的变体检出漏比较。"
    reason: "D size、部分 meta、H 的请求身份、内部计数和父级握手缺直接叶级观察。由绑定的消费者和集成负责人补证。"
  - id: GB-CAPACITY-EQUAL
    requirement: OPEN-CAPACITY
    checkpoints: [CK-CAPACITY-EQ]
    status: deferred
    stimulus: "取实际可达的六组阈值减一、等于、加一，其他资源保持隔离。阶段值来自真实合法在途史。"
    expected: "锁定实现每组三点候选为 0、1、1。发布措辞“超过”对应 0、0、1。记录两者在等号处的不同，等待适用独立条款才判规范。"
    oracle: "锁定补充规格 30、42–44 行、RTL2Spec 238–258 行及质量复核 22、40 行。规则及合法上邻点均需版本绑定."
    observation: "按接受沿对齐历史占用，在对应稳定组合窗采 A/C/MSHR。"
    completion: "设计负责人确认门限、等号和适用配置，父级证明所需前态可达，再按六组各自对账。"
    control: "仅替换超过/达到规则，在等号中点必须改变同一个被隔离的反馈。"
    reason: "发布措辞与锁定实现等号各自有据，缺适用独立条款及部分边界的合法在途轨迹。"
  - id: GB-PARENT-ADMIT
    requirement: OPEN-PARENT-ADMISSION
    checkpoints: [CK-PARENT-ADMISSION]
    status: deferred
    stimulus: "ReqArb/MainPipe 在当前 Slice 配置提供临界容量、已有在途、竞争及合法同时释放与占用轨迹。"
    expected: "以父级合同按请求 UID 对账真实接纳、资源保留、各阶段及最终入口到达和完成。"
    oracle: "锁定补充规格 6–16、30 行说明责任边界。待独立的父级准入合同和锁定接线。"
    observation: "采父级请求 ready/valid 接受、四阶段、叶端入口、叶级 A/C/MSHR 及后续 D/E/H。"
    completion: "取得 ReqArb/MainPipe 的准入和无损证据，关闭对应临界历史及上邻点可达性。"
    control: "同一负载比较有预算、无预算和在途竞争，拒绝用叶级 valid 或屏蔽值代替真实父级接受。"
    reason: "当前缺锁定父级预算、仲裁接线和可观测的逐 UID 临界轨迹。由 ReqArb/MainPipe 和 Slice 负责人提供。"
  - id: GB-PROBE
    requirement: OPEN-PROBE
    checkpoints: [CK-PROBE]
    status: deferred
    stimulus: "从当前 Slice 和 SourceB 取得真实合法待发 Probe，对应地址存在有效 Grant 槽。随后合法 E 定向清最后一个冲突槽，Probe 接收端保持一段背压再放行。"
    expected: "按父级规则核对清槽、组合 blockB 解除、SourceB 寄存资格及实际 B.fire 四个不同事件与地址。"
    oracle: "锁定补充规格 8–10、45–48 行与 SourceB.scala:77–95、112–116 的取证位置。实际消费者合同待取证。"
    observation: "同时观测实际 E.fire、grantStatus、blockB、SourceB 资格和 B valid/ready 与完整地址。"
    completion: "在绑定当前配置的轨迹中比较释放与等待并完成真实 B 握手，复核反向冲突保持。"
    control: "比较仍冲突、解除后仍背压和实际传输三类，拒绝把组合去断言计为 B 消费。"
    reason: "叶级能比较地址冲突，缺 SourceB 当前释放规则和真实 B 接受轨迹。由 SourceB/集成负责人补齐。"
  - id: GB-LEGAL-DOMAIN
    requirement: OPEN-LEGAL-DOMAIN
    checkpoints: [CK-INPUT-LEGAL]
    status: deferred
    stimulus: "从锁定 MainPipe/MSHR/ReqArb 及 Slice E 路由取得正反生产轨迹，覆盖 opcode、mergeA 和 fromL2pft、错误位、阶段 channel、满前态和 E 的合法先行历史。"
    expected: "比较生产者许可、发射原始位、实际叶级接受和各通道交付，补每个未分类组合的许可或独立排除依据。"
    oracle: "锁定补充规格 6–16、45–48 行和阶段 3 的 CK-INPUT-LEGAL。独立生产许可由对应模块提供。"
    observation: "保留生产者决策和预算、实际 io_d_task_valid 快照、D/H 接受与 E 路由及 E.fire。"
    completion: "每个拟用组合都有绑定的许可及可达性证据。尚不明者留 gap，已确认越界者归隔离诊断。"
    control: "正向许可和单条件差异的负样本使用同一资格规则，核对超预算、错误码、错误组合和过期 E 的拒绝。"
    reason: "本地生产者的完整编码、预算、并发许可和 Slice E 路由原件待各承接方提供。"
  - id: GB-CONSUMER
    requirement: OPEN-CONSUMER
    checkpoints: [CK-CONSUMER]
    status: deferred
    stimulus: "取得当前绑定的单拍、双拍背压、两个可辨 UID、本地预取及忙态复位轨迹。包含相同完整 sink 在新分配或新 epoch 被复用的正例和有来源的陈旧返回负对照。"
    expected: "逐 UID 比较 MissQueue 重组与错误处理、E 实际生成/路由、H 消费与预取归属以及复位隔离。新旧事务即使全 8 位 sink 相同也按独立会话与代次区分。"
    oracle: "锁定补充规格 6–16、37–48 行及各消费者待提供的独立规则。叶级测得的 E sink 没有会话或代次字段。"
    observation: "追踪 D.fire 至消费完成、原始 E 生成和路由至叶级 E.fire、H.fire 至请求完成，记录两侧身份与各自边沿。"
    completion: "由 MissQueue、Slice E 路由、预取和复位负责人提供锁定合同和当前集成轨迹，逐项结清或证明按合同取消。"
    control: "两笔 UID 与相同 sink 跨代对照会拒绝错路由、旧 E 当新 E 及把叶级握手记为端到端完成的错误输入。"
    reason: "当前只有叶级边界可观测。缺消费者接线、发射与实际完成轨迹，叶级完整 sink 不能区分复用后的世代。"
  - id: GB-TILELINK-SOURCE
    requirement: OPEN-TILELINK-HANDOFF
    checkpoints: [CK-TILELINK-SOURCE]
    status: deferred
    stimulus: "操作者将适用的 SiFive TileLink Specification 1.8.1 纳入启动输入并重启核对 §4.1、§§9.3.7–9.3.9 和表 40。用合法单拍 Grant 与双拍 GrantData 完整交付后确认作为通用对照。"
    expected: "原文复核后按适用消息确认接受条件、sink 与多拍义务。将本配置首拍后但余拍前 E 的消费者资格单独用锁定 MissQueue 和 Slice 取证。"
    oracle: "operator_inputs/legacy-handoff/grant-buffer-tilelink-handoff-2026-12-11.md:3–7 是可读的条款索引，独立原件当前缺席。"
    observation: "对应叶级 D.fire 的逐拍消息、完整 sink、E.fire 的接受周期与先行历史，另索引实际父级资格边沿。"
    completion: "锁定原件版本和条款语境，复核已规划对照的适用范围，并保留本地任务类和复位的各自 OPEN。"
    control: "用 D valid-only、真实 D.fire、完整 D 后确认和未交付余拍四类区分通用接受和本地候选。"
    reason: "协议 PDF 或独立全文未列入启动输入，交接只定位通用条款。由操作者提供适用 SiFive 原件，配置消费者与路由由集成负责人提供。"
```
