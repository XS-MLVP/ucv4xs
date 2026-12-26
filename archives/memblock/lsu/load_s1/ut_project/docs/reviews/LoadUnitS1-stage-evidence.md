
# LoadUnitS1 分阶段复核证据

## 来源与范围

本文件记录当前 Full selection 真实运行后的 refine_tests 复核。功能覆盖来自当前签名全量
`results/20261226T055226Z-1d3abcca` 的 `functional-coverage.json`，全部 15 个正式组达到
100%；仍保持未证明的 open/deferred/gap 范围不被改写为通过。本轮输入为 derive 模式且
requirements 均为 inferred/open，未取得设计负责人签核的独立来源。

```yaml
kind: stage_evidence
dut: LoadUnitS1
reviews:
  refine_tests:
    run: results/20261226T055226Z-1d3abcca
    source: ut_project/docs/spec/verification/LoadUnitS1.md#覆盖目标与一致性约定
    observation: >-
      当前全量共 43 个真实 DUT 用例全部 PASS、0 FAIL/ERROR/UNCERTAIN，functional coverage
      100.0%（上一全量 93.76575276575277%）。新增 tests/test_functional_coverage_refine.py
      8 个合法 CycleRequest 用例并补 model.py 的独立 expected_active_cycle 与显式 basis=open
      观测 helper，补齐 G-TLB.pbmt(one/two)、G-SPECIAL.special_mode(1)、
      G-TLBREQKILL.tlb_fast_miss(1)/special_mode(1)、G-NUKE 的 any_nuke_valid(1)、
      sta0_match_type(mt1/mt2/mt3)、cause_11(1)、fast_replay_nuke_first(1)、
      G-META.is_mmio_replay(1) 与 bank_offset(4/7/8/10/11/13/14/15)、
      G-PREF.entrance_65(01/10/11)、pft_type(01)、prefetch_train_hint(1)。逐场景复核：
      活跃场景断言均经独立 model.py 公式逐拍比较，新增用例经 env.offer/cycle 的 checker
      比较全部导出字段并核对 uid 义务账本；每例末尾 drain 2 拍、finish 确认
      offered=accepted=completed、cancelled=0、outstanding=()，空拍 kill=1 与
      dataPathMeta_valid=0 按 expected_idle_cycle 核对。open 组（S1-SPECIAL、
      S1-TLBREQKILL、S1-NUKE-CAUSE/FAST）仅以合法输入观测并命中覆盖 bin，helper 文档与
      测试注释明确 basis=open 且不授予正确性信用；deferred/gap 项（SC-TLB-TRACE-RTL、
      SC-TRIG-UNKNOWN、SC-TRIG-VEC-PORT、SC-BP-ACTION、SC-KILLPATH-FWDKILL、SC-TAIL-META-GAP、
      SC-REPLAY-BP、SC-PERF-WIDTH、SC-LEGAL-DOMAIN、SC-LEGAL-READY）与观察缺口 OBS-* 仍未验证，
      无独立合同前不得关闭。
    next_action: >-
      以当前全量作为 refine_tests 复核基线；后续原生覆盖阶段按 CoverageInfo 逐零点处置。
      S1-BP、S1-SPECIAL、S1-TLBREQKILL、S1-NUKE-CAUSE、S1-NUKE-FAST、S1-LEGAL 需设计负责人
      提供权威动作集合/比较字段/扩展项/查询槽范围/合法域后升级依据并补定向独立 oracle；
      当前不宣称这些需求通过，也不把报告交付等同于硬件验收。
  random:
    source: ut_project/docs/spec/verification/LoadUnitS1.md#场景与独立判据
    observation: 逐场景核对随机是否增加输入/历史/组合空间：14 个高维或带历史状态场景新增 @pytest.mark.random 真实 DUT 节点（tests/test_random_scenarios.py），经 RunToffee
      精确节点 seed=101284 定向运行 14/14 PASS（results/20261226T060426Z-9aefbbb8）；fixture 通过 --toffee-ut-seed 取得请求种子并声明 user_properties
      toffee_ut_seed，native_dut 以 +verilator+seed+101284 构造。随机用例仅使用合法域约束输入，逐拍经独立 model.py（expected_active_cycle/expected_tail/expected_control_cycle/expected_perf）比较导出字段，末尾
      drain 2 拍并 finish 结清 uid 义务；open/deferred/gap 与 out-of-domain 场景未强行构造随机，均给出具体 reason。
    next_action: 在后续全量发布后按当前全量回执复核这些随机节点与声明 seed；open/deferred/gap 项仍保持未证明，需设计负责人/父层提供独立合同或端口后再评估随机适用性。
    strategies:
    - scenario: SC-KILL-BOUNDARY
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_kill_boundary_sequence
    - scenario: SC-REDIR-PIPE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_redirect_pipeline_sequence
    - scenario: SC-TLB-MERGE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_tlb_merge_fields
    - scenario: SC-EXC-FLAGS
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_exception_flags_and_tail_subset
    - scenario: SC-TRIG-SCALAR
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_trigger_scalar_matches
    - scenario: SC-TRIG-VECTOR
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_trigger_vector_matches
    - scenario: SC-TRIG-CHAIN
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_trigger_chain_combinations
    - scenario: SC-TAIL-ADDR-MASK
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_tail_address_mask
    - scenario: SC-TAIL-PASS
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_tail_passthrough_fields
    - scenario: SC-META
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_meta_mapping
    - scenario: SC-PREF
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_prefetch_encoding_combinations
    - scenario: SC-PIPEOUT-PASS
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_pipeout_passthrough_fields
    - scenario: SC-REG
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_valid_idle_kill_register_timing
    - scenario: SC-PERF
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_perf_shift_sequence
    - scenario: SC-KILL-REDIR
      status: not-applicable
      reason: kill 公式与当前 redirect 取消是有限布尔匹配组合；定向 SC-KILL-REDIR 覆盖当前拍取消，随机匹配历史由 SC-KILL-BOUNDARY 随机用例覆盖，单独随机不增加新行为域。
    - scenario: SC-PADDR-SELECT
      status: not-applicable
      reason: noQuery×bypass.valid×tlbResp.valid 仅 8 种控制组合和四个地址源；定向用例已枚举控制选择与区分性地址，随机地址值不增加选择语义。
    - scenario: SC-KILLPATH-COMB
      status: not-applicable
      reason: kill/tlbMiss/tlbException 为小规模布尔组合；定向用例逐条件、组合与空拍枚举，随机抽取不增加判据空间。
    - scenario: SC-REPLAY
      status: not-applicable
      reason: shouldFastReplay 在 bp=0 下是 inject_valid/ready/tlbMiss/tlbException 的有限布尔式；定向 SC-REPLAY 逐项真/假与 valid=0 保持，随机不增加新条件。
    - scenario: SC-RESET
      status: not-applicable
      reason: 异步复位只涉及 valid 控制位清零与已写 payload 保持的确定时序；定向 SC-RESET 已覆盖置起/保持/释放/首次写，随机数值不增加复位状态转移。
    - scenario: SC-TLB-TRACE-RTL
      status: not-applicable
      reason: gap：生成顶层无 tracertlInfo/memoryAddrPA 端口（OBS-TRACERTL），无合法激励入口与独立预期，不能构造随机测试。
    - scenario: SC-TRIG-UNKNOWN
      status: not-applicable
      reason: gap：matchType=1 与非法 chain 的合法域/producer 可达性及独立 oracle 未确认（S1-LEGAL/S1-TRIG），随机不能替代缺失判据。
    - scenario: SC-TRIG-VEC-PORT
      status: not-applicable
      reason: gap：生成端口无 vecBaseVaddr/vecVaddrOffset/vecTriggerMask/triggerVaddr/triggerMask（OBS-VEC），不可激励或观察。
    - scenario: SC-BP-ACTION
      status: not-applicable
      reason: gap：文档与 RTL 对 triggerAction 动作集合冲突且缺 TriggerAction.isBreakpoint 定义（S1-BP），无独立 expected，不能随机采样。
    - scenario: SC-KILLPATH-FWDKILL
      status: not-applicable
      reason: gap：生成顶层无 mshrForwardKill/tldForwardKill 输出端口（OBS-FWDKILL），不可观察。
    - scenario: SC-SPECIAL-REPLAY
      status: not-applicable
      reason: gap：比较字段 robIdx/robHeadPtr 与源码/RTL lqIdx/lqHeadPtr 冲突且无 robHeadPtr 端口（S1-SPECIAL），无独立 oracle。
    - scenario: SC-TLBREQKILL-EXT
      status: not-applicable
      reason: gap：软件预取/fastMiss 抑制扩展项权威性与 AccessType.isSwPrefetch 编码未确认（S1-TLBREQKILL），无独立 expected。
    - scenario: SC-TAIL-META-GAP
      status: not-applicable
      reason: gap：生成 tail 端口缺 entrance/size/align/unalignHead/noQuery/readWholeBank 字段（OBS-TAIL-META），不可观察。
    - scenario: SC-REPLAY-BP
      status: not-applicable
      reason: gap：shouldFastReplay 的 bp 项依赖 open 的 S1-BP 定义，无独立 oracle，随机不能作为功能反例。
    - scenario: SC-NUKE-CAUSE-MATCH
      status: not-applicable
      reason: gap：查询槽范围与 S2Head matchType 规则在文档/源码/RTL 冲突且缺独立定义（S1-NUKE-CAUSE/OBS-S2NUKE-MT），无独立 expected。
    - scenario: SC-NUKE-FAST-MATCH
      status: not-applicable
      reason: gap：nuke 查询槽范围（是否含 S2Head）权威性未确认（S1-NUKE-FAST），无独立 oracle。
    - scenario: SC-PERF-WIDTH
      status: not-applicable
      reason: gap：generatePerfEvent 6 位计数语义未确认（OBS-PERF），只能验证两拍脉冲；随机不增加已确认的计数语义。
    - scenario: SC-LEGAL-DOMAIN
      status: not-applicable
      reason: gap：合法输入合同、源码断言强制性与未知编码可达性未确认（S1-LEGAL），随机生成不能替代合法域定义或独立判据。
    - scenario: SC-LEGAL-READY
      status: not-applicable
      reason: out-of-domain：生成顶层无 ready/io.kill/mshr/tld forward kill 端口（OBS-READY/OBS-KILL-IN/OBS-FWDKILL），由父层/S0/S2 承接。
  line_coverage:
    run: results/20261226T061458Z-ddfad379
    source: ut_project/docs/spec/design/LoadUnitS1.md#S1-TAIL
    observation: 已用 CoverageInfo 核对当前全量 results/20261226T061458Z-ddfad379 的 line/branch/toggle 实际计数与全部 22 个剩余零点：line 152/154（2
      个零点为生成 wrapper 的 $finish DPI 辅助函数，非 DUT 功能路径）；branch 10/10；toggle 5292/5312（20 个零点为 S1-TAIL/S1-PERF 公式规定恒 0 的位）。新增 tests/test_native_coverage_toggle.py
      的 2 个合法真实 DUT 用例经定向 results/20261226T061402Z-9c7b5041 核对：branch L697 else 新命中，343 个输入 toggle 零点全部新命中；当前全量 59 PASS、0 FAIL。
    next_action: 保留上述有独立公式/生成 wrapper 依据的 justified 处置；若后续 RTL、构建配置或测试输入变化，按新全量重新核对常量位与生成 wrapper 内容。
    uncovered:
    - metric: line
      build: 78d78550313fd779b9c2d9b1f66b2ee6a4c533dba6806eeaab2bae265cf7c007
      source: /home/piyan/XS/workspace/output/task-000044/workspace/ut_project/dut/LoadUnitS1/LoadUnitS1_top.sv
      line: 555
      status: justified
      reason: 生成的测试台 wrapper ut_project/dut/LoadUnitS1/LoadUnitS1_top.sv L549-L557 的 DPI-C $finish 辅助函数 finish_NGGsymwBxDb（L555-L556
        为其函数体）不被 DUT RTL 或任何测试事务调用；conftest.py 的 native_dut fixture 以 dut.Finish() 收尾而非 $finish，故该物理行在仿真中不可达且不属于 DUT 功能行为。
    - metric: line
      build: 78d78550313fd779b9c2d9b1f66b2ee6a4c533dba6806eeaab2bae265cf7c007
      source: /home/piyan/XS/workspace/output/task-000044/workspace/ut_project/dut/LoadUnitS1/LoadUnitS1_top.sv
      line: 556
      status: justified
      reason: 生成的测试台 wrapper ut_project/dut/LoadUnitS1/LoadUnitS1_top.sv L549-L557 的 DPI-C $finish 辅助函数 finish_NGGsymwBxDb（L555-L556
        为其函数体）不被 DUT RTL 或任何测试事务调用；conftest.py 的 native_dut fixture 以 dut.Finish() 收尾而非 $finish，故该物理行在仿真中不可达且不属于 DUT 功能行为。
    - metric: toggle
      build: 78d78550313fd779b9c2d9b1f66b2ee6a4c533dba6806eeaab2bae265cf7c007
      source: /home/piyan/XS/workspace/output/task-000044/workspace/ut_project/dut/LoadUnitS1/LoadUnitS1.sv
      line: 229
      group:
        scope: source-line
      status: justified
      reason: S1-TAIL 公式规定 io_unalignTail_bits_vaddr/fullva 低 4 位恒 0（{...,4'h0}）且 mask 经 &16'h7FFF 使 bit15 恒 0（RTL L866-868）；本范围
        6 个零点 vaddr[0,2]、fullva[1,2,3]、mask[15] 均落在这些常量位，任何合法输入都不能翻转。
    - metric: toggle
      build: 78d78550313fd779b9c2d9b1f66b2ee6a4c533dba6806eeaab2bae265cf7c007
      source: /home/piyan/XS/workspace/output/task-000044/workspace/ut_project/dut/LoadUnitS1/LoadUnitS1.sv
      line: 230
      group:
        scope: source-line
      status: justified
      reason: S1-TAIL 公式规定 io_unalignTail_bits_vaddr/fullva 低 4 位恒 0（{...,4'h0}）且 mask 经 &16'h7FFF 使 bit15 恒 0（RTL L866-868）；本范围
        6 个零点 vaddr[0,2]、fullva[1,2,3]、mask[15] 均落在这些常量位，任何合法输入都不能翻转。
    - metric: toggle
      build: 78d78550313fd779b9c2d9b1f66b2ee6a4c533dba6806eeaab2bae265cf7c007
      source: /home/piyan/XS/workspace/output/task-000044/workspace/ut_project/dut/LoadUnitS1/LoadUnitS1.sv
      line: 231
      group:
        scope: source-line
      status: justified
      reason: S1-TAIL 公式规定 io_unalignTail_bits_vaddr/fullva 低 4 位恒 0（{...,4'h0}）且 mask 经 &16'h7FFF 使 bit15 恒 0（RTL L866-868）；本范围
        6 个零点 vaddr[0,2]、fullva[1,2,3]、mask[15] 均落在这些常量位，任何合法输入都不能翻转。
    - metric: toggle
      build: 78d78550313fd779b9c2d9b1f66b2ee6a4c533dba6806eeaab2bae265cf7c007
      source: /home/piyan/XS/workspace/output/task-000044/workspace/ut_project/dut/LoadUnitS1/LoadUnitS1.sv
      line: 312
      group:
        scope: source-line
      status: justified
      reason: S1-PERF 规定 io_perf_0_value/io_perf_1_value = {5'h0, Reg2(...)}，bits[5:1] 恒 0（RTL L879-880；OBS-PERF 说明仅 bit0 为两拍延迟脉冲）；本范围
        4 个零点 perf_0[1,5]、perf_1[4,5] 均为常量 0 位，任何输入都不能翻转。
    - metric: toggle
      build: 78d78550313fd779b9c2d9b1f66b2ee6a4c533dba6806eeaab2bae265cf7c007
      source: /home/piyan/XS/workspace/output/task-000044/workspace/ut_project/dut/LoadUnitS1/LoadUnitS1.sv
      line: 313
      group:
        scope: source-line
      status: justified
      reason: S1-PERF 规定 io_perf_0_value/io_perf_1_value = {5'h0, Reg2(...)}，bits[5:1] 恒 0（RTL L879-880；OBS-PERF 说明仅 bit0 为两拍延迟脉冲）；本范围
        4 个零点 perf_0[1,5]、perf_1[4,5] 均为常量 0 位，任何输入都不能翻转。
    - metric: toggle
      build: 78d78550313fd779b9c2d9b1f66b2ee6a4c533dba6806eeaab2bae265cf7c007
      source: /home/piyan/XS/workspace/output/task-000044/workspace/ut_project/dut/LoadUnitS1/LoadUnitS1_top.sv
      line: 186
      group:
        scope: source-line
      status: justified
      reason: S1-TAIL 公式规定 io_unalignTail_bits_vaddr/fullva 低 4 位恒 0（{...,4'h0}）且 mask 经 &16'h7FFF 使 bit15 恒 0（RTL L866-868）；本范围
        6 个零点 vaddr[0,2]、fullva[1,2,3]、mask[15] 均落在这些常量位，任何合法输入都不能翻转。
    - metric: toggle
      build: 78d78550313fd779b9c2d9b1f66b2ee6a4c533dba6806eeaab2bae265cf7c007
      source: /home/piyan/XS/workspace/output/task-000044/workspace/ut_project/dut/LoadUnitS1/LoadUnitS1_top.sv
      line: 187
      group:
        scope: source-line
      status: justified
      reason: S1-TAIL 公式规定 io_unalignTail_bits_vaddr/fullva 低 4 位恒 0（{...,4'h0}）且 mask 经 &16'h7FFF 使 bit15 恒 0（RTL L866-868）；本范围
        6 个零点 vaddr[0,2]、fullva[1,2,3]、mask[15] 均落在这些常量位，任何合法输入都不能翻转。
    - metric: toggle
      build: 78d78550313fd779b9c2d9b1f66b2ee6a4c533dba6806eeaab2bae265cf7c007
      source: /home/piyan/XS/workspace/output/task-000044/workspace/ut_project/dut/LoadUnitS1/LoadUnitS1_top.sv
      line: 188
      group:
        scope: source-line
      status: justified
      reason: S1-TAIL 公式规定 io_unalignTail_bits_vaddr/fullva 低 4 位恒 0（{...,4'h0}）且 mask 经 &16'h7FFF 使 bit15 恒 0（RTL L866-868）；本范围
        6 个零点 vaddr[0,2]、fullva[1,2,3]、mask[15] 均落在这些常量位，任何合法输入都不能翻转。
    - metric: toggle
      build: 78d78550313fd779b9c2d9b1f66b2ee6a4c533dba6806eeaab2bae265cf7c007
      source: /home/piyan/XS/workspace/output/task-000044/workspace/ut_project/dut/LoadUnitS1/LoadUnitS1_top.sv
      line: 269
      group:
        scope: source-line
      status: justified
      reason: S1-PERF 规定 io_perf_0_value/io_perf_1_value = {5'h0, Reg2(...)}，bits[5:1] 恒 0（RTL L879-880；OBS-PERF 说明仅 bit0 为两拍延迟脉冲）；本范围
        4 个零点 perf_0[1,5]、perf_1[4,5] 均为常量 0 位，任何输入都不能翻转。
    - metric: toggle
      build: 78d78550313fd779b9c2d9b1f66b2ee6a4c533dba6806eeaab2bae265cf7c007
      source: /home/piyan/XS/workspace/output/task-000044/workspace/ut_project/dut/LoadUnitS1/LoadUnitS1_top.sv
      line: 270
      group:
        scope: source-line
      status: justified
      reason: S1-PERF 规定 io_perf_0_value/io_perf_1_value = {5'h0, Reg2(...)}，bits[5:1] 恒 0（RTL L879-880；OBS-PERF 说明仅 bit0 为两拍延迟脉冲）；本范围
        4 个零点 perf_0[1,5]、perf_1[4,5] 均为常量 0 位，任何输入都不能翻转。
  review:
    run: results/20261226T061458Z-ddfad379
    source: ut_project/docs/spec/verification/LoadUnitS1.md#覆盖目标与一致性约定
    observation: >-
      按当前签名全量 results/20261226T061458Z-ddfad379（seed 101284，full_selection=true，receipt
      记录 seed=101284，manifest 记录 59 PASS、0 FAIL/ERROR/UNCERTAIN、coverage_complete=true、
      functional_groups=15）综合复核：(1) 依次实际调用 UTProject(action="audit", phase="groups")、
      phase="checkpoints"、phase="refine"、phase="random" 均返回 ok=true（阶段说明注明仅为结构证据，
      不代替行为判据）；(2) 当前全量 functional-coverage.json 顶层 coverage=100.0、covered=true，
      无 goal_met=false/covered=false/has_illegal=true，15 个正式组全部达到 100% 功能覆盖目标；
      (3) CoverageInfo(run="results/20261226T061458Z-ddfad379") 实际计数 line 152/154 原始 98.70%、
      2 个 justified 后有效 100%，branch 10/10=100%，toggle 5292/5312 原始 99.62%、20 个 justified
      后有效 100%，review.state=complete、gaps=0、unreviewed=0，与 line_coverage 条目引用的当前 run
      及逐项处置一致；(4) 14 个 @pytest.mark.random 真实 DUT 节点（tests/test_random_scenarios.py）
      均在当前全量 59 个已收集节点内并由 manifest 计为 PASS，receipt seed=101284 与 random 条目
      strategies 的实测节点及请求种子对账一致；(5) 需求与场景对账：design 规格 15 behavior_groups、
      22 requirements，verification 规格行为族×结果域矩阵、33 个场景（19 active、13 deferred/gap、
      1 out-of-domain 对应 SC-LEGAL-READY）与覆盖组一致；全部 requirements 保持 inferred/open
      （derive 模式 documents 为空、无设计负责人独立签核），active 场景由独立 model.py 计算 expected
      并在每拍比较全部导出字段、末尾 drain 2 拍 finish 结清 uid 义务；S1-BP、S1-SPECIAL、
      S1-TLBREQKILL、S1-NUKE-CAUSE、S1-NUKE-FAST、S1-LEGAL 仍 open，SC-TLB-TRACE-RTL、
      SC-TRIG-UNKNOWN、SC-TRIG-VEC-PORT、SC-BP-ACTION、SC-KILLPATH-FWDKILL、SC-SPECIAL-REPLAY、
      SC-TLBREQKILL-EXT、SC-TAIL-META-GAP、SC-REPLAY-BP、SC-NUKE-CAUSE-MATCH、SC-NUKE-FAST-MATCH、
      SC-PERF-WIDTH、SC-LEGAL-DOMAIN 与 OBS-* 观察缺口仍未验证；(6) 静态复核 16 个候选为
      10 unconfirmed + 6 out-of-domain，0 ruled-out、0 rtl，当前全量无 FAIL 节点、无 open CASE；
      (7) 前序 refine_tests 复核（原 43 用例全量 results/20261226T055226Z-1d3abcca）的节点在当前
      全量中全部保留并通过，line_coverage 条目已绑定当前 run，random 条目按当前节点与 seed 对账，
      无需为本次审阅重跑仿真。
    next_action: >-
      保留当前签名全量 results/20261226T061458Z-ddfad379 作为本阶段与交付基线；S1-BP、S1-SPECIAL、
      S1-TLBREQKILL、S1-NUKE-CAUSE、S1-NUKE-FAST、S1-LEGAL、全部 deferred/gap 场景与 OBS-* 观察
      缺口须由设计负责人/父层/S0/S2/ROB/CSR/TLB/性能消费者提供权威合同、端口或定义后升级 basis，
      再补定向独立 oracle 与对比实验；确认前不宣称这些需求通过，也不把报告交付等同于硬件验收。
      仅文档修订或更新引用时复用已发布回执；RTL、测试、模型或构建输入变化时按影响重新执行。
```

## 当前全量与新增用例

当前完整运行 `results/20261226T055226Z-1d3abcca`（seed 101284，full_selection=true）：
43 个用例 PASS，0 个失败；`coverage_reports.functional` 显示所有正式组 100.0%。
上一全量 `results/20261226T054225Z-9087046c` 的 6 个未达标组已由下列真实 DUT 用例补齐：
`G-TLB`、`G-SPECIAL`、`G-TLBREQKILL`、`G-NUKE`、`G-META`、`G-PREF`。
新增用例位于 `ut_project/tests/test_functional_coverage_refine.py`；独立判据位于
`ut_project/model.py` 的 `expected_active_cycle` 与两个 basis=open observation helper。
所有新增用例在 `results/20261226T055201Z-cc00a157` 定向执行 8/8 PASS 后合批发布全量。


## 原生行/分支/翻转覆盖复核（阶段 18）

当前签名全量 `results/20261226T061458Z-ddfad379`（seed 101284，full_selection=true，59 PASS、0 FAIL、0 UNCERTAIN；build `78d78550313fd779b9c2d9b1f66b2ee6a4c533dba6806eeaab2bae265cf7c007`）的实际原生计数：

| 指标 | 采集 | 命中 | 原始覆盖 | 阈值 | justified | 有效覆盖 | 状态 |
|---|---|---|---|---|---|---|---|
| line | 154 | 152 | 98.70% | 99% | 2 | 100% | met |
| branch | 10 | 10 | 100% | 99% | 0 | 100% | met |
| toggle | 5312 | 5292 | 99.62% | 90% | 20 | 100% | met |

### 本轮新增与定向证据

- 新增 `ut_project/tests/test_native_coverage_toggle.py` 两个合法真实 DUT 用例：
  - `test_native_toggle_trigger_lq_nuke_inputs`（SC-TRIG-CHAIN / SC-NUKE-CAUSE-MATCH / SC-NUKE-FAST-MATCH）：复位后先以合法 active minimal noQuery 周期驱动 CSR trigger 全 1（select=1/debugMode=1 使各槽不命中）、lqHeadPtr 全 1（specialMode=0）与四槽 nuke 查询输入全 1（pipeIn.mask=0、storeSetHit=0），再驱动全 0；每拍经 `model.expected_active_cycle` 独立比较导出字段，两种候选 nuke 槽范围解释均得 cause_11=0/fastReplayNukeFirst=0；drain 2 拍后 finish 结清 2 offered=accepted=completed。
  - `test_native_reset_init_else_branch`（SC-RESET）：首次求值以 reset=0 推进一拍（覆盖 ENABLE_INITIAL_REG_ 初始块 `if(reset)` else 臂，LoadUnitS1.sv L697），随后异步复位并运行一个最小合法事务，drain 2 拍 finish 结清 1 offered=completed。
- 定向运行 `results/20261226T061402Z-9c7b5041`（seed 101284）：2/2 PASS。`CoverageInfo(view="delta", run=...)` 核对：branch L697 else `new_hits=1`；toggle 输入位 `new_hits=343`（LoadUnitS1.sv 166 + LoadUnitS1_top.sv 166 + MemTrigger.sv 11）；line L555-556 仍为 0；剩余 20 个 toggle 零点均为结构性常量位。

### reached / checked / 独立 oracle / 完成义务

- reached：上述 343 个输入端口 toggle 位与 branch L697 else 已被真实 DUT 周期驱动并采样；line L555-556 与 20 个常量 toggle 位不可由合法输入到达（理由见 `line_coverage.uncovered`）。
- checked：两个新增用例每个周期均由 `env.offer` 经 checker 比较 expected 映射中的导出端口；独立 expected 来自 `model.py`（inferred 候选公式，不读取 DUT 内部/输出）。
- 独立 oracle：S1-KILL/S1-TAIL/S1-PERF/S1-TRIG 等公式来自 `docs/spec/design/LoadUnitS1.md` 的候选规格（inferred，无设计负责人签核）；本轮未升级为 confirmed。
- 完成义务：每例末尾 drain 2 拍并 `env.finish()` 断言 offered=accepted=completed、cancelled=0、outstanding=()。
- 定向与全量对账：新增用例已合入当前全量；当前全量 59 个用例全部 PASS，无新增失败，旧 57 个用例未退化；branch 由 9/10 提升到 10/10，toggle 由 4949/5312 提升到 5292/5312。

### 残余与未证明范围

- 覆盖处置不改变功能结论：S1-BP、S1-SPECIAL、S1-TLBREQKILL、S1-NUKE-CAUSE、S1-NUKE-FAST、S1-LEGAL 仍为 open/inferred，deferred/gap 场景与 OBS-* 观察缺口仍未验证，需设计负责人/父层提供权威合同或端口后升级依据。
- 2 个 line 零点与 20 个 toggle 零点按 `justified` 登记（生成 wrapper $finish 辅助函数、S1-TAIL/S1-PERF 常量位），原始计数与百分比未修改。
- 本阶段结论仅说明当前全量的原生覆盖审阅完成且阈值达标，不表示硬件功能验收通过；完整运行仍为 INCOMPLETE（未确认需求）。
