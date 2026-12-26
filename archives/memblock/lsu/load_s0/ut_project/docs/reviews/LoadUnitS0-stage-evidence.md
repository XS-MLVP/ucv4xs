
# LoadUnitS0 stage_evidence

```yaml
kind: stage_evidence
dut: "LoadUnitS0"
reviews:
  review:
    run: results/20261226T062350Z-424f4bf2
    source: ut_project/docs/spec/verification/LoadUnitS0.md#9-退出约定
    observation: >-
      已按全量范围对账当前签名全量 results/20261226T062350Z-424f4bf2（full_selection=true，build
      ee54d5002ae501a80ea32bbcbc6b78bc18f35ed57535825a9b04382e78ce9e70，seed 728037，manifest
      coverage_complete=true，49/49 PASS：31 functional + 18 selftest）。UTProject audit 的 groups、checkpoints、
      refine、line_map、static、random、comprehensive、final 均返回 ok=true（document_mode=derive、documents={}，
      line_map 无外部逐行文档可映射）。需求侧 25 条要求全部为 inferred(22)/open(3)、无 confirmed；summary 返回
      status=INCOMPLETE，unconfirmed_requirements 列出 12 项（R-LANE-ENTR 至 R-TLB-FIELDS），scope_exclusions 列出
      S-REG-PIPEOUT-HOLD、S-LEGAL-DOMAIN、S-RESET-UNDEF、S-OBS-PORT、S-OBS-PORT-DOMAIN、S-DOWNSTREAM-RESP 6 个场景及
      static:S-LOAD-TLB-CROSS-1、static:S-LOAD-SQSB-READY-1、static:S-LOAD-LDIN-ADDR-1、static:S-LOAD-LDIN-MASK-1、
      static:S-LOAD-LDIN-FUOP-1、static:S-LOAD-ENC-1 6 个静态候选，problems、issue_problems、unclassified_failures、
      missing_scenarios 均为空，与验证规格第 7、9 节一致，未发现自动汇总结论与真实缺口冲突。场景侧 29 个场景中 23 个
      active 均由当前全量功能用例承接，6 个 deferred/gap/out-of-domain 保持未证明；静态复核 22 个候选（16 unconfirmed、
      4 ruled-out、2 out-of-domain，见 docs/reviews/LoadUnitS0-static-review.md）保持原分类，未把静态怀疑当动态缺陷；
      随机 29 条策略中 9 条 tested 覆盖 5 个 @pytest.mark.random 节点（当前全量 cases.json 中 roles=[random]、
      declared_native_seed=728037、status=PASS），20 条 not-applicable 附理由；功能覆盖 12 组 coverage=100.0、
      covered=true 且全部 goal_met=true，无 gated/unknown；原生覆盖审阅 review_state=complete，行 103/105、分支 5/6、
      翻转 5433/5445 的 15 个零点均已逐点 justified 且无 gap，与 line_coverage 条目对应当前全量。
    next_action: >-
      保留当前签名全量与功能/原生覆盖审阅结论；整体交付仍为 INCOMPLETE（25 条要求均缺独立合同，12 项 active 要求未确认，6 个
      deferred/gap/out-of-domain 场景与静态候选未关闭），不因功能覆盖 100% 或全量 PASS 宣称硬件通过或关闭残余。需用户/owner 提供本地独立接口、消费者与编码合同后按 provided 模式重启，再补 confirmed 依据与对应场景/候选动态复验；新增改动后按影响复跑并重查功能与原生覆盖。
  refine_tests:
    run: results/20261226T062350Z-424f4bf2
    source: ut_project/docs/spec/verification/LoadUnitS0.md#6-每条要求的场景承接
    observation: 已按 25 条 requirements/checkpoints 与 23 个 active 场景逐项复核合法输入、观察/比较位置和禁止副作用：test_scenario_implementation.py 与
      test_basic_api.py 覆盖五源入口、ldin 50/64 位地址与操作码、四 lane 字段、hi/lo replay 与 ring 年龄、24 个合法请求向量、align/crossBank/is128、TLB/DCache/forward/bypass/wakeup/lrqAlloc/perf/pipeOut
      与握手记账；在 env 唯一快照消费路径接入 coverage_sampling.observe_and_sample，先对每拍有效相位字段执行独立 oracle 全量比较（含 perf 两拍历史窗口）再采样 12 个正式覆盖组；新增
      S-CLK-RESET 的有效复位同沿场景与 S-DCACHE-FIELDS 的 replayLo 来源用例，accepted_lane 记账排除 reset 拍；S-WAKEUP 增加 fast_replay instr_type=2/6 向量载荷两笔闭合 fastReplay instrType[1] 原生翻转零点。当前签名全量 results/20261226T062350Z-424f4bf2
      为 49/49 PASS（23 active 场景 + 3 基础 API + 5 随机节点 + 18 selftest），manifest functional_groups=12，functional-coverage.json coverage=100、covered=true，12
      组均 goal_met=true，无 gated/unknown；S-REG-PIPEOUT-HOLD、S-LEGAL-DOMAIN、S-RESET-UNDEF、S-OBS-PORT 及 OBS-01..18 仍为 open/gap，未计
      PASS。
    next_action: 保留当前签名全量与 100% 功能覆盖证据；原生覆盖审阅已按 CoverageInfo 逐项处置 15 个零点（review_state=complete）；缺 owner 独立合同的 open/gap 残余保持未证明，不因功能覆盖达标转为硬件 PASS。
  random:
    source: ut_project/docs/spec/verification/LoadUnitS0.md#4-等价类划分与定向--抽样理由
    observation: 按 verification 规格第 4 节大空间抽样理由逐场景判断：50/64 位 ldin 地址算术、12 位 fuOpType/mask、四 lane 宽字段与多 lane 竞争、7 位 lqIdx/flag
      ring 年龄、多拍 pipeline/反压/复位历史由新增 tests/test_random_scenarios.py 的 5 个 @pytest.mark.random 真实 DUT 节点扩展；其余有限真值表/枚举类场景保留定向覆盖并逐项记录
      not-applicable 理由，未为可穷举或 gap/out-of-domain 行为强造随机测试。当前签名全量 results/20261226T062350Z-424f4bf2 为 49/49 PASS（receipt seed
      728037，signature 179465d45ca569a92500da6259c8ff5307094034b7daef36c82feb3ba75279dc）；5 个随机节点在 cases.json 中均 roles=[random]、declared_native_seed=728037、native_duts=[DUTLoadUnitS0]。已核对
      conftest.py native_dut fixture 将 pytestconfig 的 toffee_ut_seed 以 +verilator+seed+N 传入 DUTLoadUnitS0→DutUnifiedBase 并写入
      user_properties；声明种子本身不单独证明 native argv 生效。随机节点每拍由共享快照消费者调用 reference_oracle 全字段独立比较，并显式 check_snapshots/check_perf 与
      finish_clean 完成记账；所有随机激励为导出位宽内的 inferred 候选合法载荷，R-LEGAL-DOMAIN/OBS-06 等 open 状态不因随机通过转为 confirmed。
    next_action: 保留当前签名全量与随机策略记录；原生覆盖审阅已用 CoverageInfo 复核行/分支/翻转零点并全部 justified（review_state=complete），随机通过不关闭 R-LEGAL-DOMAIN/RESET-UNDEF/OBS-PORT 等独立合同缺口，也不替代定向关键组合。
    strategies:
    - scenario: S-LANE-LDIN-ADDR
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_ldin_address_arithmetic
    - scenario: S-LANE-LDIN-OP
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_ldin_opcode_and_mask
    - scenario: S-LANE-FIELDS
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_lane_fields_and_multi_lane_competition
    - scenario: S-ORDER-SPLIT
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_order_ring_age_and_younger_drop
    - scenario: S-ORDER-YOUNG
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_order_ring_age_and_younger_drop
    - scenario: S-REG-PIPEOUT
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_pipeline_backpressure_reset_history
    - scenario: S-PERF
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_pipeline_backpressure_reset_history
    - scenario: S-CLK-RESET
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_pipeline_backpressure_reset_history
    - scenario: S-HANDSHAKE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_pipeline_backpressure_reset_history
    - scenario: S-LANE-ENTR
      status: not-applicable
      reason: 五类源入口编码是静态有限表，定向测试已逐源覆盖 unalignTail/replayHi/replayLo/fastReplay/ldin 与空拍/反压；随机载荷不改变源身份编码，不增加可区分样本。
    - scenario: S-ARB-PRIO
      status: not-applicable
      reason: 四路 valid × replay entrance[1] 的可生成请求组合为有限 24 组，定向测试已全部枚举并核对选中源；随机不增加合法组合空间。
    - scenario: S-ARB-READY
      status: not-applicable
      reason: 单拍 ready/valid 组合（空拍、单源、多源、ready=0/1 与恢复）为有限枚举，定向测试已覆盖；多拍 ready 历史由 S-HANDSHAKE 随机节点覆盖。
    - scenario: S-ALIGN-MATRIX
      status: not-applicable
      reason: size(8)×vaddr[3:0] 对齐等价类与 noAlignCheck 边界已由定向测试按等价类覆盖（含对齐/非对齐与 size>=4），剩余组合只重复同一布尔等价类，随机不增加独立判据区分度。
    - scenario: S-ALIGN-CROSS
      status: not-applicable
      reason: upBound=15/16、crossBank、upBound 来源 lane 优先级与 wakeup 抑制是有限边界类，定向测试已逐类覆盖；宽地址值算术由 S-LANE-LDIN-ADDR 随机节点覆盖。
    - scenario: S-128-IS128
      status: not-applicable
      reason: is128Req 为小位域布尔公式（upBound/vaddr[3]/noAlignCheck/unalignTail/ready 相位），定向测试已覆盖全部分支与反压拍；随机无新输入类。
    - scenario: S-TLB-REQ
      status: not-applicable
      reason: TLB valid 源列表与 vaddr/fullva 跨 lane 选择链由有限源组合决定，定向测试已覆盖单源、fastReplay+ldin、三源、replayLo+ldin 与反压；宽地址算术与字段透传由 S-LANE-LDIN-ADDR/S-LANE-FIELDS
        随机节点覆盖。
    - scenario: S-TLB-FIELDS
      status: not-applicable
      reason: hyperinst/hlvx/cmd/fromHwPrefetch 等仅由 fuOpType[6:0] 与 instrType/pftType/pftCoh 有限位组合决定，定向测试已枚举 8 个 fu 值与 2×2×2
        组合；OBS-15 冲突保持 open，随机不能关闭该独立判据缺口。
    - scenario: S-DCACHE-REQ
      status: not-applicable
      reason: 抑制条件为 instrType[2]×pftType[0] | uncacheReplay 的有限真值表，定向测试已覆盖 prefetch_i/prefetch_r/uncache/普通 load 与反压；随机不增加结果域。
    - scenario: S-DCACHE-FIELDS
      status: not-applicable
      reason: cmd/instrtype 仅由 instrType[2] 与 pftCoh 有限位决定，定向测试已覆盖 cmd {0,2,3}、instrtype {0,3} 及四 lane 来源；vaddr/mask/lqIdx 宽值透传由
        S-LANE-FIELDS 随机节点覆盖，cmd 编码差异仍 open。
    - scenario: S-FWD-SQSB
      status: not-applicable
      reason: sqSbForwardReq 随 arb.out_valid 常发且字段来自 arb.out，五源与多 lane 映射由定向测试覆盖；宽字段值由 S-LANE-FIELDS 随机节点覆盖。
    - scenario: S-FWD-REPLAY
      status: not-applicable
      reason: uncache/MSHR/TLD forward 与 bypass 仅由 replayHi 门控及 uncacheReplay/forwardDChannel/ncReplay 有限组合决定，定向测试已覆盖全部组合、低优先级
        replay/ldin 对照与反压；随机不增加结果域。
    - scenario: S-WAKEUP
      status: not-applicable
      reason: need0>need1>need2>need3>needScalar 优先级与 crossBank 抑制由有限组合决定，定向测试已覆盖单 lane 正负、crossBank 边界与多 lane 优先级轮次；随机字段值由
        S-LANE-FIELDS 随机节点覆盖。
    - scenario: S-LRQALLOC
      status: not-applicable
      reason: 生成条件 firstIssue & ~fuOpType[0] 为有限 2×2 条件，定向测试已覆盖 scalar/prefetch/被阻塞/反压/无 valid；身份字段宽值透传由 S-LANE-FIELDS/S-LANE-LDIN-OP
        随机节点覆盖。
    - scenario: S-REG-PIPEOUT-HOLD
      status: not-applicable
      reason: deferred/gap：io_pipeOut_valid=0 拍载荷无有效观察路径，随机不得为不可观察行为制造期望。
    - scenario: S-LEGAL-DOMAIN
      status: not-applicable
      reason: deferred/gap：缺 owner 批准的合法域合同，随机不能自行定义合法前态或把非法探针当功能反例。
    - scenario: S-RESET-UNDEF
      status: not-applicable
      reason: deferred/gap：复位后数据/perf 寄存器与无效拍载荷语义未确认，随机化初值不得作为期望。
    - scenario: S-OBS-PORT
      status: not-applicable
      reason: deferred/gap：OBS-01..18 未导出/截断字段无合法观察路径与消费者合同，随机不能关闭 OBS。
    - scenario: S-OBS-PORT-DOMAIN
      status: not-applicable
      reason: out-of-domain：生成 top 无 prefetchReq 等端口，无合法激励与观察路径。
    - scenario: S-DOWNSTREAM-RESP
      status: not-applicable
      reason: out-of-domain：下游响应与整机后续处理不在本 DUT 端口或责任内。
  line_coverage:
    run: results/20261226T062350Z-424f4bf2
    source: ut_project/docs/spec/design/LoadUnitS0.md
    observation: 已核对当前签名全量 results/20261226T062350Z-424f4bf2（build ee54d5...，full_selection=true，seed 728037，49/49 PASS）：行 103/105（零点
      LoadUnitS0_top.sv:545-546）、分支 5/6（零点 LoadUnitS0.sv:662 else）、翻转 5433/5445（12 个常量零点，较上一次全量 results/20261226T061223Z-6051983a
      新增命中 fastReplay instrType[1] 三处、回零 0 项）。逐点核对 RTL/生成 wrapper：545-546 为 wrapper DPI $finish 退出钩子；662 为 initial 随机化块的一次性
      if(reset) 分支；12 个 toggle 零点均由 RTL 常量零拼接 assign 固定；其余可达 toggle 零点已通过 S-WAKEUP 新增 fast_replay instrType=2/6（bit1=1, bit0=0）向量载荷闭合并经定向
      run results/20261226T062325Z-1cbabe07 与全量确认。
    next_action: 保留当前全量原生计数与逐点处置；OBS-01..OBS-18、R-LEGAL-DOMAIN、R-RESET-UNDEF、R-OBS-PORT 及 Scala/摘要编码差异仍为 open，不因覆盖审阅关闭；若后续 RTL/配置、激励或构建变化导致新零点须重新复核。
    uncovered:
    - metric: branch
      build: ee54d5002ae501a80ea32bbcbc6b78bc18f35ed57535825a9b04382e78ce9e70
      source: /home/piyan/XS/workspace/output/task-000043/workspace/ut_project/dut/LoadUnitS0/LoadUnitS0.sv
      line: 662
      group:
        scope: source-line
      status: justified
      reason: LoadUnitS0.sv L598-664 是 ENABLE_INITIAL_REG_/RANDOMIZE_REG_INIT 生成的寄存器随机初值 initial 块，设计规格3.2明确初始随机化不是功能复位、不能作为期望。L662
        if(reset) 的 else 分支只在时间 0 initial 块单次执行并由当刻 reset 电平决定；当前全量 49 次实例均已走 if 分支，后续功能激励或复位序列无法使 initial 块重入，不属可验证的 DUT 功能状态机路径。
    - metric: line
      build: ee54d5002ae501a80ea32bbcbc6b78bc18f35ed57535825a9b04382e78ce9e70
      source: /home/piyan/XS/workspace/output/task-000043/workspace/ut_project/dut/LoadUnitS0/LoadUnitS0_top.sv
      line: 545
      status: justified
      reason: LoadUnitS0_top.sv 是验证构建生成的顶层 wrapper（设计规格第1节 RTL 清单只列 LoadUnitS0.sv 与 Arbiter7_LoadStageIO.sv）；L539-547 为波形 dump
        与 export DPI-C 的 finish_* $finish 退出钩子，仅在仿真器终止/退出回调执行，不承载 DUT 事务功能。测试生命周期由 conftest.py 的 fixture dut.Finish() 管理，该 DPI
        函数在 ut_project 中无调用者；执行它会终止仿真而非合法业务激励，故不属设计行覆盖缺口。
    - metric: line
      build: ee54d5002ae501a80ea32bbcbc6b78bc18f35ed57535825a9b04382e78ce9e70
      source: /home/piyan/XS/workspace/output/task-000043/workspace/ut_project/dut/LoadUnitS0/LoadUnitS0_top.sv
      line: 546
      status: justified
      reason: LoadUnitS0_top.sv 是验证构建生成的顶层 wrapper（设计规格第1节 RTL 清单只列 LoadUnitS0.sv 与 Arbiter7_LoadStageIO.sv）；L539-547 为波形 dump
        与 export DPI-C 的 finish_* $finish 退出钩子，仅在仿真器终止/退出回调执行，不承载 DUT 事务功能。测试生命周期由 conftest.py 的 fixture dut.Finish() 管理，该 DPI
        函数在 ut_project 中无调用者；执行它会终止仿真而非合法业务激励，故不属设计行覆盖缺口。
    - metric: toggle
      build: ee54d5002ae501a80ea32bbcbc6b78bc18f35ed57535825a9b04382e78ce9e70
      source: /home/piyan/XS/workspace/output/task-000043/workspace/ut_project/dut/LoadUnitS0/LoadUnitS0.sv
      line: 262
      group:
        scope: source-line
      status: justified
      reason: RTL L990 assign io_tlbReq_bits_cmd = {2'h0, isWritePrefetch} 将 bit2 固定为常量 0，任何合法输入组合都不能翻转该位；属当前构建结构常量，非缺用例。cmd
        编码与 Scala 枚举/摘要的差异仍由规格 OBS/next_action 保持 open，不因本覆盖处置转为确认。
    - metric: toggle
      build: ee54d5002ae501a80ea32bbcbc6b78bc18f35ed57535825a9b04382e78ce9e70
      source: /home/piyan/XS/workspace/output/task-000043/workspace/ut_project/dut/LoadUnitS0/LoadUnitS0.sv
      line: 273
      group:
        scope: source-line
      status: justified
      reason: RTL L1009-1013 assign io_dcacheReq_bits_cmd = {3'h0, instrType[2]?{1'b1,isWritePrefetch}:2'b0} 将 bit3 固定为常量 0，无合法输入可翻转；属结构常量。DCache
        cmd 编码语义差异仍为规格 open 项，不由覆盖审阅关闭。
    - metric: toggle
      build: ee54d5002ae501a80ea32bbcbc6b78bc18f35ed57535825a9b04382e78ce9e70
      source: /home/piyan/XS/workspace/output/task-000043/workspace/ut_project/dut/LoadUnitS0/LoadUnitS0.sv
      line: 277
      group:
        scope: source-line
      status: justified
      reason: RTL L1017-1018 assign io_dcacheReq_bits_instrtype = {2'h0, {2{instrType[2]}}} 将 bits[3:2] 固定为 0，bit3 无合法输入可翻转；属结构常量。instrtype
        取值仅 0/3 的候选编码与摘要差异仍由规格 open 项跟踪。
    - metric: toggle
      build: ee54d5002ae501a80ea32bbcbc6b78bc18f35ed57535825a9b04382e78ce9e70
      source: /home/piyan/XS/workspace/output/task-000043/workspace/ut_project/dut/LoadUnitS0/LoadUnitS0.sv
      line: 307
      group:
        scope: source-line
      status: justified
      reason: RTL L1092 assign io_perf_0_value = {5'h0, io_perf_0_value_REG_1} 将 bit5 固定为 0；perf_0 为 1 位事件两级延迟脉冲并零扩展，高 5 位恒
        0，任何合法刺激都不能翻转 bit5。OBS-14 的 perf 语义/位宽合同仍 open，不因覆盖处置关闭。
    - metric: toggle
      build: ee54d5002ae501a80ea32bbcbc6b78bc18f35ed57535825a9b04382e78ce9e70
      source: /home/piyan/XS/workspace/output/task-000043/workspace/ut_project/dut/LoadUnitS0/LoadUnitS0.sv
      line: 308
      group:
        scope: source-line
      status: justified
      reason: RTL L1093 assign io_perf_1_value = {5'h0, io_perf_1_value_REG_1} 将 bits[5:1] 均固定为 0，覆盖本位置全部零计分点 [1] 与 [2]；perf_1
        为 1 位事件两级延迟脉冲零扩展，高 5 位恒 0，无合法输入可翻转。OBS-14 语义/位宽合同保持 open。
    - metric: toggle
      build: ee54d5002ae501a80ea32bbcbc6b78bc18f35ed57535825a9b04382e78ce9e70
      source: /home/piyan/XS/workspace/output/task-000043/workspace/ut_project/dut/LoadUnitS0/LoadUnitS0_top.sv
      line: 219
      group:
        scope: source-line
      status: justified
      reason: 顶层 wrapper io_tlbReq_bits_cmd 直接连接 LoadUnitS0 同名字段（LoadUnitS0.sv L990 的 {2'h0,isWritePrefetch}），bit2 结构常量 0，无合法输入可翻转；与内层同一点同一来源，语义差异仍由规格
        open 项跟踪。
    - metric: toggle
      build: ee54d5002ae501a80ea32bbcbc6b78bc18f35ed57535825a9b04382e78ce9e70
      source: /home/piyan/XS/workspace/output/task-000043/workspace/ut_project/dut/LoadUnitS0/LoadUnitS0_top.sv
      line: 230
      group:
        scope: source-line
      status: justified
      reason: 顶层 wrapper io_dcacheReq_bits_cmd 直接连接 LoadUnitS0 同名字段（LoadUnitS0.sv L1009-1013 常量零高位），bit3 结构常量 0，无合法输入可翻转；与内层同一点同一来源。
    - metric: toggle
      build: ee54d5002ae501a80ea32bbcbc6b78bc18f35ed57535825a9b04382e78ce9e70
      source: /home/piyan/XS/workspace/output/task-000043/workspace/ut_project/dut/LoadUnitS0/LoadUnitS0_top.sv
      line: 234
      group:
        scope: source-line
      status: justified
      reason: 顶层 wrapper io_dcacheReq_bits_instrtype 直接连接 LoadUnitS0 同名字段（LoadUnitS0.sv L1017-1018 的 {2'h0,{2{instrType[2]}}}），bit3
        结构常量 0，无合法输入可翻转；与内层同一点同一来源。
    - metric: toggle
      build: ee54d5002ae501a80ea32bbcbc6b78bc18f35ed57535825a9b04382e78ce9e70
      source: /home/piyan/XS/workspace/output/task-000043/workspace/ut_project/dut/LoadUnitS0/LoadUnitS0_top.sv
      line: 264
      group:
        scope: source-line
      status: justified
      reason: 顶层 wrapper io_perf_0_value 直接连接 LoadUnitS0 同名字段（LoadUnitS0.sv L1092 的 {5'h0,reg}），bit5 结构常量 0，无合法输入可翻转；与内层同一点同一来源。
    - metric: toggle
      build: ee54d5002ae501a80ea32bbcbc6b78bc18f35ed57535825a9b04382e78ce9e70
      source: /home/piyan/XS/workspace/output/task-000043/workspace/ut_project/dut/LoadUnitS0/LoadUnitS0_top.sv
      line: 265
      group:
        scope: source-line
      status: justified
      reason: 顶层 wrapper io_perf_1_value 直接连接 LoadUnitS0 同名字段（LoadUnitS0.sv L1093 的 {5'h0,reg}），本位置全部零计分点 [1]/[2] 均因 bits[5:1]
        结构常量 0 而不可翻转；与内层同一点同一来源。
```
