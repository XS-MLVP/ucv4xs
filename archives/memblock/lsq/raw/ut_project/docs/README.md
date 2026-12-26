
# LoadQueueRAW Toffee UT 验证报告

## 当前结论

本轮按已配置完整选择（tests，seed 626037）完成 LoadQueueRAW 的真实原生 RTL 单元验证，当前签名全量及机器数据由下方 `UTProject(action="summary")` 生成区给出。当前运行没有失败节点（含设施自检），因此不建 CASE 目录，也不存在待对账的 open 报告；交付结论仍为 INCOMPLETE，不构成硬件验收通过。

## 实际验收范围

- 受验对象：`LoadQueueRAW` 顶层，Verilator 原生构建与 Toffee fixture；覆盖 32 个 active 场景、随机节点、静态候选观察节点、覆盖收口节点及环境/覆盖自检节点。
- 要求来源：启动时 `document_mode=derive`、`documents={}`，无独立权威输入；全部要求保持 inferred/open，expected 仅来自输入历史与候选规则，未作为 confirmed 证明。
- 范围排除：`S-REVOKE-ILLEGAL` 为 out-of-domain 非法探针；`S-RESET-INFLIGHT` 为 deferred/open；5 个静态候选保持 unconfirmed；`S-SQPTR-COMPARE` 按现有编码与反证范围为 ruled-out。

## 已知缺口与未证明范围

- 缺少独立 producer/consumer、参数、复位/暖机、redirect/revoke/paddr/容量回收吞吐合同；复位生效沿与在途终态、未导出字段、输出窗口 redirect 过滤边界、revoke 旧快照盲区、pipeline 精确相位仍为 open/gap。
- 这些缺口使整体交付保持 INCOMPLETE；自动摘要中未体现的要求均在此保留，原始判定不因汇总而改成 PASS。

## 覆盖与证据审阅

功能覆盖与原生 line/branch/toggle 覆盖均已要求采集并完成复核：正式 6 个行为族组及交叉项由当前签名全量报告给出，辅助自检组保持隔离；原生零点按阶段证据中的独立依据逐项处置，审计 `line_coverage` 通过。具体数值、目标与逐例明细以生成摘要及同轮 `results/20261226T013036Z-c7621bd9` 原件为准，不在正文手写覆盖结果。

## 验证设施状态

真实原生 DUT 构建、fixture 复位/收尾、事务环境、独立比较与完成义务均可执行。当前所有真实 DUT 节点运行记录 “Native DUT produced no waveform; check trace build and registration before simulation”，`WaveInfo` 返回 `UT_WAVEFORM_INVALID`（catalog 为空）；因此本机没有可引用的原始波形，不能把静态候选标为 `rtl` 或提供波形时刻证据。该设施缺口不影响已通过节点的比较结果，但阻塞根因确认类证据。

## 下一步

1. 由设计/上游规格负责人提供带版本的独立合同与合法输入域，将 inferred/open 要求升级为 confirmed 并补合同锚定判据。
2. 修复 trace/波形构建与注册后，为静态候选及任何失败节点补采真实波形窗口并复验；当前无失败用例，不建 CASE 目录。
3. 在合同或 RTL/构建变化后按受影响节点定向复验，再发布一次完整全量；在此之前保持 INCOMPLETE，不宣称硬件通过。

详细阶段复核见 [LoadQueueRAW-stage-evidence.md](reviews/LoadQueueRAW-stage-evidence.md)，静态候选见 [LoadQueueRAW-static-review.md](reviews/LoadQueueRAW-static-review.md)，交付余项清单见 [LoadQueueRAW-handoff-inventory.md](reviews/LoadQueueRAW-handoff-inventory.md)。

<!-- toffee-ut-summary:start -->

## ToffeeUT result

**Delivery status: INCOMPLETE**

- Run: [results/20261226T013036Z-c7621bd9](../results/20261226T013036Z-c7621bd9)
- Full selection: true; requested seed: 626037
- Full machine evidence: [delivery-summary.json](delivery-summary.json)

Counts are exact pytest nodeids. Non-selftest means functional-candidate selection, not proof of implementation or checking. Exit code 0 and coverage hits are not hardware PASS.

| Case population | Total | Raw outcomes |
|---|---:|---|
| all | 62 | PASS: 62 |
| functional | 43 | PASS: 43 |
| selftest | 19 | PASS: 19 |

### Scope and evidence gaps

- Unconfirmed requirements: RAW-ALLOC, RAW-CAPACITY, RAW-ADDRESS, RAW-MASK, RAW-DATA, RAW-ORDER, RAW-PIPELINE, RAW-REDIRECT, RAW-REVOKE, RAW-DRAIN, RAW-ROLLBACK, RAW-TRAIN, RAW-PERF, RAW-IDLE, RAW-RESET
- Scope exclusions: S-REVOKE-ILLEGAL, S-RESET-INFLIGHT, static:S-REDIRECT-OUTPUT, static:S-REVOKE-INFLIGHT, static:S-PADDR-ALIAS, static:S-PERF-RESET, static:S-FREELIST-RECOVERY
- Static candidates: id: S-REDIRECT-OUTPUT; source: LoadQueueRAW/LoadQueueRAW.scala; status: unconfirmed, id: S-REVOKE-INFLIGHT; source: LoadQueueRAW/LoadQueueRAW.scala; status: unconfirmed, id: S-PADDR-ALIAS; source: LoadQueueRAW/LqPAddrModule&#95;1.sv; status: unconfirmed, id: S-PERF-RESET; source: LoadQueueRAW/LoadQueueRAW.sv; status: unconfirmed, id: S-FREELIST-RECOVERY; source: LoadQueueRAW/BitMapFreeList&#95;1.sv; status: unconfirmed, id: S-SQPTR-COMPARE; source: LoadQueueRAW/LoadQueueRAW.sv; status: ruled-out

Functional coverage target met: true. Native coverage required: true; review state: complete.

| Native metric | Collection | Hit / found | Zero points | Raw | Effective | Justified | Optional gaps | Target |
|---|---|---:|---:|---:|---:|---:|---:|---|
| line | collected | 4906 / 5150 | 244 | 95.26% | 100.00% | 244 | 0 | 99% (met) |
| branch | collected | 551 / 556 | 5 | 99.10% | 100.00% | 5 | 0 | 99% (met) |
| toggle | collected | 9908 / 9941 | 33 | 99.67% | 100.00% | 33 | 0 | 90% (met) |

Coverage artifacts: [/home/piyan/XS/workspace/output/task-000032/workspace/ut&#95;project/results/20261226T013036Z-c7621bd9/functional-coverage.json](../results/20261226T013036Z-c7621bd9/functional-coverage.json); [/home/piyan/XS/workspace/output/task-000032/workspace/ut&#95;project/results/20261226T013036Z-c7621bd9/coverage.html](../results/20261226T013036Z-c7621bd9/coverage.html); [/home/piyan/XS/workspace/output/task-000032/workspace/ut&#95;project/results/20261226T013036Z-c7621bd9/native/7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199/coverage.dat](../results/20261226T013036Z-c7621bd9/native/7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199/coverage.dat)

### Scenario-to-case traceability

Each row is a planned contract. Matches are non-selftest cases with a tagged, passed/failed call phase, not proof of native execution or field checking. Raw outcomes are not requirement verdicts; rows can share nodeids.

Maintained contracts: [design](spec/design/LoadQueueRAW.md); [verification](spec/verification/LoadQueueRAW.md); [manual reviews](reviews).

| Scenario | Requirement / basis | Source | Scope / reason | Call-phase cases | Raw outcomes |
|---|---|---|---|---|---|
| S-ADDR-ALIAS | RAW-ADDRESS / inferred | [LoadQueueRAW/LqPAddrModule&#95;1.sv](../../LoadQueueRAW/LqPAddrModule_1.sv) | active | [C27](#case-27), [C29](#case-29) | PASS: 2 |
| S-ADDR-LINE | RAW-ADDRESS / inferred | [LoadQueueRAW/LqPAddrModule&#95;1.sv](../../LoadQueueRAW/LqPAddrModule_1.sv) | active | [C27](#case-27), [C30](#case-30) | PASS: 2 |
| S-ADDR-MISMATCH | RAW-ADDRESS / inferred | [LoadQueueRAW/LqPAddrModule&#95;1.sv](../../LoadQueueRAW/LqPAddrModule_1.sv) | active | [C1](#case-1), [C27](#case-27) | PASS: 2 |
| S-ADDR-WORD | RAW-ADDRESS / inferred | [LoadQueueRAW/LqPAddrModule&#95;1.sv](../../LoadQueueRAW/LqPAddrModule_1.sv) | active | [C27](#case-27), [C31](#case-31) | PASS: 2 |
| S-ALLOC-BASIC | RAW-ALLOC / inferred | [LoadQueueRAW/LoadQueueRAW.scala](../../LoadQueueRAW/LoadQueueRAW.scala) | active | [C2](#case-2) | PASS: 1 |
| S-ALLOC-PACK | RAW-ALLOC / inferred | [LoadQueueRAW/LoadQueueRAW.scala](../../LoadQueueRAW/LoadQueueRAW.scala) | active | [C28](#case-28), [C32](#case-32) | PASS: 2 |
| S-ALLOC-REDIRECT-CANCEL | RAW-ALLOC / inferred | [LoadQueueRAW/LoadQueueRAW.scala](../../LoadQueueRAW/LoadQueueRAW.scala) | active | [C33](#case-33) | PASS: 1 |
| S-ALLOC-SQ-EQUAL | RAW-ALLOC / inferred | [LoadQueueRAW/LoadQueueRAW.scala](../../LoadQueueRAW/LoadQueueRAW.scala) | active | [C34](#case-34) | PASS: 1 |
| S-CAP-FILL | RAW-CAPACITY / inferred | [LoadQueueRAW/BitMapFreeList&#95;1.sv](../../LoadQueueRAW/BitMapFreeList_1.sv) | active | [C35](#case-35) | PASS: 1 |
| S-CAP-OVERFLOW | RAW-CAPACITY / inferred | [LoadQueueRAW/BitMapFreeList&#95;1.sv](../../LoadQueueRAW/BitMapFreeList_1.sv) | active | [C36](#case-36) | PASS: 1 |
| S-DATA-INVALID | RAW-DATA / inferred | [LoadQueueRAW/LoadQueueRAW.scala](../../LoadQueueRAW/LoadQueueRAW.scala) | active | [C3](#case-3) | PASS: 1 |
| S-DATA-VALID | RAW-DATA / inferred | [LoadQueueRAW/LoadQueueRAW.scala](../../LoadQueueRAW/LoadQueueRAW.scala) | active | [C27](#case-27), [C37](#case-37) | PASS: 2 |
| S-DRAIN-COMBINED | RAW-DRAIN / inferred | [LoadQueueRAW/LoadQueueRAW.scala](../../LoadQueueRAW/LoadQueueRAW.scala) | active | [C38](#case-38) | PASS: 1 |
| S-DRAIN-PTR | RAW-DRAIN / inferred | [LoadQueueRAW/LoadQueueRAW.scala](../../LoadQueueRAW/LoadQueueRAW.scala) | active | [C39](#case-39) | PASS: 1 |
| S-IDLE-QUIET | RAW-IDLE / inferred | [LoadQueueRAW/LoadQueueRAW.scala](../../LoadQueueRAW/LoadQueueRAW.scala) | active | [C40](#case-40) | PASS: 1 |
| S-MASK-DISJOINT | RAW-MASK / inferred | [LoadQueueRAW/LqMaskModule.sv](../../LoadQueueRAW/LqMaskModule.sv) | active | [C4](#case-4), [C27](#case-27) | PASS: 2 |
| S-MASK-OVERLAP | RAW-MASK / inferred | [LoadQueueRAW/LqMaskModule.sv](../../LoadQueueRAW/LqMaskModule.sv) | active | [C27](#case-27), [C41](#case-41) | PASS: 2 |
| S-ORDER-AGE | RAW-ORDER / inferred | [LoadQueueRAW/LoadQueueRAW.scala](../../LoadQueueRAW/LoadQueueRAW.scala) | active | [C27](#case-27), [C42](#case-42) | PASS: 2 |
| S-ORDER-FORMER | RAW-ORDER / inferred | [LoadQueueRAW/LoadQueueRAW.scala](../../LoadQueueRAW/LoadQueueRAW.scala) | active | [C27](#case-27), [C43](#case-43) | PASS: 2 |
| S-ORDER-TWO-PORT | RAW-ORDER / inferred | [LoadQueueRAW/LoadQueueRAW.scala](../../LoadQueueRAW/LoadQueueRAW.scala) | active | [C27](#case-27), [C44](#case-44) | PASS: 2 |
| S-PERF-EVENT | RAW-PERF / inferred | [LoadQueueRAW/LoadQueueRAW.scala](../../LoadQueueRAW/LoadQueueRAW.scala) | active | [C45](#case-45) | PASS: 1 |
| S-PIPE-CONT | RAW-PIPELINE / inferred | [LoadQueueRAW/DelayN&#95;10.sv](../../LoadQueueRAW/DelayN_10.sv) | active | [C28](#case-28), [C46](#case-46) | PASS: 2 |
| S-PIPE-PHASE | RAW-PIPELINE / inferred | [LoadQueueRAW/DelayN&#95;10.sv](../../LoadQueueRAW/DelayN_10.sv) | active | [C47](#case-47) | PASS: 1 |
| S-PIPE-TLBMISS | RAW-PIPELINE / inferred | [LoadQueueRAW/DelayN&#95;10.sv](../../LoadQueueRAW/DelayN_10.sv) | active | [C28](#case-28), [C48](#case-48) | PASS: 2 |
| S-REDIRECT-QUERY | RAW-REDIRECT / inferred | [LoadQueueRAW/LoadQueueRAW.scala](../../LoadQueueRAW/LoadQueueRAW.scala) | active | [C49](#case-49) | PASS: 1 |
| S-REDIRECT-WINDOW | RAW-REDIRECT / inferred | [LoadQueueRAW/LoadQueueRAW.scala](../../LoadQueueRAW/LoadQueueRAW.scala) | active | [C50](#case-50) | PASS: 1 |
| S-RESET-INFLIGHT | RAW-RESET / open | [LoadQueueRAW/LoadQueueRAW.scala](../../LoadQueueRAW/LoadQueueRAW.scala) | deferred / reset 生效沿/保持/暖机与在途条目终态缺独立权威合同；关闭条件为取得系统/上游复位合同并定义独立 expected。 | No matching call-phase candidates recorded | — |
| S-RESET-RECOVERY | RAW-RESET / open | [LoadQueueRAW/LoadQueueRAW.scala](../../LoadQueueRAW/LoadQueueRAW.scala) | active | [C51](#case-51) | PASS: 1 |
| S-REVOKE-HISTORY | RAW-REVOKE / inferred | [LoadQueueRAW/LoadQueueRAW.scala](../../LoadQueueRAW/LoadQueueRAW.scala) | active | [C52](#case-52) | PASS: 1 |
| S-REVOKE-ILLEGAL | RAW-REVOKE / inferred | [LoadQueueRAW/LoadQueueRAW.scala](../../LoadQueueRAW/LoadQueueRAW.scala) | out-of-domain / 无历史接受/误目标 revoke 超出合法 producer 合同，属于非法探针；不为覆盖率扩大非法激励。承接方：上游 LoadQueueReplay/LoadUnit；关闭条件为取得合法撤销产生规则后再评估。 | No matching call-phase candidates recorded | — |
| S-ROLLBACK-FIELDS | RAW-ROLLBACK / inferred | [LoadQueueRAW/LoadQueueRAW.sv](../../LoadQueueRAW/LoadQueueRAW.sv) | active | [C27](#case-27), [C53](#case-53) | PASS: 2 |
| S-ROLLBACK-NONE | RAW-ROLLBACK / inferred | [LoadQueueRAW/LoadQueueRAW.sv](../../LoadQueueRAW/LoadQueueRAW.sv) | active | [C5](#case-5), [C28](#case-28) | PASS: 2 |
| S-TRAIN-IDLE | RAW-TRAIN / inferred | [LoadQueueRAW/LoadQueueRAW.scala](../../LoadQueueRAW/LoadQueueRAW.scala) | active | [C54](#case-54) | PASS: 1 |
| S-TRAIN-SELECT | RAW-TRAIN / inferred | [LoadQueueRAW/LoadQueueRAW.scala](../../LoadQueueRAW/LoadQueueRAW.scala) | active | [C27](#case-27), [C55](#case-55) | PASS: 2 |

### Bug / issue records

Failed case count: 0. Current-run issue record count: 0. Independent root-cause count: not established. Each current failure needs its own CASE report.

### Detailed cases

Look up the exact nodeid in [cases.json](../results/20261226T013036Z-c7621bd9/cases.json) for full phase fields, capture text and truncation counts. Scenario tags refer to the planned contracts above. Implementation status, accepted stimulus, actual comparisons and per-UID completion are not established by this run receipt. Captured messages are not parsed into comparisons, completion or effective seed evidence. Waveform links do not prove analysis or continued file availability.

<a id="case-1"></a>

<details><summary>C1 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;addr&#95;mismatch&#95;store&#95;no&#95;rollback</summary>

- selftest: false; roles: api; scenario tags: S-ADDR-MISMATCH
- declared_native_seed: 626037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAW; source: /home/piyan/XS/workspace/output/task-000032/workspace/ut&#95;project/dut/LoadQueueRAW/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07120627001859248 | not recorded |
| call | passed | 0.06177735305391252 | not recorded |
| teardown | passed | 0.09798613493330777 | not recorded |

</details>

<a id="case-2"></a>

<details><summary>C2 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;alloc&#95;basic&#95;minimal&#95;query&#95;and&#95;store</summary>

- selftest: false; roles: api; scenario tags: S-ALLOC-BASIC
- declared_native_seed: 626037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAW; source: /home/piyan/XS/workspace/output/task-000032/workspace/ut&#95;project/dut/LoadQueueRAW/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07855054805986583 | not recorded |
| call | passed | 0.0318599808961153 | not recorded |
| teardown | passed | 0.07952521299012005 | not recorded |

</details>

<a id="case-3"></a>

<details><summary>C3 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;data&#95;invalid&#95;load&#95;no&#95;rollback</summary>

- selftest: false; roles: api; scenario tags: S-DATA-INVALID
- declared_native_seed: 626037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAW; source: /home/piyan/XS/workspace/output/task-000032/workspace/ut&#95;project/dut/LoadQueueRAW/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.05749562196433544 | not recorded |
| call | passed | 0.03678111080080271 | not recorded |
| teardown | passed | 0.09249314991757274 | not recorded |

</details>

<a id="case-4"></a>

<details><summary>C4 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;mask&#95;disjoint&#95;store&#95;no&#95;rollback</summary>

- selftest: false; roles: api; scenario tags: S-MASK-DISJOINT
- declared_native_seed: 626037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAW; source: /home/piyan/XS/workspace/output/task-000032/workspace/ut&#95;project/dut/LoadQueueRAW/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.072126897983253 | not recorded |
| call | passed | 0.04552339995279908 | not recorded |
| teardown | passed | 0.08150164596736431 | not recorded |

</details>

<a id="case-5"></a>

<details><summary>C5 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;rollback&#95;none&#95;without&#95;allocated&#95;load</summary>

- selftest: false; roles: api; scenario tags: S-ROLLBACK-NONE
- declared_native_seed: 626037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAW; source: /home/piyan/XS/workspace/output/task-000032/workspace/ut&#95;project/dut/LoadQueueRAW/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.05731936008669436 | not recorded |
| call | passed | 0.048672351986169815 | not recorded |
| teardown | passed | 0.10468375496566296 | not recorded |

</details>

<a id="case-6"></a>

<details><summary>C6 · PASS · tests/test&#95;bundle&#95;mapping.py::test&#95;bundle&#95;binds&#95;every&#95;exported&#95;port&#95;once</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 626037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAW; source: /home/piyan/XS/workspace/output/task-000032/workspace/ut&#95;project/dut/LoadQueueRAW/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.05830388003960252 | not recorded |
| call | passed | 0.0028862638864666224 | not recorded |
| teardown | passed | 0.07554474705830216 | not recorded |

</details>

<a id="case-7"></a>

<details><summary>C7 · PASS · tests/test&#95;bundle&#95;mapping.py::test&#95;bundle&#95;claim&#95;catalog&#95;is&#95;unique&#95;and&#95;complete</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00019351206719875336 | not recorded |
| call | passed | 0.000543045112863183 | not recorded |
| teardown | passed | 0.00014103599824011326 | not recorded |

</details>

<a id="case-8"></a>

<details><summary>C8 · PASS · tests/test&#95;bundle&#95;mapping.py::test&#95;bundle&#95;driver&#95;ownership&#95;controls</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 626037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAW; source: /home/piyan/XS/workspace/output/task-000032/workspace/ut&#95;project/dut/LoadQueueRAW/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.05556828691624105 | not recorded |
| call | passed | 0.002674562158063054 | not recorded |
| teardown | passed | 0.07615018496289849 | not recorded |

</details>

<a id="case-9"></a>

<details><summary>C9 · PASS · tests/test&#95;bundle&#95;mapping.py::test&#95;bundle&#95;negative&#95;controls</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 626037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAW; source: /home/piyan/XS/workspace/output/task-000032/workspace/ut&#95;project/dut/LoadQueueRAW/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.054247688967734575 | not recorded |
| call | passed | 0.006818447960540652 | not recorded |
| teardown | passed | 0.07466955599375069 | not recorded |

</details>

<a id="case-10"></a>

<details><summary>C10 · PASS · tests/test&#95;coverage&#95;closure.py::test&#95;closure&#95;all&#95;slot&#95;selection&#95;groups&#91;asc&#93;</summary>

- selftest: false; roles: —; scenario tags: —
- declared_native_seed: 626037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAW; source: /home/piyan/XS/workspace/output/task-000032/workspace/ut&#95;project/dut/LoadQueueRAW/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.06322617083787918 | not recorded |
| call | passed | 0.25978970993310213 | not recorded |
| teardown | passed | 0.0829512719064951 | not recorded |

</details>

<a id="case-11"></a>

<details><summary>C11 · PASS · tests/test&#95;coverage&#95;closure.py::test&#95;closure&#95;all&#95;slot&#95;selection&#95;groups&#91;desc&#93;</summary>

- selftest: false; roles: —; scenario tags: —
- declared_native_seed: 626037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAW; source: /home/piyan/XS/workspace/output/task-000032/workspace/ut&#95;project/dut/LoadQueueRAW/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.06584902410395443 | not recorded |
| call | passed | 0.27335977903567255 | not recorded |
| teardown | passed | 0.08630629093386233 | not recorded |

</details>

<a id="case-12"></a>

<details><summary>C12 · PASS · tests/test&#95;coverage&#95;closure.py::test&#95;closure&#95;all&#95;slot&#95;selection&#95;groups&#91;interleaved&#93;</summary>

- selftest: false; roles: —; scenario tags: —
- declared_native_seed: 626037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAW; source: /home/piyan/XS/workspace/output/task-000032/workspace/ut&#95;project/dut/LoadQueueRAW/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.05941105308011174 | not recorded |
| call | passed | 0.2688983930274844 | not recorded |
| teardown | passed | 0.08127063699066639 | not recorded |

</details>

<a id="case-13"></a>

<details><summary>C13 · PASS · tests/test&#95;coverage&#95;closure.py::test&#95;closure&#95;lane&#95;slot&#95;write&#95;patterns</summary>

- selftest: false; roles: —; scenario tags: —
- declared_native_seed: 626037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAW; source: /home/piyan/XS/workspace/output/task-000032/workspace/ut&#95;project/dut/LoadQueueRAW/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.058356090914458036 | not recorded |
| call | passed | 1.0510453251190484 | not recorded |
| teardown | passed | 0.07899431604892015 | not recorded |

</details>

<a id="case-14"></a>

<details><summary>C14 · PASS · tests/test&#95;coverage&#95;closure.py::test&#95;closure&#95;refill&#95;and&#95;revoke&#95;sweep</summary>

- selftest: false; roles: —; scenario tags: —
- declared_native_seed: 626037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAW; source: /home/piyan/XS/workspace/output/task-000032/workspace/ut&#95;project/dut/LoadQueueRAW/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.059358321130275726 | not recorded |
| call | passed | 5.2460965409409255 | not recorded |
| teardown | passed | 0.09489367692731321 | not recorded |

</details>

<a id="case-15"></a>

<details><summary>C15 · PASS · tests/test&#95;coverage&#95;closure.py::test&#95;closure&#95;store&#95;paddr&#95;toggle</summary>

- selftest: false; roles: —; scenario tags: —
- declared_native_seed: 626037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAW; source: /home/piyan/XS/workspace/output/task-000032/workspace/ut&#95;project/dut/LoadQueueRAW/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.06770335510373116 | not recorded |
| call | passed | 0.08942491095513105 | not recorded |
| teardown | passed | 0.07929037208668888 | not recorded |

</details>

<a id="case-16"></a>

<details><summary>C16 · PASS · tests/test&#95;coverage&#95;closure.py::test&#95;closure&#95;winner&#95;slot&#95;sweep</summary>

- selftest: false; roles: —; scenario tags: —
- declared_native_seed: 626037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAW; source: /home/piyan/XS/workspace/output/task-000032/workspace/ut&#95;project/dut/LoadQueueRAW/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.05920788086950779 | not recorded |
| call | passed | 14.864532654872164 | not recorded |
| teardown | passed | 0.0969278640113771 | not recorded |

</details>

<a id="case-17"></a>

<details><summary>C17 · PASS · tests/test&#95;coverage&#95;definitions.py::test&#95;auxiliary&#95;group&#95;is&#95;isolated&#95;from&#95;formal&#95;capture</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00013763108290731907 | not recorded |
| call | passed | 0.008942261105403304 | not recorded |
| teardown | passed | 0.00014883093535900116 | not recorded |

</details>

<a id="case-18"></a>

<details><summary>C18 · PASS · tests/test&#95;coverage&#95;definitions.py::test&#95;coverage&#95;catalog&#95;matches&#95;specs&#95;and&#95;is&#95;consistent</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00026439991779625416 | not recorded |
| call | passed | 0.06748512014746666 | not recorded |
| teardown | passed | 0.00015331804752349854 | not recorded |

</details>

<a id="case-19"></a>

<details><summary>C19 · PASS · tests/test&#95;coverage&#95;definitions.py::test&#95;coverage&#95;goals&#95;weights&#95;ignore&#95;and&#95;cross&#95;scope</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00013754097744822502 | not recorded |
| call | passed | 0.008762650890275836 | not recorded |
| teardown | passed | 0.00015438906848430634 | not recorded |

</details>

<a id="case-20"></a>

<details><summary>C20 · PASS · tests/test&#95;coverage&#95;definitions.py::test&#95;na&#95;ignore&#95;and&#95;cross&#95;sampling&#95;without&#95;formal&#95;capture</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00012873508967459202 | not recorded |
| call | passed | 0.009854569099843502 | not recorded |
| teardown | passed | 0.0001715321559458971 | not recorded |

</details>

<a id="case-21"></a>

<details><summary>C21 · PASS · tests/test&#95;env&#95;fixture.py::test&#95;env&#95;aux&#95;coverage&#95;sampling&#95;isolated</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 626037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAW; source: /home/piyan/XS/workspace/output/task-000032/workspace/ut&#95;project/dut/LoadQueueRAW/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.06690240604802966 | not recorded |
| call | passed | 0.007919854018837214 | not recorded |
| teardown | passed | 0.07793874014168978 | not recorded |

</details>

<a id="case-22"></a>

<details><summary>C22 · PASS · tests/test&#95;env&#95;fixture.py::test&#95;env&#95;legal&#95;rollback&#95;sampling&#95;comparison&#95;and&#95;completion</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 626037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAW; source: /home/piyan/XS/workspace/output/task-000032/workspace/ut&#95;project/dut/LoadQueueRAW/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.059386336943134665 | not recorded |
| call | passed | 0.034360866993665695 | not recorded |
| teardown | passed | 1.0002632120158523 | not recorded |

</details>

<a id="case-23"></a>

<details><summary>C23 · PASS · tests/test&#95;env&#95;fixture.py::test&#95;env&#95;missing&#95;fields&#95;and&#95;unchecked&#95;obligation&#95;rejected</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 626037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAW; source: /home/piyan/XS/workspace/output/task-000032/workspace/ut&#95;project/dut/LoadQueueRAW/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07137895608320832 | not recorded |
| call | passed | 0.03618820500560105 | not recorded |
| teardown | passed | 0.09285103296861053 | not recorded |

</details>

<a id="case-24"></a>

<details><summary>C24 · PASS · tests/test&#95;env&#95;fixture.py::test&#95;env&#95;single&#95;error&#95;expected&#95;fields&#95;rejected</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 626037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAW; source: /home/piyan/XS/workspace/output/task-000032/workspace/ut&#95;project/dut/LoadQueueRAW/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07196175609715283 | not recorded |
| call | passed | 0.037606036057695746 | not recorded |
| teardown | passed | 0.09397394699044526 | not recorded |

</details>

<a id="case-25"></a>

<details><summary>C25 · PASS · tests/test&#95;native&#95;fixture.py::test&#95;native&#95;dut&#95;fixture&#95;type</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 626037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAW; source: /home/piyan/XS/workspace/output/task-000032/workspace/ut&#95;project/dut/LoadQueueRAW/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.055973086040467024 | not recorded |
| call | passed | 0.00028035882860422134 | not recorded |
| teardown | passed | 0.07766974112018943 | not recorded |

</details>

<a id="case-26"></a>

<details><summary>C26 · PASS · tests/test&#95;probe.py::test&#95;native&#95;dut&#95;fixture&#95;reset&#95;state</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 626037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAW; source: /home/piyan/XS/workspace/output/task-000032/workspace/ut&#95;project/dut/LoadQueueRAW/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.05659760604612529 | not recorded |
| call | passed | 0.0002911880146712065 | not recorded |
| teardown | passed | 0.07937750383280218 | not recorded |

</details>

<a id="case-27"></a>

<details><summary>C27 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;address&#95;mask&#95;age&#95;store&#95;selection</summary>

- selftest: false; roles: random; scenario tags: S-ADDR-ALIAS, S-ADDR-LINE, S-ADDR-MISMATCH, S-ADDR-WORD, S-DATA-VALID, S-MASK-DISJOINT, S-MASK-OVERLAP, S-ORDER-AGE, S-ORDER-FORMER, S-ORDER-TWO-PORT, S-ROLLBACK-FIELDS, S-TRAIN-SELECT
- declared_native_seed: 626037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAW; source: /home/piyan/XS/workspace/output/task-000032/workspace/ut&#95;project/dut/LoadQueueRAW/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.06107433815486729 | not recorded |
| call | passed | 0.21459723194129765 | not recorded |
| teardown | passed | 0.0830821068957448 | not recorded |

</details>

<a id="case-28"></a>

<details><summary>C28 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;packing&#95;and&#95;continuous&#95;store&#95;pipeline</summary>

- selftest: false; roles: random; scenario tags: S-ALLOC-PACK, S-PIPE-CONT, S-PIPE-TLBMISS, S-ROLLBACK-NONE
- declared_native_seed: 626037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAW; source: /home/piyan/XS/workspace/output/task-000032/workspace/ut&#95;project/dut/LoadQueueRAW/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.06053579016588628 | not recorded |
| call | passed | 0.06749879196286201 | not recorded |
| teardown | passed | 0.08417640603147447 | not recorded |

</details>

<a id="case-29"></a>

<details><summary>C29 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;addr&#95;alias</summary>

- selftest: false; roles: —; scenario tags: S-ADDR-ALIAS
- declared_native_seed: 626037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAW; source: /home/piyan/XS/workspace/output/task-000032/workspace/ut&#95;project/dut/LoadQueueRAW/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.06315254792571068 | not recorded |
| call | passed | 0.07505831005983055 | not recorded |
| teardown | passed | 0.09102702094241977 | not recorded |

</details>

<a id="case-30"></a>

<details><summary>C30 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;addr&#95;line</summary>

- selftest: false; roles: —; scenario tags: S-ADDR-LINE
- declared_native_seed: 626037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAW; source: /home/piyan/XS/workspace/output/task-000032/workspace/ut&#95;project/dut/LoadQueueRAW/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0619562731590122 | not recorded |
| call | passed | 0.07197702606208622 | not recorded |
| teardown | passed | 0.1033002370968461 | not recorded |

</details>

<a id="case-31"></a>

<details><summary>C31 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;addr&#95;word</summary>

- selftest: false; roles: —; scenario tags: S-ADDR-WORD
- declared_native_seed: 626037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAW; source: /home/piyan/XS/workspace/output/task-000032/workspace/ut&#95;project/dut/LoadQueueRAW/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.06187857617624104 | not recorded |
| call | passed | 0.07263182708993554 | not recorded |
| teardown | passed | 0.08316098689101636 | not recorded |

</details>

<a id="case-32"></a>

<details><summary>C32 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;alloc&#95;pack</summary>

- selftest: false; roles: —; scenario tags: S-ALLOC-PACK
- declared_native_seed: 626037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAW; source: /home/piyan/XS/workspace/output/task-000032/workspace/ut&#95;project/dut/LoadQueueRAW/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.06097744405269623 | not recorded |
| call | passed | 0.07540353992953897 | not recorded |
| teardown | passed | 0.07964828214608133 | not recorded |

</details>

<a id="case-33"></a>

<details><summary>C33 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;alloc&#95;redirect&#95;cancel</summary>

- selftest: false; roles: —; scenario tags: S-ALLOC-REDIRECT-CANCEL
- declared_native_seed: 626037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAW; source: /home/piyan/XS/workspace/output/task-000032/workspace/ut&#95;project/dut/LoadQueueRAW/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.061178517062217 | not recorded |
| call | passed | 0.06604075408540666 | not recorded |
| teardown | passed | 0.08283857489004731 | not recorded |

</details>

<a id="case-34"></a>

<details><summary>C34 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;alloc&#95;sq&#95;equal</summary>

- selftest: false; roles: —; scenario tags: S-ALLOC-SQ-EQUAL
- declared_native_seed: 626037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAW; source: /home/piyan/XS/workspace/output/task-000032/workspace/ut&#95;project/dut/LoadQueueRAW/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.05985829001292586 | not recorded |
| call | passed | 0.2995704330969602 | not recorded |
| teardown | passed | 0.08368298294954002 | not recorded |

</details>

<a id="case-35"></a>

<details><summary>C35 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;cap&#95;fill</summary>

- selftest: false; roles: —; scenario tags: S-CAP-FILL
- declared_native_seed: 626037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAW; source: /home/piyan/XS/workspace/output/task-000032/workspace/ut&#95;project/dut/LoadQueueRAW/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.06069235899485648 | not recorded |
| call | passed | 0.364534700056538 | not recorded |
| teardown | passed | 0.08855715207755566 | not recorded |

</details>

<a id="case-36"></a>

<details><summary>C36 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;cap&#95;overflow</summary>

- selftest: false; roles: —; scenario tags: S-CAP-OVERFLOW
- declared_native_seed: 626037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAW; source: /home/piyan/XS/workspace/output/task-000032/workspace/ut&#95;project/dut/LoadQueueRAW/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.061368615832179785 | not recorded |
| call | passed | 0.287416904931888 | not recorded |
| teardown | passed | 0.08390851807780564 | not recorded |

</details>

<a id="case-37"></a>

<details><summary>C37 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;data&#95;valid</summary>

- selftest: false; roles: —; scenario tags: S-DATA-VALID
- declared_native_seed: 626037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAW; source: /home/piyan/XS/workspace/output/task-000032/workspace/ut&#95;project/dut/LoadQueueRAW/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.08225523494184017 | not recorded |
| call | passed | 0.168290956877172 | not recorded |
| teardown | passed | 0.09909301111474633 | not recorded |

</details>

<a id="case-38"></a>

<details><summary>C38 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;drain&#95;combined</summary>

- selftest: false; roles: —; scenario tags: S-DRAIN-COMBINED
- declared_native_seed: 626037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAW; source: /home/piyan/XS/workspace/output/task-000032/workspace/ut&#95;project/dut/LoadQueueRAW/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.06033235415816307 | not recorded |
| call | passed | 0.3350466461852193 | not recorded |
| teardown | passed | 0.08158729691058397 | not recorded |

</details>

<a id="case-39"></a>

<details><summary>C39 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;drain&#95;ptr</summary>

- selftest: false; roles: —; scenario tags: S-DRAIN-PTR
- declared_native_seed: 626037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAW; source: /home/piyan/XS/workspace/output/task-000032/workspace/ut&#95;project/dut/LoadQueueRAW/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.05965659604407847 | not recorded |
| call | passed | 0.5197830360848457 | not recorded |
| teardown | passed | 0.0797371028456837 | not recorded |

</details>

<a id="case-40"></a>

<details><summary>C40 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;idle&#95;quiet</summary>

- selftest: false; roles: —; scenario tags: S-IDLE-QUIET
- declared_native_seed: 626037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAW; source: /home/piyan/XS/workspace/output/task-000032/workspace/ut&#95;project/dut/LoadQueueRAW/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.06083077797666192 | not recorded |
| call | passed | 0.07545286999084055 | not recorded |
| teardown | passed | 0.08256784011609852 | not recorded |

</details>

<a id="case-41"></a>

<details><summary>C41 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;mask&#95;overlap</summary>

- selftest: false; roles: —; scenario tags: S-MASK-OVERLAP
- declared_native_seed: 626037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAW; source: /home/piyan/XS/workspace/output/task-000032/workspace/ut&#95;project/dut/LoadQueueRAW/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.06168412696570158 | not recorded |
| call | passed | 0.40770938294008374 | not recorded |
| teardown | passed | 1.0673758469056338 | not recorded |

</details>

<a id="case-42"></a>

<details><summary>C42 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;order&#95;age</summary>

- selftest: false; roles: —; scenario tags: S-ORDER-AGE
- declared_native_seed: 626037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAW; source: /home/piyan/XS/workspace/output/task-000032/workspace/ut&#95;project/dut/LoadQueueRAW/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.06843379396013916 | not recorded |
| call | passed | 0.14141300087794662 | not recorded |
| teardown | passed | 0.09354227501899004 | not recorded |

</details>

<a id="case-43"></a>

<details><summary>C43 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;order&#95;former</summary>

- selftest: false; roles: —; scenario tags: S-ORDER-FORMER
- declared_native_seed: 626037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAW; source: /home/piyan/XS/workspace/output/task-000032/workspace/ut&#95;project/dut/LoadQueueRAW/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.060072717955335975 | not recorded |
| call | passed | 0.13137969793751836 | not recorded |
| teardown | passed | 0.09129238803870976 | not recorded |

</details>

<a id="case-44"></a>

<details><summary>C44 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;order&#95;two&#95;port</summary>

- selftest: false; roles: —; scenario tags: S-ORDER-TWO-PORT
- declared_native_seed: 626037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAW; source: /home/piyan/XS/workspace/output/task-000032/workspace/ut&#95;project/dut/LoadQueueRAW/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07971023581922054 | not recorded |
| call | passed | 0.1284370010253042 | not recorded |
| teardown | passed | 0.09802908403798938 | not recorded |

</details>

<a id="case-45"></a>

<details><summary>C45 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;perf&#95;event</summary>

- selftest: false; roles: —; scenario tags: S-PERF-EVENT
- declared_native_seed: 626037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAW; source: /home/piyan/XS/workspace/output/task-000032/workspace/ut&#95;project/dut/LoadQueueRAW/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.06022860202938318 | not recorded |
| call | passed | 0.1127810871694237 | not recorded |
| teardown | passed | 1.0854315389879048 | not recorded |

</details>

<a id="case-46"></a>

<details><summary>C46 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;pipe&#95;cont</summary>

- selftest: false; roles: —; scenario tags: S-PIPE-CONT
- declared_native_seed: 626037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAW; source: /home/piyan/XS/workspace/output/task-000032/workspace/ut&#95;project/dut/LoadQueueRAW/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07426347397267818 | not recorded |
| call | passed | 0.08502865605987608 | not recorded |
| teardown | passed | 0.09247944480739534 | not recorded |

</details>

<a id="case-47"></a>

<details><summary>C47 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;pipe&#95;phase</summary>

- selftest: false; roles: —; scenario tags: S-PIPE-PHASE
- declared_native_seed: 626037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAW; source: /home/piyan/XS/workspace/output/task-000032/workspace/ut&#95;project/dut/LoadQueueRAW/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07533098012208939 | not recorded |
| call | passed | 0.12256126408465207 | not recorded |
| teardown | passed | 0.09786815918050706 | not recorded |

</details>

<a id="case-48"></a>

<details><summary>C48 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;pipe&#95;tlbmiss</summary>

- selftest: false; roles: —; scenario tags: S-PIPE-TLBMISS
- declared_native_seed: 626037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAW; source: /home/piyan/XS/workspace/output/task-000032/workspace/ut&#95;project/dut/LoadQueueRAW/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.059524811105802655 | not recorded |
| call | passed | 0.07192303100600839 | not recorded |
| teardown | passed | 0.08054310106672347 | not recorded |

</details>

<a id="case-49"></a>

<details><summary>C49 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;redirect&#95;query</summary>

- selftest: false; roles: —; scenario tags: S-REDIRECT-QUERY
- declared_native_seed: 626037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAW; source: /home/piyan/XS/workspace/output/task-000032/workspace/ut&#95;project/dut/LoadQueueRAW/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.05931610311381519 | not recorded |
| call | passed | 0.4258081659208983 | not recorded |
| teardown | passed | 0.0999820800498128 | not recorded |

</details>

<a id="case-50"></a>

<details><summary>C50 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;redirect&#95;window</summary>

- selftest: false; roles: —; scenario tags: S-REDIRECT-WINDOW
- declared_native_seed: 626037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAW; source: /home/piyan/XS/workspace/output/task-000032/workspace/ut&#95;project/dut/LoadQueueRAW/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07255025091581047 | not recorded |
| call | passed | 0.5366123269777745 | not recorded |
| teardown | passed | 0.09183893306180835 | not recorded |

</details>

<a id="case-51"></a>

<details><summary>C51 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;reset&#95;recovery</summary>

- selftest: false; roles: —; scenario tags: S-RESET-RECOVERY
- declared_native_seed: 626037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAW; source: /home/piyan/XS/workspace/output/task-000032/workspace/ut&#95;project/dut/LoadQueueRAW/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0597396797966212 | not recorded |
| call | passed | 0.09760371618904173 | not recorded |
| teardown | passed | 0.09319911617785692 | not recorded |

</details>

<a id="case-52"></a>

<details><summary>C52 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;revoke&#95;history</summary>

- selftest: false; roles: —; scenario tags: S-REVOKE-HISTORY
- declared_native_seed: 626037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAW; source: /home/piyan/XS/workspace/output/task-000032/workspace/ut&#95;project/dut/LoadQueueRAW/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.06723022810183465 | not recorded |
| call | passed | 0.6015636448282748 | not recorded |
| teardown | passed | 0.09215610497631133 | not recorded |

</details>

<a id="case-53"></a>

<details><summary>C53 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;rollback&#95;fields</summary>

- selftest: false; roles: —; scenario tags: S-ROLLBACK-FIELDS
- declared_native_seed: 626037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAW; source: /home/piyan/XS/workspace/output/task-000032/workspace/ut&#95;project/dut/LoadQueueRAW/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.06103718397207558 | not recorded |
| call | passed | 0.06363083701580763 | not recorded |
| teardown | passed | 0.08025014610029757 | not recorded |

</details>

<a id="case-54"></a>

<details><summary>C54 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;train&#95;idle</summary>

- selftest: false; roles: —; scenario tags: S-TRAIN-IDLE
- declared_native_seed: 626037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAW; source: /home/piyan/XS/workspace/output/task-000032/workspace/ut&#95;project/dut/LoadQueueRAW/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.06118656788021326 | not recorded |
| call | passed | 0.06193556101061404 | not recorded |
| teardown | passed | 0.0814622831530869 | not recorded |

</details>

<a id="case-55"></a>

<details><summary>C55 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;train&#95;select</summary>

- selftest: false; roles: —; scenario tags: S-TRAIN-SELECT
- declared_native_seed: 626037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAW; source: /home/piyan/XS/workspace/output/task-000032/workspace/ut&#95;project/dut/LoadQueueRAW/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.059772794833406806 | not recorded |
| call | passed | 0.12059133592993021 | not recorded |
| teardown | passed | 0.08130162791348994 | not recorded |

</details>

<a id="case-56"></a>

<details><summary>C56 · PASS · tests/test&#95;static&#95;candidates.py::test&#95;static&#95;freelist&#95;recovery&#95;observation</summary>

- selftest: false; roles: —; scenario tags: —
- declared_native_seed: 626037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAW; source: /home/piyan/XS/workspace/output/task-000032/workspace/ut&#95;project/dut/LoadQueueRAW/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.062297597993165255 | not recorded |
| call | passed | 0.3510983909945935 | not recorded |
| teardown | passed | 0.08151157107204199 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 150/150; truncated at capture: false): FREELIST&#95;LQ&#95;SERIES &#91;(0, 1), (2, 1), (4, 1), (6, 0), (8, 0), (10, 0), (12, 0), (14, 0), (16, 0), (18, 0), (20, 0), (22, 0), (24, 0), (26, 0), (28, 0)&#93;<br>

</details>

<a id="case-57"></a>

<details><summary>C57 · PASS · tests/test&#95;static&#95;candidates.py::test&#95;static&#95;revoke&#95;inflight&#95;observation</summary>

- selftest: false; roles: —; scenario tags: —
- declared_native_seed: 626037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAW; source: /home/piyan/XS/workspace/output/task-000032/workspace/ut&#95;project/dut/LoadQueueRAW/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.06379107013344765 | not recorded |
| call | passed | 0.1579923927783966 | not recorded |
| teardown | passed | 0.08422414097003639 | not recorded |

</details>

<a id="case-58"></a>

<details><summary>C58 · PASS · tests/test&#95;transaction&#95;api.py::test&#95;api&#95;bounded&#95;response&#95;and&#95;input&#95;validation</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 626037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAW; source: /home/piyan/XS/workspace/output/task-000032/workspace/ut&#95;project/dut/LoadQueueRAW/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0589538780041039 | not recorded |
| call | passed | 0.0205394618678838 | not recorded |
| teardown | passed | 0.08630623109638691 | not recorded |

</details>

<a id="case-59"></a>

<details><summary>C59 · PASS · tests/test&#95;transaction&#95;api.py::test&#95;api&#95;emission&#95;acceptance&#95;response&#95;completion</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 626037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAW; source: /home/piyan/XS/workspace/output/task-000032/workspace/ut&#95;project/dut/LoadQueueRAW/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.05987392691895366 | not recorded |
| call | passed | 0.0317990961484611 | not recorded |
| teardown | passed | 0.07753933197818696 | not recorded |

</details>

<a id="case-60"></a>

<details><summary>C60 · PASS · tests/test&#95;transaction&#95;api.py::test&#95;bundle&#95;drive&#95;rejects&#95;missing&#95;unknown&#95;and&#95;out&#95;of&#95;range</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 626037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAW; source: /home/piyan/XS/workspace/output/task-000032/workspace/ut&#95;project/dut/LoadQueueRAW/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7dbfa68e6a0df7ac1bbac454f04b70a5bb7f9c6663b5f26e49a928f028c98199

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.055693514877930284 | not recorded |
| call | passed | 0.002825734205543995 | not recorded |
| teardown | passed | 0.07853747997432947 | not recorded |

</details>

<a id="case-61"></a>

<details><summary>C61 · PASS · tests/test&#95;transaction&#95;api.py::test&#95;expectations&#95;are&#95;input&#95;derived&#95;and&#95;discriminating</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00031349295750260353 | not recorded |
| call | passed | 0.00024034222587943077 | not recorded |
| teardown | passed | 0.00011109188199043274 | not recorded |

</details>

<a id="case-62"></a>

<details><summary>C62 · PASS · tests/test&#95;transaction&#95;api.py::test&#95;transaction&#95;validation&#95;legal&#95;domain&#95;and&#95;missing&#95;unknown&#95;fields</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00028769392520189285 | not recorded |
| call | passed | 0.0009932809043675661 | not recorded |
| teardown | passed | 0.00011587701737880707 | not recorded |

</details>

### Run provenance and original artifacts

- Recorded runtime: python: /home/piyan/.venvs/ucagent/bin/python; toffee&#95;module: /home/piyan/.venvs/ucagent/lib/python3.12/site-packages/toffee/&#95;&#95;init&#95;&#95;.py; toffee&#95;version: 2.4.1; xcomm&#95;version: 2.1.0
- Recorded selection: keyword: ; markers: ; targets: tests
- Recorded exit code: 0 (not a hardware verdict)
- Source-map identity: files: 67; sha256: 41f0c0887d78949c416ab11abac9bda7fe40c8bc6db44e55ee6e2145f756b9a7
- Receipt signature: 393b070c75e0a9447d7479f1b33b035360c72ae25d2557f5364b208583c53ab5

The receipt and manifest retain source hashes and build identities. Equal requested or declared seeds do not establish identical native stimulus across versions.

- [results/20261226T013036Z-c7621bd9/cases.json](../results/20261226T013036Z-c7621bd9/cases.json)
- [results/20261226T013036Z-c7621bd9/junit.xml](../results/20261226T013036Z-c7621bd9/junit.xml)
- [results/20261226T013036Z-c7621bd9/manifest.json](../results/20261226T013036Z-c7621bd9/manifest.json)
- [results/20261226T013036Z-c7621bd9/receipt.json](../results/20261226T013036Z-c7621bd9/receipt.json)
- [results/20261226T013036Z-c7621bd9/stderr.log](../results/20261226T013036Z-c7621bd9/stderr.log)
- [results/20261226T013036Z-c7621bd9/stdout.log](../results/20261226T013036Z-c7621bd9/stdout.log)

<!-- toffee-ut-summary:end -->
