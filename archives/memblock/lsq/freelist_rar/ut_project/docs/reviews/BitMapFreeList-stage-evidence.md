
# BitMapFreeList 分阶段复核证据

## 来源与范围

本文件记录 BitMapFreeList 各阶段的主观复核证据。当前条目对应阶段 15（按功能点补充测试）及阶段 18（原生行覆盖复盘与补缺），依据当前签名的完整运行 results/20261225T164844Z-25be79cd（51 节点全部 PASS）、设计/验证规格与真实测试节点复核；BMF-CONTRACT 保持 open，所有 oracle 仍为 inferred，不构成硬件 PASS。

```yaml
kind: stage_evidence
dut: BitMapFreeList
reviews:
  refine_tests:
    run: results/20261225T145143Z-70d777a6
    source: ut_project/docs/spec/verification/BitMapFreeList.md
    observation: >-
      已按设计规格 behavior_groups/checkpoints 与验证规格 23 个 active 场景逐项反查
      当前测试入口、合法输入、观察/比较位置与完成义务。完整运行 46 个节点全部 PASS
      （24 个真实 DUT 功能节点覆盖 23 个 active 场景，22 个环境/API/检查器自检）；
      checker 仅在 canAllocate_r=1 的连续有效前缀上比较 allocateSlot，canAllocate_r=0
      为 don't-care；所有已接受周期由 env.finish() 结清 requests_accepted、
      cycles_checked、snapshots_compared 三者一致，独立 FreeListModel 逐身份核对
      槽位交付、窗口 FIFO、保留集、拍初 windowCount 回填资格与下一拍可见时序。
      反查发现 bitmapfreelist.alloc 交叉 allocate_count_x_prefix 缺少合法组合
      count_1 × prefix_2（windowCount=2 时 allocateCount=1），已补真实 DUT 用例
      tests/test_scenario_cases.py::test_s_alloc_count1_with_two_valid_offers，核对仅
      消费头部槽位且余下 1 项有效 offer 与独立账本一致。新全量功能覆盖 8 个正式组
      均达到 100%，无未达目标或非法命中。
    next_action: >-
      保留 BMF-CONTRACT open 与全部 inferred oracle 残余；原生 line/branch 零点及
      逐项依据由后续 line_coverage 阶段按 CoverageInfo 审阅，当前不宣称覆盖验收或
      硬件通过。
  random:
    source: ut_project/docs/spec/verification/BitMapFreeList.md
    observation: 按验证规格 behavior_matrix/scenarios 的 27 个唯一场景逐一判断约束随机价值：多拍重叠、回填去重/高边界、环形与多轮回绕及活动期复位由 3 个新增 @pytest.mark.random
      真实 DUT 节点覆盖（tests/test_random_cases.py::test_random_mixed_legal_cycles、test_random_wrap_multiround、test_random_reset_midop）；简单可穷举的单拍复位/分配/容量边界及
      open/out-of-domain 场景记录具体 not-applicable 理由。定向运行 results/20261225T164305Z-b1a8c7b7 以 seed=405499 执行 3 个随机节点全部 PASS，声明
      seed、record_property 与回执 requested_seed 一致；所有随机输入由独立 FreeListModel 生成并逐拍比较，完成义务由 env.finish() 结清。
    next_action: 保留 BMF-CONTRACT open 与全部 inferred oracle 残余；若后续合并全量发布，按当前用例回执复核实际 nodeid、random marker 与 seed；原生行/分支/翻转覆盖审阅仍归后续
      line_coverage 阶段。
    strategies:
    - scenario: S-RESET-INIT
      status: not-applicable
      reason: 复位初态固定为窗口 [0..5] 与 canAllocate=111，单拍确定性结果已由定向用例穷举，随机不增加合法输入或历史；DUT 无错误/故障端口，复位期有效事务属 out-of-domain。
    - scenario: S-RESET-MIDOP
      status: tested
      nodeid: tests/test_random_cases.py::test_random_reset_midop
    - scenario: S-ALLOC-COUNT0
      status: not-applicable
      reason: allocateCount=0 为单一固定前缀消费宽度，定向用例已穷举，随机不增加该简单单拍场景的输入或历史空间。
    - scenario: S-ALLOC-COUNT1
      status: not-applicable
      reason: 单槽位确认前缀仅有固定合法取值 1，定向用例已覆盖（含两项有效 offer 组合），随机不增加离散输入空间；DUT 无错误响应端口。
    - scenario: S-ALLOC-COUNT2
      status: not-applicable
      reason: 双槽位确认前缀固定为 2，定向用例已穷举，随机不增加该简单单拍场景空间。
    - scenario: S-ALLOC-COUNT3
      status: not-applicable
      reason: 三槽位满带宽确认前缀固定为 3，定向用例已穷举，随机不增加该简单单拍场景空间。
    - scenario: S-CAPACITY-ZERO
      status: not-applicable
      reason: 窗口容量 0 为耗尽的确定性边界，定向用例已精确到达并比较 000，随机不增加有限边界空间。
    - scenario: S-CAPACITY-ONE
      status: not-applicable
      reason: 窗口容量 1 为单点边界，定向用例已精确到达并比较 100 与槽位身份，随机不增加有限边界空间。
    - scenario: S-CAPACITY-TWO
      status: not-applicable
      reason: 窗口容量 2 为单点边界，定向用例已精确到达并比较 110 与槽位身份，随机不增加有限边界空间。
    - scenario: S-CAPACITY-THREE
      status: not-applicable
      reason: 窗口容量 3 为单点边界，定向用例已精确到达并耗尽确认 000，随机不增加有限边界空间。
    - scenario: S-CAPACITY-FULL
      status: not-applicable
      reason: 满窗容量 6 为固定边界，定向用例已逐拍耗尽并核对 0..5 各交付一次，随机不增加有限边界空间。
    - scenario: S-REFILL-SINGLE-LOW
      status: tested
      nodeid: tests/test_random_cases.py::test_random_mixed_legal_cycles
    - scenario: S-REFILL-MULTI-ASC
      status: tested
      nodeid: tests/test_random_cases.py::test_random_mixed_legal_cycles
    - scenario: S-REFILL-HIGH-BOUNDARY
      status: tested
      nodeid: tests/test_random_cases.py::test_random_mixed_legal_cycles
    - scenario: S-REFILL-DEDUP-RESERVED
      status: tested
      nodeid: tests/test_random_cases.py::test_random_mixed_legal_cycles
    - scenario: S-REFILL-FULL-SUPPRESS
      status: tested
      nodeid: tests/test_random_cases.py::test_random_mixed_legal_cycles
    - scenario: S-REFILL-NEXT-CYCLE
      status: tested
      nodeid: tests/test_random_cases.py::test_random_mixed_legal_cycles
    - scenario: S-OVERLAP-ROOM
      status: tested
      nodeid: tests/test_random_cases.py::test_random_mixed_legal_cycles
    - scenario: S-OVERLAP-FULL
      status: tested
      nodeid: tests/test_random_cases.py::test_random_mixed_legal_cycles
    - scenario: S-OVERLAP-SUSTAIN
      status: tested
      nodeid: tests/test_random_cases.py::test_random_mixed_legal_cycles
    - scenario: S-WRAP-MULTI-ROUND
      status: tested
      nodeid: tests/test_random_cases.py::test_random_wrap_multiround
    - scenario: S-WRAP-RING-ROTATE
      status: tested
      nodeid: tests/test_random_cases.py::test_random_wrap_multiround
    - scenario: S-WRAP-EDGE-SLOTS
      status: tested
      nodeid: tests/test_random_cases.py::test_random_wrap_multiround
    - scenario: S-CONTRACT-SOURCE-GAP
      status: not-applicable
      reason: BMF-CONTRACT 为 open/deferred，缺少独立 confirmed 规格，随机不能定义 pass/fail 或产生合法比较义务，保持 gap。
    - scenario: S-OOD-OVERALLOC
      status: not-applicable
      reason: 非法输入域；随机生成器按独立模型保持 allocateCount 不超过连续有效前缀，不生成超分配探针。
    - scenario: S-OOD-FREEBITMAP
      status: not-applicable
      reason: 非法输入域；随机生成器始终保留 reservedMask 位为 1 且不制造非法所有权位图，非法位图由调用者与上层承接。
    - scenario: S-OOD-UPPER-BLOCK
      status: not-applicable
      reason: 出域；仅驱动单 top BitMapFreeList 的合法事务，不生成 LoadQueueRAR 父块多拍集成或旧基线变体激励。
  line_coverage:
    run: results/20261225T164844Z-25be79cd
    source: ut_project/docs/spec/verification/BitMapFreeList.md
    observation: 已核对当前全量 51 节点全部 PASS、构建 31944407ac396da1954fdc6abf117b5af6b0585ba8dcc68d2755b21ceb7b55e5 与同构建上一份全量 results/20261225T164541Z-a3d5c57d
      双向对账：新增命中 toggle BitMapFreeList.sv:1396 refillSlotOH_selected_89 与 1527 refillSlotOH_selected_1_60（由新增合法独立模型用例 tests/test_scenario_cases.py::test_s_refill_candidate_selection_boundaries
      在定向 run results/20261225T164758Z-828faabb 命中并在全量确认），旧命中无回零；剩余 7 个零点逐点对照 RTL 行上下文、设计规格与验证规格 §2：top.sv:41-42 是生成 top wrapper
      的 DPI-C finish stub，不属于 BitMapFreeList DUT 事务功能；BitMapFreeList.sv:2629 是 ENABLE_INITIAL_REG_ initial 块的 reset==0 else
      分支，合法复位域要求先断言 reset；toggle 71/1938/2087 是 3 位 headPtr/tailPtr 加 1/2 的 4 位 wire 最高位，值域不超过 7 故 bit[3] 结构性恒 0；toggle 290
      是 3 个 1 位候选和 sum_95 的 bit[2]，三者最大和为 3 故恒 0。
    next_action: 保留 BMF-CONTRACT open/inferred 残余与 refine_tests/random 既有条目；后续若 RTL、参数、构建或测试输入变化，按新全量重查受影响零点与依据；本阶段不宣称硬件通过。
    uncovered:
    - metric: branch
      build: 31944407ac396da1954fdc6abf117b5af6b0585ba8dcc68d2755b21ceb7b55e5
      source: /home/piyan/XS/workspace/output/task-000022/workspace/ut_project/dut/BitMapFreeList/BitMapFreeList.sv
      line: 2629
      group:
        scope: source-line
      status: justified
      reason: BitMapFreeList.sv:2629 的 else 分支属于 Verilator 生成的 ENABLE_INITIAL_REG_ initial 块 `if (reset) ... end` 的无复位初始化路径；验证规格
        §2 复位域规定 reset 高有效且复位释放后窗口初值为 [0..5]，合法事务前态始终先断言复位，故 reset==0 的初始随机/未初始化路径不属于合法操作，功能复位由 S-RESET-INIT/MIDOP 验证。
    - metric: line
      build: 31944407ac396da1954fdc6abf117b5af6b0585ba8dcc68d2755b21ceb7b55e5
      source: /home/piyan/XS/workspace/output/task-000022/workspace/ut_project/dut/BitMapFreeList/BitMapFreeList_top.sv
      line: 41
      status: justified
      reason: BitMapFreeList_top.sv:41-42 是构建生成 top wrapper 中的 export DPI-C finish 桩（function void finish_...; $finish; endfunction），仅用于仿真终止接口，不是
        BitMapFreeList DUT 功能；验证规格 §1/§2 将责任限定于 BitMapFreeList 的端口与事务行为，测试通过 native Finish() 结束而不调用该生成桩。
    - metric: line
      build: 31944407ac396da1954fdc6abf117b5af6b0585ba8dcc68d2755b21ceb7b55e5
      source: /home/piyan/XS/workspace/output/task-000022/workspace/ut_project/dut/BitMapFreeList/BitMapFreeList_top.sv
      line: 42
      status: justified
      reason: BitMapFreeList_top.sv:41-42 是构建生成 top wrapper 中的 export DPI-C finish 桩（function void finish_...; $finish; endfunction），仅用于仿真终止接口，不是
        BitMapFreeList DUT 功能；验证规格 §1/§2 将责任限定于 BitMapFreeList 的端口与事务行为，测试通过 native Finish() 结束而不调用该生成桩。
    - metric: toggle
      build: 31944407ac396da1954fdc6abf117b5af6b0585ba8dcc68d2755b21ceb7b55e5
      source: /home/piyan/XS/workspace/output/task-000022/workspace/ut_project/dut/BitMapFreeList/BitMapFreeList.sv
      line: 71
      group:
        scope: source-line
      status: justified
      reason: BitMapFreeList.sv:71 wire readPtrs_new_value_1 = 4'({1'h0, headPtr_value} + 4'h1)，headPtr_value 是 3 位窗口指针且设计规格
        §1 规定 windowSize=6（取值 0..5），加 1 后最大为 6，4 位结果 bit[3] 结构性恒 0，无法翻转。
    - metric: toggle
      build: 31944407ac396da1954fdc6abf117b5af6b0585ba8dcc68d2755b21ceb7b55e5
      source: /home/piyan/XS/workspace/output/task-000022/workspace/ut_project/dut/BitMapFreeList/BitMapFreeList.sv
      line: 290
      group:
        scope: source-line
      status: justified
      reason: BitMapFreeList.sv:290 sum_95 = 3'({2'h0, refillSlotOH_selected_0} + {1'h0, 2'(_GEN_1 + _GEN_2)}) 是 refillSlotOH_selected_0..2
        三个 1 位候选标志的 3 位和，_GEN_1/_GEN_2 各为 2 位 0/1 值，三项最大和为 3（3'b011），bit[2] 结构性恒 0，无法翻转；设计规格 §3.2 BMF-REFILL 每拍最多回填 3 个槽位。
    - metric: toggle
      build: 31944407ac396da1954fdc6abf117b5af6b0585ba8dcc68d2755b21ceb7b55e5
      source: /home/piyan/XS/workspace/output/task-000022/workspace/ut_project/dut/BitMapFreeList/BitMapFreeList.sv
      line: 1938
      group:
        scope: source-line
      status: justified
      reason: BitMapFreeList.sv:1938 writePtr_new_value_1 = 4'({1'h0, tailPtr_value} + 4'h1)，tailPtr_value 是 3 位窗口尾指针，设计规格 §1
        windowSize=6（取值 0..5），加 1 后最大为 6，bit[3] 结构性恒 0，无法翻转。
    - metric: toggle
      build: 31944407ac396da1954fdc6abf117b5af6b0585ba8dcc68d2755b21ceb7b55e5
      source: /home/piyan/XS/workspace/output/task-000022/workspace/ut_project/dut/BitMapFreeList/BitMapFreeList.sv
      line: 2087
      group:
        scope: source-line
      status: justified
      reason: BitMapFreeList.sv:2087 writePtr_new_value_2 = 4'({1'h0, tailPtr_value} + 4'h2)，tailPtr_value 是 3 位窗口尾指针（0..5），加
        2 后最大为 7，4 位结果 bit[3] 结构性恒 0，无法翻转。
  review:
    run: results/20261225T164844Z-25be79cd
    source: ut_project/docs/spec/verification/BitMapFreeList.md
    observation: 已按当前签名全量 results/20261225T164844Z-25be79cd（order 125，full_selection=true，seed 994930，build 31944407ac396da1954fdc6abf117b5af6b0585ba8dcc68d2755b21ceb7b55e5）逐项复核：51
      个节点全部 PASS（29 个功能节点含 6 个 API、20 个场景定向与 3 个 @pytest.mark.random 节点，22 个环境/API/checker 自检），0 FAIL，summary 的 missing_scenarios
      为空，23 个 active 场景均由带 @pytest.mark.scenario 的真实 DUT 通过节点覆盖，S-CONTRACT-SOURCE-GAP 与 3 个 out-of-domain 场景保持排除；3 个随机节点声明 seed
      与回执 requested seed=994930 一致。功能覆盖 functional-coverage.json 8 个正式组全部 goal_met=true、coverage=100%、collection_complete=true、has_illegal=false、sampling_backend=manual
      无回退，无未达目标。原生覆盖审阅 review.state=complete、gaps_total=0、unreviewed_total=0：line 75/77、branch 15/16、toggle 2076/2080，剩余 7 个零点均已按当前构建逐点
      justified（2 个生成 wrapper finish stub、1 个 initial reset-else、4 个结构性恒 0 位），有效覆盖率 line/branch/toggle 均为 100%。UTProject(audit)
      的 groups/checkpoints/refine/line_map/random/static_validation/comprehensive/line_coverage 均 ok；line_map 因 derive 模式无输入文档而空。静态候选对账：S-WRAP-1/S-REFILL-ORDER-1/S-CALLER-1
      由当前全量对应节点反证为 ruled-out，S-TIMING-1 仍为 unconfirmed（BMF-CONTRACT open），S-ASSERT-1 为 out-of-domain；refine_tests 旧 run results/20261225T145143Z-70d777a6
      与 static-review 引用的 results/20261225T145644Z-79736b10 仍可读取，但当前有效完整证据统一为 results/20261225T164844Z-25be79cd。真实残余与自动汇总结论一致：summary
      为 INCOMPLETE，7 条需求（BMF-RESET/ALLOC/CAPACITY/REFILL/OVERLAP/WRAP/CONTRACT）均为 inferred/open 未确认，scope_exclusions 列出 4 个场景与
      static:S-ASSERT-1/S-TIMING-1，故不宣称硬件 PASS。
    next_action: 保持 BMF-CONTRACT open 与全部 inferred oracle 残余；待用户/设计负责人提供并确认当前 BitMapFreeList 基线的独立规格后，重核全部 oracle、S-TIMING-1
      语义与覆盖处置；若 RTL、参数、构建或测试输入变化，按新签名全量重查受影响节点、功能覆盖与原生零点，不以本次复核替代硬件验收。
```

## 仍未验证的项

- BMF-CONTRACT 为 open：当前没有启动时提供的独立 confirmed 规格，旧基线文档与当前单 top RTL 冲突，所有要求与 oracle 仅为 inferred，不能宣称 DUT 硬件 PASS。
- S-CONTRACT-SOURCE-GAP 保持 deferred/gap；S-OOD-OVERALLOC、S-OOD-FREEBITMAP、S-OOD-UPPER-BLOCK 为非法/出域项，未执行且不计入通过范围。
- 原生覆盖（当前全量 results/20261225T164844Z-25be79cd，构建 31944407ac396da1954fdc6abf117b5af6b0585ba8dcc68d2755b21ceb7b55e5）：line 75/77、branch 15/16、toggle 2076/2080；剩余 7 个零点已逐项登记 justified（2 个生成 wrapper finish stub、1 个 initial reset-else、4 个结构性恒 0 位），有效覆盖率均达阈值，原始百分比照实保留。
- LoadQueueRAR 父块集成与旧文档所述其他变体不在本 DUT 范围。
