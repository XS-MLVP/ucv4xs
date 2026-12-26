
# LqPAddrModule_1 分阶段复核证据

## 来源与范围

本轮在阶段 15（按功能点补充测试）核对 `ut_project/docs/spec/design/LqPAddrModule_1.md` 的 requirements/behavior_groups/checkpoints 与 `ut_project/docs/spec/verification/LqPAddrModule_1.md` 的 active scenarios，并复核当时签名全量 `ut_project/results/20261225T145450Z-71d9f60b` 的用例结果与功能覆盖报告（`results/20261225T145450Z-71d9f60b/functional-coverage.json`、`manifest.json`、`cases.json`）。该阶段全量为完整选择，27 PASS / 0 FAIL / 0 UNCERTAIN。当前签名全量已更新为 `ut_project/results/20261225T164903Z-22ec2aef`（完整选择，30 PASS / 0 FAIL / 0 UNCERTAIN，build e178ec3651c9b9b3fd649810355a54269441eaf873ad0d78cff5c8f95143bc53，seed=643745），本文件下方的 refine_tests、random、line_coverage 与 review 均已对应当前全量。

复核发现原全量 `results/20261225T144004Z-a241b97a` 的 `manifest.json` 中 `functional_groups` 为 0，没有任何真实 DUT 用例把正式 `CoverageModel(capture=True)` 的采样接入比较路径；同时 S-TIMING-PHASE 的多口/全池相位、S-HOLD-DISABLED 的禁用口毒化类别与全池比较、S-PORTS-INDEPENDENT 的完整交叉、S-SCOPE-LINE 的低 2 位覆盖、S-REUSE-ORDER 的相邻拍/跨 bank 交错重写缺少真实全池比较。已在既有 `tests/test_scenario_templates.py` 的比较通过路径补充 `sample_write`/`sample_match`，新增 `tests/test_functional_points_refine.py` 补齐上述真实 DUT 场景与正式采样，并在 `env/driver.py`、`env/__init__.py` 增加 `write_consecutive` 事务入口以合法驱动相邻上升沿重写（测试中校验接受边 tick 差为 2，即相邻上升沿）。

```yaml
kind: stage_evidence
dut: LqPAddrModule_1
reviews:
  refine_tests:
    run: results/20261225T164903Z-22ec2aef
    source: ut_project/docs/spec/verification/LqPAddrModule_1.md
    observation: >-
      已逐场景复核当前签名全量的断言、独立 oracle 与完成义务：S-WRITE-SLOTS/S-WRITE-MULTIPORT 由
      tests/test_scenario_templates.py::test_s_write_slots_all_ports_full_mask 与
      tests/test_scenario_templates.py::test_s_write_multiport_classes_full_mask 覆盖全部 56 槽位 x 3 写口及多口类别，
      N+1 后逐槽位比较两个查询口完整 56 位 mask；S-MATCH-SET/S-MATCH-BITWALK 覆盖四类命中集合与 24 位正反例/全 0/全 1；
      新增 tests/test_functional_points_refine.py::test_refine_timing_phases_full_pool_masks 在全池上对 N 前、N 后与 N+1 前、
      N+1 后三个窗口比较两查询口完整 56 位 mask（单口与三口写，早可见断言为全 0）；
      test_refine_hold_poison_and_drain_full_pool 覆盖空闲、禁用口毒化（in_range 10、bank boundary 6/7、out_of_range 56/63，
      disabled_only 与 mixed_with_legal_write）及 finish 排空后全池比较；
      test_refine_query_ports_independent_matrix_full_pool 覆盖同拍两查询口 4x4 hit/miss x checkLine 模式、
      4x2 hit x key_relation 及 identical/disjoint/overlapping 命中集合，并含下一拍切换查询；
      test_refine_scope_line_matrix_full_pool 覆盖两模式 x 三键关系 x 两查询口 x 四种低 2 位存储键；
      test_refine_reuse_order_all_relations_and_drain 覆盖相邻/延时、同口/跨口重写与同拍/跨拍跨 bank 交错，
      在序列可见相位与 finish 排空后分别核对旧键撤销/新键命中；所有 expected 来自按接受历史维护的独立 56x24 模型，
      仅在 MaskChecker 比较完整 56 位 mask 通过后调用正式 CoverageModel 采样，不读取 DUT 内部 data_* 或 DelayN 状态。
      当前全量 functional-coverage.json 中 write/timing/hold/match/ports/scope/reuse 七组均为 100% 且 goal_met=true、
      has_illegal=false，30 个节点全部 PASS（含两个 random 节点与新增 test_refine_native_toggle_all_data_bits_and_write_decode）。仍未验证/未计入 PASS：CAM-ILLEGAL 的越界使能写 56..63 与同拍同地址多写保持
      deferred/open；删除端口 OBS-READ/OBS-RELEASE 不可观察，无 reset 的 OBS-RESET 初值不作规格，父层 allocated/valid/
      robIdx 过滤与 paddr 编码出域；所有要求依据仍为 derive 模式的 inferred/open，尚无设计 owner 确认的独立权威规格。
    next_action: >-
      保留当前签名全量作为功能覆盖与用例证据；后续原生覆盖阶段按 guide_doc/ut_coverage.md 另行复核 line/branch/toggle
      零点并处置。若取得设计 owner 权威规格/基线确认、受验输入或测试代码发生变化，按变更影响重新定向复验并签发新全量；
      CAM-ILLEGAL、删除端口与父层范围保持未证明，不得写成硬件通过。
  random:
    run: results/20261225T164903Z-22ec2aef
    source: ut_project/docs/spec/verification/LqPAddrModule_1.md
    observation: 已按 verification spec 的全部 11 个已声明场景（9 active + 2 deferred）逐项应用 behavior-equivalence 方法判断随机是否增加输入/历史/组合空间。当前签名全量
      results/20261225T164903Z-22ec2aef（full_selection=true，30 PASS / 0 FAIL / 0 UNCERTAIN，seed=643745）中 tests/test_random_scenarios.py::test_random_multiport_hold_and_reuse_history
      与 tests/test_random_scenarios.py::test_random_match_sets_and_query_port_relations 均 PASS，cases.json
      中两节点 roles=[random]、scenarios 分别覆盖 S-WRITE-MULTIPORT/S-HOLD-DISABLED/S-REUSE-ORDER 与 S-MATCH-SET/S-PORTS-INDEPENDENT/S-SCOPE-LINE、native_duts=DUTLqPAddrModule_1、declared_native_seed=643745，波形
      dut-9.fst/dut-10.fst 正常，故这六个场景以精确 nodeid 记为 tested；此前定向运行 results/20261225T150514Z-6dcdc935（selection 为两个精确 random 节点，full_selection=false，seed=643745，2 PASS / 0 FAIL / 0 UNCERTAIN）保留为原始定向证据。seed 接线核对：conftest.py:24-26 读取 --toffee-ut-seed、登记 user_properties 并调用
      DUTLqPAddrModule_1(native_argv(seed))；env/__init__.py:81-87 的 native_argv 返回 ["LqPAddrModule_1", "+verilator+seed+<seed>"]；dut/LqPAddrModule_1/__init__.py:22-23
      将 *args 传入 DutUnifiedBase；test_random_scenarios.py:22-29 的 _task_seed 断言 declared seed 等于请求 seed。两测试的 expected 全部来自独立
      TimelineCamModel（test_random_scenarios.py:32-79），仅按接受写边沿历史维护 56x24 存储并在可见边沿推进，按查询键与 checkLine 计算 56 位 mask，不读取 DUT 内部
      data_* 或 DelayN 寄存器，也不从实际输出反推 expected。激励仅取合法域：使能写地址 0..55 且同拍互异，禁用口毒化（含 56..63 poison 地址）只在 io_wen=0 时驱动，查询键为任意合法 24
      位；写事务断言 acceptance.edge.write==batch、等待可见边沿、outstanding_writes==0，finish 断言 complete/drained/outstanding_writes=0/idle_inputs_confirmed。其余
      5 个场景为有依据的 not-applicable：S-WRITE-SLOTS、S-TIMING-PHASE、S-MATCH-BITWALK 已由定向场景穷举全部离散等价类，随机抽样不增加新的输入/历史/结果域；S-ILLEGAL-OOB、S-ILLEGAL-MULTIWRITE
      保持 deferred/open 且缺独立判据，随机不能替代独立 expected。本次未发现真实 FAIL，无需登记 bug；未修改测试、未重复仿真。
    next_action: 复用当前签名全量 results/20261225T164903Z-22ec2aef 中两个 random 节点的精确 nodeid 与 declared_native_seed=643745 证据，并保留此前定向运行 results/20261225T150514Z-6dcdc935 作为原始定向记录；若测试、seed、规格或 RTL 变化，按精确节点定向复验并更新本复核；S-ILLEGAL-OOB 与 S-ILLEGAL-MULTIWRITE 继续保留 deferred/open，待设计 owner 确认合同后再补独立判据与合法激励。
    strategies:
    - scenario: S-WRITE-SLOTS
      status: not-applicable
      reason: 该场景已由定向测试对全部 56 槽位 x 3 写口做穷举覆盖，槽位/写口与写入落槽、未更新槽位保持的等价类没有剩余大空间；随机抽样槽位或 24 位键只会重复已穷举的类别，不增加新的输入、历史或响应结果域。
    - scenario: S-WRITE-MULTIPORT
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_multiport_hold_and_reuse_history
    - scenario: S-TIMING-PHASE
      status: not-applicable
      reason: 可见时序的合法等价类只有 N 前、N 后且 N+1 前、N+1 后三个固定相位窗口，且单口/多口均已由定向测试穷举；不存在可随机化的额外相位或历史维度，随机化采样时刻反而可能引入非预期采样相位，故不增加区分性空间。
    - scenario: S-HOLD-DISABLED
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_multiport_hold_and_reuse_history
    - scenario: S-MATCH-SET
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_match_sets_and_query_port_relations
    - scenario: S-MATCH-BITWALK
      status: not-applicable
      reason: 24 位逐位翻转正反例与全 0/全 1 边界已由定向场景穷举，24 位相等规则的全部单比特区分点和错误算法反例均已被覆盖；随机 24 位键不会产生新的等价类或新的可区分正误关系。
    - scenario: S-PORTS-INDEPENDENT
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_match_sets_and_query_port_relations
    - scenario: S-SCOPE-LINE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_match_sets_and_query_port_relations
    - scenario: S-REUSE-ORDER
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_multiport_hold_and_reuse_history
    - scenario: S-ILLEGAL-OOB
      status: not-applicable
      reason: 该场景保持 deferred/open：越界使能写 56..63 的合同语义未确认且无独立 expected，随机激励不能替代缺失的独立判据，也不得把 RTL 丢弃现象当作规格或制造 PASS；待设计 owner 确认后另行补合法激励与比较规则。
    - scenario: S-ILLEGAL-MULTIWRITE
      status: not-applicable
      reason: 该场景保持 deferred/open：同拍同地址多写的优先级与冲突语义未确认且无独立 expected，生成 RTL 未保留源码冲突断言；随机重复该非法输入不能产生可验证的正确预期，待设计 owner 确认后再补独立判据与合法激励。
  line_coverage:
    run: results/20261225T164903Z-22ec2aef
    source: ut_project/docs/spec/design/LqPAddrModule_1.md#范围与来源
    observation: 已核对当前签名全量 results/20261225T164903Z-22ec2aef（full_selection=true，30 PASS / 0 FAIL / 0 UNCERTAIN，build e178ec3651c9b9b3fd649810355a54269441eaf873ad0d78cff5c8f95143bc53，seed=643745）：line
      296/298（99.33%）、branch 116/116（100%）、toggle 2317/2317（100%），均达配置阈值 line=99/branch=99/toggle=90。已补 tests/test_functional_points_refine.py::test_refine_native_toggle_all_data_bits_and_write_decode，用全槽位
      0x000000/0xFFFFFF/0xAAAAAA/0x555555 合法写入和禁用口 56..63 毒化关闭全部 21 个 toggle 零点；定向 results/20261225T164850Z-96539535 的 CoverageInfo
      delta 显示 baseline_zeros=21、new_hits=21、pending=0。同构建旧全量 results/20261225T164459Z-418b3e4a 对账：toggle 2296→2317（+21 新命中、0
      回零），line 296 与 branch 116 未变。仅剩 LqPAddrModule_1_top.sv 273-274 两行未命中，属于 picker 自动生成顶层中的 DPI-C finish 导出函数（仅测试终止 harness，非
      DUT 设计 RTL；input_inventory.json 的 rtl 清单与设计规格范围均未列 top.sv 为设计源文件，且当前测试通过原生 Finish 路径结束，不调用该导出函数）。
    next_action: 保留 picker 顶层 DPI-C finish harness 两行的 justified 处置，不改动设计 RTL 或生成顶层；toggle 已达 100%，line/branch 达阈值。后续若生成顶层或测试结束路径改变（开始调用该
      DPI-C finish）则重新复核 actual zero counters，并继续以最新签名全量验收。
    uncovered:
    - metric: line
      build: e178ec3651c9b9b3fd649810355a54269441eaf873ad0d78cff5c8f95143bc53
      source: /home/piyan/XS/workspace/output/task-000027/workspace/ut_project/dut/LqPAddrModule_1/LqPAddrModule_1_top.sv
      line: 273
      status: justified
      reason: LqPAddrModule_1_top.sv 是 picker 自动生成的测试顶层，不是设计 RTL 源文件（设计规格范围与 input_inventory.json 的 rtl 清单仅列 6 个设计/源文件）；273-274
        是导出给原生 harness 的 DPI-C finish_J8QzCoG28wO 函数声明与 $finish 实现，仅用于模拟器终止 glue，不承载 DUT 端口或比较行为，当前测试通过 dut.Finish() 终止且不调用该
        DPI 导出，故不是本 DUT 设计功能路径。
    - metric: line
      build: e178ec3651c9b9b3fd649810355a54269441eaf873ad0d78cff5c8f95143bc53
      source: /home/piyan/XS/workspace/output/task-000027/workspace/ut_project/dut/LqPAddrModule_1/LqPAddrModule_1_top.sv
      line: 274
      status: justified
      reason: LqPAddrModule_1_top.sv 是 picker 自动生成的测试顶层，不是设计 RTL 源文件（设计规格范围与 input_inventory.json 的 rtl 清单仅列 6 个设计/源文件）；273-274
        是导出给原生 harness 的 DPI-C finish_J8QzCoG28wO 函数声明与 $finish 实现，仅用于模拟器终止 glue，不承载 DUT 端口或比较行为，当前测试通过 dut.Finish() 终止且不调用该
        DPI 导出，故不是本 DUT 设计功能路径。
  review:
    run: results/20261225T164903Z-22ec2aef
    source: ut_project/docs/spec/verification/LqPAddrModule_1.md#退出与残余
    observation: >-
      已对当前签名全量 results/20261225T164903Z-22ec2aef（full_selection=true，seed=643745，manifest 30 PASS / 0 FAIL / 0 UNCERTAIN，
      functional_groups=7，build e178ec3651c9b9b3fd649810355a54269441eaf873ad0d78cff5c8f95143bc53）完成综合复核：已依次通过
      UTProject audit 的 groups、checkpoints、refine、line_map、static、tests、line_coverage、random 与 comprehensive 结构检查，
      并逐项对账需求、behavior_groups、checkpoints、场景矩阵与静态候选。功能覆盖 functional-coverage.json coverage=100，write/timing/hold/match/ports/scope/reuse
      七组全部 goal_met=true、items_goal_met=true、has_illegal=false，无未命中 bin/cross 或 illegal 命中；30 个 PASS 含两个 random 节点
      tests/test_random_scenarios.py::test_random_multiport_hold_and_reuse_history 与 tests/test_random_scenarios.py::test_random_match_sets_and_query_port_relations
      （roles=[random]、declared_native_seed=643745、native_duts=DUTLqPAddrModule_1，波形 dut-9.fst/dut-10.fst）和新增
      tests/test_functional_points_refine.py::test_refine_native_toggle_all_data_bits_and_write_decode；静态候选 S-MULTIWRITE-OR 与 S-OOB-DROP 保持
      out-of-domain，S-TRIM-READ-RELEASE 保持 unconfirmed，当前无 FAIL/ERROR 节点（docs/bugs/open 无需新增 CASE）。原生覆盖 line 296/298
      （99.33%，仅 LqPAddrModule_1_top.sv 273-274 picker 顶层 DPI-C finish harness 两行 justified）、branch 116/116、toggle 2317/2317 达阈值
      line=99/branch=99/toggle=90，line_coverage 审阅 state=complete、unreviewed=0、gaps=0；当前设计/验证规格、测试、env、checker、coverage、transactions
      与 RTL 哈希和 receipt.source_after 一致，代码未变，故复用该已发布全量而未重跑仿真。残余明确披露：S-ILLEGAL-OOB（越界使能写 56..63）与
      S-ILLEGAL-MULTIWRITE（同拍同地址多写）保持 deferred/open，缺设计 owner 合同与独立判据；OBS-READ/OBS-RELEASE 因生成端口裁剪在本层不可观察；
      OBS-RESET 无 reset 端口且未写初值不作规格；OBS-PARENT 的 allocated/valid/robIdx 过滤、最老选择、redirect/revoke 与 paddr hash 编码出域由
      LoadQueueRAW/LqMaskModule 承接；本任务 derive 模式且 documents={}，全部依据保持 inferred/open（OPEN-SPEC-BASIS、OPEN-BASELINE、
      OPEN-COVERAGE-SCOPE、OPEN-EXTERNAL-OBS），不宣称硬件验收通过。
    next_action: >-
      保留当前签名全量 results/20261225T164903Z-22ec2aef 及已有运行/波形/覆盖原件作为交付与可追溯证据；源码/RTL/参数/构建输入未变时不重跑，
      若设计/测试/规格/构建输入变化则按变更影响定向复验并在需要时签发新全量；请任务负责人/设计 owner 提供权威独立规格、基线版本与合法域/冲突语义
      后升级 confirmed 并补测关闭 CAM-ILLEGAL 残余，删除端口与父层范围由各自承接方验证；硬件验收通过条件未达成，按报告交付如实披露已测 30 PASS、
      0 FAIL 与未测/不可观察/未确认范围。
```

## 断言与完成义务复核结果

- **独立 oracle**：所有功能用例的 expected 仅由按接受写历史维护的独立 56x24 存储模型按查询键与 checkLine 计算；比较位置为 `checker.MaskChecker` 对两个查询口完整 56 位 mask，不读取 DUT 内部状态，也不从观测反推 expected。
- **合法输入**：使能写地址均在 0..55 且同拍互异；禁用口毒化 payload 不当作合法写；越界使能写与同拍同地址多写未作为正常预期来源。
- **完成义务**：各场景在写入可见相位与排空后均完成真实写口驱动、两查询口全池比较、有界 `finish`/排空检查；S-REUSE-ORDER 的相邻拍场景通过 `env.write_consecutive` 连续接受并在测试中断言接受边 tick 差为 2，且由 `ReuseTracker` 分类断言为 adjacent 关系。
- **功能覆盖**：当前全量 `functional-coverage.json` 汇总 coverage=100，七组全部 `goal_met=true`、无未命中 bin 或 cross、无 illegal 命中；修复前的旧全量无功能覆盖组，不能作为本阶段证据复用。

## 仍未验证项与边界

- `S-ILLEGAL-OOB`（使能写地址 56..63）与 `S-ILLEGAL-MULTIWRITE`（同拍同地址多写）保持 deferred；合同语义未确认，不计入任何 PASS 或 covered。
- `OBS-READ` / `OBS-RELEASE`（生成优化删除的读与 release 端口）在本层不可观察，不能声称已验证。
- `OBS-RESET` 无 reset 端口，未写槽位初值不作规格；所有比较前已用合法写定义全池或仅比较已写槽位。
- `OBS-PARENT` allocated/valid/robIdx/redirect/willRevoke 过滤、最老选择与 paddr hash 编码由父块承接，不在本 DUT 验证范围。
- 本任务为 derive 模式且无独立权威规格，全部行为依据保持 inferred/open；本证据不等同硬件验收通过。
