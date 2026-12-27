
# refill_unit 设计规格

## 本次 DUT、参数与版本

本规格针对 `llc/refill_unit`，顶层模块 `RefillUnit`，来自香山公开主线 `public-9b0eeb0a5` 的提交 `9b0eeb0a578200b0cff50e0f03f10d459adef1ab`、`DefaultConfig`。输入指纹与构建配方以启动输入为准：

| 文件 | 角色 | SHA-256 |
|---|---|---|
| `inputs/rtl/RefillUnit.sv` | DUT 顶层，CIRCT `firtool-1.162.0-param` 生成 | `97290d9b05e3ec2f89cdb3adeb2e1657f7b1551e4d5bc032d5c6910f431afdcc` |
| `inputs/rtl/FastArbiter_119.sv` | 16 路发起仲裁子模块，同一生成器版本 | `9aac7885a70df1e709c6c4f3a8cd99482be39b0176c9a65f31f1c0b28627283f` |

模块无参数，固定为 16 个缓冲项（索引 0–15）、每项 2 拍、每拍 256-bit 数据。主要位宽为 `set[12:0]`、`bank[1:0]`、`tag[26:0]`、`off[5:0]`、`size[2:0]`、`bufID[3:0]`、`reqID/txnID/dbID/fwdTxnID[11:0]`、`tgtID/srcID/fwdNID[10:0]`、`chiOpcode[6:0]`、`resp/fwdState[2:0]`、`pCrdType[3:0]`、`order[1:0]` 与数据 `[255:0]`。

构建配方登记为 `source_file: inputs/rtl/RefillUnit.sv`、`top: RefillUnit`、`filelist: [inputs/rtl/FastArbiter_119.sv]`（`ucagent-ut.yaml`）。工程入口为 `ut_project/workspace.json`：环境 `env/__init__.py`、测试入口 `tests`、设计规格 `docs/spec/design/refill_unit.md`、验证规格 `docs/spec/verification/refill_unit.md`。`ut_project/results/input_inventory.json` 已确认实际资料为空、RTL 为上述两个文件且指纹一致。

## 基线对应、真实变更与旧交付边界

`previous_project/` 是只读历史参考，不是本基线证据。其 `baseline.json` 记录的旧任务为 `task-46`、旧结论为 `INCOMPLETE`；旧规格记录旧提交 `5c80ed989e73627875fc0d7ff03516daee0aec84`、`firtool-1.149.0`、旧 `RefillUnit.sv` 哈希 `fc972223...` 与旧 `FastArbiter_119.sv` 哈希 `44cadebb...`。旧运行的 58 个 PASS、21 条 `UNCERTAIN`、10 个 deferred gap 与 8 个未确认静态候选只用于提醒残余范围，不构成本轮通过依据。

| 节点/行为族 | 旧规格对应 | 新 RTL 映射 | 本轮静态核实 |
|---|---|---|---|
| `FG-ALLOC` | 旧 `insertIdx/canAlloc`、字段与状态初始化 | `RefillUnit.sv#L911-L990,L2234-L4008` | 最低空闲索引、满时忽略、字段捕获、`refillTask` 与 `bufID` 规则仍可定位；需动态复验 |
| `FG-DATA` | 旧 rn/sn/bypass 捕获与释放 | `RefillUnit.sv#L991-L1323,L2294-L2339` | 三路命中、两拍完成、写成功释放与优先级规则仍可定位；需动态复验 |
| `FG-SNOOP` | 旧 snoop 更新与门控 | `RefillUnit.sv#L840-L910,L1324-L1523,L2268-L2293` | `opcode==1`、`srcID` 判零、最低索引与路径优先级仍可定位；需动态复验 |
| `FG-ISSUE` | 旧资格、仲裁与一次握手 | `RefillUnit.sv#L1524,L2318-L2319,L5570-L6134`; `FastArbiter_119.sv#L580-L925` | `io_out_ready` 仍固定 1，`io_task_ready` 仅门控 `state_s_refill`；需动态复验 |
| `FG-READ` | 旧读出、`ridReg` 与读释放 | `RefillUnit.sv#L834-L860,L1589-L1604,L2234-L2235,L4006-L4007,L6135-L6136` | 读出索引与数据选择规则仍可定位；需动态复验 |
| `FG-CANCEL` | 旧非 stash 自主取消 | `RefillUnit.sv#L1525-L1588,L2234-L2235` | 取消谓词仍可定位；边界仍缺独立合同 |
| `FG-INFO` | 旧 16 组 `refillInfo` | `RefillUnit.sv#L6137-L6200` | `valid/set/tag/reqID` 直接镜像关系仍可定位；需动态复验 |
| `FG-RESET` | 旧异步复位与仲裁掩码复位 | `RefillUnit.sv#L1605-L2232`; `FastArbiter_119.sv#L876-L880` | 异步清零结构仍可定位；取消在途事务语义仍未确认 |
| `FG-CROSS` | 旧同拍优先级与保持 | `RefillUnit.sv#L1324-L1604,L2234-L4008,L5570-L6134`; `FastArbiter_119.sv#L580-L925` | 组合顺序仍可定位；需后续逐场景动态复验 |

真实变更证据只包括：提交与配置身份改变、两个 RTL 字节哈希改变、生成器版本从 `firtool-1.149.0` 变为 `firtool-1.162.0-param`、`RefillUnit.sv` 为 6202 行且 `FastArbiter_119.sv` 为 1322 行。工作区没有旧 RTL 原件，因此不能做旧/新源码字节级 diff，也不能把行号迁移或生成器升级宣称为行为等价证明；本表只登记可核实的节点对应。所有旧失败/缺口与 `OPEN` 继续保留，任何新结论必须来自本轮新构建与新结果目录。

## 端口、时钟与复位

| 端口组 | 方向 | 位宽与字段说明 |
|---|---|---|
| `clock`, `reset` | 输入 | `clock:1`；`reset:1`，高有效异步复位 |
| `io_alloc_valid`, `io_alloc_bits_*` | 输入 | `valid:1`；`state_w_snpRsp:1`；`task_set:13`、`bank:2`、`tag:27`、`off:6`、`size:3`、`bufID:4`、`reqID:12`、`replSnp:1`、`snpVec_0:1`、`tgtID:11`、`srcID:11`、`txnID:12`、`dbID:12`、`fwdNID:11`、`fwdTxnID:12`、`chiOpcode:7`、`resp:3`、`fwdState:3`、`pCrdType:4`、`retToSrc/doNotGoToSD/expCompAck/allowRetry:1`、`order:2`、`memAttr_allocate/cacheable/device/ewa:1`、`snpAttr:1`、`isWrite:1`；无 `ready`；`task_bufID` 输入存在但未被消费 |
| `io_task_ready` | 输入 | 1；下游接收许可；只门控 `state_s_refill` 置位，不停止内部仲裁掩码更新 |
| `io_task_valid`, `io_task_bits_*` | 输出 | `valid:1`；`set:13`、`bank:2`、`tag:27`、`off:6`、`size:3`、`refillTask:1`、`bufID:4`、`reqID:12`、`replSnp:1`、`snpVec_0:1`、`tgtID:11`、`srcID:11`、`txnID:12`、`dbID:12`、`fwdNID:11`、`fwdTxnID:12`、`chiOpcode:7`、`resp:3`、`fwdState:3`、`pCrdType:4`、`retToSrc/doNotGoToSD/expCompAck/allowRetry:1`、`order:2`、`memAttr_allocate/cacheable/device/ewa:1`、`snpAttr:1`；无合格缓冲时 `valid=0` 且字段全 0 |
| `io_respData_valid/bits_*` | 输入 | `valid:1`；`txnID:12`、`opcode:7`、`resp:3`、`srcID:11`、`dataID:2`、`data_data:256`；读响应数据通道，`dataID[1]` 选拍、`dataID[0]` 忽略 |
| `io_resp_valid/bits_*` | 输入 | `valid:1`；`txnID:12`、`opcode:7`、`srcID:11`；无数据/监听响应，仅在 `opcode==1` 时进入 snoop 更新 |
| `io_snRespData_valid/bits_*` | 输入 | `valid:1`；`txnID:12`、`opcode:7`、`resp:3`、`srcID:11`、`dataID:2`、`data_data:256`；snoop/辅助数据通道，数据捕获仅作用于 `chiOpcode==0x22` 的有效缓冲 |
| `io_bypassData_0/1_*` | 输入 | 每路 `valid:1`、`txnID:12`、`data_data:256`；通道 0 有效时优先决定匹配 `txnID`，通道 0/1 分别写 beat 0/1 |
| `io_read_valid`, `io_read_bits_id` | 输入 | `valid:1`、`id:4`；无 `ready`，上升沿登记 `ridReg` 并作用于指定索引 |
| `io_data_data_0/1_data` | 输出 | 各 256-bit；按 `ridReg` 组合选择缓冲数据；无独立 valid/ready |
| `io_refillInfo_0..15_*` | 输出 | 每项 `valid:1`、`bits_set:13`、`bits_tag:27`、`bits_reqID:12`；直接镜像对应缓冲，不导出其余字段与内部状态 |

模块无参数，物理身份为 0–15 缓冲索引，事务匹配身份为分配时捕获的 12-bit `reqID` 与响应 12-bit `txnID`；数据单位为 2 个 256-bit beat。`chiOpcode==0x22` 表示 stash refill，`opcode==1` 表示 snoop 更新路径，其余编码含义因无独立协议资料仍为 `open`。

所有输入事件在上升沿采样，组合输出在沿后反映新状态。复位断言后不等待时钟即清零 16 项缓冲、数据、状态、`ridReg` 与仲裁掩码；复位保持期间抑制更新，释放后的下一上升沿起正常接受事件。以上时序由 RTL 推断，仍为 `inferred`。

## 行为模型与责任边界

以下行为均由当前 RTL 静态推断；`ut_project/results/input_inventory.json` 的 `documents` 为空，没有启动时提供的独立协议、微架构或接口合同，因此没有 `confirmed` 要求。来源只能作为待确认的实现刻画，不能反过来成为独立正确性证明。

1. **分配与初始化**：`insertIdx` 选择最低索引的空闲缓冲。`io_alloc_valid` 且有空位时，在上升沿写入该索引的任务字段，置 `valid=1`，清 `state_s_refill/state_w_datRsp/beatValids`；`task_resp` 与 `task_snpVec_0/state_w_snpRsp` 取分配输入；`task_refillTask` 首次分配后保持 1，`task_bufID` 写为实际索引。分配不清零该索引的数据寄存器。16 项全满时忽略分配，即使同拍读出清空某索引也不在同拍重分配。
2. **数据与完成**：`io_respData` 按有效缓冲 `reqID==txnID` 命中，不要求 stash；`io_snRespData` 与 bypass 还要求 `chiOpcode==0x22`。按 `dataID[1]` 或 bypass 通道写两拍；三路同拍命中同一缓冲时按 `io_respData > io_snRespData > bypass` 选择 `resp`、数据与 beat 掩码。两拍齐后 `state_w_datRsp=1`；只有 rn/sn 命中且 `isWrite==1 && resp==0` 会释放 `valid`，bypass 不释放。
3. **Snoop 位**：`opcode==1` 的响应按路径更新 `snpVec_0 <= old & (|srcID)` 并令 `state_w_snpRsp <= ~newSnpVec`。纯 `io_resp` 与同拍 `io_resp+io_respData` 路径要求目标缓冲 `!state_w_snpRsp` 且多匹配时选最低索引；数据响应 snoop 路径不显式检查 `state_w_snpRsp`。同拍 rn 非 `opcode==1` 命中会阻断 sn `opcode==1` 的 snoop 分支。上述优先级按目标缓冲逐项执行：不同 `txnID` 的纯 `io_resp` 路径与 rn/sn 路径可在同一沿分别更新不同匹配缓冲；重复 `reqID` 下 rn/sn 路径可命中多个有效缓冲（sn 限 stash），而纯 `io_resp` 与组合路径仍只选最低有效且 `!state_w_snpRsp` 的缓冲。
4. **发起与仲裁**：缓冲在 `valid && state_w_datRsp && !state_s_refill && (!replSnp || state_w_snpRsp)` 时参与仲裁。`io_task_valid` 为资格或；`io_task_ready` 仅在 `io_task_valid && io_task_ready` 的上升沿置被选缓冲 `state_s_refill`。`FastArbiter_119` 的 `io_out_ready` 固定为 1，因此存在合格缓冲时掩码每拍推进；多位合格且 `io_task_ready=0` 时任务选择可变化，不能假定反压期间输出稳定。
5. **读出与取消**：`io_read_valid` 无条件更新 `ridReg`，并对指定索引清 `valid` 与 `state_w_datRsp`；同拍响应仍写数据/响应，但读优先决定这两个位为 0。非 stash 有效缓冲满足 `!state_w_datRsp && !isWrite && state_w_snpRsp && beatValids==0` 时，`cancel` 在下一沿清 `valid`，不需要外部事件，也不清字段或数据。
6. **同拍与保持**：同索引读优先于分配/响应对 `valid/w_datRsp` 的清零；分配只选无效索引，但同拍读可压掉新分配的有效位。有效缓冲的响应、读、取消与 snoop 优先级按顺序块组合。无事件且不满足 cancel 的缓冲保持；仲裁掩码仍可能更新。

| 行为族 | 本层责任 | 上游/下游承接或未证明项 |
|---|---|---|
| `FG-ALLOC` | 16 项缓冲的最低空闲索引分配、字段捕获、状态初始化、满时忽略 | 无 ready，容量由上游保证；`task_bufID` 输入未用、`refillTask` 强制置 1、数据保持是否设计意图待确认 |
| `FG-DATA` | 两拍数据、`resp`、完成位、写成功释放与三源优先级 | `reqID==txnID`、stash 编码、重复 `reqID`、bypass 双通道语义缺独立合同 |
| `FG-SNOOP` | `opcode==1` 更新、`srcID` 判零与 `w_snpRsp` 门控 | CHI snoop、`srcID`、`replSnp` 与 `w_snpRsp` 极性待确认 |
| `FG-ISSUE` | 资格判定、16 路仲裁、握手后只发起一次 | 是否要求严格公平、ready=0 时选择变化是否允许缺合同 |
| `FG-READ` | `ridReg` 选择、读释放、数据保持与无 valid 空闲输出 | 读后即释放与无读完成指示的消费者时序待确认 |
| `FG-CANCEL` | 非 stash 读缓冲在无数据且 snoop 完成时自主取消 | 取消边界依赖上游 snoop/读合同 |
| `FG-INFO` | 持续镜像 `valid/set/tag/reqID` 并在释放后保持 | 消费者如何使用该镜像待确认 |
| `FG-RESET` | 异步清零全部缓冲、数据、`ridReg` 与仲裁掩码 | 在途事务是否由复位取消及释放首拍约定未确认 |
| `FG-CROSS` | 同拍优先级、读/分配/响应竞争与无事件保持 | 上游并发前提和下游反压约定未确认 |

## 合法输入域与主要风险

合法输入域目前只能从 RTL 推断，需独立合同确认：在途 `reqID` 应唯一；重复 `reqID` 会把数据响应广播到全部匹配有效缓冲，而纯 `io_resp` 只更新最低索引。`chiOpcode==0x22` 被当作 stash refill，其余编码只按非 stash 处理；`opcode==1` 被当作 snoop 相关。bypass 双通道同时有效且 `txnID` 不同时只按通道 0 匹配，却把通道 1 数据写 beat 1，上游应避免该情况。`io_alloc_valid` 满时无错误指示；`io_read_valid` 可指向任意索引且无 ready；`io_task_ready=0` 不冻结仲裁输出；分配可提供不一致的 `snpVec_0/state_w_snpRsp` 初值。

主要风险包括：`task_refillTask` 分配后保持 1 且外部无对应输入；alloc `task_bufID` 被忽略；读即释放且无读出 valid/ready；`state_w_datRsp/state_w_snpRsp` 命名与极性由实现决定；bypass 双通道 `txnID` 选择；同拍多源优先级；仲裁不是严格下一索引轮转且 ready=0 时选择可变；重复 `reqID` 的广播；以及缺少独立 CHI/openLLC oracle。任何未确认项保持 `inferred/open`，不得因测试通过而升级为 `confirmed`。

## 观察精度与残余范围

| 观察 ID | 字段/状态 | 新 RTL 位置 | 实际观察端口 | 限制与关闭条件 |
|---|---|---|---|---|
| `OBS-ALLOC` | `insertIdx/canAlloc`、字段与初始化 | `RefillUnit.sv#L911-L990,L2234-L4008` | `io_refillInfo_i_valid/set/tag/reqID`、`io_task_bits_*` | 分配初值 `task_resp` 在首次响应前不可发起且无端口，保持未证明 |
| `OBS-DATA` | 两拍数据、`resp`、`beatValids/w_datRsp` | `RefillUnit.sv#L991-L1323,L2294-L2339` | `io_data_data_0/1`、`io_task_bits_resp`、`io_task_valid`、`io_refillInfo` | 数据需经 `io_read` 后观察且无 per-beat valid；写成功释放后的 `task_resp` 无端口 |
| `OBS-SNOOP` | `snpVec_0/w_snpRsp` | `RefillUnit.sv#L840-L910,L1324-L1523,L2268-L2293` | `io_task_bits_snpVec_0`；`replSnp=1` 时由 `io_task_valid` 间接反映 `w_snpRsp` | `w_snpRsp` 无直接输出，`replSnp=0` 时不可观察 |
| `OBS-ISSUE` | `state_s_refill`、仲裁掩码 | `RefillUnit.sv#L1524,L2318-L2319,L5570-L6134`; `FastArbiter_119.sv#L580-L925` | `io_task_valid/bits_*` 逐拍 | 只能经再次发起资格与选择序列间接观察；需仲裁合同关闭公平性 gap |
| `OBS-READ` | `ridReg`、读后 `valid/w_datRsp` | `RefillUnit.sv#L834-L860,L1589-L1604,L2234-L2235,L4006-L4007,L6135-L6136` | `io_data_data_0/1`、`io_refillInfo_i_valid` | 读后 `valid=0`，其余任务字段与内部状态非清零无观察路径 |
| `OBS-RESET` | 全部寄存器与仲裁掩码 | `RefillUnit.sv#L1605-L2232`; `FastArbiter_119.sv#L876-L880` | 全部输出端口 | 复位输出可观察；在途事务取消与释放首拍协议仍缺独立合同 |

保持未证明的范围包括：CHI opcode 与 `chiOpcode` 编码、snoop/`srcID`/`replSnp` 语义、reqID 唯一性、复位取消边界、下游 `io_task_ready` 与 `io_read` 消费时序、内部状态直接观察、alloc `task_resp` 初值、写成功释放或同拍读释放后的 `task_resp`、valid=0 后其余任务字段。上述范围由协议/消费者层承接或继续阻塞，不以残余登记代替验证。

## 独立参考模型与来源边界

后续实现应复用并复核 `ut_project/model.py`、`model_variants.py` 及其自检；模型必须不读取 DUT 输出、不导入 DUT 代码，并与本设计合同逐条对应。模型只实现本规格的 `inferred` 规则，因此是独立可执行实现，不是独立硬件正确性证明；任何 RTL 差异先回到本设计合同，禁止从 DUT 输出反写期望。

## 后续实现复用与验证门禁

以下内容是操作员对旧交付的补充约束，属于后续实现与复验门禁，不把尚未执行的行为写成已验证事实：

- **复用边界**：保留 `previous_project` 作为只读历史参考，并复用工作区中已有的验证规格、环境事务 API、独立模型、`model_variants.py`、`coverage_monitor.py`、覆盖定义及全部既有测试节点。先按新 RTL 核实差异，再只调整或补测受影响项，不从零重写，不删除原有 nodeid、反例、真实 FAIL 或 `OPEN`。
- **旧接口适配**：旧源码引用的 `ut_check` 与 `toffee_ut_sim_args` 不是 2.3.5 内置接口。实现阶段必须适配到本任务实际启用的受管测试与构建接口，同时保留原 matrix ID、比较语义、原生参数和 seed；禁止用空实现、恒通过桩或弱化断言替代缺失接口。
- **严格 Scoreboard 比较**：矩阵比较使用合法且非空的 cell 标识，并只在 pytest `call` 阶段登记；`Scoreboard(cell).check(expected=expected, actual=actual)` 必须严格比较完整预期与实际，首次失配保留并重抛 `FAIL`，不得捕获后降级为 PASS/UNCERTAIN，也不得跳过矩阵结果记录。
- **原生参数与种子**：真实 DUT 的原构造参数列表（含 `+verilator+seed+{seed}`，本轮配置声明值见 `ucagent-ut.yaml`）必须保持原顺序和值传给 Verilator；API 适配不得删去 seed 或其他参数，运行证据须区分配置声明 seed 与原生实际生效 seed。
- **teardown 与隔离**：保留每例独立 DUT、独立参考模型及清理顺序；`RefillEnv.close()` 先释放组件、`Execution` 与时钟 backend，再由 native fixture 调用 DUT `Finish()`，模型在 teardown 复位。任何适配不得留下未关闭实例或跨 node 状态。
- **模型与覆盖辅助件**：保留冻结错误规则的 `model_variants.py` 及区分性自检，模型自检不计 DUT 功能覆盖；保留 `coverage_monitor.py` 作为真实事务路径的唯一正式功能采样入口，并在 selftest/envcheck/modelcheck/mockcheck 节点禁用正式采样，禁止用 DUT 自身输出反证需求或用自检制造硬件通过。
- **新基线证据**：本阶段只维护设计要求。后续必须在 9b0eeb0a5 的新构建和新结果目录中执行受管冒烟、定向及稳定全量；旧任务收据、旧包和旧结论仅作映射参考，不能判新基线通过。

## 覆盖目标与退出约定

目标是通过本轮真实 RTL 复验达到硬件通过；若外部独立合同仍缺失或出现真实 RTL 失败，则允许提交如实披露未完成范围的报告，但报告不得称为硬件通过。

- **原始覆盖硬底线**：最终原始行覆盖率必须严格大于 60%。这是最低交付门槛，不是通过阈值。
- **策略门槛不放宽**：`COVERAGE-POLICY.json` 的原生阈值为行 ≥99%、分支 ≥99%、翻转 ≥90%；每个正权重功能覆盖组、覆盖点和交叉保持默认 100% 目标。禁止删分箱、缩交叉、扩大豁免、修改目标或以 DUT 自证。
- **必验行为**：验证规格中的全部 `active` 场景必须在本轮新构建的真实 DUT 上执行并比较；`planned` 矩阵项须有独立输入历史/oracle、实际观察和完成义务。未执行的计划不得写 PASS。
- **真实结果披露**：保留本轮真实 `FAIL/ERROR/XFAIL/XPASS/SKIP/UNCERTAIN` 与未确认项；真实 RTL 失败保留证据并在 `docs/bugs/open` 归因，不删除反例、不把设施错误记为 DUT PASS。
- **硬件通过条件**：所有 active 场景和必验功能目标完成；原始行/分支/翻转达到策略阈值且原始行严格大于 60%；功能目标 100% 或存在经审核的独立依据；无未解决设施错误、未偿还事务义务或阻塞性 OPEN；新构建、新结果目录与同轮证据闭环。
- **报告交付条件**：逐项列出已测/通过/失败/未测用例、精确 nodeid、覆盖 selector 与缺口依据、残余责任和关闭条件。`INCOMPLETE`、`UNCERTAIN`、`OPEN` 或 `FAIL` 不会被文字汇总改成 PASS。

退出判定顺序固定为：文档/规格完成，随后执行完成，最后功能与覆盖通过。前两项完成不代表第三项通过。

```yaml
kind: design
dut: refill_unit
behavior_groups:
- id: FG-ALLOC
  behavior: 空闲缓冲按最低索引分配并捕获任务字段；分配清 state_s_refill/state_w_datRsp/beatValids 但不清数据寄存器；16 项全满时忽略分配；task_refillTask 首次分配后保持 1、task_bufID 覆盖为缓冲索引
  source: inputs/rtl/RefillUnit.sv#L911-L990,L2234-L4008
  responsibility: 本层 RefillUnit 的 16 项缓冲分配、字段捕获与状态初始化；上游容量、reqID 唯一性与合法编码未证明
  requirements: [FC-ALLOC-PLACE, FC-ALLOC-FIELDS, FC-ALLOC-OVERRIDE]
- id: FG-DATA
  behavior: 从 io_respData / io_snRespData / io_bypassData 按 reqID 匹配收集两拍 256-bit 数据与响应，同拍按 rn>sn>bypass 选择；双拍齐后置数据完成；只有 rn/sn 写成功响应释放缓冲，bypass 不释放
  source: inputs/rtl/RefillUnit.sv#L991-L1323,L2294-L2339
  responsibility: 本层数据捕获、完成位与写成功释放；reqID 唯一性、stash 编码与 bypass 双通道语义未证明
  requirements: [FC-DATA-RN, FC-DATA-SN, FC-DATA-BYPASS, FC-DATA-MISS, FC-DATA-WRITE-FREE, FC-DATA-PRIO]
- id: FG-SNOOP
  behavior: opcode==1 的响应更新 snpVec 与 w_snpRsp；纯 io_resp 与组合 io_resp+io_respData 路径受 ~w_snpRsp 门控并选最低匹配索引，数据响应路径未显式受 w_snpRsp 门控
  source: inputs/rtl/RefillUnit.sv#L840-L910,L1324-L1523,L2268-L2293
  responsibility: 本层 snoop 位跟踪；opcode==1、srcID 判零与 w_snpRsp 极性的协议含义未证明
  requirements: [FC-SNOOP-UPD, FC-SNOOP-GATE]
- id: FG-ISSUE
  behavior: 数据就绪且 replSnp 时 snoop 就绪且未发起的缓冲参与 FastArbiter 仲裁；握手后置 s_refill 不再重复发起；仲裁掩码因 io_out_ready=1 每拍推进，与 io_task_ready 无关
  source: inputs/rtl/RefillUnit.sv#L1524,L2318-L2319,L5570-L6134; inputs/rtl/FastArbiter_119.sv#L580-L925
  responsibility: 本层发起资格与仲裁；下游反压及公平性合同未证明
  requirements: [FC-ISSUE-ELIG, FC-ISSUE-ARB, FC-ISSUE-ONCE]
- id: FG-READ
  behavior: io_read_valid 无条件登记 ridReg，清目标缓冲 valid/state_w_datRsp，io_data_data_0/1 组合输出 ridReg 所选缓冲的数据寄存器；数据与字段不被读清零
  source: inputs/rtl/RefillUnit.sv#L834-L860,L1589-L1604,L2234-L2235,L4006-L4007,L6135-L6136
  responsibility: 本层读出与读后释放；无读响应 valid/ready，消费者时序未证明
  requirements: [FC-READ-SELECT, FC-READ-IDLE]
- id: FG-CANCEL
  behavior: 非 stash 读任务在数据未到且 snoop 完成、无拍有效时由 cancel 条件自主取消并仅清 valid
  source: inputs/rtl/RefillUnit.sv#L1525-L1588,L2234-L2235
  responsibility: 本层取消条件；取消边界依赖上游 snoop/读语义且未证明
  requirements: [FC-CANCEL-COND]
- id: FG-INFO
  behavior: io_refillInfo_0..15 持续镜像各缓冲 valid/set/tag/reqID；释放后字段保持到最后一次分配或复位
  source: inputs/rtl/RefillUnit.sv#L6137-L6200
  responsibility: 本层只读状态导出；消费者用途未证明
  requirements: [FC-INFO-FIELDS]
- id: FG-RESET
  behavior: 高有效异步复位立即清零全部缓冲、数据、状态、ridReg 与仲裁掩码，输出回到全零/空闲
  source: inputs/rtl/RefillUnit.sv#L1605-L2232; inputs/rtl/FastArbiter_119.sv#L876-L880
  responsibility: 本层复位；复位与上游在途事务的取消边界未证明
  requirements: [FC-RESET-STATE]
- id: FG-CROSS
  behavior: 同拍多事件优先级、读对 valid/state_w_datRsp 的优先清零、分配只作用于无效索引但可被同拍读压掉 valid，以及无事件缓冲保持
  source: inputs/rtl/RefillUnit.sv#L1324-L1604,L2234-L4008,L5570-L6134; inputs/rtl/FastArbiter_119.sv#L580-L925
  responsibility: 本层同拍优先级与保持；上游并发前提和下游反压约定未证明
  requirements: [FC-SAME-CYCLE, FC-HOLD]
requirements:
- id: FC-ALLOC-PLACE
  statement: 当 io_alloc_valid 且上升沿前至少一个缓冲无效时，分配最低索引空闲缓冲（0→15 优先）并置其 valid=1；当 16 个缓冲在上升沿前全有效时 canAlloc=0，io_alloc_valid 被忽略，不产生新的有效缓冲或字段写入；即使同拍 io_read_valid 清目标索引，该沿也不重新分配，读自身的 valid/state_w_datRsp 清零仍按 FC-READ-SELECT 生效
  precondition: 复位后或任意合法运行周期，io_alloc_valid 可拉高，缓冲 valid 为上升沿前寄存状态；分配无 ready，上游负责避免在满时依赖分配成功
  observation: 下一拍 io_refillInfo_<idx>_valid 与该缓冲 set/tag/reqID；无同拍读的全满分配后 16 个 valid 保持 1 且字段不变，同拍读时仅 read 目标 valid=0/state_w_datRsp=0、字段不变，其余 15 项保持满态
  timing: 在 io_alloc_valid 有效的时钟上升沿采样，下一拍可见；无 ready 输出
  source: inputs/rtl/RefillUnit.sv#L911-L990,L2234-L2235
  basis: inferred
  next_action: 取得 XiangShan openLLC RefillUnit 独立规格或接口合同以确认最低索引分配与满时静默丢弃行为
- id: FC-ALLOC-FIELDS
  statement: 分配到索引 i 时捕获 io_alloc_bits_* 的 set/bank/tag/off/size/reqID/replSnp/tgtID/srcID/txnID/dbID/fwdNID/fwdTxnID/chiOpcode/fwdState/pCrdType/retToSrc/doNotGoToSD/expCompAck/allowRetry/order/memAttr_allocate/memAttr_cacheable/memAttr_device/memAttr_ewa/snpAttr/isWrite，task_resp 取 alloc resp，task_snpVec_0 与 state_w_snpRsp 取 alloc 对应输入；同时清 state_s_refill/state_w_datRsp/beatValids，数据寄存器 data_data_0/1 保持旧值而不清零
  precondition: canAlloc 且 i=insertIdx（分配前该缓冲 valid=0）；响应命中要求 valid=1，故不与同索引分配重叠；同拍 io_read_valid 可命中该索引并压掉其 valid
  observation: 下一拍 io_refillInfo_i_valid/bits_set/tag/reqID；数据就绪后采样 io_task_valid 与 io_task_bits_* 可导出字段；数据寄存器经后续 io_read 的 io_data_data_* 间接观察；state_s_refill/w_datRsp/beatValids 经发起与后续响应间接观察；alloc task_resp 初值无观察路径
  timing: 在分配沿采样，沿后生效；分配不读 io_alloc_bits_task_bufID
  source: inputs/rtl/RefillUnit.sv#L942-L990,L2234-L2339
  basis: inferred
  next_action: 用独立规格确认全部任务字段与 alloc 输入的一一对应、状态初始化、数据寄存器保持及覆盖规则
- id: FC-ALLOC-OVERRIDE
  statement: 分配到缓冲 i 时 task_refillTask 被置 1，外部无 refillTask 输入，每个缓冲首次分配后保持 1 到复位；task_bufID 写为 insertIdx=i，io_alloc_bits_task_bufID 输入未被消费；state_s_refill 清零
  precondition: 发生一次有效分配
  observation: 发起时 io_task_bits_refillTask=1、io_task_bits_bufID=i；再次分配后 refillTask 仍为 1；state_s_refill 经重新分配前后发起资格间接观察
  timing: 分配沿更新；发起时组合输出
  source: inputs/rtl/RefillUnit.sv#L2265-L2267,L2318-L2319,L5570-L6134
  basis: inferred
  next_action: 确认 refillTask 与 bufID 的预期语义，尤其 alloc 输入 bufID 未被使用、refillTask 保持 1 是否设计意图
- id: FC-DATA-RN
  statement: 当 io_respData_valid 且某有效缓冲 task_reqID==io_respData_bits_txnID 时，该缓冲捕获 task_resp=io_respData_bits_resp，按 io_respData_bits_dataID[1] 将 data 写入 beat 0/1（dataID[0] 忽略）并置对应 beatValid；旧 beat 与本次 beat 合并后两拍均有效时 state_w_datRsp=1，同索引被 io_read_valid 命中时强制为 0；捕获不依赖 opcode，opcode==1 时另行参与 snoop 更新；重复 reqID 会命中所有匹配有效缓冲
  precondition: 缓冲有效且 reqID 匹配；上游应在在途缓冲中保持 reqID 唯一；rn 为最高优先级数据源，同拍竞争由 FC-DATA-PRIO 定义
  observation: 后续 io_read 读出 io_data_data_0_data/1_data；发起时 io_task_bits_resp；io_task_valid 反映双拍完成；写成功时 io_refillInfo_i_valid 变 0
  timing: 响应有效沿采样，沿后数据/beatValid/w_datRsp/resp/valid 更新；发起为组合输出
  source: inputs/rtl/RefillUnit.sv#L1010-L1028,L1033-L1320,L2294-L2328
  basis: inferred
  next_action: 取得独立接口合同确认 txnID==reqID 匹配、opcode 与 dataID[1] 选拍、双拍完成及重复 reqID 处理
- id: FC-DATA-SN
  statement: 当 io_snRespData_valid、缓冲有效、task_reqID==io_snRespData_bits_txnID 且 task_chiOpcode==0x22（stash refill）时，捕获 task_resp=io_snRespData_bits_resp 并按 dataID[1] 写 beat、置 beatValid；两拍齐后 state_w_datRsp=1（同索引读命中时强制 0）；数据捕获不要求 opcode，opcode==1 同时参与 snoop 更新；重复 reqID 会命中所有匹配 stash 有效缓冲
  precondition: 缓冲有效、reqID 匹配、chiOpcode==0x22；同拍 rn 竞争由 FC-DATA-PRIO 的 rn 优先规则处理
  observation: io_task_bits_resp、读出的 data_data_0/1、io_task_valid 反映完成、io_refillInfo_i_valid 反映写成功释放
  timing: 响应沿采样，沿后生效
  source: inputs/rtl/RefillUnit.sv#L991-L1006,L1012-L1014,L1023-L1028,L2301-L2307,L2320-L2328
  basis: inferred
  next_action: 确认 snRespData 仅用于 chiOpcode==0x22、opcode 与数据捕获互不抑制的独立依据
- id: FC-DATA-BYPASS
  statement: 当 io_bypassData_0_valid 或 io_bypassData_1_valid 且存在有效 stash-refill 缓冲其 reqID 等于选中 bypass txnID（通道 0 有效优先，否则通道 1）时，task_resp 置 0；通道 0 有效写 data_data_0_data，通道 1 有效写 data_data_1_data；beatValids 或上 {bypassData_1_valid,bypassData_0_valid}；两拍齐后 w_datRsp=1；bypass 不释放 valid
  precondition: 缓冲有效、chiOpcode==0x22、reqID 匹配选中 bypass txnID；与同拍 rn/sn 的竞争由 FC-DATA-PRIO 处理；两路同时有效时上游应避免 txnID 不同
  observation: 发起时 io_task_bits_resp=0、io_read 读出数据、io_task_valid 反映双拍完成、io_refillInfo_i_valid 不因 bypass 释放
  timing: bypass 有效沿采样，沿后生效
  source: inputs/rtl/RefillUnit.sv#L991-L1017,L1030-L1032,L2309-L2317,L2320-L2340
  basis: inferred
  next_action: 确认 bypass 双通道映射、双通道同时有效时 txnID 选择规则及不释放 valid 的独立依据
- id: FC-DATA-MISS
  statement: 任何数据或旁路响应未匹配到有效缓冲（含 io_respData 无匹配 reqID、io_snRespData/bypass 匹配非 stash 或无效缓冲）时，所有缓冲的 valid、字段、数据与状态保持不变；未匹配或 opcode!=1 的 io_resp 也不改变缓冲
  precondition: 上升沿前不存在匹配有效缓冲，且本检查周期仅施加该未匹配响应；同拍其他事件按各自优先级规则处理
  observation: 16 个 io_refillInfo_valid/set/tag/reqID、发起资格及后续读出数据不变
  timing: 响应沿后状态保持
  source: inputs/rtl/RefillUnit.sv#L1010-L1039,L1324-L1523,L2234-L4008
  basis: inferred
  next_action: 确认未匹配响应的处理约定与是否需要错误指示
- id: FC-DATA-WRITE-FREE
  statement: 当有效缓冲收到匹配 io_respData 或 io_snRespData 命中且 isWrite==1、resp==0 时，该缓冲 valid 在下一拍清零；isWrite==0 或 resp!=0 时保持 valid=1；bypass 命中不释放；同拍 io_read_valid 命中该缓冲时读优先使 valid=0，同拍 cancel 也会清 valid
  precondition: 有效缓冲匹配 rn/sn 数据响应，或同拍读/取消覆盖
  observation: 下一拍 io_refillInfo_i_valid 变 0；响应数据仍可经后续 io_read 从该索引读出，但释放后缓冲不再进入 io_task 输出，其 resp 覆盖值无端口可查，仅释放时序可验
  timing: 响应沿采样，下一拍 valid 更新
  source: inputs/rtl/RefillUnit.sv#L1018-L1028,L2234-L2235
  basis: inferred
  next_action: 确认写成功释放、错误响应保留、bypass 不释放及读优先的组合合同
- id: FC-DATA-PRIO
  statement: 同一缓冲同拍同时命中 io_respData、io_snRespData、bypass 时，按 io_respData > io_snRespData > bypass 的优先级选择 task_resp、数据与 beatValids/w_datRsp；未命中高优先级源时依次回退；valid 释放按获胜 rn/sn 源写成功条件决定，bypass 不释放 valid；分配只发生于无效缓冲，不与同索引响应命中竞争
  precondition: 同一有效缓冲同拍多个响应源匹配
  observation: 下一拍 io_task_bits_resp、io_data_data_0/1 与 io_task_valid；数据经读出观察
  timing: 同拍响应沿采样，沿后生效
  source: inputs/rtl/RefillUnit.sv#L2294-L2340
  basis: inferred
  next_action: 确认多源同拍竞争的协议前提与优先级
- id: FC-SNOOP-UPD
  statement: 对有效缓冲，opcode==1 的 snoop 响应按以下优先级更新 task_snpVec_0 <= old & (|srcID) 并令 state_w_snpRsp <= ~newSnpVec。路径依次为：同拍 io_resp 与 io_respData 且 opcode 都为 1、txnID 相同并命中最低有效且 !w_snpRsp 缓冲时合并两个 srcID；否则 io_resp 的 opcode==1 命中最低有效且 !w_snpRsp 缓冲；否则 io_respData 命中有效缓冲且 opcode==1；否则 io_snRespData 命中 stash 有效缓冲且 opcode==1。后两条不显式检查 !w_snpRsp；rn 命中但 opcode!=1 会阻断同拍 sn 的 opcode==1 分支；不同 txnID 的纯 io_resp 与 rn/sn 路径按缓冲分别匹配，可在同一沿更新不同有效缓冲，不被彼此全局抑制
  precondition: 缓冲有效、reqID 匹配；前两条要求 state_w_snpRsp==0；数据路径在正常不变式 w_snpRsp==1 时 task_snpVec_0==0 下无效果
  observation: 发起时 io_task_bits_snpVec_0；replSnp 场景下 io_task_valid 间接反映 w_snpRsp；state_w_snpRsp 无直接输出
  timing: 响应沿采样，沿后更新
  source: inputs/rtl/RefillUnit.sv#L840-L910,L1324-L1523,L2268-L2293
  basis: inferred
  next_action: 确认 CHI snoop opcode==1、srcID 判零、snpVec/w_snpRsp 极性及三个响应通道的优先级
- id: FC-SNOOP-GATE
  statement: 纯 io_resp 及组合 io_resp+io_respData 的 snoop 更新要求目标缓冲 state_w_snpRsp==0，且多缓冲匹配时只选择最低索引有效匹配缓冲；io_respData/io_snRespData 数据路径的 opcode==1 更新不显式检查 w_snpRsp，正常不变式下无效果，若分配提供不一致初值则可能改变；数据响应 snoop 路径可作用于多个相同 reqID 的匹配缓冲，其中 io_respData 只要求有效、不限 stash，io_snRespData 还要求 chiOpcode==0x22
  precondition: state_w_snpRsp==1，或存在多个有效缓冲匹配同一 reqID
  observation: 目标缓冲 snpVec 经 io_task_bits_snpVec_0、w_snpRsp 经 replSnp 的 io_task_valid 门控；其他数据缓冲经读出观察；无直接状态输出
  timing: 响应沿采样，沿后保持或更新
  source: inputs/rtl/RefillUnit.sv#L1324-L1523,L2268-L2293
  basis: inferred
  next_action: 确认 reqID 唯一性前提、w_snpRsp 与 snpVec 不变式及多缓冲匹配策略
- id: FC-ISSUE-ELIG
  statement: 某缓冲参与发起当且仅当 valid=1、state_w_datRsp=1、state_s_refill=0 且 (!replSnp || state_w_snpRsp==1)；io_task_valid 为所有合格缓冲的或；无合格缓冲时 io_task_valid=0 且 io_task_bits_* 全 0
  precondition: 缓冲状态为当前寄存状态；replSnp 来自分配，w_snpRsp 来自分配或后续 snoop 更新
  observation: io_task_valid 与 io_task_bits_* 在时钟上升沿前组合输出；内部状态不可直接读，只能经资格与发起次数间接观察
  timing: 组合输出，随寄存状态变化；无合格缓冲时 valid=0、bits=0
  source: inputs/rtl/RefillUnit.sv#L5570-L5574,L6134; inputs/rtl/FastArbiter_119.sv#L873-L925
  basis: inferred
  next_action: 确认发起资格条件、数据就绪、replSnp 时 snoop 就绪及未发起的独立合同
- id: FC-ISSUE-ARB
  statement: 多个合格缓冲时 FastArbiter_119 选择其一并在 io_task_bits_* 输出其全部字段；存在合格输入时每个上升沿更新 pendingMask=valids&~chosenOH 与 rrGrantMask，即高于本次选中索引的位掩码；下一拍先取 rrGrantMask∩pendingMask 的最低索引，该位当前合格则选它，否则回退到所有当前合格输入的最低索引；该规则不是严格下一索引轮转，且 io_task_ready=0 不停止掩码更新
  precondition: 至少一个合格缓冲；顶层 io_out_ready 固定为 1；io_task_ready 仅门控 s_refill
  observation: io_task_valid=1 时 io_task_bits_* 与选中缓冲字段一致；连续拍 io_task_bits_bufID 可观察选择序列；无直接掩码输出
  timing: 组合选择；掩码在每个存在合格输入的上升沿更新，不论 io_task_ready
  source: inputs/rtl/RefillUnit.sv#L6100-L6134; inputs/rtl/FastArbiter_119.sv#L580-L925
  basis: inferred
  next_action: 确认是否要求特定轮转公平次序，以及 io_task_ready=0 时任务选择变化是否符合下游协议
- id: FC-ISSUE-ONCE
  statement: 在 io_task_valid & io_task_ready 的上升沿，被选中缓冲 state_s_refill 置 1，此后该缓冲不再合格直到重新分配；io_task_ready=0 时不置 s_refill，但 FastArbiter 因 io_out_ready=1 仍更新掩码并可能改变组合选中项；仅一个合格缓冲时呈现保持不变
  precondition: 存在合格缓冲；io_task_ready 可为 0 或 1
  observation: 握手后该缓冲对 io_task_valid 的贡献消失；重新分配前不再出现于 io_task_bits_bufID；ready=0 期间观察 io_task_valid 与 io_task_bits_bufID 是否变化
  timing: 握手沿更新 s_refill；ready=0 时 s_refill 保持但仲裁掩码仍按拍更新
  source: inputs/rtl/RefillUnit.sv#L1524,L2318-L2319,L6100-L6134; inputs/rtl/FastArbiter_119.sv#L580-L925
  basis: inferred
  next_action: 确认一次发起语义、下游反压时输出选择是否允许变化以及是否需要额外保持机制
- id: FC-READ-SELECT
  statement: 当 io_read_valid 且 io_read_bits_id=i 时，上升沿无条件令 ridReg=i、缓冲 i 的 valid 与 state_w_datRsp 清零，即使原缓冲无效或同拍有分配/响应；io_data_data_0/1 随后组合输出缓冲 i 的 data_data_0/1；数据寄存器、其他字段、beatValids、isWrite、s_refill、w_snpRsp 不被读清零，同拍响应仍可写该缓冲数据和 resp
  precondition: io_read_valid 可作用于任意 4-bit id（0..15），含空闲缓冲或同拍分配目标；无 ready
  observation: 下一拍 io_refillInfo_i_valid=0、set/tag/reqID 保持，沿后 io_data_data_0/1 可选择读出数据寄存器；无读响应 valid/ready 指示；读后其余任务字段与内部状态非清零无动态观察路径
  timing: 读沿采样 ridReg 与 valid/w_datRsp；沿后输出按新 ridReg 组合变化
  source: inputs/rtl/RefillUnit.sv#L834-L860,L1589-L1604,L2234-L2235,L2320-L2321,L4006-L4007,L6135-L6136
  basis: inferred
  next_action: 确认读即释放、无读完成信号及同拍读/分配/响应优先级的消费者合同
- id: FC-READ-IDLE
  statement: io_data_data_0/1 始终组合选择 ridReg 所指缓冲的当前 data_data_0/1；复位后 ridReg=0 且数据寄存器为 0；无 io_read_valid 时 ridReg 保持上次读值，但目标缓冲数据寄存器可被后续响应写入而改变输出，不保证为 0；缓冲无效时同样输出该索引残留数据
  precondition: 复位后、读后不再发生读，或读后无响应更新目标缓冲
  observation: io_data_data_0/1 端口；无伴随 valid/ready
  timing: 复位异步清零；读更新 ridReg；数据寄存器更新后组合反映
  source: inputs/rtl/RefillUnit.sv#L834-L860,L2231,L4006-L4007,L6135-L6136
  basis: inferred
  next_action: 确认空闲或无效缓冲读出值及缺少读响应有效指示的消费者约定
- id: FC-CANCEL-COND
  statement: 当上升沿前有效缓冲满足 task_chiOpcode!=0x22、state_w_datRsp==0、isWrite==0、state_w_snpRsp==1、beatValids==2'b00 时，cancel 条件成立并在下一个上升沿将其 valid 清零；cancel 自身只清 valid，不清字段、数据或状态位；同拍匹配 rn/sn 响应仍可写入 resp、数据与 beatValids，但不阻止 valid 被 cancel 清零；该条件由寄存器状态持续评估，不需要外部输入事件
  precondition: 上升沿前上述状态组合成立；同拍 io_read_valid 或匹配数据响应命中该缓冲时 valid 仍为 0
  observation: 下一拍 io_refillInfo_i_valid=0；set/tag/reqID 保持与数据残留可经 refillInfo/io_read 验证，其他任务字段与状态位在 valid=0 后无观察路径
  timing: 组合条件在时钟上升沿生效
  source: inputs/rtl/RefillUnit.sv#L1525-L1588,L2234-L2235
  basis: inferred
  next_action: 确认非 stash 读无数据取消的边界与 snoop 完成语义
- id: FC-INFO-FIELDS
  statement: 对每个 i 属于 0..15，io_refillInfo_i_valid=buffer_i_valid、_bits_set=buffer_i_task_set、_bits_tag=buffer_i_task_tag、_bits_reqID=buffer_i_task_reqID；缓冲释放后 set/tag/reqID 保持到下次分配或复位
  precondition: 任意周期
  observation: 16 组 io_refillInfo 端口
  timing: 组合镜像当前寄存状态，寄存器在上升沿更新
  source: inputs/rtl/RefillUnit.sv#L6137-L6200
  basis: inferred
  next_action: 确认 refillInfo 的用途与字段保持约定
- id: FC-RESET-STATE
  statement: reset 为高有效异步复位；断言期间立即将 16 个缓冲 valid、全部字段、数据与状态位清零、ridReg=0、FastArbiter 的 pendingMask/rrGrantMask=0，输出 io_task_valid=0、io_task_bits_*=0、io_refillInfo_*_valid/bits=0、io_data_data_*=0；复位保持期间抑制正常更新，释放后下一上升沿起按正常逻辑更新
  precondition: reset 拉高，异步，可与任意输入事件并发
  observation: 复位期间与释放后首拍的全部输出端口
  timing: 异步高有效，置位立即生效；释放后按 clock 上升沿更新
  source: inputs/rtl/RefillUnit.sv#L1605-L2232; inputs/rtl/FastArbiter_119.sv#L876-L880
  basis: inferred
  next_action: 确认复位是否需取消在途事务、复位期间输出全零及释放后的首拍约定
- id: FC-SAME-CYCLE
  statement: 同一缓冲同拍多事件时，io_read_valid 命中 i 则 valid 与 state_w_datRsp 强制 0（读优先于分配/响应），但同拍 rn/sn 命中仍捕获 resp、数据与 beatValids；分配只选无效索引、响应命中要求 valid，同索引分配与响应捕获不重叠，但 io_read_valid 可命中同拍被分配索引，使字段加载而 valid 保持 0、数据寄存器保持旧值；有效缓冲 valid 在 rn/sn 命中时由写成功条件决定并被读或取消清 0，bypass 不改变 valid；rn/sn/bypass 优先级为 rn>sn>bypass，w_datRsp 读命中为 0，否则由合并后的 beatValids 是否两拍齐决定，分配时清 0；snoop 位按 FC-SNOOP-UPD，且 rn 非 op1 分支会阻断同拍 sn op1 的 snoop 更新
  precondition: 同拍事件作用于同一缓冲索引或同拍多响应源匹配同一有效缓冲
  observation: 下一拍 io_refillInfo_i_valid/set/tag/reqID、发起输出、后续读出数据；内部状态仅间接观察
  timing: 同沿按 RTL 优先级生效
  source: inputs/rtl/RefillUnit.sv#L1324-L1604,L2234-L2339
  basis: inferred
  next_action: 确认上游是否会并发施加这些事件及期望优先级
- id: FC-HOLD
  statement: 若某拍没有分配、rn/sn/bypass 数据响应、opcode==1 snoop 响应、io_read 或 io_task_valid&io_task_ready 作用于缓冲 i，且 cancel_i 不成立，则缓冲 i 的 valid、字段、数据、beatValids、isWrite、task_resp、s_refill、w_datRsp/w_snpRsp 保持不变；cancel_i 可在无外部事件时单独清 valid；FastArbiter 掩码只要存在合格输入就每拍更新，故多缓冲合格时 io_task_bits_* 可能改变
  precondition: 无针对该缓冲的事件且不满足 cancel 条件
  observation: 连续拍 io_refillInfo、io_task/io_data 输出；仲裁输出需按合格资格与掩码行为解释
  timing: 无事件缓冲状态保持；仲裁组合输出按掩码更新
  source: inputs/rtl/RefillUnit.sv#L1525-L1604,L2234-L4008,L5570-L6134; inputs/rtl/FastArbiter_119.sv#L580-L925
  basis: inferred
  next_action: 确认无事件保持语义、cancel 自主清 valid 以及多缓冲反压时仲裁输出变化是否允许
checkpoints:
- id: CK-ALLOC-PLACE
  requirement: FC-ALLOC-PLACE
  stimulus: 复位后在空表、部分占用与 16 项全满状态依次拉高 io_alloc_valid，使用不同 set/tag/reqID 连续分配；全满后继续拉高分配，并增加全满时同拍读清一个索引的对照以确认本次不分配，随后释放一个中间索引后再次分配
  observation: 每次分配上升沿后的下一拍采样 16 组 io_refillInfo_valid 与 set/tag/reqID；全满后额外观察连续两拍，并用受控读出或发起核对既有缓冲未被覆盖
  comparison: 与独立最低空闲索引模型逐拍比较 valid 向量及导出字段；新增项必须在下一拍出现，无事件满态分配不得出现新 valid 或字段变化，满态同拍读只允许 read 目标按模型清 valid/state_w_datRsp 而不得在该沿分配或改写字段；有效沿后一拍仍缺预期变化即失败，全满后两拍稳定窗口结束才完成本检查
- id: CK-ALLOC-FIELDS
  requirement: FC-ALLOC-FIELDS
  stimulus: 分配缓冲并注入互不相同且含非零与边界值的全部 alloc 字段，覆盖 set/tag/reqID、地址与任务属性、snpVec_0/state_w_snpRsp、isWrite 及 resp；随后对照复用同一索引前的旧数据寄存器，并完成两拍响应、发起、读出与再次分配
  observation: 分配沿后下一拍采样 io_refillInfo_i_valid/set/tag/reqID；数据就绪后采样 io_task_valid 与 io_task_bits_* 全部字段；单独读出周期采样 io_data_data_0/1；通过一次中间响应、发起及再次分配观察状态初始化与数据保持
  comparison: 与独立 alloc 快照及双拍完成模型逐字段比较可导出值；state_s_refill/w_datRsp/beatValids 仅通过分配后资格、响应完成和再次发起间接核对；分配不得清零或改写数据寄存器，必须以复用前旧值仍可读出证明；alloc task_resp 初值无观察路径，仅标记未证明；完成义务覆盖一次分配、一次发起、一次读出及复用
- id: CK-ALLOC-OVERRIDE
  requirement: FC-ALLOC-OVERRIDE
  stimulus: 以与分配索引不同的 io_alloc_bits_task_bufID 分配缓冲并完成发起，释放后再次分配同一索引并再次发起；另以多次分配验证 task_refillTask 状态
  observation: 在 io_task_valid=1 的每个组合采样周期记录 io_task_bits_refillTask 与 io_task_bits_bufID，并记录握手前后是否仍可再次发起
  comparison: 与独立预期比较，refillTask 在首次分配后恒为 1、bufID 等于实际缓冲索引而非输入 bufID、分配清 s_refill 使缓冲在数据完成且未发起时可再次进入仲裁；需观察到一次原始发起、一次重新分配及再次发起，任一预期握手周期后未出现正确字段或无法再次发起即失败
- id: CK-DATA-RN
  requirement: FC-DATA-RN
  stimulus: 对 stash 与非 stash 有效缓冲按 dataID[1]=0/1 发送两拍 io_respData，覆盖 dataID[0] 变化、opcode=0/1、resp=0 与非零及 isWrite=0/1；另做同拍匹配与不匹配 txnID 对照
  observation: 在响应沿后的下一拍采样 io_refillInfo_valid 观察写成功释放；在独立对照试验中先观察 io_task_valid 与 io_task_bits_resp，再通过 io_read 读出 io_data_data_0/1，避免读清状态干扰发起观察；opcode==1 时同时核对发起输出中的 snoop 位不被数据捕获抑制
  comparison: 以独立输入响应历史和双拍完成模型比较 beat 选择、合并数据、resp、释放与发起资格；首拍后不得提前完成，第二拍后必须在期望下一拍合格，读出数据与保持 valid 时的 resp 必须逐字段匹配；写成功释放或同拍读释放时该缓冲的 task_resp 无端口可查，仅释放时序可验；完成义务覆盖两拍数据、发起资格与独立读出
- id: CK-DATA-SN
  requirement: FC-DATA-SN
  stimulus: 分配 chiOpcode=0x22 与非 stash 缓冲，向两者发送两拍 io_snRespData，覆盖 dataID[1]=0/1、dataID[0] 变化、opcode=0/1、resp 与 isWrite 组合
  observation: 下一拍采样 io_refillInfo_valid，在独立试验中采样 io_task_valid/io_task_bits_resp 并经 io_read 获取 io_data_data_0/1；比较 stash 命中与非 stash 无变化
  comparison: 与独立双拍输入模型比较仅 stash 缓冲接受两拍和 resp 的行为，以及释放与发起结果；非 stash 的 valid、字段与数据必须保持；首拍不应完成、两拍后应在下一拍合格；释放缓冲的 task_resp 无端口，未证明其覆盖值；完成义务覆盖 stash 两拍、非 stash 对照和一次读出
- id: CK-DATA-BYPASS
  requirement: FC-DATA-BYPASS
  stimulus: 分配 chiOpcode=0x22 有效缓冲，分别施加仅 bypassData_0、仅 bypassData_1、双通道同 txnID 与双通道不同 txnID，覆盖 isWrite=0/1；另对照非 stash 缓冲
  observation: 在 bypass 沿后的下一拍检查 io_refillInfo_i_valid 是否保持，并在独立试验中观察数据完成后的 io_task_valid/io_task_bits_resp 与 io_read 读出的 io_data_data_0/1
  comparison: 与独立通道/beat 映射模型比较，选中 txnID 在通道 0 有效时为通道 0 的值，通道 0 写 beat 0、通道 1 写 beat 1，命中时 task_resp 为 0 且两拍齐后合格，bypass 不得释放 valid；非 stash 与 txnID 不匹配不得改变状态；释放或读后 resp 无端口可查的字段保持未证明；完成义务覆盖单/双通道、响应与读出
- id: CK-DATA-MISS
  requirement: FC-DATA-MISS
  stimulus: 发送未匹配 txnID 的 io_respData/io_snRespData/bypass、作用于非 stash 的 snRespData/bypass、以及 opcode!=1 的纯 io_resp；保留一个已写入已知数据与字段的有效缓冲作对照
  observation: 在每次无匹配输入沿后的下一拍及随后两拍采样全部 16 组 io_refillInfo_valid/set/tag/reqID；在独立试验中通过读出确认既有数据寄存器未被改写，并检查发起资格不出现额外合格项
  comparison: 与输入前独立快照比较，未匹配或未消费响应不得改变任何缓冲的 valid、字段、数据与状态；若任一导出字段在下一拍变化、或后续两拍出现延迟写入或额外发起，即判失败；被读检查本身造成的释放须与 miss 分离，完成义务覆盖响应沿后一拍及两拍稳定窗口
- id: CK-DATA-WRITE-FREE
  requirement: FC-DATA-WRITE-FREE
  stimulus: 对 isWrite=1/resp=0、isWrite=1/resp!=0、isWrite=0 的缓冲发送匹配 io_respData 与 io_snRespData；另测 bypass 命中及同拍 io_read_valid 与 match 响应竞争
  observation: 在响应沿后的下一拍采样 io_refillInfo_i_valid；在独立试验中于释放后读取该索引以确认响应数据仍已写入；对保持 valid 的响应在数据就绪后检查 io_task_bits_resp
  comparison: 与独立释放规则比较，仅匹配 rn/sn 且 isWrite=1、resp=0 在下一拍释放，其余保持 valid，bypass 不释放，同拍读优先清 valid；释放缓冲的 resp 无端口可查，仅以释放时序与残留数据比较；必须在响应沿后一拍及后续读出周期完成
- id: CK-DATA-PRIO
  requirement: FC-DATA-PRIO
  stimulus: 对同一 stash 缓冲构造同拍 rn+sn、rn+bypass、sn+bypass、rn+sn+bypass 四类响应源组合，预置一拍数据以检查合并后的完成位，并覆盖不同 resp
  observation: 在响应沿后下一拍检查 io_refillInfo_i_valid；在保持 valid 的独立试验中检查完成后的 io_task_valid/io_task_bits_resp，并另读一试验核对 io_data_data_0/1；必要时先不读以观察发起资格
  comparison: 与独立优先级模型比较，rn 高于 sn 高于 bypass 决定 resp、数据与 beatValids/w_datRsp；高优先级命中时不得混入低优先级数据或 resp，bypass 不得单独清除 valid；若获胜源触发写成功释放，该缓冲 resp 无端口可查，仅释放时序与残留数据可验；完成义务覆盖四类组合、下一拍状态和读出数据
- id: CK-SNOOP-UPD
  requirement: FC-SNOOP-UPD
  stimulus: 用 io_alloc_bits_state_w_snpRsp=0 构造有效缓冲，分别发送 opcode==1 的 io_resp、io_respData、io_snRespData 及同 txnID 同拍的 io_resp+io_respData，覆盖 srcID 全零与至少一路非零、opcode!=1，以及 rn 非 op1 与 sn op1 同拍竞争；另以不同 txnID 同拍发送命中缓冲 A 的 io_resp(opcode=1) 与命中缓冲 B 的 io_respData(opcode=1)
  observation: 先以 opcode=0 数据响应完成 w_datRsp，再在响应沿后下一拍以 replSnp=0 观察 io_task_bits_snpVec_0，或以 replSnp=1 的另一试验观察 io_task_valid 是否合格以推断 w_snpRsp；多缓冲时另读各索引核对数据是否被错误更新
  comparison: 与独立 snoop 优先级模型比较，opcode==1 才更新，snpVec_new=old 且 srcID 非零，w_snpRsp=~snpVec_new；组合 rn+resp 同时 opcode==1 且 txnID 相同时按两路 srcID 的与结果更新，rn 非 op1 命中会阻断同拍 sn op1 的 snoop 分支，opcode!=1 的纯 io_resp 不改状态；不同 txnID 的纯 io_resp 与 rn/sn 路径可在同一沿分别更新各自匹配缓冲；因 w_snpRsp 无直接输出，仅能经 replSnp=1 的合格性间接核对；完成义务覆盖各路径及一次无直接输出确认
- id: CK-SNOOP-GATE
  requirement: FC-SNOOP-GATE
  stimulus: 构造 state_w_snpRsp=1 的缓冲并发送各类 opcode==1 响应；构造两个同 reqID 有效缓冲验证纯 io_resp 仅命中最底层索引；另以 snpVec_0=1 且 w_snpRsp=1 的不一致初值发送 opcode==1 数据响应，并对照 replSnp=0/1
  observation: 用 opcode=0 数据完成 w_datRsp 后，在响应沿后下一拍经 replSnp=0 的 io_task_bits_snpVec_0 与 replSnp=1 的 io_task_valid 合格性观察两个 snoop 位；在独立试验中读出多缓冲数据，检查非目标缓冲是否被错误修改
  comparison: 与独立门控模型比较，纯 io_resp 与同拍 rn+resp 路径要求 w_snpRsp=0 且只选最低索引；数据响应路径不显式受 w_snpRsp 门控，正常不变式下无效果，不一致初值可把 w_snpRsp 改为 0 而 snpVec 保持；数据响应可命中多个同 reqID 缓冲且 io_respData 不限 stash、io_snRespData 限 stash；完成义务覆盖门控反例、多缓冲与不一致初值
- id: CK-ISSUE-ELIG
  requirement: FC-ISSUE-ELIG
  stimulus: 通过分配初值、两拍响应与一次握手分别构造 valid、w_datRsp、s_refill、replSnp、w_snpRsp 的合格与不合格组合，包括无任何合格缓冲
  observation: 在每个时钟上升沿前采样组合输出 io_task_valid 与全部 io_task_bits_*；无合格缓冲周期确认 valid=0 且 bits 全零；有合格缓冲时记录选中字段
  comparison: 与独立资格公式比较 valid 等于所有合格缓冲的或，合格条件为 valid 且 w_datRsp 且非 s_refill 且非 replSnp 或 w_snpRsp；无合格输入一拍内必须为全零；状态构造后的下一拍仍缺期望有效输出或出现不应有的 valid 即失败，完成义务覆盖全部控制组合及无合格分支
- id: CK-ISSUE-ARB
  requirement: FC-ISSUE-ARB
  stimulus: 构造多个同时合格缓冲，复位后从 pendingMask/rrGrantMask 初始零开始，分别在 io_task_ready=1 和 0 下连续运行多拍，覆盖被选后仍有其他合格项、新合格项加入及全空后再合格
  observation: 逐拍在上升沿前采样 io_task_valid 与 io_task_bits_bufID/全部任务字段；记录每次选择序列及 ready 状态，避免以 ready 推断仲裁掩码
  comparison: 与独立 FastArbiter 模型比较，存在合格输入时无论 io_task_ready 都以 valids 和 chosenOH 更新 pendingMask 与高于选中索引的 rrGrantMask；下拍先取 rrGrantMask∩pendingMask 的最低索引，该位当前合格则选它，否则回退到当前最低合格索引，不继续尝试更高 pending 位；必须连续匹配至少两轮选择序列及所有字段
- id: CK-ISSUE-ONCE
  requirement: FC-ISSUE-ONCE
  stimulus: 单缓冲与多缓冲合格时保持 io_task_ready=1 多拍，随后拉低 ready 多拍，再拉高并重新分配已发起缓冲
  observation: 逐拍采样 io_task_valid、io_task_bits_bufID 与握手沿；统计每个缓冲被授权的次数，观察重新分配前后的再次发起资格
  comparison: 与独立握手模型比较，仅 io_task_valid 且 io_task_ready 的上升沿置 s_refill，此后该缓冲在重新分配前不得再次被选中；ready=0 不置 s_refill，单缓冲输出保持但多缓冲因仲裁掩码更新仍可换选；完成义务覆盖连续握手、反压多拍及重新分配后再次发起
- id: CK-READ-SELECT
  requirement: FC-READ-SELECT
  stimulus: 向已填充的缓冲 0..15 逐一施加 io_read_valid 并改变 io_read_bits_id，覆盖无效缓冲读、同拍分配目标读及同拍匹配响应；每个索引使用可与相邻索引区分的 256-bit 数据
  observation: 读沿后立即采样 io_data_data_0/1，下一拍采样 io_refillInfo_i_valid/set/tag/reqID；对同拍响应场景核对沿后数据；w_datRsp 仅通过后续响应与发起资格间接核对，读后其他任务字段无发起观察路径
  comparison: 与独立模型比较 ridReg 选择的数据、valid 清零及可导出的 set/tag/reqID/数据保持；读任意 4-bit 索引都必须接受，有效缓冲被读后下一拍 valid=0，数据寄存器不被读清零；bank/off/size 等其余任务字段与 beatValids/isWrite/s_refill/w_snpRsp 在 valid=0 后仅保留 RTL 推断，不作为动态比较项；同一拍响应写入的数据必须在沿后可读；完成义务覆盖 0..15 索引、无效与同拍情形及一笔后续响应
- id: CK-READ-IDLE
  requirement: FC-READ-IDLE
  stimulus: 复位后不发起任何 io_read；读某索引后不再施加新读；随后向该索引发送匹配响应；另读取一个 valid=0 的已复用索引以观察残留数据
  observation: 每个时钟周期采样 io_data_data_0/1，在复位后两拍、读数后两拍以及目标响应沿后逐拍记录，并记录最后一次 io_read_bits_id
  comparison: 与独立数据寄存器/ridReg 模型比较，复位后两拍必须为 0，后续无新读时选择保持最后读索引，但目标缓冲被响应写入后输出必须跟随更新，无效缓冲仍输出残留寄存器值；没有 valid 不能判响应丢失，必须按周期与模型比较；完成义务覆盖复位空闲、读后保持、目标响应更新和无效缓冲读出
- id: CK-CANCEL-COND
  requirement: FC-CANCEL-COND
  stimulus: 构造 chiOpcode!=0x22、isWrite=0、分配初值 state_w_snpRsp=1 且无数据响应的有效缓冲，使其 w_datRsp=0、beatValids=0 并停止施加新事件；另在满足 cancel 条件时同拍施加匹配 rn 响应及匹配但被 stash 门控的 sn 输入；对照 stash、isWrite=1、已有 beatValids 或 w_datRsp=1 的反例
  observation: 从分配沿后逐拍采样 io_refillInfo_i_valid 与 set/tag/reqID；另读出该索引确认取消后数据与字段未被清，在同拍 rn 分支读出响应写入的数据，在同拍 sn 输入分支确认非 stash 缓冲未被写入；反例在无事件窗口内保持 valid
  comparison: 与独立 cancel 条件比较，满足全部条件时 valid 应在评估后的下一个上升沿清零，cancel 自身只清 valid，字段与既有数据保持，反例不得被取消；同拍 rn 命中非 stash 缓冲时数据仍写入并可读出，匹配 sn 输入因 io_snRespData 只命中 stash 而仅作为同拍输入竞争、不写取消缓冲；state_w_datRsp=1 在 RTL 中与两拍齐重合，保留为可观察反例类别而非独立可达状态；resp 与 beatValids 的写入因 valid=0 无直接或间接观察路径，保留未证明；完成义务覆盖正例单次取消、同拍 rn 数据、同拍 sn 门控与全部反例的稳定窗口
- id: CK-INFO-FIELDS
  requirement: FC-INFO-FIELDS
  stimulus: 在分配、写成功释放、读释放与自主取消序列中持续运行，分配使用互不相同的 set/tag/reqID，并包含中间索引释放后复用
  observation: 每个时钟周期采样全部 16 组 io_refillInfo_i_valid/bits_set/bits_tag/bits_reqID，与被测缓冲的独立状态模型逐拍对齐
  comparison: 与独立参考模型比较，valid 必须等于缓冲有效状态，set/tag/reqID 在分配时更新并在释放后保持到下次分配或复位；新分配沿后下一拍必须出现新值，释放后的字段仍不得清零；无直接导出的内部字段不由本检查点冒充；完成义务覆盖完整分配、释放与复用序列的逐拍比较
- id: CK-RESET-STATE
  requirement: FC-RESET-STATE
  stimulus: 先填充多个缓冲并写入数据、推进仲裁与至少一次发起，然后在时钟边沿之间异步拉高 reset，保持若干拍并在 reset 期间尝试施加分配/响应，再释放 reset 并发起一笔新分配
  observation: reset 拉高后立即采样全部输出 io_task_valid/io_task_bits_*、16 组 io_refillInfo_*、io_data_data_0/1；复位保持期间继续采样，释放后的前两个上升沿检查新事件接受
  comparison: 与独立全零或空闲模型比较，异步断言后立即不得保留旧 valid、字段、数据、仲裁输出或发起资格，复位期间输入不得写入，释放后首拍按正常逻辑接受新分配；异步生效须在拉高后不等待时钟即可观察，完成义务覆盖断言立即、保持期间和释放后两拍
- id: CK-SAME-CYCLE
  requirement: FC-SAME-CYCLE
  stimulus: 同拍施加 io_read_valid 与 io_alloc_valid 指向同一无效索引；同拍对同一有效索引施加 io_read_valid 与 rn/sn/bypass；同拍施加 rn+sn+bypass 组合；另施加 rn opcode!=1 与 sn opcode==1 的 snoop 竞争
  observation: 并发沿后下一拍采样 io_refillInfo_valid/set/tag/reqID、io_task_valid/io_task_bits_resp/snpVec_0；在后续独立读出周期采样 io_data_data_0/1，并区分读清状态对发起观察的影响
  comparison: 与独立优先级模型比较，读优先使 valid 与 w_datRsp 清零但同拍响应仍捕获数据/resp，分配只在无效索引起作用且可被同拍读压掉 valid 而保留旧数据，rn 高于 sn 高于 bypass，snoop 按 rn+resp 组合规则及 rn 非 op1 阻断 sn op1 的分支执行；无直接端口的状态仅以后续资格和读出间接核对；完成义务覆盖各并发组合及后续读出
- id: CK-HOLD
  requirement: FC-HOLD
  stimulus: 对未受任何事件的缓冲施加至少两拍空拍；构造自主 cancel 条件并停止事件；另构造多缓冲合格且 io_task_ready=0 与仅单缓冲合格且 io_task_ready=0 的对照
  observation: 连续拍采样 io_refillInfo、io_task_valid/io_task_bits_*、io_data_data_0/1；记录仲裁选择序列与 cancel 前后的 valid
  comparison: 与独立保持/取消/仲裁模型比较，未受事件且不满足 cancel 的缓冲全部状态不得变化，满足 cancel 的缓冲在一个评估沿后只清 valid，多缓冲 ready=0 时仲裁组合输出可按掩码变化而单缓冲保持；不得把仲裁输出变化误判为缓冲状态变化；完成义务覆盖两拍无事件、一次自主取消和 ready=0 两种对照
```
