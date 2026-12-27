
# response_unit 设计规格与验证范围

## 输入与版本身份

本规格面向香山公开主线 `public-9b0eeb0a5` 的 `llc/response_unit`，顶层为
`ResponseUnit`，配置为 `DefaultConfig`。当前源码身份以启动时提供的 `baseline.json`
和工作区只读 RTL 为准：

| 项目 | 当前值 | 依据 |
| --- | --- | --- |
| DUT 路径与顶层 | `llc/response_unit` / `ResponseUnit` | `baseline.json`、`ut_project/results/input_inventory.json` |
| 公开提交 | `9b0eeb0a578200b0cff50e0f03f10d459adef1ab` | `baseline.json` |
| 配置 | `DefaultConfig` | `baseline.json` |
| 历史来源 | `prior_task: task-47`，历史裁决 `INCOMPLETE` | `baseline.json` |
| 资料模式 | `derive`，本次没有可引用为独立功能合同的 `documents` | `UTProject(action="inspect")`、`input_inventory.json` |
| 构建入口 | `inputs/rtl/ResponseUnit.sv`，顶层 `ResponseUnit` | `ucagent-ut.yaml` 的 `ut_native_build_recipe` |
| 构建附加源码 | `inputs/rtl/FastArbiter_119.sv`、`inputs/rtl/FastArbiter_121.sv` | `ucagent-ut.yaml` |
| 工程入口 | 环境 `env/__init__.py`，测试根 `tests`，fixture `conftest.py` | `ut_project/workspace.json` |
| 规格入口 | `docs/spec/design/response_unit.md`、`docs/spec/verification/response_unit.md` | `ut_project/workspace.json` |

当前三份只读 RTL 的 SHA-256 与文件体量如下；`input_inventory.json` 和
`UTProject(action="inspect")` 返回的指纹与 `baseline.json` 完全一致：

| RTL 文件 | SHA-256 | 物理行数 | 角色 |
| --- | --- | ---: | --- |
| `inputs/rtl/ResponseUnit.sv` | `279021409e055f3f041766e9d2d077d2ca76b5a7f6bd5cac8631c89c3ef7ca1a` | 8475 | DUT 顶层 `ResponseUnit` |
| `inputs/rtl/FastArbiter_119.sv` | `9aac7885a70df1e709c6c4f3a8cd99482be39b0176c9a65f31f1c0b28627283f` | 1322 | `txrsp` 16 路响应仲裁 |
| `inputs/rtl/FastArbiter_121.sv` | `1ddec599dfdb927e375c78bb419ba11778c34c0257c222e3b6d272d42b126763` | 728 | `txdat` 16 路数据仲裁 |

三份文件合计 10525 条物理行，与 `COVERAGE-POLICY.json` 的 `rtl_physical_lines`
一致。`ucagent-ut.yaml` 的构建配方固定为 `jobs: 2`、`timing: false`、
`build_timeout: 14400`、空 `rtl_defines` 与空 `include_dirs`。本轮不得修改输入、构建
配方、`COVERAGE-POLICY.json`、Checker 或外部仓库；受管构建、测试与覆盖证据必须使用
本工作区的新输出目录。

### 历史交付对照与当前变化

`previous_project/` 是只读原交付参考，不是本轮运行证据或独立正确性来源。其设计/验证
规格记录 node009 提交 `5c80ed989e73627875fc0d7ff03516daee0aec84` 与另一组 RTL 哈希，
本工作区则使用 public-9b0eeb0a5 的上述三份 RTL：

| 对照项 | 历史规格 | 当前输入 | 当前处理 |
| --- | --- | --- | --- |
| 提交 | `5c80ed989e73627875fc0d7ff03516daee0aec84` | `9b0eeb0a578200b0cff50e0f03f10d459adef1ab` | 不迁移旧回执或旧 PASS |
| 生成器头 | `firtool-1.149.0` | `firtool-1.162.0-param` | 视为生成源码身份变化 |
| `ResponseUnit.sv` | 历史行号引用到 8535 | 8475 行 | 重新取得当前行号并逐条回核 |
| `FastArbiter_119.sv` | 历史行号引用到 1319 | 1322 行 | 已回核仲裁、握手与复位逻辑 |
| `FastArbiter_121.sv` | 历史行号引用到 725 | 728 行 | 已回核仲裁、握手与复位逻辑 |

当前已重新核对的行号锚点为：`isRead` 1018-1049、`will_free` 1264-1311、分配选择
1313-1476、槽写入 3460-5810、`txrspArb` 7511-8075、`txdatArb` 8076-8283、
`txrsp` opcode 变换 8284-8288、`respInfo` 8290-8465、`urgentRead` 8466-8473。
与历史规格逐条对照后，20 条候选行为在当前 RTL 中都能找到对应逻辑；已检查的语义规则
未显示出需要改写行为定义的差异。旧 RTL 字节未提供，故不能据此声称逐字节无权变；精确
差异与节点对应继续归入 `R-VERSION-DELTA`，留待后续有旧快照时逐节点补核或做旧 RTL 对照。

本轮还纠正了历史摘要中的一项表述：异步复位清零全部槽与两个仲裁器后，所有通道的
`valid` 都为 0，绝大多数输出载荷也由清零寄存器得到 0，但 `io_txrsp_bits_chiOpcode`
是组合变换，当前 RTL 在无候选时固定给出 `7'h04`（8285-8288）。因此不能将复位状态
概括为“所有载荷均为 0”；无效通道的载荷约束仍需下游合同确认。

操作员已将 `previous_project/` 的原验证 Python 源码和测试输入按原字节补入
`ut_project`。这些文件是可复用参考，不能把旧构建包、旧 receipt、旧 coverage 或旧
136 项 PASS 数量当作当前提交的通过证据；一切动态判定必须来自当前构建和当前运行。

## 依据等级与独立来源

`UTProject(action="inspect")` 的 `documents` 为空，当前没有启动时已提供且未变化的独立
功能合同可供引用。因此：

- 版本、提交、配置、RTL 指纹、工程路径和覆盖策略属于可核对的元数据事实。
- 由 RTL 推导出的分配、归并、仲裁、输出、状态视图和复位行为均属于候选行为，只能标为
  `inferred`；关键协议语义未决时标为 `open`。
- RTL 自身、现有测试名称、历史报告、旧模型自检和本轮撰写的文档都不能把功能要求升级为
  `confirmed`。
- 取得对应版本 MainPipe、snoop/RN/bypass、CHI 下游、`respInfo` 消费者和系统复位合同
  前，必须保留 `next_action` 与关闭条件；不得为了全绿把 `inferred/open` 改写为已确认。

## DUT、时钟、复位与参数边界

`ResponseUnit` 顶层模块声明位于 `ResponseUnit.sv:46-323`，没有显式编译期参数。有效结构
由生成的 SystemVerilog 常量、16 组 `buffer_0` 至 `buffer_15` 寄存器（330-1017）以及
两个 `FastArbiter` 实例（7511、8076）直接决定。

- **时钟**：单个 `clock` 输入。所有槽状态与两个仲裁器的 `pendingMask`/`rrGrantMask`
  在 `posedge clock` 更新；没有多时钟域或时钟使能端口。
- **复位**：单个高有效 `reset` 输入。`ResponseUnit` 使用
  `always @(posedge clock or posedge reset)`（2768-3458），两个仲裁器也在
  `posedge clock or posedge reset` 中清零（`FastArbiter_119.sv:876-900`、
  `FastArbiter_121.sv:519-543`）。复位断言时异步清零 16 槽的 valid、任务字段、状态位、
  两拍数据、beatValids、`is_miss` 与两个仲裁器掩码；释放后从清零态恢复。
- **无复位前假设**：生成 RTL 含有 `ENABLE_INITIAL_REG_`/随机寄存器初始化块（5830 起及
  两个仲裁器初始化块）。除非已验证具体仿真初始化配置，合法测试在读取状态或施加事务
  前必须先断言并释放 `reset`，不能把未复位随机态当合法前态。
- **槽结构**：16 个跟踪槽，每槽保存输入任务字段、6 个完成/状态位
  `state_w_datRsp`、`state_w_snpRsp`、`state_w_compack`、`state_w_comp`、
  `state_s_comp`、`state_s_urgentRead`、两拍有效位、两拍 256 位数据和 1 位
  `is_miss`。
- **无参数覆盖**：当前输入没有参数化槽数、数据位宽或配置开关的顶层入口；不得从旧工程
  或测试模型推断其他配置。

## 顶层端口清单与事务时序

### 端口方向、位宽与通道语义

| 端口组 | 方向与位宽 | 事务/采样语义 |
| --- | --- | --- |
| `clock`, `reset` | 输入，各 1 | 上升沿更新；`reset` 高有效并异步置位清零 |
| `io_fromMainPipe_alloc_s4_*` | 输入：`valid` 1；输入状态位 4；任务字段；`is_miss` 1 | 单周期分配事件，无 ready/ack、无数据拍；上升沿尝试装入最低可用槽 |
| `io_fromMainPipe_alloc_s6_*` | 输入：`valid` 1；`state_w_snpRsp` 1；任务字段；两拍数据各 256 | 单周期分配事件，无 ready/ack、无 `is_miss`/其余状态初值；上升沿尝试装入最低可用槽 |
| `io_snRxdat_*` | 输入：`valid` 1、`txnID` 12、`opcode` 7、`dataID` 2、`data` 256 | 单周期输入事件，无 ready；按 `txnID` 匹配，`dataID[1]` 选拍 |
| `io_snRxrsp_*` | 输入：`valid` 1、`txnID` 12、`opcode` 7 | 单周期输入事件，无 ready |
| `io_bypassData_0_*` | 输入：`valid` 1、`txnID` 12、`opcode` 7、`data` 256 | 单周期输入事件；无 `dataID`，只写第 0 拍 |
| `io_bypassData_1_*` | 输入：`valid` 1、`txnID` 12、`opcode` 7、`dataID` 2、`data` 256 | 单周期输入事件；按 `dataID[1]` 选拍 |
| `io_rnRxdat_*` | 输入：`valid` 1、`txnID` 12、`opcode` 7、`resp` 3、`srcID` 11、`dataID` 2、`data` 256 | 单周期输入事件；带响应、来源和两拍数据信息 |
| `io_rnRxrsp_*` | 输入：`valid` 1、`txnID` 12、`opcode` 7、`srcID` 11 | 单周期输入事件，无 ready |
| `io_txrsp_ready` / `io_txrsp_*` | `ready` 输入 1；输出 `valid` 1、`tgtID` 11、`srcID` 11、`txnID` 12、`dbID` 12、`chiOpcode` 7、`resp` 3、`fwdState` 3、`pCrdType` 4 | `valid && ready` 的上升沿接受一次响应并更新所选槽 |
| `io_txdat_ready` / `io_txdat_*` | `ready` 输入 1；输出 `valid` 1、`tgtID` 11、`srcID` 11、`txnID` 12、`homeNID` 11、`dbID` 12、`resp` 3、`fwdState` 3、两拍 `data` 各 256 | `valid && ready` 的上升沿接受一次读数据并更新所选槽 |
| `io_respInfo_0..15_*` | 16 路输出，每路 `valid` 1、`set` 13、`tag` 27、`opcode` 7、`reqID` 12、`w_snpRsp` 1、`w_compdata` 1、`w_compack` 1、`is_miss` 1 | 组合状态视图，无 ready/ack；采样时机须按组合视图与寄存状态分开 |
| `io_urgentRead_ready` / `io_urgentRead_*` | `ready` 输入 1；输出 `valid` 1、`set` 13、`bank` 2、`tag` 27、`tgtID` 11、`srcID` 11、`txnID` 12、`pCrdType` 4 | `valid && ready` 的上升沿接受一次紧急读请求，其中输出 `txnID` 取自槽的 `task_reqID` |

两条分配通道共同的任务字段及位宽为：`set[12:0]`、`bank[1:0]`、`tag[26:0]`、
`off[5:0]`、`size[2:0]`、`refillTask`、`bufID[3:0]`、`reqID[11:0]`、`replSnp`、
`snpVec_0`、`tgtID[10:0]`、`srcID[10:0]`、`txnID[11:0]`、`homeNID[10:0]`、
`dbID[11:0]`、`fwdNID[10:0]`、`fwdTxnID[11:0]`、`chiOpcode[6:0]`、`resp[2:0]`、
`fwdState[2:0]`、`pCrdType[3:0]`、`retToSrc`、`doNotGoToSD`、`expCompAck`、
`allowRetry`、`order[1:0]`、`memAttr_allocate`、`memAttr_cacheable`、
`memAttr_device`、`memAttr_ewa`、`snpAttr`。DUT 没有分配 ready/ack、内部槽号导出、
flush/redirect 或单独的错误上报端口；不得虚构这些接口义务。

### 时序与合法前提

- 所有寄存器在 `clock` 上升沿采样输入并更新；输入事件在边沿前有效即可被对应逻辑读取，
  不应假设输入侧存在 ready 反压。
- `txrsp`、`txdat`、`urgentRead` 的 `valid` 是组合申请，`ready` 是下游电平；只有边沿上
  `valid && ready` 才完成握手并推进对应状态。
- `respInfo` 是组合视图：`valid` 与 `w_compack` 含同拍组合项，不能把 `respInfo` 当成纯
  寄存器快照。
- RTL 自身可从任意寄存器内容演化，但功能契约的合法输入域仍需上游保证：任务字段与
  opcode 合法、分配配额不超限、同一在途事务的身份/拍序列符合上游协议、系统复位和重放
  有明确语义。合法测试需主动构造复位后状态，不应依赖 RTL 内部未导出的实现细节或读取
  DUT 状态生成 expected。
- 当前没有独立系统合同确认 `dataID[0]`、重复/迟到拍、重复 `reqID`、满槽丢弃、背压期间
  载荷稳定、无效通道载荷、复位取消/重放以及 `txrsp` opcode 变换。这些均保留为
  `open` 或 `inferred`，不能写成已确认协议要求。

## 当前功能理解与候选要求

以下结构事实用于支撑 `requirements` 中的候选行为；它们来自当前 RTL 推导，不等同于独立
规范确认：

- 每槽六个完成/状态位都成立时 `will_free` 为 1：`state_w_datRsp`、
  `state_s_comp`、`state_w_compack`、`state_w_snpRsp`、`state_w_comp`、
  `state_s_urgentRead`（`ResponseUnit.sv:1264-1311`）。`will_free` 当拍
  `respInfo_valid = buffer_valid & ~will_free` 提前为 0，下一上升沿清 valid。
- `state_w_snpRsp=1` 表示 snoop 响应已收齐；`rnRxrsp` opcode `0x2` 在
  `w_datRsp & s_comp & ~w_compack` 时置 `w_compack`；`s_comp` 由 `txdat`/`txrsp`
  握手置位，分配时清 0。
- `s_urgentRead` 分配时置 1；仅 `rnRxrsp` opcode `0x1` 可按
  `newSnpVec_1_0 | beatValids_0 | beatValids_1 | state_w_datRsp` 重算为 0；`urgentRead`
  握手后重新置 1。
- `isRead = (chiOpcode == 7'h07) | (chiOpcode == 7'h26)`；读槽走 `txdat`，其他槽走
  `txrsp`。`txdat` 不要求 `state_w_comp`，`txrsp` 要求 `state_w_comp`，二者不要求
  `state_w_compack`。
- 输入匹配键是槽的 `task_reqID == channel.txnID` 且槽 valid；不是 `task_txnID`。多槽
  同时匹配时逻辑选最低槽号；重复 `reqID` 是否合法尚无独立合同。
- `dataID` 只有 `dataID[1]` 被读取，`snRxdat`/`rnRxdat`/`bypassData_1` 的
  `dataID[0]` 无读者；`bypassData_0` 无 `dataID` 端口。当前 RTL 中没有字段裁剪之外的
  握手或时钟义务。

当前阶段的 20 条候选要求分为：

| 行为族 | 要求 ID | 主要观察对象 | 依据状态 |
| --- | --- | --- | --- |
| 槽位分配与生命周期 | `FC-ALLOC-SELECT`, `FC-ALLOC-S4`, `FC-ALLOC-S6`, `FC-ALLOC-FREE` | `respInfo` 占用/字段、后续输出资格、释放拍与再分配 | 全部 `inferred` |
| 输入归并与错误路径 | `FC-SNRXDAT`, `FC-RNRXDAT`, `FC-BYPASS`, `FC-SNRXSP`, `FC-RNRXSP-SNP`, `FC-RNRXSP-COMPACK`, `FC-RN-COMBINED`, `FC-MATCH-UNIQUE` | `respInfo` 状态、`txdat` 两拍、`txrsp` 响应、`urgentRead`、无匹配副作用 | 多为 `inferred`；匹配唯一性为 `open` |
| 输出与仲裁 | `FC-TX-RSP`, `FC-TX-DAT`, `FC-TX-ARB`, `FC-TX-BACKPRESSURE` | `txrsp`/`txdat` valid、字段、两通道顺序、握手后的释放 | 前三者 `inferred`，背压稳定性 `open` |
| 紧急读 | `FC-URGENT` | `urgentRead_valid`、最低槽载荷、握手后再次申请 | `inferred`，协议含义仍待确认 |
| 状态视图 | `FC-INFO-VIEW`, `FC-INFO-COMPACK` | 16 路 `respInfo` 的 valid/字段与同拍/下拍 `w_compack` | 视图 `inferred`，同拍采样 `open` |
| 复位 | `FC-RESET` | reset 断言/释放后的 valid、槽字段、仲裁状态与恢复 | `open`，在途取消/重放无独立依据 |

正式 YAML `requirements` 在文末维护；`behavior_groups` 与 `checkpoints` 留待后续
功能规格分析阶段按上述候选要求正式关联，不在本阶段提前声称验证通过。

## 观察点精度与未证明义务

下表逐项对照“设计要求、RTL 读写者、实际导出端口”。无法从端口关闭的字段不得因当前端口
无接线而删除要求；需要独立消费者合同或结构证据才能关闭。

| 观察项 ID | 字段或行为 | 当前 RTL 写者/读者 | 实际导出与观察路径 | 判断、关闭条件与承接 | 对结论的影响 |
| --- | --- | --- | --- | --- | --- |
| P-01 | `dataID[0]` | `snRxdat`/`rnRxdat`/`bypassData_1` 端口为 `[1:0]`，RTL 只使用 `dataID[1]`（1656-1718、1943、3577-3604）；当前文件无 `dataID[0]` 读者 | `dataID` 是输入，bit0 不影响任何可见输出 | 保留未证明：上游/CHI 合同需确认合法编码与低位语义；若低位有独立含义，当前实现存在别名风险 | 不能把不同 `dataID` 编码当作已验证的不同拍 |
| P-02 | 内部 `s_comp`、`s_urgentRead`、`beatValids[1:0]` | 寄存器写者见 3556-3606；读者参与资格、释放和 `respInfo`/仲裁 | 无直接端口；只能由 `respInfo_valid`、输出 valid/握手、释放时机间接观察 | 保留观察盲区；用可区分的外部事件验证，必要时要求上层导出或补充结构证据 | 不能声称直接断言了这些内部位 |
| P-03 | `off/size/refillTask/bufID/retToSrc/doNotGoToSD/expCompAck/allowRetry/order/memAttr_*/snpAttr/fwdNID/fwdTxnID` 等任务字段 | s4/s6 分配时写入（3463-3528），另有复位/初始化；未见顶层输出或有效逻辑消费，部分只作为 arbiter 未使用的输入 | 无顶层输出消费；`txrsp`/`txdat`/`urgentRead` 端口也不导出这些位 | 保留未证明：需上下游接口合同确认是否应转发；不能以“端口没接”关闭 | 不能把这些字段的转发语义写成已验证 |
| P-04 | `txrsp` 字段集合 | 仲裁器输出连接到 `txrsp` 顶层（8042-8074），`chiOpcode` 变换在 8285-8288 | 导出 tgtID/srcID/txnID/dbID/chiOpcode/resp/fwdState/pCrdType；不导出 homeNID/set/tag/reqID/data | 保留未证明：下游是否需要被裁剪字段；取得 CHI/txrsp 合同后关闭 | 输出字段完整性尚未建立 |
| P-05 | `txdat` 字段集合 | 仲裁器输出连接到 `txdat` 顶层（8271-8289） | 导出 tgtID/srcID/txnID/homeNID/dbID/resp/fwdState 和两拍 data；不导出 chiOpcode/pCrdType/set/tag/reqID | 保留未证明：下游字段需求及数据拍顺序合同 | 不能在缺少合同处声称载荷完整 |
| P-06 | `urgentRead` 字段集合 | 组合选择与载荷映射在 1083-1144、8466-8473；输出 `txnID` 来自 `task_reqID` | 导出 valid、set、bank、tag、tgtID、srcID、txnID、pCrdType；不导出 dbID/homeNID/chiOpcode/resp | 保留未证明：紧急读请求最小字段和身份域；下游合同 | 紧急读身份/载荷是否充分未确认 |
| P-07 | `respInfo_bits_w_compack` 组合项 | 每槽组合 `w_compack = register | (rnRxrsp_valid & opcode==2 & txnID==task_reqID)`（8297-8299 等） | 直接导出 16 路 `respInfo`；同拍组合与下一拍寄存可被分别观察 | 保留 `open`：不检查槽 valid/w_datRsp/s_comp/最低槽优先级，消费者采样契约未提供 | 同拍/下拍视图差异不能自行消解 |
| P-08 | `is_miss` | s4 装载输入（3605-3606），s6 分配强制清 0，其他路径保持；顶层输出 `respInfo.is_miss`，并参与 `txrsp` opcode 映射 8288 | `respInfo_*_bits_is_miss`；`txrsp_bits_chiOpcode` 间接 | 保留未证明：s6 路径是否允许 miss、`is_miss` 所有权；需上游/CHI 合同 | s6 miss 信息的可见性不能假定 |
| P-09 | 分配接收回执 | `alloc_s4/s6` 只有输入 valid，无 returned ready/ack；满槽/配额不足静默不分配，freeVec/canAlloc 在 1313-1476 | 仅能通过下一拍 `respInfo` 占用变化间接判断；无拒绝回执 | 保留 `open`：上游配额、超配和重放合同未确认；需 MainPipe/系统承接 | 不能把“槽未增加”称为已证明的接受语义 |
| P-10 | `urgentRead` 无效载荷 | `urgentIdx` 在无 urgent 槽时落到槽 15（1098-1127），载荷仍由该索引驱动 | `io_urgentRead_bits_*` 与 valid 同时存在；valid=0 时未定义性由消费者合同决定 | 保留 `open`：下游是否要求 invalid 载荷为 0；取得下游合同后补判 | 不能只看 valid 忽略无效载荷合同 |
| P-11 | `respInfo_valid` 提前下降 | `io_respInfo_i_valid = buffer_i_valid & ~will_free_i`（8290 等；will_free 1264-1311） | will_free 拍提前为 0，下一拍寄存器 valid 清 0 | 保留未证明：消费者是否在 will_free 拍采样；MainPipe/respInfo 合同 | 与寄存器 valid 相差一拍，不能混用采样点 |
| P-12 | `txrsp_bits_chiOpcode` 变换 | `{6'h2, (orig==0x1B | orig==0x17 | (orig==0x42 & is_miss))}`（8285-8288） | 仅见 `txrsp` 输出；无原始 opcode 的独立旁路 | 保留 `open`：CHI/txrsp 下游语义未确认 | 映射错误会改变下游解码 |
| P-13 | 复位后无效载荷 | reset 清零槽和仲裁器；`txrsp_valid` 为 0，但 `txrsp_bits_chiOpcode` 仍按组合表达式输出 `7'h04` | reset 期间可观察全部 valid 及 payload | 保留未证明：无效通道 payload 约束未确认；不能概括为全载荷为 0 | 防止用错误的零载荷假定制造伪反例或伪通过 |

## 责任边界

| 范围 | `ResponseUnit` 本层候选责任 | 上游/下游或系统承接 | 本层观察与禁止副作用 |
| --- | --- | --- | --- |
| 槽位分配与生命周期 | 在空闲槽接收 `s4/s6` 分配事件，保存任务与状态，并在满足完成条件后释放 | MainPipe 保证分配配额、字段和编码合法；系统处理拒绝、超时或重放策略 | 不覆盖已占用槽；释放后不出现幽灵响应；DUT 无分配回执时不得把“无崩溃”当作接受成功 |
| 响应与数据归并 | 按事务身份和当前 RTL 条件把 snoop、RN、bypass 的响应/数据合并到槽位 | snoop/RN/bypass 生产者保证事务身份唯一、拍序列、错误和重试时序合法 | 无匹配或无副作用路径不得污染其他槽；多匹配、迟到或重复输入的合法性须由合同确认 |
| 输出与仲裁 | 对 `txrsp`、`txdat`、`urgentRead` 产生资格、选择候选并在握手沿更新状态 | 下游保证 `ready` 语义、握手稳定性、消费与不重复发射 | 未握手不得错误推进完成状态；输出载荷必须来自被选槽；背压稳定性须有独立合同或成对证据 |
| 状态视图 | 导出 16 路 `respInfo` 的 valid 和字段，包括可能的同拍组合项 | `respInfo` 消费者负责规定采样相位、接受条件与字段完整性 | 组合值与寄存值的时序差异必须显式记录，不能由观察者自行改相位消除差异 |
| 复位 | 按当前 RTL 清零内部槽状态和仲裁器状态 | 系统负责在途事务取消、重放和软件可见一致性 | 可观察清零与在途取消是两项不同责任；缺少系统复位合同前不得把在途复位算作通过 |
| 单元外系统 | 不属于本 DUT 的硬件验收范围 | MainPipe、缓存切片、CHI 一致性协议、内存网络和整核集成 | 本层通过不能外推为整个 `llc/slice` 或系统正确 |

## 主要风险与待确认项

| 风险 ID | 现象或缺口 | 影响 | 当前处置与关闭条件 |
| --- | --- | --- | --- |
| R-DOC | `documents` 为空，只有 RTL 推导和历史参考 | 不能确认任何独立功能要求，也不能宣布硬件通过 | 保持 `inferred/open`；取得对应版本接口与协议资料后重新盘点并逐条确认 |
| R-VERSION-DELTA | 当前提交、三份 RTL 哈希、生成器版本和历史源码行号与旧交付不同 | 旧测试、旧模型和旧行号可能已失配，旧 PASS 不可迁移为当前证据 | 当前已回核 20 条候选逻辑并更新行号；旧 RTL 字节未提供，精确 diff 继续保留 `open`，后续用旧快照/新受管构建复核 |
| R-ALLOC-FULL | DUT 无分配 ready/ack；满槽、s4 无剩余槽或同拍双分配配额不足时直接不分配（1313-1476） | 上游无法仅凭端口获知丢弃，任务可能悬挂 | 确认 MainPipe 配额与同拍分配合同；用可区分分配与已有槽保护场景检查，未确认前保留 OPEN |
| R-DATAID-ZERO | `dataID[1:0]` 只有 bit1 被消费，bit0 无读者；`bypassData_0` 无 dataID | 不同合法编码可能别名到同一拍，导致覆盖或漏拍 | 取得当前配置合法 `dataID` 编码；对合法值与别名域分别处置并记录覆盖 |
| R-S4-STALE-DATA | s4 分配不清零两拍数据，只清 beatValids（3580-3604）；单拍 bypass/RN/SN 后 `w_datRsp` 可能置 1 而另一拍仍是旧值 | 读数据可能携带旧拍，不能在无合同情况下认定正确 | 确认 s4 数据合法域与旧拍保留语义；构造可区分旧数据场景并保留波形 |
| R-WDAT-CLEAR | 命中 `rnRxdat`/`snRxdat` 时 `state_w_datRsp` 按拍条件重算而非 sticky OR（2022-2030、3563-3606） | 重复/迟到拍可能导致完成标志提前或回退 | 取得拍序列与迟到/重复拍合同；补重复拍和 s4 初始 `w_datRsp=1` 对照 |
| R-DATA-SN-PREMATURE | `snRxdat` 用更新前 `beatValids` 和判定恰有一拍（1637-1638、2022-2030） | 重复拍在旧状态恰有一拍时可能被误认为第二拍，导致 `w_datRsp` 提前置位 | 合法拍序列与重复拍合同确认前保留怀疑；用双拍和重复拍定向对照与波形区分 |
| R-S6-FORCED | s6 分配强制 `w_datRsp=1`、`w_comp=1`、`w_compack=0`、`is_miss=0`、`beatValids=11`、`s_urgentRead=1`（3496-3606） | 若 s6 事务需要 miss、等待 compack 或不同数据有效条件，强制初值可能不符协议 | 确认 s6 路径事务类型与状态初值合同；补 s6 直出及 s6 后补 compack 场景 |
| R-TXRSP-NO-COMPACK | `txrsp`/`txdat` 资格都不要求 `w_compack`，只有释放要求六位含 `w_compack` | 响应可能早于 compack 发出，可能与下游时序契约冲突 | 确认下游何时允许相对 compack 发射；补顺序对照 |
| R-S6-MISS | `buffer_is_miss` 仅 s4 装载，s6 强制 0；`txrsp` 的 0x42 映射又使用该位 | 从 s6 进入的 miss 事务可能丢失 miss 信息 | 确认 s6 是否允许 miss 及 `is_miss` 所有权；补对应输出对照 |
| R-TX-ARB-STABLE | `FastArbiter_119/121` 的 `chosenOH` 是当前 valids 与历史 mask 的组合函数；等待期间候选变化可改变输出 | 若下游要求标准 ready/valid 保持，存在背压稳定性风险 | 取得握手稳定性合同；做背压期间新候选到达的成对场景并保留观察 |
| R-URGENT | `urgentRead` 仅看 `valid & ~s_urgentRead` 的最低槽，不按 opcode/is_miss/读属性过滤；无效时载荷仍由索引选择而非显式清零 | 可能发送不应发的请求、造成固定优先级饥饿，或无效载荷被依赖 | 取得紧急读协议、允许事务与时限合同；验证触发、竞争、握手和无效载荷边界 |
| R-RESP-ERR | `rnRxdat` 的 `resp[2]` 对 chiOpcode 0x7 改 `task_resp`、对 0x8/0x9 清 `w_comp`、0x26 不处理（2151-2171） | 错误响应组合的 resp/完成和释放行为可能不符协议 | 取得 CHI/RN 错误语义；用合法性明确的正反对照，禁止以 RTL 输出反推 expected |
| R-MATCH-ID | 所有响应按 `valid & task_reqID==txnID` 匹配；多槽同 reqID 选最低槽且不报告歧义 | 身份重复会污染槽位，跨通道同拍命中优先级也依赖输入合法域 | 明确上游是否保证在途 reqID 唯一；验证唯一流、无匹配和重复身份出域处置 |
| R-RESET-INFLIGHT | 异步复位清寄存器可直接观察，但在途取消、重放与复位周期外部协议未定义 | 无法仅从 RTL 判断复位期系统义务 | 取得系统复位合同后定义终态/生效沿/重放并补定向；在此之前不得把在途复位计为通过 |
| R-INFO-COMPACK | `respInfo.w_compack` 同拍 OR `rnRxrsp opcode 2`，不检查槽状态/优先级，与下一拍寄存不同（8297-8299） | 消费者若依赖同拍组合或稳定寄存会产生不同快照 | 确认消费者采样相位与接受条件；同拍和下拍分别采样，不判为已确认之前保持 open |
| R-INFO-EARLY-DROP | `respInfo_valid = buffer_valid & ~will_free` 在释放拍提前下降 | 以寄存器 valid 为期待的消费者可能看到一拍差异 | 确认消费者 sample 合同；在 will_free 拍与下一拍双点采样 |
| R-TXRSP-OPCODE | `txrsp_bits_chiOpcode` 将 0x1B/0x17/（0x42 且 `is_miss`）映射为 0x05，其余为 0x04 | 映射语义未知，错误映射会改变下游解码；复位无效时仍为 0x04 | 取得 CHI/txrsp 下游合同确认编码与无效载荷要求 |
| R-OBSERVABILITY | 槽号、内部完成/紧急状态和多个任务字段未导出，部分字段无输出消费者 | 仅靠顶层端口无法证明完整内部调度和字段转发 | 对每项外部端口的间接性质与独立消费者合同逐项归责；无端口且无合法观察路径的项保留未证明 |
| R-COVERAGE-REACH | 生成 RTL 的分支/翻转依赖内部状态及 16 槽组合，合法输入可能无法命中部分原生零点 | 不能通过删 bin、降目标或扩大豁免制造合格结果 | 使用合法激励、结构证明或独立合同逐项处置；无依据零点保持 gap 并记录精确 selector |

## 覆盖目标与验证门禁

以下门禁在本次任务中同时成立，任何一项都不能被另一项替代：

1. **原始行覆盖硬下限**：最终当前全量运行的原始行覆盖率必须严格大于 `60%`。
2. **政策原生目标不放宽**：严格保留 `COVERAGE-POLICY.json` 与
   `ucagent-ut.yaml` 的 `line >= 99%`、`branch >= 99%`、`toggle >= 90%`。原始行覆盖
   超过 60% 不意味着 99/99/90 目标自动达标，也不授权通过扩大豁免制造有效覆盖率。
3. **功能覆盖目标不放宽**：采用 Toffee 默认目标，每个正权重 cover group、point 和
   cross 除非验证合同有独立依据外均须达到 `100%`；不得删除分箱、缩小交叉、降低目标或
   扩大排除范围。
4. **场景与缺口复核不变**：必验场景、反例、失败、未确认项及覆盖零点逐项复核；覆盖命中
   数本身不代表设计正确。
5. **证据必须绑定当前输入**：受管构建必须匹配当前三份 RTL 和登记配方；冒烟、定向、
   稳定全量均使用本工作区新结果目录。旧构建、旧 receipt、旧 coverage 或旧报告只作参考，
   不得签发当前通过。
6. **真实状态保留**：真实 `FAIL`、`ERROR`、`XFAIL`、`SKIP`、`UNCERTAIN` 与未确认项均
   原样保留；验证设施错误先修复，合法输入下的真实 DUT 失败保留并定位，不被删例或断言
   放宽掩盖。
7. **原始门禁对账**：最终以当前签名全量 `RunToffee`、适用的 `BuildToffeeDUT` 回执、
   `CoverageInfo`/原生覆盖审阅、原 Checker 门禁和 `UTProject(action="summary")` 对账。

覆盖零点必须区分“缺要求、缺用例、缺观察、已证不适用”。不适用结论需要独立合同、
结构证明或明确配置边界，不能仅以“当前未命中”或“难以激励”为由排除。

## 退出约定与结论边界

### 硬件通过交付

只有以下条件全部满足，才可声明当前 `ResponseUnit` 达到约定硬件验收条件：

- 所有纳入范围的功能要求均可追溯到当前版本适用的独立来源；或对 `inferred/open` 项有足以
  支持预期的独立依据，且不存在阻塞性未决合同。
- 全部必验场景和活动行为在真实原生 DUT 上执行，覆盖边界、反例、背靠背、背压、错误和
  复位等约定结果域；每项使用独立预期和实际比较，并完成有界结束义务。
- 没有未归因的真实 DUT `FAIL`、环境 `ERROR`、未偿还事务义务或阻塞性 `open` 风险。
- 当前全量原始行覆盖率严格大于 `60%`，并同时满足 `line >= 99%`、`branch >= 99%`、
  `toggle >= 90%` 及功能覆盖默认 `100%` 目标；所有剩余零点都有合规处置并完成审阅。
- 当前全量、构建输入、RTL 指纹、签名 receipt、精确 nodeid、覆盖产物和最终摘要一致。

### 可如实披露未完成范围的报告交付

如果独立资料、关键协议条件或必验证据仍不齐备，本次可以交付验证报告，但必须满足：

- 报告明确区分文档/工作流进展、实际动态结果与硬件是否通过，不得把报告交付写成硬件通过。
- 列出本轮真实运行、通过、失败、未运行和不确定项；结论绑定当前源码、构建身份、精确
  nodeid 与必要波形窗口。
- 保留全部 `inferred/open` 要求、主要风险、未覆盖结果域、真实失败和覆盖缺口，逐项写明
  影响、承接方、下一动作和关闭条件。
- 覆盖未达标或仍有必验缺口时给出当前原生 selector 与分类，不为获得绿色结果降低阈值、
  删除分箱、扩大豁免或忽略失败。
- 已签发回执、原始日志、波形和失败证据不可覆盖或删除；更新结论时保持旧证据可追溯。

当前输入处于 `derive` 模式且没有独立规格，因此本轮基线不预设硬件通过结论。最终是否可以
声明硬件通过，必须由后续实际复验结果与本退出约定共同决定；若关键功能仍只能保持
`inferred/open`，则只能按上述规则如实交付报告并保留 `INCOMPLETE` 边界。

## 检查点设计与采样约定

- 输入激励在 `clock` 上升沿前稳定。需要检查 `respInfo` 同拍组合项（例如
  `bits_w_compack`）时，在该上升沿前读取组合值；寄存状态和由寄存状态驱动的输出在上升沿
  完成更新后采样。只有 `valid && ready` 的上升沿才算一次 `txrsp`、`txdat` 或
  `urgentRead` 握手。
- expected 由输入历史和本规格声明的候选规则在独立软件槽模型中计算，不读取 DUT 内部
  寄存器、`respInfo` 现值或历史旧运行反推。内部 `s_comp`、`s_urgentRead`、`beatValids`
  等没有直接端口的量只能通过握手、`respInfo_valid`、输出资格和释放时序间接核对，盲区按
  P-02 和 R-OBSERVABILITY 保留。
- 每个检查点的 `completion` 必须规定有限观察窗口：至少包含激励拍、下一寄存拍和输出稳定
  后的首次比较拍；对期待输出的场景持续施加合法 `ready` 直至握手或窗口到期，对所有已接受
  事务逐身份结清，并检查窗口内没有额外输出、重复释放或未声明槽变化。窗口到期仍未出现
  握手是失败/不确定，不得记为通过。
- 依赖尚无独立合同的行为（背压保持、重复 `reqID`/拍、`dataID[0]`、无效载荷、在途复位
  取消/重放、`respInfo` 消费者采样相位和 `txrsp` opcode 语义）只记录实际观察并保持
  `open`，不能由检查点设计或单次命中升级为硬件通过。

### 检查点与要求、实际观察路径对照

下表把 20 个稳定检查点逐一落到真实端口、有效采样相位和不可直接观察的状态。内部寄存器
没有导出端口时，只允许通过表中列出的外部后果间接比较，不得在检查器里直接读取 DUT 状态
来生成 expected 或把推断写成直接断言。

| 检查点 | 关联要求 | 合法刺激与有效相位 | 直接可观察的真实端口/字段 | 无直接端口或保留为 open 的边界 |
| --- | --- | --- | --- | --- |
| `CK-ALLOC-SELECT` | `FC-ALLOC-SELECT` | reset 释放后，在 `posedge clock` 前稳定单路/同拍 `alloc_s4`、`alloc_s6`、满槽与 `will_free` 拍事件 | 下一拍逐路 `io_respInfo_i_valid/bits_set/bits_tag/bits_opcode/bits_reqID`，以及后续输出中的任务身份 | 内部 `freeVec/canAlloc/insertIdx` 不导出；满槽/同拍配额与丢弃责任为 open |
| `CK-ALLOC-S4` | `FC-ALLOC-S4` | `posedge` 前驱动 s4 及可区分的任务、输入状态、`is_miss`；目标槽预置旧数据 | 下一拍 `io_respInfo_i_valid/bits_set/bits_tag/bits_opcode/bits_reqID/bits_w_snpRsp/bits_w_compdata/bits_w_compack/bits_is_miss`；后续 `io_txrsp_*`、`io_txdat_*`、`io_urgentRead_*` 的导出载荷 | `s_comp`、`s_urgentRead`、`beatValids` 及 `off/size/refillTask/bufID/retToSrc/...` 未直接导出；旧数据保留协议为 open |
| `CK-ALLOC-S6` | `FC-ALLOC-S6` | `posedge` 前驱动 s6 及任务、`state_w_snpRsp`、两拍数据；复用不同旧状态槽 | 下一拍上述 `io_respInfo_i_*` 字段；后续 `io_txrsp_valid/bits_*` 与 `io_txdat_valid/bits_task_*/bits_data_data_0_data/bits_data_data_1_data` | 强制内部位只通过 `w_compdata/w_compack/is_miss`、输出资格与释放间接核对；s6 miss/事务类型为 open |
| `CK-ALLOC-FREE` | `FC-ALLOC-FREE` | 在独立模型中把六项状态构造到全 1，于组合成立拍采样并在 `posedge` 前插入新分配 | `will_free` 拍与下一拍的 `io_respInfo_i_valid`、全部 `io_respInfo_i_bits_*`，以及后续 `io_txrsp_valid/io_txdat_valid/io_urgentRead_valid` | `buffer_valid` 与六项内部状态不导出；释放条件与再分配义务保持 inferred/open |
| `CK-SNRXDAT` | `FC-SNRXDAT` | `posedge` 前发送匹配 `io_snRxdat_valid`、`bits_opcode=7'h04`、`bits_txnID`、`bits_dataID[1]=0/1`、`bits_data_data` | 下一拍 `io_respInfo_i_bits_w_compdata` 与全部 `io_respInfo_i_*`；后续 `io_txdat_valid/bits_data_data_0_data/bits_data_data_1_data` 及握手 | `beatValids` 不导出，仅由 `w_compdata` 与 txdat 数据后果间接核对；重复/乱序拍合同为 open |
| `CK-RNRXDAT` | `FC-RNRXDAT` | `posedge` 前发送匹配 `io_rnRxdat_valid`、`bits_opcode=7'h01`、`bits_dataID[1]`、`bits_srcID`、`bits_resp[2]`、`bits_data_data` | 下一拍 `io_respInfo_i_bits_w_snpRsp/bits_w_compdata` 及全字段；后续 `io_txdat_valid/bits_task_*/bits_data_*` 与 `io_txrsp_valid/bits_resp` | `snpVec_0`、`beatValids`、`state_w_comp` 不导出；错误编码合法性为 open |
| `CK-BYPASS` | `FC-BYPASS` | `posedge` 前驱动 `io_bypassData_0_*` 或 `io_bypassData_1_*`，并构造同槽/同拍竞争与旧数据对照 | 下一拍 `io_respInfo_i_bits_w_compdata`；后续 `io_txdat_valid/bits_data_data_0_data/bits_data_data_1_data`、完整任务载荷与释放 | `beatValids` 不导出；单拍 bypass 完成与未写拍旧数据协议为 open |
| `CK-SNRXSP` | `FC-SNRXSP` | `posedge` 前发送 `io_snRxrsp_valid`、`bits_opcode=7'h04/7'h05`，并构造 `io_rnRxdat_valid` 错误抑制同拍 | 下一拍全部 `io_respInfo_i_*`；后续 `io_txrsp_valid/bits_tgtID/bits_srcID/bits_txnID/bits_dbID/bits_chiOpcode/bits_resp/bits_fwdState/bits_pCrdType` 与释放 | `state_w_comp` 不导出，只能由 txrsp 资格间接核对；opcode 语义为 open |
| `CK-RNRXSP-SNP` | `FC-RNRXSP-SNP` | `posedge` 前发送 `io_rnRxrsp_valid`、`bits_opcode=7'h01`、`bits_srcID`，覆盖 `state_w_snpRsp=0/1` 与不同拍/数据前态 | 下一拍 `io_respInfo_i_bits_w_snpRsp` 及全字段；组合拍/握手拍的 `io_urgentRead_valid/bits_set/bits_bank/bits_tag/bits_tgtID/bits_srcID/bits_txnID/bits_pCrdType` | `snpVec_0`、`s_urgentRead` 不导出；srcID/opcode 语义为 open |
| `CK-RNRXSP-COMPACK` | `FC-RNRXSP-COMPACK` | `posedge` 前发送 `io_rnRxrsp_valid`、`bits_opcode=7'h02`、`bits_txnID`，覆盖接受条件正反例与重复 reqID | 同拍 posedge 前与下一拍的 `io_respInfo_i_bits_w_compack`、`bits_w_compdata`、`bits_w_snpRsp`、`io_respInfo_i_valid`；随后释放与输出 | `state_w_compack` 的寄存/组合差需按相位区分；compack 相对 tx 握手时序为 open |
| `CK-RN-COMBINED` | `FC-RN-COMBINED` | `posedge` 前同时驱动 `io_rnRxdat_valid` 与 `io_rnRxrsp_valid`，覆盖同/异 txnID、srcID、resp[2]、replSnp，并保留单路对照 | 下一拍 `io_respInfo_i_bits_w_snpRsp/bits_w_compdata` 及全字段；后续 `io_urgentRead_*`、`io_txdat_*`、`io_txrsp_*` 的 valid、完整导出载荷与握手 | `snpVec_0`、`beatValids`、`s_urgentRead` 不导出；双路同拍合法性为 open |
| `CK-MATCH-UNIQUE` | `FC-MATCH-UNIQUE` | `posedge` 前构造唯一 reqID、重复 reqID、同拍多通道以及 txnID/opcode/replSnp/w_snpRsp/状态负例 | 下一拍全部 16 路 `io_respInfo_i_valid/bits_*`；后续 `io_txrsp/io_txdat/io_urgentRead` 身份字段，用唯一 `txnID/dbID/set/tag` 识别槽 | 内部匹配向量不导出；重复 reqID 合法性和冲突处置为 open |
| `CK-TX-RSP` | `FC-TX-RSP` | 在独立模型中建立非读合格槽；组合拍拉高 `io_txrsp_ready`，仅 `valid&&ready` 的 posedge 计握手 | posedge 前 `io_txrsp_valid/bits_tgtID/bits_srcID/bits_txnID/bits_dbID/bits_chiOpcode/bits_resp/bits_fwdState/bits_pCrdType`；握手后该路 `io_respInfo_i_*` 与释放 | `s_comp` 不导出，由下一拍输出资格消失及释放间接核对；chiOpcode 映射和 compack 相对时序为 open |
| `CK-TX-DAT` | `FC-TX-DAT` | 在独立模型中建立读槽并预置两拍可区分数据；组合拍拉高 `io_txdat_ready` | posedge 前 `io_txdat_valid/bits_task_tgtID/bits_task_srcID/bits_task_txnID/bits_task_homeNID/bits_task_dbID/bits_task_resp/bits_task_fwdState/bits_data_data_0_data/bits_data_data_1_data`；握手后 `io_respInfo_i_*` 与释放 | `s_comp` 不导出；下游字段裁剪和拍顺序合同为 open |
| `CK-TX-ARB` | `FC-TX-ARB` | 构造多个唯一身份的合格槽，连续握手并穿插 ready=0 与双通道同拍 | 每拍 `io_txrsp_valid/bits_*`、`io_txdat_valid/bits_*` 的完整导出字段；握手后对应路 `io_respInfo_i_*` 与释放 | `chosenOH/pendingMask/rrGrantMask` 不导出；顺序只能由唯一载荷反推，公平性/无饥饿为 open |
| `CK-TX-BACKPRESSURE` | `FC-TX-BACKPRESSURE` | `posedge` 前拉低 `io_txrsp_ready` 或 `io_txdat_ready` 若干拍，等待期改变候选后恢复 ready | ready=0 每拍完整采样两通道 `valid` 与全部导出载荷；恢复后采样握手拍及后续结清 | 内部选择未锁存；ready/valid 稳定性合同缺失时为 open，不得以无变化或超时证明合同 |
| `CK-URGENT` | `FC-URGENT` | 用 `rnRxrsp(opcode=7'h01)` 使模型预测 `s_urgentRead=0`，交替驱动 `io_urgentRead_ready`，并覆盖分配初值与无候选 | 组合拍 `io_urgentRead_valid/bits_set/bits_bank/bits_tag/bits_tgtID/bits_srcID/bits_txnID/bits_pCrdType`；握手后下一拍与释放 | `s_urgentRead` 不导出，只能由 urgentRead 资格和握手后消失间接核对；协议含义及 valid=0 载荷为 open |
| `CK-INFO-VIEW` | `FC-INFO-VIEW` | 覆盖空/单/多槽、分配/更新后、`will_free` 拍和释放后；在 posedge 前与后分别采样组合视图 | 每拍 16 路 `io_respInfo_i_valid/bits_set/bits_tag/bits_opcode/bits_reqID/bits_w_snpRsp/bits_w_compdata/bits_w_compack/bits_is_miss` | `buffer_valid`、`will_free` 与原始槽状态不导出；消费者采样相位及 will_free 提前下降为 open |
| `CK-INFO-COMPACK` | `FC-INFO-COMPACK` | `posedge` 前驱动 `io_rnRxrsp_valid`、opcode 0x2 与匹配 txnID，覆盖内部接受/拒绝槽和重复 reqID | 同拍 posedge 前与下一拍的 16 路 `io_respInfo_i_bits_w_compack`，以及 `bits_w_compdata/bits_w_snpRsp/io_respInfo_i_valid` | 同拍组合项不检查槽状态；消费者采样相位为 open，不能据观察吻合关闭合同 |
| `CK-RESET` | `FC-RESET` | 在空槽、在途、pending 及与输入/ready 同拍条件下异步拉高 `reset`，不等待时钟采样，再释放并新分配 | reset 断言瞬时、保持期和释放后的全部 `io_respInfo_i_*`、`io_txrsp_*`、`io_txdat_*`、`io_urgentRead_*`；特别记录 `io_txrsp_bits_chiOpcode=7'h04` | 内部槽/仲裁寄存器不直接导出；在途取消、重放、复位期间下游可见性和无效载荷为 open |

```yaml
kind: design
dut: response_unit
behavior_groups:
- id: FG-ALLOC
  behavior: 16 槽的最低空闲槽选择、s4/s6 装载、六位完成条件释放与释放拍不可重用
  source: inputs/rtl/ResponseUnit.sv#L1264-L1476,L3460-L3606
  responsibility: 本层 ResponseUnit 负责槽位选择、装载初值和 will_free 清除；MainPipe 负责不超配与合法任务字段，系统负责满槽/丢弃后的超时重放
  requirements:
  - FC-ALLOC-SELECT
  - FC-ALLOC-S4
  - FC-ALLOC-S6
  - FC-ALLOC-FREE
- id: FG-COLLECT
  behavior: 按 valid 槽的 reqID==txnID 归并 sn/rn/bypass 数据拍、snoop 向量、完成与确认状态及错误响应
  source: inputs/rtl/ResponseUnit.sv#L1525-L2758,L3460-L5814
  responsibility: 本层 ResponseUnit 负责输入匹配、同拍优先级和槽状态更新；上游负责合法编码、在途 reqID 唯一性与拍序列，重复身份/迟到拍由独立合同确认
  requirements:
  - FC-SNRXDAT
  - FC-RNRXDAT
  - FC-BYPASS
  - FC-SNRXSP
  - FC-RNRXSP-SNP
  - FC-RNRXSP-COMPACK
  - FC-RN-COMBINED
  - FC-MATCH-UNIQUE
- id: FG-OUTPUT
  behavior: txrsp/txdat 的槽资格、字段映射、独立 round-robin 仲裁、ready/valid 握手、s_comp 置位及背压观察
  source: inputs/rtl/ResponseUnit.sv#L1018-L1049,L1264-L1311,L2749-L2767,L3556-L3557,L7511-L8288; inputs/rtl/FastArbiter_119.sv#L580-L925,L1316-L1320;
    inputs/rtl/FastArbiter_121.sv#L223-L568,L722-L726
  responsibility: 本层 ResponseUnit 负责输出资格/选择/载荷和握手后状态更新；下游负责 ready 与消费，等待期间载荷稳定性由独立 ready/valid 合同确认
  requirements:
  - FC-TX-RSP
  - FC-TX-DAT
  - FC-TX-ARB
  - FC-TX-BACKPRESSURE
- id: FG-URGENT
  behavior: 对 valid 且 state_s_urgentRead=0 的槽以最低槽号发起 urgentRead，并在握手后置位
  source: inputs/rtl/ResponseUnit.sv#L1083-L1144,L2300-L2302,L3558-L3562,L8466-L8473
  responsibility: 本层 ResponseUnit 负责紧急读资格、固定低槽优先选择、载荷与握手状态；协议语义、允许事务类型和时限由下游/接口合同确认
  requirements:
  - FC-URGENT
- id: FG-INFO
  behavior: 16 路组合 respInfo 状态视图、will_free 提前屏蔽以及 w_compack 的同拍组合提前暴露
  source: inputs/rtl/ResponseUnit.sv#L1050-L1065,L1264-L1311,L8290-L8465
  responsibility: 本层 ResponseUnit 负责导出寄存槽状态与规定组合项；MainPipe/respInfo 消费者负责确认采样相位、有效位与字段裁剪合同
  requirements:
  - FC-INFO-VIEW
  - FC-INFO-COMPACK
- id: FG-RESET
  behavior: 高有效异步复位清零全部槽寄存器和两个仲裁器掩码，以及复位释放后的恢复边界
  source: inputs/rtl/ResponseUnit.sv#L2768-L3458,L8285-L8288; inputs/rtl/FastArbiter_119.sv#L876-L900; inputs/rtl/FastArbiter_121.sv#L519-L543
  responsibility: 本层 ResponseUnit 负责可观察的异步清零与无效输出；在途事务取消、重放、复位期间下游可见性由系统复位合同确认
  requirements:
  - FC-RESET
requirements:
- id: FC-ALLOC-SELECT
  statement: alloc_s4/alloc_s6 有效时按最低空闲槽号分配：alloc_s6 先选最低空闲槽，alloc_s4 在排除 s6 已选槽后的剩余空闲槽中选最低槽；两路同拍有效且空闲槽不少于 2 时各占不同槽，空闲槽不足时多出的分配被静默丢弃且已有槽位不被覆盖；will_free
    当拍槽位仍为 valid，不可在当拍再分配。
  precondition: reset 已释放；alloc_s4/alloc_s6 为事件而非握手；为验证当前候选规则，上游需保证任务字段和配额合法，满槽与同拍配额行为本身仍待合同确认。
  observation: 下一拍 respInfo_i_valid 与槽位 set/tag/opcode/reqID；被丢弃分配不得改变槽位；随后 txrsp/txdat/urgentRead 按新槽内容驱动。
  timing: 基于拍前 buffer_valid 组合选槽，clock 上升沿写入；DUT 无 ready/ack 回执。
  source: inputs/rtl/ResponseUnit.sv#L1264-L1476,L3460-L3462
  basis: inferred
  next_action: 取得 MainPipe 到 ResponseUnit 的分配合同，确认满槽和同拍双分配是否合法、是否需要回执或背压，以及丢弃责任方。
- id: FC-ALLOC-S4
  statement: alloc_s4 命中槽位时装载全部任务字段、task_snpVec_0、is_miss 及输入 state_w_datRsp/state_w_snpRsp/state_w_compack/state_w_comp，并强制
    state_s_comp=0、state_s_urgentRead=1、beatValids=00；s4 不携带两拍数据，data_data_0/1 保持该槽旧值而不清零。
  precondition: 被选中槽位在上升沿前为 invalid；为验证候选规则，上游提供合法 opcode 与状态初值组合。
  observation: 下一拍 respInfo 的字段、w_snpRsp、w_compdata、w_compack、is_miss，以及后续 txrsp/txdat/urgentRead 输出与两拍数据；未收到数据写时两拍保持旧值。
  timing: clock 上升沿装载；任务和状态字段在下一拍可见，s4 本身不改变数据寄存器。
  source: inputs/rtl/ResponseUnit.sv#L3460-L3606
  basis: inferred
  next_action: 确认 s4 分配合同对 state_w_* 初值、task_snpVec_0 和旧数据保留的要求；确认旧拍是否被协议允许。
- id: FC-ALLOC-S6
  statement: alloc_s6 命中槽位时装载全部任务字段、task_snpVec_0、state_w_snpRsp 与两拍 data_data_0/1，并强制 state_w_datRsp=1、state_w_comp=1、beatValids=11、state_s_urgentRead=1、state_s_comp=0、state_w_compack=0、is_miss=0；这些强制值不依赖槽位旧值，也不能由
    s6 输入配置。
  precondition: 被选中槽位在上升沿前为 invalid；s6 输入不提供 state_w_datRsp、state_w_compack、state_w_comp 或 is_miss。
  observation: 下一拍 respInfo 的 w_compdata=1、w_compack=0、is_miss=0 与任务字段；txrsp/txdat 的申请资格和两拍数据。
  timing: clock 上升沿装载；强制状态位与任务/数据同拍写入，下一拍可见。
  source: inputs/rtl/ResponseUnit.sv#L3496-L3606
  basis: inferred
  next_action: 确认 s6 事务类型、miss 语义、compack 前置状态以及两拍数据有效性，检查强制初值是否满足独立协议。
- id: FC-ALLOC-FREE
  statement: 槽位 valid=1 且 state_w_datRsp、state_w_snpRsp、state_w_compack、state_w_comp、state_s_comp、state_s_urgentRead 六位全为
    1 时成立 will_free；该拍 respInfo_i_valid 组合屏蔽为 0，下一拍 valid 清 0，且释放当拍不可被重新分配；从下一拍 valid=0 起该槽不再参与输出或输入更新。
  precondition: 六项状态位由分配初值、输入更新与输出握手按候选要求演化；需要先验证各路径如何达到六位全 1。
  observation: respInfo_i_valid 在 will_free 拍提前下降；下一拍起 txrsp/txdat/urgentRead 不再包含该槽；随后同槽可再次分配。
  timing: will_free 为组合条件；上升沿清 valid；释放拍选槽仍看到拍前 valid=1，输入更新向量也不因 will_free 提前关闭。
  source: inputs/rtl/ResponseUnit.sv#L1050-L1065,L1264-L1311,L3460-L3462,L8290
  basis: inferred
  next_action: 确认六位组合是否与独立完成/释放合同一一对应，尤其 w_compack 与 s_urgentRead 是否确为释放前置条件。
- id: FC-SNRXDAT
  statement: snRxdat_valid=1、opcode=0x4 且与 valid 槽 reqID==txnID 匹配时（多槽匹配取最低槽号），按 dataID[1] 选拍写数据并置对应 beatValid；state_w_datRsp
    被重新赋值为更新前 beatValids_0+beatValids_1==1，而不是与旧值相或；匹配不检查 w_snpRsp 或 replSnp。
  precondition: txnID 命中唯一在途槽；合法拍序列通常不含重复拍，但重复/乱序合同的当前状态为 open，不能把其副作用当合法功能。
  observation: respInfo w_compdata、后续 txdat 两拍数据与槽释放时刻；不匹配或 opcode 不符时无槽变化。
  timing: 有效输入在 clock 上升沿写入寄存器，下一拍从 respInfo/输出可见。
  source: inputs/rtl/ResponseUnit.sv#L1525-L1581,L1603-L1638,L1655-L1718,L2022-L2030,L3577-L3604
  basis: inferred
  next_action: 取得 snRxdat 合法拍序列与重复/乱序合同，确认为什么 w_datRsp 依据更新前拍数和重算。
- id: FC-RNRXDAT
  statement: rnRxdat_valid=1、opcode=0x1 且与 valid 槽 reqID==txnID 且 task_replSnp=0 匹配时：按 dataID[1] 写对应拍并置 beatValid；snpVec_0<=old
    & (|srcID)，state_w_snpRsp<=~new_snpVec_0，state_w_datRsp<=&newBeatValids；若 resp[2]=1，则 chiOpcode==0x7 的槽置 task_resp bit2，chiOpcode
    为 0x8/0x9 的槽清 state_w_comp，chiOpcode==0x26 不做该错误分支。
  precondition: txnID 命中唯一 valid 槽且 replSnp=0；错误与非错误响应的 opcode 合法性尚待 CHI/RN 合同确认。
  observation: 后续 txdat 数据、respInfo w_snpRsp/w_compdata、txrsp resp 与就绪时机；replSnp=1 和错 opcode 应无副作用。
  timing: 输入有效拍在 clock 上升沿写入数据和状态，下一拍可见。
  source: inputs/rtl/ResponseUnit.sv#L1814-L1877,L1942-L2021,L2151-L2171,L3549-L3604
  basis: inferred
  next_action: 取得 CHI/RN 响应与错误编码合同，确认 replSnp 过滤、snpVec 归约、resp bit2 置位及 w_comp 清除语义。
- id: FC-BYPASS
  statement: bypassData_0_valid=1、opcode=0x4 且命中 valid 槽时写 data_0、置 beatValid_0=1、置 state_w_datRsp=1，不写 data_1；bypassData_1_valid=1、opcode=0x4
    且命中槽时按 dataID[1] 写对应拍、置对应 beatValid、置 state_w_datRsp=1。数据写与状态优先级为 bypassData_1 对应拍高于 bypassData_0（仅 data_0），再高于 rnRxdat、snRxdat、alloc_s6。
  precondition: bypass 事务 identity 与 opcode 合法；单拍 bypass 是否足以令事务完成以及未写拍旧数据能否被读取仍待合同确认。
  observation: 后续 txdat 的 data_0/data_1、respInfo w_compdata、槽释放；同拍通道组合与旧数据保持。
  timing: 有效输入在 clock 上升沿写入；w_datRsp 与对应 beatValid 下一拍可见。
  source: inputs/rtl/ResponseUnit.sv#L2512-L2575,L2606-L2621,L2622-L2685,L2716-L2748,L3577-L3604
  basis: inferred
  next_action: 确认 bypass 单拍完成、另一拍旧值和同拍多通道合法性；用成对优先级样本验证独立性。
- id: FC-SNRXSP
  statement: snRxrsp_valid=1、opcode 为 0x4 或 0x5 且命中 valid 槽 reqID==txnID 时置 state_w_comp=1；若同拍 rnRxdat_valid=1 且 resp[2]=1
    命中同一 chiOpcode 为 0x8/0x9 的槽，则 state_w_comp 被清为 0，错误抑制优先于 snRxrsp 置位。
  precondition: txnID 命中唯一 valid 槽；snRxrsp 不要求 w_snpRsp 前置条件，但同拍冲突需按合法生产者条件构造。
  observation: txrsp 申请资格、respInfo 状态与槽释放；w_comp 不直接导出，需要通过 txrsp_valid 等外部行为观察。
  timing: 有效输入在 clock 上升沿更新，下一拍可见。
  source: inputs/rtl/ResponseUnit.sv#L1719-L1783,L3571-L3576
  basis: inferred
  next_action: 确认 snRxrsp opcode 0x4/0x5 的协议含义及与 rnRxdat 错误同拍时的优先级。
- id: FC-RNRXSP-SNP
  statement: rnRxrsp_valid=1、opcode=0x1 且命中 valid 槽 reqID==txnID、state_w_snpRsp=0 时：snpVec_0<=old & (|srcID)，state_w_snpRsp<=~new_snpVec_0，state_s_urgentRead<=(newSnpVec_1_0
    | beatValid_0 | beatValid_1 | state_w_datRsp)；后三项取更新前寄存器值。state_w_snpRsp=1 时该输入不匹配也不更新。
  precondition: txnID 命中唯一 valid 槽且槽的 snpVec/snp 状态一致；rnRxrsp opcode 0x1 与 srcID 的协议语义待确认。
  observation: respInfo w_snpRsp、urgentRead_valid 是否出现及消失、后续 tx 输出与释放。
  timing: 有效输入在 clock 上升沿更新，下一拍可见；urgentRead 的 valid 由下一拍组合资格产生。
  source: inputs/rtl/ResponseUnit.sv#L2172-L2235,L2266-L2302,L3529-L3562
  basis: inferred
  next_action: 确认 srcID/snpVec 编码、opcode 0x1 的语义和 urgentRead 条件；保持该规则为候选行为。
- id: FC-RNRXSP-COMPACK
  statement: rnRxrsp_valid=1、opcode=0x2 且命中 valid 槽 reqID==txnID、state_w_datRsp=1、state_s_comp=1、state_w_compack=0 时置 state_w_compack=1；多槽同时匹配只更新最低槽号。
  precondition: 槽已通过 txdat/txrsp 握手置位 s_comp，且 w_compack 尚未置位；compack 必须晚于 tx 握手以及重复 compack 的重试责任尚待合同确认。
  observation: respInfo w_compack 与槽释放时间；will_free 需要 w_compack=1；同拍组合项另见 FC-INFO-COMPACK。
  timing: 有效输入在 clock 上升沿更新，下一拍寄存值可见。
  source: inputs/rtl/ResponseUnit.sv#L2402-L2481,L3566-L3570
  basis: inferred
  next_action: 确认 compack 是否必须在 tx 握手之后、重复 compack 是否合法，以及丢失时的重试责任。
- id: FC-RN-COMBINED
  statement: 同拍 rnRxdat_valid=rnRxrsp_valid=1、双方 opcode=0x1、双方 txnID 相同且命中 valid 槽 reqID==txnID、state_w_snpRsp=0 时：snpVec_0<=old
    & (|rnRxdat.srcID) & (|rnRxrsp.srcID)，state_w_snpRsp<=~new_snpVec_2_0；state_s_urgentRead 仍按仅 rnRxrsp 得到的 newSnpVec_1_0
    与旧 beatValids/state_w_datRsp 计算；仅当 rnRxdat 自身资格（含 task_replSnp=0）满足时，数据、beatValid、w_datRsp 与错误规则同时生效。
  precondition: 两路同拍、同 txnID、双方 opcode 均 0x1 且命中有效槽；组合 snoop 分支不检查 task_replSnp，但数据路径受其门控；该组合是否合法以及组合分支是否优先于单路更新需生产者合同确认。
  observation: respInfo w_snpRsp、urgentRead_valid、后续 txdat/txrsp 与释放；分别覆盖 replSnp=0/1 以区分组合 snoop 更新与数据路径。
  timing: 组合拍在 clock 上升沿更新相应槽，下一拍可见。
  source: inputs/rtl/ResponseUnit.sv#L2303-L2401,L3529-L3562,L3549-L3604
  basis: inferred
  next_action: 确认 rnRxdat+rnRxrsp 同拍合法性、snpVec 双路归并和 urgentRead 仍按单 rnRxrsp 计算的协议含义。
- id: FC-MATCH-UNIQUE
  statement: 当前所有输入匹配均以 buffer_task_reqID==输入 txnID 且槽 valid 为键：snRxdat/snRxrsp/bypassData 不要求 w_snpRsp；rnRxdat 要求 replSnp=0；rnRxrsp
    opcode 0x1 与组合更新要求 w_snpRsp=0；rnRxrsp opcode 0x2 要求 w_datRsp&s_comp&~w_compack；多槽同时匹配时只更新最低槽号，RTL 不报告歧义也不广播。
  precondition: 当前假设上游保证在途 reqID 唯一且同一事务各通道身份一致；重复 reqID 与多通道冲突输入的合法性为 open。
  observation: 重复 reqID 时哪个槽被更新、输出身份与未命中槽是否保持；不匹配或 opcode 不符不得改变任何槽。
  timing: 输入拍组合匹配，clock 上升沿更新，下一拍可见。
  source: inputs/rtl/ResponseUnit.sv#L1525-L1581,L1719-L1783,L1814-L1877,L2172-L2235,L2303-L2481,L2512-L2758
  basis: open
  next_action: 取得上下游关于 reqID 唯一性、多槽同拍命中以及非法/重复输入处理（忽略或报错）的独立合同。
- id: FC-TX-RSP
  statement: 槽 i 向 txrsp 仲裁器申请当且仅当 valid & state_w_datRsp & state_w_snpRsp & state_w_comp & state_s_urgentRead & ~state_s_comp
    & ~isRead（isRead 为 chiOpcode 0x7 或 0x26）；输出 tgtID/srcID/txnID/dbID/resp/fwdState/pCrdType 与 chiOpcode，其中 chiOpcode 在 orig==0x1B
    或 orig==0x17 或 (orig==0x42 且 is_miss) 时为 7'h05，否则为 7'h04；不要求 state_w_compack，不输出数据拍。
  precondition: 槽状态满足候选申请条件；非读 opcode 与 is_miss 合法；chiOpcode 变换和相对 compack 的发射时序尚待下游合同确认。
  observation: txrsp_valid、完整载荷与握手拍；握手后 s_comp 置位与后续释放。
  timing: 组合申请和载荷；valid&&ready 的上升沿置 s_comp。
  source: inputs/rtl/ResponseUnit.sv#L7509-L7546,L8042-L8074,L8284-L8288
  basis: inferred
  next_action: 取得 txrsp 下游协议合同，确认 chiOpcode 映射、is_miss 作用以及不等待 compack 的时序。
- id: FC-TX-DAT
  statement: 槽 i 向 txdat 仲裁器申请当且仅当 valid & state_w_datRsp & state_w_snpRsp & state_s_urgentRead & ~state_s_comp & isRead（isRead
    为 chiOpcode 0x7 或 0x26）；输出 tgtID/srcID/txnID/homeNID/dbID/resp/fwdState 与 data_data_0/1 两拍；不要求 state_w_comp 或 state_w_compack。
  precondition: 读槽满足上述候选资格；两拍数据已按 sn/RN/bypass/s4/s6 的候选规则写入或保持。
  observation: txdat_valid、任务字段与两拍数据、握手拍；握手后 s_comp 置位与释放。
  timing: 组合申请和载荷；valid&&ready 的上升沿完成握手并置 s_comp。
  source: inputs/rtl/ResponseUnit.sv#L8076-L8102,L8271-L8289
  basis: inferred
  next_action: 取得 txdat 下游合同，确认输出字段裁剪、两拍顺序及相关状态前置条件。
- id: FC-TX-ARB
  statement: txrsp 与 txdat 各使用一个独立 FastArbiter。两仲裁器均令 out_valid=|valids；先对 (rrGrantMask & pendingMask) 的最低置位生成
    rrSelOH，若 rrSelOH 命中当前 valids 则选它，否则选当前 valids 中最低槽；仅 out_ready & out_valid 的上升沿更新 pendingMask<=valids & ~chosenOH
    和 rrGrantMask（高于 chosenOH 的位为 1、其余为 0），握手所选槽的 state_s_comp 置 1，分配清 0；两个通道可在同拍独立服务不同槽。
  precondition: 两个仲裁器共享 clock/reset 且互不共享状态；输入 valid 为各槽的候选资格，需要先由独立轮询合同确认公平性要求。
  observation: 两通道 valid、所选槽身份与载荷、连续握手顺序、s_comp 置位和释放时序。
  timing: 组合选通；握手沿更新对应仲裁器掩码与所选槽 s_comp。
  source: inputs/rtl/ResponseUnit.sv#L2749-L2767,L3556-L3557,L7511-L8283; inputs/rtl/FastArbiter_119.sv#L580-L900,L925,L1316-L1320;
    inputs/rtl/FastArbiter_121.sv#L223-L543,L568,L722-L726
  basis: inferred
  next_action: 确认下游是否要求公平性/无饥饿、两通道同拍完成是否允许，以及 pending/rr 状态演化的协议要求。
- id: FC-TX-BACKPRESSURE
  statement: ready=0 时 out_valid 仍为 |valids，但 chosenOH 是当前 valids 与历史 pendingMask/rrGrantMask 的纯组合函数；若等待期间出现新的可仲裁槽或槽状态变化，所选槽与输出载荷可在
    valid 保持期间改变，RTL 没有 locked/held 选择寄存器。
  precondition: 下游可在 valid=1 时拉低 ready；valid&&!ready 期间是否必须保持载荷尚未由独立合同确定。
  observation: valid=1&&ready=0 全窗口内的 valid、所选槽与输出载荷；等待期间加入新候选或候选状态变化的对照。
  timing: 输出组合每拍可变化；仅 ready&&valid 上升沿推进仲裁状态和 s_comp。
  source: inputs/rtl/FastArbiter_119.sv#L580-L900,L925; inputs/rtl/FastArbiter_121.sv#L223-L543,L568
  basis: open
  next_action: 取得 ready/valid 稳定性合同，判定等待期间载荷变化是缺陷还是允许；保留背压窗口波形与对照结果。
- id: FC-URGENT
  statement: urgentRead_valid 是任一槽 valid & ~state_s_urgentRead 的 OR；urgentIdx 固定选最低合格槽并输出 set/bank/tag/tgtID/srcID/txnID/pCrdType，其中输出
    txnID 取槽的 task_reqID；valid&&ready 上升沿把所选槽 state_s_urgentRead 置 1。分配后 s_urgentRead=1；rnRxrsp opcode 0x1 按 (newSnpVec_1_0
    | beatValid_0 | beatValid_1 | state_w_datRsp) 重算。valid=0 时载荷仍由当前组合索引（通常落到槽 15）驱动。
  precondition: 按当前 RTL 只对 state_s_urgentRead=0 的有效槽申请；分配后初值不触发；但 urgentRead 允许的事务类型、语义和时限要求尚未确认。
  observation: urgentRead_valid、最低槽载荷、握手后是否再次申请；valid=0 时载荷及多槽竞争顺序。
  timing: 组合 valid/选择/载荷；valid&&ready 上升沿置 state_s_urgentRead。
  source: inputs/rtl/ResponseUnit.sv#L1083-L1144,L2300-L2302,L3558-L3562,L8466-L8473
  basis: inferred
  next_action: 取得 urgentRead 协议语义、允许事务类型、固定低槽优先是否满足时限，以及 valid=0 载荷约束。
- id: FC-INFO-VIEW
  statement: 每个槽 i 的 respInfo_i_valid = buffer_i_valid & ~will_free_i；bits_set/tag/opcode/reqID 输出槽寄存器（opcode 为原始 chiOpcode），w_snpRsp/w_compdata(=state_w_datRsp)/is_miss
    输出对应寄存器；bits_w_compack = state_w_compack | (io_rnRxrsp_valid & rnRxrsp.opcode==0x2 & rnRxrsp.txnID==task_reqID)。
  precondition: 槽状态按候选要求演化；消费者需结合 valid 解读，且需明确采样的是同拍组合视图还是下一拍寄存值。
  observation: 16 路 respInfo 的 valid 与全部字段，覆盖空槽、分配后、输入更新后、will_free 拍与释放后。
  timing: 寄存状态字段随 posedge 更新，will_free 组合屏蔽 valid，w_compack 含同拍 rnRxrsp 组合项。
  source: inputs/rtl/ResponseUnit.sv#L1050-L1065,L1264-L1311,L8290-L8465
  basis: inferred
  next_action: 确认 respInfo 各字段消费者、采样相位与字段裁剪是否满足独立接口合同。
- id: FC-INFO-COMPACK
  statement: respInfo_i_bits_w_compack 的同拍组合项不检查槽 valid、w_datRsp、s_comp 或最低槽匹配，也不受其他槽优先级限制：只要同拍 rnRxrsp_valid=1、opcode=0x2
    且 txnID==该槽 task_reqID 即置 1；消费者看到的是同拍提前暴露还是下一拍寄存值尚无独立定义，而槽内寄存置位仍受 FC-RNRXSP-COMPACK 条件约束。
  precondition: 同拍存在 rnRxrsp compack 输入与 respInfo 采样；对满足和不满足内部接受条件的槽分别观察。
  observation: 同拍与下一拍 respInfo w_compack，以及槽内部状态是否最终置位；含无效槽匹配的对照。
  timing: 组合项同拍可见；内部 state_w_compack 仅在接受条件满足时于下一拍寄存。
  source: inputs/rtl/ResponseUnit.sv#L2402-L2481,L3566-L3570,L8297-L8299
  basis: open
  next_action: 向 MainPipe/respInfo 消费者确认同拍组合 w_compack 是否为合同要求，并明确采样相位；确认前不计为硬件通过依据。
- id: FC-RESET
  statement: reset=1 时异步清零全部 16 槽的 valid、任务字段、状态位、两拍数据、beatValids、is_miss，以及两个 FastArbiter 的 pendingMask/rrGrantMask；复位期间与释放后各通道
    valid 为 0，由清空寄存器驱动的载荷为 0，但 txrsp_bits_chiOpcode 仍由组合映射给出 7'h04。在途事务取消、重放与复位周期的输出协议义务未在当前 RTL 中定义。
  precondition: reset 为高有效异步复位，可在任意合法在途状态下断言；不得依赖未复位初始态。
  observation: 复位断言后与释放后各拍 respInfo/txrsp/txdat/urgentRead 的 valid 与载荷，包括 txrsp.chiOpcode 的无效值；释放后的新分配与恢复时序。
  timing: reset 断言即异步清零；释放后下一时钟沿按新输入恢复。
  source: inputs/rtl/ResponseUnit.sv#L2768-L3458,L8285-L8288; inputs/rtl/FastArbiter_119.sv#L876-L900; inputs/rtl/FastArbiter_121.sv#L519-L543
  basis: open
  next_action: 取得系统复位/取消合同，定义在途复位后的期望终态、重放要求、复位时输出可见性以及无效通道载荷约束。
checkpoints:
- id: CK-ALLOC-SELECT
  requirement: FC-ALLOC-SELECT
  stimulus: 复位释放后依次施加单路 s4、单路 s6、s4+s6 同拍、填满 16 槽后的额外分配，以及 will_free 当拍的分配事件；分配输入在 posedge 前稳定。
  observation: 在 posedge 后采样 16 路 io_respInfo_i_valid 与 set/tag/opcode/reqID；对满槽和 will_free 场景同时保存输入拍及下一拍的全部槽字段，记录是否出现新占用或被改写。
  comparison: 由输入历史在独立 16 槽占用模型中选择预期槽：s6 取最低空闲槽，s4 排除 s6 已选槽后取最低空闲槽；比较单路/双路占用、满槽无槽变化、will_free 拍仍占用及下一拍才释放。DUT 无 alloc ack，接受/丢弃只能由占用差异判定，合法满槽配额仍为
    open。
  completion: 每次分配后至少观察 posedge 后的下一拍；满槽/will_free 场景须覆盖事件拍和释放后的下一拍，逐槽结清 16 个槽且确认无额外占用变化。若预期占用缺失或已占用槽被改写判 FAIL；未取得满槽配额合同时该分支保持
    open，不能记 PASS。
- id: CK-ALLOC-S4
  requirement: FC-ALLOC-S4
  stimulus: 先让目标槽保存可区分的旧数据后再释放，并以其复用；施加 s4 时使用可区分任务字段、state_w_datRsp/state_w_snpRsp/state_w_compack/state_w_comp 初值及 is_miss。
  observation: 在写入后的 posedge 后采样目标路 io_respInfo_i_valid/bits_set/bits_tag/bits_opcode/bits_reqID/bits_w_snpRsp/bits_w_compdata/bits_w_compack/bits_is_miss；随后在有限窗口内采样
    io_txrsp_valid/bits_tgtID/bits_srcID/bits_txnID/bits_dbID/bits_chiOpcode/bits_resp/bits_fwdState/bits_pCrdType、io_txdat_valid/bits_task_*/bits_data_data_0_data/bits_data_data_1_data、
    io_urgentRead_valid/bits_set/bits_bank/bits_tag/bits_tgtID/bits_srcID/bits_txnID/bits_pCrdType 及握手；内部 s_comp/s_urgentRead/beatValids 与未导出任务字段按 P-02/P-03
    仅由外部后果间接核对。
  comparison: 与独立槽模型的 s4 写入预测比较所有可导出任务字段、is_miss 和四个输入状态位，并核对 s_comp=0、s_urgentRead=1、beatValids=00 所应产生的输出资格、握手后果与两拍旧数据；
    off/size/refillTask/bufID/retToSrc 等未导出字段不得宣称直接断言。
  completion: s4 写入后的下一拍完成 respInfo 比较；为暴露两拍数据，在固定窗口内构造合法完成状态并持续 ready 至 txdat 握手或超时，核对两拍旧值保持及所有输出最终结清。超时未握手、字段不符或未声明的槽副作用判
    FAIL；旧拍保留是否符合上层合同仍标 open。
- id: CK-ALLOC-S6
  requirement: FC-ALLOC-S6
  stimulus: 对无效槽施加 s6，提供可区分任务字段、state_w_snpRsp、task_snpVec_0 与两拍数据，并覆盖该槽此前处于不同状态的复用前态。
  observation: 在写入后的 posedge 后采样目标路 io_respInfo_i_valid/bits_set/bits_tag/bits_opcode/bits_reqID/bits_w_snpRsp/bits_w_compdata/bits_w_compack/bits_is_miss；在组合输出稳定拍及握手拍采样
    io_txrsp_valid/bits_tgtID/bits_srcID/bits_txnID/bits_dbID/bits_chiOpcode/bits_resp/bits_fwdState/bits_pCrdType、io_txdat_valid/bits_task_tgtID/bits_task_srcID/bits_task_txnID/bits_task_homeNID/bits_task_dbID/bits_task_resp/bits_task_fwdState/bits_data_data_0_data/bits_data_data_1_data，之后观察释放。
  comparison: 与独立槽模型比较所有可导出 s6 任务字段和强制状态 w_datRsp=1、w_comp=1、beatValids=11、s_urgentRead=1、s_comp=0、w_compack=0、is_miss=0 的外部后果；
    txrsp/txdat 资格和两拍载荷用于间接核对内部位，未导出任务字段按 P-03 保留观察边界。
  completion: 下一拍完成 respInfo 比较；在固定窗口内为由 s6 形成的候选持续施加合法 ready 直至对应输出握手或超时，逐字段、逐拍比较并确认 s_comp/释放状态的外部后果，窗口内不得出现额外输出。若字段/资格不符或超时判
    FAIL；强制初值与 s6 事务类型的合规性仍为 open。
- id: CK-ALLOC-FREE
  requirement: FC-ALLOC-FREE
  stimulus: 令一个有效槽的六项状态按不同顺序达到全 1（分别经 s4 初值、sn/rn 输入更新、tx 握手、urgentRead 握手和 compack），并在 will_free 组合成立拍插入新的 s4/s6 分配。
  observation: 在 will_free 成立的组合拍读取 io_respInfo_i_valid 及该路全部 io_respInfo_i_bits_*；在下一 posedge 后采样 io_respInfo_i_valid 与全部槽字段，并在后续组合拍采样
    io_txrsp_valid/bits_*、io_txdat_valid/bits_*、io_urgentRead_valid/bits_* 是否仍引用该槽；另在其后的空闲拍发起再分配，按 16 路 respInfo 的 lane 与唯一身份确认新槽号。
  comparison: 与独立槽模型比较六位全 1 时同拍 io_respInfo_i_valid=0、下一拍 valid 清 0、释放拍分配不重用该槽、释放后该槽不再参与任何输出且下一可用拍可再分配；
    内部 buffer_valid 与六项状态不导出，仅由上述外部后果核对；释放后字段实际保留值不得假定为清零。
  completion: 覆盖 will_free 拍、清除后的 posedge 和至少一个再分配拍；逐槽确认释放槽不再出现在输出且新分配结果符合最低空闲规则。若 will_free 拍被重用、清除延迟/提前、旧槽继续输出或再分配失败判 FAIL；六位释放条件的独立协议依据仍为
    open。
- id: CK-SNRXDAT
  requirement: FC-SNRXDAT
  stimulus: 对匹配的有效槽依次在 posedge 前送上 dataID[1]=0/1 的 snRxdat(opcode=7'h04)，并加入重复拍、乱序拍、txnID/opcode 不匹配和 state_w_snpRsp=0/1 的对照。
  observation: 在输入 posedge 后采样 16 路 io_respInfo_i_valid 与全部 bits_*，重点记录 io_respInfo_i_bits_w_compdata；在组合输出稳定拍及握手拍采样 io_txdat_valid、
    io_txdat_bits_data_data_0_data、io_txdat_bits_data_data_1_data 及完整任务字段；不匹配拍保存前后全部 16 路可观察字段，并在后续窗口观察释放。
  comparison: 与独立拍/槽模型比较 reqID==txnID 匹配、dataID[1] 选拍、对应 beatValid 置位及 state_w_datRsp 按更新前 beatValids_0+beatValids_1==1 重算；
    beatValids 无直接端口，只能由 io_respInfo_i_bits_w_compdata 与 txdat 两拍数据/资格间接核对；负例和错误 opcode 必须无槽变化，重复/乱序拍按当前候选后果记录但合法性保持 open。
  completion: 每次输入后的下一拍比较 respInfo，并在固定窗口内持续 ready 至可输出槽握手或超时，核对两拍载荷和释放；负例观察一个完整窗口确认无副作用。若拍选择/完成资格不符、输出超时或负例变化判 FAIL。
- id: CK-RNRXDAT
  requirement: FC-RNRXDAT
  stimulus: 对有效匹配槽在 posedge 前发送 rnRxdat(opcode=7'h01)，覆盖 dataID[1]=0/1、srcID=0/非 0、resp[2]=0/1、chiOpcode=7'h07/7'h08/7'h09/7'h26，并加入
    replSnp=1 和 txnID 不匹配负例。
  observation: 输入后的 posedge 采样 16 路 io_respInfo_i_valid/bits_*，重点记录 io_respInfo_i_bits_w_snpRsp 与 bits_w_compdata；输出稳定拍和握手拍采样
    io_txdat_valid/bits_task_tgtID/bits_task_srcID/bits_task_txnID/bits_task_homeNID/bits_task_dbID/bits_task_resp/bits_task_fwdState/bits_data_data_0_data/bits_data_data_1_data、
    io_txrsp_valid/bits_tgtID/bits_srcID/bits_txnID/bits_dbID/bits_chiOpcode/bits_resp/bits_fwdState/bits_pCrdType；随后观察握手后果与释放。snpVec_0、beatValids、state_w_comp
    无直接端口，分别由 w_snpRsp/urgentRead、w_compdata/txdat 与 txrsp 资格间接核对。
  comparison: 与独立模型比较拍选择、snpVec_0&srcID 归约的外部后果、w_snpRsp=~new、state_w_datRsp=&newBeatValids；resp[2]=1 时比较 0x07 对 task_resp bit2 的 txrsp resp
    后果、0x08/0x09 对 txrsp 资格的清除、0x26 无该错误分支，以及 replSnp=1 无副作用。
  completion: 下一拍比较 respInfo 状态；在固定窗口内施加合法 ready，比较首个 txdat/txrsp 载荷及握手后释放，负例覆盖完整观察窗口。若数据拍、错误状态后果或负例副作用不符，或应有输出在窗口内丢失判 FAIL；CHI/RN
    错误编码合法性仍为 open。
- id: CK-BYPASS
  requirement: FC-BYPASS
  stimulus: 在 posedge 前分别施加 bypassData_0、bypassData_1(dataID[1]=0/1)，并构造对应拍上的 bypassData_1 与 bypassData_0、rnRxdat、snRxdat
    及 alloc_s6 同拍命中同槽组合；目标槽预设可区分旧数据。
  observation: 写入后的 posedge 采样 16 路 io_respInfo_i_valid/bits_*，重点记录 io_respInfo_i_bits_w_compdata；输出稳定拍/握手拍采样
    io_txdat_valid/bits_task_tgtID/bits_task_srcID/bits_task_txnID/bits_task_homeNID/bits_task_dbID/bits_task_resp/bits_task_fwdState/bits_data_data_0_data/bits_data_data_1_data，
    随后观察释放。对优先级组合保存同拍所有输入和下一拍数据/状态后果。
  comparison: 与独立模型比较 bypassData_0 固定写 data_0 并置 beatValid_0/w_datRsp、bypassData_1 按 dataID[1] 写对应拍并置对应 beatValid/w_datRsp，以及对应拍优先级
    bypassData_1 > bypassData_0 > rnRxdat > snRxdat > alloc_s6；beatValids 不导出，只由 w_compdata 与 txdat 数据/资格间接核对，未写拍按模型保持旧值。
  completion: 每个写拍后的下一拍比较可观察状态；在固定窗口内使数据可输出并持续 ready 至 txdat 握手或超时，逐拍核对被写拍和未写拍。若优先级/旧值保持错误或输出超时判 FAIL；单拍完成与旧拍读取的协议合法性保持 open。
- id: CK-SNRXSP
  requirement: FC-SNRXSP
  stimulus: 对有效匹配槽在 posedge 前发送 snRxrsp(opcode=7'h04/7'h05)，并构造同拍 snRxrsp 与 rnRxdat(resp[2]=1、chiOpcode=7'h08/7'h09) 命中同槽的冲突，以及
    txnID、opcode 不匹配负例。
  observation: 输入后的 posedge 观察全部 16 路 io_respInfo_i_valid/bits_*；在后续组合拍保存 io_txrsp_valid/bits_tgtID/bits_srcID/bits_txnID/bits_dbID/bits_chiOpcode/bits_resp/bits_fwdState/bits_pCrdType
    与握手，释放后保存 io_respInfo_i_valid。state_w_comp 无直接端口，只能由 txrsp 资格间接核对。
  comparison: 与独立模型比较 snRxrsp 置 state_w_comp=1 所导致的 txrsp 资格，以及同拍 rnRxdat 错误分支对 0x08/0x09 清 w_comp 且优先于 snRxrsp 置位的外部后果；负例必须不改变全部可观察槽字段。
  completion: 输入后的下一拍记录状态后果，并在固定窗口内持续合法 ready 至 txrsp 握手或超时；对冲突场景确认错误抑制后不应在预定窗口内错误发起 txrsp。若置/清优先关系不符或输出超时判 FAIL；opcode 0x04/0x05
    语义仍为 inferred/open。
- id: CK-RNRXSP-SNP
  requirement: FC-RNRXSP-SNP
  stimulus: 对 state_w_snpRsp=0 与 1 的匹配槽发送 rnRxrsp(opcode=7'h01)，覆盖 srcID=0/非 0，并设置不同 task_snpVec_0、beatValids 和 state_w_datRsp
    前态。
  observation: 输入后的 posedge 采样 16 路 io_respInfo_i_valid/bits_*，重点记录 io_respInfo_i_bits_w_snpRsp；组合拍采样 io_urgentRead_valid 及
    io_urgentRead_bits_set/bits_bank/bits_tag/bits_tgtID/bits_srcID/bits_txnID/bits_pCrdType，观察握手后下一拍是否再次申请；随后核对 io_txrsp_*/io_txdat_* 与释放。
    snpVec_0、s_urgentRead 无直接端口，只能由 w_snpRsp、urgentRead 资格和输出后果间接核对。
  comparison: 与独立槽模型比较 snpVec_0<=old&(|srcID)、state_w_snpRsp<=~new_snpVec_0、state_s_urgentRead<=(newSnpVec_1_0 | 旧 beatValid_0
    | 旧 beatValid_1 | 旧 state_w_datRsp) 的外部后果，并核对 w_snpRsp=1 时该输入不匹配、全槽字段保持。
  completion: 输入后的下一拍比较 w_snpRsp，在固定窗口内对 urgentRead 持续 ready 至首次握手或超时并比较最低槽/载荷，握手后下一拍确认不再申请；w_snpRsp=1 负例确认无更新。超时、错误触发或重复申请判
    FAIL；srcID/opcode 语义仍为 open。
- id: CK-RNRXSP-COMPACK
  requirement: FC-RNRXSP-COMPACK
  stimulus: 对满足 valid、state_w_datRsp=1、state_s_comp=1、state_w_compack=0 的槽在 posedge 前发送 rnRxrsp(opcode=7'h02)，并对照 w_datRsp=0、s_comp=0、已
    compack、txnID 不匹配和两个有效槽同 reqID 的输入。
  observation: 在 rnRxrsp 同拍 posedge 前采样 16 路 io_respInfo_i_bits_w_compack 组合值；在下一拍采样 io_respInfo_i_bits_w_compack、bits_w_compdata、bits_w_snpRsp、io_respInfo_i_valid
    与全部槽字段，并观察 will_free 造成的 valid 屏蔽、后续输出和释放；重复 reqID 时比较两槽字段以确定实际更新槽。
  comparison: 与独立模型比较 state_w_compack 仅在完整接受条件成立时下一拍置位、释放资格随六位成立而出现，以及多槽同 reqID 只更新最低槽；同拍组合提前暴露项另由
    CK-INFO-COMPACK 处理，不得把组合值误当成已寄存值。
  completion: 覆盖 rnRxrsp 同拍、下一寄存拍和释放后的固定窗口；满足条件时必须观察到下一拍 w_compack 置位并可继续完成释放，所有负例槽字段不得改变。若无寄存置位、错误释放或负例副作用判 FAIL；compack
    相对 tx 的协议时序仍为 open。
- id: CK-RN-COMBINED
  requirement: FC-RN-COMBINED
  stimulus: 在同一 posedge 前同时发送 rnRxdat 与 rnRxrsp，覆盖双方 opcode=7'h01、相同/不同 txnID、相同/不同 srcID、resp[2] 和 replSnp 组合，并提供单路输入对照。
  observation: 输入后的 posedge 采样 16 路 io_respInfo_i_valid/bits_*，重点记录 io_respInfo_i_bits_w_snpRsp 与 bits_w_compdata；组合拍及握手拍采样
    io_urgentRead_valid/bits_*、io_txdat_valid/bits_task_*/bits_data_data_0_data/bits_data_data_1_data、io_txrsp_valid/bits_* 与握手，随后观察释放。
    snpVec_0、beatValids、s_urgentRead 无直接端口，只按 w_snpRsp、w_compdata、urgentRead 与 tx 输出的外部后果比较。
  comparison: 与独立组合输入模型比较当双方 opcode=0x01、同 txnID 且命中且 w_snpRsp=0 时的专用组合分支：snpVec_0<=old&(|dat.srcID)&(|rsp.srcID)、w_snpRsp<=~newSnpVec_2_0、s_urgentRead
    仍按单独 rnRxrsp 的 newSnpVec_1_0 与旧拍/数据状态计算；该 snoop/urgent 分支不检查 replSnp，而 rnRxdat 数据、beatValid、w_datRsp 与错误规则仅在 replSnp=0 的自身资格满足时应用；其余组合按各单路资格规则比较。
  completion: 组合拍后的下一拍比较 w_snpRsp/w_compdata/错误后果；在固定窗口内持续 ready 至 urgentRead 和 tx 输出的必要握手或超时，逐项与组合模型比较并结清槽。若专用分支结果不符、数据/错误丢失或窗口超时判
    FAIL；同拍合法性仍为 open。
- id: CK-MATCH-UNIQUE
  requirement: FC-MATCH-UNIQUE
  stimulus: 构造唯一 reqID 正常流、两个有效槽同 reqID 的对照、同拍多通道命中相同/不同槽，以及 txnID、opcode、valid、replSnp、w_snpRsp 或状态不满足的负例。
  observation: 每次输入 posedge 后保存全部 16 路 io_respInfo_i_valid/bits_set/bits_tag/bits_opcode/bits_reqID/bits_w_snpRsp/bits_w_compdata/bits_w_compack/bits_is_miss，
    并在后续组合拍/握手拍核对 io_txrsp/io_txdat/io_urgentRead 的 txnID、dbID、set、tag 等身份字段，形成实际变化槽集合。
  comparison: 与独立匹配模型比较各通道资格条件、以 valid 槽 task_reqID==txnID 为键、最低槽优先且无广播、未命中/条件不满足时全槽无副作用；重复 reqID 的协议合法性保持 open，只比较当前候选选择后果。
  completion: 每个更新拍后的下一拍逐槽确认仅预期槽变化，负例在固定窗口内确认全槽保持，同拍多通道按模型核对其目标槽和输出身份。若非最低槽/多槽被改或负例产生副作用判 FAIL；无法从唯一载荷区分槽时保留 uncertain，不以槽位猜测通过。
- id: CK-TX-RSP
  requirement: FC-TX-RSP
  stimulus: 为非读槽（chiOpcode 7'h1B、7'h17、7'h42 且 is_miss=0/1、其他非读 opcode）建立满足 valid、w_datRsp、w_snpRsp、w_comp、s_urgentRead、~s_comp
    的前态，并在组合拍拉高 io_txrsp_ready。
  observation: 握手 posedge 前采样 io_txrsp_valid、tgtID/srcID/txnID/dbID/chiOpcode/resp/fwdState/pCrdType；握手 posedge 后观察该槽的 respInfo/release
    和后续输出，确认 s_comp 外部后果。
  comparison: 与独立输出模型逐字段比较仍为合格槽的申请、字段转发和映射：orig 为 0x1B/0x17 或 orig=0x42&is_miss 时 chiOpcode=7'h05，否则 7'h04；并比较不要求 state_w_compack
    的资格规则。
  completion: 满足前态后在固定窗口内保持 ready，记录首个有效握手并逐字段比较；握手后下一拍起确认该槽不再以输出资格出现并在有限窗口内完成释放/结清，窗口结束时无额外或重复 txrsp。超时或余额外响应判 FAIL；映射语义与相对
    compack 时序保持 open。
- id: CK-TX-DAT
  requirement: FC-TX-DAT
  stimulus: 为读槽（chiOpcode 7'h07、7'h26）建立满足 valid、w_datRsp、w_snpRsp、s_urgentRead、~s_comp 且 w_comp=0/1 不同前态，准备可区分的两拍数据并在组合拍拉高
    io_txdat_ready。
  observation: 握手 posedge 前采样 io_txdat_valid、tgtID/srcID/txnID/homeNID/dbID/resp/fwdState、data_data_0_data/data_data_1_data；握手后观察
    slot 释放及后续输出，确认 s_comp 外部后果。
  comparison: 与独立输出模型比较读槽资格仅要求 valid&w_datRsp&w_snpRsp&s_urgentRead&~s_comp，不要求 w_comp 或 w_compack，并逐字段/逐拍比较两拍数据与转发字段。
  completion: 满足前态后在固定窗口内保持 ready，必须观察到首个 txdat 握手或无窗口到期判定；握手后下一拍起确认同槽不被重复服务并在有限窗口内释放/结清。字段、拍序或重复性不符及超时判 FAIL；下游字段裁剪合同保持 open。
- id: CK-TX-ARB
  requirement: FC-TX-ARB
  stimulus: 使多个具有唯一 txnID/dbID 的槽同时满足 txrsp/txdat 资格，执行连续握手、ready=0 穿插及两个通道同拍握手，覆盖低槽号、已 pending 槽与两通道不同槽。
  observation: 每拍组合稳定时保存 io_txrsp_valid/bits_tgtID/bits_srcID/bits_txnID/bits_dbID/bits_chiOpcode/bits_resp/bits_fwdState/bits_pCrdType 与
    io_txdat_valid/bits_task_tgtID/bits_task_srcID/bits_task_txnID/bits_task_homeNID/bits_task_dbID/bits_task_resp/bits_task_fwdState/bits_data_data_0_data/bits_data_data_1_data；
    用唯一任务字段识别被选槽，记录握手槽与顺序，并在每个握手 posedge 后观察该槽 io_respInfo_i_* 与释放。chosenOH/pendingMask/rrGrantMask 无端口，不能由二进制值直接断言。
  comparison: 与独立仲裁模型比较 out_valid=|valids；先取 (rrGrantMask&pendingMask) 的最低置位 rrSelOH，若该位仍在 valids 中则选它，否则选最低 valid 槽；仅握手沿更新
    pendingMask<=valids&~chosenOH、rrGrantMask 为高于 chosen 的位，并置所选槽 s_comp，两通道独立。候选身份必须由唯一输出字段可区分，否则记 uncertain。
  completion: 在固定窗口内持续合法 ready，直到所有合格槽各服务一次或超时，逐握手比较顺序、字段和 s_comp 外部后果，确认无重复/丢失。若顺序、重复性或双通道独立性不符或存在未服务槽超时判 FAIL；公平性/无饥饿合同仍为
    open。
- id: CK-TX-BACKPRESSURE
  requirement: FC-TX-BACKPRESSURE
  stimulus: 让一个槽进入 txrsp/txdat 可申请状态后在 posedge 前拉低 ready 若干拍，等待期间加入更低/更高槽号的新候选或改变候选状态，再恢复 ready。
  observation: 保存 ready=0 全窗口每拍组合稳定时的 io_txrsp_valid/bits_* 与 io_txdat_valid/bits_task_*/bits_data_*，以及恢复 ready 后的握手拍；
    窗口内不得漏采任何拍。
  comparison: 只有取得独立 ready/valid 稳定性合同后才与 expected 比较；当前按候选规则记录从完整导出载荷反推的所选槽随 valids/pending/rr 掩码的组合变化，
    不把“RTL 如此”当作合法，也不据此直接宣称缺陷。
  completion: 覆盖至少一个独立等待拍、候选变化拍、恢复 ready 后握手拍和后续结清；若提供了稳定性合同则逐拍比较并给 PASS/FAIL，未提供时保存观察并保持 open/uncertain，不能用超时或无变化证明合同要求。
- id: CK-URGENT
  requirement: FC-URGENT
  stimulus: 通过 rnRxrsp(opcode=7'h01) 使多个槽的 state_s_urgentRead 变为 0，交替拉高/拉低 io_urgentRead_ready，并覆盖 s4/s6 分配后初值及无合格槽状态。
  observation: 组合稳定时采样 io_urgentRead_valid 与 set/bank/tag/tgtID/srcID/txnID/pCrdType；握手 posedge 后采样下一拍是否再次申请及槽 release；valid=0
    时单独保存载荷但不将其断言为合同要求。
  comparison: 与独立 urgentRead 模型比较 valid=任一 valid&~s_urgentRead、最低合格槽选择、txnID=task_reqID、字段转发及握手后仅所选槽置 s_urgentRead=1；分配后初值
    1 不申请。无直接 s_urgentRead 端口，只能由 valid 时序间接核对。
  completion: 触发拍后的下一寄存器拍必须出现预期 urgentRead，持续 ready 至握手或固定窗口到期；握手后下一拍确认该槽不再申请，而后续重算为 0 时可再次服务。若最低槽/载荷不符、重复申请或应有请求超时判 FAIL；协议含义和
    valid=0 载荷保持 open。
- id: CK-INFO-VIEW
  requirement: FC-INFO-VIEW
  stimulus: 覆盖空槽、单槽、多槽、分配后、sn/rn/bypass 更新后、rnRxrsp opcode=7'h02 同拍、will_free 拍及释放后的输入历史。
  observation: 在输入 posedge 前采样同拍组合 respInfo；在每个 posedge 后及释放后的组合稳定拍逐路采样 io_respInfo_0..15_valid、set/tag/opcode/reqID/w_snpRsp/w_compdata/w_compack/is_miss。
  comparison: 与独立 respInfo 模型逐路逐字段比较 valid=buffer_valid&~will_free、opcode=原始 chiOpcode、w_compdata=state_w_datRsp、w_snpRsp/is_miss
    与槽状态对应，w_compack=寄存 state_w_compack | 同拍 rnRxrsp_valid&opcode==0x02&txnID==task_reqID；不复用 DUT 组合输出生成 expected。
  completion: 每个历史节点至少包含输入前组合拍、下一寄存拍及释放后的下一拍；给所有 16 路全字段比较并确认无额外 valid。若任一字段、提前屏蔽或组合项不符判 FAIL；消费者是否允许 will_free 提前下降仍为 open。
- id: CK-INFO-COMPACK
  requirement: FC-INFO-COMPACK
  stimulus: 在同拍 io_rnRxrsp_valid=1、opcode=7'h02、指定 txnID 期间，覆盖满足/不满足内部接受条件的有效槽、无效槽及重复 reqID 槽，并设置不同 state_w_compack 初始值。
  observation: 在该输入 posedge 前逐路采样 io_respInfo_i_bits_w_compack 组合值；在 posedge 后采样寄存值、槽释放/状态和后续输出，分别保留同拍与下一拍原件。
  comparison: 与独立组合/寄存模型比较：同拍组合项只检查 rnRxrsp valid/opcode/txnID 与每槽 task_reqID，隐藏槽状态/必要性/最低槽匹配；下一拍 state_w_compack 仅在 CK-RNRXSP-COMPACK
    的完整条件成立时置位。
  completion: 每个正反例都必须成对保存输入前组合拍、下一拍寄存值和后续一个完整观察窗口，确认组合提前暴露与内部最终置位的差异。若模型不符判 FAIL；消费者采样相位合同缺失时该检查点保持 open，不得因观察吻合而记 PASS。
- id: CK-RESET
  requirement: FC-RESET
  stimulus: 在空槽、单槽/多槽在途、不同完成阶段、两个仲裁器存在 pending 状态，以及 reset 与输入/ready 同拍等条件下断言高有效 reset，保持若干拍后释放，并在释放后发起新分配。
  observation: reset 断言后不等 clock 立即采样 16 路 io_respInfo_i_valid/bits_*、io_txrsp_valid/bits_*、io_txdat_valid/bits_task_*/bits_data_*、
    io_urgentRead_valid/bits_*；释放后继续逐拍采样并覆盖首次新分配/输出握手，特别记录 io_txrsp_bits_chiOpcode=7'h04。
  comparison: 与独立异步复位模型比较全部导出 valid=0 与清零寄存器驱动载荷为 0 的外部后果，但 io_txrsp_bits_chiOpcode 因组合映射为 7'h04；
    释放后新事务按正常规则恢复。不得把“所有载荷为 0”作为 expected。
  completion: 必须覆盖异步断言瞬时、reset 保持期、释放后的下一拍以及新分配在固定窗口内恢复；逐槽确认无旧 valid/输出且新事务正常，释放后不得出现未请求输出。若旧状态残留或恢复超时判 FAIL；在途取消、重放和复位期间下游可见性仍为
    open，不能据此关闭 FC-RESET。
```

## 功能规格分析复核记录

- **复核范围**：`functional_specification_analysis` 的 3.1 行为分组、3.2 功能点定义、3.3
  检查点设计与 3.4.2 规格复核。当前 `UTProject(action="inspect")` 的 `documents` 为空，
  因此 3.4.1 原始文档逐行映射按工作流跳过，不补造 `line-map`；本记录仅核对当前 RTL
  来源、功能分组、要求和检查点的一致性。
- **一致性核对**：6 个 FG 完整覆盖且互斥地归属 20 个 FC；20 个 FC 均关联且仅关联一个
  CK；每个 CK 都具备 `stimulus`、`observation`、`comparison`、`completion`，并与所属
  FC 的前提、行为、观察和时序表达同一承诺。已逐项对照当前 `ResponseUnit.sv`、
  `FastArbiter_119.sv`、`FastArbiter_121.sv` 的端口、读写者和行号范围，并核对
  `baseline.json` 的三份 RTL 指纹。
- **实际修正**：
  1. 将 `FC-TX-ARB` 与 `CK-TX-ARB` 的轮询选择规则改为实际 RTL 语义：先对
     `(rrGrantMask & pendingMask)` 取最低置位生成 `rrSelOH`；仅当该位仍在 `valids` 中
     才选择它，否则回退到当前最低 valid 槽；握手时 `pendingMask<=valids&~chosenOH`，
     `rrGrantMask` 为高于 chosen 的位。此前“从 mask 中取最低且仍 valid 的候选”的表述
     会错误暗示先过滤 `valids`。
  2. 明确 `FC-RN-COMBINED` 与 `CK-RN-COMBINED` 的 `replSnp` 门控：组合 snoop/urgent
     分支本身不检查 `task_replSnp`；只有 `rnRxdat` 的数据、beatValid、w_datRsp 与错误
     规则受 `task_replSnp=0` 门控，避免把两种路径混写为同一条件。
  3. 明确 `FC-ALLOC-FREE` 的 `will_free` 时序：释放拍输入更新向量仍看到拍前
     `buffer_valid=1`；下一拍 `valid` 清 0 后才不再参与输入更新和输出。补充
     `CK-ALLOC-FREE` 的端口观察与“释放后字段不假定清零”的边界。
  4. 为 `FC-ALLOC-SELECT` 补充 `will_free` 来源行范围，为 `R-S4-STALE-DATA` 补充
     s4 数据保持的实际 RTL 行号；在 3.3 检查点表与 20 个 CK 中明确区分直接导出端口
     与 `s_comp`、`s_urgentRead`、`beatValids`、`snpVec_0`、`state_w_comp`、仲裁掩码及
     未导出任务字段的间接观察边界。
- **待确认项**：20 条功能要求仍全部为 `inferred` 或 `open`，没有可引用的独立功能合同。
  满槽/同拍分配、s4/s6 强制初值、`dataID[0]`、旧拍保留、重复/迟到拍、重复 `reqID`、
  错误响应编码、`txrsp` opcode 映射、compack 时序、背压稳定性、`urgentRead` 语义、
  `respInfo` 采样相位和在途复位取消/重放均保持 open；对应关闭条件和责任方见“主要风险
  与待确认项”及验证规格。
- **阶段边界**：本复核未构建 DUT、未执行仿真、未修改 `inputs/`、`guide_doc/`、
  `response_unit_RTL/` 或 `.ucagent/`，也不把设计规格或检查点设计写成已 checked 的硬件
  结果。后续必须在当前基线上重新执行受管构建、冒烟、定向和稳定全量，并保留真实
  FAIL/ERROR/UNCERTAIN 与覆盖缺口。
