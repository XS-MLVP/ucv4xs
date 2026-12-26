
# Verification report

## 当前结论

本轮 AMOALU Toffee UT 的当前有效完整运行是 `results/20261225T120754Z-1b0e5e64`（seed=485397，构建 `6e5e1a4a257f5125e2df8e3870cac02609ed1389ef22c74e5098f9c0744f4f07`，73/73 PASS：54 个功能候选节点 + 19 个环境/API/覆盖自检节点）。当前完整运行没有 FAIL、ERROR、SKIP、XFAIL、XPASS 或 UNCERTAIN 节点，因此 `docs/bugs/open/` 与 `docs/bugs/closed/` 不建 CASE 目录，本阶段无逐例缺陷报告需要发布；`UTProject(action="summary")` 报告 `issues_total: 0`、`unclassified_failures: []`、`missing_scenarios: []`。

**交付只属于报告交付（delivery status: INCOMPLETE），不是 AMOALU 硬件通过或 RTL 根因签核。** 原因是缺少独立 AMOALU 规格与上游生产者合同：13 条 requirement（A-IFACE、A-MASK、A-ADD-NARROW、A-ADD-WIDE、A-ADD-ODD、A-LOGIC-AND、A-LOGIC-XOR、A-LOGIC-OR、A-CMP-NARROW、A-CMP-WIDE、A-CMP-ODD、A-CMD-DEFAULT、A-UNMASKED）全部为 `inferred`/`open` 依据，expected 来自从 Chisel/生成 RTL 推断的 `reference_amoalu` 与手算固定答案，不能当作独立正确性证明；O-DOC（缺独立规格）、O-ACCEPTANCE（是否要求硬件签核未确认）、O-CMD-ENC（命令编码缺 MemoryOpConstants）、O-MASK-DOMAIN（合法 mask 域未确认）、O-WIDE-CMP（宽比较 mask[4] 选择依据未确认）、O-UNMASKED（out_unmasked 未导出不可观察）持续 open。原始完整运行无 FAIL 可保留，但上述未确认依据与 deferred 场景不得改写成通过，也不得把登记残余当作硬件通过。

## 实际验收范围

- 15 个 active 场景均有真实 DUT call-phase PASS 节点（见下方自动生成的场景追溯），包括 ADD 窄/宽、LOGIC、CMP 窄/宽、默认命令等定向边界与 15 个 `@pytest.mark.random` 节点；全部经 `env.offer/respond/complete` 同拍五端口快照、独立 expected 全 64 位比较与 `env.finish()` 守恒断言。
- 3 个 deferred/gap 场景未纳入正常功能通过计数：S-ADD-NARROW-MISALIGNED、S-CMP-NARROW-NONCONTIG（合法 mask 域 O-MASK-DOMAIN 未确认）、S-UNMASKED（out_unmasked 未导出，O-UNMASKED）；`io_cmd` 0x10..0x1F 亦未分类。
- 8 项静态候选均为 `unconfirmed`（7 项）或 `out-of-domain`（S-UNMASKED-1），无 `rtl` 失败节点；详见 `docs/reviews/AMOALU-static-review.md`。

## 覆盖要求、采集与复核

- 功能覆盖：要求采集且目标已达成（Functional coverage target met: true，5 个正式覆盖组 goal_met=true）；采样只在比较成功后计入。
- 原生覆盖：要求采集并复核；line 采集 5 点命中 3（原始 60%，阈值 99%），2 个零点为构建生成的夹具 `AMOALU_top.sv#L31-32` finish 结束钩子（非 AMOALU 设计 RTL），已按 justified 处置，有效行覆盖 3/3=100% 达标；toggle 545/545=100%（阈值 90%）达标；branch 未采集；review state=complete（0 unreviewed，0 gap）。原始计数与 justified 处置均保留在该行，不删 bin、不降 goal。

## 设施状态与下一步

- 环境、模型、checker 与覆盖自检共 19 个节点在本轮完整运行中 PASS；种子接线（`--toffee-ut-seed` -> `ut_seed` -> `XSeed`）已在全量中体现 requested_seed=485397；无设施错误待修，无 `assert False` 占位。
- 验证侧可独立完成的下一步：等待独立 AMOALU 规格、`MemoryOpConstants` 与合法 mask/对齐生产者合同后，重新确认 `confirmed` requirement 与 independent oracle，解封 deferred 场景并补定向比较；若合同排除某 mask/命令编码则按 `out-of-domain` 处置并保留上游承接。
- 需要负责人提供：AMOALU 独立设计/接口规格或上游 `MemoryOpConstants`、合法 mask 集合与 `out_unmasked` 消费者归属；以及确认验收口径（报告交付 vs 硬件签核）。在这些外部输入到位前，硬件通过、独立正确性与 RTL 根因目标明确阻塞，不以登记残余或本报告冒充通过。

<!-- toffee-ut-summary:start -->

## ToffeeUT result

**Delivery status: INCOMPLETE**

- Run: [results/20261225T120754Z-1b0e5e64](../results/20261225T120754Z-1b0e5e64)
- Full selection: true; requested seed: 485397
- Full machine evidence: [delivery-summary.json](delivery-summary.json)

Counts are exact pytest nodeids. Non-selftest means functional-candidate selection, not proof of implementation or checking. Exit code 0 and coverage hits are not hardware PASS.

| Case population | Total | Raw outcomes |
|---|---:|---|
| all | 73 | PASS: 73 |
| functional | 54 | PASS: 54 |
| selftest | 19 | PASS: 19 |

### Scope and evidence gaps

- Unconfirmed requirements: A-IFACE, A-MASK, A-ADD-NARROW, A-ADD-WIDE, A-ADD-ODD, A-LOGIC-AND, A-LOGIC-XOR, A-LOGIC-OR, A-CMP-NARROW, A-CMP-WIDE, A-CMP-ODD, A-CMD-DEFAULT, A-UNMASKED
- Scope exclusions: S-ADD-NARROW-MISALIGNED, S-CMP-NARROW-NONCONTIG, S-UNMASKED, static:S-UNMASKED-1, static:S-WIDE-CMP-1, static:S-CMP-NARROW-1, static:S-CMP-ODD-1, static:S-ADD-ODD-1, static:S-ADD-NARROW-1, static:S-ADD-WIDE-1, static:S-CMD-DEFAULT-1
- Static candidates: id: S-UNMASKED-1; source: AMOALU/AMOALU.scala; status: out-of-domain, id: S-WIDE-CMP-1; source: AMOALU/AMOALU.sv; status: unconfirmed, id: S-CMP-NARROW-1; source: AMOALU/AMOALU.sv; status: unconfirmed, id: S-CMP-ODD-1; source: AMOALU/AMOALU.sv; status: unconfirmed, id: S-ADD-ODD-1; source: AMOALU/AMOALU.sv; status: unconfirmed, id: S-ADD-NARROW-1; source: AMOALU/AMOALU.sv; status: unconfirmed, id: S-ADD-WIDE-1; source: AMOALU/AMOALU.sv; status: unconfirmed, id: S-CMD-DEFAULT-1; source: AMOALU/AMOALU.sv; status: unconfirmed

Functional coverage target met: true. Native coverage required: true; review state: complete.

| Native metric | Collection | Hit / found | Zero points | Raw | Effective | Justified | Optional gaps | Target |
|---|---|---:|---:|---:|---:|---:|---:|---|
| line | collected | 3 / 5 | 2 | 60.00% | 100.00% | 2 | 0 | 99% (met) |
| branch | not&#95;collected | 0 / 0 | 0 | — | — | 0 | 0 | — |
| toggle | collected | 545 / 545 | 0 | 100.00% | 100.00% | 0 | 0 | 90% (met) |

Coverage artifacts: [/home/piyan/XS/workspace/output/task-000017/workspace/ut&#95;project/results/20261225T120754Z-1b0e5e64/functional-coverage.json](../results/20261225T120754Z-1b0e5e64/functional-coverage.json); [/home/piyan/XS/workspace/output/task-000017/workspace/ut&#95;project/results/20261225T120754Z-1b0e5e64/coverage.html](../results/20261225T120754Z-1b0e5e64/coverage.html); [/home/piyan/XS/workspace/output/task-000017/workspace/ut&#95;project/results/20261225T120754Z-1b0e5e64/native/6e5e1a4a257f5125e2df8e3870cac02609ed1389ef22c74e5098f9c0744f4f07/coverage.dat](../results/20261225T120754Z-1b0e5e64/native/6e5e1a4a257f5125e2df8e3870cac02609ed1389ef22c74e5098f9c0744f4f07/coverage.dat)

### Scenario-to-case traceability

Each row is a planned contract. Matches are non-selftest cases with a tagged, passed/failed call phase, not proof of native execution or field checking. Raw outcomes are not requirement verdicts; rows can share nodeids.

Maintained contracts: [design](spec/design/AMOALU.md); [verification](spec/verification/AMOALU.md); [manual reviews](reviews).

| Scenario | Requirement / basis | Source | Scope / reason | Call-phase cases | Raw outcomes |
|---|---|---|---|---|---|
| S-ADD-NARROW-MISALIGNED | A-ADD-NARROW / inferred | [AMOALU/AMOALU.sv&#35;L38-L55](../../AMOALU/AMOALU.sv#L38-L55) | deferred / 合法 mask 域未确认（O-MASK-DOMAIN）；非连续或未对齐 popcount=2 mask 是否可由上游产生未知，不能据此扩大正常功能激励，也不能删除该路径的残余记录 | No matching call-phase candidates recorded | — |
| S-ADD-NARROW-P1 | A-ADD-NARROW / inferred | [AMOALU/AMOALU.sv&#35;L38-L55](../../AMOALU/AMOALU.sv#L38-L55) | active | [C8](#case-8), [C44](#case-44), [C59](#case-59) | PASS: 3 |
| S-ADD-NARROW-P2 | A-ADD-NARROW / inferred | [AMOALU/AMOALU.sv&#35;L38-L55](../../AMOALU/AMOALU.sv#L38-L55) | active | [C9](#case-9), [C45](#case-45), [C60](#case-60) | PASS: 3 |
| S-ADD-ODD | A-ADD-ODD / inferred | [AMOALU/AMOALU.sv&#35;L39-L55](../../AMOALU/AMOALU.sv#L39-L55) | active | [C7](#case-7), [C6](#case-6), [C46](#case-46), [C61](#case-61) | PASS: 4 |
| S-ADD-WIDE-CARRY | A-ADD-WIDE / inferred | [AMOALU/AMOALU.sv&#35;L23-L56](../../AMOALU/AMOALU.sv#L23-L56) | active | [C11](#case-11), [C10](#case-10), [C47](#case-47), [C62](#case-62) | PASS: 4 |
| S-CMD-DEFAULT | A-CMD-DEFAULT / inferred | [AMOALU/AMOALU.sv&#35;L17-L22,L57-L58,L100-L112](../../AMOALU/AMOALU.sv#L17-L22%2CL57-L58%2CL100-L112) | active | [C12](#case-12), [C48](#case-48), [C63](#case-63) | PASS: 3 |
| S-CMP-NARROW-NONCONTIG | A-CMP-NARROW / inferred | [AMOALU/AMOALU.sv&#35;L17-L22,L59-L99](../../AMOALU/AMOALU.sv#L17-L22%2CL59-L99) | deferred / 合法 mask 域未确认（O-MASK-DOMAIN）；非连续 popcount=2 mask 的 Mux1H OR/零路径是否属于要求未确认，不能作为正常功能激励扩大覆盖，也不能删除该行为记录 | No matching call-phase candidates recorded | — |
| S-CMP-NARROW-P1 | A-CMP-NARROW / inferred | [AMOALU/AMOALU.sv&#35;L17-L22,L59-L99](../../AMOALU/AMOALU.sv#L17-L22%2CL59-L99) | active | [C14](#case-14), [C15](#case-15), [C13](#case-13), [C49](#case-49), [C64](#case-64) | PASS: 5 |
| S-CMP-NARROW-P2 | A-CMP-NARROW / inferred | [AMOALU/AMOALU.sv&#35;L17-L22,L59-L99](../../AMOALU/AMOALU.sv#L17-L22%2CL59-L99) | active | [C16](#case-16), [C50](#case-50), [C65](#case-65) | PASS: 3 |
| S-CMP-ODD | A-CMP-ODD / inferred | [AMOALU/AMOALU.sv&#35;L17-L22,L59-L99](../../AMOALU/AMOALU.sv#L17-L22%2CL59-L99) | active | [C18](#case-18), [C17](#case-17), [C51](#case-51), [C66](#case-66) | PASS: 4 |
| S-CMP-WIDE-32 | A-CMP-WIDE / inferred | [AMOALU/AMOALU.sv&#35;L17-L22,L100-L108](../../AMOALU/AMOALU.sv#L17-L22%2CL100-L108) | active | [C20](#case-20), [C19](#case-19), [C52](#case-52), [C67](#case-67) | PASS: 4 |
| S-CMP-WIDE-64 | A-CMP-WIDE / inferred | [AMOALU/AMOALU.sv&#35;L17-L22,L100-L108](../../AMOALU/AMOALU.sv#L17-L22%2CL100-L108) | active | [C22](#case-22), [C21](#case-21), [C53](#case-53), [C68](#case-68) | PASS: 4 |
| S-IFACE-COMBO | A-IFACE / inferred | [AMOALU/AMOALU.sv&#35;L2-L8](../../AMOALU/AMOALU.sv#L2-L8) | active | [C23](#case-23), [C5](#case-5), [C54](#case-54), [C69](#case-69) | PASS: 4 |
| S-LOGIC-AND | A-LOGIC-AND / inferred | [AMOALU/AMOALU.sv&#35;L19-L21,L57-L58](../../AMOALU/AMOALU.sv#L19-L21%2CL57-L58) | active | [C24](#case-24), [C55](#case-55), [C70](#case-70) | PASS: 3 |
| S-LOGIC-OR | A-LOGIC-OR / inferred | [AMOALU/AMOALU.sv&#35;L19-L21,L57-L58](../../AMOALU/AMOALU.sv#L19-L21%2CL57-L58) | active | [C25](#case-25), [C56](#case-56), [C71](#case-71) | PASS: 3 |
| S-LOGIC-XOR | A-LOGIC-XOR / inferred | [AMOALU/AMOALU.sv&#35;L19-L21,L57-L58](../../AMOALU/AMOALU.sv#L19-L21%2CL57-L58) | active | [C26](#case-26), [C57](#case-57), [C72](#case-72) | PASS: 3 |
| S-MASK-MERGE | A-MASK / inferred | [AMOALU/AMOALU.sv&#35;L27-L37,L112](../../AMOALU/AMOALU.sv#L27-L37%2CL112) | active | [C27](#case-27), [C28](#case-28), [C58](#case-58), [C73](#case-73) | PASS: 4 |
| S-UNMASKED | A-UNMASKED / open | [AMOALU/AMOALU.scala&#35;L40,L119](../../AMOALU/AMOALU.scala#L40%2CL119) | deferred / 当前生成 RTL 未导出 out&#95;unmasked，缺少观察端口（O-UNMASKED）；需上层消费者或设计 owner 确认归属与是否重新导出后补测，确认前不得算作已证明 | No matching call-phase candidates recorded | — |

### Bug / issue records

Failed case count: 0. Current-run issue record count: 0. Independent root-cause count: not established. Each current failure needs its own CASE report.

### Detailed cases

Look up the exact nodeid in [cases.json](../results/20261225T120754Z-1b0e5e64/cases.json) for full phase fields, capture text and truncation counts. Scenario tags refer to the planned contracts above. Implementation status, accepted stimulus, actual comparisons and per-UID completion are not established by this run receipt. Captured messages are not parsed into comparisons, completion or effective seed evidence. Waveform links do not prove analysis or continued file availability.

<a id="case-1"></a>

<details><summary>C1 · PASS · tests/test&#95;api&#95;selftest.py::test&#95;api&#95;fixed&#95;expected&#95;mismatch&#95;is&#95;rejected&#95;before&#95;completion</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 485397; effective native seed: not proved by receipt.
- Native DUT: class: DUTAMOALU; source: /home/piyan/XS/workspace/output/task-000017/workspace/ut&#95;project/dut/AMOALU/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6e5e1a4a257f5125e2df8e3870cac02609ed1389ef22c74e5098f9c0744f4f07

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.007048401981592178 | not recorded |
| call | passed | 0.0011652009561657906 | not recorded |
| teardown | passed | 0.006486463127657771 | not recorded |

</details>

<a id="case-2"></a>

<details><summary>C2 · PASS · tests/test&#95;api&#95;selftest.py::test&#95;api&#95;offer&#95;respond&#95;complete&#95;lifecycle&#95;and&#95;fixed&#95;expected</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 485397; effective native seed: not proved by receipt.
- Native DUT: class: DUTAMOALU; source: /home/piyan/XS/workspace/output/task-000017/workspace/ut&#95;project/dut/AMOALU/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6e5e1a4a257f5125e2df8e3870cac02609ed1389ef22c74e5098f9c0744f4f07

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.031353393103927374 | not recorded |
| call | passed | 0.0016872810665518045 | not recorded |
| teardown | passed | 0.006497281836345792 | not recorded |

</details>

<a id="case-3"></a>

<details><summary>C3 · PASS · tests/test&#95;api&#95;selftest.py::test&#95;minimal&#95;legal&#95;api&#95;fixed&#95;answers&#95;cover&#95;active&#95;scenarios&#95;and&#95;match&#95;reference</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00012495904229581356 | not recorded |
| call | passed | 0.0002479099202901125 | not recorded |
| teardown | passed | 0.00010757404379546642 | not recorded |

</details>

<a id="case-4"></a>

<details><summary>C4 · PASS · tests/test&#95;api&#95;selftest.py::test&#95;request&#95;domain&#95;validation&#95;rejects&#95;bad&#95;fields&#95;and&#95;unknown&#95;keys</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0003103879280388355 | not recorded |
| call | passed | 0.00045296805910766125 | not recorded |
| teardown | passed | 0.00014172703959047794 | not recorded |

</details>

<a id="case-5"></a>

<details><summary>C5 · PASS · tests/test&#95;basic&#95;api.py::test&#95;basic&#95;api&#95;comb&#95;stable&#95;repeat&#95;and&#95;single&#95;byte&#95;change</summary>

- selftest: false; roles: api; scenario tags: S-IFACE-COMBO
- declared_native_seed: 485397; effective native seed: not proved by receipt.
- Native DUT: class: DUTAMOALU; source: /home/piyan/XS/workspace/output/task-000017/workspace/ut&#95;project/dut/AMOALU/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6e5e1a4a257f5125e2df8e3870cac02609ed1389ef22c74e5098f9c0744f4f07
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0073140698950737715 | not recorded |
| call | passed | 0.0028354099486023188 | not recorded |
| teardown | passed | 0.015851967968046665 | not recorded |

</details>

<a id="case-6"></a>

<details><summary>C6 · PASS · tests/test&#95;basic&#95;api.py::test&#95;basic&#95;api&#95;minimal&#95;case&#95;matches&#95;fixed&#95;expected&#91;API-ADD-ODD-P0&#93;</summary>

- selftest: false; roles: api; scenario tags: S-ADD-ODD
- declared_native_seed: 485397; effective native seed: not proved by receipt.
- Native DUT: class: DUTAMOALU; source: /home/piyan/XS/workspace/output/task-000017/workspace/ut&#95;project/dut/AMOALU/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6e5e1a4a257f5125e2df8e3870cac02609ed1389ef22c74e5098f9c0744f4f07
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.008459263946861029 | not recorded |
| call | passed | 0.0018224618397653103 | not recorded |
| teardown | passed | 0.017600988037884235 | not recorded |

</details>

<a id="case-7"></a>

<details><summary>C7 · PASS · tests/test&#95;basic&#95;api.py::test&#95;basic&#95;api&#95;minimal&#95;case&#95;matches&#95;fixed&#95;expected&#91;API-ADD-ODD-P3&#93;</summary>

- selftest: false; roles: api; scenario tags: S-ADD-ODD
- declared_native_seed: 485397; effective native seed: not proved by receipt.
- Native DUT: class: DUTAMOALU; source: /home/piyan/XS/workspace/output/task-000017/workspace/ut&#95;project/dut/AMOALU/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6e5e1a4a257f5125e2df8e3870cac02609ed1389ef22c74e5098f9c0744f4f07
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.009148052893579006 | not recorded |
| call | passed | 0.0019050179980695248 | not recorded |
| teardown | passed | 0.017792736180126667 | not recorded |

</details>

<a id="case-8"></a>

<details><summary>C8 · PASS · tests/test&#95;basic&#95;api.py::test&#95;basic&#95;api&#95;minimal&#95;case&#95;matches&#95;fixed&#95;expected&#91;API-ADD-P1&#93;</summary>

- selftest: false; roles: api; scenario tags: S-ADD-NARROW-P1
- declared_native_seed: 485397; effective native seed: not proved by receipt.
- Native DUT: class: DUTAMOALU; source: /home/piyan/XS/workspace/output/task-000017/workspace/ut&#95;project/dut/AMOALU/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6e5e1a4a257f5125e2df8e3870cac02609ed1389ef22c74e5098f9c0744f4f07
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.008607957046478987 | not recorded |
| call | passed | 0.001889155013486743 | not recorded |
| teardown | passed | 0.017975453985854983 | not recorded |

</details>

<a id="case-9"></a>

<details><summary>C9 · PASS · tests/test&#95;basic&#95;api.py::test&#95;basic&#95;api&#95;minimal&#95;case&#95;matches&#95;fixed&#95;expected&#91;API-ADD-P2&#93;</summary>

- selftest: false; roles: api; scenario tags: S-ADD-NARROW-P2
- declared_native_seed: 485397; effective native seed: not proved by receipt.
- Native DUT: class: DUTAMOALU; source: /home/piyan/XS/workspace/output/task-000017/workspace/ut&#95;project/dut/AMOALU/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6e5e1a4a257f5125e2df8e3870cac02609ed1389ef22c74e5098f9c0744f4f07
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.009133689105510712 | not recorded |
| call | passed | 0.0018990389071404934 | not recorded |
| teardown | passed | 0.01768414187245071 | not recorded |

</details>

<a id="case-10"></a>

<details><summary>C10 · PASS · tests/test&#95;basic&#95;api.py::test&#95;basic&#95;api&#95;minimal&#95;case&#95;matches&#95;fixed&#95;expected&#91;API-ADD-WIDE-CUT&#93;</summary>

- selftest: false; roles: api; scenario tags: S-ADD-WIDE-CARRY
- declared_native_seed: 485397; effective native seed: not proved by receipt.
- Native DUT: class: DUTAMOALU; source: /home/piyan/XS/workspace/output/task-000017/workspace/ut&#95;project/dut/AMOALU/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6e5e1a4a257f5125e2df8e3870cac02609ed1389ef22c74e5098f9c0744f4f07
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.008420920930802822 | not recorded |
| call | passed | 0.0018184438813477755 | not recorded |
| teardown | passed | 0.01766265300102532 | not recorded |

</details>

<a id="case-11"></a>

<details><summary>C11 · PASS · tests/test&#95;basic&#95;api.py::test&#95;basic&#95;api&#95;minimal&#95;case&#95;matches&#95;fixed&#95;expected&#91;API-ADD-WIDE-FULL&#93;</summary>

- selftest: false; roles: api; scenario tags: S-ADD-WIDE-CARRY
- declared_native_seed: 485397; effective native seed: not proved by receipt.
- Native DUT: class: DUTAMOALU; source: /home/piyan/XS/workspace/output/task-000017/workspace/ut&#95;project/dut/AMOALU/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6e5e1a4a257f5125e2df8e3870cac02609ed1389ef22c74e5098f9c0744f4f07
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.009989975020289421 | not recorded |
| call | passed | 0.0018670721910893917 | not recorded |
| teardown | passed | 0.017811550991609693 | not recorded |

</details>

<a id="case-12"></a>

<details><summary>C12 · PASS · tests/test&#95;basic&#95;api.py::test&#95;basic&#95;api&#95;minimal&#95;case&#95;matches&#95;fixed&#95;expected&#91;API-CMD-DEFAULT&#93;</summary>

- selftest: false; roles: api; scenario tags: S-CMD-DEFAULT
- declared_native_seed: 485397; effective native seed: not proved by receipt.
- Native DUT: class: DUTAMOALU; source: /home/piyan/XS/workspace/output/task-000017/workspace/ut&#95;project/dut/AMOALU/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6e5e1a4a257f5125e2df8e3870cac02609ed1389ef22c74e5098f9c0744f4f07
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.007447674870491028 | not recorded |
| call | passed | 0.001637972891330719 | not recorded |
| teardown | passed | 0.01642953115515411 | not recorded |

</details>

<a id="case-13"></a>

<details><summary>C13 · PASS · tests/test&#95;basic&#95;api.py::test&#95;basic&#95;api&#95;minimal&#95;case&#95;matches&#95;fixed&#95;expected&#91;API-CMP-N1-MAX-S&#93;</summary>

- selftest: false; roles: api; scenario tags: S-CMP-NARROW-P1
- declared_native_seed: 485397; effective native seed: not proved by receipt.
- Native DUT: class: DUTAMOALU; source: /home/piyan/XS/workspace/output/task-000017/workspace/ut&#95;project/dut/AMOALU/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6e5e1a4a257f5125e2df8e3870cac02609ed1389ef22c74e5098f9c0744f4f07
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.007824525004252791 | not recorded |
| call | passed | 0.0015897380653768778 | not recorded |
| teardown | passed | 0.036227867007255554 | not recorded |

</details>

<a id="case-14"></a>

<details><summary>C14 · PASS · tests/test&#95;basic&#95;api.py::test&#95;basic&#95;api&#95;minimal&#95;case&#95;matches&#95;fixed&#95;expected&#91;API-CMP-N1-MIN-S&#93;</summary>

- selftest: false; roles: api; scenario tags: S-CMP-NARROW-P1
- declared_native_seed: 485397; effective native seed: not proved by receipt.
- Native DUT: class: DUTAMOALU; source: /home/piyan/XS/workspace/output/task-000017/workspace/ut&#95;project/dut/AMOALU/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6e5e1a4a257f5125e2df8e3870cac02609ed1389ef22c74e5098f9c0744f4f07
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.008590291952714324 | not recorded |
| call | passed | 0.0018600048497319221 | not recorded |
| teardown | passed | 0.01770574110560119 | not recorded |

</details>

<a id="case-15"></a>

<details><summary>C15 · PASS · tests/test&#95;basic&#95;api.py::test&#95;basic&#95;api&#95;minimal&#95;case&#95;matches&#95;fixed&#95;expected&#91;API-CMP-N1-MIN-U&#93;</summary>

- selftest: false; roles: api; scenario tags: S-CMP-NARROW-P1
- declared_native_seed: 485397; effective native seed: not proved by receipt.
- Native DUT: class: DUTAMOALU; source: /home/piyan/XS/workspace/output/task-000017/workspace/ut&#95;project/dut/AMOALU/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6e5e1a4a257f5125e2df8e3870cac02609ed1389ef22c74e5098f9c0744f4f07
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.008331904886290431 | not recorded |
| call | passed | 0.0018911028746515512 | not recorded |
| teardown | passed | 0.12451289710588753 | not recorded |

</details>

<a id="case-16"></a>

<details><summary>C16 · PASS · tests/test&#95;basic&#95;api.py::test&#95;basic&#95;api&#95;minimal&#95;case&#95;matches&#95;fixed&#95;expected&#91;API-CMP-N2-MAX-U&#93;</summary>

- selftest: false; roles: api; scenario tags: S-CMP-NARROW-P2
- declared_native_seed: 485397; effective native seed: not proved by receipt.
- Native DUT: class: DUTAMOALU; source: /home/piyan/XS/workspace/output/task-000017/workspace/ut&#95;project/dut/AMOALU/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6e5e1a4a257f5125e2df8e3870cac02609ed1389ef22c74e5098f9c0744f4f07
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.007663454860448837 | not recorded |
| call | passed | 0.0015389909967780113 | not recorded |
| teardown | passed | 0.01591930096037686 | not recorded |

</details>

<a id="case-17"></a>

<details><summary>C17 · PASS · tests/test&#95;basic&#95;api.py::test&#95;basic&#95;api&#95;minimal&#95;case&#95;matches&#95;fixed&#95;expected&#91;API-CMP-ODD-P0&#93;</summary>

- selftest: false; roles: api; scenario tags: S-CMP-ODD
- declared_native_seed: 485397; effective native seed: not proved by receipt.
- Native DUT: class: DUTAMOALU; source: /home/piyan/XS/workspace/output/task-000017/workspace/ut&#95;project/dut/AMOALU/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6e5e1a4a257f5125e2df8e3870cac02609ed1389ef22c74e5098f9c0744f4f07
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.008687191875651479 | not recorded |
| call | passed | 0.0017217558342963457 | not recorded |
| teardown | passed | 0.015335462987422943 | not recorded |

</details>

<a id="case-18"></a>

<details><summary>C18 · PASS · tests/test&#95;basic&#95;api.py::test&#95;basic&#95;api&#95;minimal&#95;case&#95;matches&#95;fixed&#95;expected&#91;API-CMP-ODD-P3&#93;</summary>

- selftest: false; roles: api; scenario tags: S-CMP-ODD
- declared_native_seed: 485397; effective native seed: not proved by receipt.
- Native DUT: class: DUTAMOALU; source: /home/piyan/XS/workspace/output/task-000017/workspace/ut&#95;project/dut/AMOALU/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6e5e1a4a257f5125e2df8e3870cac02609ed1389ef22c74e5098f9c0744f4f07
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.008830159902572632 | not recorded |
| call | passed | 0.0020136600360274315 | not recorded |
| teardown | passed | 0.020221292972564697 | not recorded |

</details>

<a id="case-19"></a>

<details><summary>C19 · PASS · tests/test&#95;basic&#95;api.py::test&#95;basic&#95;api&#95;minimal&#95;case&#95;matches&#95;fixed&#95;expected&#91;API-CMP-W32-MASK2-ZERO&#93;</summary>

- selftest: false; roles: api; scenario tags: S-CMP-WIDE-32
- declared_native_seed: 485397; effective native seed: not proved by receipt.
- Native DUT: class: DUTAMOALU; source: /home/piyan/XS/workspace/output/task-000017/workspace/ut&#95;project/dut/AMOALU/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6e5e1a4a257f5125e2df8e3870cac02609ed1389ef22c74e5098f9c0744f4f07
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00853089801967144 | not recorded |
| call | passed | 0.0018735798075795174 | not recorded |
| teardown | passed | 0.018472136929631233 | not recorded |

</details>

<a id="case-20"></a>

<details><summary>C20 · PASS · tests/test&#95;basic&#95;api.py::test&#95;basic&#95;api&#95;minimal&#95;case&#95;matches&#95;fixed&#95;expected&#91;API-CMP-W32-MAX-U&#93;</summary>

- selftest: false; roles: api; scenario tags: S-CMP-WIDE-32
- declared_native_seed: 485397; effective native seed: not proved by receipt.
- Native DUT: class: DUTAMOALU; source: /home/piyan/XS/workspace/output/task-000017/workspace/ut&#95;project/dut/AMOALU/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6e5e1a4a257f5125e2df8e3870cac02609ed1389ef22c74e5098f9c0744f4f07
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.008569475961849093 | not recorded |
| call | passed | 0.001893860986456275 | not recorded |
| teardown | passed | 0.019525542855262756 | not recorded |

</details>

<a id="case-21"></a>

<details><summary>C21 · PASS · tests/test&#95;basic&#95;api.py::test&#95;basic&#95;api&#95;minimal&#95;case&#95;matches&#95;fixed&#95;expected&#91;API-CMP-W64-MAX-S&#93;</summary>

- selftest: false; roles: api; scenario tags: S-CMP-WIDE-64
- declared_native_seed: 485397; effective native seed: not proved by receipt.
- Native DUT: class: DUTAMOALU; source: /home/piyan/XS/workspace/output/task-000017/workspace/ut&#95;project/dut/AMOALU/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6e5e1a4a257f5125e2df8e3870cac02609ed1389ef22c74e5098f9c0744f4f07
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.008502364857122302 | not recorded |
| call | passed | 0.0019725169986486435 | not recorded |
| teardown | passed | 0.017759016947820783 | not recorded |

</details>

<a id="case-22"></a>

<details><summary>C22 · PASS · tests/test&#95;basic&#95;api.py::test&#95;basic&#95;api&#95;minimal&#95;case&#95;matches&#95;fixed&#95;expected&#91;API-CMP-W64-MIN-S&#93;</summary>

- selftest: false; roles: api; scenario tags: S-CMP-WIDE-64
- declared_native_seed: 485397; effective native seed: not proved by receipt.
- Native DUT: class: DUTAMOALU; source: /home/piyan/XS/workspace/output/task-000017/workspace/ut&#95;project/dut/AMOALU/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6e5e1a4a257f5125e2df8e3870cac02609ed1389ef22c74e5098f9c0744f4f07
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.007219146005809307 | not recorded |
| call | passed | 0.0015535310376435518 | not recorded |
| teardown | passed | 0.01733324397355318 | not recorded |

</details>

<a id="case-23"></a>

<details><summary>C23 · PASS · tests/test&#95;basic&#95;api.py::test&#95;basic&#95;api&#95;minimal&#95;case&#95;matches&#95;fixed&#95;expected&#91;API-IFACE-XOR&#93;</summary>

- selftest: false; roles: api; scenario tags: S-IFACE-COMBO
- declared_native_seed: 485397; effective native seed: not proved by receipt.
- Native DUT: class: DUTAMOALU; source: /home/piyan/XS/workspace/output/task-000017/workspace/ut&#95;project/dut/AMOALU/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6e5e1a4a257f5125e2df8e3870cac02609ed1389ef22c74e5098f9c0744f4f07
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.008765948936343193 | not recorded |
| call | passed | 0.0022604649420827627 | not recorded |
| teardown | passed | 0.019605302019044757 | not recorded |

</details>

<a id="case-24"></a>

<details><summary>C24 · PASS · tests/test&#95;basic&#95;api.py::test&#95;basic&#95;api&#95;minimal&#95;case&#95;matches&#95;fixed&#95;expected&#91;API-LOGIC-AND&#93;</summary>

- selftest: false; roles: api; scenario tags: S-LOGIC-AND
- declared_native_seed: 485397; effective native seed: not proved by receipt.
- Native DUT: class: DUTAMOALU; source: /home/piyan/XS/workspace/output/task-000017/workspace/ut&#95;project/dut/AMOALU/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6e5e1a4a257f5125e2df8e3870cac02609ed1389ef22c74e5098f9c0744f4f07
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.008421695092692971 | not recorded |
| call | passed | 0.001814726972952485 | not recorded |
| teardown | passed | 0.019114290829747915 | not recorded |

</details>

<a id="case-25"></a>

<details><summary>C25 · PASS · tests/test&#95;basic&#95;api.py::test&#95;basic&#95;api&#95;minimal&#95;case&#95;matches&#95;fixed&#95;expected&#91;API-LOGIC-OR&#93;</summary>

- selftest: false; roles: api; scenario tags: S-LOGIC-OR
- declared_native_seed: 485397; effective native seed: not proved by receipt.
- Native DUT: class: DUTAMOALU; source: /home/piyan/XS/workspace/output/task-000017/workspace/ut&#95;project/dut/AMOALU/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6e5e1a4a257f5125e2df8e3870cac02609ed1389ef22c74e5098f9c0744f4f07
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.008742789970710874 | not recorded |
| call | passed | 0.0018728319555521011 | not recorded |
| teardown | passed | 0.01780317211523652 | not recorded |

</details>

<a id="case-26"></a>

<details><summary>C26 · PASS · tests/test&#95;basic&#95;api.py::test&#95;basic&#95;api&#95;minimal&#95;case&#95;matches&#95;fixed&#95;expected&#91;API-LOGIC-XOR&#93;</summary>

- selftest: false; roles: api; scenario tags: S-LOGIC-XOR
- declared_native_seed: 485397; effective native seed: not proved by receipt.
- Native DUT: class: DUTAMOALU; source: /home/piyan/XS/workspace/output/task-000017/workspace/ut&#95;project/dut/AMOALU/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6e5e1a4a257f5125e2df8e3870cac02609ed1389ef22c74e5098f9c0744f4f07
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.008397680008783937 | not recorded |
| call | passed | 0.0018506029155105352 | not recorded |
| teardown | passed | 0.017619808204472065 | not recorded |

</details>

<a id="case-27"></a>

<details><summary>C27 · PASS · tests/test&#95;basic&#95;api.py::test&#95;basic&#95;api&#95;minimal&#95;case&#95;matches&#95;fixed&#95;expected&#91;API-MASK-MIX&#93;</summary>

- selftest: false; roles: api; scenario tags: S-MASK-MERGE
- declared_native_seed: 485397; effective native seed: not proved by receipt.
- Native DUT: class: DUTAMOALU; source: /home/piyan/XS/workspace/output/task-000017/workspace/ut&#95;project/dut/AMOALU/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6e5e1a4a257f5125e2df8e3870cac02609ed1389ef22c74e5098f9c0744f4f07
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.008527969941496849 | not recorded |
| call | passed | 0.001838407013565302 | not recorded |
| teardown | passed | 0.01880081300623715 | not recorded |

</details>

<a id="case-28"></a>

<details><summary>C28 · PASS · tests/test&#95;basic&#95;api.py::test&#95;basic&#95;api&#95;minimal&#95;case&#95;matches&#95;fixed&#95;expected&#91;API-MASK-ZERO&#93;</summary>

- selftest: false; roles: api; scenario tags: S-MASK-MERGE
- declared_native_seed: 485397; effective native seed: not proved by receipt.
- Native DUT: class: DUTAMOALU; source: /home/piyan/XS/workspace/output/task-000017/workspace/ut&#95;project/dut/AMOALU/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6e5e1a4a257f5125e2df8e3870cac02609ed1389ef22c74e5098f9c0744f4f07
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.008445436134934425 | not recorded |
| call | passed | 0.0018021049909293652 | not recorded |
| teardown | passed | 0.0179300419986248 | not recorded |

</details>

<a id="case-29"></a>

<details><summary>C29 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;bundle&#95;binds&#95;real&#95;amoalu&#95;ports&#95;and&#95;samples&#95;same&#95;tick</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 485397; effective native seed: not proved by receipt.
- Native DUT: class: DUTAMOALU; source: /home/piyan/XS/workspace/output/task-000017/workspace/ut&#95;project/dut/AMOALU/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6e5e1a4a257f5125e2df8e3870cac02609ed1389ef22c74e5098f9c0744f4f07

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.005245601991191506 | not recorded |
| call | passed | 0.0008643080946058035 | not recorded |
| teardown | passed | 0.005704595940187573 | not recorded |

</details>

<a id="case-30"></a>

<details><summary>C30 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;drive&#95;inputs&#95;rejects&#95;incomplete&#95;extra&#95;or&#95;wrong&#95;owner</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 485397; effective native seed: not proved by receipt.
- Native DUT: class: DUTAMOALU; source: /home/piyan/XS/workspace/output/task-000017/workspace/ut&#95;project/dut/AMOALU/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6e5e1a4a257f5125e2df8e3870cac02609ed1389ef22c74e5098f9c0744f4f07

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.005213051103055477 | not recorded |
| call | passed | 0.0005157568957656622 | not recorded |
| teardown | passed | 0.005950760096311569 | not recorded |

</details>

<a id="case-31"></a>

<details><summary>C31 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;port&#95;ownership&#95;rejects&#95;duplicate&#95;claim&#95;and&#95;conflict</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00010866695083677769 | not recorded |
| call | passed | 0.00020936899818480015 | not recorded |
| teardown | passed | 0.00012237811461091042 | not recorded |

</details>

<a id="case-32"></a>

<details><summary>C32 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;validate&#95;rejects&#95;missing&#95;wrong&#95;width&#95;wrong&#95;direction&#95;and&#95;extra&#95;port</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00017973920330405235 | not recorded |
| call | passed | 0.00026855594478547573 | not recorded |
| teardown | passed | 0.00013602199032902718 | not recorded |

</details>

<a id="case-33"></a>

<details><summary>C33 · PASS · tests/test&#95;coverage&#95;selftest.py::test&#95;auxiliary&#95;capture&#95;false&#95;group&#95;local&#95;assertions</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00012691505253314972 | not recorded |
| call | passed | 0.0013488929253071547 | not recorded |
| teardown | passed | 0.00010777986608445644 | not recorded |

</details>

<a id="case-34"></a>

<details><summary>C34 · PASS · tests/test&#95;coverage&#95;selftest.py::test&#95;coverage&#95;traceability&#95;and&#95;definitions</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00014344998635351658 | not recorded |
| call | passed | 0.005777421174570918 | not recorded |
| teardown | passed | 0.0001279211137443781 | not recorded |

</details>

<a id="case-35"></a>

<details><summary>C35 · PASS · tests/test&#95;coverage&#95;selftest.py::test&#95;formal&#95;group&#95;default&#95;cmd&#95;sampling&#95;hits&#95;integer&#95;bins&#95;and&#95;cross</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0001053099986165762 | not recorded |
| call | passed | 0.014433158095926046 | not recorded |
| teardown | passed | 0.0001421028282493353 | not recorded |

</details>

<a id="case-36"></a>

<details><summary>C36 · PASS · tests/test&#95;coverage&#95;selftest.py::test&#95;formal&#95;group&#95;ignore&#95;bins&#95;are&#95;recorded&#95;not&#95;counted</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00010738102719187737 | not recorded |
| call | passed | 0.0023079169914126396 | not recorded |
| teardown | passed | 0.00010253093205392361 | not recorded |

</details>

<a id="case-37"></a>

<details><summary>C37 · PASS · tests/test&#95;coverage&#95;selftest.py::test&#95;formal&#95;group&#95;sampling&#95;requires&#95;comparison&#95;and&#95;derives&#95;fields</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.000123647041618824 | not recorded |
| call | passed | 0.005164304981008172 | not recorded |
| teardown | passed | 0.00012034992687404156 | not recorded |

</details>

<a id="case-38"></a>

<details><summary>C38 · PASS · tests/test&#95;coverage&#95;selftest.py::test&#95;formal&#95;group&#95;unclassified&#95;cmd&#95;recorded&#95;as&#95;ignore</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0001643721479922533 | not recorded |
| call | passed | 0.0046280608512461185 | not recorded |
| teardown | passed | 0.00011596595868468285 | not recorded |

</details>

<a id="case-39"></a>

<details><summary>C39 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;checker&#95;rejects&#95;single&#95;field&#95;errors</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 485397; effective native seed: not proved by receipt.
- Native DUT: class: DUTAMOALU; source: /home/piyan/XS/workspace/output/task-000017/workspace/ut&#95;project/dut/AMOALU/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6e5e1a4a257f5125e2df8e3870cac02609ed1389ef22c74e5098f9c0744f4f07

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0070480420254170895 | not recorded |
| call | passed | 0.001244676997885108 | not recorded |
| teardown | passed | 0.006799678085371852 | not recorded |

</details>

<a id="case-40"></a>

<details><summary>C40 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;coverage&#95;sampling&#95;uses&#95;same&#95;compared&#95;snapshot</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 485397; effective native seed: not proved by receipt.
- Native DUT: class: DUTAMOALU; source: /home/piyan/XS/workspace/output/task-000017/workspace/ut&#95;project/dut/AMOALU/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6e5e1a4a257f5125e2df8e3870cac02609ed1389ef22c74e5098f9c0744f4f07

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.005267166066914797 | not recorded |
| call | passed | 0.006804286036640406 | not recorded |
| teardown | passed | 0.006216483889147639 | not recorded |

</details>

<a id="case-41"></a>

<details><summary>C41 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;finish&#95;does&#95;not&#95;clear&#95;outstanding&#95;observation&#95;debt</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 485397; effective native seed: not proved by receipt.
- Native DUT: class: DUTAMOALU; source: /home/piyan/XS/workspace/output/task-000017/workspace/ut&#95;project/dut/AMOALU/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6e5e1a4a257f5125e2df8e3870cac02609ed1389ef22c74e5098f9c0744f4f07

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.005550062982365489 | not recorded |
| call | passed | 0.0021693268790841103 | not recorded |
| teardown | passed | 0.005983397830277681 | not recorded |

</details>

<a id="case-42"></a>

<details><summary>C42 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;legal&#95;transactions&#95;pass&#95;with&#95;same&#95;phase&#95;snapshot&#95;and&#95;finish</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 485397; effective native seed: not proved by receipt.
- Native DUT: class: DUTAMOALU; source: /home/piyan/XS/workspace/output/task-000017/workspace/ut&#95;project/dut/AMOALU/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6e5e1a4a257f5125e2df8e3870cac02609ed1389ef22c74e5098f9c0744f4f07

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.007169921882450581 | not recorded |
| call | passed | 0.00423164083622396 | not recorded |
| teardown | passed | 0.006390162976458669 | not recorded |

</details>

<a id="case-43"></a>

<details><summary>C43 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;wrong&#95;expected&#95;is&#95;rejected&#95;without&#95;coverage&#95;credit</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 485397; effective native seed: not proved by receipt.
- Native DUT: class: DUTAMOALU; source: /home/piyan/XS/workspace/output/task-000017/workspace/ut&#95;project/dut/AMOALU/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6e5e1a4a257f5125e2df8e3870cac02609ed1389ef22c74e5098f9c0744f4f07

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.005378287052735686 | not recorded |
| call | passed | 0.010980675928294659 | not recorded |
| teardown | passed | 0.11055140104144812 | not recorded |

</details>

<a id="case-44"></a>

<details><summary>C44 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;scenario&#95;add&#95;narrow&#95;p1</summary>

- selftest: false; roles: random; scenario tags: S-ADD-NARROW-P1
- declared_native_seed: 485397; effective native seed: not proved by receipt.
- Native DUT: class: DUTAMOALU; source: /home/piyan/XS/workspace/output/task-000017/workspace/ut&#95;project/dut/AMOALU/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6e5e1a4a257f5125e2df8e3870cac02609ed1389ef22c74e5098f9c0744f4f07
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0074623089749366045 | not recorded |
| call | passed | 0.023200595984235406 | not recorded |
| teardown | passed | 0.016853420063853264 | not recorded |

</details>

<a id="case-45"></a>

<details><summary>C45 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;scenario&#95;add&#95;narrow&#95;p2</summary>

- selftest: false; roles: random; scenario tags: S-ADD-NARROW-P2
- declared_native_seed: 485397; effective native seed: not proved by receipt.
- Native DUT: class: DUTAMOALU; source: /home/piyan/XS/workspace/output/task-000017/workspace/ut&#95;project/dut/AMOALU/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6e5e1a4a257f5125e2df8e3870cac02609ed1389ef22c74e5098f9c0744f4f07
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.007301534991711378 | not recorded |
| call | passed | 0.022089289966970682 | not recorded |
| teardown | passed | 0.016544603975489736 | not recorded |

</details>

<a id="case-46"></a>

<details><summary>C46 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;scenario&#95;add&#95;odd</summary>

- selftest: false; roles: random; scenario tags: S-ADD-ODD
- declared_native_seed: 485397; effective native seed: not proved by receipt.
- Native DUT: class: DUTAMOALU; source: /home/piyan/XS/workspace/output/task-000017/workspace/ut&#95;project/dut/AMOALU/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6e5e1a4a257f5125e2df8e3870cac02609ed1389ef22c74e5098f9c0744f4f07
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.007390740094706416 | not recorded |
| call | passed | 0.017293309094384313 | not recorded |
| teardown | passed | 0.015819628024473786 | not recorded |

</details>

<a id="case-47"></a>

<details><summary>C47 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;scenario&#95;add&#95;wide&#95;carry</summary>

- selftest: false; roles: random; scenario tags: S-ADD-WIDE-CARRY
- declared_native_seed: 485397; effective native seed: not proved by receipt.
- Native DUT: class: DUTAMOALU; source: /home/piyan/XS/workspace/output/task-000017/workspace/ut&#95;project/dut/AMOALU/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6e5e1a4a257f5125e2df8e3870cac02609ed1389ef22c74e5098f9c0744f4f07
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0077931820414960384 | not recorded |
| call | passed | 0.02108294004574418 | not recorded |
| teardown | passed | 0.01613526395522058 | not recorded |

</details>

<a id="case-48"></a>

<details><summary>C48 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;scenario&#95;cmd&#95;default</summary>

- selftest: false; roles: random; scenario tags: S-CMD-DEFAULT
- declared_native_seed: 485397; effective native seed: not proved by receipt.
- Native DUT: class: DUTAMOALU; source: /home/piyan/XS/workspace/output/task-000017/workspace/ut&#95;project/dut/AMOALU/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6e5e1a4a257f5125e2df8e3870cac02609ed1389ef22c74e5098f9c0744f4f07
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.007480243919417262 | not recorded |
| call | passed | 0.016338782152161002 | not recorded |
| teardown | passed | 0.12494758493267 | not recorded |

</details>

<a id="case-49"></a>

<details><summary>C49 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;scenario&#95;cmp&#95;narrow&#95;p1</summary>

- selftest: false; roles: random; scenario tags: S-CMP-NARROW-P1
- declared_native_seed: 485397; effective native seed: not proved by receipt.
- Native DUT: class: DUTAMOALU; source: /home/piyan/XS/workspace/output/task-000017/workspace/ut&#95;project/dut/AMOALU/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6e5e1a4a257f5125e2df8e3870cac02609ed1389ef22c74e5098f9c0744f4f07
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.007407000055536628 | not recorded |
| call | passed | 0.022879571886733174 | not recorded |
| teardown | passed | 0.01628229394555092 | not recorded |

</details>

<a id="case-50"></a>

<details><summary>C50 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;scenario&#95;cmp&#95;narrow&#95;p2</summary>

- selftest: false; roles: random; scenario tags: S-CMP-NARROW-P2
- declared_native_seed: 485397; effective native seed: not proved by receipt.
- Native DUT: class: DUTAMOALU; source: /home/piyan/XS/workspace/output/task-000017/workspace/ut&#95;project/dut/AMOALU/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6e5e1a4a257f5125e2df8e3870cac02609ed1389ef22c74e5098f9c0744f4f07
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00744822109118104 | not recorded |
| call | passed | 0.02327410993166268 | not recorded |
| teardown | passed | 0.016219940036535263 | not recorded |

</details>

<a id="case-51"></a>

<details><summary>C51 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;scenario&#95;cmp&#95;odd</summary>

- selftest: false; roles: random; scenario tags: S-CMP-ODD
- declared_native_seed: 485397; effective native seed: not proved by receipt.
- Native DUT: class: DUTAMOALU; source: /home/piyan/XS/workspace/output/task-000017/workspace/ut&#95;project/dut/AMOALU/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6e5e1a4a257f5125e2df8e3870cac02609ed1389ef22c74e5098f9c0744f4f07
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.007428972981870174 | not recorded |
| call | passed | 0.01677954592742026 | not recorded |
| teardown | passed | 0.01569395186379552 | not recorded |

</details>

<a id="case-52"></a>

<details><summary>C52 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;scenario&#95;cmp&#95;wide&#95;32</summary>

- selftest: false; roles: random; scenario tags: S-CMP-WIDE-32
- declared_native_seed: 485397; effective native seed: not proved by receipt.
- Native DUT: class: DUTAMOALU; source: /home/piyan/XS/workspace/output/task-000017/workspace/ut&#95;project/dut/AMOALU/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6e5e1a4a257f5125e2df8e3870cac02609ed1389ef22c74e5098f9c0744f4f07
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.008524797856807709 | not recorded |
| call | passed | 0.02286682208068669 | not recorded |
| teardown | passed | 0.015954633010551333 | not recorded |

</details>

<a id="case-53"></a>

<details><summary>C53 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;scenario&#95;cmp&#95;wide&#95;64</summary>

- selftest: false; roles: random; scenario tags: S-CMP-WIDE-64
- declared_native_seed: 485397; effective native seed: not proved by receipt.
- Native DUT: class: DUTAMOALU; source: /home/piyan/XS/workspace/output/task-000017/workspace/ut&#95;project/dut/AMOALU/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6e5e1a4a257f5125e2df8e3870cac02609ed1389ef22c74e5098f9c0744f4f07
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.007475381018593907 | not recorded |
| call | passed | 0.0225890320725739 | not recorded |
| teardown | passed | 0.016030743019655347 | not recorded |

</details>

<a id="case-54"></a>

<details><summary>C54 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;scenario&#95;iface&#95;combo</summary>

- selftest: false; roles: random; scenario tags: S-IFACE-COMBO
- declared_native_seed: 485397; effective native seed: not proved by receipt.
- Native DUT: class: DUTAMOALU; source: /home/piyan/XS/workspace/output/task-000017/workspace/ut&#95;project/dut/AMOALU/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6e5e1a4a257f5125e2df8e3870cac02609ed1389ef22c74e5098f9c0744f4f07
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.007635327056050301 | not recorded |
| call | passed | 0.02539572585374117 | not recorded |
| teardown | passed | 0.016865139827132225 | not recorded |

</details>

<a id="case-55"></a>

<details><summary>C55 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;scenario&#95;logic&#95;and</summary>

- selftest: false; roles: random; scenario tags: S-LOGIC-AND
- declared_native_seed: 485397; effective native seed: not proved by receipt.
- Native DUT: class: DUTAMOALU; source: /home/piyan/XS/workspace/output/task-000017/workspace/ut&#95;project/dut/AMOALU/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6e5e1a4a257f5125e2df8e3870cac02609ed1389ef22c74e5098f9c0744f4f07
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.007304695202037692 | not recorded |
| call | passed | 0.01642910484224558 | not recorded |
| teardown | passed | 0.016522265039384365 | not recorded |

</details>

<a id="case-56"></a>

<details><summary>C56 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;scenario&#95;logic&#95;or</summary>

- selftest: false; roles: random; scenario tags: S-LOGIC-OR
- declared_native_seed: 485397; effective native seed: not proved by receipt.
- Native DUT: class: DUTAMOALU; source: /home/piyan/XS/workspace/output/task-000017/workspace/ut&#95;project/dut/AMOALU/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6e5e1a4a257f5125e2df8e3870cac02609ed1389ef22c74e5098f9c0744f4f07
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.007362772943452001 | not recorded |
| call | passed | 0.017586176050826907 | not recorded |
| teardown | passed | 0.016744811087846756 | not recorded |

</details>

<a id="case-57"></a>

<details><summary>C57 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;scenario&#95;logic&#95;xor</summary>

- selftest: false; roles: random; scenario tags: S-LOGIC-XOR
- declared_native_seed: 485397; effective native seed: not proved by receipt.
- Native DUT: class: DUTAMOALU; source: /home/piyan/XS/workspace/output/task-000017/workspace/ut&#95;project/dut/AMOALU/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6e5e1a4a257f5125e2df8e3870cac02609ed1389ef22c74e5098f9c0744f4f07
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0073519060388207436 | not recorded |
| call | passed | 0.017566917929798365 | not recorded |
| teardown | passed | 0.015499844215810299 | not recorded |

</details>

<a id="case-58"></a>

<details><summary>C58 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;scenario&#95;mask&#95;merge</summary>

- selftest: false; roles: random; scenario tags: S-MASK-MERGE
- declared_native_seed: 485397; effective native seed: not proved by receipt.
- Native DUT: class: DUTAMOALU; source: /home/piyan/XS/workspace/output/task-000017/workspace/ut&#95;project/dut/AMOALU/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6e5e1a4a257f5125e2df8e3870cac02609ed1389ef22c74e5098f9c0744f4f07
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0074597871862351894 | not recorded |
| call | passed | 0.024230449926108122 | not recorded |
| teardown | passed | 0.017685615923255682 | not recorded |

</details>

<a id="case-59"></a>

<details><summary>C59 · PASS · tests/test&#95;scenarios.py::test&#95;scenario&#95;add&#95;narrow&#95;p1</summary>

- selftest: false; roles: —; scenario tags: S-ADD-NARROW-P1
- declared_native_seed: 485397; effective native seed: not proved by receipt.
- Native DUT: class: DUTAMOALU; source: /home/piyan/XS/workspace/output/task-000017/workspace/ut&#95;project/dut/AMOALU/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6e5e1a4a257f5125e2df8e3870cac02609ed1389ef22c74e5098f9c0744f4f07
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0075156299863010645 | not recorded |
| call | passed | 0.0292648549657315 | not recorded |
| teardown | passed | 0.017134362133219838 | not recorded |

</details>

<a id="case-60"></a>

<details><summary>C60 · PASS · tests/test&#95;scenarios.py::test&#95;scenario&#95;add&#95;narrow&#95;p2</summary>

- selftest: false; roles: —; scenario tags: S-ADD-NARROW-P2
- declared_native_seed: 485397; effective native seed: not proved by receipt.
- Native DUT: class: DUTAMOALU; source: /home/piyan/XS/workspace/output/task-000017/workspace/ut&#95;project/dut/AMOALU/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6e5e1a4a257f5125e2df8e3870cac02609ed1389ef22c74e5098f9c0744f4f07
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.008245195960626006 | not recorded |
| call | passed | 0.014338860986754298 | not recorded |
| teardown | passed | 0.016022718977183104 | not recorded |

</details>

<a id="case-61"></a>

<details><summary>C61 · PASS · tests/test&#95;scenarios.py::test&#95;scenario&#95;add&#95;odd</summary>

- selftest: false; roles: —; scenario tags: S-ADD-ODD
- declared_native_seed: 485397; effective native seed: not proved by receipt.
- Native DUT: class: DUTAMOALU; source: /home/piyan/XS/workspace/output/task-000017/workspace/ut&#95;project/dut/AMOALU/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6e5e1a4a257f5125e2df8e3870cac02609ed1389ef22c74e5098f9c0744f4f07
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.007423191796988249 | not recorded |
| call | passed | 0.009563870960846543 | not recorded |
| teardown | passed | 0.01546908519230783 | not recorded |

</details>

<a id="case-62"></a>

<details><summary>C62 · PASS · tests/test&#95;scenarios.py::test&#95;scenario&#95;add&#95;wide&#95;carry</summary>

- selftest: false; roles: —; scenario tags: S-ADD-WIDE-CARRY
- declared_native_seed: 485397; effective native seed: not proved by receipt.
- Native DUT: class: DUTAMOALU; source: /home/piyan/XS/workspace/output/task-000017/workspace/ut&#95;project/dut/AMOALU/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6e5e1a4a257f5125e2df8e3870cac02609ed1389ef22c74e5098f9c0744f4f07
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01009292178787291 | not recorded |
| call | passed | 0.027713024988770485 | not recorded |
| teardown | passed | 0.0172733620274812 | not recorded |

</details>

<a id="case-63"></a>

<details><summary>C63 · PASS · tests/test&#95;scenarios.py::test&#95;scenario&#95;cmd&#95;default</summary>

- selftest: false; roles: —; scenario tags: S-CMD-DEFAULT
- declared_native_seed: 485397; effective native seed: not proved by receipt.
- Native DUT: class: DUTAMOALU; source: /home/piyan/XS/workspace/output/task-000017/workspace/ut&#95;project/dut/AMOALU/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6e5e1a4a257f5125e2df8e3870cac02609ed1389ef22c74e5098f9c0744f4f07
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.008570828009396791 | not recorded |
| call | passed | 0.02639590296894312 | not recorded |
| teardown | passed | 0.017643950879573822 | not recorded |

</details>

<a id="case-64"></a>

<details><summary>C64 · PASS · tests/test&#95;scenarios.py::test&#95;scenario&#95;cmp&#95;narrow&#95;p1</summary>

- selftest: false; roles: —; scenario tags: S-CMP-NARROW-P1
- declared_native_seed: 485397; effective native seed: not proved by receipt.
- Native DUT: class: DUTAMOALU; source: /home/piyan/XS/workspace/output/task-000017/workspace/ut&#95;project/dut/AMOALU/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6e5e1a4a257f5125e2df8e3870cac02609ed1389ef22c74e5098f9c0744f4f07
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00796599593013525 | not recorded |
| call | passed | 0.11281680990941823 | not recorded |
| teardown | passed | 0.06492532999254763 | not recorded |

</details>

<a id="case-65"></a>

<details><summary>C65 · PASS · tests/test&#95;scenarios.py::test&#95;scenario&#95;cmp&#95;narrow&#95;p2</summary>

- selftest: false; roles: —; scenario tags: S-CMP-NARROW-P2
- declared_native_seed: 485397; effective native seed: not proved by receipt.
- Native DUT: class: DUTAMOALU; source: /home/piyan/XS/workspace/output/task-000017/workspace/ut&#95;project/dut/AMOALU/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6e5e1a4a257f5125e2df8e3870cac02609ed1389ef22c74e5098f9c0744f4f07
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.007457779953256249 | not recorded |
| call | passed | 0.059066603193059564 | not recorded |
| teardown | passed | 0.01696176896803081 | not recorded |

</details>

<a id="case-66"></a>

<details><summary>C66 · PASS · tests/test&#95;scenarios.py::test&#95;scenario&#95;cmp&#95;odd</summary>

- selftest: false; roles: —; scenario tags: S-CMP-ODD
- declared_native_seed: 485397; effective native seed: not proved by receipt.
- Native DUT: class: DUTAMOALU; source: /home/piyan/XS/workspace/output/task-000017/workspace/ut&#95;project/dut/AMOALU/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6e5e1a4a257f5125e2df8e3870cac02609ed1389ef22c74e5098f9c0744f4f07
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0072669279761612415 | not recorded |
| call | passed | 0.033591884188354015 | not recorded |
| teardown | passed | 0.016611966071650386 | not recorded |

</details>

<a id="case-67"></a>

<details><summary>C67 · PASS · tests/test&#95;scenarios.py::test&#95;scenario&#95;cmp&#95;wide&#95;32</summary>

- selftest: false; roles: —; scenario tags: S-CMP-WIDE-32
- declared_native_seed: 485397; effective native seed: not proved by receipt.
- Native DUT: class: DUTAMOALU; source: /home/piyan/XS/workspace/output/task-000017/workspace/ut&#95;project/dut/AMOALU/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6e5e1a4a257f5125e2df8e3870cac02609ed1389ef22c74e5098f9c0744f4f07
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.007539767073467374 | not recorded |
| call | passed | 0.08467571716755629 | not recorded |
| teardown | passed | 0.019236274994909763 | not recorded |

</details>

<a id="case-68"></a>

<details><summary>C68 · PASS · tests/test&#95;scenarios.py::test&#95;scenario&#95;cmp&#95;wide&#95;64</summary>

- selftest: false; roles: —; scenario tags: S-CMP-WIDE-64
- declared_native_seed: 485397; effective native seed: not proved by receipt.
- Native DUT: class: DUTAMOALU; source: /home/piyan/XS/workspace/output/task-000017/workspace/ut&#95;project/dut/AMOALU/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6e5e1a4a257f5125e2df8e3870cac02609ed1389ef22c74e5098f9c0744f4f07
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.007850208086892962 | not recorded |
| call | passed | 0.060730138095095754 | not recorded |
| teardown | passed | 0.016583248041570187 | not recorded |

</details>

<a id="case-69"></a>

<details><summary>C69 · PASS · tests/test&#95;scenarios.py::test&#95;scenario&#95;iface&#95;combo</summary>

- selftest: false; roles: —; scenario tags: S-IFACE-COMBO
- declared_native_seed: 485397; effective native seed: not proved by receipt.
- Native DUT: class: DUTAMOALU; source: /home/piyan/XS/workspace/output/task-000017/workspace/ut&#95;project/dut/AMOALU/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6e5e1a4a257f5125e2df8e3870cac02609ed1389ef22c74e5098f9c0744f4f07
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.010890186065807939 | not recorded |
| call | passed | 0.034507243894040585 | not recorded |
| teardown | passed | 0.020382030168548226 | not recorded |

</details>

<a id="case-70"></a>

<details><summary>C70 · PASS · tests/test&#95;scenarios.py::test&#95;scenario&#95;logic&#95;and</summary>

- selftest: false; roles: —; scenario tags: S-LOGIC-AND
- declared_native_seed: 485397; effective native seed: not proved by receipt.
- Native DUT: class: DUTAMOALU; source: /home/piyan/XS/workspace/output/task-000017/workspace/ut&#95;project/dut/AMOALU/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6e5e1a4a257f5125e2df8e3870cac02609ed1389ef22c74e5098f9c0744f4f07
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.007249783957377076 | not recorded |
| call | passed | 0.021199584007263184 | not recorded |
| teardown | passed | 0.017187937162816525 | not recorded |

</details>

<a id="case-71"></a>

<details><summary>C71 · PASS · tests/test&#95;scenarios.py::test&#95;scenario&#95;logic&#95;or</summary>

- selftest: false; roles: —; scenario tags: S-LOGIC-OR
- declared_native_seed: 485397; effective native seed: not proved by receipt.
- Native DUT: class: DUTAMOALU; source: /home/piyan/XS/workspace/output/task-000017/workspace/ut&#95;project/dut/AMOALU/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6e5e1a4a257f5125e2df8e3870cac02609ed1389ef22c74e5098f9c0744f4f07
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.007331365020945668 | not recorded |
| call | passed | 0.022168752970173955 | not recorded |
| teardown | passed | 0.016250338871032 | not recorded |

</details>

<a id="case-72"></a>

<details><summary>C72 · PASS · tests/test&#95;scenarios.py::test&#95;scenario&#95;logic&#95;xor</summary>

- selftest: false; roles: —; scenario tags: S-LOGIC-XOR
- declared_native_seed: 485397; effective native seed: not proved by receipt.
- Native DUT: class: DUTAMOALU; source: /home/piyan/XS/workspace/output/task-000017/workspace/ut&#95;project/dut/AMOALU/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6e5e1a4a257f5125e2df8e3870cac02609ed1389ef22c74e5098f9c0744f4f07
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.008624774869531393 | not recorded |
| call | passed | 0.023124427068978548 | not recorded |
| teardown | passed | 0.016636029118672013 | not recorded |

</details>

<a id="case-73"></a>

<details><summary>C73 · PASS · tests/test&#95;scenarios.py::test&#95;scenario&#95;mask&#95;merge</summary>

- selftest: false; roles: —; scenario tags: S-MASK-MERGE
- declared_native_seed: 485397; effective native seed: not proved by receipt.
- Native DUT: class: DUTAMOALU; source: /home/piyan/XS/workspace/output/task-000017/workspace/ut&#95;project/dut/AMOALU/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6e5e1a4a257f5125e2df8e3870cac02609ed1389ef22c74e5098f9c0744f4f07
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.007527485024183989 | not recorded |
| call | passed | 0.09752614214085042 | not recorded |
| teardown | passed | 0.01970313908532262 | not recorded |

</details>

### Run provenance and original artifacts

- Recorded runtime: python: /home/piyan/.venvs/ucagent/bin/python; toffee&#95;module: /home/piyan/.venvs/ucagent/lib/python3.12/site-packages/toffee/&#95;&#95;init&#95;&#95;.py; toffee&#95;version: 2.4.1; xcomm&#95;version: 2.1.0
- Recorded selection: keyword: ; markers: ; targets: tests
- Recorded exit code: 0 (not a hardware verdict)
- Source-map identity: files: 48; sha256: f5f4ab6993bfc4ae6d9582d23d4eb09ac716a138e23822e0c2e73c95db2787c8
- Receipt signature: bd95649e2eb9fdc8cf1d652e0934cb20c9de091d3b1dc13e7e802bb3cbcd1979

The receipt and manifest retain source hashes and build identities. Equal requested or declared seeds do not establish identical native stimulus across versions.

- [results/20261225T120754Z-1b0e5e64/cases.json](../results/20261225T120754Z-1b0e5e64/cases.json)
- [results/20261225T120754Z-1b0e5e64/junit.xml](../results/20261225T120754Z-1b0e5e64/junit.xml)
- [results/20261225T120754Z-1b0e5e64/manifest.json](../results/20261225T120754Z-1b0e5e64/manifest.json)
- [results/20261225T120754Z-1b0e5e64/receipt.json](../results/20261225T120754Z-1b0e5e64/receipt.json)
- [results/20261225T120754Z-1b0e5e64/stderr.log](../results/20261225T120754Z-1b0e5e64/stderr.log)
- [results/20261225T120754Z-1b0e5e64/stdout.log](../results/20261225T120754Z-1b0e5e64/stdout.log)

<!-- toffee-ut-summary:end -->
