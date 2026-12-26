
# LsqWrapper 设计规格

## 1. 本次 DUT、输入盘点与版本

本次验证对象是独立验证工程 `ut_project` 中的 DUT **LsqWrapper**，顶层模块为工作区文件 `LsqWrapper/LsqWrapper.sv` 中的 `module LsqWrapper`。该文件为 CIRCT firtool-1.162.0-param 生成的带寄存器初始化的 SystemVerilog，模块本身没有 Verilog 参数；`LSQWrapper.scala` 给出对应的 Chisel 组合关系，但不参与 Verilator 编译。

本次输入盘点结果来自 `UTProject(action="inspect")` 与已生成的 `ut_project/results/input_inventory.json`（该文件由工程工具维护，本阶段只核对、不覆盖）：

- 工程：`ut_project`，testbench 键 `lsqwrapper`，工作区根为当前任务工作区。
- 工程入口：环境 `ut_project/env/__init__.py`，测试入口 `ut_project/tests`，设计规格 `ut_project/docs/spec/design/LsqWrapper.md`，验证规格 `ut_project/docs/spec/verification/LsqWrapper.md`。
- RTL 清单：`input_inventory.json` 登记 55 个 RTL 文件（53 个 `.sv` 与 `LSQWrapper.scala`、`MemBlock.scala` 两个 Scala 文件），并记录每个文件的 SHA-256。`LsqWrapper/filelist.f` 列出 53 个 `.sv`，与清单中的 53 个 SV 文件一一对应，无缺失、无额外项。
- 当前 DUT 主文件哈希：`LsqWrapper/LsqWrapper.sv` = `0b757c03579231237a9527324dfecfaf997ac3424adf9e1b117d5889447786ae`（以 `input_inventory.json` / `inspect` 实际返回为准）。
- 资料登记：本次 `document_mode = derive`，运行配置 `ut_documents = null`，`inspect` 返回的 `documents` 为空对象 `{}`，`input_inventory.json` 中 `document_paths = null`、`rtl_paths = null`。未登记任何启动时提供的独立规格文档。
- 构建输入：运行配置 `ut_simulator = verilator`，`ut_native_build_recipe = null`，`ut_dut_package = null`；`inspect` 未报告缺少构建输入，`ut_project/results/input_inventory.json` 中也没有 `outside_review_count` 字段（即未报告审阅范围外构建依赖）。当前没有可复用的原生包，后续构建阶段需按现有配方或显式参数使用真实 53 个 SV 文件和顶层 `LsqWrapper` 构建；若真实构建暴露缺失的 include 或源文件，应反馈操作者补齐后重新盘点，不得臆造。

### 1.1 本轮 RTL 结构基线核对

直接对照本轮 `input_inventory.json` 登记的 53 个 `.sv`（`filelist.f` 全部命中）与实际生成文件，得到以下可追溯到行列的实现事实，均作为 `inferred` 依据而不是独立规格：

- 顶层 `LsqWrapper.sv` 模块头为第 46-1118 行，共 1071 个端口：611 输入、460 输出（含 `clock`/`reset`）；位宽分布覆盖 1..128 bit（例如 `robIdx_value[7:0]`、`lqIdx_value[6:0]`、`sqIdx_value[5:0]`、`paddr[47:0]`、`vaddr[49:0]`、`fullva/gpaddr[63:0]`、`data[127:0]` 与 uncache `data[63:0]`、uncache `cmd[4:0]`、`id[6:0]`、`mid[6:0]`、`sid[3:0]`、`id[3:0]`、`perf_*_value[5:0]`）。
- 顶层仅实例化 `LoadQueue loadQueue`（第 1620 行起）与 `StoreQueue storeQueue`（第 2521 行起），两者共享 `clock`/`reset` 与 `brqRedirect`/enq 等输入；`LoadQueue.sv` 再实例化 `LoadQueueRAR`、`LoadQueueRAW`、`LoadQueueReplay`、`LoadQueueUncache` 等结构块（`LoadQueue.sv:1164,1222,1343,1990`），`StoreQueue.sv` 实例化物理/虚拟 Store 队列等。实际参数量与内部容量必须从这些文件或后续阶段验证，不能仅凭旧整理文档写死。
- `LsqWrapper.sv` 自身只有两处时序逻辑：`always @(posedge clock)`（1425-1505 行）驱动 `io_rob_mmioBusy_REG` 与 39 个 `io_perf_*_value_REG/_REG_1` 两级流水寄存器，**没有 reset 分支**；`always @(posedge clock or posedge reset)`（1506-1518 行）以高有效异步复位清零 2 bit `pendingstate`。`io_rob_mmioBusy` 在 3045 行直接取 `io_rob_mmioBusy_REG`，`io_perf_N_value` 在 3094 行起取第二级 `_REG_1`。`ENABLE_INITIAL_REG_` 下的 initial 块（1519-1619 行）仅在 `RANDOMIZE_REG_INIT` 时随机初始化其它寄存器，并在 `reset` 有效时把 `pendingstate` 设为 0。
- 子模块的复位风格不一致：如 `AgeDetector_36.sv:156`、`BitMapFreeList.sv:2541`、`DelayNWithValid.sv:59` 使用 `always @(posedge clock or posedge reset)` 高有效异步复位；而 `LsqWrapper.sv:1425-1505`、`DelayNWithValid_113.sv:54`、`DelayNWithValid_62.sv:54` 等数据通路寄存器只有 `always @(posedge clock)` 无复位分支。`LoadQueue.sv` 本身在 1034-1090 行有 `always @(posedge clock)` 无复位分支，`StoreQueue.sv` 在 628-653 行同样如此，其余状态寄存器在子模块中。复位后的输出清零/保持必须按寄存器实际复位属性逐项判断，不能假设所有输出在 reset 后立即为 0。
- 生成 SV 中没有保留 Chisel 的 `assert`/`$error`/`$fatal`（除 9-13 行 `ifndef SYNTHESIS` 的宏保护外无匹配行）；`LSQWrapper.scala:341-345,413-414,483-486` 的 `assert` 与 349-350 的 `XSError` 不能在当前产物中当作已启用检查器。
- 多处 Chisel 端口/连接被优化裁剪并贯穿到子模块端口：`rob.pendingPtrNext`、`wakeupToLRQCancel`、`enq.canAccept/resp/recoverStall/iqAccept`、`lqCanAccept/sqCanAccept`、`lqFull/lq_rep_full/lqEmpty`、`physicalStoreQueueFull`、`rarValidCount`、`hartId/wfi/debugTopDown/diffStore` 在顶层 SV 均无端口；`LoadQueue.sv` 与 `StoreQueue.sv` 中也没有对应端口（例如 `LoadQueue.sv` 无 `io_rob_pendingPtrNext`/`io_wakeupToLRQCancel`/`io_enq_canAccept`，`StoreQueue.sv` 无 `io_hartId`/`io_wfi`/`io_enq_canAccept`，其 `toUncacheBuffer.resp` 仅保留 `valid`，`idResp` 仅保留 `valid/is2lq`）。这些按“源码读取但生成端口缺失/被裁剪”登记为观察缺口，不以端口存在与否缩小需求。

工作区另有 `LsqWrapper/design__lsq-wrapper.md`、`LsqWrapper/design__README.md`、`LsqWrapper/verification__plan.md`、`LsqWrapper/verification__README.md` 四份验证侧整理文档，以及两个 Scala 源文件。它们没有被 `inspect` 登记为独立资料（`documents = {}`），且文档内部自述为“验证侧整理”“未声明设计 owner 批准”，引用的合同、报告、baseline 文件在当前工作区并不存在，文档之间还出现 `893e1580...`、`public-a0c2a26cb`、`public-e716c7658`、`public-9b0eeb0a5` 等不同基线，以及 `LsqWrapper.sv` 哈希 `7833f008...` 与实际 `0b757c03...` 不一致的情况。因此这些文档只能作为候选背景，不能作为 `confirmed` 来源；本规格引用它们的内容一律按 `inferred` 或 `open` 处理。

## 2. 参数、版本与可观察端口

### 2.1 实际端口规模

对本轮实际 `LsqWrapper/LsqWrapper.sv` 模块头逐行统计，得到 **611 个输入端口、460 个输出端口**（均包含 `clock`、`reset`），端口位宽范围 1..128。该统计与整理文档声称的“603 输入、458 输出”不一致，说明整理文档对应的是不同版本或不同统计口径；本规格以实际 SV 端口为准，后续实现必须按实际端口建立 Bundle。

### 2.2 主要端口组

下表逐组核对实际 SV 端口方向、位宽和形态（方向相对 DUT 端口；Valid-only 表示只有 valid 与 payload 而无 ready；Decoupled 表示一方提供 valid、另一方提供 ready）：

| 端口组 | 方向与握手形态 | 实际导出端口与关键位宽 | 源码位置 |
|---|---|---|---|
| clock/reset | 输入（1 bit） | `clock`、`reset`；reset 为高有效异步复位（见 1.1） | LsqWrapper.sv:47-48 |
| brqRedirect | 输入 Valid-only | valid、level、robIdx{flag,value[7:0],isFormer}；无 ftqIdx/ftqOffset/isRVC | LsqWrapper.sv:49-53 |
| enq | 输入 | 8 lane × 11 字段 =88 输入：needAlloc[1:0]、req.valid、req.bits.uop{robIdx(3),numLsElem[4:0]}、req.bits.reqEndPtr.sqIdx{first_flag,second_flag,value[5:0]}、req.bits.reqStartPtr.lqIdx{flag,value[6:0]}；无 canAccept/resp/recoverStall/iqAccept | LsqWrapper.sv:54-141 |
| ldu.rawNukeQuery | 输入 + req_ready 输出 | 3 lane × 17 字段：req_ready(出)、req.valid、req.bits{robIdx(3),paddr[47:0],sqIdx(3),dataValid,mask[15:0],isRVC,ftqPtr{flag,value[5:0]},ftqOffset[4:0]}、revokeLastCycle、revokeLastLastCycle；**无 raw resp_valid/resp_nuke 端口** | LsqWrapper.sv:142-192 |
| ldu.rarNukeQuery | 输入 + req_ready/resp 输出 | 3 lane × 14 字段：req_ready(出)、req.valid、req.bits{robIdx(3),paddr[47:0],lqIdx{flag,value[6:0]},dataValid,nc}、revokeLastCycle、revokeLastLastCycle、resp_valid(出)、resp_nuke(出) | LsqWrapper.sv:193-234 |
| ldu.ldin | 输入 Valid-only（无 ready） | 3 lane × 77 输入：valid、uop 字段（exceptionVec 仅导出 23/21/19/15/13/7/6/5/4/3、robIdx(3)、ftqPtr{flag,value[5:0]}、ftqOffset[4:0]、fuOpType[11:0]、pdest[7:0]、waitSqIdx(3)、loadWaitBit、loadWaitStrict、lqIdx(2)、sqIdx(3) 等）、vaddr[49:0]、fullva[63:0]、paddr[47:0]、gpaddr[63:0]、mask[15:0]、nc、mmio、memBackTypeMM、isHyper、isForVSnonLeafPTE、specialModeRequest、isvec、alignedType[2:0]、isLoadReplay、handledByMSHR、schedIndex[5:0]、updateAddrValid、rep_info{mshr_id[3:0],data_inv_sq_idx(3),addr_inv_sq_idx(3),last_beat,need_rep,cause_0..12(单 bit),tlb_id[3:0],tlb_full,rep_from_unalign_head} | LsqWrapper.sv:235-465 |
| sta | 输入 + unalignQueueReq.ready 输出 | 2 lane：storeAddrIn(Valid-only，20 字段：valid、uop{sqIdx_value[5:0]（无 first/second flag）、fuOpType[11:0]、robIdx(3)、ftqPtr{flag,value[5:0]}、ftqOffset[4:0]、isRVC}、tlbMiss、vaddr[49:0]、paddr[47:0]、mask[15:0]、size[2:0]、isHyper、wlineflag、isUnalign、cross16Byte、isLastRequest)；storeAddrInRe(**无 valid**，仅 nc/mmio/memBackTypeMM/hasException/isLastRequest 5 字段)；unalignQueueReq(Decoupled，DUT 提供 ready、外部提供 valid；bits=sqIdx(3)+paddr[47:0]) | LsqWrapper.sv:466-527 |
| std | 输入 Valid-only（无 ready） | 2 lane × 6 字段：valid、fuOpType[11:0]、data[127:0]、sqIdx{first_flag,second_flag,value[5:0]} | LsqWrapper.sv:528-539 |
| bypass | 输入 + 输出 | 3 lane：s0Req.valid + lqIdx{flag,value[6:0]} + isNCReplay + isMMIOReplay（5 入）；s1Resp.{valid,paddr[47:0]}（2 出）；s2Resp.{valid,data[127:0],nderr,derr}（4 出） | LsqWrapper.sv:540-572 |
| lrqAlloc/lrqAllocIndex/lrqCreditUpdate | 输入 + 输出 | 3 lane × (valid、robIdx(3)、lqIdx(2)) 输入；lrqAllocIndex 3×[5:0] 输出；lrqCreditUpdate 输出 returned[1:0]、snapshot_valid、snapshot_bits[5:0]、borrowAllowed | LsqWrapper.sv:573-597 |
| replay | DUT 提供 valid、外部提供 ready | 3 lane × 42 端口：valid(出)、ready(入)、payload 40 字段（entrance[7:0]、accessType.instrType[2:0]、uop 子集（exceptionVec 仅 23/19/15/7/6 等）、vaddr[49:0]、fullva[63:0]、size[2:0]、mask[15:0]、mshrId[3:0]、replayQueueIdx[5:0]、forwardDChannel、uncacheReplay、ncReplay 等）；不含 ldin 的 paddr/gpaddr/nc/mmio/rep_info 等字段 | LsqWrapper.sv:598-723 |
| sbuffer/flushSbuffer/force_write | 输出 Decoupled + 控制 | 2 lane：req.{valid(出),ready(入),vaddr[49:0],data[127:0],mask[15:0],addr[47:0],wline(出)}；flushSbuffer.valid(出)、flushSbuffer.empty(入)；force_write(出)。无 isCmo 端口 | LsqWrapper.sv:724-737 |
| forward | 输入 + s2Resp 输出 | 3 lane：s0Req.{valid,vaddr[49:0],sqIdx(3),size[2:0],loadWaitBit,loadWaitStrict,waitSqIdx(3)}（11 入）；s1Req.paddr[47:0]（1 入，无 valid）；s1Kill（1 入）；s2Resp.{valid,forwardMask_0..15,forwardData_0..15[7:0]（逐字节）,forwardInvalid,matchInvalid,addrInvalid{valid,first_flag,second_flag,value[5:0]},dataInvalid{valid,first_flag,second_flag,value[5:0]}}（43 出） | LsqWrapper.sv:738-905 |
| rob/mmioBusy | 输入 + 输出 | rob.pendingPtr{flag,value[7:0],isFormer}、rob.headIsLoad 输入；rob.mmioBusy 输出（由 LsqWrapper 1 拍寄存）；无 pendingPtrNext 端口 | LsqWrapper.sv:906-910 |
| nuke_rollback/nack_rollback/mdpTrain | 输出 Valid-only | nuke_rollback 2 lane × {valid,ftqIdx{flag,value[5:0]},ftqOffset[4:0],isRVC,robIdx(3),stFtqIdx{flag,value[5:0]},stFtqOffset[4:0],stIsRVC}（24 出）；nack_rollback 1 lane × {valid,ftqIdx{flag,value[5:0]},ftqOffset[4:0],isRVC,level,robIdx(3)}（9 出）；mdpTrain {valid,ftqIdx_value[5:0],ftqOffset[4:0],isRVC,stFtqIdx_value[5:0],stFtqOffset[4:0],stIsRVC}（7 出，无 ftqIdx flag/stFtqIdx flag/robIdx/level） | LsqWrapper.sv:911-950 |
| release/loadWakeup/uncacheOutstanding | 输入 | release{valid,paddr[47:0]}；loadWakeup 2 lane × {valid,mshrId[3:0]}；uncacheOutstanding(1 bit) | LsqWrapper.sv:951-957 |
| uncache | 输出 req Decoupled + 输入 idResp/resp Valid-only | 输出 req.{valid,ready(入),bits.{robIdx(3),cmd[4:0],addr[47:0],vaddr[49:0],data[63:0],mask[7:0],id[6:0],nc,memBackTypeMM}}（无 is2lq）；输入 idResp.{valid,mid[6:0],sid[3:0],is2lq}（Valid-only，无 ready）；输入 resp.{valid,data[63:0],id[3:0],is2lq,error,nderr}（Valid-only，无 ready） | LsqWrapper.sv:958-980 |
| mmioStout | 输出 Decoupled | 输出 valid、bits.{robIdx(3),exceptionVec_19,exceptionVec_7,debugInfo_isMMIO,debugInfo_isNCIO}；输入 ready | LsqWrapper.sv:981-989 |
| 状态/指针 | 输出 | sqEmpty、sqFull、toLsqEnqCtrl{sqDeq{valid,bits[1:0]},lqDeq{valid,bits[3:0]},lqRedirectPtr{valid,flag,value[6:0]},sqRedirectPtr{valid,first_flag,second_flag,value[5:0]},lqRecoverStall,sqRecoverStall}、lqDeqPtr{flag,value[6:0]}、sqDeqPtr{first_flag,second_flag,value[5:0]}、issuePtrExt(同 SqPtr)、replayAllocate、specialMode；无 lqEmpty/lqFull/lq_rep_full/physicalStoreQueueFull/lqCanAccept/sqCanAccept/rarValidCount | LsqWrapper.sv:990-1012,1077-1078 |
| hints | 输入 | l2_hint 2 lane × {valid,sourceId[3:0],isKeyword}；tlb_hint{resp_valid,resp_bits_id[3:0],resp_bits_replay_all}；fast_tlb_hint{valid,bits_id[3:0]}；wakeupToLRQ 4 lane × {valid,sqIdx(3)}；**wakeupToLRQCancel 无端口** | LsqWrapper.sv:1013-1039 |
| cmo | 输出 req Decoupled + 输入 resp Decoupled | cmoOpReq.{valid(出),ready(入),bits.opcode[2:0],bits.address[63:0]}；cmoOpResp.{valid(入),bits.denied,bits.corrupt,ready(出)} | LsqWrapper.sv:1040-1047 |
| exception | 输出 Valid-only | stExceptionInfo{valid,robIdx(3),exceptionVec_19,exceptionVec_7,vaddr[63:0],isHyper}（8 出）；ldExceptionInfo{valid,robIdx(3),exceptionVec_23/21/19/15/13/7/6/5/4/3,vaddr[63:0],isHyper,gpaddr[63:0],isForVSnonLeafPTE}（18 出） | LsqWrapper.sv:1051-1076 |
| perf | 输出 | io_perf_0..38_value 各[5:0]；0..26 来自 LoadQueue perf，27..38 来自 StoreQueue perf 0..11，经顶层两级无复位寄存 | LsqWrapper.sv:1079-1117 |

实际 SV 中未导出的 Chisel IO 字段见 1.1 与 2.4；不能为不存在的端口制造驱动或把删除端口当作已验证。

### 2.3 参数与实例层次（候选）

从端口宽度和整理文档可推断（`inferred`）：ROB 索引 8 bit value + flag + isFormer 语义，LQ 地址 7 bit + flag（约 120 项），SQ 地址 6 bit + first/second 双 flag（约 64 物理槽），8 路 enq、3 路 Load 流水、2 路 Store 流水、3 路 replay/forward/bypass、2 个内存 channel、39 个 perf 事件。真实生成层次在本层仅实例化两个子模块：`LoadQueue loadQueue`（`LsqWrapper/LsqWrapper.sv:1620`）与 `StoreQueue storeQueue`（`:2521`）；其余 FreeList、CAM、AgeDetector、UncacheEntry、FIFO/仲裁等均在这两个子模块内部递归实例化。整理文档给出的 LQ=120、RAR=96、RAW=56、Replay=120、Uncache=16、SQ=64×2、UnalignQueue=2 参数值未由独立规格确认，标为 `inferred`。

### 2.4 观察点精度与字段裁剪（三向核对）

对“源码语义与读写者、实际导出端口、潜在消费者需要”做三向核对，结果如下。所有条目当前均无独立消费者合同可关闭，保持观察缺口/留置，不以“端口只有这些字段”作为关闭理由。

| ID | 字段/行为 | 源码语义与读写者（位置） | 实际导出端口与裁剪 | 判断 | 关闭条件与承接 | 影响 |
|---|---|---|---|---|---|---|
| OP-01 | exceptionVec 与异常字段 | `LSQWrapper.scala` 连接 `ldu.ldin` 与 `st/ldExceptionInfo`；`ldin` uop exceptionVec 输入仅 10 位（23,21,19,15,13,7,6,5,4,3），`ldExceptionInfo` 同样 10 位，`stExceptionInfo` 仅 2 位（19,7），`replay` uop exceptionVec 仅 5 位（23,19,15,7,6）；Load 异常有 gpaddr/isForVSnonLeafPTE，Store 异常无这两个字段；`ExceptionAddrIO` 的 vaNeedExt/vstart/vl 无导出 | 不能证明完整 24 bit 异常向量或 Store GP 异常信息已观察；消费者合同未确认 | 确认 ROB/异常汇聚消费者需要哪些位；需要时补导出并重启任务；当前未导出位不计 checked | 相关异常位/字段的验证范围缺口 |
| OP-02 | redirect/rollback/mdpTrain 字段 | `LSQWrapper.scala:117-120` 定义 nuke_rollback/nack_rollback/mdpTrain；实际 `brqRedirect` 仅 valid/level/robIdx(3)（无 ftqIdx/ftqOffset/isRVC）；`nuke_rollback` 2 lane 含 ftqIdx(flag+6bit)/ftqOffset/isRVC/robIdx(3)/stFtqIdx(flag+6bit)/stFtqOffset/stIsRVC 无 level；`nack_rollback` 1 lane 含 ftqIdx(flag+6bit)/ftqOffset/isRVC/level/robIdx(3) 无 st*；`mdpTrain` 仅含 ftqIdx_value/stFtqIdx_value/ftqOffset/stFtqOffset/isRVC/stIsRVC，无 ftqIdx flag、无 robIdx/level | 各恢复通道字段不对称且部分标志/身份被裁剪；能否恢复消费者所需身份待确认 | 确认各 rollback 消费者所需字段与 flag/robIdx 语义；建立独立账本核对可见字段 | 重定向/恢复的身份匹配只能用可见字段与外部账本间接证明 |
| OP-03 | rob.pendingPtrNext 与 wakeupToLRQCancel | `LSQWrapper.scala:239-241` 把 `io.rob.pendingPtrNext` 接到 LoadQueue，`LSQWrapper.scala:143,266` 把 `io.wakeupToLRQCancel` 接到 LoadQueue；顶层与 `LoadQueue.sv` 均无对应端口 | 源码读取但生成端口缺失（裁剪贯穿子模块）；合法域不能驱动这两个输入 | 归为裁剪候选而非已排除；确认是否影响应有行为/是否由上层在别处使用 | 无法验证 next-head 提示与 wakeup 取消行为 |
| OP-04 | 联合接收/容量状态输出 | `LSQWrapper.scala:61-71,176-180,259-267` 的 enq.canAccept/resp/recoverStall/iqAccept、lqCanAccept/sqCanAccept、lqFull/lq_rep_full/lqEmpty/physicalStoreQueueFull/rarValidCount 在顶层与子模块均无端口；保留 sqEmpty、sqFull、lqDeqPtr、sqDeqPtr、issuePtrExt、toLsqEnqCtrl、replayAllocate、specialMode | 无联合 canAccept/空闲/满信号可观察；只能从保留端口与后续完成/恢复行为间接推断容量 | 确认容量/接收契约与可由保留端口证明的义务；必要时上层导出 | 不能以联合 canAccept 端口声明容量或背压已验证 |
| OP-05 | uncache 请求/响应方向与 Store 分支字段 | `LSQWrapper.scala:279-345` 共享 req 无 is2lq 输出；`idResp` 输入为 Valid-only {valid,mid[6:0],sid[3:0],is2lq}，`resp` 输入为 Valid-only {valid,data[63:0],id[3:0],is2lq,error,nderr}；`StoreQueue.sv` 的 `toUncacheBuffer.resp` 仅 `valid`，`idResp` 仅 `valid/is2lq`，无 data/id/error/nderr | 请求方向不可由端口直接观察；Store 路由响应的数据/错误字段虽在顶层输入存在但子块不消费，无法声称 Store 错误/数据传递已验证 | 确认外部代理与 Store 分支对 resp/idResp 字段的消费者合同；当前只核对可见的 valid/is2lq 路由与方向账本 | 共享 uncache 的 Store 响应字段覆盖缺口 |
| OP-06 | rob.mmioBusy 与 perf 输出时序/复位 | `LsqWrapper.sv:1425-1426,3045` 对两分支 mmioBusy 的 OR 做 1 拍无复位寄存；1427-1504,3094-3132 将 LoadQueue perf0..26 与 StoreQueue perf0..11 各做两级无复位寄存；reset 不自动清零这些寄存器；initial 块仅在 RANDOMIZE_REG_INIT 时随机 | 观察时延固定为 1 拍/2 拍且跨 reset 保持旧流水；事件定义无来源 | 确认事件定义与流水相位；确认复位期间/复位后首拍的期望值处理 | 若不按寄存相位建账，会产生假失配或漏检；perf 语义仍未确认 |
| OP-07 | STA/S2/UQ 的 SQ 身份与 S2 配对 | `storeAddrIn` 的 uop 仅保留 sqIdx_value[5:0]（无 first/second flag）；`storeAddrInRe` 无 valid 且仅 nc/mmio/memBackTypeMM/hasException/isLastRequest；`storeDataIn` 与 `unalignQueueReq` 保留 sqIdx 双 flag+value | STA 端口单独看无法区分 SQ 代别名；S2 属性依赖前拍同 lane STA；无独立消费者合同 | 确认 STA/STD/UQ 的 SQ 物理槽代账与 S2 配对合同，外部账本需维护所有权 | 不能用 STA 低 6 位直接推断 Store 身份，S2 独立驱动不合法 |
| OP-08 | ldin 与 replay payload 字段差异 | `ldin` 每 lane 77 输入；`replay` 每 lane 40 payload 字段，缺少 ldin 的 paddr/gpaddr/nc/mmio/memBackTypeMM/isHyper/isForVSnonLeafPTE/specialModeRequest/isvec/alignedType/isLoadReplay/handledByMSHR/schedIndex/updateAddrValid/rep_info 以及 5 个 exceptionVec 位，并增加 entrance/accessType_instrType/size/mshrId/replayQueueIdx/forwardDChannel/uncacheReplay/ncReplay | 不能从 replay 输出反向证明所有 ldin 字段保持；replay payload 需求边界待确认 | 确认重放消费者需要保留哪些原 Load 元信息；对缺失字段以上游/下游合同决定承接 | 重放来源身份只能按可见子集与内部状态间接核对 |
| OP-09 | 源码断言未保留 | `LSQWrapper.scala:341-345,413-414,483-486` 的 assert 与 349-350 的 XSError 在生成 `LsqWrapper.sv` 中无对应语句（仅 9-13 行宏保护） | 源码断言不能当作已启用检查器 | 由验证环境独立实现必要性质检查，不依赖 RTL 源码断言 | 若把 Chisel assert 当检查器会高估验证信用 |
| OP-10 | 环境/调试输入裁剪 | `LSQWrapper.scala:92,151,155,159` 的 hartId、wfi、debugTopDown、diffStore 在顶层与对应子模块端口均无导出 | 属于环境/调试条件，不能驱动/观察，明确写入责任边界 | 由上层/操作环境承接；若影响功能需确认生成参数 | 不把其编号为 DUT 功能点，也不声称已测 |



## 3. 责任边界与合法输入域

### 3.1 本层 DUT 负责

- 接收 8 路 dispatch 请求（`enq_needAlloc` 与 `enq_req`），按 `needAlloc[0]` 进入 LoadQueue、`needAlloc[1]` 进入 StoreQueue；维护真实虚拟/物理队列、指针和状态。
- 接受 3 路 Load 侧查询（RAW nuke query、RAR nuke query、ldin 到达）、重放输出（replay）、转发查询响应（forward s2Resp）、旁路响应（bypass）、lrqAlloc/credit 输出。
- 接受 2 路 Store 侧地址（STA）、数据（STD）、非对齐队列请求并产生 sbuffer 写请求、mmioStout、CMO 请求与响应、MDP 训练、nuke/nack rollback、异常信息。
- 在两分支可见请求之间仲裁共享 uncache 请求（`uncache_req`），按 `is2lq` 路由 `uncache_idResp`/`uncache_resp` 回 Load 或 Store，并遵守 `uncacheOutstanding` 与串行等待状态。
- 接受 `brqRedirect`、`release`、各类 hint/wakeup/cancel 输入，输出随后的可观察状态与恢复信号。

### 3.2 不由本层负责（外部生产者/消费者承接）

- 指令译码、rename、ROB/LsqEnqCtrl 的联合预分配与排队：不在本 DUT 内，本层只能看到已编码的 `enq_req` / `needAlloc`。
- NewLoadUnit / NewStoreUnit / STA / STD 功能单元的生产时序、DCache/TLB/Uncache/Sbuffer 存储阵列与真实响应、ROB 退休与异常汇聚：由上游/下游模块承接；本层环境只能按公开端口配置合法刺激与响应。
- 向量首次路由、AMO/LR/SC、Zicbop prefetch、`ExceptionInfoGen` 和相邻 MemBlock 组合义务不在 `LsqWrapper` 范围内。
- 被优化删除的字段（见 2.2）不在本层观察范围内；如果需求需要这些信号，必须由上层或后续 RTL 导出承接，不能在本层补充断言。

### 3.3 合法输入域与前提（结合实际 RTL 核对，仍为候选）

以下边界来自实际 SV 端口/赋值与 Chisel 连接，因无独立 producer 合同，整体仍为 `inferred/open` 候选：

1. **时钟与复位前提**：唯一时钟 `clock`，`reset` 高有效。带 reset 的寄存器用异步复位（如 `pendingstate` 在 `LsqWrapper.sv:1506-1518`，子模块如 `AgeDetector_36.sv:156`），但 `LsqWrapper.sv` 的 `io_rob_mmioBusy_REG`/perf 两级流水（1425-1505）以及 `DelayNWithValid_113/62.sv` 等数据通路寄存器无 reset。合法启动必须显式施加并保持 reset 覆盖带复位状态寄存器，再给足无复位流水排空或有效更新拍；启动/复位后的采样必须按实际寄存属性处理，不得假设 reset 拍所有输出立即为 0（见 FC-RESET、OP-06）。
2. **enq 合法域**：实际 RTL 将 lane i 的 `needAlloc[i][0] && req[i].valid` 送 LoadQueue、`needAlloc[i][1] && req[i].valid` 送 StoreQueue（`LsqWrapper.sv:1628-1659,2529-2538`）；valid=0 或对应 needAlloc 位=0 时 payload 为 don't-care，不得对该分支产生分配。正常指令的 needAlloc 编码候选为 0=无、1=Load、2=Store；两位同时为 1 仅作为独立接口域探针，不假定普通指令会同时需要两队列（待合同确认）。`reqStartPtr.lqIdx`（flag+7bit）与 `reqEndPtr.sqIdx`（双 flag+6bit）须与上游 LsqEnqCtrl 分配账本一致；Load 分支使用的 sqIdx 由 StoreQueue 内部 `enq.resp(i).physicalQueuePtr` 提供，不能从公开 enq 输入直接独立指定（`LSQWrapper.scala:184-204`）。
3. **ldin Valid-only 前提**：`ldu.ldin` 无 ready 端口，发送方须按真实 S3 合法窗口提供 valid 与完整负载（uop/vaddr/fullva/paddr/gpaddr/mask/nc/mmio/memBackTypeMM/isHyper/isForVSnonLeafPTE/rep_info 等），身份须与已 dispatch Load 一致；不能期望背压或把 valid=0 时 payload 当有效数据。
4. **STA/S2/UQ 前提**：`storeAddrIn` 为 Valid-only 的 S1 地址；`storeAddrInRe` 无 valid 且仅携带 5 个 S2 属性，必须与前拍同 lane 的 `storeAddrIn` 属于同一笔 Store；`storeAddrIn` 的 `sqIdx_value[5:0]` 无 first/second flag，需由外部 Store 代账本防止旧槽别名；`unalignQueueReq` 为 Decoupled（DUT 输出 ready，外部给 valid），其 sqIdx 双 flag+paddr 须与同一 Store 一致；未握手拍不得当作已接受（`LsqWrapper.sv:466-527`）。
5. **STD 前提**：`storeDataIn` 为 Valid-only 且无 ready，`sqIdx` 双 flag 必须属于当前在途 Store 代，`data[127:0]` 与 `fuOpType[11:0]` 与指令一致，并与同笔 STA 对齐（`LsqWrapper.sv:528-539`）。
6. **forward/bypass 前提**：forward `s0Req` 的 vaddr/sqIdx/size/loadWaitBit/loadWaitStrict/waitSqIdx 须与同一 Load 的 S3 uop 及真实 STA/STD 形成的 SQ 状态一致；`s1Req` 只有 paddr[47:0] 无 valid，必须与前拍同 lane s0Req 及真实 STA 配对；`s1Kill` 只取消对应 lane 的未完成查询。bypass `s0Req` 须来自真实 NC/MMIO Load 身份，外部 uncache 响应按合法流程提供数据与错误（`LsqWrapper.sv:540-572,738-905`）。
7. **共享 uncache 前提**：请求只能来自真实队列产生的候选，不能外部直驱内部 req.valid。`pendingstate` 只在 idle 时发 req.valid；req.fire 后若 `uncacheOutstanding && req.bits.nc` 则保持 idle，否则进入 load/store 占用；只有 `uncache.resp.valid` 在 busy 状态把状态清回 idle，`idResp` 不解除等待；busy 期间 req.valid 为 0 且 req.bits 为 don't-care（`LsqWrapper.sv:1337-1346,1506-1518`）。两分支竞争按 ROB flag/value/isFormer 年龄选择，同 ROB 身份平局由 Store 获选（selectLq 为假，`LsqWrapper.sv:1327-1336`）。`idResp` 与 `resp` 为 Valid-only 输入（无 ready），可独立到达；外部代理须按每笔已接受请求保存方向/mid/sid，并分别按各自 `is2lq` 路由，不能用当前选择或最新请求给旧响应定向（`LsqWrapper.sv:958-980`）。
8. **环境输入剔除**：`hartId`、`wfi`、`debugTopDown`、`diffStore`、`wakeupToLRQCancel`、`rob.pendingPtrNext`、`enq.canAccept/resp/recoverStall/iqAccept` 等在顶层无端口（见 1.1/2.4）；它们明确排除在本层可驱动/可观察域之外，不能作为合法刺激或检查点输入，其应有行为由上层或设计 owner 承接。
9. **其他输入前提**：异常、MMIO/CMO、hint/wakeup/release 等输入须来自真实上游指令、地址转换或内存系统事件；在独立合同缺失时，其编码、异常优先级、hint 匹配与取消规则保持 `open/inferred`，不得以端口压力或非法探针当作正常功能反例。


### 3.4 功能组（FG）与功能点（FC）归属

下表把 20 条既有功能点 FC 各归入唯一功能组 FG，并标明来源、本层责任与上层/外部承接；详细结构化字段见文末 `kind: design` 的 `behavior_groups`。分组只建立归属与责任，不写激励代码、不声称已验证。

| FG | 行为概述 | 来源（本轮文件/行） | 本层责任 | 上层/外部承接 | 关联 FC |
|---|---|---|---|---|---|
| FG-ALLOC | dispatch 分配与可观察队列状态 | `LsqWrapper/LSQWrapper.scala#173-205`；`LsqWrapper/LsqWrapper.sv#54-141,990-1012,1628-1659,2529-2538` | LsqWrapper 及内部 LoadQueue/StoreQueue 的接收门控、指针与空满状态 | LsqEnqCtrl/rename 联合预分配；被裁剪的 canAccept/resp 等由上层承接 | FC-ENQ-GATE, FC-ALLOC-STATUS |
| FG-LOAD | Load 查询、S3 到达、重放、转发、旁路与 LRQ | `LsqWrapper/LsqWrapper.sv#142-465,573-723,738-905` | 本层 LoadQueue 与 Wrapper 公开 Load 接口的查询接收、结果输出与身份保持 | NewLoadUnit/TLB/DCache 提供合法负载与响应；裁剪字段由上层承接 | FC-RAW-QUERY, FC-RAR-QUERY, FC-LDIN, FC-REPLAY-OUT, FC-FORWARD, FC-BYPASS, FC-LRQ-ALLOC |
| FG-STORE | Store 地址/数据、非对齐队列、sbuffer 与 MDP | `LsqWrapper/LsqWrapper.sv#466-539,724-737,911-950` | 本层 StoreQueue 与 Wrapper 公开 Store 接口的接收、写出请求与训练输出 | Store 功能单元、Sbuffer 与 DCache 承接生产/消费 | FC-STA, FC-STD, FC-SBUF, FC-MDP |
| FG-UNCACHE | 共享 uncache 仲裁、响应路由与 MMIO/CMO | `LsqWrapper/LSQWrapper.scala#279-345`；`LsqWrapper/LsqWrapper.sv#540-572,958-989,1040-1047,1325-1360,1506-1518` | 本层 Wrapper 的共享通道仲裁、pendingstate 串行等待与按 is2lq 路由 | 外部 uncache 代理与内存系统提供真实响应；Store 分支裁剪响应字段承接待确认 | FC-UC-REQ, FC-UC-MMIO |
| FG-RECOVER | 重定向、恢复与复位对在途事务的影响 | `LsqWrapper/LSQWrapper.scala#207-273`；`LsqWrapper/LsqWrapper.sv#49-53,911-943,1425-1619` | 本层 Wrapper 的 redirect 分发与 rollback 输出；复位响应按实际寄存属性 | 上游提供合法 redirect 身份；在途 reset 取消语义待设计 owner 确认 | FC-REDIR, FC-RESET |
| FG-EXCEPTION | Load/Store 异常信息输出 | `LsqWrapper/LsqWrapper.sv#1051-1076` | 本层 LsqWrapper 可见异常字段输出 | ExceptionInfoGen 与异常优先级由 MemBlock 层承接；裁剪异常位待确认 | FC-EXC |
| FG-STATUS | hint/wakeup/release 与 perf/状态输出 | `LsqWrapper/LsqWrapper.sv#951-956,1013-1039,1079-1117,1427-1504` | 本层 LsqWrapper 控制输入消费与可观察输出 | hint/refill 生成方与 perf 事件定义方承接；wakeupToLRQCancel 被裁剪 | FC-HINT-WAKE, FC-PERF |

## 4. 主要风险

1. **无独立规格来源**：本任务为 `derive` 模式，`documents = {}`，整理文档未获设计 owner 确认且版本互相冲突；所有 expected 只能标 `inferred`，不能用 RTL 反推的行为冒充独立 oracle。
2. **版本/哈希冲突**：整理文档声明的 `LsqWrapper.sv` 哈希与盘点实际哈希不同，端口总数也与实际 SV 不一致；后续必须固定使用本轮 `input_inventory.json` 的 53 个 SV 文件，引用具体行号与哈希。
3. **端口规模与语义面大**：611 输入/460 输出，单拍全字段快照与合法时序建模难度高；遗漏 valid 门控、don't-care 或错误驱动输出端口都会造成假失败或假通过。
4. **端口被优化删除**：`enq.canAccept/resp/recoverStall`、`lqEmpty/lqFull/lq_rep_full`、`lqCanAccept/sqCanAccept` 等不存在，无法在本层直接检查联合接收/空闲状态；只能通过保留端口与合法完成义务间接验证，或记录为观察边界缺口。
5. **复位与初值**：生成的 SV 含 `ENABLE_INITIAL_REG_` 初始块并在 `reset` 下初始化 `pendingstate`；在途事务遇复位、复位后响应、SID 复用等语义没有独立确认，属于高风险 open 项。
6. **上游不可见状态**：LoadQueue/StoreQueue 内部容量、FreeList、CAM、重放池、Uncache 16 项等只有间接端口观察；实际完整随机与容量/回绕行为难以仅由 Wrapper 端口独立证明。
7. **共享 uncache 仲裁与方向路由**：Load/Store 两分支共享同一 `uncache` 通道，`idResp`/`resp` 由 `is2lq` 路由，容易在 backpressure、NC outstanding 与同拍返回下出现串单或漏响应风险。
8. **观察字段裁剪与无复位流水**：exceptionVec/异常字段、redirect/rollback/mdpTrain、replay payload、ldin/replay 与 uncache 响应字段存在裁剪，且 busy/perf 等流水寄存器无 reset（见 2.4）；若不按实际端口和寄存相位建模会漏检真实义务或产生假失败。
9. **源码断言未保留**：Chisel wrapper 的 assert/XSError 未出现在生成 SV（见 1.1/OP-09），所有检查器必须由验证环境独立实现，不能依赖 RTL 内嵌断言。

## 5. 覆盖目标

- **功能覆盖**：后续验证规格必须把每个行为族 × 结果域矩阵、active 场景与 CK 检查点列全，并以 `ut_check` 在真实比较位置比较独立 expected 与实测值。本阶段不预先承诺所有 48 格/全部行为均通过；只约定必须有明确处置（planned/active、gap、na/out-of-domain），不得把排除当通过。
- **原生覆盖**：配置 `ut_line_coverage = true`、仿真器 Verilator，原生行覆盖默认启用；后续用 `CoverageInfo` 审阅本轮真实零点并逐项归因，不以 100% 行覆盖率作为唯一目标，也不靠删 bin/降 goal/扩大排除取得绿色。
- **场景覆盖**：至少覆盖 dispatch 分配与状态、Load 三入口查询与 ldin/replay/forward/bypass、Store STA/STD/sbuffer/mdpTrain、共享 uncache 请求与双向响应路由、CMO、异常输出、重定向与复位等已列行为族的最小合法正例与可区分负对照；具体场景在后续阶段补齐。
- **结果判定**：通过数不能代替独立 oracle；未运行场景必须标为待测/残余，不得写成 PASS。

## 6. 交付类型与退出条件

本轮用户指令要求“Report verified outcomes, bugs found, and any limitations”，因此约定**两种交付**并明确区分：

1. **硬件通过交付（hardware-pass）**：只有在以下全部条件满足时才允许声明：设计要求有独立依据或经关闭的 open 项；所有 active 场景在真实 native DUT 上执行；每个 planned `ut_check` 单元均有独立 expected 与真实 DUT 实测比较；失败均已归因且保留为 FAIL/已登记问题，不存在设施错误；原生覆盖与残余按 `guide_doc` 审阅；完整运行与逐例证据可定位。当前本阶段只是范围约定，**不构成硬件通过**。
2. **报告交付（report-only）**：允许如实披露有限范围结果，条件是所有已报告结果均来自真实 DUT 执行（无占位断言、无 `assert False` 掩盖、无删测试/放宽断言）、通过/失败/未运行分类清楚、每项残余都写明缺什么证据、责任方与关闭条件。报告交付不能把未完成项写成通过，也不替代未来取得独立规格后的硬件验收。

**本阶段退出条件**：

- `ut_project/results/input_inventory.json` 保持盘点工具生成内容不变，并已核对真实 RTL、DUT 映射、工程入口与构建输入缺失情况；
- `ut_project/docs/spec/design/LsqWrapper.md` 写明本次 DUT、参数与版本、实际端口、责任边界、主要风险、覆盖目标与两种交付的退出条件，并删除骨架未填充标记；
- 行为分组、要求与检查点按 `kind: design` 结构化登记，所有 `inferred`/`open` 项保留 `next_action`，不在本阶段写全量用例、不声称已验证；
- 本阶段不要求真实仿真；后续阶段若无法取得独立依据或出现未关闭的确认项，必须继续保留 `open`/INCOMPLETE，不能用本文档替代硬件证据。

## 7. 残余与关闭条件

| ID | 类别 | 缺口/影响 | 下一动作与承接 | 是否阻塞硬件通过 |
|---|---|---|---|---|
| R-001 | 缺独立资料 | `documents={}`，全部 expected 仅 `inferred`，无法确认正确性 | 设计 owner 提供本地规格并重启任务重新 `inspect` | 是（对未确认要求） |
| R-002 | 版本不一致 | 整理文档哈希/基线/端口计数与实际不符 | 固定本轮 inventory 哈希与端口清单；旧文档不作为 oracle | 是（禁止混用旧结论） |
| R-003 | 端口缺口 | 联合 canAccept、lqEmpty/lqFull/lq_rep_full 等未导出 | 记录观察边界，只能用保留端口与完成义务间接验证；需上层承接 | 是（对应行为不能计 checked） |
| R-004 | 语义待确认 | 在途事务遇 reset 的终态、取消与迟到响应规则未确认 | 取得设计合同后补定向用例；当前标 `open` | 是（reset 行为不得冒充通过） |
| R-005 | 语义待确认 | 39 个 perf 计数器、部分 hint/wakeup 精确含义未确认 | 取得 perf 定义后建模；当前仅记录输出存在 | 是（perf 项不得计 checked） |
| R-006 | 环境/构建 | 无预建 native 包、无登记构建配方，首次需真实构建 53 SV | 后续阶段调用 `BuildToffeeDUT`；缺失依赖交操作者补齐并重新盘点 | 是（无包无法运行） |
| R-007 | 验证范围 | 16 个 UncacheEntry 全量、LQ/SQ 容量与回绕、完整随机和跨页/别名仅能间接观察 | 后续用合法混合刺激与独立账本补充；未运行项保持待测 | 是（未覆盖行为不得写成通过） |
| R-008 | 观察裁剪 | 异常向量/异常字段、redirect/rollback/mdpTrain、replay payload、ldin/replay、uncache 响应 Store 分支等字段被裁剪或缺失（见 2.4 OP-01..OP-10） | 向消费者/设计 owner 确认哪些字段是合同必需；必要时要求上层导出并重启任务 | 是（裁剪字段不得计 checked） |
| R-009 | 源码断言未保留 | LSQWrapper.scala 的 assert/XSError 未出现在生成 SV，不能作为已启用检查器 | 由本工程验证环境独立实现必要 checker，不依赖 RTL 源码断言 | 是（相关义务需另建检查） |
| R-010 | 复位与无复位流水 | 顶层 busy/perf 寄存器及部分子模块数据通路寄存器无 reset，复位语义与启动初值未确认 | 确认 reset 合同与合法启动/排空条件，补充定向复位用例 | 是（不得假设 reset 拍全输出为 0） |

## 8. 规格复核记录（3.4.2）

### 8.1 核对范围与结论

- 核对对象：`guide_doc/ut_contracts.md`、`guide_doc/ut_stages.md`、`ut_project/docs/spec/design/LsqWrapper.md` 全部 7 个 FG、20 条 FC、20 个 CK，以及本轮实际 RTL（`LsqWrapper/LsqWrapper.sv`、`LsqWrapper/LSQWrapper.scala`）和候选整理文档 `LsqWrapper/design__lsq-wrapper.md`、`design__README.md`、`verification__plan.md`、`verification__README.md`。
- 结构一致性：20 条 FC 各自只归入 1 个 FG，无遗漏/重复；20 个 CK 的 `requirement` 均指向已存在的 FC，且每条 FC 至少有 1 个 CK；FG/FC/CK 的 ID 引用全部可解析。Check（phase=specification_review）确认 groups=7、requirements=20、checkpoints=20。
- 依据状态：本次 `documents={}`，没有启动时登记的独立文本资料，因此 3.4.1 逐行映射不适用（未补造映射）；所有要求均为 `inferred`（FC-RESET、FC-PERF 为 `open`），均保留 `next_action`，未标 `confirmed`。
- 源码引用复核：逐项抽核 `LsqWrapper.sv` 的端口与逻辑行号，确认 2.2/3.3 引用的 47-48、54-141、142-192、193-234、235-465、466-527、528-539、540-572、573-597、598-723、724-737、738-905、906-910、911-950、951-957、958-980、981-989、990-1012、1013-1039、1040-1047、1051-1076、1079-1117、1325-1360、1425-1518、1519-1619、1620、2521、3045 与 `LSQWrapper.scala` 的 173-205、207-273、279-345 均对应当前文件内容；`pendingstate` 复位行为（1506-1518）、共享 uncache 选择与平局规则（1327-1336）、`rob_mmioBusy` 寄存（1425-1426/3045）和 perf 两级寄存（1427-1504）与规格表述一致。
- 候选整理文档的 12 个 LSQ-* 行为组已逐组对照本规格（见 8.2）；未登记的候选文档不作为 confirmed 依据，其独有行为列为待确认缺口而非直接删除。

### 8.2 候选原文行为组与规格条目对照

| 候选原文行为组 | 对应本规格 FG/FC/CK | 说明与仍未覆盖的候选行为 |
|---|---|---|
| LSQ-RESET | FG-RECOVER / FC-RESET / CK-RESET | 复位在途取消与终态仍为 open，待设计 owner 确认 |
| LSQ-ALLOC | FG-ALLOC / FC-ENQ-GATE、FC-ALLOC-STATUS / CK-ENQ-GATE、CK-ALLOC-STATUS | 过滤/压紧/多 flow 有间接检查；LQ=120、SQ=64×2 容量与回绕（lq_wrap/sq_wrap/lq_capacity/sq_capacity）未单列要求，属候选缺口 |
| LSQ-RETIRE | 部分对应 FG-ALLOC/FC-ALLOC-STATUS、FG-STORE/FC-SBUF、FC-STA、FC-STD | 连续完成前缀、ROB 先于 sbuffer 退休、zero_ownership、finish_prefix 未单列要求，属候选缺口 |
| LSQ-FORWARD | FG-LOAD / FC-FORWARD / CK-FORWARD | aligned/youngest/addr_hole/data_hole/late_std/alias/range/sqid/wrap/page/kill 的精确规则仍待确认 |
| LSQ-REPLAY | FG-LOAD / FC-REPLAY-OUT、FC-LDIN、FG-STATUS / FC-HINT-WAKE | sq_address/sq_data/std_write/strict/disabled/refill/tlb/capacity/head 部分有间接检查；strict 等待与 head 优先、specialMode 2048 拍窗口未单列要求，属候选缺口 |
| LSQ-RAW | FG-LOAD / FC-RAW-QUERY / CK-RAW-QUERY | 冲突/mask/年龄/TLB-miss/dual/revoke/train 已列；raw resp 无端口保持观察缺口 |
| LSQ-RAR | FG-LOAD / FC-RAR-QUERY / CK-RAR-QUERY | release/revoke/head_reclaim/nc 相位语义仍待确认 |
| LSQ-BUS | FG-UNCACHE / FC-UC-REQ / CK-UC-REQ | 竞争/年龄/tie/backpressure/serial/nc_outstanding/ack_route/resp_route 已列；sid_reuse 与 cancelled_return 未单列要求，属候选缺口 |
| LSQ-RECOVER | FG-RECOVER / FC-REDIR / CK-REDIR | partial/all/concurrent/retired_store 已列；sent_load/buffered_load 在 redirect 后继续出现与同槽复用完成未单列要求，属候选缺口 |
| LSQ-EXCEPTION | FG-EXCEPTION / FC-EXC / CK-EXC；FG-UNCACHE / FC-UC-MMIO / CK-UC-MMIO | Load 异常已列；Store 异常裁剪字段保持缺口；Cache denied/corrupt 保持至 Store 实际 WB 的规则未单列要求，属候选缺口 |
| LSQ-STRESS | 无独立 FC/CK | 固定种子合法混合压力、全域容量、公平最终排空未单列要求，属候选缺口 |
| LSQ-FORWARD/LSQ-RAW 的 MDP 训练 | FG-STORE / FC-MDP / CK-MDP | 触发条件与字段裁剪仍待确认 |

### 8.3 实际修正与待确认项

- 实际修正：3.4 节补齐 FG 表与引用；FG source 收敛到具体端口/逻辑行号；FC-ALLOC-STATUS、FC-STA、FC-SBUF、FC-REDIR、FC-UC-MMIO 的 statement 收紧为可判定承诺；20 个 CK 全部补齐 completion 完成义务；本节补充候选原文对照与缺口记录。未改动任何 FC/CK ID，未新增或删除 FC。
- 待确认项：20 条 FC 的 `next_action` 均保持；候选整理文档独有的 6 类缺口（容量/回绕、退休/完成前缀、strict/head/specialMode、sid_reuse/cancelled_return、Cache denied/corrupt 保持至 WB、stress/fair_drain）需要在取得设计 owner 独立资料后决定是否新增 FC/CK 并补场景；在确认前不纳入已验证范围，也不冒充已覆盖。
- 本次复核只做文本与源码引用一致性核对，未运行 DUT、未声称任何行为已验证。

```yaml
kind: design
dut: LsqWrapper
behavior_groups:
  - id: FG-ALLOC
    behavior: 8 路 dispatch 请求按 needAlloc 门控分配进入 LoadQueue/StoreQueue，并维护可观察的队列状态与指针
    source: LsqWrapper/LSQWrapper.scala#173-205;LsqWrapper/LsqWrapper.sv#54-141,990-1012,1628-1659,2529-2538
    responsibility: 本层 LsqWrapper 及其内部真实 LoadQueue/StoreQueue；LsqEnqCtrl 与 rename 预分配由上层承接
    requirements: [FC-ENQ-GATE, FC-ALLOC-STATUS]
  - id: FG-LOAD
    behavior: Load 侧查询、S3 到达、重放、转发、旁路与 LRQ 分配/credit 输出
    source: LsqWrapper/LsqWrapper.sv#142-465,573-723,738-905
    responsibility: 本层 LoadQueue 与 Wrapper 公开 Load 接口；NewLoadUnit、TLB、DCache 等由上游/下游承接
    requirements: [FC-RAW-QUERY, FC-RAR-QUERY, FC-LDIN, FC-REPLAY-OUT, FC-FORWARD, FC-BYPASS, FC-LRQ-ALLOC]
  - id: FG-STORE
    behavior: Store 地址/数据接受、非对齐队列请求、sbuffer 写出请求与 MDP 训练输出
    source: LsqWrapper/LsqWrapper.sv#466-539,724-737,911-950
    responsibility: 本层 StoreQueue 与 Wrapper 公开 Store 接口；Store 功能单元、Sbuffer 与 DCache 由上下游承接
    requirements: [FC-STA, FC-STD, FC-SBUF, FC-MDP]
  - id: FG-UNCACHE
    behavior: Load/Store 两分支共享 uncache 请求仲裁、idResp/resp 方向路由与 mmio/CMO 交互
    source: LsqWrapper/LSQWrapper.scala#279-345;LsqWrapper/LsqWrapper.sv#540-572,958-989,1040-1047,1325-1360,1506-1518
    responsibility: 本层 Wrapper 的共享 uncache 仲裁与路由；外部 uncache 代理与内存系统承接真实响应
    requirements: [FC-UC-REQ, FC-UC-MMIO]
  - id: FG-RECOVER
    behavior: 重定向、恢复与复位对两分支在途事务的影响及 rollback 输出
    source: LsqWrapper/LSQWrapper.scala#207-273;LsqWrapper/LsqWrapper.sv#49-53,911-943,1425-1619
    responsibility: 本层 Wrapper 的 redirect 分发与 rollback 输出；在途 reset 取消语义待设计 owner 确认
    requirements: [FC-REDIR, FC-RESET]
  - id: FG-EXCEPTION
    behavior: 向 ROB/异常汇聚报告 Load/Store 异常字段
    source: LsqWrapper/LsqWrapper.sv#1051-1076
    responsibility: 本层 LsqWrapper 异常输出；ExceptionInfoGen 与异常优先级由 MemBlock 层承接
    requirements: [FC-EXC]
  - id: FG-STATUS
    behavior: hint/wakeup/release 等控制输入对 Load 状态的影响与 perf/状态输出
    source: LsqWrapper/LsqWrapper.sv#951-956,1013-1039,1079-1117,1427-1504
    responsibility: 本层 LsqWrapper 控制输入与可观察输出；hint/refill 生成方与 perf 语义定义方承接
    requirements: [FC-HINT-WAKE, FC-PERF]
requirements:
  - id: FC-ENQ-GATE
    statement: enq lane i 仅在 req.valid 为 1 且 needAlloc_i 对应位为 1 时向 LoadQueue(bit0) 或 StoreQueue(bit1) 提交请求；valid 为 0 或对应位为 0 时不对该分支产生分配
    precondition: 上层按 lane 顺序提供与真实 LsqEnqCtrl 分配一致的 reqStartPtr.lqIdx(flag+7bit) 与 reqEndPtr.sqIdx(双 flag+6bit)；普通指令 needAlloc 为 0/1/2，两位同时为 1 仅作为独立接口域探针；valid=0 时 payload 为 don't-care
    observation: 在时钟有效沿采样 enq_req_i_valid/needAlloc_i 与后续公开队列状态、指针及查询响应；源码 port map 位于 LsqWrapper.sv:54-141 与 1628-1659,2529-2538；canAccept/resp/recoverStall/iqAccept 无导出端口，只能通过后续行为间接观察
    timing: 提交拍在有效沿采样，分配结果经子模块状态与寄存器在后续拍体现；不假设零拍组合反馈
    source: LsqWrapper/LsqWrapper.sv#54-141,LsqWrapper/LsqWrapper.sv#1628-1659,LsqWrapper/LSQWrapper.scala#173-205
    basis: inferred
    next_action: 取得设计 owner 对 enq 接收时序、needAlloc 双位合法编码与分配结果的确认后升级为 confirmed
  - id: FC-ALLOC-STATUS
    statement: 复位释放后，sqEmpty/sqFull 与 lqDeqPtr/sqDeqPtr/issuePtrExt 随已接受分配、完成与恢复按队列顺序更新且不出现非法空满或回退；toLsqEnqCtrl 的 sqDeq/lqDeq/lqRedirectPtr/sqRedirectPtr/lqRecoverStall/sqRecoverStall 在对应事件后给出与内部状态一致的可见值；rob_mmioBusy 每一拍等于上一拍 LoadQueue.mmioBusy 与 StoreQueue.mmioBusy 的 OR（该寄存无 reset，复位拍不清零）
    precondition: 复位后按合法分配、执行、完成、恢复流程操作；采样者已知 rob_mmioBusy 比两分支 mmioBusy 的 OR 晚 1 拍且该寄存器无 reset，不能假设 reset 拍或复位释放后立即为 0
    observation: 每拍边沿采样公开状态端口；rob_mmioBusy 对应 LsqWrapper.sv:1425-1426,3045 的 io_rob_mmioBusy_REG，其余指针/空满来自 LoadQueue/StoreQueue；lqEmpty/lqFull 等无端口字段不可直接观察
    timing: 指针与队列状态相对握手的延迟由子模块流水决定；rob_mmioBusy 固定晚 1 拍寄存；不假设零拍组合反馈
    source: LsqWrapper/LsqWrapper.sv#990-1012,LsqWrapper/LsqWrapper.sv#1425-1426,LsqWrapper/LsqWrapper.sv#3045
    basis: inferred
    next_action: 确认各指针/空满信号精确语义与偏置，以及被裁剪状态输出是否由上层承接
  - id: FC-RAW-QUERY
    statement: 3 路 rawNukeQuery 的 req_ready 表示查询可被接受；已接受查询应按 RAW 冲突/撤销规则影响后续 Store 地址到达触发的 Load 取消、rollback 或训练，但实际 SV 未导出 raw resp_valid/resp_nuke，可见结果只来自其他公开输出
    precondition: 查询来自已分配的 Load，robIdx(flag+value+isFormer)、paddr[47:0]、sqIdx(双 flag+6bit)、dataValid、mask[15:0]、isRVC、ftqPtr(flag+6bit)、ftqOffset[4:0] 与发送方及真实 STA 一致；revokeLastCycle/revokeLastLastCycle 按真实撤销时序提供
    observation: 在 req_valid && req_ready 沿记录查询身份；只能从 nuke_rollback、mdpTrain、toLsqEnqCtrl 恢复信号与后续 Load 完成/重放行为间接观察结果；无 raw resp 端口
    timing: 响应相位和冲突结果输出延迟没有独立合同，也未导出 raw resp；不得把 req_ready 当冲突结果
    source: LsqWrapper/LsqWrapper.sv#142-192,LsqWrapper/LsqWrapper.sv#911-950
    basis: inferred
    next_action: 取得 RAW 查询协议与结果观察点的独立依据；确认是否需上层导出 raw resp 或只以 rollback/mdpTrain 为约定可观察结果
  - id: FC-RAR-QUERY
    statement: 3 路 rarNukeQuery 的 req_ready 表示查询可接收；已接受查询在后续拍产生 resp_valid 与 resp_nuke，用于表示同 cache line 的 RAR nuke/再执行判断
    precondition: 查询来自已分配的 Load，robIdx(3)、paddr[47:0]、lqIdx(flag+7bit)、dataValid、nc 字段与发送方一致；revokeLastCycle/revokeLastLastCycle 按真实撤销时序提供
    observation: 在 req_valid && req_ready 沿记录查询身份；在 resp_valid 拍采样 resp_nuke，按输出端口 LsqWrapper.sv:193-234 观察；resp 无 ready 背压
    timing: 响应延迟由真实流水决定；未 ready 时不得假定查询已接受；revoke 与响应的相位关系待确认
    source: LsqWrapper/LsqWrapper.sv#193-234
    basis: inferred
    next_action: 取得 RAR nuke、revoke 与 release 相位语义的独立依据
  - id: FC-LDIN
    statement: 3 路 ldin 在 valid 拍向 LoadQueue 提交通道/写回负载（uop、vaddr[49:0]/fullva[63:0]/paddr[47:0]/gpaddr[63:0]/mask[15:0]、nc/mmio/memBackTypeMM、rep_info 等），并据此影响 replay/bypass/uncache/完成状态
    precondition: ldin 为 Valid-only 且无 ready，发送方须在真实 S3 合法窗口给 valid 与完整负载；uop exceptionVec 仅导出 10 位(23,21,19,15,13,7,6,5,4,3)，其余位须由上层合同确认；发送方不能期望背压
    observation: 观察 ldin valid 拍及随后 replay、bypass、uncache、异常与队列状态输出；注意 replay payload 仅保留 uop/vaddr/fullva/mask 等子集（见 2.4 OP-08），不能用 replay 反向证明所有 ldin 字段
    timing: ldin 接受无需 ready；其影响延迟与 S3/流水阶段相关，无独立合同前不假设固定拍数
    source: LsqWrapper/LsqWrapper.sv#235-465
    basis: inferred
    next_action: 确认 S3/ldin 合法发射窗口、rep_info 各 cause 位与裁剪字段的消费者合同
  - id: FC-REPLAY-OUT
    statement: 3 路 replay 输出在 valid && ready 握手时交付一笔可重放 Load，其 entrance/accessType/uop 子集/vaddr/fullva/size/mask/mshrId/replayQueueIdx/forwardDChannel/uncacheReplay/ncReplay 等字段与对应原 Load 身份一致，未 ready 时必须保持或按合同变化
    precondition: 存在处于可重放状态的 Load；上游可对 3 路 replay_ready 施加合法背压；replay payload 是 ldin 负载的子集加 replay 元数据，消费者不得要求未导出字段
    observation: 在 replay_valid && replay_ready 沿保存完整 40 字段 payload；未握手拍检查保持/合法变化与通道选择
    timing: 以 valid/ready 握手为准；valid 出现不等于已交付；输出未 ready 时的保持规则由真实流水/合同决定
    source: LsqWrapper/LsqWrapper.sv#598-723
    basis: inferred
    next_action: 确认 replay 输出握手、背压保持与裁剪字段消费者合同
  - id: FC-FORWARD
    statement: 3 路 forward 的 s0Req/s1Req.paddr/s1Kill 输入在后续拍产生 s2Resp，由 forwardMask/forwardData/forwardInvalid/matchInvalid/addrInvalid/dataInvalid 给出最年轻老 Store 的逐字节匹配或无效原因
    precondition: 查询来自合法 Load；s0Req{vaddr[49:0],sqIdx(3),size[2:0],loadWaitBit,loadWaitStrict,waitSqIdx(3)} 与同一 Load 的 S3 uop 及真实 STA/STD 形成的 SQ 状态一致；s1Req 只有 paddr[47:0] 且无 valid，必须与前拍同 lane s0Req 及真实 STA 配对；s1Kill 仅取消对应 lane 的未完成查询
    observation: 在 s2Resp_valid 拍采样 43 个输出字段，重点核对 16 位 forwardMask、16 字节 forwardData_0..15[7:0]、forwardInvalid/matchInvalid、addrInvalid/dataInvalid 的 valid+sqIdx 字段；kill 后不得出现未授权响应
    timing: s0->s1->s2 流水相位、s1Kill 生效拍与无效结果规则由真实 RTL/合同确定，尚无独立依据
    source: LsqWrapper/LsqWrapper.sv#738-905
    basis: inferred
    next_action: 确认 forward 响应相位、kill 语义、缺地址/缺数据/别名/跨字/跨页 invalid 合同
  - id: FC-BYPASS
    statement: 3 路 bypass 的 s0Req 在后续拍产生 s1Resp（paddr[47:0]）与 s2Resp（data[127:0]/nderr/derr），对应指定 lqIdx 的 NC/MMIO 重放数据与错误
    precondition: s0Req{valid,lqIdx(flag+7bit),isNCReplay,isMMIOReplay} 来自真实 Load 身份；外部按合法 uncache/内存响应流程提供数据与错误；输入侧无 ready 握手
    observation: 在 s1Resp_valid/s2Resp_valid 拍采样 paddr/data/nderr/derr；三路共享相同端口形态但独立 lane
    timing: s1/s2 与 s0Req 的固定流水关系由 RTL 决定，尚无独立依据；不得把 valid 出现当消费完成
    source: LsqWrapper/LsqWrapper.sv#540-572
    basis: inferred
    next_action: 确认 bypass 通道语义、NC/MMIO 数据返回契约与错误字段来源
  - id: FC-LRQ-ALLOC
    statement: lrqAlloc 输入产生对应 lrqAllocIndex 输出，lrqCreditUpdate 的 returned[1:0]/snapshot_valid/snapshot_bits[5:0]/borrowAllowed 反映真实 LRQ credit 状态
    precondition: lrqAlloc{valid,robIdx(3),lqIdx(flag+7bit)} 来自已分配的 Load 身份，credit 状态处于合法范围
    observation: 逐拍采样 lrqAllocIndex 3 lane[5:0] 与 lrqCreditUpdate 4 个输出字段，与独立 credit 账本对照
    timing: 分配索引与 credit 更新在时钟沿生效，具体相对 valid 的延迟与账本规则待确认
    source: LsqWrapper/LsqWrapper.sv#573-597
    basis: inferred
    next_action: 确认 LRQ 分配索引与 returned/snapshot/borrowAllowed 的精确规则与时序
  - id: FC-STA
    statement: 2 路 storeAddrIn 在 valid 拍提交 Store 地址属性（uop.sqIdx_value[5:0]/fuOpType/robIdx/ftqPtr/ftqOffset/isRVC、tlbMiss、vaddr/paddr/mask/size/isHyper/wlineflag/isUnalign/cross16Byte/isLastRequest）；同 lane 的 storeAddrInRe 5 个 S2 属性必须与该 Store 配对；unalignQueueReq 仅在 valid && ready 沿被接受，ready 背压期间请求不丢失且未握手拍不改变队列状态
    precondition: STA 属于已分配 Store；storeAddrIn 的 sqIdx 仅给 value[5:0]（无 first/second flag），必须由外部所有权/代账本防止旧槽别名；storeAddrInRe 的 nc/mmio/memBackTypeMM/hasException/isLastRequest 必须与前拍同 lane storeAddrIn 配对；unalignQueueReq 的 sqIdx 双 flag+paddr 须与同一 Store 一致
    observation: 在 storeAddrIn.valid 拍、storeAddrInRe 同拍和 unalignQueueReq valid && ready 沿采样字段，并观察后续 nuke_rollback/mdpTrain/sbuffer/uncache 行为
    timing: storeAddrInRe 无 valid，其语义依赖前拍同 lane 配对；unalignQueueReq.ready 表示当拍可接受，未握手请求不算已写入
    source: LsqWrapper/LsqWrapper.sv#466-527
    basis: inferred
    next_action: 确认 STA/S2 属性配对规则、SQ 代账与 unalignQueueReq 接受合同
  - id: FC-STD
    statement: 2 路 storeDataIn 在 valid 时把 data[127:0] 写入由 sqIdx{first_flag,second_flag,value[5:0]} 指定的 Store，供后续 sbuffer/forward 消费
    precondition: STD 为 Valid-only 无 ready；sqIdx 双 flag 属于当前在途 Store 代，data/fuOpType[11:0] 与指令一致；与 STA 对同一 Store 的身份一致
    observation: 观察 STD valid 拍后续的 sbuffer 请求数据、forwardData 与 Store 完成行为；公开端口保留完整 sqIdx 双 flag
    timing: 接受无需 ready；数据写入与后续可见延迟按 RTL/合同，尚无独立依据
    source: LsqWrapper/LsqWrapper.sv#528-539
    basis: inferred
    next_action: 确认 STD 与 STA 身份一致性、双 flag 所有权与数据写入时序
  - id: FC-SBUF
    statement: 2 路 sbuffer req 仅在 valid && ready 沿交付一笔已提交 Store 的 vaddr[49:0]/data[127:0]/mask[15:0]/addr[47:0]/wline，背压期间保持且不丢不重；flushSbuffer.valid（DUT 输出）与 flushSbuffer.empty（外部输入）在 flush 交互中按合同响应；force_write 反映强制写出条件
    precondition: 存在已执行且被允许写出的 Store；下游对 sbuffer_req_ready 施加合法背压；flushSbuffer 的 valid 方向为 DUT 输出、empty 方向为外部输入，驱动方只驱动 empty；无 flushSbuffer.isCmo 端口
    observation: 在 sbuffer_req valid && ready 沿核对全部字段与原 Store 字节；采样 flushSbuffer.valid/empty 与 force_write
    timing: 仅握手算交付；背压期间检查保持与最终完成；flush 握手响应与 force_write 时序无独立合同
    source: LsqWrapper/LsqWrapper.sv#724-737
    basis: inferred
    next_action: 确认 Sbuffer 写出顺序、背压、CBO/特殊 Store 与 flush/force_write 合同
  - id: FC-MDP
    statement: 发生 Store 地址迟到等冲突时 mdpTrain.valid 输出训练信息，字段 ftqIdx_value[5:0]/ftqOffset[4:0]/isRVC/stFtqIdx_value[5:0]/stFtqOffset[4:0]/stIsRVC 对应原 Load/Store 的 FTQ/RVC 身份
    precondition: 合法 Load/Store 序列中真实触发训练事件；该输出无 ftqIdx_flag/stFtqIdx_flag/robIdx/level，消费者不能从 mdpTrain 单独恢复被裁剪字段
    observation: 在 mdpTrain_valid 沿采样全部 7 个输出字段
    timing: 事件有效拍与冲突流水相位一致，具体延迟待确认
    source: LsqWrapper/LsqWrapper.sv#944-950
    basis: inferred
    next_action: 确认 mdpTrain 触发条件、字段标志/robIdx 裁剪是否符合消费者合同
  - id: FC-UC-REQ
    statement: 共享 uncache_req 仅在 pendingstate==idle 且获选分支有真实请求时向外部提出；req.fire 后建立占用，唯一例外是 uncacheOutstanding && req.nc 时保持 idle；idResp/resp 分别按各自 is2lq 独立路由回分支；两分支竞争按 ROB flag/value/isFormer 年龄选择，同身份平局由 Store 获选
    precondition: 两分支请求来自真实 Load/Store 队列状态，不能外部直驱内部 req.valid；uncacheOutstanding 与外部代理的 mid/sid/方向账本按协议提供；idResp 与 resp 是 Valid-only 输入（无 ready），可独立到达；req 无 is2lq 输出，外部必须按已接受请求身份保存方向
    observation: 在 uncache_req valid && ready 沿记录 robIdx(3)/cmd[4:0]/addr[47:0]/vaddr[49:0]/data[63:0]/mask[7:0]/id[6:0]/nc/memBackTypeMM；在 idResp.valid 记录 mid[6:0]/sid[3:0]/is2lq；在 resp.valid 记录 data[63:0]/id[3:0]/is2lq/error/nderr；同时确认 busy 期间 req.valid 为 0 且 resp 才能解除，idResp 不解除；StoreQueue 子块仅保留 resp_valid 与 idResp valid/is2lq，不承载 data/id/error/nderr
    timing: req.valid 由 pendingstate==idle 门控；req.fire 沿更新 pendingstate；resp.valid 在 busy 状态清回 idle；idResp 不改变 pendingstate；响应路由由各输入自己的 is2lq 决定，不按当前选择推断
    source: LsqWrapper/LsqWrapper.sv#958-980,LsqWrapper/LsqWrapper.sv#1325-1360,LsqWrapper/LsqWrapper.sv#1506-1518,LsqWrapper/LSQWrapper.scala#279-345
    basis: inferred
    next_action: 确认共享 uncache 年龄/平局/串行等待/响应路由完整合同，以及 Store 分支响应字段裁剪的消费者义务
  - id: FC-UC-MMIO
    statement: mmioStout 仅在 valid && ready 沿交付一笔真实 MMIO Store 写回通知（robIdx/exceptionVec_19/7/debugInfo_isMMIO/isNCIO）；cmoOpReq 仅在 valid && ready 沿交付 opcode[2:0]/address[63:0]，cmoOpResp 的 denied/corrupt 在 valid && ready 沿被消费，背压期间不丢不重且不串事务
    precondition: 存在合法 MMIO Store 或 CMO 操作；mmioStout.ready/cmoOpReq.ready/cmoOpResp.valid 由外部按协议提供；mmioStout 仅导出 robIdx(3)、exceptionVec_19/7、debugInfo_isMMIO/isNCIO；cmoOpReq 仅导出 opcode[2:0]/address[63:0]；cmoOpResp 仅导出 denied/corrupt
    observation: 在 mmioStout valid && ready、cmoOpReq valid && ready、cmoOpResp valid && ready 沿采样全部字段并核对事务身份；不得假定未导出字段可观察
    timing: 握手沿生效；背压期间不得丢失或重复；响应与请求的优先级/延迟待确认
    source: LsqWrapper/LsqWrapper.sv#981-989,LsqWrapper/LsqWrapper.sv#1040-1047
    basis: inferred
    next_action: 确认 MMIO 写回与 CMO 协议字段裁剪、优先级与响应规则
  - id: FC-REDIR
    statement: brqRedirect 有效拍及其后，nuke_rollback/nack_rollback 按受影响事务输出可见恢复元信息，toLsqEnqCtrl 的 lqRedirectPtr/sqRedirectPtr/lqRecoverStall/sqRecoverStall 指向取消后的恢复位置；被取消的年轻 Load/Store 不再产生完成或写回副作用，已退休 Store 的副作用保留，且不产生幽灵完成
    precondition: 在途合法 Load/Store 状态中存在可取消的后缀事务；brqRedirect 仅导出 valid/level/robIdx(3)，nuke_rollback 2 lane 含 ftqIdx(flag+6bit)/ftqOffset/isRVC/robIdx(3)/stFtqIdx(flag+6bit)/stFtqOffset/stIsRVC 而无 level，nack_rollback 1 lane 含 ftqIdx(flag+6bit)/ftqOffset/isRVC/level/robIdx(3) 而无 st*；上游编码须与这些实际字段一致
    observation: 观察 brqRedirect 有效拍后 nuke_rollback/nack_rollback 各字段、toLsqEnqCtrl 的 lqRedirectPtr/sqRedirectPtr/lqRecoverStall/sqRecoverStall 及后续队列状态与完成义务，确认无幽灵完成且已退休 Store 保留
    timing: redirect 在有效拍生效，具体恢复指针/阻塞延迟按 RTL；取消后不得出现幽灵完成
    source: LsqWrapper/LsqWrapper.sv#49-53,LsqWrapper/LsqWrapper.sv#911-943,LsqWrapper/LSQWrapper.scala#207-273
    basis: inferred
    next_action: 确认 redirect 生效沿、取消范围、已退休 Store 保留规则及各 rollback 输出字段裁剪合同
  - id: FC-RESET
    statement: reset 有效时及复位后，LsqWrapper 的可观察输出与在途事务取消/保留语义符合约定，不产生幽灵副作用或错误完成
    precondition: 复位可在空闲或存在在途 Load/Store/共享 uncache 等待时施加；reset 为高有效异步复位控制带 reset 的寄存器（如 pendingstate 见 LsqWrapper.sv:1506-1518），但顶层 io_rob_mmioBusy_REG/perf 两级流水（1425-1505）及 DelayNWithValid_113/62 等数据通路寄存器无 reset；不得假设 reset 拍所有输出立即为 0
    observation: 复位前后逐拍采样公开输出（含无复位流水寄存器的历史保持）、后续新事务完成情况与外部响应；结合 initial 块（1519-1619，仅 RANDOMIZE_REG_INIT 随机化）核对启动状态
    timing: 复位有效沿/释放沿对异步复位寄存器立即生效，无复位流水需等待排空或有效更新；在途事务取消/迟到响应语义未知
    source: pending-owner-confirmation,LsqWrapper/LsqWrapper.sv#1425-1619
    basis: open
    next_action: 向设计 owner 确认 reset 对两分支在途事务、共享 pendingstate、外部未响应事务及无复位流水输出的精确语义
  - id: FC-EXC
    statement: ldExceptionInfo 与 stExceptionInfo 在 valid 时给出的异常字段对应当前出错 Load/Store 事务
    precondition: 合法指令触发 Load/Store 异常；实际导出 ldExceptionInfo 仅含 robIdx(3)、exceptionVec 10 位(23,21,19,15,13,7,6,5,4,3)、vaddr[63:0]、isHyper、gpaddr[63:0]、isForVSnonLeafPTE；stExceptionInfo 仅含 robIdx(3)、exceptionVec 2 位(19,7)、vaddr[63:0]、isHyper（无 gpaddr/isForVSnonLeafPTE）；两者均 Valid-only 无 ready；vaNeedExt/vstart/vl 均无端口
    observation: 在 ldExceptionInfo_valid / stExceptionInfo_valid 沿采样实际导出字段，并与原事务身份及独立异常期望对照；被裁剪字段不得当作已检查
    timing: 异常有效拍与完成/退休流水关系按合同，尚未确认
    source: LsqWrapper/LsqWrapper.sv#1051-1076
    basis: inferred
    next_action: 确认异常字段来源、优先级、裁剪字段的消费者合同及完整异常向量导出需求
  - id: FC-HINT-WAKE
    statement: release、loadWakeup、l2_hint、tlb_hint、fast_tlb_hint、wakeupToLRQ 等输入被正确消费，只对匹配的在途 Load 产生允许的进展或取消
    precondition: 实际导出输入为 release{valid,paddr[47:0]}、loadWakeup 2 lane×{valid,mshrId[3:0]}、l2_hint 2 lane×{valid,sourceId[3:0],isKeyword}、tlb_hint{resp_valid,resp_bits_id[3:0],resp_bits_replay_all}、fast_tlb_hint{valid,bits_id[3:0]}、wakeupToLRQ 4 lane×{valid,sqIdx(3)}；wakeupToLRQCancel 在顶层与 LoadQueue 均无端口；hint/wakeup/release 来自真实外部事件且身份匹配，负对照使用不匹配身份
    observation: 观察匹配/不匹配输入后的 replay/uncache/完成状态变化，确认不会错误解锁无关事务；wakeupToLRQCancel 无法驱动或观察
    timing: 事件消费与效果延迟按 RTL/协议，尚未确认
    source: LsqWrapper/LsqWrapper.sv#951-956,LsqWrapper/LsqWrapper.sv#1013-1039
    basis: inferred
    next_action: 确认各类 hint/wakeup 的匹配规则、取消优先级，以及 wakeupToLRQCancel 被裁剪是否影响上层义务
  - id: FC-PERF
    statement: 39 个 perf 计数器按定义累计对应事件，io_perf_0..38_value[5:0] 与真实事件计数一致
    precondition: 合法激励产生可计数事件；io_perf_0..26 来自 LoadQueue perf 0..26，27..38 来自 StoreQueue perf 0..11；每个输出经顶层两级无 reset 寄存器（LsqWrapper.sv:1427-1504），故相对子模块计数晚 2 拍且 reset 不自动清零历史流水
    observation: 在每拍采样 io_perf_0..38_value[5:0] 并与按 2 拍流水对齐的独立事件计数对照；当前无事件定义来源
    timing: 相对子模块 perf 值固定 2 拍寄存延迟；reset 不清流水，初始未知/需有效拍覆盖
    source: LsqWrapper/LsqWrapper.sv#1079-1117,LsqWrapper/LsqWrapper.sv#1427-1504
    basis: open
    next_action: 向设计 owner 取得 39 个 perf 事件定义、物理/虚拟容量口径及两级流水相位；确认前不得声称 perf 已验证
checkpoints:
  - id: CK-ENQ-GATE
    requirement: FC-ENQ-GATE
    stimulus: 以合法 lane 顺序提交带不同 needAlloc 组合（Load only/Store only/0；双位同时为 1 单列为接口域探针）的 enq 请求，并包含 valid=0 的无效负载
    observation: 在提交拍采样 enq_req/needAlloc，在后续拍采样公开队列状态、指针与对应查询/响应；canAccept/resp/recoverStall 无端口，只能看间接行为
    comparison: 与独立 dispatch 账本比较被接受的队列分配，确认无效负载不改变队列状态；不声称已观察 canAccept
    completion: 每个合法 enq 在有限窗口内使对应分支状态恰好变化一次，无效负载不产生变化；持续无变化按丢失处理并保留 FAIL；不把 canAccept 计为已查
  - id: CK-ALLOC-STATUS
    requirement: FC-ALLOC-STATUS
    stimulus: 在合法分配、执行、完成、恢复流程中驱动状态变化
    observation: 每拍采样 sqEmpty/sqFull/lqDeqPtr/sqDeqPtr/issuePtrExt/toLsqEnqCtrl/rob_mmioBusy；rob_mmioBusy 按 1 拍寄存且无 reset 对齐，lqFull/lqEmpty 等无端口字段不可观察
    comparison: 与独立队列状态模型或明确状态转换对照，检查无幽灵跳变与非法空满；不把未导出状态计为已验证
    completion: 每次分配/完成/恢复后逐拍对齐到公开状态稳定；rob_mmioBusy 按下一拍等于上一拍 OR 检查；复位/释放后不要求立即为 0；未导出状态不计完成
  - id: CK-RAW-QUERY
    requirement: FC-RAW-QUERY
    stimulus: 对已分配 Load 发送 3 路 RAW 查询，包含可冲突与不冲突、背压及 revokeLastCycle/revokeLastLastCycle 场景
    observation: 在 req_valid && req_ready 沿记录查询身份；查询结果只能从 nuke_rollback/mdpTrain/toLsqEnqCtrl 恢复信号与后续行为间接观察，无 raw resp 端口
    comparison: 与独立 RAW 地址/mask/年龄冲突计算及 rollback/mdpTrain 账本比较，检查冲突结果与身份；不把 req_ready 当冲突结果
    completion: 每个已接受查询在有限窗口内产生可归因的可见后果，或由合法负对照证明无冲突无后果；仅 req_ready 或超时不判冲突；raw resp 缺失保持观察缺口
  - id: CK-RAR-QUERY
    requirement: FC-RAR-QUERY
    stimulus: 对已分配 Load 发送 3 路 RAR 查询，包含同 cache line 与 nuke 负对照、revokeLastCycle/revokeLastLastCycle
    observation: 在 req_valid && req_ready 沿记录查询；在 resp_valid 沿采样 resp_nuke（输出无 ready）
    comparison: 与独立 RAR/release/revoke 规则及原 Load 身份比较
    completion: 每个已接受查询在有界窗口内按 resp_valid 收到响应并比较 resp_nuke；响应丢失判 FAIL；revoke 相位未确认前不宣称已关闭
  - id: CK-LDIN
    requirement: FC-LDIN
    stimulus: 按合法 S3 时序向 3 路 Valid-only ldin 提交带完整身份、地址、mask 与 rep_info 的负载（不期望 ready）
    observation: 观察 ldin valid 拍及后续 replay/bypass/uncache/异常/完成输出；replay payload 仅含子集字段
    comparison: 跟踪原 Load 身份并核对后续结果来自同一笔事务；不把未导出 payload 字段纳入证明
    completion: 每个合法 ldin 的后续可见结果在有限窗口内归因到该身份；无可观察结果时按超时/缺口记录；未导出字段不计已验证
  - id: CK-REPLAY-OUT
    requirement: FC-REPLAY-OUT
    stimulus: 产生处于可重放状态的 Load，并对 3 路 replay_ready 施加背压与释放
    observation: 在 replay_valid && replay_ready 沿采样完整 40 字段 payload（entrance/accessType/uop 子集/vaddr/fullva/size/mask/mshrId/replayQueueIdx/forwardDChannel/uncacheReplay/ncReplay）
    comparison: 与已记录的原 Load 身份/可见字段逐项比较，确认不丢不重；未导出字段单列为观察缺口
    completion: 每个可重放 Load 在有限窗口内被握手交付恰好一次，或保持可解释未交付状态；背压解除后必须完成；重复/丢失判 FAIL
  - id: CK-FORWARD
    requirement: FC-FORWARD
    stimulus: 建立真实 STA/STD Store 状态后发送 forward s0Req，配合同拍 s1Req.paddr 与 s1Kill，包含命中/缺地址/缺数据/s1Kill 对照
    observation: 在 s2Resp_valid 沿采样 forwardMask/forwardData 逐字节/forwardInvalid/matchInvalid/addrInvalid/dataInvalid（valid+sqIdx 双 flag）
    comparison: 与独立 PA 字节窗口和年龄顺序比较；s1Kill 后不得出现未授权响应
    completion: 每个 s2Resp 必须对应此前合法 s0Req/s1Req 配对；在有限窗口内核对命中/无效结果；s1Kill 后无未授权响应；相位确认后响应丢失判 FAIL
  - id: CK-BYPASS
    requirement: FC-BYPASS
    stimulus: 产生 NC/MMIO Load 并按合法 uncache 流程返回响应，配合 3 路 bypass s0Req 查询
    observation: 在 s1Resp_valid/s2Resp_valid 沿采样 paddr/data[127:0]/nderr/derr
    comparison: 与对应原 Load 的独立期望数据/错误及 lqIdx 身份比较
    completion: 每个合法 bypass s0Req 在有界窗口内产生 s1Resp/s2Resp（相位按确认后规则）；逐 lane 对应、不串 lane；响应丢失判 FAIL
  - id: CK-LRQ-ALLOC
    requirement: FC-LRQ-ALLOC
    stimulus: 合法分配 Load 并观察 LRQ 分配索引及 credit 更新
    observation: 每拍采样 lrqAllocIndex[5:0] 与 lrqCreditUpdate 的 returned[1:0]/snapshot_valid/snapshot_bits[5:0]/borrowAllowed
    comparison: 与独立 LRQ credit 账本比较
    completion: 逐拍记录分配/credit 账本直到无未偿分配；比较器需以错误算法和成对控制自检；精确规则确认前不得宣称已检查
  - id: CK-STA
    requirement: FC-STA
    stimulus: 向 2 路 Valid-only storeAddrIn 提交合法 Store 地址，按前拍同 lane 配对驱动无 valid 的 storeAddrInRe，并通过 unalignQueueReq 施加背压与接受
    observation: 在 storeAddrIn.valid、storeAddrInRe 配对拍及 unalignQueueReq valid && ready 沿采样字段，并跟踪后续 Store 状态
    comparison: 与独立 Store 地址/代账本和未对齐队列接受规则比较；不把 STA 低 6 位直接当唯一身份
    completion: 每笔 Store 的 STA/S2/UQ 身份一致且仅接受一次；未握手请求不写入；后续 Store 状态可归因；配对规则确认前按可见字段与外部账本核对
  - id: CK-STD
    requirement: FC-STD
    stimulus: 向 2 路 Valid-only storeDataIn 提交与在途 Store 双 flag sqIdx 一致的数据
    observation: 观察后续 sbuffer/forward 使用的数据与 Store 完成行为
    comparison: 与输入 Store 字节及 sqIdx 双 flag 身份逐项比较，确认无串扰
    completion: 每个合法 STD 的数据在后续可见消费点（sbuffer/forward）体现且不串扰；有限窗口内未被消费时记录缺口
  - id: CK-SBUF
    requirement: FC-SBUF
    stimulus: 使已执行 Store 产生 sbuffer 请求并施加 ready 背压；驱动外部 flushSbuffer.empty 与观察 flushSbuffer.valid/force_write
    observation: 在 sbuffer_req valid && ready 沿采样 vaddr/data/mask/addr/wline 及控制信号；注意 flushSbuffer.valid 为输出、empty 为输入
    comparison: 与原 Store 独立字节/地址账本比较，检查握手完成与 flush/force_write 一致性
    completion: 每个已提交 Store 的 sbuffer 请求在有界窗口内握手交付恰好一次（背压解除后完成）；flush/force_write 按确认后规则核对；丢失/重复判 FAIL
  - id: CK-MDP
    requirement: FC-MDP
    stimulus: 构造真实触发 mdpTrain 的 Store/Load 冲突场景及无冲突对照
    observation: 在 mdpTrain_valid 沿采样 ftqIdx_value/ftqOffset/isRVC/stFtqIdx_value/stFtqOffset/stIsRVC（无 flag/robIdx/level）
    comparison: 与原 Load/Store 的可见 FTQ/RVC 身份及独立触发规则比较；裁剪字段单列不声称已查
    completion: 真实触发条件下 mdpTrain 在有限窗口内产生且字段匹配；无触发条件不得出现；裁剪字段保持缺口
  - id: CK-UC-REQ
    requirement: FC-UC-REQ
    stimulus: 使 Load/Store 两分支分别产生真实 uncache 请求，覆盖竞争、同 ROB 平局、串行等待、uncacheOutstanding+NC、idResp 与 resp 不同拍/不同 is2lq 回包
    observation: 在 uncache_req valid && ready 沿记录完整请求；在 idResp.valid/resp.valid 沿记录各自字段与 is2lq；观察 busy 期间 req.valid=0、仅 resp 解除、同身份平局选 Store；注意 Store 子块只保留 valid/is2lq
    comparison: 用独立事务账本按 robIdx/mid/sid 匹配请求与响应，检查唯一应答、无串单、方向正确与 pendingstate 时序；Store 响应字段裁剪不计 checked
    completion: 每笔已接受 uncache_req 在有限窗口内收到对应 resp（idResp 不解除等待）；busy 期间 req.valid=0；两分支竞争与平局按年龄/Store 优先核对；未响应按丢失记录；Store 响应字段裁剪不计已查
  - id: CK-UC-MMIO
    requirement: FC-UC-MMIO
    stimulus: 提交合法 MMIO Store 与 CMO 操作并兼容外部 ready 背压与 cmoOpResp 延迟
    observation: 在 mmioStout、cmoOpReq、cmoOpResp 握手沿采样实际导出字段（robIdx/exceptionVec_19_7/debugInfo、opcode/address、denied/corrupt）
    comparison: 与原事务身份和独立协议期望比较；未导出字段不计已查
    completion: 每笔 mmioStout 与 cmoOpReq 在背压解除后有界完成且恰好一次；cmoOpResp 按请求配对；未导出字段保持缺口
  - id: CK-REDIR
    requirement: FC-REDIR
    stimulus: 在有在途事务时施加 brqRedirect，并覆盖已退休 Store 与年轻后缀共存及两分支恢复
    observation: 观察 nuke_rollback/nack_rollback 各自可见字段、toLsqEnqCtrl 恢复信号及后续完成行为
    comparison: 与独立取消/保留规则及可见 rollback 字段比较，确认取消后无幽灵完成、已退休 Store 副作用保留；字段裁剪单列
    completion: redirect 后有限窗口内受影响事务无幽灵完成、恢复指针稳定、已退休 Store 副作用保留；rollback 可见字段逐项匹配；裁剪字段不计已查
  - id: CK-RESET
    requirement: FC-RESET
    stimulus: 在空闲和存在在途事务时施加 reset，随后提交新事务；区分带异步 reset 的寄存器与无 reset 流水（busy/perf 及部分数据通路）
    observation: 复位前后公开输出（含无复位流水的历史保持）、在途事务与外部响应行为
    comparison: 只能在 reset 合同确认后比较终态；当前不得计为已完成检查，且不得要求 reset 拍所有输出立即为 0
    completion: 合同确认前保持 open/INCOMPLETE；确认后覆盖空闲与在途复位及复位后新事务，且按寄存属性判断无复位流水；复位拍不要求输出全 0
  - id: CK-EXC
    requirement: FC-EXC
    stimulus: 构造 Load/Store 正常与异常场景
    observation: 在 ldExceptionInfo_valid/stExceptionInfo_valid 沿采样实际导出字段（Load 10 位/Store 2 位 exceptionVec、vaddr、isHyper、仅 Load 的 gpaddr/isForVSnonLeafPTE）
    comparison: 与原事务身份及独立异常期望的可见字段比较；未导出异常位与 Store GP 字段单列缺口
    completion: 每个异常事务在有限窗口内产生异常输出且可见字段匹配；未导出异常位/Store GP 字段保持缺口；无异常输出不得直接判通过
  - id: CK-HINT-WAKE
    requirement: FC-HINT-WAKE
    stimulus: 对匹配与不匹配的在途 Load 分别注入 release/loadWakeup/l2_hint/tlb_hint/fast_tlb_hint/wakeupToLRQ；wakeupToLRQCancel 无端口不驱动
    observation: 观察 replay/uncache/完成状态变化及误触发；记录 wakeupToLRQCancel 无端口
    comparison: 与独立匹配账本比较，负对照不得解锁无关事务；裁剪的 wakeupToLRQCancel 不声称已查
    completion: 匹配输入在有限窗口内产生允许的进展，不匹配输入不得解锁无关事务；wakeupToLRQCancel 无端口保持缺口；规则确认前不宣称关闭
  - id: CK-PERF
    requirement: FC-PERF
    stimulus: 覆盖产生可计数事件的合法场景
    observation: 逐拍采样 io_perf_0..38_value[5:0]，按顶层固定 2 拍无复位流水对齐 LoadQueue perf0..26 与 StoreQueue perf0..11
    comparison: 与事件定义确认后的独立计数按 2 拍对齐比较；当前定义未确认，不得声称已检查
    completion: 事件定义确认后按 2 拍对齐逐拍比较；当前不得声称已检查；reset 后无复位流水保持历史值
```
