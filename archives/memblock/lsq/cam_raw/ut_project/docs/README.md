
# Verification report

## 交付结论与范围

本任务交付 LqPAddrModule_1 的 RTL 单元验证结果与逐例缺陷对账，当前有效完整运行为 `results/20261225T164903Z-22ec2aef`（完整选择）。生成区的 Delivery status 为 INCOMPLETE，本任务未达到硬件验收通过。

- 失败对账：当前签名全量没有 FAIL/ERROR/UNCERTAIN 节点（`manifest.json` 与 `delivery-summary.json` 的 `failing_nodes=[]`、`issues=[]` 一致），因此本阶段不创建 `docs/bugs/open/` 或 `docs/bugs/closed/` 下的 CASE 目录、reproduce.md 或 fix.md；`docs/bugs/` 仅保留 `issue_template.md`。既有轮次的运行与记录未被改写。
- 已测范围：9 个 active 场景 S-WRITE-SLOTS、S-WRITE-MULTIPORT、S-TIMING-PHASE、S-HOLD-DISABLED、S-MATCH-SET、S-MATCH-BITWALK、S-PORTS-INDEPENDENT、S-SCOPE-LINE、S-REUSE-ORDER 由功能用例与 random 用例在真实 DUT 端口上覆盖，逐例 nodeid 见生成区 Scenario-to-case traceability 与 Detailed cases；expected 来自独立 56×24 存储模型，比较两查询口完整 56 位 mask，不读取 DUT 内部状态。
- 未测与未证明边界：S-ILLEGAL-OOB（越界使能写 56..63）与 S-ILLEGAL-MULTIWRITE（同拍同地址多写）保持 deferred/open，缺设计 owner 合同与独立判据，不计入 covered/PASS；OBS-READ 与 OBS-RELEASE（生成优化删除的读与 release 端口）在本层不可观察；OBS-RESET 无 reset 端口且未写初值不作规格；OBS-PARENT（allocated/valid/robIdx 过滤、最老选择、redirect/revoke 与 paddr hash 编码）由父层承接，在本层出域。
- 依据状态：本任务为 derive 模式且无独立权威输入文档，全部需求 CAM-WRITE、CAM-TIMING、CAM-HOLD、CAM-MATCH、CAM-PORTS、CAM-SCOPE、CAM-REUSE、CAM-ILLEGAL 的依据仍为 inferred/open；静态候选 S-MULTIWRITE-OR 与 S-OOB-DROP 保持 out-of-domain，S-TRIM-READ-RELEASE 保持 unconfirmed。
- 覆盖要求、采集与复核：功能覆盖已采集并生成七组汇总，达标状态见生成区与 `delivery-summary.json`；原生覆盖 required=true，line/branch/toggle 已采集，Summary 已给出阈值状态，line_coverage 审阅 state=complete，line 仅剩的零点为 picker 自动生成顶层 `LqPAddrModule_1_top.sv` 273-274 的 DPI-C finish harness，已按非设计 RTL 作 justified 处置，具体数值只在生成区和机器数据中记录。
- 设施自检：setup/call/teardown 无 ERROR；selftest/envcheck 用例状态见生成区各用例记录，事务合法域、唯一驱动、monitor/checker 负对照与 env 释放行为已复核。

## 下一步与关闭条件

- 请任务负责人 / 设计 owner 提供权威独立 CAM 规格、基线版本以及越界写与同拍同地址多写的合同语义；确认后将 inferred/open 依据升级为 confirmed，并补齐 CAM-ILLEGAL 的独立判据与合法激励后重新验证；
- OBS-READ/OBS-RELEASE 在本层不可观察、OBS-PARENT 由父层承接；若需在本层关闭，需提供可观察端口或由承接层验证并记录；
- 源码、测试、规格或构建输入未变时可复用当前完整运行；若发生变化，按变更影响定向复验受影响节点并在需要时签发新的完整全量。

<!-- toffee-ut-summary:start -->

## ToffeeUT result

**Delivery status: INCOMPLETE**

- Run: [results/20261225T164903Z-22ec2aef](../results/20261225T164903Z-22ec2aef)
- Full selection: true; requested seed: 643745
- Full machine evidence: [delivery-summary.json](delivery-summary.json)

Counts are exact pytest nodeids. Non-selftest means functional-candidate selection, not proof of implementation or checking. Exit code 0 and coverage hits are not hardware PASS.

| Case population | Total | Raw outcomes |
|---|---:|---|
| all | 30 | PASS: 30 |
| functional | 15 | PASS: 15 |
| selftest | 15 | PASS: 15 |

### Scope and evidence gaps

- Unconfirmed requirements: CAM-WRITE, CAM-TIMING, CAM-HOLD, CAM-MATCH, CAM-PORTS, CAM-SCOPE, CAM-REUSE, CAM-ILLEGAL
- Scope exclusions: S-ILLEGAL-OOB, S-ILLEGAL-MULTIWRITE, static:S-MULTIWRITE-OR, static:S-OOB-DROP, static:S-TRIM-READ-RELEASE
- Static candidates: id: S-MULTIWRITE-OR; source: LqPAddrModule&#95;1/LqPAddrModule&#95;1.sv; status: out-of-domain, id: S-OOB-DROP; source: LqPAddrModule&#95;1/LqPAddrModule&#95;1.sv; status: out-of-domain, id: S-TRIM-READ-RELEASE; source: LqPAddrModule&#95;1/LoadQueueData.scala; status: unconfirmed

Functional coverage target met: true. Native coverage required: true; review state: complete.

| Native metric | Collection | Hit / found | Zero points | Raw | Effective | Justified | Optional gaps | Target |
|---|---|---:|---:|---:|---:|---:|---:|---|
| line | collected | 296 / 298 | 2 | 99.33% | 100.00% | 2 | 0 | 99% (met) |
| branch | collected | 116 / 116 | 0 | 100.00% | 100.00% | 0 | 0 | 99% (met) |
| toggle | collected | 2317 / 2317 | 0 | 100.00% | 100.00% | 0 | 0 | 90% (met) |

Coverage artifacts: [/home/piyan/XS/workspace/output/task-000027/workspace/ut&#95;project/results/20261225T164903Z-22ec2aef/functional-coverage.json](../results/20261225T164903Z-22ec2aef/functional-coverage.json); [/home/piyan/XS/workspace/output/task-000027/workspace/ut&#95;project/results/20261225T164903Z-22ec2aef/coverage.html](../results/20261225T164903Z-22ec2aef/coverage.html); [/home/piyan/XS/workspace/output/task-000027/workspace/ut&#95;project/results/20261225T164903Z-22ec2aef/native/e178ec3651c9b9b3fd649810355a54269441eaf873ad0d78cff5c8f95143bc53/coverage.dat](../results/20261225T164903Z-22ec2aef/native/e178ec3651c9b9b3fd649810355a54269441eaf873ad0d78cff5c8f95143bc53/coverage.dat)

### Scenario-to-case traceability

Each row is a planned contract. Matches are non-selftest cases with a tagged, passed/failed call phase, not proof of native execution or field checking. Raw outcomes are not requirement verdicts; rows can share nodeids.

Maintained contracts: [design](spec/design/LqPAddrModule_1.md); [verification](spec/verification/LqPAddrModule_1.md); [manual reviews](reviews).

| Scenario | Requirement / basis | Source | Scope / reason | Call-phase cases | Raw outcomes |
|---|---|---|---|---|---|
| S-HOLD-DISABLED | CAM-HOLD / inferred | [LqPAddrModule&#95;1/LoadQueueData.scala&#35;L94-L98; LqPAddrModule&#95;1/LqPAddrModule&#95;1.sv&#35;L1017-L1031](../../LqPAddrModule_1/LoadQueueData.scala#L94-L98%3B%20LqPAddrModule_1%2FLqPAddrModule_1.sv%23L1017-L1031) | active | [C3](#case-3), [C14](#case-14), [C15](#case-15), [C23](#case-23) | PASS: 4 |
| S-ILLEGAL-MULTIWRITE | CAM-ILLEGAL / open | [pending-owner-confirmation](../../pending-owner-confirmation) | deferred / 设计 owner 未确认同拍同地址多写的合同语义（CAM-ILLEGAL open）；关闭条件为提供权威规格与合法域定义后再验证。 | No matching call-phase candidates recorded | — |
| S-ILLEGAL-OOB | CAM-ILLEGAL / open | [pending-owner-confirmation](../../pending-owner-confirmation) | deferred / 设计 owner 未确认越界地址 56..63 的合同语义（CAM-ILLEGAL open，OBS-ILLEGAL）；关闭条件为提供权威规格并补充独立判据。 | No matching call-phase candidates recorded | — |
| S-MATCH-BITWALK | CAM-MATCH / inferred | [LqPAddrModule&#95;1/LoadQueueData.scala&#35;L149-L164; LqPAddrModule&#95;1/LqPAddrModule&#95;1.sv&#35;L1407-L1742](../../LqPAddrModule_1/LoadQueueData.scala#L149-L164%3B%20LqPAddrModule_1%2FLqPAddrModule_1.sv%23L1407-L1742) | active | [C24](#case-24) | PASS: 1 |
| S-MATCH-SET | CAM-MATCH / inferred | [LqPAddrModule&#95;1/LoadQueueData.scala&#35;L149-L164; LqPAddrModule&#95;1/LqPAddrModule&#95;1.sv&#35;L1407-L1742](../../LqPAddrModule_1/LoadQueueData.scala#L149-L164%3B%20LqPAddrModule_1%2FLqPAddrModule_1.sv%23L1407-L1742) | active | [C22](#case-22), [C25](#case-25) | PASS: 2 |
| S-PORTS-INDEPENDENT | CAM-PORTS / inferred | [LqPAddrModule&#95;1/LoadQueueData.scala&#35;L152-L164; LqPAddrModule&#95;1/LqPAddrModule&#95;1.sv&#35;L57-L60](../../LqPAddrModule_1/LoadQueueData.scala#L152-L164%3B%20LqPAddrModule_1%2FLqPAddrModule_1.sv%23L57-L60) | active | [C2](#case-2), [C16](#case-16), [C22](#case-22) | PASS: 3 |
| S-REUSE-ORDER | CAM-REUSE / inferred | [LqPAddrModule&#95;1/LoadQueueData.scala&#35;L111-L124; LqPAddrModule&#95;1/LqPAddrModule&#95;1.sv&#35;L642-L923](../../LqPAddrModule_1/LoadQueueData.scala#L111-L124%3B%20LqPAddrModule_1%2FLqPAddrModule_1.sv%23L642-L923) | active | [C3](#case-3), [C17](#case-17), [C23](#case-23) | PASS: 3 |
| S-SCOPE-LINE | CAM-SCOPE / inferred | [LqPAddrModule&#95;1/LoadQueueData.scala&#35;L151-L158; LqPAddrModule&#95;1/LqPAddrModule&#95;1.sv&#35;L1407-L1742](../../LqPAddrModule_1/LoadQueueData.scala#L151-L158%3B%20LqPAddrModule_1%2FLqPAddrModule_1.sv%23L1407-L1742) | active | [C2](#case-2), [C18](#case-18), [C22](#case-22) | PASS: 3 |
| S-TIMING-PHASE | CAM-TIMING / inferred | [LqPAddrModule&#95;1/LoadQueueData.scala&#35;L93-L124; LqPAddrModule&#95;1/LqPAddrModule&#95;1.sv&#35;L999-L1049](../../LqPAddrModule_1/LoadQueueData.scala#L93-L124%3B%20LqPAddrModule_1%2FLqPAddrModule_1.sv%23L999-L1049) | active | [C4](#case-4), [C19](#case-19) | PASS: 2 |
| S-WRITE-MULTIPORT | CAM-WRITE / inferred | [LqPAddrModule&#95;1/LoadQueueData.scala&#35;L77-L124; LqPAddrModule&#95;1/LqPAddrModule&#95;1.sv&#35;L642-L923](../../LqPAddrModule_1/LoadQueueData.scala#L77-L124%3B%20LqPAddrModule_1%2FLqPAddrModule_1.sv%23L642-L923) | active | [C23](#case-23), [C26](#case-26) | PASS: 2 |
| S-WRITE-SLOTS | CAM-WRITE / inferred | [LqPAddrModule&#95;1/LoadQueueData.scala&#35;L77-L124; LqPAddrModule&#95;1/LqPAddrModule&#95;1.sv&#35;L642-L923](../../LqPAddrModule_1/LoadQueueData.scala#L77-L124%3B%20LqPAddrModule_1%2FLqPAddrModule_1.sv%23L642-L923) | active | [C15](#case-15), [C27](#case-27) | PASS: 2 |

### Bug / issue records

Failed case count: 0. Current-run issue record count: 0. Independent root-cause count: not established. Each current failure needs its own CASE report.

### Detailed cases

Look up the exact nodeid in [cases.json](../results/20261225T164903Z-22ec2aef/cases.json) for full phase fields, capture text and truncation counts. Scenario tags refer to the planned contracts above. Implementation status, accepted stimulus, actual comparisons and per-UID completion are not established by this run receipt. Captured messages are not parsed into comparisons, completion or effective seed evidence. Waveform links do not prove analysis or continued file availability.

<a id="case-1"></a>

<details><summary>C1 · PASS · tests/test&#95;api&#95;probe.py::test&#95;coverage&#95;capture&#95;probe</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00033008097670972347 | not recorded |
| call | passed | 0.20327100506983697 | not recorded |
| teardown | passed | 0.00019849813543260098 | not recorded |

</details>

<a id="case-2"></a>

<details><summary>C2 · PASS · tests/test&#95;basic&#95;api&#95;functional.py::test&#95;api&#95;query&#95;ports&#95;full&#95;pool&#95;independent&#95;and&#95;scope</summary>

- selftest: false; roles: api; scenario tags: S-PORTS-INDEPENDENT, S-SCOPE-LINE
- declared_native_seed: 643745; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqPAddrModule&#95;1; source: /home/piyan/XS/workspace/output/task-000027/workspace/ut&#95;project/dut/LqPAddrModule&#95;1/&#95;&#95;init&#95;&#95;.py; matching build IDs: e178ec3651c9b9b3fd649810355a54269441eaf873ad0d78cff5c8f95143bc53
- Waveform: [results/20261225T164903Z-22ec2aef/waveforms/main/dut-1.fst](../results/20261225T164903Z-22ec2aef/waveforms/main/dut-1.fst); DUT: class: DUTLqPAddrModule&#95;1; source: /home/piyan/XS/workspace/output/task-000027/workspace/ut&#95;project/dut/LqPAddrModule&#95;1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.021633312106132507 | not recorded |
| call | passed | 0.05007352400571108 | not recorded |
| teardown | passed | 0.022443640045821667 | not recorded |

</details>

<a id="case-3"></a>

<details><summary>C3 · PASS · tests/test&#95;basic&#95;api&#95;functional.py::test&#95;api&#95;rewrite&#95;with&#95;disabled&#95;poison&#95;and&#95;bounded&#95;finish</summary>

- selftest: false; roles: api; scenario tags: S-HOLD-DISABLED, S-REUSE-ORDER
- declared_native_seed: 643745; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqPAddrModule&#95;1; source: /home/piyan/XS/workspace/output/task-000027/workspace/ut&#95;project/dut/LqPAddrModule&#95;1/&#95;&#95;init&#95;&#95;.py; matching build IDs: e178ec3651c9b9b3fd649810355a54269441eaf873ad0d78cff5c8f95143bc53
- Waveform: [results/20261225T164903Z-22ec2aef/waveforms/main/dut-2.fst](../results/20261225T164903Z-22ec2aef/waveforms/main/dut-2.fst); DUT: class: DUTLqPAddrModule&#95;1; source: /home/piyan/XS/workspace/output/task-000027/workspace/ut&#95;project/dut/LqPAddrModule&#95;1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02194531005807221 | not recorded |
| call | passed | 0.018043796997517347 | not recorded |
| teardown | passed | 0.023966836044564843 | not recorded |

</details>

<a id="case-4"></a>

<details><summary>C4 · PASS · tests/test&#95;basic&#95;api&#95;functional.py::test&#95;api&#95;write&#95;acceptance&#95;first&#95;response&#95;and&#95;bounded&#95;finish</summary>

- selftest: false; roles: api; scenario tags: S-TIMING-PHASE
- declared_native_seed: 643745; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqPAddrModule&#95;1; source: /home/piyan/XS/workspace/output/task-000027/workspace/ut&#95;project/dut/LqPAddrModule&#95;1/&#95;&#95;init&#95;&#95;.py; matching build IDs: e178ec3651c9b9b3fd649810355a54269441eaf873ad0d78cff5c8f95143bc53
- Waveform: [results/20261225T164903Z-22ec2aef/waveforms/main/dut-0.fst](../results/20261225T164903Z-22ec2aef/waveforms/main/dut-0.fst); DUT: class: DUTLqPAddrModule&#95;1; source: /home/piyan/XS/workspace/output/task-000027/workspace/ut&#95;project/dut/LqPAddrModule&#95;1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.029364987974986434 | not recorded |
| call | passed | 0.020462675020098686 | not recorded |
| teardown | passed | 0.022556614130735397 | not recorded |

</details>

<a id="case-5"></a>

<details><summary>C5 · PASS · tests/test&#95;bundle&#95;probe.py::test&#95;bundle&#95;port&#95;mapping&#95;positive&#95;and&#95;error&#95;controls</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 643745; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqPAddrModule&#95;1; source: /home/piyan/XS/workspace/output/task-000027/workspace/ut&#95;project/dut/LqPAddrModule&#95;1/&#95;&#95;init&#95;&#95;.py; matching build IDs: e178ec3651c9b9b3fd649810355a54269441eaf873ad0d78cff5c8f95143bc53

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.017728497041389346 | not recorded |
| call | passed | 0.005717255873605609 | not recorded |
| teardown | passed | 0.02367221610620618 | not recorded |

</details>

<a id="case-6"></a>

<details><summary>C6 · PASS · tests/test&#95;bundle&#95;probe.py::test&#95;ownership&#95;registry&#95;rejects&#95;duplicate&#95;owner&#95;claim</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0002351000439375639 | not recorded |
| call | passed | 0.00026406883262097836 | not recorded |
| teardown | passed | 0.00017398199997842312 | not recorded |

</details>

<a id="case-7"></a>

<details><summary>C7 · PASS · tests/test&#95;coverage&#95;selftest.py::test&#95;coverage&#95;model&#95;definitions&#95;and&#95;sampling&#95;smoke</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00011582300066947937 | not recorded |
| call | passed | 0.028067639097571373 | not recorded |
| teardown | passed | 0.00013763085007667542 | not recorded |

</details>

<a id="case-8"></a>

<details><summary>C8 · PASS · tests/test&#95;coverage&#95;selftest.py::test&#95;reuse&#95;tracker&#95;classifies&#95;rewrite&#95;history</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0001169079914689064 | not recorded |
| call | passed | 0.00014208396896719933 | not recorded |
| teardown | passed | 9.710201993584633e-05 | not recorded |

</details>

<a id="case-9"></a>

<details><summary>C9 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;release&#95;preserves&#95;body&#95;error</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 643745; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqPAddrModule&#95;1; source: /home/piyan/XS/workspace/output/task-000027/workspace/ut&#95;project/dut/LqPAddrModule&#95;1/&#95;&#95;init&#95;&#95;.py; matching build IDs: e178ec3651c9b9b3fd649810355a54269441eaf873ad0d78cff5c8f95143bc53

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01795052201487124 | not recorded |
| call | passed | 0.006098050158470869 | not recorded |
| teardown | passed | 0.02130475197918713 | not recorded |

</details>

<a id="case-10"></a>

<details><summary>C10 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;query&#95;ports&#95;comb&#95;stable&#95;independence</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 643745; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqPAddrModule&#95;1; source: /home/piyan/XS/workspace/output/task-000027/workspace/ut&#95;project/dut/LqPAddrModule&#95;1/&#95;&#95;init&#95;&#95;.py; matching build IDs: e178ec3651c9b9b3fd649810355a54269441eaf873ad0d78cff5c8f95143bc53

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.020277027040719986 | not recorded |
| call | passed | 0.008901817025616765 | not recorded |
| teardown | passed | 0.02214613719843328 | not recorded |

</details>

<a id="case-11"></a>

<details><summary>C11 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;transaction&#95;legal&#95;domain&#95;and&#95;finish&#95;completion</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 643745; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqPAddrModule&#95;1; source: /home/piyan/XS/workspace/output/task-000027/workspace/ut&#95;project/dut/LqPAddrModule&#95;1/&#95;&#95;init&#95;&#95;.py; matching build IDs: e178ec3651c9b9b3fd649810355a54269441eaf873ad0d78cff5c8f95143bc53

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.021880507934838533 | not recorded |
| call | passed | 0.011555211152881384 | not recorded |
| teardown | passed | 0.02360138506628573 | not recorded |

</details>

<a id="case-12"></a>

<details><summary>C12 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;unique&#95;driver&#95;claim&#95;negative&#95;control</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 643745; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqPAddrModule&#95;1; source: /home/piyan/XS/workspace/output/task-000027/workspace/ut&#95;project/dut/LqPAddrModule&#95;1/&#95;&#95;init&#95;&#95;.py; matching build IDs: e178ec3651c9b9b3fd649810355a54269441eaf873ad0d78cff5c8f95143bc53

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02105305204167962 | not recorded |
| call | passed | 0.0038647279143333435 | not recorded |
| teardown | passed | 0.0226318531204015 | not recorded |

</details>

<a id="case-13"></a>

<details><summary>C13 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;write&#95;visibility&#95;monitor&#95;and&#95;checker&#95;controls</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 643745; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqPAddrModule&#95;1; source: /home/piyan/XS/workspace/output/task-000027/workspace/ut&#95;project/dut/LqPAddrModule&#95;1/&#95;&#95;init&#95;&#95;.py; matching build IDs: e178ec3651c9b9b3fd649810355a54269441eaf873ad0d78cff5c8f95143bc53

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.022908122977241874 | not recorded |
| call | passed | 0.010870811995118856 | not recorded |
| teardown | passed | 0.021647050976753235 | not recorded |

</details>

<a id="case-14"></a>

<details><summary>C14 · PASS · tests/test&#95;functional&#95;points&#95;refine.py::test&#95;refine&#95;hold&#95;poison&#95;and&#95;drain&#95;full&#95;pool</summary>

- selftest: false; roles: api; scenario tags: S-HOLD-DISABLED
- declared_native_seed: 643745; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqPAddrModule&#95;1; source: /home/piyan/XS/workspace/output/task-000027/workspace/ut&#95;project/dut/LqPAddrModule&#95;1/&#95;&#95;init&#95;&#95;.py; matching build IDs: e178ec3651c9b9b3fd649810355a54269441eaf873ad0d78cff5c8f95143bc53
- Waveform: [results/20261225T164903Z-22ec2aef/waveforms/main/dut-4.fst](../results/20261225T164903Z-22ec2aef/waveforms/main/dut-4.fst); DUT: class: DUTLqPAddrModule&#95;1; source: /home/piyan/XS/workspace/output/task-000027/workspace/ut&#95;project/dut/LqPAddrModule&#95;1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02115014591254294 | not recorded |
| call | passed | 0.06911682081408799 | not recorded |
| teardown | passed | 0.029445082880556583 | not recorded |

</details>

<a id="case-15"></a>

<details><summary>C15 · PASS · tests/test&#95;functional&#95;points&#95;refine.py::test&#95;refine&#95;native&#95;toggle&#95;all&#95;data&#95;bits&#95;and&#95;write&#95;decode</summary>

- selftest: false; roles: api; scenario tags: S-HOLD-DISABLED, S-WRITE-SLOTS
- declared_native_seed: 643745; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqPAddrModule&#95;1; source: /home/piyan/XS/workspace/output/task-000027/workspace/ut&#95;project/dut/LqPAddrModule&#95;1/&#95;&#95;init&#95;&#95;.py; matching build IDs: e178ec3651c9b9b3fd649810355a54269441eaf873ad0d78cff5c8f95143bc53
- Waveform: [results/20261225T164903Z-22ec2aef/waveforms/main/dut-8.fst](../results/20261225T164903Z-22ec2aef/waveforms/main/dut-8.fst); DUT: class: DUTLqPAddrModule&#95;1; source: /home/piyan/XS/workspace/output/task-000027/workspace/ut&#95;project/dut/LqPAddrModule&#95;1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02136333310045302 | not recorded |
| call | passed | 0.18823603307828307 | not recorded |
| teardown | passed | 0.023184441961348057 | not recorded |

</details>

<a id="case-16"></a>

<details><summary>C16 · PASS · tests/test&#95;functional&#95;points&#95;refine.py::test&#95;refine&#95;query&#95;ports&#95;independent&#95;matrix&#95;full&#95;pool</summary>

- selftest: false; roles: api; scenario tags: S-PORTS-INDEPENDENT
- declared_native_seed: 643745; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqPAddrModule&#95;1; source: /home/piyan/XS/workspace/output/task-000027/workspace/ut&#95;project/dut/LqPAddrModule&#95;1/&#95;&#95;init&#95;&#95;.py; matching build IDs: e178ec3651c9b9b3fd649810355a54269441eaf873ad0d78cff5c8f95143bc53
- Waveform: [results/20261225T164903Z-22ec2aef/waveforms/main/dut-5.fst](../results/20261225T164903Z-22ec2aef/waveforms/main/dut-5.fst); DUT: class: DUTLqPAddrModule&#95;1; source: /home/piyan/XS/workspace/output/task-000027/workspace/ut&#95;project/dut/LqPAddrModule&#95;1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.021167797967791557 | not recorded |
| call | passed | 0.06677811406552792 | not recorded |
| teardown | passed | 0.029440494952723384 | not recorded |

</details>

<a id="case-17"></a>

<details><summary>C17 · PASS · tests/test&#95;functional&#95;points&#95;refine.py::test&#95;refine&#95;reuse&#95;order&#95;all&#95;relations&#95;and&#95;drain</summary>

- selftest: false; roles: api; scenario tags: S-REUSE-ORDER
- declared_native_seed: 643745; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqPAddrModule&#95;1; source: /home/piyan/XS/workspace/output/task-000027/workspace/ut&#95;project/dut/LqPAddrModule&#95;1/&#95;&#95;init&#95;&#95;.py; matching build IDs: e178ec3651c9b9b3fd649810355a54269441eaf873ad0d78cff5c8f95143bc53
- Waveform: [results/20261225T164903Z-22ec2aef/waveforms/main/dut-7.fst](../results/20261225T164903Z-22ec2aef/waveforms/main/dut-7.fst); DUT: class: DUTLqPAddrModule&#95;1; source: /home/piyan/XS/workspace/output/task-000027/workspace/ut&#95;project/dut/LqPAddrModule&#95;1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.022564982995390892 | not recorded |
| call | passed | 0.09523922391235828 | not recorded |
| teardown | passed | 0.02926453109830618 | not recorded |

</details>

<a id="case-18"></a>

<details><summary>C18 · PASS · tests/test&#95;functional&#95;points&#95;refine.py::test&#95;refine&#95;scope&#95;line&#95;matrix&#95;full&#95;pool</summary>

- selftest: false; roles: api; scenario tags: S-SCOPE-LINE
- declared_native_seed: 643745; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqPAddrModule&#95;1; source: /home/piyan/XS/workspace/output/task-000027/workspace/ut&#95;project/dut/LqPAddrModule&#95;1/&#95;&#95;init&#95;&#95;.py; matching build IDs: e178ec3651c9b9b3fd649810355a54269441eaf873ad0d78cff5c8f95143bc53
- Waveform: [results/20261225T164903Z-22ec2aef/waveforms/main/dut-6.fst](../results/20261225T164903Z-22ec2aef/waveforms/main/dut-6.fst); DUT: class: DUTLqPAddrModule&#95;1; source: /home/piyan/XS/workspace/output/task-000027/workspace/ut&#95;project/dut/LqPAddrModule&#95;1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.021237930981442332 | not recorded |
| call | passed | 0.07057485706172884 | not recorded |
| teardown | passed | 0.029512570006772876 | not recorded |

</details>

<a id="case-19"></a>

<details><summary>C19 · PASS · tests/test&#95;functional&#95;points&#95;refine.py::test&#95;refine&#95;timing&#95;phases&#95;full&#95;pool&#95;masks</summary>

- selftest: false; roles: api; scenario tags: S-TIMING-PHASE
- declared_native_seed: 643745; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqPAddrModule&#95;1; source: /home/piyan/XS/workspace/output/task-000027/workspace/ut&#95;project/dut/LqPAddrModule&#95;1/&#95;&#95;init&#95;&#95;.py; matching build IDs: e178ec3651c9b9b3fd649810355a54269441eaf873ad0d78cff5c8f95143bc53
- Waveform: [results/20261225T164903Z-22ec2aef/waveforms/main/dut-3.fst](../results/20261225T164903Z-22ec2aef/waveforms/main/dut-3.fst); DUT: class: DUTLqPAddrModule&#95;1; source: /home/piyan/XS/workspace/output/task-000027/workspace/ut&#95;project/dut/LqPAddrModule&#95;1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02136872592382133 | not recorded |
| call | passed | 0.09008880495093763 | not recorded |
| teardown | passed | 0.029575540916994214 | not recorded |

</details>

<a id="case-20"></a>

<details><summary>C20 · PASS · tests/test&#95;probe&#95;env.py::test&#95;native&#95;fixture&#95;lifecycle</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 643745; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqPAddrModule&#95;1; source: /home/piyan/XS/workspace/output/task-000027/workspace/ut&#95;project/dut/LqPAddrModule&#95;1/&#95;&#95;init&#95;&#95;.py; matching build IDs: e178ec3651c9b9b3fd649810355a54269441eaf873ad0d78cff5c8f95143bc53

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.020188226830214262 | not recorded |
| call | passed | 0.004928848007693887 | not recorded |
| teardown | passed | 0.26773438206873834 | not recorded |

</details>

<a id="case-21"></a>

<details><summary>C21 · PASS · tests/test&#95;probe&#95;stage&#95;audit.py::test&#95;probe&#95;coverage&#95;checks&#95;source</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00023032305762171745 | not recorded |
| call | passed | 0.005296854069456458 | not recorded |
| teardown | passed | 0.00013334397226572037 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 292/292; truncated at capture: false): PROBE&#95;CHUNKS &#91;&&#35;x27;=== artifact&#95;batch.py ===&&#35;x27;, &&#35;x27;=== checkers.py ===&&#35;x27;, &&#35;x27;=== coverage&#95;preflight.py ===&&#35;x27;, &&#35;x27;=== handoff.py ===&&#35;x27;, &&#35;x27;=== implementation.py ===&&#35;x27;, &&#35;x27;=== plugin.py ===&&#35;x27;, &&#35;x27;=== runner.py ===&&#35;x27;, &&#35;x27;=== stage&#95;audit.py ===&&#35;x27;, &&#35;x27;=== stage&#95;checks/line&#95;coverage.py ===&&#35;x27;, &&#35;x27;=== tools.py ===&&#35;x27;&#93; chars 200713<br>

</details>

<a id="case-22"></a>

<details><summary>C22 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;match&#95;sets&#95;and&#95;query&#95;port&#95;relations</summary>

- selftest: false; roles: random; scenario tags: S-MATCH-SET, S-PORTS-INDEPENDENT, S-SCOPE-LINE
- declared_native_seed: 643745; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqPAddrModule&#95;1; source: /home/piyan/XS/workspace/output/task-000027/workspace/ut&#95;project/dut/LqPAddrModule&#95;1/&#95;&#95;init&#95;&#95;.py; matching build IDs: e178ec3651c9b9b3fd649810355a54269441eaf873ad0d78cff5c8f95143bc53
- Waveform: [results/20261225T164903Z-22ec2aef/waveforms/main/dut-10.fst](../results/20261225T164903Z-22ec2aef/waveforms/main/dut-10.fst); DUT: class: DUTLqPAddrModule&#95;1; source: /home/piyan/XS/workspace/output/task-000027/workspace/ut&#95;project/dut/LqPAddrModule&#95;1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02154214004985988 | not recorded |
| call | passed | 0.11419088812544942 | not recorded |
| teardown | passed | 0.02310800482518971 | not recorded |

</details>

<a id="case-23"></a>

<details><summary>C23 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;multiport&#95;hold&#95;and&#95;reuse&#95;history</summary>

- selftest: false; roles: random; scenario tags: S-HOLD-DISABLED, S-REUSE-ORDER, S-WRITE-MULTIPORT
- declared_native_seed: 643745; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqPAddrModule&#95;1; source: /home/piyan/XS/workspace/output/task-000027/workspace/ut&#95;project/dut/LqPAddrModule&#95;1/&#95;&#95;init&#95;&#95;.py; matching build IDs: e178ec3651c9b9b3fd649810355a54269441eaf873ad0d78cff5c8f95143bc53
- Waveform: [results/20261225T164903Z-22ec2aef/waveforms/main/dut-9.fst](../results/20261225T164903Z-22ec2aef/waveforms/main/dut-9.fst); DUT: class: DUTLqPAddrModule&#95;1; source: /home/piyan/XS/workspace/output/task-000027/workspace/ut&#95;project/dut/LqPAddrModule&#95;1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02149999001994729 | not recorded |
| call | passed | 0.1408174829557538 | not recorded |
| teardown | passed | 0.0247343759983778 | not recorded |

</details>

<a id="case-24"></a>

<details><summary>C24 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;s&#95;match&#95;bitwalk&#95;24bit&#95;full&#95;mask</summary>

- selftest: false; roles: api; scenario tags: S-MATCH-BITWALK
- declared_native_seed: 643745; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqPAddrModule&#95;1; source: /home/piyan/XS/workspace/output/task-000027/workspace/ut&#95;project/dut/LqPAddrModule&#95;1/&#95;&#95;init&#95;&#95;.py; matching build IDs: e178ec3651c9b9b3fd649810355a54269441eaf873ad0d78cff5c8f95143bc53
- Waveform: [results/20261225T164903Z-22ec2aef/waveforms/main/dut-14.fst](../results/20261225T164903Z-22ec2aef/waveforms/main/dut-14.fst); DUT: class: DUTLqPAddrModule&#95;1; source: /home/piyan/XS/workspace/output/task-000027/workspace/ut&#95;project/dut/LqPAddrModule&#95;1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02144128200598061 | not recorded |
| call | passed | 0.22663038899190724 | not recorded |
| teardown | passed | 0.03154296102002263 | not recorded |

</details>

<a id="case-25"></a>

<details><summary>C25 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;s&#95;match&#95;set&#95;hit&#95;classes&#95;full&#95;mask</summary>

- selftest: false; roles: api; scenario tags: S-MATCH-SET
- declared_native_seed: 643745; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqPAddrModule&#95;1; source: /home/piyan/XS/workspace/output/task-000027/workspace/ut&#95;project/dut/LqPAddrModule&#95;1/&#95;&#95;init&#95;&#95;.py; matching build IDs: e178ec3651c9b9b3fd649810355a54269441eaf873ad0d78cff5c8f95143bc53
- Waveform: [results/20261225T164903Z-22ec2aef/waveforms/main/dut-13.fst](../results/20261225T164903Z-22ec2aef/waveforms/main/dut-13.fst); DUT: class: DUTLqPAddrModule&#95;1; source: /home/piyan/XS/workspace/output/task-000027/workspace/ut&#95;project/dut/LqPAddrModule&#95;1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02118714712560177 | not recorded |
| call | passed | 0.060345739824697375 | not recorded |
| teardown | passed | 0.029310651123523712 | not recorded |

</details>

<a id="case-26"></a>

<details><summary>C26 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;s&#95;write&#95;multiport&#95;classes&#95;full&#95;mask</summary>

- selftest: false; roles: api; scenario tags: S-WRITE-MULTIPORT
- declared_native_seed: 643745; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqPAddrModule&#95;1; source: /home/piyan/XS/workspace/output/task-000027/workspace/ut&#95;project/dut/LqPAddrModule&#95;1/&#95;&#95;init&#95;&#95;.py; matching build IDs: e178ec3651c9b9b3fd649810355a54269441eaf873ad0d78cff5c8f95143bc53
- Waveform: [results/20261225T164903Z-22ec2aef/waveforms/main/dut-12.fst](../results/20261225T164903Z-22ec2aef/waveforms/main/dut-12.fst); DUT: class: DUTLqPAddrModule&#95;1; source: /home/piyan/XS/workspace/output/task-000027/workspace/ut&#95;project/dut/LqPAddrModule&#95;1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.022260691039264202 | not recorded |
| call | passed | 0.6149676458444446 | not recorded |
| teardown | passed | 0.029454689007252455 | not recorded |

</details>

<a id="case-27"></a>

<details><summary>C27 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;s&#95;write&#95;slots&#95;all&#95;ports&#95;full&#95;mask</summary>

- selftest: false; roles: api; scenario tags: S-WRITE-SLOTS
- declared_native_seed: 643745; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqPAddrModule&#95;1; source: /home/piyan/XS/workspace/output/task-000027/workspace/ut&#95;project/dut/LqPAddrModule&#95;1/&#95;&#95;init&#95;&#95;.py; matching build IDs: e178ec3651c9b9b3fd649810355a54269441eaf873ad0d78cff5c8f95143bc53
- Waveform: [results/20261225T164903Z-22ec2aef/waveforms/main/dut-11.fst](../results/20261225T164903Z-22ec2aef/waveforms/main/dut-11.fst); DUT: class: DUTLqPAddrModule&#95;1; source: /home/piyan/XS/workspace/output/task-000027/workspace/ut&#95;project/dut/LqPAddrModule&#95;1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.022096045082435012 | not recorded |
| call | passed | 0.3671418859157711 | not recorded |
| teardown | passed | 0.03156911418773234 | not recorded |

</details>

<a id="case-28"></a>

<details><summary>C28 · PASS · tests/test&#95;transaction&#95;api.py::test&#95;minimal&#95;legal&#95;transaction&#95;lifecycle&#95;and&#95;independent&#95;property</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 643745; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqPAddrModule&#95;1; source: /home/piyan/XS/workspace/output/task-000027/workspace/ut&#95;project/dut/LqPAddrModule&#95;1/&#95;&#95;init&#95;&#95;.py; matching build IDs: e178ec3651c9b9b3fd649810355a54269441eaf873ad0d78cff5c8f95143bc53

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.020518928999081254 | not recorded |
| call | passed | 0.02326043089851737 | not recorded |
| teardown | passed | 0.0232626860961318 | not recorded |

</details>

<a id="case-29"></a>

<details><summary>C29 · PASS · tests/test&#95;transaction&#95;api.py::test&#95;test&#95;layer&#95;does&#95;not&#95;touch&#95;raw&#95;pins&#95;or&#95;step</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00017340993508696556 | not recorded |
| call | passed | 0.04117630096152425 | not recorded |
| teardown | passed | 0.00040064612403512 | not recorded |

</details>

<a id="case-30"></a>

<details><summary>C30 · PASS · tests/test&#95;transaction&#95;api.py::test&#95;transaction&#95;constructors&#95;reject&#95;illegal&#95;and&#95;unknown&#95;fields</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00023573916405439377 | not recorded |
| call | passed | 0.000681878998875618 | not recorded |
| teardown | passed | 0.00011146417818963528 | not recorded |

</details>

### Run provenance and original artifacts

- Recorded runtime: python: /home/piyan/.venvs/ucagent/bin/python; toffee&#95;module: /home/piyan/.venvs/ucagent/lib/python3.12/site-packages/toffee/&#95;&#95;init&#95;&#95;.py; toffee&#95;version: 2.4.1; xcomm&#95;version: 2.1.0
- Recorded selection: keyword: ; markers: ; targets: tests
- Recorded exit code: 0 (not a hardware verdict)
- Source-map identity: files: 53; sha256: 7a8f95de37b1713e65a49b6deef4acc86f1fe4283fa39e643f407ed1c1cbc78e
- Receipt signature: c251336a9b22b3754f8b6cd505c0d22a9130e055aa38b818ca2c5569a9168267

The receipt and manifest retain source hashes and build identities. Equal requested or declared seeds do not establish identical native stimulus across versions.

- [results/20261225T164903Z-22ec2aef/cases.json](../results/20261225T164903Z-22ec2aef/cases.json)
- [results/20261225T164903Z-22ec2aef/junit.xml](../results/20261225T164903Z-22ec2aef/junit.xml)
- [results/20261225T164903Z-22ec2aef/manifest.json](../results/20261225T164903Z-22ec2aef/manifest.json)
- [results/20261225T164903Z-22ec2aef/receipt.json](../results/20261225T164903Z-22ec2aef/receipt.json)
- [results/20261225T164903Z-22ec2aef/stderr.log](../results/20261225T164903Z-22ec2aef/stderr.log)
- [results/20261225T164903Z-22ec2aef/stdout.log](../results/20261225T164903Z-22ec2aef/stdout.log)

<!-- toffee-ut-summary:end -->
