
# Arbiter3_StoreStageIO 设计规格

## 1. 本次 DUT、参数与版本

- **DUT 顶层**：`Arbiter3_StoreStageIO`，工作区源码 `Arbiter3_StoreStageIO/Arbiter3_StoreStageIO.sv`（138 行，SHA-256 `5c65300c88868fd00df4734c609b5ce93d2b14cd2d1817d6e0a214b943d73082`），由 CIRCT `firtool-1.162.0-param` 生成。
- **构建输入**：源目录 `filelist.f` 只列出 `Arbiter3_StoreStageIO.sv`。同目录 `NewStoreUnit.scala`（SHA-256 `c547b795...`）与 `MemBlock.scala`（SHA-256 `10024408...`）为上游设计上下文，不参与本次原生编译。
- **参数与版本**：模块无参数、无时钟、无复位，纯组合逻辑；单次组合求值即反映当前输入。上游实例化来自 `MemBlock.scala:87-97` 的 `arbiter` 封装（`chisel3.util.Arbiter`），在 `NewStoreUnit.scala:70-128` 以三个源 `unalignTail`、`scalarIssue`、`prefetchReq` 调用。
- **资料模式**：`derive`。`UTProject(action="inspect")` 返回 `documents: {}`，没有登记为独立来源的规格文档。源目录 `design__store-arbiter.md` 明确标注“验证侧整理、依据生成 RTL、未声明设计 owner 批准”，只作为候选分析，不构成 `confirmed` 独立依据；因此本规格中的行为要求均保持 `inferred` 或 `open`，待独立设计资料补齐后再确认。

## 2. 接口与可观察面

**时钟与复位**：模块没有时钟、复位、使能或状态端口；所有输出是当前输入的组合函数，没有跨拍记忆。

| 端口组 | 方向 | 位宽 / 字段 | 说明 |
|---|---|---|---|
| `io_in_0_valid` | 输入 | 1 | unalignTail 源有效；该源**没有 ready 输入或输出通路**，必须无条件接收 |
| `io_in_0_bits_*` | 输入 | 19 个字段：`accessType.instrType[2:0]`、`accessType.isCbo`、`accessType.isCboNoZero`、`uop.exceptionVec_19`、`uop.isRVC`、`uop.ftqPtr.flag`、`uop.ftqPtr.value[5:0]`、`uop.ftqOffset[4:0]`、`uop.fuOpType[11:0]`、`uop.robIdx.flag`、`uop.robIdx.value[7:0]`、`uop.robIdx.isFormer`、`uop.sqIdx.first_flag`、`uop.sqIdx.second_flag`、`uop.sqIdx.value[5:0]`、`vaddr[49:0]`、`fullva[63:0]`、`size[2:0]`、`mask[15:0]` | 没有 `ssid` 与 `storeSetHit` 输入端口 |
| `io_in_1_valid` | 输入 | 1 | scalarIssue 源有效 |
| `io_in_1_bits_*` | 输入 | 19 个字段：`accessType.isCbo`、`accessType.isCboNoZero`、`uop.isRVC`、`uop.ftqPtr.flag`、`uop.ftqPtr.value[5:0]`、`uop.ftqOffset[4:0]`、`uop.fuOpType[11:0]`、`uop.robIdx.flag`、`uop.robIdx.value[7:0]`、`uop.robIdx.isFormer`、`uop.sqIdx.first_flag`、`uop.sqIdx.second_flag`、`uop.sqIdx.value[5:0]`、`vaddr[49:0]`、`fullva[63:0]`、`size[2:0]`、`mask[15:0]`、`ssid[5:0]`、`storeSetHit` | 没有 `accessType.instrType` 与 `uop.exceptionVec_19` 输入端口 |
| `io_in_1_ready` | 输出 | 1 | scalarIssue 反压，等于 `~io_in_0_valid` |
| `io_out_valid` | 输出 | 1 | 等于 `io_in_0_valid | io_in_1_valid` |
| `io_out_bits_entrance` | 输出 | [3:0] | 入口编码：`4'h1`=unalignTail、`4'h8`=scalarIssue、`4'h2`=prefetch（只在 bubble 出现） |
| `io_out_bits_*` | 输出 | 21 个 payload 字段：`accessType.instrType[2:0]`、`accessType.isCbo`、`accessType.isCboNoZero`、`uop.exceptionVec_19`、`uop.isRVC`、`uop.ftqPtr.flag`、`uop.ftqPtr.value[5:0]`、`uop.ftqOffset[4:0]`、`uop.fuOpType[11:0]`、`uop.robIdx.flag`、`uop.robIdx.value[7:0]`、`uop.robIdx.isFormer`、`uop.sqIdx.first_flag`、`uop.sqIdx.second_flag`、`uop.sqIdx.value[5:0]`、`vaddr[49:0]`、`fullva[63:0]`、`size[2:0]`、`mask[15:0]`、`ssid[5:0]`、`storeSetHit` | 加 `io_out_valid` 与 `entrance` 共 23 个输出信号 |

- **输出侧无 ready**：输出没有 ready 输入，默认下游总能接收；本层不能证明父块 build/pipeline 的接收能力。
- **输入源 0（unalignTail）**：`io_in_0_valid` 与 19 个载荷字段，**没有 ready 输出**，必须无条件接收。
- **输入源 1（scalarIssue）**：`io_in_1_valid` 与 19 个载荷字段，并导出 `io_in_1_ready`。
- **生成 RTL 的实际裁剪**：第三源 `prefetchReq` 在父块被整源消除（无 `io_in_2_*` 端口），其常量载荷只剩在 `out.valid=0` 的 bubble 输出中（`entrance=4'h2`、`instrType=3'h4`、`size=3'h4`、`mask=16'hFFFF`、其余为 0）。`in_1` 的 `instrType` 在父块固定为 `InstrType.scalar`，在输出端体现为常量 `3'h1`；`in_1` 被选中时 `exceptionVec_19` 恒为 0；`in_0` 被选中时 `ssid` 与 `storeSetHit` 恒为 0。

## 3. 责任边界

| 行为族 | 本层 DUT 责任 | 出域 / 上层承接 |
|---|---|---|
| 两路固定优先级仲裁 | 在 `in_0` 与 `in_1` 之间按固定优先级选择，产生 `out_valid`、`in_1_ready` 与 `entrance` | 仲裁结果进入 S0 流水寄存器后的行为由父块 `StoreUnitS0` 承接 |
| 载荷逐字段选择与透传 | 选中源的全部输出字段逐字段透传；未选中源不得泄漏；`exceptionVec_19` 与 valid-gated 字段按 RTL 语义在未选中时为 0 | 消费者如何使用这些字段不在本层证明 |
| bubble 默认载荷 | `out.valid=0` 时输出固定的 prefetch 常量载荷（按生成 RTL 核对） | 架构上 bubble 载荷为 don't-care，是否属合同承诺待确认 |
| 第三源预取请求 | 生成的 DUT 端口不存在该源，仅通过 bubble 常量体现 | 预取请求的产生与源消除由父块/上游配置承接 |
| 背压与不可反压 | `in_0` 无反压通路、不可丢失；`in_1` 由 `ready=~in_0_valid` 反压 | `in_0` 在父块无法接收时是否被覆盖的后果由 `StoreUnitS0` 的 UT 承接 |
| S0 控制逻辑 | 不包含 kill、redirect/flush、TLB、trigger、对齐检查、流水寄存 | 由 `StoreUnitS0` / 父块验证承接 |

输入合法域（`inferred`）：两路 `valid` 可任意组合，允许同拍同时有效；`valid=0` 时载荷为 don't-care，但测试仍驱动确定值以检查“未选中不泄漏”。不存在“两路必须互斥”的约束。`in_0` 没有 ready 通路，其不可反压后果不属于本叶层功能点。

## 4. 观察精度与字段缺失（三向核对）

对照源码读写者、生成 RTL 端口与潜在消费者合同，保留以下观察精度缺口；不以端口现状替代需求。

| id | 字段 / 行为 | 语义宽度 | 实际观察端口 | 消费者需要 | 判断 | 关闭条件 | 承接 | 影响 |
|---|---|---|---|---|---|---|---|---|
| OBS-IN1-INSTRTYPE | `in_1.accessType.instrType` | 3 | 输出 `io_out_bits_accessType_instrType`，选中 in_1 时恒为 `3'h1`；in_1 无对应输入端口 | 未知，需消费者合同确认 | 未证明（open） | 消费者/父块合同确认 scalarIssue 的 instrType 恒为 scalar 且符合预期 | 父块 `StoreUnitS0` / 消费者 | 不能声称已证明 in_1 的 instrType 来自真实输入 |
| OBS-IN1-EXCV19 | `in_1.uop.exceptionVec_19` | 1 | 输出 `io_out_bits_uop_exceptionVec_19` 只来自 `in_0`，选中 in_1 时恒为 0；in_1 无对应输入端口 | 未知，需消费者合同确认 | 未证明（open） | 消费者合同确认 in_1 路径无需该异常位或由父块提供 | 父块 / 消费者 | 不能把“0”当作已确认的异常语义 |
| OBS-IN0-SSID-SET | `in_0` 的 `ssid` / `storeSetHit` | 6 / 1 | `io_out_bits_ssid` 与 `io_out_bits_storeSetHit` 在选中 in_0 时恒为 0；in_0 无对应输入端口 | `NewStoreUnit.scala:507-511` 的 S1 `updateLFST` 读取这两个字段，是否包含 unalignTail 需确认 | 未证明（open） | 消费者合同确认 unalignTail 路径不需真实 ssid/storeSetHit | 父块 `StoreUnitS0` / S1 | 不能声称 in_0 路径携带真实 store-set 信息 |
| OBS-NO-OUT-READY | 下游接收 / 反压 | — | 无 `io_out_ready`、无 `io_in_0_ready` | 父块流水寄存器接收 | 上层承接 | 在 `StoreUnitS0` 层验证 | 父块 `StoreUnitS0` | 本层无法证明下游背压与 in_0 不丢失 |
| OBS-PREFETCH-ELIM | 第三源 prefetchReq | — | 无 `io_in_2_*` 端口，仅 bubble 常量 | 父块配置消除 | 上层承接 / 候选分析 | 父块集成合同确认该配置下源码消除符合预期 | 父块/上游配置 | 不能在本层验证真实 prefetch 请求 |

## 5. 主要风险与待确认项

1. **独立依据缺失**：仅有生成 RTL 与验证侧整理文档，`confirmed` 来源为空；优先级、bubble 常量、字段 gating 规则都只是实现推断，不能冒充设计 owner 确认。
2. **观察精度 / 字段缺失**：`in_1` 端口没有 `accessType.instrType` 与 `uop.exceptionVec_19` 输入，输出用常量 `3'h1` / `0` 合成；`in_0` 端口没有 `ssid` / `storeSetHit` 输入，输出用 0 合成；消费者是否需要这些真实字段属于观察精度缺口，需要独立消费者合同确认。
3. **bubble 载荷过约束风险**：架构上 bubble 载荷为 don't-care，但生成 RTL 给出确定常量；把它当合同检查可能随生成方式变化而误报，需注明来源是生成实现而非独立合同。
4. **字段级 gating 语义**：`isCbo`、`isCboNoZero`、`isRVC`、`ftqPtr.flag`、`robIdx.flag/isFormer`、`sqIdx.first/second_flag`、`exceptionVec_19`、`storeSetHit` 在 RTL 中为 `valid & bits` 形式，与纯 mux 语义不同，必须逐字段核对且不能被单路用例掩盖。
5. **端口与 Scala 意图不一致**：源码是 3 源仲裁，生成 DUT 只有 2 个输入源；测试必须按实际端口建模，不能凭 Scala 想象第三源或 `in_0` 的 ready。
6. **无 ready 的输出**：输出 no backpressure，本层不能证明父块接收能力；不可反压后果留给父块。
7. **覆盖零点**：`instrType`（常量 `3'h1`/`3'h4`）、bubble 常量、`in_1` 不存在的字段等可能造成不可达 branch/toggle 点，必须逐点用独立依据分类，不能整文件豁免。

## 6. 覆盖目标

- **功能覆盖（声明 bin 目标 100%）**：两路 `valid` 的 4 种组合；`entrance` 可达的 `0x1`、`0x8` 与 bubble `0x2`；每路独立透传时 21 个输出 payload 字段的字段级保真；未被选中源随机载荷翻转不泄漏；`exceptionVec_19` 与 valid-gated 字段的 gating；合法随机两路独立 Bernoulli 激励下的连续求值。
- **原生覆盖**：行覆盖以可达行 100% 为目标；branch/toggle 零点逐项按独立依据分类为 `gap` / `justified` / `optional`，不默认要求全部 100%，也不通过删 bin、降低 goal、缩小交叉或扩大排除取得绿色结果。
- **自检与负对照**：参考模型、checker、输入校验需有区分性自检（错误算法/被篡改 expected/非法输入应失败），自检不计硬件功能通过。

## 7. 交付与退出条件

本任务区分两类交付，不得混同：

**交付 A：硬件通过型交付（必须硬件通过）**

- 全部 `active` 场景在真实原生 DUT 上执行，所有 `planned` 检查单元均由 `ut_check` 实际比较并通过；
- 存在独立、已确认的预期来源（oracle），或所有 `inferred` 项已由独立设计资料确认；
- 无未归因的 FAIL、ERROR、INCOMPLETE 或设施错误；真实 RTL 失败保留 FAIL 并归因，不得用删断言、放宽判据或 waiver 消除；
- 功能覆盖达到第 6 节目标；原生覆盖已采集且全部零点逐项处置，无未处理的必验缺口；
- 运行回执、原生构建、覆盖产物和源码/版本/种子绑定完整，结论可复现；
- 残余项全部有承接方、影响与关闭条件，且不阻塞必验要求。

当前资料模式为 `derive`、无独立规格，因此交付 A 现在**不成立**；在所有 `inferred` 要求获得独立确认前不得声明硬件通过。

**交付 B：如实披露未完成范围的报告型交付**

- 允许在独立依据缺失时采用；必须明确标注所有 `inferred` / `open` 要求及其 `next_action`，不得写成硬件通过；
- 在真实 DUT 上执行已实现的全部场景并保留真实结果（含任何 FAIL），给出本轮测过的用例、通过/失败数量、未测项；
- 给出实际覆盖计数与逐项缺口分类，说明哪些是缺要求、缺用例、缺观察或有依据的不适用；
- 列出未验证范围、残余风险和所需补充资料（尤其是独立设计合同/设计 owner 确认）。

## 8. 依据与待补资料

- **工作区可用实现来源**：`Arbiter3_StoreStageIO/Arbiter3_StoreStageIO.sv`（本 DUT）、`Arbiter3_StoreStageIO/NewStoreUnit.scala`（`:70-128` 三源与优先级注释）、`Arbiter3_StoreStageIO/MemBlock.scala`（`:87-97` `arbiter` 封装）。
- **候选分析（非独立确认）**：`Arbiter3_StoreStageIO/design__store-arbiter.md`，验证侧按生成 RTL 整理，未获设计 owner 批准；`verification__README.md` 与 `design__README.md` 为工程级索引/说明，同样不构成本 DUT 的逐条设计要求。
- **待补资料与 `next_action`**：请提供并登记（`runtime_options.ut_documents`，重启后重新 `UTProject(action="inspect")`）独立的设计合同或设计 owner 确认，至少覆盖：两路优先级与 `in_1_ready` 语义；bubble 默认载荷是否属于合同；`in_1` 的 `accessType.instrType=3'h1` 与 `exceptionVec_19=0` 是否符合消费者预期；`in_0` 的 `ssid/storeSetHit=0` 是否符合消费者预期；valid-gated 字段在未选中源时必须为 0；`in_0` 无 ready 的责任归属。补齐前相关要求保持 `inferred` / `open`。

## 9. 结构化设计要求

```yaml
kind: design
dut: Arbiter3_StoreStageIO
behavior_groups:
  - id: FG-ARBITRATION
    behavior: "在无时钟无复位的组合求值中，按固定优先级在 in_0（unalignTail）与 in_1（scalarIssue）之间选择，产生 out_valid、in_1_ready 与 entrance；in_0 优先且不可反压，in_1 在 in_0 有效时被反压。"
    source: "Arbiter3_StoreStageIO/Arbiter3_StoreStageIO.sv#L69-L71; Arbiter3_StoreStageIO/NewStoreUnit.scala#L63-L78,L127-L128; Arbiter3_StoreStageIO/design__store-arbiter.md#1"
    responsibility: "本层 DUT 完成两路组合选择；仲裁结果进入父块 StoreUnitS0 后的 kill、TLB、对齐检查与流水寄存由父块承接。"
    requirements: [R-PRIORITY, R-READY-BACKPRESSURE]
  - id: FG-PAYLOAD
    behavior: "被选中源的 21 个输出 payload 字段逐字段透传；未选中源不得泄漏；in_1 缺少输入的 instrType 与 exceptionVec_19 以常量 3'h1 与 0 合成，valid-gated 字段在未选中时为 0。"
    source: "Arbiter3_StoreStageIO/Arbiter3_StoreStageIO.sv#L72-L136; Arbiter3_StoreStageIO/NewStoreUnit.scala#L85-L126"
    responsibility: "本层 DUT 负责选择与透传；消费者是否需要 in_1 缺失字段、in_0 缺少的 ssid/storeSetHit 及 valid-gated 语义由父块/消费者合同承接。"
    requirements: [R-PASSTHROUGH-IN0, R-PASSTHROUGH-IN1, R-ISOLATION-GATED, R-OBS-IN1-FIELDS]
  - id: FG-BUBBLE
    behavior: "两路 valid 均为 0 时 out_valid=0，输出固定的 prefetch bubble 常量载荷且 in_1_ready=1。"
    source: "Arbiter3_StoreStageIO/Arbiter3_StoreStageIO.sv#L69-L136; Arbiter3_StoreStageIO/design__store-arbiter.md#2"
    responsibility: "bubble 载荷在架构上可能为 don't-care，是否属于合同承诺交由设计 owner/父块合同确认；第三源 prefetch 的源消除由父块配置承接。"
    requirements: [R-BUBBLE]
  - id: FG-TIMING
    behavior: "纯组合模块，无时钟、无复位、无状态；每次组合求值仅取决于当前输入。"
    source: "Arbiter3_StoreStageIO/Arbiter3_StoreStageIO.sv#L2-L67; ut_project/results/input_inventory.json"
    responsibility: "本层只承担组合函数；时序、复位取消与背压/流水责任由父块 StoreUnitS0 承接。"
    requirements: [R-COMB-NO-STATE]
requirements:
  - id: R-PRIORITY
    statement: "两路 valid 同拍有效时选择 in_0（entrance=4'h1）；仅 in_1 有效时选择 in_1（entrance=4'h8）；两路均无效时 out_valid=0（entrance=4'h2 bubble）；out_valid 等于两路 valid 的逻辑或。"
    precondition: "纯组合求值；in_0_valid 与 in_1_valid 可任意组合（允许同拍同时为 1），两路载荷在求和拍有效；无时钟、无复位。"
    observation: "在组合稳定后读取 io_out_valid、io_out_bits_entrance 与 io_out_bits 全部 21 个 payload 字段。"
    timing: "单次组合求值即成立，无时钟拍延迟；跨拍寄存与握手时刻不在本层。"
    source: "Arbiter3_StoreStageIO/Arbiter3_StoreStageIO.sv#L69-L73; Arbiter3_StoreStageIO/NewStoreUnit.scala#L63-L78,L127-L128"
    basis: inferred
    next_action: "由设计 owner 或父块接口合同确认两路固定优先级与 entrance 编码（0x1/0x8/0x2）；提供独立资料并重启任务后用 UTProject inspect 复核。"
  - id: R-READY-BACKPRESSURE
    statement: "io_in_1_ready 等于 ~io_in_0_valid，与 io_in_1_valid 无关；in_0 无 ready 输出，在任何 in_1 状态下都不得被阻塞或丢弃（in_0_valid=1 时 out_valid=1 且 entrance=4'h1）。"
    precondition: "任意合法 valid 组合；in_0 与 in_1 载荷可同时驱动不同值。"
    observation: "io_in_1_ready、io_out_valid 与 io_out_bits_entrance；父块对 in_0 覆盖后果另 checkout。"
    timing: "组合同拍。"
    source: "Arbiter3_StoreStageIO/Arbiter3_StoreStageIO.sv#L23,L69-L71; Arbiter3_StoreStageIO/NewStoreUnit.scala#L82,L91"
    basis: inferred
    next_action: "确认 in_0（unalignTail）不可反压协议与 in_1 反压语义；in_0 在下游不可接收时的后果由 StoreUnitS0 层合同确认。"
  - id: R-PASSTHROUGH-IN0
    statement: "in_0_valid=1 时（无论 in_1_valid 为 0 或 1），out 的 21 个 payload 字段逐一等于 in_0 对应输入字段；其中 io_out_bits_ssid 与 io_out_bits_storeSetHit 为 0（in_0 无这两个输入端口），io_out_bits_accessType_instrType 等于 in_0 的 3 位输入，io_out_bits_uop_exceptionVec_19 等于 in_0 的 exceptionVec_19 输入。"
    precondition: "in_0_valid=1；in_1_valid 任意且载荷可不同以检查未选中源隔离。"
    observation: "io_out_valid、io_out_bits_entrance=4'h1 及全部 21 个 payload 输出字段。"
    timing: "组合同拍。"
    source: "Arbiter3_StoreStageIO/Arbiter3_StoreStageIO.sv#L71-L136"
    basis: inferred
    next_action: "确认 in_0 各字段透传及 in_0 缺少 ssid/storeSetHit 时输出 0 符合父块/消费者合同。"
  - id: R-PASSTHROUGH-IN1
    statement: "in_0_valid=0 且 in_1_valid=1 时，out 的 21 个 payload 字段逐字段等于 in_1 对应输入（含 ssid 与 storeSetHit）；其中 io_out_bits_accessType_instrType 固定为 3'h1（in_1 无该输入端口），io_out_bits_uop_exceptionVec_19 固定为 0（in_1 无该输入端口）。"
    precondition: "in_0_valid=0；in_1_valid=1；in_1 载荷驱动可区分非零值。"
    observation: "io_out_valid、io_out_bits_entrance=4'h8 及全部 21 个 payload 输出字段。"
    timing: "组合同拍。"
    source: "Arbiter3_StoreStageIO/Arbiter3_StoreStageIO.sv#L72-L136; Arbiter3_StoreStageIO/NewStoreUnit.scala#L93,L96,L106-L107"
    basis: inferred
    next_action: "由消费者合同确认 in_1 的 instrType 常量 3'h1 与 exceptionVec_19 常量 0 语义。"
  - id: R-ISOLATION-GATED
    statement: "未被选中源的载荷不得影响输出；以下字段在 RTL 中为 valid-gated 形式，当对应源未被选中（或该源 valid=0）时输出必须为 0，并在该源被选中时等于源值：accessType.isCbo、isCboNoZero、uop.isRVC、ftqPtr.flag、robIdx.flag、robIdx.isFormer、sqIdx.first_flag、sqIdx.second_flag、uop.exceptionVec_19（仅来自 in_0）、ssid/storeSetHit（仅来自 in_1）。"
    precondition: "任意合法 valid 组合；未选中源载荷可在 don't-care 域内取确定值与翻转值。"
    observation: "io_out_valid、entrance 与 21 个 payload 字段；重点核对 gated 字段在未选中时为 0。"
    timing: "组合同拍。"
    source: "Arbiter3_StoreStageIO/Arbiter3_StoreStageIO.sv#L72-L136"
    basis: inferred
    next_action: "确认 valid-gated 字段未选中为 0 是架构合同还是生成实现细节。"
  - id: R-BUBBLE
    statement: "in_0_valid=0 且 in_1_valid=0 时，io_out_valid=0、io_in_1_ready=1，输出固定 bubble 载荷：entrance=4'h2、accessType_instrType=3'h4、size=3'h4、mask=16'hFFFF，其余 payload 字段均为 0。"
    precondition: "两路 valid 均为 0；两路载荷在 don't-care 域内可取非默认值。"
    observation: "io_out_valid、io_in_1_ready 与全部输出字段。"
    timing: "组合同拍。"
    source: "Arbiter3_StoreStageIO/Arbiter3_StoreStageIO.sv#L69-L136; Arbiter3_StoreStageIO/design__store-arbiter.md#2"
    basis: open
    next_action: "向设计 owner 确认 bubble 载荷是否为合同承诺；架构上 don't-care 时该检查仅约束生成实现，确认前不作为已确认的架构要求。"
  - id: R-COMB-NO-STATE
    statement: "模块无时钟、无复位、无时序状态；任一时刻输出仅是当前输入组合函数，相同输入重复求值结果一致，输入变化后输出立即跟随且不残留历史。"
    precondition: "任意输入序列逐次组合求值。"
    observation: "模块端口清单无 clk/rst；多次求值输出与当前输入快照一致。"
    timing: "单次组合求值内成立（0 拍）。"
    source: "Arbiter3_StoreStageIO/Arbiter3_StoreStageIO.sv#L2-L67; ut_project/results/input_inventory.json"
    basis: inferred
    next_action: "结合父块集成合同确认无时钟/复位及无状态语义。"
  - id: R-OBS-IN1-FIELDS
    statement: "in_1（scalarIssue）在生成 DUT 中没有 accessType.instrType 与 uop.exceptionVec_19 输入端口，输出以常量 3'h1 与 0 合成；in_0（unalignTail）没有 ssid 与 storeSetHit 输入端口，选中 in_0 时对应输出为 0。消费者是否需要这些字段以及常量值是否正确尚未由独立消费者合同证明，不能把要求缩小到现有端口。"
    precondition: "真实生成 RTL 端口清单；独立消费者合同未提供。"
    observation: "输入端口清单与对应输出字段；消费者侧读写位置见 NewStoreUnit.scala#L507-L511 等，但需独立消费者合同确认。"
    timing: "组合同拍（常量合成）。"
    source: "Arbiter3_StoreStageIO/Arbiter3_StoreStageIO.sv#L2-L66,L72-L136; Arbiter3_StoreStageIO/NewStoreUnit.scala#L85-L126,L507-L511; Arbiter3_StoreStageIO/design__store-arbiter.md#2"
    basis: open
    next_action: "取得消费者/父块接口合同确认 in_1 的 instrType/exceptionVec_19 常量与 in_0 的 ssid/storeSetHit 置 0 语义；若消费者需要真实字段，记录导出点需求并由设计 owner 决定，不修改 RTL。"
checkpoints:
  - id: CK-PRIORITY
    requirement: R-PRIORITY
    stimulus: "驱动 in_0_valid/in_1_valid 的 4 种组合，两路 21 组载荷使用互不相等的可区分值。"
    observation: "每次组合求值后取 out_valid、entrance 与 21 个 payload 输出快照。"
    comparison: "与独立优先级参考模型按 valid 真值表及 entrance 编码比较，重点同拍有效时结果完整来自 in_0，且两路均无效时 out_valid=0。"
    completion: "全部 4 种 valid 组合各完成一次组合稳定后采样与比较，out_valid 与 entrance 无差异才算完成；单次求值即判定，不存在响应丢失窗口。"
  - id: CK-READY
    requirement: R-READY-BACKPRESSURE
    stimulus: "遍历 4 种 valid 组合并改变 in_1 载荷。"
    observation: "取 in_1_ready、out_valid、entrance。"
    comparison: "与独立模型 in_1_ready=~in_0_valid、in_0_valid=>out_valid=1/entrance=0x1 比较，记录反压与无条件接收。"
    completion: "4 种 valid 组合下 in_1_ready 与 out_valid/entrance 均比较完毕；in_0_valid=1 时每拍均被接受，无阻塞或丢弃才算完成。"
  - id: CK-IN0-PASS
    requirement: R-PASSTHROUGH-IN0
    stimulus: "in_0_valid=1 且 in_1_valid=0/1，in_0 字段取非零可区分值，in_1 字段取不同值。"
    observation: "取 entrance 与全部 21 个输出字段。"
    comparison: "与独立输入快照逐字段比较，ssid/storeSetHit 期望 0；并用 in_1 载荷翻转作隔离控制。"
    completion: "in_0_valid=1 且 in_1_valid 为 0/1 两种情形、in_1 载荷翻转前后均完成 21 字段比较；同输入重复求值结果一致才算完成。"
  - id: CK-IN1-PASS
    requirement: R-PASSTHROUGH-IN1
    stimulus: "in_0_valid=0、in_1_valid=1，in_1 各字段取非零可区分值且翻转。"
    observation: "取 entrance 与全部 21 个输出字段。"
    comparison: "与独立输入快照逐字段比较，并单独核对 instrType=3'h1 与 exceptionVec_19=0 的合成常量。"
    completion: "in_0_valid=0/in_1_valid=1 下 in_1 各字段非零与翻转样本均完成 21 字段比较，合成常量核对完毕才算完成。"
  - id: CK-ISOLATION
    requirement: R-ISOLATION-GATED
    stimulus: "选中一路时对未选中源的有效/载荷位做单比特及多比特翻转，配对保持选中源不变。"
    observation: "取 out_valid、entrance、全部 21 个输出字段。"
    comparison: "成对比较翻转前后输出必须相等，且 gated 字段在未选中源场景为 0；与独立隔离模型比较。"
    completion: "每路被选中时对未选中源逐 gated 字段翻转的成对比较全部完成，且 gated 字段为 0 的检查覆盖所有列出的字段才算完成。"
  - id: CK-BUBBLE
    requirement: R-BUBBLE
    stimulus: "in_0_valid=in_1_valid=0，两路载荷取非默认确定值。"
    observation: "取 out_valid、in_1_ready 与全部输出字段。"
    comparison: "与独立 bubble 常量表逐字段比较，结果标注为生成 RTL 候选语义（open）而非已确认架构义务。"
    completion: "两路 valid 均为 0 且载荷取非默认值时完成一次全字段比较；在合同确认前保持 open，不作为已确认架构义务通过。"
  - id: CK-COMB
    requirement: R-COMB-NO-STATE
    stimulus: "连续多次改变输入并在相同/交替组合间重复求值。"
    observation: "每次求值后的全部输出。"
    comparison: "与无状态组合参考模型逐次比较，并核对相同输入重复结果一致、无历史残留。"
    completion: "覆盖输入交替、相同重复与载荷变化序列后，每次求值均与当前输入快照一致且无历史残留才算完成。"
  - id: CK-OBS-FIELDS
    requirement: R-OBS-IN1-FIELDS
    stimulus: "选中 in_1 与选中 in_0 的定向输入，覆盖相关字段的 0/1 与全组合。"
    observation: "核对端口清单缺失字段及输出常量值（in_1 的 instrType/exceptionVec_19，in_0 的 ssid/storeSetHit）。"
    comparison: "记录实际观察并与端口/源码清单对账；在消费者合同确认前保持 open，不得把常量观察当作已确认需求通过。"
    completion: "in_1 的 instrType/exceptionVec_19 与 in_0 的 ssid/storeSetHit 在选中对应源时均完成观察与端口清单对账；消费者合同确认前保持 open。"
```


## 10. 规格一致性复核记录（3.4.2）

- **核对范围**：生成 RTL `Arbiter3_StoreStageIO/Arbiter3_StoreStageIO.sv`（138 行）、候选分析 `Arbiter3_StoreStageIO/design__store-arbiter.md`、上游上下文 `NewStoreUnit.scala`/`MemBlock.scala` 与 `ut_project/results/input_inventory.json`。本次盘点 `documents: {}`，没有可逐行映射的独立文本资料，因此未生成 line map，也不补造逐行映射；3.4.1 按无文本资料处理。
- **逐项核对**：4 个 FG（FG-ARBITRATION、FG-PAYLOAD、FG-BUBBLE、FG-TIMING）覆盖全部 8 条 FC 且每条 FC 只归一组；8 条 FC 均有唯一对应 CK，无遗漏或错链。对照 RTL 逐条复核：优先级/valid/entrance（L69-L71）、`in_1_ready=~in_0_valid`（L69）、in_0/in_1 透传与缺端口合成（L72-L136）、valid-gated 字段列表（L74-L136）、bubble 常量（L73、L131、L133 及其余 0）、无时钟/复位端口（L2-L67），语义一致。
- **实际修正**：3.3 为 8 个 CK 补充了 `completion` 完成义务；复核确认候选分析第 78 行“22 个已实现 payload 字段”与真实端口不符，规格以 RTL 实际 21 个 payload 字段 + `entrance` + `out_valid` 共 23 个输出信号为准。其余分组、要求和检查点引用无需修改。
- **待确认项**：全部 8 条 FC 仍为 `inferred` / `open`（R-BUBBLE、R-OBS-IN1-FIELDS 为 open，其余 6 条为 inferred），各自 `next_action` 保持有效；独立设计合同/消费者确认到位前不得声明硬件通过。
