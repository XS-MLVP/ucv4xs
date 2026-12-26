
# Verification report

## 当前结论与验收范围

本任务按 full configured scope 完成 PhysicalStoreQueue 的 Toffee UT 工作流；当前交付基于签名全量 `results/20261226T035330Z-c65dd2e1`（seed 511117，75 节点：73 PASS / 2 FAIL；功能候选 50：48 PASS / 2 FAIL；selftest 25 PASS）。本报告交付的是验证结果与逐例缺陷记录，不宣称硬件验收通过或 RTL 根因已确认。

- 两个当前失败节点均已绑定同轮原始波形与当前全量 CASE：[BUG-001-CASE-003：CBO 写回背压第二拍错误位丢失](bugs/open/BUG-001-CASE-003-CBO写回背压第二拍错误位丢失当前全量复现/report.md) 与 [BUG-002-CASE-003：ESB 端口 1 在端口 0 未就绪时提前出队](bugs/open/BUG-002-CASE-003-ESB端口1在端口0未就绪时提前出队当前全量复现/report.md)。两例分类均为 `unconfirmed`（derive 模式无独立输入文档，相关 requirement 仍为 inferred/open），保持 open；前一全量 CASE-002 与定向复现 CASE-001 保留历史原义、不改绑。
- 功能覆盖：15 个正式覆盖组目标全部达成（总覆盖 100%），无 illegal 命中；原生覆盖要求且已采集并复核：line 9234/9236（99.98%，2 个 wrapper harness 零点 justified）、branch 830/830（100%）、toggle 45855/45855（100%），line_coverage audit 通过。
- 已知 gap：27 条 requirement 全部仍为 inferred/open（derive 模式无输入文档，需设计/接口负责人提供独立规格）；10 个静态候选中 2 个已由当前失败 CASE 复现，1 个 out-of-domain，其余 unconfirmed 与下一实验见 `reviews/PhysicalStoreQueue-static-review.md`。
- 设施状态：已修复 env 清理在 call 失败后重复抛出同一消费者异常导致的 teardown ERROR（仅当消费者异常尚未送达测试调用者时在退出时重抛），重跑当前全量后两失败节点均为 call FAIL、teardown passed；原始失败未改为 PASS。验收清单见 `reviews/PhysicalStoreQueue-handoff-inventory.md`。
- 下一步：设计/接口负责人确认 PSQ-SPECIAL-WB 写回背压保持合同与 PSQ-DEQ-ESB 端口依赖/顺序合同并修复后，在原节点及相邻对照复验；其余 unconfirmed 静态候选按 static-review 的下一实验补测。硬件通过目标未达到，阻塞于上述未确认合同与真实失败。

<!-- toffee-ut-summary:start -->

## ToffeeUT result

**Delivery status: FAIL**

- Run: [results/20261226T035330Z-c65dd2e1](../results/20261226T035330Z-c65dd2e1)
- Full selection: true; requested seed: 511117
- Full machine evidence: [delivery-summary.json](delivery-summary.json)

Counts are exact pytest nodeids. Non-selftest means functional-candidate selection, not proof of implementation or checking. Exit code 0 and coverage hits are not hardware PASS.

| Case population | Total | Raw outcomes |
|---|---:|---|
| all | 75 | FAIL: 2; PASS: 73 |
| functional | 50 | FAIL: 2; PASS: 48 |
| selftest | 25 | PASS: 25 |

### Scope and evidence gaps

- Unconfirmed requirements: PSQ-IFACE-001, PSQ-RESET-001, PSQ-WRITE-001, PSQ-WRITE-002, PSQ-STAGE-001, PSQ-STAGE-002, PSQ-STAGE-003, PSQ-READY-001, PSQ-READY-002, PSQ-PERMIT-001, PSQ-BYTE-001, PSQ-FORWARD-001, PSQ-FORWARD-002, PSQ-FORWARD-003, PSQ-DEQ-001, PSQ-DEQ-002, PSQ-DEQ-003, PSQ-SPECIAL-001, PSQ-SPECIAL-002, PSQ-SPECIAL-003, PSQ-SPECIAL-004, PSQ-RECOVER-001, PSQ-RECOVER-002, PSQ-CAPACITY-001, PSQ-CONCURRENT-001, PSQ-CHILD-001, PSQ-OBS-001
- Scope exclusions: static:S-DEQ-WBERR-1, static:S-ESB-PORT1-1, static:S-DEQ-UQPAIR-1, static:S-FWD-RESET-1, static:S-FWD-X16-1, static:S-DEQ-UNCX16-1, static:S-PSQ-STARE-1, static:S-PSQ-RSTOUT-1, static:S-UQ-ENQ-1, static:S-PSQ-CANCEL-1
- Static candidates: id: S-DEQ-WBERR-1; source: PhysicalStoreQueue/DeqModule.sv; status: unconfirmed, id: S-ESB-PORT1-1; source: PhysicalStoreQueue/EnterSbufferQueue.sv; status: unconfirmed, id: S-DEQ-UQPAIR-1; source: PhysicalStoreQueue/DeqModule.sv; status: unconfirmed, id: S-FWD-RESET-1; source: PhysicalStoreQueue/ForwardModule.sv; status: unconfirmed, id: S-FWD-X16-1; source: PhysicalStoreQueue/ForwardModule.sv; status: unconfirmed, id: S-DEQ-UNCX16-1; source: PhysicalStoreQueue/DeqModule.sv; status: unconfirmed, id: S-PSQ-STARE-1; source: PhysicalStoreQueue/PhysicalStoreQueue.sv; status: unconfirmed, id: S-PSQ-RSTOUT-1; source: PhysicalStoreQueue/PhysicalStoreQueue.sv; status: unconfirmed, id: S-UQ-ENQ-1; source: PhysicalStoreQueue/UnalignQueue.sv; status: out-of-domain, id: S-PSQ-CANCEL-1; source: PhysicalStoreQueue/PhysicalStoreQueue.sv; status: unconfirmed

Functional coverage target met: true. Native coverage required: true; review state: complete.

| Native metric | Collection | Hit / found | Zero points | Raw | Effective | Justified | Optional gaps | Target |
|---|---|---:|---:|---:|---:|---:|---:|---|
| line | collected | 9234 / 9236 | 2 | 99.98% | 100.00% | 2 | 0 | 99% (met) |
| branch | collected | 830 / 830 | 0 | 100.00% | 100.00% | 0 | 0 | 99% (met) |
| toggle | collected | 45855 / 45855 | 0 | 100.00% | 100.00% | 0 | 0 | 90% (met) |

Coverage artifacts: [/home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/results/20261226T035330Z-c65dd2e1/functional-coverage.json](../results/20261226T035330Z-c65dd2e1/functional-coverage.json); [/home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/results/20261226T035330Z-c65dd2e1/coverage.html](../results/20261226T035330Z-c65dd2e1/coverage.html); [/home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/results/20261226T035330Z-c65dd2e1/native/2688748fa7230e0299e351182d8a628c5fd4f6c3fb7a56abbcd695d57886a31b/coverage.dat](../results/20261226T035330Z-c65dd2e1/native/2688748fa7230e0299e351182d8a628c5fd4f6c3fb7a56abbcd695d57886a31b/coverage.dat)

### Scenario-to-case traceability

Each row is a planned contract. Matches are non-selftest cases with a tagged, passed/failed call phase, not proof of native execution or field checking. Raw outcomes are not requirement verdicts; rows can share nodeids.

Maintained contracts: [design](spec/design/PhysicalStoreQueue.md); [verification](spec/verification/PhysicalStoreQueue.md); [manual reviews](reviews).

| Scenario | Requirement / basis | Source | Scope / reason | Call-phase cases | Raw outcomes |
|---|---|---|---|---|---|
| PSQ-BYTE-SIZE-OFFSET | PSQ-BYTE-001 / inferred | [PhysicalStoreQueue/NewStoreQueue.scala](../../PhysicalStoreQueue/NewStoreQueue.scala) | active | [C3](#case-3), [C27](#case-27), [C32](#case-32) | PASS: 3 |
| PSQ-BYTE-WB-NC | PSQ-BYTE-001 / inferred | [PhysicalStoreQueue/NewStoreQueue.scala](../../PhysicalStoreQueue/NewStoreQueue.scala) | active | [C33](#case-33) | PASS: 1 |
| PSQ-CAPACITY-BOUNDS | PSQ-CAPACITY-001 / inferred | [PhysicalStoreQueue/NewStoreQueue.scala](../../PhysicalStoreQueue/NewStoreQueue.scala) | active | [C34](#case-34), [C40](#case-40) | PASS: 2 |
| PSQ-CAPACITY-FORCEWRITE | PSQ-CAPACITY-001 / inferred | [PhysicalStoreQueue/NewStoreQueue.scala](../../PhysicalStoreQueue/NewStoreQueue.scala) | active | [C35](#case-35) | PASS: 1 |
| PSQ-CHILD-FAIL-REPRO | PSQ-CHILD-001 / inferred | [PhysicalStoreQueue/filelist.f](../../PhysicalStoreQueue/filelist.f) | active | [C36](#case-36), [C68](#case-68), [C69](#case-69) | FAIL: 2; PASS: 1 |
| PSQ-CHILD-REAL-INST | PSQ-CHILD-001 / inferred | [PhysicalStoreQueue/filelist.f](../../PhysicalStoreQueue/filelist.f) | active | [C37](#case-37) | PASS: 1 |
| PSQ-CONCURRENT-CONTROLLED | PSQ-CONCURRENT-001 / open | [PhysicalStoreQueue/verification&#95;&#95;plan.md](../../PhysicalStoreQueue/verification__plan.md) | active | [C29](#case-29), [C38](#case-38) | PASS: 2 |
| PSQ-CONCURRENT-SEEDED | PSQ-CONCURRENT-001 / open | [PhysicalStoreQueue/verification&#95;&#95;plan.md](../../PhysicalStoreQueue/verification__plan.md) | active | [C30](#case-30), [C39](#case-39) | PASS: 2 |
| PSQ-DEQ-ESB | PSQ-DEQ-002 / inferred | [PhysicalStoreQueue/NewStoreQueue.scala](../../PhysicalStoreQueue/NewStoreQueue.scala) | active | [C5](#case-5), [C27](#case-27), [C30](#case-30), [C42](#case-42), [C69](#case-69) | FAIL: 1; PASS: 4 |
| PSQ-DEQ-MIXED-ORDER | PSQ-DEQ-003 / open | [PhysicalStoreQueue/design&#95;&#95;physical-store-queue.md](../../PhysicalStoreQueue/design__physical-store-queue.md) | active | [C41](#case-41) | PASS: 1 |
| PSQ-DEQ-ORDINARY | PSQ-DEQ-001 / inferred | [PhysicalStoreQueue/NewStoreQueue.scala](../../PhysicalStoreQueue/NewStoreQueue.scala) | active | [C3](#case-3), [C5](#case-5), [C27](#case-27), [C30](#case-30) | PASS: 4 |
| PSQ-FORWARD-ALIAS | PSQ-FORWARD-002 / open | [PhysicalStoreQueue/design&#95;&#95;physical-store-queue.md](../../PhysicalStoreQueue/design__physical-store-queue.md) | active | [C43](#case-43) | PASS: 1 |
| PSQ-FORWARD-PIPE | PSQ-FORWARD-001 / inferred | [PhysicalStoreQueue/NewStoreQueue.scala](../../PhysicalStoreQueue/NewStoreQueue.scala) | active | [C2](#case-2), [C28](#case-28), [C44](#case-44) | PASS: 3 |
| PSQ-FORWARD-SAFETY | PSQ-FORWARD-003 / inferred | [PhysicalStoreQueue/NewStoreQueue.scala](../../PhysicalStoreQueue/NewStoreQueue.scala) | active | [C45](#case-45), [C44](#case-44) | PASS: 2 |
| PSQ-IFACE-DECOUPLED | PSQ-IFACE-001 / inferred | [PhysicalStoreQueue/PhysicalStoreQueue.sv](../../PhysicalStoreQueue/PhysicalStoreQueue.sv) | active | [C5](#case-5), [C27](#case-27), [C29](#case-29) | PASS: 3 |
| PSQ-IFACE-VALIDONLY | PSQ-IFACE-001 / inferred | [PhysicalStoreQueue/PhysicalStoreQueue.sv](../../PhysicalStoreQueue/PhysicalStoreQueue.sv) | active | [C46](#case-46) | PASS: 1 |
| PSQ-OBS-AUDIT | PSQ-OBS-001 / open | [PhysicalStoreQueue/PhysicalStoreQueue.sv](../../PhysicalStoreQueue/PhysicalStoreQueue.sv) | active | [C47](#case-47) | PASS: 1 |
| PSQ-PERMIT-EXCEPTION | PSQ-PERMIT-001 / inferred | [PhysicalStoreQueue/NewStoreQueue.scala](../../PhysicalStoreQueue/NewStoreQueue.scala) | active | [C4](#case-4) | PASS: 1 |
| PSQ-PERMIT-GATE | PSQ-PERMIT-001 / inferred | [PhysicalStoreQueue/NewStoreQueue.scala](../../PhysicalStoreQueue/NewStoreQueue.scala) | active | [C3](#case-3), [C48](#case-48) | PASS: 2 |
| PSQ-READY-EMPTY-FULL | PSQ-READY-002 / inferred | [PhysicalStoreQueue/NewStoreQueue.scala](../../PhysicalStoreQueue/NewStoreQueue.scala) | active | [C49](#case-49) | PASS: 1 |
| PSQ-READY-REDIRECT | PSQ-READY-001 / inferred | [PhysicalStoreQueue/NewStoreQueue.scala](../../PhysicalStoreQueue/NewStoreQueue.scala) | active | [C51](#case-51) | PASS: 1 |
| PSQ-READY-VEC | PSQ-READY-001 / inferred | [PhysicalStoreQueue/NewStoreQueue.scala](../../PhysicalStoreQueue/NewStoreQueue.scala) | active | [C3](#case-3), [C1](#case-1), [C31](#case-31), [C50](#case-50) | PASS: 4 |
| PSQ-READY-WRAP | PSQ-READY-002 / inferred | [PhysicalStoreQueue/NewStoreQueue.scala](../../PhysicalStoreQueue/NewStoreQueue.scala) | active | [C52](#case-52) | PASS: 1 |
| PSQ-RECOVER-REDIRECT | PSQ-RECOVER-001 / inferred | [PhysicalStoreQueue/NewStoreQueue.scala](../../PhysicalStoreQueue/NewStoreQueue.scala) | active | [C53](#case-53), [C55](#case-55), [C54](#case-54) | PASS: 3 |
| PSQ-RECOVER-REUSE | PSQ-RECOVER-002 / open | [PhysicalStoreQueue/design&#95;&#95;physical-store-queue.md](../../PhysicalStoreQueue/design__physical-store-queue.md) | active | [C56](#case-56) | PASS: 1 |
| PSQ-RESET-IDLE | PSQ-RESET-001 / open | [PhysicalStoreQueue/PhysicalStoreQueue.sv](../../PhysicalStoreQueue/PhysicalStoreQueue.sv) | active | [C3](#case-3) | PASS: 1 |
| PSQ-RESET-INFLIGHT | PSQ-RESET-001 / open | [PhysicalStoreQueue/PhysicalStoreQueue.sv](../../PhysicalStoreQueue/PhysicalStoreQueue.sv) | active | [C57](#case-57) | PASS: 1 |
| PSQ-SPECIAL-CBO | PSQ-SPECIAL-002 / inferred | [PhysicalStoreQueue/NewStoreQueue.scala](../../PhysicalStoreQueue/NewStoreQueue.scala) | active | [C30](#case-30), [C58](#case-58), [C40](#case-40) | PASS: 3 |
| PSQ-SPECIAL-EXCEPTION | PSQ-SPECIAL-003 / open | [PhysicalStoreQueue/DeqModule.sv](../../PhysicalStoreQueue/DeqModule.sv) | active | [C59](#case-59) | PASS: 1 |
| PSQ-SPECIAL-NC-IO | PSQ-SPECIAL-001 / inferred | [PhysicalStoreQueue/NewStoreQueue.scala](../../PhysicalStoreQueue/NewStoreQueue.scala) | active | [C30](#case-30), [C60](#case-60) | PASS: 2 |
| PSQ-SPECIAL-WB | PSQ-SPECIAL-004 / open | [PhysicalStoreQueue/design&#95;&#95;physical-store-queue.md](../../PhysicalStoreQueue/design__physical-store-queue.md) | active | [C61](#case-61), [C68](#case-68) | FAIL: 1; PASS: 1 |
| PSQ-STAGE-CROSS16 | PSQ-STAGE-003 / inferred | [PhysicalStoreQueue/NewStoreQueue.scala](../../PhysicalStoreQueue/NewStoreQueue.scala) | active | [C62](#case-62) | PASS: 1 |
| PSQ-STAGE-MEMTYPE | PSQ-STAGE-002 / open | [PhysicalStoreQueue/NewStoreQueue.scala](../../PhysicalStoreQueue/NewStoreQueue.scala) | active | [C30](#case-30), [C63](#case-63), [C64](#case-64) | PASS: 3 |
| PSQ-STAGE-S2-PAIR | PSQ-STAGE-001 / inferred | [PhysicalStoreQueue/NewStoreQueue.scala](../../PhysicalStoreQueue/NewStoreQueue.scala) | active | [C3](#case-3), [C2](#case-2), [C4](#case-4), [C31](#case-31), [C64](#case-64) | PASS: 5 |
| PSQ-STAGE-TLB-RETRY | PSQ-STAGE-001 / inferred | [PhysicalStoreQueue/NewStoreQueue.scala](../../PhysicalStoreQueue/NewStoreQueue.scala) | active | [C6](#case-6) | PASS: 1 |
| PSQ-STAGE-UQ-READY | PSQ-STAGE-003 / inferred | [PhysicalStoreQueue/NewStoreQueue.scala](../../PhysicalStoreQueue/NewStoreQueue.scala) | active | [C7](#case-7), [C65](#case-65) | PASS: 2 |
| PSQ-WRITE-STA-CANCEL | PSQ-WRITE-001 / inferred | [PhysicalStoreQueue/NewStoreQueue.scala](../../PhysicalStoreQueue/NewStoreQueue.scala) | active | [C67](#case-67) | PASS: 1 |
| PSQ-WRITE-STA-LANE | PSQ-WRITE-001 / inferred | [PhysicalStoreQueue/NewStoreQueue.scala](../../PhysicalStoreQueue/NewStoreQueue.scala) | active | [C1](#case-1), [C6](#case-6), [C31](#case-31), [C66](#case-66), [C40](#case-40) | PASS: 5 |
| PSQ-WRITE-STD-LANE | PSQ-WRITE-002 / inferred | [PhysicalStoreQueue/NewStoreQueue.scala](../../PhysicalStoreQueue/NewStoreQueue.scala) | active | [C1](#case-1), [C31](#case-31), [C66](#case-66) | PASS: 3 |

### Bug / issue records

Failed case count: 2. Current-run issue record count: 2. Independent root-cause count: not established. Each current failure needs its own CASE report.

BUG numbers group suspected-related cases; sharing a BUG number is not a root-cause claim and is not an independent root-cause count. Each current failing nodeid owns one open CASE report.

| Maintained issue | BUG / CASE | Classification | State | Source requirement | Cases |
|---|---|---|---|---|---|
| [docs/bugs/open/BUG-001-CASE-003-CBO写回背压第二拍错误位丢失当前全量复现/report.md](bugs/open/BUG-001-CASE-003-CBO%E5%86%99%E5%9B%9E%E8%83%8C%E5%8E%8B%E7%AC%AC%E4%BA%8C%E6%8B%8D%E9%94%99%E8%AF%AF%E4%BD%8D%E4%B8%A2%E5%A4%B1%E5%BD%93%E5%89%8D%E5%85%A8%E9%87%8F%E5%A4%8D%E7%8E%B0/report.md) | 001 / 003 | unconfirmed | open | PSQ-SPECIAL-WB | [C68](#case-68) |
| [docs/bugs/open/BUG-002-CASE-003-ESB端口1在端口0未就绪时提前出队当前全量复现/report.md](bugs/open/BUG-002-CASE-003-ESB%E7%AB%AF%E5%8F%A31%E5%9C%A8%E7%AB%AF%E5%8F%A30%E6%9C%AA%E5%B0%B1%E7%BB%AA%E6%97%B6%E6%8F%90%E5%89%8D%E5%87%BA%E9%98%9F%E5%BD%93%E5%89%8D%E5%85%A8%E9%87%8F%E5%A4%8D%E7%8E%B0/report.md) | 002 / 003 | unconfirmed | open | PSQ-DEQ-ESB | [C69](#case-69) |

### Detailed cases

Look up the exact nodeid in [cases.json](../results/20261226T035330Z-c65dd2e1/cases.json) for full phase fields, capture text and truncation counts. Scenario tags refer to the planned contracts above. Implementation status, accepted stimulus, actual comparisons and per-UID completion are not established by this run receipt. Captured messages are not parsed into comparisons, completion or effective seed evidence. Waveform links do not prove analysis or continued file availability.

<a id="case-1"></a>

<details><summary>C1 · PASS · tests/test&#95;basic&#95;api.py::test&#95;dual&#95;lane&#95;write&#95;ready&#95;vectors&#95;and&#95;prefix</summary>

- selftest: false; roles: api; scenario tags: PSQ-READY-VEC, PSQ-WRITE-STA-LANE, PSQ-WRITE-STD-LANE
- declared_native_seed: 511117; effective native seed: not proved by receipt.
- Native DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2688748fa7230e0299e351182d8a628c5fd4f6c3fb7a56abbcd695d57886a31b
- Waveform: [results/20261226T035330Z-c65dd2e1/waveforms/main/dut-1.fst](../results/20261226T035330Z-c65dd2e1/waveforms/main/dut-1.fst); DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.18491744087077677 | not recorded |
| call | passed | 0.10877792211249471 | not recorded |
| teardown | passed | 0.3630764689296484 | not recorded |

</details>

<a id="case-2"></a>

<details><summary>C2 · PASS · tests/test&#95;basic&#95;api.py::test&#95;forward&#95;pipeline&#95;no&#95;match&#95;kill&#95;and&#95;store&#95;match</summary>

- selftest: false; roles: api; scenario tags: PSQ-FORWARD-PIPE, PSQ-STAGE-S2-PAIR
- declared_native_seed: 511117; effective native seed: not proved by receipt.
- Native DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2688748fa7230e0299e351182d8a628c5fd4f6c3fb7a56abbcd695d57886a31b
- Waveform: [results/20261226T035330Z-c65dd2e1/waveforms/main/dut-3.fst](../results/20261226T035330Z-c65dd2e1/waveforms/main/dut-3.fst); DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.20909783709794283 | not recorded |
| call | passed | 0.12181920604780316 | not recorded |
| teardown | passed | 0.3732492011040449 | not recorded |

</details>

<a id="case-3"></a>

<details><summary>C3 · PASS · tests/test&#95;basic&#95;api.py::test&#95;reset&#95;idle&#95;and&#95;minimal&#95;aligned&#95;store&#95;completes</summary>

- selftest: false; roles: api; scenario tags: PSQ-BYTE-SIZE-OFFSET, PSQ-DEQ-ORDINARY, PSQ-PERMIT-GATE, PSQ-READY-VEC, PSQ-RESET-IDLE, PSQ-STAGE-S2-PAIR
- declared_native_seed: 511117; effective native seed: not proved by receipt.
- Native DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2688748fa7230e0299e351182d8a628c5fd4f6c3fb7a56abbcd695d57886a31b
- Waveform: [results/20261226T035330Z-c65dd2e1/waveforms/main/dut-0.fst](../results/20261226T035330Z-c65dd2e1/waveforms/main/dut-0.fst); DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.21068410179577768 | not recorded |
| call | passed | 0.07462961389683187 | not recorded |
| teardown | passed | 0.4316393081098795 | not recorded |

</details>

<a id="case-4"></a>

<details><summary>C4 · PASS · tests/test&#95;basic&#95;api.py::test&#95;s2&#95;exception&#95;blocks&#95;write&#95;and&#95;unpaired&#95;probe&#95;is&#95;ignored</summary>

- selftest: false; roles: api; scenario tags: PSQ-PERMIT-EXCEPTION, PSQ-STAGE-S2-PAIR
- declared_native_seed: 511117; effective native seed: not proved by receipt.
- Native DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2688748fa7230e0299e351182d8a628c5fd4f6c3fb7a56abbcd695d57886a31b
- Waveform: [results/20261226T035330Z-c65dd2e1/waveforms/main/dut-4.fst](../results/20261226T035330Z-c65dd2e1/waveforms/main/dut-4.fst); DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.17041985411196947 | not recorded |
| call | passed | 0.10100374487228692 | not recorded |
| teardown | passed | 0.3580383132211864 | not recorded |

</details>

<a id="case-5"></a>

<details><summary>C5 · PASS · tests/test&#95;basic&#95;api.py::test&#95;sbuffer&#95;backpressure&#95;holds&#95;request&#95;then&#95;fires</summary>

- selftest: false; roles: api; scenario tags: PSQ-DEQ-ESB, PSQ-DEQ-ORDINARY, PSQ-IFACE-DECOUPLED
- declared_native_seed: 511117; effective native seed: not proved by receipt.
- Native DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2688748fa7230e0299e351182d8a628c5fd4f6c3fb7a56abbcd695d57886a31b
- Waveform: [results/20261226T035330Z-c65dd2e1/waveforms/main/dut-5.fst](../results/20261226T035330Z-c65dd2e1/waveforms/main/dut-5.fst); DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.17083030892536044 | not recorded |
| call | passed | 0.0968008351046592 | not recorded |
| teardown | passed | 0.3627660858910531 | not recorded |

</details>

<a id="case-6"></a>

<details><summary>C6 · PASS · tests/test&#95;basic&#95;api.py::test&#95;sta&#95;first&#95;last&#95;request&#95;and&#95;tlb&#95;miss&#95;retry</summary>

- selftest: false; roles: api; scenario tags: PSQ-STAGE-TLB-RETRY, PSQ-WRITE-STA-LANE
- declared_native_seed: 511117; effective native seed: not proved by receipt.
- Native DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2688748fa7230e0299e351182d8a628c5fd4f6c3fb7a56abbcd695d57886a31b
- Waveform: [results/20261226T035330Z-c65dd2e1/waveforms/main/dut-2.fst](../results/20261226T035330Z-c65dd2e1/waveforms/main/dut-2.fst); DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.170913009904325 | not recorded |
| call | passed | 0.09647228801622987 | not recorded |
| teardown | passed | 0.4173314778599888 | not recorded |

</details>

<a id="case-7"></a>

<details><summary>C7 · PASS · tests/test&#95;basic&#95;api.py::test&#95;unalign&#95;queue&#95;ready&#95;refusal&#95;and&#95;matching&#95;acceptance</summary>

- selftest: false; roles: api; scenario tags: PSQ-STAGE-UQ-READY
- declared_native_seed: 511117; effective native seed: not proved by receipt.
- Native DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2688748fa7230e0299e351182d8a628c5fd4f6c3fb7a56abbcd695d57886a31b
- Waveform: [results/20261226T035330Z-c65dd2e1/waveforms/main/dut-6.fst](../results/20261226T035330Z-c65dd2e1/waveforms/main/dut-6.fst); DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.16982987918891013 | not recorded |
| call | passed | 0.048331975005567074 | not recorded |
| teardown | passed | 0.3622078620828688 | not recorded |

</details>

<a id="case-8"></a>

<details><summary>C8 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;aux&#95;coverage&#95;group&#95;capture&#95;false</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00010498915798962116 | not recorded |
| call | passed | 0.0004175750073045492 | not recorded |
| teardown | passed | 0.00010172906331717968 | not recorded |

</details>

<a id="case-9"></a>

<details><summary>C9 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;bundle&#95;manifest&#95;real&#95;dut&#95;positive</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 511117; effective native seed: not proved by receipt.
- Native DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2688748fa7230e0299e351182d8a628c5fd4f6c3fb7a56abbcd695d57886a31b

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.1663098931312561 | not recorded |
| call | passed | 0.004201708827167749 | not recorded |
| teardown | passed | 0.3551362380385399 | not recorded |

</details>

<a id="case-10"></a>

<details><summary>C10 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;bundle&#95;negative&#95;controls</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 511117; effective native seed: not proved by receipt.
- Native DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2688748fa7230e0299e351182d8a628c5fd4f6c3fb7a56abbcd695d57886a31b

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.1670072670094669 | not recorded |
| call | passed | 0.005893619963899255 | not recorded |
| teardown | passed | 0.3559968101326376 | not recorded |

</details>

<a id="case-11"></a>

<details><summary>C11 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;completion&#95;obligations</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 9.971112012863159e-05 | not recorded |
| call | passed | 0.0015632959548383951 | not recorded |
| teardown | passed | 0.00010117795318365097 | not recorded |

</details>

<a id="case-12"></a>

<details><summary>C12 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;esb&#95;port1&#95;change&#95;without&#95;port0&#95;fire&#95;rejected</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0001032107975333929 | not recorded |
| call | passed | 0.0015077139250934124 | not recorded |
| teardown | passed | 0.00010307389311492443 | not recorded |

</details>

<a id="case-13"></a>

<details><summary>C13 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;esb&#95;port1&#95;shift&#95;allows&#95;payload&#95;advance</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00011223694309592247 | not recorded |
| call | passed | 0.002734212204813957 | not recorded |
| teardown | passed | 0.00010464084334671497 | not recorded |

</details>

<a id="case-14"></a>

<details><summary>C14 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;forward&#95;kill&#95;positive</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00012093386612832546 | not recorded |
| call | passed | 0.001990525983273983 | not recorded |
| teardown | passed | 0.00010348903015255928 | not recorded |

</details>

<a id="case-15"></a>

<details><summary>C15 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;forward&#95;negative&#95;killed&#95;but&#95;responded</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00010810093954205513 | not recorded |
| call | passed | 0.0019735919777303934 | not recorded |
| teardown | passed | 0.00010417797602713108 | not recorded |

</details>

<a id="case-16"></a>

<details><summary>C16 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;forward&#95;negative&#95;missing&#95;response</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0001070220023393631 | not recorded |
| call | passed | 0.0020737939048558474 | not recorded |
| teardown | passed | 0.0001056860201060772 | not recorded |

</details>

<a id="case-17"></a>

<details><summary>C17 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;forward&#95;negative&#95;unsolicited&#95;response</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00010216189548373222 | not recorded |
| call | passed | 0.0008779701311141253 | not recorded |
| teardown | passed | 0.00010295095853507519 | not recorded |

</details>

<a id="case-18"></a>

<details><summary>C18 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;forward&#95;positive</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0001030841376632452 | not recorded |
| call | passed | 0.03357722284272313 | not recorded |
| teardown | passed | 0.0001374708954244852 | not recorded |

</details>

<a id="case-19"></a>

<details><summary>C19 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;hold&#95;negative&#95;payload&#95;change</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00010691606439650059 | not recorded |
| call | passed | 0.001637524925172329 | not recorded |
| teardown | passed | 0.0001082948874682188 | not recorded |

</details>

<a id="case-20"></a>

<details><summary>C20 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;hold&#95;negative&#95;valid&#95;drop</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00010575796477496624 | not recorded |
| call | passed | 0.0016116939950734377 | not recorded |
| teardown | passed | 0.00010614818893373013 | not recorded |

</details>

<a id="case-21"></a>

<details><summary>C21 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;hold&#95;positive</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0002561768051236868 | not recorded |
| call | passed | 0.0029939799569547176 | not recorded |
| teardown | passed | 0.00012829783372581005 | not recorded |

</details>

<a id="case-22"></a>

<details><summary>C22 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;reset&#95;controls&#95;and&#95;scoreboard&#95;negative</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00010329904034733772 | not recorded |
| call | passed | 0.002754076151177287 | not recorded |
| teardown | passed | 0.00010075396858155727 | not recorded |

</details>

<a id="case-23"></a>

<details><summary>C23 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;snapshot&#95;shape&#95;negative&#95;controls</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0001115831546485424 | not recorded |
| call | passed | 0.0027304640971124172 | not recorded |
| teardown | passed | 0.00011197407729923725 | not recorded |

</details>

<a id="case-24"></a>

<details><summary>C24 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;driver&#95;unique&#95;claim&#95;and&#95;withdraw</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 511117; effective native seed: not proved by receipt.
- Native DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2688748fa7230e0299e351182d8a628c5fd4f6c3fb7a56abbcd695d57886a31b

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.1652598159853369 | not recorded |
| call | passed | 0.00401164498180151 | not recorded |
| teardown | passed | 0.34471396799199283 | not recorded |

</details>

<a id="case-25"></a>

<details><summary>C25 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;cleanup&#95;on&#95;exception</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 511117; effective native seed: not proved by receipt.
- Native DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2688748fa7230e0299e351182d8a628c5fd4f6c3fb7a56abbcd695d57886a31b

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.15342148602940142 | not recorded |
| call | passed | 0.026674553053453565 | not recorded |
| teardown | passed | 0.3460744209587574 | not recorded |

</details>

<a id="case-26"></a>

<details><summary>C26 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;reset&#95;and&#95;forward&#95;positive</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 511117; effective native seed: not proved by receipt.
- Native DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2688748fa7230e0299e351182d8a628c5fd4f6c3fb7a56abbcd695d57886a31b

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.16686896909959614 | not recorded |
| call | passed | 0.03477435186505318 | not recorded |
| teardown | passed | 0.34765223413705826 | not recorded |

</details>

<a id="case-27"></a>

<details><summary>C27 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;byte&#95;alignment&#95;under&#95;backpressure</summary>

- selftest: false; roles: random; scenario tags: PSQ-BYTE-SIZE-OFFSET, PSQ-DEQ-ESB, PSQ-DEQ-ORDINARY, PSQ-IFACE-DECOUPLED
- declared_native_seed: 511117; effective native seed: not proved by receipt.
- Native DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2688748fa7230e0299e351182d8a628c5fd4f6c3fb7a56abbcd695d57886a31b
- Waveform: [results/20261226T035330Z-c65dd2e1/waveforms/main/dut-8.fst](../results/20261226T035330Z-c65dd2e1/waveforms/main/dut-8.fst); DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.17162592918612063 | not recorded |
| call | passed | 0.24989419290795922 | not recorded |
| teardown | passed | 0.36327879782766104 | not recorded |

</details>

<a id="case-28"></a>

<details><summary>C28 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;forward&#95;lane&#95;kill&#95;timing</summary>

- selftest: false; roles: random; scenario tags: PSQ-FORWARD-PIPE
- declared_native_seed: 511117; effective native seed: not proved by receipt.
- Native DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2688748fa7230e0299e351182d8a628c5fd4f6c3fb7a56abbcd695d57886a31b
- Waveform: [results/20261226T035330Z-c65dd2e1/waveforms/main/dut-9.fst](../results/20261226T035330Z-c65dd2e1/waveforms/main/dut-9.fst); DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.168511823983863 | not recorded |
| call | passed | 0.37121679494157434 | not recorded |
| teardown | passed | 0.3772623320110142 | not recorded |

</details>

<a id="case-29"></a>

<details><summary>C29 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;mixed&#95;controlled&#95;traffic</summary>

- selftest: false; roles: random; scenario tags: PSQ-CONCURRENT-CONTROLLED, PSQ-IFACE-DECOUPLED
- declared_native_seed: 511117; effective native seed: not proved by receipt.
- Native DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2688748fa7230e0299e351182d8a628c5fd4f6c3fb7a56abbcd695d57886a31b
- Waveform: [results/20261226T035330Z-c65dd2e1/waveforms/main/dut-11.fst](../results/20261226T035330Z-c65dd2e1/waveforms/main/dut-11.fst); DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.18897995306178927 | not recorded |
| call | passed | 0.6209899459499866 | not recorded |
| teardown | passed | 0.35448124585673213 | not recorded |

</details>

<a id="case-30"></a>

<details><summary>C30 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;mixed&#95;seeded&#95;traffic</summary>

- selftest: false; roles: random; scenario tags: PSQ-CONCURRENT-SEEDED, PSQ-DEQ-ESB, PSQ-DEQ-ORDINARY, PSQ-SPECIAL-CBO, PSQ-SPECIAL-NC-IO, PSQ-STAGE-MEMTYPE
- declared_native_seed: 511117; effective native seed: not proved by receipt.
- Native DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2688748fa7230e0299e351182d8a628c5fd4f6c3fb7a56abbcd695d57886a31b
- Waveform: [results/20261226T035330Z-c65dd2e1/waveforms/main/dut-10.fst](../results/20261226T035330Z-c65dd2e1/waveforms/main/dut-10.fst); DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.18934614211320877 | not recorded |
| call | passed | 0.5938014260027558 | not recorded |
| teardown | passed | 4.322930805850774 | not recorded |

</details>

<a id="case-31"></a>

<details><summary>C31 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;write&#95;ready&#95;vectors&#95;and&#95;drain</summary>

- selftest: false; roles: random; scenario tags: PSQ-READY-VEC, PSQ-STAGE-S2-PAIR, PSQ-WRITE-STA-LANE, PSQ-WRITE-STD-LANE
- declared_native_seed: 511117; effective native seed: not proved by receipt.
- Native DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2688748fa7230e0299e351182d8a628c5fd4f6c3fb7a56abbcd695d57886a31b
- Waveform: [results/20261226T035330Z-c65dd2e1/waveforms/main/dut-7.fst](../results/20261226T035330Z-c65dd2e1/waveforms/main/dut-7.fst); DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.16994009795598686 | not recorded |
| call | passed | 0.2624883959069848 | not recorded |
| teardown | passed | 0.3629317379090935 | not recorded |

</details>

<a id="case-32"></a>

<details><summary>C32 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;psq&#95;byte&#95;size&#95;offset&#95;traversal</summary>

- selftest: false; roles: —; scenario tags: PSQ-BYTE-SIZE-OFFSET
- declared_native_seed: 511117; effective native seed: not proved by receipt.
- Native DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2688748fa7230e0299e351182d8a628c5fd4f6c3fb7a56abbcd695d57886a31b
- Waveform: [results/20261226T035330Z-c65dd2e1/waveforms/main/dut-40.fst](../results/20261226T035330Z-c65dd2e1/waveforms/main/dut-40.fst); DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.16881097597070038 | not recorded |
| call | passed | 1.204168510157615 | not recorded |
| teardown | passed | 0.3505887871142477 | not recorded |

</details>

<a id="case-33"></a>

<details><summary>C33 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;psq&#95;byte&#95;wb&#95;nc</summary>

- selftest: false; roles: —; scenario tags: PSQ-BYTE-WB-NC
- declared_native_seed: 511117; effective native seed: not proved by receipt.
- Native DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2688748fa7230e0299e351182d8a628c5fd4f6c3fb7a56abbcd695d57886a31b
- Waveform: [results/20261226T035330Z-c65dd2e1/waveforms/main/dut-20.fst](../results/20261226T035330Z-c65dd2e1/waveforms/main/dut-20.fst); DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.16680376091971993 | not recorded |
| call | passed | 0.35975749301724136 | not recorded |
| teardown | passed | 0.3564792259130627 | not recorded |

</details>

<a id="case-34"></a>

<details><summary>C34 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;psq&#95;capacity&#95;bounds</summary>

- selftest: false; roles: —; scenario tags: PSQ-CAPACITY-BOUNDS
- declared_native_seed: 511117; effective native seed: not proved by receipt.
- Native DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2688748fa7230e0299e351182d8a628c5fd4f6c3fb7a56abbcd695d57886a31b
- Waveform: [results/20261226T035330Z-c65dd2e1/waveforms/main/dut-30.fst](../results/20261226T035330Z-c65dd2e1/waveforms/main/dut-30.fst); DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.16790595999918878 | not recorded |
| call | passed | 3.9538316989783198 | not recorded |
| teardown | passed | 0.42543669301085174 | not recorded |

</details>

<a id="case-35"></a>

<details><summary>C35 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;psq&#95;capacity&#95;forcewrite</summary>

- selftest: false; roles: —; scenario tags: PSQ-CAPACITY-FORCEWRITE
- declared_native_seed: 511117; effective native seed: not proved by receipt.
- Native DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2688748fa7230e0299e351182d8a628c5fd4f6c3fb7a56abbcd695d57886a31b
- Waveform: [results/20261226T035330Z-c65dd2e1/waveforms/main/dut-31.fst](../results/20261226T035330Z-c65dd2e1/waveforms/main/dut-31.fst); DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.1696277679875493 | not recorded |
| call | passed | 1.5861774848308414 | not recorded |
| teardown | passed | 0.3562596351839602 | not recorded |

</details>

<a id="case-36"></a>

<details><summary>C36 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;psq&#95;child&#95;fail&#95;repro</summary>

- selftest: false; roles: —; scenario tags: PSQ-CHILD-FAIL-REPRO
- declared_native_seed: 511117; effective native seed: not proved by receipt.
- Native DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2688748fa7230e0299e351182d8a628c5fd4f6c3fb7a56abbcd695d57886a31b
- Waveform: [results/20261226T035330Z-c65dd2e1/waveforms/main/dut-35.fst](../results/20261226T035330Z-c65dd2e1/waveforms/main/dut-35.fst); DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.16824404010549188 | not recorded |
| call | passed | 0.1366077959537506 | not recorded |
| teardown | passed | 0.3305638488382101 | not recorded |

</details>

<a id="case-37"></a>

<details><summary>C37 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;psq&#95;child&#95;real&#95;inst</summary>

- selftest: false; roles: —; scenario tags: PSQ-CHILD-REAL-INST
- declared_native_seed: 511117; effective native seed: not proved by receipt.
- Native DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2688748fa7230e0299e351182d8a628c5fd4f6c3fb7a56abbcd695d57886a31b
- Waveform: [results/20261226T035330Z-c65dd2e1/waveforms/main/dut-34.fst](../results/20261226T035330Z-c65dd2e1/waveforms/main/dut-34.fst); DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.16877734381705523 | not recorded |
| call | passed | 0.12119275890290737 | not recorded |
| teardown | passed | 0.33886060304939747 | not recorded |

</details>

<a id="case-38"></a>

<details><summary>C38 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;psq&#95;concurrent&#95;controlled</summary>

- selftest: false; roles: —; scenario tags: PSQ-CONCURRENT-CONTROLLED
- declared_native_seed: 511117; effective native seed: not proved by receipt.
- Native DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2688748fa7230e0299e351182d8a628c5fd4f6c3fb7a56abbcd695d57886a31b
- Waveform: [results/20261226T035330Z-c65dd2e1/waveforms/main/dut-33.fst](../results/20261226T035330Z-c65dd2e1/waveforms/main/dut-33.fst); DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.21000552689656615 | not recorded |
| call | passed | 0.6203962189611048 | not recorded |
| teardown | passed | 0.35179275879636407 | not recorded |

</details>

<a id="case-39"></a>

<details><summary>C39 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;psq&#95;concurrent&#95;seeded</summary>

- selftest: false; roles: —; scenario tags: PSQ-CONCURRENT-SEEDED
- declared_native_seed: 511117; effective native seed: not proved by receipt.
- Native DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2688748fa7230e0299e351182d8a628c5fd4f6c3fb7a56abbcd695d57886a31b
- Waveform: [results/20261226T035330Z-c65dd2e1/waveforms/main/dut-32.fst](../results/20261226T035330Z-c65dd2e1/waveforms/main/dut-32.fst); DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.17025257693603635 | not recorded |
| call | passed | 0.629013299010694 | not recorded |
| teardown | passed | 0.40083624818362296 | not recorded |

</details>

<a id="case-40"></a>

<details><summary>C40 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;psq&#95;coverage&#95;slot&#95;array&#95;both&#95;lanes&#95;cbo&#95;zero&#95;sweep</summary>

- selftest: false; roles: —; scenario tags: PSQ-CAPACITY-BOUNDS, PSQ-SPECIAL-CBO, PSQ-WRITE-STA-LANE
- declared_native_seed: 511117; effective native seed: not proved by receipt.
- Native DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2688748fa7230e0299e351182d8a628c5fd4f6c3fb7a56abbcd695d57886a31b
- Waveform: [results/20261226T035330Z-c65dd2e1/waveforms/main/dut-49.fst](../results/20261226T035330Z-c65dd2e1/waveforms/main/dut-49.fst); DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.1677960178349167 | not recorded |
| call | passed | 7.976054779952392 | not recorded |
| teardown | passed | 0.3402309059165418 | not recorded |

</details>

<a id="case-41"></a>

<details><summary>C41 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;psq&#95;deq&#95;mixed&#95;order</summary>

- selftest: false; roles: —; scenario tags: PSQ-DEQ-MIXED-ORDER
- declared_native_seed: 511117; effective native seed: not proved by receipt.
- Native DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2688748fa7230e0299e351182d8a628c5fd4f6c3fb7a56abbcd695d57886a31b
- Waveform: [results/20261226T035330Z-c65dd2e1/waveforms/main/dut-23.fst](../results/20261226T035330Z-c65dd2e1/waveforms/main/dut-23.fst); DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.167181558907032 | not recorded |
| call | passed | 0.26484925602562726 | not recorded |
| teardown | passed | 0.3573661099653691 | not recorded |

</details>

<a id="case-42"></a>

<details><summary>C42 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;psq&#95;deq&#95;port0&#95;ready&#95;only</summary>

- selftest: false; roles: —; scenario tags: PSQ-DEQ-ESB
- declared_native_seed: 511117; effective native seed: not proved by receipt.
- Native DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2688748fa7230e0299e351182d8a628c5fd4f6c3fb7a56abbcd695d57886a31b
- Waveform: [results/20261226T035330Z-c65dd2e1/waveforms/main/dut-44.fst](../results/20261226T035330Z-c65dd2e1/waveforms/main/dut-44.fst); DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.16888294112868607 | not recorded |
| call | passed | 0.07422741805203259 | not recorded |
| teardown | passed | 0.34106480400078 | not recorded |

</details>

<a id="case-43"></a>

<details><summary>C43 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;psq&#95;forward&#95;alias</summary>

- selftest: false; roles: —; scenario tags: PSQ-FORWARD-ALIAS
- declared_native_seed: 511117; effective native seed: not proved by receipt.
- Native DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2688748fa7230e0299e351182d8a628c5fd4f6c3fb7a56abbcd695d57886a31b
- Waveform: [results/20261226T035330Z-c65dd2e1/waveforms/main/dut-21.fst](../results/20261226T035330Z-c65dd2e1/waveforms/main/dut-21.fst); DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.16806506901048124 | not recorded |
| call | passed | 0.10566181596368551 | not recorded |
| teardown | passed | 0.3374362559989095 | not recorded |

</details>

<a id="case-44"></a>

<details><summary>C44 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;psq&#95;forward&#95;boundaries&#95;and&#95;cbo&#95;zero</summary>

- selftest: false; roles: —; scenario tags: PSQ-FORWARD-PIPE, PSQ-FORWARD-SAFETY
- declared_native_seed: 511117; effective native seed: not proved by receipt.
- Native DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2688748fa7230e0299e351182d8a628c5fd4f6c3fb7a56abbcd695d57886a31b
- Waveform: [results/20261226T035330Z-c65dd2e1/waveforms/main/dut-41.fst](../results/20261226T035330Z-c65dd2e1/waveforms/main/dut-41.fst); DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.16754648508504033 | not recorded |
| call | passed | 0.2605436649173498 | not recorded |
| teardown | passed | 0.3428327990695834 | not recorded |

</details>

<a id="case-45"></a>

<details><summary>C45 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;psq&#95;forward&#95;safety</summary>

- selftest: false; roles: —; scenario tags: PSQ-FORWARD-SAFETY
- declared_native_seed: 511117; effective native seed: not proved by receipt.
- Native DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2688748fa7230e0299e351182d8a628c5fd4f6c3fb7a56abbcd695d57886a31b
- Waveform: [results/20261226T035330Z-c65dd2e1/waveforms/main/dut-22.fst](../results/20261226T035330Z-c65dd2e1/waveforms/main/dut-22.fst); DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.1668262709863484 | not recorded |
| call | passed | 0.40661878883838654 | not recorded |
| teardown | passed | 0.3382045039907098 | not recorded |

</details>

<a id="case-46"></a>

<details><summary>C46 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;psq&#95;iface&#95;validonly</summary>

- selftest: false; roles: —; scenario tags: PSQ-IFACE-VALIDONLY
- declared_native_seed: 511117; effective native seed: not proved by receipt.
- Native DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2688748fa7230e0299e351182d8a628c5fd4f6c3fb7a56abbcd695d57886a31b
- Waveform: [results/20261226T035330Z-c65dd2e1/waveforms/main/dut-12.fst](../results/20261226T035330Z-c65dd2e1/waveforms/main/dut-12.fst); DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.1655800831504166 | not recorded |
| call | passed | 0.12204278400167823 | not recorded |
| teardown | passed | 0.3515362760517746 | not recorded |

</details>

<a id="case-47"></a>

<details><summary>C47 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;psq&#95;obs&#95;audit</summary>

- selftest: false; roles: —; scenario tags: PSQ-OBS-AUDIT
- declared_native_seed: 511117; effective native seed: not proved by receipt.
- Native DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2688748fa7230e0299e351182d8a628c5fd4f6c3fb7a56abbcd695d57886a31b
- Waveform: [results/20261226T035330Z-c65dd2e1/waveforms/main/dut-36.fst](../results/20261226T035330Z-c65dd2e1/waveforms/main/dut-36.fst); DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.16716125304810703 | not recorded |
| call | passed | 0.003569906111806631 | not recorded |
| teardown | passed | 0.33642232581041753 | not recorded |

</details>

<a id="case-48"></a>

<details><summary>C48 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;psq&#95;permit&#95;retired&#95;boundary&#95;and&#95;prefix&#95;two</summary>

- selftest: false; roles: —; scenario tags: PSQ-PERMIT-GATE
- declared_native_seed: 511117; effective native seed: not proved by receipt.
- Native DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2688748fa7230e0299e351182d8a628c5fd4f6c3fb7a56abbcd695d57886a31b
- Waveform: [results/20261226T035330Z-c65dd2e1/waveforms/main/dut-39.fst](../results/20261226T035330Z-c65dd2e1/waveforms/main/dut-39.fst); DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.17123089917004108 | not recorded |
| call | passed | 0.1298498238902539 | not recorded |
| teardown | passed | 0.3479873121250421 | not recorded |

</details>

<a id="case-49"></a>

<details><summary>C49 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;psq&#95;ready&#95;empty&#95;full</summary>

- selftest: false; roles: —; scenario tags: PSQ-READY-EMPTY-FULL
- declared_native_seed: 511117; effective native seed: not proved by receipt.
- Native DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2688748fa7230e0299e351182d8a628c5fd4f6c3fb7a56abbcd695d57886a31b
- Waveform: [results/20261226T035330Z-c65dd2e1/waveforms/main/dut-18.fst](../results/20261226T035330Z-c65dd2e1/waveforms/main/dut-18.fst); DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.16847812291234732 | not recorded |
| call | passed | 1.8619280110578984 | not recorded |
| teardown | passed | 0.348086291924119 | not recorded |

</details>

<a id="case-50"></a>

<details><summary>C50 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;psq&#95;ready&#95;hole&#95;prefix&#95;strides&#95;three&#95;and&#95;four</summary>

- selftest: false; roles: —; scenario tags: PSQ-READY-VEC
- declared_native_seed: 511117; effective native seed: not proved by receipt.
- Native DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2688748fa7230e0299e351182d8a628c5fd4f6c3fb7a56abbcd695d57886a31b
- Waveform: [results/20261226T035330Z-c65dd2e1/waveforms/main/dut-38.fst](../results/20261226T035330Z-c65dd2e1/waveforms/main/dut-38.fst); DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.17076778085902333 | not recorded |
| call | passed | 0.24584539118222892 | not recorded |
| teardown | passed | 0.35563420387916267 | not recorded |

</details>

<a id="case-51"></a>

<details><summary>C51 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;psq&#95;ready&#95;redirect</summary>

- selftest: false; roles: —; scenario tags: PSQ-READY-REDIRECT
- declared_native_seed: 511117; effective native seed: not proved by receipt.
- Native DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2688748fa7230e0299e351182d8a628c5fd4f6c3fb7a56abbcd695d57886a31b
- Waveform: [results/20261226T035330Z-c65dd2e1/waveforms/main/dut-17.fst](../results/20261226T035330Z-c65dd2e1/waveforms/main/dut-17.fst); DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.16821929719299078 | not recorded |
| call | passed | 0.2275972228962928 | not recorded |
| teardown | passed | 0.33965577790513635 | not recorded |

</details>

<a id="case-52"></a>

<details><summary>C52 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;psq&#95;ready&#95;wrap</summary>

- selftest: false; roles: —; scenario tags: PSQ-READY-WRAP
- declared_native_seed: 511117; effective native seed: not proved by receipt.
- Native DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2688748fa7230e0299e351182d8a628c5fd4f6c3fb7a56abbcd695d57886a31b
- Waveform: [results/20261226T035330Z-c65dd2e1/waveforms/main/dut-19.fst](../results/20261226T035330Z-c65dd2e1/waveforms/main/dut-19.fst); DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.16695677815005183 | not recorded |
| call | passed | 11.104330534813926 | not recorded |
| teardown | passed | 0.3656374190468341 | not recorded |

</details>

<a id="case-53"></a>

<details><summary>C53 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;psq&#95;recover&#95;redirect</summary>

- selftest: false; roles: —; scenario tags: PSQ-RECOVER-REDIRECT
- declared_native_seed: 511117; effective native seed: not proved by receipt.
- Native DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2688748fa7230e0299e351182d8a628c5fd4f6c3fb7a56abbcd695d57886a31b
- Waveform: [results/20261226T035330Z-c65dd2e1/waveforms/main/dut-28.fst](../results/20261226T035330Z-c65dd2e1/waveforms/main/dut-28.fst); DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.19786331802606583 | not recorded |
| call | passed | 0.38801945303566754 | not recorded |
| teardown | passed | 0.3576420999597758 | not recorded |

</details>

<a id="case-54"></a>

<details><summary>C54 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;psq&#95;recover&#95;redirect&#95;committed&#95;outside&#95;keep&#95;range</summary>

- selftest: false; roles: —; scenario tags: PSQ-RECOVER-REDIRECT
- declared_native_seed: 511117; effective native seed: not proved by receipt.
- Native DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2688748fa7230e0299e351182d8a628c5fd4f6c3fb7a56abbcd695d57886a31b
- Waveform: [results/20261226T035330Z-c65dd2e1/waveforms/main/dut-46.fst](../results/20261226T035330Z-c65dd2e1/waveforms/main/dut-46.fst); DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.1680248600896448 | not recorded |
| call | passed | 0.2033604548778385 | not recorded |
| teardown | passed | 0.3407139820046723 | not recorded |

</details>

<a id="case-55"></a>

<details><summary>C55 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;psq&#95;recover&#95;redirect&#95;wrap&#95;and&#95;concurrent&#95;write</summary>

- selftest: false; roles: —; scenario tags: PSQ-RECOVER-REDIRECT
- declared_native_seed: 511117; effective native seed: not proved by receipt.
- Native DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2688748fa7230e0299e351182d8a628c5fd4f6c3fb7a56abbcd695d57886a31b
- Waveform: [results/20261226T035330Z-c65dd2e1/waveforms/main/dut-45.fst](../results/20261226T035330Z-c65dd2e1/waveforms/main/dut-45.fst); DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.19511648104526103 | not recorded |
| call | passed | 3.4956105039454997 | not recorded |
| teardown | passed | 0.3413237128406763 | not recorded |

</details>

<a id="case-56"></a>

<details><summary>C56 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;psq&#95;recover&#95;reuse</summary>

- selftest: false; roles: —; scenario tags: PSQ-RECOVER-REUSE
- declared_native_seed: 511117; effective native seed: not proved by receipt.
- Native DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2688748fa7230e0299e351182d8a628c5fd4f6c3fb7a56abbcd695d57886a31b
- Waveform: [results/20261226T035330Z-c65dd2e1/waveforms/main/dut-29.fst](../results/20261226T035330Z-c65dd2e1/waveforms/main/dut-29.fst); DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.16962145105935633 | not recorded |
| call | passed | 0.17741119279526174 | not recorded |
| teardown | passed | 0.34455180587247014 | not recorded |

</details>

<a id="case-57"></a>

<details><summary>C57 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;psq&#95;reset&#95;inflight</summary>

- selftest: false; roles: —; scenario tags: PSQ-RESET-INFLIGHT
- declared_native_seed: 511117; effective native seed: not proved by receipt.
- Native DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2688748fa7230e0299e351182d8a628c5fd4f6c3fb7a56abbcd695d57886a31b
- Waveform: [results/20261226T035330Z-c65dd2e1/waveforms/main/dut-13.fst](../results/20261226T035330Z-c65dd2e1/waveforms/main/dut-13.fst); DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.16717558004893363 | not recorded |
| call | passed | 0.15854408009909093 | not recorded |
| teardown | passed | 0.32999607687816024 | not recorded |

</details>

<a id="case-58"></a>

<details><summary>C58 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;psq&#95;special&#95;cbo</summary>

- selftest: false; roles: —; scenario tags: PSQ-SPECIAL-CBO
- declared_native_seed: 511117; effective native seed: not proved by receipt.
- Native DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2688748fa7230e0299e351182d8a628c5fd4f6c3fb7a56abbcd695d57886a31b
- Waveform: [results/20261226T035330Z-c65dd2e1/waveforms/main/dut-25.fst](../results/20261226T035330Z-c65dd2e1/waveforms/main/dut-25.fst); DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.16660335892811418 | not recorded |
| call | passed | 0.30939995287917554 | not recorded |
| teardown | passed | 0.3338697380386293 | not recorded |

</details>

<a id="case-59"></a>

<details><summary>C59 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;psq&#95;special&#95;exception</summary>

- selftest: false; roles: —; scenario tags: PSQ-SPECIAL-EXCEPTION
- declared_native_seed: 511117; effective native seed: not proved by receipt.
- Native DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2688748fa7230e0299e351182d8a628c5fd4f6c3fb7a56abbcd695d57886a31b
- Waveform: [results/20261226T035330Z-c65dd2e1/waveforms/main/dut-26.fst](../results/20261226T035330Z-c65dd2e1/waveforms/main/dut-26.fst); DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.16704444284550846 | not recorded |
| call | passed | 0.33205831702798605 | not recorded |
| teardown | passed | 4.2950834929943085 | not recorded |

</details>

<a id="case-60"></a>

<details><summary>C60 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;psq&#95;special&#95;nc&#95;io</summary>

- selftest: false; roles: —; scenario tags: PSQ-SPECIAL-NC-IO
- declared_native_seed: 511117; effective native seed: not proved by receipt.
- Native DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2688748fa7230e0299e351182d8a628c5fd4f6c3fb7a56abbcd695d57886a31b
- Waveform: [results/20261226T035330Z-c65dd2e1/waveforms/main/dut-24.fst](../results/20261226T035330Z-c65dd2e1/waveforms/main/dut-24.fst); DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.16664161905646324 | not recorded |
| call | passed | 0.3846584749408066 | not recorded |
| teardown | passed | 0.3403104371391237 | not recorded |

</details>

<a id="case-61"></a>

<details><summary>C61 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;psq&#95;special&#95;wb</summary>

- selftest: false; roles: —; scenario tags: PSQ-SPECIAL-WB
- declared_native_seed: 511117; effective native seed: not proved by receipt.
- Native DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2688748fa7230e0299e351182d8a628c5fd4f6c3fb7a56abbcd695d57886a31b
- Waveform: [results/20261226T035330Z-c65dd2e1/waveforms/main/dut-27.fst](../results/20261226T035330Z-c65dd2e1/waveforms/main/dut-27.fst); DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.1697679990902543 | not recorded |
| call | passed | 0.6291439030319452 | not recorded |
| teardown | passed | 0.337886577937752 | not recorded |

</details>

<a id="case-62"></a>

<details><summary>C62 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;psq&#95;stage&#95;cross16</summary>

- selftest: false; roles: —; scenario tags: PSQ-STAGE-CROSS16
- declared_native_seed: 511117; effective native seed: not proved by receipt.
- Native DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2688748fa7230e0299e351182d8a628c5fd4f6c3fb7a56abbcd695d57886a31b
- Waveform: [results/20261226T035330Z-c65dd2e1/waveforms/main/dut-16.fst](../results/20261226T035330Z-c65dd2e1/waveforms/main/dut-16.fst); DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.1668820909690112 | not recorded |
| call | passed | 0.3164350411389023 | not recorded |
| teardown | passed | 0.34111635899171233 | not recorded |

</details>

<a id="case-63"></a>

<details><summary>C63 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;psq&#95;stage&#95;memtype</summary>

- selftest: false; roles: —; scenario tags: PSQ-STAGE-MEMTYPE
- declared_native_seed: 511117; effective native seed: not proved by receipt.
- Native DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2688748fa7230e0299e351182d8a628c5fd4f6c3fb7a56abbcd695d57886a31b
- Waveform: [results/20261226T035330Z-c65dd2e1/waveforms/main/dut-15.fst](../results/20261226T035330Z-c65dd2e1/waveforms/main/dut-15.fst); DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.16699615004472435 | not recorded |
| call | passed | 0.38855992699973285 | not recorded |
| teardown | passed | 0.3433691980317235 | not recorded |

</details>

<a id="case-64"></a>

<details><summary>C64 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;psq&#95;stage&#95;unpaired&#95;lane1&#95;and&#95;device&#95;nc&#95;candidate</summary>

- selftest: false; roles: —; scenario tags: PSQ-STAGE-MEMTYPE, PSQ-STAGE-S2-PAIR
- declared_native_seed: 511117; effective native seed: not proved by receipt.
- Native DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2688748fa7230e0299e351182d8a628c5fd4f6c3fb7a56abbcd695d57886a31b
- Waveform: [results/20261226T035330Z-c65dd2e1/waveforms/main/dut-42.fst](../results/20261226T035330Z-c65dd2e1/waveforms/main/dut-42.fst); DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.17024163692258298 | not recorded |
| call | passed | 0.09977957094088197 | not recorded |
| teardown | passed | 4.317224421072751 | not recorded |

</details>

<a id="case-65"></a>

<details><summary>C65 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;psq&#95;stage&#95;uq&#95;lane1&#95;and&#95;full&#95;rejection</summary>

- selftest: false; roles: —; scenario tags: PSQ-STAGE-UQ-READY
- declared_native_seed: 511117; effective native seed: not proved by receipt.
- Native DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2688748fa7230e0299e351182d8a628c5fd4f6c3fb7a56abbcd695d57886a31b
- Waveform: [results/20261226T035330Z-c65dd2e1/waveforms/main/dut-43.fst](../results/20261226T035330Z-c65dd2e1/waveforms/main/dut-43.fst); DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.16798151284456253 | not recorded |
| call | passed | 0.20667240396142006 | not recorded |
| teardown | passed | 0.3690371001139283 | not recorded |

</details>

<a id="case-66"></a>

<details><summary>C66 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;psq&#95;write&#95;lane1&#95;and&#95;same&#95;cycle&#95;classes</summary>

- selftest: false; roles: —; scenario tags: PSQ-WRITE-STA-LANE, PSQ-WRITE-STD-LANE
- declared_native_seed: 511117; effective native seed: not proved by receipt.
- Native DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2688748fa7230e0299e351182d8a628c5fd4f6c3fb7a56abbcd695d57886a31b
- Waveform: [results/20261226T035330Z-c65dd2e1/waveforms/main/dut-37.fst](../results/20261226T035330Z-c65dd2e1/waveforms/main/dut-37.fst); DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.1674358961172402 | not recorded |
| call | passed | 0.12572671100497246 | not recorded |
| teardown | passed | 0.35169067000970244 | not recorded |

</details>

<a id="case-67"></a>

<details><summary>C67 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;psq&#95;write&#95;sta&#95;cancel</summary>

- selftest: false; roles: —; scenario tags: PSQ-WRITE-STA-CANCEL
- declared_native_seed: 511117; effective native seed: not proved by receipt.
- Native DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2688748fa7230e0299e351182d8a628c5fd4f6c3fb7a56abbcd695d57886a31b
- Waveform: [results/20261226T035330Z-c65dd2e1/waveforms/main/dut-14.fst](../results/20261226T035330Z-c65dd2e1/waveforms/main/dut-14.fst); DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.1689148519653827 | not recorded |
| call | passed | 0.43720958405174315 | not recorded |
| teardown | passed | 0.41194270201958716 | not recorded |

</details>

<a id="case-68"></a>

<details><summary>C68 · FAIL · tests/test&#95;scenario&#95;templates.py::test&#95;static&#95;s&#95;deq&#95;wberr&#95;cbo&#95;writeback&#95;hold&#95;error&#95;bits</summary>

- selftest: false; roles: —; scenario tags: PSQ-CHILD-FAIL-REPRO, PSQ-SPECIAL-WB
- declared_native_seed: 511117; effective native seed: not proved by receipt.
- Native DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2688748fa7230e0299e351182d8a628c5fd4f6c3fb7a56abbcd695d57886a31b
- Waveform: [results/20261226T035330Z-c65dd2e1/waveforms/main/dut-47.fst](../results/20261226T035330Z-c65dd2e1/waveforms/main/dut-47.fst); DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py
- Associated issues: [docs/bugs/open/BUG-001-CASE-003-CBO写回背压第二拍错误位丢失当前全量复现/report.md](bugs/open/BUG-001-CASE-003-CBO%E5%86%99%E5%9B%9E%E8%83%8C%E5%8E%8B%E7%AC%AC%E4%BA%8C%E6%8B%8D%E9%94%99%E8%AF%AF%E4%BD%8D%E4%B8%A2%E5%A4%B1%E5%BD%93%E5%89%8D%E5%85%A8%E9%87%8F%E5%A4%8D%E7%8E%B0/report.md)

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.16570419305935502 | not recorded |
| call | failed | 0.10207601892761886 | not recorded |
| teardown | passed | 0.3463090651202947 | not recorded |

**call failure:**    differences:<br>E               exceptionVec&#95;19: expected 1, actual 0<br>E               exceptionVec&#95;7: expected 1, actual 0<br>E             status: checked=2, passed=1, failed=1, pending=0, processing=0<br><br>/home/piyan/.venvs/ucagent/lib/python3.12/site-packages/toffee/scoreboard.py:353: ScoreboardMismatc … (see cases.json) … &&#35;x27;: 0, &&#35;x27;debugInfo&#95;isMMIO&&#35;x27;: 0, &&#35;x27;debugInfo&#95;isNCIO&&#35;x27;: 0}<br>E             differences:<br>E               exceptionVec&#95;19: expected 1, actual 0<br>E               exceptionVec&#95;7: expected 1, actual 0<br>E             status: checked=2, passed=1, failed=1, pending=0, processing=0<br><br>checker.py:446: CheckerContractError

</details>

<a id="case-69"></a>

<details><summary>C69 · FAIL · tests/test&#95;scenario&#95;templates.py::test&#95;static&#95;s&#95;esb&#95;port1&#95;ready&#95;without&#95;port0</summary>

- selftest: false; roles: —; scenario tags: PSQ-CHILD-FAIL-REPRO, PSQ-DEQ-ESB
- declared_native_seed: 511117; effective native seed: not proved by receipt.
- Native DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2688748fa7230e0299e351182d8a628c5fd4f6c3fb7a56abbcd695d57886a31b
- Waveform: [results/20261226T035330Z-c65dd2e1/waveforms/main/dut-48.fst](../results/20261226T035330Z-c65dd2e1/waveforms/main/dut-48.fst); DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py
- Associated issues: [docs/bugs/open/BUG-002-CASE-003-ESB端口1在端口0未就绪时提前出队当前全量复现/report.md](bugs/open/BUG-002-CASE-003-ESB%E7%AB%AF%E5%8F%A31%E5%9C%A8%E7%AB%AF%E5%8F%A30%E6%9C%AA%E5%B0%B1%E7%BB%AA%E6%97%B6%E6%8F%90%E5%89%8D%E5%87%BA%E9%98%9F%E5%BD%93%E5%89%8D%E5%85%A8%E9%87%8F%E5%A4%8D%E7%8E%B0/report.md)

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.16895278193987906 | not recorded |
| call | failed | 0.10750347911380231 | not recorded |
| teardown | passed | 0.3392964960075915 | not recorded |

**call failure:** env = &lt;env.PhysicalStoreQueueEnv object at 0x7d13c4f4d220&gt;<br><br>    @pytest.mark.scenario(&quot;PSQ-DEQ-ESB&quot;)<br>    @pytest.mark.scenario(&quot;PSQ-CHILD-FAIL-REPRO&quot;)<br>    async def test&#95;static&#95;s&#95;esb&#95;port1&#95;ready&#95;without&#95;port0(env):<br>        &quot;&quot;&quot;S-ESB-PORT1-1 targeted probe: port1 must not fire without port0 fire.<br>     … (see cases.json) … sbuffer&#95;req&#95;0&#95;valid&&#35;x27;: 1, &&#35;x27;sbuffer&#95;req&#95;0&#95;ready&&#35;x27;: 0, &&#35;x27;sbuffer&#95;req&#95;1&#95;valid&&#35;x27;: 1, &&#35;x27;sbuffer&#95;req&#95;1&#95;ready&&#35;x27;: 1, &&#35;x27;sbuffer&#95;req&#95;1&#95;data&&#35;x27;: 226855257439031502727993705501399453969, &&#35;x27;sbuffer&#95;req&#95;1&#95;addr&&#35;x27;: 532480}<br>E       assert not (1 == 1 and 1 == 1 and 0 == 0)<br><br>tests/test&#95;scenario&#95;templates.py:5333: AssertionError

</details>

<a id="case-70"></a>

<details><summary>C70 · PASS · tests/test&#95;transaction&#95;api&#95;selftest.py::test&#95;env&#95;forward&#95;minimal&#95;no&#95;match&#95;lifecycle</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 511117; effective native seed: not proved by receipt.
- Native DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2688748fa7230e0299e351182d8a628c5fd4f6c3fb7a56abbcd695d57886a31b

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.16328373015858233 | not recorded |
| call | passed | 0.03603368089534342 | not recorded |
| teardown | passed | 0.3273451691493392 | not recorded |

</details>

<a id="case-71"></a>

<details><summary>C71 · PASS · tests/test&#95;transaction&#95;api&#95;selftest.py::test&#95;env&#95;transaction&#95;sequence&#95;rejections&#95;and&#95;lifecycle</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 511117; effective native seed: not proved by receipt.
- Native DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2688748fa7230e0299e351182d8a628c5fd4f6c3fb7a56abbcd695d57886a31b

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.16244617686606944 | not recorded |
| call | passed | 0.043954099994152784 | not recorded |
| teardown | passed | 0.3964668919797987 | not recorded |

</details>

<a id="case-72"></a>

<details><summary>C72 · PASS · tests/test&#95;transaction&#95;api&#95;selftest.py::test&#95;env&#95;unalign&#95;queue&#95;req&#95;offered&#95;not&#95;accepted</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 511117; effective native seed: not proved by receipt.
- Native DUT: class: DUTPhysicalStoreQueue; source: /home/piyan/XS/workspace/output/task-000040/workspace/ut&#95;project/dut/PhysicalStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2688748fa7230e0299e351182d8a628c5fd4f6c3fb7a56abbcd695d57886a31b

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.16316208220086992 | not recorded |
| call | passed | 0.026396848959848285 | not recorded |
| teardown | passed | 0.3269682030659169 | not recorded |

</details>

<a id="case-73"></a>

<details><summary>C73 · PASS · tests/test&#95;transaction&#95;api&#95;selftest.py::test&#95;minimal&#95;transaction&#95;factories&#95;and&#95;independent&#95;criteria</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00010507600381970406 | not recorded |
| call | passed | 0.00024246098473668098 | not recorded |
| teardown | passed | 9.583611972630024e-05 | not recorded |

</details>

<a id="case-74"></a>

<details><summary>C74 · PASS · tests/test&#95;transaction&#95;api&#95;selftest.py::test&#95;transaction&#95;legal&#95;domain&#95;and&#95;width&#95;validation</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.000104882987216115 | not recorded |
| call | passed | 0.00019591511227190495 | not recorded |
| teardown | passed | 9.766686707735062e-05 | not recorded |

</details>

<a id="case-75"></a>

<details><summary>C75 · PASS · tests/test&#95;transaction&#95;api&#95;selftest.py::test&#95;transaction&#95;unknown&#95;and&#95;missing&#95;fields&#95;rejected</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00023055891506373882 | not recorded |
| call | passed | 0.00024857791140675545 | not recorded |
| teardown | passed | 0.00012517301365733147 | not recorded |

</details>

### Run provenance and original artifacts

- Recorded runtime: python: /home/piyan/.venvs/ucagent/bin/python; toffee&#95;module: /home/piyan/.venvs/ucagent/lib/python3.12/site-packages/toffee/&#95;&#95;init&#95;&#95;.py; toffee&#95;version: 2.4.1; xcomm&#95;version: 2.1.0
- Recorded selection: keyword: ; markers: ; targets: tests
- Recorded exit code: 1 (not a hardware verdict)
- Source-map identity: files: 50; sha256: 20e011e2c7b7b8eab11b5ddcffd7002c0a5718c26e92222da4c69cf84ac7a2db
- Receipt signature: 80e90a02720fb787d2afe3c697d41a1868c45de8319a14823b130e4d9379da94

The receipt and manifest retain source hashes and build identities. Equal requested or declared seeds do not establish identical native stimulus across versions.

- [results/20261226T035330Z-c65dd2e1/cases.json](../results/20261226T035330Z-c65dd2e1/cases.json)
- [results/20261226T035330Z-c65dd2e1/junit.xml](../results/20261226T035330Z-c65dd2e1/junit.xml)
- [results/20261226T035330Z-c65dd2e1/manifest.json](../results/20261226T035330Z-c65dd2e1/manifest.json)
- [results/20261226T035330Z-c65dd2e1/receipt.json](../results/20261226T035330Z-c65dd2e1/receipt.json)
- [results/20261226T035330Z-c65dd2e1/stderr.log](../results/20261226T035330Z-c65dd2e1/stderr.log)
- [results/20261226T035330Z-c65dd2e1/stdout.log](../results/20261226T035330Z-c65dd2e1/stdout.log)

<!-- toffee-ut-summary:end -->
