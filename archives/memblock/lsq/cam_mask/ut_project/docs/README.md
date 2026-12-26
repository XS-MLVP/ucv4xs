
# Verification report

## 当前结论与范围

本轮以当前有效签名完整全量 [results/20261225T164645Z-a0d0df94](../results/20261225T164645Z-a0d0df94)（requested seed `829034`，native build `ccd92bb738cd6739bc61fc3aded11b668c3a11514760d796f38e08cb61adecdb`）执行 LqMaskModule 的 20 个真实 native DUT 节点（13 个功能用例 + 7 个环境自检）：20 PASS，0 FAIL / 0 ERROR / 0 UNCERTAIN。13 个功能用例覆盖全部 21 个 active 场景；每例经独立 `SlotModel` / `OR-MATCH-FN` 在 pre/post 稳定窗口比较两查询口完整 2×56 位结果，并在结束前调用 `_finish` 排空（要求 `outstanding_writes=0`）。本轮无失败节点，`docs/bugs` 仅有 `issue_template.md`，没有 `open`/`closed` 子目录或本轮 CASE 报告（current-run issue record count 0）。设施自检 7 项全部通过。

## 覆盖状态

原生覆盖 required=true，已从当前全量采集并完成逐点审阅：line 296/298（raw 99.33%，阈值 99% 达标；2 个零点为 `LqMaskModule_top.sv:269-270` 的 wrapper DPI `$finish` 钩子，已 justified）、branch 116/116（100%）、toggle 1761/1761（100%），审阅记录见 [stage-evidence](reviews/LqMaskModule-stage-evidence.md)。功能覆盖已采集且目标达标：当前全量 `functional_groups=10`、`coverage_complete=true`，`functional-coverage.json` 记录 10 组全部覆盖（write_route/timing_edges/timing_pipeline/hold_gating/match_set/match_slots/port_independence/byte_bits/byte_classes/slot_reuse）。覆盖产物与逐例节点见下方生成摘要区、[cases.json](../results/20261225T164645Z-a0d0df94/cases.json) 与 [manifest.json](../results/20261225T164645Z-a0d0df94/manifest.json)。

## 已知 gap、遗留问题与证据边界

- M-INIT / C-INIT 与场景 I-UNWRITTEN-QUERY 保持 open/deferred：设计无 reset，derive 模式缺少设计 owner 对未写槽位初值/屏蔽语义的独立确认；验证侧以 `None` 屏蔽未写槽位且不计入通过。
- X-SAME-ADDR-MULTI、X-OOB-WADDR、X-DELETED-PORTS 保持 out-of-domain，不作为合法输入或 PASS 依据。
- M-WRITE、M-TIMING、M-HOLD、M-MATCH、M-PORTS、M-BYTES、M-REUSE 仍为 inferred（derive 模式无 design owner 独立确认文档）；加上 M-INIT，整体交付状态保持 INCOMPLETE，不等同于硬件验收通过。
- 静态候选 6 项：S-TIMING-1、S-WRITE-1、S-HOLD-1 为 ruled-out；S-CONFLICT-1、S-OOB-1 为 out-of-domain；S-INIT-1 为 unconfirmed；详见 [static-review](reviews/LqMaskModule-static-review.md)。
- 随机验证仅覆盖 requested/declared seed `829034` 的固定 32 拍合法随机历史（R-RANDOM），不宣称随机空间穷举。
- 波形证据边界：当前功能用例的 `cases.json` 记录 `Native DUT produced no waveform`；本轮无失败节点与 rtl 归因，未使用波形窗口证据。后续若出现失败，需先修复波形采集并同轮复核后再按 `guide_doc/ut_waveform.md` 归因。

## 下一步

需要设计 owner 提供 M-WRITE/M-TIMING/M-HOLD/M-MATCH/M-PORTS/M-BYTES/M-REUSE 的独立确认以及 M-INIT/C-INIT 未写槽位初值/屏蔽语义，随后补 I-UNWRITTEN-QUERY 定向场景并重新验收；如需扩大随机空间，应以可复现 seed 补测并重新核对覆盖。完整生成摘要见下方 ToffeeUT result 区块，手工核对依据见 [stage-evidence](reviews/LqMaskModule-stage-evidence.md)。

<!-- toffee-ut-summary:start -->

## ToffeeUT result

**Delivery status: INCOMPLETE**

- Run: [results/20261225T164645Z-a0d0df94](../results/20261225T164645Z-a0d0df94)
- Full selection: true; requested seed: 829034
- Full machine evidence: [delivery-summary.json](delivery-summary.json)

Counts are exact pytest nodeids. Non-selftest means functional-candidate selection, not proof of implementation or checking. Exit code 0 and coverage hits are not hardware PASS.

| Case population | Total | Raw outcomes |
|---|---:|---|
| all | 20 | PASS: 20 |
| functional | 13 | PASS: 13 |
| selftest | 7 | PASS: 7 |

### Scope and evidence gaps

- Unconfirmed requirements: M-WRITE, M-TIMING, M-HOLD, M-MATCH, M-PORTS, M-BYTES, M-REUSE, M-INIT
- Scope exclusions: I-UNWRITTEN-QUERY, X-SAME-ADDR-MULTI, X-OOB-WADDR, X-DELETED-PORTS, static:S-CONFLICT-1, static:S-OOB-1, static:S-INIT-1
- Static candidates: id: S-TIMING-1; source: LqMaskModule/LqMaskModule.sv; status: ruled-out, id: S-WRITE-1; source: LqMaskModule/LqMaskModule.sv; status: ruled-out, id: S-HOLD-1; source: LqMaskModule/LqMaskModule.sv; status: ruled-out, id: S-CONFLICT-1; source: LqMaskModule/LoadQueueData.scala; status: out-of-domain, id: S-OOB-1; source: LqMaskModule/LqMaskModule.sv; status: out-of-domain, id: S-INIT-1; source: LqMaskModule/LqMaskModule.sv; status: unconfirmed

Functional coverage target met: true. Native coverage required: true; review state: complete.

| Native metric | Collection | Hit / found | Zero points | Raw | Effective | Justified | Optional gaps | Target |
|---|---|---:|---:|---:|---:|---:|---:|---|
| line | collected | 296 / 298 | 2 | 99.33% | 100.00% | 2 | 0 | 99% (met) |
| branch | collected | 116 / 116 | 0 | 100.00% | 100.00% | 0 | 0 | 99% (met) |
| toggle | collected | 1761 / 1761 | 0 | 100.00% | 100.00% | 0 | 0 | 90% (met) |

Coverage artifacts: [/home/piyan/XS/workspace/output/task-000028/workspace/ut&#95;project/results/20261225T164645Z-a0d0df94/functional-coverage.json](../results/20261225T164645Z-a0d0df94/functional-coverage.json); [/home/piyan/XS/workspace/output/task-000028/workspace/ut&#95;project/results/20261225T164645Z-a0d0df94/coverage.html](../results/20261225T164645Z-a0d0df94/coverage.html); [/home/piyan/XS/workspace/output/task-000028/workspace/ut&#95;project/results/20261225T164645Z-a0d0df94/native/ccd92bb738cd6739bc61fc3aded11b668c3a11514760d796f38e08cb61adecdb/coverage.dat](../results/20261225T164645Z-a0d0df94/native/ccd92bb738cd6739bc61fc3aded11b668c3a11514760d796f38e08cb61adecdb/coverage.dat)

### Scenario-to-case traceability

Each row is a planned contract. Matches are non-selftest cases with a tagged, passed/failed call phase, not proof of native execution or field checking. Raw outcomes are not requirement verdicts; rows can share nodeids.

Maintained contracts: [design](spec/design/LqMaskModule.md); [verification](spec/verification/LqMaskModule.md); [manual reviews](reviews).

| Scenario | Requirement / basis | Source | Scope / reason | Call-phase cases | Raw outcomes |
|---|---|---|---|---|---|
| B-MULTI-SLOT | M-BYTES / inferred | [LqMaskModule/LoadQueueData.scala&#35;223, LqMaskModule/design&#95;&#95;cam.md&#35;人类可读功能点与用例义务, LqMaskModule/LoadQueueRAW.scala&#35;106, LqMaskModule/LoadQueueRAW.scala&#35;163](../../LqMaskModule/LoadQueueData.scala#223%2C%20LqMaskModule%2Fdesign__cam.md%23%E4%BA%BA%E7%B1%BB%E5%8F%AF%E8%AF%BB%E5%8A%9F%E8%83%BD%E7%82%B9%E4%B8%8E%E7%94%A8%E4%BE%8B%E4%B9%89%E5%8A%A1%2C%20LqMaskModule%2FLoadQueueRAW.scala%23106%2C%20LqMaskModule%2FLoadQueueRAW.scala%23163) | active | [C4](#case-4) | PASS: 1 |
| B-SINGLE-BIT-SWEEP | M-BYTES / inferred | [LqMaskModule/LoadQueueData.scala&#35;223, LqMaskModule/design&#95;&#95;cam.md&#35;人类可读功能点与用例义务, LqMaskModule/LoadQueueRAW.scala&#35;106, LqMaskModule/LoadQueueRAW.scala&#35;163](../../LqMaskModule/LoadQueueData.scala#223%2C%20LqMaskModule%2Fdesign__cam.md%23%E4%BA%BA%E7%B1%BB%E5%8F%AF%E8%AF%BB%E5%8A%9F%E8%83%BD%E7%82%B9%E4%B8%8E%E7%94%A8%E4%BE%8B%E4%B9%89%E5%8A%A1%2C%20LqMaskModule%2FLoadQueueRAW.scala%23106%2C%20LqMaskModule%2FLoadQueueRAW.scala%23163) | active | [C3](#case-3) | PASS: 1 |
| B-ZERO-DISJOINT | M-BYTES / inferred | [LqMaskModule/LoadQueueData.scala&#35;223, LqMaskModule/design&#95;&#95;cam.md&#35;人类可读功能点与用例义务, LqMaskModule/LoadQueueRAW.scala&#35;106, LqMaskModule/LoadQueueRAW.scala&#35;163](../../LqMaskModule/LoadQueueData.scala#223%2C%20LqMaskModule%2Fdesign__cam.md%23%E4%BA%BA%E7%B1%BB%E5%8F%AF%E8%AF%BB%E5%8A%9F%E8%83%BD%E7%82%B9%E4%B8%8E%E7%94%A8%E4%BE%8B%E4%B9%89%E5%8A%A1%2C%20LqMaskModule%2FLoadQueueRAW.scala%23106%2C%20LqMaskModule%2FLoadQueueRAW.scala%23163) | active | [C4](#case-4) | PASS: 1 |
| H-IDLE-POISON | M-HOLD / inferred | [LqMaskModule/design&#95;&#95;cam.md&#35;合法域、未知值与采样, LqMaskModule/LoadQueueRAW.scala&#35;137-163, LqMaskModule/LqMaskModule.sv&#35;997-1404](../../LqMaskModule/design__cam.md#%E5%90%88%E6%B3%95%E5%9F%9F%E3%80%81%E6%9C%AA%E7%9F%A5%E5%80%BC%E4%B8%8E%E9%87%87%E6%A0%B7%2C%20LqMaskModule%2FLoadQueueRAW.scala%23137-163%2C%20LqMaskModule%2FLqMaskModule.sv%23997-1404) | active | [C6](#case-6) | PASS: 1 |
| H-MIXED-POISON | M-HOLD / inferred | [LqMaskModule/design&#95;&#95;cam.md&#35;合法域、未知值与采样, LqMaskModule/LoadQueueRAW.scala&#35;137-163, LqMaskModule/LqMaskModule.sv&#35;997-1404](../../LqMaskModule/design__cam.md#%E5%90%88%E6%B3%95%E5%9F%9F%E3%80%81%E6%9C%AA%E7%9F%A5%E5%80%BC%E4%B8%8E%E9%87%87%E6%A0%B7%2C%20LqMaskModule%2FLoadQueueRAW.scala%23137-163%2C%20LqMaskModule%2FLqMaskModule.sv%23997-1404) | active | [C6](#case-6) | PASS: 1 |
| I-UNWRITTEN-QUERY | M-INIT / open | [LqMaskModule/design&#95;&#95;cam.md&#35;合法域、未知值与采样, LqMaskModule/LqMaskModule.sv&#35;46-171, LqMaskModule/LqMaskModule.sv&#35;922-996](../../LqMaskModule/design__cam.md#%E5%90%88%E6%B3%95%E5%9F%9F%E3%80%81%E6%9C%AA%E7%9F%A5%E5%80%BC%E4%B8%8E%E9%87%87%E6%A0%B7%2C%20LqMaskModule%2FLqMaskModule.sv%2346-171%2C%20LqMaskModule%2FLqMaskModule.sv%23922-996) | deferred / 设计 owner 未确认无 reset 槽位初值语义与父块过滤假设；derive 模式无独立输入文档；关闭条件为获得 owner 确认后补定向场景。 | No matching call-phase candidates recorded | — |
| M-EMPTY-SINGLE-MULTI | M-MATCH / inferred | [LqMaskModule/LoadQueueData.scala&#35;220-225, LqMaskModule/LqMaskModule.sv&#35;1405-1516, LqMaskModule/LoadQueueRAW.scala&#35;305-316](../../LqMaskModule/LoadQueueData.scala#220-225%2C%20LqMaskModule%2FLqMaskModule.sv%231405-1516%2C%20LqMaskModule%2FLoadQueueRAW.scala%23305-316) | active | [C7](#case-7) | PASS: 1 |
| M-FULL-POOL | M-MATCH / inferred | [LqMaskModule/LoadQueueData.scala&#35;220-225, LqMaskModule/LqMaskModule.sv&#35;1405-1516, LqMaskModule/LoadQueueRAW.scala&#35;305-316](../../LqMaskModule/LoadQueueData.scala#220-225%2C%20LqMaskModule%2FLqMaskModule.sv%231405-1516%2C%20LqMaskModule%2FLoadQueueRAW.scala%23305-316) | active | [C7](#case-7) | PASS: 1 |
| M-NO-FILTER | M-MATCH / inferred | [LqMaskModule/LoadQueueData.scala&#35;220-225, LqMaskModule/LqMaskModule.sv&#35;1405-1516, LqMaskModule/LoadQueueRAW.scala&#35;305-316](../../LqMaskModule/LoadQueueData.scala#220-225%2C%20LqMaskModule%2FLqMaskModule.sv%231405-1516%2C%20LqMaskModule%2FLoadQueueRAW.scala%23305-316) | active | [C7](#case-7) | PASS: 1 |
| P-QUERY-CROSS | M-PORTS / inferred | [LqMaskModule/LoadQueueRAW.scala&#35;105-113, LqMaskModule/LoadQueueRAW.scala&#35;305-316, LqMaskModule/LoadQueueData.scala&#35;46-59](../../LqMaskModule/LoadQueueRAW.scala#105-113%2C%20LqMaskModule%2FLoadQueueRAW.scala%23305-316%2C%20LqMaskModule%2FLoadQueueData.scala%2346-59) | active | [C10](#case-10) | PASS: 1 |
| P-QUERY-INDEP | M-PORTS / inferred | [LqMaskModule/LoadQueueRAW.scala&#35;105-113, LqMaskModule/LoadQueueRAW.scala&#35;305-316, LqMaskModule/LoadQueueData.scala&#35;46-59](../../LqMaskModule/LoadQueueRAW.scala#105-113%2C%20LqMaskModule%2FLoadQueueRAW.scala%23305-316%2C%20LqMaskModule%2FLoadQueueData.scala%2346-59) | active | [C10](#case-10) | PASS: 1 |
| P-WRITE-ALL | M-PORTS / inferred | [LqMaskModule/LoadQueueRAW.scala&#35;105-113, LqMaskModule/LoadQueueRAW.scala&#35;305-316, LqMaskModule/LoadQueueData.scala&#35;46-59](../../LqMaskModule/LoadQueueRAW.scala#105-113%2C%20LqMaskModule%2FLoadQueueRAW.scala%23305-316%2C%20LqMaskModule%2FLoadQueueData.scala%2346-59) | active | [C1](#case-1) | PASS: 1 |
| R-CONCURRENT-PORTS | M-REUSE / inferred | [LqMaskModule/design&#95;&#95;cam.md&#35;人类可读功能点与用例义务, LqMaskModule/LoadQueueData.scala&#35;110-125, LqMaskModule/LoadQueueData.scala&#35;93-98](../../LqMaskModule/design__cam.md#%E4%BA%BA%E7%B1%BB%E5%8F%AF%E8%AF%BB%E5%8A%9F%E8%83%BD%E7%82%B9%E4%B8%8E%E7%94%A8%E4%BE%8B%E4%B9%89%E5%8A%A1%2C%20LqMaskModule%2FLoadQueueData.scala%23110-125%2C%20LqMaskModule%2FLoadQueueData.scala%2393-98) | active | [C12](#case-12) | PASS: 1 |
| R-CROSS-BANK | M-REUSE / inferred | [LqMaskModule/design&#95;&#95;cam.md&#35;人类可读功能点与用例义务, LqMaskModule/LoadQueueData.scala&#35;110-125, LqMaskModule/LoadQueueData.scala&#35;93-98](../../LqMaskModule/design__cam.md#%E4%BA%BA%E7%B1%BB%E5%8F%AF%E8%AF%BB%E5%8A%9F%E8%83%BD%E7%82%B9%E4%B8%8E%E7%94%A8%E4%BE%8B%E4%B9%89%E5%8A%A1%2C%20LqMaskModule%2FLoadQueueData.scala%23110-125%2C%20LqMaskModule%2FLoadQueueData.scala%2393-98) | active | [C11](#case-11) | PASS: 1 |
| R-RANDOM | M-REUSE / inferred | [LqMaskModule/design&#95;&#95;cam.md&#35;人类可读功能点与用例义务, LqMaskModule/LoadQueueData.scala&#35;110-125, LqMaskModule/LoadQueueData.scala&#35;93-98](../../LqMaskModule/design__cam.md#%E4%BA%BA%E7%B1%BB%E5%8F%AF%E8%AF%BB%E5%8A%9F%E8%83%BD%E7%82%B9%E4%B8%8E%E7%94%A8%E4%BE%8B%E4%B9%89%E5%8A%A1%2C%20LqMaskModule%2FLoadQueueData.scala%23110-125%2C%20LqMaskModule%2FLoadQueueData.scala%2393-98) | active | [C5](#case-5) | PASS: 1 |
| R-SAME-SLOT-CONSEC | M-REUSE / inferred | [LqMaskModule/design&#95;&#95;cam.md&#35;人类可读功能点与用例义务, LqMaskModule/LoadQueueData.scala&#35;110-125, LqMaskModule/LoadQueueData.scala&#35;93-98](../../LqMaskModule/design__cam.md#%E4%BA%BA%E7%B1%BB%E5%8F%AF%E8%AF%BB%E5%8A%9F%E8%83%BD%E7%82%B9%E4%B8%8E%E7%94%A8%E4%BE%8B%E4%B9%89%E5%8A%A1%2C%20LqMaskModule%2FLoadQueueData.scala%23110-125%2C%20LqMaskModule%2FLoadQueueData.scala%2393-98) | active | [C12](#case-12) | PASS: 1 |
| T-EDGE-PAIR | M-TIMING / inferred | [LqMaskModule/LoadQueueData.scala&#35;93-118, LqMaskModule/LqMaskModule.sv&#35;640-921, LqMaskModule/DelayNWithValid&#95;113.sv&#35;46-57, LqMaskModule/DelayNWithValid&#95;62.sv&#35;46-57, LqMaskModule/DelayN&#95;8.sv&#35;46-54, LqMaskModule/design&#95;&#95;cam.md&#35;合法域、未知值与采样](../../LqMaskModule/LoadQueueData.scala#93-118%2C%20LqMaskModule%2FLqMaskModule.sv%23640-921%2C%20LqMaskModule%2FDelayNWithValid_113.sv%2346-57%2C%20LqMaskModule%2FDelayNWithValid_62.sv%2346-57%2C%20LqMaskModule%2FDelayN_8.sv%2346-54%2C%20LqMaskModule%2Fdesign__cam.md%23%E5%90%88%E6%B3%95%E5%9F%9F%E3%80%81%E6%9C%AA%E7%9F%A5%E5%80%BC%E4%B8%8E%E9%87%87%E6%A0%B7) | active | [C13](#case-13) | PASS: 1 |
| T-PIPE-DRAIN | M-TIMING / inferred | [LqMaskModule/LoadQueueData.scala&#35;93-118, LqMaskModule/LqMaskModule.sv&#35;640-921, LqMaskModule/DelayNWithValid&#95;113.sv&#35;46-57, LqMaskModule/DelayNWithValid&#95;62.sv&#35;46-57, LqMaskModule/DelayN&#95;8.sv&#35;46-54, LqMaskModule/design&#95;&#95;cam.md&#35;合法域、未知值与采样](../../LqMaskModule/LoadQueueData.scala#93-118%2C%20LqMaskModule%2FLqMaskModule.sv%23640-921%2C%20LqMaskModule%2FDelayNWithValid_113.sv%2346-57%2C%20LqMaskModule%2FDelayNWithValid_62.sv%2346-57%2C%20LqMaskModule%2FDelayN_8.sv%2346-54%2C%20LqMaskModule%2Fdesign__cam.md%23%E5%90%88%E6%B3%95%E5%9F%9F%E3%80%81%E6%9C%AA%E7%9F%A5%E5%80%BC%E4%B8%8E%E9%87%87%E6%A0%B7) | active | [C9](#case-9) | PASS: 1 |
| T-QUERY-COMBO | M-TIMING / inferred | [LqMaskModule/LoadQueueData.scala&#35;93-118, LqMaskModule/LqMaskModule.sv&#35;640-921, LqMaskModule/DelayNWithValid&#95;113.sv&#35;46-57, LqMaskModule/DelayNWithValid&#95;62.sv&#35;46-57, LqMaskModule/DelayN&#95;8.sv&#35;46-54, LqMaskModule/design&#95;&#95;cam.md&#35;合法域、未知值与采样](../../LqMaskModule/LoadQueueData.scala#93-118%2C%20LqMaskModule%2FLqMaskModule.sv%23640-921%2C%20LqMaskModule%2FDelayNWithValid_113.sv%2346-57%2C%20LqMaskModule%2FDelayNWithValid_62.sv%2346-57%2C%20LqMaskModule%2FDelayN_8.sv%2346-54%2C%20LqMaskModule%2Fdesign__cam.md%23%E5%90%88%E6%B3%95%E5%9F%9F%E3%80%81%E6%9C%AA%E7%9F%A5%E5%80%BC%E4%B8%8E%E9%87%87%E6%A0%B7) | active | [C13](#case-13) | PASS: 1 |
| W-BANK-MULTI | M-WRITE / inferred | [LqMaskModule/LoadQueueData.scala&#35;71-125, LqMaskModule/LqMaskModule.sv&#35;301-303, LqMaskModule/LqMaskModule.sv&#35;640-921, LqMaskModule/design&#95;&#95;cam.md&#35;合法域、未知值与采样](../../LqMaskModule/LoadQueueData.scala#71-125%2C%20LqMaskModule%2FLqMaskModule.sv%23301-303%2C%20LqMaskModule%2FLqMaskModule.sv%23640-921%2C%20LqMaskModule%2Fdesign__cam.md%23%E5%90%88%E6%B3%95%E5%9F%9F%E3%80%81%E6%9C%AA%E7%9F%A5%E5%80%BC%E4%B8%8E%E9%87%87%E6%A0%B7) | active | [C2](#case-2) | PASS: 1 |
| W-BOUNDARY-ALIAS | M-WRITE / inferred | [LqMaskModule/LoadQueueData.scala&#35;71-125, LqMaskModule/LqMaskModule.sv&#35;301-303, LqMaskModule/LqMaskModule.sv&#35;640-921, LqMaskModule/design&#95;&#95;cam.md&#35;合法域、未知值与采样](../../LqMaskModule/LoadQueueData.scala#71-125%2C%20LqMaskModule%2FLqMaskModule.sv%23301-303%2C%20LqMaskModule%2FLqMaskModule.sv%23640-921%2C%20LqMaskModule%2Fdesign__cam.md%23%E5%90%88%E6%B3%95%E5%9F%9F%E3%80%81%E6%9C%AA%E7%9F%A5%E5%80%BC%E4%B8%8E%E9%87%87%E6%A0%B7) | active | [C2](#case-2) | PASS: 1 |
| W-SINGLE-ALL | M-WRITE / inferred | [LqMaskModule/LoadQueueData.scala&#35;71-125, LqMaskModule/LqMaskModule.sv&#35;301-303, LqMaskModule/LqMaskModule.sv&#35;640-921, LqMaskModule/design&#95;&#95;cam.md&#35;合法域、未知值与采样](../../LqMaskModule/LoadQueueData.scala#71-125%2C%20LqMaskModule%2FLqMaskModule.sv%23301-303%2C%20LqMaskModule%2FLqMaskModule.sv%23640-921%2C%20LqMaskModule%2Fdesign__cam.md%23%E5%90%88%E6%B3%95%E5%9F%9F%E3%80%81%E6%9C%AA%E7%9F%A5%E5%80%BC%E4%B8%8E%E9%87%87%E6%A0%B7) | active | [C8](#case-8), [C1](#case-1) | PASS: 2 |
| X-DELETED-PORTS | M-PORTS / inferred | [LqMaskModule/LoadQueueRAW.scala&#35;105-113, LqMaskModule/LoadQueueRAW.scala&#35;305-316, LqMaskModule/LoadQueueData.scala&#35;46-59](../../LqMaskModule/LoadQueueRAW.scala#105-113%2C%20LqMaskModule%2FLoadQueueRAW.scala%23305-316%2C%20LqMaskModule%2FLoadQueueData.scala%2346-59) | out-of-domain / 源码 IO 已被生成优化移除且父块未使用，不声明同步读、release 或 reset 功能已验证。 | No matching call-phase candidates recorded | — |
| X-OOB-WADDR | M-WRITE / inferred | [LqMaskModule/LoadQueueData.scala&#35;71-125, LqMaskModule/LqMaskModule.sv&#35;301-303, LqMaskModule/LqMaskModule.sv&#35;640-921, LqMaskModule/design&#95;&#95;cam.md&#35;合法域、未知值与采样](../../LqMaskModule/LoadQueueData.scala#71-125%2C%20LqMaskModule%2FLqMaskModule.sv%23301-303%2C%20LqMaskModule%2FLqMaskModule.sv%23640-921%2C%20LqMaskModule%2Fdesign__cam.md%23%E5%90%88%E6%B3%95%E5%9F%9F%E3%80%81%E6%9C%AA%E7%9F%A5%E5%80%BC%E4%B8%8E%E9%87%87%E6%A0%B7) | out-of-domain / 越界写超出父块可达合法域且未被源码要求定义；不提升为功能要求。 | No matching call-phase candidates recorded | — |
| X-SAME-ADDR-MULTI | M-WRITE / inferred | [LqMaskModule/LoadQueueData.scala&#35;71-125, LqMaskModule/LqMaskModule.sv&#35;301-303, LqMaskModule/LqMaskModule.sv&#35;640-921, LqMaskModule/design&#95;&#95;cam.md&#35;合法域、未知值与采样](../../LqMaskModule/LoadQueueData.scala#71-125%2C%20LqMaskModule%2FLqMaskModule.sv%23301-303%2C%20LqMaskModule%2FLqMaskModule.sv%23640-921%2C%20LqMaskModule%2Fdesign__cam.md%23%E5%90%88%E6%B3%95%E5%9F%9F%E3%80%81%E6%9C%AA%E7%9F%A5%E5%80%BC%E4%B8%8E%E9%87%87%E6%A0%B7) | out-of-domain / 同拍同地址多写为源码明确禁止的非法输入；实现按位或合并结果不作为功能要求或 PASS 依据。 | No matching call-phase candidates recorded | — |

### Bug / issue records

Failed case count: 0. Current-run issue record count: 0. Independent root-cause count: not established. Each current failure needs its own CASE report.

### Detailed cases

Look up the exact nodeid in [cases.json](../results/20261225T164645Z-a0d0df94/cases.json) for full phase fields, capture text and truncation counts. Scenario tags refer to the planned contracts above. Implementation status, accepted stimulus, actual comparisons and per-UID completion are not established by this run receipt. Captured messages are not parsed into comparisons, completion or effective seed evidence. Waveform links do not prove analysis or continued file availability.

<a id="case-1"></a>

<details><summary>C1 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;all&#95;write&#95;ports&#95;all&#95;slots</summary>

- selftest: false; roles: api; scenario tags: P-WRITE-ALL, W-SINGLE-ALL
- declared_native_seed: 829034; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqMaskModule; source: /home/piyan/XS/workspace/output/task-000028/workspace/ut&#95;project/dut/LqMaskModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: ccd92bb738cd6739bc61fc3aded11b668c3a11514760d796f38e08cb61adecdb
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.028160611167550087 | not recorded |
| call | passed | 16.66485986788757 | not recorded |
| teardown | passed | 0.05914475000463426 | not recorded |

</details>

<a id="case-2"></a>

<details><summary>C2 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;bank&#95;multi&#95;and&#95;boundary&#95;aliases</summary>

- selftest: false; roles: api; scenario tags: W-BANK-MULTI, W-BOUNDARY-ALIAS
- declared_native_seed: 829034; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqMaskModule; source: /home/piyan/XS/workspace/output/task-000028/workspace/ut&#95;project/dut/LqMaskModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: ccd92bb738cd6739bc61fc3aded11b668c3a11514760d796f38e08cb61adecdb
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03937957203015685 | not recorded |
| call | passed | 11.989114727126434 | not recorded |
| teardown | passed | 0.048609158024191856 | not recorded |

</details>

<a id="case-3"></a>

<details><summary>C3 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;byte&#95;bit&#95;sweep&#95;and&#95;value&#95;reconstruction</summary>

- selftest: false; roles: api; scenario tags: B-SINGLE-BIT-SWEEP
- declared_native_seed: 829034; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqMaskModule; source: /home/piyan/XS/workspace/output/task-000028/workspace/ut&#95;project/dut/LqMaskModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: ccd92bb738cd6739bc61fc3aded11b668c3a11514760d796f38e08cb61adecdb
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.020758667029440403 | not recorded |
| call | passed | 1.9977574590593576 | not recorded |
| teardown | passed | 0.03779307706281543 | not recorded |

</details>

<a id="case-4"></a>

<details><summary>C4 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;byte&#95;interaction&#95;classes&#95;and&#95;multi&#95;slot</summary>

- selftest: false; roles: api; scenario tags: B-MULTI-SLOT, B-ZERO-DISJOINT
- declared_native_seed: 829034; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqMaskModule; source: /home/piyan/XS/workspace/output/task-000028/workspace/ut&#95;project/dut/LqMaskModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: ccd92bb738cd6739bc61fc3aded11b668c3a11514760d796f38e08cb61adecdb
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02009986201301217 | not recorded |
| call | passed | 1.7194317248649895 | not recorded |
| teardown | passed | 0.037584837060421705 | not recorded |

</details>

<a id="case-5"></a>

<details><summary>C5 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;constrained&#95;random&#95;history</summary>

- selftest: false; roles: api, random; scenario tags: R-RANDOM
- declared_native_seed: 829034; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqMaskModule; source: /home/piyan/XS/workspace/output/task-000028/workspace/ut&#95;project/dut/LqMaskModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: ccd92bb738cd6739bc61fc3aded11b668c3a11514760d796f38e08cb61adecdb
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.022536117117851973 | not recorded |
| call | passed | 6.470513202948496 | not recorded |
| teardown | passed | 0.05389007483609021 | not recorded |

</details>

<a id="case-6"></a>

<details><summary>C6 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;hold&#95;idle&#95;and&#95;mixed&#95;poison</summary>

- selftest: false; roles: api; scenario tags: H-IDLE-POISON, H-MIXED-POISON
- declared_native_seed: 829034; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqMaskModule; source: /home/piyan/XS/workspace/output/task-000028/workspace/ut&#95;project/dut/LqMaskModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: ccd92bb738cd6739bc61fc3aded11b668c3a11514760d796f38e08cb61adecdb
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.020885608857497573 | not recorded |
| call | passed | 3.1294687611516565 | not recorded |
| teardown | passed | 0.03791368193924427 | not recorded |

</details>

<a id="case-7"></a>

<details><summary>C7 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;match&#95;sets&#95;full&#95;pool&#95;and&#95;no&#95;filter</summary>

- selftest: false; roles: api; scenario tags: M-EMPTY-SINGLE-MULTI, M-FULL-POOL, M-NO-FILTER
- declared_native_seed: 829034; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqMaskModule; source: /home/piyan/XS/workspace/output/task-000028/workspace/ut&#95;project/dut/LqMaskModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: ccd92bb738cd6739bc61fc3aded11b668c3a11514760d796f38e08cb61adecdb
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.020109082106500864 | not recorded |
| call | passed | 1.7621288900263608 | not recorded |
| teardown | passed | 0.062034254893660545 | not recorded |

</details>

<a id="case-8"></a>

<details><summary>C8 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;offer&#95;accept&#95;response&#95;finish</summary>

- selftest: false; roles: api; scenario tags: W-SINGLE-ALL
- declared_native_seed: 829034; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqMaskModule; source: /home/piyan/XS/workspace/output/task-000028/workspace/ut&#95;project/dut/LqMaskModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: ccd92bb738cd6739bc61fc3aded11b668c3a11514760d796f38e08cb61adecdb
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03563330415636301 | not recorded |
| call | passed | 0.064417929854244 | not recorded |
| teardown | passed | 0.043779897037893534 | not recorded |

</details>

<a id="case-9"></a>

<details><summary>C9 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;pipeline&#95;drain&#95;no&#95;late&#95;writes</summary>

- selftest: false; roles: api; scenario tags: T-PIPE-DRAIN
- declared_native_seed: 829034; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqMaskModule; source: /home/piyan/XS/workspace/output/task-000028/workspace/ut&#95;project/dut/LqMaskModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: ccd92bb738cd6739bc61fc3aded11b668c3a11514760d796f38e08cb61adecdb
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.020112902158871293 | not recorded |
| call | passed | 2.495941319037229 | not recorded |
| teardown | passed | 0.03809629497118294 | not recorded |

</details>

<a id="case-10"></a>

<details><summary>C10 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;query&#95;ports&#95;independent&#95;and&#95;cross</summary>

- selftest: false; roles: api; scenario tags: P-QUERY-CROSS, P-QUERY-INDEP
- declared_native_seed: 829034; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqMaskModule; source: /home/piyan/XS/workspace/output/task-000028/workspace/ut&#95;project/dut/LqMaskModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: ccd92bb738cd6739bc61fc3aded11b668c3a11514760d796f38e08cb61adecdb
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026692091953009367 | not recorded |
| call | passed | 1.8259210919495672 | not recorded |
| teardown | passed | 0.03771108901128173 | not recorded |

</details>

<a id="case-11"></a>

<details><summary>C11 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;reuse&#95;cross&#95;bank&#95;interleaving</summary>

- selftest: false; roles: api; scenario tags: R-CROSS-BANK
- declared_native_seed: 829034; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqMaskModule; source: /home/piyan/XS/workspace/output/task-000028/workspace/ut&#95;project/dut/LqMaskModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: ccd92bb738cd6739bc61fc3aded11b668c3a11514760d796f38e08cb61adecdb
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.020237833028659225 | not recorded |
| call | passed | 2.9252259379718453 | not recorded |
| teardown | passed | 0.05580627708695829 | not recorded |

</details>

<a id="case-12"></a>

<details><summary>C12 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;reuse&#95;same&#95;slot&#95;and&#95;concurrent&#95;ports</summary>

- selftest: false; roles: api; scenario tags: R-CONCURRENT-PORTS, R-SAME-SLOT-CONSEC
- declared_native_seed: 829034; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqMaskModule; source: /home/piyan/XS/workspace/output/task-000028/workspace/ut&#95;project/dut/LqMaskModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: ccd92bb738cd6739bc61fc3aded11b668c3a11514760d796f38e08cb61adecdb
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02070001419633627 | not recorded |
| call | passed | 1.798741176025942 | not recorded |
| teardown | passed | 0.03788017597980797 | not recorded |

</details>

<a id="case-13"></a>

<details><summary>C13 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;timing&#95;edges&#95;and&#95;query&#95;combination</summary>

- selftest: false; roles: api; scenario tags: T-EDGE-PAIR, T-QUERY-COMBO
- declared_native_seed: 829034; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqMaskModule; source: /home/piyan/XS/workspace/output/task-000028/workspace/ut&#95;project/dut/LqMaskModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: ccd92bb738cd6739bc61fc3aded11b668c3a11514760d796f38e08cb61adecdb
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026935270056128502 | not recorded |
| call | passed | 2.071447513066232 | not recorded |
| teardown | passed | 0.03750687581487 | not recorded |

</details>

<a id="case-14"></a>

<details><summary>C14 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;bundle&#95;and&#95;step&#95;positive</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 829034; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqMaskModule; source: /home/piyan/XS/workspace/output/task-000028/workspace/ut&#95;project/dut/LqMaskModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: ccd92bb738cd6739bc61fc3aded11b668c3a11514760d796f38e08cb61adecdb

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03889225679449737 | not recorded |
| call | passed | 0.02052235696464777 | not recorded |
| teardown | passed | 0.02805255097337067 | not recorded |

</details>

<a id="case-15"></a>

<details><summary>C15 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;bundle&#95;missing&#95;width&#95;direction&#95;and&#95;ownership&#95;controls</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 829034; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqMaskModule; source: /home/piyan/XS/workspace/output/task-000028/workspace/ut&#95;project/dut/LqMaskModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: ccd92bb738cd6739bc61fc3aded11b668c3a11514760d796f38e08cb61adecdb

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.016138988081365824 | not recorded |
| call | passed | 0.002889599185436964 | not recorded |
| teardown | passed | 0.0192453779745847 | not recorded |

</details>

<a id="case-16"></a>

<details><summary>C16 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;checker&#95;and&#95;input&#95;negative&#95;controls</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 829034; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqMaskModule; source: /home/piyan/XS/workspace/output/task-000028/workspace/ut&#95;project/dut/LqMaskModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: ccd92bb738cd6739bc61fc3aded11b668c3a11514760d796f38e08cb61adecdb

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02595737506635487 | not recorded |
| call | passed | 0.024287182837724686 | not recorded |
| teardown | passed | 0.030438038054853678 | not recorded |

</details>

<a id="case-17"></a>

<details><summary>C17 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;driver&#95;claim&#95;conflict&#95;control</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 829034; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqMaskModule; source: /home/piyan/XS/workspace/output/task-000028/workspace/ut&#95;project/dut/LqMaskModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: ccd92bb738cd6739bc61fc3aded11b668c3a11514760d796f38e08cb61adecdb

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02756736404262483 | not recorded |
| call | passed | 0.0026261380407959223 | not recorded |
| teardown | passed | 0.2907248130068183 | not recorded |

</details>

<a id="case-18"></a>

<details><summary>C18 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;driver&#95;output&#95;direction&#95;control</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 829034; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqMaskModule; source: /home/piyan/XS/workspace/output/task-000028/workspace/ut&#95;project/dut/LqMaskModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: ccd92bb738cd6739bc61fc3aded11b668c3a11514760d796f38e08cb61adecdb

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02792680892162025 | not recorded |
| call | passed | 0.0017527590971440077 | not recorded |
| teardown | passed | 0.02952494309283793 | not recorded |

</details>

<a id="case-19"></a>

<details><summary>C19 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;timing&#95;sampling&#95;and&#95;checker&#95;positive</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 829034; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqMaskModule; source: /home/piyan/XS/workspace/output/task-000028/workspace/ut&#95;project/dut/LqMaskModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: ccd92bb738cd6739bc61fc3aded11b668c3a11514760d796f38e08cb61adecdb

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026068196864798665 | not recorded |
| call | passed | 0.04169971402734518 | not recorded |
| teardown | passed | 0.02112399390898645 | not recorded |

</details>

<a id="case-20"></a>

<details><summary>C20 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;transaction&#95;legal&#95;domain&#95;controls</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0002659300807863474 | not recorded |
| call | passed | 0.0010824999772012234 | not recorded |
| teardown | passed | 0.0005437158979475498 | not recorded |

</details>

### Run provenance and original artifacts

- Recorded runtime: python: /home/piyan/.venvs/ucagent/bin/python; toffee&#95;module: /home/piyan/.venvs/ucagent/lib/python3.12/site-packages/toffee/&#95;&#95;init&#95;&#95;.py; toffee&#95;version: 2.4.1; xcomm&#95;version: 2.1.0
- Recorded selection: keyword: ; markers: ; targets: tests
- Recorded exit code: 0 (not a hardware verdict)
- Source-map identity: files: 46; sha256: 9c92558243fef00bf77e9487ed0a429de457266c21fce5acb4e273892ce9c1e2
- Receipt signature: f06f727689e9a7657adc78ab83bde2a8f61226dc51f68724ee4aa23f2139749d

The receipt and manifest retain source hashes and build identities. Equal requested or declared seeds do not establish identical native stimulus across versions.

- [results/20261225T164645Z-a0d0df94/cases.json](../results/20261225T164645Z-a0d0df94/cases.json)
- [results/20261225T164645Z-a0d0df94/junit.xml](../results/20261225T164645Z-a0d0df94/junit.xml)
- [results/20261225T164645Z-a0d0df94/manifest.json](../results/20261225T164645Z-a0d0df94/manifest.json)
- [results/20261225T164645Z-a0d0df94/receipt.json](../results/20261225T164645Z-a0d0df94/receipt.json)
- [results/20261225T164645Z-a0d0df94/stderr.log](../results/20261225T164645Z-a0d0df94/stderr.log)
- [results/20261225T164645Z-a0d0df94/stdout.log](../results/20261225T164645Z-a0d0df94/stdout.log)

<!-- toffee-ut-summary:end -->
