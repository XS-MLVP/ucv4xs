
# MainPipe stage_evidence

```yaml
kind: stage_evidence
dut: "MainPipe"
reviews:
  refine_tests:
    run: results/20261225T134749Z-f970e336
    source: ut_project/docs/spec/verification/MainPipe.md
    observation: 当前签名全量 results/20261225T134749Z-f970e336（full_selection=true，requested seed 37646，build 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf）101
      个用例 99 PASS / 2 FAIL（functional 90 = 88 PASS / 2 FAIL，selftest 11 PASS）；功能覆盖 7 个正式组全部 goal_met=true、coverage=100%（store
      samples=15、atomic=19、probe=11、refill=8、address=9、growth=7、pipeline=2），无 illegal hit。逐场景复核：22 个 active 场景均经真实 DUT 事务执行，使用独立
      oracle（ORA-LINE64/MASK-INV/ALU/COH/REFILL/PREF/ADDR）与同拍全通道快照比较，并按输入 id/顺序结清响应与写脉冲；S-FP-001/002 覆盖 hit 的 full_line/aligned_word/low_8b/single_byte/partial_bank
      与读行/写回合并；S-FP-003 覆盖 tag_miss 与 full_overwrite 0/1；S-FP-004 覆盖 miss_ready_low 与 wbq_block replay；S-FP-005/014 覆盖 AMO hit
      与 AMOCAS 五宽度匹配/不匹配及 word_idx；S-FP-006 覆盖 AMO miss/refill 与两种 replay 原因；S-FP-007/008 覆盖 dirty/trunk/branch × toT/toB/toN
      合法组合、need_data、wb 反压与 probe miss；S-FP-009/010 覆盖 load/store refill、flag 直通/清除；S-FP-011 覆盖 prefetch 命中与 miss（pf_source 0/非0）；S-FP-012
      覆盖 set 边界与 way0..3；S-FP-015 覆盖 BtoT grow/saturate 与 way 选择；S-FP-018 覆盖同 set 冲突 skid 保持与顺序；17 个新增 random 节点全部 PASS，补充随机数据/掩码/地址/way/probe/refill
      组合，沿用同一独立比较与完成义务。保留真实 FAIL：tests/test_basic_api.py::test_store_miss_wbq_block_replay_then_retry（当前 CASE-003，原 CASE-002 保留，unconfirmed）与
      tests/test_scenario_templates.py::test_amo_replay_then_retry_completes[wbq_block]（当前 CASE-004，原 CASE-001 保留，unconfirmed）均为
      wbq_block_miss_req=1 且 miss_req_ready=1 时 replay 与 miss_req 握手同拍出现，未删除/放宽 expected。未验证项：7 个 deferred 场景（S-FP-010-IO-ERROR/OPEN-02，S-FP-013-LRSC-MATCH
      与 MISMATCH-INVALIDATE/OPEN-03，S-FP-016-EXTRA-META-ERROR/OPEN-02，S-FP-017-ECC-ERROR/OPEN-05+02，S-RESET-BOUNDARY/MP-RESET
      open，S-EXTRA-001-UNCLASSIFIED/OPEN-06）及 OBS-V-01..10 观察缺口保持 open；全部需求仍为 inferred/open（derive 模式无 confirmed 独立输入）。
    next_action: 保留两个 wbq_block FAIL 与 unconfirmed 分类（当前 run CASE-003/004；原 CASE-001/002 绑定历史 run 保持不重绑），等待接口负责人确认 io_wbq_block_miss_req
      与 io_miss_req.valid/ready 合同；对 7 个 deferred 场景等待独立合同与合法域确认后补测；后续若测试/规格/期望或 RTL 变化，按精确节点与受影响场景复验并发布新的完整运行，不无谓重跑未变范围。
  random:
    run: results/20261225T134749Z-f970e336
    source: ut_project/docs/spec/verification/MainPipe.md
    observation: 逐场景判断随机是否增加输入/数据/掩码/way/地址/probe 参数组合空间：22 个 active 场景中 17 个用 @pytest.mark.random 的真实 DUT 节点验证（tests/test_random_scenarios.py，通过
      env 事务 API 驱动，沿用定向的独立 oracle/比较/有界完成义务；覆盖随机 512-bit 数据、set 0..255、way0..3、随机 64-bit store 掩码、AMO cmd/word_idx/mask、CAS
      五宽度与 word_idx、probe coh×param×need_data、refill 字段/flag、prefetch、地址与同 set 顺序），其余 5 个 active 场景为可穷举控制/时序或与数据无关的 replay/背压，给
      not-applicable 理由；7 个 deferred 场景缺独立合同/判据，保持 not-applicable。当前完整签名全量 results/20261225T134749Z-f970e336（full_selection=true，seed
      37646，构建 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf）101 例 99 PASS / 2 FAIL；17 个 random 节点全部 PASS，roles=random、scenarios
      精确匹配、declared_native_seed=37646 与请求 seed 一致（conftest.py 以 +verilator+seed 传入原生构造器；声明值不增加额外生效证明）；真实 FAIL 仍为既有 wbq_block
      两例，未删除/放宽/改分类。定向随机运行 results/20261225T134717Z-032691bc（17 PASS，seed 37646）已由当前全量覆盖并复核。
    next_action: 保留已验收入证与当前全量；随机采样不替代 deferred 场景的独立合同或已知 wbq_block FAIL 的接口澄清；后续变更影响随机用例时按精确节点定向复验并重新发布完整运行；其他 seed 可作为额外抽样但须保留请求
      seed 与实际接线核对记录。
    strategies:
    - scenario: S-FP-001-STORE-HIT
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_store_hit_full_line
      seed: 37646
    - scenario: S-FP-002-STORE-MASK
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_store_mask_forms
      seed: 37646
    - scenario: S-FP-003-STORE-MISS
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_store_miss_fields
      seed: 37646
    - scenario: S-FP-004-STORE-REPLAY
      status: not-applicable
      reason: 两个 replay 原因（miss_req_ready=0、wbq_block_miss_req=1）与释放后重试序列已由定向用例覆盖；响应域只依赖控制/时序，不随请求数据、掩码或地址组合产生新的期望分支，随机不增加有效区分空间。
    - scenario: S-FP-005-AMO-HIT
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_amo_hit
      seed: 37646
    - scenario: S-FP-006-AMO-MISS-REFILL
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_amo_miss_refill
      seed: 37646
    - scenario: S-FP-006-AMO-REPLAY
      status: not-applicable
      reason: 两个 replay 原因已由定向参数化覆盖（miss_ready_low PASS、wbq_block 为保留 FAIL/BUG-001-CASE-001）；replay 响应与请求数据/掩码/地址组合无关，随机不增加新的独立期望域。
    - scenario: S-FP-014-AMOCAS-MATCH
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_amocas_match
      seed: 37646
    - scenario: S-FP-014-AMOCAS-MISMATCH
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_amocas_mismatch
      seed: 37646
    - scenario: S-FP-007-PROBE-DIRTY
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_probe_dirty
      seed: 37646
    - scenario: S-FP-007-PROBE-CLEAN-DATA
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_probe_clean_data
      seed: 37646
    - scenario: S-FP-007-WB-BACKPRESSURE
      status: not-applicable
      reason: 单一 wb 在 io_wb_ready=0 下保持并在释放后握手一次，多拍反压/释放时序已由定向用例覆盖；观测字段固定，不随数据组合产生新的期望分支，随机不增加组合空间。
    - scenario: S-FP-008-PROBE-MISS
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_probe_miss
      seed: 37646
    - scenario: S-FP-009-REFILL-LOAD
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_refill_load
      seed: 37646
    - scenario: S-FP-009-REFILL-STORE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_refill_store
      seed: 37646
    - scenario: S-FP-010-ERROR-FLAG
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_refill_error_flag
      seed: 37646
    - scenario: S-FP-010-IO-ERROR
      status: not-applicable
      reason: 场景 deferred（OPEN-02）：缺独立错误上报合同与 report_to_beu→errorSource/severity 映射，无独立 expected；随机不能替代缺失的独立判据。
    - scenario: S-FP-011-PREFETCH-HIT
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_prefetch_hit
      seed: 37646
    - scenario: S-FP-011-PREFETCH-MISS
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_prefetch_miss
      seed: 37646
    - scenario: S-FP-012-ADDR-WAY
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_addr_way
      seed: 37646
    - scenario: S-FP-013-LRSC-MATCH
      status: not-applicable
      reason: 场景 deferred（OPEN-03）：LR/SC 保留集范围与时效/清除合同未确认，缺独立 expected 与合法域；随机不能替代缺失判据。
    - scenario: S-FP-013-LRSC-MISMATCH-INVALIDATE
      status: not-applicable
      reason: 场景 deferred（OPEN-03）：保留集失配/清除路径缺独立合同与合法域定义，无独立 expected；随机不能替代缺失判据。
    - scenario: S-FP-015-BTOT-GROW
      status: not-applicable
      reason: 前态 io_btot_ways_for_set 仅 11 个 popcount<3 的 4-bit 掩码，next_evict_way 规则确定；定向已覆盖 0/1/2 个 BtoT 与最低空闲 way 选择，可穷举空间小，随机无增益。
    - scenario: S-FP-015-BTOT-SATURATE
      status: not-applicable
      reason: 饱和前态仅 5 个 popcount>=3 的 4-bit 掩码，定向已覆盖 3/4 个 BtoT 边界；cancel/replay 规则确定，可穷举，随机无增益。
    - scenario: S-FP-016-EXTRA-META-ERROR
      status: not-applicable
      reason: 场景 deferred（OPEN-02）：flag 错误上报合同与 errorSource/severity 映射未确认，无独立 expected；随机不能替代缺失判据。
    - scenario: S-FP-017-ECC-ERROR
      status: not-applicable
      reason: 场景 deferred（OPEN-05/OPEN-02）：缺独立 ECC 码字/错误分类合同与报告字段映射，无独立 expected；随机不能替代缺失判据。
    - scenario: S-FP-018-SET-CONFLICT
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_set_conflict
      seed: 37646
    - scenario: S-RESET-BOUNDARY
      status: not-applicable
      reason: 场景 deferred（MP-RESET basis=open）：复位取消终态与释放后首拍义务缺独立合同，无通过判据；随机不能替代缺失合同。
    - scenario: S-EXTRA-001-UNCLASSIFIED
      status: not-applicable
      reason: 场景 deferred（OPEN-06）：未分类 RTL 路径缺独立行为合同与归属，无法定义合法随机输入和 expected；随机不能替代缺失合同。
  line_coverage:
    run: results/20261225T134749Z-f970e336
    source: ut_project/docs/spec/verification/MainPipe.md
    observation: 'Reviewed the current signed full run results/20261225T134749Z-f970e336 (full_selection=true, seed 37646, 101
      cases: 99 PASS / 2 FAIL; 7/7 functional groups 100%) native counters for build 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf:
      line 3537/3587, branch 41/46, toggle 31192/34481. All 3344 zero points are dispositioned: generated RANDOMIZE_REG_INIT reset-init
      blocks and picker-harness DPI finish are structural justified shadow points; AMOALU wideAdderOut_mask constant bits are
      justified; toggle zeros are optional under design spec §6 (toggle is report-only, data bits not exhaustive, target 90% met)
      while required-behavior gaps remain in verification spec §4/§7; LR/SC reservation lines/branch and local_evict ECC-tag-enable
      lines/branch are justified as current-scope not applicable under candidate doc line 11/verification spec OBS-V-09/V-10 and
      remain OPEN residuals (not PASS). No test/expected changed; two real wbq_block FAILs preserved.'
    next_action: Keep LR/SC OPEN-03 and local_evict/unmapped-interface OBS-V-09/V-10 residuals open in verification spec §7 and
      do not claim them PASS; if design owner confirms scope/contracts, re-open the justified points, add legal scenarios with
      independent expected, rerun directed+full and re-review; keep current two real FAILs and rerun any full evidence after input
      changes.
    uncovered:
    - metric: branch
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccCorrect.sv
      line: 179
      group:
        scope: source-line
      status: justified
      reason: 'justified (current-scope not applicable, remains open residual): candidate functional-points doc line 11 excludes
        ECC pseudo/optional paths and verification spec §7 OBS-V-09/V-10 lists io_tag_evict/io_data_evict/io_evict_done/local_evict-related
        evict outputs as unmapped with no MP-FP-001..018 requirement; ''不计入覆盖或通过''. io_tagEnable=s1_fire&s1_req_local_evict belongs
        to this unmapped local_evict interface, not active required behavior; classification is not a PASS and behavior remains
        unverified/open pending design-owner confirmation and requirement/checkpoint addition (re-open and test when contract
        arrives).'
    - metric: branch
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccCorrect.sv
      line: 212
      group:
        scope: source-line
      status: justified
      reason: 'justified: generated RANDOMIZE_REG_INIT initial-block reset assignments (if (reset) inside initial) execute only
        when reset is already high at time 0; legal startup holds reset low and functional asynchronous reset is exercised by
        the always-block reset path (design spec MainPipe.md §2.2 line 79; RTL always reset 168-189 / 4068-4096). Structural initialization
        shadow point, not a functional contract path.'
    - metric: branch
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/skidBufferConnect.sv
      line: 239
      group:
        scope: source-line
      status: justified
      reason: 'justified: generated RANDOMIZE_REG_INIT initial-block reset assignments (if (reset) inside initial) execute only
        when reset is already high at time 0; legal startup holds reset low and functional asynchronous reset is exercised by
        the always-block reset path (design spec MainPipe.md §2.2 line 79; RTL always reset 168-189 / 4068-4096). Structural initialization
        shadow point, not a functional contract path.'
    - metric: branch
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 7583
      group:
        scope: source-line
      status: justified
      reason: 'justified (current-scope not applicable, remains open residual): candidate functional-points doc line 11 states
        LR/SC reservation is not included in this round, while MP-FP-013/OPEN-03 scope conflict keeps S-FP-013 scenarios deferred
        in verification spec §4/§7; no active requirement/checkpoint/scenario mandates LR/SC coverage in this task. The LR/SC
        reservation state path is therefore not applicable to the current active coverage contract; this is not a PASS and the
        behavior remains open/unverified pending design-owner scope/reservation contract (re-open and test when confirmed).'
    - metric: branch
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 8676
      group:
        scope: source-line
      status: justified
      reason: 'justified: generated RANDOMIZE_REG_INIT initial-block reset assignments (if (reset) inside initial) execute only
        when reset is already high at time 0; legal startup holds reset low and functional asynchronous reset is exercised by
        the always-block reset path (design spec MainPipe.md §2.2 line 79; RTL always reset 168-189 / 4068-4096). Structural initialization
        shadow point, not a functional contract path.'
    - metric: line
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccCorrect.sv
      line: 180
      status: justified
      reason: 'justified (current-scope not applicable, remains open residual): candidate functional-points doc line 11 excludes
        ECC pseudo/optional paths and verification spec §7 OBS-V-09/V-10 lists io_tag_evict/io_data_evict/io_evict_done/local_evict-related
        evict outputs as unmapped with no MP-FP-001..018 requirement; ''不计入覆盖或通过''. io_tagEnable=s1_fire&s1_req_local_evict belongs
        to this unmapped local_evict interface, not active required behavior; classification is not a PASS and behavior remains
        unverified/open pending design-owner confirmation and requirement/checkpoint addition (re-open and test when contract
        arrives).'
    - metric: line
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccCorrect.sv
      line: 181
      status: justified
      reason: 'justified (current-scope not applicable, remains open residual): candidate functional-points doc line 11 excludes
        ECC pseudo/optional paths and verification spec §7 OBS-V-09/V-10 lists io_tag_evict/io_data_evict/io_evict_done/local_evict-related
        evict outputs as unmapped with no MP-FP-001..018 requirement; ''不计入覆盖或通过''. io_tagEnable=s1_fire&s1_req_local_evict belongs
        to this unmapped local_evict interface, not active required behavior; classification is not a PASS and behavior remains
        unverified/open pending design-owner confirmation and requirement/checkpoint addition (re-open and test when contract
        arrives).'
    - metric: line
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccCorrect.sv
      line: 182
      status: justified
      reason: 'justified (current-scope not applicable, remains open residual): candidate functional-points doc line 11 excludes
        ECC pseudo/optional paths and verification spec §7 OBS-V-09/V-10 lists io_tag_evict/io_data_evict/io_evict_done/local_evict-related
        evict outputs as unmapped with no MP-FP-001..018 requirement; ''不计入覆盖或通过''. io_tagEnable=s1_fire&s1_req_local_evict belongs
        to this unmapped local_evict interface, not active required behavior; classification is not a PASS and behavior remains
        unverified/open pending design-owner confirmation and requirement/checkpoint addition (re-open and test when contract
        arrives).'
    - metric: line
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccCorrect.sv
      line: 183
      status: justified
      reason: 'justified (current-scope not applicable, remains open residual): candidate functional-points doc line 11 excludes
        ECC pseudo/optional paths and verification spec §7 OBS-V-09/V-10 lists io_tag_evict/io_data_evict/io_evict_done/local_evict-related
        evict outputs as unmapped with no MP-FP-001..018 requirement; ''不计入覆盖或通过''. io_tagEnable=s1_fire&s1_req_local_evict belongs
        to this unmapped local_evict interface, not active required behavior; classification is not a PASS and behavior remains
        unverified/open pending design-owner confirmation and requirement/checkpoint addition (re-open and test when contract
        arrives).'
    - metric: line
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccCorrect.sv
      line: 184
      status: justified
      reason: 'justified (current-scope not applicable, remains open residual): candidate functional-points doc line 11 excludes
        ECC pseudo/optional paths and verification spec §7 OBS-V-09/V-10 lists io_tag_evict/io_data_evict/io_evict_done/local_evict-related
        evict outputs as unmapped with no MP-FP-001..018 requirement; ''不计入覆盖或通过''. io_tagEnable=s1_fire&s1_req_local_evict belongs
        to this unmapped local_evict interface, not active required behavior; classification is not a PASS and behavior remains
        unverified/open pending design-owner confirmation and requirement/checkpoint addition (re-open and test when contract
        arrives).'
    - metric: line
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccCorrect.sv
      line: 185
      status: justified
      reason: 'justified (current-scope not applicable, remains open residual): candidate functional-points doc line 11 excludes
        ECC pseudo/optional paths and verification spec §7 OBS-V-09/V-10 lists io_tag_evict/io_data_evict/io_evict_done/local_evict-related
        evict outputs as unmapped with no MP-FP-001..018 requirement; ''不计入覆盖或通过''. io_tagEnable=s1_fire&s1_req_local_evict belongs
        to this unmapped local_evict interface, not active required behavior; classification is not a PASS and behavior remains
        unverified/open pending design-owner confirmation and requirement/checkpoint addition (re-open and test when contract
        arrives).'
    - metric: line
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccCorrect.sv
      line: 186
      status: justified
      reason: 'justified (current-scope not applicable, remains open residual): candidate functional-points doc line 11 excludes
        ECC pseudo/optional paths and verification spec §7 OBS-V-09/V-10 lists io_tag_evict/io_data_evict/io_evict_done/local_evict-related
        evict outputs as unmapped with no MP-FP-001..018 requirement; ''不计入覆盖或通过''. io_tagEnable=s1_fire&s1_req_local_evict belongs
        to this unmapped local_evict interface, not active required behavior; classification is not a PASS and behavior remains
        unverified/open pending design-owner confirmation and requirement/checkpoint addition (re-open and test when contract
        arrives).'
    - metric: line
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccCorrect.sv
      line: 187
      status: justified
      reason: 'justified (current-scope not applicable, remains open residual): candidate functional-points doc line 11 excludes
        ECC pseudo/optional paths and verification spec §7 OBS-V-09/V-10 lists io_tag_evict/io_data_evict/io_evict_done/local_evict-related
        evict outputs as unmapped with no MP-FP-001..018 requirement; ''不计入覆盖或通过''. io_tagEnable=s1_fire&s1_req_local_evict belongs
        to this unmapped local_evict interface, not active required behavior; classification is not a PASS and behavior remains
        unverified/open pending design-owner confirmation and requirement/checkpoint addition (re-open and test when contract
        arrives).'
    - metric: line
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccCorrect.sv
      line: 213
      status: justified
      reason: 'justified: generated RANDOMIZE_REG_INIT initial-block reset assignments (if (reset) inside initial) execute only
        when reset is already high at time 0; legal startup holds reset low and functional asynchronous reset is exercised by
        the always-block reset path (design spec MainPipe.md §2.2 line 79; RTL always reset 168-189 / 4068-4096). Structural initialization
        shadow point, not a functional contract path.'
    - metric: line
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccCorrect.sv
      line: 214
      status: justified
      reason: 'justified: generated RANDOMIZE_REG_INIT initial-block reset assignments (if (reset) inside initial) execute only
        when reset is already high at time 0; legal startup holds reset low and functional asynchronous reset is exercised by
        the always-block reset path (design spec MainPipe.md §2.2 line 79; RTL always reset 168-189 / 4068-4096). Structural initialization
        shadow point, not a functional contract path.'
    - metric: line
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccCorrect.sv
      line: 215
      status: justified
      reason: 'justified: generated RANDOMIZE_REG_INIT initial-block reset assignments (if (reset) inside initial) execute only
        when reset is already high at time 0; legal startup holds reset low and functional asynchronous reset is exercised by
        the always-block reset path (design spec MainPipe.md §2.2 line 79; RTL always reset 168-189 / 4068-4096). Structural initialization
        shadow point, not a functional contract path.'
    - metric: line
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccCorrect.sv
      line: 216
      status: justified
      reason: 'justified: generated RANDOMIZE_REG_INIT initial-block reset assignments (if (reset) inside initial) execute only
        when reset is already high at time 0; legal startup holds reset low and functional asynchronous reset is exercised by
        the always-block reset path (design spec MainPipe.md §2.2 line 79; RTL always reset 168-189 / 4068-4096). Structural initialization
        shadow point, not a functional contract path.'
    - metric: line
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccCorrect.sv
      line: 217
      status: justified
      reason: 'justified: generated RANDOMIZE_REG_INIT initial-block reset assignments (if (reset) inside initial) execute only
        when reset is already high at time 0; legal startup holds reset low and functional asynchronous reset is exercised by
        the always-block reset path (design spec MainPipe.md §2.2 line 79; RTL always reset 168-189 / 4068-4096). Structural initialization
        shadow point, not a functional contract path.'
    - metric: line
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccCorrect.sv
      line: 218
      status: justified
      reason: 'justified: generated RANDOMIZE_REG_INIT initial-block reset assignments (if (reset) inside initial) execute only
        when reset is already high at time 0; legal startup holds reset low and functional asynchronous reset is exercised by
        the always-block reset path (design spec MainPipe.md §2.2 line 79; RTL always reset 168-189 / 4068-4096). Structural initialization
        shadow point, not a functional contract path.'
    - metric: line
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccCorrect.sv
      line: 219
      status: justified
      reason: 'justified: generated RANDOMIZE_REG_INIT initial-block reset assignments (if (reset) inside initial) execute only
        when reset is already high at time 0; legal startup holds reset low and functional asynchronous reset is exercised by
        the always-block reset path (design spec MainPipe.md §2.2 line 79; RTL always reset 168-189 / 4068-4096). Structural initialization
        shadow point, not a functional contract path.'
    - metric: line
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccCorrect.sv
      line: 220
      status: justified
      reason: 'justified: generated RANDOMIZE_REG_INIT initial-block reset assignments (if (reset) inside initial) execute only
        when reset is already high at time 0; legal startup holds reset low and functional asynchronous reset is exercised by
        the always-block reset path (design spec MainPipe.md §2.2 line 79; RTL always reset 168-189 / 4068-4096). Structural initialization
        shadow point, not a functional contract path.'
    - metric: line
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/skidBufferConnect.sv
      line: 240
      status: justified
      reason: 'justified: generated RANDOMIZE_REG_INIT initial-block reset assignments (if (reset) inside initial) execute only
        when reset is already high at time 0; legal startup holds reset low and functional asynchronous reset is exercised by
        the always-block reset path (design spec MainPipe.md §2.2 line 79; RTL always reset 168-189 / 4068-4096). Structural initialization
        shadow point, not a functional contract path.'
    - metric: line
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 4122
      status: justified
      reason: 'justified (current-scope not applicable, remains open residual): candidate functional-points doc line 11 states
        LR/SC reservation is not included in this round, while MP-FP-013/OPEN-03 scope conflict keeps S-FP-013 scenarios deferred
        in verification spec §4/§7; no active requirement/checkpoint/scenario mandates LR/SC coverage in this task. The LR/SC
        reservation state path is therefore not applicable to the current active coverage contract; this is not a PASS and the
        behavior remains open/unverified pending design-owner scope/reservation contract (re-open and test when confirmed).'
    - metric: line
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 4123
      status: justified
      reason: 'justified (current-scope not applicable, remains open residual): candidate functional-points doc line 11 states
        LR/SC reservation is not included in this round, while MP-FP-013/OPEN-03 scope conflict keeps S-FP-013 scenarios deferred
        in verification spec §4/§7; no active requirement/checkpoint/scenario mandates LR/SC coverage in this task. The LR/SC
        reservation state path is therefore not applicable to the current active coverage contract; this is not a PASS and the
        behavior remains open/unverified pending design-owner scope/reservation contract (re-open and test when confirmed).'
    - metric: line
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 4124
      status: justified
      reason: 'justified (current-scope not applicable, remains open residual): candidate functional-points doc line 11 states
        LR/SC reservation is not included in this round, while MP-FP-013/OPEN-03 scope conflict keeps S-FP-013 scenarios deferred
        in verification spec §4/§7; no active requirement/checkpoint/scenario mandates LR/SC coverage in this task. The LR/SC
        reservation state path is therefore not applicable to the current active coverage contract; this is not a PASS and the
        behavior remains open/unverified pending design-owner scope/reservation contract (re-open and test when confirmed).'
    - metric: line
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 4125
      status: justified
      reason: 'justified (current-scope not applicable, remains open residual): candidate functional-points doc line 11 states
        LR/SC reservation is not included in this round, while MP-FP-013/OPEN-03 scope conflict keeps S-FP-013 scenarios deferred
        in verification spec §4/§7; no active requirement/checkpoint/scenario mandates LR/SC coverage in this task. The LR/SC
        reservation state path is therefore not applicable to the current active coverage contract; this is not a PASS and the
        behavior remains open/unverified pending design-owner scope/reservation contract (re-open and test when confirmed).'
    - metric: line
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 7584
      status: justified
      reason: 'justified (current-scope not applicable, remains open residual): candidate functional-points doc line 11 states
        LR/SC reservation is not included in this round, while MP-FP-013/OPEN-03 scope conflict keeps S-FP-013 scenarios deferred
        in verification spec §4/§7; no active requirement/checkpoint/scenario mandates LR/SC coverage in this task. The LR/SC
        reservation state path is therefore not applicable to the current active coverage contract; this is not a PASS and the
        behavior remains open/unverified pending design-owner scope/reservation contract (re-open and test when confirmed).'
    - metric: line
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 8677
      status: justified
      reason: 'justified: generated RANDOMIZE_REG_INIT initial-block reset assignments (if (reset) inside initial) execute only
        when reset is already high at time 0; legal startup holds reset low and functional asynchronous reset is exercised by
        the always-block reset path (design spec MainPipe.md §2.2 line 79; RTL always reset 168-189 / 4068-4096). Structural initialization
        shadow point, not a functional contract path.'
    - metric: line
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 8678
      status: justified
      reason: 'justified: generated RANDOMIZE_REG_INIT initial-block reset assignments (if (reset) inside initial) execute only
        when reset is already high at time 0; legal startup holds reset low and functional asynchronous reset is exercised by
        the always-block reset path (design spec MainPipe.md §2.2 line 79; RTL always reset 168-189 / 4068-4096). Structural initialization
        shadow point, not a functional contract path.'
    - metric: line
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 8679
      status: justified
      reason: 'justified: generated RANDOMIZE_REG_INIT initial-block reset assignments (if (reset) inside initial) execute only
        when reset is already high at time 0; legal startup holds reset low and functional asynchronous reset is exercised by
        the always-block reset path (design spec MainPipe.md §2.2 line 79; RTL always reset 168-189 / 4068-4096). Structural initialization
        shadow point, not a functional contract path.'
    - metric: line
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 8680
      status: justified
      reason: 'justified: generated RANDOMIZE_REG_INIT initial-block reset assignments (if (reset) inside initial) execute only
        when reset is already high at time 0; legal startup holds reset low and functional asynchronous reset is exercised by
        the always-block reset path (design spec MainPipe.md §2.2 line 79; RTL always reset 168-189 / 4068-4096). Structural initialization
        shadow point, not a functional contract path.'
    - metric: line
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 8681
      status: justified
      reason: 'justified: generated RANDOMIZE_REG_INIT initial-block reset assignments (if (reset) inside initial) execute only
        when reset is already high at time 0; legal startup holds reset low and functional asynchronous reset is exercised by
        the always-block reset path (design spec MainPipe.md §2.2 line 79; RTL always reset 168-189 / 4068-4096). Structural initialization
        shadow point, not a functional contract path.'
    - metric: line
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 8682
      status: justified
      reason: 'justified: generated RANDOMIZE_REG_INIT initial-block reset assignments (if (reset) inside initial) execute only
        when reset is already high at time 0; legal startup holds reset low and functional asynchronous reset is exercised by
        the always-block reset path (design spec MainPipe.md §2.2 line 79; RTL always reset 168-189 / 4068-4096). Structural initialization
        shadow point, not a functional contract path.'
    - metric: line
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 8683
      status: justified
      reason: 'justified: generated RANDOMIZE_REG_INIT initial-block reset assignments (if (reset) inside initial) execute only
        when reset is already high at time 0; legal startup holds reset low and functional asynchronous reset is exercised by
        the always-block reset path (design spec MainPipe.md §2.2 line 79; RTL always reset 168-189 / 4068-4096). Structural initialization
        shadow point, not a functional contract path.'
    - metric: line
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 8684
      status: justified
      reason: 'justified: generated RANDOMIZE_REG_INIT initial-block reset assignments (if (reset) inside initial) execute only
        when reset is already high at time 0; legal startup holds reset low and functional asynchronous reset is exercised by
        the always-block reset path (design spec MainPipe.md §2.2 line 79; RTL always reset 168-189 / 4068-4096). Structural initialization
        shadow point, not a functional contract path.'
    - metric: line
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 8685
      status: justified
      reason: 'justified: generated RANDOMIZE_REG_INIT initial-block reset assignments (if (reset) inside initial) execute only
        when reset is already high at time 0; legal startup holds reset low and functional asynchronous reset is exercised by
        the always-block reset path (design spec MainPipe.md §2.2 line 79; RTL always reset 168-189 / 4068-4096). Structural initialization
        shadow point, not a functional contract path.'
    - metric: line
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 8686
      status: justified
      reason: 'justified: generated RANDOMIZE_REG_INIT initial-block reset assignments (if (reset) inside initial) execute only
        when reset is already high at time 0; legal startup holds reset low and functional asynchronous reset is exercised by
        the always-block reset path (design spec MainPipe.md §2.2 line 79; RTL always reset 168-189 / 4068-4096). Structural initialization
        shadow point, not a functional contract path.'
    - metric: line
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 8687
      status: justified
      reason: 'justified: generated RANDOMIZE_REG_INIT initial-block reset assignments (if (reset) inside initial) execute only
        when reset is already high at time 0; legal startup holds reset low and functional asynchronous reset is exercised by
        the always-block reset path (design spec MainPipe.md §2.2 line 79; RTL always reset 168-189 / 4068-4096). Structural initialization
        shadow point, not a functional contract path.'
    - metric: line
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 8688
      status: justified
      reason: 'justified: generated RANDOMIZE_REG_INIT initial-block reset assignments (if (reset) inside initial) execute only
        when reset is already high at time 0; legal startup holds reset low and functional asynchronous reset is exercised by
        the always-block reset path (design spec MainPipe.md §2.2 line 79; RTL always reset 168-189 / 4068-4096). Structural initialization
        shadow point, not a functional contract path.'
    - metric: line
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 8689
      status: justified
      reason: 'justified: generated RANDOMIZE_REG_INIT initial-block reset assignments (if (reset) inside initial) execute only
        when reset is already high at time 0; legal startup holds reset low and functional asynchronous reset is exercised by
        the always-block reset path (design spec MainPipe.md §2.2 line 79; RTL always reset 168-189 / 4068-4096). Structural initialization
        shadow point, not a functional contract path.'
    - metric: line
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 8690
      status: justified
      reason: 'justified: generated RANDOMIZE_REG_INIT initial-block reset assignments (if (reset) inside initial) execute only
        when reset is already high at time 0; legal startup holds reset low and functional asynchronous reset is exercised by
        the always-block reset path (design spec MainPipe.md §2.2 line 79; RTL always reset 168-189 / 4068-4096). Structural initialization
        shadow point, not a functional contract path.'
    - metric: line
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 8691
      status: justified
      reason: 'justified: generated RANDOMIZE_REG_INIT initial-block reset assignments (if (reset) inside initial) execute only
        when reset is already high at time 0; legal startup holds reset low and functional asynchronous reset is exercised by
        the always-block reset path (design spec MainPipe.md §2.2 line 79; RTL always reset 168-189 / 4068-4096). Structural initialization
        shadow point, not a functional contract path.'
    - metric: line
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 8692
      status: justified
      reason: 'justified: generated RANDOMIZE_REG_INIT initial-block reset assignments (if (reset) inside initial) execute only
        when reset is already high at time 0; legal startup holds reset low and functional asynchronous reset is exercised by
        the always-block reset path (design spec MainPipe.md §2.2 line 79; RTL always reset 168-189 / 4068-4096). Structural initialization
        shadow point, not a functional contract path.'
    - metric: line
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 8693
      status: justified
      reason: 'justified: generated RANDOMIZE_REG_INIT initial-block reset assignments (if (reset) inside initial) execute only
        when reset is already high at time 0; legal startup holds reset low and functional asynchronous reset is exercised by
        the always-block reset path (design spec MainPipe.md §2.2 line 79; RTL always reset 168-189 / 4068-4096). Structural initialization
        shadow point, not a functional contract path.'
    - metric: line
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 8694
      status: justified
      reason: 'justified: generated RANDOMIZE_REG_INIT initial-block reset assignments (if (reset) inside initial) execute only
        when reset is already high at time 0; legal startup holds reset low and functional asynchronous reset is exercised by
        the always-block reset path (design spec MainPipe.md §2.2 line 79; RTL always reset 168-189 / 4068-4096). Structural initialization
        shadow point, not a functional contract path.'
    - metric: line
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 8695
      status: justified
      reason: 'justified: generated RANDOMIZE_REG_INIT initial-block reset assignments (if (reset) inside initial) execute only
        when reset is already high at time 0; legal startup holds reset low and functional asynchronous reset is exercised by
        the always-block reset path (design spec MainPipe.md §2.2 line 79; RTL always reset 168-189 / 4068-4096). Structural initialization
        shadow point, not a functional contract path.'
    - metric: line
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 8696
      status: justified
      reason: 'justified: generated RANDOMIZE_REG_INIT initial-block reset assignments (if (reset) inside initial) execute only
        when reset is already high at time 0; legal startup holds reset low and functional asynchronous reset is exercised by
        the always-block reset path (design spec MainPipe.md §2.2 line 79; RTL always reset 168-189 / 4068-4096). Structural initialization
        shadow point, not a functional contract path.'
    - metric: line
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 8697
      status: justified
      reason: 'justified: generated RANDOMIZE_REG_INIT initial-block reset assignments (if (reset) inside initial) execute only
        when reset is already high at time 0; legal startup holds reset low and functional asynchronous reset is exercised by
        the always-block reset path (design spec MainPipe.md §2.2 line 79; RTL always reset 168-189 / 4068-4096). Structural initialization
        shadow point, not a functional contract path.'
    - metric: line
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 8698
      status: justified
      reason: 'justified: generated RANDOMIZE_REG_INIT initial-block reset assignments (if (reset) inside initial) execute only
        when reset is already high at time 0; legal startup holds reset low and functional asynchronous reset is exercised by
        the always-block reset path (design spec MainPipe.md §2.2 line 79; RTL always reset 168-189 / 4068-4096). Structural initialization
        shadow point, not a functional contract path.'
    - metric: line
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 8699
      status: justified
      reason: 'justified: generated RANDOMIZE_REG_INIT initial-block reset assignments (if (reset) inside initial) execute only
        when reset is already high at time 0; legal startup holds reset low and functional asynchronous reset is exercised by
        the always-block reset path (design spec MainPipe.md §2.2 line 79; RTL always reset 168-189 / 4068-4096). Structural initialization
        shadow point, not a functional contract path.'
    - metric: line
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 8700
      status: justified
      reason: 'justified: generated RANDOMIZE_REG_INIT initial-block reset assignments (if (reset) inside initial) execute only
        when reset is already high at time 0; legal startup holds reset low and functional asynchronous reset is exercised by
        the always-block reset path (design spec MainPipe.md §2.2 line 79; RTL always reset 168-189 / 4068-4096). Structural initialization
        shadow point, not a functional contract path.'
    - metric: line
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 8701
      status: justified
      reason: 'justified: generated RANDOMIZE_REG_INIT initial-block reset assignments (if (reset) inside initial) execute only
        when reset is already high at time 0; legal startup holds reset low and functional asynchronous reset is exercised by
        the always-block reset path (design spec MainPipe.md §2.2 line 79; RTL always reset 168-189 / 4068-4096). Structural initialization
        shadow point, not a functional contract path.'
    - metric: line
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 8702
      status: justified
      reason: 'justified: generated RANDOMIZE_REG_INIT initial-block reset assignments (if (reset) inside initial) execute only
        when reset is already high at time 0; legal startup holds reset low and functional asynchronous reset is exercised by
        the always-block reset path (design spec MainPipe.md §2.2 line 79; RTL always reset 168-189 / 4068-4096). Structural initialization
        shadow point, not a functional contract path.'
    - metric: line
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 2335
      status: justified
      reason: 'justified: generated picker harness DPI-C finish export (finish_PfBDHP3zbp7 -> $finish) in MainPipe_top.sv; not
        invoked by the Toffee runner and not a DUT functional path; design spec §6 line 484 excludes picker harness from DUT-only
        line coverage.'
    - metric: line
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 2336
      status: justified
      reason: 'justified: generated picker harness DPI-C finish export (finish_PfBDHP3zbp7 -> $finish) in MainPipe_top.sv; not
        invoked by the Toffee runner and not a DUT functional path; design spec §6 line 484 excludes picker harness from DUT-only
        line coverage.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/AMOALU.sv
      line: 20
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/AMOALU.sv
      line: 21
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/AMOALU.sv
      line: 23
      group:
        scope: source-line
      status: justified
      reason: 'justified: AMOALU.sv:23 assigns wideAdderOut_mask = {32''hFFFFFFFF, io_mask[3], 31''h7FFFFFFF}; all bits except
        bit 31 are structurally constant 1 and cannot toggle in any legal input; only bit 31 depends on io_mask[3]. Constant-by-construction
        structural point, independent of test stimulus.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/Arbiter5_MainPipeReq.sv
      line: 6
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/Arbiter5_MainPipeReq.sv
      line: 7
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/Arbiter5_MainPipeReq.sv
      line: 10
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/Arbiter5_MainPipeReq.sv
      line: 11
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/Arbiter5_MainPipeReq.sv
      line: 12
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/Arbiter5_MainPipeReq.sv
      line: 13
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/Arbiter5_MainPipeReq.sv
      line: 16
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/Arbiter5_MainPipeReq.sv
      line: 17
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/Arbiter5_MainPipeReq.sv
      line: 18
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/Arbiter5_MainPipeReq.sv
      line: 19
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/Arbiter5_MainPipeReq.sv
      line: 21
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/Arbiter5_MainPipeReq.sv
      line: 23
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/Arbiter5_MainPipeReq.sv
      line: 24
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/Arbiter5_MainPipeReq.sv
      line: 25
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/Arbiter5_MainPipeReq.sv
      line: 27
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/Arbiter5_MainPipeReq.sv
      line: 37
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/Arbiter5_MainPipeReq.sv
      line: 38
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/Arbiter5_MainPipeReq.sv
      line: 40
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/Arbiter5_MainPipeReq.sv
      line: 41
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/Arbiter5_MainPipeReq.sv
      line: 42
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/Arbiter5_MainPipeReq.sv
      line: 48
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/Arbiter5_MainPipeReq.sv
      line: 49
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/Arbiter5_MainPipeReq.sv
      line: 53
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/Arbiter5_MainPipeReq.sv
      line: 54
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/Arbiter5_MainPipeReq.sv
      line: 61
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/Arbiter5_MainPipeReq.sv
      line: 62
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/Arbiter5_MainPipeReq.sv
      line: 64
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/Arbiter5_MainPipeReq.sv
      line: 66
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/Arbiter5_MainPipeReq.sv
      line: 74
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/Arbiter5_MainPipeReq.sv
      line: 75
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/Arbiter5_MainPipeReq.sv
      line: 77
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/Arbiter5_MainPipeReq.sv
      line: 82
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/Arbiter5_MainPipeReq.sv
      line: 83
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/Arbiter5_MainPipeReq.sv
      line: 87
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/Arbiter5_MainPipeReq.sv
      line: 89
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccCorrect.sv
      line: 49
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccCorrect.sv
      line: 50
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccCorrect.sv
      line: 51
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccCorrect.sv
      line: 52
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccCorrect.sv
      line: 53
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccCorrect.sv
      line: 54
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccCorrect.sv
      line: 55
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccCorrect.sv
      line: 56
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccCorrect.sv
      line: 58
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccCorrect.sv
      line: 59
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccCorrect.sv
      line: 60
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccCorrect.sv
      line: 61
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccCorrect.sv
      line: 94
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccCorrect.sv
      line: 95
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccCorrect.sv
      line: 96
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccCorrect.sv
      line: 97
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccCorrect.sv
      line: 98
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccCorrect.sv
      line: 99
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccCorrect.sv
      line: 100
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccCorrect.sv
      line: 101
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccCorrect.sv
      line: 102
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccCorrect.sv
      line: 103
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccCorrect.sv
      line: 104
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccCorrect.sv
      line: 105
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccCorrect.sv
      line: 106
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccCorrect.sv
      line: 107
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccCorrect.sv
      line: 108
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccCorrect.sv
      line: 109
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccCorrect.sv
      line: 110
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccCorrect.sv
      line: 111
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccCorrect.sv
      line: 112
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccCorrect.sv
      line: 113
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccCorrect.sv
      line: 114
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccCorrect.sv
      line: 115
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccCorrect.sv
      line: 116
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccCorrect.sv
      line: 117
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccCorrect.sv
      line: 118
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccCorrect.sv
      line: 119
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccCorrect.sv
      line: 120
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccCorrect.sv
      line: 121
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccCorrect.sv
      line: 122
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccCorrect.sv
      line: 123
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccCorrect.sv
      line: 124
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccCorrect.sv
      line: 125
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccCorrect.sv
      line: 160
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccCorrect.sv
      line: 161
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccCorrect.sv
      line: 162
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccCorrect.sv
      line: 163
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccCorrect.sv
      line: 164
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccCorrect.sv
      line: 165
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccCorrect.sv
      line: 166
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccCorrect.sv
      line: 167
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccDetect_160.sv
      line: 3
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccDetect_160.sv
      line: 5
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccDetect_160.sv
      line: 6
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/DCacheEccDetect_160.sv
      line: 34
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/skidBufferConnect.sv
      line: 56
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/skidBufferConnect.sv
      line: 57
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/skidBufferConnect.sv
      line: 59
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/skidBufferConnect.sv
      line: 64
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/skidBufferConnect.sv
      line: 65
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/skidBufferConnect.sv
      line: 69
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/skidBufferConnect.sv
      line: 71
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/skidBufferConnect.sv
      line: 83
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/skidBufferConnect.sv
      line: 84
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/skidBufferConnect.sv
      line: 86
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/skidBufferConnect.sv
      line: 91
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/skidBufferConnect.sv
      line: 96
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/skidBufferConnect.sv
      line: 98
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/skidBufferConnect.sv
      line: 118
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/skidBufferConnect.sv
      line: 120
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/skidBufferConnect.sv
      line: 121
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/skidBufferConnect.sv
      line: 123
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/skidBufferConnect.sv
      line: 124
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/skidBufferConnect.sv
      line: 125
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/skidBufferConnect.sv
      line: 126
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/skidBufferConnect.sv
      line: 127
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/skidBufferConnect.sv
      line: 129
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/MainPipe/skidBufferConnect.sv
      line: 131
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 52
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 53
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 56
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 57
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 58
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 59
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 62
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 63
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 64
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 65
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 67
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 69
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 70
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 71
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 73
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 78
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 80
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 81
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 82
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 88
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 89
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 95
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 99
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 106
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 121
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 122
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 124
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 125
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 126
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 135
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 136
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 147
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 148
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 150
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 152
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 163
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 172
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 176
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 186
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 188
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 192
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 193
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 200
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 238
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 241
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 242
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 243
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 244
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 247
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 249
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 250
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 253
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 256
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 258
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 259
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 262
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 263
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 265
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 267
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 268
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 271
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 274
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 275
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 277
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 280
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 282
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 283
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 286
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 289
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 292
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 293
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 294
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 295
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 296
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 298
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 301
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 304
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 305
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 307
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 310
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 312
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 313
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 316
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 318
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 319
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 321
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 322
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 323
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 325
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 327
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 328
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 330
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 331
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 332
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 370
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 373
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 376
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 379
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 382
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 385
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 388
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 391
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 394
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 397
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 400
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 403
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 406
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 409
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 412
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 415
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 418
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 421
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 424
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 427
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 430
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 433
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 436
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 439
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 442
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 445
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 448
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 451
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 454
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 457
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 460
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 463
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 478
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 479
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 481
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 483
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 486
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 488
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 490
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 491
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 493
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 514
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 515
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 516
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 517
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 523
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 533
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 534
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 535
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 537
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 540
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 1190
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 1192
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 1195
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 1198
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 1199
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 1200
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 1201
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 1202
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 1203
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 1355
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 1356
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 1359
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 1361
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 1362
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 1366
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 1368
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 1406
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 1407
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 1408
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 1409
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 1410
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 1411
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 1412
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 1413
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 1418
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 1419
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 1420
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 1422
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 1424
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 1425
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 1426
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 1427
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 1429
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 1434
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 1439
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 1445
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 1460
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 1465
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 1531
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 1534
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 1536
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 1541
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 1543
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 1557
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 1560
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 1587
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 1594
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 1599
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 1604
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 1617
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 1656
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 1661
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 1662
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 1664
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 1666
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 1672
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 1748
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 1749
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 1750
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 1828
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2169
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2175
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2179
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2227
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2229
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2271
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2272
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2274
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2277
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2421
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2423
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2435
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2467
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2469
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2470
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2471
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2473
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2474
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2497
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2533
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2535
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2537
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2564
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2565
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2567
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2569
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2570
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2571
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2597
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2600
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2605
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2610
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2626
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2628
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2631
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2632
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2633
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2635
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2642
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2658
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2660
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2663
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2664
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2666
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2674
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2690
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2694
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2695
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2697
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2698
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2699
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2703
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2730
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2735
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2738
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2761
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2763
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2769
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2770
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2775
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2791
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2794
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2799
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2802
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2807
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2823
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2826
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2827
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2828
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2833
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2835
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2862
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2864
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2897
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2898
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2899
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2924
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2925
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2928
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2930
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2931
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2932
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2957
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2958
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2963
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2964
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2966
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2967
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2995
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2997
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 2998
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3000
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3001
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3030
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3034
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3063
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3064
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3090
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3092
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3093
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3097
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3105
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3133
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3138
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3158
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3159
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3161
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3165
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3170
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3188
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3193
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3194
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3202
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3221
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3225
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3228
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3229
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3231
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3258
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3262
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3263
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3295
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3298
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3321
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3327
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3328
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3330
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3354
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3356
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3359
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3363
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3389
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3390
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3391
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3393
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3394
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3397
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3422
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3429
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3453
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3456
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3457
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3458
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3486
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3490
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3508
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3523
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3531
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3551
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3552
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3570
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3575
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3606
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3614
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3622
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3650
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3652
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3662
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3680
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3700
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3716
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3724
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3734
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3736
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3752
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3758
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3760
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3764
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3766
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3772
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3790
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3806
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3830
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3832
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3850
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3854
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3862
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3874
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3878
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3886
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3892
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3914
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3922
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3926
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3952
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3958
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 3980
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 4022
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 4042
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 4046
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 4171
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 4212
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe.sv
      line: 4214
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 9
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 10
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 13
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 14
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 15
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 16
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 19
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 20
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 21
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 22
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 24
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 26
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 27
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 28
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 30
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 35
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 37
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 38
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 39
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 45
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 46
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 52
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 56
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 63
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 78
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 79
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 81
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 82
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 83
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 92
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 93
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 104
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 105
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 107
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 109
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 120
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 129
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 133
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 143
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 145
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 149
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 150
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 157
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 195
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 198
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 199
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 200
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 201
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 204
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 206
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 207
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 210
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 213
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 215
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 216
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 219
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 220
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 222
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 224
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 225
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 228
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 231
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 232
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 234
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 237
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 239
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 240
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 243
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 246
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 249
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 250
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 251
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 252
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 253
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 255
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 258
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 261
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 262
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 264
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 267
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 269
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 270
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 273
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 275
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 276
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 278
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 279
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 280
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 282
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 284
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 285
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 287
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 288
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 289
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 327
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 330
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 333
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 336
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 339
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 342
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 345
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 348
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 351
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 354
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 357
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 360
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 363
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 366
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 369
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 372
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 375
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 378
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 381
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 384
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 387
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 390
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 393
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 396
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 399
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 402
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 405
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 408
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 411
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 414
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 417
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 420
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 435
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 436
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 438
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 440
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 443
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 445
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 447
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 448
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 450
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 471
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 472
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 473
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 474
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 480
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 490
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 491
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 492
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 494
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 497
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 1147
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 1149
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 1152
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 1155
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 1156
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 1157
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 1158
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 1159
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
    - metric: toggle
      build: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
      source: /home/piyan/XS/workspace/output/task-000007/workspace/ut_project/dut/MainPipe/MainPipe_top.sv
      line: 1160
      group:
        scope: source-line
      status: optional
      reason: 'optional: design spec §6 line 486 states Toggle coverage is reported/analyzed on demand and is not a pass criterion
        (data bits are not required to toggle exhaustively); current toggle metric meets its configured 90% target (31192/34481
        = 90.46%). The un-toggled bits are finite representative data/address/mask/encoding patterns, duplicated/unmapped/auxiliary
        ports (OBS-04/OBS-V-09/V-10), or deferred behavior paths (LR/SC OPEN-03, ECC OPEN-05/02, unclassified OPEN-06) whose behavioral
        gaps remain recorded in verification spec §4/§7 and functional coverage; this toggle disposition closes no required behavior
        and is not a substitute for those gaps.'
  review:
    run: results/20261225T134749Z-f970e336
    source: ut_project/docs/spec/verification/MainPipe.md
    observation: 综合复核当前签名全量 results/20261225T134749Z-f970e336（full_selection=true，requested seed 37646，build 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf，MainPipe/MainPipe.sv
      sha256=329904c2684bf066bff5caa792bd424d446e9dd398ebe4cdf0de1250216cacd4）：101 个用例 = 99 PASS / 2 FAIL（functional 90 = 88 PASS
      / 2 FAIL；selftest 11 PASS；uncertain 为空）。功能覆盖 7/7 正式组 goal_met=true、coverage=100%、has_illegal=false（store samples=15、atomic=19、probe=11、refill=8、address=9、growth=7、pipeline=2）。同轮原生覆盖审阅
      complete 且有效覆盖达标：line 3537/3587 = raw 98.61%、effective 100%、50 justified、target 99% met；branch 41/46 = raw 89.13%、effective
      100%、5 justified、target 99% met；toggle 31192/34481 = raw 90.46%、effective 90.63%、63 justified、3226 optional、target 90% met。复核审计：groups
      ok；checkpoints ok；refine ok；line_map ok（derive 模式 documents={}，无输入文档逐行映射义务）；random ok（当前全量含 17 个 @pytest.mark.random 真实
      DUT 节点全部 PASS，roles=random、declared_native_seed=37646 与请求 seed 一致，覆盖 22 个 active 场景中 17 个，其余 5 个 active 与 7 个 deferred 给
      not-applicable 理由）。前置复核对应当前运行：random 与 line_coverage 已绑定当前全量；refine_tests 原绑定 results/20261225T132504Z-695b3b05（84 用例）因其后新增
      tests/test_random_scenarios.py 而失效，已更新到当前 101 用例全量并复核 22 个 active 场景均有带 scenario 标签的真实调用，场景矩阵与 7 个 deferred 处置无漏行。两真实 FAIL
      保留未改判：tests/test_basic_api.py::test_store_miss_wbq_block_replay_then_retry（S-FP-004-STORE-REPLAY）与 tests/test_scenario_templates.py::test_amo_replay_then_retry_completes[wbq_block]（S-FP-006-AMO-REPLAY），均为
      call 阶段断言失败，仍为 open/unconfirmed；已为当前 run 各发布一档 BUG-001-CASE-003（store）与 BUG-001-CASE-004（AMO），同时保留原 CASE-001/002 的原始 run
      绑定 results/20261225T130321Z-0161ba60 与 results/20261225T132504Z-695b3b05 不重绑；UTProject(action="summary") 现显示 Delivery status
      FAIL、current-run issue record count 2、unclassified_failures=[]、issues_total=2，与当前 CASE-003/004 记录一致。无有效波形（receipt waveforms={}，cases.json
      每个用例 waveform_errors 记 Native DUT produced no waveform，WaveInfo 对失败节点 UT_WAVEFORM_INVALID）。本次仅复核、更新审阅引用并发布当前 run CASE，未改测试、expected、seed、RTL
      或规格输入，未重跑，复用当前有效完整运行。未确认依据：derive 模式 documents={}，全部 20 条要求（MP-FP-001..018、MP-RESET、MP-EXTRA-001）保持 inferred/open，无 confirmed
      独立来源。观察限制：无任何节点有效原始波形；store_hit_resp.miss、probe_resp coh/data 与 3-bit id、atomic_resp 请求 id、io_error report_to_beu、prefetch_stat
      口径、ECC 前态等 OBS-V-01..10 缺口保持 open。必验 gap/残余责任与关闭条件：7 个 deferred 场景保持未证明（S-FP-010-IO-ERROR/OPEN-02、S-FP-013-LRSC-MATCH 与
      MISMATCH-INVALIDATE/OPEN-03、S-FP-016-EXTRA-META-ERROR/OPEN-02、S-FP-017-ECC-ERROR/OPEN-05+02、S-RESET-BOUNDARY/MP-RESET open、S-EXTRA-001-UNCLASSIFIED/OPEN-06），关闭需设计负责人/接口合同确认后补合法激励与独立判据；13
      个静态候选维持 11 unconfirmed、1 ruled-out（S-S3-MISS-READY-1 仅对当前编译 SV）、1 out-of-domain（S-SCALA-SV-VERSION-1，版本/输入一致性由设计负责人承接），均未满足
      rtl 所需的 confirmed requirement + 同轮波形条件。本复核不宣称硬件通过：真实 FAIL 与未确认/排除范围仍在，整体验收保持 FAIL/INCOMPLETE。
    next_action: 保留当前签名全量 results/20261225T134749Z-f970e336 与当前 CASE-003/004 及历史 CASE-001/002 原绑定证据不重绑；请设计/版本负责人确认权威 RTL 版本、构建输入与端口合同（S-SCALA-SV-VERSION-1、OPEN-01/06）、io_wbq_block_miss_req
      与 io_miss_req.valid/ready 合同（BUG-001-CASE-003/004 关闭前提）、错误上报/ECC/flag 定义（OPEN-02/05）、LR/SC 范围（OPEN-03）与复位取消合同（MP-RESET）；修复
      native 波形构建/注册后对两个 FAIL 节点定向复跑并用 WaveInfo 读取同轮窗口，按合同补 deferred 场景/静态候选的合法实验并重审 justified/optional 零点；若要以带残余披露的有限范围报告交付需用户确认
      OPEN-04，否则维持 FAIL/INCOMPLETE，不以 Check 通过或工作流结束声称原任务硬件验收达成。
```
