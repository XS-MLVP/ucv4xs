
# Verification report

## 当前结论与验收范围

本次交付以当前签名全量 `results/20261225T123530Z-f9f74f5b` 为准（`full_selection=true`，请求种子 871277）。31 个 pytest nodeid 全部 PASS：21 个功能候选节点（16 个定向场景 `MT-SC-001`..`MT-SC-016` 与 5 个随机场景节点）和 10 个设施自检节点；0 FAIL/ERROR/UNCERTAIN。当前有效完整运行没有失败节点，`issues_total=0`，因此未在 `docs/bugs/open/` 建立 CASE 报告（目录仅保留 `docs/bugs/issue_template.md`）。自动摘要给出的 **INCOMPLETE** 来自需求缺少独立确认来源及未关闭的静态候选，不是功能失败或覆盖缺口；本轮交付的是 UT 验证报告与证据，不代表硬件验收通过。

## 已知缺口与未证明范围

- 需求确认：`docs/spec/design/MissTrack.md` 的 16 条要求 `MT-REQ-001`..`MT-REQ-016` 均为 inferred/open（`document_mode=derive`，无独立签核输入文档，旧功能点与当前 RTL 版本存在冲突）。其中 `MT-REQ-004`（多匹配：RTL 候选 `io_spec=1` 与旧 `MT-FP-005` valid=0 冲突）、`MT-REQ-005`（气泡拍无 retained 候选与旧 `MT-FP-009` 冲突）、`MT-REQ-011`（RR `lastGrant` 无复位、初始态未知）为 open；`MT-REQ-016`（轮转顺序 0→1→2→3→0）为 inferred，待设计 owner 确认。
- 静态候选：`docs/reviews/MissTrack-static-review.md` 保留 10 项未关闭候选（6 项 unconfirmed：`S-ARB-1`、`S-MULTI-1`、`S-RETAIN-1`、`S-MERGE-1`、`S-CLEAR-1`、`S-INSTALL-CLEAR-1`；4 项 out-of-domain：`S-PADDR-1`、`S-VICTIM-1`、`S-WRAP-IDX-1`、`S-WRAP-TAG-1`），即摘要中的 scope exclusions；没有 rtl/ruled-out 候选，也没有关闭。
- 观察边界：顶层仅导出 `io_spec_0..2`，内部 `entries/nextVictim/lastGrant/filterHit` 未导出（OBS-002..005），只能经后续查询间接推断，不作为 expected；非 one-hot way 的真实 producer 可达性、上游 `invalidate.bits_idx` 与 `get_dcache_idx` 编码约定仍 open。
- 设施与波形：10 个 selftest 全部 PASS（API 严格合法域/发射-接受-响应-结清、env checker 负对照与异步复位、bundle 端口方向/位宽/归属）。当前全量各功能用例的波形采集诊断均为 “Native DUT produced no waveform”，`receipt.json` 的 `waveforms` 为空；本轮无失败节点，不需要波形根因证据，但若后续出现需 `rtl` 归因的失败，应先修复 trace 构建/登记并定向补采，不能用日志代替采样沿。

## 覆盖状态

- 功能覆盖：是否要求=是，已采集=是，已复核=是。5 个正式组 `interface`、`query`、`events`、`table`、`lifecycle` 在当前全量中均为 100%、`goal_met=true`，无零计数 bin（见 `results/20261225T123530Z-f9f74f5b/functional-coverage.json`）。
- 原生覆盖：是否要求=是，已采集=是，已复核=是（`review state=complete`）。line 432/434（raw 99.54%，effective 100%）、branch 40/40（100%）、toggle 2283/2283（100%），均达到 99%/99%/90% 目标；仅余 2 个 line 零点为 `MissTrack_top.sv` 75-76 的生成 wrapper DPI-C finish 回调，已按 `docs/reviews/MissTrack-stage-evidence.md` 的独立依据登记 justified，不属设计 RTL 行为范围。

## 下一步

1. 请设计 owner 提供与当前 RTL 对应的独立签核规格/要求来源，确认 `MT-REQ-001`..`MT-REQ-016`，并裁决 `MT-REQ-004`/`MT-REQ-005`/`MT-REQ-011` 的 open 语义及 `MT-REQ-016` 轮转规则；确认前维持 INCOMPLETE，不把 inferred/open 写成 confirmed PASS。
2. 按静态审查建议对 `S-MERGE-1`（同拍不同 way 合并键）与 `S-INSTALL-CLEAR-1`（clear 后下一拍 install）做定向实验；out-of-domain 的 wrapper/集成项由 DCacheWrapper/MainPipe 层承接确认。
3. 若后续 RTL/测试/环境/规格变更，按受影响范围重建并重跑全量，再更新摘要与覆盖审阅；需要根因波形时先解决当前原生波形未产出的问题。
4. 本轮没有失败节点，故不创建 CASE 目录；后续如出现失败节点，按 `docs/bugs/issue_template.md` 逐例发布 `report.md` 并与运行对账。


<!-- toffee-ut-summary:start -->

## ToffeeUT result

**Delivery status: INCOMPLETE**

- Run: [results/20261225T123530Z-f9f74f5b](../results/20261225T123530Z-f9f74f5b)
- Full selection: true; requested seed: 871277
- Full machine evidence: [delivery-summary.json](delivery-summary.json)

Counts are exact pytest nodeids. Non-selftest means functional-candidate selection, not proof of implementation or checking. Exit code 0 and coverage hits are not hardware PASS.

| Case population | Total | Raw outcomes |
|---|---:|---|
| all | 31 | PASS: 31 |
| functional | 21 | PASS: 21 |
| selftest | 10 | PASS: 10 |

### Scope and evidence gaps

- Unconfirmed requirements: MT-REQ-001, MT-REQ-002, MT-REQ-003, MT-REQ-004, MT-REQ-005, MT-REQ-006, MT-REQ-007, MT-REQ-008, MT-REQ-009, MT-REQ-010, MT-REQ-011, MT-REQ-012, MT-REQ-013, MT-REQ-014, MT-REQ-015, MT-REQ-016
- Scope exclusions: static:S-ARB-1, static:S-MULTI-1, static:S-RETAIN-1, static:S-PADDR-1, static:S-MERGE-1, static:S-VICTIM-1, static:S-CLEAR-1, static:S-INSTALL-CLEAR-1, static:S-WRAP-IDX-1, static:S-WRAP-TAG-1
- Static candidates: id: S-ARB-1; source: MissTrack/RRArbiter4&#95;MissTrackEntry.sv; status: unconfirmed, id: S-MULTI-1; source: MissTrack/MissTrack.scala; status: unconfirmed, id: S-RETAIN-1; source: MissTrack/MissTrack.scala; status: unconfirmed, id: S-PADDR-1; source: MissTrack/MissTrack.scala; status: out-of-domain, id: S-MERGE-1; source: MissTrack/MissTrack.scala; status: unconfirmed, id: S-VICTIM-1; source: MissTrack/MissTrack.scala; status: out-of-domain, id: S-CLEAR-1; source: MissTrack/MissTrack.scala; status: unconfirmed, id: S-INSTALL-CLEAR-1; source: MissTrack/MissTrack.scala; status: unconfirmed, id: S-WRAP-IDX-1; source: MissTrack/DCacheWrapper.scala; status: out-of-domain, id: S-WRAP-TAG-1; source: MissTrack/DCacheWrapper.scala; status: out-of-domain

Functional coverage target met: true. Native coverage required: true; review state: complete.

| Native metric | Collection | Hit / found | Zero points | Raw | Effective | Justified | Optional gaps | Target |
|---|---|---:|---:|---:|---:|---:|---:|---|
| line | collected | 432 / 434 | 2 | 99.54% | 100.00% | 2 | 0 | 99% (met) |
| branch | collected | 40 / 40 | 0 | 100.00% | 100.00% | 0 | 0 | 99% (met) |
| toggle | collected | 2283 / 2283 | 0 | 100.00% | 100.00% | 0 | 0 | 90% (met) |

Coverage artifacts: [/home/piyan/XS/workspace/output/task-000004/workspace/ut&#95;project/results/20261225T123530Z-f9f74f5b/functional-coverage.json](../results/20261225T123530Z-f9f74f5b/functional-coverage.json); [/home/piyan/XS/workspace/output/task-000004/workspace/ut&#95;project/results/20261225T123530Z-f9f74f5b/coverage.html](../results/20261225T123530Z-f9f74f5b/coverage.html); [/home/piyan/XS/workspace/output/task-000004/workspace/ut&#95;project/results/20261225T123530Z-f9f74f5b/native/512ae734d6c17c4ea642886a2c15f2f99305301400aca89ce6c572f7ea962b71/coverage.dat](../results/20261225T123530Z-f9f74f5b/native/512ae734d6c17c4ea642886a2c15f2f99305301400aca89ce6c572f7ea962b71/coverage.dat)

### Scenario-to-case traceability

Each row is a planned contract. Matches are non-selftest cases with a tagged, passed/failed call phase, not proof of native execution or field checking. Raw outcomes are not requirement verdicts; rows can share nodeids.

Maintained contracts: [design](spec/design/MissTrack.md); [verification](spec/verification/MissTrack.md); [manual reviews](reviews).

| Scenario | Requirement / basis | Source | Scope / reason | Call-phase cases | Raw outcomes |
|---|---|---|---|---|---|
| MT-SC-001 | MT-REQ-001 / inferred | [MissTrack/MissTrack.sv&#35;L46-L74](../../MissTrack/MissTrack.sv#L46-L74) | active | [C4](#case-4), [C27](#case-27) | PASS: 2 |
| MT-SC-002 | MT-REQ-002 / inferred | [MissTrack/MissTrack.scala&#35;L54-L72](../../MissTrack/MissTrack.scala#L54-L72) | active | [C5](#case-5), [C28](#case-28) | PASS: 2 |
| MT-SC-003 | MT-REQ-003 / inferred | [MissTrack/MissTrack.scala&#35;L114-L125](../../MissTrack/MissTrack.scala#L114-L125) | active | [C6](#case-6) | PASS: 1 |
| MT-SC-004 | MT-REQ-004 / open | [MissTrack/MissTrack.scala&#35;L114-L118](../../MissTrack/MissTrack.scala#L114-L118) | active | [C7](#case-7) | PASS: 1 |
| MT-SC-005 | MT-REQ-005 / open | [MissTrack/MissTrack.scala&#35;L121-L123](../../MissTrack/MissTrack.scala#L121-L123) | active | [C8](#case-8) | PASS: 1 |
| MT-SC-006 | MT-REQ-006 / inferred | [MissTrack/MissTrack.scala&#35;L90-L103](../../MissTrack/MissTrack.scala#L90-L103) | active | [C9](#case-9) | PASS: 1 |
| MT-SC-007 | MT-REQ-007 / inferred | [MissTrack/MissTrack.scala&#35;L104-L112](../../MissTrack/MissTrack.scala#L104-L112) | active | [C10](#case-10) | PASS: 1 |
| MT-SC-008 | MT-REQ-008 / inferred | [MissTrack/MissTrack.scala&#35;L127-L136](../../MissTrack/MissTrack.scala#L127-L136) | active | [C11](#case-11) | PASS: 1 |
| MT-SC-009 | MT-REQ-009 / inferred | [MissTrack/MissTrack.scala&#35;L139-L152](../../MissTrack/MissTrack.scala#L139-L152) | active | [C12](#case-12) | PASS: 1 |
| MT-SC-010 | MT-REQ-010 / inferred | [MissTrack/MissTrack.scala&#35;L154-L159](../../MissTrack/MissTrack.scala#L154-L159) | active | [C13](#case-13) | PASS: 1 |
| MT-SC-011 | MT-REQ-011 / open | [MissTrack/RRArbiter4&#95;MissTrackEntry.sv&#35;L86-L98](../../MissTrack/RRArbiter4_MissTrackEntry.sv#L86-L98) | active | [C14](#case-14) | PASS: 1 |
| MT-SC-012 | MT-REQ-012 / inferred | [MissTrack/MissTrack.scala&#35;L160-L182](../../MissTrack/MissTrack.scala#L160-L182) | active | [C15](#case-15), [C29](#case-29) | PASS: 2 |
| MT-SC-013 | MT-REQ-013 / inferred | [MissTrack/MissTrack.scala&#35;L78-L145](../../MissTrack/MissTrack.scala#L78-L145) | active | [C16](#case-16), [C30](#case-30) | PASS: 2 |
| MT-SC-014 | MT-REQ-014 / inferred | [MissTrack/MissTrack.scala&#35;L84-L180](../../MissTrack/MissTrack.scala#L84-L180) | active | [C17](#case-17) | PASS: 1 |
| MT-SC-015 | MT-REQ-015 / inferred | [MissTrack/MissTrack.scala&#35;L74-L123](../../MissTrack/MissTrack.scala#L74-L123) | active | [C18](#case-18) | PASS: 1 |
| MT-SC-016 | MT-REQ-016 / inferred | [MissTrack/RRArbiter4&#95;MissTrackEntry.sv&#35;L86-L98](../../MissTrack/RRArbiter4_MissTrackEntry.sv#L86-L98) | active | [C19](#case-19), [C31](#case-31) | PASS: 2 |

### Bug / issue records

Failed case count: 0. Current-run issue record count: 0. Independent root-cause count: not established. Each current failure needs its own CASE report.

### Detailed cases

Look up the exact nodeid in [cases.json](../results/20261225T123530Z-f9f74f5b/cases.json) for full phase fields, capture text and truncation counts. Scenario tags refer to the planned contracts above. Implementation status, accepted stimulus, actual comparisons and per-UID completion are not established by this run receipt. Captured messages are not parsed into comparisons, completion or effective seed evidence. Waveform links do not prove analysis or continued file availability.

<a id="case-1"></a>

<details><summary>C1 · PASS · tests/test&#95;api&#95;contract.py::test&#95;minimal&#95;legal&#95;transaction&#95;distinguishes&#95;emit&#95;accept&#95;response&#95;completion</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 871277; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissTrack; source: /home/piyan/XS/workspace/output/task-000004/workspace/ut&#95;project/dut/MissTrack/&#95;&#95;init&#95;&#95;.py; matching build IDs: 512ae734d6c17c4ea642886a2c15f2f99305301400aca89ce6c572f7ea962b71

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.025084707187488675 | not recorded |
| call | passed | 0.010175156174227595 | not recorded |
| teardown | passed | 0.019423561869189143 | not recorded |

</details>

<a id="case-2"></a>

<details><summary>C2 · PASS · tests/test&#95;api&#95;contract.py::test&#95;receive&#95;rejects&#95;wrong&#95;expected&#95;lanes&#95;before&#95;driving</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 871277; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissTrack; source: /home/piyan/XS/workspace/output/task-000004/workspace/ut&#95;project/dut/MissTrack/&#95;&#95;init&#95;&#95;.py; matching build IDs: 512ae734d6c17c4ea642886a2c15f2f99305301400aca89ce6c572f7ea962b71

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.016561269061639905 | not recorded |
| call | passed | 0.004477981012314558 | not recorded |
| teardown | passed | 0.019082930171862245 | not recorded |

</details>

<a id="case-3"></a>

<details><summary>C3 · PASS · tests/test&#95;api&#95;contract.py::test&#95;strict&#95;transactions&#95;reject&#95;unknown&#95;missing&#95;and&#95;out&#95;of&#95;domain&#95;fields</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00039807497523725033 | not recorded |
| call | passed | 0.0006174140144139528 | not recorded |
| teardown | passed | 0.00022451719269156456 | not recorded |

</details>

<a id="case-4"></a>

<details><summary>C4 · PASS · tests/test&#95;basic&#95;api.py::test&#95;mt&#95;sc&#95;001&#95;address&#95;fields&#95;ways&#95;and&#95;lanes</summary>

- selftest: false; roles: api; scenario tags: MT-SC-001
- declared_native_seed: 871277; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissTrack; source: /home/piyan/XS/workspace/output/task-000004/workspace/ut&#95;project/dut/MissTrack/&#95;&#95;init&#95;&#95;.py; matching build IDs: 512ae734d6c17c4ea642886a2c15f2f99305301400aca89ce6c572f7ea962b71
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.016484673833474517 | not recorded |
| call | passed | 0.05382652813568711 | not recorded |
| teardown | passed | 0.024784686975181103 | not recorded |

</details>

<a id="case-5"></a>

<details><summary>C5 · PASS · tests/test&#95;basic&#95;api.py::test&#95;mt&#95;sc&#95;002&#95;mixed&#95;history&#95;against&#95;independent&#95;model</summary>

- selftest: false; roles: api; scenario tags: MT-SC-002
- declared_native_seed: 871277; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissTrack; source: /home/piyan/XS/workspace/output/task-000004/workspace/ut&#95;project/dut/MissTrack/&#95;&#95;init&#95;&#95;.py; matching build IDs: 512ae734d6c17c4ea642886a2c15f2f99305301400aca89ce6c572f7ea962b71
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01601497200317681 | not recorded |
| call | passed | 0.024696444161236286 | not recorded |
| teardown | passed | 0.023176655871793628 | not recorded |

</details>

<a id="case-6"></a>

<details><summary>C6 · PASS · tests/test&#95;basic&#95;api.py::test&#95;mt&#95;sc&#95;003&#95;hit&#95;miss&#95;clear&#95;and&#95;lane&#95;isolation</summary>

- selftest: false; roles: api; scenario tags: MT-SC-003
- declared_native_seed: 871277; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissTrack; source: /home/piyan/XS/workspace/output/task-000004/workspace/ut&#95;project/dut/MissTrack/&#95;&#95;init&#95;&#95;.py; matching build IDs: 512ae734d6c17c4ea642886a2c15f2f99305301400aca89ce6c572f7ea962b71
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01584511180408299 | not recorded |
| call | passed | 0.04529058700427413 | not recorded |
| teardown | passed | 0.02507075504399836 | not recorded |

</details>

<a id="case-7"></a>

<details><summary>C7 · PASS · tests/test&#95;basic&#95;api.py::test&#95;mt&#95;sc&#95;004&#95;multi&#95;match&#95;observation</summary>

- selftest: false; roles: api; scenario tags: MT-SC-004
- declared_native_seed: 871277; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissTrack; source: /home/piyan/XS/workspace/output/task-000004/workspace/ut&#95;project/dut/MissTrack/&#95;&#95;init&#95;&#95;.py; matching build IDs: 512ae734d6c17c4ea642886a2c15f2f99305301400aca89ce6c572f7ea962b71
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.016168086091056466 | not recorded |
| call | passed | 0.01928585092537105 | not recorded |
| teardown | passed | 0.01985465013422072 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 330/330; truncated at capture: false): MT-SC-004 observation: lane=0 vaddr=0x1234540 io&#95;spec&#95;0=1 (candidate&#95;rtl=1, old&#95;MT-FP-005=0, open MT-REQ-004)<br>MT-SC-004 observation: lane=1 vaddr=0x1234540 io&#95;s … (see cases.json) … andidate&#95;rtl=1, old&#95;MT-FP-005=0, open MT-REQ-004)<br>MT-SC-004 observation: lane=2 vaddr=0x1234540 io&#95;spec&#95;2=1 (candidate&#95;rtl=1, old&#95;MT-FP-005=0, open MT-REQ-004)<br>

</details>

<a id="case-8"></a>

<details><summary>C8 · PASS · tests/test&#95;basic&#95;api.py::test&#95;mt&#95;sc&#95;005&#95;bubble&#95;then&#95;recovery&#95;query</summary>

- selftest: false; roles: api; scenario tags: MT-SC-005
- declared_native_seed: 871277; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissTrack; source: /home/piyan/XS/workspace/output/task-000004/workspace/ut&#95;project/dut/MissTrack/&#95;&#95;init&#95;&#95;.py; matching build IDs: 512ae734d6c17c4ea642886a2c15f2f99305301400aca89ce6c572f7ea962b71
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.013562951004132628 | not recorded |
| call | passed | 0.01709244097582996 | not recorded |
| teardown | passed | 0.018930573016405106 | not recorded |

</details>

<a id="case-9"></a>

<details><summary>C9 · PASS · tests/test&#95;basic&#95;api.py::test&#95;mt&#95;sc&#95;006&#95;install&#95;accept&#95;filter&#95;and&#95;clear</summary>

- selftest: false; roles: api; scenario tags: MT-SC-006
- declared_native_seed: 871277; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissTrack; source: /home/piyan/XS/workspace/output/task-000004/workspace/ut&#95;project/dut/MissTrack/&#95;&#95;init&#95;&#95;.py; matching build IDs: 512ae734d6c17c4ea642886a2c15f2f99305301400aca89ce6c572f7ea962b71
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.013656825060024858 | not recorded |
| call | passed | 0.023744106059893966 | not recorded |
| teardown | passed | 0.019538499880582094 | not recorded |

</details>

<a id="case-10"></a>

<details><summary>C10 · PASS · tests/test&#95;basic&#95;api.py::test&#95;mt&#95;sc&#95;007&#95;s2&#95;training&#95;suppression&#95;and&#95;priority</summary>

- selftest: false; roles: api; scenario tags: MT-SC-007
- declared_native_seed: 871277; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissTrack; source: /home/piyan/XS/workspace/output/task-000004/workspace/ut&#95;project/dut/MissTrack/&#95;&#95;init&#95;&#95;.py; matching build IDs: 512ae734d6c17c4ea642886a2c15f2f99305301400aca89ce6c572f7ea962b71
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.013649726053699851 | not recorded |
| call | passed | 0.03911466198042035 | not recorded |
| teardown | passed | 0.019711065106093884 | not recorded |

</details>

<a id="case-11"></a>

<details><summary>C11 · PASS · tests/test&#95;basic&#95;api.py::test&#95;mt&#95;sc&#95;008&#95;same&#95;slot&#95;priority&#95;and&#95;distinct&#95;slots</summary>

- selftest: false; roles: api; scenario tags: MT-SC-008
- declared_native_seed: 871277; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissTrack; source: /home/piyan/XS/workspace/output/task-000004/workspace/ut&#95;project/dut/MissTrack/&#95;&#95;init&#95;&#95;.py; matching build IDs: 512ae734d6c17c4ea642886a2c15f2f99305301400aca89ce6c572f7ea962b71
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01380990189500153 | not recorded |
| call | passed | 0.04228503908962011 | not recorded |
| teardown | passed | 0.019840390188619494 | not recorded |

</details>

<a id="case-12"></a>

<details><summary>C12 · PASS · tests/test&#95;basic&#95;api.py::test&#95;mt&#95;sc&#95;009&#95;refresh&#95;invalidate&#95;priority&#95;and&#95;insert&#95;port</summary>

- selftest: false; roles: api; scenario tags: MT-SC-009
- declared_native_seed: 871277; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissTrack; source: /home/piyan/XS/workspace/output/task-000004/workspace/ut&#95;project/dut/MissTrack/&#95;&#95;init&#95;&#95;.py; matching build IDs: 512ae734d6c17c4ea642886a2c15f2f99305301400aca89ce6c572f7ea962b71
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01386354211717844 | not recorded |
| call | passed | 0.0912594220135361 | not recorded |
| teardown | passed | 0.021101808873936534 | not recorded |

</details>

<a id="case-13"></a>

<details><summary>C13 · PASS · tests/test&#95;basic&#95;api.py::test&#95;mt&#95;sc&#95;010&#95;single&#95;port&#95;drop&#95;and&#95;clear</summary>

- selftest: false; roles: api; scenario tags: MT-SC-010
- declared_native_seed: 871277; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissTrack; source: /home/piyan/XS/workspace/output/task-000004/workspace/ut&#95;project/dut/MissTrack/&#95;&#95;init&#95;&#95;.py; matching build IDs: 512ae734d6c17c4ea642886a2c15f2f99305301400aca89ce6c572f7ea962b71
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.013770050136372447 | not recorded |
| call | passed | 0.024115605046972632 | not recorded |
| teardown | passed | 0.01957622403278947 | not recorded |

</details>

<a id="case-14"></a>

<details><summary>C14 · PASS · tests/test&#95;basic&#95;api.py::test&#95;mt&#95;sc&#95;011&#95;post&#95;reset&#95;multi&#95;candidate&#95;open&#95;set</summary>

- selftest: false; roles: api; scenario tags: MT-SC-011
- declared_native_seed: 871277; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissTrack; source: /home/piyan/XS/workspace/output/task-000004/workspace/ut&#95;project/dut/MissTrack/&#95;&#95;init&#95;&#95;.py; matching build IDs: 512ae734d6c17c4ea642886a2c15f2f99305301400aca89ce6c572f7ea962b71
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.013625832973048091 | not recorded |
| call | passed | 0.011112859938293695 | not recorded |
| teardown | passed | 0.022142228903248906 | not recorded |

</details>

<a id="case-15"></a>

<details><summary>C15 · PASS · tests/test&#95;basic&#95;api.py::test&#95;mt&#95;sc&#95;012&#95;victim&#95;selection&#95;and&#95;wraparound</summary>

- selftest: false; roles: api; scenario tags: MT-SC-012
- declared_native_seed: 871277; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissTrack; source: /home/piyan/XS/workspace/output/task-000004/workspace/ut&#95;project/dut/MissTrack/&#95;&#95;init&#95;&#95;.py; matching build IDs: 512ae734d6c17c4ea642886a2c15f2f99305301400aca89ce6c572f7ea962b71
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01728439680300653 | not recorded |
| call | passed | 0.12562178308144212 | not recorded |
| teardown | passed | 0.02438488998450339 | not recorded |

</details>

<a id="case-16"></a>

<details><summary>C16 · PASS · tests/test&#95;basic&#95;api.py::test&#95;mt&#95;sc&#95;013&#95;invalidate&#95;masks&#95;and&#95;training&#95;suppression</summary>

- selftest: false; roles: api; scenario tags: MT-SC-013
- declared_native_seed: 871277; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissTrack; source: /home/piyan/XS/workspace/output/task-000004/workspace/ut&#95;project/dut/MissTrack/&#95;&#95;init&#95;&#95;.py; matching build IDs: 512ae734d6c17c4ea642886a2c15f2f99305301400aca89ce6c572f7ea962b71
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.015082029858604074 | not recorded |
| call | passed | 0.049791421042755246 | not recorded |
| teardown | passed | 0.031730287009850144 | not recorded |

</details>

<a id="case-17"></a>

<details><summary>C17 · PASS · tests/test&#95;basic&#95;api.py::test&#95;mt&#95;sc&#95;014&#95;clear&#95;gating&#95;blocking&#95;and&#95;suppression</summary>

- selftest: false; roles: api; scenario tags: MT-SC-014
- declared_native_seed: 871277; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissTrack; source: /home/piyan/XS/workspace/output/task-000004/workspace/ut&#95;project/dut/MissTrack/&#95;&#95;init&#95;&#95;.py; matching build IDs: 512ae734d6c17c4ea642886a2c15f2f99305301400aca89ce6c572f7ea962b71
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01806305185891688 | not recorded |
| call | passed | 0.030408267863094807 | not recorded |
| teardown | passed | 0.31682374398224056 | not recorded |

</details>

<a id="case-18"></a>

<details><summary>C18 · PASS · tests/test&#95;basic&#95;api.py::test&#95;mt&#95;sc&#95;015&#95;async&#95;reset&#95;clears&#95;table&#95;and&#95;state</summary>

- selftest: false; roles: api; scenario tags: MT-SC-015
- declared_native_seed: 871277; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissTrack; source: /home/piyan/XS/workspace/output/task-000004/workspace/ut&#95;project/dut/MissTrack/&#95;&#95;init&#95;&#95;.py; matching build IDs: 512ae734d6c17c4ea642886a2c15f2f99305301400aca89ce6c572f7ea962b71
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01916556293144822 | not recorded |
| call | passed | 0.04024841310456395 | not recorded |
| teardown | passed | 0.02585798711515963 | not recorded |

</details>

<a id="case-19"></a>

<details><summary>C19 · PASS · tests/test&#95;basic&#95;api.py::test&#95;mt&#95;sc&#95;016&#95;round&#95;robin&#95;known&#95;last&#95;grant</summary>

- selftest: false; roles: api; scenario tags: MT-SC-016
- declared_native_seed: 871277; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissTrack; source: /home/piyan/XS/workspace/output/task-000004/workspace/ut&#95;project/dut/MissTrack/&#95;&#95;init&#95;&#95;.py; matching build IDs: 512ae734d6c17c4ea642886a2c15f2f99305301400aca89ce6c572f7ea962b71
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01834828103892505 | not recorded |
| call | passed | 0.10841558710671961 | not recorded |
| teardown | passed | 0.035154107958078384 | not recorded |

</details>

<a id="case-20"></a>

<details><summary>C20 · PASS · tests/test&#95;bundle&#95;contract.py::test&#95;bundle&#95;binds&#95;all&#95;real&#95;ports&#95;with&#95;direction&#95;width&#95;and&#95;ownership</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 871277; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissTrack; source: /home/piyan/XS/workspace/output/task-000004/workspace/ut&#95;project/dut/MissTrack/&#95;&#95;init&#95;&#95;.py; matching build IDs: 512ae734d6c17c4ea642886a2c15f2f99305301400aca89ce6c572f7ea962b71

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01887640613131225 | not recorded |
| call | passed | 0.001815600087866187 | not recorded |
| teardown | passed | 0.025643188040703535 | not recorded |

</details>

<a id="case-21"></a>

<details><summary>C21 · PASS · tests/test&#95;bundle&#95;contract.py::test&#95;bundle&#95;rejects&#95;width&#95;direction&#95;and&#95;extra&#95;port&#95;changes</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 871277; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissTrack; source: /home/piyan/XS/workspace/output/task-000004/workspace/ut&#95;project/dut/MissTrack/&#95;&#95;init&#95;&#95;.py; matching build IDs: 512ae734d6c17c4ea642886a2c15f2f99305301400aca89ce6c572f7ea962b71

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.015573813812807202 | not recorded |
| call | passed | 0.0006619910709559917 | not recorded |
| teardown | passed | 0.023946590954437852 | not recorded |

</details>

<a id="case-22"></a>

<details><summary>C22 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;rejects&#95;single&#95;wrong&#95;spec&#95;bit&#95;without&#95;state&#95;advance</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00018871412612497807 | not recorded |
| call | passed | 0.0005519760306924582 | not recorded |
| teardown | passed | 0.00013425294309854507 | not recorded |

</details>

<a id="case-23"></a>

<details><summary>C23 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;async&#95;reset&#95;pulse&#95;checks&#95;combinational&#95;output</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 871277; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissTrack; source: /home/piyan/XS/workspace/output/task-000004/workspace/ut&#95;project/dut/MissTrack/&#95;&#95;init&#95;&#95;.py; matching build IDs: 512ae734d6c17c4ea642886a2c15f2f99305301400aca89ce6c572f7ea962b71

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.015694892965257168 | not recorded |
| call | passed | 0.008275646017864347 | not recorded |
| teardown | passed | 0.02474180399440229 | not recorded |

</details>

<a id="case-24"></a>

<details><summary>C24 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;finish&#95;rejects&#95;unsettled&#95;query&#95;then&#95;succeeds</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 871277; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissTrack; source: /home/piyan/XS/workspace/output/task-000004/workspace/ut&#95;project/dut/MissTrack/&#95;&#95;init&#95;&#95;.py; matching build IDs: 512ae734d6c17c4ea642886a2c15f2f99305301400aca89ce6c572f7ea962b71

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.015868901973590255 | not recorded |
| call | passed | 0.004273651167750359 | not recorded |
| teardown | passed | 0.01918792980723083 | not recorded |

</details>

<a id="case-25"></a>

<details><summary>C25 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;legal&#95;sampling&#95;comparison&#95;and&#95;completion</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 871277; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissTrack; source: /home/piyan/XS/workspace/output/task-000004/workspace/ut&#95;project/dut/MissTrack/&#95;&#95;init&#95;&#95;.py; matching build IDs: 512ae734d6c17c4ea642886a2c15f2f99305301400aca89ce6c572f7ea962b71

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01671637804247439 | not recorded |
| call | passed | 0.018817025935277343 | not recorded |
| teardown | passed | 0.024715133011341095 | not recorded |

</details>

<a id="case-26"></a>

<details><summary>C26 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;transaction&#95;validation&#95;rejects&#95;truncated&#95;or&#95;invalid&#95;fields</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00012449105270206928 | not recorded |
| call | passed | 0.00024979119189083576 | not recorded |
| teardown | passed | 0.00012329802848398685 | not recorded |

</details>

<a id="case-27"></a>

<details><summary>C27 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;mt&#95;sc&#95;001&#95;address&#95;fields&#95;ways&#95;and&#95;lanes</summary>

- selftest: false; roles: random; scenario tags: MT-SC-001
- declared_native_seed: 871277; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissTrack; source: /home/piyan/XS/workspace/output/task-000004/workspace/ut&#95;project/dut/MissTrack/&#95;&#95;init&#95;&#95;.py; matching build IDs: 512ae734d6c17c4ea642886a2c15f2f99305301400aca89ce6c572f7ea962b71
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.016541722929105163 | not recorded |
| call | passed | 0.5154258019756526 | not recorded |
| teardown | passed | 0.025772764114663005 | not recorded |

</details>

<a id="case-28"></a>

<details><summary>C28 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;mt&#95;sc&#95;002&#95;mixed&#95;history&#95;against&#95;independent&#95;model</summary>

- selftest: false; roles: random; scenario tags: MT-SC-002
- declared_native_seed: 871277; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissTrack; source: /home/piyan/XS/workspace/output/task-000004/workspace/ut&#95;project/dut/MissTrack/&#95;&#95;init&#95;&#95;.py; matching build IDs: 512ae734d6c17c4ea642886a2c15f2f99305301400aca89ce6c572f7ea962b71
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.05338518600910902 | not recorded |
| call | passed | 0.2213940022047609 | not recorded |
| teardown | passed | 0.034840847831219435 | not recorded |

</details>

<a id="case-29"></a>

<details><summary>C29 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;mt&#95;sc&#95;012&#95;victim&#95;and&#95;next&#95;victim&#95;history</summary>

- selftest: false; roles: random; scenario tags: MT-SC-012
- declared_native_seed: 871277; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissTrack; source: /home/piyan/XS/workspace/output/task-000004/workspace/ut&#95;project/dut/MissTrack/&#95;&#95;init&#95;&#95;.py; matching build IDs: 512ae734d6c17c4ea642886a2c15f2f99305301400aca89ce6c572f7ea962b71
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.017622942104935646 | not recorded |
| call | passed | 0.22699515707790852 | not recorded |
| teardown | passed | 0.023948712972924113 | not recorded |

</details>

<a id="case-30"></a>

<details><summary>C30 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;mt&#95;sc&#95;013&#95;invalidate&#95;masks&#95;and&#95;training&#95;suppression</summary>

- selftest: false; roles: random; scenario tags: MT-SC-013
- declared_native_seed: 871277; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissTrack; source: /home/piyan/XS/workspace/output/task-000004/workspace/ut&#95;project/dut/MissTrack/&#95;&#95;init&#95;&#95;.py; matching build IDs: 512ae734d6c17c4ea642886a2c15f2f99305301400aca89ce6c572f7ea962b71
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.016370102996006608 | not recorded |
| call | passed | 0.2546471569221467 | not recorded |
| teardown | passed | 0.021925186971202493 | not recorded |

</details>

<a id="case-31"></a>

<details><summary>C31 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;mt&#95;sc&#95;016&#95;round&#95;robin&#95;request&#95;subsets</summary>

- selftest: false; roles: random; scenario tags: MT-SC-016
- declared_native_seed: 871277; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissTrack; source: /home/piyan/XS/workspace/output/task-000004/workspace/ut&#95;project/dut/MissTrack/&#95;&#95;init&#95;&#95;.py; matching build IDs: 512ae734d6c17c4ea642886a2c15f2f99305301400aca89ce6c572f7ea962b71
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.013741997070610523 | not recorded |
| call | passed | 0.2722264521289617 | not recorded |
| teardown | passed | 0.023817967856302857 | not recorded |

</details>

### Run provenance and original artifacts

- Recorded runtime: python: /home/piyan/.venvs/ucagent/bin/python; toffee&#95;module: /home/piyan/.venvs/ucagent/lib/python3.12/site-packages/toffee/&#95;&#95;init&#95;&#95;.py; toffee&#95;version: 2.4.1; xcomm&#95;version: 2.1.0
- Recorded selection: keyword: ; markers: ; targets: tests
- Recorded exit code: 0 (not a hardware verdict)
- Source-map identity: files: 50; sha256: 67b637f9ff35ca6851796198cccc40b5080d1b341bd8d14410335005a50b2521
- Receipt signature: a66defe3580bdd88a8eba412f084211a92aa3743868a2a8a58a9dee9f5aec8c6

The receipt and manifest retain source hashes and build identities. Equal requested or declared seeds do not establish identical native stimulus across versions.

- [results/20261225T123530Z-f9f74f5b/cases.json](../results/20261225T123530Z-f9f74f5b/cases.json)
- [results/20261225T123530Z-f9f74f5b/junit.xml](../results/20261225T123530Z-f9f74f5b/junit.xml)
- [results/20261225T123530Z-f9f74f5b/manifest.json](../results/20261225T123530Z-f9f74f5b/manifest.json)
- [results/20261225T123530Z-f9f74f5b/receipt.json](../results/20261225T123530Z-f9f74f5b/receipt.json)
- [results/20261225T123530Z-f9f74f5b/stderr.log](../results/20261225T123530Z-f9f74f5b/stderr.log)
- [results/20261225T123530Z-f9f74f5b/stdout.log](../results/20261225T123530Z-f9f74f5b/stdout.log)

<!-- toffee-ut-summary:end -->
