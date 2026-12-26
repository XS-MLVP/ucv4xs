
# ForwardModule 验证报告

## 当前结论与验收范围

本轮仅覆盖 ForwardModule Toffee UT 工程的当前配置全量（`full_selection=true`，seed 959320），不是完整 DUT 硬件验收通过，也不代表未执行的配置或上层行为已验证。当前有效签名全量为 `results/20261226T014716Z-cea205eb`：43 个节点（功能候选 30 / 设施自检 13）为 39 PASS / 3 UNCERTAIN / 1 FAIL，交付状态为 FAIL。

- 失败节点：`tests/test_scenario_templates.py::test_s_cross_16b_page_boundary_no_carry` — FAIL / call（checker cycle 2 FIELD_MISMATCH：S2 有效拍 lane 0 `match_invalid` 期望 0、实测 1；`forward_mask=0`、`forward_invalid=0`）。当前全量同轮证据见 [BUG-001-CASE-002 报告](bugs/open/BUG-001-CASE-002-跨页长进位误报matchInvalid-当前全量复现/report.md)（绑定当前 run 与同轮波形/日志）；原 [BUG-001-CASE-001 报告](bugs/open/BUG-001-CASE-001-跨页长进位误报matchInvalid/report.md) 保留历史原义，绑定旧运行 `results/20261225T183442Z-88da9cc8`，未改绑。分类为 unconfirmed：FWD-CROSS-16B 仍为 inferred，按分类规则不能升级为 rtl；需设计/需求负责人确认 4KB 页 tag/next-16B 不跨页规则并核实修复候选（ForwardModule.sv#1377），修后复跑原节点及同页相邻对照 `test_s_cross_16b`。
- 3 个 UNCERTAIN：`test_s_cbo_other`、`test_s_cbo_zero`、`test_s_size_domain_sizes_4_to_7_inferred`，依据为 FWD-ENCODING-OPEN（CboType 与 MemorySize 4~7 编码仅有 inferred 依据）。
- 未关闭/未证明的规格缺口：FWD-ENCODING-OPEN（需 MemCommon.scala 或权威编码确认）、FWD-INIT-OPEN（无 reset 上电/初始化约定未确认）、FWD-SCOPE-OPEN（交付门槛、基线身份与上层承接未确认）。全部 26 条需求均为 inferred/open，无 confirmed 独立输入来源；其余 6 个静态候选保持 unconfirmed（见 [静态候选审查](reviews/ForwardModule-static-review.md)）。
- 覆盖情况：功能覆盖要求且已采集，21/21 groups、coverage=100%、covered=true、无 goal_met=false 或 illegal_hits；原生覆盖要求且已采集（行/分支/翻转），审阅状态 complete：line 2033/2035（99.90%，有效 100%，2 条 wrapper 终止行 justified）、branch 12/12（100%）、toggle 36307/36314（99.98%，有效 100%，7 个结构常量点 justified），无未审零点或 gap（见 [分阶段复核证据](reviews/ForwardModule-stage-evidence.md) 与 `delivery-summary.json`）。
- 设施与自检：13 个 selftest（含 envcheck）全部 PASS，无设施首错；唯一 FAIL 为真实功能节点保留，未放宽断言或改判 PASS。
- 下一步：请用户/需求负责人提供 MemCommon.scala 或确认 MemorySize 4~7 与 CboType zero 编码、FWD-INIT-OPEN 与 FWD-SCOPE-OPEN；请设计负责人确认 FWD-CROSS-16B 页 tag 规则并处理 BUG-001，修后按原节点和相邻对照复验；其余 6 个静态候选需先取得独立合同或可区分的最小合法样本，再确认是否升级验证。测试记录位置：当前全量 `results/20261226T014716Z-cea205eb`（receipt.json / manifest.json / cases.json / stdout.log / waveforms/）及本目录 [delivery-summary.json](delivery-summary.json)。

以下自动生成区由 `UTProject(action="summary")` 写入，不手写计数或覆盖结果。



<!-- toffee-ut-summary:start -->

## ToffeeUT result

**Delivery status: FAIL**

- Run: [results/20261226T014716Z-cea205eb](../results/20261226T014716Z-cea205eb)
- Full selection: true; requested seed: 959320
- Full machine evidence: [delivery-summary.json](delivery-summary.json)

Counts are exact pytest nodeids. Non-selftest means functional-candidate selection, not proof of implementation or checking. Exit code 0 and coverage hits are not hardware PASS.

| Case population | Total | Raw outcomes |
|---|---:|---|
| all | 43 | FAIL: 1; PASS: 39; UNCERTAIN: 3 |
| functional | 30 | FAIL: 1; PASS: 26; UNCERTAIN: 3 |
| selftest | 13 | PASS: 13 |

### Scope and evidence gaps

- Unconfirmed requirements: FWD-PIPE-ORDER, FWD-KILL, FWD-AGE-DOMAIN, FWD-AGE-WRAP, FWD-SELECT-YOUNGEST, FWD-SELECT-NODATA, FWD-SELECT-MULTI, FWD-BYTE-RANGE, FWD-BYTE-ROTATE, FWD-SIZE-DOMAIN, FWD-CROSS-16B, FWD-CROSS-PAGE, FWD-VAPA-CONSISTENCY, FWD-VAPA-ALIAS-SAFETY, FWD-WAIT-STRICT, FWD-WAIT-PRECISE, FWD-WAIT-IDENTITY, FWD-CBO-ZERO, FWD-CBO-OTHER, FWD-UQ, FWD-LIVE-S2, FWD-IDLE, FWD-CONCURRENT, FWD-INIT-OPEN, FWD-ENCODING-OPEN, FWD-SCOPE-OPEN
- Scope exclusions: S-INIT-OPEN, S-ENCODING-OPEN, S-SCOPE-OPEN, static:S-PADDR-NEXT16-CARRY, static:S-DATAINVALID-HIGH-FLAG-LIVE-DEQ, static:S-DATAINVALID-LOW-FLAG-UPPER, static:S-FULLOVERLAP-NEXT16-COORD, static:S-CBO-SAMELINE-OVERLAP, static:S-LOAD-CROSS16-TRUNC, static:S-CBO-ZERO-RAW-DATA
- Static candidates: id: S-PADDR-NEXT16-CARRY; source: ForwardModule/ForwardModule.sv; status: unconfirmed, id: S-DATAINVALID-HIGH-FLAG-LIVE-DEQ; source: ForwardModule/ForwardModule.sv; status: unconfirmed, id: S-DATAINVALID-LOW-FLAG-UPPER; source: ForwardModule/ForwardModule.sv; status: unconfirmed, id: S-FULLOVERLAP-NEXT16-COORD; source: ForwardModule/ForwardModule.sv; status: unconfirmed, id: S-CBO-SAMELINE-OVERLAP; source: ForwardModule/ForwardModule.sv; status: unconfirmed, id: S-LOAD-CROSS16-TRUNC; source: ForwardModule/ForwardModule.sv; status: unconfirmed, id: S-CBO-ZERO-RAW-DATA; source: ForwardModule/ForwardModule.sv; status: unconfirmed

Functional coverage target met: true. Native coverage required: true; review state: complete.

| Native metric | Collection | Hit / found | Zero points | Raw | Effective | Justified | Optional gaps | Target |
|---|---|---:|---:|---:|---:|---:|---:|---|
| line | collected | 2033 / 2035 | 2 | 99.90% | 100.00% | 2 | 0 | 99% (met) |
| branch | collected | 12 / 12 | 0 | 100.00% | 100.00% | 0 | 0 | 99% (met) |
| toggle | collected | 36307 / 36314 | 7 | 99.98% | 100.00% | 7 | 0 | 90% (met) |

Coverage artifacts: [/home/piyan/XS/workspace/output/task-000037/workspace/ut&#95;project/results/20261226T014716Z-cea205eb/functional-coverage.json](../results/20261226T014716Z-cea205eb/functional-coverage.json); [/home/piyan/XS/workspace/output/task-000037/workspace/ut&#95;project/results/20261226T014716Z-cea205eb/coverage.html](../results/20261226T014716Z-cea205eb/coverage.html); [/home/piyan/XS/workspace/output/task-000037/workspace/ut&#95;project/results/20261226T014716Z-cea205eb/native/4b38ad959b62637d7afff87fb24fd28d2e0f266a9cb4098aee00b5d1274ffb82/coverage.dat](../results/20261226T014716Z-cea205eb/native/4b38ad959b62637d7afff87fb24fd28d2e0f266a9cb4098aee00b5d1274ffb82/coverage.dat)

### Scenario-to-case traceability

Each row is a planned contract. Matches are non-selftest cases with a tagged, passed/failed call phase, not proof of native execution or field checking. Raw outcomes are not requirement verdicts; rows can share nodeids.

Maintained contracts: [design](spec/design/ForwardModule.md); [verification](spec/verification/ForwardModule.md); [manual reviews](reviews).

| Scenario | Requirement / basis | Source | Scope / reason | Call-phase cases | Raw outcomes |
|---|---|---|---|---|---|
| S-AGE-DOMAIN | FWD-AGE-DOMAIN / inferred | [ForwardModule/design&#95;&#95;forward-module.md&#35;2; ForwardModule/NewStoreQueue.scala&#35;331-332,388-424,510-515,567,626](../../ForwardModule/design__forward-module.md#2%3B%20ForwardModule%2FNewStoreQueue.scala%23331-332%2C388-424%2C510-515%2C567%2C626) | active | [C19](#case-19) | PASS: 1 |
| S-AGE-OUT-OF-RANGE | FWD-AGE-DOMAIN / inferred | [ForwardModule/design&#95;&#95;forward-module.md&#35;2; ForwardModule/NewStoreQueue.scala&#35;331-332,388-424,510-515,567,626](../../ForwardModule/design__forward-module.md#2%3B%20ForwardModule%2FNewStoreQueue.scala%23331-332%2C388-424%2C510-515%2C567%2C626) | active | [C20](#case-20) | PASS: 1 |
| S-AGE-WRAP | FWD-AGE-WRAP / inferred | [ForwardModule/design&#95;&#95;forward-module.md&#35;2; ForwardModule/NewStoreQueue.scala&#35;34-40,388-424,510-527](../../ForwardModule/design__forward-module.md#2%3B%20ForwardModule%2FNewStoreQueue.scala%2334-40%2C388-424%2C510-527) | active | [C21](#case-21), [C22](#case-22) | PASS: 2 |
| S-BYTE-RANGE | FWD-BYTE-RANGE / inferred | [ForwardModule/design&#95;&#95;forward-module.md&#35;3; ForwardModule/NewStoreQueue.scala&#35;121-122,398-400,491-506](../../ForwardModule/design__forward-module.md#3%3B%20ForwardModule%2FNewStoreQueue.scala%23121-122%2C398-400%2C491-506) | active | [C2](#case-2), [C23](#case-23) | PASS: 2 |
| S-BYTE-ROTATE | FWD-BYTE-ROTATE / inferred | [ForwardModule/design&#95;&#95;forward-module.md&#35;3; ForwardModule/NewStoreQueue.scala&#35;614-666,676-679](../../ForwardModule/design__forward-module.md#3%3B%20ForwardModule%2FNewStoreQueue.scala%23614-666%2C676-679) | active | [C24](#case-24), [C30](#case-30) | PASS: 2 |
| S-CBO-OTHER | FWD-CBO-OTHER / inferred | [ForwardModule/design&#95;&#95;forward-module.md&#35;3; ForwardModule/NewStoreQueue.scala&#35;349-350,628,680,684](../../ForwardModule/design__forward-module.md#3%3B%20ForwardModule%2FNewStoreQueue.scala%23349-350%2C628%2C680%2C684) | active | [C25](#case-25) | UNCERTAIN: 1 |
| S-CBO-ZERO | FWD-CBO-ZERO / inferred | [ForwardModule/design&#95;&#95;forward-module.md&#35;3; ForwardModule/NewStoreQueue.scala&#35;349-350,470-481,618-628](../../ForwardModule/design__forward-module.md#3%3B%20ForwardModule%2FNewStoreQueue.scala%23349-350%2C470-481%2C618-628) | active | [C26](#case-26) | UNCERTAIN: 1 |
| S-CONCURRENT | FWD-CONCURRENT / inferred | [ForwardModule/design&#95;&#95;forward-module.md&#35;4; ForwardModule/NewStoreQueue.scala&#35;334-721](../../ForwardModule/design__forward-module.md#4%3B%20ForwardModule%2FNewStoreQueue.scala%23334-721) | active | [C27](#case-27), [C28](#case-28) | PASS: 2 |
| S-CROSS-16B | FWD-CROSS-16B / inferred | [ForwardModule/design&#95;&#95;forward-module.md&#35;3; ForwardModule/NewStoreQueue.scala&#35;455-481,620-625](../../ForwardModule/design__forward-module.md#3%3B%20ForwardModule%2FNewStoreQueue.scala%23455-481%2C620-625) | active | [C29](#case-29), [C31](#case-31), [C30](#case-30) | FAIL: 1; PASS: 2 |
| S-CROSS-PAGE | FWD-CROSS-PAGE / inferred | [ForwardModule/design&#95;&#95;forward-module.md&#35;3; ForwardModule/NewStoreQueue.scala&#35;486-489,578,684](../../ForwardModule/design__forward-module.md#3%3B%20ForwardModule%2FNewStoreQueue.scala%23486-489%2C578%2C684) | active | [C32](#case-32) | PASS: 1 |
| S-ENCODING-OPEN | FWD-ENCODING-OPEN / open | [ForwardModule/design&#95;&#95;forward-module.md&#35;2; ForwardModule/NewStoreQueue.scala&#35;121-122,214-216,398-400,568-569](../../ForwardModule/design__forward-module.md#2%3B%20ForwardModule%2FNewStoreQueue.scala%23121-122%2C214-216%2C398-400%2C568-569) | deferred / MemorySize 4&#126;7 与 CboType zero 编码来自未提供的 MemCommon.scala（FWD-ENCODING-OPEN）；需用户提供权威编码来源后补齐。 | No matching call-phase candidates recorded | — |
| S-IDLE | FWD-IDLE / inferred | [ForwardModule/design&#95;&#95;forward-module.md&#35;4; ForwardModule/NewStoreQueue.scala&#35;486-489,585,676-686](../../ForwardModule/design__forward-module.md#4%3B%20ForwardModule%2FNewStoreQueue.scala%23486-489%2C585%2C676-686) | active | [C3](#case-3) | PASS: 1 |
| S-INIT-OPEN | FWD-INIT-OPEN / open | [ForwardModule/design&#95;&#95;forward-module.md&#35;1; ForwardModule/ForwardModule.sv&#35;46-47,10839-11011](../../ForwardModule/design__forward-module.md#1%3B%20ForwardModule%2FForwardModule.sv%2346-47%2C10839-11011) | deferred / 无 reset 端口且上电初始化/排空约定未由用户或设计负责人确认（FWD-INIT-OPEN）；当前仅能以连续无效 s0 排空公开 valid 建立基线。 | No matching call-phase candidates recorded | — |
| S-KILL | FWD-KILL / inferred | [ForwardModule/design&#95;&#95;forward-module.md&#35;4; ForwardModule/NewStoreQueue.scala&#35;425-426,585](../../ForwardModule/design__forward-module.md#4%3B%20ForwardModule%2FNewStoreQueue.scala%23425-426%2C585) | active | [C4](#case-4), [C1](#case-1) | PASS: 2 |
| S-LIVE-S2 | FWD-LIVE-S2 / inferred | [ForwardModule/design&#95;&#95;forward-module.md&#35;4; ForwardModule/NewStoreQueue.scala&#35;411-424,562-592,618-685](../../ForwardModule/design__forward-module.md#4%3B%20ForwardModule%2FNewStoreQueue.scala%23411-424%2C562-592%2C618-685) | active | [C33](#case-33) | PASS: 1 |
| S-PIPE-ORDER | FWD-PIPE-ORDER / inferred | [ForwardModule/design&#95;&#95;forward-module.md&#35;4; ForwardModule/NewStoreQueue.scala&#35;315-329,585,686](../../ForwardModule/design__forward-module.md#4%3B%20ForwardModule%2FNewStoreQueue.scala%23315-329%2C585%2C686) | active | [C2](#case-2), [C4](#case-4), [C1](#case-1) | PASS: 3 |
| S-SCOPE-OPEN | FWD-SCOPE-OPEN / open | [pending-user-confirmation; ForwardModule/design&#95;&#95;forward-module.md; ForwardModule/design&#95;&#95;README.md](../../pending-user-confirmation%3B%20ForwardModule/design__forward-module.md%3B%20ForwardModule/design__README.md) | out-of-domain / 交付门槛、基线对齐与跨页/别名架构后果属用户与上层承接范围，不由 ForwardModule 本层硬件行为验证；本层按报告交付披露局限。 | No matching call-phase candidates recorded | — |
| S-SELECT-MULTI | FWD-SELECT-MULTI / inferred | [ForwardModule/design&#95;&#95;forward-module.md&#35;3; ForwardModule/NewStoreQueue.scala&#35;527,576,581,628,659-662,684-685](../../ForwardModule/design__forward-module.md#3%3B%20ForwardModule%2FNewStoreQueue.scala%23527%2C576%2C581%2C628%2C659-662%2C684-685) | active | [C34](#case-34) | PASS: 1 |
| S-SELECT-NODATA | FWD-SELECT-NODATA / inferred | [ForwardModule/design&#95;&#95;forward-module.md&#35;3; ForwardModule/NewStoreQueue.scala&#35;349-350,526,552-558,680-681](../../ForwardModule/design__forward-module.md#3%3B%20ForwardModule%2FNewStoreQueue.scala%23349-350%2C526%2C552-558%2C680-681) | active | [C5](#case-5) | PASS: 1 |
| S-SELECT-YOUNGEST | FWD-SELECT-YOUNGEST / inferred | [ForwardModule/design&#95;&#95;forward-module.md&#35;3; ForwardModule/NewStoreQueue.scala&#35;510-527,562-582](../../ForwardModule/design__forward-module.md#3%3B%20ForwardModule%2FNewStoreQueue.scala%23510-527%2C562-582) | active | [C35](#case-35) | PASS: 1 |
| S-SIZE-DOMAIN | FWD-SIZE-DOMAIN / inferred | [ForwardModule/design&#95;&#95;forward-module.md&#35;2; ForwardModule/NewStoreQueue.scala&#35;121-122,398-400,568-569](../../ForwardModule/design__forward-module.md#2%3B%20ForwardModule%2FNewStoreQueue.scala%23121-122%2C398-400%2C568-569) | active | [C36](#case-36), [C37](#case-37) | PASS: 1; UNCERTAIN: 1 |
| S-UQ | FWD-UQ / inferred | [ForwardModule/design&#95;&#95;forward-module.md&#35;3; ForwardModule/NewStoreQueue.scala&#35;486-489,578,684](../../ForwardModule/design__forward-module.md#3%3B%20ForwardModule%2FNewStoreQueue.scala%23486-489%2C578%2C684) | active | [C38](#case-38) | PASS: 1 |
| S-VAPA-ALIAS-SAFETY | FWD-VAPA-ALIAS-SAFETY / inferred | [ForwardModule/design&#95;&#95;forward-module.md&#35;3; ForwardModule/NewStoreQueue.scala&#35;618-633,684-685](../../ForwardModule/design__forward-module.md#3%3B%20ForwardModule%2FNewStoreQueue.scala%23618-633%2C684-685) | active | [C39](#case-39) | PASS: 1 |
| S-VAPA-CONSISTENCY | FWD-VAPA-CONSISTENCY / inferred | [ForwardModule/design&#95;&#95;forward-module.md&#35;3; ForwardModule/NewStoreQueue.scala&#35;567,614-633,662,685](../../ForwardModule/design__forward-module.md#3%3B%20ForwardModule%2FNewStoreQueue.scala%23567%2C614-633%2C662%2C685) | active | [C2](#case-2), [C40](#case-40) | PASS: 2 |
| S-WAIT-IDENTITY-ADDR | FWD-WAIT-IDENTITY / inferred | [ForwardModule/design&#95;&#95;forward-module.md&#35;3; ForwardModule/NewStoreQueue.scala&#35;421-424,552-558,570,575,680-683](../../ForwardModule/design__forward-module.md#3%3B%20ForwardModule%2FNewStoreQueue.scala%23421-424%2C552-558%2C570%2C575%2C680-683) | active | [C41](#case-41) | PASS: 1 |
| S-WAIT-IDENTITY-DATA | FWD-WAIT-IDENTITY / inferred | [ForwardModule/design&#95;&#95;forward-module.md&#35;3; ForwardModule/NewStoreQueue.scala&#35;421-424,552-558,570,575,680-683](../../ForwardModule/design__forward-module.md#3%3B%20ForwardModule%2FNewStoreQueue.scala%23421-424%2C552-558%2C570%2C575%2C680-683) | active | [C5](#case-5) | PASS: 1 |
| S-WAIT-PRECISE | FWD-WAIT-PRECISE / inferred | [ForwardModule/design&#95;&#95;forward-module.md&#35;3; ForwardModule/NewStoreQueue.scala&#35;583-592,682-683](../../ForwardModule/design__forward-module.md#3%3B%20ForwardModule%2FNewStoreQueue.scala%23583-592%2C682-683) | active | [C42](#case-42) | PASS: 1 |
| S-WAIT-STRICT | FWD-WAIT-STRICT / inferred | [ForwardModule/design&#95;&#95;forward-module.md&#35;3; ForwardModule/NewStoreQueue.scala&#35;549-550,565,575,682-683](../../ForwardModule/design__forward-module.md#3%3B%20ForwardModule%2FNewStoreQueue.scala%23549-550%2C565%2C575%2C682-683) | active | [C43](#case-43) | PASS: 1 |

### Bug / issue records

Failed case count: 1. Current-run issue record count: 1. Independent root-cause count: not established. Each current failure needs its own CASE report.

BUG numbers group suspected-related cases; sharing a BUG number is not a root-cause claim and is not an independent root-cause count. Each current failing nodeid owns one open CASE report.

| Maintained issue | BUG / CASE | Classification | State | Source requirement | Cases |
|---|---|---|---|---|---|
| [docs/bugs/open/BUG-001-CASE-002-跨页长进位误报matchInvalid-当前全量复现/report.md](bugs/open/BUG-001-CASE-002-%E8%B7%A8%E9%A1%B5%E9%95%BF%E8%BF%9B%E4%BD%8D%E8%AF%AF%E6%8A%A5matchInvalid-%E5%BD%93%E5%89%8D%E5%85%A8%E9%87%8F%E5%A4%8D%E7%8E%B0/report.md) | 001 / 002 | unconfirmed | open | FWD-CROSS-16B | [C31](#case-31) |

### Detailed cases

Look up the exact nodeid in [cases.json](../results/20261226T014716Z-cea205eb/cases.json) for full phase fields, capture text and truncation counts. Scenario tags refer to the planned contracts above. Implementation status, accepted stimulus, actual comparisons and per-UID completion are not established by this run receipt. Captured messages are not parsed into comparisons, completion or effective seed evidence. Waveform links do not prove analysis or continued file availability.

<a id="case-1"></a>

<details><summary>C1 · PASS · tests/test&#95;basic&#95;api.py::test&#95;basic&#95;api&#95;kill&#95;lane1&#95;and&#95;lane2&#95;successors</summary>

- selftest: false; roles: api; scenario tags: S-KILL, S-PIPE-ORDER
- declared_native_seed: 959320; effective native seed: not proved by receipt.
- Native DUT: class: DUTForwardModule; source: /home/piyan/XS/workspace/output/task-000037/workspace/ut&#95;project/dut/ForwardModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b38ad959b62637d7afff87fb24fd28d2e0f266a9cb4098aee00b5d1274ffb82
- Waveform: [results/20261226T014716Z-cea205eb/waveforms/main/dut-4.fst](../results/20261226T014716Z-cea205eb/waveforms/main/dut-4.fst); DUT: class: DUTForwardModule; source: /home/piyan/XS/workspace/output/task-000037/workspace/ut&#95;project/dut/ForwardModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.19142748997546732 | not recorded |
| call | passed | 0.11537455697543919 | not recorded |
| teardown | passed | 0.24276083102449775 | not recorded |

</details>

<a id="case-2"></a>

<details><summary>C2 · PASS · tests/test&#95;basic&#95;api.py::test&#95;basic&#95;api&#95;minimal&#95;forward</summary>

- selftest: false; roles: api; scenario tags: S-BYTE-RANGE, S-PIPE-ORDER, S-VAPA-CONSISTENCY
- declared_native_seed: 959320; effective native seed: not proved by receipt.
- Native DUT: class: DUTForwardModule; source: /home/piyan/XS/workspace/output/task-000037/workspace/ut&#95;project/dut/ForwardModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b38ad959b62637d7afff87fb24fd28d2e0f266a9cb4098aee00b5d1274ffb82
- Waveform: [results/20261226T014716Z-cea205eb/waveforms/main/dut-0.fst](../results/20261226T014716Z-cea205eb/waveforms/main/dut-0.fst); DUT: class: DUTForwardModule; source: /home/piyan/XS/workspace/output/task-000037/workspace/ut&#95;project/dut/ForwardModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.2749219329562038 | not recorded |
| call | passed | 0.04677193285897374 | not recorded |
| teardown | passed | 0.243472367990762 | not recorded |

</details>

<a id="case-3"></a>

<details><summary>C3 · PASS · tests/test&#95;basic&#95;api.py::test&#95;basic&#95;api&#95;minimal&#95;idle&#95;no&#95;obligation</summary>

- selftest: false; roles: api; scenario tags: S-IDLE
- declared_native_seed: 959320; effective native seed: not proved by receipt.
- Native DUT: class: DUTForwardModule; source: /home/piyan/XS/workspace/output/task-000037/workspace/ut&#95;project/dut/ForwardModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b38ad959b62637d7afff87fb24fd28d2e0f266a9cb4098aee00b5d1274ffb82
- Waveform: [results/20261226T014716Z-cea205eb/waveforms/main/dut-3.fst](../results/20261226T014716Z-cea205eb/waveforms/main/dut-3.fst); DUT: class: DUTForwardModule; source: /home/piyan/XS/workspace/output/task-000037/workspace/ut&#95;project/dut/ForwardModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.21471587591804564 | not recorded |
| call | passed | 0.05858874996192753 | not recorded |
| teardown | passed | 0.24871694901958108 | not recorded |

</details>

<a id="case-4"></a>

<details><summary>C4 · PASS · tests/test&#95;basic&#95;api.py::test&#95;basic&#95;api&#95;minimal&#95;kill&#95;and&#95;successor</summary>

- selftest: false; roles: api; scenario tags: S-KILL, S-PIPE-ORDER
- declared_native_seed: 959320; effective native seed: not proved by receipt.
- Native DUT: class: DUTForwardModule; source: /home/piyan/XS/workspace/output/task-000037/workspace/ut&#95;project/dut/ForwardModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b38ad959b62637d7afff87fb24fd28d2e0f266a9cb4098aee00b5d1274ffb82
- Waveform: [results/20261226T014716Z-cea205eb/waveforms/main/dut-1.fst](../results/20261226T014716Z-cea205eb/waveforms/main/dut-1.fst); DUT: class: DUTForwardModule; source: /home/piyan/XS/workspace/output/task-000037/workspace/ut&#95;project/dut/ForwardModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.18880278593860567 | not recorded |
| call | passed | 0.062159943860024214 | not recorded |
| teardown | passed | 0.26925288885831833 | not recorded |

</details>

<a id="case-5"></a>

<details><summary>C5 · PASS · tests/test&#95;basic&#95;api.py::test&#95;basic&#95;api&#95;minimal&#95;selected&#95;data&#95;invalid</summary>

- selftest: false; roles: api; scenario tags: S-SELECT-NODATA, S-WAIT-IDENTITY-DATA
- declared_native_seed: 959320; effective native seed: not proved by receipt.
- Native DUT: class: DUTForwardModule; source: /home/piyan/XS/workspace/output/task-000037/workspace/ut&#95;project/dut/ForwardModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b38ad959b62637d7afff87fb24fd28d2e0f266a9cb4098aee00b5d1274ffb82
- Waveform: [results/20261226T014716Z-cea205eb/waveforms/main/dut-2.fst](../results/20261226T014716Z-cea205eb/waveforms/main/dut-2.fst); DUT: class: DUTForwardModule; source: /home/piyan/XS/workspace/output/task-000037/workspace/ut&#95;project/dut/ForwardModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.2570806739386171 | not recorded |
| call | passed | 0.045619252836331725 | not recorded |
| teardown | passed | 0.2444894011132419 | not recorded |

</details>

<a id="case-6"></a>

<details><summary>C6 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;api&#95;admission&#95;validation&#95;and&#95;plan&#95;conflicts</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00017935899086296558 | not recorded |
| call | passed | 0.0006538159213960171 | not recorded |
| teardown | passed | 0.00014554988592863083 | not recorded |

</details>

<a id="case-7"></a>

<details><summary>C7 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;detects&#95;duplicate&#95;response&#95;at&#95;promised&#95;checkpoint</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 9.780493564903736e-05 | not recorded |
| call | passed | 0.00033306493423879147 | not recorded |
| teardown | passed | 9.40379686653614e-05 | not recorded |

</details>

<a id="case-8"></a>

<details><summary>C8 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;detects&#95;missing&#95;response&#95;at&#95;promised&#95;checkpoint</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00010249181650578976 | not recorded |
| call | passed | 0.00027928687632083893 | not recorded |
| teardown | passed | 9.385612793266773e-05 | not recorded |

</details>

<a id="case-9"></a>

<details><summary>C9 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;detects&#95;unsettled&#95;obligation&#95;at&#95;finish</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00011046300642192364 | not recorded |
| call | passed | 0.0002509281039237976 | not recorded |
| teardown | passed | 0.00010871514678001404 | not recorded |

</details>

<a id="case-10"></a>

<details><summary>C10 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;detects&#95;wrong&#95;field&#95;at&#95;promised&#95;checkpoint</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00010846508666872978 | not recorded |
| call | passed | 0.00045338692143559456 | not recorded |
| teardown | passed | 0.00011899392120540142 | not recorded |

</details>

<a id="case-11"></a>

<details><summary>C11 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;detects&#95;wrong&#95;identity&#95;at&#95;promised&#95;checkpoint</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00010566902346909046 | not recorded |
| call | passed | 0.0004714098758995533 | not recorded |
| teardown | passed | 0.00011143414303660393 | not recorded |

</details>

<a id="case-12"></a>

<details><summary>C12 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;detects&#95;zero&#95;accept&#95;at&#95;promised&#95;checkpoint</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00010011903941631317 | not recorded |
| call | passed | 0.0002030481118708849 | not recorded |
| teardown | passed | 9.841891005635262e-05 | not recorded |

</details>

<a id="case-13"></a>

<details><summary>C13 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;legal&#95;unit&#95;control&#95;passes</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00019259587861597538 | not recorded |
| call | passed | 0.00040365615859627724 | not recorded |
| teardown | passed | 0.00011032889597117901 | not recorded |

</details>

<a id="case-14"></a>

<details><summary>C14 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;api&#95;negative&#95;controls&#95;real&#95;dut</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 959320; effective native seed: not proved by receipt.
- Native DUT: class: DUTForwardModule; source: /home/piyan/XS/workspace/output/task-000037/workspace/ut&#95;project/dut/ForwardModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b38ad959b62637d7afff87fb24fd28d2e0f266a9cb4098aee00b5d1274ffb82

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.21980291092768312 | not recorded |
| call | passed | 0.03267173282802105 | not recorded |
| teardown | passed | 0.2526189819909632 | not recorded |

</details>

<a id="case-15"></a>

<details><summary>C15 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;legal&#95;control&#95;real&#95;dut&#95;and&#95;negative&#95;controls</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 959320; effective native seed: not proved by receipt.
- Native DUT: class: DUTForwardModule; source: /home/piyan/XS/workspace/output/task-000037/workspace/ut&#95;project/dut/ForwardModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b38ad959b62637d7afff87fb24fd28d2e0f266a9cb4098aee00b5d1274ffb82

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.19016560493037105 | not recorded |
| call | passed | 0.05968852015212178 | not recorded |
| teardown | passed | 0.23308623395860195 | not recorded |

</details>

<a id="case-16"></a>

<details><summary>C16 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;minimal&#95;api&#95;stages&#95;real&#95;dut</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 959320; effective native seed: not proved by receipt.
- Native DUT: class: DUTForwardModule; source: /home/piyan/XS/workspace/output/task-000037/workspace/ut&#95;project/dut/ForwardModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b38ad959b62637d7afff87fb24fd28d2e0f266a9cb4098aee00b5d1274ffb82

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.18620193121023476 | not recorded |
| call | passed | 0.09026751201599836 | not recorded |
| teardown | passed | 0.22893014107830822 | not recorded |

</details>

<a id="case-17"></a>

<details><summary>C17 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;minimal&#95;legal&#95;case&#95;independent&#95;rule</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00011256895959377289 | not recorded |
| call | passed | 0.00028745410963892937 | not recorded |
| teardown | passed | 0.00010997895151376724 | not recorded |

</details>

<a id="case-18"></a>

<details><summary>C18 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;transaction&#95;domain&#95;validation&#95;rejects&#95;illegal&#95;fields</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00010857498273253441 | not recorded |
| call | passed | 0.00019542197696864605 | not recorded |
| teardown | passed | 9.289314039051533e-05 | not recorded |

</details>

<a id="case-19"></a>

<details><summary>C19 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;s&#95;age&#95;domain</summary>

- selftest: false; roles: —; scenario tags: S-AGE-DOMAIN
- declared_native_seed: 959320; effective native seed: not proved by receipt.
- Native DUT: class: DUTForwardModule; source: /home/piyan/XS/workspace/output/task-000037/workspace/ut&#95;project/dut/ForwardModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b38ad959b62637d7afff87fb24fd28d2e0f266a9cb4098aee00b5d1274ffb82
- Waveform: [results/20261226T014716Z-cea205eb/waveforms/main/dut-5.fst](../results/20261226T014716Z-cea205eb/waveforms/main/dut-5.fst); DUT: class: DUTForwardModule; source: /home/piyan/XS/workspace/output/task-000037/workspace/ut&#95;project/dut/ForwardModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.22298054699786007 | not recorded |
| call | passed | 0.19424224994145334 | not recorded |
| teardown | passed | 0.25164240691810846 | not recorded |

</details>

<a id="case-20"></a>

<details><summary>C20 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;s&#95;age&#95;out&#95;of&#95;range</summary>

- selftest: false; roles: —; scenario tags: S-AGE-OUT-OF-RANGE
- declared_native_seed: 959320; effective native seed: not proved by receipt.
- Native DUT: class: DUTForwardModule; source: /home/piyan/XS/workspace/output/task-000037/workspace/ut&#95;project/dut/ForwardModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b38ad959b62637d7afff87fb24fd28d2e0f266a9cb4098aee00b5d1274ffb82
- Waveform: [results/20261226T014716Z-cea205eb/waveforms/main/dut-6.fst](../results/20261226T014716Z-cea205eb/waveforms/main/dut-6.fst); DUT: class: DUTForwardModule; source: /home/piyan/XS/workspace/output/task-000037/workspace/ut&#95;project/dut/ForwardModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.19161174888722599 | not recorded |
| call | passed | 0.12195324199274182 | not recorded |
| teardown | passed | 0.2891468710731715 | not recorded |

</details>

<a id="case-21"></a>

<details><summary>C21 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;s&#95;age&#95;wrap</summary>

- selftest: false; roles: —; scenario tags: S-AGE-WRAP
- declared_native_seed: 959320; effective native seed: not proved by receipt.
- Native DUT: class: DUTForwardModule; source: /home/piyan/XS/workspace/output/task-000037/workspace/ut&#95;project/dut/ForwardModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b38ad959b62637d7afff87fb24fd28d2e0f266a9cb4098aee00b5d1274ffb82
- Waveform: [results/20261226T014716Z-cea205eb/waveforms/main/dut-7.fst](../results/20261226T014716Z-cea205eb/waveforms/main/dut-7.fst); DUT: class: DUTForwardModule; source: /home/piyan/XS/workspace/output/task-000037/workspace/ut&#95;project/dut/ForwardModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.1965386769734323 | not recorded |
| call | passed | 0.21395975584164262 | not recorded |
| teardown | passed | 0.2727958320174366 | not recorded |

</details>

<a id="case-22"></a>

<details><summary>C22 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;s&#95;age&#95;wrap&#95;full&#95;bank&#95;field&#95;sweep</summary>

- selftest: false; roles: —; scenario tags: S-AGE-WRAP
- declared_native_seed: 959320; effective native seed: not proved by receipt.
- Native DUT: class: DUTForwardModule; source: /home/piyan/XS/workspace/output/task-000037/workspace/ut&#95;project/dut/ForwardModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b38ad959b62637d7afff87fb24fd28d2e0f266a9cb4098aee00b5d1274ffb82
- Waveform: [results/20261226T014716Z-cea205eb/waveforms/main/dut-28.fst](../results/20261226T014716Z-cea205eb/waveforms/main/dut-28.fst); DUT: class: DUTForwardModule; source: /home/piyan/XS/workspace/output/task-000037/workspace/ut&#95;project/dut/ForwardModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.1892738458700478 | not recorded |
| call | passed | 10.467316308058798 | not recorded |
| teardown | passed | 3.2850997240748256 | not recorded |

</details>

<a id="case-23"></a>

<details><summary>C23 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;s&#95;byte&#95;range</summary>

- selftest: false; roles: —; scenario tags: S-BYTE-RANGE
- declared_native_seed: 959320; effective native seed: not proved by receipt.
- Native DUT: class: DUTForwardModule; source: /home/piyan/XS/workspace/output/task-000037/workspace/ut&#95;project/dut/ForwardModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b38ad959b62637d7afff87fb24fd28d2e0f266a9cb4098aee00b5d1274ffb82
- Waveform: [results/20261226T014716Z-cea205eb/waveforms/main/dut-25.fst](../results/20261226T014716Z-cea205eb/waveforms/main/dut-25.fst); DUT: class: DUTForwardModule; source: /home/piyan/XS/workspace/output/task-000037/workspace/ut&#95;project/dut/ForwardModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.23365042102523148 | not recorded |
| call | passed | 0.14321248210035264 | not recorded |
| teardown | passed | 0.2498113210313022 | not recorded |

</details>

<a id="case-24"></a>

<details><summary>C24 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;s&#95;byte&#95;rotate</summary>

- selftest: false; roles: —; scenario tags: S-BYTE-ROTATE
- declared_native_seed: 959320; effective native seed: not proved by receipt.
- Native DUT: class: DUTForwardModule; source: /home/piyan/XS/workspace/output/task-000037/workspace/ut&#95;project/dut/ForwardModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b38ad959b62637d7afff87fb24fd28d2e0f266a9cb4098aee00b5d1274ffb82
- Waveform: [results/20261226T014716Z-cea205eb/waveforms/main/dut-10.fst](../results/20261226T014716Z-cea205eb/waveforms/main/dut-10.fst); DUT: class: DUTForwardModule; source: /home/piyan/XS/workspace/output/task-000037/workspace/ut&#95;project/dut/ForwardModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.18724297103472054 | not recorded |
| call | passed | 1.794432251015678 | not recorded |
| teardown | passed | 0.258908370975405 | not recorded |

</details>

<a id="case-25"></a>

<details><summary>C25 · UNCERTAIN · tests/test&#95;scenario&#95;templates.py::test&#95;s&#95;cbo&#95;other</summary>

- selftest: false; roles: —; scenario tags: S-CBO-OTHER
- declared_native_seed: 959320; effective native seed: not proved by receipt.
- Native DUT: class: DUTForwardModule; source: /home/piyan/XS/workspace/output/task-000037/workspace/ut&#95;project/dut/ForwardModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b38ad959b62637d7afff87fb24fd28d2e0f266a9cb4098aee00b5d1274ffb82
- Waveform: [results/20261226T014716Z-cea205eb/waveforms/main/dut-21.fst](../results/20261226T014716Z-cea205eb/waveforms/main/dut-21.fst); DUT: class: DUTForwardModule; source: /home/piyan/XS/workspace/output/task-000037/workspace/ut&#95;project/dut/ForwardModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.19036230398342013 | not recorded |
| call | passed | 0.0632808250375092 | not recorded |
| teardown | passed | 0.25075778481550515 | not recorded |

**setup uncertainty:** reason: CboType non-zero encoding (cboType!=3) is inferred pending MemCommon.scala (FWD-ENCODING-OPEN); reference: ut&#95;project/docs/spec/verification/ForwardModule.md

**call uncertainty:** reason: CboType non-zero encoding (cboType!=3) is inferred pending MemCommon.scala (FWD-ENCODING-OPEN); reference: ut&#95;project/docs/spec/verification/ForwardModule.md

**teardown uncertainty:** reason: CboType non-zero encoding (cboType!=3) is inferred pending MemCommon.scala (FWD-ENCODING-OPEN); reference: ut&#95;project/docs/spec/verification/ForwardModule.md

</details>

<a id="case-26"></a>

<details><summary>C26 · UNCERTAIN · tests/test&#95;scenario&#95;templates.py::test&#95;s&#95;cbo&#95;zero</summary>

- selftest: false; roles: —; scenario tags: S-CBO-ZERO
- declared_native_seed: 959320; effective native seed: not proved by receipt.
- Native DUT: class: DUTForwardModule; source: /home/piyan/XS/workspace/output/task-000037/workspace/ut&#95;project/dut/ForwardModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b38ad959b62637d7afff87fb24fd28d2e0f266a9cb4098aee00b5d1274ffb82
- Waveform: [results/20261226T014716Z-cea205eb/waveforms/main/dut-20.fst](../results/20261226T014716Z-cea205eb/waveforms/main/dut-20.fst); DUT: class: DUTForwardModule; source: /home/piyan/XS/workspace/output/task-000037/workspace/ut&#95;project/dut/ForwardModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.2566750079859048 | not recorded |
| call | passed | 0.07053977600298822 | not recorded |
| teardown | passed | 0.28088868502527475 | not recorded |

**setup uncertainty:** reason: CboType zero encoding (cboType==3) is inferred pending MemCommon.scala (FWD-ENCODING-OPEN); reference: ut&#95;project/docs/spec/verification/ForwardModule.md

**call uncertainty:** reason: CboType zero encoding (cboType==3) is inferred pending MemCommon.scala (FWD-ENCODING-OPEN); reference: ut&#95;project/docs/spec/verification/ForwardModule.md

**teardown uncertainty:** reason: CboType zero encoding (cboType==3) is inferred pending MemCommon.scala (FWD-ENCODING-OPEN); reference: ut&#95;project/docs/spec/verification/ForwardModule.md

</details>

<a id="case-27"></a>

<details><summary>C27 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;s&#95;concurrent</summary>

- selftest: false; roles: random; scenario tags: S-CONCURRENT
- declared_native_seed: 959320; effective native seed: not proved by receipt.
- Native DUT: class: DUTForwardModule; source: /home/piyan/XS/workspace/output/task-000037/workspace/ut&#95;project/dut/ForwardModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b38ad959b62637d7afff87fb24fd28d2e0f266a9cb4098aee00b5d1274ffb82
- Waveform: [results/20261226T014716Z-cea205eb/waveforms/main/dut-24.fst](../results/20261226T014716Z-cea205eb/waveforms/main/dut-24.fst); DUT: class: DUTForwardModule; source: /home/piyan/XS/workspace/output/task-000037/workspace/ut&#95;project/dut/ForwardModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.19165135500952601 | not recorded |
| call | passed | 0.3221217100508511 | not recorded |
| teardown | passed | 0.24642266402952373 | not recorded |

</details>

<a id="case-28"></a>

<details><summary>C28 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;s&#95;concurrent&#95;settled&#95;controls</summary>

- selftest: false; roles: random; scenario tags: S-CONCURRENT
- declared_native_seed: 959320; effective native seed: not proved by receipt.
- Native DUT: class: DUTForwardModule; source: /home/piyan/XS/workspace/output/task-000037/workspace/ut&#95;project/dut/ForwardModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b38ad959b62637d7afff87fb24fd28d2e0f266a9cb4098aee00b5d1274ffb82
- Waveform: [results/20261226T014716Z-cea205eb/waveforms/main/dut-27.fst](../results/20261226T014716Z-cea205eb/waveforms/main/dut-27.fst); DUT: class: DUTForwardModule; source: /home/piyan/XS/workspace/output/task-000037/workspace/ut&#95;project/dut/ForwardModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.23891550209373236 | not recorded |
| call | passed | 0.20119558298029006 | not recorded |
| teardown | passed | 0.2396990971174091 | not recorded |

</details>

<a id="case-29"></a>

<details><summary>C29 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;s&#95;cross&#95;16b</summary>

- selftest: false; roles: —; scenario tags: S-CROSS-16B
- declared_native_seed: 959320; effective native seed: not proved by receipt.
- Native DUT: class: DUTForwardModule; source: /home/piyan/XS/workspace/output/task-000037/workspace/ut&#95;project/dut/ForwardModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b38ad959b62637d7afff87fb24fd28d2e0f266a9cb4098aee00b5d1274ffb82
- Waveform: [results/20261226T014716Z-cea205eb/waveforms/main/dut-13.fst](../results/20261226T014716Z-cea205eb/waveforms/main/dut-13.fst); DUT: class: DUTForwardModule; source: /home/piyan/XS/workspace/output/task-000037/workspace/ut&#95;project/dut/ForwardModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.23433049698360264 | not recorded |
| call | passed | 0.10368418204598129 | not recorded |
| teardown | passed | 0.27104148804210126 | not recorded |

</details>

<a id="case-30"></a>

<details><summary>C30 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;s&#95;cross&#95;16b&#95;full&#95;bank&#95;next16b&#95;sweep</summary>

- selftest: false; roles: —; scenario tags: S-BYTE-ROTATE, S-CROSS-16B
- declared_native_seed: 959320; effective native seed: not proved by receipt.
- Native DUT: class: DUTForwardModule; source: /home/piyan/XS/workspace/output/task-000037/workspace/ut&#95;project/dut/ForwardModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b38ad959b62637d7afff87fb24fd28d2e0f266a9cb4098aee00b5d1274ffb82
- Waveform: [results/20261226T014716Z-cea205eb/waveforms/main/dut-29.fst](../results/20261226T014716Z-cea205eb/waveforms/main/dut-29.fst); DUT: class: DUTForwardModule; source: /home/piyan/XS/workspace/output/task-000037/workspace/ut&#95;project/dut/ForwardModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.1903595698531717 | not recorded |
| call | passed | 4.9367620148696005 | not recorded |
| teardown | passed | 0.25629070308059454 | not recorded |

</details>

<a id="case-31"></a>

<details><summary>C31 · FAIL · tests/test&#95;scenario&#95;templates.py::test&#95;s&#95;cross&#95;16b&#95;page&#95;boundary&#95;no&#95;carry</summary>

- selftest: false; roles: —; scenario tags: S-CROSS-16B
- declared_native_seed: 959320; effective native seed: not proved by receipt.
- Native DUT: class: DUTForwardModule; source: /home/piyan/XS/workspace/output/task-000037/workspace/ut&#95;project/dut/ForwardModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b38ad959b62637d7afff87fb24fd28d2e0f266a9cb4098aee00b5d1274ffb82
- Waveform: [results/20261226T014716Z-cea205eb/waveforms/main/dut-14.fst](../results/20261226T014716Z-cea205eb/waveforms/main/dut-14.fst); DUT: class: DUTForwardModule; source: /home/piyan/XS/workspace/output/task-000037/workspace/ut&#95;project/dut/ForwardModule/&#95;&#95;init&#95;&#95;.py
- Associated issues: [docs/bugs/open/BUG-001-CASE-002-跨页长进位误报matchInvalid-当前全量复现/report.md](bugs/open/BUG-001-CASE-002-%E8%B7%A8%E9%A1%B5%E9%95%BF%E8%BF%9B%E4%BD%8D%E8%AF%AF%E6%8A%A5matchInvalid-%E5%BD%93%E5%89%8D%E5%85%A8%E9%87%8F%E5%A4%8D%E7%8E%B0/report.md)

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.27723759901709855 | not recorded |
| call | failed | 0.030733451014384627 | not recorded |
| teardown | passed | 0.2621939252130687 | not recorded |

**call failure:** ge tag 2 at 16B block 0 (vaddr<br>        0x2000, 4B). Independent page-tag model expects no VA/PA match, mask=0 and<br>        matchInvalid=0. Any matchInvalid=1 here is a real RTL long-carry failure<br>        (static candidate S-PADDR-NEXT16-CARRY) and is retained as FAIL.<br>        &quot;&quot;&quot;<br>        ctrl = make&#95; … (see cases.json) … lid&#95;valid&&#35;x27;: 0}&#92;n  actual:   {&&#35;x27;forward&#95;mask&&#35;x27;: 0, &&#35;x27;forward&#95;invalid&&#35;x27;: 0, &&#35;x27;match&#95;invalid&&#35;x27;: 1, &&#35;x27;addr&#95;invalid&#95;valid&&#35;x27;: 0, &&#35;x27;data&#95;invalid&#95;valid&&#35;x27;: 0}&#92;n  differences:&#92;n    match&#95;invalid: expected 0, actual 1&#92;n  status: checked=1, passed=0, failed=1, pending=0, processing=0&quot;}<br><br>checker.py:530: FieldMismatchError

</details>

<a id="case-32"></a>

<details><summary>C32 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;s&#95;cross&#95;page</summary>

- selftest: false; roles: —; scenario tags: S-CROSS-PAGE
- declared_native_seed: 959320; effective native seed: not proved by receipt.
- Native DUT: class: DUTForwardModule; source: /home/piyan/XS/workspace/output/task-000037/workspace/ut&#95;project/dut/ForwardModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b38ad959b62637d7afff87fb24fd28d2e0f266a9cb4098aee00b5d1274ffb82
- Waveform: [results/20261226T014716Z-cea205eb/waveforms/main/dut-15.fst](../results/20261226T014716Z-cea205eb/waveforms/main/dut-15.fst); DUT: class: DUTForwardModule; source: /home/piyan/XS/workspace/output/task-000037/workspace/ut&#95;project/dut/ForwardModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.20031081698834896 | not recorded |
| call | passed | 0.17833015299402177 | not recorded |
| teardown | passed | 0.30765003990381956 | not recorded |

</details>

<a id="case-33"></a>

<details><summary>C33 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;s&#95;live&#95;s2</summary>

- selftest: false; roles: —; scenario tags: S-LIVE-S2
- declared_native_seed: 959320; effective native seed: not proved by receipt.
- Native DUT: class: DUTForwardModule; source: /home/piyan/XS/workspace/output/task-000037/workspace/ut&#95;project/dut/ForwardModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b38ad959b62637d7afff87fb24fd28d2e0f266a9cb4098aee00b5d1274ffb82
- Waveform: [results/20261226T014716Z-cea205eb/waveforms/main/dut-23.fst](../results/20261226T014716Z-cea205eb/waveforms/main/dut-23.fst); DUT: class: DUTForwardModule; source: /home/piyan/XS/workspace/output/task-000037/workspace/ut&#95;project/dut/ForwardModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.19449522206559777 | not recorded |
| call | passed | 0.32989300484769046 | not recorded |
| teardown | passed | 0.3086555628105998 | not recorded |

</details>

<a id="case-34"></a>

<details><summary>C34 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;s&#95;select&#95;multi</summary>

- selftest: false; roles: —; scenario tags: S-SELECT-MULTI
- declared_native_seed: 959320; effective native seed: not proved by receipt.
- Native DUT: class: DUTForwardModule; source: /home/piyan/XS/workspace/output/task-000037/workspace/ut&#95;project/dut/ForwardModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b38ad959b62637d7afff87fb24fd28d2e0f266a9cb4098aee00b5d1274ffb82
- Waveform: [results/20261226T014716Z-cea205eb/waveforms/main/dut-9.fst](../results/20261226T014716Z-cea205eb/waveforms/main/dut-9.fst); DUT: class: DUTForwardModule; source: /home/piyan/XS/workspace/output/task-000037/workspace/ut&#95;project/dut/ForwardModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.23142160894349217 | not recorded |
| call | passed | 0.10333406599238515 | not recorded |
| teardown | passed | 0.24644107301719487 | not recorded |

</details>

<a id="case-35"></a>

<details><summary>C35 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;s&#95;select&#95;youngest</summary>

- selftest: false; roles: —; scenario tags: S-SELECT-YOUNGEST
- declared_native_seed: 959320; effective native seed: not proved by receipt.
- Native DUT: class: DUTForwardModule; source: /home/piyan/XS/workspace/output/task-000037/workspace/ut&#95;project/dut/ForwardModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b38ad959b62637d7afff87fb24fd28d2e0f266a9cb4098aee00b5d1274ffb82
- Waveform: [results/20261226T014716Z-cea205eb/waveforms/main/dut-8.fst](../results/20261226T014716Z-cea205eb/waveforms/main/dut-8.fst); DUT: class: DUTForwardModule; source: /home/piyan/XS/workspace/output/task-000037/workspace/ut&#95;project/dut/ForwardModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.2663278910331428 | not recorded |
| call | passed | 0.10762186208739877 | not recorded |
| teardown | passed | 0.2697190211620182 | not recorded |

</details>

<a id="case-36"></a>

<details><summary>C36 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;s&#95;size&#95;domain&#95;sizes&#95;0&#95;to&#95;3</summary>

- selftest: false; roles: —; scenario tags: S-SIZE-DOMAIN
- declared_native_seed: 959320; effective native seed: not proved by receipt.
- Native DUT: class: DUTForwardModule; source: /home/piyan/XS/workspace/output/task-000037/workspace/ut&#95;project/dut/ForwardModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b38ad959b62637d7afff87fb24fd28d2e0f266a9cb4098aee00b5d1274ffb82
- Waveform: [results/20261226T014716Z-cea205eb/waveforms/main/dut-11.fst](../results/20261226T014716Z-cea205eb/waveforms/main/dut-11.fst); DUT: class: DUTForwardModule; source: /home/piyan/XS/workspace/output/task-000037/workspace/ut&#95;project/dut/ForwardModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.18718638201244175 | not recorded |
| call | passed | 0.10013334103859961 | not recorded |
| teardown | passed | 0.2796671949326992 | not recorded |

</details>

<a id="case-37"></a>

<details><summary>C37 · UNCERTAIN · tests/test&#95;scenario&#95;templates.py::test&#95;s&#95;size&#95;domain&#95;sizes&#95;4&#95;to&#95;7&#95;inferred</summary>

- selftest: false; roles: —; scenario tags: S-SIZE-DOMAIN
- declared_native_seed: 959320; effective native seed: not proved by receipt.
- Native DUT: class: DUTForwardModule; source: /home/piyan/XS/workspace/output/task-000037/workspace/ut&#95;project/dut/ForwardModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b38ad959b62637d7afff87fb24fd28d2e0f266a9cb4098aee00b5d1274ffb82
- Waveform: [results/20261226T014716Z-cea205eb/waveforms/main/dut-12.fst](../results/20261226T014716Z-cea205eb/waveforms/main/dut-12.fst); DUT: class: DUTForwardModule; source: /home/piyan/XS/workspace/output/task-000037/workspace/ut&#95;project/dut/ForwardModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.1966194419655949 | not recorded |
| call | passed | 0.1154172399546951 | not recorded |
| teardown | passed | 3.5436759758740664 | not recorded |

**setup uncertainty:** reason: MemorySize 4..7=16B encoding is inferred pending MemCommon.scala (FWD-ENCODING-OPEN); reference: ut&#95;project/docs/spec/verification/ForwardModule.md

**call uncertainty:** reason: MemorySize 4..7=16B encoding is inferred pending MemCommon.scala (FWD-ENCODING-OPEN); reference: ut&#95;project/docs/spec/verification/ForwardModule.md

**teardown uncertainty:** reason: MemorySize 4..7=16B encoding is inferred pending MemCommon.scala (FWD-ENCODING-OPEN); reference: ut&#95;project/docs/spec/verification/ForwardModule.md

</details>

<a id="case-38"></a>

<details><summary>C38 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;s&#95;uq</summary>

- selftest: false; roles: —; scenario tags: S-UQ
- declared_native_seed: 959320; effective native seed: not proved by receipt.
- Native DUT: class: DUTForwardModule; source: /home/piyan/XS/workspace/output/task-000037/workspace/ut&#95;project/dut/ForwardModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b38ad959b62637d7afff87fb24fd28d2e0f266a9cb4098aee00b5d1274ffb82
- Waveform: [results/20261226T014716Z-cea205eb/waveforms/main/dut-22.fst](../results/20261226T014716Z-cea205eb/waveforms/main/dut-22.fst); DUT: class: DUTForwardModule; source: /home/piyan/XS/workspace/output/task-000037/workspace/ut&#95;project/dut/ForwardModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.23991370294243097 | not recorded |
| call | passed | 0.3043242071289569 | not recorded |
| teardown | passed | 0.24740198883228004 | not recorded |

</details>

<a id="case-39"></a>

<details><summary>C39 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;s&#95;vapa&#95;alias&#95;safety</summary>

- selftest: false; roles: —; scenario tags: S-VAPA-ALIAS-SAFETY
- declared_native_seed: 959320; effective native seed: not proved by receipt.
- Native DUT: class: DUTForwardModule; source: /home/piyan/XS/workspace/output/task-000037/workspace/ut&#95;project/dut/ForwardModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b38ad959b62637d7afff87fb24fd28d2e0f266a9cb4098aee00b5d1274ffb82
- Waveform: [results/20261226T014716Z-cea205eb/waveforms/main/dut-16.fst](../results/20261226T014716Z-cea205eb/waveforms/main/dut-16.fst); DUT: class: DUTForwardModule; source: /home/piyan/XS/workspace/output/task-000037/workspace/ut&#95;project/dut/ForwardModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.2440236210823059 | not recorded |
| call | passed | 0.19657715200446546 | not recorded |
| teardown | passed | 0.24266553204506636 | not recorded |

</details>

<a id="case-40"></a>

<details><summary>C40 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;s&#95;vapa&#95;consistency</summary>

- selftest: false; roles: —; scenario tags: S-VAPA-CONSISTENCY
- declared_native_seed: 959320; effective native seed: not proved by receipt.
- Native DUT: class: DUTForwardModule; source: /home/piyan/XS/workspace/output/task-000037/workspace/ut&#95;project/dut/ForwardModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b38ad959b62637d7afff87fb24fd28d2e0f266a9cb4098aee00b5d1274ffb82
- Waveform: [results/20261226T014716Z-cea205eb/waveforms/main/dut-26.fst](../results/20261226T014716Z-cea205eb/waveforms/main/dut-26.fst); DUT: class: DUTForwardModule; source: /home/piyan/XS/workspace/output/task-000037/workspace/ut&#95;project/dut/ForwardModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.18941130000166595 | not recorded |
| call | passed | 0.1342290909960866 | not recorded |
| teardown | passed | 0.26885947305709124 | not recorded |

</details>

<a id="case-41"></a>

<details><summary>C41 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;s&#95;wait&#95;identity&#95;addr</summary>

- selftest: false; roles: —; scenario tags: S-WAIT-IDENTITY-ADDR
- declared_native_seed: 959320; effective native seed: not proved by receipt.
- Native DUT: class: DUTForwardModule; source: /home/piyan/XS/workspace/output/task-000037/workspace/ut&#95;project/dut/ForwardModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b38ad959b62637d7afff87fb24fd28d2e0f266a9cb4098aee00b5d1274ffb82
- Waveform: [results/20261226T014716Z-cea205eb/waveforms/main/dut-19.fst](../results/20261226T014716Z-cea205eb/waveforms/main/dut-19.fst); DUT: class: DUTForwardModule; source: /home/piyan/XS/workspace/output/task-000037/workspace/ut&#95;project/dut/ForwardModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.190602689050138 | not recorded |
| call | passed | 0.17615857301279902 | not recorded |
| teardown | passed | 0.25667608296498656 | not recorded |

</details>

<a id="case-42"></a>

<details><summary>C42 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;s&#95;wait&#95;precise</summary>

- selftest: false; roles: —; scenario tags: S-WAIT-PRECISE
- declared_native_seed: 959320; effective native seed: not proved by receipt.
- Native DUT: class: DUTForwardModule; source: /home/piyan/XS/workspace/output/task-000037/workspace/ut&#95;project/dut/ForwardModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b38ad959b62637d7afff87fb24fd28d2e0f266a9cb4098aee00b5d1274ffb82
- Waveform: [results/20261226T014716Z-cea205eb/waveforms/main/dut-18.fst](../results/20261226T014716Z-cea205eb/waveforms/main/dut-18.fst); DUT: class: DUTForwardModule; source: /home/piyan/XS/workspace/output/task-000037/workspace/ut&#95;project/dut/ForwardModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.19231356494128704 | not recorded |
| call | passed | 0.26949102408252656 | not recorded |
| teardown | passed | 0.23819892504252493 | not recorded |

</details>

<a id="case-43"></a>

<details><summary>C43 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;s&#95;wait&#95;strict</summary>

- selftest: false; roles: —; scenario tags: S-WAIT-STRICT
- declared_native_seed: 959320; effective native seed: not proved by receipt.
- Native DUT: class: DUTForwardModule; source: /home/piyan/XS/workspace/output/task-000037/workspace/ut&#95;project/dut/ForwardModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 4b38ad959b62637d7afff87fb24fd28d2e0f266a9cb4098aee00b5d1274ffb82
- Waveform: [results/20261226T014716Z-cea205eb/waveforms/main/dut-17.fst](../results/20261226T014716Z-cea205eb/waveforms/main/dut-17.fst); DUT: class: DUTForwardModule; source: /home/piyan/XS/workspace/output/task-000037/workspace/ut&#95;project/dut/ForwardModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.19120969413779676 | not recorded |
| call | passed | 0.10938423522748053 | not recorded |
| teardown | passed | 0.2507116689812392 | not recorded |

</details>

### Run provenance and original artifacts

- Recorded runtime: python: /home/piyan/.venvs/ucagent/bin/python; toffee&#95;module: /home/piyan/.venvs/ucagent/lib/python3.12/site-packages/toffee/&#95;&#95;init&#95;&#95;.py; toffee&#95;version: 2.4.1; xcomm&#95;version: 2.1.0
- Recorded selection: keyword: ; markers: ; targets: tests
- Recorded exit code: 1 (not a hardware verdict)
- Source-map identity: files: 46; sha256: 9f800c426d386dbaba2d80e7f959c3ab2e32676b64f9e1b46e9214ff38ce3084
- Receipt signature: 3ab79ad58ec7b39ac41660d7ea50559269a3a1d56f1ffd04d7e9c05a15b84494

The receipt and manifest retain source hashes and build identities. Equal requested or declared seeds do not establish identical native stimulus across versions.

- [results/20261226T014716Z-cea205eb/cases.json](../results/20261226T014716Z-cea205eb/cases.json)
- [results/20261226T014716Z-cea205eb/junit.xml](../results/20261226T014716Z-cea205eb/junit.xml)
- [results/20261226T014716Z-cea205eb/manifest.json](../results/20261226T014716Z-cea205eb/manifest.json)
- [results/20261226T014716Z-cea205eb/receipt.json](../results/20261226T014716Z-cea205eb/receipt.json)
- [results/20261226T014716Z-cea205eb/stderr.log](../results/20261226T014716Z-cea205eb/stderr.log)
- [results/20261226T014716Z-cea205eb/stdout.log](../results/20261226T014716Z-cea205eb/stdout.log)

<!-- toffee-ut-summary:end -->
