
# int_buffer 设计规格

## 阶段 1 范围与版本

本轮对象为 `dut:plic/int_buffer`，稳定模块 ID 为 `M-16ca140ffe10`，工作流 DUT 键和 testbench 均为 `int_buffer`，实际 RTL top 为 `IntBuffer`。当前基线为 `public-292ba8ef6 / DefaultConfig`，XiangShan commit 为 `292ba8ef6aa8095595a480d08030cbfbd1947259`。本次选择为 full configured scope。阶段 1 确立叶级切点、输入盘点与退出约定。阶段 2 建立功能要求候选及其证据边界。阶段 3 在同一合同内细化行为归属、功能点和检查点。

- `UTProject(inspect)` 与落盘盘点一致，`document_mode=derive`，独立规格 `documents={}`、`document_paths=[]`。RTL 闭包仅有 `inputs/rtl/IntBuffer.sv`，82 个物理行，文件头为 CIRCT firtool 1.149.0。文件实读、盘点和固定来源清单的 SHA-256 均为 `63ce888d484db0d8ce154d084c376fcfa1b592178e7ff62da3d6aea21009a850`。来源清单登记提取闭包回执 SHA-256 `43b79b22e577ea535dd11a6e2fe6f019a9ba758802d8c0f18d83f72267308fe2`，回执原件的缓存引用见基线上下文。 实际盘点 (归档路径：`../../../results/input_inventory.json`) · RTL (归档路径：`../../../../inputs/rtl/IntBuffer.sv`) · 固定来源 (归档路径：`../../../../INPUT-PROVENANCE.json`) · 基线上下文 (归档路径：`../../../../inputs/context/baseline.json`) · 派工 (归档路径：`../../../../inputs/context/assignment.md`)
- `UTProject(scaffold)` 初始化了 `ut_project` 内尚缺的 schema2 入口，保留现有盘点文件和启动快照。实际 bench 为工程根 `.`，登记测试根 `ut_project/tests`、环境 `ut_project/env/__init__.py`、fixture 入口 `ut_project/conftest.py`，环境和 fixture 实现留给后续。本规格与 `ut_project/docs/spec/verification/int_buffer.md` 分别承担设计和验证合同。工作区根登记的 `testbenches/int_buffer/*`、占位 smoke/fixture 及 `IntBufferDut` 导出名属于仓库骨架的入口与命名记录。原生包及其实际导出留待构建与 wrapper 检查。 [实际工程入口](../../../workspace.json) · [pytest 配置](../../../pytest.ini) · 仓库入口 (归档路径：`../../../../workspace.json`) · 仓库导出登记 (归档路径：`../../../../ucv.json`) · 仓库 fixture (归档路径：`../../../../conftest.py`) · 仓库 testbench 上下文 (归档路径：`../../../../inputs/context/current_testbench_README.md`)
- 已登记原生构建配方使用该单文件和 top `IntBuffer`，无附加 filelist、include 或宏，`timing=false`、`jobs=2`、`build_timeout=1800` 秒。运行配置为 seed 1、1 worker、1800 秒，启用参考模型、原生覆盖及覆盖批次预检，禁用 mock components。有效原生构建身份、实际运行种子和覆盖由后续回执核验。 运行配置 (归档路径：`../../../../ucagent-ut.yaml`)
- 工作区根 `workspace.json` 与上下文记录的 `XSTop.intBuffer`、`XSTile.intBuffer_2`、`L2Top.inner_intBuffer`，以及 Scala 声明 `utility/src/main/scala/utility/IntBuffer.scala:13`，归于 2026-11-16 的 `public-e716c7658` 绑定样本。该样本记录 `DefaultConfig / 单核 / CHI E.b / OpenLLC` 和 `--fpga-platform --reset-gen`，当前闭包无法复核这些实例、参数变体或生成参数在 `public-292ba8ef6` 上的适用性。保留模块稳定 ID。上下文设计与验证规格、仓库骨架、旧 Excel 记录和退役 `task-000057` 提供历史和规划背景。已盘点输入中没有独立支持的行为要求 ID 或功能条款。 历史实例登记 (归档路径：`../../../../workspace.json`) · 历史设计规格 (归档路径：`../../../../inputs/context/current_design_spec.md`) · 历史验证规格 (归档路径：`../../../../inputs/context/current_verification_spec.md`) · 来源说明 (归档路径：`../../../../INPUT-PROVENANCE.md`)

## 固定配置与观察面

生成 top `IntBuffer` 无可覆盖的 Verilog 参数。端口均为单比特，数据单位为一个电平。同一局部时钟的不同采样沿可用测试侧沿序号区分。端口没有地址、事务 ID、valid、ready、enable、响应确认、flush/redirect 或异常信号。以下端口方向和位宽是当前闭包的静态事实。 RTL 端口声明，第 46–51 行 (归档路径：`../../../../inputs/rtl/IntBuffer.sv#L46-L51`)

| 端口 | 方向及位宽 | 当前 RTL 的读写点及叶级观察 |
|---|---|---|
| `clock` | 输入，1 位 | 第 54 行的上升沿触发状态更新。叶级可驱动并记录两种边沿及静止区间。 |
| `reset` | 输入，1 位 | 第 54–56 行的上升沿触发及高电平分支给出异步清零候选。第 60–79 行另有条件初始化。 |
| `auto_in_0` | 输入，1 位 | 第 58 行读取该位。叶级可驱动二值并记录采样前的电平，接口无接受回执。 |
| `auto_out_0` | 输出，1 位 | 第 80 行直接读出第 53 行声明的单比特 `REG_0`。本层可比较输出电平和相位，父级消费者的采样与语义宽度待查。 |

## 实验前提与候选行为

以下前提限定可重复的叶级数字实验。先施加显式复位并等待结算，或在该复位之后用已结算的采样建立可区分前态。在需要采样的上升沿前把输入和复位驱动到规定的二值并保持到该事件结算。沿前快照取自事件前已稳定区间，结算后快照取自非阻塞赋值与输出连线传播完成之后、下一次驱动或事件之前。无边沿实验分别在驱动前与驱动结算后取快照。这里的相位是观察约定，生产稳定窗口与物理延迟由独立时序合同确定。 RTL 状态与触发，第 53–59 行 (归档路径：`../../../../inputs/rtl/IntBuffer.sv#L53-L59`) · 输出连线，第 80 行 (归档路径：`../../../../inputs/rtl/IntBuffer.sv#L80`)

| 稳定 ID | 可区分的实验前提 | 沿前与结算后候选观察 |
|---|---|---|
| `IB-SAMPLE` | `reset=0`，前态已知。新数据在上升沿前稳定，分别选取 0→1 和 1→0，含相邻上升沿换值。 | 上升沿前仍为前值，该沿结算后为其输入样本。可区分组合直通、错沿和延后一拍。 RTL 第 54–59 行 (归档路径：`../../../../inputs/rtl/IntBuffer.sv#L54-L59`) |
| `IB-HOLD` | `reset=0`，已有已知样本。两个上升沿之间改变输入，包含静止时钟区间与下降沿。 | 比较输入变化或下降沿前后的输出，均保留上一个上升沿的样本，直到下一次有效更新。 RTL 第 54–59 行 (归档路径：`../../../../inputs/rtl/IntBuffer.sv#L54-L59`) |
| `IB-RESET-ASSERT` | 用采样建立输出为 1 的前态，保持数据为 1。时钟固定在一个电平，单独将 `reset` 从 0 拉到 1。 | 断言前输出为 1，断言结算后、尚无任何时钟边沿时输出为 0。用这个区间区分异步清零与等待时钟的清零。 RTL 第 54–56 行 (归档路径：`../../../../inputs/rtl/IntBuffer.sv#L54-L56`) |
| `IB-RESET-PRIORITY` | `reset=1` 已在此前独立断言并结算，保持跨过一个或多个上升沿。至少在一个上升沿前使输入 1 稳定。 | 各上升沿前后输出均为 0，复位保持区间内的输入变化也维持零。高输入和零输出可区分复位优先与错误采入。 RTL 第 54–59 行 (归档路径：`../../../../inputs/rtl/IntBuffer.sv#L54-L59`) |
| `IB-RESET-RELEASE` | 已观察到显式复位清零。在没有时钟边沿的区间稳定驱动数据 1，再单独将 `reset` 从 1 拉到 0。 | 释放前和释放结算后均为 0，保持到下一次状态更新事件。该观察可区分释放即采样。 RTL 第 54–59 行 (归档路径：`../../../../inputs/rtl/IntBuffer.sv#L54-L59`) |
| `IB-RESET-FIRST-SAMPLE` | 复位释放已单独结算，此后持续为低。在第一个上升沿前稳定输入 1 以区分复位值，可用释放时输入 0 与该沿输入 1 区分两次观察，另可用输入 0 作对照。 | 首沿前仍为 0，首沿结算后即为该沿的输入。首沿取 1 可区分额外等待一拍或继续强制清零。 RTL 第 54–59 行 (归档路径：`../../../../inputs/rtl/IntBuffer.sv#L54-L59`) |

这六条均为 `inferred`。状态转移依据来自生成 RTL 的运行时更新块和输出连线。后续可从有序输入与复位历史计算候选预期，实际比较读叶级端口。独立验收依据仍需对应基线的合同。输入 0/1 的端口可驱动性只界定数字实验范围。对于尚无 producer 证据的历史，生产可达性保持 OPEN，端口压力结果单列。 固定 RTL (归档路径：`../../../../inputs/rtl/IntBuffer.sv`) · 来源规则 (归档路径：`../../../../INPUT-PROVENANCE.md`)

## 行为族与责任归属

| 行为族 | 本层观察与责任 | 上下游合同缺口 |
|---|---|---|
| `IB-G-SAMPLE` 运行采样 | 复位为低时，在上升沿结算后交付该沿的一位输入样本。 | Producer 的编码、驱动历史与稳定窗口待确认。 |
| `IB-G-HOLD` 沿间保持 | 无活动事件时保留旧样本，涵盖静止时钟区间和下降沿。 | Producer 的生产可达扰动窗口与独立保持义务待确认。 |
| `IB-G-RESET-ASSERT` 断言清零 | 时钟固定时，复位独立上升使已知高输出清零。 | 复位源、极性映射、脉宽和同刻事件规则待确认。 |
| `IB-G-RESET-PRIORITY` 持续复位优先 | 复位已稳定为高时，活动时钟沿仍维持零。 | 父级保持纪律和生产活动沿关系待确认。 |
| `IB-G-RESET-RELEASE` 释放保持 | 在无时钟沿的释放事件前后交付已清零电平。 | 父级释放纪律及释放与时钟关系待确认。 |
| `IB-G-RESET-FIRST-SAMPLE` 首沿采样 | 释放结算后的首个上升沿结算即可交付该沿的一位输入。 | 复位恢复、producer 首样本有效域以及消费者采样许可待确认。 |
| `IB-G-STARTUP` 启动至首次消费 | 叶级可观察启动、显式复位和首沿前后的电平。条件初始化只有仿真配置语义。 | 同基线启动序列、首次有效点及消费者首次可读时刻待确认。 |
| `IB-G-HANDOFF` 父级实例交接 | 叶级交接面为 `auto_out_0` 的单比特电平，局部采样相位可测。 | 父级承接实际接线、协议、消费者读点、字段和时钟域。 |

由端口与状态反查，`auto_in_0`、`clock` 对应运行采样与沿间保持，`reset` 对应四个复位运行行为，`auto_out_0` 的可见性贯穿候选，消费语义归启动和父级交接。没有握手端口，叶级按事件与电平分配义务。由来源反查，运行时更新和输出连线支持六条候选，初始化路径对应启动缺口，草稿和旧绑定仅定位独立资料、producer、复位源及消费者的缺口。四条 OPEN 分别承接这些尚无现行条款的来源，精确同刻事件随复位时序核实。当前输入无法建立完整的生产行为全集。 当前叶级 RTL (归档路径：`../../../../inputs/rtl/IntBuffer.sv`) · 历史设计草稿 (归档路径：`../../../../inputs/context/current_design_spec.md`) · 历史实例登记 (归档路径：`../../../../workspace.json`)

## 生产合法域与集成证据缺口

| 稳定 ID | 触发条件、当前切点与观察限制 | 承接方和关闭动作 |
|---|---|---|
| `IB-OPEN-INPUT-DOMAIN` | 正常运行且复位释放后，叶级能观察 `auto_in_0` 及上升沿前后的 `auto_out_0`。目前只有 RTL 对数据位的读取点，缺本基线 producer 的实际驱动点、信号含义、编码、允许的电平历史及采样稳定窗口。采样与保持的生产语义和关键预期仍待确认。 | 由接口/设计负责人交付同 commit 和同生成配置的 producer 接线及独立接口时序条款。核对每个候选前提及采样/保持义务，确认哪些实验输入历史生产可达。 上下文设计规格，第 5–19 行 (归档路径：`../../../../inputs/context/current_design_spec.md#L5-L19`) |
| `IB-OPEN-RESET-TIMING` | 在实际断言、保持或释放期间，叶级能取得 `clock`、`reset`、输入和输出的数字事件前后值。生产系统的复位来源、极性映射、时钟关系、最小脉宽、释放纪律及断言或释放恰逢活动时钟沿的合法性仍待确认。 | 由复位/父级负责人提供同基线复位拓扑、时序约束与独立复位合同，明确断言、持续优先、释放与首样本义务，以及同刻事件属于允许、受约束或排除的哪种情形。按合同确定应在叶级还是父级验证。 RTL 第 54–59 行 (归档路径：`../../../../inputs/rtl/IntBuffer.sv#L54-L59`) · 上下文设计规格，第 9–19 行 (归档路径：`../../../../inputs/context/current_design_spec.md#L9-L19`) |
| `IB-OPEN-STARTUP` | 启动至首个可证明事件前，当前只见条件初始化代码和可读输出。无显式复位时的初值、首个有效样本或消费时刻及其先后关系仍待确认。 | 由复位和消费者负责人提供同基线启动序列、输出有效点和消费许可条款，结合父级启动或复位证据核对首次消费。 RTL 初始化与输出，第 60–80 行 (归档路径：`../../../../inputs/rtl/IntBuffer.sv#L60-L80`) |
| `IB-OPEN-INTEGRATION` | 在真实父实例中，叶级沿前和结算后的单比特输出可作为交接起点。缺当前基线的实例层次、各实例的端口映射、消费者读点和采样域。单比特输出只给叶级电平，消费者所需宽度、路由、跨域交接和控制器协议仍需父级证据。 | 由集成负责人提供同 commit、同生成配置的父级 RTL 或可追溯源码与接收端合同，逐实例核对数据/时钟/复位连接、消费者作用与采样点、是否跨域及所需字段。若需要叶级未导出的观察，按实际边界补充父级观察和验收义务。 历史实例登记，第 17–43 行 (归档路径：`../../../../workspace.json#L17-L43`) · 上下文验证规格，第 17–21 行 (归档路径：`../../../../inputs/context/current_verification_spec.md#L17-L21`) |

无活动时钟沿的断言实验与复位已为高时的活动沿实验分别约束异步清零和持续优先。对于 `reset` 断言或释放与 `posedge clock` 精确同刻的事件，RTL 分支按执行时读到的复位值选择。这样的仿真观察受驱动顺序和调度相位影响，生产事件顺序与合法性归 `IB-OPEN-RESET-TIMING`。候选检查使用可区分的稳定前提，保留 CDC、亚稳态、模拟脉宽和 X/Z 在本数字观察面的证据缺口。 RTL 第 54–59 行 (归档路径：`../../../../inputs/rtl/IntBuffer.sv#L54-L59`)

`ENABLE_INITIAL_REG_`、`RANDOMIZE_REG_INIT` 及 FIRRTL 初始化钩子所控制的仿真路径，与第 54–59 行的运行时更新面各有触发条件。启动时由宏、种子或模拟器相位产生的输出值只应按对应仿真配置解释。生产启动保证归 `IB-OPEN-STARTUP`。当前输入的历史实例登记可指引查找父级，`public-292ba8ef6 / DefaultConfig` 上的实际连接仍由集成负责人提供。独立依据应作为版本化本地启动输入，由操作者重启工作流后复核相应条目。 RTL 宏，第 3–45 行 (归档路径：`../../../../inputs/rtl/IntBuffer.sv#L3-L45`) · 初始化，第 60–79 行 (归档路径：`../../../../inputs/rtl/IntBuffer.sv#L60-L79`) · 历史设计规格，第 20–30 行 (归档路径：`../../../../inputs/context/current_design_spec.md#L20-L30`) · 派工约束，第 26–33 行 (归档路径：`../../../../inputs/context/assignment.md#L26-L33`)

## 检查点的观察与完成

每个稳定快照计划同相位记录四个实际叶级端口 `clock`、`reset`、`auto_in_0`、`auto_out_0`，另存测试侧事件序号以区分下降沿、上升沿、复位边沿与数据变化。事件前从已稳定的区间取样，事件后等待驱动求值、非阻塞更新以及输出连线传播完成，再于下一次驱动前取样。通过记录实际引脚和事件历史核对到达条件。原生导出名称与执行相位由后续 wrapper 和采样复核。 端口、状态与连线 (归档路径：`../../../../inputs/rtl/IntBuffer.sv#L46-L80`)

六个叶级检查点用已记录的激励历史得到候选期望，前态源自显式复位或此前已驱入的采样值，并同实际输出另行比较。独立记录的输入与复位历史提供可重复比较，行为规则的语义仍为 `inferred`。比较以各检查点列出的有限事件和稳定快照为界。遗漏事件、丢失相位或缺少应比快照均留为未完成。稳定快照只约束指定相位的电平，可见性范围随同刻数字事件、物理时序和父级读点的独立证据扩展。

当前闭包内的状态与输出同宽，`REG_0` 的一位直接连到 `auto_out_0`，运行路径可从 `auto_in_0`、`clock` 与 `reset` 追到该输出。生产语义宽度、producer 写点、消费者所需字段及读相位缺现行父级证据，分别由 `IB-C-INPUT-DOMAIN`、`IB-C-RESET-TIMING`、`IB-C-STARTUP` 与 `IB-C-INTEGRATION` 承接。后续场景应分别安排这六条候选比较与四项 OPEN 处置；此处记录设计义务。 输入与活动更新 (归档路径：`../../../../inputs/rtl/IntBuffer.sv#L46-L59`) · 输出连线 (归档路径：`../../../../inputs/rtl/IntBuffer.sv#L80`) · 历史集成草稿 (归档路径：`../../../../inputs/context/current_verification_spec.md#L17-L21`)

## 来源与规格复核

输入盘点和 `UTProject(inspect)` 均为 `document_mode=derive`、`documents={}`、`document_paths=[]`。完成 3.3 后，工作流直接进入 3.4.2。3.4.1 的原始规格逐行映射不适用。固定 RTL 行号用于定位实现依据。输入上下文的设计草稿在职责和接口处留有 TODO，验证草稿的要求矩阵为空，历史实例登记对应旧基线。独立功能条款补齐后，用新盘点确认其版本和适用性，再逐条核对功能语义与检查义务。 输入盘点 (归档路径：`../../../results/input_inventory.json`) · 输入来源规则 (归档路径：`../../../../INPUT-PROVENANCE.md`) · 逐行审阅规则 (归档路径：`../../../../guide_doc/ut_stages.md#L89-L95`)

| 回查的来源与含义 | 行为族 → 要求 → 检查点 |
|---|---|
| RTL 46–59、80 行。复位为低时，数据经上升沿进入一位状态并传到输出。 | `IB-G-SAMPLE` → `IB-SAMPLE` → `IB-C-SAMPLE`。对两个方向的采样分别核对数据变化后、活动沿前和沿结算后。 |
| RTL 53–59、80 行。静止时钟内的数据变化和时钟下降均不触发运行时状态更新。 | `IB-G-HOLD` → `IB-HOLD` → `IB-C-HOLD`。分别核对静止窗口和下降沿，两种历史均以相反输入区分误改写。 |
| RTL 54–56、80 行。复位上升能单独触发零值更新。 | `IB-G-RESET-ASSERT` → `IB-RESET-ASSERT` → `IB-C-RESET-ASSERT`。从已知高态开始，在任何时钟沿之前检查清零。 |
| RTL 54–59、80 行。复位先稳定为高时，上升沿仍选择清零。 | `IB-G-RESET-PRIORITY` → `IB-RESET-PRIORITY` → `IB-C-RESET-PRIORITY`。复位已经结算，检查高输入与低输入的活动沿及复位期数据变化。 |
| RTL 54–59、80 行。复位下降沿未触发运行时更新。 | `IB-G-RESET-RELEASE` → `IB-RESET-RELEASE` → `IB-C-RESET-RELEASE`。高输入、零前态和固定时钟共同区分释放即采样。 |
| RTL 54–59、80 行。释放独立结算之后下一个上升沿走数据路径。 | `IB-G-RESET-FIRST-SAMPLE` → `IB-RESET-FIRST-SAMPLE` → `IB-C-RESET-FIRST-SAMPLE`。分开观察释放和首沿，首沿输入 1 区分额外等待，输入 0 为对照。 |
| 历史设计草稿 5–19 行。接口语义和合法输入域未定义。 | `IB-G-SAMPLE`、`IB-G-HOLD`、`IB-G-RESET-FIRST-SAMPLE` → `IB-OPEN-INPUT-DOMAIN` → `IB-C-INPUT-DOMAIN`。需 producer 与接口负责人提交现行接线和独立合同。 |
| 历史设计草稿 9–19 行和 RTL 54–59 行。实现提供数字触发路径，生产复位时序和同刻事件合同仍缺。 | 断言、持续优先、释放、首样本四族 → `IB-OPEN-RESET-TIMING` → `IB-C-RESET-TIMING`。需复位与父级负责人提交生产拓扑与约束。 |
| RTL 3–45、60–80 行。条件初始化与运行时路径的触发不同，生产启动和首次消费未定义。 | `IB-G-STARTUP` → `IB-OPEN-STARTUP` → `IB-C-STARTUP`。需有效点与消费许可条款和父级首读证据。 |
| 历史实例登记 17–43 行与历史验证草稿 17–21 行。提供查找线索和集成边界，缺当前父实例绑定。 | `IB-G-HANDOFF` → `IB-OPEN-INTEGRATION` → `IB-C-INTEGRATION`。需同基线父级接线与接收端合同，逐实例核对字段、时钟域和读点。 |

沿十个检查点反查，每项均指向原稳定要求 ID 和所属行为族。运行路径的来源可解释六条候选预期，四项独立来源缺口继续阻塞相应生产行为和硬件接受。复核已补清采样检查的快照数量、逐行映射适用性及阶段交付边界。当前无已登记的独立输入可升级为 `confirmed`。 固定 RTL (归档路径：`../../../../inputs/rtl/IntBuffer.sv`) · 历史设计草稿 (归档路径：`../../../../inputs/context/current_design_spec.md`) · 历史验证草稿 (归档路径：`../../../../inputs/context/current_verification_spec.md`) · 历史实例登记 (归档路径：`../../../../workspace.json`) · 基线与派工 (归档路径：`../../../../inputs/context/assignment.md`)

## 覆盖及退出约定

- 原生门槛为 line **99%**、branch **99%**、toggle **90%**。Toffee 功能覆盖每个正权重 group、point、cross 的默认目标均为 **100%**，仅适用验证合同明确声明的例外，本阶段未登记例外。必验场景与缺口审阅要求沿用原约定。覆盖审阅逐项注明缺需求、缺场景、缺观察或有证据支持的配置不适用，保留实际结果与依据。 覆盖策略 (归档路径：`../../../../COVERAGE-POLICY.json`) · 运行配置 (归档路径：`../../../../ucagent-ut.yaml`)
- **报告交付。** 当前基线应分别报告构建、冒烟、功能判定与覆盖，引用 `ut_project/results/` 下当前输入对应的构建身份、签名全量运行、实际种子、精确 nodeid、覆盖和所需的波形窗口。报告可如实交付有限验证结论及已归因的设计失败，保留真实 FAIL、ERROR、UNCERTAIN、XFAIL、XPASS、SKIP 和未执行项。设施错误须定位修复并针对性复验，保留原结果。每个独立规格 OPEN、未证范围与覆盖缺口均须披露影响、证据、承接方与关闭条件。UNCERTAIN 用于已执行但证据不足的场景，未执行项列入未验证范围。
- **硬件接受。** 要求当前固定基线的真实 DUT 构建与运行、全部必验场景执行和合法到达、关键预期具备独立依据、实际比较及完成义务满足，并达到原生/功能覆盖门槛、完成缺口复核。真实设计 FAIL、未解决的 ERROR、必验 UNCERTAIN、必验未执行/不可观察或未关闭的独立规格 OPEN 阻塞相应硬件接受。覆盖命中、结构就绪和报告交付各自记录，硬件接受须有其对应的功能与覆盖证据。
- **本阶段检查范围。** 当前产物覆盖叶级功能分组、要求、检查点和来源复核，记录候选预期与生产证据缺口。场景实现、实际采样、构建、原生测试、覆盖与硬件判定由相应阶段取证。

```yaml
kind: design
dut: int_buffer
behavior_groups:
  - id: IB-G-SAMPLE
    behavior: "正常运行时在上升沿交付当沿的一位输入样本"
    source: "inputs/rtl/IntBuffer.sv#L46-L59"
    responsibility: "叶级固定配置的采样候选；同基线 producer 接线、编码、稳定域由接口负责人确认"
    requirements: [IB-SAMPLE, IB-OPEN-INPUT-DOMAIN]
  - id: IB-G-HOLD
    behavior: "无活动事件时保留上一样本，包括下降沿和静止区间"
    source: "inputs/rtl/IntBuffer.sv#L53-L59"
    responsibility: "叶级固定配置的保持候选；生产可达输入扰动由 producer 合同确认"
    requirements: [IB-HOLD, IB-OPEN-INPUT-DOMAIN]
  - id: IB-G-RESET-ASSERT
    behavior: "时钟固定时单独断言复位可清零"
    source: "inputs/rtl/IntBuffer.sv#L54-L56"
    responsibility: "叶级数字清零候选；复位和父级负责人承接生产拓扑、脉宽、时序和同刻事件规则"
    requirements: [IB-RESET-ASSERT, IB-OPEN-RESET-TIMING]
  - id: IB-G-RESET-PRIORITY
    behavior: "复位已为高时，活动沿上的数据采样让位于清零"
    source: "inputs/rtl/IntBuffer.sv#L54-L59"
    responsibility: "叶级持续复位优先候选；复位保持区间和活动沿关系由父级合同确认"
    requirements: [IB-RESET-PRIORITY, IB-OPEN-RESET-TIMING]
  - id: IB-G-RESET-RELEASE
    behavior: "无时钟沿释放复位时保留已清零电平"
    source: "inputs/rtl/IntBuffer.sv#L54-L59"
    responsibility: "叶级释放保持候选；复位和父级负责人确认释放纪律"
    requirements: [IB-RESET-RELEASE, IB-OPEN-RESET-TIMING]
  - id: IB-G-RESET-FIRST-SAMPLE
    behavior: "复位释放结算后首个上升沿即可取样"
    source: "inputs/rtl/IntBuffer.sv#L54-L59"
    responsibility: "叶级首沿可见性候选；复位与 producer 负责人确认首沿及有效输入条件，首次消费归启动和交接"
    requirements: [IB-RESET-FIRST-SAMPLE, IB-OPEN-RESET-TIMING, IB-OPEN-INPUT-DOMAIN]
  - id: IB-G-STARTUP
    behavior: "启动、首个有效输出与首次允许消费"
    source: "inputs/rtl/IntBuffer.sv#L60-L80"
    responsibility: "叶级提供可读电平和配置相关初始化证据；复位与消费者负责人确认生产启动和首次消费"
    requirements: [IB-OPEN-STARTUP]
  - id: IB-G-HANDOFF
    behavior: "叶级输出与实际父实例消费者的交接"
    source: "workspace.json#L17-L43"
    responsibility: "叶级观测局部输出；集成负责人按当前基线逐实例确认父级接线、采样、字段和域，旧绑定仅供定位"
    requirements: [IB-OPEN-INTEGRATION]
requirements:
  - id: IB-SAMPLE
    statement: "稳定低复位的运行窗口内，每个上升沿交付当沿的一位样本，沿前仍为上一样本"
    precondition: "显式复位释放已结算，reset=0 跨沿保持；前态由有记录的激励建立。判别样本取与前态不同的稳定二值"
    observation: "沿前输出为前态，沿后结算值等于该沿的输入样本"
    timing: "更新发生在 posedge clock，当前沿结算后可见"
    source: "inputs/rtl/IntBuffer.sv#L54-L59"
    basis: inferred
    next_action: "取得同基线独立采样合同及 producer 时序，确认采样沿、稳定域和允许的输入历史，见 IB-OPEN-INPUT-DOMAIN"
  - id: IB-HOLD
    statement: "活动更新事件之间保留已采样的电平"
    precondition: "reset 持续为 0，已有确定样本。在无上升沿窗口内使 auto_in_0 与该样本相反，分别观察静止时钟和下降沿"
    observation: "输入变化或下降沿前后输出都等于上一个已结算样本"
    timing: "保持至下一次活动更新事件。下降沿、静止时钟区间内的数据变化均不触发更新"
    source: "inputs/rtl/IntBuffer.sv#L54-L59"
    basis: inferred
    next_action: "取得同基线独立保持合同及 producer 合法扰动窗口，见 IB-OPEN-INPUT-DOMAIN"
  - id: IB-RESET-ASSERT
    statement: "高有效复位断言可在没有时钟沿时清零"
    precondition: "显式采样已建立输出 1，数据保持 1，时钟固定，reset 单独从 0 升至 1"
    observation: "断言前输出为 1，断言结算后输出为 0，观察期间无时钟边沿"
    timing: "posedge reset 触发清零，在任何后续时钟沿前观察"
    source: "inputs/rtl/IntBuffer.sv#L54-L56"
    basis: inferred
    next_action: "取得独立复位合同，确认断言路径、无活动沿响应与允许的脉宽，见 IB-OPEN-RESET-TIMING"
  - id: IB-RESET-PRIORITY
    statement: "复位持续有效时输出为零，活动沿优先执行复位"
    precondition: "复位断言与上升沿分开并已结算为 0，reset 跨测试沿保持高。判别样本取沿前稳定输入 1，以输入 0 作对照"
    observation: "各活动沿前后输出为 0。复位区间的输入变化也保持输出 0"
    timing: "活动沿读到稳定高复位时置零，持续有效期间不采入数据"
    source: "inputs/rtl/IntBuffer.sv#L54-L59"
    basis: inferred
    next_action: "取得独立复位优先级、保持区间与活动沿约定，精确同刻事件按 IB-OPEN-RESET-TIMING 确认"
  - id: IB-RESET-RELEASE
    statement: "复位下降沿本身保留已清零电平"
    precondition: "显式断言已结算为零，在无时钟边沿的区间保持输入 1，reset 单独从 1 降至 0"
    observation: "释放前、释放结算后和首个上升沿之前的稳定快照均为 0"
    timing: "negedge reset 不触发状态更新。观察持续至下一次状态更新事件"
    source: "inputs/rtl/IntBuffer.sv#L54-L59"
    basis: inferred
    next_action: "取得同基线独立释放规则、释放时钟关系和消费者约束，见 IB-OPEN-RESET-TIMING"
  - id: IB-RESET-FIRST-SAMPLE
    statement: "复位释放后的首个活动沿即可采入该沿的输入"
    precondition: "显式复位建立零前态，独立释放后 reset 保持为 0。判别样本在释放时驱动 0，首个上升沿前改为稳定的 1，另以首沿输入 0 作对照"
    observation: "首沿前输出为 0，首沿结算后输出等于该沿的输入"
    timing: "释放后的第一个 posedge clock 即可见更新"
    source: "inputs/rtl/IntBuffer.sv#L54-L59"
    basis: inferred
    next_action: "取得同基线复位恢复和首样本条款，核对 producer 稳定域及消费者何时可采样，见 IB-OPEN-RESET-TIMING 和 IB-OPEN-INPUT-DOMAIN"
  - id: IB-OPEN-INPUT-DOMAIN
    statement: "生产者驱动、数据语义、合法输入域及独立采样与保持义务待确认"
    precondition: "同基线实际实例处于正常运行且复位释放，允许的输入历史待合同确认"
    observation: "叶级可比较输入和活动沿前后输出。producer 实际写点、编码及允许历史待父级映射"
    timing: "生产稳定窗口和允许的电平变化相对时刻待确认"
    source: "inputs/context/current_design_spec.md#L5-L19"
    basis: open
    next_action: "接口/设计负责人提供同基线 producer 接线及独立数据合同，核对 IB-SAMPLE 与 IB-HOLD 的前提和关键预期"
  - id: IB-OPEN-RESET-TIMING
    statement: "生产复位拓扑及断言、持续优先、释放与首样本时序待确认"
    precondition: "同基线父级施加复位。其时钟关系、脉宽和并发允许条件待合同确认"
    observation: "叶级可看数字引脚和事件前后输出。生产时序、复位树与物理边界需父级证据"
    timing: "确认复位最小脉宽、释放纪律、首有效沿与精确同刻断言或释放是否可达及适用约束"
    source: "inputs/context/current_design_spec.md#L9-L19"
    basis: open
    next_action: "复位/父级负责人提供同基线复位拓扑、时序约束和独立复位合同，分配叶级与父级验证义务"
  - id: IB-OPEN-STARTUP
    statement: "上电至首次有效输出及允许消费的义务待确认"
    precondition: "同基线上电或启动，初始复位波形与首次生产采样条件待确认"
    observation: "叶级可在启动、首次显式断言及活动沿前后读出输出位。条件初始化值的生产语义待合同确认"
    timing: "首个有效输出事件与首次允许消费的相对时序待确认"
    source: "inputs/rtl/IntBuffer.sv#L60-L80"
    basis: open
    next_action: "复位/消费者负责人提供同基线启动序列、输出有效点与消费许可合同，并以父级启动或复位证据核对首次消费是否早于有效点"
  - id: IB-OPEN-INTEGRATION
    statement: "真实实例的 producer/consumer 映射与父级交接责任待确认"
    precondition: "取得同 commit、同生成配置的父级实现后，在每个实际父实例中追踪四个叶级端口的连线"
    observation: "叶级只可读出沿前与结算后的单比特电平。父级路由、消费者读点、采样域与所需字段待确认"
    timing: "本地输出事件到消费者采样的时钟域、先后及延迟合同待确认"
    source: "workspace.json#L17-L43"
    basis: open
    next_action: "集成负责人提供当前基线父级证据和消费者合同，逐实例追踪连接和语义，落实路由、跨域或额外字段的集成验证"
checkpoints:
  - id: IB-C-SAMPLE
    requirement: IB-SAMPLE
    stimulus: "显式复位并单独释放，建立 0 前态。保持 reset=0，在相邻上升沿前分开驱动稳定的 1、0，覆盖两种方向的更新。"
    observation: "分别记录数据驱动结算后而上升沿尚未到来时、每个上升沿前及其结算后四端口的稳定快照，记录沿序并对账观察到的输入。"
    comparison: "按驱动历史，两个沿前值应为 0、1，两个沿后值应为 1、0。数据先变而输出沿前保留旧值可区分直通，沿后当沿可见可区分晚一沿。"
    completion: "核对两个上升沿、每沿各一个沿前和沿后输出快照，以及沿前数据变化后的快照，每个事件和比较只计一次。漏采、错相或未结算的比较仍是未完成。"
  - id: IB-C-HOLD
    requirement: IB-HOLD
    stimulus: "reset=0，用先前稳定输入经上升沿建立已知样本。时钟静止时把输入改成相反值并单独结算，保持此输入跨过下降沿。以两个样本极性重复。"
    observation: "在数据变动前后和下降沿前后读取实际四端口，覆盖时钟静止与下降两个子窗口，逐段记录无上升沿、无复位断言。"
    comparison: "用已记录的先前采样激励确定旧值。在两类窗口均比较 auto_out_0 等于该值，输入相反使组合直通或下降沿误采可见。"
    completion: "每种极性的静止和下降沿窗口都要检查发生条件和前后输出，逐一结清检查。仅在下一上升沿比较无法结清保持义务。"
  - id: IB-C-RESET-ASSERT
    requirement: IB-RESET-ASSERT
    stimulus: "显式复位后先运行采样 1 建立高前态，保持输入为 1。时钟固定后，另一个已分离事件把 reset 从 0 拉到 1。"
    observation: "记录断言前及断言结算后、任何时钟沿之前的四端口。核对整个观察窗口没有时钟边沿，数据保持高。"
    comparison: "从先前采样驱动推出断言前应为 1，由异步清零候选推出断言后应为 0。非零前态与无时钟边沿区分等待活动时钟才复位。"
    completion: "先确认并比较高前态，再完成断言前后两次输出比较和无边沿核对。后续时钟沿上的零无法补齐断言窗口的证据。"
  - id: IB-C-RESET-PRIORITY
    requirement: IB-RESET-PRIORITY
    stimulus: "先在固定时钟时断言复位并结算为零。维持 reset=1，分开改变输入，至少在两个测试上升沿分别稳定为 0 和 1。"
    observation: "检查断言结算后基点、复位期间输入变化结算后，以及每个受测上升沿前后的四端口。核对复位断言早于测试沿且窗口内一直为高。"
    comparison: "由已记录的复位历史期望各快照输出为 0。稳定输入 1 的受测沿区分误采入，输入 0 的受测沿提供对照。"
    completion: "已比较清零基点、输入变化和 0/1 两类受测沿的前后输出，并核对跨沿复位持续有效。只有断言样本属于另一项义务。"
  - id: IB-C-RESET-RELEASE
    requirement: IB-RESET-RELEASE
    stimulus: "经显式断言建立零前态，稳定输入 1 并固定时钟，单独将 reset 从 1 降至 0。保持输入为高、复位为低，再取一次活动时钟沿之前的稳定快照。"
    observation: "读取释放前、释放结算后及首个活动沿前的四端口，确认从释放前到最后快照均无时钟沿。"
    comparison: "由此前显式复位历史期望三处输出均为 0。高输入可区分释放条件下错误直通或采入。"
    completion: "完成三个输出快照的比较及其无边沿、输入为高和复位变化核对，结清释放窗口。"
  - id: IB-C-RESET-FIRST-SAMPLE
    requirement: IB-RESET-FIRST-SAMPLE
    stimulus: "经显式复位建立零前态，将输入置 0 后单独释放并结算。首个上升沿前驱动并稳定 1。用相同复位历史和首沿输入 0 作对照，两次均记录首沿身份。"
    observation: "取释放结算后、首沿输入驱动结算后、首沿前和首沿结算后的四端口。核对释放到该沿之间没有更早的上升沿或复位再断言。"
    comparison: "释放后的快照和首沿前均应从已施加的复位历史得到 0。首沿后由记录的当沿数据得到 1 或 0，可区分沿前直通、额外一拍恢复和继续清零。"
    completion: "两条历史各完成首沿身份核对及沿前、沿后输出比较。第二个或更晚的沿无法补齐首沿义务。"
  - id: IB-C-INPUT-DOMAIN
    requirement: IB-OPEN-INPUT-DOMAIN
    stimulus: "取得同基线 producer 接线和数据合同后，按编码、稳定窗口及允许历史选择采样、保持和首样本激励。当前二值实验为叶级候选。"
    observation: "核对实际写点、编码与时间窗口，记录 producer 驱动及叶级 auto_in_0 和时钟，再比较沿前后 auto_out_0。"
    comparison: "独立输入语义、生产域和时序阈值待接口负责人确认。叶级输入历史只支持候选比较。"
    completion: "接口负责人交付现行条款与接线，逐项确认候选前提和所需行为，再按独立依据完成相应叶级比较。当前 OPEN。"
  - id: IB-C-RESET-TIMING
    requirement: IB-OPEN-RESET-TIMING
    stimulus: "取得生产复位来源、约束后选择合法断言、保持和释放历史，确认最小脉宽、恢复窗口和活动沿精确同刻事件的归属。"
    observation: "叶级四端口记录稳定区间与数字事件前后值。父级复位路径、精确同刻次序和物理时序边界需上层证据。"
    comparison: "由独立合同确定时序、允许顺序和相应期望。稳定分相实验无法给数字同刻、物理脉宽或亚稳态义务定论。"
    completion: "复位/父级负责人交付拓扑、时序条款及适用域，分配叶级和父级检查并核对生产证据。当前 OPEN。"
  - id: IB-C-STARTUP
    requirement: IB-OPEN-STARTUP
    stimulus: "取得同基线启动序列及消费许可规则后，按上电、首次显式断言和首活动沿的实际顺序确定场景。"
    observation: "在启动稳定观察点、首次断言和采样结算前后读叶级输出，同时需父级实际首读时间和许可。"
    comparison: "条件初始化、仿真初值与叶级首沿电平只提供当前配置的观察。首个有效值及最早可消费时刻待独立启动合同。"
    completion: "复位与消费者负责人确认有效点、首次消费许可，核对父级首读的实际顺序和它看到的数据。当前 OPEN。"
  - id: IB-C-INTEGRATION
    requirement: IB-OPEN-INTEGRATION
    stimulus: "取得同基线实际父实例及消费者合同后，逐实例选取合法 producer 到消费者的交接历史。"
    observation: "追踪 clock、reset、auto_in_0、auto_out_0，结合父级接线、消费者实际字段、采样域及读点。叶级输出只导出一位。"
    comparison: "由接收端独立合同比较端口映射、所需字段和本地输出到父级消费的先后关系。当前缺父级证据及独立语义。"
    completion: "集成负责人逐实例核对字段、时钟域及交接时序。需要额外观察时，从父级获得并执行验证。当前 OPEN。"
```


## 既有规格记录

以下保留入库前的规格、基线观察及独立依据。旧状态描述属于其原记录，当前本轮交付及未闭环范围以正文和来源清单为准。

### IntBuffer — Design spec

状态：草稿，待设计确认。基线：由工程 ucv.json 继承。

#### 职责与上下游

TODO

#### 接口、配置与合法输入

TODO

#### 行为要求、时序与并发

为每条要求分配稳定 ID；记录 reset/redirect/异常及不变量。

#### 依据与待确认问题

TODO：规格来源、设计 owner 与 review 结论。
#### 切分与硬件绑定（2026-11-16）

逻辑身份：`plic/int_buffer`；生成 top：`IntBuffer`。

源码位置：`utility/src/main/scala/utility/IntBuffer.scala:13`。

实例样本：`XSTop.intBuffer`。

绑定样本为 `public-e716c7658 / DefaultConfig / 单核 / CHI E.b / OpenLLC`，含 `--fpga-platform --reset-gen`。父实例和源码位置登记在 workspace.json。

当前只确认设计身份、来源与切点；上面的接口、合法域和独立行为合同仍待评审。同名类型、参数复用或父级包含关系均不构成覆盖证据。
