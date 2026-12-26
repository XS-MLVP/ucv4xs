
# Verification report

## 当前结论

本轮交付基于当前已签名全量 results/20261225T122508Z-e7366ff3（full_selection=true，requested/declared seed=751332，构建 ID 2b605cc840ed4e30821330186cfcdf54bf6f6ba565f18f169e93caa6dba5c9e7，源文件哈希与当前工作区一致）。60 个 pytest 节点全部 PASS（48 个功能候选节点 + 12 个 selftest/设施节点），0 FAIL/ERROR，0 UNCERTAIN，无失败 nodeid（含 selftest），因此不建立 docs/bugs/open/ 下的 CASE 报告，也不制造缺陷报告；docs/bugs/ 仅有 issue_template.md。但交付状态仍为 INCOMPLETE：全部 10 条 requirement 为 inferred/open（derive 模式无可引用的 confirmed 独立输入文档），本报告不等同于硬件验收通过。

## 实际验收范围

已执行全量选择 60/60：覆盖 41 个 active 场景（tests/test_api_functional.py 的 41 个 API 功能节点）与 7 个约束随机节点（tests/test_random_functional.py），外加 12 个 selftest/envcheck/model 自检节点。

已核对独立判据与完成义务：逐笔已接受读的 4-way 码字与独立 model.encode_tag 线性 XOR / 显式输入历史比较、MBIST ack 时序与 outdata 选择、env.finish 有界结清；不把 exit code 0、覆盖命中或声明 seed 当作 PASS 证明（原生 seed 记录为 declared_native_seed=751332）。

## 已知 gap 与残余

未执行/未纳入功能通过：7 个 deferred 场景（S-RST-INFLIGHT-READ、S-RST-INFLIGHT-WRITE、S-RST-INFLIGHT-MBIST、S-MUTEX-PORT0-2-READY、S-MUTEX-RESP-VALID、S-ECC-ORACLE-CONFIRM、S-MBIST-CONCURRENT）与 2 个 out-of-domain 场景（S-MBIST-ILLEGAL-ARRAY、S-MBIST-DFT-CTRL）。

全部 10 条 requirements（DTA-CLK-RST、DTA-RESET、DTA-RESET-INFLIGHT、DTA-READ-REP、DTA-SET-ADDR、DTA-WAY-MASK、DTA-RW-MUTEX、DTA-WAR-VIS、DTA-ECC、DTA-MBIST）仍为 inferred/open；未确认项包括 DTA-RESET-INFLIGHT 边界、OBS-READY-0..2、OBS-RSP-VALID、OBS-ECC-FORMULA、OBS-MBIST-ADDR/VIS/CONCURRENT、DTA-FP-008 的 2 vs 3 拍 MBIST 读延迟冲突、OBS-READ-WAYEN / OBS-WRITE-READY-VADDR / OBS-DFT-CTRL。

14 项静态候选见 reviews/DuplicatedTagArray-static-review.md：无 rtl 确认项（12 unconfirmed、1 ruled-out、1 out-of-domain），无对应失败节点，不建 CASE。

## 覆盖状态

功能覆盖：已要求、已采集、已复核；functional-coverage.json 顶层 coverage=100%、covered=true，5 个功能组 dta.reset、dta.read、dta.write、dta.conflict、dta.mbist 与 port_way_cross、array_operation_cross 均 100%（open/deferred 表征点保持 weight=0，不计入达标）。

原生覆盖：已采集、已复核；line 66/68（原始 97.06%，有效 100%，2 个 justified 点为生成测试顶层 ut_project/dut/DuplicatedTagArray/DuplicatedTagArray_top.sv:217-218 的 DPI finish 胶水，不属受验 RTL 合同）、branch 24/24（100%）、toggle 8749/8749（100%）；review state=complete，uncovered_total=0，阈值均 met（见 reviews/DuplicatedTagArray-stage-evidence.md）。

## 设施状态与证据边界

构建成功（ut_project/results/build-20261225T102647Z-3d8faa7e/build.json），真实 Verilator DUT DUTDuplicatedTagArray 与 fixture 已接通，selftest/envcheck/model 自检 12/12 PASS，当前全量无设施失败。

本轮全量未录制 DUT 波形（各用例 waveform_errors 记录 "Native DUT produced no waveform; check trace build and registration before simulation"）；因无失败节点与缺陷报告，本轮不引用波形证据，静态候选与未确认项保持证据边界。

## 下一步

请设计 owner 提供独立签核规格与字段定义（尤其 ECC 多项式与校验矩阵、MBIST 读延迟与 addr 路径、复位在途取消边界、端口 0..2 ready 与响应 valid 观察点），确认后更新 requirement/coverage 并复验受影响场景。

对 deferred/out-of-domain 项在合同确认前不转为 PASS；若后续出现失败节点，再按 docs/bugs/issue_template.md 逐例发布到 docs/bugs/open/BUG-...-CASE-.../report.md。




<!-- toffee-ut-summary:start -->

## ToffeeUT result

**Delivery status: INCOMPLETE**

- Run: [results/20261225T122508Z-e7366ff3](../results/20261225T122508Z-e7366ff3)
- Full selection: true; requested seed: 751332
- Full machine evidence: [delivery-summary.json](delivery-summary.json)

Counts are exact pytest nodeids. Non-selftest means functional-candidate selection, not proof of implementation or checking. Exit code 0 and coverage hits are not hardware PASS.

| Case population | Total | Raw outcomes |
|---|---:|---|
| all | 60 | PASS: 60 |
| functional | 48 | PASS: 48 |
| selftest | 12 | PASS: 12 |

### Scope and evidence gaps

- Unconfirmed requirements: DTA-CLK-RST, DTA-RESET, DTA-RESET-INFLIGHT, DTA-READ-REP, DTA-SET-ADDR, DTA-WAY-MASK, DTA-RW-MUTEX, DTA-WAR-VIS, DTA-ECC, DTA-MBIST
- Scope exclusions: S-RST-INFLIGHT-READ, S-RST-INFLIGHT-WRITE, S-RST-INFLIGHT-MBIST, S-MUTEX-PORT0-2-READY, S-MUTEX-RESP-VALID, S-ECC-ORACLE-CONFIRM, S-MBIST-CONCURRENT, S-MBIST-ILLEGAL-ARRAY, S-MBIST-DFT-CTRL, static:S-MBIST-ADDR, static:S-MBIST-VIS, static:S-MBIST-CONC, static:S-MBIST-SCAN-PREEMPT, static:S-MBIST-REQ-LEVEL, static:S-MBIST-RE-AND-WE, static:S-MBIST-READ-LAT, static:S-MBIST-ILLEGAL-STALE, static:S-SCAN-WRITE-DROP, static:S-RESET-INFLIGHT-UNRESET, static:S-READY-PORT0-2, static:S-ECC-BASIS, static:S-READ-WAYEN-TRIM
- Static candidates: id: S-MBIST-ADDR; source: DuplicatedTagArray/SRAMTemplate&#95;278.sv; status: unconfirmed, id: S-MBIST-VIS; source: DuplicatedTagArray/MbistPipeDcacheTag.sv; status: unconfirmed, id: S-MBIST-CONC; source: DuplicatedTagArray/SRAMTemplate&#95;278.sv; status: unconfirmed, id: S-MBIST-SCAN-PREEMPT; source: DuplicatedTagArray/SRAMTemplate&#95;278.sv; status: unconfirmed, id: S-MBIST-REQ-LEVEL; source: DuplicatedTagArray/MbistPipeDcacheTag.sv; status: unconfirmed, id: S-MBIST-RE-AND-WE; source: DuplicatedTagArray/SRAMTemplate&#95;278.sv; status: unconfirmed, id: S-MBIST-READ-LAT; source: DuplicatedTagArray/SRAMTemplate&#95;278.sv; status: unconfirmed, id: S-MBIST-ILLEGAL-STALE; source: DuplicatedTagArray/MbistPipeDcacheTag.sv; status: out-of-domain, id: S-SCAN-WRITE-DROP; source: DuplicatedTagArray/TagSRAMBank.sv; status: unconfirmed, id: S-RESET-INFLIGHT-UNRESET; source: DuplicatedTagArray/TagSRAMBank.sv; status: unconfirmed, id: S-RESP-WRITE-POLLUTE; source: DuplicatedTagArray/array&#95;256x86.sv; status: ruled-out, id: S-READY-PORT0-2; source: DuplicatedTagArray/DuplicatedTagArray.sv; status: unconfirmed, id: S-ECC-BASIS; source: DuplicatedTagArray/DuplicatedTagArray.sv; status: unconfirmed, id: S-READ-WAYEN-TRIM; source: DuplicatedTagArray/TagArray.scala; status: unconfirmed

Functional coverage target met: true. Native coverage required: true; review state: complete.

| Native metric | Collection | Hit / found | Zero points | Raw | Effective | Justified | Optional gaps | Target |
|---|---|---:|---:|---:|---:|---:|---:|---|
| line | collected | 66 / 68 | 2 | 97.06% | 100.00% | 2 | 0 | 99% (met) |
| branch | collected | 24 / 24 | 0 | 100.00% | 100.00% | 0 | 0 | 99% (met) |
| toggle | collected | 8749 / 8749 | 0 | 100.00% | 100.00% | 0 | 0 | 90% (met) |

Coverage artifacts: [/home/piyan/XS/workspace/output/task-000001/workspace/ut&#95;project/results/20261225T122508Z-e7366ff3/functional-coverage.json](../results/20261225T122508Z-e7366ff3/functional-coverage.json); [/home/piyan/XS/workspace/output/task-000001/workspace/ut&#95;project/results/20261225T122508Z-e7366ff3/coverage.html](../results/20261225T122508Z-e7366ff3/coverage.html); [/home/piyan/XS/workspace/output/task-000001/workspace/ut&#95;project/results/20261225T122508Z-e7366ff3/native/2b605cc840ed4e30821330186cfcdf54bf6f6ba565f18f169e93caa6dba5c9e7/coverage.dat](../results/20261225T122508Z-e7366ff3/native/2b605cc840ed4e30821330186cfcdf54bf6f6ba565f18f169e93caa6dba5c9e7/coverage.dat)

### Scenario-to-case traceability

Each row is a planned contract. Matches are non-selftest cases with a tagged, passed/failed call phase, not proof of native execution or field checking. Raw outcomes are not requirement verdicts; rows can share nodeids.

Maintained contracts: [design](spec/design/DuplicatedTagArray.md); [verification](spec/verification/DuplicatedTagArray.md); [manual reviews](reviews).

| Scenario | Requirement / basis | Source | Scope / reason | Call-phase cases | Raw outcomes |
|---|---|---|---|---|---|
| S-CLK-RST-ASYNC | DTA-CLK-RST / inferred | [DuplicatedTagArray/design&#95;&#95;functional-points-duplicated-tag-array.md&#35;DTA-FP-001; DuplicatedTagArray/DuplicatedTagArray.sv:2-4,188-493; DuplicatedTagArray/TagSRAMBank.sv:78-88; DuplicatedTagArray/SRAMTemplate&#95;278.sv:97-106; DuplicatedTagArray/MbistPipeDcacheTag.sv:188-215](../../DuplicatedTagArray/design__functional-points-duplicated-tag-array.md#DTA-FP-001%3B%20DuplicatedTagArray%2FDuplicatedTagArray.sv%3A2-4%2C188-493%3B%20DuplicatedTagArray%2FTagSRAMBank.sv%3A78-88%3B%20DuplicatedTagArray%2FSRAMTemplate_278.sv%3A97-106%3B%20DuplicatedTagArray%2FMbistPipeDcacheTag.sv%3A188-215) | active | [C5](#case-5) | PASS: 1 |
| S-CLK-RST-READY-MASK | DTA-CLK-RST / inferred | [DuplicatedTagArray/design&#95;&#95;functional-points-duplicated-tag-array.md&#35;DTA-FP-001; DuplicatedTagArray/DuplicatedTagArray.sv:2-4,188-493; DuplicatedTagArray/TagSRAMBank.sv:78-88; DuplicatedTagArray/SRAMTemplate&#95;278.sv:97-106; DuplicatedTagArray/MbistPipeDcacheTag.sv:188-215](../../DuplicatedTagArray/design__functional-points-duplicated-tag-array.md#DTA-FP-001%3B%20DuplicatedTagArray%2FDuplicatedTagArray.sv%3A2-4%2C188-493%3B%20DuplicatedTagArray%2FTagSRAMBank.sv%3A78-88%3B%20DuplicatedTagArray%2FSRAMTemplate_278.sv%3A97-106%3B%20DuplicatedTagArray%2FMbistPipeDcacheTag.sv%3A188-215) | active | [C6](#case-6) | PASS: 1 |
| S-ECC-LINEARITY | DTA-ECC / inferred | [DuplicatedTagArray/design&#95;&#95;functional-points-duplicated-tag-array.md&#35;DTA-FP-007; DuplicatedTagArray/DuplicatedTagArray.sv:122-169,202-215,283-296,364-377,445-458](../../DuplicatedTagArray/design__functional-points-duplicated-tag-array.md#DTA-FP-007%3B%20DuplicatedTagArray%2FDuplicatedTagArray.sv%3A122-169%2C202-215%2C283-296%2C364-377%2C445-458) | active | [C10](#case-10), [C55](#case-55) | PASS: 2 |
| S-ECC-LOCATION-INVARIANT | DTA-ECC / inferred | [DuplicatedTagArray/design&#95;&#95;functional-points-duplicated-tag-array.md&#35;DTA-FP-007; DuplicatedTagArray/DuplicatedTagArray.sv:122-169,202-215,283-296,364-377,445-458](../../DuplicatedTagArray/design__functional-points-duplicated-tag-array.md#DTA-FP-007%3B%20DuplicatedTagArray%2FDuplicatedTagArray.sv%3A122-169%2C202-215%2C283-296%2C364-377%2C445-458) | active | [C9](#case-9) | PASS: 1 |
| S-ECC-MULTI-BIT | DTA-ECC / inferred | [DuplicatedTagArray/design&#95;&#95;functional-points-duplicated-tag-array.md&#35;DTA-FP-007; DuplicatedTagArray/DuplicatedTagArray.sv:122-169,202-215,283-296,364-377,445-458](../../DuplicatedTagArray/design__functional-points-duplicated-tag-array.md#DTA-FP-007%3B%20DuplicatedTagArray%2FDuplicatedTagArray.sv%3A122-169%2C202-215%2C283-296%2C364-377%2C445-458) | active | [C11](#case-11), [C56](#case-56) | PASS: 2 |
| S-ECC-ORACLE-CONFIRM | DTA-ECC / inferred | [DuplicatedTagArray/design&#95;&#95;functional-points-duplicated-tag-array.md&#35;DTA-FP-007; DuplicatedTagArray/DuplicatedTagArray.sv:122-169,202-215,283-296,364-377,445-458](../../DuplicatedTagArray/design__functional-points-duplicated-tag-array.md#DTA-FP-007%3B%20DuplicatedTagArray%2FDuplicatedTagArray.sv%3A122-169%2C202-215%2C283-296%2C364-377%2C445-458) | deferred / OBS-ECC-FORMULA：独立 SECDED 编码规格未提供，绝对编码公式正确性无独立判据。 | No matching call-phase candidates recorded | — |
| S-ECC-SINGLE-BIT | DTA-ECC / inferred | [DuplicatedTagArray/design&#95;&#95;functional-points-duplicated-tag-array.md&#35;DTA-FP-007; DuplicatedTagArray/DuplicatedTagArray.sv:122-169,202-215,283-296,364-377,445-458](../../DuplicatedTagArray/design__functional-points-duplicated-tag-array.md#DTA-FP-007%3B%20DuplicatedTagArray%2FDuplicatedTagArray.sv%3A122-169%2C202-215%2C283-296%2C364-377%2C445-458) | active | [C8](#case-8) | PASS: 1 |
| S-ECC-ZERO-TAG | DTA-ECC / inferred | [DuplicatedTagArray/design&#95;&#95;functional-points-duplicated-tag-array.md&#35;DTA-FP-007; DuplicatedTagArray/DuplicatedTagArray.sv:122-169,202-215,283-296,364-377,445-458](../../DuplicatedTagArray/design__functional-points-duplicated-tag-array.md#DTA-FP-007%3B%20DuplicatedTagArray%2FDuplicatedTagArray.sv%3A122-169%2C202-215%2C283-296%2C364-377%2C445-458) | active | [C12](#case-12) | PASS: 1 |
| S-MBIST-ACK-TIMING | DTA-MBIST / inferred | [DuplicatedTagArray/design&#95;&#95;functional-points-duplicated-tag-array.md&#35;DTA-FP-008; DuplicatedTagArray/MbistPipeDcacheTag.sv:150-215,256-331; DuplicatedTagArray/SRAMTemplate&#95;278.sv:81-157; DuplicatedTagArray/DuplicatedTagArray.sv:494-588](../../DuplicatedTagArray/design__functional-points-duplicated-tag-array.md#DTA-FP-008%3B%20DuplicatedTagArray%2FMbistPipeDcacheTag.sv%3A150-215%2C256-331%3B%20DuplicatedTagArray%2FSRAMTemplate_278.sv%3A81-157%3B%20DuplicatedTagArray%2FDuplicatedTagArray.sv%3A494-588) | active | [C13](#case-13) | PASS: 1 |
| S-MBIST-ADDR-PATH | DTA-MBIST / inferred | [DuplicatedTagArray/design&#95;&#95;functional-points-duplicated-tag-array.md&#35;DTA-FP-008; DuplicatedTagArray/MbistPipeDcacheTag.sv:150-215,256-331; DuplicatedTagArray/SRAMTemplate&#95;278.sv:81-157; DuplicatedTagArray/DuplicatedTagArray.sv:494-588](../../DuplicatedTagArray/design__functional-points-duplicated-tag-array.md#DTA-FP-008%3B%20DuplicatedTagArray%2FMbistPipeDcacheTag.sv%3A150-215%2C256-331%3B%20DuplicatedTagArray%2FSRAMTemplate_278.sv%3A81-157%3B%20DuplicatedTagArray%2FDuplicatedTagArray.sv%3A494-588) | active | [C14](#case-14) | PASS: 1 |
| S-MBIST-ALL-BROADCAST | DTA-MBIST / inferred | [DuplicatedTagArray/design&#95;&#95;functional-points-duplicated-tag-array.md&#35;DTA-FP-008; DuplicatedTagArray/MbistPipeDcacheTag.sv:150-215,256-331; DuplicatedTagArray/SRAMTemplate&#95;278.sv:81-157; DuplicatedTagArray/DuplicatedTagArray.sv:494-588](../../DuplicatedTagArray/design__functional-points-duplicated-tag-array.md#DTA-FP-008%3B%20DuplicatedTagArray%2FMbistPipeDcacheTag.sv%3A150-215%2C256-331%3B%20DuplicatedTagArray%2FSRAMTemplate_278.sv%3A81-157%3B%20DuplicatedTagArray%2FDuplicatedTagArray.sv%3A494-588) | active | [C15](#case-15) | PASS: 1 |
| S-MBIST-BE-MASK | DTA-MBIST / inferred | [DuplicatedTagArray/design&#95;&#95;functional-points-duplicated-tag-array.md&#35;DTA-FP-008; DuplicatedTagArray/MbistPipeDcacheTag.sv:150-215,256-331; DuplicatedTagArray/SRAMTemplate&#95;278.sv:81-157; DuplicatedTagArray/DuplicatedTagArray.sv:494-588](../../DuplicatedTagArray/design__functional-points-duplicated-tag-array.md#DTA-FP-008%3B%20DuplicatedTagArray%2FMbistPipeDcacheTag.sv%3A150-215%2C256-331%3B%20DuplicatedTagArray%2FSRAMTemplate_278.sv%3A81-157%3B%20DuplicatedTagArray%2FDuplicatedTagArray.sv%3A494-588) | active | [C16](#case-16), [C57](#case-57) | PASS: 2 |
| S-MBIST-CONCURRENT | DTA-MBIST / inferred | [DuplicatedTagArray/design&#95;&#95;functional-points-duplicated-tag-array.md&#35;DTA-FP-008; DuplicatedTagArray/MbistPipeDcacheTag.sv:150-215,256-331; DuplicatedTagArray/SRAMTemplate&#95;278.sv:81-157; DuplicatedTagArray/DuplicatedTagArray.sv:494-588](../../DuplicatedTagArray/design__functional-points-duplicated-tag-array.md#DTA-FP-008%3B%20DuplicatedTagArray%2FMbistPipeDcacheTag.sv%3A150-215%2C256-331%3B%20DuplicatedTagArray%2FSRAMTemplate_278.sv%3A81-157%3B%20DuplicatedTagArray%2FDuplicatedTagArray.sv%3A494-588) | deferred / OBS-MBIST-CONCURRENT：MBIST 与功能事务并发规则未定义，合法域暂按互斥组织。 | No matching call-phase candidates recorded | — |
| S-MBIST-DFT-CTRL | DTA-MBIST / inferred | [DuplicatedTagArray/design&#95;&#95;functional-points-duplicated-tag-array.md&#35;DTA-FP-008; DuplicatedTagArray/MbistPipeDcacheTag.sv:150-215,256-331; DuplicatedTagArray/SRAMTemplate&#95;278.sv:81-157; DuplicatedTagArray/DuplicatedTagArray.sv:494-588](../../DuplicatedTagArray/design__functional-points-duplicated-tag-array.md#DTA-FP-008%3B%20DuplicatedTagArray%2FMbistPipeDcacheTag.sv%3A150-215%2C256-331%3B%20DuplicatedTagArray%2FSRAMTemplate_278.sv%3A81-157%3B%20DuplicatedTagArray%2FDuplicatedTagArray.sv%3A494-588) | out-of-domain / OBS-DFT-CTRL：功能模式下 sigFromSrams&#95;bore&#95;&#42; 应恒 0，非零门控/ram&#95;hold 行为属 DFT 范围外残余。 | No matching call-phase candidates recorded | — |
| S-MBIST-ILLEGAL-ARRAY | DTA-MBIST / inferred | [DuplicatedTagArray/design&#95;&#95;functional-points-duplicated-tag-array.md&#35;DTA-FP-008; DuplicatedTagArray/MbistPipeDcacheTag.sv:150-215,256-331; DuplicatedTagArray/SRAMTemplate&#95;278.sv:81-157; DuplicatedTagArray/DuplicatedTagArray.sv:494-588](../../DuplicatedTagArray/design__functional-points-duplicated-tag-array.md#DTA-FP-008%3B%20DuplicatedTagArray%2FMbistPipeDcacheTag.sv%3A150-215%2C256-331%3B%20DuplicatedTagArray%2FSRAMTemplate_278.sv%3A81-157%3B%20DuplicatedTagArray%2FDuplicatedTagArray.sv%3A494-588) | out-of-domain / bore&#95;array 超出合法范围 0x20..0x27 且 all=0，不属本 DUT 合法功能输入域；RTL 现象仅记录。 | No matching call-phase candidates recorded | — |
| S-MBIST-OUTDATA-SELECT | DTA-MBIST / inferred | [DuplicatedTagArray/design&#95;&#95;functional-points-duplicated-tag-array.md&#35;DTA-FP-008; DuplicatedTagArray/MbistPipeDcacheTag.sv:150-215,256-331; DuplicatedTagArray/SRAMTemplate&#95;278.sv:81-157; DuplicatedTagArray/DuplicatedTagArray.sv:494-588](../../DuplicatedTagArray/design__functional-points-duplicated-tag-array.md#DTA-FP-008%3B%20DuplicatedTagArray%2FMbistPipeDcacheTag.sv%3A150-215%2C256-331%3B%20DuplicatedTagArray%2FSRAMTemplate_278.sv%3A81-157%3B%20DuplicatedTagArray%2FDuplicatedTagArray.sv%3A494-588) | active | [C17](#case-17), [C58](#case-58) | PASS: 2 |
| S-MBIST-READ-LATENCY | DTA-MBIST / inferred | [DuplicatedTagArray/design&#95;&#95;functional-points-duplicated-tag-array.md&#35;DTA-FP-008; DuplicatedTagArray/MbistPipeDcacheTag.sv:150-215,256-331; DuplicatedTagArray/SRAMTemplate&#95;278.sv:81-157; DuplicatedTagArray/DuplicatedTagArray.sv:494-588](../../DuplicatedTagArray/design__functional-points-duplicated-tag-array.md#DTA-FP-008%3B%20DuplicatedTagArray%2FMbistPipeDcacheTag.sv%3A150-215%2C256-331%3B%20DuplicatedTagArray%2FSRAMTemplate_278.sv%3A81-157%3B%20DuplicatedTagArray%2FDuplicatedTagArray.sv%3A494-588) | active | [C18](#case-18) | PASS: 1 |
| S-MBIST-UNSELECTED-BANK | DTA-MBIST / inferred | [DuplicatedTagArray/design&#95;&#95;functional-points-duplicated-tag-array.md&#35;DTA-FP-008; DuplicatedTagArray/MbistPipeDcacheTag.sv:150-215,256-331; DuplicatedTagArray/SRAMTemplate&#95;278.sv:81-157; DuplicatedTagArray/DuplicatedTagArray.sv:494-588](../../DuplicatedTagArray/design__functional-points-duplicated-tag-array.md#DTA-FP-008%3B%20DuplicatedTagArray%2FMbistPipeDcacheTag.sv%3A150-215%2C256-331%3B%20DuplicatedTagArray%2FSRAMTemplate_278.sv%3A81-157%3B%20DuplicatedTagArray%2FDuplicatedTagArray.sv%3A494-588) | active | [C19](#case-19) | PASS: 1 |
| S-MBIST-VIS-CROSSPORT | DTA-MBIST / inferred | [DuplicatedTagArray/design&#95;&#95;functional-points-duplicated-tag-array.md&#35;DTA-FP-008; DuplicatedTagArray/MbistPipeDcacheTag.sv:150-215,256-331; DuplicatedTagArray/SRAMTemplate&#95;278.sv:81-157; DuplicatedTagArray/DuplicatedTagArray.sv:494-588](../../DuplicatedTagArray/design__functional-points-duplicated-tag-array.md#DTA-FP-008%3B%20DuplicatedTagArray%2FMbistPipeDcacheTag.sv%3A150-215%2C256-331%3B%20DuplicatedTagArray%2FSRAMTemplate_278.sv%3A81-157%3B%20DuplicatedTagArray%2FDuplicatedTagArray.sv%3A494-588) | active | [C20](#case-20) | PASS: 1 |
| S-MBIST-WRITE-READ-RAW | DTA-MBIST / inferred | [DuplicatedTagArray/design&#95;&#95;functional-points-duplicated-tag-array.md&#35;DTA-FP-008; DuplicatedTagArray/MbistPipeDcacheTag.sv:150-215,256-331; DuplicatedTagArray/SRAMTemplate&#95;278.sv:81-157; DuplicatedTagArray/DuplicatedTagArray.sv:494-588](../../DuplicatedTagArray/design__functional-points-duplicated-tag-array.md#DTA-FP-008%3B%20DuplicatedTagArray%2FMbistPipeDcacheTag.sv%3A150-215%2C256-331%3B%20DuplicatedTagArray%2FSRAMTemplate_278.sv%3A81-157%3B%20DuplicatedTagArray%2FDuplicatedTagArray.sv%3A494-588) | active | [C21](#case-21), [C59](#case-59) | PASS: 2 |
| S-MUTEX-PORT0-2-READY | DTA-RW-MUTEX / inferred | [DuplicatedTagArray/design&#95;&#95;functional-points-duplicated-tag-array.md&#35;DTA-FP-005; DuplicatedTagArray/TagSRAMBank.sv:79-80,112-140; DuplicatedTagArray/SRAMTemplate&#95;278.sv:90-96; DuplicatedTagArray/TagArray.sv:5,56,87; DuplicatedTagArray/DuplicatedTagArray.sv:188-493](../../DuplicatedTagArray/design__functional-points-duplicated-tag-array.md#DTA-FP-005%3B%20DuplicatedTagArray%2FTagSRAMBank.sv%3A79-80%2C112-140%3B%20DuplicatedTagArray%2FSRAMTemplate_278.sv%3A90-96%3B%20DuplicatedTagArray%2FTagArray.sv%3A5%2C56%2C87%3B%20DuplicatedTagArray%2FDuplicatedTagArray.sv%3A188-493) | deferred / OBS-READY-0..2：顶层仅导出 io&#95;read&#95;3&#95;ready，端口 0..2 ready 未导出，无法直接观察。 | No matching call-phase candidates recorded | — |
| S-MUTEX-READ-ONLY | DTA-RW-MUTEX / inferred | [DuplicatedTagArray/design&#95;&#95;functional-points-duplicated-tag-array.md&#35;DTA-FP-005; DuplicatedTagArray/TagSRAMBank.sv:79-80,112-140; DuplicatedTagArray/SRAMTemplate&#95;278.sv:90-96; DuplicatedTagArray/TagArray.sv:5,56,87; DuplicatedTagArray/DuplicatedTagArray.sv:188-493](../../DuplicatedTagArray/design__functional-points-duplicated-tag-array.md#DTA-FP-005%3B%20DuplicatedTagArray%2FTagSRAMBank.sv%3A79-80%2C112-140%3B%20DuplicatedTagArray%2FSRAMTemplate_278.sv%3A90-96%3B%20DuplicatedTagArray%2FTagArray.sv%3A5%2C56%2C87%3B%20DuplicatedTagArray%2FDuplicatedTagArray.sv%3A188-493) | active | [C25](#case-25) | PASS: 1 |
| S-MUTEX-RESP-VALID | DTA-RW-MUTEX / inferred | [DuplicatedTagArray/design&#95;&#95;functional-points-duplicated-tag-array.md&#35;DTA-FP-005; DuplicatedTagArray/TagSRAMBank.sv:79-80,112-140; DuplicatedTagArray/SRAMTemplate&#95;278.sv:90-96; DuplicatedTagArray/TagArray.sv:5,56,87; DuplicatedTagArray/DuplicatedTagArray.sv:188-493](../../DuplicatedTagArray/design__functional-points-duplicated-tag-array.md#DTA-FP-005%3B%20DuplicatedTagArray%2FTagSRAMBank.sv%3A79-80%2C112-140%3B%20DuplicatedTagArray%2FSRAMTemplate_278.sv%3A90-96%3B%20DuplicatedTagArray%2FTagArray.sv%3A5%2C56%2C87%3B%20DuplicatedTagArray%2FDuplicatedTagArray.sv%3A188-493) | deferred / OBS-RSP-VALID：io&#95;resp 无 valid 导出，无法直接观察响应有效拍。 | No matching call-phase candidates recorded | — |
| S-MUTEX-SAME-CYCLE-RW | DTA-RW-MUTEX / inferred | [DuplicatedTagArray/design&#95;&#95;functional-points-duplicated-tag-array.md&#35;DTA-FP-005; DuplicatedTagArray/TagSRAMBank.sv:79-80,112-140; DuplicatedTagArray/SRAMTemplate&#95;278.sv:90-96; DuplicatedTagArray/TagArray.sv:5,56,87; DuplicatedTagArray/DuplicatedTagArray.sv:188-493](../../DuplicatedTagArray/design__functional-points-duplicated-tag-array.md#DTA-FP-005%3B%20DuplicatedTagArray%2FTagSRAMBank.sv%3A79-80%2C112-140%3B%20DuplicatedTagArray%2FSRAMTemplate_278.sv%3A90-96%3B%20DuplicatedTagArray%2FTagArray.sv%3A5%2C56%2C87%3B%20DuplicatedTagArray%2FDuplicatedTagArray.sv%3A188-493) | active | [C31](#case-31) | PASS: 1 |
| S-MUTEX-SCAN-BLOCK | DTA-RW-MUTEX / inferred | [DuplicatedTagArray/design&#95;&#95;functional-points-duplicated-tag-array.md&#35;DTA-FP-005; DuplicatedTagArray/TagSRAMBank.sv:79-80,112-140; DuplicatedTagArray/SRAMTemplate&#95;278.sv:90-96; DuplicatedTagArray/TagArray.sv:5,56,87; DuplicatedTagArray/DuplicatedTagArray.sv:188-493](../../DuplicatedTagArray/design__functional-points-duplicated-tag-array.md#DTA-FP-005%3B%20DuplicatedTagArray%2FTagSRAMBank.sv%3A79-80%2C112-140%3B%20DuplicatedTagArray%2FSRAMTemplate_278.sv%3A90-96%3B%20DuplicatedTagArray%2FTagArray.sv%3A5%2C56%2C87%3B%20DuplicatedTagArray%2FDuplicatedTagArray.sv%3A188-493) | active | [C32](#case-32) | PASS: 1 |
| S-MUTEX-WRITE-HOLD-LEVEL | DTA-RW-MUTEX / inferred | [DuplicatedTagArray/design&#95;&#95;functional-points-duplicated-tag-array.md&#35;DTA-FP-005; DuplicatedTagArray/TagSRAMBank.sv:79-80,112-140; DuplicatedTagArray/SRAMTemplate&#95;278.sv:90-96; DuplicatedTagArray/TagArray.sv:5,56,87; DuplicatedTagArray/DuplicatedTagArray.sv:188-493](../../DuplicatedTagArray/design__functional-points-duplicated-tag-array.md#DTA-FP-005%3B%20DuplicatedTagArray%2FTagSRAMBank.sv%3A79-80%2C112-140%3B%20DuplicatedTagArray%2FSRAMTemplate_278.sv%3A90-96%3B%20DuplicatedTagArray%2FTagArray.sv%3A5%2C56%2C87%3B%20DuplicatedTagArray%2FDuplicatedTagArray.sv%3A188-493) | active | [C41](#case-41) | PASS: 1 |
| S-MUTEX-WRITE-ONLY | DTA-RW-MUTEX / inferred | [DuplicatedTagArray/design&#95;&#95;functional-points-duplicated-tag-array.md&#35;DTA-FP-005; DuplicatedTagArray/TagSRAMBank.sv:79-80,112-140; DuplicatedTagArray/SRAMTemplate&#95;278.sv:90-96; DuplicatedTagArray/TagArray.sv:5,56,87; DuplicatedTagArray/DuplicatedTagArray.sv:188-493](../../DuplicatedTagArray/design__functional-points-duplicated-tag-array.md#DTA-FP-005%3B%20DuplicatedTagArray%2FTagSRAMBank.sv%3A79-80%2C112-140%3B%20DuplicatedTagArray%2FSRAMTemplate_278.sv%3A90-96%3B%20DuplicatedTagArray%2FTagArray.sv%3A5%2C56%2C87%3B%20DuplicatedTagArray%2FDuplicatedTagArray.sv%3A188-493) | active | [C42](#case-42) | PASS: 1 |
| S-MUTEX-ZERO-MASK-BLOCK | DTA-RW-MUTEX / inferred | [DuplicatedTagArray/design&#95;&#95;functional-points-duplicated-tag-array.md&#35;DTA-FP-005; DuplicatedTagArray/TagSRAMBank.sv:79-80,112-140; DuplicatedTagArray/SRAMTemplate&#95;278.sv:90-96; DuplicatedTagArray/TagArray.sv:5,56,87; DuplicatedTagArray/DuplicatedTagArray.sv:188-493](../../DuplicatedTagArray/design__functional-points-duplicated-tag-array.md#DTA-FP-005%3B%20DuplicatedTagArray%2FTagSRAMBank.sv%3A79-80%2C112-140%3B%20DuplicatedTagArray%2FSRAMTemplate_278.sv%3A90-96%3B%20DuplicatedTagArray%2FTagArray.sv%3A5%2C56%2C87%3B%20DuplicatedTagArray%2FDuplicatedTagArray.sv%3A188-493) | active | [C45](#case-45) | PASS: 1 |
| S-READ-4PORT-DIFFSET | DTA-READ-REP / inferred | [DuplicatedTagArray/design&#95;&#95;functional-points-duplicated-tag-array.md&#35;DTA-FP-002; DuplicatedTagArray/DuplicatedTagArray.sv:188-493](../../DuplicatedTagArray/design__functional-points-duplicated-tag-array.md#DTA-FP-002%3B%20DuplicatedTagArray%2FDuplicatedTagArray.sv%3A188-493) | active | [C23](#case-23), [C54](#case-54) | PASS: 2 |
| S-READ-4PORT-SAME | DTA-READ-REP / inferred | [DuplicatedTagArray/design&#95;&#95;functional-points-duplicated-tag-array.md&#35;DTA-FP-002; DuplicatedTagArray/DuplicatedTagArray.sv:188-493](../../DuplicatedTagArray/design__functional-points-duplicated-tag-array.md#DTA-FP-002%3B%20DuplicatedTagArray%2FDuplicatedTagArray.sv%3A188-493) | active | [C24](#case-24) | PASS: 1 |
| S-READ-NO-SIDE-EFFECT | DTA-READ-REP / inferred | [DuplicatedTagArray/design&#95;&#95;functional-points-duplicated-tag-array.md&#35;DTA-FP-002; DuplicatedTagArray/DuplicatedTagArray.sv:188-493](../../DuplicatedTagArray/design__functional-points-duplicated-tag-array.md#DTA-FP-002%3B%20DuplicatedTagArray%2FDuplicatedTagArray.sv%3A188-493) | active | [C26](#case-26) | PASS: 1 |
| S-RST-HOLD-RESCAN | DTA-RESET / inferred | [DuplicatedTagArray/design&#95;&#95;functional-points-duplicated-tag-array.md&#35;DTA-FP-001; DuplicatedTagArray/TagSRAMBank.sv:78-88,116-120,140; DuplicatedTagArray/DuplicatedTagArray.sv:188-493](../../DuplicatedTagArray/design__functional-points-duplicated-tag-array.md#DTA-FP-001%3B%20DuplicatedTagArray%2FTagSRAMBank.sv%3A78-88%2C116-120%2C140%3B%20DuplicatedTagArray%2FDuplicatedTagArray.sv%3A188-493) | active | [C27](#case-27) | PASS: 1 |
| S-RST-INFLIGHT-MBIST | DTA-RESET-INFLIGHT / open | [DuplicatedTagArray/design&#95;&#95;functional-points-duplicated-tag-array.md&#35;DTA-FP-001; DuplicatedTagArray/TagSRAMBank.sv:78-88; DuplicatedTagArray/SRAMTemplate&#95;278.sv:97-106; DuplicatedTagArray/MbistPipeDcacheTag.sv:188-215; DuplicatedTagArray/design&#95;&#95;README.md:45](../../DuplicatedTagArray/design__functional-points-duplicated-tag-array.md#DTA-FP-001%3B%20DuplicatedTagArray%2FTagSRAMBank.sv%3A78-88%3B%20DuplicatedTagArray%2FSRAMTemplate_278.sv%3A97-106%3B%20DuplicatedTagArray%2FMbistPipeDcacheTag.sv%3A188-215%3B%20DuplicatedTagArray%2Fdesign__README.md%3A45) | deferred / DTA-RESET-INFLIGHT open：MBIST 在途复位取消与终态未确认。 | No matching call-phase candidates recorded | — |
| S-RST-INFLIGHT-READ | DTA-RESET-INFLIGHT / open | [DuplicatedTagArray/design&#95;&#95;functional-points-duplicated-tag-array.md&#35;DTA-FP-001; DuplicatedTagArray/TagSRAMBank.sv:78-88; DuplicatedTagArray/SRAMTemplate&#95;278.sv:97-106; DuplicatedTagArray/MbistPipeDcacheTag.sv:188-215; DuplicatedTagArray/design&#95;&#95;README.md:45](../../DuplicatedTagArray/design__functional-points-duplicated-tag-array.md#DTA-FP-001%3B%20DuplicatedTagArray%2FTagSRAMBank.sv%3A78-88%3B%20DuplicatedTagArray%2FSRAMTemplate_278.sv%3A97-106%3B%20DuplicatedTagArray%2FMbistPipeDcacheTag.sv%3A188-215%3B%20DuplicatedTagArray%2Fdesign__README.md%3A45) | deferred / DTA-RESET-INFLIGHT open：设计 owner 需确认在途读取消语义、复位生效沿与终态。 | No matching call-phase candidates recorded | — |
| S-RST-INFLIGHT-WRITE | DTA-RESET-INFLIGHT / open | [DuplicatedTagArray/design&#95;&#95;functional-points-duplicated-tag-array.md&#35;DTA-FP-001; DuplicatedTagArray/TagSRAMBank.sv:78-88; DuplicatedTagArray/SRAMTemplate&#95;278.sv:97-106; DuplicatedTagArray/MbistPipeDcacheTag.sv:188-215; DuplicatedTagArray/design&#95;&#95;README.md:45](../../DuplicatedTagArray/design__functional-points-duplicated-tag-array.md#DTA-FP-001%3B%20DuplicatedTagArray%2FTagSRAMBank.sv%3A78-88%3B%20DuplicatedTagArray%2FSRAMTemplate_278.sv%3A97-106%3B%20DuplicatedTagArray%2FMbistPipeDcacheTag.sv%3A188-215%3B%20DuplicatedTagArray%2Fdesign__README.md%3A45) | deferred / DTA-RESET-INFLIGHT open：写提交/取消边界与复位生效沿未确认。 | No matching call-phase candidates recorded | — |
| S-RST-SCAN-BLOCK-READ | DTA-RESET / inferred | [DuplicatedTagArray/design&#95;&#95;functional-points-duplicated-tag-array.md&#35;DTA-FP-001; DuplicatedTagArray/TagSRAMBank.sv:78-88,116-120,140; DuplicatedTagArray/DuplicatedTagArray.sv:188-493](../../DuplicatedTagArray/design__functional-points-duplicated-tag-array.md#DTA-FP-001%3B%20DuplicatedTagArray%2FTagSRAMBank.sv%3A78-88%2C116-120%2C140%3B%20DuplicatedTagArray%2FDuplicatedTagArray.sv%3A188-493) | active | [C28](#case-28) | PASS: 1 |
| S-RST-SCAN-WRITE-IGNORED | DTA-RESET / inferred | [DuplicatedTagArray/design&#95;&#95;functional-points-duplicated-tag-array.md&#35;DTA-FP-001; DuplicatedTagArray/TagSRAMBank.sv:78-88,116-120,140; DuplicatedTagArray/DuplicatedTagArray.sv:188-493](../../DuplicatedTagArray/design__functional-points-duplicated-tag-array.md#DTA-FP-001%3B%20DuplicatedTagArray%2FTagSRAMBank.sv%3A78-88%2C116-120%2C140%3B%20DuplicatedTagArray%2FDuplicatedTagArray.sv%3A188-493) | active | [C29](#case-29) | PASS: 1 |
| S-RST-SWEEP-ALL-ZERO | DTA-RESET / inferred | [DuplicatedTagArray/design&#95;&#95;functional-points-duplicated-tag-array.md&#35;DTA-FP-001; DuplicatedTagArray/TagSRAMBank.sv:78-88,116-120,140; DuplicatedTagArray/DuplicatedTagArray.sv:188-493](../../DuplicatedTagArray/design__functional-points-duplicated-tag-array.md#DTA-FP-001%3B%20DuplicatedTagArray%2FTagSRAMBank.sv%3A78-88%2C116-120%2C140%3B%20DuplicatedTagArray%2FDuplicatedTagArray.sv%3A188-493) | active | [C30](#case-30) | PASS: 1 |
| S-SET-BOUNDARY | DTA-SET-ADDR / inferred | [DuplicatedTagArray/design&#95;&#95;functional-points-duplicated-tag-array.md&#35;DTA-FP-003; DuplicatedTagArray/TagSRAMBank.sv:109-120; DuplicatedTagArray/SRAMTemplate&#95;278.sv:143-146](../../DuplicatedTagArray/design__functional-points-duplicated-tag-array.md#DTA-FP-003%3B%20DuplicatedTagArray%2FTagSRAMBank.sv%3A109-120%3B%20DuplicatedTagArray%2FSRAMTemplate_278.sv%3A143-146) | active | [C33](#case-33) | PASS: 1 |
| S-SET-ISOLATION | DTA-SET-ADDR / inferred | [DuplicatedTagArray/design&#95;&#95;functional-points-duplicated-tag-array.md&#35;DTA-FP-003; DuplicatedTagArray/TagSRAMBank.sv:109-120; DuplicatedTagArray/SRAMTemplate&#95;278.sv:143-146](../../DuplicatedTagArray/design__functional-points-duplicated-tag-array.md#DTA-FP-003%3B%20DuplicatedTagArray%2FTagSRAMBank.sv%3A109-120%3B%20DuplicatedTagArray%2FSRAMTemplate_278.sv%3A143-146) | active | [C34](#case-34) | PASS: 1 |
| S-SET-UNIQUE-256 | DTA-SET-ADDR / inferred | [DuplicatedTagArray/design&#95;&#95;functional-points-duplicated-tag-array.md&#35;DTA-FP-003; DuplicatedTagArray/TagSRAMBank.sv:109-120; DuplicatedTagArray/SRAMTemplate&#95;278.sv:143-146](../../DuplicatedTagArray/design__functional-points-duplicated-tag-array.md#DTA-FP-003%3B%20DuplicatedTagArray%2FTagSRAMBank.sv%3A109-120%3B%20DuplicatedTagArray%2FSRAMTemplate_278.sv%3A143-146) | active | [C35](#case-35) | PASS: 1 |
| S-WAR-4PORT-VIS | DTA-WAR-VIS / inferred | [DuplicatedTagArray/design&#95;&#95;functional-points-duplicated-tag-array.md&#35;DTA-FP-006; DuplicatedTagArray/TagSRAMBank.sv:79-120](../../DuplicatedTagArray/design__functional-points-duplicated-tag-array.md#DTA-FP-006%3B%20DuplicatedTagArray%2FTagSRAMBank.sv%3A79-120) | active | [C44](#case-44) | PASS: 1 |
| S-WAR-CONSECUTIVE-PARTIAL | DTA-WAR-VIS / inferred | [DuplicatedTagArray/design&#95;&#95;functional-points-duplicated-tag-array.md&#35;DTA-FP-006; DuplicatedTagArray/TagSRAMBank.sv:79-120](../../DuplicatedTagArray/design__functional-points-duplicated-tag-array.md#DTA-FP-006%3B%20DuplicatedTagArray%2FTagSRAMBank.sv%3A79-120) | active | [C7](#case-7), [C60](#case-60) | PASS: 2 |
| S-WAR-OVERWRITE-SAME-WAY | DTA-WAR-VIS / inferred | [DuplicatedTagArray/design&#95;&#95;functional-points-duplicated-tag-array.md&#35;DTA-FP-006; DuplicatedTagArray/TagSRAMBank.sv:79-120](../../DuplicatedTagArray/design__functional-points-duplicated-tag-array.md#DTA-FP-006%3B%20DuplicatedTagArray%2FTagSRAMBank.sv%3A79-120) | active | [C22](#case-22) | PASS: 1 |
| S-WAR-WRITE-READ-TURNAROUND | DTA-WAR-VIS / inferred | [DuplicatedTagArray/design&#95;&#95;functional-points-duplicated-tag-array.md&#35;DTA-FP-006; DuplicatedTagArray/TagSRAMBank.sv:79-120](../../DuplicatedTagArray/design__functional-points-duplicated-tag-array.md#DTA-FP-006%3B%20DuplicatedTagArray%2FTagSRAMBank.sv%3A79-120) | active | [C43](#case-43) | PASS: 1 |
| S-WAY-MASK-ALL | DTA-WAY-MASK / inferred | [DuplicatedTagArray/design&#95;&#95;functional-points-duplicated-tag-array.md&#35;DTA-FP-004; DuplicatedTagArray/TagArray.sv:53-113; DuplicatedTagArray/TagSRAMBank.sv:116-120; DuplicatedTagArray/SRAMTemplate&#95;278.sv:96,149-150; DuplicatedTagArray/array&#95;256x86.sv:73-81](../../DuplicatedTagArray/design__functional-points-duplicated-tag-array.md#DTA-FP-004%3B%20DuplicatedTagArray%2FTagArray.sv%3A53-113%3B%20DuplicatedTagArray%2FTagSRAMBank.sv%3A116-120%3B%20DuplicatedTagArray%2FSRAMTemplate_278.sv%3A96%2C149-150%3B%20DuplicatedTagArray%2Farray_256x86.sv%3A73-81) | active | [C36](#case-36) | PASS: 1 |
| S-WAY-MASK-DOUBLE | DTA-WAY-MASK / inferred | [DuplicatedTagArray/design&#95;&#95;functional-points-duplicated-tag-array.md&#35;DTA-FP-004; DuplicatedTagArray/TagArray.sv:53-113; DuplicatedTagArray/TagSRAMBank.sv:116-120; DuplicatedTagArray/SRAMTemplate&#95;278.sv:96,149-150; DuplicatedTagArray/array&#95;256x86.sv:73-81](../../DuplicatedTagArray/design__functional-points-duplicated-tag-array.md#DTA-FP-004%3B%20DuplicatedTagArray%2FTagArray.sv%3A53-113%3B%20DuplicatedTagArray%2FTagSRAMBank.sv%3A116-120%3B%20DuplicatedTagArray%2FSRAMTemplate_278.sv%3A96%2C149-150%3B%20DuplicatedTagArray%2Farray_256x86.sv%3A73-81) | active | [C37](#case-37) | PASS: 1 |
| S-WAY-MASK-SINGLE | DTA-WAY-MASK / inferred | [DuplicatedTagArray/design&#95;&#95;functional-points-duplicated-tag-array.md&#35;DTA-FP-004; DuplicatedTagArray/TagArray.sv:53-113; DuplicatedTagArray/TagSRAMBank.sv:116-120; DuplicatedTagArray/SRAMTemplate&#95;278.sv:96,149-150; DuplicatedTagArray/array&#95;256x86.sv:73-81](../../DuplicatedTagArray/design__functional-points-duplicated-tag-array.md#DTA-FP-004%3B%20DuplicatedTagArray%2FTagArray.sv%3A53-113%3B%20DuplicatedTagArray%2FTagSRAMBank.sv%3A116-120%3B%20DuplicatedTagArray%2FSRAMTemplate_278.sv%3A96%2C149-150%3B%20DuplicatedTagArray%2Farray_256x86.sv%3A73-81) | active | [C38](#case-38) | PASS: 1 |
| S-WAY-MASK-TRIPLE | DTA-WAY-MASK / inferred | [DuplicatedTagArray/design&#95;&#95;functional-points-duplicated-tag-array.md&#35;DTA-FP-004; DuplicatedTagArray/TagArray.sv:53-113; DuplicatedTagArray/TagSRAMBank.sv:116-120; DuplicatedTagArray/SRAMTemplate&#95;278.sv:96,149-150; DuplicatedTagArray/array&#95;256x86.sv:73-81](../../DuplicatedTagArray/design__functional-points-duplicated-tag-array.md#DTA-FP-004%3B%20DuplicatedTagArray%2FTagArray.sv%3A53-113%3B%20DuplicatedTagArray%2FTagSRAMBank.sv%3A116-120%3B%20DuplicatedTagArray%2FSRAMTemplate_278.sv%3A96%2C149-150%3B%20DuplicatedTagArray%2Farray_256x86.sv%3A73-81) | active | [C39](#case-39) | PASS: 1 |
| S-WAY-MASK-ZERO | DTA-WAY-MASK / inferred | [DuplicatedTagArray/design&#95;&#95;functional-points-duplicated-tag-array.md&#35;DTA-FP-004; DuplicatedTagArray/TagArray.sv:53-113; DuplicatedTagArray/TagSRAMBank.sv:116-120; DuplicatedTagArray/SRAMTemplate&#95;278.sv:96,149-150; DuplicatedTagArray/array&#95;256x86.sv:73-81](../../DuplicatedTagArray/design__functional-points-duplicated-tag-array.md#DTA-FP-004%3B%20DuplicatedTagArray%2FTagArray.sv%3A53-113%3B%20DuplicatedTagArray%2FTagSRAMBank.sv%3A116-120%3B%20DuplicatedTagArray%2FSRAMTemplate_278.sv%3A96%2C149-150%3B%20DuplicatedTagArray%2Farray_256x86.sv%3A73-81) | active | [C40](#case-40) | PASS: 1 |

### Bug / issue records

Failed case count: 0. Current-run issue record count: 0. Independent root-cause count: not established. Each current failure needs its own CASE report.

### Detailed cases

Look up the exact nodeid in [cases.json](../results/20261225T122508Z-e7366ff3/cases.json) for full phase fields, capture text and truncation counts. Scenario tags refer to the planned contracts above. Implementation status, accepted stimulus, actual comparisons and per-UID completion are not established by this run receipt. Captured messages are not parsed into comparisons, completion or effective seed evidence. Waveform links do not prove analysis or continued file availability.

<a id="case-1"></a>

<details><summary>C1 · PASS · tests/test&#95;api&#95;contract&#95;selftest.py::test&#95;api&#95;emission&#95;acceptance&#95;response&#95;and&#95;completion</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 751332; effective native seed: not proved by receipt.
- Native DUT: class: DUTDuplicatedTagArray; source: /home/piyan/XS/workspace/output/task-000001/workspace/ut&#95;project/dut/DuplicatedTagArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2b605cc840ed4e30821330186cfcdf54bf6f6ba565f18f169e93caa6dba5c9e7

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07517987000755966 | not recorded |
| call | passed | 0.013749407138675451 | not recorded |
| teardown | passed | 0.08121150988154113 | not recorded |

</details>

<a id="case-2"></a>

<details><summary>C2 · PASS · tests/test&#95;api&#95;contract&#95;selftest.py::test&#95;api&#95;rejected&#95;read&#95;and&#95;pending&#95;response&#95;obligation</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 751332; effective native seed: not proved by receipt.
- Native DUT: class: DUTDuplicatedTagArray; source: /home/piyan/XS/workspace/output/task-000001/workspace/ut&#95;project/dut/DuplicatedTagArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2b605cc840ed4e30821330186cfcdf54bf6f6ba565f18f169e93caa6dba5c9e7

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07423914805985987 | not recorded |
| call | passed | 0.3296127940993756 | not recorded |
| teardown | passed | 0.07921494613401592 | not recorded |

</details>

<a id="case-3"></a>

<details><summary>C3 · PASS · tests/test&#95;api&#95;contract&#95;selftest.py::test&#95;api&#95;request&#95;domain&#95;and&#95;field&#95;validation</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0003348470199853182 | not recorded |
| call | passed | 0.0004960028454661369 | not recorded |
| teardown | passed | 0.00016745715402066708 | not recorded |

</details>

<a id="case-4"></a>

<details><summary>C4 · PASS · tests/test&#95;api&#95;contract&#95;selftest.py::test&#95;api&#95;step&#95;rejects&#95;invalid&#95;combinations</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 751332; effective native seed: not proved by receipt.
- Native DUT: class: DUTDuplicatedTagArray; source: /home/piyan/XS/workspace/output/task-000001/workspace/ut&#95;project/dut/DuplicatedTagArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2b605cc840ed4e30821330186cfcdf54bf6f6ba565f18f169e93caa6dba5c9e7

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09043947397731245 | not recorded |
| call | passed | 0.0007493339944630861 | not recorded |
| teardown | passed | 0.08148188912309706 | not recorded |

</details>

<a id="case-5"></a>

<details><summary>C5 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;clk&#95;rst&#95;async&#95;ready&#95;and&#95;no&#95;reset&#95;done&#95;port</summary>

- selftest: false; roles: api; scenario tags: S-CLK-RST-ASYNC
- declared_native_seed: 751332; effective native seed: not proved by receipt.
- Native DUT: class: DUTDuplicatedTagArray; source: /home/piyan/XS/workspace/output/task-000001/workspace/ut&#95;project/dut/DuplicatedTagArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2b605cc840ed4e30821330186cfcdf54bf6f6ba565f18f169e93caa6dba5c9e7
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07478069816716015 | not recorded |
| call | passed | 0.35916656209155917 | not recorded |
| teardown | passed | 0.08335991390049458 | not recorded |

</details>

<a id="case-6"></a>

<details><summary>C6 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;clk&#95;rst&#95;ready&#95;mask&#95;across&#95;four&#95;phases</summary>

- selftest: false; roles: api; scenario tags: S-CLK-RST-READY-MASK
- declared_native_seed: 751332; effective native seed: not proved by receipt.
- Native DUT: class: DUTDuplicatedTagArray; source: /home/piyan/XS/workspace/output/task-000001/workspace/ut&#95;project/dut/DuplicatedTagArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2b605cc840ed4e30821330186cfcdf54bf6f6ba565f18f169e93caa6dba5c9e7
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07488980982452631 | not recorded |
| call | passed | 0.33936197799630463 | not recorded |
| teardown | passed | 0.08228388708084822 | not recorded |

</details>

<a id="case-7"></a>

<details><summary>C7 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;consecutive&#95;partial&#95;writes&#95;preserve&#95;per&#95;way</summary>

- selftest: false; roles: api; scenario tags: S-WAR-CONSECUTIVE-PARTIAL
- declared_native_seed: 751332; effective native seed: not proved by receipt.
- Native DUT: class: DUTDuplicatedTagArray; source: /home/piyan/XS/workspace/output/task-000001/workspace/ut&#95;project/dut/DuplicatedTagArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2b605cc840ed4e30821330186cfcdf54bf6f6ba565f18f169e93caa6dba5c9e7
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0766693230252713 | not recorded |
| call | passed | 0.016519889002665877 | not recorded |
| teardown | passed | 0.1002410699147731 | not recorded |

</details>

<a id="case-8"></a>

<details><summary>C8 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;ecc&#95;all&#95;single&#95;bit&#95;tags</summary>

- selftest: false; roles: api; scenario tags: S-ECC-SINGLE-BIT
- declared_native_seed: 751332; effective native seed: not proved by receipt.
- Native DUT: class: DUTDuplicatedTagArray; source: /home/piyan/XS/workspace/output/task-000001/workspace/ut&#95;project/dut/DuplicatedTagArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2b605cc840ed4e30821330186cfcdf54bf6f6ba565f18f169e93caa6dba5c9e7
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07531631784513593 | not recorded |
| call | passed | 0.1723914030008018 | not recorded |
| teardown | passed | 0.979738901136443 | not recorded |

</details>

<a id="case-9"></a>

<details><summary>C9 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;ecc&#95;codeword&#95;location&#95;invariant</summary>

- selftest: false; roles: api; scenario tags: S-ECC-LOCATION-INVARIANT
- declared_native_seed: 751332; effective native seed: not proved by receipt.
- Native DUT: class: DUTDuplicatedTagArray; source: /home/piyan/XS/workspace/output/task-000001/workspace/ut&#95;project/dut/DuplicatedTagArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2b605cc840ed4e30821330186cfcdf54bf6f6ba565f18f169e93caa6dba5c9e7
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0930541509296745 | not recorded |
| call | passed | 0.02598365000449121 | not recorded |
| teardown | passed | 0.1005730670876801 | not recorded |

</details>

<a id="case-10"></a>

<details><summary>C10 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;ecc&#95;linearity&#95;property</summary>

- selftest: false; roles: api; scenario tags: S-ECC-LINEARITY
- declared_native_seed: 751332; effective native seed: not proved by receipt.
- Native DUT: class: DUTDuplicatedTagArray; source: /home/piyan/XS/workspace/output/task-000001/workspace/ut&#95;project/dut/DuplicatedTagArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2b605cc840ed4e30821330186cfcdf54bf6f6ba565f18f169e93caa6dba5c9e7
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09236148814670742 | not recorded |
| call | passed | 0.02123212697915733 | not recorded |
| teardown | passed | 0.0993232000619173 | not recorded |

</details>

<a id="case-11"></a>

<details><summary>C11 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;ecc&#95;multi&#95;bit&#95;patterns</summary>

- selftest: false; roles: api; scenario tags: S-ECC-MULTI-BIT
- declared_native_seed: 751332; effective native seed: not proved by receipt.
- Native DUT: class: DUTDuplicatedTagArray; source: /home/piyan/XS/workspace/output/task-000001/workspace/ut&#95;project/dut/DuplicatedTagArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2b605cc840ed4e30821330186cfcdf54bf6f6ba565f18f169e93caa6dba5c9e7
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09279374196194112 | not recorded |
| call | passed | 0.04804560192860663 | not recorded |
| teardown | passed | 0.0990070088300854 | not recorded |

</details>

<a id="case-12"></a>

<details><summary>C12 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;ecc&#95;zero&#95;tag&#95;codeword&#95;is&#95;zero</summary>

- selftest: false; roles: api; scenario tags: S-ECC-ZERO-TAG
- declared_native_seed: 751332; effective native seed: not proved by receipt.
- Native DUT: class: DUTDuplicatedTagArray; source: /home/piyan/XS/workspace/output/task-000001/workspace/ut&#95;project/dut/DuplicatedTagArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2b605cc840ed4e30821330186cfcdf54bf6f6ba565f18f169e93caa6dba5c9e7
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07567378296516836 | not recorded |
| call | passed | 0.015551971970126033 | not recorded |
| teardown | passed | 0.08371086581610143 | not recorded |

</details>

<a id="case-13"></a>

<details><summary>C13 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;mbist&#95;ack&#95;timing&#95;all&#95;legal&#95;arrays</summary>

- selftest: false; roles: api; scenario tags: S-MBIST-ACK-TIMING
- declared_native_seed: 751332; effective native seed: not proved by receipt.
- Native DUT: class: DUTDuplicatedTagArray; source: /home/piyan/XS/workspace/output/task-000001/workspace/ut&#95;project/dut/DuplicatedTagArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2b605cc840ed4e30821330186cfcdf54bf6f6ba565f18f169e93caa6dba5c9e7
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07858196506276727 | not recorded |
| call | passed | 0.03405792987905443 | not recorded |
| teardown | passed | 0.09286010195501149 | not recorded |

</details>

<a id="case-14"></a>

<details><summary>C14 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;mbist&#95;addr&#95;path&#95;characterization</summary>

- selftest: false; roles: api; scenario tags: S-MBIST-ADDR-PATH
- declared_native_seed: 751332; effective native seed: not proved by receipt.
- Native DUT: class: DUTDuplicatedTagArray; source: /home/piyan/XS/workspace/output/task-000001/workspace/ut&#95;project/dut/DuplicatedTagArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2b605cc840ed4e30821330186cfcdf54bf6f6ba565f18f169e93caa6dba5c9e7
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.10655804607085884 | not recorded |
| call | passed | 0.026215188903734088 | not recorded |
| teardown | passed | 0.13227155595086515 | not recorded |

</details>

<a id="case-15"></a>

<details><summary>C15 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;mbist&#95;all&#95;broadcast&#95;writes&#95;all&#95;banks</summary>

- selftest: false; roles: api; scenario tags: S-MBIST-ALL-BROADCAST
- declared_native_seed: 751332; effective native seed: not proved by receipt.
- Native DUT: class: DUTDuplicatedTagArray; source: /home/piyan/XS/workspace/output/task-000001/workspace/ut&#95;project/dut/DuplicatedTagArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2b605cc840ed4e30821330186cfcdf54bf6f6ba565f18f169e93caa6dba5c9e7
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.08331947890110314 | not recorded |
| call | passed | 0.02257648902013898 | not recorded |
| teardown | passed | 0.09227171610109508 | not recorded |

</details>

<a id="case-16"></a>

<details><summary>C16 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;mbist&#95;be&#95;mask&#95;partial&#95;raw&#95;write</summary>

- selftest: false; roles: api; scenario tags: S-MBIST-BE-MASK
- declared_native_seed: 751332; effective native seed: not proved by receipt.
- Native DUT: class: DUTDuplicatedTagArray; source: /home/piyan/XS/workspace/output/task-000001/workspace/ut&#95;project/dut/DuplicatedTagArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2b605cc840ed4e30821330186cfcdf54bf6f6ba565f18f169e93caa6dba5c9e7
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.10434016701765358 | not recorded |
| call | passed | 0.054894519969820976 | not recorded |
| teardown | passed | 0.10976295103318989 | not recorded |

</details>

<a id="case-17"></a>

<details><summary>C17 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;mbist&#95;outdata&#95;selects&#95;only&#95;selected&#95;bank</summary>

- selftest: false; roles: api; scenario tags: S-MBIST-OUTDATA-SELECT
- declared_native_seed: 751332; effective native seed: not proved by receipt.
- Native DUT: class: DUTDuplicatedTagArray; source: /home/piyan/XS/workspace/output/task-000001/workspace/ut&#95;project/dut/DuplicatedTagArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2b605cc840ed4e30821330186cfcdf54bf6f6ba565f18f169e93caa6dba5c9e7
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.08376708906143904 | not recorded |
| call | passed | 0.09295612596906722 | not recorded |
| teardown | passed | 0.1523712300695479 | not recorded |

</details>

<a id="case-18"></a>

<details><summary>C18 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;mbist&#95;read&#95;latency&#95;characterization</summary>

- selftest: false; roles: api; scenario tags: S-MBIST-READ-LATENCY
- declared_native_seed: 751332; effective native seed: not proved by receipt.
- Native DUT: class: DUTDuplicatedTagArray; source: /home/piyan/XS/workspace/output/task-000001/workspace/ut&#95;project/dut/DuplicatedTagArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2b605cc840ed4e30821330186cfcdf54bf6f6ba565f18f169e93caa6dba5c9e7
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.1128026379738003 | not recorded |
| call | passed | 0.016681764973327518 | not recorded |
| teardown | passed | 0.10408013197593391 | not recorded |

</details>

<a id="case-19"></a>

<details><summary>C19 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;mbist&#95;selective&#95;write&#95;leaves&#95;other&#95;banks</summary>

- selftest: false; roles: api; scenario tags: S-MBIST-UNSELECTED-BANK
- declared_native_seed: 751332; effective native seed: not proved by receipt.
- Native DUT: class: DUTDuplicatedTagArray; source: /home/piyan/XS/workspace/output/task-000001/workspace/ut&#95;project/dut/DuplicatedTagArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2b605cc840ed4e30821330186cfcdf54bf6f6ba565f18f169e93caa6dba5c9e7
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0877283860463649 | not recorded |
| call | passed | 0.012697283877059817 | not recorded |
| teardown | passed | 0.08993108407594264 | not recorded |

</details>

<a id="case-20"></a>

<details><summary>C20 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;mbist&#95;single&#95;bank&#95;visibility&#95;characterization</summary>

- selftest: false; roles: api; scenario tags: S-MBIST-VIS-CROSSPORT
- declared_native_seed: 751332; effective native seed: not proved by receipt.
- Native DUT: class: DUTDuplicatedTagArray; source: /home/piyan/XS/workspace/output/task-000001/workspace/ut&#95;project/dut/DuplicatedTagArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2b605cc840ed4e30821330186cfcdf54bf6f6ba565f18f169e93caa6dba5c9e7
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.08016278897412121 | not recorded |
| call | passed | 0.01477380096912384 | not recorded |
| teardown | passed | 0.10522379796020687 | not recorded |

</details>

<a id="case-21"></a>

<details><summary>C21 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;mbist&#95;write&#95;read&#95;raw&#95;all&#95;arrays</summary>

- selftest: false; roles: api; scenario tags: S-MBIST-WRITE-READ-RAW
- declared_native_seed: 751332; effective native seed: not proved by receipt.
- Native DUT: class: DUTDuplicatedTagArray; source: /home/piyan/XS/workspace/output/task-000001/workspace/ut&#95;project/dut/DuplicatedTagArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2b605cc840ed4e30821330186cfcdf54bf6f6ba565f18f169e93caa6dba5c9e7
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09319315408356488 | not recorded |
| call | passed | 0.11212703515775502 | not recorded |
| teardown | passed | 0.10589140793308616 | not recorded |

</details>

<a id="case-22"></a>

<details><summary>C22 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;overwrite&#95;same&#95;way&#95;last&#95;writer&#95;wins</summary>

- selftest: false; roles: api; scenario tags: S-WAR-OVERWRITE-SAME-WAY
- declared_native_seed: 751332; effective native seed: not proved by receipt.
- Native DUT: class: DUTDuplicatedTagArray; source: /home/piyan/XS/workspace/output/task-000001/workspace/ut&#95;project/dut/DuplicatedTagArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2b605cc840ed4e30821330186cfcdf54bf6f6ba565f18f169e93caa6dba5c9e7
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07465431583113968 | not recorded |
| call | passed | 0.012096371036022902 | not recorded |
| teardown | passed | 0.08133184211328626 | not recorded |

</details>

<a id="case-23"></a>

<details><summary>C23 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;read&#95;4port&#95;different&#95;sets</summary>

- selftest: false; roles: api; scenario tags: S-READ-4PORT-DIFFSET
- declared_native_seed: 751332; effective native seed: not proved by receipt.
- Native DUT: class: DUTDuplicatedTagArray; source: /home/piyan/XS/workspace/output/task-000001/workspace/ut&#95;project/dut/DuplicatedTagArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2b605cc840ed4e30821330186cfcdf54bf6f6ba565f18f169e93caa6dba5c9e7
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0951647530309856 | not recorded |
| call | passed | 0.021259200992062688 | not recorded |
| teardown | passed | 0.10035253991372883 | not recorded |

</details>

<a id="case-24"></a>

<details><summary>C24 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;read&#95;4port&#95;same&#95;set&#95;replicas&#95;agree</summary>

- selftest: false; roles: api; scenario tags: S-READ-4PORT-SAME
- declared_native_seed: 751332; effective native seed: not proved by receipt.
- Native DUT: class: DUTDuplicatedTagArray; source: /home/piyan/XS/workspace/output/task-000001/workspace/ut&#95;project/dut/DuplicatedTagArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2b605cc840ed4e30821330186cfcdf54bf6f6ba565f18f169e93caa6dba5c9e7
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0756205590441823 | not recorded |
| call | passed | 0.008776185102760792 | not recorded |
| teardown | passed | 0.10307936300523579 | not recorded |

</details>

<a id="case-25"></a>

<details><summary>C25 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;read&#95;only&#95;back&#95;to&#95;back&#95;reads</summary>

- selftest: false; roles: api; scenario tags: S-MUTEX-READ-ONLY
- declared_native_seed: 751332; effective native seed: not proved by receipt.
- Native DUT: class: DUTDuplicatedTagArray; source: /home/piyan/XS/workspace/output/task-000001/workspace/ut&#95;project/dut/DuplicatedTagArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2b605cc840ed4e30821330186cfcdf54bf6f6ba565f18f169e93caa6dba5c9e7
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07895220699720085 | not recorded |
| call | passed | 0.011430545011535287 | not recorded |
| teardown | passed | 0.08175042597576976 | not recorded |

</details>

<a id="case-26"></a>

<details><summary>C26 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;read&#95;repeats&#95;do&#95;not&#95;change&#95;storage</summary>

- selftest: false; roles: api; scenario tags: S-READ-NO-SIDE-EFFECT
- declared_native_seed: 751332; effective native seed: not proved by receipt.
- Native DUT: class: DUTDuplicatedTagArray; source: /home/piyan/XS/workspace/output/task-000001/workspace/ut&#95;project/dut/DuplicatedTagArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2b605cc840ed4e30821330186cfcdf54bf6f6ba565f18f169e93caa6dba5c9e7
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09550650487653911 | not recorded |
| call | passed | 0.025458713062107563 | not recorded |
| teardown | passed | 0.09416737500578165 | not recorded |

</details>

<a id="case-27"></a>

<details><summary>C27 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;reset&#95;hold&#95;rescan&#95;clears&#95;sets</summary>

- selftest: false; roles: api; scenario tags: S-RST-HOLD-RESCAN
- declared_native_seed: 751332; effective native seed: not proved by receipt.
- Native DUT: class: DUTDuplicatedTagArray; source: /home/piyan/XS/workspace/output/task-000001/workspace/ut&#95;project/dut/DuplicatedTagArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2b605cc840ed4e30821330186cfcdf54bf6f6ba565f18f169e93caa6dba5c9e7
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07516120793297887 | not recorded |
| call | passed | 0.3409767230041325 | not recorded |
| teardown | passed | 0.08403137396089733 | not recorded |

</details>

<a id="case-28"></a>

<details><summary>C28 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;reset&#95;scan&#95;blocks&#95;reads</summary>

- selftest: false; roles: api; scenario tags: S-RST-SCAN-BLOCK-READ
- declared_native_seed: 751332; effective native seed: not proved by receipt.
- Native DUT: class: DUTDuplicatedTagArray; source: /home/piyan/XS/workspace/output/task-000001/workspace/ut&#95;project/dut/DuplicatedTagArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2b605cc840ed4e30821330186cfcdf54bf6f6ba565f18f169e93caa6dba5c9e7
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07552529405802488 | not recorded |
| call | passed | 0.3622079349588603 | not recorded |
| teardown | passed | 0.08260492188856006 | not recorded |

</details>

<a id="case-29"></a>

<details><summary>C29 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;reset&#95;scan&#95;ignores&#95;functional&#95;write</summary>

- selftest: false; roles: api; scenario tags: S-RST-SCAN-WRITE-IGNORED
- declared_native_seed: 751332; effective native seed: not proved by receipt.
- Native DUT: class: DUTDuplicatedTagArray; source: /home/piyan/XS/workspace/output/task-000001/workspace/ut&#95;project/dut/DuplicatedTagArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2b605cc840ed4e30821330186cfcdf54bf6f6ba565f18f169e93caa6dba5c9e7
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07585868798196316 | not recorded |
| call | passed | 0.34539861092343926 | not recorded |
| teardown | passed | 0.0832757952157408 | not recorded |

</details>

<a id="case-30"></a>

<details><summary>C30 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;reset&#95;sweep&#95;all&#95;sets&#95;zero</summary>

- selftest: false; roles: api; scenario tags: S-RST-SWEEP-ALL-ZERO
- declared_native_seed: 751332; effective native seed: not proved by receipt.
- Native DUT: class: DUTDuplicatedTagArray; source: /home/piyan/XS/workspace/output/task-000001/workspace/ut&#95;project/dut/DuplicatedTagArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2b605cc840ed4e30821330186cfcdf54bf6f6ba565f18f169e93caa6dba5c9e7
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07516847201623023 | not recorded |
| call | passed | 0.5901998500339687 | not recorded |
| teardown | passed | 0.08356572920456529 | not recorded |

</details>

<a id="case-31"></a>

<details><summary>C31 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;same&#95;cycle&#95;read&#95;write&#95;rejects&#95;read</summary>

- selftest: false; roles: api; scenario tags: S-MUTEX-SAME-CYCLE-RW
- declared_native_seed: 751332; effective native seed: not proved by receipt.
- Native DUT: class: DUTDuplicatedTagArray; source: /home/piyan/XS/workspace/output/task-000001/workspace/ut&#95;project/dut/DuplicatedTagArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2b605cc840ed4e30821330186cfcdf54bf6f6ba565f18f169e93caa6dba5c9e7
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07510294392704964 | not recorded |
| call | passed | 0.022626793012022972 | not recorded |
| teardown | passed | 0.08264887100085616 | not recorded |

</details>

<a id="case-32"></a>

<details><summary>C32 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;scan&#95;phase&#95;blocks&#95;read&#95;then&#95;accepts</summary>

- selftest: false; roles: api; scenario tags: S-MUTEX-SCAN-BLOCK
- declared_native_seed: 751332; effective native seed: not proved by receipt.
- Native DUT: class: DUTDuplicatedTagArray; source: /home/piyan/XS/workspace/output/task-000001/workspace/ut&#95;project/dut/DuplicatedTagArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2b605cc840ed4e30821330186cfcdf54bf6f6ba565f18f169e93caa6dba5c9e7
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07525058998726308 | not recorded |
| call | passed | 0.358939073048532 | not recorded |
| teardown | passed | 0.08229121007025242 | not recorded |

</details>

<a id="case-33"></a>

<details><summary>C33 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;set&#95;boundary&#95;addressing&#95;is&#95;isolated</summary>

- selftest: false; roles: api; scenario tags: S-SET-BOUNDARY
- declared_native_seed: 751332; effective native seed: not proved by receipt.
- Native DUT: class: DUTDuplicatedTagArray; source: /home/piyan/XS/workspace/output/task-000001/workspace/ut&#95;project/dut/DuplicatedTagArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2b605cc840ed4e30821330186cfcdf54bf6f6ba565f18f169e93caa6dba5c9e7
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09266428207047284 | not recorded |
| call | passed | 0.04325311305001378 | not recorded |
| teardown | passed | 0.0997276371344924 | not recorded |

</details>

<a id="case-34"></a>

<details><summary>C34 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;set&#95;isolation&#95;other&#95;sets&#95;unchanged</summary>

- selftest: false; roles: api; scenario tags: S-SET-ISOLATION
- declared_native_seed: 751332; effective native seed: not proved by receipt.
- Native DUT: class: DUTDuplicatedTagArray; source: /home/piyan/XS/workspace/output/task-000001/workspace/ut&#95;project/dut/DuplicatedTagArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2b605cc840ed4e30821330186cfcdf54bf6f6ba565f18f169e93caa6dba5c9e7
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09282089699991047 | not recorded |
| call | passed | 0.013605326879769564 | not recorded |
| teardown | passed | 0.08574741589836776 | not recorded |

</details>

<a id="case-35"></a>

<details><summary>C35 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;set&#95;unique&#95;256&#95;full&#95;address&#95;space</summary>

- selftest: false; roles: api; scenario tags: S-SET-UNIQUE-256
- declared_native_seed: 751332; effective native seed: not proved by receipt.
- Native DUT: class: DUTDuplicatedTagArray; source: /home/piyan/XS/workspace/output/task-000001/workspace/ut&#95;project/dut/DuplicatedTagArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2b605cc840ed4e30821330186cfcdf54bf6f6ba565f18f169e93caa6dba5c9e7
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07598219602368772 | not recorded |
| call | passed | 0.6437694490887225 | not recorded |
| teardown | passed | 0.08706368505954742 | not recorded |

</details>

<a id="case-36"></a>

<details><summary>C36 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;way&#95;mask&#95;all&#95;updates&#95;four&#95;ways</summary>

- selftest: false; roles: api; scenario tags: S-WAY-MASK-ALL
- declared_native_seed: 751332; effective native seed: not proved by receipt.
- Native DUT: class: DUTDuplicatedTagArray; source: /home/piyan/XS/workspace/output/task-000001/workspace/ut&#95;project/dut/DuplicatedTagArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2b605cc840ed4e30821330186cfcdf54bf6f6ba565f18f169e93caa6dba5c9e7
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0930773641448468 | not recorded |
| call | passed | 0.016056236112490296 | not recorded |
| teardown | passed | 0.08321608114056289 | not recorded |

</details>

<a id="case-37"></a>

<details><summary>C37 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;way&#95;mask&#95;double&#95;updates&#95;and&#95;preserves</summary>

- selftest: false; roles: api; scenario tags: S-WAY-MASK-DOUBLE
- declared_native_seed: 751332; effective native seed: not proved by receipt.
- Native DUT: class: DUTDuplicatedTagArray; source: /home/piyan/XS/workspace/output/task-000001/workspace/ut&#95;project/dut/DuplicatedTagArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2b605cc840ed4e30821330186cfcdf54bf6f6ba565f18f169e93caa6dba5c9e7
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0928757379297167 | not recorded |
| call | passed | 0.045440340880304575 | not recorded |
| teardown | passed | 0.1008842340670526 | not recorded |

</details>

<a id="case-38"></a>

<details><summary>C38 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;way&#95;mask&#95;single&#95;updates&#95;only&#95;selected&#95;way</summary>

- selftest: false; roles: api; scenario tags: S-WAY-MASK-SINGLE
- declared_native_seed: 751332; effective native seed: not proved by receipt.
- Native DUT: class: DUTDuplicatedTagArray; source: /home/piyan/XS/workspace/output/task-000001/workspace/ut&#95;project/dut/DuplicatedTagArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2b605cc840ed4e30821330186cfcdf54bf6f6ba565f18f169e93caa6dba5c9e7
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07595319487154484 | not recorded |
| call | passed | 0.027469448978081346 | not recorded |
| teardown | passed | 0.9256952081341296 | not recorded |

</details>

<a id="case-39"></a>

<details><summary>C39 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;way&#95;mask&#95;triple&#95;updates&#95;and&#95;preserves</summary>

- selftest: false; roles: api; scenario tags: S-WAY-MASK-TRIPLE
- declared_native_seed: 751332; effective native seed: not proved by receipt.
- Native DUT: class: DUTDuplicatedTagArray; source: /home/piyan/XS/workspace/output/task-000001/workspace/ut&#95;project/dut/DuplicatedTagArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2b605cc840ed4e30821330186cfcdf54bf6f6ba565f18f169e93caa6dba5c9e7
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09287347318604589 | not recorded |
| call | passed | 0.033945795847103 | not recorded |
| teardown | passed | 0.09980699000880122 | not recorded |

</details>

<a id="case-40"></a>

<details><summary>C40 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;way&#95;mask&#95;zero&#95;blocks&#95;read&#95;and&#95;preserves&#95;storage</summary>

- selftest: false; roles: api; scenario tags: S-WAY-MASK-ZERO
- declared_native_seed: 751332; effective native seed: not proved by receipt.
- Native DUT: class: DUTDuplicatedTagArray; source: /home/piyan/XS/workspace/output/task-000001/workspace/ut&#95;project/dut/DuplicatedTagArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2b605cc840ed4e30821330186cfcdf54bf6f6ba565f18f169e93caa6dba5c9e7
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0761181281413883 | not recorded |
| call | passed | 0.014892224920913577 | not recorded |
| teardown | passed | 0.09259228501468897 | not recorded |

</details>

<a id="case-41"></a>

<details><summary>C41 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;write&#95;hold&#95;level&#95;keeps&#95;ready&#95;low</summary>

- selftest: false; roles: api; scenario tags: S-MUTEX-WRITE-HOLD-LEVEL
- declared_native_seed: 751332; effective native seed: not proved by receipt.
- Native DUT: class: DUTDuplicatedTagArray; source: /home/piyan/XS/workspace/output/task-000001/workspace/ut&#95;project/dut/DuplicatedTagArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2b605cc840ed4e30821330186cfcdf54bf6f6ba565f18f169e93caa6dba5c9e7
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07479540607891977 | not recorded |
| call | passed | 0.012368750991299748 | not recorded |
| teardown | passed | 0.0826026180293411 | not recorded |

</details>

<a id="case-42"></a>

<details><summary>C42 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;write&#95;only&#95;blocks&#95;ready&#95;then&#95;recovers</summary>

- selftest: false; roles: api; scenario tags: S-MUTEX-WRITE-ONLY
- declared_native_seed: 751332; effective native seed: not proved by receipt.
- Native DUT: class: DUTDuplicatedTagArray; source: /home/piyan/XS/workspace/output/task-000001/workspace/ut&#95;project/dut/DuplicatedTagArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2b605cc840ed4e30821330186cfcdf54bf6f6ba565f18f169e93caa6dba5c9e7
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07476928178220987 | not recorded |
| call | passed | 0.008959488943219185 | not recorded |
| teardown | passed | 0.08136700000613928 | not recorded |

</details>

<a id="case-43"></a>

<details><summary>C43 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;write&#95;read&#95;turnaround&#95;next&#95;cycle</summary>

- selftest: false; roles: api; scenario tags: S-WAR-WRITE-READ-TURNAROUND
- declared_native_seed: 751332; effective native seed: not proved by receipt.
- Native DUT: class: DUTDuplicatedTagArray; source: /home/piyan/XS/workspace/output/task-000001/workspace/ut&#95;project/dut/DuplicatedTagArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2b605cc840ed4e30821330186cfcdf54bf6f6ba565f18f169e93caa6dba5c9e7
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07476327288895845 | not recorded |
| call | passed | 0.007680804003030062 | not recorded |
| teardown | passed | 0.08079500799067318 | not recorded |

</details>

<a id="case-44"></a>

<details><summary>C44 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;write&#95;then&#95;4port&#95;read&#95;visibility</summary>

- selftest: false; roles: api; scenario tags: S-WAR-4PORT-VIS
- declared_native_seed: 751332; effective native seed: not proved by receipt.
- Native DUT: class: DUTDuplicatedTagArray; source: /home/piyan/XS/workspace/output/task-000001/workspace/ut&#95;project/dut/DuplicatedTagArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2b605cc840ed4e30821330186cfcdf54bf6f6ba565f18f169e93caa6dba5c9e7
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.076319350162521 | not recorded |
| call | passed | 0.017067303881049156 | not recorded |
| teardown | passed | 0.10331631009466946 | not recorded |

</details>

<a id="case-45"></a>

<details><summary>C45 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;zero&#95;mask&#95;write&#95;still&#95;blocks&#95;read</summary>

- selftest: false; roles: api; scenario tags: S-MUTEX-ZERO-MASK-BLOCK
- declared_native_seed: 751332; effective native seed: not proved by receipt.
- Native DUT: class: DUTDuplicatedTagArray; source: /home/piyan/XS/workspace/output/task-000001/workspace/ut&#95;project/dut/DuplicatedTagArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2b605cc840ed4e30821330186cfcdf54bf6f6ba565f18f169e93caa6dba5c9e7
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07496753614395857 | not recorded |
| call | passed | 0.010754081886261702 | not recorded |
| teardown | passed | 0.08307810197584331 | not recorded |

</details>

<a id="case-46"></a>

<details><summary>C46 · PASS · tests/test&#95;coverage&#95;model&#95;selftest.py::test&#95;coverage&#95;model&#95;definitions&#95;and&#95;selftest&#95;group</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00032314215786755085 | not recorded |
| call | passed | 0.003831001929938793 | not recorded |
| teardown | passed | 0.00014261691831052303 | not recorded |

</details>

<a id="case-47"></a>

<details><summary>C47 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;envcheck&#95;bundle&#95;binding&#95;and&#95;ownership&#95;errors</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 751332; effective native seed: not proved by receipt.
- Native DUT: class: DUTDuplicatedTagArray; source: /home/piyan/XS/workspace/output/task-000001/workspace/ut&#95;project/dut/DuplicatedTagArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2b605cc840ed4e30821330186cfcdf54bf6f6ba565f18f169e93caa6dba5c9e7

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09965827409178019 | not recorded |
| call | passed | 0.0019640729296952486 | not recorded |
| teardown | passed | 0.1018942529335618 | not recorded |

</details>

<a id="case-48"></a>

<details><summary>C48 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;envcheck&#95;legal&#95;read&#95;write&#95;and&#95;multiport&#95;snapshot</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 751332; effective native seed: not proved by receipt.
- Native DUT: class: DUTDuplicatedTagArray; source: /home/piyan/XS/workspace/output/task-000001/workspace/ut&#95;project/dut/DuplicatedTagArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2b605cc840ed4e30821330186cfcdf54bf6f6ba565f18f169e93caa6dba5c9e7

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09789745695888996 | not recorded |
| call | passed | 0.01326971291564405 | not recorded |
| teardown | passed | 0.09755075094290078 | not recorded |

</details>

<a id="case-49"></a>

<details><summary>C49 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;envcheck&#95;mbist&#95;path&#95;and&#95;pending&#95;obligation</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 751332; effective native seed: not proved by receipt.
- Native DUT: class: DUTDuplicatedTagArray; source: /home/piyan/XS/workspace/output/task-000001/workspace/ut&#95;project/dut/DuplicatedTagArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2b605cc840ed4e30821330186cfcdf54bf6f6ba565f18f169e93caa6dba5c9e7

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07602806692011654 | not recorded |
| call | passed | 0.02256640000268817 | not recorded |
| teardown | passed | 0.08034358499571681 | not recorded |

</details>

<a id="case-50"></a>

<details><summary>C50 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;envcheck&#95;missing&#95;snapshot&#95;field&#95;rejected</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 751332; effective native seed: not proved by receipt.
- Native DUT: class: DUTDuplicatedTagArray; source: /home/piyan/XS/workspace/output/task-000001/workspace/ut&#95;project/dut/DuplicatedTagArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2b605cc840ed4e30821330186cfcdf54bf6f6ba565f18f169e93caa6dba5c9e7

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07553202798590064 | not recorded |
| call | passed | 0.0005261229816824198 | not recorded |
| teardown | passed | 0.07917169015854597 | not recorded |

</details>

<a id="case-51"></a>

<details><summary>C51 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;envcheck&#95;reset&#95;scan&#95;clears&#95;memory&#95;and&#95;ready</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 751332; effective native seed: not proved by receipt.
- Native DUT: class: DUTDuplicatedTagArray; source: /home/piyan/XS/workspace/output/task-000001/workspace/ut&#95;project/dut/DuplicatedTagArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2b605cc840ed4e30821330186cfcdf54bf6f6ba565f18f169e93caa6dba5c9e7

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07585828704759479 | not recorded |
| call | passed | 0.3252259469591081 | not recorded |
| teardown | passed | 0.08268123399466276 | not recorded |

</details>

<a id="case-52"></a>

<details><summary>C52 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;envcheck&#95;wrong&#95;expected&#95;rejected&#95;at&#95;response&#95;checkpoint</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 751332; effective native seed: not proved by receipt.
- Native DUT: class: DUTDuplicatedTagArray; source: /home/piyan/XS/workspace/output/task-000001/workspace/ut&#95;project/dut/DuplicatedTagArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2b605cc840ed4e30821330186cfcdf54bf6f6ba565f18f169e93caa6dba5c9e7

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07583245215937495 | not recorded |
| call | passed | 0.005333569832146168 | not recorded |
| teardown | passed | 0.8432563759852201 | not recorded |

</details>

<a id="case-53"></a>

<details><summary>C53 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;envcheck&#95;zero&#95;acceptance&#95;does&#95;not&#95;create&#95;read&#95;credit</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 751332; effective native seed: not proved by receipt.
- Native DUT: class: DUTDuplicatedTagArray; source: /home/piyan/XS/workspace/output/task-000001/workspace/ut&#95;project/dut/DuplicatedTagArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2b605cc840ed4e30821330186cfcdf54bf6f6ba565f18f169e93caa6dba5c9e7

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09022931614890695 | not recorded |
| call | passed | 0.0064064618200063705 | not recorded |
| teardown | passed | 0.0796362089458853 | not recorded |

</details>

<a id="case-54"></a>

<details><summary>C54 · PASS · tests/test&#95;random&#95;functional.py::test&#95;random&#95;4port&#95;different&#95;sets</summary>

- selftest: false; roles: random; scenario tags: S-READ-4PORT-DIFFSET
- declared_native_seed: 751332; effective native seed: not proved by receipt.
- Native DUT: class: DUTDuplicatedTagArray; source: /home/piyan/XS/workspace/output/task-000001/workspace/ut&#95;project/dut/DuplicatedTagArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2b605cc840ed4e30821330186cfcdf54bf6f6ba565f18f169e93caa6dba5c9e7
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07717874413356185 | not recorded |
| call | passed | 0.0779595619533211 | not recorded |
| teardown | passed | 0.08556521008722484 | not recorded |

</details>

<a id="case-55"></a>

<details><summary>C55 · PASS · tests/test&#95;random&#95;functional.py::test&#95;random&#95;ecc&#95;linearity&#95;pairs</summary>

- selftest: false; roles: random; scenario tags: S-ECC-LINEARITY
- declared_native_seed: 751332; effective native seed: not proved by receipt.
- Native DUT: class: DUTDuplicatedTagArray; source: /home/piyan/XS/workspace/output/task-000001/workspace/ut&#95;project/dut/DuplicatedTagArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2b605cc840ed4e30821330186cfcdf54bf6f6ba565f18f169e93caa6dba5c9e7
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.076854158192873 | not recorded |
| call | passed | 0.1137046660296619 | not recorded |
| teardown | passed | 0.08538329508155584 | not recorded |

</details>

<a id="case-56"></a>

<details><summary>C56 · PASS · tests/test&#95;random&#95;functional.py::test&#95;random&#95;ecc&#95;multi&#95;bit&#95;tags</summary>

- selftest: false; roles: random; scenario tags: S-ECC-MULTI-BIT
- declared_native_seed: 751332; effective native seed: not proved by receipt.
- Native DUT: class: DUTDuplicatedTagArray; source: /home/piyan/XS/workspace/output/task-000001/workspace/ut&#95;project/dut/DuplicatedTagArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2b605cc840ed4e30821330186cfcdf54bf6f6ba565f18f169e93caa6dba5c9e7
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07588004390709102 | not recorded |
| call | passed | 0.11088147386908531 | not recorded |
| teardown | passed | 0.08583335601724684 | not recorded |

</details>

<a id="case-57"></a>

<details><summary>C57 · PASS · tests/test&#95;random&#95;functional.py::test&#95;random&#95;mbist&#95;be&#95;mask&#95;sequences</summary>

- selftest: false; roles: random; scenario tags: S-MBIST-BE-MASK
- declared_native_seed: 751332; effective native seed: not proved by receipt.
- Native DUT: class: DUTDuplicatedTagArray; source: /home/piyan/XS/workspace/output/task-000001/workspace/ut&#95;project/dut/DuplicatedTagArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2b605cc840ed4e30821330186cfcdf54bf6f6ba565f18f169e93caa6dba5c9e7
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07639959501102567 | not recorded |
| call | passed | 0.165360851213336 | not recorded |
| teardown | passed | 0.09974437998607755 | not recorded |

</details>

<a id="case-58"></a>

<details><summary>C58 · PASS · tests/test&#95;random&#95;functional.py::test&#95;random&#95;mbist&#95;outdata&#95;selection</summary>

- selftest: false; roles: random; scenario tags: S-MBIST-OUTDATA-SELECT
- declared_native_seed: 751332; effective native seed: not proved by receipt.
- Native DUT: class: DUTDuplicatedTagArray; source: /home/piyan/XS/workspace/output/task-000001/workspace/ut&#95;project/dut/DuplicatedTagArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2b605cc840ed4e30821330186cfcdf54bf6f6ba565f18f169e93caa6dba5c9e7
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09365261089988053 | not recorded |
| call | passed | 0.08791707502678037 | not recorded |
| teardown | passed | 0.08653353806585073 | not recorded |

</details>

<a id="case-59"></a>

<details><summary>C59 · PASS · tests/test&#95;random&#95;functional.py::test&#95;random&#95;mbist&#95;raw&#95;row&#95;write&#95;read</summary>

- selftest: false; roles: random; scenario tags: S-MBIST-WRITE-READ-RAW
- declared_native_seed: 751332; effective native seed: not proved by receipt.
- Native DUT: class: DUTDuplicatedTagArray; source: /home/piyan/XS/workspace/output/task-000001/workspace/ut&#95;project/dut/DuplicatedTagArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2b605cc840ed4e30821330186cfcdf54bf6f6ba565f18f169e93caa6dba5c9e7
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09603500412777066 | not recorded |
| call | passed | 0.12801079894416034 | not recorded |
| teardown | passed | 0.10253863013349473 | not recorded |

</details>

<a id="case-60"></a>

<details><summary>C60 · PASS · tests/test&#95;random&#95;functional.py::test&#95;random&#95;partial&#95;write&#95;history</summary>

- selftest: false; roles: random; scenario tags: S-WAR-CONSECUTIVE-PARTIAL
- declared_native_seed: 751332; effective native seed: not proved by receipt.
- Native DUT: class: DUTDuplicatedTagArray; source: /home/piyan/XS/workspace/output/task-000001/workspace/ut&#95;project/dut/DuplicatedTagArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 2b605cc840ed4e30821330186cfcdf54bf6f6ba565f18f169e93caa6dba5c9e7
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07675950112752616 | not recorded |
| call | passed | 0.10632523405365646 | not recorded |
| teardown | passed | 0.08593491115607321 | not recorded |

</details>

### Run provenance and original artifacts

- Recorded runtime: python: /home/piyan/.venvs/ucagent/bin/python; toffee&#95;module: /home/piyan/.venvs/ucagent/lib/python3.12/site-packages/toffee/&#95;&#95;init&#95;&#95;.py; toffee&#95;version: 2.4.1; xcomm&#95;version: 2.1.0
- Recorded selection: keyword: ; markers: ; targets: tests
- Recorded exit code: 0 (not a hardware verdict)
- Source-map identity: files: 55; sha256: b2a5533de3a713866b6620edc899c664e8c3763e70bbe83b1a1824b5fdd893ca
- Receipt signature: 2c9789a0054d810637d456175bf3da25c25fc4b859b11b62a0ed7577c45aa549

The receipt and manifest retain source hashes and build identities. Equal requested or declared seeds do not establish identical native stimulus across versions.

- [results/20261225T122508Z-e7366ff3/cases.json](../results/20261225T122508Z-e7366ff3/cases.json)
- [results/20261225T122508Z-e7366ff3/junit.xml](../results/20261225T122508Z-e7366ff3/junit.xml)
- [results/20261225T122508Z-e7366ff3/manifest.json](../results/20261225T122508Z-e7366ff3/manifest.json)
- [results/20261225T122508Z-e7366ff3/receipt.json](../results/20261225T122508Z-e7366ff3/receipt.json)
- [results/20261225T122508Z-e7366ff3/stderr.log](../results/20261225T122508Z-e7366ff3/stderr.log)
- [results/20261225T122508Z-e7366ff3/stdout.log](../results/20261225T122508Z-e7366ff3/stdout.log)

<!-- toffee-ut-summary:end -->
