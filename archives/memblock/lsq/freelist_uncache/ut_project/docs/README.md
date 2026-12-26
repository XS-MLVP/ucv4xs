
# Verification report

## 本任务交付范围与当前结论

本轮交付对象为 `BitMapFreeList_3`（size=16、allocWidth=3、windowSize=6）的 Toffee UT 结果与缺陷报告对账。当前有效完整运行为 `results/20261225T164409Z-d965fcdf`（full_selection=true，选择 `tests`，请求 seed=650503）：收集 51 个精确 pytest nodeid，原始判定 51 PASS / 0 FAIL / 0 ERROR / 0 uncertain；其中 37 个非 selftest 功能候选（含 12 个随机场景节点）和 14 个 selftest 全部通过。失败节点与设施自检均为 0，因此 `docs/bugs/open`、`docs/bugs/closed` 未建立任何 CASE 目录，也没有当前运行需要逐例链接的缺陷报告。

## 覆盖是否要求、采集与复核

- 功能覆盖：要求且已采集；同轮 `functional-coverage.json` 为 coverage=100.0、covered=true，10/10 正式覆盖组达标（reset_rebuild、alloc_delivery、idle_hold、capacity_prefix、return_reclaim、congestion_backlog、overlap_same_cycle、wrap_boundaries、prefetch_visibility、port_observation）。
- 原生覆盖：要求（line_coverage_required=true）、已采集并完成复核（review state: complete）。line 132/134（原始 98.51%，有效 100.00%，2 个 justified）、branch 15/16（原始 93.75%，有效 100.00%，1 个 justified）、toggle 304/307（原始 99.02%，有效 100.00%，3 个 justified），共 6 个零点全部按独立依据登记为 justified，0 个必验 gap。零点与依据见 [stage evidence](reviews/BitMapFreeList_3-stage-evidence.md)。
- 设施状态：14 个 selftest（API contract 与 env 自检，含反例控制）全部 PASS，无设施首错；收据记录 declared_native_seed=650503，但收据本身不证明原生种子实际生效。当前全量已通过 UTProject 汇总与阶段检查，源哈希与当前工作区一致。

## 已知 gap 与未关闭残余

以下项均未关闭，不能写成 PASS：

- 全部 10 条 requirements（FL-RESET、FL-ALLOC、FL-IDLE、FL-CAPACITY、FL-RETURN、FL-CONGESTION、FL-OVERLAP、FL-WRAP、FL-PREFETCH、FL-ORDER）仍为 inferred/open；输入文档模式为 derive（documents={}），无 confirmed 独立权威来源。
- S-RESET-ACTIVE（活动/积压期间复位取消、最小持续拍数候选≥3 拍）与 FL-RESET/FL-PREFETCH 的复位后 warm-up/预分配初始化窗口口径未获权威确认，保持 deferred/gap。
- S-ORDER-RECLAIM：输入文档 slot modulo 4 通道回收模型与 RTL 全局升序前缀选择冲突，FL-ORDER 为 open，无独立 expected，保持 deferred/gap。
- OBS-MISSING：DUT 无 validCount/empty/allocateReq 端口，完整占用/空状态不能直接观察；OBS-ASSERT：Chisel 7 条 XSError 断言未保留在生成 SV 中，内部不变量只能由端口行为间接检验。
- 静态候选 S-RESET-1、S-ORDER-1 保持 unconfirmed，S-ASSERT-1 为 out-of-domain，详见 [static review](reviews/BitMapFreeList_3-static-review.md)。
- 随机策略为 12 个 tested 节点 + 3 个 not-applicable（S-RESET-INIT 固定初态、S-RESET-ACTIVE 与 S-ORDER-RECLAIM 合同缺口）。
- 自动摘要的 Delivery status=INCOMPLETE 反映上述未确认要求与 scope exclusions；零 FAIL、Check 通过和覆盖达标不等于硬件验收或完整需求确认。

## 下一步

复用当前签名全量回执，不为纯报告或审阅更新重复仿真。请设计负责人/用户确认权威基线与 owner 批准、复位最小持续拍数与活动/积压复位取消、复位后 warm-up、回收顺序口径以及是否需要新增占用观察接口；确认后按合同补成对定向实验并更新规格与证据，必要时重跑受影响节点并发布新全量。

<!-- toffee-ut-summary:start -->

## ToffeeUT result

**Delivery status: INCOMPLETE**

- Run: [results/20261225T164409Z-d965fcdf](../results/20261225T164409Z-d965fcdf)
- Full selection: true; requested seed: 650503
- Full machine evidence: [delivery-summary.json](delivery-summary.json)

Counts are exact pytest nodeids. Non-selftest means functional-candidate selection, not proof of implementation or checking. Exit code 0 and coverage hits are not hardware PASS.

| Case population | Total | Raw outcomes |
|---|---:|---|
| all | 51 | PASS: 51 |
| functional | 37 | PASS: 37 |
| selftest | 14 | PASS: 14 |

### Scope and evidence gaps

- Unconfirmed requirements: FL-RESET, FL-ALLOC, FL-IDLE, FL-CAPACITY, FL-RETURN, FL-CONGESTION, FL-OVERLAP, FL-WRAP, FL-PREFETCH, FL-ORDER
- Scope exclusions: S-RESET-ACTIVE, S-ORDER-RECLAIM, static:S-RESET-1, static:S-ORDER-1, static:S-ASSERT-1
- Static candidates: id: S-RESET-1; source: BitMapFreeList&#95;3/BitMapFreeList&#95;3.sv; status: unconfirmed, id: S-ORDER-1; source: BitMapFreeList&#95;3/BitMapFreeList&#95;3.sv; status: unconfirmed, id: S-ASSERT-1; source: BitMapFreeList&#95;3/FreeList.scala; status: out-of-domain

Functional coverage target met: true. Native coverage required: true; review state: complete.

| Native metric | Collection | Hit / found | Zero points | Raw | Effective | Justified | Optional gaps | Target |
|---|---|---:|---:|---:|---:|---:|---:|---|
| line | collected | 132 / 134 | 2 | 98.51% | 100.00% | 2 | 0 | 99% (met) |
| branch | collected | 15 / 16 | 1 | 93.75% | 100.00% | 1 | 0 | 99% (met) |
| toggle | collected | 304 / 307 | 3 | 99.02% | 100.00% | 3 | 0 | 90% (met) |

Coverage artifacts: [/home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/results/20261225T164409Z-d965fcdf/functional-coverage.json](../results/20261225T164409Z-d965fcdf/functional-coverage.json); [/home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/results/20261225T164409Z-d965fcdf/coverage.html](../results/20261225T164409Z-d965fcdf/coverage.html); [/home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/results/20261225T164409Z-d965fcdf/native/4b6033801d176fa00c7bc7a84b779a3ac1755499d4e2d31e18b22b2d731aee67/coverage.dat](../results/20261225T164409Z-d965fcdf/native/4b6033801d176fa00c7bc7a84b779a3ac1755499d4e2d31e18b22b2d731aee67/coverage.dat)

### Scenario-to-case traceability

Each row is a planned contract. Matches are non-selftest cases with a tagged, passed/failed call phase, not proof of native execution or field checking. Raw outcomes are not requirement verdicts; rows can share nodeids.

Maintained contracts: [design](spec/design/BitMapFreeList_3.md); [verification](spec/verification/BitMapFreeList_3.md); [manual reviews](reviews).

| Scenario | Requirement / basis | Source | Scope / reason | Call-phase cases | Raw outcomes |
|---|---|---|---|---|---|
| S-ALLOC-BATCH | FL-ALLOC / inferred | [BitMapFreeList&#95;3/design&#95;&#95;freelist.md&#35;微架构行为; BitMapFreeList&#95;3/BitMapFreeList&#95;3.sv&#35;L59-L95](../../BitMapFreeList_3/design__freelist.md#%E5%BE%AE%E6%9E%B6%E6%9E%84%E8%A1%8C%E4%B8%BA%3B%20BitMapFreeList_3%2FBitMapFreeList_3.sv%23L59-L95) | active | [C5](#case-5), [C6](#case-6), [C40](#case-40) | PASS: 3 |
| S-ALLOC-SINGLE | FL-ALLOC / inferred | [BitMapFreeList&#95;3/design&#95;&#95;freelist.md&#35;微架构行为; BitMapFreeList&#95;3/BitMapFreeList&#95;3.sv&#35;L59-L95](../../BitMapFreeList_3/design__freelist.md#%E5%BE%AE%E6%9E%B6%E6%9E%84%E8%A1%8C%E4%B8%BA%3B%20BitMapFreeList_3%2FBitMapFreeList_3.sv%23L59-L95) | active | [C7](#case-7), [C41](#case-41) | PASS: 2 |
| S-CAP-DRAIN | FL-CAPACITY / inferred | [BitMapFreeList&#95;3/design&#95;&#95;freelist.md&#35;人类可读功能点; BitMapFreeList&#95;3/BitMapFreeList&#95;3.sv&#35;L566-L568](../../BitMapFreeList_3/design__freelist.md#%E4%BA%BA%E7%B1%BB%E5%8F%AF%E8%AF%BB%E5%8A%9F%E8%83%BD%E7%82%B9%3B%20BitMapFreeList_3%2FBitMapFreeList_3.sv%23L566-L568) | active | [C8](#case-8), [C42](#case-42) | PASS: 2 |
| S-CAP-RECOVER | FL-CAPACITY / inferred | [BitMapFreeList&#95;3/design&#95;&#95;freelist.md&#35;人类可读功能点; BitMapFreeList&#95;3/BitMapFreeList&#95;3.sv&#35;L566-L568](../../BitMapFreeList_3/design__freelist.md#%E4%BA%BA%E7%B1%BB%E5%8F%AF%E8%AF%BB%E5%8A%9F%E8%83%BD%E7%82%B9%3B%20BitMapFreeList_3%2FBitMapFreeList_3.sv%23L566-L568) | active | [C9](#case-9), [C43](#case-43) | PASS: 2 |
| S-CONGEST-MULTI | FL-CONGESTION / inferred | [BitMapFreeList&#95;3/design&#95;&#95;freelist.md&#35;人类可读功能点; BitMapFreeList&#95;3/BitMapFreeList&#95;3.sv&#35;L290-L294](../../BitMapFreeList_3/design__freelist.md#%E4%BA%BA%E7%B1%BB%E5%8F%AF%E8%AF%BB%E5%8A%9F%E8%83%BD%E7%82%B9%3B%20BitMapFreeList_3%2FBitMapFreeList_3.sv%23L290-L294) | active | [C10](#case-10), [C11](#case-11), [C44](#case-44) | PASS: 3 |
| S-IDLE-HOLD | FL-IDLE / inferred | [BitMapFreeList&#95;3/design&#95;&#95;freelist.md&#35;人类可读功能点; BitMapFreeList&#95;3/BitMapFreeList&#95;3.sv&#35;L402-L519](../../BitMapFreeList_3/design__freelist.md#%E4%BA%BA%E7%B1%BB%E5%8F%AF%E8%AF%BB%E5%8A%9F%E8%83%BD%E7%82%B9%3B%20BitMapFreeList_3%2FBitMapFreeList_3.sv%23L402-L519) | active | [C13](#case-13), [C14](#case-14), [C12](#case-12), [C15](#case-15), [C45](#case-45) | PASS: 5 |
| S-ORDER-RECLAIM | FL-ORDER / open | [BitMapFreeList&#95;3/design&#95;&#95;freelist.md&#35;微架构行为; BitMapFreeList&#95;3/BitMapFreeList&#95;3.sv&#35;L96-L112](../../BitMapFreeList_3/design__freelist.md#%E5%BE%AE%E6%9E%B6%E6%9E%84%E8%A1%8C%E4%B8%BA%3B%20BitMapFreeList_3%2FBitMapFreeList_3.sv%23L96-L112) | deferred / 文档 slot modulo 4 通道回收模型与现成 RTL 全局升序前缀选择冲突且无权威合同；关闭条件：设计负责人确认权威基线/回收顺序规则后建立独立 oracle 并补测。承接方：设计负责人/用户。影响：FL-ORDER 及依赖回收顺序的多槽补入判定。 | No matching call-phase candidates recorded | — |
| S-OVERLAP-ALLOC-FREE | FL-OVERLAP / inferred | [BitMapFreeList&#95;3/design&#95;&#95;freelist.md&#35;人类可读功能点; BitMapFreeList&#95;3/BitMapFreeList&#95;3.sv&#35;L452-L519](../../BitMapFreeList_3/design__freelist.md#%E4%BA%BA%E7%B1%BB%E5%8F%AF%E8%AF%BB%E5%8A%9F%E8%83%BD%E7%82%B9%3B%20BitMapFreeList_3%2FBitMapFreeList_3.sv%23L452-L519) | active | [C17](#case-17), [C18](#case-18), [C19](#case-19), [C20](#case-20), [C16](#case-16), [C46](#case-46) | PASS: 6 |
| S-OVERLAP-RESERVED-GUARD | FL-OVERLAP / inferred | [BitMapFreeList&#95;3/design&#95;&#95;freelist.md&#35;人类可读功能点; BitMapFreeList&#95;3/BitMapFreeList&#95;3.sv&#35;L452-L519](../../BitMapFreeList_3/design__freelist.md#%E4%BA%BA%E7%B1%BB%E5%8F%AF%E8%AF%BB%E5%8A%9F%E8%83%BD%E7%82%B9%3B%20BitMapFreeList_3%2FBitMapFreeList_3.sv%23L452-L519) | active | [C21](#case-21), [C47](#case-47) | PASS: 2 |
| S-PREFETCH-VISIBLE | FL-PREFETCH / inferred | [BitMapFreeList&#95;3/design&#95;&#95;freelist.md&#35;微架构行为; BitMapFreeList&#95;3/BitMapFreeList&#95;3.sv&#35;L59-L112](../../BitMapFreeList_3/design__freelist.md#%E5%BE%AE%E6%9E%B6%E6%9E%84%E8%A1%8C%E4%B8%BA%3B%20BitMapFreeList_3%2FBitMapFreeList_3.sv%23L59-L112) | active | [C23](#case-23), [C22](#case-22), [C24](#case-24), [C48](#case-48) | PASS: 4 |
| S-RESET-ACTIVE | FL-RESET / inferred | [BitMapFreeList&#95;3/design&#95;&#95;freelist.md&#35;合法域、观察与时序; BitMapFreeList&#95;3/BitMapFreeList&#95;3.sv&#35;L402-L414](../../BitMapFreeList_3/design__freelist.md#%E5%90%88%E6%B3%95%E5%9F%9F%E3%80%81%E8%A7%82%E5%AF%9F%E4%B8%8E%E6%97%B6%E5%BA%8F%3B%20BitMapFreeList_3%2FBitMapFreeList_3.sv%23L402-L414) | deferred / 活动/积压期间复位取消合同及最小持续拍数（候选≥3 拍）与 warm-up 未获权威确认；影响 FL-RESET 活动复位分支。关闭条件：权威复位合同确认后补定向比较。承接方：设计负责人/用户。 | No matching call-phase candidates recorded | — |
| S-RESET-INIT | FL-RESET / inferred | [BitMapFreeList&#95;3/design&#95;&#95;freelist.md&#35;合法域、观察与时序; BitMapFreeList&#95;3/BitMapFreeList&#95;3.sv&#35;L402-L414](../../BitMapFreeList_3/design__freelist.md#%E5%90%88%E6%B3%95%E5%9F%9F%E3%80%81%E8%A7%82%E5%AF%9F%E4%B8%8E%E6%97%B6%E5%BA%8F%3B%20BitMapFreeList_3%2FBitMapFreeList_3.sv%23L402-L414) | active | [C25](#case-25) | PASS: 1 |
| S-RETURN-ONE | FL-RETURN / inferred | [BitMapFreeList&#95;3/design&#95;&#95;freelist.md&#35;微架构行为; BitMapFreeList&#95;3/BitMapFreeList&#95;3.sv&#35;L96-L112](../../BitMapFreeList_3/design__freelist.md#%E5%BE%AE%E6%9E%B6%E6%9E%84%E8%A1%8C%E4%B8%BA%3B%20BitMapFreeList_3%2FBitMapFreeList_3.sv%23L96-L112) | active | [C26](#case-26), [C27](#case-27), [C49](#case-49) | PASS: 3 |
| S-WRAP-POOL | FL-WRAP / inferred | [BitMapFreeList&#95;3/design&#95;&#95;freelist.md&#35;人类可读功能点; BitMapFreeList&#95;3/BitMapFreeList&#95;3.sv&#35;L69-L95](../../BitMapFreeList_3/design__freelist.md#%E4%BA%BA%E7%B1%BB%E5%8F%AF%E8%AF%BB%E5%8A%9F%E8%83%BD%E7%82%B9%3B%20BitMapFreeList_3%2FBitMapFreeList_3.sv%23L69-L95) | active | [C28](#case-28), [C50](#case-50) | PASS: 2 |
| S-WRAP-WINDOW | FL-WRAP / inferred | [BitMapFreeList&#95;3/design&#95;&#95;freelist.md&#35;人类可读功能点; BitMapFreeList&#95;3/BitMapFreeList&#95;3.sv&#35;L69-L95](../../BitMapFreeList_3/design__freelist.md#%E4%BA%BA%E7%B1%BB%E5%8F%AF%E8%AF%BB%E5%8A%9F%E8%83%BD%E7%82%B9%3B%20BitMapFreeList_3%2FBitMapFreeList_3.sv%23L69-L95) | active | [C29](#case-29), [C51](#case-51) | PASS: 2 |

### Bug / issue records

Failed case count: 0. Current-run issue record count: 0. Independent root-cause count: not established. Each current failure needs its own CASE report.

### Detailed cases

Look up the exact nodeid in [cases.json](../results/20261225T164409Z-d965fcdf/cases.json) for full phase fields, capture text and truncation counts. Scenario tags refer to the planned contracts above. Implementation status, accepted stimulus, actual comparisons and per-UID completion are not established by this run receipt. Captured messages are not parsed into comparisons, completion or effective seed evidence. Waveform links do not prove analysis or continued file availability.

<a id="case-1"></a>

<details><summary>C1 · PASS · tests/test&#95;api&#95;contract&#95;selftest.py::test&#95;env&#95;api&#95;entry&#95;errors&#95;before&#95;edge</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 650503; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b6033801d176fa00c7bc7a84b779a3ac1755499d4e2d31e18b22b2d731aee67

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02212757896631956 | not recorded |
| call | passed | 0.003914314787834883 | not recorded |
| teardown | passed | 0.00617808080278337 | not recorded |

</details>

<a id="case-2"></a>

<details><summary>C2 · PASS · tests/test&#95;api&#95;contract&#95;selftest.py::test&#95;env&#95;phase&#95;views&#95;outstanding&#95;and&#95;finish&#95;controls</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 650503; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b6033801d176fa00c7bc7a84b779a3ac1755499d4e2d31e18b22b2d731aee67

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.008952556876465678 | not recorded |
| call | passed | 0.005868319887667894 | not recorded |
| teardown | passed | 0.006351203890517354 | not recorded |

</details>

<a id="case-3"></a>

<details><summary>C3 · PASS · tests/test&#95;api&#95;contract&#95;selftest.py::test&#95;env&#95;state&#95;dependent&#95;domain&#95;and&#95;release&#95;controls</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 650503; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b6033801d176fa00c7bc7a84b779a3ac1755499d4e2d31e18b22b2d731aee67

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.006671529961749911 | not recorded |
| call | passed | 0.007880579913035035 | not recorded |
| teardown | passed | 0.007086019031703472 | not recorded |

</details>

<a id="case-4"></a>

<details><summary>C4 · PASS · tests/test&#95;api&#95;contract&#95;selftest.py::test&#95;request&#95;shape&#95;and&#95;width&#95;controls</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00034597795456647873 | not recorded |
| call | passed | 0.0005667218938469887 | not recorded |
| teardown | passed | 0.00019081891514360905 | not recorded |

</details>

<a id="case-5"></a>

<details><summary>C5 · PASS · tests/test&#95;api&#95;functional.py::test&#95;alloc&#95;batch&#95;head&#95;slots&#95;and&#95;advance&#91;2&#93;</summary>

- selftest: false; roles: api; scenario tags: S-ALLOC-BATCH
- declared_native_seed: 650503; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b6033801d176fa00c7bc7a84b779a3ac1755499d4e2d31e18b22b2d731aee67
- Waveform: [results/20261225T164409Z-d965fcdf/waveforms/main/dut-2.fst](../results/20261225T164409Z-d965fcdf/waveforms/main/dut-2.fst); DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.007029272150248289 | not recorded |
| call | passed | 0.004460562951862812 | not recorded |
| teardown | passed | 0.008967594942077994 | not recorded |

</details>

<a id="case-6"></a>

<details><summary>C6 · PASS · tests/test&#95;api&#95;functional.py::test&#95;alloc&#95;batch&#95;head&#95;slots&#95;and&#95;advance&#91;3&#93;</summary>

- selftest: false; roles: api; scenario tags: S-ALLOC-BATCH
- declared_native_seed: 650503; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b6033801d176fa00c7bc7a84b779a3ac1755499d4e2d31e18b22b2d731aee67
- Waveform: [results/20261225T164409Z-d965fcdf/waveforms/main/dut-3.fst](../results/20261225T164409Z-d965fcdf/waveforms/main/dut-3.fst); DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.006751939887180924 | not recorded |
| call | passed | 0.004440919030457735 | not recorded |
| teardown | passed | 0.009124200092628598 | not recorded |

</details>

<a id="case-7"></a>

<details><summary>C7 · PASS · tests/test&#95;api&#95;functional.py::test&#95;alloc&#95;single&#95;head&#95;slot&#95;and&#95;advance</summary>

- selftest: false; roles: api; scenario tags: S-ALLOC-SINGLE
- declared_native_seed: 650503; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b6033801d176fa00c7bc7a84b779a3ac1755499d4e2d31e18b22b2d731aee67
- Waveform: [results/20261225T164409Z-d965fcdf/waveforms/main/dut-1.fst](../results/20261225T164409Z-d965fcdf/waveforms/main/dut-1.fst); DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.008555345004424453 | not recorded |
| call | passed | 0.005889357067644596 | not recorded |
| teardown | passed | 0.012520935852080584 | not recorded |

</details>

<a id="case-8"></a>

<details><summary>C8 · PASS · tests/test&#95;api&#95;functional.py::test&#95;cap&#95;drain&#95;prefix&#95;boundaries</summary>

- selftest: false; roles: api; scenario tags: S-CAP-DRAIN
- declared_native_seed: 650503; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b6033801d176fa00c7bc7a84b779a3ac1755499d4e2d31e18b22b2d731aee67
- Waveform: [results/20261225T164409Z-d965fcdf/waveforms/main/dut-7.fst](../results/20261225T164409Z-d965fcdf/waveforms/main/dut-7.fst); DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.007801922038197517 | not recorded |
| call | passed | 0.023172910790890455 | not recorded |
| teardown | passed | 0.012457082979381084 | not recorded |

</details>

<a id="case-9"></a>

<details><summary>C9 · PASS · tests/test&#95;api&#95;functional.py::test&#95;cap&#95;recover&#95;after&#95;exhausted</summary>

- selftest: false; roles: api; scenario tags: S-CAP-RECOVER
- declared_native_seed: 650503; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b6033801d176fa00c7bc7a84b779a3ac1755499d4e2d31e18b22b2d731aee67
- Waveform: [results/20261225T164409Z-d965fcdf/waveforms/main/dut-8.fst](../results/20261225T164409Z-d965fcdf/waveforms/main/dut-8.fst); DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.008110594004392624 | not recorded |
| call | passed | 0.01888950588181615 | not recorded |
| teardown | passed | 0.011420706985518336 | not recorded |

</details>

<a id="case-10"></a>

<details><summary>C10 · PASS · tests/test&#95;api&#95;functional.py::test&#95;congest&#95;multi&#95;release&#95;backlog&#95;set&#95;conservation</summary>

- selftest: false; roles: api; scenario tags: S-CONGEST-MULTI
- declared_native_seed: 650503; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b6033801d176fa00c7bc7a84b779a3ac1755499d4e2d31e18b22b2d731aee67
- Waveform: [results/20261225T164409Z-d965fcdf/waveforms/main/dut-11.fst](../results/20261225T164409Z-d965fcdf/waveforms/main/dut-11.fst); DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.008101088926196098 | not recorded |
| call | passed | 0.014624577946960926 | not recorded |
| teardown | passed | 0.012048318050801754 | not recorded |

</details>

<a id="case-11"></a>

<details><summary>C11 · PASS · tests/test&#95;api&#95;functional.py::test&#95;congest&#95;multi&#95;release&#95;window&#95;space&#95;backlog</summary>

- selftest: false; roles: api; scenario tags: S-CONGEST-MULTI
- declared_native_seed: 650503; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b6033801d176fa00c7bc7a84b779a3ac1755499d4e2d31e18b22b2d731aee67
- Waveform: [results/20261225T164409Z-d965fcdf/waveforms/main/dut-23.fst](../results/20261225T164409Z-d965fcdf/waveforms/main/dut-23.fst); DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.007970883045345545 | not recorded |
| call | passed | 0.01982334698550403 | not recorded |
| teardown | passed | 0.014299851842224598 | not recorded |

</details>

<a id="case-12"></a>

<details><summary>C12 · PASS · tests/test&#95;api&#95;functional.py::test&#95;idle&#95;hold&#95;exhausted</summary>

- selftest: false; roles: api; scenario tags: S-IDLE-HOLD
- declared_native_seed: 650503; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b6033801d176fa00c7bc7a84b779a3ac1755499d4e2d31e18b22b2d731aee67
- Waveform: [results/20261225T164409Z-d965fcdf/waveforms/main/dut-6.fst](../results/20261225T164409Z-d965fcdf/waveforms/main/dut-6.fst); DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.008520120056346059 | not recorded |
| call | passed | 0.01816589292138815 | not recorded |
| teardown | passed | 0.01264856499619782 | not recorded |

</details>

<a id="case-13"></a>

<details><summary>C13 · PASS · tests/test&#95;api&#95;functional.py::test&#95;idle&#95;hold&#95;full&#95;window</summary>

- selftest: false; roles: api; scenario tags: S-IDLE-HOLD
- declared_native_seed: 650503; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b6033801d176fa00c7bc7a84b779a3ac1755499d4e2d31e18b22b2d731aee67
- Waveform: [results/20261225T164409Z-d965fcdf/waveforms/main/dut-4.fst](../results/20261225T164409Z-d965fcdf/waveforms/main/dut-4.fst); DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.006785708013921976 | not recorded |
| call | passed | 0.006336075020954013 | not recorded |
| teardown | passed | 0.00934365508146584 | not recorded |

</details>

<a id="case-14"></a>

<details><summary>C14 · PASS · tests/test&#95;api&#95;functional.py::test&#95;idle&#95;hold&#95;partial&#95;no&#95;refill</summary>

- selftest: false; roles: api; scenario tags: S-IDLE-HOLD
- declared_native_seed: 650503; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b6033801d176fa00c7bc7a84b779a3ac1755499d4e2d31e18b22b2d731aee67
- Waveform: [results/20261225T164409Z-d965fcdf/waveforms/main/dut-5.fst](../results/20261225T164409Z-d965fcdf/waveforms/main/dut-5.fst); DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00680978293530643 | not recorded |
| call | passed | 0.011614918010309339 | not recorded |
| teardown | passed | 0.010381923988461494 | not recorded |

</details>

<a id="case-15"></a>

<details><summary>C15 · PASS · tests/test&#95;api&#95;functional.py::test&#95;idle&#95;hold&#95;single&#95;and&#95;two&#95;slot&#95;window</summary>

- selftest: false; roles: api; scenario tags: S-IDLE-HOLD
- declared_native_seed: 650503; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b6033801d176fa00c7bc7a84b779a3ac1755499d4e2d31e18b22b2d731aee67
- Waveform: [results/20261225T164409Z-d965fcdf/waveforms/main/dut-22.fst](../results/20261225T164409Z-d965fcdf/waveforms/main/dut-22.fst); DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.009527469053864479 | not recorded |
| call | passed | 0.02085211011581123 | not recorded |
| teardown | passed | 0.013560093939304352 | not recorded |

</details>

<a id="case-16"></a>

<details><summary>C16 · PASS · tests/test&#95;api&#95;functional.py::test&#95;overlap&#95;alloc3&#95;near&#95;full&#95;window</summary>

- selftest: false; roles: api; scenario tags: S-OVERLAP-ALLOC-FREE
- declared_native_seed: 650503; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b6033801d176fa00c7bc7a84b779a3ac1755499d4e2d31e18b22b2d731aee67
- Waveform: [results/20261225T164409Z-d965fcdf/waveforms/main/dut-24.fst](../results/20261225T164409Z-d965fcdf/waveforms/main/dut-24.fst); DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.007587757892906666 | not recorded |
| call | passed | 0.008052161894738674 | not recorded |
| teardown | passed | 0.010524725075811148 | not recorded |

</details>

<a id="case-17"></a>

<details><summary>C17 · PASS · tests/test&#95;api&#95;functional.py::test&#95;overlap&#95;alloc&#95;and&#95;release&#95;same&#95;beat&#91;1&#93;</summary>

- selftest: false; roles: api; scenario tags: S-OVERLAP-ALLOC-FREE
- declared_native_seed: 650503; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b6033801d176fa00c7bc7a84b779a3ac1755499d4e2d31e18b22b2d731aee67
- Waveform: [results/20261225T164409Z-d965fcdf/waveforms/main/dut-12.fst](../results/20261225T164409Z-d965fcdf/waveforms/main/dut-12.fst); DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00819422584027052 | not recorded |
| call | passed | 0.010279915994033217 | not recorded |
| teardown | passed | 0.11289357696659863 | not recorded |

</details>

<a id="case-18"></a>

<details><summary>C18 · PASS · tests/test&#95;api&#95;functional.py::test&#95;overlap&#95;alloc&#95;and&#95;release&#95;same&#95;beat&#91;2&#93;</summary>

- selftest: false; roles: api; scenario tags: S-OVERLAP-ALLOC-FREE
- declared_native_seed: 650503; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b6033801d176fa00c7bc7a84b779a3ac1755499d4e2d31e18b22b2d731aee67
- Waveform: [results/20261225T164409Z-d965fcdf/waveforms/main/dut-13.fst](../results/20261225T164409Z-d965fcdf/waveforms/main/dut-13.fst); DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.009650991996750236 | not recorded |
| call | passed | 0.011114893946796656 | not recorded |
| teardown | passed | 0.011114181019365788 | not recorded |

</details>

<a id="case-19"></a>

<details><summary>C19 · PASS · tests/test&#95;api&#95;functional.py::test&#95;overlap&#95;alloc&#95;and&#95;release&#95;same&#95;beat&#91;3&#93;</summary>

- selftest: false; roles: api; scenario tags: S-OVERLAP-ALLOC-FREE
- declared_native_seed: 650503; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b6033801d176fa00c7bc7a84b779a3ac1755499d4e2d31e18b22b2d731aee67
- Waveform: [results/20261225T164409Z-d965fcdf/waveforms/main/dut-14.fst](../results/20261225T164409Z-d965fcdf/waveforms/main/dut-14.fst); DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.008467657957226038 | not recorded |
| call | passed | 0.009613327914848924 | not recorded |
| teardown | passed | 0.011908649932593107 | not recorded |

</details>

<a id="case-20"></a>

<details><summary>C20 · PASS · tests/test&#95;api&#95;functional.py::test&#95;overlap&#95;alloc&#95;does&#95;not&#95;expand&#95;refill&#95;capacity</summary>

- selftest: false; roles: api; scenario tags: S-OVERLAP-ALLOC-FREE
- declared_native_seed: 650503; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b6033801d176fa00c7bc7a84b779a3ac1755499d4e2d31e18b22b2d731aee67
- Waveform: [results/20261225T164409Z-d965fcdf/waveforms/main/dut-15.fst](../results/20261225T164409Z-d965fcdf/waveforms/main/dut-15.fst); DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.008235565852373838 | not recorded |
| call | passed | 0.009702150942757726 | not recorded |
| teardown | passed | 0.010849616024643183 | not recorded |

</details>

<a id="case-21"></a>

<details><summary>C21 · PASS · tests/test&#95;api&#95;functional.py::test&#95;overlap&#95;reserved&#95;guard&#95;prevents&#95;same&#95;beat&#95;reclaim</summary>

- selftest: false; roles: api; scenario tags: S-OVERLAP-RESERVED-GUARD
- declared_native_seed: 650503; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b6033801d176fa00c7bc7a84b779a3ac1755499d4e2d31e18b22b2d731aee67
- Waveform: [results/20261225T164409Z-d965fcdf/waveforms/main/dut-16.fst](../results/20261225T164409Z-d965fcdf/waveforms/main/dut-16.fst); DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.007880992954596877 | not recorded |
| call | passed | 0.009792756987735629 | not recorded |
| teardown | passed | 0.013768867123872042 | not recorded |

</details>

<a id="case-22"></a>

<details><summary>C22 · PASS · tests/test&#95;api&#95;functional.py::test&#95;prefetch&#95;empty&#95;recovery&#95;and&#95;rank0&#95;dontcare</summary>

- selftest: false; roles: api; scenario tags: S-PREFETCH-VISIBLE
- declared_native_seed: 650503; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b6033801d176fa00c7bc7a84b779a3ac1755499d4e2d31e18b22b2d731aee67
- Waveform: [results/20261225T164409Z-d965fcdf/waveforms/main/dut-20.fst](../results/20261225T164409Z-d965fcdf/waveforms/main/dut-20.fst); DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.009732682025060058 | not recorded |
| call | passed | 0.02071446692571044 | not recorded |
| teardown | passed | 0.014896618900820613 | not recorded |

</details>

<a id="case-23"></a>

<details><summary>C23 · PASS · tests/test&#95;api&#95;functional.py::test&#95;prefetch&#95;initial&#95;full&#95;and&#95;bandwidth&#95;consumption</summary>

- selftest: false; roles: api; scenario tags: S-PREFETCH-VISIBLE
- declared_native_seed: 650503; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b6033801d176fa00c7bc7a84b779a3ac1755499d4e2d31e18b22b2d731aee67
- Waveform: [results/20261225T164409Z-d965fcdf/waveforms/main/dut-19.fst](../results/20261225T164409Z-d965fcdf/waveforms/main/dut-19.fst); DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.007065733894705772 | not recorded |
| call | passed | 0.0076787411235272884 | not recorded |
| teardown | passed | 0.011140258051455021 | not recorded |

</details>

<a id="case-24"></a>

<details><summary>C24 · PASS · tests/test&#95;api&#95;functional.py::test&#95;prefetch&#95;release&#95;waits&#95;for&#95;space</summary>

- selftest: false; roles: api; scenario tags: S-PREFETCH-VISIBLE
- declared_native_seed: 650503; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b6033801d176fa00c7bc7a84b779a3ac1755499d4e2d31e18b22b2d731aee67
- Waveform: [results/20261225T164409Z-d965fcdf/waveforms/main/dut-21.fst](../results/20261225T164409Z-d965fcdf/waveforms/main/dut-21.fst); DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.008225298020988703 | not recorded |
| call | passed | 0.011432973900809884 | not recorded |
| teardown | passed | 0.01188717782497406 | not recorded |

</details>

<a id="case-25"></a>

<details><summary>C25 · PASS · tests/test&#95;api&#95;functional.py::test&#95;reset&#95;init&#95;clears&#95;old&#95;ownership</summary>

- selftest: false; roles: api; scenario tags: S-RESET-INIT
- declared_native_seed: 650503; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b6033801d176fa00c7bc7a84b779a3ac1755499d4e2d31e18b22b2d731aee67
- Waveform: [results/20261225T164409Z-d965fcdf/waveforms/main/dut-0.fst](../results/20261225T164409Z-d965fcdf/waveforms/main/dut-0.fst); DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00987804401665926 | not recorded |
| call | passed | 0.01759112603031099 | not recorded |
| teardown | passed | 0.011034025810658932 | not recorded |

</details>

<a id="case-26"></a>

<details><summary>C26 · PASS · tests/test&#95;api&#95;functional.py::test&#95;return&#95;one&#95;next&#95;beat&#95;visible</summary>

- selftest: false; roles: api; scenario tags: S-RETURN-ONE
- declared_native_seed: 650503; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b6033801d176fa00c7bc7a84b779a3ac1755499d4e2d31e18b22b2d731aee67
- Waveform: [results/20261225T164409Z-d965fcdf/waveforms/main/dut-9.fst](../results/20261225T164409Z-d965fcdf/waveforms/main/dut-9.fst); DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.008185005048289895 | not recorded |
| call | passed | 0.015743409050628543 | not recorded |
| teardown | passed | 0.01139962486922741 | not recorded |

</details>

<a id="case-27"></a>

<details><summary>C27 · PASS · tests/test&#95;api&#95;functional.py::test&#95;return&#95;one&#95;window&#95;full&#95;waits&#95;for&#95;space</summary>

- selftest: false; roles: api; scenario tags: S-RETURN-ONE
- declared_native_seed: 650503; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b6033801d176fa00c7bc7a84b779a3ac1755499d4e2d31e18b22b2d731aee67
- Waveform: [results/20261225T164409Z-d965fcdf/waveforms/main/dut-10.fst](../results/20261225T164409Z-d965fcdf/waveforms/main/dut-10.fst); DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.008223674027249217 | not recorded |
| call | passed | 0.01164160412736237 | not recorded |
| teardown | passed | 0.011376645881682634 | not recorded |

</details>

<a id="case-28"></a>

<details><summary>C28 · PASS · tests/test&#95;api&#95;functional.py::test&#95;wrap&#95;pool&#95;two&#95;full&#95;rounds</summary>

- selftest: false; roles: api; scenario tags: S-WRAP-POOL
- declared_native_seed: 650503; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b6033801d176fa00c7bc7a84b779a3ac1755499d4e2d31e18b22b2d731aee67
- Waveform: [results/20261225T164409Z-d965fcdf/waveforms/main/dut-18.fst](../results/20261225T164409Z-d965fcdf/waveforms/main/dut-18.fst); DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.006873484002426267 | not recorded |
| call | passed | 0.031716955127194524 | not recorded |
| teardown | passed | 0.01039746101014316 | not recorded |

</details>

<a id="case-29"></a>

<details><summary>C29 · PASS · tests/test&#95;api&#95;functional.py::test&#95;wrap&#95;window&#95;multiple&#95;rounds</summary>

- selftest: false; roles: api; scenario tags: S-WRAP-WINDOW
- declared_native_seed: 650503; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b6033801d176fa00c7bc7a84b779a3ac1755499d4e2d31e18b22b2d731aee67
- Waveform: [results/20261225T164409Z-d965fcdf/waveforms/main/dut-17.fst](../results/20261225T164409Z-d965fcdf/waveforms/main/dut-17.fst); DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.009235366946086287 | not recorded |
| call | passed | 0.024185067042708397 | not recorded |
| teardown | passed | 0.009982803137972951 | not recorded |

</details>

<a id="case-30"></a>

<details><summary>C30 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;illegal&#95;input&#95;and&#95;forbidden&#95;side&#95;effect&#95;controls</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 9.865290485322475e-05 | not recorded |
| call | passed | 0.00042015896178781986 | not recorded |
| teardown | passed | 9.771715849637985e-05 | not recorded |

</details>

<a id="case-31"></a>

<details><summary>C31 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;post&#95;not&#95;completed&#95;control</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00014516711235046387 | not recorded |
| call | passed | 0.0005195790436118841 | not recorded |
| teardown | passed | 0.00015380489639937878 | not recorded |

</details>

<a id="case-32"></a>

<details><summary>C32 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;pre&#95;offer&#95;mismatch&#95;control</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.000190631952136755 | not recorded |
| call | passed | 0.0005955938249826431 | not recorded |
| teardown | passed | 0.00016279006376862526 | not recorded |

</details>

<a id="case-33"></a>

<details><summary>C33 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;structure&#95;and&#95;missing&#95;field&#95;controls</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0001092811580747366 | not recorded |
| call | passed | 0.00042487005703151226 | not recorded |
| teardown | passed | 9.884103201329708e-05 | not recorded |

</details>

<a id="case-34"></a>

<details><summary>C34 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;uninitialized&#95;and&#95;pending&#95;release&#95;finish&#95;controls</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 9.786896407604218e-05 | not recorded |
| call | passed | 0.0002056711819022894 | not recorded |
| teardown | passed | 9.421491995453835e-05 | not recorded |

</details>

<a id="case-35"></a>

<details><summary>C35 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;zero&#95;accept&#95;spurious&#95;advance&#95;control</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0001350659877061844 | not recorded |
| call | passed | 0.0004619660321623087 | not recorded |
| teardown | passed | 0.00015659979544579983 | not recorded |

</details>

<a id="case-36"></a>

<details><summary>C36 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;claim&#95;and&#95;snapshot&#95;contract&#95;controls</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 650503; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b6033801d176fa00c7bc7a84b779a3ac1755499d4e2d31e18b22b2d731aee67

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.006630965042859316 | not recorded |
| call | passed | 0.0006713250186294317 | not recorded |
| teardown | passed | 0.005343129858374596 | not recorded |

</details>

<a id="case-37"></a>

<details><summary>C37 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;cleanup&#95;on&#95;exception&#95;control</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 650503; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b6033801d176fa00c7bc7a84b779a3ac1755499d4e2d31e18b22b2d731aee67

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.005006386898458004 | not recorded |
| call | passed | 0.002658992074429989 | not recorded |
| teardown | passed | 0.10061670490540564 | not recorded |

</details>

<a id="case-38"></a>

<details><summary>C38 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;completion&#95;pending&#95;release&#95;control</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 650503; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b6033801d176fa00c7bc7a84b779a3ac1755499d4e2d31e18b22b2d731aee67

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.008400192018598318 | not recorded |
| call | passed | 0.006558513035997748 | not recorded |
| teardown | passed | 0.00758021604269743 | not recorded |

</details>

<a id="case-39"></a>

<details><summary>C39 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;legal&#95;sequence&#95;positive</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 650503; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b6033801d176fa00c7bc7a84b779a3ac1755499d4e2d31e18b22b2d731aee67

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.006418036995455623 | not recorded |
| call | passed | 0.006276434054598212 | not recorded |
| teardown | passed | 0.005776030011475086 | not recorded |

</details>

<a id="case-40"></a>

<details><summary>C40 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;alloc&#95;batch&#95;history</summary>

- selftest: false; roles: random; scenario tags: S-ALLOC-BATCH
- declared_native_seed: 650503; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b6033801d176fa00c7bc7a84b779a3ac1755499d4e2d31e18b22b2d731aee67
- Waveform: [results/20261225T164409Z-d965fcdf/waveforms/main/dut-26.fst](../results/20261225T164409Z-d965fcdf/waveforms/main/dut-26.fst); DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.006879323162138462 | not recorded |
| call | passed | 0.057415185030549765 | not recorded |
| teardown | passed | 0.011560333892703056 | not recorded |

</details>

<a id="case-41"></a>

<details><summary>C41 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;alloc&#95;single&#95;history</summary>

- selftest: false; roles: random; scenario tags: S-ALLOC-SINGLE
- declared_native_seed: 650503; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b6033801d176fa00c7bc7a84b779a3ac1755499d4e2d31e18b22b2d731aee67
- Waveform: [results/20261225T164409Z-d965fcdf/waveforms/main/dut-25.fst](../results/20261225T164409Z-d965fcdf/waveforms/main/dut-25.fst); DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.007508140988647938 | not recorded |
| call | passed | 0.06156601686961949 | not recorded |
| teardown | passed | 0.010360117070376873 | not recorded |

</details>

<a id="case-42"></a>

<details><summary>C42 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;cap&#95;drain&#95;prefix&#95;boundaries</summary>

- selftest: false; roles: random; scenario tags: S-CAP-DRAIN
- declared_native_seed: 650503; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b6033801d176fa00c7bc7a84b779a3ac1755499d4e2d31e18b22b2d731aee67
- Waveform: [results/20261225T164409Z-d965fcdf/waveforms/main/dut-28.fst](../results/20261225T164409Z-d965fcdf/waveforms/main/dut-28.fst); DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.007131638005375862 | not recorded |
| call | passed | 0.012835822999477386 | not recorded |
| teardown | passed | 0.010860953014343977 | not recorded |

</details>

<a id="case-43"></a>

<details><summary>C43 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;cap&#95;recover&#95;after&#95;exhausted</summary>

- selftest: false; roles: random; scenario tags: S-CAP-RECOVER
- declared_native_seed: 650503; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b6033801d176fa00c7bc7a84b779a3ac1755499d4e2d31e18b22b2d731aee67
- Waveform: [results/20261225T164409Z-d965fcdf/waveforms/main/dut-29.fst](../results/20261225T164409Z-d965fcdf/waveforms/main/dut-29.fst); DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.006993009010329843 | not recorded |
| call | passed | 0.03749241400510073 | not recorded |
| teardown | passed | 0.010140579892322421 | not recorded |

</details>

<a id="case-44"></a>

<details><summary>C44 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;congest&#95;multi&#95;backlog</summary>

- selftest: false; roles: random; scenario tags: S-CONGEST-MULTI
- declared_native_seed: 650503; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b6033801d176fa00c7bc7a84b779a3ac1755499d4e2d31e18b22b2d731aee67
- Waveform: [results/20261225T164409Z-d965fcdf/waveforms/main/dut-31.fst](../results/20261225T164409Z-d965fcdf/waveforms/main/dut-31.fst); DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0071620510425418615 | not recorded |
| call | passed | 0.03950219904072583 | not recorded |
| teardown | passed | 0.01020975993014872 | not recorded |

</details>

<a id="case-45"></a>

<details><summary>C45 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;idle&#95;hold&#95;prestates</summary>

- selftest: false; roles: random; scenario tags: S-IDLE-HOLD
- declared_native_seed: 650503; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b6033801d176fa00c7bc7a84b779a3ac1755499d4e2d31e18b22b2d731aee67
- Waveform: [results/20261225T164409Z-d965fcdf/waveforms/main/dut-27.fst](../results/20261225T164409Z-d965fcdf/waveforms/main/dut-27.fst); DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.006898834137246013 | not recorded |
| call | passed | 0.022121349116787314 | not recorded |
| teardown | passed | 0.011157823028042912 | not recorded |

</details>

<a id="case-46"></a>

<details><summary>C46 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;overlap&#95;alloc&#95;and&#95;release</summary>

- selftest: false; roles: random; scenario tags: S-OVERLAP-ALLOC-FREE
- declared_native_seed: 650503; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b6033801d176fa00c7bc7a84b779a3ac1755499d4e2d31e18b22b2d731aee67
- Waveform: [results/20261225T164409Z-d965fcdf/waveforms/main/dut-32.fst](../results/20261225T164409Z-d965fcdf/waveforms/main/dut-32.fst); DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.006975115975365043 | not recorded |
| call | passed | 0.04144344083033502 | not recorded |
| teardown | passed | 0.011135566048324108 | not recorded |

</details>

<a id="case-47"></a>

<details><summary>C47 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;overlap&#95;reserved&#95;guard</summary>

- selftest: false; roles: random; scenario tags: S-OVERLAP-RESERVED-GUARD
- declared_native_seed: 650503; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b6033801d176fa00c7bc7a84b779a3ac1755499d4e2d31e18b22b2d731aee67
- Waveform: [results/20261225T164409Z-d965fcdf/waveforms/main/dut-33.fst](../results/20261225T164409Z-d965fcdf/waveforms/main/dut-33.fst); DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.007028931053355336 | not recorded |
| call | passed | 0.039029827108606696 | not recorded |
| teardown | passed | 0.010321668116375804 | not recorded |

</details>

<a id="case-48"></a>

<details><summary>C48 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;prefetch&#95;visibility</summary>

- selftest: false; roles: random; scenario tags: S-PREFETCH-VISIBLE
- declared_native_seed: 650503; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b6033801d176fa00c7bc7a84b779a3ac1755499d4e2d31e18b22b2d731aee67
- Waveform: [results/20261225T164409Z-d965fcdf/waveforms/main/dut-36.fst](../results/20261225T164409Z-d965fcdf/waveforms/main/dut-36.fst); DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0071899001486599445 | not recorded |
| call | passed | 0.07064152788370848 | not recorded |
| teardown | passed | 0.011235043173655868 | not recorded |

</details>

<a id="case-49"></a>

<details><summary>C49 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;return&#95;one&#95;visibility</summary>

- selftest: false; roles: random; scenario tags: S-RETURN-ONE
- declared_native_seed: 650503; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b6033801d176fa00c7bc7a84b779a3ac1755499d4e2d31e18b22b2d731aee67
- Waveform: [results/20261225T164409Z-d965fcdf/waveforms/main/dut-30.fst](../results/20261225T164409Z-d965fcdf/waveforms/main/dut-30.fst); DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.007123501971364021 | not recorded |
| call | passed | 0.03850142005831003 | not recorded |
| teardown | passed | 0.010100984945893288 | not recorded |

</details>

<a id="case-50"></a>

<details><summary>C50 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;wrap&#95;pool&#95;two&#95;full&#95;rounds</summary>

- selftest: false; roles: random; scenario tags: S-WRAP-POOL
- declared_native_seed: 650503; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b6033801d176fa00c7bc7a84b779a3ac1755499d4e2d31e18b22b2d731aee67
- Waveform: [results/20261225T164409Z-d965fcdf/waveforms/main/dut-35.fst](../results/20261225T164409Z-d965fcdf/waveforms/main/dut-35.fst); DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.007171862060204148 | not recorded |
| call | passed | 0.05019994406029582 | not recorded |
| teardown | passed | 0.011565486900508404 | not recorded |

</details>

<a id="case-51"></a>

<details><summary>C51 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;wrap&#95;window&#95;cycles</summary>

- selftest: false; roles: random; scenario tags: S-WRAP-WINDOW
- declared_native_seed: 650503; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b6033801d176fa00c7bc7a84b779a3ac1755499d4e2d31e18b22b2d731aee67
- Waveform: [results/20261225T164409Z-d965fcdf/waveforms/main/dut-34.fst](../results/20261225T164409Z-d965fcdf/waveforms/main/dut-34.fst); DUT: class: DUTBitMapFreeList&#95;3; source: /home/piyan/XS/workspace/output/task-000025/workspace/ut&#95;project/dut/BitMapFreeList&#95;3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00703829200938344 | not recorded |
| call | passed | 0.07098472397774458 | not recorded |
| teardown | passed | 0.01105843111872673 | not recorded |

</details>

### Run provenance and original artifacts

- Recorded runtime: python: /home/piyan/.venvs/ucagent/bin/python; toffee&#95;module: /home/piyan/.venvs/ucagent/lib/python3.12/site-packages/toffee/&#95;&#95;init&#95;&#95;.py; toffee&#95;version: 2.4.1; xcomm&#95;version: 2.1.0
- Recorded selection: keyword: ; markers: ; targets: tests
- Recorded exit code: 0 (not a hardware verdict)
- Source-map identity: files: 48; sha256: e95327b3a72c611f0c908d6925b25c8af6874e64a5418697b7523b13746259a3
- Receipt signature: 8894cda992f625e9addb5a7b18ffc08f5b2d31e09eb3bc22f8c2f91069e22a38

The receipt and manifest retain source hashes and build identities. Equal requested or declared seeds do not establish identical native stimulus across versions.

- [results/20261225T164409Z-d965fcdf/cases.json](../results/20261225T164409Z-d965fcdf/cases.json)
- [results/20261225T164409Z-d965fcdf/junit.xml](../results/20261225T164409Z-d965fcdf/junit.xml)
- [results/20261225T164409Z-d965fcdf/manifest.json](../results/20261225T164409Z-d965fcdf/manifest.json)
- [results/20261225T164409Z-d965fcdf/receipt.json](../results/20261225T164409Z-d965fcdf/receipt.json)
- [results/20261225T164409Z-d965fcdf/stderr.log](../results/20261225T164409Z-d965fcdf/stderr.log)
- [results/20261225T164409Z-d965fcdf/stdout.log](../results/20261225T164409Z-d965fcdf/stdout.log)

<!-- toffee-ut-summary:end -->
