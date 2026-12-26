
# LoadQueueReplay Toffee UT 验证报告

## 人工说明：范围、结论与残余

### 实际验收范围

本轮按用户原任务（构建 LoadQueueReplay 的 Toffee 单元测试环境、运行仿真、验证功能正确性与覆盖并报告结果与限制）对 `ut_project` 执行 Toffee UT。当前有效完整运行为 [results/20261226T020915Z-32bcc142](../results/20261226T020915Z-32bcc142)（`full_selection=true`，请求种子 404775，原生构建 `511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f`）：95 个 pytest 节点中 72 个功能候选（71 PASS / 1 FAIL）与 23 个设施自检（23 PASS）。生成区下方为机器摘要，机器数据见 [delivery-summary.json](delivery-summary.json)。

### 当前结论

- 存在 1 个真实 FAIL：`tests/test_static_candidates.py::test_static_s1_same_slot_refeed_payload_stable`（SC-HOLD-BACKPRESSURE-STABLE），首错为 checker call 阶段 `cycle 8: lane 0 payload 'io_replay_0_bits_vaddr' changed under backpressure: previous=64, current=136`。原始判定保持 FAIL，未改判、未掩盖。
- 该失败已登记为在册缺陷报告 [BUG-001-CASE-001：背压保持期间同槽重反馈改变 replay-payload](bugs/open/BUG-001-CASE-001-背压保持期间同槽重反馈改变replay-payload/report.md)（含 [original.log](bugs/open/BUG-001-CASE-001-背压保持期间同槽重反馈改变replay-payload/original.log)），分类保持 `unconfirmed`：LRQ-HOLD 依据仍为 `inferred`，同槽 need_rep=1 反馈在 s1 背压保持期的合法域待设计负责人确认，且本轮构建未采集到波形原件（`WaveInfo` 返回 `UT_WAVEFORM_INVALID`）。
- 因此本轮**未达成硬件通过，也未确认 RTL 根因**；全部 19 条需求依据仍为 `inferred`/`open`（本任务无启动时独立输入文档，document_mode=derive），不得将 PASS 节点或覆盖命中当作独立硬件验收。

### 已知 gap 与残余（均不计 PASS）

- deferred 场景：SC-CAPACITY-DOC-BASELINE（启动说明 120 项/3×40、7-bit 与实际导出 36 项/3×12、6-bit 冲突；导出 top 不支持该基线，需负责人提供独立未变文档后确认并补测）。
- out-of-domain 场景（3）：SC-CAPACITY-OOD-INDEX（索引 36..63 越界）、SC-OWNER-OOD-FEEDBACK（未调度/未分配槽或重复/多 lane 同槽反馈）、SC-CAUSE-OOD-MF（C_MF/多 hot/零 cause），未执行也不声称动态通过。
- 静态候选（[LoadQueueReplay-static-review.md](reviews/LoadQueueReplay-static-review.md)）：`S-MASK-WIDTH-1`、`S-RESET-INIT-5`、`S-S1-PAYLOAD-HOLD-6` 为 `unconfirmed`；`S-COOLDOWN-4`、`S-ALLOC-BLOCKING-7` 为 `ruled-out`；`S-INDEX-ALIAS-2`、`S-CMF-ASSERT-3`、`S-FREELIST-UNDERFLOW-8`、`S-AGEDET-DUP-9` 为 `out-of-domain`。
- 观察精度残余（OBS-*）：未导出/已删除端口字段（full_fwd、debug/统计、cause 向量、perf/状态部分字段、uop/exceptionVec 部分位）、未复位寄存器初值、精确采样拍相位仍为 `inferred` 或未证明；详见 [设计规格](spec/design/LoadQueueReplay.md) 与 [验证规格](spec/verification/LoadQueueReplay.md)。
- 随机复用槽合同歧义：重用槽旧 owner `handledByMSHR=1` 后新 owner `handledByMSHR=0` 时 DUT `missMSHRId` 保留旧值，当前随机用例约束在明确域，未作确认 PASS/FAIL（见 [stage-evidence](reviews/LoadQueueReplay-stage-evidence.md)）。

### 覆盖要求、采集与复核

- 功能覆盖：要求采集并达标；当前全量 `functional-coverage.json` 为 coverage=100.0、covered=true，16/16 组 goal_met=true（未删除 bin、未降低 goal）。
- 原生覆盖：要求采集并复核；review state 为 `complete`，当前全量与 `reviews.line_coverage` 对应当前签名全量。line raw 95.16% / effective 100.00%（justified 511，阈值 99% met）；branch raw 99.40% / effective 100.00%（justified 3，阈值 99% met）；toggle raw 95.74% / effective 96.41%（justified 89，optional 453，阈值 90% met）。511/3 个 justified 为 initial 块 reset 前导赋值与 DPI finish 函数体（结构不可达）；453 个 optional toggle 点按验证规格等价类定向/抽样依据保留在分母中，未计为硬件通过。

### 设施状态与下一步

- 设施：原生构建与 `DUTLoadQueueReplay` 注册正常；23 项 selftest 全 PASS（bundle/coverage/env/native_fixture/transaction_api）。波形采集不可用：`RunToffee` 报 `Native DUT produced no waveform; check trace build and registration before simulation`，`WaveInfo` 返回 `UT_WAVEFORM_INVALID`，影响失败根因的波形证据与 `rtl` 分类。
- 设计/接口负责人：裁定“s1 有效且 ready=0 时对同槽发 need_rep=1 反馈”是否属合法上游时序，并提供 LRQ-HOLD 独立合同；提供 LRQ-CAPACITY 参数基线的独立未变文档；确认上游 genVWmask/LSUOpType 定义与未复位寄存器初值。
- 操作者：修复 trace/波形采集构建，以便对原失败节点补采同轮波形。
- 验证侧：在上述条件满足后对原节点及邻近对照（不同槽反馈、握手后同槽重反馈、非匹配 redirect）复跑并记录修后 run；只有取得独立确认与波形证据后才可更新分类并关闭 CASE。当前不预建 `reproduce.md`/`fix.md`。

<!-- toffee-ut-summary:start -->

## ToffeeUT result

**Delivery status: FAIL**

- Run: [results/20261226T020915Z-32bcc142](../results/20261226T020915Z-32bcc142)
- Full selection: true; requested seed: 404775
- Full machine evidence: [delivery-summary.json](delivery-summary.json)

Counts are exact pytest nodeids. Non-selftest means functional-candidate selection, not proof of implementation or checking. Exit code 0 and coverage hits are not hardware PASS.

| Case population | Total | Raw outcomes |
|---|---:|---|
| all | 95 | FAIL: 1; PASS: 94 |
| functional | 72 | FAIL: 1; PASS: 71 |
| selftest | 23 | PASS: 23 |

### Scope and evidence gaps

- Unconfirmed requirements: LRQ-RESET, LRQ-CAPACITY, LRQ-ALLOC, LRQ-OWNER, LRQ-BANK, LRQ-ORDER, LRQ-HOLD, LRQ-COOLDOWN, LRQ-CAUSE-MA, LRQ-CAUSE-FF, LRQ-CAUSE-TM, LRQ-CAUSE-DM, LRQ-CAUSE-OTHER, LRQ-PAYLOAD, LRQ-REDIRECT, LRQ-RECYCLE, LRQ-SPECIAL, LRQ-STATUS, LRQ-IDLE
- Scope exclusions: SC-CAPACITY-DOC-BASELINE, SC-CAPACITY-OOD-INDEX, SC-OWNER-OOD-FEEDBACK, SC-CAUSE-OOD-MF, static:S-MASK-WIDTH-1, static:S-INDEX-ALIAS-2, static:S-CMF-ASSERT-3, static:S-RESET-INIT-5, static:S-S1-PAYLOAD-HOLD-6, static:S-FREELIST-UNDERFLOW-8, static:S-AGEDET-DUP-9
- Static candidates: id: S-MASK-WIDTH-1; source: LoadQueueReplay/LoadQueueReplay.sv; status: unconfirmed, id: S-INDEX-ALIAS-2; source: LoadQueueReplay/LoadQueueReplay.sv; status: out-of-domain, id: S-CMF-ASSERT-3; source: LoadQueueReplay/LoadQueueReplay.sv; status: out-of-domain, id: S-COOLDOWN-4; source: LoadQueueReplay/LoadQueueReplay.sv; status: ruled-out, id: S-RESET-INIT-5; source: LoadQueueReplay/LoadQueueReplay.sv; status: unconfirmed, id: S-S1-PAYLOAD-HOLD-6; source: LoadQueueReplay/LoadQueueReplay.sv; status: unconfirmed, id: S-ALLOC-BLOCKING-7; source: LoadQueueReplay/LoadQueueReplay.scala; status: ruled-out, id: S-FREELIST-UNDERFLOW-8; source: LoadQueueReplay/BitMapFreeList&#95;2.sv; status: out-of-domain, id: S-AGEDET-DUP-9; source: LoadQueueReplay/AgeDetector&#95;36.sv; status: out-of-domain

Functional coverage target met: true. Native coverage required: true; review state: complete.

| Native metric | Collection | Hit / found | Zero points | Raw | Effective | Justified | Optional gaps | Target |
|---|---|---:|---:|---:|---:|---:|---:|---|
| line | collected | 10056 / 10567 | 511 | 95.16% | 100.00% | 511 | 0 | 99% (met) |
| branch | collected | 501 / 504 | 3 | 99.40% | 100.00% | 3 | 0 | 99% (met) |
| toggle | collected | 12180 / 12722 | 542 | 95.74% | 96.41% | 89 | 453 | 90% (met) |

Coverage artifacts: [/home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/results/20261226T020915Z-32bcc142/functional-coverage.json](../results/20261226T020915Z-32bcc142/functional-coverage.json); [/home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/results/20261226T020915Z-32bcc142/coverage.html](../results/20261226T020915Z-32bcc142/coverage.html); [/home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/results/20261226T020915Z-32bcc142/native/511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f/coverage.dat](../results/20261226T020915Z-32bcc142/native/511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f/coverage.dat)

### Scenario-to-case traceability

Each row is a planned contract. Matches are non-selftest cases with a tagged, passed/failed call phase, not proof of native execution or field checking. Raw outcomes are not requirement verdicts; rows can share nodeids.

Maintained contracts: [design](spec/design/LoadQueueReplay.md); [verification](spec/verification/LoadQueueReplay.md); [manual reviews](reviews).

| Scenario | Requirement / basis | Source | Scope / reason | Call-phase cases | Raw outcomes |
|---|---|---|---|---|---|
| SC-ALLOC-CONTIG-REFILL | LRQ-ALLOC / inferred | [LoadQueueReplay/LoadQueueReplay.scala&#35;L413-L440](../../LoadQueueReplay/LoadQueueReplay.scala#L413-L440) | active | [C64](#case-64), [C77](#case-77) | PASS: 2 |
| SC-ALLOC-SPARSE | LRQ-ALLOC / inferred | [LoadQueueReplay/LoadQueueReplay.scala&#35;L413-L440](../../LoadQueueReplay/LoadQueueReplay.scala#L413-L440) | active | [C14](#case-14), [C48](#case-48), [C65](#case-65) | PASS: 3 |
| SC-BANK-MOD3-ALL36 | LRQ-BANK / inferred | [LoadQueueReplay/LoadQueueReplay.scala&#35;L624-L732](../../LoadQueueReplay/LoadQueueReplay.scala#L624-L732) | active | [C49](#case-49), [C51](#case-51) | PASS: 2 |
| SC-BANK-PARALLEL-3LANE | LRQ-BANK / inferred | [LoadQueueReplay/LoadQueueReplay.scala&#35;L624-L732](../../LoadQueueReplay/LoadQueueReplay.scala#L624-L732) | active | [C52](#case-52), [C70](#case-70) | PASS: 2 |
| SC-CAPACITY-DOC-BASELINE | LRQ-CAPACITY / open | [pending-owner-confirmation](../../pending-owner-confirmation) | deferred / LRQ-CAPACITY 为 open：启动说明 120 项/3×40、7-bit 与实际导出 36 项/3×12、6-bit 冲突；导出 top 不支持该基线，需设计负责人/用户提供独立未变文档后确认并补测。 | No matching call-phase candidates recorded | — |
| SC-CAPACITY-FULL36 | LRQ-CAPACITY / open | [pending-owner-confirmation](../../pending-owner-confirmation) | active | [C78](#case-78) | PASS: 1 |
| SC-CAPACITY-OOD-INDEX | LRQ-CAPACITY / open | [pending-owner-confirmation](../../pending-owner-confirmation) | out-of-domain / schedIndex/replayQueueIdx 36..63 超出实际导出 36 槽容量，设计规格列为非法域；不由正常激励驱动，不声称动态验证。 | No matching call-phase candidates recorded | — |
| SC-CAUSE-DIRECT | LRQ-CAUSE-OTHER / inferred | [LoadQueueReplay/LoadQueueReplay.scala&#35;L544-L594](../../LoadQueueReplay/LoadQueueReplay.scala#L544-L594) | active | [C2](#case-2), [C4](#case-4), [C1](#case-1), [C3](#case-3) | PASS: 4 |
| SC-CAUSE-DM-L2HINT | LRQ-CAUSE-DM / inferred | [LoadQueueReplay/LoadQueueReplay.scala&#35;L989-L998](../../LoadQueueReplay/LoadQueueReplay.scala#L989-L998) | active | [C25](#case-25) | PASS: 1 |
| SC-CAUSE-DM-NONMSHR | LRQ-CAUSE-DM / inferred | [LoadQueueReplay/LoadQueueReplay.scala&#35;L989-L998](../../LoadQueueReplay/LoadQueueReplay.scala#L989-L998) | active | [C26](#case-26) | PASS: 1 |
| SC-CAUSE-DM-REFILL | LRQ-CAUSE-DM / inferred | [LoadQueueReplay/LoadQueueReplay.scala&#35;L989-L998](../../LoadQueueReplay/LoadQueueReplay.scala#L989-L998) | active | [C27](#case-27) | PASS: 1 |
| SC-CAUSE-FF-ENQ-FAST | LRQ-CAUSE-FF / inferred | [LoadQueueReplay/LoadQueueReplay.scala&#35;L456-L622](../../LoadQueueReplay/LoadQueueReplay.scala#L456-L622) | active | [C28](#case-28) | PASS: 1 |
| SC-CAUSE-FF-RESIDENT | LRQ-CAUSE-FF / inferred | [LoadQueueReplay/LoadQueueReplay.scala&#35;L456-L622](../../LoadQueueReplay/LoadQueueReplay.scala#L456-L622) | active | [C29](#case-29) | PASS: 1 |
| SC-CAUSE-MA-STORE-READY | LRQ-CAUSE-MA / inferred | [LoadQueueReplay/LoadQueueReplay.scala&#35;L447-L622](../../LoadQueueReplay/LoadQueueReplay.scala#L447-L622) | active | [C30](#case-30) | PASS: 1 |
| SC-CAUSE-MA-WAKEUP | LRQ-CAUSE-MA / inferred | [LoadQueueReplay/LoadQueueReplay.scala&#35;L447-L622](../../LoadQueueReplay/LoadQueueReplay.scala#L447-L622) | active | [C31](#case-31) | PASS: 1 |
| SC-CAUSE-OOD-MF | LRQ-CAUSE-OTHER / inferred | [LoadQueueReplay/LoadQueueReplay.scala&#35;L544-L594](../../LoadQueueReplay/LoadQueueReplay.scala#L544-L594) | out-of-domain / C&#95;MF(12) 源码含 assert(false)/TODO，不作为普通支持流程；多 hot 与 need&#95;rep=1 零 cause 违背上游单 hot 生产者语义；域外记录不计合法通过。 | No matching call-phase candidates recorded | — |
| SC-CAUSE-RAR-RAW | LRQ-CAUSE-OTHER / inferred | [LoadQueueReplay/LoadQueueReplay.scala&#35;L544-L594](../../LoadQueueReplay/LoadQueueReplay.scala#L544-L594) | active | [C32](#case-32) | PASS: 1 |
| SC-CAUSE-SMF | LRQ-CAUSE-OTHER / inferred | [LoadQueueReplay/LoadQueueReplay.scala&#35;L544-L594](../../LoadQueueReplay/LoadQueueReplay.scala#L544-L594) | active | [C33](#case-33) | PASS: 1 |
| SC-CAUSE-TM-FAST-AND-SPECIALREQ | LRQ-CAUSE-TM / inferred | [LoadQueueReplay/LoadQueueReplay.scala&#35;L976-L987](../../LoadQueueReplay/LoadQueueReplay.scala#L976-L987) | active | [C34](#case-34) | PASS: 1 |
| SC-CAUSE-TM-HINT-SLOW | LRQ-CAUSE-TM / inferred | [LoadQueueReplay/LoadQueueReplay.scala&#35;L976-L987](../../LoadQueueReplay/LoadQueueReplay.scala#L976-L987) | active | [C35](#case-35) | PASS: 1 |
| SC-CAUSE-UNCACHE | LRQ-CAUSE-OTHER / inferred | [LoadQueueReplay/LoadQueueReplay.scala&#35;L544-L594](../../LoadQueueReplay/LoadQueueReplay.scala#L544-L594) | active | [C36](#case-36) | PASS: 1 |
| SC-COOLDOWN-THRESHOLD | LRQ-COOLDOWN / inferred | [LoadQueueReplay/LoadQueueReplay.scala&#35;L734-L882](../../LoadQueueReplay/LoadQueueReplay.scala#L734-L882) | active | [C53](#case-53) | PASS: 1 |
| SC-HOLD-BACKPRESSURE-STABLE | LRQ-HOLD / inferred | [LoadQueueReplay/LoadQueueReplay.scala&#35;L733-L870](../../LoadQueueReplay/LoadQueueReplay.scala#L733-L870) | active | [C54](#case-54), [C66](#case-66), [C90](#case-90) | FAIL: 1; PASS: 2 |
| SC-HOLD-SEND-AND-RELOAD | LRQ-HOLD / inferred | [LoadQueueReplay/LoadQueueReplay.scala&#35;L733-L870](../../LoadQueueReplay/LoadQueueReplay.scala#L733-L870) | active | [C55](#case-55), [C67](#case-67) | PASS: 2 |
| SC-IDLE-EMPTY | LRQ-IDLE / inferred | [LoadQueueReplay/LoadQueueReplay.scala&#35;L401-L411](../../LoadQueueReplay/LoadQueueReplay.scala#L401-L411) | active | [C81](#case-81) | PASS: 1 |
| SC-IDLE-NEGATIVE-ISOLATION | LRQ-IDLE / inferred | [LoadQueueReplay/LoadQueueReplay.scala&#35;L401-L411](../../LoadQueueReplay/LoadQueueReplay.scala#L401-L411) | active | [C68](#case-68), [C82](#case-82) | PASS: 2 |
| SC-ORDER-AGE-FIRST-ALLOC | LRQ-ORDER / inferred | [LoadQueueReplay/LoadQueueReplay.scala&#35;L672-L731](../../LoadQueueReplay/LoadQueueReplay.scala#L672-L731) | active | [C56](#case-56) | PASS: 1 |
| SC-ORDER-GROUP-PRIORITY | LRQ-ORDER / inferred | [LoadQueueReplay/LoadQueueReplay.scala&#35;L672-L731](../../LoadQueueReplay/LoadQueueReplay.scala#L672-L731) | active | [C57](#case-57) | PASS: 1 |
| SC-ORDER-WINDOW | LRQ-ORDER / inferred | [LoadQueueReplay/LoadQueueReplay.scala&#35;L672-L731](../../LoadQueueReplay/LoadQueueReplay.scala#L672-L731) | active | [C58](#case-58) | PASS: 1 |
| SC-OWNER-LIFECYCLE | LRQ-OWNER / inferred | [LoadQueueReplay/LoadQueueReplay.scala&#35;L888-L1027](../../LoadQueueReplay/LoadQueueReplay.scala#L888-L1027) | active | [C5](#case-5), [C6](#case-6), [C69](#case-69), [C89](#case-89) | PASS: 4 |
| SC-OWNER-OOD-FEEDBACK | LRQ-OWNER / inferred | [LoadQueueReplay/LoadQueueReplay.scala&#35;L888-L1027](../../LoadQueueReplay/LoadQueueReplay.scala#L888-L1027) | out-of-domain / 未调度/未分配槽反馈、重复反馈、同拍多 lane 同槽反馈/释放与原因不一致超出合法域；源 XSError 未保留；由上游 LDU 与设计负责人承接，不计合法通过。 | No matching call-phase candidates recorded | — |
| SC-OWNER-REFEEDBACK-AGE | LRQ-OWNER / inferred | [LoadQueueReplay/LoadQueueReplay.scala&#35;L888-L1027](../../LoadQueueReplay/LoadQueueReplay.scala#L888-L1027) | active | [C59](#case-59) | PASS: 1 |
| SC-PAYLOAD-ENTRANCE-FLAGS | LRQ-PAYLOAD / inferred | [LoadQueueReplay/LoadQueueReplay.scala&#35;L831-L867](../../LoadQueueReplay/LoadQueueReplay.scala#L831-L867) | active | [C60](#case-60), [C71](#case-71) | PASS: 2 |
| SC-PAYLOAD-SCALAR | LRQ-PAYLOAD / inferred | [LoadQueueReplay/LoadQueueReplay.scala&#35;L831-L867](../../LoadQueueReplay/LoadQueueReplay.scala#L831-L867) | active | [C7](#case-7), [C8](#case-8), [C9](#case-9), [C10](#case-10), [C11](#case-11), [C12](#case-12), [C13](#case-13), [C72](#case-72) | PASS: 8 |
| SC-PAYLOAD-VECTOR | LRQ-PAYLOAD / inferred | [LoadQueueReplay/LoadQueueReplay.scala&#35;L831-L867](../../LoadQueueReplay/LoadQueueReplay.scala#L831-L867) | active | [C18](#case-18), [C15](#case-15), [C16](#case-16), [C17](#case-17), [C73](#case-73) | PASS: 5 |
| SC-RECYCLE-MULTI-ROUND | LRQ-RECYCLE / inferred | [LoadQueueReplay/LoadQueueReplay.scala&#35;L343-L347](../../LoadQueueReplay/LoadQueueReplay.scala#L343-L347) | active | [C61](#case-61), [C74](#case-74) | PASS: 2 |
| SC-REDIRECT-CANCEL-STATES | LRQ-REDIRECT / inferred | [LoadQueueReplay/LoadQueueReplay.scala&#35;L1029-L1044](../../LoadQueueReplay/LoadQueueReplay.scala#L1029-L1044) | active | [C62](#case-62), [C75](#case-75) | PASS: 2 |
| SC-REDIRECT-RELEASE-OVERLAP | LRQ-REDIRECT / inferred | [LoadQueueReplay/LoadQueueReplay.scala&#35;L1029-L1044](../../LoadQueueReplay/LoadQueueReplay.scala#L1029-L1044) | active | [C63](#case-63), [C76](#case-76) | PASS: 2 |
| SC-RESET-IDLE | LRQ-RESET / inferred | [LoadQueueReplay/LoadQueueReplay.sv&#35;L10482-L10905](../../LoadQueueReplay/LoadQueueReplay.sv#L10482-L10905) | active | [C79](#case-79) | PASS: 1 |
| SC-RESET-OUTSTANDING | LRQ-RESET / inferred | [LoadQueueReplay/LoadQueueReplay.sv&#35;L10482-L10905](../../LoadQueueReplay/LoadQueueReplay.sv#L10482-L10905) | active | [C80](#case-80) | PASS: 1 |
| SC-SPECIAL-ENTRY-EXIT | LRQ-SPECIAL / inferred | [LoadQueueReplay/LoadQueueReplay.scala&#35;L1048-L1063](../../LoadQueueReplay/LoadQueueReplay.scala#L1048-L1063) | active | [C83](#case-83) | PASS: 1 |
| SC-SPECIAL-REQUEST-CTM | LRQ-SPECIAL / inferred | [LoadQueueReplay/LoadQueueReplay.scala&#35;L1048-L1063](../../LoadQueueReplay/LoadQueueReplay.scala#L1048-L1063) | active | [C84](#case-84) | PASS: 1 |
| SC-SPECIAL-SELECTION-LIMIT | LRQ-SPECIAL / inferred | [LoadQueueReplay/LoadQueueReplay.scala&#35;L1048-L1063](../../LoadQueueReplay/LoadQueueReplay.scala#L1048-L1063) | active | [C85](#case-85) | PASS: 1 |
| SC-STATUS-CREDIT | LRQ-STATUS / inferred | [LoadQueueReplay/LoadQueueReplay.scala&#35;L1250-L1306](../../LoadQueueReplay/LoadQueueReplay.scala#L1250-L1306) | active | [C86](#case-86) | PASS: 1 |
| SC-STATUS-OCCUPANCY | LRQ-STATUS / inferred | [LoadQueueReplay/LoadQueueReplay.scala&#35;L1250-L1306](../../LoadQueueReplay/LoadQueueReplay.scala#L1250-L1306) | active | [C87](#case-87) | PASS: 1 |
| SC-STATUS-PERF | LRQ-STATUS / inferred | [LoadQueueReplay/LoadQueueReplay.scala&#35;L1250-L1306](../../LoadQueueReplay/LoadQueueReplay.scala#L1250-L1306) | active | [C88](#case-88) | PASS: 1 |

### Bug / issue records

Failed case count: 1. Current-run issue record count: 1. Independent root-cause count: not established. Each current failure needs its own CASE report.

BUG numbers group suspected-related cases; sharing a BUG number is not a root-cause claim and is not an independent root-cause count. Each current failing nodeid owns one open CASE report.

| Maintained issue | BUG / CASE | Classification | State | Source requirement | Cases |
|---|---|---|---|---|---|
| [docs/bugs/open/BUG-001-CASE-001-背压保持期间同槽重反馈改变replay-payload/report.md](bugs/open/BUG-001-CASE-001-%E8%83%8C%E5%8E%8B%E4%BF%9D%E6%8C%81%E6%9C%9F%E9%97%B4%E5%90%8C%E6%A7%BD%E9%87%8D%E5%8F%8D%E9%A6%88%E6%94%B9%E5%8F%98replay-payload/report.md) | 001 / 001 | unconfirmed | open | LRQ-HOLD | [C90](#case-90) |

### Detailed cases

Look up the exact nodeid in [cases.json](../results/20261226T020915Z-32bcc142/cases.json) for full phase fields, capture text and truncation counts. Scenario tags refer to the planned contracts above. Implementation status, accepted stimulus, actual comparisons and per-UID completion are not established by this run receipt. Captured messages are not parsed into comparisons, completion or effective seed evidence. Waveform links do not prove analysis or continued file availability.

<a id="case-1"></a>

<details><summary>C1 · PASS · tests/test&#95;basic&#95;api.py::test&#95;direct&#95;cause&#95;replays&#95;and&#95;releases&#91;C&#95;BC-8&#93;</summary>

- selftest: false; roles: api; scenario tags: SC-CAUSE-DIRECT
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07702055596746504 | not recorded |
| call | passed | 0.1153632381465286 | not recorded |
| teardown | passed | 0.12015176611021161 | not recorded |

</details>

<a id="case-2"></a>

<details><summary>C2 · PASS · tests/test&#95;basic&#95;api.py::test&#95;direct&#95;cause&#95;replays&#95;and&#95;releases&#91;C&#95;DR-5&#93;</summary>

- selftest: false; roles: api; scenario tags: SC-CAUSE-DIRECT
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.1035867219325155 | not recorded |
| call | passed | 0.1317885119933635 | not recorded |
| teardown | passed | 0.11951967887580395 | not recorded |

</details>

<a id="case-3"></a>

<details><summary>C3 · PASS · tests/test&#95;basic&#95;api.py::test&#95;direct&#95;cause&#95;replays&#95;and&#95;releases&#91;C&#95;NK-11&#93;</summary>

- selftest: false; roles: api; scenario tags: SC-CAUSE-DIRECT
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09171430789865553 | not recorded |
| call | passed | 0.12739858403801918 | not recorded |
| teardown | passed | 0.10745565197430551 | not recorded |

</details>

<a id="case-4"></a>

<details><summary>C4 · PASS · tests/test&#95;basic&#95;api.py::test&#95;direct&#95;cause&#95;replays&#95;and&#95;releases&#91;C&#95;WF-7&#93;</summary>

- selftest: false; roles: api; scenario tags: SC-CAUSE-DIRECT
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07679429301060736 | not recorded |
| call | passed | 0.1069987528026104 | not recorded |
| teardown | passed | 0.10521825007162988 | not recorded |

</details>

<a id="case-5"></a>

<details><summary>C5 · PASS · tests/test&#95;basic&#95;api.py::test&#95;minimal&#95;direct&#95;transaction</summary>

- selftest: false; roles: api; scenario tags: SC-OWNER-LIFECYCLE
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.10539484699256718 | not recorded |
| call | passed | 0.10165873193182051 | not recorded |
| teardown | passed | 0.11341328406706452 | not recorded |

</details>

<a id="case-6"></a>

<details><summary>C6 · PASS · tests/test&#95;basic&#95;api.py::test&#95;refeed&#95;keeps&#95;owner&#95;and&#95;updates&#95;payload</summary>

- selftest: false; roles: api; scenario tags: SC-OWNER-LIFECYCLE
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07613875507377088 | not recorded |
| call | passed | 0.1284811608493328 | not recorded |
| teardown | passed | 0.10005012596957386 | not recorded |

</details>

<a id="case-7"></a>

<details><summary>C7 · PASS · tests/test&#95;basic&#95;api.py::test&#95;scalar&#95;payload&#95;fields&#95;and&#95;derivation</summary>

- selftest: false; roles: api; scenario tags: SC-PAYLOAD-SCALAR
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07406965899281204 | not recorded |
| call | passed | 0.1045043058693409 | not recorded |
| teardown | passed | 0.11258910805918276 | not recorded |

</details>

<a id="case-8"></a>

<details><summary>C8 · PASS · tests/test&#95;basic&#95;api.py::test&#95;scalar&#95;payload&#95;size&#95;classes&#91;0-0-65&#93;</summary>

- selftest: false; roles: api; scenario tags: SC-PAYLOAD-SCALAR
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07654222589917481 | not recorded |
| call | passed | 0.08984673698432744 | not recorded |
| teardown | passed | 0.12986196391284466 | not recorded |

</details>

<a id="case-9"></a>

<details><summary>C9 · PASS · tests/test&#95;basic&#95;api.py::test&#95;scalar&#95;payload&#95;size&#95;classes&#91;2-1-66&#93;</summary>

- selftest: false; roles: api; scenario tags: SC-PAYLOAD-SCALAR
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07667531608603895 | not recorded |
| call | passed | 0.08863549516536295 | not recorded |
| teardown | passed | 0.10138493496924639 | not recorded |

</details>

<a id="case-10"></a>

<details><summary>C10 · PASS · tests/test&#95;basic&#95;api.py::test&#95;scalar&#95;payload&#95;size&#95;classes&#91;4-2-79&#93;</summary>

- selftest: false; roles: api; scenario tags: SC-PAYLOAD-SCALAR
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0752542840782553 | not recorded |
| call | passed | 0.08748627407476306 | not recorded |
| teardown | passed | 0.10404674895107746 | not recorded |

</details>

<a id="case-11"></a>

<details><summary>C11 · PASS · tests/test&#95;basic&#95;api.py::test&#95;scalar&#95;payload&#95;size&#95;classes&#91;6-3-64&#93;</summary>

- selftest: false; roles: api; scenario tags: SC-PAYLOAD-SCALAR
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07522749505005777 | not recorded |
| call | passed | 0.08836514293216169 | not recorded |
| teardown | passed | 0.13299670699052513 | not recorded |

</details>

<a id="case-12"></a>

<details><summary>C12 · PASS · tests/test&#95;basic&#95;api.py::test&#95;scalar&#95;payload&#95;size&#95;classes&#91;8-4-64&#93;</summary>

- selftest: false; roles: api; scenario tags: SC-PAYLOAD-SCALAR
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.11410759203135967 | not recorded |
| call | passed | 0.11193898599594831 | not recorded |
| teardown | passed | 0.1249218680895865 | not recorded |

</details>

<a id="case-13"></a>

<details><summary>C13 · PASS · tests/test&#95;basic&#95;api.py::test&#95;scalar&#95;payload&#95;zero&#95;exception&#95;input</summary>

- selftest: false; roles: api; scenario tags: SC-PAYLOAD-SCALAR
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.08906471496447921 | not recorded |
| call | passed | 0.09274204797111452 | not recorded |
| teardown | passed | 0.10409701615571976 | not recorded |

</details>

<a id="case-14"></a>

<details><summary>C14 · PASS · tests/test&#95;basic&#95;api.py::test&#95;sparse&#95;alloc&#95;lane&#95;binding&#95;and&#95;owner&#95;lifecycle</summary>

- selftest: false; roles: api; scenario tags: SC-ALLOC-SPARSE
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07662689709104598 | not recorded |
| call | passed | 0.11279770103283226 | not recorded |
| teardown | passed | 0.11915560206398368 | not recorded |

</details>

<a id="case-15"></a>

<details><summary>C15 · PASS · tests/test&#95;basic&#95;api.py::test&#95;vector&#95;payload&#95;aligned&#95;type&#95;classes&#91;0-42405&#93;</summary>

- selftest: false; roles: api; scenario tags: SC-PAYLOAD-VECTOR
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07842602883465588 | not recorded |
| call | passed | 0.0937560978345573 | not recorded |
| teardown | passed | 1.3030335120856762 | not recorded |

</details>

<a id="case-16"></a>

<details><summary>C16 · PASS · tests/test&#95;basic&#95;api.py::test&#95;vector&#95;payload&#95;aligned&#95;type&#95;classes&#91;1-1&#93;</summary>

- selftest: false; roles: api; scenario tags: SC-PAYLOAD-VECTOR
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.12045046291314065 | not recorded |
| call | passed | 0.09925135597586632 | not recorded |
| teardown | passed | 0.13953763409517705 | not recorded |

</details>

<a id="case-17"></a>

<details><summary>C17 · PASS · tests/test&#95;basic&#95;api.py::test&#95;vector&#95;payload&#95;aligned&#95;type&#95;classes&#91;5-3855&#93;</summary>

- selftest: false; roles: api; scenario tags: SC-PAYLOAD-VECTOR
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.10992836393415928 | not recorded |
| call | passed | 0.09508181898854673 | not recorded |
| teardown | passed | 0.45936005283147097 | not recorded |

</details>

<a id="case-18"></a>

<details><summary>C18 · PASS · tests/test&#95;basic&#95;api.py::test&#95;vector&#95;payload&#95;derivation</summary>

- selftest: false; roles: api; scenario tags: SC-PAYLOAD-VECTOR
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.10809885198250413 | not recorded |
| call | passed | 0.1315899679902941 | not recorded |
| teardown | passed | 0.13041853089816868 | not recorded |

</details>

<a id="case-19"></a>

<details><summary>C19 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;bind&#95;real&#95;dut&#95;bundle</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09699026099406183 | not recorded |
| call | passed | 0.016188253881409764 | not recorded |
| teardown | passed | 0.10212579602375627 | not recorded |

</details>

<a id="case-20"></a>

<details><summary>C20 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;duplicate&#95;ownership&#95;and&#95;role&#95;conflicts&#95;rejected</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0002528778277337551 | not recorded |
| call | passed | 0.00038053281605243683 | not recorded |
| teardown | passed | 0.00011237617582082748 | not recorded |

</details>

<a id="case-21"></a>

<details><summary>C21 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;duplicate&#95;signal&#95;driver&#95;claim&#95;raises</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.05781946121715009 | not recorded |
| call | passed | 0.0007395739667117596 | not recorded |
| teardown | passed | 0.10039177211001515 | not recorded |

</details>

<a id="case-22"></a>

<details><summary>C22 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;missing&#95;declared&#95;port&#95;and&#95;unmapped&#95;real&#95;port&#95;raise</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.05927065387368202 | not recorded |
| call | passed | 0.004444855963811278 | not recorded |
| teardown | passed | 0.10186151694506407 | not recorded |

</details>

<a id="case-23"></a>

<details><summary>C23 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;registry&#95;totals&#95;and&#95;unique&#95;ownership</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00038187415339052677 | not recorded |
| call | passed | 0.0009181690402328968 | not recorded |
| teardown | passed | 0.0001998618245124817 | not recorded |

</details>

<a id="case-24"></a>

<details><summary>C24 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;width&#95;and&#95;direction&#95;mismatch&#95;raise</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.06000550510361791 | not recorded |
| call | passed | 0.004706409061327577 | not recorded |
| teardown | passed | 0.09991291002370417 | not recorded |

</details>

<a id="case-25"></a>

<details><summary>C25 · PASS · tests/test&#95;cause&#95;templates.py::test&#95;sc&#95;cause&#95;dm&#95;l2hint</summary>

- selftest: false; roles: —; scenario tags: SC-CAUSE-DM-L2HINT
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07547373999841511 | not recorded |
| call | passed | 1.044577688910067 | not recorded |
| teardown | passed | 0.10310175712220371 | not recorded |

</details>

<a id="case-26"></a>

<details><summary>C26 · PASS · tests/test&#95;cause&#95;templates.py::test&#95;sc&#95;cause&#95;dm&#95;nonmshr</summary>

- selftest: false; roles: —; scenario tags: SC-CAUSE-DM-NONMSHR
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07710725418291986 | not recorded |
| call | passed | 0.21817656909115613 | not recorded |
| teardown | passed | 0.16089679300785065 | not recorded |

</details>

<a id="case-27"></a>

<details><summary>C27 · PASS · tests/test&#95;cause&#95;templates.py::test&#95;sc&#95;cause&#95;dm&#95;refill</summary>

- selftest: false; roles: —; scenario tags: SC-CAUSE-DM-REFILL
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07598893088288605 | not recorded |
| call | passed | 0.808711526915431 | not recorded |
| teardown | passed | 0.10248239594511688 | not recorded |

</details>

<a id="case-28"></a>

<details><summary>C28 · PASS · tests/test&#95;cause&#95;templates.py::test&#95;sc&#95;cause&#95;ff&#95;enq&#95;fast</summary>

- selftest: false; roles: —; scenario tags: SC-CAUSE-FF-ENQ-FAST
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07624645507894456 | not recorded |
| call | passed | 0.5542128570377827 | not recorded |
| teardown | passed | 0.10698846890591085 | not recorded |

</details>

<a id="case-29"></a>

<details><summary>C29 · PASS · tests/test&#95;cause&#95;templates.py::test&#95;sc&#95;cause&#95;ff&#95;resident</summary>

- selftest: false; roles: —; scenario tags: SC-CAUSE-FF-RESIDENT
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07568344590254128 | not recorded |
| call | passed | 0.772921385942027 | not recorded |
| teardown | passed | 0.10550664295442402 | not recorded |

</details>

<a id="case-30"></a>

<details><summary>C30 · PASS · tests/test&#95;cause&#95;templates.py::test&#95;sc&#95;cause&#95;ma&#95;store&#95;ready</summary>

- selftest: false; roles: —; scenario tags: SC-CAUSE-MA-STORE-READY
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07662394805811346 | not recorded |
| call | passed | 0.7738685340154916 | not recorded |
| teardown | passed | 0.11166591220535338 | not recorded |

</details>

<a id="case-31"></a>

<details><summary>C31 · PASS · tests/test&#95;cause&#95;templates.py::test&#95;sc&#95;cause&#95;ma&#95;wakeup</summary>

- selftest: false; roles: —; scenario tags: SC-CAUSE-MA-WAKEUP
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07639282592572272 | not recorded |
| call | passed | 0.6158286919817328 | not recorded |
| teardown | passed | 0.10872838995419443 | not recorded |

</details>

<a id="case-32"></a>

<details><summary>C32 · PASS · tests/test&#95;cause&#95;templates.py::test&#95;sc&#95;cause&#95;rar&#95;raw</summary>

- selftest: false; roles: —; scenario tags: SC-CAUSE-RAR-RAW
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09446563408710063 | not recorded |
| call | passed | 0.7667476639617234 | not recorded |
| teardown | passed | 1.2647846499457955 | not recorded |

</details>

<a id="case-33"></a>

<details><summary>C33 · PASS · tests/test&#95;cause&#95;templates.py::test&#95;sc&#95;cause&#95;smf</summary>

- selftest: false; roles: —; scenario tags: SC-CAUSE-SMF
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09661452705040574 | not recorded |
| call | passed | 0.4946509790606797 | not recorded |
| teardown | passed | 0.15082603110931814 | not recorded |

</details>

<a id="case-34"></a>

<details><summary>C34 · PASS · tests/test&#95;cause&#95;templates.py::test&#95;sc&#95;cause&#95;tm&#95;fast&#95;and&#95;specialreq</summary>

- selftest: false; roles: —; scenario tags: SC-CAUSE-TM-FAST-AND-SPECIALREQ
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07557855290360749 | not recorded |
| call | passed | 16.97849095496349 | not recorded |
| teardown | passed | 0.11069451901130378 | not recorded |

</details>

<a id="case-35"></a>

<details><summary>C35 · PASS · tests/test&#95;cause&#95;templates.py::test&#95;sc&#95;cause&#95;tm&#95;hint&#95;slow</summary>

- selftest: false; roles: —; scenario tags: SC-CAUSE-TM-HINT-SLOW
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07837027101777494 | not recorded |
| call | passed | 0.8211510970722884 | not recorded |
| teardown | passed | 0.10428234399296343 | not recorded |

</details>

<a id="case-36"></a>

<details><summary>C36 · PASS · tests/test&#95;cause&#95;templates.py::test&#95;sc&#95;cause&#95;uncache</summary>

- selftest: false; roles: —; scenario tags: SC-CAUSE-UNCACHE
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.08573915995657444 | not recorded |
| call | passed | 0.6035795048810542 | not recorded |
| teardown | passed | 0.13078077184036374 | not recorded |

</details>

<a id="case-37"></a>

<details><summary>C37 · PASS · tests/test&#95;coverage&#95;selftest.py::test&#95;coverage&#95;auxiliary&#95;capture&#95;false</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00010850513353943825 | not recorded |
| call | passed | 0.0008258279412984848 | not recorded |
| teardown | passed | 0.00010956684127449989 | not recorded |

</details>

<a id="case-38"></a>

<details><summary>C38 · PASS · tests/test&#95;coverage&#95;selftest.py::test&#95;coverage&#95;traceability&#95;contract</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0002822410315275192 | not recorded |
| call | passed | 0.0004289520438760519 | not recorded |
| teardown | passed | 0.00011159991845488548 | not recorded |

</details>

<a id="case-39"></a>

<details><summary>C39 · PASS · tests/test&#95;coverage&#95;selftest.py::test&#95;signal&#95;groups&#95;bind&#95;real&#95;dut&#95;pins</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.05946747283451259 | not recorded |
| call | passed | 0.0024003838188946247 | not recorded |
| teardown | passed | 0.09672179189510643 | not recorded |

</details>

<a id="case-40"></a>

<details><summary>C40 · PASS · tests/test&#95;coverage&#95;selftest.py::test&#95;transaction&#95;group&#95;missing&#95;field&#95;is&#95;rejected</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00012817606329917908 | not recorded |
| call | passed | 0.0005491501651704311 | not recorded |
| teardown | passed | 0.00010993890464305878 | not recorded |

</details>

<a id="case-41"></a>

<details><summary>C41 · PASS · tests/test&#95;coverage&#95;selftest.py::test&#95;transaction&#95;groups&#95;sample&#95;first&#95;bin</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00010974914766848087 | not recorded |
| call | passed | 0.006496619898825884 | not recorded |
| teardown | passed | 0.00014145602472126484 | not recorded |

</details>

<a id="case-42"></a>

<details><summary>C42 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;detects&#95;dropped&#95;valid&#95;under&#95;backpressure</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.08815801702439785 | not recorded |
| call | passed | 0.02289158501662314 | not recorded |
| teardown | passed | 0.0989074578974396 | not recorded |

</details>

<a id="case-43"></a>

<details><summary>C43 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;detects&#95;incomplete&#95;snapshot</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.11275542387738824 | not recorded |
| call | passed | 0.04017204721458256 | not recorded |
| teardown | passed | 0.15312008210457861 | not recorded |

</details>

<a id="case-44"></a>

<details><summary>C44 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;detects&#95;payload&#95;change&#95;under&#95;backpressure</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.10943270404823124 | not recorded |
| call | passed | 0.02632815414108336 | not recorded |
| teardown | passed | 0.11657506600022316 | not recorded |

</details>

<a id="case-45"></a>

<details><summary>C45 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;positive&#95;controls&#95;hold&#95;fire&#95;and&#95;redirect&#95;exemption</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07189353299327195 | not recorded |
| call | passed | 0.021363219944760203 | not recorded |
| teardown | passed | 0.10680508497171104 | not recorded |

</details>

<a id="case-46"></a>

<details><summary>C46 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;driver&#95;state&#95;and&#95;ownership&#95;controls</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07201731507666409 | not recorded |
| call | passed | 0.02998459804803133 | not recorded |
| teardown | passed | 0.09810127480886877 | not recorded |

</details>

<a id="case-47"></a>

<details><summary>C47 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;fixture&#95;lifecycle&#95;and&#95;cycle&#95;sampling</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07206643000245094 | not recorded |
| call | passed | 0.052609975915402174 | not recorded |
| teardown | passed | 0.09641623310744762 | not recorded |

</details>

<a id="case-48"></a>

<details><summary>C48 · PASS · tests/test&#95;lane&#95;sweep&#95;coverage.py::test&#95;sc&#95;alloc&#95;single&#95;lane&#95;sweep&#95;all36</summary>

- selftest: false; roles: —; scenario tags: SC-ALLOC-SPARSE
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.13108031591400504 | not recorded |
| call | passed | 1.3348369931336492 | not recorded |
| teardown | passed | 0.10432970314286649 | not recorded |

</details>

<a id="case-49"></a>

<details><summary>C49 · PASS · tests/test&#95;lane&#95;sweep&#95;coverage.py::test&#95;sc&#95;enq&#95;feedback&#95;lane&#95;sweep&#95;all36</summary>

- selftest: false; roles: —; scenario tags: SC-BANK-MOD3-ALL36
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.11937642097473145 | not recorded |
| call | passed | 8.730194413801655 | not recorded |
| teardown | passed | 0.11394883692264557 | not recorded |

</details>

<a id="case-50"></a>

<details><summary>C50 · PASS · tests/test&#95;native&#95;fixture&#95;selftest.py::test&#95;native&#95;dut&#95;fixture&#95;lifecycle</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.05847300495952368 | not recorded |
| call | passed | 0.0005383898969739676 | not recorded |
| teardown | passed | 0.09341395599767566 | not recorded |

</details>

<a id="case-51"></a>

<details><summary>C51 · PASS · tests/test&#95;owner&#95;bank&#95;order&#95;hold&#95;templates.py::test&#95;sc&#95;bank&#95;mod3&#95;all36</summary>

- selftest: false; roles: —; scenario tags: SC-BANK-MOD3-ALL36
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07644006283953786 | not recorded |
| call | passed | 0.4789870490785688 | not recorded |
| teardown | passed | 0.1054320849943906 | not recorded |

</details>

<a id="case-52"></a>

<details><summary>C52 · PASS · tests/test&#95;owner&#95;bank&#95;order&#95;hold&#95;templates.py::test&#95;sc&#95;bank&#95;parallel&#95;3lane</summary>

- selftest: false; roles: —; scenario tags: SC-BANK-PARALLEL-3LANE
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07604894088581204 | not recorded |
| call | passed | 0.1811063219793141 | not recorded |
| teardown | passed | 0.12161086802370846 | not recorded |

</details>

<a id="case-53"></a>

<details><summary>C53 · PASS · tests/test&#95;owner&#95;bank&#95;order&#95;hold&#95;templates.py::test&#95;sc&#95;cooldown&#95;threshold</summary>

- selftest: false; roles: —; scenario tags: SC-COOLDOWN-THRESHOLD
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09012142405845225 | not recorded |
| call | passed | 0.5109427999705076 | not recorded |
| teardown | passed | 0.12329071504063904 | not recorded |

</details>

<a id="case-54"></a>

<details><summary>C54 · PASS · tests/test&#95;owner&#95;bank&#95;order&#95;hold&#95;templates.py::test&#95;sc&#95;hold&#95;backpressure&#95;stable</summary>

- selftest: false; roles: —; scenario tags: SC-HOLD-BACKPRESSURE-STABLE
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07618803298100829 | not recorded |
| call | passed | 0.2187428988981992 | not recorded |
| teardown | passed | 0.10347681795246899 | not recorded |

</details>

<a id="case-55"></a>

<details><summary>C55 · PASS · tests/test&#95;owner&#95;bank&#95;order&#95;hold&#95;templates.py::test&#95;sc&#95;hold&#95;send&#95;and&#95;reload</summary>

- selftest: false; roles: —; scenario tags: SC-HOLD-SEND-AND-RELOAD
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07597802300006151 | not recorded |
| call | passed | 0.30039109801873565 | not recorded |
| teardown | passed | 0.11397701920941472 | not recorded |

</details>

<a id="case-56"></a>

<details><summary>C56 · PASS · tests/test&#95;owner&#95;bank&#95;order&#95;hold&#95;templates.py::test&#95;sc&#95;order&#95;age&#95;first&#95;alloc</summary>

- selftest: false; roles: —; scenario tags: SC-ORDER-AGE-FIRST-ALLOC
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.08207594696432352 | not recorded |
| call | passed | 1.3231014250777662 | not recorded |
| teardown | passed | 0.10598844406194985 | not recorded |

</details>

<a id="case-57"></a>

<details><summary>C57 · PASS · tests/test&#95;owner&#95;bank&#95;order&#95;hold&#95;templates.py::test&#95;sc&#95;order&#95;group&#95;priority</summary>

- selftest: false; roles: —; scenario tags: SC-ORDER-GROUP-PRIORITY
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07731343992054462 | not recorded |
| call | passed | 0.1794900931417942 | not recorded |
| teardown | passed | 1.2817218049895018 | not recorded |

</details>

<a id="case-58"></a>

<details><summary>C58 · PASS · tests/test&#95;owner&#95;bank&#95;order&#95;hold&#95;templates.py::test&#95;sc&#95;order&#95;window</summary>

- selftest: false; roles: —; scenario tags: SC-ORDER-WINDOW
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07618962088599801 | not recorded |
| call | passed | 0.4490987020544708 | not recorded |
| teardown | passed | 0.12222131993621588 | not recorded |

</details>

<a id="case-59"></a>

<details><summary>C59 · PASS · tests/test&#95;owner&#95;bank&#95;order&#95;hold&#95;templates.py::test&#95;sc&#95;owner&#95;refeedback&#95;age</summary>

- selftest: false; roles: —; scenario tags: SC-OWNER-REFEEDBACK-AGE
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07588125090114772 | not recorded |
| call | passed | 0.16305104899220169 | not recorded |
| teardown | passed | 0.1034887321293354 | not recorded |

</details>

<a id="case-60"></a>

<details><summary>C60 · PASS · tests/test&#95;payload&#95;redirect&#95;templates.py::test&#95;sc&#95;payload&#95;entrance&#95;flags</summary>

- selftest: false; roles: —; scenario tags: SC-PAYLOAD-ENTRANCE-FLAGS
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09627785603515804 | not recorded |
| call | passed | 0.6170024939347059 | not recorded |
| teardown | passed | 0.10500880400650203 | not recorded |

</details>

<a id="case-61"></a>

<details><summary>C61 · PASS · tests/test&#95;payload&#95;redirect&#95;templates.py::test&#95;sc&#95;recycle&#95;multi&#95;round</summary>

- selftest: false; roles: —; scenario tags: SC-RECYCLE-MULTI-ROUND
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07644881494343281 | not recorded |
| call | passed | 1.6169911578763276 | not recorded |
| teardown | passed | 0.11817750497721136 | not recorded |

</details>

<a id="case-62"></a>

<details><summary>C62 · PASS · tests/test&#95;payload&#95;redirect&#95;templates.py::test&#95;sc&#95;redirect&#95;cancel&#95;states</summary>

- selftest: false; roles: —; scenario tags: SC-REDIRECT-CANCEL-STATES
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07649988308548927 | not recorded |
| call | passed | 0.6256064460612833 | not recorded |
| teardown | passed | 0.10586396604776382 | not recorded |

</details>

<a id="case-63"></a>

<details><summary>C63 · PASS · tests/test&#95;payload&#95;redirect&#95;templates.py::test&#95;sc&#95;redirect&#95;release&#95;overlap</summary>

- selftest: false; roles: —; scenario tags: SC-REDIRECT-RELEASE-OVERLAP
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.12860573106445372 | not recorded |
| call | passed | 0.31842665700241923 | not recorded |
| teardown | passed | 0.1049756130669266 | not recorded |

</details>

<a id="case-64"></a>

<details><summary>C64 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;alloc&#95;contig&#95;refill</summary>

- selftest: false; roles: random; scenario tags: SC-ALLOC-CONTIG-REFILL
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07788950600661337 | not recorded |
| call | passed | 0.8360451890621334 | not recorded |
| teardown | passed | 0.11256936704739928 | not recorded |

</details>

<a id="case-65"></a>

<details><summary>C65 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;alloc&#95;sparse</summary>

- selftest: false; roles: random; scenario tags: SC-ALLOC-SPARSE
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07720568589866161 | not recorded |
| call | passed | 0.55958855105564 | not recorded |
| teardown | passed | 0.10936585487797856 | not recorded |

</details>

<a id="case-66"></a>

<details><summary>C66 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;hold&#95;backpressure&#95;payload</summary>

- selftest: false; roles: random; scenario tags: SC-HOLD-BACKPRESSURE-STABLE
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0772151630371809 | not recorded |
| call | passed | 0.5268657470587641 | not recorded |
| teardown | passed | 0.10527543700300157 | not recorded |

</details>

<a id="case-67"></a>

<details><summary>C67 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;hold&#95;send&#95;reload</summary>

- selftest: false; roles: random; scenario tags: SC-HOLD-SEND-AND-RELOAD
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07713732100091875 | not recorded |
| call | passed | 0.5846088149119169 | not recorded |
| teardown | passed | 0.10686518903821707 | not recorded |

</details>

<a id="case-68"></a>

<details><summary>C68 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;idle&#95;negative&#95;isolation</summary>

- selftest: false; roles: random; scenario tags: SC-IDLE-NEGATIVE-ISOLATION
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09672530181705952 | not recorded |
| call | passed | 0.2619991688989103 | not recorded |
| teardown | passed | 0.12901568203233182 | not recorded |

</details>

<a id="case-69"></a>

<details><summary>C69 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;owner&#95;lifecycle</summary>

- selftest: false; roles: random; scenario tags: SC-OWNER-LIFECYCLE
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.08360461285337806 | not recorded |
| call | passed | 0.3278510731179267 | not recorded |
| teardown | passed | 0.10744040017016232 | not recorded |

</details>

<a id="case-70"></a>

<details><summary>C70 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;parallel&#95;3lane&#95;backpressure</summary>

- selftest: false; roles: random; scenario tags: SC-BANK-PARALLEL-3LANE
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07711159018799663 | not recorded |
| call | passed | 0.7490376050118357 | not recorded |
| teardown | passed | 0.10617145011201501 | not recorded |

</details>

<a id="case-71"></a>

<details><summary>C71 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;payload&#95;entrance&#95;flags</summary>

- selftest: false; roles: random; scenario tags: SC-PAYLOAD-ENTRANCE-FLAGS
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07795623107813299 | not recorded |
| call | passed | 0.41763925598934293 | not recorded |
| teardown | passed | 0.12640669499523938 | not recorded |

</details>

<a id="case-72"></a>

<details><summary>C72 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;payload&#95;scalar</summary>

- selftest: false; roles: random; scenario tags: SC-PAYLOAD-SCALAR
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07759439619258046 | not recorded |
| call | passed | 0.2718833719845861 | not recorded |
| teardown | passed | 0.11391244689002633 | not recorded |

</details>

<a id="case-73"></a>

<details><summary>C73 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;payload&#95;vector</summary>

- selftest: false; roles: random; scenario tags: SC-PAYLOAD-VECTOR
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.14888585289008915 | not recorded |
| call | passed | 0.2963980019558221 | not recorded |
| teardown | passed | 0.11118762800469995 | not recorded |

</details>

<a id="case-74"></a>

<details><summary>C74 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;recycle&#95;multi&#95;round</summary>

- selftest: false; roles: random; scenario tags: SC-RECYCLE-MULTI-ROUND
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.08028538199141622 | not recorded |
| call | passed | 0.9679458208847791 | not recorded |
| teardown | passed | 0.10981528391130269 | not recorded |

</details>

<a id="case-75"></a>

<details><summary>C75 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;redirect&#95;cancel&#95;states</summary>

- selftest: false; roles: random; scenario tags: SC-REDIRECT-CANCEL-STATES
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07703844900242984 | not recorded |
| call | passed | 0.15771017502993345 | not recorded |
| teardown | passed | 1.3380864521022886 | not recorded |

</details>

<a id="case-76"></a>

<details><summary>C76 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;redirect&#95;release&#95;overlap</summary>

- selftest: false; roles: random; scenario tags: SC-REDIRECT-RELEASE-OVERLAP
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.08173359208740294 | not recorded |
| call | passed | 0.16052689007483423 | not recorded |
| teardown | passed | 0.12132494896650314 | not recorded |

</details>

<a id="case-77"></a>

<details><summary>C77 · PASS · tests/test&#95;reset&#95;capacity&#95;alloc&#95;templates.py::test&#95;sc&#95;alloc&#95;contig&#95;refill</summary>

- selftest: false; roles: —; scenario tags: SC-ALLOC-CONTIG-REFILL
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.11415270692668855 | not recorded |
| call | passed | 0.49896022002212703 | not recorded |
| teardown | passed | 0.10875133890658617 | not recorded |

</details>

<a id="case-78"></a>

<details><summary>C78 · PASS · tests/test&#95;reset&#95;capacity&#95;alloc&#95;templates.py::test&#95;sc&#95;capacity&#95;full36</summary>

- selftest: false; roles: —; scenario tags: SC-CAPACITY-FULL36
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07825443893671036 | not recorded |
| call | passed | 0.5442843521013856 | not recorded |
| teardown | passed | 0.10751840798184276 | not recorded |

</details>

<a id="case-79"></a>

<details><summary>C79 · PASS · tests/test&#95;reset&#95;capacity&#95;alloc&#95;templates.py::test&#95;sc&#95;reset&#95;idle</summary>

- selftest: false; roles: —; scenario tags: SC-RESET-IDLE
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.08759697410278022 | not recorded |
| call | passed | 0.14001016202382743 | not recorded |
| teardown | passed | 0.1073879620525986 | not recorded |

</details>

<a id="case-80"></a>

<details><summary>C80 · PASS · tests/test&#95;reset&#95;capacity&#95;alloc&#95;templates.py::test&#95;sc&#95;reset&#95;outstanding</summary>

- selftest: false; roles: —; scenario tags: SC-RESET-OUTSTANDING
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.08013750007376075 | not recorded |
| call | passed | 18.541627044091 | not recorded |
| teardown | passed | 0.109369802987203 | not recorded |

</details>

<a id="case-81"></a>

<details><summary>C81 · PASS · tests/test&#95;special&#95;status&#95;idle&#95;templates.py::test&#95;sc&#95;idle&#95;empty</summary>

- selftest: false; roles: —; scenario tags: SC-IDLE-EMPTY
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09629548201337457 | not recorded |
| call | passed | 0.2130795130506158 | not recorded |
| teardown | passed | 0.1200561011210084 | not recorded |

</details>

<a id="case-82"></a>

<details><summary>C82 · PASS · tests/test&#95;special&#95;status&#95;idle&#95;templates.py::test&#95;sc&#95;idle&#95;negative&#95;isolation</summary>

- selftest: false; roles: —; scenario tags: SC-IDLE-NEGATIVE-ISOLATION
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07894730498082936 | not recorded |
| call | passed | 0.23586216499097645 | not recorded |
| teardown | passed | 0.10342929908074439 | not recorded |

</details>

<a id="case-83"></a>

<details><summary>C83 · PASS · tests/test&#95;special&#95;status&#95;idle&#95;templates.py::test&#95;sc&#95;special&#95;entry&#95;exit</summary>

- selftest: false; roles: —; scenario tags: SC-SPECIAL-ENTRY-EXIT
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07797094294801354 | not recorded |
| call | passed | 86.40813020383939 | not recorded |
| teardown | passed | 0.11767727811820805 | not recorded |

</details>

<a id="case-84"></a>

<details><summary>C84 · PASS · tests/test&#95;special&#95;status&#95;idle&#95;templates.py::test&#95;sc&#95;special&#95;request&#95;ctm</summary>

- selftest: false; roles: —; scenario tags: SC-SPECIAL-REQUEST-CTM
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07759658200666308 | not recorded |
| call | passed | 17.390690175117925 | not recorded |
| teardown | passed | 0.1300443559885025 | not recorded |

</details>

<a id="case-85"></a>

<details><summary>C85 · PASS · tests/test&#95;special&#95;status&#95;idle&#95;templates.py::test&#95;sc&#95;special&#95;selection&#95;limit</summary>

- selftest: false; roles: —; scenario tags: SC-SPECIAL-SELECTION-LIMIT
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07693644799292088 | not recorded |
| call | passed | 17.373709982959554 | not recorded |
| teardown | passed | 0.10756841883994639 | not recorded |

</details>

<a id="case-86"></a>

<details><summary>C86 · PASS · tests/test&#95;special&#95;status&#95;idle&#95;templates.py::test&#95;sc&#95;status&#95;credit</summary>

- selftest: false; roles: —; scenario tags: SC-STATUS-CREDIT
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.08399129216559231 | not recorded |
| call | passed | 0.5026169340126216 | not recorded |
| teardown | passed | 0.12375381705351174 | not recorded |

</details>

<a id="case-87"></a>

<details><summary>C87 · PASS · tests/test&#95;special&#95;status&#95;idle&#95;templates.py::test&#95;sc&#95;status&#95;occupancy</summary>

- selftest: false; roles: —; scenario tags: SC-STATUS-OCCUPANCY
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.10869885399006307 | not recorded |
| call | passed | 0.8199400699231774 | not recorded |
| teardown | passed | 1.3640922149643302 | not recorded |

</details>

<a id="case-88"></a>

<details><summary>C88 · PASS · tests/test&#95;special&#95;status&#95;idle&#95;templates.py::test&#95;sc&#95;status&#95;perf</summary>

- selftest: false; roles: —; scenario tags: SC-STATUS-PERF
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07815286098048091 | not recorded |
| call | passed | 0.8519951670896262 | not recorded |
| teardown | passed | 0.11764491791836917 | not recorded |

</details>

<a id="case-89"></a>

<details><summary>C89 · PASS · tests/test&#95;static&#95;candidates.py::test&#95;static&#95;alloc&#95;stale&#95;blocking&#95;not&#95;observable</summary>

- selftest: false; roles: —; scenario tags: SC-OWNER-LIFECYCLE
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07901817304082215 | not recorded |
| call | passed | 0.35890189092606306 | not recorded |
| teardown | passed | 0.1307325609959662 | not recorded |

</details>

<a id="case-90"></a>

<details><summary>C90 · FAIL · tests/test&#95;static&#95;candidates.py::test&#95;static&#95;s1&#95;same&#95;slot&#95;refeed&#95;payload&#95;stable</summary>

- selftest: false; roles: —; scenario tags: SC-HOLD-BACKPRESSURE-STABLE
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation
- Associated issues: [docs/bugs/open/BUG-001-CASE-001-背压保持期间同槽重反馈改变replay-payload/report.md](bugs/open/BUG-001-CASE-001-%E8%83%8C%E5%8E%8B%E4%BF%9D%E6%8C%81%E6%9C%9F%E9%97%B4%E5%90%8C%E6%A7%BD%E9%87%8D%E5%8F%8D%E9%A6%88%E6%94%B9%E5%8F%98replay-payload/report.md)

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07698437292128801 | not recorded |
| call | failed | 0.07912134914658964 | not recorded |
| teardown | passed | 0.1047793640755117 | not recorded |

**call failure:** env = &lt;env.agent.LoadQueueReplayEnv object at 0x7c9a5492ecc0&gt;<br><br>    @pytest.mark.scenario(&quot;SC-HOLD-BACKPRESSURE-STABLE&quot;)<br>    async def test&#95;static&#95;s1&#95;same&#95;slot&#95;refeed&#95;payload&#95;stable(env):<br>        &quot;&quot;&quot;S-S1-PAYLOAD-HOLD-6: same-slot need&#95;rep=1 feedback while s1 is held.<br>    <br>        Legal precondition p … (see cases.json) … &quot;<br>                            f&quot;{previous.outputs&#91;port&#93;}, current={current.outputs&#91;port&#93;}&quot;<br>                        )<br>E                       checker.LqrCheckerError: cycle 8: lane 0 payload &&#35;x27;io&#95;replay&#95;0&#95;bits&#95;vaddr&&#35;x27; changed under backpressure: previous=64, current=136<br><br>checker.py:162: LqrCheckerError

</details>

<a id="case-91"></a>

<details><summary>C91 · PASS · tests/test&#95;transaction&#95;api&#95;selftest.py::test&#95;ledger&#95;distinguishes&#95;offered&#95;accepted&#95;response&#95;and&#95;completion</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07322342996485531 | not recorded |
| call | passed | 0.022209139075130224 | not recorded |
| teardown | passed | 0.09860215801745653 | not recorded |

</details>

<a id="case-92"></a>

<details><summary>C92 · PASS · tests/test&#95;transaction&#95;api&#95;selftest.py::test&#95;minimal&#95;legal&#95;transaction&#95;independent&#95;expected&#95;payload</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00011346186511218548 | not recorded |
| call | passed | 0.00027654203586280346 | not recorded |
| teardown | passed | 0.00010008411481976509 | not recorded |

</details>

<a id="case-93"></a>

<details><summary>C93 · PASS · tests/test&#95;transaction&#95;api&#95;selftest.py::test&#95;replay&#95;payload&#95;comparison&#95;rejects&#95;single&#95;field&#95;errors</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00013879616744816303 | not recorded |
| call | passed | 0.00040573603473603725 | not recorded |
| teardown | passed | 9.842310100793839e-05 | not recorded |

</details>

<a id="case-94"></a>

<details><summary>C94 · PASS · tests/test&#95;transaction&#95;api&#95;selftest.py::test&#95;strict&#95;transaction&#95;fields&#95;and&#95;legal&#95;domain</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00037316279485821724 | not recorded |
| call | passed | 0.0014033929910510778 | not recorded |
| teardown | passed | 0.00011037802323698997 | not recorded |

</details>

<a id="case-95"></a>

<details><summary>C95 · PASS · tests/test&#95;transaction&#95;api&#95;selftest.py::test&#95;transaction&#95;api&#95;real&#95;env&#95;controls</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 404775; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueReplay; source: /home/piyan/XS/workspace/output/task-000034/workspace/ut&#95;project/dut/LoadQueueReplay/&#95;&#95;init&#95;&#95;.py; matching build IDs: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07402152009308338 | not recorded |
| call | passed | 0.07282404601573944 | not recorded |
| teardown | passed | 0.09956170292571187 | not recorded |

</details>

### Run provenance and original artifacts

- Recorded runtime: python: /home/piyan/.venvs/ucagent/bin/python; toffee&#95;module: /home/piyan/.venvs/ucagent/lib/python3.12/site-packages/toffee/&#95;&#95;init&#95;&#95;.py; toffee&#95;version: 2.4.1; xcomm&#95;version: 2.1.0
- Recorded selection: keyword: ; markers: ; targets: tests
- Recorded exit code: 1 (not a hardware verdict)
- Source-map identity: files: 61; sha256: e82bfb316a88ea1f37b732af26580632a2a53db8ef495929fec43d23ee0e316b
- Receipt signature: edf36839234749a2e4bfb40b6d45befd3e98bc12c8eec1bd58eb45a8247127ab

The receipt and manifest retain source hashes and build identities. Equal requested or declared seeds do not establish identical native stimulus across versions.

- [results/20261226T020915Z-32bcc142/cases.json](../results/20261226T020915Z-32bcc142/cases.json)
- [results/20261226T020915Z-32bcc142/junit.xml](../results/20261226T020915Z-32bcc142/junit.xml)
- [results/20261226T020915Z-32bcc142/manifest.json](../results/20261226T020915Z-32bcc142/manifest.json)
- [results/20261226T020915Z-32bcc142/receipt.json](../results/20261226T020915Z-32bcc142/receipt.json)
- [results/20261226T020915Z-32bcc142/stderr.log](../results/20261226T020915Z-32bcc142/stderr.log)
- [results/20261226T020915Z-32bcc142/stdout.log](../results/20261226T020915Z-32bcc142/stdout.log)

<!-- toffee-ut-summary:end -->
