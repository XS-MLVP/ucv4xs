
# DCacheEccCorrect 设计规格

## 本次 DUT 与版本

本工作区验证的 DUT 为香山（XiangShan）基线 `public-9b0eeb0a5` / `DefaultConfig` 下的 `DCacheEccCorrect` 叶模块，RTL 顶层名为 `DCacheEccCorrect`，输入文件为 `rtl/dcache_ecc_correct/DCacheEccCorrect.sv`（SHA-256 `f2d6f363cfeee1b930530b1511b94f79315cc5e40b65252a2c603d3093f19a85`）。基线信息登记在 `DCacheEccCorrect/inputs/provenance.json`（xiangshan commit `9b0eeb0a578200b0cff50e0f03f10d459adef1ab`，ucv4xs commit `e0673139cceded3643681e494429cb816cab0918`，发布包 `xiangshan-9b0eeb0a5-rtl`）。

模块无参数（RTL 中无 `parameter`），固定接口宽度为：4 路 36-bit tag 通道、32 路 16-bit data 通道，每路各带独立错误掩码输入。时钟 `clock` 与高有效复位 `reset` 仅用于 tag 通路的寄存器；data 通路为纯组合逻辑。

## 资料与合同状态

任务启动时提供的独立资料为 `DCacheEccCorrect/inputs/README.md`、`DCacheEccCorrect/inputs/provenance.json`、`DCacheEccCorrect/inputs/验证提示词.txt`、`rtl/dcache_ecc_correct/DCacheEccCorrect.sv` 以及 `DCacheEccCorrect/inputs/reference/` 下的设计/验证规格与测试平台说明。其中设计规格 `reference/docs/spec/design/dcache_ecc_correct.md` 和验证规格 `reference/docs/spec/verification/dcache_ecc_correct.md` 均为仅有 `TODO` 的草稿，未给出功能条款、复位语义或接口时序承诺。

因此本轮所有行为要求只能从 RTL 结构与端口推导，`basis` 标记为 `inferred`，并在 `next_action` 写明缺失的独立资料；在资料负责人补齐带版本号的设计/接口合同前，不得把本轮结论当作已确认硬件验收。已识别的待确认项：

- tag 通路的寄存器化、`io_tagEnable` 的捕获/保持语义以及输出组合 XOR 关系未在独立规格中定义。
- `reset` 为异步高有效（`always @(posedge clock or posedge reset)`），复位后 tag 与掩码寄存器清零；复位生效沿与在途捕获取消边界未在规格中定义。
- data 通路为纯组合 `io_data_i ^ io_dataErrorMask_i`，是否与时钟/复位/`io_tagEnable` 无关未在规格中定义。
- 错误掩码的语义（按位翻转纠错、是否应仅由 ECC 译码器产生、合法取值域）没有独立说明。

## 接口与观察精度

| 端口组 | 方向 | 位宽 | 语义 | 观察/驱动方式 |
|---|---|---|---|---|
| `clock` | 输入 | 1 | tag 寄存器采样时钟，上升沿有效 | 环境驱动 |
| `reset` | 输入 | 1 | 高有效异步复位，仅作用于 tag/tagErrorMask 寄存器 | 环境驱动 |
| `io_tag_0..3` | 输入 | 4×36 | 待纠错 tag 原始值 | 环境驱动 |
| `io_tagErrorMask_0..3` | 输入 | 4×36 | tag 错误掩码 | 环境驱动 |
| `io_tagEnable` | 输入 | 1 | tag 捕获使能 | 环境驱动 |
| `io_correctedTag_0..3` | 输出 | 4×36 | 纠错后 tag（寄存值与掩码 XOR） | 完整可观察 |
| `io_data_0..31` | 输入 | 32×16 | 待纠错 data 原始值 | 环境驱动 |
| `io_dataErrorMask_0..31` | 输入 | 32×16 | data 错误掩码 | 环境驱动 |
| `io_correctedData_0..31` | 输出 | 32×16 | 纠错后 data（输入与掩码 XOR） | 完整可观察 |

源码读写者核对：tag 寄存器写入位于 `DCacheEccCorrect.sv` 第 168–189 行 `always @(posedge clock or posedge reset)` 块，tag 输出读取位于第 227–230 行；data 通路写入与输出读取位于第 231–262 行。所有输出位宽与语义宽度一致（36-bit tag、16-bit data），未发现内部宽于端口的字段裁剪或未接线端口。消费者合同（上游提供原始值与掩码、下游消费纠错结果）未在独立资料中给出，相关责任边界保持 `inferred`。

| 观察项 | 语义宽度 | 实际导出 | 消费者需要 | 判断 | 关闭条件/承接 |
|---|---|---|---|---|---|
| `io_correctedTag_0..3` | 4×36 | 4×36 | 下游 tag 消费者 | 已完整导出 | 无需裁剪处理 |
| `io_correctedData_0..31` | 32×16 | 32×16 | 下游 data 消费者 | 已完整导出 | 无需裁剪处理 |

## 职责边界

- 本层职责：在给定 tag/data 原始值与错误掩码的前提下，输出逐位异或后的纠错值；tag 通路按 `io_tagEnable` 捕获并保持输入，data 通路组合输出。
- 本层不负责：ECC 编码/校验子译码、错误检测与上报、Cache 替换与流水线控制、掩码生成策略；这些由上游模块或消费者承担，本层只验证给定输入到输出的映射与 tag 状态行为。
- 所有 4 路 tag 与 32 路 data 通道应在同一拍独立工作，不假设通道间存在交叉影响；通道独立性由逐通道区分性输入验证。
- 复位只作用于 tag 寄存器；data 通路不因复位改变组合映射，该边界按 RTL 推导并作为待确认项保留。

## 行为要求

| 要求 ID | 行为摘要 | 前提 | 观察与时间关系 | 依据状态 |
|---|---|---|---|---|
| FC-DATA-XOR | 每路 data 输出 = 原始值 XOR 掩码，逐位、逐通道独立 | 任意 16-bit 合法输入；输入在比较窗口稳定 | 观察 `io_correctedData_i`，组合关系，输入稳定后立即成立，不依赖时钟沿/复位/使能 | inferred |
| FC-TAG-CORRECT | 每路 tag 输出 = 最近捕获的 tag XOR 最近捕获的掩码，逐位、逐通道独立 | `reset=0`，在 `io_tagEnable=1` 的时钟上升沿捕获 | 观察 `io_correctedTag_i`，捕获沿后组合输出新值 | inferred |
| FC-TAG-HOLD | `io_tagEnable=0` 时 tag/掩码寄存器保持不变，输出不受输入变化影响 | `reset=0`、`io_tagEnable=0`，跨越至少一个时钟上升沿 | 观察 `io_correctedTag_i` 跨沿前后保持 | inferred |
| FC-TAG-RESET | 高有效异步复位将 tag/掩码寄存器清零，输出为 0；撤销后保持 0 直到再次捕获 | 断言 `reset=1` | 观察 `io_correctedTag_i`，复位生效不依赖时钟沿；撤销后保持 | inferred |

## 主要风险

- 独立设计/验证规格缺失，全部行为要求为 `inferred`，存在 RTL 与真实设计意图不一致的风险。
- tag 通路带寄存器与异步复位，若只做组合检查会漏掉使能保持、异步复位与时钟沿捕获；若只做单拍检查会漏掉保持语义。
- 32 路 data 与 4 路 tag 的位宽、通道顺序、逐位异或可能发生漏接、错接或位宽裁剪；需要用逐通道可区分的 36-bit/16-bit 模式验证。
- 掩码取全 0、全 1、单比特边界及随机值时输出不同，需要覆盖边界与交叉。
- 组合与寄存路径的观察相位不同：data 在输入稳定后立即比较，tag 在上升沿捕获后比较，采样相位错误会产生假通过或假失败。

## 覆盖目标

- 功能覆盖：对本 DUT 所有有独立 `planned` 矩阵单元的检查点达到 100% 正式关联命中；所有合法功能 bin 与必要交叉均需由真实 DUT 运行采样。
- 原生覆盖：按工程默认阈值执行（行覆盖 99%、分支覆盖 99%、翻转覆盖 90%）；未命中零点必须逐项审阅，只有具备独立依据的非必验点可标 `optional`/`justified`，必验缺口保持 `gap` 并如实报告。
- 不得通过删除 bin、降低 `goal`、缩小交叉或扩大排除范围取得绿色结果；覆盖工具串行小范围调用。

## 退出条件与两种交付

交付分为两类，必须分别给出结论：

1. **流程交付（报告交付）**：输入盘点、设计规格、验证规格、静态审查、原生构建、环境与比较器、场景用例、全量回归、覆盖审阅与中文报告均完成，真实 FAIL/ERROR/XFAIL/UNCERTAIN 与覆盖缺口如实保留，规范缺失项单列待确认。达到该条件即可视为本轮验证流程完成。
2. **硬件验收**：所有 `active` 场景在真实 DUT 上执行并通过独立 oracle 比较，功能覆盖达标，原生覆盖审阅无未处置必验缺口，且所有待确认规格项已由资料负责人确认或明确不影响验收。当前因独立设计规格缺失，硬件验收结论必须保留待确认状态，不得以流程完成替代硬件通过。

## 来源复核

核对范围：`ut_project/results/input_inventory.json` 登记的 4 份文本资料与真实 RTL `rtl/dcache_ecc_correct/DCacheEccCorrect.sv`，对照设计规格中的 3 个功能组、4 条要求与 4 个检查点。原文逐行映射见 `docs/spec/verification/DCacheEccCorrect-line-map.md`。

核对结论：4 份文本资料分别为输入说明、设计草稿、验证草稿与测试平台生成说明，均未包含功能条款或独立判据，已逐行标为 `IGNORE`；因此行为分组、要求和检查点全部来自对 RTL 端口、寄存器写者/读者与组合赋值路径的推导，依据统一保持 `inferred`。双向核对确认：每条要求都有对应功能组和检查点，每个检查点的观察字段与实际导出端口一致，36-bit tag 与 16-bit data 无裁剪。未发现需求与检查点错链或遗漏的独立 RTL 承诺。

实际修正：本轮补充了来源复核说明与观察精度表；未修改已推导行为含义。待确认项保持原样：独立设计/接口规格缺失、复位语义、`io_tagEnable` 捕获/保持语义、data 通路纯组合属性及掩码合法域均需设计负责人确认。

## 结构化合同

```yaml
kind: design
dut: DCacheEccCorrect
behavior_groups:
  - id: FG-DATA
    behavior: 32 路 data 通道各自对原始值与错误掩码做逐位异或纠错，输出纯组合更新
    source: rtl/dcache_ecc_correct/DCacheEccCorrect.sv#L231-L262
    responsibility: 本层 DCacheEccCorrect 的 data 纠错通路；ECC 编码、错误检测与掩码生成由上游模块负责，不在本层验证范围
    requirements: [FC-DATA-XOR]
  - id: FG-TAG
    behavior: 4 路 tag 通道在 io_tagEnable 上升沿捕获 tag 与错误掩码寄存器，输出按位异或纠错；未使能时保持上一次捕获结果
    source: rtl/dcache_ecc_correct/DCacheEccCorrect.sv#L168-L189
    responsibility: 本层 DCacheEccCorrect 的 tag 纠错与捕获/保持通路；tag 上游数据来源与下游消费由相邻 Cache 模块负责
    requirements: [FC-TAG-CORRECT, FC-TAG-HOLD]
  - id: FG-RESET
    behavior: 高有效异步复位清零全部 tag 与 tagErrorMask 寄存器，输出归零并在撤销后保持到下次使能捕获
    source: rtl/dcache_ecc_correct/DCacheEccCorrect.sv#L168-L189
    responsibility: 本层 DCacheEccCorrect 的 tag 寄存器复位响应；全局复位产生与分布由上层系统负责
    requirements: [FC-TAG-RESET]
requirements:
  - id: FC-DATA-XOR
    statement: 对每个 data 通道 i∈[0,31]，输出 io_correctedData_i 按位等于 io_data_i XOR io_dataErrorMask_i，各通道相互独立
    precondition: 任意 16-bit io_data_i 与 io_dataErrorMask_i 合法；比较窗口内输入保持稳定
    observation: 输出端口 io_correctedData_0..31 的完整 16-bit 值
    timing: 组合关系，输入稳定后立即成立，不依赖 clock、reset 或 io_tagEnable
    source: rtl/dcache_ecc_correct/DCacheEccCorrect.sv#L231-L262
    basis: inferred
    next_action: 向设计负责人索取带版本号的 DCacheEccCorrect 功能/接口规格，确认 data 通路为纯组合逐位 XOR、掩码合法域及通道独立性
  - id: FC-TAG-CORRECT
    statement: 对每个 tag 通道 i∈[0,3]，输出 io_correctedTag_i 按位等于最近一次在 reset=0 且 io_tagEnable=1 的时钟上升沿捕获的 io_tag_i XOR io_tagErrorMask_i，各通道相互独立
    precondition: reset=0；在采样上升沿 io_tagEnable=1；36-bit 输入合法
    observation: 输出端口 io_correctedTag_0..3 的完整 36-bit 值
    timing: 捕获上升沿之后组合输出新捕获值；未捕获时保持先前值
    source: rtl/dcache_ecc_correct/DCacheEccCorrect.sv#L168-L189
    basis: inferred
    next_action: 向设计负责人索取带版本号的接口时序规格，确认 tag 寄存器捕获相位、io_tagEnable 语义与输出 XOR 关系
  - id: FC-TAG-HOLD
    statement: 当 reset=0 且 io_tagEnable=0 时，在时钟上升沿不更新 tag/tagErrorMask 寄存器，io_correctedTag_i 保持上一次捕获结果，不受输入变化影响
    precondition: reset=0；io_tagEnable=0；输入在观察窗口内可任意变化
    observation: 输出端口 io_correctedTag_0..3 跨至少一个时钟上升沿的前后值
    timing: 上升沿不更新，保持先前捕获值直至下一次使能捕获或复位
    source: rtl/dcache_ecc_correct/DCacheEccCorrect.sv#L179-L188
    basis: inferred
    next_action: 向设计负责人确认 io_tagEnable=0 的保持语义以及复位与使能同时有效时的优先级
  - id: FC-TAG-RESET
    statement: 高有效 reset 置高时，4 组 tag 与 tagErrorMask 寄存器异步清零，io_correctedTag_i 输出 0；reset 撤销后输出保持 0 直到下一次 io_tagEnable=1 的上升沿捕获
    precondition: reset 置高（可在任意时刻，不依赖 clock 上升沿）；复位期间 io_tagEnable 不改变清零结果
    observation: 输出端口 io_correctedTag_0..3 在复位断言后、下一时钟沿前及撤销后的值
    timing: 异步复位生效（posedge reset），撤销后保持至下一次使能捕获
    source: rtl/dcache_ecc_correct/DCacheEccCorrect.sv#L168-L189
    basis: inferred
    next_action: 向设计负责人确认 reset 极性、同步/异步属性、复位期间与撤销后的行为以及 io_tagEnable 与 reset 的优先级
checkpoints:
  - id: CK-DATA-XOR
    requirement: FC-DATA-XOR
    stimulus: 对 32 路 data 通道分别驱动可区分的 16-bit io_data 与 io_dataErrorMask（全 0、全 1、单比特边界、交替位与互补模式），并在不同 clock/reset/io_tagEnable 条件下保持输入稳定
    observation: 输入稳定后读取全部 32 个 io_correctedData_i 输出完整 16-bit 值
    comparison: 逐通道逐位与独立计算的 io_data_i XOR io_dataErrorMask_i 比较，并核对任一通道变化不影响其他通道输出
  - id: CK-TAG-CORRECT
    requirement: FC-TAG-CORRECT
    stimulus: 在 reset=0 且 io_tagEnable=1 的时钟上升沿，对 4 路 tag 分别驱动可区分的 36-bit io_tag 与 io_tagErrorMask（全 0、全 1、单比特边界、交替位与互补模式）
    observation: 捕获沿之后读取 4 个 io_correctedTag_i 完整 36-bit 值
    comparison: 逐通道逐位与独立计算的已捕获 tag XOR 已捕获掩码比较，并核对通道间无交叉影响
  - id: CK-TAG-HOLD
    requirement: FC-TAG-HOLD
    stimulus: 先使能捕获一组非零 tag/掩码，再置 io_tagEnable=0 并跨越至少一个时钟上升沿，同时改变 io_tag/io_tagErrorMask 输入
    observation: 跨越时钟上升沿前后读取 io_correctedTag_i 完整 36-bit 值
    comparison: 输出保持上一次捕获的纠错值，与后续输入变化无关
  - id: CK-TAG-RESET
    requirement: FC-TAG-RESET
    stimulus: 在 tag 寄存器存有非零值后于两个时钟上升沿之间断言 reset=1，再撤销 reset 并保持 io_tagEnable=0 跨越时钟沿
    observation: 复位断言后（下一时钟沿前）、撤销后读取 io_correctedTag_i 完整 36-bit 值
    comparison: 复位断言后输出立即为 0（不依赖时钟沿），撤销后保持 0 直到下一次使能捕获；与独立期望比较
```
