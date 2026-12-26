
# BitMapFreeList_1 stage_evidence

```yaml
kind: stage_evidence
dut: "BitMapFreeList_1"
reviews:
  refine_tests:
    run: results/20261225T164604Z-441dd3a7
    source: ut_project/docs/spec/verification/BitMapFreeList_1.md#等价类与区分性样本
    observation: 当前签名全量 results/20261225T164604Z-441dd3a7（25 PASS / 0 FAIL / 0 ERROR，seed=381910，full_selection=true，含 static 与 random 节点）已复核：8 个正式功能覆盖组均
      goal=100%，samples>0、has_illegal=false、collection_complete=true，原 4 个未命中 bin（reset_state.allocateSlot_1.wrap_six、reset_state.allocateSlot_2.wrap_seven、alloc_delivery.allocateSlot_1.next_six、alloc_delivery.allocateSlot_2.third_seven）已由新增合法用例覆盖。逐场景断言与完成义务复核：S-RESET-BASIC
      两种合法初态各空拍比较；S-RESET-MID 两非初态历史异步复位前后比较；S-ALLOC-ORDER-SEQ 新增合法 56 槽 FIFO（混合 allocateCount=3/2 形成 [5,6,7] 前缀，全耗尽且模型/保留位图闭合）；S-ALLOC-ORDER-TIMING
      四组同拍与跨拍成对采样；S-PREFIX-EDGE 新增 windowCount=0..6 七态各覆盖合法 allocateCount=0 与上限并推进到 0；S-IDLE-HOLD 满窗与无重填源空拍；S-REFILL-ORDER
      1/2/3/≥4 候选与低/高/非连续编号升序选择；S-REFILL-LATENCY 四类拍初资格/一拍可见边界；S-CAPACITY-DRAIN 耗尽、仅余 1/2 与释放 1/2/全部恢复；S-OWNERSHIP-ROUNDS
      两轮 56 槽交付归还账本闭合。所有用例通过真实原生 DUT 与独立窗口模型逐有效 rank 比较，canAllocate=0 的 rank 不比较槽号，env.finish() 义务守恒。仍未验证/未确认：R-SPEC-CONFLICT
      独立批准设计规格缺失，全部动态结论仍为 inferred 候选；旧基线回收通道/validCount/empty 属 out-of-domain；windowCount 4/5/6 与 rank>=3 窗口尾部单拍不可见，需后续序列与模型闭合；S-ILLEGAL-PROBE-EXCLUDED
      不作通过信用。
    next_action: 保留 R-SPEC-CONFLICT 为 open 待设计 owner 提供批准规格；以当前签名全量为功能覆盖基线并保留已完成的原生覆盖与静态候选动态证据。
  random:
    source: ut_project/docs/spec/verification/BitMapFreeList_1.md#等价类与区分性样本
    observation: 对验证规格 14 个已声明场景逐项判断约束随机是否增加输入/历史/组合空间：7 个适用场景由新节点 tests/test_random_scenarios.py 的 3 个 @pytest.mark.random
      真实 DUT 用例覆盖，分别按合法 producer 域随机生成复位中历史、混合消费/重放/重填历史与两轮 56 槽容量/所有权历史；每拍与独立 BitMapWindowModel 比较有效 rank 槽号与 canAllocate，并核对所有权账本、保留位图和
      env.finish() 义务守恒。当前签名全量 results/20261225T164604Z-441dd3a7（25 PASS，full_selection=true，seed=381910）的 cases.json 与 receipt 核对：requested_seed=381910，三个节点
      declared_native_seed=381910，roles=["random"]，scenarios 与 @pytest.mark.scenario 一致；conftest/native_dut 通过 --toffee-ut-seed
      传入 +verilator+seed+381910 并写入 user_properties[toffee_ut_seed]，测试 _seed_for 逐节点断言该属性且随机序列由同一 seed 的 random.Random 确定性派生。其余
      7 个场景因取值简单可穷举、out-of-domain 或 deferred 未强造随机，均给出具体 reason。
    next_action: 保留当前签名全量 results/20261225T164604Z-441dd3a7 为功能覆盖基线；当前全量中三个随机节点均已以请求 seed=381910 实际执行通过，不替代 R-SPEC-CONFLICT 的独立批准规格缺口，继续保持该场景 deferred/open；交接阶段按实际全量证据核对。
    strategies:
    - scenario: S-RESET-BASIC
      status: not-applicable
      reason: 合法初态 freeBitmap 仅两种（0x3F 与全空闲）且复位后无历史空间，定向 test_api_reset_basic_two_legal_initial_states 已逐初态完成两次空拍比较；随机不增加输入或历史取值。
    - scenario: S-RESET-MID
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_reset_mid_histories
      seed: 381910
    - scenario: S-ALLOC-ORDER-SEQ
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_mixed_legal_workload
      seed: 381910
    - scenario: S-ALLOC-ORDER-TIMING
      status: not-applicable
      reason: allocateCount 合法取值仅 0..3 四个有限值，同拍组合输出不依赖输入的不变量与具体 freeBitmap 内容无关；定向用例已对 0/1/2/3 各配对 freeBitmap 变化并做同拍/跨拍采样，随机不增加区分性组合。
    - scenario: S-PREFIX-EDGE
      status: not-applicable
      reason: windowCount 仅 0..6 七个可达状态，每状态合法 allocateCount 为 0..min(windowCount,3) 有限；定向用例已到达全部七态各覆盖 0 与上限并通过耗尽闭合饱和盲区，随机不增加窗口状态或前缀取值。
    - scenario: S-IDLE-HOLD
      status: not-applicable
      reason: 无消费无重填前态只有满窗与无重填源两类成因，且 allocateCount 固定为 0；定向 test_api_idle_hold_full_window_and_no_refill_source 已对两类各做两个连续空拍比较，随机不增加前态类别。
    - scenario: S-REFILL-ORDER
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_mixed_legal_workload
      seed: 381910
    - scenario: S-REFILL-LATENCY
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_mixed_legal_workload
      seed: 381910
    - scenario: S-CAPACITY-DRAIN
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_capacity_and_ownership_rounds
      seed: 381910
    - scenario: S-OWNERSHIP-ROUNDS
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_capacity_and_ownership_rounds
      seed: 381910
    - scenario: S-LEGAL-DOMAIN-GUARD
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_mixed_legal_workload
      seed: 381910
    - scenario: S-ILLEGAL-PROBE-EXCLUDED
      status: not-applicable
      reason: 该场景为 out-of-domain 非法输入探针，不在正常功能合同内；随机生成器仅按合法 producer 域构造请求并在发射前由独立模型核对合法域，不生成非法样本，故随机无适用对象。
    - scenario: S-SPEC-CONFLICT-DEFERRED
      status: not-applicable
      reason: 该场景因缺独立批准设计规格保持 deferred/gap，无独立正确性判据；随机不能替代缺失的独立 expected，不构造通过样本，保持待设计 owner 提供批准规格。
    - scenario: S-OLD-BASELINE-OOD
      status: not-applicable
      reason: 该场景为 out-of-domain 旧基线延迟回收通道/validCount/empty 行为，当前 BitMapFreeList_1 端口与实现不存在对应信号；随机不产生当前 DUT 不存在的域的激励。
  line_coverage:
    run: results/20261225T164604Z-441dd3a7
    source: ut_project/docs/spec/design/BitMapFreeList_1.md#接口、参数与版本
    observation: 已核对当前签名全量 results/20261225T164604Z-441dd3a7（25 PASS / 0 FAIL / 0 ERROR，full_selection=true，seed=381910，build
      74de36cd…）的原生 line 254 点/252 命中、branch 16/15、toggle 1129/1126 及全部 6 个实际零点。与上一份全量 results/20261225T145147Z-dca6de79（同构建，旧全量 seed=205344，21 PASS）按原生覆盖点双向对账：toggle 新增命中 19 点（L692/704/710/716/722/752/803/809/821/845/863/869/881/906/912/930/948/960/990），无回零点；line
      与 branch 零点集合未变。全部零点逐项处置：生成顶层封装停机函数 2 行、initial 寄存器初始化 else 支路 1 点、模 6 指针 4-bit 扩展和 bit[3] 常量 3 点，均按独立规格/源码结构归因为不适用并保留原始计数。
    next_action: 保留 justified 处置与原始计数；若 RTL、顶层封装、构建配置或测试签名变化则重新采集并核对零点。R-SPEC-CONFLICT 独立批准规格缺口保持 open，不因本覆盖审阅关闭。
    uncovered:
    - metric: branch
      build: 74de36cdfa869298237d86a123fb015a8a1a2972635454cb31b5ab46da4ff2f9
      source: /home/piyan/XS/workspace/output/task-000023/workspace/ut_project/dut/BitMapFreeList_1/BitMapFreeList_1.sv
      line: 1562
      group:
        scope: source-line
      status: justified
      reason: L1562 的 else 支路仅属于 ENABLE_INITIAL_REG_ 的 initial 寄存器初始化块（L1538-1578）中的 if (reset) 判定，是仿真零时刻初始化代码而非运行时顺序 RTL。合法启动合同要求从高有效复位定义初态开始（R-RESET/S-RESET-BASIC：reset
        保持至少一个时钟沿），测试首次求值前驱动 reset=1，故只走 true 支路；在 t=0 取 else 会跳过复位初始化并留下未定义/随机寄存器值，既违反合法前提也没有独立 expected，不能作为合法功能激励。
    - metric: line
      build: 74de36cdfa869298237d86a123fb015a8a1a2972635454cb31b5ab46da4ff2f9
      source: /home/piyan/XS/workspace/output/task-000023/workspace/ut_project/dut/BitMapFreeList_1/BitMapFreeList_1_top.sv
      line: 41
      status: justified
      reason: L41 是构建生成的验证顶层封装 BitMapFreeList_1_top.sv 内 DPI-C 导出函数 finish_IKfNExCngkh 的定义行，仅仿真停机生命周期胶水，不是设计输入 BitMapFreeList_1/BitMapFreeList_1.sv
        的 DUT 功能 RTL；设计规格接口、参数与版本明确 DUT 顶层与来源为 BitMapFreeList_1.sv 的 module BitMapFreeList_1，验证规格观察点仅为 io_allocateSlot_0..2/io_canAllocate_0..2；该封装行不承担本层功能覆盖义务。
    - metric: line
      build: 74de36cdfa869298237d86a123fb015a8a1a2972635454cb31b5ab46da4ff2f9
      source: /home/piyan/XS/workspace/output/task-000023/workspace/ut_project/dut/BitMapFreeList_1/BitMapFreeList_1_top.sv
      line: 42
      status: justified
      reason: L42 是生成顶层封装导出停机函数 finish_IKfNExCngkh 的函数体 $finish，属于 Verilator/Toffee 仿真收尾生命周期而非 DUT 功能 RTL；设计输入 RTL 不含此顶层封装，测试通过
        native Finish() 清理，本层功能合同与观察点不覆盖该停机行。
    - metric: toggle
      build: 74de36cdfa869298237d86a123fb015a8a1a2972635454cb31b5ab46da4ff2f9
      source: /home/piyan/XS/workspace/output/task-000023/workspace/ut_project/dut/BitMapFreeList_1/BitMapFreeList_1.sv
      line: 71
      group:
        scope: source-line
      status: justified
      reason: L71 的 readPtrs_new_value_1=4'({1'h0,headPtr_value}+4'h1) 的 bit[3] 仅在 headPtr_value=7 时为 1；FreeList.scala L41/L42/L50/L100
        定义 headPtr 为 CircularQueuePtr(windowSize=6) 的模 6 指针（合法值 0..5），设计规格接口、参数与版本与 OBS-PTR 亦记录其为模 6 指针值；合法 headPtr∈0..5 时 4-bit
        和∈1..6，bit[3] 恒 0 不可翻转，需非法指针 6/7 才可达。
    - metric: toggle
      build: 74de36cdfa869298237d86a123fb015a8a1a2972635454cb31b5ab46da4ff2f9
      source: /home/piyan/XS/workspace/output/task-000023/workspace/ut_project/dut/BitMapFreeList_1/BitMapFreeList_1.sv
      line: 73
      group:
        scope: source-line
      status: justified
      reason: L73 的 readPtrs_new_value_2=4'({1'h0,headPtr_value}+4'h2) 的 bit[3] 仅在 headPtr_value∈{6,7} 时为 1；模 6 窗口指针 headPtr
        的合法状态值为 0..5（FreeList.scala L41/L42/L50/L100 与设计规格 OBS-PTR），合法时 4-bit 和∈2..7，bit[3] 恒 0；L1348-1351 的 wrap 逻辑也把 headPtr
        保持在 0..5，故该翻转位在合法域内不可达。
    - metric: toggle
      build: 74de36cdfa869298237d86a123fb015a8a1a2972635454cb31b5ab46da4ff2f9
      source: /home/piyan/XS/workspace/output/task-000023/workspace/ut_project/dut/BitMapFreeList_1/BitMapFreeList_1.sv
      line: 1095
      group:
        scope: source-line
      status: justified
      reason: L1095 的 writePtr_new_value_1=4'(_GEN_235+4'h1)（_GEN_235={1'h0,tailPtr_value}，SV L999）的 bit[3] 仅在 tailPtr_value=7
        时为 1；tailPtr 为 CircularQueuePtr(windowSize=6) 模 6 指针，合法值 0..5（FreeList.scala L43-47/L95/L101，设计规格 OBS-PTR），合法时 4-bit
        和∈1..6，bit[3] 恒 0；L1352-1355 的 wrap 逻辑保证 tailPtr 保持 0..5，故该翻转位在合法域内不可达。
  review:
    run: results/20261225T164604Z-441dd3a7
    source: ut_project/docs/spec/verification/BitMapFreeList_1.md#观察点、禁止副作用与未证明范围
    observation: 当前签名全量 results/20261225T164604Z-441dd3a7（25 PASS / 0 FAIL / 0 ERROR，full_selection=true，seed=381910，build 74de36cd…）已按全量范围复核，并依次调用 UTProject(audit) 的 groups/checkpoints/refine/random 均返回 ok；8 个正式功能覆盖组 goal=100%、coverage=100%、samples=54..577、has_illegal=false、collection_complete=true（reset_state/alloc_delivery 的 sampling_backend=native，其余组为 manual，均无 fallback）；原生 line 254 点/252 命中、branch 16/15、toggle 1129/1126，6 个实际零点均按独立依据登记 justified 并保留原始计数。14 个已声明场景与行为矩阵逐项对账：全部 active 场景均由真实 DUT 节点覆盖（api/template/random/static），三个 @pytest.mark.random 节点在 cases.json 中 declared_native_seed=381910 且与 requested_seed=381910 一致，scenarios 标注与验证规格相符；S-SPEC-CONFLICT-DEFERRED 因缺独立批准设计规格保持 deferred/gap，S-ILLEGAL-PROBE-EXCLUDED 与 S-OLD-BASELINE-OOD 为 out-of-domain，其余 not-applicable 随机策略保留具体 reason。静态审阅候选 S-WRAP-1/S-REFILL-CAP-1/S-MASK-1 均以真实运行与独立模型对账排除（ruled-out），无开放 Bug 报告；refine_tests、random、line_coverage 复核已对齐当前 run，line_coverage 的零点处置继续适用。残余与未确认项如实披露：R-SPEC-CONFLICT 为 open（derive 模式无独立批准规格，全部 requirements 为 inferred/open，动态 PASS 仅针对候选语义，不构成独立确认的硬件通过）；windowCount 4/5/6 与 rank>=3 窗口尾部为单拍观察盲区，reservedMask/指针不可直接读，导出 SV 移除 XSError 断言；上层 LoadQueueRAW 责任与旧基线行为 out-of-domain。当前无真实 FAIL，但独立规格依据缺口未解决，不能将残余登记或 Check 通过等同于硬件验收通过。
    next_action: 请设计 owner 提供与当前 BitMapFreeList_1 版本一致的批准设计规格或确认当前 RTL 语义；确认后复核受影响 requirements/scenarios 与独立 expected，并重新核验受影响的运行与覆盖；确认前保持 R-SPEC-CONFLICT open 并在交付报告如实披露性质与范围限制。
```
