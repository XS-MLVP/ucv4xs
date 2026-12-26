
# Verification report

## 当前结论与交付边界

当前交付仍为 **INCOMPLETE**：下方生成区记录的有效完整运行（`results/20261226T062350Z-424f4bf2`，full_selection=true，seed 728037，receipt signature 179465d45ca569a92500da6259c8ff5307094034b7daef36c82feb3ba75279dc）中当前全量没有失败节点，因此本阶段不建立 `docs/bugs/open/` CASE 目录，也不存在待对账的缺陷报告；这不等于 DUT 已硬件通过或需求已确认。逐例结果、覆盖计数与范围缺口以生成区和 [delivery-summary.json](delivery-summary.json) 为准。

**实际验收范围**：本次受验对象为生成后的 LoadUnitS0 RTL（`LoadUnitS0/LoadUnitS0.sv` 与 `LoadUnitS0/Arbiter7_LoadStageIO.sv`，同源 Chisel 参考 `LoadUnitS0/NewLoadUnit.scala` 不作为独立依据）。计划场景中 active 项由功能、基础 API 与随机用例承接，另含环境/检查器自检；未承接的 6 个 deferred/gap/out-of-domain 场景（S-REG-PIPEOUT-HOLD、S-LEGAL-DOMAIN、S-RESET-UNDEF、S-OBS-PORT、S-OBS-PORT-DOMAIN、S-DOWNSTREAM-RESP）不计入通过范围。详见[验证规格](spec/verification/LoadUnitS0.md)与[阶段证据复核](reviews/LoadUnitS0-stage-evidence.md)。

**未确认依据与已知 gap**：全部 25 条要求均为 inferred 或 open，没有 confirmed 独立合同；12 项 active 要求（R-LANE-ENTR、R-LANE-LDIN、R-LANE-FIELDS、R-ORDER-SPLIT、R-ORDER-YOUNG、R-ARB-PRIO、R-ARB-READY、R-ALIGN、R-ALIGN-CROSS、R-128、R-TLB-REQ、R-TLB-FIELDS）仍待 owner 确认，当前通过只说明在推断判据下一致，不能作为需求确认或硬件通过。静态复核 22 个候选中 16 个保持 unconfirmed、4 个 ruled-out、2 个 out-of-domain；OBS-01..OBS-18、R-LEGAL-DOMAIN、R-RESET-UNDEF、R-OBS-PORT 等未导出字段/合法域/复位载荷缺口未关闭。详见[静态复核](reviews/LoadUnitS0-static-review.md)。

**覆盖是否要求、采集与复核**：功能覆盖与原生覆盖（line/branch/toggle）均为本任务要求项，已在当前全量中采集并在 [functional-coverage.json](../results/20261226T062350Z-424f4bf2/functional-coverage.json)、[coverage.html](../results/20261226T062350Z-424f4bf2/coverage.html) 与 [coverage.dat](../results/20261226T062350Z-424f4bf2/native/ee54d5002ae501a80ea32bbcbc6b78bc18f35ed57535825a9b04382e78ce9e70/coverage.dat) 留存；原生覆盖审阅状态为 complete，零点逐点 justified 依据记录在[阶段证据复核](reviews/LoadUnitS0-stage-evidence.md)。覆盖达标不改变未确认要求与出域场景的 open/未证明状态。

**设施状态与下一步**：当前全量包含环境、驱动、检查器与 API 自检，未出现失败节点或 uncertain 项，未观察到验证设施错误；波形原件保留在同轮 `waveforms/main/`，本阶段未建 CASE、未采集或伪造缺陷波形。下一步需由 owner 提供本地独立接口、消费者与编码合同（以及复位载荷、合法域与未导出字段的约定），按 provided 模式重启并补齐 confirmed 依据后，对受影响场景与静态候选做定向复验并重新审计功能/原生覆盖；在上述条件满足前不得宣称硬件通过、关闭残余或提升分类。



<!-- toffee-ut-summary:start -->

## ToffeeUT result

**Delivery status: INCOMPLETE**

- Run: [results/20261226T062350Z-424f4bf2](../results/20261226T062350Z-424f4bf2)
- Full selection: true; requested seed: 728037
- Full machine evidence: [delivery-summary.json](delivery-summary.json)

Counts are exact pytest nodeids. Non-selftest means functional-candidate selection, not proof of implementation or checking. Exit code 0 and coverage hits are not hardware PASS.

| Case population | Total | Raw outcomes |
|---|---:|---|
| all | 49 | PASS: 49 |
| functional | 31 | PASS: 31 |
| selftest | 18 | PASS: 18 |

### Scope and evidence gaps

- Unconfirmed requirements: R-LANE-ENTR, R-LANE-LDIN, R-LANE-FIELDS, R-ORDER-SPLIT, R-ORDER-YOUNG, R-ARB-PRIO, R-ARB-READY, R-ALIGN, R-ALIGN-CROSS, R-128, R-TLB-REQ, R-TLB-FIELDS, R-DCACHE-REQ, R-DCACHE-FIELDS, R-FWD-SQSB, R-FWD-REPLAY, R-WAKEUP, R-REG-PIPEOUT, R-PERF, R-LRQALLOC, R-LEGAL-DOMAIN, R-RESET-UNDEF, R-CLK-RESET, R-HANDSHAKE, R-OBS-PORT
- Scope exclusions: S-REG-PIPEOUT-HOLD, S-LEGAL-DOMAIN, S-RESET-UNDEF, S-OBS-PORT, S-OBS-PORT-DOMAIN, S-DOWNSTREAM-RESP, static:S-LOAD-TLB-CROSS-1, static:S-LOAD-SQSB-READY-1, static:S-LOAD-LDIN-ADDR-1, static:S-LOAD-LDIN-MASK-1, static:S-LOAD-LDIN-FUOP-1, static:S-LOAD-ENC-1, static:S-LOAD-FROMPREF-1, static:S-LOAD-DCACHE-SUPPRESS-1, static:S-LOAD-RESET-DATA-1, static:S-LOAD-PERF-1, static:S-LOAD-ENTR-1, static:S-ARB-EXC-1, static:S-SCALA-PIPEOUT-1, static:S-SCALA-PORTS-1, static:S-SCALA-ORDER-1, static:S-SCALA-WAKEUP-1, static:S-SCALA-BYPASS-1, static:S-SCALA-ASSERT-1
- Static candidates: id: S-LOAD-TLB-CROSS-1; source: LoadUnitS0/LoadUnitS0.sv; status: unconfirmed, id: S-LOAD-SQSB-READY-1; source: LoadUnitS0/LoadUnitS0.sv; status: unconfirmed, id: S-LOAD-LDIN-ADDR-1; source: LoadUnitS0/LoadUnitS0.sv; status: unconfirmed, id: S-LOAD-LDIN-MASK-1; source: LoadUnitS0/LoadUnitS0.sv; status: unconfirmed, id: S-LOAD-LDIN-FUOP-1; source: LoadUnitS0/LoadUnitS0.sv; status: unconfirmed, id: S-LOAD-ENC-1; source: LoadUnitS0/LoadUnitS0.sv; status: unconfirmed, id: S-LOAD-FROMPREF-1; source: LoadUnitS0/LoadUnitS0.sv; status: unconfirmed, id: S-LOAD-DCACHE-SUPPRESS-1; source: LoadUnitS0/LoadUnitS0.sv; status: unconfirmed, id: S-LOAD-RESET-DATA-1; source: LoadUnitS0/LoadUnitS0.sv; status: unconfirmed, id: S-LOAD-PERF-1; source: LoadUnitS0/LoadUnitS0.sv; status: unconfirmed, id: S-LOAD-ENTR-1; source: LoadUnitS0/LoadUnitS0.sv; status: unconfirmed, id: S-LOAD-ALIGN-PREC-1; source: LoadUnitS0/LoadUnitS0.sv; status: ruled-out, id: S-LOAD-IS128-1; source: LoadUnitS0/LoadUnitS0.sv; status: ruled-out, id: S-ARB-EXC-1; source: LoadUnitS0/Arbiter7&#95;LoadStageIO.sv; status: unconfirmed, id: S-ARB-PADDR-1; source: LoadUnitS0/Arbiter7&#95;LoadStageIO.sv; status: ruled-out, id: S-ARB-NOQUERY-1; source: LoadUnitS0/Arbiter7&#95;LoadStageIO.sv; status: ruled-out, id: S-SCALA-PIPEOUT-1; source: LoadUnitS0/NewLoadUnit.scala; status: out-of-domain, id: S-SCALA-PORTS-1; source: LoadUnitS0/NewLoadUnit.scala; status: out-of-domain, id: S-SCALA-ORDER-1; source: LoadUnitS0/NewLoadUnit.scala; status: unconfirmed, id: S-SCALA-WAKEUP-1; source: LoadUnitS0/NewLoadUnit.scala; status: unconfirmed, id: S-SCALA-BYPASS-1; source: LoadUnitS0/NewLoadUnit.scala; status: unconfirmed, id: S-SCALA-ASSERT-1; source: LoadUnitS0/NewLoadUnit.scala; status: unconfirmed

Functional coverage target met: true. Native coverage required: true; review state: complete.

| Native metric | Collection | Hit / found | Zero points | Raw | Effective | Justified | Optional gaps | Target |
|---|---|---:|---:|---:|---:|---:|---:|---|
| line | collected | 103 / 105 | 2 | 98.10% | 100.00% | 2 | 0 | 99% (met) |
| branch | collected | 5 / 6 | 1 | 83.33% | 100.00% | 1 | 0 | 99% (met) |
| toggle | collected | 5433 / 5445 | 12 | 99.78% | 100.00% | 12 | 0 | 90% (met) |

Coverage artifacts: [/home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/results/20261226T062350Z-424f4bf2/functional-coverage.json](../results/20261226T062350Z-424f4bf2/functional-coverage.json); [/home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/results/20261226T062350Z-424f4bf2/coverage.html](../results/20261226T062350Z-424f4bf2/coverage.html); [/home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/results/20261226T062350Z-424f4bf2/native/ee54d5002ae501a80ea32bbcbc6b78bc18f35ed57535825a9b04382e78ce9e70/coverage.dat](../results/20261226T062350Z-424f4bf2/native/ee54d5002ae501a80ea32bbcbc6b78bc18f35ed57535825a9b04382e78ce9e70/coverage.dat)

### Scenario-to-case traceability

Each row is a planned contract. Matches are non-selftest cases with a tagged, passed/failed call phase, not proof of native execution or field checking. Raw outcomes are not requirement verdicts; rows can share nodeids.

Maintained contracts: [design](spec/design/LoadUnitS0.md); [verification](spec/verification/LoadUnitS0.md); [manual reviews](reviews).

| Scenario | Requirement / basis | Source | Scope / reason | Call-phase cases | Raw outcomes |
|---|---|---|---|---|---|
| S-128-IS128 | R-128 / inferred | [LoadUnitS0/LoadUnitS0.sv&#35;L1021-L1035; LoadUnitS0/design&#95;&#95;load-s0.md&#35;5](../../LoadUnitS0/LoadUnitS0.sv#L1021-L1035%3B%20LoadUnitS0%2Fdesign__load-s0.md%235) | active | [C27](#case-27) | PASS: 1 |
| S-ALIGN-CROSS | R-ALIGN-CROSS / inferred | [LoadUnitS0/LoadUnitS0.sv&#35;L393-L425,L587,L1068-L1073; LoadUnitS0/design&#95;&#95;load-s0.md&#35;5](../../LoadUnitS0/LoadUnitS0.sv#L393-L425%2CL587%2CL1068-L1073%3B%20LoadUnitS0%2Fdesign__load-s0.md%235) | active | [C28](#case-28) | PASS: 1 |
| S-ALIGN-MATRIX | R-ALIGN / inferred | [LoadUnitS0/LoadUnitS0.sv&#35;L390-L392,L502-L586; LoadUnitS0/design&#95;&#95;load-s0.md&#35;5](../../LoadUnitS0/LoadUnitS0.sv#L390-L392%2CL502-L586%3B%20LoadUnitS0%2Fdesign__load-s0.md%235) | active | [C29](#case-29) | PASS: 1 |
| S-ARB-PRIO | R-ARB-PRIO / inferred | [LoadUnitS0/Arbiter7&#95;LoadStageIO.sv&#35;L253-L261; LoadUnitS0/LoadUnitS0.sv&#35;L379,L496-L500](../../LoadUnitS0/Arbiter7_LoadStageIO.sv#L253-L261%3B%20LoadUnitS0%2FLoadUnitS0.sv%23L379%2CL496-L500) | active | [C30](#case-30) | PASS: 1 |
| S-ARB-READY | R-ARB-READY / inferred | [LoadUnitS0/LoadUnitS0.sv&#35;L969-L974; LoadUnitS0/Arbiter7&#95;LoadStageIO.sv&#35;L256-L260](../../LoadUnitS0/LoadUnitS0.sv#L969-L974%3B%20LoadUnitS0%2FArbiter7_LoadStageIO.sv%23L256-L260) | active | [C5](#case-5), [C31](#case-31) | PASS: 2 |
| S-CLK-RESET | R-CLK-RESET / inferred | [LoadUnitS0/LoadUnitS0.sv&#35;L46-L48,L496-L597,L603-L664](../../LoadUnitS0/LoadUnitS0.sv#L46-L48%2CL496-L597%2CL603-L664) | active | [C7](#case-7), [C26](#case-26), [C32](#case-32) | PASS: 3 |
| S-DCACHE-FIELDS | R-DCACHE-FIELDS / inferred | [LoadUnitS0/LoadUnitS0.sv&#35;L489-L491,L1009-L1020; LoadUnitS0/design&#95;&#95;load-s0.md&#35;7](../../LoadUnitS0/LoadUnitS0.sv#L489-L491%2CL1009-L1020%3B%20LoadUnitS0%2Fdesign__load-s0.md%237) | active | [C33](#case-33) | PASS: 1 |
| S-DCACHE-REQ | R-DCACHE-REQ / inferred | [LoadUnitS0/LoadUnitS0.sv&#35;L1004-L1008; LoadUnitS0/design&#95;&#95;load-s0.md&#35;7](../../LoadUnitS0/LoadUnitS0.sv#L1004-L1008%3B%20LoadUnitS0%2Fdesign__load-s0.md%237) | active | [C34](#case-34) | PASS: 1 |
| S-DOWNSTREAM-RESP | R-HANDSHAKE / inferred | [LoadUnitS0/LoadUnitS0.sv&#35;L46-L309,L379,L496-L501,L969-L974; LoadUnitS0/Arbiter7&#95;LoadStageIO.sv&#35;L253-L261](../../LoadUnitS0/LoadUnitS0.sv#L46-L309%2CL379%2CL496-L501%2CL969-L974%3B%20LoadUnitS0%2FArbiter7_LoadStageIO.sv%23L253-L261) | out-of-domain / 不属于本 DUT 责任范围（无对应端口/状态），由上层整机或下游消费者承接；不以整机行为作本层观察。 | No matching call-phase candidates recorded | — |
| S-FWD-REPLAY | R-FWD-REPLAY / inferred | [LoadUnitS0/LoadUnitS0.sv&#35;L426-L431,L1055-L1067; LoadUnitS0/design&#95;&#95;load-s0.md&#35;8](../../LoadUnitS0/LoadUnitS0.sv#L426-L431%2CL1055-L1067%3B%20LoadUnitS0%2Fdesign__load-s0.md%238) | active | [C35](#case-35) | PASS: 1 |
| S-FWD-SQSB | R-FWD-SQSB / inferred | [LoadUnitS0/LoadUnitS0.sv&#35;L1036-L1054; LoadUnitS0/design&#95;&#95;load-s0.md&#35;8](../../LoadUnitS0/LoadUnitS0.sv#L1036-L1054%3B%20LoadUnitS0%2Fdesign__load-s0.md%238) | active | [C36](#case-36) | PASS: 1 |
| S-HANDSHAKE | R-HANDSHAKE / inferred | [LoadUnitS0/LoadUnitS0.sv&#35;L46-L309,L379,L496-L501,L969-L974; LoadUnitS0/Arbiter7&#95;LoadStageIO.sv&#35;L253-L261](../../LoadUnitS0/LoadUnitS0.sv#L46-L309%2CL379%2CL496-L501%2CL969-L974%3B%20LoadUnitS0%2FArbiter7_LoadStageIO.sv%23L253-L261) | active | [C6](#case-6), [C5](#case-5), [C26](#case-26), [C37](#case-37) | PASS: 4 |
| S-LANE-ENTR | R-LANE-ENTR / inferred | [LoadUnitS0/LoadUnitS0.sv&#35;L505,L755-L756; LoadUnitS0/Arbiter7&#95;LoadStageIO.sv&#35;L262-L269](../../LoadUnitS0/LoadUnitS0.sv#L505%2CL755-L756%3B%20LoadUnitS0%2FArbiter7_LoadStageIO.sv%23L262-L269) | active | [C6](#case-6), [C7](#case-7), [C38](#case-38) | PASS: 3 |
| S-LANE-FIELDS | R-LANE-FIELDS / inferred | [LoadUnitS0/Arbiter7&#95;LoadStageIO.sv&#35;L262-L658; LoadUnitS0/LoadUnitS0.sv&#35;L669-L875](../../LoadUnitS0/Arbiter7_LoadStageIO.sv#L262-L658%3B%20LoadUnitS0%2FLoadUnitS0.sv%23L669-L875) | active | [C22](#case-22), [C39](#case-39) | PASS: 2 |
| S-LANE-LDIN-ADDR | R-LANE-LDIN / inferred | [LoadUnitS0/LoadUnitS0.sv&#35;L367-L378,L841-L875; LoadUnitS0/NewLoadUnit.scala&#35;L183-L218](../../LoadUnitS0/LoadUnitS0.sv#L367-L378%2CL841-L875%3B%20LoadUnitS0%2FNewLoadUnit.scala%23L183-L218) | active | [C23](#case-23), [C40](#case-40) | PASS: 2 |
| S-LANE-LDIN-OP | R-LANE-LDIN / inferred | [LoadUnitS0/LoadUnitS0.sv&#35;L367-L378,L841-L875; LoadUnitS0/NewLoadUnit.scala&#35;L183-L218](../../LoadUnitS0/LoadUnitS0.sv#L367-L378%2CL841-L875%3B%20LoadUnitS0%2FNewLoadUnit.scala%23L183-L218) | active | [C24](#case-24), [C41](#case-41) | PASS: 2 |
| S-LEGAL-DOMAIN | R-LEGAL-DOMAIN / open | [pending-owner-confirmation](../../pending-owner-confirmation) | deferred / 缺 owner 批准的上游接口/producer 合法域合同，无法独立确定合法前态与输入约束；需用户提供本地独立合同文件后重启确认。 | No matching call-phase candidates recorded | — |
| S-LRQALLOC | R-LRQALLOC / inferred | [LoadUnitS0/LoadUnitS0.sv&#35;L389,L975-L980](../../LoadUnitS0/LoadUnitS0.sv#L389%2CL975-L980) | active | [C42](#case-42) | PASS: 1 |
| S-OBS-PORT | R-OBS-PORT / open | [LoadUnitS0/LoadUnitS0.sv&#35;L46-L309,L367-L378,L841-L875,L981-L1093; LoadUnitS0/NewLoadUnit.scala&#35;L50-L93,L344-L445](../../LoadUnitS0/LoadUnitS0.sv#L46-L309%2CL367-L378%2CL841-L875%2CL981-L1093%3B%20LoadUnitS0%2FNewLoadUnit.scala%23L50-L93%2CL344-L445) | deferred / 缺消费者合同与生成裁剪说明，未导出/裁剪字段无独立观察路径与判据；需 owner 提供合同逐项关闭 OBS-01..OBS-18。 | No matching call-phase candidates recorded | — |
| S-OBS-PORT-DOMAIN | R-OBS-PORT / open | [LoadUnitS0/LoadUnitS0.sv&#35;L46-L309,L367-L378,L841-L875,L981-L1093; LoadUnitS0/NewLoadUnit.scala&#35;L50-L93,L344-L445](../../LoadUnitS0/LoadUnitS0.sv#L46-L309%2CL367-L378%2CL841-L875%2CL981-L1093%3B%20LoadUnitS0%2FNewLoadUnit.scala%23L50-L93%2CL344-L445) | out-of-domain / 生成 top 无该端口，属上层/生成裁剪范围；当前 DUT 无合法激励与观察路径，不作为本层功能证据。 | No matching call-phase candidates recorded | — |
| S-ORDER-SPLIT | R-ORDER-SPLIT / inferred | [LoadUnitS0/LoadUnitS0.sv&#35;L360-L366,L970-L972; LoadUnitS0/design&#95;&#95;load-s0.md&#35;2](../../LoadUnitS0/LoadUnitS0.sv#L360-L366%2CL970-L972%3B%20LoadUnitS0%2Fdesign__load-s0.md%232) | active | [C25](#case-25), [C43](#case-43) | PASS: 2 |
| S-ORDER-YOUNG | R-ORDER-YOUNG / inferred | [LoadUnitS0/LoadUnitS0.sv&#35;L361-L366; LoadUnitS0/design&#95;&#95;load-s0.md&#35;2](../../LoadUnitS0/LoadUnitS0.sv#L361-L366%3B%20LoadUnitS0%2Fdesign__load-s0.md%232) | active | [C25](#case-25), [C44](#case-44) | PASS: 2 |
| S-PERF | R-PERF / inferred | [LoadUnitS0/LoadUnitS0.sv&#35;L492-L496,L593-L596,L1092-L1093; LoadUnitS0/design&#95;&#95;load-s0.md&#35;10](../../LoadUnitS0/LoadUnitS0.sv#L492-L496%2CL593-L596%2CL1092-L1093%3B%20LoadUnitS0%2Fdesign__load-s0.md%2310) | active | [C26](#case-26), [C45](#case-45) | PASS: 2 |
| S-REG-PIPEOUT | R-REG-PIPEOUT / inferred | [LoadUnitS0/LoadUnitS0.sv&#35;L379,L496-L597; LoadUnitS0/design&#95;&#95;load-s0.md&#35;10](../../LoadUnitS0/LoadUnitS0.sv#L379%2CL496-L597%3B%20LoadUnitS0%2Fdesign__load-s0.md%2310) | active | [C6](#case-6), [C5](#case-5), [C7](#case-7), [C26](#case-26), [C46](#case-46) | PASS: 5 |
| S-REG-PIPEOUT-HOLD | R-REG-PIPEOUT / inferred | [LoadUnitS0/LoadUnitS0.sv&#35;L379,L496-L597; LoadUnitS0/design&#95;&#95;load-s0.md&#35;10](../../LoadUnitS0/LoadUnitS0.sv#L379%2CL496-L597%3B%20LoadUnitS0%2Fdesign__load-s0.md%2310) | deferred / io&#95;pipeOut&#95;valid=0 拍的 pipeOutBits 保持无可观察路径（OBS&gt;有效相位门控），需 owner 确认无效拍载荷语义或提供可观察方式；当前不计入通过范围。 | No matching call-phase candidates recorded | — |
| S-RESET-UNDEF | R-RESET-UNDEF / open | [pending-owner-confirmation; LoadUnitS0/LoadUnitS0.sv&#35;L496-L597,L598-L664](../../pending-owner-confirmation%3B%20LoadUnitS0/LoadUnitS0.sv#L496-L597%2CL598-L664) | deferred / 缺 owner 对复位后数据寄存器/perf 寄存器值与无效拍载荷是否 don&&#35;x27;t-care 的确认；需独立合同或设计决定。 | No matching call-phase candidates recorded | — |
| S-TLB-FIELDS | R-TLB-FIELDS / inferred | [LoadUnitS0/LoadUnitS0.sv&#35;L381-L388,L489-L491,L990-L1003](../../LoadUnitS0/LoadUnitS0.sv#L381-L388%2CL489-L491%2CL990-L1003) | active | [C47](#case-47) | PASS: 1 |
| S-TLB-REQ | R-TLB-REQ / inferred | [LoadUnitS0/LoadUnitS0.sv&#35;L380-L389,L981-L989; LoadUnitS0/design&#95;&#95;load-s0.md&#35;6](../../LoadUnitS0/LoadUnitS0.sv#L380-L389%2CL981-L989%3B%20LoadUnitS0%2Fdesign__load-s0.md%236) | active | [C48](#case-48) | PASS: 1 |
| S-WAKEUP | R-WAKEUP / inferred | [LoadUnitS0/LoadUnitS0.sv&#35;L432-L442,L1068-L1091; LoadUnitS0/design&#95;&#95;load-s0.md&#35;9](../../LoadUnitS0/LoadUnitS0.sv#L432-L442%2CL1068-L1091%3B%20LoadUnitS0%2Fdesign__load-s0.md%239) | active | [C49](#case-49) | PASS: 1 |

### Bug / issue records

Failed case count: 0. Current-run issue record count: 0. Independent root-cause count: not established. Each current failure needs its own CASE report.

### Detailed cases

Look up the exact nodeid in [cases.json](../results/20261226T062350Z-424f4bf2/cases.json) for full phase fields, capture text and truncation counts. Scenario tags refer to the planned contracts above. Implementation status, accepted stimulus, actual comparisons and per-UID completion are not established by this run receipt. Captured messages are not parsed into comparisons, completion or effective seed evidence. Waveform links do not prove analysis or continued file availability.

<a id="case-1"></a>

<details><summary>C1 · PASS · tests/test&#95;api&#95;selftest.py::test&#95;api&#95;emission&#95;acceptance&#95;response&#95;and&#95;finish&#95;are&#95;distinct</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 728037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS0; source: /home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/dut/LoadUnitS0/&#95;&#95;init&#95;&#95;.py; matching build IDs: ee54d5002ae501a80ea32bbcbc6b78bc18f35ed57535825a9b04382e78ce9e70

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.025875000981613994 | not recorded |
| call | passed | 0.01589771592989564 | not recorded |
| teardown | passed | 0.033914181869477034 | not recorded |

</details>

<a id="case-2"></a>

<details><summary>C2 · PASS · tests/test&#95;api&#95;selftest.py::test&#95;api&#95;invalid&#95;request&#95;does&#95;not&#95;drive&#95;or&#95;advance&#95;clock</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 728037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS0; source: /home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/dut/LoadUnitS0/&#95;&#95;init&#95;&#95;.py; matching build IDs: ee54d5002ae501a80ea32bbcbc6b78bc18f35ed57535825a9b04382e78ce9e70

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.025506961857900023 | not recorded |
| call | passed | 0.005300604971125722 | not recorded |
| teardown | passed | 0.032927190186455846 | not recorded |

</details>

<a id="case-3"></a>

<details><summary>C3 · PASS · tests/test&#95;api&#95;selftest.py::test&#95;api&#95;minimal&#95;legal&#95;transactions&#95;accept&#95;response&#95;and&#95;finish</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 728037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS0; source: /home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/dut/LoadUnitS0/&#95;&#95;init&#95;&#95;.py; matching build IDs: ee54d5002ae501a80ea32bbcbc6b78bc18f35ed57535825a9b04382e78ce9e70

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03469661599956453 | not recorded |
| call | passed | 0.0336371879093349 | not recorded |
| teardown | passed | 0.03483681287616491 | not recorded |

</details>

<a id="case-4"></a>

<details><summary>C4 · PASS · tests/test&#95;api&#95;selftest.py::test&#95;transaction&#95;validation&#95;rejects&#95;missing&#95;unknown&#95;and&#95;out&#95;of&#95;range</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00030293199233710766 | not recorded |
| call | passed | 0.0007070261053740978 | not recorded |
| teardown | passed | 0.00014270702376961708 | not recorded |

</details>

<a id="case-5"></a>

<details><summary>C5 · PASS · tests/test&#95;basic&#95;api.py::test&#95;api&#95;backpressured&#95;request&#95;is&#95;accepted&#95;only&#95;after&#95;ready</summary>

- selftest: false; roles: api; scenario tags: S-ARB-READY, S-HANDSHAKE, S-REG-PIPEOUT
- declared_native_seed: 728037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS0; source: /home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/dut/LoadUnitS0/&#95;&#95;init&#95;&#95;.py; matching build IDs: ee54d5002ae501a80ea32bbcbc6b78bc18f35ed57535825a9b04382e78ce9e70
- Waveform: [results/20261226T062350Z-424f4bf2/waveforms/main/dut-1.fst](../results/20261226T062350Z-424f4bf2/waveforms/main/dut-1.fst); DUT: class: DUTLoadUnitS0; source: /home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/dut/LoadUnitS0/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027402400970458984 | not recorded |
| call | passed | 0.028134287800639868 | not recorded |
| teardown | passed | 0.0380076530855149 | not recorded |

</details>

<a id="case-6"></a>

<details><summary>C6 · PASS · tests/test&#95;basic&#95;api.py::test&#95;api&#95;minimal&#95;legal&#95;transactions&#95;accept&#95;first&#95;response&#95;and&#95;finish</summary>

- selftest: false; roles: api; scenario tags: S-HANDSHAKE, S-LANE-ENTR, S-REG-PIPEOUT
- declared_native_seed: 728037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS0; source: /home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/dut/LoadUnitS0/&#95;&#95;init&#95;&#95;.py; matching build IDs: ee54d5002ae501a80ea32bbcbc6b78bc18f35ed57535825a9b04382e78ce9e70
- Waveform: [results/20261226T062350Z-424f4bf2/waveforms/main/dut-0.fst](../results/20261226T062350Z-424f4bf2/waveforms/main/dut-0.fst); DUT: class: DUTLoadUnitS0; source: /home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/dut/LoadUnitS0/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027421193895861506 | not recorded |
| call | passed | 0.04978573718108237 | not recorded |
| teardown | passed | 0.039084500866010785 | not recorded |

</details>

<a id="case-7"></a>

<details><summary>C7 · PASS · tests/test&#95;basic&#95;api.py::test&#95;api&#95;reset&#95;clears&#95;pipeout&#95;valid&#95;and&#95;next&#95;request&#95;is&#95;single&#95;cycle</summary>

- selftest: false; roles: api; scenario tags: S-CLK-RESET, S-LANE-ENTR, S-REG-PIPEOUT
- declared_native_seed: 728037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS0; source: /home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/dut/LoadUnitS0/&#95;&#95;init&#95;&#95;.py; matching build IDs: ee54d5002ae501a80ea32bbcbc6b78bc18f35ed57535825a9b04382e78ce9e70
- Waveform: [results/20261226T062350Z-424f4bf2/waveforms/main/dut-2.fst](../results/20261226T062350Z-424f4bf2/waveforms/main/dut-2.fst); DUT: class: DUTLoadUnitS0; source: /home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/dut/LoadUnitS0/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.028278422076255083 | not recorded |
| call | passed | 0.029267583042383194 | not recorded |
| teardown | passed | 0.038272414123639464 | not recorded |

</details>

<a id="case-8"></a>

<details><summary>C8 · PASS · tests/test&#95;coverage&#95;model&#95;selftest.py::test&#95;auxiliary&#95;selftest&#95;group&#95;is&#95;capture&#95;false&#95;and&#95;locally&#95;assertable</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0001294140238314867 | not recorded |
| call | passed | 0.0007884700316935778 | not recorded |
| teardown | passed | 0.00010432605631649494 | not recorded |

</details>

<a id="case-9"></a>

<details><summary>C9 · PASS · tests/test&#95;coverage&#95;model&#95;selftest.py::test&#95;checkpoint&#95;to&#95;coverage&#95;and&#95;planned&#95;sampling&#95;entry&#95;map</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00010138703510165215 | not recorded |
| call | passed | 0.00046686199493706226 | not recorded |
| teardown | passed | 9.684707038104534e-05 | not recorded |

</details>

<a id="case-10"></a>

<details><summary>C10 · PASS · tests/test&#95;coverage&#95;model&#95;selftest.py::test&#95;coverage&#95;classification&#95;helpers&#95;match&#95;declared&#95;bins</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00013237912207841873 | not recorded |
| call | passed | 0.00016843900084495544 | not recorded |
| teardown | passed | 9.178789332509041e-05 | not recorded |

</details>

<a id="case-11"></a>

<details><summary>C11 · PASS · tests/test&#95;coverage&#95;model&#95;selftest.py::test&#95;coverage&#95;goal&#95;weight&#95;ignore&#95;and&#95;cross&#95;semantics</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 9.851716458797455e-05 | not recorded |
| call | passed | 0.0005017069634050131 | not recorded |
| teardown | passed | 0.00011800695210695267 | not recorded |

</details>

<a id="case-12"></a>

<details><summary>C12 · PASS · tests/test&#95;coverage&#95;model&#95;selftest.py::test&#95;coverage&#95;schema&#95;matches&#95;design&#95;and&#95;verification&#95;specs</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00017488189041614532 | not recorded |
| call | passed | 0.07029588590376079 | not recorded |
| teardown | passed | 0.00014988193288445473 | not recorded |

</details>

<a id="case-13"></a>

<details><summary>C13 · PASS · tests/test&#95;coverage&#95;model&#95;selftest.py::test&#95;formal&#95;sampling&#95;interface&#95;records&#95;expected&#95;bins</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 9.574997238814831e-05 | not recorded |
| call | passed | 0.00868292711675167 | not recorded |
| teardown | passed | 0.0001010531559586525 | not recorded |

</details>

<a id="case-14"></a>

<details><summary>C14 · PASS · tests/test&#95;env&#95;bundle&#95;selftest.py::test&#95;bundle&#95;binds&#95;every&#95;actual&#95;port&#95;with&#95;direction&#95;and&#95;width</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 728037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS0; source: /home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/dut/LoadUnitS0/&#95;&#95;init&#95;&#95;.py; matching build IDs: ee54d5002ae501a80ea32bbcbc6b78bc18f35ed57535825a9b04382e78ce9e70

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.020728152943775058 | not recorded |
| call | passed | 0.005541814025491476 | not recorded |
| teardown | passed | 0.03162102191708982 | not recorded |

</details>

<a id="case-15"></a>

<details><summary>C15 · PASS · tests/test&#95;env&#95;bundle&#95;selftest.py::test&#95;bundle&#95;ownership&#95;rejects&#95;duplicate&#95;and&#95;conflicting&#95;claims</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 728037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS0; source: /home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/dut/LoadUnitS0/&#95;&#95;init&#95;&#95;.py; matching build IDs: ee54d5002ae501a80ea32bbcbc6b78bc18f35ed57535825a9b04382e78ce9e70

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.020484677981585264 | not recorded |
| call | passed | 0.004676533164456487 | not recorded |
| teardown | passed | 0.030740065965801477 | not recorded |

</details>

<a id="case-16"></a>

<details><summary>C16 · PASS · tests/test&#95;env&#95;bundle&#95;selftest.py::test&#95;bundle&#95;rejects&#95;missing&#95;unknown&#95;width&#95;and&#95;direction&#95;mismatches</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 728037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS0; source: /home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/dut/LoadUnitS0/&#95;&#95;init&#95;&#95;.py; matching build IDs: ee54d5002ae501a80ea32bbcbc6b78bc18f35ed57535825a9b04382e78ce9e70

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02059853496029973 | not recorded |
| call | passed | 0.0045186118222773075 | not recorded |
| teardown | passed | 0.030664488906040788 | not recorded |

</details>

<a id="case-17"></a>

<details><summary>C17 · PASS · tests/test&#95;env&#95;fixture&#95;selftest.py::test&#95;checker&#95;accepts&#95;legal&#95;identities&#95;and&#95;rejects&#95;single&#95;errors</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00016505294479429722 | not recorded |
| call | passed | 0.0010575701016932726 | not recorded |
| teardown | passed | 0.00011421204544603825 | not recorded |

</details>

<a id="case-18"></a>

<details><summary>C18 · PASS · tests/test&#95;env&#95;fixture&#95;selftest.py::test&#95;env&#95;checker&#95;failure&#95;is&#95;reported&#95;once&#95;and&#95;cleaned&#95;up</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 728037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS0; source: /home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/dut/LoadUnitS0/&#95;&#95;init&#95;&#95;.py; matching build IDs: ee54d5002ae501a80ea32bbcbc6b78bc18f35ed57535825a9b04382e78ce9e70

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.025609107222408056 | not recorded |
| call | passed | 0.008796402951702476 | not recorded |
| teardown | passed | 0.03321448713541031 | not recorded |

</details>

<a id="case-19"></a>

<details><summary>C19 · PASS · tests/test&#95;env&#95;fixture&#95;selftest.py::test&#95;env&#95;driver&#95;rejects&#95;incomplete&#95;payload&#95;without&#95;advancing&#95;clock</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 728037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS0; source: /home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/dut/LoadUnitS0/&#95;&#95;init&#95;&#95;.py; matching build IDs: ee54d5002ae501a80ea32bbcbc6b78bc18f35ed57535825a9b04382e78ce9e70

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.025607818039134145 | not recorded |
| call | passed | 0.005114780040457845 | not recorded |
| teardown | passed | 0.03236384387128055 | not recorded |

</details>

<a id="case-20"></a>

<details><summary>C20 · PASS · tests/test&#95;env&#95;fixture&#95;selftest.py::test&#95;env&#95;legal&#95;path&#95;accept&#95;response&#95;snapshot&#95;and&#95;completion</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 728037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS0; source: /home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/dut/LoadUnitS0/&#95;&#95;init&#95;&#95;.py; matching build IDs: ee54d5002ae501a80ea32bbcbc6b78bc18f35ed57535825a9b04382e78ce9e70

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.025334428064525127 | not recorded |
| call | passed | 0.01617746101692319 | not recorded |
| teardown | passed | 0.03279494703747332 | not recorded |

</details>

<a id="case-21"></a>

<details><summary>C21 · PASS · tests/test&#95;native&#95;dut&#95;fixture.py::test&#95;native&#95;dut&#95;fixture&#95;lifecycle</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 728037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS0; source: /home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/dut/LoadUnitS0/&#95;&#95;init&#95;&#95;.py; matching build IDs: ee54d5002ae501a80ea32bbcbc6b78bc18f35ed57535825a9b04382e78ce9e70

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0208094350527972 | not recorded |
| call | passed | 0.0013358211144804955 | not recorded |
| teardown | passed | 0.03221272211521864 | not recorded |

</details>

<a id="case-22"></a>

<details><summary>C22 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;lane&#95;fields&#95;and&#95;multi&#95;lane&#95;competition</summary>

- selftest: false; roles: random; scenario tags: S-LANE-FIELDS
- declared_native_seed: 728037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS0; source: /home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/dut/LoadUnitS0/&#95;&#95;init&#95;&#95;.py; matching build IDs: ee54d5002ae501a80ea32bbcbc6b78bc18f35ed57535825a9b04382e78ce9e70
- Waveform: [results/20261226T062350Z-424f4bf2/waveforms/main/dut-5.fst](../results/20261226T062350Z-424f4bf2/waveforms/main/dut-5.fst); DUT: class: DUTLoadUnitS0; source: /home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/dut/LoadUnitS0/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027444213861599565 | not recorded |
| call | passed | 0.21851198002696037 | not recorded |
| teardown | passed | 0.4803177479188889 | not recorded |

</details>

<a id="case-23"></a>

<details><summary>C23 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;ldin&#95;address&#95;arithmetic</summary>

- selftest: false; roles: random; scenario tags: S-LANE-LDIN-ADDR
- declared_native_seed: 728037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS0; source: /home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/dut/LoadUnitS0/&#95;&#95;init&#95;&#95;.py; matching build IDs: ee54d5002ae501a80ea32bbcbc6b78bc18f35ed57535825a9b04382e78ce9e70
- Waveform: [results/20261226T062350Z-424f4bf2/waveforms/main/dut-3.fst](../results/20261226T062350Z-424f4bf2/waveforms/main/dut-3.fst); DUT: class: DUTLoadUnitS0; source: /home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/dut/LoadUnitS0/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027889149030670524 | not recorded |
| call | passed | 0.24070669803768396 | not recorded |
| teardown | passed | 0.03904720116406679 | not recorded |

</details>

<a id="case-24"></a>

<details><summary>C24 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;ldin&#95;opcode&#95;and&#95;mask</summary>

- selftest: false; roles: random; scenario tags: S-LANE-LDIN-OP
- declared_native_seed: 728037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS0; source: /home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/dut/LoadUnitS0/&#95;&#95;init&#95;&#95;.py; matching build IDs: ee54d5002ae501a80ea32bbcbc6b78bc18f35ed57535825a9b04382e78ce9e70
- Waveform: [results/20261226T062350Z-424f4bf2/waveforms/main/dut-4.fst](../results/20261226T062350Z-424f4bf2/waveforms/main/dut-4.fst); DUT: class: DUTLoadUnitS0; source: /home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/dut/LoadUnitS0/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027382136089727283 | not recorded |
| call | passed | 0.2677509861532599 | not recorded |
| teardown | passed | 0.038640186889097095 | not recorded |

</details>

<a id="case-25"></a>

<details><summary>C25 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;order&#95;ring&#95;age&#95;and&#95;younger&#95;drop</summary>

- selftest: false; roles: random; scenario tags: S-ORDER-SPLIT, S-ORDER-YOUNG
- declared_native_seed: 728037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS0; source: /home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/dut/LoadUnitS0/&#95;&#95;init&#95;&#95;.py; matching build IDs: ee54d5002ae501a80ea32bbcbc6b78bc18f35ed57535825a9b04382e78ce9e70
- Waveform: [results/20261226T062350Z-424f4bf2/waveforms/main/dut-6.fst](../results/20261226T062350Z-424f4bf2/waveforms/main/dut-6.fst); DUT: class: DUTLoadUnitS0; source: /home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/dut/LoadUnitS0/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027983234962448478 | not recorded |
| call | passed | 0.23528731800615788 | not recorded |
| teardown | passed | 0.04426243109628558 | not recorded |

</details>

<a id="case-26"></a>

<details><summary>C26 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;pipeline&#95;backpressure&#95;reset&#95;history</summary>

- selftest: false; roles: random; scenario tags: S-CLK-RESET, S-HANDSHAKE, S-PERF, S-REG-PIPEOUT
- declared_native_seed: 728037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS0; source: /home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/dut/LoadUnitS0/&#95;&#95;init&#95;&#95;.py; matching build IDs: ee54d5002ae501a80ea32bbcbc6b78bc18f35ed57535825a9b04382e78ce9e70
- Waveform: [results/20261226T062350Z-424f4bf2/waveforms/main/dut-7.fst](../results/20261226T062350Z-424f4bf2/waveforms/main/dut-7.fst); DUT: class: DUTLoadUnitS0; source: /home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/dut/LoadUnitS0/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.028763297013938427 | not recorded |
| call | passed | 0.25657535484060645 | not recorded |
| teardown | passed | 0.04313667700625956 | not recorded |

</details>

<a id="case-27"></a>

<details><summary>C27 · PASS · tests/test&#95;scenario&#95;implementation.py::test&#95;scenario&#95;s&#95;128&#95;is128</summary>

- selftest: false; roles: —; scenario tags: S-128-IS128
- declared_native_seed: 728037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS0; source: /home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/dut/LoadUnitS0/&#95;&#95;init&#95;&#95;.py; matching build IDs: ee54d5002ae501a80ea32bbcbc6b78bc18f35ed57535825a9b04382e78ce9e70
- Waveform: [results/20261226T062350Z-424f4bf2/waveforms/main/dut-18.fst](../results/20261226T062350Z-424f4bf2/waveforms/main/dut-18.fst); DUT: class: DUTLoadUnitS0; source: /home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/dut/LoadUnitS0/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.029047205112874508 | not recorded |
| call | passed | 0.22082996903918684 | not recorded |
| teardown | passed | 0.04189620399847627 | not recorded |

</details>

<a id="case-28"></a>

<details><summary>C28 · PASS · tests/test&#95;scenario&#95;implementation.py::test&#95;scenario&#95;s&#95;align&#95;cross</summary>

- selftest: false; roles: —; scenario tags: S-ALIGN-CROSS
- declared_native_seed: 728037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS0; source: /home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/dut/LoadUnitS0/&#95;&#95;init&#95;&#95;.py; matching build IDs: ee54d5002ae501a80ea32bbcbc6b78bc18f35ed57535825a9b04382e78ce9e70
- Waveform: [results/20261226T062350Z-424f4bf2/waveforms/main/dut-17.fst](../results/20261226T062350Z-424f4bf2/waveforms/main/dut-17.fst); DUT: class: DUTLoadUnitS0; source: /home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/dut/LoadUnitS0/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.029473192058503628 | not recorded |
| call | passed | 0.15274059493094683 | not recorded |
| teardown | passed | 0.042482046876102686 | not recorded |

</details>

<a id="case-29"></a>

<details><summary>C29 · PASS · tests/test&#95;scenario&#95;implementation.py::test&#95;scenario&#95;s&#95;align&#95;matrix</summary>

- selftest: false; roles: —; scenario tags: S-ALIGN-MATRIX
- declared_native_seed: 728037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS0; source: /home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/dut/LoadUnitS0/&#95;&#95;init&#95;&#95;.py; matching build IDs: ee54d5002ae501a80ea32bbcbc6b78bc18f35ed57535825a9b04382e78ce9e70
- Waveform: [results/20261226T062350Z-424f4bf2/waveforms/main/dut-16.fst](../results/20261226T062350Z-424f4bf2/waveforms/main/dut-16.fst); DUT: class: DUTLoadUnitS0; source: /home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/dut/LoadUnitS0/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02925324277020991 | not recorded |
| call | passed | 0.5031052010599524 | not recorded |
| teardown | passed | 0.04233818198554218 | not recorded |

</details>

<a id="case-30"></a>

<details><summary>C30 · PASS · tests/test&#95;scenario&#95;implementation.py::test&#95;scenario&#95;s&#95;arb&#95;prio</summary>

- selftest: false; roles: —; scenario tags: S-ARB-PRIO
- declared_native_seed: 728037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS0; source: /home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/dut/LoadUnitS0/&#95;&#95;init&#95;&#95;.py; matching build IDs: ee54d5002ae501a80ea32bbcbc6b78bc18f35ed57535825a9b04382e78ce9e70
- Waveform: [results/20261226T062350Z-424f4bf2/waveforms/main/dut-14.fst](../results/20261226T062350Z-424f4bf2/waveforms/main/dut-14.fst); DUT: class: DUTLoadUnitS0; source: /home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/dut/LoadUnitS0/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03496065805666149 | not recorded |
| call | passed | 0.4056395071092993 | not recorded |
| teardown | passed | 0.04178959899581969 | not recorded |

</details>

<a id="case-31"></a>

<details><summary>C31 · PASS · tests/test&#95;scenario&#95;implementation.py::test&#95;scenario&#95;s&#95;arb&#95;ready</summary>

- selftest: false; roles: —; scenario tags: S-ARB-READY
- declared_native_seed: 728037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS0; source: /home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/dut/LoadUnitS0/&#95;&#95;init&#95;&#95;.py; matching build IDs: ee54d5002ae501a80ea32bbcbc6b78bc18f35ed57535825a9b04382e78ce9e70
- Waveform: [results/20261226T062350Z-424f4bf2/waveforms/main/dut-15.fst](../results/20261226T062350Z-424f4bf2/waveforms/main/dut-15.fst); DUT: class: DUTLoadUnitS0; source: /home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/dut/LoadUnitS0/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02900586393661797 | not recorded |
| call | passed | 0.2436637911014259 | not recorded |
| teardown | passed | 0.04242224502377212 | not recorded |

</details>

<a id="case-32"></a>

<details><summary>C32 · PASS · tests/test&#95;scenario&#95;implementation.py::test&#95;scenario&#95;s&#95;clk&#95;reset</summary>

- selftest: false; roles: —; scenario tags: S-CLK-RESET
- declared_native_seed: 728037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS0; source: /home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/dut/LoadUnitS0/&#95;&#95;init&#95;&#95;.py; matching build IDs: ee54d5002ae501a80ea32bbcbc6b78bc18f35ed57535825a9b04382e78ce9e70
- Waveform: [results/20261226T062350Z-424f4bf2/waveforms/main/dut-29.fst](../results/20261226T062350Z-424f4bf2/waveforms/main/dut-29.fst); DUT: class: DUTLoadUnitS0; source: /home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/dut/LoadUnitS0/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.028860840015113354 | not recorded |
| call | passed | 0.13103461707942188 | not recorded |
| teardown | passed | 0.050397644052281976 | not recorded |

</details>

<a id="case-33"></a>

<details><summary>C33 · PASS · tests/test&#95;scenario&#95;implementation.py::test&#95;scenario&#95;s&#95;dcache&#95;fields</summary>

- selftest: false; roles: —; scenario tags: S-DCACHE-FIELDS
- declared_native_seed: 728037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS0; source: /home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/dut/LoadUnitS0/&#95;&#95;init&#95;&#95;.py; matching build IDs: ee54d5002ae501a80ea32bbcbc6b78bc18f35ed57535825a9b04382e78ce9e70
- Waveform: [results/20261226T062350Z-424f4bf2/waveforms/main/dut-22.fst](../results/20261226T062350Z-424f4bf2/waveforms/main/dut-22.fst); DUT: class: DUTLoadUnitS0; source: /home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/dut/LoadUnitS0/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.029669106006622314 | not recorded |
| call | passed | 0.11722740391269326 | not recorded |
| teardown | passed | 0.04207601095549762 | not recorded |

</details>

<a id="case-34"></a>

<details><summary>C34 · PASS · tests/test&#95;scenario&#95;implementation.py::test&#95;scenario&#95;s&#95;dcache&#95;req</summary>

- selftest: false; roles: —; scenario tags: S-DCACHE-REQ
- declared_native_seed: 728037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS0; source: /home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/dut/LoadUnitS0/&#95;&#95;init&#95;&#95;.py; matching build IDs: ee54d5002ae501a80ea32bbcbc6b78bc18f35ed57535825a9b04382e78ce9e70
- Waveform: [results/20261226T062350Z-424f4bf2/waveforms/main/dut-21.fst](../results/20261226T062350Z-424f4bf2/waveforms/main/dut-21.fst); DUT: class: DUTLoadUnitS0; source: /home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/dut/LoadUnitS0/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.029803687008097768 | not recorded |
| call | passed | 0.19532256899401546 | not recorded |
| teardown | passed | 0.5172699058894068 | not recorded |

</details>

<a id="case-35"></a>

<details><summary>C35 · PASS · tests/test&#95;scenario&#95;implementation.py::test&#95;scenario&#95;s&#95;fwd&#95;replay</summary>

- selftest: false; roles: —; scenario tags: S-FWD-REPLAY
- declared_native_seed: 728037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS0; source: /home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/dut/LoadUnitS0/&#95;&#95;init&#95;&#95;.py; matching build IDs: ee54d5002ae501a80ea32bbcbc6b78bc18f35ed57535825a9b04382e78ce9e70
- Waveform: [results/20261226T062350Z-424f4bf2/waveforms/main/dut-24.fst](../results/20261226T062350Z-424f4bf2/waveforms/main/dut-24.fst); DUT: class: DUTLoadUnitS0; source: /home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/dut/LoadUnitS0/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02886039111763239 | not recorded |
| call | passed | 0.13503862102515996 | not recorded |
| teardown | passed | 0.04191576084122062 | not recorded |

</details>

<a id="case-36"></a>

<details><summary>C36 · PASS · tests/test&#95;scenario&#95;implementation.py::test&#95;scenario&#95;s&#95;fwd&#95;sqsb</summary>

- selftest: false; roles: —; scenario tags: S-FWD-SQSB
- declared_native_seed: 728037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS0; source: /home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/dut/LoadUnitS0/&#95;&#95;init&#95;&#95;.py; matching build IDs: ee54d5002ae501a80ea32bbcbc6b78bc18f35ed57535825a9b04382e78ce9e70
- Waveform: [results/20261226T062350Z-424f4bf2/waveforms/main/dut-23.fst](../results/20261226T062350Z-424f4bf2/waveforms/main/dut-23.fst); DUT: class: DUTLoadUnitS0; source: /home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/dut/LoadUnitS0/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.028882191982120275 | not recorded |
| call | passed | 0.12332082306966186 | not recorded |
| teardown | passed | 0.04161241091787815 | not recorded |

</details>

<a id="case-37"></a>

<details><summary>C37 · PASS · tests/test&#95;scenario&#95;implementation.py::test&#95;scenario&#95;s&#95;handshake</summary>

- selftest: false; roles: —; scenario tags: S-HANDSHAKE
- declared_native_seed: 728037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS0; source: /home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/dut/LoadUnitS0/&#95;&#95;init&#95;&#95;.py; matching build IDs: ee54d5002ae501a80ea32bbcbc6b78bc18f35ed57535825a9b04382e78ce9e70
- Waveform: [results/20261226T062350Z-424f4bf2/waveforms/main/dut-30.fst](../results/20261226T062350Z-424f4bf2/waveforms/main/dut-30.fst); DUT: class: DUTLoadUnitS0; source: /home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/dut/LoadUnitS0/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03636054205708206 | not recorded |
| call | passed | 0.19863971299491823 | not recorded |
| teardown | passed | 0.048596186097711325 | not recorded |

</details>

<a id="case-38"></a>

<details><summary>C38 · PASS · tests/test&#95;scenario&#95;implementation.py::test&#95;scenario&#95;s&#95;lane&#95;entr</summary>

- selftest: false; roles: —; scenario tags: S-LANE-ENTR
- declared_native_seed: 728037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS0; source: /home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/dut/LoadUnitS0/&#95;&#95;init&#95;&#95;.py; matching build IDs: ee54d5002ae501a80ea32bbcbc6b78bc18f35ed57535825a9b04382e78ce9e70
- Waveform: [results/20261226T062350Z-424f4bf2/waveforms/main/dut-8.fst](../results/20261226T062350Z-424f4bf2/waveforms/main/dut-8.fst); DUT: class: DUTLoadUnitS0; source: /home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/dut/LoadUnitS0/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0567450518719852 | not recorded |
| call | passed | 0.07927460200153291 | not recorded |
| teardown | passed | 0.04222256294451654 | not recorded |

</details>

<a id="case-39"></a>

<details><summary>C39 · PASS · tests/test&#95;scenario&#95;implementation.py::test&#95;scenario&#95;s&#95;lane&#95;fields</summary>

- selftest: false; roles: —; scenario tags: S-LANE-FIELDS
- declared_native_seed: 728037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS0; source: /home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/dut/LoadUnitS0/&#95;&#95;init&#95;&#95;.py; matching build IDs: ee54d5002ae501a80ea32bbcbc6b78bc18f35ed57535825a9b04382e78ce9e70
- Waveform: [results/20261226T062350Z-424f4bf2/waveforms/main/dut-11.fst](../results/20261226T062350Z-424f4bf2/waveforms/main/dut-11.fst); DUT: class: DUTLoadUnitS0; source: /home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/dut/LoadUnitS0/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02766743511892855 | not recorded |
| call | passed | 0.13398205093108118 | not recorded |
| teardown | passed | 0.03838011412881315 | not recorded |

</details>

<a id="case-40"></a>

<details><summary>C40 · PASS · tests/test&#95;scenario&#95;implementation.py::test&#95;scenario&#95;s&#95;lane&#95;ldin&#95;addr</summary>

- selftest: false; roles: —; scenario tags: S-LANE-LDIN-ADDR
- declared_native_seed: 728037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS0; source: /home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/dut/LoadUnitS0/&#95;&#95;init&#95;&#95;.py; matching build IDs: ee54d5002ae501a80ea32bbcbc6b78bc18f35ed57535825a9b04382e78ce9e70
- Waveform: [results/20261226T062350Z-424f4bf2/waveforms/main/dut-9.fst](../results/20261226T062350Z-424f4bf2/waveforms/main/dut-9.fst); DUT: class: DUTLoadUnitS0; source: /home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/dut/LoadUnitS0/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.030511315912008286 | not recorded |
| call | passed | 0.09980525099672377 | not recorded |
| teardown | passed | 0.042516316985711455 | not recorded |

</details>

<a id="case-41"></a>

<details><summary>C41 · PASS · tests/test&#95;scenario&#95;implementation.py::test&#95;scenario&#95;s&#95;lane&#95;ldin&#95;op</summary>

- selftest: false; roles: —; scenario tags: S-LANE-LDIN-OP
- declared_native_seed: 728037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS0; source: /home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/dut/LoadUnitS0/&#95;&#95;init&#95;&#95;.py; matching build IDs: ee54d5002ae501a80ea32bbcbc6b78bc18f35ed57535825a9b04382e78ce9e70
- Waveform: [results/20261226T062350Z-424f4bf2/waveforms/main/dut-10.fst](../results/20261226T062350Z-424f4bf2/waveforms/main/dut-10.fst); DUT: class: DUTLoadUnitS0; source: /home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/dut/LoadUnitS0/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02990211104042828 | not recorded |
| call | passed | 0.2961486680433154 | not recorded |
| teardown | passed | 0.03998861904256046 | not recorded |

</details>

<a id="case-42"></a>

<details><summary>C42 · PASS · tests/test&#95;scenario&#95;implementation.py::test&#95;scenario&#95;s&#95;lrqalloc</summary>

- selftest: false; roles: —; scenario tags: S-LRQALLOC
- declared_native_seed: 728037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS0; source: /home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/dut/LoadUnitS0/&#95;&#95;init&#95;&#95;.py; matching build IDs: ee54d5002ae501a80ea32bbcbc6b78bc18f35ed57535825a9b04382e78ce9e70
- Waveform: [results/20261226T062350Z-424f4bf2/waveforms/main/dut-28.fst](../results/20261226T062350Z-424f4bf2/waveforms/main/dut-28.fst); DUT: class: DUTLoadUnitS0; source: /home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/dut/LoadUnitS0/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02906033699400723 | not recorded |
| call | passed | 0.1549862150568515 | not recorded |
| teardown | passed | 0.04089213511906564 | not recorded |

</details>

<a id="case-43"></a>

<details><summary>C43 · PASS · tests/test&#95;scenario&#95;implementation.py::test&#95;scenario&#95;s&#95;order&#95;split</summary>

- selftest: false; roles: —; scenario tags: S-ORDER-SPLIT
- declared_native_seed: 728037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS0; source: /home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/dut/LoadUnitS0/&#95;&#95;init&#95;&#95;.py; matching build IDs: ee54d5002ae501a80ea32bbcbc6b78bc18f35ed57535825a9b04382e78ce9e70
- Waveform: [results/20261226T062350Z-424f4bf2/waveforms/main/dut-12.fst](../results/20261226T062350Z-424f4bf2/waveforms/main/dut-12.fst); DUT: class: DUTLoadUnitS0; source: /home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/dut/LoadUnitS0/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026999353896826506 | not recorded |
| call | passed | 0.2095899519044906 | not recorded |
| teardown | passed | 0.04001915897242725 | not recorded |

</details>

<a id="case-44"></a>

<details><summary>C44 · PASS · tests/test&#95;scenario&#95;implementation.py::test&#95;scenario&#95;s&#95;order&#95;young</summary>

- selftest: false; roles: —; scenario tags: S-ORDER-YOUNG
- declared_native_seed: 728037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS0; source: /home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/dut/LoadUnitS0/&#95;&#95;init&#95;&#95;.py; matching build IDs: ee54d5002ae501a80ea32bbcbc6b78bc18f35ed57535825a9b04382e78ce9e70
- Waveform: [results/20261226T062350Z-424f4bf2/waveforms/main/dut-13.fst](../results/20261226T062350Z-424f4bf2/waveforms/main/dut-13.fst); DUT: class: DUTLoadUnitS0; source: /home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/dut/LoadUnitS0/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027964852983132005 | not recorded |
| call | passed | 0.1876103449612856 | not recorded |
| teardown | passed | 0.050850787200033665 | not recorded |

</details>

<a id="case-45"></a>

<details><summary>C45 · PASS · tests/test&#95;scenario&#95;implementation.py::test&#95;scenario&#95;s&#95;perf</summary>

- selftest: false; roles: —; scenario tags: S-PERF
- declared_native_seed: 728037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS0; source: /home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/dut/LoadUnitS0/&#95;&#95;init&#95;&#95;.py; matching build IDs: ee54d5002ae501a80ea32bbcbc6b78bc18f35ed57535825a9b04382e78ce9e70
- Waveform: [results/20261226T062350Z-424f4bf2/waveforms/main/dut-27.fst](../results/20261226T062350Z-424f4bf2/waveforms/main/dut-27.fst); DUT: class: DUTLoadUnitS0; source: /home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/dut/LoadUnitS0/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03022591513581574 | not recorded |
| call | passed | 0.19585199793800712 | not recorded |
| teardown | passed | 0.041887833969667554 | not recorded |

</details>

<a id="case-46"></a>

<details><summary>C46 · PASS · tests/test&#95;scenario&#95;implementation.py::test&#95;scenario&#95;s&#95;reg&#95;pipeout</summary>

- selftest: false; roles: —; scenario tags: S-REG-PIPEOUT
- declared_native_seed: 728037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS0; source: /home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/dut/LoadUnitS0/&#95;&#95;init&#95;&#95;.py; matching build IDs: ee54d5002ae501a80ea32bbcbc6b78bc18f35ed57535825a9b04382e78ce9e70
- Waveform: [results/20261226T062350Z-424f4bf2/waveforms/main/dut-26.fst](../results/20261226T062350Z-424f4bf2/waveforms/main/dut-26.fst); DUT: class: DUTLoadUnitS0; source: /home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/dut/LoadUnitS0/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02925350097939372 | not recorded |
| call | passed | 0.17956994683481753 | not recorded |
| teardown | passed | 0.042473223991692066 | not recorded |

</details>

<a id="case-47"></a>

<details><summary>C47 · PASS · tests/test&#95;scenario&#95;implementation.py::test&#95;scenario&#95;s&#95;tlb&#95;fields</summary>

- selftest: false; roles: —; scenario tags: S-TLB-FIELDS
- declared_native_seed: 728037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS0; source: /home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/dut/LoadUnitS0/&#95;&#95;init&#95;&#95;.py; matching build IDs: ee54d5002ae501a80ea32bbcbc6b78bc18f35ed57535825a9b04382e78ce9e70
- Waveform: [results/20261226T062350Z-424f4bf2/waveforms/main/dut-20.fst](../results/20261226T062350Z-424f4bf2/waveforms/main/dut-20.fst); DUT: class: DUTLoadUnitS0; source: /home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/dut/LoadUnitS0/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.029657346196472645 | not recorded |
| call | passed | 0.22006265679374337 | not recorded |
| teardown | passed | 0.043308686930686235 | not recorded |

</details>

<a id="case-48"></a>

<details><summary>C48 · PASS · tests/test&#95;scenario&#95;implementation.py::test&#95;scenario&#95;s&#95;tlb&#95;req</summary>

- selftest: false; roles: —; scenario tags: S-TLB-REQ
- declared_native_seed: 728037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS0; source: /home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/dut/LoadUnitS0/&#95;&#95;init&#95;&#95;.py; matching build IDs: ee54d5002ae501a80ea32bbcbc6b78bc18f35ed57535825a9b04382e78ce9e70
- Waveform: [results/20261226T062350Z-424f4bf2/waveforms/main/dut-19.fst](../results/20261226T062350Z-424f4bf2/waveforms/main/dut-19.fst); DUT: class: DUTLoadUnitS0; source: /home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/dut/LoadUnitS0/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.028959906892850995 | not recorded |
| call | passed | 0.13312102481722832 | not recorded |
| teardown | passed | 0.04216424818150699 | not recorded |

</details>

<a id="case-49"></a>

<details><summary>C49 · PASS · tests/test&#95;scenario&#95;implementation.py::test&#95;scenario&#95;s&#95;wakeup</summary>

- selftest: false; roles: —; scenario tags: S-WAKEUP
- declared_native_seed: 728037; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS0; source: /home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/dut/LoadUnitS0/&#95;&#95;init&#95;&#95;.py; matching build IDs: ee54d5002ae501a80ea32bbcbc6b78bc18f35ed57535825a9b04382e78ce9e70
- Waveform: [results/20261226T062350Z-424f4bf2/waveforms/main/dut-25.fst](../results/20261226T062350Z-424f4bf2/waveforms/main/dut-25.fst); DUT: class: DUTLoadUnitS0; source: /home/piyan/XS/workspace/output/task-000043/workspace/ut&#95;project/dut/LoadUnitS0/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.029081546002998948 | not recorded |
| call | passed | 0.28992779296822846 | not recorded |
| teardown | passed | 0.04173732199706137 | not recorded |

</details>

### Run provenance and original artifacts

- Recorded runtime: python: /home/piyan/.venvs/ucagent/bin/python; toffee&#95;module: /home/piyan/.venvs/ucagent/lib/python3.12/site-packages/toffee/&#95;&#95;init&#95;&#95;.py; toffee&#95;version: 2.4.1; xcomm&#95;version: 2.1.0
- Recorded selection: keyword: ; markers: ; targets: tests
- Recorded exit code: 0 (not a hardware verdict)
- Source-map identity: files: 56; sha256: bbe788474307a4f93e16d68dfb90dca6e61a7e247cf53622a7a5737096375ec1
- Receipt signature: 179465d45ca569a92500da6259c8ff5307094034b7daef36c82feb3ba75279dc

The receipt and manifest retain source hashes and build identities. Equal requested or declared seeds do not establish identical native stimulus across versions.

- [results/20261226T062350Z-424f4bf2/cases.json](../results/20261226T062350Z-424f4bf2/cases.json)
- [results/20261226T062350Z-424f4bf2/junit.xml](../results/20261226T062350Z-424f4bf2/junit.xml)
- [results/20261226T062350Z-424f4bf2/manifest.json](../results/20261226T062350Z-424f4bf2/manifest.json)
- [results/20261226T062350Z-424f4bf2/receipt.json](../results/20261226T062350Z-424f4bf2/receipt.json)
- [results/20261226T062350Z-424f4bf2/stderr.log](../results/20261226T062350Z-424f4bf2/stderr.log)
- [results/20261226T062350Z-424f4bf2/stdout.log](../results/20261226T062350Z-424f4bf2/stdout.log)

<!-- toffee-ut-summary:end -->
