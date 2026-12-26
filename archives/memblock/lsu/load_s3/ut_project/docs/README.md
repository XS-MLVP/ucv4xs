
# LoadUnitS3 Toffee UT 验证报告

## 当前结论与交付范围

本任务按用户要求完成 LoadUnitS3 的 Toffee UT 环境构建、仿真运行与功能正确性/覆盖验证，并采用**报告交付**：如实披露已验证范围、未证明范围与残余缺口，不宣称硬件全功能验收通过。当前有效完整运行为 `results/20261226T061304Z-9e57661a`（full_selection=true，requested seed=573863，build `7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4`），共 73 PASS / 0 FAIL，其中 functional 52、selftest 21。当前无失败节点，因此不创建 `docs/bugs/open` 或 `docs/bugs/closed` 下的 CASE 目录，也不预建 `reproduce.md`/`fix.md`；`docs/bugs/` 仅保留 `issue_template.md`。

## 实际验收范围与结果计数

- 环境与自检：`tests/test_api_selftest.py`、`tests/test_env_selftest.py`、`tests/test_fixture_wiring.py` 共 21 个 selftest 节点全部 PASS（设施/API/fixture 自检通过）；无失败用例，因此无缺陷 CASE 报告。
- 功能用例：52 个 functional 节点全部 PASS，包含 `tests/test_probe_api.py` 27 个 active 场景用例、`tests/test_random_scenarios.py` 22 个随机节点、`tests/test_line_coverage_trigger.py` 1 个覆盖补充用例、`tests/test_static_candidates.py` 2 个定向候选复核用例。
- 场景对账：33 个已声明场景 = 27 active（在当前全量均有 PASS 节点）+ 5 deferred + 1 out-of-domain。5 个 deferred 为 `S3-DOMAIN-ILLEGAL-DOMAIN`、`S3-LQ-MISSING-FIELDS`、`S3-REPLAY-MISSING-FIELDS`、`S3-FAULT-TRIGGER-CONFLICT`、`S3-SPECIAL-CONFLICT`，1 个 out-of-domain 为 `S3-OBS-STATIC`；这 6 项未形成 PASS。
- 随机策略：22 个 active 场景以 `@pytest.mark.random` 真实 DUT 节点覆盖并全部 PASS；5 个可穷举 active 场景与 6 个 deferred/out-of-domain 场景登记为 not-applicable 并写明理由（见 [阶段证据复核](reviews/LoadUnitS3-stage-evidence.md)）。
- 覆盖情况：功能覆盖目标已达成，`functional-coverage.json` 顶层 coverage=100%、covered=true，14 组全部 goal_met=true、collection_complete=true、has_illegal=false；原生覆盖已采集并完成零点复核：line 56/58（raw 96.55%，阈值 99%，2 个 justified，effective 100%）、branch 5/6（raw 83.33%，阈值 99%，1 个 justified，effective 100%）、toggle 4484/4486（raw 99.96%，阈值 90%，2 个 justified，effective 100%），5 个 justified 零点为 LoadUnitS3_top.sv:787-788 的 DPI finish 脚手架、LoadUnitS3.sv:750 初始化块空 else、lqWriteCauseOH_enc[7]/[12] 恒 0，无 gap，review state complete。

## 已知缺口与未证明范围

- 资料状态：`derive` 模式，`input_inventory.json` 记录 `documents={}`；16 条 requirement（R-DOMAIN-001、R-KILL-001、R-CANCEL-001、R-CONCAT-001、R-WB-001、R-RFW-001、R-LQ-001、R-LQ-002、R-REPLAY-001、R-REVOKE-001、R-ROLLBACK-001、R-EXCINFO-001、R-FAULT-001、R-REG-001、R-SPECIAL-001、R-OBS-001）全部为 inferred/open，无 confirmed 独立来源与设计 owner 签核。
- 观察限制 OBS-01..OBS-15 未关闭：提取接口无 pipeIn/pipeOut/lqWrite ready（OBS-01）、vldS3WakeUp.pdest 仅导出 [6:0] 且无 delay（OBS-02）、rollback.level 1 位编码未确认（OBS-03）、cause_7/12 恒 0 结构（OBS-04）、ldout/lqWrite/fastReplay/pipeOut/exceptionInfo/rollback 多个字段缺失（OBS-05..OBS-11）、Scala 断言/XSError 未保留（OBS-12）、unalignConcat 输入缺字段与身份检查（OBS-13）、pipeOutBits 无复位（OBS-14）、InstrType/LoadEntrance/LoadReplayCauses/ExceptionVec 编码映射推断（OBS-15）。
- 17 项资料/RTL 冲突未裁定（见 [设计规格 §5](spec/design/LoadUnitS3.md)）：含 s3Exception 的 trigger==1（`S3-FAULT-TRIGGER-CONFLICT`）、specialModeEligible 与 specialModeRequest（`S3-SPECIAL-CONFLICT`）、shouldWakeup/shouldWriteback 的 fault/ECC 门控、eccReplay 的 concat head exception 门控、lqWriteValid/fastReplayValid 的 ~exception/~eccReplay 门控、schedIndex 来源、pipeOutBits 寄存修正字段、rollback 异常屏蔽范围、exceptionInfo.vaNeedExt/isHyper 来源、handledByMSHR/mshr_id 条件、rep_info_last_beat 位、cause_5 注入、exceptionVec_5/19 合并、io_cancel isScalar 映射、revoke 有效门控、debugInfo 编码映射等。
- 静态候选：`docs/reviews/LoadUnitS3-static-review.md` 共 26 个候选（20 unconfirmed、4 out-of-domain、2 ruled-out），均列入 scope exclusions，当前无动态 FAIL，不能升级为 rtl 或 PASS；2 个 ruled-out 为 S-LQ-CAUSE-CONST-001 与 S-PIPEOUT-TAIL-001，4 个 out-of-domain 为 S-PDEST-WIDTH-001、S-ASSERT-REMOVED-001、S-OBS-FIELDS-001、S-READY-PORTS-001。
- 设施状态：当前全量 73/73 PASS（含 21 个 selftest），未发现验证设施错误或未归因失败；无失败节点故不建 CASE。历史轮次失败/定位记录保留在结果目录与复核记录中，不改写为当前结论。

## 下一步与关闭条件

- 请设计 owner 签核 LoadUnitS3 独立规格，逐项确认 [设计规格 §5](spec/design/LoadUnitS3.md) 的 17 项资料/RTL 冲突、OBS-01..OBS-15 观察缺口/合法输入域/编码映射，并将对应 inferred/open 要求升级为 confirmed。
- 取得独立依据后，为 5 个 deferred 场景与 1 个 out-of-domain 场景补齐合法判据或明确承接方，复核静态候选是否形成动态对照，并重审受影响覆盖零点。
- 若要求从报告交付升级为硬件全功能验收，需 owner 确认范围与退出条件并重新运行/验收；当前 `Delivery status: INCOMPLETE` 不因工作流完成而变为硬件通过。
- 证据原件：当前全量 [results/20261226T061304Z-9e57661a](../results/20261226T061304Z-9e57661a)、机器数据 [delivery-summary.json](delivery-summary.json)、设计与验证规格 [spec/design/LoadUnitS3.md](spec/design/LoadUnitS3.md)、[spec/verification/LoadUnitS3.md](spec/verification/LoadUnitS3.md)、静态审查 [reviews/LoadUnitS3-static-review.md](reviews/LoadUnitS3-static-review.md)、阶段复核 [reviews/LoadUnitS3-stage-evidence.md](reviews/LoadUnitS3-stage-evidence.md)。

<!-- toffee-ut-summary:start -->

## ToffeeUT result

**Delivery status: INCOMPLETE**

- Run: [results/20261226T061304Z-9e57661a](../results/20261226T061304Z-9e57661a)
- Full selection: true; requested seed: 573863
- Full machine evidence: [delivery-summary.json](delivery-summary.json)

Counts are exact pytest nodeids. Non-selftest means functional-candidate selection, not proof of implementation or checking. Exit code 0 and coverage hits are not hardware PASS.

| Case population | Total | Raw outcomes |
|---|---:|---|
| all | 73 | PASS: 73 |
| functional | 52 | PASS: 52 |
| selftest | 21 | PASS: 21 |

### Scope and evidence gaps

- Unconfirmed requirements: R-DOMAIN-001, R-KILL-001, R-CANCEL-001, R-CONCAT-001, R-WB-001, R-RFW-001, R-LQ-001, R-LQ-002, R-REPLAY-001, R-REVOKE-001, R-ROLLBACK-001, R-EXCINFO-001, R-FAULT-001, R-REG-001, R-SPECIAL-001, R-OBS-001
- Scope exclusions: S3-DOMAIN-ILLEGAL-DOMAIN, S3-LQ-MISSING-FIELDS, S3-REPLAY-MISSING-FIELDS, S3-FAULT-TRIGGER-CONFLICT, S3-SPECIAL-CONFLICT, S3-OBS-STATIC, static:S-TRIGGER-S3EXC-001, static:S-SPECIALMODE-001, static:S-FAULT-WAKEUP-WB-001, static:S-ECC-CONCAT-EXC-001, static:S-REPLAY-LQ-GATING-001, static:S-LQ-SCHEDINDEX-001, static:S-REG-BITS-S3-001, static:S-ROLLBACK-EXC-MASK-001, static:S-EXCINFO-TAIL-001, static:S-LQ-MSR-COND-001, static:S-LASTBEAT-IDX-001, static:S-LQ-CAUSE-ECC-001, static:S-FAULT-EXCVEC-001, static:S-REVOKE-VALID-001, static:S-CANCEL-ISSCALAR-001, static:S-KILL-REPLAY-LQ-001, static:S-KILL-WB-001, static:S-MATCHINV-LEVEL-001, static:S-DEBUGINFO-ENC-001, static:S-PIPEOUT-NORESET-001, static:S-PDEST-WIDTH-001, static:S-ASSERT-REMOVED-001, static:S-OBS-FIELDS-001, static:S-READY-PORTS-001
- Static candidates: id: S-TRIGGER-S3EXC-001; source: LoadUnitS3/LoadUnitS3.sv; status: unconfirmed, id: S-SPECIALMODE-001; source: LoadUnitS3/LoadUnitS3.sv; status: unconfirmed, id: S-FAULT-WAKEUP-WB-001; source: LoadUnitS3/LoadUnitS3.sv; status: unconfirmed, id: S-ECC-CONCAT-EXC-001; source: LoadUnitS3/LoadUnitS3.sv; status: unconfirmed, id: S-REPLAY-LQ-GATING-001; source: LoadUnitS3/LoadUnitS3.sv; status: unconfirmed, id: S-LQ-SCHEDINDEX-001; source: LoadUnitS3/LoadUnitS3.sv; status: unconfirmed, id: S-REG-BITS-S3-001; source: LoadUnitS3/LoadUnitS3.sv; status: unconfirmed, id: S-ROLLBACK-EXC-MASK-001; source: LoadUnitS3/LoadUnitS3.sv; status: unconfirmed, id: S-EXCINFO-TAIL-001; source: LoadUnitS3/LoadUnitS3.sv; status: unconfirmed, id: S-LQ-MSR-COND-001; source: LoadUnitS3/LoadUnitS3.sv; status: unconfirmed, id: S-LASTBEAT-IDX-001; source: LoadUnitS3/LoadUnitS3.sv; status: unconfirmed, id: S-LQ-CAUSE-ECC-001; source: LoadUnitS3/LoadUnitS3.sv; status: unconfirmed, id: S-FAULT-EXCVEC-001; source: LoadUnitS3/LoadUnitS3.sv; status: unconfirmed, id: S-REVOKE-VALID-001; source: LoadUnitS3/LoadUnitS3.sv; status: unconfirmed, id: S-CANCEL-ISSCALAR-001; source: LoadUnitS3/LoadUnitS3.sv; status: unconfirmed, id: S-KILL-REPLAY-LQ-001; source: LoadUnitS3/LoadUnitS3.sv; status: unconfirmed, id: S-KILL-WB-001; source: LoadUnitS3/LoadUnitS3.sv; status: unconfirmed, id: S-MATCHINV-LEVEL-001; source: LoadUnitS3/LoadUnitS3.sv; status: unconfirmed, id: S-DEBUGINFO-ENC-001; source: LoadUnitS3/LoadUnitS3.sv; status: unconfirmed, id: S-PIPEOUT-NORESET-001; source: LoadUnitS3/LoadUnitS3.sv; status: unconfirmed, id: S-PDEST-WIDTH-001; source: LoadUnitS3/LoadUnitS3.sv; status: out-of-domain, id: S-ASSERT-REMOVED-001; source: LoadUnitS3/LoadUnitS3.sv; status: out-of-domain, id: S-OBS-FIELDS-001; source: LoadUnitS3/LoadUnitS3.sv; status: out-of-domain, id: S-READY-PORTS-001; source: LoadUnitS3/LoadUnitS3.sv; status: out-of-domain, id: S-LQ-CAUSE-CONST-001; source: LoadUnitS3/LoadUnitS3.sv; status: ruled-out, id: S-PIPEOUT-TAIL-001; source: LoadUnitS3/LoadUnitS3.sv; status: ruled-out

Functional coverage target met: true. Native coverage required: true; review state: complete.

| Native metric | Collection | Hit / found | Zero points | Raw | Effective | Justified | Optional gaps | Target |
|---|---|---:|---:|---:|---:|---:|---:|---|
| line | collected | 56 / 58 | 2 | 96.55% | 100.00% | 2 | 0 | 99% (met) |
| branch | collected | 5 / 6 | 1 | 83.33% | 100.00% | 1 | 0 | 99% (met) |
| toggle | collected | 4484 / 4486 | 2 | 99.96% | 100.00% | 2 | 0 | 90% (met) |

Coverage artifacts: [/home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/results/20261226T061304Z-9e57661a/functional-coverage.json](../results/20261226T061304Z-9e57661a/functional-coverage.json); [/home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/results/20261226T061304Z-9e57661a/coverage.html](../results/20261226T061304Z-9e57661a/coverage.html); [/home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/results/20261226T061304Z-9e57661a/native/7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4/coverage.dat](../results/20261226T061304Z-9e57661a/native/7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4/coverage.dat)

### Scenario-to-case traceability

Each row is a planned contract. Matches are non-selftest cases with a tagged, passed/failed call phase, not proof of native execution or field checking. Raw outcomes are not requirement verdicts; rows can share nodeids.

Maintained contracts: [design](spec/design/LoadUnitS3.md); [verification](spec/verification/LoadUnitS3.md); [manual reviews](reviews).

| Scenario | Requirement / basis | Source | Scope / reason | Call-phase cases | Raw outcomes |
|---|---|---|---|---|---|
| S3-CANCEL-SIGNAL | R-CANCEL-001 / inferred | [LoadUnitS3/LoadUnitS3.sv](../../LoadUnitS3/LoadUnitS3.sv) | active | [C23](#case-23), [C50](#case-50) | PASS: 2 |
| S3-CANCEL-WRITEBACK | R-CANCEL-001 / inferred | [LoadUnitS3/LoadUnitS3.sv](../../LoadUnitS3/LoadUnitS3.sv) | active | [C24](#case-24) | PASS: 1 |
| S3-CONCAT-FIELDS | R-CONCAT-001 / inferred | [LoadUnitS3/LoadUnitS3.sv](../../LoadUnitS3/LoadUnitS3.sv) | active | [C25](#case-25), [C51](#case-51) | PASS: 2 |
| S3-CONCAT-PIPEOUT | R-CONCAT-001 / inferred | [LoadUnitS3/LoadUnitS3.sv](../../LoadUnitS3/LoadUnitS3.sv) | active | [C22](#case-22), [C26](#case-26), [C52](#case-52) | PASS: 3 |
| S3-DOMAIN-IFACE | R-DOMAIN-001 / inferred | [LoadUnitS3/LoadUnitS3.sv](../../LoadUnitS3/LoadUnitS3.sv) | active | [C27](#case-27), [C53](#case-53) | PASS: 2 |
| S3-DOMAIN-ILLEGAL-DOMAIN | R-DOMAIN-001 / inferred | [LoadUnitS3/LoadUnitS3.sv](../../LoadUnitS3/LoadUnitS3.sv) | deferred / 合法输入域与身份前提未确认（OBS-12/OBS-13/OBS-15）且 DUT 无相应错误输出；待设计 owner 签核后补测。 | No matching call-phase candidates recorded | — |
| S3-DOMAIN-RESET | R-DOMAIN-001 / inferred | [LoadUnitS3/LoadUnitS3.sv](../../LoadUnitS3/LoadUnitS3.sv) | active | [C28](#case-28) | PASS: 1 |
| S3-EXCINFO-FIELDS | R-EXCINFO-001 / inferred | [LoadUnitS3/LoadUnitS3.sv](../../LoadUnitS3/LoadUnitS3.sv) | active | [C29](#case-29), [C54](#case-54) | PASS: 2 |
| S3-EXCINFO-VALID | R-EXCINFO-001 / inferred | [LoadUnitS3/LoadUnitS3.sv](../../LoadUnitS3/LoadUnitS3.sv) | active | [C30](#case-30) | PASS: 1 |
| S3-FAULT-DCACHE | R-FAULT-001 / inferred | [LoadUnitS3/LoadUnitS3.sv](../../LoadUnitS3/LoadUnitS3.sv) | active | [C31](#case-31), [C55](#case-55), [C72](#case-72) | PASS: 3 |
| S3-FAULT-ECC | R-FAULT-001 / inferred | [LoadUnitS3/LoadUnitS3.sv](../../LoadUnitS3/LoadUnitS3.sv) | active | [C32](#case-32), [C56](#case-56) | PASS: 2 |
| S3-FAULT-TRIGGER-CONFLICT | R-FAULT-001 / inferred | [LoadUnitS3/LoadUnitS3.sv](../../LoadUnitS3/LoadUnitS3.sv) | deferred / 资料与 RTL 对 s3Exception 的 trigger==1 项冲突未确认（§5 第1项）；当前并列记录、不形成 PASS。 | No matching call-phase candidates recorded | — |
| S3-KILL-PAIR | R-KILL-001 / inferred | [LoadUnitS3/LoadUnitS3.sv](../../LoadUnitS3/LoadUnitS3.sv) | active | [C33](#case-33), [C57](#case-57) | PASS: 2 |
| S3-LQ-ADDR-SELECT | R-LQ-001 / inferred | [LoadUnitS3/LoadUnitS3.sv](../../LoadUnitS3/LoadUnitS3.sv) | active | [C34](#case-34), [C58](#case-58) | PASS: 2 |
| S3-LQ-CAUSE-PRIORITY | R-LQ-002 / inferred | [LoadUnitS3/LoadUnitS3.sv](../../LoadUnitS3/LoadUnitS3.sv) | active | [C35](#case-35), [C59](#case-59), [C73](#case-73) | PASS: 3 |
| S3-LQ-MISSING-FIELDS | R-LQ-001 / inferred | [LoadUnitS3/LoadUnitS3.sv](../../LoadUnitS3/LoadUnitS3.sv) | deferred / 观察端口缺失（OBS-07），无法在本层事务上观察或比较；需 owner/LQ 合同决定是否新增导出。 | No matching call-phase candidates recorded | — |
| S3-LQ-REPINFO | R-LQ-002 / inferred | [LoadUnitS3/LoadUnitS3.sv](../../LoadUnitS3/LoadUnitS3.sv) | active | [C36](#case-36), [C60](#case-60) | PASS: 2 |
| S3-LQ-UOP-HEAD | R-LQ-001 / inferred | [LoadUnitS3/LoadUnitS3.sv](../../LoadUnitS3/LoadUnitS3.sv) | active | [C37](#case-37), [C61](#case-61) | PASS: 2 |
| S3-LQ-VALID | R-LQ-001 / inferred | [LoadUnitS3/LoadUnitS3.sv](../../LoadUnitS3/LoadUnitS3.sv) | active | [C38](#case-38), [C62](#case-62) | PASS: 2 |
| S3-OBS-STATIC | R-OBS-001 / open | [LoadUnitS3/NewLoadUnit.scala](../../LoadUnitS3/NewLoadUnit.scala) | out-of-domain / 静态端口/源码对照不属于 DUT 硬件事务仿真（无动态观察端口），由设计规格 OBS-01..OBS-15 与设计 owner/消费者承接。 | No matching call-phase candidates recorded | — |
| S3-REG-BITS | R-REG-001 / inferred | [LoadUnitS3/LoadUnitS3.sv](../../LoadUnitS3/LoadUnitS3.sv) | active | [C39](#case-39), [C63](#case-63) | PASS: 2 |
| S3-REG-VALID | R-REG-001 / inferred | [LoadUnitS3/LoadUnitS3.sv](../../LoadUnitS3/LoadUnitS3.sv) | active | [C40](#case-40), [C64](#case-64) | PASS: 2 |
| S3-REPLAY-ACCEPT | R-REPLAY-001 / inferred | [LoadUnitS3/LoadUnitS3.sv](../../LoadUnitS3/LoadUnitS3.sv) | active | [C41](#case-41), [C65](#case-65) | PASS: 2 |
| S3-REPLAY-MISSING-FIELDS | R-REPLAY-001 / inferred | [LoadUnitS3/LoadUnitS3.sv](../../LoadUnitS3/LoadUnitS3.sv) | deferred / fastReplay 导出字段缺失（OBS-08）与 cause 清零不可观察；待 owner/S0 合同确认。 | No matching call-phase candidates recorded | — |
| S3-REPLAY-PAYLOAD | R-REPLAY-001 / inferred | [LoadUnitS3/LoadUnitS3.sv](../../LoadUnitS3/LoadUnitS3.sv) | active | [C42](#case-42), [C66](#case-66) | PASS: 2 |
| S3-REVOKE-ENCODE | R-REVOKE-001 / inferred | [LoadUnitS3/LoadUnitS3.sv](../../LoadUnitS3/LoadUnitS3.sv) | active | [C43](#case-43), [C67](#case-67) | PASS: 2 |
| S3-RFW-ENABLE | R-RFW-001 / inferred | [LoadUnitS3/LoadUnitS3.sv](../../LoadUnitS3/LoadUnitS3.sv) | active | [C44](#case-44) | PASS: 1 |
| S3-RFW-PDEST | R-RFW-001 / inferred | [LoadUnitS3/LoadUnitS3.sv](../../LoadUnitS3/LoadUnitS3.sv) | active | [C45](#case-45), [C68](#case-68) | PASS: 2 |
| S3-ROLLBACK-LEVEL-PAYLOAD | R-ROLLBACK-001 / inferred | [LoadUnitS3/LoadUnitS3.sv](../../LoadUnitS3/LoadUnitS3.sv) | active | [C46](#case-46), [C69](#case-69) | PASS: 2 |
| S3-ROLLBACK-TRIGGER | R-ROLLBACK-001 / inferred | [LoadUnitS3/LoadUnitS3.sv](../../LoadUnitS3/LoadUnitS3.sv) | active | [C47](#case-47), [C70](#case-70) | PASS: 2 |
| S3-SPECIAL-CONFLICT | R-SPECIAL-001 / open | [LoadUnitS3/design&#95;&#95;load-s3.md](../../LoadUnitS3/design__load-s3.md) | deferred / 资料 specialModeEligible 与 RTL specialModeRequest 字段/来源/条件冲突（§5 第5项），缺独立判据，owner 确认前不形成 PASS。 | No matching call-phase candidates recorded | — |
| S3-WB-ARM | R-WB-001 / inferred | [LoadUnitS3/LoadUnitS3.sv](../../LoadUnitS3/LoadUnitS3.sv) | active | [C48](#case-48), [C71](#case-71) | PASS: 2 |
| S3-WB-DEBUGINFO | R-WB-001 / inferred | [LoadUnitS3/LoadUnitS3.sv](../../LoadUnitS3/LoadUnitS3.sv) | active | [C49](#case-49) | PASS: 1 |

### Bug / issue records

Failed case count: 0. Current-run issue record count: 0. Independent root-cause count: not established. Each current failure needs its own CASE report.

### Detailed cases

Look up the exact nodeid in [cases.json](../results/20261226T061304Z-9e57661a/cases.json) for full phase fields, capture text and truncation counts. Scenario tags refer to the planned contracts above. Implementation status, accepted stimulus, actual comparisons and per-UID completion are not established by this run receipt. Captured messages are not parsed into comparisons, completion or effective seed evidence. Waveform links do not prove analysis or continued file availability.

<a id="case-1"></a>

<details><summary>C1 · PASS · tests/test&#95;api&#95;selftest.py::test&#95;api&#95;issue&#95;accept&#95;complete&#95;and&#95;submit&#95;semantics</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03301791986450553 | not recorded |
| call | passed | 0.041555445874109864 | not recorded |
| teardown | passed | 0.03240673989057541 | not recorded |

</details>

<a id="case-2"></a>

<details><summary>C2 · PASS · tests/test&#95;api&#95;selftest.py::test&#95;api&#95;minimal&#95;expectations&#95;are&#95;fixed&#95;independent&#95;and&#95;documented</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027877975022420287 | not recorded |
| call | passed | 0.0005727668758481741 | not recorded |
| teardown | passed | 0.029711073962971568 | not recorded |

</details>

<a id="case-3"></a>

<details><summary>C3 · PASS · tests/test&#95;api&#95;selftest.py::test&#95;api&#95;protocol&#95;rejections&#95;and&#95;unresolved&#95;finish</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.04346351092681289 | not recorded |
| call | passed | 0.0306941750459373 | not recorded |
| teardown | passed | 0.03101998195052147 | not recorded |

</details>

<a id="case-4"></a>

<details><summary>C4 · PASS · tests/test&#95;api&#95;selftest.py::test&#95;api&#95;request&#95;validation&#95;unknown&#95;missing&#95;domain&#95;and&#95;identity</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03646839200519025 | not recorded |
| call | passed | 0.00296312989667058 | not recorded |
| teardown | passed | 0.027929533971473575 | not recorded |

</details>

<a id="case-5"></a>

<details><summary>C5 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;async&#95;reset&#95;clears&#95;pipeout&#95;valid&#95;without&#95;clock&#95;edge</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03620367287658155 | not recorded |
| call | passed | 0.02995181712321937 | not recorded |
| teardown | passed | 0.040602694964036345 | not recorded |

</details>

<a id="case-6"></a>

<details><summary>C6 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;concat&#95;fault&#95;and&#95;reset&#95;legal&#95;controls</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.029162541963160038 | not recorded |
| call | passed | 0.038008647970855236 | not recorded |
| teardown | passed | 0.03275583893992007 | not recorded |

</details>

<a id="case-7"></a>

<details><summary>C7 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;coverage&#95;sampled&#95;after&#95;compare&#95;and&#95;aux&#95;isolation</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.028887338005006313 | not recorded |
| call | passed | 0.029132066061720252 | not recorded |
| teardown | passed | 0.03511744597926736 | not recorded |

</details>

<a id="case-8"></a>

<details><summary>C8 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;drive&#95;contract&#95;and&#95;claim&#95;conflict&#95;controls</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03975684312172234 | not recorded |
| call | passed | 0.0012303490657359362 | not recorded |
| teardown | passed | 0.03358504199422896 | not recorded |

</details>

<a id="case-9"></a>

<details><summary>C9 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;dropped&#95;duplicate&#95;and&#95;incomplete&#95;response&#95;controls</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.031785322818905115 | not recorded |
| call | passed | 0.027763835852965713 | not recorded |
| teardown | passed | 0.03591298614628613 | not recorded |

</details>

<a id="case-10"></a>

<details><summary>C10 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;fixture&#95;single&#95;execution&#95;and&#95;snapshot&#95;completeness</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.030286844819784164 | not recorded |
| call | passed | 0.022344500059261918 | not recorded |
| teardown | passed | 0.02841825201176107 | not recorded |

</details>

<a id="case-11"></a>

<details><summary>C11 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;legal&#95;control&#95;cycle&#95;compare&#95;and&#95;obligations</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03569306503050029 | not recorded |
| call | passed | 0.04059503600001335 | not recorded |
| teardown | passed | 0.033697713166475296 | not recorded |

</details>

<a id="case-12"></a>

<details><summary>C12 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;wrong&#95;field&#95;and&#95;identity&#95;rejected&#95;at&#95;checkpoint</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027539260918274522 | not recorded |
| call | passed | 0.03247348894365132 | not recorded |
| teardown | passed | 0.032587256049737334 | not recorded |

</details>

<a id="case-13"></a>

<details><summary>C13 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;toffee&#95;signal&#95;driver&#95;claim&#95;conflict&#95;at&#95;execution&#95;entry</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02383264503441751 | not recorded |
| call | passed | 0.0007969250436872244 | not recorded |
| teardown | passed | 0.02891610679216683 | not recorded |

</details>

<a id="case-14"></a>

<details><summary>C14 · PASS · tests/test&#95;fixture&#95;wiring.py::test&#95;bundle&#95;binds&#95;all&#95;real&#95;exported&#95;ports</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02794547099620104 | not recorded |
| call | passed | 0.003464150009676814 | not recorded |
| teardown | passed | 0.0318419779650867 | not recorded |

</details>

<a id="case-15"></a>

<details><summary>C15 · PASS · tests/test&#95;fixture&#95;wiring.py::test&#95;bundle&#95;rejects&#95;direction&#95;mismatch</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02054735808633268 | not recorded |
| call | passed | 0.002594236982986331 | not recorded |
| teardown | passed | 0.030926035018637776 | not recorded |

</details>

<a id="case-16"></a>

<details><summary>C16 · PASS · tests/test&#95;fixture&#95;wiring.py::test&#95;bundle&#95;rejects&#95;duplicate&#95;and&#95;illegal&#95;drives</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.025418332079425454 | not recorded |
| call | passed | 0.0004536299966275692 | not recorded |
| teardown | passed | 0.029405113076791167 | not recorded |

</details>

<a id="case-17"></a>

<details><summary>C17 · PASS · tests/test&#95;fixture&#95;wiring.py::test&#95;bundle&#95;rejects&#95;extra&#95;port</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02811473119072616 | not recorded |
| call | passed | 0.002646803855895996 | not recorded |
| teardown | passed | 0.028294818941503763 | not recorded |

</details>

<a id="case-18"></a>

<details><summary>C18 · PASS · tests/test&#95;fixture&#95;wiring.py::test&#95;bundle&#95;rejects&#95;missing&#95;port</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.021226335084065795 | not recorded |
| call | passed | 0.002454283880069852 | not recorded |
| teardown | passed | 0.4229334108531475 | not recorded |

</details>

<a id="case-19"></a>

<details><summary>C19 · PASS · tests/test&#95;fixture&#95;wiring.py::test&#95;bundle&#95;rejects&#95;width&#95;mismatch</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.020282117882743478 | not recorded |
| call | passed | 0.0033526471816003323 | not recorded |
| teardown | passed | 0.027728531043976545 | not recorded |

</details>

<a id="case-20"></a>

<details><summary>C20 · PASS · tests/test&#95;fixture&#95;wiring.py::test&#95;native&#95;dut&#95;fixture&#95;is&#95;real&#95;loadunits3</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02050020406022668 | not recorded |
| call | passed | 0.00024357088841497898 | not recorded |
| teardown | passed | 0.026829048991203308 | not recorded |

</details>

<a id="case-21"></a>

<details><summary>C21 · PASS · tests/test&#95;fixture&#95;wiring.py::test&#95;ownership&#95;registry&#95;rejects&#95;claim&#95;conflict</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027655542129650712 | not recorded |
| call | passed | 0.00039052683860063553 | not recorded |
| teardown | passed | 0.02634126879274845 | not recorded |

</details>

<a id="case-22"></a>

<details><summary>C22 · PASS · tests/test&#95;line&#95;coverage&#95;trigger.py::test&#95;head&#95;uop&#95;trigger&#95;pass&#95;through&#95;all&#95;bits</summary>

- selftest: false; roles: api; scenario tags: S3-CONCAT-PIPEOUT
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4
- Waveform: [results/20261226T061304Z-9e57661a/waveforms/main/dut-0.fst](../results/20261226T061304Z-9e57661a/waveforms/main/dut-0.fst); DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0346607540268451 | not recorded |
| call | passed | 0.09176235203631222 | not recorded |
| teardown | passed | 0.044686762848868966 | not recorded |

</details>

<a id="case-23"></a>

<details><summary>C23 · PASS · tests/test&#95;probe&#95;api.py::test&#95;api&#95;cancel&#95;signal&#95;formula</summary>

- selftest: false; roles: api; scenario tags: S3-CANCEL-SIGNAL
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4
- Waveform: [results/20261226T061304Z-9e57661a/waveforms/main/dut-4.fst](../results/20261226T061304Z-9e57661a/waveforms/main/dut-4.fst); DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0324949121568352 | not recorded |
| call | passed | 0.08328213100321591 | not recorded |
| teardown | passed | 0.04997847694903612 | not recorded |

</details>

<a id="case-24"></a>

<details><summary>C24 · PASS · tests/test&#95;probe&#95;api.py::test&#95;api&#95;cancel&#95;writeback&#95;four&#95;combinations</summary>

- selftest: false; roles: api; scenario tags: S3-CANCEL-WRITEBACK
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4
- Waveform: [results/20261226T061304Z-9e57661a/waveforms/main/dut-3.fst](../results/20261226T061304Z-9e57661a/waveforms/main/dut-3.fst); DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0342734029982239 | not recorded |
| call | passed | 0.07333790184929967 | not recorded |
| teardown | passed | 0.04703100700862706 | not recorded |

</details>

<a id="case-25"></a>

<details><summary>C25 · PASS · tests/test&#95;probe&#95;api.py::test&#95;api&#95;concat&#95;fields&#95;four&#95;combinations</summary>

- selftest: false; roles: api; scenario tags: S3-CONCAT-FIELDS
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4
- Waveform: [results/20261226T061304Z-9e57661a/waveforms/main/dut-8.fst](../results/20261226T061304Z-9e57661a/waveforms/main/dut-8.fst); DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.029109908035025 | not recorded |
| call | passed | 0.06901746592484415 | not recorded |
| teardown | passed | 0.040757925948128104 | not recorded |

</details>

<a id="case-26"></a>

<details><summary>C26 · PASS · tests/test&#95;probe&#95;api.py::test&#95;api&#95;concat&#95;pipeout&#95;uses&#95;head&#95;only</summary>

- selftest: false; roles: api; scenario tags: S3-CONCAT-PIPEOUT
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4
- Waveform: [results/20261226T061304Z-9e57661a/waveforms/main/dut-9.fst](../results/20261226T061304Z-9e57661a/waveforms/main/dut-9.fst); DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03509989590384066 | not recorded |
| call | passed | 0.054204019950702786 | not recorded |
| teardown | passed | 0.04843634320423007 | not recorded |

</details>

<a id="case-27"></a>

<details><summary>C27 · PASS · tests/test&#95;probe&#95;api.py::test&#95;api&#95;domain&#95;iface&#95;valid&#95;only&#95;shape&#95;and&#95;idle</summary>

- selftest: false; roles: api; scenario tags: S3-DOMAIN-IFACE
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4
- Waveform: [results/20261226T061304Z-9e57661a/waveforms/main/dut-2.fst](../results/20261226T061304Z-9e57661a/waveforms/main/dut-2.fst); DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.029995921067893505 | not recorded |
| call | passed | 0.04445155803114176 | not recorded |
| teardown | passed | 0.04248599894344807 | not recorded |

</details>

<a id="case-28"></a>

<details><summary>C28 · PASS · tests/test&#95;probe&#95;api.py::test&#95;api&#95;domain&#95;reset&#95;and&#95;first&#95;legal&#95;pipein</summary>

- selftest: false; roles: api; scenario tags: S3-DOMAIN-RESET
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4
- Waveform: [results/20261226T061304Z-9e57661a/waveforms/main/dut-1.fst](../results/20261226T061304Z-9e57661a/waveforms/main/dut-1.fst); DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03164963400922716 | not recorded |
| call | passed | 0.03558478388004005 | not recorded |
| teardown | passed | 0.04169548209756613 | not recorded |

</details>

<a id="case-29"></a>

<details><summary>C29 · PASS · tests/test&#95;probe&#95;api.py::test&#95;api&#95;excinfo&#95;fields&#95;head&#95;tail&#95;selection</summary>

- selftest: false; roles: api; scenario tags: S3-EXCINFO-FIELDS
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4
- Waveform: [results/20261226T061304Z-9e57661a/waveforms/main/dut-25.fst](../results/20261226T061304Z-9e57661a/waveforms/main/dut-25.fst); DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02951478003524244 | not recorded |
| call | passed | 0.060205877060070634 | not recorded |
| teardown | passed | 0.040137500036507845 | not recorded |

</details>

<a id="case-30"></a>

<details><summary>C30 · PASS · tests/test&#95;probe&#95;api.py::test&#95;api&#95;excinfo&#95;valid&#95;mmio&#95;exclusion</summary>

- selftest: false; roles: api; scenario tags: S3-EXCINFO-VALID
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4
- Waveform: [results/20261226T061304Z-9e57661a/waveforms/main/dut-24.fst](../results/20261226T061304Z-9e57661a/waveforms/main/dut-24.fst); DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0287104370072484 | not recorded |
| call | passed | 0.11343292309902608 | not recorded |
| teardown | passed | 0.08170035714283586 | not recorded |

</details>

<a id="case-31"></a>

<details><summary>C31 · PASS · tests/test&#95;probe&#95;api.py::test&#95;api&#95;fault&#95;dcache&#95;priority&#95;and&#95;gating</summary>

- selftest: false; roles: api; scenario tags: S3-FAULT-DCACHE
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4
- Waveform: [results/20261226T061304Z-9e57661a/waveforms/main/dut-26.fst](../results/20261226T061304Z-9e57661a/waveforms/main/dut-26.fst); DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.030668789986521006 | not recorded |
| call | passed | 0.09615598781965673 | not recorded |
| teardown | passed | 0.45753703312948346 | not recorded |

</details>

<a id="case-32"></a>

<details><summary>C32 · PASS · tests/test&#95;probe&#95;api.py::test&#95;api&#95;fault&#95;ecc&#95;replay&#95;injection&#95;and&#95;exception&#95;gate</summary>

- selftest: false; roles: api; scenario tags: S3-FAULT-ECC
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4
- Waveform: [results/20261226T061304Z-9e57661a/waveforms/main/dut-27.fst](../results/20261226T061304Z-9e57661a/waveforms/main/dut-27.fst); DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0360572449862957 | not recorded |
| call | passed | 0.077395792119205 | not recorded |
| teardown | passed | 0.04085794207639992 | not recorded |

</details>

<a id="case-33"></a>

<details><summary>C33 · PASS · tests/test&#95;probe&#95;api.py::test&#95;api&#95;kill&#95;pair&#95;hit&#95;miss&#95;and&#95;writeback&#95;control</summary>

- selftest: false; roles: api; scenario tags: S3-KILL-PAIR
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4
- Waveform: [results/20261226T061304Z-9e57661a/waveforms/main/dut-7.fst](../results/20261226T061304Z-9e57661a/waveforms/main/dut-7.fst); DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.028959227027371526 | not recorded |
| call | passed | 0.13378297304734588 | not recorded |
| teardown | passed | 0.04241607990115881 | not recorded |

</details>

<a id="case-34"></a>

<details><summary>C34 · PASS · tests/test&#95;probe&#95;api.py::test&#95;api&#95;lq&#95;addr&#95;select&#95;and&#95;head&#95;only&#95;fields</summary>

- selftest: false; roles: api; scenario tags: S3-LQ-ADDR-SELECT
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4
- Waveform: [results/20261226T061304Z-9e57661a/waveforms/main/dut-17.fst](../results/20261226T061304Z-9e57661a/waveforms/main/dut-17.fst); DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.030289147049188614 | not recorded |
| call | passed | 0.09512197319418192 | not recorded |
| teardown | passed | 0.03961091605015099 | not recorded |

</details>

<a id="case-35"></a>

<details><summary>C35 · PASS · tests/test&#95;probe&#95;api.py::test&#95;api&#95;lq&#95;cause&#95;priority&#95;and&#95;ecc&#95;injection</summary>

- selftest: false; roles: api; scenario tags: S3-LQ-CAUSE-PRIORITY
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4
- Waveform: [results/20261226T061304Z-9e57661a/waveforms/main/dut-19.fst](../results/20261226T061304Z-9e57661a/waveforms/main/dut-19.fst); DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03058046894147992 | not recorded |
| call | passed | 0.30062752100639045 | not recorded |
| teardown | passed | 0.0399136021733284 | not recorded |

</details>

<a id="case-36"></a>

<details><summary>C36 · PASS · tests/test&#95;probe&#95;api.py::test&#95;api&#95;lq&#95;repinfo&#95;selection</summary>

- selftest: false; roles: api; scenario tags: S3-LQ-REPINFO
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4
- Waveform: [results/20261226T061304Z-9e57661a/waveforms/main/dut-20.fst](../results/20261226T061304Z-9e57661a/waveforms/main/dut-20.fst); DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.029448773944750428 | not recorded |
| call | passed | 0.06026516109704971 | not recorded |
| teardown | passed | 0.039848594926297665 | not recorded |

</details>

<a id="case-37"></a>

<details><summary>C37 · PASS · tests/test&#95;probe&#95;api.py::test&#95;api&#95;lq&#95;uop&#95;fields&#95;from&#95;head&#95;and&#95;update&#95;addr&#95;valid</summary>

- selftest: false; roles: api; scenario tags: S3-LQ-UOP-HEAD
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4
- Waveform: [results/20261226T061304Z-9e57661a/waveforms/main/dut-18.fst](../results/20261226T061304Z-9e57661a/waveforms/main/dut-18.fst); DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02962768799625337 | not recorded |
| call | passed | 0.043744230875745416 | not recorded |
| teardown | passed | 0.03942694002762437 | not recorded |

</details>

<a id="case-38"></a>

<details><summary>C38 · PASS · tests/test&#95;probe&#95;api.py::test&#95;api&#95;lq&#95;valid&#95;accept&#95;backpressure&#95;and&#95;gates</summary>

- selftest: false; roles: api; scenario tags: S3-LQ-VALID
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4
- Waveform: [results/20261226T061304Z-9e57661a/waveforms/main/dut-14.fst](../results/20261226T061304Z-9e57661a/waveforms/main/dut-14.fst); DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.029448797926306725 | not recorded |
| call | passed | 0.10700848582200706 | not recorded |
| teardown | passed | 0.042458747047930956 | not recorded |

</details>

<a id="case-39"></a>

<details><summary>C39 · PASS · tests/test&#95;probe&#95;api.py::test&#95;api&#95;register&#95;bits&#95;head&#95;update&#95;hold&#95;and&#95;kill</summary>

- selftest: false; roles: api; scenario tags: S3-REG-BITS
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4
- Waveform: [results/20261226T061304Z-9e57661a/waveforms/main/dut-6.fst](../results/20261226T061304Z-9e57661a/waveforms/main/dut-6.fst); DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.05799521901644766 | not recorded |
| call | passed | 0.07424784800969064 | not recorded |
| teardown | passed | 0.04950108309276402 | not recorded |

</details>

<a id="case-40"></a>

<details><summary>C40 · PASS · tests/test&#95;probe&#95;api.py::test&#95;api&#95;register&#95;valid&#95;sequence&#95;and&#95;reset</summary>

- selftest: false; roles: api; scenario tags: S3-REG-VALID
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4
- Waveform: [results/20261226T061304Z-9e57661a/waveforms/main/dut-5.fst](../results/20261226T061304Z-9e57661a/waveforms/main/dut-5.fst); DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.035093673039227724 | not recorded |
| call | passed | 0.08750048512592912 | not recorded |
| teardown | passed | 0.04085951903834939 | not recorded |

</details>

<a id="case-41"></a>

<details><summary>C41 · PASS · tests/test&#95;probe&#95;api.py::test&#95;api&#95;replay&#95;accept&#95;and&#95;suppression</summary>

- selftest: false; roles: api; scenario tags: S3-REPLAY-ACCEPT
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4
- Waveform: [results/20261226T061304Z-9e57661a/waveforms/main/dut-15.fst](../results/20261226T061304Z-9e57661a/waveforms/main/dut-15.fst); DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.029361496213823557 | not recorded |
| call | passed | 0.13770719384774566 | not recorded |
| teardown | passed | 0.040708824060857296 | not recorded |

</details>

<a id="case-42"></a>

<details><summary>C42 · PASS · tests/test&#95;probe&#95;api.py::test&#95;api&#95;replay&#95;payload&#95;from&#95;head&#95;only</summary>

- selftest: false; roles: api; scenario tags: S3-REPLAY-PAYLOAD
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4
- Waveform: [results/20261226T061304Z-9e57661a/waveforms/main/dut-16.fst](../results/20261226T061304Z-9e57661a/waveforms/main/dut-16.fst); DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02967756218276918 | not recorded |
| call | passed | 0.02545782784000039 | not recorded |
| teardown | passed | 0.03886797581799328 | not recorded |

</details>

<a id="case-43"></a>

<details><summary>C43 · PASS · tests/test&#95;probe&#95;api.py::test&#95;api&#95;revoke&#95;encode&#95;combinations</summary>

- selftest: false; roles: api; scenario tags: S3-REVOKE-ENCODE
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4
- Waveform: [results/20261226T061304Z-9e57661a/waveforms/main/dut-21.fst](../results/20261226T061304Z-9e57661a/waveforms/main/dut-21.fst); DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03585702204145491 | not recorded |
| call | passed | 0.1108446060679853 | not recorded |
| teardown | passed | 0.04110970697365701 | not recorded |

</details>

<a id="case-44"></a>

<details><summary>C44 · PASS · tests/test&#95;probe&#95;api.py::test&#95;api&#95;rfw&#95;enable&#95;matrix</summary>

- selftest: false; roles: api; scenario tags: S3-RFW-ENABLE
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4
- Waveform: [results/20261226T061304Z-9e57661a/waveforms/main/dut-12.fst](../results/20261226T061304Z-9e57661a/waveforms/main/dut-12.fst); DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.032583843218162656 | not recorded |
| call | passed | 0.12070544715970755 | not recorded |
| teardown | passed | 0.049829267896711826 | not recorded |

</details>

<a id="case-45"></a>

<details><summary>C45 · PASS · tests/test&#95;probe&#95;api.py::test&#95;api&#95;rfw&#95;pdest&#95;width&#95;and&#95;wakeup&#95;truncation</summary>

- selftest: false; roles: api; scenario tags: S3-RFW-PDEST
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4
- Waveform: [results/20261226T061304Z-9e57661a/waveforms/main/dut-13.fst](../results/20261226T061304Z-9e57661a/waveforms/main/dut-13.fst); DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0358977229334414 | not recorded |
| call | passed | 0.06186406500637531 | not recorded |
| teardown | passed | 0.04070818214677274 | not recorded |

</details>

<a id="case-46"></a>

<details><summary>C46 · PASS · tests/test&#95;probe&#95;api.py::test&#95;api&#95;rollback&#95;level&#95;and&#95;head&#95;payload</summary>

- selftest: false; roles: api; scenario tags: S3-ROLLBACK-LEVEL-PAYLOAD
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4
- Waveform: [results/20261226T061304Z-9e57661a/waveforms/main/dut-23.fst](../results/20261226T061304Z-9e57661a/waveforms/main/dut-23.fst); DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02907283790409565 | not recorded |
| call | passed | 0.04137019906193018 | not recorded |
| teardown | passed | 0.04074426298029721 | not recorded |

</details>

<a id="case-47"></a>

<details><summary>C47 · PASS · tests/test&#95;probe&#95;api.py::test&#95;api&#95;rollback&#95;trigger&#95;and&#95;exception&#95;mask</summary>

- selftest: false; roles: api; scenario tags: S3-ROLLBACK-TRIGGER
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4
- Waveform: [results/20261226T061304Z-9e57661a/waveforms/main/dut-22.fst](../results/20261226T061304Z-9e57661a/waveforms/main/dut-22.fst); DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02927250391803682 | not recorded |
| call | passed | 0.10492069507017732 | not recorded |
| teardown | passed | 0.04094680119305849 | not recorded |

</details>

<a id="case-48"></a>

<details><summary>C48 · PASS · tests/test&#95;probe&#95;api.py::test&#95;api&#95;wb&#95;arm&#95;matrix</summary>

- selftest: false; roles: api; scenario tags: S3-WB-ARM
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4
- Waveform: [results/20261226T061304Z-9e57661a/waveforms/main/dut-10.fst](../results/20261226T061304Z-9e57661a/waveforms/main/dut-10.fst); DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.029112753923982382 | not recorded |
| call | passed | 0.18448234186507761 | not recorded |
| teardown | passed | 0.4739309570286423 | not recorded |

</details>

<a id="case-49"></a>

<details><summary>C49 · PASS · tests/test&#95;probe&#95;api.py::test&#95;api&#95;wb&#95;debuginfo&#95;matrix</summary>

- selftest: false; roles: api; scenario tags: S3-WB-DEBUGINFO
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4
- Waveform: [results/20261226T061304Z-9e57661a/waveforms/main/dut-11.fst](../results/20261226T061304Z-9e57661a/waveforms/main/dut-11.fst); DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03118652803823352 | not recorded |
| call | passed | 0.12029011803679168 | not recorded |
| teardown | passed | 0.04423538804985583 | not recorded |

</details>

<a id="case-50"></a>

<details><summary>C50 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;cancel&#95;signal&#95;formula</summary>

- selftest: false; roles: random; scenario tags: S3-CANCEL-SIGNAL
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4
- Waveform: [results/20261226T061304Z-9e57661a/waveforms/main/dut-30.fst](../results/20261226T061304Z-9e57661a/waveforms/main/dut-30.fst); DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.030331064015626907 | not recorded |
| call | passed | 0.23234694707207382 | not recorded |
| teardown | passed | 0.0433507829438895 | not recorded |

</details>

<a id="case-51"></a>

<details><summary>C51 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;concat&#95;fields&#95;selection</summary>

- selftest: false; roles: random; scenario tags: S3-CONCAT-FIELDS
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4
- Waveform: [results/20261226T061304Z-9e57661a/waveforms/main/dut-31.fst](../results/20261226T061304Z-9e57661a/waveforms/main/dut-31.fst); DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02899290807545185 | not recorded |
| call | passed | 0.2305617320816964 | not recorded |
| teardown | passed | 0.04258238198235631 | not recorded |

</details>

<a id="case-52"></a>

<details><summary>C52 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;concat&#95;pipeout&#95;head&#95;sequence</summary>

- selftest: false; roles: random; scenario tags: S3-CONCAT-PIPEOUT
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4
- Waveform: [results/20261226T061304Z-9e57661a/waveforms/main/dut-32.fst](../results/20261226T061304Z-9e57661a/waveforms/main/dut-32.fst); DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07831143098883331 | not recorded |
| call | passed | 0.1624998131301254 | not recorded |
| teardown | passed | 0.042665048968046904 | not recorded |

</details>

<a id="case-53"></a>

<details><summary>C53 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;domain&#95;iface&#95;ready&#95;noninterference</summary>

- selftest: false; roles: random; scenario tags: S3-DOMAIN-IFACE
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4
- Waveform: [results/20261226T061304Z-9e57661a/waveforms/main/dut-28.fst](../results/20261226T061304Z-9e57661a/waveforms/main/dut-28.fst); DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.030216624028980732 | not recorded |
| call | passed | 0.2986836740747094 | not recorded |
| teardown | passed | 0.04194181994535029 | not recorded |

</details>

<a id="case-54"></a>

<details><summary>C54 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;excinfo&#95;fields&#95;merge</summary>

- selftest: false; roles: random; scenario tags: S3-EXCINFO-FIELDS
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4
- Waveform: [results/20261226T061304Z-9e57661a/waveforms/main/dut-45.fst](../results/20261226T061304Z-9e57661a/waveforms/main/dut-45.fst); DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.030301668914034963 | not recorded |
| call | passed | 0.2405107570812106 | not recorded |
| teardown | passed | 0.12051284895278513 | not recorded |

</details>

<a id="case-55"></a>

<details><summary>C55 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;fault&#95;dcache&#95;priority</summary>

- selftest: false; roles: random; scenario tags: S3-FAULT-DCACHE
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4
- Waveform: [results/20261226T061304Z-9e57661a/waveforms/main/dut-46.fst](../results/20261226T061304Z-9e57661a/waveforms/main/dut-46.fst); DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03036753390915692 | not recorded |
| call | passed | 0.23875284008681774 | not recorded |
| teardown | passed | 0.04246049793437123 | not recorded |

</details>

<a id="case-56"></a>

<details><summary>C56 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;fault&#95;ecc&#95;gate&#95;and&#95;injection</summary>

- selftest: false; roles: random; scenario tags: S3-FAULT-ECC
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4
- Waveform: [results/20261226T061304Z-9e57661a/waveforms/main/dut-47.fst](../results/20261226T061304Z-9e57661a/waveforms/main/dut-47.fst); DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.029975255951285362 | not recorded |
| call | passed | 0.24188097310252488 | not recorded |
| teardown | passed | 0.04284233599901199 | not recorded |

</details>

<a id="case-57"></a>

<details><summary>C57 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;kill&#95;pair&#95;formula&#95;and&#95;effects</summary>

- selftest: false; roles: random; scenario tags: S3-KILL-PAIR
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4
- Waveform: [results/20261226T061304Z-9e57661a/waveforms/main/dut-29.fst](../results/20261226T061304Z-9e57661a/waveforms/main/dut-29.fst); DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.029467265820130706 | not recorded |
| call | passed | 0.23616086994297802 | not recorded |
| teardown | passed | 0.04476009402424097 | not recorded |

</details>

<a id="case-58"></a>

<details><summary>C58 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;lq&#95;addr&#95;select&#95;fields</summary>

- selftest: false; roles: random; scenario tags: S3-LQ-ADDR-SELECT
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4
- Waveform: [results/20261226T061304Z-9e57661a/waveforms/main/dut-35.fst](../results/20261226T061304Z-9e57661a/waveforms/main/dut-35.fst); DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.030228170100599527 | not recorded |
| call | passed | 0.233446046942845 | not recorded |
| teardown | passed | 0.042071745032444596 | not recorded |

</details>

<a id="case-59"></a>

<details><summary>C59 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;lq&#95;cause&#95;priority&#95;and&#95;ecc</summary>

- selftest: false; roles: random; scenario tags: S3-LQ-CAUSE-PRIORITY
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4
- Waveform: [results/20261226T061304Z-9e57661a/waveforms/main/dut-37.fst](../results/20261226T061304Z-9e57661a/waveforms/main/dut-37.fst); DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03961528395302594 | not recorded |
| call | passed | 0.25767524912953377 | not recorded |
| teardown | passed | 0.047320298850536346 | not recorded |

</details>

<a id="case-60"></a>

<details><summary>C60 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;lq&#95;repinfo&#95;selection</summary>

- selftest: false; roles: random; scenario tags: S3-LQ-REPINFO
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4
- Waveform: [results/20261226T061304Z-9e57661a/waveforms/main/dut-38.fst](../results/20261226T061304Z-9e57661a/waveforms/main/dut-38.fst); DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03333889110945165 | not recorded |
| call | passed | 0.2519037229940295 | not recorded |
| teardown | passed | 0.04622350400313735 | not recorded |

</details>

<a id="case-61"></a>

<details><summary>C61 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;lq&#95;uop&#95;fields&#95;from&#95;head</summary>

- selftest: false; roles: random; scenario tags: S3-LQ-UOP-HEAD
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4
- Waveform: [results/20261226T061304Z-9e57661a/waveforms/main/dut-36.fst](../results/20261226T061304Z-9e57661a/waveforms/main/dut-36.fst); DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.029658420011401176 | not recorded |
| call | passed | 0.16346870502457023 | not recorded |
| teardown | passed | 0.05539555591531098 | not recorded |

</details>

<a id="case-62"></a>

<details><summary>C62 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;lq&#95;valid&#95;gates</summary>

- selftest: false; roles: random; scenario tags: S3-LQ-VALID
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4
- Waveform: [results/20261226T061304Z-9e57661a/waveforms/main/dut-39.fst](../results/20261226T061304Z-9e57661a/waveforms/main/dut-39.fst); DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.14352283696644008 | not recorded |
| call | passed | 0.2594286680687219 | not recorded |
| teardown | passed | 0.04721747594885528 | not recorded |

</details>

<a id="case-63"></a>

<details><summary>C63 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;reg&#95;bits&#95;update&#95;hold&#95;sequence</summary>

- selftest: false; roles: random; scenario tags: S3-REG-BITS
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4
- Waveform: [results/20261226T061304Z-9e57661a/waveforms/main/dut-49.fst](../results/20261226T061304Z-9e57661a/waveforms/main/dut-49.fst); DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.030583162093535066 | not recorded |
| call | passed | 0.1909244079142809 | not recorded |
| teardown | passed | 0.060729657066985965 | not recorded |

</details>

<a id="case-64"></a>

<details><summary>C64 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;reg&#95;valid&#95;sequence&#95;and&#95;reset</summary>

- selftest: false; roles: random; scenario tags: S3-REG-VALID
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4
- Waveform: [results/20261226T061304Z-9e57661a/waveforms/main/dut-48.fst](../results/20261226T061304Z-9e57661a/waveforms/main/dut-48.fst); DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.029986239038407803 | not recorded |
| call | passed | 0.19464615802280605 | not recorded |
| teardown | passed | 0.041959473164752126 | not recorded |

</details>

<a id="case-65"></a>

<details><summary>C65 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;replay&#95;accept&#95;gates</summary>

- selftest: false; roles: random; scenario tags: S3-REPLAY-ACCEPT
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4
- Waveform: [results/20261226T061304Z-9e57661a/waveforms/main/dut-40.fst](../results/20261226T061304Z-9e57661a/waveforms/main/dut-40.fst); DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.033683731919154525 | not recorded |
| call | passed | 0.26107455790042877 | not recorded |
| teardown | passed | 0.04763181507587433 | not recorded |

</details>

<a id="case-66"></a>

<details><summary>C66 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;replay&#95;payload&#95;head&#95;only</summary>

- selftest: false; roles: random; scenario tags: S3-REPLAY-PAYLOAD
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4
- Waveform: [results/20261226T061304Z-9e57661a/waveforms/main/dut-41.fst](../results/20261226T061304Z-9e57661a/waveforms/main/dut-41.fst); DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.033549704821780324 | not recorded |
| call | passed | 0.13865802809596062 | not recorded |
| teardown | passed | 0.04671371914446354 | not recorded |

</details>

<a id="case-67"></a>

<details><summary>C67 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;revoke&#95;encode&#95;formula</summary>

- selftest: false; roles: random; scenario tags: S3-REVOKE-ENCODE
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4
- Waveform: [results/20261226T061304Z-9e57661a/waveforms/main/dut-42.fst](../results/20261226T061304Z-9e57661a/waveforms/main/dut-42.fst); DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.032485853880643845 | not recorded |
| call | passed | 0.24573630606755614 | not recorded |
| teardown | passed | 0.45524806482717395 | not recorded |

</details>

<a id="case-68"></a>

<details><summary>C68 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;rfw&#95;pdest&#95;width&#95;mapping</summary>

- selftest: false; roles: random; scenario tags: S3-RFW-PDEST
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4
- Waveform: [results/20261226T061304Z-9e57661a/waveforms/main/dut-34.fst](../results/20261226T061304Z-9e57661a/waveforms/main/dut-34.fst); DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.029255270026624203 | not recorded |
| call | passed | 0.16085750702768564 | not recorded |
| teardown | passed | 0.04159130388870835 | not recorded |

</details>

<a id="case-69"></a>

<details><summary>C69 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;rollback&#95;level&#95;and&#95;head&#95;payload</summary>

- selftest: false; roles: random; scenario tags: S3-ROLLBACK-LEVEL-PAYLOAD
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4
- Waveform: [results/20261226T061304Z-9e57661a/waveforms/main/dut-44.fst](../results/20261226T061304Z-9e57661a/waveforms/main/dut-44.fst); DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.029999146005138755 | not recorded |
| call | passed | 0.16787423403002322 | not recorded |
| teardown | passed | 0.042674232041463256 | not recorded |

</details>

<a id="case-70"></a>

<details><summary>C70 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;rollback&#95;trigger&#95;and&#95;masking</summary>

- selftest: false; roles: random; scenario tags: S3-ROLLBACK-TRIGGER
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4
- Waveform: [results/20261226T061304Z-9e57661a/waveforms/main/dut-43.fst](../results/20261226T061304Z-9e57661a/waveforms/main/dut-43.fst); DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.04021317511796951 | not recorded |
| call | passed | 0.26315320981666446 | not recorded |
| teardown | passed | 0.04307721205987036 | not recorded |

</details>

<a id="case-71"></a>

<details><summary>C71 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;wb&#95;arm&#95;and&#95;rf&#95;independence</summary>

- selftest: false; roles: random; scenario tags: S3-WB-ARM
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4
- Waveform: [results/20261226T061304Z-9e57661a/waveforms/main/dut-33.fst](../results/20261226T061304Z-9e57661a/waveforms/main/dut-33.fst); DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02954140119254589 | not recorded |
| call | passed | 0.23736979998648167 | not recorded |
| teardown | passed | 0.04123714892193675 | not recorded |

</details>

<a id="case-72"></a>

<details><summary>C72 · PASS · tests/test&#95;static&#95;candidates.py::test&#95;static&#95;candidate&#95;fault&#95;excvec&#95;concat&#95;cross</summary>

- selftest: false; roles: api; scenario tags: S3-FAULT-DCACHE
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4
- Waveform: [results/20261226T061304Z-9e57661a/waveforms/main/dut-51.fst](../results/20261226T061304Z-9e57661a/waveforms/main/dut-51.fst); DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03604873386211693 | not recorded |
| call | passed | 0.06288110185414553 | not recorded |
| teardown | passed | 0.05093658692203462 | not recorded |

</details>

<a id="case-73"></a>

<details><summary>C73 · PASS · tests/test&#95;static&#95;candidates.py::test&#95;static&#95;candidate&#95;lq&#95;cause&#95;ecc&#95;cross</summary>

- selftest: false; roles: api; scenario tags: S3-LQ-CAUSE-PRIORITY
- declared_native_seed: 573863; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py; matching build IDs: 7ed7ce1b39cd0861cd21504b50f3b91ecf06bf275a5e4ba50ef558262e37c0c4
- Waveform: [results/20261226T061304Z-9e57661a/waveforms/main/dut-50.fst](../results/20261226T061304Z-9e57661a/waveforms/main/dut-50.fst); DUT: class: DUTLoadUnitS3; source: /home/piyan/XS/workspace/output/task-000046/workspace/ut&#95;project/dut/LoadUnitS3/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.04420844302512705 | not recorded |
| call | passed | 0.03705763793550432 | not recorded |
| teardown | passed | 0.05014758906327188 | not recorded |

</details>

### Run provenance and original artifacts

- Recorded runtime: python: /home/piyan/.venvs/ucagent/bin/python; toffee&#95;module: /home/piyan/.venvs/ucagent/lib/python3.12/site-packages/toffee/&#95;&#95;init&#95;&#95;.py; toffee&#95;version: 2.4.1; xcomm&#95;version: 2.1.0
- Recorded selection: keyword: ; markers: ; targets: tests
- Recorded exit code: 0 (not a hardware verdict)
- Source-map identity: files: 47; sha256: 1f41c862d12bd67548aedfb029cc669ffde9a7fc07bbcaf5df04b319c6c28cdd
- Receipt signature: b386f7fc38c430ac382470751540d366bb2914b7d44c058815ac0daebcebe2fa

The receipt and manifest retain source hashes and build identities. Equal requested or declared seeds do not establish identical native stimulus across versions.

- [results/20261226T061304Z-9e57661a/cases.json](../results/20261226T061304Z-9e57661a/cases.json)
- [results/20261226T061304Z-9e57661a/junit.xml](../results/20261226T061304Z-9e57661a/junit.xml)
- [results/20261226T061304Z-9e57661a/manifest.json](../results/20261226T061304Z-9e57661a/manifest.json)
- [results/20261226T061304Z-9e57661a/receipt.json](../results/20261226T061304Z-9e57661a/receipt.json)
- [results/20261226T061304Z-9e57661a/stderr.log](../results/20261226T061304Z-9e57661a/stderr.log)
- [results/20261226T061304Z-9e57661a/stdout.log](../results/20261226T061304Z-9e57661a/stdout.log)

<!-- toffee-ut-summary:end -->
