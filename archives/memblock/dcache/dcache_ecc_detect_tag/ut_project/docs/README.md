
# Verification report

## 当前结论

本任务为 DCacheEccDetect_160 的 full configured scope Toffee UT 验证报告交付，不是硬件签核。当前有效完整运行为 [results/20261225T114333Z-f6a81904](../results/20261225T114333Z-f6a81904)（full_selection=true，requested seed=970141，build bad661cd4216b80a3a1c74dc0a0b036b0751dc90428ec17e255c844b035d846a，receipt signature b6d926ddadba8dd02221cd7da729f88b710a611f9931e244f774fa415543c3da）；逐例结果与精确计数以生成的摘要区、[delivery-summary.json](delivery-summary.json) 及该运行目录的 cases.json/receipt.json 为准，本说明不手写 PASS 计数或覆盖数值。

本阶段核对当前全量的失败清单为空：没有 FAIL/ERROR/UNCERTAIN 节点，因此不建立 docs/bugs/open 下的 CASE 目录，也没有需要逐例对账的 open 报告或缺陷编号；旧轮记录未被改写。整体交付状态为 INCOMPLETE，不能宣称硬件通过。

## 验收范围

- 已执行并 PASS 的 active 场景：S-VALID-GATE、S-COMB-STATELESS、S-NOERR、S-SBE-DATA、S-SBE-PARITY、S-SBE-OVERALL、S-DBE、S-UNDETECTED、S-MISCORRECT、S-MASK-MAP；对应 tests/test_api.py 的定向功能用例与 tests/test_random.py 的随机用例，均驱动真实原生 DUT 并在同拍比较 io_errorMask、io_correctable、io_uncorrectable。
- S-OBS-ERRORMASK（LoadPipe 对 errorMask 的接线与 tag 位序）与 S-PARITY-POS（校验位错误位置未导出）保持 out-of-domain，本层不可观察，由上层/设计负责人承接。
- 设施状态：selftest/selfcheck 节点全部 PASS，驱动、采样、比较与完成性检查未报告设施错误；功能节点均录制了同轮原生波形。

## 已知缺口与未证明范围

- 输入盘点为 document_mode=derive、documents={}，缺少独立 tagCode/utility.Code 定义、接口合同与参数定义；设计规格 10 条要求（REQ-VALID-GATE、REQ-COMB-STATELESS、REQ-NOERR、REQ-SBE-DATA、REQ-SBE-PARITY、REQ-SBE-OVERALL、REQ-DBE、REQ-UNDETECTED、REQ-MISCORRECT、REQ-MASK-MAP）全部 basis=inferred，confirmed=0。全部 PASS 仅证明对推断候选 SECDED 模型与固定合同答案的符合性，不能作为独立正确性证明。
- 静态候选：S-SELF-XOR-MASK 为 ruled-out；S-ERRORMASK-UNWIRED 与 S-SYNDROME-RANGE 为 out-of-domain；S-ENCTAG-WIDTH 为 unconfirmed；没有已确认的 rtl 缺陷，因此不存在可发布的逐例 CASE。
- 原生仿真为 2 态，X/Z 传播不在本轮观察范围；2^43 码字空间未穷举，多比特误纠/未检出边界按 P、S 结果域受控抽样并在规格中披露。

## 覆盖状态

- 功能覆盖：要求=true，当前全量已采集并达到目标（4 个正式组 valid_gate、comb_stateless、secded_class、mask_map 均覆盖且 collection_complete=true）；具体命中见自动摘要区与 functional-coverage.json。
- 原生覆盖：要求=true，已采集并复核，review state=complete 且对应当前签名全量；line 的零点仅为 picker 生成包装器 DCacheEccDetect_160_top.sv 第 31、32 行，已以独立依据标为 justified，其余指标与数值见自动摘要区和 coverage.html；branch 未采集。
- 覆盖审阅引用的运行与当前全量一致，未使用旧回执；若后续更换构建或选择范围，需重新采集与复核。

## 下一步与阻塞

- 需用户/设计负责人提供独立 tagCode 与 utility.Code 定义、接口合同及参数定义后重启，将 10 条 inferred 要求转为 confirmed 并复核。
- 需上层/设计负责人提供完整 dcache/LoadPipe 接线与 tag 纠错观察（OBS-ERRORMASK）以及校验位错误位置诊断合同（OBS-PARITY-POS）。
- 上述外部条件满足前，本报告只完成如实披露的验证结果交付；硬件通过目标未达成。

<!-- toffee-ut-summary:start -->

## ToffeeUT result

**Delivery status: INCOMPLETE**

- Run: [results/20261225T114333Z-f6a81904](../results/20261225T114333Z-f6a81904)
- Full selection: true; requested seed: 970141
- Full machine evidence: [delivery-summary.json](delivery-summary.json)

Counts are exact pytest nodeids. Non-selftest means functional-candidate selection, not proof of implementation or checking. Exit code 0 and coverage hits are not hardware PASS.

| Case population | Total | Raw outcomes |
|---|---:|---|
| all | 35 | PASS: 35 |
| functional | 15 | PASS: 15 |
| selftest | 20 | PASS: 20 |

### Scope and evidence gaps

- Unconfirmed requirements: REQ-VALID-GATE, REQ-COMB-STATELESS, REQ-NOERR, REQ-SBE-DATA, REQ-SBE-PARITY, REQ-SBE-OVERALL, REQ-DBE, REQ-UNDETECTED, REQ-MISCORRECT, REQ-MASK-MAP
- Scope exclusions: S-OBS-ERRORMASK, S-PARITY-POS, static:S-ERRORMASK-UNWIRED, static:S-ENCTAG-WIDTH, static:S-SYNDROME-RANGE
- Static candidates: id: S-SELF-XOR-MASK; source: DCacheEccDetect&#95;160/DCacheEccDetect&#95;160.sv; status: ruled-out, id: S-ERRORMASK-UNWIRED; source: DCacheEccDetect&#95;160/LoadPipe.scala; status: out-of-domain, id: S-ENCTAG-WIDTH; source: DCacheEccDetect&#95;160/LoadPipe.scala; status: unconfirmed, id: S-SYNDROME-RANGE; source: DCacheEccDetect&#95;160/DCacheEccDetect&#95;160.sv; status: out-of-domain

Functional coverage target met: true. Native coverage required: true; review state: complete.

| Native metric | Collection | Hit / found | Zero points | Raw | Effective | Justified | Optional gaps | Target |
|---|---|---:|---:|---:|---:|---:|---:|---|
| line | collected | 3 / 5 | 2 | 60.00% | 100.00% | 2 | 0 | 99% (met) |
| branch | not&#95;collected | 0 / 0 | 0 | — | — | 0 | 0 | — |
| toggle | collected | 167 / 167 | 0 | 100.00% | 100.00% | 0 | 0 | 90% (met) |

Coverage artifacts: [/home/piyan/XS/workspace/output/task-000015/workspace/ut&#95;project/results/20261225T114333Z-f6a81904/functional-coverage.json](../results/20261225T114333Z-f6a81904/functional-coverage.json); [/home/piyan/XS/workspace/output/task-000015/workspace/ut&#95;project/results/20261225T114333Z-f6a81904/coverage.html](../results/20261225T114333Z-f6a81904/coverage.html); [/home/piyan/XS/workspace/output/task-000015/workspace/ut&#95;project/results/20261225T114333Z-f6a81904/native/bad661cd4216b80a3a1c74dc0a0b036b0751dc90428ec17e255c844b035d846a/coverage.dat](../results/20261225T114333Z-f6a81904/native/bad661cd4216b80a3a1c74dc0a0b036b0751dc90428ec17e255c844b035d846a/coverage.dat)

### Scenario-to-case traceability

Each row is a planned contract. Matches are non-selftest cases with a tagged, passed/failed call phase, not proof of native execution or field checking. Raw outcomes are not requirement verdicts; rows can share nodeids.

Maintained contracts: [design](spec/design/DCacheEccDetect_160.md); [verification](spec/verification/DCacheEccDetect_160.md); [manual reviews](reviews).

| Scenario | Requirement / basis | Source | Scope / reason | Call-phase cases | Raw outcomes |
|---|---|---|---|---|---|
| S-COMB-STATELESS | REQ-COMB-STATELESS / inferred | [DCacheEccDetect&#95;160/DCacheEccDetect&#95;160.sv&#35;L2-L46; DCacheEccDetect&#95;160/DCacheEcc.scala&#35;L27-L41](../../DCacheEccDetect_160/DCacheEccDetect_160.sv#L2-L46%3B%20DCacheEccDetect_160%2FDCacheEcc.scala%23L27-L41) | active | [C2](#case-2) | PASS: 1 |
| S-DBE | REQ-DBE / inferred | [DCacheEccDetect&#95;160/DCacheEccDetect&#95;160.sv&#35;L10-L45; DCacheEccDetect&#95;160/DCacheEcc.scala&#35;L36-L40](../../DCacheEccDetect_160/DCacheEccDetect_160.sv#L10-L45%3B%20DCacheEccDetect_160%2FDCacheEcc.scala%23L36-L40) | active | [C1](#case-1) | PASS: 1 |
| S-MASK-MAP | REQ-MASK-MAP / inferred | [DCacheEccDetect&#95;160/DCacheEccDetect&#95;160.sv&#35;L16-L43; DCacheEccDetect&#95;160/DCacheEcc.scala&#35;L36-L40](../../DCacheEccDetect_160/DCacheEccDetect_160.sv#L16-L43%3B%20DCacheEccDetect_160%2FDCacheEcc.scala%23L36-L40) | active | [C3](#case-3), [C32](#case-32) | PASS: 2 |
| S-MISCORRECT | REQ-MISCORRECT / inferred | [DCacheEccDetect&#95;160/DCacheEccDetect&#95;160.sv&#35;L16-L45; DCacheEccDetect&#95;160/DCacheEcc.scala&#35;L36-L40](../../DCacheEccDetect_160/DCacheEccDetect_160.sv#L16-L45%3B%20DCacheEccDetect_160%2FDCacheEcc.scala%23L36-L40) | active | [C5](#case-5), [C34](#case-34) | PASS: 2 |
| S-NOERR | REQ-NOERR / inferred | [DCacheEccDetect&#95;160/DCacheEccDetect&#95;160.sv&#35;L25-L45; DCacheEccDetect&#95;160/DCacheEcc.scala&#35;L36-L40](../../DCacheEccDetect_160/DCacheEccDetect_160.sv#L25-L45%3B%20DCacheEccDetect_160%2FDCacheEcc.scala%23L36-L40) | active | [C6](#case-6), [C4](#case-4), [C33](#case-33) | PASS: 3 |
| S-OBS-ERRORMASK | REQ-MASK-MAP / inferred | [DCacheEccDetect&#95;160/DCacheEccDetect&#95;160.sv&#35;L16-L43; DCacheEccDetect&#95;160/DCacheEcc.scala&#35;L36-L40](../../DCacheEccDetect_160/DCacheEccDetect_160.sv#L16-L43%3B%20DCacheEccDetect_160%2FDCacheEcc.scala%23L36-L40) | out-of-domain / OBS-ERRORMASK：消费者接线/位序映射属上层责任，本 DUT 无对应端口；需提供完整上层接线或独立位序合同后由上层验证 | No matching call-phase candidates recorded | — |
| S-PARITY-POS | REQ-SBE-PARITY / inferred | [DCacheEccDetect&#95;160/DCacheEccDetect&#95;160.sv&#35;L10-L43; DCacheEccDetect&#95;160/DCacheEcc.scala&#35;L36-L40](../../DCacheEccDetect_160/DCacheEccDetect_160.sv#L10-L43%3B%20DCacheEccDetect_160%2FDCacheEcc.scala%23L36-L40) | out-of-domain / OBS-PARITY-POS：端口未导出校验位错误位置，本层不可观察；需独立消费者/诊断合同或新增导出后另行验证 | No matching call-phase candidates recorded | — |
| S-SBE-DATA | REQ-SBE-DATA / inferred | [DCacheEccDetect&#95;160/DCacheEccDetect&#95;160.sv&#35;L10-L43; DCacheEccDetect&#95;160/DCacheEcc.scala&#35;L36-L40](../../DCacheEccDetect_160/DCacheEccDetect_160.sv#L10-L43%3B%20DCacheEccDetect_160%2FDCacheEcc.scala%23L36-L40) | active | [C8](#case-8) | PASS: 1 |
| S-SBE-OVERALL | REQ-SBE-OVERALL / inferred | [DCacheEccDetect&#95;160/DCacheEccDetect&#95;160.sv&#35;L25-L45; DCacheEccDetect&#95;160/DCacheEcc.scala&#35;L36-L40](../../DCacheEccDetect_160/DCacheEccDetect_160.sv#L25-L45%3B%20DCacheEccDetect_160%2FDCacheEcc.scala%23L36-L40) | active | [C7](#case-7) | PASS: 1 |
| S-SBE-PARITY | REQ-SBE-PARITY / inferred | [DCacheEccDetect&#95;160/DCacheEccDetect&#95;160.sv&#35;L10-L43; DCacheEccDetect&#95;160/DCacheEcc.scala&#35;L36-L40](../../DCacheEccDetect_160/DCacheEccDetect_160.sv#L10-L43%3B%20DCacheEccDetect_160%2FDCacheEcc.scala%23L36-L40) | active | [C9](#case-9) | PASS: 1 |
| S-UNDETECTED | REQ-UNDETECTED / inferred | [DCacheEccDetect&#95;160/DCacheEccDetect&#95;160.sv&#35;L25-L45; DCacheEccDetect&#95;160/DCacheEcc.scala&#35;L36-L40](../../DCacheEccDetect_160/DCacheEccDetect_160.sv#L25-L45%3B%20DCacheEccDetect_160%2FDCacheEcc.scala%23L36-L40) | active | [C10](#case-10), [C35](#case-35) | PASS: 2 |
| S-VALID-GATE | REQ-VALID-GATE / inferred | [DCacheEccDetect&#95;160/DCacheEccDetect&#95;160.sv&#35;L34-L45; DCacheEccDetect&#95;160/DCacheEcc.scala&#35;L37-L40](../../DCacheEccDetect_160/DCacheEccDetect_160.sv#L34-L45%3B%20DCacheEccDetect_160%2FDCacheEcc.scala%23L37-L40) | active | [C11](#case-11) | PASS: 1 |

### Bug / issue records

Failed case count: 0. Current-run issue record count: 0. Independent root-cause count: not established. Each current failure needs its own CASE report.

### Detailed cases

Look up the exact nodeid in [cases.json](../results/20261225T114333Z-f6a81904/cases.json) for full phase fields, capture text and truncation counts. Scenario tags refer to the planned contracts above. Implementation status, accepted stimulus, actual comparisons and per-UID completion are not established by this run receipt. Captured messages are not parsed into comparisons, completion or effective seed evidence. Waveform links do not prove analysis or continued file availability.

<a id="case-1"></a>

<details><summary>C1 · PASS · tests/test&#95;api.py::test&#95;api&#95;all&#95;double&#95;bit&#95;error&#95;pairs&#95;are&#95;uncorrectable</summary>

- selftest: false; roles: api; scenario tags: S-DBE
- declared_native_seed: 970141; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccDetect&#95;160; source: /home/piyan/XS/workspace/output/task-000015/workspace/ut&#95;project/dut/DCacheEccDetect&#95;160/&#95;&#95;init&#95;&#95;.py; matching build IDs: bad661cd4216b80a3a1c74dc0a0b036b0751dc90428ec17e255c844b035d846a
- Waveform: [results/20261225T114333Z-f6a81904/waveforms/main/dut-6.fst](../results/20261225T114333Z-f6a81904/waveforms/main/dut-6.fst); DUT: class: DUTDCacheEccDetect&#95;160; source: /home/piyan/XS/workspace/output/task-000015/workspace/ut&#95;project/dut/DCacheEccDetect&#95;160/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.006711775902658701 | not recorded |
| call | passed | 0.4905063940677792 | not recorded |
| teardown | passed | 0.023808965925127268 | not recorded |

</details>

<a id="case-2"></a>

<details><summary>C2 · PASS · tests/test&#95;api.py::test&#95;api&#95;comb&#95;stateless&#95;repeated&#95;and&#95;switching&#95;inputs</summary>

- selftest: false; roles: api; scenario tags: S-COMB-STATELESS
- declared_native_seed: 970141; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccDetect&#95;160; source: /home/piyan/XS/workspace/output/task-000015/workspace/ut&#95;project/dut/DCacheEccDetect&#95;160/&#95;&#95;init&#95;&#95;.py; matching build IDs: bad661cd4216b80a3a1c74dc0a0b036b0751dc90428ec17e255c844b035d846a
- Waveform: [results/20261225T114333Z-f6a81904/waveforms/main/dut-10.fst](../results/20261225T114333Z-f6a81904/waveforms/main/dut-10.fst); DUT: class: DUTDCacheEccDetect&#95;160; source: /home/piyan/XS/workspace/output/task-000015/workspace/ut&#95;project/dut/DCacheEccDetect&#95;160/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.007179332198575139 | not recorded |
| call | passed | 0.05187066085636616 | not recorded |
| teardown | passed | 0.015846916008740664 | not recorded |

</details>

<a id="case-3"></a>

<details><summary>C3 · PASS · tests/test&#95;api.py::test&#95;api&#95;mask&#95;map&#95;and&#95;clearing&#95;rules&#95;over&#95;all&#95;data&#95;bits</summary>

- selftest: false; roles: api; scenario tags: S-MASK-MAP
- declared_native_seed: 970141; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccDetect&#95;160; source: /home/piyan/XS/workspace/output/task-000015/workspace/ut&#95;project/dut/DCacheEccDetect&#95;160/&#95;&#95;init&#95;&#95;.py; matching build IDs: bad661cd4216b80a3a1c74dc0a0b036b0751dc90428ec17e255c844b035d846a
- Waveform: [results/20261225T114333Z-f6a81904/waveforms/main/dut-9.fst](../results/20261225T114333Z-f6a81904/waveforms/main/dut-9.fst); DUT: class: DUTDCacheEccDetect&#95;160; source: /home/piyan/XS/workspace/output/task-000015/workspace/ut&#95;project/dut/DCacheEccDetect&#95;160/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.006995075149461627 | not recorded |
| call | passed | 0.020646473858505487 | not recorded |
| teardown | passed | 0.016953015001490712 | not recorded |

</details>

<a id="case-4"></a>

<details><summary>C4 · PASS · tests/test&#95;api.py::test&#95;api&#95;no&#95;error&#95;codewords&#95;return&#95;zero</summary>

- selftest: false; roles: api; scenario tags: S-NOERR
- declared_native_seed: 970141; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccDetect&#95;160; source: /home/piyan/XS/workspace/output/task-000015/workspace/ut&#95;project/dut/DCacheEccDetect&#95;160/&#95;&#95;init&#95;&#95;.py; matching build IDs: bad661cd4216b80a3a1c74dc0a0b036b0751dc90428ec17e255c844b035d846a
- Waveform: [results/20261225T114333Z-f6a81904/waveforms/main/dut-2.fst](../results/20261225T114333Z-f6a81904/waveforms/main/dut-2.fst); DUT: class: DUTDCacheEccDetect&#95;160; source: /home/piyan/XS/workspace/output/task-000015/workspace/ut&#95;project/dut/DCacheEccDetect&#95;160/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.007304063998162746 | not recorded |
| call | passed | 0.0038453261367976665 | not recorded |
| teardown | passed | 0.01869067898951471 | not recorded |

</details>

<a id="case-5"></a>

<details><summary>C5 · PASS · tests/test&#95;api.py::test&#95;api&#95;odd&#95;multibit&#95;miscorrection&#95;boundaries</summary>

- selftest: false; roles: api; scenario tags: S-MISCORRECT
- declared_native_seed: 970141; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccDetect&#95;160; source: /home/piyan/XS/workspace/output/task-000015/workspace/ut&#95;project/dut/DCacheEccDetect&#95;160/&#95;&#95;init&#95;&#95;.py; matching build IDs: bad661cd4216b80a3a1c74dc0a0b036b0751dc90428ec17e255c844b035d846a
- Waveform: [results/20261225T114333Z-f6a81904/waveforms/main/dut-8.fst](../results/20261225T114333Z-f6a81904/waveforms/main/dut-8.fst); DUT: class: DUTDCacheEccDetect&#95;160; source: /home/piyan/XS/workspace/output/task-000015/workspace/ut&#95;project/dut/DCacheEccDetect&#95;160/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.006672636838629842 | not recorded |
| call | passed | 0.0032630329951643944 | not recorded |
| teardown | passed | 0.044060115003958344 | not recorded |

</details>

<a id="case-6"></a>

<details><summary>C6 · PASS · tests/test&#95;api.py::test&#95;api&#95;offer&#95;receive&#95;first&#95;same&#95;tick&#95;response&#95;and&#95;finish</summary>

- selftest: false; roles: api; scenario tags: S-NOERR
- declared_native_seed: 970141; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccDetect&#95;160; source: /home/piyan/XS/workspace/output/task-000015/workspace/ut&#95;project/dut/DCacheEccDetect&#95;160/&#95;&#95;init&#95;&#95;.py; matching build IDs: bad661cd4216b80a3a1c74dc0a0b036b0751dc90428ec17e255c844b035d846a
- Waveform: [results/20261225T114333Z-f6a81904/waveforms/main/dut-1.fst](../results/20261225T114333Z-f6a81904/waveforms/main/dut-1.fst); DUT: class: DUTDCacheEccDetect&#95;160; source: /home/piyan/XS/workspace/output/task-000015/workspace/ut&#95;project/dut/DCacheEccDetect&#95;160/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.005821636877954006 | not recorded |
| call | passed | 0.0013518740888684988 | not recorded |
| teardown | passed | 0.018107981886714697 | not recorded |

</details>

<a id="case-7"></a>

<details><summary>C7 · PASS · tests/test&#95;api.py::test&#95;api&#95;overall&#95;parity&#95;error&#95;clears&#95;mask</summary>

- selftest: false; roles: api; scenario tags: S-SBE-OVERALL
- declared_native_seed: 970141; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccDetect&#95;160; source: /home/piyan/XS/workspace/output/task-000015/workspace/ut&#95;project/dut/DCacheEccDetect&#95;160/&#95;&#95;init&#95;&#95;.py; matching build IDs: bad661cd4216b80a3a1c74dc0a0b036b0751dc90428ec17e255c844b035d846a
- Waveform: [results/20261225T114333Z-f6a81904/waveforms/main/dut-5.fst](../results/20261225T114333Z-f6a81904/waveforms/main/dut-5.fst); DUT: class: DUTDCacheEccDetect&#95;160; source: /home/piyan/XS/workspace/output/task-000015/workspace/ut&#95;project/dut/DCacheEccDetect&#95;160/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.006638986058533192 | not recorded |
| call | passed | 0.0015842001885175705 | not recorded |
| teardown | passed | 0.01727293594740331 | not recorded |

</details>

<a id="case-8"></a>

<details><summary>C8 · PASS · tests/test&#95;api.py::test&#95;api&#95;single&#95;bit&#95;data&#95;errors&#95;report&#95;one&#95;hot&#95;mask</summary>

- selftest: false; roles: api; scenario tags: S-SBE-DATA
- declared_native_seed: 970141; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccDetect&#95;160; source: /home/piyan/XS/workspace/output/task-000015/workspace/ut&#95;project/dut/DCacheEccDetect&#95;160/&#95;&#95;init&#95;&#95;.py; matching build IDs: bad661cd4216b80a3a1c74dc0a0b036b0751dc90428ec17e255c844b035d846a
- Waveform: [results/20261225T114333Z-f6a81904/waveforms/main/dut-3.fst](../results/20261225T114333Z-f6a81904/waveforms/main/dut-3.fst); DUT: class: DUTDCacheEccDetect&#95;160; source: /home/piyan/XS/workspace/output/task-000015/workspace/ut&#95;project/dut/DCacheEccDetect&#95;160/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00833476590923965 | not recorded |
| call | passed | 0.02482017083093524 | not recorded |
| teardown | passed | 0.019226321950554848 | not recorded |

</details>

<a id="case-9"></a>

<details><summary>C9 · PASS · tests/test&#95;api.py::test&#95;api&#95;single&#95;bit&#95;parity&#95;errors&#95;clear&#95;mask</summary>

- selftest: false; roles: api; scenario tags: S-SBE-PARITY
- declared_native_seed: 970141; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccDetect&#95;160; source: /home/piyan/XS/workspace/output/task-000015/workspace/ut&#95;project/dut/DCacheEccDetect&#95;160/&#95;&#95;init&#95;&#95;.py; matching build IDs: bad661cd4216b80a3a1c74dc0a0b036b0751dc90428ec17e255c844b035d846a
- Waveform: [results/20261225T114333Z-f6a81904/waveforms/main/dut-4.fst](../results/20261225T114333Z-f6a81904/waveforms/main/dut-4.fst); DUT: class: DUTDCacheEccDetect&#95;160; source: /home/piyan/XS/workspace/output/task-000015/workspace/ut&#95;project/dut/DCacheEccDetect&#95;160/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.006776310037821531 | not recorded |
| call | passed | 0.004151571076363325 | not recorded |
| teardown | passed | 0.016589944018051028 | not recorded |

</details>

<a id="case-10"></a>

<details><summary>C10 · PASS · tests/test&#95;api.py::test&#95;api&#95;undetected&#95;even&#95;multibit&#95;errors&#95;match&#95;no&#95;error</summary>

- selftest: false; roles: api; scenario tags: S-UNDETECTED
- declared_native_seed: 970141; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccDetect&#95;160; source: /home/piyan/XS/workspace/output/task-000015/workspace/ut&#95;project/dut/DCacheEccDetect&#95;160/&#95;&#95;init&#95;&#95;.py; matching build IDs: bad661cd4216b80a3a1c74dc0a0b036b0751dc90428ec17e255c844b035d846a
- Waveform: [results/20261225T114333Z-f6a81904/waveforms/main/dut-7.fst](../results/20261225T114333Z-f6a81904/waveforms/main/dut-7.fst); DUT: class: DUTDCacheEccDetect&#95;160; source: /home/piyan/XS/workspace/output/task-000015/workspace/ut&#95;project/dut/DCacheEccDetect&#95;160/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.008545569842681289 | not recorded |
| call | passed | 0.0023429689463227987 | not recorded |
| teardown | passed | 0.0179535080678761 | not recorded |

</details>

<a id="case-11"></a>

<details><summary>C11 · PASS · tests/test&#95;api.py::test&#95;api&#95;valid&#95;gate&#95;zeroes&#95;all&#95;outputs&#95;for&#95;every&#95;class</summary>

- selftest: false; roles: api; scenario tags: S-VALID-GATE
- declared_native_seed: 970141; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccDetect&#95;160; source: /home/piyan/XS/workspace/output/task-000015/workspace/ut&#95;project/dut/DCacheEccDetect&#95;160/&#95;&#95;init&#95;&#95;.py; matching build IDs: bad661cd4216b80a3a1c74dc0a0b036b0751dc90428ec17e255c844b035d846a
- Waveform: [results/20261225T114333Z-f6a81904/waveforms/main/dut-0.fst](../results/20261225T114333Z-f6a81904/waveforms/main/dut-0.fst); DUT: class: DUTDCacheEccDetect&#95;160; source: /home/piyan/XS/workspace/output/task-000015/workspace/ut&#95;project/dut/DCacheEccDetect&#95;160/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01184469205327332 | not recorded |
| call | passed | 0.0050584611017256975 | not recorded |
| teardown | passed | 0.015391807071864605 | not recorded |

</details>

<a id="case-12"></a>

<details><summary>C12 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;bundle&#95;binds&#95;real&#95;exported&#95;ports</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 970141; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccDetect&#95;160; source: /home/piyan/XS/workspace/output/task-000015/workspace/ut&#95;project/dut/DCacheEccDetect&#95;160/&#95;&#95;init&#95;&#95;.py; matching build IDs: bad661cd4216b80a3a1c74dc0a0b036b0751dc90428ec17e255c844b035d846a

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0044314980041235685 | not recorded |
| call | passed | 0.000714446883648634 | not recorded |
| teardown | passed | 0.004613087046891451 | not recorded |

</details>

<a id="case-13"></a>

<details><summary>C13 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;bundle&#95;rejects&#95;direction&#95;mismatch</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00011180201545357704 | not recorded |
| call | passed | 0.00019814702682197094 | not recorded |
| teardown | passed | 9.497604332864285e-05 | not recorded |

</details>

<a id="case-14"></a>

<details><summary>C14 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;bundle&#95;rejects&#95;extra&#95;exported&#95;port</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00010827905498445034 | not recorded |
| call | passed | 0.0001940529327839613 | not recorded |
| teardown | passed | 9.494693949818611e-05 | not recorded |

</details>

<a id="case-15"></a>

<details><summary>C15 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;bundle&#95;rejects&#95;missing&#95;port</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00015181908383965492 | not recorded |
| call | passed | 0.0002824959810823202 | not recorded |
| teardown | passed | 0.00013275700621306896 | not recorded |

</details>

<a id="case-16"></a>

<details><summary>C16 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;bundle&#95;rejects&#95;width&#95;mismatch</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00010553095489740372 | not recorded |
| call | passed | 0.0002145769540220499 | not recorded |
| teardown | passed | 9.740912355482578e-05 | not recorded |

</details>

<a id="case-17"></a>

<details><summary>C17 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;drive&#95;inputs&#95;requires&#95;exact&#95;fields&#95;no&#95;zero&#95;fill</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00010019890032708645 | not recorded |
| call | passed | 0.0002288480754941702 | not recorded |
| teardown | passed | 9.59630124270916e-05 | not recorded |

</details>

<a id="case-18"></a>

<details><summary>C18 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;port&#95;ownership&#95;rejects&#95;conflicts&#95;and&#95;output&#95;claim</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 9.796000085771084e-05 | not recorded |
| call | passed | 0.00037301378324627876 | not recorded |
| teardown | passed | 0.0001097510103136301 | not recorded |

</details>

<a id="case-19"></a>

<details><summary>C19 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;rejects&#95;observed&#95;input&#95;mismatch</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00012794393114745617 | not recorded |
| call | passed | 0.0001906829420477152 | not recorded |
| teardown | passed | 0.00017463788390159607 | not recorded |

</details>

<a id="case-20"></a>

<details><summary>C20 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;rejects&#95;single&#95;wrong&#95;field&#91;wrong&#95;correctable&#93;</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00023165508173406124 | not recorded |
| call | passed | 0.0002498431131243706 | not recorded |
| teardown | passed | 0.00014217314310371876 | not recorded |

</details>

<a id="case-21"></a>

<details><summary>C21 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;rejects&#95;single&#95;wrong&#95;field&#91;wrong&#95;mask&#95;bit&#93;</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0003334539942443371 | not recorded |
| call | passed | 0.00032062199898064137 | not recorded |
| teardown | passed | 0.00016007688827812672 | not recorded |

</details>

<a id="case-22"></a>

<details><summary>C22 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;rejects&#95;single&#95;wrong&#95;field&#91;wrong&#95;uncorrectable&#93;</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00023010908626019955 | not recorded |
| call | passed | 0.00023359199985861778 | not recorded |
| teardown | passed | 0.00013727392069995403 | not recorded |

</details>

<a id="case-23"></a>

<details><summary>C23 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;coverage&#95;selfcheck&#95;auxiliary&#95;group</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0001882708165794611 | not recorded |
| call | passed | 0.004878059960901737 | not recorded |
| teardown | passed | 0.00013034604489803314 | not recorded |

</details>

<a id="case-24"></a>

<details><summary>C24 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;comb&#95;evaluation&#95;matches&#95;candidate&#95;oracle</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 970141; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccDetect&#95;160; source: /home/piyan/XS/workspace/output/task-000015/workspace/ut&#95;project/dut/DCacheEccDetect&#95;160/&#95;&#95;init&#95;&#95;.py; matching build IDs: bad661cd4216b80a3a1c74dc0a0b036b0751dc90428ec17e255c844b035d846a

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0064272950403392315 | not recorded |
| call | passed | 0.001752561191096902 | not recorded |
| teardown | passed | 0.005359953036531806 | not recorded |

</details>

<a id="case-25"></a>

<details><summary>C25 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;finish&#95;detects&#95;outstanding&#95;obligation</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 970141; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccDetect&#95;160; source: /home/piyan/XS/workspace/output/task-000015/workspace/ut&#95;project/dut/DCacheEccDetect&#95;160/&#95;&#95;init&#95;&#95;.py; matching build IDs: bad661cd4216b80a3a1c74dc0a0b036b0751dc90428ec17e255c844b035d846a

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.005970444064587355 | not recorded |
| call | passed | 0.0006512280087918043 | not recorded |
| teardown | passed | 0.004625912057235837 | not recorded |

</details>

<a id="case-26"></a>

<details><summary>C26 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;gating&#95;and&#95;obligation&#95;conservation</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 970141; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccDetect&#95;160; source: /home/piyan/XS/workspace/output/task-000015/workspace/ut&#95;project/dut/DCacheEccDetect&#95;160/&#95;&#95;init&#95;&#95;.py; matching build IDs: bad661cd4216b80a3a1c74dc0a0b036b0751dc90428ec17e255c844b035d846a

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.005194322904571891 | not recorded |
| call | passed | 0.0018055429682135582 | not recorded |
| teardown | passed | 0.005503416992723942 | not recorded |

</details>

<a id="case-27"></a>

<details><summary>C27 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;rejects&#95;event&#95;tick&#95;mismatch</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00015499000437557697 | not recorded |
| call | passed | 0.00031103985384106636 | not recorded |
| teardown | passed | 0.00011699204333126545 | not recorded |

</details>

<a id="case-28"></a>

<details><summary>C28 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;rejects&#95;second&#95;input&#95;driver&#95;claim</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 970141; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccDetect&#95;160; source: /home/piyan/XS/workspace/output/task-000015/workspace/ut&#95;project/dut/DCacheEccDetect&#95;160/&#95;&#95;init&#95;&#95;.py; matching build IDs: bad661cd4216b80a3a1c74dc0a0b036b0751dc90428ec17e255c844b035d846a

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.005268431967124343 | not recorded |
| call | passed | 0.0011751360725611448 | not recorded |
| teardown | passed | 0.08747639995999634 | not recorded |

</details>

<a id="case-29"></a>

<details><summary>C29 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;single&#95;bit&#95;error&#95;snapshot&#95;and&#95;mask</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 970141; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccDetect&#95;160; source: /home/piyan/XS/workspace/output/task-000015/workspace/ut&#95;project/dut/DCacheEccDetect&#95;160/&#95;&#95;init&#95;&#95;.py; matching build IDs: bad661cd4216b80a3a1c74dc0a0b036b0751dc90428ec17e255c844b035d846a

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00544113595969975 | not recorded |
| call | passed | 0.001384573057293892 | not recorded |
| teardown | passed | 0.005208426853641868 | not recorded |

</details>

<a id="case-30"></a>

<details><summary>C30 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;offer&#95;receive&#95;separates&#95;emission&#95;acceptance&#95;response&#95;and&#95;finish</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 970141; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccDetect&#95;160; source: /home/piyan/XS/workspace/output/task-000015/workspace/ut&#95;project/dut/DCacheEccDetect&#95;160/&#95;&#95;init&#95;&#95;.py; matching build IDs: bad661cd4216b80a3a1c74dc0a0b036b0751dc90428ec17e255c844b035d846a

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.008829454891383648 | not recorded |
| call | passed | 0.0020980210974812508 | not recorded |
| teardown | passed | 0.0055915131233632565 | not recorded |

</details>

<a id="case-31"></a>

<details><summary>C31 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;request&#95;and&#95;response&#95;validation&#95;rejects&#95;missing&#95;unknown&#95;and&#95;illegal&#95;fields</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00015126517973840237 | not recorded |
| call | passed | 0.0005588650237768888 | not recorded |
| teardown | passed | 0.00018730806186795235 | not recorded |

</details>

<a id="case-32"></a>

<details><summary>C32 · PASS · tests/test&#95;random.py::test&#95;random&#95;mask&#95;map&#95;combinations</summary>

- selftest: false; roles: random; scenario tags: S-MASK-MAP
- declared_native_seed: 970141; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccDetect&#95;160; source: /home/piyan/XS/workspace/output/task-000015/workspace/ut&#95;project/dut/DCacheEccDetect&#95;160/&#95;&#95;init&#95;&#95;.py; matching build IDs: bad661cd4216b80a3a1c74dc0a0b036b0751dc90428ec17e255c844b035d846a
- Waveform: [results/20261225T114333Z-f6a81904/waveforms/main/dut-14.fst](../results/20261225T114333Z-f6a81904/waveforms/main/dut-14.fst); DUT: class: DUTDCacheEccDetect&#95;160; source: /home/piyan/XS/workspace/output/task-000015/workspace/ut&#95;project/dut/DCacheEccDetect&#95;160/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.006666388129815459 | not recorded |
| call | passed | 0.11606391496025026 | not recorded |
| teardown | passed | 0.016233669128268957 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 144/144; truncated at capture: false): RANDOM&#95;S&#95;MASK&#95;MAP seed=970141 data&#95;bit&#95;samples=108 distinct&#95;bits=36 syndrome&#95;samples=128 distinct&#95;syndromes=64 mask&#95;classes=&#91;&&#35;x27;one&#95;hot&&#35;x27;, &&#35;x27;zero&&#35;x27;&#93;<br>

</details>

<a id="case-33"></a>

<details><summary>C33 · PASS · tests/test&#95;random.py::test&#95;random&#95;no&#95;error&#95;codewords&#95;return&#95;zero</summary>

- selftest: false; roles: random; scenario tags: S-NOERR
- declared_native_seed: 970141; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccDetect&#95;160; source: /home/piyan/XS/workspace/output/task-000015/workspace/ut&#95;project/dut/DCacheEccDetect&#95;160/&#95;&#95;init&#95;&#95;.py; matching build IDs: bad661cd4216b80a3a1c74dc0a0b036b0751dc90428ec17e255c844b035d846a
- Waveform: [results/20261225T114333Z-f6a81904/waveforms/main/dut-11.fst](../results/20261225T114333Z-f6a81904/waveforms/main/dut-11.fst); DUT: class: DUTDCacheEccDetect&#95;160; source: /home/piyan/XS/workspace/output/task-000015/workspace/ut&#95;project/dut/DCacheEccDetect&#95;160/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.007953122025355697 | not recorded |
| call | passed | 0.14696287619881332 | not recorded |
| teardown | passed | 0.028059008065611124 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 58/58; truncated at capture: false): RANDOM&#95;S&#95;NOERR seed=970141 samples=256 patterns=&#91;&&#35;x27;mixed&&#35;x27;&#93;<br>

</details>

<a id="case-34"></a>

<details><summary>C34 · PASS · tests/test&#95;random.py::test&#95;random&#95;odd&#95;multibit&#95;miscorrection&#95;boundaries</summary>

- selftest: false; roles: random; scenario tags: S-MISCORRECT
- declared_native_seed: 970141; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccDetect&#95;160; source: /home/piyan/XS/workspace/output/task-000015/workspace/ut&#95;project/dut/DCacheEccDetect&#95;160/&#95;&#95;init&#95;&#95;.py; matching build IDs: bad661cd4216b80a3a1c74dc0a0b036b0751dc90428ec17e255c844b035d846a
- Waveform: [results/20261225T114333Z-f6a81904/waveforms/main/dut-13.fst](../results/20261225T114333Z-f6a81904/waveforms/main/dut-13.fst); DUT: class: DUTDCacheEccDetect&#95;160; source: /home/piyan/XS/workspace/output/task-000015/workspace/ut&#95;project/dut/DCacheEccDetect&#95;160/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.008554429048672318 | not recorded |
| call | passed | 0.13515726989135146 | not recorded |
| teardown | passed | 0.016277357935905457 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 135/135; truncated at capture: false): RANDOM&#95;S&#95;MISCORRECT seed=970141 samples=256 classes=&#91;&&#35;x27;data&&#35;x27;, &&#35;x27;out&#95;of&#95;range&&#35;x27;, &&#35;x27;parity&&#35;x27;, &&#35;x27;zero&&#35;x27;&#93; distinct&#95;syndromes=64 distinct&#95;masks=37<br>

</details>

<a id="case-35"></a>

<details><summary>C35 · PASS · tests/test&#95;random.py::test&#95;random&#95;undetected&#95;multibit&#95;errors&#95;match&#95;no&#95;error</summary>

- selftest: false; roles: random; scenario tags: S-UNDETECTED
- declared_native_seed: 970141; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccDetect&#95;160; source: /home/piyan/XS/workspace/output/task-000015/workspace/ut&#95;project/dut/DCacheEccDetect&#95;160/&#95;&#95;init&#95;&#95;.py; matching build IDs: bad661cd4216b80a3a1c74dc0a0b036b0751dc90428ec17e255c844b035d846a
- Waveform: [results/20261225T114333Z-f6a81904/waveforms/main/dut-12.fst](../results/20261225T114333Z-f6a81904/waveforms/main/dut-12.fst); DUT: class: DUTDCacheEccDetect&#95;160; source: /home/piyan/XS/workspace/output/task-000015/workspace/ut&#95;project/dut/DCacheEccDetect&#95;160/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.007000882178544998 | not recorded |
| call | passed | 0.12747739092446864 | not recorded |
| teardown | passed | 0.021799511974677444 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 62/62; truncated at capture: false): RANDOM&#95;S&#95;UNDETECTED seed=970141 samples=192 weights=&#91;4, 6, 8&#93;<br>

</details>

### Run provenance and original artifacts

- Recorded runtime: python: /home/piyan/.venvs/ucagent/bin/python; toffee&#95;module: /home/piyan/.venvs/ucagent/lib/python3.12/site-packages/toffee/&#95;&#95;init&#95;&#95;.py; toffee&#95;version: 2.4.1; xcomm&#95;version: 2.1.0
- Recorded selection: keyword: ; markers: ; targets: tests
- Recorded exit code: 0 (not a hardware verdict)
- Source-map identity: files: 46; sha256: b76014b7903f72c46e7a84a4ba8d71b3238a819fb4b2919af29f85860d0793c0
- Receipt signature: b6d926ddadba8dd02221cd7da729f88b710a611f9931e244f774fa415543c3da

The receipt and manifest retain source hashes and build identities. Equal requested or declared seeds do not establish identical native stimulus across versions.

- [results/20261225T114333Z-f6a81904/cases.json](../results/20261225T114333Z-f6a81904/cases.json)
- [results/20261225T114333Z-f6a81904/junit.xml](../results/20261225T114333Z-f6a81904/junit.xml)
- [results/20261225T114333Z-f6a81904/manifest.json](../results/20261225T114333Z-f6a81904/manifest.json)
- [results/20261225T114333Z-f6a81904/receipt.json](../results/20261225T114333Z-f6a81904/receipt.json)
- [results/20261225T114333Z-f6a81904/stderr.log](../results/20261225T114333Z-f6a81904/stderr.log)
- [results/20261225T114333Z-f6a81904/stdout.log](../results/20261225T114333Z-f6a81904/stdout.log)

<!-- toffee-ut-summary:end -->
