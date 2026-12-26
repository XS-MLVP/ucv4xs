
# DCacheEccCorrect 验证报告

## 本轮结论与交付范围

本轮在 full configured scope（完整配置范围）下对 `DCacheEccCorrect` 运行了当前有效完整运行 `results/20261225T114248Z-9eb6ef9d`（full_selection=true，请求 seed 957729，原生构建 fb6db448bff417a97bb23138e1bffb9dbb8ce5c558aaebc2207e5c099bb71cad），共 44 个 pytest 节点全部 PASS（18 个功能候选节点 + 26 个设施/接口/环境/覆盖模型自检节点），0 FAIL、0 ERROR、0 UNCERTAIN。当前完整运行不含失败节点（含设施自检），因此没有创建 `docs/bugs/open/` 下的 CASE 报告目录，当前在册缺陷报告数为 0；旧轮记录保持原有历史含义。本报告允许作为“报告交付（披露未完成范围）”使用，但**不能宣称硬件通过（hardware pass）**，原因是下列独立依据与观察缺口尚未关闭。生成区 `Delivery status: INCOMPLETE` 表示未确认要求与范围排除，不是功能用例失败。

## 已知 gap 与未证明范围

- **要求依据未确认**：7 条 requirements（`REQ-TAG-ENABLE`、`REQ-TAG-HOLD`、`REQ-RESET`、`REQ-DATA-XOR`、`REQ-BANK-INDEPENDENT`、`REQ-MASK-APPLY`、`REQ-LEGAL-DOMAIN`）全部为 `inferred`/`open`。启动输入中两份设计/验证草稿正文为 TODO，独立合同缺失，所有 PASS 只是按当前推断判据与独立输入历史 XOR oracle 的真实比较结果，不构成 `confirmed` 要求下的硬件验收。
- **`S-LEGAL-DOMAIN`（deferred / gap）**：缺少 `DCacheEccDetect`/tagCode 与 DataArray ECC 的独立合同，无法确认 tag/data 掩码合法域与生产可达性。多位掩码样本仅作为端口压力记录，不声称生产可达；需用户提供独立资料后重启确认，并补生产可达与端口压力分离的成对比较。
- **`S-UPSTREAM-FLAGS`（out-of-domain）**：本 DUT 无 `correctable`/`uncorrectable` 输出端口，ECC 分类与错误上报由上游 `DCacheEccDetect`/DataArray ECC 及下游 MainPipe 承接，不能由本层结果推断其正确性。
- **复位语义与观察限制**：生成 RTL 的复位为异步高有效且仅清零 tag 寄存器，data 路径组合直通；但独立复位合同（同步/异步、释放时序、data 路径是否应受复位影响）仍为 open。内部 8×36-bit tag/mask 寄存器只能经 `io_correctedTag` 的 XOR 结果观察，无法分别证明内部原始存储值；消费者 MainPipe 只使用 `correctedTag`。
- **静态候选**：`S-RESET-ASYNC-1` 为 `unconfirmed`，`S-TAG-MASK-GATE-1`、`S-DATA-ALIGN-1`、`S-OBS-TAGSTATE-1` 为 `out-of-domain`；均无独立 `confirmed` 要求依据，未升级为 `rtl` 缺陷，详见 `docs/reviews/DCacheEccCorrect-static-review.md`。
- **无波形**：当前完整运行中 18 个功能节点的 `waveform_errors` 均为 “Native DUT produced no waveform; check trace build and registration before simulation”，未采集到原生波形；因此不存在可引用的本例波形窗口，也没有基于波形的 RTL 根因确认。本运行的全部检查通过用例内 `env.check_outcome` 对 4×36 tag 与 32×16 data 全位比较与独立输入历史 XOR oracle 完成；但若后续需要引脚级波形根因证据，须先修复/启用波形采集后定向重跑。

## 覆盖要求、采集与复核状态

- **功能覆盖**：已采集并复核，`functional-coverage.json` 报告 coverage=100.0、covered=true，`tag_correct`、`data_correct`、`mask_boundary` 三组及各 point/cross 均 goal_met=true；目标已达成。
- **原生覆盖**：要求采集并已采集，审阅状态 complete（`docs/reviews/DCacheEccCorrect-stage-evidence.md` 的 line_coverage 复核针对当前运行）。line 24/34（raw 70.59%）、branch 3/4（raw 75.00%）、toggle 4230/4230（100.00%）；11 个零点（line 10、branch 1）均以独立依据标为 justified（`ENABLE_INITIAL_REG_` 时间 0 初始化块在测试平台构造后才驱动 reset 而不可达，以及生成包装器 `DCacheEccCorrect_top.sv` 的 DPI `finish` 仿真终止函数），effective 100%，各指标阈值（line/branch 99%、toggle 90%）均 met，无有效 gap。
- **功能覆盖与原生覆盖均不等同于硬件通过**；生成区表格与 `delivery-summary.json` 为工具从当前签名运行计算出的机器数据，本人工说明不重写其中计数或覆盖数值。

## 设施状态与下一步

- 设施状态：当前完整运行 44/44 PASS（含 26 个 bundle/coverage/env/fixture/transaction 自检），未见设施断言失败、采样错误或清理错误；环境与测试源码、规格与 RTL 的 SHA-256 与回执 `source_after` 一致，当前运行可复用。唯一设施限制是上述原生波形未产生（`waveform_errors`），属于观察能力缺口而非功能 PASS 证据。
- 下一步：1）请设计/接口负责人提供独立设计规格或上游 `DCacheEccDetect`/tagCode 与 DataArray ECC 合同，确认行为要求、复位同步/异步及释放语义、data 路径复位语义与掩码合法域，取得后重启并将对应要求升级为 `confirmed`；2）确认消费者是否依赖非使能保持语义；3）若诊断需要分别观察内部 tag/mask 或需要波形根因证据，先确认新增导出点/修复波形采集，再做定向实验；4）在上述缺口关闭前维持报告交付与 INCOMPLETE，不宣称硬件通过或 RTL 根因确认。

## 当前缺陷与原件入口

- 当前完整运行失败节点数：0（含设施自检）；当前运行缺陷报告数：0；不建 CASE 目录。`docs/bugs/` 仅保留 `issue_template.md`，未发布任何 open/closed 报告。
- 当前运行原件：[`results/20261225T114248Z-9eb6ef9d`](../results/20261225T114248Z-9eb6ef9d)（含 `cases.json`、`manifest.json`、`receipt.json`、`stdout.log`、`functional-coverage.json`、`native/`）。
- 规格与复核：[`docs/spec/design/DCacheEccCorrect.md`](spec/design/DCacheEccCorrect.md)、[`docs/spec/verification/DCacheEccCorrect.md`](spec/verification/DCacheEccCorrect.md)、[`docs/reviews/DCacheEccCorrect-stage-evidence.md`](reviews/DCacheEccCorrect-stage-evidence.md)、[`docs/reviews/DCacheEccCorrect-static-review.md`](reviews/DCacheEccCorrect-static-review.md)。
- 完整机器数据：[`delivery-summary.json`](delivery-summary.json)。

<!-- toffee-ut-summary:start -->

## ToffeeUT result

**Delivery status: INCOMPLETE**

- Run: [results/20261225T114248Z-9eb6ef9d](../results/20261225T114248Z-9eb6ef9d)
- Full selection: true; requested seed: 957729
- Full machine evidence: [delivery-summary.json](delivery-summary.json)

Counts are exact pytest nodeids. Non-selftest means functional-candidate selection, not proof of implementation or checking. Exit code 0 and coverage hits are not hardware PASS.

| Case population | Total | Raw outcomes |
|---|---:|---|
| all | 44 | PASS: 44 |
| functional | 18 | PASS: 18 |
| selftest | 26 | PASS: 26 |

### Scope and evidence gaps

- Unconfirmed requirements: REQ-TAG-ENABLE, REQ-TAG-HOLD, REQ-RESET, REQ-DATA-XOR, REQ-BANK-INDEPENDENT, REQ-MASK-APPLY, REQ-LEGAL-DOMAIN
- Scope exclusions: S-LEGAL-DOMAIN, S-UPSTREAM-FLAGS, static:S-RESET-ASYNC-1, static:S-TAG-MASK-GATE-1, static:S-DATA-ALIGN-1, static:S-OBS-TAGSTATE-1
- Static candidates: id: S-RESET-ASYNC-1; source: DCacheEccCorrect/DCacheEccCorrect.sv; status: unconfirmed, id: S-TAG-MASK-GATE-1; source: DCacheEccCorrect/MainPipe.scala; status: out-of-domain, id: S-DATA-ALIGN-1; source: DCacheEccCorrect/MainPipe.scala; status: out-of-domain, id: S-OBS-TAGSTATE-1; source: DCacheEccCorrect/DCacheEcc.scala; status: out-of-domain

Functional coverage target met: true. Native coverage required: true; review state: complete.

| Native metric | Collection | Hit / found | Zero points | Raw | Effective | Justified | Optional gaps | Target |
|---|---|---:|---:|---:|---:|---:|---:|---|
| line | collected | 24 / 34 | 10 | 70.59% | 100.00% | 10 | 0 | 99% (met) |
| branch | collected | 3 / 4 | 1 | 75.00% | 100.00% | 1 | 0 | 99% (met) |
| toggle | collected | 4230 / 4230 | 0 | 100.00% | 100.00% | 0 | 0 | 90% (met) |

Coverage artifacts: [/home/piyan/XS/workspace/output/task-000016/workspace/ut&#95;project/results/20261225T114248Z-9eb6ef9d/functional-coverage.json](../results/20261225T114248Z-9eb6ef9d/functional-coverage.json); [/home/piyan/XS/workspace/output/task-000016/workspace/ut&#95;project/results/20261225T114248Z-9eb6ef9d/coverage.html](../results/20261225T114248Z-9eb6ef9d/coverage.html); [/home/piyan/XS/workspace/output/task-000016/workspace/ut&#95;project/results/20261225T114248Z-9eb6ef9d/native/fb6db448bff417a97bb23138e1bffb9dbb8ce5c558aaebc2207e5c099bb71cad/coverage.dat](../results/20261225T114248Z-9eb6ef9d/native/fb6db448bff417a97bb23138e1bffb9dbb8ce5c558aaebc2207e5c099bb71cad/coverage.dat)

### Scenario-to-case traceability

Each row is a planned contract. Matches are non-selftest cases with a tagged, passed/failed call phase, not proof of native execution or field checking. Raw outcomes are not requirement verdicts; rows can share nodeids.

Maintained contracts: [design](spec/design/DCacheEccCorrect.md); [verification](spec/verification/DCacheEccCorrect.md); [manual reviews](reviews).

| Scenario | Requirement / basis | Source | Scope / reason | Call-phase cases | Raw outcomes |
|---|---|---|---|---|---|
| S-DATA-XOR-BASIC | REQ-DATA-XOR / inferred | [DCacheEccCorrect/DCacheEcc.scala&#35;L63-L66; DCacheEccCorrect/DCacheEccCorrect.sv&#35;L231-L262](../../DCacheEccCorrect/DCacheEcc.scala#L63-L66%3B%20DCacheEccCorrect%2FDCacheEccCorrect.sv%23L231-L262) | active | [C2](#case-2), [C35](#case-35) | PASS: 2 |
| S-DATA-XOR-INDEPENDENT | REQ-DATA-XOR / inferred | [DCacheEccCorrect/DCacheEcc.scala&#35;L63-L66; DCacheEccCorrect/DCacheEccCorrect.sv&#35;L231-L262](../../DCacheEccCorrect/DCacheEcc.scala#L63-L66%3B%20DCacheEccCorrect%2FDCacheEccCorrect.sv%23L231-L262) | active | [C3](#case-3) | PASS: 1 |
| S-INTERLEAVE-WAY-BANK | REQ-BANK-INDEPENDENT / inferred | [DCacheEccCorrect/DCacheEcc.scala&#35;L59-L66; DCacheEccCorrect/DCacheEccCorrect.sv&#35;L227-L262](../../DCacheEccCorrect/DCacheEcc.scala#L59-L66%3B%20DCacheEccCorrect%2FDCacheEccCorrect.sv%23L227-L262) | active | [C4](#case-4) | PASS: 1 |
| S-LEGAL-DOMAIN | REQ-LEGAL-DOMAIN / open | [DCacheEccCorrect/DCacheEcc.scala&#35;L27-L41, L58-L66; DCacheEccCorrect/MainPipe.scala&#35;L412-L422, L486-L488, L621-L622, L668-L680](../../DCacheEccCorrect/DCacheEcc.scala#L27-L41%2C%20L58-L66%3B%20DCacheEccCorrect%2FMainPipe.scala%23L412-L422%2C%20L486-L488%2C%20L621-L622%2C%20L668-L680) | deferred / 缺少 DCacheEccDetect/tagCode 与 DataArray ECC 的独立规格，无法确认掩码合法域与生产可达性；需用户提供独立资料后重启确认并补定向比较 | No matching call-phase candidates recorded | — |
| S-MASK-APPLY-DATA | REQ-MASK-APPLY / inferred | [DCacheEccCorrect/DCacheEcc.scala&#35;L58-L66; DCacheEccCorrect/DCacheEccCorrect.sv&#35;L227-L262; DCacheEccCorrect/MainPipe.scala&#35;L668-L680](../../DCacheEccCorrect/DCacheEcc.scala#L58-L66%3B%20DCacheEccCorrect%2FDCacheEccCorrect.sv%23L227-L262%3B%20DCacheEccCorrect%2FMainPipe.scala%23L668-L680) | active | [C1](#case-1), [C34](#case-34) | PASS: 2 |
| S-MASK-APPLY-TAG | REQ-MASK-APPLY / inferred | [DCacheEccCorrect/DCacheEcc.scala&#35;L58-L66; DCacheEccCorrect/DCacheEccCorrect.sv&#35;L227-L262; DCacheEccCorrect/MainPipe.scala&#35;L668-L680](../../DCacheEccCorrect/DCacheEcc.scala#L58-L66%3B%20DCacheEccCorrect%2FDCacheEccCorrect.sv%23L227-L262%3B%20DCacheEccCorrect%2FMainPipe.scala%23L668-L680) | active | [C11](#case-11), [C39](#case-39) | PASS: 2 |
| S-RESET-DATA-PATH | REQ-RESET / inferred | [DCacheEccCorrect/DCacheEccCorrect.sv&#35;L168-L178, L227-L262; DCacheEccCorrect/DCacheEcc.scala&#35;L55-L66](../../DCacheEccCorrect/DCacheEccCorrect.sv#L168-L178%2C%20L227-L262%3B%20DCacheEccCorrect%2FDCacheEcc.scala%23L55-L66) | active | [C5](#case-5), [C36](#case-36) | PASS: 2 |
| S-RESET-TAG | REQ-RESET / inferred | [DCacheEccCorrect/DCacheEccCorrect.sv&#35;L168-L178, L227-L262; DCacheEccCorrect/DCacheEcc.scala&#35;L55-L66](../../DCacheEccCorrect/DCacheEccCorrect.sv#L168-L178%2C%20L227-L262%3B%20DCacheEccCorrect%2FDCacheEcc.scala%23L55-L66) | active | [C6](#case-6) | PASS: 1 |
| S-TAG-ENABLE-BASIC | REQ-TAG-ENABLE / inferred | [DCacheEccCorrect/DCacheEcc.scala&#35;L55-L61; DCacheEccCorrect/DCacheEccCorrect.sv&#35;L168-L230; DCacheEccCorrect/MainPipe.scala&#35;L486-L495](../../DCacheEccCorrect/DCacheEcc.scala#L55-L61%3B%20DCacheEccCorrect%2FDCacheEccCorrect.sv%23L168-L230%3B%20DCacheEccCorrect%2FMainPipe.scala%23L486-L495) | active | [C7](#case-7), [C37](#case-37) | PASS: 2 |
| S-TAG-ENABLE-BOUNDARY | REQ-TAG-ENABLE / inferred | [DCacheEccCorrect/DCacheEcc.scala&#35;L55-L61; DCacheEccCorrect/DCacheEccCorrect.sv&#35;L168-L230; DCacheEccCorrect/MainPipe.scala&#35;L486-L495](../../DCacheEccCorrect/DCacheEcc.scala#L55-L61%3B%20DCacheEccCorrect%2FDCacheEccCorrect.sv%23L168-L230%3B%20DCacheEccCorrect%2FMainPipe.scala%23L486-L495) | active | [C8](#case-8) | PASS: 1 |
| S-TAG-HOLD | REQ-TAG-HOLD / inferred | [DCacheEccCorrect/DCacheEcc.scala&#35;L55-L56; DCacheEccCorrect/DCacheEccCorrect.sv&#35;L179-L188](../../DCacheEccCorrect/DCacheEcc.scala#L55-L56%3B%20DCacheEccCorrect%2FDCacheEccCorrect.sv%23L179-L188) | active | [C9](#case-9), [C38](#case-38) | PASS: 2 |
| S-TAG-HOLD-REENABLE | REQ-TAG-HOLD / inferred | [DCacheEccCorrect/DCacheEcc.scala&#35;L55-L56; DCacheEccCorrect/DCacheEccCorrect.sv&#35;L179-L188](../../DCacheEccCorrect/DCacheEcc.scala#L55-L56%3B%20DCacheEccCorrect%2FDCacheEccCorrect.sv%23L179-L188) | active | [C10](#case-10), [C40](#case-40) | PASS: 2 |
| S-UPSTREAM-FLAGS | REQ-MASK-APPLY / inferred | [DCacheEccCorrect/DCacheEcc.scala&#35;L58-L66; DCacheEccCorrect/DCacheEccCorrect.sv&#35;L227-L262; DCacheEccCorrect/MainPipe.scala&#35;L668-L680](../../DCacheEccCorrect/DCacheEcc.scala#L58-L66%3B%20DCacheEccCorrect%2FDCacheEccCorrect.sv%23L227-L262%3B%20DCacheEccCorrect%2FMainPipe.scala%23L668-L680) | out-of-domain / 本 DUT 无 correctable/uncorrectable 输出端口，分类属于上游 DCacheEccDetect 与 DataArray ECC 责任；不把上游整机行为当作本层观察 | No matching call-phase candidates recorded | — |

### Bug / issue records

Failed case count: 0. Current-run issue record count: 0. Independent root-cause count: not established. Each current failure needs its own CASE report.

### Detailed cases

Look up the exact nodeid in [cases.json](../results/20261225T114248Z-9eb6ef9d/cases.json) for full phase fields, capture text and truncation counts. Scenario tags refer to the planned contracts above. Implementation status, accepted stimulus, actual comparisons and per-UID completion are not established by this run receipt. Captured messages are not parsed into comparisons, completion or effective seed evidence. Waveform links do not prove analysis or continued file availability.

<a id="case-1"></a>

<details><summary>C1 · PASS · tests/test&#95;api&#95;scenarios.py::test&#95;api&#95;data&#95;mask&#95;apply&#95;zero&#95;single&#95;and&#95;multi&#95;bit</summary>

- selftest: false; roles: api; scenario tags: S-MASK-APPLY-DATA
- declared_native_seed: 957729; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccCorrect; source: /home/piyan/XS/workspace/output/task-000016/workspace/ut&#95;project/dut/DCacheEccCorrect/&#95;&#95;init&#95;&#95;.py; matching build IDs: fb6db448bff417a97bb23138e1bffb9dbb8ce5c558aaebc2207e5c099bb71cad
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02200009790249169 | not recorded |
| call | passed | 0.022989179007709026 | not recorded |
| teardown | passed | 0.05524757504463196 | not recorded |

</details>

<a id="case-2"></a>

<details><summary>C2 · PASS · tests/test&#95;api&#95;scenarios.py::test&#95;api&#95;data&#95;xor&#95;basic&#95;all&#95;banks&#95;and&#95;bit&#95;positions</summary>

- selftest: false; roles: api; scenario tags: S-DATA-XOR-BASIC
- declared_native_seed: 957729; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccCorrect; source: /home/piyan/XS/workspace/output/task-000016/workspace/ut&#95;project/dut/DCacheEccCorrect/&#95;&#95;init&#95;&#95;.py; matching build IDs: fb6db448bff417a97bb23138e1bffb9dbb8ce5c558aaebc2207e5c099bb71cad
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02136321598663926 | not recorded |
| call | passed | 5.180758449016139 | not recorded |
| teardown | passed | 0.059972045943140984 | not recorded |

</details>

<a id="case-3"></a>

<details><summary>C3 · PASS · tests/test&#95;api&#95;scenarios.py::test&#95;api&#95;data&#95;xor&#95;independent&#95;of&#95;clock&#95;enable&#95;reset&#95;and&#95;tags</summary>

- selftest: false; roles: api; scenario tags: S-DATA-XOR-INDEPENDENT
- declared_native_seed: 957729; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccCorrect; source: /home/piyan/XS/workspace/output/task-000016/workspace/ut&#95;project/dut/DCacheEccCorrect/&#95;&#95;init&#95;&#95;.py; matching build IDs: fb6db448bff417a97bb23138e1bffb9dbb8ce5c558aaebc2207e5c099bb71cad
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02490447205491364 | not recorded |
| call | passed | 0.050542313838377595 | not recorded |
| teardown | passed | 0.0494740370195359 | not recorded |

</details>

<a id="case-4"></a>

<details><summary>C4 · PASS · tests/test&#95;api&#95;scenarios.py::test&#95;api&#95;interleave&#95;way&#95;and&#95;bank&#95;isolation</summary>

- selftest: false; roles: api; scenario tags: S-INTERLEAVE-WAY-BANK
- declared_native_seed: 957729; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccCorrect; source: /home/piyan/XS/workspace/output/task-000016/workspace/ut&#95;project/dut/DCacheEccCorrect/&#95;&#95;init&#95;&#95;.py; matching build IDs: fb6db448bff417a97bb23138e1bffb9dbb8ce5c558aaebc2207e5c099bb71cad
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02169703785330057 | not recorded |
| call | passed | 0.15335308201611042 | not recorded |
| teardown | passed | 0.04843388800509274 | not recorded |

</details>

<a id="case-5"></a>

<details><summary>C5 · PASS · tests/test&#95;api&#95;scenarios.py::test&#95;api&#95;reset&#95;does&#95;not&#95;gate&#95;combinational&#95;data&#95;path</summary>

- selftest: false; roles: api; scenario tags: S-RESET-DATA-PATH
- declared_native_seed: 957729; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccCorrect; source: /home/piyan/XS/workspace/output/task-000016/workspace/ut&#95;project/dut/DCacheEccCorrect/&#95;&#95;init&#95;&#95;.py; matching build IDs: fb6db448bff417a97bb23138e1bffb9dbb8ce5c558aaebc2207e5c099bb71cad
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.021492565982043743 | not recorded |
| call | passed | 0.029834843007847667 | not recorded |
| teardown | passed | 0.04887960711494088 | not recorded |

</details>

<a id="case-6"></a>

<details><summary>C6 · PASS · tests/test&#95;api&#95;scenarios.py::test&#95;api&#95;reset&#95;tag&#95;priority&#95;release&#95;and&#95;recapture</summary>

- selftest: false; roles: api; scenario tags: S-RESET-TAG
- declared_native_seed: 957729; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccCorrect; source: /home/piyan/XS/workspace/output/task-000016/workspace/ut&#95;project/dut/DCacheEccCorrect/&#95;&#95;init&#95;&#95;.py; matching build IDs: fb6db448bff417a97bb23138e1bffb9dbb8ce5c558aaebc2207e5c099bb71cad
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.021871411008760333 | not recorded |
| call | passed | 0.018633003113791347 | not recorded |
| teardown | passed | 0.04882858810015023 | not recorded |

</details>

<a id="case-7"></a>

<details><summary>C7 · PASS · tests/test&#95;api&#95;scenarios.py::test&#95;api&#95;tag&#95;enable&#95;basic&#95;capture&#95;and&#95;xor</summary>

- selftest: false; roles: api; scenario tags: S-TAG-ENABLE-BASIC
- declared_native_seed: 957729; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccCorrect; source: /home/piyan/XS/workspace/output/task-000016/workspace/ut&#95;project/dut/DCacheEccCorrect/&#95;&#95;init&#95;&#95;.py; matching build IDs: fb6db448bff417a97bb23138e1bffb9dbb8ce5c558aaebc2207e5c099bb71cad
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.029132625088095665 | not recorded |
| call | passed | 0.011379383970052004 | not recorded |
| teardown | passed | 0.050359832122921944 | not recorded |

</details>

<a id="case-8"></a>

<details><summary>C8 · PASS · tests/test&#95;api&#95;scenarios.py::test&#95;api&#95;tag&#95;enable&#95;boundary&#95;patterns&#95;and&#95;all&#95;bit&#95;positions</summary>

- selftest: false; roles: api; scenario tags: S-TAG-ENABLE-BOUNDARY
- declared_native_seed: 957729; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccCorrect; source: /home/piyan/XS/workspace/output/task-000016/workspace/ut&#95;project/dut/DCacheEccCorrect/&#95;&#95;init&#95;&#95;.py; matching build IDs: fb6db448bff417a97bb23138e1bffb9dbb8ce5c558aaebc2207e5c099bb71cad
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02197070699185133 | not recorded |
| call | passed | 0.13668077299371362 | not recorded |
| teardown | passed | 0.050086067989468575 | not recorded |

</details>

<a id="case-9"></a>

<details><summary>C9 · PASS · tests/test&#95;api&#95;scenarios.py::test&#95;api&#95;tag&#95;hold&#95;keeps&#95;last&#95;capture&#95;across&#95;disabled&#95;edges</summary>

- selftest: false; roles: api; scenario tags: S-TAG-HOLD
- declared_native_seed: 957729; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccCorrect; source: /home/piyan/XS/workspace/output/task-000016/workspace/ut&#95;project/dut/DCacheEccCorrect/&#95;&#95;init&#95;&#95;.py; matching build IDs: fb6db448bff417a97bb23138e1bffb9dbb8ce5c558aaebc2207e5c099bb71cad
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02218118612654507 | not recorded |
| call | passed | 0.013454813975840807 | not recorded |
| teardown | passed | 0.04820645391009748 | not recorded |

</details>

<a id="case-10"></a>

<details><summary>C10 · PASS · tests/test&#95;api&#95;scenarios.py::test&#95;api&#95;tag&#95;hold&#95;then&#95;reenable&#95;sequence</summary>

- selftest: false; roles: api; scenario tags: S-TAG-HOLD-REENABLE
- declared_native_seed: 957729; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccCorrect; source: /home/piyan/XS/workspace/output/task-000016/workspace/ut&#95;project/dut/DCacheEccCorrect/&#95;&#95;init&#95;&#95;.py; matching build IDs: fb6db448bff417a97bb23138e1bffb9dbb8ce5c558aaebc2207e5c099bb71cad
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02144246199168265 | not recorded |
| call | passed | 0.012464619940146804 | not recorded |
| teardown | passed | 0.04838133207522333 | not recorded |

</details>

<a id="case-11"></a>

<details><summary>C11 · PASS · tests/test&#95;api&#95;scenarios.py::test&#95;api&#95;tag&#95;mask&#95;apply&#95;zero&#95;single&#95;and&#95;multi&#95;bit</summary>

- selftest: false; roles: api; scenario tags: S-MASK-APPLY-TAG
- declared_native_seed: 957729; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccCorrect; source: /home/piyan/XS/workspace/output/task-000016/workspace/ut&#95;project/dut/DCacheEccCorrect/&#95;&#95;init&#95;&#95;.py; matching build IDs: fb6db448bff417a97bb23138e1bffb9dbb8ce5c558aaebc2207e5c099bb71cad
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.021822189912199974 | not recorded |
| call | passed | 0.012429323978722095 | not recorded |
| teardown | passed | 0.08485784009099007 | not recorded |

</details>

<a id="case-12"></a>

<details><summary>C12 · PASS · tests/test&#95;bundle&#95;mapping.py::test&#95;bundle&#95;covers&#95;all&#95;exported&#95;ports</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 957729; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccCorrect; source: /home/piyan/XS/workspace/output/task-000016/workspace/ut&#95;project/dut/DCacheEccCorrect/&#95;&#95;init&#95;&#95;.py; matching build IDs: fb6db448bff417a97bb23138e1bffb9dbb8ce5c558aaebc2207e5c099bb71cad

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01966910297051072 | not recorded |
| call | passed | 0.0027825001161545515 | not recorded |
| teardown | passed | 0.03251700196415186 | not recorded |

</details>

<a id="case-13"></a>

<details><summary>C13 · PASS · tests/test&#95;bundle&#95;mapping.py::test&#95;direction&#95;mismatch&#95;is&#95;rejected</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 957729; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccCorrect; source: /home/piyan/XS/workspace/output/task-000016/workspace/ut&#95;project/dut/DCacheEccCorrect/&#95;&#95;init&#95;&#95;.py; matching build IDs: fb6db448bff417a97bb23138e1bffb9dbb8ce5c558aaebc2207e5c099bb71cad

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01965662301518023 | not recorded |
| call | passed | 0.0013456097804009914 | not recorded |
| teardown | passed | 0.47765378118492663 | not recorded |

</details>

<a id="case-14"></a>

<details><summary>C14 · PASS · tests/test&#95;bundle&#95;mapping.py::test&#95;duplicate&#95;field&#95;and&#95;spec&#95;are&#95;rejected</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 957729; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccCorrect; source: /home/piyan/XS/workspace/output/task-000016/workspace/ut&#95;project/dut/DCacheEccCorrect/&#95;&#95;init&#95;&#95;.py; matching build IDs: fb6db448bff417a97bb23138e1bffb9dbb8ce5c558aaebc2207e5c099bb71cad

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.020211905939504504 | not recorded |
| call | passed | 0.0007707590702921152 | not recorded |
| teardown | passed | 0.03142592101357877 | not recorded |

</details>

<a id="case-15"></a>

<details><summary>C15 · PASS · tests/test&#95;bundle&#95;mapping.py::test&#95;missing&#95;field&#95;is&#95;rejected</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 957729; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccCorrect; source: /home/piyan/XS/workspace/output/task-000016/workspace/ut&#95;project/dut/DCacheEccCorrect/&#95;&#95;init&#95;&#95;.py; matching build IDs: fb6db448bff417a97bb23138e1bffb9dbb8ce5c558aaebc2207e5c099bb71cad

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.019432337023317814 | not recorded |
| call | passed | 0.0017023670952767134 | not recorded |
| teardown | passed | 0.03280341695062816 | not recorded |

</details>

<a id="case-16"></a>

<details><summary>C16 · PASS · tests/test&#95;bundle&#95;mapping.py::test&#95;ownership&#95;conflicts&#95;and&#95;missing&#95;claims&#95;are&#95;rejected</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0001209750771522522 | not recorded |
| call | passed | 0.0008403658866882324 | not recorded |
| teardown | passed | 0.00020010210573673248 | not recorded |

</details>

<a id="case-17"></a>

<details><summary>C17 · PASS · tests/test&#95;bundle&#95;mapping.py::test&#95;ownership&#95;defaults&#95;cover&#95;every&#95;port</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00026590703055262566 | not recorded |
| call | passed | 0.0002794410102069378 | not recorded |
| teardown | passed | 0.0001424788497388363 | not recorded |

</details>

<a id="case-18"></a>

<details><summary>C18 · PASS · tests/test&#95;bundle&#95;mapping.py::test&#95;unknown&#95;extra&#95;field&#95;is&#95;rejected</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 957729; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccCorrect; source: /home/piyan/XS/workspace/output/task-000016/workspace/ut&#95;project/dut/DCacheEccCorrect/&#95;&#95;init&#95;&#95;.py; matching build IDs: fb6db448bff417a97bb23138e1bffb9dbb8ce5c558aaebc2207e5c099bb71cad

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01991425291635096 | not recorded |
| call | passed | 0.0011926940642297268 | not recorded |
| teardown | passed | 0.03294027294032276 | not recorded |

</details>

<a id="case-19"></a>

<details><summary>C19 · PASS · tests/test&#95;bundle&#95;mapping.py::test&#95;width&#95;mismatch&#95;is&#95;rejected</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 957729; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccCorrect; source: /home/piyan/XS/workspace/output/task-000016/workspace/ut&#95;project/dut/DCacheEccCorrect/&#95;&#95;init&#95;&#95;.py; matching build IDs: fb6db448bff417a97bb23138e1bffb9dbb8ce5c558aaebc2207e5c099bb71cad

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.021656153025105596 | not recorded |
| call | passed | 0.0012684541288763285 | not recorded |
| teardown | passed | 0.03210347285494208 | not recorded |

</details>

<a id="case-20"></a>

<details><summary>C20 · PASS · tests/test&#95;coverage&#95;model.py::test&#95;auxiliary&#95;group&#95;capture&#95;false&#95;is&#95;isolated</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00014370400458574295 | not recorded |
| call | passed | 0.008748074993491173 | not recorded |
| teardown | passed | 0.00027846195735037327 | not recorded |

</details>

<a id="case-21"></a>

<details><summary>C21 · PASS · tests/test&#95;coverage&#95;model.py::test&#95;classification&#95;helpers</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00011599506251513958 | not recorded |
| call | passed | 0.00018656696192920208 | not recorded |
| teardown | passed | 0.00011522602289915085 | not recorded |

</details>

<a id="case-22"></a>

<details><summary>C22 · PASS · tests/test&#95;coverage&#95;model.py::test&#95;coverage&#95;groups&#95;are&#95;declared</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0001338908914476633 | not recorded |
| call | passed | 0.00014914805069565773 | not recorded |
| teardown | passed | 0.00011509517207741737 | not recorded |

</details>

<a id="case-23"></a>

<details><summary>C23 · PASS · tests/test&#95;coverage&#95;model.py::test&#95;coverage&#95;model&#95;selftest&#95;is&#95;complete</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00011549191549420357 | not recorded |
| call | passed | 0.2055527560878545 | not recorded |
| teardown | passed | 0.00017527001909911633 | not recorded |

</details>

<a id="case-24"></a>

<details><summary>C24 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;checker&#95;rejects&#95;malformed&#95;expected&#95;and&#95;snapshot</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 957729; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccCorrect; source: /home/piyan/XS/workspace/output/task-000016/workspace/ut&#95;project/dut/DCacheEccCorrect/&#95;&#95;init&#95;&#95;.py; matching build IDs: fb6db448bff417a97bb23138e1bffb9dbb8ce5c558aaebc2207e5c099bb71cad

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027536503039300442 | not recorded |
| call | passed | 0.0010138279758393764 | not recorded |
| teardown | passed | 0.03248725808225572 | not recorded |

</details>

<a id="case-25"></a>

<details><summary>C25 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;checker&#95;rejects&#95;wrong&#95;expected&#95;at&#95;compare&#95;point</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 957729; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccCorrect; source: /home/piyan/XS/workspace/output/task-000016/workspace/ut&#95;project/dut/DCacheEccCorrect/&#95;&#95;init&#95;&#95;.py; matching build IDs: fb6db448bff417a97bb23138e1bffb9dbb8ce5c558aaebc2207e5c099bb71cad

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.028270490001887083 | not recorded |
| call | passed | 0.003161387052386999 | not recorded |
| teardown | passed | 0.03307905001565814 | not recorded |

</details>

<a id="case-26"></a>

<details><summary>C26 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;completion&#95;detects&#95;unconsumed&#95;snapshot</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 957729; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccCorrect; source: /home/piyan/XS/workspace/output/task-000016/workspace/ut&#95;project/dut/DCacheEccCorrect/&#95;&#95;init&#95;&#95;.py; matching build IDs: fb6db448bff417a97bb23138e1bffb9dbb8ce5c558aaebc2207e5c099bb71cad

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.025857267901301384 | not recorded |
| call | passed | 0.0017972500063478947 | not recorded |
| teardown | passed | 0.032238496001809835 | not recorded |

</details>

<a id="case-27"></a>

<details><summary>C27 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;duplicate&#95;driver&#95;claim&#95;rejected</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 957729; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccCorrect; source: /home/piyan/XS/workspace/output/task-000016/workspace/ut&#95;project/dut/DCacheEccCorrect/&#95;&#95;init&#95;&#95;.py; matching build IDs: fb6db448bff417a97bb23138e1bffb9dbb8ce5c558aaebc2207e5c099bb71cad

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02635976392775774 | not recorded |
| call | passed | 0.0022508730180561543 | not recorded |
| teardown | passed | 0.03663842100650072 | not recorded |

</details>

<a id="case-28"></a>

<details><summary>C28 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;invalid&#95;requests&#95;rejected&#95;before&#95;touch</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 957729; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccCorrect; source: /home/piyan/XS/workspace/output/task-000016/workspace/ut&#95;project/dut/DCacheEccCorrect/&#95;&#95;init&#95;&#95;.py; matching build IDs: fb6db448bff417a97bb23138e1bffb9dbb8ce5c558aaebc2207e5c099bb71cad

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02630486898124218 | not recorded |
| call | passed | 0.0010430149268358946 | not recorded |
| teardown | passed | 0.03385867108590901 | not recorded |

</details>

<a id="case-29"></a>

<details><summary>C29 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;lifecycle&#95;cleanup&#95;preserves&#95;body&#95;failure</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 957729; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccCorrect; source: /home/piyan/XS/workspace/output/task-000016/workspace/ut&#95;project/dut/DCacheEccCorrect/&#95;&#95;init&#95;&#95;.py; matching build IDs: fb6db448bff417a97bb23138e1bffb9dbb8ce5c558aaebc2207e5c099bb71cad

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.021417255979031324 | not recorded |
| call | passed | 0.011700663948431611 | not recorded |
| teardown | passed | 0.034559992142021656 | not recorded |

</details>

<a id="case-30"></a>

<details><summary>C30 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;positive&#95;tag&#95;data&#95;and&#95;hold&#95;paths</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 957729; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccCorrect; source: /home/piyan/XS/workspace/output/task-000016/workspace/ut&#95;project/dut/DCacheEccCorrect/&#95;&#95;init&#95;&#95;.py; matching build IDs: fb6db448bff417a97bb23138e1bffb9dbb8ce5c558aaebc2207e5c099bb71cad

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026627945946529508 | not recorded |
| call | passed | 0.0032050281297415495 | not recorded |
| teardown | passed | 0.032963101053610444 | not recorded |

</details>

<a id="case-31"></a>

<details><summary>C31 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;reset&#95;and&#95;same&#95;tick&#95;control&#95;path</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 957729; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccCorrect; source: /home/piyan/XS/workspace/output/task-000016/workspace/ut&#95;project/dut/DCacheEccCorrect/&#95;&#95;init&#95;&#95;.py; matching build IDs: fb6db448bff417a97bb23138e1bffb9dbb8ce5c558aaebc2207e5c099bb71cad

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02866503200493753 | not recorded |
| call | passed | 0.0034575851168483496 | not recorded |
| teardown | passed | 0.033956632018089294 | not recorded |

</details>

<a id="case-32"></a>

<details><summary>C32 · PASS · tests/test&#95;fixture&#95;probe.py::test&#95;native&#95;dut&#95;fixture</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 957729; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccCorrect; source: /home/piyan/XS/workspace/output/task-000016/workspace/ut&#95;project/dut/DCacheEccCorrect/&#95;&#95;init&#95;&#95;.py; matching build IDs: fb6db448bff417a97bb23138e1bffb9dbb8ce5c558aaebc2207e5c099bb71cad

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.019128598971292377 | not recorded |
| call | passed | 0.0002586070913821459 | not recorded |
| teardown | passed | 0.02893534698523581 | not recorded |

</details>

<a id="case-33"></a>

<details><summary>C33 · PASS · tests/test&#95;fixture&#95;probe.py::test&#95;native&#95;dut&#95;fixture&#95;is&#95;per&#95;case</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 957729; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccCorrect; source: /home/piyan/XS/workspace/output/task-000016/workspace/ut&#95;project/dut/DCacheEccCorrect/&#95;&#95;init&#95;&#95;.py; matching build IDs: fb6db448bff417a97bb23138e1bffb9dbb8ce5c558aaebc2207e5c099bb71cad

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.016579626128077507 | not recorded |
| call | passed | 0.0002761930227279663 | not recorded |
| teardown | passed | 0.03350050398148596 | not recorded |

</details>

<a id="case-34"></a>

<details><summary>C34 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;data&#95;mask&#95;domains&#95;including&#95;port&#95;stress</summary>

- selftest: false; roles: random; scenario tags: S-MASK-APPLY-DATA
- declared_native_seed: 957729; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccCorrect; source: /home/piyan/XS/workspace/output/task-000016/workspace/ut&#95;project/dut/DCacheEccCorrect/&#95;&#95;init&#95;&#95;.py; matching build IDs: fb6db448bff417a97bb23138e1bffb9dbb8ce5c558aaebc2207e5c099bb71cad
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.031244704965502024 | not recorded |
| call | passed | 0.11493408586829901 | not recorded |
| teardown | passed | 0.07055521500296891 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 46/46; truncated at capture: false): random scenario=S-MASK-APPLY-DATA seed=957729<br>

</details>

<a id="case-35"></a>

<details><summary>C35 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;data&#95;xor&#95;all&#95;banks&#95;and&#95;bit&#95;positions</summary>

- selftest: false; roles: random; scenario tags: S-DATA-XOR-BASIC
- declared_native_seed: 957729; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccCorrect; source: /home/piyan/XS/workspace/output/task-000016/workspace/ut&#95;project/dut/DCacheEccCorrect/&#95;&#95;init&#95;&#95;.py; matching build IDs: fb6db448bff417a97bb23138e1bffb9dbb8ce5c558aaebc2207e5c099bb71cad
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.022565223975107074 | not recorded |
| call | passed | 0.11573832598514855 | not recorded |
| teardown | passed | 0.4632437040563673 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 45/45; truncated at capture: false): random scenario=S-DATA-XOR-BASIC seed=957729<br>

</details>

<a id="case-36"></a>

<details><summary>C36 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;reset&#95;phases&#95;with&#95;random&#95;data&#95;inputs</summary>

- selftest: false; roles: random; scenario tags: S-RESET-DATA-PATH
- declared_native_seed: 957729; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccCorrect; source: /home/piyan/XS/workspace/output/task-000016/workspace/ut&#95;project/dut/DCacheEccCorrect/&#95;&#95;init&#95;&#95;.py; matching build IDs: fb6db448bff417a97bb23138e1bffb9dbb8ce5c558aaebc2207e5c099bb71cad
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.021924632834270597 | not recorded |
| call | passed | 0.12503518909215927 | not recorded |
| teardown | passed | 0.0494121799711138 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 46/46; truncated at capture: false): random scenario=S-RESET-DATA-PATH seed=957729<br>

</details>

<a id="case-37"></a>

<details><summary>C37 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;tag&#95;enable&#95;basic&#95;capture&#95;and&#95;xor</summary>

- selftest: false; roles: random; scenario tags: S-TAG-ENABLE-BASIC
- declared_native_seed: 957729; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccCorrect; source: /home/piyan/XS/workspace/output/task-000016/workspace/ut&#95;project/dut/DCacheEccCorrect/&#95;&#95;init&#95;&#95;.py; matching build IDs: fb6db448bff417a97bb23138e1bffb9dbb8ce5c558aaebc2207e5c099bb71cad
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.022865172009915113 | not recorded |
| call | passed | 0.023668271955102682 | not recorded |
| teardown | passed | 0.052612687926739454 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 47/47; truncated at capture: false): random scenario=S-TAG-ENABLE-BASIC seed=957729<br>

</details>

<a id="case-38"></a>

<details><summary>C38 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;tag&#95;hold&#95;history&#95;keeps&#95;last&#95;capture</summary>

- selftest: false; roles: random; scenario tags: S-TAG-HOLD
- declared_native_seed: 957729; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccCorrect; source: /home/piyan/XS/workspace/output/task-000016/workspace/ut&#95;project/dut/DCacheEccCorrect/&#95;&#95;init&#95;&#95;.py; matching build IDs: fb6db448bff417a97bb23138e1bffb9dbb8ce5c558aaebc2207e5c099bb71cad
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02169825602322817 | not recorded |
| call | passed | 0.016511547844856977 | not recorded |
| teardown | passed | 0.047657351940870285 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 39/39; truncated at capture: false): random scenario=S-TAG-HOLD seed=957729<br>

</details>

<a id="case-39"></a>

<details><summary>C39 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;tag&#95;mask&#95;domains&#95;including&#95;port&#95;stress</summary>

- selftest: false; roles: random; scenario tags: S-MASK-APPLY-TAG
- declared_native_seed: 957729; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccCorrect; source: /home/piyan/XS/workspace/output/task-000016/workspace/ut&#95;project/dut/DCacheEccCorrect/&#95;&#95;init&#95;&#95;.py; matching build IDs: fb6db448bff417a97bb23138e1bffb9dbb8ce5c558aaebc2207e5c099bb71cad
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.031224803999066353 | not recorded |
| call | passed | 0.03432686300948262 | not recorded |
| teardown | passed | 0.06412722519598901 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 45/45; truncated at capture: false): random scenario=S-MASK-APPLY-TAG seed=957729<br>

</details>

<a id="case-40"></a>

<details><summary>C40 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;tag&#95;reenable&#95;history&#95;sequence</summary>

- selftest: false; roles: random; scenario tags: S-TAG-HOLD-REENABLE
- declared_native_seed: 957729; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccCorrect; source: /home/piyan/XS/workspace/output/task-000016/workspace/ut&#95;project/dut/DCacheEccCorrect/&#95;&#95;init&#95;&#95;.py; matching build IDs: fb6db448bff417a97bb23138e1bffb9dbb8ce5c558aaebc2207e5c099bb71cad
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.022095262072980404 | not recorded |
| call | passed | 0.019883907865732908 | not recorded |
| teardown | passed | 0.048427995992824435 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 48/48; truncated at capture: false): random scenario=S-TAG-HOLD-REENABLE seed=957729<br>

</details>

<a id="case-41"></a>

<details><summary>C41 · PASS · tests/test&#95;transaction&#95;api.py::test&#95;api&#95;rejects&#95;bad&#95;request&#95;before&#95;touch&#95;and&#95;enforces&#95;completion</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 957729; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccCorrect; source: /home/piyan/XS/workspace/output/task-000016/workspace/ut&#95;project/dut/DCacheEccCorrect/&#95;&#95;init&#95;&#95;.py; matching build IDs: fb6db448bff417a97bb23138e1bffb9dbb8ce5c558aaebc2207e5c099bb71cad

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.029267142061144114 | not recorded |
| call | passed | 0.0022342680022120476 | not recorded |
| teardown | passed | 0.03731741779483855 | not recorded |

</details>

<a id="case-42"></a>

<details><summary>C42 · PASS · tests/test&#95;transaction&#95;api.py::test&#95;data&#95;transaction&#95;minimal&#95;and&#95;reset&#95;data&#95;path</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 957729; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccCorrect; source: /home/piyan/XS/workspace/output/task-000016/workspace/ut&#95;project/dut/DCacheEccCorrect/&#95;&#95;init&#95;&#95;.py; matching build IDs: fb6db448bff417a97bb23138e1bffb9dbb8ce5c558aaebc2207e5c099bb71cad

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027047708863392472 | not recorded |
| call | passed | 0.0072043349500745535 | not recorded |
| teardown | passed | 0.03305550990626216 | not recorded |

</details>

<a id="case-43"></a>

<details><summary>C43 · PASS · tests/test&#95;transaction&#95;api.py::test&#95;tag&#95;transaction&#95;minimal&#95;acceptance&#95;hold&#95;and&#95;reset&#95;priority</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 957729; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccCorrect; source: /home/piyan/XS/workspace/output/task-000016/workspace/ut&#95;project/dut/DCacheEccCorrect/&#95;&#95;init&#95;&#95;.py; matching build IDs: fb6db448bff417a97bb23138e1bffb9dbb8ce5c558aaebc2207e5c099bb71cad

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.021597891813144088 | not recorded |
| call | passed | 0.0037194660399109125 | not recorded |
| teardown | passed | 0.030726993922144175 | not recorded |

</details>

<a id="case-44"></a>

<details><summary>C44 · PASS · tests/test&#95;transaction&#95;api.py::test&#95;transaction&#95;requests&#95;reject&#95;unknown&#95;and&#95;missing&#95;fields</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00029143900610506535 | not recorded |
| call | passed | 0.0005883241537958384 | not recorded |
| teardown | passed | 0.00012368499301373959 | not recorded |

</details>

### Run provenance and original artifacts

- Recorded runtime: python: /home/piyan/.venvs/ucagent/bin/python; toffee&#95;module: /home/piyan/.venvs/ucagent/lib/python3.12/site-packages/toffee/&#95;&#95;init&#95;&#95;.py; toffee&#95;version: 2.4.1; xcomm&#95;version: 2.1.0
- Recorded selection: keyword: ; markers: ; targets: tests
- Recorded exit code: 0 (not a hardware verdict)
- Source-map identity: files: 48; sha256: f7d41718541a576f02a46ef6447d9f99cdc12df5a739c183ce22ecc9ca8d7a1c
- Receipt signature: a921b5bb6ae299ba98864a57210e7adcb7a2c5eb34d046c36bc1b9c64b065be9

The receipt and manifest retain source hashes and build identities. Equal requested or declared seeds do not establish identical native stimulus across versions.

- [results/20261225T114248Z-9eb6ef9d/cases.json](../results/20261225T114248Z-9eb6ef9d/cases.json)
- [results/20261225T114248Z-9eb6ef9d/junit.xml](../results/20261225T114248Z-9eb6ef9d/junit.xml)
- [results/20261225T114248Z-9eb6ef9d/manifest.json](../results/20261225T114248Z-9eb6ef9d/manifest.json)
- [results/20261225T114248Z-9eb6ef9d/receipt.json](../results/20261225T114248Z-9eb6ef9d/receipt.json)
- [results/20261225T114248Z-9eb6ef9d/stderr.log](../results/20261225T114248Z-9eb6ef9d/stderr.log)
- [results/20261225T114248Z-9eb6ef9d/stdout.log](../results/20261225T114248Z-9eb6ef9d/stdout.log)

<!-- toffee-ut-summary:end -->
