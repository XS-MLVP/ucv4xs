
# LoadQueueReplay 静态候选审查

## 逐源与待确认事项

本轮按 guide_doc/ut_static_review.md 与 design 规格 ut_project/docs/spec/design/LoadQueueReplay.md，对照 UTProject(action="inspect") 的 5 份已盘点 RTL（LoadQueueReplay/LoadQueueReplay.sv、BitMapFreeList_2.sv、AgeDetector_36.sv、LoadQueueReplay.scala、LoadQueue.scala）逐源审阅控制、状态、位宽与时序，并在此基础上逐候选完成动态复核。

动态复核执行依据与边界：

- 现有已签名全量 results/20261226T013628Z-716e9316（79 PASS / 1 FAIL，FAIL 为 S-S1 定向节点）中直接相关的节点：tests/test_basic_api.py::test_scalar_payload_size_classes[8-4-64] PASS、tests/test_owner_bank_order_hold_templates.py::test_sc_cooldown_threshold PASS、tests/test_reset_capacity_alloc_templates.py::test_sc_reset_idle PASS 与 test_sc_reset_outstanding PASS、tests/test_owner_bank_order_hold_templates.py::test_sc_hold_backpressure_stable PASS。当前全量与定向复现运行 seed 均为 404775、native build 均为 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f。
- 新增定向合法实验 ut_project/tests/test_static_candidates.py（已纳入当前签名全量 results/20261226T013628Z-716e9316 的 79 PASS / 1 FAIL）：tests/test_static_candidates.py::test_static_s1_same_slot_refeed_payload_stable 在当前全量与定向复现 results/20261226T012757Z-6350c408 均为真实 FAIL（checker.LqrCheckerError，cycle 8 lane 0 payload io_replay_0_bits_vaddr changed under backpressure previous=64 current=136）；tests/test_static_candidates.py::test_static_alloc_stale_blocking_not_observable 在当前全量与定向 run results/20261226T012838Z-c6867fd3 PASS（release→retain old cause→reallocate→blocked first enqueue 保持阻塞并在合法 hint 后单次握手释放）。
- 波形观察限制：RunToffee 与 cases.json 报告 waveform_errors "Native DUT produced no waveform; check trace build and registration before simulation"，WaveInfo 对全量节点返回 UT_WAVEFORM_INVALID；当前原生包 GetWaveFormat()='fst' 但 SetWaveform 后无 fst 文件落盘。因此本轮未取得 WaveInfo 波形原件，不伪造 waveform_evidence，也不将任何候选标为 rtl（LRQ-HOLD 等 requirement 仍为 inferred，未获独立文档确认）。

三向核对（规格语义 / 源码读写者 / 实际导出端口，参考 observation-precision 技能）：

- 端口与位宽：导出 top 为 560 端口；allocIndex/schedIndex/replayQueueIdx 为 6-bit，allocated/scheduled/uop 为 36 项（3 bank × 12）；导出 5 个 exceptionVec 位并在入队保存时清零；无 enq_ready。与设计规格 OBS-SCHED/OBS-ENQREADY/OBS-EXCVEC 一致。
- 复位：异步高有效 reset 清 allocated/pending/scheduled/isNC/cause/blocking/strict/missMSHRId/tlbHintId/dataInLastBeatReg/延迟 wakeup valid/coldCounter/specialCounter/specialModeReg；lastRobHeadPtr、lastReplay、creditMessage_*、perf_*、uop/vaddr/vecReplay/blockSqIdx、s1_*_bits_r、s1_replayUop_*_r 不在复位块（对应 OBS-RESET，候选 S-RESET-INIT-5）。
- 选择与时序：s0 按高优先组（C_DM/C_FF/C_UNCACHE）→低组、ldWbPtr 精确→+1..+3 窗口、再按首次分配年龄（3 个 AgeDetector_36 按 bank 映射）选择；s1 保持 uop 与 one-hot，但 vaddr/size/mask/mshrId/cause/vecReplay 组合读取槽位寄存器（候选 S-S1-PAYLOAD-HOLD-6）；s1_can_go 在冷却（coldCounter<12）或 s1 空/握手/flush/redirect 取消时推进（候选 S-COOLDOWN-4）。
- 原因与依赖：C_MA/C_FF/C_TM/C_DM/C_RAR/C_RAW/C_UNCACHE/C_SMF 的解除条件与本地延迟与 Scala 逐项对照一致；l2_hint 首 beat 当拍解除、末 beat 经一级寄存解除；入队当拍 C_FF 使用延迟 data wakeup 或当拍 storeDataWrite。C_MF 域外且源 assert 未保留（S-CMF-ASSERT-3）。
- payload 派生：fullva 零扩展、entrance=高优先(C_DM/C_UNCACHE)?0x02:0x08、instrType=isvec?2:1、forwardDChannel=cause[6]、uncacheReplay=cause[0]、ncReplay=cause[0]&isNC；标量 size=fuOpType[3:1] 而 mask 宽度选择按 fuOpType[2:1]（S-MASK-WIDTH-1，需上游确认合法编码）。
- redirect/释放：needCancel 由当前 io.redirect 与 lastRedirect 的 RobPtr.needFlush 组合；releaseMaskVec 清 allocated/pending/scheduled 但不清 cause/blocking（与 S-ALLOC-BLOCKING-7 有关）；s1_flushed 在下一拍抑制已释放项；FreeList 经 6 项窗口与 refill 回收（域外窗口欠账见 S-FREELIST-UNDERFLOW-8）。
- 观察精度残余：OBS-CAUSE/FULLFWD/VECMETA/UOP/DEBUG/STATS/PERF/SCHED/RESET/ENQREADY/ASSERTS 的未导出/未证明边界沿用设计规格，不在静态阶段关闭；LoadQueue.scala 仅作为上游类型/接线来源，不独立确认本 DUT 行为。

以下为机器可读静态审阅块（sources 一项一份已盘点 RTL，candidates 含唯一 ID、真实行号与可证伪假设）：

```yaml
kind: static_review
dut: "LoadQueueReplay"
candidates:
- id: S-MASK-WIDTH-1
  source: LoadQueueReplay/LoadQueueReplay.sv
  line: 4375
  hypothesis: 标量 replay mask 按 fuOpType[2:1]（2 bit）选择 1/2/4/8 字节掩码，而导出的 size 字段使用 fuOpType[3:1]（3 bit，L23698）；若合法 load 编码存在
    fuOpType[3]=1，则 size 与 mask 的宽度可能不一致。
  status: unconfirmed
  evidence: 静态核对 L4371-L4378（mask 按 fuOpType[2:1] 生成 1/2/4/8 字节）与 L23698（size=fuOpType[3:1]）。现有全量节点 results/20261226T013628Z-716e9316::tests/test_basic_api.py::test_scalar_payload_size_classes[8-4-64] 以 fuOpType=0x8（fuOpType[3]=1）入队并 PASS，实际导出 size=4（16B 类）而 mask 由 scalar_mask(vaddr=0x40, size=4) 计算为 0x0001（仅 1B）。注意 env/transactions.py::scalar_mask 使用 size & 0x3 选择宽度，实际复刻了 RTL 的 fuOpType[2:1] 截断，因此该已通过节点没有独立验证 size>=4 时 mask 的宽度，不能作为反证；genVWmask/LSUOpType 定义不在本轮输入，无法确认 fuOpType[3]=1 是否为合法标量 load 编码或 16B 标量 mask 的独立规则。下一步实验：从上游取得 genVWmask/LSUOpType 合法编码与 mask 公式，明确 16B 标量语义后以独立 mask 规则重跑该参数化节点并做成对控制。
- id: S-INDEX-ALIAS-2
  source: LoadQueueReplay/LoadQueueReplay.sv
  line: 2467
  hypothesis: acceptResult 使用 64 项 _GEN 查 36-bit allocated（L2384-L2448），schedIndex 36..63 在 SV 中映射到 allocated_0，非法索引可能别名到槽
    0 的所有权并接受反馈/释放。
  status: out-of-domain
  evidence: 独立依据：设计规格 ut_project/docs/spec/design/LoadQueueReplay.md 合法输入域表与 LRQ-CAPACITY/OBS-SCHED 明确把 schedIndex 36..63 列为域外，上游 LDU 负责合法槽号 0..35。已核对实际承接：env/transactions.py::EnqRequest.__post_init__ 以 maximum=LOAD_QUEUE_REPLAY_SIZE-1 拒绝 sched_index>35，LqrTransactionLedger.observe 拒绝 replayQueueIdx>=36、未分配槽输出及 alloc 越界槽；checker.py::LqrEnvironmentChecker 本身不检查 schedIndex 范围，范围守卫位于事务 API/独立账本而非 checker。正常激励不使用 36..63，域外状态保持 out-of-domain。
- id: S-CMF-ASSERT-3
  source: LoadQueueReplay/LoadQueueReplay.sv
  line: 7560
  hypothesis: C_MF(12) 分支在 Scala L582-L584 含 assert(false.B) 后清 blocking；生成 SV 无 assert，~(cause_0[12]) 条件使 cause=12 直接走 blocking
    清除路径，域外 C_MF 可能被静默当作可重放而非报错。
  status: out-of-domain
  evidence: 独立依据：设计规格合法输入域表明确 C_MF 不作为普通合法流程（源含 assert(false)/TODO），OBS-ASSERTS 记录生成 SV 无 $error/assert。已核对实际承接：env/transactions.py::_normalize_cause 对 CAUSE_MF(12) 抛 TransactionDomainError，LqrTransactionLedger.observe 在已接受 enq 上检查单 hot cause 并拒绝 cause==CAUSE_MF；正常激励不驱动 cause 12，域外静默路径不作动态验证，由上游 LDU 与设计负责人承接。
- id: S-COOLDOWN-4
  source: LoadQueueReplay/LoadQueueReplay.sv
  line: 13048
  hypothesis: coldCounter 仅在 lastReplay & fire（连续两次握手）时递增，自复位起需连续 13 次握手才达到阈值 12；达到 12 后 4-bit 计数在 12..15 四拍阻止新选择并在 15→0 回绕后恢复，与
    ColdDownCycles=16 的字面周期数可能不同。
  status: ruled-out
  evidence: 静态核对 SV L4367-L4369（coldCounter[3:2]!=3 即 <12）、L13048-L13059 与 Scala L735-L742/L873-L882；Scala 中 ColdDownCycles=16 仅用于 counter 位宽 log2Up(16) 与 assert(ColdDownCycles > ColdDownThreshold)，不是 16 拍冷却时长要求，设计规格 LRQ-COOLDOWN 已定义阈值 12 与 4-bit 计数语义。现有已签名全量 results/20261226T013628Z-716e9316::tests/test_owner_bank_order_hold_templates.py::test_sc_cooldown_threshold PASS，实际断言 5 次握手后 ready=0 两拍打断会清零计数并在恢复后仍需 >=12 次连续握手才出现冷却间隔，冷却窗口内施加非匹配 redirect 后可继续握手，且每次 handshake UID 唯一、已握手 s1 不重复保留；未发现与阈值/清空/打断恢复要求的对立。精确 12/16 相位仍按 RES-TIMING 留作 inferred 残余（缺独立合同与可见波形），不据此宣称 confirmed。
- id: S-RESET-INIT-5
  source: LoadQueueReplay/LoadQueueReplay.sv
  line: 20797
  hypothesis: lastRobHeadPtr、lastReplay、creditMessage_*、perf_*、uop/vaddr/s1 选择位等寄存器不在异步复位块 L10482-L10905 中；复位后首拍 robHeadMoved/borrowAllowed、creditUpdate_*
    输出与 coldCounter 更新依赖未定义初值。
  status: unconfirmed
  evidence: 静态核对复位块 L10482-L10905 与无复位 always 块 L20794-L20842；设计规格 OBS-RESET 明确把 uop/vaddr/creditMessage/perf/lastRobHeadPtr/lastReplay 等未复位寄存器初值列为未定义，测试不得假设 0。现有全量 results/20261226T013628Z-716e9316 中 tests/test_reset_capacity_alloc_templates.py::test_sc_reset_idle 与 test_sc_reset_outstanding PASS：复位断言期间 replay_valid/lqFull/replayAllocate/specialMode 清零、释放后旧 UID 不复现且新 UID 可完成 alloc→enq→fire→release；但未观察或断言 reset 释放首拍 creditUpdate_returned/snapshot_valid/borrowAllowed 与未复位内部寄存器初值。WaveInfo 当前无法取得波形（RunToffee 报 Native DUT produced no waveform，见正文限制），因此缺少 reset 首拍波形证据与独立初值定义；保持 unconfirmed。下一步实验：修复 trace/波形采集后对 test_sc_reset_idle 记录 reset 释放首拍及相邻拍输出，并由设计负责人提供未复位寄存器是否假定 0 的合同；在此之前不将初值观察计为通过。
- id: S-S1-PAYLOAD-HOLD-6
  source: LoadQueueReplay/LoadQueueReplay.sv
  line: 4354
  hypothesis: s1 只寄存 uop 与选择 one-hot（L19935-L20064），vaddr/size/mask/mshrId/cause/vecReplay 等输出字段仍由 s1_oldestSel_*_bits_r 组合读取槽位寄存器（L4329-L4341、L4354-L4366）；若
    s1 背压期间同槽收到 need_rep=1 反馈更新这些寄存器，ready=false 保持期 payload 可能变化。
  status: unconfirmed
  evidence: 静态核对 SV L4311-L4506 与 Scala L744-L870；spec LRQ-HOLD 要求 ready=false 期间同 UID/payload 稳定，反馈合法域只要求 schedIndex 指向当前 UID 所有且已调度槽（scheduled 在 s0 选中时置位）。定向合法实验已执行：tests/test_static_candidates.py::test_static_s1_same_slot_refeed_payload_stable 在 results/20261226T013628Z-716e9316（当前全量）与定向复现 results/20261226T012757Z-6350c408 均为真实 FAIL，checker.LqrCheckerError 报 cycle 8 lane 0 payload io_replay_0_bits_vaddr changed under backpressure previous=64 current=136（前置态为单槽 CAUSE_DR 入队、s1 valid=1 且 ready=0，随后对同槽合法提交 isLoadReplay=1 need_rep=1 refeed 更新 vaddr/cause/pdest，ready 保持 0）。该失败指向 s1 输出字段从槽位寄存器组合读取，同槽反馈在背压保持期改变导出 payload，违反 LRQ-HOLD；但 LRQ-HOLD requirement basis 仍为 inferred，且当前构建无法产生波形（RunToffee waveform_errors 与 WaveInfo UT_WAVEFORM_INVALID），不满足 rtl 所需的 confirmed requirement 与 waveform_evidence，故保留 unconfirmed 并保留真实 FAIL 节点。下一步实验：请设计负责人确认“s1 valid 且 ready=0 期间对同 scheduled 槽的 need_rep=1 反馈”是否属合法上游时序（若合法则按 RTL 依据修复并在修后复跑原节点与 SC-HOLD-BACKPRESSURE-STABLE 对照）；由操作者修复 trace 波形采集后对原节点补采 WaveInfo；另可在同节点前置观测定向补充 completion 反馈场景作为对照。
- id: S-ALLOC-BLOCKING-7
  source: LoadQueueReplay/LoadQueueReplay.scala
  line: 423
  hypothesis: alloc 循环先写 blocking(index):=true.B（L419-L427），随后驻留 cause 更新（L545-L594）在后覆盖；释放未清 blocking 且未清 cause，若释放后保留的旧
    cause 命中驻留分支且旧 blocking=0，则新分配当拍 blocking 可能被覆盖为 0。
  status: ruled-out
  evidence: 静态核对 Scala L419-L427 与 L545-L594、SV L7550-L7591（默认分支 alloc|blocking，cause 分支优先）与 SV L11771 起的 blocking 更新表达式；pending=true 会暂时阻止调度，且 needEnqueue 路径按新 enq cause 重算 blocking，不引用旧 blocking。定向合法实验已执行：tests/test_static_candidates.py::test_static_alloc_stale_blocking_not_observable 在 results/20261226T013628Z-716e9316（当前全量）与定向 run results/20261226T012838Z-c6867fd3 PASS；实验顺序为填满 36 槽→对槽 0 以 C_TM(tlb_id=3) 阻塞→合法慢 TLB hint 解除并握手→completion 反馈释放（旧 cause 保留）→等待真实 FreeList refill 后新 UID 复用槽 0（断言 new_slot==slot 0）→首次入队 C_TM(tlb_id=7) 无 hint，连续 4 拍 ready=1 断言槽 0 从不被选择→匹配慢 hint 后恰好一次握手并正常释放、其余槽 redirect 取消结清。结果证明即使旧 cause 在分配沿走旧分支，pending 遮蔽加首次 enq 重算使阻塞/调度行为正确，未发现可外部观察的 blocking 覆盖缺陷；内部旧 blocking 值仍保留为静态观察但无功能影响。
- id: S-FREELIST-UNDERFLOW-8
  source: LoadQueueReplay/BitMapFreeList_2.sv
  line: 863
  hypothesis: BitMapFreeList_2 未显式用 windowCount 限制 allocateSlot 输出；若 io_allocateCount > windowCount（超出 credit/window 的域外驱动），窗口仍返回
    stale 槽号且 windowCount 3-bit 下溢，可能返回重复或已分配槽。
  status: out-of-domain
  evidence: 独立依据：设计规格合法输入域表规定分配仅在真实容量/credit 允许时驱动（LRQ-ALLOC/LRQ-RECYCLE 与上游 LDU/credit 政策），超窗口 allocateCount 属域外。已核对实际承接：checker.py::LqrEnvironmentChecker 不直接检查 windowCount/allocateCount；env/transactions.py::LqrTransactionLedger.observe 检查 alloc 输出槽在 0..35、非已拥有槽、同拍不重复槽，交易测试通过 tests/_lqr_support.py::fill_slots 的独立 6 项窗口/refill 模型按真实容量合法 pacing 驱动。因此非法 allocateCount>windowCount 的内部下溢未由运行时 checker 断言，保持 out-of-domain，不能声称已动态验证；由上游 credit/permit 逻辑承接。
- id: S-AGEDET-DUP-9
  source: LoadQueueReplay/AgeDetector_36.sv
  line: 242
  hypothesis: AgeDetector 假定同拍 io_enq_0..2 对同一条目至多一个端口有效（ParallelMux sel one-hot）；若同拍多端口入队同一槽（源 XSError 在生成 SV 已删除），年龄矩阵更新可能不符合端口顺序语义。
  status: out-of-domain
  evidence: 独立依据：设计规格合法输入域禁止同拍重复槽/重复 UID 所有（LRQ-ALLOC/LRQ-OWNER 前置条件）；源 XSError L428-L439/L897-L900 未保留在生成 SV（OBS-ASSERTS）。已核对实际承接：env/agent.py::drive_cycle 拒绝同拍重复 alloc/enq lane，LqrTransactionLedger.observe 拒绝同拍多 alloc lane 返回重复槽、重复活动 UID、同拍多 accepted enq lane 指向同一槽；AgeDetector 同拍多端口命中同一槽未由 checker 直接断言，通过合法事务域与上游 LDU 单 owner/互斥分配承接，保持 out-of-domain。
sources:
- path: LoadQueueReplay/LoadQueueReplay.sv
  review: 逐段审阅生成 RTL（23957 行）：模块头 L46-L607（560 端口、6-bit allocIndex/schedIndex/replayQueueIdx、5 个导出 exceptionVec 位、无 enq_ready）；分配/入队接受
    L2300-L2600（acceptResult 用 64 项 _GEN 查 allocated，needEnqueue/completedLoads 不门控 isLoadReplay）；选择与阻塞 L3150-L3569/L3950-L4509（s0
    优先组、ldWbPtr+0..+3 窗口、AgeDetector 银行映射、s1 寄存与 s1_can_go 冷却条件、replay payload 组合读取）；释放/取消 L4750-L4869/L5840-L6019（needCancel
    当前+上一拍 redirect、completedLoads 释放、specialMode/borrowAllowed）；阻塞驻留更新与入队优先级 L7550-L7699；异步复位块 L10482-L10905（allocated/pending/scheduled/isNC/cause/blocking/strict/missMSHRId/tlbHintId/coldCounter/specialCounter
    等清零；lastRobHeadPtr/lastReplay/creditMessage/perf/uop/vaddr/s1 bits 不在复位块）；coldCounter 与 specialCounter 更新 L13046-L13073；s1
    选择位与 uop 锁存 L19935-L20064；perf_0..12 两级寄存 L20850-L21048；子模块实例 L23367-L23639（1×BitMapFreeList_2、3×AgeDetector_36）；输出 assign
    L23640-L23956（size 用 fuOpType[3:1]，mask 标量用 fuOpType[2:1]）。
- path: LoadQueueReplay/BitMapFreeList_2.sv
  review: 完整审阅 1029 行：复位窗口 allocateWindow_0..5=0..5、headPtr/tailPtr=0、windowCount=6、reservedMask=0x3F（L804-L816）；allocateSlot
    按 rank 从窗口读并按 mod-6 回绕（L66-L92、L797-L861）；refill 从 ~reservedMask & io_freeBitmap 取最多 3 个 one-hot 槽（L93-L622），refillReq_0/1/2
    由可用数饱和计数与 windowCount<6/5/4 决定（L623-L625）；写入窗口与 reservedMask 清除已分配位/置位已 refill 位（L818-L981）。未发现超出上游 credit 假设的合法域缺陷；windowCount/allocateCount
    边界候选见 S-FREELIST-UNDERFLOW-8。
- path: LoadQueueReplay/AgeDetector_36.sv
  review: 完整审阅 1241 行：上三角 age_* 矩阵（12×12 去对角下三角，L57-L134）；enq 与 deq 同拍规则：isFlushed(i) 清行、isFlushed(j) 取 thisValid、isEnqueued(i)
    时按 enq 端口先后判定年龄、否则保持（L135-L916，对照 Scala AgeDetector L139-L163 逐项核对）；io_out 用 ready 掩码对每项求最老 one-hot（L1095-L1239，对照 Scala
    getOldest）。除重复入队域外假设外未见控制/位宽偏差；候选见 S-AGEDET-DUP-9。
- path: LoadQueueReplay/LoadQueueReplay.scala
  review: 完整审阅 1369 行：接口与 LrqCreditUpdate（L261-L315，L212-L251 的 LrqCreditManager 未在本 top 实例化）；delayWakeup/loadWakeup 历史与 tlb/l2
    hint 相位（L368-L393）；alloc 与 FreeList 接入（L413-L440）；阻塞原因与 store scoreboard（L447-L622）；s0 选择/窗口/年龄/s1 保持与冷却（L624-L882）；enq
    反馈、cause 依赖与入队快路径（L888-L1028）；redirect/needCancel/release（L1029-L1044）；specialMode 2048 阈值与输出寄存（L1048-L1063）；borrowAllowed/creditMessage（L1065-L1078）；perf
    事件映射与两级寄存（L1250-L1367）。已与生成 SV 关键路径对账；候选见 S-ALLOC-BLOCKING-7 及 SV 侧候选。
- path: LoadQueueReplay/LoadQueue.scala
  review: 完整审阅 363 行：LqPtr 非 2 幂 120 项 addWrapCircles（L39-L57，与 SV L3705-L3737 ldWbPtr+1..+3 回绕逻辑一致）、isRotateBy（L59）、LqEnqIO/LoadQueueTopDownIO（L142-L163）；LoadQueue
    顶层接线（L295-L333）确认 LoadQueueReplay 实际端口、删除/未导出字段边界（storeAddrWakeupCancel/storeDataWakeupCancel/tlbReplayDelayCycleCtrl/debugTopDown
    在父层存在但本导出 top 未保留）与 io.replay 握手连接。该文件为上游/类型来源，不独立确认行为正确性。
```

## 后续实验与动态复核结论

以下区分已执行的动态实验结论与仍需外部条件/设施补齐的下一步，不提出新需求、不把未确认项当作已通过：

1. S-MASK-WIDTH-1（unconfirmed）：现有全量节点 results/20261226T013628Z-716e9316::tests/test_basic_api.py::test_scalar_payload_size_classes[8-4-64] 已给出 fuOpType=0x8 下 size=4、mask=0x0001 的动态观察；但 env/transactions.py::scalar_mask 以 size & 0x3 复刻 RTL 的 fuOpType[2:1] 截断，不能作为独立反证。后续需从上游取得 genVWmask/LSUOpType 定义确认 fuOpType[3]=1 是否为合法标量 load 编码及 16B 标量 mask 规则；若合法，修订独立 mask 预期并重跑该参数化节点（含 bit3=0 对照）。
2. S-COOLDOWN-4（ruled-out）：现有全量节点 results/20261226T013628Z-716e9316::tests/test_owner_bank_order_hold_templates.py::test_sc_cooldown_threshold PASS，已实际验证 5 次握手后 ready=0 打断清零、恢复后 >=12 次连续握手出现冷却间隔、冷却窗口 redirect 恢复与 UID 唯一；Scala 的 ColdDownCycles=16 只是 4-bit 位宽/断言参数，设计规格 LRQ-COOLDOWN 已定义阈值 12，未见功能对立。精确拍相位仍属 RES-TIMING inferred，待波形能力恢复后补确认。
3. S-RESET-INIT-5（unconfirmed）：现有全量节点 results/20261226T013628Z-716e9316::tests/test_reset_capacity_alloc_templates.py::test_sc_reset_idle 与 test_sc_reset_outstanding PASS，确认 reset 清零 valid/lqFull/replayAllocate/specialMode 与新 UID 走通；未复位寄存器初值按设计规格 OBS-RESET 仍未定义，且当前构建无波形可观察 reset 释放首拍 creditUpdate/snapshot/borrowAllowed。后续需设计负责人提供初值/初始化合同并由操作者修复 trace 波形采集后补采 WaveInfo。
4. S-S1-PAYLOAD-HOLD-6（unconfirmed，含真实 FAIL 节点）：定向合法实验 tests/test_static_candidates.py::test_static_s1_same_slot_refeed_payload_stable 在 results/20261226T013628Z-716e9316（当前全量）与定向复现 results/20261226T012757Z-6350c408 为 FAIL，checker 在 cycle 8 lane 0 报 payload io_replay_0_bits_vaddr changed under backpressure previous=64 current=136；该节点已保留，需设计负责人确认“s1 valid 且 ready=0 时对同 scheduled 槽发 need_rep=1 反馈”合法时序边界并按 RTL 依据处理；因 requirement basis 仍为 inferred 且波形不可用，不标 rtl，待确认后补修/复验与 WaveInfo 证据。
5. S-ALLOC-BLOCKING-7（ruled-out）：定向合法实验 tests/test_static_candidates.py::test_static_alloc_stale_blocking_not_observable 在 results/20261226T013628Z-716e9316（当前全量）与定向 run results/20261226T012838Z-c6867fd3 PASS；释放→保留旧 cause→新 UID 复用同一槽→无 hint 首次 C_TM 入队保持阻塞 4 拍→合法 hint 后恰好一次握手释放，未发现外部可观察的 blocking 覆盖问题。内部旧 blocking 值无功能影响，保持静态观察。
6. 域外项 S-INDEX-ALIAS-2、S-CMF-ASSERT-3、S-FREELIST-UNDERFLOW-8、S-AGEDET-DUP-9：保持 out-of-domain。实际承接位于 env/transactions.py（EnqRequest 拒绝 schedIndex>35、_normalize_cause 拒绝 C_MF、LqrTransactionLedger 拒绝越界/重复槽/重复 UID/同拍同槽 accepted enq）与 tests/_lqr_support.py::fill_slots 的独立窗口/refill pacing；checker.py 本身不检查 schedIndex 范围、C_MF 或 allocateCount≤windowCount，因此不将内部非法路径记为动态通过，由上游 LDU/credit permit 与设计负责人承接。
