
# BitMapFreeList_1 验证报告

## 当前结论

本轮在当前签名全量运行 `results/20261225T164604Z-441dd3a7`（`full_selection=true`，请求种子 381910，构建 `74de36cd…`）下执行全部已登记用例；工具生成的 ToffeeUT result 显示无失败或错误节点，功能覆盖 8 个正式组全部达标，原生覆盖已采集并完成审阅，设施与环境自检通过。当前无失败节点，因此 `docs/bugs/open/` 下无需要新建或对账的 CASE 报告，也不预建 `reproduce.md` 或 `fix.md`。

**交付状态保持 INCOMPLETE，不能视为硬件验收通过**：本任务为 `derive` 输入模式，缺少经独立批准的 BitMapFreeList_1 设计规格。全部 requirement（R-RESET、R-ALLOC-ORDER、R-ALLOC-PREFIX、R-ALLOC-IDLE、R-REFILL、R-REFILL-LATENCY、R-CAPACITY、R-OWNERSHIP、R-LEGAL-DOMAIN、R-SPEC-CONFLICT）仍为 inferred/open。当前动态 PASS 仅表示在推断的候选语义下与独立窗口模型逐拍对齐、未观察到 DUT 违例，不能替代独立正确性证明，也不构成独立确认的硬件通过。

## 实际验收范围

- 功能场景：14 个已声明场景中 11 个 active 场景（S-RESET-BASIC、S-RESET-MID、S-ALLOC-ORDER-SEQ、S-ALLOC-ORDER-TIMING、S-PREFIX-EDGE、S-IDLE-HOLD、S-REFILL-ORDER、S-REFILL-LATENCY、S-CAPACITY-DRAIN、S-OWNERSHIP-ROUNDS、S-LEGAL-DOMAIN-GUARD）均由真实 `DUTBitMapFreeList_1` 节点执行并通过，包含定向用例、静态候选动态复核与三个 `@pytest.mark.random` 约束随机节点（`declared_native_seed=381910`，与 `requested_seed=381910` 一致）。
- 覆盖范围：8 个正式功能覆盖组均达到 `goal=100%`、`collection_complete=true`；原生 line/branch/toggle 覆盖已要求、已采集、已审阅，6 个实际零点均按独立依据登记 justified 并保留原始计数。
- 观察边界：仅通过导出端口（`io_allocateSlot_0..2`、`io_canAllocate_0..2` 等）与独立模型比较；reservedMask、窗口内部槽与指针等无直接导出端口。

## 已知 gap 与残余

- **R-SPEC-CONFLICT（open）**：随附旧基线 `design__freelist.md` 与当前 BitMapFreeList_1 端口/微架构不一致，`design__README.md` 自述未获设计 owner 批准，缺少独立批准设计规格。全部动态结论仅对 inferred 候选语义有效；关闭需要用户/设计 owner 提供与当前 RTL 一致的批准规格并重启复核。
- **S-SPEC-CONFLICT-DEFERRED（deferred/gap）**：因缺独立批准规格保持 deferred，无独立正确性判据，未构造通过样本，也不计入通过信用。
- **S-ILLEGAL-PROBE-EXCLUDED（out-of-domain）**：非法输入探针不属于正常功能合同；导出 SV 不含 `FreeList.scala` 的 `XSError` 断言，合法域由 `LoadQueueRAW` producer 合同与测试生成器保证，不纳入通过信用。
- **S-OLD-BASELINE-OOD（out-of-domain）**：旧基线的延迟回收通道、`validCount`、`empty` 行为在当前 BitMapFreeList_1 端口与实现中不存在，属出本层范围，保持未验证。
- **单拍观察盲区**：`windowCount` 为 3-bit 内部寄存器，导出 `canAllocate_0..2` 只表达 `windowCount>rank` 的饱和前缀，windowCount=4/5/6 单拍不可区分；`allocateWindow` 的 rank>=3 尾部、headPtr/tailPtr 与 reservedMask 无直接导出端口。这些范围由独立模型与连续多拍序列间接闭合，不能以输出全 1 反推具体计数。
- **上层 LoadQueueRAW 出域**：`allocated` 生命周期、enqueue 接受/撤销、地址/掩码写入与 `lqFull` 策略不在本 DUT 证明范围，保持未验证/出域。
- **原生 justified 零点**：line 为生成顶层封装 `BitMapFreeList_1_top.sv:41,42`；branch 为 `BitMapFreeList_1.sv:1562` 的 initial 寄存器初始化 else 支路；toggle 为 `BitMapFreeList_1.sv:71,73,1095` 中模 6 指针 4-bit 扩展的 bit[3]（合法指针 0..5 下恒 0）。原始计数保留，不删 bin、不降低 goal；处置依据见 `docs/reviews/BitMapFreeList_1-stage-evidence.md`。

## 设施与环境状态

- 环境与设施自检（`tests/test_env_fixture_selftest.py` 及 `tests/test_basic_api_contract.py` 中的 selftest 节点）全部通过，无 setup/call/teardown 设施错误。
- 当前签名全量 `results/20261225T164604Z-441dd3a7`（receipt signature `174d825b…`）的 `cases.json`、`receipt.json`、`manifest.json` 相互一致，并与本报告生成区指向同一运行；精确计数与逐例阶段见生成区及 `../results/20261225T164604Z-441dd3a7/cases.json`。
- 原始波形与覆盖原件保留在 `../results/20261225T164604Z-441dd3a7/`；当前无失败节点，`docs/bugs/open/` 无在册报告。

## 下一步

1. 请设计 owner 提供与当前 BitMapFreeList_1 版本一致的批准设计规格（或书面确认当前 RTL 语义），补齐 `R-SPEC-CONFLICT`，并复核受影响的 requirements、scenarios 与独立 expected。
2. 规格确认后按变更影响重新核验受影响的运行与覆盖；若 RTL、顶层封装、构建配置或测试签名变化，先按既有配方重建并复采原生覆盖、重新审阅零点。
3. 当前无 FAIL，不需新建缺陷报告；若后续确认规格与 RTL 冲突或出现失败节点，再按 `docs/bugs/issue_template.md` 与 `UTProject(action="export_case")` 逐例发布 CASE。

# Verification report



<!-- toffee-ut-summary:start -->

## ToffeeUT result

**Delivery status: INCOMPLETE**

- Run: [results/20261225T164604Z-441dd3a7](../results/20261225T164604Z-441dd3a7)
- Full selection: true; requested seed: 381910
- Full machine evidence: [delivery-summary.json](delivery-summary.json)

Counts are exact pytest nodeids. Non-selftest means functional-candidate selection, not proof of implementation or checking. Exit code 0 and coverage hits are not hardware PASS.

| Case population | Total | Raw outcomes |
|---|---:|---|
| all | 25 | PASS: 25 |
| functional | 16 | PASS: 16 |
| selftest | 9 | PASS: 9 |

### Scope and evidence gaps

- Unconfirmed requirements: R-RESET, R-ALLOC-ORDER, R-ALLOC-PREFIX, R-ALLOC-IDLE, R-REFILL, R-REFILL-LATENCY, R-CAPACITY, R-OWNERSHIP, R-LEGAL-DOMAIN, R-SPEC-CONFLICT
- Scope exclusions: S-ILLEGAL-PROBE-EXCLUDED, S-SPEC-CONFLICT-DEFERRED, S-OLD-BASELINE-OOD
- Static candidates: id: S-WRAP-1; source: BitMapFreeList&#95;1/BitMapFreeList&#95;1.sv; status: ruled-out, id: S-REFILL-CAP-1; source: BitMapFreeList&#95;1/BitMapFreeList&#95;1.sv; status: ruled-out, id: S-MASK-1; source: BitMapFreeList&#95;1/BitMapFreeList&#95;1.sv; status: ruled-out

Functional coverage target met: true. Native coverage required: true; review state: complete.

| Native metric | Collection | Hit / found | Zero points | Raw | Effective | Justified | Optional gaps | Target |
|---|---|---:|---:|---:|---:|---:|---:|---|
| line | collected | 252 / 254 | 2 | 99.21% | 100.00% | 2 | 0 | 99% (met) |
| branch | collected | 15 / 16 | 1 | 93.75% | 100.00% | 1 | 0 | 99% (met) |
| toggle | collected | 1126 / 1129 | 3 | 99.73% | 100.00% | 3 | 0 | 90% (met) |

Coverage artifacts: [/home/piyan/XS/workspace/output/task-000023/workspace/ut&#95;project/results/20261225T164604Z-441dd3a7/functional-coverage.json](../results/20261225T164604Z-441dd3a7/functional-coverage.json); [/home/piyan/XS/workspace/output/task-000023/workspace/ut&#95;project/results/20261225T164604Z-441dd3a7/coverage.html](../results/20261225T164604Z-441dd3a7/coverage.html); [/home/piyan/XS/workspace/output/task-000023/workspace/ut&#95;project/results/20261225T164604Z-441dd3a7/native/74de36cdfa869298237d86a123fb015a8a1a2972635454cb31b5ab46da4ff2f9/coverage.dat](../results/20261225T164604Z-441dd3a7/native/74de36cdfa869298237d86a123fb015a8a1a2972635454cb31b5ab46da4ff2f9/coverage.dat)

### Scenario-to-case traceability

Each row is a planned contract. Matches are non-selftest cases with a tagged, passed/failed call phase, not proof of native execution or field checking. Raw outcomes are not requirement verdicts; rows can share nodeids.

Maintained contracts: [design](spec/design/BitMapFreeList_1.md); [verification](spec/verification/BitMapFreeList_1.md); [manual reviews](reviews).

| Scenario | Requirement / basis | Source | Scope / reason | Call-phase cases | Raw outcomes |
|---|---|---|---|---|---|
| S-ALLOC-ORDER-SEQ | R-ALLOC-ORDER / inferred | [BitMapFreeList&#95;1/FreeList.scala&#35;L50-L57](../../BitMapFreeList_1/FreeList.scala#L50-L57) | active | [C3](#case-3), [C15](#case-15), [C14](#case-14), [C17](#case-17), [C25](#case-25) | PASS: 5 |
| S-ALLOC-ORDER-TIMING | R-ALLOC-ORDER / inferred | [BitMapFreeList&#95;1/FreeList.scala&#35;L50-L57](../../BitMapFreeList_1/FreeList.scala#L50-L57) | active | [C18](#case-18) | PASS: 1 |
| S-CAPACITY-DRAIN | R-CAPACITY / inferred | [BitMapFreeList&#95;1/FreeList.scala&#35;L53-L57](../../BitMapFreeList_1/FreeList.scala#L53-L57) | active | [C14](#case-14), [C19](#case-19) | PASS: 2 |
| S-IDLE-HOLD | R-ALLOC-IDLE / inferred | [BitMapFreeList&#95;1/FreeList.scala&#35;L100-L110](../../BitMapFreeList_1/FreeList.scala#L100-L110) | active | [C1](#case-1) | PASS: 1 |
| S-ILLEGAL-PROBE-EXCLUDED | R-LEGAL-DOMAIN / inferred | [BitMapFreeList&#95;1/LoadQueueRAW.scala&#35;L121-L146](../../BitMapFreeList_1/LoadQueueRAW.scala#L121-L146) | out-of-domain / 导出 SV 无 XSError 断言且合法域由 LoadQueueRAW producer 与测试生成器保证；非法探针不作为正常功能反例，承接方为上层 LoadQueueRAW producer 与后续独立合同；当前不纳入通过信用。 | No matching call-phase candidates recorded | — |
| S-LEGAL-DOMAIN-GUARD | R-LEGAL-DOMAIN / inferred | [BitMapFreeList&#95;1/LoadQueueRAW.scala&#35;L121-L146](../../BitMapFreeList_1/LoadQueueRAW.scala#L121-L146) | active | [C3](#case-3), [C2](#case-2), [C16](#case-16), [C15](#case-15), [C14](#case-14), [C17](#case-17), [C21](#case-21) | PASS: 7 |
| S-OLD-BASELINE-OOD | R-SPEC-CONFLICT / open | [BitMapFreeList&#95;1/design&#95;&#95;freelist.md&#35;微架构行为](../../BitMapFreeList_1/design__freelist.md#%E5%BE%AE%E6%9E%B6%E6%9E%84%E8%A1%8C%E4%B8%BA) | out-of-domain / 旧基线行为在当前 BitMapFreeList&#95;1 端口与实现中不存在，属出本层范围；承接方为设计 owner/上层需求确认，不能作为当前 DUT 的验证通过或覆盖信用。 | No matching call-phase candidates recorded | — |
| S-OWNERSHIP-ROUNDS | R-OWNERSHIP / inferred | [BitMapFreeList&#95;1/FreeList.scala&#35;L104-L122](../../BitMapFreeList_1/FreeList.scala#L104-L122) | active | [C14](#case-14), [C20](#case-20), [C25](#case-25) | PASS: 3 |
| S-PREFIX-EDGE | R-ALLOC-PREFIX / inferred | [BitMapFreeList&#95;1/FreeList.scala&#35;L52-L57](../../BitMapFreeList_1/FreeList.scala#L52-L57) | active | [C2](#case-2), [C21](#case-21) | PASS: 2 |
| S-REFILL-LATENCY | R-REFILL-LATENCY / inferred | [BitMapFreeList&#95;1/FreeList.scala&#35;L86-L102](../../BitMapFreeList_1/FreeList.scala#L86-L102) | active | [C15](#case-15), [C22](#case-22), [C25](#case-25) | PASS: 3 |
| S-REFILL-ORDER | R-REFILL / inferred | [BitMapFreeList&#95;1/FreeList.scala&#35;L62-L110](../../BitMapFreeList_1/FreeList.scala#L62-L110) | active | [C15](#case-15), [C23](#case-23) | PASS: 2 |
| S-RESET-BASIC | R-RESET / inferred | [BitMapFreeList&#95;1/FreeList.scala&#35;L40-L49](../../BitMapFreeList_1/FreeList.scala#L40-L49) | active | [C4](#case-4) | PASS: 1 |
| S-RESET-MID | R-RESET / inferred | [BitMapFreeList&#95;1/FreeList.scala&#35;L40-L49](../../BitMapFreeList_1/FreeList.scala#L40-L49) | active | [C16](#case-16), [C24](#case-24) | PASS: 2 |
| S-SPEC-CONFLICT-DEFERRED | R-SPEC-CONFLICT / open | [BitMapFreeList&#95;1/design&#95;&#95;freelist.md&#35;微架构行为](../../BitMapFreeList_1/design__freelist.md#%E5%BE%AE%E6%9E%B6%E6%9E%84%E8%A1%8C%E4%B8%BA) | deferred / 本任务 document&#95;mode=derive、input&#95;inventory.documents={}，缺经批准的独立规格；design&#95;&#95;README.md 自述未获设计 owner 批准、verification&#95;&#95;README.md 将 freelist&#95;raw 列为骨架；承接方为用户/设计 owner；关闭条件为提供批准规格并重启复核。 | No matching call-phase candidates recorded | — |

### Bug / issue records

Failed case count: 0. Current-run issue record count: 0. Independent root-cause count: not established. Each current failure needs its own CASE report.

### Detailed cases

Look up the exact nodeid in [cases.json](../results/20261225T164604Z-441dd3a7/cases.json) for full phase fields, capture text and truncation counts. Scenario tags refer to the planned contracts above. Implementation status, accepted stimulus, actual comparisons and per-UID completion are not established by this run receipt. Captured messages are not parsed into comparisons, completion or effective seed evidence. Waveform links do not prove analysis or continued file availability.

<a id="case-1"></a>

<details><summary>C1 · PASS · tests/test&#95;basic&#95;api&#95;contract.py::test&#95;api&#95;idle&#95;hold&#95;full&#95;window&#95;and&#95;no&#95;refill&#95;source</summary>

- selftest: false; roles: api; scenario tags: S-IDLE-HOLD
- declared_native_seed: 381910; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;1; source: /home/piyan/XS/workspace/output/task-000023/workspace/ut&#95;project/dut/BitMapFreeList&#95;1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 74de36cdfa869298237d86a123fb015a8a1a2972635454cb31b5ab46da4ff2f9
- Waveform: [results/20261225T164604Z-441dd3a7/waveforms/main/dut-3.fst](../results/20261225T164604Z-441dd3a7/waveforms/main/dut-3.fst); DUT: class: DUTBitMapFreeList&#95;1; source: /home/piyan/XS/workspace/output/task-000023/workspace/ut&#95;project/dut/BitMapFreeList&#95;1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.013913276139646769 | not recorded |
| call | passed | 0.014318232890218496 | not recorded |
| teardown | passed | 0.019635281059890985 | not recorded |

</details>

<a id="case-2"></a>

<details><summary>C2 · PASS · tests/test&#95;basic&#95;api&#95;contract.py::test&#95;api&#95;legal&#95;domain&#95;admission&#95;and&#95;prefix&#95;boundaries</summary>

- selftest: false; roles: api; scenario tags: S-LEGAL-DOMAIN-GUARD, S-PREFIX-EDGE
- declared_native_seed: 381910; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;1; source: /home/piyan/XS/workspace/output/task-000023/workspace/ut&#95;project/dut/BitMapFreeList&#95;1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 74de36cdfa869298237d86a123fb015a8a1a2972635454cb31b5ab46da4ff2f9
- Waveform: [results/20261225T164604Z-441dd3a7/waveforms/main/dut-2.fst](../results/20261225T164604Z-441dd3a7/waveforms/main/dut-2.fst); DUT: class: DUTBitMapFreeList&#95;1; source: /home/piyan/XS/workspace/output/task-000023/workspace/ut&#95;project/dut/BitMapFreeList&#95;1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.013727196026593447 | not recorded |
| call | passed | 0.007786466041579843 | not recorded |
| teardown | passed | 0.018994023092091084 | not recorded |

</details>

<a id="case-3"></a>

<details><summary>C3 · PASS · tests/test&#95;basic&#95;api&#95;contract.py::test&#95;api&#95;minimal&#95;legal&#95;transaction&#95;independent&#95;oracle</summary>

- selftest: false; roles: api; scenario tags: S-ALLOC-ORDER-SEQ, S-LEGAL-DOMAIN-GUARD
- declared_native_seed: 381910; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;1; source: /home/piyan/XS/workspace/output/task-000023/workspace/ut&#95;project/dut/BitMapFreeList&#95;1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 74de36cdfa869298237d86a123fb015a8a1a2972635454cb31b5ab46da4ff2f9
- Waveform: [results/20261225T164604Z-441dd3a7/waveforms/main/dut-1.fst](../results/20261225T164604Z-441dd3a7/waveforms/main/dut-1.fst); DUT: class: DUTBitMapFreeList&#95;1; source: /home/piyan/XS/workspace/output/task-000023/workspace/ut&#95;project/dut/BitMapFreeList&#95;1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.014552796026691794 | not recorded |
| call | passed | 0.004679400008171797 | not recorded |
| teardown | passed | 0.02162160794250667 | not recorded |

</details>

<a id="case-4"></a>

<details><summary>C4 · PASS · tests/test&#95;basic&#95;api&#95;contract.py::test&#95;api&#95;reset&#95;basic&#95;two&#95;legal&#95;initial&#95;states</summary>

- selftest: false; roles: api; scenario tags: S-RESET-BASIC
- declared_native_seed: 381910; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;1; source: /home/piyan/XS/workspace/output/task-000023/workspace/ut&#95;project/dut/BitMapFreeList&#95;1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 74de36cdfa869298237d86a123fb015a8a1a2972635454cb31b5ab46da4ff2f9
- Waveform: [results/20261225T164604Z-441dd3a7/waveforms/main/dut-0.fst](../results/20261225T164604Z-441dd3a7/waveforms/main/dut-0.fst); DUT: class: DUTBitMapFreeList&#95;1; source: /home/piyan/XS/workspace/output/task-000023/workspace/ut&#95;project/dut/BitMapFreeList&#95;1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.014716883189976215 | not recorded |
| call | passed | 0.011563617968931794 | not recorded |
| teardown | passed | 0.019409589935094118 | not recorded |

</details>

<a id="case-5"></a>

<details><summary>C5 · PASS · tests/test&#95;basic&#95;api&#95;contract.py::test&#95;basic&#95;api&#95;legal&#95;domain&#95;rejected&#95;before&#95;emission</summary>

- selftest: true; roles: api; scenario tags: —
- declared_native_seed: 381910; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;1; source: /home/piyan/XS/workspace/output/task-000023/workspace/ut&#95;project/dut/BitMapFreeList&#95;1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 74de36cdfa869298237d86a123fb015a8a1a2972635454cb31b5ab46da4ff2f9

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01089833490550518 | not recorded |
| call | passed | 0.004320623818784952 | not recorded |
| teardown | passed | 0.01190817216411233 | not recorded |

</details>

<a id="case-6"></a>

<details><summary>C6 · PASS · tests/test&#95;basic&#95;api&#95;contract.py::test&#95;basic&#95;api&#95;minimal&#95;legal&#95;transaction&#95;fixed&#95;expected</summary>

- selftest: true; roles: api; scenario tags: —
- declared_native_seed: 381910; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;1; source: /home/piyan/XS/workspace/output/task-000023/workspace/ut&#95;project/dut/BitMapFreeList&#95;1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 74de36cdfa869298237d86a123fb015a8a1a2972635454cb31b5ab46da4ff2f9

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03954420890659094 | not recorded |
| call | passed | 0.0044154969509691 | not recorded |
| teardown | passed | 0.012639551889151335 | not recorded |

</details>

<a id="case-7"></a>

<details><summary>C7 · PASS · tests/test&#95;basic&#95;api&#95;contract.py::test&#95;request&#95;contract&#95;rejects&#95;missing&#95;unknown&#95;and&#95;out&#95;of&#95;range</summary>

- selftest: true; roles: api; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0004244479350745678 | not recorded |
| call | passed | 0.0004652771167457104 | not recorded |
| teardown | passed | 0.00024671084247529507 | not recorded |

</details>

<a id="case-8"></a>

<details><summary>C8 · PASS · tests/test&#95;env&#95;fixture&#95;selftest.py::test&#95;aux&#95;coverage&#95;local&#95;sampling&#95;and&#95;consistency</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00010018190369009972 | not recorded |
| call | passed | 0.004943639039993286 | not recorded |
| teardown | passed | 0.00013521313667297363 | not recorded |

</details>

<a id="case-9"></a>

<details><summary>C9 · PASS · tests/test&#95;env&#95;fixture&#95;selftest.py::test&#95;checker&#95;input&#95;identity&#95;and&#95;invariant&#95;guards</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00018554297275841236 | not recorded |
| call | passed | 0.0002972718793898821 | not recorded |
| teardown | passed | 0.00011115591041743755 | not recorded |

</details>

<a id="case-10"></a>

<details><summary>C10 · PASS · tests/test&#95;env&#95;fixture&#95;selftest.py::test&#95;env&#95;legal&#95;cycle&#95;control</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 381910; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;1; source: /home/piyan/XS/workspace/output/task-000023/workspace/ut&#95;project/dut/BitMapFreeList&#95;1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 74de36cdfa869298237d86a123fb015a8a1a2972635454cb31b5ab46da4ff2f9

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.013141443952918053 | not recorded |
| call | passed | 0.011503338813781738 | not recorded |
| teardown | passed | 0.015367995947599411 | not recorded |

</details>

<a id="case-11"></a>

<details><summary>C11 · PASS · tests/test&#95;env&#95;fixture&#95;selftest.py::test&#95;env&#95;legal&#95;domain&#95;guard&#95;blocks&#95;bad&#95;inputs</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 381910; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;1; source: /home/piyan/XS/workspace/output/task-000023/workspace/ut&#95;project/dut/BitMapFreeList&#95;1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 74de36cdfa869298237d86a123fb015a8a1a2972635454cb31b5ab46da4ff2f9

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.013947150902822614 | not recorded |
| call | passed | 0.00408907700330019 | not recorded |
| teardown | passed | 0.011630261084064841 | not recorded |

</details>

<a id="case-12"></a>

<details><summary>C12 · PASS · tests/test&#95;env&#95;fixture&#95;selftest.py::test&#95;env&#95;wrong&#95;expected&#95;detected&#95;at&#95;response</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 381910; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;1; source: /home/piyan/XS/workspace/output/task-000023/workspace/ut&#95;project/dut/BitMapFreeList&#95;1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 74de36cdfa869298237d86a123fb015a8a1a2972635454cb31b5ab46da4ff2f9

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01089042192324996 | not recorded |
| call | passed | 0.003088033990934491 | not recorded |
| teardown | passed | 0.010373434983193874 | not recorded |

</details>

<a id="case-13"></a>

<details><summary>C13 · PASS · tests/test&#95;env&#95;fixture&#95;selftest.py::test&#95;model&#95;legal&#95;and&#95;single&#95;error&#95;controls</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00010574795305728912 | not recorded |
| call | passed | 0.0003021990414708853 | not recorded |
| teardown | passed | 0.00010407296940684319 | not recorded |

</details>

<a id="case-14"></a>

<details><summary>C14 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;capacity&#95;and&#95;ownership&#95;rounds</summary>

- selftest: false; roles: random; scenario tags: S-ALLOC-ORDER-SEQ, S-CAPACITY-DRAIN, S-LEGAL-DOMAIN-GUARD, S-OWNERSHIP-ROUNDS
- declared_native_seed: 381910; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;1; source: /home/piyan/XS/workspace/output/task-000023/workspace/ut&#95;project/dut/BitMapFreeList&#95;1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 74de36cdfa869298237d86a123fb015a8a1a2972635454cb31b5ab46da4ff2f9
- Waveform: [results/20261225T164604Z-441dd3a7/waveforms/main/dut-6.fst](../results/20261225T164604Z-441dd3a7/waveforms/main/dut-6.fst); DUT: class: DUTBitMapFreeList&#95;1; source: /home/piyan/XS/workspace/output/task-000023/workspace/ut&#95;project/dut/BitMapFreeList&#95;1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.011726266937330365 | not recorded |
| call | passed | 0.05842004483565688 | not recorded |
| teardown | passed | 0.015879774931818247 | not recorded |

</details>

<a id="case-15"></a>

<details><summary>C15 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;mixed&#95;legal&#95;workload</summary>

- selftest: false; roles: random; scenario tags: S-ALLOC-ORDER-SEQ, S-LEGAL-DOMAIN-GUARD, S-REFILL-LATENCY, S-REFILL-ORDER
- declared_native_seed: 381910; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;1; source: /home/piyan/XS/workspace/output/task-000023/workspace/ut&#95;project/dut/BitMapFreeList&#95;1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 74de36cdfa869298237d86a123fb015a8a1a2972635454cb31b5ab46da4ff2f9
- Waveform: [results/20261225T164604Z-441dd3a7/waveforms/main/dut-5.fst](../results/20261225T164604Z-441dd3a7/waveforms/main/dut-5.fst); DUT: class: DUTBitMapFreeList&#95;1; source: /home/piyan/XS/workspace/output/task-000023/workspace/ut&#95;project/dut/BitMapFreeList&#95;1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.012051037978380919 | not recorded |
| call | passed | 0.18966650101356208 | not recorded |
| teardown | passed | 0.016223039012402296 | not recorded |

</details>

<a id="case-16"></a>

<details><summary>C16 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;reset&#95;mid&#95;histories</summary>

- selftest: false; roles: random; scenario tags: S-LEGAL-DOMAIN-GUARD, S-RESET-MID
- declared_native_seed: 381910; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;1; source: /home/piyan/XS/workspace/output/task-000023/workspace/ut&#95;project/dut/BitMapFreeList&#95;1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 74de36cdfa869298237d86a123fb015a8a1a2972635454cb31b5ab46da4ff2f9
- Waveform: [results/20261225T164604Z-441dd3a7/waveforms/main/dut-4.fst](../results/20261225T164604Z-441dd3a7/waveforms/main/dut-4.fst); DUT: class: DUTBitMapFreeList&#95;1; source: /home/piyan/XS/workspace/output/task-000023/workspace/ut&#95;project/dut/BitMapFreeList&#95;1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.011602029902860522 | not recorded |
| call | passed | 0.037429742980748415 | not recorded |
| teardown | passed | 0.01498286402784288 | not recorded |

</details>

<a id="case-17"></a>

<details><summary>C17 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;alloc&#95;order&#95;seq&#95;full&#95;fifo&#95;legal&#95;domain</summary>

- selftest: false; roles: —; scenario tags: S-ALLOC-ORDER-SEQ, S-LEGAL-DOMAIN-GUARD
- declared_native_seed: 381910; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;1; source: /home/piyan/XS/workspace/output/task-000023/workspace/ut&#95;project/dut/BitMapFreeList&#95;1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 74de36cdfa869298237d86a123fb015a8a1a2972635454cb31b5ab46da4ff2f9
- Waveform: [results/20261225T164604Z-441dd3a7/waveforms/main/dut-13.fst](../results/20261225T164604Z-441dd3a7/waveforms/main/dut-13.fst); DUT: class: DUTBitMapFreeList&#95;1; source: /home/piyan/XS/workspace/output/task-000023/workspace/ut&#95;project/dut/BitMapFreeList&#95;1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.011796430917456746 | not recorded |
| call | passed | 0.020178265869617462 | not recorded |
| teardown | passed | 0.014714135089889169 | not recorded |

</details>

<a id="case-18"></a>

<details><summary>C18 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;alloc&#95;order&#95;timing&#95;combinational&#95;vs&#95;edge</summary>

- selftest: false; roles: —; scenario tags: S-ALLOC-ORDER-TIMING
- declared_native_seed: 381910; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;1; source: /home/piyan/XS/workspace/output/task-000023/workspace/ut&#95;project/dut/BitMapFreeList&#95;1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 74de36cdfa869298237d86a123fb015a8a1a2972635454cb31b5ab46da4ff2f9
- Waveform: [results/20261225T164604Z-441dd3a7/waveforms/main/dut-8.fst](../results/20261225T164604Z-441dd3a7/waveforms/main/dut-8.fst); DUT: class: DUTBitMapFreeList&#95;1; source: /home/piyan/XS/workspace/output/task-000023/workspace/ut&#95;project/dut/BitMapFreeList&#95;1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.011444977950304747 | not recorded |
| call | passed | 0.007245979970321059 | not recorded |
| teardown | passed | 0.014462348073720932 | not recorded |

</details>

<a id="case-19"></a>

<details><summary>C19 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;capacity&#95;drain&#95;exhaustion&#95;and&#95;recovery</summary>

- selftest: false; roles: —; scenario tags: S-CAPACITY-DRAIN
- declared_native_seed: 381910; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;1; source: /home/piyan/XS/workspace/output/task-000023/workspace/ut&#95;project/dut/BitMapFreeList&#95;1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 74de36cdfa869298237d86a123fb015a8a1a2972635454cb31b5ab46da4ff2f9
- Waveform: [results/20261225T164604Z-441dd3a7/waveforms/main/dut-11.fst](../results/20261225T164604Z-441dd3a7/waveforms/main/dut-11.fst); DUT: class: DUTBitMapFreeList&#95;1; source: /home/piyan/XS/workspace/output/task-000023/workspace/ut&#95;project/dut/BitMapFreeList&#95;1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.014323336072266102 | not recorded |
| call | passed | 0.03393146605230868 | not recorded |
| teardown | passed | 0.016837494913488626 | not recorded |

</details>

<a id="case-20"></a>

<details><summary>C20 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;ownership&#95;rounds&#95;two&#95;full&#95;slot&#95;cycles</summary>

- selftest: false; roles: —; scenario tags: S-OWNERSHIP-ROUNDS
- declared_native_seed: 381910; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;1; source: /home/piyan/XS/workspace/output/task-000023/workspace/ut&#95;project/dut/BitMapFreeList&#95;1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 74de36cdfa869298237d86a123fb015a8a1a2972635454cb31b5ab46da4ff2f9
- Waveform: [results/20261225T164604Z-441dd3a7/waveforms/main/dut-12.fst](../results/20261225T164604Z-441dd3a7/waveforms/main/dut-12.fst); DUT: class: DUTBitMapFreeList&#95;1; source: /home/piyan/XS/workspace/output/task-000023/workspace/ut&#95;project/dut/BitMapFreeList&#95;1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.011638666037470102 | not recorded |
| call | passed | 0.04597999295219779 | not recorded |
| teardown | passed | 0.019107979023829103 | not recorded |

</details>

<a id="case-21"></a>

<details><summary>C21 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;prefix&#95;edge&#95;all&#95;window&#95;counts</summary>

- selftest: false; roles: —; scenario tags: S-LEGAL-DOMAIN-GUARD, S-PREFIX-EDGE
- declared_native_seed: 381910; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;1; source: /home/piyan/XS/workspace/output/task-000023/workspace/ut&#95;project/dut/BitMapFreeList&#95;1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 74de36cdfa869298237d86a123fb015a8a1a2972635454cb31b5ab46da4ff2f9
- Waveform: [results/20261225T164604Z-441dd3a7/waveforms/main/dut-14.fst](../results/20261225T164604Z-441dd3a7/waveforms/main/dut-14.fst); DUT: class: DUTBitMapFreeList&#95;1; source: /home/piyan/XS/workspace/output/task-000023/workspace/ut&#95;project/dut/BitMapFreeList&#95;1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.015597518999129534 | not recorded |
| call | passed | 0.030972784152254462 | not recorded |
| teardown | passed | 0.015206491108983755 | not recorded |

</details>

<a id="case-22"></a>

<details><summary>C22 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;refill&#95;latency&#95;start&#95;of&#95;cycle&#95;qualification</summary>

- selftest: false; roles: —; scenario tags: S-REFILL-LATENCY
- declared_native_seed: 381910; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;1; source: /home/piyan/XS/workspace/output/task-000023/workspace/ut&#95;project/dut/BitMapFreeList&#95;1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 74de36cdfa869298237d86a123fb015a8a1a2972635454cb31b5ab46da4ff2f9
- Waveform: [results/20261225T164604Z-441dd3a7/waveforms/main/dut-10.fst](../results/20261225T164604Z-441dd3a7/waveforms/main/dut-10.fst); DUT: class: DUTBitMapFreeList&#95;1; source: /home/piyan/XS/workspace/output/task-000023/workspace/ut&#95;project/dut/BitMapFreeList&#95;1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.011501932051032782 | not recorded |
| call | passed | 0.019277768908068538 | not recorded |
| teardown | passed | 0.17323821689933538 | not recorded |

</details>

<a id="case-23"></a>

<details><summary>C23 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;refill&#95;order&#95;ascending&#95;unreserved&#95;selection</summary>

- selftest: false; roles: —; scenario tags: S-REFILL-ORDER
- declared_native_seed: 381910; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;1; source: /home/piyan/XS/workspace/output/task-000023/workspace/ut&#95;project/dut/BitMapFreeList&#95;1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 74de36cdfa869298237d86a123fb015a8a1a2972635454cb31b5ab46da4ff2f9
- Waveform: [results/20261225T164604Z-441dd3a7/waveforms/main/dut-9.fst](../results/20261225T164604Z-441dd3a7/waveforms/main/dut-9.fst); DUT: class: DUTBitMapFreeList&#95;1; source: /home/piyan/XS/workspace/output/task-000023/workspace/ut&#95;project/dut/BitMapFreeList&#95;1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.011400260031223297 | not recorded |
| call | passed | 0.06309362617321312 | not recorded |
| teardown | passed | 0.016537209041416645 | not recorded |

</details>

<a id="case-24"></a>

<details><summary>C24 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;reset&#95;mid&#95;async&#95;clears&#95;noninitial&#95;state</summary>

- selftest: false; roles: —; scenario tags: S-RESET-MID
- declared_native_seed: 381910; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;1; source: /home/piyan/XS/workspace/output/task-000023/workspace/ut&#95;project/dut/BitMapFreeList&#95;1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 74de36cdfa869298237d86a123fb015a8a1a2972635454cb31b5ab46da4ff2f9
- Waveform: [results/20261225T164604Z-441dd3a7/waveforms/main/dut-7.fst](../results/20261225T164604Z-441dd3a7/waveforms/main/dut-7.fst); DUT: class: DUTBitMapFreeList&#95;1; source: /home/piyan/XS/workspace/output/task-000023/workspace/ut&#95;project/dut/BitMapFreeList&#95;1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.011606809915974736 | not recorded |
| call | passed | 0.010246770922094584 | not recorded |
| teardown | passed | 0.014562994008883834 | not recorded |

</details>

<a id="case-25"></a>

<details><summary>C25 · PASS · tests/test&#95;static&#95;candidate&#95;targets.py::test&#95;static&#95;candidates&#95;wrap&#95;refillcap&#95;mask&#95;boundaries</summary>

- selftest: false; roles: —; scenario tags: S-ALLOC-ORDER-SEQ, S-OWNERSHIP-ROUNDS, S-REFILL-LATENCY
- declared_native_seed: 381910; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;1; source: /home/piyan/XS/workspace/output/task-000023/workspace/ut&#95;project/dut/BitMapFreeList&#95;1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 74de36cdfa869298237d86a123fb015a8a1a2972635454cb31b5ab46da4ff2f9
- Waveform: [results/20261225T164604Z-441dd3a7/waveforms/main/dut-15.fst](../results/20261225T164604Z-441dd3a7/waveforms/main/dut-15.fst); DUT: class: DUTBitMapFreeList&#95;1; source: /home/piyan/XS/workspace/output/task-000023/workspace/ut&#95;project/dut/BitMapFreeList&#95;1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.011898439144715667 | not recorded |
| call | passed | 0.015356756979599595 | not recorded |
| teardown | passed | 0.015565722016617656 | not recorded |

</details>

### Run provenance and original artifacts

- Recorded runtime: python: /home/piyan/.venvs/ucagent/bin/python; toffee&#95;module: /home/piyan/.venvs/ucagent/lib/python3.12/site-packages/toffee/&#95;&#95;init&#95;&#95;.py; toffee&#95;version: 2.4.1; xcomm&#95;version: 2.1.0
- Recorded selection: keyword: ; markers: ; targets: tests
- Recorded exit code: 0 (not a hardware verdict)
- Source-map identity: files: 48; sha256: 66528d526b88aea4b697a55074a3750dcc22e3a29a24e8332e128e6fb258945e
- Receipt signature: 174d825b1dc0a7e2ee95c58a930fdf5801ff39d9a47e775df5ff4818ef7a27dd

The receipt and manifest retain source hashes and build identities. Equal requested or declared seeds do not establish identical native stimulus across versions.

- [results/20261225T164604Z-441dd3a7/cases.json](../results/20261225T164604Z-441dd3a7/cases.json)
- [results/20261225T164604Z-441dd3a7/junit.xml](../results/20261225T164604Z-441dd3a7/junit.xml)
- [results/20261225T164604Z-441dd3a7/manifest.json](../results/20261225T164604Z-441dd3a7/manifest.json)
- [results/20261225T164604Z-441dd3a7/receipt.json](../results/20261225T164604Z-441dd3a7/receipt.json)
- [results/20261225T164604Z-441dd3a7/stderr.log](../results/20261225T164604Z-441dd3a7/stderr.log)
- [results/20261225T164604Z-441dd3a7/stdout.log](../results/20261225T164604Z-441dd3a7/stdout.log)

<!-- toffee-ut-summary:end -->
