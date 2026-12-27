
# l_credit2_decoupled 设计规格

## 本次 DUT 与基线

本规格用于复验 `dut:l2/l_credit2_decoupled` 的叶块 `LCredit2Decoupled`。权威基线来自工作区根 `baseline.json`：XiangShan 公开主线 commit `9b0eeb0a578200b0cff50e0f03f10d459adef1ab`（`public-9b0eeb0a5`），配置 `DefaultConfig`，DUT 名 `l2/l_credit2_decoupled`，RTL top 为 `LCredit2Decoupled`。本规格只覆盖该配置下提供的叶块闭包，不把叶块结果扩展为整核或端到端链路验收。

| 参数或结构 | 当前取值 | 依据与边界 |
| --- | --- | --- |
| 顶层参数 | 无参数化顶层端口或实例参数 | `inputs/rtl/LCredit2Decoupled.sv:46-70`；配置固定为 `DefaultConfig`。 |
| 队列闭包 | `LCredit2Decoupled.queue: Queue4_CHISNP` 与 `queue.ram_ext: ram_4x115` | `inputs/rtl/LCredit2Decoupled.sv:126-161`、`Queue4_CHISNP.sv:134-157`。 |
| FIFO 容量 | 4 槽 × 115 位；2 位读写指针、1 位满状态、3 位占用计数 | `inputs/rtl/Queue4_CHISNP.sv:83-107,134-173`。 |
| 本地 credit 状态 | 3 位 `lcreditInflight`、3 位 `lcreditPool`；复位值分别为 0 和 4 | `inputs/rtl/LCredit2Decoupled.sv:75-100`；这是实现观察，不是独立 oracle。 |
| 数据端口 | 115 位入口 flit；输出 14 个字段合计 115 位 | `inputs/rtl/LCredit2Decoupled.sv:46-70,126-165`。 |
| 控制端口 | 2 位 `io_state_state`；1 位发放、结清与目标握手信号 | `inputs/rtl/LCredit2Decoupled.sv:46-70,77-80,162-165`。 |

本次 `UTProject(action="inspect")` 盘点结果见 `ut_project/results/input_inventory.json`。三份 RTL 共 434 个物理行，当前指纹与 `baseline.json` 一致：

| 闭包文件 | 当前 SHA-256 |
| --- | --- |
| `inputs/rtl/LCredit2Decoupled.sv` | `937f50a53f1b6debd9e5f3899cc485fd064288a57597b09785f6f0ab04d9e71f` |
| `inputs/rtl/Queue4_CHISNP.sv` | `3fd1a463360b5bd40ee2921330cd89f0ed010d945f2916ffee042e295b200ef5` |
| `inputs/rtl/ram_4x115.sv` | `c01195d3e6ca99adf7de9bc98dae3df592d23b96b53b322d2a69993145668784` |

`ucagent-ut.yaml` 登记的受管构建配方以 `inputs/rtl/LCredit2Decoupled.sv` 为主源，附加 `Queue4_CHISNP.sv` 与 `ram_4x115.sv`，top 固定为 `LCredit2Decoupled`，`timing: false`，无附加 include 目录或 RTL 宏。`ut_project/workspace.json` 登记测试入口为 `tests`、环境入口为 `env/__init__.py`，唯一 fixture 根为 `conftest.py`。当前阶段不构建、不执行测试，也不以骨架文件存在代替环境或功能验证。

## 历史来源与真实变更

`previous_project` 是只读的原交付参考，其设计规格 SHA-256 为 `e182279f5bf8e021cd03d87536bcc7592294d2ede03ab1cc602ae1bcedbbc66e`，验证规格 SHA-256 为 `54bf5dc58b6abdaeaeb89ca01087935be7fa831e4aea22274fb371f75edffc74`，均与 `baseline.json` 的 `prior_files` 一致。原交付对应 `task-000087`、基线 `public-292ba8ef6 / DefaultConfig`，`prior_verdict` 为 `INCOMPLETE`；历史汇总包含 51 个 `PASS` 自检记录和 14 个 `UNCERTAIN` 功能记录，不能转写成本基线的通过证据。

原设计规格记录的三份 RTL 指纹均不同于当前基线。`previous_project` 中没有旧 RTL 副本，因此当前工作区不能重建两个 commit 的精确逐行源码 diff。本阶段已用当前三份 RTL 对照原设计规格的接口、字段和候选行为描述：顶层名称、端口形状、4×115 队列闭包、字段切片及主要状态结构在描述层面对应；这只能登记为“候选行为对应”，不能证明语义未变，也不能替代当前基线的构建和实跑。原交付验证规格中保留的首轮 10 `FAIL`、3 `UNCERTAIN` 及后续定向 13 `UNCERTAIN` 只作历史失败/反例线索，后续阶段须在新结果目录逐项重建节点对应和真实判定。

## 责任边界与观察面

`LCredit2Decoupled` 本层负责维护本地 credit 池与已发未用额度、按本地额度接受入口 flit、通过 4 槽 FIFO 保存顺序、呈现有效非零队首及十四字段、在本地消费有效零 opcode 队首，并给出登记发放和当前额度结清指示。`Queue4_CHISNP` 与 `ram_4x115` 是本次 DUT 闭包内的存储实现；其内部使能和指针可由环境观察或诊断，但 expected 必须来自独立账本，不能由内部状态自证。

| 行为面 | 本层责任 | 上游、下游或父级承接 | 当前依据状态 |
| --- | --- | --- | --- |
| 发放与额度 | 根据沿前预算、队列占用和 2 位链路编码登记 `io_in_lcrdv`，按入口接受更新本地账本 | 链路控制产生合法状态与转换；发送端确认如何采样和消耗 credit | 当前只有 RTL 候选规则；独立协议和状态合同缺失，`open`。 |
| 入口接受与写入 | 依据同一复位区间内先前额度接受 `io_in_flitv`，与 FIFO 写入交接 | 发送端保证采样窗口、编码和许可；DUT 无入口 ready 或逐笔确认 | 当前只有 RTL 候选规则；独立发送合同缺失，`open`。 |
| FIFO 与容量 | 按顺序保存和移除条目，维持空、满、并发、回绕及净占用关系 | 通用容量归纳证明和局部满时路径需独立检查或证明 | 有限行为可由后续测试检查；普遍性证明仍 `open`。 |
| 非零交付 | 组合呈现有效非零队首；反压保持；`valid && ready` 沿唯一交付十四字段 | 下游驱动 ready 并解释、接收字段；持续反压进展由父级/下游合同承接 | 字段物理传递可从端口检查；协议语义与进展界限 `open`。 |
| 零 opcode 项 | 有效零队首按顺序内部移除并屏蔽外部交付；空队列残留零不得消费 | 生产端及协议负责人确认零编码是否合法及其系统语义 | 当前只是实现候选规则，`open`。 |
| 额度结清 | `io_reclaimLCredit` 组合反映本地已发未用额度是否为零 | `LinkMonitor` 负责何时读取、是否还需 FIFO 排空以及回收/切换动作 | 父级回收合同缺失，`open`。 |
| 异步复位 | 高有效异步复位清除本地额度历史、发放登记与 FIFO 逻辑队首；RAM 数据可残留但不得成为有效旧交付 | 父级负责复位树、释放顺序、跨域同步和两端旧额度/旧事务作废 | 本地候选响应可测；端到端协调 `open`。 |

本闭包没有单独的 flush、replay、cancel、error 或逐 flit 响应端口。上游与父级负责把合法事务送入 DUT，并依据链路状态、credit 和回收条件决定何时发送或切换；下游负责 ready 及握手消费。跨域同步、旧额度作废、父级回收、消费者字段语义和端到端有界完成不由叶块单独证明。

## 主要风险与未决项

| 编号 | 风险或缺口 | 影响 | 承接方与关闭条件 |
| --- | --- | --- | --- |
| `OPEN-SPEC-01` | 启动输入中没有独立协议或接口合同；当前输入只有三份生成 RTL，`input_inventory.json` 的 `documents` 为空 | 链路状态合法域、credit 采样与使用、opcode/字段语义、零项含义和父级回收时机都不能标为 `confirmed` | 设计/接口负责人提供适用修订版、父级接口合同及生产者/消费者本地材料；重新纳入受控输入后，将受影响要求由 `open` 更新为可独立确认的依据。 |
| `OPEN-ENV-01` | 父级时钟与跨域处理、复位释放、两端旧 credit 作废及下游 ready 等待界限缺少证据 | 不能由叶块端口证明端到端复位协调、父级回收或普遍最终交付 | `LinkMonitor`、时钟复位负责人及两侧端点提供当前基线连接、同步、复位和余额管理合同，并给出集成轨迹或证明。 |
| `OPEN-VERIFY-01` | 当前基线尚无受管构建、环境、独立 oracle、执行和覆盖证据 | 文档与旧基线结果不能证明当前 RTL 正确 | 后续阶段在新 `ut_project/results` 目录完成构建、环境/模型/checker 自检、定向与稳定全量，逐项绑定当前 run/nodeid 与覆盖。 |
| `OPEN-REACH-01` | 容量关系、请求与实际写入同沿、满时禁止接受等候选性质涉及跨周期推导 | 有限用例不能关闭所有复位可达历史 | 在真实顶层绑定下组织容量归纳检查，保留空、满首次释放、未满并发和回绕见证；必要时提供同配置独立证明。 |
| `OPEN-CHECKER-01` | 余额、占用、请求、实际写读和内部零项选择未全部由顶层导出 | 仅看公开输出可能无法区分“空队列无消费”和“有效零项静默消费”，也可能漏掉请求与写入不一致 | 后续阶段核对原生可见性或同配置等价绑定，保留实际采样相位和分辨力盲区；不能把内部信号当 expected。 |
| 历史源码差分限制 | 当前工作区只有新 RTL，`previous_project` 不含旧 RTL，无法生成精确源码 diff | 只能确认当前文件指纹改变并对照旧规格描述，不能宣称变更集合已完全识别 | 后续以当前 RTL 重新建立行为映射并实跑；若需精确提交差分，由来源仓库负责人提供两个 commit 的受控源码。 |

## 合法输入与观察精度

当前没有独立资料，因此所有从 RTL 推出的行为都只能登记为 `inferred`，涉及生产者、消费者或父级合同的要求保持 `open`，本阶段没有 `confirmed` 功能要求。后续测试至少区分两类刺激：一类是从复位后通过真实端口和已登记额度构造的叶块可达历史；另一类是端口压力或隔离探针，例如零余额入口、未证实的状态编码/切换、任意字段组合或复位重合沿。隔离探针可以检查本地反应，但不得冒充生产合法场景或协议正确性证明。

后续观察需在同一上升沿区分沿前输入/队首快照和沿后登记输出/新状态。公开端口可直接观察 `io_in_lcrdv`、`io_out_valid`、`io_out_ready`、十四输出字段、`io_reclaimLCredit`、入口 `io_in_flitv`/`io_in_flit` 和状态输入。内部余额、FIFO 占用、请求、实际写入、读位置及零项选择不是顶层接口；若后续阶段无法绑定，须用能区分错误行为的后续身份或额度后果检查，并保留观察盲区，不能静默补零或以 DUT 内部状态生成 expected。

## 顶层端口与字段承载

下表方向均相对于 `LCredit2Decoupled`，物理声明位于 `inputs/rtl/LCredit2Decoupled.sv:46-70`，共 6 个输入与 17 个输出。`io_in_lcrdv` 是上升沿后的登记输出；`io_out_valid`、十四数据字段和 `io_reclaimLCredit` 是组合输出。除复位传播外，端口只在 `clock` 上升沿形成状态转移。

| 精确端口 | 方向与位宽 | 源码写者或读者 | 本层与外部责任边界 |
| --- | --- | --- | --- |
| `clock` | 输入，1 位 | 驱动顶层、FIFO 与 RAM 的时序块 | 本地采样边沿；父级时钟关系与跨域同步不由叶块证明。 |
| `reset` | 输入，1 位 | 异步置位顶层与 FIFO 状态；RAM 无复位端口 | 本地逻辑清空由 DUT 响应；复位树、释放与两端协调由父级承接。 |
| `io_in_flitv` | 输入，1 位 | 参与 `accept` 并驱动 FIFO `io_enq_valid` | 上游在采样沿给出有效资格；DUT 无入口 ready 或逐笔确认。 |
| `io_in_flit` | 输入，115 位 | 在 `accept` 对应的 FIFO 写路径中被切片捕获 | 上游提供原始 flit；字段协议、合法 opcode 与发送许可尚缺独立来源。 |
| `io_out_ready` | 输入，1 位 | 在非零有效队首时参与 FIFO `io_deq_ready` | 下游决定是否接受当前非零项；解除反压的公平性或时延不由叶块证明。 |
| `io_state_state` | 输入，2 位 | 仅与编码 `2` 比较以形成候选发放决定 | 链路控制或父级提供状态；编码与合法转换合同缺失。 |
| `io_in_lcrdv` | 输出，1 位 | 由 `io_in_lcrdv_REG` 驱动 | 登记后的本地发放指示；无 ready 或确认，对端实际取样窗口待确认。 |
| `io_out_valid` | 输出，1 位 | 由队列非空且当前 opcode 非零形成 | 有效非零队首的直接观察；零项与空队列均不产生外部交付。 |
| `io_out_bits_*` | 输出，14 字段共 115 位 | 由当前 RAM 读地址经 FIFO 组合解包 | 仅在 `io_out_valid=1` 时具有事务语义；消费者字段解释与进展义务在外部。 |
| `io_reclaimLCredit` | 输出，1 位 | 组合比较 `lcreditInflight == 0` | 仅暴露本地已发未用额度是否为零；父级回收与切换时机不由叶块证明。 |

入口 flit 到 RAM 打包再到输出的全部物理映射如下。两侧均覆盖 115 位且无重叠，物理位宽本身不能证明字段协议语义或合法组合。

| 输出字段 | 位宽 | `io_in_flit` 位片 | RAM 位片 | 当前声明 |
| --- | ---: | --- | --- | --- |
| `io_out_bits_qos` | 4 | `[3:0]` | `[114:111]` | `LCredit2Decoupled.sv:54,130`；`Queue4_CHISNP.sv:159` |
| `io_out_bits_srcID` | 11 | `[14:4]` | `[110:100]` | `LCredit2Decoupled.sv:55,131`；`Queue4_CHISNP.sv:160` |
| `io_out_bits_txnID` | 12 | `[26:15]` | `[99:88]` | `LCredit2Decoupled.sv:56,132`；`Queue4_CHISNP.sv:161` |
| `io_out_bits_fwdNID` | 11 | `[37:27]` | `[87:77]` | `LCredit2Decoupled.sv:57,133`；`Queue4_CHISNP.sv:162` |
| `io_out_bits_fwdTxnID` | 12 | `[49:38]` | `[76:65]` | `LCredit2Decoupled.sv:58,134`；`Queue4_CHISNP.sv:163` |
| `io_out_bits_opcode` | 5 | `[54:50]` | `[64:60]` | `LCredit2Decoupled.sv:59,135,164`；`Queue4_CHISNP.sv:164` |
| `io_out_bits_addr` | 45 | `[99:55]` | `[59:15]` | `LCredit2Decoupled.sv:60,136`；`Queue4_CHISNP.sv:165` |
| `io_out_bits_ns` | 1 | `[100]` | `[14]` | `LCredit2Decoupled.sv:61,137`；`Queue4_CHISNP.sv:166` |
| `io_out_bits_doNotGoToSD` | 1 | `[101]` | `[13]` | `LCredit2Decoupled.sv:62,138`；`Queue4_CHISNP.sv:167` |
| `io_out_bits_retToSrc` | 1 | `[102]` | `[12]` | `LCredit2Decoupled.sv:63,139`；`Queue4_CHISNP.sv:168` |
| `io_out_bits_traceTag` | 1 | `[103]` | `[11]` | `LCredit2Decoupled.sv:64,140`；`Queue4_CHISNP.sv:169` |
| `io_out_bits_mpam_perfMonGroup` | 1 | `[114]` | `[10]` | `LCredit2Decoupled.sv:65,141`；`Queue4_CHISNP.sv:170` |
| `io_out_bits_mpam_partID` | 9 | `[113:105]` | `[9:1]` | `LCredit2Decoupled.sv:66,142`；`Queue4_CHISNP.sv:171` |
| `io_out_bits_mpam_mpamNS` | 1 | `[104]` | `[0]` | `LCredit2Decoupled.sv:67,143`；`Queue4_CHISNP.sv:172` |

## 观察点精度三向核对

三向核对分别检查独立语义、源码写者或读者、实际导出端口。当前没有独立文档，因此“语义”一列只能记录待确认责任，不能由端口形状反推正确性。

| 编号 | 内部字段或行为 | 源码写者或读者 | 实际导出与判断 | 关闭条件、承接与影响 |
| --- | --- | --- | --- | --- |
| `OBS-01` | 本地额度 `lcreditInflight[2:0]` 与 `lcreditPool[2:0]` | 顶层时序块写；`accept`、`lcreditOut`、结清比较读 | 未导出；`io_in_lcrdv`、后续接受和 `io_reclaimLCredit` 只给部分后果 | 后续通过内部绑定或可区分额度历史核对；expected 由独立账本生成。生产合法域仍归 `OPEN-SPEC-01`。 |
| `OBS-02` | FIFO 占用 `_queue_io_count[2:0]`、读写指针、满空状态 | `Queue4_CHISNP` 写；`lcreditOut` 与指针更新读 | 未导出；仅可通过容量行为和输出顺序间接观察 | 需要真实层级绑定或容量归纳；不能以 `io_reclaimLCredit` 代替占用。证明归 `OPEN-REACH-01`。 |
| `OBS-03` | `accept`、`queue.do_enq` 与 RAM `W0_en` | 顶层和 FIFO 组合生成；RAM 在写使能沿写入 | 均未导出；`io_in_flitv` 高不保证实际写入 | 必须区分接受请求和实际写入，并以后续唯一身份核对；盲区保留至可绑定或等价证明，见 `OPEN-CHECKER-01`。 |
| `OBS-04` | 队首有效、内部 opcode 与零项选择 `_GEN` | RAM 组合读，顶层比较 opcode；FIFO 指针在消费沿推进 | `io_out_valid` 屏蔽零项；无效时十四字段无事务语义 | 仅凭 `io_out_valid=0` 无法区分空队列与有效零项静默消费；需内部绑定或后续身份推进区分。零协议依据归 `OPEN-SPEC-01`。 |
| `OBS-05` | 发送端如何采样 `io_in_lcrdv` 并花费额度 | 顶层只登记输出，不接收对端确认 | `io_in_lcrdv` 为直接输出；对端余额和最早发送沿不在闭包内 | 需要发送端及同步连接合同，见 `LC2D-SOURCE-CREDIT`、`LC2D-RESET-COORDINATION`。 |
| `OBS-06` | `io_reclaimLCredit` 的父级使用与回收动作 | 顶层只比较本地 `lcreditInflight`；父级消费者未提供 | 输出可直接观察，但回收、切换和排空动作不在端口内 | 需要 `LinkMonitor` 合同和连接证据，见 `LC2D-PARENT-RECLAIM`。 |
| `OBS-07` | RAM 的 4×115 存储内容 | `ram_4x115` 条件写、组合读；无复位清零 | 不作为整体导出；仅当前队首经字段端口可见 | 复位后允许残留旧值，但 FIFO 有效状态必须屏蔽未写入槽；不能用残留数据生成 expected。 |
| `OBS-08` | 下游 `ready` 的生产条件和等待上界 | `io_out_ready` 只作为输入，叶块不产生它 | 反压期间 valid 和字段可直接观察；进展条件不导出 | 需要下游或父级公平性合同；有限测试只证明所驱动轨迹，见 `LC2D-SINK-PROGRESS`。 |

内部信号只用于观察、诊断或核对事件，不读取 DUT 内部状态作为 expected。源码中的位宽和分支用于确认当前实现事实；独立协议、字段语义、父级责任与合法生产域缺失时保持 `inferred` 或 `open`。

## 覆盖目标与退出约定

按 `COVERAGE-POLICY.json`（`ucagent-default-coverage-v1`）执行，不降低目标、不删除分箱、不扩大豁免：

- 当前基线的最终原始行覆盖率必须**严格大于 60%**。
- 原生覆盖门槛保持 **line ≥ 99%、branch ≥ 99%、toggle ≥ 90%**。
- Toffee 每个正权重 group、point、cross 的默认目标保持 **100%**；除非后续验证合同在取得独立依据后明确声明适用目标，否则不得自行降档。
- 必验功能场景、失败/反例、缺口审阅和真实完成义务保持有效；覆盖命中不能替代独立 expected、实际比较或事务结清。

本阶段只完成输入盘点与范围约定，不宣称任何硬件要求已验证。最终交付区分两种结论：

1. **报告交付**：允许如实披露未完成范围、真实 `FAIL`/`ERROR`/`XFAIL`/`XPASS`/`SKIP`/`UNCERTAIN`、未确认项和覆盖缺口；报告可结束，但不等于硬件通过。
2. **硬件通过**：必须同时满足当前基线的受管构建、全部必验场景的真实合法刺激与独立比较、完成义务、原始行覆盖率严格大于 60%、原生 99/99/90 门槛、功能 100% 目标以及失败和 OPEN 的关闭要求。任一必验项未满足、存在真实未归因 `FAIL`/`ERROR`、依据不足或覆盖不达标时，整体结论保持 `INCOMPLETE` 或按实际更严重结果记录，不能以残余登记自行豁免。

## 功能点与检查点方案

下列功能点把 14 条 requirement 拆成可独立判定的承诺，并与检查点方案一一对应。`inferred` 功能点仅定义当前基线的候选判据，测试历史必须由公开刺激和独立账本生成 expected；`open` 功能点尚不能形成 confirmed expected，只能保留合法域、集成接缝和关闭条件，不能用端口压力或 RTL 自证。

| 功能点 | 承诺摘要 | 关联 requirement | 关联检查点 | 当前判定边界 |
| --- | --- | --- | --- | --- |
| `FP-CREDIT` | 候选发放、沿后登记和本地额度收支 | `LC2D-CREDIT` | `CK-CREDIT` | 本层候选规则 `inferred`；状态与发送许可见 `FP-LINK-STATE`、`FP-SOURCE-CREDIT` |
| `FP-ACCEPT` | 已有额度下的接受资格、写请求与实际写入交接 | `LC2D-ACCEPT` | `CK-ACCEPT` | 本层候选规则 `inferred`；无顶层 ready/确认 |
| `FP-FIFO` | 四槽顺序保存、并发、满拒绝与模四回绕 | `LC2D-FIFO` | `CK-FIFO` | 本层候选规则 `inferred`；普遍归纳另见 `FP-CAPACITY` |
| `FP-CAPACITY` | 余额、池与占用的跨周期守恒及释放相位 | `LC2D-CAPACITY` | `CK-CAPACITY` | 有限轨迹待后续核对；普遍证明仍 `open` |
| `FP-DELIVERY` | 非零队首十四字段呈现、反压保持和单次握手 | `LC2D-DELIVERY` | `CK-DELIVERY` | 物理传递候选 `inferred`；字段协议见 `FP-FLIT-SEMANTICS` |
| `FP-ZERO` | 有效零 opcode 按序静默移除且不外送 | `LC2D-ZERO` | `CK-ZERO` | 本层候选规则 `inferred`；零编码合法性 `open` |
| `FP-RECLAIM` | 仅表达本地已发未用额度归零 | `LC2D-RECLAIM` | `CK-RECLAIM` | 本层候选规则 `inferred`；父级用途 `open` |
| `FP-RESET` | 异步清除本地额度历史与逻辑有效队列 | `LC2D-RESET` | `CK-RESET` | 本层候选规则 `inferred`；跨端点释放 `open` |
| `FP-LINK-STATE` | 链路合法编码、转换与门控责任 | `LC2D-LINK-STATE` | `CK-LINK-STATE` | `open`，缺 LinkMonitor 状态合同 |
| `FP-SOURCE-CREDIT` | 发送端取样、累计、使用和禁发保留 | `LC2D-SOURCE-CREDIT` | `CK-SOURCE-CREDIT` | `open`，缺发送端与同步合同 |
| `FP-FLIT-SEMANTICS` | opcode、字段、地址、MPAM 的协议语义 | `LC2D-FLIT-SEMANTICS` | `CK-FLIT-SEMANTICS` | `open`，缺协议与两端打包/消费依据 |
| `FP-PARENT-RECLAIM` | 父级采样结清、排空和回收/切换动作 | `LC2D-PARENT-RECLAIM` | `CK-PARENT-RECLAIM` | `open`，缺 LinkMonitor 回收合同 |
| `FP-RESET-COORDINATION` | 父级时钟、复位树和两端旧历史作废 | `LC2D-RESET-COORDINATION` | `CK-RESET-COORDINATION` | `open`，缺集成连接与恢复规则 |
| `FP-SINK-PROGRESS` | 下游 ready、公平性/上界与关闭处置 | `LC2D-SINK-PROGRESS` | `CK-SINK-PROGRESS` | `open`，缺下游进展和链路关闭合同 |

## 检查点采样相位与比较义务

所有检查点共用下列采样边界；检查点的 `observation` 与 `comparison` 不得越过这些相位混用沿前和沿后值。

| 行为或输出 | 有效采样相位 | 独立比较与禁止项 |
| --- | --- | --- |
| 入口接受与写入 | 非复位上升沿前，用独立账本判断是否已有额度并结合 `io_in_flitv`；写入发生在该沿 | `accept`、`do_enq`、`W0_en` 若可绑定只作事件诊断，不能代替独立额度/容量判据；`io_in_flitv=1` 本身不等于实际写入 |
| 发放登记 `io_in_lcrdv` | 非复位上升沿后稳定读取，并在下一沿前复查保持；发放决定使用沿前状态、池、占用和接受资格 | 连续高周期按每个登记周期计数；沿前状态变化不能异步改写已登记输出；不得以内部余额生成 expected |
| 非零交付 | 非复位上升沿前同时取 `io_out_valid`、`io_out_ready` 和十四个字段；真实交付与移除均归该沿 | 仅在两者同高时销账一次；反压时不撤低 valid、不改字段、不移除；`io_out_valid=0` 时字段无事务语义 |
| 零 opcode 静默消费 | 非复位上升沿前取有效队首及内部 opcode；零项移除发生在该沿 | 零项不形成外部握手；公开 valid 为低不能单独证明发生内部移除，空队列残留 RAM 零值不得销账 |
| `io_reclaimLCredit` | 事件沿更新传播后、异步复位传播后以及无事件的稳定周期读取组合电平 | 只由独立账本中的已发未用额度是否为零预测；不得由队列排空、ready、状态或外部交付替代 |
| 异步复位 | reset 断言传播稳定后立即读取，无需等待时钟沿；再记录保持沿、释放后首沿和新区间首笔事务 | 允许 RAM 保留旧值或未知值，但逻辑有效状态必须屏蔽旧项；稳定复位区间禁止接受、写入和旧项交付 |

所有比较器均以复位初值和测试实际驱动的公开输入历史构造独立账本、软件 FIFO 或外部合同预期，不使用 DUT 内部 I、P、Q、accept、do_enq、W0_en、零项选择或 RAM 残留值作为 expected。可绑定的层级观察只用于判断事件是否发生以及定位差异。`open` 要求缺少独立合同时不得形成通过结果，其待处置范围将在验证规格中显式列为 deferred/gap，而不是绑定设计方案即视为 checked。

## 功能理解、责任与结构化需求

当前输入盘点只提供三份 RTL，`ut_project/results/input_inventory.json` 的 `documents` 为空，`previous_project` 的规格只能作为历史线索。因此下方没有 `confirmed` 功能要求：直接由当前闭包推导的本地行为登记为 `inferred`，依赖独立协议、生产者、消费者或父级连接的行为登记为 `open`。每个要求同时写明合法前提、直接或间接观察、采样时序、责任边界和下一步关闭动作；后续行为分组、检查点与场景须沿用这些稳定 ID，不得把 RTL 自证或历史结果当作独立 oracle。

```yaml
kind: design
dut: l_credit2_decoupled
behavior_groups:
  - id: G-CREDIT-DISBURSEMENT
    behavior: 复位区间内，按沿前链路状态、本地额度池和队列占用决定并寄存本沿新增 credit，同时维护已发未用额度与本地池的收支平衡。
    source: inputs/rtl/LCredit2Decoupled.sv#L75-L100；外部状态与发送端合同待补（OPEN-SPEC-01）
    responsibility: 本层 LCredit2Decoupled 负责候选发放、登记输出和本地账本；合法状态序列与对端采样由上游链路控制及发送端承接。
    requirements: [LC2D-CREDIT]
  - id: G-CREDIT-SOURCE-BOUNDARY
    behavior: 链路状态编码约束新增发放，发送端只在同一复位区间内使用已经核实的额度；叶块外的状态产生、采样相位和超额发送责任须独立确认。
    source: pending LinkMonitor/source contract；inputs/rtl/LCredit2Decoupled.sv#L68-L80,98 仅作候选实现线索
    responsibility: LinkMonitor 与发送端负责状态转换、credit 取样和使用；本层只暴露登记发放并按其本地规则门控。
    requirements: [LC2D-LINK-STATE, LC2D-SOURCE-CREDIT]
  - id: G-INPUT-ADMISSION
    behavior: 非复位沿前已有本地额度时接受入口有效 flit，并将接受请求交给 FIFO；没有额度或 FIFO 不可写时不得形成可交付新条目。
    source: inputs/rtl/LCredit2Decoupled.sv#L77-L99,126-L145；发送合同待补（OPEN-SPEC-01）
    responsibility: 本层负责额度资格与入队请求；发送端保证合法 flit/许可，FIFO 负责写入就绪，本层不提供入口 ready 或逐笔确认。
    requirements: [LC2D-ACCEPT]
  - id: G-FIFO-STORAGE
    behavior: 已实际写入的条目按四槽 FIFO 顺序保存，支持反压、净占用变化、满时拒绝写入、非满并发写入移除及指针回绕，每次有效移除只消费一个沿前队首。
    source: inputs/rtl/Queue4_CHISNP.sv#L83-L173；inputs/rtl/ram_4x115.sv#L56-L90
    responsibility: 本层与闭包内 Queue4_CHISNP、ram_4x115 负责顺序存取；普遍容量归纳和满时可达性由 LC2D-CAPACITY 及后续证明承接。
    requirements: [LC2D-FIFO]
  - id: G-CAPACITY-INVARIANT
    behavior: 从复位初值出发，本地余额、额度池与 FIFO 占用在每沿满足总量和不小于占用的守恒边界，释放出的槽位只能在后续采样使用。
    source: inputs/rtl/LCredit2Decoupled.sv#L74-L100；跨周期普遍性证明尚未建立（OPEN-REACH-01）
    responsibility: 本层账本与 FIFO 共同维持容量；验证侧以独立账本核对可达状态，父级和协议方确认合法历史。
    requirements: [LC2D-CAPACITY]
  - id: G-NONZERO-DELIVERY
    behavior: 有效非零队首以完整 115 位字段组合呈现，反压期间保持稳定，仅在真实 valid/ready 握手沿交付一次并推进到下一项。
    source: inputs/rtl/LCredit2Decoupled.sv#L126-L165；输出消费者合同待补
    responsibility: 本层负责呈现、保持和按握手消费；下游负责 ready、接收和字段解释，父级承接持续进展。
    requirements: [LC2D-DELIVERY]
  - id: G-FLIT-PROTOCOL
    behavior: 115 位 flit 的 opcode 合法域、零编码、字段语义、位序与地址/MPAM 约束由生产者、协议和消费者共同定义；物理位片本身不是协议 oracle。
    source: pending protocol/producer/consumer contract；inputs/rtl/LCredit2Decoupled.sv#L50-L67,130-L143 仅作物理映射线索
    responsibility: 协议、生产端和消费者负责字段语义及合法组合；本层负责物理保存和传递，不据端口形状签核协议正确性。
    requirements: [LC2D-FLIT-SEMANTICS]
  - id: G-ZERO-CONSUME
    behavior: 有效零 opcode 队首等待前项清空后按顺序在本地静默移除，不产生外部 valid/ready 交付，空队列残留 RAM 数据不得触发移除。
    source: inputs/rtl/LCredit2Decoupled.sv#L72-L80,144-L164；零编码协议依据待补
    responsibility: 本层负责有效性筛选和本地移除；生产端与协议负责人确认零项是否合法及其系统语义，下游不接收零项。
    requirements: [LC2D-ZERO]
  - id: G-RECLAIM-BOUNDARY
    behavior: 本层结清输出只反映已发未用额度当前是否为零；父级是否还需结合 FIFO 排空执行回收或切换须由独立连接合同定义。
    source: inputs/rtl/LCredit2Decoupled.sv#L69-L99,165；pending LinkMonitor reclaim contract
    responsibility: 本层负责本地余额零值电平；LinkMonitor 负责取样、排空判定、回收和切换，叶块不产生回收完成动作。
    requirements: [LC2D-RECLAIM, LC2D-PARENT-RECLAIM]
  - id: G-RESET-BOUNDARY
    behavior: 高有效本地 reset 异步清空额度历史、发放登记和 FIFO 逻辑有效状态并屏蔽旧条目；跨端点同步释放和旧额度作废由父级协调。
    source: inputs/rtl/LCredit2Decoupled.sv#L46-L49,81-L100；pending reset-tree/endpoint contract
    responsibility: 本层负责本地异步复位响应；父级与时钟复位负责人负责同步释放、跨域关系和两端旧事务作废。
    requirements: [LC2D-RESET, LC2D-RESET-COORDINATION]
  - id: G-SINK-PROGRESS
    behavior: 下游驱动 io_out_ready 并对其公平性或等待上界负责；本层在有限反压下保持有效队首，链路关闭时未完成条目的处置由父级定义。
    source: inputs/rtl/LCredit2Decoupled.sv#L52-L53,144,163；pending downstream/progress contract
    responsibility: 下游负责 ready、接收和进展条件；父级负责关闭处置，本层只响应 ready 并保持当前非零队首。
    requirements: [LC2D-SINK-PROGRESS]
requirements:
  - id: LC2D-CREDIT
    statement: 非复位上升沿前，若 io_state_state 等于 2 且 P 大于 Q，则候选发放决定 lcreditOut 为 1，否则为 0；该沿后 io_in_lcrdv 登记为 lcreditOut。仅发放时 I 加一且 P 减一，仅接受时 I 减一且 P 加一，同沿发放与接受或两者皆无时 I 与 P 保持。连续为高的每个登记周期分别表示一份本地发放，编码变化不能异步改写已登记输出。
    responsibility: 本层负责候选发放决定、登记输出和本地余额更新；链路控制负责合法状态生产，发送端负责实际采样和花费额度，父级承接连接与时序协调。
    precondition: 复位已建立本地区间；采样沿前 io_state_state 与入口控制已知，I、P、Q 来自真实历史。生产编码、状态转换和发送端取样窗口尚缺独立合同。
    observation: 沿后 io_in_lcrdv 可直接观察；I 与 P 未在顶层导出，只能通过可绑定内部观察或后续接受和 io_reclaimLCredit 的区分性后果核对。发放口无 ready 或确认。
    timing: lcreditOut 使用沿前 state、P 和 Q，不直接使用 accept；非复位上升沿在同拍更新 I、P 和 accept 对应的余额转移，并在沿后登记 io_in_lcrdv，其值保持到下一次上升沿或异步复位断言。
    source: inputs/rtl/LCredit2Decoupled.sv#L75-L100
    basis: inferred
    next_action: 取得独立发放、状态和发送端采样合同，并核对登记相位、P 等于 Q、同沿发放接受及连续高周期计数。
  - id: LC2D-ACCEPT
    statement: 入口请求 accept 等于沿前 I 非零且 io_in_flitv 为 1，并直接驱动 FIFO io_enq_valid。状态编码和 io_out_ready 不直接门控 accept；沿前 I 为零时，即使本沿将登记新发放也不得接受，且实现没有重试缓存。实际入队还须满足 FIFO io_enq_ready，故必须区分接受请求与 RAM 实际写入。
    responsibility: 本层负责额度资格与入队请求；发送端保证同一复位区间内有可用额度并在采样沿给出 flit；FIFO 负责写入就绪，下游反压只通过 FIFO 就绪间接影响实际写入。
    precondition: 复位已传播，入口有效与 115 位 flit 在上升沿前已知。正常发送应只使用先前取得的额度；沿前 I 为零的 valid 仅作为无额度端口探针。
    observation: accept、queue.io_enq_valid、queue.do_enq 和 RAM W0_en 均未在顶层导出；可结合内部绑定或后续可区分身份的输出核对。顶层无入口 ready、逐笔接受确认或错误响应。
    timing: accept 使用非复位上升沿前的 I 与 io_in_flitv；do_enq 为 io_enq_ready 与 io_enq_valid 的组合结果，RAM 仅在该上升沿写入。首个复位释放沿不能接受，因沿前 I 仍为零。
    source: inputs/rtl/LCredit2Decoupled.sv#L77-L99,126-L145；inputs/rtl/Queue4_CHISNP.sv#L83-L107,134-L140
    basis: inferred
    next_action: 由发送端合同确认取样与超额发送规则；在当前基线分别观察请求和实际写入，并核对零额度探针无写入、无余额变化且不产生延后身份。
  - id: LC2D-FIFO
    statement: 闭包内 Queue4_CHISNP 提供四槽、每槽 115 位的顺序 FIFO；实际写入条目按写入顺序成为队首，每次移除只消费一个沿前有效队首。空时不推进读指针且无同沿直通；非空且未满时同沿写入与移除使读写指针各推进一槽、占用不变且保序；满且未移除时禁止写入；满且有移除就绪时局部 FIFO 允许同沿换槽。读写指针按四槽回绕。
    responsibility: LCredit2Decoupled 与 Queue4_CHISNP 负责顺序存取，ram_4x115 负责条件写和组合读；顶层可达性及满时禁止接受另由 LC2D-CAPACITY 约束。
    precondition: 复位后指针和有效状态建立；测试通过合法额度和公开端口写入互异条目，按当前队首类别提供移除条件。直接预置满状态或内部事件仅属层级探针。
    observation: 公开端口可比较首写的沿后可见性、反压和恢复后的顺序及回绕身份；do_enq、do_deq、指针、full、empty 和 io_count 未导出，需绑定观察或由区分性后续身份核对。
    timing: 非复位上升沿写入沿前写地址并移除沿前队首；RAM 组合读在沿后指向新读地址，首写最早下一上升沿被消费；空队列不存在写透传。
    source: inputs/rtl/Queue4_CHISNP.sv#L83-L173
    basis: inferred
    next_action: 后续以互异条目核对空、满、未满并发和回绕，保留请求与实际写入的分离观察及独立 FIFO 依据。
  - id: LC2D-CAPACITY
    statement: 从复位状态 I 等于 0、P 等于 4、Q 等于 0 出发，候选不变量为 I 加 P 等于 4、Q 不大于 P 且 P 不大于 4，因此 I 加 Q 不大于 4。可达前态下 I 大于零蕴含 Q 小于 4，接受的条目应在同一沿实际写入；若 Q 等于 4，则 I 等于 0 且该沿禁止接受。满队列首次移除沿不能登记新发放，因为发放比较使用沿前 P 与 Q，释放只影响后续沿。
    responsibility: 本层额度与 FIFO 共同维持容量；验证方负责从独立账本建立归纳不变量与可达见证，父级和协议方负责确认状态、复位和发送合法域。
    precondition: 复位传播后建立初始状态，非复位沿控制值已知，I、P、Q 与前态事件来自真实历史；不得从 DUT 内部状态生成 expected。
    observation: 沿前观察 I、P、Q、发放决定、accept、实际写入和移除，沿后核对新状态；公开 io_in_lcrdv、交付和 io_reclaimLCredit 只提供部分后果。
    timing: 每个非复位上升沿执行一次容量归纳；异步复位传播后重新建立起点；释放槽位只能被后续采样沿的发放比较使用。
    source: inputs/rtl/LCredit2Decoupled.sv#L74-L100；inputs/rtl/Queue4_CHISNP.sv#L91-L107,173
    basis: inferred
    next_action: 在真实顶层绑定下核对不变量、空、满首次释放、未满并发和回绕见证，并保留跨周期证明或残余。
  - id: LC2D-DELIVERY
    statement: 有效且 opcode 非零的队首应通过 io_out_valid 呈现，并在十四个输出字段上传递该条目的全部 115 位。反压期间不得移除、切换队首或改变有效字段，后项可在可用槽写入。仅在非复位上升沿前 io_out_valid 与 io_out_ready 同高时移除并交付当前队首一次，禁止丢失、重复或越过前项；链路状态不直接门控非零交付。
    responsibility: 本层负责呈现、保持和按握手消费；下游负责 ready、字段解释和接收；协议方负责合法字段语义，父级承接无界进展。
    precondition: 非复位、FIFO 非空且队首 opcode 非零。opcode 合法域、字段组合和地址语义尚缺独立依据。
    observation: 沿前同时取 io_out_valid、io_out_ready 和全部十四个字段，比较反压前后与恢复握手时的同一身份；无效输出字段无事务语义。内部首写与指针仅作事件观察。
    timing: valid 和字段组合呈现当前队首；真实交付由沿前 valid 与 ready 同高定义，移除在该上升沿发生，沿后队首更新。
    source: inputs/rtl/LCredit2Decoupled.sv#L126-L165；inputs/rtl/Queue4_CHISNP.sv#L92-L107,158-L172
    basis: inferred
    next_action: 取得独立字段和接收合同，后续逐字段比较完整位宽、反压稳定性和有序单次交付，并核验实际绑定宽度。
  - id: LC2D-ZERO
    statement: 当前有效队首的 opcode 等于 0 时，候选零项选择为真，公开 io_out_valid 被屏蔽，FIFO 移除就绪被强制为真，因此即使 io_out_ready 为低也只在本地移除该零项一次且不产生外部握手。有效零项须等待成为队首，不能越过前项；空队列时 RAM 残留零值不得触发消费。每沿至多移除一项，可与后项写入同沿。
    responsibility: 本层负责有效性筛选和本地移除；生产端与协议负责人确认零 opcode 是否可合法发送及其系统语义，下游不接收零项。
    precondition: 非复位且有效零项来自实际写入并成为当前队首；该生产合法性和零编码语义当前未确认。
    observation: 必须区分队列有效、内部 opcode、零项选择和实际移除；公开 valid 为低无法区分空队列与有效零项静默消费，后续不同身份队首推进可提供间接证据。
    timing: 成为有效零队首后的首个非复位上升沿移除；空队列中无 do_deq；零项释放的占用只影响后续沿的发放比较。
    source: inputs/rtl/LCredit2Decoupled.sv#L72-L80,144-L164；inputs/rtl/Queue4_CHISNP.sv#L93-L107,158
    basis: inferred
    next_action: 取得零 opcode 的独立协议依据，后续核对 ready 高低、前项阻塞、连续零项、空读残留零与消费后的身份推进。
  - id: LC2D-RECLAIM
    statement: io_reclaimLCredit 组合等于 lcreditInflight 是否为零，不代表 FIFO 已空或事务已经交付。I 为零而队列非空时结清为高，队列为空而 I 非零时结清为低；状态、ready 或仅队首移除本身不直接驱动该输出。该输出无握手。
    responsibility: 本层仅提供本地已发未用额度是否为零的电平；LinkMonitor 或父级负责取样、结合排空条件并决定回收或切换。
    precondition: 从已复位账本构造仅发放、用尽最后一份、同沿补发及仅有队列内容的前态；父级使用条件另见 LC2D-PARENT-RECLAIM。
    observation: 直接读取 io_reclaimLCredit，并同时记录 io_in_lcrdv、入口后果及队列交付或占用证据，以区分 I 为零与 Q 为零。
    timing: 组合反映当前 I，在采样沿更新传播或异步复位传播后取值，无额外寄存级。
    source: inputs/rtl/LCredit2Decoupled.sv#L75-L100,165
    basis: inferred
    next_action: 后续用独立额度账本与队列结果作有区别的对照，并保留父级回收用途的独立合同缺口。
  - id: LC2D-RESET
    statement: 高有效 reset 在上升沿异步清除顶层 I 为 0、P 为 4、io_in_lcrdv 登记为 0，并清除 FIFO 读写指针和 maybe_full。复位传播稳定后 io_in_lcrdv 为 0、io_reclaimLCredit 为 1、io_out_valid 为 0，accept 与 RAM 写入被禁用；RAM Memory 无复位端口，可保留旧值或未知值，但不得在有效状态未建立时形成旧条目交付。
    responsibility: 本层负责本地额度、发放登记和 FIFO 逻辑有效状态的复位响应；父级负责复位树、同步释放、跨域关系和两端旧额度作废。
    precondition: 可从空闲或存在余额、队列条目及两者并存的本地区间在时钟沿之间断言 reset；精确释放相位及跨端点规则尚未提供。
    observation: 在无时钟沿断言传播后、复位保持沿、释放后首沿和首笔新交付时观察三项控制输出；内部 I、P、Q、accept 和 W0_en 可绑定作事件核对，但不能自证 expected。
    timing: reset 上升沿异步生效并优先于时钟；复位期间登记输出保持 0；释放本身不产生新事件，首个非复位上升沿可按沿前状态登记新发放，但沿前 I 为零阻止同沿接受。
    source: inputs/rtl/LCredit2Decoupled.sv#L81-L100；inputs/rtl/Queue4_CHISNP.sv#L94-L108,158；inputs/rtl/ram_4x115.sv#L70-L90
    basis: inferred
    next_action: 后续核对非时钟沿断言、复位区间及新旧身份隔离；取得父级同步释放和端点作废规则。
  - id: LC2D-LINK-STATE
    statement: 当前实现只在 io_state_state 等于 2 时允许候选发放，其他编码禁止新发放；合法编码集合、驻留与转换顺序、切换时旧额度和在途条目的保留规则尚无独立合同。任意 2 位编码和转换只能作为端口探针，不能直接计入生产合法场景。
    responsibility: LinkMonitor 与链路控制负责状态生产及转换语义；本层只按上升沿前状态门控发放，不证明外部状态机的正确性。
    precondition: 取得当前基线 LinkMonitor 状态机、连接和适用协议条款后，才能构造生产合法状态历史。
    observation: 叶块可直接观察 2 位输入及发放和队列后果；父级需提供实际状态驱动序列及切换决策。
    timing: 当前候选逻辑在沿前比较状态并影响 lcreditOut；生产有效窗与跨采样沿次序待确认。
    source: inputs/rtl/LCredit2Decoupled.sv#L68-L80,98
    basis: open
    next_action: 链路控制负责人提供当前基线状态表、状态机连接及转换合同，明确编码 0 至 3 的生产适用域和切换后果。
  - id: LC2D-SOURCE-CREDIT
    statement: 真实发送端如何采样 io_in_lcrdv、如何把连续高周期累计为可用额度、最早何时可使用新份额，以及禁发期间剩余额度的处理均待确认。生产端每笔发送应只使用同一复位区间内已取得的额度，但精确许可与对端确认规则不能由本地输出位宽或寄存器相位推出。
    responsibility: 发送端负责取样、累计、使用和停止发送；本层只提供登记发放电平且无对端确认；父级负责连接和同步。
    precondition: 先确定真实发送端的时钟、同步和 credit 采样窗口；当前仅能观察本地登记发放。
    observation: 需在父级同时观察 DUT 发放、发送端实际取样或余额、入口 valid 与 flit；叶块端口无法观察对端是否收到或使用额度。
    timing: 登记沿后发送端在哪一边沿累计，以及最早合法发送沿和跨复位作废边界均待确认。
    source: inputs/rtl/LCredit2Decoupled.sv#L51-L51,77-L99,162-L162
    basis: open
    next_action: 发送端与接口负责人提供 credit 采样、使用、连续高周期、禁发保留及跨复位作废合同，并纳入受控输入。
  - id: LC2D-FLIT-SEMANTICS
    statement: 当前闭包的 115 位入口按固定位片映射到十四个输出字段，但 opcode 合法集合、零 opcode 语义、各字段协议宽度、地址单位与对齐、保留位、MPAM 语义以及生产者打包和消费者重组规则均缺独立依据。物理端口位宽不能用来缩小应有语义要求，任意 115 位组合也不能自动视为合法生产 flit。
    responsibility: 协议、生产端和消费者共同定义 flit 语义与字段组合；本层负责物理保存和传递，不能仅凭端口形状签核语义正确性。
    precondition: 获得适用协议修订版、当前基线生产打包和下游消费连接，并能把合法字段组合映射到入口 115 位。
    observation: 保留生产者原始编码和入口全宽，在有效非零交付时逐字段核对全部输出；零项需结合有效性和内部移除观察，不能从无效输出推断语义。
    timing: 字段在采样沿捕获，并在有效队首期间组合呈现；具体协议有效窗、地址单位和零项副作用待确认。
    source: inputs/rtl/LCredit2Decoupled.sv#L50-L67,130-L143
    basis: open
    next_action: 协议、生产端和消费者负责人提供适用修订版、字段位序与语义、地址和 MPAM 规则、opcode 合法域及零编码含义。
  - id: LC2D-PARENT-RECLAIM
    statement: LinkMonitor 何时读取 io_reclaimLCredit、是否还要求 FIFO 排空，以及回收或切换时未交付条目的终态均待确认。I 为零而 Q 非零、或 Q 为零而 I 非零都必须能区分，不能把单一结清电平解释为整个链路已排空。
    responsibility: 父级负责采样结清、检查排空并执行回收或切换；本层只输出本地 I 是否为零，不产生回收动作或完成响应。
    precondition: 获得 LinkMonitor 当前基线连接、回收和切换合同，并构造余额与队列占用不一致的真实前态。
    observation: 需要在父级实际取样点捕获 io_reclaimLCredit、排空条件、切换决策及旧条目后续交付或取消；闭包内无父级动作端口。
    timing: 父级取样沿、排空判定与旧条目处理的先后关系尚未确定。
    source: inputs/rtl/LCredit2Decoupled.sv#L69-L69,165-L165
    basis: open
    next_action: LinkMonitor 负责人提供回收和切换条件、排空义务及消费者连接，并补充当前基线集成轨迹。
  - id: LC2D-RESET-COORDINATION
    statement: 父级时钟关系、复位同步与释放许可、两端旧 credit 和旧事务的作废或终止责任尚缺证据。叶块异步复位只证明本地状态清空，不能证明对端在恢复窗口前已停止使用旧额度，也不能证明两端首笔新事务属于同一复位区间。
    responsibility: 时钟、复位和端点负责人负责复位树、同步链、释放次序和旧历史作废；本层负责本地复位响应。
    precondition: 获得父级时钟域、复位树、两端连接和恢复握手合同，并能区分复位前后的事务与额度身份。
    observation: 集成层需同时观察双方复位、同步链、credit 账本及复位后首笔真实收发；叶块端口只能观察本侧控制输出。
    timing: 断言传播、释放同步、对端清账和重新允许发送的次序待确认；时钟沿重合条件不由叶块保证。
    source: inputs/rtl/LCredit2Decoupled.sv#L46-L49,81-L100
    basis: open
    next_action: 时钟、复位与端点负责人提供同域或跨域连接、释放时序、旧额度作废规则和当前基线集成证据。
  - id: LC2D-SINK-PROGRESS
    statement: 下游驱动 io_out_ready 的责任、公平性或延迟上界，以及关闭链路时未完成条目的处置尚未确定。有限反压后恢复只能核对所驱动轨迹，不能推广为所有合法环境下的最终交付保证；零项内部消费也不产生下游握手完成事件。
    responsibility: 下游负责 ready 生成与事务接受，父级负责链路关闭和进展约束；本层只响应 ready 并保持当前非零队首。
    precondition: 获得下游 ready 生成、环境公平性和链路关闭合同；测试需明确有限观察窗口及入口停止条件。
    observation: 叶块可逐沿观察等待、valid 和字段稳定性及真实握手；父级需观察 ready 生产条件和入队到接受的逐笔义务。
    timing: 真实接受仍以非复位上升沿前 valid 与 ready 同高为准；统一等待上界和计时起点待确认。
    source: inputs/rtl/LCredit2Decoupled.sv#L52-L53,144-L144,163-L163
    basis: open
    next_action: 下游与 LinkMonitor 负责人提供 ready 生产、公平性、等待界限和关闭处置合同，或明确由更高层验证承接的范围。
checkpoints:
  - id: CK-CREDIT
    requirement: LC2D-CREDIT
    stimulus: 从复位后的独立账本构造仅发放、仅接受、同沿发放与接受、两者皆无、禁发状态、池等于占用、连续高周期和满队列首次释放的候选历史。未知状态编码与转换单独标为端口探针，不混入生产合法场景。
    observation: 沿前取 io_state_state、io_in_flitv、io_in_flit 及准入所需公开控制；沿后稳定读取 io_in_lcrdv 并在下一沿前复查保持。若后续支持真实层级观察，只将 I、P、Q、accept 作为事件诊断，不以其生成 expected。
    comparison: 由复位初值、观测到的公开准入历史及独立额度账本计算每次候选发放和收支；核对仅发时余额转移、仅接受时反向转移、同时或皆无时保持、连续高逐周期计数、P 等于 Q 时不增发，以及释放槽位不得在同沿提前授权。当前相位和容量规则仅为 RTL 推导的拟判据，独立合同见 OPEN-SPEC-01。
    completion: 每个已驱动采样沿都要得到唯一发放结果或明确未证实项，连续高周期不得按单次上升沿计数；实际发送端取样另由 CK-SOURCE-CREDIT 销账。
  - id: CK-ACCEPT
    requirement: LC2D-ACCEPT
    stimulus: 从同一复位区间通过先前登记发放建立可用额度，再以互异 flit 覆盖有额度接受、无额度 valid 探针、FIFO 反压、满时 valid、禁发状态以及接受与新发放相邻沿。无额度探针单列为端口压力，不作为合法生产反例。
    observation: 沿前固定 io_in_flitv 和 io_in_flit 全宽并记录独立账本；沿后通过不同身份后续交付、零项推进，或写入后至复位撤销前的状态观察写入后果。若可绑定，分别观察 accept、queue.io_enq_valid、queue.do_enq 与 RAM W0_en，但仅作事件诊断。
    comparison: 按独立额度账本判断沿前许可，并逐笔核对请求资格与实际写入；有额度不足或 FIFO 不可写时不得凭空产生后续身份，无额度探针不得扣额、延迟重试或在之后冒出。须与 RTL 候选规则区分，合法发送许可待 LC2D-SOURCE-CREDIT 合同。
    completion: 每个被驱动入口身份必须结清为实际写入后的交付、零项内部消费、复位撤销或明示未证明；无法区分请求和实际写入时不得给同沿写入信用。
  - id: CK-FIFO
    requirement: LC2D-FIFO
    stimulus: 通过公开端口和独立额度账本构造空队列首写、空队列同时给 ready、四槽满等待、满后首次释放、未满同时写入与移除，以及跨越两次以上指针回绕的互异条目。FIFO 局部满且有移除的路径与顶层满时可达性分开标注。
    observation: 在实际写入与移除沿前后记录公开 valid、ready 与十四字段，观察后续交付或零项推进身份；若绑定，记录 do_enq、do_deq、读写地址、占用及组合读结果，仅用于判断事件精度。
    comparison: 独立软件 FIFO 按实际写入历史预测先进先出、单次移除、占用模四、满时拒绝写入、非满并发净占用不变及空队列不直通；每个身份必须匹配原始 115 位且不能重复、丢失或越序。普遍容量证明不在本检查点内自证。
    completion: 每个实际写入身份在有限场景中结清为一次外部交付、一次零项内部消费或复位撤销，比较结束后检查无额外身份与未偿还项。
  - id: CK-CAPACITY
    requirement: LC2D-CAPACITY
    stimulus: 从完成复位的定义状态出发，覆盖空、总额度耗尽、队列满且额度为零、满队列首次移除、非满并发、零项移除后恢复额度以及回绕；满时或零额度额外 valid 单列为端口探针。
    observation: 沿前记录公开控制、独立额度与 FIFO 账本预测事件；沿后读取 io_in_lcrdv 和真实交付。若后续可绑定层级信号，记录 I、P、Q、accept、do_enq 与 do_deq 作诊断，不与独立 expected 混同。
    comparison: 对每个非复位沿核对独立不变量 I 加 P 等于 4、零不大于 Q 不大于 P 不大于 4、I 加 Q 不大于 4，以及有额度接受与写入同沿、Q 等于 4 时禁止新接受和发放、释放后的槽位只影响后续采样。此关系是有限候选判据，普遍归纳仍归 OPEN-REACH-01。
    completion: 每个有限历史都要有前态、事件和后态对账及空满边界见证；只有当前实际轨迹可被有限证据关闭，所有可达历史证明保留未完成。
  - id: CK-DELIVERY
    requirement: LC2D-DELIVERY
    stimulus: 发送两个以上互异的非零 opcode flit，覆盖完整字段、地址高位和三项 MPAM；在首项有效时拉低 io_out_ready，期间用已有额度发送后项，再恢复 ready，并加入不同 io_state_state 的对照。
    observation: 在每个非复位上升沿前同步采样 io_out_valid、io_out_ready 及十四个物理输出字段，合计 115 位；反压各周期、后项写入前后和最终握手都保留原始位型，沿后只观察新队首既有身份。
    comparison: 用独立位片打包器与输入身份 FIFO 预测有效非零队首，逐字段核对全部 115 位，并检查反压期间 valid 与字段保持、仅在 valid 与 ready 同高时交付一次、不得丢项、重复、越序或因状态变化改变已排队 flit。位序仅是当前物理候选，协议语义待 CK-FLIT-SEMANTICS 合同。
    completion: 每个已计划非零身份只能在真实握手沿销账一次；主动解除反压后在规定有限窗口逐项对账，阻塞未解除或遇复位时分别记录其终态。
  - id: CK-ZERO
    requirement: LC2D-ZERO
    stimulus: 通过叶块可构造历史写入零 opcode 项，覆盖 ready 高低、零项位于非零前项之后、连续零项、零项移除与后项写入同沿，以及空队列 RAM 残留零值的启动情形。零编码生产合法性保留为 open。
    observation: 沿前采样公开 io_out_valid、io_out_ready 与字段，并紧跟不同身份后项；若可绑定，分别观察 queue.io_deq_valid、opcode、零项选择、io_deq_ready 与 do_deq，仅作内部事件诊断。公开 valid 为低本身不足以区分空队列与静默消费。
    comparison: 独立 FIFO 历史判断当前有效队首是否为零；有效零项只能按序在本层移除一次且不得产生外部握手，前项未完成不得越序，空队列残留 RAM 零值不得触发移除。当前零分支为 RTL 候选规则，独立协议依据缺失。
    completion: 每个实际写入的零身份必须被一次内部移除、复位撤销或明确留作不可观察否证；其后的非零身份仍须独立完成真实交付。
  - id: CK-RECLAIM
    requirement: LC2D-RECLAIM
    stimulus: 覆盖仅发放使 I 大于零且 Q 为零、用尽最后额度使 I 为零但 Q 大于零、同沿发放与接受、仅队首移除，以及异步复位后的账本状态。
    observation: 在事件沿前、沿后传播稳定和异步复位传播后读取 io_reclaimLCredit，同时记录 io_in_lcrdv、入口历史和真实输出队列后果；内部 I 仅可用于诊断，不得作为 expected。
    comparison: 独立额度账本仅在 I 为零时预测结清为高，必须区分 I 为零而 Q 大于零与 Q 为零而 I 大于零；禁止把 FIFO 排空、ready、状态或外部交付直接视为该信号的来源。父级如何使用该电平另见 CK-PARENT-RECLAIM。
    completion: 每个被驱动相位都要匹配独立账本预测，持续无消费期间保持稳定；该信号不销账任何队列身份，后续正常交付或复位仍须结清。
  - id: CK-RESET
    requirement: LC2D-RESET
    stimulus: 从空闲、仅有未用额度、仅有排队条目以及两者并存的前态出发，在时钟沿之间异步断言高有效 reset，允许 ready 保持高，并在释放后通过新额度发送与旧身份可区分的新 flit。
    observation: 记录断言前、无时钟沿的传播后、复位保持沿、释放至首个新发放沿前后以及首笔新输出握手；读取 io_in_lcrdv、io_reclaimLCredit、io_out_valid 和字段，若可绑定再观察 I、P、Q、accept 与 RAM 写使能作诊断。
    comparison: 独立复位账本预测传播稳定后发放为低、结清为高、外部 valid 为低，稳定复位区间没有入口接受、实际写入或旧条目交付；RAM 残留或未知内容不得形成有效旧项。释放本身不产生事务，首个新发放后仍须由沿前新区间账本决定接受。跨端点释放规则另见 CK-RESET-COORDINATION。
    completion: 把断言前未消费的本地身份和未用额度全部标为撤销，只允许新区间额度和新身份完成交付，并验证旧身份无泄漏；时钟重合和父级释放仍保留外部合同缺口。
  - id: CK-LINK-STATE
    requirement: LC2D-LINK-STATE
    stimulus: 取得当前基线 LinkMonitor 状态合同后，沿真实生产路径覆盖合法驻留、转换、恢复以及转换时旧余额和排队条目的真实历史；四种编码和未证实转换在当前只能作为端口探针单列。
    observation: 在父级状态生产沿与叶块采样沿前后同步记录 io_state_state、io_in_lcrdv、入口控制、实际交付和独立余额/队列身份；叶块本身只直接观察到状态输入及本地后果。
    comparison: 必须由独立状态表和转换合同预测哪些状态可以发放、切换前后旧额度和条目应保留、交付还是撤销；不得因为可驱动任意 2 位编码就称为生产合法，也不得由 RTL 分支反推状态机。当前无合同，不能形成通过判定。
    completion: 每个合法转换都要对账额度与在途身份终态并取得父级集成证据；合同缺失前保持 open，不计入功能通过。
  - id: CK-SOURCE-CREDIT
    requirement: LC2D-SOURCE-CREDIT
    stimulus: 待发送端合同提供后，在同一复位区间构造首发、连续登记高周期、禁发期间保留余额、逐笔使用以及跨复位作废的真实生产历史；叶块单独输出仅可作为后续输入，不得代替发送端激励。
    observation: 在 DUT 登记沿后读取 io_in_lcrdv，并在发送端实际取样点记录其观察、余额和发出的 io_in_flitv/io_in_flit；还需记录入口侧真实接受与交付后果。
    comparison: 按独立发送端取样、累计和许可合同逐周期、逐笔核对对端取得与使用额度，检查不重复计数、不提前借用、不用旧复位区间额度并在禁发时按合同保留；叶块无采样确认，不能自行证明对端已收到。
    completion: 每个本地发放与每笔上游提交都必须对上对端账本和入口交接；在发送端及同步合同缺失时保持 open，发送端场景不作为生产合法证明。
  - id: CK-FLIT-SEMANTICS
    requirement: LC2D-FLIT-SEMANTICS
    stimulus: 待批准协议和当前基线生产、消费连接提供后，使用合法 opcode、可区分全字段值、地址高位、边界对齐及三项 MPAM，并覆盖合同允许的零 opcode；未知位型不纳入合法域。
    observation: 保留生产者原始打包编码、入口沿前完整 115 位、真实有效非零交付时的十四字段，以及下游消费者实际重组后的字段；零项通过有效队首与内部消费后果核对，不能从无效输出推断。
    comparison: 以独立协议修订版、生产打包器和消费者合同核对 opcode 合法集合、字段位宽与位序、地址单位和对齐、保留位及 MPAM 语义；不得以 RTL 切片或端口形状作为规范，也不得静默扩展或截断字段。
    completion: 逐一对账每个合同许可的非零身份及零项终态并验证消费者重组；协议与两端材料缺失前保持 open，物理映射通过也不关闭语义。
  - id: CK-PARENT-RECLAIM
    requirement: LC2D-PARENT-RECLAIM
    stimulus: 按待补 LinkMonitor 回收合同，分别构造 I 为零但 Q 大于零、Q 为零但 I 大于零以及两者并存的父级回收或切换请求，并保留所有旧条目身份。
    observation: 在父级实际取样点同时记录 io_reclaimLCredit、FIFO 排空证据、回收或切换决策，以及此前排队身份在切换后的交付、保留或取消；叶块没有父级动作输出。
    comparison: 由独立父级合同判断何时可以回收或切换、是否要求额外排空以及旧身份终态；不得把单一结清电平等于链路已排空或回收完成，也不得用父级行为反推本地 RTL。
    completion: 每个回收或切换尝试都要对账决策和所有未交付身份的终态；父级连接和规则缺失前保持 open。
  - id: CK-RESET-COORDINATION
    requirement: LC2D-RESET-COORDINATION
    stimulus: 待时钟、复位树和端点合同提供后，在仅余额、仅排队、两者并存及恢复握手前分别重置两端，覆盖同域或跨域连接及真实恢复过程。
    observation: 在集成层同时记录双方时钟关系、复位断言与释放、同步链输出、两端余额及第一笔新收发事件，并在父级真实控制点读取决策；叶块本地输出只能证明本侧清空。
    comparison: 按独立复位树和端点协议预测释放次序、旧额度作废、未交付条目撤销及恢复前禁发边界；不得以叶块复位成功推定对端停止使用旧额度或首笔新事务属于同一复位区间。
    completion: 对账两端旧身份撤销或规定终态及首笔新事务的新区间归属；缺少父级连接与恢复规则前保持 open。
  - id: CK-SINK-PROGRESS
    requirement: LC2D-SINK-PROGRESS
    stimulus: 用有效非零队首构造持续 io_out_ready 为低的反压，再按待确认的下游规则恢复 ready，并覆盖接近公平性或等待上界的前态及链路关闭请求；有限测试只明确驱动 ready 轨迹。
    observation: 沿前逐沿记录 io_out_valid、io_out_ready 和队首全字段，记录等待起止、真实握手或复位撤销沿；父级需同时记录 ready 生产条件和关闭决策。
    comparison: 有限轨迹可按独立输入身份核对反压保持与恢复后的单次接受；统一等待上界、公平性和关闭时未完成条目处置必须由下游及父级合同给出，不能由超时或一次握手推定所有合法环境最终交付。
    completion: 定向排空时停止新入口并持续提供 ready，每个排队非零项用真实握手销账、零项用内部消费销账、复位则按撤销销账；有界完成合同未提供前保持 open。
```



## 来源与规格复核

`ut_project/results/input_inventory.json` 的 `document_mode` 为 `derive` 且 `documents` 为空，工作区没有可逐物理行审阅的原始需求文档，因此 3.4.1 逐行映射按工作流跳过，本阶段没有补造 line-map。复核依据为 `baseline.json`、`input_inventory.json`、当前三份 RTL 及其指纹；`previous_project` 仅作历史线索，不构成当前基线的 confirmed 来源。

复核范围与结果：

- 14 条 requirements 均按稳定 ID 保留，11 个 behavior groups 覆盖全部 14 条且无遗漏或“其他”兜底；14 个 checkpoints 与 14 条 requirements 一一对应，没有孤立检查点或重复 requirement 链。
- 逐条对照当前 `LCredit2Decoupled.sv`、`Queue4_CHISNP.sv` 与 `ram_4x115.sv`，核对前提、沿前/沿后相位、公开端口观察、内部诊断边界、独立比较依据和完成义务；检查点未把公开字段形状或内部状态当作独立正确性依据。
- 8 条本层候选要求 `LC2D-CREDIT`、`LC2D-ACCEPT`、`LC2D-FIFO`、`LC2D-CAPACITY`、`LC2D-DELIVERY`、`LC2D-ZERO`、`LC2D-RECLAIM`、`LC2D-RESET` 仍为 `inferred`，没有因文档自洽或 RTL 对照写成 confirmed。
- 6 条外部边界要求 `LC2D-LINK-STATE`、`LC2D-SOURCE-CREDIT`、`LC2D-FLIT-SEMANTICS`、`LC2D-PARENT-RECLAIM`、`LC2D-RESET-COORDINATION`、`LC2D-SINK-PROGRESS` 保持 `open`；对应检查点只规定所需外部材料、采样位置、比较边界和关闭条件，不宣称可形成当前通过结论。
- 本次实际修正包括：将 `LC2D-CREDIT.timing` 改为明确 `lcreditOut` 只使用沿前 state、P、Q，`accept` 只参与同沿余额转移；为 `LC2D-ACCEPT`、`LC2D-CAPACITY`、`LC2D-DELIVERY`、`LC2D-ZERO` 与 `LC2D-RESET` 补充 Queue4/RAM 源码位置；澄清 `CK-ACCEPT` 对写入后至复位撤销前间接观察的表述。

待确认项仍是 `OPEN-SPEC-01`、`OPEN-ENV-01`、`OPEN-REACH-01` 与 `OPEN-CHECKER-01`：分别缺独立协议/状态和两端合同、父级与同步/进展证据、跨周期普遍性证明，以及未导出内部事件的可观察性或等价绑定。本阶段只完成规格结构与语义复核，不运行 DUT、不创建验证规格场景，也不将任何 inferred/open 条目记为功能通过；后续验证规格须为这些范围给出 active、deferred、gap 或 out-of-domain 处置。
