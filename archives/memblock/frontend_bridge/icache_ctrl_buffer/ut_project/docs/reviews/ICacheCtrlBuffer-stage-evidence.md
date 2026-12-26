
# ICacheCtrlBuffer 分阶段复核证据

## 来源与范围

本文件记录 ICacheCtrlBuffer 在 derive 模式下各阶段的真实运行与复核结果。当前已记录 15-refine_test_cases_based_on_functional_points（按功能点补充测试）、17-generate_random_test_cases（有约束的随机场景）与 18-line_coverage_analysis_and_improvement（原生行/分支/翻转覆盖复盘）的复核。依据为签名运行 results/20261225T121416Z-175f98af（阶段 15 全量）、results/20261225T123346Z-e2ee6f94（阶段 17 定向随机，seed=7）的用例结果、functional-coverage.json 功能覆盖报告、设计/验证规格以及测试源码。所有行为要求仍为 inferred/open，不构成已确认硬件通过结论。

## 按功能点补充测试与逐场景断言复核

### 当前签名全量与覆盖

当前全量运行 results/20261225T121416Z-175f98af 为完整选择（full_selection=true），共 42 个用例 PASS（24 个 active 场景测试 + 1 个 reset 可观察边界补充测试 + 17 个 selftest/envcheck/覆盖自检等非功能 selftest 节点），0 FAIL/ERROR/UNCERTAIN/SKIP。功能覆盖 JSON 显示总体 coverage=100.0、covered=true；5 个正式组 a_buffer、d_buffer、reset、independence、field_boundary 均达到 goal=100%，没有未命中 bin、非法命中或采集不完整。

此前签名全量 results/20261225T120402Z-fc641f33 显示 41 PASS、总体 90%、reset 组 50%（empty_observed=24，inflight_observed=0）。缺失点原因是刚进入复位时的在途条目观察从未被合法触发，而非采样后端缺失。已确认当前 reset 组覆盖来自真实 DUT 端口观察路径（Monitor 同一 DriveStable 快照调用 coverage.sample_cycle），不是自检合成样本。

### 新增补充测试

在 ut_project/tests/test_api_functional.py 末尾新增 test_api_reset_observable_recovery（@pytest.mark.api，不带已 deferred 的场景标签）：

- 先在 A/D 消费者各自停住（out_ready=0 / in_ready=0）时通过合法握手接受 A 两笔与 D 两笔在途事务，确认 outstanding 分别为 2 且 delivered=0；
- 通过 env.reset(cycles=4) 在确有在途条目时异步断言并释放 reset，触发 C-RESET 的 inflight 观察 bin；
- 复位释放后检查实际端口空态电平（a_in_ready=1、a_out_valid=0、d_out_ready=1、d_in_valid=0）；
- 随后放开消费者，注入新的合法 A 请求与 D 响应，使用独立输入历史/两级 FIFO 模型核对 expected/observed 字段、最小 2 拍延迟、恰好交付一次、无剩余条目，并以 finish(observe_cycles=4) 完成静默观察。
- 测试文档明确不声称 O-3 未确认的系统级在途取消语义、部分写入终态、RAM 未初始化可见性或释放后准入拍边界；这些仍留在 deferred 的 S-RESET-BOUNDARY 与 open O-3 中，因此不将 S-RESET-BOUNDARY 改标 active/PASS。

定向验证 results/20261225T121254Z-b051e3ad 中该节点 PASS（1 PASS），且该定向运行的 reset 组覆盖达到 100%（empty_observed=1、inflight_observed=1）。随后在批次稳定后发布一次完整运行 results/20261225T121416Z-175f98af。

### 逐场景断言、合法域与完成义务复核

- 24 个 active 场景（S-A-ORDER-BASIC/BACKPRESSURE/POINTER-WRAP、S-A-CAPACITY-FULL/EMPTY、S-A-BACKPRESSURE-HOLD/LIMIT、S-A-FIELDS-PATTERNS、S-A-NO-BYPASS-EMPTY/FULL、S-A-SIMUL-STEADY、D 通道 12 个对称场景、S-INDEP-A-STALL-D-FLOW、S-INDEP-D-STALL-A-FLOW）均在 ut_project/tests/test_api_functional.py 有唯一 @pytest.mark.scenario 入口，仅经 env 事务 API 驱动真实 DUTICacheCtrlBuffer。
- 断言复核：每个场景核对实际接受/交付计数、首响应相位（no-bypass 空态 out_valid=0、满态 enq_ready=0、最小接受沿到交付沿 >=2 拍）、背压期 payload 稳定与容量上限 4、字段全/走 1/交替/唯一模式按位比较、同拍入出队吞吐、跨通道独立性；预期来自输入握手历史与独立两级 FIFO 模型，不读取 DUT 内部指针或输出反推。
- 完成义务复核：每个场景以 env.finish(timeout_cycles, observe_cycles=4) 核对 producer 队列与模型 outstanding 全部结清、accepted==delivered 逐身份一次、观察窗口内无额外输出和无副作用。测试文件中无 assert False 占位、无 skip/xfail 掩盖失败。
- 新增 reset 可观察边界测试同样按上述独立历史/模型比较与完成义务执行；其 PASS 只代表可观察空态与复位后新事务流在当前推断模型下通过，不代表 S-RESET-BOUNDARY 系统语义通过。
- 规格覆盖一致性：设计规格 16 条 requirement 与 16 个 checkpoint 均有场景或显式处置；coverage.py 中 5 组/21 覆盖点的 bin 与 CHECKPOINT_TRACEABILITY 保持一致，test_coverage_selftest 与 test_scenarios_selftest 在本次全量中 PASS。

### 仍未验证项与残余

- S-RESET-BOUNDARY（deferred/gap，open O-3）：在途条目取消语义、部分写入条目的终态、RAM 未初始化内容的可见性、复位释放后准入拍边界仍缺独立复位/协议合同；当前仅执行并记录可观察空态与复位后新事务流，待设计 owner/协议 owner 提供本地复位合同后补定向比较。
- S-FIELD-A-CROP（deferred/gap，open O-2）：A 通道导出端口无 param/corrupt 位，无法在本层证明其端到端透传；需设计 owner 提供接口合同或合法观察路径。
- S-FIELD-D-ZERO（deferred/gap，open O-2）：D 输入侧无 param/sink/denied/corrupt 源字段，恒零只是结构观察，裁剪是否为预期切点需设计 owner 确认。
- O-1 独立行为合同与 BufferParams.default 具体值、O-4 TileLink/上游合法输入域与 producer 约束、O-5 版本基线、O-6 验收口径选择均保持 open，当前行为要求 basis 保持 inferred/open；不将本轮 PASS 或功能覆盖 100% 表述为已确认硬件通过或根因确认。

### 约束随机场景（阶段 17）

- 按 behavior-equivalence 方法逐场景判断 27 个已声明场景的随机策略：8 个场景新增 @pytest.mark.random 真实 DUT 用例于 ut_project/tests/test_api_random.py（A/D 字段随机 payload、A/D 随机多段背压、A/D 随机指针回绕长流、A/D 一侧停住时的随机跨通道交错），19 个固定边界或 deferred/gap 场景记录 not-applicable 理由。
- 定向运行 results/20261225T123346Z-e2ee6f94（seed=7）中 8 个随机节点全部 PASS，0 FAIL/ERROR；cases.json 记录 roles=[random]、declared_native_seed=7、requested_seed=7、native_duts 为 DUTICacheCtrlBuffer。
- conftest.py 的 native_dut fixture 读取 --toffee-ut-seed 并以 +verilator+seed+<seed> 传给 DUTICacheCtrlBuffer；tests/test_api_random.py 用同一 seed 驱动 Python random.Random，保证定向与全量可复现。
- 随机用例只经 env 事务 API 驱动合法输入域，字段比较来自接受输入历史与 checker 内独立两级 FIFO 模型，均以 finish(observe_cycles=4) 结清；未发现真实 FAIL，未改变 O-1..O-6 与 deferred 场景的结论。

```yaml
kind: stage_evidence
dut: ICacheCtrlBuffer
reviews:
  refine_tests:
    run: results/20261225T121416Z-175f98af
    source: ut_project/docs/spec/verification/ICacheCtrlBuffer.md
    observation: "当前签名全量 results/20261225T121416Z-175f98af 为完整选择 42 PASS、0 FAIL/ERROR/UNCERTAIN/SKIP；功能覆盖总体 100%（a_buffer/d_buffer/reset/independence/field_boundary 均 100%，无非法命中/采集不完整）。已逐场景复核 24 个 active 场景的合法输入、独立输入历史/FIFO 预期、逐字段比较、最小 2 拍/容量/背压/无直通/同拍/独立性断言及 finish(observe_cycles=4) 完成义务；新增 test_api_reset_observable_recovery 仅在复位时有在途条目（A/D 各 2 项）、检查释放后空态电平并验证复位后新 A/D 事务字段与结清，定向运行 results/20261225T121254Z-b051e3ad PASS 且 reset 组 100%（empty_observed=1, inflight_observed=1）。S-RESET-BOUNDARY 系统级取消/部分写入/RAM 可见性/准入拍、S-FIELD-A-CROP、S-FIELD-D-ZERO 与 O-1..O-6 仍未验证并保持 deferred/open；本轮覆盖与 PASS 不代表已确认硬件通过。"
    next_action: "保留当前功能覆盖 100% 的全量证据用于后续阶段；就 O-1/O-2/O-3/O-4/O-5/O-6 向设计 owner/协议 owner/用户取得本地独立合同或确认后，再补 S-RESET-BOUNDARY、S-FIELD-A-CROP、S-FIELD-D-ZERO 的定向比较并复验相关覆盖与审阅。"
  random:
    source: ut_project/docs/spec/verification/ICacheCtrlBuffer.md
    observation: 已按 behavior-equivalence 方法逐场景判断随机是否增加输入、历史或组合空间，并对 27 个已声明场景记录策略：8 个场景（A/D 字段随机 payload、A/D 随机多段背压与指针回绕流、A/D
      一侧停住时的随机跨通道交错）新增 @pytest.mark.random 真实 DUT 用例 tests/test_api_random.py，其余 19 个固定边界或 deferred/gap 场景以非空理由记 not-applicable。定向运行
      results/20261225T123346Z-e2ee6f94（seed=7）中 8 个随机节点全部 PASS；cases.json 记录 roles=[random]、declared_native_seed=7、requested_seed=7
      且 native_duts 为 DUTICacheCtrlBuffer。conftest.py 将请求 seed 以 +verilator+seed+<seed> 传入 DUTICacheCtrlBuffer 构造器，随机测试使用同一
      --toffee-ut-seed 驱动 Python RNG；预期字段来自接受输入历史与 checker 内独立两级 FIFO 模型，每例以 finish(observe_cycles=4) 结清。所有行为要求仍为 inferred/open，未将随机
      PASS 表述为独立合同确认。
    next_action: 保留定向随机证据；后续全局复核/交付前如需当前完整证据，运行 RunToffee(seed=7) 取得包含随机节点的全量并复核节点与 seed；继续等待 O-1..O-6 独立合同以关闭 deferred 场景。
    strategies:
    - scenario: S-A-ORDER-BASIC
      status: not-applicable
      reason: 基本顺序场景只定义空态单条与短连续流，合法历史可由定向用例穷举；随机 payload 取值已由 S-A-FIELDS-PATTERNS 随机测试覆盖，随机不增加该场景的顺序语义空间。
    - scenario: S-A-ORDER-BACKPRESSURE
      status: tested
      nodeid: tests/test_api_random.py::test_random_a_order_backpressure
      seed: 7
    - scenario: S-A-POINTER-WRAP
      status: tested
      nodeid: tests/test_api_random.py::test_random_a_pointer_wrap
      seed: 7
    - scenario: S-A-CAPACITY-FULL
      status: not-applicable
      reason: 容量边界固定为 4 项满态与第 5 项拒绝，定向用例已逐项构造；随机不改变容量边界判定，payload 取值由字段随机测试覆盖。
    - scenario: S-A-CAPACITY-EMPTY
      status: not-applicable
      reason: 空态电平与单条 2 拍首响应相位是固定边界；随机不增加空态观察空间。
    - scenario: S-A-BACKPRESSURE-HOLD
      status: not-applicable
      reason: 背压期间 valid/payload 保持由确定性多拍观察验证；随机 payload 已由 S-A-FIELDS-PATTERNS 随机测试覆盖，随机 ready 序列已由 S-A-ORDER-BACKPRESSURE
        随机测试覆盖，本场景保持不变量无需重复随机化。
    - scenario: S-A-BACKPRESSURE-LIMIT
      status: not-applicable
      reason: 容量上限 4 与各占用水平 1/2/3/4 已由定向用例逐一构造，随机不增加边界组合。
    - scenario: S-A-FIELDS-PATTERNS
      status: tested
      nodeid: tests/test_api_random.py::test_random_a_fields_patterns
      seed: 7
    - scenario: S-A-NO-BYPASS-EMPTY
      status: not-applicable
      reason: 空态同拍入队无组合直通与最小 2 拍相位是固定时序边界，定向用例逐拍采样；随机不增加该边界空间。
    - scenario: S-A-NO-BYPASS-FULL
      status: not-applicable
      reason: 满态同拍出队仍拒绝入队为固定单拍边界，定向用例已逐拍核对；随机不增加边界组合。
    - scenario: S-A-SIMUL-STEADY
      status: not-applicable
      reason: 同拍入出队稳态吞吐为固定时序性质，定向用例已覆盖预填 1/2 项与连续同拍；随机 payload 已由字段随机覆盖，随机 backpressure 已由顺序随机覆盖。
    - scenario: S-D-ORDER-BASIC
      status: not-applicable
      reason: D 基本顺序场景只定义空态单条与短连续流，合法历史可由定向用例穷举；随机 payload 取值已由 S-D-FIELDS-PATTERNS 随机测试覆盖，随机不增加该场景的顺序语义空间。
    - scenario: S-D-ORDER-BACKPRESSURE
      status: tested
      nodeid: tests/test_api_random.py::test_random_d_order_backpressure
      seed: 7
    - scenario: S-D-POINTER-WRAP
      status: tested
      nodeid: tests/test_api_random.py::test_random_d_pointer_wrap
      seed: 7
    - scenario: S-D-CAPACITY-FULL
      status: not-applicable
      reason: D 容量边界固定为 4 项满态与第 5 项拒绝，定向用例已逐项构造；随机不改变容量边界判定，payload 取值由字段随机测试覆盖。
    - scenario: S-D-CAPACITY-EMPTY
      status: not-applicable
      reason: D 空态电平与单条 2 拍首响应相位是固定边界；随机不增加空态观察空间。
    - scenario: S-D-BACKPRESSURE-HOLD
      status: not-applicable
      reason: D 背压期间 valid/payload 保持由确定性多拍观察验证；随机 payload 已由 S-D-FIELDS-PATTERNS 随机测试覆盖，随机 ready 序列已由 S-D-ORDER-BACKPRESSURE
        随机测试覆盖，本场景保持不变量无需重复随机化。
    - scenario: S-D-BACKPRESSURE-LIMIT
      status: not-applicable
      reason: D 容量上限 4 与各占用水平 1/2/3/4 已由定向用例逐一构造，随机不增加边界组合。
    - scenario: S-D-FIELDS-PATTERNS
      status: tested
      nodeid: tests/test_api_random.py::test_random_d_fields_patterns
      seed: 7
    - scenario: S-D-NO-BYPASS-EMPTY
      status: not-applicable
      reason: D 空态同拍入队无组合直通与最小 2 拍相位是固定时序边界，定向用例逐拍采样；随机不增加该边界空间。
    - scenario: S-D-NO-BYPASS-FULL
      status: not-applicable
      reason: D 满态同拍出队仍拒绝入队为固定单拍边界，定向用例已逐拍核对；随机不增加边界组合。
    - scenario: S-D-SIMUL-STEADY
      status: not-applicable
      reason: D 同拍入出队稳态吞吐为固定时序性质，定向用例已覆盖预填 1/2 项与连续同拍；随机 payload 已由字段随机覆盖，随机 backpressure 已由顺序随机覆盖。
    - scenario: S-INDEP-A-STALL-D-FLOW
      status: tested
      nodeid: tests/test_api_random.py::test_random_indep_a_stall_d_flow
      seed: 7
    - scenario: S-INDEP-D-STALL-A-FLOW
      status: tested
      nodeid: tests/test_api_random.py::test_random_indep_d_stall_a_flow
      seed: 7
    - scenario: S-RESET-BOUNDARY
      status: not-applicable
      reason: 场景为 deferred/gap（O-3 复位合同未确认）；随机不能替代缺失的独立复位/取消判据，先待设计/协议 owner 提供合同。
    - scenario: S-FIELD-A-CROP
      status: not-applicable
      reason: 场景为 deferred/gap（O-2 接口合同未确认），A 导出端口无 param/corrupt 位；随机不能创造独立可观察判据。
    - scenario: S-FIELD-D-ZERO
      status: not-applicable
      reason: 场景为 deferred/gap（O-2 接口合同未确认），D 恒零字段仅为结构观察；随机不能替代独立接口合同。
  line_coverage:
    run: results/20261225T123926Z-a0383812
    source: ut_project/docs/spec/verification/ICacheCtrlBuffer.md
    observation: 已核对当前签名全量 results/20261225T123926Z-a0383812（51 PASS, full_selection=true, seed=7）的原生计数：line 45/47、branch 22/24、toggle
      2009/2012（build 0e469587abd8e8f4a3a419a6c0ad3a716cc1e58ada1cfe6b8b560c4295e38ab3，缺行数据构建为 0）。7 个零点逐项核对并均以独立结构/环境依据处置：line
      93-94 为构建包装器导出的 DPI-C $finish 收尾钩子（非 DUT RTL，ToffeeUT/env 不调用）；branch 110（A、D 各一）为 initial 寄存器初始化块 `if (reset)` 的 else
      侧，env 在时间 0 以 initial=True 驱动 reset=1，else 仅在起始 reset=0（破坏初始化协议）时可达；toggle R0_en 固定 1'h1、D 参数位（Memory[0][74]、auto_in_d_bits_param[0]
      及其顶层端口）因顶层无 D param 输入且 RTL 将 D 队列输入 param 恒接 2'h0 而不可能由合法激励置 1。与前一全量 results/20261225T122137Z-540e7888 双向对账：旧零点 R0_en(A)、R0_en(D)、W0_data[74]、Memory[1][75]
      在新全量已命中，新零点 Memory[0][74]、ICacheCtrlBuffer.sv:18 与 ICacheCtrlBuffer_top.sv:19 的 auto_in_d_bits_param[0] 属于同一 D param[0]
      结构常量路径，已重新逐点核对并保留 justified。
    next_action: 保留当前全量逐点处置；若 RTL、顶层端口或构建包装器变化（新增 D param 源、复位/收尾路径变化或构建重建）则按影响范围重新核对零点与阈值；当前 7 个 justified 点排除后 line 45/45、branch
      22/22、toggle 2009/2009 有效覆盖均达阈值。
    uncovered:
    - metric: branch
      build: 0e469587abd8e8f4a3a419a6c0ad3a716cc1e58ada1cfe6b8b560c4295e38ab3
      source: /home/piyan/XS/workspace/output/task-000018/workspace/ICacheCtrlBuffer/Queue2_TLBundleA_9.sv
      line: 110
      group:
        scope: source-line
      status: justified
      reason: 该零点为 ENABLE_INITIAL_REG_ 下 initial 块第 100-115 行 `if (reset)` 的 else 侧（第 110 行），是仿真初始化寄存器代码而非功能时序逻辑。ut_project/env/__init__.py
        的 _reset_driver 以 initial=True 在起始驱动 reset=1，且 conftest 的 env fixture 入口调用 env.reset()；else 分支仅在仿真初始评估时 reset=0 才可达，而起始不复位会跳过生成的寄存器初始化并违反初始复位协议，故在合法运行中不可达。
    - metric: branch
      build: 0e469587abd8e8f4a3a419a6c0ad3a716cc1e58ada1cfe6b8b560c4295e38ab3
      source: /home/piyan/XS/workspace/output/task-000018/workspace/ICacheCtrlBuffer/Queue2_TLBundleD_10.sv
      line: 110
      group:
        scope: source-line
      status: justified
      reason: 与 A 队列同源：第 100-115 行 initial 块仅用于 ENABLE_INITIAL_REG_ 下寄存器初始化，第 110 行 `if (reset)` 的 else 侧只能在初始评估 reset=0 时执行。env
        在起始以 LevelDriver initial=True 驱动 reset=1 并调用 env.reset()（ut_project/env/__init__.py、conftest.py）；起始 reset=0 会跳过初始化并违反复位协议，不构成合法激励，故不可达。
    - metric: line
      build: 0e469587abd8e8f4a3a419a6c0ad3a716cc1e58ada1cfe6b8b560c4295e38ab3
      source: /home/piyan/XS/workspace/output/task-000018/workspace/ut_project/dut/ICacheCtrlBuffer/ICacheCtrlBuffer_top.sv
      line: 93
      status: justified
      reason: ICacheCtrlBuffer_top.sv 是 BuildToffeeDUT 生成的构建包装器而非设计 RTL；第 92-95 行是 export DPI-C 的 finish_PfBDHOjhYtf 收尾钩子，仅在外部通过该
        DPI 函数请求结束仿真时执行 $finish。ut_project 的测试/环境/selftest 与 ToffeeUT runner 均不调用该函数（conftest 与 dut/ICacheCtrlBuffer/__init__.py
        的 dut.Finish 走 DutUnifiedBase_Finish 绑定，全仓无 finish_PfBDHOjhYtf 引用），属于仿真器/构建设施收尾代码，不承载 ICacheCtrlBuffer 行为，合法功能激励下不可达。
    - metric: line
      build: 0e469587abd8e8f4a3a419a6c0ad3a716cc1e58ada1cfe6b8b560c4295e38ab3
      source: /home/piyan/XS/workspace/output/task-000018/workspace/ut_project/dut/ICacheCtrlBuffer/ICacheCtrlBuffer_top.sv
      line: 94
      status: justified
      reason: ICacheCtrlBuffer_top.sv 是 BuildToffeeDUT 生成的构建包装器而非设计 RTL；第 92-95 行是 export DPI-C 的 finish_PfBDHOjhYtf 收尾钩子，仅在外部通过该
        DPI 函数请求结束仿真时执行 $finish。ut_project 的测试/环境/selftest 与 ToffeeUT runner 均不调用该函数（conftest 与 dut/ICacheCtrlBuffer/__init__.py
        的 dut.Finish 走 DutUnifiedBase_Finish 绑定，全仓无 finish_PfBDHOjhYtf 引用），属于仿真器/构建设施收尾代码，不承载 ICacheCtrlBuffer 行为，合法功能激励下不可达。
    - metric: toggle
      build: 0e469587abd8e8f4a3a419a6c0ad3a716cc1e58ada1cfe6b8b560c4295e38ab3
      source: /home/piyan/XS/workspace/output/task-000018/workspace/ICacheCtrlBuffer/ram_2x80.sv
      line: 71
      group:
        scope: source-line
      status: justified
      reason: 该零点 Memory[0][74] 是 D 队列 RAM 字 bit74（param[0] 通道：Queue2_TLBundleD_10.sv 第 128-136 行写拼接与第 141 行 R0_data[75:74]->param
        定义，bit74 对应 param[0]）。顶层 ICacheCtrlBuffer 输入端口不含 auto_out_d_bits_param（ICacheCtrlBuffer.sv 第 34-38 行），RTL 将 nodeIn_d_q
        的 io_enq_bits_param 恒接 2'h0（ICacheCtrlBuffer.sv 第 115 行）；nodeIn_d_q_1 的写数据来自 nodeIn_d_q 的合法出队项，其 param 恒为 0。因此任何合法激励都无法向该
        bit 写入 1，Memory[0][74] 无翻转来源。
    - metric: toggle
      build: 0e469587abd8e8f4a3a419a6c0ad3a716cc1e58ada1cfe6b8b560c4295e38ab3
      source: /home/piyan/XS/workspace/output/task-000018/workspace/ut_project/dut/ICacheCtrlBuffer/ICacheCtrlBuffer.sv
      line: 18
      group:
        scope: source-line
      status: justified
      reason: 该零点为 DUT 输出端口 auto_in_d_bits_param[0]（ICacheCtrlBuffer.sv 第 18 行；BuildToffeeDUT 构建源副本与 ICacheCtrlBuffer/ICacheCtrlBuffer.sv
        同内容 sha256 91c73e66...）。它由 D 队列读数据 R0_data[74]（param[0]）经两级 Queue 输出再经 ICacheCtrlBuffer.sv 第 149 行驱动；顶层无 auto_out_d_bits_param
        输入端口且 RTL 将 nodeIn_d_q 输入 param 固定 2'h0（同文件第 115 行），合法事务中所有写入该通路的 param 位均为 0，输出位恒 0，无合法激励可使其翻转。
    - metric: toggle
      build: 0e469587abd8e8f4a3a419a6c0ad3a716cc1e58ada1cfe6b8b560c4295e38ab3
      source: /home/piyan/XS/workspace/output/task-000018/workspace/ut_project/dut/ICacheCtrlBuffer/ICacheCtrlBuffer_top.sv
      line: 19
      group:
        scope: source-line
      status: justified
      reason: 该零点为构建包装器端口 auto_in_d_bits_param[0]（ICacheCtrlBuffer_top.sv 第 19 行），直连 ICacheCtrlBuffer 的同名输出（第 57 行）。该输出由 D 队列
        param 通路驱动，而 D 顶层输入无 param 字段且 RTL 将 D 队列输入 param 恒接 2'h0（ICacheCtrlBuffer.sv 第 115 行），合法激励下输出恒 0，因此包装器端口无翻转来源。
  review:
    run: results/20261225T123926Z-a0383812
    source: ut_project/docs/spec/verification/ICacheCtrlBuffer.md
    observation: "综合复核基于当前签名全量 results/20261225T123926Z-a0383812（51 PASS = 34 functional + 17 selftest，0 FAIL/ERROR/UNCERTAIN/SKIP，full_selection=true，seed=7，build 0e469587abd8e8f4a3a419a6c0ad3a716cc1e58ada1cfe6b8b560c4295e38ab3）；UTProject audit 的 groups、checkpoints、refine、line_map、random、comprehensive 均通过。对账：16 条 requirement 全部 unconfirmed（13 条 inferred 含 12 条 A/D 主动行为与 REQ-INDEPENDENCE，3 条 open：REQ-RESET、REQ-FIELD-A-CROP、REQ-FIELD-D-ZERO；derive 模式缺独立合同 O-1..O-6）；27 个已声明场景中 24 个 active 均有唯一 @pytest.mark.scenario 入口并经真实 DUT 运行通过（24 个定向功能用例 + 8 个 @pytest.mark.random 节点 seed=7 + reset 可观察恢复 + reset 候选探针，共 34 个 functional PASS），S-RESET-BOUNDARY、S-FIELD-A-CROP、S-FIELD-D-ZERO 保持 deferred/gap；静态候选 S-RESET-A-HANDSHAKE-1、S-RESET-D-HANDSHAKE-1、S-RESET-RAM-1、S-FIELD-A-CROP-1、S-FIELD-D-ZERO-1、S-PARAM-DEFAULT-1 保持 unconfirmed 且未改标 rtl。实际比较来自独立输入历史与两级 FIFO 模型及 finish(observe_cycles=4) 完成义务；功能覆盖 functional-coverage.json coverage=100.0、covered=true，5 组均 goal=100%，无非法命中或采集不完整；原生覆盖 required=true、review state=complete，line 45/47、branch 22/24、toggle 2009/2012，7 个零点全部 justified、optional gaps=0，按阈值有效覆盖均 100% 且达标。UTProject summary 输出 Delivery status INCOMPLETE，与未确认 requirement、3 个 deferred/gap 场景和 6 个 unconfirmed 静态候选一致，无真实缺口与自动汇总冲突；本轮 PASS 与覆盖达标不代表硬件验收通过。"
    next_action: "保留当前签名全量 results/20261225T123926Z-a0383812 与功能/原生覆盖审阅证据；向设计 owner/协议 owner/用户取得 O-1（独立 TileLink Buffer 合同与 BufferParams.default 值）、O-2（A 裁剪/D 绑零切点）、O-3（复位语义与在途取消）、O-4（合法输入域）、O-5（版本基线）、O-6（验收口径）的本地独立合同或确认后，补 S-RESET-BOUNDARY、S-FIELD-A-CROP、S-FIELD-D-ZERO 与 6 个静态候选的定向比较并复验；交付状态保持 INCOMPLETE，不宣称硬件通过。"
```

## 原生行/分支/翻转覆盖复盘（阶段 18）

- 当前签名全量：results/20261225T123926Z-a0383812（51 PASS、0 FAIL/ERROR/UNCERTAIN/SKIP、full_selection=true、seed=7），由 RunToffee(seed=7) 重建以纳入阶段 17 新增的 8 个 @pytest.mark.random 节点（cases.json 中子节点记录 roles=[random]、declared_native_seed=7、native_duts 为 DUTICacheCtrlBuffer 且全部 PASS）。原全量 results/20261225T122137Z-540e7888（43 PASS、seed=323664）collection 不含 tests/test_api_random.py，仅作比较基线。
- 原生计数（build 0e469587abd8e8f4a3a419a6c0ad3a716cc1e58ada1cfe6b8b560c4295e38ab3，metrics.line.missing_builds=[]）：line 45/47 (95.74%，阈值 99)、branch 22/24 (91.67%，阈值 99)、toggle 2009/2012 (99.85%，阈值 90)。7 个零点的逐点处置见下方 YAML 的 line_coverage.uncovered；全部为结构性不可达或仿真设施代码（依据见各条 reason），无必验 gap。按阈值规则排除 7 个 justified 点后，有效覆盖率 line 45/45、branch 22/22、toggle 2009/2009 均为 100%，三项指标均达配置阈值。阈值、bin 与覆盖定义未修改。
- 同构建两次完整运行双向对账（旧 results/20261225T122137Z-540e7888 → 新 results/20261225T123926Z-a0383812）：旧零点 ram_2x117.sv:62 R0_en、ram_2x80.sv:62 R0_en、ram_2x80.sv:68 W0_data[74]、ram_2x80.sv:71 Memory[1][75] 在新完整运行原始计数中转为非零；新零点 ram_2x80.sv:71 Memory[0][74] 以及 ut_project/dut/ICacheCtrlBuffer/ICacheCtrlBuffer.sv:18、ICacheCtrlBuffer_top.sv:19 的 auto_in_d_bits_param[0] 在旧完整运行原始计数为 32/7/7，新完整运行为 0。两条完整运行的 seed 不同（旧 323664、新 7）且新增 8 个随机节点；上述 D 参数[0] 通路及未初始化 RAM 读通道的位级翻转计数随 seed/初始存储内容变化，但顶层无 D param 输入且 D 队列输入 param 恒接 2'h0，合法事务中该位恒 0，不属于可由合法激励控制的必验缺口；已按当前零点的实际身份重新逐点核对并记 justified。line 93-94 与 branch 110（A/D）零点在两次全量保持不变，沿用原结构理由。两次全量均 0 FAIL/ERROR/UNCERTAIN，未发现功能判据退化。
- 本轮只新增/更新评审文档，未改 RTL、验证规格、测试、用例或 seed 配方；未删 bin、未降低 goal、未缩小交叉。deferred/gap 场景与 O-1..O-6 未验证范围保持原判。

## 结论边界

本复核只证明当前签名全量中已执行用例的断言、完成义务与功能覆盖达标；deferred/gap 场景与 O-1..O-6 的未证明范围不因覆盖达标而变成 PASS。

## 综合复核与残余（阶段 19）

- 当前签名全量：results/20261225T123926Z-a0383812（51 PASS、0 FAIL/ERROR/UNCERTAIN/SKIP、full_selection=true、seed=7，build 0e469587abd8e8f4a3a419a6c0ad3a716cc1e58ada1cfe6b8b560c4295e38ab3）。与阶段 15/16/17/18 引用核对：RTL、验证规格、tests、env、model、checker、coverage 与 seed 配方均未变化，当前全量已包含 24 个 active 场景定向用例、8 个 @pytest.mark.random 节点（seed=7）、reset 可观察恢复与 reset 候选探针；此前阶段 PASS 证据仍有效，代码未变化未重跑。
- 工件审计：UTProject(action="audit") 的 groups、checkpoints、refine、line_map、random、comprehensive 均通过；review 条目由本节补齐。line_map 覆盖启动草稿 design__icache_ctrl_buffer.md 与 verification__icache_ctrl_buffer.md 的全部非空物理行（均映射 IGNORE，不产生行为覆盖信用）。
- 对账：16 条 requirement 均为 unconfirmed（13 条 inferred：12 条 A/D 主动行为与 REQ-INDEPENDENCE；3 条 open：REQ-RESET、REQ-FIELD-A-CROP、REQ-FIELD-D-ZERO；derive 模式缺独立合同 O-1..O-6）；27 个已声明场景中 24 个 active 均有唯一测试入口并在当前全量通过，3 个 deferred/gap（S-RESET-BOUNDARY、S-FIELD-A-CROP、S-FIELD-D-ZERO）保持未证明；6 个静态候选全部 unconfirmed。实际比较来自独立输入历史与两级 FIFO 模型、finish(observe_cycles=4) 完成义务；功能覆盖 100.0%（covered=true，5 组均 100%），原生覆盖 review=complete（line 45/47、branch 22/24、toggle 2009/2012，7 个 justified、0 optional gap，有效 100% 且达阈值）。
- 结论一致性：UTProject(action="summary") 输出 Delivery status INCOMPLETE，原因是 16 条未确认 requirement 与 9 项 scope exclusions（3 个 deferred/gap 场景 + 6 个 unconfirmed 静态候选），与本次复核一致，无隐藏或冲突缺口。残余 O-1..O-6 与 deferred/gap 场景不因覆盖达标或工作流结束变为 PASS；交付报告为如实披露范围的 INCOMPLETE 交付，不是硬件验收通过。
