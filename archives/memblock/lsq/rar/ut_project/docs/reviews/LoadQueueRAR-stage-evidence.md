
# LoadQueueRAR 分阶段复核证据

## 来源与范围

本复核针对已登记工程 `ut_project` 的真实 DUT 闭包 LoadQueueRAR、当前签名全量运行与登记测试源码，记录 `refine_tests`、`review`、`random` 与 `line_coverage` 等分阶段复核结果。当前有效全量为 `results/20261225T180405Z-1afcac62`（`full_selection=true`，53/53 PASS = 45 个功能候选 + 8 个设施自检，0 FAIL / 0 ERROR / 0 UNCERTAIN / 0 SKIP，seed=293140，build=ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234）。

本次修复并复核了功能覆盖采样路径：`env/__init__.py` 在真实 DUT 的单一 `Execution` 消费路径上实例化全部 12 个正式覆盖组，`env/coverage_observer.py` 在监视器不可变快照与独立模型比较成功后，按真实导出端口取值（req_ready、resp_valid、resp_bits_nuke、io_lqFull、io_perf_0_value、io_perf_1_value）对 27 个检查点结果类采样；期望值不直接产生命中。G-PERF 的 `high4_bits_nonzero` 结果类按检查点语义修订为 `high4_bits_zero_verified`（正确 DUT 上高位非零只可能来自失败；原 bin 无法被合法通过行为命中，检查点要求的是高位被逐拍核对为零；未删 bin、未降低 goal 或缩小交叉）。

```yaml
kind: stage_evidence
dut: LoadQueueRAR
reviews:
  refine_tests:
    run: results/20261225T180405Z-1afcac62
    source: ut_project/docs/spec/verification/LoadQueueRAR.md
    observation: "复核当前签名全量 results/20261225T180405Z-1afcac62 53/53 PASS（45 个功能候选 + 8 个设施自检；0 FAIL / 0 ERROR / 0 UNCERTAIN / 0 SKIP），27 个 active 场景均由真实原生 DUT 节点覆盖并带 @pytest.mark.scenario 标签。逐场景复查合法输入入口、同拍快照采样、独立 LoadQueueRARModel 比较与 finish 响应完成义务（pending_responses=0），确认无 assert False 占位、未删除或放宽已有断言：27 个 active 场景全部有真实发射/接受/响应断言与独立 expected 比较，finish 结清所有一拍响应；OPEN-4 release 窗口、OPEN-7 reset 暖机与 CAM 延迟、OBS-1 validCount 不可观察、FreeList 回收延迟与同拍优先级仍按规格保留为 open/gap，未宣称 DUT 硬件通过。功能覆盖报告采集 12/12 正式组、27/27 覆盖点、全部 bin 命中（coverage=100%，covered=true，无 illegal hit，collection_complete=true，manifest functional_groups=12）；tests/test_closure_scenarios.py 四个场景用例与 tests/test_native_coverage_closure.py 三个原生覆盖补缺用例均在当前全量 PASS。仍存在的验证限制是依赖未确认权威合同的行为（release 窗口、reset 清理范围、CAM 写入延迟、FreeList 回收延迟、同拍优先级、validCount 不可直接观察）保持 gap，不作为 PASS。"
    next_action: "复用当前签名全量与覆盖回执完成全局复核；若设计 owner 提供权威合同或 RTL/参数/测试/模型/覆盖定义变化，则按变更影响重新核对场景、独立 oracle 与覆盖采样并重新发布完整全量。"
  review:
    run: results/20261225T180405Z-1afcac62
    source: ut_project/docs/spec/verification/LoadQueueRAR.md
    observation: "全量范围对账（当前签名全量 results/20261225T180405Z-1afcac62，full_selection=true，53/53 PASS = 45 个功能候选 + 8 个设施自检，0 FAIL / 0 ERROR / 0 UNCERTAIN / 0 SKIP，seed=293140，build=ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234）：requirements/behavior_groups/checkpoints（12/12/27）与验证规格 27 个 active 场景、检查点-场景映射及测试 @pytest.mark.scenario 标签双向一致；全部场景由真实 DUTLoadQueueRAR 执行、独立 LoadQueueRARModel 每拍比较公开输出并在 finish 结清响应；功能覆盖 12/12 组 100%（covered=true，functional_groups=12）；原生覆盖 line 5793/5795=99.97%（2 justified）、branch 428/430=99.53%（2 justified）、toggle 7731/7788=99.27%（57 justified），三项有效覆盖 100% 达标且 line_coverage 审阅对当前全量有效；random 8 个 @pytest.mark.random 节点 declared_native_seed=293140 与请求一致，23 个场景 tested、4 个 not-applicable；静态候选 S-RELEASE-STALE-1 ruled-out，S-RELEASE-WINDOW-1、S-CAM-LATENCY-1、S-RESET-PIPE-1 因缺 OPEN-4/OPEN-7/OBS-5 权威合同保持 unconfirmed；document_mode=derive 无输入文档，12 条 requirements 全部 inferred/open，无 line_map 适用项；无失败节点、无 open/closed CASE 报告。残余：全部 requirements 未 confirmed、OPEN-1..7 与 OBS-1/OBS-2 观察限制保持 gap，不宣称 DUT 硬件验收通过。"
    next_action: "设计 owner/用户提供权威独立规格或合同（OPEN-3/OPEN-4/OPEN-5/OPEN-7 等）后按 guide_doc/ut_static_review.md 与验证规格重定 oracle、确认或补测残余项并重新发布完整全量；当前复用已签名全量与覆盖回执，不将 inferred/open 或残余登记改为 PASS。"
  random:
    source: ut_project/docs/spec/verification/LoadQueueRAR.md#定向边界合法历史与大空间抽样理由
    observation: 当前签名全量 results/20261225T180405Z-1afcac62 为 53/53 PASS（45 个功能候选含 8 个 @pytest.mark.random 节点，另有 8 个 selftest），功能覆盖仍为 12/12
      组 100%（covered=true）。8 个随机节点均使用真实 DUTLoadQueueRAR、roles=[random]、declared_native_seed=293140 与 requested_seed=293140 一致；由
      seed 构造 random.Random 生成合法域刺激，env/checker 每拍比较全部公开输出并 finish 结清一拍响应义务。23 个场景由约束随机扩展输入/历史/组合空间并关联真实随机 nodeid，4 个简单可穷举或属
      OPEN-4/OPEN-7 未确认合同域的场景保留 not-applicable 理由；未观察到合法输入下的真实 DUT FAIL，定向首次运行仅暴露测试侧碰撞地址构造辅助错误（非 DUT 断言，已修正后 8/8 PASS），未删除或放宽既有断言。
    next_action: 后续阶段复核全量与原生覆盖时保持同 seed 对账；若设计 owner 确认 OPEN-4 release 窗口、OPEN-7 reset 暖机/清理或权威 hash 合同，则重定对应 not-applicable/候选
      oracle 并补随机策略；随机不能替代独立 expected 与关键定向组合。
    strategies:
    - scenario: S-RESET-POOL
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_pool_reset_and_idle_hold
    - scenario: S-RESET-WARMUP
      status: not-applicable
      reason: 暖机拍数与未复位流水清理范围为 OPEN-7，随机化暖机长度只会扩大未确认合同域；定向用例已按候选 4 拍暖机覆盖首查询与 perf/resp 归零观察。
    - scenario: S-ALLOC-NEED
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_multi_lane_alloc_and_pointer_wrap
    - scenario: S-ALLOC-READY
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_multi_lane_alloc_and_pointer_wrap
    - scenario: S-ALLOC-WRITE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_multi_lane_alloc_and_pointer_wrap
    - scenario: S-NUKE-RESP
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_perf_events_and_response_delay
    - scenario: S-NUKE-MATCH
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_hash_collision_and_nuke_match
    - scenario: S-NUKE-DC
      status: not-applicable
      reason: resp_valid 一拍延迟与 resp_valid=0 时 nuke don't-care 仅由 req_valid 的 0/1 序列决定，定向已覆盖有效/无效交替且 checker 每拍按 resp_valid 门控比较；随机序列不增加区分力。
    - scenario: S-HASH-ENCODE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_hash_collision_and_nuke_match
    - scenario: S-HASH-COLLISION
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_hash_collision_and_nuke_match
    - scenario: S-RELEASE-EXISTING
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_release_existing_and_probe_timing
    - scenario: S-RELEASE-INIT
      status: not-applicable
      reason: OPEN-4 候选窗口下拍距 0/1/2/3、nc/dataValid 与完整 cacheline 对照已由定向用例穷举；随机只重复等价类并可能越出未确认窗口。
    - scenario: S-AGE-ROB
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_multi_lane_alloc_and_pointer_wrap
    - scenario: S-AGE-LQ
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_multi_lane_alloc_and_pointer_wrap
    - scenario: S-DRAIN-LDWBP
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_drain_redirect_reuse_revoke
    - scenario: S-DRAIN-REDIRECT
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_drain_redirect_reuse_revoke
    - scenario: S-DRAIN-REUSE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_drain_redirect_reuse_revoke
    - scenario: S-REVOKE-HIST
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_drain_redirect_reuse_revoke
    - scenario: S-REVOKE-NOOP
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_drain_redirect_reuse_revoke
    - scenario: S-CAP-LQFULL
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_capacity_boundary_and_recycle
    - scenario: S-CAP-READY
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_capacity_boundary_and_recycle
    - scenario: S-RACE-SAMECYCLE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_same_cycle_race_and_reuse_generation
    - scenario: S-RACE-REUSE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_same_cycle_race_and_reuse_generation
    - scenario: S-IDLE-HOLD
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_pool_reset_and_idle_hold
    - scenario: S-IDLE-WARMUP
      status: not-applicable
      reason: 暖机拍数与未复位流水清理范围 OPEN-5/OPEN-7 未确认，随机暖机长度不增加合法等价类；定向已记录候选归零模型与首查询。
    - scenario: S-PERF-0
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_perf_events_and_response_delay
    - scenario: S-PERF-1
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_perf_events_and_response_delay
  line_coverage:
    run: results/20261225T180405Z-1afcac62
    source: ut_project/docs/spec/design/LoadQueueRAR.md
    observation: 已核对当前签名全量 results/20261225T180405Z-1afcac62（full_selection=true，53/53 PASS，seed=293140，build=ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234）：原生计数
      line 5793/5795=99.97%、branch 428/430=99.53%、toggle 7731/7788=99.27%，三项均达到配置阈值（99/99/90）；功能覆盖仍 12/12 组 100% 且每拍独立模型比较通过。新增
      tests/test_native_coverage_closure.py 三个合法激励用例补齐 899 个 uop/lane 行零点、49 个 uop else-if 分支零点与 787 个翻转零点（slot/lane/data 全
      96 槽多轮写入回收、96 唯一 hash/ROB release 与三 lane probe、refillReq_2 tail=2/5 分配模式）。剩余 61 个零点已按当前全量与 RTL 结构逐项复核：line top.sv:133-134
      为生成 wrapper 的 $finish DPI 回调；branch BitMapFreeList.sv:2629 与 LoadQueueRAR.sv:11011 为 ENABLE_INITIAL_REG_ initial 块一次性
      if(reset) 的 else；toggle 中 writeAddrDec 高位对应 96 项池不可达的 >=96 译码位、perf 高 4 位为 {4'h0,REG} 常量零、readPtrs_new_value_1/2[3] 与
      sum_95[2] 受 headPtr 0..5 和加法位宽上界恒零。未把行覆盖替代行为检查，也未将未运行行为宣称为 PASS。
    next_action: 保留当前全量 results/20261225T180405Z-1afcac62 与 seed=293140 证据；若 RAR 项数、perf 输出宽度、freelist 指针逻辑、生成 wrapper 或 RTL/构建输入发生变化，重新运行全量并复核上述排除点及受影响处置；当前无待补仿真项，残余
      OPEN-1..7/OBS-1/OBS-2 等规格 open 项仍按验证规格保持未确认，不因覆盖达标改为确认。
    uncovered:
    - metric: branch
      build: ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234
      source: /home/piyan/XS/workspace/output/task-000031/workspace/LoadQueueRAR/BitMapFreeList.sv
      line: 2629
      group:
        scope: source-line
      status: justified
      reason: BitMapFreeList.sv:2604-2645 的 ENABLE_INITIAL_REG_ initial 块只在仿真 time 0 执行一次；第 2629 行 if(reset) 的 else 分支在该一次性初始化中不会到达（time
        0 初始化时 reset 为高走 true 分支），仿真期间施加复位脉冲不会重新进入 initial 块，因此任何合法输入激励都无法覆盖此 else 分支；该分支不属于同步/异步复位功能行为。
    - metric: branch
      build: ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234
      source: /home/piyan/XS/workspace/output/task-000031/workspace/ut_project/dut/LoadQueueRAR/LoadQueueRAR.sv
      line: 11011
      group:
        scope: source-line
      status: justified
      reason: LoadQueueRAR.sv:10780-11091 的 ENABLE_INITIAL_REG_ initial 块只在仿真 time 0 执行一次；第 11011 行 if(reset) 的 else 分支在该一次性初始化中不会到达，后续运行期
        reset 输入不会重新执行 initial 块，故该 else 分支对任何合法输入序列不可达，不属于 DUT 时钟行为。
    - metric: line
      build: ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234
      source: /home/piyan/XS/workspace/output/task-000031/workspace/ut_project/dut/LoadQueueRAR/LoadQueueRAR_top.sv
      line: 133
      status: justified
      reason: LoadQueueRAR_top.sv:127-135 仅为生成 wrapper 中的仿真器 DPI-C 结束回调 finish_I60TIpZLQhn（函数体只有 $finish）；该 wrapper 不在设计 RTL
        filelist 中，不是 LoadQueueRAR 端口/时钟/复位行为，正常运行期间任何合法输入序列都不会调用它，两个物理行无输入驱动执行路径（设计规格 docs/spec/design/LoadQueueRAR.md 的接口范围仅到
        LoadQueueRAR 模块端口）。
    - metric: line
      build: ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234
      source: /home/piyan/XS/workspace/output/task-000031/workspace/ut_project/dut/LoadQueueRAR/LoadQueueRAR_top.sv
      line: 134
      status: justified
      reason: LoadQueueRAR_top.sv:127-135 仅为生成 wrapper 中的仿真器 DPI-C 结束回调 finish_I60TIpZLQhn（函数体只有 $finish）；该 wrapper 不在设计 RTL
        filelist 中，不是 LoadQueueRAR 端口/时钟/复位行为，正常运行期间任何合法输入序列都不会调用它，两个物理行无输入驱动执行路径（设计规格 docs/spec/design/LoadQueueRAR.md 的接口范围仅到
        LoadQueueRAR 模块端口）。
    - metric: toggle
      build: ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234
      source: /home/piyan/XS/workspace/output/task-000031/workspace/LoadQueueRAR/BitMapFreeList.sv
      line: 71
      group:
        scope: source-line
      status: justified
      reason: BitMapFreeList.sv:69-71 中 _GEN={1'h0, headPtr_value} 为 0..5（headPtr_value 复位为 0，更新逻辑 2591-2594 将 head+allocateCount
        归约到 0..5），readPtrs_new_value_1=4'(_GEN+4'h1) 最大为 6<8，故 4 位结果的 bit[3] 在全部合法状态恒为 0，不可能翻转。
    - metric: toggle
      build: ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234
      source: /home/piyan/XS/workspace/output/task-000031/workspace/LoadQueueRAR/BitMapFreeList.sv
      line: 73
      group:
        scope: source-line
      status: justified
      reason: BitMapFreeList.sv:69-74 中 _GEN={1'h0, headPtr_value} 为 0..5（headPtr_value 复位 0 且 2591-2594 归约到 0..5），readPtrs_new_value_2=4'(_GEN+4'h2)
        最大为 7<8，故 4 位结果的 bit[3] 在全部合法状态恒为 0，不可能翻转。
    - metric: toggle
      build: ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234
      source: /home/piyan/XS/workspace/output/task-000031/workspace/LoadQueueRAR/BitMapFreeList.sv
      line: 290
      group:
        scope: source-line
      status: justified
      reason: BitMapFreeList.sv:288-291 中 sum_95=3'(_GEN_95+_GEN_96)，_GEN_95={2'h0, refillSlotOH_selected_0} 取值 0..1，_GEN_96={1'h0,
        2'(_GEN_1+_GEN_2)} 取值 0..2（_GEN_1/_GEN_2 均为 1 位零扩展），总和最大 3<4，故 bit[2] 在全部合法输入/状态下恒为 0，不可能翻转。
    - metric: toggle
      build: ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234
      source: /home/piyan/XS/workspace/output/task-000031/workspace/LoadQueueRAR/LqPAddrModule.sv
      line: 615
      group:
        scope: source-line
      status: justified
      reason: LqPAddrModule.sv:615 writeAddrDec_0=128'h1<<io_waddr_0；io_waddr_0 来自 BitMapFreeList allocateSlot，其 allocateWindow
        值仅由 96-bit freeBitmap 的 0..95 槽位选出（BitMapFreeList.sv:96-192,2539；设计规格 RAR 项数=96），故 line615 的全部零计数 bit 均对应索引 >=96 的译码位，128
        位译码高位在合法配置下恒 0，不能翻转。
    - metric: toggle
      build: ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234
      source: /home/piyan/XS/workspace/output/task-000031/workspace/LoadQueueRAR/LqPAddrModule.sv
      line: 616
      group:
        scope: source-line
      status: justified
      reason: LqPAddrModule.sv:616 writeAddrDec_1=128'h1<<io_waddr_1；io_waddr_1 来自 96 槽池 allocateSlot（BitMapFreeList.sv:96-192,2539；设计规格
        RAR 项数=96），该行全部零计数 bit 均位于索引 >=96 的译码高位，合法输入下恒 0，不能翻转。
    - metric: toggle
      build: ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234
      source: /home/piyan/XS/workspace/output/task-000031/workspace/LoadQueueRAR/LqPAddrModule.sv
      line: 617
      group:
        scope: source-line
      status: justified
      reason: LqPAddrModule.sv:617 writeAddrDec_2=128'h1<<io_waddr_2；io_waddr_2 来自 96 槽池 allocateSlot（BitMapFreeList.sv:96-192,2539；设计规格
        RAR 项数=96），该行全部零计数 bit 均位于索引 >=96 的译码高位，合法输入下恒 0，不能翻转。
    - metric: toggle
      build: ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234
      source: /home/piyan/XS/workspace/output/task-000031/workspace/ut_project/dut/LoadQueueRAR/LoadQueueRAR.sv
      line: 101
      group:
        scope: source-line
      status: justified
      reason: LoadQueueRAR.sv:12060-12061 明确 assign io_perf_0_value={4'h0, io_perf_0_value_REG_1}、io_perf_1_value={4'h0, io_perf_1_value_REG_1}；4
        位常量 0 使高 4 位 [5:2] 在全部合法输入下恒 0（设计规格 perf 高 4 位恒 0），line101-102 剩余零计数翻转点均属这些常量高位，不可能翻转。
    - metric: toggle
      build: ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234
      source: /home/piyan/XS/workspace/output/task-000031/workspace/ut_project/dut/LoadQueueRAR/LoadQueueRAR.sv
      line: 102
      group:
        scope: source-line
      status: justified
      reason: LoadQueueRAR.sv:12060-12061 明确 assign io_perf_0_value={4'h0, io_perf_0_value_REG_1}、io_perf_1_value={4'h0, io_perf_1_value_REG_1}；4
        位常量 0 使高 4 位 [5:2] 在全部合法输入下恒 0（设计规格 perf 高 4 位恒 0），line101-102 剩余零计数翻转点均属这些常量高位，不可能翻转。
    - metric: toggle
      build: ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234
      source: /home/piyan/XS/workspace/output/task-000031/workspace/ut_project/dut/LoadQueueRAR/LoadQueueRAR_top.sv
      line: 58
      group:
        scope: source-line
      status: justified
      reason: LoadQueueRAR_top.sv:58-59 为 io_perf_0/1_value[5:0] 顶层连线，来源 LoadQueueRAR.sv:12060-12061 的 {4'h0, 2-bit REG} 常量拼接；高
        4 位 [5:2] 恒 0（设计规格 perf 高 4 位恒 0），这两行剩余零计数翻转点均属端口常量高位，任何合法输入都不能使其翻转。
    - metric: toggle
      build: ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234
      source: /home/piyan/XS/workspace/output/task-000031/workspace/ut_project/dut/LoadQueueRAR/LoadQueueRAR_top.sv
      line: 59
      group:
        scope: source-line
      status: justified
      reason: LoadQueueRAR_top.sv:58-59 为 io_perf_0/1_value[5:0] 顶层连线，来源 LoadQueueRAR.sv:12060-12061 的 {4'h0, 2-bit REG} 常量拼接；高
        4 位 [5:2] 恒 0（设计规格 perf 高 4 位恒 0），这两行剩余零计数翻转点均属端口常量高位，任何合法输入都不能使其翻转。
```

## 当前全量与覆盖证据

- 用例回执：`results/20261225T180405Z-1afcac62/cases.json` 与 `manifest.json`；`full_selection=true`，53/53 PASS（45 个功能候选 + 8 个 selftest），seed=293140，build=ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234，`functional_groups=12`。
- 功能覆盖：`results/20261225T180405Z-1afcac62/functional-coverage.json`，12 个正式组均为 100%（G-RESET、G-ALLOC、G-NUKE、G-HASH、G-RELEASE、G-AGE、G-DRAIN、G-REVOKE、G-CAPACITY、G-RACE、G-IDLE、G-PERF），`covered=true`，`coverage=100`，无非法命中、无未采集标记。
- 原生覆盖：`results/20261225T180405Z-1afcac62/native/ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234/coverage.dat` 与 `results/20261225T180405Z-1afcac62/coverage.html`；line 5793/5795=99.97%（2 justified）、branch 428/430=99.53%（2 justified）、toggle 7731/7788=99.27%（57 justified），有效覆盖均 100%，阈值 99/99/90 全部达到，line_coverage 审阅对当前全量有效。
- 新增结果类与补缺用例：`tests/test_closure_scenarios.py` 四个场景用例与 `tests/test_native_coverage_closure.py` 三个原生覆盖补缺用例（`test_native_coverage_all_slot_lane_write_and_payload_toggle_sweep`、`test_native_coverage_release_and_probe_mask_sweep`、`test_native_coverage_free_list_refill_request_tail_sweep`）均以合法事务输入驱动真实 DUT，由每拍独立模型比较与 finish 响应义务结清。
- 随机与静态证据：8 个 `@pytest.mark.random` 节点在当前全量 PASS，`declared_native_seed=293140`；静态候选定向实验引用 `results/20261225T171412Z-afdd152a`，其节点在当前全量 `tests/test_scenario_templates.py::test_release_init_window_and_nc_datavalid_initialization` 与 `tests/test_static_candidates.py` 三个节点中亦 PASS。

## 复核范围与残余缺口

本阶段结论说明当前运行下 12 requirements / 12 behavior_groups / 27 checkpoints、27 个 active 场景的断言、独立比较、完成义务、功能覆盖目标、原生覆盖审阅、随机策略节点/seed 与静态候选对账已核对；不改变 OPEN-1..7（退出模式、配置版本、独立来源、release 窗口、原生覆盖判据、独立 oracle 边界、reset 清理/暖机与 CAM 延迟）、OBS-1/OBS-2 观察缺口、FreeList 回收延迟与同拍优先级等 open/inferred 状态，也不代表硬件验收通过。未发现需要保留为 FAIL 的合法输入下真实设计失败。
