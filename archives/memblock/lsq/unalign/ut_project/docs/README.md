
# UnalignQueue 验证报告（本轮交付说明）

## 结论与可交付内容

本报告交付 UnalignQueue 的 Toffee 单元验证结果：当前签名完整运行 results/20261225T182137Z-6013018a 覆盖环境自检与功能场景，全部节点判定为 PASS，无 FAIL/ERROR/UNCERTAIN，无失败节点，因此未创建 docs/bugs/open 下的 CASE 报告。该结论表示在本工程当前推断判据下用例通过，不代表已获得独立规格确认，也不代表硬件验收通过；机器生成的计数、覆盖结果与节点明细以下方 ToffeeUT result 摘要块和 delivery-summary.json 为准。

## 实际验收范围

- 环境与事务：ut_project 的 Toffee 环境、端口绑定、驱动/监视、独立账本 checker、功能覆盖与场景模板，经 selftest/envcheck 节点验证。
- 功能场景：功能节点覆盖 docs/spec/verification/UnalignQueue.md 中全部 active 场景（accept/admit 身份匹配与双路、容量满/空/同拍消费、SQ 顺序与回绕、页号保存与低 12 位清零、背压保持、转发可见性、redirect 取消/幸存/回绕、reset 中止、槽位复用、并发随机等）。
- 覆盖：功能覆盖已采集并复核；原生 line/branch/toggle 覆盖已采集并完成审阅，阈值满足，零计数点均登记 justified（非 DUT 事务 RTL 的初始化/顶层退出包装代码），明细见 docs/reviews/UnalignQueue-stage-evidence.md。
- 审阅证据：docs/reviews/UnalignQueue-stage-evidence.md 的 refine_tests、random、line_coverage、review 均绑定当前 full 运行 results/20261225T182137Z-6013018a 与 seed 969254；静态审阅见 docs/reviews/UnalignQueue-static-review.md。

## 已知 gap 与未证明范围

- 规格依据：document_mode=derive，启动时未提供独立规格文件，全部 requirements 与场景 oracle 仍为 inferred；因此交付状态为 INCOMPLETE，需设计负责人/用户提供启动时捕获的独立合同并重启确认。
- UQ-EXIT-SCOPE 与 UQ-SOURCE-VERSION 保持 open/deferred：前者缺用户对交付验收口径的确认，后者缺目标基线版本与文档权威性确认（文档引用 NewStoreQueue.scala:1430-1515，而提供源码中类定义位于 1501-1587 行）。
- 域外/未闭合场景：S-EXCLUDED-ADMIT、S-EXCLUDED-REDIRECT-COMMITTED、S-UPPER-SECOND-PAGE、S-UNALLOCATED-NA 属合法输入域外或不适用，由上游 STA/SQ 适配层、ForwardModule/DeqModule 或整核验收承接，本层未通过仿真闭合。
- 静态候选：S-UQ-REDIRECT-CONSUME-1 与 S-UQ-ADMIT-NONONEHOT-1 为 out-of-domain（inferred 依据）；S-UQ-RESET-READY-1 仍为 unconfirmed，需独立 reset 握手合同及 reset 拍带 valid 的成对实验。
- cancel_count=2 场景依赖 inferred 的 committed-prefix 解释（head_committed=False），需设计负责人确认 committed-prefix 合同。
- 未分配/已取消槽 payload 不比较，debugRobIdx 无导出端口属上层范围。

## 设施状态

当前签名 full 运行无设施错误、无失败节点；selftest/envcheck 节点全部通过。因此没有需要逐例对账的 open 缺陷报告，也未预建 reproduce.md/fix.md。

## 下一步与需负责人答复事项

1. 设计负责人/用户提供全部 requirement（含 UQ-RESET 异步复位方式、UQ-ADMIT 合法域、UQ-REDIRECT committed-prefix、UQ-CONCURRENT 排空窗口等）的启动时捕获独立合同；补齐后重启确认并重新评估判据。
2. 用户确认 UQ-EXIT-SCOPE 的交付验收口径，以及 UQ-SOURCE-VERSION 的目标基线与文档权威性。
3. 设计负责人确认 S-UQ-RESET-READY-1 的 reset 握手合同并提供 reset 拍带 valid 的成对实验依据。
4. 域外场景交由对应上层/适配层验证；本层不宣称这些范围已通过。

## 证据位置

- 当前签名 full：results/20261225T182137Z-6013018a（cases.json、receipt.json、manifest.json、functional-coverage.json、coverage.html）。
- 规格与审阅：docs/spec/design/UnalignQueue.md、docs/spec/verification/UnalignQueue.md、docs/reviews/UnalignQueue-stage-evidence.md、docs/reviews/UnalignQueue-static-review.md。

<!-- toffee-ut-summary:start -->

## ToffeeUT result

**Delivery status: INCOMPLETE**

- Run: [results/20261225T182137Z-6013018a](../results/20261225T182137Z-6013018a)
- Full selection: true; requested seed: 969254
- Full machine evidence: [delivery-summary.json](delivery-summary.json)

Counts are exact pytest nodeids. Non-selftest means functional-candidate selection, not proof of implementation or checking. Exit code 0 and coverage hits are not hardware PASS.

| Case population | Total | Raw outcomes |
|---|---:|---|
| all | 45 | PASS: 45 |
| functional | 32 | PASS: 32 |
| selftest | 13 | PASS: 13 |

### Scope and evidence gaps

- Unconfirmed requirements: UQ-RESET, UQ-ADMIT, UQ-CAPACITY, UQ-ORDER, UQ-PAGE, UQ-FORWARD, UQ-HOLD, UQ-REDIRECT, UQ-REUSE, UQ-IDLE, UQ-CONCURRENT, UQ-EXIT-SCOPE, UQ-SOURCE-VERSION
- Scope exclusions: S-EXCLUDED-ADMIT, S-EXCLUDED-REDIRECT-COMMITTED, S-UPPER-SECOND-PAGE, S-UNALLOCATED-NA, S-EXIT-SCOPE, S-SOURCE-VERSION, static:S-UQ-REDIRECT-CONSUME-1, static:S-UQ-ADMIT-NONONEHOT-1, static:S-UQ-RESET-READY-1
- Static candidates: id: S-UQ-REDIRECT-CONSUME-1; source: UnalignQueue/UnalignQueue.sv; status: out-of-domain, id: S-UQ-ADMIT-NONONEHOT-1; source: UnalignQueue/NewStoreQueue.scala; status: out-of-domain, id: S-UQ-RESET-READY-1; source: UnalignQueue/UnalignQueue.sv; status: unconfirmed

Functional coverage target met: true. Native coverage required: true; review state: complete.

| Native metric | Collection | Hit / found | Zero points | Raw | Effective | Justified | Optional gaps | Target |
|---|---|---:|---:|---:|---:|---:|---:|---|
| line | collected | 44 / 46 | 2 | 95.65% | 100.00% | 2 | 0 | 99% (met) |
| branch | collected | 11 / 12 | 1 | 91.67% | 100.00% | 1 | 0 | 99% (met) |
| toggle | collected | 761 / 761 | 0 | 100.00% | 100.00% | 0 | 0 | 90% (met) |

Coverage artifacts: [/home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/results/20261225T182137Z-6013018a/functional-coverage.json](../results/20261225T182137Z-6013018a/functional-coverage.json); [/home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/results/20261225T182137Z-6013018a/coverage.html](../results/20261225T182137Z-6013018a/coverage.html); [/home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/results/20261225T182137Z-6013018a/native/1301edcccb958740553bd09e4c1794d64eeba23d4b426ad1a0fb518061526a2f/coverage.dat](../results/20261225T182137Z-6013018a/native/1301edcccb958740553bd09e4c1794d64eeba23d4b426ad1a0fb518061526a2f/coverage.dat)

### Scenario-to-case traceability

Each row is a planned contract. Matches are non-selftest cases with a tagged, passed/failed call phase, not proof of native execution or field checking. Raw outcomes are not requirement verdicts; rows can share nodeids.

Maintained contracts: [design](spec/design/UnalignQueue.md); [verification](spec/verification/UnalignQueue.md); [manual reviews](reviews).

| Scenario | Requirement / basis | Source | Scope / reason | Call-phase cases | Raw outcomes |
|---|---|---|---|---|---|
| S-ADMIT-DUAL-DIFF-SQ | UQ-ADMIT / inferred | [UnalignQueue/design&#95;&#95;unalign-queue.md&#35;2,&#35;4](../../UnalignQueue/design__unalign-queue.md#2%2C%234) | active | [C1](#case-1), [C6](#case-6) | PASS: 2 |
| S-ADMIT-MATCH | UQ-ADMIT / inferred | [UnalignQueue/design&#95;&#95;unalign-queue.md&#35;2,&#35;4](../../UnalignQueue/design__unalign-queue.md#2%2C%234) | active | [C3](#case-3), [C7](#case-7) | PASS: 2 |
| S-ADMIT-MISMATCH | UQ-ADMIT / inferred | [UnalignQueue/design&#95;&#95;unalign-queue.md&#35;2,&#35;4](../../UnalignQueue/design__unalign-queue.md#2%2C%234) | active | [C1](#case-1), [C8](#case-8) | PASS: 2 |
| S-ADMIT-SQ-IDENTITY-256 | UQ-ADMIT / inferred | [UnalignQueue/design&#95;&#95;unalign-queue.md&#35;2,&#35;4](../../UnalignQueue/design__unalign-queue.md#2%2C%234) | active | [C32](#case-32) | PASS: 1 |
| S-CAP-EMPTY-NO-BYPASS | UQ-CAPACITY / inferred | [UnalignQueue/design&#95;&#95;unalign-queue.md&#35;2,&#35;4](../../UnalignQueue/design__unalign-queue.md#2%2C%234) | active | [C9](#case-9) | PASS: 1 |
| S-CAP-FILL-FULL | UQ-CAPACITY / inferred | [UnalignQueue/design&#95;&#95;unalign-queue.md&#35;2,&#35;4](../../UnalignQueue/design__unalign-queue.md#2%2C%234) | active | [C10](#case-10) | PASS: 1 |
| S-CAP-FULL-CONSUME-SAME-CYCLE | UQ-CAPACITY / inferred | [UnalignQueue/design&#95;&#95;unalign-queue.md&#35;2,&#35;4](../../UnalignQueue/design__unalign-queue.md#2%2C%234) | active | [C11](#case-11) | PASS: 1 |
| S-CONCURRENT-RANDOM | UQ-CONCURRENT / inferred | [UnalignQueue/design&#95;&#95;unalign-queue.md&#35;4](../../UnalignQueue/design__unalign-queue.md#4) | active | [C33](#case-33) | PASS: 1 |
| S-EXCLUDED-ADMIT | UQ-ADMIT / inferred | [UnalignQueue/design&#95;&#95;unalign-queue.md&#35;2,&#35;4](../../UnalignQueue/design__unalign-queue.md#2%2C%234) | out-of-domain / 合法输入域外，生产者/适配入口静态拒绝，不作为正常功能反例；承接方为 STA/SQ 生产者与适配层。 | No matching call-phase candidates recorded | — |
| S-EXCLUDED-REDIRECT-COMMITTED | UQ-REDIRECT / inferred | [UnalignQueue/design&#95;&#95;unalign-queue.md&#35;1,&#35;2,&#35;4](../../UnalignQueue/design__unalign-queue.md#1%2C%232%2C%234) | out-of-domain / DeqModule committed 前缀合法域外，恢复指针由上层 SQ/ROB 生成并由适配入口拒绝；本层不证明非法组合。 | No matching call-phase candidates recorded | — |
| S-EXIT-SCOPE | UQ-EXIT-SCOPE / open | [pending-user-confirmation](../../pending-user-confirmation) | deferred / 缺用户对交付验收口径的权威确认，非 DUT 仿真可闭合；承接方为用户，确认后关闭。 | No matching call-phase candidates recorded | — |
| S-FORWARD-ACTIVE | UQ-FORWARD / inferred | [UnalignQueue/design&#95;&#95;unalign-queue.md&#35;4](../../UnalignQueue/design__unalign-queue.md#4) | active | [C34](#case-34) | PASS: 1 |
| S-FORWARD-CLEAR | UQ-FORWARD / inferred | [UnalignQueue/design&#95;&#95;unalign-queue.md&#35;4](../../UnalignQueue/design__unalign-queue.md#4) | active | [C35](#case-35) | PASS: 1 |
| S-HOLD-BACKPRESSURE | UQ-HOLD / inferred | [UnalignQueue/design&#95;&#95;unalign-queue.md&#35;2,&#35;4](../../UnalignQueue/design__unalign-queue.md#2%2C%234) | active | [C12](#case-12) | PASS: 1 |
| S-IDLE-DISABLED-PAYLOAD | UQ-IDLE / inferred | [UnalignQueue/design&#95;&#95;unalign-queue.md&#35;2,&#35;4](../../UnalignQueue/design__unalign-queue.md#2%2C%234) | active | [C36](#case-36) | PASS: 1 |
| S-IDLE-EMPTY | UQ-IDLE / inferred | [UnalignQueue/design&#95;&#95;unalign-queue.md&#35;2,&#35;4](../../UnalignQueue/design__unalign-queue.md#2%2C%234) | active | [C13](#case-13) | PASS: 1 |
| S-ORDER-SPARSE | UQ-ORDER / inferred | [UnalignQueue/design&#95;&#95;unalign-queue.md&#35;4](../../UnalignQueue/design__unalign-queue.md#4) | active | [C37](#case-37) | PASS: 1 |
| S-ORDER-WRAP | UQ-ORDER / inferred | [UnalignQueue/design&#95;&#95;unalign-queue.md&#35;4](../../UnalignQueue/design__unalign-queue.md#4) | active | [C38](#case-38) | PASS: 1 |
| S-PAGE-TWO-SLOT | UQ-PAGE / inferred | [UnalignQueue/design&#95;&#95;unalign-queue.md&#35;1,&#35;4](../../UnalignQueue/design__unalign-queue.md#1%2C%234) | active | [C39](#case-39) | PASS: 1 |
| S-PAGE-WALK | UQ-PAGE / inferred | [UnalignQueue/design&#95;&#95;unalign-queue.md&#35;1,&#35;4](../../UnalignQueue/design__unalign-queue.md#1%2C%234) | active | [C40](#case-40) | PASS: 1 |
| S-REDIRECT-CONSECUTIVE | UQ-REDIRECT / inferred | [UnalignQueue/design&#95;&#95;unalign-queue.md&#35;1,&#35;2,&#35;4](../../UnalignQueue/design__unalign-queue.md#1%2C%232%2C%234) | active | [C41](#case-41) | PASS: 1 |
| S-REDIRECT-CONSUME-WITH-CANCEL | UQ-REDIRECT / inferred | [UnalignQueue/design&#95;&#95;unalign-queue.md&#35;1,&#35;2,&#35;4](../../UnalignQueue/design__unalign-queue.md#1%2C%232%2C%234) | active | [C14](#case-14) | PASS: 1 |
| S-REDIRECT-EQUAL-CUTOFF | UQ-REDIRECT / inferred | [UnalignQueue/design&#95;&#95;unalign-queue.md&#35;1,&#35;2,&#35;4](../../UnalignQueue/design__unalign-queue.md#1%2C%232%2C%234) | active | [C15](#case-15) | PASS: 1 |
| S-REDIRECT-PREFIX-SUFFIX | UQ-REDIRECT / inferred | [UnalignQueue/design&#95;&#95;unalign-queue.md&#35;1,&#35;2,&#35;4](../../UnalignQueue/design__unalign-queue.md#1%2C%232%2C%234) | active | [C16](#case-16) | PASS: 1 |
| S-REDIRECT-SQ-FLAGS-WRAP | UQ-REDIRECT / inferred | [UnalignQueue/design&#95;&#95;unalign-queue.md&#35;1,&#35;2,&#35;4](../../UnalignQueue/design__unalign-queue.md#1%2C%232%2C%234) | active | [C42](#case-42) | PASS: 1 |
| S-REDIRECT-ZERO-AND-BLOCK | UQ-REDIRECT / inferred | [UnalignQueue/design&#95;&#95;unalign-queue.md&#35;1,&#35;2,&#35;4](../../UnalignQueue/design__unalign-queue.md#1%2C%232%2C%234) | active | [C43](#case-43) | PASS: 1 |
| S-RESET-EMPTY | UQ-RESET / inferred | [UnalignQueue/design&#95;&#95;unalign-queue.md&#35;2,&#35;4](../../UnalignQueue/design__unalign-queue.md#2%2C%234) | active | [C3](#case-3), [C17](#case-17) | PASS: 2 |
| S-RESET-INFLIGHT | UQ-RESET / inferred | [UnalignQueue/design&#95;&#95;unalign-queue.md&#35;2,&#35;4](../../UnalignQueue/design__unalign-queue.md#2%2C%234) | active | [C5](#case-5), [C18](#case-18) | PASS: 2 |
| S-REUSE-AFTER-CANCEL | UQ-REUSE / inferred | [UnalignQueue/design&#95;&#95;unalign-queue.md&#35;4](../../UnalignQueue/design__unalign-queue.md#4) | active | [C44](#case-44) | PASS: 1 |
| S-REUSE-AFTER-CONSUME | UQ-REUSE / inferred | [UnalignQueue/design&#95;&#95;unalign-queue.md&#35;4](../../UnalignQueue/design__unalign-queue.md#4) | active | [C19](#case-19) | PASS: 1 |
| S-REUSE-SAME-PAGE | UQ-REUSE / inferred | [UnalignQueue/design&#95;&#95;unalign-queue.md&#35;4](../../UnalignQueue/design__unalign-queue.md#4) | active | [C45](#case-45) | PASS: 1 |
| S-SOURCE-VERSION | UQ-SOURCE-VERSION / open | [UnalignQueue/design&#95;&#95;unalign-queue.md&#35;1](../../UnalignQueue/design__unalign-queue.md#1) | deferred / 缺目标基线与文档权威性的外部确认，非 DUT 仿真可闭合；承接方为设计负责人/用户，确认后关闭。 | No matching call-phase candidates recorded | — |
| S-UNALLOCATED-NA | UQ-IDLE / inferred | [UnalignQueue/design&#95;&#95;unalign-queue.md&#35;2,&#35;4](../../UnalignQueue/design__unalign-queue.md#2%2C%234) | out-of-domain / 未分配/已取消槽 payload 不定义，不构成本层比较义务；仅 forwardValid=1 时比较，承接方消费者按 forwardValid 使用。 | No matching call-phase candidates recorded | — |
| S-UPPER-SECOND-PAGE | UQ-FORWARD / inferred | [UnalignQueue/design&#95;&#95;unalign-queue.md&#35;4](../../UnalignQueue/design__unalign-queue.md#4) | out-of-domain / 依赖上层模块组合，design&#95;&#95;README.md 第 4 节未证明；承接方为 ForwardModule/DeqModule 与整核验收。 | No matching call-phase candidates recorded | — |

### Bug / issue records

Failed case count: 0. Current-run issue record count: 0. Independent root-cause count: not established. Each current failure needs its own CASE report.

### Detailed cases

Look up the exact nodeid in [cases.json](../results/20261225T182137Z-6013018a/cases.json) for full phase fields, capture text and truncation counts. Scenario tags refer to the planned contracts above. Implementation status, accepted stimulus, actual comparisons and per-UID completion are not established by this run receipt. Captured messages are not parsed into comparisons, completion or effective seed evidence. Waveform links do not prove analysis or continued file availability.

<a id="case-1"></a>

<details><summary>C1 · PASS · tests/test&#95;api&#95;contract.py::test&#95;api&#95;contract&#95;attempt&#95;dual&#95;and&#95;bounded&#95;wait</summary>

- selftest: false; roles: api; scenario tags: S-ADMIT-DUAL-DIFF-SQ, S-ADMIT-MISMATCH
- declared_native_seed: 969254; effective native seed: not proved by receipt.
- Native DUT: class: DUTUnalignQueue; source: /home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/dut/UnalignQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1301edcccb958740553bd09e4c1794d64eeba23d4b426ad1a0fb518061526a2f
- Waveform: [results/20261225T182137Z-6013018a/waveforms/main/dut-2.fst](../results/20261225T182137Z-6013018a/waveforms/main/dut-2.fst); DUT: class: DUTUnalignQueue; source: /home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/dut/UnalignQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.020865824073553085 | not recorded |
| call | passed | 0.012910540914162993 | not recorded |
| teardown | passed | 0.019155805930495262 | not recorded |

</details>

<a id="case-2"></a>

<details><summary>C2 · PASS · tests/test&#95;api&#95;contract.py::test&#95;api&#95;contract&#95;constructors&#95;reject&#95;missing&#95;unknown&#95;and&#95;illegal&#95;fields</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00042650592513382435 | not recorded |
| call | passed | 0.00042088679037988186 | not recorded |
| teardown | passed | 0.0002038399688899517 | not recorded |

</details>

<a id="case-3"></a>

<details><summary>C3 · PASS · tests/test&#95;api&#95;contract.py::test&#95;api&#95;contract&#95;minimal&#95;four&#95;phases&#95;and&#95;state&#95;guards</summary>

- selftest: false; roles: api; scenario tags: S-ADMIT-MATCH, S-RESET-EMPTY
- declared_native_seed: 969254; effective native seed: not proved by receipt.
- Native DUT: class: DUTUnalignQueue; source: /home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/dut/UnalignQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1301edcccb958740553bd09e4c1794d64eeba23d4b426ad1a0fb518061526a2f
- Waveform: [results/20261225T182137Z-6013018a/waveforms/main/dut-1.fst](../results/20261225T182137Z-6013018a/waveforms/main/dut-1.fst); DUT: class: DUTUnalignQueue; source: /home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/dut/UnalignQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0237582519184798 | not recorded |
| call | passed | 0.007261996157467365 | not recorded |
| teardown | passed | 0.024307669140398502 | not recorded |

</details>

<a id="case-4"></a>

<details><summary>C4 · PASS · tests/test&#95;api&#95;contract.py::test&#95;api&#95;contract&#95;rejects&#95;illegal&#95;arguments&#95;before&#95;driving</summary>

- selftest: false; roles: api; scenario tags: —
- declared_native_seed: 969254; effective native seed: not proved by receipt.
- Native DUT: class: DUTUnalignQueue; source: /home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/dut/UnalignQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1301edcccb958740553bd09e4c1794d64eeba23d4b426ad1a0fb518061526a2f
- Waveform: [results/20261225T182137Z-6013018a/waveforms/main/dut-0.fst](../results/20261225T182137Z-6013018a/waveforms/main/dut-0.fst); DUT: class: DUTUnalignQueue; source: /home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/dut/UnalignQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03164380695670843 | not recorded |
| call | passed | 0.0036397050134837627 | not recorded |
| teardown | passed | 0.024605617858469486 | not recorded |

</details>

<a id="case-5"></a>

<details><summary>C5 · PASS · tests/test&#95;api&#95;contract.py::test&#95;api&#95;contract&#95;reset&#95;aborts&#95;old&#95;uids&#95;without&#95;consuming</summary>

- selftest: false; roles: api; scenario tags: S-RESET-INFLIGHT
- declared_native_seed: 969254; effective native seed: not proved by receipt.
- Native DUT: class: DUTUnalignQueue; source: /home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/dut/UnalignQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1301edcccb958740553bd09e4c1794d64eeba23d4b426ad1a0fb518061526a2f
- Waveform: [results/20261225T182137Z-6013018a/waveforms/main/dut-3.fst](../results/20261225T182137Z-6013018a/waveforms/main/dut-3.fst); DUT: class: DUTUnalignQueue; source: /home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/dut/UnalignQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.022981223883107305 | not recorded |
| call | passed | 0.007674706866964698 | not recorded |
| teardown | passed | 0.03529081307351589 | not recorded |

</details>

<a id="case-6"></a>

<details><summary>C6 · PASS · tests/test&#95;api&#95;scenarios.py::test&#95;api&#95;scenario&#95;admit&#95;dual&#95;different&#95;sq&#95;single&#95;hot</summary>

- selftest: false; roles: api; scenario tags: S-ADMIT-DUAL-DIFF-SQ
- declared_native_seed: 969254; effective native seed: not proved by receipt.
- Native DUT: class: DUTUnalignQueue; source: /home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/dut/UnalignQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1301edcccb958740553bd09e4c1794d64eeba23d4b426ad1a0fb518061526a2f
- Waveform: [results/20261225T182137Z-6013018a/waveforms/main/dut-8.fst](../results/20261225T182137Z-6013018a/waveforms/main/dut-8.fst); DUT: class: DUTUnalignQueue; source: /home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/dut/UnalignQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.022063047159463167 | not recorded |
| call | passed | 0.010031048906967044 | not recorded |
| teardown | passed | 0.01533213909715414 | not recorded |

</details>

<a id="case-7"></a>

<details><summary>C7 · PASS · tests/test&#95;api&#95;scenarios.py::test&#95;api&#95;scenario&#95;admit&#95;match&#95;both&#95;lanes</summary>

- selftest: false; roles: api; scenario tags: S-ADMIT-MATCH
- declared_native_seed: 969254; effective native seed: not proved by receipt.
- Native DUT: class: DUTUnalignQueue; source: /home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/dut/UnalignQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1301edcccb958740553bd09e4c1794d64eeba23d4b426ad1a0fb518061526a2f
- Waveform: [results/20261225T182137Z-6013018a/waveforms/main/dut-6.fst](../results/20261225T182137Z-6013018a/waveforms/main/dut-6.fst); DUT: class: DUTUnalignQueue; source: /home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/dut/UnalignQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024530082941055298 | not recorded |
| call | passed | 0.010784773156046867 | not recorded |
| teardown | passed | 0.015374148963019252 | not recorded |

</details>

<a id="case-8"></a>

<details><summary>C8 · PASS · tests/test&#95;api&#95;scenarios.py::test&#95;api&#95;scenario&#95;admit&#95;mismatch&#95;each&#95;field&#95;rejected</summary>

- selftest: false; roles: api; scenario tags: S-ADMIT-MISMATCH
- declared_native_seed: 969254; effective native seed: not proved by receipt.
- Native DUT: class: DUTUnalignQueue; source: /home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/dut/UnalignQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1301edcccb958740553bd09e4c1794d64eeba23d4b426ad1a0fb518061526a2f
- Waveform: [results/20261225T182137Z-6013018a/waveforms/main/dut-7.fst](../results/20261225T182137Z-6013018a/waveforms/main/dut-7.fst); DUT: class: DUTUnalignQueue; source: /home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/dut/UnalignQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.022588047897443175 | not recorded |
| call | passed | 0.013926636893302202 | not recorded |
| teardown | passed | 0.015698849922046065 | not recorded |

</details>

<a id="case-9"></a>

<details><summary>C9 · PASS · tests/test&#95;api&#95;scenarios.py::test&#95;api&#95;scenario&#95;capacity&#95;empty&#95;no&#95;combinational&#95;bypass</summary>

- selftest: false; roles: api; scenario tags: S-CAP-EMPTY-NO-BYPASS
- declared_native_seed: 969254; effective native seed: not proved by receipt.
- Native DUT: class: DUTUnalignQueue; source: /home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/dut/UnalignQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1301edcccb958740553bd09e4c1794d64eeba23d4b426ad1a0fb518061526a2f
- Waveform: [results/20261225T182137Z-6013018a/waveforms/main/dut-11.fst](../results/20261225T182137Z-6013018a/waveforms/main/dut-11.fst); DUT: class: DUTUnalignQueue; source: /home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/dut/UnalignQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01920273993164301 | not recorded |
| call | passed | 0.006733041955158114 | not recorded |
| teardown | passed | 0.015731571009382606 | not recorded |

</details>

<a id="case-10"></a>

<details><summary>C10 · PASS · tests/test&#95;api&#95;scenarios.py::test&#95;api&#95;scenario&#95;capacity&#95;fill&#95;full&#95;block&#95;then&#95;drain</summary>

- selftest: false; roles: api; scenario tags: S-CAP-FILL-FULL
- declared_native_seed: 969254; effective native seed: not proved by receipt.
- Native DUT: class: DUTUnalignQueue; source: /home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/dut/UnalignQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1301edcccb958740553bd09e4c1794d64eeba23d4b426ad1a0fb518061526a2f
- Waveform: [results/20261225T182137Z-6013018a/waveforms/main/dut-9.fst](../results/20261225T182137Z-6013018a/waveforms/main/dut-9.fst); DUT: class: DUTUnalignQueue; source: /home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/dut/UnalignQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024933455977588892 | not recorded |
| call | passed | 0.013601260026916862 | not recorded |
| teardown | passed | 0.020077248103916645 | not recorded |

</details>

<a id="case-11"></a>

<details><summary>C11 · PASS · tests/test&#95;api&#95;scenarios.py::test&#95;api&#95;scenario&#95;capacity&#95;full&#95;same&#95;cycle&#95;consume&#95;no&#95;accept</summary>

- selftest: false; roles: api; scenario tags: S-CAP-FULL-CONSUME-SAME-CYCLE
- declared_native_seed: 969254; effective native seed: not proved by receipt.
- Native DUT: class: DUTUnalignQueue; source: /home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/dut/UnalignQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1301edcccb958740553bd09e4c1794d64eeba23d4b426ad1a0fb518061526a2f
- Waveform: [results/20261225T182137Z-6013018a/waveforms/main/dut-10.fst](../results/20261225T182137Z-6013018a/waveforms/main/dut-10.fst); DUT: class: DUTUnalignQueue; source: /home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/dut/UnalignQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01986072096042335 | not recorded |
| call | passed | 0.011329786153510213 | not recorded |
| teardown | passed | 0.015032462077215314 | not recorded |

</details>

<a id="case-12"></a>

<details><summary>C12 · PASS · tests/test&#95;api&#95;scenarios.py::test&#95;api&#95;scenario&#95;hold&#95;backpressure&#95;stable&#95;then&#95;consume</summary>

- selftest: false; roles: api; scenario tags: S-HOLD-BACKPRESSURE
- declared_native_seed: 969254; effective native seed: not proved by receipt.
- Native DUT: class: DUTUnalignQueue; source: /home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/dut/UnalignQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1301edcccb958740553bd09e4c1794d64eeba23d4b426ad1a0fb518061526a2f
- Waveform: [results/20261225T182137Z-6013018a/waveforms/main/dut-12.fst](../results/20261225T182137Z-6013018a/waveforms/main/dut-12.fst); DUT: class: DUTUnalignQueue; source: /home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/dut/UnalignQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.029780856100842357 | not recorded |
| call | passed | 0.015914712101221085 | not recorded |
| teardown | passed | 0.012740022968500853 | not recorded |

</details>

<a id="case-13"></a>

<details><summary>C13 · PASS · tests/test&#95;api&#95;scenarios.py::test&#95;api&#95;scenario&#95;idle&#95;empty&#95;ready&#95;formula&#95;no&#95;outputs</summary>

- selftest: false; roles: api; scenario tags: S-IDLE-EMPTY
- declared_native_seed: 969254; effective native seed: not proved by receipt.
- Native DUT: class: DUTUnalignQueue; source: /home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/dut/UnalignQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1301edcccb958740553bd09e4c1794d64eeba23d4b426ad1a0fb518061526a2f
- Waveform: [results/20261225T182137Z-6013018a/waveforms/main/dut-13.fst](../results/20261225T182137Z-6013018a/waveforms/main/dut-13.fst); DUT: class: DUTUnalignQueue; source: /home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/dut/UnalignQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.017228455981239676 | not recorded |
| call | passed | 0.007118481211364269 | not recorded |
| teardown | passed | 0.01194400293752551 | not recorded |

</details>

<a id="case-14"></a>

<details><summary>C14 · PASS · tests/test&#95;api&#95;scenarios.py::test&#95;api&#95;scenario&#95;redirect&#95;consume&#95;head&#95;with&#95;younger&#95;cancel</summary>

- selftest: false; roles: api; scenario tags: S-REDIRECT-CONSUME-WITH-CANCEL
- declared_native_seed: 969254; effective native seed: not proved by receipt.
- Native DUT: class: DUTUnalignQueue; source: /home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/dut/UnalignQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1301edcccb958740553bd09e4c1794d64eeba23d4b426ad1a0fb518061526a2f
- Waveform: [results/20261225T182137Z-6013018a/waveforms/main/dut-16.fst](../results/20261225T182137Z-6013018a/waveforms/main/dut-16.fst); DUT: class: DUTUnalignQueue; source: /home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/dut/UnalignQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.017537876032292843 | not recorded |
| call | passed | 0.009457901818677783 | not recorded |
| teardown | passed | 0.011859747115522623 | not recorded |

</details>

<a id="case-15"></a>

<details><summary>C15 · PASS · tests/test&#95;api&#95;scenarios.py::test&#95;api&#95;scenario&#95;redirect&#95;equal&#95;cutoff&#95;cancels&#95;and&#95;rolls&#95;back</summary>

- selftest: false; roles: api; scenario tags: S-REDIRECT-EQUAL-CUTOFF
- declared_native_seed: 969254; effective native seed: not proved by receipt.
- Native DUT: class: DUTUnalignQueue; source: /home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/dut/UnalignQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1301edcccb958740553bd09e4c1794d64eeba23d4b426ad1a0fb518061526a2f
- Waveform: [results/20261225T182137Z-6013018a/waveforms/main/dut-14.fst](../results/20261225T182137Z-6013018a/waveforms/main/dut-14.fst); DUT: class: DUTUnalignQueue; source: /home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/dut/UnalignQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01677668117918074 | not recorded |
| call | passed | 0.010000261012464762 | not recorded |
| teardown | passed | 0.011648776941001415 | not recorded |

</details>

<a id="case-16"></a>

<details><summary>C16 · PASS · tests/test&#95;api&#95;scenarios.py::test&#95;api&#95;scenario&#95;redirect&#95;prefix&#95;suffix&#95;survival</summary>

- selftest: false; roles: api; scenario tags: S-REDIRECT-PREFIX-SUFFIX
- declared_native_seed: 969254; effective native seed: not proved by receipt.
- Native DUT: class: DUTUnalignQueue; source: /home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/dut/UnalignQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1301edcccb958740553bd09e4c1794d64eeba23d4b426ad1a0fb518061526a2f
- Waveform: [results/20261225T182137Z-6013018a/waveforms/main/dut-15.fst](../results/20261225T182137Z-6013018a/waveforms/main/dut-15.fst); DUT: class: DUTUnalignQueue; source: /home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/dut/UnalignQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01853366708382964 | not recorded |
| call | passed | 0.009895261144265532 | not recorded |
| teardown | passed | 0.16781960101798177 | not recorded |

</details>

<a id="case-17"></a>

<details><summary>C17 · PASS · tests/test&#95;api&#95;scenarios.py::test&#95;api&#95;scenario&#95;reset&#95;empty&#95;then&#95;new&#95;uid&#95;consumed</summary>

- selftest: false; roles: api; scenario tags: S-RESET-EMPTY
- declared_native_seed: 969254; effective native seed: not proved by receipt.
- Native DUT: class: DUTUnalignQueue; source: /home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/dut/UnalignQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1301edcccb958740553bd09e4c1794d64eeba23d4b426ad1a0fb518061526a2f
- Waveform: [results/20261225T182137Z-6013018a/waveforms/main/dut-4.fst](../results/20261225T182137Z-6013018a/waveforms/main/dut-4.fst); DUT: class: DUTUnalignQueue; source: /home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/dut/UnalignQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026765901129692793 | not recorded |
| call | passed | 0.008811799110844731 | not recorded |
| teardown | passed | 0.021164074074476957 | not recorded |

</details>

<a id="case-18"></a>

<details><summary>C18 · PASS · tests/test&#95;api&#95;scenarios.py::test&#95;api&#95;scenario&#95;reset&#95;inflight&#95;aborts&#95;without&#95;consuming</summary>

- selftest: false; roles: api; scenario tags: S-RESET-INFLIGHT
- declared_native_seed: 969254; effective native seed: not proved by receipt.
- Native DUT: class: DUTUnalignQueue; source: /home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/dut/UnalignQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1301edcccb958740553bd09e4c1794d64eeba23d4b426ad1a0fb518061526a2f
- Waveform: [results/20261225T182137Z-6013018a/waveforms/main/dut-5.fst](../results/20261225T182137Z-6013018a/waveforms/main/dut-5.fst); DUT: class: DUTUnalignQueue; source: /home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/dut/UnalignQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.020836144220083952 | not recorded |
| call | passed | 0.03146540396846831 | not recorded |
| teardown | passed | 0.01825571618974209 | not recorded |

</details>

<a id="case-19"></a>

<details><summary>C19 · PASS · tests/test&#95;api&#95;scenarios.py::test&#95;api&#95;scenario&#95;reuse&#95;after&#95;consume&#95;new&#95;identity</summary>

- selftest: false; roles: api; scenario tags: S-REUSE-AFTER-CONSUME
- declared_native_seed: 969254; effective native seed: not proved by receipt.
- Native DUT: class: DUTUnalignQueue; source: /home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/dut/UnalignQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1301edcccb958740553bd09e4c1794d64eeba23d4b426ad1a0fb518061526a2f
- Waveform: [results/20261225T182137Z-6013018a/waveforms/main/dut-17.fst](../results/20261225T182137Z-6013018a/waveforms/main/dut-17.fst); DUT: class: DUTUnalignQueue; source: /home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/dut/UnalignQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01682259188964963 | not recorded |
| call | passed | 0.012173013994470239 | not recorded |
| teardown | passed | 0.011904885992407799 | not recorded |

</details>

<a id="case-20"></a>

<details><summary>C20 · PASS · tests/test&#95;bundle&#95;contract.py::test&#95;bundle&#95;binds&#95;all&#95;real&#95;ports&#95;with&#95;unique&#95;ownership</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 969254; effective native seed: not proved by receipt.
- Native DUT: class: DUTUnalignQueue; source: /home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/dut/UnalignQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1301edcccb958740553bd09e4c1794d64eeba23d4b426ad1a0fb518061526a2f

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.006566845113411546 | not recorded |
| call | passed | 0.0020274610724300146 | not recorded |
| teardown | passed | 0.007601650897413492 | not recorded |

</details>

<a id="case-21"></a>

<details><summary>C21 · PASS · tests/test&#95;bundle&#95;contract.py::test&#95;bundle&#95;claim&#95;conflict&#95;and&#95;output&#95;drive&#95;raise</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 969254; effective native seed: not proved by receipt.
- Native DUT: class: DUTUnalignQueue; source: /home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/dut/UnalignQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1301edcccb958740553bd09e4c1794d64eeba23d4b426ad1a0fb518061526a2f

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00635333196260035 | not recorded |
| call | passed | 0.0022682168055325747 | not recorded |
| teardown | passed | 0.007246729917824268 | not recorded |

</details>

<a id="case-22"></a>

<details><summary>C22 · PASS · tests/test&#95;bundle&#95;contract.py::test&#95;bundle&#95;direction&#95;mismatch&#95;raises</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 969254; effective native seed: not proved by receipt.
- Native DUT: class: DUTUnalignQueue; source: /home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/dut/UnalignQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1301edcccb958740553bd09e4c1794d64eeba23d4b426ad1a0fb518061526a2f

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.009791965829208493 | not recorded |
| call | passed | 0.002390130888670683 | not recorded |
| teardown | passed | 0.009544470813125372 | not recorded |

</details>

<a id="case-23"></a>

<details><summary>C23 · PASS · tests/test&#95;bundle&#95;contract.py::test&#95;bundle&#95;missing&#95;real&#95;port&#95;raises</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 969254; effective native seed: not proved by receipt.
- Native DUT: class: DUTUnalignQueue; source: /home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/dut/UnalignQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1301edcccb958740553bd09e4c1794d64eeba23d4b426ad1a0fb518061526a2f

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.006387850036844611 | not recorded |
| call | passed | 0.0021317650098353624 | not recorded |
| teardown | passed | 0.007599310949444771 | not recorded |

</details>

<a id="case-24"></a>

<details><summary>C24 · PASS · tests/test&#95;bundle&#95;contract.py::test&#95;bundle&#95;width&#95;mismatch&#95;raises</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 969254; effective native seed: not proved by receipt.
- Native DUT: class: DUTUnalignQueue; source: /home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/dut/UnalignQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1301edcccb958740553bd09e4c1794d64eeba23d4b426ad1a0fb518061526a2f

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0065565709955990314 | not recorded |
| call | passed | 0.00048684515058994293 | not recorded |
| teardown | passed | 0.009830852970480919 | not recorded |

</details>

<a id="case-25"></a>

<details><summary>C25 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;envcheck&#95;auxiliary&#95;coverage&#95;group&#95;capture&#95;disabled</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00017800112254917622 | not recorded |
| call | passed | 0.00093099195510149 | not recorded |
| teardown | passed | 0.00012913299724459648 | not recorded |

</details>

<a id="case-26"></a>

<details><summary>C26 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;envcheck&#95;checker&#95;positive&#95;snapshot&#95;path</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00022018281742930412 | not recorded |
| call | passed | 0.0004617711529135704 | not recorded |
| teardown | passed | 0.00012910598888993263 | not recorded |

</details>

<a id="case-27"></a>

<details><summary>C27 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;envcheck&#95;checker&#95;rejects&#95;cancel&#95;side&#95;effect&#95;and&#95;domain&#95;violation</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00037993909791111946 | not recorded |
| call | passed | 0.00439231307245791 | not recorded |
| teardown | passed | 0.0002175159752368927 | not recorded |

</details>

<a id="case-28"></a>

<details><summary>C28 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;envcheck&#95;checker&#95;rejects&#95;dropped&#95;duplicate&#95;zero&#95;accept&#95;and&#95;missing&#95;forward&#95;channel</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00011478993110358715 | not recorded |
| call | passed | 0.0012730080634355545 | not recorded |
| teardown | passed | 0.00017729797400534153 | not recorded |

</details>

<a id="case-29"></a>

<details><summary>C29 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;envcheck&#95;checker&#95;rejects&#95;wrong&#95;field&#95;identity&#95;and&#95;low12</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00011249096132814884 | not recorded |
| call | passed | 0.0009796200320124626 | not recorded |
| teardown | passed | 0.00012162397615611553 | not recorded |

</details>

<a id="case-30"></a>

<details><summary>C30 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;envcheck&#95;real&#95;env&#95;cancel&#95;witness&#95;and&#95;reuse</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 969254; effective native seed: not proved by receipt.
- Native DUT: class: DUTUnalignQueue; source: /home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/dut/UnalignQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1301edcccb958740553bd09e4c1794d64eeba23d4b426ad1a0fb518061526a2f

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.010794105008244514 | not recorded |
| call | passed | 0.00743028917349875 | not recorded |
| teardown | passed | 0.008538552094250917 | not recorded |

</details>

<a id="case-31"></a>

<details><summary>C31 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;envcheck&#95;real&#95;env&#95;positive&#95;backpressure&#95;and&#95;bounded&#95;errors</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 969254; effective native seed: not proved by receipt.
- Native DUT: class: DUTUnalignQueue; source: /home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/dut/UnalignQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1301edcccb958740553bd09e4c1794d64eeba23d4b426ad1a0fb518061526a2f

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.012657542945817113 | not recorded |
| call | passed | 0.010185915976762772 | not recorded |
| teardown | passed | 0.009464356116950512 | not recorded |

</details>

<a id="case-32"></a>

<details><summary>C32 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;admit&#95;sq&#95;identity&#95;256</summary>

- selftest: false; roles: —; scenario tags: S-ADMIT-SQ-IDENTITY-256
- declared_native_seed: 969254; effective native seed: not proved by receipt.
- Native DUT: class: DUTUnalignQueue; source: /home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/dut/UnalignQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1301edcccb958740553bd09e4c1794d64eeba23d4b426ad1a0fb518061526a2f
- Waveform: [results/20261225T182137Z-6013018a/waveforms/main/dut-18.fst](../results/20261225T182137Z-6013018a/waveforms/main/dut-18.fst); DUT: class: DUTUnalignQueue; source: /home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/dut/UnalignQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.016651293030008674 | not recorded |
| call | passed | 0.8263780190609396 | not recorded |
| teardown | passed | 0.015340061159804463 | not recorded |

</details>

<a id="case-33"></a>

<details><summary>C33 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;concurrent&#95;random</summary>

- selftest: false; roles: random; scenario tags: S-CONCURRENT-RANDOM
- declared_native_seed: 969254; effective native seed: not proved by receipt.
- Native DUT: class: DUTUnalignQueue; source: /home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/dut/UnalignQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1301edcccb958740553bd09e4c1794d64eeba23d4b426ad1a0fb518061526a2f
- Waveform: [results/20261225T182137Z-6013018a/waveforms/main/dut-31.fst](../results/20261225T182137Z-6013018a/waveforms/main/dut-31.fst); DUT: class: DUTUnalignQueue; source: /home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/dut/UnalignQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01955522084608674 | not recorded |
| call | passed | 0.12481539603322744 | not recorded |
| teardown | passed | 0.01430659694597125 | not recorded |

</details>

<a id="case-34"></a>

<details><summary>C34 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;forward&#95;active</summary>

- selftest: false; roles: —; scenario tags: S-FORWARD-ACTIVE
- declared_native_seed: 969254; effective native seed: not proved by receipt.
- Native DUT: class: DUTUnalignQueue; source: /home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/dut/UnalignQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1301edcccb958740553bd09e4c1794d64eeba23d4b426ad1a0fb518061526a2f
- Waveform: [results/20261225T182137Z-6013018a/waveforms/main/dut-23.fst](../results/20261225T182137Z-6013018a/waveforms/main/dut-23.fst); DUT: class: DUTUnalignQueue; source: /home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/dut/UnalignQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01722668018192053 | not recorded |
| call | passed | 0.015523548005148768 | not recorded |
| teardown | passed | 0.011442326009273529 | not recorded |

</details>

<a id="case-35"></a>

<details><summary>C35 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;forward&#95;clear</summary>

- selftest: false; roles: —; scenario tags: S-FORWARD-CLEAR
- declared_native_seed: 969254; effective native seed: not proved by receipt.
- Native DUT: class: DUTUnalignQueue; source: /home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/dut/UnalignQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1301edcccb958740553bd09e4c1794d64eeba23d4b426ad1a0fb518061526a2f
- Waveform: [results/20261225T182137Z-6013018a/waveforms/main/dut-24.fst](../results/20261225T182137Z-6013018a/waveforms/main/dut-24.fst); DUT: class: DUTUnalignQueue; source: /home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/dut/UnalignQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01717851497232914 | not recorded |
| call | passed | 0.027083590161055326 | not recorded |
| teardown | passed | 0.1671355478465557 | not recorded |

</details>

<a id="case-36"></a>

<details><summary>C36 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;idle&#95;disabled&#95;payload</summary>

- selftest: false; roles: —; scenario tags: S-IDLE-DISABLED-PAYLOAD
- declared_native_seed: 969254; effective native seed: not proved by receipt.
- Native DUT: class: DUTUnalignQueue; source: /home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/dut/UnalignQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1301edcccb958740553bd09e4c1794d64eeba23d4b426ad1a0fb518061526a2f
- Waveform: [results/20261225T182137Z-6013018a/waveforms/main/dut-25.fst](../results/20261225T182137Z-6013018a/waveforms/main/dut-25.fst); DUT: class: DUTUnalignQueue; source: /home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/dut/UnalignQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0188400789629668 | not recorded |
| call | passed | 0.019192710053175688 | not recorded |
| teardown | passed | 0.012569096870720387 | not recorded |

</details>

<a id="case-37"></a>

<details><summary>C37 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;order&#95;sparse</summary>

- selftest: false; roles: —; scenario tags: S-ORDER-SPARSE
- declared_native_seed: 969254; effective native seed: not proved by receipt.
- Native DUT: class: DUTUnalignQueue; source: /home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/dut/UnalignQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1301edcccb958740553bd09e4c1794d64eeba23d4b426ad1a0fb518061526a2f
- Waveform: [results/20261225T182137Z-6013018a/waveforms/main/dut-19.fst](../results/20261225T182137Z-6013018a/waveforms/main/dut-19.fst); DUT: class: DUTUnalignQueue; source: /home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/dut/UnalignQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.019535557134076953 | not recorded |
| call | passed | 0.024987101089209318 | not recorded |
| teardown | passed | 0.014040450099855661 | not recorded |

</details>

<a id="case-38"></a>

<details><summary>C38 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;order&#95;wrap</summary>

- selftest: false; roles: —; scenario tags: S-ORDER-WRAP
- declared_native_seed: 969254; effective native seed: not proved by receipt.
- Native DUT: class: DUTUnalignQueue; source: /home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/dut/UnalignQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1301edcccb958740553bd09e4c1794d64eeba23d4b426ad1a0fb518061526a2f
- Waveform: [results/20261225T182137Z-6013018a/waveforms/main/dut-20.fst](../results/20261225T182137Z-6013018a/waveforms/main/dut-20.fst); DUT: class: DUTUnalignQueue; source: /home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/dut/UnalignQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.025936166988685727 | not recorded |
| call | passed | 0.03675950807519257 | not recorded |
| teardown | passed | 0.018678927095606923 | not recorded |

</details>

<a id="case-39"></a>

<details><summary>C39 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;page&#95;two&#95;slot</summary>

- selftest: false; roles: —; scenario tags: S-PAGE-TWO-SLOT
- declared_native_seed: 969254; effective native seed: not proved by receipt.
- Native DUT: class: DUTUnalignQueue; source: /home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/dut/UnalignQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1301edcccb958740553bd09e4c1794d64eeba23d4b426ad1a0fb518061526a2f
- Waveform: [results/20261225T182137Z-6013018a/waveforms/main/dut-22.fst](../results/20261225T182137Z-6013018a/waveforms/main/dut-22.fst); DUT: class: DUTUnalignQueue; source: /home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/dut/UnalignQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.018644625088199973 | not recorded |
| call | passed | 0.010216825874522328 | not recorded |
| teardown | passed | 0.015260181855410337 | not recorded |

</details>

<a id="case-40"></a>

<details><summary>C40 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;page&#95;walk</summary>

- selftest: false; roles: —; scenario tags: S-PAGE-WALK
- declared_native_seed: 969254; effective native seed: not proved by receipt.
- Native DUT: class: DUTUnalignQueue; source: /home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/dut/UnalignQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1301edcccb958740553bd09e4c1794d64eeba23d4b426ad1a0fb518061526a2f
- Waveform: [results/20261225T182137Z-6013018a/waveforms/main/dut-21.fst](../results/20261225T182137Z-6013018a/waveforms/main/dut-21.fst); DUT: class: DUTUnalignQueue; source: /home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/dut/UnalignQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02064793696627021 | not recorded |
| call | passed | 0.25543409609235823 | not recorded |
| teardown | passed | 0.01331032020971179 | not recorded |

</details>

<a id="case-41"></a>

<details><summary>C41 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;redirect&#95;consecutive</summary>

- selftest: false; roles: —; scenario tags: S-REDIRECT-CONSECUTIVE
- declared_native_seed: 969254; effective native seed: not proved by receipt.
- Native DUT: class: DUTUnalignQueue; source: /home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/dut/UnalignQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1301edcccb958740553bd09e4c1794d64eeba23d4b426ad1a0fb518061526a2f
- Waveform: [results/20261225T182137Z-6013018a/waveforms/main/dut-28.fst](../results/20261225T182137Z-6013018a/waveforms/main/dut-28.fst); DUT: class: DUTUnalignQueue; source: /home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/dut/UnalignQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.016323663061484694 | not recorded |
| call | passed | 0.03048914484679699 | not recorded |
| teardown | passed | 0.015942921862006187 | not recorded |

</details>

<a id="case-42"></a>

<details><summary>C42 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;redirect&#95;sq&#95;flags&#95;wrap</summary>

- selftest: false; roles: —; scenario tags: S-REDIRECT-SQ-FLAGS-WRAP
- declared_native_seed: 969254; effective native seed: not proved by receipt.
- Native DUT: class: DUTUnalignQueue; source: /home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/dut/UnalignQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1301edcccb958740553bd09e4c1794d64eeba23d4b426ad1a0fb518061526a2f
- Waveform: [results/20261225T182137Z-6013018a/waveforms/main/dut-27.fst](../results/20261225T182137Z-6013018a/waveforms/main/dut-27.fst); DUT: class: DUTUnalignQueue; source: /home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/dut/UnalignQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01667764806188643 | not recorded |
| call | passed | 0.11322313779965043 | not recorded |
| teardown | passed | 0.013441711897030473 | not recorded |

</details>

<a id="case-43"></a>

<details><summary>C43 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;redirect&#95;zero&#95;and&#95;block</summary>

- selftest: false; roles: —; scenario tags: S-REDIRECT-ZERO-AND-BLOCK
- declared_native_seed: 969254; effective native seed: not proved by receipt.
- Native DUT: class: DUTUnalignQueue; source: /home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/dut/UnalignQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1301edcccb958740553bd09e4c1794d64eeba23d4b426ad1a0fb518061526a2f
- Waveform: [results/20261225T182137Z-6013018a/waveforms/main/dut-26.fst](../results/20261225T182137Z-6013018a/waveforms/main/dut-26.fst); DUT: class: DUTUnalignQueue; source: /home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/dut/UnalignQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.016138548031449318 | not recorded |
| call | passed | 0.008906663162633777 | not recorded |
| teardown | passed | 0.011345153907313943 | not recorded |

</details>

<a id="case-44"></a>

<details><summary>C44 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;reuse&#95;after&#95;cancel</summary>

- selftest: false; roles: —; scenario tags: S-REUSE-AFTER-CANCEL
- declared_native_seed: 969254; effective native seed: not proved by receipt.
- Native DUT: class: DUTUnalignQueue; source: /home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/dut/UnalignQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1301edcccb958740553bd09e4c1794d64eeba23d4b426ad1a0fb518061526a2f
- Waveform: [results/20261225T182137Z-6013018a/waveforms/main/dut-29.fst](../results/20261225T182137Z-6013018a/waveforms/main/dut-29.fst); DUT: class: DUTUnalignQueue; source: /home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/dut/UnalignQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026240419829264283 | not recorded |
| call | passed | 0.01629043696448207 | not recorded |
| teardown | passed | 0.013578786049038172 | not recorded |

</details>

<a id="case-45"></a>

<details><summary>C45 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;reuse&#95;same&#95;page</summary>

- selftest: false; roles: —; scenario tags: S-REUSE-SAME-PAGE
- declared_native_seed: 969254; effective native seed: not proved by receipt.
- Native DUT: class: DUTUnalignQueue; source: /home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/dut/UnalignQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1301edcccb958740553bd09e4c1794d64eeba23d4b426ad1a0fb518061526a2f
- Waveform: [results/20261225T182137Z-6013018a/waveforms/main/dut-30.fst](../results/20261225T182137Z-6013018a/waveforms/main/dut-30.fst); DUT: class: DUTUnalignQueue; source: /home/piyan/XS/workspace/output/task-000036/workspace/ut&#95;project/dut/UnalignQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.017593377036973834 | not recorded |
| call | passed | 0.03270200197584927 | not recorded |
| teardown | passed | 0.014349220087751746 | not recorded |

</details>

### Run provenance and original artifacts

- Recorded runtime: python: /home/piyan/.venvs/ucagent/bin/python; toffee&#95;module: /home/piyan/.venvs/ucagent/lib/python3.12/site-packages/toffee/&#95;&#95;init&#95;&#95;.py; toffee&#95;version: 2.4.1; xcomm&#95;version: 2.1.0
- Recorded selection: keyword: ; markers: ; targets: tests
- Recorded exit code: 0 (not a hardware verdict)
- Source-map identity: files: 46; sha256: 50a647d18ceed7a3150fcf40cad1fe1c5c2a9c2970377b967262a4fb97b41879
- Receipt signature: b1886e32eefe83762cc7685695e086522ac0abc648b49ad5df97f6f9a38a30ae

The receipt and manifest retain source hashes and build identities. Equal requested or declared seeds do not establish identical native stimulus across versions.

- [results/20261225T182137Z-6013018a/cases.json](../results/20261225T182137Z-6013018a/cases.json)
- [results/20261225T182137Z-6013018a/junit.xml](../results/20261225T182137Z-6013018a/junit.xml)
- [results/20261225T182137Z-6013018a/manifest.json](../results/20261225T182137Z-6013018a/manifest.json)
- [results/20261225T182137Z-6013018a/receipt.json](../results/20261225T182137Z-6013018a/receipt.json)
- [results/20261225T182137Z-6013018a/stderr.log](../results/20261225T182137Z-6013018a/stderr.log)
- [results/20261225T182137Z-6013018a/stdout.log](../results/20261225T182137Z-6013018a/stdout.log)

<!-- toffee-ut-summary:end -->
