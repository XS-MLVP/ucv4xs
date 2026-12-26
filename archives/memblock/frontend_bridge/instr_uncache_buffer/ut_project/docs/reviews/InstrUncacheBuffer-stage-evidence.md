
# InstrUncacheBuffer stage_evidence

```yaml
kind: stage_evidence
dut: "InstrUncacheBuffer"
reviews:
  line_coverage:
    run: results/20261225T122406Z-b2bf5afb
    source: ut_project/docs/spec/verification/InstrUncacheBuffer.md#行为划分与独立 oracle
    observation: 核对当前全量 7 个原生零点：2 个行零点位于 build 顶层 wrapper 的 DPI finish 辅助函数（非 DUT RTL 功能路径）；2 个 branch 零点为仿真 initial 寄存器初始化块中
      if(reset) 的 else 分支；3 个 toggle 零点为 ram_2x133 第 68 行 W0_data 的常量位（W0_data[6]=data[5]=0、W0_data[125]=size[1]=1、W0_data[129]=opcode[0]=0）。均逐项对照受验 RTL 与 design/verification 规格确认；
      当前全量（seed=17，含新增 4 个约束随机用例）为 2 行/2 分支/3 翻转，其余原生路径均保持命中。
    next_action: 无需新增刺激；若后续改变顶层 wrapper、常量覆盖或初始复位配置，需按新构建重新复核这些清零项。
    uncovered:
    - metric: branch
      build: f72baf51cf330f5a74acf485a92a8527e527fbdf0076847db526384b43cfc1c2
      source: /home/piyan/XS/workspace/output/task-000020/workspace/InstrUncacheBuffer/Queue2_TLBundleA_11.sv
      line: 114
      group:
        scope: source-line
      status: justified
      reason: 该零点为 ENABLE_INITIAL_REG_ 内 initial 寄存器初始化块的 if(reset) else 分支，只在仿真时刻 0 执行；初始 reset=1 使 true 分支命中，else 不随合法时钟/复位事务动态变化，不是设计功能分支。
    - metric: branch
      build: f72baf51cf330f5a74acf485a92a8527e527fbdf0076847db526384b43cfc1c2
      source: /home/piyan/XS/workspace/output/task-000020/workspace/InstrUncacheBuffer/Queue2_TLBundleD_12.sv
      line: 110
      group:
        scope: source-line
      status: justified
      reason: 该零点为 ENABLE_INITIAL_REG_ 内 initial 寄存器初始化块的 if(reset) else 分支，只在仿真时刻 0 执行；初始 reset=1 使 true 分支命中，else 不随合法时钟/复位事务动态变化，不是设计功能分支。
    - metric: line
      build: f72baf51cf330f5a74acf485a92a8527e527fbdf0076847db526384b43cfc1c2
      source: /home/piyan/XS/workspace/output/task-000020/workspace/ut_project/dut/InstrUncacheBuffer/InstrUncacheBuffer_top.sv
      line: 79
      status: justified
      reason: L79-L80 为构建 wrapper 自动生成的 DPI finish 辅助函数（export DPI-C function finish_* 及其 $finish/endfunction），不属于 DUT RTL
        行为，也不被当前 testbench 流程调用；任何合法 A/D 刺激都不可达，且无需求依赖此函数。
    - metric: line
      build: f72baf51cf330f5a74acf485a92a8527e527fbdf0076847db526384b43cfc1c2
      source: /home/piyan/XS/workspace/output/task-000020/workspace/ut_project/dut/InstrUncacheBuffer/InstrUncacheBuffer_top.sv
      line: 80
      status: justified
      reason: L79-L80 为构建 wrapper 自动生成的 DPI finish 辅助函数（export DPI-C function finish_* 及其 $finish/endfunction），不属于 DUT RTL
        行为，也不被当前 testbench 流程调用；任何合法 A/D 刺激都不可达，且无需求依赖此函数。
    - metric: toggle
      build: f72baf51cf330f5a74acf485a92a8527e527fbdf0076847db526384b43cfc1c2
      source: /home/piyan/XS/workspace/output/task-000020/workspace/InstrUncacheBuffer/ram_2x133.sv
      line: 68
      group:
        scope: source-line
      status: justified
      reason: 该行当前三个零点为 A 通道 RAM 写数据 W0_data[6]、W0_data[125]、W0_data[129]，按 Queue2_TLBundleA_11.sv L132-142 打包分别对应 data[5]、size[1]、opcode[0]；design 规格 R-A-FIELDS 与顶层 InstrUncacheBuffer.sv L61-70 将 opcode 硬连 4'h4（bit0=0）、size 硬连 2'h3（bit1=1）、data 硬连 64'h0（bit5=0），合法输入下这些位为常量、不可能翻转（S-A-CONST-INPUT-OOD 输入常量覆盖）。
  refine_tests:
    run: results/20261225T122406Z-b2bf5afb
    source: ut_project/docs/spec/verification/InstrUncacheBuffer.md#场景定义
    observation: 当前签名全量 40/40 PASS，功能覆盖 100.0%（covered=true）；新增 4 个 @pytest.mark.random 真实 DUT 用例（seed=17，roles=['random']）也全部 PASS（覆盖 13 个 active 场景的随机扩展，不替代既有定向组合与独立 expected）。原未达两 bin 已由新增合法 api 用例命中并经独立 scoreboard 比较：a_delivery.a_wait_cycles.single_hold=1 来自
      test_api_a_single_cycle_hold_then_delivery（auto_out_a_valid=1 且 auto_out_a_ready=0 恰好 1 拍后释放并真实交付，断言 wait_cycles==1、latency_cycles==3、address/user/param/corrupt 与完成义务，a_scoreboard checked=1/failed=0）；
      reset_state.reset_a_occupancy.full=1 来自 test_api_reset_with_full_a_queue_and_recovery（A 背压下 4 项在途且 pending_expected=4、1 项 D 在途时施加异步 reset，checker 每周期核对
      reset 期间 auto_out_a_valid=0/auto_in_d_valid=0/auto_in_a_ready=1/auto_out_d_ready=1，释放后新 A/D 事务交付经独立比较并结清）。逐场景复核 13 个 active 场景均映射到真实 env 事务 API 用例与独立输入
      FIFO/Scoreboard 比较，完成义务 offered==completed+cancelled、outstanding=0、scoreboard checked==completed 且 failed=0；边界复核：checker 断言 A 空队列 ready=1、4 项在途 ready=0、
      auto_in_a_ready=0 时不记为接受、valid&&!ready 期间 valid/payload 稳定、D ready 恒 1、A/D 最小 2 拍延迟；无放宽断言或空模板。checker.py 保持原样（曾试收紧为 inflight<4 时 ready=1，
      与两阶段队列在 3 项在途时首级仍满的实测冲突，已回退；该现象属逐级排空特性，仅按空/满边界声明）。
    next_action: 仍需设计 owner 提供独立合同以升级 inferred 要求并关闭 open/观察缺口：S-A-FIELDS-INTERNAL / S-D-FIELDS-INTERNAL（未导出内部字段无观察端口）、S-RESET-CANCEL（R-RESET-CANCEL open，复位在途取消/保留语义与生效沿）、S-LIVENESS（R-LIVENESS open，公平性与延迟上界）、O-B-RESET-PAYLOAD（RAM 不复位，无效周期 payload 无保证）；S-A-CONST-INPUT-OOD 与 S-D-FULL-BACKPRESSURE-OOD 保持 out-of-domain。任何新合同或顶层观察路径变化后需重跑受影响定向与全量。
  random:
    source: ut_project/docs/spec/verification/InstrUncacheBuffer.md#场景定义
    observation: 逐场景判断随机是否增加输入/历史/组合空间：13 个 active 场景均由带 @pytest.mark.random 的真实 DUT 约束随机用例覆盖（seed=17，当前全量 results/20261225T122406Z-b2bf5afb
      40/40 PASS，其中 4 个随机 nodeid 全部 PASS；cases.json 的 requested_seed=17 与各随机用例 declared_native_seed=17 一致、roles=['random']、native_duts=DUTInstrUncacheBuffer），通过
      env 事务 API 随机生成合法 A/D 字段、随机间隔/背压/满边界/指针回绕/随机在途复位/并发模式，仍由独立 FIFO scoreboard 比较并有界 finish 守恒；6 个 deferred/out-of-domain
      场景的随机无法增加合法可观察比较，按 reason 记为 not-applicable。
    next_action: 当前全量已复核随机 nodeid/seed 与功能覆盖；deferred/open 观察缺口与合同缺口仍需设计 owner 提供独立合同或观察路径后再评估，任何新合同或顶层观察路径变化后重跑受影响定向与全量。
    strategies:
    - scenario: S-A-ORDER
      status: tested
      nodeid: tests/test_random_functional.py::test_random_a_constrained_stream_backpressure_and_boundaries
    - scenario: S-A-FIELDS-EXPORTED
      status: tested
      nodeid: tests/test_random_functional.py::test_random_a_constrained_stream_backpressure_and_boundaries
    - scenario: S-A-BACKPRESSURE
      status: tested
      nodeid: tests/test_random_functional.py::test_random_a_constrained_stream_backpressure_and_boundaries
    - scenario: S-A-STABLE
      status: tested
      nodeid: tests/test_random_functional.py::test_random_a_constrained_stream_backpressure_and_boundaries
    - scenario: S-A-EDGE-EMPTY-FULL
      status: tested
      nodeid: tests/test_random_functional.py::test_random_a_constrained_stream_backpressure_and_boundaries
    - scenario: S-A-EDGE-SIMUL
      status: tested
      nodeid: tests/test_random_functional.py::test_random_a_constrained_stream_backpressure_and_boundaries
    - scenario: S-A-EDGE-WRAP
      status: tested
      nodeid: tests/test_random_functional.py::test_random_a_constrained_stream_backpressure_and_boundaries
    - scenario: S-A-FIELDS-INTERNAL
      status: not-applicable
      reason: deferred 观察缺口：内部 opcode/size/source/mask/data 无顶层观察端口，随机激励无法形成独立可观察 expected，需顶层观察路径或消费者合同（承接方：顶层端口生成/父级）。
    - scenario: S-A-CONST-INPUT-OOD
      status: not-applicable
      reason: out-of-domain：auto_in_a 无 opcode/param/size/source/mask/data/corrupt 输入端口，由生成常量覆盖，随机不能合法驱动这些字段（承接方：上游/父级）。
    - scenario: S-D-ORDER
      status: tested
      nodeid: tests/test_random_functional.py::test_random_d_constrained_stream_ready_and_pointer_wrap
    - scenario: S-D-FIELDS-EXPORTED
      status: tested
      nodeid: tests/test_random_functional.py::test_random_d_constrained_stream_ready_and_pointer_wrap
    - scenario: S-D-FIELDS-INTERNAL
      status: not-applicable
      reason: deferred 观察缺口：内部 opcode/param/size/sink 无顶层观察端口，随机激励无法比较这些字段（承接方：顶层端口生成/上游）。
    - scenario: S-D-READY
      status: tested
      nodeid: tests/test_random_functional.py::test_random_d_constrained_stream_ready_and_pointer_wrap
    - scenario: S-D-EDGE
      status: tested
      nodeid: tests/test_random_functional.py::test_random_d_constrained_stream_ready_and_pointer_wrap
    - scenario: S-D-FULL-BACKPRESSURE-OOD
      status: not-applicable
      reason: out-of-domain：第二级 D 队列 deq_ready 硬连 1，结构 4 项满背压状态不可达，随机无法构造该状态（承接方：顶层生成/设计 owner）。
    - scenario: S-RESET-STATE
      status: tested
      nodeid: tests/test_random_functional.py::test_random_reset_with_varied_inflight_occupancy_and_recovery
    - scenario: S-RESET-CANCEL
      status: not-applicable
      reason: deferred/open：R-RESET-CANCEL 缺少独立复位取消/保留语义与生效沿合同，随机不能自行定义期望判定（承接方：设计 owner）。
    - scenario: S-CHANNEL-INDEP
      status: tested
      nodeid: tests/test_random_functional.py::test_random_channel_independence_concurrent_random_modes
    - scenario: S-LIVENESS
      status: not-applicable
      reason: deferred/open：R-LIVENESS 缺少公平性与延迟上界合同，有限有界随机窗口不能构成完成性证明（承接方：设计 owner）。
  review:
    run: results/20261225T122406Z-b2bf5afb
    source: ut_project/docs/spec/verification/InstrUncacheBuffer.md#退出与残余
    observation: 已按全量范围复核：UTProject audit groups/checkpoints/refine/random/line_map 均 ok（derive 模式无独立输入文档，line_map sources 为空）；当前签名全量
      results/20261225T122406Z-b2bf5afb（full_selection=true，requested_seed=17，40/40 PASS，receipt 与 docs/spec 哈希一致）功能覆盖 100.0%、covered=true、各
      group goal_met=true、无 illegal_hits、collection_complete=true。13 个 active 场景均映射到真实 PASS 用例并经独立输入 FIFO/Scoreboard 比较与有界守恒（offered==completed+cancelled、outstanding=0、checked==completed、failed=0）；6
      个 deferred/out-of-domain 场景（S-A-FIELDS-INTERNAL、S-D-FIELDS-INTERNAL、S-RESET-CANCEL、S-LIVENESS、S-A-CONST-INPUT-OOD、S-D-FULL-BACKPRESSURE-OOD）保持未证明或出域；13
      个 requirements 全部为 inferred(11)/open(2：R-RESET-CANCEL、R-LIVENESS)，无 confirmed 合同。7 个静态候选保持 S-D-READY-1 ruled-out（限当前顶层
      deq_ready=1 配置），其余 6 个（S-OBS-1、S-SCALA-PARAM-1、S-RESET-1、S-RESET-2、S-A-READY-1、S-RAM-INIT-1）unconfirmed；static-review
      引用的历史全量 results/20261225T120711Z-ea812129 作为 comparison_run 原件保留，代码/规格未变。原生覆盖审阅 state=complete、gaps=0、unreviewed=0：line
      45/47、branch 22/24、toggle 1537/1540，有效覆盖率均 100%，阈值 99/99/90 均 met，7 个零点 justified（2 line wrapper DPI finish、2 branch initial
      块 else、3 toggle 常量位）。随机审计 ok：当前全量 4 个 @pytest.mark.random 真实 DUT nodeid 全部 PASS，declared_native_seed=17 与 requested_seed=17
      一致；前序 line_coverage/refine_tests/random 复核均对应当前运行且未被代码变化影响。残余持续披露：A/D 未导出内部字段观察缺口（O-A-*/O-D-*、S-OBS-1）、O-B-RESET-PAYLOAD、R-RESET-CANCEL、R-LIVENESS
      与两项 out-of-domain；登记残余与工作流通过不等同硬件验收，未宣布整个 DUT 硬件通过，未降低目标或修改统计。与自动汇总结论无冲突（无失败节点；INCOMPLETE 来自未确认要求与残余）。
    next_action: 保留当前签名全量及历史原件，直接引用既有有效证据不重跑；需设计 owner/上游提供独立接口/协议合同（A/D 通道字段与容量、复位取消语义及生效沿、公平性/延迟上界、未导出内部字段的消费者合同或观察路径）后升级
      confirmed 并补定向检查；若后续改动 RTL/顶层/规格/测试/构建，按既有配方重建并重跑受影响定向与新全量，再复核 line_coverage 与静态候选。
```
