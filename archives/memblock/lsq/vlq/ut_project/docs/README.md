
# Verification report



## 当前结论

本轮交付基于当前签名全量运行 `results/20261225T171749Z-52f7a414`（full_selection=true、requested seed=17、build `9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02`）：59 个节点全部 PASS（48 个非自检功能候选 + 11 个环境/绑定/自检），0 FAIL/ERROR/UNCERTAIN；当前失败节点清单为空，按规则不建 `docs/bugs/open/` 下的 CASE 目录。48 个 active 场景均有 call 阶段通过记录，由独立账本逐拍比较与逐 UID 结清；4 个场景为 out-of-domain/deferred（S-IFACE-NOTEXPORTED、S-COMPLETE-IDENTITY-OOD、S-EMPTY-PORT、S-CAP-ADMISSION-OOD）。

交付状态为 INCOMPLETE，报告交付不等于硬件验收通过。实际验收范围：`document_mode=derive` 下的 VirtualLoadQueue 独立 UT，设计/验证规格均为从 RTL 与上下游补建的候选；13 条 requirement（VLQ-IFACE、VLQ-RESET、VLQ-INTERVAL、VLQ-COMPLETE、VLQ-ORDER、VLQ-TIMING、VLQ-EMPTY、VLQ-REUSE、VLQ-REDIRECT、VLQ-RECOVER、VLQ-RACE、VLQ-IDLE、VLQ-CAPACITY）均为 inferred，无 owner 批准的独立输入文件。已知 gap：VLQ-EMPTY 要求的 `io_lqEmpty` 实际 top 未导出（open/deferred）；N/N+1 释放拍数、N..N+3 恢复拍数、相邻 redirect 间隔、重叠优先级与复位清空窗口仅有推断判据，尚待 owner 确认或波形对齐；未导出接口由 LoadQueue/LsqEnqCtrl 父级与上游承接。静态候选 4 项：S-PORT-LQEMPTY 保持 unconfirmed，S-RESET-PIPE 在 inferred 合法复位域 ruled-out，S-WB-UNALLOC 与 S-RDATA-UNSIGN 为 out-of-domain；无确认 rtl 缺陷。

覆盖：功能覆盖 12 组全部 goal_met=true/100%；原生覆盖已要求、已采集并完成审阅（review_state=complete，unreviewed_total=0），line 7730/7732（99.97%，阈值 99%）、branch 257/258（99.61%，阈值 99%）、toggle 3063/3288（93.16%，阈值 90%；8 点有依据豁免、217 点 optional gap，零点均逐项处置）。随机策略：5 个 constrained-random 节点由 pytest 登记种子（declared seed=17）驱动确定性 Python RNG 并转发原生 DUT 构造，生成合法域激励；请求/声明种子不证明 native argv 生效。

设施与证据：环境/绑定/自检 11 例全部通过，构建与源码哈希见回执；测试记录与原件在 `results/20261225T171749Z-52f7a414/`（cases.json、manifest.json、receipt.json、functional-coverage.json、coverage.html、stdout.log、junit.xml）、复核记录在 `docs/reviews/VirtualLoadQueue-stage-evidence.md` 与 `docs/reviews/VirtualLoadQueue-static-review.md`，完整机器数据见 `delivery-summary.json`。下一步：请 owner 提供或批准独立规格并确认上述 inferred 条款（重点 VLQ-EMPTY 与拍数/窗口类 gap），以关闭 UNCONFIRMED；如需提升 toggle 可补测 optional gap 的 217 点；当前无失败节点、无需缺陷 CASE，硬件验收仍未达成。

<!-- toffee-ut-summary:start -->

## ToffeeUT result

**Delivery status: INCOMPLETE**

- Run: [results/20261225T171749Z-52f7a414](../results/20261225T171749Z-52f7a414)
- Full selection: true; requested seed: 17
- Full machine evidence: [delivery-summary.json](delivery-summary.json)

Counts are exact pytest nodeids. Non-selftest means functional-candidate selection, not proof of implementation or checking. Exit code 0 and coverage hits are not hardware PASS.

| Case population | Total | Raw outcomes |
|---|---:|---|
| all | 59 | PASS: 59 |
| functional | 48 | PASS: 48 |
| selftest | 11 | PASS: 11 |

### Scope and evidence gaps

- Unconfirmed requirements: VLQ-IFACE, VLQ-RESET, VLQ-INTERVAL, VLQ-COMPLETE, VLQ-ORDER, VLQ-TIMING, VLQ-EMPTY, VLQ-REUSE, VLQ-REDIRECT, VLQ-RECOVER, VLQ-RACE, VLQ-IDLE, VLQ-CAPACITY
- Scope exclusions: S-IFACE-NOTEXPORTED, S-COMPLETE-IDENTITY-OOD, S-EMPTY-PORT, S-CAP-ADMISSION-OOD, static:S-PORT-LQEMPTY, static:S-WB-UNALLOC, static:S-RDATA-UNSIGN
- Static candidates: id: S-PORT-LQEMPTY; source: VirtualLoadQueue/VirtualLoadQueue.scala; status: unconfirmed, id: S-RESET-PIPE; source: VirtualLoadQueue/VirtualLoadQueue.sv; status: ruled-out, id: S-WB-UNALLOC; source: VirtualLoadQueue/VirtualLoadQueue.scala; status: out-of-domain, id: S-RDATA-UNSIGN; source: VirtualLoadQueue/LoadQueue.scala; status: out-of-domain

Functional coverage target met: true. Native coverage required: true; review state: complete.

| Native metric | Collection | Hit / found | Zero points | Raw | Effective | Justified | Optional gaps | Target |
|---|---|---:|---:|---:|---:|---:|---:|---|
| line | collected | 7730 / 7732 | 2 | 99.97% | 100.00% | 2 | 0 | 99% (met) |
| branch | collected | 257 / 258 | 1 | 99.61% | 100.00% | 1 | 0 | 99% (met) |
| toggle | collected | 3063 / 3288 | 225 | 93.16% | 93.38% | 8 | 217 | 90% (met) |

Coverage artifacts: [/home/piyan/XS/workspace/output/task-000030/workspace/ut&#95;project/results/20261225T171749Z-52f7a414/functional-coverage.json](../results/20261225T171749Z-52f7a414/functional-coverage.json); [/home/piyan/XS/workspace/output/task-000030/workspace/ut&#95;project/results/20261225T171749Z-52f7a414/coverage.html](../results/20261225T171749Z-52f7a414/coverage.html); [/home/piyan/XS/workspace/output/task-000030/workspace/ut&#95;project/results/20261225T171749Z-52f7a414/native/9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02/coverage.dat](../results/20261225T171749Z-52f7a414/native/9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02/coverage.dat)

### Scenario-to-case traceability

Each row is a planned contract. Matches are non-selftest cases with a tagged, passed/failed call phase, not proof of native execution or field checking. Raw outcomes are not requirement verdicts; rows can share nodeids.

Maintained contracts: [design](spec/design/VirtualLoadQueue.md); [verification](spec/verification/VirtualLoadQueue.md); [manual reviews](reviews).

| Scenario | Requirement / basis | Source | Scope / reason | Call-phase cases | Raw outcomes |
|---|---|---|---|---|---|
| S-ALLOC-ALL8 | VLQ-INTERVAL / inferred | [VirtualLoadQueue/design&#95;&#95;virtual-load-queue.md&#35;2](../../VirtualLoadQueue/design__virtual-load-queue.md#2) | active | [C16](#case-16), [C20](#case-20) | PASS: 2 |
| S-ALLOC-MULTI | VLQ-INTERVAL / inferred | [VirtualLoadQueue/design&#95;&#95;virtual-load-queue.md&#35;2](../../VirtualLoadQueue/design__virtual-load-queue.md#2) | active | [C16](#case-16), [C21](#case-21) | PASS: 2 |
| S-ALLOC-SINGLE | VLQ-INTERVAL / inferred | [VirtualLoadQueue/design&#95;&#95;virtual-load-queue.md&#35;2](../../VirtualLoadQueue/design__virtual-load-queue.md#2) | active | [C2](#case-2), [C1](#case-1), [C16](#case-16) | PASS: 3 |
| S-ALLOC-ZERO-SPARSE | VLQ-INTERVAL / inferred | [VirtualLoadQueue/design&#95;&#95;virtual-load-queue.md&#35;2](../../VirtualLoadQueue/design__virtual-load-queue.md#2) | active | [C16](#case-16), [C22](#case-22) | PASS: 2 |
| S-CAP-ADMISSION-OOD | VLQ-CAPACITY / inferred | [VirtualLoadQueue/design&#95;&#95;virtual-load-queue.md&#35;2](../../VirtualLoadQueue/design__virtual-load-queue.md#2) | out-of-domain / canAccept/sqCanAccept/needAlloc/resp/lqFull 未从 top 导出，容量准入协议由 LoadQueue/LsqEnqCtrl 父级与上游承接，本层只验证合法域内行为 | No matching call-phase candidates recorded | — |
| S-CAP-CROSSTAIL | VLQ-CAPACITY / inferred | [VirtualLoadQueue/design&#95;&#95;virtual-load-queue.md&#35;2](../../VirtualLoadQueue/design__virtual-load-queue.md#2) | active | [C15](#case-15), [C23](#case-23) | PASS: 2 |
| S-CAP-EXACT120 | VLQ-CAPACITY / inferred | [VirtualLoadQueue/design&#95;&#95;virtual-load-queue.md&#35;2](../../VirtualLoadQueue/design__virtual-load-queue.md#2) | active | [C15](#case-15), [C24](#case-24) | PASS: 2 |
| S-CAP-REDIRECT-FULL | VLQ-CAPACITY / inferred | [VirtualLoadQueue/design&#95;&#95;virtual-load-queue.md&#35;2](../../VirtualLoadQueue/design__virtual-load-queue.md#2) | active | [C18](#case-18), [C25](#case-25) | PASS: 2 |
| S-CAP-REMAIN1 | VLQ-CAPACITY / inferred | [VirtualLoadQueue/design&#95;&#95;virtual-load-queue.md&#35;2](../../VirtualLoadQueue/design__virtual-load-queue.md#2) | active | [C15](#case-15), [C26](#case-26) | PASS: 2 |
| S-CAP-REMAIN2 | VLQ-CAPACITY / inferred | [VirtualLoadQueue/design&#95;&#95;virtual-load-queue.md&#35;2](../../VirtualLoadQueue/design__virtual-load-queue.md#2) | active | [C15](#case-15), [C27](#case-27) | PASS: 2 |
| S-COMPLETE-BOTH | VLQ-COMPLETE / inferred | [VirtualLoadQueue/design&#95;&#95;virtual-load-queue.md&#35;3](../../VirtualLoadQueue/design__virtual-load-queue.md#3) | active | [C1](#case-1), [C16](#case-16) | PASS: 2 |
| S-COMPLETE-IDENTITY-OOD | VLQ-COMPLETE / inferred | [VirtualLoadQueue/design&#95;&#95;virtual-load-queue.md&#35;3](../../VirtualLoadQueue/design__virtual-load-queue.md#3) | out-of-domain / WB 的 ROB/LQ-flag 身份及异常地址向量字段已从 top 删除，合法 WB 域由上游父级保证 | No matching call-phase candidates recorded | — |
| S-COMPLETE-NEEDREP | VLQ-COMPLETE / inferred | [VirtualLoadQueue/design&#95;&#95;virtual-load-queue.md&#35;3](../../VirtualLoadQueue/design__virtual-load-queue.md#3) | active | [C1](#case-1), [C16](#case-16) | PASS: 2 |
| S-COMPLETE-NOADDR | VLQ-COMPLETE / inferred | [VirtualLoadQueue/design&#95;&#95;virtual-load-queue.md&#35;3](../../VirtualLoadQueue/design__virtual-load-queue.md#3) | active | [C1](#case-1), [C16](#case-16) | PASS: 2 |
| S-COMPLETE-NORMAL | VLQ-COMPLETE / inferred | [VirtualLoadQueue/design&#95;&#95;virtual-load-queue.md&#35;3](../../VirtualLoadQueue/design__virtual-load-queue.md#3) | active | [C2](#case-2), [C1](#case-1), [C16](#case-16) | PASS: 3 |
| S-EMPTY-PORT | VLQ-EMPTY / open | [VirtualLoadQueue/design&#95;&#95;virtual-load-queue.md&#35;1](../../VirtualLoadQueue/design__virtual-load-queue.md#1) | deferred / 实际 top 未导出 io&#95;lqEmpty VirtualLoadQueue.sv&#35;L46-L130，无可观察路径，待 owner 确认合同过期或导出裁剪 | No matching call-phase candidates recorded | — |
| S-IDLE-EMPTY | VLQ-IDLE / inferred | [VirtualLoadQueue/design&#95;&#95;virtual-load-queue.md&#35;5](../../VirtualLoadQueue/design__virtual-load-queue.md#5) | active | [C2](#case-2) | PASS: 1 |
| S-IDLE-OCCUPIED | VLQ-IDLE / inferred | [VirtualLoadQueue/design&#95;&#95;virtual-load-queue.md&#35;5](../../VirtualLoadQueue/design__virtual-load-queue.md#5) | active | [C16](#case-16), [C28](#case-28) | PASS: 2 |
| S-IDLE-PIPELINE | VLQ-IDLE / inferred | [VirtualLoadQueue/design&#95;&#95;virtual-load-queue.md&#35;5](../../VirtualLoadQueue/design__virtual-load-queue.md#5) | active | [C18](#case-18), [C29](#case-29) | PASS: 2 |
| S-IDLE-TOXIC | VLQ-IDLE / inferred | [VirtualLoadQueue/design&#95;&#95;virtual-load-queue.md&#35;5](../../VirtualLoadQueue/design__virtual-load-queue.md#5) | active | [C3](#case-3), [C16](#case-16) | PASS: 2 |
| S-IFACE-BIND | VLQ-IFACE / inferred | [VirtualLoadQueue/VirtualLoadQueue.sv&#35;L46-L130](../../VirtualLoadQueue/VirtualLoadQueue.sv#L46-L130) | active | [C3](#case-3) | PASS: 1 |
| S-IFACE-NOTEXPORTED | VLQ-IFACE / inferred | [VirtualLoadQueue/VirtualLoadQueue.sv&#35;L46-L130](../../VirtualLoadQueue/VirtualLoadQueue.sv#L46-L130) | out-of-domain / 这些接口未从 top 导出 VirtualLoadQueue.sv&#35;L46-L130，由 LoadQueue/LsqEnqCtrl 父级与上游承接，本层只约束激励合法性 | No matching call-phase candidates recorded | — |
| S-ORDER-MAX8 | VLQ-ORDER / inferred | [VirtualLoadQueue/design&#95;&#95;virtual-load-queue.md&#35;3](../../VirtualLoadQueue/design__virtual-load-queue.md#3) | active | [C16](#case-16), [C30](#case-30) | PASS: 2 |
| S-ORDER-OOO | VLQ-ORDER / inferred | [VirtualLoadQueue/design&#95;&#95;virtual-load-queue.md&#35;3](../../VirtualLoadQueue/design__virtual-load-queue.md#3) | active | [C16](#case-16), [C31](#case-31) | PASS: 2 |
| S-ORDER-PARTIAL | VLQ-ORDER / inferred | [VirtualLoadQueue/design&#95;&#95;virtual-load-queue.md&#35;3](../../VirtualLoadQueue/design__virtual-load-queue.md#3) | active | [C16](#case-16), [C32](#case-32) | PASS: 2 |
| S-ORDER-REDIRECT-EXCL | VLQ-ORDER / inferred | [VirtualLoadQueue/design&#95;&#95;virtual-load-queue.md&#35;3](../../VirtualLoadQueue/design__virtual-load-queue.md#3) | active | [C18](#case-18), [C33](#case-33) | PASS: 2 |
| S-RACE-DISPATCH-REDIRECT | VLQ-RACE / inferred | [VirtualLoadQueue/design&#95;&#95;virtual-load-queue.md&#35;4](../../VirtualLoadQueue/design__virtual-load-queue.md#4) | active | [C18](#case-18), [C34](#case-34) | PASS: 2 |
| S-RACE-RELEASE-RECOVER | VLQ-RACE / inferred | [VirtualLoadQueue/design&#95;&#95;virtual-load-queue.md&#35;4](../../VirtualLoadQueue/design__virtual-load-queue.md#4) | active | [C17](#case-17), [C35](#case-35) | PASS: 2 |
| S-RACE-REUSE-AFTER-RECOVER | VLQ-RACE / inferred | [VirtualLoadQueue/design&#95;&#95;virtual-load-queue.md&#35;4](../../VirtualLoadQueue/design__virtual-load-queue.md#4) | active | [C18](#case-18), [C36](#case-36) | PASS: 2 |
| S-RACE-WB-REDIRECT | VLQ-RACE / inferred | [VirtualLoadQueue/design&#95;&#95;virtual-load-queue.md&#35;4](../../VirtualLoadQueue/design__virtual-load-queue.md#4) | active | [C18](#case-18), [C37](#case-37) | PASS: 2 |
| S-RECOVER-ADJACENT | VLQ-RECOVER / inferred | [VirtualLoadQueue/design&#95;&#95;virtual-load-queue.md&#35;4](../../VirtualLoadQueue/design__virtual-load-queue.md#4) | active | [C18](#case-18), [C38](#case-38) | PASS: 2 |
| S-RECOVER-CONT | VLQ-RECOVER / inferred | [VirtualLoadQueue/design&#95;&#95;virtual-load-queue.md&#35;4](../../VirtualLoadQueue/design__virtual-load-queue.md#4) | active | [C18](#case-18), [C39](#case-39) | PASS: 2 |
| S-RECOVER-OLDRELEASE | VLQ-RECOVER / inferred | [VirtualLoadQueue/design&#95;&#95;virtual-load-queue.md&#35;4](../../VirtualLoadQueue/design__virtual-load-queue.md#4) | active | [C18](#case-18), [C40](#case-40) | PASS: 2 |
| S-RECOVER-SINGLE | VLQ-RECOVER / inferred | [VirtualLoadQueue/design&#95;&#95;virtual-load-queue.md&#35;4](../../VirtualLoadQueue/design__virtual-load-queue.md#4) | active | [C18](#case-18), [C41](#case-41) | PASS: 2 |
| S-RECOVER-TAIL-CLAMP | VLQ-RECOVER / inferred | [VirtualLoadQueue/design&#95;&#95;virtual-load-queue.md&#35;4](../../VirtualLoadQueue/design__virtual-load-queue.md#4) | active | [C17](#case-17), [C42](#case-42) | PASS: 2 |
| S-REDIRECT-ALL | VLQ-REDIRECT / inferred | [VirtualLoadQueue/design&#95;&#95;virtual-load-queue.md&#35;4](../../VirtualLoadQueue/design__virtual-load-queue.md#4) | active | [C18](#case-18), [C43](#case-43) | PASS: 2 |
| S-REDIRECT-FLUSHAFTER | VLQ-REDIRECT / inferred | [VirtualLoadQueue/design&#95;&#95;virtual-load-queue.md&#35;4](../../VirtualLoadQueue/design__virtual-load-queue.md#4) | active | [C18](#case-18), [C44](#case-44) | PASS: 2 |
| S-REDIRECT-FLUSHITSELF | VLQ-REDIRECT / inferred | [VirtualLoadQueue/design&#95;&#95;virtual-load-queue.md&#35;4](../../VirtualLoadQueue/design__virtual-load-queue.md#4) | active | [C18](#case-18), [C45](#case-45) | PASS: 2 |
| S-REDIRECT-FORMERLATTER | VLQ-REDIRECT / inferred | [VirtualLoadQueue/design&#95;&#95;virtual-load-queue.md&#35;4](../../VirtualLoadQueue/design__virtual-load-queue.md#4) | active | [C18](#case-18), [C46](#case-46) | PASS: 2 |
| S-REDIRECT-ROBWRAP | VLQ-REDIRECT / inferred | [VirtualLoadQueue/design&#95;&#95;virtual-load-queue.md&#35;4](../../VirtualLoadQueue/design__virtual-load-queue.md#4) | active | [C18](#case-18), [C47](#case-47) | PASS: 2 |
| S-REDIRECT-SAMEDISPATCH | VLQ-REDIRECT / inferred | [VirtualLoadQueue/design&#95;&#95;virtual-load-queue.md&#35;4](../../VirtualLoadQueue/design__virtual-load-queue.md#4) | active | [C18](#case-18), [C48](#case-48) | PASS: 2 |
| S-REDIRECT-ZERO | VLQ-REDIRECT / inferred | [VirtualLoadQueue/design&#95;&#95;virtual-load-queue.md&#35;4](../../VirtualLoadQueue/design__virtual-load-queue.md#4) | active | [C18](#case-18), [C49](#case-49) | PASS: 2 |
| S-RESET-EMPTY | VLQ-RESET / inferred | [VirtualLoadQueue/design&#95;&#95;virtual-load-queue.md&#35;2](../../VirtualLoadQueue/design__virtual-load-queue.md#2) | active | [C2](#case-2) | PASS: 1 |
| S-RESET-INFLIGHT | VLQ-RESET / inferred | [VirtualLoadQueue/design&#95;&#95;virtual-load-queue.md&#35;2](../../VirtualLoadQueue/design__virtual-load-queue.md#2) | active | [C19](#case-19), [C50](#case-50), [C51](#case-51) | PASS: 3 |
| S-RESET-NOSYNCPIPE | VLQ-RESET / inferred | [VirtualLoadQueue/design&#95;&#95;virtual-load-queue.md&#35;2](../../VirtualLoadQueue/design__virtual-load-queue.md#2) | active | [C19](#case-19), [C52](#case-52) | PASS: 2 |
| S-RESET-RECOVER | VLQ-RESET / inferred | [VirtualLoadQueue/design&#95;&#95;virtual-load-queue.md&#35;2](../../VirtualLoadQueue/design__virtual-load-queue.md#2) | active | [C19](#case-19), [C53](#case-53) | PASS: 2 |
| S-REUSE-MULTILAP | VLQ-REUSE / inferred | [VirtualLoadQueue/design&#95;&#95;virtual-load-queue.md&#35;2](../../VirtualLoadQueue/design__virtual-load-queue.md#2) | active | [C15](#case-15), [C54](#case-54) | PASS: 2 |
| S-REUSE-OLD-SLOT | VLQ-REUSE / inferred | [VirtualLoadQueue/design&#95;&#95;virtual-load-queue.md&#35;2](../../VirtualLoadQueue/design__virtual-load-queue.md#2) | active | [C15](#case-15), [C55](#case-55) | PASS: 2 |
| S-REUSE-WRAP | VLQ-REUSE / inferred | [VirtualLoadQueue/design&#95;&#95;virtual-load-queue.md&#35;2](../../VirtualLoadQueue/design__virtual-load-queue.md#2) | active | [C15](#case-15), [C56](#case-56) | PASS: 2 |
| S-TIMING-CONT-BATCH | VLQ-TIMING / inferred | [VirtualLoadQueue/design&#95;&#95;virtual-load-queue.md&#35;3](../../VirtualLoadQueue/design__virtual-load-queue.md#3) | active | [C16](#case-16), [C57](#case-57) | PASS: 2 |
| S-TIMING-PHASE | VLQ-TIMING / inferred | [VirtualLoadQueue/design&#95;&#95;virtual-load-queue.md&#35;3](../../VirtualLoadQueue/design__virtual-load-queue.md#3) | active | [C16](#case-16), [C58](#case-58) | PASS: 2 |
| S-TIMING-SAMECYCLE-WB | VLQ-TIMING / inferred | [VirtualLoadQueue/design&#95;&#95;virtual-load-queue.md&#35;3](../../VirtualLoadQueue/design__virtual-load-queue.md#3) | active | [C16](#case-16), [C59](#case-59) | PASS: 2 |

### Bug / issue records

Failed case count: 0. Current-run issue record count: 0. Independent root-cause count: not established. Each current failure needs its own CASE report.

### Detailed cases

Look up the exact nodeid in [cases.json](../results/20261225T171749Z-52f7a414/cases.json) for full phase fields, capture text and truncation counts. Scenario tags refer to the planned contracts above. Implementation status, accepted stimulus, actual comparisons and per-UID completion are not established by this run receipt. Captured messages are not parsed into comparisons, completion or effective seed evidence. Waveform links do not prove analysis or continued file availability.

<a id="case-1"></a>

<details><summary>C1 · PASS · tests/test&#95;basic&#95;api.py::test&#95;api&#95;completion&#95;gating&#95;blocks&#95;head&#95;until&#95;legal&#95;writeback</summary>

- selftest: false; roles: api; scenario tags: S-ALLOC-SINGLE, S-COMPLETE-BOTH, S-COMPLETE-NEEDREP, S-COMPLETE-NOADDR, S-COMPLETE-NORMAL
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualLoadQueue; source: /home/piyan/XS/workspace/output/task-000030/workspace/ut&#95;project/dut/VirtualLoadQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03065394191071391 | not recorded |
| call | passed | 0.07121269102208316 | not recorded |
| teardown | passed | 0.0466991369612515 | not recorded |

</details>

<a id="case-2"></a>

<details><summary>C2 · PASS · tests/test&#95;basic&#95;api.py::test&#95;api&#95;reset&#95;baseline&#95;idle&#95;and&#95;first&#95;release</summary>

- selftest: false; roles: api; scenario tags: S-ALLOC-SINGLE, S-COMPLETE-NORMAL, S-IDLE-EMPTY, S-RESET-EMPTY
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualLoadQueue; source: /home/piyan/XS/workspace/output/task-000030/workspace/ut&#95;project/dut/VirtualLoadQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0559790360275656 | not recorded |
| call | passed | 0.07050327910110354 | not recorded |
| teardown | passed | 0.05166188394650817 | not recorded |

</details>

<a id="case-3"></a>

<details><summary>C3 · PASS · tests/test&#95;basic&#95;api.py::test&#95;api&#95;valid&#95;gating&#95;toxic&#95;invalid&#95;payloads</summary>

- selftest: false; roles: api; scenario tags: S-IDLE-TOXIC, S-IFACE-BIND
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualLoadQueue; source: /home/piyan/XS/workspace/output/task-000030/workspace/ut&#95;project/dut/VirtualLoadQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.04337187693454325 | not recorded |
| call | passed | 0.07284142100252211 | not recorded |
| teardown | passed | 0.04829182894900441 | not recorded |

</details>

<a id="case-4"></a>

<details><summary>C4 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;bundle&#95;binds&#95;all&#95;exported&#95;ports&#95;with&#95;unique&#95;ownership</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualLoadQueue; source: /home/piyan/XS/workspace/output/task-000030/workspace/ut&#95;project/dut/VirtualLoadQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03129019704647362 | not recorded |
| call | passed | 0.0040833549574017525 | not recorded |
| teardown | passed | 0.05088153714314103 | not recorded |

</details>

<a id="case-5"></a>

<details><summary>C5 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;bundle&#95;rejects&#95;duplicate&#95;driver&#95;and&#95;claim&#95;conflict</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0002712840214371681 | not recorded |
| call | passed | 0.0007241389248520136 | not recorded |
| teardown | passed | 0.00014112703502178192 | not recorded |

</details>

<a id="case-6"></a>

<details><summary>C6 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;bundle&#95;rejects&#95;unclaimed&#95;or&#95;missing&#95;exported&#95;port</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualLoadQueue; source: /home/piyan/XS/workspace/output/task-000030/workspace/ut&#95;project/dut/VirtualLoadQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027339219814166427 | not recorded |
| call | passed | 0.0009846689645200968 | not recorded |
| teardown | passed | 0.036515600979328156 | not recorded |

</details>

<a id="case-7"></a>

<details><summary>C7 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;bundle&#95;rejects&#95;width&#95;and&#95;direction&#95;mismatch</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualLoadQueue; source: /home/piyan/XS/workspace/output/task-000030/workspace/ut&#95;project/dut/VirtualLoadQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.025468728970736265 | not recorded |
| call | passed | 0.0022997211199253798 | not recorded |
| teardown | passed | 0.042117634089663625 | not recorded |

</details>

<a id="case-8"></a>

<details><summary>C8 · PASS · tests/test&#95;env&#95;fixture&#95;selftest.py::test&#95;env&#95;checker&#95;valid&#95;gated&#95;output&#95;controls</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00015492993406951427 | not recorded |
| call | passed | 0.0008693020790815353 | not recorded |
| teardown | passed | 0.00012968387454748154 | not recorded |

</details>

<a id="case-9"></a>

<details><summary>C9 · PASS · tests/test&#95;env&#95;fixture&#95;selftest.py::test&#95;env&#95;coverage&#95;snapshot&#95;keys&#95;match&#95;contract</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualLoadQueue; source: /home/piyan/XS/workspace/output/task-000030/workspace/ut&#95;project/dut/VirtualLoadQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03062191605567932 | not recorded |
| call | passed | 0.029539870098233223 | not recorded |
| teardown | passed | 0.03412249498069286 | not recorded |

</details>

<a id="case-10"></a>

<details><summary>C10 · PASS · tests/test&#95;env&#95;fixture&#95;selftest.py::test&#95;env&#95;driver&#95;rejects&#95;bad&#95;fields&#95;and&#95;widths</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00023710587993264198 | not recorded |
| call | passed | 0.0007046798709779978 | not recorded |
| teardown | passed | 0.0001548919826745987 | not recorded |

</details>

<a id="case-11"></a>

<details><summary>C11 · PASS · tests/test&#95;env&#95;fixture&#95;selftest.py::test&#95;env&#95;monitor&#95;captures&#95;same&#95;edge&#95;snapshots</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualLoadQueue; source: /home/piyan/XS/workspace/output/task-000030/workspace/ut&#95;project/dut/VirtualLoadQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03876678901724517 | not recorded |
| call | passed | 0.025347780901938677 | not recorded |
| teardown | passed | 0.0410402319394052 | not recorded |

</details>

<a id="case-12"></a>

<details><summary>C12 · PASS · tests/test&#95;env&#95;fixture&#95;selftest.py::test&#95;env&#95;obligation&#95;completion&#95;controls</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0001278130803257227 | not recorded |
| call | passed | 0.0006144491489976645 | not recorded |
| teardown | passed | 0.00014558015391230583 | not recorded |

</details>

<a id="case-13"></a>

<details><summary>C13 · PASS · tests/test&#95;env&#95;fixture&#95;selftest.py::test&#95;env&#95;transaction&#95;api&#95;validates&#95;domain&#95;and&#95;phases</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualLoadQueue; source: /home/piyan/XS/workspace/output/task-000030/workspace/ut&#95;project/dut/VirtualLoadQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.033129025949165225 | not recorded |
| call | passed | 0.026134388986974955 | not recorded |
| teardown | passed | 0.045437203953042626 | not recorded |

</details>

<a id="case-14"></a>

<details><summary>C14 · PASS · tests/test&#95;fixture&#95;probe.py::test&#95;native&#95;dut&#95;fixture</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualLoadQueue; source: /home/piyan/XS/workspace/output/task-000030/workspace/ut&#95;project/dut/VirtualLoadQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027753802947700024 | not recorded |
| call | passed | 0.0004916989710181952 | not recorded |
| teardown | passed | 0.044952145079150796 | not recorded |

</details>

<a id="case-15"></a>

<details><summary>C15 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;capacity&#95;wrap&#95;and&#95;reuse</summary>

- selftest: false; roles: random; scenario tags: S-CAP-CROSSTAIL, S-CAP-EXACT120, S-CAP-REMAIN1, S-CAP-REMAIN2, S-REUSE-MULTILAP, S-REUSE-OLD-SLOT, S-REUSE-WRAP
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualLoadQueue; source: /home/piyan/XS/workspace/output/task-000030/workspace/ut&#95;project/dut/VirtualLoadQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.038680552039295435 | not recorded |
| call | passed | 1.2980287650134414 | not recorded |
| teardown | passed | 0.045983933843672276 | not recorded |

</details>

<a id="case-16"></a>

<details><summary>C16 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;mixed&#95;dispatch&#95;complete&#95;release</summary>

- selftest: false; roles: random; scenario tags: S-ALLOC-ALL8, S-ALLOC-MULTI, S-ALLOC-SINGLE, S-ALLOC-ZERO-SPARSE, S-COMPLETE-BOTH, S-COMPLETE-NEEDREP, S-COMPLETE-NOADDR, S-COMPLETE-NORMAL, S-IDLE-OCCUPIED, S-IDLE-TOXIC, S-ORDER-MAX8, S-ORDER-OOO, S-ORDER-PARTIAL, S-TIMING-CONT-BATCH, S-TIMING-PHASE, S-TIMING-SAMECYCLE-WB
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualLoadQueue; source: /home/piyan/XS/workspace/output/task-000030/workspace/ut&#95;project/dut/VirtualLoadQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03385187708772719 | not recorded |
| call | passed | 0.31558479298837483 | not recorded |
| teardown | passed | 0.07428706414066255 | not recorded |

</details>

<a id="case-17"></a>

<details><summary>C17 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;recovery&#95;tail&#95;clamp</summary>

- selftest: false; roles: random; scenario tags: S-RACE-RELEASE-RECOVER, S-RECOVER-TAIL-CLAMP
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualLoadQueue; source: /home/piyan/XS/workspace/output/task-000030/workspace/ut&#95;project/dut/VirtualLoadQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03152010403573513 | not recorded |
| call | passed | 0.10185748105868697 | not recorded |
| teardown | passed | 0.04985276097431779 | not recorded |

</details>

<a id="case-18"></a>

<details><summary>C18 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;redirect&#95;flush&#95;and&#95;recovery</summary>

- selftest: false; roles: random; scenario tags: S-CAP-REDIRECT-FULL, S-IDLE-PIPELINE, S-ORDER-REDIRECT-EXCL, S-RACE-DISPATCH-REDIRECT, S-RACE-REUSE-AFTER-RECOVER, S-RACE-WB-REDIRECT, S-RECOVER-ADJACENT, S-RECOVER-CONT, S-RECOVER-OLDRELEASE, S-RECOVER-SINGLE, S-REDIRECT-ALL, S-REDIRECT-FLUSHAFTER, S-REDIRECT-FLUSHITSELF, S-REDIRECT-FORMERLATTER, S-REDIRECT-ROBWRAP, S-REDIRECT-SAMEDISPATCH, S-REDIRECT-ZERO
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualLoadQueue; source: /home/piyan/XS/workspace/output/task-000030/workspace/ut&#95;project/dut/VirtualLoadQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03061767085455358 | not recorded |
| call | passed | 0.7005786239169538 | not recorded |
| teardown | passed | 0.0525305881164968 | not recorded |

</details>

<a id="case-19"></a>

<details><summary>C19 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;reset&#95;contexts</summary>

- selftest: false; roles: random; scenario tags: S-RESET-INFLIGHT, S-RESET-NOSYNCPIPE, S-RESET-RECOVER
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualLoadQueue; source: /home/piyan/XS/workspace/output/task-000030/workspace/ut&#95;project/dut/VirtualLoadQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.028332883957773447 | not recorded |
| call | passed | 0.17733149486593902 | not recorded |
| teardown | passed | 0.043587842024862766 | not recorded |

</details>

<a id="case-20"></a>

<details><summary>C20 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;alloc&#95;all8</summary>

- selftest: false; roles: —; scenario tags: S-ALLOC-ALL8
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualLoadQueue; source: /home/piyan/XS/workspace/output/task-000030/workspace/ut&#95;project/dut/VirtualLoadQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03557413979433477 | not recorded |
| call | passed | 0.09696948993951082 | not recorded |
| teardown | passed | 0.043348932871595025 | not recorded |

</details>

<a id="case-21"></a>

<details><summary>C21 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;alloc&#95;multi</summary>

- selftest: false; roles: —; scenario tags: S-ALLOC-MULTI
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualLoadQueue; source: /home/piyan/XS/workspace/output/task-000030/workspace/ut&#95;project/dut/VirtualLoadQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.033144135028123856 | not recorded |
| call | passed | 0.07094706012867391 | not recorded |
| teardown | passed | 0.04297132696956396 | not recorded |

</details>

<a id="case-22"></a>

<details><summary>C22 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;alloc&#95;zero&#95;sparse</summary>

- selftest: false; roles: —; scenario tags: S-ALLOC-ZERO-SPARSE
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualLoadQueue; source: /home/piyan/XS/workspace/output/task-000030/workspace/ut&#95;project/dut/VirtualLoadQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.030998150119557977 | not recorded |
| call | passed | 0.043924011988565326 | not recorded |
| teardown | passed | 0.049889737041667104 | not recorded |

</details>

<a id="case-23"></a>

<details><summary>C23 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;cap&#95;crosstail</summary>

- selftest: false; roles: —; scenario tags: S-CAP-CROSSTAIL
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualLoadQueue; source: /home/piyan/XS/workspace/output/task-000030/workspace/ut&#95;project/dut/VirtualLoadQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03623678209260106 | not recorded |
| call | passed | 0.25889063999056816 | not recorded |
| teardown | passed | 0.055647511035203934 | not recorded |

</details>

<a id="case-24"></a>

<details><summary>C24 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;cap&#95;exact120</summary>

- selftest: false; roles: —; scenario tags: S-CAP-EXACT120
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualLoadQueue; source: /home/piyan/XS/workspace/output/task-000030/workspace/ut&#95;project/dut/VirtualLoadQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.029325274983420968 | not recorded |
| call | passed | 0.21886216383427382 | not recorded |
| teardown | passed | 0.04866805113852024 | not recorded |

</details>

<a id="case-25"></a>

<details><summary>C25 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;cap&#95;redirect&#95;full</summary>

- selftest: false; roles: —; scenario tags: S-CAP-REDIRECT-FULL
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualLoadQueue; source: /home/piyan/XS/workspace/output/task-000030/workspace/ut&#95;project/dut/VirtualLoadQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03669314086437225 | not recorded |
| call | passed | 0.287949024932459 | not recorded |
| teardown | passed | 0.05985285108909011 | not recorded |

</details>

<a id="case-26"></a>

<details><summary>C26 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;cap&#95;remain1</summary>

- selftest: false; roles: —; scenario tags: S-CAP-REMAIN1
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualLoadQueue; source: /home/piyan/XS/workspace/output/task-000030/workspace/ut&#95;project/dut/VirtualLoadQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03249984490685165 | not recorded |
| call | passed | 0.23380856518633664 | not recorded |
| teardown | passed | 0.048506452003493905 | not recorded |

</details>

<a id="case-27"></a>

<details><summary>C27 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;cap&#95;remain2</summary>

- selftest: false; roles: —; scenario tags: S-CAP-REMAIN2
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualLoadQueue; source: /home/piyan/XS/workspace/output/task-000030/workspace/ut&#95;project/dut/VirtualLoadQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02926310896873474 | not recorded |
| call | passed | 0.2290740718599409 | not recorded |
| teardown | passed | 0.053701282013207674 | not recorded |

</details>

<a id="case-28"></a>

<details><summary>C28 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;idle&#95;occupied</summary>

- selftest: false; roles: —; scenario tags: S-IDLE-OCCUPIED
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualLoadQueue; source: /home/piyan/XS/workspace/output/task-000030/workspace/ut&#95;project/dut/VirtualLoadQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.028378066141158342 | not recorded |
| call | passed | 0.0479816731531173 | not recorded |
| teardown | passed | 0.4885618700645864 | not recorded |

</details>

<a id="case-29"></a>

<details><summary>C29 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;idle&#95;pipeline</summary>

- selftest: false; roles: —; scenario tags: S-IDLE-PIPELINE
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualLoadQueue; source: /home/piyan/XS/workspace/output/task-000030/workspace/ut&#95;project/dut/VirtualLoadQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.08122895890846848 | not recorded |
| call | passed | 0.070414052112028 | not recorded |
| teardown | passed | 0.04983789403922856 | not recorded |

</details>

<a id="case-30"></a>

<details><summary>C30 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;order&#95;max8</summary>

- selftest: false; roles: —; scenario tags: S-ORDER-MAX8
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualLoadQueue; source: /home/piyan/XS/workspace/output/task-000030/workspace/ut&#95;project/dut/VirtualLoadQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.031058561988174915 | not recorded |
| call | passed | 0.06823458196595311 | not recorded |
| teardown | passed | 0.05552152497693896 | not recorded |

</details>

<a id="case-31"></a>

<details><summary>C31 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;order&#95;ooo</summary>

- selftest: false; roles: —; scenario tags: S-ORDER-OOO
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualLoadQueue; source: /home/piyan/XS/workspace/output/task-000030/workspace/ut&#95;project/dut/VirtualLoadQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.030228392919525504 | not recorded |
| call | passed | 0.05712934001348913 | not recorded |
| teardown | passed | 0.04225595109164715 | not recorded |

</details>

<a id="case-32"></a>

<details><summary>C32 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;order&#95;partial</summary>

- selftest: false; roles: —; scenario tags: S-ORDER-PARTIAL
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualLoadQueue; source: /home/piyan/XS/workspace/output/task-000030/workspace/ut&#95;project/dut/VirtualLoadQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.031099400017410517 | not recorded |
| call | passed | 0.05058327014558017 | not recorded |
| teardown | passed | 0.04496388207189739 | not recorded |

</details>

<a id="case-33"></a>

<details><summary>C33 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;order&#95;redirect&#95;excl</summary>

- selftest: false; roles: —; scenario tags: S-ORDER-REDIRECT-EXCL
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualLoadQueue; source: /home/piyan/XS/workspace/output/task-000030/workspace/ut&#95;project/dut/VirtualLoadQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03338504605926573 | not recorded |
| call | passed | 0.03289110492914915 | not recorded |
| teardown | passed | 0.042065585032105446 | not recorded |

</details>

<a id="case-34"></a>

<details><summary>C34 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;race&#95;dispatch&#95;redirect</summary>

- selftest: false; roles: —; scenario tags: S-RACE-DISPATCH-REDIRECT
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualLoadQueue; source: /home/piyan/XS/workspace/output/task-000030/workspace/ut&#95;project/dut/VirtualLoadQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.038416160037741065 | not recorded |
| call | passed | 0.05230045807547867 | not recorded |
| teardown | passed | 0.05047254706732929 | not recorded |

</details>

<a id="case-35"></a>

<details><summary>C35 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;race&#95;release&#95;recover</summary>

- selftest: false; roles: —; scenario tags: S-RACE-RELEASE-RECOVER
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualLoadQueue; source: /home/piyan/XS/workspace/output/task-000030/workspace/ut&#95;project/dut/VirtualLoadQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.033901071175932884 | not recorded |
| call | passed | 0.049180423840880394 | not recorded |
| teardown | passed | 0.051897683180868626 | not recorded |

</details>

<a id="case-36"></a>

<details><summary>C36 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;race&#95;reuse&#95;after&#95;recover</summary>

- selftest: false; roles: —; scenario tags: S-RACE-REUSE-AFTER-RECOVER
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualLoadQueue; source: /home/piyan/XS/workspace/output/task-000030/workspace/ut&#95;project/dut/VirtualLoadQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.041224783984944224 | not recorded |
| call | passed | 0.10404657595790923 | not recorded |
| teardown | passed | 0.04743207199499011 | not recorded |

</details>

<a id="case-37"></a>

<details><summary>C37 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;race&#95;wb&#95;redirect</summary>

- selftest: false; roles: —; scenario tags: S-RACE-WB-REDIRECT
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualLoadQueue; source: /home/piyan/XS/workspace/output/task-000030/workspace/ut&#95;project/dut/VirtualLoadQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.034356268122792244 | not recorded |
| call | passed | 0.04830142902210355 | not recorded |
| teardown | passed | 0.058163019828498363 | not recorded |

</details>

<a id="case-38"></a>

<details><summary>C38 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;recover&#95;adjacent</summary>

- selftest: false; roles: —; scenario tags: S-RECOVER-ADJACENT
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualLoadQueue; source: /home/piyan/XS/workspace/output/task-000030/workspace/ut&#95;project/dut/VirtualLoadQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03301151120103896 | not recorded |
| call | passed | 0.05186974094249308 | not recorded |
| teardown | passed | 0.0618000200483948 | not recorded |

</details>

<a id="case-39"></a>

<details><summary>C39 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;recover&#95;cont</summary>

- selftest: false; roles: —; scenario tags: S-RECOVER-CONT
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualLoadQueue; source: /home/piyan/XS/workspace/output/task-000030/workspace/ut&#95;project/dut/VirtualLoadQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.042515046894550323 | not recorded |
| call | passed | 0.07101524085737765 | not recorded |
| teardown | passed | 0.05534843192435801 | not recorded |

</details>

<a id="case-40"></a>

<details><summary>C40 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;recover&#95;oldrelease</summary>

- selftest: false; roles: —; scenario tags: S-RECOVER-OLDRELEASE
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualLoadQueue; source: /home/piyan/XS/workspace/output/task-000030/workspace/ut&#95;project/dut/VirtualLoadQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.035099192056804895 | not recorded |
| call | passed | 0.045027635991573334 | not recorded |
| teardown | passed | 0.06871275906451046 | not recorded |

</details>

<a id="case-41"></a>

<details><summary>C41 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;recover&#95;single</summary>

- selftest: false; roles: —; scenario tags: S-RECOVER-SINGLE
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualLoadQueue; source: /home/piyan/XS/workspace/output/task-000030/workspace/ut&#95;project/dut/VirtualLoadQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.045899647986516356 | not recorded |
| call | passed | 0.04723087092861533 | not recorded |
| teardown | passed | 0.06818205397576094 | not recorded |

</details>

<a id="case-42"></a>

<details><summary>C42 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;recover&#95;tail&#95;clamp</summary>

- selftest: false; roles: —; scenario tags: S-RECOVER-TAIL-CLAMP
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualLoadQueue; source: /home/piyan/XS/workspace/output/task-000030/workspace/ut&#95;project/dut/VirtualLoadQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03456249297596514 | not recorded |
| call | passed | 0.08180584199726582 | not recorded |
| teardown | passed | 0.04860269604250789 | not recorded |

</details>

<a id="case-43"></a>

<details><summary>C43 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;redirect&#95;all</summary>

- selftest: false; roles: —; scenario tags: S-REDIRECT-ALL
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualLoadQueue; source: /home/piyan/XS/workspace/output/task-000030/workspace/ut&#95;project/dut/VirtualLoadQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02915282896719873 | not recorded |
| call | passed | 0.08758750092238188 | not recorded |
| teardown | passed | 0.05321517586708069 | not recorded |

</details>

<a id="case-44"></a>

<details><summary>C44 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;redirect&#95;flushafter</summary>

- selftest: false; roles: —; scenario tags: S-REDIRECT-FLUSHAFTER
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualLoadQueue; source: /home/piyan/XS/workspace/output/task-000030/workspace/ut&#95;project/dut/VirtualLoadQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.034366162959486246 | not recorded |
| call | passed | 0.06346551002934575 | not recorded |
| teardown | passed | 0.5746979010291398 | not recorded |

</details>

<a id="case-45"></a>

<details><summary>C45 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;redirect&#95;flushitself</summary>

- selftest: false; roles: —; scenario tags: S-REDIRECT-FLUSHITSELF
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualLoadQueue; source: /home/piyan/XS/workspace/output/task-000030/workspace/ut&#95;project/dut/VirtualLoadQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03339477512054145 | not recorded |
| call | passed | 0.04919483419507742 | not recorded |
| teardown | passed | 0.048622953006997705 | not recorded |

</details>

<a id="case-46"></a>

<details><summary>C46 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;redirect&#95;formerlatter</summary>

- selftest: false; roles: —; scenario tags: S-REDIRECT-FORMERLATTER
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualLoadQueue; source: /home/piyan/XS/workspace/output/task-000030/workspace/ut&#95;project/dut/VirtualLoadQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0309196338057518 | not recorded |
| call | passed | 0.1397630621213466 | not recorded |
| teardown | passed | 0.04067781288176775 | not recorded |

</details>

<a id="case-47"></a>

<details><summary>C47 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;redirect&#95;robwrap</summary>

- selftest: false; roles: —; scenario tags: S-REDIRECT-ROBWRAP
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualLoadQueue; source: /home/piyan/XS/workspace/output/task-000030/workspace/ut&#95;project/dut/VirtualLoadQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03114960715174675 | not recorded |
| call | passed | 0.04775697411969304 | not recorded |
| teardown | passed | 0.05725950398482382 | not recorded |

</details>

<a id="case-48"></a>

<details><summary>C48 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;redirect&#95;samedispatch</summary>

- selftest: false; roles: —; scenario tags: S-REDIRECT-SAMEDISPATCH
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualLoadQueue; source: /home/piyan/XS/workspace/output/task-000030/workspace/ut&#95;project/dut/VirtualLoadQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.046108974143862724 | not recorded |
| call | passed | 0.049018949968740344 | not recorded |
| teardown | passed | 0.05295208306051791 | not recorded |

</details>

<a id="case-49"></a>

<details><summary>C49 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;redirect&#95;zero</summary>

- selftest: false; roles: —; scenario tags: S-REDIRECT-ZERO
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualLoadQueue; source: /home/piyan/XS/workspace/output/task-000030/workspace/ut&#95;project/dut/VirtualLoadQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03446623799391091 | not recorded |
| call | passed | 0.06252300296910107 | not recorded |
| teardown | passed | 0.04309952002950013 | not recorded |

</details>

<a id="case-50"></a>

<details><summary>C50 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;reset&#95;inflight</summary>

- selftest: false; roles: —; scenario tags: S-RESET-INFLIGHT
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualLoadQueue; source: /home/piyan/XS/workspace/output/task-000030/workspace/ut&#95;project/dut/VirtualLoadQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.031033049104735255 | not recorded |
| call | passed | 0.07128291483968496 | not recorded |
| teardown | passed | 0.49866638891398907 | not recorded |

</details>

<a id="case-51"></a>

<details><summary>C51 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;reset&#95;inflight&#95;only</summary>

- selftest: false; roles: —; scenario tags: S-RESET-INFLIGHT
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualLoadQueue; source: /home/piyan/XS/workspace/output/task-000030/workspace/ut&#95;project/dut/VirtualLoadQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.045018868055194616 | not recorded |
| call | passed | 0.1013854150660336 | not recorded |
| teardown | passed | 0.08235726389102638 | not recorded |

</details>

<a id="case-52"></a>

<details><summary>C52 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;reset&#95;nosyncpipe</summary>

- selftest: false; roles: —; scenario tags: S-RESET-NOSYNCPIPE
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualLoadQueue; source: /home/piyan/XS/workspace/output/task-000030/workspace/ut&#95;project/dut/VirtualLoadQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.040646499022841454 | not recorded |
| call | passed | 0.08466633805073798 | not recorded |
| teardown | passed | 0.0451856330037117 | not recorded |

</details>

<a id="case-53"></a>

<details><summary>C53 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;reset&#95;recover</summary>

- selftest: false; roles: —; scenario tags: S-RESET-RECOVER
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualLoadQueue; source: /home/piyan/XS/workspace/output/task-000030/workspace/ut&#95;project/dut/VirtualLoadQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03128805314190686 | not recorded |
| call | passed | 0.06604077410884202 | not recorded |
| teardown | passed | 0.0443320251069963 | not recorded |

</details>

<a id="case-54"></a>

<details><summary>C54 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;reuse&#95;multilap</summary>

- selftest: false; roles: —; scenario tags: S-REUSE-MULTILAP
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualLoadQueue; source: /home/piyan/XS/workspace/output/task-000030/workspace/ut&#95;project/dut/VirtualLoadQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0390610140748322 | not recorded |
| call | passed | 0.6225779429078102 | not recorded |
| teardown | passed | 0.058720791013911366 | not recorded |

</details>

<a id="case-55"></a>

<details><summary>C55 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;reuse&#95;old&#95;slot</summary>

- selftest: false; roles: —; scenario tags: S-REUSE-OLD-SLOT
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualLoadQueue; source: /home/piyan/XS/workspace/output/task-000030/workspace/ut&#95;project/dut/VirtualLoadQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.042800430906936526 | not recorded |
| call | passed | 0.2846274811308831 | not recorded |
| teardown | passed | 0.05458119115792215 | not recorded |

</details>

<a id="case-56"></a>

<details><summary>C56 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;reuse&#95;wrap</summary>

- selftest: false; roles: —; scenario tags: S-REUSE-WRAP
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualLoadQueue; source: /home/piyan/XS/workspace/output/task-000030/workspace/ut&#95;project/dut/VirtualLoadQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0299205610062927 | not recorded |
| call | passed | 0.20231460500508547 | not recorded |
| teardown | passed | 0.06263066898100078 | not recorded |

</details>

<a id="case-57"></a>

<details><summary>C57 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;timing&#95;cont&#95;batch</summary>

- selftest: false; roles: —; scenario tags: S-TIMING-CONT-BATCH
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualLoadQueue; source: /home/piyan/XS/workspace/output/task-000030/workspace/ut&#95;project/dut/VirtualLoadQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.032351907109841704 | not recorded |
| call | passed | 0.052610615035519004 | not recorded |
| teardown | passed | 0.046719411853700876 | not recorded |

</details>

<a id="case-58"></a>

<details><summary>C58 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;timing&#95;phase</summary>

- selftest: false; roles: —; scenario tags: S-TIMING-PHASE
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualLoadQueue; source: /home/piyan/XS/workspace/output/task-000030/workspace/ut&#95;project/dut/VirtualLoadQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.029298569075763226 | not recorded |
| call | passed | 0.037102330941706896 | not recorded |
| teardown | passed | 0.04380178893916309 | not recorded |

</details>

<a id="case-59"></a>

<details><summary>C59 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;timing&#95;samecycle&#95;wb</summary>

- selftest: false; roles: —; scenario tags: S-TIMING-SAMECYCLE-WB
- declared_native_seed: 17; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualLoadQueue; source: /home/piyan/XS/workspace/output/task-000030/workspace/ut&#95;project/dut/VirtualLoadQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.030813463032245636 | not recorded |
| call | passed | 0.03699469589628279 | not recorded |
| teardown | passed | 0.04603064199909568 | not recorded |

</details>

### Run provenance and original artifacts

- Recorded runtime: python: /home/piyan/.venvs/ucagent/bin/python; toffee&#95;module: /home/piyan/.venvs/ucagent/lib/python3.12/site-packages/toffee/&#95;&#95;init&#95;&#95;.py; toffee&#95;version: 2.4.1; xcomm&#95;version: 2.1.0
- Recorded selection: keyword: ; markers: ; targets: tests
- Recorded exit code: 0 (not a hardware verdict)
- Source-map identity: files: 49; sha256: fb22977457691c4f84d6f57a5f2234f502aee3a3b5da8804c29c3436d0d77ab1
- Receipt signature: d02e9c2b5b9fa9eb0ebe381e5c29c56e641799241376f4073508ee3d90be66fa

The receipt and manifest retain source hashes and build identities. Equal requested or declared seeds do not establish identical native stimulus across versions.

- [results/20261225T171749Z-52f7a414/cases.json](../results/20261225T171749Z-52f7a414/cases.json)
- [results/20261225T171749Z-52f7a414/junit.xml](../results/20261225T171749Z-52f7a414/junit.xml)
- [results/20261225T171749Z-52f7a414/manifest.json](../results/20261225T171749Z-52f7a414/manifest.json)
- [results/20261225T171749Z-52f7a414/receipt.json](../results/20261225T171749Z-52f7a414/receipt.json)
- [results/20261225T171749Z-52f7a414/stderr.log](../results/20261225T171749Z-52f7a414/stderr.log)
- [results/20261225T171749Z-52f7a414/stdout.log](../results/20261225T171749Z-52f7a414/stdout.log)

<!-- toffee-ut-summary:end -->
