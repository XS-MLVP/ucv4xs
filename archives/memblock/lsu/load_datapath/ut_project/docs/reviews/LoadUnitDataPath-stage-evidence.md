
# LoadUnitDataPath stage_evidence

```yaml
kind: stage_evidence
dut: "LoadUnitDataPath"
reviews:
  refine_tests:
    run: results/20261226T055706Z-117417d1
    source: ut_project/docs/spec/verification/LoadUnitDataPath.md#场景与完成义务
    observation: 'Current signed full run results/20261226T055706Z-117417d1 (full_selection=true, requested seed=178762) has 59
      PASS, 0 FAIL, 0 UNCERTAIN (32 non-selftest functional cases, 27 selftest). Functional coverage is 100% for all 8 formal groups (clk_rst, pipe, merge, shift, tail, ext,
      unknown, domain) after resolving the five unmet groups from the previous full run results/20261226T052741Z-9545e474
      (87.87%). Per active scenario, tests drive the real native DUT only through the transaction env, compare both 128-bit
      S3 outputs against independent model.py functions on the shadow S3 valid beat, assert accepted==compared==passed with
      bounded finish and first-response phase tick==accepted_tick+4, and assert paired-control/boundary behavior: S-RST-INFLIGHT
      now compares a pre-reset valid beat (baseline setup reset untagged), a scenario-tagged in-flight reset clears shadow
      valid and cancels, then a post-reset transaction compares; S-RST-EMPTY has no spurious valid; S-PIPE-B2B/BUBBLE keep
      identity with gaps and the checker now reports bubble beats (bubble_no_compare) via the scenario-tagged idle cycles
      without changing pins; S-MERGE-PRIO now isolates each adjacent priority overlap on byte_0/7/8/15 plus all_16; S-MERGE-NC-MMIO/RAW-SEL/TLD/NO-RESP
      cover paired replay controls, rawData selection, TLD whole/partial/negative and mask=0 no-response; S-SHIFT-OFFSETS
      covers 0..15 and S-SHIFT-PATTERNS drives alternating_aa/alternating_55/msb_set/msb_clear/unique_bytes across offsets
      0/1/8/15; S-TAIL-PAIR covers head offsets 0..15 with both head and tail beats compared; S-EXT-* cover zero/sign/pass64/nanbox/fpWen
      pairs with high64==0; S-UNKNOWN-OBS and S-DOMAIN-LEGAL compare independent shift/extension and public-port boundary.
      One coverage-schema correction: scenario_x_merge_case required (S-MERGE-RAW-SEL, other_gating_or_single_source), which
      is unreachable under S-MERGE-RAW-SEL''s legal all-forward-mask-zero/TLD-valid-zero stimulus; changed to the reachable
      raw_only_no_forward without reducing the 10 required cross bins. Unverified/remaining: all requirements stay inferred/open
      because no independent owner contract was provided (derive mode); deferred/gap scenarios S-RST-BOUNDARY, S-MERGE-VALID-GAP,
      S-TAIL-BUBBLE, S-TAIL-RANGE, S-EXT-ENCODING-GAP, S-UNKNOWN-LEGAL, S-DOMAIN-CONTRACT-GAP remain unproven; S-PIPE-NO-HS,
      S-DOMAIN-UPSTREAM and S-DOMAIN-NO-FAULT remain na/out-of-domain; PASS shows agreement with the candidate model, not
      independent ISA correctness.'
    next_action: Keep inferred/open requirements open and obtain the independent owner/ISA/producer contracts before claiming
      hardware acceptance; no active functional coverage bin is unmet in the current full run.
  random:
    run: results/20261226T055706Z-117417d1
    source: ut_project/docs/spec/verification/LoadUnitDataPath.md#场景与完成义务
    observation: 'Current signed full run results/20261226T055706Z-117417d1 (full_selection=true, requested seed=178762) has
      59 PASS, 0 FAIL, 0 UNCERTAIN. All 12 @pytest.mark.random real-DUT nodes run against DUTLoadUnitDataPath and record declared_native_seed=178762
      equal to the run receipt seed. The root conftest native_dut fixture passes the managed --toffee-ut-seed value into +verilator+seed+<seed>
      and declares it via record_property(''toffee_ut_seed'', seed); each random test derives its reproducible stream from the
      requested_seed fixture with sha256. Random tests add genuine input/history/combination space: random back-to-back/bubble
      transaction histories (S-PIPE-B2B/BUBBLE); random overlapping masks/data across six merge priorities (S-MERGE-PRIO); random
      masks with paired NC/MMIO controls (S-MERGE-NC-MMIO); random rawData words across replay combos (S-MERGE-RAW-SEL); random
      TLD data with partial/whole and valid=0 controls (S-MERGE-TLD); random rawData with mask=0 and nonzero residual forwardData
      (S-MERGE-NO-RESP); random 128-bit data across boundary offsets (S-SHIFT-PATTERNS); random head/tail data and offsets with
      candidate tail merge (S-TAIL-PAIR); random data/sign boundaries across all encoded extension classes (S-EXT-ZERO/SIGN/PASS64/NANBOX);
      random paired 0x02/0x04 vs 0x42/0x44 fpWen controls (S-EXT-FPWEN-PAIR); random legal mixed-response/rawData-only public-port
      transactions (S-DOMAIN-LEGAL). Each random test compares both 128-bit S3 outputs against independent model.py functions
      on the shadow S3 valid beat, asserts accepted==compared==passed with zero failures/outstanding, first response at tick==accepted_tick+4,
      identity/order and high64==0; functional coverage remains 100% (covered=true) for all 8 formal groups. Exhaustive or inapplicable
      scenarios are not forced into random: S-SHIFT-OFFSETS is finite 0..15 traversal; S-RST-INFLIGHT/S-RST-EMPTY have small
      reset placements and an open release-edge boundary; S-UNKNOWN-OBS is a domain-outside observation with open legality;
      deferred/gap scenarios lack independent contracts; na/out-of-domain scenarios have no DUT ports or responsibility. All
      requirements remain inferred/open because document_mode=derive with no independent owner contract; random PASS shows agreement
      with the candidate model only, not independent ISA/producer correctness.'
    next_action: Keep inferred/open requirements and deferred/gap/na/out-of-domain scenarios open pending independent owner/ISA/producer
      contracts; no random stimulus substitutes for missing independent expected values or targeted boundary combinations.
    strategies:
    - scenario: S-RST-INFLIGHT
      status: not-applicable
      reason: In-flight reset placement is a small enumerated set (S2/S3); deterministic test_api_reset_inflight_cancels_and_recovers
        already compares pre-reset, cancelled in-flight and post-reset beats, and the reset release-edge boundary is open (S-RST-BOUNDARY);
        random payload variation is covered by the random pipe/merge/shift/extension tests.
    - scenario: S-RST-EMPTY
      status: not-applicable
      reason: Idle reset duration is a small finite parameterization with no payload; deterministic test_api_reset_empty_has_no_spurious_valid_and_new_txn_compares
        already covers empty-idle reset, no spurious valid and post-reset recovery; the release-edge boundary remains open (S-RST-BOUNDARY).
    - scenario: S-RST-BOUNDARY
      status: not-applicable
      reason: 'Deferred/gap: the independent reset/cancel contract for the release edge and in-flight cancellation is missing,
        so no confirmed legal expected output exists to randomize.'
    - scenario: S-PIPE-B2B
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_pipe_b2b_varied_sequences
    - scenario: S-PIPE-BUBBLE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_pipe_bubble_gaps
    - scenario: S-PIPE-NO-HS
      status: not-applicable
      reason: 'out-of-domain/na: DUT has no ready/valid handshake or backpressure ports; there is no legal stimulus at this
        DUT boundary.'
    - scenario: S-MERGE-PRIO
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_merge_priority_combinations
    - scenario: S-MERGE-NC-MMIO
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_merge_nc_mmio_pairs
    - scenario: S-MERGE-RAW-SEL
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_merge_raw_selection
    - scenario: S-MERGE-TLD
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_merge_tld_partial_and_gate
    - scenario: S-MERGE-NO-RESP
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_merge_no_response_raw_only
    - scenario: S-MERGE-VALID-GAP
      status: not-applicable
      reason: 'Deferred/gap: forward/rawData valid and the no-response mask=0/same-cycle alignment producer contract are missing;
        randomizing an unconfirmed input domain would fabricate legality.'
    - scenario: S-SHIFT-OFFSETS
      status: not-applicable
      reason: bankOffset 0..15 is a finite 16-value traversal already exhaustively covered by deterministic test_api_shift_offsets_all_16_compare_128_bits;
        random data-word space is covered by the S-SHIFT-PATTERNS random test.
    - scenario: S-SHIFT-PATTERNS
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_shift_patterns_boundary_offsets
    - scenario: S-TAIL-PAIR
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_tail_pairs
    - scenario: S-TAIL-BUBBLE
      status: not-applicable
      reason: 'Deferred/gap: upstream unaligned producer contract for isolated head and head-bubble pairing is missing; those
        sequences cannot be treated as legal random stimulus.'
    - scenario: S-TAIL-RANGE
      status: not-applicable
      reason: 'Deferred/gap: the legal head bankOffset range (0/8/15 boundaries) is unconfirmed; random range selection would
        assume unverified ISA semantics.'
    - scenario: S-EXT-ZERO
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_ext_encoded_classes
    - scenario: S-EXT-SIGN
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_ext_encoded_classes
    - scenario: S-EXT-PASS64
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_ext_encoded_classes
    - scenario: S-EXT-NANBOX
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_ext_encoded_classes
    - scenario: S-EXT-FPWEN-PAIR
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_ext_fpwen_pairs
    - scenario: S-EXT-ENCODING-GAP
      status: not-applicable
      reason: 'Deferred/gap: the full fuOpType encoding table and high-bit aliases are unconfirmed; randomizing unconfirmed
        aliases would assume legality.'
    - scenario: S-UNKNOWN-OBS
      status: not-applicable
      reason: Domain-outside observation with open legality (S-UNKNOWN-LEGAL); deterministic test_api_unknown_fu_op_type_observation_matches_candidate_model
        already records representative unencoded values and independent shift; random expansion cannot create a confirmed requirement.
    - scenario: S-UNKNOWN-LEGAL
      status: not-applicable
      reason: 'Deferred/gap: whether unencoded fuOpType is legal and required to output zero is unconfirmed by an owner contract.'
    - scenario: S-DOMAIN-LEGAL
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_domain_legal_mixed_and_raw_only
    - scenario: S-DOMAIN-UPSTREAM
      status: not-applicable
      reason: 'out-of-domain: upstream response generation, tail injection, kill/redirect, address/exception/permission and
        core integration are outside this DUT''s ports and responsibility.'
    - scenario: S-DOMAIN-NO-FAULT
      status: not-applicable
      reason: 'na/out-of-domain: DUT has no fault/exception output port or kill input, so no error result domain can be randomized.'
    - scenario: S-DOMAIN-CONTRACT-GAP
      status: not-applicable
      reason: 'Deferred/gap: an independent upstream LoadUnitS0/S1/S2 interface contract and legal input domain are missing
        (derive mode).'
  line_coverage:
    run: results/20261226T055706Z-117417d1
    source: ut_project/docs/spec/design/LoadUnitDataPath.md#观察点精度与缺口
    observation: 'Current signed full run results/20261226T055706Z-117417d1 (full_selection=true) has 59 PASS, 0 FAIL, build
      e66ba771637f855774771708f21e627309a783c6d3b8d43ad8f653e07db879b0. Native counters: line 263/268 (98.13%, threshold 99%),
      branch 11/12 (91.67%, threshold 99%), toggle 3154/3204 (98.44%, threshold 90%). All 56 unreviewed zero points were individually
      checked against RTL and build harness: line 694-696 and branch 693 are the unreachable time-0 initial-block reset arm;
      line 337-338 in LoadUnitDataPath_top.sv are the generated DPI finish helper outside DUT behavior; toggle line 204 and
      top line 161 zeros are structural constant-zero bits [127:64] of io_s3ShiftAndExtData. The previously zero toggle point
      s2Meta_fuOpType[11] (line 209) was closed by targeted run results/20261226T055643Z-76971f6b (S-UNKNOWN-OBS added unencoded
      observation 0xFFF with independent model expected) and the new full run confirms the hit; same-build full comparison shows
      toggle hit 3153->3154 and no regression.'
    next_action: Keep justified exclusions tied to this build and harness; if RTL, wrapper, build options or reset/DPI harness
      change, re-audit the affected zero points. All requirements remain inferred/open in derive mode pending independent owner
      contracts; no hardware acceptance is claimed.
    uncovered:
    - metric: branch
      build: e66ba771637f855774771708f21e627309a783c6d3b8d43ad8f653e07db879b0
      source: /home/piyan/XS/workspace/output/task-000042/workspace/ut_project/dut/LoadUnitDataPath/LoadUnitDataPath.sv
      line: 693
      group:
        scope: source-line
      status: justified
      reason: Generated LoadUnitDataPath.sv lines 693-697 are the `if (reset)` arm inside the Verilator time-0 initial register-init
        block (`initial` under ENABLE_INITIAL_REG_; asynchronously resetting only s2Valid/isUnalignTail/s3Valid copies of the
        always-block reset). The build wrapper constructs the DUT with reset pin default 0 (ut_project/dut/LoadUnitDataPath/__init__.py:43)
        and the initial block evaluates during model initialization before any clock-driven testbench reset stimulus; all functional
        reset behavior is in the async always block lines 314-325 and is covered by S-RST-INFLIGHT/S-RST-EMPTY. This time-0
        arm is structurally unreachable in the current build/harness, not a missing functional test.
    - metric: line
      build: e66ba771637f855774771708f21e627309a783c6d3b8d43ad8f653e07db879b0
      source: /home/piyan/XS/workspace/output/task-000042/workspace/ut_project/dut/LoadUnitDataPath/LoadUnitDataPath.sv
      line: 694
      status: justified
      reason: Generated LoadUnitDataPath.sv lines 693-697 are the `if (reset)` arm inside the Verilator time-0 initial register-init
        block (`initial` under ENABLE_INITIAL_REG_; asynchronously resetting only s2Valid/isUnalignTail/s3Valid copies of the
        always-block reset). The build wrapper constructs the DUT with reset pin default 0 (ut_project/dut/LoadUnitDataPath/__init__.py:43)
        and the initial block evaluates during model initialization before any clock-driven testbench reset stimulus; all functional
        reset behavior is in the async always block lines 314-325 and is covered by S-RST-INFLIGHT/S-RST-EMPTY. This time-0
        arm is structurally unreachable in the current build/harness, not a missing functional test.
    - metric: line
      build: e66ba771637f855774771708f21e627309a783c6d3b8d43ad8f653e07db879b0
      source: /home/piyan/XS/workspace/output/task-000042/workspace/ut_project/dut/LoadUnitDataPath/LoadUnitDataPath.sv
      line: 695
      status: justified
      reason: Generated LoadUnitDataPath.sv lines 693-697 are the `if (reset)` arm inside the Verilator time-0 initial register-init
        block (`initial` under ENABLE_INITIAL_REG_; asynchronously resetting only s2Valid/isUnalignTail/s3Valid copies of the
        always-block reset). The build wrapper constructs the DUT with reset pin default 0 (ut_project/dut/LoadUnitDataPath/__init__.py:43)
        and the initial block evaluates during model initialization before any clock-driven testbench reset stimulus; all functional
        reset behavior is in the async always block lines 314-325 and is covered by S-RST-INFLIGHT/S-RST-EMPTY. This time-0
        arm is structurally unreachable in the current build/harness, not a missing functional test.
    - metric: line
      build: e66ba771637f855774771708f21e627309a783c6d3b8d43ad8f653e07db879b0
      source: /home/piyan/XS/workspace/output/task-000042/workspace/ut_project/dut/LoadUnitDataPath/LoadUnitDataPath.sv
      line: 696
      status: justified
      reason: Generated LoadUnitDataPath.sv lines 693-697 are the `if (reset)` arm inside the Verilator time-0 initial register-init
        block (`initial` under ENABLE_INITIAL_REG_; asynchronously resetting only s2Valid/isUnalignTail/s3Valid copies of the
        always-block reset). The build wrapper constructs the DUT with reset pin default 0 (ut_project/dut/LoadUnitDataPath/__init__.py:43)
        and the initial block evaluates during model initialization before any clock-driven testbench reset stimulus; all functional
        reset behavior is in the async always block lines 314-325 and is covered by S-RST-INFLIGHT/S-RST-EMPTY. This time-0
        arm is structurally unreachable in the current build/harness, not a missing functional test.
    - metric: line
      build: e66ba771637f855774771708f21e627309a783c6d3b8d43ad8f653e07db879b0
      source: /home/piyan/XS/workspace/output/task-000042/workspace/ut_project/dut/LoadUnitDataPath/LoadUnitDataPath_top.sv
      line: 337
      status: justified
      reason: LoadUnitDataPath_top.sv is the generated DUT harness wrapper (picked LoadUnitDataPath_top.sv, not behavioral RTL
        of DUT LoadUnitDataPath). Lines 336-339 are the exported DPI-C helper finish_zGFh1oNEuB that only calls $finish when
        explicitly invoked from C++; registered Toffee tests terminate via xspcomm dut.Finish() and never call this wrapper
        helper, so these wrapper plumbing lines are outside DUT scope and unreachable under the registered test harness.
    - metric: line
      build: e66ba771637f855774771708f21e627309a783c6d3b8d43ad8f653e07db879b0
      source: /home/piyan/XS/workspace/output/task-000042/workspace/ut_project/dut/LoadUnitDataPath/LoadUnitDataPath_top.sv
      line: 338
      status: justified
      reason: LoadUnitDataPath_top.sv is the generated DUT harness wrapper (picked LoadUnitDataPath_top.sv, not behavioral RTL
        of DUT LoadUnitDataPath). Lines 336-339 are the exported DPI-C helper finish_zGFh1oNEuB that only calls $finish when
        explicitly invoked from C++; registered Toffee tests terminate via xspcomm dut.Finish() and never call this wrapper
        helper, so these wrapper plumbing lines are outside DUT scope and unreachable under the registered test harness.
    - metric: toggle
      build: e66ba771637f855774771708f21e627309a783c6d3b8d43ad8f653e07db879b0
      source: /home/piyan/XS/workspace/output/task-000042/workspace/ut_project/dut/LoadUnitDataPath/LoadUnitDataPath.sv
      line: 204
      group:
        scope: source-line
      status: justified
      reason: All 25 zero-count toggle points at this source line are bits [67..127] in the high half [127:64] of 128-bit output
        io_s3ShiftAndExtData. RTL LoadUnitDataPath.sv lines 704-714 assign io_s3ShiftAndExtData = {64'h0, <64-bit extension
        selection>}; the high 64 bits are structural constant zero and cannot toggle for any input, legal or otherwise. Design
        spec ut_project/docs/spec/design/LoadUnitDataPath.md (OBS-5 and G-EXT/LDP-EXT) also records high 64 bits always 0.
    - metric: toggle
      build: e66ba771637f855774771708f21e627309a783c6d3b8d43ad8f653e07db879b0
      source: /home/piyan/XS/workspace/output/task-000042/workspace/ut_project/dut/LoadUnitDataPath/LoadUnitDataPath_top.sv
      line: 161
      group:
        scope: source-line
      status: justified
      reason: All 25 zero-count toggle points at this source line are bits [67..127] in the high half [127:64] of wrapper wire
        io_s3ShiftAndExtData, which is driven directly by DUT output LoadUnitDataPath.io_s3ShiftAndExtData. RTL LoadUnitDataPath.sv
        lines 704-714 assign the output as {64'h0, <64-bit extension selection>}, so these bits are structural constant zero
        and cannot toggle; design spec G-EXT/OBS-5 records high 64 bits always 0.
  review:
    run: results/20261226T055706Z-117417d1
    source: ut_project/docs/spec/verification/LoadUnitDataPath.md#场景与完成义务
    observation: 'Current signed full run results/20261226T055706Z-117417d1 (full_selection=true, requested seed=178762, build e66ba771637f855774771708f21e627309a783c6d3b8d43ad8f653e07db879b0) has 59 PASS, 0 FAIL, 0 UNCERTAIN: 32 non-selftest functional cases and 27 selftest cases, all phases passed. Re-audits groups, checkpoints, refine and line_coverage pass on current artifacts; document_mode=derive with documents={} so no input-document line_map applies. Requirements and scenario reconciliation: 8 behavior groups G-CLK-RST/G-PIPE/G-MERGE/G-SHIFT/G-TAIL/G-EXT/G-UNKNOWN/G-DOMAIN reference 8 requirements and 8 checkpoints with no dangling IDs; 22 active scenarios have tagged passed call-phase cases, 7 deferred gap scenarios (S-RST-BOUNDARY, S-MERGE-VALID-GAP, S-TAIL-BUBBLE, S-TAIL-RANGE, S-EXT-ENCODING-GAP, S-UNKNOWN-LEGAL, S-DOMAIN-CONTRACT-GAP) remain unproven, and 3 na/out-of-domain scenarios (S-PIPE-NO-HS, S-DOMAIN-UPSTREAM, S-DOMAIN-NO-FAULT) remain excluded. Functional coverage rechecked on this signed full run: 100% (covered=true) for all 8 formal groups. Native coverage review on the same run is valid: raw line 263/268=98.13% (threshold 99), branch 11/12=91.67% (threshold 99), toggle 3154/3204=98.44% (threshold 90); effective coverage is 100% after justified structural points (5 line: LoadUnitDataPath.sv 694-696 time-0 initial reset arm and LoadUnitDataPath_top.sv 337-338 generated DPI finish helper; 1 branch: LoadUnitDataPath.sv 693 initial-block if(reset); 50 toggle: 25 bits high [127:64] of io_s3ShiftAndExtData at LoadUnitDataPath.sv line 204 and top.sv line 161, structural constant zero). Static review records 6 unconfirmed candidates (S-RESET-1, S-TAIL-0, S-TAIL-PAIR-1, S-MERGE-MMIO-1, S-EXT-ALIAS-1, S-TAIL-RANGE-1) with no dynamic FAIL and no docs/bugs/open CASE reports. All 8 requirements remain inferred/open because derive mode has no independent owner contract; PASS shows agreement with the candidate model, not independent ISA correctness. Report delivery is not hardware acceptance.'
    next_action: 'Obtain independent owner/ISA/producer contracts to confirm inferred/open requirements and the deferred gap scenarios; keep residual gaps and unconfirmed static candidates disclosed; do not claim hardware acceptance. Regenerate UTProject summary from the current signed full run before final delivery.'
```
