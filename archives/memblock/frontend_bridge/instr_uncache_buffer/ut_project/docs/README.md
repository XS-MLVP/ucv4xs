
# Verification report

## 当前结论与验收范围

本任务为 InstrUncacheBuffer 的 Toffee UT 完整配置范围（full configured scope）验证，交付本轮验证结果与逐例缺陷报告。当前有效完整运行为 `results/20261225T122406Z-b2bf5afb`（`full_selection=true`、requested seed=17、returncode=0）：40 个节点全部 PASS（12 个 functional 候选、28 个 selftest），无失败节点、无设施自检失败，因此本阶段不创建 `docs/bugs/open/` CASE 目录，也不预建 `reproduce.md` / `fix.md`；本轮没有需要按 `issue_template.md` 逐例对账的 open 报告，也没有将任何原始 FAIL 改成 PASS。

生成区之外的说明如下（精确计数与链接以生成区及 [delivery-summary.json](delivery-summary.json) 为准，不在此手写替代）：

- **需求依据**：13 条 requirement 全部为 `inferred`（11 条）或 `open`（R-RESET-CANCEL、R-LIVENESS），无 `confirmed` 独立合同。本环境处于 `ut_document_mode=derive`，`UTProject(action="inspect")` 的 `documents` 为空；expected 仅来自独立输入 FIFO/scoreboard 与已声明 inferred 合同，不能作为独立正确性证明。
- **场景范围**：13 个 active 场景均已映射到真实 PASS 用例并经独立 scoreboard 比较与有界守恒（offered==completed+cancelled、outstanding=0、checked==completed、failed=0）；6 个 deferred/out-of-domain 场景保持未证明或出域：S-A-FIELDS-INTERNAL、S-D-FIELDS-INTERNAL、S-RESET-CANCEL、S-LIVENESS（deferred/gap），S-A-CONST-INPUT-OOD、S-D-FULL-BACKPRESSURE-OOD（out-of-domain）。
- **覆盖**：功能覆盖 100.0%（covered=true，无 illegal_hits）。原生覆盖为 required=true、已采集（collected）且审阅 state=complete：line 45/47、branch 22/24、toggle 1537/1540，有效覆盖率均 100%，阈值 99/99/90 均 met；7 个零点逐项 justified（2 个 line 为构建 wrapper 的 DPI finish 辅助函数、2 个 branch 为 initial 复位初始化块 else 分支、3 个 toggle 为 ram_2x133 第 68 行常量位），`UTProject(action="audit", phase="line_coverage")` 返回 ok。
- **静态候选**：7 项中 S-D-READY-1 为 `ruled-out`（仅限当前顶层 deq_ready=1 配置）；其余 6 项（S-OBS-1、S-SCALA-PARAM-1、S-RESET-1、S-RESET-2、S-A-READY-1、S-RAM-INIT-1）保持 `unconfirmed` 并写明缺失证据与下一实验，详见 [InstrUncacheBuffer-static-review.md](reviews/InstrUncacheBuffer-static-review.md)。
- **未证明的观察缺口**：A 通道未导出字段 O-A-OPCODE/O-A-SIZE/O-A-SOURCE/O-A-MASK/O-A-DATA、D 通道未导出字段 O-D-OPCODE/O-D-PARAM/O-D-SIZE/O-D-SINK、S-OBS-1，以及 RAM 不复位导致的 O-B-RESET-PAYLOAD（复位期间/无效周期 payload 无保证）；R-RESET-CANCEL 与 R-LIVENESS 保持 open；S-A-CONST-INPUT-OOD 与 S-D-FULL-BACKPRESSURE-OOD 保持 out-of-domain。这些项不随流程通过变为 PASS。
- **设施状态**：本轮无设施自检失败（28 个 selftest 全部 PASS，含 checker/env/bundle/coverage/scenario 自检）。但当前全量未产生波形原件（`receipt.json` 的 `waveforms={}`，`cases.json` 各 native 用例记录 `Native DUT produced no waveform; check trace build and registration before simulation`），因此没有任何 `rtl` 波形根因证据，也没有候选被判为 `rtl`；后续如需波形归因，须先修复 trace/waveform 登记并定向补采。
- **下一步**：需设计 owner/上游提供独立接口/协议合同（A/D 通道字段映射与容量、复位取消语义及生效沿、公平性/延迟上界、未导出内部字段的消费者合同或观察路径）后，才能把相应 requirement 升级为 confirmed 并补齐定向检查；若后续改动 RTL/顶层/规格/测试/构建，按既有配方重建并重跑受影响定向与新全量，再复核 line_coverage 与静态候选。登记残余或流程通过不等同于整个 DUT 硬件验收通过；当前 Delivery status 为 INCOMPLETE 源于未确认要求与残余观察/合同缺口，而非用例失败。

<!-- toffee-ut-summary:start -->

## ToffeeUT result

**Delivery status: INCOMPLETE**

- Run: [results/20261225T122406Z-b2bf5afb](../results/20261225T122406Z-b2bf5afb)
- Full selection: true; requested seed: 17
- Full machine evidence: [delivery-summary.json](delivery-summary.json)

Counts are exact pytest nodeids. Non-selftest means functional-candidate selection, not proof of implementation or checking. Exit code 0 and coverage hits are not hardware PASS.

| Case population | Total | Raw outcomes |
|---|---:|---|
| all | 40 | PASS: 40 |
| functional | 12 | PASS: 12 |
| selftest | 28 | PASS: 28 |

### Scope and evidence gaps

- Unconfirmed requirements: R-A-ORDER, R-A-FIELDS, R-A-BACKPRESSURE, R-A-STABLE, R-A-EDGE, R-D-ORDER, R-D-FIELDS, R-D-READY, R-D-EDGE, R-RESET-STATE, R-RESET-CANCEL, R-CHANNEL-INDEP, R-LIVENESS
- Scope exclusions: S-A-FIELDS-INTERNAL, S-A-CONST-INPUT-OOD, S-D-FIELDS-INTERNAL, S-D-FULL-BACKPRESSURE-OOD, S-RESET-CANCEL, S-LIVENESS, static:S-OBS-1, static:S-SCALA-PARAM-1, static:S-RESET-1, static:S-RESET-2, static:S-A-READY-1, static:S-RAM-INIT-1
- Static candidates: id: S-OBS-1; source: InstrUncacheBuffer/InstrUncacheBuffer.sv; status: unconfirmed, id: S-SCALA-PARAM-1; source: InstrUncacheBuffer/MemBlock.scala; status: unconfirmed, id: S-RESET-1; source: InstrUncacheBuffer/Queue2&#95;TLBundleA&#95;11.sv; status: unconfirmed, id: S-RESET-2; source: InstrUncacheBuffer/Queue2&#95;TLBundleA&#95;11.sv; status: unconfirmed, id: S-A-READY-1; source: InstrUncacheBuffer/Queue2&#95;TLBundleA&#95;11.sv; status: unconfirmed, id: S-D-READY-1; source: InstrUncacheBuffer/Queue2&#95;TLBundleD&#95;12.sv; status: ruled-out, id: S-RAM-INIT-1; source: InstrUncacheBuffer/ram&#95;2x133.sv; status: unconfirmed

Functional coverage target met: true. Native coverage required: true; review state: complete.

| Native metric | Collection | Hit / found | Zero points | Raw | Effective | Justified | Optional gaps | Target |
|---|---|---:|---:|---:|---:|---:|---:|---|
| line | collected | 45 / 47 | 2 | 95.74% | 100.00% | 2 | 0 | 99% (met) |
| branch | collected | 22 / 24 | 2 | 91.67% | 100.00% | 2 | 0 | 99% (met) |
| toggle | collected | 1537 / 1540 | 3 | 99.81% | 100.00% | 3 | 0 | 90% (met) |

Coverage artifacts: [/home/piyan/XS/workspace/output/task-000020/workspace/ut&#95;project/results/20261225T122406Z-b2bf5afb/functional-coverage.json](../results/20261225T122406Z-b2bf5afb/functional-coverage.json); [/home/piyan/XS/workspace/output/task-000020/workspace/ut&#95;project/results/20261225T122406Z-b2bf5afb/coverage.html](../results/20261225T122406Z-b2bf5afb/coverage.html); [/home/piyan/XS/workspace/output/task-000020/workspace/ut&#95;project/results/20261225T122406Z-b2bf5afb/native/f72baf51cf330f5a74acf485a92a8527e527fbdf0076847db526384b43cfc1c2/coverage.dat](../results/20261225T122406Z-b2bf5afb/native/f72baf51cf330f5a74acf485a92a8527e527fbdf0076847db526384b43cfc1c2/coverage.dat)

### Scenario-to-case traceability

Each row is a planned contract. Matches are non-selftest cases with a tagged, passed/failed call phase, not proof of native execution or field checking. Raw outcomes are not requirement verdicts; rows can share nodeids.

Maintained contracts: [design](spec/design/InstrUncacheBuffer.md); [verification](spec/verification/InstrUncacheBuffer.md); [manual reviews](reviews).

| Scenario | Requirement / basis | Source | Scope / reason | Call-phase cases | Raw outcomes |
|---|---|---|---|---|---|
| S-A-BACKPRESSURE | R-A-BACKPRESSURE / inferred | [InstrUncacheBuffer/InstrUncacheBuffer.sv&#35;L56-L111, InstrUncacheBuffer/Queue2&#95;TLBundleA&#95;11.sv&#35;L79-L98,L144-L145](../../InstrUncacheBuffer/InstrUncacheBuffer.sv#L56-L111%2C%20InstrUncacheBuffer%2FQueue2_TLBundleA_11.sv%23L79-L98%2CL144-L145) | active | [C1](#case-1), [C8](#case-8), [C34](#case-34) | PASS: 3 |
| S-A-CONST-INPUT-OOD | R-A-FIELDS / inferred | [InstrUncacheBuffer/MemBlock.scala&#35;L281-L287, InstrUncacheBuffer/InstrUncacheBuffer.sv&#35;L61-L70,L102-L110](../../InstrUncacheBuffer/MemBlock.scala#L281-L287%2C%20InstrUncacheBuffer%2FInstrUncacheBuffer.sv%23L61-L70%2CL102-L110) | out-of-domain / 顶层 auto&#95;in&#95;a 没有 opcode/param/size/source/mask/data/corrupt 端口（生成常量覆盖）；承接方为上游/父级。 | No matching call-phase candidates recorded | — |
| S-A-EDGE-EMPTY-FULL | R-A-EDGE / inferred | [InstrUncacheBuffer/Queue2&#95;TLBundleA&#95;11.sv&#35;L79-L98,L144-L145](../../InstrUncacheBuffer/Queue2_TLBundleA_11.sv#L79-L98%2CL144-L145) | active | [C1](#case-1), [C3](#case-3), [C8](#case-8), [C34](#case-34) | PASS: 4 |
| S-A-EDGE-SIMUL | R-A-EDGE / inferred | [InstrUncacheBuffer/Queue2&#95;TLBundleA&#95;11.sv&#35;L79-L98,L144-L145](../../InstrUncacheBuffer/Queue2_TLBundleA_11.sv#L79-L98%2CL144-L145) | active | [C2](#case-2), [C34](#case-34) | PASS: 2 |
| S-A-EDGE-WRAP | R-A-EDGE / inferred | [InstrUncacheBuffer/Queue2&#95;TLBundleA&#95;11.sv&#35;L79-L98,L144-L145](../../InstrUncacheBuffer/Queue2_TLBundleA_11.sv#L79-L98%2CL144-L145) | active | [C2](#case-2), [C34](#case-34) | PASS: 2 |
| S-A-FIELDS-EXPORTED | R-A-FIELDS / inferred | [InstrUncacheBuffer/MemBlock.scala&#35;L281-L287, InstrUncacheBuffer/InstrUncacheBuffer.sv&#35;L61-L70,L102-L110](../../InstrUncacheBuffer/MemBlock.scala#L281-L287%2C%20InstrUncacheBuffer%2FInstrUncacheBuffer.sv%23L61-L70%2CL102-L110) | active | [C2](#case-2), [C34](#case-34) | PASS: 2 |
| S-A-FIELDS-INTERNAL | R-A-FIELDS / inferred | [InstrUncacheBuffer/MemBlock.scala&#35;L281-L287, InstrUncacheBuffer/InstrUncacheBuffer.sv&#35;L61-L70,L102-L110](../../InstrUncacheBuffer/MemBlock.scala#L281-L287%2C%20InstrUncacheBuffer%2FInstrUncacheBuffer.sv%23L61-L70%2CL102-L110) | deferred / 顶层 A 输出未导出 opcode/size/source/mask/data（/&#42; unused &#42;/），无合法观察路径；承接方为顶层端口生成/父级；关闭前不声称动态透传已验证。 | No matching call-phase candidates recorded | — |
| S-A-ORDER | R-A-ORDER / inferred | [InstrUncacheBuffer/InstrUncacheBuffer.sv&#35;L56-L111](../../InstrUncacheBuffer/InstrUncacheBuffer.sv#L56-L111) | active | [C6](#case-6), [C2](#case-2), [C3](#case-3), [C34](#case-34) | PASS: 4 |
| S-A-STABLE | R-A-STABLE / inferred | [InstrUncacheBuffer/Queue2&#95;TLBundleA&#95;11.sv&#35;L79-L96,L144-L155](../../InstrUncacheBuffer/Queue2_TLBundleA_11.sv#L79-L96%2CL144-L155) | active | [C1](#case-1), [C3](#case-3), [C34](#case-34) | PASS: 3 |
| S-CHANNEL-INDEP | R-CHANNEL-INDEP / inferred | [InstrUncacheBuffer/InstrUncacheBuffer.sv&#35;L34-L159](../../InstrUncacheBuffer/InstrUncacheBuffer.sv#L34-L159) | active | [C4](#case-4), [C35](#case-35) | PASS: 2 |
| S-D-EDGE | R-D-EDGE / inferred | [InstrUncacheBuffer/Queue2&#95;TLBundleD&#95;12.sv&#35;L72-L94,L138-L147](../../InstrUncacheBuffer/Queue2_TLBundleD_12.sv#L72-L94%2CL138-L147) | active | [C5](#case-5), [C36](#case-36) | PASS: 2 |
| S-D-FIELDS-EXPORTED | R-D-FIELDS / inferred | [InstrUncacheBuffer/InstrUncacheBuffer.sv&#35;L136-L159, InstrUncacheBuffer/Queue2&#95;TLBundleD&#95;12.sv&#35;L140-L147](../../InstrUncacheBuffer/InstrUncacheBuffer.sv#L136-L159%2C%20InstrUncacheBuffer%2FQueue2_TLBundleD_12.sv%23L140-L147) | active | [C5](#case-5), [C36](#case-36) | PASS: 2 |
| S-D-FIELDS-INTERNAL | R-D-FIELDS / inferred | [InstrUncacheBuffer/InstrUncacheBuffer.sv&#35;L136-L159, InstrUncacheBuffer/Queue2&#95;TLBundleD&#95;12.sv&#35;L140-L147](../../InstrUncacheBuffer/InstrUncacheBuffer.sv#L136-L159%2C%20InstrUncacheBuffer%2FQueue2_TLBundleD_12.sv%23L140-L147) | deferred / 顶层 D 输出未导出 opcode/param/size/sink（/&#42; unused &#42;/），无合法观察路径；承接方为顶层端口生成/上游；关闭前不声称动态透传已验证。 | No matching call-phase candidates recorded | — |
| S-D-FULL-BACKPRESSURE-OOD | R-D-READY / inferred | [InstrUncacheBuffer/InstrUncacheBuffer.sv&#35;L112-L159, InstrUncacheBuffer/Queue2&#95;TLBundleD&#95;12.sv&#35;L78-L94,L138-L139](../../InstrUncacheBuffer/InstrUncacheBuffer.sv#L112-L159%2C%20InstrUncacheBuffer%2FQueue2_TLBundleD_12.sv%23L78-L94%2CL138-L139) | out-of-domain / 第二级 D 队列 deq&#95;ready 硬连 1，输出恒消费，结构 4 项满状态在单时钟可达域内不可达；承接方为顶层生成/设计 owner。 | No matching call-phase candidates recorded | — |
| S-D-ORDER | R-D-ORDER / inferred | [InstrUncacheBuffer/InstrUncacheBuffer.sv&#35;L112-L159, InstrUncacheBuffer/Queue2&#95;TLBundleD&#95;12.sv&#35;L78-L94,L138-L147](../../InstrUncacheBuffer/InstrUncacheBuffer.sv#L112-L159%2C%20InstrUncacheBuffer%2FQueue2_TLBundleD_12.sv%23L78-L94%2CL138-L147) | active | [C6](#case-6), [C5](#case-5), [C36](#case-36) | PASS: 3 |
| S-D-READY | R-D-READY / inferred | [InstrUncacheBuffer/InstrUncacheBuffer.sv&#35;L112-L159, InstrUncacheBuffer/Queue2&#95;TLBundleD&#95;12.sv&#35;L78-L94,L138-L139](../../InstrUncacheBuffer/InstrUncacheBuffer.sv#L112-L159%2C%20InstrUncacheBuffer%2FQueue2_TLBundleD_12.sv%23L78-L94%2CL138-L139) | active | [C5](#case-5), [C36](#case-36) | PASS: 2 |
| S-LIVENESS | R-LIVENESS / open | [InstrUncacheBuffer/Queue2&#95;TLBundleA&#95;11.sv&#35;L79-L96, InstrUncacheBuffer/InstrUncacheBuffer.sv&#35;L149](../../InstrUncacheBuffer/Queue2_TLBundleA_11.sv#L79-L96%2C%20InstrUncacheBuffer%2FInstrUncacheBuffer.sv%23L149) | deferred / R-LIVENESS 为 open；缺少延迟上界与公平性合同，承接方为设计 owner；有限窗口观察不能替代完成性证明。 | No matching call-phase candidates recorded | — |
| S-RESET-CANCEL | R-RESET-CANCEL / open | [pending-owner-confirmation](../../pending-owner-confirmation) | deferred / R-RESET-CANCEL 为 open；缺少独立复位取消合同，承接方为设计 owner；确认前保持未证明。 | No matching call-phase candidates recorded | — |
| S-RESET-STATE | R-RESET-STATE / inferred | [InstrUncacheBuffer/Queue2&#95;TLBundleA&#95;11.sv&#35;L84-L98, InstrUncacheBuffer/Queue2&#95;TLBundleD&#95;12.sv&#35;L80-L94](../../InstrUncacheBuffer/Queue2_TLBundleA_11.sv#L84-L98%2C%20InstrUncacheBuffer%2FQueue2_TLBundleD_12.sv%23L80-L94) | active | [C7](#case-7), [C8](#case-8), [C37](#case-37) | PASS: 3 |

### Bug / issue records

Failed case count: 0. Current-run issue record count: 0. Independent root-cause count: not established. Each current failure needs its own CASE report.

### Detailed cases

Look up the exact nodeid in [cases.json](../results/20261225T122406Z-b2bf5afb/cases.json) for full phase fields, capture text and truncation counts. Scenario tags refer to the planned contracts above. Implementation status, accepted stimulus, actual comparisons and per-UID completion are not established by this run receipt. Captured messages are not parsed into comparisons, completion or effective seed evidence. Waveform links do not prove analysis or continued file availability.

<a id="case-1"></a>

<details><summary>C1 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;a&#95;backpressure&#95;full&#95;boundary&#95;and&#95;stability</summary>

- selftest: false; roles: api; scenario tags: S-A-BACKPRESSURE, S-A-EDGE-EMPTY-FULL, S-A-STABLE
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTInstrUncacheBuffer; source: /home/piyan/XS/workspace/output/task-000020/workspace/ut&#95;project/dut/InstrUncacheBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: f72baf51cf330f5a74acf485a92a8527e527fbdf0076847db526384b43cfc1c2
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.018044997937977314 | not recorded |
| call | passed | 0.01187035790644586 | not recorded |
| teardown | passed | 0.01995090488344431 | not recorded |

</details>

<a id="case-2"></a>

<details><summary>C2 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;a&#95;order&#95;fields&#95;and&#95;pointer&#95;wrap</summary>

- selftest: false; roles: api; scenario tags: S-A-EDGE-SIMUL, S-A-EDGE-WRAP, S-A-FIELDS-EXPORTED, S-A-ORDER
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTInstrUncacheBuffer; source: /home/piyan/XS/workspace/output/task-000020/workspace/ut&#95;project/dut/InstrUncacheBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: f72baf51cf330f5a74acf485a92a8527e527fbdf0076847db526384b43cfc1c2
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.017939483048394322 | not recorded |
| call | passed | 0.013682842953130603 | not recorded |
| teardown | passed | 0.018984985072165728 | not recorded |

</details>

<a id="case-3"></a>

<details><summary>C3 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;a&#95;single&#95;cycle&#95;hold&#95;then&#95;delivery</summary>

- selftest: false; roles: api; scenario tags: S-A-EDGE-EMPTY-FULL, S-A-ORDER, S-A-STABLE
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTInstrUncacheBuffer; source: /home/piyan/XS/workspace/output/task-000020/workspace/ut&#95;project/dut/InstrUncacheBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: f72baf51cf330f5a74acf485a92a8527e527fbdf0076847db526384b43cfc1c2
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.017136648064479232 | not recorded |
| call | passed | 0.006011575926095247 | not recorded |
| teardown | passed | 0.0324517588596791 | not recorded |

</details>

<a id="case-4"></a>

<details><summary>C4 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;channel&#95;independence&#95;modes</summary>

- selftest: false; roles: api; scenario tags: S-CHANNEL-INDEP
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTInstrUncacheBuffer; source: /home/piyan/XS/workspace/output/task-000020/workspace/ut&#95;project/dut/InstrUncacheBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: f72baf51cf330f5a74acf485a92a8527e527fbdf0076847db526384b43cfc1c2
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01725165219977498 | not recorded |
| call | passed | 0.020061851013451815 | not recorded |
| teardown | passed | 0.019898331025615335 | not recorded |

</details>

<a id="case-5"></a>

<details><summary>C5 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;d&#95;order&#95;fields&#95;ready&#95;and&#95;pointer&#95;wrap</summary>

- selftest: false; roles: api; scenario tags: S-D-EDGE, S-D-FIELDS-EXPORTED, S-D-ORDER, S-D-READY
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTInstrUncacheBuffer; source: /home/piyan/XS/workspace/output/task-000020/workspace/ut&#95;project/dut/InstrUncacheBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: f72baf51cf330f5a74acf485a92a8527e527fbdf0076847db526384b43cfc1c2
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.016377725871279836 | not recorded |
| call | passed | 0.015771209029480815 | not recorded |
| teardown | passed | 0.02184055489487946 | not recorded |

</details>

<a id="case-6"></a>

<details><summary>C6 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;minimal&#95;a&#95;and&#95;d&#95;transactions</summary>

- selftest: false; roles: api; scenario tags: S-A-ORDER, S-D-ORDER
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTInstrUncacheBuffer; source: /home/piyan/XS/workspace/output/task-000020/workspace/ut&#95;project/dut/InstrUncacheBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: f72baf51cf330f5a74acf485a92a8527e527fbdf0076847db526384b43cfc1c2
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.035243327962234616 | not recorded |
| call | passed | 0.007039897842332721 | not recorded |
| teardown | passed | 0.01956899999640882 | not recorded |

</details>

<a id="case-7"></a>

<details><summary>C7 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;reset&#95;state&#95;and&#95;post&#95;reset&#95;recovery</summary>

- selftest: false; roles: api; scenario tags: S-RESET-STATE
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTInstrUncacheBuffer; source: /home/piyan/XS/workspace/output/task-000020/workspace/ut&#95;project/dut/InstrUncacheBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: f72baf51cf330f5a74acf485a92a8527e527fbdf0076847db526384b43cfc1c2
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.015325899003073573 | not recorded |
| call | passed | 0.013200388988479972 | not recorded |
| teardown | passed | 0.021110601956024766 | not recorded |

</details>

<a id="case-8"></a>

<details><summary>C8 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;reset&#95;with&#95;full&#95;a&#95;queue&#95;and&#95;recovery</summary>

- selftest: false; roles: api; scenario tags: S-A-BACKPRESSURE, S-A-EDGE-EMPTY-FULL, S-RESET-STATE
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTInstrUncacheBuffer; source: /home/piyan/XS/workspace/output/task-000020/workspace/ut&#95;project/dut/InstrUncacheBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: f72baf51cf330f5a74acf485a92a8527e527fbdf0076847db526384b43cfc1c2
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.017207117984071374 | not recorded |
| call | passed | 0.015745327807962894 | not recorded |
| teardown | passed | 0.02178764808923006 | not recorded |

</details>

<a id="case-9"></a>

<details><summary>C9 · PASS · tests/test&#95;coverage&#95;model.py::test&#95;auxiliary&#95;selfcheck&#95;capture&#95;false&#95;and&#95;negative&#95;control</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.000127370934933424 | not recorded |
| call | passed | 0.0010195630602538586 | not recorded |
| teardown | passed | 0.00012556696310639381 | not recorded |

</details>

<a id="case-10"></a>

<details><summary>C10 · PASS · tests/test&#95;coverage&#95;model.py::test&#95;coverage&#95;traceability&#95;matches&#95;specs</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00023439712822437286 | not recorded |
| call | passed | 0.04492135811597109 | not recorded |
| teardown | passed | 0.00018598511815071106 | not recorded |

</details>

<a id="case-11"></a>

<details><summary>C11 · PASS · tests/test&#95;coverage&#95;model.py::test&#95;formal&#95;descriptions&#95;link&#95;all&#95;ids</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00015561096370220184 | not recorded |
| call | passed | 0.04372699209488928 | not recorded |
| teardown | passed | 0.00019069388508796692 | not recorded |

</details>

<a id="case-12"></a>

<details><summary>C12 · PASS · tests/test&#95;coverage&#95;model.py::test&#95;monitor&#95;payload&#95;builders&#95;and&#95;sampling</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00012841308489441872 | not recorded |
| call | passed | 0.006151981884613633 | not recorded |
| teardown | passed | 0.00015845615416765213 | not recorded |

</details>

<a id="case-13"></a>

<details><summary>C13 · PASS · tests/test&#95;coverage&#95;model.py::test&#95;payload&#95;builders&#95;reject&#95;out&#95;of&#95;range&#95;values</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00013929489068686962 | not recorded |
| call | passed | 0.0002419708762317896 | not recorded |
| teardown | passed | 0.00011597503907978535 | not recorded |

</details>

<a id="case-14"></a>

<details><summary>C14 · PASS · tests/test&#95;coverage&#95;model.py::test&#95;point&#95;semantics&#95;cover&#95;every&#95;formal&#95;point</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00022014020942151546 | not recorded |
| call | passed | 0.0038528968580067158 | not recorded |
| teardown | passed | 0.00016919616609811783 | not recorded |

</details>

<a id="case-15"></a>

<details><summary>C15 · PASS · tests/test&#95;coverage&#95;model.py::test&#95;signal&#95;group&#95;bind&#95;uses&#95;real&#95;dut&#95;pins</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTInstrUncacheBuffer; source: /home/piyan/XS/workspace/output/task-000020/workspace/ut&#95;project/dut/InstrUncacheBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: f72baf51cf330f5a74acf485a92a8527e527fbdf0076847db526384b43cfc1c2

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.014609658857807517 | not recorded |
| call | passed | 0.0010477490723133087 | not recorded |
| teardown | passed | 0.016958151943981647 | not recorded |

</details>

<a id="case-16"></a>

<details><summary>C16 · PASS · tests/test&#95;coverage&#95;model.py::test&#95;signal&#95;group&#95;fields&#95;match&#95;point&#95;names</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0001556091010570526 | not recorded |
| call | passed | 0.0007212341297417879 | not recorded |
| teardown | passed | 0.00012511410750448704 | not recorded |

</details>

<a id="case-17"></a>

<details><summary>C17 · PASS · tests/test&#95;env&#95;bundle.py::test&#95;bundle&#95;maps&#95;all&#95;real&#95;ports</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTInstrUncacheBuffer; source: /home/piyan/XS/workspace/output/task-000020/workspace/ut&#95;project/dut/InstrUncacheBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: f72baf51cf330f5a74acf485a92a8527e527fbdf0076847db526384b43cfc1c2

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.014266111887991428 | not recorded |
| call | passed | 0.002068656962364912 | not recorded |
| teardown | passed | 0.017316837096586823 | not recorded |

</details>

<a id="case-18"></a>

<details><summary>C18 · PASS · tests/test&#95;env&#95;bundle.py::test&#95;channel&#95;ownership&#95;claims&#95;partition&#95;all&#95;ports</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTInstrUncacheBuffer; source: /home/piyan/XS/workspace/output/task-000020/workspace/ut&#95;project/dut/InstrUncacheBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: f72baf51cf330f5a74acf485a92a8527e527fbdf0076847db526384b43cfc1c2

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01368750398978591 | not recorded |
| call | passed | 0.0015765121206641197 | not recorded |
| teardown | passed | 0.016589540988206863 | not recorded |

</details>

<a id="case-19"></a>

<details><summary>C19 · PASS · tests/test&#95;env&#95;bundle.py::test&#95;duplicate&#95;and&#95;wrong&#95;direction&#95;claims&#95;rejected</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0002151720691472292 | not recorded |
| call | passed | 0.00030246609821915627 | not recorded |
| teardown | passed | 0.00014472287148237228 | not recorded |

</details>

<a id="case-20"></a>

<details><summary>C20 · PASS · tests/test&#95;env&#95;bundle.py::test&#95;missing&#95;extra&#95;and&#95;mismatched&#95;ports&#95;rejected</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTInstrUncacheBuffer; source: /home/piyan/XS/workspace/output/task-000020/workspace/ut&#95;project/dut/InstrUncacheBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: f72baf51cf330f5a74acf485a92a8527e527fbdf0076847db526384b43cfc1c2

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.013926418032497168 | not recorded |
| call | passed | 0.000659403158351779 | not recorded |
| teardown | passed | 0.01707582618109882 | not recorded |

</details>

<a id="case-21"></a>

<details><summary>C21 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;lost&#95;duplicate&#95;and&#95;zero&#95;acceptance</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00012553296983242035 | not recorded |
| call | passed | 0.0029730210080742836 | not recorded |
| teardown | passed | 0.0001239539124071598 | not recorded |

</details>

<a id="case-22"></a>

<details><summary>C22 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;ready&#95;and&#95;stability&#95;negative&#95;controls</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0001217059325426817 | not recorded |
| call | passed | 0.0009248419664800167 | not recorded |
| teardown | passed | 0.00012510898523032665 | not recorded |

</details>

<a id="case-23"></a>

<details><summary>C23 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;same&#95;cycle&#95;all&#95;channels&#95;and&#95;legal&#95;sampling</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.000373580027371645 | not recorded |
| call | passed | 0.005129351047798991 | not recorded |
| teardown | passed | 0.00015714997425675392 | not recorded |

</details>

<a id="case-24"></a>

<details><summary>C24 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;wrong&#95;field&#95;detected&#95;at&#95;compare&#95;and&#95;not&#95;sampled</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00014698109589517117 | not recorded |
| call | passed | 0.001228831009939313 | not recorded |
| teardown | passed | 0.00013488810509443283 | not recorded |

</details>

<a id="case-25"></a>

<details><summary>C25 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;wrong&#95;identity&#95;order&#95;and&#95;duplicate&#95;uid</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00026289699599146843 | not recorded |
| call | passed | 0.0006507320795208216 | not recorded |
| teardown | passed | 0.00012810295447707176 | not recorded |

</details>

<a id="case-26"></a>

<details><summary>C26 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;emit&#95;accept&#95;receive&#95;finish&#95;phase&#95;distinction</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTInstrUncacheBuffer; source: /home/piyan/XS/workspace/output/task-000020/workspace/ut&#95;project/dut/InstrUncacheBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: f72baf51cf330f5a74acf485a92a8527e527fbdf0076847db526384b43cfc1c2

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.020226769149303436 | not recorded |
| call | passed | 0.005543808918446302 | not recorded |
| teardown | passed | 0.017820467008277774 | not recorded |

</details>

<a id="case-27"></a>

<details><summary>C27 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;finish&#95;reports&#95;accepted&#95;but&#95;not&#95;completed</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTInstrUncacheBuffer; source: /home/piyan/XS/workspace/output/task-000020/workspace/ut&#95;project/dut/InstrUncacheBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: f72baf51cf330f5a74acf485a92a8527e527fbdf0076847db526384b43cfc1c2

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01770777814090252 | not recorded |
| call | passed | 0.006942827021703124 | not recorded |
| teardown | passed | 0.018094783881679177 | not recorded |

</details>

<a id="case-28"></a>

<details><summary>C28 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;legal&#95;flow&#95;backpressure&#95;and&#95;conservation</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTInstrUncacheBuffer; source: /home/piyan/XS/workspace/output/task-000020/workspace/ut&#95;project/dut/InstrUncacheBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: f72baf51cf330f5a74acf485a92a8527e527fbdf0076847db526384b43cfc1c2

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.017155846813693643 | not recorded |
| call | passed | 0.009326289873570204 | not recorded |
| teardown | passed | 0.01865227590315044 | not recorded |

</details>

<a id="case-29"></a>

<details><summary>C29 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;primary&#95;error&#95;survives&#95;independent&#95;cleanup</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTInstrUncacheBuffer; source: /home/piyan/XS/workspace/output/task-000020/workspace/ut&#95;project/dut/InstrUncacheBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: f72baf51cf330f5a74acf485a92a8527e527fbdf0076847db526384b43cfc1c2

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01603388204239309 | not recorded |
| call | passed | 0.004581724992021918 | not recorded |
| teardown | passed | 0.021010441007092595 | not recorded |

</details>

<a id="case-30"></a>

<details><summary>C30 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;reset&#95;cancels&#95;inflight&#95;and&#95;recovers</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTInstrUncacheBuffer; source: /home/piyan/XS/workspace/output/task-000020/workspace/ut&#95;project/dut/InstrUncacheBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: f72baf51cf330f5a74acf485a92a8527e527fbdf0076847db526384b43cfc1c2

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.018835918977856636 | not recorded |
| call | passed | 0.010437096003443003 | not recorded |
| teardown | passed | 0.22954246681183577 | not recorded |

</details>

<a id="case-31"></a>

<details><summary>C31 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;zero&#95;acceptance&#95;under&#95;backpressure&#95;and&#95;cancel&#95;ledger</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTInstrUncacheBuffer; source: /home/piyan/XS/workspace/output/task-000020/workspace/ut&#95;project/dut/InstrUncacheBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: f72baf51cf330f5a74acf485a92a8527e527fbdf0076847db526384b43cfc1c2

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.018044929951429367 | not recorded |
| call | passed | 0.011120982933789492 | not recorded |
| teardown | passed | 0.02016394818201661 | not recorded |

</details>

<a id="case-32"></a>

<details><summary>C32 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;transaction&#95;field&#95;validation&#95;rejects&#95;unknown&#95;missing&#95;and&#95;out&#95;of&#95;range</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00027443887665867805 | not recorded |
| call | passed | 0.0004805969074368477 | not recorded |
| teardown | passed | 0.00020934385247528553 | not recorded |

</details>

<a id="case-33"></a>

<details><summary>C33 · PASS · tests/test&#95;fixture&#95;lifecycle.py::test&#95;native&#95;dut&#95;fixture&#95;lifecycle</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTInstrUncacheBuffer; source: /home/piyan/XS/workspace/output/task-000020/workspace/ut&#95;project/dut/InstrUncacheBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: f72baf51cf330f5a74acf485a92a8527e527fbdf0076847db526384b43cfc1c2

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.014441472012549639 | not recorded |
| call | passed | 0.00036092987284064293 | not recorded |
| teardown | passed | 0.019226541044190526 | not recorded |

</details>

<a id="case-34"></a>

<details><summary>C34 · PASS · tests/test&#95;random&#95;functional.py::test&#95;random&#95;a&#95;constrained&#95;stream&#95;backpressure&#95;and&#95;boundaries</summary>

- selftest: false; roles: random; scenario tags: S-A-BACKPRESSURE, S-A-EDGE-EMPTY-FULL, S-A-EDGE-SIMUL, S-A-EDGE-WRAP, S-A-FIELDS-EXPORTED, S-A-ORDER, S-A-STABLE
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTInstrUncacheBuffer; source: /home/piyan/XS/workspace/output/task-000020/workspace/ut&#95;project/dut/InstrUncacheBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: f72baf51cf330f5a74acf485a92a8527e527fbdf0076847db526384b43cfc1c2
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.018027951940894127 | not recorded |
| call | passed | 0.03307647700421512 | not recorded |
| teardown | passed | 0.022165211150422692 | not recorded |

</details>

<a id="case-35"></a>

<details><summary>C35 · PASS · tests/test&#95;random&#95;functional.py::test&#95;random&#95;channel&#95;independence&#95;concurrent&#95;random&#95;modes</summary>

- selftest: false; roles: random; scenario tags: S-CHANNEL-INDEP
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTInstrUncacheBuffer; source: /home/piyan/XS/workspace/output/task-000020/workspace/ut&#95;project/dut/InstrUncacheBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: f72baf51cf330f5a74acf485a92a8527e527fbdf0076847db526384b43cfc1c2
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.019613606855273247 | not recorded |
| call | passed | 0.03055458189919591 | not recorded |
| teardown | passed | 0.023517710156738758 | not recorded |

</details>

<a id="case-36"></a>

<details><summary>C36 · PASS · tests/test&#95;random&#95;functional.py::test&#95;random&#95;d&#95;constrained&#95;stream&#95;ready&#95;and&#95;pointer&#95;wrap</summary>

- selftest: false; roles: random; scenario tags: S-D-EDGE, S-D-FIELDS-EXPORTED, S-D-ORDER, S-D-READY
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTInstrUncacheBuffer; source: /home/piyan/XS/workspace/output/task-000020/workspace/ut&#95;project/dut/InstrUncacheBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: f72baf51cf330f5a74acf485a92a8527e527fbdf0076847db526384b43cfc1c2
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.018550478853285313 | not recorded |
| call | passed | 0.01942489086650312 | not recorded |
| teardown | passed | 0.02354213804937899 | not recorded |

</details>

<a id="case-37"></a>

<details><summary>C37 · PASS · tests/test&#95;random&#95;functional.py::test&#95;random&#95;reset&#95;with&#95;varied&#95;inflight&#95;occupancy&#95;and&#95;recovery</summary>

- selftest: false; roles: random; scenario tags: S-RESET-STATE
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTInstrUncacheBuffer; source: /home/piyan/XS/workspace/output/task-000020/workspace/ut&#95;project/dut/InstrUncacheBuffer/&#95;&#95;init&#95;&#95;.py; matching build IDs: f72baf51cf330f5a74acf485a92a8527e527fbdf0076847db526384b43cfc1c2
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01866702688857913 | not recorded |
| call | passed | 0.029435016913339496 | not recorded |
| teardown | passed | 0.024454822996631265 | not recorded |

</details>

<a id="case-38"></a>

<details><summary>C38 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;active&#95;scenario&#95;definitions&#95;are&#95;complete</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00015650014393031597 | not recorded |
| call | passed | 0.04256102116778493 | not recorded |
| teardown | passed | 0.0004837580490857363 | not recorded |

</details>

<a id="case-39"></a>

<details><summary>C39 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;active&#95;scenarios&#95;map&#95;to&#95;registered&#95;test&#95;entries</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00021198904141783714 | not recorded |
| call | passed | 0.07155358605086803 | not recorded |
| teardown | passed | 0.0002940909471362829 | not recorded |

</details>

<a id="case-40"></a>

<details><summary>C40 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;nonactive&#95;scenarios&#95;have&#95;no&#95;runnable&#95;entries</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0001674918457865715 | not recorded |
| call | passed | 0.06654121400788426 | not recorded |
| teardown | passed | 0.00020221201702952385 | not recorded |

</details>

### Run provenance and original artifacts

- Recorded runtime: python: /home/piyan/.venvs/ucagent/bin/python; toffee&#95;module: /home/piyan/.venvs/ucagent/lib/python3.12/site-packages/toffee/&#95;&#95;init&#95;&#95;.py; toffee&#95;version: 2.4.1; xcomm&#95;version: 2.1.0
- Recorded selection: keyword: ; markers: ; targets: tests
- Recorded exit code: 0 (not a hardware verdict)
- Source-map identity: files: 51; sha256: 54526415f554c076e5706485cd282e74e038d9d44285f5feed96eccf75babb93
- Receipt signature: c639182a7e0ac0f9f65f189cf506a0885fe375035c1438a638e9c20ccd5f6d5a

The receipt and manifest retain source hashes and build identities. Equal requested or declared seeds do not establish identical native stimulus across versions.

- [results/20261225T122406Z-b2bf5afb/cases.json](../results/20261225T122406Z-b2bf5afb/cases.json)
- [results/20261225T122406Z-b2bf5afb/junit.xml](../results/20261225T122406Z-b2bf5afb/junit.xml)
- [results/20261225T122406Z-b2bf5afb/manifest.json](../results/20261225T122406Z-b2bf5afb/manifest.json)
- [results/20261225T122406Z-b2bf5afb/receipt.json](../results/20261225T122406Z-b2bf5afb/receipt.json)
- [results/20261225T122406Z-b2bf5afb/stderr.log](../results/20261225T122406Z-b2bf5afb/stderr.log)
- [results/20261225T122406Z-b2bf5afb/stdout.log](../results/20261225T122406Z-b2bf5afb/stdout.log)

<!-- toffee-ut-summary:end -->
