
# Verification report

## 当前结论与交付范围

本轮交付基于当前有效完整运行 `results/20261226T021020Z-50a8e746`（`full_selection=true`，51 PASS / 0 FAIL：42 个功能候选 + 9 个 selftest，seed 606294，build `570525f1e14acef6f08cc5873d29b6ffe71ce60906691fc869d55775a6f68fc0`，receipt 签名 `ee8c093fb3c96744e5d1141853411fd71c0093bf957e88368b6693886acf3e87`）。该运行没有失败节点，当前轮问题记录数为 0，因此不创建 `docs/bugs/open` 空 CASE 目录，也不新建 CASE 报告；既有历史轮记录保留原义。生成的摘要与逐例明细见下方生成区及 [delivery-summary.json](delivery-summary.json)，本轮未手写或改写生成区计数、覆盖或统计。

### 实际验收范围与未达到的条件

- **判据来源**：工程处于 `derive` 模式，`UTProject(action="inspect")` 返回 `documents={}`，没有启动时已提供且未变化的独立输入文件；[design](spec/design/VirtualStoreQueue.md) 与 [verification](spec/verification/VirtualStoreQueue.md) 中全部判据保持 `inferred`/`open`，无 `confirmed` 独立输入。本轮 PASS 仅表示 42 个功能候选节点在当前推断判据下通过，不构成硬件通过或独立合同确认，因此交付状态仍为 **INCOMPLETE**。
- **active 场景**：19 个 active 场景均有带场景标签且 call 阶段 PASS 的真实 DUT 节点（`test_api_scenarios.py` 7 个 + `test_scenario_templates.py` 12 个，另含 12 个随机节点与 5 个原生覆盖定向节点），expected 来自独立输入历史账本 `lifecycle.py` / 输入派生指针，由 `checker.py` 以 checkpoint 记录公开输出比较并核对 `finish()` 零未核对义务；未读取 DUT 内部寄存器作 oracle。
- **残余与承接**：15 个 `deferred` 场景与 1 个 `out-of-domain` 场景（`S-CAPACITY-DOMAIN-OUT-OF-DOMAIN`）仍无独立合同或属出域，逐项记录关闭条件与承接方；8 个静态候选维持 2 个 `out-of-domain`、6 个 `unconfirmed`、0 个 `rtl`（无 confirmed requirement 且本轮 receipt `waveforms={}` 无同轮原生波形）。相关审阅与依据见 [manual reviews](reviews)。
- **功能覆盖**：当前全量 `functional-coverage.json` 为 100%（9 个正式组全部达标，`covered=true`）；覆盖命中不等于已逐例证明所有字段比较或独立合同成立。
- **原生覆盖**：要求为 `required=true`，状态为已采集且审阅 `complete`；line 10210/10212（2 个零点）、branch 295/298（3 个零点）、toggle 5352/5353（1 个零点）的已采集零点均按结构/合法域依据标为 `justified`，有效覆盖率 100%/100%/100%，满足 99%/99%/90% 阈值；未通过删除 bin、降低目标或扩大排除取得绿色结果。
- **设施状态与波形限制**：9 个 selftest 全部 PASS（含 envcheck 与 fixture 自检），但本运行每个功能节点的波形诊断均为 “Native DUT produced no waveform; check trace build and registration before simulation”，receipt 未保留同轮波形。因此本轮无法用同轮波形做 RTL 根因确认，任何波形相关根因仍为未确认；环境/采样/判据错误仍应优先修复。
- **观察限制与假设**：请求种子 606294 在 `cases.json` 中与 `declared_native_seed` 一致，但 receipt 不证明原生种子实际生效；比较只在公开输出进行，不读内部状态；部分 deferred 场景的定向用例仅用推断账本比较，不关闭独立合同缺口；合法输入域基于推断假设（ROB head 单调前进、`reqEndPtr` 合法单调分配、无乱序 PSQ release、reset-first fixture 等），若假设或 RTL/参数变化需重建并重跑受影响范围。

### 下一步

需设计负责人提供固定版本的独立规格/接口合同及对应复验方式，以确认/关闭上述 `inferred`/`open` 要求与 `deferred` 场景（含 `numLsElem=16` 与 0-flow 合法域、同拍 raw redirect+dispatch 与 `redirectPtr.valid`/enq 优先级、`deqCount` 缺失下 `deqPtr` 与真实 PSQ 消费事件等价性、redirect level/相位与连续 redirect/恢复选择、reset 断言瞬间旧 sync payload 与收敛窗口、无公开 ready/canAccept 的容量阻塞、`empty` 是否含物理在途、恢复期 ROB head 语义），并确认 8 个静态候选的消费者合同。登记残余不视为硬件通过；在独立输入到位或 RTL/参数/测试/覆盖定义变化后，按既有配方重建并复验受影响节点及原节点。

<!-- toffee-ut-summary:start -->

## ToffeeUT result

**Delivery status: INCOMPLETE**

- Run: [results/20261226T021020Z-50a8e746](../results/20261226T021020Z-50a8e746)
- Full selection: true; requested seed: 606294
- Full machine evidence: [delivery-summary.json](delivery-summary.json)

Counts are exact pytest nodeids. Non-selftest means functional-candidate selection, not proof of implementation or checking. Exit code 0 and coverage hits are not hardware PASS.

| Case population | Total | Raw outcomes |
|---|---:|---|
| all | 51 | PASS: 51 |
| functional | 42 | PASS: 42 |
| selftest | 9 | PASS: 9 |

### Scope and evidence gaps

- Unconfirmed requirements: R-ADMIT-ORDER, R-ADMIT-SNAPSHOT, R-ADMIT-REDIRECT-GUARD, R-ENDPTR-SNAPSHOT, R-ENDPTR-TAIL, R-RETIRE-PREFIX, R-RETIRE-ADVANCE, R-PRECOMMIT-MATCH, R-PRECOMMIT-STATE, R-RELEASE, R-REDIRECT-CAPTURE, R-REDIRECT-RECOVER, R-RESET-ASYNC, R-RESET-CONVERGE, R-CAPACITY-BOUNDS, R-CAPACITY-DOMAIN, R-EMPTY
- Scope exclusions: S-ADMIT-SNAPSHOT-NUMLSELEM, S-ADMIT-REDIRECT-GUARD, S-ENDPTR-TAIL-PRIORITY, S-RETIRE-ADVANCE-FLOWS, S-PRECOMMIT-STATE-MASK, S-RELEASE-DEQ-REACHES-END, S-RELEASE-DEQCOUNT-EQUIV, S-REDIRECT-CAPTURE-SUFFIX, S-REDIRECT-CAPTURE-CONSECUTIVE, S-REDIRECT-RECOVER-SURVIVOR, S-REDIRECT-RECOVER-EMPTY, S-REDIRECT-RECOVER-HEAD-RETIRED, S-RESET-CONVERGE, S-CAPACITY-DOMAIN-LEGAL, S-CAPACITY-DOMAIN-OUT-OF-DOMAIN, S-EMPTY-REDIRECT-ROLLBACK, static:S-ADMIT-REDIRECT-1, static:S-RELEASE-LEVEL-1, static:S-RESET-RETIRED-1, static:S-RESET-PRECOMMIT-1, static:S-REDIRECT-STALL-1, static:S-ROBHEAD-HOLD-1, static:S-EMPTY-VIRTUAL-1, static:S-HEADROBIDX-NOVALID-1
- Static candidates: id: S-ADMIT-REDIRECT-1; source: VirtualStoreQueue/VirtualStoreQueue.sv; status: out-of-domain, id: S-RELEASE-LEVEL-1; source: VirtualStoreQueue/VirtualStoreQueue.sv; status: unconfirmed, id: S-RESET-RETIRED-1; source: VirtualStoreQueue/VirtualStoreQueue.sv; status: unconfirmed, id: S-RESET-PRECOMMIT-1; source: VirtualStoreQueue/VirtualStoreQueue.sv; status: unconfirmed, id: S-REDIRECT-STALL-1; source: VirtualStoreQueue/VirtualStoreQueue.sv; status: unconfirmed, id: S-ROBHEAD-HOLD-1; source: VirtualStoreQueue/VirtualStoreQueue.sv; status: unconfirmed, id: S-EMPTY-VIRTUAL-1; source: VirtualStoreQueue/VirtualStoreQueue.sv; status: unconfirmed, id: S-HEADROBIDX-NOVALID-1; source: VirtualStoreQueue/VirtualStoreQueue.sv; status: out-of-domain

Functional coverage target met: true. Native coverage required: true; review state: complete.

| Native metric | Collection | Hit / found | Zero points | Raw | Effective | Justified | Optional gaps | Target |
|---|---|---:|---:|---:|---:|---:|---:|---|
| line | collected | 10210 / 10212 | 2 | 99.98% | 100.00% | 2 | 0 | 99% (met) |
| branch | collected | 295 / 298 | 3 | 98.99% | 100.00% | 3 | 0 | 99% (met) |
| toggle | collected | 5352 / 5353 | 1 | 99.98% | 100.00% | 1 | 0 | 90% (met) |

Coverage artifacts: [/home/piyan/XS/workspace/output/task-000038/workspace/ut&#95;project/results/20261226T021020Z-50a8e746/functional-coverage.json](../results/20261226T021020Z-50a8e746/functional-coverage.json); [/home/piyan/XS/workspace/output/task-000038/workspace/ut&#95;project/results/20261226T021020Z-50a8e746/coverage.html](../results/20261226T021020Z-50a8e746/coverage.html); [/home/piyan/XS/workspace/output/task-000038/workspace/ut&#95;project/results/20261226T021020Z-50a8e746/native/570525f1e14acef6f08cc5873d29b6ffe71ce60906691fc869d55775a6f68fc0/coverage.dat](../results/20261226T021020Z-50a8e746/native/570525f1e14acef6f08cc5873d29b6ffe71ce60906691fc869d55775a6f68fc0/coverage.dat)

### Scenario-to-case traceability

Each row is a planned contract. Matches are non-selftest cases with a tagged, passed/failed call phase, not proof of native execution or field checking. Raw outcomes are not requirement verdicts; rows can share nodeids.

Maintained contracts: [design](spec/design/VirtualStoreQueue.md); [verification](spec/verification/VirtualStoreQueue.md); [manual reviews](reviews).

| Scenario | Requirement / basis | Source | Scope / reason | Call-phase cases | Raw outcomes |
|---|---|---|---|---|---|
| S-ADMIT-ORDER-DENSE | R-ADMIT-ORDER / inferred | [VirtualStoreQueue/VirtualStoreQueue.scala&#35;151-197](../../VirtualStoreQueue/VirtualStoreQueue.scala#151-197) | active | [C1](#case-1), [C28](#case-28) | PASS: 2 |
| S-ADMIT-ORDER-SPARSE | R-ADMIT-ORDER / inferred | [VirtualStoreQueue/VirtualStoreQueue.scala&#35;151-197](../../VirtualStoreQueue/VirtualStoreQueue.scala#151-197) | active | [C2](#case-2), [C39](#case-39) | PASS: 2 |
| S-ADMIT-REDIRECT-GUARD | R-ADMIT-REDIRECT-GUARD / open | [VirtualStoreQueue/VirtualStoreQueue.sv&#35;5999-14317](../../VirtualStoreQueue/VirtualStoreQueue.sv#5999-14317) | deferred / 同拍 raw redirect+dispatch 的合法域与期望行为 open，缺独立规格确认；关闭条件：设计负责人确认后建立独立预期并做成对控制；承接方：ROB producer/设计负责人 | No matching call-phase candidates recorded | — |
| S-ADMIT-SNAPSHOT-IDENTITY | R-ADMIT-SNAPSHOT / inferred | [VirtualStoreQueue/VirtualStoreQueue.scala&#35;151-197](../../VirtualStoreQueue/VirtualStoreQueue.scala#151-197) | active | [C38](#case-38), [C40](#case-40) | PASS: 2 |
| S-ADMIT-SNAPSHOT-NUMLSELEM | R-ADMIT-SNAPSHOT / inferred | [VirtualStoreQueue/VirtualStoreQueue.scala&#35;151-197](../../VirtualStoreQueue/VirtualStoreQueue.scala#151-197) | deferred / numLsElem=16 与 0-flow uop 的合法域和独立期望未确认，缺独立合同；关闭条件：设计负责人提供合法域与边界语义后补测；承接方：设计负责人/上游 producer | No matching call-phase candidates recorded | — |
| S-CAPACITY-BOUNDS-PHYSICAL | R-CAPACITY-BOUNDS / inferred | [VirtualStoreQueue/VirtualStoreQueue.scala&#35;59,94,214-215](../../VirtualStoreQueue/VirtualStoreQueue.scala#59%2C94%2C214-215) | active | [C5](#case-5) | PASS: 1 |
| S-CAPACITY-BOUNDS-VIRTUAL | R-CAPACITY-BOUNDS / inferred | [VirtualStoreQueue/VirtualStoreQueue.scala&#35;59,94,214-215](../../VirtualStoreQueue/VirtualStoreQueue.scala#59%2C94%2C214-215) | active | [C41](#case-41) | PASS: 1 |
| S-CAPACITY-DOMAIN-LEGAL | R-CAPACITY-DOMAIN / open | [VirtualStoreQueue/VirtualStoreQueue.scala&#35;214-215](../../VirtualStoreQueue/VirtualStoreQueue.scala#214-215) | deferred / 无公开 ready/canAccept，容量/恢复阻塞不可直接观察且合法 producer 合同 open；关闭条件：设计负责人确认合同与接口版本后补测；承接方：上游 producer/设计负责人 | No matching call-phase candidates recorded | — |
| S-CAPACITY-DOMAIN-OUT-OF-DOMAIN | R-CAPACITY-DOMAIN / open | [VirtualStoreQueue/VirtualStoreQueue.scala&#35;214-215](../../VirtualStoreQueue/VirtualStoreQueue.scala#214-215) | out-of-domain / 超出推断合法 producer 域（满队列/恢复期 dispatch、同拍 raw redirect+dispatch、伪造 ready），由上游 producer/LsqEnqCtrl 承接；本层不判定 PASS/FAIL | No matching call-phase candidates recorded | — |
| S-EMPTY-LIFECYCLE | R-EMPTY / inferred | [VirtualStoreQueue/VirtualStoreQueue.sv&#35;1234-1236](../../VirtualStoreQueue/VirtualStoreQueue.sv#1234-1236) | active | [C3](#case-3) | PASS: 1 |
| S-EMPTY-REDIRECT-ROLLBACK | R-EMPTY / inferred | [VirtualStoreQueue/VirtualStoreQueue.sv&#35;1234-1236](../../VirtualStoreQueue/VirtualStoreQueue.sv#1234-1236) | deferred / 回退相位依赖 R-REDIRECT-CAPTURE open 合同；关闭条件：设计负责人确认 redirect 相位后补测；承接方：设计负责人/ROB producer | No matching call-phase candidates recorded | — |
| S-EMPTY-WRAP | R-EMPTY / inferred | [VirtualStoreQueue/VirtualStoreQueue.sv&#35;1234-1236](../../VirtualStoreQueue/VirtualStoreQueue.sv#1234-1236) | active | [C42](#case-42) | PASS: 1 |
| S-ENDPTR-SNAPSHOT-EXPOSE | R-ENDPTR-SNAPSHOT / inferred | [VirtualStoreQueue/VirtualStoreQueue.scala&#35;199-211](../../VirtualStoreQueue/VirtualStoreQueue.scala#199-211) | active | [C29](#case-29), [C43](#case-43) | PASS: 2 |
| S-ENDPTR-SNAPSHOT-WRAP | R-ENDPTR-SNAPSHOT / inferred | [VirtualStoreQueue/VirtualStoreQueue.scala&#35;199-211](../../VirtualStoreQueue/VirtualStoreQueue.scala#199-211) | active | [C44](#case-44) | PASS: 1 |
| S-ENDPTR-TAIL-PRIORITY | R-ENDPTR-TAIL / inferred | [VirtualStoreQueue/VirtualStoreQueue.scala&#35;199-211](../../VirtualStoreQueue/VirtualStoreQueue.scala#199-211) | deferred / redirectPtr.valid 与 enq 同拍优先级未独立确认，缺规格依据；关闭条件：设计负责人确认优先级后补测；承接方：设计负责人/ROB producer | No matching call-phase candidates recorded | — |
| S-ENDPTR-TAIL-REDIRECT | R-ENDPTR-TAIL / inferred | [VirtualStoreQueue/VirtualStoreQueue.scala&#35;199-211](../../VirtualStoreQueue/VirtualStoreQueue.scala#199-211) | active | [C30](#case-30), [C45](#case-45) | PASS: 2 |
| S-ENDPTR-TAIL-UPDATE | R-ENDPTR-TAIL / inferred | [VirtualStoreQueue/VirtualStoreQueue.scala&#35;199-211](../../VirtualStoreQueue/VirtualStoreQueue.scala#199-211) | active | [C4](#case-4), [C31](#case-31) | PASS: 2 |
| S-PRECOMMIT-MATCH-EQUAL | R-PRECOMMIT-MATCH / inferred | [VirtualStoreQueue/VirtualStoreQueue.scala&#35;286-335](../../VirtualStoreQueue/VirtualStoreQueue.scala#286-335) | active | [C32](#case-32), [C46](#case-46) | PASS: 2 |
| S-PRECOMMIT-MATCH-MISMATCH | R-PRECOMMIT-MATCH / inferred | [VirtualStoreQueue/VirtualStoreQueue.scala&#35;286-335](../../VirtualStoreQueue/VirtualStoreQueue.scala#286-335) | active | [C33](#case-33), [C47](#case-47) | PASS: 2 |
| S-PRECOMMIT-STATE-HEAD-NO-RETIRE | R-PRECOMMIT-STATE / inferred | [VirtualStoreQueue/VirtualStoreQueue.scala&#35;286-335](../../VirtualStoreQueue/VirtualStoreQueue.scala#286-335) | active | [C34](#case-34), [C48](#case-48) | PASS: 2 |
| S-PRECOMMIT-STATE-MASK | R-PRECOMMIT-STATE / inferred | [VirtualStoreQueue/VirtualStoreQueue.scala&#35;286-335](../../VirtualStoreQueue/VirtualStoreQueue.scala#286-335) | deferred / valid 屏蔽/保持与 headRobIdx 无 valid 窗口未独立确认；关闭条件：设计负责人确认相位合同后补测；承接方：设计负责人 | [C17](#case-17) | PASS: 1 |
| S-REDIRECT-CAPTURE-CONSECUTIVE | R-REDIRECT-CAPTURE / open | [VirtualStoreQueue/VirtualStoreQueue.scala&#35;218-252](../../VirtualStoreQueue/VirtualStoreQueue.scala#218-252) | deferred / 连续 redirect 语义与合法相邻拍边界未确认；关闭条件：设计负责人确认后补测；承接方：ROB producer/设计负责人 | No matching call-phase candidates recorded | — |
| S-REDIRECT-CAPTURE-SUFFIX | R-REDIRECT-CAPTURE / open | [VirtualStoreQueue/VirtualStoreQueue.scala&#35;218-252](../../VirtualStoreQueue/VirtualStoreQueue.scala#218-252) | deferred / redirect 锁存/回退相位与 level 同条目取消边界 open，缺独立规格；关闭条件：设计负责人确认相位与边界后补测；承接方：ROB producer/设计负责人 | [C18](#case-18) | PASS: 1 |
| S-REDIRECT-RECOVER-EMPTY | R-REDIRECT-RECOVER / open | [VirtualStoreQueue/VirtualStoreQueue.scala&#35;218-252](../../VirtualStoreQueue/VirtualStoreQueue.scala#218-252) | deferred / 空恢复选择（已退休物理指针）与 stall/empty 相位 open；关闭条件：设计负责人确认后补测；承接方：设计负责人 | [C19](#case-19) | PASS: 1 |
| S-REDIRECT-RECOVER-HEAD-RETIRED | R-REDIRECT-RECOVER / open | [VirtualStoreQueue/VirtualStoreQueue.scala&#35;218-252](../../VirtualStoreQueue/VirtualStoreQueue.scala#218-252) | deferred / release 到 walk 转移与 deqPtr 合法前进相位 open；关闭条件：设计负责人确认后补测；承接方：设计负责人/PhysicalStoreQueue | [C20](#case-20) | PASS: 1 |
| S-REDIRECT-RECOVER-SURVIVOR | R-REDIRECT-RECOVER / open | [VirtualStoreQueue/VirtualStoreQueue.scala&#35;218-252](../../VirtualStoreQueue/VirtualStoreQueue.scala#218-252) | deferred / 恢复选择优先级与 P2-P4/stall 相位 open，缺独立规格；关闭条件：设计负责人确认后补测；承接方：设计负责人/ROB producer | No matching call-phase candidates recorded | — |
| S-RELEASE-DEQ-REACHES-END | R-RELEASE / open | [VirtualStoreQueue/VirtualStoreQueue.scala&#35;384-388](../../VirtualStoreQueue/VirtualStoreQueue.scala#384-388) | deferred / SV 无 deqCount 端口，deqPtr 静态电平与真实消费事件等价性及合法前进规则 open；关闭条件：设计负责人/PSQ 负责人确认释放合同后补测；承接方：PhysicalStoreQueue/设计负责人 | [C21](#case-21) | PASS: 1 |
| S-RELEASE-DEQCOUNT-EQUIV | R-RELEASE / open | [VirtualStoreQueue/VirtualStoreQueue.scala&#35;384-388](../../VirtualStoreQueue/VirtualStoreQueue.scala#384-388) | deferred / 父实例 deqCount 连接在 SV 缺失，deqPtr 与消费事件等价性未证明；关闭条件：设计负责人确认合同并对齐版本；承接方：PhysicalStoreQueue/设计负责人 | No matching call-phase candidates recorded | — |
| S-RESET-ASYNC-ACTIVE | R-RESET-ASYNC / inferred | [VirtualStoreQueue/VirtualStoreQueue.sv&#35;14465-14776](../../VirtualStoreQueue/VirtualStoreQueue.sv#14465-14776) | active | [C6](#case-6), [C22](#case-22), [C35](#case-35) | PASS: 3 |
| S-RESET-ASYNC-IDLE | R-RESET-ASYNC / inferred | [VirtualStoreQueue/VirtualStoreQueue.sv&#35;14465-14776](../../VirtualStoreQueue/VirtualStoreQueue.sv#14465-14776) | active | [C7](#case-7) | PASS: 1 |
| S-RESET-CONVERGE | R-RESET-CONVERGE / open | [VirtualStoreQueue/VirtualStoreQueue.sv&#35;14465-14776](../../VirtualStoreQueue/VirtualStoreQueue.sv#14465-14776) | deferred / 同步寄存器收敛窗口、最小保持/释放与旧 sync 状态语义 open；关闭条件：设计负责人确认合同后补测；承接方：设计负责人 | No matching call-phase candidates recorded | — |
| S-RETIRE-ADVANCE-FLOWS | R-RETIRE-ADVANCE / inferred | [VirtualStoreQueue/VirtualStoreQueue.scala&#35;254-284](../../VirtualStoreQueue/VirtualStoreQueue.scala#254-284) | deferred / retiredPtr 多级寄存延迟的精确公开相位未独立确认；关闭条件：设计负责人确认相位合同后补逐拍比较；承接方：设计负责人 | No matching call-phase candidates recorded | — |
| S-RETIRE-ADVANCE-WRAP | R-RETIRE-ADVANCE / inferred | [VirtualStoreQueue/VirtualStoreQueue.scala&#35;254-284](../../VirtualStoreQueue/VirtualStoreQueue.scala#254-284) | active | [C49](#case-49) | PASS: 1 |
| S-RETIRE-PREFIX-FULL8 | R-RETIRE-PREFIX / inferred | [VirtualStoreQueue/VirtualStoreQueue.scala&#35;254-284](../../VirtualStoreQueue/VirtualStoreQueue.scala#254-284) | active | [C36](#case-36), [C50](#case-50) | PASS: 2 |
| S-RETIRE-PREFIX-PARTIAL | R-RETIRE-PREFIX / inferred | [VirtualStoreQueue/VirtualStoreQueue.scala&#35;254-284](../../VirtualStoreQueue/VirtualStoreQueue.scala#254-284) | active | [C37](#case-37), [C51](#case-51) | PASS: 2 |

### Bug / issue records

Failed case count: 0. Current-run issue record count: 0. Independent root-cause count: not established. Each current failure needs its own CASE report.

### Detailed cases

Look up the exact nodeid in [cases.json](../results/20261226T021020Z-50a8e746/cases.json) for full phase fields, capture text and truncation counts. Scenario tags refer to the planned contracts above. Implementation status, accepted stimulus, actual comparisons and per-UID completion are not established by this run receipt. Captured messages are not parsed into comparisons, completion or effective seed evidence. Waveform links do not prove analysis or continued file availability.

<a id="case-1"></a>

<details><summary>C1 · PASS · tests/test&#95;api&#95;scenarios.py::test&#95;dispatch&#95;dense&#95;lanes&#95;compact&#95;and&#95;hold</summary>

- selftest: false; roles: api; scenario tags: S-ADMIT-ORDER-DENSE
- declared_native_seed: 606294; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualStoreQueue; source: /home/piyan/XS/workspace/output/task-000038/workspace/ut&#95;project/dut/VirtualStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 570525f1e14acef6f08cc5873d29b6ffe71ce60906691fc869d55775a6f68fc0
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.028609291883185506 | not recorded |
| call | passed | 0.008485975908115506 | not recorded |
| teardown | passed | 0.04223411809653044 | not recorded |

</details>

<a id="case-2"></a>

<details><summary>C2 · PASS · tests/test&#95;api&#95;scenarios.py::test&#95;dispatch&#95;sparse&#95;and&#95;gated&#95;lanes&#95;only&#95;accept&#95;valid&#95;needalloc</summary>

- selftest: false; roles: api; scenario tags: S-ADMIT-ORDER-SPARSE
- declared_native_seed: 606294; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualStoreQueue; source: /home/piyan/XS/workspace/output/task-000038/workspace/ut&#95;project/dut/VirtualStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 570525f1e14acef6f08cc5873d29b6ffe71ce60906691fc869d55775a6f68fc0
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.028697212925180793 | not recorded |
| call | passed | 0.011063576210290194 | not recorded |
| teardown | passed | 0.042217151960358024 | not recorded |

</details>

<a id="case-3"></a>

<details><summary>C3 · PASS · tests/test&#95;api&#95;scenarios.py::test&#95;empty&#95;lifecycle&#95;after&#95;reset&#95;accept&#95;and&#95;hold</summary>

- selftest: false; roles: api; scenario tags: S-EMPTY-LIFECYCLE
- declared_native_seed: 606294; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualStoreQueue; source: /home/piyan/XS/workspace/output/task-000038/workspace/ut&#95;project/dut/VirtualStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 570525f1e14acef6f08cc5873d29b6ffe71ce60906691fc869d55775a6f68fc0
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02863342291675508 | not recorded |
| call | passed | 0.008324558846652508 | not recorded |
| teardown | passed | 0.04173156199976802 | not recorded |

</details>

<a id="case-4"></a>

<details><summary>C4 · PASS · tests/test&#95;api&#95;scenarios.py::test&#95;endptr&#95;tail&#95;update&#95;last&#95;accepted&#95;lane&#95;and&#95;hold</summary>

- selftest: false; roles: api; scenario tags: S-ENDPTR-TAIL-UPDATE
- declared_native_seed: 606294; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualStoreQueue; source: /home/piyan/XS/workspace/output/task-000038/workspace/ut&#95;project/dut/VirtualStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 570525f1e14acef6f08cc5873d29b6ffe71ce60906691fc869d55775a6f68fc0
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.030635501956567168 | not recorded |
| call | passed | 0.03356587886810303 | not recorded |
| teardown | passed | 0.04150888789445162 | not recorded |

</details>

<a id="case-5"></a>

<details><summary>C5 · PASS · tests/test&#95;api&#95;scenarios.py::test&#95;physical&#95;enq&#95;ptr&#95;wrap&#95;boundaries</summary>

- selftest: false; roles: api; scenario tags: S-CAPACITY-BOUNDS-PHYSICAL
- declared_native_seed: 606294; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualStoreQueue; source: /home/piyan/XS/workspace/output/task-000038/workspace/ut&#95;project/dut/VirtualStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 570525f1e14acef6f08cc5873d29b6ffe71ce60906691fc869d55775a6f68fc0
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.028619535034522414 | not recorded |
| call | passed | 0.01655415492132306 | not recorded |
| teardown | passed | 0.04172144993208349 | not recorded |

</details>

<a id="case-6"></a>

<details><summary>C6 · PASS · tests/test&#95;api&#95;scenarios.py::test&#95;reset&#95;async&#95;active&#95;clears&#95;and&#95;accepts&#95;new&#95;dispatch</summary>

- selftest: false; roles: api; scenario tags: S-RESET-ASYNC-ACTIVE
- declared_native_seed: 606294; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualStoreQueue; source: /home/piyan/XS/workspace/output/task-000038/workspace/ut&#95;project/dut/VirtualStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 570525f1e14acef6f08cc5873d29b6ffe71ce60906691fc869d55775a6f68fc0
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02935266704298556 | not recorded |
| call | passed | 0.009529286995530128 | not recorded |
| teardown | passed | 0.04242405598051846 | not recorded |

</details>

<a id="case-7"></a>

<details><summary>C7 · PASS · tests/test&#95;api&#95;scenarios.py::test&#95;reset&#95;async&#95;idle&#95;clears&#95;public&#95;outputs&#95;and&#95;holds</summary>

- selftest: false; roles: api; scenario tags: S-RESET-ASYNC-IDLE
- declared_native_seed: 606294; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualStoreQueue; source: /home/piyan/XS/workspace/output/task-000038/workspace/ut&#95;project/dut/VirtualStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 570525f1e14acef6f08cc5873d29b6ffe71ce60906691fc869d55775a6f68fc0
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.04342628293670714 | not recorded |
| call | passed | 0.005375594133511186 | not recorded |
| teardown | passed | 0.043303594924509525 | not recorded |

</details>

<a id="case-8"></a>

<details><summary>C8 · PASS · tests/test&#95;coverage&#95;model&#95;selftest.py::test&#95;auxiliary&#95;capture&#95;false&#95;group&#95;report</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00011909008026123047 | not recorded |
| call | passed | 0.00409806496463716 | not recorded |
| teardown | passed | 0.00012971903197467327 | not recorded |

</details>

<a id="case-9"></a>

<details><summary>C9 · PASS · tests/test&#95;coverage&#95;model&#95;selftest.py::test&#95;coverage&#95;model&#95;traceability&#95;and&#95;local&#95;sampling</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00019805901683866978 | not recorded |
| call | passed | 0.006839696085080504 | not recorded |
| teardown | passed | 0.00013719801791012287 | not recorded |

</details>

<a id="case-10"></a>

<details><summary>C10 · PASS · tests/test&#95;coverage&#95;model&#95;selftest.py::test&#95;empty&#95;group&#95;pin&#95;binding&#95;constructs</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 606294; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualStoreQueue; source: /home/piyan/XS/workspace/output/task-000038/workspace/ut&#95;project/dut/VirtualStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 570525f1e14acef6f08cc5873d29b6ffe71ce60906691fc869d55775a6f68fc0

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.025159945944324136 | not recorded |
| call | passed | 0.012354274047538638 | not recorded |
| teardown | passed | 0.03852691198699176 | not recorded |

</details>

<a id="case-11"></a>

<details><summary>C11 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;envcheck&#95;bundle&#95;port&#95;contract&#95;and&#95;ownership</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 606294; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualStoreQueue; source: /home/piyan/XS/workspace/output/task-000038/workspace/ut&#95;project/dut/VirtualStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 570525f1e14acef6f08cc5873d29b6ffe71ce60906691fc869d55775a6f68fc0

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.025299265049397945 | not recorded |
| call | passed | 0.0031387058552354574 | not recorded |
| teardown | passed | 0.04644888895563781 | not recorded |

</details>

<a id="case-12"></a>

<details><summary>C12 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;envcheck&#95;input&#95;and&#95;completion&#95;boundaries</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 606294; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualStoreQueue; source: /home/piyan/XS/workspace/output/task-000038/workspace/ut&#95;project/dut/VirtualStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 570525f1e14acef6f08cc5873d29b6ffe71ce60906691fc869d55775a6f68fc0

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.028707193909212947 | not recorded |
| call | passed | 0.002337300917133689 | not recorded |
| teardown | passed | 0.0396647269371897 | not recorded |

</details>

<a id="case-13"></a>

<details><summary>C13 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;envcheck&#95;legal&#95;control&#95;and&#95;auxiliary&#95;coverage</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 606294; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualStoreQueue; source: /home/piyan/XS/workspace/output/task-000038/workspace/ut&#95;project/dut/VirtualStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 570525f1e14acef6f08cc5873d29b6ffe71ce60906691fc869d55775a6f68fc0

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.030235127080231905 | not recorded |
| call | passed | 0.005680249072611332 | not recorded |
| teardown | passed | 0.04999161488376558 | not recorded |

</details>

<a id="case-14"></a>

<details><summary>C14 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;envcheck&#95;single&#95;error&#95;controls&#95;at&#95;promised&#95;checkpoints</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 606294; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualStoreQueue; source: /home/piyan/XS/workspace/output/task-000038/workspace/ut&#95;project/dut/VirtualStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 570525f1e14acef6f08cc5873d29b6ffe71ce60906691fc869d55775a6f68fc0

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.028896098025143147 | not recorded |
| call | passed | 0.0025947359390556812 | not recorded |
| teardown | passed | 0.039554248098284006 | not recorded |

</details>

<a id="case-15"></a>

<details><summary>C15 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;envcheck&#95;transaction&#95;api&#95;emission&#95;acceptance&#95;response&#95;and&#95;finish</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 606294; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualStoreQueue; source: /home/piyan/XS/workspace/output/task-000038/workspace/ut&#95;project/dut/VirtualStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 570525f1e14acef6f08cc5873d29b6ffe71ce60906691fc869d55775a6f68fc0

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.028585138032212853 | not recorded |
| call | passed | 0.021217052126303315 | not recorded |
| teardown | passed | 0.045686593977734447 | not recorded |

</details>

<a id="case-16"></a>

<details><summary>C16 · PASS · tests/test&#95;fixture&#95;smoke.py::test&#95;native&#95;dut&#95;fixture&#95;lifecycle</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 606294; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualStoreQueue; source: /home/piyan/XS/workspace/output/task-000038/workspace/ut&#95;project/dut/VirtualStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 570525f1e14acef6f08cc5873d29b6ffe71ce60906691fc869d55775a6f68fc0

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.025426695123314857 | not recorded |
| call | passed | 0.0002680518664419651 | not recorded |
| teardown | passed | 0.03834603517316282 | not recorded |

</details>

<a id="case-17"></a>

<details><summary>C17 · PASS · tests/test&#95;functional&#95;refine.py::test&#95;refine&#95;precommit&#95;state&#95;mask&#95;redirect</summary>

- selftest: false; roles: —; scenario tags: S-PRECOMMIT-STATE-MASK
- declared_native_seed: 606294; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualStoreQueue; source: /home/piyan/XS/workspace/output/task-000038/workspace/ut&#95;project/dut/VirtualStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 570525f1e14acef6f08cc5873d29b6ffe71ce60906691fc869d55775a6f68fc0
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.029113251948729157 | not recorded |
| call | passed | 0.008637621067464352 | not recorded |
| teardown | passed | 0.045089375926181674 | not recorded |

</details>

<a id="case-18"></a>

<details><summary>C18 · PASS · tests/test&#95;functional&#95;refine.py::test&#95;refine&#95;redirect&#95;capture&#95;level&#95;boundaries</summary>

- selftest: false; roles: —; scenario tags: S-REDIRECT-CAPTURE-SUFFIX
- declared_native_seed: 606294; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualStoreQueue; source: /home/piyan/XS/workspace/output/task-000038/workspace/ut&#95;project/dut/VirtualStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 570525f1e14acef6f08cc5873d29b6ffe71ce60906691fc869d55775a6f68fc0
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.028877730946987867 | not recorded |
| call | passed | 0.01899173203855753 | not recorded |
| teardown | passed | 0.04219886404462159 | not recorded |

</details>

<a id="case-19"></a>

<details><summary>C19 · PASS · tests/test&#95;functional&#95;refine.py::test&#95;refine&#95;redirect&#95;recover&#95;empty&#95;all&#95;suffix</summary>

- selftest: false; roles: —; scenario tags: S-REDIRECT-RECOVER-EMPTY
- declared_native_seed: 606294; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualStoreQueue; source: /home/piyan/XS/workspace/output/task-000038/workspace/ut&#95;project/dut/VirtualStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 570525f1e14acef6f08cc5873d29b6ffe71ce60906691fc869d55775a6f68fc0
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02878200402483344 | not recorded |
| call | passed | 0.008897153893485665 | not recorded |
| teardown | passed | 0.04178058309480548 | not recorded |

</details>

<a id="case-20"></a>

<details><summary>C20 · PASS · tests/test&#95;functional&#95;refine.py::test&#95;refine&#95;redirect&#95;recover&#95;head&#95;retired</summary>

- selftest: false; roles: —; scenario tags: S-REDIRECT-RECOVER-HEAD-RETIRED
- declared_native_seed: 606294; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualStoreQueue; source: /home/piyan/XS/workspace/output/task-000038/workspace/ut&#95;project/dut/VirtualStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 570525f1e14acef6f08cc5873d29b6ffe71ce60906691fc869d55775a6f68fc0
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.028964698081836104 | not recorded |
| call | passed | 0.012891082093119621 | not recorded |
| teardown | passed | 0.0417453630361706 | not recorded |

</details>

<a id="case-21"></a>

<details><summary>C21 · PASS · tests/test&#95;functional&#95;refine.py::test&#95;refine&#95;release&#95;deq&#95;ptr&#95;boundaries</summary>

- selftest: false; roles: —; scenario tags: S-RELEASE-DEQ-REACHES-END
- declared_native_seed: 606294; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualStoreQueue; source: /home/piyan/XS/workspace/output/task-000038/workspace/ut&#95;project/dut/VirtualStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 570525f1e14acef6f08cc5873d29b6ffe71ce60906691fc869d55775a6f68fc0
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02908892184495926 | not recorded |
| call | passed | 0.02114904602058232 | not recorded |
| teardown | passed | 0.5416148859076202 | not recorded |

</details>

<a id="case-22"></a>

<details><summary>C22 · PASS · tests/test&#95;functional&#95;refine.py::test&#95;refine&#95;reset&#95;async&#95;recovering&#95;and&#95;new&#95;txn</summary>

- selftest: false; roles: —; scenario tags: S-RESET-ASYNC-ACTIVE
- declared_native_seed: 606294; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualStoreQueue; source: /home/piyan/XS/workspace/output/task-000038/workspace/ut&#95;project/dut/VirtualStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 570525f1e14acef6f08cc5873d29b6ffe71ce60906691fc869d55775a6f68fc0
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.029019474983215332 | not recorded |
| call | passed | 0.011813979828730226 | not recorded |
| teardown | passed | 0.04270172701217234 | not recorded |

</details>

<a id="case-23"></a>

<details><summary>C23 · PASS · tests/test&#95;native&#95;coverage&#95;refine.py::test&#95;native&#95;toggle&#95;datapath&#95;patterns</summary>

- selftest: false; roles: —; scenario tags: —
- declared_native_seed: 606294; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualStoreQueue; source: /home/piyan/XS/workspace/output/task-000038/workspace/ut&#95;project/dut/VirtualStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 570525f1e14acef6f08cc5873d29b6ffe71ce60906691fc869d55775a6f68fc0
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.029016918037086725 | not recorded |
| call | passed | 0.32830595690757036 | not recorded |
| teardown | passed | 0.04292665095999837 | not recorded |

</details>

<a id="case-24"></a>

<details><summary>C24 · PASS · tests/test&#95;native&#95;coverage&#95;refine.py::test&#95;native&#95;toggle&#95;enq&#95;lane&#95;slot&#95;sweep</summary>

- selftest: false; roles: —; scenario tags: —
- declared_native_seed: 606294; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualStoreQueue; source: /home/piyan/XS/workspace/output/task-000038/workspace/ut&#95;project/dut/VirtualStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 570525f1e14acef6f08cc5873d29b6ffe71ce60906691fc869d55775a6f68fc0
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02929770201444626 | not recorded |
| call | passed | 0.30269787507131696 | not recorded |
| teardown | passed | 0.04244777699932456 | not recorded |

</details>

<a id="case-25"></a>

<details><summary>C25 · PASS · tests/test&#95;native&#95;coverage&#95;refine.py::test&#95;native&#95;toggle&#95;full&#95;queue&#95;redirect&#95;cancel</summary>

- selftest: false; roles: —; scenario tags: —
- declared_native_seed: 606294; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualStoreQueue; source: /home/piyan/XS/workspace/output/task-000038/workspace/ut&#95;project/dut/VirtualStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 570525f1e14acef6f08cc5873d29b6ffe71ce60906691fc869d55775a6f68fc0
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.029188808985054493 | not recorded |
| call | passed | 0.05108775990083814 | not recorded |
| teardown | passed | 0.04320417903363705 | not recorded |

</details>

<a id="case-26"></a>

<details><summary>C26 · PASS · tests/test&#95;native&#95;coverage&#95;refine.py::test&#95;native&#95;toggle&#95;precommit&#95;headflag&#95;and&#95;deq&#95;bits</summary>

- selftest: false; roles: —; scenario tags: —
- declared_native_seed: 606294; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualStoreQueue; source: /home/piyan/XS/workspace/output/task-000038/workspace/ut&#95;project/dut/VirtualStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 570525f1e14acef6f08cc5873d29b6ffe71ce60906691fc869d55775a6f68fc0
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.029202525969594717 | not recorded |
| call | passed | 0.021704107988625765 | not recorded |
| teardown | passed | 0.04240174312144518 | not recorded |

</details>

<a id="case-27"></a>

<details><summary>C27 · PASS · tests/test&#95;native&#95;coverage&#95;refine.py::test&#95;native&#95;toggle&#95;retire&#95;flow&#95;sums</summary>

- selftest: false; roles: —; scenario tags: —
- declared_native_seed: 606294; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualStoreQueue; source: /home/piyan/XS/workspace/output/task-000038/workspace/ut&#95;project/dut/VirtualStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 570525f1e14acef6f08cc5873d29b6ffe71ce60906691fc869d55775a6f68fc0
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.028942163102328777 | not recorded |
| call | passed | 0.01633977610617876 | not recorded |
| teardown | passed | 0.04212621506303549 | not recorded |

</details>

<a id="case-28"></a>

<details><summary>C28 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;dense&#95;lanes&#95;compact&#95;and&#95;hold</summary>

- selftest: false; roles: random; scenario tags: S-ADMIT-ORDER-DENSE
- declared_native_seed: 606294; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualStoreQueue; source: /home/piyan/XS/workspace/output/task-000038/workspace/ut&#95;project/dut/VirtualStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 570525f1e14acef6f08cc5873d29b6ffe71ce60906691fc869d55775a6f68fc0
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02919998485594988 | not recorded |
| call | passed | 0.017498763976618648 | not recorded |
| teardown | passed | 0.0418292589019984 | not recorded |

</details>

<a id="case-29"></a>

<details><summary>C29 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;endptr&#95;snapshot&#95;expose</summary>

- selftest: false; roles: random; scenario tags: S-ENDPTR-SNAPSHOT-EXPOSE
- declared_native_seed: 606294; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualStoreQueue; source: /home/piyan/XS/workspace/output/task-000038/workspace/ut&#95;project/dut/VirtualStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 570525f1e14acef6f08cc5873d29b6ffe71ce60906691fc869d55775a6f68fc0
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.030900924932211637 | not recorded |
| call | passed | 0.036353909876197577 | not recorded |
| teardown | passed | 0.04203512193635106 | not recorded |

</details>

<a id="case-30"></a>

<details><summary>C30 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;endptr&#95;tail&#95;redirect</summary>

- selftest: false; roles: random; scenario tags: S-ENDPTR-TAIL-REDIRECT
- declared_native_seed: 606294; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualStoreQueue; source: /home/piyan/XS/workspace/output/task-000038/workspace/ut&#95;project/dut/VirtualStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 570525f1e14acef6f08cc5873d29b6ffe71ce60906691fc869d55775a6f68fc0
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.029199952026829123 | not recorded |
| call | passed | 0.010901439003646374 | not recorded |
| teardown | passed | 0.043038473930209875 | not recorded |

</details>

<a id="case-31"></a>

<details><summary>C31 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;endptr&#95;tail&#95;update</summary>

- selftest: false; roles: random; scenario tags: S-ENDPTR-TAIL-UPDATE
- declared_native_seed: 606294; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualStoreQueue; source: /home/piyan/XS/workspace/output/task-000038/workspace/ut&#95;project/dut/VirtualStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 570525f1e14acef6f08cc5873d29b6ffe71ce60906691fc869d55775a6f68fc0
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.029085553949698806 | not recorded |
| call | passed | 0.02375609311275184 | not recorded |
| teardown | passed | 0.042729441076517105 | not recorded |

</details>

<a id="case-32"></a>

<details><summary>C32 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;precommit&#95;match&#95;equal</summary>

- selftest: false; roles: random; scenario tags: S-PRECOMMIT-MATCH-EQUAL
- declared_native_seed: 606294; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualStoreQueue; source: /home/piyan/XS/workspace/output/task-000038/workspace/ut&#95;project/dut/VirtualStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 570525f1e14acef6f08cc5873d29b6ffe71ce60906691fc869d55775a6f68fc0
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03150797192938626 | not recorded |
| call | passed | 0.013658607145771384 | not recorded |
| teardown | passed | 0.04303611000068486 | not recorded |

</details>

<a id="case-33"></a>

<details><summary>C33 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;precommit&#95;match&#95;mismatch</summary>

- selftest: false; roles: random; scenario tags: S-PRECOMMIT-MATCH-MISMATCH
- declared_native_seed: 606294; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualStoreQueue; source: /home/piyan/XS/workspace/output/task-000038/workspace/ut&#95;project/dut/VirtualStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 570525f1e14acef6f08cc5873d29b6ffe71ce60906691fc869d55775a6f68fc0
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.029748091008514166 | not recorded |
| call | passed | 0.030824739020317793 | not recorded |
| teardown | passed | 0.042938198894262314 | not recorded |

</details>

<a id="case-34"></a>

<details><summary>C34 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;precommit&#95;state&#95;head&#95;no&#95;retire</summary>

- selftest: false; roles: random; scenario tags: S-PRECOMMIT-STATE-HEAD-NO-RETIRE
- declared_native_seed: 606294; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualStoreQueue; source: /home/piyan/XS/workspace/output/task-000038/workspace/ut&#95;project/dut/VirtualStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 570525f1e14acef6f08cc5873d29b6ffe71ce60906691fc869d55775a6f68fc0
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.029348464915528893 | not recorded |
| call | passed | 0.01636193902231753 | not recorded |
| teardown | passed | 0.043520832899957895 | not recorded |

</details>

<a id="case-35"></a>

<details><summary>C35 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;reset&#95;async&#95;active&#95;history</summary>

- selftest: false; roles: random; scenario tags: S-RESET-ASYNC-ACTIVE
- declared_native_seed: 606294; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualStoreQueue; source: /home/piyan/XS/workspace/output/task-000038/workspace/ut&#95;project/dut/VirtualStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 570525f1e14acef6f08cc5873d29b6ffe71ce60906691fc869d55775a6f68fc0
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.029987975023686886 | not recorded |
| call | passed | 0.025249156169593334 | not recorded |
| teardown | passed | 0.04868686315603554 | not recorded |

</details>

<a id="case-36"></a>

<details><summary>C36 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;retire&#95;prefix&#95;full8</summary>

- selftest: false; roles: random; scenario tags: S-RETIRE-PREFIX-FULL8
- declared_native_seed: 606294; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualStoreQueue; source: /home/piyan/XS/workspace/output/task-000038/workspace/ut&#95;project/dut/VirtualStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 570525f1e14acef6f08cc5873d29b6ffe71ce60906691fc869d55775a6f68fc0
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.029605871997773647 | not recorded |
| call | passed | 0.01784622692503035 | not recorded |
| teardown | passed | 0.04560499801300466 | not recorded |

</details>

<a id="case-37"></a>

<details><summary>C37 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;retire&#95;prefix&#95;partial</summary>

- selftest: false; roles: random; scenario tags: S-RETIRE-PREFIX-PARTIAL
- declared_native_seed: 606294; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualStoreQueue; source: /home/piyan/XS/workspace/output/task-000038/workspace/ut&#95;project/dut/VirtualStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 570525f1e14acef6f08cc5873d29b6ffe71ce60906691fc869d55775a6f68fc0
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02924301498569548 | not recorded |
| call | passed | 0.025842237984761596 | not recorded |
| teardown | passed | 0.6035454829689115 | not recorded |

</details>

<a id="case-38"></a>

<details><summary>C38 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;snapshot&#95;identity&#95;history</summary>

- selftest: false; roles: random; scenario tags: S-ADMIT-SNAPSHOT-IDENTITY
- declared_native_seed: 606294; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualStoreQueue; source: /home/piyan/XS/workspace/output/task-000038/workspace/ut&#95;project/dut/VirtualStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 570525f1e14acef6f08cc5873d29b6ffe71ce60906691fc869d55775a6f68fc0
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.028975446010008454 | not recorded |
| call | passed | 0.03149775182828307 | not recorded |
| teardown | passed | 0.04257759382016957 | not recorded |

</details>

<a id="case-39"></a>

<details><summary>C39 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;sparse&#95;lanes&#95;gating&#95;and&#95;hold</summary>

- selftest: false; roles: random; scenario tags: S-ADMIT-ORDER-SPARSE
- declared_native_seed: 606294; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualStoreQueue; source: /home/piyan/XS/workspace/output/task-000038/workspace/ut&#95;project/dut/VirtualStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 570525f1e14acef6f08cc5873d29b6ffe71ce60906691fc869d55775a6f68fc0
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.028932041954249144 | not recorded |
| call | passed | 0.01990767614915967 | not recorded |
| teardown | passed | 0.042513613821938634 | not recorded |

</details>

<a id="case-40"></a>

<details><summary>C40 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;admit&#95;snapshot&#95;identity</summary>

- selftest: false; roles: —; scenario tags: S-ADMIT-SNAPSHOT-IDENTITY
- declared_native_seed: 606294; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualStoreQueue; source: /home/piyan/XS/workspace/output/task-000038/workspace/ut&#95;project/dut/VirtualStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 570525f1e14acef6f08cc5873d29b6ffe71ce60906691fc869d55775a6f68fc0
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.030620155157521367 | not recorded |
| call | passed | 0.0207298481836915 | not recorded |
| teardown | passed | 0.04478193284012377 | not recorded |

</details>

<a id="case-41"></a>

<details><summary>C41 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;capacity&#95;bounds&#95;virtual</summary>

- selftest: false; roles: —; scenario tags: S-CAPACITY-BOUNDS-VIRTUAL
- declared_native_seed: 606294; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualStoreQueue; source: /home/piyan/XS/workspace/output/task-000038/workspace/ut&#95;project/dut/VirtualStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 570525f1e14acef6f08cc5873d29b6ffe71ce60906691fc869d55775a6f68fc0
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03561122505925596 | not recorded |
| call | passed | 0.05946358502842486 | not recorded |
| teardown | passed | 0.5891378908418119 | not recorded |

</details>

<a id="case-42"></a>

<details><summary>C42 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;empty&#95;wrap</summary>

- selftest: false; roles: —; scenario tags: S-EMPTY-WRAP
- declared_native_seed: 606294; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualStoreQueue; source: /home/piyan/XS/workspace/output/task-000038/workspace/ut&#95;project/dut/VirtualStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 570525f1e14acef6f08cc5873d29b6ffe71ce60906691fc869d55775a6f68fc0
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03148656990379095 | not recorded |
| call | passed | 0.05256410501897335 | not recorded |
| teardown | passed | 0.04366597207263112 | not recorded |

</details>

<a id="case-43"></a>

<details><summary>C43 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;endptr&#95;snapshot&#95;expose</summary>

- selftest: false; roles: —; scenario tags: S-ENDPTR-SNAPSHOT-EXPOSE
- declared_native_seed: 606294; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualStoreQueue; source: /home/piyan/XS/workspace/output/task-000038/workspace/ut&#95;project/dut/VirtualStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 570525f1e14acef6f08cc5873d29b6ffe71ce60906691fc869d55775a6f68fc0
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.029618702130392194 | not recorded |
| call | passed | 0.017757430905476213 | not recorded |
| teardown | passed | 0.043390395818278193 | not recorded |

</details>

<a id="case-44"></a>

<details><summary>C44 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;endptr&#95;snapshot&#95;wrap</summary>

- selftest: false; roles: —; scenario tags: S-ENDPTR-SNAPSHOT-WRAP
- declared_native_seed: 606294; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualStoreQueue; source: /home/piyan/XS/workspace/output/task-000038/workspace/ut&#95;project/dut/VirtualStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 570525f1e14acef6f08cc5873d29b6ffe71ce60906691fc869d55775a6f68fc0
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03038174007087946 | not recorded |
| call | passed | 0.015125483041629195 | not recorded |
| teardown | passed | 0.04284580610692501 | not recorded |

</details>

<a id="case-45"></a>

<details><summary>C45 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;endptr&#95;tail&#95;redirect</summary>

- selftest: false; roles: —; scenario tags: S-ENDPTR-TAIL-REDIRECT
- declared_native_seed: 606294; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualStoreQueue; source: /home/piyan/XS/workspace/output/task-000038/workspace/ut&#95;project/dut/VirtualStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 570525f1e14acef6f08cc5873d29b6ffe71ce60906691fc869d55775a6f68fc0
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02984326402656734 | not recorded |
| call | passed | 0.011191288009285927 | not recorded |
| teardown | passed | 0.042679612059146166 | not recorded |

</details>

<a id="case-46"></a>

<details><summary>C46 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;precommit&#95;match&#95;equal</summary>

- selftest: false; roles: —; scenario tags: S-PRECOMMIT-MATCH-EQUAL
- declared_native_seed: 606294; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualStoreQueue; source: /home/piyan/XS/workspace/output/task-000038/workspace/ut&#95;project/dut/VirtualStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 570525f1e14acef6f08cc5873d29b6ffe71ce60906691fc869d55775a6f68fc0
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.029673906974494457 | not recorded |
| call | passed | 0.00860097911208868 | not recorded |
| teardown | passed | 0.04418854112736881 | not recorded |

</details>

<a id="case-47"></a>

<details><summary>C47 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;precommit&#95;match&#95;mismatch</summary>

- selftest: false; roles: —; scenario tags: S-PRECOMMIT-MATCH-MISMATCH
- declared_native_seed: 606294; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualStoreQueue; source: /home/piyan/XS/workspace/output/task-000038/workspace/ut&#95;project/dut/VirtualStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 570525f1e14acef6f08cc5873d29b6ffe71ce60906691fc869d55775a6f68fc0
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03068740083836019 | not recorded |
| call | passed | 0.03144567203707993 | not recorded |
| teardown | passed | 0.04914658097550273 | not recorded |

</details>

<a id="case-48"></a>

<details><summary>C48 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;precommit&#95;state&#95;head&#95;no&#95;retire</summary>

- selftest: false; roles: —; scenario tags: S-PRECOMMIT-STATE-HEAD-NO-RETIRE
- declared_native_seed: 606294; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualStoreQueue; source: /home/piyan/XS/workspace/output/task-000038/workspace/ut&#95;project/dut/VirtualStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 570525f1e14acef6f08cc5873d29b6ffe71ce60906691fc869d55775a6f68fc0
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.034054725896567106 | not recorded |
| call | passed | 0.012064973823726177 | not recorded |
| teardown | passed | 0.05601438391022384 | not recorded |

</details>

<a id="case-49"></a>

<details><summary>C49 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;retire&#95;advance&#95;wrap</summary>

- selftest: false; roles: —; scenario tags: S-RETIRE-ADVANCE-WRAP
- declared_native_seed: 606294; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualStoreQueue; source: /home/piyan/XS/workspace/output/task-000038/workspace/ut&#95;project/dut/VirtualStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 570525f1e14acef6f08cc5873d29b6ffe71ce60906691fc869d55775a6f68fc0
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02951409900560975 | not recorded |
| call | passed | 0.07880674698390067 | not recorded |
| teardown | passed | 0.044948498951271176 | not recorded |

</details>

<a id="case-50"></a>

<details><summary>C50 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;retire&#95;prefix&#95;full8</summary>

- selftest: false; roles: —; scenario tags: S-RETIRE-PREFIX-FULL8
- declared_native_seed: 606294; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualStoreQueue; source: /home/piyan/XS/workspace/output/task-000038/workspace/ut&#95;project/dut/VirtualStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 570525f1e14acef6f08cc5873d29b6ffe71ce60906691fc869d55775a6f68fc0
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02967749210074544 | not recorded |
| call | passed | 0.01059869909659028 | not recorded |
| teardown | passed | 0.043160725850611925 | not recorded |

</details>

<a id="case-51"></a>

<details><summary>C51 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;retire&#95;prefix&#95;partial</summary>

- selftest: false; roles: —; scenario tags: S-RETIRE-PREFIX-PARTIAL
- declared_native_seed: 606294; effective native seed: not proved by receipt.
- Native DUT: class: DUTVirtualStoreQueue; source: /home/piyan/XS/workspace/output/task-000038/workspace/ut&#95;project/dut/VirtualStoreQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 570525f1e14acef6f08cc5873d29b6ffe71ce60906691fc869d55775a6f68fc0
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.035949433920904994 | not recorded |
| call | passed | 0.028828698908910155 | not recorded |
| teardown | passed | 0.043406751938164234 | not recorded |

</details>

### Run provenance and original artifacts

- Recorded runtime: python: /home/piyan/.venvs/ucagent/bin/python; toffee&#95;module: /home/piyan/.venvs/ucagent/lib/python3.12/site-packages/toffee/&#95;&#95;init&#95;&#95;.py; toffee&#95;version: 2.4.1; xcomm&#95;version: 2.1.0
- Recorded selection: keyword: ; markers: ; targets: tests
- Recorded exit code: 0 (not a hardware verdict)
- Source-map identity: files: 49; sha256: 3ed0ccd826eeb905681ae7f5a1d243ef8f029f6b5d31a267abeba40de48e0af0
- Receipt signature: ee8c093fb3c96744e5d1141853411fd71c0093bf957e88368b6693886acf3e87

The receipt and manifest retain source hashes and build identities. Equal requested or declared seeds do not establish identical native stimulus across versions.

- [results/20261226T021020Z-50a8e746/cases.json](../results/20261226T021020Z-50a8e746/cases.json)
- [results/20261226T021020Z-50a8e746/junit.xml](../results/20261226T021020Z-50a8e746/junit.xml)
- [results/20261226T021020Z-50a8e746/manifest.json](../results/20261226T021020Z-50a8e746/manifest.json)
- [results/20261226T021020Z-50a8e746/receipt.json](../results/20261226T021020Z-50a8e746/receipt.json)
- [results/20261226T021020Z-50a8e746/stderr.log](../results/20261226T021020Z-50a8e746/stderr.log)
- [results/20261226T021020Z-50a8e746/stdout.log](../results/20261226T021020Z-50a8e746/stdout.log)

<!-- toffee-ut-summary:end -->
