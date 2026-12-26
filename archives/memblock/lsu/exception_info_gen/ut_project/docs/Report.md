
# ExceptionInfoGen 单元验证报告

<!-- toffee-ut-summary:start -->

## ToffeeUT 验证结果

**交付状态：INCOMPLETE**

- 本轮运行：[results/20261226T070340Z-87481832](../results/20261226T070340Z-87481832)
- 全量选择：true；请求种子：44741
- 工作区说明：[README.md](../../README.md)
- 机器摘要：[delivery-summary.json](delivery-summary.json)

用例按 pytest 精确节点 ID 统计。功能候选的筛选标签不证明已实现或已检查。退出码为 0、覆盖点命中或流程完成都不代表 DUT 硬件验收通过。

| 用例范围 | 总数 | 原始结果 |
|---|---:|---|
| 全部用例 | 73 | PASS: 73 |
| 功能候选 | 66 | PASS: 66 |
| 设施自检 | 7 | PASS: 7 |

### FG / FC / CK 验证进度

FG：5；FC：10；CK：10 （UNCERTAIN: 10）。

**已比较：68 / 68 个计划项（100.00%）** · PASS: 68。每个矩阵项只计一次，失败项仍计入。

| FG | FC | CK | 检查内容 | 已比较 / 计划 | 结果 | Toffee 覆盖 | 失败 CASE |
|---|---|---|---|---:|---|---|---|
| FG-HIST | EI-HIST-UPDATE | CK-HIST-UPDATE | 与独立状态机模型逐拍比较 currentExcp 替换/保持/清空后果和端口输出；缺少独立有效/清空优先级合同时将同拍冲突期望标 open。完成义务：每段历史链在每次上升沿后核对替换/保持/清空后果，冲突优先级未确认项保持 open。 | 8 / 8 | UNCERTAIN | [ExceptionInfoGen.FG-HIST&#95;EI-HIST-UPDATE / hist&#95;checks](../results/20261226T070340Z-87481832/coverage.html), [ExceptionInfoGen.FG-HIST&#95;EI-HIST-UPDATE / hist&#95;event](../results/20261226T070340Z-87481832/coverage.html) | — |
| FG-HIST | EI-RESET | CK-RESET | 复位后未初始化阶段不设虚假固定期望并标 open；独立复位合同确认后比较合法采样点，首个候选之后的输出由 CK-ADMIT/CK-HIST-UPDATE 判据核对。完成义务：复位期间与释放后首个合法候选前不设虚假期望，合法采样点后由 CK-ADMIT/CK-HIST-UPDATE 完成逐拍核对。 | 2 / 2 | UNCERTAIN | [ExceptionInfoGen.FG-HIST&#95;EI-RESET / reset&#95;checks](../results/20261226T070340Z-87481832/coverage.html), [ExceptionInfoGen.FG-HIST&#95;EI-RESET / reset&#95;control](../results/20261226T070340Z-87481832/coverage.html), [ExceptionInfoGen.FG-HIST&#95;EI-RESET / reset&#95;stimulus](../results/20261226T070340Z-87481832/coverage.html) | — |
| FG-IN | EI-FLUSH | CK-FLUSH | 与独立 needFlush 模型逐项比较四级过滤结果和 current 状态后果；独立 flush 合同确认前保留 inferred 标记，不把 RTL 公式当作已确认 oracle。完成义务：每个 redirect 位置/条件样本在对应拍及后续流水窗口内均完成状态后果核对，且无未解释的保持/更新。 | 11 / 11 | UNCERTAIN | [ExceptionInfoGen.FG-IN&#95;EI-FLUSH / flush&#95;checks](../results/20261226T070340Z-87481832/coverage.html), [ExceptionInfoGen.FG-IN&#95;EI-FLUSH / flush&#95;relation](../results/20261226T070340Z-87481832/coverage.html), [ExceptionInfoGen.FG-IN&#95;EI-FLUSH / flush&#95;stage](../results/20261226T070340Z-87481832/coverage.html), [ExceptionInfoGen.FG-IN&#95;EI-FLUSH / redirect&#95;mode](../results/20261226T070340Z-87481832/coverage.html) | — |
| FG-IN | EI-IN-ADMIT | CK-ADMIT | 与独立管道模型按合法输入、hasException OR、needFlush 规则和固定 3 级延迟逐拍比较是否被接收、选中 payload 及输出生效拍；无异 … (see cases.json) … 选不得改变输出。完成义务：所有已注入候选按固定延迟结清（每个有效候选在 3 拍内出现在输出或已被更老/flush 覆盖），并在有限观察窗口内确认无额外输出变化。 | 14 / 14 | UNCERTAIN | [ExceptionInfoGen.FG-IN&#95;EI-IN-ADMIT / active&#95;req&#95;count](../results/20261226T070340Z-87481832/coverage.html), [ExceptionInfoGen.FG-IN&#95;EI-IN-ADMIT / admit&#95;checks](../results/20261226T070340Z-87481832/coverage.html), [ExceptionInfoGen.FG-IN&#95;EI-IN-ADMIT / port&#95;exc&#95;vector&#95;pattern](../results/20261226T070340Z-87481832/coverage.html), [ExceptionInfoGen.FG-IN&#95;EI-IN-ADMIT / req&#95;port](../results/20261226T070340Z-87481832/coverage.html), [ExceptionInfoGen.FG-IN&#95;EI-IN-ADMIT / req&#95;state](../results/20261226T070340Z-87481832/coverage.html), [ExceptionInfoGen.FG-IN&#95;EI-IN-ADMIT / port&#95;x&#95;state](../results/20261226T070340Z-87481832/coverage.html) | — |
| FG-OBS | EI-OBS-PORT | CK-OBS-PORT | 与逐端口位集合/常量清单及待确认配置基线比较；未导出位不能标为已覆盖，常量连接未确认前保持 open 并记录合法域限制。完成义务：逐端口可驱动位/常量清单与实际端口一致，未导出位/常量项保持 open 且不被计为已覆盖。 | 4 / 4 | UNCERTAIN | [ExceptionInfoGen.FG-OBS&#95;EI-OBS-PORT / obs&#95;port&#95;checks](../results/20261226T070340Z-87481832/coverage.html), [ExceptionInfoGen.FG-OBS&#95;EI-OBS-PORT / obs&#95;port&#95;const&#95;effect](../results/20261226T070340Z-87481832/coverage.html), [ExceptionInfoGen.FG-OBS&#95;EI-OBS-PORT / obs&#95;port&#95;exposed&#95;accept](../results/20261226T070340Z-87481832/coverage.html) | — |
| FG-OBS | EI-OBS-VALID | CK-OBS-VALID | 无数值比较；确认规格未把需求缩小到现有端口，记录每个缺失字段的消费者影响、关闭条件与承接方，并保持 open 直到独立资料确认。完成义务：三向核对清单覆盖所有缺失字段并记录关闭条件/承接方；无端口字段保持 open。 | 1 / 1 | UNCERTAIN | [ExceptionInfoGen.FG-OBS&#95;EI-OBS-VALID / obs&#95;checks](../results/20261226T070340Z-87481832/coverage.html), [ExceptionInfoGen.FG-OBS&#95;EI-OBS-VALID / obs&#95;gpaddr&#95;observed](../results/20261226T070340Z-87481832/coverage.html), [ExceptionInfoGen.FG-OBS&#95;EI-OBS-VALID / obs&#95;hidden&#95;pair](../results/20261226T070340Z-87481832/coverage.html), [ExceptionInfoGen.FG-OBS&#95;EI-OBS-VALID / obs&#95;pte&#95;observed](../results/20261226T070340Z-87481832/coverage.html), [ExceptionInfoGen.FG-OBS&#95;EI-OBS-VALID / obs&#95;vaddr&#95;observed](../results/20261226T070340Z-87481832/coverage.html) | — |
| FG-OUT | EI-OUT-PASS | CK-OUT-PASS | 与独立模型比较直通值保持/更新时机，并与 EI-VA-EXT 区分 CSR 对 vaddr 的组合影响；有效性协议不存在时记为观察缺口而非 PASS。完成义务：直通字段在 CSR 变化与 currentExcp 替换后完成保持/更新比较；有效性协议缺口记录为未证明。 | 4 / 4 | UNCERTAIN | [ExceptionInfoGen.FG-OUT&#95;EI-OUT-PASS / out&#95;checks](../results/20261226T070340Z-87481832/coverage.html), [ExceptionInfoGen.FG-OUT&#95;EI-OUT-PASS / out&#95;gpaddr&#95;class](../results/20261226T070340Z-87481832/coverage.html), [ExceptionInfoGen.FG-OUT&#95;EI-OUT-PASS / out&#95;invariance](../results/20261226T070340Z-87481832/coverage.html), [ExceptionInfoGen.FG-OUT&#95;EI-OUT-PASS / out&#95;pte&#95;class](../results/20261226T070340Z-87481832/coverage.html) | — |
| FG-OUT | EI-VA-EXT | CK-VA-EXT | 与独立地址扩展公式按各模式位定义比较完整 64 位值；非法编码/优先级在独立架构合同缺失时保持 open，不把 RTL 输出 0 当作已确认 oracle。完成义务：全部模式×边界位组合在组合稳定后完成 64 位比较，非法编码项保持 open。 | 12 / 12 | UNCERTAIN | [ExceptionInfoGen.FG-OUT&#95;EI-VA-EXT / va&#95;checks](../results/20261226T070340Z-87481832/coverage.html), [ExceptionInfoGen.FG-OUT&#95;EI-VA-EXT / va&#95;mode&#95;outcome](../results/20261226T070340Z-87481832/coverage.html), [ExceptionInfoGen.FG-OUT&#95;EI-VA-EXT / va&#95;selector&#95;path](../results/20261226T070340Z-87481832/coverage.html), [ExceptionInfoGen.FG-OUT&#95;EI-VA-EXT / va&#95;sign&#95;extension](../results/20261226T070340Z-87481832/coverage.html), [ExceptionInfoGen.FG-OUT&#95;EI-VA-EXT / va&#95;trunc&#95;boundary](../results/20261226T070340Z-87481832/coverage.html), [ExceptionInfoGen.FG-OUT&#95;EI-VA-EXT / va&#95;virt&#95;source](../results/20261226T070340Z-87481832/coverage.html) | — |
| FG-SELECT | EI-SEL-OLDEST | CK-SEL-OLDEST | 与独立最老比较模型按确认的循环 ROB 年龄/isFormer 规则比较胜出候选和全部可观察输出；必须包含能区分循环比较与朴素无符号比较的成对样本。完成义务：每组/跨组样本的胜出候选在 3 拍内反映到输出，所有未选中候选均确认无副作用。 | 10 / 10 | UNCERTAIN | [ExceptionInfoGen.FG-SELECT&#95;EI-SEL-OLDEST / age&#95;boundary&#95;pair](../results/20261226T070340Z-87481832/coverage.html), [ExceptionInfoGen.FG-SELECT&#95;EI-SEL-OLDEST / select&#95;checks](../results/20261226T070340Z-87481832/coverage.html), [ExceptionInfoGen.FG-SELECT&#95;EI-SEL-OLDEST / select&#95;noise&#95;filter](../results/20261226T070340Z-87481832/coverage.html), [ExceptionInfoGen.FG-SELECT&#95;EI-SEL-OLDEST / select&#95;scope](../results/20261226T070340Z-87481832/coverage.html) | — |
| FG-SELECT | EI-SEL-TIE | CK-SEL-TIE | 按待确认 tie-break 合同比较；在没有独立合同前只能记录 RTL 观察（后项/高编号优先）为 inferred/open，不能称为正确性通过。完成义务：并列样本的可观察结果被记录并与待确认合同对账；独立合同缺失时保持 open，不算完成检查。 | 2 / 2 | UNCERTAIN | [ExceptionInfoGen.FG-SELECT&#95;EI-SEL-TIE / tie&#95;checks](../results/20261226T070340Z-87481832/coverage.html), [ExceptionInfoGen.FG-SELECT&#95;EI-SEL-TIE / tie&#95;repeat](../results/20261226T070340Z-87481832/coverage.html), [ExceptionInfoGen.FG-SELECT&#95;EI-SEL-TIE / tie&#95;scope](../results/20261226T070340Z-87481832/coverage.html) | — |

<details><summary>CK-HIST-UPDATE · PASS: 8</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-HIST-REPLACE-HOLD | M-HIST-FIRST-LOAD | currentValid=0 时首个 outValid=1 候选装载 currentExcp 并置 currentValid=1，更新沿后输出可见 | planned | [C12](#case-12): PASS, [C41](#case-41): PASS, [C58](#case-58): PASS |
| S-HIST-REPLACE-HOLD | M-HIST-REPLACE-OLDER | currentValid=1 时到达更老候选替换 currentExcp，输出随更新沿改变 | planned | [C12](#case-12): PASS, [C41](#case-41): PASS, [C58](#case-58): PASS |
| S-HIST-REPLACE-HOLD | M-HIST-HOLD-NEWER | currentValid=1 时到达较新或相同身份候选不替换，输出保持 | planned | [C12](#case-12): PASS, [C41](#case-41): PASS, [C58](#case-58): PASS |
| S-HIST-REPLACE-HOLD | M-HIST-IDLE-HOLD | currentValid=1 且 outValid=0 时 currentExcp 与输出保持 | planned | [C12](#case-12): PASS, [C58](#case-58): PASS |
| S-HIST-REPLACE-HOLD | M-HIST-REPLACE-PAYLOAD | 替换后 vaddr/gpaddr/isForVSnonLeafPTE/vaNeedExt/isHyper 全部取新候选 | planned | [C12](#case-12): PASS, [C41](#case-41): PASS, [C58](#case-58): PASS |
| S-HIST-CLEAR-LOAD | M-HIST-CLEAR-THEN-NOOUT-LOAD | currentValid 清空后即使 outValid=0，上升沿也把 s2 选择输出装载进 currentExcp，输出按可预测 s2 历史改变 | planned | [C10](#case-10): PASS, [C39](#case-39): PASS, [C56](#case-56): PASS |
| S-HIST-UPDATE-OPEN | M-HIST-CLEAR-STATUS-OBS | currentValid 内部状态未导出，清空与装载的因果只能由输出变化和内部波形间接核对 | gap: 缺 currentValid 导出端口与有效采样合同 | — |
| S-HIST-UPDATE-OPEN | M-HIST-NOOUT-LOAD-OPEN | 无 outValid 时装载 currentExcp 的语义与消费者期望未确认 | gap: Scala 注释无 valid 且缺消费者协议，需 owner 确认 | — |
| S-HIST-REDIRECT-CONFLICT | M-HIST-CLEAR-HIT-NOOUT | current 命中 redirect 且 outValid=0 时 currentExcp 保持且 currentValid 清除 | planned | [C11](#case-11): PASS, [C40](#case-40): PASS, [C57](#case-57): PASS |
| S-HIST-REDIRECT-CONFLICT | M-HIST-HIT-WITH-OUT | current 命中 redirect 但同拍 outValid=1 时新候选按最老规则更新输出 | planned | [C11](#case-11): PASS, [C40](#case-40): PASS, [C57](#case-57): PASS |
| S-HIST-UPDATE-OPEN | M-HIST-CONFLICT-OPEN | redirect 命中、outValid、current 替换同拍冲突优先级缺独立合同 | gap: 缺异常历史替换/保持/清空优先级合同 | — |

</details>

<details><summary>CK-RESET · PASS: 2</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-RESET-PULSE | M-RESET-FIRST-CANDIDATE | 复位释放后首个合法候选按固定 3 拍流水装载并出现在输出 | planned | [C18](#case-18): PASS, [C65](#case-65): PASS |
| S-RESET-OPEN | M-RESET-CURRENT-VALID-OBS | reset 异步清 currentValid 内部状态无导出端口 | gap: currentValid 未导出，仅内部波形诊断；需上层复位/启动合同 | — |
| S-RESET-OPEN | M-RESET-UNINIT-OUTPUT | reset 期间及释放后首个候选前输出取决于未初始化/保持寄存器，无独立固定期望 | gap: 缺上层复位/启动合同与 ENABLE&#95;INITIAL&#95;REG&#95;/RANDOMIZE 构建宏配置 | — |
| S-RESET-OPEN | M-RESET-CANCEL-BOUNDARY | 在途条目被复位取消的终态未确认 | gap: 缺复位取消边界合同 | — |
| S-RESET-ASYNC | M-RESET-ASYNC-CONTROL | 异步 reset 在无时钟沿期间清 currentValid，使后续更晚候选可覆盖旧 currentExcp（与不复位对照） | planned | [C19](#case-19): PASS, [C64](#case-64): PASS |
| S-RESET-OPEN | M-RESET-ASYNC-OBS | 异步生效沿不可从导出端口直接观察 | gap: 输出只组合反映 currentExcp 且 currentValid 未导出；需内部诊断或导出 | — |
| S-RESET-OPEN | M-RESET-MACRO-CONF | 构建是否定义 RANDOMIZE/ENABLE&#95;INITIAL&#95;REG&#95; 决定上电初值，配置未确认 | gap: 缺原生构建初始化宏配置记录 | — |

</details>

<details><summary>CK-FLUSH · PASS: 11</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-FLUSH-RELATION | M-FLUSH-VALID-OFF | io&#95;redirect&#95;valid=0 时所有候选与 current 状态不受过滤 | planned | [C7](#case-7): PASS, [C36](#case-36): PASS, [C53](#case-53): PASS |
| S-FLUSH-RELATION | M-FLUSH-LEVEL-SAME-FORMER | redirect level=1 且同槽同 isFormer 命中过滤；level=0 同槽同 isFormer 不命中 | planned | [C7](#case-7): PASS, [C36](#case-36): PASS, [C53](#case-53): PASS |
| S-FLUSH-RELATION | M-FLUSH-AGE-RELATION | 候选/current 与 redirect 的 flag/value 年龄关系按循环模型判定，晚于 redirect 的被过滤 | planned | [C7](#case-7): PASS, [C36](#case-36): PASS, [C53](#case-53): PASS |
| S-FLUSH-RELATION | M-FLUSH-ISFORMER-TRANSITION | 同槽 isFormer 0→1 命中过滤，1→0 不命中 | planned | [C7](#case-7): PASS, [C36](#case-36): PASS, [C53](#case-53): PASS |
| S-FLUSH-OPEN | M-FLUSH-FORMULA-OPEN | 独立 RobPtr.needFlush 接口合同未确认，公式级期望仅来自 RTL 推断 | gap: 缺 RobPtr.needFlush 与 redirect level/age/isFormer 的独立合同，确认后升级 oracle | — |
| S-FLUSH-STAGES | M-FLUSH-S0 | 采样沿同拍 redirect 命中时输入候选不进入 s1，后续输出不因该候选改变 | planned | [C8](#case-8): PASS, [C37](#case-37): PASS, [C54](#case-54): PASS |
| S-FLUSH-STAGES | M-FLUSH-S1 | s1 组选拍 redirect 命中时该候选不参与组选 | planned | [C8](#case-8): PASS, [C37](#case-37): PASS, [C54](#case-54): PASS |
| S-FLUSH-STAGES | M-FLUSH-S2 | s2 组间选拍 redirect 命中时该候选不参与组间选 | planned | [C8](#case-8): PASS, [C37](#case-37): PASS, [C54](#case-54): PASS |
| S-FLUSH-STAGES | M-FLUSH-CURRENT-HOLD-NOOUT | current 命中且同拍 outValid=0 时输出保持，currentValid 清除后果按模型间接观察 | planned | [C8](#case-8): PASS, [C37](#case-37): PASS, [C54](#case-54): PASS |
| S-FLUSH-STAGES | M-FLUSH-CURRENT-WITH-OUT | current 命中且同拍 outValid=1 时新候选按最老规则更新或保持输出 | planned | [C8](#case-8): PASS, [C37](#case-37): PASS, [C54](#case-54): PASS |
| S-FLUSH-OPEN | M-FLUSH-CURRENT-VALID-OBS | currentValid 清除本身未导出端口，无法直接观察 | gap: currentValid 未导出且缺消费者/复位合同，仅内部波形可诊断；关闭需导出 valid 或 owner 合同 | — |
| S-FLUSH-OPEN | M-FLUSH-CONFLICT-OPEN | redirect 命中、outValid 与 current 替换同拍冲突的独立优先级合同未确认 | gap: 缺同拍冲突优先级合同，当前只记录 RTL 推断行为 | — |
| S-FLUSH-WRAP | M-FLUSH-WRAP-FLAG | flag 翻转与 value 0/255 回绕组合下过滤结果与循环年龄模型一致，能区分朴素无符号比较 | planned | [C9](#case-9): PASS, [C38](#case-38): PASS, [C55](#case-55): PASS |
| S-FLUSH-WRAP | M-FLUSH-WRAP-EQUAL | 同 flag/value 不同 isFormer 的组合与 0→1/1→0 规则一致 | planned | [C9](#case-9): PASS, [C38](#case-38): PASS, [C55](#case-55): PASS |
| S-FLUSH-OPEN | M-FLUSH-WRAP-PROTOCOL-OPEN | redirect 与 req 同拍变化的上游合法协议序列缺独立合同 | gap: 缺 redirect producer 协议与合法时序合同 | — |

</details>

<details><summary>CK-ADMIT · PASS: 14</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-ADMIT-PORT-BASICS | M-ADMIT-VALID-ACCEPT | valid=1 且导出 exceptionVec 位按位 OR 为 1 的端口候选被接收进入 s1 流水 | planned | [C4](#case-4): PASS, [C52](#case-52): PASS |
| S-ADMIT-PORT-BASICS | M-ADMIT-INVALID-REJECT | valid=0 或 exceptionVec 全 0 的端口不产生候选且不改变输出 | planned | [C4](#case-4): PASS, [C35](#case-35): PASS, [C52](#case-52): PASS |
| S-ADMIT-PORT-BASICS | M-ADMIT-OR-SINGLE-MULTI | exceptionVec 任一位单 1 或多位组合均按 OR 判为有异常且只形成一个候选 | planned | [C4](#case-4): PASS, [C35](#case-35): PASS, [C52](#case-52): PASS |
| S-ADMIT-PORT-BASICS | M-ADMIT-PORT-BITS-0126 | req&#95;0/1/2/6 仅 {23,21,19,15,13,7,6,5,4,3} 可驱动并逐位参与 OR | planned | [C4](#case-4): PASS, [C35](#case-35): PASS, [C52](#case-52): PASS |
| S-ADMIT-PORT-BASICS | M-ADMIT-PORT-BITS-34 | req&#95;3/4 仅 {23,19,15,7,6,3} 可驱动，未导出位常量 0 不构成异常 | planned | [C4](#case-4): PASS, [C35](#case-35): PASS, [C52](#case-52): PASS |
| S-ADMIT-PORT-BASICS | M-ADMIT-PORT-BITS-5 | req&#95;5 仅 {19,7} 可驱动且 vaNeedExt 常量 1 生效 | planned | [C4](#case-4): PASS, [C35](#case-35): PASS, [C52](#case-52): PASS |
| S-ADMIT-PORT-BASICS | M-ADMIT-PORT-BITS-7 | req&#95;7 仅实际导出位可驱动且 vaNeedExt/isHyper 常量 0 生效 | planned | [C4](#case-4): PASS, [C35](#case-35): PASS, [C52](#case-52): PASS |
| S-ADMIT-PAYLOAD | M-ADMIT-PAYLOAD-PASS | 选中候选的 vaddr/gpaddr/isForVSnonLeafPTE 整包随三级流水传到输出且逐字段一致 | planned | [C3](#case-3): PASS, [C6](#case-6): PASS, [C34](#case-34): PASS |
| S-ADMIT-PAYLOAD | M-ADMIT-PAYLOAD-EXT | vaNeedExt=1 的选中候选在已知 CSR 模式下按扩展规则输出 vaddr | planned | [C6](#case-6): PASS, [C34](#case-34): PASS, [C51](#case-51): PASS |
| S-ADMIT-PAYLOAD | M-ADMIT-LATENCY-FIXED | 输入在上升沿 T1 采样后固定经 s1/s2/currentExcp 三级寄存器，在 T3 上升沿后输出可见，无握手/背压 | planned | [C3](#case-3): PASS, [C6](#case-6): PASS |
| S-ADMIT-PAYLOAD | M-ADMIT-NO-SIDE-EFFECT | 未选中或无效端口 payload 不改变输出字段 | planned | [C3](#case-3): PASS, [C6](#case-6): PASS, [C34](#case-34): PASS |
| S-ADMIT-CONCURRENT | M-ADMIT-CONCURRENT-ADMIT | 同拍多路有效候选全部进入流水，不丢失不重复 | planned | [C5](#case-5): PASS, [C50](#case-50): PASS |
| S-ADMIT-CONCURRENT | M-ADMIT-CONCURRENT-ONLY-OLDEST | 同拍多路候选中仅最老者的 payload 成为输出，其余无副作用 | planned | [C5](#case-5): PASS, [C33](#case-33): PASS, [C50](#case-50): PASS |
| S-ADMIT-CONCURRENT | M-ADMIT-LATENCY-CONCURRENT | 多路并发下每个候选按同一固定 3 拍延迟结清 | planned | [C5](#case-5): PASS, [C33](#case-33): PASS, [C50](#case-50): PASS |
| S-IN-ADMIT-OPEN | M-ADMIT-CONCURRENT-UNCONFIRMED | 上游同拍多异常产生的合法域与互斥条件缺独立 producer 合同 | gap: 缺上游 producer 合同，当前只按端口可独立驱动的压力域构造，不能证明整机可达 | — |

</details>

<details><summary>CK-OBS-PORT · PASS: 4</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-OBS-PORT-MAP | M-PORT-EXPOSED-BITS | 逐端口导出 exceptionVec 位集合与实际端口声明一致，单比特驱动可被 OR 接收 | planned | [C14](#case-14): PASS, [C61](#case-61): PASS |
| S-OBS-PORT-OPEN | M-PORT-CROP-OPEN | 未导出位接常量 0 与常量连接是否有意配置未确认 | gap: 缺生成配置/基线或 producer 连接资料 | — |
| S-OBS-PORT-OPEN | M-PORT-NO-UOPIDX | 所有端口无 uopIdx/vstart/vl 输入且 s2 uopIdx 恒 0 | gap: 缺裁剪基线与端口观察 | — |
| S-OBS-CONST-OBSERVABLE | M-PORT-REQ5-CONST | req&#95;5 选中时 gpaddr=0、isForVSnonLeafPTE=0、vaNeedExt=1 的可观察后果与端口清单一致 | planned | [C13](#case-13): PASS, [C59](#case-59): PASS |
| S-OBS-CONST-OBSERVABLE | M-PORT-REQ6-VAEXT | req&#95;6 选中时 vaNeedExt=1 的可观察后果与端口清单一致 | planned | [C13](#case-13): PASS, [C59](#case-59): PASS |
| S-OBS-CONST-OBSERVABLE | M-PORT-REQ7-CONST | req&#95;7 选中时 vaNeedExt=0、isHyper=0 的可观察后果与端口清单一致 | planned | [C13](#case-13): PASS, [C59](#case-59): PASS |

</details>

<details><summary>CK-OBS-VALID · PASS: 1</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-OBS-MISSING-FIELDS | M-OBS-PORT-INVARIANT | 仅隐藏 exceptionVec 原因位不同的成对输入在三个导出端口产生相同结果且等于可观察字段预期 | planned | [C15](#case-15): PASS, [C60](#case-60): PASS |
| S-OBS-VALID-OPEN | M-OBS-VALID-MISSING | io&#95;exceptionInfo&#95;valid/currentValid 未导出，端口无法判定有效样本 | gap: 缺消费者采样合同或顶层导出 | — |
| S-OBS-VALID-OPEN | M-OBS-VSTART-VL-MISSING | vstart/vl 源码声明但生成 SV 无输出 | gap: 缺生成配置/消费者合同确认裁剪意图 | — |
| S-OBS-VALID-OPEN | M-OBS-IDENTITY-MISSING | robIdx/uopIdx/exceptionVec/vaNeedExt/isHyper 无输出端口 | gap: 缺身份/原因/扩展标志导出需求与消费者合同 | — |
| S-OBS-VALID-OPEN | M-OBS-INDISTINGUISHABLE | 仅改变隐藏字段或有效状态的样本在导出端口不可区分 | gap: 观察不足，需导出字段或明确内部诊断不能替代端口证据 | — |

</details>

<details><summary>CK-OUT-PASS · PASS: 4</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-OUT-PASS-THRU | M-OUT-GPADDR | gpaddr&#91;63:0&#93; 直通 currentExcp.gpaddr，CSR 变化和空拍不改变 | planned | [C17](#case-17): PASS, [C43](#case-43): PASS, [C63](#case-63): PASS |
| S-OUT-PASS-THRU | M-OUT-PTE | isForVSnonLeafPTE 直通 currentExcp 对应字段，CSR 变化不改变 | planned | [C17](#case-17): PASS, [C43](#case-43): PASS, [C63](#case-63): PASS |
| S-OUT-PASS-THRU | M-OUT-REPLACE-UPDATE | 仅当 currentExcp 被替换后直通字段随更新沿改变 | planned | [C17](#case-17): PASS, [C43](#case-43): PASS, [C63](#case-63): PASS |
| S-OUT-PASS-OPEN | M-OUT-NO-HANDSHAKE | 输出无 valid/ready 握手，无法从端口判定样本有效 | gap: 缺消费者采样协议与 io&#95;exceptionInfo&#95;valid 导出 | — |
| S-OUT-PASS-OPEN | M-OUT-VSTART-VL | vstart/vl 未导出，本层无法验证 | gap: Scala 声明但生成 SV 无输出；缺裁剪意图与消费者合同 | — |
| S-OUT-CSR-ISOLATION | M-OUT-CSR-ISOLATION | CSR 组合扫描只改变 vaddr，gpaddr/isForVSnonLeafPTE 保持 | planned | [C16](#case-16): PASS, [C42](#case-42): PASS, [C62](#case-62): PASS |

</details>

<details><summary>CK-VA-EXT · PASS: 12</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-VA-MODE-SWEEP | M-VA-DIRECT-PASS | vaNeedExt=0 时 vaddr 原样 64 位直通，与 CSR 无关 | planned | [C27](#case-27): PASS, [C49](#case-49): PASS, [C73](#case-73): PASS |
| S-VA-MODE-SWEEP | M-VA-BARE | Bare 模式零扩展 vaddr&#91;47:0&#93; 到 64 位 | planned | [C27](#case-27): PASS, [C49](#case-49): PASS, [C73](#case-73): PASS |
| S-VA-MODE-SWEEP | M-VA-SV39 | Sv39 模式符号扩展 vaddr&#91;38:0&#93; 到 64 位 | planned | [C27](#case-27): PASS, [C49](#case-49): PASS, [C73](#case-73): PASS |
| S-VA-MODE-SWEEP | M-VA-SV48 | Sv48 模式符号扩展 vaddr&#91;47:0&#93; 到 64 位 | planned | [C27](#case-27): PASS, [C49](#case-49): PASS, [C73](#case-73): PASS |
| S-VA-MODE-SWEEP | M-VA-SV39X4 | Sv39x4 模式零扩展 vaddr&#91;40:0&#93; 到 64 位 | planned | [C27](#case-27): PASS, [C49](#case-49): PASS, [C73](#case-73): PASS |
| S-VA-MODE-SWEEP | M-VA-SV48X4 | Sv48x4 模式零扩展 vaddr&#91;49:0&#93; 到 64 位 | planned | [C27](#case-27): PASS, [C73](#case-73): PASS |
| S-VA-MODE-SWEEP | M-VA-MODE-PRIORITY | 虚拟路径 vsatp 0/8/9 与 hgatp 0/8/9、非虚拟路径 dmode==3/satp 0/8/9 的模式选择互斥且符合模型 | planned | [C27](#case-27): PASS, [C49](#case-49): PASS, [C73](#case-73): PASS |
| S-VA-MODE-SWEEP | M-VA-COMBINATIONAL | currentExcp 或 io&#95;fromCsr 变化同拍组合改变 vaddr 输出，无需等待时钟沿 | planned | [C27](#case-27): PASS, [C73](#case-73): PASS |
| S-VA-EXT-OPEN | M-VA-ORACLE-OPEN | 独立架构/CSR 地址扩展合同未确认，模式语义仅来自 RTL/Scala 推断 | gap: 缺架构/CSR 模式编码与地址扩展合同 | — |
| S-VA-BOUNDARY | M-VA-BOUNDARY-WIDTH | bit38/40/47/49 等截断边界在对应模式被正确保留/扩展 | planned | [C25](#case-25): PASS, [C47](#case-47): PASS, [C71](#case-71): PASS |
| S-VA-BOUNDARY | M-VA-BOUNDARY-SIGN | Sv39/Sv48 符号位 0/1 两种取值的高位填充方向正确 | planned | [C25](#case-25): PASS, [C47](#case-47): PASS, [C71](#case-71): PASS |
| S-VA-BOUNDARY | M-VA-HIGH-BITS | vaddr 高位非零时扩展模式覆盖高位而直通模式保留高位 | planned | [C25](#case-25): PASS, [C47](#case-47): PASS, [C71](#case-71): PASS |
| S-VA-EXT-OPEN | M-VA-INVALID-MODE | satp/vsatp/hgatp 在 0/8/9 之外的非法编码行为未确认，仅记录 RTL 输出 0 | gap: 缺非法编码语义与优先级合同；不得把 RTL 0 当已确认 oracle | — |
| S-VA-EXT-OPEN | M-VA-INVALID-COMBINATION | 非法模式与 priv&#95;virt/dmode/isHyper 组合的期望未确认 | gap: 缺 CSR 合法域与组合优先级合同 | — |
| S-VA-INVALID-CSR | M-VA-INVALID-PASSTHRU-STABLE | 非法模式编码下 gpaddr/isForVSnonLeafPTE 仍直通不变且 vaddr 在相同输入下稳定 | planned | [C26](#case-26): PASS, [C48](#case-48): PASS, [C72](#case-72): PASS |

</details>

<details><summary>CK-SEL-OLDEST · PASS: 10</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-SEL-GROUP | M-SEL-GROUP0 | 组 0 req&#95;0..3 内最老有效候选胜出并传其 payload | planned | [C22](#case-22): PASS, [C46](#case-46): PASS, [C68](#case-68): PASS |
| S-SEL-GROUP | M-SEL-GROUP1 | 组 1 req&#95;4..7 内最老有效候选胜出并传其 payload | planned | [C22](#case-22): PASS, [C46](#case-46): PASS, [C68](#case-68): PASS |
| S-SEL-GROUP | M-SEL-INVALID-IGNORE | 无效或 hasException=0 端口不参与组选且不影响胜者 | planned | [C22](#case-22): PASS, [C46](#case-46): PASS, [C68](#case-68): PASS |
| S-SEL-CROSS | M-SEL-CROSS-G0WIN | 两组均有候选且组 0 胜出者更老时最终输出组 0 payload | planned | [C21](#case-21): PASS, [C67](#case-67): PASS |
| S-SEL-CROSS | M-SEL-CROSS-G1WIN | 两组均有候选且组 1 胜出者更老时最终输出组 1 payload | planned | [C21](#case-21): PASS, [C67](#case-67): PASS |
| S-SEL-CROSS | M-SEL-ONE-GROUP | 仅一组有有效候选时输出该组胜者，空组不产生候选 | planned | [C21](#case-21): PASS, [C45](#case-45): PASS, [C67](#case-67): PASS |
| S-SEL-CROSS | M-SEL-PAYLOAD-INTEGRITY | 跨组选择后 vaddr/gpaddr/isForVSnonLeafPTE 来自同一候选不混合 | planned | [C21](#case-21): PASS, [C45](#case-45): PASS, [C67](#case-67): PASS |
| S-SEL-AGE-BOUNDARY | M-SEL-AGE-WRAP-VALUE | 同 flag 下 value 255 与 0 等回绕边界的年龄排序与循环模型一致 | planned | [C20](#case-20): PASS, [C44](#case-44): PASS, [C66](#case-66): PASS |
| S-SEL-AGE-BOUNDARY | M-SEL-AGE-FLAG-DIFF | flag 不同且 value 大小不同的年龄排序与循环模型一致 | planned | [C20](#case-20): PASS, [C44](#case-44): PASS, [C66](#case-66): PASS |
| S-SEL-AGE-BOUNDARY | M-SEL-AGE-ISFORMER | 同槽相同 flag/value 时 isFormer 决定胜者 | planned | [C20](#case-20): PASS, [C44](#case-44): PASS, [C66](#case-66): PASS |
| S-SEL-OLDEST-OPEN | M-SEL-AGE-ORACLE-OPEN | 独立 RobPtr 循环年龄/isFormer 排序合同未确认 | gap: 当前比较模型由 RTL/Scala 推断，缺独立 RobPtr 合同；确认后重审边界期望 | — |

</details>

<details><summary>CK-SEL-TIE · PASS: 2</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-TIE-SAME-GROUP | M-TIE-GROUP-PAYLOAD | 同组并列时输出三个可观察字段完整来自同一被选候选且重复样本稳定 | planned | [C24](#case-24): PASS, [C70](#case-70): PASS |
| S-SEL-TIE-OPEN | M-TIE-GROUP-ORDER-OPEN | 同组并列应选前项还是后编号端口的独立 tie-break 合同缺失 | gap: 仅记录 RTL 推断行为（后编号优先），无独立合同不得判正确性 | — |
| S-TIE-CROSS-GROUP | M-TIE-CROSS-PAYLOAD | 跨组并列时输出字段完整来自同一被选候选且重复样本稳定 | planned | [C23](#case-23): PASS, [C69](#case-69): PASS |
| S-SEL-TIE-OPEN | M-TIE-CROSS-ORDER-OPEN | 跨组并列的组优先级无独立 tie-break 合同 | gap: 仅记录 RTL 推断行为（组 1 优先），需 owner 确认 | — |
| S-SEL-TIE-OPEN | M-TIE-UOPIDX-OPEN | uopIdx 输入不存在且 s2 输入恒 0，无法从端口区分同身份不同 uopIdx | gap: 生成 SV 裁剪 uopIdx 与 vstart/vl，缺端口观察与独立裁剪基线 | — |

</details>

### 验证范围与证据缺口

- 依据未确认的需求: EI-IN-ADMIT, EI-FLUSH, EI-SEL-OLDEST, EI-SEL-TIE, EI-HIST-UPDATE, EI-RESET, EI-VA-EXT, EI-OUT-PASS, EI-OBS-VALID, EI-OBS-PORT
- 范围排除项: S-IN-ADMIT-OPEN, S-FLUSH-OPEN, S-SEL-OLDEST-OPEN, S-SEL-TIE-OPEN, S-HIST-UPDATE-OPEN, S-RESET-OPEN, S-VA-EXT-OPEN, S-OUT-PASS-OPEN, S-OBS-VALID-OPEN, S-OBS-PORT-OPEN, static:S-EI-RESET-1, static:S-EI-INVALID-LOAD-1, static:S-EI-FLUSH-CURRENT-1, static:S-EI-CMP-WRAP-1, static:S-EI-TIE-UOP-1, static:S-EI-VA-MODE-1, static:S-EI-VA-HYPER-1, static:S-EI-PORT-CONST-1, static:S-EI-NOVALID-1, static:S-SEL-TIE-1, static:S-SEL-UOP-1, static:S-SEL-INVALID-BITS-1, static:S-S2-UOP-1, static:S-S2-TIE-1, static:S-SCALA-VSTART-VL-1, static:S-SCALA-UOP-ORDER-1
- 静态检查候选: id: S-EI-RESET-1; source: ExceptionInfoGen/ExceptionInfoGen.sv; status: unconfirmed, id: S-EI-INVALID-LOAD-1; source: ExceptionInfoGen/ExceptionInfoGen.sv; status: unconfirmed, id: S-EI-FLUSH-CURRENT-1; source: ExceptionInfoGen/ExceptionInfoGen.sv; status: unconfirmed, id: S-EI-CMP-WRAP-1; source: ExceptionInfoGen/ExceptionInfoGen.sv; status: unconfirmed, id: S-EI-TIE-UOP-1; source: ExceptionInfoGen/ExceptionInfoGen.sv; status: unconfirmed, id: S-EI-VA-MODE-1; source: ExceptionInfoGen/ExceptionInfoGen.sv; status: unconfirmed, id: S-EI-VA-HYPER-1; source: ExceptionInfoGen/ExceptionInfoGen.sv; status: unconfirmed, id: S-EI-PORT-CONST-1; source: ExceptionInfoGen/ExceptionInfoGen.sv; status: out-of-domain, id: S-EI-NOVALID-1; source: ExceptionInfoGen/ExceptionInfoGen.sv; status: out-of-domain, id: S-SEL-TIE-1; source: ExceptionInfoGen/SelectOldest.sv; status: unconfirmed, id: S-SEL-UOP-1; source: ExceptionInfoGen/SelectOldest.sv; status: out-of-domain, id: S-SEL-INVALID-BITS-1; source: ExceptionInfoGen/SelectOldest.sv; status: unconfirmed, id: S-S2-UOP-1; source: ExceptionInfoGen/SelectOldest&#95;2.sv; status: out-of-domain, id: S-S2-TIE-1; source: ExceptionInfoGen/SelectOldest&#95;2.sv; status: unconfirmed, id: S-SCALA-VSTART-VL-1; source: ExceptionInfoGen/ExceptionInfoGen.scala; status: out-of-domain, id: S-SCALA-UOP-ORDER-1; source: ExceptionInfoGen/ExceptionInfoGen.scala; status: out-of-domain

Toffee 功能覆盖率：100.00%。覆盖检查达标：true。原生覆盖是否必需：true；审阅状态：complete。

| 原生指标 | 采集状态 | 命中 / 总数 | 零命中点 | 原始覆盖率 | 有效覆盖率 | 有依据排除 | 可选缺口 | 目标 |
|---|---|---:|---:|---:|---:|---:|---:|---|
| 行覆盖 | collected | 277 / 279 | 2 | 99.28% | 100.00% | 2 | 0 | 99% (met) |
| 分支覆盖 | collected | 5 / 6 | 1 | 83.33% | 100.00% | 1 | 0 | 99% (met) |
| 翻转覆盖 | collected | 5366 / 5375 | 9 | 99.83% | 100.00% | 9 | 0 | 90% (met) |

覆盖率产物：[results/20261226T070340Z-87481832/functional-coverage.json](../results/20261226T070340Z-87481832/functional-coverage.json)；[results/20261226T070340Z-87481832/coverage.html](../results/20261226T070340Z-87481832/coverage.html)；[results/20261226T070340Z-87481832/native/0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29/coverage.dat](../results/20261226T070340Z-87481832/native/0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29/coverage.dat)

### 场景与用例追溯

每行对应一个计划合同。关联项是带场景标签且 call 阶段通过或失败的非自检用例，并不证明 DUT 已原生执行或检查了每个字段。原始用例结果不等于需求结论，同一用例可关联多个场景。

维护中的合同：[设计规格](spec/design/ExceptionInfoGen.md)；[验证计划](spec/verification/ExceptionInfoGen.md)；[人工审阅](reviews)。

| 场景 | 需求 / 依据 | 来源 | 范围 / 原因 | call 阶段用例 | 原始结果 |
|---|---|---|---|---|---|
| S-ADMIT-CONCURRENT | EI-IN-ADMIT / inferred | [ExceptionInfoGen/ExceptionInfoGen.sv&#35;L481-L729](../../ExceptionInfoGen/ExceptionInfoGen.sv#L481-L729) | active | [C5](#case-5), [C33](#case-33), [C50](#case-50) | PASS: 3 |
| S-ADMIT-PAYLOAD | EI-IN-ADMIT / inferred | [ExceptionInfoGen/ExceptionInfoGen.sv&#35;L481-L729](../../ExceptionInfoGen/ExceptionInfoGen.sv#L481-L729) | active | [C3](#case-3), [C6](#case-6), [C34](#case-34), [C51](#case-51) | PASS: 4 |
| S-ADMIT-PORT-BASICS | EI-IN-ADMIT / inferred | [ExceptionInfoGen/ExceptionInfoGen.sv&#35;L481-L729](../../ExceptionInfoGen/ExceptionInfoGen.sv#L481-L729) | active | [C4](#case-4), [C35](#case-35), [C52](#case-52) | PASS: 3 |
| S-FLUSH-OPEN | EI-FLUSH / inferred | [ExceptionInfoGen/ExceptionInfoGen.sv&#35;L470-L606](../../ExceptionInfoGen/ExceptionInfoGen.sv#L470-L606) | deferred / 缺独立 RobPtr.needFlush/redirect 协议与同拍冲突优先级合同，且 currentValid 未导出（M-FLUSH-FORMULA-OPEN、M-FLUSH-WRAP-PROTOCOL-OPEN、M-FLUSH-CONFLICT-OPEN、M-FLUSH-CURRENT-VALID-OBS）；由 RobPtr/redirect 负责人与消费者合同承接，确认后补定向对照与观察。 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-FLUSH-RELATION | EI-FLUSH / inferred | [ExceptionInfoGen/ExceptionInfoGen.sv&#35;L470-L606](../../ExceptionInfoGen/ExceptionInfoGen.sv#L470-L606) | active | [C7](#case-7), [C36](#case-36), [C53](#case-53) | PASS: 3 |
| S-FLUSH-STAGES | EI-FLUSH / inferred | [ExceptionInfoGen/ExceptionInfoGen.sv&#35;L470-L606](../../ExceptionInfoGen/ExceptionInfoGen.sv#L470-L606) | active | [C8](#case-8), [C37](#case-37), [C54](#case-54) | PASS: 3 |
| S-FLUSH-WRAP | EI-FLUSH / inferred | [ExceptionInfoGen/ExceptionInfoGen.sv&#35;L470-L606](../../ExceptionInfoGen/ExceptionInfoGen.sv#L470-L606) | active | [C9](#case-9), [C38](#case-38), [C55](#case-55) | PASS: 3 |
| S-HIST-CLEAR-LOAD | EI-HIST-UPDATE / inferred | [ExceptionInfoGen/ExceptionInfoGen.sv&#35;L466-L534](../../ExceptionInfoGen/ExceptionInfoGen.sv#L466-L534) | active | [C10](#case-10), [C39](#case-39), [C56](#case-56) | PASS: 3 |
| S-HIST-REDIRECT-CONFLICT | EI-HIST-UPDATE / inferred | [ExceptionInfoGen/ExceptionInfoGen.sv&#35;L466-L534](../../ExceptionInfoGen/ExceptionInfoGen.sv#L466-L534) | active | [C11](#case-11), [C40](#case-40), [C57](#case-57) | PASS: 3 |
| S-HIST-REPLACE-HOLD | EI-HIST-UPDATE / inferred | [ExceptionInfoGen/ExceptionInfoGen.sv&#35;L466-L534](../../ExceptionInfoGen/ExceptionInfoGen.sv#L466-L534) | active | [C12](#case-12), [C41](#case-41), [C58](#case-58) | PASS: 3 |
| S-HIST-UPDATE-OPEN | EI-HIST-UPDATE / inferred | [ExceptionInfoGen/ExceptionInfoGen.sv&#35;L466-L534](../../ExceptionInfoGen/ExceptionInfoGen.sv#L466-L534) | deferred / 缺 currentValid 导出端口、无 outValid 装载语义与同拍冲突优先级合同（M-HIST-CLEAR-STATUS-OBS、M-HIST-NOOUT-LOAD-OPEN、M-HIST-CONFLICT-OPEN）；由消费者/设计负责人承接。 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-IN-ADMIT-OPEN | EI-IN-ADMIT / inferred | [ExceptionInfoGen/ExceptionInfoGen.sv&#35;L481-L729](../../ExceptionInfoGen/ExceptionInfoGen.sv#L481-L729) | deferred / 缺少上游 producer 同拍多异常合法域/互斥合同（M-ADMIT-CONCURRENT-UNCONFIRMED）；由顶层集成/上游 producer 负责人承接，提供合法域后补场景并复验。 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-OBS-CONST-OBSERVABLE | EI-OBS-PORT / open | [ExceptionInfoGen/ExceptionInfoGen.sv&#35;L59-L192](../../ExceptionInfoGen/ExceptionInfoGen.sv#L59-L192) | active | [C13](#case-13), [C59](#case-59) | PASS: 2 |
| S-OBS-MISSING-FIELDS | EI-OBS-VALID / open | [ExceptionInfoGen/ExceptionInfoGen.scala&#35;L32-L53](../../ExceptionInfoGen/ExceptionInfoGen.scala#L32-L53) | active | [C15](#case-15), [C60](#case-60) | PASS: 2 |
| S-OBS-PORT-MAP | EI-OBS-PORT / open | [ExceptionInfoGen/ExceptionInfoGen.sv&#35;L59-L192](../../ExceptionInfoGen/ExceptionInfoGen.sv#L59-L192) | active | [C14](#case-14), [C61](#case-61) | PASS: 2 |
| S-OBS-PORT-OPEN | EI-OBS-PORT / open | [ExceptionInfoGen/ExceptionInfoGen.sv&#35;L59-L192](../../ExceptionInfoGen/ExceptionInfoGen.sv#L59-L192) | deferred / 缺生成配置/基线或 producer 连接资料确认 exceptionVec 裁剪与常量连接意图，且所有端口无 uopIdx/vstart/vl（M-PORT-CROP-OPEN、M-PORT-NO-UOPIDX）；由生成配置维护方与上游 producer 承接。 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-OBS-VALID-OPEN | EI-OBS-VALID / open | [ExceptionInfoGen/ExceptionInfoGen.scala&#35;L32-L53](../../ExceptionInfoGen/ExceptionInfoGen.scala#L32-L53) | deferred / 隐藏字段无导出端口且缺生成裁剪意图/消费者合同（M-OBS-VALID-MISSING、M-OBS-VSTART-VL-MISSING、M-OBS-IDENTITY-MISSING、M-OBS-INDISTINGUISHABLE）；由顶层集成/生成配置与消费者负责人承接。 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-OUT-CSR-ISOLATION | EI-OUT-PASS / inferred | [ExceptionInfoGen/ExceptionInfoGen.sv&#35;L1431-L1432](../../ExceptionInfoGen/ExceptionInfoGen.sv#L1431-L1432) | active | [C16](#case-16), [C42](#case-42), [C62](#case-62) | PASS: 3 |
| S-OUT-PASS-OPEN | EI-OUT-PASS / inferred | [ExceptionInfoGen/ExceptionInfoGen.sv&#35;L1431-L1432](../../ExceptionInfoGen/ExceptionInfoGen.sv#L1431-L1432) | deferred / 缺消费者有效采样协议与 vstart/vl 交付合同/生成裁剪意图（M-OUT-NO-HANDSHAKE、M-OUT-VSTART-VL）；由顶层集成/消费者协议负责人承接。 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-OUT-PASS-THRU | EI-OUT-PASS / inferred | [ExceptionInfoGen/ExceptionInfoGen.sv&#35;L1431-L1432](../../ExceptionInfoGen/ExceptionInfoGen.sv#L1431-L1432) | active | [C17](#case-17), [C43](#case-43), [C63](#case-63) | PASS: 3 |
| S-RESET-ASYNC | EI-RESET / open | [ExceptionInfoGen/ExceptionInfoGen.sv&#35;L466-L781](../../ExceptionInfoGen/ExceptionInfoGen.sv#L466-L781) | active | [C19](#case-19), [C64](#case-64) | PASS: 2 |
| S-RESET-OPEN | EI-RESET / open | [ExceptionInfoGen/ExceptionInfoGen.sv&#35;L466-L781](../../ExceptionInfoGen/ExceptionInfoGen.sv#L466-L781) | deferred / 缺上层复位/启动与合法采样合同、currentValid 导出/内部诊断确认及原生构建初始化宏配置（M-RESET-CURRENT-VALID-OBS、M-RESET-UNINIT-OUTPUT、M-RESET-CANCEL-BOUNDARY、M-RESET-ASYNC-OBS、M-RESET-MACRO-CONF）；由系统复位/启动负责人与构建配置维护方承接。 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-RESET-PULSE | EI-RESET / open | [ExceptionInfoGen/ExceptionInfoGen.sv&#35;L466-L781](../../ExceptionInfoGen/ExceptionInfoGen.sv#L466-L781) | active | [C18](#case-18), [C65](#case-65) | PASS: 2 |
| S-SEL-AGE-BOUNDARY | EI-SEL-OLDEST / inferred | [ExceptionInfoGen/ExceptionInfoGen.sv&#35;L981-L1408](../../ExceptionInfoGen/ExceptionInfoGen.sv#L981-L1408) | active | [C20](#case-20), [C44](#case-44), [C66](#case-66) | PASS: 3 |
| S-SEL-CROSS | EI-SEL-OLDEST / inferred | [ExceptionInfoGen/ExceptionInfoGen.sv&#35;L981-L1408](../../ExceptionInfoGen/ExceptionInfoGen.sv#L981-L1408) | active | [C21](#case-21), [C45](#case-45), [C67](#case-67) | PASS: 3 |
| S-SEL-GROUP | EI-SEL-OLDEST / inferred | [ExceptionInfoGen/ExceptionInfoGen.sv&#35;L981-L1408](../../ExceptionInfoGen/ExceptionInfoGen.sv#L981-L1408) | active | [C22](#case-22), [C46](#case-46), [C68](#case-68) | PASS: 3 |
| S-SEL-OLDEST-OPEN | EI-SEL-OLDEST / inferred | [ExceptionInfoGen/ExceptionInfoGen.sv&#35;L981-L1408](../../ExceptionInfoGen/ExceptionInfoGen.sv#L981-L1408) | deferred / 缺独立 RobPtr 循环年龄/isFormer 排序合同（M-SEL-AGE-ORACLE-OPEN）；由 RobPtr 负责人承接，确认后重审边界期望并复验。 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-SEL-TIE-OPEN | EI-SEL-TIE / open | [ExceptionInfoGen/SelectOldest.sv&#35;L100-L137](../../ExceptionInfoGen/SelectOldest.sv#L100-L137) | deferred / 缺独立 tie-break 顺序合同、uopIdx 裁剪基线与端口观察（M-TIE-GROUP-ORDER-OPEN、M-TIE-CROSS-ORDER-OPEN、M-TIE-UOPIDX-OPEN）；由设计负责人/生成配置维护方与上游 ROB 合同承接。 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-TIE-CROSS-GROUP | EI-SEL-TIE / open | [ExceptionInfoGen/SelectOldest.sv&#35;L100-L137](../../ExceptionInfoGen/SelectOldest.sv#L100-L137) | active | [C23](#case-23), [C69](#case-69) | PASS: 2 |
| S-TIE-SAME-GROUP | EI-SEL-TIE / open | [ExceptionInfoGen/SelectOldest.sv&#35;L100-L137](../../ExceptionInfoGen/SelectOldest.sv#L100-L137) | active | [C24](#case-24), [C70](#case-70) | PASS: 2 |
| S-VA-BOUNDARY | EI-VA-EXT / inferred | [ExceptionInfoGen/ExceptionInfoGen.sv&#35;L1409-L1430](../../ExceptionInfoGen/ExceptionInfoGen.sv#L1409-L1430) | active | [C25](#case-25), [C47](#case-47), [C71](#case-71) | PASS: 3 |
| S-VA-EXT-OPEN | EI-VA-EXT / inferred | [ExceptionInfoGen/ExceptionInfoGen.sv&#35;L1409-L1430](../../ExceptionInfoGen/ExceptionInfoGen.sv#L1409-L1430) | deferred / 缺架构/CSR 模式编码、非法编码语义与优先级合同（M-VA-ORACLE-OPEN、M-VA-INVALID-MODE、M-VA-INVALID-COMBINATION）；由架构/CSR 负责人承接。 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-VA-INVALID-CSR | EI-VA-EXT / inferred | [ExceptionInfoGen/ExceptionInfoGen.sv&#35;L1409-L1430](../../ExceptionInfoGen/ExceptionInfoGen.sv#L1409-L1430) | active | [C26](#case-26), [C48](#case-48), [C72](#case-72) | PASS: 3 |
| S-VA-MODE-SWEEP | EI-VA-EXT / inferred | [ExceptionInfoGen/ExceptionInfoGen.sv&#35;L1409-L1430](../../ExceptionInfoGen/ExceptionInfoGen.sv#L1409-L1430) | active | [C27](#case-27), [C49](#case-49), [C73](#case-73) | PASS: 3 |

### Bug 与逐例问题记录

失败用例数：0；本轮问题记录数：0。

### 逐例运行详情

按精确 nodeid 在 [cases.json](../results/20261226T070340Z-87481832/cases.json) 中查看完整阶段字段、采集文本和截断计数。场景标签引用上方计划合同。本轮回执不证明实现状态、判据独立性、激励已接受或逐 UID 义务已完成。采集消息不会被解析为比较、完成状态或有效种子证据。波形链接也不证明波形已分析或文件仍可用。

<a id="case-1"></a>

<details><summary>C1 · PASS · tests/test&#95;api&#95;smoke&#95;selftest.py::test&#95;four&#95;event&#95;api&#95;smoke</summary>

- 设施自检：true；角色：envcheck；场景标签：—
- 声明的原生种子：44741；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTExceptionInfoGen; instance: main/dut-0; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.034828545060008764 | not recorded |
| call | passed | 0.019686643034219742 | not recorded |
| teardown | passed | 0.04030365706421435 | not recorded |

</details>

<a id="case-2"></a>

<details><summary>C2 · PASS · tests/test&#95;api&#95;smoke&#95;selftest.py::test&#95;transaction&#95;validation&#95;unknown&#95;missing&#95;ranges</summary>

- 设施自检：true；角色：envcheck；场景标签：—
- 声明的原生种子：not recorded；回执未证明实际生效的原生种子。
- 未登记原生 DUT，不推定该用例获得原生执行证明。

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00040916609577834606 | not recorded |
| call | passed | 0.0006941070314496756 | not recorded |
| teardown | passed | 0.00024227704852819443 | not recorded |

</details>

<a id="case-3"></a>

<details><summary>C3 · PASS · tests/test&#95;basic&#95;api.py::test&#95;basic&#95;api</summary>

- 设施自检：false；角色：api；场景标签：S-ADMIT-PAYLOAD
- 声明的原生种子：44741；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTExceptionInfoGen; instance: main/dut-1; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29
- 波形：[results/20261226T070340Z-87481832/waveforms/main/dut-1.fst](../results/20261226T070340Z-87481832/waveforms/main/dut-1.fst)；DUT：class: DUTExceptionInfoGen; instance: main/dut-1; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02703024516813457 | not recorded |
| call | passed | 0.020398727152496576 | not recorded |
| teardown | passed | 0.04393185395747423 | not recorded |

</details>

<a id="case-4"></a>

<details><summary>C4 · PASS · tests/test&#95;coverage&#95;closure.py::test&#95;cov&#95;admit</summary>

- 设施自检：false；角色：—；场景标签：S-ADMIT-PORT-BASICS
- 声明的原生种子：44741；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTExceptionInfoGen; instance: main/dut-2; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29
- 波形：[results/20261226T070340Z-87481832/waveforms/main/dut-2.fst](../results/20261226T070340Z-87481832/waveforms/main/dut-2.fst)；DUT：class: DUTExceptionInfoGen; instance: main/dut-2; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02644944516941905 | not recorded |
| call | passed | 0.35251300199888647 | not recorded |
| teardown | passed | 0.043905325001105666 | not recorded |

</details>

<a id="case-5"></a>

<details><summary>C5 · PASS · tests/test&#95;coverage&#95;closure.py::test&#95;cov&#95;admit&#95;concurrent</summary>

- 设施自检：false；角色：—；场景标签：S-ADMIT-CONCURRENT
- 声明的原生种子：44741；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTExceptionInfoGen; instance: main/dut-4; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29
- 波形：[results/20261226T070340Z-87481832/waveforms/main/dut-4.fst](../results/20261226T070340Z-87481832/waveforms/main/dut-4.fst)；DUT：class: DUTExceptionInfoGen; instance: main/dut-4; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026496721897274256 | not recorded |
| call | passed | 0.01851124013774097 | not recorded |
| teardown | passed | 0.04194886307232082 | not recorded |

</details>

<a id="case-6"></a>

<details><summary>C6 · PASS · tests/test&#95;coverage&#95;closure.py::test&#95;cov&#95;admit&#95;payload</summary>

- 设施自检：false；角色：—；场景标签：S-ADMIT-PAYLOAD
- 声明的原生种子：44741；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTExceptionInfoGen; instance: main/dut-3; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29
- 波形：[results/20261226T070340Z-87481832/waveforms/main/dut-3.fst](../results/20261226T070340Z-87481832/waveforms/main/dut-3.fst)；DUT：class: DUTExceptionInfoGen; instance: main/dut-3; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026468458119779825 | not recorded |
| call | passed | 0.048500086879357696 | not recorded |
| teardown | passed | 0.0434340531937778 | not recorded |

</details>

<a id="case-7"></a>

<details><summary>C7 · PASS · tests/test&#95;coverage&#95;closure.py::test&#95;cov&#95;flush</summary>

- 设施自检：false；角色：—；场景标签：S-FLUSH-RELATION
- 声明的原生种子：44741；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTExceptionInfoGen; instance: main/dut-7; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29
- 波形：[results/20261226T070340Z-87481832/waveforms/main/dut-7.fst](../results/20261226T070340Z-87481832/waveforms/main/dut-7.fst)；DUT：class: DUTExceptionInfoGen; instance: main/dut-7; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026346245082095265 | not recorded |
| call | passed | 0.10110942809842527 | not recorded |
| teardown | passed | 0.044550641905516386 | not recorded |

</details>

<a id="case-8"></a>

<details><summary>C8 · PASS · tests/test&#95;coverage&#95;closure.py::test&#95;cov&#95;flush&#95;stages</summary>

- 设施自检：false；角色：—；场景标签：S-FLUSH-STAGES
- 声明的原生种子：44741；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTExceptionInfoGen; instance: main/dut-8; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29
- 波形：[results/20261226T070340Z-87481832/waveforms/main/dut-8.fst](../results/20261226T070340Z-87481832/waveforms/main/dut-8.fst)；DUT：class: DUTExceptionInfoGen; instance: main/dut-8; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02732477500103414 | not recorded |
| call | passed | 0.12076293700374663 | not recorded |
| teardown | passed | 0.0439949119463563 | not recorded |

</details>

<a id="case-9"></a>

<details><summary>C9 · PASS · tests/test&#95;coverage&#95;closure.py::test&#95;cov&#95;flush&#95;wrap</summary>

- 设施自检：false；角色：—；场景标签：S-FLUSH-WRAP
- 声明的原生种子：44741；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTExceptionInfoGen; instance: main/dut-9; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29
- 波形：[results/20261226T070340Z-87481832/waveforms/main/dut-9.fst](../results/20261226T070340Z-87481832/waveforms/main/dut-9.fst)；DUT：class: DUTExceptionInfoGen; instance: main/dut-9; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026642601937055588 | not recorded |
| call | passed | 0.1429019491188228 | not recorded |
| teardown | passed | 0.04402813198976219 | not recorded |

</details>

<a id="case-10"></a>

<details><summary>C10 · PASS · tests/test&#95;coverage&#95;closure.py::test&#95;cov&#95;hist&#95;clear&#95;load</summary>

- 设施自检：false；角色：—；场景标签：S-HIST-CLEAR-LOAD
- 声明的原生种子：44741；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTExceptionInfoGen; instance: main/dut-16; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29
- 波形：[results/20261226T070340Z-87481832/waveforms/main/dut-16.fst](../results/20261226T070340Z-87481832/waveforms/main/dut-16.fst)；DUT：class: DUTExceptionInfoGen; instance: main/dut-16; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027284087846055627 | not recorded |
| call | passed | 0.020463749999180436 | not recorded |
| teardown | passed | 0.04353629378601909 | not recorded |

</details>

<a id="case-11"></a>

<details><summary>C11 · PASS · tests/test&#95;coverage&#95;closure.py::test&#95;cov&#95;hist&#95;redirect&#95;conflict</summary>

- 设施自检：false；角色：—；场景标签：S-HIST-REDIRECT-CONFLICT
- 声明的原生种子：44741；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTExceptionInfoGen; instance: main/dut-17; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29
- 波形：[results/20261226T070340Z-87481832/waveforms/main/dut-17.fst](../results/20261226T070340Z-87481832/waveforms/main/dut-17.fst)；DUT：class: DUTExceptionInfoGen; instance: main/dut-17; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0277578909881413 | not recorded |
| call | passed | 0.0644242491107434 | not recorded |
| teardown | passed | 0.04368149698711932 | not recorded |

</details>

<a id="case-12"></a>

<details><summary>C12 · PASS · tests/test&#95;coverage&#95;closure.py::test&#95;cov&#95;hist&#95;replace&#95;hold</summary>

- 设施自检：false；角色：—；场景标签：S-HIST-REPLACE-HOLD
- 声明的原生种子：44741；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTExceptionInfoGen; instance: main/dut-15; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29
- 波形：[results/20261226T070340Z-87481832/waveforms/main/dut-15.fst](../results/20261226T070340Z-87481832/waveforms/main/dut-15.fst)；DUT：class: DUTExceptionInfoGen; instance: main/dut-15; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026424973970279098 | not recorded |
| call | passed | 0.03649903507903218 | not recorded |
| teardown | passed | 0.5429205971304327 | not recorded |

</details>

<a id="case-13"></a>

<details><summary>C13 · PASS · tests/test&#95;coverage&#95;closure.py::test&#95;cov&#95;obs&#95;const</summary>

- 设施自检：false；角色：—；场景标签：S-OBS-CONST-OBSERVABLE
- 声明的原生种子：44741；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTExceptionInfoGen; instance: main/dut-6; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29
- 波形：[results/20261226T070340Z-87481832/waveforms/main/dut-6.fst](../results/20261226T070340Z-87481832/waveforms/main/dut-6.fst)；DUT：class: DUTExceptionInfoGen; instance: main/dut-6; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026749926153570414 | not recorded |
| call | passed | 0.04451855202205479 | not recorded |
| teardown | passed | 0.0430274719838053 | not recorded |

</details>

<a id="case-14"></a>

<details><summary>C14 · PASS · tests/test&#95;coverage&#95;closure.py::test&#95;cov&#95;obs&#95;port</summary>

- 设施自检：false；角色：—；场景标签：S-OBS-PORT-MAP
- 声明的原生种子：44741；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTExceptionInfoGen; instance: main/dut-5; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29
- 波形：[results/20261226T070340Z-87481832/waveforms/main/dut-5.fst](../results/20261226T070340Z-87481832/waveforms/main/dut-5.fst)；DUT：class: DUTExceptionInfoGen; instance: main/dut-5; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026563569903373718 | not recorded |
| call | passed | 0.058173330035060644 | not recorded |
| teardown | passed | 0.04473183490335941 | not recorded |

</details>

<a id="case-15"></a>

<details><summary>C15 · PASS · tests/test&#95;coverage&#95;closure.py::test&#95;cov&#95;obs&#95;valid</summary>

- 设施自检：false；角色：—；场景标签：S-OBS-MISSING-FIELDS
- 声明的原生种子：44741；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTExceptionInfoGen; instance: main/dut-25; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29
- 波形：[results/20261226T070340Z-87481832/waveforms/main/dut-25.fst](../results/20261226T070340Z-87481832/waveforms/main/dut-25.fst)；DUT：class: DUTExceptionInfoGen; instance: main/dut-25; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02713058702647686 | not recorded |
| call | passed | 0.030344089958816767 | not recorded |
| teardown | passed | 0.0437848218716681 | not recorded |

</details>

<a id="case-16"></a>

<details><summary>C16 · PASS · tests/test&#95;coverage&#95;closure.py::test&#95;cov&#95;out&#95;csr&#95;isolation</summary>

- 设施自检：false；角色：—；场景标签：S-OUT-CSR-ISOLATION
- 声明的原生种子：44741；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTExceptionInfoGen; instance: main/dut-24; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29
- 波形：[results/20261226T070340Z-87481832/waveforms/main/dut-24.fst](../results/20261226T070340Z-87481832/waveforms/main/dut-24.fst)；DUT：class: DUTExceptionInfoGen; instance: main/dut-24; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02733228402212262 | not recorded |
| call | passed | 0.020202487939968705 | not recorded |
| teardown | passed | 0.043458400992676616 | not recorded |

</details>

<a id="case-17"></a>

<details><summary>C17 · PASS · tests/test&#95;coverage&#95;closure.py::test&#95;cov&#95;out&#95;pass</summary>

- 设施自检：false；角色：—；场景标签：S-OUT-PASS-THRU
- 声明的原生种子：44741；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTExceptionInfoGen; instance: main/dut-23; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29
- 波形：[results/20261226T070340Z-87481832/waveforms/main/dut-23.fst](../results/20261226T070340Z-87481832/waveforms/main/dut-23.fst)；DUT：class: DUTExceptionInfoGen; instance: main/dut-23; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026893021073192358 | not recorded |
| call | passed | 0.035612738924100995 | not recorded |
| teardown | passed | 0.043960892129689455 | not recorded |

</details>

<a id="case-18"></a>

<details><summary>C18 · PASS · tests/test&#95;coverage&#95;closure.py::test&#95;cov&#95;reset</summary>

- 设施自检：false；角色：—；场景标签：S-RESET-PULSE
- 声明的原生种子：44741；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTExceptionInfoGen; instance: main/dut-18; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29
- 波形：[results/20261226T070340Z-87481832/waveforms/main/dut-18.fst](../results/20261226T070340Z-87481832/waveforms/main/dut-18.fst)；DUT：class: DUTExceptionInfoGen; instance: main/dut-18; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.028467288939282298 | not recorded |
| call | passed | 0.03306011017411947 | not recorded |
| teardown | passed | 0.0444004968740046 | not recorded |

</details>

<a id="case-19"></a>

<details><summary>C19 · PASS · tests/test&#95;coverage&#95;closure.py::test&#95;cov&#95;reset&#95;async</summary>

- 设施自检：false；角色：—；场景标签：S-RESET-ASYNC
- 声明的原生种子：44741；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTExceptionInfoGen; instance: main/dut-19; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29
- 波形：[results/20261226T070340Z-87481832/waveforms/main/dut-19.fst](../results/20261226T070340Z-87481832/waveforms/main/dut-19.fst)；DUT：class: DUTExceptionInfoGen; instance: main/dut-19; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026674919994547963 | not recorded |
| call | passed | 0.044883950147777796 | not recorded |
| teardown | passed | 0.04415733506903052 | not recorded |

</details>

<a id="case-20"></a>

<details><summary>C20 · PASS · tests/test&#95;coverage&#95;closure.py::test&#95;cov&#95;select&#95;age</summary>

- 设施自检：false；角色：—；场景标签：S-SEL-AGE-BOUNDARY
- 声明的原生种子：44741；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTExceptionInfoGen; instance: main/dut-12; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29
- 波形：[results/20261226T070340Z-87481832/waveforms/main/dut-12.fst](../results/20261226T070340Z-87481832/waveforms/main/dut-12.fst)；DUT：class: DUTExceptionInfoGen; instance: main/dut-12; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026941662887111306 | not recorded |
| call | passed | 0.129172429908067 | not recorded |
| teardown | passed | 0.04361345199868083 | not recorded |

</details>

<a id="case-21"></a>

<details><summary>C21 · PASS · tests/test&#95;coverage&#95;closure.py::test&#95;cov&#95;select&#95;cross</summary>

- 设施自检：false；角色：—；场景标签：S-SEL-CROSS
- 声明的原生种子：44741；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTExceptionInfoGen; instance: main/dut-11; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29
- 波形：[results/20261226T070340Z-87481832/waveforms/main/dut-11.fst](../results/20261226T070340Z-87481832/waveforms/main/dut-11.fst)；DUT：class: DUTExceptionInfoGen; instance: main/dut-11; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02817887905985117 | not recorded |
| call | passed | 0.06644112803041935 | not recorded |
| teardown | passed | 0.04571837210096419 | not recorded |

</details>

<a id="case-22"></a>

<details><summary>C22 · PASS · tests/test&#95;coverage&#95;closure.py::test&#95;cov&#95;select&#95;group</summary>

- 设施自检：false；角色：—；场景标签：S-SEL-GROUP
- 声明的原生种子：44741；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTExceptionInfoGen; instance: main/dut-10; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29
- 波形：[results/20261226T070340Z-87481832/waveforms/main/dut-10.fst](../results/20261226T070340Z-87481832/waveforms/main/dut-10.fst)；DUT：class: DUTExceptionInfoGen; instance: main/dut-10; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026912166038528085 | not recorded |
| call | passed | 0.06599485594779253 | not recorded |
| teardown | passed | 0.04374155309051275 | not recorded |

</details>

<a id="case-23"></a>

<details><summary>C23 · PASS · tests/test&#95;coverage&#95;closure.py::test&#95;cov&#95;tie&#95;cross&#95;group</summary>

- 设施自检：false；角色：—；场景标签：S-TIE-CROSS-GROUP
- 声明的原生种子：44741；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTExceptionInfoGen; instance: main/dut-14; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29
- 波形：[results/20261226T070340Z-87481832/waveforms/main/dut-14.fst](../results/20261226T070340Z-87481832/waveforms/main/dut-14.fst)；DUT：class: DUTExceptionInfoGen; instance: main/dut-14; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02711019106209278 | not recorded |
| call | passed | 0.034217147855088115 | not recorded |
| teardown | passed | 0.044018565909937024 | not recorded |

</details>

<a id="case-24"></a>

<details><summary>C24 · PASS · tests/test&#95;coverage&#95;closure.py::test&#95;cov&#95;tie&#95;same&#95;group</summary>

- 设施自检：false；角色：—；场景标签：S-TIE-SAME-GROUP
- 声明的原生种子：44741；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTExceptionInfoGen; instance: main/dut-13; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29
- 波形：[results/20261226T070340Z-87481832/waveforms/main/dut-13.fst](../results/20261226T070340Z-87481832/waveforms/main/dut-13.fst)；DUT：class: DUTExceptionInfoGen; instance: main/dut-13; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027600553119555116 | not recorded |
| call | passed | 0.0342970781493932 | not recorded |
| teardown | passed | 0.04563457006588578 | not recorded |

</details>

<a id="case-25"></a>

<details><summary>C25 · PASS · tests/test&#95;coverage&#95;closure.py::test&#95;cov&#95;va&#95;boundary</summary>

- 设施自检：false；角色：—；场景标签：S-VA-BOUNDARY
- 声明的原生种子：44741；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTExceptionInfoGen; instance: main/dut-21; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29
- 波形：[results/20261226T070340Z-87481832/waveforms/main/dut-21.fst](../results/20261226T070340Z-87481832/waveforms/main/dut-21.fst)；DUT：class: DUTExceptionInfoGen; instance: main/dut-21; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02695621200837195 | not recorded |
| call | passed | 0.0579009170178324 | not recorded |
| teardown | passed | 0.04494811990298331 | not recorded |

</details>

<a id="case-26"></a>

<details><summary>C26 · PASS · tests/test&#95;coverage&#95;closure.py::test&#95;cov&#95;va&#95;invalid&#95;csr</summary>

- 设施自检：false；角色：—；场景标签：S-VA-INVALID-CSR
- 声明的原生种子：44741；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTExceptionInfoGen; instance: main/dut-22; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29
- 波形：[results/20261226T070340Z-87481832/waveforms/main/dut-22.fst](../results/20261226T070340Z-87481832/waveforms/main/dut-22.fst)；DUT：class: DUTExceptionInfoGen; instance: main/dut-22; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027306343894451857 | not recorded |
| call | passed | 0.03737473604269326 | not recorded |
| teardown | passed | 0.04406670108437538 | not recorded |

</details>

<a id="case-27"></a>

<details><summary>C27 · PASS · tests/test&#95;coverage&#95;closure.py::test&#95;cov&#95;va&#95;mode&#95;sweep</summary>

- 设施自检：false；角色：—；场景标签：S-VA-MODE-SWEEP
- 声明的原生种子：44741；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTExceptionInfoGen; instance: main/dut-20; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29
- 波形：[results/20261226T070340Z-87481832/waveforms/main/dut-20.fst](../results/20261226T070340Z-87481832/waveforms/main/dut-20.fst)；DUT：class: DUTExceptionInfoGen; instance: main/dut-20; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026736211962997913 | not recorded |
| call | passed | 0.08890352491289377 | not recorded |
| teardown | passed | 0.04628812801092863 | not recorded |

</details>

<a id="case-28"></a>

<details><summary>C28 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;known&#95;good&#95;and&#95;single&#95;field&#95;errors</summary>

- 设施自检：true；角色：envcheck；场景标签：—
- 声明的原生种子：not recorded；回执未证明实际生效的原生种子。
- 未登记原生 DUT，不推定该用例获得原生执行证明。

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00015721609815955162 | not recorded |
| call | passed | 0.00046141305938363075 | not recorded |
| teardown | passed | 0.00022668391466140747 | not recorded |

</details>

<a id="case-29"></a>

<details><summary>C29 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;width&#95;crop&#95;and&#95;restored&#95;bit&#95;control</summary>

- 设施自检：true；角色：envcheck；场景标签：—
- 声明的原生种子：not recorded；回执未证明实际生效的原生种子。
- 未登记原生 DUT，不推定该用例获得原生执行证明。

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00010805809870362282 | not recorded |
| call | passed | 0.00033271010033786297 | not recorded |
| teardown | passed | 0.00019267387688159943 | not recorded |

</details>

<a id="case-30"></a>

<details><summary>C30 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;coverage&#95;sampling&#95;entry</summary>

- 设施自检：true；角色：envcheck；场景标签：—
- 声明的原生种子：44741；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTExceptionInfoGen; instance: main/dut-28; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026175691979005933 | not recorded |
| call | passed | 0.0008263280615210533 | not recorded |
| teardown | passed | 0.03765505785122514 | not recorded |

</details>

<a id="case-31"></a>

<details><summary>C31 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;fixture&#95;combinational&#95;csr&#95;known&#95;answer</summary>

- 设施自检：true；角色：envcheck；场景标签：—
- 声明的原生种子：44741；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTExceptionInfoGen; instance: main/dut-27; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026213760022073984 | not recorded |
| call | passed | 0.019269024021923542 | not recorded |
| teardown | passed | 0.038785618962720037 | not recorded |

</details>

<a id="case-32"></a>

<details><summary>C32 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;fixture&#95;known&#95;good&#95;and&#95;bad</summary>

- 设施自检：true；角色：envcheck；场景标签：—
- 声明的原生种子：44741；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTExceptionInfoGen; instance: main/dut-26; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.025556148029863834 | not recorded |
| call | passed | 0.05326185096055269 | not recorded |
| teardown | passed | 0.04151967912912369 | not recorded |

</details>

<a id="case-33"></a>

<details><summary>C33 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;admit&#95;concurrent</summary>

- 设施自检：false；角色：random；场景标签：S-ADMIT-CONCURRENT
- 声明的原生种子：44741；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTExceptionInfoGen; instance: main/dut-31; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29
- 波形：[results/20261226T070340Z-87481832/waveforms/main/dut-31.fst](../results/20261226T070340Z-87481832/waveforms/main/dut-31.fst)；DUT：class: DUTExceptionInfoGen; instance: main/dut-31; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027811271138489246 | not recorded |
| call | passed | 0.16398336016573012 | not recorded |
| teardown | passed | 0.5520624828059226 | not recorded |

</details>

<a id="case-34"></a>

<details><summary>C34 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;admit&#95;payload</summary>

- 设施自检：false；角色：random；场景标签：S-ADMIT-PAYLOAD
- 声明的原生种子：44741；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTExceptionInfoGen; instance: main/dut-30; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29
- 波形：[results/20261226T070340Z-87481832/waveforms/main/dut-30.fst](../results/20261226T070340Z-87481832/waveforms/main/dut-30.fst)；DUT：class: DUTExceptionInfoGen; instance: main/dut-30; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026817805133759975 | not recorded |
| call | passed | 0.1691479010041803 | not recorded |
| teardown | passed | 0.049983486998826265 | not recorded |

</details>

<a id="case-35"></a>

<details><summary>C35 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;admit&#95;port&#95;basics</summary>

- 设施自检：false；角色：random；场景标签：S-ADMIT-PORT-BASICS
- 声明的原生种子：44741；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTExceptionInfoGen; instance: main/dut-29; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29
- 波形：[results/20261226T070340Z-87481832/waveforms/main/dut-29.fst](../results/20261226T070340Z-87481832/waveforms/main/dut-29.fst)；DUT：class: DUTExceptionInfoGen; instance: main/dut-29; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026915745111182332 | not recorded |
| call | passed | 0.2289603389799595 | not recorded |
| teardown | passed | 0.04456639802083373 | not recorded |

</details>

<a id="case-36"></a>

<details><summary>C36 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;flush&#95;relation</summary>

- 设施自检：false；角色：random；场景标签：S-FLUSH-RELATION
- 声明的原生种子：44741；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTExceptionInfoGen; instance: main/dut-32; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29
- 波形：[results/20261226T070340Z-87481832/waveforms/main/dut-32.fst](../results/20261226T070340Z-87481832/waveforms/main/dut-32.fst)；DUT：class: DUTExceptionInfoGen; instance: main/dut-32; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02761785313487053 | not recorded |
| call | passed | 0.16941711003892124 | not recorded |
| teardown | passed | 0.04450204991735518 | not recorded |

</details>

<a id="case-37"></a>

<details><summary>C37 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;flush&#95;stages</summary>

- 设施自检：false；角色：random；场景标签：S-FLUSH-STAGES
- 声明的原生种子：44741；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTExceptionInfoGen; instance: main/dut-33; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29
- 波形：[results/20261226T070340Z-87481832/waveforms/main/dut-33.fst](../results/20261226T070340Z-87481832/waveforms/main/dut-33.fst)；DUT：class: DUTExceptionInfoGen; instance: main/dut-33; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.028733161045238376 | not recorded |
| call | passed | 0.1675365010742098 | not recorded |
| teardown | passed | 0.04466025694273412 | not recorded |

</details>

<a id="case-38"></a>

<details><summary>C38 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;flush&#95;wrap</summary>

- 设施自检：false；角色：random；场景标签：S-FLUSH-WRAP
- 声明的原生种子：44741；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTExceptionInfoGen; instance: main/dut-34; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29
- 波形：[results/20261226T070340Z-87481832/waveforms/main/dut-34.fst](../results/20261226T070340Z-87481832/waveforms/main/dut-34.fst)；DUT：class: DUTExceptionInfoGen; instance: main/dut-34; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02768041891977191 | not recorded |
| call | passed | 0.1709425312001258 | not recorded |
| teardown | passed | 0.043952811043709517 | not recorded |

</details>

<a id="case-39"></a>

<details><summary>C39 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;hist&#95;clear&#95;load</summary>

- 设施自检：false；角色：random；场景标签：S-HIST-CLEAR-LOAD
- 声明的原生种子：44741；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTExceptionInfoGen; instance: main/dut-39; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29
- 波形：[results/20261226T070340Z-87481832/waveforms/main/dut-39.fst](../results/20261226T070340Z-87481832/waveforms/main/dut-39.fst)；DUT：class: DUTExceptionInfoGen; instance: main/dut-39; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027342842193320394 | not recorded |
| call | passed | 0.12710988195613027 | not recorded |
| teardown | passed | 0.04471387783996761 | not recorded |

</details>

<a id="case-40"></a>

<details><summary>C40 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;hist&#95;redirect&#95;conflict</summary>

- 设施自检：false；角色：random；场景标签：S-HIST-REDIRECT-CONFLICT
- 声明的原生种子：44741；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTExceptionInfoGen; instance: main/dut-40; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29
- 波形：[results/20261226T070340Z-87481832/waveforms/main/dut-40.fst](../results/20261226T070340Z-87481832/waveforms/main/dut-40.fst)；DUT：class: DUTExceptionInfoGen; instance: main/dut-40; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026862103026360273 | not recorded |
| call | passed | 0.15257336385548115 | not recorded |
| teardown | passed | 0.04527025297284126 | not recorded |

</details>

<a id="case-41"></a>

<details><summary>C41 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;hist&#95;replace&#95;hold</summary>

- 设施自检：false；角色：random；场景标签：S-HIST-REPLACE-HOLD
- 声明的原生种子：44741；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTExceptionInfoGen; instance: main/dut-38; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29
- 波形：[results/20261226T070340Z-87481832/waveforms/main/dut-38.fst](../results/20261226T070340Z-87481832/waveforms/main/dut-38.fst)；DUT：class: DUTExceptionInfoGen; instance: main/dut-38; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02751056384295225 | not recorded |
| call | passed | 0.02913298993371427 | not recorded |
| teardown | passed | 0.04381733201444149 | not recorded |

</details>

<a id="case-42"></a>

<details><summary>C42 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;out&#95;csr&#95;isolation</summary>

- 设施自检：false；角色：random；场景标签：S-OUT-CSR-ISOLATION
- 声明的原生种子：44741；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTExceptionInfoGen; instance: main/dut-45; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29
- 波形：[results/20261226T070340Z-87481832/waveforms/main/dut-45.fst](../results/20261226T070340Z-87481832/waveforms/main/dut-45.fst)；DUT：class: DUTExceptionInfoGen; instance: main/dut-45; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02735679200850427 | not recorded |
| call | passed | 0.10293862107209861 | not recorded |
| teardown | passed | 0.04420717200264335 | not recorded |

</details>

<a id="case-43"></a>

<details><summary>C43 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;out&#95;pass&#95;thru</summary>

- 设施自检：false；角色：random；场景标签：S-OUT-PASS-THRU
- 声明的原生种子：44741；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTExceptionInfoGen; instance: main/dut-44; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29
- 波形：[results/20261226T070340Z-87481832/waveforms/main/dut-44.fst](../results/20261226T070340Z-87481832/waveforms/main/dut-44.fst)；DUT：class: DUTExceptionInfoGen; instance: main/dut-44; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02734148083254695 | not recorded |
| call | passed | 0.14782550185918808 | not recorded |
| teardown | passed | 0.04690678510814905 | not recorded |

</details>

<a id="case-44"></a>

<details><summary>C44 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;select&#95;age&#95;boundary</summary>

- 设施自检：false；角色：random；场景标签：S-SEL-AGE-BOUNDARY
- 声明的原生种子：44741；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTExceptionInfoGen; instance: main/dut-37; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29
- 波形：[results/20261226T070340Z-87481832/waveforms/main/dut-37.fst](../results/20261226T070340Z-87481832/waveforms/main/dut-37.fst)；DUT：class: DUTExceptionInfoGen; instance: main/dut-37; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027343699941411614 | not recorded |
| call | passed | 0.19376425095833838 | not recorded |
| teardown | passed | 0.0459243250079453 | not recorded |

</details>

<a id="case-45"></a>

<details><summary>C45 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;select&#95;cross</summary>

- 设施自检：false；角色：random；场景标签：S-SEL-CROSS
- 声明的原生种子：44741；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTExceptionInfoGen; instance: main/dut-36; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29
- 波形：[results/20261226T070340Z-87481832/waveforms/main/dut-36.fst](../results/20261226T070340Z-87481832/waveforms/main/dut-36.fst)；DUT：class: DUTExceptionInfoGen; instance: main/dut-36; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.028205052949488163 | not recorded |
| call | passed | 0.16109969397075474 | not recorded |
| teardown | passed | 0.04459277191199362 | not recorded |

</details>

<a id="case-46"></a>

<details><summary>C46 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;select&#95;group</summary>

- 设施自检：false；角色：random；场景标签：S-SEL-GROUP
- 声明的原生种子：44741；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTExceptionInfoGen; instance: main/dut-35; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29
- 波形：[results/20261226T070340Z-87481832/waveforms/main/dut-35.fst](../results/20261226T070340Z-87481832/waveforms/main/dut-35.fst)；DUT：class: DUTExceptionInfoGen; instance: main/dut-35; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026656019035726786 | not recorded |
| call | passed | 0.208618019009009 | not recorded |
| teardown | passed | 0.04412635997869074 | not recorded |

</details>

<a id="case-47"></a>

<details><summary>C47 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;va&#95;boundary</summary>

- 设施自检：false；角色：random；场景标签：S-VA-BOUNDARY
- 声明的原生种子：44741；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTExceptionInfoGen; instance: main/dut-42; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29
- 波形：[results/20261226T070340Z-87481832/waveforms/main/dut-42.fst](../results/20261226T070340Z-87481832/waveforms/main/dut-42.fst)；DUT：class: DUTExceptionInfoGen; instance: main/dut-42; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02732773218303919 | not recorded |
| call | passed | 0.10725008300505579 | not recorded |
| teardown | passed | 0.04470682400278747 | not recorded |

</details>

<a id="case-48"></a>

<details><summary>C48 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;va&#95;invalid&#95;csr</summary>

- 设施自检：false；角色：random；场景标签：S-VA-INVALID-CSR
- 声明的原生种子：44741；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTExceptionInfoGen; instance: main/dut-43; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29
- 波形：[results/20261226T070340Z-87481832/waveforms/main/dut-43.fst](../results/20261226T070340Z-87481832/waveforms/main/dut-43.fst)；DUT：class: DUTExceptionInfoGen; instance: main/dut-43; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02702491800300777 | not recorded |
| call | passed | 0.13023192714899778 | not recorded |
| teardown | passed | 0.044920267071574926 | not recorded |

</details>

<a id="case-49"></a>

<details><summary>C49 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;va&#95;mode&#95;sweep</summary>

- 设施自检：false；角色：random；场景标签：S-VA-MODE-SWEEP
- 声明的原生种子：44741；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTExceptionInfoGen; instance: main/dut-41; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29
- 波形：[results/20261226T070340Z-87481832/waveforms/main/dut-41.fst](../results/20261226T070340Z-87481832/waveforms/main/dut-41.fst)；DUT：class: DUTExceptionInfoGen; instance: main/dut-41; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026964218821376562 | not recorded |
| call | passed | 0.1061718761920929 | not recorded |
| teardown | passed | 0.04434839589521289 | not recorded |

</details>

<a id="case-50"></a>

<details><summary>C50 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;admit&#95;concurrent</summary>

- 设施自检：false；角色：—；场景标签：S-ADMIT-CONCURRENT
- 声明的原生种子：44741；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTExceptionInfoGen; instance: main/dut-47; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29
- 波形：[results/20261226T070340Z-87481832/waveforms/main/dut-47.fst](../results/20261226T070340Z-87481832/waveforms/main/dut-47.fst)；DUT：class: DUTExceptionInfoGen; instance: main/dut-47; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027279661037027836 | not recorded |
| call | passed | 0.026563535910099745 | not recorded |
| teardown | passed | 0.5574393190909177 | not recorded |

</details>

<a id="case-51"></a>

<details><summary>C51 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;admit&#95;payload&#95;extension</summary>

- 设施自检：false；角色：—；场景标签：S-ADMIT-PAYLOAD
- 声明的原生种子：44741；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTExceptionInfoGen; instance: main/dut-69; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29
- 波形：[results/20261226T070340Z-87481832/waveforms/main/dut-69.fst](../results/20261226T070340Z-87481832/waveforms/main/dut-69.fst)；DUT：class: DUTExceptionInfoGen; instance: main/dut-69; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027021291898563504 | not recorded |
| call | passed | 0.01638926612213254 | not recorded |
| teardown | passed | 0.04467340698465705 | not recorded |

</details>

<a id="case-52"></a>

<details><summary>C52 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;admit&#95;port&#95;basics</summary>

- 设施自检：false；角色：—；场景标签：S-ADMIT-PORT-BASICS
- 声明的原生种子：44741；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTExceptionInfoGen; instance: main/dut-46; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29
- 波形：[results/20261226T070340Z-87481832/waveforms/main/dut-46.fst](../results/20261226T070340Z-87481832/waveforms/main/dut-46.fst)；DUT：class: DUTExceptionInfoGen; instance: main/dut-46; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026826318819075823 | not recorded |
| call | passed | 0.5820312220603228 | not recorded |
| teardown | passed | 0.04697460099123418 | not recorded |

</details>

<a id="case-53"></a>

<details><summary>C53 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;flush&#95;relation</summary>

- 设施自检：false；角色：—；场景标签：S-FLUSH-RELATION
- 声明的原生种子：44741；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTExceptionInfoGen; instance: main/dut-48; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29
- 波形：[results/20261226T070340Z-87481832/waveforms/main/dut-48.fst](../results/20261226T070340Z-87481832/waveforms/main/dut-48.fst)；DUT：class: DUTExceptionInfoGen; instance: main/dut-48; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027765857055783272 | not recorded |
| call | passed | 0.10322762210853398 | not recorded |
| teardown | passed | 0.045705322874709964 | not recorded |

</details>

<a id="case-54"></a>

<details><summary>C54 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;flush&#95;stages</summary>

- 设施自检：false；角色：—；场景标签：S-FLUSH-STAGES
- 声明的原生种子：44741；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTExceptionInfoGen; instance: main/dut-49; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29
- 波形：[results/20261226T070340Z-87481832/waveforms/main/dut-49.fst](../results/20261226T070340Z-87481832/waveforms/main/dut-49.fst)；DUT：class: DUTExceptionInfoGen; instance: main/dut-49; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.028094460954889655 | not recorded |
| call | passed | 0.1019599218852818 | not recorded |
| teardown | passed | 0.048794141970574856 | not recorded |

</details>

<a id="case-55"></a>

<details><summary>C55 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;flush&#95;wrap</summary>

- 设施自检：false；角色：—；场景标签：S-FLUSH-WRAP
- 声明的原生种子：44741；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTExceptionInfoGen; instance: main/dut-50; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29
- 波形：[results/20261226T070340Z-87481832/waveforms/main/dut-50.fst](../results/20261226T070340Z-87481832/waveforms/main/dut-50.fst)；DUT：class: DUTExceptionInfoGen; instance: main/dut-50; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027864581905305386 | not recorded |
| call | passed | 0.1425896780565381 | not recorded |
| teardown | passed | 0.045212615048512816 | not recorded |

</details>

<a id="case-56"></a>

<details><summary>C56 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;hist&#95;clear&#95;load</summary>

- 设施自检：false；角色：—；场景标签：S-HIST-CLEAR-LOAD
- 声明的原生种子：44741；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTExceptionInfoGen; instance: main/dut-57; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29
- 波形：[results/20261226T070340Z-87481832/waveforms/main/dut-57.fst](../results/20261226T070340Z-87481832/waveforms/main/dut-57.fst)；DUT：class: DUTExceptionInfoGen; instance: main/dut-57; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027513011824339628 | not recorded |
| call | passed | 0.02455733297392726 | not recorded |
| teardown | passed | 0.04353802604600787 | not recorded |

</details>

<a id="case-57"></a>

<details><summary>C57 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;hist&#95;redirect&#95;conflict</summary>

- 设施自检：false；角色：—；场景标签：S-HIST-REDIRECT-CONFLICT
- 声明的原生种子：44741；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTExceptionInfoGen; instance: main/dut-58; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29
- 波形：[results/20261226T070340Z-87481832/waveforms/main/dut-58.fst](../results/20261226T070340Z-87481832/waveforms/main/dut-58.fst)；DUT：class: DUTExceptionInfoGen; instance: main/dut-58; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02717544394545257 | not recorded |
| call | passed | 0.04443806898780167 | not recorded |
| teardown | passed | 0.044717340962961316 | not recorded |

</details>

<a id="case-58"></a>

<details><summary>C58 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;hist&#95;replace&#95;hold</summary>

- 设施自检：false；角色：—；场景标签：S-HIST-REPLACE-HOLD
- 声明的原生种子：44741；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTExceptionInfoGen; instance: main/dut-56; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29
- 波形：[results/20261226T070340Z-87481832/waveforms/main/dut-56.fst](../results/20261226T070340Z-87481832/waveforms/main/dut-56.fst)；DUT：class: DUTExceptionInfoGen; instance: main/dut-56; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.028910042019560933 | not recorded |
| call | passed | 0.03844837914220989 | not recorded |
| teardown | passed | 0.04484003293327987 | not recorded |

</details>

<a id="case-59"></a>

<details><summary>C59 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;obs&#95;const&#95;observable</summary>

- 设施自检：false；角色：—；场景标签：S-OBS-CONST-OBSERVABLE
- 声明的原生种子：44741；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTExceptionInfoGen; instance: main/dut-68; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29
- 波形：[results/20261226T070340Z-87481832/waveforms/main/dut-68.fst](../results/20261226T070340Z-87481832/waveforms/main/dut-68.fst)；DUT：class: DUTExceptionInfoGen; instance: main/dut-68; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027459438890218735 | not recorded |
| call | passed | 0.04416907299309969 | not recorded |
| teardown | passed | 0.04521559597924352 | not recorded |

</details>

<a id="case-60"></a>

<details><summary>C60 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;obs&#95;missing&#95;fields</summary>

- 设施自检：false；角色：—；场景标签：S-OBS-MISSING-FIELDS
- 声明的原生种子：44741；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTExceptionInfoGen; instance: main/dut-66; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29
- 波形：[results/20261226T070340Z-87481832/waveforms/main/dut-66.fst](../results/20261226T070340Z-87481832/waveforms/main/dut-66.fst)；DUT：class: DUTExceptionInfoGen; instance: main/dut-66; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027628874173387885 | not recorded |
| call | passed | 0.03128746710717678 | not recorded |
| teardown | passed | 0.04606741317547858 | not recorded |

</details>

<a id="case-61"></a>

<details><summary>C61 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;obs&#95;port&#95;map</summary>

- 设施自检：false；角色：—；场景标签：S-OBS-PORT-MAP
- 声明的原生种子：44741；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTExceptionInfoGen; instance: main/dut-67; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29
- 波形：[results/20261226T070340Z-87481832/waveforms/main/dut-67.fst](../results/20261226T070340Z-87481832/waveforms/main/dut-67.fst)；DUT：class: DUTExceptionInfoGen; instance: main/dut-67; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027615297818556428 | not recorded |
| call | passed | 0.11616018996573985 | not recorded |
| teardown | passed | 0.04552602395415306 | not recorded |

</details>

<a id="case-62"></a>

<details><summary>C62 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;out&#95;csr&#95;isolation</summary>

- 设施自检：false；角色：—；场景标签：S-OUT-CSR-ISOLATION
- 声明的原生种子：44741；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTExceptionInfoGen; instance: main/dut-65; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29
- 波形：[results/20261226T070340Z-87481832/waveforms/main/dut-65.fst](../results/20261226T070340Z-87481832/waveforms/main/dut-65.fst)；DUT：class: DUTExceptionInfoGen; instance: main/dut-65; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02721925382502377 | not recorded |
| call | passed | 0.02568230195902288 | not recorded |
| teardown | passed | 0.05337444809265435 | not recorded |

</details>

<a id="case-63"></a>

<details><summary>C63 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;out&#95;pass&#95;thru</summary>

- 设施自检：false；角色：—；场景标签：S-OUT-PASS-THRU
- 声明的原生种子：44741；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTExceptionInfoGen; instance: main/dut-64; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29
- 波形：[results/20261226T070340Z-87481832/waveforms/main/dut-64.fst](../results/20261226T070340Z-87481832/waveforms/main/dut-64.fst)；DUT：class: DUTExceptionInfoGen; instance: main/dut-64; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.028145141899585724 | not recorded |
| call | passed | 0.03403728501871228 | not recorded |
| teardown | passed | 0.04522307380102575 | not recorded |

</details>

<a id="case-64"></a>

<details><summary>C64 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;reset&#95;async</summary>

- 设施自检：false；角色：—；场景标签：S-RESET-ASYNC
- 声明的原生种子：44741；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTExceptionInfoGen; instance: main/dut-60; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29
- 波形：[results/20261226T070340Z-87481832/waveforms/main/dut-60.fst](../results/20261226T070340Z-87481832/waveforms/main/dut-60.fst)；DUT：class: DUTExceptionInfoGen; instance: main/dut-60; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02726386208087206 | not recorded |
| call | passed | 0.043991556856781244 | not recorded |
| teardown | passed | 0.04409227683208883 | not recorded |

</details>

<a id="case-65"></a>

<details><summary>C65 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;reset&#95;pulse</summary>

- 设施自检：false；角色：—；场景标签：S-RESET-PULSE
- 声明的原生种子：44741；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTExceptionInfoGen; instance: main/dut-59; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29
- 波形：[results/20261226T070340Z-87481832/waveforms/main/dut-59.fst](../results/20261226T070340Z-87481832/waveforms/main/dut-59.fst)；DUT：class: DUTExceptionInfoGen; instance: main/dut-59; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027269924990832806 | not recorded |
| call | passed | 0.030896587064489722 | not recorded |
| teardown | passed | 0.04532784107141197 | not recorded |

</details>

<a id="case-66"></a>

<details><summary>C66 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;sel&#95;age&#95;boundary</summary>

- 设施自检：false；角色：—；场景标签：S-SEL-AGE-BOUNDARY
- 声明的原生种子：44741；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTExceptionInfoGen; instance: main/dut-53; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29
- 波形：[results/20261226T070340Z-87481832/waveforms/main/dut-53.fst](../results/20261226T070340Z-87481832/waveforms/main/dut-53.fst)；DUT：class: DUTExceptionInfoGen; instance: main/dut-53; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026905953884124756 | not recorded |
| call | passed | 0.14877051091752946 | not recorded |
| teardown | passed | 0.04612220800481737 | not recorded |

</details>

<a id="case-67"></a>

<details><summary>C67 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;sel&#95;cross</summary>

- 设施自检：false；角色：—；场景标签：S-SEL-CROSS
- 声明的原生种子：44741；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTExceptionInfoGen; instance: main/dut-52; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29
- 波形：[results/20261226T070340Z-87481832/waveforms/main/dut-52.fst](../results/20261226T070340Z-87481832/waveforms/main/dut-52.fst)；DUT：class: DUTExceptionInfoGen; instance: main/dut-52; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027482906123623252 | not recorded |
| call | passed | 0.06653068913146853 | not recorded |
| teardown | passed | 0.044174770126119256 | not recorded |

</details>

<a id="case-68"></a>

<details><summary>C68 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;sel&#95;group</summary>

- 设施自检：false；角色：—；场景标签：S-SEL-GROUP
- 声明的原生种子：44741；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTExceptionInfoGen; instance: main/dut-51; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29
- 波形：[results/20261226T070340Z-87481832/waveforms/main/dut-51.fst](../results/20261226T070340Z-87481832/waveforms/main/dut-51.fst)；DUT：class: DUTExceptionInfoGen; instance: main/dut-51; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027030895929783583 | not recorded |
| call | passed | 0.03487800410948694 | not recorded |
| teardown | passed | 0.046100351959466934 | not recorded |

</details>

<a id="case-69"></a>

<details><summary>C69 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;tie&#95;cross&#95;group</summary>

- 设施自检：false；角色：—；场景标签：S-TIE-CROSS-GROUP
- 声明的原生种子：44741；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTExceptionInfoGen; instance: main/dut-55; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29
- 波形：[results/20261226T070340Z-87481832/waveforms/main/dut-55.fst](../results/20261226T070340Z-87481832/waveforms/main/dut-55.fst)；DUT：class: DUTExceptionInfoGen; instance: main/dut-55; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027074925135821104 | not recorded |
| call | passed | 0.034318309975788 | not recorded |
| teardown | passed | 0.04436805914156139 | not recorded |

</details>

<a id="case-70"></a>

<details><summary>C70 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;tie&#95;same&#95;group</summary>

- 设施自检：false；角色：—；场景标签：S-TIE-SAME-GROUP
- 声明的原生种子：44741；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTExceptionInfoGen; instance: main/dut-54; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29
- 波形：[results/20261226T070340Z-87481832/waveforms/main/dut-54.fst](../results/20261226T070340Z-87481832/waveforms/main/dut-54.fst)；DUT：class: DUTExceptionInfoGen; instance: main/dut-54; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02760801394470036 | not recorded |
| call | passed | 0.03428883804008365 | not recorded |
| teardown | passed | 0.044247932033613324 | not recorded |

</details>

<a id="case-71"></a>

<details><summary>C71 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;va&#95;boundary</summary>

- 设施自检：false；角色：—；场景标签：S-VA-BOUNDARY
- 声明的原生种子：44741；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTExceptionInfoGen; instance: main/dut-62; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29
- 波形：[results/20261226T070340Z-87481832/waveforms/main/dut-62.fst](../results/20261226T070340Z-87481832/waveforms/main/dut-62.fst)；DUT：class: DUTExceptionInfoGen; instance: main/dut-62; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027720012003555894 | not recorded |
| call | passed | 0.07884533796459436 | not recorded |
| teardown | passed | 0.04639240214601159 | not recorded |

</details>

<a id="case-72"></a>

<details><summary>C72 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;va&#95;invalid&#95;csr</summary>

- 设施自检：false；角色：—；场景标签：S-VA-INVALID-CSR
- 声明的原生种子：44741；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTExceptionInfoGen; instance: main/dut-63; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29
- 波形：[results/20261226T070340Z-87481832/waveforms/main/dut-63.fst](../results/20261226T070340Z-87481832/waveforms/main/dut-63.fst)；DUT：class: DUTExceptionInfoGen; instance: main/dut-63; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02787363505922258 | not recorded |
| call | passed | 0.0368299288675189 | not recorded |
| teardown | passed | 0.5675983398687094 | not recorded |

</details>

<a id="case-73"></a>

<details><summary>C73 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;va&#95;mode&#95;sweep</summary>

- 设施自检：false；角色：—；场景标签：S-VA-MODE-SWEEP
- 声明的原生种子：44741；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTExceptionInfoGen; instance: main/dut-61; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：0dcd22077fe57035a1ba25d645d23153f316cb22f768777c75ebb99050165e29
- 波形：[results/20261226T070340Z-87481832/waveforms/main/dut-61.fst](../results/20261226T070340Z-87481832/waveforms/main/dut-61.fst)；DUT：class: DUTExceptionInfoGen; instance: main/dut-61; package: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-18@ExceptionInfoGen@toffee-ut@ut@ExceptionInfoGen&#95;continue/ut&#95;project/dut/ExceptionInfoGen/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027128699934110045 | not recorded |
| call | passed | 0.0642324099317193 | not recorded |
| teardown | passed | 0.04478882299736142 | not recorded |

</details>

### 运行来源与原始产物

- 记录的运行环境：python: /home/piyan/UCAgent-data-api/.venv/bin/python; toffee&#95;module: /home/piyan/UCAgent-data-api/.venv/lib/python3.12/site-packages/toffee/&#95;&#95;init&#95;&#95;.py; toffee&#95;version: 2.5.0; xcomm&#95;version: 2.1.0
- 记录的用例选择：keyword: ; markers: ; targets: tests
- 记录的退出码：0（不是硬件验收结论）
- 源码映射身份：files: 47; sha256: e86134df056f012899a6b15e08e785896a800afd3f496be8050e1dc20fab5b81

回执和清单保留源码哈希与构建身份。请求种子或声明种子相同，不能证明不同版本的原生激励完全相同。

- [results/20261226T070340Z-87481832/cases.json](../results/20261226T070340Z-87481832/cases.json)
- [results/20261226T070340Z-87481832/junit.xml](../results/20261226T070340Z-87481832/junit.xml)
- [results/20261226T070340Z-87481832/manifest.json](../results/20261226T070340Z-87481832/manifest.json)
- [results/20261226T070340Z-87481832/receipt.json](../results/20261226T070340Z-87481832/receipt.json)
- [results/20261226T070340Z-87481832/stderr.log](../results/20261226T070340Z-87481832/stderr.log)
- [results/20261226T070340Z-87481832/stdout.log](../results/20261226T070340Z-87481832/stdout.log)

<!-- toffee-ut-summary:end -->
