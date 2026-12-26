
# Verification report

## 当前交付说明

本轮为 CounterFilter 的 full configured scope UT 验证。当前有效签名的完整运行是 `results/20261225T121616Z-1de4d62f`（full_selection=true，seed 960186，build `cd035a087a06b6661c060156c15c94e9ff892d220e5e991e29a193bbdc256510`），真实 native DUT 上 42/42 PASS（17 个 api + 2 个 random 功能候选，23 个 selftest），0 FAIL / 0 ERROR / 0 UNCERTAIN。当前签名全量没有失败节点（含设施自检），因此 `docs/bugs/open/` 与 `docs/bugs/closed/` 均未建立 CASE 报告，不创建空 CASE 目录；逐例对账结果与自动摘要的 0 failed / 0 issue 一致。

**可交付内容**：当前全量的功能/原生覆盖证据与逐例结果（见下方生成区及 [delivery-summary.json](delivery-summary.json)）；完整规格与审阅见 [design](spec/design/CounterFilter.md)、[verification](spec/verification/CounterFilter.md)、[static review](reviews/CounterFilter-static-review.md)、[stage evidence](reviews/CounterFilter-stage-evidence.md)。

**尚未达到的条件（阻塞）**：交付状态仍为 **INCOMPLETE**，不构成硬件验收通过，也未确认任何 RTL 根因。原因如下：

- **独立来源缺失**：`UTProject(action="inspect")` 为 `document_mode=derive`、`documents={}`，启动时没有本地独立需求/微架构文档；8 条要求全部为 `inferred`（CF-RESET-EMPTY、CF-ENQ、CF-QUERY、CF-LIFETIME）或 `open`（CF-CAPACITY、CF-SAME-CYCLE、CF-RESET-PIPELINE、CF-LEGAL-DOMAIN），无 `confirmed` 项。
- **4 个 deferred 场景未证明**：`SC-CAPACITY-OVERFLOW`、`SC-SAME-SLOT-COLLISION`、`SC-RESET-PIPELINE-SHORT`、`SC-LEGAL-DOMAIN-OVERFLOW`；关闭条件见验证规格第 8 节，包括 owner 确认合法在途上限 12/溢出处置、同槽优先级与可达性、短复位预期与复位清洁合同。
- **静态候选与历史探针**：`S-CF-RESET-PIPE-1`（`CounterFilter/CounterFilter.sv#L608-L612` 无复位延迟链）保持 `unconfirmed`；历史定向探针 `results/20261225T120502Z-7959e64b` 的 `tests/probe_static_short_reset.py::test_short_reset_pipeline_probe` 记录原始 call FAIL（`cycle_index=6/edge_index=4, port=0, req_idx=209, req_way=2, resp: expected 1, actual 0`），该节点不在当前全量收集范围（诊断探针），且因 CF-RESET-PIPELINE 为 `open`、无同轮波形而不足以标 `rtl`；旧轮记录保留原义，未改标 PASS。`S-CF-SAME-SLOT-2` 保持 `unconfirmed`（CF-FP-006 与 RTL `L500-L574` 同槽优先级冲突，清洁合法域占用 ≤12 下静态不可达）；`S-CF-OVERFLOW-3` 为 `out-of-domain`（生成 RTL 未保留 `FDP.scala#L110` 断言且无 ready/error/occupancy 端口）。
- **无波形证据**：当前全量 `cases.json` 中全部 42 例 `waveforms=[]`，`waveform_errors` 记 `Native DUT produced no waveform; check trace build and registration before simulation`；没有同轮波形可用于引脚级根因确认。历史探针节点同样返回 `UT_WAVEFORM_INVALID`。
- **观察精度边界**：公开端口仅有 `io_query_{0,1,2}_resp`，不暴露 entry 内容、occupancy、指针、满/拒绝或错误；同批多端口物理槽位顺序与重复身份逐槽清除不可直接观察（OBS-DUP-REMOVE / OBS-OCCUPANCY / OBS-OVERFLOW）。

**覆盖要求、采集与复核**：

- 功能覆盖：要求 100%，已采集并复核——`counter_filter.query` 1278、`counter_filter.enq` 280、`counter_filter.lifetime` 581 samples，三组 coverage=100%、goal=100%、goal_met/items_goal_met=true、collection_complete=true，无 illegal hits。
- 原生覆盖：要求采集并复核——已采集（build `cd035a087a06b6661c060156c15c94e9ff892d220e5e991e29a193bbdc256510`），审阅状态 complete；line 364/366=99.45%（2 个零点 justified）、branch 35/36=97.22%（1 个零点 justified）、toggle 382/382=100%（0 个零点），有效覆盖 100%，阈值（line/branch 99%、toggle 90%）均满足；零点依据见 [stage evidence](reviews/CounterFilter-stage-evidence.md)（`CounterFilter_top.sv:67-68` 生成包装 `$finish`；`CounterFilter.sv:686` 时间零 initial else 分支）。

**设施状态与历史原件**：当前全量 23/23 selftest PASS（bundle / coverage / env / probe 自检，含负对照），无设施自检失败。历史原件保留：诊断探针 run `results/20261225T120502Z-7959e64b`（原始 FAIL 1/1）、旧全量 `results/20261225T115647Z-f9c65216`（40/40）与 `results/20261225T114845Z-55f205cc` 未被覆盖或删除。

**下一步**：请用户/设计负责人提供本地独立需求/微架构规格，或逐项确认上述 inferred/open 项（异步复位与清洁释放条件、producer 合法在途上限 12 与溢出处置、同槽 dequeue/enqueue 优先级与可达性、短复位期望与复位清洁合同）；同时修复原生波形采集（trace build/registration）并补采短复位探针同节点窗口。取得后重启并复核 `confirmed`、按需补做 4 个 deferred 场景；在此之前不得宣称硬件通过或 RTL 根因确认。

<!-- toffee-ut-summary:start -->

## ToffeeUT result

**Delivery status: INCOMPLETE**

- Run: [results/20261225T121616Z-1de4d62f](../results/20261225T121616Z-1de4d62f)
- Full selection: true; requested seed: 960186
- Full machine evidence: [delivery-summary.json](delivery-summary.json)

Counts are exact pytest nodeids. Non-selftest means functional-candidate selection, not proof of implementation or checking. Exit code 0 and coverage hits are not hardware PASS.

| Case population | Total | Raw outcomes |
|---|---:|---|
| all | 42 | PASS: 42 |
| functional | 19 | PASS: 19 |
| selftest | 23 | PASS: 23 |

### Scope and evidence gaps

- Unconfirmed requirements: CF-RESET-EMPTY, CF-ENQ, CF-QUERY, CF-LIFETIME, CF-CAPACITY, CF-SAME-CYCLE, CF-RESET-PIPELINE, CF-LEGAL-DOMAIN
- Scope exclusions: SC-CAPACITY-OVERFLOW, SC-SAME-SLOT-COLLISION, SC-RESET-PIPELINE-SHORT, SC-LEGAL-DOMAIN-OVERFLOW, static:S-CF-RESET-PIPE-1, static:S-CF-SAME-SLOT-2, static:S-CF-OVERFLOW-3
- Static candidates: id: S-CF-RESET-PIPE-1; source: CounterFilter/CounterFilter.sv; status: unconfirmed, id: S-CF-SAME-SLOT-2; source: CounterFilter/CounterFilter.sv; status: unconfirmed, id: S-CF-OVERFLOW-3; source: CounterFilter/FDP.scala; status: out-of-domain

Functional coverage target met: true. Native coverage required: true; review state: complete.

| Native metric | Collection | Hit / found | Zero points | Raw | Effective | Justified | Optional gaps | Target |
|---|---|---:|---:|---:|---:|---:|---:|---|
| line | collected | 364 / 366 | 2 | 99.45% | 100.00% | 2 | 0 | 99% (met) |
| branch | collected | 35 / 36 | 1 | 97.22% | 100.00% | 1 | 0 | 99% (met) |
| toggle | collected | 382 / 382 | 0 | 100.00% | 100.00% | 0 | 0 | 90% (met) |

Coverage artifacts: [/home/piyan/XS/workspace/output/task-000003/workspace/ut&#95;project/results/20261225T121616Z-1de4d62f/functional-coverage.json](../results/20261225T121616Z-1de4d62f/functional-coverage.json); [/home/piyan/XS/workspace/output/task-000003/workspace/ut&#95;project/results/20261225T121616Z-1de4d62f/coverage.html](../results/20261225T121616Z-1de4d62f/coverage.html); [/home/piyan/XS/workspace/output/task-000003/workspace/ut&#95;project/results/20261225T121616Z-1de4d62f/native/cd035a087a06b6661c060156c15c94e9ff892d220e5e991e29a193bbdc256510/coverage.dat](../results/20261225T121616Z-1de4d62f/native/cd035a087a06b6661c060156c15c94e9ff892d220e5e991e29a193bbdc256510/coverage.dat)

### Scenario-to-case traceability

Each row is a planned contract. Matches are non-selftest cases with a tagged, passed/failed call phase, not proof of native execution or field checking. Raw outcomes are not requirement verdicts; rows can share nodeids.

Maintained contracts: [design](spec/design/CounterFilter.md); [verification](spec/verification/CounterFilter.md); [manual reviews](reviews).

| Scenario | Requirement / basis | Source | Scope / reason | Call-phase cases | Raw outcomes |
|---|---|---|---|---|---|
| SC-CAPACITY-DUP | CF-CAPACITY / open | [CounterFilter/design&#95;&#95;functional-points-counter-filter.md&#35;CF-FP-005; CounterFilter/verification&#95;&#95;counter-filter-20261024.md&#35;3; CounterFilter/CounterFilter.sv&#35;L226-L259; CounterFilter/FDP.scala&#35;L67-L69](../../CounterFilter/design__functional-points-counter-filter.md#CF-FP-005%3B%20CounterFilter%2Fverification__counter-filter-20261024.md%233%3B%20CounterFilter%2FCounterFilter.sv%23L226-L259%3B%20CounterFilter%2FFDP.scala%23L67-L69) | active | [C6](#case-6), [C1](#case-1), [C42](#case-42) | PASS: 3 |
| SC-CAPACITY-OVERFLOW | CF-CAPACITY / open | [CounterFilter/design&#95;&#95;functional-points-counter-filter.md&#35;CF-FP-005; CounterFilter/verification&#95;&#95;counter-filter-20261024.md&#35;3; CounterFilter/CounterFilter.sv&#35;L226-L259; CounterFilter/FDP.scala&#35;L67-L69](../../CounterFilter/design__functional-points-counter-filter.md#CF-FP-005%3B%20CounterFilter%2Fverification__counter-filter-20261024.md%233%3B%20CounterFilter%2FCounterFilter.sv%23L226-L259%3B%20CounterFilter%2FFDP.scala%23L67-L69) | deferred / 合法在途上限 12 与 13..15/满溢出的接受或丢弃语义来自实现与历史报告，basis=open，且无公开拒绝/占用端口；关闭条件为 owner 确认上限与溢出处置（必要时增加观察接口）。 | No matching call-phase candidates recorded | — |
| SC-CAPACITY-WRAP | CF-CAPACITY / open | [CounterFilter/design&#95;&#95;functional-points-counter-filter.md&#35;CF-FP-005; CounterFilter/verification&#95;&#95;counter-filter-20261024.md&#35;3; CounterFilter/CounterFilter.sv&#35;L226-L259; CounterFilter/FDP.scala&#35;L67-L69](../../CounterFilter/design__functional-points-counter-filter.md#CF-FP-005%3B%20CounterFilter%2Fverification__counter-filter-20261024.md%233%3B%20CounterFilter%2FCounterFilter.sv%23L226-L259%3B%20CounterFilter%2FFDP.scala%23L67-L69) | active | [C2](#case-2), [C42](#case-42) | PASS: 2 |
| SC-ENQ-INVALID-PORT | CF-ENQ / inferred | [CounterFilter/design&#95;&#95;functional-points-counter-filter.md&#35;CF-FP-002; CounterFilter/CounterFilter.sv&#35;L128-L145; CounterFilter/CounterFilter.sv&#35;L320-L499; CounterFilter/FDP.scala&#35;L96-L118](../../CounterFilter/design__functional-points-counter-filter.md#CF-FP-002%3B%20CounterFilter%2FCounterFilter.sv%23L128-L145%3B%20CounterFilter%2FCounterFilter.sv%23L320-L499%3B%20CounterFilter%2FFDP.scala%23L96-L118) | active | [C3](#case-3), [C42](#case-42) | PASS: 2 |
| SC-ENQ-MULTI-PORT | CF-ENQ / inferred | [CounterFilter/design&#95;&#95;functional-points-counter-filter.md&#35;CF-FP-002; CounterFilter/CounterFilter.sv&#35;L128-L145; CounterFilter/CounterFilter.sv&#35;L320-L499; CounterFilter/FDP.scala&#35;L96-L118](../../CounterFilter/design__functional-points-counter-filter.md#CF-FP-002%3B%20CounterFilter%2FCounterFilter.sv%23L128-L145%3B%20CounterFilter%2FCounterFilter.sv%23L320-L499%3B%20CounterFilter%2FFDP.scala%23L96-L118) | active | [C4](#case-4), [C6](#case-6), [C42](#case-42) | PASS: 3 |
| SC-ENQ-PAYLOAD-BOUNDARY | CF-ENQ / inferred | [CounterFilter/design&#95;&#95;functional-points-counter-filter.md&#35;CF-FP-002; CounterFilter/CounterFilter.sv&#35;L128-L145; CounterFilter/CounterFilter.sv&#35;L320-L499; CounterFilter/FDP.scala&#35;L96-L118](../../CounterFilter/design__functional-points-counter-filter.md#CF-FP-002%3B%20CounterFilter%2FCounterFilter.sv%23L128-L145%3B%20CounterFilter%2FCounterFilter.sv%23L320-L499%3B%20CounterFilter%2FFDP.scala%23L96-L118) | active | [C5](#case-5), [C42](#case-42) | PASS: 2 |
| SC-ENQ-SINGLE-PORT | CF-ENQ / inferred | [CounterFilter/design&#95;&#95;functional-points-counter-filter.md&#35;CF-FP-002; CounterFilter/CounterFilter.sv&#35;L128-L145; CounterFilter/CounterFilter.sv&#35;L320-L499; CounterFilter/FDP.scala&#35;L96-L118](../../CounterFilter/design__functional-points-counter-filter.md#CF-FP-002%3B%20CounterFilter%2FCounterFilter.sv%23L128-L145%3B%20CounterFilter%2FCounterFilter.sv%23L320-L499%3B%20CounterFilter%2FFDP.scala%23L96-L118) | active | [C7](#case-7) | PASS: 1 |
| SC-LEGAL-DOMAIN-MAX | CF-LEGAL-DOMAIN / open | [CounterFilter/FDP.scala&#35;L96-L112; CounterFilter/CounterFilter.sv&#35;L128-L145; CounterFilter/verification&#95;&#95;counter-filter-20261024.md&#35;3](../../CounterFilter/FDP.scala#L96-L112%3B%20CounterFilter%2FCounterFilter.sv%23L128-L145%3B%20CounterFilter%2Fverification__counter-filter-20261024.md%233) | active | [C8](#case-8), [C42](#case-42) | PASS: 2 |
| SC-LEGAL-DOMAIN-OVERFLOW | CF-LEGAL-DOMAIN / open | [CounterFilter/FDP.scala&#35;L96-L112; CounterFilter/CounterFilter.sv&#35;L128-L145; CounterFilter/verification&#95;&#95;counter-filter-20261024.md&#35;3](../../CounterFilter/FDP.scala#L96-L112%3B%20CounterFilter%2FCounterFilter.sv%23L128-L145%3B%20CounterFilter%2Fverification__counter-filter-20261024.md%233) | deferred / 合法上限与溢出处置 basis=open 且无公开拒绝/占用观察端口（OBS-OCCUPANCY/OBS-OVERFLOW）；关闭条件为 owner 合同确认或增加观察依据。 | No matching call-phase candidates recorded | — |
| SC-LIFETIME-BATCH | CF-LIFETIME / inferred | [CounterFilter/design&#95;&#95;functional-points-counter-filter.md&#35;CF-FP-004; CounterFilter/verification&#95;&#95;counter-filter-20261024.md&#35;3; CounterFilter/CounterFilter.sv&#35;L235-L259; CounterFilter/CounterFilter.sv&#35;L500-L612; CounterFilter/FDP.scala&#35;L119-L128](../../CounterFilter/design__functional-points-counter-filter.md#CF-FP-004%3B%20CounterFilter%2Fverification__counter-filter-20261024.md%233%3B%20CounterFilter%2FCounterFilter.sv%23L235-L259%3B%20CounterFilter%2FCounterFilter.sv%23L500-L612%3B%20CounterFilter%2FFDP.scala%23L119-L128) | active | [C9](#case-9), [C42](#case-42) | PASS: 2 |
| SC-LIFETIME-SINGLE | CF-LIFETIME / inferred | [CounterFilter/design&#95;&#95;functional-points-counter-filter.md&#35;CF-FP-004; CounterFilter/verification&#95;&#95;counter-filter-20261024.md&#35;3; CounterFilter/CounterFilter.sv&#35;L235-L259; CounterFilter/CounterFilter.sv&#35;L500-L612; CounterFilter/FDP.scala&#35;L119-L128](../../CounterFilter/design__functional-points-counter-filter.md#CF-FP-004%3B%20CounterFilter%2Fverification__counter-filter-20261024.md%233%3B%20CounterFilter%2FCounterFilter.sv%23L235-L259%3B%20CounterFilter%2FCounterFilter.sv%23L500-L612%3B%20CounterFilter%2FFDP.scala%23L119-L128) | active | [C10](#case-10) | PASS: 1 |
| SC-QUERY-COMBINATIONAL | CF-QUERY / inferred | [CounterFilter/design&#95;&#95;functional-points-counter-filter.md&#35;CF-FP-003; CounterFilter/CounterFilter.sv&#35;L749-L844; CounterFilter/FDP.scala&#35;L130-L142](../../CounterFilter/design__functional-points-counter-filter.md#CF-FP-003%3B%20CounterFilter%2FCounterFilter.sv%23L749-L844%3B%20CounterFilter%2FFDP.scala%23L130-L142) | active | [C11](#case-11), [C41](#case-41) | PASS: 2 |
| SC-QUERY-HIT-MISS | CF-QUERY / inferred | [CounterFilter/design&#95;&#95;functional-points-counter-filter.md&#35;CF-FP-003; CounterFilter/CounterFilter.sv&#35;L749-L844; CounterFilter/FDP.scala&#35;L130-L142](../../CounterFilter/design__functional-points-counter-filter.md#CF-FP-003%3B%20CounterFilter%2FCounterFilter.sv%23L749-L844%3B%20CounterFilter%2FFDP.scala%23L130-L142) | active | [C12](#case-12), [C42](#case-42), [C41](#case-41) | PASS: 3 |
| SC-QUERY-PARALLEL-IND | CF-QUERY / inferred | [CounterFilter/design&#95;&#95;functional-points-counter-filter.md&#35;CF-FP-003; CounterFilter/CounterFilter.sv&#35;L749-L844; CounterFilter/FDP.scala&#35;L130-L142](../../CounterFilter/design__functional-points-counter-filter.md#CF-FP-003%3B%20CounterFilter%2FCounterFilter.sv%23L749-L844%3B%20CounterFilter%2FFDP.scala%23L130-L142) | active | [C13](#case-13), [C42](#case-42), [C41](#case-41) | PASS: 3 |
| SC-RESET-ASYNC-CLEAR | CF-RESET-EMPTY / inferred | [CounterFilter/design&#95;&#95;functional-points-counter-filter.md&#35;CF-FP-001; CounterFilter/CounterFilter.sv&#35;L260-L318; CounterFilter/CounterFilter.sv&#35;L749-L844](../../CounterFilter/design__functional-points-counter-filter.md#CF-FP-001%3B%20CounterFilter%2FCounterFilter.sv%23L260-L318%3B%20CounterFilter%2FCounterFilter.sv%23L749-L844) | active | [C14](#case-14) | PASS: 1 |
| SC-RESET-EMPTY-CLEAN | CF-RESET-EMPTY / inferred | [CounterFilter/design&#95;&#95;functional-points-counter-filter.md&#35;CF-FP-001; CounterFilter/CounterFilter.sv&#35;L260-L318; CounterFilter/CounterFilter.sv&#35;L749-L844](../../CounterFilter/design__functional-points-counter-filter.md#CF-FP-001%3B%20CounterFilter%2FCounterFilter.sv%23L260-L318%3B%20CounterFilter%2FCounterFilter.sv%23L749-L844) | active | [C15](#case-15) | PASS: 1 |
| SC-RESET-LONG-CONTROL | CF-RESET-PIPELINE / open | [CounterFilter/verification&#95;&#95;counter-filter-20261024.md&#35;2026-10-26-更新复位校准; CounterFilter/CounterFilter.sv&#35;L608-L612; CounterFilter/design&#95;&#95;README.md&#35;4](../../CounterFilter/verification__counter-filter-20261024.md#2026-10-26-%E6%9B%B4%E6%96%B0%E5%A4%8D%E4%BD%8D%E6%A0%A1%E5%87%86%3B%20CounterFilter%2FCounterFilter.sv%23L608-L612%3B%20CounterFilter%2Fdesign__README.md%234) | active | [C16](#case-16) | PASS: 1 |
| SC-RESET-PIPELINE-SHORT | CF-RESET-PIPELINE / open | [CounterFilter/verification&#95;&#95;counter-filter-20261024.md&#35;2026-10-26-更新复位校准; CounterFilter/CounterFilter.sv&#35;L608-L612; CounterFilter/design&#95;&#95;README.md&#35;4](../../CounterFilter/verification__counter-filter-20261024.md#2026-10-26-%E6%9B%B4%E6%96%B0%E5%A4%8D%E4%BD%8D%E6%A0%A1%E5%87%86%3B%20CounterFilter%2FCounterFilter.sv%23L608-L612%3B%20CounterFilter%2Fdesign__README.md%234) | deferred / RTL last3CycleAlloc&#95;REG/&#95;1/&#95;2 位于无复位块（CounterFilter.sv&#35;L608-L612），属开放缺陷候选；关闭条件为上游修复或系统保证复位长度并提供独立预期。 | No matching call-phase candidates recorded | — |
| SC-SAME-CYCLE-ENQ-QUERY | CF-SAME-CYCLE / open | [CounterFilter/design&#95;&#95;functional-points-counter-filter.md&#35;CF-FP-006; CounterFilter/CounterFilter.sv&#35;L500-L574; CounterFilter/FDP.scala&#35;L105-L128](../../CounterFilter/design__functional-points-counter-filter.md#CF-FP-006%3B%20CounterFilter%2FCounterFilter.sv%23L500-L574%3B%20CounterFilter%2FFDP.scala%23L105-L128) | active | [C17](#case-17), [C42](#case-42) | PASS: 2 |
| SC-SAME-SLOT-COLLISION | CF-SAME-CYCLE / open | [CounterFilter/design&#95;&#95;functional-points-counter-filter.md&#35;CF-FP-006; CounterFilter/CounterFilter.sv&#35;L500-L574; CounterFilter/FDP.scala&#35;L105-L128](../../CounterFilter/design__functional-points-counter-filter.md#CF-FP-006%3B%20CounterFilter%2FCounterFilter.sv%23L500-L574%3B%20CounterFilter%2FFDP.scala%23L105-L128) | deferred / CF-FP-006 与生成 RTL 的同槽优先级相反，且合法上限 12 下可达性未确认；关闭条件为设计 owner 确认优先级/可达性并提供独立合同。 | No matching call-phase candidates recorded | — |

### Bug / issue records

Failed case count: 0. Current-run issue record count: 0. Independent root-cause count: not established. Each current failure needs its own CASE report.

### Detailed cases

Look up the exact nodeid in [cases.json](../results/20261225T121616Z-1de4d62f/cases.json) for full phase fields, capture text and truncation counts. Scenario tags refer to the planned contracts above. Implementation status, accepted stimulus, actual comparisons and per-UID completion are not established by this run receipt. Captured messages are not parsed into comparisons, completion or effective seed evidence. Waveform links do not prove analysis or continued file availability.

<a id="case-1"></a>

<details><summary>C1 · PASS · tests/test&#95;basic&#95;api.py::test&#95;capacity&#95;dup</summary>

- selftest: false; roles: api; scenario tags: SC-CAPACITY-DUP
- declared_native_seed: 960186; effective native seed: not proved by receipt.
- Native DUT: class: DUTCounterFilter; source: /home/piyan/XS/workspace/output/task-000003/workspace/ut&#95;project/dut/CounterFilter/&#95;&#95;init&#95;&#95;.py; matching build IDs: cd035a087a06b6661c060156c15c94e9ff892d220e5e991e29a193bbdc256510
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.008334674872457981 | not recorded |
| call | passed | 0.013751978054642677 | not recorded |
| teardown | passed | 0.02721924288198352 | not recorded |

</details>

<a id="case-2"></a>

<details><summary>C2 · PASS · tests/test&#95;basic&#95;api.py::test&#95;capacity&#95;wrap</summary>

- selftest: false; roles: api; scenario tags: SC-CAPACITY-WRAP
- declared_native_seed: 960186; effective native seed: not proved by receipt.
- Native DUT: class: DUTCounterFilter; source: /home/piyan/XS/workspace/output/task-000003/workspace/ut&#95;project/dut/CounterFilter/&#95;&#95;init&#95;&#95;.py; matching build IDs: cd035a087a06b6661c060156c15c94e9ff892d220e5e991e29a193bbdc256510
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0099069201387465 | not recorded |
| call | passed | 0.026050377869978547 | not recorded |
| teardown | passed | 0.020320211071521044 | not recorded |

</details>

<a id="case-3"></a>

<details><summary>C3 · PASS · tests/test&#95;basic&#95;api.py::test&#95;enq&#95;invalid&#95;port</summary>

- selftest: false; roles: api; scenario tags: SC-ENQ-INVALID-PORT
- declared_native_seed: 960186; effective native seed: not proved by receipt.
- Native DUT: class: DUTCounterFilter; source: /home/piyan/XS/workspace/output/task-000003/workspace/ut&#95;project/dut/CounterFilter/&#95;&#95;init&#95;&#95;.py; matching build IDs: cd035a087a06b6661c060156c15c94e9ff892d220e5e991e29a193bbdc256510
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.009885503211989999 | not recorded |
| call | passed | 0.03286130214110017 | not recorded |
| teardown | passed | 0.011998503934592009 | not recorded |

</details>

<a id="case-4"></a>

<details><summary>C4 · PASS · tests/test&#95;basic&#95;api.py::test&#95;enq&#95;multi&#95;port</summary>

- selftest: false; roles: api; scenario tags: SC-ENQ-MULTI-PORT
- declared_native_seed: 960186; effective native seed: not proved by receipt.
- Native DUT: class: DUTCounterFilter; source: /home/piyan/XS/workspace/output/task-000003/workspace/ut&#95;project/dut/CounterFilter/&#95;&#95;init&#95;&#95;.py; matching build IDs: cd035a087a06b6661c060156c15c94e9ff892d220e5e991e29a193bbdc256510
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00803673779591918 | not recorded |
| call | passed | 0.0361509220674634 | not recorded |
| teardown | passed | 0.019132838118821383 | not recorded |

</details>

<a id="case-5"></a>

<details><summary>C5 · PASS · tests/test&#95;basic&#95;api.py::test&#95;enq&#95;payload&#95;boundary</summary>

- selftest: false; roles: api; scenario tags: SC-ENQ-PAYLOAD-BOUNDARY
- declared_native_seed: 960186; effective native seed: not proved by receipt.
- Native DUT: class: DUTCounterFilter; source: /home/piyan/XS/workspace/output/task-000003/workspace/ut&#95;project/dut/CounterFilter/&#95;&#95;init&#95;&#95;.py; matching build IDs: cd035a087a06b6661c060156c15c94e9ff892d220e5e991e29a193bbdc256510
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.007980628870427608 | not recorded |
| call | passed | 0.06458284007385373 | not recorded |
| teardown | passed | 0.021532134851440787 | not recorded |

</details>

<a id="case-6"></a>

<details><summary>C6 · PASS · tests/test&#95;basic&#95;api.py::test&#95;enq&#95;same&#95;cycle&#95;duplicate&#95;batches</summary>

- selftest: false; roles: api; scenario tags: SC-CAPACITY-DUP, SC-ENQ-MULTI-PORT
- declared_native_seed: 960186; effective native seed: not proved by receipt.
- Native DUT: class: DUTCounterFilter; source: /home/piyan/XS/workspace/output/task-000003/workspace/ut&#95;project/dut/CounterFilter/&#95;&#95;init&#95;&#95;.py; matching build IDs: cd035a087a06b6661c060156c15c94e9ff892d220e5e991e29a193bbdc256510
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.008119954960420728 | not recorded |
| call | passed | 0.02611806709319353 | not recorded |
| teardown | passed | 0.014360645087435842 | not recorded |

</details>

<a id="case-7"></a>

<details><summary>C7 · PASS · tests/test&#95;basic&#95;api.py::test&#95;enq&#95;single&#95;port</summary>

- selftest: false; roles: api; scenario tags: SC-ENQ-SINGLE-PORT
- declared_native_seed: 960186; effective native seed: not proved by receipt.
- Native DUT: class: DUTCounterFilter; source: /home/piyan/XS/workspace/output/task-000003/workspace/ut&#95;project/dut/CounterFilter/&#95;&#95;init&#95;&#95;.py; matching build IDs: cd035a087a06b6661c060156c15c94e9ff892d220e5e991e29a193bbdc256510
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00800778903067112 | not recorded |
| call | passed | 0.039678050903603435 | not recorded |
| teardown | passed | 0.010230048093944788 | not recorded |

</details>

<a id="case-8"></a>

<details><summary>C8 · PASS · tests/test&#95;basic&#95;api.py::test&#95;legal&#95;domain&#95;max</summary>

- selftest: false; roles: api; scenario tags: SC-LEGAL-DOMAIN-MAX
- declared_native_seed: 960186; effective native seed: not proved by receipt.
- Native DUT: class: DUTCounterFilter; source: /home/piyan/XS/workspace/output/task-000003/workspace/ut&#95;project/dut/CounterFilter/&#95;&#95;init&#95;&#95;.py; matching build IDs: cd035a087a06b6661c060156c15c94e9ff892d220e5e991e29a193bbdc256510
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.009474918013438582 | not recorded |
| call | passed | 0.022449980955570936 | not recorded |
| teardown | passed | 0.011202852940186858 | not recorded |

</details>

<a id="case-9"></a>

<details><summary>C9 · PASS · tests/test&#95;basic&#95;api.py::test&#95;lifetime&#95;batch</summary>

- selftest: false; roles: api; scenario tags: SC-LIFETIME-BATCH
- declared_native_seed: 960186; effective native seed: not proved by receipt.
- Native DUT: class: DUTCounterFilter; source: /home/piyan/XS/workspace/output/task-000003/workspace/ut&#95;project/dut/CounterFilter/&#95;&#95;init&#95;&#95;.py; matching build IDs: cd035a087a06b6661c060156c15c94e9ff892d220e5e991e29a193bbdc256510
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.009477453073486686 | not recorded |
| call | passed | 0.0200257389806211 | not recorded |
| teardown | passed | 0.016647256910800934 | not recorded |

</details>

<a id="case-10"></a>

<details><summary>C10 · PASS · tests/test&#95;basic&#95;api.py::test&#95;lifetime&#95;single</summary>

- selftest: false; roles: api; scenario tags: SC-LIFETIME-SINGLE
- declared_native_seed: 960186; effective native seed: not proved by receipt.
- Native DUT: class: DUTCounterFilter; source: /home/piyan/XS/workspace/output/task-000003/workspace/ut&#95;project/dut/CounterFilter/&#95;&#95;init&#95;&#95;.py; matching build IDs: cd035a087a06b6661c060156c15c94e9ff892d220e5e991e29a193bbdc256510
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.010428944136947393 | not recorded |
| call | passed | 0.01265982398763299 | not recorded |
| teardown | passed | 0.01233864901587367 | not recorded |

</details>

<a id="case-11"></a>

<details><summary>C11 · PASS · tests/test&#95;basic&#95;api.py::test&#95;query&#95;combinational</summary>

- selftest: false; roles: api; scenario tags: SC-QUERY-COMBINATIONAL
- declared_native_seed: 960186; effective native seed: not proved by receipt.
- Native DUT: class: DUTCounterFilter; source: /home/piyan/XS/workspace/output/task-000003/workspace/ut&#95;project/dut/CounterFilter/&#95;&#95;init&#95;&#95;.py; matching build IDs: cd035a087a06b6661c060156c15c94e9ff892d220e5e991e29a193bbdc256510
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.009450368816033006 | not recorded |
| call | passed | 0.023497828980907798 | not recorded |
| teardown | passed | 0.013724533841013908 | not recorded |

</details>

<a id="case-12"></a>

<details><summary>C12 · PASS · tests/test&#95;basic&#95;api.py::test&#95;query&#95;hit&#95;miss</summary>

- selftest: false; roles: api; scenario tags: SC-QUERY-HIT-MISS
- declared_native_seed: 960186; effective native seed: not proved by receipt.
- Native DUT: class: DUTCounterFilter; source: /home/piyan/XS/workspace/output/task-000003/workspace/ut&#95;project/dut/CounterFilter/&#95;&#95;init&#95;&#95;.py; matching build IDs: cd035a087a06b6661c060156c15c94e9ff892d220e5e991e29a193bbdc256510
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.025650916853919625 | not recorded |
| call | passed | 0.015601460123434663 | not recorded |
| teardown | passed | 0.012231745989993215 | not recorded |

</details>

<a id="case-13"></a>

<details><summary>C13 · PASS · tests/test&#95;basic&#95;api.py::test&#95;query&#95;parallel&#95;ind</summary>

- selftest: false; roles: api; scenario tags: SC-QUERY-PARALLEL-IND
- declared_native_seed: 960186; effective native seed: not proved by receipt.
- Native DUT: class: DUTCounterFilter; source: /home/piyan/XS/workspace/output/task-000003/workspace/ut&#95;project/dut/CounterFilter/&#95;&#95;init&#95;&#95;.py; matching build IDs: cd035a087a06b6661c060156c15c94e9ff892d220e5e991e29a193bbdc256510
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.009501561056822538 | not recorded |
| call | passed | 0.014588937861844897 | not recorded |
| teardown | passed | 0.02163683599792421 | not recorded |

</details>

<a id="case-14"></a>

<details><summary>C14 · PASS · tests/test&#95;basic&#95;api.py::test&#95;reset&#95;async&#95;clear</summary>

- selftest: false; roles: api; scenario tags: SC-RESET-ASYNC-CLEAR
- declared_native_seed: 960186; effective native seed: not proved by receipt.
- Native DUT: class: DUTCounterFilter; source: /home/piyan/XS/workspace/output/task-000003/workspace/ut&#95;project/dut/CounterFilter/&#95;&#95;init&#95;&#95;.py; matching build IDs: cd035a087a06b6661c060156c15c94e9ff892d220e5e991e29a193bbdc256510
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0092427390627563 | not recorded |
| call | passed | 0.014350034995004535 | not recorded |
| teardown | passed | 0.01325252209790051 | not recorded |

</details>

<a id="case-15"></a>

<details><summary>C15 · PASS · tests/test&#95;basic&#95;api.py::test&#95;reset&#95;empty&#95;clean</summary>

- selftest: false; roles: api; scenario tags: SC-RESET-EMPTY-CLEAN
- declared_native_seed: 960186; effective native seed: not proved by receipt.
- Native DUT: class: DUTCounterFilter; source: /home/piyan/XS/workspace/output/task-000003/workspace/ut&#95;project/dut/CounterFilter/&#95;&#95;init&#95;&#95;.py; matching build IDs: cd035a087a06b6661c060156c15c94e9ff892d220e5e991e29a193bbdc256510
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.014536522096022964 | not recorded |
| call | passed | 0.005705638090148568 | not recorded |
| teardown | passed | 0.023548168130218983 | not recorded |

</details>

<a id="case-16"></a>

<details><summary>C16 · PASS · tests/test&#95;basic&#95;api.py::test&#95;reset&#95;long&#95;control</summary>

- selftest: false; roles: api; scenario tags: SC-RESET-LONG-CONTROL
- declared_native_seed: 960186; effective native seed: not proved by receipt.
- Native DUT: class: DUTCounterFilter; source: /home/piyan/XS/workspace/output/task-000003/workspace/ut&#95;project/dut/CounterFilter/&#95;&#95;init&#95;&#95;.py; matching build IDs: cd035a087a06b6661c060156c15c94e9ff892d220e5e991e29a193bbdc256510
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.009649103973060846 | not recorded |
| call | passed | 0.024358264170587063 | not recorded |
| teardown | passed | 0.018037237925454974 | not recorded |

</details>

<a id="case-17"></a>

<details><summary>C17 · PASS · tests/test&#95;basic&#95;api.py::test&#95;same&#95;cycle&#95;enq&#95;query</summary>

- selftest: false; roles: api; scenario tags: SC-SAME-CYCLE-ENQ-QUERY
- declared_native_seed: 960186; effective native seed: not proved by receipt.
- Native DUT: class: DUTCounterFilter; source: /home/piyan/XS/workspace/output/task-000003/workspace/ut&#95;project/dut/CounterFilter/&#95;&#95;init&#95;&#95;.py; matching build IDs: cd035a087a06b6661c060156c15c94e9ff892d220e5e991e29a193bbdc256510
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.009271031012758613 | not recorded |
| call | passed | 0.015630468958988786 | not recorded |
| teardown | passed | 0.16048739105463028 | not recorded |

</details>

<a id="case-18"></a>

<details><summary>C18 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;bundle&#95;binds&#95;all&#95;real&#95;exported&#95;ports</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 960186; effective native seed: not proved by receipt.
- Native DUT: class: DUTCounterFilter; source: /home/piyan/XS/workspace/output/task-000003/workspace/ut&#95;project/dut/CounterFilter/&#95;&#95;init&#95;&#95;.py; matching build IDs: cd035a087a06b6661c060156c15c94e9ff892d220e5e991e29a193bbdc256510

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.005894864210858941 | not recorded |
| call | passed | 0.0013918040785938501 | not recorded |
| teardown | passed | 0.005125179886817932 | not recorded |

</details>

<a id="case-19"></a>

<details><summary>C19 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;bundle&#95;direction&#95;mismatch&#95;is&#95;error</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 960186; effective native seed: not proved by receipt.
- Native DUT: class: DUTCounterFilter; source: /home/piyan/XS/workspace/output/task-000003/workspace/ut&#95;project/dut/CounterFilter/&#95;&#95;init&#95;&#95;.py; matching build IDs: cd035a087a06b6661c060156c15c94e9ff892d220e5e991e29a193bbdc256510

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0052474329713732 | not recorded |
| call | passed | 0.00046539586037397385 | not recorded |
| teardown | passed | 0.005536180920898914 | not recorded |

</details>

<a id="case-20"></a>

<details><summary>C20 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;bundle&#95;missing&#95;port&#95;is&#95;error&#95;without&#95;zero&#95;fill</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 960186; effective native seed: not proved by receipt.
- Native DUT: class: DUTCounterFilter; source: /home/piyan/XS/workspace/output/task-000003/workspace/ut&#95;project/dut/CounterFilter/&#95;&#95;init&#95;&#95;.py; matching build IDs: cd035a087a06b6661c060156c15c94e9ff892d220e5e991e29a193bbdc256510

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.005751192104071379 | not recorded |
| call | passed | 0.0005358199123293161 | not recorded |
| teardown | passed | 0.005759210791438818 | not recorded |

</details>

<a id="case-21"></a>

<details><summary>C21 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;bundle&#95;ownership&#95;unique&#95;and&#95;conflict&#95;controls</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00013498496264219284 | not recorded |
| call | passed | 0.0007278211414813995 | not recorded |
| teardown | passed | 0.00010929699055850506 | not recorded |

</details>

<a id="case-22"></a>

<details><summary>C22 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;bundle&#95;sample&#95;is&#95;live&#95;and&#95;output&#95;drive&#95;is&#95;rejected</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 960186; effective native seed: not proved by receipt.
- Native DUT: class: DUTCounterFilter; source: /home/piyan/XS/workspace/output/task-000003/workspace/ut&#95;project/dut/CounterFilter/&#95;&#95;init&#95;&#95;.py; matching build IDs: cd035a087a06b6661c060156c15c94e9ff892d220e5e991e29a193bbdc256510

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.005757412873208523 | not recorded |
| call | passed | 0.0008790190331637859 | not recorded |
| teardown | passed | 0.005261612124741077 | not recorded |

</details>

<a id="case-23"></a>

<details><summary>C23 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;bundle&#95;width&#95;mismatch&#95;is&#95;error</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 960186; effective native seed: not proved by receipt.
- Native DUT: class: DUTCounterFilter; source: /home/piyan/XS/workspace/output/task-000003/workspace/ut&#95;project/dut/CounterFilter/&#95;&#95;init&#95;&#95;.py; matching build IDs: cd035a087a06b6661c060156c15c94e9ff892d220e5e991e29a193bbdc256510

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0055174489971250296 | not recorded |
| call | passed | 0.0004566018469631672 | not recorded |
| teardown | passed | 0.004860851913690567 | not recorded |

</details>

<a id="case-24"></a>

<details><summary>C24 · PASS · tests/test&#95;coverage&#95;selftest.py::test&#95;auxiliary&#95;capture&#95;false&#95;group&#95;local&#95;report</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00010518194176256657 | not recorded |
| call | passed | 0.0005084581207484007 | not recorded |
| teardown | passed | 0.00014731893315911293 | not recorded |

</details>

<a id="case-25"></a>

<details><summary>C25 · PASS · tests/test&#95;coverage&#95;selftest.py::test&#95;coverage&#95;classification&#95;helpers&#95;and&#95;negative&#95;controls</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00015610805712640285 | not recorded |
| call | passed | 0.00024976814165711403 | not recorded |
| teardown | passed | 0.0001463238149881363 | not recorded |

</details>

<a id="case-26"></a>

<details><summary>C26 · PASS · tests/test&#95;coverage&#95;selftest.py::test&#95;coverage&#95;schema&#95;and&#95;checkpoint&#95;traceability</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00013463199138641357 | not recorded |
| call | passed | 0.0038034310564398766 | not recorded |
| teardown | passed | 0.00015813298523426056 | not recorded |

</details>

<a id="case-27"></a>

<details><summary>C27 · PASS · tests/test&#95;coverage&#95;selftest.py::test&#95;enq&#95;covergroup&#95;local&#95;sampling&#95;hits&#95;all&#95;bins&#95;and&#95;crosses</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0001167419832199812 | not recorded |
| call | passed | 0.0030962820164859295 | not recorded |
| teardown | passed | 0.0001585809513926506 | not recorded |

</details>

<a id="case-28"></a>

<details><summary>C28 · PASS · tests/test&#95;coverage&#95;selftest.py::test&#95;lifetime&#95;covergroup&#95;local&#95;sampling&#95;hits&#95;all&#95;bins&#95;and&#95;crosses</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00016068294644355774 | not recorded |
| call | passed | 0.0020913761109113693 | not recorded |
| teardown | passed | 0.00010324106551706791 | not recorded |

</details>

<a id="case-29"></a>

<details><summary>C29 · PASS · tests/test&#95;coverage&#95;selftest.py::test&#95;query&#95;covergroup&#95;local&#95;sampling&#95;hits&#95;all&#95;bins&#95;and&#95;crosses</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00010913703590631485 | not recorded |
| call | passed | 0.0042967889457941055 | not recorded |
| teardown | passed | 0.00011377595365047455 | not recorded |

</details>

<a id="case-30"></a>

<details><summary>C30 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;negative&#95;driver&#95;binding&#95;mismatch&#95;detected</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 960186; effective native seed: not proved by receipt.
- Native DUT: class: DUTCounterFilter; source: /home/piyan/XS/workspace/output/task-000003/workspace/ut&#95;project/dut/CounterFilter/&#95;&#95;init&#95;&#95;.py; matching build IDs: cd035a087a06b6661c060156c15c94e9ff892d220e5e991e29a193bbdc256510

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.013044109800830483 | not recorded |
| call | passed | 0.0037488460075110197 | not recorded |
| teardown | passed | 0.0073977140709757805 | not recorded |

</details>

<a id="case-31"></a>

<details><summary>C31 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;negative&#95;finish&#95;requires&#95;drained</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 960186; effective native seed: not proved by receipt.
- Native DUT: class: DUTCounterFilter; source: /home/piyan/XS/workspace/output/task-000003/workspace/ut&#95;project/dut/CounterFilter/&#95;&#95;init&#95;&#95;.py; matching build IDs: cd035a087a06b6661c060156c15c94e9ff892d220e5e991e29a193bbdc256510

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.008938819169998169 | not recorded |
| call | passed | 0.0023893159814178944 | not recorded |
| teardown | passed | 0.009635719936341047 | not recorded |

</details>

<a id="case-32"></a>

<details><summary>C32 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;negative&#95;transaction&#95;and&#95;decode&#95;errors</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 960186; effective native seed: not proved by receipt.
- Native DUT: class: DUTCounterFilter; source: /home/piyan/XS/workspace/output/task-000003/workspace/ut&#95;project/dut/CounterFilter/&#95;&#95;init&#95;&#95;.py; matching build IDs: cd035a087a06b6661c060156c15c94e9ff892d220e5e991e29a193bbdc256510

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.006724209059029818 | not recorded |
| call | passed | 0.0010170340538024902 | not recorded |
| teardown | passed | 0.006191391963511705 | not recorded |

</details>

<a id="case-33"></a>

<details><summary>C33 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;negative&#95;wrong&#95;expected&#95;rejected&#95;at&#95;scoreboard</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 960186; effective native seed: not proved by receipt.
- Native DUT: class: DUTCounterFilter; source: /home/piyan/XS/workspace/output/task-000003/workspace/ut&#95;project/dut/CounterFilter/&#95;&#95;init&#95;&#95;.py; matching build IDs: cd035a087a06b6661c060156c15c94e9ff892d220e5e991e29a193bbdc256510

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.008913442026823759 | not recorded |
| call | passed | 0.0027852258644998074 | not recorded |
| teardown | passed | 0.006755372975021601 | not recorded |

</details>

<a id="case-34"></a>

<details><summary>C34 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;positive&#95;async&#95;reset&#95;and&#95;clean&#95;release</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 960186; effective native seed: not proved by receipt.
- Native DUT: class: DUTCounterFilter; source: /home/piyan/XS/workspace/output/task-000003/workspace/ut&#95;project/dut/CounterFilter/&#95;&#95;init&#95;&#95;.py; matching build IDs: cd035a087a06b6661c060156c15c94e9ff892d220e5e991e29a193bbdc256510

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.008090001996606588 | not recorded |
| call | passed | 0.009989524027332664 | not recorded |
| teardown | passed | 0.006482840050011873 | not recorded |

</details>

<a id="case-35"></a>

<details><summary>C35 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;positive&#95;full&#95;bandwidth&#95;legal&#95;limit&#95;and&#95;wrap</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 960186; effective native seed: not proved by receipt.
- Native DUT: class: DUTCounterFilter; source: /home/piyan/XS/workspace/output/task-000003/workspace/ut&#95;project/dut/CounterFilter/&#95;&#95;init&#95;&#95;.py; matching build IDs: cd035a087a06b6661c060156c15c94e9ff892d220e5e991e29a193bbdc256510

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.007767566945403814 | not recorded |
| call | passed | 0.012220073956996202 | not recorded |
| teardown | passed | 0.006687138928100467 | not recorded |

</details>

<a id="case-36"></a>

<details><summary>C36 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;positive&#95;multi&#95;port&#95;and&#95;no&#95;query&#95;side&#95;effect</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 960186; effective native seed: not proved by receipt.
- Native DUT: class: DUTCounterFilter; source: /home/piyan/XS/workspace/output/task-000003/workspace/ut&#95;project/dut/CounterFilter/&#95;&#95;init&#95;&#95;.py; matching build IDs: cd035a087a06b6661c060156c15c94e9ff892d220e5e991e29a193bbdc256510

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.008409123169258237 | not recorded |
| call | passed | 0.006889407057315111 | not recorded |
| teardown | passed | 0.006221303017809987 | not recorded |

</details>

<a id="case-37"></a>

<details><summary>C37 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;positive&#95;same&#95;cycle&#95;and&#95;lifetime</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 960186; effective native seed: not proved by receipt.
- Native DUT: class: DUTCounterFilter; source: /home/piyan/XS/workspace/output/task-000003/workspace/ut&#95;project/dut/CounterFilter/&#95;&#95;init&#95;&#95;.py; matching build IDs: cd035a087a06b6661c060156c15c94e9ff892d220e5e991e29a193bbdc256510

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.008494816021993756 | not recorded |
| call | passed | 0.006305014947429299 | not recorded |
| teardown | passed | 0.00619136611931026 | not recorded |

</details>

<a id="case-38"></a>

<details><summary>C38 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;transaction&#95;api&#95;phases&#95;and&#95;invalid&#95;port&#95;payload</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 960186; effective native seed: not proved by receipt.
- Native DUT: class: DUTCounterFilter; source: /home/piyan/XS/workspace/output/task-000003/workspace/ut&#95;project/dut/CounterFilter/&#95;&#95;init&#95;&#95;.py; matching build IDs: cd035a087a06b6661c060156c15c94e9ff892d220e5e991e29a193bbdc256510

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.008963809115812182 | not recorded |
| call | passed | 0.00963078299537301 | not recorded |
| teardown | passed | 0.12156888004392385 | not recorded |

</details>

<a id="case-39"></a>

<details><summary>C39 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;transaction&#95;api&#95;strict&#95;validation&#95;and&#95;offers</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 960186; effective native seed: not proved by receipt.
- Native DUT: class: DUTCounterFilter; source: /home/piyan/XS/workspace/output/task-000003/workspace/ut&#95;project/dut/CounterFilter/&#95;&#95;init&#95;&#95;.py; matching build IDs: cd035a087a06b6661c060156c15c94e9ff892d220e5e991e29a193bbdc256510

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.006809212965890765 | not recorded |
| call | passed | 0.0005379768554121256 | not recorded |
| teardown | passed | 0.006202660966664553 | not recorded |

</details>

<a id="case-40"></a>

<details><summary>C40 · PASS · tests/test&#95;probe.py::test&#95;native&#95;dut&#95;fixture&#95;registration</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 960186; effective native seed: not proved by receipt.
- Native DUT: class: DUTCounterFilter; source: /home/piyan/XS/workspace/output/task-000003/workspace/ut&#95;project/dut/CounterFilter/&#95;&#95;init&#95;&#95;.py; matching build IDs: cd035a087a06b6661c060156c15c94e9ff892d220e5e991e29a193bbdc256510

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.006169648841023445 | not recorded |
| call | passed | 0.00045371707528829575 | not recorded |
| teardown | passed | 0.005962158087641001 | not recorded |

</details>

<a id="case-41"></a>

<details><summary>C41 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;comb&#95;query&#95;switching</summary>

- selftest: false; roles: random; scenario tags: SC-QUERY-COMBINATIONAL, SC-QUERY-HIT-MISS, SC-QUERY-PARALLEL-IND
- declared_native_seed: 960186; effective native seed: not proved by receipt.
- Native DUT: class: DUTCounterFilter; source: /home/piyan/XS/workspace/output/task-000003/workspace/ut&#95;project/dut/CounterFilter/&#95;&#95;init&#95;&#95;.py; matching build IDs: cd035a087a06b6661c060156c15c94e9ff892d220e5e991e29a193bbdc256510
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.008420397061854601 | not recorded |
| call | passed | 0.049693013075739145 | not recorded |
| teardown | passed | 0.03006366710178554 | not recorded |

</details>

<a id="case-42"></a>

<details><summary>C42 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;legal&#95;domain&#95;traffic</summary>

- selftest: false; roles: random; scenario tags: SC-CAPACITY-DUP, SC-CAPACITY-WRAP, SC-ENQ-INVALID-PORT, SC-ENQ-MULTI-PORT, SC-ENQ-PAYLOAD-BOUNDARY, SC-LEGAL-DOMAIN-MAX, SC-LIFETIME-BATCH, SC-QUERY-HIT-MISS, SC-QUERY-PARALLEL-IND, SC-SAME-CYCLE-ENQ-QUERY
- declared_native_seed: 960186; effective native seed: not proved by receipt.
- Native DUT: class: DUTCounterFilter; source: /home/piyan/XS/workspace/output/task-000003/workspace/ut&#95;project/dut/CounterFilter/&#95;&#95;init&#95;&#95;.py; matching build IDs: cd035a087a06b6661c060156c15c94e9ff892d220e5e991e29a193bbdc256510
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.009031516965478659 | not recorded |
| call | passed | 0.17847286094911397 | not recorded |
| teardown | passed | 0.010681526968255639 | not recorded |

</details>

### Run provenance and original artifacts

- Recorded runtime: python: /home/piyan/.venvs/ucagent/bin/python; toffee&#95;module: /home/piyan/.venvs/ucagent/lib/python3.12/site-packages/toffee/&#95;&#95;init&#95;&#95;.py; toffee&#95;version: 2.4.1; xcomm&#95;version: 2.1.0
- Recorded selection: keyword: ; markers: ; targets: tests
- Recorded exit code: 0 (not a hardware verdict)
- Source-map identity: files: 52; sha256: b073cbb3cbcc4a6771357d8a9e2b2d44b9570e3e17bd4b7c3a22a954ff03217c
- Receipt signature: 8cf297caadf5d5ba45364a0a8a6002ab4c3338795cee0541cd6449a6a8c9f7d5

The receipt and manifest retain source hashes and build identities. Equal requested or declared seeds do not establish identical native stimulus across versions.

- [results/20261225T121616Z-1de4d62f/cases.json](../results/20261225T121616Z-1de4d62f/cases.json)
- [results/20261225T121616Z-1de4d62f/junit.xml](../results/20261225T121616Z-1de4d62f/junit.xml)
- [results/20261225T121616Z-1de4d62f/manifest.json](../results/20261225T121616Z-1de4d62f/manifest.json)
- [results/20261225T121616Z-1de4d62f/receipt.json](../results/20261225T121616Z-1de4d62f/receipt.json)
- [results/20261225T121616Z-1de4d62f/stderr.log](../results/20261225T121616Z-1de4d62f/stderr.log)
- [results/20261225T121616Z-1de4d62f/stdout.log](../results/20261225T121616Z-1de4d62f/stdout.log)

<!-- toffee-ut-summary:end -->
