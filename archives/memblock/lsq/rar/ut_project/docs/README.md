
# LoadQueueRAR 验证报告

## 本轮可交付结论

- 当前有效签名全量运行：results/20261225T180405Z-1afcac62（full_selection=true，requested seed=293140，build=ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234）。当前完整运行（含设施自检）没有失败节点，原始判定无 FAIL/ERROR/UNCERTAIN/SKIP；精确用例计数、功能候选与 selftest 分列、场景追溯、逐例阶段结果与覆盖指标以生成摘要块和 docs/delivery-summary.json 为准，本文不手写 PASS 计数或覆盖统计。
- 实际验收范围与已验证结果：覆盖 design 规格 12 条 requirements / 12 个 behavior_groups / 27 个 checkpoints 对应的 27 个 active 场景，映射到 tests/test_api_functional.py、tests/test_scenario_templates.py、tests/test_closure_scenarios.py、tests/test_native_coverage_closure.py 与 tests/test_random_scenarios.py（@pytest.mark.random 节点声明 seed=293140，receipt 声明的 native seed 与请求一致）。全部场景驱动真实 DUTLoadQueueRAR，由独立 LoadQueueRARModel 每拍比较公开输出 req_ready、lq_full、resp_valid、perf0、perf1 及 valid 拍 resp_nuke，并以 finish 结清所有已发射 query 的一拍响应义务（pending_responses=0）；设施自检覆盖事务 API、checker 正负对照与 don't-care、finish 义务负对照、同拍快照不可变及 bundle 合约。
- 覆盖是否要求/采集/复核：功能覆盖与原生覆盖均为本任务要求，且均已实际采集并复核——功能覆盖各正式组全部达到目标（covered=true、collection_complete、无非法命中）；原生 line/branch/toggle 均已采集，有效覆盖达到配置阈值，line_coverage 审阅对当前全量有效，剩余零点逐项有独立依据登记为 justified（详见 docs/reviews/LoadQueueRAR-stage-evidence.md 与生成摘要块表格）。覆盖命中只说明采到的情景与代码点被触及，不等于逐条行为已检查或硬件验收通过。
- 静态候选：S-RELEASE-STALE-1 已由同拍释放与最早复用对照反向排除（ruled-out，反证范围限于当前 FreeList 回收延迟下的残留 REG_i 路径）；S-RELEASE-WINDOW-1、S-CAM-LATENCY-1、S-RESET-PIPE-1 缺少权威合同，保持 unconfirmed，未改标 rtl。
- 无 CASE 的原因：当前签名完整运行（含设施自检）没有失败 nodeid，因此无 CASE/BUG 需要新建或绑定，docs/bugs 下仅保留 issue_template.md；未预建 reproduce.md / fix.md，旧轮记录（当前无）保留历史原义。

## 仍未达到或未证

- 交付状态 INCOMPLETE。12 条 requirements 的 basis 全部为 inferred/open（document_mode=derive：启动时无 confirmed 独立输入文档，inputs 为空且无适用 line_map 项）；验证侧独立 expected/oracle 均由源码与候选资料推导，不能构成独立正确性证明。
- 已知 gap 保持未确认、不写成 PASS：OPEN-1（退出模式未定）、OPEN-2（目标配置/版本确认）、OPEN-3（无 confirmed 独立需求/接口合同）、OPEN-4（release 窗口：当前 SV 一级 release2Cycle 与验证侧两级描述冲突）、OPEN-5（覆盖目标与排除范围）、OPEN-6（独立 oracle 边界）、OPEN-7（reset 清理范围/最小暖机拍数、CAM 写入延迟零延迟 vs 注释 2 拍）；OBS-1（validCount 未从 top 导出，只能由公开端口与独立账本间接推证）与 OBS-2（allocated/released/FreeList/CAM 内部状态不可直接观察，只能经正负 probe 与复用重初始化间接核对）；FreeList 回收延迟模型、同拍多原因优先级、撤销与当前新分配重叠优先级、RobPtr/LqPtr 类型定义与参数版本待设计 owner/用户确认。上述 gap 在 docs/spec/verification/LoadQueueRAR.md 的 behavior_matrix 与 docs/reviews 中逐项保留，未删减或降低目标。
- 三个 unconfirmed 静态候选（S-RELEASE-WINDOW-1、S-CAM-LATENCY-1、S-RESET-PIPE-1）仅记录当前闭包实测现象，未确认 RTL 缺陷，也不作为 ruled-out。

## 设施与构建状态

- 原生 DUT 构建 DUTLoadQueueRAR（build=ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234）与当前全量回执一致，所有执行用例匹配该构建；运行环境见 manifest/receipt 记录到的 Python 3.12（.venvs/ucagent）、toffee 2.4.1、xcomm 2.1.0；各用例波形采集于 results/20261225T180405Z-1afcac62/waveforms/main/。
- 验证设施自检（事务 API 与边界校验、env/checker 正负对照与 don't-care、finish 完成义务负对照、同拍快照与不可变、bundle 合约）在当前全量均无失败；功能与原生覆盖补缺用例及随机节点在真实 DUT 上运行，未发现需要修复的采样、比较或完成性设施错误。

## 下一步与关闭条件

- 需设计 owner / 用户提供权威独立资料或明确决定后才能关闭的项：OPEN-1/OPEN-2（验收模式与配置版本）；OPEN-3 及 12 条 requirements 的 confirmed 独立来源（未提供前交付保持 INCOMPLETE）；OPEN-4 release 窗口权威合同（裁定 RAR-RELEASE 与 S-RELEASE-WINDOW-1）；OPEN-5 覆盖目标与允许排除范围；OPEN-6 独立 oracle 边界；OPEN-7 reset 清理范围/暖机拍数与 CAM 写入延迟（裁定 RAR-RESET、RAR-HASH、S-CAM-LATENCY-1、S-RESET-PIPE-1）；OBS-1/OBS-2 观测手段或公开端口推证合同；FreeList 回收延迟、同拍优先级与 RobPtr/LqPtr 参数定义。
- 收到权威合同后：按变更影响重定独立 oracle/expected 与受影响场景、测试和覆盖定义，更新经核实的 requirements basis；必要时补充定向与随机覆盖；重新发布一次完整全量并复核功能覆盖、原生覆盖审阅（含任何新零点）、静态候选与交付汇总；原任务若要求硬件通过，届时仍需在确认范围内无未关闭失败并明确结论。当前不宣称 DUT 硬件验收通过。

## 测试记录位置

- 运行原件：results/20261225T180405Z-1afcac62/（cases.json、receipt.json、manifest.json、stdout.log、junit.xml、functional-coverage.json、native/ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234/coverage.dat、waveforms/）；覆盖报告见 results/20261225T180405Z-1afcac62/coverage.html。
- 分阶段复核与残余：docs/reviews/LoadQueueRAR-stage-evidence.md、docs/reviews/LoadQueueRAR-static-review.md、docs/reviews/LoadQueueRAR-handoff-inventory.md；机器汇总见 docs/delivery-summary.json（生成摘要块由 UTProject(action="summary") 维护）。

<!-- toffee-ut-summary:start -->

## ToffeeUT result

**Delivery status: INCOMPLETE**

- Run: [results/20261225T180405Z-1afcac62](../results/20261225T180405Z-1afcac62)
- Full selection: true; requested seed: 293140
- Full machine evidence: [delivery-summary.json](delivery-summary.json)

Counts are exact pytest nodeids. Non-selftest means functional-candidate selection, not proof of implementation or checking. Exit code 0 and coverage hits are not hardware PASS.

| Case population | Total | Raw outcomes |
|---|---:|---|
| all | 53 | PASS: 53 |
| functional | 45 | PASS: 45 |
| selftest | 8 | PASS: 8 |

### Scope and evidence gaps

- Unconfirmed requirements: RAR-RESET, RAR-ALLOC, RAR-NUKE, RAR-HASH, RAR-RELEASE, RAR-AGE, RAR-DRAIN, RAR-REVOKE, RAR-CAPACITY, RAR-RACE, RAR-IDLE, RAR-PERF
- Scope exclusions: static:S-RELEASE-WINDOW-1, static:S-CAM-LATENCY-1, static:S-RESET-PIPE-1
- Static candidates: id: S-RELEASE-STALE-1; source: LoadQueueRAR/LoadQueueRAR.sv; status: ruled-out, id: S-RELEASE-WINDOW-1; source: LoadQueueRAR/LoadQueueRAR.sv; status: unconfirmed, id: S-CAM-LATENCY-1; source: LoadQueueRAR/LqPAddrModule.sv; status: unconfirmed, id: S-RESET-PIPE-1; source: LoadQueueRAR/LoadQueueRAR.sv; status: unconfirmed

Functional coverage target met: true. Native coverage required: true; review state: complete.

| Native metric | Collection | Hit / found | Zero points | Raw | Effective | Justified | Optional gaps | Target |
|---|---|---:|---:|---:|---:|---:|---:|---|
| line | collected | 5793 / 5795 | 2 | 99.97% | 100.00% | 2 | 0 | 99% (met) |
| branch | collected | 428 / 430 | 2 | 99.53% | 100.00% | 2 | 0 | 99% (met) |
| toggle | collected | 7731 / 7788 | 57 | 99.27% | 100.00% | 57 | 0 | 90% (met) |

Coverage artifacts: [/home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/results/20261225T180405Z-1afcac62/functional-coverage.json](../results/20261225T180405Z-1afcac62/functional-coverage.json); [/home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/results/20261225T180405Z-1afcac62/coverage.html](../results/20261225T180405Z-1afcac62/coverage.html); [/home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/results/20261225T180405Z-1afcac62/native/ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234/coverage.dat](../results/20261225T180405Z-1afcac62/native/ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234/coverage.dat)

### Scenario-to-case traceability

Each row is a planned contract. Matches are non-selftest cases with a tagged, passed/failed call phase, not proof of native execution or field checking. Raw outcomes are not requirement verdicts; rows can share nodeids.

Maintained contracts: [design](spec/design/LoadQueueRAR.md); [verification](spec/verification/LoadQueueRAR.md); [manual reviews](reviews).

| Scenario | Requirement / basis | Source | Scope / reason | Call-phase cases | Raw outcomes |
|---|---|---|---|---|---|
| S-AGE-LQ | RAR-AGE / inferred | [LoadQueueRAR/LoadQueueRAR.scala&#35;L98-L99,L139,L192-L193,L231](../../LoadQueueRAR/LoadQueueRAR.scala#L98-L99%2CL139%2CL192-L193%2CL231) | active | [C32](#case-32), [C37](#case-37) | PASS: 2 |
| S-AGE-ROB | RAR-AGE / inferred | [LoadQueueRAR/LoadQueueRAR.scala&#35;L98-L99,L139,L192-L193,L231](../../LoadQueueRAR/LoadQueueRAR.scala#L98-L99%2CL139%2CL192-L193%2CL231) | active | [C13](#case-13), [C17](#case-17), [C32](#case-32) | PASS: 3 |
| S-ALLOC-NEED | RAR-ALLOC / inferred | [LoadQueueRAR/LoadQueueRAR.scala&#35;L137-L186](../../LoadQueueRAR/LoadQueueRAR.scala#L137-L186) | active | [C1](#case-1), [C32](#case-32) | PASS: 2 |
| S-ALLOC-READY | RAR-ALLOC / inferred | [LoadQueueRAR/LoadQueueRAR.scala&#35;L137-L186](../../LoadQueueRAR/LoadQueueRAR.scala#L137-L186) | active | [C32](#case-32), [C38](#case-38) | PASS: 2 |
| S-ALLOC-WRITE | RAR-ALLOC / inferred | [LoadQueueRAR/LoadQueueRAR.scala&#35;L137-L186](../../LoadQueueRAR/LoadQueueRAR.scala#L137-L186) | active | [C2](#case-2), [C26](#case-26), [C32](#case-32), [C51](#case-51) | PASS: 4 |
| S-CAP-LQFULL | RAR-CAPACITY / inferred | [LoadQueueRAR/LoadQueueRAR.scala&#35;L143-L155,L265-L267](../../LoadQueueRAR/LoadQueueRAR.scala#L143-L155%2CL265-L267) | active | [C29](#case-29), [C39](#case-39) | PASS: 2 |
| S-CAP-READY | RAR-CAPACITY / inferred | [LoadQueueRAR/LoadQueueRAR.scala&#35;L143-L155,L265-L267](../../LoadQueueRAR/LoadQueueRAR.scala#L143-L155%2CL265-L267) | active | [C27](#case-27), [C29](#case-29), [C40](#case-40) | PASS: 3 |
| S-DRAIN-LDWBP | RAR-DRAIN / inferred | [LoadQueueRAR/LoadQueueRAR.scala&#35;L191-L198](../../LoadQueueRAR/LoadQueueRAR.scala#L191-L198) | active | [C30](#case-30), [C41](#case-41) | PASS: 2 |
| S-DRAIN-REDIRECT | RAR-DRAIN / inferred | [LoadQueueRAR/LoadQueueRAR.scala&#35;L191-L198](../../LoadQueueRAR/LoadQueueRAR.scala#L191-L198) | active | [C30](#case-30), [C42](#case-42) | PASS: 2 |
| S-DRAIN-REUSE | RAR-DRAIN / inferred | [LoadQueueRAR/LoadQueueRAR.scala&#35;L191-L198](../../LoadQueueRAR/LoadQueueRAR.scala#L191-L198) | active | [C19](#case-19), [C30](#case-30), [C43](#case-43) | PASS: 3 |
| S-HASH-COLLISION | RAR-HASH / inferred | [LoadQueueRAR/LoadQueueRAR.scala&#35;L54-L84](../../LoadQueueRAR/LoadQueueRAR.scala#L54-L84) | active | [C3](#case-3), [C31](#case-31) | PASS: 2 |
| S-HASH-ENCODE | RAR-HASH / inferred | [LoadQueueRAR/LoadQueueRAR.scala&#35;L54-L84](../../LoadQueueRAR/LoadQueueRAR.scala#L54-L84) | active | [C4](#case-4), [C31](#case-31) | PASS: 2 |
| S-IDLE-HOLD | RAR-IDLE / inferred | [LoadQueueRAR/LoadQueueRAR.scala&#35;L226-L244,L270-L283](../../LoadQueueRAR/LoadQueueRAR.scala#L226-L244%2CL270-L283) | active | [C5](#case-5), [C34](#case-34) | PASS: 2 |
| S-IDLE-WARMUP | RAR-IDLE / inferred | [LoadQueueRAR/LoadQueueRAR.scala&#35;L226-L244,L270-L283](../../LoadQueueRAR/LoadQueueRAR.scala#L226-L244%2CL270-L283) | active | [C44](#case-44) | PASS: 1 |
| S-NUKE-DC | RAR-NUKE / inferred | [LoadQueueRAR/LoadQueueRAR.scala&#35;L220-L244](../../LoadQueueRAR/LoadQueueRAR.scala#L220-L244) | active | [C6](#case-6) | PASS: 1 |
| S-NUKE-MATCH | RAR-NUKE / inferred | [LoadQueueRAR/LoadQueueRAR.scala&#35;L220-L244](../../LoadQueueRAR/LoadQueueRAR.scala#L220-L244) | active | [C7](#case-7), [C31](#case-31) | PASS: 2 |
| S-NUKE-RESP | RAR-NUKE / inferred | [LoadQueueRAR/LoadQueueRAR.scala&#35;L220-L244](../../LoadQueueRAR/LoadQueueRAR.scala#L220-L244) | active | [C12](#case-12), [C33](#case-33) | PASS: 2 |
| S-PERF-0 | RAR-PERF / inferred | [LoadQueueRAR/LoadQueueRAR.scala&#35;L270-L283](../../LoadQueueRAR/LoadQueueRAR.scala#L270-L283) | active | [C8](#case-8), [C33](#case-33) | PASS: 2 |
| S-PERF-1 | RAR-PERF / inferred | [LoadQueueRAR/LoadQueueRAR.scala&#35;L270-L283](../../LoadQueueRAR/LoadQueueRAR.scala#L270-L283) | active | [C9](#case-9), [C18](#case-18), [C33](#case-33) | PASS: 3 |
| S-RACE-REUSE | RAR-RACE / inferred | [LoadQueueRAR/LoadQueueRAR.scala&#35;L158-L186,L191-L218,L226-L259](../../LoadQueueRAR/LoadQueueRAR.scala#L158-L186%2CL191-L218%2CL226-L259) | active | [C36](#case-36), [C45](#case-45), [C52](#case-52) | PASS: 3 |
| S-RACE-SAMECYCLE | RAR-RACE / inferred | [LoadQueueRAR/LoadQueueRAR.scala&#35;L158-L186,L191-L218,L226-L259](../../LoadQueueRAR/LoadQueueRAR.scala#L158-L186%2CL191-L218%2CL226-L259) | active | [C36](#case-36), [C46](#case-46) | PASS: 2 |
| S-RELEASE-EXISTING | RAR-RELEASE / open | [LoadQueueRAR/LoadQueueRAR.scala&#35;L126-L131,L174-L180,L249-L259](../../LoadQueueRAR/LoadQueueRAR.scala#L126-L131%2CL174-L180%2CL249-L259) | active | [C10](#case-10), [C19](#case-19), [C28](#case-28), [C35](#case-35) | PASS: 4 |
| S-RELEASE-INIT | RAR-RELEASE / open | [LoadQueueRAR/LoadQueueRAR.scala&#35;L126-L131,L174-L180,L249-L259](../../LoadQueueRAR/LoadQueueRAR.scala#L126-L131%2CL174-L180%2CL249-L259) | active | [C47](#case-47) | PASS: 1 |
| S-RESET-POOL | RAR-RESET / open | [LoadQueueRAR/LoadQueueRAR.sv&#35;L4586-L4783](../../LoadQueueRAR/LoadQueueRAR.sv#L4586-L4783) | active | [C11](#case-11), [C34](#case-34) | PASS: 2 |
| S-RESET-WARMUP | RAR-RESET / open | [LoadQueueRAR/LoadQueueRAR.sv&#35;L4586-L4783](../../LoadQueueRAR/LoadQueueRAR.sv#L4586-L4783) | active | [C48](#case-48), [C53](#case-53) | PASS: 2 |
| S-REVOKE-HIST | RAR-REVOKE / inferred | [LoadQueueRAR/LoadQueueRAR.scala&#35;L200-L218](../../LoadQueueRAR/LoadQueueRAR.scala#L200-L218) | active | [C20](#case-20), [C30](#case-30), [C49](#case-49) | PASS: 3 |
| S-REVOKE-NOOP | RAR-REVOKE / inferred | [LoadQueueRAR/LoadQueueRAR.scala&#35;L200-L218](../../LoadQueueRAR/LoadQueueRAR.scala#L200-L218) | active | [C20](#case-20), [C30](#case-30), [C50](#case-50) | PASS: 3 |

### Bug / issue records

Failed case count: 0. Current-run issue record count: 0. Independent root-cause count: not established. Each current failure needs its own CASE report.

### Detailed cases

Look up the exact nodeid in [cases.json](../results/20261225T180405Z-1afcac62/cases.json) for full phase fields, capture text and truncation counts. Scenario tags refer to the planned contracts above. Implementation status, accepted stimulus, actual comparisons and per-UID completion are not established by this run receipt. Captured messages are not parsed into comparisons, completion or effective seed evidence. Waveform links do not prove analysis or continued file availability.

<a id="case-1"></a>

<details><summary>C1 · PASS · tests/test&#95;api&#95;functional.py::test&#95;alloc&#95;need&#95;enqueue&#95;and&#95;redirect&#95;cancel&#95;rules</summary>

- selftest: false; roles: api; scenario tags: S-ALLOC-NEED
- declared_native_seed: 293140; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py; matching build IDs: ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234
- Waveform: [results/20261225T180405Z-1afcac62/waveforms/main/dut-1.fst](../results/20261225T180405Z-1afcac62/waveforms/main/dut-1.fst); DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.038167282938957214 | not recorded |
| call | passed | 0.024936495115980506 | not recorded |
| teardown | passed | 0.057988741900771856 | not recorded |

</details>

<a id="case-2"></a>

<details><summary>C2 · PASS · tests/test&#95;api&#95;functional.py::test&#95;alloc&#95;write&#95;is&#95;visible&#95;to&#95;positive&#95;and&#95;negative&#95;probes</summary>

- selftest: false; roles: api; scenario tags: S-ALLOC-WRITE
- declared_native_seed: 293140; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py; matching build IDs: ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234
- Waveform: [results/20261225T180405Z-1afcac62/waveforms/main/dut-2.fst](../results/20261225T180405Z-1afcac62/waveforms/main/dut-2.fst); DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03895513014867902 | not recorded |
| call | passed | 0.025580632966011763 | not recorded |
| teardown | passed | 0.05720506585203111 | not recorded |

</details>

<a id="case-3"></a>

<details><summary>C3 · PASS · tests/test&#95;api&#95;functional.py::test&#95;hash&#95;collision&#95;matches&#95;conservatively&#95;while&#95;other&#95;hash&#95;does&#95;not</summary>

- selftest: false; roles: api; scenario tags: S-HASH-COLLISION
- declared_native_seed: 293140; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py; matching build IDs: ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234
- Waveform: [results/20261225T180405Z-1afcac62/waveforms/main/dut-7.fst](../results/20261225T180405Z-1afcac62/waveforms/main/dut-7.fst); DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.038298894884064794 | not recorded |
| call | passed | 0.024752798955887556 | not recorded |
| teardown | passed | 0.05732384789735079 | not recorded |

</details>

<a id="case-4"></a>

<details><summary>C4 · PASS · tests/test&#95;api&#95;functional.py::test&#95;hash&#95;encode&#95;ignores&#95;low&#95;offset&#95;and&#95;folds&#95;high&#95;bits</summary>

- selftest: false; roles: api; scenario tags: S-HASH-ENCODE
- declared_native_seed: 293140; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py; matching build IDs: ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234
- Waveform: [results/20261225T180405Z-1afcac62/waveforms/main/dut-6.fst](../results/20261225T180405Z-1afcac62/waveforms/main/dut-6.fst); DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03828570409677923 | not recorded |
| call | passed | 0.03240089910104871 | not recorded |
| teardown | passed | 0.05688068503513932 | not recorded |

</details>

<a id="case-5"></a>

<details><summary>C5 · PASS · tests/test&#95;api&#95;functional.py::test&#95;idle&#95;cycles&#95;hold&#95;records&#95;and&#95;return&#95;pipeline&#95;outputs&#95;to&#95;zero</summary>

- selftest: false; roles: api; scenario tags: S-IDLE-HOLD
- declared_native_seed: 293140; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py; matching build IDs: ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234
- Waveform: [results/20261225T180405Z-1afcac62/waveforms/main/dut-10.fst](../results/20261225T180405Z-1afcac62/waveforms/main/dut-10.fst); DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03952016797848046 | not recorded |
| call | passed | 0.02783741010352969 | not recorded |
| teardown | passed | 0.057259207824245095 | not recorded |

</details>

<a id="case-6"></a>

<details><summary>C6 · PASS · tests/test&#95;api&#95;functional.py::test&#95;invalid&#95;response&#95;payload&#95;is&#95;dont&#95;care&#95;between&#95;valid&#95;pulses</summary>

- selftest: false; roles: api; scenario tags: S-NUKE-DC
- declared_native_seed: 293140; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py; matching build IDs: ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234
- Waveform: [results/20261225T180405Z-1afcac62/waveforms/main/dut-5.fst](../results/20261225T180405Z-1afcac62/waveforms/main/dut-5.fst); DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03791252989321947 | not recorded |
| call | passed | 0.02575606992468238 | not recorded |
| teardown | passed | 0.058519215788692236 | not recorded |

</details>

<a id="case-7"></a>

<details><summary>C7 · PASS · tests/test&#95;api&#95;functional.py::test&#95;nuke&#95;match&#95;requires&#95;hash&#95;age&#95;and&#95;released</summary>

- selftest: false; roles: api; scenario tags: S-NUKE-MATCH
- declared_native_seed: 293140; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py; matching build IDs: ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234
- Waveform: [results/20261225T180405Z-1afcac62/waveforms/main/dut-4.fst](../results/20261225T180405Z-1afcac62/waveforms/main/dut-4.fst); DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03796475403942168 | not recorded |
| call | passed | 0.03829235886223614 | not recorded |
| teardown | passed | 0.05599013599567115 | not recorded |

</details>

<a id="case-8"></a>

<details><summary>C8 · PASS · tests/test&#95;api&#95;functional.py::test&#95;perf0&#95;reports&#95;fire&#95;count&#95;two&#95;registers&#95;later&#95;with&#95;high&#95;bits&#95;zero</summary>

- selftest: false; roles: api; scenario tags: S-PERF-0
- declared_native_seed: 293140; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py; matching build IDs: ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234
- Waveform: [results/20261225T180405Z-1afcac62/waveforms/main/dut-11.fst](../results/20261225T180405Z-1afcac62/waveforms/main/dut-11.fst); DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03818962397053838 | not recorded |
| call | passed | 0.024679369060322642 | not recorded |
| teardown | passed | 0.05723257199861109 | not recorded |

</details>

<a id="case-9"></a>

<details><summary>C9 · PASS · tests/test&#95;api&#95;functional.py::test&#95;perf1&#95;reports&#95;valid&#95;nuke&#95;count&#95;two&#95;registers&#95;later&#95;with&#95;high&#95;bits&#95;zero</summary>

- selftest: false; roles: api; scenario tags: S-PERF-1
- declared_native_seed: 293140; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py; matching build IDs: ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234
- Waveform: [results/20261225T180405Z-1afcac62/waveforms/main/dut-12.fst](../results/20261225T180405Z-1afcac62/waveforms/main/dut-12.fst); DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.04011574201285839 | not recorded |
| call | passed | 0.03453351208008826 | not recorded |
| teardown | passed | 0.07222283002920449 | not recorded |

</details>

<a id="case-10"></a>

<details><summary>C10 · PASS · tests/test&#95;api&#95;functional.py::test&#95;release&#95;marks&#95;existing&#95;record&#95;at&#95;second&#95;following&#95;cycle&#95;and&#95;sticks</summary>

- selftest: false; roles: api; scenario tags: S-RELEASE-EXISTING
- declared_native_seed: 293140; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py; matching build IDs: ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234
- Waveform: [results/20261225T180405Z-1afcac62/waveforms/main/dut-8.fst](../results/20261225T180405Z-1afcac62/waveforms/main/dut-8.fst); DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03803590196184814 | not recorded |
| call | passed | 0.03146770503371954 | not recorded |
| teardown | passed | 0.058352064806967974 | not recorded |

</details>

<a id="case-11"></a>

<details><summary>C11 · PASS · tests/test&#95;api&#95;functional.py::test&#95;reset&#95;pool&#95;clears&#95;inflight&#95;records&#95;and&#95;rebuilds&#95;ledger</summary>

- selftest: false; roles: api; scenario tags: S-RESET-POOL
- declared_native_seed: 293140; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py; matching build IDs: ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234
- Waveform: [results/20261225T180405Z-1afcac62/waveforms/main/dut-0.fst](../results/20261225T180405Z-1afcac62/waveforms/main/dut-0.fst); DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.05571217485703528 | not recorded |
| call | passed | 0.04138565086759627 | not recorded |
| teardown | passed | 0.05750341899693012 | not recorded |

</details>

<a id="case-12"></a>

<details><summary>C12 · PASS · tests/test&#95;api&#95;functional.py::test&#95;response&#95;is&#95;exact&#95;one&#95;cycle&#95;pulse&#95;without&#95;ready&#95;or&#95;redirect&#95;gate</summary>

- selftest: false; roles: api; scenario tags: S-NUKE-RESP
- declared_native_seed: 293140; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py; matching build IDs: ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234
- Waveform: [results/20261225T180405Z-1afcac62/waveforms/main/dut-3.fst](../results/20261225T180405Z-1afcac62/waveforms/main/dut-3.fst); DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.038901155116036534 | not recorded |
| call | passed | 0.024384234100580215 | not recorded |
| teardown | passed | 0.06545931193977594 | not recorded |

</details>

<a id="case-13"></a>

<details><summary>C13 · PASS · tests/test&#95;api&#95;functional.py::test&#95;rob&#95;age&#95;requires&#95;strictly&#95;older&#95;query&#95;pointer</summary>

- selftest: false; roles: api; scenario tags: S-AGE-ROB
- declared_native_seed: 293140; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py; matching build IDs: ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234
- Waveform: [results/20261225T180405Z-1afcac62/waveforms/main/dut-9.fst](../results/20261225T180405Z-1afcac62/waveforms/main/dut-9.fst); DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03826763201504946 | not recorded |
| call | passed | 0.02831002906896174 | not recorded |
| teardown | passed | 0.057786475867033005 | not recorded |

</details>

<a id="case-14"></a>

<details><summary>C14 · PASS · tests/test&#95;api&#95;interface&#95;selftest.py::test&#95;response&#95;window&#95;is&#95;read&#95;at&#95;contract&#95;cycle&#95;not&#95;polled</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 293140; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py; matching build IDs: ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.05187483294866979 | not recorded |
| call | passed | 0.028193595120683312 | not recorded |
| teardown | passed | 0.07443307805806398 | not recorded |

</details>

<a id="case-15"></a>

<details><summary>C15 · PASS · tests/test&#95;api&#95;interface&#95;selftest.py::test&#95;transaction&#95;api&#95;emission&#95;acceptance&#95;response&#95;and&#95;finish</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 293140; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py; matching build IDs: ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.045677902875468135 | not recorded |
| call | passed | 0.037326236022636294 | not recorded |
| teardown | passed | 0.0699096389580518 | not recorded |

</details>

<a id="case-16"></a>

<details><summary>C16 · PASS · tests/test&#95;api&#95;interface&#95;selftest.py::test&#95;transaction&#95;field&#95;validation&#95;rejects&#95;missing&#95;and&#95;unknown&#95;fields</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0002869369927793741 | not recorded |
| call | passed | 0.00046760914847254753 | not recorded |
| teardown | passed | 0.00037612998858094215 | not recorded |

</details>

<a id="case-17"></a>

<details><summary>C17 · PASS · tests/test&#95;closure&#95;scenarios.py::test&#95;age&#95;rob&#95;wrap&#95;flag&#95;and&#95;former&#95;latter&#95;boundaries</summary>

- selftest: false; roles: api; scenario tags: S-AGE-ROB
- declared_native_seed: 293140; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py; matching build IDs: ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234
- Waveform: [results/20261225T180405Z-1afcac62/waveforms/main/dut-13.fst](../results/20261225T180405Z-1afcac62/waveforms/main/dut-13.fst); DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.05182227795012295 | not recorded |
| call | passed | 0.046582061098888516 | not recorded |
| teardown | passed | 0.7913249658886343 | not recorded |

</details>

<a id="case-18"></a>

<details><summary>C18 · PASS · tests/test&#95;closure&#95;scenarios.py::test&#95;perf1&#95;multi&#95;lane&#95;and&#95;consecutive&#95;nuke&#95;counts</summary>

- selftest: false; roles: api; scenario tags: S-PERF-1
- declared_native_seed: 293140; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py; matching build IDs: ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234
- Waveform: [results/20261225T180405Z-1afcac62/waveforms/main/dut-14.fst](../results/20261225T180405Z-1afcac62/waveforms/main/dut-14.fst); DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.038305659079924226 | not recorded |
| call | passed | 0.042242104886099696 | not recorded |
| teardown | passed | 0.05709952604956925 | not recorded |

</details>

<a id="case-19"></a>

<details><summary>C19 · PASS · tests/test&#95;closure&#95;scenarios.py::test&#95;reuse&#95;released&#95;slots&#95;positive&#95;and&#95;overwrite&#95;control</summary>

- selftest: false; roles: api; scenario tags: S-DRAIN-REUSE, S-RELEASE-EXISTING
- declared_native_seed: 293140; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py; matching build IDs: ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234
- Waveform: [results/20261225T180405Z-1afcac62/waveforms/main/dut-15.fst](../results/20261225T180405Z-1afcac62/waveforms/main/dut-15.fst); DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03811360499821603 | not recorded |
| call | passed | 0.08408317295834422 | not recorded |
| teardown | passed | 0.05775787984021008 | not recorded |

</details>

<a id="case-20"></a>

<details><summary>C20 · PASS · tests/test&#95;closure&#95;scenarios.py::test&#95;revoke&#95;duplicate&#95;noop&#95;and&#95;capacity&#95;recovery</summary>

- selftest: false; roles: api; scenario tags: S-REVOKE-HIST, S-REVOKE-NOOP
- declared_native_seed: 293140; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py; matching build IDs: ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234
- Waveform: [results/20261225T180405Z-1afcac62/waveforms/main/dut-16.fst](../results/20261225T180405Z-1afcac62/waveforms/main/dut-16.fst); DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.038162310142070055 | not recorded |
| call | passed | 0.0974011360667646 | not recorded |
| teardown | passed | 0.07427931879647076 | not recorded |

</details>

<a id="case-21"></a>

<details><summary>C21 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;bundle&#95;contract&#95;and&#95;ownership&#95;controls</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 293140; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py; matching build IDs: ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.04214244894683361 | not recorded |
| call | passed | 0.002174766967073083 | not recorded |
| teardown | passed | 0.07082411111332476 | not recorded |

</details>

<a id="case-22"></a>

<details><summary>C22 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;negative&#95;controls&#95;and&#95;dont&#95;care</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 293140; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py; matching build IDs: ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.04465787601657212 | not recorded |
| call | passed | 0.0011255329009145498 | not recorded |
| teardown | passed | 0.0704996450804174 | not recorded |

</details>

<a id="case-23"></a>

<details><summary>C23 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;reset&#95;query&#95;response&#95;and&#95;nuke&#95;flow</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 293140; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py; matching build IDs: ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.04489493393339217 | not recorded |
| call | passed | 0.02666759118437767 | not recorded |
| teardown | passed | 0.07031789515167475 | not recorded |

</details>

<a id="case-24"></a>

<details><summary>C24 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;finish&#95;obligation&#95;negative&#95;control</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 293140; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py; matching build IDs: ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.045413126004859805 | not recorded |
| call | passed | 0.020968809025362134 | not recorded |
| teardown | passed | 0.0706162741407752 | not recorded |

</details>

<a id="case-25"></a>

<details><summary>C25 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;same&#95;cycle&#95;snapshot&#95;and&#95;immutability</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 293140; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py; matching build IDs: ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.04503280413337052 | not recorded |
| call | passed | 0.01809416781179607 | not recorded |
| teardown | passed | 0.05883297300897539 | not recorded |

</details>

<a id="case-26"></a>

<details><summary>C26 · PASS · tests/test&#95;native&#95;coverage&#95;closure.py::test&#95;native&#95;coverage&#95;all&#95;slot&#95;lane&#95;write&#95;and&#95;payload&#95;toggle&#95;sweep</summary>

- selftest: false; roles: api; scenario tags: S-ALLOC-WRITE
- declared_native_seed: 293140; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py; matching build IDs: ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234
- Waveform: [results/20261225T180405Z-1afcac62/waveforms/main/dut-17.fst](../results/20261225T180405Z-1afcac62/waveforms/main/dut-17.fst); DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0403473989572376 | not recorded |
| call | passed | 0.8703251800034195 | not recorded |
| teardown | passed | 0.06039432599209249 | not recorded |

</details>

<a id="case-27"></a>

<details><summary>C27 · PASS · tests/test&#95;native&#95;coverage&#95;closure.py::test&#95;native&#95;coverage&#95;free&#95;list&#95;refill&#95;request&#95;tail&#95;sweep</summary>

- selftest: false; roles: api; scenario tags: S-CAP-READY
- declared_native_seed: 293140; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py; matching build IDs: ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234
- Waveform: [results/20261225T180405Z-1afcac62/waveforms/main/dut-19.fst](../results/20261225T180405Z-1afcac62/waveforms/main/dut-19.fst); DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.038421849021688104 | not recorded |
| call | passed | 0.03710652911104262 | not recorded |
| teardown | passed | 0.05698938900604844 | not recorded |

</details>

<a id="case-28"></a>

<details><summary>C28 · PASS · tests/test&#95;native&#95;coverage&#95;closure.py::test&#95;native&#95;coverage&#95;release&#95;and&#95;probe&#95;mask&#95;sweep</summary>

- selftest: false; roles: api; scenario tags: S-RELEASE-EXISTING
- declared_native_seed: 293140; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py; matching build IDs: ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234
- Waveform: [results/20261225T180405Z-1afcac62/waveforms/main/dut-18.fst](../results/20261225T180405Z-1afcac62/waveforms/main/dut-18.fst); DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03841670602560043 | not recorded |
| call | passed | 0.9257835920434445 | not recorded |
| teardown | passed | 0.058574358001351357 | not recorded |

</details>

<a id="case-29"></a>

<details><summary>C29 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;capacity&#95;boundary&#95;and&#95;recycle</summary>

- selftest: false; roles: random; scenario tags: S-CAP-LQFULL, S-CAP-READY
- declared_native_seed: 293140; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py; matching build IDs: ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234
- Waveform: [results/20261225T180405Z-1afcac62/waveforms/main/dut-25.fst](../results/20261225T180405Z-1afcac62/waveforms/main/dut-25.fst); DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.039152823854237795 | not recorded |
| call | passed | 0.12258868501521647 | not recorded |
| teardown | passed | 0.05841281311586499 | not recorded |

</details>

<a id="case-30"></a>

<details><summary>C30 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;drain&#95;redirect&#95;reuse&#95;revoke</summary>

- selftest: false; roles: random; scenario tags: S-DRAIN-LDWBP, S-DRAIN-REDIRECT, S-DRAIN-REUSE, S-REVOKE-HIST, S-REVOKE-NOOP
- declared_native_seed: 293140; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py; matching build IDs: ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234
- Waveform: [results/20261225T180405Z-1afcac62/waveforms/main/dut-24.fst](../results/20261225T180405Z-1afcac62/waveforms/main/dut-24.fst); DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03870520181953907 | not recorded |
| call | passed | 0.20525394496507943 | not recorded |
| teardown | passed | 0.7628109720535576 | not recorded |

</details>

<a id="case-31"></a>

<details><summary>C31 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;hash&#95;collision&#95;and&#95;nuke&#95;match</summary>

- selftest: false; roles: random; scenario tags: S-HASH-COLLISION, S-HASH-ENCODE, S-NUKE-MATCH
- declared_native_seed: 293140; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py; matching build IDs: ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234
- Waveform: [results/20261225T180405Z-1afcac62/waveforms/main/dut-22.fst](../results/20261225T180405Z-1afcac62/waveforms/main/dut-22.fst); DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.038849286967888474 | not recorded |
| call | passed | 0.38676785212010145 | not recorded |
| teardown | passed | 0.08142972900532186 | not recorded |

</details>

<a id="case-32"></a>

<details><summary>C32 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;multi&#95;lane&#95;alloc&#95;and&#95;pointer&#95;wrap</summary>

- selftest: false; roles: random; scenario tags: S-AGE-LQ, S-AGE-ROB, S-ALLOC-NEED, S-ALLOC-READY, S-ALLOC-WRITE
- declared_native_seed: 293140; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py; matching build IDs: ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234
- Waveform: [results/20261225T180405Z-1afcac62/waveforms/main/dut-21.fst](../results/20261225T180405Z-1afcac62/waveforms/main/dut-21.fst); DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.038446592167019844 | not recorded |
| call | passed | 0.08631390985101461 | not recorded |
| teardown | passed | 0.057497823843732476 | not recorded |

</details>

<a id="case-33"></a>

<details><summary>C33 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;perf&#95;events&#95;and&#95;response&#95;delay</summary>

- selftest: false; roles: random; scenario tags: S-NUKE-RESP, S-PERF-0, S-PERF-1
- declared_native_seed: 293140; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py; matching build IDs: ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234
- Waveform: [results/20261225T180405Z-1afcac62/waveforms/main/dut-27.fst](../results/20261225T180405Z-1afcac62/waveforms/main/dut-27.fst); DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03921891609206796 | not recorded |
| call | passed | 0.08215846517123282 | not recorded |
| teardown | passed | 0.05794077506288886 | not recorded |

</details>

<a id="case-34"></a>

<details><summary>C34 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;pool&#95;reset&#95;and&#95;idle&#95;hold</summary>

- selftest: false; roles: random; scenario tags: S-IDLE-HOLD, S-RESET-POOL
- declared_native_seed: 293140; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py; matching build IDs: ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234
- Waveform: [results/20261225T180405Z-1afcac62/waveforms/main/dut-20.fst](../results/20261225T180405Z-1afcac62/waveforms/main/dut-20.fst); DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.038608290953561664 | not recorded |
| call | passed | 0.07339156093075871 | not recorded |
| teardown | passed | 0.056675720028579235 | not recorded |

</details>

<a id="case-35"></a>

<details><summary>C35 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;release&#95;existing&#95;and&#95;probe&#95;timing</summary>

- selftest: false; roles: random; scenario tags: S-RELEASE-EXISTING
- declared_native_seed: 293140; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py; matching build IDs: ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234
- Waveform: [results/20261225T180405Z-1afcac62/waveforms/main/dut-23.fst](../results/20261225T180405Z-1afcac62/waveforms/main/dut-23.fst); DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.038563829846680164 | not recorded |
| call | passed | 0.2151589640416205 | not recorded |
| teardown | passed | 0.05744513589888811 | not recorded |

</details>

<a id="case-36"></a>

<details><summary>C36 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;same&#95;cycle&#95;race&#95;and&#95;reuse&#95;generation</summary>

- selftest: false; roles: random; scenario tags: S-RACE-REUSE, S-RACE-SAMECYCLE
- declared_native_seed: 293140; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py; matching build IDs: ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234
- Waveform: [results/20261225T180405Z-1afcac62/waveforms/main/dut-26.fst](../results/20261225T180405Z-1afcac62/waveforms/main/dut-26.fst); DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03863274306058884 | not recorded |
| call | passed | 0.12107923696748912 | not recorded |
| teardown | passed | 0.05906333401799202 | not recorded |

</details>

<a id="case-37"></a>

<details><summary>C37 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;age&#95;lq&#95;120&#95;entry&#95;wraparound&#95;need&#95;enqueue&#95;and&#95;release</summary>

- selftest: false; roles: api; scenario tags: S-AGE-LQ
- declared_native_seed: 293140; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py; matching build IDs: ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234
- Waveform: [results/20261225T180405Z-1afcac62/waveforms/main/dut-31.fst](../results/20261225T180405Z-1afcac62/waveforms/main/dut-31.fst); DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03903979598544538 | not recorded |
| call | passed | 0.07950096717104316 | not recorded |
| teardown | passed | 0.057875876082107425 | not recorded |

</details>

<a id="case-38"></a>

<details><summary>C38 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;alloc&#95;ready&#95;three&#95;lane&#95;compacted&#95;offsets&#95;at&#95;capacity&#95;boundary</summary>

- selftest: false; roles: api; scenario tags: S-ALLOC-READY
- declared_native_seed: 293140; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py; matching build IDs: ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234
- Waveform: [results/20261225T180405Z-1afcac62/waveforms/main/dut-29.fst](../results/20261225T180405Z-1afcac62/waveforms/main/dut-29.fst); DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03857195097953081 | not recorded |
| call | passed | 0.10589007893577218 | not recorded |
| teardown | passed | 0.05836343299597502 | not recorded |

</details>

<a id="case-39"></a>

<details><summary>C39 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;cap&#95;lqfull&#95;thresholds&#95;90&#95;91&#95;and&#95;ready&#95;separation</summary>

- selftest: false; roles: api; scenario tags: S-CAP-LQFULL
- declared_native_seed: 293140; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py; matching build IDs: ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234
- Waveform: [results/20261225T180405Z-1afcac62/waveforms/main/dut-37.fst](../results/20261225T180405Z-1afcac62/waveforms/main/dut-37.fst); DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.039353786036372185 | not recorded |
| call | passed | 0.11506341095082462 | not recorded |
| teardown | passed | 0.07327407505363226 | not recorded |

</details>

<a id="case-40"></a>

<details><summary>C40 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;cap&#95;ready&#95;near&#95;full&#95;recycle&#95;and&#95;offset&#95;boundaries</summary>

- selftest: false; roles: api; scenario tags: S-CAP-READY
- declared_native_seed: 293140; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py; matching build IDs: ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234
- Waveform: [results/20261225T180405Z-1afcac62/waveforms/main/dut-38.fst](../results/20261225T180405Z-1afcac62/waveforms/main/dut-38.fst); DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.04926916817203164 | not recorded |
| call | passed | 0.12956135300919414 | not recorded |
| teardown | passed | 0.0714492800179869 | not recorded |

</details>

<a id="case-41"></a>

<details><summary>C41 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;drain&#95;ldwbptr&#95;advances&#95;in&#95;same&#95;cycle&#95;as&#95;probe</summary>

- selftest: false; roles: api; scenario tags: S-DRAIN-LDWBP
- declared_native_seed: 293140; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py; matching build IDs: ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234
- Waveform: [results/20261225T180405Z-1afcac62/waveforms/main/dut-32.fst](../results/20261225T180405Z-1afcac62/waveforms/main/dut-32.fst); DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.038642029045149684 | not recorded |
| call | passed | 0.03851738199591637 | not recorded |
| teardown | passed | 0.05970614496618509 | not recorded |

</details>

<a id="case-42"></a>

<details><summary>C42 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;drain&#95;redirect&#95;hits&#95;inflight&#95;record&#95;and&#95;blocks&#95;same&#95;rob&#95;alloc</summary>

- selftest: false; roles: api; scenario tags: S-DRAIN-REDIRECT
- declared_native_seed: 293140; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py; matching build IDs: ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234
- Waveform: [results/20261225T180405Z-1afcac62/waveforms/main/dut-33.fst](../results/20261225T180405Z-1afcac62/waveforms/main/dut-33.fst); DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0391718631144613 | not recorded |
| call | passed | 0.03409924707375467 | not recorded |
| teardown | passed | 0.05782272107899189 | not recorded |

</details>

<a id="case-43"></a>

<details><summary>C43 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;drain&#95;reuse&#95;reinitializes&#95;slot&#95;and&#95;recovers&#95;capacity</summary>

- selftest: false; roles: api; scenario tags: S-DRAIN-REUSE
- declared_native_seed: 293140; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py; matching build IDs: ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234
- Waveform: [results/20261225T180405Z-1afcac62/waveforms/main/dut-34.fst](../results/20261225T180405Z-1afcac62/waveforms/main/dut-34.fst); DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03871989413164556 | not recorded |
| call | passed | 0.04890539706684649 | not recorded |
| teardown | passed | 0.06018036394380033 | not recorded |

</details>

<a id="case-44"></a>

<details><summary>C44 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;idle&#95;warmup&#95;pipeline&#95;zero&#95;candidate&#95;with&#95;open&#95;scope&#95;gap</summary>

- selftest: false; roles: api; scenario tags: S-IDLE-WARMUP
- declared_native_seed: 293140; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py; matching build IDs: ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234
- Waveform: [results/20261225T180405Z-1afcac62/waveforms/main/dut-41.fst](../results/20261225T180405Z-1afcac62/waveforms/main/dut-41.fst); DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.04005192196927965 | not recorded |
| call | passed | 0.02964042709209025 | not recorded |
| teardown | passed | 0.05898873694241047 | not recorded |

</details>

<a id="case-45"></a>

<details><summary>C45 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;race&#95;reuse&#95;generation&#95;init&#95;resists&#95;stale&#95;release&#95;pipeline</summary>

- selftest: false; roles: api; scenario tags: S-RACE-REUSE
- declared_native_seed: 293140; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py; matching build IDs: ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234
- Waveform: [results/20261225T180405Z-1afcac62/waveforms/main/dut-40.fst](../results/20261225T180405Z-1afcac62/waveforms/main/dut-40.fst); DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.05954525503329933 | not recorded |
| call | passed | 0.06448220508173108 | not recorded |
| teardown | passed | 0.8321287389844656 | not recorded |

</details>

<a id="case-46"></a>

<details><summary>C46 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;race&#95;samecycle&#95;old&#95;snapshot&#95;and&#95;multi&#95;cause&#95;release</summary>

- selftest: false; roles: api; scenario tags: S-RACE-SAMECYCLE
- declared_native_seed: 293140; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py; matching build IDs: ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234
- Waveform: [results/20261225T180405Z-1afcac62/waveforms/main/dut-39.fst](../results/20261225T180405Z-1afcac62/waveforms/main/dut-39.fst); DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.04884316585958004 | not recorded |
| call | passed | 0.06347875599749386 | not recorded |
| teardown | passed | 0.06623775814659894 | not recorded |

</details>

<a id="case-47"></a>

<details><summary>C47 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;release&#95;init&#95;window&#95;and&#95;nc&#95;datavalid&#95;initialization</summary>

- selftest: false; roles: api; scenario tags: S-RELEASE-INIT
- declared_native_seed: 293140; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py; matching build IDs: ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234
- Waveform: [results/20261225T180405Z-1afcac62/waveforms/main/dut-30.fst](../results/20261225T180405Z-1afcac62/waveforms/main/dut-30.fst); DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03903036192059517 | not recorded |
| call | passed | 0.1624929520767182 | not recorded |
| teardown | passed | 0.05829546297900379 | not recorded |

</details>

<a id="case-48"></a>

<details><summary>C48 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;reset&#95;warmup&#95;first&#95;query&#95;after&#95;idle&#95;warmup</summary>

- selftest: false; roles: api; scenario tags: S-RESET-WARMUP
- declared_native_seed: 293140; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py; matching build IDs: ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234
- Waveform: [results/20261225T180405Z-1afcac62/waveforms/main/dut-28.fst](../results/20261225T180405Z-1afcac62/waveforms/main/dut-28.fst); DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03846259694546461 | not recorded |
| call | passed | 0.02413025009445846 | not recorded |
| teardown | passed | 0.05771441082470119 | not recorded |

</details>

<a id="case-49"></a>

<details><summary>C49 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;revoke&#95;hist&#95;one&#95;and&#95;two&#95;cycle&#95;windows&#95;cancel&#95;accepted&#95;slot</summary>

- selftest: false; roles: api; scenario tags: S-REVOKE-HIST
- declared_native_seed: 293140; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py; matching build IDs: ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234
- Waveform: [results/20261225T180405Z-1afcac62/waveforms/main/dut-35.fst](../results/20261225T180405Z-1afcac62/waveforms/main/dut-35.fst); DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.04218586906790733 | not recorded |
| call | passed | 0.04481372097507119 | not recorded |
| teardown | passed | 0.07637688890099525 | not recorded |

</details>

<a id="case-50"></a>

<details><summary>C50 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;revoke&#95;noop&#95;no&#95;history&#95;recycled&#95;duplicate&#95;and&#95;overlap</summary>

- selftest: false; roles: api; scenario tags: S-REVOKE-NOOP
- declared_native_seed: 293140; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py; matching build IDs: ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234
- Waveform: [results/20261225T180405Z-1afcac62/waveforms/main/dut-36.fst](../results/20261225T180405Z-1afcac62/waveforms/main/dut-36.fst); DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.04017155314795673 | not recorded |
| call | passed | 0.06786017213016748 | not recorded |
| teardown | passed | 0.059466187143698335 | not recorded |

</details>

<a id="case-51"></a>

<details><summary>C51 · PASS · tests/test&#95;static&#95;candidates.py::test&#95;static&#95;cam&#95;latency&#95;query&#95;visible&#95;at&#95;n&#95;plus&#95;one&#95;and&#95;n&#95;plus&#95;two</summary>

- selftest: false; roles: api; scenario tags: S-ALLOC-WRITE
- declared_native_seed: 293140; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py; matching build IDs: ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234
- Waveform: [results/20261225T180405Z-1afcac62/waveforms/main/dut-43.fst](../results/20261225T180405Z-1afcac62/waveforms/main/dut-43.fst); DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.05459755705669522 | not recorded |
| call | passed | 0.027076489059254527 | not recorded |
| teardown | passed | 0.0691325890365988 | not recorded |

</details>

<a id="case-52"></a>

<details><summary>C52 · PASS · tests/test&#95;static&#95;candidates.py::test&#95;static&#95;release&#95;stale&#95;release&#95;hit&#95;same&#95;edge&#95;free&#95;and&#95;earliest&#95;reuse</summary>

- selftest: false; roles: api; scenario tags: S-RACE-REUSE
- declared_native_seed: 293140; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py; matching build IDs: ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234
- Waveform: [results/20261225T180405Z-1afcac62/waveforms/main/dut-42.fst](../results/20261225T180405Z-1afcac62/waveforms/main/dut-42.fst); DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.049610016867518425 | not recorded |
| call | passed | 0.17201413586735725 | not recorded |
| teardown | passed | 0.07258017407730222 | not recorded |

</details>

<a id="case-53"></a>

<details><summary>C53 · PASS · tests/test&#95;static&#95;candidates.py::test&#95;static&#95;reset&#95;pipe&#95;first&#95;query&#95;clean&#95;across&#95;warmup&#95;counts</summary>

- selftest: false; roles: api; scenario tags: S-RESET-WARMUP
- declared_native_seed: 293140; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py; matching build IDs: ea751d3ed2bed464c8c555b089831ea733ad42ea999ff792b324b2baac8b4234
- Waveform: [results/20261225T180405Z-1afcac62/waveforms/main/dut-44.fst](../results/20261225T180405Z-1afcac62/waveforms/main/dut-44.fst); DUT: class: DUTLoadQueueRAR; source: /home/piyan/XS/workspace/output/task-000031/workspace/ut&#95;project/dut/LoadQueueRAR/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.04387766378931701 | not recorded |
| call | passed | 0.19326289789751172 | not recorded |
| teardown | passed | 0.0656323959119618 | not recorded |

</details>

### Run provenance and original artifacts

- Recorded runtime: python: /home/piyan/.venvs/ucagent/bin/python; toffee&#95;module: /home/piyan/.venvs/ucagent/lib/python3.12/site-packages/toffee/&#95;&#95;init&#95;&#95;.py; toffee&#95;version: 2.4.1; xcomm&#95;version: 2.1.0
- Recorded selection: keyword: ; markers: ; targets: tests
- Recorded exit code: 0 (not a hardware verdict)
- Source-map identity: files: 56; sha256: f855bea6ef8271609ecbafd25be40f8dfc2b25ed13b1aa1f13fb518d0ee846fe
- Receipt signature: ed019da962b509197fa0e8a886b5ef64edb2b9f18d73739340f6cbd5dbc4a821

The receipt and manifest retain source hashes and build identities. Equal requested or declared seeds do not establish identical native stimulus across versions.

- [results/20261225T180405Z-1afcac62/cases.json](../results/20261225T180405Z-1afcac62/cases.json)
- [results/20261225T180405Z-1afcac62/junit.xml](../results/20261225T180405Z-1afcac62/junit.xml)
- [results/20261225T180405Z-1afcac62/manifest.json](../results/20261225T180405Z-1afcac62/manifest.json)
- [results/20261225T180405Z-1afcac62/receipt.json](../results/20261225T180405Z-1afcac62/receipt.json)
- [results/20261225T180405Z-1afcac62/stderr.log](../results/20261225T180405Z-1afcac62/stderr.log)
- [results/20261225T180405Z-1afcac62/stdout.log](../results/20261225T180405Z-1afcac62/stdout.log)

<!-- toffee-ut-summary:end -->
