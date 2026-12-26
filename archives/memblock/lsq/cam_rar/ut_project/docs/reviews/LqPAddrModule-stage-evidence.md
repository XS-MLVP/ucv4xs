
# LqPAddrModule 分阶段复核证据

## 来源与范围

对当前源码、原生构建与运行进行复核。当前工程为 `ut_document_mode=derive`，无设计 owner 独立规格；未确认项与出域范围保留为残余，不写成 PASS。

```yaml
kind: stage_evidence
dut: LqPAddrModule
reviews:
  refine_tests:
    run: results/20261225T170611Z-9394365c
    source: ut_project/docs/spec/verification/LqPAddrModule.md#场景与硬件事务计划
    observation: 当前签名全量 results/20261225T170611Z-9394365c（order=117，full_selection=true，seed=537762，receipt signature 4aac4421caf386ab4e8490bafc058518921d2045aaee67d6acd4f61ca73ed7c7，source_after
      与当前工作区一致，manifest 构建 d243d4b3dff294d8f18db2d42d41065994a430580ac16cbaaf63ad71017d1472）为 42/42 PASS、0 FAIL、0 UNCERTAIN（28
      个非 selftest 功能用例 + 14 个 selftest 用例），manifest functional_groups=8、coverage_complete=true。功能覆盖报告 coverage=100.0、covered=true：8
      个正式组（write/timing/hold/match/ports/reuse/init/domain）的覆盖点与 match.query_port×result_class 交叉全部达到 goal=100%，每组 collection_complete=true、covered=true、has_illegal=false、illegal_hits=[]；辅助自检组以
      capture=False 隔离，未进入正式功能覆盖报告。正式功能覆盖只在 MaskChecker 对真实 DUT 输出快照与独立 96 槽位模型比较通过后采样，selftest 由 Runner 暂停受管功能采样。逐场景断言与完成义务复核：14
      个 active 场景均由当前全量中的真实 DUT 用例实现（test_api_functional.py、test_scenario_templates.py，以及阶段 17 新增 test_random_scenarios.py 的 8
      个 @pytest.mark.random 用例和阶段 18 新增 test_coverage_closure.py::test_all_slots_each_write_port_and_complement_keys_toggle_closure）；这些用例仅经
      LqPAddrEnv 公共事务 API 驱动合法输入域（waddr 0..95、同拍使能地址互异、16 位键、禁用口毒化合法），与独立 96 槽位模型/本地期望字典逐位比较 4 组 96 位 mask，并在结尾以 finish() 核对未接受写/未结清响应为
      0 与 checker_failed=0；无 assert False 或空模板占位。文中引用的精确 nodeid 均在当前 42 项中实际存在且 PASS；阶段 17/18 新增的 8 个随机用例与 coverage_closure 用例（declared_native_seed=requested_seed=537762）全部
      PASS，既有 33 项通过保持。历史取消前失败 results/20261225T150025Z-31d78afd 为 env/__init__.py 中 TIMING_OBS_NEXT_HOLD_NEW_KEY_HIT 拼写导致的设施
      AttributeError，后续已修复；当前全量无失败。
    next_action: 保持当前全量 results/20261225T170611Z-9394365c 与同轮功能覆盖报告为最终复核基线；若后续修改测试、覆盖定义、模型或构建输入，按影响先定向复验再重发全量并重新执行 UTProject audit(refine)。仍未验证/未关闭：S-PORTS-CROPPED、S-DOMAIN-OUT-OF-RANGE、S-DOMAIN-CONFLICT
      为 out-of-domain，不作为正向覆盖；CAM-INIT 未写槽位初值查询语义保持 open（无 reset 且 data_* 无初值）；S-TIMING-EDGE 中 LoadQueueRAR.scala:123-124 “2 cycles”
      注释与生成 RTL 单沿可见的差异保持 gap；O-1/O-2/O-3/O-4 待用户或设计 owner 确认；本结论不构成父块或整机硬件验收通过。
  random:
    source: ut_project/docs/spec/verification/LqPAddrModule.md#大空间与定向抽样策略
    observation: 逐场景判断随机是否增加输入/历史/组合空间：8 个 active 场景（S-WRITE-SINGLE、S-WRITE-PARALLEL、S-HOLD-DISABLED-POISON、S-MATCH-VIOL、S-MATCH-RELEASE、S-PORTS-INDEP、S-REUSE-SAME-SLOT、S-REUSE-CROSS-BANK）存在大地址/键/并发/交错历史空间，已在
      tests/test_random_scenarios.py 新增 8 个 @pytest.mark.random 真实 DUT 用例；当前签名全量 results/20261225T170611Z-9394365c（order=117，full_selection=true，seed=537762，receipt
      signature 4aac4421caf386ab4e8490bafc058518921d2045aaee67d6acd4f61ca73ed7c7）42/42 PASS、0 FAIL、0 UNCERTAIN，manifest functional_groups=8、coverage_complete=true，功能覆盖
      coverage=100.0、covered=true。核对 strategies 中 8 个 tested 精确 nodeid 均在当前全量 cases.json 中实际存在且 PASS，roles=[random]，requested_seed=declared_native_seed=537762，native_duts=DUTLqPAddrModule(source=dut/LqPAddrModule/__init__.py)；每个随机用例仅调用
      LqPAddrEnv 公共事务 API，驱动合法域（waddr 0..95、同拍使能地址互异、16 位键、禁用口合法毒化地址/数据），由请求 seed 驱动 local random.Random 可复现生成，每拍用本地槽位 expected
      与 env.model 双源做完整 96 位 mask 比较、禁用口零副作用/邻槽保持检查并调用 finish() 核清义务。核对 conftest.py 种子接线：--toffee-ut-seed -> request.node.user_properties(toffee_ut_seed)
      + xsp.XSeed(seed) + DUTLqPAddrModule([+verilator+seed+{seed}])；声明值仍不独自证明 native argv 生效。其余 6 个 active 场景为可穷举/固定相位/边界集合/固定前导，3
      个 out-of-domain 场景无合法正向观察，均不以随机替代定向判据。
    next_action: 保持当前签名全量 results/20261225T170611Z-9394365c 为随机复核基线；若随机测试、环境、模型或构建输入变更，按影响先定向复验再重发全量并复核精确 nodeid 与 declared_native_seed/requested_seed。S-PORTS-CROPPED、S-DOMAIN-OUT-OF-RANGE、S-DOMAIN-CONFLICT
      保持 out-of-domain；CAM-INIT 未写槽位初值保持 open；S-TIMING-EDGE 的 “2 cycles” 注释差异保持 gap；O-1..O-4 待用户/设计 owner 确认。
    strategies:
    - scenario: S-WRITE-SINGLE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_single_port_writes_route_and_expire_old_keys
    - scenario: S-WRITE-PARALLEL
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_parallel_writes_same_and_cross_bank
    - scenario: S-WRITE-SLOT-SWEEP
      status: not-applicable
      reason: 96 槽位已由定向用例逐槽全遍历（s=0..95、唯一键、写口 s mod 3）并逐键完成 96 位 mask 比较；槽位与写口路由空间已穷尽，随机不再增加地址或身份空间，16 位键值变化不改变已覆盖的槽身份映射与完整相等判据。
    - scenario: S-TIMING-EDGE
      status: not-applicable
      reason: 写可见相位是固定单沿单拍性质，定向用例已用同一刺激的 W-/W+ 双相位与下一窗快照覆盖旧值/新值两结果域；随机化槽位或键值不增加相位状态，不能增加对提前/迟到/多拍的区分力。
    - scenario: S-HOLD-IDLE
      status: not-applicable
      reason: 空闲保持无状态转移，定向用例已覆盖连续空拍下命中/不命中查询与跨拍不变；随机化查询键或空拍数不增加保持语义的等价类，保持义务已由完整 mask 比较确定覆盖。
    - scenario: S-HOLD-DISABLED-POISON
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_disabled_poison_payloads_never_write
    - scenario: S-MATCH-VIOL
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_violation_ports_full_equality_queries
    - scenario: S-MATCH-RELEASE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_release_port2_full_equality_queries
    - scenario: S-MATCH-KEY-BOUNDARY
      status: not-applicable
      reason: 边界键集合固定且很小（0x0000、0xFFFF、bit15/bit0 单比特差），定向用例已逐值覆盖并区分位宽裁剪错误；随机 16 位键几乎不会命中这些精确边界/单比特关系，不能替代定向判据。
    - scenario: S-PORTS-INDEP
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_four_query_ports_independent_windows
    - scenario: S-PORTS-CROPPED
      status: not-applicable
      reason: out-of-domain：对应端口未导出（无合法驱动/观察点），不作为正向覆盖，也不应以随机测试制造不存在端口的激励。
    - scenario: S-REUSE-SAME-SLOT
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_adjacent_same_slot_overwrites
    - scenario: S-REUSE-CROSS-BANK
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_cross_bank_interleaved_overwrite_sequence
    - scenario: S-INIT-PREAMBLE
      status: not-applicable
      reason: 无 reset 上电前导是固定建立前态步骤，未写槽位初值语义保持 open 且被 written_mask 屏蔽；随机化空拍或写入顺序不增加可比较的已写槽位结果域，未写语义仍需设计 owner 确认。
    - scenario: S-DOMAIN-LEGAL-BOUNDS
      status: not-applicable
      reason: 合法边界地址集合固定且已由定向用例枚举（0、95、全部 12-entry bank 边界及 1/2/3 口互异写）；随机不增加边界取值，任意内部地址的合法写组合已由 S-WRITE-SINGLE/PARALLEL/REUSE
        随机用例补足。
    - scenario: S-DOMAIN-OUT-OF-RANGE
      status: not-applicable
      reason: out-of-domain：waddr 96..127 超出声明合法域 0..95 且无正向语义保证（O-4 待确认），随机测试仅驱动合法域，不把越界探针当作随机功能场景。
    - scenario: S-DOMAIN-CONFLICT
      status: not-applicable
      reason: out-of-domain：同拍同地址多写为源码断言禁止的非法输入且无独立优先级判据（O-4 待确认），随机激励构造器拒绝同拍使能地址重复，不纳入随机正向比较。
  line_coverage:
    run: results/20261225T170611Z-9394365c
    source: ut_project/docs/spec/design/LqPAddrModule.md#合法输入域（候选，inferred）
    observation: 当前签名全量 results/20261225T170611Z-9394365c（full_selection=true，seed=537762，build d243d4b3dff294d8f18db2d42d41065994a430580ac16cbaaf63ad71017d1472）为
      42/42 PASS、0 FAIL、0 UNCERTAIN，manifest functional_groups=8、coverage_complete=true。原生计数：line 485/487=99.59%（阈值99达標）、branch
      192/192=100%（阈值99达标）、toggle 3262/3308=98.61%（阈值90达标）。相对同构建同 seed 旧全量 165634（line 485/487、branch 192/192、toggle 2912/3308、396
      toggle 零点），新增 tests/test_coverage_closure.py::test_all_slots_each_write_port_and_complement_keys_toggle_closure 通过公共 LqPAddrEnv
      API 对全部 96 槽位逐写口写入 0xFFFF/0x0000 并在 4 个导出查询口做全 1/全 0 查询，用独立本地槽位字典+env.model 双源完整掩码比较并完成 finish() 义务；新增命中 350 个 toggle
      零点（mask 输出引脚/模块 wire 122、data_* 槽位位 153、writeAddrDec 低 96 位 32、sx_entryWriteEnVec 43），既有 line/branch 命中与功能覆盖 100% 保持。当前剩余
      46 个 toggle 零点全部是 LqPAddrModule.sv:615-617 的 writeAddrDec_0/1/2[96..127]；line 剩余 2 点 top.sv:817-818 为生成 wrapper 的 DPI
      finish 辅助函数。
    next_action: 保持当前全量 results/20261225T170611Z-9394365c 为基线；46 个 writeAddrDec[96..127] 零点在合法域 waddr 0..95 下不可达（仅越界 out-of-domain
      输入可置位），top.sv:817-818 为非 DUT 功能 DPI finish 辅助；若输入域、配置、RTL 或 wrapper 变更，或发现可实现新命中，需重新审查并更新本审阅。残余范围（out-of-domain、CAM-INIT
      open、S-TIMING-EDGE 注释差异 gap、O-1..O-4）仍按规格如实保留，不因覆盖达标升级为硬件验收通过。
    uncovered:
    - metric: line
      build: d243d4b3dff294d8f18db2d42d41065994a430580ac16cbaaf63ad71017d1472
      source: /home/piyan/XS/workspace/output/task-000026/workspace/ut_project/dut/LqPAddrModule/LqPAddrModule_top.sv
      line: 817
      status: justified
      reason: LqPAddrModule_top.sv:816-819 是生成仿真 wrapper 导出的 DPI finish_PfBDHOAjiEv 辅助函数（函数体仅 $finish），不属于 LqPAddrModule 设计行为或验证合同的可观测输出/副作用；测试履约以
        env.finish() 的有限义务核对完成，调用该 $finish 会直接终止仿真而非验证 DUT 行为，因此合法验证流程不执行该辅助函数；非 DUT 功能缺口。
    - metric: line
      build: d243d4b3dff294d8f18db2d42d41065994a430580ac16cbaaf63ad71017d1472
      source: /home/piyan/XS/workspace/output/task-000026/workspace/ut_project/dut/LqPAddrModule/LqPAddrModule_top.sv
      line: 818
      status: justified
      reason: LqPAddrModule_top.sv:816-819 是生成仿真 wrapper 导出的 DPI finish_PfBDHOAjiEv 辅助函数（函数体仅 $finish），不属于 LqPAddrModule 设计行为或验证合同的可观测输出/副作用；测试履约以
        env.finish() 的有限义务核对完成，调用该 $finish 会直接终止仿真而非验证 DUT 行为，因此合法验证流程不执行该辅助函数；非 DUT 功能缺口。
    - metric: toggle
      build: d243d4b3dff294d8f18db2d42d41065994a430580ac16cbaaf63ad71017d1472
      source: /home/piyan/XS/workspace/output/task-000026/workspace/ut_project/dut/LqPAddrModule/LqPAddrModule.sv
      line: 615
      group:
        scope: source-line
      status: justified
      reason: LqPAddrModule.sv:615-617 定义 writeAddrDec_0/1/2 = 128'h1 << io_waddr_k；剩余零点均位于 bit96..127（逐点见该三行目录，无低 96 位零点）。设计规格合法输入域限定
        waddr 0..95（transactions.WritePortCommand 同样拒绝 96..127），S-DOMAIN-OUT-OF-RANGE 明确为 out-of-domain 且不在合法激励/正向覆盖中；因此 bit96..127
        在任何合法激励下均不可置位/翻转，本层合同无可达刺激。若未来域扩展或确认越界语义需重新启用复核。
    - metric: toggle
      build: d243d4b3dff294d8f18db2d42d41065994a430580ac16cbaaf63ad71017d1472
      source: /home/piyan/XS/workspace/output/task-000026/workspace/ut_project/dut/LqPAddrModule/LqPAddrModule.sv
      line: 616
      group:
        scope: source-line
      status: justified
      reason: LqPAddrModule.sv:615-617 定义 writeAddrDec_0/1/2 = 128'h1 << io_waddr_k；剩余零点均位于 bit96..127（逐点见该三行目录，无低 96 位零点）。设计规格合法输入域限定
        waddr 0..95（transactions.WritePortCommand 同样拒绝 96..127），S-DOMAIN-OUT-OF-RANGE 明确为 out-of-domain 且不在合法激励/正向覆盖中；因此 bit96..127
        在任何合法激励下均不可置位/翻转，本层合同无可达刺激。若未来域扩展或确认越界语义需重新启用复核。
    - metric: toggle
      build: d243d4b3dff294d8f18db2d42d41065994a430580ac16cbaaf63ad71017d1472
      source: /home/piyan/XS/workspace/output/task-000026/workspace/ut_project/dut/LqPAddrModule/LqPAddrModule.sv
      line: 617
      group:
        scope: source-line
      status: justified
      reason: LqPAddrModule.sv:615-617 定义 writeAddrDec_0/1/2 = 128'h1 << io_waddr_k；剩余零点均位于 bit96..127（逐点见该三行目录，无低 96 位零点）。设计规格合法输入域限定
        waddr 0..95（transactions.WritePortCommand 同样拒绝 96..127），S-DOMAIN-OUT-OF-RANGE 明确为 out-of-domain 且不在合法激励/正向覆盖中；因此 bit96..127
        在任何合法激励下均不可置位/翻转，本层合同无可达刺激。若未来域扩展或确认越界语义需重新启用复核。
  review:
    run: results/20261225T170611Z-9394365c
    source: ut_project/docs/spec/verification/LqPAddrModule.md#退出与残余
    observation: 综合复核基于当前签名全量 results/20261225T170611Z-9394365c（order=117，full_selection=true，seed=537762，receipt signature
      4aac4421caf386ab4e8490bafc058518921d2045aaee67d6acd4f61ca73ed7c7，source_after 与当前工作区一致，manifest 构建 d243d4b3dff294d8f18db2d42d41065994a430580ac16cbaaf63ad71017d1472），42/42
      PASS、0 FAIL、0 UNCERTAIN（28 非 selftest 功能用例 + 14 selftest）。UTProject audit groups/checkpoints/refine 均返回 ok=true；document_mode=derive
      且 documents 为空，无输入文档逐行 line_map（不编造）。需求与检查点对账：8 条 requirements（CAM-WRITE/CAM-TIMING/CAM-HOLD/CAM-MATCH/CAM-PORTS/CAM-REUSE/CAM-INIT/CAM-DOMAIN）与
      13 个 checkpoints 结构审计通过；验证规格 17 个场景中 14 个 active 场景均由当前全量带 @pytest.mark.scenario 的真实 DUT PASS 用例覆盖，另 3 个 out-of-domain（S-PORTS-CROPPED、S-DOMAIN-OUT-OF-RANGE、S-DOMAIN-CONFLICT）无合法正向观察、不计入
      PASS；behavior_matrix 保留 planned/gap/na/out-of-domain 计划状态未回填结果。功能覆盖：当前全量 manifest functional_groups=8、coverage_complete=true，functional-coverage.json
      coverage=100.0、covered=true，8 个正式组覆盖点与交叉全部 goal=100%、collection_complete=true、has_illegal=false、illegal_hits=[]。原生覆盖：CoverageInfo
      当前全量 line 485/487=99.59%（阈值 99 达标，2 点 justified）、branch 192/192=100%（阈值 99 达标）、toggle 3262/3308=98.61%（阈值 90 达标，46 点 justified），review.state=complete、gaps=0、unreviewed=0、有效覆盖率均
      100%；阶段 18 新增 coverage_closure 用例贡献 350 个 toggle 新命中。阶段 15/17/18 的 refine_tests/random/line_coverage 已核对并更新到当前全量（random
      省略 run，按当前全量节点与 seed 对账），未沿用旧 run 结论。静态候选：LqPAddrModule-static-review.md 维持 5 个候选（S-TIMING-2CYCLE-1 与 S-INIT-UNWRITTEN-1
      为 unconfirmed，S-CONFLICT-OR-1/S-WADDR-RANGE-1/S-PORTS-CROPPED-1 为 out-of-domain），无 confirmed rtl 失败、无 FAIL nodeid，未发布
      Bug；其原文动态引用的 164242Z 为历史有效原件，RTL/规格 hash 未变且当前全量同 nodeid 仍为 PASS。残余：S-PORTS-CROPPED/S-DOMAIN-OUT-OF-RANGE/S-DOMAIN-CONFLICT
      为 out-of-domain；CAM-INIT 未写槽位初值语义 open；S-TIMING-EDGE 的 LoadQueueRAR.scala:123-124 “2 cycles” 注释差异 gap；O-1..O-4 待用户/设计
      owner 确认。真实 gap/open 与自动汇总结论不冲突（交付仍为含披露局限的报告，不宣称硬件通过），仅覆盖当前导出端口与声明合法输入域，不构成父块/整机硬件验收通过。
    next_action: 以当前全量 results/20261225T170611Z-9394365c 为最终复核基线；若 RTL/参数/构建输入、规格、测试、模型或覆盖定义发生变化，先按影响定向复验并重发全量，再重跑 audit(groups/checkpoints/refine/random)
      与 CoverageInfo 复核。关闭条件：O-1/O-2 由设计 owner 提供独立规格并确认版本与 “2 cycles” 注释含义；CAM-INIT 确认未写槽位初值与上电语义；O-4 确认 waddr 96..127、同拍同地址多写与裁剪端口处置；确认后更新规格、按需补测并升级
      basis。在此之前保持残余披露，不删除项、不降低覆盖目标，且不把本结论当作硬件验收通过。
```

## 逐场景用例与完成义务复核

| 场景 | 用例 nodeid（tests/） | 独立比较与完成义务复核 |
|---|---|---|
| S-WRITE-SINGLE | test_api_functional.py::test_minimal_legal_transaction_phases_and_fixed_expected；test_single_write_routes_target_slot_only[3 组参数]；test_finish_requires_acceptance_and_quiesce_leaves_no_side_effect；test_random_scenarios.py::test_random_single_port_writes_route_and_expire_old_keys | 固定 expected 与独立模型比较，阶段分离与 quiesce/finish 义务核对通过；随机用例双源期望比较旧键失效与新键命中并 finish 核清 |
| S-WRITE-PARALLEL | test_scenario_templates.py::test_parallel_writes_same_and_cross_bank_no_crosstalk；test_random_scenarios.py::test_random_parallel_writes_same_and_cross_bank | 同 bank/跨 bank 2~3 口并发写，逐键 mask 比较，禁用口毒化无副作用；随机同/跨 bank 并发写逐拍双源比较 |
| S-WRITE-SLOT-SWEEP | test_scenario_templates.py::test_all_96_slots_unique_key_sweep_port_rotation；test_coverage_closure.py::test_all_slots_each_write_port_and_complement_keys_toggle_closure | 96 槽逐槽写与 24 个四键窗口全量比较，written_count=96；阶段 18 补测每槽×每写口写 0xFFFF/0x0000 双源比较并 finish |
| S-TIMING-EDGE | test_api_functional.py::test_write_visible_after_accepting_edge_with_pre_post_snapshots | 边沿前旧值、边沿后新值及下一空拍保持三窗比较 |
| S-HOLD-IDLE | test_api_functional.py::test_idle_cycles_hold_state_and_query_results | 连续空拍命中/不命中查询与模型一致且跨拍不变 |
| S-HOLD-DISABLED-POISON | test_api_functional.py::test_disabled_write_ports_do_not_modify_storage；test_all_disabled_poison_cycle_with_multi_hit_query_holds_state；test_random_scenarios.py::test_random_disabled_poison_payloads_never_write | 禁用口变化毒化 payload 与使能口并发，最终查询无残留；随机毒化用例核对禁用口零副作用 |
| S-MATCH-VIOL | test_api_functional.py::test_violation_ports_full_16bit_equality_masks；test_random_scenarios.py::test_random_violation_ports_full_equality_queries | 3 个 releaseViolationM 口不命中/单命中/多槽同键/单比特差/跨 bank 比较；随机查询双源比较 |
| S-MATCH-RELEASE | test_api_functional.py::test_release_port2_full_equality_and_no_cross_port_mapping；test_random_scenarios.py::test_random_release_port2_full_equality_queries | releaseM port2 全结果域比较，异端口键无串用；随机查询双源比较 |
| S-MATCH-KEY-BOUNDARY | test_api_functional.py::test_key_boundary_requires_full_16bit_equality | 0x0000/0xFFFF/bit15/bit0 差键完整 16 位比较 |
| S-PORTS-INDEP | test_api_functional.py::test_four_query_ports_are_independent_in_same_window；test_random_scenarios.py::test_random_four_query_ports_independent_windows | 同窗 4 口互异键与轮换键期望掩码互异比较；随机窗口核对 4 组 mask 互异 |
| S-REUSE-SAME-SLOT | test_api_functional.py::test_adjacent_cycle_same_slot_overwrite_has_no_stale_key；test_random_scenarios.py::test_random_adjacent_same_slot_overwrites | 相邻拍同槽覆盖，旧键失效新键生效并空拍保持；随机覆盖序列逐拍双源比较 |
| S-REUSE-CROSS-BANK | test_scenario_templates.py::test_cross_bank_interleaved_overwrite_sequence_per_cycle_model；test_random_scenarios.py::test_random_cross_bank_interleaved_overwrite_sequence | 9 拍跨 bank 交错/并发写逐拍模型比较，最终键与 stale/poison 不命中；随机交错序列终点 stale 查询比较 |
| S-INIT-PREAMBLE | test_api_functional.py::test_init_preamble_masks_unwritten_slots_and_establishes_state | 无 reset 空拍不比较未写槽位，合法写建立前态后仅比较已写位 |
| S-DOMAIN-LEGAL-BOUNDS | test_scenario_templates.py::test_legal_boundary_addresses_and_distinct_multiport_writes | 0/95 与 bank 边界及互异 1~3 口写全部接受并正确路由 |

功能覆盖核对（同轮 `results/20261225T170611Z-9394365c/functional-coverage.json`）：write（ports_enabled 8 bin、addr_class 5 bin、slot_written 96 bin、write_effect 4 bin）、timing（phase 3 bin、observation 5 bin）、hold（hold_mode 3 bin、query_class 3 bin、observed_effect 3 bin）、match（query_port 4 bin、result_class 6 bin、key_boundary 5 bin 及 query_port×result_class 24 bin 交叉）、ports（query_set 2 bin、ports_checked 1 bin、isolation_property 4 bin）、reuse（reuse_pattern 3 bin、overwrite_port 2 bin、overwrite_result 3 bin、reused_bank 4 bin）、init（preamble_stage 3 bin、written_scope 3 bin）、domain（addr_domain 5 bin、concurrent_distinct 3 bin）全部 100% 命中。

## 综合复核记录（阶段 19）

- 结构审计：UTProject(action="audit", phase="groups"/"checkpoints"/"refine"/"random") 均返回 ok=true；document_mode=derive 且 documents 为空，无输入文档逐行 line_map（不编造）。8 条 requirements、13 个 checkpoints 与验证规格 17 个场景（14 active + 3 out-of-domain）账目一致。
- 当前签名全量：`results/20261225T170611Z-9394365c`（order=117，full_selection=true，seed=537762，receipt signature `4aac4421caf386ab4e8490bafc058518921d2045aaee67d6acd4f61ca73ed7c7`，build `d243d4b3dff294d8f18db2d42d41065994a430580ac16cbaaf63ad71017d1472`）为 42/42 PASS、0 FAIL、0 UNCERTAIN（28 个非 selftest 功能用例 + 14 个 selftest）。
- 功能覆盖：manifest functional_groups=8、coverage_complete=true；functional-coverage.json coverage=100.0、covered=true，8 个正式组全部 goal=100%、collection_complete=true、has_illegal=false、illegal_hits=[]；selftest 组不受管采样，不计功能覆盖信用。
- 原生覆盖：CoverageInfo 当前全量 line 485/487=99.59%（阈值 99 达标，2 点 justified）、branch 192/192=100%（阈值 99 达标）、toggle 3262/3308=98.61%（阈值 90 达标，46 点 justified），review.state=complete、gaps=0、unreviewed=0，有效覆盖率均 100%；剩余 2 个 line 点为 top.sv:817-818 DPI finish wrapper，46 个 toggle 零点是 writeAddrDec[96..127]（waddr 合法域 0..95 不可达）。阶段 18 coverage_closure 用例贡献 350 个 toggle 新命中，line/branch 命中保持。
- 阶段 15/17/18 复核更新：refine_tests、random、line_coverage 已更新或核对到当前全量；8 个 `@pytest.mark.random` 精确 nodeid 在当前 cases.json 中存在且 PASS，requested_seed=declared_native_seed=537762；未沿用旧 run 的 33/33 或 41/41 判定。
- 静态候选：`LqPAddrModule-static-review.md` 维持 5 个候选（S-TIMING-2CYCLE-1、S-INIT-UNWRITTEN-1 为 unconfirmed；S-CONFLICT-OR-1、S-WADDR-RANGE-1、S-PORTS-CROPPED-1 为 out-of-domain）；无 confirmed rtl 失败、无 FAIL nodeid，未发布 Bug；旧文引用 164242Z 为可追溯历史原件，RTL/规格 hash 未变且当前全量同 nodeid 仍 PASS。
- 冲突检查：真实 gap/open/out-of-domain 已如实保留，未删除项、未降低覆盖目标、未改生成统计；自动汇总结论的 INCOMPLETE 局限与本复核一致，不宣称硬件验收通过。

## 未验证与残余

- out-of-domain：S-PORTS-CROPPED（无导出端口）、S-DOMAIN-OUT-OF-RANGE（waddr 96..127）、S-DOMAIN-CONFLICT（同拍同地址多写）不纳入合法激励或正向覆盖。
- gap/open：S-INIT-PREAMBLE 的未写槽位初值语义（CAM-INIT open）、S-TIMING-EDGE 的 “2 cycles” 注释差异（LoadQueueRAR.scala:123-124）、O-1/O-2/O-3/O-4 均待用户或设计 owner 确认。
- 静态候选未关闭：S-TIMING-2CYCLE-1 与 S-INIT-UNWRITTEN-1 保持 unconfirmed（依赖 O-1/O-2 及初值语义确认），3 个 out-of-domain 候选仅记录承接与重分类条件，不作为正向 PASS 依据。
- 本结论只覆盖 LqPAddrModule 当前导出端口与声明合法输入域，不证明父块过滤、partial-address 编码或整机硬件验收。
