
# DataPath 设计规格

## 输入盘点与版本

本次验证对象为 `DataPath`，基线为 `public-9b0eeb0a5 / DefaultConfig`。设计身份来自启动时提供且内容未变化的 `DataPath/design.md`：逻辑身份为 `int_region/data_path`，生成 top 为 `DataPath`，源位置为 `src/main/scala/xiangshan/backend/datapath/DataPath.scala:26`，实例样本为 `XSTop.core_with_l2.core.backend.inner_intRegion.intDataPath`。该文件同时明确说明，接口、合法输入域和独立行为合同仍待评审。

输入盘点记录在 `ut_project/results/input_inventory.json`。本次输入包含四份文档（`DataPath/README.md`、`DataPath/design.md`、`DataPath/verification.md`、`DataPath/chisel.md`）和 34 个 RTL 源文件；顶层生成文件为 `DataPath/rtl/DataPath.sv`，SHA-256 为 `bf0f673de05842ab8ebace0e454a79c54b3f8e8d49266779f961e264ecbbae13`，共 8971 行。输入盘点未报告缺失文件，也未登记本 DUT 的预构建原生包或原生构建配方；后续实现阶段须按登记入口显式构建真实 RTL。

`DataPath/design.md` 与 `DataPath/verification.md` 的状态均为草稿且关键行为为 TODO。`DataPath/chisel.md` 是同基线 Scala 源码，可用于确认实现结构和端口来源，但不能替代独立规格来证明预期行为。因此，本阶段只确认对象身份、版本、源码绑定和验证边界；任何具体功能承诺均须在后续阶段依据独立资料确认，或保留为 `inferred`/`open` 并说明缺口。

## 职责边界

从生成 RTL 和 `DataPath/chisel.md` 可初步确认，`DataPath` 位于整数、浮点与向量发射队列和执行单元之间，并包含寄存器堆、寄存器缓存和旁路网络接口。它接收多组 IQ 发射请求、写回与冲突状态、目标 PC 信息、旁路写入和加载取消信息，输出发往各执行单元的 OG1 请求、返回 IQ 的 OG0/OG1 响应、取消信号、旁路数据、唤醒索引以及顶层统计信号。

本 DUT 的验证责任限于上述真实顶层端口可观察、且由本层逻辑产生或转发的行为，包括输入接收与背压、寄存器读仲裁与源操作数形成、发射/响应与取消控制、寄存器堆/寄存器缓存相关状态效果、旁路数据与唤醒索引、以及合同要求的状态不变量。上游译码、调度策略、执行单元运算正确性、下游写回值语义和跨模块全局正确性不由本 DUT 单独证明；若某项 DataPath 承诺依赖这些上游/下游合同，必须在规格中记录合法前提和承接方。

`DataPath/design.md` 中 2026-11-16 的旧切分说明只确认设计身份、来源与切点，不构成接口、合法域或行为覆盖证据。输入资料没有提供独立的生产者编码、许可规则、复位/重定向/取消边界、并发优先级或完成时间保证；这些内容在后续需求分析中必须逐项确认，不能从 RTL 分支反推为 `confirmed`。

## 参数、版本与覆盖目标

本次仅验收所提供 `public-9b0eeb0a5 DefaultConfig` 生成闭包，不扩展到其他配置、参数组合、父模块或历史构建。实际配置由顶层端口集合和生成 RTL 固定；验证必须记录实际构建输入、原生包、测试选择、随机种子和运行回执，不能用另一配置或历史 PASS 替代。

覆盖目标由后续功能规格中的行为组、功能点和检查点确定。每个 `active` 场景须绑定合法输入、独立 oracle、实际采样/比较位置和有限完成义务；每个功能点至少有一个 `active` 场景，无法验证的边界须显式记录为 `gap`/`deferred` 并说明原因和关闭条件。不得以删除 bin、缩小交叉或扩大排除范围取得绿色结果。

## 主要风险

1. 独立行为资料不足。当前提供文档只确认对象与切点，行为要求若仅来自 RTL，只能作为候选并须保留 `inferred`/`open` 依据。
2. 顶层接口宽且带有多组 IQ、EXU、寄存器堆、寄存器缓存和旁路通道，容易发生端口索引、字段位宽、通道配对和默认值假设错误。
3. 复位、flush、OG0/OG1 取消和加载取消存在时序与优先级交叉；仅在稳定单拍上观察不足以证明取消边界和禁止副作用。
4. 寄存器读仲裁、写回冲突、源操作数选择和旁路选择可能依赖同拍多通道状态；必须使用真实整拍快照，避免逐信号分拍采样造成伪一致性。
5. 实现包含组合选择、寄存器和若干原生依赖；构建工具、DPI 包装和顶层端口展开可能导致设施错误，必须先区分设施故障与 DUT 失败。
6. 多组端口名称相近，测试与检查器若只覆盖单一通道，可能遗漏背压、仲裁竞争、不同 EXU 形态和交叉取消场景。

## 交付与退出条件

本次以硬件验收通过为目标，同时区分两类交付：

1. **硬件通过交付**：当前 RTL 可重复构建；全部已定义 `active` 功能场景在真实 DUT 上执行并完成独立比较；复位、背压、竞争、取消和状态不变量均有对应对照；覆盖目标达到约定门槛；没有未解释的 DUT FAIL、验证设施错误或未偿还事务义务。
2. **如实披露的报告交付**：若合法输入下发现真实 RTL FAIL、独立依据不足、必要输入缺失、构建或运行设施阻塞，或必测范围尚未执行，则不得宣称硬件通过。须保留真实 FAIL/INCOMPLETE、对应 CASE/波形/运行记录、精确缺口选择器和下一动作。

退出前必须分别核对“报告是否清楚交代本轮工作”与“硬件是否满足约定验收条件”。已执行但依据不足标为 `uncertain`，未运行或不可观察范围标为待测/残余；失败与覆盖缺口不得通过修改目标或删除证据消除。

## 功能要求（候选）

以下要求来自当前配置的生成 RTL 与同基线 `DataPath/chisel.md`。由于缺少独立接口/微架构合同，除对象身份外均标为 `inferred`；它们用于指导后续行为分组、检查点和场景设计，不能作为已确认的硬件规范。

1. **输入接收与背压**：每个 `fromIntIQ_<iq>_<slot>` 输入是一个独立的 ready/valid 事务。`ready` 至少受所选寄存器源仲裁、写回冲突仲裁和零延迟取消影响；当任一前置条件不满足时，本层不得把该输入当作已接受。`ready` 的具体仲裁优先级仍需独立资料确认。
2. **一级发射传递**：被接受的 OG0 输入在无当前/上一拍 flush、无加载取消时进入一级寄存器，并在后续拍驱动对应 `toIntExu` 通道；载荷中的控制字段、ROB/FTQ 身份、loadDependency 左移结果以及 PC/目标 PC 应保持可追踪。`toIntExu` 的 valid 还受 OG1 失败条件约束。
3. **OG0/OG1 响应**：`toIntIQ` 的响应应反映本通道是否在 OG0 被阻塞或在 OG1 未能发射；`fuType` 分别反映输入 OG0 类型和一级寄存器中的 OG1 类型。不同 IQ/EXU 的 `finalSuccess` 是否产生由静态执行单元类别决定，不能把某一通道的响应公式泛化到所有通道。
4. **寄存器读与源操作数形成**：整数寄存器读请求按源通道和 bank 选择进行仲裁，读出的源数据在下一级形成 `src_0`/`src_1`；外部提供的 FP 读数据在相应通道可直接进入源选择。未读、未选中或未使用的源不得产生虚假的非零数据。
5. **寄存器写回**：`fromIntWb_*` 的写使能、目标物理寄存器和数据按配置进入内部整数寄存器堆，随后由合法读请求观察；`fromVlWb` 对应 VL 寄存器堆。写回延迟和同拍读写顺序以独立合同为准。
6. **寄存器缓存与旁路**：`fromBypassNetwork_*` 写入寄存器缓存；`dataSources` 选择寄存器缓存时，读请求进入缓存并在 `toBypassNetworkRCData`、`toWakeupQueueRCIdx` 等端口体现结果。缓存索引和写回可见性在未确认前不得当作架构寄存器堆语义。
7. **flush、取消与优先级**：`flush`、上一拍保存的 flush 以及加载依赖取消能够抑制新事务进入一级；`og0Cancel`/`og1Cancel` 与取消输入影响响应和可接受性。需要确认 ROB 比较、`isFormer`、level 和取消的精确优先级。
8. **PC/目标 PC 转发**：需要 PC 的 IQ 通道向 `fromPcTargetMem` 发出有效请求和 FTQ 指针；返回的 PC/目标 PC 在对应一级输出中转发给执行单元。请求与响应通道的索引映射必须按生成端口逐项核对。
9. **顶层统计**：`uopTopDown` 的 issued/count/noStoreIssued 应按真实 `fromIQ.fire` 延迟或组合逻辑统计；计数必须覆盖所有已生成的输入通道，不能用单通道替代全量。
10. **复位边界（待确认）**：复位对 flush 历史、寄存器堆、寄存器缓存、一级 valid 和组合输出的作用目前只有实现线索，没有独立合同。后续必须确认复位有效沿、同步/异步属性、复位后可见状态和在途事务取消语义。

## 来源与规格复核

2026-12-27 对照四份启动输入、`DataPath-line-map.md`、7 个行为组、10 条要求和 10 个检查点复核。复核确认：所有要求均只归入一个功能组，所有检查点都指向所属要求；`chisel.md` 中与当前整数调度配置相关的读写、仲裁、发射、响应、取消、PC 转发和统计逻辑均有检查点或明确的 `IGNORE` 理由。未选择的 FP/Vec scheduler 分支、调试/difftest 接线和内部 XSPerf 统计不被误计为当前顶层功能。`chisel.md` 第 909-915 行同时含调试端口和 `uopTopDown`，映射中已明确调试字段属于未观察/未选择范围，仅 `uopTopDown` 归入 `CK-TOPDOWN`。

本次修正了行映射文件末尾重复的代码围栏，并补充复核记录；没有新增已确认行为。仍待确认的是独立接口/微架构合同、各仲裁与取消优先级、寄存器堆/RegCache 同拍读写可见性、PC 返回关联、计数位宽，以及复位有效沿和状态清零范围。因此这些要求保持 `inferred` 或 `open`，动态运行不能替代来源确认。

```yaml
kind: design
dut: DataPath
behavior_groups:
  - id: FG-ISSUE-CONTROL
    behavior: OG0 输入准入、一级传递与 OG0/OG1 响应
    source: DataPath/chisel.md#L522-L755; DataPath/rtl/DataPath.sv#L2453-L2470; DataPath/rtl/DataPath.sv#L8380-L8415
    responsibility: 本层 DataPath 负责 ready/valid 门控、一级寄存、toIntExu 驱动与 IQ 响应；上游 IQ 只提供合法 OG0 事务，执行单元只提供下游 ready
    requirements: [FC-ISSUE-ACCEPT, FC-S1-TRANSFER, FC-IQ-RESP]
  - id: FG-RF-DATA
    behavior: 整数/VL 寄存器堆读写与源操作数形成
    source: DataPath/chisel.md#L229-L457; DataPath/chisel.md#L544-L575
    responsibility: 本层 DataPath 负责内部寄存器堆状态、读仲裁、写回延迟和源字段选择；外部 FP 读数据由上层提供，本层仅负责转发
    requirements: [FC-RF-READ, FC-RF-WRITE]
  - id: FG-RC-BYPASS
    behavior: 寄存器缓存写回、读取、旁路数据和唤醒索引
    source: DataPath/chisel.md#L332-L368; DataPath/rtl/DataPath.sv#L7460-L7590
    responsibility: 本层 DataPath 负责 RegCache 实例及旁路/唤醒端口；旁路网络生产者负责提供合法写入
    requirements: [FC-RC-BYPASS]
  - id: FG-REDIRECT
    behavior: flush、加载取消和 OG0/OG1 取消对事务的抑制
    source: DataPath/chisel.md#L598-L694; DataPath/rtl/DataPath.sv#L3196-L3544
    responsibility: 本层 DataPath 负责按输入 ROB/依赖信息应用取消门并产生取消响应；上游 redirect/ROB 比较语义仍待独立合同确认
    requirements: [FC-FLUSH-CANCEL]
  - id: FG-PC-FORWARD
    behavior: PC 与目标 PC 查询请求及返回数据转发
    source: DataPath/chisel.md#L224-L242; DataPath/chisel.md#L741-L748; DataPath/rtl/DataPath.sv#L8879-L8933
    responsibility: 本层 DataPath 负责把需要 PC 的 IQ 请求映射到 PC-target-memory 接口，并把返回数据转发到对应执行单元
    requirements: [FC-PC-FORWARD]
  - id: FG-OBSERVABILITY
    behavior: 顶层 issue 统计和性能观察
    source: DataPath/chisel.md#L810-L825; DataPath/rtl/DataPath.sv#L8934-L8969
    responsibility: 本层 DataPath 负责由真实 fromIntIQ fire 驱动顶层统计；消费者负责解释统计值
    requirements: [FC-TOPDOWN]
  - id: FG-RESET
    behavior: 复位期间及释放后的状态边界
    source: DataPath/chisel.md#L598-L648; DataPath/rtl/DataPath.sv#L4072-L4077
    responsibility: 本层 DataPath 的复位行为待独立合同确认，不能由 RTL 默认推断
    requirements: [FC-RESET]
requirements:
  - id: FC-ISSUE-ACCEPT
    statement: 每个 fromIntIQ ready/valid 通道仅在所选寄存器读仲裁、写回冲突检查和零延迟取消允许时接受 OG0 输入
    precondition: 复位已释放，输入属于当前生成的整数调度配置；ready/valid 信号合法
    observation: 对应 io_fromIntIQ_<iq>_<slot>_valid 与 io_fromIntIQ_<iq>_<slot>_ready
    timing: 在采样时钟上升沿按 ready && valid 判定一次接受，阻塞时不得产生接受副作用
    source: DataPath/chisel.md#L108-L217; DataPath/rtl/DataPath.sv#L2453-L2470
    basis: inferred
    next_action: 获取独立 DataPath 接口合同，确认各仲裁器优先级、写回冲突和取消门的组合规则
  - id: FC-S1-TRANSFER
    statement: 未被 flush 或加载取消抑制的已接受 OG0 事务进入一级并在后续拍驱动对应 toIntExu，且保持身份、控制字段和 loadDependency 移位语义
    precondition: OG0 输入在上升沿 fire，且当前/上一拍 flush 与加载取消不命中
    observation: 对应 io_toIntExu_<iq>_<slot>_valid 及其 robIdx、fuType、ftq、loadDependency、payload 字段
    timing: 输入接受后下一采样沿起可由 toIntExu 观察；OG1 失败时 valid 被抑制
    source: DataPath/chisel.md#L522-L648; DataPath/chisel.md#L702-L755; DataPath/rtl/DataPath.sv#L3501-L3549
    basis: inferred
    next_action: 获取独立合同确认一级流水延迟、取消命中后的丢弃时点和所有字段保持规则
  - id: FC-IQ-RESP
    statement: toIntIQ 的 OG0/OG1 failed、fuType 与 finalSuccess 应反映对应通道的阻塞、取消和一级发射结果
    precondition: 对应 fromIntIQ/toIntExu 通道存在，且输出响应被观察于有效事务周期
    observation: io_toIntIQ_<iq>_<slot>_og0resp_* 与 io_toIntIQ_<iq>_<slot>_og1resp_*
    timing: OG0 响应与当前输入/ready 对齐；OG1 响应与一级输出及下游 ready 对齐
    source: DataPath/chisel.md#L651-L694; DataPath/rtl/DataPath.sv#L8380-L8415
    basis: inferred
    next_action: 向调度/执行单元合同确认 finalSuccess 与 failed 的互斥、负载/浮点特殊通道和 uncertain 规则
  - id: FC-RF-READ
    statement: 整数寄存器读请求按源通道和 bank 选择进入寄存器堆，读数据在对应一级源字段形成；外部 FP 读数据在 FP 源通道转发，未选择源保持零或合同规定的默认值
    precondition: 输入事务合法且源类型、bank 使能和读地址符合配置
    observation: toIntExu 的 src_0/src_1、内部寄存器读响应以及 fpRfRdataIn 对应通道
    timing: 读地址和 bank 使能与一级数据对齐；写后读可见性按独立合同确认
    source: DataPath/chisel.md#L229-L233; DataPath/chisel.md#L544-L575; DataPath/rtl/DataPath.sv#L8441-L8447; DataPath/rtl/DataPath.sv#L8873-L8878
    basis: inferred
    next_action: 获取寄存器堆读写时序、bank 映射、FP 外部读数据合同和未读源默认值
  - id: FC-RF-WRITE
    statement: fromIntWb 和 fromVlWb 的有效写回更新相应内部寄存器状态，并可由后续合法读请求观察
    precondition: 写回 wen 有效，目标地址在配置范围内，且不存在未定义的同拍读写冲突
    observation: 后续 toIntExu 源数据及 VL 源字段；必要时通过调试端口确认状态
    timing: 写地址/数据先寄存，写使能按生成 RTL 的延迟进入寄存器堆；确切读写顺序待独立确认
    source: DataPath/chisel.md#L273-L330; DataPath/chisel.md#L449-L457; DataPath/rtl/DataPath.sv#L7102-L7460
    basis: inferred
    next_action: 获取独立寄存器堆写回和同拍读写合同，确认是否允许同地址写后读
  - id: FC-RC-BYPASS
    statement: fromBypassNetwork 写入寄存器缓存；选择寄存器缓存源时，对应读数据应在 toBypassNetworkRCData 和唤醒索引路径体现
    precondition: 缓存写使能、索引和数据合法，输入 dataSources 选择寄存器缓存
    observation: toBypassNetworkRCData_<iq>_<slot>_<src>、toWakeupQueueRCIdx_* 与相关源字段
    timing: 写回和读可见性按 RegCache 合同确认；不得将缓存结果混同于整数寄存器堆读
    source: DataPath/chisel.md#L332-L368; DataPath/rtl/DataPath.sv#L7460-L7590
    basis: inferred
    next_action: 获取 RegCache 写端口、替换/唤醒和同拍可见性合同
  - id: FC-FLUSH-CANCEL
    statement: flush、保存的上一拍 flush、加载取消和 og0/og1 取消对输入接受、一级 valid 与响应产生合同规定的抑制效果
    precondition: 事务处于 OG0 或一级，flush/cancel 输入和事务 ROB/loadDependency 匹配
    observation: fromIntIQ ready、toIntExu valid、og0Cancel/og1Cancel 及 IQ 响应
    timing: 当前 flush 和上一拍 flush 均参与判定；取消在对应的 OG0/OG1 边界生效
    source: DataPath/chisel.md#L598-L646; DataPath/chisel.md#L691-L694; DataPath/rtl/DataPath.sv#L3196-L3544
    basis: inferred
    next_action: 获取独立 redirect/ROB 比较、loadDependency 和取消优先级合同
  - id: FC-PC-FORWARD
    statement: 需要 PC 的 IQ 通道向 fromPcTargetMem 发出 valid/FTQ 请求，并将返回 PC/目标 PC 转发到对应执行单元输出
    precondition: 对应 IQ 通道存在且有效；响应数据按 FTQ 指针返回
    observation: fromPcTargetMem_fromDataPathValid/FtqPtr 与 toIntExu 的 pc/predTarget
    timing: 请求与输入有效同拍，返回数据在对应一级输出转发
    source: DataPath/chisel.md#L224-L242; DataPath/chisel.md#L741-L748; DataPath/rtl/DataPath.sv#L8879-L8933
    basis: inferred
    next_action: 获取 PC-target 内存接口合同，确认 FTQ 偏移、响应关联和未命中时默认值
  - id: FC-TOPDOWN
    statement: uopTopDown 的 issued、issuedCnt 和 noStoreIssued 应基于全部生成 fromIntIQ 通道的真实 fire 事件统计
    precondition: 任一 fromIntIQ 通道在采样沿 fire，或满足 noStoreIssued 的组合条件
    observation: io_uopTopDown_uopsIssued、uopsIssuedCnt、noStoreIssued
    timing: issued/count 为输入 fire 的下一拍延迟；noStoreIssued 为组合观察
    source: DataPath/chisel.md#L810-L825; DataPath/rtl/DataPath.sv#L8934-L8969
    basis: inferred
    next_action: 获取性能计数器合同确认延迟、计数值饱和/位宽和 store 通道集合
  - id: FC-RESET
    statement: 复位对 flush 历史、一级 valid、寄存器堆、寄存器缓存和组合输出的可见状态应遵循独立复位合同
    precondition: reset 在事务在途或空闲时有效，复位释放后继续驱动合法输入
    observation: 复位期间和释放后的 valid/ready、取消、响应、源数据和调试状态
    timing: 复位有效沿及释放后的首拍行为待合同确认
    source: DataPath/chisel.md#L598-L648; DataPath/rtl/DataPath.sv#L4072-L4077
    basis: open
    next_action: 向设计负责人获取复位合同，确认同步/异步、有效沿、状态清零范围和复位时在途事务终态
checkpoints:
  - id: CK-ISSUE-ACCEPT
    requirement: FC-ISSUE-ACCEPT
    stimulus: 复位后分别驱动无寄存器读的单通道 OG0、有效读但无竞争的单通道，以及多个通道同时请求相同寄存器读资源的合法竞争组合
    observation: 在驱动拍上升沿整拍采样 fromIntIQ 的 valid/ready；下一拍采样对应 toIntExu valid 以确认是否产生接受副作用
    comparison: 无竞争且未取消的请求按合同应被接受；竞争时由独立仲裁模型核对获胜通道和失败通道，阻塞通道不得在下一拍产生 toIntExu 输出
  - id: CK-S1-TRANSFER
    requirement: FC-S1-TRANSFER
    stimulus: 在无 flush、无取消条件下向一个可见通道送入具有唯一 robIdx、fuType、FTQ 指针和操作数字段的 OG0 事务
    observation: 接受拍记录完整输入快照；下一拍在对应 toIntExu 通道采样 valid 及身份、控制、payload、loadDependency 字段
    comparison: 独立事务模型保存接受快照，按合同延迟与字段规则逐项比较；在有限观察窗口内有效响应恰好出现一次，缺失、重复或身份串线均失败
  - id: CK-IQ-RESP
    requirement: FC-IQ-RESP
    stimulus: 构造 OG0 被阻塞、OG0 被接受以及 OG1 正常进入执行单元三类事务，覆盖具有 finalSuccess 和不具有该字段的通道
    observation: 与输入/ready 同拍采样 og0resp；与一级输出同拍采样 og1resp 和 toIntExu valid
    comparison: 由输入 valid、ready、取消和下游 ready 独立计算 failed/finalSuccess；fuType 必须等于对应 OG0 输入或一级保存值，通道专属字段存在性按端口清单核对
  - id: CK-RF-READ
    requirement: FC-RF-READ
    stimulus: 先通过合法写回准备两个不同的整数寄存器值，再发出单源和双源读事务；另在 FP 源通道提供可区分的外部 FP 数据
    observation: 在 toIntExu 有效拍整拍采样 src_0/src_1，并同时记录读地址、bank 选择与 fpRfRdataIn
    comparison: 独立寄存器历史模型按写回顺序和读地址给出预期 64 位值；外部 FP 源与 fpRfRdataIn 比较，未选择源按合同默认值比较
  - id: CK-RF-WRITE
    requirement: FC-RF-WRITE
    stimulus: 向整数寄存器堆写入旧值、新值和非写使能事务，随后读取目标地址和邻近地址；对 VL 写回重复相同序列
    observation: 写回输入快照、后续读请求和对应 toIntExu 源数据
    comparison: 模型仅按 wen 和写回延迟更新寄存器状态；新值必须覆盖旧值，非 wen 不改变状态，邻近地址保持独立，最终无未偿还写读事务
  - id: CK-RC-BYPASS
    requirement: FC-RC-BYPASS
    stimulus: 通过 fromBypassNetwork 写入可区分的缓存数据，再以 dataSources 选择寄存器缓存并发起对应索引读取
    observation: 写回拍、读取请求拍以及后续 toBypassNetworkRCData、toWakeupQueueRCIdx 和相关 toIntExu 源字段
    comparison: 独立缓存模型记录合法写回及可见性规则；读取结果和唤醒索引必须对应所写数据和索引，未命中或未写入索引按合同默认值比较
  - id: CK-FLUSH-CANCEL
    requirement: FC-FLUSH-CANCEL
    stimulus: 分别在当前 flush、上一拍 flush、匹配 ROB 与不匹配 ROB、匹配 loadDependency 与不匹配依赖、以及外部取消输入条件下送入事务
    observation: 驱动拍采样 fromIntIQ ready/取消响应，下一拍采样 toIntExu valid、og0Cancel/og1Cancel 和 IQ 响应
    comparison: 独立 ROB/依赖模型预测事务是否被抑制；命中取消的事务不得进入一级，未命中事务必须正常推进，响应与预测逐项一致
  - id: CK-PC-FORWARD
    requirement: FC-PC-FORWARD
    stimulus: 对需要 PC 的通道送入不同 FTQ 指针和唯一 PC，并对需要目标 PC 的通道送入唯一目标地址
    observation: 同拍采样 fromPcTargetMem_fromDataPathValid/FtqPtr；下一拍采样对应 toIntExu 的 pc/predTarget
    comparison: 独立请求映射表核对 valid、FTQ 指针与输入通道的绑定，返回 PC/目标 PC 必须与对应唯一输入值一致，禁止跨通道串线
  - id: CK-TOPDOWN
    requirement: FC-TOPDOWN
    stimulus: 先驱动零个 fire，再驱动单通道 fire、双通道同拍 fire，以及包含和不包含 store 类通道的组合
    observation: 输入 fire 拍记录所有通道；下一拍采样 uopsIssued、uopsIssuedCnt；同拍采样 noStoreIssued
    comparison: 独立计数器由输入 valid && ready 计算：issued 为任一 fire 的下一拍 OR，count 为下一拍 fire 数量，noStoreIssued 按 store 通道集合计算
  - id: CK-RESET
    requirement: FC-RESET
    stimulus: 在空闲和在途事务期间施加复位，并在释放后送入新事务；复位有效沿和同步/异步驱动方式待合同确认
    observation: 复位期间与释放后采样 valid/ready、响应、取消、源数据和必要调试状态
    comparison: 当前无独立复位合同，暂不能定义通过判据；取得复位有效沿、状态清零范围和在途事务终态后才能完成比较
```
