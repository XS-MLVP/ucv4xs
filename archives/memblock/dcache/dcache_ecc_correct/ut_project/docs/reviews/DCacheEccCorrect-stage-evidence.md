
# DCacheEccCorrect stage_evidence

```yaml
kind: stage_evidence
dut: "DCacheEccCorrect"
reviews:
  refine_tests:
    run: results/20261225T113447Z-0ab968de
    source: ut_project/docs/spec/verification/DCacheEccCorrect.md
    observation: 已对照 design/verification 规格逐项复核 7 条 requirement、7 个 checkpoint 与 11 个 active 场景在当前全量 results/20261225T113447Z-0ab968de（37
      PASS，请求 seed 957729）中的实际节点、断言与完成义务。 tag 路径（S-TAG-ENABLE-BASIC/BOUNDARY、S-TAG-HOLD、S-TAG-HOLD-REENABLE、S-RESET-TAG）：使能沿后一拍比较全部
      4×36=144 bit 与独立输入历史 XOR oracle；逐 way/逐 bit 单 bit 掩码、全 0/全 1/交替模式、保持窗口、再使能切换、reset 优先于 enable、释放后未使能及复位后重捕获均通过 env.check_outcome
      与 env.finish 结清。 data 路径（S-DATA-XOR-BASIC/INDEPENDENT、S-RESET-DATA-PATH、S-INTERLEAVE-WAY-BANK、S-MASK-APPLY-TAG/DATA）：同拍比较全部
      32×16=512 bit；覆盖 32 bank×16 bit 单 bit 掩码、全 0/全 1/单 bit/交替数据边界、单变量控制（tag_enable/reset/tag 输入/clock 电平）、reset 期间组合直通、逐
      way/逐 bank 隔离差分与多 bit 端口压力样本，均以独立 XOR 模型比较并通过。 功能覆盖复核：上一全量 results/20261225T112656Z-f5228da1 的 data_correct 组为 91%，缺
      data_value_class 的 single_bit/alternating 与 data_clock_level 的 low；本次在 S-DATA-XOR-BASIC 补齐每 bank/bit 的单 bit 数据值及 0x5555/0xAAAA
      交替向量，并在 S-DATA-XOR-INDEPENDENT 通过 ControlRequest(clock_level=0) 做单变量下降沿观察；当前全量功能覆盖 100.0，tag_correct/data_correct/mask_boundary
      三组均 covered=true、goal_met=true。 仍未验证项：S-LEGAL-DOMAIN 保持 deferred（缺 DCacheEccDetect/tagCode 与 DataArray ECC 独立合同，掩码合法域未确认）；S-UPSTREAM-FLAGS
      为 out-of-domain（本 DUT 无 correctable/uncorrectable 端口）；复位异步高有效及 data 路径不受复位影响仍为 inferred/open；全部 requirement 因输入文档为 TODO
      草稿而保持 inferred/open，内部 tag/mask 只能经 XOR 输出观察，不能据此宣称硬件通过。
    next_action: 保持当前全量作为 refine_tests 证据；后续阶段按已声明的 S-LEGAL-DOMAIN 与复位合同缺口继续核对，取得独立资料前不宣称硬件通过。
  random:
    source: ut_project/docs/spec/verification/DCacheEccCorrect.md#行为等价类、边界与抽样理由
    observation: 已按验证规格逐场景判断随机是否增加输入、历史或组合空间，并在当前全量 results/20261225T114248Z-9eb6ef9d（44 PASS，请求与 fixture 声明 seed 均为 957729）中核对
      7 个 @pytest.mark.random 真实 DUT 节点均为 roles=random、declared_native_seed=957729。适用场景：S-TAG-ENABLE-BASIC（4×36 随机 tag 与 zero/single-bit
      候选掩码）、S-TAG-HOLD（随机长度非使能保持窗口）、S-TAG-HOLD-REENABLE（随机 enable/hold 历史序列）、S-RESET-DATA-PATH（随机 data/mask 与 reset/enable 相位）、S-DATA-XOR-BASIC（32×16
      随机 data 与 zero/single-bit 候选掩码）、S-MASK-APPLY-TAG 与 S-MASK-APPLY-DATA（zero/single/multi-bit 掩码域随机样本，multi-bit 仅端口压力）。所有随机事务均通过
      env.check_outcome 比较全部 144/512 bit 与独立输入历史 XOR oracle，未出现 FAIL。不适用场景：S-TAG-ENABLE-BOUNDARY、S-RESET-TAG、S-DATA-XOR-INDEPENDENT、S-INTERLEAVE-WAY-BANK
      已由定向用例穷举其有限位位置/相位/单变量/单元隔离空间；S-LEGAL-DOMAIN 为 deferred/gap 缺独立合同；S-UPSTREAM-FLAGS 为 out-of-domain 无本层输出端口。随机样本未把 multi-bit
      掩码声称为生产可达，也未替代 S-LEGAL-DOMAIN 与复位合同的独立依据。
    next_action: 保留 test_random_scenarios.py 的 7 个随机节点作为回归，按当前全量回执复核节点与 seed；后续若 seed 或规格变化，重新执行受影响随机节点；S-LEGAL-DOMAIN、复位异步语义与
      data 路径复位合同仍保持 open，取得独立资料前不宣称硬件通过。
    strategies:
    - scenario: S-TAG-ENABLE-BASIC
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_tag_enable_basic_capture_and_xor
    - scenario: S-TAG-ENABLE-BOUNDARY
      status: not-applicable
      reason: 定向用例已穷举 4 way × 36 bit 单 bit 掩码位置与全 0/全 1/交替边界，逐位 XOR 规则已按位位置覆盖；随机位模式与 S-TAG-ENABLE-BASIC 随机样本同类，不增加区分性边界。
    - scenario: S-TAG-HOLD
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_tag_hold_history_keeps_last_capture
    - scenario: S-TAG-HOLD-REENABLE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_tag_reenable_history_sequence
    - scenario: S-RESET-TAG
      status: not-applicable
      reason: 复位结果域为固定全 0 且只取决于 reset/enable 相位组合（2×2），定向用例已覆盖断言(enable=0/1)、释放未使能、复位后再使能；输入值空间不影响零结果，随机不增加结果域。
    - scenario: S-RESET-DATA-PATH
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_reset_phases_with_random_data_inputs
    - scenario: S-DATA-XOR-BASIC
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_data_xor_all_banks_and_bit_positions
    - scenario: S-DATA-XOR-INDEPENDENT
      status: not-applicable
      reason: 单变量控制只有 clock 电平、tag_enable、reset、tag 输入四类有限取值，定向用例逐变量隔离；随机组合会混淆单变量差分义务。
    - scenario: S-INTERLEAVE-WAY-BANK
      status: not-applicable
      reason: 隔离义务要求逐 way（4）与逐 bank（32）单变量差分，定向用例已穷举全部目标单元；随机多单元变化不能替代且不增加已穷举的隔离组合。
    - scenario: S-MASK-APPLY-TAG
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_tag_mask_domains_including_port_stress
    - scenario: S-MASK-APPLY-DATA
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_data_mask_domains_including_port_stress
    - scenario: S-LEGAL-DOMAIN
      status: not-applicable
      reason: 状态 deferred/gap，缺 DCacheEccDetect/tagCode 与 DataArray ECC 独立合同，合法掩码域未定义；随机不能代替缺失的独立合同来确认生产可达域。
    - scenario: S-UPSTREAM-FLAGS
      status: not-applicable
      reason: 状态 out-of-domain，本 DUT 无 correctable/uncorrectable 输出端口，本层无可观察对象，随机在本层无法采样或比较该行为。
  line_coverage:
    run: results/20261225T114248Z-9eb6ef9d
    source: ut_project/docs/spec/design/DCacheEccCorrect.md#时钟、复位与握手语义
    observation: 已核对当前全量 results/20261225T114248Z-9eb6ef9d（44 PASS，build fb6db448bff417a97bb23138e1bffb9dbb8ce5c558aaebc2207e5c099bb71cad）的原生行/分支/翻转计数：line
      24/34，branch 3/4，toggle 4230/4230。全部 11 个零点集中在 DCacheEccCorrect.sv 时间 0 初始块（L212-221）与生成包装器 DCacheEccCorrect_top.sv 的
      DPI finish 函数（L243-244），均不属于 DUT 功能行为；功能复位路径 L168-189、XOR L227-262 及全部端口翻转已命中。
    next_action: 保留当前全量作为 line_coverage 复核证据；功能路径已全命中，无需新增用例。若构建输入或生成包装器变化，重新核对零点集合。
    uncovered:
    - metric: branch
      build: fb6db448bff417a97bb23138e1bffb9dbb8ce5c558aaebc2207e5c099bb71cad
      source: /home/piyan/XS/workspace/output/task-000016/workspace/ut_project/dut/DCacheEccCorrect/DCacheEccCorrect.sv
      line: 212
      group:
        scope: source-line
      status: justified
      reason: 该分支点是 initial 时间 0 初始化块内 `if (reset)`（L212-L220）的复位为真分支，与 L213-L220 同一不可达初始化代码：测试平台在构造后才驱动 reset（conftest.py L26-L28），时间
        0 执行 initial 块时 reset=0。功能复位条件分支 L169 及清零路径已命中；仅属仿真初始化产物。
    - metric: line
      build: fb6db448bff417a97bb23138e1bffb9dbb8ce5c558aaebc2207e5c099bb71cad
      source: /home/piyan/XS/workspace/output/task-000016/workspace/ut_project/dut/DCacheEccCorrect/DCacheEccCorrect.sv
      line: 213
      status: justified
      reason: 位于 `ifdef ENABLE_INITIAL_REG_` 的 initial 时间 0 初始化块 `if (reset)` 分支内（DCacheEccCorrect.sv L190-L226），是生成 RTL 的仿真寄存器初始化代码而非硬件功能；测试平台只能在构造后驱动
        reset（conftest.py L26-L28），Verilator 在时间 0 执行 initial 块时 reset 为 0，该分支不可达。功能复位清零路径 L169-L178 已命中并比较；设计规格 L63 明确说明 ENABLE_INITIAL_REG_/RANDOMIZE_REG_INIT
        仅影响初始值。
    - metric: line
      build: fb6db448bff417a97bb23138e1bffb9dbb8ce5c558aaebc2207e5c099bb71cad
      source: /home/piyan/XS/workspace/output/task-000016/workspace/ut_project/dut/DCacheEccCorrect/DCacheEccCorrect.sv
      line: 214
      status: justified
      reason: 位于 `ifdef ENABLE_INITIAL_REG_` 的 initial 时间 0 初始化块 `if (reset)` 分支内（DCacheEccCorrect.sv L190-L226），是生成 RTL 的仿真寄存器初始化代码而非硬件功能；测试平台只能在构造后驱动
        reset（conftest.py L26-L28），Verilator 在时间 0 执行 initial 块时 reset 为 0，该分支不可达。功能复位清零路径 L169-L178 已命中并比较；设计规格 L63 明确说明 ENABLE_INITIAL_REG_/RANDOMIZE_REG_INIT
        仅影响初始值。
    - metric: line
      build: fb6db448bff417a97bb23138e1bffb9dbb8ce5c558aaebc2207e5c099bb71cad
      source: /home/piyan/XS/workspace/output/task-000016/workspace/ut_project/dut/DCacheEccCorrect/DCacheEccCorrect.sv
      line: 215
      status: justified
      reason: 位于 `ifdef ENABLE_INITIAL_REG_` 的 initial 时间 0 初始化块 `if (reset)` 分支内（DCacheEccCorrect.sv L190-L226），是生成 RTL 的仿真寄存器初始化代码而非硬件功能；测试平台只能在构造后驱动
        reset（conftest.py L26-L28），Verilator 在时间 0 执行 initial 块时 reset 为 0，该分支不可达。功能复位清零路径 L169-L178 已命中并比较；设计规格 L63 明确说明 ENABLE_INITIAL_REG_/RANDOMIZE_REG_INIT
        仅影响初始值。
    - metric: line
      build: fb6db448bff417a97bb23138e1bffb9dbb8ce5c558aaebc2207e5c099bb71cad
      source: /home/piyan/XS/workspace/output/task-000016/workspace/ut_project/dut/DCacheEccCorrect/DCacheEccCorrect.sv
      line: 216
      status: justified
      reason: 位于 `ifdef ENABLE_INITIAL_REG_` 的 initial 时间 0 初始化块 `if (reset)` 分支内（DCacheEccCorrect.sv L190-L226），是生成 RTL 的仿真寄存器初始化代码而非硬件功能；测试平台只能在构造后驱动
        reset（conftest.py L26-L28），Verilator 在时间 0 执行 initial 块时 reset 为 0，该分支不可达。功能复位清零路径 L169-L178 已命中并比较；设计规格 L63 明确说明 ENABLE_INITIAL_REG_/RANDOMIZE_REG_INIT
        仅影响初始值。
    - metric: line
      build: fb6db448bff417a97bb23138e1bffb9dbb8ce5c558aaebc2207e5c099bb71cad
      source: /home/piyan/XS/workspace/output/task-000016/workspace/ut_project/dut/DCacheEccCorrect/DCacheEccCorrect.sv
      line: 217
      status: justified
      reason: 位于 `ifdef ENABLE_INITIAL_REG_` 的 initial 时间 0 初始化块 `if (reset)` 分支内（DCacheEccCorrect.sv L190-L226），是生成 RTL 的仿真寄存器初始化代码而非硬件功能；测试平台只能在构造后驱动
        reset（conftest.py L26-L28），Verilator 在时间 0 执行 initial 块时 reset 为 0，该分支不可达。功能复位清零路径 L169-L178 已命中并比较；设计规格 L63 明确说明 ENABLE_INITIAL_REG_/RANDOMIZE_REG_INIT
        仅影响初始值。
    - metric: line
      build: fb6db448bff417a97bb23138e1bffb9dbb8ce5c558aaebc2207e5c099bb71cad
      source: /home/piyan/XS/workspace/output/task-000016/workspace/ut_project/dut/DCacheEccCorrect/DCacheEccCorrect.sv
      line: 218
      status: justified
      reason: 位于 `ifdef ENABLE_INITIAL_REG_` 的 initial 时间 0 初始化块 `if (reset)` 分支内（DCacheEccCorrect.sv L190-L226），是生成 RTL 的仿真寄存器初始化代码而非硬件功能；测试平台只能在构造后驱动
        reset（conftest.py L26-L28），Verilator 在时间 0 执行 initial 块时 reset 为 0，该分支不可达。功能复位清零路径 L169-L178 已命中并比较；设计规格 L63 明确说明 ENABLE_INITIAL_REG_/RANDOMIZE_REG_INIT
        仅影响初始值。
    - metric: line
      build: fb6db448bff417a97bb23138e1bffb9dbb8ce5c558aaebc2207e5c099bb71cad
      source: /home/piyan/XS/workspace/output/task-000016/workspace/ut_project/dut/DCacheEccCorrect/DCacheEccCorrect.sv
      line: 219
      status: justified
      reason: 位于 `ifdef ENABLE_INITIAL_REG_` 的 initial 时间 0 初始化块 `if (reset)` 分支内（DCacheEccCorrect.sv L190-L226），是生成 RTL 的仿真寄存器初始化代码而非硬件功能；测试平台只能在构造后驱动
        reset（conftest.py L26-L28），Verilator 在时间 0 执行 initial 块时 reset 为 0，该分支不可达。功能复位清零路径 L169-L178 已命中并比较；设计规格 L63 明确说明 ENABLE_INITIAL_REG_/RANDOMIZE_REG_INIT
        仅影响初始值。
    - metric: line
      build: fb6db448bff417a97bb23138e1bffb9dbb8ce5c558aaebc2207e5c099bb71cad
      source: /home/piyan/XS/workspace/output/task-000016/workspace/ut_project/dut/DCacheEccCorrect/DCacheEccCorrect.sv
      line: 220
      status: justified
      reason: 位于 `ifdef ENABLE_INITIAL_REG_` 的 initial 时间 0 初始化块 `if (reset)` 分支内（DCacheEccCorrect.sv L190-L226），是生成 RTL 的仿真寄存器初始化代码而非硬件功能；测试平台只能在构造后驱动
        reset（conftest.py L26-L28），Verilator 在时间 0 执行 initial 块时 reset 为 0，该分支不可达。功能复位清零路径 L169-L178 已命中并比较；设计规格 L63 明确说明 ENABLE_INITIAL_REG_/RANDOMIZE_REG_INIT
        仅影响初始值。
    - metric: line
      build: fb6db448bff417a97bb23138e1bffb9dbb8ce5c558aaebc2207e5c099bb71cad
      source: /home/piyan/XS/workspace/output/task-000016/workspace/ut_project/dut/DCacheEccCorrect/DCacheEccCorrect_top.sv
      line: 243
      status: justified
      reason: DCacheEccCorrect_top.sv 是构建生成的仿真包装器（非设计 RTL），L243-L244 是 `export "DPI-C" function finish_PfBDHOShX00` 的函数体，仅执行
        `$finish` 终止仿真；pytest fixture 通过 libUT 的 dut.Finish() 清理（conftest.py L32），不调用该 DPI 导出，且调用 $finish 属于仿真终止控制而非 DUT 功能场景，无对应功能义务。
    - metric: line
      build: fb6db448bff417a97bb23138e1bffb9dbb8ce5c558aaebc2207e5c099bb71cad
      source: /home/piyan/XS/workspace/output/task-000016/workspace/ut_project/dut/DCacheEccCorrect/DCacheEccCorrect_top.sv
      line: 244
      status: justified
      reason: DCacheEccCorrect_top.sv 是构建生成的仿真包装器（非设计 RTL），L243-L244 是 `export "DPI-C" function finish_PfBDHOShX00` 的函数体，仅执行
        `$finish` 终止仿真；pytest fixture 通过 libUT 的 dut.Finish() 清理（conftest.py L32），不调用该 DPI 导出，且调用 $finish 属于仿真终止控制而非 DUT 功能场景，无对应功能义务。
  review:
    run: results/20261225T114248Z-9eb6ef9d
    source: ut_project/docs/spec/verification/DCacheEccCorrect.md#类别 × 结果域矩阵
    observation: 已按当前签名全量 results/20261225T114248Z-9eb6ef9d（44 PASS，请求 seed 957729，full_selection=true，build fb6db448bff417a97bb23138e1bffb9dbb8ce5c558aaebc2207e5c099bb71cad）对账全量范围：11
      个 active 场景均有对应真实 DUT 节点并 PASS（tests/test_api_scenarios.py 11 个节点逐一绑定 scenarios 标签）；7 个随机节点均为 roles=random、declared_native_seed=957729（tests/test_random_scenarios.py）；其余
      26 个节点为 bundle/coverage/env/fixture/transaction 自检且全部 PASS；无 FAIL/ERROR/UNCERTAIN，waveform_errors 记录本构建未产生波形。功能覆盖报告 functional-coverage.json（sha256
      28657aec93612a05453a859120fada5936dd801e28aee514f933c4c76afea9fc，与 manifest 一致）coverage=100.0、covered=true，tag_correct/data_correct/mask_boundary
      三组及各 point/cross 均 goal_met=true、100%，功能覆盖目标达标。原生覆盖沿用当前全量 line_coverage 复核：line 24/34、branch 3/4、toggle 4230/4230，11 个零点均已按独立依据标
      justified（initial 时间 0 初始化块与生成包装器 DPI finish），effective 100%、targets met；line_coverage 审计通过。groups、checkpoints、refine、line_map（document_mode=derive
      无输入文档）、random、static、comprehensive 审计均通过。静态候选 4 条（S-RESET-ASYNC-1 unconfirmed；S-TAG-MASK-GATE-1/S-DATA-ALIGN-1/S-OBS-TAGSTATE-1
      out-of-domain）所引用节点在当前全量均存在且 PASS，结论与边界不变。源码与规格 SHA-256 与 receipt source_after 一致，代码未变化，复用当前有效全量。残余持续披露：7 条 requirements
      均为 inferred/open（两份输入草稿为 TODO，无独立合同）；S-LEGAL-DOMAIN deferred/gap（缺 DCacheEccDetect/tagCode 与 DataArray ECC 合同）；S-UPSTREAM-FLAGS
      out-of-domain；复位同步/异步与 data 路径复位语义、内部 tag/mask 不可分别观察、掩码合法域仍 open；本运行无波形，多位掩码仅为端口压力，不得声称硬件通过或生产可达。
    next_action: 保留当前全量作为综合复核证据；在取得独立设计/上游合同并确认复位与合法掩码域前，维持 inferred/open 与 deferred/out-of-domain 披露，不宣称硬件通过；进入交付汇总时按当前全量生成交付报告并保留上述残余。
```
