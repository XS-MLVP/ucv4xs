
# Verification report

## 当前结论

本交付报告对应 MissQueue Toffee UT 当前签名完整运行 `results/20261225T141903Z-63ce7a9c`（full_selection=true，seed=17，91 个 pytest nodeid：80 PASS / 0 FAIL / 11 UNCERTAIN）。当前无失败 nodeid，因此未创建 `docs/bugs/open` CASE 目录，也未生成缺陷报告（issue 记录数为 0）；历史 `test_probe.py` 等早期探索运行中的 FAIL 不属于当前签名全量，保留历史原义，未改写成 PASS。

- 实际验收范围：MissQueue 公开顶层端口单元验证（4 个 queryMQ 口、两通道 Acquire/Grant/Finish、MainPipe 安装/refill_info/确认输入、CMO、probe/replace/store_block、容量与 store 状态），覆盖 15 个 behavior_groups、24 条 requirements、30 条 checkpoints 及 52 个 active 场景；不读内部信号。document_mode=derive、documents={}，所有 requirements/checkpoints 仍为 inferred/open，无 confirmed 独立输入文档。
- 已知 gap 与未证明范围：11 个 UNCERTAIN 用例为 `@pytest.mark.uncertain` deferred/open 观察（S-WBQ-BLOCK-CONTRACT、S-RELEASE-SUBSET-COMBOS、S-RELEASE-AMO-VS-NONAMO、S-ALLOC-LOWEST-AFTER-FREE、S-PROBE-REPLACE-CONFLICT、S-STORE-BLOCK-CONTRACT、S-RESET-INFLIGHT ×3、S-CANCEL-REQUEST ×2），仅执行合法激励并记录快照/协议不变量，不计 PASS；OBS-RESP0/OBS-MERGED 观察缺口持续存在；open 合同包括 MQ-RELEASE、MQ-RESET、MQ-PROBE-REPLACE、MQ-STORE-BLOCK、MQ-FULL、MQ-WBQ-BLOCK、MQ-OCCUPY、MQ-OOS-IDLE；出域范围包括 prefetch、L2 hint、WFI、forward、BtoT occupy_fail 与 OOS bypass。静态候选 14 项：1 ruled-out、2 out-of-domain、11 unconfirmed、0 rtl。
- 覆盖要求/采集/复核：功能覆盖要求 15 个 covergroup 全部 goal_met（overall 100%，covered=true，已由 `functional-coverage.json` 核对）；原生覆盖要求已启用且已采集并复核，当前审阅 state=complete、gaps=[]：line 1273/1326 raw 96.00%（effective 100%，53 justified，阈值 99% met）、branch 145/156 raw 92.95%（effective 100%，11 justified，阈值 99% met）、toggle 21632/23386 raw 92.50%（effective 99.58%，1662 justified，92 optional，阈值 90% met）。
- 设施状态：环境自检 20 个 selftest 用例全部 PASS，bundle 映射、fixture 接线、checker 负对照与事务 API 自检均通过；当前全量无设施错误、无 FAIL。
- 下一步：需要负责人提供独立权威规格/接口合同（尤其 MQ-RELEASE、MQ-RESET、MQ-PROBE-REPLACE、MQ-STORE-BLOCK、MQ-FULL、MQ-WBQ-BLOCK 与 OBS-RESP0/OBS-MERGED 导出范围），将 inferred/open 需求转为 confirmed 后补充定向 oracle 与复验；在此之前交付状态保持 INCOMPLETE，不宣称硬件 PASS 或 RTL 根因已确认。

<!-- toffee-ut-summary:start -->

## ToffeeUT result

**Delivery status: INCOMPLETE**

- Run: [results/20261225T141903Z-63ce7a9c](../results/20261225T141903Z-63ce7a9c)
- Full selection: true; requested seed: 17
- Full machine evidence: [delivery-summary.json](delivery-summary.json)

Counts are exact pytest nodeids. Non-selftest means functional-candidate selection, not proof of implementation or checking. Exit code 0 and coverage hits are not hardware PASS.

| Case population | Total | Raw outcomes |
|---|---:|---|
| all | 91 | PASS: 80; UNCERTAIN: 11 |
| functional | 71 | PASS: 60; UNCERTAIN: 11 |
| selftest | 20 | PASS: 20 |

### Scope and evidence gaps

- Unconfirmed requirements: MQ-IF-READY, MQ-RESET, MQ-ALLOC, MQ-ACQUIRE, MQ-CHANNEL, MQ-MERGE, MQ-MERGE-MULTI, MQ-STORE-PERM, MQ-STORE-DATA, MQ-AMO-BTOT, MQ-REFILL, MQ-REFILL-INFO, MQ-REFILL-ERROR, MQ-FINISH, MQ-RELEASE, MQ-REUSE, MQ-PROBE-REPLACE, MQ-STORE-BLOCK, MQ-CMO, MQ-STORE-FLAG, MQ-FULL, MQ-WBQ-BLOCK, MQ-OCCUPY, MQ-OOS-IDLE
- Scope exclusions: S-RESET-INFLIGHT, S-CANCEL-REQUEST, S-ALLOC-LOWEST-AFTER-FREE, S-MULTI-PREFETCH-LEADER, S-REFILL-L2HINT-TRIGGER, S-REFILL-INFO-PREFETCH-LATENCY, S-RELEASE-SUBSET-COMBOS, S-RELEASE-AMO-VS-NONAMO, S-PROBE-REPLACE-CONFLICT, S-STORE-BLOCK-CONTRACT, S-FULL-16-CONTRACT, S-WBQ-BLOCK-CONTRACT, S-OCCUPY-OUT-OF-DOMAIN, S-OOS-IDLE-MONITOR, static:S-STORE-INTO-LOAD-OWNER, static:S-PROBE-GRANTFIRST, static:S-FINISH-FIRST-BEAT, static:S-RELEASE-AMO-VS-NONAMO, static:S-CMO-OPCODE3, static:S-CMO-RESP-TRIM, static:S-CMO-ADDR-TRUNC, static:S-RESP0-MISSING, static:S-SAMECYCLE-COH, static:S-ASSERTS-STRIPPED, static:S-ARB-FIXED-PRIORITY, static:S-MSHR-STORE-EMPTY-PIPE, static:S-FULL-RESERVE-DIFF
- Static candidates: id: S-STORE-MERGE-DATA; source: MissQueue/MissEntry.sv; status: ruled-out, id: S-STORE-INTO-LOAD-OWNER; source: MissQueue/MissEntry.sv; status: unconfirmed, id: S-PROBE-GRANTFIRST; source: MissQueue/MissEntry.sv; status: unconfirmed, id: S-FINISH-FIRST-BEAT; source: MissQueue/MissEntry.sv; status: unconfirmed, id: S-RELEASE-AMO-VS-NONAMO; source: MissQueue/MissEntry.sv; status: unconfirmed, id: S-CMO-OPCODE3; source: MissQueue/CMOUnit.sv; status: unconfirmed, id: S-CMO-RESP-TRIM; source: MissQueue/MissQueue.sv; status: unconfirmed, id: S-CMO-ADDR-TRUNC; source: MissQueue/CMOUnit.sv; status: unconfirmed, id: S-RESP0-MISSING; source: MissQueue/MissQueue.sv; status: unconfirmed, id: S-SAMECYCLE-COH; source: MissQueue/MissQueue.sv; status: unconfirmed, id: S-ASSERTS-STRIPPED; source: MissQueue/MissQueue.scala; status: out-of-domain, id: S-ARB-FIXED-PRIORITY; source: MissQueue/Arbiter16&#95;MainPipeReq.sv; status: unconfirmed, id: S-MSHR-STORE-EMPTY-PIPE; source: MissQueue/MissQueue.sv; status: unconfirmed, id: S-FULL-RESERVE-DIFF; source: MissQueue/MissQueue.sv; status: out-of-domain

Functional coverage target met: true. Native coverage required: true; review state: complete.

| Native metric | Collection | Hit / found | Zero points | Raw | Effective | Justified | Optional gaps | Target |
|---|---|---:|---:|---:|---:|---:|---:|---|
| line | collected | 1273 / 1326 | 53 | 96.00% | 100.00% | 53 | 0 | 99% (met) |
| branch | collected | 145 / 156 | 11 | 92.95% | 100.00% | 11 | 0 | 99% (met) |
| toggle | collected | 21632 / 23386 | 1754 | 92.50% | 99.58% | 1662 | 92 | 90% (met) |

Coverage artifacts: [/home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/results/20261225T141903Z-63ce7a9c/functional-coverage.json](../results/20261225T141903Z-63ce7a9c/functional-coverage.json); [/home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/results/20261225T141903Z-63ce7a9c/coverage.html](../results/20261225T141903Z-63ce7a9c/coverage.html); [/home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/results/20261225T141903Z-63ce7a9c/native/217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76/coverage.dat](../results/20261225T141903Z-63ce7a9c/native/217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76/coverage.dat)

### Scenario-to-case traceability

Each row is a planned contract. Matches are non-selftest cases with a tagged, passed/failed call phase, not proof of native execution or field checking. Raw outcomes are not requirement verdicts; rows can share nodeids.

Maintained contracts: [design](spec/design/MissQueue.md); [verification](spec/verification/MissQueue.md); [manual reviews](reviews).

| Scenario | Requirement / basis | Source | Scope / reason | Call-phase cases | Raw outcomes |
|---|---|---|---|---|---|
| S-ACQ-BACKPRESSURE | MQ-ACQUIRE / inferred | [MissQueue/design&#95;&#95;functional-points-miss-queue.md&#35;MQ-FP-001](../../MissQueue/design__functional-points-miss-queue.md#MQ-FP-001) | active | [C1](#case-1), [C52](#case-52) | PASS: 2 |
| S-ACQ-FIELDS-LOAD | MQ-ACQUIRE / inferred | [MissQueue/design&#95;&#95;functional-points-miss-queue.md&#35;MQ-FP-001](../../MissQueue/design__functional-points-miss-queue.md#MQ-FP-001) | active | [C6](#case-6), [C49](#case-49), [C52](#case-52) | PASS: 3 |
| S-ACQ-FIELDS-STORE-AMO | MQ-ACQUIRE / inferred | [MissQueue/design&#95;&#95;functional-points-miss-queue.md&#35;MQ-FP-001](../../MissQueue/design__functional-points-miss-queue.md#MQ-FP-001) | active | [C47](#case-47), [C50](#case-50), [C57](#case-57) | PASS: 3 |
| S-ACQ-NO-DUP | MQ-ACQUIRE / inferred | [MissQueue/design&#95;&#95;functional-points-miss-queue.md&#35;MQ-FP-001](../../MissQueue/design__functional-points-miss-queue.md#MQ-FP-001) | active | [C2](#case-2), [C53](#case-53), [C54](#case-54) | PASS: 3 |
| S-ALLOC-BITMAP-SWEEP | MQ-ALLOC / inferred | [MissQueue/design&#95;&#95;functional-points-miss-queue.md&#35;MQ-FP-001](../../MissQueue/design__functional-points-miss-queue.md#MQ-FP-001) | active | [C47](#case-47), [C49](#case-49), [C58](#case-58) | PASS: 3 |
| S-ALLOC-CONSEC-MULTI | MQ-ALLOC / inferred | [MissQueue/design&#95;&#95;functional-points-miss-queue.md&#35;MQ-FP-001](../../MissQueue/design__functional-points-miss-queue.md#MQ-FP-001) | active | [C4](#case-4) | PASS: 1 |
| S-ALLOC-LOWEST-AFTER-FREE | MQ-ALLOC / inferred | [MissQueue/design&#95;&#95;functional-points-miss-queue.md&#35;MQ-FP-001](../../MissQueue/design__functional-points-miss-queue.md#MQ-FP-001) | deferred / 依赖 MQ-RELEASE 的 open 释放合同（释放生效条件未确认）；需负责人澄清后补定向比较。 | [C21](#case-21) | UNCERTAIN: 1 |
| S-ALLOC-SAME-CYCLE | MQ-ALLOC / inferred | [MissQueue/design&#95;&#95;functional-points-miss-queue.md&#35;MQ-FP-001](../../MissQueue/design__functional-points-miss-queue.md#MQ-FP-001) | active | [C10](#case-10), [C54](#case-54) | PASS: 2 |
| S-ALLOC-SINGLE | MQ-ALLOC / inferred | [MissQueue/design&#95;&#95;functional-points-miss-queue.md&#35;MQ-FP-001](../../MissQueue/design__functional-points-miss-queue.md#MQ-FP-001) | active | [C6](#case-6), [C52](#case-52) | PASS: 2 |
| S-AMO-FIELDS | MQ-AMO-BTOT / inferred | [MissQueue/design&#95;&#95;functional-points-miss-queue.md&#35;MQ-FP-003](../../MissQueue/design__functional-points-miss-queue.md#MQ-FP-003) | active | [C50](#case-50), [C59](#case-59) | PASS: 2 |
| S-BTOT-WAY | MQ-AMO-BTOT / inferred | [MissQueue/design&#95;&#95;functional-points-miss-queue.md&#35;MQ-FP-003](../../MissQueue/design__functional-points-miss-queue.md#MQ-FP-003) | active | [C49](#case-49), [C50](#case-50), [C60](#case-60) | PASS: 3 |
| S-CANCEL-REQUEST | MQ-RESET / open | [pending-owner-confirmation](../../pending-owner-confirmation) | deferred / cancel 语义在 MQ-RESET/MQ-IF-READY 为 open；需接口负责人确认合法取消点与拒绝语义。 | [C22](#case-22), [C23](#case-23) | UNCERTAIN: 2 |
| S-CHANNEL-PAIR | MQ-CHANNEL / inferred | [MissQueue/design&#95;&#95;functional-points-miss-queue.md&#35;MQ-FP-009](../../MissQueue/design__functional-points-miss-queue.md#MQ-FP-009) | active | [C3](#case-3), [C54](#case-54), [C55](#case-55) | PASS: 3 |
| S-CMO-ACK-ERROR | MQ-CMO / inferred | [MissQueue/design&#95;&#95;functional-points-miss-queue.md&#35;MQ-FP-008](../../MissQueue/design__functional-points-miss-queue.md#MQ-FP-008) | active | [C51](#case-51), [C61](#case-61) | PASS: 2 |
| S-CMO-BACKPRESSURE | MQ-CMO / inferred | [MissQueue/design&#95;&#95;functional-points-miss-queue.md&#35;MQ-FP-008](../../MissQueue/design__functional-points-miss-queue.md#MQ-FP-008) | active | [C51](#case-51), [C62](#case-62) | PASS: 2 |
| S-CMO-CHANNEL-PAIR | MQ-CMO / inferred | [MissQueue/design&#95;&#95;functional-points-miss-queue.md&#35;MQ-FP-008](../../MissQueue/design__functional-points-miss-queue.md#MQ-FP-008) | active | [C48](#case-48), [C51](#case-51), [C63](#case-63) | PASS: 3 |
| S-CMO-OPCODES | MQ-CMO / inferred | [MissQueue/design&#95;&#95;functional-points-miss-queue.md&#35;MQ-FP-008](../../MissQueue/design__functional-points-miss-queue.md#MQ-FP-008) | active | [C48](#case-48), [C51](#case-51), [C64](#case-64) | PASS: 3 |
| S-FINISH-BACKPRESSURE | MQ-FINISH / inferred | [MissQueue/design&#95;&#95;functional-points-miss-queue.md&#35;MQ-FP-005](../../MissQueue/design__functional-points-miss-queue.md#MQ-FP-005) | active | [C55](#case-55), [C65](#case-65) | PASS: 2 |
| S-FINISH-ONCE | MQ-FINISH / inferred | [MissQueue/design&#95;&#95;functional-points-miss-queue.md&#35;MQ-FP-005](../../MissQueue/design__functional-points-miss-queue.md#MQ-FP-005) | active | [C55](#case-55), [C66](#case-66) | PASS: 2 |
| S-FINISH-SINK-SAME-CHANNEL | MQ-FINISH / inferred | [MissQueue/design&#95;&#95;functional-points-miss-queue.md&#35;MQ-FP-005](../../MissQueue/design__functional-points-miss-queue.md#MQ-FP-005) | active | [C3](#case-3), [C7](#case-7), [C55](#case-55) | PASS: 3 |
| S-FULL-16-CONTRACT | MQ-FULL / open | [pending-owner-confirmation](../../pending-owner-confirmation) | deferred / MQ-FULL open，io&#95;full 语义仅 RTL 推断未确认；需负责人提供接口合同。 | No matching call-phase candidates recorded | — |
| S-IF-READY-BASIC | MQ-IF-READY / inferred | [MissQueue/MissQueue.sv](../../MissQueue/MissQueue.sv) | active | [C54](#case-54), [C67](#case-67) | PASS: 2 |
| S-IF-READY-PORT0-INDIRECT | MQ-IF-READY / inferred | [MissQueue/MissQueue.sv](../../MissQueue/MissQueue.sv) | active | [C68](#case-68) | PASS: 1 |
| S-MERGE-ALIAS-MISS | MQ-MERGE / inferred | [MissQueue/design&#95;&#95;functional-points-miss-queue.md&#35;MQ-FP-002](../../MissQueue/design__functional-points-miss-queue.md#MQ-FP-002) | active | [C53](#case-53), [C69](#case-69) | PASS: 2 |
| S-MERGE-AMO-NOMERGE | MQ-MERGE / inferred | [MissQueue/design&#95;&#95;functional-points-miss-queue.md&#35;MQ-FP-002](../../MissQueue/design__functional-points-miss-queue.md#MQ-FP-002) | active | [C53](#case-53), [C70](#case-70) | PASS: 2 |
| S-MERGE-BLOCK-MISS | MQ-MERGE / inferred | [MissQueue/design&#95;&#95;functional-points-miss-queue.md&#35;MQ-FP-002](../../MissQueue/design__functional-points-miss-queue.md#MQ-FP-002) | active | [C53](#case-53), [C71](#case-71) | PASS: 2 |
| S-MERGE-LOAD-HIT | MQ-MERGE / inferred | [MissQueue/design&#95;&#95;functional-points-miss-queue.md&#35;MQ-FP-002](../../MissQueue/design__functional-points-miss-queue.md#MQ-FP-002) | active | [C8](#case-8), [C49](#case-49), [C53](#case-53) | PASS: 3 |
| S-MERGE-PORT0-INDIRECT | MQ-MERGE / inferred | [MissQueue/design&#95;&#95;functional-points-miss-queue.md&#35;MQ-FP-002](../../MissQueue/design__functional-points-miss-queue.md#MQ-FP-002) | active | [C72](#case-72) | PASS: 1 |
| S-MERGE-STORE-HIT | MQ-MERGE / inferred | [MissQueue/design&#95;&#95;functional-points-miss-queue.md&#35;MQ-FP-002](../../MissQueue/design__functional-points-miss-queue.md#MQ-FP-002) | active | [C56](#case-56), [C73](#case-73) | PASS: 2 |
| S-MERGE-WINDOW-CLOSED | MQ-MERGE / inferred | [MissQueue/design&#95;&#95;functional-points-miss-queue.md&#35;MQ-FP-002](../../MissQueue/design__functional-points-miss-queue.md#MQ-FP-002) | active | [C49](#case-49), [C53](#case-53), [C74](#case-74) | PASS: 3 |
| S-MULTI-INCOMPATIBLE-NOMERGE | MQ-MERGE-MULTI / inferred | [MissQueue/design&#95;&#95;functional-points-miss-queue.md&#35;MQ-FP-002](../../MissQueue/design__functional-points-miss-queue.md#MQ-FP-002) | active | [C75](#case-75) | PASS: 1 |
| S-MULTI-LEADER-FOLLOWER | MQ-MERGE-MULTI / inferred | [MissQueue/design&#95;&#95;functional-points-miss-queue.md&#35;MQ-FP-002](../../MissQueue/design__functional-points-miss-queue.md#MQ-FP-002) | active | [C76](#case-76) | PASS: 1 |
| S-MULTI-PORT0-ACCT | MQ-MERGE-MULTI / inferred | [MissQueue/design&#95;&#95;functional-points-miss-queue.md&#35;MQ-FP-002](../../MissQueue/design__functional-points-miss-queue.md#MQ-FP-002) | active | [C77](#case-77) | PASS: 1 |
| S-MULTI-PREFETCH-LEADER | MQ-MERGE-MULTI / inferred | [MissQueue/design&#95;&#95;functional-points-miss-queue.md&#35;MQ-FP-002](../../MissQueue/design__functional-points-miss-queue.md#MQ-FP-002) | out-of-domain / prefetch 源（source≥3）及其 producer 合同本轮出域；由 DCache 顶层/后续配置承接。 | No matching call-phase candidates recorded | — |
| S-OCCUPY-OUT-OF-DOMAIN | MQ-OCCUPY / open | [pending-owner-confirmation](../../pending-owner-confirmation) | out-of-domain / MQ-OCCUPY open 且 LoadPipe occupy&#95;fail 归 DCache 顶层承接；本层只记录端口关系。 | No matching call-phase candidates recorded | — |
| S-OOS-IDLE-MONITOR | MQ-OOS-IDLE / open | [pending-owner-confirmation](../../pending-owner-confirmation) | out-of-domain / MQ-OOS-IDLE open，producer 合同未确认；旁路输出仅监控并由 DCache 顶层/后续配置承接。 | No matching call-phase candidates recorded | — |
| S-PROBE-REPLACE-CONFLICT | MQ-PROBE-REPLACE / open | [pending-owner-confirmation](../../pending-owner-confirmation) | deferred / MQ-PROBE-REPLACE open，文档最后一拍与 RTL w&#95;grantfirst/地址匹配且覆盖范围冲突；需负责人澄清。 | [C24](#case-24) | UNCERTAIN: 1 |
| S-REFILL-ASSEMBLY | MQ-REFILL / inferred | [MissQueue/design&#95;&#95;functional-points-miss-queue.md&#35;MQ-FP-004](../../MissQueue/design__functional-points-miss-queue.md#MQ-FP-004) | active | [C47](#case-47), [C52](#case-52), [C78](#case-78) | PASS: 3 |
| S-REFILL-BACKPRESSURE | MQ-REFILL / inferred | [MissQueue/design&#95;&#95;functional-points-miss-queue.md&#35;MQ-FP-004](../../MissQueue/design__functional-points-miss-queue.md#MQ-FP-004) | active | [C52](#case-52), [C79](#case-79) | PASS: 2 |
| S-REFILL-ERR-CORRUPT | MQ-REFILL-ERROR / inferred | [MissQueue/design&#95;&#95;functional-points-miss-queue.md&#35;MQ-FP-005](../../MissQueue/design__functional-points-miss-queue.md#MQ-FP-005) | active | [C55](#case-55), [C80](#case-80) | PASS: 2 |
| S-REFILL-ERR-DENIED | MQ-REFILL-ERROR / inferred | [MissQueue/design&#95;&#95;functional-points-miss-queue.md&#35;MQ-FP-005](../../MissQueue/design__functional-points-miss-queue.md#MQ-FP-005) | active | [C55](#case-55), [C81](#case-81) | PASS: 2 |
| S-REFILL-ERR-NODATA-GRANT | MQ-REFILL-ERROR / inferred | [MissQueue/design&#95;&#95;functional-points-miss-queue.md&#35;MQ-FP-005](../../MissQueue/design__functional-points-miss-queue.md#MQ-FP-005) | active | [C82](#case-82) | PASS: 1 |
| S-REFILL-ERR-OR-COMBO | MQ-REFILL-ERROR / inferred | [MissQueue/design&#95;&#95;functional-points-miss-queue.md&#35;MQ-FP-005](../../MissQueue/design__functional-points-miss-queue.md#MQ-FP-005) | active | [C9](#case-9), [C55](#case-55) | PASS: 2 |
| S-REFILL-INCOMPLETE-HOLD | MQ-REFILL / inferred | [MissQueue/design&#95;&#95;functional-points-miss-queue.md&#35;MQ-FP-004](../../MissQueue/design__functional-points-miss-queue.md#MQ-FP-004) | active | [C5](#case-5), [C52](#case-52) | PASS: 2 |
| S-REFILL-INFO-HIT | MQ-REFILL-INFO / inferred | [MissQueue/design&#95;&#95;functional-points-miss-queue.md&#35;MQ-FP-004](../../MissQueue/design__functional-points-miss-queue.md#MQ-FP-004) | active | [C7](#case-7), [C47](#case-47), [C49](#case-49), [C55](#case-55) | PASS: 4 |
| S-REFILL-INFO-NEGATIVE | MQ-REFILL-INFO / inferred | [MissQueue/design&#95;&#95;functional-points-miss-queue.md&#35;MQ-FP-004](../../MissQueue/design__functional-points-miss-queue.md#MQ-FP-004) | active | [C83](#case-83) | PASS: 1 |
| S-REFILL-INFO-PREFETCH-LATENCY | MQ-REFILL-INFO / inferred | [MissQueue/design&#95;&#95;functional-points-miss-queue.md&#35;MQ-FP-004](../../MissQueue/design__functional-points-miss-queue.md#MQ-FP-004) | out-of-domain / prefetch 源出域且非零 refill&#95;latency 分支无独立合同，保留未证明。 | No matching call-phase candidates recorded | — |
| S-REFILL-L2HINT-TRIGGER | MQ-REFILL / inferred | [MissQueue/design&#95;&#95;functional-points-miss-queue.md&#35;MQ-FP-004](../../MissQueue/design__functional-points-miss-queue.md#MQ-FP-004) | out-of-domain / io&#95;l2&#95;hint 属本轮出域旁路，无独立 producer 合同与观察依据。 | No matching call-phase candidates recorded | — |
| S-REFILL-REPLAY | MQ-REFILL / inferred | [MissQueue/design&#95;&#95;functional-points-miss-queue.md&#35;MQ-FP-004](../../MissQueue/design__functional-points-miss-queue.md#MQ-FP-004) | active | [C84](#case-84) | PASS: 1 |
| S-RELEASE-AMO-VS-NONAMO | MQ-RELEASE / open | [pending-owner-confirmation](../../pending-owner-confirmation) | deferred / MQ-RELEASE open，两类请求释放条件差异未确认；需负责人提供合同。 | [C25](#case-25) | UNCERTAIN: 1 |
| S-RELEASE-SUBSET-COMBOS | MQ-RELEASE / open | [pending-owner-confirmation](../../pending-owner-confirmation) | deferred / MQ-RELEASE 为 open，提供文档与 RTL 释放条件冲突；需负责人澄清 AMO 与非 AMO 释放规则。 | [C26](#case-26) | UNCERTAIN: 1 |
| S-RESET-INFLIGHT | MQ-RESET / open | [pending-owner-confirmation](../../pending-owner-confirmation) | deferred / MQ-RESET 为 open，缺独立复位生效沿与在途终态合同；需接口负责人提供合同后定义期望与补例。 | [C28](#case-28), [C29](#case-29), [C27](#case-27) | UNCERTAIN: 3 |
| S-REUSE-ALL-FREE-ID0 | MQ-REUSE / inferred | [MissQueue/design&#95;&#95;functional-points-miss-queue.md&#35;MQ-FP-006](../../MissQueue/design__functional-points-miss-queue.md#MQ-FP-006) | active | [C47](#case-47), [C49](#case-49), [C52](#case-52), [C85](#case-85) | PASS: 4 |
| S-REUSE-CONSENSUS-RELEASE | MQ-REUSE / inferred | [MissQueue/design&#95;&#95;functional-points-miss-queue.md&#35;MQ-FP-006](../../MissQueue/design__functional-points-miss-queue.md#MQ-FP-006) | active | [C52](#case-52), [C86](#case-86) | PASS: 2 |
| S-STORE-BLOCK-CONTRACT | MQ-STORE-BLOCK / open | [pending-owner-confirmation](../../pending-owner-confirmation) | deferred / MQ-STORE-BLOCK open，接口语义未定义；需接口负责人提供合同。 | [C30](#case-30) | UNCERTAIN: 1 |
| S-STORE-DATA-CROSS-BEAT | MQ-STORE-DATA / inferred | [MissQueue/design&#95;&#95;functional-points-miss-queue.md&#35;MQ-FP-003](../../MissQueue/design__functional-points-miss-queue.md#MQ-FP-003) | active | [C56](#case-56), [C87](#case-87) | PASS: 2 |
| S-STORE-DATA-FULL-MASK | MQ-STORE-DATA / inferred | [MissQueue/design&#95;&#95;functional-points-miss-queue.md&#35;MQ-FP-003](../../MissQueue/design__functional-points-miss-queue.md#MQ-FP-003) | active | [C12](#case-12), [C47](#case-47), [C50](#case-50) | PASS: 3 |
| S-STORE-DATA-SECOND-MERGE | MQ-STORE-DATA / inferred | [MissQueue/design&#95;&#95;functional-points-miss-queue.md&#35;MQ-FP-003](../../MissQueue/design__functional-points-miss-queue.md#MQ-FP-003) | active | [C56](#case-56), [C88](#case-88) | PASS: 2 |
| S-STORE-DATA-SINGLE | MQ-STORE-DATA / inferred | [MissQueue/design&#95;&#95;functional-points-miss-queue.md&#35;MQ-FP-003](../../MissQueue/design__functional-points-miss-queue.md#MQ-FP-003) | active | [C14](#case-14), [C56](#case-56) | PASS: 2 |
| S-STORE-FLAG-BASIC | MQ-STORE-FLAG / inferred | [MissQueue/design&#95;&#95;functional-points-miss-queue.md&#35;MQ-FP-010](../../MissQueue/design__functional-points-miss-queue.md#MQ-FP-010) | active | [C11](#case-11), [C56](#case-56) | PASS: 2 |
| S-STORE-FLAG-MULTI-RELEASE | MQ-STORE-FLAG / inferred | [MissQueue/design&#95;&#95;functional-points-miss-queue.md&#35;MQ-FP-010](../../MissQueue/design__functional-points-miss-queue.md#MQ-FP-010) | active | [C89](#case-89) | PASS: 1 |
| S-STORE-FLAG-PIPE-REG | MQ-STORE-FLAG / inferred | [MissQueue/design&#95;&#95;functional-points-miss-queue.md&#35;MQ-FP-010](../../MissQueue/design__functional-points-miss-queue.md#MQ-FP-010) | active | [C90](#case-90) | PASS: 1 |
| S-STORE-PERM-COH-PAIR | MQ-STORE-PERM / inferred | [MissQueue/design&#95;&#95;functional-points-miss-queue.md&#35;MQ-FP-003](../../MissQueue/design__functional-points-miss-queue.md#MQ-FP-003) | active | [C91](#case-91) | PASS: 1 |
| S-STORE-PERM-FULL | MQ-STORE-PERM / inferred | [MissQueue/design&#95;&#95;functional-points-miss-queue.md&#35;MQ-FP-003](../../MissQueue/design__functional-points-miss-queue.md#MQ-FP-003) | active | [C13](#case-13) | PASS: 1 |
| S-STORE-PERM-PARTIAL | MQ-STORE-PERM / inferred | [MissQueue/design&#95;&#95;functional-points-miss-queue.md&#35;MQ-FP-003](../../MissQueue/design__functional-points-miss-queue.md#MQ-FP-003) | active | [C15](#case-15), [C56](#case-56) | PASS: 2 |
| S-WBQ-BLOCK-CONTRACT | MQ-WBQ-BLOCK / open | [pending-owner-confirmation](../../pending-owner-confirmation) | deferred / MQ-WBQ-BLOCK open，合法产生条件与事务语义未定义；需负责人确认。 | [C31](#case-31) | UNCERTAIN: 1 |

### Bug / issue records

Failed case count: 0. Current-run issue record count: 0. Independent root-cause count: not established. Each current failure needs its own CASE report.

### Detailed cases

Look up the exact nodeid in [cases.json](../results/20261225T141903Z-63ce7a9c/cases.json) for full phase fields, capture text and truncation counts. Scenario tags refer to the planned contracts above. Implementation status, accepted stimulus, actual comparisons and per-UID completion are not established by this run receipt. Captured messages are not parsed into comparisons, completion or effective seed evidence. Waveform links do not prove analysis or continued file availability.

<a id="case-1"></a>

<details><summary>C1 · PASS · tests/test&#95;basic&#95;api&#95;functional.py::test&#95;api&#95;acquire&#95;backpressure&#95;holds&#95;valid</summary>

- selftest: false; roles: api; scenario tags: S-ACQ-BACKPRESSURE
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.3919023850467056 | not recorded |
| call | passed | 0.02235654601827264 | not recorded |
| teardown | passed | 0.39536502305418253 | not recorded |

</details>

<a id="case-2"></a>

<details><summary>C2 · PASS · tests/test&#95;basic&#95;api&#95;functional.py::test&#95;api&#95;acquire&#95;not&#95;repeated&#95;while&#95;unreleased</summary>

- selftest: false; roles: api; scenario tags: S-ACQ-NO-DUP
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.34101474611088634 | not recorded |
| call | passed | 0.020448521012440324 | not recorded |
| teardown | passed | 0.3239885759539902 | not recorded |

</details>

<a id="case-3"></a>

<details><summary>C3 · PASS · tests/test&#95;basic&#95;api&#95;functional.py::test&#95;api&#95;channel&#95;pair&#95;acquire&#95;and&#95;finish</summary>

- selftest: false; roles: api; scenario tags: S-CHANNEL-PAIR, S-FINISH-SINK-SAME-CHANNEL
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.31049208203330636 | not recorded |
| call | passed | 0.03258558199740946 | not recorded |
| teardown | passed | 0.32837137999013066 | not recorded |

</details>

<a id="case-4"></a>

<details><summary>C4 · PASS · tests/test&#95;basic&#95;api&#95;functional.py::test&#95;api&#95;consecutive&#95;allocations&#95;get&#95;lowest&#95;free&#95;ids</summary>

- selftest: false; roles: api; scenario tags: S-ALLOC-CONSEC-MULTI
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.3452414849307388 | not recorded |
| call | passed | 0.02850830601528287 | not recorded |
| teardown | passed | 0.31845445302315056 | not recorded |

</details>

<a id="case-5"></a>

<details><summary>C5 · PASS · tests/test&#95;basic&#95;api&#95;functional.py::test&#95;api&#95;incomplete&#95;refill&#95;holds&#95;install&#95;and&#95;refill&#95;info</summary>

- selftest: false; roles: api; scenario tags: S-REFILL-INCOMPLETE-HOLD
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.4054851639084518 | not recorded |
| call | passed | 0.05403463100083172 | not recorded |
| teardown | passed | 0.37236120901070535 | not recorded |

</details>

<a id="case-6"></a>

<details><summary>C6 · PASS · tests/test&#95;basic&#95;api&#95;functional.py::test&#95;api&#95;load&#95;accept&#95;and&#95;first&#95;acquire</summary>

- selftest: false; roles: api; scenario tags: S-ACQ-FIELDS-LOAD, S-ALLOC-SINGLE
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.4991753580980003 | not recorded |
| call | passed | 0.022995990002527833 | not recorded |
| teardown | passed | 0.37844132096506655 | not recorded |

</details>

<a id="case-7"></a>

<details><summary>C7 · PASS · tests/test&#95;basic&#95;api&#95;functional.py::test&#95;api&#95;load&#95;refill&#95;install&#95;and&#95;refill&#95;info</summary>

- selftest: false; roles: api; scenario tags: S-FINISH-SINK-SAME-CHANNEL, S-REFILL-INFO-HIT
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.3083139141090214 | not recorded |
| call | passed | 0.032583456952124834 | not recorded |
| teardown | passed | 0.3532390580512583 | not recorded |

</details>

<a id="case-8"></a>

<details><summary>C8 · PASS · tests/test&#95;basic&#95;api&#95;functional.py::test&#95;api&#95;merge&#95;load&#95;hit&#95;returns&#95;owner&#95;id</summary>

- selftest: false; roles: api; scenario tags: S-MERGE-LOAD-HIT
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.3260924571659416 | not recorded |
| call | passed | 0.02418229589238763 | not recorded |
| teardown | passed | 0.31287868903018534 | not recorded |

</details>

<a id="case-9"></a>

<details><summary>C9 · PASS · tests/test&#95;basic&#95;api&#95;functional.py::test&#95;api&#95;refill&#95;denied&#95;corrupt&#95;accumulate&#95;by&#95;or</summary>

- selftest: false; roles: api; scenario tags: S-REFILL-ERR-OR-COMBO
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.34691768884658813 | not recorded |
| call | passed | 0.0616956630256027 | not recorded |
| teardown | passed | 0.33241326198913157 | not recorded |

</details>

<a id="case-10"></a>

<details><summary>C10 · PASS · tests/test&#95;basic&#95;api&#95;functional.py::test&#95;api&#95;same&#95;cycle&#95;four&#95;port&#95;allocations</summary>

- selftest: false; roles: api; scenario tags: S-ALLOC-SAME-CYCLE
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.3114588442258537 | not recorded |
| call | passed | 0.024847598979249597 | not recorded |
| teardown | passed | 0.34299792908132076 | not recorded |

</details>

<a id="case-11"></a>

<details><summary>C11 · PASS · tests/test&#95;basic&#95;api&#95;functional.py::test&#95;api&#95;store&#95;flag&#95;tracks&#95;store&#95;in&#95;flight</summary>

- selftest: false; roles: api; scenario tags: S-STORE-FLAG-BASIC
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.31117681693285704 | not recorded |
| call | passed | 0.039365928154438734 | not recorded |
| teardown | passed | 0.31487422599457204 | not recorded |

</details>

<a id="case-12"></a>

<details><summary>C12 · PASS · tests/test&#95;basic&#95;api&#95;functional.py::test&#95;api&#95;store&#95;full&#95;mask&#95;refill&#95;uses&#95;store&#95;data</summary>

- selftest: false; roles: api; scenario tags: S-STORE-DATA-FULL-MASK
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.422579457052052 | not recorded |
| call | passed | 0.04381980514153838 | not recorded |
| teardown | passed | 0.37309226812794805 | not recorded |

</details>

<a id="case-13"></a>

<details><summary>C13 · PASS · tests/test&#95;basic&#95;api&#95;functional.py::test&#95;api&#95;store&#95;full&#95;overwrite&#95;uses&#95;acquire&#95;perm</summary>

- selftest: false; roles: api; scenario tags: S-STORE-PERM-FULL
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.3325648179743439 | not recorded |
| call | passed | 0.020985851995646954 | not recorded |
| teardown | passed | 0.37875394080765545 | not recorded |

</details>

<a id="case-14"></a>

<details><summary>C14 · PASS · tests/test&#95;basic&#95;api&#95;functional.py::test&#95;api&#95;store&#95;partial&#95;mask&#95;merges&#95;byte&#95;line</summary>

- selftest: false; roles: api; scenario tags: S-STORE-DATA-SINGLE
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.4051651239860803 | not recorded |
| call | passed | 0.0473381569609046 | not recorded |
| teardown | passed | 0.42893198085948825 | not recorded |

</details>

<a id="case-15"></a>

<details><summary>C15 · PASS · tests/test&#95;basic&#95;api&#95;functional.py::test&#95;api&#95;store&#95;partial&#95;uses&#95;acquire&#95;block</summary>

- selftest: false; roles: api; scenario tags: S-STORE-PERM-PARTIAL
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.33783018589019775 | not recorded |
| call | passed | 0.020191968884319067 | not recorded |
| teardown | passed | 0.34933531493879855 | not recorded |

</details>

<a id="case-16"></a>

<details><summary>C16 · PASS · tests/test&#95;bundle&#95;mapping.py::test&#95;bundle&#95;map&#95;covers&#95;all&#95;real&#95;ports&#95;once</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.3130578650161624 | not recorded |
| call | passed | 0.0031559790950268507 | not recorded |
| teardown | passed | 2.1328677849378437 | not recorded |

</details>

<a id="case-17"></a>

<details><summary>C17 · PASS · tests/test&#95;bundle&#95;mapping.py::test&#95;bundle&#95;ownership&#95;ledger&#95;rejects&#95;conflicts</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.306368051096797 | not recorded |
| call | passed | 0.0009853329975157976 | not recorded |
| teardown | passed | 0.3017291759606451 | not recorded |

</details>

<a id="case-18"></a>

<details><summary>C18 · PASS · tests/test&#95;bundle&#95;mapping.py::test&#95;bundle&#95;rejects&#95;direction&#95;and&#95;width&#95;mismatch</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.29641003999859095 | not recorded |
| call | passed | 0.0009059540461748838 | not recorded |
| teardown | passed | 0.33532906393520534 | not recorded |

</details>

<a id="case-19"></a>

<details><summary>C19 · PASS · tests/test&#95;bundle&#95;mapping.py::test&#95;bundle&#95;rejects&#95;duplicate&#95;ownership&#95;and&#95;unmapped&#95;ports</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.3093608620110899 | not recorded |
| call | passed | 0.0014791740104556084 | not recorded |
| teardown | passed | 0.33147266600281 | not recorded |

</details>

<a id="case-20"></a>

<details><summary>C20 · PASS · tests/test&#95;bundle&#95;mapping.py::test&#95;bundle&#95;rejects&#95;missing&#95;port</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.30243167094886303 | not recorded |
| call | passed | 0.0006087231449782848 | not recorded |
| teardown | passed | 0.3006682558916509 | not recorded |

</details>

<a id="case-21"></a>

<details><summary>C21 · UNCERTAIN · tests/test&#95;deferred&#95;observation.py::test&#95;deferred&#95;alloc&#95;lowest&#95;after&#95;free</summary>

- selftest: false; roles: —; scenario tags: S-ALLOC-LOWEST-AFTER-FREE
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.3251712790224701 | not recorded |
| call | passed | 0.054724474903196096 | not recorded |
| teardown | passed | 0.38907321100123227 | not recorded |

**setup uncertainty:** reason: S-ALLOC-LOWEST-AFTER-FREE deferred: release premise MQ-RELEASE is open; consensus release used as shared premise; reference: ut&#95;project/docs/spec/verification/MissQueue.md

**call uncertainty:** reason: S-ALLOC-LOWEST-AFTER-FREE deferred: release premise MQ-RELEASE is open; consensus release used as shared premise; reference: ut&#95;project/docs/spec/verification/MissQueue.md

**teardown uncertainty:** reason: S-ALLOC-LOWEST-AFTER-FREE deferred: release premise MQ-RELEASE is open; consensus release used as shared premise; reference: ut&#95;project/docs/spec/verification/MissQueue.md

</details>

<a id="case-22"></a>

<details><summary>C22 · UNCERTAIN · tests/test&#95;deferred&#95;observation.py::test&#95;deferred&#95;cancel&#95;idle</summary>

- selftest: false; roles: —; scenario tags: S-CANCEL-REQUEST
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.40777227911166847 | not recorded |
| call | passed | 0.024469903903082013 | not recorded |
| teardown | passed | 0.3579665420111269 | not recorded |

**setup uncertainty:** reason: MQ-RESET/MQ-IF-READY cancel semantics are open: idle cancel request is a paired observation only; reference: ut&#95;project/docs/spec/verification/MissQueue.md

**call uncertainty:** reason: MQ-RESET/MQ-IF-READY cancel semantics are open: idle cancel request is a paired observation only; reference: ut&#95;project/docs/spec/verification/MissQueue.md

**teardown uncertainty:** reason: MQ-RESET/MQ-IF-READY cancel semantics are open: idle cancel request is a paired observation only; reference: ut&#95;project/docs/spec/verification/MissQueue.md

</details>

<a id="case-23"></a>

<details><summary>C23 · UNCERTAIN · tests/test&#95;deferred&#95;observation.py::test&#95;deferred&#95;cancel&#95;with&#95;owner</summary>

- selftest: false; roles: —; scenario tags: S-CANCEL-REQUEST
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.31181116914376616 | not recorded |
| call | passed | 0.022121096961200237 | not recorded |
| teardown | passed | 0.3446974637918174 | not recorded |

**setup uncertainty:** reason: MQ-RESET/MQ-IF-READY cancel semantics are open: cancel with an existing owner is a paired observation only; reference: ut&#95;project/docs/spec/verification/MissQueue.md

**call uncertainty:** reason: MQ-RESET/MQ-IF-READY cancel semantics are open: cancel with an existing owner is a paired observation only; reference: ut&#95;project/docs/spec/verification/MissQueue.md

**teardown uncertainty:** reason: MQ-RESET/MQ-IF-READY cancel semantics are open: cancel with an existing owner is a paired observation only; reference: ut&#95;project/docs/spec/verification/MissQueue.md

</details>

<a id="case-24"></a>

<details><summary>C24 · UNCERTAIN · tests/test&#95;deferred&#95;observation.py::test&#95;deferred&#95;probe&#95;replace&#95;conflict</summary>

- selftest: false; roles: —; scenario tags: S-PROBE-REPLACE-CONFLICT
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.3819037938956171 | not recorded |
| call | passed | 0.029998266836628318 | not recorded |
| teardown | passed | 0.3898164061829448 | not recorded |

**setup uncertainty:** reason: MQ-PROBE-REPLACE blocking condition conflicts between provided documentation and RTL; snapshots recorded without a single-sided oracle; reference: ut&#95;project/docs/spec/verification/MissQueue.md

**call uncertainty:** reason: MQ-PROBE-REPLACE blocking condition conflicts between provided documentation and RTL; snapshots recorded without a single-sided oracle; reference: ut&#95;project/docs/spec/verification/MissQueue.md

**teardown uncertainty:** reason: MQ-PROBE-REPLACE blocking condition conflicts between provided documentation and RTL; snapshots recorded without a single-sided oracle; reference: ut&#95;project/docs/spec/verification/MissQueue.md

</details>

<a id="case-25"></a>

<details><summary>C25 · UNCERTAIN · tests/test&#95;deferred&#95;observation.py::test&#95;deferred&#95;release&#95;amo&#95;vs&#95;nonamo</summary>

- selftest: false; roles: —; scenario tags: S-RELEASE-AMO-VS-NONAMO
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.3712519910186529 | not recorded |
| call | passed | 0.04028701409697533 | not recorded |
| teardown | passed | 0.3239887331146747 | not recorded |

**setup uncertainty:** reason: MQ-RELEASE open; AMO versus non-AMO release condition difference is unconfirmed; reference: ut&#95;project/docs/spec/verification/MissQueue.md

**call uncertainty:** reason: MQ-RELEASE open; AMO versus non-AMO release condition difference is unconfirmed; reference: ut&#95;project/docs/spec/verification/MissQueue.md

**teardown uncertainty:** reason: MQ-RELEASE open; AMO versus non-AMO release condition difference is unconfirmed; reference: ut&#95;project/docs/spec/verification/MissQueue.md

</details>

<a id="case-26"></a>

<details><summary>C26 · UNCERTAIN · tests/test&#95;deferred&#95;observation.py::test&#95;deferred&#95;release&#95;subset&#95;combos</summary>

- selftest: false; roles: —; scenario tags: S-RELEASE-SUBSET-COMBOS
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.359968091128394 | not recorded |
| call | passed | 0.10336170601658523 | not recorded |
| teardown | passed | 0.3985343240201473 | not recorded |

**setup uncertainty:** reason: MQ-RELEASE release condition conflicts between provided documentation and RTL; paired observation only; reference: ut&#95;project/docs/spec/verification/MissQueue.md

**call uncertainty:** reason: MQ-RELEASE release condition conflicts between provided documentation and RTL; paired observation only; reference: ut&#95;project/docs/spec/verification/MissQueue.md

**teardown uncertainty:** reason: MQ-RELEASE release condition conflicts between provided documentation and RTL; paired observation only; reference: ut&#95;project/docs/spec/verification/MissQueue.md

</details>

<a id="case-27"></a>

<details><summary>C27 · UNCERTAIN · tests/test&#95;deferred&#95;observation.py::test&#95;deferred&#95;reset&#95;cmo</summary>

- selftest: false; roles: —; scenario tags: S-RESET-INFLIGHT
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.4780362299643457 | not recorded |
| call | passed | 0.02966070710681379 | not recorded |
| teardown | passed | 0.43661037599667907 | not recorded |

**setup uncertainty:** reason: MQ-RESET open: reset of an in-flight CMO transaction has no confirmed contract; reference: ut&#95;project/docs/spec/verification/MissQueue.md

**call uncertainty:** reason: MQ-RESET open: reset of an in-flight CMO transaction has no confirmed contract; reference: ut&#95;project/docs/spec/verification/MissQueue.md

**teardown uncertainty:** reason: MQ-RESET open: reset of an in-flight CMO transaction has no confirmed contract; reference: ut&#95;project/docs/spec/verification/MissQueue.md

</details>

<a id="case-28"></a>

<details><summary>C28 · UNCERTAIN · tests/test&#95;deferred&#95;observation.py::test&#95;deferred&#95;reset&#95;inflight&#95;entry</summary>

- selftest: false; roles: —; scenario tags: S-RESET-INFLIGHT
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.35450922092422843 | not recorded |
| call | passed | 0.02713684900663793 | not recorded |
| teardown | passed | 0.3895133479963988 | not recorded |

**setup uncertainty:** reason: MQ-RESET open: reset terminal state of in-flight entries has no confirmed independent contract; reference: ut&#95;project/docs/spec/verification/MissQueue.md

**call uncertainty:** reason: MQ-RESET open: reset terminal state of in-flight entries has no confirmed independent contract; reference: ut&#95;project/docs/spec/verification/MissQueue.md

**teardown uncertainty:** reason: MQ-RESET open: reset terminal state of in-flight entries has no confirmed independent contract; reference: ut&#95;project/docs/spec/verification/MissQueue.md

</details>

<a id="case-29"></a>

<details><summary>C29 · UNCERTAIN · tests/test&#95;deferred&#95;observation.py::test&#95;deferred&#95;reset&#95;pipe&#95;reg</summary>

- selftest: false; roles: —; scenario tags: S-RESET-INFLIGHT
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.316121538169682 | not recorded |
| call | passed | 0.02028691698797047 | not recorded |
| teardown | passed | 0.34195479401387274 | not recorded |

**setup uncertainty:** reason: MQ-RESET open: reset during the parallel&#95;pipe&#95;reg window has no confirmed contract; reference: ut&#95;project/docs/spec/verification/MissQueue.md

**call uncertainty:** reason: MQ-RESET open: reset during the parallel&#95;pipe&#95;reg window has no confirmed contract; reference: ut&#95;project/docs/spec/verification/MissQueue.md

**teardown uncertainty:** reason: MQ-RESET open: reset during the parallel&#95;pipe&#95;reg window has no confirmed contract; reference: ut&#95;project/docs/spec/verification/MissQueue.md

</details>

<a id="case-30"></a>

<details><summary>C30 · UNCERTAIN · tests/test&#95;deferred&#95;observation.py::test&#95;deferred&#95;store&#95;block&#95;contract</summary>

- selftest: false; roles: —; scenario tags: S-STORE-BLOCK-CONTRACT
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.3270732341334224 | not recorded |
| call | passed | 0.01951557188294828 | not recorded |
| teardown | passed | 0.3242074998561293 | not recorded |

**setup uncertainty:** reason: MQ-STORE-BLOCK interface semantics are undefined; observed block responses recorded without an RTL-derived oracle; reference: ut&#95;project/docs/spec/verification/MissQueue.md

**call uncertainty:** reason: MQ-STORE-BLOCK interface semantics are undefined; observed block responses recorded without an RTL-derived oracle; reference: ut&#95;project/docs/spec/verification/MissQueue.md

**teardown uncertainty:** reason: MQ-STORE-BLOCK interface semantics are undefined; observed block responses recorded without an RTL-derived oracle; reference: ut&#95;project/docs/spec/verification/MissQueue.md

</details>

<a id="case-31"></a>

<details><summary>C31 · UNCERTAIN · tests/test&#95;deferred&#95;observation.py::test&#95;deferred&#95;wbq&#95;block&#95;miss&#95;req&#95;boundary</summary>

- selftest: false; roles: —; scenario tags: S-WBQ-BLOCK-CONTRACT
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.3841455481015146 | not recorded |
| call | passed | 0.023336821934208274 | not recorded |
| teardown | passed | 0.32276920205913484 | not recorded |

**setup uncertainty:** reason: MQ-WBQ-BLOCK producer condition and transaction semantics are open; paired observation only; reference: ut&#95;project/docs/spec/verification/MissQueue.md

**call uncertainty:** reason: MQ-WBQ-BLOCK producer condition and transaction semantics are open; paired observation only; reference: ut&#95;project/docs/spec/verification/MissQueue.md

**teardown uncertainty:** reason: MQ-WBQ-BLOCK producer condition and transaction semantics are open; paired observation only; reference: ut&#95;project/docs/spec/verification/MissQueue.md

</details>

<a id="case-32"></a>

<details><summary>C32 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;rejects&#95;grant&#95;field&#95;mismatch&#95;and&#95;finish&#95;errors</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00019597611390054226 | not recorded |
| call | passed | 0.0008107710164040327 | not recorded |
| teardown | passed | 0.0001263478770852089 | not recorded |

</details>

<a id="case-33"></a>

<details><summary>C33 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;rejects&#95;lost&#95;and&#95;duplicate&#95;accept&#95;response</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00012244610115885735 | not recorded |
| call | passed | 0.0007338610012084246 | not recorded |
| teardown | passed | 0.00010672910138964653 | not recorded |

</details>

<a id="case-34"></a>

<details><summary>C34 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;rejects&#95;refill&#95;error&#95;and&#95;mask&#95;mismatch</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0001246160827577114 | not recorded |
| call | passed | 0.00041870796121656895 | not recorded |
| teardown | passed | 0.00012123887427151203 | not recorded |

</details>

<a id="case-35"></a>

<details><summary>C35 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;rejects&#95;wrong&#95;field&#95;in&#95;accept&#95;snapshot</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00018581398762762547 | not recorded |
| call | passed | 0.00039815809577703476 | not recorded |
| teardown | passed | 0.00011701113544404507 | not recorded |

</details>

<a id="case-36"></a>

<details><summary>C36 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;rejects&#95;wrong&#95;identity&#95;and&#95;duplicate&#95;acquire</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0001364019699394703 | not recorded |
| call | passed | 0.0004926079418510199 | not recorded |
| teardown | passed | 0.0001124069094657898 | not recorded |

</details>

<a id="case-37"></a>

<details><summary>C37 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;rejects&#95;zero&#95;accept&#95;without&#95;response</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00012414203956723213 | not recorded |
| call | passed | 0.0002704639919102192 | not recorded |
| teardown | passed | 0.00011360202915966511 | not recorded |

</details>

<a id="case-38"></a>

<details><summary>C38 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;backpressure&#95;holds&#95;acquire&#95;valid</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.37570160906761885 | not recorded |
| call | passed | 0.00975018017925322 | not recorded |
| teardown | passed | 0.322274959878996 | not recorded |

</details>

<a id="case-39"></a>

<details><summary>C39 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;legal&#95;flow&#95;and&#95;coverage&#95;entry</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.32849065493792295 | not recorded |
| call | passed | 0.03773683006875217 | not recorded |
| teardown | passed | 2.7364440551027656 | not recorded |

</details>

<a id="case-40"></a>

<details><summary>C40 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;same&#95;cycle&#95;two&#95;port&#95;offer</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.32778287399560213 | not recorded |
| call | passed | 0.007855478907003999 | not recorded |
| teardown | passed | 0.3232459700666368 | not recorded |

</details>

<a id="case-41"></a>

<details><summary>C41 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;zero&#95;accept&#95;times&#95;out&#95;at&#95;offer&#95;checkpoint</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.31583340209908783 | not recorded |
| call | passed | 0.005717108957469463 | not recorded |
| teardown | passed | 0.31420602393336594 | not recorded |

</details>

<a id="case-42"></a>

<details><summary>C42 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;minimal&#95;legal&#95;transaction&#95;independent&#95;expectation</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00011112191714346409 | not recorded |
| call | passed | 0.00025975401513278484 | not recorded |
| teardown | passed | 0.00012116902507841587 | not recorded |

</details>

<a id="case-43"></a>

<details><summary>C43 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;transaction&#95;api&#95;minimal&#95;lifecycle</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.3178875220473856 | not recorded |
| call | passed | 0.007766644936054945 | not recorded |
| teardown | passed | 0.3135162319522351 | not recorded |

</details>

<a id="case-44"></a>

<details><summary>C44 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;transaction&#95;validation&#95;rejects&#95;unknown&#95;missing&#95;and&#95;out&#95;of&#95;domain</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00011769705452024937 | not recorded |
| call | passed | 0.0006709359586238861 | not recorded |
| teardown | passed | 0.0001065409742295742 | not recorded |

</details>

<a id="case-45"></a>

<details><summary>C45 · PASS · tests/test&#95;fixture&#95;wiring.py::test&#95;native&#95;dut&#95;fixture&#95;wiring</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.29700687411241233 | not recorded |
| call | passed | 0.0002922669518738985 | not recorded |
| teardown | passed | 0.3127099189441651 | not recorded |

</details>

<a id="case-46"></a>

<details><summary>C46 · PASS · tests/test&#95;fixture&#95;wiring.py::test&#95;native&#95;dut&#95;reset&#95;state</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.30779870483092964 | not recorded |
| call | passed | 0.0016184740234166384 | not recorded |
| teardown | passed | 0.3124655820429325 | not recorded |

</details>

<a id="case-47"></a>

<details><summary>C47 · PASS · tests/test&#95;native&#95;coverage&#95;sweeps.py::test&#95;native&#95;toggle&#95;amo&#95;store&#95;full&#95;slot&#95;sweep</summary>

- selftest: false; roles: api; scenario tags: S-ACQ-FIELDS-STORE-AMO, S-ALLOC-BITMAP-SWEEP, S-REFILL-ASSEMBLY, S-REFILL-INFO-HIT, S-REUSE-ALL-FREE-ID0, S-STORE-DATA-FULL-MASK
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.3221638910472393 | not recorded |
| call | passed | 0.658871261170134 | not recorded |
| teardown | passed | 0.36357791093178093 | not recorded |

</details>

<a id="case-48"></a>

<details><summary>C48 · PASS · tests/test&#95;native&#95;coverage&#95;sweeps.py::test&#95;native&#95;toggle&#95;cmo&#95;probe&#95;storeblock&#95;and&#95;capacity&#95;sweep</summary>

- selftest: false; roles: api; scenario tags: S-CMO-CHANNEL-PAIR, S-CMO-OPCODES
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.3199652270413935 | not recorded |
| call | passed | 0.13428847887553275 | not recorded |
| teardown | passed | 0.3128605540841818 | not recorded |

</details>

<a id="case-49"></a>

<details><summary>C49 · PASS · tests/test&#95;native&#95;coverage&#95;sweeps.py::test&#95;native&#95;toggle&#95;load&#95;merge&#95;pipelock&#95;and&#95;ports&#95;sweep</summary>

- selftest: false; roles: api; scenario tags: S-ACQ-FIELDS-LOAD, S-ALLOC-BITMAP-SWEEP, S-BTOT-WAY, S-MERGE-LOAD-HIT, S-MERGE-WINDOW-CLOSED, S-REFILL-INFO-HIT, S-REUSE-ALL-FREE-ID0
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.4117894470691681 | not recorded |
| call | passed | 0.7766436880920082 | not recorded |
| teardown | passed | 0.3290956257842481 | not recorded |

</details>

<a id="case-50"></a>

<details><summary>C50 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;amo&#95;btot&#95;and&#95;full&#95;store&#95;fields</summary>

- selftest: false; roles: random; scenario tags: S-ACQ-FIELDS-STORE-AMO, S-AMO-FIELDS, S-BTOT-WAY, S-STORE-DATA-FULL-MASK
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.3116296539083123 | not recorded |
| call | passed | 0.0869410471059382 | not recorded |
| teardown | passed | 0.37798711587674916 | not recorded |

</details>

<a id="case-51"></a>

<details><summary>C51 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;cmo&#95;opcode&#95;channel&#95;ack&#95;and&#95;backpressure</summary>

- selftest: false; roles: random; scenario tags: S-CMO-ACK-ERROR, S-CMO-BACKPRESSURE, S-CMO-CHANNEL-PAIR, S-CMO-OPCODES
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.3145297970622778 | not recorded |
| call | passed | 0.09613091708160937 | not recorded |
| teardown | passed | 2.495144887128845 | not recorded |

</details>

<a id="case-52"></a>

<details><summary>C52 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;load&#95;fields&#95;backpressure&#95;refill&#95;and&#95;reuse</summary>

- selftest: false; roles: random; scenario tags: S-ACQ-BACKPRESSURE, S-ACQ-FIELDS-LOAD, S-ALLOC-SINGLE, S-REFILL-ASSEMBLY, S-REFILL-BACKPRESSURE, S-REFILL-INCOMPLETE-HOLD, S-REUSE-ALL-FREE-ID0, S-REUSE-CONSENSUS-RELEASE
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.31629945104941726 | not recorded |
| call | passed | 0.15271386201493442 | not recorded |
| teardown | passed | 0.3221659630071372 | not recorded |

</details>

<a id="case-53"></a>

<details><summary>C53 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;merge&#95;hit&#95;alias&#95;block&#95;amo&#95;and&#95;window</summary>

- selftest: false; roles: random; scenario tags: S-ACQ-NO-DUP, S-MERGE-ALIAS-MISS, S-MERGE-AMO-NOMERGE, S-MERGE-BLOCK-MISS, S-MERGE-LOAD-HIT, S-MERGE-WINDOW-CLOSED
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.3107015120331198 | not recorded |
| call | passed | 0.18048907490447164 | not recorded |
| teardown | passed | 0.32473455904982984 | not recorded |

</details>

<a id="case-54"></a>

<details><summary>C54 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;multiport&#95;same&#95;cycle&#95;alloc&#95;and&#95;acquire</summary>

- selftest: false; roles: random; scenario tags: S-ACQ-NO-DUP, S-ALLOC-SAME-CYCLE, S-CHANNEL-PAIR, S-IF-READY-BASIC
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.31063500908203423 | not recorded |
| call | passed | 0.11848726007156074 | not recorded |
| teardown | passed | 0.32964731589891016 | not recorded |

</details>

<a id="case-55"></a>

<details><summary>C55 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;refill&#95;error&#95;finish&#95;backpressure</summary>

- selftest: false; roles: random; scenario tags: S-CHANNEL-PAIR, S-FINISH-BACKPRESSURE, S-FINISH-ONCE, S-FINISH-SINK-SAME-CHANNEL, S-REFILL-ERR-CORRUPT, S-REFILL-ERR-DENIED, S-REFILL-ERR-OR-COMBO, S-REFILL-INFO-HIT
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.4047423650044948 | not recorded |
| call | passed | 0.14385065902024508 | not recorded |
| teardown | passed | 0.32977392501197755 | not recorded |

</details>

<a id="case-56"></a>

<details><summary>C56 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;store&#95;byte&#95;merge&#95;second&#95;store&#95;and&#95;flag</summary>

- selftest: false; roles: random; scenario tags: S-MERGE-STORE-HIT, S-STORE-DATA-CROSS-BEAT, S-STORE-DATA-SECOND-MERGE, S-STORE-DATA-SINGLE, S-STORE-FLAG-BASIC, S-STORE-PERM-PARTIAL
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.3101464679930359 | not recorded |
| call | passed | 0.09194450220093131 | not recorded |
| teardown | passed | 0.3121388910803944 | not recorded |

</details>

<a id="case-57"></a>

<details><summary>C57 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;acq&#95;fields&#95;store&#95;amo</summary>

- selftest: false; roles: —; scenario tags: S-ACQ-FIELDS-STORE-AMO
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.4285422519315034 | not recorded |
| call | passed | 0.07992056990042329 | not recorded |
| teardown | passed | 0.35445596487261355 | not recorded |

</details>

<a id="case-58"></a>

<details><summary>C58 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;alloc&#95;bitmap&#95;sweep&#95;and&#95;full&#95;boundary</summary>

- selftest: false; roles: —; scenario tags: S-ALLOC-BITMAP-SWEEP
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.4288294760044664 | not recorded |
| call | passed | 0.09650499699637294 | not recorded |
| teardown | passed | 0.38220298383384943 | not recorded |

</details>

<a id="case-59"></a>

<details><summary>C59 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;amo&#95;fields</summary>

- selftest: false; roles: —; scenario tags: S-AMO-FIELDS
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.4092479571700096 | not recorded |
| call | passed | 0.04911468597128987 | not recorded |
| teardown | passed | 0.3727020309306681 | not recorded |

</details>

<a id="case-60"></a>

<details><summary>C60 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;btot&#95;way</summary>

- selftest: false; roles: —; scenario tags: S-BTOT-WAY
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.349371399031952 | not recorded |
| call | passed | 0.05375746497884393 | not recorded |
| teardown | passed | 0.3659156218636781 | not recorded |

</details>

<a id="case-61"></a>

<details><summary>C61 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;cmo&#95;ack&#95;error</summary>

- selftest: false; roles: —; scenario tags: S-CMO-ACK-ERROR
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.3530526089016348 | not recorded |
| call | passed | 0.05738258897326887 | not recorded |
| teardown | passed | 2.3825727868825197 | not recorded |

</details>

<a id="case-62"></a>

<details><summary>C62 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;cmo&#95;backpressure</summary>

- selftest: false; roles: —; scenario tags: S-CMO-BACKPRESSURE
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.38704100996255875 | not recorded |
| call | passed | 0.04872838291339576 | not recorded |
| teardown | passed | 0.39577150507830083 | not recorded |

</details>

<a id="case-63"></a>

<details><summary>C63 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;cmo&#95;channel&#95;pair</summary>

- selftest: false; roles: —; scenario tags: S-CMO-CHANNEL-PAIR
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.39167840988375247 | not recorded |
| call | passed | 0.03758666291832924 | not recorded |
| teardown | passed | 0.4049189679790288 | not recorded |

</details>

<a id="case-64"></a>

<details><summary>C64 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;cmo&#95;opcodes</summary>

- selftest: false; roles: —; scenario tags: S-CMO-OPCODES
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.3868078070227057 | not recorded |
| call | passed | 0.07245859713293612 | not recorded |
| teardown | passed | 0.3231977140530944 | not recorded |

</details>

<a id="case-65"></a>

<details><summary>C65 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;finish&#95;backpressure</summary>

- selftest: false; roles: —; scenario tags: S-FINISH-BACKPRESSURE
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.33742217998951674 | not recorded |
| call | passed | 0.03321359399706125 | not recorded |
| teardown | passed | 0.32130020298063755 | not recorded |

</details>

<a id="case-66"></a>

<details><summary>C66 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;finish&#95;once</summary>

- selftest: false; roles: —; scenario tags: S-FINISH-ONCE
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.3176271668635309 | not recorded |
| call | passed | 0.04400938097387552 | not recorded |
| teardown | passed | 0.3277219550218433 | not recorded |

</details>

<a id="case-67"></a>

<details><summary>C67 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;if&#95;ready&#95;basic</summary>

- selftest: false; roles: —; scenario tags: S-IF-READY-BASIC
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.3232526418287307 | not recorded |
| call | passed | 0.08971029310487211 | not recorded |
| teardown | passed | 0.3851258789654821 | not recorded |

</details>

<a id="case-68"></a>

<details><summary>C68 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;if&#95;ready&#95;port0&#95;indirect</summary>

- selftest: false; roles: —; scenario tags: S-IF-READY-PORT0-INDIRECT
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.34912536083720624 | not recorded |
| call | passed | 0.03576624812558293 | not recorded |
| teardown | passed | 0.3544056620448828 | not recorded |

</details>

<a id="case-69"></a>

<details><summary>C69 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;merge&#95;alias&#95;miss</summary>

- selftest: false; roles: —; scenario tags: S-MERGE-ALIAS-MISS
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.31642475607804954 | not recorded |
| call | passed | 0.05207106517627835 | not recorded |
| teardown | passed | 0.31731263897381723 | not recorded |

</details>

<a id="case-70"></a>

<details><summary>C70 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;merge&#95;amo&#95;nomerge</summary>

- selftest: false; roles: —; scenario tags: S-MERGE-AMO-NOMERGE
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.42409378103911877 | not recorded |
| call | passed | 0.05065048998221755 | not recorded |
| teardown | passed | 0.3820133120752871 | not recorded |

</details>

<a id="case-71"></a>

<details><summary>C71 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;merge&#95;block&#95;miss</summary>

- selftest: false; roles: —; scenario tags: S-MERGE-BLOCK-MISS
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.3168026739731431 | not recorded |
| call | passed | 0.04276589001528919 | not recorded |
| teardown | passed | 0.3319483359809965 | not recorded |

</details>

<a id="case-72"></a>

<details><summary>C72 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;merge&#95;port0&#95;indirect</summary>

- selftest: false; roles: —; scenario tags: S-MERGE-PORT0-INDIRECT
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.3404030429664999 | not recorded |
| call | passed | 0.04614695790223777 | not recorded |
| teardown | passed | 0.3234171741642058 | not recorded |

</details>

<a id="case-73"></a>

<details><summary>C73 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;merge&#95;store&#95;hit</summary>

- selftest: false; roles: —; scenario tags: S-MERGE-STORE-HIT
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.31615095399320126 | not recorded |
| call | passed | 0.05023285700008273 | not recorded |
| teardown | passed | 0.31882534199394286 | not recorded |

</details>

<a id="case-74"></a>

<details><summary>C74 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;merge&#95;window&#95;closed</summary>

- selftest: false; roles: —; scenario tags: S-MERGE-WINDOW-CLOSED
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.5051280509214848 | not recorded |
| call | passed | 0.0542351258918643 | not recorded |
| teardown | passed | 0.3812754820100963 | not recorded |

</details>

<a id="case-75"></a>

<details><summary>C75 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;multi&#95;incompatible&#95;nomerge</summary>

- selftest: false; roles: —; scenario tags: S-MULTI-INCOMPATIBLE-NOMERGE
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.397313698194921 | not recorded |
| call | passed | 0.06276300991885364 | not recorded |
| teardown | passed | 0.4086751560680568 | not recorded |

</details>

<a id="case-76"></a>

<details><summary>C76 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;multi&#95;leader&#95;follower</summary>

- selftest: false; roles: —; scenario tags: S-MULTI-LEADER-FOLLOWER
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.36277343588881195 | not recorded |
| call | passed | 0.06335237598977983 | not recorded |
| teardown | passed | 0.3273079600185156 | not recorded |

</details>

<a id="case-77"></a>

<details><summary>C77 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;multi&#95;port0&#95;acct</summary>

- selftest: false; roles: —; scenario tags: S-MULTI-PORT0-ACCT
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.40451596584171057 | not recorded |
| call | passed | 0.062051706947386265 | not recorded |
| teardown | passed | 0.32803988503292203 | not recorded |

</details>

<a id="case-78"></a>

<details><summary>C78 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;refill&#95;assembly</summary>

- selftest: false; roles: —; scenario tags: S-REFILL-ASSEMBLY
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.3388255259487778 | not recorded |
| call | passed | 0.03985193092375994 | not recorded |
| teardown | passed | 0.3496837399434298 | not recorded |

</details>

<a id="case-79"></a>

<details><summary>C79 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;refill&#95;backpressure</summary>

- selftest: false; roles: —; scenario tags: S-REFILL-BACKPRESSURE
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.38724512606859207 | not recorded |
| call | passed | 0.046831551007926464 | not recorded |
| teardown | passed | 0.32870707800611854 | not recorded |

</details>

<a id="case-80"></a>

<details><summary>C80 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;refill&#95;err&#95;corrupt</summary>

- selftest: false; roles: —; scenario tags: S-REFILL-ERR-CORRUPT
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.31866620597429574 | not recorded |
| call | passed | 0.05855273990891874 | not recorded |
| teardown | passed | 0.32972890022210777 | not recorded |

</details>

<a id="case-81"></a>

<details><summary>C81 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;refill&#95;err&#95;denied</summary>

- selftest: false; roles: —; scenario tags: S-REFILL-ERR-DENIED
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.40448629786260426 | not recorded |
| call | passed | 0.06463473895564675 | not recorded |
| teardown | passed | 0.38294070679694414 | not recorded |

</details>

<a id="case-82"></a>

<details><summary>C82 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;refill&#95;err&#95;nodata&#95;grant</summary>

- selftest: false; roles: —; scenario tags: S-REFILL-ERR-NODATA-GRANT
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.36415643501095474 | not recorded |
| call | passed | 0.08360418095253408 | not recorded |
| teardown | passed | 0.3870016159489751 | not recorded |

</details>

<a id="case-83"></a>

<details><summary>C83 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;refill&#95;info&#95;negative</summary>

- selftest: false; roles: —; scenario tags: S-REFILL-INFO-NEGATIVE
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.31609405879862607 | not recorded |
| call | passed | 0.04984701098874211 | not recorded |
| teardown | passed | 0.38116612611338496 | not recorded |

</details>

<a id="case-84"></a>

<details><summary>C84 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;refill&#95;replay</summary>

- selftest: false; roles: —; scenario tags: S-REFILL-REPLAY
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.3197034520562738 | not recorded |
| call | passed | 0.047287445049732924 | not recorded |
| teardown | passed | 0.31881929794326425 | not recorded |

</details>

<a id="case-85"></a>

<details><summary>C85 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;reuse&#95;all&#95;free&#95;id0</summary>

- selftest: false; roles: —; scenario tags: S-REUSE-ALL-FREE-ID0
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.3118897369131446 | not recorded |
| call | passed | 0.0905653559602797 | not recorded |
| teardown | passed | 0.33208198309876025 | not recorded |

</details>

<a id="case-86"></a>

<details><summary>C86 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;reuse&#95;consensus&#95;release</summary>

- selftest: false; roles: —; scenario tags: S-REUSE-CONSENSUS-RELEASE
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.3153880340978503 | not recorded |
| call | passed | 0.055758547969162464 | not recorded |
| teardown | passed | 0.335197517182678 | not recorded |

</details>

<a id="case-87"></a>

<details><summary>C87 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;store&#95;data&#95;cross&#95;beat</summary>

- selftest: false; roles: —; scenario tags: S-STORE-DATA-CROSS-BEAT
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.39986859797500074 | not recorded |
| call | passed | 0.039726513205096126 | not recorded |
| teardown | passed | 2.6759927931707352 | not recorded |

</details>

<a id="case-88"></a>

<details><summary>C88 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;store&#95;data&#95;second&#95;merge</summary>

- selftest: false; roles: —; scenario tags: S-STORE-DATA-SECOND-MERGE
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.3854296449571848 | not recorded |
| call | passed | 0.046380728017538786 | not recorded |
| teardown | passed | 0.40481738396920264 | not recorded |

</details>

<a id="case-89"></a>

<details><summary>C89 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;store&#95;flag&#95;multi&#95;release</summary>

- selftest: false; roles: —; scenario tags: S-STORE-FLAG-MULTI-RELEASE
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.3194435411132872 | not recorded |
| call | passed | 0.07285242201760411 | not recorded |
| teardown | passed | 0.3214520059991628 | not recorded |

</details>

<a id="case-90"></a>

<details><summary>C90 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;store&#95;flag&#95;pipe&#95;reg</summary>

- selftest: false; roles: —; scenario tags: S-STORE-FLAG-PIPE-REG
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.39322308311238885 | not recorded |
| call | passed | 0.05782088008709252 | not recorded |
| teardown | passed | 0.34187214402481914 | not recorded |

</details>

<a id="case-91"></a>

<details><summary>C91 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;store&#95;perm&#95;coh&#95;pair</summary>

- selftest: false; roles: —; scenario tags: S-STORE-PERM-COH-PAIR
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTMissQueue; source: /home/piyan/XS/workspace/output/task-000008/workspace/ut&#95;project/dut/MissQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.3384613690432161 | not recorded |
| call | passed | 0.049328946974128485 | not recorded |
| teardown | passed | 0.37705583800561726 | not recorded |

</details>

### Run provenance and original artifacts

- Recorded runtime: python: /home/piyan/.venvs/ucagent/bin/python; toffee&#95;module: /home/piyan/.venvs/ucagent/lib/python3.12/site-packages/toffee/&#95;&#95;init&#95;&#95;.py; toffee&#95;version: 2.4.1; xcomm&#95;version: 2.1.0
- Recorded selection: keyword: ; markers: ; targets: tests
- Recorded exit code: 0 (not a hardware verdict)
- Source-map identity: files: 51; sha256: c57f8303ca970d0ada21f107932a5bb5b9124b4a5a0998af639c50465a21f9b1
- Receipt signature: 8aa077021097d6974612d8129f5be7542d1143c0bc7522e70bb073a4971c6041

The receipt and manifest retain source hashes and build identities. Equal requested or declared seeds do not establish identical native stimulus across versions.

- [results/20261225T141903Z-63ce7a9c/cases.json](../results/20261225T141903Z-63ce7a9c/cases.json)
- [results/20261225T141903Z-63ce7a9c/junit.xml](../results/20261225T141903Z-63ce7a9c/junit.xml)
- [results/20261225T141903Z-63ce7a9c/manifest.json](../results/20261225T141903Z-63ce7a9c/manifest.json)
- [results/20261225T141903Z-63ce7a9c/receipt.json](../results/20261225T141903Z-63ce7a9c/receipt.json)
- [results/20261225T141903Z-63ce7a9c/stderr.log](../results/20261225T141903Z-63ce7a9c/stderr.log)
- [results/20261225T141903Z-63ce7a9c/stdout.log](../results/20261225T141903Z-63ce7a9c/stdout.log)

<!-- toffee-ut-summary:end -->
