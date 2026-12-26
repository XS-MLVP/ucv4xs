
# Verification report

## 交付说明

本报告交付 SelectOldest Toffee UT 在 full configured scope 下的本轮验证结果与机器数据。当前签名全量见下方生成摘要区与 `results/20261226T054937Z-2458f235/`；完整原始回执、日志和覆盖产物保留在该运行目录，失败与结论以回执和 cases.json 为准。当前全量没有失败节点，因此没有在 `docs/bugs/open/` 建立 CASE 目录，也未生成缺陷报告、reproduce.md 或 fix.md；静态候选仍按复核文档保留，不冒充已确认 RTL 缺陷。

**未达到的条件**：本次为 derive 模式，无独立输入规格文档，所有 requirement 与 oracle 仍为 inferred/open，summary 的 Delivery status 为 INCOMPLETE；本报告不宣称硬件验收通过。静态复核中的 5 项 unconfirmed 与 1 项 out-of-domain 候选没有升级为已确认根因。

### 已知 gap 与残余

- deferred 场景：S-OBS-EXCEPTION、S-OBS-OTHER、S-LEGAL-DOMAIN（缺完整 bundle/gen 字段与 producer 合法输入域合同）。
- R-INVALID-BITS 的 io_out_bits 语义未定义；左对 (0,1) 全无效内部选路不可观察；未导出 exceptionVec 位及其他 bundle 字段、其它参数实例与父级时序承接未验证。
- 静态候选详见 [静态复核](reviews/SelectOldest-static-review.md)；这些残余保留在生成摘要的 Scope and evidence gaps 中，未静默消失。
- 规格与复核入口：[设计规格](spec/design/SelectOldest.md)、[验证规格](spec/verification/SelectOldest.md)、[分阶段复核证据](reviews/SelectOldest-stage-evidence.md)。

### 覆盖要求、采集与复核

功能覆盖与原生覆盖均已要求、采集并复核，具体计数、目标和审阅状态以下方生成摘要区及 `docs/delivery-summary.json` 为准。功能覆盖 8 组均达到各自目标；原生 line 与 toggle 已采集并完成审阅，branch 未采集。line 的两个零点位于 BuildToffeeDUT 生成的顶层包装 `SelectOldest_top.sv` L211-L212（DPI-C 终止钩子函数头与 $finish 语句），属于生成仿真脚手架、超出受验 DUT SelectOldest.sv 本层责任，已按 justified 处置并保留原始计数。当前覆盖审阅对应当前签名全量，未产生新的全量运行。

### 设施状态

当前签名全量的真实 DUT 用例记录了 `Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation`，本轮没有可用波形原件。功能用例的 PASS 判定来自真实 DUT 调用返回值与独立 expected 的比较，不依赖波形；但无法提供基于波形的根因证据。若后续需要波形定位，应先修复 trace 构建或注册并重采对应节点。

### 下一步

- 向规格/设计/上游负责人取得独立需求与合同（RobPtr/isFormer/平局方向、无效拍 io_out_bits 语义、producer 合法域、完整 gen/exceptionVec 字段），将 inferred/open 升级为 confirmed 后复验受影响场景，才可能从 INCOMPLETE 转为通过。
- 如需要波形证据，修复波形采集设施后重采对应节点并重新复核受影响条目。
- 若 RTL、规格、参数、seed 或构建输入变化，按既有配方重建并按影响范围复验和重新审计。

<!-- toffee-ut-summary:start -->

## ToffeeUT result

**Delivery status: INCOMPLETE**

- Run: [results/20261226T054937Z-2458f235](../results/20261226T054937Z-2458f235)
- Full selection: true; requested seed: 220412
- Full machine evidence: [delivery-summary.json](delivery-summary.json)

Counts are exact pytest nodeids. Non-selftest means functional-candidate selection, not proof of implementation or checking. Exit code 0 and coverage hits are not hardware PASS.

| Case population | Total | Raw outcomes |
|---|---:|---|
| all | 25 | PASS: 25 |
| functional | 13 | PASS: 13 |
| selftest | 12 | PASS: 12 |

### Scope and evidence gaps

- Unconfirmed requirements: R-VALID-OR, R-SELECT-PAIR, R-COMPARE, R-TIE, R-TREE, R-PAYLOAD, R-INVALID-BITS, R-INTERFACE, R-OBS-EXCEPTION, R-OBS-OTHER, R-LEGAL-DOMAIN
- Scope exclusions: S-OBS-EXCEPTION, S-OBS-OTHER, S-LEGAL-DOMAIN, static:S-COMPARE-FLAG-1, static:S-COMPARE-FORMER-1, static:S-TIE-RIGHT-1, static:S-INVALID-BITS-1, static:S-PRED-INJECTION-1, static:S-OBS-EXCEPTION-1
- Static candidates: id: S-COMPARE-FLAG-1; source: SelectOldest/SelectOldest.sv; status: unconfirmed, id: S-COMPARE-FORMER-1; source: SelectOldest/SelectOldest.sv; status: unconfirmed, id: S-TIE-RIGHT-1; source: SelectOldest/SelectOldest.sv; status: unconfirmed, id: S-INVALID-BITS-1; source: SelectOldest/SelectOldest.sv; status: unconfirmed, id: S-PRED-INJECTION-1; source: SelectOldest/MemCommon.scala; status: unconfirmed, id: S-OBS-EXCEPTION-1; source: SelectOldest/SelectOldest.sv; status: out-of-domain

Functional coverage target met: true. Native coverage required: true; review state: complete.

| Native metric | Collection | Hit / found | Zero points | Raw | Effective | Justified | Optional gaps | Target |
|---|---|---:|---:|---:|---:|---:|---:|---|
| line | collected | 3 / 5 | 2 | 60.00% | 100.00% | 2 | 0 | 99% (met) |
| branch | not&#95;collected | 0 / 0 | 0 | — | — | 0 | 0 | — |
| toggle | collected | 1542 / 1542 | 0 | 100.00% | 100.00% | 0 | 0 | 90% (met) |

Coverage artifacts: [/home/piyan/XS/workspace/output/task-000049/workspace/ut&#95;project/results/20261226T054937Z-2458f235/functional-coverage.json](../results/20261226T054937Z-2458f235/functional-coverage.json); [/home/piyan/XS/workspace/output/task-000049/workspace/ut&#95;project/results/20261226T054937Z-2458f235/coverage.html](../results/20261226T054937Z-2458f235/coverage.html); [/home/piyan/XS/workspace/output/task-000049/workspace/ut&#95;project/results/20261226T054937Z-2458f235/native/79cbe06f00080639e454a7e52acc2ebcba8d115faefdd583bd503c09129efeb1/coverage.dat](../results/20261226T054937Z-2458f235/native/79cbe06f00080639e454a7e52acc2ebcba8d115faefdd583bd503c09129efeb1/coverage.dat)

### Scenario-to-case traceability

Each row is a planned contract. Matches are non-selftest cases with a tagged, passed/failed call phase, not proof of native execution or field checking. Raw outcomes are not requirement verdicts; rows can share nodeids.

Maintained contracts: [design](spec/design/SelectOldest.md); [verification](spec/verification/SelectOldest.md); [manual reviews](reviews).

| Scenario | Requirement / basis | Source | Scope / reason | Call-phase cases | Raw outcomes |
|---|---|---|---|---|---|
| S-COMPARE-PRED | R-COMPARE / inferred | [SelectOldest/SelectOldest.sv&#35;L100-L107](../../SelectOldest/SelectOldest.sv#L100-L107) | active | [C4](#case-4), [C22](#case-22) | PASS: 2 |
| S-INTERFACE-COMP | R-INTERFACE / inferred | [SelectOldest/SelectOldest.sv&#35;L2-L98](../../SelectOldest/SelectOldest.sv#L2-L98) | active | [C3](#case-3) | PASS: 1 |
| S-INVALID-CYCLE | R-INVALID-BITS / open | [SelectOldest/SelectOldest.sv&#35;L100-L138](../../SelectOldest/SelectOldest.sv#L100-L138) | active | [C2](#case-2) | PASS: 1 |
| S-LEGAL-DOMAIN | R-LEGAL-DOMAIN / open | [SelectOldest/MemCommon.scala&#35;L195-L234](../../SelectOldest/MemCommon.scala#L195-L234) | deferred / 无 producer 合同，生产可达域未定义；端口压力样本不冒充生产合法；需上游 producer/设计负责人提供合法输入域合同 | No matching call-phase candidates recorded | — |
| S-OBS-EXCEPTION | R-OBS-EXCEPTION / open | [SelectOldest/SelectOldest.sv&#35;L7-L16](../../SelectOldest/SelectOldest.sv#L7-L16) | deferred / 生成端口仅导出 10 位 exceptionVec，未导出 14 位无端口不可驱动/观察；需完整 bundle 字段与消费者合同，由父级/完整 bundle 验证承接 | No matching call-phase candidates recorded | — |
| S-OBS-OTHER | R-OBS-OTHER / open | [SelectOldest/MemCommon.scala&#35;L195-L234](../../SelectOldest/MemCommon.scala#L195-L234) | deferred / 缺完整 gen 类型定义与消费者合同；无法确认是否存在其它 bundle 字段，由父级/完整 bundle 验证承接 | No matching call-phase candidates recorded | — |
| S-PAIR-SELECT | R-SELECT-PAIR / inferred | [SelectOldest/SelectOldest.sv&#35;L100-L138](../../SelectOldest/SelectOldest.sv#L100-L138) | active | [C8](#case-8) | PASS: 1 |
| S-PAYLOAD-ALL | R-PAYLOAD / inferred | [SelectOldest/SelectOldest.sv&#35;L109-L204](../../SelectOldest/SelectOldest.sv#L109-L204) | active | [C1](#case-1), [C23](#case-23) | PASS: 2 |
| S-PAYLOAD-BOUNDARY | R-PAYLOAD / inferred | [SelectOldest/SelectOldest.sv&#35;L109-L204](../../SelectOldest/SelectOldest.sv#L109-L204) | active | [C6](#case-6) | PASS: 1 |
| S-TIE-RIGHT | R-TIE / inferred | [SelectOldest/SelectOldest.sv&#35;L100-L138](../../SelectOldest/SelectOldest.sv#L100-L138) | active | [C7](#case-7), [C24](#case-24) | PASS: 2 |
| S-TREE-OLDEST | R-TREE / inferred | [SelectOldest/MemCommon.scala&#35;L204-L232](../../SelectOldest/MemCommon.scala#L204-L232) | active | [C5](#case-5), [C25](#case-25) | PASS: 2 |
| S-VALID-MASK | R-VALID-OR / inferred | [SelectOldest/SelectOldest.sv&#35;L100-L138](../../SelectOldest/SelectOldest.sv#L100-L138) | active | [C9](#case-9) | PASS: 1 |

### Bug / issue records

Failed case count: 0. Current-run issue record count: 0. Independent root-cause count: not established. Each current failure needs its own CASE report.

### Detailed cases

Look up the exact nodeid in [cases.json](../results/20261226T054937Z-2458f235/cases.json) for full phase fields, capture text and truncation counts. Scenario tags refer to the planned contracts above. Implementation status, accepted stimulus, actual comparisons and per-UID completion are not established by this run receipt. Captured messages are not parsed into comparisons, completion or effective seed evidence. Waveform links do not prove analysis or continued file availability.

<a id="case-1"></a>

<details><summary>C1 · PASS · testbenches/selectoldest/tests/test&#95;api&#95;functional.py::test&#95;all&#95;151&#95;payload&#95;bits&#95;propagate&#95;for&#95;each&#95;winning&#95;lane</summary>

- selftest: false; roles: api; scenario tags: S-PAYLOAD-ALL
- declared_native_seed: 220412; effective native seed: not proved by receipt.
- Native DUT: class: DUTSelectOldest; source: /home/piyan/XS/workspace/output/task-000049/workspace/ut&#95;project/dut/SelectOldest/&#95;&#95;init&#95;&#95;.py; matching build IDs: 79cbe06f00080639e454a7e52acc2ebcba8d115faefdd583bd503c09129efeb1
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01581737515516579 | not recorded |
| call | passed | 0.006380429025739431 | not recorded |
| teardown | passed | 0.01774161704815924 | not recorded |

</details>

<a id="case-2"></a>

<details><summary>C2 · PASS · testbenches/selectoldest/tests/test&#95;api&#95;functional.py::test&#95;all&#95;invalid&#95;output&#95;valid&#95;zero&#95;and&#95;bits&#95;observation&#95;only</summary>

- selftest: false; roles: api; scenario tags: S-INVALID-CYCLE
- declared_native_seed: 220412; effective native seed: not proved by receipt.
- Native DUT: class: DUTSelectOldest; source: /home/piyan/XS/workspace/output/task-000049/workspace/ut&#95;project/dut/SelectOldest/&#95;&#95;init&#95;&#95;.py; matching build IDs: 79cbe06f00080639e454a7e52acc2ebcba8d115faefdd583bd503c09129efeb1
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.015600295038893819 | not recorded |
| call | passed | 0.003096973057836294 | not recorded |
| teardown | passed | 0.01869928906671703 | not recorded |

</details>

<a id="case-3"></a>

<details><summary>C3 · PASS · testbenches/selectoldest/tests/test&#95;api&#95;functional.py::test&#95;combinational&#95;interface&#95;repeat&#95;and&#95;switch</summary>

- selftest: false; roles: api; scenario tags: S-INTERFACE-COMP
- declared_native_seed: 220412; effective native seed: not proved by receipt.
- Native DUT: class: DUTSelectOldest; source: /home/piyan/XS/workspace/output/task-000049/workspace/ut&#95;project/dut/SelectOldest/&#95;&#95;init&#95;&#95;.py; matching build IDs: 79cbe06f00080639e454a7e52acc2ebcba8d115faefdd583bd503c09129efeb1
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.015097992029041052 | not recorded |
| call | passed | 0.005718491971492767 | not recorded |
| teardown | passed | 0.018049568869173527 | not recorded |

</details>

<a id="case-4"></a>

<details><summary>C4 · PASS · testbenches/selectoldest/tests/test&#95;api&#95;functional.py::test&#95;compare&#95;predicate&#95;classes&#95;and&#95;value&#95;boundaries</summary>

- selftest: false; roles: api; scenario tags: S-COMPARE-PRED
- declared_native_seed: 220412; effective native seed: not proved by receipt.
- Native DUT: class: DUTSelectOldest; source: /home/piyan/XS/workspace/output/task-000049/workspace/ut&#95;project/dut/SelectOldest/&#95;&#95;init&#95;&#95;.py; matching build IDs: 79cbe06f00080639e454a7e52acc2ebcba8d115faefdd583bd503c09129efeb1
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.014361967099830508 | not recorded |
| call | passed | 0.0967254750430584 | not recorded |
| teardown | passed | 0.01844235695898533 | not recorded |

</details>

<a id="case-5"></a>

<details><summary>C5 · PASS · testbenches/selectoldest/tests/test&#95;api&#95;functional.py::test&#95;halving&#95;tree&#95;winner&#95;and&#95;group&#95;boundaries</summary>

- selftest: false; roles: api; scenario tags: S-TREE-OLDEST
- declared_native_seed: 220412; effective native seed: not proved by receipt.
- Native DUT: class: DUTSelectOldest; source: /home/piyan/XS/workspace/output/task-000049/workspace/ut&#95;project/dut/SelectOldest/&#95;&#95;init&#95;&#95;.py; matching build IDs: 79cbe06f00080639e454a7e52acc2ebcba8d115faefdd583bd503c09129efeb1
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.014876638073474169 | not recorded |
| call | passed | 0.013120888965204358 | not recorded |
| teardown | passed | 0.017650343012064695 | not recorded |

</details>

<a id="case-6"></a>

<details><summary>C6 · PASS · testbenches/selectoldest/tests/test&#95;api&#95;functional.py::test&#95;payload&#95;field&#95;boundary&#95;patterns&#95;on&#95;selected&#95;lane</summary>

- selftest: false; roles: api; scenario tags: S-PAYLOAD-BOUNDARY
- declared_native_seed: 220412; effective native seed: not proved by receipt.
- Native DUT: class: DUTSelectOldest; source: /home/piyan/XS/workspace/output/task-000049/workspace/ut&#95;project/dut/SelectOldest/&#95;&#95;init&#95;&#95;.py; matching build IDs: 79cbe06f00080639e454a7e52acc2ebcba8d115faefdd583bd503c09129efeb1
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.014206210151314735 | not recorded |
| call | passed | 0.03959086211398244 | not recorded |
| teardown | passed | 0.021181358955800533 | not recorded |

</details>

<a id="case-7"></a>

<details><summary>C7 · PASS · testbenches/selectoldest/tests/test&#95;api&#95;functional.py::test&#95;tie&#95;direction&#95;pair&#95;cross&#95;and&#95;four&#95;way</summary>

- selftest: false; roles: api; scenario tags: S-TIE-RIGHT
- declared_native_seed: 220412; effective native seed: not proved by receipt.
- Native DUT: class: DUTSelectOldest; source: /home/piyan/XS/workspace/output/task-000049/workspace/ut&#95;project/dut/SelectOldest/&#95;&#95;init&#95;&#95;.py; matching build IDs: 79cbe06f00080639e454a7e52acc2ebcba8d115faefdd583bd503c09129efeb1
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.014567140024155378 | not recorded |
| call | passed | 0.007792394142597914 | not recorded |
| teardown | passed | 0.018129026982933283 | not recorded |

</details>

<a id="case-8"></a>

<details><summary>C8 · PASS · testbenches/selectoldest/tests/test&#95;api&#95;functional.py::test&#95;unique&#95;valid&#95;pair&#95;selection</summary>

- selftest: false; roles: api; scenario tags: S-PAIR-SELECT
- declared_native_seed: 220412; effective native seed: not proved by receipt.
- Native DUT: class: DUTSelectOldest; source: /home/piyan/XS/workspace/output/task-000049/workspace/ut&#95;project/dut/SelectOldest/&#95;&#95;init&#95;&#95;.py; matching build IDs: 79cbe06f00080639e454a7e52acc2ebcba8d115faefdd583bd503c09129efeb1
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.011923034908249974 | not recorded |
| call | passed | 0.0153754239436239 | not recorded |
| teardown | passed | 0.018364338902756572 | not recorded |

</details>

<a id="case-9"></a>

<details><summary>C9 · PASS · testbenches/selectoldest/tests/test&#95;api&#95;functional.py::test&#95;valid&#95;mask&#95;exhaustive&#95;or</summary>

- selftest: false; roles: api; scenario tags: S-VALID-MASK
- declared_native_seed: 220412; effective native seed: not proved by receipt.
- Native DUT: class: DUTSelectOldest; source: /home/piyan/XS/workspace/output/task-000049/workspace/ut&#95;project/dut/SelectOldest/&#95;&#95;init&#95;&#95;.py; matching build IDs: 79cbe06f00080639e454a7e52acc2ebcba8d115faefdd583bd503c09129efeb1
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.018400538014248013 | not recorded |
| call | passed | 0.017512595048174262 | not recorded |
| teardown | passed | 0.015202488051727414 | not recorded |

</details>

<a id="case-10"></a>

<details><summary>C10 · PASS · testbenches/selectoldest/tests/test&#95;api&#95;selftest.py::test&#95;emit&#95;accept&#95;response&#95;complete&#95;are&#95;distinct</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 220412; effective native seed: not proved by receipt.
- Native DUT: class: DUTSelectOldest; source: /home/piyan/XS/workspace/output/task-000049/workspace/ut&#95;project/dut/SelectOldest/&#95;&#95;init&#95;&#95;.py; matching build IDs: 79cbe06f00080639e454a7e52acc2ebcba8d115faefdd583bd503c09129efeb1

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01425540097989142 | not recorded |
| call | passed | 0.001656804932281375 | not recorded |
| teardown | passed | 0.014782114187255502 | not recorded |

</details>

<a id="case-11"></a>

<details><summary>C11 · PASS · testbenches/selectoldest/tests/test&#95;api&#95;selftest.py::test&#95;finish&#95;reports&#95;outstanding&#95;emitted&#95;transaction</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 220412; effective native seed: not proved by receipt.
- Native DUT: class: DUTSelectOldest; source: /home/piyan/XS/workspace/output/task-000049/workspace/ut&#95;project/dut/SelectOldest/&#95;&#95;init&#95;&#95;.py; matching build IDs: 79cbe06f00080639e454a7e52acc2ebcba8d115faefdd583bd503c09129efeb1

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.012146033113822341 | not recorded |
| call | passed | 0.0008798739872872829 | not recorded |
| teardown | passed | 0.011757578002288938 | not recorded |

</details>

<a id="case-12"></a>

<details><summary>C12 · PASS · testbenches/selectoldest/tests/test&#95;api&#95;selftest.py::test&#95;minimal&#95;legal&#95;transaction&#95;and&#95;independent&#95;expected</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 220412; effective native seed: not proved by receipt.
- Native DUT: class: DUTSelectOldest; source: /home/piyan/XS/workspace/output/task-000049/workspace/ut&#95;project/dut/SelectOldest/&#95;&#95;init&#95;&#95;.py; matching build IDs: 79cbe06f00080639e454a7e52acc2ebcba8d115faefdd583bd503c09129efeb1

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.013909280067309737 | not recorded |
| call | passed | 0.002115692012012005 | not recorded |
| teardown | passed | 0.012399384984746575 | not recorded |

</details>

<a id="case-13"></a>

<details><summary>C13 · PASS · testbenches/selectoldest/tests/test&#95;api&#95;selftest.py::test&#95;transaction&#95;types&#95;validate&#95;unknown&#95;missing&#95;and&#95;range</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00028113811276853085 | not recorded |
| call | passed | 0.0005613039247691631 | not recorded |
| teardown | passed | 0.0001282859593629837 | not recorded |

</details>

<a id="case-14"></a>

<details><summary>C14 · PASS · testbenches/selectoldest/tests/test&#95;env.py::test&#95;env&#95;lifecycle</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 220412; effective native seed: not proved by receipt.
- Native DUT: class: DUTSelectOldest; source: /home/piyan/XS/workspace/output/task-000049/workspace/ut&#95;project/dut/SelectOldest/&#95;&#95;init&#95;&#95;.py; matching build IDs: 79cbe06f00080639e454a7e52acc2ebcba8d115faefdd583bd503c09129efeb1

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01228395290672779 | not recorded |
| call | passed | 0.0011380240321159363 | not recorded |
| teardown | passed | 0.013632284943014383 | not recorded |

</details>

<a id="case-15"></a>

<details><summary>C15 · PASS · testbenches/selectoldest/tests/test&#95;env&#95;fixture&#95;smoke.py::test&#95;env&#95;fixture&#95;binds&#95;and&#95;idles</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 220412; effective native seed: not proved by receipt.
- Native DUT: class: DUTSelectOldest; source: /home/piyan/XS/workspace/output/task-000049/workspace/ut&#95;project/dut/SelectOldest/&#95;&#95;init&#95;&#95;.py; matching build IDs: 79cbe06f00080639e454a7e52acc2ebcba8d115faefdd583bd503c09129efeb1

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.011935051996260881 | not recorded |
| call | passed | 0.001088764052838087 | not recorded |
| teardown | passed | 0.012566549004986882 | not recorded |

</details>

<a id="case-16"></a>

<details><summary>C16 · PASS · testbenches/selectoldest/tests/test&#95;env&#95;selftest.py::test&#95;bundle&#95;rejects&#95;duplicate&#95;claims&#95;and&#95;bad&#95;payload</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 220412; effective native seed: not proved by receipt.
- Native DUT: class: DUTSelectOldest; source: /home/piyan/XS/workspace/output/task-000049/workspace/ut&#95;project/dut/SelectOldest/&#95;&#95;init&#95;&#95;.py; matching build IDs: 79cbe06f00080639e454a7e52acc2ebcba8d115faefdd583bd503c09129efeb1

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.011578214121982455 | not recorded |
| call | passed | 0.00041747884824872017 | not recorded |
| teardown | passed | 0.011000327998772264 | not recorded |

</details>

<a id="case-17"></a>

<details><summary>C17 · PASS · testbenches/selectoldest/tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;rejects&#95;wrong&#95;payload&#95;field</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 220412; effective native seed: not proved by receipt.
- Native DUT: class: DUTSelectOldest; source: /home/piyan/XS/workspace/output/task-000049/workspace/ut&#95;project/dut/SelectOldest/&#95;&#95;init&#95;&#95;.py; matching build IDs: 79cbe06f00080639e454a7e52acc2ebcba8d115faefdd583bd503c09129efeb1

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01221886114217341 | not recorded |
| call | passed | 0.0005435640923678875 | not recorded |
| teardown | passed | 0.1880022268742323 | not recorded |

</details>

<a id="case-18"></a>

<details><summary>C18 · PASS · testbenches/selectoldest/tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;rejects&#95;wrong&#95;valid</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 220412; effective native seed: not proved by receipt.
- Native DUT: class: DUTSelectOldest; source: /home/piyan/XS/workspace/output/task-000049/workspace/ut&#95;project/dut/SelectOldest/&#95;&#95;init&#95;&#95;.py; matching build IDs: 79cbe06f00080639e454a7e52acc2ebcba8d115faefdd583bd503c09129efeb1

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.012590064899995923 | not recorded |
| call | passed | 0.0005048469174653292 | not recorded |
| teardown | passed | 0.011306450003758073 | not recorded |

</details>

<a id="case-19"></a>

<details><summary>C19 · PASS · testbenches/selectoldest/tests/test&#95;env&#95;selftest.py::test&#95;completion&#95;obligation&#95;detects&#95;unchecked&#95;sample</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 220412; effective native seed: not proved by receipt.
- Native DUT: class: DUTSelectOldest; source: /home/piyan/XS/workspace/output/task-000049/workspace/ut&#95;project/dut/SelectOldest/&#95;&#95;init&#95;&#95;.py; matching build IDs: 79cbe06f00080639e454a7e52acc2ebcba8d115faefdd583bd503c09129efeb1

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.010956075973808765 | not recorded |
| call | passed | 0.0015244220849126577 | not recorded |
| teardown | passed | 0.011057158932089806 | not recorded |

</details>

<a id="case-20"></a>

<details><summary>C20 · PASS · testbenches/selectoldest/tests/test&#95;env&#95;selftest.py::test&#95;oracle&#95;error&#95;algorithm&#95;controls</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 220412; effective native seed: not proved by receipt.
- Native DUT: class: DUTSelectOldest; source: /home/piyan/XS/workspace/output/task-000049/workspace/ut&#95;project/dut/SelectOldest/&#95;&#95;init&#95;&#95;.py; matching build IDs: 79cbe06f00080639e454a7e52acc2ebcba8d115faefdd583bd503c09129efeb1

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01096650306135416 | not recorded |
| call | passed | 0.004479564959183335 | not recorded |
| teardown | passed | 0.011121684918180108 | not recorded |

</details>

<a id="case-21"></a>

<details><summary>C21 · PASS · testbenches/selectoldest/tests/test&#95;env&#95;selftest.py::test&#95;positive&#95;sampling&#95;comparison&#95;and&#95;finish</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 220412; effective native seed: not proved by receipt.
- Native DUT: class: DUTSelectOldest; source: /home/piyan/XS/workspace/output/task-000049/workspace/ut&#95;project/dut/SelectOldest/&#95;&#95;init&#95;&#95;.py; matching build IDs: 79cbe06f00080639e454a7e52acc2ebcba8d115faefdd583bd503c09129efeb1

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.012227175058797002 | not recorded |
| call | passed | 0.003016925184056163 | not recorded |
| teardown | passed | 0.012313217157498002 | not recorded |

</details>

<a id="case-22"></a>

<details><summary>C22 · PASS · testbenches/selectoldest/tests/test&#95;random&#95;functional.py::test&#95;random&#95;compare&#95;predicate&#95;pairs</summary>

- selftest: false; roles: random; scenario tags: S-COMPARE-PRED
- declared_native_seed: 220412; effective native seed: not proved by receipt.
- Native DUT: class: DUTSelectOldest; source: /home/piyan/XS/workspace/output/task-000049/workspace/ut&#95;project/dut/SelectOldest/&#95;&#95;init&#95;&#95;.py; matching build IDs: 79cbe06f00080639e454a7e52acc2ebcba8d115faefdd583bd503c09129efeb1
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.011740333866328001 | not recorded |
| call | passed | 0.024968959856778383 | not recorded |
| teardown | passed | 0.014439242891967297 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 58/58; truncated at capture: false): seed=220412 samples=24 classes=24 distinct&#95;value&#95;pairs=24<br>

</details>

<a id="case-23"></a>

<details><summary>C23 · PASS · testbenches/selectoldest/tests/test&#95;random&#95;functional.py::test&#95;random&#95;payload&#95;propagation</summary>

- selftest: false; roles: random; scenario tags: S-PAYLOAD-ALL
- declared_native_seed: 220412; effective native seed: not proved by receipt.
- Native DUT: class: DUTSelectOldest; source: /home/piyan/XS/workspace/output/task-000049/workspace/ut&#95;project/dut/SelectOldest/&#95;&#95;init&#95;&#95;.py; matching build IDs: 79cbe06f00080639e454a7e52acc2ebcba8d115faefdd583bd503c09129efeb1
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.011746151838451624 | not recorded |
| call | passed | 0.047892586095258594 | not recorded |
| teardown | passed | 0.015492522157728672 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 64/64; truncated at capture: false): seed=220412 samples=48 selected=&#91;0, 1, 2, 3&#93; bits&#95;compared=7248<br>

</details>

<a id="case-24"></a>

<details><summary>C24 · PASS · testbenches/selectoldest/tests/test&#95;random&#95;functional.py::test&#95;random&#95;tie&#95;vectors</summary>

- selftest: false; roles: random; scenario tags: S-TIE-RIGHT
- declared_native_seed: 220412; effective native seed: not proved by receipt.
- Native DUT: class: DUTSelectOldest; source: /home/piyan/XS/workspace/output/task-000049/workspace/ut&#95;project/dut/SelectOldest/&#95;&#95;init&#95;&#95;.py; matching build IDs: 79cbe06f00080639e454a7e52acc2ebcba8d115faefdd583bd503c09129efeb1
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.011910435045138001 | not recorded |
| call | passed | 0.02557278797030449 | not recorded |
| teardown | passed | 0.014672860037535429 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 47/47; truncated at capture: false): seed=220412 samples=24 distinct&#95;tie&#95;triples=24<br>

</details>

<a id="case-25"></a>

<details><summary>C25 · PASS · testbenches/selectoldest/tests/test&#95;random&#95;functional.py::test&#95;random&#95;tree&#95;oldest&#95;selection</summary>

- selftest: false; roles: random; scenario tags: S-TREE-OLDEST
- declared_native_seed: 220412; effective native seed: not proved by receipt.
- Native DUT: class: DUTSelectOldest; source: /home/piyan/XS/workspace/output/task-000049/workspace/ut&#95;project/dut/SelectOldest/&#95;&#95;init&#95;&#95;.py; matching build IDs: 79cbe06f00080639e454a7e52acc2ebcba8d115faefdd583bd503c09129efeb1
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.011664381017908454 | not recorded |
| call | passed | 0.06360812811180949 | not recorded |
| teardown | passed | 0.015133626060560346 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 65/65; truncated at capture: false): seed=220412 samples=64 winners=&#91;0, 1, 2, 3&#93; distinct&#95;triples=226<br>

</details>

### Run provenance and original artifacts

- Recorded runtime: python: /home/piyan/.venvs/ucagent/bin/python; toffee&#95;module: /home/piyan/.venvs/ucagent/lib/python3.12/site-packages/toffee/&#95;&#95;init&#95;&#95;.py; toffee&#95;version: 2.4.1; xcomm&#95;version: 2.1.0
- Recorded selection: keyword: ; markers: ; targets: testbenches/selectoldest/tests
- Recorded exit code: 0 (not a hardware verdict)
- Source-map identity: files: 48; sha256: f4b1027d0d72cd9e5b40e575278634a1519d457f44a71413f200a7b3582909c3
- Receipt signature: 02e2573f41e1705680f90497fbba73d7dd6e7ecb846b6a226d348e4b3cbee342

The receipt and manifest retain source hashes and build identities. Equal requested or declared seeds do not establish identical native stimulus across versions.

- [results/20261226T054937Z-2458f235/cases.json](../results/20261226T054937Z-2458f235/cases.json)
- [results/20261226T054937Z-2458f235/junit.xml](../results/20261226T054937Z-2458f235/junit.xml)
- [results/20261226T054937Z-2458f235/manifest.json](../results/20261226T054937Z-2458f235/manifest.json)
- [results/20261226T054937Z-2458f235/receipt.json](../results/20261226T054937Z-2458f235/receipt.json)
- [results/20261226T054937Z-2458f235/stderr.log](../results/20261226T054937Z-2458f235/stderr.log)
- [results/20261226T054937Z-2458f235/stdout.log](../results/20261226T054937Z-2458f235/stdout.log)

<!-- toffee-ut-summary:end -->
