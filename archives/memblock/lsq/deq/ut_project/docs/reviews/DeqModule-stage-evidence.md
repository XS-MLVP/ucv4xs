
# DeqModule stage_evidence

```yaml
kind: stage_evidence
dut: "DeqModule"
reviews:
  refine_tests:
    run: results/20261226T020406Z-d04013bb
    source: ut_project/docs/spec/verification/DeqModule.md
    observation: 对当前签名全量 results/20261226T020406Z-d04013bb（full_selection=true，seed=636817，97 PASS / 0 FAIL / 0 UNCERTAIN；23 selftest
      + 74 functional 节点）复核：较上一 refine_tests 运行 results/20261226T013457Z-ba828815 新增 15 节点（tests/test_functional_point_refinement.py
      2 个：test_refine_lane1_non_cacheable_memorytype_gate、test_refine_slot_rotation_uq_lane1_addr_low_bits；tests/test_random_constrained.py
      9 个；tests/test_static_candidate_validation.py 4 个），删除 0，其余节点未变并沿用原复核结论。40 个 active 场景全部由 @pytest.mark.scenario 节点覆盖，74 个
      functional 节点均记录 native_duts=DUTDeqModule 且全部 PASS；tests/ 中无 assert False/pytest.fail/raise AssertionError/pass 占位（正则扫描无匹配）；每个功能节点以
      scenario_helpers 旋转/掩码/地址/SqPtr/deqMask/写回字段等独立公式逐字段断言比较并调用 env.finish() 结清完成义务（outstanding=0）；新增节点逐项核对合法前态、独立 expected、实际比较与完成义务。功能覆盖报告
      functional-coverage.json 顶层 coverage=100.0、covered=true，7 组 G-RESET/G-CACHE/G-CREDIT/G-UNCACHE/G-CBO/G-WB/G-IDLE 均 goal=100/coverage=100/goal_met=true/items_goal_met=true/has_illegal=false，G-CACHE
      cross sbuf_occupancy_x_ready 的 6 个 bin 全部命中；未删 bin、未降 goal、未扩大排除。9 个 deferred 场景与 inferred/open 依据保持未证明。
    next_action: 保留 9 个 deferred 场景（S-RESET-INFLIGHT、S-BP-ASYMMETRIC-READY、S-WLINE-CROSS16-CBOZERO、S-CREDIT-WRAP-DOMAIN、S-VECINACTIVE-OVERLAP、S-UNCACHE-PAYLOAD-CHANGE、S-WB-HOLD-CBO-EXC、S-WB-HOLD-MMIO-CBO-CONFLICT、S-DOMAIN-UNCONFIRMED-BOUNDARIES）、inferred/open
      合同与 OBS-01..OBS-16 观察限制；取得独立接口合同后补定向比较并重跑全量；功能覆盖达标不等于硬件验收通过。
  random:
    source: ut_project/docs/spec/verification/DeqModule.md
    observation: >-
      对 49 个声明场景逐项判断随机是否增加输入、历史或组合空间：25 个场景由
      ut_project/tests/test_random_constrained.py 的 9 个 @pytest.mark.random 节点覆盖
      （seed=636817，定向运行 results/20261226T015502Z-0abf87ec：9 PASS / 0 FAIL，
      节点 roles=[random]、native_duts=DUTDeqModule、declared_native_seed=636817，
      均驱动真实 native DUT、用 scenario_helpers 独立公式逐字段比较并 env.finish()
      结清 obligations）；其余 15 个 active 场景因输入/状态/事件类别有限且已定向穷举、
      9 个 deferred 场景因独立合同缺失不给随机 expected，均在 strategies 中以
      not-applicable 附明确 reason。随机覆盖大空间：lane0 地址/掩码/数据/cboType（含
      wline=0）、双 lane 与 UQ 完整 8 位匹配/失配、cross16 拆分两段与 UQ paddr 替换、
      1..3 项队列与对称 ready 交错、CBO.zero/non-zero 随机 payload/rob/isHyper/
      corrupt-denied 与多拍等待、合法 memoryType 的 NC/MMIO 请求与背压等待、deq
      credit 0..3 与随机控制/8 位指针/UQ ready、validCnt 阈值偏置滞回与 reset 清 0。
      种子接线：conftest.py native_dut 通过 requested_seed 读取 --toffee-ut-seed 并传
      +verilator+seed+{seed} 给 DUTDeqModule 构造器、记录 toffee_ut_seed 属性，随机
      测试用同一选项派生 random.Random 流；既有全量 results/20261226T013457Z-ba828815
      的 tests/test_fixture_selftest.py::test_native_dut_fixture_registers_real_dut
      核对声明 seed 与请求值一致。首次定向 results/20261226T015419Z-6cd33200 有 2 个
      验证侧失败：CBO non-zero 随机额外 state5 背压拍断言了未确认的 S-WB-HOLD-CBO-EXC
      保持义务（第二拍异常位清 0，属既有静态候选 S-WB-HOLD-1 与 deferred 合同，非新
      RTL 缺陷），以及 deq 随机抽到 0 次 store 时 require_offer=True 触发
      ZeroAcceptError；已把随机范围限定为第一拍 state5 fire/捕获并改为条件 require_offer，
      重跑 9 PASS，失败运行保留为历史原件。strategies 中 tested 行记录精确 nodeid 与
      seed=636817，本条目省略 run 以便按当前任务 seed 的节点回执对账。
    next_action: >-
      保留 9 个 deferred 场景与 inferred/open 合同缺口（R-RESET、R-BACKPRESSURE、
      R-WLINE/R-SPLIT、R-CREDIT、R-VECINSTIVE/R-DOMAIN、R-WB-HOLD、R-EXC 等）及
      OBS 观察限制；后续全量发布后按当前全量回执复核随机节点结果与 declared seed，
      随机通过不替代独立合同确认或硬件验收。
    strategies:
      - scenario: S-RESET-IDLE
        status: not-applicable
        reason: >-
          复位是单比特时序事件，空闲前态与释放后单笔合法 store 已由定向场景穷举；store payload 的随机空间由 S-CACHE-LANE0-ALIGN 随机节点覆盖，随机不增加新的复位历史。
      - scenario: S-RESET-INFLIGHT
        status: not-applicable
        reason: >-
          场景 deferred（R-RESET open）：在途取消终态、复位生效沿与旧 credit/entries 处理无独立 expected，随机激励不能替代缺失的独立判据；待设计/规格负责人确认合同后再补定向比较。
      - scenario: S-CACHE-LANE0-ALIGN
        status: tested
        nodeid: tests/test_random_constrained.py::test_random_cacheable_lane0_payload_alignment
        seed: 636817
      - scenario: S-CACHE-LANE0-GATE-IGNORE
        status: not-applicable
        reason: >-
          dataValid/addrValid/hasException 仅 2^3=8 个布尔组合，定向模板已逐组合执行并记录候选门控；随机不增加输入组合。
      - scenario: S-LANE1-NORMAL-PAIR
        status: tested
        nodeid: tests/test_random_constrained.py::test_random_dual_lane_normal_and_uq_replace
        seed: 636817
      - scenario: S-LANE1-STALL-AND-ORDER
        status: not-applicable
        reason: >-
          阻塞类仅 3 类有限前态且顺序由单拍/多拍握手确定，定向模板已逐类覆盖；lane1 payload 随机空间由 S-LANE1-NORMAL-PAIR 随机节点覆盖。
      - scenario: S-LANE1-UQ-ADDR-REPLACE
        status: tested
        nodeid: tests/test_random_constrained.py::test_random_dual_lane_normal_and_uq_replace
        seed: 636817
      - scenario: S-SPLIT-SAME-PAGE
        status: tested
        nodeid: tests/test_random_constrained.py::test_random_split_cross16_segments
        seed: 636817
      - scenario: S-SPLIT-UQ-CROSS-PAGE
        status: tested
        nodeid: tests/test_random_constrained.py::test_random_split_cross16_segments
        seed: 636817
      - scenario: S-SPLIT-CAPACITY-ATOMIC
        status: not-applicable
        reason: >-
          队列空/半满/满与单端口/双端口 ready 的有限前态已由定向模板枚举；拆分 payload 随机空间由 S-SPLIT-SAME-PAGE/S-SPLIT-UQ-CROSS-PAGE 随机节点覆盖。
      - scenario: S-BP-FILL-DRAIN
        status: tested
        nodeid: tests/test_random_constrained.py::test_random_backpressure_fill_drain_interleave
        seed: 636817
      - scenario: S-BP-SAME-CYCLE-REUSE
        status: not-applicable
        reason: >-
          同拍复用只依赖满 2 槽与 fire 沿的单一关键时序，定向模板已覆盖；随机 payload 与对称 ready 交错历史由 S-BP-FILL-DRAIN 随机节点补充，非对称 ready 属 deferred 不随机扩展。
      - scenario: S-BP-ASYMMETRIC-READY
        status: not-applicable
        reason: >-
          场景 deferred（R-BACKPRESSURE open）：ready 对称性、per-port valid 保持与顺序合同未确认，无独立 expected；随机不得扩大未确认合法域，待 Sbuffer 接口负责人确认。
      - scenario: S-WLINE-STORE
        status: tested
        nodeid: tests/test_random_constrained.py::test_random_cacheable_lane0_payload_alignment
        seed: 636817
      - scenario: S-WLINE-CBO-ZERO
        status: tested
        nodeid: tests/test_random_constrained.py::test_random_cbo_zero_flow_payload_and_waits
        seed: 636817
      - scenario: S-WLINE-CBO-NONZERO
        status: tested
        nodeid: tests/test_random_constrained.py::test_random_cbo_nonzero_flow_exception_and_waits
        seed: 636817
      - scenario: S-WLINE-CROSS16-CBOZERO
        status: not-applicable
        reason: >-
          场景 deferred（R-WLINE/R-SPLIT open，OBS-01/OBS-11）：cross16+CBO.zero 组合合法性、lane1 deqPtrMove 与 credit 影响未确认，无独立 expected；随机不构造该未确认组合。
      - scenario: S-CREDIT-DEQ-BOUNDARY
        status: tested
        nodeid: tests/test_random_constrained.py::test_random_deq_credit_ledger
        seed: 636817
      - scenario: S-CREDIT-DEQ-INDEPENDENCE
        status: not-applicable
        reason: >-
          deqMask 对 rdata 门控的独立性是布尔性质，定向用例已核对 rdata 门控全 0 与全 1 两极点结果一致；随机采样不产生新的可区分判定。
      - scenario: S-CREDIT-WRAP-DOMAIN
        status: not-applicable
        reason: >-
          场景 deferred（R-CREDIT open，OBS-11）：7 位 credit 模 128 回绕/下溢保护与并发上限无独立合同，credit 无导出端口；随机不能定义合法 expected。
      - scenario: S-RDATAMOVE-SBUF-ENQ
        status: not-applicable
        reason: >-
          P 计数事件来源为单 lane/双 lane/拆分/CBO.zero 有限类别，计数规则确定，定向模板已逐类核对接受沿与下游 fire 拍差；随机 payload 不改变 P 值。
      - scenario: S-RDATAMOVE-COMPLETE-A
        status: not-applicable
        reason: >-
          A 项为 NC idResp(is2lq=0) 与 writeBack fire 的有限单拍谓词，定向模板已覆盖两种来源及 ready=0/1；随机 payload 不改变计数。
      - scenario: S-RDATAMOVE-INACTIVE-PREFIX
        status: not-applicable
        reason: >-
          C/B 前缀只依赖 lane0/双 lane/仅 lane1 与空/非空队列的有限组合，定向模板已枚举；随机不增加可区分输入或历史。
      - scenario: S-UQREADY-MATCH-MISMATCH
        status: tested
        nodeid: tests/test_random_constrained.py::test_random_deq_credit_ledger
        seed: 636817
      - scenario: S-VECINACTIVE-PREFIX
        status: tested
        nodeid: tests/test_random_constrained.py::test_random_deq_credit_ledger
        seed: 636817
      - scenario: S-VECINACTIVE-OVERLAP
        status: not-applicable
        reason: >-
          场景 deferred（R-VECINACTIVE/R-DOMAIN open）：vecInactive 与 dataValid/addrValid/特殊路径互斥未确认，重叠输入只作诊断；随机不得扩大合法激励。
      - scenario: S-UNCACHE-REQ-FIELDS
        status: tested
        nodeid: tests/test_random_constrained.py::test_random_uncache_request_and_mmio_backpressure
        seed: 636817
      - scenario: S-UNCACHE-ENTRY-GATE
        status: not-applicable
        reason: >-
          入口门控为 memoryType/isCbo/dataValid&addrValid/~hasException/committed 的有限布尔谓词，定向模板已逐条件破坏/满足；vecInactive 重叠属未确认域不得随机扩展。
      - scenario: S-UNCACHE-BACKPRESSURE-HOLD
        status: tested
        nodeid: tests/test_random_constrained.py::test_random_uncache_request_and_mmio_backpressure
        seed: 636817
      - scenario: S-UNCACHE-PAYLOAD-CHANGE
        status: not-applicable
        reason: >-
          场景 deferred（R-UNCACHE open）：state1 背压下上游输入变化的 payload 保持责任未确认，无独立 expected；随机不能断言保持责任。
      - scenario: S-NC-IDRESP-COMPLETE
        status: tested
        nodeid: tests/test_random_constrained.py::test_random_uncache_request_and_mmio_backpressure
        seed: 636817
      - scenario: S-NC-WAIT-AND-STRAY-IDRESP
        status: not-applicable
        reason: >-
          state2 等待与非 state2 stray idResp 为有限状态×事件组合，定向模板已覆盖；随机等待拍数由 S-NC-IDRESP-COMPLETE 随机节点补充，stray 输入不随机扩展。
      - scenario: S-MMIO-RESP-WB
        status: tested
        nodeid: tests/test_random_constrained.py::test_random_uncache_request_and_mmio_backpressure
        seed: 636817
      - scenario: S-MMIOBUSY-SCOPE
        status: not-applicable
        reason: >-
          mmioBusy 为 1 位状态范围谓词，定向用例已覆盖 NC/MMIO 全部非空闲态与回 state0；随机不增加状态区分。
      - scenario: S-CBO-ZERO-FLOW
        status: tested
        nodeid: tests/test_random_constrained.py::test_random_cbo_zero_flow_payload_and_waits
        seed: 636817
      - scenario: S-CBO-NONZERO-FLOW
        status: tested
        nodeid: tests/test_random_constrained.py::test_random_cbo_nonzero_flow_exception_and_waits
        seed: 636817
      - scenario: S-CBO-WAIT-BOUNDARY
        status: tested
        nodeid: tests/test_random_constrained.py::test_random_cbo_nonzero_flow_exception_and_waits
        seed: 636817
      - scenario: S-FORCEWRITE-HYSTERESIS
        status: tested
        nodeid: tests/test_random_constrained.py::test_random_forcewrite_valid_cnt_hysteresis
        seed: 636817
      - scenario: S-FORCEWRITE-RESET-RANGE
        status: tested
        nodeid: tests/test_random_constrained.py::test_random_forcewrite_valid_cnt_hysteresis
        seed: 636817
      - scenario: S-WB-MMIO-PAYLOAD
        status: tested
        nodeid: tests/test_random_constrained.py::test_random_uncache_request_and_mmio_backpressure
        seed: 636817
      - scenario: S-WB-CBO-PAYLOAD
        status: tested
        nodeid: tests/test_random_constrained.py::test_random_cbo_nonzero_flow_exception_and_waits
        seed: 636817
      - scenario: S-WB-HOLD-CBO-EXC
        status: not-applicable
        reason: >-
          场景 deferred（R-WB-HOLD open，OBS-15）：writeBack/exceptionInfo 背压保持义务与第二拍异常位清 0 冲突无独立 expected，静态候选 S-WB-HOLD-1 与定向验证已保留观察；随机不得据此断言或豁免。
      - scenario: S-WB-HOLD-MMIO-CBO-CONFLICT
        status: not-applicable
        reason: >-
          场景 deferred（R-WB-HOLD/R-EXC open）：state3 与 CBO state4 并发清除优先及写回保持未确认，无独立 expected；随机不构造未确认并发域。
      - scenario: S-EXC-CAPTURE-MAP
        status: tested
        nodeid: tests/test_random_constrained.py::test_random_cbo_nonzero_flow_exception_and_waits
        seed: 636817
      - scenario: S-EXC-STATE3-CLEAR
        status: not-applicable
        reason: >-
          state3 清异常位优先级只发生在 uncacheState=3 与 CBO state4 并发的单一关键拍，定向模板已覆盖并发与对照；随机 payload 不改变清除优先级。
      - scenario: S-IDLE-PATH-GATES
        status: not-applicable
        reason: >-
          逐路径使能门控为有限布尔/编码谓词，定向模板已逐路径破坏条件；hasException/vecInactive 重叠等未确认域禁止随机扩展。
      - scenario: S-IDLE-OUT-OF-STATE-HANDSHAKES
        status: not-applicable
        reason: >-
          非对应状态 stray req_ready/idResp/resp 输入为有限状态×事件组合，定向模板已覆盖 idle 下全部 stray 输入无副作用。
      - scenario: S-DOMAIN-CONFORMANCE
        status: tested
        nodeid: tests/test_random_constrained.py::test_random_uncache_request_and_mmio_backpressure
        seed: 636817
      - scenario: S-DOMAIN-UNCONFIRMED-BOUNDARIES
        status: not-applicable
        reason: >-
          场景 deferred（R-DOMAIN open）：未确认编码 011/110、互斥、非对称 ready、背压输入变化与 credit 回绕无独立合同；随机不能扩大合法域或替代缺失的独立判据。
  review:
    run: results/20261226T020406Z-d04013bb
    source: ut_project/docs/spec/verification/DeqModule.md
    observation: 对当前签名全量 results/20261226T020406Z-d04013bb 按全量范围对账：97 PASS / 0 FAIL / 0 UNCERTAIN（23 selftest / 74 functional，seed=636817，build
      1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230）。结构与关系审计：UTProject audit groups/checkpoints/refine/random/static/static_validation/coverage_checks/comprehensive/line_coverage
      均 ok。需求/场景：design spec 7 behavior_groups、21 requirements（R-RESET/R-BACKPRESSURE/R-WB-HOLD/R-DOMAIN 为 open，其余 17 条 inferred，0
      条 confirmed；UTProject inspect 返回 document_mode=derive、documents={} 无独立输入资料）、21 checkpoints 与 verification spec 的 40 active
      场景/9 deferred 场景/behavior_matrix 一致；40 个 active 场景均由带 @pytest.mark.scenario 的 74 个真实 native 节点执行并逐字段独立比较，env.finish() 结清义务，无
      assert False/pass 占位。静态候选：13 项（ruled-out 3：S-SBQ-READY-1、S-SBUF-VALID-READY-1、S-DEBUGINFO-MMIO-1；out-of-domain 1：S-UNCACHE-ERR-PORT-1；unconfirmed
      9：S-WB-HOLD-1、S-CBO-ZERO-X16-1、S-VECINACTIVE-ENTRY-1、S-CBO-WRITEZERO-STALL-1、S-UNCACHE-ID-TRUNC-1、S-LANE1-MASK-1、S-UQ-LANE1-ADDR-1、S-EXC-CONCURRENT-1、S-RESET-ENTRIES-1；rtl
      0），当前全量无 FAIL 节点故无需 open/closed CASE 报告。功能覆盖：当前全量 functional-coverage.json 顶层 coverage=100.0、covered=true，G-RESET/G-CACHE/G-CREDIT/G-UNCACHE/G-CBO/G-WB/G-IDLE
      七组均 coverage=100、goal=100、goal_met=true、items_goal_met=true、has_illegal=false（samples 2300/2004），G-CACHE cross sbuf_occupancy_x_ready
      的 6 个 bin 全部命中，功能覆盖目标达成。原生覆盖审阅：line_coverage.run 与当前全量一致，line 125/127 有效 100%（2 justified）、branch 20/22 有效 100%（2 justified）、toggle
      4578/4629 有效 99.93%（51 justified + 3 optional，阈值 90%），58 个零点全部处置、gaps_total=0。设施自检：23 个 selftest 全 PASS，当前全量无设施自检失败；历史定向失败运行
      results/20261226T015419Z-6cd33200 的 2 个验证侧问题（CBO 非 zero 随机断言未确认的 S-WB-HOLD-CBO-EXC 保持义务、deq 随机抽到 0 次 store 时 require_offer
      触发 ZeroAcceptError）已在 results/20261226T015502Z-0abf87ec 修正并通过后并入当前全量。未确认依据/观察限制/必验 gap 持续披露：0 confirmed requirement、9 个
      deferred 场景、OBS-01..OBS-16 观察精度限制、credit/内部 FSM/队列占用无直接端口；本次为复核与证据对账，不构成硬件验收通过。
    next_action: 保持 9 个 deferred 场景与 inferred/open 合同、OBS-01..OBS-16 观察限制及 9 个 unconfirmed 静态候选为未证明；需负责人提供独立接口合同（复位取消、非对称 ready/valid
      保持、CBO.zero 编码与 cross16 组合、writeBack/exceptionInfo 背压保持与异常清除、vecInactive 互斥、Uncache id 与错误端口、MemoryType 边界、credit 回绕、并发
      FSM 合法域）后补定向比较并重跑全量；不得把功能/原生覆盖达标改写为硬件 PASS。
  line_coverage:
    run: results/20261226T020406Z-d04013bb
    source: ut_project/docs/spec/design/DeqModule.md
    observation: 已核对当前签名全量 results/20261226T020406Z-d04013bb（97 PASS / 0 FAIL，seed=636817）的原生计数与全部 58 个零点（line 2 / branch 2
      / toggle 54），并读取 build 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230 对应 RTL/wrapper 源行及 design spec
      OBS-01..OBS-16。与上一全量 results/20261226T015757Z-0dfec87b 双向对账：新增命中 6 个 toggle 零点（entries_0_addr[1],[2] 与 rdata1_memoryType[0],[1]
      的 DUT/top 两点），回零 0；由 2 个新增合法场景节点（test_refine_lane1_non_cacheable_memorytype_gate、test_refine_slot_rotation_uq_lane1_addr_low_bits，定向
      results/20261226T020343Z-77aba3d5 2 PASS）经独立 expected 比较命中。line 零点 2 个为 wrapper DPI finish 函数；branch 零点 2 个为生成 initial
      寄存器复位 else 分支；toggle 零点按 RTL 公式与 OBS-03/05/06/07 逐点归因为结构常量，剩余 2 个非必验 toggle 点（sbufferCreditCount[6]、lane1 wline）因 toggle
      阈值 90% 已达（98.83%）且缺独立合同记 optional。功能覆盖 7 组仍由本全量复核达标。
    next_action: 保留 justified/optional 依据与 58 个零点的原始计数；RTL/wrapper/构建或配置变化时按新全量重查；S-CREDIT-WRAP-DOMAIN、lane1 CBO 有效域与 OBS-01..OBS-16
      合同缺口继续由负责人确认，不把覆盖审阅等同于硬件验收。
    uncovered:
    - metric: branch
      build: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
      source: /home/piyan/XS/workspace/output/task-000039/workspace/DeqModule/EnterSbufferQueue.sv
      line: 248
      group:
        scope: source-line
      status: justified
      reason: EnterSbufferQueue.sv L248 的 else 分支位于 firtool 生成 initial 寄存器初始化块（L202-L264）的 if (reset) 内；该 initial 块仅在仿真 time
        0 执行一次，而测试环境在启动即驱动 reset=1 完成复位，因此非复位随机初始化 else 分支在 reset-at-boot 环境中不可达，不是功能分支。依据：DeqModule/EnterSbufferQueue.sv#L202-L264、R-RESET
        与 verification §3.2。
    - metric: branch
      build: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
      source: /home/piyan/XS/workspace/output/task-000039/workspace/ut_project/dut/DeqModule/DeqModule.sv
      line: 475
      group:
        scope: source-line
      status: justified
      reason: DeqModule.sv L475 的 else 分支位于 firtool 生成 initial 寄存器初始化块（L457-L487）的 if (reset) 内；该 initial 块仅在仿真 time 0 执行一次，而测试环境在启动即驱动
        reset=1 完成复位，因此非复位随机初始化 else 分支在 reset-at-boot 环境中不可达，不是功能分支。依据：ut_project/dut/DeqModule/DeqModule.sv#L457-L487、R-RESET
        与 verification §3.2。
    - metric: line
      build: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
      source: /home/piyan/XS/workspace/output/task-000039/workspace/ut_project/dut/DeqModule/DeqModule_top.sv
      line: 263
      status: justified
      reason: DeqModule_top.sv L262-L265 是 picker 生成 wrapper 的 DPI-C finish_PfBDHODefGE/$finish 定义，属于仿真收尾 harness 代码而非 DUT 行为；测试用例通过
        env.finish() 结清义务并由 conftest.py 的 dut.Finish() 释放 DUT，从不调用该 DPI finish 函数，因此 L263/L264 在合法测试流程中不可达。依据：ut_project/dut/DeqModule/DeqModule_top.sv#L262-L265
        与 ut_project/conftest.py#L44-L47。
    - metric: line
      build: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
      source: /home/piyan/XS/workspace/output/task-000039/workspace/ut_project/dut/DeqModule/DeqModule_top.sv
      line: 264
      status: justified
      reason: DeqModule_top.sv L262-L265 是 picker 生成 wrapper 的 DPI-C finish_PfBDHODefGE/$finish 定义，属于仿真收尾 harness 代码而非 DUT 行为；测试用例通过
        env.finish() 结清义务并由 conftest.py 的 dut.Finish() 释放 DUT，从不调用该 DPI finish 函数，因此 L263/L264 在合法测试流程中不可达。依据：ut_project/dut/DeqModule/DeqModule_top.sv#L262-L265
        与 ut_project/conftest.py#L44-L47。
    - metric: toggle
      build: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
      source: /home/piyan/XS/workspace/output/task-000039/workspace/DeqModule/EnterSbufferQueue.sv
      line: 51
      group:
        scope: source-line
      status: justified
      reason: io_fromDeqModule_0_bits_addr[0:1] 来自 DeqModule 对 lane0 的 16B 对齐拼接 {paddrHigh, vaddr[11:4], 4'b0000}（DeqModule.sv
        L494），低 4 位由 R-CACHE/R-LANE1/OBS-05 结构恒 0，永不翻转。
    - metric: toggle
      build: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
      source: /home/piyan/XS/workspace/output/task-000039/workspace/DeqModule/EnterSbufferQueue.sv
      line: 53
      group:
        scope: source-line
      status: justified
      reason: io_fromDeqModule_0_bits_vaddr[0:3] 来自 lane0 16B 对齐拼接 {vaddr[49:4], 4'b0000}（DeqModule.sv L498），低 4 位由 R-CACHE/OBS-05
        结构恒 0，永不翻转。
    - metric: toggle
      build: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
      source: /home/piyan/XS/workspace/output/task-000039/workspace/DeqModule/EnterSbufferQueue.sv
      line: 60
      group:
        scope: source-line
      status: optional
      reason: io_fromDeqModule_1_bits_wline 表达式为 ~cross16Byte_0 & isCbo_1 & (&cboType_1)；R-WLINE 规定 lane1 在全部有效路径（正常路径需 ~isCbo_1，拆分路径需
        cross16Byte_0=1）下 wline 恒 0，翻转仅可能来自不产生 lane1 请求的非法/未确认 lane1 CBO 输入。toggle 指标已达配置阈值 90%（当前 98.83%），该非必验缺口按 optional
        保留。
    - metric: toggle
      build: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
      source: /home/piyan/XS/workspace/output/task-000039/workspace/DeqModule/EnterSbufferQueue.sv
      line: 61
      group:
        scope: source-line
      status: justified
      reason: io_fromDeqModule_1_bits_vaddr[1] 来自 lane1 16B 对齐 vaddr（{vaddr[49:4],4'b0000} 或拆分第二段 +0x10），低 4 位由 R-LANE1/R-SPLIT/OBS-05
        结构恒 0，bit1 永不翻转。
    - metric: toggle
      build: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
      source: /home/piyan/XS/workspace/output/task-000039/workspace/DeqModule/EnterSbufferQueue.sv
      line: 69
      group:
        scope: source-line
      status: justified
      reason: io_toSbuffer_req_0_bits_addr[0:2] 由 FIFO 最老条目输出；lane1 仅在 lane0 有效时同拍排在其后入队（R-LANE1/R-SPLIT/R-BACKPRESSURE），port0
        始终承载 lane0 16B 对齐地址 {paddrHigh,vaddr[11:4],4'b0000}，低 4 位由 OBS-05 结构恒 0。
    - metric: toggle
      build: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
      source: /home/piyan/XS/workspace/output/task-000039/workspace/DeqModule/EnterSbufferQueue.sv
      line: 73
      group:
        scope: source-line
      status: justified
      reason: io_toSbuffer_req_1_bits_vaddr[1] 来自 lane1 16B 对齐 vaddr（{vaddr[49:4],4'b0000} 或拆分第二段 +0x10），低 4 位由 R-LANE1/R-SPLIT/OBS-05
        结构恒 0，bit1 永不翻转。
    - metric: toggle
      build: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
      source: /home/piyan/XS/workspace/output/task-000039/workspace/DeqModule/EnterSbufferQueue.sv
      line: 89
      group:
        scope: source-line
      status: justified
      reason: entries_0_vaddr[0] 由 lane0/lane1 对齐 vaddr（{vaddr[49:4],4'b0000}）或拆分第二段 +0x10 装载，低 4 位由 R-CACHE/R-LANE1/R-SPLIT/OBS-05
        结构恒 0。
    - metric: toggle
      build: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
      source: /home/piyan/XS/workspace/output/task-000039/workspace/DeqModule/EnterSbufferQueue.sv
      line: 94
      group:
        scope: source-line
      status: optional
      reason: entries_1_wline 只在 lane1 有效条目中承载 io_fromDeqModule_1_bits_wline；R-WLINE 规定 lane1 有效路径（正常 ~isCbo_1 或拆分 cross16Byte_0=1）下该值恒
        0，翻转仅可能来自不产生 lane1 请求的未确认 lane1 CBO 组合。toggle 指标已达配置阈值 90%（当前 98.83%），该非必验缺口按 optional 保留。
    - metric: toggle
      build: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
      source: /home/piyan/XS/workspace/output/task-000039/workspace/DeqModule/EnterSbufferQueue.sv
      line: 95
      group:
        scope: source-line
      status: justified
      reason: entries_1_vaddr[3] 由 lane1 对齐 vaddr 或拆分第二段 +0x10 装载，低 4 位由 R-LANE1/R-SPLIT/OBS-05 结构恒 0。
    - metric: toggle
      build: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
      source: /home/piyan/XS/workspace/output/task-000039/workspace/ut_project/dut/DeqModule/DeqModule.sv
      line: 92
      group:
        scope: source-line
      status: justified
      reason: io_toUncacheBuffer_req_bits_id[6] 由 R-UNCACHE 固定拼接 {1'b0, rdataPtrExt_0_value[5:0]}（DeqModule.sv L670），bit6 结构恒
        0（OBS-03），永不翻转。
    - metric: toggle
      build: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
      source: /home/piyan/XS/workspace/output/task-000039/workspace/ut_project/dut/DeqModule/DeqModule.sv
      line: 100
      group:
        scope: source-line
      status: justified
      reason: io_toDCache_req_bits_opcode[2] 由 R-CBO 固定拼接 {1'b0, cboType[1:0]}（DeqModule.sv L675），bit2 结构恒 0（OBS-06），永不翻转。
    - metric: toggle
      build: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
      source: /home/piyan/XS/workspace/output/task-000039/workspace/ut_project/dut/DeqModule/DeqModule.sv
      line: 101
      group:
        scope: source-line
      status: justified
      reason: io_toDCache_req_bits_address 高位 [63:48] 由 R-CBO 固定零扩展 {16'h0000, paddrHigh[35:0], vaddr[11:0]}（DeqModule.sv L676-L677）；本行零点的这些位均属恒
        0 的 16 位高段（OBS-06），永不翻转。
    - metric: toggle
      build: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
      source: /home/piyan/XS/workspace/output/task-000039/workspace/ut_project/dut/DeqModule/DeqModule.sv
      line: 112
      group:
        scope: source-line
      status: justified
      reason: io_writeToSbuffer_req_0_bits_addr[0:2] 经 FIFO 最老条目输出；port0 始终承载 lane0 16B 对齐地址（R-CACHE/R-BACKPRESSURE/OBS-05），低
        4 位结构恒 0。
    - metric: toggle
      build: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
      source: /home/piyan/XS/workspace/output/task-000039/workspace/ut_project/dut/DeqModule/DeqModule.sv
      line: 116
      group:
        scope: source-line
      status: justified
      reason: io_writeToSbuffer_req_1_bits_vaddr[1] 经 lane1 对齐 vaddr（正常或拆分第二段 +0x10）输出，低 4 位由 R-LANE1/R-SPLIT/OBS-05 结构恒 0。
    - metric: toggle
      build: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
      source: /home/piyan/XS/workspace/output/task-000039/workspace/ut_project/dut/DeqModule/DeqModule.sv
      line: 136
      group:
        scope: source-line
      status: justified
      reason: io_exceptionInfo_bits_vaddr 由 R-EXC 固定 50→64 零扩展 {14'h0000, rdataDataEntries_0_vaddr}（DeqModule.sv L698）；本行零点的
        [51],[52],[61],[62] 均属恒 0 的 14 位高段（OBS-07），永不翻转。
    - metric: toggle
      build: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
      source: /home/piyan/XS/workspace/output/task-000039/workspace/ut_project/dut/DeqModule/DeqModule.sv
      line: 344
      group:
        scope: source-line
      status: optional
      reason: sbufferCreditCount[6] 为 R-CREDIT 的 7 位内部 credit 寄存器最高位；OBS-11 说明 credit 无导出端口且 deqMask 阈值在 >=2 后饱和，bit6 翻转需累计
        >=64 回补，属于 deferred 的 S-CREDIT-WRAP-DOMAIN（缺独立 credit/回绕合同，无独立可观察 expected）。toggle 指标已达配置阈值 90%（当前 98.83%），该非必验缺口按 optional
        保留。
    - metric: toggle
      build: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
      source: /home/piyan/XS/workspace/output/task-000039/workspace/ut_project/dut/DeqModule/DeqModule_top.sv
      line: 49
      group:
        scope: source-line
      status: justified
      reason: DeqModule_top.sv L49 是 wrapper 对 DUT io_toUncacheBuffer_req_bits_id[6] 的同名直连端口；其源由 R-UNCACHE 固定拼接 {1'b0, rdataPtrExt_0_value[5:0]}，bit6
        结构恒 0（OBS-03）。
    - metric: toggle
      build: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
      source: /home/piyan/XS/workspace/output/task-000039/workspace/ut_project/dut/DeqModule/DeqModule_top.sv
      line: 57
      group:
        scope: source-line
      status: justified
      reason: DeqModule_top.sv L57 是 wrapper 对 DUT io_toDCache_req_bits_opcode[2] 的同名直连端口；其源由 R-CBO 固定拼接 {1'b0, cboType[1:0]}，bit2
        结构恒 0（OBS-06）。
    - metric: toggle
      build: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
      source: /home/piyan/XS/workspace/output/task-000039/workspace/ut_project/dut/DeqModule/DeqModule_top.sv
      line: 58
      group:
        scope: source-line
      status: justified
      reason: DeqModule_top.sv L58 是 wrapper 对 DUT io_toDCache_req_bits_address 的同名直连端口；高位 [63:48] 由 R-CBO 固定零扩展 {16'h0000,
        paddrHigh, vaddr[11:0]}，本行零点的这些位均属恒 0 高段（OBS-06）。
    - metric: toggle
      build: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
      source: /home/piyan/XS/workspace/output/task-000039/workspace/ut_project/dut/DeqModule/DeqModule_top.sv
      line: 69
      group:
        scope: source-line
      status: justified
      reason: DeqModule_top.sv L69 是 wrapper 对 DUT io_writeToSbuffer_req_0_bits_addr 的同名直连端口；port0 始终承载 lane0 16B 对齐地址，低 4 位由
        R-CACHE/R-BACKPRESSURE/OBS-05 结构恒 0。
    - metric: toggle
      build: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
      source: /home/piyan/XS/workspace/output/task-000039/workspace/ut_project/dut/DeqModule/DeqModule_top.sv
      line: 73
      group:
        scope: source-line
      status: justified
      reason: DeqModule_top.sv L73 是 wrapper 对 DUT io_writeToSbuffer_req_1_bits_vaddr 的同名直连端口；低 4 位由 R-LANE1/R-SPLIT/OBS-05
        结构恒 0。
    - metric: toggle
      build: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
      source: /home/piyan/XS/workspace/output/task-000039/workspace/ut_project/dut/DeqModule/DeqModule_top.sv
      line: 93
      group:
        scope: source-line
      status: justified
      reason: DeqModule_top.sv L93 是 wrapper 对 DUT io_exceptionInfo_bits_vaddr 的同名直连端口；由 R-EXC 固定 14 位零扩展，本行零点的 [51],[52],[61],[62]
        均属恒 0 高段（OBS-07）。
```
