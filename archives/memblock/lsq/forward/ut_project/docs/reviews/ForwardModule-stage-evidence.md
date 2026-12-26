
# ForwardModule 分阶段复核证据

## 当前运行与范围

本文件记录阶段 15-refine_test_cases_based_on_functional_points 与阶段 18-line_coverage_analysis_and_improvement 对当前源码、功能覆盖、场景断言和原生覆盖的实际复核。当前有效签名全量为 results/20261226T014716Z-cea205eb（full_selection=true，seed 959320，43 个节点：39 PASS / 3 UNCERTAIN / 1 FAIL；functional coverage 21/21 groups 100%）。阶段 18 在 ut_project/tests/test_scenario_templates.py 增加两个真实 DUT 合法事务扫掠用例（test_s_age_wrap_full_bank_field_sweep 与 test_s_cross_16b_full_bank_next16b_sweep），覆盖 64 槽全字段/低高年龄段/next16B/旋转边界的合法激励与独立 forward_model_expected 比较、finish 守恒，均 PASS；未改动 RTL、guide_doc、输入盘点或历史回执，也未删除任何 bin、降低 goal、增加 ignore 或缩小交叉。

阶段 17-generate_random_test_cases 的随机策略复核使用当前签名全量 results/20261226T014716Z-cea205eb（full_selection=true，seed 959320，43 个节点：39 PASS / 3 UNCERTAIN / 1 FAIL），详见下方 YAML 的 reviews.random。

阶段 19-verification_review_and_summary 的综合复核使用同一当前签名全量，详见下方 YAML 的 reviews.review。

```yaml
kind: stage_evidence
dut: ForwardModule
reviews:
  refine_tests:
    run: results/20261226T014716Z-cea205eb
    source: ut_project/docs/spec/verification/ForwardModule.md
    observation: '复核 ut_project/docs/spec/design/ForwardModule.md 与 ut_project/docs/spec/verification/ForwardModule.md 的 active
      场景、检查点和完成义务，并核对 ut_project/tests/test_basic_api.py、ut_project/tests/test_scenario_templates.py、ut_project/transactions.py、ut_project/checker.py、ut_project/env/agent.py、ut_project/env/coverage_sampler.py
      与 ut_project/coverage.py。

      本轮修复派生功能覆盖采样路径：ForwardCoverageSampler 通过 env.add_coverage_observer 接入同一 monitor/checker 快照消费路径，共享环境唯一 CoverageRecorder，传入
      handles 与 checker；修复 _query_from_snapshots 非法 stimulus_mode 关键字导致 query 构造失败的问题，并实现 _sample_completed 对 15 个派生 forward.txn.*
      组按独立输入侧分析结果采样。采样不读取 DUT 内部线网，不在测试中另开采样，不改 expected 来源；每个命中 bin 都由真实合法激励与 checker 独立比较产生。

      阶段 18 新增两个真实 DUT 合法事务扫掠用例：test_s_age_wrap_full_bank_field_sweep（S-AGE-WRAP：addr_valid=0/data_valid=0 全宽度字段填充后，64 槽独立地址 bank
      在低/高年龄段各 3 lane 逐槽选择，381 个独立 expected 比较查询）与 test_s_cross_16b_full_bank_next16b_sweep（S-CROSS-16B/S-BYTE-ROTATE：64 槽 next-16B
      扫掠 192 查询 + lane1 有效较老 UQ 匹配 + 3 lane 旋转边界与 16B offset15 网格，199 查询），均 PASS，finish 核对 accepted==completed 且无失败；未放宽既有断言、3
      个 UNCERTAIN 与 BUG-001 FAIL 原判。

      当前签名全量 results/20261226T014716Z-cea205eb（full_selection=true, seed 959320, 43 节点：39 PASS / 3 UNCERTAIN / 1 FAIL）的 functional-coverage.json：coverage=100，covered=true，21/21
      formal groups goal_met=true，所有组 illegal_hits 为空、无缺失 bin、goal=100 未改；direct 组与派生组 sampling_backend/collection_complete 保持上一轮核对结论。

      逐场景断言与完成义务复核：S-PIPE-ORDER/S-KILL、S-AGE-DOMAIN/S-AGE-OUT-OF-RANGE/S-AGE-WRAP（含新增全 64 槽字段与双段扫掠）、S-SELECT-YOUNGEST/S-SELECT-NODATA/S-SELECT-MULTI、S-BYTE-RANGE/S-BYTE-ROTATE（80
      格 + 新增 16B offset15 每 lane 边界）/S-SIZE-DOMAIN、S-CROSS-16B（新增全 64 槽 next-16B 扫掠）/S-CROSS-PAGE/S-UQ、S-VAPA-CONSISTENCY/S-VAPA-ALIAS-SAFETY、S-WAIT-STRICT/S-WAIT-PRECISE/S-WAIT-IDENTITY-ADDR/S-WAIT-IDENTITY-DATA、S-LIVE-S2、S-IDLE/S-CONCURRENT
      均按独立 forward_model_expected 在 s2Resp.valid=1 拍比较并在 finish 结清；3 个 inferred UNCERTAIN（test_s_size_domain_sizes_4_to_7_inferred、test_s_cbo_zero、test_s_cbo_other）与
      1 个 FAIL（test_s_cross_16b_page_boundary_no_carry，BUG-001）保持原始判定与断言，未放宽。'
    next_action: 保留 3 个 inferred UNCERTAIN（FWD-ENCODING-OPEN：需提供 MemCommon.scala 或权威 MemorySize 4~7/CboType zero 编码来源）与 BUG-001
      的真实 FAIL（跨页长进位导致 matchInvalid 误报，需设计方修复，不删断言）。FWD-INIT-OPEN（无 reset 上电/初始化约定）与 FWD-SCOPE-OPEN（交付门槛、基线身份、上层承接）仍需用户/设计负责人确认。功能覆盖已达标；原生行/分支/翻转覆盖零点已在
      reviews.line_coverage 按当前全量逐点审阅（9 个 justified 结构/wrapper 零点，有效覆盖率 100%）。
  random:
    run: results/20261226T014716Z-cea205eb
    source: ut_project/docs/spec/verification/ForwardModule.md
    observation: '逐条核对 verification 规格的 28 个已声明场景（25 active、2 deferred、1 out-of-domain）。仅 S-CONCURRENT 明确要求固定种子合法约束随机，用 @pytest.mark.random
      标记真实 DUT 节点 tests/test_scenario_templates.py::test_s_concurrent 与 test_s_concurrent_settled_controls；两者均从 fixture 请求种子读取随机序列（不再硬编码
      0x5A17/0xBEEF），保留独立 forward_model_expected 比较、逐 UID 守恒与 finish 有界完成义务。

      原生 seed 接线核对：picker 的 DutUnifiedBase 暴露 std::vector<std::string> 构造重载，conftest 通过 DUTForwardModule(["forwardmodule", "+verilator+seed+<seed>"])
      将请求 seed 传入 Verilator commandArgs，并用 pytest user_property toffee_ut_seed 声明种子；不是只在收据中写 requested_seed。定向运行 results/20261226T013122Z-718eea2a（seed
      959320）中两个随机节点均 PASS 且 declared_native_seed=959320。当前签名全量 results/20261226T014716Z-cea205eb（full_selection=true，seed 959320）中全部
      33 个使用 native_dut fixture 的节点（含阶段 18 新增 2 个定向扫掠用例）declared_native_seed=959320（与收据 seed 一致；10 个无 native DUT 的纯单元 selftest
      为 null），随机节点 PASS；全量 43 节点保持 39 PASS / 3 UNCERTAIN / 1 FAIL，3 个 inferred UNCERTAIN 与 BUG-001 的跨页长进位 FAIL 未被随机替代或改判；功能覆盖
      coverage=100.0、covered=true、无 goal_met=false 或 illegal_hits。其余 27 个场景不适用随机，理由见 strategies。'
    next_action: |-
      保留 S-CONCURRENT 的固定种子约束随机与定向边界场景分工，不把随机当作字面穷举或独立判据替代。后续若改变 RTL、参数、测试或覆盖定义，按变更影响重新核对随机节点的 declared_native_seed 与请求 seed 一致性并重跑受影响节点。FWD-ENCODING-OPEN 仍需 MemCommon.scala 权威编码，FWD-INIT-OPEN/FWD-SCOPE-OPEN 仍待用户/设计负责人确认；BUG-001 保留真实 FAIL。
    strategies:
    - scenario: S-PIPE-ORDER
      status: not-applicable
      reason: 定向测试已覆盖单/多 lane、背靠背、首响应相位与排空；两级 valid/kill 时序为小状态空间，随机不增加可区分等价类。
    - scenario: S-KILL
      status: not-applicable
      reason: 各 lane 的 s1Kill、被取消 UID 无响应、后继与其他 lane 不受影响由定向正负对照覆盖，取消时序边界无需随机。
    - scenario: S-AGE-DOMAIN
      status: not-applicable
      reason: 域内、已出队、年轻、窗口外与 addrValid=0 候选由定向正负对照覆盖，年龄域为有限离散类别。
    - scenario: S-AGE-OUT-OF-RANGE
      status: not-applicable
      reason: load 超 physicalQueueUpper 的候选裁剪与窗口内/外对照已定向覆盖，随机抽样不能增加判据区分度。
    - scenario: S-AGE-WRAP
      status: not-applicable
      reason: 64 槽、first/second flag 多圈回绕、128 满池端点（inferred）及阶段 18 新增全 64 槽低/高段字段扫掠由定向样本覆盖，随机不能替代端点判据。
    - scenario: S-SELECT-YOUNGEST
      status: not-applicable
      reason: 多候选最年轻选择、最年轻未就绪不回退及回绕两段候选由定向正反对照覆盖。
    - scenario: S-SELECT-NODATA
      status: not-applicable
      reason: 选中候选 dataValid=0 的完整身份与无候选对照均为离散结果域，定向覆盖即可。
    - scenario: S-SELECT-MULTI
      status: not-applicable
      reason: 多候选不完整覆盖 forwardInvalid 与单/多候选完整覆盖负对照由定向分组覆盖。
    - scenario: S-BYTE-RANGE
      status: not-applicable
      reason: 对齐、未对齐、跨 16B、缩短与不重叠边界由定向样本覆盖，真实字节范围语义不依赖随机数据。
    - scenario: S-BYTE-ROTATE
      status: not-applicable
      reason: 16 种偏移 x {1,2,4,8,16} 字节的 80 组合及阶段 18 新增 16B offset15 每 lane 边界由定向网格穷举，随机不增加输入空间。
    - scenario: S-SIZE-DOMAIN
      status: not-applicable
      reason: size 0..7 已全部枚举执行（4..7 为 inferred UNCERTAIN），随机不增加离散 size 域。
    - scenario: S-CROSS-16B
      status: not-applicable
      reason: next-16B 命中、缩短不跨段、跨页 tag 负对照及阶段 18 新增全 64 槽 next-16B 扫掠由定向样本覆盖，且 BUG-001 真实 FAIL 已保留。
    - scenario: S-CROSS-PAGE
      status: not-applicable
      reason: 较老有效 UQ 页与无效、年轻、错 SQ、地址不匹配负对照覆盖两个 UQ 输入项，属有限离散规则。
    - scenario: S-VAPA-CONSISTENCY
      status: not-applicable
      reason: VA/PA 集合一致与不一致、同 VA 异 PA、别名同 PA 及 S2 live 更新由定向集合对照覆盖。
    - scenario: S-VAPA-ALIAS-SAFETY
      status: not-applicable
      reason: 更年轻物理别名禁止旧值的安全性质由同 word、跨 word 别名及非别名、年轻、无效负对照覆盖。
    - scenario: S-WAIT-STRICT
      status: not-applicable
      reason: strict 较老 addrValid=0、loadOutOfRange 与无等待对照为有限状态组合，定向覆盖。
    - scenario: S-WAIT-PRECISE
      status: not-applicable
      reason: waitSqIdx 已退休、窗口内、窗口外、live addrValid/deqPtr 更新与 strict/loadWaitBit 屏蔽由定向对照覆盖。
    - scenario: S-WAIT-IDENTITY-ADDR
      status: not-applicable
      reason: strict 与 non-strict addrInvalid 完整 SqPtr 身份跨 flag 与低高年龄段由定向身份样本覆盖。
    - scenario: S-WAIT-IDENTITY-DATA
      status: not-applicable
      reason: dataInvalid 完整 SqPtr 身份在低/高年龄段与跨代边界由定向身份样本覆盖。
    - scenario: S-CBO-ZERO
      status: not-applicable
      reason: CboType zero 编码来源 MemCommon.scala 未提供（FWD-ENCODING-OPEN），当前 inferred 结果保持 UNCERTAIN，随机不能替代独立编码 oracle。
    - scenario: S-CBO-OTHER
      status: not-applicable
      reason: 非 zero CBO 判定依赖未提供的 MemCommon.scala 编码（FWD-ENCODING-OPEN），当前 inferred 结果保持 UNCERTAIN。
    - scenario: S-UQ
      status: not-applicable
      reason: 两个 UQ 输入项的较老有效页与无效、年轻、错 SQ、地址不匹配负对照由定向样本覆盖。
    - scenario: S-LIVE-S2
      status: not-applicable
      reason: S1 快照 data/mask 保持与 S2 live PA/CAM/MDP/deqPtr 变化由定向两相位样本覆盖。
    - scenario: S-IDLE
      status: not-applicable
      reason: 无效 s0、旧 UQ payload 与排空窗口为有限时序对照，定向覆盖且 finish 核对无额外响应。
    - scenario: S-CONCURRENT
      status: tested
      nodeid: tests/test_scenario_templates.py::test_s_concurrent
    - scenario: S-INIT-OPEN
      status: not-applicable
      reason: deferred/open（FWD-INIT-OPEN）；无 reset 上电初始化约定未确认，随机不适用于未确认前态。
    - scenario: S-ENCODING-OPEN
      status: not-applicable
      reason: deferred/open（FWD-ENCODING-OPEN）；缺少 MemCommon.scala 权威编码，随机不能替代编码确认。
    - scenario: S-SCOPE-OPEN
      status: not-applicable
      reason: out-of-domain；交付门槛、基线身份与上层承接不属 ForwardModule 本层硬件行为。
  line_coverage:
    run: results/20261226T014716Z-cea205eb
    source: ut_project/docs/spec/design/ForwardModule.md
    observation: 已核对当前签名全量 results/20261226T014716Z-cea205eb（full_selection=true, seed 959320, 43 节点 39 PASS/3 UNCERTAIN/1 FAIL,
      functional 21/21 100%）：line 2033/2035（99.90%, threshold 99 met）、branch 12/12（100%, threshold 99 met）、toggle 36307/36314（99.98%,
      threshold 90 met）。剩余 9 个零点逐点审阅：2 条生成 wrapper finish_LOKKOPvxuZl 行与 7 个结构常量 toggle 点；此前 4558 个 toggle 零点已由合法 64 槽全字段/段/next16B/rotation
      扫掠用例命中（results/20261226T014214Z-154a6d18 与 results/20261226T014643Z-2a8f0190 定向 delta 核对）。未改 RTL、未删 bin、未降 goal/ignore。
    next_action: 保留 7 个结构常量 toggle 零点与 2 条 wrapper 终止函数的 justified 依据，不修改原始计数；若 RTL/参数/合法输入域或构建变化，重新采集全量并复核这些结构与包装器行。FWD-ENCODING-OPEN、FWD-INIT-OPEN、FWD-SCOPE-OPEN
      与 BUG-001 真实 FAIL 按原记录保留。
    uncovered:
    - metric: line
      build: 4b38ad959b62637d7afff87fb24fd28d2e0f266a9cb4098aee00b5d1274ffb82
      source: /home/piyan/XS/workspace/output/task-000037/workspace/ut_project/dut/ForwardModule/ForwardModule_top.sv
      line: 1671
      status: justified
      reason: ForwardModule_top.sv lines 1665-1673 are generated simulation-harness initial/$dumpfile and DPI export finish_LOKKOPvxuZl
        calling $finish; this is wrapper lifecycle code, not ForwardModule design behavior or an observable port contract (design
        spec section 7), and normal tests must not invoke $finish during functional checks
    - metric: line
      build: 4b38ad959b62637d7afff87fb24fd28d2e0f266a9cb4098aee00b5d1274ffb82
      source: /home/piyan/XS/workspace/output/task-000037/workspace/ut_project/dut/ForwardModule/ForwardModule_top.sv
      line: 1672
      status: justified
      reason: ForwardModule_top.sv lines 1665-1673 are generated simulation-harness initial/$dumpfile and DPI export finish_LOKKOPvxuZl
        calling $finish; this is wrapper lifecycle code, not ForwardModule design behavior or an observable port contract (design
        spec section 7), and normal tests must not invoke $finish during functional checks
    - metric: toggle
      build: 4b38ad959b62637d7afff87fb24fd28d2e0f266a9cb4098aee00b5d1274ffb82
      source: /home/piyan/XS/workspace/output/task-000037/workspace/ut_project/dut/ForwardModule/ForwardModule.sv
      line: 902
      group:
        scope: source-line
      status: justified
      reason: s2LoadMaskEnd = (1<<(loadEnd-loadStart+1))-1 (RTL 9333/10009/10688); every legal load size has length>=1 so bit0
        is structurally 1 after any accepted S0/S1 update and no legal query can clear it; only uninitialized random init (FWD-INIT-OPEN,
        not contract) could toggle it
    - metric: toggle
      build: 4b38ad959b62637d7afff87fb24fd28d2e0f266a9cb4098aee00b5d1274ffb82
      source: /home/piyan/XS/workspace/output/task-000037/workspace/ut_project/dut/ForwardModule/ForwardModule.sv
      line: 1529
      group:
        scope: source-line
      status: justified
      reason: s2LoadMaskEnd = (1<<(loadEnd-loadStart+1))-1 (RTL 9333/10009/10688); every legal load size has length>=1 so bit0
        is structurally 1 after any accepted S0/S1 update and no legal query can clear it; only uninitialized random init (FWD-INIT-OPEN,
        not contract) could toggle it
    - metric: toggle
      build: 4b38ad959b62637d7afff87fb24fd28d2e0f266a9cb4098aee00b5d1274ffb82
      source: /home/piyan/XS/workspace/output/task-000037/workspace/ut_project/dut/ForwardModule/ForwardModule.sv
      line: 2013
      group:
        scope: source-line
      status: justified
      reason: s1AgeMaskLow = deqMask & s0ForwardMask & {64{differentFlag}} (RTL 8824/9500/10179), with deqMask/forwardMask =
        (1<<6bit_value)-1 (RTL 2541-2543) so bit63 is structurally 0 after every accepted S0 update; uninitialized random init
        (FWD-INIT-OPEN) is not contract
    - metric: toggle
      build: 4b38ad959b62637d7afff87fb24fd28d2e0f266a9cb4098aee00b5d1274ffb82
      source: /home/piyan/XS/workspace/output/task-000037/workspace/ut_project/dut/ForwardModule/ForwardModule.sv
      line: 4101
      group:
        scope: source-line
      status: justified
      reason: s1CanForwardLow = s1AgeMaskLow & s1OverlapMask & s1VaddrMatchVec (RTL 4101/6098/8095); AgeMaskLow bit63 is structurally
        0 from (1<<6bit_value)-1 masks (RTL 2541-2543,8824/9500/10179), so bit63 can never be set by legal stimulus
    - metric: toggle
      build: 4b38ad959b62637d7afff87fb24fd28d2e0f266a9cb4098aee00b5d1274ffb82
      source: /home/piyan/XS/workspace/output/task-000037/workspace/ut_project/dut/ForwardModule/ForwardModule.sv
      line: 4254
      group:
        scope: source-line
      status: justified
      reason: 's1SelectLowOH is the bit-reversed one-hot encoder of s1CanForwardLow (RTL 4254-4443/6251-6440/8248-8437: candidate
        slot k maps to bit 63-k, verified by mask network and low-segment sweep); bit0 corresponds to slot63 whose s1CanForwardLow[63]
        is structurally 0, so bit0 can never be set by legal stimulus'
    - metric: toggle
      build: 4b38ad959b62637d7afff87fb24fd28d2e0f266a9cb4098aee00b5d1274ffb82
      source: /home/piyan/XS/workspace/output/task-000037/workspace/ut_project/dut/ForwardModule/ForwardModule.sv
      line: 8095
      group:
        scope: source-line
      status: justified
      reason: s1CanForwardLow = s1AgeMaskLow & s1OverlapMask & s1VaddrMatchVec (RTL 4101/6098/8095); AgeMaskLow bit63 is structurally
        0 from (1<<6bit_value)-1 masks (RTL 2541-2543,8824/9500/10179), so bit63 can never be set by legal stimulus
    - metric: toggle
      build: 4b38ad959b62637d7afff87fb24fd28d2e0f266a9cb4098aee00b5d1274ffb82
      source: /home/piyan/XS/workspace/output/task-000037/workspace/ut_project/dut/ForwardModule/ForwardModule.sv
      line: 8248
      group:
        scope: source-line
      status: justified
      reason: 's1SelectLowOH is the bit-reversed one-hot encoder of s1CanForwardLow (RTL 4254-4443/6251-6440/8248-8437: candidate
        slot k maps to bit 63-k, verified by mask network and low-segment sweep); bit0 corresponds to slot63 whose s1CanForwardLow[63]
        is structurally 0, so bit0 can never be set by legal stimulus'
  review:
    run: results/20261226T014716Z-cea205eb
    source: ut_project/docs/spec/verification/ForwardModule.md
    observation: |-
      对当前源码、规格、静态审查、真实全量回执与覆盖产物逐项核对：实际核对来源包括 ut_project/docs/spec/design/ForwardModule.md、ut_project/docs/spec/verification/ForwardModule.md、ut_project/docs/reviews/ForwardModule-static-review.md、ut_project/docs/bugs/open/BUG-001-CASE-001-跨页长进位误报matchInvalid/report.md、当前全量 receipt.json/manifest.json/cases.json/functional-coverage.json、results/case-reviews 下 BUG-001 original.json，以及 ut_project/tests、env、checker.py、transactions.py、coverage.py、conftest.py。当前有效签名全量为 results/20261226T014716Z-cea205eb（full_selection=true，seed 959320，43 个节点：39 PASS / 3 UNCERTAIN / 1 FAIL；native build 4b38ad959b62637d7afff87fb24fd28d2e0f266a9cb4098aee00b5d1274ffb82；33 个使用 native_dut fixture 的节点 declared_native_seed=959320，10 个纯单元 selftest 无 native DUT）。核对 ut_project/tests/test_scenario_templates.py、tests/test_basic_api.py、tests/test_env_selftest.py、checker.py、conftest.py、coverage.py、transactions.py、env 下 6 个实现文件、pytest.ini、toffee.toml、workspace.json、docs/spec/design/ForwardModule.md 与 docs/spec/verification/ForwardModule.md 的当前 SHA-256 均与回执 source_after 完全一致；RTL 与原生构建输入未变化，因此复用该全量而不重跑。
      Audit 结果：UTProject(action="audit", phase="groups")=ok、phase="checkpoints"=ok、phase="refine"=ok、phase="random"=ok、phase="line_coverage"=ok（line 2033/2035 effective 100%，2 条 wrapper 终止行 justified；branch 12/12 effective 100%；toggle 36307/36314 effective 100%，7 个结构常量 toggle 点 justified；无未审零点或 gap）、phase="static"=ok；无输入文档（inspect documents={}，document_mode=derive），未伪造 line_map。
      需求/场景/实现对账：design 规格 13 个 behavior_groups、26 条 requirements（23 inferred / 3 open / 0 confirmed）与 26 个 checkpoints 全部有归属；verification 规格 28 个场景（25 active、2 deferred、1 out-of-domain）与 45 条 behavior_matrix 记录；25 个 active 场景全部带 @pytest.mark.scenario 标签并在当前全量中有真实 call 阶段节点。22 个 active 场景全 PASS；S-SIZE-DOMAIN 为 sizes 0..3 PASS + sizes 4..7 inferred UNCERTAIN；S-CROSS-16B 为 test_s_cross_16b 与 test_s_cross_16b_full_bank_next16b_sweep PASS + test_s_cross_16b_page_boundary_no_carry FAIL；S-CBO-ZERO 与 S-CBO-OTHER 为 inferred UNCERTAIN。3 个 UNCERTAIN 与 1 个 FAIL 均保持原判，未放宽断言。
      静态候选：docs/reviews/ForwardModule-static-review.md 的 7 个候选（S-PADDR-NEXT16-CARRY、S-DATAINVALID-HIGH-FLAG-LIVE-DEQ、S-DATAINVALID-LOW-FLAG-UPPER、S-FULLOVERLAP-NEXT16-COORD、S-CBO-SAMELINE-OVERLAP、S-LOAD-CROSS16-TRUNC、S-CBO-ZERO-RAW-DATA）均为 unconfirmed；S-PADDR-NEXT16-CARRY 有当前 FAIL 节点与端口波形观测，但因 FWD-CROSS-16B 仍为 inferred 不能升级 rtl；其余 6 个缺可区分样本或独立输入合同，下一实验见静态审查“后续实验”第 1-5 条。
      功能覆盖重查：当前全量 functional-coverage.json coverage=100.0、covered=true，21/21 groups goal_met=true、items_goal_met=true，无 goal_met=false、无 illegal_hits、无缺失报告；直接组与派生组保持既有 sampling_backend/collection_complete 核对结论，未删 bin、未降 goal/ignore。
      自动汇总与分类核对：初次调用 UTProject(action="audit", phase="final") 与 phase="comprehensive" 返回 ok=false、error_code=UT_ARTIFACT_INVALID、error="Classify failing nodes in docs/bugs/open: ['tests/test_scenario_templates.py::test_s_cross_16b_page_boundary_no_carry']"；核对确认既有 open 报告 docs/bugs/open/BUG-001-CASE-001-跨页长进位误报matchInvalid/report.md 绑定原运行 results/20261225T183442Z-88da9cc8（issue.run=旧 run、classification=unconfirmed、requirement=FWD-CROSS-16B），不能改绑原 run 且既有原件保持未修改。为对账当前全量失败节点，按 guide_doc/ut_results.md 使用 UTProject(action="export_case") 新增当前全量报告 docs/bugs/open/BUG-001-CASE-002-跨页长进位误报matchInvalid-当前全量复现/report.md（绑定 results/20261226T014716Z-cea205eb，nodeids 仅 test_s_cross_16b_page_boundary_no_carry，classification=unconfirmed，requirement=FWD-CROSS-16B，含同 run WaveInfo 波形 results/20261226T014716Z-cea205eb/waveforms/main/dut-14.fst t=17 信号取值与分析），保留 BUG-001-CASE-001 原样。随后重查 phase="comprehensive"=ok，phase="final" 仅报 "Missing or stale docs/delivery-summary.json; call UTProject(action='summary') for the current run"（属于后续 summary 阶段交付汇总，本阶段未改生成统计）。Check 已通过（phase=review）；真实 FAIL 与 inferred requirement 状态保留，未删除、未降目标、未放宽断言。
    next_action: 仍需外部确认的残余：FWD-ENCODING-OPEN（请用户提供 MemCommon.scala 或确认 MemorySize 4~7 与 CboType zero 权威编码，关闭 test_s_size_domain_sizes_4_to_7_inferred、test_s_cbo_zero、test_s_cbo_other 的 inferred UNCERTAIN）、FWD-INIT-OPEN（确认无 reset 上电/初始化约定）、FWD-SCOPE-OPEN（确认交付门槛、基线身份 4dc7ad7b... 与上层承接）。BUG-001（tests/test_scenario_templates.py::test_s_cross_16b_page_boundary_no_carry）保留真实 FAIL：FWD-CROSS-16B 仍为 inferred，不能升级 rtl；请设计/需求负责人确认 4KB 页 tag/next-16B 不跨页规则并提供独立来源，设计侧核实 ForwardModule.sv#1377 候选后复跑原节点与同页 test_s_cross_16b 相邻对照。其余 6 个静态候选保持 unconfirmed，按静态审查后续实验先确认身份/覆盖/编码/合法域合同再构造最小合法定向用例。当前全量失败节点已通过新增 BUG-001-CASE-002 绑定当前 run 完成分类（原 CASE-001 未改绑/未覆盖）；后续 summary 阶段需调用 UTProject(action="summary") 生成 docs/delivery-summary.json 并重核 audit final。
```
