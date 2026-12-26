
# BitMapFreeList_2 分阶段复核证据

## 来源与范围

本文件按阶段记录单 DUT BitMapFreeList_2 的复核结论。运行证据引用当前签名全量及同轮原件；未确认要求与覆盖缺口保持原状，不因阶段推进转为通过。

```yaml
kind: stage_evidence
dut: BitMapFreeList_2
reviews:
  refine_tests:
    run: results/20261225T164501Z-47ed8c38
    source: ut_project/docs/spec/verification/BitMapFreeList_2.md#场景清单与硬件事务判据
    observation: 逐场景复核当前全量 results/20261225T164501Z-47ed8c38（full_selection=true，seed 285987）：40 个用例全部 PASS，无 FAIL/ERROR/UNCERTAIN；16
      个定向带 @pytest.mark.scenario 的 active 场景节点（含 test_functional_coverage_reset_active_contexts_and_window2_boundaries，补测 active_full_window/active_partial_window
      重置上下文与 count0_window2/count1_window2 合法边界）与 9 个带场景标签的随机节点（S-WRAP/S-OVERLAP/S-ALLOC-SINGLE/PARTIAL/FULL/S-PREFETCH-NEXT/FULL/EMPTY/S-RESET-ACTIVE，含
      test_random_s_prefetch_full_and_idle_full_hold_window 共用 S-IDLE-FULL 与 S-PREFETCH-FULL）均经 env 事务 API 驱动真实 DUTBitMapFreeList_2；沿前
      DriveStable 快照只比较独立模型判定的有效前缀，Scoreboard 逐 rank 比较 io_allocateSlot_0..2，沿后提交独立持有/窗口/保留账本；各用例 env.finish 结算 outstanding=0、cancelled=0、pre_edge_captured==pre_edge_consumed==cycles_executed
      且窗口/持有集合守恒。功能覆盖 coverage.py 5 个正式组经 env.emit 同一比较消费路径采样，当前全量 functional-coverage.json 覆盖率 100%，covered=true，5 组均 covered
      且无 illegal/未完整采集；manifest functional_groups=5。仍未验证/未确认范围：FL-RETURN/FL-CONGESTION/FL-ORDER/FL-PARAM-IF 与 S-CAP-OBS-GAP/S-CAP-RECOVER
      保持 open/deferred，全部 11 条要求因 derive 且 documents={} 保持 inferred/open，不作为 confirmed 证据；本复核只针对当前全量功能与场景执行，不替代原生覆盖逐项审阅或最终硬件验收。
    next_action: 复用当前全量 results/20261225T164501Z-47ed8c38 与 reviews.line_coverage/reviews.random/reviews.review 结论进入交付汇总；保留 open/deferred
      项与 inferred/open 要求，待负责人确认匹配独立规格后关闭，不将功能覆盖达标等同于硬件 PASS。
  random:
    source: ut_project/docs/spec/verification/BitMapFreeList_2.md#场景清单与硬件事务判据
    observation: "逐场景复核全部 25 个已声明场景的约束随机策略：10 个场景由 9 个 @pytest.mark.random 节点覆盖（S-PREFETCH-FULL 与 S-IDLE-FULL 共用 test_random_s_prefetch_full_and_idle_full_hold_window），其余 15 个按固定初值/有限穷举/未确认 oracle/观察缺口/出域/非法域给出非空 not-applicable 理由。随机输入仅由 --toffee-ut-seed 派生（conftest 读取该选项、同一 seed 调用 xsp.XSeed 并声明 toffee_ut_seed 用户属性）；当前签名全量 results/20261225T164501Z-47ed8c38（full_selection=true，seed=285987）40 PASS / 0 FAIL / 0 UNCERTAIN，9 个随机节点均为真实原生 DUT、roles=random、declared_native_seed=285987、status=PASS，且逐拍经 env 事务 API 驱动并由独立 checker/model 比较、env.finish 结算 outstanding=0；随机节点未暴露 DUT 失败，未替代任何定向 expected 或边界组合。"
    next_action: "后续全局复核与原生覆盖阶段复用当前全量 results/20261225T164501Z-47ed8c38 及随机节点回执；保留 inferred/open 要求与 gap/out-of-domain 场景，待负责人提供匹配独立规格后处理，不把随机 PASS 当作 confirmed 或硬件验收。"
    strategies:
      - scenario: S-RESET-INIT
        status: not-applicable
        reason: "固定上电复位序列与唯一初值（offer [0,1,2]、window=[0..5]、reservedMask=0x3F），没有合法随机输入或历史空间；定向用例已覆盖。"
      - scenario: S-RESET-ACTIVE
        status: tested
        nodeid: tests/test_random_scenarios.py::test_random_s_reset_active_from_random_history
      - scenario: S-ALLOC-SINGLE
        status: tested
        nodeid: tests/test_random_scenarios.py::test_random_s_alloc_single_random_history
      - scenario: S-ALLOC-PARTIAL
        status: tested
        nodeid: tests/test_random_scenarios.py::test_random_s_alloc_partial_random_history
      - scenario: S-ALLOC-FULL
        status: tested
        nodeid: tests/test_random_scenarios.py::test_random_s_alloc_full_random_history
      - scenario: S-IDLE-AVAILABLE
        status: not-applicable
        reason: "该场景输入固定为 allocate_count=0 且不引入可补充位，义务是有效前缀与账本保持；随机不增加合法输入组合，随机历史多样性由 S-WRAP/S-OVERLAP/S-ALLOC-* 随机节点承担。"
      - scenario: S-IDLE-EXHAUSTED
        status: not-applicable
        reason: "耗尽后合法输入只有 allocate_count=0 且无释放，状态确定；定向用例已穷举空窗保持与无效 rank 不比较。"
      - scenario: S-IDLE-FULL
        status: tested
        nodeid: tests/test_random_scenarios.py::test_random_s_prefetch_full_and_idle_full_hold_window
      - scenario: S-CAP-LIMIT
        status: not-applicable
        reason: "剩余窗口边界仅 3/2/1/0 四个有限值且定向用例逐一覆盖；合法确认数由模型 windowCount 决定，随机不增加新的容量输入域。"
      - scenario: S-CAP-DEPLETE
        status: not-applicable
        reason: "完全耗尽为确定终态，合法输入只有空拍且无释放；无随机输入空间，定向用例已核对稳定与无超发。"
      - scenario: S-CAP-RECOVER
        status: not-applicable
        reason: "场景 status=gap：归还到可分配窗口的时序在参考通道流水与 SV 位图单拍补充间冲突（FL-RETURN open），无独立确认 oracle，随机不能替代未确认 expected。"
      - scenario: S-CAP-OBS-GAP
        status: not-applicable
        reason: "场景 status=gap：实际 SV 无 canAllocate/empty/validCount 端口，属观察能力缺口；随机刺激不增加可观察输出，需负责人确认是否应有端口。"
      - scenario: S-PREFETCH-NEXT
        status: tested
        nodeid: tests/test_random_scenarios.py::test_random_s_prefetch_next_release_visibility
      - scenario: S-PREFETCH-FULL
        status: tested
        nodeid: tests/test_random_scenarios.py::test_random_s_prefetch_full_and_idle_full_hold_window
      - scenario: S-PREFETCH-EMPTY
        status: tested
        nodeid: tests/test_random_scenarios.py::test_random_s_prefetch_empty_release_into_empty_window
      - scenario: S-OVERLAP
        status: tested
        nodeid: tests/test_random_scenarios.py::test_random_s_overlap_same_cycle_alloc_and_multi_release
      - scenario: S-WRAP
        status: tested
        nodeid: tests/test_random_scenarios.py::test_random_s_wrap_multi_round_full_pool
      - scenario: S-RETURN
        status: not-applicable
        reason: "场景 status=gap：归还时序来源冲突且无独立确认 oracle；当前 deferred，随机不擅选通道流水或位图单拍时序。"
      - scenario: S-CONGESTION
        status: not-applicable
        reason: "场景 status=gap：实际 SV/FreeList.scala 无 slot modulo 4 通道或积压结构，语义未确认；不虚构通道端口或用随机刺激制造反例。"
      - scenario: S-ORDER
        status: not-applicable
        reason: "场景 status=gap：回收/再分配顺序合同未确认（通道积压顺序与最低编号前缀+FIFO 冲突）；无独立顺序 oracle，随机不制造未确认 expected。"
      - scenario: S-PARAM-IF-CONFLICT
        status: not-applicable
        reason: "场景 status=gap：接口/参数/版本差异属静态核对，没有动态刺激空间；随机不适用。"
      - scenario: S-PARAM-IF-ALT
        status: not-applicable
        reason: "场景 status=out-of-domain：120 槽、empty 或 canAllocate[3] 不在当前 36 槽 BitMapFreeList_2.sv 可观察域，需匹配构建或独立规格后另行验证。"
      - scenario: S-IFACE-HANDSHAKE-NA
        status: not-applicable
        reason: "场景 status=na：DUT 无 ready/valid 握手、背压、时钟使能或释放通道端口；握手义务不适用，随机不虚构端口或响应。"
      - scenario: S-SPARSE-LANE-OOD
        status: not-applicable
        reason: "场景 status=out-of-domain：稀疏确认 lane 由父层 LoadQueueReplay PopCount 映射为 io_allocateCount，本 DUT 只接收前缀计数，父层不在本任务范围。"
      - scenario: S-OVERCONFIRM-OOD
        status: not-applicable
        reason: "场景 status=out-of-domain：allocateCount 超过 windowCount、释放未持有槽位、清除保留位、reset 期间分配或释放均属非法输入域；随机必须保持合法，不驱动非法激励。"
  line_coverage:
    run: results/20261225T164501Z-47ed8c38
    source: ut_project/results/build-20261225T133128Z-01788ea7/build.json#command; ut_project/dut/BitMapFreeList_2/BitMapFreeList_2_top.sv#L29-L37;
      ut_project/dut/BitMapFreeList_2/BitMapFreeList_2.sv#L804-L816,L984-L1024
    observation: 已用 UTProject(action="runs") 与 CoverageInfo 实际核对当前签名全量 results/20261225T164501Z-47ed8c38（full_selection=true，build=0390144c2c408faa3ac0f124ea388f7a4d9dc1c6a45578550044e788c54e0198）：line
      194/192（98.97%）、branch 16/15（93.75%）、toggle 703/703（100%），全部已采集。逐项核对全部 3 个零点：BitMapFreeList_2_top.sv 第35、36行为 picker export
      生成仿真包装的 DPI-C finish 函数，测试运行器不调用该导出函数结束仿真，属生成包装而非 DUT 设计逻辑；BitMapFreeList_2.sv 第1008行 else 分支位于 Verilator 生成、受 ifdef ENABLE_INITIAL_REG_/ifndef
      SYNTHESIS 保护的 initial 寄存器初始化块，仅在时间0 reset为低时执行，当前协议起点断言 reset 使 else 分支不适用，运行期复位由第804-816行 always 块完整覆盖。3 点均按独立源码/构建依据记
      justified，原始计数保留不变；无必验 gap。
    next_action: 保留当前签名全量回执与上述 justified 处置；若后续改变构建配方、DUT源码或激励时序（例如起点不复位），重新采集当前全量并复核这三个零点与阈值。本审阅仅完成原生覆盖复核，不替代功能正确性或硬件验收结论。
    uncovered:
    - metric: branch
      build: 0390144c2c408faa3ac0f124ea388f7a4d9dc1c6a45578550044e788c54e0198
      source: /home/piyan/XS/workspace/output/task-000024/workspace/ut_project/dut/BitMapFreeList_2/BitMapFreeList_2.sv
      line: 1008
      group:
        scope: source-line
      status: justified
      reason: BitMapFreeList_2.sv 第984-1024行为 Verilator 生成的 initial 寄存器初始化块（受 ifdef ENABLE_INITIAL_REG_ 与 ifndef SYNTHESIS 保护）；第1008行
        if(reset) 的 else 分支只在时间0 reset为低时执行。当前仿真按协议在起点断言 reset 执行第1009-1018行复位初值，因此该 else 分支不适用。运行期复位由第804-816行 always @(posedge
        clock or posedge reset) if(reset) 承担且已命中；initial 块的 else 分支不承载 DUT 运行期功能或协议义务，不构成必验缺口。
    - metric: line
      build: 0390144c2c408faa3ac0f124ea388f7a4d9dc1c6a45578550044e788c54e0198
      source: /home/piyan/XS/workspace/output/task-000024/workspace/ut_project/dut/BitMapFreeList_2/BitMapFreeList_2_top.sv
      line: 35
      status: justified
      reason: BitMapFreeList_2_top.sv 是 build.json 中 picker export --sim verilator --tdir ut_project/dut/BitMapFreeList_2 生成的仿真顶层包装；第1-22行仅例化
        DUT 与端口，第29-32行为 $dumpfile/$dumpvars，第34-37行 export DPI-C finish 函数。第35-36行的 finish_JgOtSXIpN2h 与 $finish 仅在框架主动调用该
        DPI 导出函数时执行；当前测试由运行器自身生命周期结束仿真，未调用它。该包装代码不属于 BitMapFreeList_2 DUT 设计逻辑，对 DUT 功能正确性无验证义务。
    - metric: line
      build: 0390144c2c408faa3ac0f124ea388f7a4d9dc1c6a45578550044e788c54e0198
      source: /home/piyan/XS/workspace/output/task-000024/workspace/ut_project/dut/BitMapFreeList_2/BitMapFreeList_2_top.sv
      line: 36
      status: justified
      reason: BitMapFreeList_2_top.sv 是 build.json 中 picker export --sim verilator --tdir ut_project/dut/BitMapFreeList_2 生成的仿真顶层包装；第1-22行仅例化
        DUT 与端口，第29-32行为 $dumpfile/$dumpvars，第34-37行 export DPI-C finish 函数。第35-36行的 finish_JgOtSXIpN2h 与 $finish 仅在框架主动调用该
        DPI 导出函数时执行；当前测试由运行器自身生命周期结束仿真，未调用它。该包装代码不属于 BitMapFreeList_2 DUT 设计逻辑，对 DUT 功能正确性无验证义务。
  review:
    run: results/20261225T164501Z-47ed8c38
    source: ut_project/docs/spec/verification/BitMapFreeList_2.md#场景清单与硬件事务判据
    observation: 按全量范围复核当前签名全量 results/20261225T164501Z-47ed8c38（full_selection=true，seed=285987，build=0390144c2c408faa3ac0f124ea388f7a4d9dc1c6a45578550044e788c54e0198）：receipt/manifest/cases
      显示 40 PASS / 0 FAIL / 0 UNCERTAIN，25 个带场景标签节点（16 定向 + 9 随机），manifest 构建输入仅 BitMapFreeList_2.sv 与生成 top，coverage_complete=true、functional_groups=5；functional-coverage.json
      顶层 coverage=100.0、covered=true，cg_reset/cg_alloc/cg_capacity/cg_window/cg_wrap 5 组均 coverage=100.0、covered=true、has_illegal=false、illegal_hits=[]，无未完整采集。实际调用
      UTProject audit：groups ok、checkpoints ok、refine ok、random ok（9 个 random 节点 declared_native_seed=285987、roles=random、PASS，25
      场景策略仍对应当前节点）、static_validation ok（静态候选无 rtl：S-PARAM-IF-1 unconfirmed，S-OBS-ASSERT-1/S-WRAP-1/S-RESET-1 ruled-out，S-REFILL-TIMING-1/S-LEGAL-DOMAIN-1/S-LQR-IF-1/S-FREEBITMAP-SYNC-1
      out-of-domain）、line_coverage ok（line 194/192 98.97%、branch 16/15 93.75%、toggle 703/703 100%，阈值 99/99/90 均 met，3 个零点 justified，无必验
      gap）、comprehensive ok；line_map 因 documents={} 按 guide_doc/ut_stages.md 跳过。需求与场景对账：全部 11 条要求仍为 inferred(7 条)或 open(4 条
      FL-RETURN/FL-CONGESTION/FL-ORDER/FL-PARAM-IF)，无 confirmed；S-CAP-RECOVER/S-CAP-OBS-GAP/S-RETURN/S-CONGESTION/S-ORDER/S-PARAM-IF-CONFLICT
      保持 deferred/gap，S-PARAM-IF-ALT/S-IFACE-HANDSHAKE-NA/S-SPARSE-LANE-OOD/S-OVERCONFIRM-OOD 保持 out-of-domain/na，未确认项与观察缺口未关闭。已将过期
      refine_tests.run 由旧全量 results/20261225T145012Z-98ae9cde 更新为当前全量并保留原残余披露与结论；代码与测试未变化，未重跑仿真。未发现真实缺口与自动汇总结论冲突；功能覆盖达标与全部 PASS
      不代表硬件验收通过。
    next_action: 待负责人/操作者确认受验版本与独立规格（36 vs 120 槽、canAllocate/empty/validCount 端口、归还时序/顺序）并登记匹配独立规格后，关闭 FL-RETURN/FL-CONGESTION/FL-ORDER/FL-PARAM-IF
      与 gap/deferred 场景；交付报告按 report delivery with limitations 如实披露未确认项与残余，不宣称硬件 PASS；若 RTL/构建/测试/输入变化，重新采集当前全量并复核受影响审阅。
```

## 本轮处理摘要

- 修复功能覆盖未采样问题：coverage.py 的 CoverageMonitor 之前未被 env 实例化或调用，现由 env 在同一比较消费路径实例化并逐拍采样正式覆盖组。
- 修正采样字段来源：覆盖字段由真实沿前输入快照与独立模型 StepResult 计算，不读取 DUT 内部寄存器；条件未发生的事件使用 -1 哨兵，避免无事件命中条件 bin。
- 补充合法场景：新增 reset 活动满窗/部分窗上下文与 windowCount=2 的 idle/allocate 边界流程，经独立 checker 逐拍比较并由 env.finish 结算。
- 当前全量功能覆盖 100%（5/5 组），运行 30 PASS / 0 FAIL / 0 UNCERTAIN；未确认要求、deferred 场景与观察缺口保持披露。

## 未验证与残余

- FL-RETURN、FL-CONGESTION、FL-ORDER、FL-PARAM-IF 为 open；S-RETURN、S-CONGESTION、S-ORDER、S-PARAM-IF-CONFLICT、S-CAP-OBS-GAP、S-CAP-RECOVER 为 gap/deferred。
- 输入盘点为 derive 且 documents={}，全部要求保持 inferred/open；候选行为模型的正确性不等同于独立确认规格。
- 原生行/分支/翻转零点的逐项审阅和最终交付汇总属于后续阶段，本复核不替代硬件 PASS 或最终报告验收。
