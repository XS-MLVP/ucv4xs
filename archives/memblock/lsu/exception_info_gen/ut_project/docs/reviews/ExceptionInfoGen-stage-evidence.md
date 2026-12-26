
# ExceptionInfoGen stage_evidence

```yaml
kind: stage_evidence
dut: "ExceptionInfoGen"
reviews:
  refine_tests:
    run: results/20261226T070340Z-87481832
    source: ut_project/docs/spec/verification/ExceptionInfoGen.md
    observation: 'Current full RunToffee run results/20261226T070340Z-87481832 (seed 44741, full_selection=true) executed 73 nodes:
      73 PASS, 0 FAIL (same 73-node selection as prior full; non-selftest functional native cases plus selftests); functional
      coverage report coverage=100.0 covered=true with 10 groups (manifest functional_groups=10, coverage_complete=true); only
      weight=0 diagnostic tie_order_diag is 50% and does not count toward the goal. Acceptance-review corrections now verified
      on this run: (1) test_random_scenarios.py::test_random_hist_clear_load no longer records ut_check(''M-HIST-CLEAR-HIT-NOOUT'')
      under S-HIST-CLEAR-LOAD; that prerequisite output-hold check is a direct equality assert and the node records only its owned
      M-HIST-CLEAR-THEN-NOOUT-LOAD comparisons, while M-HIST-CLEAR-HIT-NOOUT remains compared by the S-HIST-REDIRECT-CONFLICT
      directed, closure and random nodes; (2) the 28 gap matrix cells previously listed under active scenarios are now owned by
      10 deferred scenarios (S-IN-ADMIT-OPEN, S-FLUSH-OPEN, S-SEL-OLDEST-OPEN, S-SEL-TIE-OPEN, S-HIST-UPDATE-OPEN, S-RESET-OPEN,
      S-VA-EXT-OPEN, S-OUT-PASS-OPEN, S-OBS-VALID-OPEN, S-OBS-PORT-OPEN) with explicit reasons/completion; active scenarios keep
      all 68 planned cells unchanged and contain no gap cells. No gap was deleted, no planned comparison was removed and no threshold
      was lowered. Reviewed assertions and completion obligations per scenario: each active scenario compares the three exported
      outputs via ut_check against the independent inferred model/ORA formulas after bounded cycles and calls env.finish() with
      completed=true; expectations come from ut_project/model.py and ut_project/ports.py, not DUT state. Checker self-tests cover
      known-good pass and single-bit restored-fault failure at the comparison point (tests/test_env_selftest.py). Still unverified/open
      (documented in design/verification specs, no fabricated credit): tie-break order and uopIdx, unexported valid/currentValid/vstart/vl/robIdx,
      reset/uninitialized register expectations and build macro contract, illegal CSR encoding semantics, and independent RobPtr/flush/VA
      architecture contracts.'
    next_action: Keep the 73-node full run results/20261226T070340Z-87481832 as the current valid full evidence for delivery summary;
      keep inferred/open gaps listed in verification spec without claiming confirmed external contract.
  random:
    source: ut_project/docs/spec/verification/ExceptionInfoGen.md#4-大空间抽样与定向覆盖理由
    observation: '17 seeded @pytest.mark.random real-DUT nodes in ut_project/tests/test_random_scenarios.py cover the active random-applicable
      scenarios S-ADMIT-*, S-FLUSH-RELATION/STAGES/WRAP, S-SEL-GROUP/CROSS/AGE-BOUNDARY, S-HIST-REPLACE-HOLD/CLEAR-LOAD/REDIRECT-CONFLICT,
      S-VA-MODE-SWEEP/BOUNDARY/INVALID-CSR and S-OUT-PASS-THRU/CSR-ISOLATION. Random scope adds arbitrary exported exceptionVec
      masks, 64-bit vaddr/gpaddr payloads, legal CSR combinations, 2..8-port concurrent requests, boundary-biased circular robIdx/isFormer,
      redirect relation/stage/wrap combinations, and multi-cycle history sequences; expectations come from ut_project/model.py
      and comparisons use the scenario matrix ids via ut_check. Replay wiring verified: conftest native_dut reads toffee_ut_seed
      and passes +verilator+seed+{seed}; tests seed Python random.Random from the same option. Current full run results/20261226T070340Z-87481832
      (seed 44741, full_selection=true) has 73 PASS / 0 FAIL including all 17 random nodes. The 10 deferred scenarios (S-IN-ADMIT-OPEN,
      S-FLUSH-OPEN, S-SEL-OLDEST-OPEN, S-SEL-TIE-OPEN, S-HIST-UPDATE-OPEN, S-RESET-OPEN, S-VA-EXT-OPEN, S-OUT-PASS-OPEN, S-OBS-VALID-OPEN,
      S-OBS-PORT-OPEN) are not-applicable to random sampling because each carries an unresolved independent-contract/observation
      gap and has no independently judgeable random outcome beyond the directed active scenarios; they remain gap. The clear-load
      random node keeps its clear-triggering redirect output-hold check as a prerequisite assert instead of associating the S-HIST-REDIRECT-CONFLICT
      matrix id with S-HIST-CLEAR-LOAD; the fix preserves all comparisons. Earlier targeted failures in test_random_flush_wrap
      and test_random_hist_redirect_conflict were corrected test expectations (hardcoded zero/older assumptions vs inferred model
      behavior), not RTL mismatches. Newly observed inferred behavior/limitation: when currentValid=0, a flushed candidate on
      the last port of a group can surface its payload bits through the SelectOldest invalid-mux path; model matches DUT but no-outValid
      load semantics remain open/unconfirmed (M-HIST-NOOUT-LOAD-OPEN, M-FLUSH-CURRENT-VALID-OBS). Equal-value/different-flag robIdx
      age comparison is non-antisymmetric in the inferred model; independent RobPtr/flush contracts remain open (M-SEL-AGE-ORACLE-OPEN,
      M-FLUSH-FORMULA-OPEN). Remaining unverified/open scope: tie-break order and uopIdx, reset/uninitialized outputs and build
      macros, observation gaps for missing fields and port crop intent, illegal CSR semantics, and independent architecture/CSR/RobPtr
      contracts; random sampling does not close these gaps.'
    next_action: Keep the 17 @pytest.mark.random nodes replayable with task seed 44741 and the current full run; preserve the
      inferred/open residuals and do not treat not-applicable scenarios, deferred gaps or random sampling as confirmed hardware
      closure.
    strategies:
    - scenario: S-ADMIT-PORT-BASICS
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_admit_port_basics
    - scenario: S-ADMIT-PAYLOAD
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_admit_payload
    - scenario: S-ADMIT-CONCURRENT
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_admit_concurrent
    - scenario: S-FLUSH-RELATION
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_flush_relation
    - scenario: S-FLUSH-STAGES
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_flush_stages
    - scenario: S-FLUSH-WRAP
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_flush_wrap
    - scenario: S-SEL-GROUP
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_select_group
    - scenario: S-SEL-CROSS
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_select_cross
    - scenario: S-SEL-AGE-BOUNDARY
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_select_age_boundary
    - scenario: S-TIE-SAME-GROUP
      status: not-applicable
      reason: 同组并列只有 6 个端口对，且并列胜者顺序无独立合同（M-TIE-GROUP-ORDER-OPEN）；可观察义务仅为 payload 完整性和重复稳定，定向用例已覆盖，随机 payload 不增加可观察结果类。
    - scenario: S-TIE-CROSS-GROUP
      status: not-applicable
      reason: 跨组并列只有 16 个组对，且组优先级与 uopIdx 无独立合同/无端口（M-TIE-CROSS-ORDER-OPEN、M-TIE-UOPIDX-OPEN）；随机不增加可判定结果域。
    - scenario: S-HIST-REPLACE-HOLD
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_hist_replace_hold
    - scenario: S-HIST-CLEAR-LOAD
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_hist_clear_load
    - scenario: S-HIST-REDIRECT-CONFLICT
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_hist_redirect_conflict
    - scenario: S-RESET-PULSE
      status: not-applicable
      reason: 复位后未初始化输出期望、在途取消边界与构建宏配置均为 open（M-RESET-UNINIT-OUTPUT、M-RESET-CANCEL-BOUNDARY、M-RESET-CURRENT-VALID-OBS），无独立固定期望；首个候选后的流水已由定向用例覆盖，随机复位时序不增加可独立判定的结果类。
    - scenario: S-RESET-ASYNC
      status: not-applicable
      reason: 异步复位生效沿不可从端口直接观察，复位/初始化宏合同 open（M-RESET-ASYNC-OBS、M-RESET-MACRO-CONF）；定向对照已覆盖可判定的 reset/no-reset 结果，随机不增加可独立判定的结果域。
    - scenario: S-VA-MODE-SWEEP
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_va_mode_sweep
    - scenario: S-VA-BOUNDARY
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_va_boundary
    - scenario: S-VA-INVALID-CSR
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_va_invalid_csr
    - scenario: S-OUT-PASS-THRU
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_out_pass_thru
    - scenario: S-OUT-CSR-ISOLATION
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_out_csr_isolation
    - scenario: S-OBS-MISSING-FIELDS
      status: not-applicable
      reason: 生成端口清单与源码类型三向核对是静态结构检查；成对隐藏字段样本在导出端口不可区分（M-OBS-INDISTINGUISHABLE），随机隐藏原因位不增加可观察结果空间，缺失字段保持 gap。
    - scenario: S-OBS-PORT-MAP
      status: not-applicable
      reason: 逐端口 exceptionVec 导出位集合与常量连接表可穷举，定向用例已逐位核对（M-PORT-EXPOSED-BITS）；随机掩码的准入比较已由 S-ADMIT-PORT-BASICS 随机节点覆盖，裁剪意图缺口（M-PORT-CROP-OPEN）不因随机改变。
    - scenario: S-OBS-CONST-OBSERVABLE
      status: not-applicable
      reason: 仅 req_5/req_6/req_7 三个常量连接端口的可观察后果，已由定向用例穷举（M-PORT-REQ5-CONST、M-PORT-REQ6-VAEXT、M-PORT-REQ7-CONST）；随机 payload/CSR
        扩展效果已由 S-VA-MODE-SWEEP 与 S-VA-BOUNDARY 随机节点覆盖。
    - scenario: S-IN-ADMIT-OPEN
      status: not-applicable
      reason: deferred 上游 producer 同拍多异常合法域/互斥合同缺口（M-ADMIT-CONCURRENT-UNCONFIRMED），无可独立判定的随机结果域；取得合同后再补。
    - scenario: S-FLUSH-OPEN
      status: not-applicable
      reason: deferred RobPtr/redirect 协议、同拍冲突优先级与 currentValid 观察缺口，缺独立判据；随机不增加可判定结果域。
    - scenario: S-SEL-OLDEST-OPEN
      status: not-applicable
      reason: deferred RobPtr 循环年龄/isFormer 独立排序合同缺口（M-SEL-AGE-ORACLE-OPEN），随机不能替代确认的 oracle。
    - scenario: S-SEL-TIE-OPEN
      status: not-applicable
      reason: deferred tie-break 顺序合同、uopIdx 裁剪基线与端口观察缺口；随机无法判定未知并列规则。
    - scenario: S-HIST-UPDATE-OPEN
      status: not-applicable
      reason: deferred currentValid 导出、无 outValid 装载语义与同拍冲突优先级合同缺口；无独立期望可比较。
    - scenario: S-RESET-OPEN
      status: not-applicable
      reason: deferred 复位/启动合同、未初始化期望与构建初始化宏配置缺口；随机复位时序无可独立判定结果类。
    - scenario: S-VA-EXT-OPEN
      status: not-applicable
      reason: deferred 架构/CSR 模式编码与非法编码语义/优先级合同缺口；随机不能把 RTL 输出 0 变成确认 oracle。
    - scenario: S-OUT-PASS-OPEN
      status: not-applicable
      reason: deferred 消费者有效采样协议与 vstart/vl 交付合同/裁剪意图缺口，端口域无法观察。
    - scenario: S-OBS-VALID-OPEN
      status: not-applicable
      reason: deferred 隐藏字段无端口导出且缺消费者/裁剪合同；随机隐藏字段不增加可观察结果空间。
    - scenario: S-OBS-PORT-OPEN
      status: not-applicable
      reason: deferred 逐端口 exceptionVec 裁剪与常量连接意图及 uopIdx/vstart/vl 缺失基线缺口；随机不能确认裁剪意图。
  line_coverage:
    run: results/20261226T070340Z-87481832
    source: ut_project/docs/spec/design/ExceptionInfoGen.md
    observation: 'Re-reviewed the current full run results/20261226T070340Z-87481832 (73 PASS / 0 FAIL, full_selection=true, same
      build 0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29, seed 44741) after fixing cross-scenario ut_check
      ownership and moving 28 gap matrix cells to deferred scenarios per ut_contracts. Native line 277/279 (99.28%, threshold
      99% met), branch 5/6 (83.33%, below threshold), toggle 5366/5375 (99.83%, threshold 90% met) are unchanged; all 12 collected
      zeros were located with CoverageInfo points/groups and traced to the same exact RTL lines: 2 lines in the generated Picker
      wrapper finish hook, 1 branch in the simulation-only initial register block, and 9 toggle bits of the constant-0 uopIdx
      fields in s2SelectOldest. No functional DUT path or legal port stimulus is missing for these zeros; all 12 are evidenced
      non-applicable for this build/config.'
    next_action: Retain these justified dispositions with the current full run; if RTL, wrapper generation, build macros, or
      uopIdx connectivity changes, re-run CoverageInfo and re-review affected points. The broader inferred/open contract gaps
      (reset/uninitialized outputs, uopIdx/tie-break, CSR/architecture, port crop intent) remain listed in docs/spec/verification/ExceptionInfoGen.md
      §8 and are not closed by this coverage review.
    uncovered:
    - metric: branch
      build: 0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29
      source: /home/piyan/XS/workspace_new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen_continue/ut_project/dut/ExceptionInfoGen/ExceptionInfoGen.sv
      line: 974
      group:
        scope: source-line
      status: justified
      reason: This is the empty else branch of `if (reset) currentValid = 1'h0;` inside the generated time-0 register-initialization
        block guarded by `ifndef SYNTHESIS` / `ENABLE_INITIAL_REG_` / `RANDOMIZE_REG_INIT` (ExceptionInfoGen.sv lines 782-980),
        not synthesizable DUT functional logic. The else path only occurs with reset=0 at time 0 and performs no action; reset/uninitialized
        output expectations are explicitly open (docs/spec/design/ExceptionInfoGen.md §3 and §7.1 EI-RESET; docs/spec/verification/ExceptionInfoGen.md
        §8).
    - metric: line
      build: 0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29
      source: /home/piyan/XS/workspace_new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen_continue/ut_project/dut/ExceptionInfoGen/ExceptionInfoGen_top.sv
      line: 311
      status: justified
      reason: Lines 310-313 are the generated Picker top-level wrapper's exported simulator-control finish_* DPI function (function
        declaration plus $finish), not ExceptionInfoGen DUT hardware logic. No DUT input port or design path can invoke it;
        functional completion is checked by env.finish() and teardown calls xspcomm Finish, while calling this hook would terminate
        simulation rather than exercise legal DUT behavior. The DUT boundary is the io_* port interface only (docs/spec/design/ExceptionInfoGen.md
        §1.3).
    - metric: line
      build: 0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29
      source: /home/piyan/XS/workspace_new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen_continue/ut_project/dut/ExceptionInfoGen/ExceptionInfoGen_top.sv
      line: 312
      status: justified
      reason: Lines 310-313 are the generated Picker top-level wrapper's exported simulator-control finish_* DPI function (function
        declaration plus $finish), not ExceptionInfoGen DUT hardware logic. No DUT input port or design path can invoke it;
        functional completion is checked by env.finish() and teardown calls xspcomm Finish, while calling this hook would terminate
        simulation rather than exercise legal DUT behavior. The DUT boundary is the io_* port interface only (docs/spec/design/ExceptionInfoGen.md
        §1.3).
    - metric: toggle
      build: 0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29
      source: /home/piyan/XS/workspace_new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen_continue/ExceptionInfoGen/SelectOldest_2.sv
      line: 7
      group:
        scope: source-line
      status: justified
      reason: 'All nine toggle zeros in SelectOldest_2.sv lines 7/17/27 are the uopIdx fields of instance s2SelectOldest: io_in_0_bits_uopIdx[2:0]
        and io_in_1_bits_uopIdx[2:0] are structurally tied to constant 3''h0 in ExceptionInfoGen.sv lines 1363 and 1392, and
        io_out_bits_uopIdx[2:0] is muxed only from those constants. No uopIdx input port exists in this build, so every one
        of these points is constant 0 and cannot toggle (docs/spec/design/ExceptionInfoGen.md §1.2 line 39 and §7.1 OBS-3; docs/spec/verification/ExceptionInfoGen.md
        M-PORT-NO-UOPIDX). The unconfirmed uopIdx crop/tie-break contract gap remains recorded in the spec; this disposition
        records only the structural constant connection.'
    - metric: toggle
      build: 0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29
      source: /home/piyan/XS/workspace_new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen_continue/ExceptionInfoGen/SelectOldest_2.sv
      line: 17
      group:
        scope: source-line
      status: justified
      reason: 'All nine toggle zeros in SelectOldest_2.sv lines 7/17/27 are the uopIdx fields of instance s2SelectOldest: io_in_0_bits_uopIdx[2:0]
        and io_in_1_bits_uopIdx[2:0] are structurally tied to constant 3''h0 in ExceptionInfoGen.sv lines 1363 and 1392, and
        io_out_bits_uopIdx[2:0] is muxed only from those constants. No uopIdx input port exists in this build, so every one
        of these points is constant 0 and cannot toggle (docs/spec/design/ExceptionInfoGen.md §1.2 line 39 and §7.1 OBS-3; docs/spec/verification/ExceptionInfoGen.md
        M-PORT-NO-UOPIDX). The unconfirmed uopIdx crop/tie-break contract gap remains recorded in the spec; this disposition
        records only the structural constant connection.'
    - metric: toggle
      build: 0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29
      source: /home/piyan/XS/workspace_new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen_continue/ExceptionInfoGen/SelectOldest_2.sv
      line: 27
      group:
        scope: source-line
      status: justified
      reason: 'All nine toggle zeros in SelectOldest_2.sv lines 7/17/27 are the uopIdx fields of instance s2SelectOldest: io_in_0_bits_uopIdx[2:0]
        and io_in_1_bits_uopIdx[2:0] are structurally tied to constant 3''h0 in ExceptionInfoGen.sv lines 1363 and 1392, and
        io_out_bits_uopIdx[2:0] is muxed only from those constants. No uopIdx input port exists in this build, so every one
        of these points is constant 0 and cannot toggle (docs/spec/design/ExceptionInfoGen.md §1.2 line 39 and §7.1 OBS-3; docs/spec/verification/ExceptionInfoGen.md
        M-PORT-NO-UOPIDX). The unconfirmed uopIdx crop/tie-break contract gap remains recorded in the spec; this disposition
        records only the structural constant connection.'
  review:
    run: results/20261226T070340Z-87481832
    source: ut_project/docs/spec/verification/ExceptionInfoGen.md#6-场景检查点与结果矩阵
    observation: 'Pre-acceptance cross-check on current full run results/20261226T070340Z-87481832 (73 PASS / 0 FAIL, full_selection=true,
      seed 44741, build 0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29): design has 5 FG / 10 FC / 10 CK; verification
      spec has 34 scenarios = 24 active + 10 deferred and 96 behavior_matrix cells = 68 planned (all active, all compared by ut_check
      in the current full run and passing) + 28 gap (all owned by the 10 deferred scenarios S-IN-ADMIT-OPEN/S-FLUSH-OPEN/S-SEL-OLDEST-OPEN/S-SEL-TIE-OPEN/S-HIST-UPDATE-OPEN/S-RESET-OPEN/S-VA-EXT-OPEN/S-OUT-PASS-OPEN/S-OBS-VALID-OPEN/S-OBS-PORT-OPEN
      with explicit reasons; active scenarios contain no gap). All 28 gap outcomes remain disclosed and unverified; nothing deleted
      or lowered. Functional coverage is 100.0% across 10 groups with only weight=0 diagnostic tie_order_diag at 50%; native line
      99.28% (threshold met), branch 83.33% (below threshold, single justified simulation-only branch zero), toggle 99.83% (threshold
      met); all 12 native zeros are justified in reviews.line_coverage for this run (effective coverage 100% after justified dispositions).
      Static review has 16 candidates, all unconfirmed or out-of-domain; no confirmed independent requirement exists so no candidate
      can be classified rtl or ruled-out, and dynamic observations remain supported by nodeids present in the current run plus
      historical WaveInfo windows from results/20261226T063242Z-98fecd7e. Audits executed on current artifacts: groups, checkpoints,
      refine, static, static_validation, coverage_integration, random (34 strategies, 17 tested) and comprehensive checked; line_map
      is not applicable (derive mode, documents={}). Found and fixed during acceptance review: (1) UT_STAGE_EVIDENCE_MISSING for
      test_random_hist_clear_load recording M-HIST-CLEAR-HIT-NOOUT under S-HIST-CLEAR-LOAD; (2) UT_DELIVERY_MATRIX_GAP because
      28 gap cells sat under active scenarios; gaps moved to deferred scenarios, active planned comparisons unchanged, fresh full
      rerun. Current run has no FAIL/ERROR/UNCERTAIN and no open bug CASE. Disclosed residuals: all 10 requirements remain inferred/open
      (no independent ExceptionInfoGen contract; documents={}); unexported valid/currentValid/vstart/vl/robIdx/uopIdx; tie-break
      order; reset/uninitialized outputs and build macros; illegal CSR semantics; port crop/constant intent; upstream producer/consumer
      protocols; 10 deferred scenarios / 28 gap matrix cells. Overall hardware acceptance remains INCOMPLETE (delivery B report),
      not PASS.'
    next_action: Generate/refresh the delivery report via UTProject(action=summary) from the current full run and keep this review
      aligned with it; do not claim hardware acceptance until independent contracts close inferred/open requirements and deferred
      gaps. No further test rerun is needed for review-only edits.
```
