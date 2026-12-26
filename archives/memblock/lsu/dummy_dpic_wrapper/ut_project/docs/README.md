
# DummyDPICWrapper_LrScEvent 验证报告

## 当前结论与交付范围

当前有效完整运行是 `results/20261226T051627Z-0df7b77c`（`full_selection=true`，requested seed 472562，签名 `e6586845418b3a58e908aa1e5e159c994154c86e5f1337ad9266361e3b761cf4`）。40 个精确 pytest nodeid 的原始判定无 FAIL/ERROR/UNCERTAIN：7 个非 selftest 功能候选用例（`tests/test_basic_api_functional.py`）核对 6 个 active 场景的输入引脚链与候选使能 `enable = io_valid & ~reset` 比较，33 个为设施自检。当前没有失败节点，因此不建 `docs/bugs/open/` CASE 目录，也没有缺陷报告或 BUG 记录。整体交付状态为 **INCOMPLETE**：设施自检 PASS 只证明事务 API 准入、单沿发射、输入快照与义务结清，不等于 DUT 功能证明或硬件通过。

## 已知 gap 与未证明范围

- 全部需求 R-LRSC-001..007 及 5 个行为族的 expected 均为 `inferred/open`：`document_mode=derive`、`documents={}`，没有启动时提供的独立需求或接口文档；`docs/spec/design/DummyDPICWrapper_LrScEvent.md` 与 `docs/spec/verification/DummyDPICWrapper_LrScEvent.md` 的合同保持 inferred，未确认为独立正确性证明。
- 当前原生构建 `results/build-20261226T042345Z-884b92a9` 的 `rtl_defines=[]` 未编入 `DIFFTEST` 分支（`DummyDPICWrapper_LrScEvent/DiffExtLrScEvent.v#L15-L31` 被编译掉），无测试侧 DPI-C 桩，DUT 无输出端口；`env.dpi_observation_available=False` 且 `require_dpi_observation()` 抛 `DpiObservationUnavailable`。因此 DPI 调用次数、调用时刻、`io_success`/`io_coreid` 实参回执以及“零调用”观察均不可观察（Q1/Q2/Q5/Q6），不得以输入链 PASS 代替。
- S-LRSC-MACRO-CONFIG 与 S-LRSC-MACRO-BRANCH 仍为 `deferred`（Q1：目标宏配置与权威 `DifftestMacros.svh` 来源未确认；当前仅有 `ut_project/rtl_include/DifftestMacros.svh` 的 UT 构建闭包桩，不定义 `CONFIG_DIFFTEST_*`）。
- 其余未确认项：Q2 LrScEvent bundle 定义与 coreid 宽度/高位语义、Q3 `io_bits_valid` 语义、Q4 独立需求与复位约定、Q5 `byte`/`uint8_t` 类型边界、Q6 采样竞争、Q8 父级 `control.enable`；S-LRSC-PARENT-CTRLEN 与 S-LRSC-CONSUMER-EFFECT 为 `out-of-domain`（分别由父级实例/绑定合同与 difftest 运行库承接）。
- 静态候选见 `docs/reviews/DummyDPICWrapper_LrScEvent-static-review.md`：3 个 `unconfirmed`（S-LRSC-VALID-1、S-LRSC-COREID-TYPE-1、S-LRSC-MACRO-1）与 2 个 `out-of-domain`（S-LRSC-VALID-2、S-LRSC-CTRLEN-1）；无 `rtl` 分类，未生成 BUG/CASE。

## 覆盖要求、采集与复核

- 功能覆盖：要求 goal 100%；已在当前 run 采集 `results/20261226T051627Z-0df7b77c/functional-coverage.json`，5 个活动组（`lrscevent.call_on`、`no_call`、`reset_gate`、`payload`、`valid_field`）goal_met=true；`macro_branch`/`macro_config` 保留 goal 100 但按 Q1 延迟不实例化、不采样。各 bin 仅代表输入引脚与候选 enable 判据的可观察域比较，不表示观察到 DPI 调用回执。
- 原生覆盖：`line_coverage_required=true`，已采集并复核 `complete`（`results/20261226T051627Z-0df7b77c/native/ed2afe69e92bef83061c809d832a025d7734ff2ebd58e5293ed12a06cc44628b/coverage.dat`）：line 有效覆盖 100%，2 个零点位于构建工具自动生成顶层 `ut_project/dut/DummyDPICWrapper_LrScEvent/DummyDPICWrapper_LrScEvent_top.sv#L33-L34` 的仿真结束钩子，已按不适用登记 justified；toggle 100%；branch 未采集。复核依据见 `docs/reviews/DummyDPICWrapper_LrScEvent-stage-evidence.md`。

## 设施状态与下一步

- 设施状态：33 个自检 PASS 覆盖事务 API 准入/拒绝、单沿发射与快照、bundle 端口绑定、checker 单错控制、覆盖一致性与原生 fixture；这些只证明验证设施可用与输入链闭合，不证明 DUT 功能正确。
- 下一步：请需求/设计负责人确认独立 LrScEvent 接口与 bundle 合同（Q2/Q3/Q4/Q5）、目标宏配置与权威 `DifftestMacros.svh` 及构建配方（Q1）、父级 `control.enable` 与 difftest 消费者实现（Q8/O-LRSC-CONSUMER）。取得 Q1 后重建启用 `DIFFTEST` 的原生构建并接入测试侧 `v_difftest_LrScEvent` 桩，按原场景 completion 复验 DPI 调用次数/时刻/实参与零调用观察，并完成 `macro_branch`/`macro_config` 成对构建复验。

<!-- toffee-ut-summary:start -->

## ToffeeUT result

**Delivery status: INCOMPLETE**

- Run: [results/20261226T051627Z-0df7b77c](../results/20261226T051627Z-0df7b77c)
- Full selection: true; requested seed: 472562
- Full machine evidence: [delivery-summary.json](delivery-summary.json)

Counts are exact pytest nodeids. Non-selftest means functional-candidate selection, not proof of implementation or checking. Exit code 0 and coverage hits are not hardware PASS.

| Case population | Total | Raw outcomes |
|---|---:|---|
| all | 40 | PASS: 40 |
| functional | 7 | PASS: 7 |
| selftest | 33 | PASS: 33 |

### Scope and evidence gaps

- Unconfirmed requirements: R-LRSC-001, R-LRSC-002, R-LRSC-003, R-LRSC-004, R-LRSC-005, R-LRSC-006, R-LRSC-007
- Scope exclusions: S-LRSC-MACRO-CONFIG, S-LRSC-MACRO-BRANCH, S-LRSC-PARENT-CTRLEN, S-LRSC-CONSUMER-EFFECT, static:S-LRSC-VALID-1, static:S-LRSC-VALID-2, static:S-LRSC-COREID-TYPE-1, static:S-LRSC-MACRO-1, static:S-LRSC-CTRLEN-1
- Static candidates: id: S-LRSC-VALID-1; source: DummyDPICWrapper&#95;LrScEvent/DiffExtLrScEvent.v; status: unconfirmed, id: S-LRSC-VALID-2; source: DummyDPICWrapper&#95;LrScEvent/DPIC.scala; status: out-of-domain, id: S-LRSC-COREID-TYPE-1; source: DummyDPICWrapper&#95;LrScEvent/DiffExtLrScEvent.v; status: unconfirmed, id: S-LRSC-MACRO-1; source: DummyDPICWrapper&#95;LrScEvent/DiffExtLrScEvent.v; status: unconfirmed, id: S-LRSC-CTRLEN-1; source: DummyDPICWrapper&#95;LrScEvent/DPIC.scala; status: out-of-domain

Functional coverage target met: true. Native coverage required: true; review state: complete.

| Native metric | Collection | Hit / found | Zero points | Raw | Effective | Justified | Optional gaps | Target |
|---|---|---:|---:|---:|---:|---:|---:|---|
| line | collected | 3 / 5 | 2 | 60.00% | 100.00% | 2 | 0 | 99% (met) |
| branch | not&#95;collected | 0 / 0 | 0 | — | — | 0 | 0 | — |
| toggle | collected | 38 / 38 | 0 | 100.00% | 100.00% | 0 | 0 | 90% (met) |

Coverage artifacts: [/home/piyan/XS/workspace/output/task-000050/workspace/ut&#95;project/results/20261226T051627Z-0df7b77c/functional-coverage.json](../results/20261226T051627Z-0df7b77c/functional-coverage.json); [/home/piyan/XS/workspace/output/task-000050/workspace/ut&#95;project/results/20261226T051627Z-0df7b77c/coverage.html](../results/20261226T051627Z-0df7b77c/coverage.html); [/home/piyan/XS/workspace/output/task-000050/workspace/ut&#95;project/results/20261226T051627Z-0df7b77c/native/ed2afe69e92bef83061c809d832a025d7734ff2ebd58e5293ed12a06cc44628b/coverage.dat](../results/20261226T051627Z-0df7b77c/native/ed2afe69e92bef83061c809d832a025d7734ff2ebd58e5293ed12a06cc44628b/coverage.dat)

### Scenario-to-case traceability

Each row is a planned contract. Matches are non-selftest cases with a tagged, passed/failed call phase, not proof of native execution or field checking. Raw outcomes are not requirement verdicts; rows can share nodeids.

Maintained contracts: [design](spec/design/DummyDPICWrapper_LrScEvent.md); [verification](spec/verification/DummyDPICWrapper_LrScEvent.md); [manual reviews](reviews).

| Scenario | Requirement / basis | Source | Scope / reason | Call-phase cases | Raw outcomes |
|---|---|---|---|---|---|
| S-LRSC-CALL-CONTINUOUS | R-LRSC-001 / inferred | [DummyDPICWrapper&#95;LrScEvent/DiffExtLrScEvent.v&#35;L25-L28](../../DummyDPICWrapper_LrScEvent/DiffExtLrScEvent.v#L25-L28) | active | [C1](#case-1) | PASS: 1 |
| S-LRSC-CALL-ON | R-LRSC-001 / inferred | [DummyDPICWrapper&#95;LrScEvent/DiffExtLrScEvent.v&#35;L25-L28](../../DummyDPICWrapper_LrScEvent/DiffExtLrScEvent.v#L25-L28) | active | [C2](#case-2) | PASS: 1 |
| S-LRSC-CONSUMER-EFFECT | R-LRSC-004 / inferred | [DummyDPICWrapper&#95;LrScEvent/DiffExtLrScEvent.v&#35;L19-L22](../../DummyDPICWrapper_LrScEvent/DiffExtLrScEvent.v#L19-L22) | out-of-domain / O-LRSC-CONSUMER：v&#95;difftest&#95;LrScEvent 的 C/C++ 实现（difftest-dpic.h、DUT&#95;BUF、diffstate&#95;buffer）未提供；属 difftest 运行库责任。 | No matching call-phase candidates recorded | — |
| S-LRSC-MACRO-BRANCH | R-LRSC-006 / inferred | [DummyDPICWrapper&#95;LrScEvent/DiffExtLrScEvent.v&#35;L2-L31](../../DummyDPICWrapper_LrScEvent/DiffExtLrScEvent.v#L2-L31) | deferred / 需在非目标宏配置下重新原生构建，且受 Q1 头文件与构建配方未确认阻塞；补法为确认配置后按宏组合分别构建、施加相同激励并与目标构建成对比较；承接方工程构建/操作者与运行阶段。 | No matching call-phase candidates recorded | — |
| S-LRSC-MACRO-CONFIG | R-LRSC-007 / open | [pending-owner-and-build-config](../../pending-owner-and-build-config) | deferred / Q1：未登记 ut&#95;native&#95;build&#95;recipe，DifftestMacros.svh 在工作区缺失且目标宏配置未确认（绑定样本含 --fpga-platform 可能对应 CONFIG&#95;DIFFTEST&#95;FPGA）；补法为请用户/设计负责人提供目标宏配置与受控头文件位置；承接方用户/设计负责人/工程构建。 | No matching call-phase candidates recorded | — |
| S-LRSC-NO-CALL | R-LRSC-002 / inferred | [DummyDPICWrapper&#95;LrScEvent/DummyDPICWrapper&#95;LrScEvent.sv&#35;L11-L17](../../DummyDPICWrapper_LrScEvent/DummyDPICWrapper_LrScEvent.sv#L11-L17) | active | [C3](#case-3) | PASS: 1 |
| S-LRSC-PARENT-CTRLEN | R-LRSC-001 / inferred | [DummyDPICWrapper&#95;LrScEvent/DiffExtLrScEvent.v&#35;L25-L28](../../DummyDPICWrapper_LrScEvent/DiffExtLrScEvent.v#L25-L28) | out-of-domain / O-LRSC-CTRLEN：control.enable 无本层端口，属父级实例与绑定合同责任（Q8）；不扩大本层范围也不降低本层关于 io&#95;valid/reset 的候选检查。 | No matching call-phase candidates recorded | — |
| S-LRSC-PAYLOAD | R-LRSC-004 / inferred | [DummyDPICWrapper&#95;LrScEvent/DiffExtLrScEvent.v&#35;L19-L22](../../DummyDPICWrapper_LrScEvent/DiffExtLrScEvent.v#L19-L22) | active | [C4](#case-4) | PASS: 1 |
| S-LRSC-RESET-GATE | R-LRSC-005 / inferred | [DummyDPICWrapper&#95;LrScEvent/DummyDPICWrapper&#95;LrScEvent.sv&#35;L11-L17](../../DummyDPICWrapper_LrScEvent/DummyDPICWrapper_LrScEvent.sv#L11-L17) | active | [C6](#case-6) | PASS: 1 |
| S-LRSC-VALID-IGNORED | R-LRSC-003 / inferred | [DummyDPICWrapper&#95;LrScEvent/DiffExtLrScEvent.v&#35;L7-L28](../../DummyDPICWrapper_LrScEvent/DiffExtLrScEvent.v#L7-L28) | active | [C7](#case-7) | PASS: 1 |

### Bug / issue records

Failed case count: 0. Current-run issue record count: 0. Independent root-cause count: not established. Each current failure needs its own CASE report.

### Detailed cases

Look up the exact nodeid in [cases.json](../results/20261226T051627Z-0df7b77c/cases.json) for full phase fields, capture text and truncation counts. Scenario tags refer to the planned contracts above. Implementation status, accepted stimulus, actual comparisons and per-UID completion are not established by this run receipt. Captured messages are not parsed into comparisons, completion or effective seed evidence. Waveform links do not prove analysis or continued file availability.

<a id="case-1"></a>

<details><summary>C1 · PASS · tests/test&#95;basic&#95;api&#95;functional.py::test&#95;api&#95;call&#95;continuous&#95;observable&#95;sequence</summary>

- selftest: false; roles: api; scenario tags: S-LRSC-CALL-CONTINUOUS
- declared_native_seed: 472562; effective native seed: not proved by receipt.
- Native DUT: class: DUTDummyDPICWrapper&#95;LrScEvent; source: /home/piyan/XS/workspace/output/task-000050/workspace/ut&#95;project/dut/DummyDPICWrapper&#95;LrScEvent/&#95;&#95;init&#95;&#95;.py; matching build IDs: ed2afe69e92bef83061c809d832a025d7734ff2ebd58e5293ed12a06cc44628b
- Waveform: [results/20261226T051627Z-0df7b77c/waveforms/main/dut-1.fst](../results/20261226T051627Z-0df7b77c/waveforms/main/dut-1.fst); DUT: class: DUTDummyDPICWrapper&#95;LrScEvent; source: /home/piyan/XS/workspace/output/task-000050/workspace/ut&#95;project/dut/DummyDPICWrapper&#95;LrScEvent/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.006423014914616942 | not recorded |
| call | passed | 0.005131750134751201 | not recorded |
| teardown | passed | 0.006851743906736374 | not recorded |

</details>

<a id="case-2"></a>

<details><summary>C2 · PASS · tests/test&#95;basic&#95;api&#95;functional.py::test&#95;api&#95;call&#95;on&#95;observable&#95;sequence</summary>

- selftest: false; roles: api; scenario tags: S-LRSC-CALL-ON
- declared_native_seed: 472562; effective native seed: not proved by receipt.
- Native DUT: class: DUTDummyDPICWrapper&#95;LrScEvent; source: /home/piyan/XS/workspace/output/task-000050/workspace/ut&#95;project/dut/DummyDPICWrapper&#95;LrScEvent/&#95;&#95;init&#95;&#95;.py; matching build IDs: ed2afe69e92bef83061c809d832a025d7734ff2ebd58e5293ed12a06cc44628b
- Waveform: [results/20261226T051627Z-0df7b77c/waveforms/main/dut-0.fst](../results/20261226T051627Z-0df7b77c/waveforms/main/dut-0.fst); DUT: class: DUTDummyDPICWrapper&#95;LrScEvent; source: /home/piyan/XS/workspace/output/task-000050/workspace/ut&#95;project/dut/DummyDPICWrapper&#95;LrScEvent/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.017166053876280785 | not recorded |
| call | passed | 0.0051067189779132605 | not recorded |
| teardown | passed | 0.006649340968579054 | not recorded |

</details>

<a id="case-3"></a>

<details><summary>C3 · PASS · tests/test&#95;basic&#95;api&#95;functional.py::test&#95;api&#95;no&#95;call&#95;observable&#95;sequence</summary>

- selftest: false; roles: api; scenario tags: S-LRSC-NO-CALL
- declared_native_seed: 472562; effective native seed: not proved by receipt.
- Native DUT: class: DUTDummyDPICWrapper&#95;LrScEvent; source: /home/piyan/XS/workspace/output/task-000050/workspace/ut&#95;project/dut/DummyDPICWrapper&#95;LrScEvent/&#95;&#95;init&#95;&#95;.py; matching build IDs: ed2afe69e92bef83061c809d832a025d7734ff2ebd58e5293ed12a06cc44628b
- Waveform: [results/20261226T051627Z-0df7b77c/waveforms/main/dut-2.fst](../results/20261226T051627Z-0df7b77c/waveforms/main/dut-2.fst); DUT: class: DUTDummyDPICWrapper&#95;LrScEvent; source: /home/piyan/XS/workspace/output/task-000050/workspace/ut&#95;project/dut/DummyDPICWrapper&#95;LrScEvent/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.006080745020881295 | not recorded |
| call | passed | 0.004367228131741285 | not recorded |
| teardown | passed | 0.005649238126352429 | not recorded |

</details>

<a id="case-4"></a>

<details><summary>C4 · PASS · tests/test&#95;basic&#95;api&#95;functional.py::test&#95;api&#95;payload&#95;observable&#95;sequence</summary>

- selftest: false; roles: api; scenario tags: S-LRSC-PAYLOAD
- declared_native_seed: 472562; effective native seed: not proved by receipt.
- Native DUT: class: DUTDummyDPICWrapper&#95;LrScEvent; source: /home/piyan/XS/workspace/output/task-000050/workspace/ut&#95;project/dut/DummyDPICWrapper&#95;LrScEvent/&#95;&#95;init&#95;&#95;.py; matching build IDs: ed2afe69e92bef83061c809d832a025d7734ff2ebd58e5293ed12a06cc44628b
- Waveform: [results/20261226T051627Z-0df7b77c/waveforms/main/dut-3.fst](../results/20261226T051627Z-0df7b77c/waveforms/main/dut-3.fst); DUT: class: DUTDummyDPICWrapper&#95;LrScEvent; source: /home/piyan/XS/workspace/output/task-000050/workspace/ut&#95;project/dut/DummyDPICWrapper&#95;LrScEvent/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.005882298108190298 | not recorded |
| call | passed | 0.007201570086181164 | not recorded |
| teardown | passed | 0.00706672016531229 | not recorded |

</details>

<a id="case-5"></a>

<details><summary>C5 · PASS · tests/test&#95;basic&#95;api&#95;functional.py::test&#95;api&#95;rejects&#95;illegal&#95;requests&#95;before&#95;issue</summary>

- selftest: false; roles: api; scenario tags: —
- declared_native_seed: 472562; effective native seed: not proved by receipt.
- Native DUT: class: DUTDummyDPICWrapper&#95;LrScEvent; source: /home/piyan/XS/workspace/output/task-000050/workspace/ut&#95;project/dut/DummyDPICWrapper&#95;LrScEvent/&#95;&#95;init&#95;&#95;.py; matching build IDs: ed2afe69e92bef83061c809d832a025d7734ff2ebd58e5293ed12a06cc44628b
- Waveform: [results/20261226T051627Z-0df7b77c/waveforms/main/dut-6.fst](../results/20261226T051627Z-0df7b77c/waveforms/main/dut-6.fst); DUT: class: DUTDummyDPICWrapper&#95;LrScEvent; source: /home/piyan/XS/workspace/output/task-000050/workspace/ut&#95;project/dut/DummyDPICWrapper&#95;LrScEvent/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0064986702054739 | not recorded |
| call | passed | 0.002476094989106059 | not recorded |
| teardown | passed | 0.005531159928068519 | not recorded |

</details>

<a id="case-6"></a>

<details><summary>C6 · PASS · tests/test&#95;basic&#95;api&#95;functional.py::test&#95;api&#95;reset&#95;gate&#95;observable&#95;sequence</summary>

- selftest: false; roles: api; scenario tags: S-LRSC-RESET-GATE
- declared_native_seed: 472562; effective native seed: not proved by receipt.
- Native DUT: class: DUTDummyDPICWrapper&#95;LrScEvent; source: /home/piyan/XS/workspace/output/task-000050/workspace/ut&#95;project/dut/DummyDPICWrapper&#95;LrScEvent/&#95;&#95;init&#95;&#95;.py; matching build IDs: ed2afe69e92bef83061c809d832a025d7734ff2ebd58e5293ed12a06cc44628b
- Waveform: [results/20261226T051627Z-0df7b77c/waveforms/main/dut-4.fst](../results/20261226T051627Z-0df7b77c/waveforms/main/dut-4.fst); DUT: class: DUTDummyDPICWrapper&#95;LrScEvent; source: /home/piyan/XS/workspace/output/task-000050/workspace/ut&#95;project/dut/DummyDPICWrapper&#95;LrScEvent/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0058364542201161385 | not recorded |
| call | passed | 0.003037363989278674 | not recorded |
| teardown | passed | 0.005770496092736721 | not recorded |

</details>

<a id="case-7"></a>

<details><summary>C7 · PASS · tests/test&#95;basic&#95;api&#95;functional.py::test&#95;api&#95;valid&#95;field&#95;characterization&#95;sequence</summary>

- selftest: false; roles: api; scenario tags: S-LRSC-VALID-IGNORED
- declared_native_seed: 472562; effective native seed: not proved by receipt.
- Native DUT: class: DUTDummyDPICWrapper&#95;LrScEvent; source: /home/piyan/XS/workspace/output/task-000050/workspace/ut&#95;project/dut/DummyDPICWrapper&#95;LrScEvent/&#95;&#95;init&#95;&#95;.py; matching build IDs: ed2afe69e92bef83061c809d832a025d7734ff2ebd58e5293ed12a06cc44628b
- Waveform: [results/20261226T051627Z-0df7b77c/waveforms/main/dut-5.fst](../results/20261226T051627Z-0df7b77c/waveforms/main/dut-5.fst); DUT: class: DUTDummyDPICWrapper&#95;LrScEvent; source: /home/piyan/XS/workspace/output/task-000050/workspace/ut&#95;project/dut/DummyDPICWrapper&#95;LrScEvent/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0063514739740639925 | not recorded |
| call | passed | 0.002568364143371582 | not recorded |
| teardown | passed | 0.005477639148011804 | not recorded |

</details>

<a id="case-8"></a>

<details><summary>C8 · PASS · tests/test&#95;basic&#95;api&#95;selftest.py::test&#95;env&#95;rejects&#95;bad&#95;fields&#95;before&#95;issue</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 472562; effective native seed: not proved by receipt.
- Native DUT: class: DUTDummyDPICWrapper&#95;LrScEvent; source: /home/piyan/XS/workspace/output/task-000050/workspace/ut&#95;project/dut/DummyDPICWrapper&#95;LrScEvent/&#95;&#95;init&#95;&#95;.py; matching build IDs: ed2afe69e92bef83061c809d832a025d7734ff2ebd58e5293ed12a06cc44628b

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.005401605973020196 | not recorded |
| call | passed | 0.001745173940435052 | not recorded |
| teardown | passed | 0.0037611890584230423 | not recorded |

</details>

<a id="case-9"></a>

<details><summary>C9 · PASS · tests/test&#95;basic&#95;api&#95;selftest.py::test&#95;env&#95;rejects&#95;bad&#95;request&#95;objects&#95;without&#95;issue</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 472562; effective native seed: not proved by receipt.
- Native DUT: class: DUTDummyDPICWrapper&#95;LrScEvent; source: /home/piyan/XS/workspace/output/task-000050/workspace/ut&#95;project/dut/DummyDPICWrapper&#95;LrScEvent/&#95;&#95;init&#95;&#95;.py; matching build IDs: ed2afe69e92bef83061c809d832a025d7734ff2ebd58e5293ed12a06cc44628b

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.006813945947214961 | not recorded |
| call | passed | 0.000779998954385519 | not recorded |
| teardown | passed | 0.07956723682582378 | not recorded |

</details>

<a id="case-10"></a>

<details><summary>C10 · PASS · tests/test&#95;basic&#95;api&#95;selftest.py::test&#95;exchange&#95;semantics&#95;distinguish&#95;issue&#95;sample&#95;response&#95;end</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 472562; effective native seed: not proved by receipt.
- Native DUT: class: DUTDummyDPICWrapper&#95;LrScEvent; source: /home/piyan/XS/workspace/output/task-000050/workspace/ut&#95;project/dut/DummyDPICWrapper&#95;LrScEvent/&#95;&#95;init&#95;&#95;.py; matching build IDs: ed2afe69e92bef83061c809d832a025d7734ff2ebd58e5293ed12a06cc44628b

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.005284596933051944 | not recorded |
| call | passed | 0.002163196913897991 | not recorded |
| teardown | passed | 0.003840724006295204 | not recorded |

</details>

<a id="case-11"></a>

<details><summary>C11 · PASS · tests/test&#95;basic&#95;api&#95;selftest.py::test&#95;minimal&#95;legal&#95;call&#95;continuous&#95;sequence</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 472562; effective native seed: not proved by receipt.
- Native DUT: class: DUTDummyDPICWrapper&#95;LrScEvent; source: /home/piyan/XS/workspace/output/task-000050/workspace/ut&#95;project/dut/DummyDPICWrapper&#95;LrScEvent/&#95;&#95;init&#95;&#95;.py; matching build IDs: ed2afe69e92bef83061c809d832a025d7734ff2ebd58e5293ed12a06cc44628b

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.005064405966550112 | not recorded |
| call | passed | 0.0036227370146661997 | not recorded |
| teardown | passed | 0.004813152132555842 | not recorded |

</details>

<a id="case-12"></a>

<details><summary>C12 · PASS · tests/test&#95;basic&#95;api&#95;selftest.py::test&#95;minimal&#95;legal&#95;call&#95;on&#95;sequence</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 472562; effective native seed: not proved by receipt.
- Native DUT: class: DUTDummyDPICWrapper&#95;LrScEvent; source: /home/piyan/XS/workspace/output/task-000050/workspace/ut&#95;project/dut/DummyDPICWrapper&#95;LrScEvent/&#95;&#95;init&#95;&#95;.py; matching build IDs: ed2afe69e92bef83061c809d832a025d7734ff2ebd58e5293ed12a06cc44628b

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0055044060572981834 | not recorded |
| call | passed | 0.0019467580132186413 | not recorded |
| teardown | passed | 0.0037394200917333364 | not recorded |

</details>

<a id="case-13"></a>

<details><summary>C13 · PASS · tests/test&#95;basic&#95;api&#95;selftest.py::test&#95;minimal&#95;legal&#95;no&#95;call&#95;sequence</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 472562; effective native seed: not proved by receipt.
- Native DUT: class: DUTDummyDPICWrapper&#95;LrScEvent; source: /home/piyan/XS/workspace/output/task-000050/workspace/ut&#95;project/dut/DummyDPICWrapper&#95;LrScEvent/&#95;&#95;init&#95;&#95;.py; matching build IDs: ed2afe69e92bef83061c809d832a025d7734ff2ebd58e5293ed12a06cc44628b

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.007163097150623798 | not recorded |
| call | passed | 0.004282132023945451 | not recorded |
| teardown | passed | 0.0039563849568367004 | not recorded |

</details>

<a id="case-14"></a>

<details><summary>C14 · PASS · tests/test&#95;basic&#95;api&#95;selftest.py::test&#95;minimal&#95;legal&#95;payload&#95;sequence</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 472562; effective native seed: not proved by receipt.
- Native DUT: class: DUTDummyDPICWrapper&#95;LrScEvent; source: /home/piyan/XS/workspace/output/task-000050/workspace/ut&#95;project/dut/DummyDPICWrapper&#95;LrScEvent/&#95;&#95;init&#95;&#95;.py; matching build IDs: ed2afe69e92bef83061c809d832a025d7734ff2ebd58e5293ed12a06cc44628b

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.005337686976417899 | not recorded |
| call | passed | 0.0051981189753860235 | not recorded |
| teardown | passed | 0.003912142012268305 | not recorded |

</details>

<a id="case-15"></a>

<details><summary>C15 · PASS · tests/test&#95;basic&#95;api&#95;selftest.py::test&#95;minimal&#95;legal&#95;reset&#95;gate&#95;sequence</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 472562; effective native seed: not proved by receipt.
- Native DUT: class: DUTDummyDPICWrapper&#95;LrScEvent; source: /home/piyan/XS/workspace/output/task-000050/workspace/ut&#95;project/dut/DummyDPICWrapper&#95;LrScEvent/&#95;&#95;init&#95;&#95;.py; matching build IDs: ed2afe69e92bef83061c809d832a025d7734ff2ebd58e5293ed12a06cc44628b

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.005069320788607001 | not recorded |
| call | passed | 0.0023887758143246174 | not recorded |
| teardown | passed | 0.0039801220409572124 | not recorded |

</details>

<a id="case-16"></a>

<details><summary>C16 · PASS · tests/test&#95;basic&#95;api&#95;selftest.py::test&#95;minimal&#95;legal&#95;valid&#95;field&#95;sequence</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 472562; effective native seed: not proved by receipt.
- Native DUT: class: DUTDummyDPICWrapper&#95;LrScEvent; source: /home/piyan/XS/workspace/output/task-000050/workspace/ut&#95;project/dut/DummyDPICWrapper&#95;LrScEvent/&#95;&#95;init&#95;&#95;.py; matching build IDs: ed2afe69e92bef83061c809d832a025d7734ff2ebd58e5293ed12a06cc44628b

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.005111000966280699 | not recorded |
| call | passed | 0.001959084067493677 | not recorded |
| teardown | passed | 0.003677481086924672 | not recorded |

</details>

<a id="case-17"></a>

<details><summary>C17 · PASS · tests/test&#95;basic&#95;api&#95;selftest.py::test&#95;request&#95;from&#95;mapping&#95;exact&#95;fields&#95;and&#95;errors</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00017914711497724056 | not recorded |
| call | passed | 0.0003447202034294605 | not recorded |
| teardown | passed | 0.00013312394730746746 | not recorded |

</details>

<a id="case-18"></a>

<details><summary>C18 · PASS · tests/test&#95;basic&#95;api&#95;selftest.py::test&#95;request&#95;legal&#95;domain&#95;validation</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0001225089654326439 | not recorded |
| call | passed | 0.0005810260772705078 | not recorded |
| teardown | passed | 0.00012279488146305084 | not recorded |

</details>

<a id="case-19"></a>

<details><summary>C19 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;bundle&#95;aliased&#95;physical&#95;ports&#95;are&#95;rejected</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00016903202049434185 | not recorded |
| call | passed | 0.0004525170661509037 | not recorded |
| teardown | passed | 0.0001599311362951994 | not recorded |

</details>

<a id="case-20"></a>

<details><summary>C20 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;bundle&#95;binds&#95;real&#95;dut&#95;ports</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 472562; effective native seed: not proved by receipt.
- Native DUT: class: DUTDummyDPICWrapper&#95;LrScEvent; source: /home/piyan/XS/workspace/output/task-000050/workspace/ut&#95;project/dut/DummyDPICWrapper&#95;LrScEvent/&#95;&#95;init&#95;&#95;.py; matching build IDs: ed2afe69e92bef83061c809d832a025d7734ff2ebd58e5293ed12a06cc44628b

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.005040866089984775 | not recorded |
| call | passed | 0.0007930130232125521 | not recorded |
| teardown | passed | 0.00381338014267385 | not recorded |

</details>

<a id="case-21"></a>

<details><summary>C21 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;bundle&#95;drive&#95;requires&#95;complete&#95;fields</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00016506807878613472 | not recorded |
| call | passed | 0.0004424529615789652 | not recorded |
| teardown | passed | 0.00015802308917045593 | not recorded |

</details>

<a id="case-22"></a>

<details><summary>C22 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;bundle&#95;extra&#95;actual&#95;port&#95;is&#95;rejected</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00017927796579897404 | not recorded |
| call | passed | 0.00035778596065938473 | not recorded |
| teardown | passed | 0.00015753391198813915 | not recorded |

</details>

<a id="case-23"></a>

<details><summary>C23 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;bundle&#95;missing&#95;port&#95;is&#95;rejected</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0001968930009752512 | not recorded |
| call | passed | 0.001157035818323493 | not recorded |
| teardown | passed | 0.00017343112267553806 | not recorded |

</details>

<a id="case-24"></a>

<details><summary>C24 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;bundle&#95;width&#95;mismatch&#95;is&#95;rejected</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00016197608783841133 | not recorded |
| call | passed | 0.0006784410215914249 | not recorded |
| teardown | passed | 0.00016309088096022606 | not recorded |

</details>

<a id="case-25"></a>

<details><summary>C25 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;bundle&#95;wrong&#95;direction&#95;is&#95;rejected</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0002018690574914217 | not recorded |
| call | passed | 0.0004580388776957989 | not recorded |
| teardown | passed | 0.0002053829375654459 | not recorded |

</details>

<a id="case-26"></a>

<details><summary>C26 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;declared&#95;ownership&#95;is&#95;disjoint&#95;and&#95;complete</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0002521330025047064 | not recorded |
| call | passed | 0.00022830907255411148 | not recorded |
| teardown | passed | 0.0001648678444325924 | not recorded |

</details>

<a id="case-27"></a>

<details><summary>C27 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;duplicate&#95;owner&#95;claim&#95;is&#95;rejected</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0001614140346646309 | not recorded |
| call | passed | 0.000539455097168684 | not recorded |
| teardown | passed | 0.00018195505253970623 | not recorded |

</details>

<a id="case-28"></a>

<details><summary>C28 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;ownership&#95;rejects&#95;duplicate&#95;declared&#95;owner</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.000166015001013875 | not recorded |
| call | passed | 0.0003234120085835457 | not recorded |
| teardown | passed | 0.00018041301518678665 | not recorded |

</details>

<a id="case-29"></a>

<details><summary>C29 · PASS · tests/test&#95;coverage&#95;selftest.py::test&#95;coverage&#95;consistency&#95;report&#95;ok</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0001765929628163576 | not recorded |
| call | passed | 0.0010183630511164665 | not recorded |
| teardown | passed | 0.00016111694276332855 | not recorded |

</details>

<a id="case-30"></a>

<details><summary>C30 · PASS · tests/test&#95;coverage&#95;selftest.py::test&#95;coverage&#95;edge&#95;classification&#95;and&#95;sampling&#95;rules</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00016002310439944267 | not recorded |
| call | passed | 0.0010740370489656925 | not recorded |
| teardown | passed | 0.00016514305025339127 | not recorded |

</details>

<a id="case-31"></a>

<details><summary>C31 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;single&#95;error&#95;controls</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00014686305075883865 | not recorded |
| call | passed | 0.0006804629229009151 | not recorded |
| teardown | passed | 0.00012012803927063942 | not recorded |

</details>

<a id="case-32"></a>

<details><summary>C32 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;duplicate&#95;driver&#95;claim&#95;rejected&#95;by&#95;execution</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 472562; effective native seed: not proved by receipt.
- Native DUT: class: DUTDummyDPICWrapper&#95;LrScEvent; source: /home/piyan/XS/workspace/output/task-000050/workspace/ut&#95;project/dut/DummyDPICWrapper&#95;LrScEvent/&#95;&#95;init&#95;&#95;.py; matching build IDs: ed2afe69e92bef83061c809d832a025d7734ff2ebd58e5293ed12a06cc44628b

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.004070532973855734 | not recorded |
| call | passed | 0.0010005689691752195 | not recorded |
| teardown | passed | 0.0031106651294976473 | not recorded |

</details>

<a id="case-33"></a>

<details><summary>C33 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;dpi&#95;observation&#95;boundary&#95;is&#95;explicit</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 472562; effective native seed: not proved by receipt.
- Native DUT: class: DUTDummyDPICWrapper&#95;LrScEvent; source: /home/piyan/XS/workspace/output/task-000050/workspace/ut&#95;project/dut/DummyDPICWrapper&#95;LrScEvent/&#95;&#95;init&#95;&#95;.py; matching build IDs: ed2afe69e92bef83061c809d832a025d7734ff2ebd58e5293ed12a06cc44628b

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.005806397181004286 | not recorded |
| call | passed | 0.0005691379774361849 | not recorded |
| teardown | passed | 0.004193807020783424 | not recorded |

</details>

<a id="case-34"></a>

<details><summary>C34 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;fixture&#95;positive&#95;sequence</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 472562; effective native seed: not proved by receipt.
- Native DUT: class: DUTDummyDPICWrapper&#95;LrScEvent; source: /home/piyan/XS/workspace/output/task-000050/workspace/ut&#95;project/dut/DummyDPICWrapper&#95;LrScEvent/&#95;&#95;init&#95;&#95;.py; matching build IDs: ed2afe69e92bef83061c809d832a025d7734ff2ebd58e5293ed12a06cc44628b

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.006493930937722325 | not recorded |
| call | passed | 0.002806992968544364 | not recorded |
| teardown | passed | 0.004283580929040909 | not recorded |

</details>

<a id="case-35"></a>

<details><summary>C35 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;lost&#95;observation&#95;is&#95;reported&#95;without&#95;clearing</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 472562; effective native seed: not proved by receipt.
- Native DUT: class: DUTDummyDPICWrapper&#95;LrScEvent; source: /home/piyan/XS/workspace/output/task-000050/workspace/ut&#95;project/dut/DummyDPICWrapper&#95;LrScEvent/&#95;&#95;init&#95;&#95;.py; matching build IDs: ed2afe69e92bef83061c809d832a025d7734ff2ebd58e5293ed12a06cc44628b

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0072842310182750225 | not recorded |
| call | passed | 0.0016878570895642042 | not recorded |
| teardown | passed | 0.003692328929901123 | not recorded |

</details>

<a id="case-36"></a>

<details><summary>C36 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;manual&#95;lifecycle&#95;releases&#95;cleanly</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 472562; effective native seed: not proved by receipt.
- Native DUT: class: DUTDummyDPICWrapper&#95;LrScEvent; source: /home/piyan/XS/workspace/output/task-000050/workspace/ut&#95;project/dut/DummyDPICWrapper&#95;LrScEvent/&#95;&#95;init&#95;&#95;.py; matching build IDs: ed2afe69e92bef83061c809d832a025d7734ff2ebd58e5293ed12a06cc44628b

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.004578979918733239 | not recorded |
| call | passed | 0.0026431980077177286 | not recorded |
| teardown | passed | 0.003819224890321493 | not recorded |

</details>

<a id="case-37"></a>

<details><summary>C37 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;positive&#95;payload&#95;boundaries</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 472562; effective native seed: not proved by receipt.
- Native DUT: class: DUTDummyDPICWrapper&#95;LrScEvent; source: /home/piyan/XS/workspace/output/task-000050/workspace/ut&#95;project/dut/DummyDPICWrapper&#95;LrScEvent/&#95;&#95;init&#95;&#95;.py; matching build IDs: ed2afe69e92bef83061c809d832a025d7734ff2ebd58e5293ed12a06cc44628b

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.005697387037798762 | not recorded |
| call | passed | 0.006114954827353358 | not recorded |
| teardown | passed | 0.00414207112044096 | not recorded |

</details>

<a id="case-38"></a>

<details><summary>C38 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;monitor&#95;snapshot&#95;shape&#95;error&#95;control</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00012765196152031422 | not recorded |
| call | passed | 0.00022459193132817745 | not recorded |
| teardown | passed | 0.00011191004887223244 | not recorded |

</details>

<a id="case-39"></a>

<details><summary>C39 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;request&#95;validation&#95;single&#95;error&#95;controls</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00011766096577048302 | not recorded |
| call | passed | 0.00020520715042948723 | not recorded |
| teardown | passed | 0.00012475787661969662 | not recorded |

</details>

<a id="case-40"></a>

<details><summary>C40 · PASS · tests/test&#95;native&#95;fixture&#95;selftest.py::test&#95;native&#95;dut&#95;fixture</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 472562; effective native seed: not proved by receipt.
- Native DUT: class: DUTDummyDPICWrapper&#95;LrScEvent; source: /home/piyan/XS/workspace/output/task-000050/workspace/ut&#95;project/dut/DummyDPICWrapper&#95;LrScEvent/&#95;&#95;init&#95;&#95;.py; matching build IDs: ed2afe69e92bef83061c809d832a025d7734ff2ebd58e5293ed12a06cc44628b

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.003968704957515001 | not recorded |
| call | passed | 0.00026929681189358234 | not recorded |
| teardown | passed | 0.0031489399261772633 | not recorded |

</details>

### Run provenance and original artifacts

- Recorded runtime: python: /home/piyan/.venvs/ucagent/bin/python; toffee&#95;module: /home/piyan/.venvs/ucagent/lib/python3.12/site-packages/toffee/&#95;&#95;init&#95;&#95;.py; toffee&#95;version: 2.4.1; xcomm&#95;version: 2.1.0
- Recorded selection: keyword: ; markers: ; targets: tests
- Recorded exit code: 0 (not a hardware verdict)
- Source-map identity: files: 47; sha256: 17a7676f70b4daab0d46c49ca14fa5728ccf25b5855907367dfe028bd976407c
- Receipt signature: e6586845418b3a58e908aa1e5e159c994154c86e5f1337ad9266361e3b761cf4

The receipt and manifest retain source hashes and build identities. Equal requested or declared seeds do not establish identical native stimulus across versions.

- [results/20261226T051627Z-0df7b77c/cases.json](../results/20261226T051627Z-0df7b77c/cases.json)
- [results/20261226T051627Z-0df7b77c/junit.xml](../results/20261226T051627Z-0df7b77c/junit.xml)
- [results/20261226T051627Z-0df7b77c/manifest.json](../results/20261226T051627Z-0df7b77c/manifest.json)
- [results/20261226T051627Z-0df7b77c/receipt.json](../results/20261226T051627Z-0df7b77c/receipt.json)
- [results/20261226T051627Z-0df7b77c/stderr.log](../results/20261226T051627Z-0df7b77c/stderr.log)
- [results/20261226T051627Z-0df7b77c/stdout.log](../results/20261226T051627Z-0df7b77c/stdout.log)

<!-- toffee-ut-summary:end -->
