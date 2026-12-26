
# Verification report

## 当前结论与交付范围

本轮验证对象为 `LoadUnitS4` 单 DUT（top `LoadUnitS4`，唯一 RTL `LoadUnitS4/LoadUnitS4.sv`），不含 `NewLoadUnit` 父块集成、S3 合并语义或上游 producer 可达性证明。当前有效完整运行是 `results/20261226T051559Z-857184fd`（`full_selection=true`，构建 `39fc1c6b0dc98114c70c941974c2cdfe6f8b55009cd366b922693ee5faa7a55f`，任务 seed 336257）；该运行的 `receipt.json` 中 `source_after` 与当前 `env/`、`tests/`、`coverage.py`、`conftest.py`、规格及生成 DUT 文件 SHA-256 逐一相符，可直接复用为当前证据。24 个用例全部 PASS（9 个功能候选 + 15 个环境/束/覆盖自检），0 FAIL/UNCERTAIN/ERROR，无失败 nodeid，因此本阶段未创建 `docs/bugs/open` 或 `docs/bugs/closed` 的 CASE 目录与缺陷报告；`docs/reviews/LoadUnitS4-static-review.md` 的 3 个静态候选（S-FIELDS-1、S-READY-1、S-CAUSE-1）均为 out-of-domain，未改标 rtl。

报告交付状态为 INCOMPLETE，不等于硬件验收通过：当前 24 PASS 与功能覆盖达标只覆盖已声明的 active 端口压力/导出字段直通范围，全部需求仍为 inferred/open。

### 已知必验 gap 与未确认依据

- S-PAYLOAD-VALID0：valid=0 时是否比较 payload 存在文档冲突（R2，`design__load-s4.md:10-13` 对 `verification__README.md:80`），未获设计负责人确认，保持 deferred/gap，不计 PASS。
- S-LEGAL-PRODUCER-CANDIDATE：缺独立 producer 合法域合同（REQ-LEGAL open），端口压力结果不冒充生产可达合法功能，保持 deferred/gap。
- S-OBS-UNEXPORTED：源码 S3 读取但生成端口未导出的 `LoadStageIO` 字段（OBS-19/OBS-21）在本层无观察路径，归 NewLoadUnit 父块集成/设计 owner 承接，保持 deferred/gap。
- S-HANDSHAKE-NO-READY：生成 DUT 无 ready 端口与握手沿，always-ready 裁剪（OBS-20）出域，由 NewLoadUnit 父块集成承接。
- 规格层面仍未决：R1 权威字段清单冲突（41 字段/6 异常位/`specialModeRequest` 对 RTL 43 字段/10 异常位/`specialModeReplay`）、R3 无设计 owner 签核、R4 合法输入域未确认。

### 覆盖要求、采集与复核

- 功能覆盖：要求且已采集，当前签名全量 4 个正式组 `LoadUnitS4.valid/payload/legal/obs_boundary` 均为 100% 且 `covered=true`、`goal_met=true`（样本 1281/53922/1281/55203），仅对已声明 active 的端口压力/导出字段直通范围成立。
- 原生覆盖：要求且已采集；toggle 1208/1208=100%（阈值 90%）；line 5 个原生行点命中 3，2 个零点位于 picker 生成的测试封装 `dut/LoadUnitS4/LoadUnitS4_top.sv:197-198` 的 DPI-C finish glue，已按 justified 登记，有效行覆盖 100%（阈值 99%）；branch `not_collected`（RTL 仅 44 条连续 assign，无分支，结构不适用）。`UTProject(action="audit", phase="line_coverage")` 对当前回执通过。

### 设施状态与下一步

- 设施状态：15 个环境/束/覆盖自检用例在当前全量全部 PASS，覆盖负对照（错字段/错身份、缺失/多余/XZ、丢响应、零接受、额外响应、首个响应错误、覆盖模型映射）均被对应检查点拒绝；无设施首错或环境阻塞。
- 当前回执可独立完成项：无失败节点需要缺陷归因；已声明 active 场景与已导出端口证据齐备，无需重跑；审阅已对应当前签名全量。
- 需负责人答复的问题：请设计/上游负责人确认 (a) 权威字段清单（R1）、(b) valid=0 payload 比较口径（R2）、(c) producer 合法输入域（REQ-LEGAL）、(d) 设计 owner 签核（R3）、(e) `LoadStageIO` 定义、soc-split 裁剪依据与 OBS-19/OBS-20/OBS-21 父块承接。取得依据后再补测并关闭对应 gap；在此之前不得宣称 LoadUnitS4 硬件验收通过。

<!-- toffee-ut-summary:start -->

## ToffeeUT result

**Delivery status: INCOMPLETE**

- Run: [results/20261226T051559Z-857184fd](../results/20261226T051559Z-857184fd)
- Full selection: true; requested seed: 336257
- Full machine evidence: [delivery-summary.json](delivery-summary.json)

Counts are exact pytest nodeids. Non-selftest means functional-candidate selection, not proof of implementation or checking. Exit code 0 and coverage hits are not hardware PASS.

| Case population | Total | Raw outcomes |
|---|---:|---|
| all | 24 | PASS: 24 |
| functional | 9 | PASS: 9 |
| selftest | 15 | PASS: 15 |

### Scope and evidence gaps

- Unconfirmed requirements: REQ-VALID, REQ-PAYLOAD, REQ-PAYLOAD-VALID0, REQ-LEGAL, REQ-HANDSHAKE, REQ-OBS-BOUNDARY
- Scope exclusions: S-PAYLOAD-VALID0, S-LEGAL-PRODUCER-CANDIDATE, S-HANDSHAKE-NO-READY, S-OBS-UNEXPORTED, static:S-FIELDS-1, static:S-READY-1, static:S-CAUSE-1
- Static candidates: id: S-FIELDS-1; source: LoadUnitS4/NewLoadUnit.scala; status: out-of-domain, id: S-READY-1; source: LoadUnitS4/NewLoadUnit.scala; status: out-of-domain, id: S-CAUSE-1; source: LoadUnitS4/LoadUnitS4.sv; status: out-of-domain

Functional coverage target met: true. Native coverage required: true; review state: complete.

| Native metric | Collection | Hit / found | Zero points | Raw | Effective | Justified | Optional gaps | Target |
|---|---|---:|---:|---:|---:|---:|---:|---|
| line | collected | 3 / 5 | 2 | 60.00% | 100.00% | 2 | 0 | 99% (met) |
| branch | not&#95;collected | 0 / 0 | 0 | — | — | 0 | 0 | — |
| toggle | collected | 1208 / 1208 | 0 | 100.00% | 100.00% | 0 | 0 | 90% (met) |

Coverage artifacts: [/home/piyan/XS/workspace/output/task-000047/workspace/ut&#95;project/results/20261226T051559Z-857184fd/functional-coverage.json](../results/20261226T051559Z-857184fd/functional-coverage.json); [/home/piyan/XS/workspace/output/task-000047/workspace/ut&#95;project/results/20261226T051559Z-857184fd/coverage.html](../results/20261226T051559Z-857184fd/coverage.html); [/home/piyan/XS/workspace/output/task-000047/workspace/ut&#95;project/results/20261226T051559Z-857184fd/native/39fc1c6b0dc98114c70c941974c2cdfe6f8b55009cd366b922693ee5faa7a55f/coverage.dat](../results/20261226T051559Z-857184fd/native/39fc1c6b0dc98114c70c941974c2cdfe6f8b55009cd366b922693ee5faa7a55f/coverage.dat)

### Scenario-to-case traceability

Each row is a planned contract. Matches are non-selftest cases with a tagged, passed/failed call phase, not proof of native execution or field checking. Raw outcomes are not requirement verdicts; rows can share nodeids.

Maintained contracts: [design](spec/design/LoadUnitS4.md); [verification](spec/verification/LoadUnitS4.md); [manual reviews](reviews).

| Scenario | Requirement / basis | Source | Scope / reason | Call-phase cases | Raw outcomes |
|---|---|---|---|---|---|
| S-HANDSHAKE-NO-READY | REQ-HANDSHAKE / open | [LoadUnitS4/NewLoadUnit.scala&#35;1912-1918](../../LoadUnitS4/NewLoadUnit.scala#1912-1918) | out-of-domain / 生成 DUT 无 ready 端口与握手沿，握手/背压行为出域并由 NewLoadUnit 父块集成层承接（OBS-20）；不得虚构握手义务。 | No matching call-phase candidates recorded | — |
| S-LEGAL-PORT-PRESSURE | REQ-LEGAL / open | [pending-owner-confirmation](../../pending-owner-confirmation) | active | [C5](#case-5), [C24](#case-24) | PASS: 2 |
| S-LEGAL-PRODUCER-CANDIDATE | REQ-LEGAL / open | [pending-owner-confirmation](../../pending-owner-confirmation) | deferred / REQ-LEGAL 为 open，缺独立 producer 合法域合同；候选仅源码静态读取，不能作为合法激励 oracle；承接方为设计或上游负责人。 | No matching call-phase candidates recorded | — |
| S-OBS-EXPORT-MAP | REQ-OBS-BOUNDARY / open | [LoadUnitS4/NewLoadUnit.scala&#35;1430-1436](../../LoadUnitS4/NewLoadUnit.scala#1430-1436) | active | [C1](#case-1) | PASS: 1 |
| S-OBS-UNEXPORTED | REQ-OBS-BOUNDARY / open | [LoadUnitS4/NewLoadUnit.scala&#35;1430-1436](../../LoadUnitS4/NewLoadUnit.scala#1430-1436) | deferred / OBS-19/OBS-21 未导出字段无本层观察路径且缺 LoadStageIO 定义或父块承接合同；承接方为 NewLoadUnit 父块集成或设计 owner。 | No matching call-phase candidates recorded | — |
| S-PAYLOAD-DIRECTED | REQ-PAYLOAD / inferred | [LoadUnitS4/design&#95;&#95;load-s4.md&#35;2-语义](../../LoadUnitS4/design__load-s4.md#2-%E8%AF%AD%E4%B9%89) | active | [C2](#case-2) | PASS: 1 |
| S-PAYLOAD-SAMECYCLE | REQ-PAYLOAD / inferred | [LoadUnitS4/design&#95;&#95;load-s4.md&#35;2-语义](../../LoadUnitS4/design__load-s4.md#2-%E8%AF%AD%E4%B9%89) | active | [C3](#case-3) | PASS: 1 |
| S-PAYLOAD-SWAP | REQ-PAYLOAD / inferred | [LoadUnitS4/design&#95;&#95;load-s4.md&#35;2-语义](../../LoadUnitS4/design__load-s4.md#2-%E8%AF%AD%E4%B9%89) | active | [C4](#case-4), [C23](#case-23) | PASS: 2 |
| S-PAYLOAD-VALID0 | REQ-PAYLOAD-VALID0 / open | [LoadUnitS4/verification&#95;&#95;README.md&#35;22-load-事务适配接口当前](../../LoadUnitS4/verification__README.md#22-load-%E4%BA%8B%E5%8A%A1%E9%80%82%E9%85%8D%E6%8E%A5%E5%8F%A3%E5%BD%93%E5%89%8D) | deferred / valid=0 payload 比较口径在 LoadUnitS4/design&#95;&#95;load-s4.md&#35;2-语义 与 LoadUnitS4/verification&#95;&#95;README.md&#35;22 间冲突，缺设计负责人决定；承接方为设计负责人。 | No matching call-phase candidates recorded | — |
| S-VALID-INDEP | REQ-VALID / inferred | [LoadUnitS4/design&#95;&#95;load-s4.md&#35;2-语义](../../LoadUnitS4/design__load-s4.md#2-%E8%AF%AD%E4%B9%89) | active | [C6](#case-6) | PASS: 1 |
| S-VALID-TOGGLE | REQ-VALID / inferred | [LoadUnitS4/design&#95;&#95;load-s4.md&#35;2-语义](../../LoadUnitS4/design__load-s4.md#2-%E8%AF%AD%E4%B9%89) | active | [C7](#case-7) | PASS: 1 |

### Bug / issue records

Failed case count: 0. Current-run issue record count: 0. Independent root-cause count: not established. Each current failure needs its own CASE report.

### Detailed cases

Look up the exact nodeid in [cases.json](../results/20261226T051559Z-857184fd/cases.json) for full phase fields, capture text and truncation counts. Scenario tags refer to the planned contracts above. Implementation status, accepted stimulus, actual comparisons and per-UID completion are not established by this run receipt. Captured messages are not parsed into comparisons, completion or effective seed evidence. Waveform links do not prove analysis or continued file availability.

<a id="case-1"></a>

<details><summary>C1 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;exported&#95;field&#95;map&#95;all&#95;compared</summary>

- selftest: false; roles: api; scenario tags: S-OBS-EXPORT-MAP
- declared_native_seed: 336257; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS4; source: /home/piyan/XS/workspace/output/task-000047/workspace/ut&#95;project/dut/LoadUnitS4/&#95;&#95;init&#95;&#95;.py; matching build IDs: 39fc1c6b0dc98114c70c941974c2cdfe6f8b55009cd366b922693ee5faa7a55f
- Waveform: [results/20261226T051559Z-857184fd/waveforms/main/dut-6.fst](../results/20261226T051559Z-857184fd/waveforms/main/dut-6.fst); DUT: class: DUTLoadUnitS4; source: /home/piyan/XS/workspace/output/task-000047/workspace/ut&#95;project/dut/LoadUnitS4/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.011242906795814633 | not recorded |
| call | passed | 0.0032160719856619835 | not recorded |
| teardown | passed | 0.011558803962543607 | not recorded |

</details>

<a id="case-2"></a>

<details><summary>C2 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;payload&#95;directed&#95;boundaries</summary>

- selftest: false; roles: api; scenario tags: S-PAYLOAD-DIRECTED
- declared_native_seed: 336257; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS4; source: /home/piyan/XS/workspace/output/task-000047/workspace/ut&#95;project/dut/LoadUnitS4/&#95;&#95;init&#95;&#95;.py; matching build IDs: 39fc1c6b0dc98114c70c941974c2cdfe6f8b55009cd366b922693ee5faa7a55f
- Waveform: [results/20261226T051559Z-857184fd/waveforms/main/dut-2.fst](../results/20261226T051559Z-857184fd/waveforms/main/dut-2.fst); DUT: class: DUTLoadUnitS4; source: /home/piyan/XS/workspace/output/task-000047/workspace/ut&#95;project/dut/LoadUnitS4/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.012832204811275005 | not recorded |
| call | passed | 1.5270787528716028 | not recorded |
| teardown | passed | 0.016996106132864952 | not recorded |

</details>

<a id="case-3"></a>

<details><summary>C3 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;payload&#95;same&#95;cycle&#95;follows&#95;input</summary>

- selftest: false; roles: api; scenario tags: S-PAYLOAD-SAMECYCLE
- declared_native_seed: 336257; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS4; source: /home/piyan/XS/workspace/output/task-000047/workspace/ut&#95;project/dut/LoadUnitS4/&#95;&#95;init&#95;&#95;.py; matching build IDs: 39fc1c6b0dc98114c70c941974c2cdfe6f8b55009cd366b922693ee5faa7a55f
- Waveform: [results/20261226T051559Z-857184fd/waveforms/main/dut-4.fst](../results/20261226T051559Z-857184fd/waveforms/main/dut-4.fst); DUT: class: DUTLoadUnitS4; source: /home/piyan/XS/workspace/output/task-000047/workspace/ut&#95;project/dut/LoadUnitS4/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.013009695103392005 | not recorded |
| call | passed | 0.009137865155935287 | not recorded |
| teardown | passed | 0.014103539986535907 | not recorded |

</details>

<a id="case-4"></a>

<details><summary>C4 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;payload&#95;swap&#95;identity</summary>

- selftest: false; roles: api; scenario tags: S-PAYLOAD-SWAP
- declared_native_seed: 336257; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS4; source: /home/piyan/XS/workspace/output/task-000047/workspace/ut&#95;project/dut/LoadUnitS4/&#95;&#95;init&#95;&#95;.py; matching build IDs: 39fc1c6b0dc98114c70c941974c2cdfe6f8b55009cd366b922693ee5faa7a55f
- Waveform: [results/20261226T051559Z-857184fd/waveforms/main/dut-3.fst](../results/20261226T051559Z-857184fd/waveforms/main/dut-3.fst); DUT: class: DUTLoadUnitS4; source: /home/piyan/XS/workspace/output/task-000047/workspace/ut&#95;project/dut/LoadUnitS4/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.013847761088982224 | not recorded |
| call | passed | 0.018151096999645233 | not recorded |
| teardown | passed | 0.0146405219566077 | not recorded |

</details>

<a id="case-5"></a>

<details><summary>C5 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;port&#95;pressure&#95;classification</summary>

- selftest: false; roles: api; scenario tags: S-LEGAL-PORT-PRESSURE
- declared_native_seed: 336257; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS4; source: /home/piyan/XS/workspace/output/task-000047/workspace/ut&#95;project/dut/LoadUnitS4/&#95;&#95;init&#95;&#95;.py; matching build IDs: 39fc1c6b0dc98114c70c941974c2cdfe6f8b55009cd366b922693ee5faa7a55f
- Waveform: [results/20261226T051559Z-857184fd/waveforms/main/dut-5.fst](../results/20261226T051559Z-857184fd/waveforms/main/dut-5.fst); DUT: class: DUTLoadUnitS4; source: /home/piyan/XS/workspace/output/task-000047/workspace/ut&#95;project/dut/LoadUnitS4/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.012829901883378625 | not recorded |
| call | passed | 1.4165970091708004 | not recorded |
| teardown | passed | 0.013119156006723642 | not recorded |

</details>

<a id="case-6"></a>

<details><summary>C6 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;valid&#95;independent&#95;of&#95;payload</summary>

- selftest: false; roles: api; scenario tags: S-VALID-INDEP
- declared_native_seed: 336257; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS4; source: /home/piyan/XS/workspace/output/task-000047/workspace/ut&#95;project/dut/LoadUnitS4/&#95;&#95;init&#95;&#95;.py; matching build IDs: 39fc1c6b0dc98114c70c941974c2cdfe6f8b55009cd366b922693ee5faa7a55f
- Waveform: [results/20261226T051559Z-857184fd/waveforms/main/dut-1.fst](../results/20261226T051559Z-857184fd/waveforms/main/dut-1.fst); DUT: class: DUTLoadUnitS4; source: /home/piyan/XS/workspace/output/task-000047/workspace/ut&#95;project/dut/LoadUnitS4/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.013770278077572584 | not recorded |
| call | passed | 0.005904949037358165 | not recorded |
| teardown | passed | 0.014157468220219016 | not recorded |

</details>

<a id="case-7"></a>

<details><summary>C7 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;valid&#95;toggle&#95;same&#95;cycle</summary>

- selftest: false; roles: api; scenario tags: S-VALID-TOGGLE
- declared_native_seed: 336257; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS4; source: /home/piyan/XS/workspace/output/task-000047/workspace/ut&#95;project/dut/LoadUnitS4/&#95;&#95;init&#95;&#95;.py; matching build IDs: 39fc1c6b0dc98114c70c941974c2cdfe6f8b55009cd366b922693ee5faa7a55f
- Waveform: [results/20261226T051559Z-857184fd/waveforms/main/dut-0.fst](../results/20261226T051559Z-857184fd/waveforms/main/dut-0.fst); DUT: class: DUTLoadUnitS4; source: /home/piyan/XS/workspace/output/task-000047/workspace/ut&#95;project/dut/LoadUnitS4/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.021770770894363523 | not recorded |
| call | passed | 0.006717046024277806 | not recorded |
| teardown | passed | 0.014843643875792623 | not recorded |

</details>

<a id="case-8"></a>

<details><summary>C8 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;bundle&#95;binds&#95;all&#95;real&#95;ports&#95;with&#95;unique&#95;ownership</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 336257; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS4; source: /home/piyan/XS/workspace/output/task-000047/workspace/ut&#95;project/dut/LoadUnitS4/&#95;&#95;init&#95;&#95;.py; matching build IDs: 39fc1c6b0dc98114c70c941974c2cdfe6f8b55009cd366b922693ee5faa7a55f

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.007311488967388868 | not recorded |
| call | passed | 0.003733515040948987 | not recorded |
| teardown | passed | 0.013186834054067731 | not recorded |

</details>

<a id="case-9"></a>

<details><summary>C9 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;bundle&#95;rejects&#95;direction&#95;and&#95;width&#95;mismatch</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 336257; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS4; source: /home/piyan/XS/workspace/output/task-000047/workspace/ut&#95;project/dut/LoadUnitS4/&#95;&#95;init&#95;&#95;.py; matching build IDs: 39fc1c6b0dc98114c70c941974c2cdfe6f8b55009cd366b922693ee5faa7a55f

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.010293833911418915 | not recorded |
| call | passed | 0.001491958973929286 | not recorded |
| teardown | passed | 0.011279162019491196 | not recorded |

</details>

<a id="case-10"></a>

<details><summary>C10 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;bundle&#95;rejects&#95;duplicate&#95;claim&#95;and&#95;duplicate&#95;fields</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 336257; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS4; source: /home/piyan/XS/workspace/output/task-000047/workspace/ut&#95;project/dut/LoadUnitS4/&#95;&#95;init&#95;&#95;.py; matching build IDs: 39fc1c6b0dc98114c70c941974c2cdfe6f8b55009cd366b922693ee5faa7a55f

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.009360305964946747 | not recorded |
| call | passed | 0.0009401550050824881 | not recorded |
| teardown | passed | 0.012962345965206623 | not recorded |

</details>

<a id="case-11"></a>

<details><summary>C11 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;bundle&#95;rejects&#95;missing&#95;and&#95;unexpected&#95;ports</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 336257; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS4; source: /home/piyan/XS/workspace/output/task-000047/workspace/ut&#95;project/dut/LoadUnitS4/&#95;&#95;init&#95;&#95;.py; matching build IDs: 39fc1c6b0dc98114c70c941974c2cdfe6f8b55009cd366b922693ee5faa7a55f

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.010241074953228235 | not recorded |
| call | passed | 0.0015239650383591652 | not recorded |
| teardown | passed | 0.012717373901978135 | not recorded |

</details>

<a id="case-12"></a>

<details><summary>C12 · PASS · tests/test&#95;coverage&#95;selftest.py::test&#95;coverage&#95;model&#95;mapping&#95;consistency</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0003317538648843765 | not recorded |
| call | passed | 0.0053206991869956255 | not recorded |
| teardown | passed | 0.00017345882952213287 | not recorded |

</details>

<a id="case-13"></a>

<details><summary>C13 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;envcheck&#95;checker&#95;rejects&#95;missing&#95;extra&#95;xz&#95;and&#95;range</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0001280088908970356 | not recorded |
| call | passed | 0.0011947760358452797 | not recorded |
| teardown | passed | 0.00012514297850430012 | not recorded |

</details>

<a id="case-14"></a>

<details><summary>C14 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;envcheck&#95;checker&#95;rejects&#95;wrong&#95;field&#95;and&#95;identity</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00018318509683012962 | not recorded |
| call | passed | 0.0013528908602893353 | not recorded |
| teardown | passed | 0.00013587181456387043 | not recorded |

</details>

<a id="case-15"></a>

<details><summary>C15 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;envcheck&#95;driver&#95;claim&#95;and&#95;output&#95;drive&#95;rejected</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 336257; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS4; source: /home/piyan/XS/workspace/output/task-000047/workspace/ut&#95;project/dut/LoadUnitS4/&#95;&#95;init&#95;&#95;.py; matching build IDs: 39fc1c6b0dc98114c70c941974c2cdfe6f8b55009cd366b922693ee5faa7a55f

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01286207907833159 | not recorded |
| call | passed | 0.003147378098219633 | not recorded |
| teardown | passed | 0.011352027067914605 | not recorded |

</details>

<a id="case-16"></a>

<details><summary>C16 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;envcheck&#95;extra&#95;response&#95;detected&#95;by&#95;finish</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 336257; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS4; source: /home/piyan/XS/workspace/output/task-000047/workspace/ut&#95;project/dut/LoadUnitS4/&#95;&#95;init&#95;&#95;.py; matching build IDs: 39fc1c6b0dc98114c70c941974c2cdfe6f8b55009cd366b922693ee5faa7a55f

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.013743114890530705 | not recorded |
| call | passed | 0.0036948889028280973 | not recorded |
| teardown | passed | 0.17917057895101607 | not recorded |

</details>

<a id="case-17"></a>

<details><summary>C17 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;envcheck&#95;invalid&#95;input&#95;rejected&#95;before&#95;drive</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 336257; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS4; source: /home/piyan/XS/workspace/output/task-000047/workspace/ut&#95;project/dut/LoadUnitS4/&#95;&#95;init&#95;&#95;.py; matching build IDs: 39fc1c6b0dc98114c70c941974c2cdfe6f8b55009cd366b922693ee5faa7a55f

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.014994232915341854 | not recorded |
| call | passed | 0.0013019349426031113 | not recorded |
| teardown | passed | 0.014572847867384553 | not recorded |

</details>

<a id="case-18"></a>

<details><summary>C18 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;envcheck&#95;legal&#95;vectors&#95;compare&#95;and&#95;settle</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 336257; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS4; source: /home/piyan/XS/workspace/output/task-000047/workspace/ut&#95;project/dut/LoadUnitS4/&#95;&#95;init&#95;&#95;.py; matching build IDs: 39fc1c6b0dc98114c70c941974c2cdfe6f8b55009cd366b922693ee5faa7a55f

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.013110356871038675 | not recorded |
| call | passed | 0.010704604908823967 | not recorded |
| teardown | passed | 0.013309353962540627 | not recorded |

</details>

<a id="case-19"></a>

<details><summary>C19 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;envcheck&#95;missing&#95;response&#95;and&#95;unsettled&#95;failure</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 336257; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS4; source: /home/piyan/XS/workspace/output/task-000047/workspace/ut&#95;project/dut/LoadUnitS4/&#95;&#95;init&#95;&#95;.py; matching build IDs: 39fc1c6b0dc98114c70c941974c2cdfe6f8b55009cd366b922693ee5faa7a55f

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.014202127000316978 | not recorded |
| call | passed | 0.012633144855499268 | not recorded |
| teardown | passed | 0.014354196144267917 | not recorded |

</details>

<a id="case-20"></a>

<details><summary>C20 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;envcheck&#95;transaction&#95;api&#95;lifecycle&#95;and&#95;admission</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 336257; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS4; source: /home/piyan/XS/workspace/output/task-000047/workspace/ut&#95;project/dut/LoadUnitS4/&#95;&#95;init&#95;&#95;.py; matching build IDs: 39fc1c6b0dc98114c70c941974c2cdfe6f8b55009cd366b922693ee5faa7a55f

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.012849577935412526 | not recorded |
| call | passed | 0.004072261042892933 | not recorded |
| teardown | passed | 0.011617016978561878 | not recorded |

</details>

<a id="case-21"></a>

<details><summary>C21 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;envcheck&#95;wrong&#95;first&#95;response&#95;preserved&#95;through&#95;cleanup</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 336257; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS4; source: /home/piyan/XS/workspace/output/task-000047/workspace/ut&#95;project/dut/LoadUnitS4/&#95;&#95;init&#95;&#95;.py; matching build IDs: 39fc1c6b0dc98114c70c941974c2cdfe6f8b55009cd366b922693ee5faa7a55f

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.009876484982669353 | not recorded |
| call | passed | 0.005519534926861525 | not recorded |
| teardown | passed | 0.011790273943915963 | not recorded |

</details>

<a id="case-22"></a>

<details><summary>C22 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;envcheck&#95;zero&#95;acceptance&#95;finish&#95;does&#95;not&#95;clear</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 336257; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS4; source: /home/piyan/XS/workspace/output/task-000047/workspace/ut&#95;project/dut/LoadUnitS4/&#95;&#95;init&#95;&#95;.py; matching build IDs: 39fc1c6b0dc98114c70c941974c2cdfe6f8b55009cd366b922693ee5faa7a55f

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.012957189930602908 | not recorded |
| call | passed | 0.0011824409011751413 | not recorded |
| teardown | passed | 0.012723914114758372 | not recorded |

</details>

<a id="case-23"></a>

<details><summary>C23 · PASS · tests/test&#95;random.py::test&#95;random&#95;distinct&#95;payload&#95;identity</summary>

- selftest: false; roles: random; scenario tags: S-PAYLOAD-SWAP
- declared_native_seed: 336257; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS4; source: /home/piyan/XS/workspace/output/task-000047/workspace/ut&#95;project/dut/LoadUnitS4/&#95;&#95;init&#95;&#95;.py; matching build IDs: 39fc1c6b0dc98114c70c941974c2cdfe6f8b55009cd366b922693ee5faa7a55f
- Waveform: [results/20261226T051559Z-857184fd/waveforms/main/dut-8.fst](../results/20261226T051559Z-857184fd/waveforms/main/dut-8.fst); DUT: class: DUTLoadUnitS4; source: /home/piyan/XS/workspace/output/task-000047/workspace/ut&#95;project/dut/LoadUnitS4/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.014732222072780132 | not recorded |
| call | passed | 0.022768740076571703 | not recorded |
| teardown | passed | 0.015097748953849077 | not recorded |

</details>

<a id="case-24"></a>

<details><summary>C24 · PASS · tests/test&#95;random.py::test&#95;random&#95;port&#95;pressure&#95;payloads</summary>

- selftest: false; roles: random; scenario tags: S-LEGAL-PORT-PRESSURE
- declared_native_seed: 336257; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS4; source: /home/piyan/XS/workspace/output/task-000047/workspace/ut&#95;project/dut/LoadUnitS4/&#95;&#95;init&#95;&#95;.py; matching build IDs: 39fc1c6b0dc98114c70c941974c2cdfe6f8b55009cd366b922693ee5faa7a55f
- Waveform: [results/20261226T051559Z-857184fd/waveforms/main/dut-7.fst](../results/20261226T051559Z-857184fd/waveforms/main/dut-7.fst); DUT: class: DUTLoadUnitS4; source: /home/piyan/XS/workspace/output/task-000047/workspace/ut&#95;project/dut/LoadUnitS4/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01377160707488656 | not recorded |
| call | passed | 0.06414477806538343 | not recorded |
| teardown | passed | 0.02221328509040177 | not recorded |

</details>

### Run provenance and original artifacts

- Recorded runtime: python: /home/piyan/.venvs/ucagent/bin/python; toffee&#95;module: /home/piyan/.venvs/ucagent/lib/python3.12/site-packages/toffee/&#95;&#95;init&#95;&#95;.py; toffee&#95;version: 2.4.1; xcomm&#95;version: 2.1.0
- Recorded selection: keyword: ; markers: ; targets: tests
- Recorded exit code: 0 (not a hardware verdict)
- Source-map identity: files: 43; sha256: c0059fcadebda507c70322738ba3a142068507586a129af812779f66cb4d74fb
- Receipt signature: 4f7c12b2c8556cbc4a19b6e9b0d7f6701faf3431b9faa5bf0b2f15aba82d786f

The receipt and manifest retain source hashes and build identities. Equal requested or declared seeds do not establish identical native stimulus across versions.

- [results/20261226T051559Z-857184fd/cases.json](../results/20261226T051559Z-857184fd/cases.json)
- [results/20261226T051559Z-857184fd/junit.xml](../results/20261226T051559Z-857184fd/junit.xml)
- [results/20261226T051559Z-857184fd/manifest.json](../results/20261226T051559Z-857184fd/manifest.json)
- [results/20261226T051559Z-857184fd/receipt.json](../results/20261226T051559Z-857184fd/receipt.json)
- [results/20261226T051559Z-857184fd/stderr.log](../results/20261226T051559Z-857184fd/stderr.log)
- [results/20261226T051559Z-857184fd/stdout.log](../results/20261226T051559Z-857184fd/stdout.log)

<!-- toffee-ut-summary:end -->
