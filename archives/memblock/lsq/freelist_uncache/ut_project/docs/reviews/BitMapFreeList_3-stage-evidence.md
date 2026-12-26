
# BitMapFreeList_3 stage_evidence

```yaml
kind: stage_evidence
dut: "BitMapFreeList_3"
reviews:
  refine_tests:
    run: results/20261225T164409Z-d965fcdf
    source: ut_project/docs/spec/verification/BitMapFreeList_3.md#场景与完成义务
    observation: 当前签名全量 results/20261225T164409Z-d965fcdf（full_selection=true, seed=650503）全部 51 用例 PASS、0 FAIL/ERROR/uncertain。13
      个 active 场景均由真实 DUT 事务执行并由独立窗口/所有权/延迟回收账本逐拍比较有效 canAllocate 前缀与有效 offer（rank=0 不比较），用 conservation/finish(require_released_returned=True
      等) 结清义务；新增 12 个 @pytest.mark.random 节点（test_random_scenarios.py）逐场景补充合法随机历史/状态组合，由 requested_seed fixture 使请求 seed=650503
      同时驱动随机序列与原生 DUT 构造（declared_native_seed=650503）。正式功能覆盖仍保持 10/10 组 100% 且无非法命中（同轮 functional-coverage.json coverage=100.0,
      covered=true）；order_reclaim_observation 保持 capture=False 辅助组。未验证/开放项保持不伪造成 PASS：S-RESET-ACTIVE（活动/积压复位取消与最小拍数）、S-ORDER-RECLAIM（FL-ORDER
      回收顺序冲突）、复位后 warm-up/预分配口径、OBS-MISSING 无 validCount/empty/allocateReq 端口、OBS-ASSERT 未保留 XSError 断言；全部要求仍为 inferred/open 无
      confirmed 独立来源。
    next_action: 保留开放残余给设计负责人确认权威基线、复位与回收顺序合同；后续若修改规格、fixture 或测试语义，重跑受影响节点并发布新的当前全量，再进入原生覆盖复盘阶段。
  random:
    run: results/20261225T164409Z-d965fcdf
    source: ut_project/docs/spec/verification/BitMapFreeList_3.md#场景与完成义务
    observation: 当前签名全量 results/20261225T164409Z-d965fcdf（full_selection=true, seed=650503）全部 51 用例 PASS（39 原有 + 12 新增随机节点）。12
      个 @pytest.mark.random 真实 DUT 用例均带对应场景标记，junit/cases 声明 declared_native_seed=650503 并与请求 seed 一致；随机序列由 conftest.requested_seed
      fixture 与 native_dut 共用 _requested_seed(request) 派生 random.Random，原生 argv 同时携带 +verilator+seed+650503。逐场景适用性：S-RESET-INIT
      为固定初态答案、无变化输入域（旧所有权复位为定向核对，随机活动复位属于 deferred 的 S-RESET-ACTIVE）；S-RESET-ACTIVE 与 S-ORDER-RECLAIM 保持 deferred/open 合同缺口，不编造
      expected；其余 12 个 active 场景均以约束随机补充合法历史/状态组合，由既有 checker/账本逐拍比较并按 finish(require_released_returned=True) 结清义务。
    next_action: 保持随机节点与 650503 seed 绑定；后续若规格或验证语义变化，重跑受影响随机与全量节点并复核 strategies；FL-ORDER、活动复位与 warm-up 残余继续留给设计负责人确认。
    strategies:
    - scenario: S-RESET-INIT
      status: not-applicable
      reason: 复位初态固定答案 canAllocate=111/offers 0,1,2，无可随机变化的输入域；旧所有权清理由定向 test_reset_init_clears_old_ownership 核对；随机化活动/积压复位会触及
        deferred 的 S-RESET-ACTIVE 合同缺口。
    - scenario: S-RESET-ACTIVE
      status: not-applicable
      reason: deferred/gap：FL-RESET 活动/积压复位取消合同、最小持续拍数（候选≥3拍）与释放后 warm-up 未获权威确认，无独立 expected，不能以随机激励冒充验证。
    - scenario: S-ALLOC-SINGLE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_alloc_single_history
      seed: 650503
      run: results/20261225T164409Z-d965fcdf
      reason: 随机单槽分配/单槽释放/idle 历史 50 拍，验证不同窗口头与持有集合下的单槽边界；当前全量 PASS。
    - scenario: S-ALLOC-BATCH
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_alloc_batch_history
      seed: 650503
      run: results/20261225T164409Z-d965fcdf
      reason: 随机 k=2/3 批次分配与释放历史，覆盖不同余量与窗口前态；当前全量 PASS。
    - scenario: S-IDLE-HOLD
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_idle_hold_prestates
      seed: 650503
      run: results/20261225T164409Z-d965fcdf
      reason: 随机保持拍数覆盖满窗口、部分无补入、全 16 槽耗尽三前态；当前全量 PASS。
    - scenario: S-CAP-DRAIN
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_cap_drain_prefix_boundaries
      seed: 650503
      run: results/20261225T164409Z-d965fcdf
      reason: 随机分块耗尽加单位拍边界核对余量 3/1/0 与全 16 槽唯一性；当前全量 PASS。
    - scenario: S-CAP-RECOVER
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_cap_recover_after_exhausted
      seed: 650503
      run: results/20261225T164409Z-d965fcdf
      reason: 耗尽后随机 1..3 槽单拍释放与再分配 6 轮，核对恢复前缀与回收各一次；当前全量 PASS。
    - scenario: S-RETURN-ONE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_return_one_visibility
      seed: 650503
      run: results/20261225T164409Z-d965fcdf
      reason: 随机持有/窗口状态下的单槽释放可见性与结清，覆盖窗口满等待与下一拍可见；当前全量 PASS。
    - scenario: S-CONGEST-MULTI
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_congest_multi_backlog
      seed: 650503
      run: results/20261225T164409Z-d965fcdf
      reason: 随机 4..8 槽释放制造容量/单拍上限积压，仅做集合守恒与返回次数核对（不做顺序断言）；当前全量 PASS。
    - scenario: S-OVERLAP-ALLOC-FREE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_overlap_alloc_and_release
      seed: 650503
      run: results/20261225T164409Z-d965fcdf
      reason: 随机同拍分配 k=1..3 与 1..4 槽释放重叠，核对无交集、容量按拍初 windowCount 与持有守恒；当前全量 PASS。
    - scenario: S-OVERLAP-RESERVED-GUARD
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_overlap_reserved_guard
      seed: 650503
      run: results/20261225T164409Z-d965fcdf
      reason: 随机重叠拍核对保留槽位 bitmap=1、分配槽位不在同拍/次拍被重补且所有权不重复；当前全量 PASS。
    - scenario: S-WRAP-WINDOW
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_wrap_window_cycles
      seed: 650503
      run: results/20261225T164409Z-d965fcdf
      reason: 随机 50+ 拍混合事务加 2/3 槽跨界预置与空窗恢复，覆盖窗口 5→0 回绕；当前全量 PASS。
    - scenario: S-WRAP-POOL
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_wrap_pool_two_full_rounds
      seed: 650503
      run: results/20261225T164409Z-d965fcdf
      reason: 随机分块与乱序释放覆盖 16 槽池两轮完整释放/回填，核对每槽 allocation=3、returned=2；当前全量 PASS。
    - scenario: S-PREFETCH-VISIBLE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_prefetch_visibility
      seed: 650503
      run: results/20261225T164409Z-d965fcdf
      reason: 随机混合满带宽/部分批次/释放可见性核对，覆盖空后恢复与窗口满延迟等待；复位 warm-up 缺口保持未关闭；当前全量 PASS。
    - scenario: S-ORDER-RECLAIM
      status: not-applicable
      reason: deferred/gap：FL-ORDER 为 open（文档 slot modulo 4 通道模型与 RTL 全局升序前缀冲突）无权威独立 expected；随机多槽回填只核对集合守恒，不伪造顺序判据。
  line_coverage:
    run: results/20261225T164409Z-d965fcdf
    source: ut_project/docs/spec/design/BitMapFreeList_3.md#1-dut参数与版本
    observation: 当前签名全量 results/20261225T164409Z-d965fcdf（full_selection=true, seed=650503, 51 PASS/0 FAIL）原生覆盖为 line 132/134、branch
      15/16、toggle 304/307，共 6 个已采集零点（单构建 4b6033…）。已逐点核对来源行、结构与独立依据：BitMapFreeList_3_top.sv:41-42 是构建生成的顶层 DPI finish 包装函数，不属登记的
      DUT RTL（UTProject inspect 的 rtl_paths 仅含 BitMapFreeList_3.sv），正常事务运行不调用；BitMapFreeList_3.sv:546 的 else 是 firtool 仅在非综合仿真下生成的
      ENABLE_INITIAL_REG_/RANDOMIZE_REG_INIT 寄存器初始化 if(reset) 守卫，harness 在 t0 以复位断言启动且该块不可综合、不属功能分支；BitMapFreeList_3.sv:71/328/363
      的 toggle 点为 headPtr/tailPtr+1/+2 的 bit3，窗口为 6 项且 Chisel CircularQueuePtr[windowSize=6] 保证 headPtr/tailPtr 恒在 0..5（RTL
      452-459 回绕），+1∈[1,6]、+2∈[2,7]，bit3 结构恒为 0，不可翻转。6 点均有独立来源与结构/配置依据，处置为 justified，无必验 gap、无需新增激励或重跑；justify 后 line 99% /
      branch 99% / toggle 90% 阈值均达到 100% 有效覆盖。
    next_action: 保留上述 justified 依据；若后续 RTL/参数（windowSize≠6）、构建顶层模板、验证规格或环境变化，重新核对零点与处置。FL-ORDER、活动/积压复位与 warm-up 开放残余继续由设计负责人确认，本覆盖结论不替代功能/硬件验收。
    uncovered:
    - metric: branch
      build: 4b6033801d176fa00c7bc7a84b779a3ac1755499d4e2d31e18b22b2d731aee67
      source: /home/piyan/XS/workspace/output/task-000025/workspace/ut_project/dut/BitMapFreeList_3/BitMapFreeList_3.sv
      line: 546
      group:
        scope: source-line
      status: justified
      reason: firtool 生成的不可综合仿真初始化块（ENABLE_INITIAL_REG_/RANDOMIZE_REG_INIT）中 if(reset) 的 else 臂；harness 在 t0 以复位断言启动，else 仅在初始时间
        reset=0 时可达。该分支属仿真寄存器初始化模板而非 DUT 功能逻辑，且不在综合电路内，不适用补功能激励。
    - metric: line
      build: 4b6033801d176fa00c7bc7a84b779a3ac1755499d4e2d31e18b22b2d731aee67
      source: /home/piyan/XS/workspace/output/task-000025/workspace/ut_project/dut/BitMapFreeList_3/BitMapFreeList_3_top.sv
      line: 41
      status: justified
      reason: 生成顶层 harness BitMapFreeList_3_top.sv:35-43 的 DPI-C finish 包装函数声明行，属仿真顶层模板而非登记 DUT RTL（UTProject inspect rtl_paths
        仅 BitMapFreeList_3.sv）；正常 pytest/toffee 事务运行经框架结束，不调用该导出函数，出 DUT 责任范围。
    - metric: line
      build: 4b6033801d176fa00c7bc7a84b779a3ac1755499d4e2d31e18b22b2d731aee67
      source: /home/piyan/XS/workspace/output/task-000025/workspace/ut_project/dut/BitMapFreeList_3/BitMapFreeList_3_top.sv
      line: 42
      status: justified
      reason: 生成顶层 harness 的 DPI-C finish 包装函数体内的 $finish，仅在被导出函数调用时执行；不在 DUT RTL 责任边界内，正常事务与覆盖采样路径不调用它，非缺用例。
    - metric: toggle
      build: 4b6033801d176fa00c7bc7a84b779a3ac1755499d4e2d31e18b22b2d731aee67
      source: /home/piyan/XS/workspace/output/task-000025/workspace/ut_project/dut/BitMapFreeList_3/BitMapFreeList_3.sv
      line: 71
      group:
        scope: source-line
      status: justified
      reason: readPtrs_new_value_1 = {1'b0,headPtr_value}+1（BitMapFreeList_3.sv:69-71）；窗口 windowSize=2*allocWidth=6（FreeList.scala:29），headPtr
        为 CircularQueuePtr[6]（FreeList.scala:41-50）且 RTL 452-455 按模 6 回绕，恒在 0..5，+1∈[1,6]，bit3 结构恒 0 不可翻转。
    - metric: toggle
      build: 4b6033801d176fa00c7bc7a84b779a3ac1755499d4e2d31e18b22b2d731aee67
      source: /home/piyan/XS/workspace/output/task-000025/workspace/ut_project/dut/BitMapFreeList_3/BitMapFreeList_3.sv
      line: 328
      group:
        scope: source-line
      status: justified
      reason: writePtr_new_value_1 = {1'b0,tailPtr_value}+1（BitMapFreeList_3.sv:295,328）；tailPtr 为 CircularQueuePtr[6]（FreeList.scala:43-50）且
        RTL 456-459 按模 6 回绕，恒在 0..5，+1∈[1,6]，bit3 结构恒 0 不可翻转。
    - metric: toggle
      build: 4b6033801d176fa00c7bc7a84b779a3ac1755499d4e2d31e18b22b2d731aee67
      source: /home/piyan/XS/workspace/output/task-000025/workspace/ut_project/dut/BitMapFreeList_3/BitMapFreeList_3.sv
      line: 363
      group:
        scope: source-line
      status: justified
      reason: writePtr_new_value_2 = {1'b0,tailPtr_value}+2（BitMapFreeList_3.sv:295,363）；tailPtr 为 CircularQueuePtr[6] 恒在 0..5，+2∈[2,7]，bit3
        结构恒 0 不可翻转。
  review:
    run: results/20261225T164409Z-d965fcdf
    source: ut_project/docs/spec/verification/BitMapFreeList_3.md#场景与完成义务
    observation: 综合复核当前签名全量 results/20261225T164409Z-d965fcdf（full_selection=true, seed=650503，collected 51 items，51 passed/0 FAIL/ERROR/uncertain，单构建 4b6033…）与当前源码/规格哈希一致（receipt source_after 未变）；UTProject audit 的 groups、checkpoints、refine、random、line_coverage 与 line_map 均 ok，line_map 仍对应未注册的 derive 输入文档且文档未变。功能覆盖 functional-coverage.json coverage=100.0、covered=true、10/10 正式组达标；原生覆盖 line 132/134、branch 15/16、toggle 304/307 共 6 个零点均按独立结构/配置依据 justified（top.sv:41-42 DPI finish 包装、BitMapFreeList_3.sv:546 不可综合初始化 else、:71/:328/:363 窗口 6 位宽 bit3 结构恒 0），有效覆盖 100%/100%/100% 达阈值；random 条目 12 个 tested 节点绑定同 run/seed=650503、3 个 not-applicable（S-RESET-INIT 固定初态、S-RESET-ACTIVE 与 S-ORDER-RECLAIM 合同缺口）；static-review 三个候选 S-RESET-1/S-ORDER-1 保持 unconfirmed、S-ASSERT-1 为 out-of-domain，当前无 confirmed rtl 缺陷与 docs/bugs/open 报告（0 FAIL）。全部 requirement 仍为 inferred/open（无 confirmed 独立权威来源）；继续如实披露 S-RESET-ACTIVE（活动/积压复位取消与最小拍数）、FL-ORDER/S-ORDER-RECLAIM 文档通道模型与 RTL 升序前缀冲突、复位后 warm-up/预分配口径、OBS-MISSING（无 validCount/empty/allocateReq 端口）与 OBS-ASSERT（生成 SV 未保留 XSError）等未确认/观察限制；登记残余不等于硬件验收，未确认项未写成 PASS。
    next_action: 复用当前签名全量回执与既有审阅，不为审阅重复仿真；将未确认项（权威基线/owner 批准、FL-ORDER 回收顺序、活动/积压复位最小拍数与 warm-up、是否新增占用观察接口）交由设计负责人/用户确认，确认后按合同补成对定向实验并更新规格与证据；本综合复核结论不替代 DUT 硬件验收。
```
