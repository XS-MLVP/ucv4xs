
# Verification report

## 本轮验证结论与范围

本任务在 `ut_project` 中为 DUT `BitMapFreeList` 建立 Toffee UT 环境并执行完整配置范围验证。当前交付结论为 **INCOMPLETE（未达到硬件验收）**：已执行用例在推断判据下通过，但独立规格仍缺失，且存在未执行的排除场景，因此不能宣称 DUT 硬件 PASS。

### 已交付与实测范围

- 当前签名全量为 `results/20261225T164844Z-25be79cd`（order 125，full_selection=true，requested seed 994930，构建 `31944407ac396da1954fdc6abf117b5af6b0585ba8dcc68d2755b21ceb7b55e5`），与生成摘要及 `delivery-summary.json` 一致；原始判定与逐例明细以生成区及 `../results/20261225T164844Z-25be79cd/` 原件为准。
- 本轮配置覆盖 51 个节点（29 个功能节点 = 6 个 API 最小事务 + 20 个场景定向 + 3 个 `@pytest.mark.random` 随机节点；22 个环境/API/checker 自检节点），23 个 active 验证场景均由带 `@pytest.mark.scenario` 的真实 DUT 通过节点覆盖，`missing_scenarios` 为空；3 个 random 节点声明 seed=994930 与回执 requested seed 一致。
- 功能覆盖：`functional-coverage.json` 中 8 个正式组均 `goal_met=true`、`coverage=100%`、`collection_complete=true`、`has_illegal=false`，manual 采样无回退。
- 原生覆盖：已要求、已采集并完成审阅（`review state: complete`）。原始命中 line 75/77、branch 15/16、toggle 2076/2080；7 个零点（2 个生成 wrapper finish stub、1 个 initial reset-else、4 个结构性恒 0 位）均按当前构建登记为 `justified`，有效覆盖率 line/branch/toggle 均为 100%，阈值均满足。审阅明细见 `reviews/BitMapFreeList-stage-evidence.md` 与覆盖产物。

### 已知缺口与残余

- `BMF-CONTRACT` 保持 open，全部 7 条要求（BMF-RESET、BMF-ALLOC、BMF-CAPACITY、BMF-REFILL、BMF-OVERLAP、BMF-WRAP、BMF-CONTRACT）及对应 oracle 均为 inferred，缺少启动时提供且未变化的独立 confirmed 规格；旧基线文档与当前单 top BitMapFreeList RTL 冲突。
- 4 个场景未执行且保持排除：`S-CONTRACT-SOURCE-GAP`（deferred，需独立规格）、`S-OOD-OVERALLOC`、`S-OOD-FREEBITMAP`、`S-OOD-UPPER-BLOCK`（非法输入域或出域）。
- 静态候选残余：`S-TIMING-1` 为 unconfirmed，`S-ASSERT-1` 为 out-of-domain，其余 `S-WRAP-1`、`S-REFILL-ORDER-1`、`S-CALLER-1` 由当前全量反证为 ruled-out；详见 `reviews/BitMapFreeList-static-review.md`。
- 当前签名全量 0 个失败节点，因此未创建 CASE 目录或缺陷报告；若后续出现真实 FAIL/INCOMPLETE，需按逐例 CASE 报告对账。

### 设施状态与下一步

- 设施状态：环境、模型、checker、覆盖与测试入口均已接通并在自检节点通过；当前无未解决的验证设施错误。
- 下一步：请用户/设计负责人提供并确认当前 BitMapFreeList 基线的独立规格，以关闭 `BMF-CONTRACT`、重核全部 inferred oracle 与 `S-TIMING-1`；之后按变更影响复跑并重审覆盖，才可评估硬件通过。

<!-- toffee-ut-summary:start -->

## ToffeeUT result

**Delivery status: INCOMPLETE**

- Run: [results/20261225T164844Z-25be79cd](../results/20261225T164844Z-25be79cd)
- Full selection: true; requested seed: 994930
- Full machine evidence: [delivery-summary.json](delivery-summary.json)

Counts are exact pytest nodeids. Non-selftest means functional-candidate selection, not proof of implementation or checking. Exit code 0 and coverage hits are not hardware PASS.

| Case population | Total | Raw outcomes |
|---|---:|---|
| all | 51 | PASS: 51 |
| functional | 29 | PASS: 29 |
| selftest | 22 | PASS: 22 |

### Scope and evidence gaps

- Unconfirmed requirements: BMF-RESET, BMF-ALLOC, BMF-CAPACITY, BMF-REFILL, BMF-OVERLAP, BMF-WRAP, BMF-CONTRACT
- Scope exclusions: S-CONTRACT-SOURCE-GAP, S-OOD-OVERALLOC, S-OOD-FREEBITMAP, S-OOD-UPPER-BLOCK, static:S-ASSERT-1, static:S-TIMING-1
- Static candidates: id: S-ASSERT-1; source: BitMapFreeList/FreeList.scala; status: out-of-domain, id: S-TIMING-1; source: BitMapFreeList/FreeList.scala; status: unconfirmed, id: S-WRAP-1; source: BitMapFreeList/BitMapFreeList.sv; status: ruled-out, id: S-REFILL-ORDER-1; source: BitMapFreeList/BitMapFreeList.sv; status: ruled-out, id: S-CALLER-1; source: BitMapFreeList/LoadQueueRAR.scala; status: ruled-out

Functional coverage target met: true. Native coverage required: true; review state: complete.

| Native metric | Collection | Hit / found | Zero points | Raw | Effective | Justified | Optional gaps | Target |
|---|---|---:|---:|---:|---:|---:|---:|---|
| line | collected | 75 / 77 | 2 | 97.40% | 100.00% | 2 | 0 | 99% (met) |
| branch | collected | 15 / 16 | 1 | 93.75% | 100.00% | 1 | 0 | 99% (met) |
| toggle | collected | 2076 / 2080 | 4 | 99.81% | 100.00% | 4 | 0 | 90% (met) |

Coverage artifacts: [/home/piyan/XS/workspace/output/task-000022/workspace/ut&#95;project/results/20261225T164844Z-25be79cd/functional-coverage.json](../results/20261225T164844Z-25be79cd/functional-coverage.json); [/home/piyan/XS/workspace/output/task-000022/workspace/ut&#95;project/results/20261225T164844Z-25be79cd/coverage.html](../results/20261225T164844Z-25be79cd/coverage.html); [/home/piyan/XS/workspace/output/task-000022/workspace/ut&#95;project/results/20261225T164844Z-25be79cd/native/31944407ac396da1954fdc6abf117b5af6b0585ba8dcc68d2755b21ceb7b55e5/coverage.dat](../results/20261225T164844Z-25be79cd/native/31944407ac396da1954fdc6abf117b5af6b0585ba8dcc68d2755b21ceb7b55e5/coverage.dat)

### Scenario-to-case traceability

Each row is a planned contract. Matches are non-selftest cases with a tagged, passed/failed call phase, not proof of native execution or field checking. Raw outcomes are not requirement verdicts; rows can share nodeids.

Maintained contracts: [design](spec/design/BitMapFreeList.md); [verification](spec/verification/BitMapFreeList.md); [manual reviews](reviews).

| Scenario | Requirement / basis | Source | Scope / reason | Call-phase cases | Raw outcomes |
|---|---|---|---|---|---|
| S-ALLOC-COUNT0 | BMF-ALLOC / inferred | [BitMapFreeList/FreeList.scala&#35;L50-L57; BitMapFreeList/FreeList.scala&#35;L100-L106](../../BitMapFreeList/FreeList.scala#L50-L57%3B%20BitMapFreeList%2FFreeList.scala%23L100-L106) | active | [C11](#case-11) | PASS: 1 |
| S-ALLOC-COUNT1 | BMF-ALLOC / inferred | [BitMapFreeList/FreeList.scala&#35;L50-L57; BitMapFreeList/FreeList.scala&#35;L100-L106](../../BitMapFreeList/FreeList.scala#L50-L57%3B%20BitMapFreeList%2FFreeList.scala%23L100-L106) | active | [C12](#case-12), [C32](#case-32) | PASS: 2 |
| S-ALLOC-COUNT2 | BMF-ALLOC / inferred | [BitMapFreeList/FreeList.scala&#35;L50-L57; BitMapFreeList/FreeList.scala&#35;L100-L106](../../BitMapFreeList/FreeList.scala#L50-L57%3B%20BitMapFreeList%2FFreeList.scala%23L100-L106) | active | [C13](#case-13) | PASS: 1 |
| S-ALLOC-COUNT3 | BMF-ALLOC / inferred | [BitMapFreeList/FreeList.scala&#35;L50-L57; BitMapFreeList/FreeList.scala&#35;L100-L106](../../BitMapFreeList/FreeList.scala#L50-L57%3B%20BitMapFreeList%2FFreeList.scala%23L100-L106) | active | [C14](#case-14) | PASS: 1 |
| S-CAPACITY-FULL | BMF-CAPACITY / inferred | [BitMapFreeList/FreeList.scala&#35;L53-L57; BitMapFreeList/BitMapFreeList.sv&#35;L2649-L2651](../../BitMapFreeList/FreeList.scala#L53-L57%3B%20BitMapFreeList%2FBitMapFreeList.sv%23L2649-L2651) | active | [C33](#case-33) | PASS: 1 |
| S-CAPACITY-ONE | BMF-CAPACITY / inferred | [BitMapFreeList/FreeList.scala&#35;L53-L57; BitMapFreeList/BitMapFreeList.sv&#35;L2649-L2651](../../BitMapFreeList/FreeList.scala#L53-L57%3B%20BitMapFreeList%2FBitMapFreeList.sv%23L2649-L2651) | active | [C34](#case-34) | PASS: 1 |
| S-CAPACITY-THREE | BMF-CAPACITY / inferred | [BitMapFreeList/FreeList.scala&#35;L53-L57; BitMapFreeList/BitMapFreeList.sv&#35;L2649-L2651](../../BitMapFreeList/FreeList.scala#L53-L57%3B%20BitMapFreeList%2FBitMapFreeList.sv%23L2649-L2651) | active | [C35](#case-35) | PASS: 1 |
| S-CAPACITY-TWO | BMF-CAPACITY / inferred | [BitMapFreeList/FreeList.scala&#35;L53-L57; BitMapFreeList/BitMapFreeList.sv&#35;L2649-L2651](../../BitMapFreeList/FreeList.scala#L53-L57%3B%20BitMapFreeList%2FBitMapFreeList.sv%23L2649-L2651) | active | [C36](#case-36) | PASS: 1 |
| S-CAPACITY-ZERO | BMF-CAPACITY / inferred | [BitMapFreeList/FreeList.scala&#35;L53-L57; BitMapFreeList/BitMapFreeList.sv&#35;L2649-L2651](../../BitMapFreeList/FreeList.scala#L53-L57%3B%20BitMapFreeList%2FBitMapFreeList.sv%23L2649-L2651) | active | [C37](#case-37) | PASS: 1 |
| S-CONTRACT-SOURCE-GAP | BMF-CONTRACT / open | [pending-owner-confirmation](../../pending-owner-confirmation) | deferred / BMF-CONTRACT 为 open，缺少独立 confirmed 来源；旧基线文档 design&#95;&#95;freelist.md 等与当前单 top BitMapFreeList RTL 在端口和语义上冲突；需用户或设计负责人确认目标语义或提供对应基线规格；由用户与设计负责人承接，关闭条件为取得独立规格并重核 oracle。 | No matching call-phase candidates recorded | — |
| S-OOD-FREEBITMAP | BMF-REFILL / inferred | [BitMapFreeList/FreeList.scala&#35;L62-L99; BitMapFreeList/FreeList.scala&#35;L107-L110](../../BitMapFreeList/FreeList.scala#L62-L99%3B%20BitMapFreeList%2FFreeList.scala%23L107-L110) | out-of-domain / 非法输入域；reservedMask 与 freeBitmap 一致性由调用者保证（FreeList.scala:120），导出 SV 无断言；由调用者与上层承接。 | No matching call-phase candidates recorded | — |
| S-OOD-OVERALLOC | BMF-ALLOC / inferred | [BitMapFreeList/FreeList.scala&#35;L50-L57; BitMapFreeList/FreeList.scala&#35;L100-L106](../../BitMapFreeList/FreeList.scala#L50-L57%3B%20BitMapFreeList%2FFreeList.scala%23L100-L106) | out-of-domain / 非法输入域；调用者 LoadQueueRAR 以 PopCount(acceptedVec) 且仅在 canAllocate(offset) 为真时确认，DUT 导出 RTL 无 XSError 断言捕获；非法域由调用者与上层承接，不用于追覆盖率。 | No matching call-phase candidates recorded | — |
| S-OOD-UPPER-BLOCK | BMF-CONTRACT / open | [pending-owner-confirmation](../../pending-owner-confirmation) | out-of-domain / 出域；当前工作区只有单 top BitMapFreeList（96/3），上层集成与旧文档变体不在本层责任；由 LoadQueueRAR 父块及对应基线验证承接。 | No matching call-phase candidates recorded | — |
| S-OVERLAP-FULL | BMF-OVERLAP / inferred | [BitMapFreeList/FreeList.scala&#35;L86-L110; BitMapFreeList/BitMapFreeList.sv&#35;L2591-L2601](../../BitMapFreeList/FreeList.scala#L86-L110%3B%20BitMapFreeList%2FBitMapFreeList.sv%23L2591-L2601) | active | [C29](#case-29), [C38](#case-38), [C39](#case-39) | PASS: 3 |
| S-OVERLAP-ROOM | BMF-OVERLAP / inferred | [BitMapFreeList/FreeList.scala&#35;L86-L110; BitMapFreeList/BitMapFreeList.sv&#35;L2591-L2601](../../BitMapFreeList/FreeList.scala#L86-L110%3B%20BitMapFreeList%2FBitMapFreeList.sv%23L2591-L2601) | active | [C29](#case-29), [C40](#case-40) | PASS: 2 |
| S-OVERLAP-SUSTAIN | BMF-OVERLAP / inferred | [BitMapFreeList/FreeList.scala&#35;L86-L110; BitMapFreeList/BitMapFreeList.sv&#35;L2591-L2601](../../BitMapFreeList/FreeList.scala#L86-L110%3B%20BitMapFreeList%2FBitMapFreeList.sv%23L2591-L2601) | active | [C29](#case-29), [C41](#case-41) | PASS: 2 |
| S-REFILL-DEDUP-RESERVED | BMF-REFILL / inferred | [BitMapFreeList/FreeList.scala&#35;L62-L99; BitMapFreeList/FreeList.scala&#35;L107-L110](../../BitMapFreeList/FreeList.scala#L62-L99%3B%20BitMapFreeList%2FFreeList.scala%23L107-L110) | active | [C29](#case-29), [C43](#case-43) | PASS: 2 |
| S-REFILL-FULL-SUPPRESS | BMF-REFILL / inferred | [BitMapFreeList/FreeList.scala&#35;L62-L99; BitMapFreeList/FreeList.scala&#35;L107-L110](../../BitMapFreeList/FreeList.scala#L62-L99%3B%20BitMapFreeList%2FFreeList.scala%23L107-L110) | active | [C29](#case-29), [C44](#case-44) | PASS: 2 |
| S-REFILL-HIGH-BOUNDARY | BMF-REFILL / inferred | [BitMapFreeList/FreeList.scala&#35;L62-L99; BitMapFreeList/FreeList.scala&#35;L107-L110](../../BitMapFreeList/FreeList.scala#L62-L99%3B%20BitMapFreeList%2FFreeList.scala%23L107-L110) | active | [C29](#case-29), [C45](#case-45) | PASS: 2 |
| S-REFILL-MULTI-ASC | BMF-REFILL / inferred | [BitMapFreeList/FreeList.scala&#35;L62-L99; BitMapFreeList/FreeList.scala&#35;L107-L110](../../BitMapFreeList/FreeList.scala#L62-L99%3B%20BitMapFreeList%2FFreeList.scala%23L107-L110) | active | [C29](#case-29), [C46](#case-46), [C42](#case-42) | PASS: 3 |
| S-REFILL-NEXT-CYCLE | BMF-REFILL / inferred | [BitMapFreeList/FreeList.scala&#35;L62-L99; BitMapFreeList/FreeList.scala&#35;L107-L110](../../BitMapFreeList/FreeList.scala#L62-L99%3B%20BitMapFreeList%2FFreeList.scala%23L107-L110) | active | [C15](#case-15), [C29](#case-29) | PASS: 2 |
| S-REFILL-SINGLE-LOW | BMF-REFILL / inferred | [BitMapFreeList/FreeList.scala&#35;L62-L99; BitMapFreeList/FreeList.scala&#35;L107-L110](../../BitMapFreeList/FreeList.scala#L62-L99%3B%20BitMapFreeList%2FFreeList.scala%23L107-L110) | active | [C29](#case-29), [C47](#case-47) | PASS: 2 |
| S-RESET-INIT | BMF-RESET / inferred | [BitMapFreeList/FreeList.scala&#35;L40-L49; BitMapFreeList/BitMapFreeList.sv&#35;L2541-L2553](../../BitMapFreeList/FreeList.scala#L40-L49%3B%20BitMapFreeList%2FBitMapFreeList.sv%23L2541-L2553) | active | [C16](#case-16) | PASS: 1 |
| S-RESET-MIDOP | BMF-RESET / inferred | [BitMapFreeList/FreeList.scala&#35;L40-L49; BitMapFreeList/BitMapFreeList.sv&#35;L2541-L2553](../../BitMapFreeList/FreeList.scala#L40-L49%3B%20BitMapFreeList%2FBitMapFreeList.sv%23L2541-L2553) | active | [C30](#case-30), [C48](#case-48) | PASS: 2 |
| S-WRAP-EDGE-SLOTS | BMF-WRAP / inferred | [BitMapFreeList/FreeList.scala&#35;L27-L29; BitMapFreeList/FreeList.scala&#35;L41-L51; BitMapFreeList/FreeList.scala&#35;L94-L102](../../BitMapFreeList/FreeList.scala#L27-L29%3B%20BitMapFreeList%2FFreeList.scala%23L41-L51%3B%20BitMapFreeList%2FFreeList.scala%23L94-L102) | active | [C31](#case-31), [C49](#case-49) | PASS: 2 |
| S-WRAP-MULTI-ROUND | BMF-WRAP / inferred | [BitMapFreeList/FreeList.scala&#35;L27-L29; BitMapFreeList/FreeList.scala&#35;L41-L51; BitMapFreeList/FreeList.scala&#35;L94-L102](../../BitMapFreeList/FreeList.scala#L27-L29%3B%20BitMapFreeList%2FFreeList.scala%23L41-L51%3B%20BitMapFreeList%2FFreeList.scala%23L94-L102) | active | [C31](#case-31), [C50](#case-50) | PASS: 2 |
| S-WRAP-RING-ROTATE | BMF-WRAP / inferred | [BitMapFreeList/FreeList.scala&#35;L27-L29; BitMapFreeList/FreeList.scala&#35;L41-L51; BitMapFreeList/FreeList.scala&#35;L94-L102](../../BitMapFreeList/FreeList.scala#L27-L29%3B%20BitMapFreeList%2FFreeList.scala%23L41-L51%3B%20BitMapFreeList%2FFreeList.scala%23L94-L102) | active | [C31](#case-31), [C51](#case-51) | PASS: 2 |

### Bug / issue records

Failed case count: 0. Current-run issue record count: 0. Independent root-cause count: not established. Each current failure needs its own CASE report.

### Detailed cases

Look up the exact nodeid in [cases.json](../results/20261225T164844Z-25be79cd/cases.json) for full phase fields, capture text and truncation counts. Scenario tags refer to the planned contracts above. Implementation status, accepted stimulus, actual comparisons and per-UID completion are not established by this run receipt. Captured messages are not parsed into comparisons, completion or effective seed evidence. Waveform links do not prove analysis or continued file availability.

<a id="case-1"></a>

<details><summary>C1 · PASS · tests/test&#95;api&#95;contract&#95;selftest.py::test&#95;candidate&#95;snapshot&#95;strict&#95;port&#95;fields</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00012467498891055584 | not recorded |
| call | passed | 0.0003950330428779125 | not recorded |
| teardown | passed | 0.00011629192158579826 | not recorded |

</details>

<a id="case-2"></a>

<details><summary>C2 · PASS · tests/test&#95;api&#95;contract&#95;selftest.py::test&#95;env&#95;complete&#95;rejects&#95;wrong&#95;expected</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 994930; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList; source: /home/piyan/XS/workspace/output/task-000022/workspace/ut&#95;project/dut/BitMapFreeList/&#95;&#95;init&#95;&#95;.py; matching build IDs: 31944407ac396da1954fdc6abf117b5af6b0585ba8dcc68d2755b21ceb7b55e5

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.013025938998907804 | not recorded |
| call | passed | 0.004054485121741891 | not recorded |
| teardown | passed | 0.018404558999463916 | not recorded |

</details>

<a id="case-3"></a>

<details><summary>C3 · PASS · tests/test&#95;api&#95;contract&#95;selftest.py::test&#95;env&#95;launch&#95;rejects&#95;bad&#95;fields&#95;and&#95;domain&#95;before&#95;clock</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 994930; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList; source: /home/piyan/XS/workspace/output/task-000022/workspace/ut&#95;project/dut/BitMapFreeList/&#95;&#95;init&#95;&#95;.py; matching build IDs: 31944407ac396da1954fdc6abf117b5af6b0585ba8dcc68d2755b21ceb7b55e5

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.016519427066668868 | not recorded |
| call | passed | 0.004107536980882287 | not recorded |
| teardown | passed | 0.019829761004075408 | not recorded |

</details>

<a id="case-4"></a>

<details><summary>C4 · PASS · tests/test&#95;api&#95;contract&#95;selftest.py::test&#95;env&#95;launch&#95;without&#95;accept&#95;rejected&#95;by&#95;finish</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 994930; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList; source: /home/piyan/XS/workspace/output/task-000022/workspace/ut&#95;project/dut/BitMapFreeList/&#95;&#95;init&#95;&#95;.py; matching build IDs: 31944407ac396da1954fdc6abf117b5af6b0585ba8dcc68d2755b21ceb7b55e5

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01835166593082249 | not recorded |
| call | passed | 0.004791182931512594 | not recorded |
| teardown | passed | 0.020338631002232432 | not recorded |

</details>

<a id="case-5"></a>

<details><summary>C5 · PASS · tests/test&#95;api&#95;contract&#95;selftest.py::test&#95;env&#95;response&#95;without&#95;complete&#95;rejected&#95;by&#95;finish</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 994930; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList; source: /home/piyan/XS/workspace/output/task-000022/workspace/ut&#95;project/dut/BitMapFreeList/&#95;&#95;init&#95;&#95;.py; matching build IDs: 31944407ac396da1954fdc6abf117b5af6b0585ba8dcc68d2755b21ceb7b55e5

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.013761377893388271 | not recorded |
| call | passed | 0.0037648589350283146 | not recorded |
| teardown | passed | 0.01828551501967013 | not recorded |

</details>

<a id="case-6"></a>

<details><summary>C6 · PASS · tests/test&#95;api&#95;contract&#95;selftest.py::test&#95;env&#95;transaction&#95;stages&#95;positive</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 994930; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList; source: /home/piyan/XS/workspace/output/task-000022/workspace/ut&#95;project/dut/BitMapFreeList/&#95;&#95;init&#95;&#95;.py; matching build IDs: 31944407ac396da1954fdc6abf117b5af6b0585ba8dcc68d2755b21ceb7b55e5

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.025687631918117404 | not recorded |
| call | passed | 0.00497132888995111 | not recorded |
| teardown | passed | 0.020676783984526992 | not recorded |

</details>

<a id="case-7"></a>

<details><summary>C7 · PASS · tests/test&#95;api&#95;contract&#95;selftest.py::test&#95;request&#95;from&#95;fields&#95;rejects&#95;unknown&#95;and&#95;missing</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0003328421153128147 | not recorded |
| call | passed | 0.000494855921715498 | not recorded |
| teardown | passed | 0.00031505804508924484 | not recorded |

</details>

<a id="case-8"></a>

<details><summary>C8 · PASS · tests/test&#95;api&#95;contract&#95;selftest.py::test&#95;request&#95;legal&#95;domain&#95;relations</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0002025251742452383 | not recorded |
| call | passed | 0.0005456691142171621 | not recorded |
| teardown | passed | 0.00014117499813437462 | not recorded |

</details>

<a id="case-9"></a>

<details><summary>C9 · PASS · tests/test&#95;api&#95;contract&#95;selftest.py::test&#95;transaction&#95;lifecycle&#95;rejects&#95;stage&#95;confusion</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00013062707148492336 | not recorded |
| call | passed | 0.0005587241612374783 | not recorded |
| teardown | passed | 0.0001257290132343769 | not recorded |

</details>

<a id="case-10"></a>

<details><summary>C10 · PASS · tests/test&#95;api&#95;contract&#95;selftest.py::test&#95;transaction&#95;rejects&#95;mismatched&#95;sampled&#95;request</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00013646995648741722 | not recorded |
| call | passed | 0.0002612841781228781 | not recorded |
| teardown | passed | 0.00013482198119163513 | not recorded |

</details>

<a id="case-11"></a>

<details><summary>C11 · PASS · tests/test&#95;api&#95;minimal&#95;transactions.py::test&#95;api&#95;a&#95;alloc&#95;count0</summary>

- selftest: false; roles: api; scenario tags: S-ALLOC-COUNT0
- declared_native_seed: 994930; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList; source: /home/piyan/XS/workspace/output/task-000022/workspace/ut&#95;project/dut/BitMapFreeList/&#95;&#95;init&#95;&#95;.py; matching build IDs: 31944407ac396da1954fdc6abf117b5af6b0585ba8dcc68d2755b21ceb7b55e5
- Waveform: [results/20261225T164844Z-25be79cd/waveforms/main/dut-1.fst](../results/20261225T164844Z-25be79cd/waveforms/main/dut-1.fst); DUT: class: DUTBitMapFreeList; source: /home/piyan/XS/workspace/output/task-000022/workspace/ut&#95;project/dut/BitMapFreeList/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.014655944891273975 | not recorded |
| call | passed | 0.0035405990201979876 | not recorded |
| teardown | passed | 0.03171144286170602 | not recorded |

</details>

<a id="case-12"></a>

<details><summary>C12 · PASS · tests/test&#95;api&#95;minimal&#95;transactions.py::test&#95;api&#95;a&#95;alloc&#95;count1</summary>

- selftest: false; roles: api; scenario tags: S-ALLOC-COUNT1
- declared_native_seed: 994930; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList; source: /home/piyan/XS/workspace/output/task-000022/workspace/ut&#95;project/dut/BitMapFreeList/&#95;&#95;init&#95;&#95;.py; matching build IDs: 31944407ac396da1954fdc6abf117b5af6b0585ba8dcc68d2755b21ceb7b55e5
- Waveform: [results/20261225T164844Z-25be79cd/waveforms/main/dut-2.fst](../results/20261225T164844Z-25be79cd/waveforms/main/dut-2.fst); DUT: class: DUTBitMapFreeList; source: /home/piyan/XS/workspace/output/task-000022/workspace/ut&#95;project/dut/BitMapFreeList/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.019861628068611026 | not recorded |
| call | passed | 0.005157194100320339 | not recorded |
| teardown | passed | 0.029228403000161052 | not recorded |

</details>

<a id="case-13"></a>

<details><summary>C13 · PASS · tests/test&#95;api&#95;minimal&#95;transactions.py::test&#95;api&#95;a&#95;alloc&#95;count2</summary>

- selftest: false; roles: api; scenario tags: S-ALLOC-COUNT2
- declared_native_seed: 994930; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList; source: /home/piyan/XS/workspace/output/task-000022/workspace/ut&#95;project/dut/BitMapFreeList/&#95;&#95;init&#95;&#95;.py; matching build IDs: 31944407ac396da1954fdc6abf117b5af6b0585ba8dcc68d2755b21ceb7b55e5
- Waveform: [results/20261225T164844Z-25be79cd/waveforms/main/dut-3.fst](../results/20261225T164844Z-25be79cd/waveforms/main/dut-3.fst); DUT: class: DUTBitMapFreeList; source: /home/piyan/XS/workspace/output/task-000022/workspace/ut&#95;project/dut/BitMapFreeList/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01993972505442798 | not recorded |
| call | passed | 0.00456029805354774 | not recorded |
| teardown | passed | 0.02896076487377286 | not recorded |

</details>

<a id="case-14"></a>

<details><summary>C14 · PASS · tests/test&#95;api&#95;minimal&#95;transactions.py::test&#95;api&#95;a&#95;alloc&#95;count3</summary>

- selftest: false; roles: api; scenario tags: S-ALLOC-COUNT3
- declared_native_seed: 994930; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList; source: /home/piyan/XS/workspace/output/task-000022/workspace/ut&#95;project/dut/BitMapFreeList/&#95;&#95;init&#95;&#95;.py; matching build IDs: 31944407ac396da1954fdc6abf117b5af6b0585ba8dcc68d2755b21ceb7b55e5
- Waveform: [results/20261225T164844Z-25be79cd/waveforms/main/dut-4.fst](../results/20261225T164844Z-25be79cd/waveforms/main/dut-4.fst); DUT: class: DUTBitMapFreeList; source: /home/piyan/XS/workspace/output/task-000022/workspace/ut&#95;project/dut/BitMapFreeList/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.020156418904662132 | not recorded |
| call | passed | 0.005704540992155671 | not recorded |
| teardown | passed | 0.029554461129009724 | not recorded |

</details>

<a id="case-15"></a>

<details><summary>C15 · PASS · tests/test&#95;api&#95;minimal&#95;transactions.py::test&#95;api&#95;a&#95;refill&#95;next</summary>

- selftest: false; roles: api; scenario tags: S-REFILL-NEXT-CYCLE
- declared_native_seed: 994930; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList; source: /home/piyan/XS/workspace/output/task-000022/workspace/ut&#95;project/dut/BitMapFreeList/&#95;&#95;init&#95;&#95;.py; matching build IDs: 31944407ac396da1954fdc6abf117b5af6b0585ba8dcc68d2755b21ceb7b55e5
- Waveform: [results/20261225T164844Z-25be79cd/waveforms/main/dut-5.fst](../results/20261225T164844Z-25be79cd/waveforms/main/dut-5.fst); DUT: class: DUTBitMapFreeList; source: /home/piyan/XS/workspace/output/task-000022/workspace/ut&#95;project/dut/BitMapFreeList/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01610732707194984 | not recorded |
| call | passed | 0.006348396884277463 | not recorded |
| teardown | passed | 0.024599686032161117 | not recorded |

</details>

<a id="case-16"></a>

<details><summary>C16 · PASS · tests/test&#95;api&#95;minimal&#95;transactions.py::test&#95;api&#95;a&#95;reset&#95;init</summary>

- selftest: false; roles: api; scenario tags: S-RESET-INIT
- declared_native_seed: 994930; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList; source: /home/piyan/XS/workspace/output/task-000022/workspace/ut&#95;project/dut/BitMapFreeList/&#95;&#95;init&#95;&#95;.py; matching build IDs: 31944407ac396da1954fdc6abf117b5af6b0585ba8dcc68d2755b21ceb7b55e5
- Waveform: [results/20261225T164844Z-25be79cd/waveforms/main/dut-0.fst](../results/20261225T164844Z-25be79cd/waveforms/main/dut-0.fst); DUT: class: DUTBitMapFreeList; source: /home/piyan/XS/workspace/output/task-000022/workspace/ut&#95;project/dut/BitMapFreeList/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01499995682388544 | not recorded |
| call | passed | 0.002953951945528388 | not recorded |
| teardown | passed | 0.022617016918957233 | not recorded |

</details>

<a id="case-17"></a>

<details><summary>C17 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;bundle&#95;contract&#95;rejects&#95;missing&#95;port&#95;and&#95;claim&#95;conflict</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00012276507914066315 | not recorded |
| call | passed | 0.0004918379709124565 | not recorded |
| teardown | passed | 0.00011701206676661968 | not recorded |

</details>

<a id="case-18"></a>

<details><summary>C18 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;finish&#95;rejects&#95;zero&#95;comparison</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00013440498150885105 | not recorded |
| call | passed | 0.00024531595408916473 | not recorded |
| teardown | passed | 0.00012980704195797443 | not recorded |

</details>

<a id="case-19"></a>

<details><summary>C19 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;masks&#95;dont&#95;care&#95;slot</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0001309600193053484 | not recorded |
| call | passed | 0.0002226610668003559 | not recorded |
| teardown | passed | 0.00011913315393030643 | not recorded |

</details>

<a id="case-20"></a>

<details><summary>C20 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;rejects&#95;noncontiguous&#95;can&#95;allocate</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00012175110168755054 | not recorded |
| call | passed | 0.0002401568926870823 | not recorded |
| teardown | passed | 0.00012108287774026394 | not recorded |

</details>

<a id="case-21"></a>

<details><summary>C21 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;rejects&#95;overallocated&#95;request</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00012546288780868053 | not recorded |
| call | passed | 0.00028266990557312965 | not recorded |
| teardown | passed | 0.00011800602078437805 | not recorded |

</details>

<a id="case-22"></a>

<details><summary>C22 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;rejects&#95;wrong&#95;slot&#95;expected</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0002056690864264965 | not recorded |
| call | passed | 0.0005332350265234709 | not recorded |
| teardown | passed | 0.00013114186003804207 | not recorded |

</details>

<a id="case-23"></a>

<details><summary>C23 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;duplicate&#95;driver&#95;claim&#95;rejected</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 994930; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList; source: /home/piyan/XS/workspace/output/task-000022/workspace/ut&#95;project/dut/BitMapFreeList/&#95;&#95;init&#95;&#95;.py; matching build IDs: 31944407ac396da1954fdc6abf117b5af6b0585ba8dcc68d2755b21ceb7b55e5

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.012848646845668554 | not recorded |
| call | passed | 0.0013019219040870667 | not recorded |
| teardown | passed | 0.018250677967444062 | not recorded |

</details>

<a id="case-24"></a>

<details><summary>C24 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;finish&#95;rejects&#95;unchecked&#95;accepted&#95;cycle</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 994930; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList; source: /home/piyan/XS/workspace/output/task-000022/workspace/ut&#95;project/dut/BitMapFreeList/&#95;&#95;init&#95;&#95;.py; matching build IDs: 31944407ac396da1954fdc6abf117b5af6b0585ba8dcc68d2755b21ceb7b55e5

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.015567261958494782 | not recorded |
| call | passed | 0.004655651981011033 | not recorded |
| teardown | passed | 0.018928129924461246 | not recorded |

</details>

<a id="case-25"></a>

<details><summary>C25 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;fixture&#95;positive&#95;chain</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 994930; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList; source: /home/piyan/XS/workspace/output/task-000022/workspace/ut&#95;project/dut/BitMapFreeList/&#95;&#95;init&#95;&#95;.py; matching build IDs: 31944407ac396da1954fdc6abf117b5af6b0585ba8dcc68d2755b21ceb7b55e5

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01578655792400241 | not recorded |
| call | passed | 0.004641216015443206 | not recorded |
| teardown | passed | 0.020038802875205874 | not recorded |

</details>

<a id="case-26"></a>

<details><summary>C26 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;wrong&#95;expected&#95;rejected&#95;at&#95;checkpoint</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 994930; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList; source: /home/piyan/XS/workspace/output/task-000022/workspace/ut&#95;project/dut/BitMapFreeList/&#95;&#95;init&#95;&#95;.py; matching build IDs: 31944407ac396da1954fdc6abf117b5af6b0585ba8dcc68d2755b21ceb7b55e5

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.017159224953502417 | not recorded |
| call | passed | 0.004890016047284007 | not recorded |
| teardown | passed | 0.021334122167900205 | not recorded |

</details>

<a id="case-27"></a>

<details><summary>C27 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;transaction&#95;encoding&#95;rejects&#95;out&#95;of&#95;range</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00012202211655676365 | not recorded |
| call | passed | 0.00019075488671660423 | not recorded |
| teardown | passed | 0.0001229429617524147 | not recorded |

</details>

<a id="case-28"></a>

<details><summary>C28 · PASS · tests/test&#95;native&#95;dut&#95;fixture.py::test&#95;native&#95;dut&#95;fixture&#95;is&#95;real</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 994930; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList; source: /home/piyan/XS/workspace/output/task-000022/workspace/ut&#95;project/dut/BitMapFreeList/&#95;&#95;init&#95;&#95;.py; matching build IDs: 31944407ac396da1954fdc6abf117b5af6b0585ba8dcc68d2755b21ceb7b55e5

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.011596702970564365 | not recorded |
| call | passed | 0.00030522188171744347 | not recorded |
| teardown | passed | 0.2632649668958038 | not recorded |

</details>

<a id="case-29"></a>

<details><summary>C29 · PASS · tests/test&#95;random&#95;cases.py::test&#95;random&#95;mixed&#95;legal&#95;cycles</summary>

- selftest: false; roles: random; scenario tags: S-OVERLAP-FULL, S-OVERLAP-ROOM, S-OVERLAP-SUSTAIN, S-REFILL-DEDUP-RESERVED, S-REFILL-FULL-SUPPRESS, S-REFILL-HIGH-BOUNDARY, S-REFILL-MULTI-ASC, S-REFILL-NEXT-CYCLE, S-REFILL-SINGLE-LOW
- declared_native_seed: 994930; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList; source: /home/piyan/XS/workspace/output/task-000022/workspace/ut&#95;project/dut/BitMapFreeList/&#95;&#95;init&#95;&#95;.py; matching build IDs: 31944407ac396da1954fdc6abf117b5af6b0585ba8dcc68d2755b21ceb7b55e5
- Waveform: [results/20261225T164844Z-25be79cd/waveforms/main/dut-6.fst](../results/20261225T164844Z-25be79cd/waveforms/main/dut-6.fst); DUT: class: DUTBitMapFreeList; source: /home/piyan/XS/workspace/output/task-000022/workspace/ut&#95;project/dut/BitMapFreeList/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.013135865097865462 | not recorded |
| call | passed | 0.13008177489973605 | not recorded |
| teardown | passed | 0.02077799290418625 | not recorded |

</details>

<a id="case-30"></a>

<details><summary>C30 · PASS · tests/test&#95;random&#95;cases.py::test&#95;random&#95;reset&#95;midop</summary>

- selftest: false; roles: random; scenario tags: S-RESET-MIDOP
- declared_native_seed: 994930; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList; source: /home/piyan/XS/workspace/output/task-000022/workspace/ut&#95;project/dut/BitMapFreeList/&#95;&#95;init&#95;&#95;.py; matching build IDs: 31944407ac396da1954fdc6abf117b5af6b0585ba8dcc68d2755b21ceb7b55e5
- Waveform: [results/20261225T164844Z-25be79cd/waveforms/main/dut-8.fst](../results/20261225T164844Z-25be79cd/waveforms/main/dut-8.fst); DUT: class: DUTBitMapFreeList; source: /home/piyan/XS/workspace/output/task-000022/workspace/ut&#95;project/dut/BitMapFreeList/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0127561348490417 | not recorded |
| call | passed | 0.030692691914737225 | not recorded |
| teardown | passed | 0.019418877083808184 | not recorded |

</details>

<a id="case-31"></a>

<details><summary>C31 · PASS · tests/test&#95;random&#95;cases.py::test&#95;random&#95;wrap&#95;multiround</summary>

- selftest: false; roles: random; scenario tags: S-WRAP-EDGE-SLOTS, S-WRAP-MULTI-ROUND, S-WRAP-RING-ROTATE
- declared_native_seed: 994930; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList; source: /home/piyan/XS/workspace/output/task-000022/workspace/ut&#95;project/dut/BitMapFreeList/&#95;&#95;init&#95;&#95;.py; matching build IDs: 31944407ac396da1954fdc6abf117b5af6b0585ba8dcc68d2755b21ceb7b55e5
- Waveform: [results/20261225T164844Z-25be79cd/waveforms/main/dut-7.fst](../results/20261225T164844Z-25be79cd/waveforms/main/dut-7.fst); DUT: class: DUTBitMapFreeList; source: /home/piyan/XS/workspace/output/task-000022/workspace/ut&#95;project/dut/BitMapFreeList/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.013255198951810598 | not recorded |
| call | passed | 0.08076010993681848 | not recorded |
| teardown | passed | 0.018746111076325178 | not recorded |

</details>

<a id="case-32"></a>

<details><summary>C32 · PASS · tests/test&#95;scenario&#95;cases.py::test&#95;s&#95;alloc&#95;count1&#95;with&#95;two&#95;valid&#95;offers</summary>

- selftest: false; roles: —; scenario tags: S-ALLOC-COUNT1
- declared_native_seed: 994930; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList; source: /home/piyan/XS/workspace/output/task-000022/workspace/ut&#95;project/dut/BitMapFreeList/&#95;&#95;init&#95;&#95;.py; matching build IDs: 31944407ac396da1954fdc6abf117b5af6b0585ba8dcc68d2755b21ceb7b55e5
- Waveform: [results/20261225T164844Z-25be79cd/waveforms/main/dut-13.fst](../results/20261225T164844Z-25be79cd/waveforms/main/dut-13.fst); DUT: class: DUTBitMapFreeList; source: /home/piyan/XS/workspace/output/task-000022/workspace/ut&#95;project/dut/BitMapFreeList/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.012364549096673727 | not recorded |
| call | passed | 0.0059454001020640135 | not recorded |
| teardown | passed | 0.017233045073226094 | not recorded |

</details>

<a id="case-33"></a>

<details><summary>C33 · PASS · tests/test&#95;scenario&#95;cases.py::test&#95;s&#95;capacity&#95;full</summary>

- selftest: false; roles: —; scenario tags: S-CAPACITY-FULL
- declared_native_seed: 994930; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList; source: /home/piyan/XS/workspace/output/task-000022/workspace/ut&#95;project/dut/BitMapFreeList/&#95;&#95;init&#95;&#95;.py; matching build IDs: 31944407ac396da1954fdc6abf117b5af6b0585ba8dcc68d2755b21ceb7b55e5
- Waveform: [results/20261225T164844Z-25be79cd/waveforms/main/dut-15.fst](../results/20261225T164844Z-25be79cd/waveforms/main/dut-15.fst); DUT: class: DUTBitMapFreeList; source: /home/piyan/XS/workspace/output/task-000022/workspace/ut&#95;project/dut/BitMapFreeList/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.012335684150457382 | not recorded |
| call | passed | 0.004739919910207391 | not recorded |
| teardown | passed | 0.02937190909869969 | not recorded |

</details>

<a id="case-34"></a>

<details><summary>C34 · PASS · tests/test&#95;scenario&#95;cases.py::test&#95;s&#95;capacity&#95;one</summary>

- selftest: false; roles: —; scenario tags: S-CAPACITY-ONE
- declared_native_seed: 994930; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList; source: /home/piyan/XS/workspace/output/task-000022/workspace/ut&#95;project/dut/BitMapFreeList/&#95;&#95;init&#95;&#95;.py; matching build IDs: 31944407ac396da1954fdc6abf117b5af6b0585ba8dcc68d2755b21ceb7b55e5
- Waveform: [results/20261225T164844Z-25be79cd/waveforms/main/dut-11.fst](../results/20261225T164844Z-25be79cd/waveforms/main/dut-11.fst); DUT: class: DUTBitMapFreeList; source: /home/piyan/XS/workspace/output/task-000022/workspace/ut&#95;project/dut/BitMapFreeList/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.012826423160731792 | not recorded |
| call | passed | 0.004431228851899505 | not recorded |
| teardown | passed | 0.017962448066100478 | not recorded |

</details>

<a id="case-35"></a>

<details><summary>C35 · PASS · tests/test&#95;scenario&#95;cases.py::test&#95;s&#95;capacity&#95;three</summary>

- selftest: false; roles: —; scenario tags: S-CAPACITY-THREE
- declared_native_seed: 994930; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList; source: /home/piyan/XS/workspace/output/task-000022/workspace/ut&#95;project/dut/BitMapFreeList/&#95;&#95;init&#95;&#95;.py; matching build IDs: 31944407ac396da1954fdc6abf117b5af6b0585ba8dcc68d2755b21ceb7b55e5
- Waveform: [results/20261225T164844Z-25be79cd/waveforms/main/dut-14.fst](../results/20261225T164844Z-25be79cd/waveforms/main/dut-14.fst); DUT: class: DUTBitMapFreeList; source: /home/piyan/XS/workspace/output/task-000022/workspace/ut&#95;project/dut/BitMapFreeList/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.012686253059655428 | not recorded |
| call | passed | 0.004722143057733774 | not recorded |
| teardown | passed | 0.02152116014622152 | not recorded |

</details>

<a id="case-36"></a>

<details><summary>C36 · PASS · tests/test&#95;scenario&#95;cases.py::test&#95;s&#95;capacity&#95;two</summary>

- selftest: false; roles: —; scenario tags: S-CAPACITY-TWO
- declared_native_seed: 994930; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList; source: /home/piyan/XS/workspace/output/task-000022/workspace/ut&#95;project/dut/BitMapFreeList/&#95;&#95;init&#95;&#95;.py; matching build IDs: 31944407ac396da1954fdc6abf117b5af6b0585ba8dcc68d2755b21ceb7b55e5
- Waveform: [results/20261225T164844Z-25be79cd/waveforms/main/dut-12.fst](../results/20261225T164844Z-25be79cd/waveforms/main/dut-12.fst); DUT: class: DUTBitMapFreeList; source: /home/piyan/XS/workspace/output/task-000022/workspace/ut&#95;project/dut/BitMapFreeList/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.012283483985811472 | not recorded |
| call | passed | 0.004344206070527434 | not recorded |
| teardown | passed | 0.017252356046810746 | not recorded |

</details>

<a id="case-37"></a>

<details><summary>C37 · PASS · tests/test&#95;scenario&#95;cases.py::test&#95;s&#95;capacity&#95;zero</summary>

- selftest: false; roles: —; scenario tags: S-CAPACITY-ZERO
- declared_native_seed: 994930; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList; source: /home/piyan/XS/workspace/output/task-000022/workspace/ut&#95;project/dut/BitMapFreeList/&#95;&#95;init&#95;&#95;.py; matching build IDs: 31944407ac396da1954fdc6abf117b5af6b0585ba8dcc68d2755b21ceb7b55e5
- Waveform: [results/20261225T164844Z-25be79cd/waveforms/main/dut-10.fst](../results/20261225T164844Z-25be79cd/waveforms/main/dut-10.fst); DUT: class: DUTBitMapFreeList; source: /home/piyan/XS/workspace/output/task-000022/workspace/ut&#95;project/dut/BitMapFreeList/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.012522711884230375 | not recorded |
| call | passed | 0.004070207942277193 | not recorded |
| teardown | passed | 0.0174961369484663 | not recorded |

</details>

<a id="case-38"></a>

<details><summary>C38 · PASS · tests/test&#95;scenario&#95;cases.py::test&#95;s&#95;overlap&#95;full</summary>

- selftest: false; roles: —; scenario tags: S-OVERLAP-FULL
- declared_native_seed: 994930; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList; source: /home/piyan/XS/workspace/output/task-000022/workspace/ut&#95;project/dut/BitMapFreeList/&#95;&#95;init&#95;&#95;.py; matching build IDs: 31944407ac396da1954fdc6abf117b5af6b0585ba8dcc68d2755b21ceb7b55e5
- Waveform: [results/20261225T164844Z-25be79cd/waveforms/main/dut-19.fst](../results/20261225T164844Z-25be79cd/waveforms/main/dut-19.fst); DUT: class: DUTBitMapFreeList; source: /home/piyan/XS/workspace/output/task-000022/workspace/ut&#95;project/dut/BitMapFreeList/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01348785893060267 | not recorded |
| call | passed | 0.005868071923032403 | not recorded |
| teardown | passed | 0.03072306513786316 | not recorded |

</details>

<a id="case-39"></a>

<details><summary>C39 · PASS · tests/test&#95;scenario&#95;cases.py::test&#95;s&#95;overlap&#95;full&#95;preedge&#95;staggered&#95;release</summary>

- selftest: false; roles: —; scenario tags: S-OVERLAP-FULL
- declared_native_seed: 994930; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList; source: /home/piyan/XS/workspace/output/task-000022/workspace/ut&#95;project/dut/BitMapFreeList/&#95;&#95;init&#95;&#95;.py; matching build IDs: 31944407ac396da1954fdc6abf117b5af6b0585ba8dcc68d2755b21ceb7b55e5
- Waveform: [results/20261225T164844Z-25be79cd/waveforms/main/dut-27.fst](../results/20261225T164844Z-25be79cd/waveforms/main/dut-27.fst); DUT: class: DUTBitMapFreeList; source: /home/piyan/XS/workspace/output/task-000022/workspace/ut&#95;project/dut/BitMapFreeList/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01298088300973177 | not recorded |
| call | passed | 0.006508074002340436 | not recorded |
| teardown | passed | 0.017873415956273675 | not recorded |

</details>

<a id="case-40"></a>

<details><summary>C40 · PASS · tests/test&#95;scenario&#95;cases.py::test&#95;s&#95;overlap&#95;room</summary>

- selftest: false; roles: —; scenario tags: S-OVERLAP-ROOM
- declared_native_seed: 994930; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList; source: /home/piyan/XS/workspace/output/task-000022/workspace/ut&#95;project/dut/BitMapFreeList/&#95;&#95;init&#95;&#95;.py; matching build IDs: 31944407ac396da1954fdc6abf117b5af6b0585ba8dcc68d2755b21ceb7b55e5
- Waveform: [results/20261225T164844Z-25be79cd/waveforms/main/dut-18.fst](../results/20261225T164844Z-25be79cd/waveforms/main/dut-18.fst); DUT: class: DUTBitMapFreeList; source: /home/piyan/XS/workspace/output/task-000022/workspace/ut&#95;project/dut/BitMapFreeList/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.015239695087075233 | not recorded |
| call | passed | 0.005639499053359032 | not recorded |
| teardown | passed | 0.030072109075263143 | not recorded |

</details>

<a id="case-41"></a>

<details><summary>C41 · PASS · tests/test&#95;scenario&#95;cases.py::test&#95;s&#95;overlap&#95;sustain</summary>

- selftest: false; roles: —; scenario tags: S-OVERLAP-SUSTAIN
- declared_native_seed: 994930; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList; source: /home/piyan/XS/workspace/output/task-000022/workspace/ut&#95;project/dut/BitMapFreeList/&#95;&#95;init&#95;&#95;.py; matching build IDs: 31944407ac396da1954fdc6abf117b5af6b0585ba8dcc68d2755b21ceb7b55e5
- Waveform: [results/20261225T164844Z-25be79cd/waveforms/main/dut-20.fst](../results/20261225T164844Z-25be79cd/waveforms/main/dut-20.fst); DUT: class: DUTBitMapFreeList; source: /home/piyan/XS/workspace/output/task-000022/workspace/ut&#95;project/dut/BitMapFreeList/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01960574695840478 | not recorded |
| call | passed | 0.005833097035065293 | not recorded |
| teardown | passed | 0.02209153794683516 | not recorded |

</details>

<a id="case-42"></a>

<details><summary>C42 · PASS · tests/test&#95;scenario&#95;cases.py::test&#95;s&#95;refill&#95;candidate&#95;selection&#95;boundaries</summary>

- selftest: false; roles: —; scenario tags: S-REFILL-MULTI-ASC
- declared_native_seed: 994930; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList; source: /home/piyan/XS/workspace/output/task-000022/workspace/ut&#95;project/dut/BitMapFreeList/&#95;&#95;init&#95;&#95;.py; matching build IDs: 31944407ac396da1954fdc6abf117b5af6b0585ba8dcc68d2755b21ceb7b55e5
- Waveform: [results/20261225T164844Z-25be79cd/waveforms/main/dut-28.fst](../results/20261225T164844Z-25be79cd/waveforms/main/dut-28.fst); DUT: class: DUTBitMapFreeList; source: /home/piyan/XS/workspace/output/task-000022/workspace/ut&#95;project/dut/BitMapFreeList/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.016463950043544173 | not recorded |
| call | passed | 0.008235943969339132 | not recorded |
| teardown | passed | 0.02105677197687328 | not recorded |

</details>

<a id="case-43"></a>

<details><summary>C43 · PASS · tests/test&#95;scenario&#95;cases.py::test&#95;s&#95;refill&#95;dedup&#95;reserved</summary>

- selftest: false; roles: —; scenario tags: S-REFILL-DEDUP-RESERVED
- declared_native_seed: 994930; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList; source: /home/piyan/XS/workspace/output/task-000022/workspace/ut&#95;project/dut/BitMapFreeList/&#95;&#95;init&#95;&#95;.py; matching build IDs: 31944407ac396da1954fdc6abf117b5af6b0585ba8dcc68d2755b21ceb7b55e5
- Waveform: [results/20261225T164844Z-25be79cd/waveforms/main/dut-16.fst](../results/20261225T164844Z-25be79cd/waveforms/main/dut-16.fst); DUT: class: DUTBitMapFreeList; source: /home/piyan/XS/workspace/output/task-000022/workspace/ut&#95;project/dut/BitMapFreeList/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.018964451970532537 | not recorded |
| call | passed | 0.009570936905220151 | not recorded |
| teardown | passed | 0.02598978905007243 | not recorded |

</details>

<a id="case-44"></a>

<details><summary>C44 · PASS · tests/test&#95;scenario&#95;cases.py::test&#95;s&#95;refill&#95;full&#95;suppress</summary>

- selftest: false; roles: —; scenario tags: S-REFILL-FULL-SUPPRESS
- declared_native_seed: 994930; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList; source: /home/piyan/XS/workspace/output/task-000022/workspace/ut&#95;project/dut/BitMapFreeList/&#95;&#95;init&#95;&#95;.py; matching build IDs: 31944407ac396da1954fdc6abf117b5af6b0585ba8dcc68d2755b21ceb7b55e5
- Waveform: [results/20261225T164844Z-25be79cd/waveforms/main/dut-17.fst](../results/20261225T164844Z-25be79cd/waveforms/main/dut-17.fst); DUT: class: DUTBitMapFreeList; source: /home/piyan/XS/workspace/output/task-000022/workspace/ut&#95;project/dut/BitMapFreeList/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01535856886766851 | not recorded |
| call | passed | 0.009057736024260521 | not recorded |
| teardown | passed | 0.022158418083563447 | not recorded |

</details>

<a id="case-45"></a>

<details><summary>C45 · PASS · tests/test&#95;scenario&#95;cases.py::test&#95;s&#95;refill&#95;high&#95;boundary</summary>

- selftest: false; roles: —; scenario tags: S-REFILL-HIGH-BOUNDARY
- declared_native_seed: 994930; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList; source: /home/piyan/XS/workspace/output/task-000022/workspace/ut&#95;project/dut/BitMapFreeList/&#95;&#95;init&#95;&#95;.py; matching build IDs: 31944407ac396da1954fdc6abf117b5af6b0585ba8dcc68d2755b21ceb7b55e5
- Waveform: [results/20261225T164844Z-25be79cd/waveforms/main/dut-23.fst](../results/20261225T164844Z-25be79cd/waveforms/main/dut-23.fst); DUT: class: DUTBitMapFreeList; source: /home/piyan/XS/workspace/output/task-000022/workspace/ut&#95;project/dut/BitMapFreeList/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01534657902084291 | not recorded |
| call | passed | 0.006863057147711515 | not recorded |
| teardown | passed | 0.01924971304833889 | not recorded |

</details>

<a id="case-46"></a>

<details><summary>C46 · PASS · tests/test&#95;scenario&#95;cases.py::test&#95;s&#95;refill&#95;multi&#95;asc</summary>

- selftest: false; roles: —; scenario tags: S-REFILL-MULTI-ASC
- declared_native_seed: 994930; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList; source: /home/piyan/XS/workspace/output/task-000022/workspace/ut&#95;project/dut/BitMapFreeList/&#95;&#95;init&#95;&#95;.py; matching build IDs: 31944407ac396da1954fdc6abf117b5af6b0585ba8dcc68d2755b21ceb7b55e5
- Waveform: [results/20261225T164844Z-25be79cd/waveforms/main/dut-22.fst](../results/20261225T164844Z-25be79cd/waveforms/main/dut-22.fst); DUT: class: DUTBitMapFreeList; source: /home/piyan/XS/workspace/output/task-000022/workspace/ut&#95;project/dut/BitMapFreeList/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01256987708620727 | not recorded |
| call | passed | 0.008614917984232306 | not recorded |
| teardown | passed | 0.018821856006979942 | not recorded |

</details>

<a id="case-47"></a>

<details><summary>C47 · PASS · tests/test&#95;scenario&#95;cases.py::test&#95;s&#95;refill&#95;single&#95;low</summary>

- selftest: false; roles: —; scenario tags: S-REFILL-SINGLE-LOW
- declared_native_seed: 994930; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList; source: /home/piyan/XS/workspace/output/task-000022/workspace/ut&#95;project/dut/BitMapFreeList/&#95;&#95;init&#95;&#95;.py; matching build IDs: 31944407ac396da1954fdc6abf117b5af6b0585ba8dcc68d2755b21ceb7b55e5
- Waveform: [results/20261225T164844Z-25be79cd/waveforms/main/dut-21.fst](../results/20261225T164844Z-25be79cd/waveforms/main/dut-21.fst); DUT: class: DUTBitMapFreeList; source: /home/piyan/XS/workspace/output/task-000022/workspace/ut&#95;project/dut/BitMapFreeList/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01236588298343122 | not recorded |
| call | passed | 0.006791877094656229 | not recorded |
| teardown | passed | 0.25959421903826296 | not recorded |

</details>

<a id="case-48"></a>

<details><summary>C48 · PASS · tests/test&#95;scenario&#95;cases.py::test&#95;s&#95;reset&#95;midop</summary>

- selftest: false; roles: —; scenario tags: S-RESET-MIDOP
- declared_native_seed: 994930; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList; source: /home/piyan/XS/workspace/output/task-000022/workspace/ut&#95;project/dut/BitMapFreeList/&#95;&#95;init&#95;&#95;.py; matching build IDs: 31944407ac396da1954fdc6abf117b5af6b0585ba8dcc68d2755b21ceb7b55e5
- Waveform: [results/20261225T164844Z-25be79cd/waveforms/main/dut-9.fst](../results/20261225T164844Z-25be79cd/waveforms/main/dut-9.fst); DUT: class: DUTBitMapFreeList; source: /home/piyan/XS/workspace/output/task-000022/workspace/ut&#95;project/dut/BitMapFreeList/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.012736749136820436 | not recorded |
| call | passed | 0.025979075115174055 | not recorded |
| teardown | passed | 0.01825624005869031 | not recorded |

</details>

<a id="case-49"></a>

<details><summary>C49 · PASS · tests/test&#95;scenario&#95;cases.py::test&#95;s&#95;wrap&#95;edge&#95;slots</summary>

- selftest: false; roles: —; scenario tags: S-WRAP-EDGE-SLOTS
- declared_native_seed: 994930; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList; source: /home/piyan/XS/workspace/output/task-000022/workspace/ut&#95;project/dut/BitMapFreeList/&#95;&#95;init&#95;&#95;.py; matching build IDs: 31944407ac396da1954fdc6abf117b5af6b0585ba8dcc68d2755b21ceb7b55e5
- Waveform: [results/20261225T164844Z-25be79cd/waveforms/main/dut-24.fst](../results/20261225T164844Z-25be79cd/waveforms/main/dut-24.fst); DUT: class: DUTBitMapFreeList; source: /home/piyan/XS/workspace/output/task-000022/workspace/ut&#95;project/dut/BitMapFreeList/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.013433882035315037 | not recorded |
| call | passed | 0.00829973490908742 | not recorded |
| teardown | passed | 0.022430697921663523 | not recorded |

</details>

<a id="case-50"></a>

<details><summary>C50 · PASS · tests/test&#95;scenario&#95;cases.py::test&#95;s&#95;wrap&#95;multi&#95;round</summary>

- selftest: false; roles: —; scenario tags: S-WRAP-MULTI-ROUND
- declared_native_seed: 994930; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList; source: /home/piyan/XS/workspace/output/task-000022/workspace/ut&#95;project/dut/BitMapFreeList/&#95;&#95;init&#95;&#95;.py; matching build IDs: 31944407ac396da1954fdc6abf117b5af6b0585ba8dcc68d2755b21ceb7b55e5
- Waveform: [results/20261225T164844Z-25be79cd/waveforms/main/dut-26.fst](../results/20261225T164844Z-25be79cd/waveforms/main/dut-26.fst); DUT: class: DUTBitMapFreeList; source: /home/piyan/XS/workspace/output/task-000022/workspace/ut&#95;project/dut/BitMapFreeList/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.013061236822977662 | not recorded |
| call | passed | 0.04772182181477547 | not recorded |
| teardown | passed | 0.019129191990941763 | not recorded |

</details>

<a id="case-51"></a>

<details><summary>C51 · PASS · tests/test&#95;scenario&#95;cases.py::test&#95;s&#95;wrap&#95;ring&#95;rotate</summary>

- selftest: false; roles: —; scenario tags: S-WRAP-RING-ROTATE
- declared_native_seed: 994930; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList; source: /home/piyan/XS/workspace/output/task-000022/workspace/ut&#95;project/dut/BitMapFreeList/&#95;&#95;init&#95;&#95;.py; matching build IDs: 31944407ac396da1954fdc6abf117b5af6b0585ba8dcc68d2755b21ceb7b55e5
- Waveform: [results/20261225T164844Z-25be79cd/waveforms/main/dut-25.fst](../results/20261225T164844Z-25be79cd/waveforms/main/dut-25.fst); DUT: class: DUTBitMapFreeList; source: /home/piyan/XS/workspace/output/task-000022/workspace/ut&#95;project/dut/BitMapFreeList/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01316911680623889 | not recorded |
| call | passed | 0.008204493904486299 | not recorded |
| teardown | passed | 0.018206625944003463 | not recorded |

</details>

### Run provenance and original artifacts

- Recorded runtime: python: /home/piyan/.venvs/ucagent/bin/python; toffee&#95;module: /home/piyan/.venvs/ucagent/lib/python3.12/site-packages/toffee/&#95;&#95;init&#95;&#95;.py; toffee&#95;version: 2.4.1; xcomm&#95;version: 2.1.0
- Recorded selection: keyword: ; markers: ; targets: tests
- Recorded exit code: 0 (not a hardware verdict)
- Source-map identity: files: 49; sha256: e7396e65774f26afd4b807f90d4449e5613836e3aaaa4ecef66ab3a80d587610
- Receipt signature: 9269fdda230136173441497b2553c62a3367bae4e9b649dc3eb2d9051ed76abb

The receipt and manifest retain source hashes and build identities. Equal requested or declared seeds do not establish identical native stimulus across versions.

- [results/20261225T164844Z-25be79cd/cases.json](../results/20261225T164844Z-25be79cd/cases.json)
- [results/20261225T164844Z-25be79cd/junit.xml](../results/20261225T164844Z-25be79cd/junit.xml)
- [results/20261225T164844Z-25be79cd/manifest.json](../results/20261225T164844Z-25be79cd/manifest.json)
- [results/20261225T164844Z-25be79cd/receipt.json](../results/20261225T164844Z-25be79cd/receipt.json)
- [results/20261225T164844Z-25be79cd/stderr.log](../results/20261225T164844Z-25be79cd/stderr.log)
- [results/20261225T164844Z-25be79cd/stdout.log](../results/20261225T164844Z-25be79cd/stdout.log)

<!-- toffee-ut-summary:end -->
