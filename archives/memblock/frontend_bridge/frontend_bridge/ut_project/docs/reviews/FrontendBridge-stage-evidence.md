
# FrontendBridge 分阶段复核证据

## 来源与范围

本文件记录 FrontendBridge Toffee UT 各阶段的主观复核证据。运行证据使用当前签名全量回执；未执行、未导出或缺少独立合同的项保持残余，不记为通过。

## 15 refine_tests

本轮按功能点复核了 design/verification 规格中的 active 场景、checker 断言与完成义务，并修正功能覆盖采样与补充合法并发用例。

## 17 random

本轮按场景评估约束随机是否扩展输入、历史或组合空间；定向已穷举或合同 open/出域的场景记 not-applicable，其余使用真实 DUT 随机节点并核对 seed 接线。

```yaml
kind: stage_evidence
dut: FrontendBridge
reviews:
  refine_tests:
    run: results/20261225T145746Z-c9902b4a
    source: ut_project/docs/spec/verification/FrontendBridge.md#检查点与场景对应
    observation: 以当前签名全量 results/20261225T145746Z-c9902b4a（37/37 PASS，0 FAIL，0 UNCERTAIN，full_selection=true）重查：功能覆盖报告 results/20261225T145746Z-c9902b4a/functional-coverage.json
      为 covered=true、coverage=100%，a_transport/d_transport/fixed_fields/independence/capacity 五组均 goal_met=true、items_goal_met=true（samples
      333/238/116/370/288，has_illegal=false，collection_complete=true）。逐场景复核断言与完成义务：S-A-SINGLE/S-A-BURST/S-A-FIELDS/S-A-BACKPRESSURE/S-D-SINGLE/S-D-BURST/S-D-FIELDS/S-D-BACKPRESSURE-ICACHECTRL/S-D-NOREADY/S-FIXED-ICACHE-A/S-FIXED-INSTRUNCACHE-A/S-FIXED-ICACHECTRL-D/S-INDEPENDENCE-AD/S-INDEPENDENCE-STALL/S-CAPACITY-A/S-CAPACITY-D-ICACHECTRL/S-CAPACITY-SAME-CYCLE
      均有真实原生 DUT 用例；每个接受事务由独立账本按接受快照经 transactions.expected_output_fields 推导 expected 并逐条比较，scoreboard 记录 checked/passed，finish
      在有界窗口结清账本并检查空闲窗口无额外输出，背压窗口逐拍比较稳定性。阶段 15 的修正（checker.py fixed_fields 采样守卫、burst 采样、independence 三路纯 A/纯 D 并发用例）在本次全量中继续生效并复核；原阶段
      15 运行 results/20261225T143618Z-b4cb4127（33/33）仅为历史依据，当前以 results/20261225T145746Z-c9902b4a 为准。未修改 DUT RTL、规格要求或覆盖目标。
    next_action: S-RESET-EMPTY/S-RESET-INFLIGHT 仍为 open/deferred（FBR-INT-04 缺独立 reset 合同，不计通过）；未导出字段（ICache A mask/data、ICacheCtrl
      A param/corrupt、InstrUncache A opcode/size/source/mask/data、ICache D param/size/sink、InstrUncache D opcode/param/size/sink）与
      ICache/InstrUncache 无 in_d_ready 的反压/满边界保持 OBS gap；TL 合法域、A/D 配对与上层集成/取指取消保持 out-of-domain。原生覆盖审阅已绑定当前全量并全部 justified（有效覆盖
      100%），保留既有依据，若 RTL/参数/测试台变化需重查。
  random:
    run: results/20261225T145746Z-c9902b4a
    source: ut_project/docs/spec/verification/FrontendBridge.md#行为划分、等价类与抽样理由
    observation: >-
      当前签名全量 results/20261225T145746Z-c9902b4a 为 37/37 PASS（0 FAIL，0 UNCERTAIN，
      full_selection=true，requested seed 441401）。逐场景评估随机是否增加输入、历史或组合空间：宽字段取值
      （256-bit data、48/30-bit address、64-bit data 等）、随机 burst 长度、随机背压窗口与相位、容量满/同拍边界
      及三路并发/停顿组合由 tests/test_random_scenarios.py 的三个 @pytest.mark.random 真实 DUT 用例覆盖，使用
      独立 per-path FIFO 账本与 transactions.expected_output_fields 导出字段 oracle、Scoreboard 与有界 finish
      结清义务，未新增未确认 expected 或改变 DUT RTL/规格/覆盖目标。种子接线：conftest.py 的 seed fixture 由
      RunToffee 请求种子驱动，native_dut 将其作为 +verilator+seed+ 传给 DUTFrontendBridge 并以 record_property
      声明 toffee_ut_seed；当前全量三个随机节点 cases.json 的 declared_native_seed 均为 441401 且与
      requested_seed 一致；随机测试使用 random.Random(seed) 生成字段、保持与重试序列。S-RESET-EMPTY 与
      S-RESET-INFLIGHT 因 FBR-INT-04 reset 合同 open/deferred 且无独立 oracle 记 not-applicable；S-OOD-* 属
      上层出域记 not-applicable。
    next_action: >-
      随机节点已随当前全量核对 seed 与 native DUT；后续如扩展多 seed，可继续用 RunToffee(targets=[精确随机节点],
      seed=...) 并保持 declared_native_seed 与请求一致。复位场景待独立 reset 合同确认后补成对检查；未导出字段与
      无 ready 容量/反压仍为 OBS gap，上层协议与集成保持 out-of-domain。
    strategies:
      - scenario: S-A-SINGLE
        status: tested
        nodeid: tests/test_random_scenarios.py::test_random_a_fields_burst_backpressure
      - scenario: S-A-BURST
        status: tested
        nodeid: tests/test_random_scenarios.py::test_random_a_fields_burst_backpressure
      - scenario: S-A-FIELDS
        status: tested
        nodeid: tests/test_random_scenarios.py::test_random_a_fields_burst_backpressure
      - scenario: S-A-BACKPRESSURE
        status: tested
        nodeid: tests/test_random_scenarios.py::test_random_a_fields_burst_backpressure
      - scenario: S-D-SINGLE
        status: tested
        nodeid: tests/test_random_scenarios.py::test_random_d_fields_burst_backpressure
      - scenario: S-D-BURST
        status: tested
        nodeid: tests/test_random_scenarios.py::test_random_d_fields_burst_backpressure
      - scenario: S-D-FIELDS
        status: tested
        nodeid: tests/test_random_scenarios.py::test_random_d_fields_burst_backpressure
      - scenario: S-D-BACKPRESSURE-ICACHECTRL
        status: tested
        nodeid: tests/test_random_scenarios.py::test_random_d_fields_burst_backpressure
      - scenario: S-D-NOREADY
        status: tested
        nodeid: tests/test_random_scenarios.py::test_random_d_fields_burst_backpressure
      - scenario: S-FIXED-ICACHE-A
        status: tested
        nodeid: tests/test_random_scenarios.py::test_random_a_fields_burst_backpressure
      - scenario: S-FIXED-INSTRUNCACHE-A
        status: tested
        nodeid: tests/test_random_scenarios.py::test_random_a_fields_burst_backpressure
      - scenario: S-FIXED-ICACHECTRL-D
        status: tested
        nodeid: tests/test_random_scenarios.py::test_random_d_fields_burst_backpressure
      - scenario: S-RESET-EMPTY
        status: not-applicable
        reason: "FBR-INT-04 reset 生效沿、复位期间与释放后合同 open（deferred），无独立 oracle；随机合法刺激不能产生可判定的 expected，故不构造随机。"
      - scenario: S-RESET-INFLIGHT
        status: not-applicable
        reason: "FBR-INT-04 在途取消语义 open（deferred），随机在途状态缺独立 expected，不能以 RTL 清指针现象作判据；待独立 reset 合同确认后补成对检查。"
      - scenario: S-INDEPENDENCE-AD
        status: tested
        nodeid: tests/test_random_scenarios.py::test_random_mixed_concurrency_stall_isolation
      - scenario: S-INDEPENDENCE-STALL
        status: tested
        nodeid: tests/test_random_scenarios.py::test_random_mixed_concurrency_stall_isolation
      - scenario: S-CAPACITY-A
        status: tested
        nodeid: tests/test_random_scenarios.py::test_random_a_fields_burst_backpressure
      - scenario: S-CAPACITY-D-ICACHECTRL
        status: tested
        nodeid: tests/test_random_scenarios.py::test_random_d_fields_burst_backpressure
      - scenario: S-CAPACITY-SAME-CYCLE
        status: tested
        nodeid: tests/test_random_scenarios.py::test_random_a_fields_burst_backpressure
      - scenario: S-OOD-TL-LEGALITY
        status: not-applicable
        reason: "TL 协议合法域与字段语义属上层出域（out-of-domain），本层只使用端口位宽内且满足 valid/ready 的值；随机不构造非法 TL 编码作反例。"
      - scenario: S-OOD-PAIRING
        status: not-applicable
        reason: "A/D 请求-响应配对与终结属上层出域（out-of-domain），本 DUT 为纯结构桥，随机不改变本层按独立账本比较导出身份字段。"
      - scenario: S-OOD-FETCH-CANCEL
        status: not-applicable
        reason: "Frontend 取指取消合同属上层出域（out-of-domain），本层 reset 仍为 open/deferred；随机不改变该边界。"
      - scenario: S-OOD-INTEGRATION
        status: not-applicable
        reason: "L2/MemBlock 集成、总线活性与缓存一致性属上层出域（out-of-domain）；本层随机仅覆盖三路独立端口级传输。"
  review:
    run: results/20261225T145746Z-c9902b4a
    source: ut_project/docs/spec/verification/FrontendBridge.md#独立-oracle、观察点与负对照
    observation: 以当前签名全量 results/20261225T145746Z-c9902b4a（37/37 PASS，0 FAIL，0 UNCERTAIN，full_selection=true，requested seed 441401，构建
      b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90）对全量范围复核：UTProject audit groups/checkpoints/refine 及 static/static_validation/line_map/review/comprehensive/final
      均 ok；document_mode=derive 且无输入文档，line_map 无逐行映射对象（不适用）；功能覆盖报告 results/20261225T145746Z-c9902b4a/functional-coverage.json
      为 covered=true、coverage=100%，a_transport/d_transport/fixed_fields/independence/capacity 五组均 goal_met=true（samples 333/238/116/370/288，has_illegal=false，collection_complete=true）；原生覆盖
      line/branch/toggle 零点审阅绑定当前 run 且必验缺口全部 justified（effective_coverage line/branch/toggle 均 100%，threshold 99/99/90，eligible
      111/66/7474，justified 20/6/79）；3 个 @pytest.mark.random 节点 cases.json declared_native_seed=441401 且与 requested_seed 一致；静态候选仍为
      3 unconfirmed、1 ruled-out、2 out-of-domain，无 rtl 根因结论；规格 10 条要求（FBR-INT-01..10）在 derive 模式均为 inferred，其 active 场景均已有真实原生
      DUT 用例、独立账本 expected 与有界完成义务，行为矩阵与 OBS/出域/na 逐格对账一致；FBR-INT-04（S-RESET-EMPTY/S-RESET-INFLIGHT）为 open/deferred，未导出字段与无 in_d_ready
      通路为 OBS gap，TL 合法域/配对/取指取消/集成保持 out-of-domain。与自动汇总对账：UTProject summary 为 status=INCOMPLETE（run=results/20261225T145746Z-c9902b4a，tests
      PASS 37，problems/missing_scenarios/unclassified_failures 均空，unconfirmed_requirements=FBR-INT-01..10，scope_exclusions 含 S-RESET-EMPTY/S-RESET-INFLIGHT/S-OOD-*/static:*），与本复核披露的
      open/gap/out-of-domain 残余一致，无冲突；用例全 PASS 不等于硬件全部验收。前置复核对应：random 与 line_coverage 已绑定当前 run；refine_tests 已由历史 run results/20261225T143618Z-b4cb4127
      更新到当前 run 并复核结论未变；代码/RTL/规格未变，复用有效完整运行。
    next_action: 保留当前全量 results/20261225T145746Z-c9902b4a 与既有有效审阅；交付为验证报告并如实披露限制，不宣称完整硬件验收。若后续 RTL/参数/测试台或输入变化，先按既有配方重建并重新运行全量、重查功能与原生覆盖；取得独立
      reset/TL/消费者合同后回补 FBR-INT-04 与 OBS 缺口对应场景与 expected，再复验受影响节点。自动汇总 INCOMPLETE 状态需在独立要求确认与残余关闭后方可转为完整验收。
  line_coverage:
    run: results/20261225T145746Z-c9902b4a
    source: ut_project/docs/spec/design/FrontendBridge.md
    observation: 已核对当前签名全量 results/20261225T145746Z-c9902b4a（37/37 PASS，full_selection=true）的 line/branch/toggle 原始零点：补充定向互补载荷用例后
      toggle 新增 25 个透传数据/地址位命中，剩余 20 line + 6 branch 零点全部为 Queue2 生成 initial 初始化分支与 wrapper DPI finish 函数体；剩余 79 toggle 零点全部为合同固定字段常量（ICache
      A param/data/opcode/user_reqSource、InstrUncache A param/data、ICacheCtrl D sink）或无 in_d_ready 时队列永不满导致的结构常数（full/enq_ready/out_d_ready）。逐项对照
      design/FrontendBridge.md 固定字段来源与观察表、各 Buffer.sv 常量/连线及 Queue2 结构。
    next_action: 保留上述 justified 依据；若 RTL/参数/配置或测试台结构变化，需重新核对常量字段与无 ready 通路可达性并更新审阅。
    uncovered:
    - metric: branch
      build: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
      source: /home/piyan/XS/workspace/output/task-000021/workspace/FrontendBridge/Queue2_TLBundleA_11.sv
      line: 114
      group:
        scope: source-line
      status: justified
      reason: 该分支为 Queue2_TLBundle*.sv 的 `ifdef ENABLE_INITIAL_REG_` initial 块内 `if (reset)` 初始化分支；initial 在 time 0 执行时 reset
        为 0，功能复位由已覆盖的 always 块承担，测试台在构造后才拉高 reset，故此初始化分支不可达，不属功能缺口。
    - metric: branch
      build: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
      source: /home/piyan/XS/workspace/output/task-000021/workspace/FrontendBridge/Queue2_TLBundleA_7.sv
      line: 114
      group:
        scope: source-line
      status: justified
      reason: 该分支为 Queue2_TLBundle*.sv 的 `ifdef ENABLE_INITIAL_REG_` initial 块内 `if (reset)` 初始化分支；initial 在 time 0 执行时 reset
        为 0，功能复位由已覆盖的 always 块承担，测试台在构造后才拉高 reset，故此初始化分支不可达，不属功能缺口。
    - metric: branch
      build: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
      source: /home/piyan/XS/workspace/output/task-000021/workspace/FrontendBridge/Queue2_TLBundleA_9.sv
      line: 110
      group:
        scope: source-line
      status: justified
      reason: 该分支为 Queue2_TLBundle*.sv 的 `ifdef ENABLE_INITIAL_REG_` initial 块内 `if (reset)` 初始化分支；initial 在 time 0 执行时 reset
        为 0，功能复位由已覆盖的 always 块承担，测试台在构造后才拉高 reset，故此初始化分支不可达，不属功能缺口。
    - metric: branch
      build: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
      source: /home/piyan/XS/workspace/output/task-000021/workspace/FrontendBridge/Queue2_TLBundleD_10.sv
      line: 110
      group:
        scope: source-line
      status: justified
      reason: 该分支为 Queue2_TLBundle*.sv 的 `ifdef ENABLE_INITIAL_REG_` initial 块内 `if (reset)` 初始化分支；initial 在 time 0 执行时 reset
        为 0，功能复位由已覆盖的 always 块承担，测试台在构造后才拉高 reset，故此初始化分支不可达，不属功能缺口。
    - metric: branch
      build: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
      source: /home/piyan/XS/workspace/output/task-000021/workspace/FrontendBridge/Queue2_TLBundleD_12.sv
      line: 110
      group:
        scope: source-line
      status: justified
      reason: 该分支为 Queue2_TLBundle*.sv 的 `ifdef ENABLE_INITIAL_REG_` initial 块内 `if (reset)` 初始化分支；initial 在 time 0 执行时 reset
        为 0，功能复位由已覆盖的 always 块承担，测试台在构造后才拉高 reset，故此初始化分支不可达，不属功能缺口。
    - metric: branch
      build: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
      source: /home/piyan/XS/workspace/output/task-000021/workspace/FrontendBridge/Queue2_TLBundleD_7.sv
      line: 110
      group:
        scope: source-line
      status: justified
      reason: 该分支为 Queue2_TLBundle*.sv 的 `ifdef ENABLE_INITIAL_REG_` initial 块内 `if (reset)` 初始化分支；initial 在 time 0 执行时 reset
        为 0，功能复位由已覆盖的 always 块承担，测试台在构造后才拉高 reset，故此初始化分支不可达，不属功能缺口。
    - metric: line
      build: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
      source: /home/piyan/XS/workspace/output/task-000021/workspace/FrontendBridge/Queue2_TLBundleA_11.sv
      line: 115
      status: justified
      reason: Queue2_TLBundle*.sv 的 110-117 行位于 `ifdef ENABLE_INITIAL_REG_` 的 initial 块内，仅在 time 0 且 reset 为高时执行寄存器随机初值复位；本构建
        time 0 时 reset 输入为 0，功能复位由已覆盖的 always @(posedge clock or posedge reset) 块承担（conftest.py 在构造后驱动 reset）。该初始化分支在当前测试流程不可达，不是功能缺口。
    - metric: line
      build: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
      source: /home/piyan/XS/workspace/output/task-000021/workspace/FrontendBridge/Queue2_TLBundleA_11.sv
      line: 116
      status: justified
      reason: Queue2_TLBundle*.sv 的 110-117 行位于 `ifdef ENABLE_INITIAL_REG_` 的 initial 块内，仅在 time 0 且 reset 为高时执行寄存器随机初值复位；本构建
        time 0 时 reset 输入为 0，功能复位由已覆盖的 always @(posedge clock or posedge reset) 块承担（conftest.py 在构造后驱动 reset）。该初始化分支在当前测试流程不可达，不是功能缺口。
    - metric: line
      build: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
      source: /home/piyan/XS/workspace/output/task-000021/workspace/FrontendBridge/Queue2_TLBundleA_11.sv
      line: 117
      status: justified
      reason: Queue2_TLBundle*.sv 的 110-117 行位于 `ifdef ENABLE_INITIAL_REG_` 的 initial 块内，仅在 time 0 且 reset 为高时执行寄存器随机初值复位；本构建
        time 0 时 reset 输入为 0，功能复位由已覆盖的 always @(posedge clock or posedge reset) 块承担（conftest.py 在构造后驱动 reset）。该初始化分支在当前测试流程不可达，不是功能缺口。
    - metric: line
      build: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
      source: /home/piyan/XS/workspace/output/task-000021/workspace/FrontendBridge/Queue2_TLBundleA_7.sv
      line: 115
      status: justified
      reason: Queue2_TLBundle*.sv 的 110-117 行位于 `ifdef ENABLE_INITIAL_REG_` 的 initial 块内，仅在 time 0 且 reset 为高时执行寄存器随机初值复位；本构建
        time 0 时 reset 输入为 0，功能复位由已覆盖的 always @(posedge clock or posedge reset) 块承担（conftest.py 在构造后驱动 reset）。该初始化分支在当前测试流程不可达，不是功能缺口。
    - metric: line
      build: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
      source: /home/piyan/XS/workspace/output/task-000021/workspace/FrontendBridge/Queue2_TLBundleA_7.sv
      line: 116
      status: justified
      reason: Queue2_TLBundle*.sv 的 110-117 行位于 `ifdef ENABLE_INITIAL_REG_` 的 initial 块内，仅在 time 0 且 reset 为高时执行寄存器随机初值复位；本构建
        time 0 时 reset 输入为 0，功能复位由已覆盖的 always @(posedge clock or posedge reset) 块承担（conftest.py 在构造后驱动 reset）。该初始化分支在当前测试流程不可达，不是功能缺口。
    - metric: line
      build: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
      source: /home/piyan/XS/workspace/output/task-000021/workspace/FrontendBridge/Queue2_TLBundleA_7.sv
      line: 117
      status: justified
      reason: Queue2_TLBundle*.sv 的 110-117 行位于 `ifdef ENABLE_INITIAL_REG_` 的 initial 块内，仅在 time 0 且 reset 为高时执行寄存器随机初值复位；本构建
        time 0 时 reset 输入为 0，功能复位由已覆盖的 always @(posedge clock or posedge reset) 块承担（conftest.py 在构造后驱动 reset）。该初始化分支在当前测试流程不可达，不是功能缺口。
    - metric: line
      build: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
      source: /home/piyan/XS/workspace/output/task-000021/workspace/FrontendBridge/Queue2_TLBundleA_9.sv
      line: 111
      status: justified
      reason: Queue2_TLBundle*.sv 的 110-117 行位于 `ifdef ENABLE_INITIAL_REG_` 的 initial 块内，仅在 time 0 且 reset 为高时执行寄存器随机初值复位；本构建
        time 0 时 reset 输入为 0，功能复位由已覆盖的 always @(posedge clock or posedge reset) 块承担（conftest.py 在构造后驱动 reset）。该初始化分支在当前测试流程不可达，不是功能缺口。
    - metric: line
      build: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
      source: /home/piyan/XS/workspace/output/task-000021/workspace/FrontendBridge/Queue2_TLBundleA_9.sv
      line: 112
      status: justified
      reason: Queue2_TLBundle*.sv 的 110-117 行位于 `ifdef ENABLE_INITIAL_REG_` 的 initial 块内，仅在 time 0 且 reset 为高时执行寄存器随机初值复位；本构建
        time 0 时 reset 输入为 0，功能复位由已覆盖的 always @(posedge clock or posedge reset) 块承担（conftest.py 在构造后驱动 reset）。该初始化分支在当前测试流程不可达，不是功能缺口。
    - metric: line
      build: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
      source: /home/piyan/XS/workspace/output/task-000021/workspace/FrontendBridge/Queue2_TLBundleA_9.sv
      line: 113
      status: justified
      reason: Queue2_TLBundle*.sv 的 110-117 行位于 `ifdef ENABLE_INITIAL_REG_` 的 initial 块内，仅在 time 0 且 reset 为高时执行寄存器随机初值复位；本构建
        time 0 时 reset 输入为 0，功能复位由已覆盖的 always @(posedge clock or posedge reset) 块承担（conftest.py 在构造后驱动 reset）。该初始化分支在当前测试流程不可达，不是功能缺口。
    - metric: line
      build: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
      source: /home/piyan/XS/workspace/output/task-000021/workspace/FrontendBridge/Queue2_TLBundleD_10.sv
      line: 111
      status: justified
      reason: Queue2_TLBundle*.sv 的 110-117 行位于 `ifdef ENABLE_INITIAL_REG_` 的 initial 块内，仅在 time 0 且 reset 为高时执行寄存器随机初值复位；本构建
        time 0 时 reset 输入为 0，功能复位由已覆盖的 always @(posedge clock or posedge reset) 块承担（conftest.py 在构造后驱动 reset）。该初始化分支在当前测试流程不可达，不是功能缺口。
    - metric: line
      build: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
      source: /home/piyan/XS/workspace/output/task-000021/workspace/FrontendBridge/Queue2_TLBundleD_10.sv
      line: 112
      status: justified
      reason: Queue2_TLBundle*.sv 的 110-117 行位于 `ifdef ENABLE_INITIAL_REG_` 的 initial 块内，仅在 time 0 且 reset 为高时执行寄存器随机初值复位；本构建
        time 0 时 reset 输入为 0，功能复位由已覆盖的 always @(posedge clock or posedge reset) 块承担（conftest.py 在构造后驱动 reset）。该初始化分支在当前测试流程不可达，不是功能缺口。
    - metric: line
      build: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
      source: /home/piyan/XS/workspace/output/task-000021/workspace/FrontendBridge/Queue2_TLBundleD_10.sv
      line: 113
      status: justified
      reason: Queue2_TLBundle*.sv 的 110-117 行位于 `ifdef ENABLE_INITIAL_REG_` 的 initial 块内，仅在 time 0 且 reset 为高时执行寄存器随机初值复位；本构建
        time 0 时 reset 输入为 0，功能复位由已覆盖的 always @(posedge clock or posedge reset) 块承担（conftest.py 在构造后驱动 reset）。该初始化分支在当前测试流程不可达，不是功能缺口。
    - metric: line
      build: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
      source: /home/piyan/XS/workspace/output/task-000021/workspace/FrontendBridge/Queue2_TLBundleD_12.sv
      line: 111
      status: justified
      reason: Queue2_TLBundle*.sv 的 110-117 行位于 `ifdef ENABLE_INITIAL_REG_` 的 initial 块内，仅在 time 0 且 reset 为高时执行寄存器随机初值复位；本构建
        time 0 时 reset 输入为 0，功能复位由已覆盖的 always @(posedge clock or posedge reset) 块承担（conftest.py 在构造后驱动 reset）。该初始化分支在当前测试流程不可达，不是功能缺口。
    - metric: line
      build: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
      source: /home/piyan/XS/workspace/output/task-000021/workspace/FrontendBridge/Queue2_TLBundleD_12.sv
      line: 112
      status: justified
      reason: Queue2_TLBundle*.sv 的 110-117 行位于 `ifdef ENABLE_INITIAL_REG_` 的 initial 块内，仅在 time 0 且 reset 为高时执行寄存器随机初值复位；本构建
        time 0 时 reset 输入为 0，功能复位由已覆盖的 always @(posedge clock or posedge reset) 块承担（conftest.py 在构造后驱动 reset）。该初始化分支在当前测试流程不可达，不是功能缺口。
    - metric: line
      build: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
      source: /home/piyan/XS/workspace/output/task-000021/workspace/FrontendBridge/Queue2_TLBundleD_12.sv
      line: 113
      status: justified
      reason: Queue2_TLBundle*.sv 的 110-117 行位于 `ifdef ENABLE_INITIAL_REG_` 的 initial 块内，仅在 time 0 且 reset 为高时执行寄存器随机初值复位；本构建
        time 0 时 reset 输入为 0，功能复位由已覆盖的 always @(posedge clock or posedge reset) 块承担（conftest.py 在构造后驱动 reset）。该初始化分支在当前测试流程不可达，不是功能缺口。
    - metric: line
      build: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
      source: /home/piyan/XS/workspace/output/task-000021/workspace/FrontendBridge/Queue2_TLBundleD_7.sv
      line: 111
      status: justified
      reason: Queue2_TLBundle*.sv 的 110-117 行位于 `ifdef ENABLE_INITIAL_REG_` 的 initial 块内，仅在 time 0 且 reset 为高时执行寄存器随机初值复位；本构建
        time 0 时 reset 输入为 0，功能复位由已覆盖的 always @(posedge clock or posedge reset) 块承担（conftest.py 在构造后驱动 reset）。该初始化分支在当前测试流程不可达，不是功能缺口。
    - metric: line
      build: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
      source: /home/piyan/XS/workspace/output/task-000021/workspace/FrontendBridge/Queue2_TLBundleD_7.sv
      line: 112
      status: justified
      reason: Queue2_TLBundle*.sv 的 110-117 行位于 `ifdef ENABLE_INITIAL_REG_` 的 initial 块内，仅在 time 0 且 reset 为高时执行寄存器随机初值复位；本构建
        time 0 时 reset 输入为 0，功能复位由已覆盖的 always @(posedge clock or posedge reset) 块承担（conftest.py 在构造后驱动 reset）。该初始化分支在当前测试流程不可达，不是功能缺口。
    - metric: line
      build: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
      source: /home/piyan/XS/workspace/output/task-000021/workspace/FrontendBridge/Queue2_TLBundleD_7.sv
      line: 113
      status: justified
      reason: Queue2_TLBundle*.sv 的 110-117 行位于 `ifdef ENABLE_INITIAL_REG_` 的 initial 块内，仅在 time 0 且 reset 为高时执行寄存器随机初值复位；本构建
        time 0 时 reset 输入为 0，功能复位由已覆盖的 always @(posedge clock or posedge reset) 块承担（conftest.py 在构造后驱动 reset）。该初始化分支在当前测试流程不可达，不是功能缺口。
    - metric: line
      build: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
      source: /home/piyan/XS/workspace/output/task-000021/workspace/ut_project/dut/FrontendBridge/FrontendBridge_top.sv
      line: 209
      status: justified
      reason: ut_project/dut/FrontendBridge/FrontendBridge_top.sv 是测试平台 wrapper；209-210 为自动生成的 DPI-C finish 函数体，pytest/Toffee
        通过 dut.Finish() 结束仿真而不调用该函数，不属 DUT 功能 RTL，故不适用。
    - metric: line
      build: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
      source: /home/piyan/XS/workspace/output/task-000021/workspace/ut_project/dut/FrontendBridge/FrontendBridge_top.sv
      line: 210
      status: justified
      reason: ut_project/dut/FrontendBridge/FrontendBridge_top.sv 是测试平台 wrapper；209-210 为自动生成的 DPI-C finish 函数体，pytest/Toffee
        通过 dut.Finish() 结束仿真而不调用该函数，不属 DUT 功能 RTL，故不适用。
    - metric: toggle
      build: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
      source: /home/piyan/XS/workspace/output/task-000021/workspace/FrontendBridge/ICacheBuffer.sv
      line: 18
      group:
        scope: source-line
      status: justified
      reason: ICache A out_a opcode 固定 4'h4（ICacheBuffer.sv:65），bit3 恒 0；design/FrontendBridge.md 固定字段对照明确 opcode=4'h4。
    - metric: toggle
      build: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
      source: /home/piyan/XS/workspace/output/task-000021/workspace/FrontendBridge/ICacheBuffer.sv
      line: 24
      group:
        scope: source-line
      status: justified
      reason: ICache A out_a user_reqSource 固定 5'h1（ICacheBuffer.sv:71），bit2 恒 0；design/FrontendBridge.md 固定字段对照明确 user_reqSource=5'h1。
    - metric: toggle
      build: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
      source: /home/piyan/XS/workspace/output/task-000021/workspace/FrontendBridge/ICacheCtrlBuffer.sv
      line: 21
      group:
        scope: source-line
      status: justified
      reason: ICacheCtrl D 固定 sink=1'h0（ICacheCtrlBuffer.sv:118），out_d/in_d 的 sink 位恒 0；design/FrontendBridge.md 固定字段对照明确 sink=1'h0。
    - metric: toggle
      build: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
      source: /home/piyan/XS/workspace/output/task-000021/workspace/FrontendBridge/InstrUncacheBuffer.sv
      line: 17
      group:
        scope: source-line
      status: justified
      reason: InstrUncache A out_a param 固定 3'h0（InstrUncacheBuffer.sv:62），bit1 恒 0；design/FrontendBridge.md 固定字段对照明确 param=3'h0。
    - metric: toggle
      build: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
      source: /home/piyan/XS/workspace/output/task-000021/workspace/FrontendBridge/InstrUncacheBuffer.sv
      line: 22
      group:
        scope: source-line
      status: justified
      reason: InstrUncache D 无 in_d_ready，第二级 deq_ready 固定 1'h1（InstrUncacheBuffer.sv:149），两级队列永不满，out_d_ready=~full 恒 1；为结构常数，无
        ready 通路限制已作为 OBS 缺口披露。
    - metric: toggle
      build: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
      source: /home/piyan/XS/workspace/output/task-000021/workspace/FrontendBridge/Queue2_TLBundleA_11.sv
      line: 52
      group:
        scope: source-line
      status: justified
      reason: InstrUncache A 内部入队 param 由 InstrUncacheBuffer.sv:62 固定为 3'h0，bit2 恒 0；design/FrontendBridge.md 固定字段对照明确 param=3'h0。
    - metric: toggle
      build: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
      source: /home/piyan/XS/workspace/output/task-000021/workspace/FrontendBridge/Queue2_TLBundleA_11.sv
      line: 59
      group:
        scope: source-line
      status: justified
      reason: InstrUncache A 内部 data 由 InstrUncacheBuffer.sv:69 固定为 64'h0，选中的 data 位恒 0；design/FrontendBridge.md 固定字段对照明确 data=64'h0（顶层未导出）。
    - metric: toggle
      build: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
      source: /home/piyan/XS/workspace/output/task-000021/workspace/FrontendBridge/Queue2_TLBundleA_11.sv
      line: 71
      group:
        scope: source-line
      status: justified
      reason: InstrUncache A 内部 data 由 InstrUncacheBuffer.sv:69 固定为 64'h0，选中的 data 位恒 0；design/FrontendBridge.md 固定字段对照明确 data=64'h0（顶层未导出）。
    - metric: toggle
      build: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
      source: /home/piyan/XS/workspace/output/task-000021/workspace/FrontendBridge/Queue2_TLBundleA_7.sv
      line: 52
      group:
        scope: source-line
      status: justified
      reason: ICache A 内部入队 param 由 ICacheBuffer.sv:66 固定为 3'h0，bit1 恒 0；design/FrontendBridge.md 固定字段来源对照明确 param=3'h0。
    - metric: toggle
      build: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
      source: /home/piyan/XS/workspace/output/task-000021/workspace/FrontendBridge/Queue2_TLBundleA_7.sv
      line: 59
      group:
        scope: source-line
      status: justified
      reason: ICache A 内部 data 由 ICacheBuffer.sv:73 固定为 256'h0，选中的 data 位恒 0；design/FrontendBridge.md 固定字段对照明确 data=256'h0（顶层未导出）。
    - metric: toggle
      build: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
      source: /home/piyan/XS/workspace/output/task-000021/workspace/FrontendBridge/Queue2_TLBundleA_7.sv
      line: 71
      group:
        scope: source-line
      status: justified
      reason: ICache A 内部 data 由 ICacheBuffer.sv:73 固定为 256'h0，选中的 data 位恒 0；design/FrontendBridge.md 固定字段对照明确 data=256'h0（顶层未导出）。
    - metric: toggle
      build: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
      source: /home/piyan/XS/workspace/output/task-000021/workspace/FrontendBridge/Queue2_TLBundleD_10.sv
      line: 55
      group:
        scope: source-line
      status: justified
      reason: ICacheCtrl D 固定 sink=1'h0（ICacheCtrlBuffer.sv:118），入队/出队 sink 恒 0；design/FrontendBridge.md 固定字段对照明确 sink=1'h0。
    - metric: toggle
      build: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
      source: /home/piyan/XS/workspace/output/task-000021/workspace/FrontendBridge/Queue2_TLBundleD_10.sv
      line: 65
      group:
        scope: source-line
      status: justified
      reason: ICacheCtrl D 固定 sink=1'h0（ICacheCtrlBuffer.sv:118），入队/出队 sink 恒 0；design/FrontendBridge.md 固定字段对照明确 sink=1'h0。
    - metric: toggle
      build: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
      source: /home/piyan/XS/workspace/output/task-000021/workspace/FrontendBridge/Queue2_TLBundleD_12.sv
      line: 49
      group:
        scope: source-line
      status: justified
      reason: InstrUncache D 无 in_d_ready 端口，第二级 nodeIn_d_q_1.io_deq_ready 固定 1'h1（InstrUncacheBuffer.sv:149），两级 2 深 Queue2
        无下游反压时 full 恒 0，io_enq_ready=~full 恒 1，故 toggle 不翻转；为结构常数，容量/反压限制已作为 OBS 缺口披露。
    - metric: toggle
      build: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
      source: /home/piyan/XS/workspace/output/task-000021/workspace/FrontendBridge/Queue2_TLBundleD_7.sv
      line: 77
      group:
        scope: source-line
      status: justified
      reason: ICache D 无 in_d_ready 端口，第二级 nodeIn_d_q_1.io_deq_ready 固定 1'h1（ICacheBuffer.sv:153），两级 2 深 Queue2 无下游反压时 occupancy
        不超过 1、full 恒 0，故 full 不翻转；为结构常数，无 ready 通路容量/反压限制已作为 OBS 缺口披露。
    - metric: toggle
      build: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
      source: /home/piyan/XS/workspace/output/task-000021/workspace/FrontendBridge/ram_2x133.sv
      line: 64
      group:
        scope: source-line
      status: justified
      reason: ram_2x133 存储 InstrUncache A 的 133-bit bundle，选中的 R0_data/W0_data 位位于 data[64:1]（bit1..64）；InstrUncacheBuffer.sv:69
        将该 data 固定为 64'h0，故恒 0，design/FrontendBridge.md 固定字段对照明确 data=64'h0。
    - metric: toggle
      build: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
      source: /home/piyan/XS/workspace/output/task-000021/workspace/FrontendBridge/ram_2x133.sv
      line: 68
      group:
        scope: source-line
      status: justified
      reason: ram_2x133 存储 InstrUncache A 的 133-bit bundle，选中的 R0_data/W0_data 位位于 data[64:1]（bit1..64）；InstrUncacheBuffer.sv:69
        将该 data 固定为 64'h0，故恒 0，design/FrontendBridge.md 固定字段对照明确 data=64'h0。
    - metric: toggle
      build: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
      source: /home/piyan/XS/workspace/output/task-000021/workspace/FrontendBridge/ram_2x80.sv
      line: 68
      group:
        scope: source-line
      status: justified
      reason: ram_2x80 存储 ICacheCtrl D 的 80-bit bundle，W0_data[66] 对应固定 sink 位；ICacheCtrlBuffer.sv:118 固定 sink=1'h0，故恒 0，design/FrontendBridge.md
        固定字段对照明确 sink=1'h0。
    - metric: toggle
      build: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
      source: /home/piyan/XS/workspace/output/task-000021/workspace/ut_project/dut/FrontendBridge/FrontendBridge.sv
      line: 17
      group:
        scope: source-line
      status: justified
      reason: 顶层 auto_instr_uncache_out_a_bits_param[1] 来自 InstrUncache A 固定 param=3'h0（InstrUncacheBuffer.sv:62），恒 0；design/FrontendBridge.md
        固定字段对照明确 param=3'h0。
    - metric: toggle
      build: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
      source: /home/piyan/XS/workspace/output/task-000021/workspace/ut_project/dut/FrontendBridge/FrontendBridge.sv
      line: 22
      group:
        scope: source-line
      status: justified
      reason: 顶层 auto_instr_uncache_out_d_ready 来自 InstrUncache D 第一级 enq_ready=~full；无 in_d_ready 时第二级 deq_ready 固定 1'h1（InstrUncacheBuffer.sv:149），两级队列永不满，ready
        恒 1；为结构常数，无 ready 通路限制已作为 OBS 缺口披露。
    - metric: toggle
      build: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
      source: /home/piyan/XS/workspace/output/task-000021/workspace/ut_project/dut/FrontendBridge/FrontendBridge.sv
      line: 48
      group:
        scope: source-line
      status: justified
      reason: 顶层 auto_icachectrl_in_d_bits_sink 来自 ICacheCtrl D 固定 sink=1'h0（ICacheCtrlBuffer.sv:118），恒 0；design/FrontendBridge.md
        固定字段对照明确 sink=1'h0。
    - metric: toggle
      build: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
      source: /home/piyan/XS/workspace/output/task-000021/workspace/ut_project/dut/FrontendBridge/FrontendBridge.sv
      line: 79
      group:
        scope: source-line
      status: justified
      reason: 顶层 auto_icache_out_a_bits_opcode[3] 来自 ICache A 固定 opcode=4'h4（ICacheBuffer.sv:65），bit3 恒 0；design/FrontendBridge.md
        固定字段对照明确 opcode=4'h4。
    - metric: toggle
      build: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
      source: /home/piyan/XS/workspace/output/task-000021/workspace/ut_project/dut/FrontendBridge/FrontendBridge.sv
      line: 85
      group:
        scope: source-line
      status: justified
      reason: 顶层 auto_icache_out_a_bits_user_reqSource[2] 来自 ICache A 固定 user_reqSource=5'h1（ICacheBuffer.sv:71），bit2 恒 0；design/FrontendBridge.md
        固定字段对照明确 user_reqSource=5'h1。
    - metric: toggle
      build: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
      source: /home/piyan/XS/workspace/output/task-000021/workspace/ut_project/dut/FrontendBridge/FrontendBridge_top.sv
      line: 18
      group:
        scope: source-line
      status: justified
      reason: 顶层 auto_instr_uncache_out_a_bits_param[1] 来自 InstrUncache A 固定 param=3'h0（InstrUncacheBuffer.sv:62），恒 0；design/FrontendBridge.md
        固定字段对照明确 param=3'h0。
    - metric: toggle
      build: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
      source: /home/piyan/XS/workspace/output/task-000021/workspace/ut_project/dut/FrontendBridge/FrontendBridge_top.sv
      line: 23
      group:
        scope: source-line
      status: justified
      reason: 顶层 auto_instr_uncache_out_d_ready 来自 InstrUncache D 第一级 enq_ready=~full；无 in_d_ready 时第二级 deq_ready 固定 1'h1（InstrUncacheBuffer.sv:149），两级队列永不满，ready
        恒 1；为结构常数，无 ready 通路限制已作为 OBS 缺口披露。
    - metric: toggle
      build: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
      source: /home/piyan/XS/workspace/output/task-000021/workspace/ut_project/dut/FrontendBridge/FrontendBridge_top.sv
      line: 49
      group:
        scope: source-line
      status: justified
      reason: 顶层 auto_icachectrl_in_d_bits_sink 来自 ICacheCtrl D 固定 sink=1'h0（ICacheCtrlBuffer.sv:118），恒 0；design/FrontendBridge.md
        固定字段对照明确 sink=1'h0。
    - metric: toggle
      build: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
      source: /home/piyan/XS/workspace/output/task-000021/workspace/ut_project/dut/FrontendBridge/FrontendBridge_top.sv
      line: 80
      group:
        scope: source-line
      status: justified
      reason: 顶层 auto_icache_out_a_bits_opcode[3] 来自 ICache A 固定 opcode=4'h4（ICacheBuffer.sv:65），bit3 恒 0；design/FrontendBridge.md
        固定字段对照明确 opcode=4'h4。
    - metric: toggle
      build: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
      source: /home/piyan/XS/workspace/output/task-000021/workspace/ut_project/dut/FrontendBridge/FrontendBridge_top.sv
      line: 86
      group:
        scope: source-line
      status: justified
      reason: 顶层 auto_icache_out_a_bits_user_reqSource[2] 来自 ICache A 固定 user_reqSource=5'h1（ICacheBuffer.sv:71），bit2 恒 0；design/FrontendBridge.md
        固定字段对照明确 user_reqSource=5'h1。
```
```

## 复核结论

- 当前有效全量为 results/20261225T145746Z-c9902b4a（37/37 PASS，含 3 个随机节点，requested seed 441401，构建 b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90）；功能覆盖报告 covered=true、coverage=100%，a_transport/d_transport/fixed_fields/independence/capacity 五组均 goal_met=true（samples 333/238/116/370/288，has_illegal=false，collection_complete=true）。
- UTProject audit groups/checkpoints/refine 及 static/static_validation/line_map/review/comprehensive/final 均 ok；document_mode=derive 且无输入文档，line_map 无逐行映射对象（不适用）；原生覆盖 line/branch/toggle 零点审阅绑定当前 run 且全部 justified（effective_coverage 均 100%，threshold 99/99/90，eligible 111/66/7474，justified 20/6/79）；3 个 @pytest.mark.random 节点 declared_native_seed=441401 与 requested_seed 一致。
- 断言与完成义务由 env/checker.py、transactions.py 与各场景用例共同承担；自检负对照覆盖错误字段、错误顺序、重复响应、零接受、背压稳定与无 ready 逐拍等。
- 与自动汇总对账：UTProject summary 为 status=INCOMPLETE（tests PASS 37，problems/missing_scenarios/unclassified_failures 均空，unconfirmed_requirements=FBR-INT-01..10，scope_exclusions 含 S-RESET-EMPTY/S-RESET-INFLIGHT/S-OOD-*/static:*）；该 INCOMPLETE 与本复核持续披露的 open/gap/out-of-domain 残余一致，无冲突。用例全 PASS 不等于硬件全部验收。
- 仍未验证项：复位合同 open（FBR-INT-04 / S-RESET-EMPTY、S-RESET-INFLIGHT）、未导出字段 OBS 缺口、无 ready 通路外部反压与容量满边界、TL 协议合法域及上层集成出域；静态候选 3 unconfirmed / 1 ruled-out / 2 out-of-domain，无 rtl 根因结论。
