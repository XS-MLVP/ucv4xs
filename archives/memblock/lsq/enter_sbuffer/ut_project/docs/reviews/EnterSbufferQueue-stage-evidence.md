
# EnterSbufferQueue stage_evidence

```yaml
kind: stage_evidence
dut: "EnterSbufferQueue"
reviews:
  refine_tests:
    run: results/20261225T175403Z-1706ca8a
    source: ut_project/docs/spec/verification/EnterSbufferQueue.md#场景与完成义务
    observation: 当前全量 41 PASS/0 FAIL/0 UNCERTAIN（含 13+3 basic API、6 scenario_templates、17 env selftest、2 coverage selftest）；30
      个 active 场景均绑定真实原生 DUT 用例并由独立 UID/payload/credit 账本与 FIFO 模型比较有效 lane、ready 容量 2-n+d、empty、io_deqPtrMove 门控与排空义务；新增
      old_false_new_true 同拍复用、3+ 拍背压、valid=0 payload 噪声用例并扩展 reset near-edge 相位观察与静态域拒绝采样。当前签名全量功能覆盖 9 个正式组全部 100%（含全部 cross，goal_met=true，samples
      合计 5248）；无效 lane payload、R-RESET-EDGE、R-RESET-DATA-OPEN、R-DOMAIN-LEGAL、full/freeCount 与 prefetch/vecValid 观察缺口保持 open/inferred
      残余。
    next_action: 保留上述 open/inferred 残余；后续阶段按 CoverageInfo 逐项审阅原生 line/branch 零点并生成交付汇总，不将当前功能覆盖达标等同于硬件全部通过。
  random:
    source: ut_project/docs/spec/verification/EnterSbufferQueue.md#场景与完成义务
    observation: 逐场景判断 30 个 active 场景的随机必要性：S-CONCURRENT-CONSERVE 与 S-CONCURRENT-THROUGHPUT 的 64 拍/12 拍带种子流量需要随机 payload、credit
      与合法前缀组合扩大输入和历史空间，由 @pytest.mark.random 真实原生 DUT 节点覆盖，请求 seed=563577、declared_native_seed=563577、捕获 stdout 均记录 seed=563577，定向运行
      results/20261225T173010Z-777d641b 与当前全量 results/20261225T175403Z-1706ca8a 均 PASS；其余 28 个场景合法状态空间有限（2 物理槽、2 路前缀接口、3 组合法
      ready 前缀与单比特 credit），定向用例已穷举关键交叉或为 open 观察项，随机不增加可区分输入、历史或组合空间。种子接线核对：conftest.py 从 --toffee-ut-seed 读取 seed 并构造 DUTEnterSbufferQueue(+verilator+seed+{seed})，DUTEnterSbufferQueue.__init__
      将 *args 原样转交 DutUnifiedBase(*args)；未发现随机暴露的真实 FAIL。
    next_action: 保留两个 @pytest.mark.random 节点的精确 nodeid 与 seed=563577 对账；不为其余 28 个可穷举/open 场景强造随机测试；随机不替代定向关键组合或缺失的独立 expected；R-RESET-EDGE、R-RESET-DATA-OPEN、R-DOMAIN-LEGAL
      与观察缺口保持既有残余。
    strategies:
    - scenario: S-RESET-IDLE
      status: not-applicable
      reason: 复位前态仅空闲/在途两类，释放后新 UID 流程由定向 test_reset_cancels_outstanding_and_new_request_completes 与 test_reset_edge_phase_observation
        覆盖，随机不增加输入或历史空间。
    - scenario: S-RESET-OUTSTANDING
      status: not-applicable
      reason: 在途 1/2 项与 lane0 credit=false、lane1 credit=true 组合由定向复位用例穷举；请求数固定为 0/1/2，随机不增加可区分历史。
    - scenario: S-RESET-EDGE
      status: not-applicable
      reason: R-RESET-EDGE 为 open 观察项，只记录 falling-stable 与 near-edge 确定相位端口值，无已确认可随机化的合法合同域，随机不增加独立依据。
    - scenario: S-RESET-DATA
      status: not-applicable
      reason: 只比较 valid lane payload，无效 lane 保持 open 不比较；有效 payload 已由 walking/回绕定向用例覆盖，随机不改变观察义务。
    - scenario: S-DOMAIN-STATIC
      status: not-applicable
      reason: 静态合法域与非法 valid/ready 前缀及越宽 payload 拒绝由定向用例穷举，动态只允许合法前缀，随机不增加静态拒绝样本或独立合同。
    - scenario: S-ADMIT-READY
      status: not-applicable
      reason: 合法状态空间有限：n∈{0,1,2}、合法 ready 前缀 (0,0)/(1,0)/(1,1) 与 valid 前缀 (0,0)/(1,0)/(1,1)；定向用例已逐组合核对容量 2-n+d，随机不增加组合空间。
    - scenario: S-ADMIT-SINGLE
      status: not-applicable
      reason: 单路接受与消费的最小事务由定向用例固定答案覆盖，状态转移唯一，随机不增加输入或历史分支。
    - scenario: S-ADMIT-DUAL
      status: not-applicable
      reason: 双路同拍接受与按序消费由定向用例覆盖，lane0 credit 两种取值与 lane1 固定 true 已穷举，随机不增加可区分行为。
    - scenario: S-ADMIT-PARTIAL
      status: not-applicable
      reason: 队列 1 项且 d=0 的容量 1 部分接受与 lane0 重排前态由定向用例覆盖，未握手重排分支唯一，随机不增加历史。
    - scenario: S-ADMIT-BLOCKED
      status: not-applicable
      reason: 满队列 d=0 阻塞与恢复后重提由定向用例覆盖，容量 0 状态唯一，随机不增加输入组合。
    - scenario: S-ORDER-FIFO
      status: not-applicable
      reason: 2 槽 FIFO 的顺序与回绕由定向用例覆盖 3+ UID 回绕，物理槽位数固定，随机不增加顺序状态空间。
    - scenario: S-ORDER-COMPACT
      status: not-applicable
      reason: 仅消费 lane0 后旧第二项压紧到 lane0 的路径唯一，由定向用例覆盖，随机不增加可区分行为。
    - scenario: S-ORDER-NO-BYPASS
      status: not-applicable
      reason: 空队列与满队列同拍出入两类前态由定向用例覆盖，接受拍无直通与边沿后可见是固定时序检查，随机不增加历史。
    - scenario: S-ORDER-EMPTY
      status: not-applicable
      reason: n=0/1/2 的逐拍 empty 与满队列同拍等量出入由定向用例覆盖，排队数状态有限，随机不增加输入组合。
    - scenario: S-HOLD-BACKPRESSURE
      status: not-applicable
      reason: 背压 2/3+ 拍稳定与恢复消费由定向用例覆盖，背压拍数不改变保持/恢复不变量，随机不增加可区分时序域。
    - scenario: S-REUSE-ONE-ONE
      status: not-applicable
      reason: n=1,d=1 同拍一进一出由定向用例覆盖，容量与 credit 组合有限，随机不增加分支。
    - scenario: S-REUSE-TWO-TWO
      status: not-applicable
      reason: n=2,d=2 同拍两进两出由定向用例覆盖，四个 UID 独立记账路径固定，随机不增加组合。
    - scenario: S-REUSE-ONE-TWO
      status: not-applicable
      reason: n=1,d=1 同拍一出一进二由定向用例覆盖，两个可用槽与接受顺序固定，随机不增加输入空间。
    - scenario: S-REUSE-TWO-ONE
      status: not-applicable
      reason: n=2,d=1 同拍一出二进一与压紧由定向用例覆盖，旧 lane1 压紧与新 UID 位置固定，随机不增加历史。
    - scenario: S-REUSE-FULL
      status: not-applicable
      reason: 满队列 d=0/1/2 与 valid (0,0)/(1,1) 由定向用例穷举，合法 ready 前缀仅三组，随机不增加组合空间。
    - scenario: S-CREDIT-PRESERVE
      status: not-applicable
      reason: lane0 credit=false/true 与 lane1 固定 true 在背压、压紧、复用路径由定向用例覆盖，credit 仅单比特，随机不增加取值空间。
    - scenario: S-CREDIT-SPLIT-PAIR
      status: not-applicable
      reason: 半写对同拍消费总 credit 为 1 由定向用例覆盖，两半顺序与脉冲归属固定，随机不增加历史。
    - scenario: S-CREDIT-SPLIT-SEPARATE
      status: not-applicable
      reason: 半写对分拍与压紧路径由定向用例覆盖，跨拍 credit 归属唯一，随机不增加可区分序列。
    - scenario: S-CREDIT-ZERO
      status: not-applicable
      reason: credit=false 单请求消费无脉冲由定向用例覆盖，单比特取值穷举，随机不增加输入。
    - scenario: S-CREDIT-SAME-CYCLE
      status: not-applicable
      reason: 旧 true/新 false 与旧 false/新 true 两组新旧 credit 前态由定向用例穷举，随机不增加组合。
    - scenario: S-PAYLOAD-WALK
      status: not-applicable
      reason: walking one/zero 与全 0/全 1 位模式由定向用例对 5 个字段逐位覆盖，随机不提供更强边界模式且不增加可区分路径。
    - scenario: S-PAYLOAD-ROTATE
      status: not-applicable
      reason: 槽位回绕与压紧由定向用例覆盖 4+ UID 不同 payload 路径，物理槽固定为 2，随机不增加身份/槽位组合。
    - scenario: S-IDLE-NOISE
      status: not-applicable
      reason: 禁用 valid=0 时 payload 与 ready 噪声由定向用例覆盖全 0/全 1 翻转且 DUT 不写入、不改变占用；噪声取值无独立输出差异，随机不增加可区分行为。
    - scenario: S-CONCURRENT-CONSERVE
      status: tested
      nodeid: tests/test_scenario_templates.py::test_concurrent_random_uid_conservation
    - scenario: S-CONCURRENT-THROUGHPUT
      status: tested
      nodeid: tests/test_scenario_templates.py::test_concurrent_sustained_throughput
  line_coverage:
    run: results/20261225T175403Z-1706ca8a
    source: ut_project/docs/spec/design/EnterSbufferQueue.md#覆盖目标与退出约定
    observation: 已用 UTProject(action=runs) 与 CoverageInfo 核对当前签名全量 results/20261225T175403Z-1706ca8a（41 PASS/0 FAIL/0 UNCERTAIN）唯一构建
      5158987ac28af311e2883df9381eb464fc63fb71547e2e8c4c5818f0fb1fa5d7：line 75 点/63 命中（84%）、branch 8 点/7 命中（87.5%）、toggle 2482/2482（100%）。逐项核对全部
      13 个已采集零点：12 个 line 零点为 EnterSbufferQueue.sv:249-258（CIRCT 生成 `ifdef ENABLE_INITIAL_REG_`/`ifndef SYNTHESIS` 的寄存器初始化 initial
      块内 `if(reset)` 真分支）与 EnterSbufferQueue_top.sv:89-90（picker 生成 DPI-C $finish 导出函数）；唯一 branch 零点为 EnterSbufferQueue.sv:248
      的 `if(reset)` 真路径（S 248-258）。核对 RTL 异步复位 always 块 165-201 行已覆盖并与 reset 定向用例 PASS 对应；上述零点均为当前构建与 Toffee/Verilator 生命周期下不可达的生成胶水点，非
      DUT 功能合同缺口。未删除 bin、未降低或修改任何覆盖阈值。
    next_action: 保留上述 justified 依据与原始计数；若后续改变 DUT 顶层/构建（如定义 SYNTHESIS 或使 reset 在时刻 0 生效）或改变 Finish 生成方式，应重新运行全量并复核这些点。当前排除 justified
      点后有效覆盖率为 line 63/63=100%（阈值 99%）、branch 7/7=100%（阈值 99%）、toggle 100%（阈值 90%）。
    uncovered:
    - metric: branch
      build: 5158987ac28af311e2883df9381eb464fc63fb71547e2e8c4c5818f0fb1fa5d7
      source: /home/piyan/XS/workspace/output/task-000035/workspace/ut_project/dut/EnterSbufferQueue/EnterSbufferQueue.sv
      line: 248
      group:
        scope: source-line
      status: justified
      reason: 该 branch 零点是 initial 块内 `if (reset)` 的真路径（S 248-258），对应上述 EnterSbufferQueue.sv:249-258 初始化行；该 initial 仅在时刻 0 执行一次，当前顶层
        reset 默认 0 且构造完成前无法置高，当前全量下 else 路径计数 34、true 路径计数 0。复位合同由已覆盖的异步复位 always 块（169-201 行）和 reset 场景用例验证，故此生成初始化分支在当前构建下不可达、依据不适用。
    - metric: line
      build: 5158987ac28af311e2883df9381eb464fc63fb71547e2e8c4c5818f0fb1fa5d7
      source: /home/piyan/XS/workspace/output/task-000035/workspace/ut_project/dut/EnterSbufferQueue/EnterSbufferQueue.sv
      line: 249
      status: justified
      reason: 这些物理行是 CIRCT 生成的 `ifndef SYNTHESIS` 寄存器初始化 initial 块内 `if (reset)` 真分支（EnterSbufferQueue.sv:202-264），只在仿真时刻 0
        且 reset=1 时执行一次；当前顶层 reset 为默认 0（EnterSbufferQueue_top.sv:1-38），DUTEnterSbufferQueue.__init__ 先构造 DutUnifiedBase（dut/EnterSbufferQueue/__init__.py:22-24）后才由
        conftest.py:23-28 驱动 reset=1，当前构建与合法激励时序下无法在时刻 0 置高 reset（当前全量 41 个用例均执行 reset=1 后该块计数仍为 0）。实际异步复位 always 块（169-201
        行）已覆盖且由复位定向用例验证；这些生成初始化行属当前构建不可达、依据不适用，非必验功能缺口。
    - metric: line
      build: 5158987ac28af311e2883df9381eb464fc63fb71547e2e8c4c5818f0fb1fa5d7
      source: /home/piyan/XS/workspace/output/task-000035/workspace/ut_project/dut/EnterSbufferQueue/EnterSbufferQueue.sv
      line: 250
      status: justified
      reason: 这些物理行是 CIRCT 生成的 `ifndef SYNTHESIS` 寄存器初始化 initial 块内 `if (reset)` 真分支（EnterSbufferQueue.sv:202-264），只在仿真时刻 0
        且 reset=1 时执行一次；当前顶层 reset 为默认 0（EnterSbufferQueue_top.sv:1-38），DUTEnterSbufferQueue.__init__ 先构造 DutUnifiedBase（dut/EnterSbufferQueue/__init__.py:22-24）后才由
        conftest.py:23-28 驱动 reset=1，当前构建与合法激励时序下无法在时刻 0 置高 reset（当前全量 41 个用例均执行 reset=1 后该块计数仍为 0）。实际异步复位 always 块（169-201
        行）已覆盖且由复位定向用例验证；这些生成初始化行属当前构建不可达、依据不适用，非必验功能缺口。
    - metric: line
      build: 5158987ac28af311e2883df9381eb464fc63fb71547e2e8c4c5818f0fb1fa5d7
      source: /home/piyan/XS/workspace/output/task-000035/workspace/ut_project/dut/EnterSbufferQueue/EnterSbufferQueue.sv
      line: 251
      status: justified
      reason: 这些物理行是 CIRCT 生成的 `ifndef SYNTHESIS` 寄存器初始化 initial 块内 `if (reset)` 真分支（EnterSbufferQueue.sv:202-264），只在仿真时刻 0
        且 reset=1 时执行一次；当前顶层 reset 为默认 0（EnterSbufferQueue_top.sv:1-38），DUTEnterSbufferQueue.__init__ 先构造 DutUnifiedBase（dut/EnterSbufferQueue/__init__.py:22-24）后才由
        conftest.py:23-28 驱动 reset=1，当前构建与合法激励时序下无法在时刻 0 置高 reset（当前全量 41 个用例均执行 reset=1 后该块计数仍为 0）。实际异步复位 always 块（169-201
        行）已覆盖且由复位定向用例验证；这些生成初始化行属当前构建不可达、依据不适用，非必验功能缺口。
    - metric: line
      build: 5158987ac28af311e2883df9381eb464fc63fb71547e2e8c4c5818f0fb1fa5d7
      source: /home/piyan/XS/workspace/output/task-000035/workspace/ut_project/dut/EnterSbufferQueue/EnterSbufferQueue.sv
      line: 252
      status: justified
      reason: 这些物理行是 CIRCT 生成的 `ifndef SYNTHESIS` 寄存器初始化 initial 块内 `if (reset)` 真分支（EnterSbufferQueue.sv:202-264），只在仿真时刻 0
        且 reset=1 时执行一次；当前顶层 reset 为默认 0（EnterSbufferQueue_top.sv:1-38），DUTEnterSbufferQueue.__init__ 先构造 DutUnifiedBase（dut/EnterSbufferQueue/__init__.py:22-24）后才由
        conftest.py:23-28 驱动 reset=1，当前构建与合法激励时序下无法在时刻 0 置高 reset（当前全量 41 个用例均执行 reset=1 后该块计数仍为 0）。实际异步复位 always 块（169-201
        行）已覆盖且由复位定向用例验证；这些生成初始化行属当前构建不可达、依据不适用，非必验功能缺口。
    - metric: line
      build: 5158987ac28af311e2883df9381eb464fc63fb71547e2e8c4c5818f0fb1fa5d7
      source: /home/piyan/XS/workspace/output/task-000035/workspace/ut_project/dut/EnterSbufferQueue/EnterSbufferQueue.sv
      line: 253
      status: justified
      reason: 这些物理行是 CIRCT 生成的 `ifndef SYNTHESIS` 寄存器初始化 initial 块内 `if (reset)` 真分支（EnterSbufferQueue.sv:202-264），只在仿真时刻 0
        且 reset=1 时执行一次；当前顶层 reset 为默认 0（EnterSbufferQueue_top.sv:1-38），DUTEnterSbufferQueue.__init__ 先构造 DutUnifiedBase（dut/EnterSbufferQueue/__init__.py:22-24）后才由
        conftest.py:23-28 驱动 reset=1，当前构建与合法激励时序下无法在时刻 0 置高 reset（当前全量 41 个用例均执行 reset=1 后该块计数仍为 0）。实际异步复位 always 块（169-201
        行）已覆盖且由复位定向用例验证；这些生成初始化行属当前构建不可达、依据不适用，非必验功能缺口。
    - metric: line
      build: 5158987ac28af311e2883df9381eb464fc63fb71547e2e8c4c5818f0fb1fa5d7
      source: /home/piyan/XS/workspace/output/task-000035/workspace/ut_project/dut/EnterSbufferQueue/EnterSbufferQueue.sv
      line: 254
      status: justified
      reason: 这些物理行是 CIRCT 生成的 `ifndef SYNTHESIS` 寄存器初始化 initial 块内 `if (reset)` 真分支（EnterSbufferQueue.sv:202-264），只在仿真时刻 0
        且 reset=1 时执行一次；当前顶层 reset 为默认 0（EnterSbufferQueue_top.sv:1-38），DUTEnterSbufferQueue.__init__ 先构造 DutUnifiedBase（dut/EnterSbufferQueue/__init__.py:22-24）后才由
        conftest.py:23-28 驱动 reset=1，当前构建与合法激励时序下无法在时刻 0 置高 reset（当前全量 41 个用例均执行 reset=1 后该块计数仍为 0）。实际异步复位 always 块（169-201
        行）已覆盖且由复位定向用例验证；这些生成初始化行属当前构建不可达、依据不适用，非必验功能缺口。
    - metric: line
      build: 5158987ac28af311e2883df9381eb464fc63fb71547e2e8c4c5818f0fb1fa5d7
      source: /home/piyan/XS/workspace/output/task-000035/workspace/ut_project/dut/EnterSbufferQueue/EnterSbufferQueue.sv
      line: 255
      status: justified
      reason: 这些物理行是 CIRCT 生成的 `ifndef SYNTHESIS` 寄存器初始化 initial 块内 `if (reset)` 真分支（EnterSbufferQueue.sv:202-264），只在仿真时刻 0
        且 reset=1 时执行一次；当前顶层 reset 为默认 0（EnterSbufferQueue_top.sv:1-38），DUTEnterSbufferQueue.__init__ 先构造 DutUnifiedBase（dut/EnterSbufferQueue/__init__.py:22-24）后才由
        conftest.py:23-28 驱动 reset=1，当前构建与合法激励时序下无法在时刻 0 置高 reset（当前全量 41 个用例均执行 reset=1 后该块计数仍为 0）。实际异步复位 always 块（169-201
        行）已覆盖且由复位定向用例验证；这些生成初始化行属当前构建不可达、依据不适用，非必验功能缺口。
    - metric: line
      build: 5158987ac28af311e2883df9381eb464fc63fb71547e2e8c4c5818f0fb1fa5d7
      source: /home/piyan/XS/workspace/output/task-000035/workspace/ut_project/dut/EnterSbufferQueue/EnterSbufferQueue.sv
      line: 256
      status: justified
      reason: 这些物理行是 CIRCT 生成的 `ifndef SYNTHESIS` 寄存器初始化 initial 块内 `if (reset)` 真分支（EnterSbufferQueue.sv:202-264），只在仿真时刻 0
        且 reset=1 时执行一次；当前顶层 reset 为默认 0（EnterSbufferQueue_top.sv:1-38），DUTEnterSbufferQueue.__init__ 先构造 DutUnifiedBase（dut/EnterSbufferQueue/__init__.py:22-24）后才由
        conftest.py:23-28 驱动 reset=1，当前构建与合法激励时序下无法在时刻 0 置高 reset（当前全量 41 个用例均执行 reset=1 后该块计数仍为 0）。实际异步复位 always 块（169-201
        行）已覆盖且由复位定向用例验证；这些生成初始化行属当前构建不可达、依据不适用，非必验功能缺口。
    - metric: line
      build: 5158987ac28af311e2883df9381eb464fc63fb71547e2e8c4c5818f0fb1fa5d7
      source: /home/piyan/XS/workspace/output/task-000035/workspace/ut_project/dut/EnterSbufferQueue/EnterSbufferQueue.sv
      line: 257
      status: justified
      reason: 这些物理行是 CIRCT 生成的 `ifndef SYNTHESIS` 寄存器初始化 initial 块内 `if (reset)` 真分支（EnterSbufferQueue.sv:202-264），只在仿真时刻 0
        且 reset=1 时执行一次；当前顶层 reset 为默认 0（EnterSbufferQueue_top.sv:1-38），DUTEnterSbufferQueue.__init__ 先构造 DutUnifiedBase（dut/EnterSbufferQueue/__init__.py:22-24）后才由
        conftest.py:23-28 驱动 reset=1，当前构建与合法激励时序下无法在时刻 0 置高 reset（当前全量 41 个用例均执行 reset=1 后该块计数仍为 0）。实际异步复位 always 块（169-201
        行）已覆盖且由复位定向用例验证；这些生成初始化行属当前构建不可达、依据不适用，非必验功能缺口。
    - metric: line
      build: 5158987ac28af311e2883df9381eb464fc63fb71547e2e8c4c5818f0fb1fa5d7
      source: /home/piyan/XS/workspace/output/task-000035/workspace/ut_project/dut/EnterSbufferQueue/EnterSbufferQueue.sv
      line: 258
      status: justified
      reason: 这些物理行是 CIRCT 生成的 `ifndef SYNTHESIS` 寄存器初始化 initial 块内 `if (reset)` 真分支（EnterSbufferQueue.sv:202-264），只在仿真时刻 0
        且 reset=1 时执行一次；当前顶层 reset 为默认 0（EnterSbufferQueue_top.sv:1-38），DUTEnterSbufferQueue.__init__ 先构造 DutUnifiedBase（dut/EnterSbufferQueue/__init__.py:22-24）后才由
        conftest.py:23-28 驱动 reset=1，当前构建与合法激励时序下无法在时刻 0 置高 reset（当前全量 41 个用例均执行 reset=1 后该块计数仍为 0）。实际异步复位 always 块（169-201
        行）已覆盖且由复位定向用例验证；这些生成初始化行属当前构建不可达、依据不适用，非必验功能缺口。
    - metric: line
      build: 5158987ac28af311e2883df9381eb464fc63fb71547e2e8c4c5818f0fb1fa5d7
      source: /home/piyan/XS/workspace/output/task-000035/workspace/ut_project/dut/EnterSbufferQueue/EnterSbufferQueue_top.sv
      line: 89
      status: justified
      reason: 两行是 picker 生成的顶层结束胶水 `export "DPI-C" function finish_PfBDHOZEvJ8` / `$finish`（EnterSbufferQueue_top.sv:88-91），不属于设计规格基线模块
        EnterSbufferQueue.sv 的功能逻辑（design/EnterSbufferQueue.md 覆盖目标以 EnterSbufferQueue.sv 行覆盖为基线）。当前 41 个用例 fixture teardown
        均调用 DUTEnterSbufferQueue.Finish→DutUnifiedBase.Finish（dut/EnterSbufferQueue/__init__.py:299-302、libUT_EnterSbufferQueue.py:343-344）释放模型，但该生成导出函数行计数为
        0，说明当前 Toffee/Verilator Finish 路径不经此 DPI 导出函数；其仅为仿真器终止胶水，当前构建下不可达且无 DUT 行为可验，属依据不适用。
    - metric: line
      build: 5158987ac28af311e2883df9381eb464fc63fb71547e2e8c4c5818f0fb1fa5d7
      source: /home/piyan/XS/workspace/output/task-000035/workspace/ut_project/dut/EnterSbufferQueue/EnterSbufferQueue_top.sv
      line: 90
      status: justified
      reason: 两行是 picker 生成的顶层结束胶水 `export "DPI-C" function finish_PfBDHOZEvJ8` / `$finish`（EnterSbufferQueue_top.sv:88-91），不属于设计规格基线模块
        EnterSbufferQueue.sv 的功能逻辑（design/EnterSbufferQueue.md 覆盖目标以 EnterSbufferQueue.sv 行覆盖为基线）。当前 41 个用例 fixture teardown
        均调用 DUTEnterSbufferQueue.Finish→DutUnifiedBase.Finish（dut/EnterSbufferQueue/__init__.py:299-302、libUT_EnterSbufferQueue.py:343-344）释放模型，但该生成导出函数行计数为
        0，说明当前 Toffee/Verilator Finish 路径不经此 DPI 导出函数；其仅为仿真器终止胶水，当前构建下不可达且无 DUT 行为可验，属依据不适用。
  review:
    run: results/20261225T175403Z-1706ca8a
    source: ut_project/docs/spec/verification/EnterSbufferQueue.md#退出与残余
    observation: 已按全量范围复核当前签名全量 results/20261225T175403Z-1706ca8a（seed=563577，full_selection=true，41 PASS/0 FAIL/0 UNCERTAIN，22 个非 selftest 功能用例 + 19 个环境/覆盖自检）；依次调用 UTProject(action=audit) 核对 groups、checkpoints、refine、random、static 与 comprehensive 通过，line_coverage 审阅已改绑当前运行并复核 13 个零点的精确 build/source/line 与 justified 依据；当前全量 functional-coverage.json 报告 coverage=100.0、covered=true，9 个正式组（reset/admit/order/hold/reuse/credit/payload/idle/concurrent）全部达标且 13 个零点保持同一构建 5158987ac28af311e2883df9381eb464fc63fb71547e2e8c4c5818f0fb1fa5d7 与相同计数（line 63/75、branch 7/8、toggle 2482/2482）；无输入文档故无需 line_map；refine_tests 与 line_coverage 条目已改绑当前运行，random 两个 @pytest.mark.random 节点声明与捕获 seed 均为 563577；残余 R-RESET-EDGE、R-RESET-DATA-OPEN、R-DOMAIN-LEGAL、full/freeCount 与 prefetch/vecValid 观察缺口保持 open/inferred，未发现真实 FAIL 或违反退出约定项，与自动汇总结论无冲突。
    next_action: 保留上述 open/inferred 残余与 justified 原生零点依据，在交付汇总中逐项披露已验证范围与局限，不宣称整个 EnterSbufferQueue 硬件全部通过；后续取得独立复位、无效 lane 与 Sbuffer 接口合同后再关闭相应 open 项。
```


## 追溯与残余

- 高风险需求追溯示例：R-CREDIT-SAME-CYCLE -> S-CREDIT-SAME-CYCLE -> `tests/test_basic_api.py::test_same_cycle_reuse_no_bypass_and_credit_isolation` 与 `tests/test_basic_api.py::test_same_cycle_reuse_old_false_new_true_credit`；独立 expected 来自输入握手沿保存的 credit 账本，比较点在输出 fire 拍的 `io_deqPtrMove_0/1`，完成义务由 `env.finish()` 排空结清；同轮全量 `results/20261225T175403Z-1706ca8a` 中两者 PASS。
- 场景覆盖对账：30 个 active 场景均映射到 22 个非 selftest 功能用例（16 个 basic API + 6 个 scenario templates）；19 个环境/覆盖自检不计入功能覆盖信用。
- 残余：R-RESET-EDGE（open，独立复位合同未确认）、R-RESET-DATA-OPEN（open，无效 lane payload 不比较）、R-DOMAIN-LEGAL（open，ready 前缀来源未确认）、full/freeCount 与 prefetch/vecValid 未导出观察缺口。原生覆盖 13 个零点（EnterSbufferQueue.sv:249-258 与 branch 248、EnterSbufferQueue_top.sv:89-90）已在 `line_coverage` 条目逐项登记 `justified` 并引用当前构建与验证生命周期依据；未新增/删除 bin，未修改阈值；这些 open 残余不因原生覆盖审阅完成而关闭，不宣称硬件全部通过。
