
# UncacheEntry_1 stage_evidence

```yaml
kind: stage_evidence
dut: "UncacheEntry_1"
reviews:
  refine_tests:
    run: results/20261226T060707Z-451bf093
    source: ut_project/docs/spec/verification/UncacheEntry_1.md
    observation: 本轮全量 results/20261226T060707Z-451bf093（full_selection=true，seed=792529，构建 55192f2d0c0e7bf8abc13f12ba3ba9a8f301c4871e32c361426e44b3b074af7e）43
      PASS（24 个定向场景节点 + 13 个随机节点共 37 个功能节点 + 6 个自检节点），0 FAIL/ERROR/UNCERTAIN/XPASS；功能覆盖 31 组全部 goal_met=true、unhit=0、observed=passing=100%。逐场景复核：cases.json
      中各 active 场景节点均真实执行并在 call 阶段对 planned matrix id 完成 ut_check 比较（S-RESET-STAGES、S-ALLOC-REQ、S-ISSUE-NC、S-ISSUE-MMIO、S-MMIOSEL-LEVELS、S-REQ-HOLD、S-REQ-CANCEL、S-MASK-HALF、S-ID-BIND、S-ID-REJECT、S-RESP-SAVE、S-RESP-CANCEL、S-WAKE-SELECT、S-WAKE-CANCEL、S-OUT-DATA、S-OUT-CANCEL、S-EXCEPTION-PAYLOAD、S-FLUSH-EARLY、S-FLUSH-RESP-STICKY、S-FLUSH-WAKE-OUT、S-AGE-CANCEL、S-AGE-ISSUE、S-REUSE-CYCLE、S-IDLE-STABLE）；本轮补测复核了
      4 个原未达标组：①tests/test_basic_api.py::test_basic_api_nc_issue_nowait 对 disallowed/allowed 两种独立年龄关系各跑完整 NC 生命周期，M-ISSUE-NC-NOWAIT
      以独立 expected 逐字段比较 io_allocated/io_mmioSelect/io_uncache_req_valid 与 io_uncache_req_bits_*，issue_nc 的 pending_relation
      {allowed:1,disallowed:1}、issue_phase {next_cycle:2} 及 pending_x_issue 交叉 2/2 命中；②tests/test_scenario_templates.py::test_s_id_reject
      在 M-ID-REJECT-IDLE/MID 比较通过后采样 127 个非 7'h1 mid × req_valid=0/1，修复 coverage.py 采样值与 bin 0/1 类型不匹配，req_valid_state {0:127,1:127}
      与 mid_x_req_valid 254/254 命中；③test_s_id_bind 在 M-ID-CLEAR 比较新请求接受沿 io_allocated=1/io_slaveId_valid=0 后采样 cleared_by_new_req，id_lifecycle
      计数 held_until_release=16、cleared_by_writeback=15、cleared_by_flush=1、cleared_by_new_req=15；④test_s_reuse_cycle 以 run_round/cancel_round
      完成 14 轮独立比较（M-REUSE-SID-RESET/NORMAL/CANCEL/ALTERNATE/MULTI 逐轮比较 req、wakeup、Out data/error、exception 与释放后 valid=0），reuse
      release_x_transition 8/8 组合命中（normal/cancel × mmio_to_mmio/mmio_to_nc/nc_to_mmio/nc_to_nc）。自检独立性：6 个 selftest 全 PASS；test_env_comparator_positive_and_single_error
      对合规样本通过，对单字段错误（req mask 位、Out data 位、exceptionVec_5/19 互换、异常保留位、身份顺序互换）在同一比较点抛 ScoreboardMismatch，证明环境与覆盖不依赖当前缺陷且恢复位单错在比较点失败；功能采样均在独立
      ut_check/compare 通过后执行。完成义务：各节点 env.ledger 无未结事务，释放后无旧 wakeup/Out/req/exception 泄漏。仍未验证范围：FC-RESET-EXC/CK-RESET-EXC-PENDING
      保持 open gap（缺独立复位合同）；16 条 FC 仍为 inferred（derive 模式无登记独立资料）；父级/出域项不变。
    next_action: 保留 FC-RESET-EXC open gap 与 inferred 依据；后续阶段复用本轮全量并仅按变更影响复验；若补齐独立复位合同，先补定向比较与受影响场景复验，再按需取得新全量。
  random:
    source: ut_project/docs/spec/verification/UncacheEntry_1.md
    observation: 本轮新增 ut_project/tests/test_random_scenarios.py 的 13 个 @pytest.mark.random 真实 DUT 节点，使用任务种子 792529（与全量同种子）；fixture
      经 toffee_ut_seed 把种子传给原生构造器，当前全量 results/20261226T060707Z-451bf093 的 cases.json 记录各节点 roles=random、selftest=false、declared_native_seed=792529、requested_seed=792529
      且均真实执行比较。全量 43 PASS（30 原有 + 13 随机），0 FAIL/ERROR/UNCERTAIN/XPASS；功能覆盖 31 组仍 observed=100.0、passing=100.0、unhit=0、coverage_complete=true。相对定向新增的验证空间：随机全位宽请求字段（vaddr/fullva/paddr/gpaddr/mask/robIdx/lqIdx/reserved_exc）与随机
      sid/data/error/nderr；随机 16-bit mask × paddr[3] 两半与随机背压；随机 response 64-bit data 与 0..3 拍延迟；随机 8 位保留异常位与元信息；随机 pendingPtr/redirect
      年龄对，用独立 160 槽 ROB 环形距离模型核对（非照抄 RTL 表达式），并实际到达 allowed/disallowed、allow/block、cancel/survive 类（stdout 记录 issue_nc_relations、issue_mmio_classes、age_issue_classes、age_cancel_outcomes
      等）；随机 0..4 拍请求背压；随机多轮重用/取消/类型交替（reuse_rounds 含 normal 与 cancel）；随机禁用 payload 与非选择 ready 翻转。每个随机节点按同义务复用对应 matrix id 的
      ut_check，cases.json 中全部比较为 PASS。未到达/不适用范围：S-RESET-EXC（FC-RESET-EXC open，deferred，缺独立复位合同）、4 个 out-of-domain 场景，以及简单可穷举行为（sid
      0~15、127 个非 1 mid × req_valid、有限取消相位/ready 与复位前态）由定向穷举承担，随机不增加空间；16 条 FC 仍为 inferred（derive 模式无独立资料）。未发现随机暴露的真实 FAIL，未修改
      RTL/构建/既有测试。
    next_action: 后续阶段复用当前全量 results/20261226T060707Z-451bf093 与 13 个随机节点证据；若补齐 FC-RESET-EXC 独立复位合同或修改 RTL/构建/测试/种子，按变更影响定向复验受影响节点并取得新全量。
    strategies:
    - scenario: S-ISSUE-NC
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_issue_nc_pending
    - scenario: S-ISSUE-MMIO
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_issue_mmio_age
    - scenario: S-AGE-ISSUE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_age_issue
    - scenario: S-AGE-CANCEL
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_age_cancel
    - scenario: S-ALLOC-REQ
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_alloc_request_fields
    - scenario: S-MASK-HALF
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_mask_half
    - scenario: S-RESP-SAVE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_resp_save
    - scenario: S-OUT-DATA
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_out_data
    - scenario: S-EXCEPTION-PAYLOAD
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_exception_payload
    - scenario: S-REUSE-CYCLE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_reuse_cycle
    - scenario: S-REQ-HOLD
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_req_hold
    - scenario: S-WAKE-SELECT
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_wake_select
    - scenario: S-IDLE-STABLE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_idle_stable
    - scenario: S-RESET-STAGES
      status: not-applicable
      reason: 复位前态为有限枚举（idle/wait_rob/req/resp/wakeup/wait/exception），复位结果与 payload 值无关，定向已逐一覆盖；新事务随机 payload 由 S-ALLOC-REQ
        随机节点承担
    - scenario: S-RESET-EXC
      status: not-applicable
      reason: FC-RESET-EXC 为 open、S-RESET-EXC 为 deferred，缺独立复位合同与可判定 expected，不能为随机造期望
    - scenario: S-ALLOC-OOD
      status: not-applicable
      reason: 合法域外（活动 owner 同拍新 req/同拍内部 flush 分配由上层 LoadQueueUncache 承接），不作为本 DUT 合法随机域
    - scenario: S-REQ-ID-OOD
      status: not-applicable
      reason: uncache.req.id/cmd/data 已被上游裁剪且本 top 无导出端口，属出域项，不能随机观察或比较
    - scenario: S-RESP-OOD
      status: not-applicable
      reason: 重复/提前/无 sid 路由 response 属协议/父级合法域外，本层不造非法随机激励
    - scenario: S-EXC-PARENT-OOD
      status: not-applicable
      reason: 保留异常位父级过滤/ROB 提交/异常汇聚由父级承接，属出域项
    - scenario: S-MMIOSEL-LEVELS
      status: not-applicable
      reason: 阶段电平为有限枚举（idle/s_req/s_resp/s_wakeup/s_wait × MMIO/NC），定向已逐阶段覆盖，随机 payload 不改变 mmioSelect 判定
    - scenario: S-REQ-CANCEL
      status: not-applicable
      reason: s_req 取消边界为有限组合（ready=0/1 × 匹配/不匹配 redirect）；年龄关系随机空间由 S-AGE-CANCEL 随机节点承担
    - scenario: S-ID-BIND
      status: not-applicable
      reason: sid 仅 0~15 共 16 值，定向已逐值穷举绑定/保持/释放，随机不增加空间
    - scenario: S-ID-REJECT
      status: not-applicable
      reason: 非 7'h1 的 mid 仅 127 值且 req_valid 0/1 两态，定向已全穷举 254 组合，随机不增加空间
    - scenario: S-RESP-CANCEL
      status: not-applicable
      reason: 取消挂起相位为有限组合（无取消/当前 needFlush/粘滞 needFlushReg），定向已成对覆盖，随机 payload 不改变取消判定
    - scenario: S-WAKE-CANCEL
      status: not-applicable
      reason: s_wakeup 取消相位（当前 needFlush/needFlushReg/撤回）× ready 0/1 为有限组合，定向已覆盖；随机 lqIdx/类型由 S-WAKE-SELECT 随机节点承担
    - scenario: S-OUT-CANCEL
      status: not-applicable
      reason: s_wait 取消边界（类型 × ready=0/1 × redirect/无 redirect）为有限组合，定向已成对覆盖，随机不增加判定空间
    - scenario: S-FLUSH-EARLY
      status: not-applicable
      reason: 提前取消阶段（s_idle/wait ROB 与 s_req ready=0/1）为有限枚举，定向已覆盖；年龄关系随机由 S-AGE-CANCEL 随机节点承担
    - scenario: S-FLUSH-RESP-STICKY
      status: not-applicable
      reason: s_resp 粘滞取消-撤回-回包为有限固定序列，定向已成对覆盖，随机 payload 不改变粘滞/释放判定
    - scenario: S-FLUSH-WAKE-OUT
      status: not-applicable
      reason: s_wakeup/s_wait 取消边界（类型 × ready=0/1 × 取消/对照）为有限组合，定向已成对覆盖，随机不增加空间
  line_coverage:
    run: results/20261226T060707Z-451bf093
    source: ut_project/docs/spec/design/UncacheEntry_1.md
    observation: 已核对当前全量 results/20261226T060707Z-451bf093（full_selection=true，43 PASS，构建 55192f2d...）的 Verilator 原生覆盖：line
      109/111=98.20%（零点仅 UncacheEntry_1_top.sv:215、216），branch 23/24=95.83%（零点仅 UncacheEntry_1.sv:426 的 initial 块 if(reset)
      隐式 else 臂），toggle 2366/2366=100%。DUT 设计文件 UncacheEntry_1.sv 的 109 个物理行全部命中；与前一份全量 20261226T055223Z-96c8928c 同构建对比，随机用例批次新增
      13 个 toggle 命中（2353->2366），line/branch 零点未变化。
    next_action: 保留原始计数与当前全量证据；这些零点均为生成包装层/仿真初始化脚手架，不属于 DUT 功能路径，不新增无意义激励；若构建输入、包装模板或复位起始时序改变，重新核对零点与处置。
    uncovered:
    - metric: branch
      build: 55192f2d0c0e7bf8abc13f12ba3ba9a8f301c4871e32c361426e44b3b074af7e
      source: /home/piyan/XS/workspace_new/task-15@UncacheEntry_1@toffee-ut@ut@UncacheEntry_1_continue/ut_project/dut/UncacheEntry_1/UncacheEntry_1.sv
      line: 426
      group:
        scope: source-line
      status: justified
      reason: 该位置唯一零点为 UncacheEntry_1.sv:426 的隐式 else 臂；426-437 行位于 CIRCT 生成的 ENABLE_INITIAL_REG_ initial 块（357-438 行）内，仅在仿真时刻
        0 以 if(reset) 初始化寄存器（复位为低时跳过初始化），不是时钟沿上的 DUT 功能分支。所有合法事务均按 env.reset()（env/__init__.py:956-974）以 reset 高电平建立受控初态并验证功能复位/释放，该时间
        0 初始化脚手架不构成独立 DUT 行为义务；设计规格 §3.5/§4 的复位功能由已通过的真实用例覆盖。
    - metric: line
      build: 55192f2d0c0e7bf8abc13f12ba3ba9a8f301c4871e32c361426e44b3b074af7e
      source: /home/piyan/XS/workspace_new/task-15@UncacheEntry_1@toffee-ut@ut@UncacheEntry_1_continue/ut_project/dut/UncacheEntry_1/UncacheEntry_1_top.sv
      line: 215
      status: justified
      reason: 该行是 picker 生成的测试包装 UncacheEntry_1_top.sv 中 export DPI-C 函数 finish_PfBDHODwZSD 的头部（214-217 行），不是 DUT 设计文件 UncacheEntry_1.sv
        的行为；项目通过 conftest.py:19-20 的 dut.Finish() 调用库原生释放路径（__init__.py:515-518 -> dut.Finish），无任何 Python/测试路径调用该 DPI finish
        导出符号，属于测试平台仿真基础设施而非待验 DUT 行。
    - metric: line
      build: 55192f2d0c0e7bf8abc13f12ba3ba9a8f301c4871e32c361426e44b3b074af7e
      source: /home/piyan/XS/workspace_new/task-15@UncacheEntry_1@toffee-ut@ut@UncacheEntry_1_continue/ut_project/dut/UncacheEntry_1/UncacheEntry_1_top.sv
      line: 216
      status: justified
      reason: 该行是生成包装 UncacheEntry_1_top.sv 的 DPI finish 函数体 $finish;（214-217 行），仅在被外部调用该导出符号时执行；本工程 43 个真实 DUT 用例均由原生 DutUnifiedBase_Finish
        释放（__init__.py:515-518、conftest.py:19-20），不调用该符号，不属于 DUT 功能行为（设计规格 §3.2/§3.3 的观察与责任边界）。
  review:
    run: results/20261226T060707Z-451bf093
    source: ut_project/docs/spec/verification/UncacheEntry_1.md
    observation: >-
      按当前全量 results/20261226T060707Z-451bf093（full_selection=true，seed=792529，构建
      55192f2d0c0e7bf8abc13f12ba3ba9a8f301c4871e32c361426e44b3b074af7e，RTL 输入 sha256 与输入清单一致）逐项对账：
      全量 43 PASS（24 个定向 active 场景节点 + 13 个随机节点共 37 个功能节点、6 个自检节点），
      0 FAIL/ERROR/UNCERTAIN/XPASS。FG/FC/CK 为 9/16/24；behavior_matrix 94 个单元 = 89 planned + 1 gap
      （M-RESET-EXC-PENDING，FC-RESET-EXC open）+ 4 out-of-domain（M-ALLOC-OOD、M-REQ-ID-OOD、M-RESP-OOD、M-EXC-PARENT-OOD）。
      逐节点读取 cases.json 核对：89 个 planned matrix id 均在真实功能节点的 call 阶段有 ut_check 比较且结果全部 PASS
      （summary: planned=89，compared=89，percent=100，cell_results PASS=89；24 个 CK 因全部 FC 为 inferred/open 显示 UNCERTAIN，
      不是缺比较）；29 个场景中 24 个 active 已执行、1 个 deferred（S-RESET-EXC）、4 个 out-of-domain。
      UTProject audit(groups/checkpoints/refine/random) 全部通过：groups 9 组/16 要求，checkpoints 24 个/16 要求，
      refine 29 场景/94 单元，random 1 个全量 run/29 策略/13 tested，13 个随机节点均为当前 run 的 roles=random、
      selftest=false、declared_native_seed=792529、requested_seed=792529；summary 的 checkpoints_for_review、
      unclassified_failures、missing_scenarios、matrix_gaps、targeted_conflicts 均为空，无同场景失败需回查 CK。
      功能覆盖 functional-coverage.json coverage=100、covered=true，31 组 observed=100/passing=100/unhit=0，
      coverage_complete=true。原生覆盖 CoverageInfo 当前 run：line 109/111=98.20%（零点 top.sv:215、216）、
      branch 23/24=95.83%（零点 UncacheEntry_1.sv:426 隐式 else）、toggle 2366/2366=100%，目标 state=met，
      review.state=complete，gaps=0，unreviewed=0；3 个 justified 零点与 stage_evidence.line_coverage.uncovered 一致。
      静态候选 10 项（7 unconfirmed、3 out-of-domain）逐项复核当前 run：所引用的 S-RESET-STAGES、S-WAKE-CANCEL、
      S-OUT-CANCEL、S-FLUSH-WAKE-OUT、S-AGE-CANCEL、S-AGE-ISSUE、S-ISSUE-MMIO、S-ID-BIND、S-ID-REJECT、S-RESP-SAVE、
      S-OUT-DATA、S-EXCEPTION-PAYLOAD 等节点在本次全量仍 PASS，未出现新的已确认 RTL 失败或新 CASE。前序复核
      refine_tests（原 reference 全量 20261226T055223Z-96c8928c，同构建同 seed、30 节点）、line_coverage、random 与
      static-review 仍对应当前输入与构建；当前全量在保留原 30 节点基础上新增 13 个随机节点，已把 refine_tests.run 更新为当前全量。
      资料模式为 derive 且 documents={}，audit line_map 返回 UT_LINE_MAP_NO_DOCUMENTS，故无逐行映射可核对。
      仍未关闭项：FC-RESET-EXC/CK-RESET-EXC-PENDING 为 open gap（缺独立复位合同）；16 条 FC 全部 inferred/open，
      summary 状态 INCOMPLETE（非缺比较或失败）；静态候选的独立合同缺口与 4 个 out-of-domain 项继续保留，不据此宣称硬件通过。
    next_action: >-
      复用当前全量 results/20261226T060707Z-451bf093 及其全部节点/覆盖证据，在 RTL、构建输入、测试或 seed 未变时无需重跑。
      如需从 INCOMPLETE 转入硬件通过，先由操作者补齐并登记独立设计/接口资料（复位边界与最短脉宽、RobPtr/isNotAfterSlot/
      RedirectLevel 编码与跨环方向、idResp/mid/sid 路由与有效窗口、response 唯一性与取消挂起、ExceptionNO 5/19 位映射、
      wakeup/Out 取消同拍与 LDU/LQ 消费者合同、重用清零责任），重启任务重新 inspect 并将相关 FC 从 inferred/open 复核为
      confirmed；再开启 S-RESET-EXC 与受影响自检/定向比较，按变更影响复验并取得新全量。
```
