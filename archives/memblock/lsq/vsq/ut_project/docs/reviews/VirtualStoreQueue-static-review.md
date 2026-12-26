
# VirtualStoreQueue 静态候选审查

本文件记录当前阶段对 `ut_project/results/input_inventory.json` 中 3 份已盘点 RTL 的逐文件静态审阅，对照 `ut_project/docs/spec/design/VirtualStoreQueue.md` 的 9 个行为族（G-ADMIT、G-ENDPTR、G-RETIRE、G-PRECOMMIT、G-RELEASE、G-REDIRECT、G-RESET、G-CAPACITY、G-EMPTY）与 17 条 requirements（R-ADMIT-ORDER 至 R-EMPTY）。`UTProject(action="inspect")` 确认本轮 `document_mode=derive`、`documents={}`、3 份 RTL 路径及版本未变；本文件先记录逐文件静态审阅，再在 16-static_bug_validation 阶段复核 8 个候选与当前签名全量 `results/20261225T185108Z-8a4449fa`（34 PASS，requested_seed=606294，functional-coverage.json `coverage=100.0`/`covered=true`，build id `570525f1e14acef6f08cc5873d29b6ffe71ce60906691fc869d55775a6f68fc0`，receipt 签名 `d8957fc71c5571ddac6358101bc15aa6dd6f30c82ad773f73fcc2f724bd14fc2`）的现有用例与源码。因仍无 `confirmed` 独立输入、该 run 的 `receipt.json` 记录 `waveforms={}` 且所有功能用例记录 `waveforms=[]`/`Native DUT produced no waveform; check trace build and registration before simulation`，本轮没有 `rtl` 根因确认所需的同轮波形原件，也不构成完整 DUT 验收结论。

## 审阅范围与依据边界

- 已盘点 RTL：`VirtualStoreQueue/VirtualStoreQueue.sv`（sha256 `4ba84294ca1e9e829f116dc0cff3fa7fbd9c3d3c4a7a5dbfc25920b66935277f`）、`VirtualStoreQueue/VirtualStoreQueue.scala`（`605238785af4f3563847f6be7ce4335e2fbbeb46b71be69ae456a40fe2cb09d3`）、`VirtualStoreQueue/NewStoreQueue.scala`（`4a073d45faa202ca8a608c85de8555b679c6308535c093899322ecdb1cbbdf4d`）。
- 设计规格全部依据仍为 `inferred`/`open`，没有 `confirmed` 独立输入；当前签名全量 `results/20261225T185108Z-8a4449fa` 提供 34 PASS 的现有动态原件，但无失败 nodeid、无原生波形（`waveforms={}`），且 `lifecycle.py` 等推断账本与 DUT 一致不能当作独立合同确认；8 个候选复核结果为 2 项 `out-of-domain`、6 项 `unconfirmed`、0 项 `ruled-out`、0 项 `rtl`。
- Scala、父实例与生成的 SV 存在接口版本差异（`io.enq.canAccept`、`io.enq.resp`、`reqStartPtr`、`uopIdx`、`debugUop`、`deqCount` 与 `XSError`），不互相冒充已确认合同，两侧证据保留。

## 逐源审阅

### VirtualStoreQueue/VirtualStoreQueue.scala

已逐行阅读全部 429 行并对照设计规格核对控制、状态、位宽与时序：

- 参数与类型（43-121）：`Size = PhysicalQueueSize * Multiple = 128`、`EnqLength = 8`、`CommitWidth = 8`、`SnapshotInterval = 1` 受 `require(SnapshotInterval == 1)` 约束（54-55）；虚拟指针为 1-bit flag + 7-bit value，快照条目 `entryEndSqIdx` 为 8-bit 物理指针；`getEntryEndSqIdx` 在 SnapshotInterval=1 时退化为直接索引 `snapshotQueue(entryPtr.value)`（105-121），未发现额外的跨快照加法路径。
- 状态与存储（90-102）：`dataEntries`、`snapshotQueue` 为无初值 Reg；`ctrlEntries.allocated`、`enqPtrVec`、`deqPtrVec`、`preCommitPtr`、`allowEnqueue`、`state`、`physicalQueueEnqPtr` 有初值；`needCancel`、`retireVec`、`retireCarryVec` 为 Wire。`enqPtrVec/deqPtrVec` 初值为 0..7 而不是全 0（93-94），对应每 lane 保持 head 加 lane 偏移的语义，SV 复位值一致（14595-14626）。
- 入队与快照（151-197）：`allocatedPtrVec` 按前序 lane 的 `valid && needAlloc` PopCount 计算压紧位置；`canEnqueue` 依赖 `io.enq.canAccept`（154），`enqSet` 以 `!io.redirect.valid` 抑制（164）；`enqSet` 写 `ctrlEntries.allocated`、`dataEntries.robIdx/reqNum` 与 `snapshotQueue.entryEndSqIdx`（168-189）；`deqCancel || needCancel(i)` 清分配位（165-172）。SV 中 `canAccept` 被 `allowEnqueue` 取代且无 `resp/reqStartPtr/uopIdx`，属接口版本差异，不作为本层输入契约。
- 尾指针与容量（199-215）：`physicalQueueEnqPtr` 在 `io.toPhysicalQueue.redirectPtr.valid` 时优先、否则取最后被接受 lane 的 `reqEndPtr.sqIdx`（202-211），与 SV 15910-15964 的选择树一致；`allowEnqueue := enqPtrVec.head >= deqPtrVec.head && state === idle`（215）使用完整 8-bit 循环指针比较，满/跨圈边界仍属推断。
- 取消与恢复（218-252, 337-388）：`needCancelReg`、`cancelCount`、`needCancelRegValid` 与 `enqPtrVecNext` 的回退/前进分支（218-234）在 SV 14401-14437、15803-15809 有对应实现；`redirectLastValidPtr` 使用 `enqPtrVec.head - (cancelCount + 1)`（231-232），SV 仅保留其 7-bit `value`（14330-14332）用于快照索引，flag 不参与索引；`redirectReg.valid` 由 `RegNext(io.redirect.valid) && idle || walk` 形成（143-145），`robHeadPtr` 仅在 idle 更新（139）；恢复流水 P0-P4 与 `sqRecoverStall` 表达式见 345-382；`preCommitRelease` 以 `deqPtr >= getEntryEndSqIdx(ptr) && allocated` 组合产生（384-388）。
- 退休与预提交（254-335）：`retireCarryVec` 前缀链、`retireVec` 寄存、`deqPtrVec` 按 PopCount 推进、`retireReqNumVec/Reg` 按 `numLsElem` 求和；`preCommitMoveValid` 比较 robIdx 的 flag/value/isFormer 与 allocated（288）；`preCommitPtrNext` 的 redirect/move/追赶/保持优先级（290-301）；`preCommitValid` 与 `physicalQueuePreCommitPtr/headRobIdx` 捕获（332-335, 378）；`headRobIdx` 无 valid 且未复位。Scala 中的 `XSError` 断言（303-308, 326-329, 405-408）不在 SV 中保留，不能当作已启用检查。
- 静态疑点映射：见 S-ADMIT-REDIRECT-1、S-RELEASE-LEVEL-1、S-RESET-RETIRED-1、S-RESET-PRECOMMIT-1、S-REDIRECT-STALL-1、S-ROBHEAD-HOLD-1、S-EMPTY-VIRTUAL-1、S-HEADROBIDX-NOVALID-1；其余分支未发现明确的位宽或状态机错误，但缺少独立依据与合同确认。

### VirtualStoreQueue/NewStoreQueue.scala

本文件是父级 `StoreQueue` 与 `PhysicalStoreQueue` 实现，不属于本 DUT 功能通过范围，只用于核对真实接口与消费者假设：

- `SqPtr`（34-74）：`needFlush` 定义为 `redirect.valid && isNotBefore(this, redirect.bits)`（46-48），`isRotateBy` 为 flag 异或加 operation_value 相等（63）；`MultiFlagCircularQueuePtr` 与 `RobPtr.isBeforeSlot/needFlush` 的定义不在本工作区，虚拟队列 `needCancel` 的 level/isFormer 精确边界仍为 `open`。
- 父实例与参数（2199-2208）：`StoreQueue` 以 `StoreQueuePhysicalSize`、`StoreQueueMultiple`、`StoreQueueSnapshotInterval` 实例化 `VirtualStoreQueue`；参数数值仅由工程内部计划线索推断，未独立确认。
- 真实连接（2211-2245）：`redirect/fromRob/enq` 直连（2233-2235）；`toPhysicalQueue` 接 `physicalQueue.io.fromVirtualStoreQueue`（2238）；`fromPhysicalQueue.deqPtr := physicalQueue.io.sqDeqPtr`（2240）；`fromPhysicalQueue.deqCount := physicalQueue.io.sqDeq`（2241）在当前 SV 无对应端口；`redirectPtr` 与 `sqRecoverStall` 送 `toLsqEnqCtrl`（2243-2245）；`io.sqEmpty := virtualStoreQueue.io.empty && physicalQueue.io.empty`（2220）说明 VSQ 的 `empty` 只是上层空判定的一半。
- 消费者观察（1095, 1122, 1142, 1705-1707, 2066-2067, 2107）：`headRobIdx` 在 uncache 请求、writeback 与 exceptionInfo 中被直接使用且没有 VSQ 随附 valid；`redirectPtr/preCommitPtr/retiredPtr` 先经 `GatedRegNext` 寄存（1705-1707）；commit 条件以 `commitPtrExt(i).isBefore(preCommitPtr.bits) && preCommitPtr.valid` 或 `isBefore(retiredPtr)` 判定（2066-2067）；`io.empty` 同时比较 `virtualStoreQueueRetiredPtr`（2107）。这些是跨层消费者合同线索，不并入单 DUT 功能比较。
- 静态疑点映射：S-HEADROBIDX-NOVALID-1、S-EMPTY-VIRTUAL-1、S-REDIRECT-STALL-1 的消费者影响引用上述位置；`deqCount` 缺失与上层 `XSError` 未保留继续记录为 open/观察缺口。

### VirtualStoreQueue/VirtualStoreQueue.sv

已按区域阅读生成的 17709 行真实 RTL，并核对端口、寄存器归类、位宽与组合/时序路径：

- 端口与规模（46-151）：85 个输入、19 个输出；虚拟指针为 `{flag, value[6:0]}`，物理指针为 `{first_flag, second_flag, value[5:0]}`；无 `canAccept`、`enq.resp`、`deqCount`、`uopIdx`、`debugUop` 端口，无 `XSError/assert`（搜索无匹配）。
- 寄存块边界（5999-14392 与 14465-16110）：无复位同步块包含 `dataEntries`、`snapshotQueue`、`robHeadPtr`（14318-14322）、`redirectReg_valid_REG/redirectReg_bits_r_*`（14323-14329）、`retireReqNumVec_r*`、`retireReqNumReg`、`retireValidReg`（14333-14366）、`preCommitValid_REG`（14367-14369）、`physicalQueuePreCommitPtr` 与 `headRobIdx_r`（14370-14376）、`toPhysicalQueueRedirectPtr`（14378-14391）；异步复位块（14466-14776）清除 `ctrlEntries.allocated`、`enqPtrVec/deqPtrVec`（0..7）、`preCommitPtr`、`allowEnqueue=1`、`state=idle`、`physicalQueueEnqPtr`、`needCancelReg`、`needCancelRegValid`、`retireVec`、`toPhysicalQueueRetirePtr`、`redirectLastValidPtrValid`、`toPhysicalQueueRedirectValid`，与设计规格 2.3/5.5 记录的混合复位范围一致。
- 入队与分配（1237-1308, 14778-...）：`canEnqueue_x = valid && needAlloc && allowEnqueue`（1276-1284），`enqOH` 按 `allocatedPtrVec` 与槽号相等生成，`enqSet_i` 含 `~io_redirect_valid`（1293-1295, 1317-1319 等）；`ctrlEntries_*_allocated` 以 `enqSet | ~(deqCancel terms | needCancel) & allocated` 更新（14778-14785）；`dataEntries` 与 `snapshotQueue` 写入受对应 `enqSet_i` 保护（6000-6061 等）。未发现写入槽位索引与 lane 压紧算式的位宽错误。
- 退出/分配清理（5369-5408）：`retireCarryVec_0..7` 的前缀链与 `preCommitRelease_i` 旁路同 Scala 263-271；`dataEntries[deqPtrVec].robIdx.isBeforeSlot(robHeadPtr) && allocated` 的比较表达式 5369-5407 与 `headIsRetired` 14438-14440 一致；循环指针比较以 `flag XOR flag XOR (value 比较)` 实现（如 5369-5371, 15892-15893, 15898），8-bit 物理指针以 `first_flag XOR 端 first_flag XOR ({second,value} 比较)` 实现（5833-5864），符合 128 槽/256 物理空间的半圈比较形式。
- 退休输出（5428-5431, 14333-14366, 17688-17693）：`_toPhysicalQueueRetirePtrNext_new_ptr_T_2 = {toPhysicalQueueRetirePtr} + (retireValidReg ? retireReqNumReg[7:0] : 0)`；`retireReqNumReg` 虽为 11 bit，但 8 个 5-bit `numLsElem` 最大和为 248，低 8 位足够，未发现溢出宽度问题；寄存链相位与 Scala 317-335 一致。
- 预提交与尾指针（5422-5424, 14367-14376, 15882-15964, 17682-17702）：`preCommitMoveValid` 比较 robIdx 全字段与 allocated；`preCommitPtrNext` 的 redirect/move/追赶/保持分支与 Scala 290-301 对应（15882-15896）；`physicalQueueEnqPtr` 先判 `toPhysicalQueueRedirectValid` 再判 `canEnqueue` 与 `~io_redirect_valid`，并按最高被接受 lane 选择 end（15910-15964）；`preCommitPtr.valid = preCommitValid_REG & ~redirectReg_valid`（17682），`headRobIdx` 只在 `preCommitMoveValid` 边沿更新（14370-14376）。
- 重定向与恢复（1229, 1300-1308, 14330-14332, 14378-14391, 15900-15909, 17703-17705）：`redirectReg_valid = redirectReg_valid_REG & ~|state | state==walk`（1229）；`needCancel_x` 逐槽以 `redirectReg_valid & level/isFormer/robIdx 比较 & allocated` 生成（1300-1308）；`needCancelRegValid` 驱动 `enqPtrVec` 回退与 `redirectLastValidPtr` 捕获（14330-14332, 15803-15809）；`redirectLastValidPtrValid` 后选择 `getEntryEndSqIdx(redirectLastValidPtr)` 或 `retirePtrNext`（14378-14391）；`state` 的 idle/release/walk 转移见 15900-15909；`sqRecoverStall` 为 `(|state) | needCancelRegValid | redirectLastValidPtrValid | toPhysicalQueueRedirectValid`（17703-17705），不含单独 `redirectReg.valid`。
- `empty`（1234-1236, 17706-17707）：比较 `{deqPtrVec_0_flag, deqPtrVec_0_value}` 与 `{enqPtrVec_0_flag, enqPtrVec_0_value}` 的完整 8 bit；异步复位后两者均为 0，故 `empty=1`。

## 行为族与 17 条 requirements 静态核对

| 行为族 | 要求 | 静态核对结论（动态复核状态见 candidates） |
|---|---|---|
| G-ADMIT | R-ADMIT-ORDER | lane 压紧算式 1251-1292 与 SV 14778 分配更新可对应；无位宽错误证据 |
| G-ADMIT | R-ADMIT-SNAPSHOT | `dataEntries`/`snapshotQueue` 写入受 `enqSet_i` 保护，字段宽度与端口一致 |
| G-ADMIT | R-ADMIT-REDIRECT-GUARD | 候选 S-ADMIT-REDIRECT-1 |
| G-ENDPTR | R-ENDPTR-SNAPSHOT | `snapshotQueue` 写入与直接索引读取 5831-5864/5433-5819 对应；独立合同待确认 |
| G-ENDPTR | R-ENDPTR-TAIL | 优先级与末 lane 选择 15910-15964 对应 Scala 199-211；无动态确认 |
| G-RETIRE | R-RETIRE-PREFIX | 前缀链 5369-5408 与 Scala 263-271 对应；候选 S-ROBHEAD-HOLD-1 涉及 head 冻结 |
| G-RETIRE | R-RETIRE-ADVANCE | `retireReqNumVec/Reg` 与 `retiredPtr` 加法 5428-5431/14333-14366 对应；低 8 位宽度核对安全 |
| G-PRECOMMIT | R-PRECOMMIT-MATCH | robIdx 全字段与 allocated 比较 5422-5424 对应 Scala 288 |
| G-PRECOMMIT | R-PRECOMMIT-STATE | 更新优先级 15882-15896 与 valid 17682 对应；候选 S-RESET-PRECOMMIT-1、S-HEADROBIDX-NOVALID-1 |
| G-RELEASE | R-RELEASE | 组合比较 5833-5864 与缺失 `deqCount` 的父连接 2241 冲突；候选 S-RELEASE-LEVEL-1 |
| G-REDIRECT | R-REDIRECT-CAPTURE | 锁存、needCancel 回退路径 1300-1308/14330-14332/15803-15809 已核对；相位与 level 边界 open |
| G-REDIRECT | R-REDIRECT-RECOVER | 恢复选择、stall 与状态机 14378-14391/15900-15909/17703-17705；候选 S-REDIRECT-STALL-1、S-ROBHEAD-HOLD-1 |
| G-RESET | R-RESET-ASYNC | 异步清零集合 14466-14776 已核对；候选 S-RESET-RETIRED-1、S-RESET-PRECOMMIT-1 |
| G-RESET | R-RESET-CONVERGE | 同步块寄存器不在复位分支 5999-14392；候选同上，旧 payload 不比较 |
| G-CAPACITY | R-CAPACITY-BOUNDS | 128 槽/64 项多 flag 指针宽度与循环比较 15898/5833-5864 核对；无明确缺陷证据 |
| G-CAPACITY | R-CAPACITY-DOMAIN | SV 无公开 canAccept/ready/resp/deqCount；保持 open，不能由端口现状关闭 |
| G-EMPTY | R-EMPTY | 完整 8-bit 头尾相等比较 17706-17707；候选 S-EMPTY-VIRTUAL-1 |

## 动态复核结论与后续实验

对当前签名全量 `results/20261225T185108Z-8a4449fa`（34 PASS，seed 606294，功能覆盖 100.0%，RTL sha256 与本次盘点一致）的现有用例、回执与源码逐项复核后，8 个候选均不能升为 `rtl`（无 failed nodeid、无同轮原生波形、无 `confirmed` 独立要求），结论为 2 项 `out-of-domain` 与 6 项 `unconfirmed`；本轮不新增全量仿真，所有证据边界与下一实验如下：

- S-ADMIT-REDIRECT-1（`out-of-domain`）：RTL 静态机制（1293-1295 以 `~io_redirect_valid` 抑制 `enqSet` 而 14401-14409/15802-15809 仍推进 `enqPtrVec`）成立；同拍 raw redirect+dispatch 属推断合法 producer 域外（设计规格 §3/§5.9，verification S-CAPACITY-DOMAIN-OUT-OF-DOMAIN；R-ADMIT-REDIRECT-GUARD open），当前全量无该同拍合法用例。承接上游 ROB producer/LsqEnqCtrl；若负责人确认同拍合法，再做 dispatch-only 成对控制与公开输出/波形比较。
- S-RELEASE-LEVEL-1（`unconfirmed`）：`tests/test_functional_refine.py::test_refine_release_deq_ptr_boundaries` PASS 覆盖 deqPtr 低于/到达/越过 end 与 8-slot 窗口，与推断电平账本一致；缺独立 PSQ 消费/deqCount 合同（R-RELEASE open；SV 无 `deqCount` 而父级 2241 连接 `sqDeq`）。下一实验在合同确认后以独立物理前缀账本比较公开后果与父级连接。
- S-RESET-RETIRED-1 / S-RESET-PRECOMMIT-1（`unconfirmed`）：现有复位用例 `tests/test_api_scenarios.py::test_reset_async_idle_clears_public_outputs_and_holds`、`tests/test_api_scenarios.py::test_reset_async_active_clears_and_accepts_new_dispatch`、`tests/test_functional_refine.py::test_refine_reset_async_recovering_and_new_txn` 均在 reset-high 时钟边沿后采样，只证明收敛 `retiredPtr=0`、`preCommitPtr.valid=0`；未覆盖无时钟沿断言瞬间旧同步寄存器残留窗口，且 R-RESET-ASYNC inferred/R-RESET-CONVERGE open/O-RETIREDPTR 未比较该窗口。下一实验需负责人确认复位合同后补断言瞬间定向采样与独立期望。
- S-REDIRECT-STALL-1（`unconfirmed`）：`tests/test_functional_refine.py::test_refine_redirect_capture_level_boundaries` PASS 已按推断账本比较 idle redirect 后快照 `sq_recover_stall=0`、后续 `stall=1`；但未覆盖上游依据公共 P0 `stall=0` 发射 dispatch 的竞争，且 LsqEnqCtrl/stall 相位合同 open。下一实验在合同确认后补 P0 dispatch 成对控制与独立账本比较。
- S-ROBHEAD-HOLD-1（`unconfirmed`）：`tests/test_functional_refine.py::test_refine_redirect_recover_head_retired` PASS 覆盖 head retired 的 release→walk，但恢复期未推进 `robHeadPtr`；R-REDIRECT-RECOVER/R-RETIRE-PREFIX 的恢复期 head 语义 open。下一实验在确认合同后构造恢复期合法推进 `io_fromRob_robHeadPtr` 并逐拍比较公开 retired/preCommit/redirect/empty。
- S-EMPTY-VIRTUAL-1（`unconfirmed`）：`tests/test_scenario_templates.py::test_template_s_capacity_bounds_virtual`、`tests/test_scenario_templates.py::test_template_s_retire_advance_wrap` PASS 已观察 deqPtr 停在 0 且物理 end 未达时，虚拟槽全部退休后 `retired_ptr=0x80`、`empty=1`；是否应包含物理在途/预提交未释放条目为 O-EMPTY open。下一实验在负责人确认范围后补保留物理在途 flow 的配对比较。
- S-HEADROBIDX-NOVALID-1（`out-of-domain`）：现有 preCommit 用例 `tests/test_functional_refine.py::test_refine_precommit_state_mask_redirect`、`tests/test_scenario_templates.py::test_template_s_precommit_match_equal`、`tests/test_scenario_templates.py::test_template_s_precommit_match_mismatch` 仅在 `preCommitPtr.valid=1` 比较 `headRobIdx`；无 valid 的消费风险位于父级 NewStoreQueue.scala 1095/1122/1142/2066-2067，属父级消费者合同/O-HEADROBIDX（设计规格 §3 下游），承接父级 StoreQueue/PhysicalStoreQueue 与设计负责人；本层首次许可前窗口保持 don't-care。

## 未确认与残余

- 缺少独立设计规格与接口合同，所有期望仍为 `inferred`/`open`；Scala 与当前 SV 的接口版本差异（`canAccept`、`resp`、`reqStartPtr`、`uopIdx`、`debugUop`、`deqCount`、`XSError`）保留两侧证据，不以 SV 现状裁剪要求；没有 `confirmed` 独立输入，不能把“推断 oracle 与 DUT 一致”当作独立合同确认。
- 本阶段的动态复核只复用当前签名全量 `results/20261225T185108Z-8a4449fa`（34 PASS；功能覆盖 100.0%）与既有测试/源码，不新增仿真；该 run 无原生波形（`receipt.json` 的 `waveforms={}`，功能用例记录 `waveforms=[]` 及 `Native DUT produced no waveform; check trace build and registration before simulation`），因此没有可用于 `rtl` 根因确认的同轮波形原件，所有候选保持非 `rtl`。
- 6 项 `unconfirmed` 的缺失证据与下一实验见 candidates 与正文；2 项 `out-of-domain` 的承接范围见上。需要负责人提供：参数确认、复位断言/收敛窗口、redirect/level 与 PSQ `deqPtr/deqCount` 合同、父级组合语义；收到前相关候选维持非 `rtl`，本文件不构成完整 DUT 验收结论。

```yaml
kind: static_review
dut: VirtualStoreQueue
sources:
  - path: VirtualStoreQueue/VirtualStoreQueue.scala
    review: "已逐行审阅 429 行，核对参数 128 槽与 SnapshotInterval=1 约束、8 lane 压紧与 enqSet 写入、snapshot/dataEntries 字段、physicalQueueEnqPtr 优先级、allowEnqueue、needCancel 与 enqPtrVec 回退、idle/release/walk 状态机、retireCarry 前缀链与 retireReqNum 求和、preCommitPtr 更新与 valid 捕获、redirect P0-P4 与 sqRecoverStall、preCommitRelease，以及未在 SV 保留的 XSError；接口差异 canAccept/resp/reqStartPtr/uopIdx/debugUop 保留两侧证据。"
  - path: VirtualStoreQueue/NewStoreQueue.scala
    review: "已审阅 SqPtr needFlush/isRotateBy 定义 34-74、PhysicalStoreQueue 对 redirectPtr/preCommitPtr/retiredPtr/headRobIdx 的消费 1095/1122/1142/1705-1707/2066-2067/2107、父级 StoreQueue 实例化与连线 2200-2208/2220-2245；确认 fromPhysicalQueue.deqCount 在 2241 被连接但当前 SV 无端口，sqRecoverStall/redirectPtr 送 LsqEnqCtrl，io.empty 为上层组合的一半；父级不在单 DUT 范围。"
  - path: VirtualStoreQueue/VirtualStoreQueue.sv
    review: "已按区域审阅生成的 17709 行 RTL，核对 85 输入 19 输出端口、无复位同步块 5999-14392 与异步复位块 14465-14776 的寄存器集合、enqOH/enqSet 与分配更新 1251-1308/14778、retireCarry 5369-5408、preCommitRelease 5833-5864、preCommit 5422-5424/15882-15896、physicalQueueEnqPtr 15910-15964、redirectLastValidPtr 14330-14332、状态机 15900-15909、sqRecoverStall 17703-17705 与 empty 17706-17707；循环指针比较和 8-bit 宽度核对未发现明确位宽错误，SV 无 XSError/assert，静态疑点见 candidates。"
candidates:
- id: S-ADMIT-REDIRECT-1
  source: VirtualStoreQueue/VirtualStoreQueue.sv
  line: 14401
  hypothesis: 当 raw io_redirect_valid=1 且 dispatch 同拍存在 valid&&needAlloc lane 且 allowEnqueue=1 时，enqSet 因 1293-1295 的 ~io_redirect_valid
    抑制而不写 dataEntries/snapshotQueue/allocated，但 enqPtrVecNext 仍通过 14401-14409 的 _GEN_53 加 enqNumber 并在 15803-15809 更新，导致虚拟尾指针越过未分配槽位，后续
    retire/preCommit/empty 可能把未分配槽当作在途条目。
  status: out-of-domain
  evidence: 静态机制在 RTL 中成立：enqSet 在 1293-1295 受 ~io_redirect_valid 抑制，而 enqPtrVecNext 在 14401-14409 按 enqNumber 求和并在 15802-15809
    更新；但同拍 raw redirect+dispatch 不属于当前推断合法 producer 域（设计规格 §3/§5.9；verification S-CAPACITY-DOMAIN-OUT-OF-DOMAIN；R-ADMIT-REDIRECT-GUARD
    与 S-ADMIT-REDIRECT-GUARD 保持 open/deferred，尚无 confirmed 独立输入）。当前签名全量 results/20261225T185108Z-8a4449fa（34 PASS）无该同拍合法用例（env
    仅在推断合法域内驱动，不生成非法同拍探针），故本层不作 PASS/FAIL 判定，承接方为上游 ROB producer/LsqEnqCtrl 确认合法域与避免同拍责任。若负责人确认同拍合法或给出期望行为，下一实验为成对 legal dispatch-only
    控制 + 同拍记录并比较公开 physicalQueueEnqPtr/empty/redirectPtr 与独立账本。
- id: S-RELEASE-LEVEL-1
  source: VirtualStoreQueue/VirtualStoreQueue.sv
  line: 5833
  hypothesis: preCommitRelease_0..7 在 5833-5864 以当前寄存器状态的组合电平比较 deqPtr 与 entryEndSqIdx 并门控 allocated，不消费任何 deqCount 脉冲；若 PSQ
    将 deqPtr 保持或存在未消费边界，可能提前或重复清除分配位，反之缺失 deqCount 端口可能丢失真实消费事件，父级 2241 的 deqCount 连接也无法对应。
  status: unconfirmed
  evidence: 现有签名全量 results/20261225T185108Z-8a4449fa 的 tests/test_functional_refine.py::test_refine_release_deq_ptr_boundaries
    PASS 覆盖 deqPtr 低于/到达/越过 entryEnd（0x04/0x40/0x48/0x09）、8-slot 窗口与保持推进，行为与其推断电平比较账本一致，未见重复清除或提前释放；但该账本依赖同一推断电平规则（lifecycle.py
    _phys_ge），不是独立 PSQ 消费合同。缺失证据：R-RELEASE 仍为 open，当前 SV 无 deqCount 端口而 NewStoreQueue.scala:2241 连接 physicalQueue.io.sqDeq，真实消费脉冲/静态
    deqPtr 等价性与合法物理前缀未确认（O-DEQCOUNT）。下一实验：负责人确认 PSQ 消费/释放合同后，建立独立物理前缀账本并比较公开 retiredPtr/preCommitPtr/empty 与父级连接语义；本轮保持 unconfirmed。
- id: S-RESET-RETIRED-1
  source: VirtualStoreQueue/VirtualStoreQueue.sv
  line: 5428
  hypothesis: 复位断言瞬间 io_toPhysicalQueue_retiredPtr 可能输出旧 retireReqNumReg 而非 0，因为 5428-5431 的 _toPhysicalQueueRetirePtrNext_new_ptr_T_2
    使用未在异步复位块 14466-14776 中的 retireValidReg 与 retireReqNumReg（同步块 14349-14366 赋值）；toPhysicalQueueRetirePtr 在 14771-14773 被异步清零后，若
    retireValidReg 仍为 1 则输出变为 retireReqNumReg[7:0]。
  status: unconfirmed
  evidence: '静态机制仍在：retireValidReg/retireReqNumReg 由无复位同步块 14349-14366 赋值且不在异步复位块 14466-14776 内，5428-5431/17688-17693 组合输出
    retiredPtr = toPhysicalQueueRetirePtr + (retireValidReg ? retireReqNumReg[7:0] : 0)。现有签名全量 results/20261225T185108Z-8a4449fa
    的 tests/test_api_scenarios.py::test_reset_async_idle_clears_public_outputs_and_holds、tests/test_api_scenarios.py::test_reset_async_active_clears_and_accepts_new_dispatch
    与 tests/test_functional_refine.py::test_refine_reset_async_recovering_and_new_txn PASS，但 env.reset() 在置 reset 后先 ClockCycles(1)
    再采样，仅证明时钟边沿后收敛 retiredPtr=0，不覆盖断言瞬间窗口；该 run 无原生波形（cases.json waveforms 为空，receipt waveforms={}）。缺失证据：R-RESET-ASYNC inferred、R-RESET-CONVERGE
    open、O-RETIREDPTR 明确断言瞬间不比较，缺独立复位断言期望。下一实验：负责人确认复位断言/收敛合同后，新增带 retireValidReg=1 前态的无时钟沿断言瞬间定向采样（含独立期望与波形）再判定；保持原始 unconfirmed，不改
    rtl。'
- id: S-RESET-PRECOMMIT-1
  source: VirtualStoreQueue/VirtualStoreQueue.sv
  line: 17682
  hypothesis: 复位断言瞬间 io_toPhysicalQueue_preCommitPtr_valid 可能保持 1，因为 17682 为 preCommitValid_REG & ~redirectReg_valid，而 preCommitValid_REG（14367-14369
    同步块）与 redirectReg_valid_REG（14323 同步块）都不在异步复位块 14466-14776 内；复位清零 state/preCommitPtr 后旧同步寄存器组合仍可能令 valid 为高。
  status: unconfirmed
  evidence: 静态机制仍在：preCommitValid_REG（14367-14369）与 redirectReg_valid_REG（14323）不在异步复位块 14466-14776，17682 为 preCommitValid_REG
    & ~redirectReg_valid。现有签名全量 results/20261225T185108Z-8a4449fa 的 tests/test_api_scenarios.py::test_reset_async_idle_clears_public_outputs_and_holds、tests/test_api_scenarios.py::test_reset_async_active_clears_and_accepts_new_dispatch
    与 tests/test_functional_refine.py::test_refine_reset_async_recovering_and_new_txn PASS，复位后空闲拍比较 precommit_ptr_valid=0，但
    env.reset() 采样发生在 reset-high 时钟边沿之后，未覆盖断言瞬间 valid 可能保持 1 的窗口；该 run 无原生波形（receipt waveforms={}）。缺失证据：R-RESET-ASYNC inferred/R-RESET-CONVERGE
    open，断言瞬间期望 open。下一实验：负责人确认复位合同后，构造 preCommitValid_REG=1 且 redirectReg_valid_REG=0 前态，无时钟沿断言 reset 并用独立期望/波形比较 17682；保持
    unconfirmed。
- id: S-REDIRECT-STALL-1
  source: VirtualStoreQueue/VirtualStoreQueue.sv
  line: 17703
  hypothesis: io_sqRecoverStall 在 17703-17705 为 (|state) | needCancelRegValid | redirectLastValidPtrValid | toPhysicalQueueRedirectValid，不含单独
    redirectReg.valid；当 idle 下收到 io_redirect_valid 且 headIsRetired=0 时 state 保持 idle（15900-15909），下一拍 redirectReg_valid=1（1229）并计算
    needCancel，而 sqRecoverStall 仍为 0，上游若按 stall=0 发射 dispatch 会与内部取消/回退同拍竞争。
  status: unconfirmed
  evidence: 现有签名全量 results/20261225T185108Z-8a4449fa 的 tests/test_functional_refine.py::test_refine_redirect_capture_level_boundaries
    PASS 已按推断账本动态比较 idle redirect 后首个快照 sq_recover_stall=0、redirect_ptr_valid=0，后续拍才变为 stall=1；静态上 redirectReg_valid=1 计算
    needCancel 而 17703-17705 未含 redirectReg.valid 的相位特征与该观察一致。但该测试未构造上游依据公共 stall=0 在 P0 发射 dispatch 的竞争序列，也未证明 phase 合同。缺失证据：R-REDIRECT-CAPTURE/R-REDIRECT-RECOVER
    相位 open、NewStoreQueue.scala:2245 LsqEnqCtrl stall 消费者合同未确认、S-REDIRECT-CAPTURE-SUFFIX 在验证规格 deferred。下一实验：负责人确认 stall 起止相位与上游许可后，构造带
    P0 公共 stall=0 的 dispatch 成对控制，并用独立账本比较公开输出与该接受是否保持；当前保持 unconfirmed，不把竞争探针当作已确认反例。
- id: S-ROBHEAD-HOLD-1
  source: VirtualStoreQueue/VirtualStoreQueue.sv
  line: 14318
  hypothesis: robHeadPtr 只在 ~|state（idle）时从 io_fromRob_robHeadPtr 更新（14318-14322），进入 release/walk 后冻结旧 ROB head；若 redirect
    因 headIsRetired 进入 release 且 ROB head 在恢复期间继续前进，headIsRetired、retireBaseVec 与 preCommitMoveValid 都可能使用过期 robHeadPtr，造成延迟或错误退休/预提交。
  status: unconfirmed
  evidence: 静态实现：robHeadPtr 仅在 ~|state（idle）于 14318-14322 更新。现有签名全量 results/20261225T185108Z-8a4449fa 的 tests/test_functional_refine.py::test_refine_redirect_recover_head_retired
    PASS 覆盖 head retired 的 release→walk 恢复路径，但 robHeadPtr 输入在恢复期保持不变，未覆盖“恢复期间 ROB head 继续前进”的假设触发条件。缺失证据：R-REDIRECT-RECOVER
    与 R-RETIRE-PREFIX 对 recovery 期间 head 关系仍 inferred/open，无独立 ROB head 前进合同（Scala:139 仅说明非 idle 不更新）。下一实验：负责人确认恢复期 ROB head
    语义后，构造已退休未释放头条目使 redirect 进入 release，并在 release/walk 窗口合法推进 io_fromRob_robHeadPtr，逐拍比较独立 ROB 顺序账本与公开 retiredPtr/preCommitPtr/redirectPtr/empty；当前保持
    unconfirmed。
- id: S-EMPTY-VIRTUAL-1
  source: VirtualStoreQueue/VirtualStoreQueue.sv
  line: 17706
  hypothesis: io_empty 仅比较虚拟头尾指针 {deqPtrVec_0_flag, deqPtrVec_0_value} 与 {enqPtrVec_0_flag, enqPtrVec_0_value}（17706-17707），不包含物理在途或已预提交未释放条目；在
    redirect 回退或指针回绕等合法状态下，若上层把这些在途 flow 视为未排空，empty=1 可能过早出现；上层 StoreQueue 在 NewStoreQueue.scala 2220 将其与 physicalQueue.io.empty
    相与，闭合条件需要独立语义。
  status: unconfirmed
  evidence: 现有签名全量 results/20261225T185108Z-8a4449fa 的 tests/test_scenario_templates.py::test_template_s_capacity_bounds_virtual
    与 tests/test_scenario_templates.py::test_template_s_retire_advance_wrap PASS 已动态观察：deqPtr 始终停在 0 且物理 end 未达时，128 个虚拟槽全部退休后
    retired_ptr=0x80 且 empty=1，符合 17706-17707 仅比较完整 8-bit 虚拟头尾。该观察证明虚拟范围行为，但不能确认 empty 是否应包含物理在途/已预提交未释放条目（O-EMPTY open）；父级
    NewStoreQueue.scala:2220 将 VSQ empty 与 physicalQueue.io.empty 相与，上层承接关系未独立确认。缺失证据：R-EMPTY 语义范围 open、无独立 empty 合同。下一实验：负责人确认
    O-EMPTY 范围后，构造保留物理在途/precommit-unreleased flow 而虚拟头尾相等的配对场景，对 io_empty 与父级组合逐拍比较独立账本；当前保持 unconfirmed。
- id: S-HEADROBIDX-NOVALID-1
  source: VirtualStoreQueue/VirtualStoreQueue.sv
  line: 14370
  hypothesis: io_toPhysicalQueue_headRobIdx 只在 preCommitMoveValid 边沿由 dataEntries(preCommitPtr.value).robIdx 捕获（14370-14376），未复位且输出无
    valid（17699-17702）；复位后或首次许可前保持旧值，父级 NewStoreQueue.scala 1095/1122/1142 在不带 VSQ valid 的情况下直接使用该 robIdx，若上层写回/异常有效信号与 preCommit
    相位不严格对齐可能消费过期 ROB 身份。
  status: out-of-domain
  evidence: DUT 侧静态事实保持：headRobIdx 仅在 preCommitMoveValid 由 14370-14376 捕获，未复位且 17699-17702 无 valid；现有签名全量 results/20261225T185108Z-8a4449fa
    的 tests/test_functional_refine.py::test_refine_precommit_state_mask_redirect、tests/test_scenario_templates.py::test_template_s_precommit_match_equal、tests/test_scenario_templates.py::test_template_s_precommit_match_mismatch
    仅在 preCommitPtr.valid=1 相位比较 headRobIdx，首次许可前按 O-HEADROBIDX don't-care 不比较。假设中的消费风险发生在父级 NewStoreQueue.scala:1095/1122/1142/2066-2067
    对 headRobIdx 的直接使用，该组合行为不在单 DUT 范围内（设计规格 §3 下游/出域、§7.1 O-HEADROBIDX 未确认），故承接方为父级 StoreQueue/PhysicalStoreQueue/设计负责人确认消费者
    valid 相位合同；本层不把父级消费可能性计为 DUT 反例，也不声称系统已排除。若负责人要求 DUT 增加 valid 限定或给出父级合同，再立项配对验证。
```
