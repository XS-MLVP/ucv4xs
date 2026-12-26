
# DummyDPICWrapper_LrScEvent 设计规格

## 1. 范围、身份与依据状态

本文件在输入盘点与需求分析结果的基础上，完成 DUT 功能与端口理解，并持续作为本 DUT 唯一的 `kind: design` 合同。本阶段只形成可被行为分组与检查点直接引用的功能理解：不运行 DUT、不编写用例，也不声称任何行为已经验证。功能规格分析阶段已在本文件内补齐 `behavior_groups` 与 `checkpoints`；因 `document_mode=derive` 且无输入文档，逐行来源映射按 `guide_doc/ut_stages.md` 跳过，不伪造映射。

`runtime_options.ut_document_mode=derive`，`UTProject(action="inspect")` 返回 `documents={}`：工作区没有启动时提供的独立需求/接口文档。RTL、生成器源码与设计草稿只给出候选行为，不能作为独立正确性证明；没有独立依据的行为条目保持 `inferred` 或 `open`，并附可执行的 `next_action`。`confirmed` 只用于启动时已提供且内容未变化的工作区输入事实，不用本文件自身或 RTL 行为自证。

| 项目 | 内容 | 依据状态 |
|---|---|---|
| DUT 名称 | `DummyDPICWrapper_LrScEvent` | confirmed（`UTProject(action="inspect")`） |
| 逻辑身份 | `lsu/dummy_dpic_wrapper` | confirmed（`DummyDPICWrapper_LrScEvent/design__dummy_dpic_wrapper.md#L20-L30`） |
| 生成 top 与切点 | difftest `DPIC.scala:370` 的 `DummyDPICWrapper` 对 LrScEvent bundle 生成；实例样本 `XSTop.core_with_l2.core.memBlock.inner_atomicsUnit.difftest_lrsc_1` | confirmed（同上设计草稿） |
| 绑定样本 | `public-e716c7658 / DefaultConfig / 单核 / CHI E.b / OpenLLC`，含 `--fpga-platform --reset-gen` | confirmed（同上设计草稿） |
| 生成版本 | `DummyDPICWrapper_LrScEvent.sv` 首行标注 CIRCT `firtool-1.162.0-param` | inferred（RTL 注释，非独立合同） |
| 参数与端口形状 | 顶层与 `DiffExtLrScEvent` 均无 Verilog 参数；顶层无输出端口；`io_bits_coreid` 为 8 位；wrapper 只例化一个 `dpic` 子模块 | inferred（RTL 端口清单与生成器结构，不能替代独立接口合同） |
| 请求来源 | 用户要求构建 Toffee 单元测试环境、运行仿真并验证功能正确性与覆盖，报告已验证结果与局限 | confirmed（本轮 `user_instruction`） |

### 1.1 输入盘点

三个 RTL 文件的字节指纹记录在 `ut_project/results/input_inventory.json`；本阶段未覆盖或修改任何输入文件。`UTProject(action="inspect")` 返回的 RTL 指纹与本轮读取内容一致。

| 输入路径 | 内容 | 依据状态与用途 |
|---|---|---|
| `DummyDPICWrapper_LrScEvent/DummyDPICWrapper_LrScEvent.sv` | 顶层 wrapper 生成 RTL | inferred（候选行为与端口形状来源，不能单独证明正确性） |
| `DummyDPICWrapper_LrScEvent/DiffExtLrScEvent.v` | 被例化 DPIC 模块（DPI-C 调用与宏门控） | inferred（候选行为来源） |
| `DummyDPICWrapper_LrScEvent/DPIC.scala` | difftest DPIC 生成器源码 | inferred（解释生成结构、DPI 参数过滤、`hasValid` 与端口约定） |
| `DummyDPICWrapper_LrScEvent/design__dummy_dpic_wrapper.md` | 设计草稿：自述只确认设计身份、来源与切点，接口/合法域/行为合同待评审 | confirmed 仅限身份、来源、切点；其余记为 open |
| `DummyDPICWrapper_LrScEvent/verification__dummy_dpic_wrapper.md` | 验证草稿：上一轮接入状态为显式失败骨架，尚未完成真实环境 | open（无已验证内容） |
| `DifftestMacros.svh` | `DiffExtLrScEvent.v` 在 DIFFTEST 分支 `include` 的头文件 | 缺失（工作区未找到该文件） |

## 2. 顶层接口、内部连线与合法输入域

### 2.1 顶层端口与内部连线

`DummyDPICWrapper_LrScEvent` 只有输入端口，没有输出端口，也没有 Verilog 参数。顶层只例化一个 `DiffExtLrScEvent dpic`，其连接如下表。所有端口都是单比特或 8 位逻辑端口，没有时钟域交叉，也没有 ready/valid 握手或背压端口。

| 端口 | 方向 | 位宽 | 内部连接 | 说明与可观察性 |
|---|---|---|---|---|
| `clock` | input | 1 | wrapper 与 `dpic.clock` | 唯一时序输入；DPI 调用在 `always @(posedge clock)` 中触发 |
| `reset` | input | 1 | 仅参与 `enable = io_valid & ~reset`，不进入 `dpic` | 组合门控项，不是子模块的复位端口；DUT 无内部状态可清除 |
| `io_valid` | input | 1 | 参与 `enable = io_valid & ~reset` | 外层 `Valid` 的 `valid`，是调用使能的主要来源 |
| `io_bits_valid` | input | 1 | wrapper → `dpic.io_valid` | 子模块端口存在，但 `DiffExtLrScEvent` 函数体未引用，也不在 DPI 参数中 |
| `io_bits_success` | input | 1 | wrapper → `dpic.io_success` → DPI `bit io_success` | LrSc 事件成功标志，按位型透传 |
| `io_bits_coreid` | input | [7:0] | wrapper → `dpic.io_coreid` → DPI `byte io_coreid` | LrSc 事件所属 coreid，按 8 位位型透传 |
| （输出） | — | — | 无 | 没有输出端口；只能通过 DPI-C 调用副作用观察 |

核对源码读写者与生成端口：

- `enable` 的写者是 `DummyDPICWrapper_LrScEvent.sv#L11-L17`，读者是 `DiffExtLrScEvent.v#L25-L28` 的 `if (enable)`；顶层没有把 `reset` 或 `io_bits_valid` 接入 `enable`。
- `io_bits_valid` 的写者是 wrapper 的 `.io_valid(io_bits_valid)`，在 `DiffExtLrScEvent.v#L7-L32` 中只有端口声明 `io_valid` 与未使用的 `_dummy_unused`，没有读者；`DPIC.scala#L198-L202` 在 `gen.bits.hasValid` 为真时从 `dpicFuncArgs` 过滤掉 `io_valid`，与 RTL 中 DPI 原型只有 `io_success`、`io_coreid` 一致。
- `io_success` 与 `io_coreid` 的写者是 wrapper 的端口连接，读者是 `DiffExtLrScEvent.v#L19-L22` 的 DPI-C 原型和 `#L25-L27` 的调用实参。
- `DPIC.scala#L370-L379` 的生成器源码显示 `dpic.enable := io.valid && control.enable && !reset.asBool`，但生成的顶层没有 `control` 端口，`enable` 只剩 `io_valid & ~reset`；`control.enable` 的取值与父级绑定不在本 DUT 端口上，作为上层责任记录（见 O-LRSC-CTRLEN）。

### 2.2 合法输入域

以下均为候选约定（inferred/open），独立合同缺失：

- 输入均为同步端口，在 `clock` 上升沿被采样；RTL 没有建立/保持时间约束，测试应在上升沿前稳定驱动并在该沿后观察。
- `io_valid`、`reset`、`io_bits_valid`、`io_bits_success` 可取 0/1；`io_bits_coreid` 为任意 8 位值（0–255）。单核绑定样本中 coreid 常见值为 0，但合法取值范围与高位语义待 LrScEvent 定义确认。
- 没有 ready/backpressure、没有握手取消或重试语义；每个时钟沿独立判定 `enable`，连续多个上升沿满足 `enable=1` 时每个沿各调用一次。
- `reset` 是组合参与 `enable` 的门控项，不要求在时钟外保持或具有异步复位语义；复位只阻止该沿调用，不清除任何内部状态（DUT 无状态）。同步/异步复位约定待确认。
- `io_valid=1` 且 `io_bits_valid=0` 在端口层可构成；该组合是否属于合法生产可达场景、以及是否应禁止/忽略调用，属于待确认问题（Q3）。
- 宏配置域：只有当 `!SYNTHESIS && DIFFTEST && !CONFIG_DIFFTEST_FPGA` 时 RTL 才包含 DPI 导入与调用逻辑；本次 UT 的目标宏配置、`DifftestMacros.svh` 来源与构建配方尚未确认（Q1）。

## 3. 责任边界与上下游

| 范围 | 承接方 | 状态 |
|---|---|---|
| 单拍 DPI-C 调用门控（`enable = io_valid & ~reset`）与参数转发（`io_success`、`io_coreid`） | 本 DUT `DummyDPICWrapper_LrScEvent` | 本层可检查的候选行为（inferred） |
| 产生 `Valid[LrScEvent]`、`control.enable` 来源（生成器 `DPIC.scala` 中 `io.valid && control.enable && !reset.asBool`，顶层已合并为 `io_valid & ~reset`）、`reset` 与 `clock` | 父级实例 `XSTop...difftest_lrsc_1` 及其上层 | 父级/跨接口协作不由本 DUT 证明；`control.enable` 未导出到本层端口 |
| `v_difftest_LrScEvent` 的 C/C++ 实现（`difftest-dpic.h`、`DUT_BUF`、`diffstate_buffer`、`if (!diffstate_buffer) return;` 等）以及调用后对 reference 状态的影响 | difftest 运行库/消费者，不属于本 DUT | 未提供该实现，本 DUT 不证明其结果 |
| `--fpga-platform`、`--reset-gen` 与 `CONFIG_DIFFTEST_FPGA` 等平台配置对生成 RTL 的宏选择 | 工程构建配置/操作者 | 待确认（Q1） |
| `LrScEvent` bundle 的字段定义（宽度、编码、单位、身份） | difftest bundle 定义文件（未提供） | 未证明（Q2） |

## 4. 观察点精度与未证明义务

本 DUT 没有输出端口，唯一可观察后果是 `DiffExtLrScEvent` 在 `always @(posedge clock)` 中调用 DPI-C 函数 `v_difftest_LrScEvent`。因此单元测试需要：

- 在测试侧提供 `v_difftest_LrScEvent` 的 C/C++ DPI 实现（桩），被动记录每次调用的次数、到达时刻与 `io_success`/`io_coreid` 位型，不得反向影响 DUT 行为；
- 该记录只是观察机制，不是独立 oracle；独立判据来自输入激励历史与经确认的接口合同，当前合同缺失时只能算 inferred 候选检查；
- 必须通过真实原生构建和仿真验证该符号被 DUT 解析到测试侧实现；若仿真环境无法截获该 DPI 调用，属于观察缺口，需报告并保持未验证，不得用其他信号替代或伪造结论。

以下为同一套观察点 ID（供后续要求、检查点与残余引用）。内部语义宽度与导出端口不一致或消费者需要的字段不能按现有端口改小需求；没有独立依据时不关闭。

| id | 字段/行为 | 内部语义与源码位置 | 实际端口/观察路径 | 消费者需要 | 判断 | 关闭条件 | 承接 | 影响 |
|---|---|---|---|---|---|---|---|---|
| O-LRSC-CALL | DPI 调用发生、次数与仿真时刻 | `DiffExtLrScEvent.v#L25-L28` 的 `always @(posedge clock) if (enable)` | DUT 无输出端口；依赖测试侧 `v_difftest_LrScEvent` 桩记录 | difftest 运行时捕获每次事件 | 未证明（需测试侧桩观察） | 原生构建把 DPI 符号解析到测试侧桩，并以成对控制验证有调用/无调用 | 测试环境 | 未截获调用时无法从 DUT 端口下结论 |
| O-LRSC-SUCCESS | 1 位 `io_success` 位型 | wrapper `io_bits_success` → `dpic.io_success` → DPI `bit` | 测试侧桩记录参数 | `DUT_BUF` 事件字段与 reference 比较 | 留下（inferred） | 提供 LrScEvent 与 `v_difftest_LrScEvent` 独立合同 | difftest bundle/消费者 | 透传位型正确性未独立确认 |
| O-LRSC-COREID | 8 位 `io_coreid` 身份与位型 | wrapper `io_bits_coreid[7:0]` → `dpic.io_coreid` → DPI `byte` | 测试侧桩记录原始 8 位；SV `byte` 为有符号、C 侧按 `DPIC.scala#L44` 为 `uint8_t` | `DUT_BUF(io_coreid,...)` 以 coreid 选择实例缓冲区 | 留下（inferred；类型边界见 Q5） | 提供 bundle 定义与消费者合同，确认 0–255 位型与高位语义 | difftest bundle/消费者 | 若消费者需要更多身份位，现有 8 位端口装不下，需求不得改小 |
| O-LRSC-VALID | `io_bits_valid` 语义 | wrapper 连到 `dpic.io_valid`；`DiffExtLrScEvent.v` 未读该端口；`DPIC.scala#L198-L202` 在 `hasValid` 时过滤 `io_valid` | 端口可见但无输出效果；DPI 参数中无 `io_valid` | bundle 的 `valid` 字段语义待确认 | 留下/open（Q3） | 由需求负责人确认 valid 是否应门控调用或仅占位 | 需求负责人 | 不能自行把 `io_bits_valid` 写成门控条件 |
| O-LRSC-RESET | `reset` 语义 | wrapper 仅将 `reset` 用于 `enable = io_valid & ~reset`；不接 `dpic` | 通过桩记录该沿是否调用 | 复位期间禁止副作用与生效沿 | 留下/open | 提供独立复位合同确认极性、同步/异步与调用禁止要求 | 需求负责人 | 不能假定异步复位或状态清除义务 |
| O-LRSC-MACRO | 宏分支与构建配置 | `DiffExtLrScEvent.v#L2-L6,L15-L31` 的 `SYNTHESIS`/`DIFFTEST`/`CONFIG_DIFFTEST_FPGA` 分支；`include "DifftestMacros.svh"` | 构建宏与头文件解析；工作区缺失该头文件 | 目标 UT 构建是否包含 DPI 调用 | open（Q1） | 确认目标宏配置并提供受控头文件位置、登记构建配方 | 工程构建/操作者 | 若目标配置定义 `CONFIG_DIFFTEST_FPGA` 或未定义 `DIFFTEST`，DUT 无可观察调用 |
| O-LRSC-CTRLEN | `control.enable` | `DPIC.scala#L370-L379` 的 `io.valid && control.enable && !reset.asBool` | 生成顶层无 `control` 端口，只保留 `io_valid & ~reset` | 父级控制使能 | 承接/未证明 | 由父级实例与绑定合同证明 `control.enable` 的生成取值 | 父级实例 | 本 DUT 不能证明 `control.enable` 行为 |
| O-LRSC-CONSUMER | 消费者状态副作用 | `DPIC.scala#L117-L124` 的 `if (!diffstate_buffer) return;` 与 packet 赋值 | 工作区未提供 C/C++ 实现与 `difftest-dpic.h` | reference 状态更新与比较 | 未提供 | 提供 difftest 运行库源码/版本与消费者合同 | difftest 消费者 | 本 DUT 不证明调用后的 reference 效果 |

## 5. 候选行为要求与端口核对

### 5.1 候选行为清单

下表把候选行为整理为后续分组与检查点可直接引用的要求；每条都给出合法前提、事件、结果/禁止副作用、观察与时间关系。全部条目目前只能保持 inferred/open。

| 要求 ID | 合法前提 C | 事件 E | 结果 R 与禁止副作用 F | 观察与时间关系 | 依据状态 |
|---|---|---|---|---|---|
| R-LRSC-001 | 宏满足 `!SYNTHESIS && DIFFTEST && !CONFIG_DIFFTEST_FPGA`，`DifftestMacros.svh` 可解析 | `clock` 上升沿采样到 `enable = io_valid & ~reset = 1` | 调用一次 `v_difftest_LrScEvent(io_success=io_bits_success, io_coreid=io_bits_coreid)`；DPI 返回 void；无其他输出或副作用 | 每个 `clock` 上升沿按该沿采样值判定；测试侧桩记录调用次数、时刻与参数（DUT 无输出端口） | inferred |
| R-LRSC-002 | 同上宏配置 | `clock` 上升沿采样到 `enable = io_valid & ~reset = 0`（`io_valid=0` 或 `reset=1`） | 不得调用 `v_difftest_LrScEvent`；无其他副作用 | 每个 `clock` 上升沿；桩记录无调用 | inferred |
| R-LRSC-003 | 同上宏配置 | `clock` 上升沿 `io_valid=1`、`reset=0` 且 `io_bits_valid=0` | 仍按 R-LRSC-001 调用；`io_bits_valid` 连到 `dpic.io_valid` 但函数体未读且不在 DPI 参数中，不产生额外副作用 | 每个 `clock` 上升沿；桩记录调用与激励中 `io_bits_valid` 的取值 | inferred，语义待确认（Q3） |
| R-LRSC-004 | 同上宏配置 | 任意 8 位 `io_bits_coreid` 与 1 位 `io_bits_success` 随调用到达 | DPI 收到 1 位位型 `io_success` 与 8 位位型 `io_coreid`，位型原样透传；DPI 函数返回 void，无返回值；不改变其他状态 | 每次调用同一上升沿；桩按原始位型记录并显式区分 SV `byte` 与 C `uint8_t` 边界（Q5） | inferred，字段定义待确认（Q2） |
| R-LRSC-005 | 同上宏配置 | `reset=1` 的 `clock` 上升沿 | 不调用 DPI（`reset` 仅经 `~reset` 组合门控进入 `enable`，不接 `dpic`）；DUT 无内部状态可清除，不虚构异步复位或状态保留义务 | 每个 `clock` 上升沿；桩记录无调用 | inferred，复位约定待确认（Q4） |
| R-LRSC-006 | 宏配置不同时满足 `!SYNTHESIS && DIFFTEST && !CONFIG_DIFFTEST_FPGA`（定义 `SYNTHESIS`、未定义 `DIFFTEST` 或定义 `CONFIG_DIFFTEST_FPGA`） | 整个仿真期间 | `DiffExtLrScEvent` 不含 DPI 导入/调用逻辑，模块无可观察行为；若定义 `DIFFTEST` 则必须能解析 `DifftestMacros.svh` | 整个仿真期间；通过构建宏与源分支核对 | inferred，目标宏配置待确认（Q1） |
| R-LRSC-007 | 开始原生构建前 | 确定本次 UT 的目标宏配置与头文件可用性 | 目标构建必须明确 `DIFFTEST`/`CONFIG_DIFFTEST_FPGA`/`SYNTHESIS` 选择与 `DifftestMacros.svh` 受控来源，才能判定 R-LRSC-001..005 是否适用于本构建；不得自行编造头文件或宏定义 | 构建配置与头文件解析记录 | open（Q1） |

### 5.2 时序、采样与并发

- `DiffExtLrScEvent` 在 `always @(posedge clock)` 中读取组合使能 `enable`；wrapper 不寄存输入，`enable` 由 `io_valid & ~reset` 组合得到。因此调用发生在上升沿，参数取该沿的输入采样值。
- 测试环境必须在上升沿前稳定驱动输入并在该沿后观察；调用记录应带仿真时刻，以区分相邻上升沿；与测试平台同沿竞争的问题见 Q6，后续需用成对控制验证采样相位。
- DUT 没有内部状态、没有流水线、没有并发事务、没有 ready/backpressure、没有取消/重试/完成握手；每个时钟沿独立判定，连续使能的每个上升沿各产生一次调用。
- DPI 函数返回 void，没有返回值或响应通道；消费者状态变化不属于本 DUT 的责任或可观察端口。

### 5.3 禁止副作用与不适用项

- 除 R-LRSC-001/R-LRSC-003 规定的 DPI 调用外，DUT 不得产生任何输出、寄存器更新或其他副作用；DUT 没有输出端口。
- 顶层与子模块均无 Verilog 参数；`io_bits_coreid` 固定 8 位；不假设可配置参数变体。
- 不适用项：无握手/背压/取消/重试义务；无输出端口 payload 比较；无内部状态清除或复位保留义务；无 DPI 返回值义务。这些“不适用”不能反过来用来缩小消费者需要的观察字段或降低行为要求。

### 5.4 行为族与来源归属

行为族与来源归属在 `kind: design` 块的 `behavior_groups` 中维护，覆盖现有全部要求 R-LRSC-001..007。每个行为族标明行为、来源、本层责任与要求的引用；来源目前均为 RTL/生成器源码或待确认来源，依据状态保持 inferred/open。

| 行为族 | 来源 | 本层责任与边界 | 关联要求 |
|---|---|---|---|
| G-LRSC-CALL-GATE | `DummyDPICWrapper_LrScEvent.sv#L11-L17`、`DiffExtLrScEvent.v#L25-L28` | 单拍调用门控与调用次数；父级产生 io_valid/reset/clock/control.enable 不由本 DUT 证明 | R-LRSC-001, R-LRSC-002 |
| G-LRSC-RESET-GATE | `DummyDPICWrapper_LrScEvent.sv#L13` | reset 经 `~reset` 组合门控禁止调用；无内部状态清除义务 | R-LRSC-005 |
| G-LRSC-PAYLOAD | `DiffExtLrScEvent.v#L19-L22,L25-L27`、`DPIC.scala#L44` | 1 位 io_success 与 8 位 io_coreid 位型透传；消费者 reference 副作用归 difftest 运行库 | R-LRSC-004 |
| G-LRSC-VALID-FIELD | `DiffExtLrScEvent.v#L7-L28`、`DPIC.scala#L198-L202` | io_bits_valid 连到 dpic.io_valid 但未读且不在 DPI 参数；是否门控待确认 | R-LRSC-003 |
| G-LRSC-MACRO-CONFIG | `DiffExtLrScEvent.v#L2-L6,L15-L31` | 宏分支决定是否生成 DPI 逻辑；目标宏配置与 DifftestMacros.svh 由构建/操作者确认 | R-LRSC-006, R-LRSC-007 |

未分类来源与出域留项（不计入行为族，也不能放入“其他”掩盖）：

- O-LRSC-CTRLEN：`DPIC.scala#L370-L379` 的 `control.enable` 未导出到本层端口，作为父级实例与绑定合同责任；本 DUT 不证明父级控制使能取值。
- O-LRSC-CONSUMER：`DPIC.scala#L117-L124` 的消费者 `diffstate_buffer` 与 packet 副作用未提供 C/C++ 实现，属于 difftest 运行库责任；本 DUT 不证明调用后的 reference 效果。
- O-LRSC-MACRO：目标宏配置与 `DifftestMacros.svh` 受控来源未确认（Q1）；在确认前 R-LRSC-001..005 的适用构建未定，R-LRSC-006/007 本身保持 open。

### 5.5 功能点与检查点初稿

每条要求都是可独立判定的承诺，已配对一个检查点（合法刺激、观察字段与有效相位、独立比较规则和完成义务），如下表概要；3.3 已在结构化块的 checkpoints 中细化完整内容，本阶段不要求实际采样或运行。

| 要求 | 独立承诺 | 检查点 | 拟激励 | 拟观察 | 拟比较 |
|---|---|---|---|---|---|
| R-LRSC-001 | enable=1 的上升沿恰好调用一次 DPI | C-LRSC-CALL-ON | 满足宏前提，io_valid=1、reset=0 并驱动可区分参数 | 桩按时刻记录调用与参数 | 输入历史推导应调用一次且无其他副作用 |
| R-LRSC-002 | enable=0 的上升沿不调用 DPI | C-LRSC-NO-CALL | io_valid=0 或 reset=1 沿并夹入对照沿 | 桩记录各沿调用次数 | enable=0 无调用、对照沿一次（成对控制） |
| R-LRSC-003 | io_bits_valid 不门控调用 | C-LRSC-VALID-IGNORED | 同参数下 io_bits_valid=0 与 1 两沿 | 桩调用与激励取值 | 两沿均调用一次且参数一致 |
| R-LRSC-004 | 1 位 success 与 8 位 coreid 位型透传 | C-LRSC-PAYLOAD | 遍历 success∈{0,1} 与 coreid 关键位型 | 桩按原始位型记录 | 与激励逐次按身份位型比较，区分 byte/uint8_t |
| R-LRSC-005 | reset 仅组合门控禁止调用 | C-LRSC-RESET-GATE | reset=1 沿与 reset=0 对照沿 | 桩记录与源码核对 | 仅禁止调用、无状态清除义务；约定确认前不计通过 |
| R-LRSC-006 | 非目标宏组合无 DPI 逻辑 | C-LRSC-MACRO-BRANCH | 非目标宏构建下施加同激励 | 构建宏与源分支、桩记录 | 无生成 DPI 逻辑且无调用，与目标构建成对比较 |
| R-LRSC-007 | 目标宏配置与头文件来源待确认 | C-LRSC-MACRO-CONFIG | 构建前收集目标宏配置与头文件来源 | 构建配置与头文件解析记录 | 由负责人/独立依据确认适用前提，确认前保持 open |

### 5.6 检查点方案与观察精度复核

每个检查点在 `checkpoints` 中细化四要素：

- 合法刺激：前提统一为满足 `!SYNTHESIS && DIFFTEST && !CONFIG_DIFFTEST_FPGA` 且 `DifftestMacros.svh` 可解析（R-LRSC-006/007 针对非目标宏配置与配置确认）。所有输入在 `clock` 上升沿前稳定驱动，无握手/背压；涉及 `reset` 的检查点用前后使能沿作对照。
- 观察字段与有效相位：有效相位为 `clock` 上升沿或整个仿真窗口；唯一观察路径是测试侧 `v_difftest_LrScEvent` DPI-C 桩记录的调用次数、仿真时刻、1 位 `io_success` 与 8 位 `io_coreid` 原始位型。DUT 无输出端口，不存在可比较的输出 payload；不把端口缺失当作观察义务不适用。
- 独立比较规则：由输入激励历史与 `enable = io_valid & ~reset` 推导应调用/禁调用沿集合与参数位型，与桩记录逐项比较；对 `coreid ≥ 0x80` 区分 SV `byte` 与 C `uint8_t` 边界，不以符号扩展误判。
- 完成义务：有界窗口内逐沿结清无漏调/多调；用配对对照沿证明桩确实接入（区分“无调用”与观察路径失效）；尚未确认的 Q3/Q4/Q1 语义保持 inferred/open，不计为独立通过。

与真实端口和独立语义的对照：`io_bits_coreid` 只有 8 位，若消费者需要更多身份位则保持未证明；`reset` 仅组合门控、无内部状态清除义务；`io_bits_valid` 是否应门控待确认；宏配置与头文件来源未确认前，R-LRSC-006/007 保持 open，后续场景/范围处置在验证规格中安排。

## 6. 待确认问题与关闭条件

| 编号 | 风险/缺口 | 影响 | next_action |
|---|---|---|---|
| Q1 | 未登记 `ut_native_build_recipe`；编译宏配置（`DIFFTEST` / `CONFIG_DIFFTEST_FPGA` / `SYNTHESIS`）与 `DifftestMacros.svh` 来源未确认；绑定样本含 `--fpga-platform`，若对应 `CONFIG_DIFFTEST_FPGA` 则 DPI 分支被编译掉 | 构建配置直接决定 DUT 是否有可观察行为；头文件缺失时定义 `DIFFTEST` 会编译失败 | 请用户/设计负责人确认本次 UT 的目标宏配置，并提供 `DifftestMacros.svh` 的受控位置；不得自行编造依赖 |
| Q2 | LrScEvent bundle 定义文件未提供，字段宽度/编码/单位仅能从生成端口和 `DPIC.scala` 推断 | 参数语义与合法取值无法独立确认；coreid 若需更多身份位则 8 位端口装不下 | 请提供 LrScEvent 定义与 `v_difftest_LrScEvent` 合同（difftest 源码/文档版本） |
| Q3 | `io_bits_valid` 传入子模块端口但子模块函数体未引用，且 `DPIC.scala` 在 `hasValid` 时从 DPI 参数中过滤 `io_valid` | 该端口是否应门控调用、或仅占位，影响合法输入域与场景 | 请确认 bundle `valid` 字段在本包装层的预期语义 |
| Q4 | `document_mode=derive`、`documents={}`：无启动时提供的独立需求/接口文档；`reset` 的同步/异步与禁止副作用约定亦无独立来源 | 全部行为只能保持 inferred/open，整体交付不能宣称硬件通过 | 如需 confirmed 依据，请提供独立规格文档并重启盘点；在此之前按本文件范围约定继续实现可验证部分 |
| Q5 | DPI-C 实参类型：SV 侧 `byte` 为有符号 8 位，C 原型为 `uint8_t`（`DPIC.scala` 生成），位型应保留 | 高位 coreid（≥128）的有符号解释可能被误判 | 在测试侧桩实现中按位型记录并显式说明类型边界，避免把类型差异当作 DUT 缺陷 |
| Q6 | 仿真调用顺序：`always @(posedge clock)` 与测试平台驱动同一沿竞争 | 采样错误会制造假失败/假通过 | 环境实现阶段明确在上升沿前稳定驱动，调用记录带仿真时刻；用成对控制验证 |
| Q7 | 宏门控分支的 RTL 行在当前构建下不可达（或反之） | 原生覆盖零点与功能覆盖缺口需要依据 | 后续覆盖阶段按 `guide_doc/ut_coverage.md` 逐点给 gap/justified 依据，不通过删 bin 或降低 goal 取得绿色 |
| Q8 | `DPIC.scala` 中 `dpic.enable` 含 `control.enable`，但生成顶层无 `control` 端口，只剩 `io_valid & ~reset` | 本层无法证明父级控制使能行为，不能把它当成已满足的调用前提 | 请提供父级实例与绑定合同，确认 `control.enable` 的生成取值与责任层 |

## 7. 覆盖目标

本阶段只定义覆盖目标口径，具体覆盖组、覆盖点与场景在后续阶段实现：

- 功能覆盖：默认目标 100%。正式覆盖组应覆盖所有已声明的行为类与结果域（含调用/禁止调用、enable 门控、`io_bits_valid` 语义、参数位型透传、reset 语义、宏分支配置），每个 bin 需要合法激励入口、真实采样沿与独立比较；只命中 bin 或退出码 0 不构成正确性证明。任何未达目标项按缺口逐项处置，不为变绿删 bin、降 goal、缩小交叉或扩大排除。
- 原生覆盖：`runtime_options.ut_line_coverage=true`、`ut_native_coverage_thresholds=default`（line 90%、branch 90%、toggle 90%）。行覆盖必须采集；零点按 `guide_doc/ut_coverage.md` 逐项记录 `gap`/`justified`/`optional` 及独立依据。宏门控造成的不可达行只能以合同/配置依据登记，不能直接豁免。
- 观察缺口：DPI 调用记录只能由测试侧桩提供，不能以端口缺失为由把观察义务标为不适用；若原生构建无法截获调用，按未验证记录。
- 覆盖缺口必须反馈需求：缺用例的补用例，缺观察点的记录缺口与承接，配置排除的写明依据与影响。

## 8. 退出约定与验收口径

本次任务同时区分两种结论，不互相替代：

1. 报告交付（本任务当前可承诺的口径）：完成真实构建、运行与比较后，报告实际执行的用例、通过/失败数量、未执行范围、证据位置与局限。由于 `document_mode=derive` 且无独立需求文档，所有行为依据保持 inferred/open，交付状态应如实标注 `INCOMPLETE`（未确认要求/未证明范围保持 INCOMPLETE），这不是硬件通过。
2. 硬件通过（要求硬件通过的口径）：需要经确认的独立要求（当前缺失）、全部 active 场景在真实原生 DUT 上执行并对照独立 oracle 通过、功能覆盖达到目标、原生覆盖零点逐项闭合。只有全部满足才能宣称对应范围通过；未解决 gap 或未确认要求不能仅登记为残余就自动豁免。

阶段收尾约定：每个阶段按当前 Check 诊断修复，记录 `SetCurrentStageJournal`，通过后再推进；本阶段不声称已验证，也不提前实现用例。功能规格分析阶段已在本文件唯一的 `kind: design` 块中补齐 `behavior_groups` 与 `checkpoints`，并保持要求 ID 与依据状态。

## 9. 结构化设计合同

以下为本 DUT 唯一的 `kind: design` 块。行为分组、要求（前提、观察、时序与依据状态）与检查点方案均已补齐；验证场景与矩阵在验证规格阶段补全。

```yaml
kind: design
dut: DummyDPICWrapper_LrScEvent
behavior_groups:
  - id: G-LRSC-CALL-GATE
    behavior: "在 clock 上升沿按组合使能 enable = io_valid & ~reset 判定是否恰好调用一次 v_difftest_LrScEvent；enable=1 时调用一次并传参，enable=0 时不调用且无其他输出或副作用"
    source: "DummyDPICWrapper_LrScEvent/DummyDPICWrapper_LrScEvent.sv#L11-L17; DummyDPICWrapper_LrScEvent/DiffExtLrScEvent.v#L25-L28; 独立接口合同缺失（pending-owner-confirmation）"
    responsibility: "本层 DummyDPICWrapper_LrScEvent 的单拍调用门控；父级产生 io_valid/reset/clock 与 control.enable 不由本 DUT 证明"
    requirements: [R-LRSC-001, R-LRSC-002]
  - id: G-LRSC-RESET-GATE
    behavior: "reset 仅通过 enable = io_valid & ~reset 组合门控禁止该上升沿的 DPI 调用，不接入 dpic；DUT 无内部状态可清除，不假设异步复位或状态保留义务"
    source: "DummyDPICWrapper_LrScEvent/DummyDPICWrapper_LrScEvent.sv#L13; 独立复位合同缺失（pending-owner-confirmation）"
    responsibility: "本层 reset 到 enable 的调用禁止；复位极性/同步异步约定与状态清除义务待需求负责人确认"
    requirements: [R-LRSC-005]
  - id: G-LRSC-PAYLOAD
    behavior: "每次调用把 1 位 io_bits_success 位型和 8 位 io_bits_coreid 位型原样传给 v_difftest_LrScEvent 的 bit/byte 参数，函数返回 void；比较保留原始位型并区分 SV byte 与 C uint8_t 边界"
    source: "DummyDPICWrapper_LrScEvent/DiffExtLrScEvent.v#L19-L22,L25-L27; DummyDPICWrapper_LrScEvent/DPIC.scala#L44; LrScEvent bundle 定义未提供（pending-bundle-contract）"
    responsibility: "本层参数转发位型与身份宽度（8 位 coreid）；消费者 reference 状态副作用由 difftest 运行库承接"
    requirements: [R-LRSC-004]
  - id: G-LRSC-VALID-FIELD
    behavior: "io_bits_valid 连到 dpic.io_valid 但函数体未引用且不在 DPI 参数中；io_valid=1、reset=0、io_bits_valid=0 时仍按使能调用 DPI，不产生额外副作用"
    source: "DummyDPICWrapper_LrScEvent/DiffExtLrScEvent.v#L7-L28; DummyDPICWrapper_LrScEvent/DPIC.scala#L198-L202; valid 字段语义待确认（pending-owner-confirmation）"
    responsibility: "本层包装层端口占位；bundle valid 字段是否应门控调用或仅占位待需求负责人确认，不能自行写成门控条件"
    requirements: [R-LRSC-003]
  - id: G-LRSC-MACRO-CONFIG
    behavior: "编译宏满足 !SYNTHESIS && DIFFTEST && !CONFIG_DIFFTEST_FPGA 时才生成 DPI 导入与调用逻辑；不满足时模块无可观察行为；目标宏配置与 DifftestMacros.svh 来源决定 R-LRSC-001..005 的适用性"
    source: "DummyDPICWrapper_LrScEvent/DiffExtLrScEvent.v#L2-L6,L15-L31; 构建宏配置与头文件来源未确认（pending-owner-and-build-config）"
    responsibility: "本层宏门控分支；目标宏配置、受控头文件位置与 ut_native_build_recipe 由工程构建/操作者确认"
    requirements: [R-LRSC-006, R-LRSC-007]
requirements:
  - id: R-LRSC-001
    statement: "在 clock 上升沿采样到 enable = io_valid & ~reset 为 1 时，实例 dpic 恰好调用一次 DPI-C 函数 v_difftest_LrScEvent(io_success = io_bits_success, io_coreid = io_bits_coreid)，函数返回 void，且不产生其他输出或副作用"
    precondition: "编译宏满足 !SYNTHESIS && DIFFTEST && !CONFIG_DIFFTEST_FPGA，且 DifftestMacros.svh 可解析"
    observation: "DUT 无输出端口；测试侧提供的 v_difftest_LrScEvent DPI-C 桩记录每次调用的次数、到达时刻与参数位型"
    timing: "每个 clock 上升沿按该沿采样到的 enable 判定；调用发生在该上升沿"
    source: "DummyDPICWrapper_LrScEvent/DiffExtLrScEvent.v#L25-L28"
    basis: inferred
    next_action: "请提供 LrScEvent 的接口/Difftest 独立合同，确认 DPI 调用语义与有效条件后升级为 confirmed"
  - id: R-LRSC-002
    statement: "在 clock 上升沿采样到 enable = io_valid & ~reset 为 0（io_valid=0 或 reset=1）时不得调用 v_difftest_LrScEvent，也不得产生其他副作用"
    precondition: "编译宏满足 !SYNTHESIS && DIFFTEST && !CONFIG_DIFFTEST_FPGA"
    observation: "测试侧 DPI-C 桩记录调用次数与仿真时刻，核对该沿无调用"
    timing: "每个 clock 上升沿独立判定，无背压或重试"
    source: "DummyDPICWrapper_LrScEvent/DummyDPICWrapper_LrScEvent.sv#L11-L17"
    basis: inferred
    next_action: "请提供独立合同确认调用/禁止调用条件"
  - id: R-LRSC-003
    statement: "io_bits_valid 连到 dpic.io_valid 但子模块函数体未引用且不在 DPI 参数中；io_valid=1、reset=0 且 io_bits_valid=0 时仍按 R-LRSC-001 调用 v_difftest_LrScEvent，不产生额外副作用"
    precondition: "编译宏满足 !SYNTHESIS && DIFFTEST && !CONFIG_DIFFTEST_FPGA"
    observation: "测试侧 DPI-C 桩记录调用与激励中 io_bits_valid 的取值；源码核对 DiffExtLrScEvent.v 中 io_valid 无读者"
    timing: "每个 clock 上升沿"
    source: "DummyDPICWrapper_LrScEvent/DiffExtLrScEvent.v#L7-L28"
    basis: inferred
    next_action: "请确认 LrScEvent bundle 中 valid 字段（hasValid）的语义及其在本包装层的预期处理"
  - id: R-LRSC-004
    statement: "io_bits_coreid 以 8 位位型原样传入 DPI-C byte 参数，io_bits_success 以 1 位位型原样传入 bit 参数；DPI 函数返回 void，无返回值；比较须按位型保留并区分 SV byte 与 C uint8_t 的类型边界"
    precondition: "编译宏满足 !SYNTHESIS && DIFFTEST && !CONFIG_DIFFTEST_FPGA"
    observation: "测试侧 DPI-C 桩按原始位型记录收到的 io_success 与 io_coreid；消费者需要的身份位若超出 8 位端口则保持未证明"
    timing: "每次调用同一上升沿"
    source: "DummyDPICWrapper_LrScEvent/DiffExtLrScEvent.v#L19-L22"
    basis: inferred
    next_action: "请提供 LrScEvent 字段宽度、编码、单位与身份定义（bundle 定义文件未提供）"
  - id: R-LRSC-005
    statement: "reset 仅经 enable = io_valid & ~reset 组合门控生效，不接入 dpic；DUT 无内部状态与独立复位清理，reset=1 的上升沿不调用 DPI，不虚构异步复位或状态保留义务"
    precondition: "编译宏满足 !SYNTHESIS && DIFFTEST && !CONFIG_DIFFTEST_FPGA"
    observation: "测试侧 DPI-C 桩记录对照 reset/io_valid 激励；源码核对 reset 只出现在 enable 表达式"
    timing: "reset 在 clock 上升沿经 enable 组合生效"
    source: "DummyDPICWrapper_LrScEvent/DummyDPICWrapper_LrScEvent.sv#L11-L17"
    basis: inferred
    next_action: "请确认 reset 的同步/异步约定及复位期间禁止副作用的要求"
  - id: R-LRSC-006
    statement: "当编译宏不同时满足 !SYNTHESIS && DIFFTEST && !CONFIG_DIFFTEST_FPGA（定义 SYNTHESIS、未定义 DIFFTEST 或定义 CONFIG_DIFFTEST_FPGA）时，DiffExtLrScEvent 不包含 DPI 导入与调用逻辑，模块无可观察行为；若定义 DIFFTEST 则必须能解析 DifftestMacros.svh"
    precondition: "采用对应宏配置构建"
    observation: "源文件宏分支与构建宏配置；该配置下不产生 DPI 调用"
    timing: "整个仿真期间"
    source: "DummyDPICWrapper_LrScEvent/DiffExtLrScEvent.v#L2-L31"
    basis: inferred
    next_action: "请确认本次 UT 的目标宏配置；绑定样本含 --fpga-platform，若对应 CONFIG_DIFFTEST_FPGA 则需负责人确认可验证配置"
  - id: R-LRSC-007
    statement: "本次 UT 的目标宏配置（DIFFTEST/CONFIG_DIFFTEST_FPGA/SYNTHESIS）与 DifftestMacros.svh 受控来源尚未确定，决定 R-LRSC-001..005 是否适用于目标构建"
    precondition: "开始原生构建前"
    observation: "构建配置、宏定义与头文件解析记录"
    timing: "构建配置阶段"
    source: "pending-owner-and-build-config"
    basis: open
    next_action: "请用户/设计负责人确认目标宏配置并提供 DifftestMacros.svh 受控位置、登记 ut_native_build_recipe；不得自行编造头文件或宏定义"
checkpoints:
  - id: C-LRSC-CALL-ON
    requirement: R-LRSC-001
    stimulus: "合法性前提：目标构建满足 !SYNTHESIS && DIFFTEST && !CONFIG_DIFFTEST_FPGA 且 DifftestMacros.svh 可解析。在 clock 上升沿前留足建立时间稳定驱动 io_valid=1、reset=0、io_bits_valid 任意、io_bits_success/io_bits_coreid 为可区分值；下一上升沿撤回 io_valid=0 作对照。每个沿独立驱动，不依赖握手或背压。"
    observation: "有效相位：仅在 clock 上升沿采样；输入在沿前稳定、沿后观察。观察字段：测试侧 DPI-C 桩记录的调用次数、每次调用的仿真时刻、1 位 io_success 与 8 位 io_coreid 原始位型；DUT 无输出端口，其他副作用不在端口可见，需由桩不产生反向激励保证。"
    comparison: "独立规则：由输入激励历史（每个上升沿的 io_valid/reset/参数）独立推导应调用的沿集合，与该沿桩记录逐项比较恰好一次调用、时刻一致；相邻非使能沿无额外调用；DPI 返回 void 不产生返回值比较。完成义务：覆盖有界窗口内全部上升沿、逐沿核对无漏调与多调；桩未接入时不能得出“无调用”结论，须以对照沿实际记录到调用证明观察路径生效。"
  - id: C-LRSC-NO-CALL
    requirement: R-LRSC-002
    stimulus: "合法性前提同 R-LRSC-001。分别驱动 (io_valid=0, reset=0) 与 (io_valid=1, reset=1) 使 enable=0 的上升沿，并在其前后夹入 (io_valid=1, reset=0) 的使能对照沿；所有输入沿前稳定。"
    observation: "有效相位：clock 上升沿。观察字段：桩在对照沿与禁止沿记录的调用次数、调用时刻；记录每个沿的输入激励以独立求解预期。"
    comparison: "独立规则：由 enable=io_valid & ~reset 与输入历史推导使能沿集合；enable=0 的所有沿预期 0 次调用，对照沿预期恰好 1 次。完成义务：成对控制必须同时满足“对照沿有调用”和“禁止沿无调用”，以区分真实无调用与观察路径失效；窗口内无意外调用。"
  - id: C-LRSC-VALID-IGNORED
    requirement: R-LRSC-003
    stimulus: "合法性前提同 R-LRSC-001。在 io_valid=1、reset=0 且参数固定可区分的条件下，分别驱动 io_bits_valid=0 与 io_bits_valid=1 的上升沿各一次，两沿输入沿前稳定。"
    observation: "有效相位：clock 上升沿。观察字段：两个沿的桩调用次数、调用时刻与收到的 io_success/io_coreid 原始位型；同时记录激励中 io_bits_valid 的实际取值。"
    comparison: "独立规则：依据 DiffExtLrScEvent.v 中 io_valid 无读者且不在 DPI 参数中的源码事实与本要求，预期两种 io_bits_valid 取值均在使能沿恰好调用一次且参数位型一致（不在当前阶段当作 confirmed）。完成义务：两沿均实际记录到调用且参数一致；该语义待负责人确认（Q3），确认前检查结论保持 inferred/marked 未独立确认。"
  - id: C-LRSC-PAYLOAD
    requirement: R-LRSC-004
    stimulus: "合法性前提同 R-LRSC-001。在每个使能上升沿（io_valid=1、reset=0）驱动可区分的输入组合：io_bits_success 取 0 与 1，io_bits_coreid 取覆盖关键位型的 0x00、0x01、0x7F、0x80、0xFF（含高位边界）；输入沿前稳定，每个组合独立可识别。"
    observation: "有效相位：每次调用同一 clock 上升沿。观察字段：桩记录收到的 1 位 io_success 位型与 8 位 io_coreid 原始位型（C 侧按 uint8_t 记录，避免符号扩展）；同时记录当沿输入激励用于独立预期。"
    comparison: "独立规则：由输入激励历史逐次比较桩收到的 io_success 与 io_coreid 原始位型是否与当沿驱动值一致（按身份与位型比较，不只比总数）。边界处置：对 coreid≥0x80 显式区分 SV byte 有符号表示与 C uint8_t 的类型边界，不把符号解释差异当作 DUT 缺陷，也不以符号扩展后的值替代原始位型。完成义务：所有组合逐次结清、调用次数与比较次数一致；DPI 返回 void，无返回值可比较。消费者需要的身份位若超过 8 位保持未证明。"
  - id: C-LRSC-RESET-GATE
    requirement: R-LRSC-005
    stimulus: "合法性前提同 R-LRSC-001。在 io_valid=1 条件下驱动 reset=1 的上升沿；在其前、后各安排 reset=0 的调用沿作对照，证明 reset 从 0→1 与 1→0 两方向都只影响该沿使能。"
    observation: "有效相位：clock 上升沿。观察字段：reset=1 沿的桩调用次数（预期 0）与对照沿调用次数（预期 1）；源码核对 reset 只出现在 enable = io_valid & ~reset 且未接入 dpic，DUT 无内部状态寄存器。"
    comparison: "独立规则：由输入历史与 enable 表达式推导 reset=1 沿无调用、reset=0 沿有调用；不虚构异步复位或状态清除义务。完成义务：对照沿有调用且 reset=1 沿无调用；reset 同步/异步与复位合同待负责人确认（Q4），确认前该项保持 inferred，不计为独立通过。"
  - id: C-LRSC-MACRO-BRANCH
    requirement: R-LRSC-006
    stimulus: "合法性前提：采用非目标宏组合构建（分别覆盖定义 SYNTHESIS、未定义 DIFFTEST、定义 CONFIG_DIFFTEST_FPGA 三种情形；定义 DIFFTEST 时须能解析 DifftestMacros.svh）。构建后施加与 C-LRSC-CALL-ON 相同的合法调用激励。"
    observation: "有效相位：整个仿真期间的 clock 上升沿。观察字段：实际构建宏定义与 DiffExtLrScEvent 源分支核对记录、桩调用次数记录。"
    comparison: "独立规则：由源宏分支与构建宏配置推导该配置下不存在 DPI 导入/调用逻辑，桩在整个仿真窗口内应 0 次调用；与目标宏构建（C-LRSC-CALL-ON 有调用）成对比较。完成义务：不以源码现状替代构建证据；若目标宏配置不可得或头文件缺失则记录为 gap，不虚构通过。"
  - id: C-LRSC-MACRO-CONFIG
    requirement: R-LRSC-007
    stimulus: "合法性前提：开始原生构建前。收集本次 UT 的目标宏配置（DIFFTEST/CONFIG_DIFFTEST_FPGA/SYNTHESIS）与 DifftestMacros.svh 的受控来源位置，登记 ut_native_build_recipe。"
    observation: "有效相位：构建配置阶段。观察字段：运行时实际传入的宏定义、头文件解析路径与构建配方记录。"
    comparison: "独立规则：由用户/设计负责人提供的独立配置要求逐项对照本次构建宏与头文件来源，确认 R-LRSC-001..005 的适用前提是否成立。完成义务：在取得外部确认前保持 open；不得自行编造头文件或宏定义，也不把本项未确认当作已满足。"
```

## 10. 功能规格复核记录

复核范围（3.4.2）：对照真实 RTL（`DummyDPICWrapper_LrScEvent.sv`、`DiffExtLrScEvent.v`）、生成器源码（`DPIC.scala`）和设计草稿，核对 `behavior_groups`、`requirements`、`checkpoints` 与正文是否表达同一件事。

- 行为归属：R-LRSC-001..007 全部归入 5 个 behavior_groups（CALL-GATE、RESET-GATE、PAYLOAD、VALID-FIELD、MACRO-CONFIG），无未归类要求；未分类/出域来源 O-LRSC-CTRLEN、O-LRSC-CONSUMER、O-LRSC-MACRO 单列为留项，不以“其他”掩盖。
- 检查点与要求一一对应：每项要求至少一个 checkpoint（C-LRSC-CALL-ON/NO-CALL/VALID-IGNORED/PAYLOAD/RESET-GATE/MACRO-BRANCH/MACRO-CONFIG），均写明合法刺激、观察字段与有效相位、独立比较及完成义务。
- 来源引用含义核对：实测行号与原文一致——`DummyDPICWrapper_LrScEvent.sv#L11-L17` 为唯一 `dpic` 例化及连接；`DiffExtLrScEvent.v#L19-L22` 为 DPI 原型（`bit io_success`、`byte io_coreid`），`#L25-L28` 为 `always @(posedge clock) if (enable)` 调用，`#L2-L6,L15-L31` 为宏分支；`DPIC.scala#L44` 为 `uint8_t`/`byte` 映射，`#L198-L202` 为 hasValid 时过滤 `io_valid`，`#L117-L124` 为消费者 `dpicFunc`，`#L370-L379` 为 DummyDPICWrapper 生成（含 `control.enable`，顶层未导出该端口）。
- 正文与 YAML 一致性：正文第 5.1/5.4/5.5/5.6 节要求 ID、行为族 ID、检查点 ID 与 YAML 块逐项一致；已修正正文过时的“待补全”表述并新增本节复核记录。
- 未确认项（保持 inferred/open，不冒充 confirmed）：Q1 目标宏配置与 DifftestMacros.svh 来源、Q2 LrScEvent bundle 字段定义、Q3 `io_bits_valid` 语义、Q4 独立需求文档与复位约定、Q5 byte/uint8_t 边界、Q6 采样竞争、Q8 父级 `control.enable`；因无输入文档，逐行来源映射不生成。

本阶段不提前编写验证场景/用例，不声称已运行或已验证。
