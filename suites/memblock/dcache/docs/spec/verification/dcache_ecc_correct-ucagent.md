
# DCacheEccCorrect 验证规格

## 范围与假设

本规格针对设计规格 `docs/spec/design/DCacheEccCorrect.md` 中 4 条行为要求（FC-DATA-XOR、FC-TAG-CORRECT、FC-TAG-HOLD、FC-TAG-RESET）建立场景与结果矩阵。所有要求依据为 `inferred`（独立规格缺失），独立预期由 Python 参考模型从输入值与输入历史直接计算，不读取 DUT 内部状态或输出。

合法输入假设：32 路 data 各为任意 16-bit 值，4 路 tag 各为任意 36-bit 值，对应错误掩码为同宽任意值；时钟为自由运行方波；`reset` 高有效、可异步断言；`io_tagEnable` 为单比特控制。上游 ECC 编码/校验子译码与下游消费策略不在本层范围。

## 行为划分与结果域

| 类/组合 ID | 合法前提与历史 | 合并/拆分依据 | 正确/错误差异 | 断言/nodeid | 状态 |
|---|---|---|---|---|---|
| S-DATA-XOR | reset 任意、tagEnable 任意；32 路 data/mask 驱动后可区分模式并保持稳定 | 32 路共享同一组合 XOR 语义，按掩码模式（0、全 1、单比特边界、交替/随机）拆分结果域 | 正确为 data^mask；错误可能表现为漏通道、位宽裁剪、错接或受控制信号影响 | 后续 tests 中 M-DATA-* 的 ut_check | active（待实现） |
| S-TAG-CAPTURE | reset=0；在 io_tagEnable=1 的上升沿采样 4 路 36-bit tag/mask | tag 为寄存路径，首次捕获与再次捕获更新分结果域 | 正确为已捕获 tag^mask；错误可能表现为组合直通、错位或捕获旧值 | 后续 tests 中 M-TAG-CAPTURE/M-TAG-UPDATE 的 ut_check | active（待实现） |
| S-TAG-HOLD | 先使能捕获非零，再令 io_tagEnable=0 跨上升沿并改变输入 | 保持语义独立于捕获；仅在未使能历史下成立 | 正确输出保持旧值；错误可能随输入变化或清零 | 后续 tests 中 M-TAG-HOLD 的 ut_check | active（待实现） |
| S-TAG-RESET | 捕获非零后于两个上升沿之间断言 reset=1，再撤销并保持 tagEnable=0 跨沿 | 异步断言、撤销保持、复位后再捕获为三个独立结果域 | 正确为断言后立即归零并保持；错误可能延迟到时钟沿、撤销后回弹或无法再捕获 | 后续 tests 中 M-TAG-RESET-* 的 ut_check | active（待实现） |

## 独立预期来源

| 要求 | 独立 oracle | 适用范围 | 不适用/残余 |
|---|---|---|---|
| FC-DATA-XOR | Python 逐通道 `input_data ^ input_mask` 计算 | 任意 16-bit 输入与掩码 | 未确认规格是否限定掩码合法域；当前按全 16-bit 输入验证 |
| FC-TAG-CORRECT | 独立历史模型记录最近一次 reset=0 且 tagEnable=1 上升沿的输入，再计算 `tag ^ mask` | 4 路 36-bit tag 捕获与更新 | 复位/使能同时有效优先级待确认 |
| FC-TAG-HOLD | 同一历史模型在未使能时保持上次捕获值 | 未使能跨时钟沿 | 未使能期间输入任意变化属合法刺激 |
| FC-TAG-RESET | 独立模型规定复位断言后捕获历史清零，撤销后保持清零直到再捕获 | 异步断言、撤销与再捕获 | reset 同步/异步属性依据 RTL 推断，待设计确认 |

## 场景

| 场景 ID | 要求 | 合法刺激（硬件事务） | 独立 expected | 观察点与相位 | completion |
|---|---|---|---|---|---|
| S-DATA-XOR | FC-DATA-XOR | 复位后驱动 32 路 `io_data_*` 与 `io_dataErrorMask_*` 为可区分模式（全 0、全 1、单比特 0/15 位、交替、互补、随机），输入稳定后读取；并分别在 reset/tagEnable 变化时保持输入 | 每路 `io_correctedData_i == io_data_i ^ io_dataErrorMask_i`，逐位、逐通道独立，且不受 clock/reset/tagEnable 影响 | 输出端口 `io_correctedData_0..31`，输入稳定后的组合稳定相位采样 | 全部 32 路在全部模式与条件下完成比较，无未比较通道 |
| S-TAG-CAPTURE | FC-TAG-CORRECT | reset=0，驱动 4 路 `io_tag_*`/`io_tagErrorMask_*` 为可区分 36-bit 模式，在 `io_tagEnable=1` 的时钟上升沿捕获并读取；再次改变输入并在下一个使能沿捕获 | 捕获后 `io_correctedTag_i == captured_tag_i ^ captured_mask_i`，逐位、逐通道独立 | 输出端口 `io_correctedTag_0..3`，捕获上升沿之后采样 | 首次捕获与更新捕获均在 4 路完成比较 |
| S-TAG-HOLD | FC-TAG-HOLD | 先使能捕获一组非零值，再令 `io_tagEnable=0`，跨越至少一个时钟上升沿并改变 `io_tag_*`/`io_tagErrorMask_*` 输入 | 输出保持上一次捕获的纠错值，与后续输入变化无关 | 输出端口 `io_correctedTag_0..3`，上升沿前后各采样一次 | 跨沿前后 4 路保持比较完成，且无额外更新 |
| S-TAG-RESET | FC-TAG-RESET | 捕获非零值后，在两个时钟上升沿之间断言 `reset=1` 并在下一沿前读取；撤销 reset 且保持 `io_tagEnable=0` 跨沿读取；随后使能再次捕获 | 复位断言后输出立即为 0（不依赖时钟沿）；撤销后保持 0；再捕获恢复新纠错值 | 输出端口 `io_correctedTag_0..3`，复位断言后下一沿前、撤销后、再捕获沿后 | 异步断言、撤销保持与再捕获三个阶段均完成 4 路比较 |

## 行为矩阵

| 矩阵 ID | 场景 | 检查点 | 结果域 | 状态 |
|---|---|---|---|---|
| M-DATA-ZERO | S-DATA-XOR | CK-DATA-XOR | 掩码全 0 时输出等于原始值 | planned |
| M-DATA-ALLONES | S-DATA-XOR | CK-DATA-XOR | 掩码全 1 时输出为逐位取反 | planned |
| M-DATA-BOUNDARY | S-DATA-XOR | CK-DATA-XOR | 单比特边界掩码（bit0/bit15）逐位翻转 | planned |
| M-DATA-ALL-LANES | S-DATA-XOR | CK-DATA-XOR | 32 路可区分模式逐通道独立 | planned |
| M-DATA-CTRL-INDEPENDENT | S-DATA-XOR | CK-DATA-XOR | data 输出不受 clock/reset/tagEnable 影响 | planned |
| M-TAG-CAPTURE | S-TAG-CAPTURE | CK-TAG-CORRECT | 使能沿捕获并输出 tag XOR mask | planned |
| M-TAG-UPDATE | S-TAG-CAPTURE | CK-TAG-CORRECT | 再次使能沿更新为新的捕获值 | planned |
| M-TAG-HOLD | S-TAG-HOLD | CK-TAG-HOLD | 未使能跨沿保持上次捕获值 | planned |
| M-TAG-RESET-ASYNC | S-TAG-RESET | CK-TAG-RESET | 复位断言后在下一时钟沿前输出归零 | planned |
| M-TAG-RESET-DEASSERT | S-TAG-RESET | CK-TAG-RESET | 复位撤销后保持 0 直至再次捕获 | planned |
| M-TAG-RESET-RECOVER | S-TAG-RESET | CK-TAG-RESET | 复位后再次使能捕获恢复正确输出 | planned |

## 覆盖与完成条件

功能覆盖组需覆盖 data 掩码模式（zero/allones/single-bit/alternating/random）、tag 捕获/更新/保持/复位阶段以及通道边界；每个 planned 矩阵单元必须由真实 DUT 运行的 `ut_check` 按矩阵 ID 比较，并在 `docs/reviews/` 引用同轮 run/nodeid 记录结果。

完成条件：4 个 active 场景在真实 DUT 上全部执行且每个 planned 单元完成比较；功能覆盖目标 100%；原生覆盖按默认阈值审阅，必验缺口保持 gap；未确认规格项单列并在硬件验收结论中保持待确认。未运行前不得填写 PASS。

```yaml
kind: verification
dut: DCacheEccCorrect
scenarios:
  - id: S-DATA-XOR
    requirement: FC-DATA-XOR
    stimulus: 复位后对 32 路 io_data 与 io_dataErrorMask 驱动全 0、全 1、单比特边界（bit0/bit15）、交替、互补与随机等可区分 16-bit 模式，输入稳定后读取输出，并在 reset 与 io_tagEnable 变化时保持输入不变
    expected: 每路 io_correctedData_i 按位等于 io_data_i XOR io_dataErrorMask_i，各通道独立且不依赖 clock/reset/io_tagEnable
    oracle: Python 独立逐通道按位异或计算（仅由输入值与掩码求得）
    completion: 32 路在所有模式与条件下均完成一次真实 DUT 采样比较，无未比较通道
    status: active
  - id: S-TAG-CAPTURE
    requirement: FC-TAG-CORRECT
    stimulus: reset=0 时对 4 路 io_tag 与 io_tagErrorMask 驱动可区分 36-bit 模式，在 io_tagEnable=1 的时钟上升沿捕获并读取输出；随后改变输入并在下一个使能上升沿再次捕获
    expected: 每次捕获后 io_correctedTag_i 按位等于已捕获 io_tag_i XOR 已捕获 io_tagErrorMask_i，各通道独立
    oracle: 独立输入历史模型记录最近一次 reset=0 且 io_tagEnable=1 上升沿的输入并计算 XOR
    completion: 首次捕获与更新捕获均在 4 路完成真实 DUT 比较
    status: active
  - id: S-TAG-HOLD
    requirement: FC-TAG-HOLD
    stimulus: 先使能捕获一组非零 tag/掩码，再令 io_tagEnable=0 并跨越至少一个时钟上升沿，同时改变 io_tag 与 io_tagErrorMask 输入
    expected: io_correctedTag_i 保持上一次捕获的纠错值，与后续输入变化无关
    oracle: 独立输入历史模型保持上次捕获值并在未使能时不变
    completion: 跨沿前后对 4 路输出完成比较并确认无额外更新
    status: active
  - id: S-TAG-RESET
    requirement: FC-TAG-RESET
    stimulus: 捕获非零 tag/掩码后，在两个时钟上升沿之间断言 reset=1 并在下一上升沿前读取；撤销 reset 且保持 io_tagEnable=0 跨沿读取；随后使能再次捕获新值
    expected: 复位断言后输出立即为 0（不依赖时钟沿）；撤销后保持 0；再次使能捕获后输出恢复为新值 XOR 新掩码
    oracle: 独立历史模型规定 reset 清零捕获历史，撤销后保持清零直到再捕获
    completion: 异步断言、撤销保持、再捕获三阶段均对 4 路输出完成真实 DUT 比较
    status: active
behavior_matrix:
  - id: M-DATA-ZERO
    scenario: S-DATA-XOR
    checkpoint: CK-DATA-XOR
    outcome: 掩码全 0 时 data 输出等于原始值
    status: planned
  - id: M-DATA-ALLONES
    scenario: S-DATA-XOR
    checkpoint: CK-DATA-XOR
    outcome: 掩码全 1 时 data 输出为逐位取反
    status: planned
  - id: M-DATA-BOUNDARY
    scenario: S-DATA-XOR
    checkpoint: CK-DATA-XOR
    outcome: 单比特边界掩码（bit0/bit15）逐位翻转
    status: planned
  - id: M-DATA-ALL-LANES
    scenario: S-DATA-XOR
    checkpoint: CK-DATA-XOR
    outcome: 32 路可区分模式逐通道独立
    status: planned
  - id: M-DATA-CTRL-INDEPENDENT
    scenario: S-DATA-XOR
    checkpoint: CK-DATA-XOR
    outcome: data 输出不受 clock/reset/io_tagEnable 影响
    status: planned
  - id: M-TAG-CAPTURE
    scenario: S-TAG-CAPTURE
    checkpoint: CK-TAG-CORRECT
    outcome: 使能沿捕获并输出 tag XOR mask
    status: planned
  - id: M-TAG-UPDATE
    scenario: S-TAG-CAPTURE
    checkpoint: CK-TAG-CORRECT
    outcome: 再次使能沿更新为新的捕获值
    status: planned
  - id: M-TAG-HOLD
    scenario: S-TAG-HOLD
    checkpoint: CK-TAG-HOLD
    outcome: 未使能跨沿保持上次捕获值
    status: planned
  - id: M-TAG-RESET-ASYNC
    scenario: S-TAG-RESET
    checkpoint: CK-TAG-RESET
    outcome: 复位断言后在下一时钟沿前输出归零
    status: planned
  - id: M-TAG-RESET-DEASSERT
    scenario: S-TAG-RESET
    checkpoint: CK-TAG-RESET
    outcome: 复位撤销后保持 0 直至再次捕获
    status: planned
  - id: M-TAG-RESET-RECOVER
    scenario: S-TAG-RESET
    checkpoint: CK-TAG-RESET
    outcome: 复位后再次使能捕获恢复正确输出
    status: planned
```
