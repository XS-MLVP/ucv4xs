
# BitMapFreeList_2 static_review

## 逐源与待确认事项

本次按 `UTProject(action="inspect")` 返回的三份已盘点 RTL 逐份审阅；输入指纹与 `ut_project/results/input_inventory.json` 一致（SV `5ea19bc5...`、FreeList.scala `419da205...`、LoadQueueReplay.scala `4991d110...`）。对照设计规格 `ut_project/docs/spec/design/BitMapFreeList_2.md`，静态逻辑（位图最低编号前缀补充、6 项窗口、模 6 指针回绕、组合输出与沿后账本）与 `FreeList.scala` 候选模型一致；未发现可由静态推导确定的 SV 功能缺陷。已知差异集中在接口裁剪（36 槽 vs 文档 120 槽、缺 canAllocate/empty/validCount）、XSError 未保留、回收时序文档冲突及父层引用，已按 `unconfirmed`/`out-of-domain`/`ruled-out` 分别记录。本轮动态复核引用当前签名全量 `results/20261225T145623Z-ed5248ad`（31 PASS / 0 FAIL，含新增 S-WRAP 边界定向用例）；未声称任何 `rtl` 根因，不虚构失败节点或波形证据。

```yaml
kind: static_review
dut: "BitMapFreeList_2"
candidates:
- id: S-PARAM-IF-1
  source: BitMapFreeList_2/BitMapFreeList_2.sv
  line: 46
  hypothesis: |-
    模块实际导出 36 槽且无 canAllocate/empty/validCount，可能与 FreeList.scala 声明的 canAllocate[3]、
    LoadQueueReplay.scala:428 的引用以及 design__freelist.md 的 120 槽配置不一致；怀疑生成 SV 来自不同参数
    或经释放构建裁剪，导致父层/独立规格要求的可分配前缀观察不可用。
  status: unconfirmed
  evidence: |-
    静态依据：SV 46-54 仅有 clock/reset/io_freeBitmap[35:0]/io_allocateCount[1:0]/io_allocateSlot_0..2[5:0]；
    FreeList.scala 35,56 声明 canAllocate；LoadQueueReplay.scala 343-346 传 LoadQueueReplaySize、428 引用 canAllocate；
    design__freelist.md 27 行记 120 槽。当前全量 run=results/20261225T145623Z-ed5248ad 的 manifest 构建文件仅
    BitMapFreeList_2.sv（SHA-256 5ea19bc5c224484f46ca886a3ed5423ef0b8f644e7837bcb47582a3abb93f3f3）及生成 top，
    nodeid=tests/test_api_scenarios.py::test_s_alloc_full_bandwidth_with_refill 与
    nodeid=tests/test_api_scenarios.py::test_s_wrap_two_full_pool_rounds_with_pointer_wraps 均 PASS，仅证明本次编译的
    36 槽、3 个 6 位槽位输出接口按候选模型工作，不能证明 120 槽/empty/canAllocate 配置。缺失证据：已确认的独立
    构建配置/接口合同（36 槽与缺失 canAllocate/empty/validCount 是否预期）。下一实验：请操作者/设计负责人确认构建
    参数与裁剪来源并提供匹配独立规格后，再针对该配置补接口/父层验证；确认前保持 unconfirmed，不把 canAllocate/
    empty/validCount 当作已测，也不宣称 120 槽配置已通过。
- id: S-OBS-ASSERT-1
  source: BitMapFreeList_2/FreeList.scala
  line: 116
  hypothesis: |-
    FreeList.scala:116-122 的 7 条 XSError 不变量（候选有效掩码连续、allocateCount 不超过候选数、windowCount<=windowSize、
    指针距离等于 windowCount、保留集合包含于 freeBitmap、cachedMask==reservedMask、cachedMask 计数等于 windowCount）
    在 BitMapFreeList_2.sv 中未被保留；仅依赖 DUT 源码断言无法在运行时暴露非法状态，可能掩盖窗口/保留集合不一致。
  status: ruled-out
  evidence: |-
    反证（适用范围：已执行合法域场景的输出/独立账本一致性；不改变 SV 无断言这一静态事实）：(1) 独立 checker 在
    ut_project/model.py:check_invariants 维护自己的窗口 FIFO、head/tail、windowCount、reservedMask、held_mask，逐拍检查
    window_count 0..6、head/tail 0..5、窗口槽位不重复、reserved_mask==有效窗口掩码、popcount(reserved_mask)==window_count、
    held 与 reserved 不相交、(tail-head) mod 6 == window_count mod 6；checker.pre_edge 只依据真实沿前输入快照和独立
    模型有效前缀逐 rank 通过 Toffee Scoreboard 比较 io_allocateSlot_0..2，不读取 DUT 内部寄存器。(2) 当前全量
    run=results/20261225T145623Z-ed5248ad 中负向控制 nodeid=tests/test_env_selftest.py::test_checker_negative_wrong_slot_detected_at_rank
    PASS（注入 (0,5,2) 输出在 rank 1 报 ScoreboardMismatch: expected 1, actual 5）、
    nodeid=tests/test_env_selftest.py::test_checker_negative_illegal_stimulus_controls PASS（越界确认/清除保留位/未持有
    置忙/reset 分配等非法刺激在驱动前拒绝）；16 个 @pytest.mark.scenario 节点（如
    nodeid=tests/test_api_scenarios.py::test_s_alloc_full_bandwidth_with_refill、
    nodeid=tests/test_api_scenarios.py::test_s_wrap_two_full_pool_rounds_with_pointer_wraps）均 PASS 且每拍经独立比较。
    因此“缺少 DUT 断言会掩盖已测合法域窗口/保留集合不一致”的假设在已执行范围被反证。残余：SV 中确实无 assert/printf/
    XSError（静态复核 1-1029 行），DUT 内部状态仍不能直接断言；设计规格 OBS-ASSERT 观察缺口保持 open，待负责人确认
    构建选项/匹配规格后再补 DUT 断言证据。
- id: S-WRAP-1
  source: BitMapFreeList_2/BitMapFreeList_2.sv
  line: 797
  hypothesis: |-
    windowSize=6 非 2 的幂，headPtr/tailPtr 采用单次减 6 与有符号比较（797-800, 854-861），读写指针 mux 使用 diff 条件
    （67-92, 629-631, 681-744）；怀疑在 headPtr=5 且 allocateCount=2/3，或 tailPtr=4/5 且 refillCount=2/3 的回绕边界可能
    选错窗口槽位或下一拍 offer 顺序。
  status: ruled-out
  evidence: |-
    反证（适用范围：已执行合法域回绕边界；静态映射见 SV 67-92/629-631/681-744/797-800/854-861）：当前全量
    run=results/20261225T145623Z-ed5248ad 中新增定向合法边界用例
    nodeid=tests/test_static_wrap_boundaries.py::test_s_wrap_boundary_head5_and_tail4_tail5 PASS，逐拍由独立 checker
    比较并通过独立账本 StepResult 断言：head_before=5 且 allocate_count=2（accepted (5,6)、head_after=1）与
    allocate_count=3（accepted (5,6,7)、head_after=2）；tail_before=4 且 refill_count=2（tail_after=0）与
    refill_count=3（tail_after=1、tail_write_wrap=True）；tail_before=5 且 refill_count=2（tail_after=1、
    tail_write_wrap=True）。同时 nodeid=tests/test_api_scenarios.py::test_s_wrap_two_full_pool_rounds_with_pointer_wraps
    PASS（两轮完整 36 槽分配/归还，head_wraps>=2、tail_wraps>=2，每拍有效前缀与独立账本一致），
    nodeid=tests/test_api_scenarios.py::test_s_overlap_same_cycle_allocate_and_multi_release PASS（head_before=5
    allocate_count=3、tail_before=5 refill_count=3 且 tail_write_wrap=True），
    nodeid=tests/test_api_scenarios.py::test_s_alloc_partial_two_slot_batches_with_release PASS（部分批次与回绕窗口）。
    未观察到选错窗口槽位或下一拍 offer 顺序；原假设在这些合法边界被反证，不泛化为其他未执行状态无缺陷。
- id: S-REFILL-TIMING-1
  source: BitMapFreeList_2/BitMapFreeList_2.sv
  line: 623
  hypothesis: |-
    refillReq 仅按拍起始 windowCount 与当前 refillBitmap 计算（623-625），同拍 allocateCount 腾出的窗口空位不当拍补充；
    windowCount=6 时即使 allocateCount>0 也不 refill。若独立规格采用 design__freelist.md 的 modulo-4 通道/两拍回收模型，
    可能把该行为判为时序不符或回收延迟。
  status: out-of-domain
  evidence: |-
    承接与独立依据：该差异属于 FL-RETURN/FL-CONGESTION/FL-ORDER 的文档与 RTL/FreeList.scala 版本冲突，承接方为规格
    负责人/操作者；design__freelist.md 9 行与 SV/FreeList.scala 86-110 的位图单拍补充不同，设计规格与验证规格已登记
    S-RETURN/S-CONGESTION/S-ORDER 为 gap、FL-RETURN/FL-CONGESTION/FL-ORDER 为 open。当前全量
    run=results/20261225T145623Z-ed5248ad 的 nodeid=tests/test_api_scenarios.py::test_s_prefetch_next_released_slot_visible_next_cycle、
    nodeid=tests/test_api_scenarios.py::test_s_idle_full_holds_window_and_defers_released_slot、
    nodeid=tests/test_api_scenarios.py::test_s_prefetch_empty_release_enters_empty_window 均 PASS，但只验证候选位图
    单拍补充模型（basis=inferred），不作为已确认归还时序/顺序要求；下一步待负责人确认适用版本与独立规格后再定义
    通道时序对照，不把任一时序当作已确认要求。
- id: S-LEGAL-DOMAIN-1
  source: BitMapFreeList_2/BitMapFreeList_2.sv
  line: 863
  hypothesis: |-
    windowCount 为 3 位可表示 7；若 allocateCount 大于拍起始 windowCount（非法输入，如 windowCount=0 且 allocateCount>0），
    863 行减法会按模 8 下溢回绕，864-868 还可能清除无效窗口位置的保留位，导致后续 refillReq 与窗口状态异常。
  status: out-of-domain
  evidence: |-
    承接与独立依据：设计规格合法输入域 97-106 与 FL-CAPACITY/FL-ALLOC 明确 allocateCount 不得超过独立模型有效前缀且
    无 ready/valid 拒绝，该输入属于非法域，不作为正常功能反例；承接方为接口合同/父层调用者。当前全量
    run=results/20261225T145623Z-ed5248ad 的 nodeid=tests/test_api_contract.py::test_api_overconfirm_rejected_before_drive
    PASS 证明 API 在驱动前以 IllegalStimulusError 拒绝 allocateCount>window_count（耗尽后 allocate_count=1 报
    exceeds model window_count=0，且 offered/accepted/completed/cycles/captured 计数不变）；
    nodeid=tests/test_env_selftest.py::test_checker_negative_illegal_stimulus_controls PASS 证明 checker 对越界确认、
    清除保留位、未持有置忙、reset 期间分配/释放等非法输入在比较前拒绝。未把非法输入结果计为 DUT 功能失败；若需
    合法拒绝语义须由负责人确认接口合同后再定义实验。
- id: S-RESET-1
  source: BitMapFreeList_2/BitMapFreeList_2.sv
  line: 804
  hypothesis: |-
    复位块（804-816）与 initial 块（984-1020）同时写初值；若仿真开始未施加有效复位脉冲，寄存器可能保持 X/随机值；
    活动状态下复位后若旧窗口/保留状态未清，复位撤销首拍 offer 可能不是 [0,1,2]。
  status: ruled-out
  evidence: |-
    反证（适用范围：FL-RESET 合法复位流程；复位前不施加复位脉冲的仿真初态不属于设计规格合法前提）：当前全量
    run=results/20261225T145623Z-ed5248ad 的 nodeid=tests/test_api_scenarios.py::test_s_reset_init_initial_window_and_ownership
    PASS（hold_cycles=2 异步高有效复位后撤销，沿前采样 offer=(0,1,2)，独立账本 window=[0..5]、head=tail=0、
    window_count=6、reserved_mask=0x3F、held_mask=0，后续空闲拍保持无额外响应）；
    nodeid=tests/test_api_scenarios.py::test_s_reset_active_clears_old_window_and_ownership PASS（活动态先分配/消费/归还至
    head=5、tail=5、window_count=6、held_mask=0x1C、reserved_mask=0x1E3，施加 3 拍 reset=1 后撤销，offer 回到 (0,1,2)、
    旧窗口/持有/保留全部清除，随后完整 36 槽分配/归还无旧槽位泄漏）；
    nodeid=tests/test_api_scenarios.py::test_functional_coverage_reset_active_contexts_and_window2_boundaries PASS（覆盖
    部分窗口且 held_mask=0 与满窗口且 held_mask=0 两种活动态复位）。因此“活动复位后旧状态泄漏/首拍 offer 非 [0,1,2]”
    被反证。残余：SV initial 块仅在 ENABLE_INITIAL_REG_ 且 reset/RANDOMIZE_REG_INIT 条件赋值是静态事实；不施加复位的
    上电初态 X 行为未作为合法场景驱动（设计规格 FL-RESET 合法前提要求上电施加复位），不据此宣称无复位初态已测。
- id: S-LQR-IF-1
  source: BitMapFreeList_2/LoadQueueReplay.scala
  line: 428
  hypothesis: |-
    父层分配路径引用 freeList.io.canAllocate(rank) 并据此做 XSError，且 343-346 以 LoadQueueReplaySize 实例化 FreeList；
    若直接用本次 36 槽且无 canAllocate 的 BitMapFreeList_2.sv 替换该实例，父块将端口缺失或槽位宽度/参数不匹配，
    无法完成整块 elaboration/集成验证。
  status: out-of-domain
  evidence: |-
    承接与独立依据：LoadQueueReplay 父块不在本次单 DUT 编译/验证范围（设计规格范围与 FL-PARAM-IF）；当前全量
    run=results/20261225T145623Z-ed5248ad 的 manifest 构建输入仅 BitMapFreeList_2.sv 与生成 top，未编译
    LoadQueueReplay.scala；SV 46-54 无 canAllocate，而 LoadQueueReplay.scala:428 仍引用 freeList.io.canAllocate(rank)，
    343-346 以 LoadQueueReplaySize 实例化，确认为父层接口/版本差异。承接方为父块/设计负责人；下一步由负责人确认
    匹配的 FreeList SV 与配置后做父级集成；本阶段不修补 RTL，不把父层断言或 canAllocate 当作已测端口。
- id: S-FREEBITMAP-SYNC-1
  source: BitMapFreeList_2/BitMapFreeList_2.sv
  line: 93
  hypothesis: |-
    refillBitmap = io_freeBitmap & ~reservedMask 依赖调用者在分配同拍后把已分配槽位的 freeBitmap 置 0；若调用者保持
    该位为 1，下一拍 reservedMask 已清除，该槽位可能被再次选入窗口造成重复活跃分配，此风险来自外部输入同步而非
    SV 内部逻辑。
  status: out-of-domain
  evidence: |-
    承接与独立依据：设计规格合法输入域 103 行明确要求调用者同一沿后把新分配槽位在 freeBitmap 中置 0，若仍为 1
    属于非法激励；LoadQueueReplay.scala:347 由 ~allocated 驱动 freeBitmap，419-420 同沿置 allocated=true，合法父层
    下一拍清 freeBitmap；承接方为 LoadQueueReplay/调用者接口合同，不属于 BitMapFreeList_2 内部逻辑缺陷。当前全量
    run=results/20261225T145623Z-ed5248ad 的 nodeid=tests/test_api_scenarios.py::test_s_alloc_single_sequence_and_no_duplicate、
    nodeid=tests/test_api_scenarios.py::test_s_overlap_same_cycle_allocate_and_multi_release、
    nodeid=tests/test_api_scenarios.py::test_s_prefetch_next_released_slot_visible_next_cycle 均 PASS，证明合法域同步
    freeBitmap 的分配/释放路径每拍与独立账本一致且无重复活跃；未驱动“保持已分配位为 1”的非法负向控制，也不将其
    计为正常功能反例；若合同负责人要求，可在父层/接口合同确认后补该非法域负向控制。
sources:
- path: BitMapFreeList_2/BitMapFreeList_2.sv
  review: 已通读全部 1029 行：端口 46-54、组合读窗 66-92、refill 位图/前缀计数 93-417、rank0-2 选择 418-622、refillReq 与写指针 623-796、head/tail/windowCount
    797-863、reservedMask 864-981、时序复位 804-1023、输出赋值 1025-1027。核对状态宽度（6x6 位窗口、3 位 head/tail/windowCount、36 位 reservedMask）、组合输出相位、最低编号前缀补充、模
    6 回绕与清除掩码；静态逻辑与 FreeList.scala 候选模型一致，未发现确定性功能缺陷。接口无 canAllocate/empty/validCount，且 SV 中无任何 assert/printf/XSError，相关疑点见候选与观察缺口。
- path: BitMapFreeList_2/FreeList.scala
  review: 已逐行审阅 24-123 行：参数/IO 24-36、窗口与指针初值 38-57、refillBitmap/前缀计数/OH 选择 59-84、refillReq/状态更新 86-110、7 条 XSError 112-122。核对
    size=36 -> indexWidth=6、allocWidth=3 -> countWidth=2、windowSize=6；SV 中的 refillReq 条件、rank 选择、最低编号优先、reservedMask 清除/置位、模
    6 指针更新与该源码一致。Scala 声明 canAllocate[3]（35,56）且 116-122 有 7 条 XSError，但本次编译 SV 均未保留；Scala 非 Verilator 编译输入。
- path: BitMapFreeList_2/LoadQueueReplay.scala
  review: 已审阅与 FreeList 接口相关的 343-347（实例化与 freeBitmap := ~allocated.asUInt）、413-431（allocateCount=PopCount(newAlloc)、rank=PopCount(newAlloc.take(port))、allocateSlot
    取 index、同拍 allocated 置位与 canAllocate XSError）；其余父层逻辑不作为本单 DUT 证据。核对：413-420 的连续前缀 rank 映射符合本层合法输入域；但 343-346 以 LoadQueueReplaySize
    实例化，且 428 引用本次 SV 不存在的 freeList.io.canAllocate，属于父层接口/版本差异，父块未在本次编译运行。
```

## 动态复核记录（2026-12-25）

- 当前签名全量：`results/20261225T145623Z-ed5248ad`，31 PASS / 0 FAIL / 0 UNCERTAIN；manifest 构建输入仅 `BitMapFreeList_2.sv` 与生成 top，功能覆盖 5 组、coverage_complete=true。旧全量 `results/20261225T145012Z-98ae9cde`（30 PASS / 0 FAIL）保留为历史原件，未覆盖或删除。
- 新增定向合法边界用例：`ut_project/tests/test_static_wrap_boundaries.py::test_s_wrap_boundary_head5_and_tail4_tail5`（标记 S-WRAP），仅经已登记 env 事务 API 驱动真实 DUT；覆盖 S-WRAP-1 命名的 head=5/allocate_count=2,3、tail=4/refill_count=2,3、tail=5/refill_count=2 边界，逐拍由独立 checker 比较并用独立账本 StepResult 断言指针/补充/回绕字段。
- 状态汇总：`S-WRAP-1`、`S-OBS-ASSERT-1`、`S-RESET-1` 为 `ruled-out`（各自带适用范围与残余）；`S-REFILL-TIMING-1`、`S-LEGAL-DOMAIN-1`、`S-LQR-IF-1`、`S-FREEBITMAP-SYNC-1` 为 `out-of-domain`（承接方与独立依据见各条）；`S-PARAM-IF-1` 保持 `unconfirmed`（缺已确认构建配置/接口合同与下一实验）。无 `rtl` 候选；全量无失败 nodeid，因此未调用 WaveInfo 虚构波形证据。
- 未证明范围：全部 11 条要求仍因 derive/documents={} 与版本/接口冲突保持 inferred/open；FL-RETURN/FL-CONGESTION/FL-ORDER/FL-PARAM-IF 及 S-RETURN/S-CONGESTION/S-ORDER/S-PARAM-IF-CONFLICT/S-CAP-OBS-GAP/S-CAP-RECOVER 仍为 gap/open；OBS-ASSERT（SV 无断言）与无复位上电初态残余保持披露，不因本轮静态候选复核转为硬件 PASS。
