
# Verification report

## 当前结论

本任务在 full configured scope 下对 MemTrigger 完成了 Toffee UT 环境构建、真实 RTL 仿真与结果交付。当前有效签名全量为 `results/20261226T052851Z-0ef5d51d`（full_selection，请求种子 789854），覆盖已登记的非 selftest 功能用例与设施自检节点；全部节点原始判定为 PASS，当前运行没有 FAIL/ERROR 节点，因此没有需要发布的 CASE 报告，`docs/bugs/open/` 不建目录。逐例结果、功能覆盖与原生覆盖数字见下方生成区及 `delivery-summary.json`，本段不手写计数或覆盖数值。

**交付状态为 INCOMPLETE，不声称硬件通过或需求已确认。** 本轮 `document_mode=derive`，无启动时提供且未变化的独立输入文档，`docs/spec/design/MemTrigger.md` 与 `docs/spec/verification/MemTrigger.md` 中的全部需求（R-SCALAR-MATCH、R-SCALAR-SUPPRESS、R-VEC-MATCH、R-VEC-SUPPRESS、R-CHAIN-GATE、R-ACTION-DMODE、R-ACTION-BP、R-ACTION-NONE）保持 inferred/open；用例 PASS 仅表示按当前 inferred 判据比较一致，不等于独立确认。

### 已知 gap 与残余责任

- **断点动作编码冲突（S-ACTION-BP-ENABLED，deferred/open）**：`MemTrigger/design__load-trigger.md` §3 记为 `4'h0`，受验 `MemTrigger/MemTrigger.sv:149-155` 在可触发槽 `action=4'h0` 且 `triggerCanRaiseBpExp=1` 时输出 `4'hA`。由于缺 owner 批准的 `TriggerAction` 枚举，该分支由 checker 显式判为 open（不计 checked/passed），只记录已到达观察与覆盖；需要设计 owner 确认编码后再定义唯一 expected。
- **triggerVaddr/triggerMask 不可观察（S-EXPORT-1，out-of-domain）**：本 DUT 仅导出 `triggerAction[3:0]`（`MemTrigger/MemTrigger.sv:1-42`），`triggerVaddr/triggerMask` 由上层 `NewLoadUnit.scala:655-664` 消费；本层无观察路径，正确性由上层承接，需 owner 确认导出边界或提供含端口的 RTL 后另验。
- **静态候选保持 unconfirmed**：S-VEC-HIGH-1（`tdata2[63:50]` 生产者合法域）、S-ACTION-OTHER-1（action 非 0/1 编码语义）、S-MATCHTYPE-NAPOT-1（matchType=1 语义）、S-CHAIN-RAW-HIT-1（chain 门控语义）均缺少 owner 对合法输入域的确认，详见 `reviews/MemTrigger-static-review.md`；另有生产者合法域缺口（debugMode/select/isPrf/chain/timing 共存关系、向量 mask 与 `tdata2[3:0]` 约定）。
- **未证明范围**：收据声明的种子不等于已证明原生种子生效；组合稳定后采样不是时钟沿采样；波形已按节点采集但本阶段未对无失败用例做根因分析。

### 覆盖状态

功能覆盖为任务要求，已从当前签名全量采集并由 `UTProject` 复核达标；原生覆盖为要求（line/toggle），已采集并完成逐零点审阅（`UTProject(action="audit", phase="line_coverage")` 返回 ok，review state 为 complete），branch 未采集且非本任务要求。具体命中/零点/有效覆盖率见生成区与同轮 `functional-coverage.json`、`coverage.html`。

### 设施状态

Bundle、唯一 driver、monitor、env、独立 checker、coverage 模型与 native DUT fixture 的设施自检节点全部 PASS，未观察到设施错误；每个用例使用独立 DUT fixture 并采集原生波形。

### 下一步

1. 请设计 owner 提供并确认 `TriggerAction` 断点编码（`4'hA` 对 `4'h0`）、`triggerVaddr/triggerMask` 导出边界或上层承接决定，以及 CSR/流水生产者合法输入域与 matchType=1 语义。
2. 取得独立依据后，将对应需求从 inferred/open 更新为 confirmed，补齐 S-ACTION-BP-ENABLED 的独立 expected 与比较，并复跑原节点及相邻控制。
3. 完成上述项前保持交付 INCOMPLETE，不以当前 PASS 宣称硬件验收通过。

### 证据位置

- 当前签名全量：`../results/20261226T052851Z-0ef5d51d/`（`cases.json`、`receipt.json`、`manifest.json`、`functional-coverage.json`、`coverage.html`、`junit.xml`）
- 规格与复核：`spec/design/MemTrigger.md`、`spec/verification/MemTrigger.md`、`reviews/MemTrigger-static-review.md`、`reviews/MemTrigger-stage-evidence.md`
- 缺陷报告：无（当前运行 0 个失败节点，未建 CASE 目录）

<!-- toffee-ut-summary:start -->

## ToffeeUT result

**Delivery status: INCOMPLETE**

- Run: [results/20261226T052851Z-0ef5d51d](../results/20261226T052851Z-0ef5d51d)
- Full selection: true; requested seed: 789854
- Full machine evidence: [delivery-summary.json](delivery-summary.json)

Counts are exact pytest nodeids. Non-selftest means functional-candidate selection, not proof of implementation or checking. Exit code 0 and coverage hits are not hardware PASS.

| Case population | Total | Raw outcomes |
|---|---:|---|
| all | 51 | PASS: 51 |
| functional | 32 | PASS: 32 |
| selftest | 19 | PASS: 19 |

### Scope and evidence gaps

- Unconfirmed requirements: R-SCALAR-MATCH, R-SCALAR-SUPPRESS, R-VEC-MATCH, R-VEC-SUPPRESS, R-CHAIN-GATE, R-ACTION-DMODE, R-ACTION-BP, R-ACTION-NONE
- Scope exclusions: S-ACTION-BP-ENABLED, static:S-ACTION-ENC-1, static:S-EXPORT-1, static:S-VEC-HIGH-1, static:S-ACTION-OTHER-1, static:S-MATCHTYPE-NAPOT-1, static:S-CHAIN-RAW-HIT-1, static:S-MASK-WIDTH-1
- Static candidates: id: S-ACTION-ENC-1; source: MemTrigger/MemTrigger.sv; status: unconfirmed, id: S-EXPORT-1; source: MemTrigger/MemTrigger.sv; status: out-of-domain, id: S-VEC-HIGH-1; source: MemTrigger/MemTrigger.sv; status: unconfirmed, id: S-ACTION-OTHER-1; source: MemTrigger/MemTrigger.sv; status: unconfirmed, id: S-MATCHTYPE-NAPOT-1; source: MemTrigger/MemTrigger.sv; status: unconfirmed, id: S-CHAIN-RAW-HIT-1; source: MemTrigger/MemTrigger.sv; status: unconfirmed, id: S-MASK-WIDTH-1; source: MemTrigger/NewLoadUnit.scala; status: out-of-domain

Functional coverage target met: true. Native coverage required: true; review state: complete.

| Native metric | Collection | Hit / found | Zero points | Raw | Effective | Justified | Optional gaps | Target |
|---|---|---:|---:|---:|---:|---:|---:|---|
| line | collected | 3 / 5 | 2 | 60.00% | 100.00% | 2 | 0 | 99% (met) |
| branch | not&#95;collected | 0 / 0 | 0 | — | — | 0 | 0 | — |
| toggle | collected | 755 / 755 | 0 | 100.00% | 100.00% | 0 | 0 | 90% (met) |

Coverage artifacts: [/home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/results/20261226T052851Z-0ef5d51d/functional-coverage.json](../results/20261226T052851Z-0ef5d51d/functional-coverage.json); [/home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/results/20261226T052851Z-0ef5d51d/coverage.html](../results/20261226T052851Z-0ef5d51d/coverage.html); [/home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/results/20261226T052851Z-0ef5d51d/native/25231b67f4a46877505632720d5b97005299dd077c3f5e93b7b092d65b557c46/coverage.dat](../results/20261226T052851Z-0ef5d51d/native/25231b67f4a46877505632720d5b97005299dd077c3f5e93b7b092d65b557c46/coverage.dat)

### Scenario-to-case traceability

Each row is a planned contract. Matches are non-selftest cases with a tagged, passed/failed call phase, not proof of native execution or field checking. Raw outcomes are not requirement verdicts; rows can share nodeids.

Maintained contracts: [design](spec/design/MemTrigger.md); [verification](spec/verification/MemTrigger.md); [manual reviews](reviews).

| Scenario | Requirement / basis | Source | Scope / reason | Call-phase cases | Raw outcomes |
|---|---|---|---|---|---|
| S-ACTION-BP-ENABLED | R-ACTION-BP / open | [MemTrigger/design&#95;&#95;load-trigger.md&#35;3-语义 与 MemTrigger/MemTrigger.sv&#35;149-155 冲突](../../MemTrigger/design__load-trigger.md#3-%E8%AF%AD%E4%B9%89%20%E4%B8%8E%20MemTrigger%2FMemTrigger.sv%23149-155%20%E5%86%B2%E7%AA%81) | deferred / 资料与 RTL 的断点输出编码 4&&#35;x27;h0 对 4&&#35;x27;hA 冲突未解决（R-ACTION-BP basis=open）；需设计 owner 提供 TriggerAction 定义，关闭条件为确认编码并补齐独立 expected 与比较 | No matching call-phase candidates recorded | — |
| S-ACTION-BP-PRECONDITION | R-ACTION-BP / open | [MemTrigger/design&#95;&#95;load-trigger.md&#35;3-语义 与 MemTrigger/MemTrigger.sv&#35;149-155 冲突](../../MemTrigger/design__load-trigger.md#3-%E8%AF%AD%E4%B9%89%20%E4%B8%8E%20MemTrigger%2FMemTrigger.sv%23149-155%20%E5%86%B2%E7%AA%81) | active | [C24](#case-24), [C27](#case-27) | PASS: 2 |
| S-ACTION-DMODE | R-ACTION-DMODE / inferred | [MemTrigger/MemTrigger.sv&#35;143-148](../../MemTrigger/MemTrigger.sv#143-148) | active | [C24](#case-24), [C28](#case-28) | PASS: 2 |
| S-ACTION-DMODE-PRIORITY | R-ACTION-DMODE / inferred | [MemTrigger/MemTrigger.sv&#35;143-148](../../MemTrigger/MemTrigger.sv#143-148) | active | [C2](#case-2), [C24](#case-24) | PASS: 2 |
| S-ACTION-MULTI-SLOT | R-ACTION-DMODE / inferred | [MemTrigger/MemTrigger.sv&#35;143-148](../../MemTrigger/MemTrigger.sv#143-148) | active | [C24](#case-24), [C29](#case-29) | PASS: 2 |
| S-ACTION-NONE-BP-DISABLED | R-ACTION-NONE / inferred | [MemTrigger/MemTrigger.sv&#35;143-155](../../MemTrigger/MemTrigger.sv#143-155) | active | [C1](#case-1), [C24](#case-24) | PASS: 2 |
| S-ACTION-NONE-DEFAULT | R-ACTION-NONE / inferred | [MemTrigger/MemTrigger.sv&#35;143-155](../../MemTrigger/MemTrigger.sv#143-155) | active | [C4](#case-4), [C24](#case-24) | PASS: 2 |
| S-ACTION-NONE-UNSUPPORTED | R-ACTION-NONE / inferred | [MemTrigger/MemTrigger.sv&#35;143-155](../../MemTrigger/MemTrigger.sv#143-155) | active | [C24](#case-24), [C30](#case-30) | PASS: 2 |
| S-CHAIN-PREV-TIMING | R-CHAIN-GATE / inferred | [MemTrigger/design&#95;&#95;load-trigger.md&#35;3-语义](../../MemTrigger/design__load-trigger.md#3-%E8%AF%AD%E4%B9%89) | active | [C3](#case-3), [C24](#case-24) | PASS: 2 |
| S-CHAIN-RAW-NOT-CANFIRE | R-CHAIN-GATE / inferred | [MemTrigger/design&#95;&#95;load-trigger.md&#35;3-语义](../../MemTrigger/design__load-trigger.md#3-%E8%AF%AD%E4%B9%89) | active | [C24](#case-24), [C31](#case-31) | PASS: 2 |
| S-CHAIN-SELF | R-CHAIN-GATE / inferred | [MemTrigger/design&#95;&#95;load-trigger.md&#35;3-语义](../../MemTrigger/design__load-trigger.md#3-%E8%AF%AD%E4%B9%89) | active | [C32](#case-32) | PASS: 1 |
| S-SCALAR-MATCH-EQ | R-SCALAR-MATCH / inferred | [MemTrigger/design&#95;&#95;load-trigger.md&#35;3-语义](../../MemTrigger/design__load-trigger.md#3-%E8%AF%AD%E4%B9%89) | active | [C5](#case-5), [C25](#case-25) | PASS: 2 |
| S-SCALAR-MATCH-GE | R-SCALAR-MATCH / inferred | [MemTrigger/design&#95;&#95;load-trigger.md&#35;3-语义](../../MemTrigger/design__load-trigger.md#3-%E8%AF%AD%E4%B9%89) | active | [C25](#case-25), [C33](#case-33) | PASS: 2 |
| S-SCALAR-MATCH-HIGHBITS | R-SCALAR-MATCH / inferred | [MemTrigger/design&#95;&#95;load-trigger.md&#35;3-语义](../../MemTrigger/design__load-trigger.md#3-%E8%AF%AD%E4%B9%89) | active | [C25](#case-25), [C34](#case-34) | PASS: 2 |
| S-SCALAR-MATCH-LT | R-SCALAR-MATCH / inferred | [MemTrigger/design&#95;&#95;load-trigger.md&#35;3-语义](../../MemTrigger/design__load-trigger.md#3-%E8%AF%AD%E4%B9%89) | active | [C25](#case-25), [C35](#case-35) | PASS: 2 |
| S-SCALAR-MATCH-NAPOT | R-SCALAR-MATCH / inferred | [MemTrigger/design&#95;&#95;load-trigger.md&#35;3-语义](../../MemTrigger/design__load-trigger.md#3-%E8%AF%AD%E4%B9%89) | active | [C36](#case-36) | PASS: 1 |
| S-SCALAR-SUPPRESS-DEBUGMODE | R-SCALAR-SUPPRESS / inferred | [MemTrigger/design&#95;&#95;load-trigger.md&#35;3-语义](../../MemTrigger/design__load-trigger.md#3-%E8%AF%AD%E4%B9%89) | active | [C6](#case-6) | PASS: 1 |
| S-SCALAR-SUPPRESS-ISPRF | R-SCALAR-SUPPRESS / inferred | [MemTrigger/design&#95;&#95;load-trigger.md&#35;3-语义](../../MemTrigger/design__load-trigger.md#3-%E8%AF%AD%E4%B9%89) | active | [C37](#case-37) | PASS: 1 |
| S-SCALAR-SUPPRESS-LOAD | R-SCALAR-SUPPRESS / inferred | [MemTrigger/design&#95;&#95;load-trigger.md&#35;3-语义](../../MemTrigger/design__load-trigger.md#3-%E8%AF%AD%E4%B9%89) | active | [C38](#case-38) | PASS: 1 |
| S-SCALAR-SUPPRESS-SELECT | R-SCALAR-SUPPRESS / inferred | [MemTrigger/design&#95;&#95;load-trigger.md&#35;3-语义](../../MemTrigger/design__load-trigger.md#3-%E8%AF%AD%E4%B9%89) | active | [C39](#case-39) | PASS: 1 |
| S-SCALAR-SUPPRESS-TENABLE | R-SCALAR-SUPPRESS / inferred | [MemTrigger/design&#95;&#95;load-trigger.md&#35;3-语义](../../MemTrigger/design__load-trigger.md#3-%E8%AF%AD%E4%B9%89) | active | [C40](#case-40) | PASS: 1 |
| S-VEC-MATCH-HIGH60 | R-VEC-MATCH / inferred | [MemTrigger/design&#95;&#95;load-trigger.md&#35;3-语义](../../MemTrigger/design__load-trigger.md#3-%E8%AF%AD%E4%B9%89) | active | [C7](#case-7), [C26](#case-26) | PASS: 2 |
| S-VEC-MATCH-ISPRF | R-VEC-MATCH / inferred | [MemTrigger/design&#95;&#95;load-trigger.md&#35;3-语义](../../MemTrigger/design__load-trigger.md#3-%E8%AF%AD%E4%B9%89) | active | [C8](#case-8) | PASS: 1 |
| S-VEC-MATCH-MASK-BITS | R-VEC-MATCH / inferred | [MemTrigger/design&#95;&#95;load-trigger.md&#35;3-语义](../../MemTrigger/design__load-trigger.md#3-%E8%AF%AD%E4%B9%89) | active | [C41](#case-41) | PASS: 1 |
| S-VEC-MISMATCH-HIGH60-TRUNC | R-VEC-SUPPRESS / inferred | [MemTrigger/design&#95;&#95;load-trigger.md&#35;3-语义](../../MemTrigger/design__load-trigger.md#3-%E8%AF%AD%E4%B9%89) | active | [C26](#case-26), [C42](#case-42) | PASS: 2 |
| S-VEC-MISMATCH-MASK | R-VEC-SUPPRESS / inferred | [MemTrigger/design&#95;&#95;load-trigger.md&#35;3-语义](../../MemTrigger/design__load-trigger.md#3-%E8%AF%AD%E4%B9%89) | active | [C43](#case-43) | PASS: 1 |
| S-VEC-SUPPRESS-DEBUGMODE | R-VEC-SUPPRESS / inferred | [MemTrigger/design&#95;&#95;load-trigger.md&#35;3-语义](../../MemTrigger/design__load-trigger.md#3-%E8%AF%AD%E4%B9%89) | active | [C44](#case-44) | PASS: 1 |
| S-VEC-SUPPRESS-LOAD | R-VEC-SUPPRESS / inferred | [MemTrigger/design&#95;&#95;load-trigger.md&#35;3-语义](../../MemTrigger/design__load-trigger.md#3-%E8%AF%AD%E4%B9%89) | active | [C45](#case-45) | PASS: 1 |
| S-VEC-SUPPRESS-SELECT | R-VEC-SUPPRESS / inferred | [MemTrigger/design&#95;&#95;load-trigger.md&#35;3-语义](../../MemTrigger/design__load-trigger.md#3-%E8%AF%AD%E4%B9%89) | active | [C46](#case-46) | PASS: 1 |
| S-VEC-SUPPRESS-TENABLE | R-VEC-SUPPRESS / inferred | [MemTrigger/design&#95;&#95;load-trigger.md&#35;3-语义](../../MemTrigger/design__load-trigger.md#3-%E8%AF%AD%E4%B9%89) | active | [C47](#case-47) | PASS: 1 |

### Bug / issue records

Failed case count: 0. Current-run issue record count: 0. Independent root-cause count: not established. Each current failure needs its own CASE report.

### Detailed cases

Look up the exact nodeid in [cases.json](../results/20261226T052851Z-0ef5d51d/cases.json) for full phase fields, capture text and truncation counts. Scenario tags refer to the planned contracts above. Implementation status, accepted stimulus, actual comparisons and per-UID completion are not established by this run receipt. Captured messages are not parsed into comparisons, completion or effective seed evidence. Waveform links do not prove analysis or continued file availability.

<a id="case-1"></a>

<details><summary>C1 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;action&#95;breakpoint&#95;disabled&#95;by&#95;bp&#95;exp&#95;zero</summary>

- selftest: false; roles: api; scenario tags: S-ACTION-NONE-BP-DISABLED
- declared_native_seed: 789854; effective native seed: not proved by receipt.
- Native DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py; matching build IDs: 25231b67f4a46877505632720d5b97005299dd077c3f5e93b7b092d65b557c46
- Waveform: [results/20261226T052851Z-0ef5d51d/waveforms/main/dut-7.fst](../results/20261226T052851Z-0ef5d51d/waveforms/main/dut-7.fst); DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.010919664986431599 | not recorded |
| call | passed | 0.0054643540643155575 | not recorded |
| teardown | passed | 0.01596209593117237 | not recorded |

</details>

<a id="case-2"></a>

<details><summary>C2 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;action&#95;debug&#95;mode&#95;priority&#95;over&#95;breakpoint</summary>

- selftest: false; roles: api; scenario tags: S-ACTION-DMODE-PRIORITY
- declared_native_seed: 789854; effective native seed: not proved by receipt.
- Native DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py; matching build IDs: 25231b67f4a46877505632720d5b97005299dd077c3f5e93b7b092d65b557c46
- Waveform: [results/20261226T052851Z-0ef5d51d/waveforms/main/dut-6.fst](../results/20261226T052851Z-0ef5d51d/waveforms/main/dut-6.fst); DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.011071572080254555 | not recorded |
| call | passed | 0.023922684835270047 | not recorded |
| teardown | passed | 0.017319678096100688 | not recorded |

</details>

<a id="case-3"></a>

<details><summary>C3 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;chain&#95;prev&#95;timing&#95;gate</summary>

- selftest: false; roles: api; scenario tags: S-CHAIN-PREV-TIMING
- declared_native_seed: 789854; effective native seed: not proved by receipt.
- Native DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py; matching build IDs: 25231b67f4a46877505632720d5b97005299dd077c3f5e93b7b092d65b557c46
- Waveform: [results/20261226T052851Z-0ef5d51d/waveforms/main/dut-5.fst](../results/20261226T052851Z-0ef5d51d/waveforms/main/dut-5.fst); DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01090423297137022 | not recorded |
| call | passed | 0.03226486896164715 | not recorded |
| teardown | passed | 0.017800432862713933 | not recorded |

</details>

<a id="case-4"></a>

<details><summary>C4 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;minimal&#95;legal&#95;transaction&#95;has&#95;no&#95;action</summary>

- selftest: false; roles: api; scenario tags: S-ACTION-NONE-DEFAULT
- declared_native_seed: 789854; effective native seed: not proved by receipt.
- Native DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py; matching build IDs: 25231b67f4a46877505632720d5b97005299dd077c3f5e93b7b092d65b557c46
- Waveform: [results/20261226T052851Z-0ef5d51d/waveforms/main/dut-0.fst](../results/20261226T052851Z-0ef5d51d/waveforms/main/dut-0.fst); DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.018384187947958708 | not recorded |
| call | passed | 0.014138597995042801 | not recorded |
| teardown | passed | 0.017226955154910684 | not recorded |

</details>

<a id="case-5"></a>

<details><summary>C5 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;scalar&#95;eq&#95;first&#95;response&#95;ordering&#95;and&#95;mismatch</summary>

- selftest: false; roles: api; scenario tags: S-SCALAR-MATCH-EQ
- declared_native_seed: 789854; effective native seed: not proved by receipt.
- Native DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py; matching build IDs: 25231b67f4a46877505632720d5b97005299dd077c3f5e93b7b092d65b557c46
- Waveform: [results/20261226T052851Z-0ef5d51d/waveforms/main/dut-1.fst](../results/20261226T052851Z-0ef5d51d/waveforms/main/dut-1.fst); DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.011274174088612199 | not recorded |
| call | passed | 0.013608371140435338 | not recorded |
| teardown | passed | 0.01638098107650876 | not recorded |

</details>

<a id="case-6"></a>

<details><summary>C6 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;scalar&#95;suppression&#95;debug&#95;mode</summary>

- selftest: false; roles: api; scenario tags: S-SCALAR-SUPPRESS-DEBUGMODE
- declared_native_seed: 789854; effective native seed: not proved by receipt.
- Native DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py; matching build IDs: 25231b67f4a46877505632720d5b97005299dd077c3f5e93b7b092d65b557c46
- Waveform: [results/20261226T052851Z-0ef5d51d/waveforms/main/dut-2.fst](../results/20261226T052851Z-0ef5d51d/waveforms/main/dut-2.fst); DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01048218016512692 | not recorded |
| call | passed | 0.005326104816049337 | not recorded |
| teardown | passed | 0.01676180399954319 | not recorded |

</details>

<a id="case-7"></a>

<details><summary>C7 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;vector&#95;high60&#95;and&#95;selected&#95;mask&#95;bit</summary>

- selftest: false; roles: api; scenario tags: S-VEC-MATCH-HIGH60
- declared_native_seed: 789854; effective native seed: not proved by receipt.
- Native DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py; matching build IDs: 25231b67f4a46877505632720d5b97005299dd077c3f5e93b7b092d65b557c46
- Waveform: [results/20261226T052851Z-0ef5d51d/waveforms/main/dut-3.fst](../results/20261226T052851Z-0ef5d51d/waveforms/main/dut-3.fst); DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.010454562027007341 | not recorded |
| call | passed | 0.0379695650190115 | not recorded |
| teardown | passed | 0.016450176015496254 | not recorded |

</details>

<a id="case-8"></a>

<details><summary>C8 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;vector&#95;ignores&#95;is&#95;prf</summary>

- selftest: false; roles: api; scenario tags: S-VEC-MATCH-ISPRF
- declared_native_seed: 789854; effective native seed: not proved by receipt.
- Native DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py; matching build IDs: 25231b67f4a46877505632720d5b97005299dd077c3f5e93b7b092d65b557c46
- Waveform: [results/20261226T052851Z-0ef5d51d/waveforms/main/dut-4.fst](../results/20261226T052851Z-0ef5d51d/waveforms/main/dut-4.fst); DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.010735020972788334 | not recorded |
| call | passed | 0.013223131885752082 | not recorded |
| teardown | passed | 0.01618033996783197 | not recorded |

</details>

<a id="case-9"></a>

<details><summary>C9 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;bundle&#95;binds&#95;all&#95;real&#95;ports</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 789854; effective native seed: not proved by receipt.
- Native DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py; matching build IDs: 25231b67f4a46877505632720d5b97005299dd077c3f5e93b7b092d65b557c46

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.006771726068109274 | not recorded |
| call | passed | 0.002155969850718975 | not recorded |
| teardown | passed | 0.007416119100525975 | not recorded |

</details>

<a id="case-10"></a>

<details><summary>C10 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;bundle&#95;rejects&#95;direction&#95;mismatch</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 789854; effective native seed: not proved by receipt.
- Native DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py; matching build IDs: 25231b67f4a46877505632720d5b97005299dd077c3f5e93b7b092d65b557c46

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.007254413794726133 | not recorded |
| call | passed | 0.000733531080186367 | not recorded |
| teardown | passed | 0.007475337013602257 | not recorded |

</details>

<a id="case-11"></a>

<details><summary>C11 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;bundle&#95;rejects&#95;extra&#95;field</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 789854; effective native seed: not proved by receipt.
- Native DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py; matching build IDs: 25231b67f4a46877505632720d5b97005299dd077c3f5e93b7b092d65b557c46

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.006739122094586492 | not recorded |
| call | passed | 0.0006418440025299788 | not recorded |
| teardown | passed | 0.0073606090154498816 | not recorded |

</details>

<a id="case-12"></a>

<details><summary>C12 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;bundle&#95;rejects&#95;missing&#95;field</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 789854; effective native seed: not proved by receipt.
- Native DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py; matching build IDs: 25231b67f4a46877505632720d5b97005299dd077c3f5e93b7b092d65b557c46

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.006656880024820566 | not recorded |
| call | passed | 0.0006820289418101311 | not recorded |
| teardown | passed | 0.007268441142514348 | not recorded |

</details>

<a id="case-13"></a>

<details><summary>C13 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;bundle&#95;rejects&#95;width&#95;mismatch</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 789854; effective native seed: not proved by receipt.
- Native DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py; matching build IDs: 25231b67f4a46877505632720d5b97005299dd077c3f5e93b7b092d65b557c46

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.006669556954875588 | not recorded |
| call | passed | 0.000665122177451849 | not recorded |
| teardown | passed | 0.007636481896042824 | not recorded |

</details>

<a id="case-14"></a>

<details><summary>C14 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;duplicate&#95;driver&#95;claim&#95;is&#95;rejected</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 789854; effective native seed: not proved by receipt.
- Native DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py; matching build IDs: 25231b67f4a46877505632720d5b97005299dd077c3f5e93b7b092d65b557c46

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.006930995034053922 | not recorded |
| call | passed | 0.0033739928621798754 | not recorded |
| teardown | passed | 0.007745462004095316 | not recorded |

</details>

<a id="case-15"></a>

<details><summary>C15 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;input&#95;driver&#95;owns&#95;only&#95;inputs&#95;and&#95;output&#95;not&#95;drivable</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 789854; effective native seed: not proved by receipt.
- Native DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py; matching build IDs: 25231b67f4a46877505632720d5b97005299dd077c3f5e93b7b092d65b557c46

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.006653796881437302 | not recorded |
| call | passed | 0.003128768876194954 | not recorded |
| teardown | passed | 0.007394114043563604 | not recorded |

</details>

<a id="case-16"></a>

<details><summary>C16 · PASS · tests/test&#95;coverage&#95;model&#95;selftest.py::test&#95;coverage&#95;model&#95;selftest</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00017400691285729408 | not recorded |
| call | passed | 0.013257803162559867 | not recorded |
| teardown | passed | 0.00014271214604377747 | not recorded |

</details>

<a id="case-17"></a>

<details><summary>C17 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;rejects&#95;output&#95;and&#95;input&#95;mismatch</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 789854; effective native seed: not proved by receipt.
- Native DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py; matching build IDs: 25231b67f4a46877505632720d5b97005299dd077c3f5e93b7b092d65b557c46

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.009659369010478258 | not recorded |
| call | passed | 0.0018250180874019861 | not recorded |
| teardown | passed | 0.008627325994893909 | not recorded |

</details>

<a id="case-18"></a>

<details><summary>C18 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;driver&#95;rejects&#95;missing&#95;field&#95;and&#95;finish&#95;detects&#95;unaccepted</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 789854; effective native seed: not proved by receipt.
- Native DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py; matching build IDs: 25231b67f4a46877505632720d5b97005299dd077c3f5e93b7b092d65b557c46

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.008581656962633133 | not recorded |
| call | passed | 0.0005943670403212309 | not recorded |
| teardown | passed | 0.007368297083303332 | not recorded |

</details>

<a id="case-19"></a>

<details><summary>C19 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;lifecycle&#95;close&#95;then&#95;reuse</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 789854; effective native seed: not proved by receipt.
- Native DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py; matching build IDs: 25231b67f4a46877505632720d5b97005299dd077c3f5e93b7b092d65b557c46

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0061490528751164675 | not recorded |
| call | passed | 0.007507573114708066 | not recorded |
| teardown | passed | 0.0075402939692139626 | not recorded |

</details>

<a id="case-20"></a>

<details><summary>C20 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;positive&#95;apply&#95;compare&#95;and&#95;coverage</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 789854; effective native seed: not proved by receipt.
- Native DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py; matching build IDs: 25231b67f4a46877505632720d5b97005299dd077c3f5e93b7b092d65b557c46

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.009917826857417822 | not recorded |
| call | passed | 0.003954764921218157 | not recorded |
| teardown | passed | 0.14544470491819084 | not recorded |

</details>

<a id="case-21"></a>

<details><summary>C21 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;finish&#95;detects&#95;unconsumed&#95;observation</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 789854; effective native seed: not proved by receipt.
- Native DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py; matching build IDs: 25231b67f4a46877505632720d5b97005299dd077c3f5e93b7b092d65b557c46

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.009716920088976622 | not recorded |
| call | passed | 0.0015011269133538008 | not recorded |
| teardown | passed | 0.007351030828431249 | not recorded |

</details>

<a id="case-22"></a>

<details><summary>C22 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;open&#95;breakpoint&#95;branch&#95;not&#95;counted&#95;as&#95;checked</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 789854; effective native seed: not proved by receipt.
- Native DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py; matching build IDs: 25231b67f4a46877505632720d5b97005299dd077c3f5e93b7b092d65b557c46

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00831576599739492 | not recorded |
| call | passed | 0.002328127156943083 | not recorded |
| teardown | passed | 0.007704881019890308 | not recorded |

</details>

<a id="case-23"></a>

<details><summary>C23 · PASS · tests/test&#95;fixture&#95;smoke.py::test&#95;native&#95;dut&#95;fixture</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 789854; effective native seed: not proved by receipt.
- Native DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py; matching build IDs: 25231b67f4a46877505632720d5b97005299dd077c3f5e93b7b092d65b557c46

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.008670761017128825 | not recorded |
| call | passed | 0.0016517569310963154 | not recorded |
| teardown | passed | 0.007557709002867341 | not recorded |

</details>

<a id="case-24"></a>

<details><summary>C24 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;multislot&#95;chain&#95;action</summary>

- selftest: false; roles: random; scenario tags: S-ACTION-BP-PRECONDITION, S-ACTION-DMODE, S-ACTION-DMODE-PRIORITY, S-ACTION-MULTI-SLOT, S-ACTION-NONE-BP-DISABLED, S-ACTION-NONE-DEFAULT, S-ACTION-NONE-UNSUPPORTED, S-CHAIN-PREV-TIMING, S-CHAIN-RAW-NOT-CANFIRE
- declared_native_seed: 789854; effective native seed: not proved by receipt.
- Native DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py; matching build IDs: 25231b67f4a46877505632720d5b97005299dd077c3f5e93b7b092d65b557c46
- Waveform: [results/20261226T052851Z-0ef5d51d/waveforms/main/dut-10.fst](../results/20261226T052851Z-0ef5d51d/waveforms/main/dut-10.fst); DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.009299257071688771 | not recorded |
| call | passed | 0.6834615170955658 | not recorded |
| teardown | passed | 0.020937057910487056 | not recorded |

</details>

<a id="case-25"></a>

<details><summary>C25 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;scalar&#95;path</summary>

- selftest: false; roles: random; scenario tags: S-SCALAR-MATCH-EQ, S-SCALAR-MATCH-GE, S-SCALAR-MATCH-HIGHBITS, S-SCALAR-MATCH-LT
- declared_native_seed: 789854; effective native seed: not proved by receipt.
- Native DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py; matching build IDs: 25231b67f4a46877505632720d5b97005299dd077c3f5e93b7b092d65b557c46
- Waveform: [results/20261226T052851Z-0ef5d51d/waveforms/main/dut-8.fst](../results/20261226T052851Z-0ef5d51d/waveforms/main/dut-8.fst); DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.009184373077005148 | not recorded |
| call | passed | 0.41241637617349625 | not recorded |
| teardown | passed | 0.015274180099368095 | not recorded |

</details>

<a id="case-26"></a>

<details><summary>C26 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;vector&#95;path</summary>

- selftest: false; roles: random; scenario tags: S-VEC-MATCH-HIGH60, S-VEC-MISMATCH-HIGH60-TRUNC
- declared_native_seed: 789854; effective native seed: not proved by receipt.
- Native DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py; matching build IDs: 25231b67f4a46877505632720d5b97005299dd077c3f5e93b7b092d65b557c46
- Waveform: [results/20261226T052851Z-0ef5d51d/waveforms/main/dut-9.fst](../results/20261226T052851Z-0ef5d51d/waveforms/main/dut-9.fst); DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.009149305988103151 | not recorded |
| call | passed | 0.47549678198993206 | not recorded |
| teardown | passed | 0.01518152211792767 | not recorded |

</details>

<a id="case-27"></a>

<details><summary>C27 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;action&#95;bp&#95;precondition</summary>

- selftest: false; roles: api; scenario tags: S-ACTION-BP-PRECONDITION
- declared_native_seed: 789854; effective native seed: not proved by receipt.
- Native DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py; matching build IDs: 25231b67f4a46877505632720d5b97005299dd077c3f5e93b7b092d65b557c46
- Waveform: [results/20261226T052851Z-0ef5d51d/waveforms/main/dut-30.fst](../results/20261226T052851Z-0ef5d51d/waveforms/main/dut-30.fst); DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00951453996822238 | not recorded |
| call | passed | 0.006081246072426438 | not recorded |
| teardown | passed | 0.01350614707916975 | not recorded |

</details>

<a id="case-28"></a>

<details><summary>C28 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;action&#95;dmode</summary>

- selftest: false; roles: api; scenario tags: S-ACTION-DMODE
- declared_native_seed: 789854; effective native seed: not proved by receipt.
- Native DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py; matching build IDs: 25231b67f4a46877505632720d5b97005299dd077c3f5e93b7b092d65b557c46
- Waveform: [results/20261226T052851Z-0ef5d51d/waveforms/main/dut-28.fst](../results/20261226T052851Z-0ef5d51d/waveforms/main/dut-28.fst); DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.009219488129019737 | not recorded |
| call | passed | 0.007962321164086461 | not recorded |
| teardown | passed | 0.013568931026384234 | not recorded |

</details>

<a id="case-29"></a>

<details><summary>C29 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;action&#95;multi&#95;slot</summary>

- selftest: false; roles: api; scenario tags: S-ACTION-MULTI-SLOT
- declared_native_seed: 789854; effective native seed: not proved by receipt.
- Native DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py; matching build IDs: 25231b67f4a46877505632720d5b97005299dd077c3f5e93b7b092d65b557c46
- Waveform: [results/20261226T052851Z-0ef5d51d/waveforms/main/dut-29.fst](../results/20261226T052851Z-0ef5d51d/waveforms/main/dut-29.fst); DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00973505899310112 | not recorded |
| call | passed | 0.009233874967321754 | not recorded |
| teardown | passed | 0.013957235030829906 | not recorded |

</details>

<a id="case-30"></a>

<details><summary>C30 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;action&#95;none&#95;unsupported</summary>

- selftest: false; roles: api; scenario tags: S-ACTION-NONE-UNSUPPORTED
- declared_native_seed: 789854; effective native seed: not proved by receipt.
- Native DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py; matching build IDs: 25231b67f4a46877505632720d5b97005299dd077c3f5e93b7b092d65b557c46
- Waveform: [results/20261226T052851Z-0ef5d51d/waveforms/main/dut-31.fst](../results/20261226T052851Z-0ef5d51d/waveforms/main/dut-31.fst); DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00919310306198895 | not recorded |
| call | passed | 0.029252263950183988 | not recorded |
| teardown | passed | 0.018569687148556113 | not recorded |

</details>

<a id="case-31"></a>

<details><summary>C31 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;chain&#95;raw&#95;not&#95;canfire</summary>

- selftest: false; roles: api; scenario tags: S-CHAIN-RAW-NOT-CANFIRE
- declared_native_seed: 789854; effective native seed: not proved by receipt.
- Native DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py; matching build IDs: 25231b67f4a46877505632720d5b97005299dd077c3f5e93b7b092d65b557c46
- Waveform: [results/20261226T052851Z-0ef5d51d/waveforms/main/dut-27.fst](../results/20261226T052851Z-0ef5d51d/waveforms/main/dut-27.fst); DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.009676957968622446 | not recorded |
| call | passed | 0.014348707161843777 | not recorded |
| teardown | passed | 0.014945463044568896 | not recorded |

</details>

<a id="case-32"></a>

<details><summary>C32 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;chain&#95;self</summary>

- selftest: false; roles: api; scenario tags: S-CHAIN-SELF
- declared_native_seed: 789854; effective native seed: not proved by receipt.
- Native DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py; matching build IDs: 25231b67f4a46877505632720d5b97005299dd077c3f5e93b7b092d65b557c46
- Waveform: [results/20261226T052851Z-0ef5d51d/waveforms/main/dut-26.fst](../results/20261226T052851Z-0ef5d51d/waveforms/main/dut-26.fst); DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.010932494886219501 | not recorded |
| call | passed | 0.01518517592921853 | not recorded |
| teardown | passed | 0.015151560073718429 | not recorded |

</details>

<a id="case-33"></a>

<details><summary>C33 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;scalar&#95;match&#95;ge</summary>

- selftest: false; roles: api; scenario tags: S-SCALAR-MATCH-GE
- declared_native_seed: 789854; effective native seed: not proved by receipt.
- Native DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py; matching build IDs: 25231b67f4a46877505632720d5b97005299dd077c3f5e93b7b092d65b557c46
- Waveform: [results/20261226T052851Z-0ef5d51d/waveforms/main/dut-11.fst](../results/20261226T052851Z-0ef5d51d/waveforms/main/dut-11.fst); DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.013175343163311481 | not recorded |
| call | passed | 0.014618918998166919 | not recorded |
| teardown | passed | 0.017013294156640768 | not recorded |

</details>

<a id="case-34"></a>

<details><summary>C34 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;scalar&#95;match&#95;highbits</summary>

- selftest: false; roles: api; scenario tags: S-SCALAR-MATCH-HIGHBITS
- declared_native_seed: 789854; effective native seed: not proved by receipt.
- Native DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py; matching build IDs: 25231b67f4a46877505632720d5b97005299dd077c3f5e93b7b092d65b557c46
- Waveform: [results/20261226T052851Z-0ef5d51d/waveforms/main/dut-14.fst](../results/20261226T052851Z-0ef5d51d/waveforms/main/dut-14.fst); DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.012249282095581293 | not recorded |
| call | passed | 0.0412737769074738 | not recorded |
| teardown | passed | 0.017407854087650776 | not recorded |

</details>

<a id="case-35"></a>

<details><summary>C35 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;scalar&#95;match&#95;lt</summary>

- selftest: false; roles: api; scenario tags: S-SCALAR-MATCH-LT
- declared_native_seed: 789854; effective native seed: not proved by receipt.
- Native DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py; matching build IDs: 25231b67f4a46877505632720d5b97005299dd077c3f5e93b7b092d65b557c46
- Waveform: [results/20261226T052851Z-0ef5d51d/waveforms/main/dut-12.fst](../results/20261226T052851Z-0ef5d51d/waveforms/main/dut-12.fst); DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.012735778000205755 | not recorded |
| call | passed | 0.014219062868505716 | not recorded |
| teardown | passed | 0.01976527809165418 | not recorded |

</details>

<a id="case-36"></a>

<details><summary>C36 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;scalar&#95;match&#95;napot</summary>

- selftest: false; roles: api; scenario tags: S-SCALAR-MATCH-NAPOT
- declared_native_seed: 789854; effective native seed: not proved by receipt.
- Native DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py; matching build IDs: 25231b67f4a46877505632720d5b97005299dd077c3f5e93b7b092d65b557c46
- Waveform: [results/20261226T052851Z-0ef5d51d/waveforms/main/dut-13.fst](../results/20261226T052851Z-0ef5d51d/waveforms/main/dut-13.fst); DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.011264532105997205 | not recorded |
| call | passed | 0.011493776924908161 | not recorded |
| teardown | passed | 0.020062128780409694 | not recorded |

</details>

<a id="case-37"></a>

<details><summary>C37 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;scalar&#95;suppress&#95;isprf</summary>

- selftest: false; roles: api; scenario tags: S-SCALAR-SUPPRESS-ISPRF
- declared_native_seed: 789854; effective native seed: not proved by receipt.
- Native DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py; matching build IDs: 25231b67f4a46877505632720d5b97005299dd077c3f5e93b7b092d65b557c46
- Waveform: [results/20261226T052851Z-0ef5d51d/waveforms/main/dut-16.fst](../results/20261226T052851Z-0ef5d51d/waveforms/main/dut-16.fst); DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.012580284150317311 | not recorded |
| call | passed | 0.005539220990613103 | not recorded |
| teardown | passed | 0.017113748006522655 | not recorded |

</details>

<a id="case-38"></a>

<details><summary>C38 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;scalar&#95;suppress&#95;load</summary>

- selftest: false; roles: api; scenario tags: S-SCALAR-SUPPRESS-LOAD
- declared_native_seed: 789854; effective native seed: not proved by receipt.
- Native DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py; matching build IDs: 25231b67f4a46877505632720d5b97005299dd077c3f5e93b7b092d65b557c46
- Waveform: [results/20261226T052851Z-0ef5d51d/waveforms/main/dut-18.fst](../results/20261226T052851Z-0ef5d51d/waveforms/main/dut-18.fst); DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00983451190404594 | not recorded |
| call | passed | 0.005424499046057463 | not recorded |
| teardown | passed | 0.0159343839623034 | not recorded |

</details>

<a id="case-39"></a>

<details><summary>C39 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;scalar&#95;suppress&#95;select</summary>

- selftest: false; roles: api; scenario tags: S-SCALAR-SUPPRESS-SELECT
- declared_native_seed: 789854; effective native seed: not proved by receipt.
- Native DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py; matching build IDs: 25231b67f4a46877505632720d5b97005299dd077c3f5e93b7b092d65b557c46
- Waveform: [results/20261226T052851Z-0ef5d51d/waveforms/main/dut-15.fst](../results/20261226T052851Z-0ef5d51d/waveforms/main/dut-15.fst); DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.012552764033898711 | not recorded |
| call | passed | 0.005220209015533328 | not recorded |
| teardown | passed | 0.017123105004429817 | not recorded |

</details>

<a id="case-40"></a>

<details><summary>C40 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;scalar&#95;suppress&#95;tenable</summary>

- selftest: false; roles: api; scenario tags: S-SCALAR-SUPPRESS-TENABLE
- declared_native_seed: 789854; effective native seed: not proved by receipt.
- Native DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py; matching build IDs: 25231b67f4a46877505632720d5b97005299dd077c3f5e93b7b092d65b557c46
- Waveform: [results/20261226T052851Z-0ef5d51d/waveforms/main/dut-17.fst](../results/20261226T052851Z-0ef5d51d/waveforms/main/dut-17.fst); DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.015308683039620519 | not recorded |
| call | passed | 0.005802897969260812 | not recorded |
| teardown | passed | 0.15843242406845093 | not recorded |

</details>

<a id="case-41"></a>

<details><summary>C41 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;vector&#95;match&#95;mask&#95;bits</summary>

- selftest: false; roles: api; scenario tags: S-VEC-MATCH-MASK-BITS
- declared_native_seed: 789854; effective native seed: not proved by receipt.
- Native DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py; matching build IDs: 25231b67f4a46877505632720d5b97005299dd077c3f5e93b7b092d65b557c46
- Waveform: [results/20261226T052851Z-0ef5d51d/waveforms/main/dut-19.fst](../results/20261226T052851Z-0ef5d51d/waveforms/main/dut-19.fst); DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01086158910766244 | not recorded |
| call | passed | 0.1372845189180225 | not recorded |
| teardown | passed | 0.017390382010489702 | not recorded |

</details>

<a id="case-42"></a>

<details><summary>C42 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;vector&#95;mismatch&#95;high60&#95;trunc</summary>

- selftest: false; roles: api; scenario tags: S-VEC-MISMATCH-HIGH60-TRUNC
- declared_native_seed: 789854; effective native seed: not proved by receipt.
- Native DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py; matching build IDs: 25231b67f4a46877505632720d5b97005299dd077c3f5e93b7b092d65b557c46
- Waveform: [results/20261226T052851Z-0ef5d51d/waveforms/main/dut-20.fst](../results/20261226T052851Z-0ef5d51d/waveforms/main/dut-20.fst); DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01097464095801115 | not recorded |
| call | passed | 0.011459163157269359 | not recorded |
| teardown | passed | 0.01656202902086079 | not recorded |

</details>

<a id="case-43"></a>

<details><summary>C43 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;vector&#95;mismatch&#95;mask</summary>

- selftest: false; roles: api; scenario tags: S-VEC-MISMATCH-MASK
- declared_native_seed: 789854; effective native seed: not proved by receipt.
- Native DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py; matching build IDs: 25231b67f4a46877505632720d5b97005299dd077c3f5e93b7b092d65b557c46
- Waveform: [results/20261226T052851Z-0ef5d51d/waveforms/main/dut-21.fst](../results/20261226T052851Z-0ef5d51d/waveforms/main/dut-21.fst); DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.010921136010438204 | not recorded |
| call | passed | 0.1033135000616312 | not recorded |
| teardown | passed | 0.020107807824388146 | not recorded |

</details>

<a id="case-44"></a>

<details><summary>C44 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;vector&#95;suppress&#95;debugmode</summary>

- selftest: false; roles: api; scenario tags: S-VEC-SUPPRESS-DEBUGMODE
- declared_native_seed: 789854; effective native seed: not proved by receipt.
- Native DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py; matching build IDs: 25231b67f4a46877505632720d5b97005299dd077c3f5e93b7b092d65b557c46
- Waveform: [results/20261226T052851Z-0ef5d51d/waveforms/main/dut-23.fst](../results/20261226T052851Z-0ef5d51d/waveforms/main/dut-23.fst); DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.012956146150827408 | not recorded |
| call | passed | 0.005125767085701227 | not recorded |
| teardown | passed | 0.02112717996351421 | not recorded |

</details>

<a id="case-45"></a>

<details><summary>C45 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;vector&#95;suppress&#95;load</summary>

- selftest: false; roles: api; scenario tags: S-VEC-SUPPRESS-LOAD
- declared_native_seed: 789854; effective native seed: not proved by receipt.
- Native DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py; matching build IDs: 25231b67f4a46877505632720d5b97005299dd077c3f5e93b7b092d65b557c46
- Waveform: [results/20261226T052851Z-0ef5d51d/waveforms/main/dut-25.fst](../results/20261226T052851Z-0ef5d51d/waveforms/main/dut-25.fst); DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.011026225984096527 | not recorded |
| call | passed | 0.00469752517528832 | not recorded |
| teardown | passed | 0.01363182789646089 | not recorded |

</details>

<a id="case-46"></a>

<details><summary>C46 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;vector&#95;suppress&#95;select</summary>

- selftest: false; roles: api; scenario tags: S-VEC-SUPPRESS-SELECT
- declared_native_seed: 789854; effective native seed: not proved by receipt.
- Native DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py; matching build IDs: 25231b67f4a46877505632720d5b97005299dd077c3f5e93b7b092d65b557c46
- Waveform: [results/20261226T052851Z-0ef5d51d/waveforms/main/dut-22.fst](../results/20261226T052851Z-0ef5d51d/waveforms/main/dut-22.fst); DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.010742961894720793 | not recorded |
| call | passed | 0.0054343079682439566 | not recorded |
| teardown | passed | 0.01629423093982041 | not recorded |

</details>

<a id="case-47"></a>

<details><summary>C47 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;vector&#95;suppress&#95;tenable</summary>

- selftest: false; roles: api; scenario tags: S-VEC-SUPPRESS-TENABLE
- declared_native_seed: 789854; effective native seed: not proved by receipt.
- Native DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py; matching build IDs: 25231b67f4a46877505632720d5b97005299dd077c3f5e93b7b092d65b557c46
- Waveform: [results/20261226T052851Z-0ef5d51d/waveforms/main/dut-24.fst](../results/20261226T052851Z-0ef5d51d/waveforms/main/dut-24.fst); DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.013842984102666378 | not recorded |
| call | passed | 0.004994918825104833 | not recorded |
| teardown | passed | 0.01577115780673921 | not recorded |

</details>

<a id="case-48"></a>

<details><summary>C48 · PASS · tests/test&#95;transaction&#95;api&#95;selftest.py::test&#95;invalid&#95;api&#95;request&#95;is&#95;rejected&#95;before&#95;drive</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 789854; effective native seed: not proved by receipt.
- Native DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py; matching build IDs: 25231b67f4a46877505632720d5b97005299dd077c3f5e93b7b092d65b557c46

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.014740643789991736 | not recorded |
| call | passed | 0.0011963529977947474 | not recorded |
| teardown | passed | 0.013215221930295229 | not recorded |

</details>

<a id="case-49"></a>

<details><summary>C49 · PASS · tests/test&#95;transaction&#95;api&#95;selftest.py::test&#95;minimal&#95;and&#95;positive&#95;transactions&#95;have&#95;fixed&#95;expected</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 789854; effective native seed: not proved by receipt.
- Native DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py; matching build IDs: 25231b67f4a46877505632720d5b97005299dd077c3f5e93b7b092d65b557c46

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.011786634102463722 | not recorded |
| call | passed | 0.0027348201256245375 | not recorded |
| teardown | passed | 0.010976686840876937 | not recorded |

</details>

<a id="case-50"></a>

<details><summary>C50 · PASS · tests/test&#95;transaction&#95;api&#95;selftest.py::test&#95;transaction&#95;phases&#95;are&#95;distinct&#95;and&#95;ordered</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 789854; effective native seed: not proved by receipt.
- Native DUT: class: DUTMemTrigger; source: /home/piyan/XS/workspace/output/task-000041/workspace/ut&#95;project/dut/MemTrigger/&#95;&#95;init&#95;&#95;.py; matching build IDs: 25231b67f4a46877505632720d5b97005299dd077c3f5e93b7b092d65b557c46

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.010979211889207363 | not recorded |
| call | passed | 0.002463608980178833 | not recorded |
| teardown | passed | 0.14539511199109256 | not recorded |

</details>

<a id="case-51"></a>

<details><summary>C51 · PASS · tests/test&#95;transaction&#95;api&#95;selftest.py::test&#95;transaction&#95;shape&#95;validation&#95;rejects&#95;missing&#95;unknown&#95;and&#95;width</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0002369300927966833 | not recorded |
| call | passed | 0.002201360883191228 | not recorded |
| teardown | passed | 0.0001447449903935194 | not recorded |

</details>

### Run provenance and original artifacts

- Recorded runtime: python: /home/piyan/.venvs/ucagent/bin/python; toffee&#95;module: /home/piyan/.venvs/ucagent/lib/python3.12/site-packages/toffee/&#95;&#95;init&#95;&#95;.py; toffee&#95;version: 2.4.1; xcomm&#95;version: 2.1.0
- Recorded selection: keyword: ; markers: ; targets: tests
- Recorded exit code: 0 (not a hardware verdict)
- Source-map identity: files: 49; sha256: 4a1a3a0f9482634b410ae294b22af30685132ef3699a433ce596d3791a88d35e
- Receipt signature: 93ac4d3d08e2ab50733c78dc0c9a6b01dce432bcd9b490135cf45b9f1e512dd3

The receipt and manifest retain source hashes and build identities. Equal requested or declared seeds do not establish identical native stimulus across versions.

- [results/20261226T052851Z-0ef5d51d/cases.json](../results/20261226T052851Z-0ef5d51d/cases.json)
- [results/20261226T052851Z-0ef5d51d/junit.xml](../results/20261226T052851Z-0ef5d51d/junit.xml)
- [results/20261226T052851Z-0ef5d51d/manifest.json](../results/20261226T052851Z-0ef5d51d/manifest.json)
- [results/20261226T052851Z-0ef5d51d/receipt.json](../results/20261226T052851Z-0ef5d51d/receipt.json)
- [results/20261226T052851Z-0ef5d51d/stderr.log](../results/20261226T052851Z-0ef5d51d/stderr.log)
- [results/20261226T052851Z-0ef5d51d/stdout.log](../results/20261226T052851Z-0ef5d51d/stdout.log)

<!-- toffee-ut-summary:end -->
