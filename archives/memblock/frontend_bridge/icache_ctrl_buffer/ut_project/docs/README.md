
# Verification report

## 当前结论

本任务在 derive 输入模式下完成 ICacheCtrlBuffer 的 Toffee UT 环境、模型/判据、功能用例、随机用例与原生覆盖验证。当前有效完整运行（见下方 ToffeeUT 生成摘要区与 [delivery-summary.json](delivery-summary.json)）的全部节点通过，无 FAIL/ERROR/UNCERTAIN/SKIP 节点；因此本轮不创建 `docs/bugs/open/` 下的 CASE 目录，也没有 open 缺陷报告需要逐例对账。

**实际验收范围**：24 个 active 场景经真实 DUT 端口以事务 API 驱动，覆盖 A/D 通道顺序、容量、背压、字段、无直通、同拍入出队与跨通道独立；另有 reset 可观察恢复用例、复位期候选探针及 8 个约束随机节点（seed=7）。判据来自输入握手历史与独立两级 FIFO 模型及 `finish(observe_cycles=4)` 完成义务，不读取 DUT 内部状态。上述 PASS 只代表在当前推断要求下的功能候选结果，不构成已确认硬件验收通过。

**已知缺口（未静默消除）**：

- 16 条 requirement 仍为 inferred/open，derive 模式下缺少独立行为合同：O-1 独立 TileLink Buffer 合同与 `BufferParams.default` 取值、O-2 A 输出 param/corrupt 裁剪与 D 输入 param/sink/denied/corrupt 绑零切点、O-3 复位语义与在途取消、O-4 TileLink/上游合法输入域、O-5 版本基线、O-6 验收口径选择。
- 3 个场景保持 deferred/gap：S-RESET-BOUNDARY（O-3）、S-FIELD-A-CROP（O-2）、S-FIELD-D-ZERO（O-2）。
- 6 个静态候选保持 unconfirmed（未改标 rtl）：S-RESET-A-HANDSHAKE-1、S-RESET-D-HANDSHAKE-1、S-RESET-RAM-1、S-FIELD-A-CROP-1、S-FIELD-D-ZERO-1、S-PARAM-DEFAULT-1，详见 [静态候选审查](reviews/ICacheCtrlBuffer-static-review.md)。
- 覆盖要求/采集/复核：功能覆盖目标已达标（5 组均 100%，无非法命中或采集不完整）；原生覆盖 required=true，line/branch/toggle 已采集且审阅完成（7 个零点全部 justified、0 optional gap，justified 后有效覆盖 100% 并达到阈值，逐点依据见 [分阶段复核证据](reviews/ICacheCtrlBuffer-stage-evidence.md)）。覆盖定义、bin、goal 与排除未修改。

**设施状态**：环境、模型、checker、覆盖采集与 ToffeeUT runner 自检节点均通过，当前无阻塞的验证设施错误。

**下一步**：请设计 owner/协议 owner/用户提供 O-1..O-6 所需的本地独立合同或确认（尤其 `BufferParams.default` 定义、复位/取消语义、字段裁剪切点与合法输入域）；取得后补 S-RESET-BOUNDARY、S-FIELD-A-CROP、S-FIELD-D-ZERO 与 6 个静态候选的定向比较，并复验相关覆盖与审阅。在硬件通过或 RTL 根因确认目标未达成前，交付状态保持 INCOMPLETE。

<!-- toffee-ut-summary:start -->

## ToffeeUT result

**Delivery status: INCOMPLETE**

- Run: [results/20261225T123926Z-a0383812](../results/20261225T123926Z-a0383812)
- Full selection: true; requested seed: 7
- Full machine evidence: [delivery-summary.json](delivery-summary.json)

Counts are exact pytest nodeids. Non-selftest means functional-candidate selection, not proof of implementation or checking. Exit code 0 and coverage hits are not hardware PASS.

| Case population | Total | Raw outcomes |
|---|---:|---|
| all | 51 | PASS: 51 |
| functional | 34 | PASS: 34 |
| selftest | 17 | PASS: 17 |

### Scope and evidence gaps

- Unconfirmed requirements: REQ-A-ORDER, REQ-A-CAPACITY, REQ-A-BACKPRESSURE, REQ-A-FIELDS, REQ-A-NO-BYPASS, REQ-A-SIMUL, REQ-D-ORDER, REQ-D-CAPACITY, REQ-D-BACKPRESSURE, REQ-D-FIELDS, REQ-D-NO-BYPASS, REQ-D-SIMUL, REQ-RESET, REQ-INDEPENDENCE, REQ-FIELD-A-CROP, REQ-FIELD-D-ZERO
- Scope exclusions: S-RESET-BOUNDARY, S-FIELD-A-CROP, S-FIELD-D-ZERO, static:S-RESET-A-HANDSHAKE-1, static:S-RESET-D-HANDSHAKE-1, static:S-RESET-RAM-1, static:S-FIELD-A-CROP-1, static:S-FIELD-D-ZERO-1, static:S-PARAM-DEFAULT-1
- Static candidates: id: S-RESET-A-HANDSHAKE-1; source: ICacheCtrlBuffer/Queue2&#95;TLBundleA&#95;9.sv; status: unconfirmed, id: S-RESET-D-HANDSHAKE-1; source: ICacheCtrlBuffer/Queue2&#95;TLBundleD&#95;10.sv; status: unconfirmed, id: S-RESET-RAM-1; source: ICacheCtrlBuffer/ram&#95;2x117.sv; status: unconfirmed, id: S-FIELD-A-CROP-1; source: ICacheCtrlBuffer/ICacheCtrlBuffer.sv; status: unconfirmed, id: S-FIELD-D-ZERO-1; source: ICacheCtrlBuffer/ICacheCtrlBuffer.sv; status: unconfirmed, id: S-PARAM-DEFAULT-1; source: ICacheCtrlBuffer/MemBlock.scala; status: unconfirmed

Functional coverage target met: true. Native coverage required: true; review state: complete.

| Native metric | Collection | Hit / found | Zero points | Raw | Effective | Justified | Optional gaps | Target |
|---|---|---:|---:|---:|---:|---:|---:|---|
| line | collected | 45 / 47 | 2 | 95.74% | 100.00% | 2 | 0 | 99% (met) |
| branch | collected | 22 / 24 | 2 | 91.67% | 100.00% | 2 | 0 | 99% (met) |
| toggle | collected | 2009 / 2012 | 3 | 99.85% | 100.00% | 3 | 0 | 90% (met) |

Coverage artifacts: [/home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/results/20261225T123926Z-a0383812/functional-coverage.json](../results/20261225T123926Z-a0383812/functional-coverage.json); [/home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/results/20261225T123926Z-a0383812/coverage.html](../results/20261225T123926Z-a0383812/coverage.html); [/home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/results/20261225T123926Z-a0383812/native/0e469587abd8e8f4a3a419a6c0ad3a716cc1e58ada1cfe6b8b560c4295e38ab3/coverage.dat](../results/20261225T123926Z-a0383812/native/0e469587abd8e8f4a3a419a6c0ad3a716cc1e58ada1cfe6b8b560c4295e38ab3/coverage.dat)

### Scenario-to-case traceability

Each row is a planned contract. Matches are non-selftest cases with a tagged, passed/failed call phase, not proof of native execution or field checking. Raw outcomes are not requirement verdicts; rows can share nodeids.

Maintained contracts: [design](spec/design/ICacheCtrlBuffer.md); [verification](spec/verification/ICacheCtrlBuffer.md); [manual reviews](reviews).

| Scenario | Requirement / basis | Source | Scope / reason | Call-phase cases | Raw outcomes |
|---|---|---|---|---|---|
| S-A-BACKPRESSURE-HOLD | REQ-A-BACKPRESSURE / inferred | [ICacheCtrlBuffer/Queue2&#95;TLBundleA&#95;9.sv&#35;L75-L93,L138-L147; ICacheCtrlBuffer/ICacheCtrlBuffer.sv&#35;L85-L108](../../ICacheCtrlBuffer/Queue2_TLBundleA_9.sv#L75-L93%2CL138-L147%3B%20ICacheCtrlBuffer%2FICacheCtrlBuffer.sv%23L85-L108) | active | [C1](#case-1) | PASS: 1 |
| S-A-BACKPRESSURE-LIMIT | REQ-A-BACKPRESSURE / inferred | [ICacheCtrlBuffer/Queue2&#95;TLBundleA&#95;9.sv&#35;L75-L93,L138-L147; ICacheCtrlBuffer/ICacheCtrlBuffer.sv&#35;L85-L108](../../ICacheCtrlBuffer/Queue2_TLBundleA_9.sv#L75-L93%2CL138-L147%3B%20ICacheCtrlBuffer%2FICacheCtrlBuffer.sv%23L85-L108) | active | [C2](#case-2) | PASS: 1 |
| S-A-CAPACITY-EMPTY | REQ-A-CAPACITY / inferred | [ICacheCtrlBuffer/Queue2&#95;TLBundleA&#95;9.sv&#35;L72-L93,L138-L139; ICacheCtrlBuffer/ram&#95;2x117.sv&#35;L71](../../ICacheCtrlBuffer/Queue2_TLBundleA_9.sv#L72-L93%2CL138-L139%3B%20ICacheCtrlBuffer%2Fram_2x117.sv%23L71) | active | [C3](#case-3) | PASS: 1 |
| S-A-CAPACITY-FULL | REQ-A-CAPACITY / inferred | [ICacheCtrlBuffer/Queue2&#95;TLBundleA&#95;9.sv&#35;L72-L93,L138-L139; ICacheCtrlBuffer/ram&#95;2x117.sv&#35;L71](../../ICacheCtrlBuffer/Queue2_TLBundleA_9.sv#L72-L93%2CL138-L139%3B%20ICacheCtrlBuffer%2Fram_2x117.sv%23L71) | active | [C4](#case-4) | PASS: 1 |
| S-A-FIELDS-PATTERNS | REQ-A-FIELDS / inferred | [ICacheCtrlBuffer/ICacheCtrlBuffer.sv&#35;L61-L108; ICacheCtrlBuffer/Queue2&#95;TLBundleA&#95;9.sv&#35;L120-L147](../../ICacheCtrlBuffer/ICacheCtrlBuffer.sv#L61-L108%3B%20ICacheCtrlBuffer%2FQueue2_TLBundleA_9.sv%23L120-L147) | active | [C5](#case-5), [C26](#case-26) | PASS: 2 |
| S-A-NO-BYPASS-EMPTY | REQ-A-NO-BYPASS / inferred | [ICacheCtrlBuffer/Queue2&#95;TLBundleA&#95;9.sv&#35;L75-L93,L138-L139](../../ICacheCtrlBuffer/Queue2_TLBundleA_9.sv#L75-L93%2CL138-L139) | active | [C6](#case-6) | PASS: 1 |
| S-A-NO-BYPASS-FULL | REQ-A-NO-BYPASS / inferred | [ICacheCtrlBuffer/Queue2&#95;TLBundleA&#95;9.sv&#35;L75-L93,L138-L139](../../ICacheCtrlBuffer/Queue2_TLBundleA_9.sv#L75-L93%2CL138-L139) | active | [C7](#case-7) | PASS: 1 |
| S-A-ORDER-BACKPRESSURE | REQ-A-ORDER / inferred | [ICacheCtrlBuffer/ICacheCtrlBuffer.sv&#35;L61-L108; ICacheCtrlBuffer/Queue2&#95;TLBundleA&#95;9.sv&#35;L75-L93,L138-L147](../../ICacheCtrlBuffer/ICacheCtrlBuffer.sv#L61-L108%3B%20ICacheCtrlBuffer%2FQueue2_TLBundleA_9.sv%23L75-L93%2CL138-L147) | active | [C8](#case-8), [C27](#case-27) | PASS: 2 |
| S-A-ORDER-BASIC | REQ-A-ORDER / inferred | [ICacheCtrlBuffer/ICacheCtrlBuffer.sv&#35;L61-L108; ICacheCtrlBuffer/Queue2&#95;TLBundleA&#95;9.sv&#35;L75-L93,L138-L147](../../ICacheCtrlBuffer/ICacheCtrlBuffer.sv#L61-L108%3B%20ICacheCtrlBuffer%2FQueue2_TLBundleA_9.sv%23L75-L93%2CL138-L147) | active | [C9](#case-9) | PASS: 1 |
| S-A-POINTER-WRAP | REQ-A-ORDER / inferred | [ICacheCtrlBuffer/ICacheCtrlBuffer.sv&#35;L61-L108; ICacheCtrlBuffer/Queue2&#95;TLBundleA&#95;9.sv&#35;L75-L93,L138-L147](../../ICacheCtrlBuffer/ICacheCtrlBuffer.sv#L61-L108%3B%20ICacheCtrlBuffer%2FQueue2_TLBundleA_9.sv%23L75-L93%2CL138-L147) | active | [C10](#case-10), [C28](#case-28) | PASS: 2 |
| S-A-SIMUL-STEADY | REQ-A-SIMUL / inferred | [ICacheCtrlBuffer/Queue2&#95;TLBundleA&#95;9.sv&#35;L75-L93,L138-L147; ICacheCtrlBuffer/ICacheCtrlBuffer.sv&#35;L61-L108](../../ICacheCtrlBuffer/Queue2_TLBundleA_9.sv#L75-L93%2CL138-L147%3B%20ICacheCtrlBuffer%2FICacheCtrlBuffer.sv%23L61-L108) | active | [C11](#case-11) | PASS: 1 |
| S-D-BACKPRESSURE-HOLD | REQ-D-BACKPRESSURE / inferred | [ICacheCtrlBuffer/Queue2&#95;TLBundleD&#95;10.sv&#35;L75-L93,L138-L147; ICacheCtrlBuffer/ICacheCtrlBuffer.sv&#35;L133-L156](../../ICacheCtrlBuffer/Queue2_TLBundleD_10.sv#L75-L93%2CL138-L147%3B%20ICacheCtrlBuffer%2FICacheCtrlBuffer.sv%23L133-L156) | active | [C12](#case-12) | PASS: 1 |
| S-D-BACKPRESSURE-LIMIT | REQ-D-BACKPRESSURE / inferred | [ICacheCtrlBuffer/Queue2&#95;TLBundleD&#95;10.sv&#35;L75-L93,L138-L147; ICacheCtrlBuffer/ICacheCtrlBuffer.sv&#35;L133-L156](../../ICacheCtrlBuffer/Queue2_TLBundleD_10.sv#L75-L93%2CL138-L147%3B%20ICacheCtrlBuffer%2FICacheCtrlBuffer.sv%23L133-L156) | active | [C13](#case-13) | PASS: 1 |
| S-D-CAPACITY-EMPTY | REQ-D-CAPACITY / inferred | [ICacheCtrlBuffer/Queue2&#95;TLBundleD&#95;10.sv&#35;L72-L93,L138-L139; ICacheCtrlBuffer/ram&#95;2x80.sv&#35;L71](../../ICacheCtrlBuffer/Queue2_TLBundleD_10.sv#L72-L93%2CL138-L139%3B%20ICacheCtrlBuffer%2Fram_2x80.sv%23L71) | active | [C14](#case-14) | PASS: 1 |
| S-D-CAPACITY-FULL | REQ-D-CAPACITY / inferred | [ICacheCtrlBuffer/Queue2&#95;TLBundleD&#95;10.sv&#35;L72-L93,L138-L139; ICacheCtrlBuffer/ram&#95;2x80.sv&#35;L71](../../ICacheCtrlBuffer/Queue2_TLBundleD_10.sv#L72-L93%2CL138-L139%3B%20ICacheCtrlBuffer%2Fram_2x80.sv%23L71) | active | [C15](#case-15) | PASS: 1 |
| S-D-FIELDS-PATTERNS | REQ-D-FIELDS / inferred | [ICacheCtrlBuffer/ICacheCtrlBuffer.sv&#35;L109-L156; ICacheCtrlBuffer/Queue2&#95;TLBundleD&#95;10.sv&#35;L120-L147](../../ICacheCtrlBuffer/ICacheCtrlBuffer.sv#L109-L156%3B%20ICacheCtrlBuffer%2FQueue2_TLBundleD_10.sv%23L120-L147) | active | [C16](#case-16), [C29](#case-29) | PASS: 2 |
| S-D-NO-BYPASS-EMPTY | REQ-D-NO-BYPASS / inferred | [ICacheCtrlBuffer/Queue2&#95;TLBundleD&#95;10.sv&#35;L75-L93,L138-L139](../../ICacheCtrlBuffer/Queue2_TLBundleD_10.sv#L75-L93%2CL138-L139) | active | [C17](#case-17) | PASS: 1 |
| S-D-NO-BYPASS-FULL | REQ-D-NO-BYPASS / inferred | [ICacheCtrlBuffer/Queue2&#95;TLBundleD&#95;10.sv&#35;L75-L93,L138-L139](../../ICacheCtrlBuffer/Queue2_TLBundleD_10.sv#L75-L93%2CL138-L139) | active | [C18](#case-18) | PASS: 1 |
| S-D-ORDER-BACKPRESSURE | REQ-D-ORDER / inferred | [ICacheCtrlBuffer/ICacheCtrlBuffer.sv&#35;L109-L156; ICacheCtrlBuffer/Queue2&#95;TLBundleD&#95;10.sv&#35;L75-L93,L138-L147](../../ICacheCtrlBuffer/ICacheCtrlBuffer.sv#L109-L156%3B%20ICacheCtrlBuffer%2FQueue2_TLBundleD_10.sv%23L75-L93%2CL138-L147) | active | [C19](#case-19), [C30](#case-30) | PASS: 2 |
| S-D-ORDER-BASIC | REQ-D-ORDER / inferred | [ICacheCtrlBuffer/ICacheCtrlBuffer.sv&#35;L109-L156; ICacheCtrlBuffer/Queue2&#95;TLBundleD&#95;10.sv&#35;L75-L93,L138-L147](../../ICacheCtrlBuffer/ICacheCtrlBuffer.sv#L109-L156%3B%20ICacheCtrlBuffer%2FQueue2_TLBundleD_10.sv%23L75-L93%2CL138-L147) | active | [C20](#case-20) | PASS: 1 |
| S-D-POINTER-WRAP | REQ-D-ORDER / inferred | [ICacheCtrlBuffer/ICacheCtrlBuffer.sv&#35;L109-L156; ICacheCtrlBuffer/Queue2&#95;TLBundleD&#95;10.sv&#35;L75-L93,L138-L147](../../ICacheCtrlBuffer/ICacheCtrlBuffer.sv#L109-L156%3B%20ICacheCtrlBuffer%2FQueue2_TLBundleD_10.sv%23L75-L93%2CL138-L147) | active | [C21](#case-21), [C31](#case-31) | PASS: 2 |
| S-D-SIMUL-STEADY | REQ-D-SIMUL / inferred | [ICacheCtrlBuffer/Queue2&#95;TLBundleD&#95;10.sv&#35;L75-L93,L138-L147; ICacheCtrlBuffer/ICacheCtrlBuffer.sv&#35;L109-L156](../../ICacheCtrlBuffer/Queue2_TLBundleD_10.sv#L75-L93%2CL138-L147%3B%20ICacheCtrlBuffer%2FICacheCtrlBuffer.sv%23L109-L156) | active | [C22](#case-22) | PASS: 1 |
| S-FIELD-A-CROP | REQ-FIELD-A-CROP / open | [ICacheCtrlBuffer/ICacheCtrlBuffer.sv&#35;L101,L107; ICacheCtrlBuffer/Queue2&#95;TLBundleA&#95;9.sv&#35;L129-L136,L141,L147](../../ICacheCtrlBuffer/ICacheCtrlBuffer.sv#L101%2CL107%3B%20ICacheCtrlBuffer%2FQueue2_TLBundleA_9.sv%23L129-L136%2CL141%2CL147) | deferred / auto&#95;out&#95;a&#95;bits&#95;&#42; 无 param/corrupt 导出位，无独立可观察判据（O-2）；需设计 owner 提供接口合同或合法观察路径 | No matching call-phase candidates recorded | — |
| S-FIELD-D-ZERO | REQ-FIELD-D-ZERO / open | [ICacheCtrlBuffer/ICacheCtrlBuffer.sv&#35;L115,L118-L119,L121; ICacheCtrlBuffer/Queue2&#95;TLBundleD&#95;10.sv&#35;L140-L147](../../ICacheCtrlBuffer/ICacheCtrlBuffer.sv#L115%2CL118-L119%2CL121%3B%20ICacheCtrlBuffer%2FQueue2_TLBundleD_10.sv%23L140-L147) | deferred / D 输入侧无 param/sink/denied/corrupt 源字段，恒零仅结构观察且裁剪是否预期未确认（O-2）；需设计 owner 确认接口合同 | No matching call-phase candidates recorded | — |
| S-INDEP-A-STALL-D-FLOW | REQ-INDEPENDENCE / inferred | [ICacheCtrlBuffer/ICacheCtrlBuffer.sv&#35;L61-L156](../../ICacheCtrlBuffer/ICacheCtrlBuffer.sv#L61-L156) | active | [C23](#case-23), [C32](#case-32) | PASS: 2 |
| S-INDEP-D-STALL-A-FLOW | REQ-INDEPENDENCE / inferred | [ICacheCtrlBuffer/ICacheCtrlBuffer.sv&#35;L61-L156](../../ICacheCtrlBuffer/ICacheCtrlBuffer.sv#L61-L156) | active | [C24](#case-24), [C33](#case-33) | PASS: 2 |
| S-RESET-BOUNDARY | REQ-RESET / open | [ICacheCtrlBuffer/Queue2&#95;TLBundleA&#95;9.sv&#35;L80-L94; ICacheCtrlBuffer/Queue2&#95;TLBundleD&#95;10.sv&#35;L80-L94; ICacheCtrlBuffer/ram&#95;2x117.sv&#35;L71-L75; ICacheCtrlBuffer/ram&#95;2x80.sv&#35;L71-L75](../../ICacheCtrlBuffer/Queue2_TLBundleA_9.sv#L80-L94%3B%20ICacheCtrlBuffer%2FQueue2_TLBundleD_10.sv%23L80-L94%3B%20ICacheCtrlBuffer%2Fram_2x117.sv%23L71-L75%3B%20ICacheCtrlBuffer%2Fram_2x80.sv%23L71-L75) | deferred / 复位生效沿、在途条目取消与 RAM 未初始化可见性缺独立合同（O-3）；由设计 owner/协议 owner 提供本地复位合同并重启确认 | No matching call-phase candidates recorded | — |

### Bug / issue records

Failed case count: 0. Current-run issue record count: 0. Independent root-cause count: not established. Each current failure needs its own CASE report.

### Detailed cases

Look up the exact nodeid in [cases.json](../results/20261225T123926Z-a0383812/cases.json) for full phase fields, capture text and truncation counts. Scenario tags refer to the planned contracts above. Implementation status, accepted stimulus, actual comparisons and per-UID completion are not established by this run receipt. Captured messages are not parsed into comparisons, completion or effective seed evidence. Waveform links do not prove analysis or continued file availability.

<a id="case-1"></a>

<details><summary>C1 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;a&#95;backpressure&#95;hold</summary>

- selftest: false; roles: api; scenario tags: S-A-BACKPRESSURE-HOLD
- declared_native_seed: 7; effective native seed: not proved by receipt.
- Native DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0e469587abd8e8f4a3a419a6c0ad3a716cc1e58ada1cfe6b8b560c4295e38ab3
- Waveform: [results/20261225T123926Z-a0383812/waveforms/main/dut-3.fst](../results/20261225T123926Z-a0383812/waveforms/main/dut-3.fst); DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026465544942766428 | not recorded |
| call | passed | 0.017607481917366385 | not recorded |
| teardown | passed | 0.019645450869575143 | not recorded |

</details>

<a id="case-2"></a>

<details><summary>C2 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;a&#95;backpressure&#95;limit</summary>

- selftest: false; roles: api; scenario tags: S-A-BACKPRESSURE-LIMIT
- declared_native_seed: 7; effective native seed: not proved by receipt.
- Native DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0e469587abd8e8f4a3a419a6c0ad3a716cc1e58ada1cfe6b8b560c4295e38ab3
- Waveform: [results/20261225T123926Z-a0383812/waveforms/main/dut-4.fst](../results/20261225T123926Z-a0383812/waveforms/main/dut-4.fst); DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.019309853902086616 | not recorded |
| call | passed | 0.019070327980443835 | not recorded |
| teardown | passed | 0.04981468594633043 | not recorded |

</details>

<a id="case-3"></a>

<details><summary>C3 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;a&#95;capacity&#95;empty</summary>

- selftest: false; roles: api; scenario tags: S-A-CAPACITY-EMPTY
- declared_native_seed: 7; effective native seed: not proved by receipt.
- Native DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0e469587abd8e8f4a3a419a6c0ad3a716cc1e58ada1cfe6b8b560c4295e38ab3
- Waveform: [results/20261225T123926Z-a0383812/waveforms/main/dut-1.fst](../results/20261225T123926Z-a0383812/waveforms/main/dut-1.fst); DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03006581193767488 | not recorded |
| call | passed | 0.01103831804357469 | not recorded |
| teardown | passed | 0.02854076586663723 | not recorded |

</details>

<a id="case-4"></a>

<details><summary>C4 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;a&#95;capacity&#95;full</summary>

- selftest: false; roles: api; scenario tags: S-A-CAPACITY-FULL
- declared_native_seed: 7; effective native seed: not proved by receipt.
- Native DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0e469587abd8e8f4a3a419a6c0ad3a716cc1e58ada1cfe6b8b560c4295e38ab3
- Waveform: [results/20261225T123926Z-a0383812/waveforms/main/dut-2.fst](../results/20261225T123926Z-a0383812/waveforms/main/dut-2.fst); DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.022378907073289156 | not recorded |
| call | passed | 0.019460958894342184 | not recorded |
| teardown | passed | 0.027633390156552196 | not recorded |

</details>

<a id="case-5"></a>

<details><summary>C5 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;a&#95;fields&#95;patterns</summary>

- selftest: false; roles: api; scenario tags: S-A-FIELDS-PATTERNS
- declared_native_seed: 7; effective native seed: not proved by receipt.
- Native DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0e469587abd8e8f4a3a419a6c0ad3a716cc1e58ada1cfe6b8b560c4295e38ab3
- Waveform: [results/20261225T123926Z-a0383812/waveforms/main/dut-9.fst](../results/20261225T123926Z-a0383812/waveforms/main/dut-9.fst); DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02100714505650103 | not recorded |
| call | passed | 0.02042314107529819 | not recorded |
| teardown | passed | 0.030301136896014214 | not recorded |

</details>

<a id="case-6"></a>

<details><summary>C6 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;a&#95;no&#95;bypass&#95;empty</summary>

- selftest: false; roles: api; scenario tags: S-A-NO-BYPASS-EMPTY
- declared_native_seed: 7; effective native seed: not proved by receipt.
- Native DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0e469587abd8e8f4a3a419a6c0ad3a716cc1e58ada1cfe6b8b560c4295e38ab3
- Waveform: [results/20261225T123926Z-a0383812/waveforms/main/dut-5.fst](../results/20261225T123926Z-a0383812/waveforms/main/dut-5.fst); DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0195968730840832 | not recorded |
| call | passed | 0.020363543881103396 | not recorded |
| teardown | passed | 0.03684119111858308 | not recorded |

</details>

<a id="case-7"></a>

<details><summary>C7 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;a&#95;no&#95;bypass&#95;full</summary>

- selftest: false; roles: api; scenario tags: S-A-NO-BYPASS-FULL
- declared_native_seed: 7; effective native seed: not proved by receipt.
- Native DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0e469587abd8e8f4a3a419a6c0ad3a716cc1e58ada1cfe6b8b560c4295e38ab3
- Waveform: [results/20261225T123926Z-a0383812/waveforms/main/dut-6.fst](../results/20261225T123926Z-a0383812/waveforms/main/dut-6.fst); DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.019094245973974466 | not recorded |
| call | passed | 0.014144774992018938 | not recorded |
| teardown | passed | 0.03133049490861595 | not recorded |

</details>

<a id="case-8"></a>

<details><summary>C8 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;a&#95;order&#95;backpressure</summary>

- selftest: false; roles: api; scenario tags: S-A-ORDER-BACKPRESSURE
- declared_native_seed: 7; effective native seed: not proved by receipt.
- Native DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0e469587abd8e8f4a3a419a6c0ad3a716cc1e58ada1cfe6b8b560c4295e38ab3
- Waveform: [results/20261225T123926Z-a0383812/waveforms/main/dut-7.fst](../results/20261225T123926Z-a0383812/waveforms/main/dut-7.fst); DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.021961115999147296 | not recorded |
| call | passed | 0.03296440886333585 | not recorded |
| teardown | passed | 0.027462421217933297 | not recorded |

</details>

<a id="case-9"></a>

<details><summary>C9 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;a&#95;order&#95;basic</summary>

- selftest: false; roles: api; scenario tags: S-A-ORDER-BASIC
- declared_native_seed: 7; effective native seed: not proved by receipt.
- Native DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0e469587abd8e8f4a3a419a6c0ad3a716cc1e58ada1cfe6b8b560c4295e38ab3
- Waveform: [results/20261225T123926Z-a0383812/waveforms/main/dut-0.fst](../results/20261225T123926Z-a0383812/waveforms/main/dut-0.fst); DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03956419508904219 | not recorded |
| call | passed | 0.015505322953686118 | not recorded |
| teardown | passed | 0.28848195797763765 | not recorded |

</details>

<a id="case-10"></a>

<details><summary>C10 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;a&#95;pointer&#95;wrap</summary>

- selftest: false; roles: api; scenario tags: S-A-POINTER-WRAP
- declared_native_seed: 7; effective native seed: not proved by receipt.
- Native DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0e469587abd8e8f4a3a419a6c0ad3a716cc1e58ada1cfe6b8b560c4295e38ab3
- Waveform: [results/20261225T123926Z-a0383812/waveforms/main/dut-8.fst](../results/20261225T123926Z-a0383812/waveforms/main/dut-8.fst); DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03284592484124005 | not recorded |
| call | passed | 0.02298712986521423 | not recorded |
| teardown | passed | 0.026267878944054246 | not recorded |

</details>

<a id="case-11"></a>

<details><summary>C11 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;a&#95;simul&#95;steady</summary>

- selftest: false; roles: api; scenario tags: S-A-SIMUL-STEADY
- declared_native_seed: 7; effective native seed: not proved by receipt.
- Native DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0e469587abd8e8f4a3a419a6c0ad3a716cc1e58ada1cfe6b8b560c4295e38ab3
- Waveform: [results/20261225T123926Z-a0383812/waveforms/main/dut-10.fst](../results/20261225T123926Z-a0383812/waveforms/main/dut-10.fst); DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.019131788983941078 | not recorded |
| call | passed | 0.01868139603175223 | not recorded |
| teardown | passed | 0.032191284000873566 | not recorded |

</details>

<a id="case-12"></a>

<details><summary>C12 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;d&#95;backpressure&#95;hold</summary>

- selftest: false; roles: api; scenario tags: S-D-BACKPRESSURE-HOLD
- declared_native_seed: 7; effective native seed: not proved by receipt.
- Native DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0e469587abd8e8f4a3a419a6c0ad3a716cc1e58ada1cfe6b8b560c4295e38ab3
- Waveform: [results/20261225T123926Z-a0383812/waveforms/main/dut-14.fst](../results/20261225T123926Z-a0383812/waveforms/main/dut-14.fst); DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02234576898626983 | not recorded |
| call | passed | 0.011801186949014664 | not recorded |
| teardown | passed | 0.02409506612457335 | not recorded |

</details>

<a id="case-13"></a>

<details><summary>C13 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;d&#95;backpressure&#95;limit</summary>

- selftest: false; roles: api; scenario tags: S-D-BACKPRESSURE-LIMIT
- declared_native_seed: 7; effective native seed: not proved by receipt.
- Native DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0e469587abd8e8f4a3a419a6c0ad3a716cc1e58ada1cfe6b8b560c4295e38ab3
- Waveform: [results/20261225T123926Z-a0383812/waveforms/main/dut-15.fst](../results/20261225T123926Z-a0383812/waveforms/main/dut-15.fst); DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.019431097898632288 | not recorded |
| call | passed | 0.017227265052497387 | not recorded |
| teardown | passed | 0.28268058714456856 | not recorded |

</details>

<a id="case-14"></a>

<details><summary>C14 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;d&#95;capacity&#95;empty</summary>

- selftest: false; roles: api; scenario tags: S-D-CAPACITY-EMPTY
- declared_native_seed: 7; effective native seed: not proved by receipt.
- Native DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0e469587abd8e8f4a3a419a6c0ad3a716cc1e58ada1cfe6b8b560c4295e38ab3
- Waveform: [results/20261225T123926Z-a0383812/waveforms/main/dut-12.fst](../results/20261225T123926Z-a0383812/waveforms/main/dut-12.fst); DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02205022401176393 | not recorded |
| call | passed | 0.008679015096276999 | not recorded |
| teardown | passed | 0.019114845199510455 | not recorded |

</details>

<a id="case-15"></a>

<details><summary>C15 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;d&#95;capacity&#95;full</summary>

- selftest: false; roles: api; scenario tags: S-D-CAPACITY-FULL
- declared_native_seed: 7; effective native seed: not proved by receipt.
- Native DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0e469587abd8e8f4a3a419a6c0ad3a716cc1e58ada1cfe6b8b560c4295e38ab3
- Waveform: [results/20261225T123926Z-a0383812/waveforms/main/dut-13.fst](../results/20261225T123926Z-a0383812/waveforms/main/dut-13.fst); DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02456488902680576 | not recorded |
| call | passed | 0.014998845057561994 | not recorded |
| teardown | passed | 0.025086989160627127 | not recorded |

</details>

<a id="case-16"></a>

<details><summary>C16 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;d&#95;fields&#95;patterns</summary>

- selftest: false; roles: api; scenario tags: S-D-FIELDS-PATTERNS
- declared_native_seed: 7; effective native seed: not proved by receipt.
- Native DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0e469587abd8e8f4a3a419a6c0ad3a716cc1e58ada1cfe6b8b560c4295e38ab3
- Waveform: [results/20261225T123926Z-a0383812/waveforms/main/dut-20.fst](../results/20261225T123926Z-a0383812/waveforms/main/dut-20.fst); DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.019609454087913036 | not recorded |
| call | passed | 0.020160541869699955 | not recorded |
| teardown | passed | 0.019145793979987502 | not recorded |

</details>

<a id="case-17"></a>

<details><summary>C17 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;d&#95;no&#95;bypass&#95;empty</summary>

- selftest: false; roles: api; scenario tags: S-D-NO-BYPASS-EMPTY
- declared_native_seed: 7; effective native seed: not proved by receipt.
- Native DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0e469587abd8e8f4a3a419a6c0ad3a716cc1e58ada1cfe6b8b560c4295e38ab3
- Waveform: [results/20261225T123926Z-a0383812/waveforms/main/dut-16.fst](../results/20261225T123926Z-a0383812/waveforms/main/dut-16.fst); DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.019481500145047903 | not recorded |
| call | passed | 0.013179525965824723 | not recorded |
| teardown | passed | 0.021391562186181545 | not recorded |

</details>

<a id="case-18"></a>

<details><summary>C18 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;d&#95;no&#95;bypass&#95;full</summary>

- selftest: false; roles: api; scenario tags: S-D-NO-BYPASS-FULL
- declared_native_seed: 7; effective native seed: not proved by receipt.
- Native DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0e469587abd8e8f4a3a419a6c0ad3a716cc1e58ada1cfe6b8b560c4295e38ab3
- Waveform: [results/20261225T123926Z-a0383812/waveforms/main/dut-17.fst](../results/20261225T123926Z-a0383812/waveforms/main/dut-17.fst); DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.019767208956182003 | not recorded |
| call | passed | 0.01314297690987587 | not recorded |
| teardown | passed | 0.0250169700011611 | not recorded |

</details>

<a id="case-19"></a>

<details><summary>C19 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;d&#95;order&#95;backpressure</summary>

- selftest: false; roles: api; scenario tags: S-D-ORDER-BACKPRESSURE
- declared_native_seed: 7; effective native seed: not proved by receipt.
- Native DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0e469587abd8e8f4a3a419a6c0ad3a716cc1e58ada1cfe6b8b560c4295e38ab3
- Waveform: [results/20261225T123926Z-a0383812/waveforms/main/dut-18.fst](../results/20261225T123926Z-a0383812/waveforms/main/dut-18.fst); DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.020016285125166178 | not recorded |
| call | passed | 0.014936403138563037 | not recorded |
| teardown | passed | 0.019124632934108377 | not recorded |

</details>

<a id="case-20"></a>

<details><summary>C20 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;d&#95;order&#95;basic</summary>

- selftest: false; roles: api; scenario tags: S-D-ORDER-BASIC
- declared_native_seed: 7; effective native seed: not proved by receipt.
- Native DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0e469587abd8e8f4a3a419a6c0ad3a716cc1e58ada1cfe6b8b560c4295e38ab3
- Waveform: [results/20261225T123926Z-a0383812/waveforms/main/dut-11.fst](../results/20261225T123926Z-a0383812/waveforms/main/dut-11.fst); DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.021067586960271 | not recorded |
| call | passed | 0.015885856933891773 | not recorded |
| teardown | passed | 0.028516316087916493 | not recorded |

</details>

<a id="case-21"></a>

<details><summary>C21 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;d&#95;pointer&#95;wrap</summary>

- selftest: false; roles: api; scenario tags: S-D-POINTER-WRAP
- declared_native_seed: 7; effective native seed: not proved by receipt.
- Native DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0e469587abd8e8f4a3a419a6c0ad3a716cc1e58ada1cfe6b8b560c4295e38ab3
- Waveform: [results/20261225T123926Z-a0383812/waveforms/main/dut-19.fst](../results/20261225T123926Z-a0383812/waveforms/main/dut-19.fst); DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01945984805934131 | not recorded |
| call | passed | 0.020919794915243983 | not recorded |
| teardown | passed | 0.018968098098412156 | not recorded |

</details>

<a id="case-22"></a>

<details><summary>C22 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;d&#95;simul&#95;steady</summary>

- selftest: false; roles: api; scenario tags: S-D-SIMUL-STEADY
- declared_native_seed: 7; effective native seed: not proved by receipt.
- Native DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0e469587abd8e8f4a3a419a6c0ad3a716cc1e58ada1cfe6b8b560c4295e38ab3
- Waveform: [results/20261225T123926Z-a0383812/waveforms/main/dut-21.fst](../results/20261225T123926Z-a0383812/waveforms/main/dut-21.fst); DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.019228459103032947 | not recorded |
| call | passed | 0.016034002881497145 | not recorded |
| teardown | passed | 0.01961952797137201 | not recorded |

</details>

<a id="case-23"></a>

<details><summary>C23 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;indep&#95;a&#95;stall&#95;d&#95;flow</summary>

- selftest: false; roles: api; scenario tags: S-INDEP-A-STALL-D-FLOW
- declared_native_seed: 7; effective native seed: not proved by receipt.
- Native DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0e469587abd8e8f4a3a419a6c0ad3a716cc1e58ada1cfe6b8b560c4295e38ab3
- Waveform: [results/20261225T123926Z-a0383812/waveforms/main/dut-22.fst](../results/20261225T123926Z-a0383812/waveforms/main/dut-22.fst); DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.021461519179865718 | not recorded |
| call | passed | 0.01753074605949223 | not recorded |
| teardown | passed | 0.019010539865121245 | not recorded |

</details>

<a id="case-24"></a>

<details><summary>C24 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;indep&#95;d&#95;stall&#95;a&#95;flow</summary>

- selftest: false; roles: api; scenario tags: S-INDEP-D-STALL-A-FLOW
- declared_native_seed: 7; effective native seed: not proved by receipt.
- Native DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0e469587abd8e8f4a3a419a6c0ad3a716cc1e58ada1cfe6b8b560c4295e38ab3
- Waveform: [results/20261225T123926Z-a0383812/waveforms/main/dut-23.fst](../results/20261225T123926Z-a0383812/waveforms/main/dut-23.fst); DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01964848884381354 | not recorded |
| call | passed | 0.017507010139524937 | not recorded |
| teardown | passed | 0.020004377933219075 | not recorded |

</details>

<a id="case-25"></a>

<details><summary>C25 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;reset&#95;observable&#95;recovery</summary>

- selftest: false; roles: api; scenario tags: —
- declared_native_seed: 7; effective native seed: not proved by receipt.
- Native DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0e469587abd8e8f4a3a419a6c0ad3a716cc1e58ada1cfe6b8b560c4295e38ab3
- Waveform: [results/20261225T123926Z-a0383812/waveforms/main/dut-24.fst](../results/20261225T123926Z-a0383812/waveforms/main/dut-24.fst); DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.019516972126439214 | not recorded |
| call | passed | 0.01762211392633617 | not recorded |
| teardown | passed | 0.019520903937518597 | not recorded |

</details>

<a id="case-26"></a>

<details><summary>C26 · PASS · tests/test&#95;api&#95;random.py::test&#95;random&#95;a&#95;fields&#95;patterns</summary>

- selftest: false; roles: random; scenario tags: S-A-FIELDS-PATTERNS
- declared_native_seed: 7; effective native seed: not proved by receipt.
- Native DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0e469587abd8e8f4a3a419a6c0ad3a716cc1e58ada1cfe6b8b560c4295e38ab3
- Waveform: [results/20261225T123926Z-a0383812/waveforms/main/dut-25.fst](../results/20261225T123926Z-a0383812/waveforms/main/dut-25.fst); DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.019453071989119053 | not recorded |
| call | passed | 0.036443710094317794 | not recorded |
| teardown | passed | 0.0191968590952456 | not recorded |

</details>

<a id="case-27"></a>

<details><summary>C27 · PASS · tests/test&#95;api&#95;random.py::test&#95;random&#95;a&#95;order&#95;backpressure</summary>

- selftest: false; roles: random; scenario tags: S-A-ORDER-BACKPRESSURE
- declared_native_seed: 7; effective native seed: not proved by receipt.
- Native DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0e469587abd8e8f4a3a419a6c0ad3a716cc1e58ada1cfe6b8b560c4295e38ab3
- Waveform: [results/20261225T123926Z-a0383812/waveforms/main/dut-27.fst](../results/20261225T123926Z-a0383812/waveforms/main/dut-27.fst); DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01966166216880083 | not recorded |
| call | passed | 0.022964228875935078 | not recorded |
| teardown | passed | 0.01934374519623816 | not recorded |

</details>

<a id="case-28"></a>

<details><summary>C28 · PASS · tests/test&#95;api&#95;random.py::test&#95;random&#95;a&#95;pointer&#95;wrap</summary>

- selftest: false; roles: random; scenario tags: S-A-POINTER-WRAP
- declared_native_seed: 7; effective native seed: not proved by receipt.
- Native DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0e469587abd8e8f4a3a419a6c0ad3a716cc1e58ada1cfe6b8b560c4295e38ab3
- Waveform: [results/20261225T123926Z-a0383812/waveforms/main/dut-29.fst](../results/20261225T123926Z-a0383812/waveforms/main/dut-29.fst); DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01928948308341205 | not recorded |
| call | passed | 0.03270464017987251 | not recorded |
| teardown | passed | 0.02181165385991335 | not recorded |

</details>

<a id="case-29"></a>

<details><summary>C29 · PASS · tests/test&#95;api&#95;random.py::test&#95;random&#95;d&#95;fields&#95;patterns</summary>

- selftest: false; roles: random; scenario tags: S-D-FIELDS-PATTERNS
- declared_native_seed: 7; effective native seed: not proved by receipt.
- Native DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0e469587abd8e8f4a3a419a6c0ad3a716cc1e58ada1cfe6b8b560c4295e38ab3
- Waveform: [results/20261225T123926Z-a0383812/waveforms/main/dut-26.fst](../results/20261225T123926Z-a0383812/waveforms/main/dut-26.fst); DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.019402757985517383 | not recorded |
| call | passed | 0.03712387406267226 | not recorded |
| teardown | passed | 0.02007290394976735 | not recorded |

</details>

<a id="case-30"></a>

<details><summary>C30 · PASS · tests/test&#95;api&#95;random.py::test&#95;random&#95;d&#95;order&#95;backpressure</summary>

- selftest: false; roles: random; scenario tags: S-D-ORDER-BACKPRESSURE
- declared_native_seed: 7; effective native seed: not proved by receipt.
- Native DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0e469587abd8e8f4a3a419a6c0ad3a716cc1e58ada1cfe6b8b560c4295e38ab3
- Waveform: [results/20261225T123926Z-a0383812/waveforms/main/dut-28.fst](../results/20261225T123926Z-a0383812/waveforms/main/dut-28.fst); DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.019561495864763856 | not recorded |
| call | passed | 0.027018830180168152 | not recorded |
| teardown | passed | 0.01949155400507152 | not recorded |

</details>

<a id="case-31"></a>

<details><summary>C31 · PASS · tests/test&#95;api&#95;random.py::test&#95;random&#95;d&#95;pointer&#95;wrap</summary>

- selftest: false; roles: random; scenario tags: S-D-POINTER-WRAP
- declared_native_seed: 7; effective native seed: not proved by receipt.
- Native DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0e469587abd8e8f4a3a419a6c0ad3a716cc1e58ada1cfe6b8b560c4295e38ab3
- Waveform: [results/20261225T123926Z-a0383812/waveforms/main/dut-30.fst](../results/20261225T123926Z-a0383812/waveforms/main/dut-30.fst); DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.020697409054264426 | not recorded |
| call | passed | 0.03431383101269603 | not recorded |
| teardown | passed | 0.0213728710077703 | not recorded |

</details>

<a id="case-32"></a>

<details><summary>C32 · PASS · tests/test&#95;api&#95;random.py::test&#95;random&#95;indep&#95;a&#95;stall&#95;d&#95;flow</summary>

- selftest: false; roles: random; scenario tags: S-INDEP-A-STALL-D-FLOW
- declared_native_seed: 7; effective native seed: not proved by receipt.
- Native DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0e469587abd8e8f4a3a419a6c0ad3a716cc1e58ada1cfe6b8b560c4295e38ab3
- Waveform: [results/20261225T123926Z-a0383812/waveforms/main/dut-31.fst](../results/20261225T123926Z-a0383812/waveforms/main/dut-31.fst); DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02417329396121204 | not recorded |
| call | passed | 0.03308577719144523 | not recorded |
| teardown | passed | 0.24387727002613246 | not recorded |

</details>

<a id="case-33"></a>

<details><summary>C33 · PASS · tests/test&#95;api&#95;random.py::test&#95;random&#95;indep&#95;d&#95;stall&#95;a&#95;flow</summary>

- selftest: false; roles: random; scenario tags: S-INDEP-D-STALL-A-FLOW
- declared_native_seed: 7; effective native seed: not proved by receipt.
- Native DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0e469587abd8e8f4a3a419a6c0ad3a716cc1e58ada1cfe6b8b560c4295e38ab3
- Waveform: [results/20261225T123926Z-a0383812/waveforms/main/dut-32.fst](../results/20261225T123926Z-a0383812/waveforms/main/dut-32.fst); DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01965892408043146 | not recorded |
| call | passed | 0.027471338864415884 | not recorded |
| teardown | passed | 0.01945587806403637 | not recorded |

</details>

<a id="case-34"></a>

<details><summary>C34 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;bundle&#95;binds&#95;all&#95;exported&#95;ports&#95;once</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 7; effective native seed: not proved by receipt.
- Native DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0e469587abd8e8f4a3a419a6c0ad3a716cc1e58ada1cfe6b8b560c4295e38ab3

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.018367506098002195 | not recorded |
| call | passed | 0.0012051058001816273 | not recorded |
| teardown | passed | 0.017310601193457842 | not recorded |

</details>

<a id="case-35"></a>

<details><summary>C35 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;bundle&#95;rejects&#95;duplicate&#95;signal&#95;ownership</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 7; effective native seed: not proved by receipt.
- Native DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0e469587abd8e8f4a3a419a6c0ad3a716cc1e58ada1cfe6b8b560c4295e38ab3

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.012505120132118464 | not recorded |
| call | passed | 0.0004296652041375637 | not recorded |
| teardown | passed | 0.01600702083669603 | not recorded |

</details>

<a id="case-36"></a>

<details><summary>C36 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;bundle&#95;rejects&#95;missing&#95;field&#95;wrong&#95;width&#95;and&#95;wrong&#95;direction</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 7; effective native seed: not proved by receipt.
- Native DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0e469587abd8e8f4a3a419a6c0ad3a716cc1e58ada1cfe6b8b560c4295e38ab3

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.012423135107383132 | not recorded |
| call | passed | 0.0009604450315237045 | not recorded |
| teardown | passed | 0.016261875862255692 | not recorded |

</details>

<a id="case-37"></a>

<details><summary>C37 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;duplicate&#95;driver&#95;claim&#95;is&#95;rejected</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 7; effective native seed: not proved by receipt.
- Native DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0e469587abd8e8f4a3a419a6c0ad3a716cc1e58ada1cfe6b8b560c4295e38ab3

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01213060598820448 | not recorded |
| call | passed | 0.0006743669509887695 | not recorded |
| teardown | passed | 0.016254140995442867 | not recorded |

</details>

<a id="case-38"></a>

<details><summary>C38 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;observation&#95;boundary&#95;open&#95;items&#95;are&#95;explicit</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00021139183081686497 | not recorded |
| call | passed | 0.00032939203083515167 | not recorded |
| teardown | passed | 0.00010995403863489628 | not recorded |

</details>

<a id="case-39"></a>

<details><summary>C39 · PASS · tests/test&#95;coverage&#95;selftest.py::test&#95;coverage&#95;auxiliary&#95;group&#95;is&#95;isolated</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00014192983508110046 | not recorded |
| call | passed | 0.006150980945676565 | not recorded |
| teardown | passed | 0.00014958297833800316 | not recorded |

</details>

<a id="case-40"></a>

<details><summary>C40 · PASS · tests/test&#95;coverage&#95;selftest.py::test&#95;coverage&#95;classifier&#95;reaches&#95;all&#95;bins</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00036398996599018574 | not recorded |
| call | passed | 0.011802074033766985 | not recorded |
| teardown | passed | 0.0001620040275156498 | not recorded |

</details>

<a id="case-41"></a>

<details><summary>C41 · PASS · tests/test&#95;coverage&#95;selftest.py::test&#95;coverage&#95;model&#95;traceability</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00016954890452325344 | not recorded |
| call | passed | 0.05111373611725867 | not recorded |
| teardown | passed | 0.00016082101501524448 | not recorded |

</details>

<a id="case-42"></a>

<details><summary>C42 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;d&#95;wrong&#95;field&#95;control</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00010297494009137154 | not recorded |
| call | passed | 0.00021881796419620514 | not recorded |
| teardown | passed | 0.00010146200656890869 | not recorded |

</details>

<a id="case-43"></a>

<details><summary>C43 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;duplicate&#95;lost&#95;zero&#95;accept&#95;and&#95;bypass&#95;controls</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00011235801503062248 | not recorded |
| call | passed | 0.0009167471434921026 | not recorded |
| teardown | passed | 0.00010709790512919426 | not recorded |

</details>

<a id="case-44"></a>

<details><summary>C44 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;positive&#95;synthetic&#95;and&#95;wrong&#95;field&#95;identity&#95;controls</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0002037950325757265 | not recorded |
| call | passed | 0.00046969205141067505 | not recorded |
| teardown | passed | 0.00011666305363178253 | not recorded |

</details>

<a id="case-45"></a>

<details><summary>C45 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;envcheck&#95;backpressure&#95;capacity&#95;and&#95;independence</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 7; effective native seed: not proved by receipt.
- Native DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0e469587abd8e8f4a3a419a6c0ad3a716cc1e58ada1cfe6b8b560c4295e38ab3

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.020838885102421045 | not recorded |
| call | passed | 0.017935364972800016 | not recorded |
| teardown | passed | 0.019021162996068597 | not recorded |

</details>

<a id="case-46"></a>

<details><summary>C46 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;envcheck&#95;finish&#95;reports&#95;unsettled&#95;without&#95;clearing</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 7; effective native seed: not proved by receipt.
- Native DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0e469587abd8e8f4a3a419a6c0ad3a716cc1e58ada1cfe6b8b560c4295e38ab3

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.020280504832044244 | not recorded |
| call | passed | 0.007076710928231478 | not recorded |
| teardown | passed | 0.01861487585119903 | not recorded |

</details>

<a id="case-47"></a>

<details><summary>C47 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;envcheck&#95;legal&#95;a&#95;and&#95;d&#95;transaction&#95;flow</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 7; effective native seed: not proved by receipt.
- Native DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0e469587abd8e8f4a3a419a6c0ad3a716cc1e58ada1cfe6b8b560c4295e38ab3

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.020410842960700393 | not recorded |
| call | passed | 0.008303211070597172 | not recorded |
| teardown | passed | 0.018765992019325495 | not recorded |

</details>

<a id="case-48"></a>

<details><summary>C48 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;transaction&#95;api&#95;delivery&#95;and&#95;strict&#95;field&#95;validation</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 7; effective native seed: not proved by receipt.
- Native DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0e469587abd8e8f4a3a419a6c0ad3a716cc1e58ada1cfe6b8b560c4295e38ab3

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.022538171848282218 | not recorded |
| call | passed | 0.0074596048798412085 | not recorded |
| teardown | passed | 0.019112325040623546 | not recorded |

</details>

<a id="case-49"></a>

<details><summary>C49 · PASS · tests/test&#95;native&#95;fixture&#95;selftest.py::test&#95;native&#95;dut&#95;fixture&#95;is&#95;real</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 7; effective native seed: not proved by receipt.
- Native DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0e469587abd8e8f4a3a419a6c0ad3a716cc1e58ada1cfe6b8b560c4295e38ab3

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.014550225110724568 | not recorded |
| call | passed | 0.0010363401379436255 | not recorded |
| teardown | passed | 0.017971040913835168 | not recorded |

</details>

<a id="case-50"></a>

<details><summary>C50 · PASS · tests/test&#95;reset&#95;candidate&#95;probe.py::test&#95;reset&#95;period&#95;valid&#95;handshake&#95;probe</summary>

- selftest: false; roles: api; scenario tags: —
- declared_native_seed: 7; effective native seed: not proved by receipt.
- Native DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0e469587abd8e8f4a3a419a6c0ad3a716cc1e58ada1cfe6b8b560c4295e38ab3
- Waveform: [results/20261225T123926Z-a0383812/waveforms/main/dut-33.fst](../results/20261225T123926Z-a0383812/waveforms/main/dut-33.fst); DUT: class: DUTICacheCtrlBuffer; source: /home/piyan/XS/workspace/output/task-000018/workspace/ut&#95;project/dut/ICacheCtrlBuffer/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02278864406980574 | not recorded |
| call | passed | 0.015526233008131385 | not recorded |
| teardown | passed | 0.020925469929352403 | not recorded |

</details>

<a id="case-51"></a>

<details><summary>C51 · PASS · tests/test&#95;scenarios.py::test&#95;active&#95;scenarios&#95;have&#95;registered&#95;template&#95;entries</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00022695492953062057 | not recorded |
| call | passed | 0.03371950495056808 | not recorded |
| teardown | passed | 0.0006639219354838133 | not recorded |

</details>

### Run provenance and original artifacts

- Recorded runtime: python: /home/piyan/.venvs/ucagent/bin/python; toffee&#95;module: /home/piyan/.venvs/ucagent/lib/python3.12/site-packages/toffee/&#95;&#95;init&#95;&#95;.py; toffee&#95;version: 2.4.1; xcomm&#95;version: 2.1.0
- Recorded selection: keyword: ; markers: ; targets: tests
- Recorded exit code: 0 (not a hardware verdict)
- Source-map identity: files: 53; sha256: f9594ab1573f57d1efbd655846218b3a9a56266642894fa6123b0b5da634ad66
- Receipt signature: 50782fbdcb24a359ac7c189713eee56b93fcbb93f2a1ce54c0bb782595a750fa

The receipt and manifest retain source hashes and build identities. Equal requested or declared seeds do not establish identical native stimulus across versions.

- [results/20261225T123926Z-a0383812/cases.json](../results/20261225T123926Z-a0383812/cases.json)
- [results/20261225T123926Z-a0383812/junit.xml](../results/20261225T123926Z-a0383812/junit.xml)
- [results/20261225T123926Z-a0383812/manifest.json](../results/20261225T123926Z-a0383812/manifest.json)
- [results/20261225T123926Z-a0383812/receipt.json](../results/20261225T123926Z-a0383812/receipt.json)
- [results/20261225T123926Z-a0383812/stderr.log](../results/20261225T123926Z-a0383812/stderr.log)
- [results/20261225T123926Z-a0383812/stdout.log](../results/20261225T123926Z-a0383812/stdout.log)

<!-- toffee-ut-summary:end -->
