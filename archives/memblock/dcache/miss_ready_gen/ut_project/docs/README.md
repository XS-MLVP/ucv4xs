
# Verification report

## 当前结论与交付范围

本任务在 full configured scope 下交付 MissReadyGen 的 Toffee UT 验证结果。当前有效完整运行为 `results/20261225T114748Z-265952e2`（`full_selection=true`，requested seed=1）：逐例原始判定、计数与覆盖数据由下方生成区及 `delivery-summary.json` 给出（均由 `UTProject(action="summary")` 生成，非手写）；本轮无 FAIL/ERROR/UNCERTAIN，也无设施自检失败节点。由于输入盘点为 `document_mode=derive`、启动时未提供独立设计/接口文档，交付状态保持 INCOMPLETE：全部功能要求 MRG-FP-001..005 为 `inferred`，MRG-CONFIG 为 `open`，取得独立依据前不宣称硬件验收通过或 RTL 根因确认。

本轮失败节点为零，故不创建 `bugs/open/` CASE 目录，也不预建 `reproduce.md`/`fix.md`。静态候选 S-FIELD-ASYM、S-TYPE-WIDTH、S-CONFIG-PORT 保持 `unconfirmed`，见 `reviews/MissReadyGen-static-review.md`。

## 已知缺口与未证明范围

- 静态/配置 gap：`S-FIELD-UNEXPORTED`（缺 `class MissReq` 定义与 owner 确认，未导出字段在本层端口不可观察）、`S-CONFIG-EXPORTED-4CH`（缺独立配置参数 `MissReqPortCount`、`LduCnt`、`StaCnt`、`StorePrefetchL1Enabled` 与通道绑定确认）；均保持 deferred/gap，不纳入动态 PASS。
- 出域（out-of-domain）：`S-DOMAIN-PHYSICAL`（物理延时/X-Z/亚稳态由门级/时序或形式验证承接）、`S-DOMAIN-UPSTREAM-PROTOCOL`（上游 valid 保持/命令编码/字段互斥等协议合法性由上游生产者、MissQueue/顶层验证承接）。
- 要求依据：MRG-FP-001..005 全部为 `inferred`，MRG-CONFIG 为 `open`；active 场景均由真实 `DUTMissReadyGen` 用例执行并比较，但 inferred 依据不能升级为独立正确性证明。
- 覆盖：功能覆盖目标已要求并在生成区判定达标（`functional-coverage.json`，见生成区 `Functional coverage target met` 与覆盖工件链接）；原生覆盖已要求、已采集并完成审阅（line 零点仅生成 wrapper 清理 DPI finish hook `MissReadyGen_top.sv:273-274`，已 justified；toggle 已采集；branch 未采集，详见生成区表与 `reviews/MissReadyGen-stage-evidence.md`）。
- 设施状态：环境与检查器自检节点全部通过（见生成区 selftest 行），`env.finish` 完成义务、唯一驱动 owner 与追溯账目已检查，无设施首错；`declared_native_seed=1` 与请求值一致，但 receipt 本身不独立证明原生 argv 种子生效。
- 下一步与残余责任：请设计 owner/上游类型 owner 提供独立接口与 `class MissReq` 定义，以确认 MRG-FP-001..005 并关闭 S-FIELD-UNEXPORTED、S-FIELD-ASYM、S-TYPE-WIDTH；请设计 owner/父层提供基线配置参数与通道绑定，以关闭 MRG-CONFIG、S-CONFIG-EXPORTED-4CH、S-CONFIG-PORT。取得依据前当前功能运行结果可复核，但不得宣称完整 DUT 硬件通过。



<!-- toffee-ut-summary:start -->

## ToffeeUT result

**Delivery status: INCOMPLETE**

- Run: [results/20261225T114748Z-265952e2](../results/20261225T114748Z-265952e2)
- Full selection: true; requested seed: 1
- Full machine evidence: [delivery-summary.json](delivery-summary.json)

Counts are exact pytest nodeids. Non-selftest means functional-candidate selection, not proof of implementation or checking. Exit code 0 and coverage hits are not hardware PASS.

| Case population | Total | Raw outcomes |
|---|---:|---|
| all | 29 | PASS: 29 |
| functional | 24 | PASS: 24 |
| selftest | 5 | PASS: 5 |

### Scope and evidence gaps

- Unconfirmed requirements: MRG-FP-001, MRG-FP-002, MRG-FP-003, MRG-FP-004, MRG-FP-005, MRG-CONFIG
- Scope exclusions: S-FIELD-UNEXPORTED, S-DOMAIN-PHYSICAL, S-CONFIG-EXPORTED-4CH, S-DOMAIN-UPSTREAM-PROTOCOL, static:S-FIELD-ASYM, static:S-TYPE-WIDTH, static:S-CONFIG-PORT
- Static candidates: id: S-FIELD-ASYM; source: MissReadyGen/MissReadyGen.sv; status: unconfirmed, id: S-TYPE-WIDTH; source: MissReadyGen/DCacheWrapper.scala; status: unconfirmed, id: S-CONFIG-PORT; source: MissReadyGen/DCacheWrapper.scala; status: unconfirmed

Functional coverage target met: true. Native coverage required: true; review state: complete.

| Native metric | Collection | Hit / found | Zero points | Raw | Effective | Justified | Optional gaps | Target |
|---|---|---:|---:|---:|---:|---:|---:|---|
| line | collected | 3 / 5 | 2 | 60.00% | 100.00% | 2 | 0 | 99% (met) |
| branch | not&#95;collected | 0 / 0 | 0 | — | — | 0 | 0 | — |
| toggle | collected | 3512 / 3512 | 0 | 100.00% | 100.00% | 0 | 0 | 90% (met) |

Coverage artifacts: [/home/piyan/XS/workspace/output/task-000002/workspace/ut&#95;project/results/20261225T114748Z-265952e2/functional-coverage.json](../results/20261225T114748Z-265952e2/functional-coverage.json); [/home/piyan/XS/workspace/output/task-000002/workspace/ut&#95;project/results/20261225T114748Z-265952e2/coverage.html](../results/20261225T114748Z-265952e2/coverage.html); [/home/piyan/XS/workspace/output/task-000002/workspace/ut&#95;project/results/20261225T114748Z-265952e2/native/97fc0a052ce21f29b261e861baf2d03682ed40c8ee0e9c518bd44527a051de3d/coverage.dat](../results/20261225T114748Z-265952e2/native/97fc0a052ce21f29b261e861baf2d03682ed40c8ee0e9c518bd44527a051de3d/coverage.dat)

### Scenario-to-case traceability

Each row is a planned contract. Matches are non-selftest cases with a tagged, passed/failed call phase, not proof of native execution or field checking. Raw outcomes are not requirement verdicts; rows can share nodeids.

Maintained contracts: [design](spec/design/MissReadyGen.md); [verification](spec/verification/MissReadyGen.md); [manual reviews](reviews).

| Scenario | Requirement / basis | Source | Scope / reason | Call-phase cases | Raw outcomes |
|---|---|---|---|---|---|
| S-COMB-CHANGE | MRG-FP-005 / inferred | [MissReadyGen/design&#95;&#95;functional-points-miss-ready-gen.md&#35;MRG-FP-005; MissReadyGen/MissReadyGen.sv:131-193](../../MissReadyGen/design__functional-points-miss-ready-gen.md#MRG-FP-005%3B%20MissReadyGen%2FMissReadyGen.sv%3A131-193) | active | [C1](#case-1), [C19](#case-19) | PASS: 2 |
| S-COMB-HOLD | MRG-FP-005 / inferred | [MissReadyGen/design&#95;&#95;functional-points-miss-ready-gen.md&#35;MRG-FP-005; MissReadyGen/MissReadyGen.sv:131-193](../../MissReadyGen/design__functional-points-miss-ready-gen.md#MRG-FP-005%3B%20MissReadyGen%2FMissReadyGen.sv%3A131-193) | active | [C2](#case-2) | PASS: 1 |
| S-CONFIG-EXPORTED-4CH | MRG-CONFIG / open | [MissReadyGen/DCacheWrapper.scala:969-988,1577-1593](../../MissReadyGen/DCacheWrapper.scala%3A969-988%2C1577-1593) | deferred / 缺独立配置参数定义与通道绑定确认（MissReqPortCount、LduCnt、StaCnt、StorePrefetchL1Enabled），当前只能静态确认导出 4 通道结构，完整配置语义保持未证明。 | No matching call-phase candidates recorded | — |
| S-DOMAIN-PHYSICAL | MRG-FP-005 / inferred | [MissReadyGen/design&#95;&#95;functional-points-miss-ready-gen.md&#35;MRG-FP-005; MissReadyGen/MissReadyGen.sv:131-193](../../MissReadyGen/design__functional-points-miss-ready-gen.md#MRG-FP-005%3B%20MissReadyGen%2FMissReadyGen.sv%3A131-193) | out-of-domain / RTL 功能验证域不含物理延时、毛刺与 X/Z；本 DUT 无时钟/复位/内部状态，相关属性须由时序/门级或形式验证承接，不能计入本层动态场景。 | No matching call-phase candidates recorded | — |
| S-DOMAIN-UPSTREAM-PROTOCOL | MRG-FP-001 / inferred | [MissReadyGen/design&#95;&#95;functional-points-miss-ready-gen.md&#35;MRG-FP-001; MissReadyGen/MissReadyGen.sv:135-193](../../MissReadyGen/design__functional-points-miss-ready-gen.md#MRG-FP-001%3B%20MissReadyGen%2FMissReadyGen.sv%3A135-193) | out-of-domain / valid 保持、命令编码与字段互斥等上游协议合法性未提供独立合同且 DUT 不实现检查；由上游生产者/MissQueue/顶层验证承接，本层仅验证端口直通。 | No matching call-phase candidates recorded | — |
| S-FIELD-ASYMMETRY | MRG-FP-004 / inferred | [MissReadyGen/design&#95;&#95;functional-points-miss-ready-gen.md&#35;MRG-FP-004; MissReadyGen/MissReadyGen.sv:4-128](../../MissReadyGen/design__functional-points-miss-ready-gen.md#MRG-FP-004%3B%20MissReadyGen%2FMissReadyGen.sv%3A4-128) | active | [C3](#case-3), [C20](#case-20) | PASS: 2 |
| S-FIELD-CH0-SHAPES | MRG-FP-004 / inferred | [MissReadyGen/design&#95;&#95;functional-points-miss-ready-gen.md&#35;MRG-FP-004; MissReadyGen/MissReadyGen.sv:4-128](../../MissReadyGen/design__functional-points-miss-ready-gen.md#MRG-FP-004%3B%20MissReadyGen%2FMissReadyGen.sv%3A4-128) | active | [C4](#case-4), [C21](#case-21) | PASS: 2 |
| S-FIELD-CH1-SHAPES | MRG-FP-004 / inferred | [MissReadyGen/design&#95;&#95;functional-points-miss-ready-gen.md&#35;MRG-FP-004; MissReadyGen/MissReadyGen.sv:4-128](../../MissReadyGen/design__functional-points-miss-ready-gen.md#MRG-FP-004%3B%20MissReadyGen%2FMissReadyGen.sv%3A4-128) | active | [C5](#case-5), [C22](#case-22) | PASS: 2 |
| S-FIELD-CH2-SHAPES | MRG-FP-004 / inferred | [MissReadyGen/design&#95;&#95;functional-points-miss-ready-gen.md&#35;MRG-FP-004; MissReadyGen/MissReadyGen.sv:4-128](../../MissReadyGen/design__functional-points-miss-ready-gen.md#MRG-FP-004%3B%20MissReadyGen%2FMissReadyGen.sv%3A4-128) | active | [C6](#case-6), [C23](#case-23) | PASS: 2 |
| S-FIELD-CH3-SHAPES | MRG-FP-004 / inferred | [MissReadyGen/design&#95;&#95;functional-points-miss-ready-gen.md&#35;MRG-FP-004; MissReadyGen/MissReadyGen.sv:4-128](../../MissReadyGen/design__functional-points-miss-ready-gen.md#MRG-FP-004%3B%20MissReadyGen%2FMissReadyGen.sv%3A4-128) | active | [C7](#case-7), [C24](#case-24) | PASS: 2 |
| S-FIELD-UNEXPORTED | MRG-FP-004 / inferred | [MissReadyGen/design&#95;&#95;functional-points-miss-ready-gen.md&#35;MRG-FP-004; MissReadyGen/MissReadyGen.sv:4-128](../../MissReadyGen/design__functional-points-miss-ready-gen.md#MRG-FP-004%3B%20MissReadyGen%2FMissReadyGen.sv%3A4-128) | deferred / 缺少 class MissReq 定义与 owner 确认，无法判断未导出字段及内部语义宽度；本层端口不可观察这些字段，需提供类型定义或确认后由父层承接或补充接口。 | No matching call-phase candidates recorded | — |
| S-INDEP-DISTINGUISH | MRG-FP-003 / inferred | [MissReadyGen/design&#95;&#95;functional-points-miss-ready-gen.md&#35;MRG-FP-003](../../MissReadyGen/design__functional-points-miss-ready-gen.md#MRG-FP-003) | active | [C8](#case-8), [C25](#case-25) | PASS: 2 |
| S-INDEP-MULTI | MRG-FP-003 / inferred | [MissReadyGen/design&#95;&#95;functional-points-miss-ready-gen.md&#35;MRG-FP-003](../../MissReadyGen/design__functional-points-miss-ready-gen.md#MRG-FP-003) | active | [C9](#case-9), [C26](#case-26) | PASS: 2 |
| S-INDEP-SINGLE | MRG-FP-003 / inferred | [MissReadyGen/design&#95;&#95;functional-points-miss-ready-gen.md&#35;MRG-FP-003](../../MissReadyGen/design__functional-points-miss-ready-gen.md#MRG-FP-003) | active | [C10](#case-10), [C27](#case-27) | PASS: 2 |
| S-PASS-NO-READY-GATING | MRG-FP-001 / inferred | [MissReadyGen/design&#95;&#95;functional-points-miss-ready-gen.md&#35;MRG-FP-001; MissReadyGen/MissReadyGen.sv:135-193](../../MissReadyGen/design__functional-points-miss-ready-gen.md#MRG-FP-001%3B%20MissReadyGen%2FMissReadyGen.sv%3A135-193) | active | [C11](#case-11), [C28](#case-28) | PASS: 2 |
| S-PASS-VALID-PAYLOAD | MRG-FP-001 / inferred | [MissReadyGen/design&#95;&#95;functional-points-miss-ready-gen.md&#35;MRG-FP-001; MissReadyGen/MissReadyGen.sv:135-193](../../MissReadyGen/design__functional-points-miss-ready-gen.md#MRG-FP-001%3B%20MissReadyGen%2FMissReadyGen.sv%3A135-193) | active | [C12](#case-12), [C29](#case-29) | PASS: 2 |
| S-READY-BITMAP | MRG-FP-002 / inferred | [MissReadyGen/design&#95;&#95;functional-points-miss-ready-gen.md&#35;MRG-FP-002; MissReadyGen/MissReadyGen.sv:131-134](../../MissReadyGen/design__functional-points-miss-ready-gen.md#MRG-FP-002%3B%20MissReadyGen%2FMissReadyGen.sv%3A131-134) | active | [C13](#case-13) | PASS: 1 |

### Bug / issue records

Failed case count: 0. Current-run issue record count: 0. Independent root-cause count: not established. Each current failure needs its own CASE report.

### Detailed cases

Look up the exact nodeid in [cases.json](../results/20261225T114748Z-265952e2/cases.json) for full phase fields, capture text and truncation counts. Scenario tags refer to the planned contracts above. Implementation status, accepted stimulus, actual comparisons and per-UID completion are not established by this run receipt. Captured messages are not parsed into comparisons, completion or effective seed evidence. Waveform links do not prove analysis or continued file availability.

<a id="case-1"></a>

<details><summary>C1 · PASS · tests/test&#95;basic&#95;api.py::test&#95;api&#95;comb&#95;change</summary>

- selftest: false; roles: api; scenario tags: S-COMB-CHANGE
- declared_native_seed: 1; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissReadyGen; source: /home/piyan/XS/workspace/output/task-000002/workspace/ut&#95;project/dut/MissReadyGen/&#95;&#95;init&#95;&#95;.py; matching build IDs: 97fc0a052ce21f29b261e861baf2d03682ed40c8ee0e9c518bd44527a051de3d
- Waveform: [results/20261225T114748Z-265952e2/waveforms/main/dut-12.fst](../results/20261225T114748Z-265952e2/waveforms/main/dut-12.fst); DUT: class: DUTMissReadyGen; source: /home/piyan/XS/workspace/output/task-000002/workspace/ut&#95;project/dut/MissReadyGen/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01878985995426774 | not recorded |
| call | passed | 0.03547406103461981 | not recorded |
| teardown | passed | 0.03328127390705049 | not recorded |

</details>

<a id="case-2"></a>

<details><summary>C2 · PASS · tests/test&#95;basic&#95;api.py::test&#95;api&#95;comb&#95;hold</summary>

- selftest: false; roles: api; scenario tags: S-COMB-HOLD
- declared_native_seed: 1; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissReadyGen; source: /home/piyan/XS/workspace/output/task-000002/workspace/ut&#95;project/dut/MissReadyGen/&#95;&#95;init&#95;&#95;.py; matching build IDs: 97fc0a052ce21f29b261e861baf2d03682ed40c8ee0e9c518bd44527a051de3d
- Waveform: [results/20261225T114748Z-265952e2/waveforms/main/dut-11.fst](../results/20261225T114748Z-265952e2/waveforms/main/dut-11.fst); DUT: class: DUTMissReadyGen; source: /home/piyan/XS/workspace/output/task-000002/workspace/ut&#95;project/dut/MissReadyGen/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.018933194922283292 | not recorded |
| call | passed | 0.050528584979474545 | not recorded |
| teardown | passed | 0.03377441898919642 | not recorded |

</details>

<a id="case-3"></a>

<details><summary>C3 · PASS · tests/test&#95;basic&#95;api.py::test&#95;api&#95;field&#95;asymmetry</summary>

- selftest: false; roles: api; scenario tags: S-FIELD-ASYMMETRY
- declared_native_seed: 1; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissReadyGen; source: /home/piyan/XS/workspace/output/task-000002/workspace/ut&#95;project/dut/MissReadyGen/&#95;&#95;init&#95;&#95;.py; matching build IDs: 97fc0a052ce21f29b261e861baf2d03682ed40c8ee0e9c518bd44527a051de3d
- Waveform: [results/20261225T114748Z-265952e2/waveforms/main/dut-10.fst](../results/20261225T114748Z-265952e2/waveforms/main/dut-10.fst); DUT: class: DUTMissReadyGen; source: /home/piyan/XS/workspace/output/task-000002/workspace/ut&#95;project/dut/MissReadyGen/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.018886665115132928 | not recorded |
| call | passed | 0.006046856986358762 | not recorded |
| teardown | passed | 0.03323467215523124 | not recorded |

</details>

<a id="case-4"></a>

<details><summary>C4 · PASS · tests/test&#95;basic&#95;api.py::test&#95;api&#95;field&#95;ch0&#95;shapes</summary>

- selftest: false; roles: api; scenario tags: S-FIELD-CH0-SHAPES
- declared_native_seed: 1; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissReadyGen; source: /home/piyan/XS/workspace/output/task-000002/workspace/ut&#95;project/dut/MissReadyGen/&#95;&#95;init&#95;&#95;.py; matching build IDs: 97fc0a052ce21f29b261e861baf2d03682ed40c8ee0e9c518bd44527a051de3d
- Waveform: [results/20261225T114748Z-265952e2/waveforms/main/dut-6.fst](../results/20261225T114748Z-265952e2/waveforms/main/dut-6.fst); DUT: class: DUTMissReadyGen; source: /home/piyan/XS/workspace/output/task-000002/workspace/ut&#95;project/dut/MissReadyGen/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01882678596302867 | not recorded |
| call | passed | 5.017590158153325 | not recorded |
| teardown | passed | 0.03531000204384327 | not recorded |

</details>

<a id="case-5"></a>

<details><summary>C5 · PASS · tests/test&#95;basic&#95;api.py::test&#95;api&#95;field&#95;ch1&#95;shapes</summary>

- selftest: false; roles: api; scenario tags: S-FIELD-CH1-SHAPES
- declared_native_seed: 1; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissReadyGen; source: /home/piyan/XS/workspace/output/task-000002/workspace/ut&#95;project/dut/MissReadyGen/&#95;&#95;init&#95;&#95;.py; matching build IDs: 97fc0a052ce21f29b261e861baf2d03682ed40c8ee0e9c518bd44527a051de3d
- Waveform: [results/20261225T114748Z-265952e2/waveforms/main/dut-7.fst](../results/20261225T114748Z-265952e2/waveforms/main/dut-7.fst); DUT: class: DUTMissReadyGen; source: /home/piyan/XS/workspace/output/task-000002/workspace/ut&#95;project/dut/MissReadyGen/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.018675242085009813 | not recorded |
| call | passed | 0.7684598609339446 | not recorded |
| teardown | passed | 0.045786631060764194 | not recorded |

</details>

<a id="case-6"></a>

<details><summary>C6 · PASS · tests/test&#95;basic&#95;api.py::test&#95;api&#95;field&#95;ch2&#95;shapes</summary>

- selftest: false; roles: api; scenario tags: S-FIELD-CH2-SHAPES
- declared_native_seed: 1; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissReadyGen; source: /home/piyan/XS/workspace/output/task-000002/workspace/ut&#95;project/dut/MissReadyGen/&#95;&#95;init&#95;&#95;.py; matching build IDs: 97fc0a052ce21f29b261e861baf2d03682ed40c8ee0e9c518bd44527a051de3d
- Waveform: [results/20261225T114748Z-265952e2/waveforms/main/dut-8.fst](../results/20261225T114748Z-265952e2/waveforms/main/dut-8.fst); DUT: class: DUTMissReadyGen; source: /home/piyan/XS/workspace/output/task-000002/workspace/ut&#95;project/dut/MissReadyGen/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02357993694022298 | not recorded |
| call | passed | 0.836927202064544 | not recorded |
| teardown | passed | 0.041577290976420045 | not recorded |

</details>

<a id="case-7"></a>

<details><summary>C7 · PASS · tests/test&#95;basic&#95;api.py::test&#95;api&#95;field&#95;ch3&#95;shapes</summary>

- selftest: false; roles: api; scenario tags: S-FIELD-CH3-SHAPES
- declared_native_seed: 1; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissReadyGen; source: /home/piyan/XS/workspace/output/task-000002/workspace/ut&#95;project/dut/MissReadyGen/&#95;&#95;init&#95;&#95;.py; matching build IDs: 97fc0a052ce21f29b261e861baf2d03682ed40c8ee0e9c518bd44527a051de3d
- Waveform: [results/20261225T114748Z-265952e2/waveforms/main/dut-9.fst](../results/20261225T114748Z-265952e2/waveforms/main/dut-9.fst); DUT: class: DUTMissReadyGen; source: /home/piyan/XS/workspace/output/task-000002/workspace/ut&#95;project/dut/MissReadyGen/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.021852237870916724 | not recorded |
| call | passed | 0.8446419360116124 | not recorded |
| teardown | passed | 0.05868705711327493 | not recorded |

</details>

<a id="case-8"></a>

<details><summary>C8 · PASS · tests/test&#95;basic&#95;api.py::test&#95;api&#95;indep&#95;distinguish</summary>

- selftest: false; roles: api; scenario tags: S-INDEP-DISTINGUISH
- declared_native_seed: 1; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissReadyGen; source: /home/piyan/XS/workspace/output/task-000002/workspace/ut&#95;project/dut/MissReadyGen/&#95;&#95;init&#95;&#95;.py; matching build IDs: 97fc0a052ce21f29b261e861baf2d03682ed40c8ee0e9c518bd44527a051de3d
- Waveform: [results/20261225T114748Z-265952e2/waveforms/main/dut-5.fst](../results/20261225T114748Z-265952e2/waveforms/main/dut-5.fst); DUT: class: DUTMissReadyGen; source: /home/piyan/XS/workspace/output/task-000002/workspace/ut&#95;project/dut/MissReadyGen/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.018687285017222166 | not recorded |
| call | passed | 0.006165717029944062 | not recorded |
| teardown | passed | 0.033126958180218935 | not recorded |

</details>

<a id="case-9"></a>

<details><summary>C9 · PASS · tests/test&#95;basic&#95;api.py::test&#95;api&#95;indep&#95;multi</summary>

- selftest: false; roles: api; scenario tags: S-INDEP-MULTI
- declared_native_seed: 1; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissReadyGen; source: /home/piyan/XS/workspace/output/task-000002/workspace/ut&#95;project/dut/MissReadyGen/&#95;&#95;init&#95;&#95;.py; matching build IDs: 97fc0a052ce21f29b261e861baf2d03682ed40c8ee0e9c518bd44527a051de3d
- Waveform: [results/20261225T114748Z-265952e2/waveforms/main/dut-4.fst](../results/20261225T114748Z-265952e2/waveforms/main/dut-4.fst); DUT: class: DUTMissReadyGen; source: /home/piyan/XS/workspace/output/task-000002/workspace/ut&#95;project/dut/MissReadyGen/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.018818337004631758 | not recorded |
| call | passed | 0.04463802883401513 | not recorded |
| teardown | passed | 0.03353550401516259 | not recorded |

</details>

<a id="case-10"></a>

<details><summary>C10 · PASS · tests/test&#95;basic&#95;api.py::test&#95;api&#95;indep&#95;single</summary>

- selftest: false; roles: api; scenario tags: S-INDEP-SINGLE
- declared_native_seed: 1; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissReadyGen; source: /home/piyan/XS/workspace/output/task-000002/workspace/ut&#95;project/dut/MissReadyGen/&#95;&#95;init&#95;&#95;.py; matching build IDs: 97fc0a052ce21f29b261e861baf2d03682ed40c8ee0e9c518bd44527a051de3d
- Waveform: [results/20261225T114748Z-265952e2/waveforms/main/dut-3.fst](../results/20261225T114748Z-265952e2/waveforms/main/dut-3.fst); DUT: class: DUTMissReadyGen; source: /home/piyan/XS/workspace/output/task-000002/workspace/ut&#95;project/dut/MissReadyGen/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.019141736906021833 | not recorded |
| call | passed | 0.11497947387397289 | not recorded |
| teardown | passed | 0.03526823106221855 | not recorded |

</details>

<a id="case-11"></a>

<details><summary>C11 · PASS · tests/test&#95;basic&#95;api.py::test&#95;api&#95;pass&#95;no&#95;ready&#95;gating</summary>

- selftest: false; roles: api; scenario tags: S-PASS-NO-READY-GATING
- declared_native_seed: 1; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissReadyGen; source: /home/piyan/XS/workspace/output/task-000002/workspace/ut&#95;project/dut/MissReadyGen/&#95;&#95;init&#95;&#95;.py; matching build IDs: 97fc0a052ce21f29b261e861baf2d03682ed40c8ee0e9c518bd44527a051de3d
- Waveform: [results/20261225T114748Z-265952e2/waveforms/main/dut-1.fst](../results/20261225T114748Z-265952e2/waveforms/main/dut-1.fst); DUT: class: DUTMissReadyGen; source: /home/piyan/XS/workspace/output/task-000002/workspace/ut&#95;project/dut/MissReadyGen/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01998871099203825 | not recorded |
| call | passed | 0.31983729102648795 | not recorded |
| teardown | passed | 0.034315875032916665 | not recorded |

</details>

<a id="case-12"></a>

<details><summary>C12 · PASS · tests/test&#95;basic&#95;api.py::test&#95;api&#95;pass&#95;valid&#95;payload</summary>

- selftest: false; roles: api; scenario tags: S-PASS-VALID-PAYLOAD
- declared_native_seed: 1; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissReadyGen; source: /home/piyan/XS/workspace/output/task-000002/workspace/ut&#95;project/dut/MissReadyGen/&#95;&#95;init&#95;&#95;.py; matching build IDs: 97fc0a052ce21f29b261e861baf2d03682ed40c8ee0e9c518bd44527a051de3d
- Waveform: [results/20261225T114748Z-265952e2/waveforms/main/dut-0.fst](../results/20261225T114748Z-265952e2/waveforms/main/dut-0.fst); DUT: class: DUTMissReadyGen; source: /home/piyan/XS/workspace/output/task-000002/workspace/ut&#95;project/dut/MissReadyGen/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026515342062339187 | not recorded |
| call | passed | 0.08915070910006762 | not recorded |
| teardown | passed | 0.03559933905489743 | not recorded |

</details>

<a id="case-13"></a>

<details><summary>C13 · PASS · tests/test&#95;basic&#95;api.py::test&#95;api&#95;ready&#95;bitmap</summary>

- selftest: false; roles: api; scenario tags: S-READY-BITMAP
- declared_native_seed: 1; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissReadyGen; source: /home/piyan/XS/workspace/output/task-000002/workspace/ut&#95;project/dut/MissReadyGen/&#95;&#95;init&#95;&#95;.py; matching build IDs: 97fc0a052ce21f29b261e861baf2d03682ed40c8ee0e9c518bd44527a051de3d
- Waveform: [results/20261225T114748Z-265952e2/waveforms/main/dut-2.fst](../results/20261225T114748Z-265952e2/waveforms/main/dut-2.fst); DUT: class: DUTMissReadyGen; source: /home/piyan/XS/workspace/output/task-000002/workspace/ut&#95;project/dut/MissReadyGen/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.018662271089851856 | not recorded |
| call | passed | 1.2341782790608704 | not recorded |
| teardown | passed | 0.035346695920452476 | not recorded |

</details>

<a id="case-14"></a>

<details><summary>C14 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;envcheck&#95;checker&#95;single&#95;error&#95;controls</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 1; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissReadyGen; source: /home/piyan/XS/workspace/output/task-000002/workspace/ut&#95;project/dut/MissReadyGen/&#95;&#95;init&#95;&#95;.py; matching build IDs: 97fc0a052ce21f29b261e861baf2d03682ed40c8ee0e9c518bd44527a051de3d

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.018174014054238796 | not recorded |
| call | passed | 0.007049784995615482 | not recorded |
| teardown | passed | 0.022672709077596664 | not recorded |

</details>

<a id="case-15"></a>

<details><summary>C15 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;envcheck&#95;claim&#95;and&#95;payload&#95;errors</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 1; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissReadyGen; source: /home/piyan/XS/workspace/output/task-000002/workspace/ut&#95;project/dut/MissReadyGen/&#95;&#95;init&#95;&#95;.py; matching build IDs: 97fc0a052ce21f29b261e861baf2d03682ed40c8ee0e9c518bd44527a051de3d

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.018185328925028443 | not recorded |
| call | passed | 0.0007780080195516348 | not recorded |
| teardown | passed | 0.35552698001265526 | not recorded |

</details>

<a id="case-16"></a>

<details><summary>C16 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;envcheck&#95;hold&#95;change&#95;and&#95;completion</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 1; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissReadyGen; source: /home/piyan/XS/workspace/output/task-000002/workspace/ut&#95;project/dut/MissReadyGen/&#95;&#95;init&#95;&#95;.py; matching build IDs: 97fc0a052ce21f29b261e861baf2d03682ed40c8ee0e9c518bd44527a051de3d

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.019516405882313848 | not recorded |
| call | passed | 0.04132472211495042 | not recorded |
| teardown | passed | 0.028040074976161122 | not recorded |

</details>

<a id="case-17"></a>

<details><summary>C17 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;envcheck&#95;legal&#95;vector&#95;compare</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 1; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissReadyGen; source: /home/piyan/XS/workspace/output/task-000002/workspace/ut&#95;project/dut/MissReadyGen/&#95;&#95;init&#95;&#95;.py; matching build IDs: 97fc0a052ce21f29b261e861baf2d03682ed40c8ee0e9c518bd44527a051de3d

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01796684297733009 | not recorded |
| call | passed | 0.017156275920569897 | not recorded |
| teardown | passed | 0.02342253504320979 | not recorded |

</details>

<a id="case-18"></a>

<details><summary>C18 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;envcheck&#95;minimal&#95;legal&#95;transaction&#95;api</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 1; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissReadyGen; source: /home/piyan/XS/workspace/output/task-000002/workspace/ut&#95;project/dut/MissReadyGen/&#95;&#95;init&#95;&#95;.py; matching build IDs: 97fc0a052ce21f29b261e861baf2d03682ed40c8ee0e9c518bd44527a051de3d

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01891323900781572 | not recorded |
| call | passed | 0.004674934782087803 | not recorded |
| teardown | passed | 0.02304181200452149 | not recorded |

</details>

<a id="case-19"></a>

<details><summary>C19 · PASS · tests/test&#95;random&#95;api.py::test&#95;random&#95;comb&#95;change</summary>

- selftest: false; roles: random; scenario tags: S-COMB-CHANGE
- declared_native_seed: 1; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissReadyGen; source: /home/piyan/XS/workspace/output/task-000002/workspace/ut&#95;project/dut/MissReadyGen/&#95;&#95;init&#95;&#95;.py; matching build IDs: 97fc0a052ce21f29b261e861baf2d03682ed40c8ee0e9c518bd44527a051de3d
- Waveform: [results/20261225T114748Z-265952e2/waveforms/main/dut-23.fst](../results/20261225T114748Z-265952e2/waveforms/main/dut-23.fst); DUT: class: DUTMissReadyGen; source: /home/piyan/XS/workspace/output/task-000002/workspace/ut&#95;project/dut/MissReadyGen/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.020765898982062936 | not recorded |
| call | passed | 0.08950547105632722 | not recorded |
| teardown | passed | 0.03498009708710015 | not recorded |

</details>

<a id="case-20"></a>

<details><summary>C20 · PASS · tests/test&#95;random&#95;api.py::test&#95;random&#95;field&#95;asymmetry</summary>

- selftest: false; roles: random; scenario tags: S-FIELD-ASYMMETRY
- declared_native_seed: 1; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissReadyGen; source: /home/piyan/XS/workspace/output/task-000002/workspace/ut&#95;project/dut/MissReadyGen/&#95;&#95;init&#95;&#95;.py; matching build IDs: 97fc0a052ce21f29b261e861baf2d03682ed40c8ee0e9c518bd44527a051de3d
- Waveform: [results/20261225T114748Z-265952e2/waveforms/main/dut-22.fst](../results/20261225T114748Z-265952e2/waveforms/main/dut-22.fst); DUT: class: DUTMissReadyGen; source: /home/piyan/XS/workspace/output/task-000002/workspace/ut&#95;project/dut/MissReadyGen/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.021020972868427634 | not recorded |
| call | passed | 0.030123463133350015 | not recorded |
| teardown | passed | 0.03806216991506517 | not recorded |

</details>

<a id="case-21"></a>

<details><summary>C21 · PASS · tests/test&#95;random&#95;api.py::test&#95;random&#95;field&#95;ch0&#95;shapes</summary>

- selftest: false; roles: random; scenario tags: S-FIELD-CH0-SHAPES
- declared_native_seed: 1; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissReadyGen; source: /home/piyan/XS/workspace/output/task-000002/workspace/ut&#95;project/dut/MissReadyGen/&#95;&#95;init&#95;&#95;.py; matching build IDs: 97fc0a052ce21f29b261e861baf2d03682ed40c8ee0e9c518bd44527a051de3d
- Waveform: [results/20261225T114748Z-265952e2/waveforms/main/dut-18.fst](../results/20261225T114748Z-265952e2/waveforms/main/dut-18.fst); DUT: class: DUTMissReadyGen; source: /home/piyan/XS/workspace/output/task-000002/workspace/ut&#95;project/dut/MissReadyGen/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01909021195024252 | not recorded |
| call | passed | 0.08716199989430606 | not recorded |
| teardown | passed | 0.043304773047566414 | not recorded |

</details>

<a id="case-22"></a>

<details><summary>C22 · PASS · tests/test&#95;random&#95;api.py::test&#95;random&#95;field&#95;ch1&#95;shapes</summary>

- selftest: false; roles: random; scenario tags: S-FIELD-CH1-SHAPES
- declared_native_seed: 1; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissReadyGen; source: /home/piyan/XS/workspace/output/task-000002/workspace/ut&#95;project/dut/MissReadyGen/&#95;&#95;init&#95;&#95;.py; matching build IDs: 97fc0a052ce21f29b261e861baf2d03682ed40c8ee0e9c518bd44527a051de3d
- Waveform: [results/20261225T114748Z-265952e2/waveforms/main/dut-19.fst](../results/20261225T114748Z-265952e2/waveforms/main/dut-19.fst); DUT: class: DUTMissReadyGen; source: /home/piyan/XS/workspace/output/task-000002/workspace/ut&#95;project/dut/MissReadyGen/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026397015200927854 | not recorded |
| call | passed | 0.08984032203443348 | not recorded |
| teardown | passed | 0.04054909897968173 | not recorded |

</details>

<a id="case-23"></a>

<details><summary>C23 · PASS · tests/test&#95;random&#95;api.py::test&#95;random&#95;field&#95;ch2&#95;shapes</summary>

- selftest: false; roles: random; scenario tags: S-FIELD-CH2-SHAPES
- declared_native_seed: 1; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissReadyGen; source: /home/piyan/XS/workspace/output/task-000002/workspace/ut&#95;project/dut/MissReadyGen/&#95;&#95;init&#95;&#95;.py; matching build IDs: 97fc0a052ce21f29b261e861baf2d03682ed40c8ee0e9c518bd44527a051de3d
- Waveform: [results/20261225T114748Z-265952e2/waveforms/main/dut-20.fst](../results/20261225T114748Z-265952e2/waveforms/main/dut-20.fst); DUT: class: DUTMissReadyGen; source: /home/piyan/XS/workspace/output/task-000002/workspace/ut&#95;project/dut/MissReadyGen/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01900149113498628 | not recorded |
| call | passed | 0.08627289603464305 | not recorded |
| teardown | passed | 0.04363580793142319 | not recorded |

</details>

<a id="case-24"></a>

<details><summary>C24 · PASS · tests/test&#95;random&#95;api.py::test&#95;random&#95;field&#95;ch3&#95;shapes</summary>

- selftest: false; roles: random; scenario tags: S-FIELD-CH3-SHAPES
- declared_native_seed: 1; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissReadyGen; source: /home/piyan/XS/workspace/output/task-000002/workspace/ut&#95;project/dut/MissReadyGen/&#95;&#95;init&#95;&#95;.py; matching build IDs: 97fc0a052ce21f29b261e861baf2d03682ed40c8ee0e9c518bd44527a051de3d
- Waveform: [results/20261225T114748Z-265952e2/waveforms/main/dut-21.fst](../results/20261225T114748Z-265952e2/waveforms/main/dut-21.fst); DUT: class: DUTMissReadyGen; source: /home/piyan/XS/workspace/output/task-000002/workspace/ut&#95;project/dut/MissReadyGen/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02012000000104308 | not recorded |
| call | passed | 0.07923854095861316 | not recorded |
| teardown | passed | 0.039671804988756776 | not recorded |

</details>

<a id="case-25"></a>

<details><summary>C25 · PASS · tests/test&#95;random&#95;api.py::test&#95;random&#95;indep&#95;distinguish</summary>

- selftest: false; roles: random; scenario tags: S-INDEP-DISTINGUISH
- declared_native_seed: 1; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissReadyGen; source: /home/piyan/XS/workspace/output/task-000002/workspace/ut&#95;project/dut/MissReadyGen/&#95;&#95;init&#95;&#95;.py; matching build IDs: 97fc0a052ce21f29b261e861baf2d03682ed40c8ee0e9c518bd44527a051de3d
- Waveform: [results/20261225T114748Z-265952e2/waveforms/main/dut-17.fst](../results/20261225T114748Z-265952e2/waveforms/main/dut-17.fst); DUT: class: DUTMissReadyGen; source: /home/piyan/XS/workspace/output/task-000002/workspace/ut&#95;project/dut/MissReadyGen/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01974804513156414 | not recorded |
| call | passed | 0.04795753210783005 | not recorded |
| teardown | passed | 0.04346542712301016 | not recorded |

</details>

<a id="case-26"></a>

<details><summary>C26 · PASS · tests/test&#95;random&#95;api.py::test&#95;random&#95;indep&#95;multi</summary>

- selftest: false; roles: random; scenario tags: S-INDEP-MULTI
- declared_native_seed: 1; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissReadyGen; source: /home/piyan/XS/workspace/output/task-000002/workspace/ut&#95;project/dut/MissReadyGen/&#95;&#95;init&#95;&#95;.py; matching build IDs: 97fc0a052ce21f29b261e861baf2d03682ed40c8ee0e9c518bd44527a051de3d
- Waveform: [results/20261225T114748Z-265952e2/waveforms/main/dut-16.fst](../results/20261225T114748Z-265952e2/waveforms/main/dut-16.fst); DUT: class: DUTMissReadyGen; source: /home/piyan/XS/workspace/output/task-000002/workspace/ut&#95;project/dut/MissReadyGen/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023720656987279654 | not recorded |
| call | passed | 0.0681743931490928 | not recorded |
| teardown | passed | 0.052297544199973345 | not recorded |

</details>

<a id="case-27"></a>

<details><summary>C27 · PASS · tests/test&#95;random&#95;api.py::test&#95;random&#95;indep&#95;single</summary>

- selftest: false; roles: random; scenario tags: S-INDEP-SINGLE
- declared_native_seed: 1; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissReadyGen; source: /home/piyan/XS/workspace/output/task-000002/workspace/ut&#95;project/dut/MissReadyGen/&#95;&#95;init&#95;&#95;.py; matching build IDs: 97fc0a052ce21f29b261e861baf2d03682ed40c8ee0e9c518bd44527a051de3d
- Waveform: [results/20261225T114748Z-265952e2/waveforms/main/dut-15.fst](../results/20261225T114748Z-265952e2/waveforms/main/dut-15.fst); DUT: class: DUTMissReadyGen; source: /home/piyan/XS/workspace/output/task-000002/workspace/ut&#95;project/dut/MissReadyGen/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.022757899947464466 | not recorded |
| call | passed | 0.28614259301684797 | not recorded |
| teardown | passed | 0.03773533506318927 | not recorded |

</details>

<a id="case-28"></a>

<details><summary>C28 · PASS · tests/test&#95;random&#95;api.py::test&#95;random&#95;pass&#95;no&#95;ready&#95;gating</summary>

- selftest: false; roles: random; scenario tags: S-PASS-NO-READY-GATING
- declared_native_seed: 1; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissReadyGen; source: /home/piyan/XS/workspace/output/task-000002/workspace/ut&#95;project/dut/MissReadyGen/&#95;&#95;init&#95;&#95;.py; matching build IDs: 97fc0a052ce21f29b261e861baf2d03682ed40c8ee0e9c518bd44527a051de3d
- Waveform: [results/20261225T114748Z-265952e2/waveforms/main/dut-14.fst](../results/20261225T114748Z-265952e2/waveforms/main/dut-14.fst); DUT: class: DUTMissReadyGen; source: /home/piyan/XS/workspace/output/task-000002/workspace/ut&#95;project/dut/MissReadyGen/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02334593515843153 | not recorded |
| call | passed | 0.13233930198475718 | not recorded |
| teardown | passed | 0.04330921499058604 | not recorded |

</details>

<a id="case-29"></a>

<details><summary>C29 · PASS · tests/test&#95;random&#95;api.py::test&#95;random&#95;pass&#95;valid&#95;payload</summary>

- selftest: false; roles: random; scenario tags: S-PASS-VALID-PAYLOAD
- declared_native_seed: 1; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissReadyGen; source: /home/piyan/XS/workspace/output/task-000002/workspace/ut&#95;project/dut/MissReadyGen/&#95;&#95;init&#95;&#95;.py; matching build IDs: 97fc0a052ce21f29b261e861baf2d03682ed40c8ee0e9c518bd44527a051de3d
- Waveform: [results/20261225T114748Z-265952e2/waveforms/main/dut-13.fst](../results/20261225T114748Z-265952e2/waveforms/main/dut-13.fst); DUT: class: DUTMissReadyGen; source: /home/piyan/XS/workspace/output/task-000002/workspace/ut&#95;project/dut/MissReadyGen/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023591718869283795 | not recorded |
| call | passed | 0.13682618481107056 | not recorded |
| teardown | passed | 0.0429273450281471 | not recorded |

</details>

### Run provenance and original artifacts

- Recorded runtime: python: /home/piyan/.venvs/ucagent/bin/python; toffee&#95;module: /home/piyan/.venvs/ucagent/lib/python3.12/site-packages/toffee/&#95;&#95;init&#95;&#95;.py; toffee&#95;version: 2.4.1; xcomm&#95;version: 2.1.0
- Recorded selection: keyword: ; markers: ; targets: tests
- Recorded exit code: 0 (not a hardware verdict)
- Source-map identity: files: 44; sha256: 8579141bc2641c51e15e428bf0fc9ef66c8c98770b37feac9cafd4bb61c902d9
- Receipt signature: ceb74ba27438f2f1ff5f28da483479a4f5007ecc6b41b419b587820dac4f0421

The receipt and manifest retain source hashes and build identities. Equal requested or declared seeds do not establish identical native stimulus across versions.

- [results/20261225T114748Z-265952e2/cases.json](../results/20261225T114748Z-265952e2/cases.json)
- [results/20261225T114748Z-265952e2/junit.xml](../results/20261225T114748Z-265952e2/junit.xml)
- [results/20261225T114748Z-265952e2/manifest.json](../results/20261225T114748Z-265952e2/manifest.json)
- [results/20261225T114748Z-265952e2/receipt.json](../results/20261225T114748Z-265952e2/receipt.json)
- [results/20261225T114748Z-265952e2/stderr.log](../results/20261225T114748Z-265952e2/stderr.log)
- [results/20261225T114748Z-265952e2/stdout.log](../results/20261225T114748Z-265952e2/stdout.log)

<!-- toffee-ut-summary:end -->
