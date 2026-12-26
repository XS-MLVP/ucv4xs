
# DummyDPICWrapper_LrScEvent 验证规格

## 1. 范围、依据与独立 oracle 边界

本文件是本 DUT 唯一的 `kind: verification` 合同，承接设计规格 `ut_project/docs/spec/design/DummyDPICWrapper_LrScEvent.md` 的 R-LRSC-001..007 与 5 个行为族（G-LRSC-CALL-GATE、G-LRSC-RESET-GATE、G-LRSC-PAYLOAD、G-LRSC-VALID-FIELD、G-LRSC-MACRO-CONFIG）。`UTProject(action="inspect")` 返回 `document_mode=derive`、`documents={}`：没有启动时提供的独立需求或接口文档，RTL、DPIC.scala 与设计草稿只能给出候选行为。因此本文件所有 expected/oracle 均为由“输入激励历史 + 候选使能规则 enable = io_valid & ~reset”推导的 inferred 预期，不是独立确认的合同；独立合同补齐前整体交付保持 INCOMPLETE，不得宣称硬件通过。

本阶段只细化等价类、场景矩阵、独立预期、观察义务与完成义务，不运行 DUT、不填写未执行的 pass/fail。`behavior_matrix` 中的 `planned` 是后续实现与执行计划而非 PASS；`gap` 表示缺独立依据、观察路径或构建前提，逐条写明缺什么、怎么补与承接方；`na` 与 `out-of-domain` 为显式不适用/出域处置，不能反过来缩小端口或消费者需要的字段。

## 2. 行为来源到 DUT 的映射

| 行为族 | 上游事务与 DUT 端口字段 | 本层可观察路径 | 责任边界 | 关联要求 |
|---|---|---|---|---|
| G-LRSC-CALL-GATE | 上游在 clock 上升沿前稳定驱动 io_valid、reset、io_bits_success、io_bits_coreid；使能 enable = io_valid & ~reset 为组合门控，无 ready/backpressure | 上升沿上测试侧 DPI-C 桩 v_difftest_LrScEvent 记录的调用次数、仿真时刻与参数位型 | 本层单拍调用门控；父级产生 io_valid/reset/clock 与 control.enable 不由本层证明 | R-LRSC-001, R-LRSC-002 |
| G-LRSC-RESET-GATE | 上游驱动 reset=1/0；reset 只参与 enable 的组合表达式，不接 dpic，DUT 无内部状态寄存器 | 对照沿调用桩记录；reset=1 沿应 0 次调用 | 本层 reset 到 enable 的调用禁止；同步/异步与复位清理约定待需求负责人确认（Q4） | R-LRSC-005 |
| G-LRSC-PAYLOAD | 上游驱动 io_bits_success（1 位）与 io_bits_coreid[7:0]；wrapper 透传到 dpic.io_success/io_coreid | 桩按原始位型记录的 io_success 为 bit、io_coreid 为 byte（C 侧 uint8_t 记录，保留 0–255 位型） | 本层参数转发位型与 8 位身份宽度；消费者 reference 状态副作用归 difftest 运行库（O-LRSC-CONSUMER） | R-LRSC-004 |
| G-LRSC-VALID-FIELD | 上游驱动 io_bits_valid；wrapper 连到 dpic.io_valid，但 DiffExtLrScEvent 函数体未读且不在 DPI 参数中 | 桩调用次数与参数，以及激励中 io_bits_valid 的取值 | 本层端口占位；valid 字段是否应门控调用待需求负责人确认（Q3），不得自行写成门控条件 | R-LRSC-003 |
| G-LRSC-MACRO-CONFIG | 构建侧选择 SYNTHESIS/DIFFTEST/CONFIG_DIFFTEST_FPGA 宏与 DifftestMacros.svh 来源 | 构建宏定义、源分支核对记录与整窗桩调用次数 | 构建配置与受控头文件由工程构建/操作者确认（Q1）；本层不编造头文件或宏 | R-LRSC-006, R-LRSC-007 |

未分类来源与出域留项（单列，不以“其他”掩盖）：

- O-LRSC-CTRLEN：DPIC.scala#L370-L379 的 control.enable 未导出到本层端口，属父级实例与绑定合同责任，本层不证明。
- O-LRSC-CONSUMER：DPIC.scala#L117-L124 的 diffstate_buffer / packet 副作用未提供 C/C++ 实现，属 difftest 运行库责任，本层不证明。
- O-LRSC-MACRO：目标宏配置与 DifftestMacros.svh 受控来源未确认（Q1）；R-LRSC-001..005 的适用构建未定。

## 3. 等价类划分与类别 × 结果域矩阵

按硬件事务划分等价类：DUT 只有输入端口，每次调用是 clock 上升沿上的单周期事件，由组合使能 enable = io_valid & ~reset 门控，不是握手、电平保持事务或组合传播输出。参数位型与身份来自当沿驱动；历史为有限拍序列，无流水线或状态累积。大空间（coreid 256 值 × success 2 值 × 任意时钟序列）按定向边界与关键交叉抽样：coreid 取 0x00、0x01、0x7F、0x80、0xFF 覆盖符号位边界与端点，success 取 0/1 全组合；任意长度序列以单拍、连续多拍（4 拍）和夹入禁止沿的模式代表，不要求笛卡尔积。

| 类/组合 ID | 合法前提与历史 | 合并/拆分依据 | 正确/错误差异 | 断言/nodeid | 状态 |
|---|---|---|---|---|---|
| E-CALL-ON | 目标宏构建；上升沿前 io_valid=1、reset=0 | 同为使能上升沿单拍调用 | 正确：恰 1 次调用且参数匹配；错误：漏调/多调/参数错 | 尚未实现（后续 env/model/checker 落 nodeid） | planned |
| E-CALL-CONT | 目标宏构建；连续 4 个使能上升沿，逐沿不同参数，随后撤回 io_valid | 连续使能是否合并或丢失 | 正确：4 次顺序调用；错误：合并为 1 次或丢拍 | 尚未实现 | planned |
| E-NO-CALL | 目标宏构建；io_valid=0 或 reset=1 的上升沿，前后夹使能对照沿 | 两种禁止来源同为使能 0 | 正确：禁止沿 0 次、对照沿 1 次；错误：禁止沿调用或桩未接入 | 尚未实现 | planned |
| E-RESET-DIR | 目标宏构建；io_valid=1，reset 由 0→1→0 | reset 方向与边沿恢复 | 正确：仅 reset=1 沿禁止，前后沿正常；错误：影响相邻沿或产生状态清除 | 尚未实现 | planned |
| E-PAYLOAD-SUCCESS | 目标宏构建；使能沿驱动 success=0 与 1 | 1 位位型两个取值 | 正确：逐次位型匹配；错误：固定值或错位 | 尚未实现 | planned |
| E-PAYLOAD-COREID | 目标宏构建；使能沿驱动 coreid=0x00/0x01/0x7F/0x80/0xFF | 高位与端点改变位型区分度 | 正确：原始 8 位逐次匹配；错误：符号扩展、截断或错位 | 尚未实现 | planned |
| E-PAYLOAD-TYPE | coreid 高位（≥0x80）跨 SV byte 与 C uint8_t | Q5 类型边界 | 正确：按原始位型比较；错误：有符号扩展误判 | 尚未实现 | planned |
| E-VALID-IGNORED | 目标宏构建；使能沿分别 io_bits_valid=0 与 1，参数相同 | io_bits_valid 是否为门控或参数 | 候选正确：两沿均调用且参数一致；语义未经独立确认（Q3） | 尚未实现 | gap |
| E-MACRO-CONFIG | 原生构建前收集目标宏与头文件来源 | 决定 R-LRSC-001..005 适用性 | 正确：独立确认配置与头文件；当前缺失 | 尚无构建配方/头文件 | gap |
| E-MACRO-BRANCH | 非目标宏组合构建后施加相同激励 | 宏分支是否生成 DPI 逻辑 | 正确：整窗 0 调用并与目标构建成对；错误：仍产生调用 | 尚未构建 | gap |
| E-PARENT-CTRLEN | 父级实例提供 control.enable，未导出到本层 | 责任层划分 | 本层不可观察；由父级证明 | 出域 | out-of-domain |
| E-CONSUMER | 调用后 difftest reference 状态变化 | 消费者实现未提供 | 本层只观察桩参数，不比较 reference | 出域 | out-of-domain |

类别 × 结果域矩阵（结果域只取本 DUT 适用项）：

| 行为族 | 使能调用 | 禁止/门控 | 参数位型与边界 | 缺口/未确认 | 不适用/出域 |
|---|---|---|---|---|---|
| G-LRSC-CALL-GATE | planned：S-LRSC-CALL-ON、S-LRSC-CALL-CONTINUOUS | planned：S-LRSC-NO-CALL（io_valid=0） | na：无参数义务另见 PAYLOAD | gap：DPI 桩解析与观察路径未由真实仿真证明（Q6/Q1） | na：无握手/背压/取消/重试/输出端口；out-of-domain：control.enable（父级） |
| G-LRSC-RESET-GATE | — | planned：S-LRSC-RESET-GATE、S-LRSC-NO-CALL（reset=1） | na | gap：复位约定未独立确认（Q4），仅候选检查 | na：无内部状态清除或异步复位保持义务 |
| G-LRSC-PAYLOAD | planned：S-LRSC-PAYLOAD | na | planned：success 0/1 与 coreid 五边界值，含 Q5 类型边界 | gap：bundle 字段定义缺失（Q2），8 位宽度与高位语义未独立确认 | na：无 DPI 返回值；out-of-domain：消费者 reference 副作用 |
| G-LRSC-VALID-FIELD | planned：S-LRSC-VALID-IGNORED 候选观测 | na | planned：两取值参数一致记录 | gap：io_bits_valid 是否门控未确认（Q3） | na：不假设 valid 门控义务 |
| G-LRSC-MACRO-CONFIG | gap：目标宏构建是否有调用取决于 Q1 | gap：非目标宏分支无调用待成对构建验证 | na | gap：目标宏配置与 DifftestMacros.svh 来源缺失（Q1，R-LRSC-007） | na |

未分类/出域项：O-LRSC-CTRLEN（S-LRSC-PARENT-CTRLEN，out-of-domain）、O-LRSC-CONSUMER（S-LRSC-CONSUMER-EFFECT，out-of-domain）、O-LRSC-MACRO（S-LRSC-MACRO-CONFIG / S-LRSC-MACRO-BRANCH，gap/deferred）。

## 4. 场景、观察点与完成义务

下列场景均以硬件事务描述：上游在 DUT 的 clock、reset、io_valid、io_bits_valid、io_bits_success、io_bits_coreid 端口驱动，在 clock 上升沿前稳定、上升沿后观察测试侧 DPI-C 桩 v_difftest_LrScEvent(bit io_success, byte io_coreid) 的调用次数、仿真时刻与原始位型。DUT 无输出端口，测试侧桩只被动记录，禁止反向驱动 DUT 或修改激励；不使用测试 API 名代替信号。

| 场景 | requirement | status | 观察点与有效相位 | 禁止副作用/不比较项 | 完成义务与覆盖 bin（计划） |
|---|---|---|---|---|---|
| S-LRSC-CALL-ON | R-LRSC-001 | active | 使能上升沿的调用次数、时刻、io_success/io_coreid 原始位型；下一禁止沿无调用 | 无其他输出或副作用；DPI 返回 void 不比较返回值 | 有界窗口逐沿结清恰 1 次调用，对照沿证明桩接入；bin：cp_call_enable、cp_call_time、cp_args |
| S-LRSC-CALL-CONTINUOUS | R-LRSC-001 | active | 连续 4 个使能上升沿各一次的调用顺序、时刻与参数 | 不假设握手或背压；不得合并或丢拍 | 4 沿逐拍对账，撤回后无额外调用；bin：cp_call_enable、cp_call_consecutive |
| S-LRSC-NO-CALL | R-LRSC-002 | active | (io_valid=0,reset=0) 与 (io_valid=1,reset=1) 沿 0 次，前后使能对照沿 1 次 | 禁止沿无调用；对照沿不得为 0 | 成对控制同时满足有调用与无调用，窗口逐沿结清；bin：cp_gate_valid0、cp_gate_reset1、cp_control_edge |
| S-LRSC-PAYLOAD | R-LRSC-004 | active | 10 个使能沿的 io_success 与 io_coreid 原始位型逐次比较 | DPI 返回 void；不读消费者 reference 状态；高位 coreid 不用符号扩展值替代 | 10 次调用逐身份匹配且次数一致；bin：cp_args_success、cp_args_coreid_boundary、cp_args_type_boundary |
| S-LRSC-RESET-GATE | R-LRSC-005 | active | reset 0→1 与 1→0 两侧对照沿调用次数与参数 | 不虚构异步复位或状态清除义务 | 前后对照沿均调用、reset=1 沿 0 次；bin：cp_gate_reset1、cp_reset_recovery |
| S-LRSC-VALID-IGNORED | R-LRSC-003 | active | io_bits_valid=0 与 1 两使能沿调用次数与参数，记录激励取值 | 语义未独立确认（Q3），只作 characterization，不宣称独立通过 | 两沿均记录并比较；结论保持 inferred；bin：cp_valid_field0、cp_valid_field1 |
| S-LRSC-MACRO-CONFIG | R-LRSC-007 | deferred | 构建前收集目标宏定义与头文件解析记录 | 不编造宏定义或 DifftestMacros.svh | 需用户/设计负责人确认（Q1）；bin：cp_macro_config（待构建后登记） |
| S-LRSC-MACRO-BRANCH | R-LRSC-006 | deferred | 非目标宏构建下的源分支与整窗调用次数 | 不以源码现状替代构建证据 | 需按宏组合分别构建并与目标构建成对比较；bin：cp_macro_branch（待构建后登记） |
| S-LRSC-PARENT-CTRLEN | R-LRSC-001 | out-of-domain | 本层无 control 端口，不观察 | 不把父级 control.enable 当成本层已满足前提 | 由父级实例与绑定合同承接；本层不关闭 |
| S-LRSC-CONSUMER-EFFECT | R-LRSC-004 | out-of-domain | 本层只观察桩调用参数 | 不比较消费者 reference 状态 | 由 difftest 运行库承接；本层不关闭 |

## 5. 实现与检查约定（后续阶段）

- 职责分工沿用 ut_project 的 env、transactions、model、checker、coverage、tests；不改写已登记路径或构建配方。
- 测试侧 DPI-C 桩实现 v_difftest_LrScEvent（C 侧按 uint8_t 记录 io_coreid 原始位型），被动记录调用次数、仿真时刻、io_success 与 io_coreid；除记录外不产生任何反向激励或 DUT 副作用。桩是否被 DUT 实际符号解析必须由原生构建与成对控制（使能沿有调用、禁止沿无调用）证明，不能仅以编译通过代替。
- 独立模型/model 由输入激励历史逐拍推导使能沿集合与参数位型，不读取 DUT 内部或桩记录来自证；checker 逐沿比较桩记录与推导预期，并在有界窗口内结清无漏调/多调。Q6 采样竞争由实现阶段在上升沿前稳定驱动并用对照沿验证。
- tests 使用 @pytest.mark.scenario 关联本文件场景 ID，标签只声明关联，不代替实际采样、比较与完成性。coverage 的 bin 名称以本文件计划为口径，后续实现时同步一致性自检，核对行为族、结果域、场景 ID 与 requirement ID 无遗漏或含义不明兜底。

## 6. 退出与残余

- active 场景（6 个）：S-LRSC-CALL-ON、S-LRSC-CALL-CONTINUOUS、S-LRSC-NO-CALL、S-LRSC-PAYLOAD、S-LRSC-RESET-GATE、S-LRSC-VALID-IGNORED。其执行前提为目标宏构建满足 !SYNTHESIS && DIFFTEST && !CONFIG_DIFFTEST_FPGA 且 DifftestMacros.svh 可解析（Q1）；当前该前提未确认，若后续构建无法满足则这些场景不能执行并保持未验证，不得改写为通过。
- deferred 场景（2 个）：S-LRSC-MACRO-CONFIG（Q1 目标宏配置与头文件来源待确认）、S-LRSC-MACRO-BRANCH（非目标宏分支需在确认配置后分别原生构建并成对比较）。
- out-of-domain 场景（2 个）：S-LRSC-PARENT-CTRLEN（父级 control.enable，O-LRSC-CTRLEN / Q8）、S-LRSC-CONSUMER-EFFECT（difftest 消费者 reference 副作用，O-LRSC-CONSUMER）。
- 保留的 gap：Q1 宏配置与 DifftestMacros.svh 受控来源、Q2 LrScEvent bundle 定义与 coreid 宽度/高位语义、Q3 io_bits_valid 语义、Q4 独立需求/复位约定、Q5 byte/uint8_t 类型边界、Q6 采样竞争、DPI 桩符号解析与观察路径未由真实仿真证明。全部 expected 维持 inferred，整体状态 INCOMPLETE；这些 gap 不能因矩阵登记或工作流结束被豁免。

## 7. 结构化验证合同

以下为本 DUT 唯一的 `kind: verification` 块；行为矩阵逐场景记录 outcome 与 status，场景逐条给出 requirement、硬件事务 stimulus、expected、oracle、completion 与 status。planned 仅为计划而非 PASS，本阶段未执行任何场景。

```yaml
kind: verification
dut: DummyDPICWrapper_LrScEvent
behavior_matrix:
  - scenario: S-LRSC-CALL-ON
    outcome: "使能单拍上升沿恰好 1 次调用且 io_success/io_coreid 位型匹配"
    status: planned
  - scenario: S-LRSC-CALL-CONTINUOUS
    outcome: "连续 4 个使能上升沿各 1 次调用，无背压丢失或合并"
    status: planned
  - scenario: S-LRSC-NO-CALL
    outcome: "io_valid=0 与 reset=1 的上升沿 0 次调用，成对使能对照沿各 1 次"
    status: planned
  - scenario: S-LRSC-RESET-GATE
    outcome: "reset 0→1→0 仅禁止 reset=1 沿，前后对照沿各 1 次调用"
    status: planned
  - scenario: S-LRSC-PAYLOAD
    outcome: "success∈{0,1} × coreid∈{0x00,0x01,0x7F,0x80,0xFF} 逐次原始位型匹配"
    status: planned
  - scenario: S-LRSC-VALID-IGNORED
    outcome: "io_bits_valid=0 与 1 两使能沿调用次数与参数一致的候选观测记录"
    status: planned
  - scenario: S-LRSC-CALL-ON
    outcome: "测试侧 v_difftest_LrScEvent 桩符号解析与调用记录观察路径（成对控制）"
    status: gap
    reason: "原生构建尚未执行，DPI 符号是否解析到测试侧桩未由真实仿真证明；且 Q6 采样相位需成对控制验证；补法为构建后运行 S-LRSC-CALL-ON 与 S-LRSC-NO-CALL 成对控制并保留带仿真时刻的桩记录；承接方测试环境与运行阶段。"
  - scenario: S-LRSC-NO-CALL
    outcome: "握手、背压、取消、重试与输出端口 payload 比较"
    status: na
    reason: "DUT 无 ready/backpressure 或输出端口，每个上升沿独立判定 enable（design spec 5.2/5.3）；不虚构握手义务。"
  - scenario: S-LRSC-RESET-GATE
    outcome: "DUT 内部状态清除与异步复位保持义务"
    status: na
    reason: "reset 仅经 enable = io_valid & ~reset 组合门控，DUT 无内部状态寄存器（design spec 5.3）；不虚构状态清除义务。"
  - scenario: S-LRSC-PAYLOAD
    outcome: "DPI 返回值或响应通道比较"
    status: na
    reason: "v_difftest_LrScEvent 返回 void，无返回值或响应通道（design spec 5.3）。"
  - scenario: S-LRSC-PAYLOAD
    outcome: "LrScEvent bundle 字段宽度、编码、身份与 coreid 高位语义的独立确认（Q2）"
    status: gap
    reason: "LrScEvent bundle 定义文件未提供，8 位 coreid 与字段含义仅由生成端口和 DPIC.scala 推断；若消费者需要更多身份位现有端口装不下；补法为请提供 bundle 定义与 v_difftest_LrScEvent 合同；承接方 difftest bundle/需求负责人。"
  - scenario: S-LRSC-VALID-IGNORED
    outcome: "io_bits_valid 是否应门控调用的独立语义确认（Q3）"
    status: gap
    reason: "Q3 未确认：无独立 LrScEvent/valid 合同，仅由 DiffExtLrScEvent.v 中 io_valid 无读者及 DPIC.scala#L198-L202 推断；补法为请需求负责人确认 valid 字段在本包装层的预期语义；承接方需求负责人。"
  - scenario: S-LRSC-MACRO-CONFIG
    outcome: "目标宏配置 DIFFTEST/CONFIG_DIFFTEST_FPGA/SYNTHESIS 与 DifftestMacros.svh 受控来源确认（R-LRSC-007）"
    status: gap
    reason: "Q1 未确认：未登记 ut_native_build_recipe，DifftestMacros.svh 在工作区缺失；无法判定 R-LRSC-001..005 是否适用于本次构建；补法为请用户/设计负责人提供目标宏配置与受控头文件位置并登记配方；承接方用户/设计负责人/工程构建。"
  - scenario: S-LRSC-MACRO-BRANCH
    outcome: "非目标宏组合（SYNTHESIS、未定义 DIFFTEST、CONFIG_DIFFTEST_FPGA）构建下无 DPI 逻辑且整窗 0 次调用"
    status: gap
    reason: "需按非目标宏配置重新原生构建，并受 Q1 头文件与构建配方未确认阻塞；补法为确认后用各宏组合分别构建、施加相同合法激励并与目标构建成对比较；承接方工程构建与运行阶段。"
  - scenario: S-LRSC-PARENT-CTRLEN
    outcome: "父级 control.enable 生成取值与绑定"
    status: out-of-domain
    reason: "O-LRSC-CTRLEN：control.enable 未导出到本层端口，属父级实例与绑定合同责任（DPIC.scala#L370-L379，Q8）；本层不证明。"
  - scenario: S-LRSC-CONSUMER-EFFECT
    outcome: "v_difftest_LrScEvent 调用后消费者 reference 状态副作用"
    status: out-of-domain
    reason: "O-LRSC-CONSUMER：C/C++ 消费者实现（difftest-dpic.h、DUT_BUF、diffstate_buffer）未提供，属 difftest 运行库责任；本 DUT 只观察调用参数位型。"
scenarios:
  - id: S-LRSC-CALL-ON
    requirement: R-LRSC-001
    stimulus: "前置：目标宏配置满足 !SYNTHESIS && DIFFTEST && !CONFIG_DIFFTEST_FPGA 且 DifftestMacros.svh 可解析。上游在 clock 上升沿前稳定驱动 DUT 端口 reset=0、io_valid=1、io_bits_valid=1、io_bits_success=1、io_bits_coreid=0x01；该上升沿为单周期调用事件（非握手、无 ready/backpressure），组合 enable=io_valid & ~reset=1；下一上升沿前改驱动 io_valid=0（其余不变）作对照沿。"
    expected: "使能上升沿测试侧 DPI-C 桩 v_difftest_LrScEvent 恰好记录 1 次调用，调用仿真时刻等于该上升沿，io_success 位型=1、io_coreid 原始位型=0x01；对照沿 0 次调用；DUT 无其他输出或副作用，DPI 返回 void。"
    oracle: "由输入激励历史按候选规则 enable=io_valid & ~reset 独立推导应调用沿与参数（设计规格 R-LRSC-001/002/004，basis=inferred）；独立需求合同缺失（Q4），不读取 DUT 内部或桩记录自证。"
    completion: "在有界窗口（2 个连续上升沿）内逐沿核对调用次数、时刻与参数位型与推导一致；对照沿实际记录到调用以证明观察路径生效；独立合同确认前结论标注 inferred。"
    status: active
  - id: S-LRSC-CALL-CONTINUOUS
    requirement: R-LRSC-001
    stimulus: "前置同 S-LRSC-CALL-ON。上游在连续 4 个 clock 上升沿前保持 reset=0、io_valid=1、io_bits_valid=1，并逐沿驱动不同参数：第 1 沿 io_bits_success=0/io_bits_coreid=0x00，第 2 沿 1/0x01，第 3 沿 0/0x7F，第 4 沿 1/0x80；第 5 沿前改 io_valid=0。每个使能沿是独立的单周期调用事件，无背压或合并。"
    expected: "4 个使能上升沿各恰好 1 次调用，调用时刻与 4 个上升沿一一对应，io_success 与 io_coreid 位型逐沿匹配；第 5 沿 0 次调用；无多余调用。"
    oracle: "输入激励历史与候选使能规则 enable=io_valid & ~reset 逐沿推导（设计规格 R-LRSC-001，basis=inferred）；无流水线或状态累积，不假设握手。"
    completion: "对 4 次调用逐身份/位型与时刻对账，确认无漏调、多调或合并；有界窗口 5 沿结清。"
    status: active
  - id: S-LRSC-NO-CALL
    requirement: R-LRSC-002
    stimulus: "前置同 S-LRSC-CALL-ON。按上升沿序列驱动 DUT 端口：E1 对照沿 reset=0/io_valid=1/io_bits_success=1/io_bits_coreid=0x10；E2 禁止沿 reset=0/io_valid=0（参数仍驱动 0/0xFF）；E3 对照沿 reset=0/io_valid=1/io_bits_success=0/io_bits_coreid=0x01；E4 禁止沿 reset=1/io_valid=1（参数 1/0x80）；E5 对照沿 reset=0/io_valid=1/io_bits_success=1/io_bits_coreid=0x02；所有输入沿前稳定。"
    expected: "E2（io_valid=0）与 E4（reset=1）各 0 次调用；E1、E3、E5 各恰好 1 次调用且参数匹配当沿位型；无其他副作用。"
    oracle: "输入历史与候选使能规则 enable=io_valid & ~reset 推导应调用集合（设计规格 R-LRSC-002，basis=inferred）；成对控制同时需要对照沿有调用与禁止沿无调用。"
    completion: "5 个上升沿逐沿结清调用次数；若对照沿均无调用则视为观察路径失效而非通过；窗口内无意外调用。"
    status: active
  - id: S-LRSC-PAYLOAD
    requirement: R-LRSC-004
    stimulus: "前置同 S-LRSC-CALL-ON。在连续 10 个使能上升沿前驱动 reset=0、io_valid=1，逐沿组合 io_bits_success∈{0,1} 与 io_bits_coreid∈{0x00,0x01,0x7F,0x80,0xFF}：前 5 沿 success=0 配五个 coreid，后 5 沿 success=1 配五个 coreid；每沿输入稳定并在该沿后观察桩记录。"
    expected: "10 次调用逐沿一一对应；桩记录的 io_success 位型与驱动值一致，io_coreid 原始 8 位位型与驱动值一致，包括 0x80/0xFF 不作符号扩展误判；调用次数恰为 10，无漏调多调；DPI 返回 void。"
    oracle: "输入激励历史与设计规格 R-LRSC-004 候选位型透传规则（basis=inferred；bundle 定义 Q2 待确认）；类型边界按 DPIC.scala#L44 的 SV byte 有符号表示与 C uint8_t 原始位型区分，不读 DUT 内部。"
    completion: "10 次调用按身份与位型逐次比较且调用次数一致；高位 coreid 比较显式记录原始十六进制位型；消费者需要的身份位若超过 8 位保持未证明。"
    status: active
  - id: S-LRSC-RESET-GATE
    requirement: R-LRSC-005
    stimulus: "前置同 S-LRSC-CALL-ON。上游保持 io_valid=1、io_bits_valid=1，在 3 个连续 clock 上升沿前分别驱动 reset=0（E1 对照，io_bits_success=1/io_bits_coreid=0x11）、reset=1（E2 禁止，io_bits_success=0/io_bits_coreid=0x22）、reset=0（E3 对照，io_bits_success=1/io_bits_coreid=0x33）；reset 仅为组合门控项，不接 dpic。"
    expected: "E2（reset=1）0 次调用；E1 与 E3 各恰好 1 次调用且参数匹配各自沿；reset 从 0→1 与 1→0 只影响当沿使能，不虚构异步复位或状态清除观察。"
    oracle: "输入历史与 enable=io_valid & ~reset 及源码核对 reset 只出现在 enable 表达式（设计规格 R-LRSC-005，basis=inferred；复位约定 Q4 待确认）。"
    completion: "前后对照沿均有调用且 reset=1 沿无调用，3 沿逐拍结清；Q4 确认前结论保持 inferred，不计为独立通过。"
    status: active
  - id: S-LRSC-VALID-IGNORED
    requirement: R-LRSC-003
    stimulus: "前置同 S-LRSC-CALL-ON。上游在 2 个使能上升沿前驱动 reset=0、io_valid=1、io_bits_success=1、io_bits_coreid=0x22；E1 驱动 io_bits_valid=0，E2 驱动 io_bits_valid=1；同时记录激励中 io_bits_valid 的实际取值。"
    expected: "候选预期：E1 与 E2 各恰好 1 次调用且参数位型相同（io_success=1、io_coreid=0x22），io_bits_valid 不门控调用也不改变参数；语义未独立确认（Q3），只作 characterization 记录，不宣称独立通过。"
    oracle: "设计规格 R-LRSC-003 的候选推断（DiffExtLrScEvent.v 中 io_valid 无读者且不在 DPI 参数中，DPIC.scala#L198-L202；basis=inferred，Q3 待需求负责人确认）；不以本观测反推正确语义。"
    completion: "记录并比较两沿调用次数与参数；若仅一沿调用或参数被改变，保留现象并结合 Q3 待确认归因，不修改 expected 消差。"
    status: active
  - id: S-LRSC-MACRO-CONFIG
    requirement: R-LRSC-007
    stimulus: "在开始原生构建前，收集本次 UT 的目标宏配置（DIFFTEST/CONFIG_DIFFTEST_FPGA/SYNTHESIS）与 DifftestMacros.svh 的受控来源位置并登记 ut_native_build_recipe；本场景不驱动 DUT 端口。"
    expected: "由用户/设计负责人及受控构建配置独立确认目标宏使 DPI 逻辑分支生效且头文件可解析；否则判定 R-LRSC-001..005 适用前提未成立，不进入目标构建。"
    oracle: "外部用户/设计负责人提供的配置要求、头文件来源与构建配方（当前缺失，Q1 open）；不得自行编造头文件或宏定义。"
    completion: "取得并记录独立确认的配置与头文件位置、登记构建配方后关闭；在当前无外部确认时保持 deferred/open 且不计为通过。"
    status: deferred
    reason: "Q1：未登记 ut_native_build_recipe，DifftestMacros.svh 在工作区缺失且目标宏配置未确认（绑定样本含 --fpga-platform 可能对应 CONFIG_DIFFTEST_FPGA）；补法为请用户/设计负责人提供目标宏配置与受控头文件位置；承接方用户/设计负责人/工程构建。"
  - id: S-LRSC-MACRO-BRANCH
    requirement: R-LRSC-006
    stimulus: "在非目标宏组合下进行原生构建：分别定义 SYNTHESIS、未定义 DIFFTEST、定义 CONFIG_DIFFTEST_FPGA（定义 DIFFTEST 时需可解析 DifftestMacros.svh）；构建后在 clock 上升沿前驱动与 S-LRSC-CALL-ON 相同的 DUT 端口合法激励（io_valid=1、reset=0 等）并观察整窗桩调用。"
    expected: "各非目标宏构建下 DiffExtLrScEvent 不含 DPI 导入/调用逻辑，整个仿真窗口内 v_difftest_LrScEvent 桩 0 次调用；与目标宏构建 S-LRSC-CALL-ON 的调用形成成对比较。"
    oracle: "DiffExtLrScEvent.v 宏分支（#L2-L6、#L15-L31）与真实构建宏记录（basis=inferred）；不以源码现状替代构建证据。"
    completion: "每个非目标宏组合真实构建、记录宏定义与源分支核对，并运行同一合法激励确证 0 次调用；若头文件或构建配方不可得则保持 gap，不虚构通过。"
    status: deferred
    reason: "需在非目标宏配置下重新原生构建，且受 Q1 头文件与构建配方未确认阻塞；补法为确认配置后按宏组合分别构建、施加相同激励并与目标构建成对比较；承接方工程构建/操作者与运行阶段。"
  - id: S-LRSC-PARENT-CTRLEN
    requirement: R-LRSC-001
    stimulus: "本层不构造激励：DPIC.scala#L370-L379 的 control.enable 由父级实例 XSTop...difftest_lrsc_1 产生且未导出到本 DUT 端口，本 DUT 端口仅有 clock/reset/io_valid。"
    expected: "由父级实例与绑定合同证明 control.enable 的生成取值及与 io_valid/reset 的合并方式；本 DUT 不声称验证。"
    oracle: "父级实例、绑定合同与生成器 DPIC.scala#L370-L379（当前缺失，Q8）；本层无独立端口依据。"
    completion: "由父级实例验证承接并记录证据；本 DUT 侧不关闭该项，也不将其当作本层已满足前提。"
    status: out-of-domain
    reason: "O-LRSC-CTRLEN：control.enable 无本层端口，属父级实例与绑定合同责任（Q8）；不扩大本层范围也不降低本层关于 io_valid/reset 的候选检查。"
  - id: S-LRSC-CONSUMER-EFFECT
    requirement: R-LRSC-004
    stimulus: "本层只按 S-LRSC-PAYLOAD 等场景驱动 DUT 输入端口并观察测试侧桩的调用参数；不驱动消费者实现、不写 difftest reference 状态。"
    expected: "调用后 difftest reference 状态变化由消费者库定义（DPIC.scala#L117-L124 的 diffstate_buffer/packet 赋值）；本 DUT 不观察也不比较。"
    oracle: "difftest 运行库源码/版本与消费者合同（工作区未提供）；本层无观察路径。"
    completion: "由 difftest 消费者以自身合同承接验证；本层不关闭该项，不把调用参数正确当作 reference 效果已证明。"
    status: out-of-domain
    reason: "O-LRSC-CONSUMER：v_difftest_LrScEvent 的 C/C++ 实现（difftest-dpic.h、DUT_BUF、diffstate_buffer）未提供；属 difftest 运行库责任。"
```


## 8. 基础事务 API 合同与最小合法事务判据（阶段 9）

本阶段在既有 `transactions.py` / `env/__init__.py` 内固定基础事务 API，不改变既有场景、行为矩阵及 Q1–Q8 未确认项。以下 API 判据与场景 expected 均保持 `inferred`（无启动时独立文档，`document_mode=derive`），且当前构建 `rtl_defines=[]` 未编入 DIFFTEST DPI 分支、DUT 无输出端口，因此本阶段只核对 API 准入、输入边沿快照与义务守恒，不宣称任何 DPI 调用或 DUT 功能通过。

### 8.1 事务 API 与四类语义区分

| 语义 | 稳定 API | 本 DUT 事实与义务边界 |
|---|---|---|
| 请求发射 | `env.exchange(LrScRequest｜字段..., reset=...)`、`env.offer(...)`、`LrScRequest.from_mapping(...)` | 在 clock 上升沿前经唯一 `LrScRequestDriver` 稳定驱动 `io_valid`、`io_bits_valid`、`io_bits_success`、`io_bits_coreid` 与 reset；每次调用只发射一个上升沿。测试只经 env API 驱动，不直接写物理引脚、不在 Execution 内额外 Step。四个字段必须完整且合法；未知字段、缺失字段、越域位值/`coreid`/reset 在发射前报错，且不推进时钟、不增加待结清义务。 |
| 接受/采样 | `env.exchange(...)` 返回 `EdgeExchange.accepted` 与 `InputEdgeObservation` | DUT 无 ready/valid、无背压或握手端口；`accepted=True` 仅表示到达上升沿并由 `InputEdgeMonitor` 捕获 6 个输入引脚的 `RISING_STABLE` 快照（环境链 Scoreboard 核对），不是握手接受，不产生等待或响应义务。 |
| 响应 | `env.dpi_observation_available`、`env.require_dpi_observation()`、`EdgeExchange.response` | DUT 无输出端口且 `v_difftest_LrScEvent` 返回 void；当前构建无 DIFFTEST 分支、无测试侧 DPI 桩，`response` 恒为 `None`，`require_dpi_observation()` 明确抛 `DpiObservationUnavailable`，不得伪造零调用结果或等待响应。 |
| 结束 | `await env.finish()` | 仅核对 submitted/observed/checked 守恒并拒绝遗留义务；不自动补边沿、不自动复位、不推进额外时钟、不生成响应。 |

`EdgeExchange` 公开 `issued`、`accepted`、`response`、`settled` 与 `request/reset/observation` 字段；`env.transaction_semantics`、`HANDSHAKE_SUPPORTED=False`、`RESPONSE_CHANNEL_AVAILABLE=False` 固定上述边界。

### 8.2 最小合法事务与独立判据

下列判据只由输入激励历史与候选规则 `enable = io_valid & ~reset` 独立推导（简单固定答案或性质），不读取 DUT 内部、桩记录或 `model.py` 来自证；因此后续基础 API 测试不依赖可选模型阶段。DPI 调用次数/时刻/参数（若有）仍须待 Q1/Q6 目标宏构建与桩观察路径成立后按既有场景 completion 核对；当前构建下不可观察，不写 PASS。

| 用例/场景 | 最小合法事务（每沿字段） | 独立 expected（固定答案/性质） | 当前构建边界 |
|---|---|---|---|
| API-LEGAL-MIN | 单沿：`reset=0, io_valid=1, io_bits_valid=1, io_bits_success=1, io_bits_coreid=0x01` | 一次 offer 只产生一个上升沿快照，6 引脚值与驱动值逐项相等且 phase=RISING_STABLE；`finish()` 返回 submitted=observed=checked=1；`response=None`。 | 仅输入链与 API 语义；无 DPI 输出。 |
| API-LEGAL-REJECT | 未知字段（如 `bogus`/`clock`）、缺失任一必需字段、位字段越域、`coreid` 越域或非整数、`reset` 越域 | 发射前抛出明确异常，驱动未调用、`history` 为空、`finish()` 计数为 0/0/0、reset 电平未改变。 | 合法准入负对照，非正常功能反例。 |
| S-LRSC-CALL-ON | E1 `reset=0, io_valid=1, io_bits_valid=1, io_bits_success=1, io_bits_coreid=0x01`；E2 `io_valid=0`（其余不变） | 独立使能序列 `[1,0]`；快照逐沿匹配；若 DPI 可观察则 E1 恰 1 次调用参数(1,0x01)、E2 0 次。 | DPI 调用不可观察，只核对输入链与使能性质。 |
| S-LRSC-CALL-CONTINUOUS | 4 个使能沿 `success/coreid=(0,0x00),(1,0x01),(0,0x7F),(1,0x80)`，第 5 沿 `io_valid=0` | 独立使能序列 `[1,1,1,1,0]`，逐沿参数位型与驱动一致；若 DPI 可观察则 4 次顺序调用、撤回沿 0 次。 | 同上，不虚构握手/背压。 |
| S-LRSC-NO-CALL | E1 `(reset=0,io_valid=1,io_bits_valid=1,success=1,coreid=0x10)`；E2 `(reset=0,io_valid=0,io_bits_valid=1,success=0,coreid=0xFF)`；E3 `(reset=0,io_valid=1,io_bits_valid=1,success=0,coreid=0x01)`；E4 `(reset=1,io_valid=1,io_bits_valid=1,success=1,coreid=0x80)`；E5 `(reset=0,io_valid=1,io_bits_valid=1,success=1,coreid=0x02)` | 独立使能序列 `[1,0,1,0,1]`；成对控制要求对照沿使能=1、禁止沿使能=0；若 DPI 可观察则 E2/E4 0 次、E1/E3/E5 各 1 次。 | 成对控制目前只能证明输入使能与采样链，不能替代 DPI 观察。 |
| S-LRSC-PAYLOAD | 10 个使能沿：前 5 沿 `success=0` 配 `0x00,0x01,0x7F,0x80,0xFF`，后 5 沿 `success=1` 配同五值 | 独立使能序列 10 个 1；逐沿原始 8 位 `coreid` 与 1 位 `success` 和驱动位型一致，0x80/0xFF 不作符号扩展。 | Q2/Q5 未独立确认；DPI 参数不可观察，保持 inferred。 |
| S-LRSC-RESET-GATE | 3 沿 `io_valid=1, io_bits_valid=1`，`reset=0/1/0` 配 `(success,coreid)=(1,0x11)/(0,0x22)/(1,0x33)` | 独立使能序列 `[1,0,1]`；仅 reset=1 沿门控禁止，前后对照沿正常，不虚构异步复位或状态清除义务。 | Q4 未确认；DPI 不可观察。 |
| S-LRSC-VALID-IGNORED | 2 沿相同参数 `(success=1, coreid=0x22)`，`io_bits_valid=0` 与 `1` | 候选独立使能序列 `[1,1]` 且两沿参数位型相同；仅作 characterization，不改变 Q3/open。 | Q3 未确认；DPI 不可观察，不宣称独立通过。 |

本阶段 API 自检使用 `@pytest.mark.selftest` + `@pytest.mark.envcheck` 归类，不计入 `@pytest.mark.api` DUT 功能覆盖信用；自检 PASS 只证明事务 API 准入、单沿发射、输入快照与义务结清链，不证明 DUT 功能正确性或硬件通过。

### 8.3 当前观察域功能覆盖口径与未观测项

功能覆盖模型由 `ut_project/coverage.py` 维护，并在 `LrScEventEnv.exchange` 经 `EnvironmentChainChecker` 接受边沿快照后通过 `sample_edge(...)` 在真实上升沿采样；活动组在 `RunToffee` 功能覆盖报告中按固定实例名合并。

- 活动正式组（goal 100%）：`lrscevent.call_on`、`lrscevent.no_call`、`lrscevent.reset_gate`、`lrscevent.payload`、`lrscevent.valid_field`，覆盖 6 个 active 场景与 §8.2 即可观察域的输入引脚链及候选使能 `enable = io_valid & ~reset` 判据逐沿比较结果；每个 bin 的 description 保留 checkpoint/requirement/scenario ID，并明确其证据仅由输入引脚与独立使能比较给出，不表示观察到 DPI 调用回执。
- 延迟正式组（goal 100% 保留但不采样）：`lrscevent.macro_branch`、`lrscevent.macro_config`。Q1（目标宏配置与权威 `DifftestMacros.svh` 来源）未确认前不实例化、不自动采样，不伪造分支或配置命中；对应 S-LRSC-MACRO-CONFIG / S-LRSC-MACRO-BRANCH 仍为 deferred。
- 观察缺口：DPI 调用次数、调用时刻、`io_success`/`io_coreid` 实参回执以及“零调用”观察在 `rtl_defines=[]` 构建中不可得（Q1/Q6），`env.dpi_observation_available=False` 且 `require_dpi_observation()` 抛 `DpiObservationUnavailable`；这些义务不在当前功能覆盖 bin 中计为命中，保持未验证并记入残余。
- 禁止以删 bin、降 goal、扩大排除或伪造采样达标；观察边界变化（启用 DIFFTEST 目标宏构建并接入测试侧 DPI-C 桩）后须重新复核本节与覆盖模型。

