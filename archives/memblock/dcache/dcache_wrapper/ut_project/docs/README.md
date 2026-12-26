
# Verification report

## 当前结论

本次仅执行 full configured scope 的 ToffeeUT 全量：`results/20261226T024851Z-dd1bb2b6`（order 263，full_selection=true，requested seed 302092，build_id 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240）。90 个 pytest nodeid（70 功能候选 + 20 自检）中 88 PASS / 2 FAIL，无 uncertain/ERROR。原始判定保留 2 个真实 FAIL：`tests/test_case_templates.py::test_template_s_error_denied`（S-ERROR-DENIED）与 `tests/test_case_templates.py::test_template_s_error_corrupt`（S-ERROR-CORRUPT），均归因 BUG-001，open/unconfirmed；未把 FAIL 改成 PASS。交付状态 FAIL，不代表 DCacheWrapper 硬件验收通过，也不构成 RTL 根因确认。

本轮失败逐例报告：

- [BUG-001-CASE-003：denied refill 后 io_error_valid 从未置起](bugs/open/BUG-001-CASE-003-denied-refill-no-io-error-dd1bb2b6/report.md)
- [BUG-001-CASE-004：corrupt refill 后 io_error_valid 从未置起](bugs/open/BUG-001-CASE-004-corrupt-refill-no-io-error-dd1bb2b6/report.md)

历史运行 `results/20261225T144412Z-e751ea7d` 的 [BUG-001-CASE-001](bugs/open/BUG-001-CASE-001-denied-refill-no-io-error/report.md) 与 [BUG-001-CASE-002](bugs/open/BUG-001-CASE-002-corrupt-refill-no-io-error/report.md) 保留原义，不用于当前全量失败对账。注意：CASE-003/004 第 13 节正文中的 requested_seed/declared_native_seed 记为 112358（沿用了历史轮次文字），与本轮 receipt/original.log/cases.json 的实际 seed=302092 不一致；因原件已由 export_case 验收固定且禁止覆盖，本轮不改写历史原件，复验以当前全量回执 seed=302092 与同轮波形为准；其余首错（test_case_templates.py:2932 / :3034）、波形时刻与端口值已用同轮 WaveInfo 核对一致。

## 实际验收范围与覆盖

- 功能覆盖：4 个功能覆盖组均 100%，goal_met=true（当前全量 functional-coverage.json）。
- 原生覆盖：required=true、collected=true、review state=complete；line effective 99.82%（>=99%）、branch 99.64%（>=99%）、toggle 90.30%（>=90%）达标，无待审阅零点。
- 覆盖是否要求/采集/复核：功能与原生覆盖均要求、已采集、已复核；覆盖命中不等于全部行为证明。

## 已知 gap 与设施状态

- 设计要求 22 条均为 inferred/open（document_mode=derive，无独立输入文档）；39 个场景中 34 active（32 PASS + 2 FAIL）、4 deferred、1 out-of-domain。
- 静态候选 9 条：1 ruled-out（S-PFM-REG-1）+ 8 unconfirmed（S-CMO-ADDR-1、S-CMO-WFI-1、S-PERF-RST-1、S-CF-NORST-1、S-TAGSCRUB-1、S-MERGE-STORE-1、S-SRAM-DFT-1、S-ARB16-STARVE-1）。
- 两例 FAIL 均停在 io_error_* 语义：R-ERROR-PROP 仅有 inferred 依据，severity/errorSource 映射与上报时序缺独立错误合同；故分类 unconfirmed，不宣称 RTL 根因确认。
- 设施状态：20 个 selftest（env/bundle/coverage-model/fixture）全部 PASS；本轮 2 个 FAIL 均发生在 call 阶段业务断言，无 setup/teardown 设施错误、无 uncertain。

## 下一步

1) owner 提供独立错误合同（io_error_* 是否覆盖 TileLink denied/corrupt 及 severity/errorSource/上报时序）：若要求上报，修复 MainPipe io_error_valid/errorPaddr 路径后复跑原两个节点与 clean-refill 对照；若 io_error_* 仅服务 ECC，则按合同修订 R-ERROR-PROP 与场景判据并走后续 CASE 审阅。
2) 提供权威基线/协议资料以关闭其余 inferred/open 要求与 4 个 deferred 场景（baseline 冲突、bore/SRAM 动态合同、perf 动态延迟与复位值、reset scrub 生效沿与周期）。

<!-- toffee-ut-summary:start -->

## ToffeeUT result

**Delivery status: FAIL**

- Run: [results/20261226T024851Z-dd1bb2b6](../results/20261226T024851Z-dd1bb2b6)
- Full selection: true; requested seed: 302092
- Full machine evidence: [delivery-summary.json](delivery-summary.json)

Counts are exact pytest nodeids. Non-selftest means functional-candidate selection, not proof of implementation or checking. Exit code 0 and coverage hits are not hardware PASS.

| Case population | Total | Raw outcomes |
|---|---:|---|
| all | 90 | FAIL: 2; PASS: 88 |
| functional | 70 | FAIL: 2; PASS: 68 |
| selftest | 20 | PASS: 20 |

### Scope and evidence gaps

- Unconfirmed requirements: R-PORTMAP-EXTERNAL, R-PORTMAP-INSTANCE, R-BASELINE-CONFLICT, R-ADDR-DOMAIN, R-RENAME-SPEC, R-LOAD-HIT, R-LOAD-MISS-REFILL, R-STORE-PATH, R-ATOMIC-PATH, R-CMO-PATH, R-PROBE-ACK, R-VICTIM-EVICT, R-ERROR-PROP, R-DUAL-CHANNEL, R-PREFETCH-HINT, R-WFI-PATH, R-LSU-FORWARD, R-LSU-EVENT, R-PERF-LATENCY, R-RESET-SCRUB-IDLE, R-CLOCK-RESET, R-BORE-SRAM
- Scope exclusions: S-BASELINE-CONFLICT, S-BORE-SRAM-DYNAMIC, S-OOD-THIRD-CHANNEL, S-PERF-DYNAMIC, S-RESET-SCRUB-FIRST-LOAD, static:S-CMO-ADDR-1, static:S-CMO-WFI-1, static:S-PERF-RST-1, static:S-CF-NORST-1, static:S-TAGSCRUB-1, static:S-MERGE-STORE-1, static:S-SRAM-DFT-1, static:S-ARB16-STARVE-1
- Static candidates: id: S-CMO-ADDR-1; source: DCacheWrapper/CMOUnit.sv; status: unconfirmed, id: S-CMO-WFI-1; source: DCacheWrapper/CMOUnit.sv; status: unconfirmed, id: S-PERF-RST-1; source: DCacheWrapper/DCacheWrapper.sv; status: unconfirmed, id: S-CF-NORST-1; source: DCacheWrapper/CounterFilter.sv; status: unconfirmed, id: S-PFM-REG-1; source: DCacheWrapper/PrefetcherMonitor.sv; status: ruled-out, id: S-TAGSCRUB-1; source: DCacheWrapper/TagSRAMBank.sv; status: unconfirmed, id: S-MERGE-STORE-1; source: DCacheWrapper/MissEntry.sv; status: unconfirmed, id: S-SRAM-DFT-1; source: DCacheWrapper/sram&#95;array&#95;1p256x86m43s1h0l1b&#95;dcsh&#95;tag.sv; status: unconfirmed, id: S-ARB16-STARVE-1; source: DCacheWrapper/Arbiter16&#95;MainPipeReq.sv; status: unconfirmed

Functional coverage target met: true. Native coverage required: true; review state: complete.

| Native metric | Collection | Hit / found | Zero points | Raw | Effective | Justified | Optional gaps | Target |
|---|---|---:|---:|---:|---:|---:|---:|---|
| line | collected | 48955 / 49095 | 140 | 99.71% | 99.82% | 53 | 87 | 99% (met) |
| branch | collected | 9894 / 10224 | 330 | 96.77% | 99.64% | 294 | 36 | 99% (met) |
| toggle | collected | 132490 / 166870 | 34380 | 79.40% | 90.30% | 20147 | 14233 | 90% (met) |

Coverage artifacts: [/home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/results/20261226T024851Z-dd1bb2b6/functional-coverage.json](../results/20261226T024851Z-dd1bb2b6/functional-coverage.json); [/home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/results/20261226T024851Z-dd1bb2b6/coverage.html](../results/20261226T024851Z-dd1bb2b6/coverage.html); [/home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/results/20261226T024851Z-dd1bb2b6/native/9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240/coverage.dat](../results/20261226T024851Z-dd1bb2b6/native/9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240/coverage.dat)

### Scenario-to-case traceability

Each row is a planned contract. Matches are non-selftest cases with a tagged, passed/failed call phase, not proof of native execution or field checking. Raw outcomes are not requirement verdicts; rows can share nodeids.

Maintained contracts: [design](spec/design/DCacheWrapper.md); [verification](spec/verification/DCacheWrapper.md); [manual reviews](reviews).

| Scenario | Requirement / basis | Source | Scope / reason | Call-phase cases | Raw outcomes |
|---|---|---|---|---|---|
| S-ADDR-DOMAIN | R-ADDR-DOMAIN / inferred | [DCacheWrapper/DCacheWrapper.sv](../../DCacheWrapper/DCacheWrapper.sv) | active | [C18](#case-18), [C75](#case-75) | PASS: 2 |
| S-ATOMIC-HIT | R-ATOMIC-PATH / inferred | [DCacheWrapper/DCacheWrapper.sv](../../DCacheWrapper/DCacheWrapper.sv) | active | [C19](#case-19) | PASS: 1 |
| S-ATOMIC-MISS-REFILL | R-ATOMIC-PATH / inferred | [DCacheWrapper/DCacheWrapper.sv](../../DCacheWrapper/DCacheWrapper.sv) | active | [C1](#case-1) | PASS: 1 |
| S-BASELINE-CONFLICT | R-BASELINE-CONFLICT / open | [DCacheWrapper/DCacheWrapper.sv](../../DCacheWrapper/DCacheWrapper.sv) | deferred / 缺少用户/设计 owner 确认的权威基线及 cache-control/committed 入口归属；需提供权威版本后才能定义独立 expected。 | No matching call-phase candidates recorded | — |
| S-BORE-SRAM-DYNAMIC | R-BORE-SRAM / open | [DCacheWrapper/DCacheWrapper.sv](../../DCacheWrapper/DCacheWrapper.sv) | deferred / SRAM 宏协议、读写时序和 bank 语义缺失独立合同；端口直连不能替代动态行为证明。 | No matching call-phase candidates recorded | — |
| S-BORE-SRAM-STRUCT | R-BORE-SRAM / open | [DCacheWrapper/DCacheWrapper.sv](../../DCacheWrapper/DCacheWrapper.sv) | active | [C20](#case-20) | PASS: 1 |
| S-CLOCK-RESET | R-CLOCK-RESET / inferred | [DCacheWrapper/DCacheWrapper.sv](../../DCacheWrapper/DCacheWrapper.sv) | active | [C21](#case-21) | PASS: 1 |
| S-CMO-DENIED-CORRUPT | R-CMO-PATH / inferred | [DCacheWrapper/DCacheWrapper.sv](../../DCacheWrapper/DCacheWrapper.sv) | active | [C22](#case-22) | PASS: 1 |
| S-CMO-NORMAL | R-CMO-PATH / inferred | [DCacheWrapper/DCacheWrapper.sv](../../DCacheWrapper/DCacheWrapper.sv) | active | [C2](#case-2), [C76](#case-76) | PASS: 2 |
| S-DUAL-CH0 | R-DUAL-CHANNEL / inferred | [DCacheWrapper/DCacheWrapper.sv](../../DCacheWrapper/DCacheWrapper.sv) | active | [C23](#case-23), [C77](#case-77) | PASS: 2 |
| S-DUAL-CH1 | R-DUAL-CHANNEL / inferred | [DCacheWrapper/DCacheWrapper.sv](../../DCacheWrapper/DCacheWrapper.sv) | active | [C24](#case-24), [C78](#case-78) | PASS: 2 |
| S-ERROR-CORRUPT | R-ERROR-PROP / inferred | [DCacheWrapper/DCacheWrapper.sv](../../DCacheWrapper/DCacheWrapper.sv) | active | [C25](#case-25) | FAIL: 1 |
| S-ERROR-DENIED | R-ERROR-PROP / inferred | [DCacheWrapper/DCacheWrapper.sv](../../DCacheWrapper/DCacheWrapper.sv) | active | [C26](#case-26) | FAIL: 1 |
| S-LOAD-HIT-PARALLEL | R-LOAD-HIT / inferred | [DCacheWrapper/DCacheWrapper.sv](../../DCacheWrapper/DCacheWrapper.sv) | active | [C27](#case-27), [C52](#case-52), [C79](#case-79) | PASS: 3 |
| S-LOAD-HIT-PARTIAL-MASK | R-LOAD-HIT / inferred | [DCacheWrapper/DCacheWrapper.sv](../../DCacheWrapper/DCacheWrapper.sv) | active | [C28](#case-28), [C80](#case-80) | PASS: 2 |
| S-LOAD-HIT-SINGLE | R-LOAD-HIT / inferred | [DCacheWrapper/DCacheWrapper.sv](../../DCacheWrapper/DCacheWrapper.sv) | active | [C29](#case-29), [C48](#case-48), [C51](#case-51), [C49](#case-49), [C50](#case-50), [C59](#case-59), [C64](#case-64), [C65](#case-65), [C66](#case-66), [C60](#case-60), [C61](#case-61), [C62](#case-62), [C63](#case-63), [C81](#case-81) | PASS: 14 |
| S-LOAD-MISS-REFILL | R-LOAD-MISS-REFILL / inferred | [DCacheWrapper/DCacheWrapper.sv](../../DCacheWrapper/DCacheWrapper.sv) | active | [C4](#case-4), [C5](#case-5), [C6](#case-6), [C30](#case-30), [C53](#case-53), [C82](#case-82) | PASS: 6 |
| S-LOAD-REFILL-BACKPRESSURE | R-LOAD-MISS-REFILL / inferred | [DCacheWrapper/DCacheWrapper.sv](../../DCacheWrapper/DCacheWrapper.sv) | active | [C31](#case-31), [C83](#case-83) | PASS: 2 |
| S-LSU-EVENT | R-LSU-EVENT / inferred | [DCacheWrapper/DCacheWrapper.sv](../../DCacheWrapper/DCacheWrapper.sv) | active | [C32](#case-32) | PASS: 1 |
| S-LSU-FORWARD | R-LSU-FORWARD / inferred | [DCacheWrapper/DCacheWrapper.sv](../../DCacheWrapper/DCacheWrapper.sv) | active | [C33](#case-33), [C47](#case-47) | PASS: 2 |
| S-OOD-THIRD-CHANNEL | R-DUAL-CHANNEL / inferred | [DCacheWrapper/DCacheWrapper.sv](../../DCacheWrapper/DCacheWrapper.sv) | out-of-domain / DCacheWrapper 只含两条 L2 通道；Uncache/DCache 仲裁、flush/drain、CSR/中断和第三条通道由 MemBlock 或对应子块承接，不属于本 DUT 验证范围。 | No matching call-phase candidates recorded | — |
| S-PERF-DYNAMIC | R-PERF-LATENCY / open | [DCacheWrapper/DCacheWrapper.sv](../../DCacheWrapper/DCacheWrapper.sv) | deferred / wrapper 两级寄存器无 reset 分支，公开事件到输出的总延迟与复位值缺少独立合同；内部 &#95;dcache&#95;io&#95;perf&#95;&#42; 不可观察。 | No matching call-phase candidates recorded | — |
| S-PERF-STRUCT | R-PERF-LATENCY / open | [DCacheWrapper/DCacheWrapper.sv](../../DCacheWrapper/DCacheWrapper.sv) | active | [C34](#case-34) | PASS: 1 |
| S-PORTMAP-EXT | R-PORTMAP-EXTERNAL / inferred | [DCacheWrapper/DCacheWrapper.sv](../../DCacheWrapper/DCacheWrapper.sv) | active | [C35](#case-35) | PASS: 1 |
| S-PORTMAP-INST | R-PORTMAP-INSTANCE / inferred | [DCacheWrapper/DCacheWrapper.sv](../../DCacheWrapper/DCacheWrapper.sv) | active | [C36](#case-36) | PASS: 1 |
| S-PREFETCH-HINT-LEVEL | R-PREFETCH-HINT / inferred | [DCacheWrapper/DCacheWrapper.sv](../../DCacheWrapper/DCacheWrapper.sv) | active | [C37](#case-37), [C84](#case-84) | PASS: 2 |
| S-PREFETCH-REQ | R-PREFETCH-HINT / inferred | [DCacheWrapper/DCacheWrapper.sv](../../DCacheWrapper/DCacheWrapper.sv) | active | [C7](#case-7), [C85](#case-85) | PASS: 2 |
| S-PROBE-HIT | R-PROBE-ACK / inferred | [DCacheWrapper/DCacheWrapper.sv](../../DCacheWrapper/DCacheWrapper.sv) | active | [C38](#case-38), [C86](#case-86) | PASS: 2 |
| S-PROBE-MISS | R-PROBE-ACK / inferred | [DCacheWrapper/DCacheWrapper.sv](../../DCacheWrapper/DCacheWrapper.sv) | active | [C3](#case-3), [C87](#case-87) | PASS: 2 |
| S-RENAME-SPEC | R-RENAME-SPEC / inferred | [DCacheWrapper/DCacheWrapper.sv](../../DCacheWrapper/DCacheWrapper.sv) | active | [C39](#case-39) | PASS: 1 |
| S-RESET-IDLE | R-RESET-SCRUB-IDLE / open | [DCacheWrapper/DCacheWrapper.sv](../../DCacheWrapper/DCacheWrapper.sv) | active | [C8](#case-8) | PASS: 1 |
| S-RESET-SCRUB-FIRST-LOAD | R-RESET-SCRUB-IDLE / open | [DCacheWrapper/DCacheWrapper.sv](../../DCacheWrapper/DCacheWrapper.sv) | deferred / 复位生效沿与清扫周期数未独立确认；不能在未确认窗口内断言通过。 | No matching call-phase candidates recorded | — |
| S-STORE-HIT | R-STORE-PATH / inferred | [DCacheWrapper/DCacheWrapper.sv](../../DCacheWrapper/DCacheWrapper.sv) | active | [C40](#case-40), [C46](#case-46), [C88](#case-88) | PASS: 3 |
| S-STORE-MERGE-PARTIAL | R-STORE-PATH / inferred | [DCacheWrapper/DCacheWrapper.sv](../../DCacheWrapper/DCacheWrapper.sv) | active | [C41](#case-41), [C54](#case-54), [C89](#case-89) | PASS: 3 |
| S-STORE-MISS-REPLAY | R-STORE-PATH / inferred | [DCacheWrapper/DCacheWrapper.sv](../../DCacheWrapper/DCacheWrapper.sv) | active | [C9](#case-9), [C90](#case-90) | PASS: 2 |
| S-VICTIM-CLEAN-EVICT | R-VICTIM-EVICT / inferred | [DCacheWrapper/DCacheWrapper.sv](../../DCacheWrapper/DCacheWrapper.sv) | active | [C42](#case-42) | PASS: 1 |
| S-VICTIM-DIRTY-EVICT | R-VICTIM-EVICT / inferred | [DCacheWrapper/DCacheWrapper.sv](../../DCacheWrapper/DCacheWrapper.sv) | active | [C43](#case-43) | PASS: 1 |
| S-VICTIM-RELEASE-BLOCKED | R-VICTIM-EVICT / inferred | [DCacheWrapper/DCacheWrapper.sv](../../DCacheWrapper/DCacheWrapper.sv) | active | [C44](#case-44) | PASS: 1 |
| S-WFI-PATH | R-WFI-PATH / inferred | [DCacheWrapper/DCacheWrapper.sv](../../DCacheWrapper/DCacheWrapper.sv) | active | [C45](#case-45) | PASS: 1 |

### Bug / issue records

Failed case count: 2. Current-run issue record count: 2. Independent root-cause count: not established. Each current failure needs its own CASE report.

BUG numbers group suspected-related cases; sharing a BUG number is not a root-cause claim and is not an independent root-cause count. Each current failing nodeid owns one open CASE report.

| Maintained issue | BUG / CASE | Classification | State | Source requirement | Cases |
|---|---|---|---|---|---|
| [docs/bugs/open/BUG-001-CASE-003-denied-refill-no-io-error-dd1bb2b6/report.md](bugs/open/BUG-001-CASE-003-denied-refill-no-io-error-dd1bb2b6/report.md) | 001 / 003 | unconfirmed | open | R-ERROR-PROP | [C26](#case-26) |
| [docs/bugs/open/BUG-001-CASE-004-corrupt-refill-no-io-error-dd1bb2b6/report.md](bugs/open/BUG-001-CASE-004-corrupt-refill-no-io-error-dd1bb2b6/report.md) | 001 / 004 | unconfirmed | open | R-ERROR-PROP | [C25](#case-25) |

### Detailed cases

Look up the exact nodeid in [cases.json](../results/20261226T024851Z-dd1bb2b6/cases.json) for full phase fields, capture text and truncation counts. Scenario tags refer to the planned contracts above. Implementation status, accepted stimulus, actual comparisons and per-UID completion are not established by this run receipt. Captured messages are not parsed into comparisons, completion or effective seed evidence. Waveform links do not prove analysis or continued file availability.

<a id="case-1"></a>

<details><summary>C1 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;atomic&#95;minimal&#95;response</summary>

- selftest: false; roles: api; scenario tags: S-ATOMIC-MISS-REFILL
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240
- Waveform: [results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-3.fst](../results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-3.fst); DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.1835086019709706 | not recorded |
| call | passed | 1.1325211690273136 | not recorded |
| teardown | passed | 1.6585601540282369 | not recorded |

</details>

<a id="case-2"></a>

<details><summary>C2 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;cmo&#95;request&#95;response&#95;flow</summary>

- selftest: false; roles: api; scenario tags: S-CMO-NORMAL
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240
- Waveform: [results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-4.fst](../results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-4.fst); DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.2148542320355773 | not recorded |
| call | passed | 1.037558516021818 | not recorded |
| teardown | passed | 1.6411325349472463 | not recorded |

</details>

<a id="case-3"></a>

<details><summary>C3 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;l2&#95;b&#95;probe&#95;response</summary>

- selftest: false; roles: api; scenario tags: S-PROBE-MISS
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240
- Waveform: [results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-8.fst](../results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-8.fst); DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.1872920570895076 | not recorded |
| call | passed | 1.1497823260724545 | not recorded |
| teardown | passed | 1.6619604448787868 | not recorded |

</details>

<a id="case-4"></a>

<details><summary>C4 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;load&#95;acceptance&#95;and&#95;acquire&#91;0&#93;</summary>

- selftest: false; roles: api; scenario tags: S-LOAD-MISS-REFILL
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240
- Waveform: [results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-5.fst](../results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-5.fst); DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.194607469951734 | not recorded |
| call | passed | 1.1679138271138072 | not recorded |
| teardown | passed | 1.642534899059683 | not recorded |

</details>

<a id="case-5"></a>

<details><summary>C5 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;load&#95;acceptance&#95;and&#95;acquire&#91;1&#93;</summary>

- selftest: false; roles: api; scenario tags: S-LOAD-MISS-REFILL
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240
- Waveform: [results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-6.fst](../results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-6.fst); DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.2267252730671316 | not recorded |
| call | passed | 1.1313888640142977 | not recorded |
| teardown | passed | 1.8944734721444547 | not recorded |

</details>

<a id="case-6"></a>

<details><summary>C6 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;load&#95;acceptance&#95;and&#95;acquire&#91;2&#93;</summary>

- selftest: false; roles: api; scenario tags: S-LOAD-MISS-REFILL
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240
- Waveform: [results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-7.fst](../results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-7.fst); DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.2520862489473075 | not recorded |
| call | passed | 1.1896776298526675 | not recorded |
| teardown | passed | 1.7148899789899588 | not recorded |

</details>

<a id="case-7"></a>

<details><summary>C7 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;prefetch&#95;minimal&#95;handshake</summary>

- selftest: false; roles: api; scenario tags: S-PREFETCH-REQ
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240
- Waveform: [results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-0.fst](../results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-0.fst); DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.430279223015532 | not recorded |
| call | passed | 0.043008957989513874 | not recorded |
| teardown | passed | 1.6849519950337708 | not recorded |

</details>

<a id="case-8"></a>

<details><summary>C8 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;reset&#95;idle&#95;invariants</summary>

- selftest: false; roles: api; scenario tags: S-RESET-IDLE
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240
- Waveform: [results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-1.fst](../results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-1.fst); DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.1938526451122016 | not recorded |
| call | passed | 0.04032821813598275 | not recorded |
| teardown | passed | 1.6299676070921123 | not recorded |

</details>

<a id="case-9"></a>

<details><summary>C9 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;store&#95;response&#95;identity</summary>

- selftest: false; roles: api; scenario tags: S-STORE-MISS-REPLAY
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240
- Waveform: [results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-2.fst](../results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-2.fst); DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.1926532159559429 | not recorded |
| call | passed | 1.1421455820091069 | not recorded |
| teardown | passed | 1.6129018468782306 | not recorded |

</details>

<a id="case-10"></a>

<details><summary>C10 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;bundle&#95;direction&#95;mismatch&#95;is&#95;rejected</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.1333034969866276 | not recorded |
| call | passed | 0.004262841073796153 | not recorded |
| teardown | passed | 1.6269601651001722 | not recorded |

</details>

<a id="case-11"></a>

<details><summary>C11 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;bundle&#95;driver&#95;claim&#95;conflict</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.1652957638725638 | not recorded |
| call | passed | 0.013852064032107592 | not recorded |
| teardown | passed | 16.60894267191179 | not recorded |

</details>

<a id="case-12"></a>

<details><summary>C12 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;bundle&#95;duplicate&#95;port&#95;claim&#95;is&#95;rejected</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.1469957712106407 | not recorded |
| call | passed | 0.004380534868687391 | not recorded |
| teardown | passed | 1.6081778288353235 | not recorded |

</details>

<a id="case-13"></a>

<details><summary>C13 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;bundle&#95;inventory&#95;and&#95;binding</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.174810549011454 | not recorded |
| call | passed | 0.03073928691446781 | not recorded |
| teardown | passed | 1.7417382469866425 | not recorded |

</details>

<a id="case-14"></a>

<details><summary>C14 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;bundle&#95;missing&#95;field&#95;is&#95;rejected</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.1568672431167215 | not recorded |
| call | passed | 0.004390190122649074 | not recorded |
| teardown | passed | 1.61112289596349 | not recorded |

</details>

<a id="case-15"></a>

<details><summary>C15 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;bundle&#95;unclaimed&#95;exported&#95;port&#95;is&#95;rejected</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.1301893121562898 | not recorded |
| call | passed | 0.004508137004449964 | not recorded |
| teardown | passed | 1.744146455079317 | not recorded |

</details>

<a id="case-16"></a>

<details><summary>C16 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;bundle&#95;width&#95;mismatch&#95;is&#95;rejected</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.158320153830573 | not recorded |
| call | passed | 0.004365226021036506 | not recorded |
| teardown | passed | 1.6232303190045059 | not recorded |

</details>

<a id="case-17"></a>

<details><summary>C17 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;expected&#95;groups&#95;are&#95;a&#95;complete&#95;partition</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00022830511443316936 | not recorded |
| call | passed | 0.0027224740479141474 | not recorded |
| teardown | passed | 0.0001250011846423149 | not recorded |

</details>

<a id="case-18"></a>

<details><summary>C18 · PASS · tests/test&#95;case&#95;templates.py::test&#95;template&#95;s&#95;addr&#95;domain</summary>

- selftest: false; roles: —; scenario tags: S-ADDR-DOMAIN
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240
- Waveform: [results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-14.fst](../results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-14.fst); DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.1929227060172707 | not recorded |
| call | passed | 1.2592877140268683 | not recorded |
| teardown | passed | 1.8377734548412263 | not recorded |

</details>

<a id="case-19"></a>

<details><summary>C19 · PASS · tests/test&#95;case&#95;templates.py::test&#95;template&#95;s&#95;atomic&#95;hit</summary>

- selftest: false; roles: —; scenario tags: S-ATOMIC-HIT
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240
- Waveform: [results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-22.fst](../results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-22.fst); DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.1942823301069438 | not recorded |
| call | passed | 1.1001408100128174 | not recorded |
| teardown | passed | 1.7244581060949713 | not recorded |

</details>

<a id="case-20"></a>

<details><summary>C20 · PASS · tests/test&#95;case&#95;templates.py::test&#95;template&#95;s&#95;bore&#95;sram&#95;struct</summary>

- selftest: false; roles: —; scenario tags: S-BORE-SRAM-STRUCT
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240
- Waveform: [results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-12.fst](../results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-12.fst); DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.3038460370153189 | not recorded |
| call | passed | 0.7561230210121721 | not recorded |
| teardown | passed | 1.716776022920385 | not recorded |

</details>

<a id="case-21"></a>

<details><summary>C21 · PASS · tests/test&#95;case&#95;templates.py::test&#95;template&#95;s&#95;clock&#95;reset</summary>

- selftest: false; roles: —; scenario tags: S-CLOCK-RESET
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240
- Waveform: [results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-11.fst](../results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-11.fst); DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.1749725989066064 | not recorded |
| call | passed | 0.1965644070878625 | not recorded |
| teardown | passed | 1.6118421209976077 | not recorded |

</details>

<a id="case-22"></a>

<details><summary>C22 · PASS · tests/test&#95;case&#95;templates.py::test&#95;template&#95;s&#95;cmo&#95;denied&#95;corrupt</summary>

- selftest: false; roles: —; scenario tags: S-CMO-DENIED-CORRUPT
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240
- Waveform: [results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-23.fst](../results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-23.fst); DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.1863536750897765 | not recorded |
| call | passed | 1.0625021420419216 | not recorded |
| teardown | passed | 1.6608906900510192 | not recorded |

</details>

<a id="case-23"></a>

<details><summary>C23 · PASS · tests/test&#95;case&#95;templates.py::test&#95;template&#95;s&#95;dual&#95;ch0</summary>

- selftest: false; roles: —; scenario tags: S-DUAL-CH0
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240
- Waveform: [results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-31.fst](../results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-31.fst); DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.1917105570901185 | not recorded |
| call | passed | 1.164157486986369 | not recorded |
| teardown | passed | 1.6445366558618844 | not recorded |

</details>

<a id="case-24"></a>

<details><summary>C24 · PASS · tests/test&#95;case&#95;templates.py::test&#95;template&#95;s&#95;dual&#95;ch1</summary>

- selftest: false; roles: —; scenario tags: S-DUAL-CH1
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240
- Waveform: [results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-32.fst](../results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-32.fst); DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.1926332591101527 | not recorded |
| call | passed | 1.1457361800130457 | not recorded |
| teardown | passed | 1.8016865730751306 | not recorded |

</details>

<a id="case-25"></a>

<details><summary>C25 · FAIL · tests/test&#95;case&#95;templates.py::test&#95;template&#95;s&#95;error&#95;corrupt</summary>

- selftest: false; roles: —; scenario tags: S-ERROR-CORRUPT
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240
- Waveform: [results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-30.fst](../results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-30.fst); DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py
- Associated issues: [docs/bugs/open/BUG-001-CASE-004-corrupt-refill-no-io-error-dd1bb2b6/report.md](bugs/open/BUG-001-CASE-004-corrupt-refill-no-io-error-dd1bb2b6/report.md)

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.1964599338825792 | not recorded |
| call | failed | 1.1781165311113 | not recorded |
| teardown | passed | 1.6396557881962508 | not recorded |

**call failure:** env = &lt;env.DCacheWrapperEnv object at 0x711927c38f50&gt;<br><br>    @pytest.mark.scenario(&quot;S-ERROR-CORRUPT&quot;)<br>    async def test&#95;template&#95;s&#95;error&#95;corrupt(env):<br>        &quot;&quot;&quot;S-ERROR-CORRUPT (R-ERROR-PROP).<br>    <br>        Stimulus: inject d&#95;bits&#95;corrupt=1 on a legal refill response (D channel)<br>        for a request … (see cases.json) … rt error&#95;event is not None, (<br>            &quot;io&#95;error&#95;valid was not observed in the corrupt refill response window&quot;<br>        )<br>E       AssertionError: io&#95;error&#95;valid was not observed in the corrupt refill response window<br>E       assert None is not None<br><br>tests/test&#95;case&#95;templates.py:3034: AssertionError

</details>

<a id="case-26"></a>

<details><summary>C26 · FAIL · tests/test&#95;case&#95;templates.py::test&#95;template&#95;s&#95;error&#95;denied</summary>

- selftest: false; roles: —; scenario tags: S-ERROR-DENIED
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240
- Waveform: [results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-29.fst](../results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-29.fst); DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py
- Associated issues: [docs/bugs/open/BUG-001-CASE-003-denied-refill-no-io-error-dd1bb2b6/report.md](bugs/open/BUG-001-CASE-003-denied-refill-no-io-error-dd1bb2b6/report.md)

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.199368913890794 | not recorded |
| call | failed | 1.1786571049597114 | not recorded |
| teardown | passed | 1.6361816141288728 | not recorded |

**call failure:** env = &lt;env.DCacheWrapperEnv object at 0x71192d681250&gt;<br><br>    @pytest.mark.scenario(&quot;S-ERROR-DENIED&quot;)<br>    async def test&#95;template&#95;s&#95;error&#95;denied(env):<br>        &quot;&quot;&quot;S-ERROR-DENIED (R-ERROR-PROP).<br>    <br>        Stimulus: inject d&#95;bits&#95;denied=1 on a legal refill response (D channel) for<br>        a requested 6 … (see cases.json) … sert error&#95;event is not None, (<br>            &quot;io&#95;error&#95;valid was not observed in the denied refill response window&quot;<br>        )<br>E       AssertionError: io&#95;error&#95;valid was not observed in the denied refill response window<br>E       assert None is not None<br><br>tests/test&#95;case&#95;templates.py:2932: AssertionError

</details>

<a id="case-27"></a>

<details><summary>C27 · PASS · tests/test&#95;case&#95;templates.py::test&#95;template&#95;s&#95;load&#95;hit&#95;parallel</summary>

- selftest: false; roles: —; scenario tags: S-LOAD-HIT-PARALLEL
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240
- Waveform: [results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-17.fst](../results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-17.fst); DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.2235770660918206 | not recorded |
| call | passed | 1.467820594087243 | not recorded |
| teardown | passed | 1.6873704630415887 | not recorded |

</details>

<a id="case-28"></a>

<details><summary>C28 · PASS · tests/test&#95;case&#95;templates.py::test&#95;template&#95;s&#95;load&#95;hit&#95;partial&#95;mask</summary>

- selftest: false; roles: —; scenario tags: S-LOAD-HIT-PARTIAL-MASK
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240
- Waveform: [results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-18.fst](../results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-18.fst); DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.1953870160505176 | not recorded |
| call | passed | 1.3450366978067905 | not recorded |
| teardown | passed | 1.6597005899529904 | not recorded |

</details>

<a id="case-29"></a>

<details><summary>C29 · PASS · tests/test&#95;case&#95;templates.py::test&#95;template&#95;s&#95;load&#95;hit&#95;single</summary>

- selftest: false; roles: —; scenario tags: S-LOAD-HIT-SINGLE
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240
- Waveform: [results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-16.fst](../results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-16.fst); DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.1964755449444056 | not recorded |
| call | passed | 1.301568352850154 | not recorded |
| teardown | passed | 1.634870332898572 | not recorded |

</details>

<a id="case-30"></a>

<details><summary>C30 · PASS · tests/test&#95;case&#95;templates.py::test&#95;template&#95;s&#95;load&#95;miss&#95;refill&#95;probe&#95;ready&#95;window</summary>

- selftest: false; roles: —; scenario tags: S-LOAD-MISS-REFILL
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240
- Waveform: [results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-25.fst](../results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-25.fst); DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.186316137900576 | not recorded |
| call | passed | 1.0975788531359285 | not recorded |
| teardown | passed | 1.6441299940925092 | not recorded |

</details>

<a id="case-31"></a>

<details><summary>C31 · PASS · tests/test&#95;case&#95;templates.py::test&#95;template&#95;s&#95;load&#95;refill&#95;backpressure</summary>

- selftest: false; roles: —; scenario tags: S-LOAD-REFILL-BACKPRESSURE
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240
- Waveform: [results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-19.fst](../results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-19.fst); DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.1883232758846134 | not recorded |
| call | passed | 1.1503832370508462 | not recorded |
| teardown | passed | 1.6039731060154736 | not recorded |

</details>

<a id="case-32"></a>

<details><summary>C32 · PASS · tests/test&#95;case&#95;templates.py::test&#95;template&#95;s&#95;lsu&#95;event</summary>

- selftest: false; roles: —; scenario tags: S-LSU-EVENT
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240
- Waveform: [results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-36.fst](../results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-36.fst); DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.189454142935574 | not recorded |
| call | passed | 1.1736451040487736 | not recorded |
| teardown | passed | 1.669961839914322 | not recorded |

</details>

<a id="case-33"></a>

<details><summary>C33 · PASS · tests/test&#95;case&#95;templates.py::test&#95;template&#95;s&#95;lsu&#95;forward</summary>

- selftest: false; roles: —; scenario tags: S-LSU-FORWARD
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240
- Waveform: [results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-35.fst](../results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-35.fst); DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.1906812959350646 | not recorded |
| call | passed | 1.7140119969844818 | not recorded |
| teardown | passed | 1.645441154949367 | not recorded |

</details>

<a id="case-34"></a>

<details><summary>C34 · PASS · tests/test&#95;case&#95;templates.py::test&#95;template&#95;s&#95;perf&#95;struct</summary>

- selftest: false; roles: —; scenario tags: S-PERF-STRUCT
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240
- Waveform: [results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-13.fst](../results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-13.fst); DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.21787467203103 | not recorded |
| call | passed | 0.01829254603944719 | not recorded |
| teardown | passed | 1.6443251830060035 | not recorded |

</details>

<a id="case-35"></a>

<details><summary>C35 · PASS · tests/test&#95;case&#95;templates.py::test&#95;template&#95;s&#95;portmap&#95;ext</summary>

- selftest: false; roles: —; scenario tags: S-PORTMAP-EXT
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240
- Waveform: [results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-9.fst](../results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-9.fst); DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.1636616049800068 | not recorded |
| call | passed | 0.008277521003037691 | not recorded |
| teardown | passed | 1.6139498718548566 | not recorded |

</details>

<a id="case-36"></a>

<details><summary>C36 · PASS · tests/test&#95;case&#95;templates.py::test&#95;template&#95;s&#95;portmap&#95;inst</summary>

- selftest: false; roles: —; scenario tags: S-PORTMAP-INST
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240
- Waveform: [results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-10.fst](../results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-10.fst); DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.1655683151911944 | not recorded |
| call | passed | 0.01874380698427558 | not recorded |
| teardown | passed | 1.6522025282029063 | not recorded |

</details>

<a id="case-37"></a>

<details><summary>C37 · PASS · tests/test&#95;case&#95;templates.py::test&#95;template&#95;s&#95;prefetch&#95;hint&#95;level</summary>

- selftest: false; roles: —; scenario tags: S-PREFETCH-HINT-LEVEL
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240
- Waveform: [results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-33.fst](../results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-33.fst); DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.1926231291145086 | not recorded |
| call | passed | 1.163322587031871 | not recorded |
| teardown | passed | 1.6234425629954785 | not recorded |

</details>

<a id="case-38"></a>

<details><summary>C38 · PASS · tests/test&#95;case&#95;templates.py::test&#95;template&#95;s&#95;probe&#95;hit</summary>

- selftest: false; roles: —; scenario tags: S-PROBE-HIT
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240
- Waveform: [results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-24.fst](../results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-24.fst); DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.1841191609855741 | not recorded |
| call | passed | 1.1036324971355498 | not recorded |
| teardown | passed | 16.950561702018604 | not recorded |

</details>

<a id="case-39"></a>

<details><summary>C39 · PASS · tests/test&#95;case&#95;templates.py::test&#95;template&#95;s&#95;rename&#95;spec</summary>

- selftest: false; roles: —; scenario tags: S-RENAME-SPEC
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240
- Waveform: [results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-15.fst](../results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-15.fst); DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.1864816129673272 | not recorded |
| call | passed | 1.3672880651429296 | not recorded |
| teardown | passed | 1.663060856051743 | not recorded |

</details>

<a id="case-40"></a>

<details><summary>C40 · PASS · tests/test&#95;case&#95;templates.py::test&#95;template&#95;s&#95;store&#95;hit</summary>

- selftest: false; roles: —; scenario tags: S-STORE-HIT
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240
- Waveform: [results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-20.fst](../results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-20.fst); DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.18894146499224 | not recorded |
| call | passed | 1.2613187900278717 | not recorded |
| teardown | passed | 1.904743088176474 | not recorded |

</details>

<a id="case-41"></a>

<details><summary>C41 · PASS · tests/test&#95;case&#95;templates.py::test&#95;template&#95;s&#95;store&#95;merge&#95;partial</summary>

- selftest: false; roles: —; scenario tags: S-STORE-MERGE-PARTIAL
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240
- Waveform: [results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-21.fst](../results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-21.fst); DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.1900292350910604 | not recorded |
| call | passed | 1.1344277451280504 | not recorded |
| teardown | passed | 1.7430235240608454 | not recorded |

</details>

<a id="case-42"></a>

<details><summary>C42 · PASS · tests/test&#95;case&#95;templates.py::test&#95;template&#95;s&#95;victim&#95;clean&#95;evict</summary>

- selftest: false; roles: —; scenario tags: S-VICTIM-CLEAN-EVICT
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240
- Waveform: [results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-27.fst](../results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-27.fst); DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.2318647510837764 | not recorded |
| call | passed | 1.375817027175799 | not recorded |
| teardown | passed | 1.6402118110563606 | not recorded |

</details>

<a id="case-43"></a>

<details><summary>C43 · PASS · tests/test&#95;case&#95;templates.py::test&#95;template&#95;s&#95;victim&#95;dirty&#95;evict</summary>

- selftest: false; roles: —; scenario tags: S-VICTIM-DIRTY-EVICT
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240
- Waveform: [results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-26.fst](../results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-26.fst); DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.1885416901204735 | not recorded |
| call | passed | 1.4423990179784596 | not recorded |
| teardown | passed | 1.6429232738446444 | not recorded |

</details>

<a id="case-44"></a>

<details><summary>C44 · PASS · tests/test&#95;case&#95;templates.py::test&#95;template&#95;s&#95;victim&#95;release&#95;blocked</summary>

- selftest: false; roles: —; scenario tags: S-VICTIM-RELEASE-BLOCKED
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240
- Waveform: [results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-28.fst](../results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-28.fst); DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.1906008329242468 | not recorded |
| call | passed | 1.5774509590119123 | not recorded |
| teardown | passed | 1.6306981218513101 | not recorded |

</details>

<a id="case-45"></a>

<details><summary>C45 · PASS · tests/test&#95;case&#95;templates.py::test&#95;template&#95;s&#95;wfi&#95;path</summary>

- selftest: false; roles: —; scenario tags: S-WFI-PATH
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240
- Waveform: [results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-34.fst](../results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-34.fst); DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.1861181159038097 | not recorded |
| call | passed | 1.118392787175253 | not recorded |
| teardown | passed | 1.6532466690987349 | not recorded |

</details>

<a id="case-46"></a>

<details><summary>C46 · PASS · tests/test&#95;coverage&#95;extra.py::test&#95;coverage&#95;data&#95;patterns</summary>

- selftest: false; roles: —; scenario tags: S-STORE-HIT
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240
- Waveform: [results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-39.fst](../results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-39.fst); DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.1852407460100949 | not recorded |
| call | passed | 1.3025585419964045 | not recorded |
| teardown | passed | 1.6470350201707333 | not recorded |

</details>

<a id="case-47"></a>

<details><summary>C47 · PASS · tests/test&#95;coverage&#95;extra.py::test&#95;coverage&#95;forward&#95;all&#95;groups</summary>

- selftest: false; roles: —; scenario tags: S-LSU-FORWARD
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240
- Waveform: [results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-40.fst](../results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-40.fst); DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.1907698737923056 | not recorded |
| call | passed | 1.1429887749254704 | not recorded |
| teardown | passed | 17.03480602800846 | not recorded |

</details>

<a id="case-48"></a>

<details><summary>C48 · PASS · tests/test&#95;coverage&#95;extra.py::test&#95;coverage&#95;full&#95;line&#95;sweep&#91;0-64&#93;</summary>

- selftest: false; roles: —; scenario tags: S-LOAD-HIT-SINGLE
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240
- Waveform: [results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-42.fst](../results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-42.fst); DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.1802154728211462 | not recorded |
| call | passed | 18.028683539945632 | not recorded |
| teardown | passed | 1.7359748538583517 | not recorded |

</details>

<a id="case-49"></a>

<details><summary>C49 · PASS · tests/test&#95;coverage&#95;extra.py::test&#95;coverage&#95;full&#95;line&#95;sweep&#91;128-192&#93;</summary>

- selftest: false; roles: —; scenario tags: S-LOAD-HIT-SINGLE
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240
- Waveform: [results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-44.fst](../results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-44.fst); DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.1889349280390888 | not recorded |
| call | passed | 17.786021654028445 | not recorded |
| teardown | passed | 1.7254467599559575 | not recorded |

</details>

<a id="case-50"></a>

<details><summary>C50 · PASS · tests/test&#95;coverage&#95;extra.py::test&#95;coverage&#95;full&#95;line&#95;sweep&#91;192-256&#93;</summary>

- selftest: false; roles: —; scenario tags: S-LOAD-HIT-SINGLE
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240
- Waveform: [results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-45.fst](../results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-45.fst); DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.1898928070440888 | not recorded |
| call | passed | 17.950343389064074 | not recorded |
| teardown | passed | 1.7044248029123992 | not recorded |

</details>

<a id="case-51"></a>

<details><summary>C51 · PASS · tests/test&#95;coverage&#95;extra.py::test&#95;coverage&#95;full&#95;line&#95;sweep&#91;64-128&#93;</summary>

- selftest: false; roles: —; scenario tags: S-LOAD-HIT-SINGLE
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240
- Waveform: [results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-43.fst](../results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-43.fst); DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.1930513170082122 | not recorded |
| call | passed | 17.901124995900318 | not recorded |
| teardown | passed | 1.7585470718331635 | not recorded |

</details>

<a id="case-52"></a>

<details><summary>C52 · PASS · tests/test&#95;coverage&#95;extra.py::test&#95;coverage&#95;lane&#95;way&#95;matrix</summary>

- selftest: false; roles: —; scenario tags: S-LOAD-HIT-PARALLEL
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240
- Waveform: [results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-41.fst](../results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-41.fst); DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.1879240470007062 | not recorded |
| call | passed | 1.4442500728182495 | not recorded |
| teardown | passed | 1.6578690079040825 | not recorded |

</details>

<a id="case-53"></a>

<details><summary>C53 · PASS · tests/test&#95;coverage&#95;extra.py::test&#95;coverage&#95;mshr&#95;fill</summary>

- selftest: false; roles: —; scenario tags: S-LOAD-MISS-REFILL
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240
- Waveform: [results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-38.fst](../results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-38.fst); DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.1926950411871076 | not recorded |
| call | passed | 1.6892270829994231 | not recorded |
| teardown | passed | 1.6495329970493913 | not recorded |

</details>

<a id="case-54"></a>

<details><summary>C54 · PASS · tests/test&#95;coverage&#95;extra.py::test&#95;coverage&#95;store&#95;miss&#95;merge</summary>

- selftest: false; roles: —; scenario tags: S-STORE-MERGE-PARTIAL
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240
- Waveform: [results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-37.fst](../results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-37.fst); DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.1804139718879014 | not recorded |
| call | passed | 1.321069521130994 | not recorded |
| teardown | passed | 1.649284569080919 | not recorded |

</details>

<a id="case-55"></a>

<details><summary>C55 · PASS · tests/test&#95;coverage&#95;model&#95;selftest.py::test&#95;all&#95;formal&#95;bins&#95;are&#95;constructible&#95;and&#95;sampleable</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00010503293015062809 | not recorded |
| call | passed | 0.027319827117025852 | not recorded |
| teardown | passed | 0.0001180451363325119 | not recorded |

</details>

<a id="case-56"></a>

<details><summary>C56 · PASS · tests/test&#95;coverage&#95;model&#95;selftest.py::test&#95;auxiliary&#95;group&#95;local&#95;sampling&#95;and&#95;report</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00011632381938397884 | not recorded |
| call | passed | 0.000511795049533248 | not recorded |
| teardown | passed | 0.0001012429129332304 | not recorded |

</details>

<a id="case-57"></a>

<details><summary>C57 · PASS · tests/test&#95;coverage&#95;model&#95;selftest.py::test&#95;sampling&#95;path&#95;association</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00010492396540939808 | not recorded |
| call | passed | 0.0030856700614094734 | not recorded |
| teardown | passed | 0.00010721711441874504 | not recorded |

</details>

<a id="case-58"></a>

<details><summary>C58 · PASS · tests/test&#95;coverage&#95;model&#95;selftest.py::test&#95;traceability&#95;ids&#95;and&#95;descriptions</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0004891860298812389 | not recorded |
| call | passed | 0.001224846113473177 | not recorded |
| teardown | passed | 0.00011714315041899681 | not recorded |

</details>

<a id="case-59"></a>

<details><summary>C59 · PASS · tests/test&#95;coverage&#95;sweep.py::test&#95;coverage&#95;set&#95;sweep&#91;0-32&#93;</summary>

- selftest: false; roles: —; scenario tags: S-LOAD-HIT-SINGLE
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240
- Waveform: [results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-46.fst](../results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-46.fst); DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.176841450156644 | not recorded |
| call | passed | 9.520013653906062 | not recorded |
| teardown | passed | 1.820009931921959 | not recorded |

</details>

<a id="case-60"></a>

<details><summary>C60 · PASS · tests/test&#95;coverage&#95;sweep.py::test&#95;coverage&#95;set&#95;sweep&#91;128-160&#93;</summary>

- selftest: false; roles: —; scenario tags: S-LOAD-HIT-SINGLE
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240
- Waveform: [results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-50.fst](../results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-50.fst); DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.196166732814163 | not recorded |
| call | passed | 8.583407873986289 | not recorded |
| teardown | passed | 1.6854427389334887 | not recorded |

</details>

<a id="case-61"></a>

<details><summary>C61 · PASS · tests/test&#95;coverage&#95;sweep.py::test&#95;coverage&#95;set&#95;sweep&#91;160-192&#93;</summary>

- selftest: false; roles: —; scenario tags: S-LOAD-HIT-SINGLE
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240
- Waveform: [results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-51.fst](../results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-51.fst); DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.2683374600019306 | not recorded |
| call | passed | 8.474343260051683 | not recorded |
| teardown | passed | 1.692163397790864 | not recorded |

</details>

<a id="case-62"></a>

<details><summary>C62 · PASS · tests/test&#95;coverage&#95;sweep.py::test&#95;coverage&#95;set&#95;sweep&#91;192-224&#93;</summary>

- selftest: false; roles: —; scenario tags: S-LOAD-HIT-SINGLE
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240
- Waveform: [results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-52.fst](../results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-52.fst); DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.1900457120500505 | not recorded |
| call | passed | 8.31755824899301 | not recorded |
| teardown | passed | 1.6905099931173027 | not recorded |

</details>

<a id="case-63"></a>

<details><summary>C63 · PASS · tests/test&#95;coverage&#95;sweep.py::test&#95;coverage&#95;set&#95;sweep&#91;224-256&#93;</summary>

- selftest: false; roles: —; scenario tags: S-LOAD-HIT-SINGLE
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240
- Waveform: [results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-53.fst](../results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-53.fst); DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.299812288954854 | not recorded |
| call | passed | 8.07283756416291 | not recorded |
| teardown | passed | 1.6734995911829174 | not recorded |

</details>

<a id="case-64"></a>

<details><summary>C64 · PASS · tests/test&#95;coverage&#95;sweep.py::test&#95;coverage&#95;set&#95;sweep&#91;32-64&#93;</summary>

- selftest: false; roles: —; scenario tags: S-LOAD-HIT-SINGLE
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240
- Waveform: [results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-47.fst](../results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-47.fst); DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.1979942850302905 | not recorded |
| call | passed | 9.002741504926234 | not recorded |
| teardown | passed | 1.7654708728659898 | not recorded |

</details>

<a id="case-65"></a>

<details><summary>C65 · PASS · tests/test&#95;coverage&#95;sweep.py::test&#95;coverage&#95;set&#95;sweep&#91;64-96&#93;</summary>

- selftest: false; roles: —; scenario tags: S-LOAD-HIT-SINGLE
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240
- Waveform: [results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-48.fst](../results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-48.fst); DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.1929343799129128 | not recorded |
| call | passed | 8.486411309801042 | not recorded |
| teardown | passed | 1.6743125368375331 | not recorded |

</details>

<a id="case-66"></a>

<details><summary>C66 · PASS · tests/test&#95;coverage&#95;sweep.py::test&#95;coverage&#95;set&#95;sweep&#91;96-128&#93;</summary>

- selftest: false; roles: —; scenario tags: S-LOAD-HIT-SINGLE
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240
- Waveform: [results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-49.fst](../results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-49.fst); DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.1917183899786323 | not recorded |
| call | passed | 8.173548937076703 | not recorded |
| teardown | passed | 1.6925641261041164 | not recorded |

</details>

<a id="case-67"></a>

<details><summary>C67 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;api&#95;handle&#95;states&#95;and&#95;finish&#95;obligations</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.1687278200406581 | not recorded |
| call | passed | 0.9303504980634898 | not recorded |
| teardown | passed | 1.6391558938194066 | not recorded |

</details>

<a id="case-68"></a>

<details><summary>C68 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;api&#95;unknown&#95;missing&#95;and&#95;legal&#95;domain&#95;rejected</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.1767637699376792 | not recorded |
| call | passed | 0.000858337851241231 | not recorded |
| teardown | passed | 1.6174626369029284 | not recorded |

</details>

<a id="case-69"></a>

<details><summary>C69 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;positive&#95;reset&#95;ready&#95;valid&#95;snapshot&#95;and&#95;checker</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.1622722931206226 | not recorded |
| call | passed | 0.06428538006730378 | not recorded |
| teardown | passed | 1.6064770370721817 | not recorded |

</details>

<a id="case-70"></a>

<details><summary>C70 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;single&#95;error&#95;checker&#95;mismatch</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.1563716530799866 | not recorded |
| call | passed | 0.000584903871640563 | not recorded |
| teardown | passed | 1.6411712928675115 | not recorded |

</details>

<a id="case-71"></a>

<details><summary>C71 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;single&#95;error&#95;driver&#95;and&#95;ownership&#95;boundaries</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.1681102139409631 | not recorded |
| call | passed | 0.0008033779449760914 | not recorded |
| teardown | passed | 1.6336060368921608 | not recorded |

</details>

<a id="case-72"></a>

<details><summary>C72 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;single&#95;error&#95;identity&#95;obligations</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.1699717768933624 | not recorded |
| call | passed | 0.0008568239863961935 | not recorded |
| teardown | passed | 17.073652604827657 | not recorded |

</details>

<a id="case-73"></a>

<details><summary>C73 · PASS · tests/test&#95;fixture&#95;selftest.py::test&#95;native&#95;dut&#95;is&#95;fresh&#95;for&#95;each&#95;case</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.1391669858712703 | not recorded |
| call | passed | 0.0002603048924356699 | not recorded |
| teardown | passed | 1.587049484020099 | not recorded |

</details>

<a id="case-74"></a>

<details><summary>C74 · PASS · tests/test&#95;fixture&#95;selftest.py::test&#95;native&#95;dut&#95;is&#95;real&#95;native&#95;instance</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.132739355089143 | not recorded |
| call | passed | 0.000254123006016016 | not recorded |
| teardown | passed | 1.5870320920366794 | not recorded |

</details>

<a id="case-75"></a>

<details><summary>C75 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;s&#95;addr&#95;domain</summary>

- selftest: false; roles: random; scenario tags: S-ADDR-DOMAIN
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240
- Waveform: [results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-54.fst](../results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-54.fst); DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.187048451974988 | not recorded |
| call | passed | 0.9958219160325825 | not recorded |
| teardown | passed | 1.6175138801336288 | not recorded |

</details>

<a id="case-76"></a>

<details><summary>C76 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;s&#95;cmo&#95;normal</summary>

- selftest: false; roles: random; scenario tags: S-CMO-NORMAL
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240
- Waveform: [results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-63.fst](../results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-63.fst); DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.1931988559663296 | not recorded |
| call | passed | 1.0295868660323322 | not recorded |
| teardown | passed | 1.6265693709719926 | not recorded |

</details>

<a id="case-77"></a>

<details><summary>C77 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;s&#95;dual&#95;ch0</summary>

- selftest: false; roles: random; scenario tags: S-DUAL-CH0
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240
- Waveform: [results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-66.fst](../results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-66.fst); DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.1988653151784092 | not recorded |
| call | passed | 1.0656979780178517 | not recorded |
| teardown | passed | 1.6127654218580574 | not recorded |

</details>

<a id="case-78"></a>

<details><summary>C78 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;s&#95;dual&#95;ch1</summary>

- selftest: false; roles: random; scenario tags: S-DUAL-CH1
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240
- Waveform: [results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-67.fst](../results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-67.fst); DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.1876425589434803 | not recorded |
| call | passed | 1.0668073708657175 | not recorded |
| teardown | passed | 1.6199629509355873 | not recorded |

</details>

<a id="case-79"></a>

<details><summary>C79 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;s&#95;load&#95;hit&#95;parallel</summary>

- selftest: false; roles: random; scenario tags: S-LOAD-HIT-PARALLEL
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240
- Waveform: [results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-56.fst](../results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-56.fst); DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.1929682849440724 | not recorded |
| call | passed | 1.1508251170162112 | not recorded |
| teardown | passed | 1.631489060120657 | not recorded |

</details>

<a id="case-80"></a>

<details><summary>C80 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;s&#95;load&#95;hit&#95;partial&#95;mask</summary>

- selftest: false; roles: random; scenario tags: S-LOAD-HIT-PARTIAL-MASK
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240
- Waveform: [results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-57.fst](../results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-57.fst); DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.1924509981181473 | not recorded |
| call | passed | 1.2716166500467807 | not recorded |
| teardown | passed | 1.72651491407305 | not recorded |

</details>

<a id="case-81"></a>

<details><summary>C81 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;s&#95;load&#95;hit&#95;single</summary>

- selftest: false; roles: random; scenario tags: S-LOAD-HIT-SINGLE
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240
- Waveform: [results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-55.fst](../results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-55.fst); DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.213556872215122 | not recorded |
| call | passed | 1.1137282049749047 | not recorded |
| teardown | passed | 1.6233114760834724 | not recorded |

</details>

<a id="case-82"></a>

<details><summary>C82 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;s&#95;load&#95;miss&#95;refill</summary>

- selftest: false; roles: random; scenario tags: S-LOAD-MISS-REFILL
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240
- Waveform: [results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-58.fst](../results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-58.fst); DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.1869386651087552 | not recorded |
| call | passed | 1.0166377280838788 | not recorded |
| teardown | passed | 1.6299489201046526 | not recorded |

</details>

<a id="case-83"></a>

<details><summary>C83 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;s&#95;load&#95;refill&#95;backpressure</summary>

- selftest: false; roles: random; scenario tags: S-LOAD-REFILL-BACKPRESSURE
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240
- Waveform: [results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-59.fst](../results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-59.fst); DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.1914414188358933 | not recorded |
| call | passed | 1.1122857800219208 | not recorded |
| teardown | passed | 1.635283371200785 | not recorded |

</details>

<a id="case-84"></a>

<details><summary>C84 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;s&#95;prefetch&#95;hint&#95;level</summary>

- selftest: false; roles: random; scenario tags: S-PREFETCH-HINT-LEVEL
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240
- Waveform: [results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-69.fst](../results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-69.fst); DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.2391829639673233 | not recorded |
| call | passed | 1.1052665018942207 | not recorded |
| teardown | passed | 1.68145298701711 | not recorded |

</details>

<a id="case-85"></a>

<details><summary>C85 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;s&#95;prefetch&#95;req</summary>

- selftest: false; roles: random; scenario tags: S-PREFETCH-REQ
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240
- Waveform: [results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-68.fst](../results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-68.fst); DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.4217458630446345 | not recorded |
| call | passed | 1.0444212430156767 | not recorded |
| teardown | passed | 1.6903400090523064 | not recorded |

</details>

<a id="case-86"></a>

<details><summary>C86 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;s&#95;probe&#95;hit</summary>

- selftest: false; roles: random; scenario tags: S-PROBE-HIT
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240
- Waveform: [results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-64.fst](../results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-64.fst); DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.1973128370009363 | not recorded |
| call | passed | 1.1313211240340024 | not recorded |
| teardown | passed | 17.081448637880385 | not recorded |

</details>

<a id="case-87"></a>

<details><summary>C87 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;s&#95;probe&#95;miss</summary>

- selftest: false; roles: random; scenario tags: S-PROBE-MISS
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240
- Waveform: [results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-65.fst](../results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-65.fst); DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.2026563880499452 | not recorded |
| call | passed | 1.0786433659959584 | not recorded |
| teardown | passed | 1.6493897431064397 | not recorded |

</details>

<a id="case-88"></a>

<details><summary>C88 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;s&#95;store&#95;hit</summary>

- selftest: false; roles: random; scenario tags: S-STORE-HIT
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240
- Waveform: [results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-60.fst](../results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-60.fst); DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.191272886004299 | not recorded |
| call | passed | 1.1155775729566813 | not recorded |
| teardown | passed | 1.6412213728763163 | not recorded |

</details>

<a id="case-89"></a>

<details><summary>C89 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;s&#95;store&#95;merge&#95;partial</summary>

- selftest: false; roles: random; scenario tags: S-STORE-MERGE-PARTIAL
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240
- Waveform: [results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-62.fst](../results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-62.fst); DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.2550519041251391 | not recorded |
| call | passed | 1.2956112700048834 | not recorded |
| teardown | passed | 1.6412105939816684 | not recorded |

</details>

<a id="case-90"></a>

<details><summary>C90 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;s&#95;store&#95;miss&#95;replay</summary>

- selftest: false; roles: random; scenario tags: S-STORE-MISS-REPLAY
- declared_native_seed: 302092; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9935a4d1250810f3899b2cde043447c28a17e0b78d10ea7583c46f830932e240
- Waveform: [results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-61.fst](../results/20261226T024851Z-dd1bb2b6/waveforms/main/dut-61.fst); DUT: class: DUTDCacheWrapper; source: /home/piyan/XS/workspace/output/task-000012/workspace/ut&#95;project/dut/DCacheWrapper/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.1989864420611411 | not recorded |
| call | passed | 1.297638641903177 | not recorded |
| teardown | passed | 1.7193810229655355 | not recorded |

</details>

### Run provenance and original artifacts

- Recorded runtime: python: /home/piyan/.venvs/ucagent/bin/python; toffee&#95;module: /home/piyan/.venvs/ucagent/lib/python3.12/site-packages/toffee/&#95;&#95;init&#95;&#95;.py; toffee&#95;version: 2.4.1; xcomm&#95;version: 2.1.0
- Recorded selection: keyword: ; markers: ; targets: tests
- Recorded exit code: 1 (not a hardware verdict)
- Source-map identity: files: 112; sha256: 0303096e155c11f075fc7cbec2fa3849db5b4b75f588409cdc6aa1b11320db5a
- Receipt signature: 4cbf0aaa060bffa869a7a77c5991d3b4c8ea5ffcf39f92e485b61a5ed3fe7549

The receipt and manifest retain source hashes and build identities. Equal requested or declared seeds do not establish identical native stimulus across versions.

- [results/20261226T024851Z-dd1bb2b6/cases.json](../results/20261226T024851Z-dd1bb2b6/cases.json)
- [results/20261226T024851Z-dd1bb2b6/junit.xml](../results/20261226T024851Z-dd1bb2b6/junit.xml)
- [results/20261226T024851Z-dd1bb2b6/manifest.json](../results/20261226T024851Z-dd1bb2b6/manifest.json)
- [results/20261226T024851Z-dd1bb2b6/receipt.json](../results/20261226T024851Z-dd1bb2b6/receipt.json)
- [results/20261226T024851Z-dd1bb2b6/stderr.log](../results/20261226T024851Z-dd1bb2b6/stderr.log)
- [results/20261226T024851Z-dd1bb2b6/stdout.log](../results/20261226T024851Z-dd1bb2b6/stdout.log)

<!-- toffee-ut-summary:end -->
