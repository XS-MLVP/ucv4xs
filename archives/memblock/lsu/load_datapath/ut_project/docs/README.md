
# Verification report

## 当前结论与交付范围

本次交付基于当前有效完整运行 `results/20261226T055706Z-117417d1`（构建 `e66ba771637f855774771708f21e627309a783c6d3b8d43ad8f653e07db879b0`，请求种子 178762，全量选择）。本轮执行了全部登记用例（非 selftest 功能候选与 selftest 自检），当前签名运行的完整计数与逐例明细以下方工具生成的摘要块及 [delivery-summary.json](delivery-summary.json) 为准，本人工说明不另行手抄计数。

当前签名完整运行的失败节点数为零，因此未创建 `docs/bugs/open/` 下的 CASE 报告；如后续运行出现失败节点，需按 `docs/bugs/issue_template.md` 逐节点发布报告。

### 实际验收范围

- 已接通真实原生 DUT `LoadUnitDataPath` 的事务环境、端口绑定、独立模型 expected、同拍采样比较和完成义务，覆盖流水线、merge/forward、shift、tail、extension、unknown decode 与 domain 场景。
- PASS 表示当前判据下用例通过，即 DUT 输出与候选模型一致，且完成、比较、相位等持续检查通过；不等于独立 ISA 或硬件验收通过。

### 已知 gap 与未证明范围

- `document_mode=derive`，启动时未提供独立输入文档，全部 8 项要求（LDP-CLK-RST、LDP-PIPE、LDP-MERGE、LDP-SHIFT、LDP-TAIL、LDP-EXT、LDP-UNKNOWN、LDP-DOMAIN）仍为 inferred/open，缺少独立 owner/ISA/producer 合同。
- 延迟/缺口场景仍未证明：S-RST-BOUNDARY、S-MERGE-VALID-GAP、S-TAIL-BUBBLE、S-TAIL-RANGE、S-EXT-ENCODING-GAP、S-UNKNOWN-LEGAL、S-DOMAIN-CONTRACT-GAP；域外场景 S-PIPE-NO-HS、S-DOMAIN-UPSTREAM、S-DOMAIN-NO-FAULT 不属本 DUT 职责。
- 静态审核候选（S-RESET-1、S-TAIL-0、S-TAIL-PAIR-1、S-MERGE-MMIO-1、S-EXT-ALIAS-1、S-TAIL-RANGE-1）均保持 unconfirmed，未构成已确认 RTL 缺陷。

### 覆盖状态

- 功能覆盖：要求、已采集、已在当前签名全量复核，目标已达成（具体数值与选择器见生成摘要块和 [delivery-summary.json](delivery-summary.json)）。
- 原生覆盖：要求、已采集、审阅状态 complete；原始未命中点按当前构建与 harness 的不可达或结构性依据逐项登记为 justified，具体指标、阈值与 justification 见 [delivery-summary.json](delivery-summary.json) 与 [LoadUnitDataPath stage evidence](reviews/LoadUnitDataPath-stage-evidence.md)。排除仅绑定当前构建 `e66ba771637f855774771708f21e627309a783c6d3b8d43ad8f653e07db879b0`，RTL、wrapper 或构建改变后需重新审阅受影响零点。

### 验证设施状态

- selftest 全部通过（环境 fixture、scoreboard/checker 负对照、覆盖模型与事务 API），未发现设施失败；失败节点为零，无需归因或逐例缺陷报告。
- 原生 DUT 构建、源码映射、请求种子与运行回执记录在当前全量 `results/20261226T055706Z-117417d1/receipt.json` 与 `results/20261226T055706Z-117417d1/manifest.json` 中。

### 下一步

- 向设计或架构负责人取得独立 ISA 合同、fuOpType 编码表及上游 LoadUnitS0/S1/S2 producer/接口合同后重启确认，以关闭 inferred/open 要求、静态候选和延迟场景。
- 在获得确认要求或 RTL/构建变更后，按既有配方重建并运行新的完整全量，再按变更影响更新覆盖审阅与交付摘要。
- 当前结果不构成硬件通过或 RTL 根因确认；交付状态保持 INCOMPLETE，直到独立依据与关闭条件满足。



<!-- toffee-ut-summary:start -->

## ToffeeUT result

**Delivery status: INCOMPLETE**

- Run: [results/20261226T055706Z-117417d1](../results/20261226T055706Z-117417d1)
- Full selection: true; requested seed: 178762
- Full machine evidence: [delivery-summary.json](delivery-summary.json)

Counts are exact pytest nodeids. Non-selftest means functional-candidate selection, not proof of implementation or checking. Exit code 0 and coverage hits are not hardware PASS.

| Case population | Total | Raw outcomes |
|---|---:|---|
| all | 59 | PASS: 59 |
| functional | 32 | PASS: 32 |
| selftest | 27 | PASS: 27 |

### Scope and evidence gaps

- Unconfirmed requirements: LDP-CLK-RST, LDP-PIPE, LDP-MERGE, LDP-SHIFT, LDP-TAIL, LDP-EXT, LDP-UNKNOWN, LDP-DOMAIN
- Scope exclusions: S-RST-BOUNDARY, S-PIPE-NO-HS, S-MERGE-VALID-GAP, S-TAIL-BUBBLE, S-TAIL-RANGE, S-EXT-ENCODING-GAP, S-UNKNOWN-LEGAL, S-DOMAIN-UPSTREAM, S-DOMAIN-NO-FAULT, S-DOMAIN-CONTRACT-GAP, static:S-RESET-1, static:S-TAIL-0, static:S-TAIL-PAIR-1, static:S-MERGE-MMIO-1, static:S-EXT-ALIAS-1, static:S-TAIL-RANGE-1
- Static candidates: id: S-RESET-1; source: LoadUnitDataPath/LoadUnitDataPath.sv; status: unconfirmed, id: S-TAIL-0; source: LoadUnitDataPath/LoadUnitDataPath.sv; status: unconfirmed, id: S-TAIL-PAIR-1; source: LoadUnitDataPath/LoadUnitDataPath.sv; status: unconfirmed, id: S-MERGE-MMIO-1; source: LoadUnitDataPath/LoadUnitDataPath.sv; status: unconfirmed, id: S-EXT-ALIAS-1; source: LoadUnitDataPath/LoadUnitDataPath.sv; status: unconfirmed, id: S-TAIL-RANGE-1; source: LoadUnitDataPath/NewLoadUnit.scala; status: unconfirmed

Functional coverage target met: true. Native coverage required: true; review state: complete.

| Native metric | Collection | Hit / found | Zero points | Raw | Effective | Justified | Optional gaps | Target |
|---|---|---:|---:|---:|---:|---:|---:|---|
| line | collected | 263 / 268 | 5 | 98.13% | 100.00% | 5 | 0 | 99% (met) |
| branch | collected | 11 / 12 | 1 | 91.67% | 100.00% | 1 | 0 | 99% (met) |
| toggle | collected | 3154 / 3204 | 50 | 98.44% | 100.00% | 50 | 0 | 90% (met) |

Coverage artifacts: [/home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/results/20261226T055706Z-117417d1/functional-coverage.json](../results/20261226T055706Z-117417d1/functional-coverage.json); [/home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/results/20261226T055706Z-117417d1/coverage.html](../results/20261226T055706Z-117417d1/coverage.html); [/home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/results/20261226T055706Z-117417d1/native/e66ba771637f855774771708f21e627309a783c6d3b8d43ad8f653e07db879b0/coverage.dat](../results/20261226T055706Z-117417d1/native/e66ba771637f855774771708f21e627309a783c6d3b8d43ad8f653e07db879b0/coverage.dat)

### Scenario-to-case traceability

Each row is a planned contract. Matches are non-selftest cases with a tagged, passed/failed call phase, not proof of native execution or field checking. Raw outcomes are not requirement verdicts; rows can share nodeids.

Maintained contracts: [design](spec/design/LoadUnitDataPath.md); [verification](spec/verification/LoadUnitDataPath.md); [manual reviews](reviews).

| Scenario | Requirement / basis | Source | Scope / reason | Call-phase cases | Raw outcomes |
|---|---|---|---|---|---|
| S-DOMAIN-CONTRACT-GAP | LDP-DOMAIN / inferred | [LoadUnitDataPath/LoadUnitDataPath.sv&#35;L46-L205](../../LoadUnitDataPath/LoadUnitDataPath.sv#L46-L205) | deferred / 启动时无独立接口/微架构文档，上游同拍对齐、mask 置零与 kill 语义仅 inferred；需用户提供独立资料后重启确认。 | No matching call-phase candidates recorded | — |
| S-DOMAIN-LEGAL | LDP-DOMAIN / inferred | [LoadUnitDataPath/LoadUnitDataPath.sv&#35;L46-L205](../../LoadUnitDataPath/LoadUnitDataPath.sv#L46-L205) | active | [C1](#case-1), [C35](#case-35) | PASS: 2 |
| S-DOMAIN-NO-FAULT | LDP-DOMAIN / inferred | [LoadUnitDataPath/LoadUnitDataPath.sv&#35;L46-L205](../../LoadUnitDataPath/LoadUnitDataPath.sv#L46-L205) | out-of-domain / DUT 无错误/异常输出端口与 kill 输入；异常/权限与取消由上游或外部代理承接。 | No matching call-phase candidates recorded | — |
| S-DOMAIN-UPSTREAM | LDP-DOMAIN / inferred | [LoadUnitDataPath/LoadUnitDataPath.sv&#35;L46-L205](../../LoadUnitDataPath/LoadUnitDataPath.sv#L46-L205) | out-of-domain / 上述行为不出现在 DUT 端口或责任内，由 NewLoadUnit 其余流水、上游 producer 与整核集成承接。 | No matching call-phase candidates recorded | — |
| S-EXT-ENCODING-GAP | LDP-EXT / inferred | [LoadUnitDataPath/LoadUnitDataPath.sv&#35;L570-L580](../../LoadUnitDataPath/LoadUnitDataPath.sv#L570-L580) | deferred / 编码全集与高位别名合法性未由独立译码/ISA 合同确认；需设计负责人提供编码表。 | No matching call-phase candidates recorded | — |
| S-EXT-FPWEN-PAIR | LDP-EXT / inferred | [LoadUnitDataPath/LoadUnitDataPath.sv&#35;L570-L580](../../LoadUnitDataPath/LoadUnitDataPath.sv#L570-L580) | active | [C2](#case-2), [C37](#case-37) | PASS: 2 |
| S-EXT-NANBOX | LDP-EXT / inferred | [LoadUnitDataPath/LoadUnitDataPath.sv&#35;L570-L580](../../LoadUnitDataPath/LoadUnitDataPath.sv#L570-L580) | active | [C36](#case-36), [C47](#case-47) | PASS: 2 |
| S-EXT-PASS64 | LDP-EXT / inferred | [LoadUnitDataPath/LoadUnitDataPath.sv&#35;L570-L580](../../LoadUnitDataPath/LoadUnitDataPath.sv#L570-L580) | active | [C36](#case-36), [C48](#case-48) | PASS: 2 |
| S-EXT-SIGN | LDP-EXT / inferred | [LoadUnitDataPath/LoadUnitDataPath.sv&#35;L570-L580](../../LoadUnitDataPath/LoadUnitDataPath.sv#L570-L580) | active | [C36](#case-36), [C49](#case-49) | PASS: 2 |
| S-EXT-ZERO | LDP-EXT / inferred | [LoadUnitDataPath/LoadUnitDataPath.sv&#35;L570-L580](../../LoadUnitDataPath/LoadUnitDataPath.sv#L570-L580) | active | [C36](#case-36), [C50](#case-50) | PASS: 2 |
| S-MERGE-NC-MMIO | LDP-MERGE / inferred | [LoadUnitDataPath/LoadUnitDataPath.sv&#35;L326-L568](../../LoadUnitDataPath/LoadUnitDataPath.sv#L326-L568) | active | [C38](#case-38), [C51](#case-51) | PASS: 2 |
| S-MERGE-NO-RESP | LDP-MERGE / inferred | [LoadUnitDataPath/LoadUnitDataPath.sv&#35;L326-L568](../../LoadUnitDataPath/LoadUnitDataPath.sv#L326-L568) | active | [C39](#case-39), [C52](#case-52) | PASS: 2 |
| S-MERGE-PRIO | LDP-MERGE / inferred | [LoadUnitDataPath/LoadUnitDataPath.sv&#35;L326-L568](../../LoadUnitDataPath/LoadUnitDataPath.sv#L326-L568) | active | [C4](#case-4), [C3](#case-3), [C40](#case-40) | PASS: 3 |
| S-MERGE-RAW-SEL | LDP-MERGE / inferred | [LoadUnitDataPath/LoadUnitDataPath.sv&#35;L326-L568](../../LoadUnitDataPath/LoadUnitDataPath.sv#L326-L568) | active | [C41](#case-41), [C53](#case-53) | PASS: 2 |
| S-MERGE-TLD | LDP-MERGE / inferred | [LoadUnitDataPath/LoadUnitDataPath.sv&#35;L326-L568](../../LoadUnitDataPath/LoadUnitDataPath.sv#L326-L568) | active | [C42](#case-42), [C54](#case-54) | PASS: 2 |
| S-MERGE-VALID-GAP | LDP-MERGE / inferred | [LoadUnitDataPath/LoadUnitDataPath.sv&#35;L326-L568](../../LoadUnitDataPath/LoadUnitDataPath.sv#L326-L568) | deferred / forward/rawData valid 未导出，无响应 mask=0 与 S2 同拍对齐前提未由独立合同确认；需上游 producer 合同确认。 | No matching call-phase candidates recorded | — |
| S-PIPE-B2B | LDP-PIPE / inferred | [LoadUnitDataPath/LoadUnitDataPath.sv&#35;L314-L375](../../LoadUnitDataPath/LoadUnitDataPath.sv#L314-L375) | active | [C5](#case-5), [C43](#case-43) | PASS: 2 |
| S-PIPE-BUBBLE | LDP-PIPE / inferred | [LoadUnitDataPath/LoadUnitDataPath.sv&#35;L314-L375](../../LoadUnitDataPath/LoadUnitDataPath.sv#L314-L375) | active | [C6](#case-6), [C44](#case-44) | PASS: 2 |
| S-PIPE-NO-HS | LDP-PIPE / inferred | [LoadUnitDataPath/LoadUnitDataPath.sv&#35;L314-L375](../../LoadUnitDataPath/LoadUnitDataPath.sv#L314-L375) | out-of-domain / DUT 无 ready/valid 握手与背压端口，背压/取消由上游 LoadUnitS1/S0 承接。 | No matching call-phase candidates recorded | — |
| S-RST-BOUNDARY | LDP-CLK-RST / open | [LoadUnitDataPath/LoadUnitDataPath.sv&#35;L314-L325](../../LoadUnitDataPath/LoadUnitDataPath.sv#L314-L325) | deferred / 缺少独立时钟/复位/取消合同，复位释放沿与在途取消边界 open；需设计负责人提供合同后补场景。 | No matching call-phase candidates recorded | — |
| S-RST-EMPTY | LDP-CLK-RST / open | [LoadUnitDataPath/LoadUnitDataPath.sv&#35;L314-L325](../../LoadUnitDataPath/LoadUnitDataPath.sv#L314-L325) | active | [C7](#case-7) | PASS: 1 |
| S-RST-INFLIGHT | LDP-CLK-RST / open | [LoadUnitDataPath/LoadUnitDataPath.sv&#35;L314-L325](../../LoadUnitDataPath/LoadUnitDataPath.sv#L314-L325) | active | [C8](#case-8) | PASS: 1 |
| S-SHIFT-OFFSETS | LDP-SHIFT / inferred | [LoadUnitDataPath/LoadUnitDataPath.sv&#35;L260-L294](../../LoadUnitDataPath/LoadUnitDataPath.sv#L260-L294) | active | [C9](#case-9) | PASS: 1 |
| S-SHIFT-PATTERNS | LDP-SHIFT / inferred | [LoadUnitDataPath/LoadUnitDataPath.sv&#35;L260-L294](../../LoadUnitDataPath/LoadUnitDataPath.sv#L260-L294) | active | [C45](#case-45), [C55](#case-55) | PASS: 2 |
| S-TAIL-BUBBLE | LDP-TAIL / open | [LoadUnitDataPath/LoadUnitDataPath.sv&#35;L296-L313](../../LoadUnitDataPath/LoadUnitDataPath.sv#L296-L313) | deferred / 上游 unaligned 注入时序与 head/tail 成对关系未确认；孤立 head 或 head 后空拍的合法性需 LoadUnitS0/S1 合同。 | No matching call-phase candidates recorded | — |
| S-TAIL-PAIR | LDP-TAIL / open | [LoadUnitDataPath/LoadUnitDataPath.sv&#35;L296-L313](../../LoadUnitDataPath/LoadUnitDataPath.sv#L296-L313) | active | [C10](#case-10), [C46](#case-46) | PASS: 2 |
| S-TAIL-RANGE | LDP-TAIL / open | [LoadUnitDataPath/LoadUnitDataPath.sv&#35;L296-L313](../../LoadUnitDataPath/LoadUnitDataPath.sv#L296-L313) | deferred / head offset 合法范围与 0/8 边界未确认，需上游 LoadUnitS0/S1 合同；不得把 0 或 8 的结果当作已确认 ISA 语义。 | No matching call-phase candidates recorded | — |
| S-UNKNOWN-LEGAL | LDP-UNKNOWN / open | [LoadUnitDataPath/LoadUnitDataPath.sv&#35;L570-L580](../../LoadUnitDataPath/LoadUnitDataPath.sv#L570-L580) | deferred / 未编码 fuOpType 合法性属设计/译码合同 open；需 owner 确认是否合法及要求输出 0。 | No matching call-phase candidates recorded | — |
| S-UNKNOWN-OBS | LDP-UNKNOWN / open | [LoadUnitDataPath/LoadUnitDataPath.sv&#35;L570-L580](../../LoadUnitDataPath/LoadUnitDataPath.sv#L570-L580) | active | [C11](#case-11) | PASS: 1 |

### Bug / issue records

Failed case count: 0. Current-run issue record count: 0. Independent root-cause count: not established. Each current failure needs its own CASE report.

### Detailed cases

Look up the exact nodeid in [cases.json](../results/20261226T055706Z-117417d1/cases.json) for full phase fields, capture text and truncation counts. Scenario tags refer to the planned contracts above. Implementation status, accepted stimulus, actual comparisons and per-UID completion are not established by this run receipt. Captured messages are not parsed into comparisons, completion or effective seed evidence. Waveform links do not prove analysis or continued file availability.

<a id="case-1"></a>

<details><summary>C1 · PASS · tests/test&#95;basic&#95;api&#95;functional.py::test&#95;api&#95;domain&#95;legal&#95;mixed&#95;and&#95;raw&#95;only&#95;transactions</summary>

- selftest: false; roles: api; scenario tags: S-DOMAIN-LEGAL
- declared_native_seed: 178762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py; matching build IDs: e66ba771637f855774771708f21e627309a783c6d3b8d43ad8f653e07db879b0
- Waveform: [results/20261226T055706Z-117417d1/waveforms/main/dut-9.fst](../results/20261226T055706Z-117417d1/waveforms/main/dut-9.fst); DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0211835780646652 | not recorded |
| call | passed | 0.02570714009925723 | not recorded |
| teardown | passed | 0.032805151073262095 | not recorded |

</details>

<a id="case-2"></a>

<details><summary>C2 · PASS · tests/test&#95;basic&#95;api&#95;functional.py::test&#95;api&#95;ext&#95;fpwen&#95;pairs&#95;compare&#95;nanbox&#95;and&#95;sign&#95;rules</summary>

- selftest: false; roles: api; scenario tags: S-EXT-FPWEN-PAIR
- declared_native_seed: 178762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py; matching build IDs: e66ba771637f855774771708f21e627309a783c6d3b8d43ad8f653e07db879b0
- Waveform: [results/20261226T055706Z-117417d1/waveforms/main/dut-5.fst](../results/20261226T055706Z-117417d1/waveforms/main/dut-5.fst); DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.020533150993287563 | not recorded |
| call | passed | 0.04554325598292053 | not recorded |
| teardown | passed | 0.036864294204860926 | not recorded |

</details>

<a id="case-3"></a>

<details><summary>C3 · PASS · tests/test&#95;basic&#95;api&#95;functional.py::test&#95;api&#95;merge&#95;priority&#95;adjacent&#95;overlaps&#95;and&#95;byte&#95;boundaries</summary>

- selftest: false; roles: api; scenario tags: S-MERGE-PRIO
- declared_native_seed: 178762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py; matching build IDs: e66ba771637f855774771708f21e627309a783c6d3b8d43ad8f653e07db879b0
- Waveform: [results/20261226T055706Z-117417d1/waveforms/main/dut-4.fst](../results/20261226T055706Z-117417d1/waveforms/main/dut-4.fst); DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.019850213080644608 | not recorded |
| call | passed | 0.03808735613711178 | not recorded |
| teardown | passed | 0.03296634298749268 | not recorded |

</details>

<a id="case-4"></a>

<details><summary>C4 · PASS · tests/test&#95;basic&#95;api&#95;functional.py::test&#95;api&#95;merge&#95;priority&#95;overlaps&#95;and&#95;all&#95;16&#95;bytes</summary>

- selftest: false; roles: api; scenario tags: S-MERGE-PRIO
- declared_native_seed: 178762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py; matching build IDs: e66ba771637f855774771708f21e627309a783c6d3b8d43ad8f653e07db879b0
- Waveform: [results/20261226T055706Z-117417d1/waveforms/main/dut-3.fst](../results/20261226T055706Z-117417d1/waveforms/main/dut-3.fst); DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024133758153766394 | not recorded |
| call | passed | 0.03170842188410461 | not recorded |
| teardown | passed | 0.034691648092120886 | not recorded |

</details>

<a id="case-5"></a>

<details><summary>C5 · PASS · tests/test&#95;basic&#95;api&#95;functional.py::test&#95;api&#95;pipe&#95;b2b&#95;accepts&#95;and&#95;checks&#95;first&#95;response&#95;phase</summary>

- selftest: false; roles: api; scenario tags: S-PIPE-B2B
- declared_native_seed: 178762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py; matching build IDs: e66ba771637f855774771708f21e627309a783c6d3b8d43ad8f653e07db879b0
- Waveform: [results/20261226T055706Z-117417d1/waveforms/main/dut-0.fst](../results/20261226T055706Z-117417d1/waveforms/main/dut-0.fst); DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02708748891018331 | not recorded |
| call | passed | 0.028950846986845136 | not recorded |
| teardown | passed | 0.031544259982183576 | not recorded |

</details>

<a id="case-6"></a>

<details><summary>C6 · PASS · tests/test&#95;basic&#95;api&#95;functional.py::test&#95;api&#95;pipe&#95;bubble&#95;keeps&#95;transaction&#95;identity&#95;and&#95;settles</summary>

- selftest: false; roles: api; scenario tags: S-PIPE-BUBBLE
- declared_native_seed: 178762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py; matching build IDs: e66ba771637f855774771708f21e627309a783c6d3b8d43ad8f653e07db879b0
- Waveform: [results/20261226T055706Z-117417d1/waveforms/main/dut-1.fst](../results/20261226T055706Z-117417d1/waveforms/main/dut-1.fst); DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.018929175101220608 | not recorded |
| call | passed | 0.036826672963798046 | not recorded |
| teardown | passed | 0.03226379188708961 | not recorded |

</details>

<a id="case-7"></a>

<details><summary>C7 · PASS · tests/test&#95;basic&#95;api&#95;functional.py::test&#95;api&#95;reset&#95;empty&#95;has&#95;no&#95;spurious&#95;valid&#95;and&#95;new&#95;txn&#95;compares</summary>

- selftest: false; roles: api; scenario tags: S-RST-EMPTY
- declared_native_seed: 178762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py; matching build IDs: e66ba771637f855774771708f21e627309a783c6d3b8d43ad8f653e07db879b0
- Waveform: [results/20261226T055706Z-117417d1/waveforms/main/dut-8.fst](../results/20261226T055706Z-117417d1/waveforms/main/dut-8.fst); DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.020798588870093226 | not recorded |
| call | passed | 0.032345817191526294 | not recorded |
| teardown | passed | 0.038922519190236926 | not recorded |

</details>

<a id="case-8"></a>

<details><summary>C8 · PASS · tests/test&#95;basic&#95;api&#95;functional.py::test&#95;api&#95;reset&#95;inflight&#95;cancels&#95;and&#95;recovers</summary>

- selftest: false; roles: api; scenario tags: S-RST-INFLIGHT
- declared_native_seed: 178762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py; matching build IDs: e66ba771637f855774771708f21e627309a783c6d3b8d43ad8f653e07db879b0
- Waveform: [results/20261226T055706Z-117417d1/waveforms/main/dut-7.fst](../results/20261226T055706Z-117417d1/waveforms/main/dut-7.fst); DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02436763304285705 | not recorded |
| call | passed | 0.05184503993950784 | not recorded |
| teardown | passed | 0.03869464504532516 | not recorded |

</details>

<a id="case-9"></a>

<details><summary>C9 · PASS · tests/test&#95;basic&#95;api&#95;functional.py::test&#95;api&#95;shift&#95;offsets&#95;all&#95;16&#95;compare&#95;128&#95;bits</summary>

- selftest: false; roles: api; scenario tags: S-SHIFT-OFFSETS
- declared_native_seed: 178762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py; matching build IDs: e66ba771637f855774771708f21e627309a783c6d3b8d43ad8f653e07db879b0
- Waveform: [results/20261226T055706Z-117417d1/waveforms/main/dut-2.fst](../results/20261226T055706Z-117417d1/waveforms/main/dut-2.fst); DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.018960801186040044 | not recorded |
| call | passed | 0.07686136104166508 | not recorded |
| teardown | passed | 0.04146476183086634 | not recorded |

</details>

<a id="case-10"></a>

<details><summary>C10 · PASS · tests/test&#95;basic&#95;api&#95;functional.py::test&#95;api&#95;tail&#95;pair&#95;merges&#95;head&#95;and&#95;tail&#95;beats</summary>

- selftest: false; roles: api; scenario tags: S-TAIL-PAIR
- declared_native_seed: 178762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py; matching build IDs: e66ba771637f855774771708f21e627309a783c6d3b8d43ad8f653e07db879b0
- Waveform: [results/20261226T055706Z-117417d1/waveforms/main/dut-6.fst](../results/20261226T055706Z-117417d1/waveforms/main/dut-6.fst); DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024730080040171742 | not recorded |
| call | passed | 0.14384810300543904 | not recorded |
| teardown | passed | 0.03968146094121039 | not recorded |

</details>

<a id="case-11"></a>

<details><summary>C11 · PASS · tests/test&#95;basic&#95;api&#95;functional.py::test&#95;api&#95;unknown&#95;fu&#95;op&#95;type&#95;observation&#95;matches&#95;candidate&#95;model</summary>

- selftest: false; roles: api; scenario tags: S-UNKNOWN-OBS
- declared_native_seed: 178762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py; matching build IDs: e66ba771637f855774771708f21e627309a783c6d3b8d43ad8f653e07db879b0
- Waveform: [results/20261226T055706Z-117417d1/waveforms/main/dut-10.fst](../results/20261226T055706Z-117417d1/waveforms/main/dut-10.fst); DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023666518973186612 | not recorded |
| call | passed | 0.03257750696502626 | not recorded |
| teardown | passed | 0.03259882004931569 | not recorded |

</details>

<a id="case-12"></a>

<details><summary>C12 · PASS · tests/test&#95;bundle&#95;contract.py::test&#95;bundle&#95;binding&#95;covers&#95;all&#95;real&#95;exported&#95;ports</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 178762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py; matching build IDs: e66ba771637f855774771708f21e627309a783c6d3b8d43ad8f653e07db879b0

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01391307101584971 | not recorded |
| call | passed | 0.0035485720727592707 | not recorded |
| teardown | passed | 0.02169835614040494 | not recorded |

</details>

<a id="case-13"></a>

<details><summary>C13 · PASS · tests/test&#95;bundle&#95;contract.py::test&#95;bundle&#95;drive&#95;is&#95;strict&#95;and&#95;direction&#95;checked</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 178762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py; matching build IDs: e66ba771637f855774771708f21e627309a783c6d3b8d43ad8f653e07db879b0

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.014080574968829751 | not recorded |
| call | passed | 0.003017009934410453 | not recorded |
| teardown | passed | 0.021378390956670046 | not recorded |

</details>

<a id="case-14"></a>

<details><summary>C14 · PASS · tests/test&#95;bundle&#95;contract.py::test&#95;port&#95;ownership&#95;rejects&#95;duplicate&#95;and&#95;wrong&#95;role&#95;claims</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 178762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py; matching build IDs: e66ba771637f855774771708f21e627309a783c6d3b8d43ad8f653e07db879b0

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01366023113951087 | not recorded |
| call | passed | 0.0028807390481233597 | not recorded |
| teardown | passed | 0.021199705079197884 | not recorded |

</details>

<a id="case-15"></a>

<details><summary>C15 · PASS · tests/test&#95;bundle&#95;contract.py::test&#95;port&#95;set&#95;validation&#95;rejects&#95;missing&#95;extra&#95;width&#95;and&#95;direction</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 178762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py; matching build IDs: e66ba771637f855774771708f21e627309a783c6d3b8d43ad8f653e07db879b0

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.014083256945014 | not recorded |
| call | passed | 0.002784586977213621 | not recorded |
| teardown | passed | 0.021507155848667026 | not recorded |

</details>

<a id="case-16"></a>

<details><summary>C16 · PASS · tests/test&#95;coverage&#95;model.py::test&#95;auxiliary&#95;capture&#95;false&#95;group&#95;local&#95;sampling&#95;and&#95;report</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0001430218107998371 | not recorded |
| call | passed | 0.0005873478949069977 | not recorded |
| teardown | passed | 0.00011036009527742863 | not recorded |

</details>

<a id="case-17"></a>

<details><summary>C17 · PASS · tests/test&#95;coverage&#95;model.py::test&#95;coverage&#95;contract&#95;matches&#95;design&#95;and&#95;verification&#95;specs</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00031857495196163654 | not recorded |
| call | passed | 0.04282361688092351 | not recorded |
| teardown | passed | 0.00017138104885816574 | not recorded |

</details>

<a id="case-18"></a>

<details><summary>C18 · PASS · tests/test&#95;coverage&#95;model.py::test&#95;coverage&#95;goals&#95;weights&#95;cross&#95;scope&#95;and&#95;traceability&#95;fields</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00011466513387858868 | not recorded |
| call | passed | 0.0006635060999542475 | not recorded |
| teardown | passed | 0.00013061915524303913 | not recorded |

</details>

<a id="case-19"></a>

<details><summary>C19 · PASS · tests/test&#95;coverage&#95;model.py::test&#95;design&#95;checkpoints&#95;map&#95;to&#95;coverage&#95;groups&#95;and&#95;sampling&#95;entries</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00011330493725836277 | not recorded |
| call | passed | 0.016392538091167808 | not recorded |
| teardown | passed | 0.00012445100583136082 | not recorded |

</details>

<a id="case-20"></a>

<details><summary>C20 · PASS · tests/test&#95;coverage&#95;model.py::test&#95;formal&#95;groups&#95;capture&#95;registration&#95;and&#95;auxiliary&#95;isolation</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00011046091094613075 | not recorded |
| call | passed | 0.009575814008712769 | not recorded |
| teardown | passed | 0.00012115389108657837 | not recorded |

</details>

<a id="case-21"></a>

<details><summary>C21 · PASS · tests/test&#95;coverage&#95;model.py::test&#95;formal&#95;groups&#95;instantiate&#95;with&#95;capture&#95;false&#95;and&#95;sampling&#95;helpers</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00011224090121686459 | not recorded |
| call | passed | 0.010211719898506999 | not recorded |
| teardown | passed | 0.00010844296775758266 | not recorded |

</details>

<a id="case-22"></a>

<details><summary>C22 · PASS · tests/test&#95;env&#95;fixture.py::test&#95;env&#95;back&#95;to&#95;back&#95;pipeline&#95;and&#95;tail&#95;pair</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 178762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py; matching build IDs: e66ba771637f855774771708f21e627309a783c6d3b8d43ad8f653e07db879b0

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023813064908608794 | not recorded |
| call | passed | 0.03391929087229073 | not recorded |
| teardown | passed | 0.023973203962668777 | not recorded |

</details>

<a id="case-23"></a>

<details><summary>C23 · PASS · tests/test&#95;env&#95;fixture.py::test&#95;env&#95;bubbles&#95;and&#95;merge&#95;shift&#95;extension</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 178762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py; matching build IDs: e66ba771637f855774771708f21e627309a783c6d3b8d43ad8f653e07db879b0

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0197367409709841 | not recorded |
| call | passed | 0.03155973902903497 | not recorded |
| teardown | passed | 0.02483459608629346 | not recorded |

</details>

<a id="case-24"></a>

<details><summary>C24 · PASS · tests/test&#95;env&#95;fixture.py::test&#95;env&#95;formal&#95;coverage&#95;sampled&#95;on&#95;checked&#95;transaction&#95;path</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 178762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py; matching build IDs: e66ba771637f855774771708f21e627309a783c6d3b8d43ad8f653e07db879b0

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.019455046160146594 | not recorded |
| call | passed | 0.023709743982180953 | not recorded |
| teardown | passed | 0.023937928024679422 | not recorded |

</details>

<a id="case-25"></a>

<details><summary>C25 · PASS · tests/test&#95;env&#95;fixture.py::test&#95;env&#95;reset&#95;inflight&#95;cancels&#95;pending&#95;transaction</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 178762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py; matching build IDs: e66ba771637f855774771708f21e627309a783c6d3b8d43ad8f653e07db879b0

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02038978412747383 | not recorded |
| call | passed | 0.03165263799019158 | not recorded |
| teardown | passed | 0.02397574787028134 | not recorded |

</details>

<a id="case-26"></a>

<details><summary>C26 · PASS · tests/test&#95;env&#95;fixture.py::test&#95;env&#95;single&#95;transaction&#95;compares&#95;real&#95;output</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 178762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py; matching build IDs: e66ba771637f855774771708f21e627309a783c6d3b8d43ad8f653e07db879b0

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.019642615923658013 | not recorded |
| call | passed | 0.023232812993228436 | not recorded |
| teardown | passed | 0.3750038759317249 | not recorded |

</details>

<a id="case-27"></a>

<details><summary>C27 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;accepted&#95;but&#95;incomplete&#95;fails&#95;then&#95;settles</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 178762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py; matching build IDs: e66ba771637f855774771708f21e627309a783c6d3b8d43ad8f653e07db879b0

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01983457710593939 | not recorded |
| call | passed | 0.02357619092799723 | not recorded |
| teardown | passed | 0.023960753111168742 | not recorded |

</details>

<a id="case-28"></a>

<details><summary>C28 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;dropped&#95;response&#95;detected&#95;by&#95;compare</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 178762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py; matching build IDs: e66ba771637f855774771708f21e627309a783c6d3b8d43ad8f653e07db879b0

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.019496734021231532 | not recorded |
| call | passed | 0.019690472865477204 | not recorded |
| teardown | passed | 0.023149268003180623 | not recorded |

</details>

<a id="case-29"></a>

<details><summary>C29 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;duplicate&#95;response&#95;snapshot&#95;rejected&#95;once</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 178762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py; matching build IDs: e66ba771637f855774771708f21e627309a783c6d3b8d43ad8f653e07db879b0

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.019264731090515852 | not recorded |
| call | passed | 0.01749289082363248 | not recorded |
| teardown | passed | 0.02386874402873218 | not recorded |

</details>

<a id="case-30"></a>

<details><summary>C30 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;wrong&#95;expected&#95;field&#95;detected&#95;at&#95;scoreboard</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 178762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py; matching build IDs: e66ba771637f855774771708f21e627309a783c6d3b8d43ad8f653e07db879b0

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01936764898709953 | not recorded |
| call | passed | 0.01745898905210197 | not recorded |
| teardown | passed | 0.024710750207304955 | not recorded |

</details>

<a id="case-31"></a>

<details><summary>C31 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;wrong&#95;identity&#95;detected&#95;at&#95;compare</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 178762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py; matching build IDs: e66ba771637f855774771708f21e627309a783c6d3b8d43ad8f653e07db879b0

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02274238714016974 | not recorded |
| call | passed | 0.0170676710549742 | not recorded |
| teardown | passed | 0.02349141612648964 | not recorded |

</details>

<a id="case-32"></a>

<details><summary>C32 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;wrong&#95;observed&#95;field&#95;detected&#95;at&#95;scoreboard</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 178762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py; matching build IDs: e66ba771637f855774771708f21e627309a783c6d3b8d43ad8f653e07db879b0

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.020182800944894552 | not recorded |
| call | passed | 0.017713794950395823 | not recorded |
| teardown | passed | 0.0242017840500921 | not recorded |

</details>

<a id="case-33"></a>

<details><summary>C33 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;zero&#95;acceptance&#95;rejected&#95;at&#95;finish</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 178762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py; matching build IDs: e66ba771637f855774771708f21e627309a783c6d3b8d43ad8f653e07db879b0

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.019004913978278637 | not recorded |
| call | passed | 0.011593132046982646 | not recorded |
| teardown | passed | 0.02356060710735619 | not recorded |

</details>

<a id="case-34"></a>

<details><summary>C34 · PASS · tests/test&#95;native&#95;dut&#95;fixture.py::test&#95;native&#95;dut&#95;fixture&#95;registers&#95;real&#95;dut</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 178762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py; matching build IDs: e66ba771637f855774771708f21e627309a783c6d3b8d43ad8f653e07db879b0

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.014166665961965919 | not recorded |
| call | passed | 0.0002709978725761175 | not recorded |
| teardown | passed | 0.021459577139467 | not recorded |

</details>

<a id="case-35"></a>

<details><summary>C35 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;domain&#95;legal&#95;mixed&#95;and&#95;raw&#95;only</summary>

- selftest: false; roles: random; scenario tags: S-DOMAIN-LEGAL
- declared_native_seed: 178762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py; matching build IDs: e66ba771637f855774771708f21e627309a783c6d3b8d43ad8f653e07db879b0
- Waveform: [results/20261226T055706Z-117417d1/waveforms/main/dut-22.fst](../results/20261226T055706Z-117417d1/waveforms/main/dut-22.fst); DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02410488808527589 | not recorded |
| call | passed | 0.06829351303167641 | not recorded |
| teardown | passed | 0.0336141309235245 | not recorded |

</details>

<a id="case-36"></a>

<details><summary>C36 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;ext&#95;encoded&#95;classes</summary>

- selftest: false; roles: random; scenario tags: S-EXT-NANBOX, S-EXT-PASS64, S-EXT-SIGN, S-EXT-ZERO
- declared_native_seed: 178762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py; matching build IDs: e66ba771637f855774771708f21e627309a783c6d3b8d43ad8f653e07db879b0
- Waveform: [results/20261226T055706Z-117417d1/waveforms/main/dut-20.fst](../results/20261226T055706Z-117417d1/waveforms/main/dut-20.fst); DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02002630615606904 | not recorded |
| call | passed | 0.11701769195497036 | not recorded |
| teardown | passed | 0.03429735894314945 | not recorded |

</details>

<a id="case-37"></a>

<details><summary>C37 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;ext&#95;fpwen&#95;pairs</summary>

- selftest: false; roles: random; scenario tags: S-EXT-FPWEN-PAIR
- declared_native_seed: 178762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py; matching build IDs: e66ba771637f855774771708f21e627309a783c6d3b8d43ad8f653e07db879b0
- Waveform: [results/20261226T055706Z-117417d1/waveforms/main/dut-21.fst](../results/20261226T055706Z-117417d1/waveforms/main/dut-21.fst); DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.020707710878923535 | not recorded |
| call | passed | 0.11615059804171324 | not recorded |
| teardown | passed | 0.034973197150975466 | not recorded |

</details>

<a id="case-38"></a>

<details><summary>C38 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;merge&#95;nc&#95;mmio&#95;pairs</summary>

- selftest: false; roles: random; scenario tags: S-MERGE-NC-MMIO
- declared_native_seed: 178762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py; matching build IDs: e66ba771637f855774771708f21e627309a783c6d3b8d43ad8f653e07db879b0
- Waveform: [results/20261226T055706Z-117417d1/waveforms/main/dut-14.fst](../results/20261226T055706Z-117417d1/waveforms/main/dut-14.fst); DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.056968254037201405 | not recorded |
| call | passed | 0.0750416039954871 | not recorded |
| teardown | passed | 0.39734640694223344 | not recorded |

</details>

<a id="case-39"></a>

<details><summary>C39 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;merge&#95;no&#95;response&#95;raw&#95;only</summary>

- selftest: false; roles: random; scenario tags: S-MERGE-NO-RESP
- declared_native_seed: 178762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py; matching build IDs: e66ba771637f855774771708f21e627309a783c6d3b8d43ad8f653e07db879b0
- Waveform: [results/20261226T055706Z-117417d1/waveforms/main/dut-17.fst](../results/20261226T055706Z-117417d1/waveforms/main/dut-17.fst); DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024778713937848806 | not recorded |
| call | passed | 0.061388200148940086 | not recorded |
| teardown | passed | 0.03425207803957164 | not recorded |

</details>

<a id="case-40"></a>

<details><summary>C40 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;merge&#95;priority&#95;combinations</summary>

- selftest: false; roles: random; scenario tags: S-MERGE-PRIO
- declared_native_seed: 178762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py; matching build IDs: e66ba771637f855774771708f21e627309a783c6d3b8d43ad8f653e07db879b0
- Waveform: [results/20261226T055706Z-117417d1/waveforms/main/dut-13.fst](../results/20261226T055706Z-117417d1/waveforms/main/dut-13.fst); DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.019508630968630314 | not recorded |
| call | passed | 0.09345836099237204 | not recorded |
| teardown | passed | 0.041772912023589015 | not recorded |

</details>

<a id="case-41"></a>

<details><summary>C41 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;merge&#95;raw&#95;selection</summary>

- selftest: false; roles: random; scenario tags: S-MERGE-RAW-SEL
- declared_native_seed: 178762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py; matching build IDs: e66ba771637f855774771708f21e627309a783c6d3b8d43ad8f653e07db879b0
- Waveform: [results/20261226T055706Z-117417d1/waveforms/main/dut-15.fst](../results/20261226T055706Z-117417d1/waveforms/main/dut-15.fst); DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.020293996203690767 | not recorded |
| call | passed | 0.07655341294594109 | not recorded |
| teardown | passed | 0.040688250912353396 | not recorded |

</details>

<a id="case-42"></a>

<details><summary>C42 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;merge&#95;tld&#95;partial&#95;and&#95;gate</summary>

- selftest: false; roles: random; scenario tags: S-MERGE-TLD
- declared_native_seed: 178762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py; matching build IDs: e66ba771637f855774771708f21e627309a783c6d3b8d43ad8f653e07db879b0
- Waveform: [results/20261226T055706Z-117417d1/waveforms/main/dut-16.fst](../results/20261226T055706Z-117417d1/waveforms/main/dut-16.fst); DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024781303014606237 | not recorded |
| call | passed | 0.07063982216641307 | not recorded |
| teardown | passed | 0.039707359159365296 | not recorded |

</details>

<a id="case-43"></a>

<details><summary>C43 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;pipe&#95;b2b&#95;varied&#95;sequences</summary>

- selftest: false; roles: random; scenario tags: S-PIPE-B2B
- declared_native_seed: 178762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py; matching build IDs: e66ba771637f855774771708f21e627309a783c6d3b8d43ad8f653e07db879b0
- Waveform: [results/20261226T055706Z-117417d1/waveforms/main/dut-11.fst](../results/20261226T055706Z-117417d1/waveforms/main/dut-11.fst); DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02927527786232531 | not recorded |
| call | passed | 0.13612168584950268 | not recorded |
| teardown | passed | 0.03638444817624986 | not recorded |

</details>

<a id="case-44"></a>

<details><summary>C44 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;pipe&#95;bubble&#95;gaps</summary>

- selftest: false; roles: random; scenario tags: S-PIPE-BUBBLE
- declared_native_seed: 178762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py; matching build IDs: e66ba771637f855774771708f21e627309a783c6d3b8d43ad8f653e07db879b0
- Waveform: [results/20261226T055706Z-117417d1/waveforms/main/dut-12.fst](../results/20261226T055706Z-117417d1/waveforms/main/dut-12.fst); DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.019916842924430966 | not recorded |
| call | passed | 0.14599873800761998 | not recorded |
| teardown | passed | 0.03274619998410344 | not recorded |

</details>

<a id="case-45"></a>

<details><summary>C45 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;shift&#95;patterns&#95;boundary&#95;offsets</summary>

- selftest: false; roles: random; scenario tags: S-SHIFT-PATTERNS
- declared_native_seed: 178762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py; matching build IDs: e66ba771637f855774771708f21e627309a783c6d3b8d43ad8f653e07db879b0
- Waveform: [results/20261226T055706Z-117417d1/waveforms/main/dut-18.fst](../results/20261226T055706Z-117417d1/waveforms/main/dut-18.fst); DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.020521966041997075 | not recorded |
| call | passed | 0.06764639914035797 | not recorded |
| teardown | passed | 0.03296813485212624 | not recorded |

</details>

<a id="case-46"></a>

<details><summary>C46 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;tail&#95;pairs</summary>

- selftest: false; roles: random; scenario tags: S-TAIL-PAIR
- declared_native_seed: 178762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py; matching build IDs: e66ba771637f855774771708f21e627309a783c6d3b8d43ad8f653e07db879b0
- Waveform: [results/20261226T055706Z-117417d1/waveforms/main/dut-19.fst](../results/20261226T055706Z-117417d1/waveforms/main/dut-19.fst); DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.020226966124027967 | not recorded |
| call | passed | 0.11503393785096705 | not recorded |
| teardown | passed | 0.03437965293414891 | not recorded |

</details>

<a id="case-47"></a>

<details><summary>C47 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;ext&#95;nanbox&#95;classes</summary>

- selftest: false; roles: api; scenario tags: S-EXT-NANBOX
- declared_native_seed: 178762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py; matching build IDs: e66ba771637f855774771708f21e627309a783c6d3b8d43ad8f653e07db879b0
- Waveform: [results/20261226T055706Z-117417d1/waveforms/main/dut-31.fst](../results/20261226T055706Z-117417d1/waveforms/main/dut-31.fst); DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.020370409125462174 | not recorded |
| call | passed | 0.03169837314635515 | not recorded |
| teardown | passed | 0.03366447379812598 | not recorded |

</details>

<a id="case-48"></a>

<details><summary>C48 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;ext&#95;pass64&#95;classes</summary>

- selftest: false; roles: api; scenario tags: S-EXT-PASS64
- declared_native_seed: 178762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py; matching build IDs: e66ba771637f855774771708f21e627309a783c6d3b8d43ad8f653e07db879b0
- Waveform: [results/20261226T055706Z-117417d1/waveforms/main/dut-30.fst](../results/20261226T055706Z-117417d1/waveforms/main/dut-30.fst); DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.019422711804509163 | not recorded |
| call | passed | 0.025410976028069854 | not recorded |
| teardown | passed | 0.36694483319297433 | not recorded |

</details>

<a id="case-49"></a>

<details><summary>C49 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;ext&#95;sign&#95;classes</summary>

- selftest: false; roles: api; scenario tags: S-EXT-SIGN
- declared_native_seed: 178762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py; matching build IDs: e66ba771637f855774771708f21e627309a783c6d3b8d43ad8f653e07db879b0
- Waveform: [results/20261226T055706Z-117417d1/waveforms/main/dut-29.fst](../results/20261226T055706Z-117417d1/waveforms/main/dut-29.fst); DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.019288724986836314 | not recorded |
| call | passed | 0.057376310927793384 | not recorded |
| teardown | passed | 0.031943641835823655 | not recorded |

</details>

<a id="case-50"></a>

<details><summary>C50 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;ext&#95;zero&#95;classes</summary>

- selftest: false; roles: api; scenario tags: S-EXT-ZERO
- declared_native_seed: 178762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py; matching build IDs: e66ba771637f855774771708f21e627309a783c6d3b8d43ad8f653e07db879b0
- Waveform: [results/20261226T055706Z-117417d1/waveforms/main/dut-28.fst](../results/20261226T055706Z-117417d1/waveforms/main/dut-28.fst); DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023502541007474065 | not recorded |
| call | passed | 0.08736017299816012 | not recorded |
| teardown | passed | 0.03716397495009005 | not recorded |

</details>

<a id="case-51"></a>

<details><summary>C51 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;merge&#95;nc&#95;mmio&#95;paired&#95;controls</summary>

- selftest: false; roles: api; scenario tags: S-MERGE-NC-MMIO
- declared_native_seed: 178762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py; matching build IDs: e66ba771637f855774771708f21e627309a783c6d3b8d43ad8f653e07db879b0
- Waveform: [results/20261226T055706Z-117417d1/waveforms/main/dut-23.fst](../results/20261226T055706Z-117417d1/waveforms/main/dut-23.fst); DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.020549206994473934 | not recorded |
| call | passed | 0.02905938308686018 | not recorded |
| teardown | passed | 0.03751682792790234 | not recorded |

</details>

<a id="case-52"></a>

<details><summary>C52 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;merge&#95;no&#95;forward&#95;response</summary>

- selftest: false; roles: api; scenario tags: S-MERGE-NO-RESP
- declared_native_seed: 178762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py; matching build IDs: e66ba771637f855774771708f21e627309a783c6d3b8d43ad8f653e07db879b0
- Waveform: [results/20261226T055706Z-117417d1/waveforms/main/dut-26.fst](../results/20261226T055706Z-117417d1/waveforms/main/dut-26.fst); DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.020253355149179697 | not recorded |
| call | passed | 0.026159322122111917 | not recorded |
| teardown | passed | 0.03432018496096134 | not recorded |

</details>

<a id="case-53"></a>

<details><summary>C53 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;merge&#95;raw&#95;data&#95;selection</summary>

- selftest: false; roles: api; scenario tags: S-MERGE-RAW-SEL
- declared_native_seed: 178762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py; matching build IDs: e66ba771637f855774771708f21e627309a783c6d3b8d43ad8f653e07db879b0
- Waveform: [results/20261226T055706Z-117417d1/waveforms/main/dut-24.fst](../results/20261226T055706Z-117417d1/waveforms/main/dut-24.fst); DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02737341308966279 | not recorded |
| call | passed | 0.04649994312785566 | not recorded |
| teardown | passed | 0.03905148198828101 | not recorded |

</details>

<a id="case-54"></a>

<details><summary>C54 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;merge&#95;tld&#95;valid&#95;and&#95;override</summary>

- selftest: false; roles: api; scenario tags: S-MERGE-TLD
- declared_native_seed: 178762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py; matching build IDs: e66ba771637f855774771708f21e627309a783c6d3b8d43ad8f653e07db879b0
- Waveform: [results/20261226T055706Z-117417d1/waveforms/main/dut-25.fst](../results/20261226T055706Z-117417d1/waveforms/main/dut-25.fst); DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024334529880434275 | not recorded |
| call | passed | 0.03784623020328581 | not recorded |
| teardown | passed | 0.03281547804363072 | not recorded |

</details>

<a id="case-55"></a>

<details><summary>C55 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;shift&#95;boundary&#95;offsets&#95;and&#95;patterns</summary>

- selftest: false; roles: api; scenario tags: S-SHIFT-PATTERNS
- declared_native_seed: 178762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py; matching build IDs: e66ba771637f855774771708f21e627309a783c6d3b8d43ad8f653e07db879b0
- Waveform: [results/20261226T055706Z-117417d1/waveforms/main/dut-27.fst](../results/20261226T055706Z-117417d1/waveforms/main/dut-27.fst); DUT: class: DUTLoadUnitDataPath; source: /home/piyan/XS/workspace/output/task-000042/workspace/ut&#95;project/dut/LoadUnitDataPath/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024696404114365578 | not recorded |
| call | passed | 0.09769290080294013 | not recorded |
| teardown | passed | 0.03918630885891616 | not recorded |

</details>

<a id="case-56"></a>

<details><summary>C56 · PASS · tests/test&#95;transactions&#95;api.py::test&#95;minimal&#95;legal&#95;transaction&#95;and&#95;independent&#95;fixed&#95;expected</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00010319100692868233 | not recorded |
| call | passed | 0.00012871390208601952 | not recorded |
| teardown | passed | 0.0006049070507287979 | not recorded |

</details>

<a id="case-57"></a>

<details><summary>C57 · PASS · tests/test&#95;transactions&#95;api.py::test&#95;s1&#95;meta&#95;roundtrip&#95;and&#95;unknown&#95;missing&#95;field&#95;rejection</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00016197096556425095 | not recorded |
| call | passed | 0.0008067970629781485 | not recorded |
| teardown | passed | 0.00011927192099392414 | not recorded |

</details>

<a id="case-58"></a>

<details><summary>C58 · PASS · tests/test&#95;transactions&#95;api.py::test&#95;s2&#95;response&#95;roundtrip&#95;and&#95;field&#95;domain&#95;validation</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00010722503066062927 | not recorded |
| call | passed | 0.0012868479825556278 | not recorded |
| teardown | passed | 0.00011394196189939976 | not recorded |

</details>

<a id="case-59"></a>

<details><summary>C59 · PASS · tests/test&#95;transactions&#95;api.py::test&#95;s3&#95;cycle&#95;and&#95;transaction&#95;snapshot&#95;validation</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00010361010208725929 | not recorded |
| call | passed | 0.0005320520140230656 | not recorded |
| teardown | passed | 0.00010292208753526211 | not recorded |

</details>

### Run provenance and original artifacts

- Recorded runtime: python: /home/piyan/.venvs/ucagent/bin/python; toffee&#95;module: /home/piyan/.venvs/ucagent/lib/python3.12/site-packages/toffee/&#95;&#95;init&#95;&#95;.py; toffee&#95;version: 2.4.1; xcomm&#95;version: 2.1.0
- Recorded selection: keyword: ; markers: ; targets: tests
- Recorded exit code: 0 (not a hardware verdict)
- Source-map identity: files: 119; sha256: 4a9242e2124a99b07764780f920ba548bd0105c3aa4cec9b2e8dba1a225d1ef8
- Receipt signature: e521462a5e367adf0eb8d84350d2aed65044daac4b5d11cc1ef8d76c4f3a0f38

The receipt and manifest retain source hashes and build identities. Equal requested or declared seeds do not establish identical native stimulus across versions.

- [results/20261226T055706Z-117417d1/cases.json](../results/20261226T055706Z-117417d1/cases.json)
- [results/20261226T055706Z-117417d1/junit.xml](../results/20261226T055706Z-117417d1/junit.xml)
- [results/20261226T055706Z-117417d1/manifest.json](../results/20261226T055706Z-117417d1/manifest.json)
- [results/20261226T055706Z-117417d1/receipt.json](../results/20261226T055706Z-117417d1/receipt.json)
- [results/20261226T055706Z-117417d1/stderr.log](../results/20261226T055706Z-117417d1/stderr.log)
- [results/20261226T055706Z-117417d1/stdout.log](../results/20261226T055706Z-117417d1/stdout.log)

<!-- toffee-ut-summary:end -->
