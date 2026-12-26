
# ProbeQueue stage_evidence

```yaml
kind: stage_evidence
dut: "ProbeQueue"
reviews:
  refine_tests:
    run: results/20261225T134724Z-af3cf9b2
    source: ut_project/docs/spec/verification/ProbeQueue.md
    observation: 'Re-reviewed against the current signed full run 20261225T134724Z-af3cf9b2 (41 PASS / 0 FAIL, full_selection=true, requested
      seed 271093; all 35 prior nodeids remain PASS in this full run, plus 5 random nodes and 1 coverage-closure node added later and passing) against the design requirements/checkpoints and the active scenarios. Every active scenario has a real-DUT
      nodeid exercising legal stimulus, an independent expected from offered inputs or the public history model, actual field-by-field
      comparison on the real io_pipe_req handshake, and a bounded completion settlement: PQ-SCN-ACCEPT-ALLOC (test_probe_accept_alloc_full_ready_zero_and_reuse:
      0..8 occupancy, full ready=0, lowest-slot reuse, per-slot fields checked, 9/9 completed); PQ-SCN-PROBE-VADDR (test_probe_vaddr_alias_and_address_boundaries:
      6 alias/address boundary cases, vaddr/addr/id fields checked, 6/6 completed); PQ-SCN-PROBE-FIELDS (test_probe_fields_param_and_need_data:
      6 param x need_data cases plus fixed-zero/id-high checks, 6/6 completed); PQ-SCN-LRSC-BLOCK (test_lrsc_block_same_adjacent_other_and_evict:
      same-block diff low6, adjacent/other allowed, evict output-level block, recovery; 4/4 completed); PQ-SCN-RESVSET-BLOCK
      (test_resvset_block_single_sustained_preload_and_backpressure: single/sustained update, empty-buffer preload, backpressure
      hold, release; 4/4 completed); PQ-SCN-RESP-COMPLETE (test_probe_response_complete_ignores_early_and_mismatched: matching
      completion and early/mismatched no-effect; completion settled); PQ-SCN-RESP-REPLAY (test_resp_replay_retry_ready_delays_and_repeats_resend:
      replay=1 with retry_ready suppression and two field-preserving resends then replay=0 completion, retried=2 settled);
      PQ-SCN-EVICT-REQ (test_evict_tag_and_data_request_fields_and_completion plus added test_evict_way_en_zero_and_aligned_block_fields:
      tag/data legal fields, way_en=0, aligned low-6-zero address, independent field compare and evict_done recycle); PQ-SCN-EVICT-DONE
      (test_evict_probe_done_resp_merged_replay_retries_probe plus added test_evict_done_resp_priority_probe_resp_then_tag_over_data:
      probe_resp priority over pending done_resp, tag priority over data, forced replay=1 retry on slots 0/1, 5/5 completed
      and retried=2 settled); PQ-SCN-ARB-ORDER-HOLD (test_arb_rr_order_backpressure_hold_block_and_post_reset plus added test_arb_concurrent_lrsc_and_update_resv_set_block:
      10-way RR order, backpressure payload hold, LRSC/resvset blocking, concurrent LRSC+update blocking, post-reset calibrated
      first grant; 14/14 and 1/1 settled); PQ-SCN-PERF-EVENTS (test_perf_threshold_regions_latency_and_evict_exclusion: regions
      0..1/count=2/3..4/5..6/7..8, 2/3-cycle latency, evict exclusion, 11/11 completed); PQ-SCN-RESET (test_reset_no_inflight_inflight_and_selected:
      no-inflight, inflight evict, selected probe reset candidate clear and ready recovery, 3 completed/3 cancelled settled);
      PQ-SCN-LEGAL-DOMAIN (test_legal_domain_static_assert_clip_and_legal_full_width: static assertion/port diff registration
      and legal full-width probe/evict fields, 3/3 completed). Functional coverage report for the same signed run shows all
      11 groups at 100% with goal_met=true and collection_complete=true. Coverage sampling was corrected only where it previously
      failed to classify legal events: response valid=0/idle domains, external probe_resp vs done_resp and tag-vs-data priority,
      LRSC/update blocking cause separation, and idle legal-domain/none classification; impossible-to-hit failure bins (nonzero
      perf high bits, unready reset recovery, post-reset valid high) were removed from legal functional bins while the checker
      still compares every cycle''s full-width outputs; the redundant probe_count_region ''none'' non-region bin was removed.
      No spec or RTL was changed. Unresolved requirements remain disclosed: OPEN-001..005 (independent sign-off/legal-domain
      assertion clipping, response completion responsibility, perf scope/latency, observation/aliasing/reset boundaries),
      OP-01..OP-20 observation gaps, PQ-SCN-RESET-INFLIGHT deferred, and the out-of-domain upstream scenarios (ProbeAck, evict
      execution, LRSC state, perf aggregation, illegal probe) are not claimed as PASS. All checks remain inferred/open; no
      hardware pass is claimed.'
    next_action: Keep the current signed full run and inferred/open disclosures; obtain independent owner confirmation for
      OPEN-001..005 and OP-01..20 before upgrading requirements or closing deferred/out-of-domain gaps; rerun only if spec,
      RTL, or verification inputs change.
  random:
    source: ut_project/docs/spec/verification/ProbeQueue.md
    observation: 逐场景判断随机是否增加输入/历史/组合空间：9 个场景标记 tested，10 个固定小空间、deferred 或出域场景给出 not-applicable reason。新增 ut_project/tests/test_random_scenarios.py
      的 5 个 @pytest.mark.random 真实 DUT 节点（仅用 ProbeQueueEnv 事务 API 与公开同沿快照，独立 expected 字段模型，全部通过 respond/evict_done 结清并有界 finish）：test_random_probe_and_evict_field_space（48-bit
      地址/256-bit data 与 48/50-bit evict 随机全宽字段及低 6 位清零）；test_random_concurrent_arb_backpressure_occupancy_and_responses（2..8 并发
      probe+tag/data evict、随机 pipe_ready 背压、随机响应顺序与不匹配/重复/提前无效应响应、随机占用轨迹的 perf 区域与 evict 排除）；test_random_block_timing_and_recovery（随机
      update_resv_set/同块低 6 位随机 LRSC/异块 LRSC 1..3 拍阻塞与恢复）；test_random_replay_count_and_retry_ready_delay（随机 1..3 次 replay、随机 evict
      占用 retry_ready 抑制与字段保持重发）；test_random_evict_done_merge_priority_and_forced_replay（随机 evict 字段/probe_id/done 顺序、外部 probe_resp
      与 done_resp 竞争、tag 优先于 data 与强制 replay 重发）。随机种子来自 pytest 选项 toffee_ut_seed（conftest.requested_seed 读取并校验 1..2^31-1，DUTProbeQueue([f"+verilator+seed+{seed}"])
      构造参数接线，同时声明 user_property）。定向 RunToffee(targets=[tests/test_random_scenarios.py], seed=271093) 回执 results/20261225T133431Z-72c34c54
      为 5 PASS / 0 FAIL；其后全量 results/20261225T133614Z-28730f6e（40 PASS）在覆盖补测后由当前签名全量 results/20261225T134724Z-af3cf9b2 取代（full_selection=true，seed 271093，41 PASS / 0 FAIL，功能覆盖 11
      组 100%）：上述 5 个节点全部在册且 roles=[random]、各节点 scenario 标记与 random.strategies 一致、declared_native_seed=271093、requested_seed=271093、真实原生
      DUT DUTProbeQueue，call 阶段均 passed；既有 35 个节点无回归。
    next_action: 保留随机节点、定向回执 results/20261225T133431Z-72c34c54 与当前签名全量回执 results/20261225T134724Z-af3cf9b2；后续若新增随机场景或改动 fixture 种子接线/输入域，需重新定向并发布全量复核。随机不替代独立 expected
      与定向关键组合；OPEN-001..005 与 OP-01..20 保持未确认，不宣称硬件通过。
    strategies:
    - scenario: PQ-SCN-ACCEPT-ALLOC
      status: not-applicable
      reason: 占用数 0..8 与最低空闲分配是固定小规模可穷举空间；定向 test_probe_accept_alloc_full_ready_zero_and_reuse 已覆盖 0..8 占用、满占用 ready=0、释放非最低槽后最低空闲重分配与
        9 笔全链结清，随机不增加新的输入取值或独立结果域；并发压力由 PQ-SCN-ARB-ORDER-HOLD 随机节点承接。
    - scenario: PQ-SCN-PROBE-VADDR
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_probe_and_evict_field_space
    - scenario: PQ-SCN-PROBE-FIELDS
      status: not-applicable
      reason: param∈{0,1,2} × need_data∈{0,1} 仅 6 个合法组合；定向 test_probe_fields_param_and_need_data 已逐组合比较全部字段，随机不增加组合空间；随机全宽字段输入由
        PROBE-VADDR/EVICT-REQ 随机节点覆盖。
    - scenario: PQ-SCN-LRSC-BLOCK
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_block_timing_and_recovery
    - scenario: PQ-SCN-RESVSET-BLOCK
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_block_timing_and_recovery
    - scenario: PQ-SCN-RESP-COMPLETE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_concurrent_arb_backpressure_occupancy_and_responses
    - scenario: PQ-SCN-RESP-REPLAY
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_replay_count_and_retry_ready_delay
    - scenario: PQ-SCN-EVICT-REQ
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_probe_and_evict_field_space
    - scenario: PQ-SCN-EVICT-DONE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_evict_done_merge_priority_and_forced_replay
    - scenario: PQ-SCN-ARB-ORDER-HOLD
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_concurrent_arb_backpressure_occupancy_and_responses
    - scenario: PQ-SCN-PERF-EVENTS
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_concurrent_arb_backpressure_occupancy_and_responses
    - scenario: PQ-SCN-RESET
      status: not-applicable
      reason: 复位生效沿、在途取消与无复位寄存器边界保持 OPEN-003/OPEN-005 未确认，随机不能补造独立 expected；定向 test_reset_no_inflight_inflight_and_selected
        已覆盖可观察候选清 0 与释放后 ready 恢复；在途复位场景 PQ-SCN-RESET-INFLIGHT 为 deferred。
    - scenario: PQ-SCN-LEGAL-DOMAIN
      status: not-applicable
      reason: 合法域是准入前提、断言裁剪是源码/端口静态对照，随机不增加静态对照空间且非法探针不作反例或覆盖信用（OPEN-001）；合法全宽随机字段由 PROBE-VADDR/EVICT-REQ 随机节点承接。
    - scenario: PQ-SCN-RESET-INFLIGHT
      status: not-applicable
      reason: 场景为 deferred：OPEN-003/OPEN-005 未确认复位生效沿与在途取消语义，无独立 expected；随机不能补造 oracle，需 owner 书面确认后另行补场景。
    - scenario: PQ-SCN-OOD-PROBEACK
      status: not-applicable
      reason: 出域：MainPipe probe 执行与 C 通道 ProbeAck/Release 由父块/DCache 顶层承接，本独立 DUT 无端到端观察端口，随机在本层无独立 expected。
    - scenario: PQ-SCN-OOD-EVICT-EXEC
      status: not-applicable
      reason: 出域：实际淘汰执行与 io_evict_done 产生由 MainPipe/WBQ/父块承接，本层只验证 evict 排队与响应回收，随机不增加本层可观察结果域。
    - scenario: PQ-SCN-OOD-LRSC-STATE
      status: not-applicable
      reason: 出域：LR/SC 保留集合维护由父块承接，本层只消费 io_lrsc_locked_block_* 输入，随机不增加本层保留状态语义。
    - scenario: PQ-SCN-OOD-PERF-AGG
      status: not-applicable
      reason: 出域：perf 汇总与 CSR 上报由父块/CSR 承接，本层只产生 6-bit 事件输出，随机不增加本层上报语义。
    - scenario: PQ-SCN-OOD-ILLEGAL-PROBE
      status: not-applicable
      reason: 出域：生成 RTL 无断言与拒绝端口，合法输入域由父块/上游保证（OPEN-001/OP-01/OP-15）；非法输入不作本层反例或覆盖信用。
  line_coverage:
    run: results/20261225T134724Z-af3cf9b2
    source: ut_project/docs/spec/design/ProbeQueue.md
    observation: 'Reviewed current signed full run results/20261225T134724Z-af3cf9b2 (41 PASS / 0 FAIL, full_selection=true,
      seed 271093, build 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42; functional coverage 11 groups 100%).
      Native metrics: line 132/134 (98.51%), branch 22/26 (84.62%), toggle 3820/3987 (95.81%). Bidirectional reconciliation
      against prior full results/20261225T133614Z-28730f6e: 43 toggle new hits from targeted run results/20261225T134643Z-1d2f7cbd
      (new legal test tests/test_coverage_closure.py::test_probe_all_slots_full_width_field_toggle), 0 returned-to-zero, line/branch
      zeros unchanged. All 173 remaining zeros are structurally constant or unreachable: 2 generated-wrapper DPI finish stub
      lines, 4 initial-block reset-else branches under RANDOMIZE_REG_INIT with reset=1 from time zero, and 167 constant bits
      fixed by the design contract (probe vaddr high 36 bits, cmd 0/5''h10 encodings, id high 3 bits, perf {5''h0,event} high
      5 bits).'
    next_action: Retain these structural justified dispositions and current signed full run; rerun/re-audit only if RTL, build
      configuration, wrapper or reset contract changes. OPEN-001..005 and OP-01..20 remain unconfirmed; no hardware pass is
      claimed.
    uncovered:
    - metric: branch
      build: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42
      source: /home/piyan/XS/workspace/output/task-000009/workspace/ProbeQueue/EccEvictEntry.sv
      line: 124
      group:
        scope: source-line
      status: justified
      reason: Implicit else of if(reset) in the RANDOMIZE_REG_INIT initial block (EccEvictEntry.sv:108-126). env/agent.py:316-327
        asserts reset=1 from time zero before any clock edge, so the reset=0 initial path is unreachable under the legal reset
        contract in this build; simulator init scaffolding, not functional RTL.
    - metric: branch
      build: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42
      source: /home/piyan/XS/workspace/output/task-000009/workspace/ProbeQueue/EccEvictEntry_1.sv
      line: 124
      group:
        scope: source-line
      status: justified
      reason: Implicit else of if(reset) in the RANDOMIZE_REG_INIT initial block (EccEvictEntry_1.sv:108-126). env/agent.py:316-327
        asserts reset=1 from time zero before any clock edge, so the reset=0 initial path is unreachable under the legal reset
        contract in this build; simulator init scaffolding, not functional RTL.
    - metric: branch
      build: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42
      source: /home/piyan/XS/workspace/output/task-000009/workspace/ProbeQueue/ProbeEntry.sv
      line: 132
      group:
        scope: source-line
      status: justified
      reason: Implicit else of if(reset) in the RANDOMIZE_REG_INIT initial block (ProbeEntry.sv:116-136). env/agent.py:316-327
        asserts reset=1 from time zero before any clock edge, so the reset=0 initial path is unreachable under the legal reset
        contract in this build; simulator init scaffolding, not functional RTL.
    - metric: branch
      build: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42
      source: /home/piyan/XS/workspace/output/task-000009/workspace/ut_project/dut/ProbeQueue/ProbeQueue.sv
      line: 358
      group:
        scope: source-line
      status: justified
      reason: Implicit else of if(reset) in the RANDOMIZE_REG_INIT initial block (ProbeQueue.sv:325-360). env/agent.py:316-327
        asserts reset=1 from time zero before any clock edge, so the reset=0 initial path is unreachable under the legal reset
        contract in this build; simulator init scaffolding, not functional RTL.
    - metric: line
      build: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42
      source: /home/piyan/XS/workspace/output/task-000009/workspace/ut_project/dut/ProbeQueue/ProbeQueue_top.sv
      line: 117
      status: justified
      reason: 'Build-generated Verilator harness wrapper (ut_project/dut/ProbeQueue/ProbeQueue_top.sv is not part of ProbeQueue/filelist.f
        RTL): lines 117-118 are the exported DPI-C finish_PfBDHP7HYph stub (lines 116-119). The Python DUT Finish() calls DutUnifiedBase.Finish(),
        never this SV function, and no legal DUT stimulus can invoke it; it is harness scaffolding, not ProbeQueue functional
        logic.'
    - metric: line
      build: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42
      source: /home/piyan/XS/workspace/output/task-000009/workspace/ut_project/dut/ProbeQueue/ProbeQueue_top.sv
      line: 118
      status: justified
      reason: 'Build-generated Verilator harness wrapper (ut_project/dut/ProbeQueue/ProbeQueue_top.sv is not part of ProbeQueue/filelist.f
        RTL): lines 117-118 are the exported DPI-C finish_PfBDHP7HYph stub (lines 116-119). The Python DUT Finish() calls DutUnifiedBase.Finish(),
        never this SV function, and no legal DUT stimulus can invoke it; it is harness scaffolding, not ProbeQueue functional
        logic.'
    - metric: toggle
      build: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42
      source: /home/piyan/XS/workspace/output/task-000009/workspace/ProbeQueue/EccEvictEntry_1.sv
      line: 63
      group:
        scope: source-line
      status: justified
      reason: All zero points are io_pipe_req_bits_id[3] and [5] of dataEvict. Design spec ProbeQueue.md interface table fixes
        io_pipe_req_bits_id = {3'b0, entry/probe_id} (high 3 bits [5:3] always zero); EccEvictEntry_1.sv:137 assigns {3'h0,
        req_probe_id}, so no legal request can set these bits.
    - metric: toggle
      build: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42
      source: /home/piyan/XS/workspace/output/task-000009/workspace/ProbeQueue/ProbeEntry.sv
      line: 52
      group:
        scope: source-line
      status: justified
      reason: All 23 zero points are ProbeEntry.io_req_bits_vaddr bits in [49:14]. ProbeQueue.sv:227-228 drives entries_7_io_req_bits_vaddr
        = {36'h0, io_mem_probe_bits_data[2:1], io_mem_probe_bits_address[11:0]}; design spec ProbeQueue.md interface table/OP-03
        fixes the probe vaddr high 36 bits [49:14] constant zero, so no legal probe stimulus can toggle them.
    - metric: toggle
      build: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42
      source: /home/piyan/XS/workspace/output/task-000009/workspace/ProbeQueue/RRArbiter10_MainPipeReq.sv
      line: 52
      group:
        scope: source-line
      status: justified
      reason: All selected zero points are probe-entry vaddr bits in [49:14] on RRArbiter10_MainPipeReq inputs io_in_0..io_in_7
        (lines 52/59/66/73/80/87/94/101). ProbeQueue.sv:227-228 constructs probe vaddr as {36'h0, data[2:1], addr[11:0]}; design
        spec ProbeQueue.md interface table/OP-03 fixes bits [49:14] constant zero, so no legal stimulus can toggle them.
    - metric: toggle
      build: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42
      source: /home/piyan/XS/workspace/output/task-000009/workspace/ProbeQueue/RRArbiter10_MainPipeReq.sv
      line: 59
      group:
        scope: source-line
      status: justified
      reason: All selected zero points are probe-entry vaddr bits in [49:14] on RRArbiter10_MainPipeReq inputs io_in_0..io_in_7
        (lines 52/59/66/73/80/87/94/101). ProbeQueue.sv:227-228 constructs probe vaddr as {36'h0, data[2:1], addr[11:0]}; design
        spec ProbeQueue.md interface table/OP-03 fixes bits [49:14] constant zero, so no legal stimulus can toggle them.
    - metric: toggle
      build: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42
      source: /home/piyan/XS/workspace/output/task-000009/workspace/ProbeQueue/RRArbiter10_MainPipeReq.sv
      line: 66
      group:
        scope: source-line
      status: justified
      reason: All selected zero points are probe-entry vaddr bits in [49:14] on RRArbiter10_MainPipeReq inputs io_in_0..io_in_7
        (lines 52/59/66/73/80/87/94/101). ProbeQueue.sv:227-228 constructs probe vaddr as {36'h0, data[2:1], addr[11:0]}; design
        spec ProbeQueue.md interface table/OP-03 fixes bits [49:14] constant zero, so no legal stimulus can toggle them.
    - metric: toggle
      build: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42
      source: /home/piyan/XS/workspace/output/task-000009/workspace/ProbeQueue/RRArbiter10_MainPipeReq.sv
      line: 73
      group:
        scope: source-line
      status: justified
      reason: All selected zero points are probe-entry vaddr bits in [49:14] on RRArbiter10_MainPipeReq inputs io_in_0..io_in_7
        (lines 52/59/66/73/80/87/94/101). ProbeQueue.sv:227-228 constructs probe vaddr as {36'h0, data[2:1], addr[11:0]}; design
        spec ProbeQueue.md interface table/OP-03 fixes bits [49:14] constant zero, so no legal stimulus can toggle them.
    - metric: toggle
      build: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42
      source: /home/piyan/XS/workspace/output/task-000009/workspace/ProbeQueue/RRArbiter10_MainPipeReq.sv
      line: 80
      group:
        scope: source-line
      status: justified
      reason: All selected zero points are probe-entry vaddr bits in [49:14] on RRArbiter10_MainPipeReq inputs io_in_0..io_in_7
        (lines 52/59/66/73/80/87/94/101). ProbeQueue.sv:227-228 constructs probe vaddr as {36'h0, data[2:1], addr[11:0]}; design
        spec ProbeQueue.md interface table/OP-03 fixes bits [49:14] constant zero, so no legal stimulus can toggle them.
    - metric: toggle
      build: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42
      source: /home/piyan/XS/workspace/output/task-000009/workspace/ProbeQueue/RRArbiter10_MainPipeReq.sv
      line: 87
      group:
        scope: source-line
      status: justified
      reason: All selected zero points are probe-entry vaddr bits in [49:14] on RRArbiter10_MainPipeReq inputs io_in_0..io_in_7
        (lines 52/59/66/73/80/87/94/101). ProbeQueue.sv:227-228 constructs probe vaddr as {36'h0, data[2:1], addr[11:0]}; design
        spec ProbeQueue.md interface table/OP-03 fixes bits [49:14] constant zero, so no legal stimulus can toggle them.
    - metric: toggle
      build: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42
      source: /home/piyan/XS/workspace/output/task-000009/workspace/ProbeQueue/RRArbiter10_MainPipeReq.sv
      line: 94
      group:
        scope: source-line
      status: justified
      reason: All selected zero points are probe-entry vaddr bits in [49:14] on RRArbiter10_MainPipeReq inputs io_in_0..io_in_7
        (lines 52/59/66/73/80/87/94/101). ProbeQueue.sv:227-228 constructs probe vaddr as {36'h0, data[2:1], addr[11:0]}; design
        spec ProbeQueue.md interface table/OP-03 fixes bits [49:14] constant zero, so no legal stimulus can toggle them.
    - metric: toggle
      build: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42
      source: /home/piyan/XS/workspace/output/task-000009/workspace/ProbeQueue/RRArbiter10_MainPipeReq.sv
      line: 101
      group:
        scope: source-line
      status: justified
      reason: All selected zero points are probe-entry vaddr bits in [49:14] on RRArbiter10_MainPipeReq inputs io_in_0..io_in_7
        (lines 52/59/66/73/80/87/94/101). ProbeQueue.sv:227-228 constructs probe vaddr as {36'h0, data[2:1], addr[11:0]}; design
        spec ProbeQueue.md interface table/OP-03 fixes bits [49:14] constant zero, so no legal stimulus can toggle them.
    - metric: toggle
      build: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42
      source: /home/piyan/XS/workspace/output/task-000009/workspace/ProbeQueue/RRArbiter10_MainPipeReq.sv
      line: 117
      group:
        scope: source-line
      status: justified
      reason: Zero points are io_in_9_bits_id[3] and [5] for dataEvict. Design spec ProbeQueue.md interface table fixes io_pipe_req_bits_id
        = {3'b0, probe_id}; EccEvictEntry_1.sv:137 assigns {3'h0, req_probe_id}, so high id bits [3],[5] are constant 0 for
        every legal evict request.
    - metric: toggle
      build: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42
      source: /home/piyan/XS/workspace/output/task-000009/workspace/ProbeQueue/RRArbiter10_MainPipeReq.sv
      line: 129
      group:
        scope: source-line
      status: justified
      reason: Zero point is io_out_bits_id[4]. Every arbiter input id has high 3 bits [5:3] constant 0 by design spec ProbeQueue.md
        interface table (io_pipe_req_bits_id = {3'b0, entry/probe_id}; ProbeEntry.sv:147, EccEvictEntry.sv:137), so out id bit
        [4] is constant 0.
    - metric: toggle
      build: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42
      source: /home/piyan/XS/workspace/output/task-000009/workspace/ut_project/dut/ProbeQueue/ProbeQueue.sv
      line: 78
      group:
        scope: source-line
      status: justified
      reason: Zero points are io_pipe_req_bits_cmd[0] and [2]. Design spec ProbeQueue.md interface table fixes probe cmd=5'h0
        and evict cmd=5'h10 (M_FLUSH), so bits [0],[2] are constant 0 for every legal request.
    - metric: toggle
      build: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42
      source: /home/piyan/XS/workspace/output/task-000009/workspace/ut_project/dut/ProbeQueue/ProbeQueue.sv
      line: 81
      group:
        scope: source-line
      status: justified
      reason: Zero point is io_pipe_req_bits_id[5]. Design spec ProbeQueue.md interface table fixes io_pipe_req_bits_id = {3'b0,
        entry/probe_id}, so high id bit [5] is constant 0 for every legal request.
    - metric: toggle
      build: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42
      source: /home/piyan/XS/workspace/output/task-000009/workspace/ut_project/dut/ProbeQueue/ProbeQueue.sv
      line: 90
      group:
        scope: source-line
      status: justified
      reason: All zero points are io_perf_0..4_value bits in [5:1]. Design spec ProbeQueue.md interface table/OP-11 fixes each
        perf output as 6-bit {5'h0, event} (1-bit boolean event); ProbeQueue.sv:722-726 assigns {5'h0, io_perf_*_value_REG_1},
        so high 5 bits [5:1] are constant 0 for any legal stimulus.
    - metric: toggle
      build: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42
      source: /home/piyan/XS/workspace/output/task-000009/workspace/ut_project/dut/ProbeQueue/ProbeQueue.sv
      line: 91
      group:
        scope: source-line
      status: justified
      reason: All zero points are io_perf_0..4_value bits in [5:1]. Design spec ProbeQueue.md interface table/OP-11 fixes each
        perf output as 6-bit {5'h0, event} (1-bit boolean event); ProbeQueue.sv:722-726 assigns {5'h0, io_perf_*_value_REG_1},
        so high 5 bits [5:1] are constant 0 for any legal stimulus.
    - metric: toggle
      build: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42
      source: /home/piyan/XS/workspace/output/task-000009/workspace/ut_project/dut/ProbeQueue/ProbeQueue.sv
      line: 92
      group:
        scope: source-line
      status: justified
      reason: All zero points are io_perf_0..4_value bits in [5:1]. Design spec ProbeQueue.md interface table/OP-11 fixes each
        perf output as 6-bit {5'h0, event} (1-bit boolean event); ProbeQueue.sv:722-726 assigns {5'h0, io_perf_*_value_REG_1},
        so high 5 bits [5:1] are constant 0 for any legal stimulus.
    - metric: toggle
      build: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42
      source: /home/piyan/XS/workspace/output/task-000009/workspace/ut_project/dut/ProbeQueue/ProbeQueue.sv
      line: 93
      group:
        scope: source-line
      status: justified
      reason: All zero points are io_perf_0..4_value bits in [5:1]. Design spec ProbeQueue.md interface table/OP-11 fixes each
        perf output as 6-bit {5'h0, event} (1-bit boolean event); ProbeQueue.sv:722-726 assigns {5'h0, io_perf_*_value_REG_1},
        so high 5 bits [5:1] are constant 0 for any legal stimulus.
    - metric: toggle
      build: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42
      source: /home/piyan/XS/workspace/output/task-000009/workspace/ut_project/dut/ProbeQueue/ProbeQueue.sv
      line: 94
      group:
        scope: source-line
      status: justified
      reason: All zero points are io_perf_0..4_value bits in [5:1]. Design spec ProbeQueue.md interface table/OP-11 fixes each
        perf output as 6-bit {5'h0, event} (1-bit boolean event); ProbeQueue.sv:722-726 assigns {5'h0, io_perf_*_value_REG_1},
        so high 5 bits [5:1] are constant 0 for any legal stimulus.
    - metric: toggle
      build: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42
      source: /home/piyan/XS/workspace/output/task-000009/workspace/ut_project/dut/ProbeQueue/ProbeQueue.sv
      line: 227
      group:
        scope: source-line
      status: justified
      reason: All 23 zero points are entries_7_io_req_bits_vaddr bits in [49:14]. ProbeQueue.sv:227-228 defines this wire as
        {36'h0, io_mem_probe_bits_data[2:1], io_mem_probe_bits_address[11:0]}; design spec ProbeQueue.md interface table/OP-03
        fixes the probe vaddr high 36 bits constant zero, so no legal stimulus can toggle them.
    - metric: toggle
      build: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42
      source: /home/piyan/XS/workspace/output/task-000009/workspace/ut_project/dut/ProbeQueue/ProbeQueue.sv
      line: 244
      group:
        scope: source-line
      status: justified
      reason: Zero point is selected_req_bits_cmd[3]. Design spec ProbeQueue.md interface table fixes probe cmd=5'h0 and evict
        cmd=5'h10 (M_FLUSH), so cmd bit 3 is constant 0 for every legal request.
    - metric: toggle
      build: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42
      source: /home/piyan/XS/workspace/output/task-000009/workspace/ut_project/dut/ProbeQueue/ProbeQueue.sv
      line: 247
      group:
        scope: source-line
      status: justified
      reason: Zero point is selected_req_bits_id[5]. Design spec ProbeQueue.md interface table fixes io_pipe_req_bits_id = {3'b0,
        entry/probe_id}, so high id bit [5] is constant 0 for every legal request (ProbeEntry.sv:147, EccEvictEntry.sv:137).
    - metric: toggle
      build: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42
      source: /home/piyan/XS/workspace/output/task-000009/workspace/ut_project/dut/ProbeQueue/ProbeQueue_top.sv
      line: 35
      group:
        scope: source-line
      status: justified
      reason: Zero points are top-level io_pipe_req_bits_cmd[0] and [2]. Design spec ProbeQueue.md interface table fixes probe
        cmd=5'h0 and evict cmd=5'h10 (M_FLUSH), so bits [0],[2] are constant 0 for every legal request.
    - metric: toggle
      build: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42
      source: /home/piyan/XS/workspace/output/task-000009/workspace/ut_project/dut/ProbeQueue/ProbeQueue_top.sv
      line: 38
      group:
        scope: source-line
      status: justified
      reason: Zero point is top-level io_pipe_req_bits_id[5]. Design spec ProbeQueue.md interface table fixes io_pipe_req_bits_id
        = {3'b0, entry/probe_id}, so high id bit [5] is constant 0 for every legal request.
    - metric: toggle
      build: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42
      source: /home/piyan/XS/workspace/output/task-000009/workspace/ut_project/dut/ProbeQueue/ProbeQueue_top.sv
      line: 47
      group:
        scope: source-line
      status: justified
      reason: All zero points are top-level io_perf_0..4_value bits in [5:1]. Design spec ProbeQueue.md interface table/OP-11
        fixes each perf output as 6-bit {5'h0, event} (1-bit boolean event); ProbeQueue.sv:722-726 zero-extends the event, so
        high 5 bits [5:1] are constant 0 for any legal stimulus.
    - metric: toggle
      build: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42
      source: /home/piyan/XS/workspace/output/task-000009/workspace/ut_project/dut/ProbeQueue/ProbeQueue_top.sv
      line: 48
      group:
        scope: source-line
      status: justified
      reason: All zero points are top-level io_perf_0..4_value bits in [5:1]. Design spec ProbeQueue.md interface table/OP-11
        fixes each perf output as 6-bit {5'h0, event} (1-bit boolean event); ProbeQueue.sv:722-726 zero-extends the event, so
        high 5 bits [5:1] are constant 0 for any legal stimulus.
    - metric: toggle
      build: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42
      source: /home/piyan/XS/workspace/output/task-000009/workspace/ut_project/dut/ProbeQueue/ProbeQueue_top.sv
      line: 49
      group:
        scope: source-line
      status: justified
      reason: All zero points are top-level io_perf_0..4_value bits in [5:1]. Design spec ProbeQueue.md interface table/OP-11
        fixes each perf output as 6-bit {5'h0, event} (1-bit boolean event); ProbeQueue.sv:722-726 zero-extends the event, so
        high 5 bits [5:1] are constant 0 for any legal stimulus.
    - metric: toggle
      build: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42
      source: /home/piyan/XS/workspace/output/task-000009/workspace/ut_project/dut/ProbeQueue/ProbeQueue_top.sv
      line: 50
      group:
        scope: source-line
      status: justified
      reason: All zero points are top-level io_perf_0..4_value bits in [5:1]. Design spec ProbeQueue.md interface table/OP-11
        fixes each perf output as 6-bit {5'h0, event} (1-bit boolean event); ProbeQueue.sv:722-726 zero-extends the event, so
        high 5 bits [5:1] are constant 0 for any legal stimulus.
    - metric: toggle
      build: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42
      source: /home/piyan/XS/workspace/output/task-000009/workspace/ut_project/dut/ProbeQueue/ProbeQueue_top.sv
      line: 51
      group:
        scope: source-line
      status: justified
      reason: All zero points are top-level io_perf_0..4_value bits in [5:1]. Design spec ProbeQueue.md interface table/OP-11
        fixes each perf output as 6-bit {5'h0, event} (1-bit boolean event); ProbeQueue.sv:722-726 zero-extends the event, so
        high 5 bits [5:1] are constant 0 for any legal stimulus.
  review:
    run: results/20261225T134724Z-af3cf9b2
    source: ut_project/docs/spec/verification/ProbeQueue.md
    observation: 'Full-scope reconciliation against the current signed full run results/20261225T134724Z-af3cf9b2
      (41 PASS / 0 FAIL, full_selection=true, requested seed 271093, build 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42,
      functional coverage 11 groups at 100%, collection_complete=true). Structural audits via UTProject audit:
      groups ok=true, checkpoints ok=true, refine ok=true; line_map was not checked because document_mode=derive and
      UTProject inspect returned documents={} with no physical input documents. Requirements PQ-REQ-001..011,
      behavior groups, checkpoints and the scenario matrix are reconciled against the design and verification specs;
      all 11 active scenarios retain real-DUT nodeids with independent inferred expected values, real field comparison
      on the io_pipe_req handshake and bounded completion settlement in the current full run (refine_tests reviewed and
      updated to the current run; prior 35 nodeids remain PASS plus 5 random and 1 coverage-closure node). Static
      candidates remain 6 items in docs/reviews/ProbeQueue-static-review.md: S-RESP-SAMECYCLE-1 is scope-limited
      ruled-out with current-run dynamic evidence at tests/test_basic_api.py::test_probe_response_complete_ignores_early_and_mismatched;
      S-EVICT-SAMECYCLE-1, S-LRSC-EVICT-1, S-PERF-RESET-1, S-RESET-PAYLOAD-1 and S-ARB-RESET-1 remain unconfirmed with
      missing owner/parent contracts and next experiments recorded, no rtl bug classification and no bug report.
      Functional coverage of the current full run was rechecked: 11 groups all goal_met=true, items_goal_met=true,
      coverage 100.0, collection_complete=true. Random audit ok=true: 5 @pytest.mark.random nodes appear in the
      current full run with declared_native_seed 271093, and 10 not-applicable strategies retain reasons. Enabled
      native coverage audit ok=true with 35 justified dispositions bound to build
      2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42: line 132/134 (98.51%, effective 100%, 2 justified),
      branch 22/26 (84.62%, effective 100%, 4 justified), toggle 3820/3987 (95.81%, effective 100%, 167 justified).
      Residuals continuously disclosed and not claimed as PASS: OPEN-001..005 remain open, OP-01..OP-20 observation
      gaps remain, PQ-SCN-RESET-INFLIGHT remains deferred, the 5 out-of-domain scenarios (PQ-SCN-OOD-PROBEACK,
      PQ-SCN-OOD-EVICT-EXEC, PQ-SCN-OOD-LRSC-STATE, PQ-SCN-OOD-PERF-AGG, PQ-SCN-OOD-ILLEGAL-PROBE) remain excluded,
      and facility selftests plus observation limits (no B source/opcode or invalid-probe error port, no internal
      state or done_resp observation, valid=0 payload not sampled, no independent signed specification) remain
      disclosed. No real gap conflicts with the automatic summary: the full run is green with these disclosed
      residuals; this is report delivery only and no hardware pass is claimed.'
    next_action: 'Retain the current signed full run results/20261225T134724Z-af3cf9b2 and reuse the refine_tests,
      random and line_coverage reviews; obtain design-owner confirmation for OPEN-001..005 and OP-01..OP-20 before
      upgrading inferred/open requirements or closing deferred/out-of-domain gaps; rerun only if the specification,
      RTL, build configuration or verification inputs change. Do not claim hardware pass while these residuals remain.'
```
