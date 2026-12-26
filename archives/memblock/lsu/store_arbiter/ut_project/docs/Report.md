
# Arbiter3_StoreStageIO 单元验证报告

<!-- toffee-ut-summary:start -->

## ToffeeUT 验证结果

**交付状态：INCOMPLETE**

- 本轮运行：[results/20261226T053220Z-3373ef7c](../results/20261226T053220Z-3373ef7c)
- 全量选择：true；请求种子：112514
- 工作区说明：[README.md](../../README.md)
- 机器摘要：[delivery-summary.json](delivery-summary.json)

用例按 pytest 精确节点 ID 统计。功能候选的筛选标签不证明已实现或已检查。退出码为 0、覆盖点命中或流程完成都不代表 DUT 硬件验收通过。

| 用例范围 | 总数 | 原始结果 |
|---|---:|---|
| 全部用例 | 15 | PASS: 15 |
| 功能候选 | 10 | PASS: 10 |
| 设施自检 | 5 | PASS: 5 |

### FG / FC / CK 验证进度

FG：4；FC：8；CK：8 （UNCERTAIN: 8）。

**已比较：41 / 41 个计划项（100.00%）** · PASS: 41。每个矩阵项只计一次，失败项仍计入。

| FG | FC | CK | 检查内容 | 已比较 / 计划 | 结果 | Toffee 覆盖 | 失败 CASE |
|---|---|---|---|---:|---|---|---|
| FG-ARBITRATION | R-PRIORITY | CK-PRIORITY | 与独立优先级参考模型按 valid 真值表及 entrance 编码比较，重点同拍有效时结果完整来自 in&#95;0，且两路均无效时 out&#95;valid=0。 | 4 / 4 | UNCERTAIN | [arbiter.arbitration / entrance&#95;value](../results/20261226T053220Z-3373ef7c/coverage.html), [arbiter.arbitration / out&#95;valid](../results/20261226T053220Z-3373ef7c/coverage.html), [arbiter.arbitration / stimulus&#95;mode](../results/20261226T053220Z-3373ef7c/coverage.html), [arbiter.arbitration / valid&#95;combo](../results/20261226T053220Z-3373ef7c/coverage.html) | — |
| FG-ARBITRATION | R-READY-BACKPRESSURE | CK-READY | 与独立模型 in&#95;1&#95;ready=&#126;in&#95;0&#95;valid、in&#95;0&#95;valid=&gt;out&#95;valid=1/entrance=0x1 比较，记录反压与无条件接收。 | 4 / 4 | UNCERTAIN | [arbiter.arbitration / in0&#95;accept&#95;state](../results/20261226T053220Z-3373ef7c/coverage.html), [arbiter.arbitration / in1&#95;handshake](../results/20261226T053220Z-3373ef7c/coverage.html), [arbiter.arbitration / in1&#95;ready](../results/20261226T053220Z-3373ef7c/coverage.html), [arbiter.arbitration / valid&#95;combo](../results/20261226T053220Z-3373ef7c/coverage.html) | — |
| FG-BUBBLE | R-BUBBLE | CK-BUBBLE | 与独立 bubble 常量表逐字段比较，结果标注为生成 RTL 候选语义（open）而非已确认架构义务。 | 4 / 4 | UNCERTAIN | [arbiter.bubble&#95;default / bubble&#95;entrance](../results/20261226T053220Z-3373ef7c/coverage.html), [arbiter.bubble&#95;default / bubble&#95;in1&#95;ready](../results/20261226T053220Z-3373ef7c/coverage.html), [arbiter.bubble&#95;default / bubble&#95;instrType](../results/20261226T053220Z-3373ef7c/coverage.html), [arbiter.bubble&#95;default / bubble&#95;mask](../results/20261226T053220Z-3373ef7c/coverage.html), [arbiter.bubble&#95;default / bubble&#95;out&#95;valid](../results/20261226T053220Z-3373ef7c/coverage.html), [arbiter.bubble&#95;default / bubble&#95;size](../results/20261226T053220Z-3373ef7c/coverage.html), [arbiter.bubble&#95;default / bubble&#95;zero&#95;field&#95;mask](../results/20261226T053220Z-3373ef7c/coverage.html) | — |
| FG-PAYLOAD | R-ISOLATION-GATED | CK-ISOLATION | 成对比较翻转前后输出必须相等，且 gated 字段在未选中源场景为 0；与独立隔离模型比较。 | 14 / 14 | UNCERTAIN | [arbiter.isolation&#95;gating / gated&#95;field](../results/20261226T053220Z-3373ef7c/coverage.html), [arbiter.isolation&#95;gating / gating&#95;condition](../results/20261226T053220Z-3373ef7c/coverage.html), [arbiter.isolation&#95;gating / gated&#95;field&#95;x&#95;condition](../results/20261226T053220Z-3373ef7c/coverage.html), [arbiter.isolation&#95;flip / unselected&#95;flip&#95;invariance](../results/20261226T053220Z-3373ef7c/coverage.html) | — |
| FG-PAYLOAD | R-OBS-IN1-FIELDS | CK-OBS-FIELDS | 记录实际观察并与端口/源码清单对账；在消费者合同确认前保持 open，不得把常量观察当作已确认需求通过。 | 4 / 4 | UNCERTAIN | [arbiter.observation&#95;fields / in0&#95;ssid&#95;observed](../results/20261226T053220Z-3373ef7c/coverage.html), [arbiter.observation&#95;fields / in0&#95;storeSetHit&#95;observed](../results/20261226T053220Z-3373ef7c/coverage.html), [arbiter.observation&#95;fields / in1&#95;exceptionVec19&#95;observed](../results/20261226T053220Z-3373ef7c/coverage.html), [arbiter.observation&#95;fields / in1&#95;instrType&#95;observed](../results/20261226T053220Z-3373ef7c/coverage.html) | — |
| FG-PAYLOAD | R-PASSTHROUGH-IN0 | CK-IN0-PASS | 与独立输入快照逐字段比较，ssid/storeSetHit 期望 0；并用 in&#95;1 载荷翻转作隔离控制。 | 4 / 4 | UNCERTAIN | [arbiter.payload&#95;passthrough / in0&#95;field&#95;match&#95;mask](../results/20261226T053220Z-3373ef7c/coverage.html) | — |
| FG-PAYLOAD | R-PASSTHROUGH-IN1 | CK-IN1-PASS | 与独立输入快照逐字段比较，并单独核对 instrType=3&&#35;x27;h1 与 exceptionVec&#95;19=0 的合成常量。 | 4 / 4 | UNCERTAIN | [arbiter.payload&#95;passthrough / in1&#95;field&#95;match&#95;mask](../results/20261226T053220Z-3373ef7c/coverage.html) | — |
| FG-TIMING | R-COMB-NO-STATE | CK-COMB | 与无状态组合参考模型逐次比较，并核对相同输入重复结果一致、无历史残留。 | 3 / 3 | UNCERTAIN | [arbiter.arbitration / stimulus&#95;mode](../results/20261226T053220Z-3373ef7c/coverage.html), [arbiter.comb&#95;timing / stateless&#95;sequence](../results/20261226T053220Z-3373ef7c/coverage.html) | — |

<details><summary>CK-PRIORITY · PASS: 4</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-PRIORITY | M-PRIORITY-00 | 双无效（in&#95;0&#95;valid=0,in&#95;1&#95;valid=0）：out&#95;valid=0 且 entrance=4&&#35;x27;h2 | planned | [C7](#case-7): PASS, [C14](#case-14): PASS |
| S-PRIORITY | M-PRIORITY-01 | 仅 in&#95;1 有效：out&#95;valid=1 且 entrance=4&&#35;x27;h8 | planned | [C7](#case-7): PASS, [C14](#case-14): PASS |
| S-PRIORITY | M-PRIORITY-10 | 仅 in&#95;0 有效：out&#95;valid=1 且 entrance=4&&#35;x27;h1 | planned | [C1](#case-1): PASS, [C7](#case-7): PASS, [C14](#case-14): PASS |
| S-PRIORITY | M-PRIORITY-11 | 同拍双有效：in&#95;0 优先，out&#95;valid=1 且 entrance=4&&#35;x27;h1 | planned | [C7](#case-7): PASS, [C14](#case-14): PASS |

</details>

<details><summary>CK-READY · PASS: 4</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-READY | M-READY-IN0-LOW | in&#95;0&#95;valid=0（in&#95;1&#95;valid=0/1）时 io&#95;in&#95;1&#95;ready=1 | planned | [C7](#case-7): PASS, [C15](#case-15): PASS |
| S-READY | M-READY-IN0-HIGH | in&#95;0&#95;valid=1（in&#95;1&#95;valid=0/1）时 io&#95;in&#95;1&#95;ready=0，与 in&#95;1&#95;valid 无关 | planned | [C7](#case-7): PASS, [C15](#case-15): PASS |
| S-READY | M-READY-IN0-ACCEPT | in&#95;0&#95;valid=1 的每次求值均被接受：out&#95;valid=1、entrance=4&&#35;x27;h1，无阻塞或丢弃 | planned | [C7](#case-7): PASS, [C15](#case-15): PASS |
| S-READY | M-READY-IN1-HANDSHAKE | in&#95;1 仅在 io&#95;in&#95;1&#95;valid=1 且 io&#95;in&#95;1&#95;ready=1 的求值（01）完成一次提交；被反压的组合（11）不产生 in&#95;1 响应归属 | planned | [C7](#case-7): PASS, [C15](#case-15): PASS |

</details>

<details><summary>CK-BUBBLE · PASS: 4</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-BUBBLE | M-BUBBLE-CTRL | 双无效时 out&#95;valid=0 且 io&#95;in&#95;1&#95;ready=1 | planned | [C7](#case-7): PASS, [C8](#case-8): PASS |
| S-BUBBLE | M-BUBBLE-ENTRANCE | 双无效时 entrance=4&&#35;x27;h2 | planned | [C7](#case-7): PASS, [C8](#case-8): PASS |
| S-BUBBLE | M-BUBBLE-CONST-NONZERO | 双无效时 payload 中 instrType=3&&#35;x27;h4、size=3&&#35;x27;h4、mask=16&&#35;x27;hFFFF | planned | [C7](#case-7): PASS, [C8](#case-8): PASS |
| S-BUBBLE | M-BUBBLE-CONST-ZERO | 双无效时其余 18 个 payload 字段均为 0 | planned | [C7](#case-7): PASS, [C8](#case-8): PASS |
| S-BUBBLE-CONTRACT | M-BUBBLE-CONTRACT | bubble 固定载荷是否为架构合同承诺待设计 owner 确认 | gap: R-BUBBLE 依据为 open：没有独立合同说明 bubble 载荷是 don&&#35;x27;t-care 还是必须常量；补齐设计 owner 确认并重启核对后关闭该 gap，当前常量比较仅记录生成实现表征 | — |

</details>

<details><summary>CK-ISOLATION · PASS: 14</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-ISOLATION | M-ISOL-FLIP-IN0SEL | 选中 in&#95;0 时翻转 in&#95;1&#95;valid 与 in&#95;1 全部载荷，23 个输出信号全部保持不变（in&#95;1 不泄漏） | planned | [C12](#case-12): PASS |
| S-ISOLATION | M-ISOL-FLIP-IN1SEL | 选中 in&#95;1（in&#95;0&#95;valid=0）时翻转 in&#95;0 全部载荷，23 个输出信号全部保持不变（in&#95;0 载荷不泄漏） | planned | [C12](#case-12): PASS |
| S-ISOLATION | M-ISOL-FLIP-BUBBLE | 双无效（00）时翻转两路全部载荷，23 个输出信号全部保持不变（无效源不泄漏） | planned | [C12](#case-12): PASS |
| S-ISOLATION | M-ISOL-GATED-ISCBO | accessType.isCbo 仅在源被选中时等于源值，未选中或双无效时为 0 | planned | [C7](#case-7): PASS, [C12](#case-12): PASS |
| S-ISOLATION | M-ISOL-GATED-ISCBONZ | accessType.isCboNoZero 仅在源被选中时等于源值，未选中或双无效时为 0 | planned | [C7](#case-7): PASS, [C12](#case-12): PASS |
| S-ISOLATION | M-ISOL-GATED-ISRVC | uop.isRVC 仅在源被选中时等于源值，未选中或双无效时为 0 | planned | [C7](#case-7): PASS, [C12](#case-12): PASS |
| S-ISOLATION | M-ISOL-GATED-FTQFLAG | uop.ftqPtr.flag 仅在源被选中时等于源值，未选中或双无效时为 0 | planned | [C7](#case-7): PASS, [C12](#case-12): PASS |
| S-ISOLATION | M-ISOL-GATED-ROBFLAG | uop.robIdx.flag 仅在源被选中时等于源值，未选中或双无效时为 0 | planned | [C7](#case-7): PASS, [C12](#case-12): PASS |
| S-ISOLATION | M-ISOL-GATED-ROBFORMER | uop.robIdx.isFormer 仅在源被选中时等于源值，未选中或双无效时为 0 | planned | [C7](#case-7): PASS, [C12](#case-12): PASS |
| S-ISOLATION | M-ISOL-GATED-SQFIRST | uop.sqIdx.first&#95;flag 仅在源被选中时等于源值，未选中或双无效时为 0 | planned | [C7](#case-7): PASS, [C12](#case-12): PASS |
| S-ISOLATION | M-ISOL-GATED-SQSECD | uop.sqIdx.second&#95;flag 仅在源被选中时等于源值，未选中或双无效时为 0 | planned | [C7](#case-7): PASS, [C12](#case-12): PASS |
| S-ISOLATION | M-ISOL-GATED-EXCV19 | uop.exceptionVec&#95;19 仅在 in&#95;0 被选中时等于 io&#95;in&#95;0&#95;bits&#95;uop&#95;exceptionVec&#95;19，in&#95;1 选中或双无效时恒为 0 | planned | [C7](#case-7): PASS, [C12](#case-12): PASS |
| S-ISOLATION | M-ISOL-GATED-SSID | io&#95;out&#95;bits&#95;ssid 仅在 in&#95;1 被选中时等于 io&#95;in&#95;1&#95;bits&#95;ssid，in&#95;0 选中或双无效时恒为 0 | planned | [C7](#case-7): PASS, [C12](#case-12): PASS |
| S-ISOLATION | M-ISOL-GATED-SET | io&#95;out&#95;bits&#95;storeSetHit 仅在 in&#95;1 被选中时等于 io&#95;in&#95;1&#95;bits&#95;storeSetHit，in&#95;0 选中或双无效时恒为 0 | planned | [C7](#case-7): PASS, [C12](#case-12): PASS |

</details>

<details><summary>CK-OBS-FIELDS · PASS: 4</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-OBS | M-OBS-IN1-INSTRTYPE | 选中 in&#95;1 时 io&#95;out&#95;bits&#95;accessType&#95;instrType 观察值为 3&&#35;x27;h1 且 in&#95;1 无 instrType 输入端口 | planned | [C13](#case-13): PASS |
| S-OBS | M-OBS-IN1-EXCV19 | 选中 in&#95;1 时 io&#95;out&#95;bits&#95;uop&#95;exceptionVec&#95;19 观察值为 1&&#35;x27;b0 且 in&#95;1 无 exceptionVec&#95;19 输入端口 | planned | [C13](#case-13): PASS |
| S-OBS | M-OBS-IN0-SSID | 选中 in&#95;0 时 io&#95;out&#95;bits&#95;ssid 观察值为 6&&#35;x27;h0 且 in&#95;0 无 ssid 输入端口 | planned | [C13](#case-13): PASS |
| S-OBS | M-OBS-IN0-SET | 选中 in&#95;0 时 io&#95;out&#95;bits&#95;storeSetHit 观察值为 1&&#35;x27;b0 且 in&#95;0 无 storeSetHit 输入端口 | planned | [C13](#case-13): PASS |
| S-OBS-CONSUMER-CONTRACT | M-OBS-CONSUMER-CONTRACT | in&#95;1 常量 instrType=3&&#35;x27;h1/exceptionVec&#95;19=0 与 in&#95;0 的 ssid/storeSetHit=0 是否符合消费者合同需求 | gap: 缺少独立消费者/父块接口合同（NewStoreUnit.scala:507-511 读取 ssid/storeSetHit 等仅为实现上下文）；取得设计 owner 确认并重启核对后关闭 gap | — |

</details>

<details><summary>CK-IN0-PASS · PASS: 4</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-IN0-PASS | M-IN0-PASS-FIELDS | in&#95;0&#95;valid=1 且 in&#95;1&#95;valid=0/1 时 out&#95;valid=1、entrance=4&&#35;x27;h1，19 个有 in&#95;0 输入来源的输出字段逐字段等于 in&#95;0 当前输入 | planned | [C7](#case-7): PASS, [C10](#case-10): PASS |
| S-IN0-PASS | M-IN0-PASS-SYNTH-SSID | 选中 in&#95;0 时 io&#95;out&#95;bits&#95;ssid 恒为 6&&#35;x27;h0 | planned | [C7](#case-7): PASS, [C10](#case-10): PASS |
| S-IN0-PASS | M-IN0-PASS-SYNTH-SET | 选中 in&#95;0 时 io&#95;out&#95;bits&#95;storeSetHit 恒为 1&&#35;x27;b0 | planned | [C7](#case-7): PASS, [C10](#case-10): PASS |
| S-IN0-PASS | M-IN0-PASS-BOUNDARY | in&#95;0 19 字段全 1/交替位/单比特翻转边界模式下输出逐字段保真，无位宽截断或粘连 | planned | [C10](#case-10): PASS |

</details>

<details><summary>CK-IN1-PASS · PASS: 4</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-IN1-PASS | M-IN1-PASS-FIELDS | in&#95;0&#95;valid=0/in&#95;1&#95;valid=1 时 out&#95;valid=1、entrance=4&&#35;x27;h8，19 个有 in&#95;1 输入来源的字段（含 ssid/storeSetHit）逐字段等于 in&#95;1 当前输入 | planned | [C7](#case-7): PASS, [C11](#case-11): PASS |
| S-IN1-PASS | M-IN1-PASS-INSTRTYPE | 选中 in&#95;1 时 io&#95;out&#95;bits&#95;accessType&#95;instrType 恒为 3&&#35;x27;h1 | planned | [C7](#case-7): PASS, [C11](#case-11): PASS |
| S-IN1-PASS | M-IN1-PASS-EXCV19 | 选中 in&#95;1 时 io&#95;out&#95;bits&#95;uop&#95;exceptionVec&#95;19 恒为 1&&#35;x27;b0 | planned | [C7](#case-7): PASS, [C11](#case-11): PASS |
| S-IN1-PASS | M-IN1-PASS-BOUNDARY | in&#95;1 19 字段全 1/交替位/单比特翻转边界模式下输出逐字段保真，无位宽截断或粘连 | planned | [C11](#case-11): PASS |

</details>

<details><summary>CK-COMB · PASS: 3</summary>

| 场景 | 矩阵项 | 检查内容 | 计划状态 | 比较结果 |
|---|---|---|---|---|
| S-COMB | M-COMB-REPEAT | 相同输入快照重复组合求值，23 个输出完全一致 | planned | [C9](#case-9): PASS |
| S-COMB | M-COMB-ALTERNATE | 两路 valid 四种组合交替变化时，每次求值输出仅跟随当前输入，无历史残留 | planned | [C9](#case-9): PASS |
| S-COMB | M-COMB-PAYLOAD-CHANGE | 固定 valid 组合下改变两路载荷时，输出立即按当前载荷重新组合，不保留上一载荷 | planned | [C9](#case-9): PASS |

</details>

### 验证范围与证据缺口

- 依据未确认的需求: R-PRIORITY, R-READY-BACKPRESSURE, R-PASSTHROUGH-IN0, R-PASSTHROUGH-IN1, R-ISOLATION-GATED, R-BUBBLE, R-COMB-NO-STATE, R-OBS-IN1-FIELDS
- 范围排除项: S-BUBBLE-CONTRACT, S-OBS-CONSUMER-CONTRACT, static:S-OBS-IN1-EXCV19, static:S-OBS-IN1-INSTRTYPE, static:S-OBS-IN0-SSID-SET, static:S-GATE-IN1-FIELDS, static:S-BUBBLE-CONST, static:S-PREFETCH-ELIM, static:S-UNALIGN-NO-READY, static:S-ARB-PRIORITY-ORDER
- 静态检查候选: id: S-OBS-IN1-EXCV19; source: Arbiter3&#95;StoreStageIO/Arbiter3&#95;StoreStageIO.sv; status: unconfirmed, id: S-OBS-IN1-INSTRTYPE; source: Arbiter3&#95;StoreStageIO/Arbiter3&#95;StoreStageIO.sv; status: unconfirmed, id: S-OBS-IN0-SSID-SET; source: Arbiter3&#95;StoreStageIO/Arbiter3&#95;StoreStageIO.sv; status: unconfirmed, id: S-GATE-IN1-FIELDS; source: Arbiter3&#95;StoreStageIO/Arbiter3&#95;StoreStageIO.sv; status: unconfirmed, id: S-BUBBLE-CONST; source: Arbiter3&#95;StoreStageIO/Arbiter3&#95;StoreStageIO.sv; status: unconfirmed, id: S-PREFETCH-ELIM; source: Arbiter3&#95;StoreStageIO/NewStoreUnit.scala; status: out-of-domain, id: S-UNALIGN-NO-READY; source: Arbiter3&#95;StoreStageIO/NewStoreUnit.scala; status: out-of-domain, id: S-ARB-PRIORITY-ORDER; source: Arbiter3&#95;StoreStageIO/MemBlock.scala; status: out-of-domain

Toffee 功能覆盖率：100.00%。覆盖检查达标：true。原生覆盖是否必需：true；审阅状态：complete。

| 原生指标 | 采集状态 | 命中 / 总数 | 零命中点 | 原始覆盖率 | 有效覆盖率 | 有依据排除 | 可选缺口 | 目标 |
|---|---|---:|---:|---:|---:|---:|---:|---|
| 行覆盖 | collected | 3 / 5 | 2 | 60.00% | 100.00% | 2 | 0 | 99% (met) |
| 分支覆盖 | not&#95;collected | 0 / 0 | 0 | — | — | 0 | 0 | — |
| 翻转覆盖 | collected | 1128 / 1128 | 0 | 100.00% | 100.00% | 0 | 0 | 90% (met) |

覆盖率产物：[results/20261226T053220Z-3373ef7c/functional-coverage.json](../results/20261226T053220Z-3373ef7c/functional-coverage.json)；[results/20261226T053220Z-3373ef7c/coverage.html](../results/20261226T053220Z-3373ef7c/coverage.html)；[results/20261226T053220Z-3373ef7c/native/1534c3803ad2191a7c6c2a8096a9f4f8841d2d5971edbb87a889f1ca18ddea3b/coverage.dat](../results/20261226T053220Z-3373ef7c/native/1534c3803ad2191a7c6c2a8096a9f4f8841d2d5971edbb87a889f1ca18ddea3b/coverage.dat)

### 场景与用例追溯

每行对应一个计划合同。关联项是带场景标签且 call 阶段通过或失败的非自检用例，并不证明 DUT 已原生执行或检查了每个字段。原始用例结果不等于需求结论，同一用例可关联多个场景。

维护中的合同：[设计规格](spec/design/Arbiter3_StoreStageIO.md)；[验证计划](spec/verification/Arbiter3_StoreStageIO.md)；[人工审阅](reviews)。

| 场景 | 需求 / 依据 | 来源 | 范围 / 原因 | call 阶段用例 | 原始结果 |
|---|---|---|---|---|---|
| S-BUBBLE | R-BUBBLE / open | [Arbiter3&#95;StoreStageIO/Arbiter3&#95;StoreStageIO.sv&#35;L69-L136; Arbiter3&#95;StoreStageIO/design&#95;&#95;store-arbiter.md&#35;2](../../Arbiter3_StoreStageIO/Arbiter3_StoreStageIO.sv#L69-L136%3B%20Arbiter3_StoreStageIO%2Fdesign__store-arbiter.md%232) | active | [C7](#case-7), [C8](#case-8) | PASS: 2 |
| S-BUBBLE-CONTRACT | R-BUBBLE / open | [Arbiter3&#95;StoreStageIO/Arbiter3&#95;StoreStageIO.sv&#35;L69-L136; Arbiter3&#95;StoreStageIO/design&#95;&#95;store-arbiter.md&#35;2](../../Arbiter3_StoreStageIO/Arbiter3_StoreStageIO.sv#L69-L136%3B%20Arbiter3_StoreStageIO%2Fdesign__store-arbiter.md%232) | deferred / R-BUBBLE 依据为 open：没有独立合同说明 bubble 载荷是 don&&#35;x27;t-care 还是必须常量；补齐设计 owner 确认并重启核对后关闭该 gap，当前常量比较仅记录生成实现表征 | 没有记录到匹配的 call 阶段候选用例 | — |
| S-COMB | R-COMB-NO-STATE / inferred | [Arbiter3&#95;StoreStageIO/Arbiter3&#95;StoreStageIO.sv&#35;L2-L67; ut&#95;project/results/input&#95;inventory.json](../../Arbiter3_StoreStageIO/Arbiter3_StoreStageIO.sv#L2-L67%3B%20ut_project%2Fresults%2Finput_inventory.json) | active | [C7](#case-7), [C9](#case-9) | PASS: 2 |
| S-IN0-PASS | R-PASSTHROUGH-IN0 / inferred | [Arbiter3&#95;StoreStageIO/Arbiter3&#95;StoreStageIO.sv&#35;L71-L136](../../Arbiter3_StoreStageIO/Arbiter3_StoreStageIO.sv#L71-L136) | active | [C7](#case-7), [C10](#case-10) | PASS: 2 |
| S-IN1-PASS | R-PASSTHROUGH-IN1 / inferred | [Arbiter3&#95;StoreStageIO/Arbiter3&#95;StoreStageIO.sv&#35;L72-L136; Arbiter3&#95;StoreStageIO/NewStoreUnit.scala&#35;L93,L96,L106-L107](../../Arbiter3_StoreStageIO/Arbiter3_StoreStageIO.sv#L72-L136%3B%20Arbiter3_StoreStageIO%2FNewStoreUnit.scala%23L93%2CL96%2CL106-L107) | active | [C7](#case-7), [C11](#case-11) | PASS: 2 |
| S-ISOLATION | R-ISOLATION-GATED / inferred | [Arbiter3&#95;StoreStageIO/Arbiter3&#95;StoreStageIO.sv&#35;L72-L136](../../Arbiter3_StoreStageIO/Arbiter3_StoreStageIO.sv#L72-L136) | active | [C7](#case-7), [C12](#case-12) | PASS: 2 |
| S-OBS | R-OBS-IN1-FIELDS / open | [Arbiter3&#95;StoreStageIO/Arbiter3&#95;StoreStageIO.sv&#35;L2-L66,L72-L136; Arbiter3&#95;StoreStageIO/NewStoreUnit.scala&#35;L85-L126,L507-L511; Arbiter3&#95;StoreStageIO/design&#95;&#95;store-arbiter.md&#35;2](../../Arbiter3_StoreStageIO/Arbiter3_StoreStageIO.sv#L2-L66%2CL72-L136%3B%20Arbiter3_StoreStageIO%2FNewStoreUnit.scala%23L85-L126%2CL507-L511%3B%20Arbiter3_StoreStageIO%2Fdesign__store-arbiter.md%232) | active | [C13](#case-13) | PASS: 1 |
| S-OBS-CONSUMER-CONTRACT | R-OBS-IN1-FIELDS / open | [Arbiter3&#95;StoreStageIO/Arbiter3&#95;StoreStageIO.sv&#35;L2-L66,L72-L136; Arbiter3&#95;StoreStageIO/NewStoreUnit.scala&#35;L85-L126,L507-L511; Arbiter3&#95;StoreStageIO/design&#95;&#95;store-arbiter.md&#35;2](../../Arbiter3_StoreStageIO/Arbiter3_StoreStageIO.sv#L2-L66%2CL72-L136%3B%20Arbiter3_StoreStageIO%2FNewStoreUnit.scala%23L85-L126%2CL507-L511%3B%20Arbiter3_StoreStageIO%2Fdesign__store-arbiter.md%232) | deferred / 缺少独立消费者/父块接口合同（NewStoreUnit.scala:507-511 读取 ssid/storeSetHit 等仅为实现上下文）；取得设计 owner 确认并重启核对后关闭 gap | 没有记录到匹配的 call 阶段候选用例 | — |
| S-PRIORITY | R-PRIORITY / inferred | [Arbiter3&#95;StoreStageIO/Arbiter3&#95;StoreStageIO.sv&#35;L69-L73; Arbiter3&#95;StoreStageIO/NewStoreUnit.scala&#35;L63-L78,L127-L128](../../Arbiter3_StoreStageIO/Arbiter3_StoreStageIO.sv#L69-L73%3B%20Arbiter3_StoreStageIO%2FNewStoreUnit.scala%23L63-L78%2CL127-L128) | active | [C1](#case-1), [C7](#case-7), [C14](#case-14) | PASS: 3 |
| S-READY | R-READY-BACKPRESSURE / inferred | [Arbiter3&#95;StoreStageIO/Arbiter3&#95;StoreStageIO.sv&#35;L23,L69-L71; Arbiter3&#95;StoreStageIO/NewStoreUnit.scala&#35;L82,L91](../../Arbiter3_StoreStageIO/Arbiter3_StoreStageIO.sv#L23%2CL69-L71%3B%20Arbiter3_StoreStageIO%2FNewStoreUnit.scala%23L82%2CL91) | active | [C7](#case-7), [C15](#case-15) | PASS: 2 |

### Bug 与逐例问题记录

失败用例数：0；本轮问题记录数：0。

### 逐例运行详情

按精确 nodeid 在 [cases.json](../results/20261226T053220Z-3373ef7c/cases.json) 中查看完整阶段字段、采集文本和截断计数。场景标签引用上方计划合同。本轮回执不证明实现状态、判据独立性、激励已接受或逐 UID 义务已完成。采集消息不会被解析为比较、完成状态或有效种子证据。波形链接也不证明波形已分析或文件仍可用。

<a id="case-1"></a>

<details><summary>C1 · PASS · tests/test&#95;basic&#95;api.py::test&#95;basic&#95;api&#95;priority&#95;in0</summary>

- 设施自检：false；角色：api；场景标签：S-PRIORITY
- 声明的原生种子：112514；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTArbiter3&#95;StoreStageIO; instance: main/dut-0; package: /home/piyan/XS/workspace&#95;new/task-16@Arbiter3&#95;StoreStageIO@toffee-ut@ut@Arbiter3&#95;StoreStageIO&#95;continue/ut&#95;project/dut/Arbiter3&#95;StoreStageIO; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-16@Arbiter3&#95;StoreStageIO@toffee-ut@ut@Arbiter3&#95;StoreStageIO&#95;continue/ut&#95;project/dut/Arbiter3&#95;StoreStageIO/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：1534c3803ad2191a7c6c2a8096a9f4f8841d2d5971edbb87a889f1ca18ddea3b
- 波形：[results/20261226T053220Z-3373ef7c/waveforms/main/dut-0.fst](../results/20261226T053220Z-3373ef7c/waveforms/main/dut-0.fst)；DUT：class: DUTArbiter3&#95;StoreStageIO; instance: main/dut-0; package: /home/piyan/XS/workspace&#95;new/task-16@Arbiter3&#95;StoreStageIO@toffee-ut@ut@Arbiter3&#95;StoreStageIO&#95;continue/ut&#95;project/dut/Arbiter3&#95;StoreStageIO; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-16@Arbiter3&#95;StoreStageIO@toffee-ut@ut@Arbiter3&#95;StoreStageIO&#95;continue/ut&#95;project/dut/Arbiter3&#95;StoreStageIO/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02107387804426253 | not recorded |
| call | passed | 0.004860693123191595 | not recorded |
| teardown | passed | 0.019457978894934058 | not recorded |

</details>

<a id="case-2"></a>

<details><summary>C2 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;known&#95;correct&#95;and&#95;single&#95;field&#95;wrong</summary>

- 设施自检：true；角色：envcheck；场景标签：—
- 声明的原生种子：112514；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTArbiter3&#95;StoreStageIO; instance: main/dut-1; package: /home/piyan/XS/workspace&#95;new/task-16@Arbiter3&#95;StoreStageIO@toffee-ut@ut@Arbiter3&#95;StoreStageIO&#95;continue/ut&#95;project/dut/Arbiter3&#95;StoreStageIO; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-16@Arbiter3&#95;StoreStageIO@toffee-ut@ut@Arbiter3&#95;StoreStageIO&#95;continue/ut&#95;project/dut/Arbiter3&#95;StoreStageIO/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：1534c3803ad2191a7c6c2a8096a9f4f8841d2d5971edbb87a889f1ca18ddea3b

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.013841002946719527 | not recorded |
| call | passed | 0.004369567846879363 | not recorded |
| teardown | passed | 0.014804566977545619 | not recorded |

</details>

<a id="case-3"></a>

<details><summary>C3 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;public&#95;transaction&#95;api&#95;phases</summary>

- 设施自检：true；角色：envcheck；场景标签：—
- 声明的原生种子：112514；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTArbiter3&#95;StoreStageIO; instance: main/dut-5; package: /home/piyan/XS/workspace&#95;new/task-16@Arbiter3&#95;StoreStageIO@toffee-ut@ut@Arbiter3&#95;StoreStageIO&#95;continue/ut&#95;project/dut/Arbiter3&#95;StoreStageIO; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-16@Arbiter3&#95;StoreStageIO@toffee-ut@ut@Arbiter3&#95;StoreStageIO&#95;continue/ut&#95;project/dut/Arbiter3&#95;StoreStageIO/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：1534c3803ad2191a7c6c2a8096a9f4f8841d2d5971edbb87a889f1ca18ddea3b

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.012672063894569874 | not recorded |
| call | passed | 0.0047843370120972395 | not recorded |
| teardown | passed | 0.013610759982839227 | not recorded |

</details>

<a id="case-4"></a>

<details><summary>C4 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;valid&#95;combinations&#95;and&#95;bubble</summary>

- 设施自检：true；角色：envcheck；场景标签：—
- 声明的原生种子：112514；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTArbiter3&#95;StoreStageIO; instance: main/dut-2; package: /home/piyan/XS/workspace&#95;new/task-16@Arbiter3&#95;StoreStageIO@toffee-ut@ut@Arbiter3&#95;StoreStageIO&#95;continue/ut&#95;project/dut/Arbiter3&#95;StoreStageIO; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-16@Arbiter3&#95;StoreStageIO@toffee-ut@ut@Arbiter3&#95;StoreStageIO&#95;continue/ut&#95;project/dut/Arbiter3&#95;StoreStageIO/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：1534c3803ad2191a7c6c2a8096a9f4f8841d2d5971edbb87a889f1ca18ddea3b

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.013894239906221628 | not recorded |
| call | passed | 0.006429653149098158 | not recorded |
| teardown | passed | 0.014949075877666473 | not recorded |

</details>

<a id="case-5"></a>

<details><summary>C5 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;validation&#95;completion&#95;and&#95;coverage</summary>

- 设施自检：true；角色：envcheck；场景标签：—
- 声明的原生种子：112514；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTArbiter3&#95;StoreStageIO; instance: main/dut-4; package: /home/piyan/XS/workspace&#95;new/task-16@Arbiter3&#95;StoreStageIO@toffee-ut@ut@Arbiter3&#95;StoreStageIO&#95;continue/ut&#95;project/dut/Arbiter3&#95;StoreStageIO; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-16@Arbiter3&#95;StoreStageIO@toffee-ut@ut@Arbiter3&#95;StoreStageIO&#95;continue/ut&#95;project/dut/Arbiter3&#95;StoreStageIO/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：1534c3803ad2191a7c6c2a8096a9f4f8841d2d5971edbb87a889f1ca18ddea3b

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.013963986886665225 | not recorded |
| call | passed | 0.009474658872932196 | not recorded |
| teardown | passed | 0.014408093877136707 | not recorded |

**call 阶段运行时采集诊断，不构成独立证明：**保留 1 个片段；省略片段数：0；省略字符数：0。
首个片段（Captured stdout call；保留/原始字符数：2937/2937；采集时截断：false）：env selftest auxiliary coverage report: {&&#35;x27;report&#95;version&&#35;x27;: 2, &&#35;x27;schema&&#35;x27;: {&&#35;x27;version&&#35;x27;: 1, &&#35;x27;name&&#35;x27;: &&#35;x27;env&#95;selftest&#95;coverage&&#35;x27;, &&#35;x27;iff&&#35;x27;: None, &&#35;x27;goal&&#35;x27;: 100.0, &&#35;x27;points&&#35;x27;: &#91;{ … (see cases.json) … licit&#95;run&#95;id&&#35;x27;: False}}, &&#35;x27;active&#95;origin&&#35;x27;: &&#35;x27;2798dbd4c0ef42c1a250ac6bff13e732&&#35;x27;, &&#35;x27;snapshot&#95;id&&#35;x27;: &&#35;x27;11a399362870d9bfdf365da0da2990447667dc17efec449774e4be08550fed63&&#35;x27;}<br>

</details>

<a id="case-6"></a>

<details><summary>C6 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;width&#95;controlled&#95;snapshots</summary>

- 设施自检：true；角色：envcheck；场景标签：—
- 声明的原生种子：112514；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTArbiter3&#95;StoreStageIO; instance: main/dut-3; package: /home/piyan/XS/workspace&#95;new/task-16@Arbiter3&#95;StoreStageIO@toffee-ut@ut@Arbiter3&#95;StoreStageIO&#95;continue/ut&#95;project/dut/Arbiter3&#95;StoreStageIO; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-16@Arbiter3&#95;StoreStageIO@toffee-ut@ut@Arbiter3&#95;StoreStageIO&#95;continue/ut&#95;project/dut/Arbiter3&#95;StoreStageIO/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：1534c3803ad2191a7c6c2a8096a9f4f8841d2d5971edbb87a889f1ca18ddea3b

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.013028237037360668 | not recorded |
| call | passed | 0.003603229997679591 | not recorded |
| teardown | passed | 0.014409547904506326 | not recorded |

</details>

<a id="case-7"></a>

<details><summary>C7 · PASS · tests/test&#95;random&#95;bernoulli.py::test&#95;random&#95;bernoulli&#95;legal&#95;evaluations</summary>

- 设施自检：false；角色：random；场景标签：S-BUBBLE, S-COMB, S-IN0-PASS, S-IN1-PASS, S-ISOLATION, S-PRIORITY, S-READY
- 声明的原生种子：112514；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTArbiter3&#95;StoreStageIO; instance: main/dut-6; package: /home/piyan/XS/workspace&#95;new/task-16@Arbiter3&#95;StoreStageIO@toffee-ut@ut@Arbiter3&#95;StoreStageIO&#95;continue/ut&#95;project/dut/Arbiter3&#95;StoreStageIO; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-16@Arbiter3&#95;StoreStageIO@toffee-ut@ut@Arbiter3&#95;StoreStageIO&#95;continue/ut&#95;project/dut/Arbiter3&#95;StoreStageIO/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：1534c3803ad2191a7c6c2a8096a9f4f8841d2d5971edbb87a889f1ca18ddea3b
- 波形：[results/20261226T053220Z-3373ef7c/waveforms/main/dut-6.fst](../results/20261226T053220Z-3373ef7c/waveforms/main/dut-6.fst)；DUT：class: DUTArbiter3&#95;StoreStageIO; instance: main/dut-6; package: /home/piyan/XS/workspace&#95;new/task-16@Arbiter3&#95;StoreStageIO@toffee-ut@ut@Arbiter3&#95;StoreStageIO&#95;continue/ut&#95;project/dut/Arbiter3&#95;StoreStageIO; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-16@Arbiter3&#95;StoreStageIO@toffee-ut@ut@Arbiter3&#95;StoreStageIO&#95;continue/ut&#95;project/dut/Arbiter3&#95;StoreStageIO/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.011826270027086139 | not recorded |
| call | passed | 0.09022093517705798 | not recorded |
| teardown | passed | 0.015294950921088457 | not recorded |

</details>

<a id="case-8"></a>

<details><summary>C8 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;bubble</summary>

- 设施自检：false；角色：—；场景标签：S-BUBBLE
- 声明的原生种子：112514；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTArbiter3&#95;StoreStageIO; instance: main/dut-12; package: /home/piyan/XS/workspace&#95;new/task-16@Arbiter3&#95;StoreStageIO@toffee-ut@ut@Arbiter3&#95;StoreStageIO&#95;continue/ut&#95;project/dut/Arbiter3&#95;StoreStageIO; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-16@Arbiter3&#95;StoreStageIO@toffee-ut@ut@Arbiter3&#95;StoreStageIO&#95;continue/ut&#95;project/dut/Arbiter3&#95;StoreStageIO/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：1534c3803ad2191a7c6c2a8096a9f4f8841d2d5971edbb87a889f1ca18ddea3b
- 波形：[results/20261226T053220Z-3373ef7c/waveforms/main/dut-12.fst](../results/20261226T053220Z-3373ef7c/waveforms/main/dut-12.fst)；DUT：class: DUTArbiter3&#95;StoreStageIO; instance: main/dut-12; package: /home/piyan/XS/workspace&#95;new/task-16@Arbiter3&#95;StoreStageIO@toffee-ut@ut@Arbiter3&#95;StoreStageIO&#95;continue/ut&#95;project/dut/Arbiter3&#95;StoreStageIO; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-16@Arbiter3&#95;StoreStageIO@toffee-ut@ut@Arbiter3&#95;StoreStageIO&#95;continue/ut&#95;project/dut/Arbiter3&#95;StoreStageIO/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.010739393997937441 | not recorded |
| call | passed | 0.004473766079172492 | not recorded |
| teardown | passed | 0.015046793967485428 | not recorded |

</details>

<a id="case-9"></a>

<details><summary>C9 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;comb</summary>

- 设施自检：false；角色：—；场景标签：S-COMB
- 声明的原生种子：112514；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTArbiter3&#95;StoreStageIO; instance: main/dut-13; package: /home/piyan/XS/workspace&#95;new/task-16@Arbiter3&#95;StoreStageIO@toffee-ut@ut@Arbiter3&#95;StoreStageIO&#95;continue/ut&#95;project/dut/Arbiter3&#95;StoreStageIO; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-16@Arbiter3&#95;StoreStageIO@toffee-ut@ut@Arbiter3&#95;StoreStageIO&#95;continue/ut&#95;project/dut/Arbiter3&#95;StoreStageIO/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：1534c3803ad2191a7c6c2a8096a9f4f8841d2d5971edbb87a889f1ca18ddea3b
- 波形：[results/20261226T053220Z-3373ef7c/waveforms/main/dut-13.fst](../results/20261226T053220Z-3373ef7c/waveforms/main/dut-13.fst)；DUT：class: DUTArbiter3&#95;StoreStageIO; instance: main/dut-13; package: /home/piyan/XS/workspace&#95;new/task-16@Arbiter3&#95;StoreStageIO@toffee-ut@ut@Arbiter3&#95;StoreStageIO&#95;continue/ut&#95;project/dut/Arbiter3&#95;StoreStageIO; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-16@Arbiter3&#95;StoreStageIO@toffee-ut@ut@Arbiter3&#95;StoreStageIO&#95;continue/ut&#95;project/dut/Arbiter3&#95;StoreStageIO/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.010558568872511387 | not recorded |
| call | passed | 0.015479011926800013 | not recorded |
| teardown | passed | 0.015292115975171328 | not recorded |

</details>

<a id="case-10"></a>

<details><summary>C10 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;in0&#95;pass</summary>

- 设施自检：false；角色：—；场景标签：S-IN0-PASS
- 声明的原生种子：112514；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTArbiter3&#95;StoreStageIO; instance: main/dut-9; package: /home/piyan/XS/workspace&#95;new/task-16@Arbiter3&#95;StoreStageIO@toffee-ut@ut@Arbiter3&#95;StoreStageIO&#95;continue/ut&#95;project/dut/Arbiter3&#95;StoreStageIO; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-16@Arbiter3&#95;StoreStageIO@toffee-ut@ut@Arbiter3&#95;StoreStageIO&#95;continue/ut&#95;project/dut/Arbiter3&#95;StoreStageIO/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：1534c3803ad2191a7c6c2a8096a9f4f8841d2d5971edbb87a889f1ca18ddea3b
- 波形：[results/20261226T053220Z-3373ef7c/waveforms/main/dut-9.fst](../results/20261226T053220Z-3373ef7c/waveforms/main/dut-9.fst)；DUT：class: DUTArbiter3&#95;StoreStageIO; instance: main/dut-9; package: /home/piyan/XS/workspace&#95;new/task-16@Arbiter3&#95;StoreStageIO@toffee-ut@ut@Arbiter3&#95;StoreStageIO&#95;continue/ut&#95;project/dut/Arbiter3&#95;StoreStageIO; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-16@Arbiter3&#95;StoreStageIO@toffee-ut@ut@Arbiter3&#95;StoreStageIO&#95;continue/ut&#95;project/dut/Arbiter3&#95;StoreStageIO/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.010520880809053779 | not recorded |
| call | passed | 0.01854538614861667 | not recorded |
| teardown | passed | 0.014987831935286522 | not recorded |

</details>

<a id="case-11"></a>

<details><summary>C11 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;in1&#95;pass</summary>

- 设施自检：false；角色：—；场景标签：S-IN1-PASS
- 声明的原生种子：112514；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTArbiter3&#95;StoreStageIO; instance: main/dut-10; package: /home/piyan/XS/workspace&#95;new/task-16@Arbiter3&#95;StoreStageIO@toffee-ut@ut@Arbiter3&#95;StoreStageIO&#95;continue/ut&#95;project/dut/Arbiter3&#95;StoreStageIO; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-16@Arbiter3&#95;StoreStageIO@toffee-ut@ut@Arbiter3&#95;StoreStageIO&#95;continue/ut&#95;project/dut/Arbiter3&#95;StoreStageIO/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：1534c3803ad2191a7c6c2a8096a9f4f8841d2d5971edbb87a889f1ca18ddea3b
- 波形：[results/20261226T053220Z-3373ef7c/waveforms/main/dut-10.fst](../results/20261226T053220Z-3373ef7c/waveforms/main/dut-10.fst)；DUT：class: DUTArbiter3&#95;StoreStageIO; instance: main/dut-10; package: /home/piyan/XS/workspace&#95;new/task-16@Arbiter3&#95;StoreStageIO@toffee-ut@ut@Arbiter3&#95;StoreStageIO&#95;continue/ut&#95;project/dut/Arbiter3&#95;StoreStageIO; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-16@Arbiter3&#95;StoreStageIO@toffee-ut@ut@Arbiter3&#95;StoreStageIO&#95;continue/ut&#95;project/dut/Arbiter3&#95;StoreStageIO/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.010559555143117905 | not recorded |
| call | passed | 0.012676664860919118 | not recorded |
| teardown | passed | 0.014749218011274934 | not recorded |

</details>

<a id="case-12"></a>

<details><summary>C12 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;isolation</summary>

- 设施自检：false；角色：—；场景标签：S-ISOLATION
- 声明的原生种子：112514；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTArbiter3&#95;StoreStageIO; instance: main/dut-11; package: /home/piyan/XS/workspace&#95;new/task-16@Arbiter3&#95;StoreStageIO@toffee-ut@ut@Arbiter3&#95;StoreStageIO&#95;continue/ut&#95;project/dut/Arbiter3&#95;StoreStageIO; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-16@Arbiter3&#95;StoreStageIO@toffee-ut@ut@Arbiter3&#95;StoreStageIO&#95;continue/ut&#95;project/dut/Arbiter3&#95;StoreStageIO/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：1534c3803ad2191a7c6c2a8096a9f4f8841d2d5971edbb87a889f1ca18ddea3b
- 波形：[results/20261226T053220Z-3373ef7c/waveforms/main/dut-11.fst](../results/20261226T053220Z-3373ef7c/waveforms/main/dut-11.fst)；DUT：class: DUTArbiter3&#95;StoreStageIO; instance: main/dut-11; package: /home/piyan/XS/workspace&#95;new/task-16@Arbiter3&#95;StoreStageIO@toffee-ut@ut@Arbiter3&#95;StoreStageIO&#95;continue/ut&#95;project/dut/Arbiter3&#95;StoreStageIO; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-16@Arbiter3&#95;StoreStageIO@toffee-ut@ut@Arbiter3&#95;StoreStageIO&#95;continue/ut&#95;project/dut/Arbiter3&#95;StoreStageIO/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.010545043041929603 | not recorded |
| call | passed | 0.01688385708257556 | not recorded |
| teardown | passed | 0.015813760925084352 | not recorded |

</details>

<a id="case-13"></a>

<details><summary>C13 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;obs</summary>

- 设施自检：false；角色：—；场景标签：S-OBS
- 声明的原生种子：112514；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTArbiter3&#95;StoreStageIO; instance: main/dut-14; package: /home/piyan/XS/workspace&#95;new/task-16@Arbiter3&#95;StoreStageIO@toffee-ut@ut@Arbiter3&#95;StoreStageIO&#95;continue/ut&#95;project/dut/Arbiter3&#95;StoreStageIO; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-16@Arbiter3&#95;StoreStageIO@toffee-ut@ut@Arbiter3&#95;StoreStageIO&#95;continue/ut&#95;project/dut/Arbiter3&#95;StoreStageIO/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：1534c3803ad2191a7c6c2a8096a9f4f8841d2d5971edbb87a889f1ca18ddea3b
- 波形：[results/20261226T053220Z-3373ef7c/waveforms/main/dut-14.fst](../results/20261226T053220Z-3373ef7c/waveforms/main/dut-14.fst)；DUT：class: DUTArbiter3&#95;StoreStageIO; instance: main/dut-14; package: /home/piyan/XS/workspace&#95;new/task-16@Arbiter3&#95;StoreStageIO@toffee-ut@ut@Arbiter3&#95;StoreStageIO&#95;continue/ut&#95;project/dut/Arbiter3&#95;StoreStageIO; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-16@Arbiter3&#95;StoreStageIO@toffee-ut@ut@Arbiter3&#95;StoreStageIO&#95;continue/ut&#95;project/dut/Arbiter3&#95;StoreStageIO/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.010818809969350696 | not recorded |
| call | passed | 0.008526498917490244 | not recorded |
| teardown | passed | 0.01485692709684372 | not recorded |

</details>

<a id="case-14"></a>

<details><summary>C14 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;priority</summary>

- 设施自检：false；角色：—；场景标签：S-PRIORITY
- 声明的原生种子：112514；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTArbiter3&#95;StoreStageIO; instance: main/dut-7; package: /home/piyan/XS/workspace&#95;new/task-16@Arbiter3&#95;StoreStageIO@toffee-ut@ut@Arbiter3&#95;StoreStageIO&#95;continue/ut&#95;project/dut/Arbiter3&#95;StoreStageIO; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-16@Arbiter3&#95;StoreStageIO@toffee-ut@ut@Arbiter3&#95;StoreStageIO&#95;continue/ut&#95;project/dut/Arbiter3&#95;StoreStageIO/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：1534c3803ad2191a7c6c2a8096a9f4f8841d2d5971edbb87a889f1ca18ddea3b
- 波形：[results/20261226T053220Z-3373ef7c/waveforms/main/dut-7.fst](../results/20261226T053220Z-3373ef7c/waveforms/main/dut-7.fst)；DUT：class: DUTArbiter3&#95;StoreStageIO; instance: main/dut-7; package: /home/piyan/XS/workspace&#95;new/task-16@Arbiter3&#95;StoreStageIO@toffee-ut@ut@Arbiter3&#95;StoreStageIO&#95;continue/ut&#95;project/dut/Arbiter3&#95;StoreStageIO; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-16@Arbiter3&#95;StoreStageIO@toffee-ut@ut@Arbiter3&#95;StoreStageIO&#95;continue/ut&#95;project/dut/Arbiter3&#95;StoreStageIO/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.010839705122634768 | not recorded |
| call | passed | 0.0072055091150105 | not recorded |
| teardown | passed | 0.01467949990183115 | not recorded |

</details>

<a id="case-15"></a>

<details><summary>C15 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;ready</summary>

- 设施自检：false；角色：—；场景标签：S-READY
- 声明的原生种子：112514；回执未证明实际生效的原生种子。
- 原生 DUT：class: DUTArbiter3&#95;StoreStageIO; instance: main/dut-8; package: /home/piyan/XS/workspace&#95;new/task-16@Arbiter3&#95;StoreStageIO@toffee-ut@ut@Arbiter3&#95;StoreStageIO&#95;continue/ut&#95;project/dut/Arbiter3&#95;StoreStageIO; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-16@Arbiter3&#95;StoreStageIO@toffee-ut@ut@Arbiter3&#95;StoreStageIO&#95;continue/ut&#95;project/dut/Arbiter3&#95;StoreStageIO/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true；匹配的构建 ID：1534c3803ad2191a7c6c2a8096a9f4f8841d2d5971edbb87a889f1ca18ddea3b
- 波形：[results/20261226T053220Z-3373ef7c/waveforms/main/dut-8.fst](../results/20261226T053220Z-3373ef7c/waveforms/main/dut-8.fst)；DUT：class: DUTArbiter3&#95;StoreStageIO; instance: main/dut-8; package: /home/piyan/XS/workspace&#95;new/task-16@Arbiter3&#95;StoreStageIO@toffee-ut@ut@Arbiter3&#95;StoreStageIO&#95;continue/ut&#95;project/dut/Arbiter3&#95;StoreStageIO; simulator: verilator; source: /home/piyan/XS/workspace&#95;new/task-16@Arbiter3&#95;StoreStageIO@toffee-ut@ut@Arbiter3&#95;StoreStageIO&#95;continue/ut&#95;project/dut/Arbiter3&#95;StoreStageIO/&#95;&#95;init&#95;&#95;.py; waveform&#95;format: fst; waveform&#95;supported: true

| 阶段 | 结果 | 耗时（秒） | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01052388409152627 | not recorded |
| call | passed | 0.007203042972832918 | not recorded |
| teardown | passed | 0.01504517998546362 | not recorded |

</details>

### 运行来源与原始产物

- 记录的运行环境：python: /home/piyan/UCAgent-data-api/.venv/bin/python; toffee&#95;module: /home/piyan/UCAgent-data-api/.venv/lib/python3.12/site-packages/toffee/&#95;&#95;init&#95;&#95;.py; toffee&#95;version: 2.5.0; xcomm&#95;version: 2.1.0
- 记录的用例选择：keyword: ; markers: ; targets: tests
- 记录的退出码：0（不是硬件验收结论）
- 源码映射身份：files: 38; sha256: fed56a1712635c6f51f2b2e3d2abd039bf4718f5f507844ac31910384871dfb4

回执和清单保留源码哈希与构建身份。请求种子或声明种子相同，不能证明不同版本的原生激励完全相同。

- [results/20261226T053220Z-3373ef7c/cases.json](../results/20261226T053220Z-3373ef7c/cases.json)
- [results/20261226T053220Z-3373ef7c/junit.xml](../results/20261226T053220Z-3373ef7c/junit.xml)
- [results/20261226T053220Z-3373ef7c/manifest.json](../results/20261226T053220Z-3373ef7c/manifest.json)
- [results/20261226T053220Z-3373ef7c/receipt.json](../results/20261226T053220Z-3373ef7c/receipt.json)
- [results/20261226T053220Z-3373ef7c/stderr.log](../results/20261226T053220Z-3373ef7c/stderr.log)
- [results/20261226T053220Z-3373ef7c/stdout.log](../results/20261226T053220Z-3373ef7c/stdout.log)

<!-- toffee-ut-summary:end -->
