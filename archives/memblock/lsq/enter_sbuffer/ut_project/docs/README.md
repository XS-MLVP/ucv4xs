
# EnterSbufferQueue Toffee UT 验证报告

## 本轮交付结论

本轮按 full configured scope 交付 EnterSbufferQueue 的 Toffee 单元验证结果。当前有效签名全量运行是 [results/20261225T175403Z-1706ca8a](../results/20261225T175403Z-1706ca8a)（seed=563577，full_selection=true）。该运行没有失败节点（含设施自检），因此本阶段不建立 docs/bugs/open 或 docs/bugs/closed 下的 CASE 目录，也不存在需要逐例对账的缺陷报告；不预建 reproduce.md 或 fix.md，历史记录保留原义，不把旧轮 FAIL 改为 PASS。

生成摘要与完整机器数据见 [delivery-summary.json](delivery-summary.json)。以下说明生成摘要之外的范围、缺口、覆盖、设施状态与下一步。

## 验收范围与边界

- 验收范围：EnterSbufferQueue 生成 RTL 的行为级 Toffee UT，包含非 selftest 功能用例与环境/覆盖自检，全量选择覆盖设计/验证规格维护的 active 场景；覆盖正式功能组、原生 line/branch/toggle 采集与审阅。
- 已确认依据：工作区为 derive 模式，启动输入未提供独立的 Sbuffer 接口或复位合同文档，因此规格中的需求依据均为 inferred 或 open；本轮实测只能证明当前判据下的行为，不构成独立硬件正确性证明。
- 硬件验收边界：当前没有 RTL 根因确认，也没有硬件通过结论；工作流完成与交付报告不等于硬件验收通过。

## 已知 gap 与残余责任

- open 需求项：R-RESET-EDGE（复位边沿与保持拍的独立合同未确认）、R-RESET-DATA-OPEN（无效 lane payload 未比较）、R-DOMAIN-LEGAL（io_toSbuffer_req_1_ready 合法前缀来源未由 Sbuffer 接口合同确认）。
- 观察缺口：源码字段 prefetch、vecValid 与 full/freeCount 未导出到当前顶层 EnterSbufferQueue.sv，当前端口无法证明其值传递；静态候选 S-OBS-1 保持 unconfirmed，需设计 owner 或上层 Sbuffer 提供消费者合同，或导出包含该字段的新 top 后补测。
- 静态候选 S-ADMIT-1 保持 out-of-domain：非法 ready 前缀 (0,1) 由适配层静态拒绝，不属于合法动态输入域，需 Sbuffer 接口合同确认 ready1 蕴含 ready0 的来源。
- 无效 lane payload 的保持或清零语义（R-RESET-DATA-OPEN）仅按 open 记录，当前检查器只比较 valid lane；未比较范围不能当作通过。
- 上述残余项未关闭前不宣称整个 EnterSbufferQueue 硬件或全部接口合同通过。

## 覆盖要求、采集与复核

- 功能覆盖：属于本任务验收要求；当前签名全量已采集功能覆盖并复核正式组与交叉项，结论见生成摘要块与机器数据。
- 原生覆盖：属于本任务验收要求；line、branch、toggle 已从当前全量采集并完成审阅。全部零点对应当前构建下不可达的生成胶水代码（初始块 if(reset) 真分支与顶层 DPI $finish 导出函数），已逐项登记 justified 依据；未删除 bin、未降低阈值、未扩大排除范围。
- 覆盖审阅绑定当前签名全量；旧运行与历史审阅引用保持可追溯。

## 设施状态与下一步

- 设施状态：环境自检、checker 正负控制与设施错误路径用例通过；当前全量未产生原生 DUT 波形（receipt 的 waveforms 为空，详细用例记录 “Native DUT produced no waveform”），因此本轮没有可用的波形级根因证据。本轮无失败节点，波形缺口未影响当前 PASS 汇总；后续若需波形复核，应先核对 trace 构建与波形登记。
- 下一步：请设计/接口负责人提供独立 Sbuffer 接口合同、复位边沿与保持拍合同以及复位后无效 lane 语义，以关闭 R-DOMAIN-LEGAL、R-RESET-EDGE、R-RESET-DATA-OPEN；若需要 prefetch、vecValid、full、freeCount 的传递证明，请提供包含这些字段的顶层或消费者合同后补充验证。取得独立输入后按变更影响重新审计规格与用例，并运行新的签名全量。



<!-- toffee-ut-summary:start -->

## ToffeeUT result

**Delivery status: INCOMPLETE**

- Run: [results/20261225T175403Z-1706ca8a](../results/20261225T175403Z-1706ca8a)
- Full selection: true; requested seed: 563577
- Full machine evidence: [delivery-summary.json](delivery-summary.json)

Counts are exact pytest nodeids. Non-selftest means functional-candidate selection, not proof of implementation or checking. Exit code 0 and coverage hits are not hardware PASS.

| Case population | Total | Raw outcomes |
|---|---:|---|
| all | 41 | PASS: 41 |
| functional | 22 | PASS: 22 |
| selftest | 19 | PASS: 19 |

### Scope and evidence gaps

- Unconfirmed requirements: R-RESET-STATE, R-RESET-EDGE, R-RESET-DATA-OPEN, R-DOMAIN-LEGAL, R-ADMIT-READY, R-ADMIT-ACCEPT, R-ORDER-FIFO, R-ORDER-COMPACT, R-ORDER-NO-BYPASS, R-ORDER-EMPTY, R-HOLD-BACKPRESSURE, R-REUSE-CAPACITY, R-REUSE-FULL-BLOCK, R-CREDIT-PRESERVE, R-CREDIT-SPLIT, R-CREDIT-SAME-CYCLE, R-PAYLOAD-FIELDS, R-IDLE-NOISE, R-CONCURRENT-CONSERVE, R-CONCURRENT-THROUGHPUT
- Scope exclusions: static:S-ADMIT-1, static:S-OBS-1
- Static candidates: id: S-ASSERT-1; source: EnterSbufferQueue/NewStoreQueue.scala; status: ruled-out, id: S-RESET-1; source: EnterSbufferQueue/EnterSbufferQueue.sv; status: ruled-out, id: S-CREDIT-1; source: EnterSbufferQueue/EnterSbufferQueue.sv; status: ruled-out, id: S-PTR-1; source: EnterSbufferQueue/EnterSbufferQueue.sv; status: ruled-out, id: S-ADMIT-1; source: EnterSbufferQueue/EnterSbufferQueue.sv; status: out-of-domain, id: S-OBS-1; source: EnterSbufferQueue/NewStoreQueue.scala; status: unconfirmed

Functional coverage target met: true. Native coverage required: true; review state: complete.

| Native metric | Collection | Hit / found | Zero points | Raw | Effective | Justified | Optional gaps | Target |
|---|---|---:|---:|---:|---:|---:|---:|---|
| line | collected | 63 / 75 | 12 | 84.00% | 100.00% | 12 | 0 | 99% (met) |
| branch | collected | 7 / 8 | 1 | 87.50% | 100.00% | 1 | 0 | 99% (met) |
| toggle | collected | 2482 / 2482 | 0 | 100.00% | 100.00% | 0 | 0 | 90% (met) |

Coverage artifacts: [/home/piyan/XS/workspace/output/task-000035/workspace/ut&#95;project/results/20261225T175403Z-1706ca8a/functional-coverage.json](../results/20261225T175403Z-1706ca8a/functional-coverage.json); [/home/piyan/XS/workspace/output/task-000035/workspace/ut&#95;project/results/20261225T175403Z-1706ca8a/coverage.html](../results/20261225T175403Z-1706ca8a/coverage.html); [/home/piyan/XS/workspace/output/task-000035/workspace/ut&#95;project/results/20261225T175403Z-1706ca8a/native/5158987ac28af311e2883df9381eb464fc63fb71547e2e8c4c5818f0fb1fa5d7/coverage.dat](../results/20261225T175403Z-1706ca8a/native/5158987ac28af311e2883df9381eb464fc63fb71547e2e8c4c5818f0fb1fa5d7/coverage.dat)

### Scenario-to-case traceability

Each row is a planned contract. Matches are non-selftest cases with a tagged, passed/failed call phase, not proof of native execution or field checking. Raw outcomes are not requirement verdicts; rows can share nodeids.

Maintained contracts: [design](spec/design/EnterSbufferQueue.md); [verification](spec/verification/EnterSbufferQueue.md); [manual reviews](reviews).

| Scenario | Requirement / basis | Source | Scope / reason | Call-phase cases | Raw outcomes |
|---|---|---|---|---|---|
| S-ADMIT-BLOCKED | R-ADMIT-ACCEPT / inferred | [EnterSbufferQueue/design&#95;&#95;enter-sbuffer-queue.md&#35;section-2](../../EnterSbufferQueue/design__enter-sbuffer-queue.md#section-2) | active | [C5](#case-5) | PASS: 1 |
| S-ADMIT-DUAL | R-ADMIT-ACCEPT / inferred | [EnterSbufferQueue/design&#95;&#95;enter-sbuffer-queue.md&#35;section-2](../../EnterSbufferQueue/design__enter-sbuffer-queue.md#section-2) | active | [C4](#case-4) | PASS: 1 |
| S-ADMIT-PARTIAL | R-ADMIT-ACCEPT / inferred | [EnterSbufferQueue/design&#95;&#95;enter-sbuffer-queue.md&#35;section-2](../../EnterSbufferQueue/design__enter-sbuffer-queue.md#section-2) | active | [C12](#case-12) | PASS: 1 |
| S-ADMIT-READY | R-ADMIT-READY / inferred | [EnterSbufferQueue/EnterSbufferQueue.sv&#35;L109-L125](../../EnterSbufferQueue/EnterSbufferQueue.sv#L109-L125) | active | [C6](#case-6), [C7](#case-7) | PASS: 2 |
| S-ADMIT-SINGLE | R-ADMIT-ACCEPT / inferred | [EnterSbufferQueue/design&#95;&#95;enter-sbuffer-queue.md&#35;section-2](../../EnterSbufferQueue/design__enter-sbuffer-queue.md#section-2) | active | [C10](#case-10) | PASS: 1 |
| S-CONCURRENT-CONSERVE | R-CONCURRENT-CONSERVE / inferred | [EnterSbufferQueue/design&#95;&#95;enter-sbuffer-queue.md&#35;section-4](../../EnterSbufferQueue/design__enter-sbuffer-queue.md#section-4) | active | [C36](#case-36) | PASS: 1 |
| S-CONCURRENT-THROUGHPUT | R-CONCURRENT-THROUGHPUT / inferred | [EnterSbufferQueue/design&#95;&#95;enter-sbuffer-queue.md&#35;section-4](../../EnterSbufferQueue/design__enter-sbuffer-queue.md#section-4) | active | [C37](#case-37) | PASS: 1 |
| S-CREDIT-PRESERVE | R-CREDIT-PRESERVE / inferred | [EnterSbufferQueue/design&#95;&#95;enter-sbuffer-queue.md&#35;section-3](../../EnterSbufferQueue/design__enter-sbuffer-queue.md#section-3) | active | [C3](#case-3) | PASS: 1 |
| S-CREDIT-SAME-CYCLE | R-CREDIT-SAME-CYCLE / inferred | [EnterSbufferQueue/EnterSbufferQueue.sv&#35;L145-L162](../../EnterSbufferQueue/EnterSbufferQueue.sv#L145-L162) | active | [C15](#case-15), [C16](#case-16) | PASS: 2 |
| S-CREDIT-SPLIT-PAIR | R-CREDIT-SPLIT / inferred | [EnterSbufferQueue/design&#95;&#95;enter-sbuffer-queue.md&#35;section-3](../../EnterSbufferQueue/design__enter-sbuffer-queue.md#section-3) | active | [C3](#case-3) | PASS: 1 |
| S-CREDIT-SPLIT-SEPARATE | R-CREDIT-SPLIT / inferred | [EnterSbufferQueue/design&#95;&#95;enter-sbuffer-queue.md&#35;section-3](../../EnterSbufferQueue/design__enter-sbuffer-queue.md#section-3) | active | [C38](#case-38) | PASS: 1 |
| S-CREDIT-ZERO | R-CREDIT-SPLIT / inferred | [EnterSbufferQueue/design&#95;&#95;enter-sbuffer-queue.md&#35;section-3](../../EnterSbufferQueue/design__enter-sbuffer-queue.md#section-3) | active | [C3](#case-3) | PASS: 1 |
| S-DOMAIN-STATIC | R-DOMAIN-LEGAL / open | [EnterSbufferQueue/design&#95;&#95;enter-sbuffer-queue.md&#35;section-2](../../EnterSbufferQueue/design__enter-sbuffer-queue.md#section-2) | active | [C41](#case-41) | PASS: 1 |
| S-HOLD-BACKPRESSURE | R-HOLD-BACKPRESSURE / inferred | [EnterSbufferQueue/design&#95;&#95;enter-sbuffer-queue.md&#35;section-3](../../EnterSbufferQueue/design__enter-sbuffer-queue.md#section-3) | active | [C1](#case-1), [C2](#case-2) | PASS: 2 |
| S-IDLE-NOISE | R-IDLE-NOISE / inferred | [EnterSbufferQueue/design&#95;&#95;enter-sbuffer-queue.md&#35;section-2](../../EnterSbufferQueue/design__enter-sbuffer-queue.md#section-2) | active | [C8](#case-8), [C9](#case-9) | PASS: 2 |
| S-ORDER-COMPACT | R-ORDER-COMPACT / inferred | [EnterSbufferQueue/design&#95;&#95;enter-sbuffer-queue.md&#35;section-2](../../EnterSbufferQueue/design__enter-sbuffer-queue.md#section-2) | active | [C1](#case-1) | PASS: 1 |
| S-ORDER-EMPTY | R-ORDER-EMPTY / inferred | [EnterSbufferQueue/EnterSbufferQueue.sv&#35;L295-L296](../../EnterSbufferQueue/EnterSbufferQueue.sv#L295-L296) | active | [C10](#case-10) | PASS: 1 |
| S-ORDER-FIFO | R-ORDER-FIFO / inferred | [EnterSbufferQueue/design&#95;&#95;enter-sbuffer-queue.md&#35;section-3](../../EnterSbufferQueue/design__enter-sbuffer-queue.md#section-3) | active | [C4](#case-4) | PASS: 1 |
| S-ORDER-NO-BYPASS | R-ORDER-NO-BYPASS / inferred | [EnterSbufferQueue/design&#95;&#95;enter-sbuffer-queue.md&#35;section-3](../../EnterSbufferQueue/design__enter-sbuffer-queue.md#section-3) | active | [C15](#case-15) | PASS: 1 |
| S-PAYLOAD-ROTATE | R-PAYLOAD-FIELDS / inferred | [EnterSbufferQueue/design&#95;&#95;enter-sbuffer-queue.md&#35;section-1](../../EnterSbufferQueue/design__enter-sbuffer-queue.md#section-1) | active | [C13](#case-13) | PASS: 1 |
| S-PAYLOAD-WALK | R-PAYLOAD-FIELDS / inferred | [EnterSbufferQueue/design&#95;&#95;enter-sbuffer-queue.md&#35;section-1](../../EnterSbufferQueue/design__enter-sbuffer-queue.md#section-1) | active | [C13](#case-13) | PASS: 1 |
| S-RESET-DATA | R-RESET-DATA-OPEN / open | [EnterSbufferQueue/EnterSbufferQueue.sv&#35;L130-L163](../../EnterSbufferQueue/EnterSbufferQueue.sv#L130-L163) | active | [C39](#case-39) | PASS: 1 |
| S-RESET-EDGE | R-RESET-EDGE / open | [EnterSbufferQueue/EnterSbufferQueue.sv&#35;L170-L201](../../EnterSbufferQueue/EnterSbufferQueue.sv#L170-L201) | active | [C40](#case-40) | PASS: 1 |
| S-RESET-IDLE | R-RESET-STATE / inferred | [EnterSbufferQueue/design&#95;&#95;enter-sbuffer-queue.md&#35;section-3](../../EnterSbufferQueue/design__enter-sbuffer-queue.md#section-3) | active | [C14](#case-14) | PASS: 1 |
| S-RESET-OUTSTANDING | R-RESET-STATE / inferred | [EnterSbufferQueue/design&#95;&#95;enter-sbuffer-queue.md&#35;section-3](../../EnterSbufferQueue/design__enter-sbuffer-queue.md#section-3) | active | [C14](#case-14) | PASS: 1 |
| S-REUSE-FULL | R-REUSE-FULL-BLOCK / inferred | [EnterSbufferQueue/EnterSbufferQueue.sv&#35;L117-L123](../../EnterSbufferQueue/EnterSbufferQueue.sv#L117-L123) | active | [C6](#case-6), [C7](#case-7) | PASS: 2 |
| S-REUSE-ONE-ONE | R-REUSE-CAPACITY / inferred | [EnterSbufferQueue/EnterSbufferQueue.sv&#35;L109-L123](../../EnterSbufferQueue/EnterSbufferQueue.sv#L109-L123) | active | [C15](#case-15), [C16](#case-16) | PASS: 2 |
| S-REUSE-ONE-TWO | R-REUSE-CAPACITY / inferred | [EnterSbufferQueue/EnterSbufferQueue.sv&#35;L109-L123](../../EnterSbufferQueue/EnterSbufferQueue.sv#L109-L123) | active | [C11](#case-11) | PASS: 1 |
| S-REUSE-TWO-ONE | R-REUSE-CAPACITY / inferred | [EnterSbufferQueue/EnterSbufferQueue.sv&#35;L109-L123](../../EnterSbufferQueue/EnterSbufferQueue.sv#L109-L123) | active | [C6](#case-6) | PASS: 1 |
| S-REUSE-TWO-TWO | R-REUSE-CAPACITY / inferred | [EnterSbufferQueue/EnterSbufferQueue.sv&#35;L109-L123](../../EnterSbufferQueue/EnterSbufferQueue.sv#L109-L123) | active | [C7](#case-7) | PASS: 1 |

### Bug / issue records

Failed case count: 0. Current-run issue record count: 0. Independent root-cause count: not established. Each current failure needs its own CASE report.

### Detailed cases

Look up the exact nodeid in [cases.json](../results/20261225T175403Z-1706ca8a/cases.json) for full phase fields, capture text and truncation counts. Scenario tags refer to the planned contracts above. Implementation status, accepted stimulus, actual comparisons and per-UID completion are not established by this run receipt. Captured messages are not parsed into comparisons, completion or effective seed evidence. Waveform links do not prove analysis or continued file availability.

<a id="case-1"></a>

<details><summary>C1 · PASS · tests/test&#95;basic&#95;api.py::test&#95;backpressure&#95;hold&#95;and&#95;lane0&#95;compaction</summary>

- selftest: false; roles: api; scenario tags: S-HOLD-BACKPRESSURE, S-ORDER-COMPACT
- declared_native_seed: 563577; effective native seed: not proved by receipt.
- Native DUT: class: DUTEnterSbufferQueue; source: /home/piyan/XS/workspace/output/task-000035/workspace/ut&#95;project/dut/EnterSbufferQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 5158987ac28af311e2883df9381eb464fc63fb71547e2e8c4c5818f0fb1fa5d7
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.019781121984124184 | not recorded |
| call | passed | 0.021486892132088542 | not recorded |
| teardown | passed | 0.04541316884569824 | not recorded |

</details>

<a id="case-2"></a>

<details><summary>C2 · PASS · tests/test&#95;basic&#95;api.py::test&#95;backpressure&#95;three&#95;plus&#95;cycles&#95;single&#95;and&#95;dual</summary>

- selftest: false; roles: api; scenario tags: S-HOLD-BACKPRESSURE
- declared_native_seed: 563577; effective native seed: not proved by receipt.
- Native DUT: class: DUTEnterSbufferQueue; source: /home/piyan/XS/workspace/output/task-000035/workspace/ut&#95;project/dut/EnterSbufferQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 5158987ac28af311e2883df9381eb464fc63fb71547e2e8c4c5818f0fb1fa5d7
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.028059607138857245 | not recorded |
| call | passed | 0.05652074585668743 | not recorded |
| teardown | passed | 0.055775487096980214 | not recorded |

</details>

<a id="case-3"></a>

<details><summary>C3 · PASS · tests/test&#95;basic&#95;api.py::test&#95;credit&#95;false&#95;and&#95;split&#95;pair&#95;pulses</summary>

- selftest: false; roles: api; scenario tags: S-CREDIT-PRESERVE, S-CREDIT-SPLIT-PAIR, S-CREDIT-ZERO
- declared_native_seed: 563577; effective native seed: not proved by receipt.
- Native DUT: class: DUTEnterSbufferQueue; source: /home/piyan/XS/workspace/output/task-000035/workspace/ut&#95;project/dut/EnterSbufferQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 5158987ac28af311e2883df9381eb464fc63fb71547e2e8c4c5818f0fb1fa5d7
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02552574104629457 | not recorded |
| call | passed | 0.021425466053187847 | not recorded |
| teardown | passed | 0.03341703210026026 | not recorded |

</details>

<a id="case-4"></a>

<details><summary>C4 · PASS · tests/test&#95;basic&#95;api.py::test&#95;dual&#95;lane&#95;accept&#95;and&#95;fifo&#95;order</summary>

- selftest: false; roles: api; scenario tags: S-ADMIT-DUAL, S-ORDER-FIFO
- declared_native_seed: 563577; effective native seed: not proved by receipt.
- Native DUT: class: DUTEnterSbufferQueue; source: /home/piyan/XS/workspace/output/task-000035/workspace/ut&#95;project/dut/EnterSbufferQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 5158987ac28af311e2883df9381eb464fc63fb71547e2e8c4c5818f0fb1fa5d7
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03397426614537835 | not recorded |
| call | passed | 0.01205473393201828 | not recorded |
| teardown | passed | 0.34941040189005435 | not recorded |

</details>

<a id="case-5"></a>

<details><summary>C5 · PASS · tests/test&#95;basic&#95;api.py::test&#95;full&#95;queue&#95;blocked&#95;offer&#95;no&#95;accept</summary>

- selftest: false; roles: api; scenario tags: S-ADMIT-BLOCKED
- declared_native_seed: 563577; effective native seed: not proved by receipt.
- Native DUT: class: DUTEnterSbufferQueue; source: /home/piyan/XS/workspace/output/task-000035/workspace/ut&#95;project/dut/EnterSbufferQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 5158987ac28af311e2883df9381eb464fc63fb71547e2e8c4c5818f0fb1fa5d7
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.028242506086826324 | not recorded |
| call | passed | 0.01841534790582955 | not recorded |
| teardown | passed | 0.053743612952530384 | not recorded |

</details>

<a id="case-6"></a>

<details><summary>C6 · PASS · tests/test&#95;basic&#95;api.py::test&#95;full&#95;queue&#95;one&#95;fire&#95;compaction&#95;with&#95;new&#95;input</summary>

- selftest: false; roles: api; scenario tags: S-ADMIT-READY, S-REUSE-FULL, S-REUSE-TWO-ONE
- declared_native_seed: 563577; effective native seed: not proved by receipt.
- Native DUT: class: DUTEnterSbufferQueue; source: /home/piyan/XS/workspace/output/task-000035/workspace/ut&#95;project/dut/EnterSbufferQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 5158987ac28af311e2883df9381eb464fc63fb71547e2e8c4c5818f0fb1fa5d7
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02125224517658353 | not recorded |
| call | passed | 0.014323078095912933 | not recorded |
| teardown | passed | 0.03581820195540786 | not recorded |

</details>

<a id="case-7"></a>

<details><summary>C7 · PASS · tests/test&#95;basic&#95;api.py::test&#95;full&#95;queue&#95;two&#95;fire&#95;two&#95;input&#95;reuse</summary>

- selftest: false; roles: api; scenario tags: S-ADMIT-READY, S-REUSE-FULL, S-REUSE-TWO-TWO
- declared_native_seed: 563577; effective native seed: not proved by receipt.
- Native DUT: class: DUTEnterSbufferQueue; source: /home/piyan/XS/workspace/output/task-000035/workspace/ut&#95;project/dut/EnterSbufferQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 5158987ac28af311e2883df9381eb464fc63fb71547e2e8c4c5818f0fb1fa5d7
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026755108032375574 | not recorded |
| call | passed | 0.01734132505953312 | not recorded |
| teardown | passed | 0.05844748020172119 | not recorded |

</details>

<a id="case-8"></a>

<details><summary>C8 · PASS · tests/test&#95;basic&#95;api.py::test&#95;idle&#95;noise&#95;no&#95;side&#95;effect</summary>

- selftest: false; roles: api; scenario tags: S-IDLE-NOISE
- declared_native_seed: 563577; effective native seed: not proved by receipt.
- Native DUT: class: DUTEnterSbufferQueue; source: /home/piyan/XS/workspace/output/task-000035/workspace/ut&#95;project/dut/EnterSbufferQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 5158987ac28af311e2883df9381eb464fc63fb71547e2e8c4c5818f0fb1fa5d7
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.015848502051085234 | not recorded |
| call | passed | 0.01952732214704156 | not recorded |
| teardown | passed | 0.05931171006523073 | not recorded |

</details>

<a id="case-9"></a>

<details><summary>C9 · PASS · tests/test&#95;basic&#95;api.py::test&#95;idle&#95;payload&#95;noise&#95;with&#95;valid&#95;low</summary>

- selftest: false; roles: api; scenario tags: S-IDLE-NOISE
- declared_native_seed: 563577; effective native seed: not proved by receipt.
- Native DUT: class: DUTEnterSbufferQueue; source: /home/piyan/XS/workspace/output/task-000035/workspace/ut&#95;project/dut/EnterSbufferQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 5158987ac28af311e2883df9381eb464fc63fb71547e2e8c4c5818f0fb1fa5d7
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.015274944948032498 | not recorded |
| call | passed | 0.023249948164448142 | not recorded |
| teardown | passed | 0.59255979093723 | not recorded |

</details>

<a id="case-10"></a>

<details><summary>C10 · PASS · tests/test&#95;basic&#95;api.py::test&#95;minimal&#95;legal&#95;transaction&#95;accept&#95;first&#95;response&#95;and&#95;finish</summary>

- selftest: false; roles: api; scenario tags: S-ADMIT-SINGLE, S-ORDER-EMPTY
- declared_native_seed: 563577; effective native seed: not proved by receipt.
- Native DUT: class: DUTEnterSbufferQueue; source: /home/piyan/XS/workspace/output/task-000035/workspace/ut&#95;project/dut/EnterSbufferQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 5158987ac28af311e2883df9381eb464fc63fb71547e2e8c4c5818f0fb1fa5d7
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.030787607887759805 | not recorded |
| call | passed | 0.023026131093502045 | not recorded |
| teardown | passed | 0.04323562514036894 | not recorded |

</details>

<a id="case-11"></a>

<details><summary>C11 · PASS · tests/test&#95;basic&#95;api.py::test&#95;one&#95;fire&#95;two&#95;input&#95;reuse</summary>

- selftest: false; roles: api; scenario tags: S-REUSE-ONE-TWO
- declared_native_seed: 563577; effective native seed: not proved by receipt.
- Native DUT: class: DUTEnterSbufferQueue; source: /home/piyan/XS/workspace/output/task-000035/workspace/ut&#95;project/dut/EnterSbufferQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 5158987ac28af311e2883df9381eb464fc63fb71547e2e8c4c5818f0fb1fa5d7
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.016435203840956092 | not recorded |
| call | passed | 0.012233647983521223 | not recorded |
| teardown | passed | 0.04841763316653669 | not recorded |

</details>

<a id="case-12"></a>

<details><summary>C12 · PASS · tests/test&#95;basic&#95;api.py::test&#95;partial&#95;accept&#95;and&#95;lane0&#95;retry</summary>

- selftest: false; roles: api; scenario tags: S-ADMIT-PARTIAL
- declared_native_seed: 563577; effective native seed: not proved by receipt.
- Native DUT: class: DUTEnterSbufferQueue; source: /home/piyan/XS/workspace/output/task-000035/workspace/ut&#95;project/dut/EnterSbufferQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 5158987ac28af311e2883df9381eb464fc63fb71547e2e8c4c5818f0fb1fa5d7
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03678642911836505 | not recorded |
| call | passed | 0.019942780025303364 | not recorded |
| teardown | passed | 0.04584346408955753 | not recorded |

</details>

<a id="case-13"></a>

<details><summary>C13 · PASS · tests/test&#95;basic&#95;api.py::test&#95;payload&#95;fields&#95;roundtrip&#95;with&#95;slot&#95;wrap</summary>

- selftest: false; roles: api; scenario tags: S-PAYLOAD-ROTATE, S-PAYLOAD-WALK
- declared_native_seed: 563577; effective native seed: not proved by receipt.
- Native DUT: class: DUTEnterSbufferQueue; source: /home/piyan/XS/workspace/output/task-000035/workspace/ut&#95;project/dut/EnterSbufferQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 5158987ac28af311e2883df9381eb464fc63fb71547e2e8c4c5818f0fb1fa5d7
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01547222095541656 | not recorded |
| call | passed | 0.022958609042689204 | not recorded |
| teardown | passed | 0.06388681917451322 | not recorded |

</details>

<a id="case-14"></a>

<details><summary>C14 · PASS · tests/test&#95;basic&#95;api.py::test&#95;reset&#95;cancels&#95;outstanding&#95;and&#95;new&#95;request&#95;completes</summary>

- selftest: false; roles: api; scenario tags: S-RESET-IDLE, S-RESET-OUTSTANDING
- declared_native_seed: 563577; effective native seed: not proved by receipt.
- Native DUT: class: DUTEnterSbufferQueue; source: /home/piyan/XS/workspace/output/task-000035/workspace/ut&#95;project/dut/EnterSbufferQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 5158987ac28af311e2883df9381eb464fc63fb71547e2e8c4c5818f0fb1fa5d7
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.018723227083683014 | not recorded |
| call | passed | 0.020261690951883793 | not recorded |
| teardown | passed | 0.039657609071582556 | not recorded |

</details>

<a id="case-15"></a>

<details><summary>C15 · PASS · tests/test&#95;basic&#95;api.py::test&#95;same&#95;cycle&#95;reuse&#95;no&#95;bypass&#95;and&#95;credit&#95;isolation</summary>

- selftest: false; roles: api; scenario tags: S-CREDIT-SAME-CYCLE, S-ORDER-NO-BYPASS, S-REUSE-ONE-ONE
- declared_native_seed: 563577; effective native seed: not proved by receipt.
- Native DUT: class: DUTEnterSbufferQueue; source: /home/piyan/XS/workspace/output/task-000035/workspace/ut&#95;project/dut/EnterSbufferQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 5158987ac28af311e2883df9381eb464fc63fb71547e2e8c4c5818f0fb1fa5d7
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01675500301644206 | not recorded |
| call | passed | 0.013792357873171568 | not recorded |
| teardown | passed | 0.038283067056909204 | not recorded |

</details>

<a id="case-16"></a>

<details><summary>C16 · PASS · tests/test&#95;basic&#95;api.py::test&#95;same&#95;cycle&#95;reuse&#95;old&#95;false&#95;new&#95;true&#95;credit</summary>

- selftest: false; roles: api; scenario tags: S-CREDIT-SAME-CYCLE, S-REUSE-ONE-ONE
- declared_native_seed: 563577; effective native seed: not proved by receipt.
- Native DUT: class: DUTEnterSbufferQueue; source: /home/piyan/XS/workspace/output/task-000035/workspace/ut&#95;project/dut/EnterSbufferQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 5158987ac28af311e2883df9381eb464fc63fb71547e2e8c4c5818f0fb1fa5d7
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.016547261038795114 | not recorded |
| call | passed | 0.01270261500030756 | not recorded |
| teardown | passed | 0.0279226191341877 | not recorded |

</details>

<a id="case-17"></a>

<details><summary>C17 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;envcheck&#95;async&#95;cleanup&#95;error&#95;does&#95;not&#95;mask&#95;body&#95;error</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 563577; effective native seed: not proved by receipt.
- Native DUT: class: DUTEnterSbufferQueue; source: /home/piyan/XS/workspace/output/task-000035/workspace/ut&#95;project/dut/EnterSbufferQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 5158987ac28af311e2883df9381eb464fc63fb71547e2e8c4c5818f0fb1fa5d7

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02191037405282259 | not recorded |
| call | passed | 0.005525730783119798 | not recorded |
| teardown | passed | 0.04073446802794933 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 117/117; truncated at capture: false): body first error notes with cleanup: &#91;&&#35;x27;independent cleanup error: RuntimeError: injected-execution-cleanup-failure&&#35;x27;&#93;<br>

</details>

<a id="case-18"></a>

<details><summary>C18 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;envcheck&#95;async&#95;cleanup&#95;error&#95;preserved&#95;without&#95;body&#95;error</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 563577; effective native seed: not proved by receipt.
- Native DUT: class: DUTEnterSbufferQueue; source: /home/piyan/XS/workspace/output/task-000035/workspace/ut&#95;project/dut/EnterSbufferQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 5158987ac28af311e2883df9381eb464fc63fb71547e2e8c4c5818f0fb1fa5d7

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01451771310530603 | not recorded |
| call | passed | 0.015219758031889796 | not recorded |
| teardown | passed | 0.050251244101673365 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 60/60; truncated at capture: false): cleanup error preserved: injected-execution-cleanup-failure<br>

</details>

<a id="case-19"></a>

<details><summary>C19 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;envcheck&#95;async&#95;cleanup&#95;preserves&#95;body&#95;first&#95;error</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 563577; effective native seed: not proved by receipt.
- Native DUT: class: DUTEnterSbufferQueue; source: /home/piyan/XS/workspace/output/task-000035/workspace/ut&#95;project/dut/EnterSbufferQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 5158987ac28af311e2883df9381eb464fc63fb71547e2e8c4c5818f0fb1fa5d7

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.013412677915766835 | not recorded |
| call | passed | 0.003660969901829958 | not recorded |
| teardown | passed | 0.033076979918405414 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 56/56; truncated at capture: false): body-first error kept through cleanup: body-first-error<br>

</details>

<a id="case-20"></a>

<details><summary>C20 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;envcheck&#95;bundle&#95;ownership&#95;and&#95;missing&#95;field&#95;controls</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 563577; effective native seed: not proved by receipt.
- Native DUT: class: DUTEnterSbufferQueue; source: /home/piyan/XS/workspace/output/task-000035/workspace/ut&#95;project/dut/EnterSbufferQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 5158987ac28af311e2883df9381eb464fc63fb71547e2e8c4c5818f0fb1fa5d7

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023954835021868348 | not recorded |
| call | passed | 0.002958271885290742 | not recorded |
| teardown | passed | 0.04337996314279735 | not recorded |

</details>

<a id="case-21"></a>

<details><summary>C21 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;envcheck&#95;checker&#95;positive&#95;and&#95;reset&#95;cancel</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00018835603259503841 | not recorded |
| call | passed | 0.0008921320550143719 | not recorded |
| teardown | passed | 0.00013070600107312202 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 161/161; truncated at capture: false): same-cycle consume+accept ledger: {&&#35;x27;offered&&#35;x27;: 2, &&#35;x27;accepted&&#35;x27;: 2, &&#35;x27;completed&&#35;x27;: 2, &&#35;x27;cancelled&&#35;x27;: 0, &&#35;x27;outstanding&&#35;x27;: 0, &&#35;x27;cycles&#95;checked&&#35;x27;: 3, &&#35;x27;checks&&#35;x27;: 3, &&#35;x27;passed&&#35;x27;: 3}<br>

</details>

<a id="case-22"></a>

<details><summary>C22 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;envcheck&#95;checker&#95;single&#95;error&#95;controls</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00012432504445314407 | not recorded |
| call | passed | 0.008160659112036228 | not recorded |
| teardown | passed | 0.00016066106036305428 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 4955/4955; truncated at capture: false): C-PAYLOAD wrong field: entersbufferqueue&#95;cycle mismatch<br>  mode: DIRECT<br>  expected: CheckedCycle(reset=0, in&#95;ready=(1, 0), out&#95;valid=(1, 0), out&#95;payload=(Payload … (see cases.json) … t&#95;payload&#91;0&#93;: expected None, actual Payload(addr=256, vaddr=288, data=4352, mask=256, wline=0)<br>  status: checked=3, passed=2, failed=1, pending=0, processing=0<br>

</details>

<a id="case-23"></a>

<details><summary>C23 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;envcheck&#95;completion&#95;and&#95;facility&#95;errors</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00012497510761022568 | not recorded |
| call | passed | 0.0007688270416110754 | not recorded |
| teardown | passed | 0.00013823481276631355 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 526/526; truncated at capture: false): completion dropped response: accepted requests still outstanding at finish: UID 0<br>completion active-offer rejection: input offer is still active at finish; driv … (see cases.json) … ntity accepted-UID reuse rejection: UID 0 already entered the accepted ledger<br>identity offered-UID mutation rejection: UID 0 reused with different request data<br>

</details>

<a id="case-24"></a>

<details><summary>C24 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;envcheck&#95;duplicate&#95;driver&#95;claim&#95;rejected</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 563577; effective native seed: not proved by receipt.
- Native DUT: class: DUTEnterSbufferQueue; source: /home/piyan/XS/workspace/output/task-000035/workspace/ut&#95;project/dut/EnterSbufferQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 5158987ac28af311e2883df9381eb464fc63fb71547e2e8c4c5818f0fb1fa5d7

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03435744601301849 | not recorded |
| call | passed | 0.002000608015805483 | not recorded |
| teardown | passed | 0.03020468191243708 | not recorded |

</details>

<a id="case-25"></a>

<details><summary>C25 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;envcheck&#95;first&#95;error&#95;is&#95;sticky&#95;and&#95;cleanup&#95;never&#95;rewrites</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00013747578486800194 | not recorded |
| call | passed | 0.00048161507584154606 | not recorded |
| teardown | passed | 0.00012794299982488155 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 703/703; truncated at capture: false): sticky first error: entersbufferqueue&#95;cycle mismatch<br>  mode: DIRECT<br>  expected: CheckedCycle(reset=0, in&#95;ready=(1, 0), out&#95;valid=(1, 0), out&#95;payload=(Payload(ad … (see cases.json) … t&#95;payload&#91;0&#93;.data: expected 4352, actual 4112<br>    out&#95;payload&#91;0&#93;.mask: expected 256, actual 16<br>  status: checked=2, passed=1, failed=1, pending=0, processing=0<br>

</details>

<a id="case-26"></a>

<details><summary>C26 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;envcheck&#95;real&#95;dut&#95;blocked&#95;send&#95;times&#95;out</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 563577; effective native seed: not proved by receipt.
- Native DUT: class: DUTEnterSbufferQueue; source: /home/piyan/XS/workspace/output/task-000035/workspace/ut&#95;project/dut/EnterSbufferQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 5158987ac28af311e2883df9381eb464fc63fb71547e2e8c4c5818f0fb1fa5d7

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.021791727049276233 | not recorded |
| call | passed | 0.006956034107133746 | not recorded |
| teardown | passed | 0.03816955699585378 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 84/84; truncated at capture: false): zero-accept timeout at promised point: offer UIDs (2,) not accepted within 2 cycles<br>

</details>

<a id="case-27"></a>

<details><summary>C27 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;envcheck&#95;real&#95;dut&#95;illegal&#95;ready&#95;prefix&#95;rejected</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 563577; effective native seed: not proved by receipt.
- Native DUT: class: DUTEnterSbufferQueue; source: /home/piyan/XS/workspace/output/task-000035/workspace/ut&#95;project/dut/EnterSbufferQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 5158987ac28af311e2883df9381eb464fc63fb71547e2e8c4c5818f0fb1fa5d7

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.018574626184999943 | not recorded |
| call | passed | 0.02138403314165771 | not recorded |
| teardown | passed | 0.031729869078844786 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 119/119; truncated at capture: false): static ready prefix rejection: illegal output ready prefix: io&#95;toSbuffer&#95;req&#95;1&#95;ready requires io&#95;toSbuffer&#95;req&#95;0&#95;ready<br>

</details>

<a id="case-28"></a>

<details><summary>C28 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;envcheck&#95;real&#95;dut&#95;legal&#95;flow</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 563577; effective native seed: not proved by receipt.
- Native DUT: class: DUTEnterSbufferQueue; source: /home/piyan/XS/workspace/output/task-000035/workspace/ut&#95;project/dut/EnterSbufferQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 5158987ac28af311e2883df9381eb464fc63fb71547e2e8c4c5818f0fb1fa5d7

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.038346577901393175 | not recorded |
| call | passed | 0.02183616510592401 | not recorded |
| teardown | passed | 0.04185776994563639 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 659/659; truncated at capture: false): sampling path captured snapshot: CycleSnapshot(tick=9, reset=0, in&#95;valid=(1, 1), in&#95;ready=(1, 1), in&#95;payload=(Payload(addr=256, vaddr=288, data=4352, mask=256,  … (see cases.json) … 656006620377608, mask=41909, wline=1)), deq&#95;ptr&#95;move=(0, 0), empty=1)<br>finish outstanding rejection: accepted requests still outstanding at finish: UID 0, UID 1<br>

</details>

<a id="case-29"></a>

<details><summary>C29 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;envcheck&#95;real&#95;dut&#95;monitor&#95;path&#95;reports&#95;single&#95;error</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 563577; effective native seed: not proved by receipt.
- Native DUT: class: DUTEnterSbufferQueue; source: /home/piyan/XS/workspace/output/task-000035/workspace/ut&#95;project/dut/EnterSbufferQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 5158987ac28af311e2883df9381eb464fc63fb71547e2e8c4c5818f0fb1fa5d7

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.015175536973401904 | not recorded |
| call | passed | 0.011454082792624831 | not recorded |
| teardown | passed | 0.04263938311487436 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 574/574; truncated at capture: false): REAL-DUT monitor-path single error: entersbufferqueue&#95;cycle mismatch<br>  mode: DIRECT<br>  expected: CheckedCycle(reset=0, in&#95;ready=(1, 1), out&#95;valid=(1, 0), out&#95;pay … (see cases.json) … q&#95;ptr&#95;move=(1, 0), empty=0)<br>  differences:<br>    out&#95;payload&#91;0&#93;.data: expected 4353, actual 4352<br>  status: checked=3, passed=2, failed=1, pending=0, processing=0<br>

</details>

<a id="case-30"></a>

<details><summary>C30 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;envcheck&#95;real&#95;dut&#95;offer&#95;accept&#95;complete&#95;receive&#95;api</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 563577; effective native seed: not proved by receipt.
- Native DUT: class: DUTEnterSbufferQueue; source: /home/piyan/XS/workspace/output/task-000035/workspace/ut&#95;project/dut/EnterSbufferQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 5158987ac28af311e2883df9381eb464fc63fb71547e2e8c4c5818f0fb1fa5d7

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.028093344997614622 | not recorded |
| call | passed | 0.01196420518681407 | not recorded |
| teardown | passed | 0.04203106299974024 | not recorded |

</details>

<a id="case-31"></a>

<details><summary>C31 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;envcheck&#95;real&#95;dut&#95;partial&#95;accept&#95;and&#95;retry</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 563577; effective native seed: not proved by receipt.
- Native DUT: class: DUTEnterSbufferQueue; source: /home/piyan/XS/workspace/output/task-000035/workspace/ut&#95;project/dut/EnterSbufferQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 5158987ac28af311e2883df9381eb464fc63fb71547e2e8c4c5818f0fb1fa5d7

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.031571648083627224 | not recorded |
| call | passed | 0.013419954804703593 | not recorded |
| teardown | passed | 0.048918343149125576 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 424/424; truncated at capture: false): two-lane drain snapshot: CycleSnapshot(tick=15, reset=0, in&#95;valid=(0, 0), in&#95;ready=(1, 1), in&#95;payload=(Payload(addr=0, vaddr=0, data=0, mask=0, wline=0), Payloa … (see cases.json) … payload=(Payload(addr=272, vaddr=304, data=4368, mask=272, wline=0), Payload(addr=288, vaddr=320, data=4384, mask=288, wline=0)), deq&#95;ptr&#95;move=(1, 1), empty=0)<br>

</details>

<a id="case-32"></a>

<details><summary>C32 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;envcheck&#95;real&#95;dut&#95;reset&#95;cancels&#95;outstanding</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 563577; effective native seed: not proved by receipt.
- Native DUT: class: DUTEnterSbufferQueue; source: /home/piyan/XS/workspace/output/task-000035/workspace/ut&#95;project/dut/EnterSbufferQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 5158987ac28af311e2883df9381eb464fc63fb71547e2e8c4c5818f0fb1fa5d7

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02103423187509179 | not recorded |
| call | passed | 0.013242623070254922 | not recorded |
| teardown | passed | 0.02762086084112525 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 422/422; truncated at capture: false): reset cancel snapshot: CycleSnapshot(tick=11, reset=1, in&#95;valid=(0, 0), in&#95;ready=(1, 1), in&#95;payload=(Payload(addr=0, vaddr=0, data=0, mask=0, wline=0), Payload( … (see cases.json) … payload=(Payload(addr=256, vaddr=288, data=4352, mask=256, wline=0), Payload(addr=272, vaddr=304, data=4368, mask=272, wline=0)), deq&#95;ptr&#95;move=(0, 0), empty=1)<br>

</details>

<a id="case-33"></a>

<details><summary>C33 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;envcheck&#95;transaction&#95;field&#95;and&#95;credit&#95;contract</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.007014675997197628 | not recorded |
| call | passed | 0.0005117941182106733 | not recorded |
| teardown | passed | 0.00019750790670514107 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 50/50; truncated at capture: false): transaction field/credit contract errors verified<br>

</details>

<a id="case-34"></a>

<details><summary>C34 · PASS · tests/test&#95;probe&#95;coverage&#95;api.py::test&#95;coverage&#95;groups&#95;and&#95;checkpoint&#95;traceability</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.006127651082351804 | not recorded |
| call | passed | 0.00046053994446992874 | not recorded |
| teardown | passed | 0.00015870505012571812 | not recorded |

</details>

<a id="case-35"></a>

<details><summary>C35 · PASS · tests/test&#95;probe&#95;coverage&#95;api.py::test&#95;manual&#95;sampling&#95;and&#95;auxiliary&#95;selftest&#95;isolation</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00015075597912073135 | not recorded |
| call | passed | 0.006857353029772639 | not recorded |
| teardown | passed | 0.00017802300862967968 | not recorded |

</details>

<a id="case-36"></a>

<details><summary>C36 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;concurrent&#95;random&#95;uid&#95;conservation</summary>

- selftest: false; roles: random; scenario tags: S-CONCURRENT-CONSERVE
- declared_native_seed: 563577; effective native seed: not proved by receipt.
- Native DUT: class: DUTEnterSbufferQueue; source: /home/piyan/XS/workspace/output/task-000035/workspace/ut&#95;project/dut/EnterSbufferQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 5158987ac28af311e2883df9381eb464fc63fb71547e2e8c4c5818f0fb1fa5d7
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024572624126449227 | not recorded |
| call | passed | 0.15722888801246881 | not recorded |
| teardown | passed | 0.04564725514501333 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 99/99; truncated at capture: false): S-CONCURRENT-CONSERVE seed=563577 window=64 traffic&#95;cycles=41 accepted=56 completed=56 max&#95;queue=2<br>

</details>

<a id="case-37"></a>

<details><summary>C37 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;concurrent&#95;sustained&#95;throughput</summary>

- selftest: false; roles: random; scenario tags: S-CONCURRENT-THROUGHPUT
- declared_native_seed: 563577; effective native seed: not proved by receipt.
- Native DUT: class: DUTEnterSbufferQueue; source: /home/piyan/XS/workspace/output/task-000035/workspace/ut&#95;project/dut/EnterSbufferQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 5158987ac28af311e2883df9381eb464fc63fb71547e2e8c4c5818f0fb1fa5d7
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.015589091926813126 | not recorded |
| call | passed | 0.045576710952445865 | not recorded |
| teardown | passed | 0.026303082006052136 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 80/80; truncated at capture: false): S-CONCURRENT-THROUGHPUT seed=563577 window=12 accepted=24 completed=24 stalls=0<br>

</details>

<a id="case-38"></a>

<details><summary>C38 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;credit&#95;split&#95;separate&#95;cycles</summary>

- selftest: false; roles: api; scenario tags: S-CREDIT-SPLIT-SEPARATE
- declared_native_seed: 563577; effective native seed: not proved by receipt.
- Native DUT: class: DUTEnterSbufferQueue; source: /home/piyan/XS/workspace/output/task-000035/workspace/ut&#95;project/dut/EnterSbufferQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 5158987ac28af311e2883df9381eb464fc63fb71547e2e8c4c5818f0fb1fa5d7
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01573682716116309 | not recorded |
| call | passed | 0.03623775392770767 | not recorded |
| teardown | passed | 0.4262785359751433 | not recorded |

</details>

<a id="case-39"></a>

<details><summary>C39 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;reset&#95;data&#95;valid&#95;lane&#95;payload</summary>

- selftest: false; roles: api; scenario tags: S-RESET-DATA
- declared_native_seed: 563577; effective native seed: not proved by receipt.
- Native DUT: class: DUTEnterSbufferQueue; source: /home/piyan/XS/workspace/output/task-000035/workspace/ut&#95;project/dut/EnterSbufferQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 5158987ac28af311e2883df9381eb464fc63fb71547e2e8c4c5818f0fb1fa5d7
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.015975598013028502 | not recorded |
| call | passed | 0.021077095065265894 | not recorded |
| teardown | passed | 0.03726047300733626 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 761/761; truncated at capture: false): S-RESET-DATA valid-lane payload checks passed; open invalid-lane payload observations (not compared): empty=(Payload(addr=78735868309019, vaddr=910652469366714, … (see cases.json) …  wline=1), Payload(addr=17592186044416, vaddr=35184372088832, data=1339673755198158349044581307228491536, mask=4096, wline=0)); R-RESET-DATA-OPEN remains open.<br>

</details>

<a id="case-40"></a>

<details><summary>C40 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;reset&#95;edge&#95;phase&#95;observation</summary>

- selftest: false; roles: api; scenario tags: S-RESET-EDGE
- declared_native_seed: 563577; effective native seed: not proved by receipt.
- Native DUT: class: DUTEnterSbufferQueue; source: /home/piyan/XS/workspace/output/task-000035/workspace/ut&#95;project/dut/EnterSbufferQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 5158987ac28af311e2883df9381eb464fc63fb71547e2e8c4c5818f0fb1fa5d7
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02997340401634574 | not recorded |
| call | passed | 0.047728276113048196 | not recorded |
| teardown | passed | 0.04002315201796591 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 551/551; truncated at capture: false): S-RESET-EDGE observation (R-RESET-EDGE open, not a contract PASS): pre/during/post ticks=&#91;(&&#35;x27;idle&&#35;x27;, 9, 11, 13), (&&#35;x27;idle-near&&#35;x27;, 17, 19), (&&#35;x27;in-flight&&#35;x27;, 25, 27, 29), … (see cases.json) … ter the held rising edge); cleared state was observed in both phases and new UIDs completed normally; contract minimum hold/release timing remains an open gap.<br>

</details>

<a id="case-41"></a>

<details><summary>C41 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;static&#95;legal&#95;domain&#95;rejection</summary>

- selftest: false; roles: api; scenario tags: S-DOMAIN-STATIC
- declared_native_seed: 563577; effective native seed: not proved by receipt.
- Native DUT: class: DUTEnterSbufferQueue; source: /home/piyan/XS/workspace/output/task-000035/workspace/ut&#95;project/dut/EnterSbufferQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 5158987ac28af311e2883df9381eb464fc63fb71547e2e8c4c5818f0fb1fa5d7
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01552231004461646 | not recorded |
| call | passed | 0.017927928827703 | not recorded |
| teardown | passed | 0.04435653379186988 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 304/304; truncated at capture: false): S-DOMAIN-STATIC static rejections: illegal&#95;lane1&#95;credit, illegal&#95;ready&#95;prefix, illegal&#95;valid&#95;prefix, overwide&#95;addr, overwide&#95;data, overwide&#95;mask, overwide&#95;vaddr, overwide&#95;wline; dynamic legal records=7; ready-prefix contract source has no Sbuffer contract in workspace (R-DOMAIN-LEGAL gap remains open).<br>

</details>

### Run provenance and original artifacts

- Recorded runtime: python: /home/piyan/.venvs/ucagent/bin/python; toffee&#95;module: /home/piyan/.venvs/ucagent/lib/python3.12/site-packages/toffee/&#95;&#95;init&#95;&#95;.py; toffee&#95;version: 2.4.1; xcomm&#95;version: 2.1.0
- Recorded selection: keyword: ; markers: ; targets: tests
- Recorded exit code: 0 (not a hardware verdict)
- Source-map identity: files: 44; sha256: 981d9ea4441267ab90945babbe1100facc851e6504a391ab3a2bbef4b040c2b6
- Receipt signature: 17217f58c507504b40c91620ee86722012b57d2675c833ec2872a1e54095b288

The receipt and manifest retain source hashes and build identities. Equal requested or declared seeds do not establish identical native stimulus across versions.

- [results/20261225T175403Z-1706ca8a/cases.json](../results/20261225T175403Z-1706ca8a/cases.json)
- [results/20261225T175403Z-1706ca8a/junit.xml](../results/20261225T175403Z-1706ca8a/junit.xml)
- [results/20261225T175403Z-1706ca8a/manifest.json](../results/20261225T175403Z-1706ca8a/manifest.json)
- [results/20261225T175403Z-1706ca8a/receipt.json](../results/20261225T175403Z-1706ca8a/receipt.json)
- [results/20261225T175403Z-1706ca8a/stderr.log](../results/20261225T175403Z-1706ca8a/stderr.log)
- [results/20261225T175403Z-1706ca8a/stdout.log](../results/20261225T175403Z-1706ca8a/stdout.log)

<!-- toffee-ut-summary:end -->
