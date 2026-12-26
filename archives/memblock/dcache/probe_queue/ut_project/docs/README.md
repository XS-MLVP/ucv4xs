
# ProbeQueue 独立单元验证报告

## 当前结论

本轮 ProbeQueue 独立 UT 的当前有效完整运行为 `results/20261225T134724Z-af3cf9b2`（`full_selection=true`，请求 seed 271093，构建 `2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42`）：41 个 pytest nodeid 全部 PASS（23 个非 selftest 功能候选 + 18 个 selftest），0 FAIL，`delta_count=0`。该结果只代表当前激励、合法输入域与判据下没有失败节点；交付状态为 **INCOMPLETE**，不等于硬件签核通过，也不构成任何 RTL 根因确认。

当前没有失败节点，因此不新建 `docs/bugs/open/` CASE 目录、不生成缺陷报告；`UTProject(action="runs")` 与同轮 `cases.json` 均无失败节点或设施自检失败，open 报告为空集，与失败节点一一对应。旧轮历史运行和原件均保留原义，未覆盖。

## 可交付内容与证据位置

- 本轮完整运行原件：[cases.json](../results/20261225T134724Z-af3cf9b2/cases.json)、[receipt.json](../results/20261225T134724Z-af3cf9b2/receipt.json)、[manifest.json](../results/20261225T134724Z-af3cf9b2/manifest.json)、[functional-coverage.json](../results/20261225T134724Z-af3cf9b2/functional-coverage.json)、[coverage.html](../results/20261225T134724Z-af3cf9b2/coverage.html)，以及同目录 `junit.xml`、`stdout.log`、`stderr.log`；23 个非 selftest 用例的同轮原生波形位于 `results/20261225T134724Z-af3cf9b2/waveforms/main/dut-0.fst` 至 `dut-22.fst`（每例一条）。
- 机器可读交付数据：`delivery-summary.json`（由 `UTProject(action="summary")` 生成，未手写 PASS 计数、覆盖结果或修改生成区）。
- 设计规格、验证规格与审阅：[design/ProbeQueue.md](spec/design/ProbeQueue.md)、[verification/ProbeQueue.md](spec/verification/ProbeQueue.md)、[stage-evidence](reviews/ProbeQueue-stage-evidence.md)、[static-review](reviews/ProbeQueue-static-review.md)。
- 覆盖是否要求、采集、复核：功能覆盖已要求、已采集并复核，11 组全部 100%、`collection_complete=true`；原生 line/branch/toggle 覆盖已要求（`line_coverage_required=true`）、已采集并复核，目标 line 99%、branch 99%、toggle 90% 全部 met，有效覆盖率 100% 是 justified 零点处置后的统计而非原始覆盖率。

## 验收范围边界与已知缺口

- 未确认要求 OPEN-001..005 全部保持 open：OPEN-001 生成 RTL 缺少 B source/opcode 端口与 `Probe.scala#L309-315` 断言、合法输入域责任待确认；OPEN-002 独立签核规格与 RTL 基线版本映射缺失（`document_mode=derive`、`documents={}`，全部要求仅 `inferred`/`open`）；OPEN-003 响应完成/replay-retry 验证责任与复位在途取消语义待确认；OPEN-004 perf 统计范围/阈值/延迟/无复位口径待确认；OPEN-005 vaddr 别名位与高位常量、evict 低 6 位清零、id/perf 零扩展、输出级 LRSC 阻塞覆盖 evict、无复位寄存器边界等待确认。11 条要求 PQ-REQ-001..011 因此均为 `inferred`/`open`，没有 `confirmed` 要求。
- 观察精度缺口 OP-01..OP-20 全部保留，未按现有端口改小要求；无 B source/opcode 与非法错误端口、无内部 state/done_resp 直接观察、`io_pipe_req_valid=0` 时载荷不采样（OP-18）。
- 场景缺口：`PQ-SCN-RESET-INFLIGHT` 为 deferred（OPEN-003/OPEN-005 未确认在途取消语义与无复位寄存器边界）；5 个 out-of-domain 场景不计本层通过：`PQ-SCN-OOD-PROBEACK`、`PQ-SCN-OOD-EVICT-EXEC`、`PQ-SCN-OOD-LRSC-STATE`、`PQ-SCN-OOD-PERF-AGG`、`PQ-SCN-OOD-ILLEGAL-PROBE`（分别由父块/MainPipe/DCache 顶层/WBQ/CSR/上游承接）。
- 静态候选：5 条保持 `unconfirmed`（`S-EVICT-SAMECYCLE-1`、`S-LRSC-EVICT-1`、`S-PERF-RESET-1`、`S-RESET-PAYLOAD-1`、`S-ARB-RESET-1`，均缺独立 owner 合同且未升级为 rtl）；`S-RESP-SAMECYCLE-1` 为范围受限的 `ruled-out`（仅非等待态提前响应的实测反证，同拍响应仍属 OPEN-003）。详见 [ProbeQueue-static-review.md](reviews/ProbeQueue-static-review.md)。
- 原生覆盖 justified 处置共 35 条（line 2 条覆盖 2 个零点、branch 4 条覆盖 4 个零点、toggle 29 条覆盖 167 个零点，共 173 个零点）；原始覆盖并非 100%：line 132/134 = 98.51%、branch 22/26 = 84.62%、toggle 3820/3987 = 95.81%；有效 100% 依据结构与生成契约（生成 wrapper 的 DPI finish 桩 2 行、初始块 RANDOMIZE_REG_INIT 分支 4 个、设计中恒零常量位 167 个），其中常量位依据当前 inferred 合同与 OPEN-005，取得独立确认后仍需复核。
- 设施状态：18 个 selftest（`tests/test_api_contracts.py`、`tests/test_env_selftests.py`、`tests/test_native_dut_fixture.py`）全部通过，仅证明环境 API 准入、阶段语义与真实 DUT fixture 暴露，不替代 23 个功能候选用例，也不证明 DUT 功能正确。未发现未关闭的设施错误；当前固定 Verilator 构建未启用 `RANDOMIZE_REG_INIT`，无复位寄存器初值/旧载荷不可区分，仍属观察限制。

## 下一步

1. 需要设计/父块 owner 书面确认 OPEN-001..005 与 OP-01..20，并提供独立签核规格、RTL 基线版本映射，以及响应/evict 完成时序、复位在途取消、perf 口径与输出级 LRSC 阻塞范围等合同；确认后才可把要求从 inferred/open 升级并补齐 OP 缺口。
2. 按确认结果处理 deferred 与 out-of-domain 场景（先确认承接方与端口/合法域），对 5 条 unconfirmed 静态候选按各自 next_experiment 补合法实验或关闭；`S-RESP-SAMECYCLE-1` 若确认同拍响应必须接受则重开。
3. 仅当规格、RTL、构建或验证输入变化时按既有配方重建/复验受影响节点；在此之前保留当前签名全量回执与原件，不重跑、不手写覆盖或 PASS 数值。

<!-- toffee-ut-summary:start -->

## ToffeeUT result

**Delivery status: INCOMPLETE**

- Run: [results/20261225T134724Z-af3cf9b2](../results/20261225T134724Z-af3cf9b2)
- Full selection: true; requested seed: 271093
- Full machine evidence: [delivery-summary.json](delivery-summary.json)

Counts are exact pytest nodeids. Non-selftest means functional-candidate selection, not proof of implementation or checking. Exit code 0 and coverage hits are not hardware PASS.

| Case population | Total | Raw outcomes |
|---|---:|---|
| all | 41 | PASS: 41 |
| functional | 23 | PASS: 23 |
| selftest | 18 | PASS: 18 |

### Scope and evidence gaps

- Unconfirmed requirements: PQ-REQ-001, PQ-REQ-002, PQ-REQ-003, PQ-REQ-004, PQ-REQ-005, PQ-REQ-006, PQ-REQ-007, PQ-REQ-008, PQ-REQ-009, PQ-REQ-010, PQ-REQ-011
- Scope exclusions: PQ-SCN-RESET-INFLIGHT, PQ-SCN-OOD-PROBEACK, PQ-SCN-OOD-EVICT-EXEC, PQ-SCN-OOD-LRSC-STATE, PQ-SCN-OOD-PERF-AGG, PQ-SCN-OOD-ILLEGAL-PROBE, static:S-EVICT-SAMECYCLE-1, static:S-LRSC-EVICT-1, static:S-PERF-RESET-1, static:S-RESET-PAYLOAD-1, static:S-ARB-RESET-1
- Static candidates: id: S-RESP-SAMECYCLE-1; source: ProbeQueue/ProbeEntry.sv; status: ruled-out, id: S-EVICT-SAMECYCLE-1; source: ProbeQueue/EccEvictEntry.sv; status: unconfirmed, id: S-LRSC-EVICT-1; source: ProbeQueue/ProbeQueue.sv; status: unconfirmed, id: S-PERF-RESET-1; source: ProbeQueue/ProbeQueue.sv; status: unconfirmed, id: S-RESET-PAYLOAD-1; source: ProbeQueue/ProbeQueue.sv; status: unconfirmed, id: S-ARB-RESET-1; source: ProbeQueue/RRArbiter10&#95;MainPipeReq.sv; status: unconfirmed

Functional coverage target met: true. Native coverage required: true; review state: complete.

| Native metric | Collection | Hit / found | Zero points | Raw | Effective | Justified | Optional gaps | Target |
|---|---|---:|---:|---:|---:|---:|---:|---|
| line | collected | 132 / 134 | 2 | 98.51% | 100.00% | 2 | 0 | 99% (met) |
| branch | collected | 22 / 26 | 4 | 84.62% | 100.00% | 4 | 0 | 99% (met) |
| toggle | collected | 3820 / 3987 | 167 | 95.81% | 100.00% | 167 | 0 | 90% (met) |

Coverage artifacts: [/home/piyan/XS/workspace/output/task-000009/workspace/ut&#95;project/results/20261225T134724Z-af3cf9b2/functional-coverage.json](../results/20261225T134724Z-af3cf9b2/functional-coverage.json); [/home/piyan/XS/workspace/output/task-000009/workspace/ut&#95;project/results/20261225T134724Z-af3cf9b2/coverage.html](../results/20261225T134724Z-af3cf9b2/coverage.html); [/home/piyan/XS/workspace/output/task-000009/workspace/ut&#95;project/results/20261225T134724Z-af3cf9b2/native/2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42/coverage.dat](../results/20261225T134724Z-af3cf9b2/native/2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42/coverage.dat)

### Scenario-to-case traceability

Each row is a planned contract. Matches are non-selftest cases with a tagged, passed/failed call phase, not proof of native execution or field checking. Raw outcomes are not requirement verdicts; rows can share nodeids.

Maintained contracts: [design](spec/design/ProbeQueue.md); [verification](spec/verification/ProbeQueue.md); [manual reviews](reviews).

| Scenario | Requirement / basis | Source | Scope / reason | Call-phase cases | Raw outcomes |
|---|---|---|---|---|---|
| PQ-SCN-ACCEPT-ALLOC | PQ-REQ-001 / inferred | [ProbeQueue/ProbeQueue.sv&#35;L206-226](../../ProbeQueue/ProbeQueue.sv#L206-226) | active | [C12](#case-12) | PASS: 1 |
| PQ-SCN-ARB-ORDER-HOLD | PQ-REQ-008 / inferred | [ProbeQueue/RRArbiter10&#95;MainPipeReq.sv&#35;L313-444](../../ProbeQueue/RRArbiter10_MainPipeReq.sv#L313-444) | active | [C30](#case-30), [C35](#case-35), [C34](#case-34) | PASS: 3 |
| PQ-SCN-EVICT-DONE | PQ-REQ-007 / inferred | [ProbeQueue/ProbeQueue.sv&#35;L650-706](../../ProbeQueue/ProbeQueue.sv#L650-706) | active | [C9](#case-9), [C8](#case-8), [C31](#case-31) | PASS: 3 |
| PQ-SCN-EVICT-REQ | PQ-REQ-007 / inferred | [ProbeQueue/ProbeQueue.sv&#35;L650-706](../../ProbeQueue/ProbeQueue.sv#L650-706) | active | [C10](#case-10), [C11](#case-11), [C32](#case-32) | PASS: 3 |
| PQ-SCN-LEGAL-DOMAIN | PQ-REQ-011 / open | [ProbeQueue/Probe.scala&#35;L309-315](../../ProbeQueue/Probe.scala#L309-315) | active | [C36](#case-36) | PASS: 1 |
| PQ-SCN-LRSC-BLOCK | PQ-REQ-004 / inferred | [ProbeQueue/ProbeEntry.sv&#35;L105-109](../../ProbeQueue/ProbeEntry.sv#L105-109) | active | [C29](#case-29), [C37](#case-37) | PASS: 2 |
| PQ-SCN-OOD-EVICT-EXEC | PQ-REQ-007 / inferred | [ProbeQueue/ProbeQueue.sv&#35;L650-706](../../ProbeQueue/ProbeQueue.sv#L650-706) | out-of-domain / tag/data 局部 evict 的实际淘汰执行与 io&#95;evict&#95;done 产生由 MainPipe/WBQ/父块负责，不在本层闭合。 | No matching call-phase candidates recorded | — |
| PQ-SCN-OOD-ILLEGAL-PROBE | PQ-REQ-011 / open | [ProbeQueue/Probe.scala&#35;L309-315](../../ProbeQueue/Probe.scala#L309-315) | out-of-domain / 生成 RTL 无 source/opcode 端口、断言与拒绝输出，合法输入域由父块/上游保证（OPEN-001/OP-01/OP-15）。 | No matching call-phase candidates recorded | — |
| PQ-SCN-OOD-LRSC-STATE | PQ-REQ-004 / inferred | [ProbeQueue/ProbeEntry.sv&#35;L105-109](../../ProbeQueue/ProbeEntry.sv#L105-109) | out-of-domain / LR/SC 保留集合的维护由父块负责，本层只消费 io&#95;lrsc&#95;locked&#95;block&#95;&#42; 输入且不修改保留状态。 | No matching call-phase candidates recorded | — |
| PQ-SCN-OOD-PERF-AGG | PQ-REQ-009 / inferred | [ProbeQueue/ProbeQueue.sv&#35;L294-318](../../ProbeQueue/ProbeQueue.sv#L294-318) | out-of-domain / io&#95;perf&#95;&#42; 的汇总与 CSR 上报由父块/CSR 承接，不在本独立 DUT 范围内。 | No matching call-phase candidates recorded | — |
| PQ-SCN-OOD-PROBEACK | PQ-REQ-003 / inferred | [ProbeQueue/ProbeEntry.sv&#35;L142-147](../../ProbeQueue/ProbeEntry.sv#L142-147) | out-of-domain / MainPipe probe 执行、数据返回与 C 通道 ProbeAck/Release 由父块 MainPipe 与 DCache 顶层承接，本独立 DUT 无该端到端观察端口。 | No matching call-phase candidates recorded | — |
| PQ-SCN-PERF-EVENTS | PQ-REQ-009 / inferred | [ProbeQueue/ProbeQueue.sv&#35;L294-318](../../ProbeQueue/ProbeQueue.sv#L294-318) | active | [C30](#case-30), [C38](#case-38) | PASS: 2 |
| PQ-SCN-PROBE-FIELDS | PQ-REQ-003 / inferred | [ProbeQueue/ProbeEntry.sv&#35;L142-147](../../ProbeQueue/ProbeEntry.sv#L142-147) | active | [C13](#case-13), [C17](#case-17) | PASS: 2 |
| PQ-SCN-PROBE-VADDR | PQ-REQ-002 / inferred | [ProbeQueue/ProbeQueue.sv&#35;L227-228](../../ProbeQueue/ProbeQueue.sv#L227-228) | active | [C16](#case-16), [C17](#case-17), [C32](#case-32) | PASS: 3 |
| PQ-SCN-RESET | PQ-REQ-010 / open | [ProbeQueue/ProbeQueue.sv&#35;L263-269](../../ProbeQueue/ProbeQueue.sv#L263-269) | active | [C39](#case-39) | PASS: 1 |
| PQ-SCN-RESET-INFLIGHT | PQ-REQ-010 / open | [ProbeQueue/ProbeQueue.sv&#35;L263-269](../../ProbeQueue/ProbeQueue.sv#L263-269) | deferred / OPEN-003/OPEN-005 未确认在途请求取消语义、复位生效沿与无复位数据/阻塞/perf/仲裁寄存器边界；需设计 owner 书面确认后补场景。 | No matching call-phase candidates recorded | — |
| PQ-SCN-RESP-COMPLETE | PQ-REQ-006 / inferred | [ProbeQueue/ProbeEntry.sv&#35;L89-97](../../ProbeQueue/ProbeEntry.sv#L89-97) | active | [C14](#case-14), [C15](#case-15), [C30](#case-30) | PASS: 3 |
| PQ-SCN-RESP-REPLAY | PQ-REQ-006 / inferred | [ProbeQueue/ProbeEntry.sv&#35;L89-97](../../ProbeQueue/ProbeEntry.sv#L89-97) | active | [C33](#case-33), [C40](#case-40) | PASS: 2 |
| PQ-SCN-RESVSET-BLOCK | PQ-REQ-005 / inferred | [ProbeQueue/ProbeQueue.sv&#35;L286-293](../../ProbeQueue/ProbeQueue.sv#L286-293) | active | [C29](#case-29), [C41](#case-41) | PASS: 2 |

### Bug / issue records

Failed case count: 0. Current-run issue record count: 0. Independent root-cause count: not established. Each current failure needs its own CASE report.

### Detailed cases

Look up the exact nodeid in [cases.json](../results/20261225T134724Z-af3cf9b2/cases.json) for full phase fields, capture text and truncation counts. Scenario tags refer to the planned contracts above. Implementation status, accepted stimulus, actual comparisons and per-UID completion are not established by this run receipt. Captured messages are not parsed into comparisons, completion or effective seed evidence. Waveform links do not prove analysis or continued file availability.

<a id="case-1"></a>

<details><summary>C1 · PASS · tests/test&#95;api&#95;contracts.py::test&#95;api&#95;admission&#95;rejects&#95;illegal&#95;duplicate&#95;and&#95;same&#95;block</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 271093; effective native seed: not proved by receipt.
- Native DUT: class: DUTProbeQueue; source: /home/piyan/XS/workspace/output/task-000009/workspace/ut&#95;project/dut/ProbeQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0357697329018265 | not recorded |
| call | passed | 0.011844004038721323 | not recorded |
| teardown | passed | 0.03929493390023708 | not recorded |

</details>

<a id="case-2"></a>

<details><summary>C2 · PASS · tests/test&#95;api&#95;contracts.py::test&#95;api&#95;constructors&#95;reject&#95;missing&#95;unknown&#95;and&#95;illegal&#95;fields</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00047888606786727905 | not recorded |
| call | passed | 0.0005457249935716391 | not recorded |
| teardown | passed | 0.0002927479799836874 | not recorded |

</details>

<a id="case-3"></a>

<details><summary>C3 · PASS · tests/test&#95;api&#95;contracts.py::test&#95;api&#95;control&#95;admission&#95;rejects&#95;illegal&#95;encodings</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 271093; effective native seed: not proved by receipt.
- Native DUT: class: DUTProbeQueue; source: /home/piyan/XS/workspace/output/task-000009/workspace/ut&#95;project/dut/ProbeQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.05389517708681524 | not recorded |
| call | passed | 0.001386068994179368 | not recorded |
| teardown | passed | 0.038700837874785066 | not recorded |

</details>

<a id="case-4"></a>

<details><summary>C4 · PASS · tests/test&#95;api&#95;contracts.py::test&#95;api&#95;evict&#95;handle&#95;phases&#95;and&#95;completion</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 271093; effective native seed: not proved by receipt.
- Native DUT: class: DUTProbeQueue; source: /home/piyan/XS/workspace/output/task-000009/workspace/ut&#95;project/dut/ProbeQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.039701887872070074 | not recorded |
| call | passed | 0.00996306212618947 | not recorded |
| teardown | passed | 0.04507243703119457 | not recorded |

</details>

<a id="case-5"></a>

<details><summary>C5 · PASS · tests/test&#95;api&#95;contracts.py::test&#95;api&#95;probe&#95;emits&#95;before&#95;accept&#95;when&#95;entries&#95;full</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 271093; effective native seed: not proved by receipt.
- Native DUT: class: DUTProbeQueue; source: /home/piyan/XS/workspace/output/task-000009/workspace/ut&#95;project/dut/ProbeQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03865268686786294 | not recorded |
| call | passed | 0.027968311915174127 | not recorded |
| teardown | passed | 0.0408458961173892 | not recorded |

</details>

<a id="case-6"></a>

<details><summary>C6 · PASS · tests/test&#95;api&#95;contracts.py::test&#95;api&#95;probe&#95;handle&#95;phases</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 271093; effective native seed: not proved by receipt.
- Native DUT: class: DUTProbeQueue; source: /home/piyan/XS/workspace/output/task-000009/workspace/ut&#95;project/dut/ProbeQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.06240651500411332 | not recorded |
| call | passed | 0.005937966983765364 | not recorded |
| teardown | passed | 0.04025730094872415 | not recorded |

</details>

<a id="case-7"></a>

<details><summary>C7 · PASS · tests/test&#95;api&#95;contracts.py::test&#95;api&#95;wait&#95;completed&#95;bounded&#95;timeout</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 271093; effective native seed: not proved by receipt.
- Native DUT: class: DUTProbeQueue; source: /home/piyan/XS/workspace/output/task-000009/workspace/ut&#95;project/dut/ProbeQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03598236199468374 | not recorded |
| call | passed | 0.0070519521832466125 | not recorded |
| teardown | passed | 0.03836948098614812 | not recorded |

</details>

<a id="case-8"></a>

<details><summary>C8 · PASS · tests/test&#95;basic&#95;api.py::test&#95;evict&#95;done&#95;resp&#95;priority&#95;probe&#95;resp&#95;then&#95;tag&#95;over&#95;data</summary>

- selftest: false; roles: api; scenario tags: PQ-SCN-EVICT-DONE
- declared_native_seed: 271093; effective native seed: not proved by receipt.
- Native DUT: class: DUTProbeQueue; source: /home/piyan/XS/workspace/output/task-000009/workspace/ut&#95;project/dut/ProbeQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42
- Waveform: [results/20261225T134724Z-af3cf9b2/waveforms/main/dut-8.fst](../results/20261225T134724Z-af3cf9b2/waveforms/main/dut-8.fst); DUT: class: DUTProbeQueue; source: /home/piyan/XS/workspace/output/task-000009/workspace/ut&#95;project/dut/ProbeQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.035517337964847684 | not recorded |
| call | passed | 0.025604263180866838 | not recorded |
| teardown | passed | 0.05138777708634734 | not recorded |

</details>

<a id="case-9"></a>

<details><summary>C9 · PASS · tests/test&#95;basic&#95;api.py::test&#95;evict&#95;probe&#95;done&#95;resp&#95;merged&#95;replay&#95;retries&#95;probe</summary>

- selftest: false; roles: api; scenario tags: PQ-SCN-EVICT-DONE
- declared_native_seed: 271093; effective native seed: not proved by receipt.
- Native DUT: class: DUTProbeQueue; source: /home/piyan/XS/workspace/output/task-000009/workspace/ut&#95;project/dut/ProbeQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42
- Waveform: [results/20261225T134724Z-af3cf9b2/waveforms/main/dut-6.fst](../results/20261225T134724Z-af3cf9b2/waveforms/main/dut-6.fst); DUT: class: DUTProbeQueue; source: /home/piyan/XS/workspace/output/task-000009/workspace/ut&#95;project/dut/ProbeQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03713995707221329 | not recorded |
| call | passed | 0.013087393948808312 | not recorded |
| teardown | passed | 0.043158954940736294 | not recorded |

</details>

<a id="case-10"></a>

<details><summary>C10 · PASS · tests/test&#95;basic&#95;api.py::test&#95;evict&#95;tag&#95;and&#95;data&#95;request&#95;fields&#95;and&#95;completion</summary>

- selftest: false; roles: api; scenario tags: PQ-SCN-EVICT-REQ
- declared_native_seed: 271093; effective native seed: not proved by receipt.
- Native DUT: class: DUTProbeQueue; source: /home/piyan/XS/workspace/output/task-000009/workspace/ut&#95;project/dut/ProbeQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42
- Waveform: [results/20261225T134724Z-af3cf9b2/waveforms/main/dut-5.fst](../results/20261225T134724Z-af3cf9b2/waveforms/main/dut-5.fst); DUT: class: DUTProbeQueue; source: /home/piyan/XS/workspace/output/task-000009/workspace/ut&#95;project/dut/ProbeQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03541349386796355 | not recorded |
| call | passed | 0.010758582968264818 | not recorded |
| teardown | passed | 0.04279012093320489 | not recorded |

</details>

<a id="case-11"></a>

<details><summary>C11 · PASS · tests/test&#95;basic&#95;api.py::test&#95;evict&#95;way&#95;en&#95;zero&#95;and&#95;aligned&#95;block&#95;fields</summary>

- selftest: false; roles: api; scenario tags: PQ-SCN-EVICT-REQ
- declared_native_seed: 271093; effective native seed: not proved by receipt.
- Native DUT: class: DUTProbeQueue; source: /home/piyan/XS/workspace/output/task-000009/workspace/ut&#95;project/dut/ProbeQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42
- Waveform: [results/20261225T134724Z-af3cf9b2/waveforms/main/dut-7.fst](../results/20261225T134724Z-af3cf9b2/waveforms/main/dut-7.fst); DUT: class: DUTProbeQueue; source: /home/piyan/XS/workspace/output/task-000009/workspace/ut&#95;project/dut/ProbeQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.035431448835879564 | not recorded |
| call | passed | 0.010776405921205878 | not recorded |
| teardown | passed | 0.04289996298030019 | not recorded |

</details>

<a id="case-12"></a>

<details><summary>C12 · PASS · tests/test&#95;basic&#95;api.py::test&#95;probe&#95;accept&#95;alloc&#95;full&#95;ready&#95;zero&#95;and&#95;reuse</summary>

- selftest: false; roles: api; scenario tags: PQ-SCN-ACCEPT-ALLOC
- declared_native_seed: 271093; effective native seed: not proved by receipt.
- Native DUT: class: DUTProbeQueue; source: /home/piyan/XS/workspace/output/task-000009/workspace/ut&#95;project/dut/ProbeQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42
- Waveform: [results/20261225T134724Z-af3cf9b2/waveforms/main/dut-1.fst](../results/20261225T134724Z-af3cf9b2/waveforms/main/dut-1.fst); DUT: class: DUTProbeQueue; source: /home/piyan/XS/workspace/output/task-000009/workspace/ut&#95;project/dut/ProbeQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.038178507005795836 | not recorded |
| call | passed | 0.03442163090221584 | not recorded |
| teardown | passed | 0.04678760911338031 | not recorded |

</details>

<a id="case-13"></a>

<details><summary>C13 · PASS · tests/test&#95;basic&#95;api.py::test&#95;probe&#95;fields&#95;param&#95;and&#95;need&#95;data</summary>

- selftest: false; roles: api; scenario tags: PQ-SCN-PROBE-FIELDS
- declared_native_seed: 271093; effective native seed: not proved by receipt.
- Native DUT: class: DUTProbeQueue; source: /home/piyan/XS/workspace/output/task-000009/workspace/ut&#95;project/dut/ProbeQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42
- Waveform: [results/20261225T134724Z-af3cf9b2/waveforms/main/dut-3.fst](../results/20261225T134724Z-af3cf9b2/waveforms/main/dut-3.fst); DUT: class: DUTProbeQueue; source: /home/piyan/XS/workspace/output/task-000009/workspace/ut&#95;project/dut/ProbeQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.034522308968007565 | not recorded |
| call | passed | 0.025932807940989733 | not recorded |
| teardown | passed | 0.04286070493981242 | not recorded |

</details>

<a id="case-14"></a>

<details><summary>C14 · PASS · tests/test&#95;basic&#95;api.py::test&#95;probe&#95;minimal&#95;accept&#95;first&#95;request&#95;and&#95;complete</summary>

- selftest: false; roles: api; scenario tags: PQ-SCN-RESP-COMPLETE
- declared_native_seed: 271093; effective native seed: not proved by receipt.
- Native DUT: class: DUTProbeQueue; source: /home/piyan/XS/workspace/output/task-000009/workspace/ut&#95;project/dut/ProbeQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42
- Waveform: [results/20261225T134724Z-af3cf9b2/waveforms/main/dut-0.fst](../results/20261225T134724Z-af3cf9b2/waveforms/main/dut-0.fst); DUT: class: DUTProbeQueue; source: /home/piyan/XS/workspace/output/task-000009/workspace/ut&#95;project/dut/ProbeQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03846939490176737 | not recorded |
| call | passed | 0.008535533910617232 | not recorded |
| teardown | passed | 0.04472010210156441 | not recorded |

</details>

<a id="case-15"></a>

<details><summary>C15 · PASS · tests/test&#95;basic&#95;api.py::test&#95;probe&#95;response&#95;complete&#95;ignores&#95;early&#95;and&#95;mismatched</summary>

- selftest: false; roles: api; scenario tags: PQ-SCN-RESP-COMPLETE
- declared_native_seed: 271093; effective native seed: not proved by receipt.
- Native DUT: class: DUTProbeQueue; source: /home/piyan/XS/workspace/output/task-000009/workspace/ut&#95;project/dut/ProbeQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42
- Waveform: [results/20261225T134724Z-af3cf9b2/waveforms/main/dut-4.fst](../results/20261225T134724Z-af3cf9b2/waveforms/main/dut-4.fst); DUT: class: DUTProbeQueue; source: /home/piyan/XS/workspace/output/task-000009/workspace/ut&#95;project/dut/ProbeQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03488314803689718 | not recorded |
| call | passed | 0.008711125934496522 | not recorded |
| teardown | passed | 0.04290418210439384 | not recorded |

</details>

<a id="case-16"></a>

<details><summary>C16 · PASS · tests/test&#95;basic&#95;api.py::test&#95;probe&#95;vaddr&#95;alias&#95;and&#95;address&#95;boundaries</summary>

- selftest: false; roles: api; scenario tags: PQ-SCN-PROBE-VADDR
- declared_native_seed: 271093; effective native seed: not proved by receipt.
- Native DUT: class: DUTProbeQueue; source: /home/piyan/XS/workspace/output/task-000009/workspace/ut&#95;project/dut/ProbeQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42
- Waveform: [results/20261225T134724Z-af3cf9b2/waveforms/main/dut-2.fst](../results/20261225T134724Z-af3cf9b2/waveforms/main/dut-2.fst); DUT: class: DUTProbeQueue; source: /home/piyan/XS/workspace/output/task-000009/workspace/ut&#95;project/dut/ProbeQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.040871667908504605 | not recorded |
| call | passed | 0.026840541046112776 | not recorded |
| teardown | passed | 0.045760367065668106 | not recorded |

</details>

<a id="case-17"></a>

<details><summary>C17 · PASS · tests/test&#95;coverage&#95;closure.py::test&#95;probe&#95;all&#95;slots&#95;full&#95;width&#95;field&#95;toggle</summary>

- selftest: false; roles: —; scenario tags: PQ-SCN-PROBE-FIELDS, PQ-SCN-PROBE-VADDR
- declared_native_seed: 271093; effective native seed: not proved by receipt.
- Native DUT: class: DUTProbeQueue; source: /home/piyan/XS/workspace/output/task-000009/workspace/ut&#95;project/dut/ProbeQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42
- Waveform: [results/20261225T134724Z-af3cf9b2/waveforms/main/dut-9.fst](../results/20261225T134724Z-af3cf9b2/waveforms/main/dut-9.fst); DUT: class: DUTProbeQueue; source: /home/piyan/XS/workspace/output/task-000009/workspace/ut&#95;project/dut/ProbeQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.04879088304005563 | not recorded |
| call | passed | 0.07156884879805148 | not recorded |
| teardown | passed | 0.4780325749889016 | not recorded |

</details>

<a id="case-18"></a>

<details><summary>C18 · PASS · tests/test&#95;env&#95;selftests.py::test&#95;envcheck&#95;negative&#95;duplicate&#95;owner&#95;claim</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 271093; effective native seed: not proved by receipt.
- Native DUT: class: DUTProbeQueue; source: /home/piyan/XS/workspace/output/task-000009/workspace/ut&#95;project/dut/ProbeQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.036112093133851886 | not recorded |
| call | passed | 0.0009053549729287624 | not recorded |
| teardown | passed | 0.03746511694043875 | not recorded |

</details>

<a id="case-19"></a>

<details><summary>C19 · PASS · tests/test&#95;env&#95;selftests.py::test&#95;envcheck&#95;negative&#95;duplicate&#95;response&#95;single&#95;completion</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 271093; effective native seed: not proved by receipt.
- Native DUT: class: DUTProbeQueue; source: /home/piyan/XS/workspace/output/task-000009/workspace/ut&#95;project/dut/ProbeQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.039458538172766566 | not recorded |
| call | passed | 0.00997089990414679 | not recorded |
| teardown | passed | 0.0407286980189383 | not recorded |

</details>

<a id="case-20"></a>

<details><summary>C20 · PASS · tests/test&#95;env&#95;selftests.py::test&#95;envcheck&#95;negative&#95;missing&#95;port&#95;binding</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 271093; effective native seed: not proved by receipt.
- Native DUT: class: DUTProbeQueue; source: /home/piyan/XS/workspace/output/task-000009/workspace/ut&#95;project/dut/ProbeQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03431841405108571 | not recorded |
| call | passed | 0.0011851901654154062 | not recorded |
| teardown | passed | 0.03898052801378071 | not recorded |

</details>

<a id="case-21"></a>

<details><summary>C21 · PASS · tests/test&#95;env&#95;selftests.py::test&#95;envcheck&#95;negative&#95;missing&#95;response&#95;times&#95;out</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 271093; effective native seed: not proved by receipt.
- Native DUT: class: DUTProbeQueue; source: /home/piyan/XS/workspace/output/task-000009/workspace/ut&#95;project/dut/ProbeQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0346423729788512 | not recorded |
| call | passed | 0.0058100251480937 | not recorded |
| teardown | passed | 0.03897815803065896 | not recorded |

</details>

<a id="case-22"></a>

<details><summary>C22 · PASS · tests/test&#95;env&#95;selftests.py::test&#95;envcheck&#95;negative&#95;wrong&#95;field&#95;detected</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 271093; effective native seed: not proved by receipt.
- Native DUT: class: DUTProbeQueue; source: /home/piyan/XS/workspace/output/task-000009/workspace/ut&#95;project/dut/ProbeQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027756058145314455 | not recorded |
| call | passed | 0.0030106459744274616 | not recorded |
| teardown | passed | 0.034686454804614186 | not recorded |

</details>

<a id="case-23"></a>

<details><summary>C23 · PASS · tests/test&#95;env&#95;selftests.py::test&#95;envcheck&#95;negative&#95;wrong&#95;identity&#95;response&#95;not&#95;completed</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 271093; effective native seed: not proved by receipt.
- Native DUT: class: DUTProbeQueue; source: /home/piyan/XS/workspace/output/task-000009/workspace/ut&#95;project/dut/ProbeQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03472424391657114 | not recorded |
| call | passed | 0.006423848913982511 | not recorded |
| teardown | passed | 0.041600205935537815 | not recorded |

</details>

<a id="case-24"></a>

<details><summary>C24 · PASS · tests/test&#95;env&#95;selftests.py::test&#95;envcheck&#95;negative&#95;zero&#95;accept&#95;pending&#95;offer</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 271093; effective native seed: not proved by receipt.
- Native DUT: class: DUTProbeQueue; source: /home/piyan/XS/workspace/output/task-000009/workspace/ut&#95;project/dut/ProbeQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.035502678947523236 | not recorded |
| call | passed | 0.001121636014431715 | not recorded |
| teardown | passed | 0.037509723799303174 | not recorded |

</details>

<a id="case-25"></a>

<details><summary>C25 · PASS · tests/test&#95;env&#95;selftests.py::test&#95;envcheck&#95;positive&#95;probe&#95;and&#95;evict&#95;flow</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 271093; effective native seed: not proved by receipt.
- Native DUT: class: DUTProbeQueue; source: /home/piyan/XS/workspace/output/task-000009/workspace/ut&#95;project/dut/ProbeQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03443053504452109 | not recorded |
| call | passed | 0.020081224851310253 | not recorded |
| teardown | passed | 0.03905658493749797 | not recorded |

</details>

<a id="case-26"></a>

<details><summary>C26 · PASS · tests/test&#95;env&#95;selftests.py::test&#95;envcheck&#95;positive&#95;probe&#95;replay&#95;retry</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 271093; effective native seed: not proved by receipt.
- Native DUT: class: DUTProbeQueue; source: /home/piyan/XS/workspace/output/task-000009/workspace/ut&#95;project/dut/ProbeQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0422744401730597 | not recorded |
| call | passed | 0.009748548036441207 | not recorded |
| teardown | passed | 0.03711273707449436 | not recorded |

</details>

<a id="case-27"></a>

<details><summary>C27 · PASS · tests/test&#95;env&#95;selftests.py::test&#95;envcheck&#95;positive&#95;reset&#95;cancels&#95;inflight</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 271093; effective native seed: not proved by receipt.
- Native DUT: class: DUTProbeQueue; source: /home/piyan/XS/workspace/output/task-000009/workspace/ut&#95;project/dut/ProbeQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03558280295692384 | not recorded |
| call | passed | 0.006557503016665578 | not recorded |
| teardown | passed | 0.03296705591492355 | not recorded |

</details>

<a id="case-28"></a>

<details><summary>C28 · PASS · tests/test&#95;native&#95;dut&#95;fixture.py::test&#95;native&#95;dut&#95;fixture&#95;exposes&#95;real&#95;probequeue</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 271093; effective native seed: not proved by receipt.
- Native DUT: class: DUTProbeQueue; source: /home/piyan/XS/workspace/output/task-000009/workspace/ut&#95;project/dut/ProbeQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02775336685590446 | not recorded |
| call | passed | 0.00032102596014738083 | not recorded |
| teardown | passed | 0.03716628300026059 | not recorded |

</details>

<a id="case-29"></a>

<details><summary>C29 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;block&#95;timing&#95;and&#95;recovery</summary>

- selftest: false; roles: random; scenario tags: PQ-SCN-LRSC-BLOCK, PQ-SCN-RESVSET-BLOCK
- declared_native_seed: 271093; effective native seed: not proved by receipt.
- Native DUT: class: DUTProbeQueue; source: /home/piyan/XS/workspace/output/task-000009/workspace/ut&#95;project/dut/ProbeQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42
- Waveform: [results/20261225T134724Z-af3cf9b2/waveforms/main/dut-12.fst](../results/20261225T134724Z-af3cf9b2/waveforms/main/dut-12.fst); DUT: class: DUTProbeQueue; source: /home/piyan/XS/workspace/output/task-000009/workspace/ut&#95;project/dut/ProbeQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.029163056053221226 | not recorded |
| call | passed | 0.02317301812581718 | not recorded |
| teardown | passed | 0.03580668196082115 | not recorded |

</details>

<a id="case-30"></a>

<details><summary>C30 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;concurrent&#95;arb&#95;backpressure&#95;occupancy&#95;and&#95;responses</summary>

- selftest: false; roles: random; scenario tags: PQ-SCN-ARB-ORDER-HOLD, PQ-SCN-PERF-EVENTS, PQ-SCN-RESP-COMPLETE
- declared_native_seed: 271093; effective native seed: not proved by receipt.
- Native DUT: class: DUTProbeQueue; source: /home/piyan/XS/workspace/output/task-000009/workspace/ut&#95;project/dut/ProbeQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42
- Waveform: [results/20261225T134724Z-af3cf9b2/waveforms/main/dut-11.fst](../results/20261225T134724Z-af3cf9b2/waveforms/main/dut-11.fst); DUT: class: DUTProbeQueue; source: /home/piyan/XS/workspace/output/task-000009/workspace/ut&#95;project/dut/ProbeQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03559646708890796 | not recorded |
| call | passed | 0.05568777909502387 | not recorded |
| teardown | passed | 0.06761816516518593 | not recorded |

</details>

<a id="case-31"></a>

<details><summary>C31 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;evict&#95;done&#95;merge&#95;priority&#95;and&#95;forced&#95;replay</summary>

- selftest: false; roles: random; scenario tags: PQ-SCN-EVICT-DONE
- declared_native_seed: 271093; effective native seed: not proved by receipt.
- Native DUT: class: DUTProbeQueue; source: /home/piyan/XS/workspace/output/task-000009/workspace/ut&#95;project/dut/ProbeQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42
- Waveform: [results/20261225T134724Z-af3cf9b2/waveforms/main/dut-14.fst](../results/20261225T134724Z-af3cf9b2/waveforms/main/dut-14.fst); DUT: class: DUTProbeQueue; source: /home/piyan/XS/workspace/output/task-000009/workspace/ut&#95;project/dut/ProbeQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02891273098066449 | not recorded |
| call | passed | 0.056653549894690514 | not recorded |
| teardown | passed | 0.5105272380169481 | not recorded |

</details>

<a id="case-32"></a>

<details><summary>C32 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;probe&#95;and&#95;evict&#95;field&#95;space</summary>

- selftest: false; roles: random; scenario tags: PQ-SCN-EVICT-REQ, PQ-SCN-PROBE-VADDR
- declared_native_seed: 271093; effective native seed: not proved by receipt.
- Native DUT: class: DUTProbeQueue; source: /home/piyan/XS/workspace/output/task-000009/workspace/ut&#95;project/dut/ProbeQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42
- Waveform: [results/20261225T134724Z-af3cf9b2/waveforms/main/dut-10.fst](../results/20261225T134724Z-af3cf9b2/waveforms/main/dut-10.fst); DUT: class: DUTProbeQueue; source: /home/piyan/XS/workspace/output/task-000009/workspace/ut&#95;project/dut/ProbeQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03033631108701229 | not recorded |
| call | passed | 0.056728080846369267 | not recorded |
| teardown | passed | 0.037290384992957115 | not recorded |

</details>

<a id="case-33"></a>

<details><summary>C33 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;replay&#95;count&#95;and&#95;retry&#95;ready&#95;delay</summary>

- selftest: false; roles: random; scenario tags: PQ-SCN-RESP-REPLAY
- declared_native_seed: 271093; effective native seed: not proved by receipt.
- Native DUT: class: DUTProbeQueue; source: /home/piyan/XS/workspace/output/task-000009/workspace/ut&#95;project/dut/ProbeQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42
- Waveform: [results/20261225T134724Z-af3cf9b2/waveforms/main/dut-13.fst](../results/20261225T134724Z-af3cf9b2/waveforms/main/dut-13.fst); DUT: class: DUTProbeQueue; source: /home/piyan/XS/workspace/output/task-000009/workspace/ut&#95;project/dut/ProbeQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.028826175956055522 | not recorded |
| call | passed | 0.011310552945360541 | not recorded |
| teardown | passed | 0.041147358948364854 | not recorded |

</details>

<a id="case-34"></a>

<details><summary>C34 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;arb&#95;concurrent&#95;lrsc&#95;and&#95;update&#95;resv&#95;set&#95;block</summary>

- selftest: false; roles: —; scenario tags: PQ-SCN-ARB-ORDER-HOLD
- declared_native_seed: 271093; effective native seed: not proved by receipt.
- Native DUT: class: DUTProbeQueue; source: /home/piyan/XS/workspace/output/task-000009/workspace/ut&#95;project/dut/ProbeQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42
- Waveform: [results/20261225T134724Z-af3cf9b2/waveforms/main/dut-22.fst](../results/20261225T134724Z-af3cf9b2/waveforms/main/dut-22.fst); DUT: class: DUTProbeQueue; source: /home/piyan/XS/workspace/output/task-000009/workspace/ut&#95;project/dut/ProbeQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.04324732697568834 | not recorded |
| call | passed | 0.011357764946296811 | not recorded |
| teardown | passed | 0.05976312002167106 | not recorded |

</details>

<a id="case-35"></a>

<details><summary>C35 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;arb&#95;rr&#95;order&#95;backpressure&#95;hold&#95;block&#95;and&#95;post&#95;reset</summary>

- selftest: false; roles: —; scenario tags: PQ-SCN-ARB-ORDER-HOLD
- declared_native_seed: 271093; effective native seed: not proved by receipt.
- Native DUT: class: DUTProbeQueue; source: /home/piyan/XS/workspace/output/task-000009/workspace/ut&#95;project/dut/ProbeQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42
- Waveform: [results/20261225T134724Z-af3cf9b2/waveforms/main/dut-18.fst](../results/20261225T134724Z-af3cf9b2/waveforms/main/dut-18.fst); DUT: class: DUTProbeQueue; source: /home/piyan/XS/workspace/output/task-000009/workspace/ut&#95;project/dut/ProbeQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03580226399935782 | not recorded |
| call | passed | 0.05871569202281535 | not recorded |
| teardown | passed | 0.04443847597576678 | not recorded |

</details>

<a id="case-36"></a>

<details><summary>C36 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;legal&#95;domain&#95;static&#95;assert&#95;clip&#95;and&#95;legal&#95;full&#95;width</summary>

- selftest: false; roles: —; scenario tags: PQ-SCN-LEGAL-DOMAIN
- declared_native_seed: 271093; effective native seed: not proved by receipt.
- Native DUT: class: DUTProbeQueue; source: /home/piyan/XS/workspace/output/task-000009/workspace/ut&#95;project/dut/ProbeQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42
- Waveform: [results/20261225T134724Z-af3cf9b2/waveforms/main/dut-21.fst](../results/20261225T134724Z-af3cf9b2/waveforms/main/dut-21.fst); DUT: class: DUTProbeQueue; source: /home/piyan/XS/workspace/output/task-000009/workspace/ut&#95;project/dut/ProbeQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.046560487942770123 | not recorded |
| call | passed | 0.016348476987332106 | not recorded |
| teardown | passed | 0.07090684189461172 | not recorded |

</details>

<a id="case-37"></a>

<details><summary>C37 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;lrsc&#95;block&#95;same&#95;adjacent&#95;other&#95;and&#95;evict</summary>

- selftest: false; roles: —; scenario tags: PQ-SCN-LRSC-BLOCK
- declared_native_seed: 271093; effective native seed: not proved by receipt.
- Native DUT: class: DUTProbeQueue; source: /home/piyan/XS/workspace/output/task-000009/workspace/ut&#95;project/dut/ProbeQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42
- Waveform: [results/20261225T134724Z-af3cf9b2/waveforms/main/dut-15.fst](../results/20261225T134724Z-af3cf9b2/waveforms/main/dut-15.fst); DUT: class: DUTProbeQueue; source: /home/piyan/XS/workspace/output/task-000009/workspace/ut&#95;project/dut/ProbeQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.04020733688957989 | not recorded |
| call | passed | 0.08438903884962201 | not recorded |
| teardown | passed | 0.05510338302701712 | not recorded |

</details>

<a id="case-38"></a>

<details><summary>C38 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;perf&#95;threshold&#95;regions&#95;latency&#95;and&#95;evict&#95;exclusion</summary>

- selftest: false; roles: —; scenario tags: PQ-SCN-PERF-EVENTS
- declared_native_seed: 271093; effective native seed: not proved by receipt.
- Native DUT: class: DUTProbeQueue; source: /home/piyan/XS/workspace/output/task-000009/workspace/ut&#95;project/dut/ProbeQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42
- Waveform: [results/20261225T134724Z-af3cf9b2/waveforms/main/dut-19.fst](../results/20261225T134724Z-af3cf9b2/waveforms/main/dut-19.fst); DUT: class: DUTProbeQueue; source: /home/piyan/XS/workspace/output/task-000009/workspace/ut&#95;project/dut/ProbeQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03805725299753249 | not recorded |
| call | passed | 0.09196868818253279 | not recorded |
| teardown | passed | 0.04533741297200322 | not recorded |

</details>

<a id="case-39"></a>

<details><summary>C39 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;reset&#95;no&#95;inflight&#95;inflight&#95;and&#95;selected</summary>

- selftest: false; roles: —; scenario tags: PQ-SCN-RESET
- declared_native_seed: 271093; effective native seed: not proved by receipt.
- Native DUT: class: DUTProbeQueue; source: /home/piyan/XS/workspace/output/task-000009/workspace/ut&#95;project/dut/ProbeQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42
- Waveform: [results/20261225T134724Z-af3cf9b2/waveforms/main/dut-20.fst](../results/20261225T134724Z-af3cf9b2/waveforms/main/dut-20.fst); DUT: class: DUTProbeQueue; source: /home/piyan/XS/workspace/output/task-000009/workspace/ut&#95;project/dut/ProbeQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03855830919928849 | not recorded |
| call | passed | 0.03918202198110521 | not recorded |
| teardown | passed | 0.051239260006695986 | not recorded |

</details>

<a id="case-40"></a>

<details><summary>C40 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;resp&#95;replay&#95;retry&#95;ready&#95;delays&#95;and&#95;repeats&#95;resend</summary>

- selftest: false; roles: —; scenario tags: PQ-SCN-RESP-REPLAY
- declared_native_seed: 271093; effective native seed: not proved by receipt.
- Native DUT: class: DUTProbeQueue; source: /home/piyan/XS/workspace/output/task-000009/workspace/ut&#95;project/dut/ProbeQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42
- Waveform: [results/20261225T134724Z-af3cf9b2/waveforms/main/dut-17.fst](../results/20261225T134724Z-af3cf9b2/waveforms/main/dut-17.fst); DUT: class: DUTProbeQueue; source: /home/piyan/XS/workspace/output/task-000009/workspace/ut&#95;project/dut/ProbeQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0385769649874419 | not recorded |
| call | passed | 0.02272693789564073 | not recorded |
| teardown | passed | 0.04695977387018502 | not recorded |

</details>

<a id="case-41"></a>

<details><summary>C41 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;resvset&#95;block&#95;single&#95;sustained&#95;preload&#95;and&#95;backpressure</summary>

- selftest: false; roles: —; scenario tags: PQ-SCN-RESVSET-BLOCK
- declared_native_seed: 271093; effective native seed: not proved by receipt.
- Native DUT: class: DUTProbeQueue; source: /home/piyan/XS/workspace/output/task-000009/workspace/ut&#95;project/dut/ProbeQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2877aeb98dcafdb58534e143b0919c99583d893a7a6d3d4c927dcbf552f07b42
- Waveform: [results/20261225T134724Z-af3cf9b2/waveforms/main/dut-16.fst](../results/20261225T134724Z-af3cf9b2/waveforms/main/dut-16.fst); DUT: class: DUTProbeQueue; source: /home/piyan/XS/workspace/output/task-000009/workspace/ut&#95;project/dut/ProbeQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.042713613947853446 | not recorded |
| call | passed | 0.04322946211323142 | not recorded |
| teardown | passed | 0.06014551082625985 | not recorded |

</details>

### Run provenance and original artifacts

- Recorded runtime: python: /home/piyan/.venvs/ucagent/bin/python; toffee&#95;module: /home/piyan/.venvs/ucagent/lib/python3.12/site-packages/toffee/&#95;&#95;init&#95;&#95;.py; toffee&#95;version: 2.4.1; xcomm&#95;version: 2.1.0
- Recorded selection: keyword: ; markers: ; targets: tests
- Recorded exit code: 0 (not a hardware verdict)
- Source-map identity: files: 54; sha256: cd2d9023054e73688635831b1d3e46e49856a7af6da56fcea86fa83686502cad
- Receipt signature: f34b495d661406f3897fbd47cc8bd1d039b92442020841dbfb38835fa19ab506

The receipt and manifest retain source hashes and build identities. Equal requested or declared seeds do not establish identical native stimulus across versions.

- [results/20261225T134724Z-af3cf9b2/cases.json](../results/20261225T134724Z-af3cf9b2/cases.json)
- [results/20261225T134724Z-af3cf9b2/junit.xml](../results/20261225T134724Z-af3cf9b2/junit.xml)
- [results/20261225T134724Z-af3cf9b2/manifest.json](../results/20261225T134724Z-af3cf9b2/manifest.json)
- [results/20261225T134724Z-af3cf9b2/receipt.json](../results/20261225T134724Z-af3cf9b2/receipt.json)
- [results/20261225T134724Z-af3cf9b2/stderr.log](../results/20261225T134724Z-af3cf9b2/stderr.log)
- [results/20261225T134724Z-af3cf9b2/stdout.log](../results/20261225T134724Z-af3cf9b2/stdout.log)

<!-- toffee-ut-summary:end -->
