
# Verification report



## 本任务验收说明

本报告由 `UTProject(action="summary")` 基于当前签名全量 `results/20261226T065736Z-8580633a`（构建 `1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d`，full_selection=true，seed 138496，源码哈希与回执 `source_after` 绑定）生成。生成区之外的说明如下。

- **实际验收范围**：`ut_project/tests` 登记的 LoadUnitS2 S2 叶子级单元测试共 341 个精确 pytest nodeid（功能候选 318、selftest 23）；全部用例真实绑定 `DUTLoadUnitS2` 原生构建，setup/call/teardown 均执行，独立 `model.py`/`checker.py` 逐拍比较 331 个导出端口投影并核对输入投递与 `env.finish()` 守恒。`NewLoadUnit` 父块与整核集成、外部 LSQ/SQ/Sbuffer/DCache/TLB/PMP/StoreUnit 内部行为及背压/ready 协议不在本层范围（out-of-domain）。
- **原始结果与缺陷对账**：336 PASS / 5 UNCERTAIN / 0 FAIL / 0 ERROR；`pytest_exitstatus=0` 仅为退出码，不是硬件通过。当前完整运行没有失败节点（含设施自检），`docs/bugs/open/` 下无在册 CASE 报告，也未新建空 CASE 目录。5 个 UNCERTAIN 节点保留原始判定，未改标 PASS：
  1. `tests/test_functional_refinement.py::test_pmp_instr_hlvx_hit_conflict_observation` — S-AF-PMP-HLVX 摘要省略 HLVX 项而 RTL/Scala 包含，仅记录观察值。
  2. `tests/test_static_candidates.py::test_static_perf3_hw_prefetch_miss_observation` — S-PERF3-1：`perf_3` 条件要求 `isHwPrefetch`（`instrType[2]=1`）与 `cause_6`（`troubleMaker` 要求 `instrType[2]=0`）互斥，观察到 `perf_3=0`，缺性能 owner 独立期望。
  3. `tests/test_static_candidates.py::test_static_prefetch_valid_and_status_observation` — S-PIPE-HWPREF-1 / S-STATUS-WAKE-1 / S-STATUS-SWPREF-WB-1 摘要与 RTL/Scala 对 prefetch valid 与状态字段冲突。
  4. `tests/test_static_candidates.py::test_static_reset_payload_retention_observation` — S-RESET-PAYLOAD-1：reset 仅异步清 `pipeOutValid`，payload/perf 寄存器无复位分支；设计 owner 未确认是否要求清零。
  5. `tests/test_static_candidates.py::test_static_trigger_conflict_observation` — S-CAUSE-TRIGGER-1：摘要 gen/dcacheKill/prefetchTrain 包含 `trigger==1` 而 RTL/Scala exception 排除 `trigger`。
- **已知缺口**：22 条 requirements 全部为 inferred/open（0 confirmed），其中 S2-LEGAL-DOMAIN 缺 producer 编码与合法前态合同、S2-OBS-GAP 缺端口/字段观察路径、S2-VERSION-PARAM 缺单一权威 commit 与 `ExeUnitParams/Parameters` 配置；9 个 deferred/gap 场景（S-PIPE-HWPREF-END、S-RESET-PAYLOAD-PERF、S-AF-PMP-HLVX、S-CAUSE-TRIGGER-CONFLICT、S-STATUS-WAKE-CONFLICT、S-PERF-PERF3、S-LEGAL-DOMAIN、S-OBS-GAP、S-VERSION-PARAM）无唯一独立期望或待 owner 裁定；3 个 out-of-domain 场景（S-OOD-BACKPRESSURE、S-OOD-UPPER-INTEGRATION、S-OOD-EXTERNAL-SUBSYS）未验证；10 个静态候选为 9 unconfirmed / 1 out-of-domain（S-PIPE-READY-1），均未标 `rtl`。
- **覆盖是否要求、采集与复核**：功能覆盖已要求且已采集，13/13 行为组 100%，`covered=true`、无 illegal hit、采集完整。原生覆盖已要求（`line_coverage_required=true`）、已采集且审阅完成（review state: complete）：line 159/161（raw 98.76%，有效 100%，2 justified，阈值 99% met）、branch 5/6（raw 83.33%，有效 100%，1 justified，阈值 99% met）、toggle 3294/3315（raw 99.37%，有效 99.91%，18 justified + 3 optional，阈值 90% met）。零点依据见[阶段证据](reviews/LoadUnitS2-stage-evidence.md) 的 `line_coverage` 审阅：`LoadUnitS2.sv:977` 为非可综合初始化块 reset 假分支，`LoadUnitS2_top.sv:683-684` 为 wrapper 的 DPI finish 钩子，perf 高位为合同常量 0，`perf_3_value[0]`/`io_perf_3_value_REG` 受已登记 LSU-HWPF-MISS-001 结构恒 0 影响（optional，保留在分母）。
- **设施状态**：23/23 selftest PASS；环境、bundle、monitor、模型/检查器与 fixture 均通过；原生构建与源码哈希一致。当前全量每个用例的波形采集诊断均为 `Native DUT produced no waveform; check trace build and registration before simulation`，回执 `waveforms={}`，本运行没有可引用的原始波形；本运行无 FAIL 节点，因此没有需要波形证据的 `rtl` 分类 CASE。若后续需要波形根因复核，需先修复 trace 构建/登记后重新采集。
- **下一步与阻塞**：向 design/perf/LQ/接口 owner 取得上述冲突与缺口的书面裁定/合同（HLVX 项、全预取抑制、trigger 归属、wakeup/writeback 摘要、perf_3 独立期望、reset payload 期望、producer 合法域、缺失观察字段、权威 commit/参数）；据此更新独立 expected 并复跑受影响节点及全量；如升级需求为 confirmed 并出现真实 FAIL，再按 `docs/bugs/issue_template.md` 为每个失败节点发布 CASE 报告。当前交付状态为 INCOMPLETE，未达到硬件验收通过或 RTL 根因确认，阻塞项为上述未裁定合同与证据缺口。

<!-- toffee-ut-summary:start -->

## ToffeeUT result

**Delivery status: INCOMPLETE**

- Run: [results/20261226T065736Z-8580633a](../results/20261226T065736Z-8580633a)
- Full selection: true; requested seed: 138496
- Full machine evidence: [delivery-summary.json](delivery-summary.json)

Counts are exact pytest nodeids. Non-selftest means functional-candidate selection, not proof of implementation or checking. Exit code 0 and coverage hits are not hardware PASS.

| Case population | Total | Raw outcomes |
|---|---:|---|
| all | 341 | PASS: 336; UNCERTAIN: 5 |
| functional | 318 | PASS: 313; UNCERTAIN: 5 |
| selftest | 23 | PASS: 23 |

### Scope and evidence gaps

- Unconfirmed requirements: S2-PIPE-VALID, S2-PIPE-PAYLOAD, S2-RESET, S2-FWD, S2-CLASS, S2-AF, S2-AM, S2-HWE, S2-CAUSE-GATING, S2-CAUSE-STORE, S2-CAUSE-MEM, S2-CAUSE-NUKE, S2-FAST, S2-RRBANK, S2-QUERY, S2-STATUS, S2-TRAIN, S2-MISC, S2-PERF, S2-LEGAL-DOMAIN, S2-OBS-GAP, S2-VERSION-PARAM
- Scope exclusions: S-PIPE-HWPREF-END, S-RESET-PAYLOAD-PERF, S-AF-PMP-HLVX, S-CAUSE-TRIGGER-CONFLICT, S-STATUS-WAKE-CONFLICT, S-PERF-PERF3, S-LEGAL-DOMAIN, S-OBS-GAP, S-VERSION-PARAM, S-OOD-BACKPRESSURE, S-OOD-UPPER-INTEGRATION, S-OOD-EXTERNAL-SUBSYS, static:S-PERF3-1, static:S-PIPE-HWPREF-1, static:S-PMPU-HLVX-1, static:S-STATUS-WAKE-1, static:S-STATUS-SWPREF-WB-1, static:S-CAUSE-TRIGGER-1, static:S-QUERY-RAW-NC-1, static:S-PERF-WIDTH-1, static:S-PIPE-READY-1, static:S-RESET-PAYLOAD-1
- Static candidates: id: S-PERF3-1; source: LoadUnitS2/LoadUnitS2.sv; status: unconfirmed, id: S-PIPE-HWPREF-1; source: LoadUnitS2/LoadUnitS2.sv; status: unconfirmed, id: S-PMPU-HLVX-1; source: LoadUnitS2/LoadUnitS2.sv; status: unconfirmed, id: S-STATUS-WAKE-1; source: LoadUnitS2/LoadUnitS2.sv; status: unconfirmed, id: S-STATUS-SWPREF-WB-1; source: LoadUnitS2/LoadUnitS2.sv; status: unconfirmed, id: S-CAUSE-TRIGGER-1; source: LoadUnitS2/LoadUnitS2.sv; status: unconfirmed, id: S-QUERY-RAW-NC-1; source: LoadUnitS2/LoadUnitS2.sv; status: unconfirmed, id: S-PERF-WIDTH-1; source: LoadUnitS2/LoadUnitS2.sv; status: unconfirmed, id: S-PIPE-READY-1; source: LoadUnitS2/LoadUnitS2.sv; status: out-of-domain, id: S-RESET-PAYLOAD-1; source: LoadUnitS2/LoadUnitS2.sv; status: unconfirmed

Functional coverage target met: true. Native coverage required: true; review state: complete.

| Native metric | Collection | Hit / found | Zero points | Raw | Effective | Justified | Optional gaps | Target |
|---|---|---:|---:|---:|---:|---:|---:|---|
| line | collected | 159 / 161 | 2 | 98.76% | 100.00% | 2 | 0 | 99% (met) |
| branch | collected | 5 / 6 | 1 | 83.33% | 100.00% | 1 | 0 | 99% (met) |
| toggle | collected | 3294 / 3315 | 21 | 99.37% | 99.91% | 18 | 3 | 90% (met) |

Coverage artifacts: [/home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/results/20261226T065736Z-8580633a/functional-coverage.json](../results/20261226T065736Z-8580633a/functional-coverage.json); [/home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/results/20261226T065736Z-8580633a/coverage.html](../results/20261226T065736Z-8580633a/coverage.html); [/home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/results/20261226T065736Z-8580633a/native/1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d/coverage.dat](../results/20261226T065736Z-8580633a/native/1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d/coverage.dat)

### Scenario-to-case traceability

Each row is a planned contract. Matches are non-selftest cases with a tagged, passed/failed call phase, not proof of native execution or field checking. Raw outcomes are not requirement verdicts; rows can share nodeids.

Maintained contracts: [design](spec/design/LoadUnitS2.md); [verification](spec/verification/LoadUnitS2.md); [manual reviews](reviews).

| Scenario | Requirement / basis | Source | Scope / reason | Call-phase cases | Raw outcomes |
|---|---|---|---|---|---|
| S-AF-PMP-HLVX | S2-AF / open | [LoadUnitS2/LoadUnitS2.sv](../../LoadUnitS2/LoadUnitS2.sv) | deferred / pmpUnaccessable 的 HLVX 项摘要省略而 RTL/Scala 包含，独立 owner 规格缺失；next&#95;action：design owner 书面对 HLVX 项裁定后再定 expected。 | [C208](#case-208) | UNCERTAIN: 1 |
| S-AF-PMP-LD | S2-AF / open | [LoadUnitS2/LoadUnitS2.sv](../../LoadUnitS2/LoadUnitS2.sv) | active | [C123](#case-123), [C124](#case-124), [C125](#case-125), [C126](#case-126), [C210](#case-210), [C211](#case-211), [C209](#case-209) | PASS: 7 |
| S-AF-SOURCES | S2-AF / open | [LoadUnitS2/LoadUnitS2.sv](../../LoadUnitS2/LoadUnitS2.sv) | active | [C134](#case-134), [C128](#case-128), [C129](#case-129), [C133](#case-133), [C131](#case-131), [C132](#case-132), [C127](#case-127), [C130](#case-130), [C210](#case-210), [C211](#case-211), [C209](#case-209), [C301](#case-301) | PASS: 12 |
| S-AM-TRUTH | S2-AM / inferred | [LoadUnitS2/LoadUnitS2.sv](../../LoadUnitS2/LoadUnitS2.sv) | active | [C136](#case-136), [C135](#case-135), [C138](#case-138), [C140](#case-140), [C141](#case-141), [C137](#case-137), [C139](#case-139), [C301](#case-301) | PASS: 8 |
| S-CAUSE-MEM-NEEDDC | S2-CAUSE-MEM / inferred | [LoadUnitS2/LoadUnitS2.sv](../../LoadUnitS2/LoadUnitS2.sv) | active | [C14](#case-14), [C15](#case-15), [C13](#case-13), [C16](#case-16), [C17](#case-17), [C18](#case-18), [C21](#case-21), [C20](#case-20), [C19](#case-19), [C195](#case-195), [C196](#case-196), [C197](#case-197), [C198](#case-198), [C199](#case-199), [C200](#case-200), [C201](#case-201), [C202](#case-202), [C301](#case-301), [C302](#case-302) | PASS: 19 |
| S-CAUSE-NACK-9-10 | S2-CAUSE-NUKE / inferred | [LoadUnitS2/LoadUnitS2.sv](../../LoadUnitS2/LoadUnitS2.sv) | active | [C4](#case-4), [C5](#case-5), [C213](#case-213) | PASS: 3 |
| S-CAUSE-NUKE-AGE | S2-CAUSE-NUKE / inferred | [LoadUnitS2/LoadUnitS2.sv](../../LoadUnitS2/LoadUnitS2.sv) | active | [C36](#case-36), [C37](#case-37), [C31](#case-31), [C32](#case-32), [C38](#case-38), [C39](#case-39), [C41](#case-41), [C40](#case-40), [C35](#case-35), [C34](#case-34), [C33](#case-33), [C203](#case-203), [C205](#case-205), [C204](#case-204), [C301](#case-301), [C303](#case-303) | PASS: 16 |
| S-CAUSE-NUKE-MATCH | S2-CAUSE-NUKE / inferred | [LoadUnitS2/LoadUnitS2.sv](../../LoadUnitS2/LoadUnitS2.sv) | active | [C26](#case-26), [C24](#case-24), [C27](#case-27), [C22](#case-22), [C25](#case-25), [C29](#case-29), [C30](#case-30), [C23](#case-23), [C28](#case-28), [C206](#case-206), [C301](#case-301), [C303](#case-303) | PASS: 12 |
| S-CAUSE-SPECIAL-CAUSE3 | S2-CAUSE-GATING / inferred | [LoadUnitS2/LoadUnitS2.sv](../../LoadUnitS2/LoadUnitS2.sv) | active | [C47](#case-47), [C49](#case-49), [C48](#case-48), [C50](#case-50), [C43](#case-43), [C45](#case-45), [C44](#case-44), [C42](#case-42), [C46](#case-46), [C178](#case-178) | PASS: 10 |
| S-CAUSE-STORE-PATHS | S2-CAUSE-STORE / inferred | [LoadUnitS2/LoadUnitS2.sv](../../LoadUnitS2/LoadUnitS2.sv) | active | [C53](#case-53), [C55](#case-55), [C54](#case-54), [C56](#case-56), [C57](#case-57), [C58](#case-58), [C59](#case-59), [C52](#case-52), [C51](#case-51), [C218](#case-218), [C225](#case-225), [C226](#case-226), [C227](#case-227), [C228](#case-228), [C229](#case-229), [C230](#case-230), [C231](#case-231), [C232](#case-232), [C233](#case-233), [C219](#case-219), [C220](#case-220), [C221](#case-221), [C222](#case-222), [C223](#case-223), [C224](#case-224), [C301](#case-301) | PASS: 26 |
| S-CAUSE-STORE-UNCACHE0 | S2-CAUSE-STORE / inferred | [LoadUnitS2/LoadUnitS2.sv](../../LoadUnitS2/LoadUnitS2.sv) | active | [C60](#case-60), [C61](#case-61), [C62](#case-62), [C63](#case-63), [C65](#case-65), [C69](#case-69), [C67](#case-67), [C68](#case-68), [C66](#case-66), [C64](#case-64), [C218](#case-218), [C225](#case-225), [C226](#case-226), [C227](#case-227), [C228](#case-228), [C229](#case-229), [C230](#case-230), [C231](#case-231), [C232](#case-232), [C233](#case-233), [C219](#case-219), [C220](#case-220), [C221](#case-221), [C222](#case-222), [C223](#case-223), [C224](#case-224), [C301](#case-301) | PASS: 27 |
| S-CAUSE-TRIGGER-CONFLICT | S2-CAUSE-GATING / inferred | [LoadUnitS2/LoadUnitS2.sv](../../LoadUnitS2/LoadUnitS2.sv) | deferred / trigger 是否属于 exception 及对 gen/dcacheKill/prefetchTrain.valid 的作用在摘要与 RTL/Scala 冲突；next&#95;action：design owner 书面裁定后更新期望。 | [C308](#case-308) | UNCERTAIN: 1 |
| S-CAUSE-TROUBLEMAKER | S2-CAUSE-GATING / inferred | [LoadUnitS2/LoadUnitS2.sv](../../LoadUnitS2/LoadUnitS2.sv) | active | [C71](#case-71), [C76](#case-76), [C74](#case-74), [C77](#case-77), [C79](#case-79), [C75](#case-75), [C82](#case-82), [C81](#case-81), [C78](#case-78), [C73](#case-73), [C70](#case-70), [C72](#case-72), [C80](#case-80), [C83](#case-83), [C179](#case-179), [C180](#case-180), [C181](#case-181), [C182](#case-182), [C183](#case-183), [C301](#case-301) | PASS: 20 |
| S-CLASS-FAULT-BLOCK | S2-CLASS / inferred | [LoadUnitS2/LoadUnitS2.sv](../../LoadUnitS2/LoadUnitS2.sv) | active | [C88](#case-88), [C87](#case-87), [C86](#case-86), [C84](#case-84), [C85](#case-85), [C89](#case-89) | PASS: 6 |
| S-CLASS-NCMMIO | S2-CLASS / inferred | [LoadUnitS2/LoadUnitS2.sv](../../LoadUnitS2/LoadUnitS2.sv) | active | [C97](#case-97), [C94](#case-94), [C95](#case-95), [C96](#case-96), [C93](#case-93), [C98](#case-98), [C99](#case-99), [C92](#case-92), [C90](#case-90), [C91](#case-91), [C301](#case-301) | PASS: 11 |
| S-CLASS-REPLAY-DERIVE | S2-CLASS / inferred | [LoadUnitS2/LoadUnitS2.sv](../../LoadUnitS2/LoadUnitS2.sv) | active | [C100](#case-100), [C107](#case-107), [C101](#case-101), [C103](#case-103), [C108](#case-108), [C105](#case-105), [C106](#case-106), [C104](#case-104), [C102](#case-102), [C301](#case-301) | PASS: 10 |
| S-FAST-ELIG | S2-FAST / inferred | [LoadUnitS2/LoadUnitS2.sv](../../LoadUnitS2/LoadUnitS2.sv) | active | [C152](#case-152), [C154](#case-154), [C158](#case-158), [C153](#case-153), [C157](#case-157), [C156](#case-156), [C155](#case-155), [C186](#case-186), [C187](#case-187), [C188](#case-188), [C185](#case-185), [C189](#case-189), [C191](#case-191), [C192](#case-192), [C190](#case-190), [C301](#case-301) | PASS: 16 |
| S-FAST-PATHS | S2-FAST / inferred | [LoadUnitS2/LoadUnitS2.sv](../../LoadUnitS2/LoadUnitS2.sv) | active | [C165](#case-165), [C166](#case-166), [C162](#case-162), [C164](#case-164), [C163](#case-163), [C160](#case-160), [C161](#case-161), [C159](#case-159), [C167](#case-167), [C184](#case-184), [C301](#case-301) | PASS: 11 |
| S-FWD-COVER-FULL | S2-FWD / inferred | [LoadUnitS2/LoadUnitS2.sv](../../LoadUnitS2/LoadUnitS2.sv) | active | [C193](#case-193), [C242](#case-242), [C244](#case-244), [C241](#case-241), [C245](#case-245), [C240](#case-240), [C246](#case-246), [C243](#case-243), [C302](#case-302) | PASS: 9 |
| S-FWD-PARTIAL-BOUNDARY | S2-FWD / inferred | [LoadUnitS2/LoadUnitS2.sv](../../LoadUnitS2/LoadUnitS2.sv) | active | [C193](#case-193), [C251](#case-251), [C253](#case-253), [C248](#case-248), [C252](#case-252), [C249](#case-249), [C250](#case-250), [C247](#case-247), [C254](#case-254), [C302](#case-302) | PASS: 10 |
| S-FWD-SQINVALID | S2-FWD / inferred | [LoadUnitS2/LoadUnitS2.sv](../../LoadUnitS2/LoadUnitS2.sv) | active | [C258](#case-258), [C257](#case-257), [C256](#case-256), [C255](#case-255) | PASS: 4 |
| S-HWE-SOURCES | S2-HWE / inferred | [LoadUnitS2/LoadUnitS2.sv](../../LoadUnitS2/LoadUnitS2.sv) | active | [C151](#case-151), [C144](#case-144), [C145](#case-145), [C146](#case-146), [C147](#case-147), [C148](#case-148), [C149](#case-149), [C150](#case-150), [C142](#case-142), [C143](#case-143), [C194](#case-194), [C301](#case-301) | PASS: 12 |
| S-LEGAL-DOMAIN | S2-LEGAL-DOMAIN / open | [LoadUnitS2/NewLoadUnit.scala](../../LoadUnitS2/NewLoadUnit.scala) | deferred / producer 编码与合法前态合同缺失（document&#95;mode=derive, documents={}）；next&#95;action：请求各接口 owner 书面合同并核对每个场景 stimulus 前提；影响所有合法激励前提仍为 inferred。 | No matching call-phase candidates recorded | — |
| S-MISC-DCACHEKILL | S2-MISC / inferred | [LoadUnitS2/LoadUnitS2.sv](../../LoadUnitS2/LoadUnitS2.sv) | active | [C274](#case-274), [C268](#case-268), [C264](#case-264), [C265](#case-265), [C266](#case-266), [C259](#case-259), [C260](#case-260), [C261](#case-261), [C262](#case-262), [C263](#case-263), [C269](#case-269), [C270](#case-270), [C271](#case-271), [C267](#case-267), [C273](#case-273), [C272](#case-272), [C301](#case-301) | PASS: 17 |
| S-MISC-UNALIGN-TAIL | S2-MISC / inferred | [LoadUnitS2/LoadUnitS2.sv](../../LoadUnitS2/LoadUnitS2.sv) | active | [C275](#case-275), [C276](#case-276), [C277](#case-277), [C278](#case-278) | PASS: 4 |
| S-OBS-GAP | S2-OBS-GAP / open | [ut&#95;project/results/input&#95;inventory.json](../results/input_inventory.json) | deferred / 观察缺口清单（OBS-KILL/OBS-SPECIALMODE/OBS-PIPE-READY/OBS-DCACHE-READY/OBS-DEBUGINFO/OBS-PIPEOUT-UOP/OBS-PIPEIN-EXTRA/OBS-PREFETCH-PC/OBS-QUERY-EXTRA/OBS-EXCVEC-PARTIAL）无独立关闭依据；next&#95;action：向 design owner 确认裁剪或导出并给消费者合同。 | No matching call-phase candidates recorded | — |
| S-OOD-BACKPRESSURE | S2-PIPE-VALID / open | [LoadUnitS2/LoadUnitS2.sv](../../LoadUnitS2/LoadUnitS2.sv) | out-of-domain / 生成 RTL 无 ready 端口且本层合同为每拍推进，背压/握手保持不适用于本层；承接方：NewLoadUnit/接口 owner，影响背压暂停与多拍保持未验证。 | No matching call-phase candidates recorded | — |
| S-OOD-EXTERNAL-SUBSYS | S2-LEGAL-DOMAIN / open | [LoadUnitS2/NewLoadUnit.scala](../../LoadUnitS2/NewLoadUnit.scala) | out-of-domain / 外部子系统内部行为与真实生产可达性不属于本 DUT 责任；承接方：各子系统 owner/上层工程，影响代理响应不等同整机外部行为正确。 | No matching call-phase candidates recorded | — |
| S-OOD-UPPER-INTEGRATION | S2-OBS-GAP / open | [ut&#95;project/results/input&#95;inventory.json](../results/input_inventory.json) | out-of-domain / NewLoadUnit 父块与整核可达性属于上层范围而非 LoadUnitS2 叶级；承接方：上层集成验证，影响本层结论不外推到整机。 | No matching call-phase candidates recorded | — |
| S-PAYLOAD-HOLD-IDLE | S2-PIPE-PAYLOAD / inferred | [LoadUnitS2/LoadUnitS2.sv](../../LoadUnitS2/LoadUnitS2.sv) | active | [C2](#case-2), [C214](#case-214), [C301](#case-301) | PASS: 3 |
| S-PAYLOAD-KILL-WRITE | S2-PIPE-PAYLOAD / inferred | [LoadUnitS2/LoadUnitS2.sv](../../LoadUnitS2/LoadUnitS2.sv) | active | [C207](#case-207), [C279](#case-279), [C301](#case-301) | PASS: 3 |
| S-PAYLOAD-PASS-THROUGH | S2-PIPE-PAYLOAD / inferred | [LoadUnitS2/LoadUnitS2.sv](../../LoadUnitS2/LoadUnitS2.sv) | active | [C3](#case-3), [C239](#case-239), [C301](#case-301) | PASS: 3 |
| S-PERF-PERF3 | S2-PERF / inferred | [LoadUnitS2/LoadUnitS2.sv](../../LoadUnitS2/LoadUnitS2.sv) | deferred / perf&#95;3 结构恒 0 为已登记缺陷 LSU-HWPF-MISS-001，独立性能期望未裁定；next&#95;action：性能 owner 决定修复或接受观察项并给出期望。 | [C305](#case-305) | UNCERTAIN: 1 |
| S-PERF-PULSES | S2-PERF / inferred | [LoadUnitS2/LoadUnitS2.sv](../../LoadUnitS2/LoadUnitS2.sv) | active | [C2](#case-2), [C301](#case-301) | PASS: 2 |
| S-PIPE-ADV-EXC-TRIGGER | S2-PIPE-VALID / open | [LoadUnitS2/LoadUnitS2.sv](../../LoadUnitS2/LoadUnitS2.sv) | active | [C286](#case-286), [C287](#case-287), [C288](#case-288), [C289](#case-289), [C280](#case-280), [C281](#case-281), [C282](#case-282), [C283](#case-283), [C284](#case-284), [C291](#case-291), [C290](#case-290), [C285](#case-285) | PASS: 12 |
| S-PIPE-ADV-NORMAL | S2-PIPE-VALID / open | [LoadUnitS2/LoadUnitS2.sv](../../LoadUnitS2/LoadUnitS2.sv) | active | [C3](#case-3), [C1](#case-1), [C301](#case-301) | PASS: 3 |
| S-PIPE-HWPREF-END | S2-PIPE-VALID / open | [LoadUnitS2/LoadUnitS2.sv](../../LoadUnitS2/LoadUnitS2.sv) | deferred / pipeOutValid 的 prefetch 抑制在摘要 §8（isHwPrefetch）与 RTL/Scala（instrType&#91;2&#93;）冲突，独立 oracle 缺失；next&#95;action：向 design owner 裁定全预取是否抑制 pipeOutValid 并书面确认。 | [C306](#case-306) | UNCERTAIN: 1 |
| S-PIPE-KILL-CONTROL | S2-PIPE-VALID / open | [LoadUnitS2/LoadUnitS2.sv](../../LoadUnitS2/LoadUnitS2.sv) | active | [C295](#case-295), [C294](#case-294), [C292](#case-292), [C293](#case-293), [C296](#case-296), [C301](#case-301) | PASS: 6 |
| S-PIPE-KILL-MATCH | S2-PIPE-VALID / open | [LoadUnitS2/LoadUnitS2.sv](../../LoadUnitS2/LoadUnitS2.sv) | active | [C300](#case-300), [C298](#case-298), [C297](#case-297), [C299](#case-299), [C301](#case-301) | PASS: 5 |
| S-QUERY-NACK | S2-QUERY / inferred | [LoadUnitS2/LoadUnitS2.sv](../../LoadUnitS2/LoadUnitS2.sv) | active | [C4](#case-4), [C5](#case-5), [C213](#case-213) | PASS: 3 |
| S-QUERY-REQ | S2-QUERY / inferred | [LoadUnitS2/LoadUnitS2.sv](../../LoadUnitS2/LoadUnitS2.sv) | active | [C3](#case-3), [C212](#case-212), [C301](#case-301), [C302](#case-302) | PASS: 4 |
| S-RESET-ASYNC-CLEAR | S2-RESET / inferred | [LoadUnitS2/LoadUnitS2.sv](../../LoadUnitS2/LoadUnitS2.sv) | active | [C239](#case-239), [C214](#case-214), [C215](#case-215), [C304](#case-304) | PASS: 4 |
| S-RESET-PAYLOAD-PERF | S2-RESET / inferred | [LoadUnitS2/LoadUnitS2.sv](../../LoadUnitS2/LoadUnitS2.sv) | deferred / S2-RESET next&#95;action 未闭合：payload/perf 无复位分支是否为预期及复位释放至首事务前是否允许任意初值待 design owner 确认；next&#95;action：取得书面合同后补定向比较。 | [C307](#case-307) | UNCERTAIN: 1 |
| S-RRBANK-CANDIDATE | S2-RRBANK / inferred | [LoadUnitS2/LoadUnitS2.sv](../../LoadUnitS2/LoadUnitS2.sv) | active | [C169](#case-169), [C170](#case-170), [C174](#case-174), [C168](#case-168), [C171](#case-171), [C173](#case-173), [C175](#case-175), [C172](#case-172), [C301](#case-301) | PASS: 9 |
| S-STATUS-FIELDS | S2-STATUS / open | [LoadUnitS2/LoadUnitS2.sv](../../LoadUnitS2/LoadUnitS2.sv) | active | [C216](#case-216), [C217](#case-217), [C301](#case-301), [C311](#case-311), [C310](#case-310), [C315](#case-315), [C313](#case-313), [C312](#case-312), [C309](#case-309), [C314](#case-314) | PASS: 10 |
| S-STATUS-WAKE-COMMON | S2-STATUS / open | [LoadUnitS2/LoadUnitS2.sv](../../LoadUnitS2/LoadUnitS2.sv) | active | [C301](#case-301), [C317](#case-317), [C318](#case-318), [C324](#case-324), [C321](#case-321), [C319](#case-319), [C325](#case-325), [C322](#case-322), [C323](#case-323), [C316](#case-316), [C320](#case-320) | PASS: 11 |
| S-STATUS-WAKE-CONFLICT | S2-STATUS / open | [LoadUnitS2/LoadUnitS2.sv](../../LoadUnitS2/LoadUnitS2.sv) | deferred / shouldWakeup 的 &#126;isSwPrefetch vs &#126;instrType&#91;2&#93; 与 shouldWriteback 的 trigger 项冲突未裁定；next&#95;action：design owner 裁定后更新 expected。 | [C306](#case-306) | UNCERTAIN: 1 |
| S-TRAIN-BITS | S2-TRAIN / inferred | [LoadUnitS2/LoadUnitS2.sv](../../LoadUnitS2/LoadUnitS2.sv) | active | [C234](#case-234), [C235](#case-235), [C236](#case-236), [C237](#case-237), [C238](#case-238), [C301](#case-301), [C330](#case-330), [C326](#case-326), [C328](#case-328), [C327](#case-327), [C329](#case-329) | PASS: 11 |
| S-TRAIN-VALID-GATE | S2-TRAIN / inferred | [LoadUnitS2/LoadUnitS2.sv](../../LoadUnitS2/LoadUnitS2.sv) | active | [C331](#case-331), [C334](#case-334), [C333](#case-333), [C341](#case-341), [C338](#case-338), [C335](#case-335), [C337](#case-337), [C340](#case-340), [C332](#case-332), [C336](#case-336), [C339](#case-339) | PASS: 11 |
| S-VERSION-PARAM | S2-VERSION-PARAM / open | [ut&#95;project/results/input&#95;inventory.json](../results/input_inventory.json) | deferred / README 基线不一致且 ExeUnitParams/Parameters 配置未声明；next&#95;action：用户/design owner 确认权威 commit 与参数配置；影响版本身份只能按文件哈希固定。 | No matching call-phase candidates recorded | — |

### Bug / issue records

Failed case count: 0. Current-run issue record count: 0. Independent root-cause count: not established. Each current failure needs its own CASE report.

### Detailed cases

Look up the exact nodeid in [cases.json](../results/20261226T065736Z-8580633a/cases.json) for full phase fields, capture text and truncation counts. Scenario tags refer to the planned contracts above. Implementation status, accepted stimulus, actual comparisons and per-UID completion are not established by this run receipt. Captured messages are not parsed into comparisons, completion or effective seed evidence. Waveform links do not prove analysis or continued file availability.

<a id="case-1"></a>

<details><summary>C1 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;consecutive&#95;loads&#95;keep&#95;one&#95;cycle&#95;latency&#95;and&#95;order</summary>

- selftest: false; roles: api; scenario tags: S-PIPE-ADV-NORMAL
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.022843458922579885 | not recorded |
| call | passed | 0.027961465064436197 | not recorded |
| teardown | passed | 0.029598725959658623 | not recorded |

</details>

<a id="case-2"></a>

<details><summary>C2 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;idle&#95;payload&#95;hold&#95;and&#95;two&#95;stage&#95;perf</summary>

- selftest: false; roles: api; scenario tags: S-PAYLOAD-HOLD-IDLE, S-PERF-PULSES
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023275535088032484 | not recorded |
| call | passed | 0.0395364910364151 | not recorded |
| teardown | passed | 0.028938231989741325 | not recorded |

</details>

<a id="case-3"></a>

<details><summary>C3 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;minimal&#95;load&#95;acceptance&#95;first&#95;response&#95;and&#95;finish</summary>

- selftest: false; roles: api; scenario tags: S-PAYLOAD-PASS-THROUGH, S-PIPE-ADV-NORMAL, S-QUERY-REQ
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03263248805887997 | not recorded |
| call | passed | 0.016857865964993834 | not recorded |
| teardown | passed | 0.02983559505082667 | not recorded |

</details>

<a id="case-4"></a>

<details><summary>C4 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;query&#95;nack&#95;sets&#95;matching&#95;cause&#95;and&#95;stat&#95;fields&#91;rar-nack&#93;</summary>

- selftest: false; roles: api; scenario tags: S-CAUSE-NACK-9-10, S-QUERY-NACK
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023440232034772635 | not recorded |
| call | passed | 0.016171941999346018 | not recorded |
| teardown | passed | 0.028394317952916026 | not recorded |

</details>

<a id="case-5"></a>

<details><summary>C5 · PASS · tests/test&#95;api&#95;functional.py::test&#95;api&#95;query&#95;nack&#95;sets&#95;matching&#95;cause&#95;and&#95;stat&#95;fields&#91;raw-nack&#93;</summary>

- selftest: false; roles: api; scenario tags: S-CAUSE-NACK-9-10, S-QUERY-NACK
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023534489097073674 | not recorded |
| call | passed | 0.016193646006286144 | not recorded |
| teardown | passed | 0.029646293027326465 | not recorded |

</details>

<a id="case-6"></a>

<details><summary>C6 · PASS · tests/test&#95;api&#95;selftest.py::test&#95;api&#95;emission&#95;acceptance&#95;response&#95;and&#95;finish&#95;are&#95;distinct</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024087291210889816 | not recorded |
| call | passed | 0.019013721961528063 | not recorded |
| teardown | passed | 0.020875545917078853 | not recorded |

</details>

<a id="case-7"></a>

<details><summary>C7 · PASS · tests/test&#95;api&#95;selftest.py::test&#95;api&#95;finish&#95;requires&#95;response&#95;consumption&#95;and&#95;rejects&#95;idle&#95;offer</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.022639472968876362 | not recorded |
| call | passed | 0.014690759126096964 | not recorded |
| teardown | passed | 0.021239912137389183 | not recorded |

</details>

<a id="case-8"></a>

<details><summary>C8 · PASS · tests/test&#95;api&#95;selftest.py::test&#95;api&#95;minimal&#95;load&#95;shape&#95;and&#95;domain&#95;boundaries</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00024288194254040718 | not recorded |
| call | passed | 0.0035095319617539644 | not recorded |
| teardown | passed | 0.00011457200162112713 | not recorded |

</details>

<a id="case-9"></a>

<details><summary>C9 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;complete&#95;input&#95;drive&#95;and&#95;shape&#95;rejection</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.016430916031822562 | not recorded |
| call | passed | 0.005630386061966419 | not recorded |
| teardown | passed | 0.01964193396270275 | not recorded |

</details>

<a id="case-10"></a>

<details><summary>C10 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;missing&#95;extra&#95;direction&#95;width&#95;and&#95;duplicate&#95;rejected</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.016355114057660103 | not recorded |
| call | passed | 0.004964125109836459 | not recorded |
| teardown | passed | 0.01967896008864045 | not recorded |

</details>

<a id="case-11"></a>

<details><summary>C11 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;ownership&#95;claims&#95;are&#95;complete&#95;disjoint&#95;and&#95;conflict&#95;loudly</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00023188511840999126 | not recorded |
| call | passed | 0.0012631970457732677 | not recorded |
| teardown | passed | 0.00010984414257109165 | not recorded |

</details>

<a id="case-12"></a>

<details><summary>C12 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;real&#95;dut&#95;binding&#95;covers&#95;all&#95;331&#95;ports</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01636709598824382 | not recorded |
| call | passed | 0.00825907289981842 | not recorded |
| teardown | passed | 0.01988903502933681 | not recorded |

</details>

<a id="case-13"></a>

<details><summary>C13 · PASS · tests/test&#95;cause.py::test&#95;cause&#95;memory&#95;need&#95;dcache&#95;gate&#91;cause5-need0-fullforward---bits&#95;cause&#95;5-&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-MEM-NEEDDC
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024381929077208042 | not recorded |
| call | passed | 0.02241708291694522 | not recorded |
| teardown | passed | 0.05210006493143737 | not recorded |

</details>

<a id="case-14"></a>

<details><summary>C14 · PASS · tests/test&#95;cause.py::test&#95;cause&#95;memory&#95;need&#95;dcache&#95;gate&#91;cause5-need1-mshr-nack---bits&#95;cause&#95;5-&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-MEM-NEEDDC
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024594343034550548 | not recorded |
| call | passed | 0.023726586950942874 | not recorded |
| teardown | passed | 0.030336820986121893 | not recorded |

</details>

<a id="case-15"></a>

<details><summary>C15 · PASS · tests/test&#95;cause.py::test&#95;cause&#95;memory&#95;need&#95;dcache&#95;gate&#91;cause5-tm0-blocked---bits&#95;cause&#95;5-&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-MEM-NEEDDC
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024496333906427026 | not recorded |
| call | passed | 0.022399855079129338 | not recorded |
| teardown | passed | 0.030519535997882485 | not recorded |

</details>

<a id="case-16"></a>

<details><summary>C16 · PASS · tests/test&#95;cause.py::test&#95;cause&#95;memory&#95;need&#95;dcache&#95;gate&#91;cause6-miss-need1---bits&#95;cause&#95;6-&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-MEM-NEEDDC
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024575615068897605 | not recorded |
| call | passed | 0.02209133212454617 | not recorded |
| teardown | passed | 0.030756366904824972 | not recorded |

</details>

<a id="case-17"></a>

<details><summary>C17 · PASS · tests/test&#95;cause.py::test&#95;cause&#95;memory&#95;need&#95;dcache&#95;gate&#91;cause6-need0-isuncache---bits&#95;cause&#95;6-&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-MEM-NEEDDC
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024325947044417262 | not recorded |
| call | passed | 0.022175414953380823 | not recorded |
| teardown | passed | 0.03146843402646482 | not recorded |

</details>

<a id="case-18"></a>

<details><summary>C18 · PASS · tests/test&#95;cause.py::test&#95;cause&#95;memory&#95;need&#95;dcache&#95;gate&#91;cause8-bank-need1---bits&#95;cause&#95;8-&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-MEM-NEEDDC
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.025141880149021745 | not recorded |
| call | passed | 0.022630848921835423 | not recorded |
| teardown | passed | 0.030874967109411955 | not recorded |

</details>

<a id="case-19"></a>

<details><summary>C19 · PASS · tests/test&#95;cause.py::test&#95;cause&#95;memory&#95;need&#95;dcache&#95;gate&#91;cause8-need0-bank---bits&#95;cause&#95;8-&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-MEM-NEEDDC
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024745219154283404 | not recorded |
| call | passed | 0.022393092047423124 | not recorded |
| teardown | passed | 0.030502615962177515 | not recorded |

</details>

<a id="case-20"></a>

<details><summary>C20 · PASS · tests/test&#95;cause.py::test&#95;cause&#95;memory&#95;need&#95;dcache&#95;gate&#91;cause8-tm0-blocked---bits&#95;cause&#95;8-&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-MEM-NEEDDC
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.025001331930980086 | not recorded |
| call | passed | 0.025375569006428123 | not recorded |
| teardown | passed | 0.03232153411954641 | not recorded |

</details>

<a id="case-21"></a>

<details><summary>C21 · PASS · tests/test&#95;cause.py::test&#95;cause&#95;memory&#95;need&#95;dcache&#95;gate&#91;cause8-unalign-fast---bits&#95;cause&#95;8-&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-MEM-NEEDDC
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024328703060746193 | not recorded |
| call | passed | 0.02232009219005704 | not recorded |
| teardown | passed | 0.031243573874235153 | not recorded |

</details>

<a id="case-22"></a>

<details><summary>C22 · PASS · tests/test&#95;cause.py::test&#95;cause&#95;nuke&#95;match&#95;dimensions&#91;64b-diff---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-NUKE-MATCH
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026187541894614697 | not recorded |
| call | passed | 0.016646862030029297 | not recorded |
| teardown | passed | 0.029977557947859168 | not recorded |

</details>

<a id="case-23"></a>

<details><summary>C23 · PASS · tests/test&#95;cause.py::test&#95;cause&#95;nuke&#95;match&#95;dimensions&#91;cause11-tag-under-tlb-miss---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-NUKE-MATCH
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02337227505631745 | not recorded |
| call | passed | 0.016151826130226254 | not recorded |
| teardown | passed | 0.030064054997637868 | not recorded |

</details>

<a id="case-24"></a>

<details><summary>C24 · PASS · tests/test&#95;cause.py::test&#95;cause&#95;nuke&#95;match&#95;dimensions&#91;low-bit-diff-16b---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-NUKE-MATCH
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0243397019803524 | not recorded |
| call | passed | 0.016375559149309993 | not recorded |
| teardown | passed | 0.030418975977227092 | not recorded |

</details>

<a id="case-25"></a>

<details><summary>C25 · PASS · tests/test&#95;cause.py::test&#95;cause&#95;nuke&#95;match&#95;dimensions&#91;mask-no-overlap---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-NUKE-MATCH
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02346288086846471 | not recorded |
| call | passed | 0.016631418140605092 | not recorded |
| teardown | passed | 0.030803725821897388 | not recorded |

</details>

<a id="case-26"></a>

<details><summary>C26 · PASS · tests/test&#95;cause.py::test&#95;cause&#95;nuke&#95;match&#95;dimensions&#91;match-16b---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-NUKE-MATCH
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024549535010010004 | not recorded |
| call | passed | 0.016410160111263394 | not recorded |
| teardown | passed | 0.0317451620940119 | not recorded |

</details>

<a id="case-27"></a>

<details><summary>C27 · PASS · tests/test&#95;cause.py::test&#95;cause&#95;nuke&#95;match&#95;dimensions&#91;match-64b---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-NUKE-MATCH
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024641486816108227 | not recorded |
| call | passed | 0.016520336968824267 | not recorded |
| teardown | passed | 0.3324918339494616 | not recorded |

</details>

<a id="case-28"></a>

<details><summary>C28 · PASS · tests/test&#95;cause.py::test&#95;cause&#95;nuke&#95;match&#95;dimensions&#91;match-req1---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-NUKE-MATCH
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023490003077313304 | not recorded |
| call | passed | 0.016283460892736912 | not recorded |
| teardown | passed | 0.03103711106814444 | not recorded |

</details>

<a id="case-29"></a>

<details><summary>C29 · PASS · tests/test&#95;cause.py::test&#95;cause&#95;nuke&#95;match&#95;dimensions&#91;rob-not-older---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-NUKE-MATCH
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024141276022419333 | not recorded |
| call | passed | 0.016235121060162783 | not recorded |
| teardown | passed | 0.03198967897333205 | not recorded |

</details>

<a id="case-30"></a>

<details><summary>C30 · PASS · tests/test&#95;cause.py::test&#95;cause&#95;nuke&#95;match&#95;dimensions&#91;tlb-miss-gates-sta---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-NUKE-MATCH
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023876911960542202 | not recorded |
| call | passed | 0.016375683015212417 | not recorded |
| teardown | passed | 0.029110115952789783 | not recorded |

</details>

<a id="case-31"></a>

<details><summary>C31 · PASS · tests/test&#95;cause.py::test&#95;cause&#95;nuke&#95;ring&#95;age&#95;boundaries&#91;flag-diff---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-NUKE-AGE
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023404926992952824 | not recorded |
| call | passed | 0.016049210214987397 | not recorded |
| teardown | passed | 0.029337673913687468 | not recorded |

</details>

<a id="case-32"></a>

<details><summary>C32 · PASS · tests/test&#95;cause.py::test&#95;cause&#95;nuke&#95;ring&#95;age&#95;boundaries&#91;flag-diff-value-greater---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-NUKE-AGE
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023379757069051266 | not recorded |
| call | passed | 0.016053555998951197 | not recorded |
| teardown | passed | 0.030543304979801178 | not recorded |

</details>

<a id="case-33"></a>

<details><summary>C33 · PASS · tests/test&#95;cause.py::test&#95;cause&#95;nuke&#95;ring&#95;age&#95;boundaries&#91;mask-single-bit-no-overlap---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-NUKE-AGE
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0247388300485909 | not recorded |
| call | passed | 0.016483403043821454 | not recorded |
| teardown | passed | 0.032002110965549946 | not recorded |

</details>

<a id="case-34"></a>

<details><summary>C34 · PASS · tests/test&#95;cause.py::test&#95;cause&#95;nuke&#95;ring&#95;age&#95;boundaries&#91;mask-single-bit-overlap---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-NUKE-AGE
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023521838011220098 | not recorded |
| call | passed | 0.016166213899850845 | not recorded |
| teardown | passed | 0.3305250839330256 | not recorded |

</details>

<a id="case-35"></a>

<details><summary>C35 · PASS · tests/test&#95;cause.py::test&#95;cause&#95;nuke&#95;ring&#95;age&#95;boundaries&#91;mask-zero---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-NUKE-AGE
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023471880005672574 | not recorded |
| call | passed | 0.015970318112522364 | not recorded |
| teardown | passed | 0.03093677293509245 | not recorded |

</details>

<a id="case-36"></a>

<details><summary>C36 · PASS · tests/test&#95;cause.py::test&#95;cause&#95;nuke&#95;ring&#95;age&#95;boundaries&#91;same-flag-pipe-newer---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-NUKE-AGE
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024532669922336936 | not recorded |
| call | passed | 0.016202526167035103 | not recorded |
| teardown | passed | 0.030526164919137955 | not recorded |

</details>

<a id="case-37"></a>

<details><summary>C37 · PASS · tests/test&#95;cause.py::test&#95;cause&#95;nuke&#95;ring&#95;age&#95;boundaries&#91;same-flag-pipe-older---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-NUKE-AGE
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02365391794592142 | not recorded |
| call | passed | 0.017595087876543403 | not recorded |
| teardown | passed | 0.029207993065938354 | not recorded |

</details>

<a id="case-38"></a>

<details><summary>C38 · PASS · tests/test&#95;cause.py::test&#95;cause&#95;nuke&#95;ring&#95;age&#95;boundaries&#91;same-value-former-forward---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-NUKE-AGE
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023525954922661185 | not recorded |
| call | passed | 0.01602419395931065 | not recorded |
| teardown | passed | 0.028982383897528052 | not recorded |

</details>

<a id="case-39"></a>

<details><summary>C39 · PASS · tests/test&#95;cause.py::test&#95;cause&#95;nuke&#95;ring&#95;age&#95;boundaries&#91;same-value-former-reverse---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-NUKE-AGE
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023065521148964763 | not recorded |
| call | passed | 0.016092367935925722 | not recorded |
| teardown | passed | 0.02960928389802575 | not recorded |

</details>

<a id="case-40"></a>

<details><summary>C40 · PASS · tests/test&#95;cause.py::test&#95;cause&#95;nuke&#95;ring&#95;age&#95;boundaries&#91;wrap-0-to-7---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-NUKE-AGE
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02376445196568966 | not recorded |
| call | passed | 0.01636664499528706 | not recorded |
| teardown | passed | 0.029671896947547793 | not recorded |

</details>

<a id="case-41"></a>

<details><summary>C41 · PASS · tests/test&#95;cause.py::test&#95;cause&#95;nuke&#95;ring&#95;age&#95;boundaries&#91;wrap-7-to-0---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-NUKE-AGE
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024183507077395916 | not recorded |
| call | passed | 0.016208142042160034 | not recorded |
| teardown | passed | 0.02985242591239512 | not recorded |

</details>

<a id="case-42"></a>

<details><summary>C42 · PASS · tests/test&#95;cause.py::test&#95;cause&#95;special&#95;cause3&#95;not&#95;trouble&#95;maker&#95;gated&#91;exception-tlb1-smr0-exception----&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-SPECIAL-CAUSE3
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023899883963167667 | not recorded |
| call | passed | 0.016711710952222347 | not recorded |
| teardown | passed | 0.33227324299514294 | not recorded |

</details>

<a id="case-43"></a>

<details><summary>C43 · PASS · tests/test&#95;cause.py::test&#95;cause&#95;special&#95;cause3&#95;not&#95;trouble&#95;maker&#95;gated&#91;instrtype2-tlb0-smr0-instrType2----&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-SPECIAL-CAUSE3
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02383741387166083 | not recorded |
| call | passed | 0.01759242289699614 | not recorded |
| teardown | passed | 0.04722088994458318 | not recorded |

</details>

<a id="case-44"></a>

<details><summary>C44 · PASS · tests/test&#95;cause.py::test&#95;cause&#95;special&#95;cause3&#95;not&#95;trouble&#95;maker&#95;gated&#91;instrtype2-tlb0-smr1-instrType2----&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-SPECIAL-CAUSE3
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02388932090252638 | not recorded |
| call | passed | 0.016077996930107474 | not recorded |
| teardown | passed | 0.030766010051593184 | not recorded |

</details>

<a id="case-45"></a>

<details><summary>C45 · PASS · tests/test&#95;cause.py::test&#95;cause&#95;special&#95;cause3&#95;not&#95;trouble&#95;maker&#95;gated&#91;instrtype2-tlb1-smr0-instrType2----&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-SPECIAL-CAUSE3
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02461168193258345 | not recorded |
| call | passed | 0.016551316948607564 | not recorded |
| teardown | passed | 0.029656668892130256 | not recorded |

</details>

<a id="case-46"></a>

<details><summary>C46 · PASS · tests/test&#95;cause.py::test&#95;cause&#95;special&#95;cause3&#95;not&#95;trouble&#95;maker&#95;gated&#91;mmio-replay-tlb1-smr0-mmioReplay----&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-SPECIAL-CAUSE3
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024273785995319486 | not recorded |
| call | passed | 0.016348159173503518 | not recorded |
| teardown | passed | 0.02961479895748198 | not recorded |

</details>

<a id="case-47"></a>

<details><summary>C47 · PASS · tests/test&#95;cause.py::test&#95;cause&#95;special&#95;cause3&#95;not&#95;trouble&#95;maker&#95;gated&#91;normal-tlb0-smr0-normal----&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-SPECIAL-CAUSE3
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023567444179207087 | not recorded |
| call | passed | 0.016101713990792632 | not recorded |
| teardown | passed | 0.02904358715750277 | not recorded |

</details>

<a id="case-48"></a>

<details><summary>C48 · PASS · tests/test&#95;cause.py::test&#95;cause&#95;special&#95;cause3&#95;not&#95;trouble&#95;maker&#95;gated&#91;normal-tlb0-smr1-normal----&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-SPECIAL-CAUSE3
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02348801796324551 | not recorded |
| call | passed | 0.016216371906921268 | not recorded |
| teardown | passed | 0.028940373798832297 | not recorded |

</details>

<a id="case-49"></a>

<details><summary>C49 · PASS · tests/test&#95;cause.py::test&#95;cause&#95;special&#95;cause3&#95;not&#95;trouble&#95;maker&#95;gated&#91;normal-tlb1-smr0-normal----&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-SPECIAL-CAUSE3
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023752639070153236 | not recorded |
| call | passed | 0.016221705125644803 | not recorded |
| teardown | passed | 0.030478926841169596 | not recorded |

</details>

<a id="case-50"></a>

<details><summary>C50 · PASS · tests/test&#95;cause.py::test&#95;cause&#95;special&#95;cause3&#95;not&#95;trouble&#95;maker&#95;gated&#91;normal-tlb1-smr1-normal----&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-SPECIAL-CAUSE3
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023330969037488103 | not recorded |
| call | passed | 0.01605235505849123 | not recorded |
| teardown | passed | 0.029515188187360764 | not recorded |

</details>

<a id="case-51"></a>

<details><summary>C51 · PASS · tests/test&#95;cause.py::test&#95;cause&#95;store&#95;forward&#95;paths&#91;cause0-nonreplay-tm0-blocked---bits&#95;cause&#95;0-&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-STORE-PATHS
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02460086508654058 | not recorded |
| call | passed | 0.016365416115149856 | not recorded |
| teardown | passed | 0.030269470997154713 | not recorded |

</details>

<a id="case-52"></a>

<details><summary>C52 · PASS · tests/test&#95;cause.py::test&#95;cause&#95;store&#95;forward&#95;paths&#91;cause0-nonreplay-uncache---bits&#95;cause&#95;0-&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-STORE-PATHS
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023884605150669813 | not recorded |
| call | passed | 0.020267464919015765 | not recorded |
| teardown | passed | 0.04692835407331586 | not recorded |

</details>

<a id="case-53"></a>

<details><summary>C53 · PASS · tests/test&#95;cause.py::test&#95;cause&#95;store&#95;forward&#95;paths&#91;cause1-positive---bits&#95;cause&#95;1-&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-STORE-PATHS
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024456726852804422 | not recorded |
| call | passed | 0.016192502109333873 | not recorded |
| teardown | passed | 0.02920255111530423 | not recorded |

</details>

<a id="case-54"></a>

<details><summary>C54 · PASS · tests/test&#95;cause.py::test&#95;cause&#95;store&#95;forward&#95;paths&#91;cause1-sq-valid0-blocked---bits&#95;cause&#95;1-&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-STORE-PATHS
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023687284905463457 | not recorded |
| call | passed | 0.016061441972851753 | not recorded |
| teardown | passed | 0.030189190059900284 | not recorded |

</details>

<a id="case-55"></a>

<details><summary>C55 · PASS · tests/test&#95;cause.py::test&#95;cause&#95;store&#95;forward&#95;paths&#91;cause1-tm0-blocked---bits&#95;cause&#95;1-&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-STORE-PATHS
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02336632297374308 | not recorded |
| call | passed | 0.01629716996103525 | not recorded |
| teardown | passed | 0.029981026193127036 | not recorded |

</details>

<a id="case-56"></a>

<details><summary>C56 · PASS · tests/test&#95;cause.py::test&#95;cause&#95;store&#95;forward&#95;paths&#91;cause2-positive---bits&#95;cause&#95;2-&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-STORE-PATHS
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023738334188237786 | not recorded |
| call | passed | 0.016344589181244373 | not recorded |
| teardown | passed | 0.029114620992913842 | not recorded |

</details>

<a id="case-57"></a>

<details><summary>C57 · PASS · tests/test&#95;cause.py::test&#95;cause&#95;store&#95;forward&#95;paths&#91;cause2-store-set-hit0-blocked---bits&#95;cause&#95;2-&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-STORE-PATHS
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02340975683182478 | not recorded |
| call | passed | 0.016275543021038175 | not recorded |
| teardown | passed | 0.03124968009069562 | not recorded |

</details>

<a id="case-58"></a>

<details><summary>C58 · PASS · tests/test&#95;cause.py::test&#95;cause&#95;store&#95;forward&#95;paths&#91;cause4-positive---bits&#95;cause&#95;4-&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-STORE-PATHS
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023827038006857038 | not recorded |
| call | passed | 0.016703962115570903 | not recorded |
| teardown | passed | 0.030413320055231452 | not recorded |

</details>

<a id="case-59"></a>

<details><summary>C59 · PASS · tests/test&#95;cause.py::test&#95;cause&#95;store&#95;forward&#95;paths&#91;cause4-sq-valid0-blocked---bits&#95;cause&#95;4-&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-STORE-PATHS
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024502498097717762 | not recorded |
| call | passed | 0.016693081939592957 | not recorded |
| teardown | passed | 0.03134853788651526 | not recorded |

</details>

<a id="case-60"></a>

<details><summary>C60 · PASS · tests/test&#95;cause.py::test&#95;cause&#95;store&#95;uncache0&#95;replay&#95;and&#95;nonreplay&#91;nonreplay-not-uncache---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-STORE-UNCACHE0
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02389006200246513 | not recorded |
| call | passed | 0.0161837509367615 | not recorded |
| teardown | passed | 0.03108319896273315 | not recorded |

</details>

<a id="case-61"></a>

<details><summary>C61 · PASS · tests/test&#95;cause.py::test&#95;cause&#95;store&#95;uncache0&#95;replay&#95;and&#95;nonreplay&#91;nonreplay-uncache---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-STORE-UNCACHE0
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024027105886489153 | not recorded |
| call | passed | 0.016348427161574364 | not recorded |
| teardown | passed | 0.029739891877397895 | not recorded |

</details>

<a id="case-62"></a>

<details><summary>C62 · PASS · tests/test&#95;cause.py::test&#95;cause&#95;store&#95;uncache0&#95;replay&#95;and&#95;nonreplay&#91;nonreplay-uncache-tm0---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-STORE-UNCACHE0
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024662120966240764 | not recorded |
| call | passed | 0.01658119517378509 | not recorded |
| teardown | passed | 0.0315262449439615 | not recorded |

</details>

<a id="case-63"></a>

<details><summary>C63 · PASS · tests/test&#95;cause.py::test&#95;cause&#95;store&#95;uncache0&#95;replay&#95;and&#95;nonreplay&#91;replay-mmio-even-uncache---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-STORE-UNCACHE0
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.025524595053866506 | not recorded |
| call | passed | 0.016449443995952606 | not recorded |
| teardown | passed | 0.02977196895517409 | not recorded |

</details>

<a id="case-64"></a>

<details><summary>C64 · PASS · tests/test&#95;cause.py::test&#95;cause&#95;store&#95;uncache0&#95;replay&#95;and&#95;nonreplay&#91;replay-nc-forward-invalid---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-STORE-UNCACHE0
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023736191913485527 | not recorded |
| call | passed | 0.01631653495132923 | not recorded |
| teardown | passed | 0.03035178012214601 | not recorded |

</details>

<a id="case-65"></a>

<details><summary>C65 · PASS · tests/test&#95;cause.py::test&#95;cause&#95;store&#95;uncache0&#95;replay&#95;and&#95;nonreplay&#91;replay-nc-no-reason---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-STORE-UNCACHE0
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023583044996485114 | not recorded |
| call | passed | 0.01615310087800026 | not recorded |
| teardown | passed | 0.029563846066594124 | not recorded |

</details>

<a id="case-66"></a>

<details><summary>C66 · PASS · tests/test&#95;cause.py::test&#95;cause&#95;store&#95;uncache0&#95;replay&#95;and&#95;nonreplay&#91;replay-nc-nuke---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-STORE-UNCACHE0
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02370519796386361 | not recorded |
| call | passed | 0.016238472890108824 | not recorded |
| teardown | passed | 0.029052299913018942 | not recorded |

</details>

<a id="case-67"></a>

<details><summary>C67 · PASS · tests/test&#95;cause.py::test&#95;cause&#95;store&#95;uncache0&#95;replay&#95;and&#95;nonreplay&#91;replay-nc-rar-nack---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-STORE-UNCACHE0
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02462884900160134 | not recorded |
| call | passed | 0.01651829807087779 | not recorded |
| teardown | passed | 0.030097376089543104 | not recorded |

</details>

<a id="case-68"></a>

<details><summary>C68 · PASS · tests/test&#95;cause.py::test&#95;cause&#95;store&#95;uncache0&#95;replay&#95;and&#95;nonreplay&#91;replay-nc-raw-nack---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-STORE-UNCACHE0
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023435689974576235 | not recorded |
| call | passed | 0.016144542954862118 | not recorded |
| teardown | passed | 0.030163393123075366 | not recorded |

</details>

<a id="case-69"></a>

<details><summary>C69 · PASS · tests/test&#95;cause.py::test&#95;cause&#95;store&#95;uncache0&#95;replay&#95;and&#95;nonreplay&#91;replay-nc-sq-data-invalid---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-STORE-UNCACHE0
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02348686079494655 | not recorded |
| call | passed | 0.016277232905849814 | not recorded |
| teardown | passed | 0.3402179819531739 | not recorded |

</details>

<a id="case-70"></a>

<details><summary>C70 · PASS · tests/test&#95;cause.py::test&#95;cause&#95;trouble&#95;maker&#95;gating&#95;and&#95;cause&#95;or&#91;bank-conflict-cause8----&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-TROUBLEMAKER
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023139277007430792 | not recorded |
| call | passed | 0.0159556670114398 | not recorded |
| teardown | passed | 0.029044742928817868 | not recorded |

</details>

<a id="case-71"></a>

<details><summary>C71 · PASS · tests/test&#95;cause.py::test&#95;cause&#95;trouble&#95;maker&#95;gating&#95;and&#95;cause&#95;or&#91;baseline----&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-TROUBLEMAKER
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023132098140195012 | not recorded |
| call | passed | 0.01620298787020147 | not recorded |
| teardown | passed | 0.029322122922167182 | not recorded |

</details>

<a id="case-72"></a>

<details><summary>C72 · PASS · tests/test&#95;cause.py::test&#95;cause&#95;trouble&#95;maker&#95;gating&#95;and&#95;cause&#95;or&#91;cause11-tag----&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-TROUBLEMAKER
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02462531696073711 | not recorded |
| call | passed | 0.016285767080262303 | not recorded |
| teardown | passed | 0.028983910800889134 | not recorded |

</details>

<a id="case-73"></a>

<details><summary>C73 · PASS · tests/test&#95;cause.py::test&#95;cause&#95;trouble&#95;maker&#95;gating&#95;and&#95;cause&#95;or&#91;dcache-miss-cause6----&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-TROUBLEMAKER
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02327295788563788 | not recorded |
| call | passed | 0.016019799979403615 | not recorded |
| teardown | passed | 0.028537506004795432 | not recorded |

</details>

<a id="case-74"></a>

<details><summary>C74 · PASS · tests/test&#95;cause.py::test&#95;cause&#95;trouble&#95;maker&#95;gating&#95;and&#95;cause&#95;or&#91;exception-exc3----&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-TROUBLEMAKER
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023344822926446795 | not recorded |
| call | passed | 0.01609470695257187 | not recorded |
| teardown | passed | 0.02865973301231861 | not recorded |

</details>

<a id="case-75"></a>

<details><summary>C75 · PASS · tests/test&#95;cause.py::test&#95;cause&#95;trouble&#95;maker&#95;gating&#95;and&#95;cause&#95;or&#91;forward-invalid-cause1----&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-TROUBLEMAKER
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023573932936415076 | not recorded |
| call | passed | 0.016178617952391505 | not recorded |
| teardown | passed | 0.32016309909522533 | not recorded |

</details>

<a id="case-76"></a>

<details><summary>C76 · PASS · tests/test&#95;cause.py::test&#95;cause&#95;trouble&#95;maker&#95;gating&#95;and&#95;cause&#95;or&#91;instrtype2-gate----&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-TROUBLEMAKER
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024200567975640297 | not recorded |
| call | passed | 0.01655017281882465 | not recorded |
| teardown | passed | 0.03159472392871976 | not recorded |

</details>

<a id="case-77"></a>

<details><summary>C77 · PASS · tests/test&#95;cause.py::test&#95;cause&#95;trouble&#95;maker&#95;gating&#95;and&#95;cause&#95;or&#91;mmio-replay----&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-TROUBLEMAKER
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02338503487408161 | not recorded |
| call | passed | 0.01600894914008677 | not recorded |
| teardown | passed | 0.029852563980966806 | not recorded |

</details>

<a id="case-78"></a>

<details><summary>C78 · PASS · tests/test&#95;cause.py::test&#95;cause&#95;trouble&#95;maker&#95;gating&#95;and&#95;cause&#95;or&#91;mshr-nack-cause5----&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-TROUBLEMAKER
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02340788091532886 | not recorded |
| call | passed | 0.016063121147453785 | not recorded |
| teardown | passed | 0.03005138784646988 | not recorded |

</details>

<a id="case-79"></a>

<details><summary>C79 · PASS · tests/test&#95;cause.py::test&#95;cause&#95;trouble&#95;maker&#95;gating&#95;and&#95;cause&#95;or&#91;rar-nack-cause9----&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-TROUBLEMAKER
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023766204016283154 | not recorded |
| call | passed | 0.01615075091831386 | not recorded |
| teardown | passed | 0.028795376885682344 | not recorded |

</details>

<a id="case-80"></a>

<details><summary>C80 · PASS · tests/test&#95;cause.py::test&#95;cause&#95;trouble&#95;maker&#95;gating&#95;and&#95;cause&#95;or&#91;special-mode-cause3----&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-TROUBLEMAKER
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023389868903905153 | not recorded |
| call | passed | 0.01610127300955355 | not recorded |
| teardown | passed | 0.029521479038521647 | not recorded |

</details>

<a id="case-81"></a>

<details><summary>C81 · PASS · tests/test&#95;cause.py::test&#95;cause&#95;trouble&#95;maker&#95;gating&#95;and&#95;cause&#95;or&#91;sq-data-invalid-cause4----&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-TROUBLEMAKER
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023358099861070514 | not recorded |
| call | passed | 0.016084037953987718 | not recorded |
| teardown | passed | 0.02904146001674235 | not recorded |

</details>

<a id="case-82"></a>

<details><summary>C82 · PASS · tests/test&#95;cause.py::test&#95;cause&#95;trouble&#95;maker&#95;gating&#95;and&#95;cause&#95;or&#91;store-set-addr-invalid-cause2----&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-TROUBLEMAKER
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02428433089517057 | not recorded |
| call | passed | 0.01766473287716508 | not recorded |
| teardown | passed | 0.02909812401048839 | not recorded |

</details>

<a id="case-83"></a>

<details><summary>C83 · PASS · tests/test&#95;cause.py::test&#95;cause&#95;trouble&#95;maker&#95;gating&#95;and&#95;cause&#95;or&#91;uncache-cause0----&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-TROUBLEMAKER
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023974562995135784 | not recorded |
| call | passed | 0.016321466071531177 | not recorded |
| teardown | passed | 0.03098753304220736 | not recorded |

</details>

<a id="case-84"></a>

<details><summary>C84 · PASS · tests/test&#95;class.py::test&#95;class&#95;fault&#95;blocks&#95;nc&#95;mmio&#91;fault13-blocks-mmio----bits&#95;uop&#95;exceptionVec&#95;13--&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CLASS-FAULT-BLOCK
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02436350309289992 | not recorded |
| call | passed | 0.01684165303595364 | not recorded |
| teardown | passed | 0.03143869014456868 | not recorded |

</details>

<a id="case-85"></a>

<details><summary>C85 · PASS · tests/test&#95;class.py::test&#95;class&#95;fault&#95;blocks&#95;nc&#95;mmio&#91;fault21-blocks-pmp-mmio----bits&#95;uop&#95;exceptionVec&#95;21--&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CLASS-FAULT-BLOCK
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02585120196454227 | not recorded |
| call | passed | 0.016616865061223507 | not recorded |
| teardown | passed | 0.3306129979901016 | not recorded |

</details>

<a id="case-86"></a>

<details><summary>C86 · PASS · tests/test&#95;class.py::test&#95;class&#95;fault&#95;blocks&#95;nc&#95;mmio&#91;fault5-blocks-nc----bits&#95;uop&#95;exceptionVec&#95;5--&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CLASS-FAULT-BLOCK
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023879294050857425 | not recorded |
| call | passed | 0.016278744908049703 | not recorded |
| teardown | passed | 0.0292040619533509 | not recorded |

</details>

<a id="case-87"></a>

<details><summary>C87 · PASS · tests/test&#95;class.py::test&#95;class&#95;fault&#95;blocks&#95;nc&#95;mmio&#91;positive-mmio------&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CLASS-FAULT-BLOCK
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0235267230309546 | not recorded |
| call | passed | 0.0162631468847394 | not recorded |
| teardown | passed | 0.031432499876245856 | not recorded |

</details>

<a id="case-88"></a>

<details><summary>C88 · PASS · tests/test&#95;class.py::test&#95;class&#95;fault&#95;blocks&#95;nc&#95;mmio&#91;positive-nc------&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CLASS-FAULT-BLOCK
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02365648513659835 | not recorded |
| call | passed | 0.01611071592196822 | not recorded |
| teardown | passed | 0.029378016013652086 | not recorded |

</details>

<a id="case-89"></a>

<details><summary>C89 · PASS · tests/test&#95;class.py::test&#95;class&#95;fault&#95;blocks&#95;nc&#95;mmio&#91;tlb-miss-bit1-zero-blocks------&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CLASS-FAULT-BLOCK
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.025252727093175054 | not recorded |
| call | passed | 0.01653413102030754 | not recorded |
| teardown | passed | 0.031155513133853674 | not recorded |

</details>

<a id="case-90"></a>

<details><summary>C90 · PASS · tests/test&#95;class.py::test&#95;class&#95;nc&#95;mmio&#95;formula&#91;fault13-block-mmio----bits&#95;uop&#95;exceptionVec&#95;13--&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CLASS-NCMMIO
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024684472009539604 | not recorded |
| call | passed | 0.01664824108593166 | not recorded |
| teardown | passed | 0.030708821956068277 | not recorded |

</details>

<a id="case-91"></a>

<details><summary>C91 · PASS · tests/test&#95;class.py::test&#95;class&#95;nc&#95;mmio&#95;formula&#91;fault21-block-pmp-mmio----bits&#95;uop&#95;exceptionVec&#95;21--&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CLASS-NCMMIO
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023706768872216344 | not recorded |
| call | passed | 0.01752297906205058 | not recorded |
| teardown | passed | 0.02952143386937678 | not recorded |

</details>

<a id="case-92"></a>

<details><summary>C92 · PASS · tests/test&#95;class.py::test&#95;class&#95;nc&#95;mmio&#95;formula&#91;fault5-block-nc----bits&#95;uop&#95;exceptionVec&#95;5--&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CLASS-NCMMIO
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023971243994310498 | not recorded |
| call | passed | 0.01622449094429612 | not recorded |
| teardown | passed | 0.029782054014503956 | not recorded |

</details>

<a id="case-93"></a>

<details><summary>C93 · PASS · tests/test&#95;class.py::test&#95;class&#95;nc&#95;mmio&#95;formula&#91;mmio-by-pbmt10------&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CLASS-NCMMIO
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023519342066720128 | not recorded |
| call | passed | 0.016081165056675673 | not recorded |
| teardown | passed | 0.030528753995895386 | not recorded |

</details>

<a id="case-94"></a>

<details><summary>C94 · PASS · tests/test&#95;class.py::test&#95;class&#95;nc&#95;mmio&#95;formula&#91;mmio-by-pmp------&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CLASS-NCMMIO
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02421868988312781 | not recorded |
| call | passed | 0.016341122100129724 | not recorded |
| teardown | passed | 0.029641757952049375 | not recorded |

</details>

<a id="case-95"></a>

<details><summary>C95 · PASS · tests/test&#95;class.py::test&#95;class&#95;nc&#95;mmio&#95;formula&#91;nc-by-pbmt01------&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CLASS-NCMMIO
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024634149158373475 | not recorded |
| call | passed | 0.01605986594222486 | not recorded |
| teardown | passed | 0.029540888965129852 | not recorded |

</details>

<a id="case-96"></a>

<details><summary>C96 · PASS · tests/test&#95;class.py::test&#95;class&#95;nc&#95;mmio&#95;formula&#91;nc-by-pbmt01-pmp1------&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CLASS-NCMMIO
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023626761976629496 | not recorded |
| call | passed | 0.016240510158240795 | not recorded |
| teardown | passed | 0.02990046888589859 | not recorded |

</details>

<a id="case-97"></a>

<details><summary>C97 · PASS · tests/test&#95;class.py::test&#95;class&#95;nc&#95;mmio&#95;formula&#91;normal------&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CLASS-NCMMIO
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.042343823006376624 | not recorded |
| call | passed | 0.016197679098695517 | not recorded |
| teardown | passed | 0.030702367890626192 | not recorded |

</details>

<a id="case-98"></a>

<details><summary>C98 · PASS · tests/test&#95;class.py::test&#95;class&#95;nc&#95;mmio&#95;formula&#91;pbmt11-neither------&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CLASS-NCMMIO
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024664422031491995 | not recorded |
| call | passed | 0.016446751076728106 | not recorded |
| teardown | passed | 0.029751932015642524 | not recorded |

</details>

<a id="case-99"></a>

<details><summary>C99 · PASS · tests/test&#95;class.py::test&#95;class&#95;nc&#95;mmio&#95;formula&#91;tlb-miss-block------&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CLASS-NCMMIO
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02406680886633694 | not recorded |
| call | passed | 0.016363020986318588 | not recorded |
| teardown | passed | 0.031712020048871636 | not recorded |

</details>

<a id="case-100"></a>

<details><summary>C100 · PASS · tests/test&#95;class.py::test&#95;class&#95;replay&#95;derivation&#95;and&#95;cause0&#91;no-replay---isUncache---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CLASS-REPLAY-DERIVE
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024108209880068898 | not recorded |
| call | passed | 0.0162945210468024 | not recorded |
| teardown | passed | 0.03149678511545062 | not recorded |

</details>

<a id="case-101"></a>

<details><summary>C101 · PASS · tests/test&#95;class.py::test&#95;class&#95;replay&#95;derivation&#95;and&#95;cause0&#91;replay-mmio---isUncache---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CLASS-REPLAY-DERIVE
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024090744089335203 | not recorded |
| call | passed | 0.01629048795439303 | not recorded |
| teardown | passed | 0.031506377970799804 | not recorded |

</details>

<a id="case-102"></a>

<details><summary>C102 · PASS · tests/test&#95;class.py::test&#95;class&#95;replay&#95;derivation&#95;and&#95;cause0&#91;replay-nc-forward-invalid---forwardInvalid---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CLASS-REPLAY-DERIVE
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023961803875863552 | not recorded |
| call | passed | 0.016479963902384043 | not recorded |
| teardown | passed | 0.030405821977183223 | not recorded |

</details>

<a id="case-103"></a>

<details><summary>C103 · PASS · tests/test&#95;class.py::test&#95;class&#95;replay&#95;derivation&#95;and&#95;cause0&#91;replay-nc-no-reason------&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CLASS-REPLAY-DERIVE
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02414359082467854 | not recorded |
| call | passed | 0.01624811813235283 | not recorded |
| teardown | passed | 0.03149563493207097 | not recorded |

</details>

<a id="case-104"></a>

<details><summary>C104 · PASS · tests/test&#95;class.py::test&#95;class&#95;replay&#95;derivation&#95;and&#95;cause0&#91;replay-nc-nuke---nuke---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CLASS-REPLAY-DERIVE
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0243947128765285 | not recorded |
| call | passed | 0.01659540692344308 | not recorded |
| teardown | passed | 0.03158289915882051 | not recorded |

</details>

<a id="case-105"></a>

<details><summary>C105 · PASS · tests/test&#95;class.py::test&#95;class&#95;replay&#95;derivation&#95;and&#95;cause0&#91;replay-nc-rar-nack---rarNack---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CLASS-REPLAY-DERIVE
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023757793940603733 | not recorded |
| call | passed | 0.017604531021788716 | not recorded |
| teardown | passed | 0.03006790392100811 | not recorded |

</details>

<a id="case-106"></a>

<details><summary>C106 · PASS · tests/test&#95;class.py::test&#95;class&#95;replay&#95;derivation&#95;and&#95;cause0&#91;replay-nc-raw-nack---rawNack---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CLASS-REPLAY-DERIVE
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024085281183943152 | not recorded |
| call | passed | 0.01640438591130078 | not recorded |
| teardown | passed | 0.029857994057238102 | not recorded |

</details>

<a id="case-107"></a>

<details><summary>C107 · PASS · tests/test&#95;class.py::test&#95;class&#95;replay&#95;derivation&#95;and&#95;cause0&#91;replay-nc-replay0---isUncache---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CLASS-REPLAY-DERIVE
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02405283902771771 | not recorded |
| call | passed | 0.016289486084133387 | not recorded |
| teardown | passed | 0.03010490699671209 | not recorded |

</details>

<a id="case-108"></a>

<details><summary>C108 · PASS · tests/test&#95;class.py::test&#95;class&#95;replay&#95;derivation&#95;and&#95;cause0&#91;replay-nc-sq-data-invalid---sqDataInvalid---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CLASS-REPLAY-DERIVE
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024045404978096485 | not recorded |
| call | passed | 0.016675699036568403 | not recorded |
| teardown | passed | 0.030949670122936368 | not recorded |

</details>

<a id="case-109"></a>

<details><summary>C109 · PASS · tests/test&#95;coverage&#95;selftest.py::test&#95;auxiliary&#95;probe&#95;capture&#95;false&#95;report&#95;and&#95;error&#95;control</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00025748880580067635 | not recorded |
| call | passed | 0.0004108319990336895 | not recorded |
| teardown | passed | 0.00010272604413330555 | not recorded |

</details>

<a id="case-110"></a>

<details><summary>C110 · PASS · tests/test&#95;coverage&#95;selftest.py::test&#95;coverage&#95;schema&#95;traceability</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0002620341256260872 | not recorded |
| call | passed | 0.0007869601249694824 | not recorded |
| teardown | passed | 0.00010297517292201519 | not recorded |

</details>

<a id="case-111"></a>

<details><summary>C111 · PASS · tests/test&#95;coverage&#95;selftest.py::test&#95;formal&#95;capture&#95;registration&#95;and&#95;manual&#95;sampling&#95;are&#95;opted&#95;in</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0001030629500746727 | not recorded |
| call | passed | 0.0001229848712682724 | not recorded |
| teardown | passed | 9.577907621860504e-05 | not recorded |

</details>

<a id="case-112"></a>

<details><summary>C112 · PASS · tests/test&#95;coverage&#95;selftest.py::test&#95;observation&#95;fields&#95;cover&#95;every&#95;point</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01697444007731974 | not recorded |
| call | passed | 0.0007382719777524471 | not recorded |
| teardown | passed | 0.020552373956888914 | not recorded |

</details>

<a id="case-113"></a>

<details><summary>C113 · PASS · tests/test&#95;coverage&#95;selftest.py::test&#95;selftest&#95;recorder&#95;samples&#95;real&#95;snapshot</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.017040484817698598 | not recorded |
| call | passed | 0.01488004787825048 | not recorded |
| teardown | passed | 0.020477138925343752 | not recorded |

</details>

<a id="case-114"></a>

<details><summary>C114 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;envcheck&#95;finish&#95;rejects&#95;pending&#95;and&#95;unconsumed&#95;response</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023653991986066103 | not recorded |
| call | passed | 0.024526577908545732 | not recorded |
| teardown | passed | 0.02211274392902851 | not recorded |

</details>

<a id="case-115"></a>

<details><summary>C115 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;envcheck&#95;input&#95;delivery&#95;and&#95;reset&#95;mismatch&#95;rejected</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02351623005233705 | not recorded |
| call | passed | 0.01055584498681128 | not recorded |
| teardown | passed | 0.021538833854719996 | not recorded |

</details>

<a id="case-116"></a>

<details><summary>C116 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;envcheck&#95;legal&#95;comb&#95;sampling&#95;same&#95;cycle</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.04294007201679051 | not recorded |
| call | passed | 0.013885827036574483 | not recorded |
| teardown | passed | 0.022681698901578784 | not recorded |

</details>

<a id="case-117"></a>

<details><summary>C117 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;envcheck&#95;legal&#95;pipeline&#95;identity&#95;order&#95;and&#95;finish</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02320120297372341 | not recorded |
| call | passed | 0.03065156494267285 | not recorded |
| teardown | passed | 0.021605663001537323 | not recorded |

</details>

<a id="case-118"></a>

<details><summary>C118 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;envcheck&#95;missing&#95;or&#95;extra&#95;fields&#95;rejected&#95;without&#95;zero&#95;fill</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0002001090906560421 | not recorded |
| call | passed | 0.0006197679322212934 | not recorded |
| teardown | passed | 0.00010959012433886528 | not recorded |

</details>

<a id="case-119"></a>

<details><summary>C119 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;envcheck&#95;no&#95;fabricated&#95;duplicate&#95;or&#95;zero&#95;acceptance</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02337685809470713 | not recorded |
| call | passed | 0.013909592991694808 | not recorded |
| teardown | passed | 0.02204881701618433 | not recorded |

</details>

<a id="case-120"></a>

<details><summary>C120 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;envcheck&#95;payload&#95;hold&#95;and&#95;two&#95;stage&#95;perf&#95;positive</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023701771860942245 | not recorded |
| call | passed | 0.024033244932070374 | not recorded |
| teardown | passed | 0.022136647021397948 | not recorded |

</details>

<a id="case-121"></a>

<details><summary>C121 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;envcheck&#95;reset&#95;and&#95;cancelled&#95;accounting&#95;positive</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02390348888002336 | not recorded |
| call | passed | 0.05008583213202655 | not recorded |
| teardown | passed | 0.3234643170144409 | not recorded |

</details>

<a id="case-122"></a>

<details><summary>C122 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;envcheck&#95;single&#95;wrong&#95;output&#95;field&#95;rejected</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02455707103945315 | not recorded |
| call | passed | 0.008673585951328278 | not recorded |
| teardown | passed | 0.02234688913449645 | not recorded |

</details>

<a id="case-123"></a>

<details><summary>C123 · PASS · tests/test&#95;exc.py::test&#95;af&#95;pmp&#95;ld&#95;tlb&#95;hit&#95;common&#95;term&#91;ld0-hit0&#93;</summary>

- selftest: false; roles: —; scenario tags: S-AF-PMP-LD
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024606010876595974 | not recorded |
| call | passed | 0.016750994138419628 | not recorded |
| teardown | passed | 0.03348421794362366 | not recorded |

</details>

<a id="case-124"></a>

<details><summary>C124 · PASS · tests/test&#95;exc.py::test&#95;af&#95;pmp&#95;ld&#95;tlb&#95;hit&#95;common&#95;term&#91;ld0-hit1&#93;</summary>

- selftest: false; roles: —; scenario tags: S-AF-PMP-LD
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024925976060330868 | not recorded |
| call | passed | 0.01654594694264233 | not recorded |
| teardown | passed | 0.03115468379110098 | not recorded |

</details>

<a id="case-125"></a>

<details><summary>C125 · PASS · tests/test&#95;exc.py::test&#95;af&#95;pmp&#95;ld&#95;tlb&#95;hit&#95;common&#95;term&#91;ld1-hit0&#93;</summary>

- selftest: false; roles: —; scenario tags: S-AF-PMP-LD
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02569916215725243 | not recorded |
| call | passed | 0.016583652002736926 | not recorded |
| teardown | passed | 0.03332948894239962 | not recorded |

</details>

<a id="case-126"></a>

<details><summary>C126 · PASS · tests/test&#95;exc.py::test&#95;af&#95;pmp&#95;ld&#95;tlb&#95;hit&#95;common&#95;term&#91;ld1-hit1&#93;</summary>

- selftest: false; roles: —; scenario tags: S-AF-PMP-LD
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.025695959804579616 | not recorded |
| call | passed | 0.016877650981768966 | not recorded |
| teardown | passed | 0.33354916190728545 | not recorded |

</details>

<a id="case-127"></a>

<details><summary>C127 · PASS · tests/test&#95;exc.py::test&#95;af&#95;sources&#95;or&#95;and&#95;zero&#95;control&#91;bypass-nderr---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-AF-SOURCES
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.025200337171554565 | not recorded |
| call | passed | 0.016187884844839573 | not recorded |
| teardown | passed | 0.031027670949697495 | not recorded |

</details>

<a id="case-128"></a>

<details><summary>C128 · PASS · tests/test&#95;exc.py::test&#95;af&#95;sources&#95;or&#95;and&#95;zero&#95;control&#91;input-exc5---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-AF-SOURCES
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023910848889499903 | not recorded |
| call | passed | 0.01826034695841372 | not recorded |
| teardown | passed | 0.03176204999908805 | not recorded |

</details>

<a id="case-129"></a>

<details><summary>C129 · PASS · tests/test&#95;exc.py::test&#95;af&#95;sources&#95;or&#95;and&#95;zero&#95;control&#91;instrtype1-is-uncache---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-AF-SOURCES
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024461691034957767 | not recorded |
| call | passed | 0.016342880902811885 | not recorded |
| teardown | passed | 0.0303604481741786 | not recorded |

</details>

<a id="case-130"></a>

<details><summary>C130 · PASS · tests/test&#95;exc.py::test&#95;af&#95;sources&#95;or&#95;and&#95;zero&#95;control&#91;mshr-and-tld-denied---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-AF-SOURCES
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024500963045284152 | not recorded |
| call | passed | 0.01652515702880919 | not recorded |
| teardown | passed | 0.03158797603100538 | not recorded |

</details>

<a id="case-131"></a>

<details><summary>C131 · PASS · tests/test&#95;exc.py::test&#95;af&#95;sources&#95;or&#95;and&#95;zero&#95;control&#91;mshr-denied---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-AF-SOURCES
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02463446417823434 | not recorded |
| call | passed | 0.016288378974422812 | not recorded |
| teardown | passed | 0.029993019066751003 | not recorded |

</details>

<a id="case-132"></a>

<details><summary>C132 · PASS · tests/test&#95;exc.py::test&#95;af&#95;sources&#95;or&#95;and&#95;zero&#95;control&#91;tld-denied---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-AF-SOURCES
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02397450595162809 | not recorded |
| call | passed | 0.01616668701171875 | not recorded |
| teardown | passed | 0.030804974026978016 | not recorded |

</details>

<a id="case-133"></a>

<details><summary>C133 · PASS · tests/test&#95;exc.py::test&#95;af&#95;sources&#95;or&#95;and&#95;zero&#95;control&#91;unalign-is-mmio---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-AF-SOURCES
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024126345990225673 | not recorded |
| call | passed | 0.01618554792366922 | not recorded |
| teardown | passed | 0.031643988797441125 | not recorded |

</details>

<a id="case-134"></a>

<details><summary>C134 · PASS · tests/test&#95;exc.py::test&#95;af&#95;sources&#95;or&#95;and&#95;zero&#95;control&#91;zero-control---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-AF-SOURCES
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024016713025048375 | not recorded |
| call | passed | 0.016297072870656848 | not recorded |
| teardown | passed | 0.030707011930644512 | not recorded |

</details>

<a id="case-135"></a>

<details><summary>C135 · PASS · tests/test&#95;exc.py::test&#95;am&#95;truth&#95;table&#95;and&#95;blockers&#91;align-blocks-----&#93;</summary>

- selftest: false; roles: —; scenario tags: S-AM-TRUTH
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024078974034637213 | not recorded |
| call | passed | 0.01792938099242747 | not recorded |
| teardown | passed | 0.030862209852784872 | not recorded |

</details>

<a id="case-136"></a>

<details><summary>C136 · PASS · tests/test&#95;exc.py::test&#95;am&#95;truth&#95;table&#95;and&#95;blockers&#91;all-conditions-----&#93;</summary>

- selftest: false; roles: —; scenario tags: S-AM-TRUTH
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.025349331786856055 | not recorded |
| call | passed | 0.016575238900259137 | not recorded |
| teardown | passed | 0.03113603312522173 | not recorded |

</details>

<a id="case-137"></a>

<details><summary>C137 · PASS · tests/test&#95;exc.py::test&#95;am&#95;truth&#95;table&#95;and&#95;blockers&#91;all-off-----&#93;</summary>

- selftest: false; roles: —; scenario tags: S-AM-TRUTH
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024091102881357074 | not recorded |
| call | passed | 0.01680106110870838 | not recorded |
| teardown | passed | 0.03160875290632248 | not recorded |

</details>

<a id="case-138"></a>

<details><summary>C138 · PASS · tests/test&#95;exc.py::test&#95;am&#95;truth&#95;table&#95;and&#95;blockers&#91;instrtype0-blocks-----&#93;</summary>

- selftest: false; roles: —; scenario tags: S-AM-TRUTH
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02435046201571822 | not recorded |
| call | passed | 0.016358042135834694 | not recorded |
| teardown | passed | 0.030382178956642747 | not recorded |

</details>

<a id="case-139"></a>

<details><summary>C139 · PASS · tests/test&#95;exc.py::test&#95;am&#95;truth&#95;table&#95;and&#95;blockers&#91;nc-with-pmp-blocks-----&#93;</summary>

- selftest: false; roles: —; scenario tags: S-AM-TRUTH
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02533408091403544 | not recorded |
| call | passed | 0.016610265942290425 | not recorded |
| teardown | passed | 0.031531945103779435 | not recorded |

</details>

<a id="case-140"></a>

<details><summary>C140 · PASS · tests/test&#95;exc.py::test&#95;am&#95;truth&#95;table&#95;and&#95;blockers&#91;not-nc-blocks-----&#93;</summary>

- selftest: false; roles: —; scenario tags: S-AM-TRUTH
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024136867141351104 | not recorded |
| call | passed | 0.016318434150889516 | not recorded |
| teardown | passed | 0.031722962157800794 | not recorded |

</details>

<a id="case-141"></a>

<details><summary>C141 · PASS · tests/test&#95;exc.py::test&#95;am&#95;truth&#95;table&#95;and&#95;blockers&#91;pmp-unaccessable-blocks-----&#93;</summary>

- selftest: false; roles: —; scenario tags: S-AM-TRUTH
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02495799888856709 | not recorded |
| call | passed | 0.016510199988260865 | not recorded |
| teardown | passed | 0.030478985980153084 | not recorded |

</details>

<a id="case-142"></a>

<details><summary>C142 · PASS · tests/test&#95;exc.py::test&#95;hwe&#95;sources&#95;or&#95;and&#95;denied&#95;gate&#91;bypass-derr---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-HWE-SOURCES
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.025064619025215507 | not recorded |
| call | passed | 0.01650379505008459 | not recorded |
| teardown | passed | 0.3310260178986937 | not recorded |

</details>

<a id="case-143"></a>

<details><summary>C143 · PASS · tests/test&#95;exc.py::test&#95;hwe&#95;sources&#95;or&#95;and&#95;denied&#95;gate&#91;bypass-valid0-derr---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-HWE-SOURCES
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.025181150063872337 | not recorded |
| call | passed | 0.016672114841639996 | not recorded |
| teardown | passed | 0.03369001601822674 | not recorded |

</details>

<a id="case-144"></a>

<details><summary>C144 · PASS · tests/test&#95;exc.py::test&#95;hwe&#95;sources&#95;or&#95;and&#95;denied&#95;gate&#91;input-exc19---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-HWE-SOURCES
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02418030216358602 | not recorded |
| call | passed | 0.016154524870216846 | not recorded |
| teardown | passed | 0.03170096199028194 | not recorded |

</details>

<a id="case-145"></a>

<details><summary>C145 · PASS · tests/test&#95;exc.py::test&#95;hwe&#95;sources&#95;or&#95;and&#95;denied&#95;gate&#91;mshr-corrupt---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-HWE-SOURCES
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024083983153104782 | not recorded |
| call | passed | 0.01663129194639623 | not recorded |
| teardown | passed | 0.032089160988107324 | not recorded |

</details>

<a id="case-146"></a>

<details><summary>C146 · PASS · tests/test&#95;exc.py::test&#95;hwe&#95;sources&#95;or&#95;and&#95;denied&#95;gate&#91;mshr-denied-corrupt---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-HWE-SOURCES
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024859217926859856 | not recorded |
| call | passed | 0.01629743305966258 | not recorded |
| teardown | passed | 0.05237327516078949 | not recorded |

</details>

<a id="case-147"></a>

<details><summary>C147 · PASS · tests/test&#95;exc.py::test&#95;hwe&#95;sources&#95;or&#95;and&#95;denied&#95;gate&#91;mshr-valid0-corrupt---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-HWE-SOURCES
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02528810710646212 | not recorded |
| call | passed | 0.016426360933110118 | not recorded |
| teardown | passed | 0.03194030816666782 | not recorded |

</details>

<a id="case-148"></a>

<details><summary>C148 · PASS · tests/test&#95;exc.py::test&#95;hwe&#95;sources&#95;or&#95;and&#95;denied&#95;gate&#91;tld-corrupt---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-HWE-SOURCES
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024334335001185536 | not recorded |
| call | passed | 0.016288487007841468 | not recorded |
| teardown | passed | 0.031335737090557814 | not recorded |

</details>

<a id="case-149"></a>

<details><summary>C149 · PASS · tests/test&#95;exc.py::test&#95;hwe&#95;sources&#95;or&#95;and&#95;denied&#95;gate&#91;tld-denied-corrupt---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-HWE-SOURCES
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02394772693514824 | not recorded |
| call | passed | 0.016056552063673735 | not recorded |
| teardown | passed | 0.02960569621063769 | not recorded |

</details>

<a id="case-150"></a>

<details><summary>C150 · PASS · tests/test&#95;exc.py::test&#95;hwe&#95;sources&#95;or&#95;and&#95;denied&#95;gate&#91;tld-valid0-corrupt---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-HWE-SOURCES
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023617603117600083 | not recorded |
| call | passed | 0.01603781897574663 | not recorded |
| teardown | passed | 0.031497573014348745 | not recorded |

</details>

<a id="case-151"></a>

<details><summary>C151 · PASS · tests/test&#95;exc.py::test&#95;hwe&#95;sources&#95;or&#95;and&#95;denied&#95;gate&#91;zero-control---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-HWE-SOURCES
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024338274030014873 | not recorded |
| call | passed | 0.016128543997183442 | not recorded |
| teardown | passed | 0.03012840705923736 | not recorded |

</details>

<a id="case-152"></a>

<details><summary>C152 · PASS · tests/test&#95;fast.py::test&#95;fast&#95;replay&#95;eligibility&#95;and&#95;matching&#95;factors&#91;baseline-cause5-path---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-FAST-ELIG
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02427154197357595 | not recorded |
| call | passed | 0.016332034952938557 | not recorded |
| teardown | passed | 0.030885518994182348 | not recorded |

</details>

<a id="case-153"></a>

<details><summary>C153 · PASS · tests/test&#95;fast.py::test&#95;fast&#95;replay&#95;eligibility&#95;and&#95;matching&#95;factors&#91;entrance-bit0-blocks---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-FAST-ELIG
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023655009921640158 | not recorded |
| call | passed | 0.01629623188637197 | not recorded |
| teardown | passed | 0.03280673595145345 | not recorded |

</details>

<a id="case-154"></a>

<details><summary>C154 · PASS · tests/test&#95;fast.py::test&#95;fast&#95;replay&#95;eligibility&#95;and&#95;matching&#95;factors&#91;entrance-bit2-blocks---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-FAST-ELIG
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02495139488019049 | not recorded |
| call | passed | 0.016747266054153442 | not recorded |
| teardown | passed | 0.03350867214612663 | not recorded |

</details>

<a id="case-155"></a>

<details><summary>C155 · PASS · tests/test&#95;fast.py::test&#95;fast&#95;replay&#95;eligibility&#95;and&#95;matching&#95;factors&#91;pipe-label-priority---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-FAST-ELIG
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02389323990792036 | not recorded |
| call | passed | 0.016136481892317533 | not recorded |
| teardown | passed | 0.030514393001794815 | not recorded |

</details>

<a id="case-156"></a>

<details><summary>C156 · PASS · tests/test&#95;fast.py::test&#95;fast&#95;replay&#95;eligibility&#95;and&#95;matching&#95;factors&#91;special-mode-blocks---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-FAST-ELIG
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024133865954354405 | not recorded |
| call | passed | 0.016432638047263026 | not recorded |
| teardown | passed | 0.03202675306238234 | not recorded |

</details>

<a id="case-157"></a>

<details><summary>C157 · PASS · tests/test&#95;fast.py::test&#95;fast&#95;replay&#95;eligibility&#95;and&#95;matching&#95;factors&#91;tlb-miss-bit2-blocks---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-FAST-ELIG
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02426854707300663 | not recorded |
| call | passed | 0.01637246715836227 | not recorded |
| teardown | passed | 0.03004805906675756 | not recorded |

</details>

<a id="case-158"></a>

<details><summary>C158 · PASS · tests/test&#95;fast.py::test&#95;fast&#95;replay&#95;eligibility&#95;and&#95;matching&#95;factors&#91;unalignhead-blocks---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-FAST-ELIG
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024125284980982542 | not recorded |
| call | passed | 0.01626606285572052 | not recorded |
| teardown | passed | 0.029766164952889085 | not recorded |

</details>

<a id="case-159"></a>

<details><summary>C159 · PASS · tests/test&#95;fast.py::test&#95;fast&#95;replay&#95;paths&#95;and&#95;blockers&#91;cause11-with-cause4-blocks---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-FAST-PATHS
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023727114079520106 | not recorded |
| call | passed | 0.016198890982195735 | not recorded |
| teardown | passed | 0.33534758794121444 | not recorded |

</details>

<a id="case-160"></a>

<details><summary>C160 · PASS · tests/test&#95;fast.py::test&#95;fast&#95;replay&#95;paths&#95;and&#95;blockers&#91;cause5-with-cause4-blocks---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-FAST-PATHS
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02428495604544878 | not recorded |
| call | passed | 0.016261817887425423 | not recorded |
| teardown | passed | 0.029919922817498446 | not recorded |

</details>

<a id="case-161"></a>

<details><summary>C161 · PASS · tests/test&#95;fast.py::test&#95;fast&#95;replay&#95;paths&#95;and&#95;blockers&#91;exception-blocks-cause5---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-FAST-PATHS
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023535539163276553 | not recorded |
| call | passed | 0.016279827104881406 | not recorded |
| teardown | passed | 0.031439760932698846 | not recorded |

</details>

<a id="case-162"></a>

<details><summary>C162 · PASS · tests/test&#95;fast.py::test&#95;fast&#95;replay&#95;paths&#95;and&#95;blockers&#91;path-cause11-tag---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-FAST-PATHS
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023821864975616336 | not recorded |
| call | passed | 0.016087000025436282 | not recorded |
| teardown | passed | 0.03162547014653683 | not recorded |

</details>

<a id="case-163"></a>

<details><summary>C163 · PASS · tests/test&#95;fast.py::test&#95;fast&#95;replay&#95;paths&#95;and&#95;blockers&#91;path-cause4-no-stddw-blocks---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-FAST-PATHS
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02401572000235319 | not recorded |
| call | passed | 0.016317452071234584 | not recorded |
| teardown | passed | 0.032259064028039575 | not recorded |

</details>

<a id="case-164"></a>

<details><summary>C164 · PASS · tests/test&#95;fast.py::test&#95;fast&#95;replay&#95;paths&#95;and&#95;blockers&#91;path-cause4-stddw---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-FAST-PATHS
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02401674701832235 | not recorded |
| call | passed | 0.01646030996926129 | not recorded |
| teardown | passed | 0.030702329939231277 | not recorded |

</details>

<a id="case-165"></a>

<details><summary>C165 · PASS · tests/test&#95;fast.py::test&#95;fast&#95;replay&#95;paths&#95;and&#95;blockers&#91;path-cause5---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-FAST-PATHS
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024520321981981397 | not recorded |
| call | passed | 0.016304511111229658 | not recorded |
| teardown | passed | 0.0323730728123337 | not recorded |

</details>

<a id="case-166"></a>

<details><summary>C166 · PASS · tests/test&#95;fast.py::test&#95;fast&#95;replay&#95;paths&#95;and&#95;blockers&#91;path-cause8-bank---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-FAST-PATHS
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02440548804588616 | not recorded |
| call | passed | 0.016090599121525884 | not recorded |
| teardown | passed | 0.029954771976917982 | not recorded |

</details>

<a id="case-167"></a>

<details><summary>C167 · PASS · tests/test&#95;fast.py::test&#95;fast&#95;replay&#95;paths&#95;and&#95;blockers&#91;pipe-label-priority---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-FAST-PATHS
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.025241419905796647 | not recorded |
| call | passed | 0.01634757500141859 | not recorded |
| teardown | passed | 0.03241361188702285 | not recorded |

</details>

<a id="case-168"></a>

<details><summary>C168 · PASS · tests/test&#95;fast.py::test&#95;rr&#95;bank&#95;conflict&#95;candidate&#95;and&#95;registered&#95;fields&#91;bank-conflict-low---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-RRBANK-CANDIDATE
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023948878049850464 | not recorded |
| call | passed | 0.01621065614745021 | not recorded |
| teardown | passed | 0.033150270115584135 | not recorded |

</details>

<a id="case-169"></a>

<details><summary>C169 · PASS · tests/test&#95;fast.py::test&#95;rr&#95;bank&#95;conflict&#95;candidate&#95;and&#95;registered&#95;fields&#91;candidate-high-grant0---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-RRBANK-CANDIDATE
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.04270656290464103 | not recorded |
| call | passed | 0.016230029985308647 | not recorded |
| teardown | passed | 0.03154920390807092 | not recorded |

</details>

<a id="case-170"></a>

<details><summary>C170 · PASS · tests/test&#95;fast.py::test&#95;rr&#95;bank&#95;conflict&#95;candidate&#95;and&#95;registered&#95;fields&#91;candidate-high-grant1---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-RRBANK-CANDIDATE
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024330110987648368 | not recorded |
| call | passed | 0.016355270985513926 | not recorded |
| teardown | passed | 0.03207147913053632 | not recorded |

</details>

<a id="case-171"></a>

<details><summary>C171 · PASS · tests/test&#95;fast.py::test&#95;rr&#95;bank&#95;conflict&#95;candidate&#95;and&#95;registered&#95;fields&#91;elig-ineligible---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-RRBANK-CANDIDATE
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0250153171364218 | not recorded |
| call | passed | 0.017005639150738716 | not recorded |
| teardown | passed | 0.031745217042043805 | not recorded |

</details>

<a id="case-172"></a>

<details><summary>C172 · PASS · tests/test&#95;fast.py::test&#95;rr&#95;bank&#95;conflict&#95;candidate&#95;and&#95;registered&#95;fields&#91;grant-without-candidate---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-RRBANK-CANDIDATE
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02511245314963162 | not recorded |
| call | passed | 0.016631120117381215 | not recorded |
| teardown | passed | 0.032126972917467356 | not recorded |

</details>

<a id="case-173"></a>

<details><summary>C173 · PASS · tests/test&#95;fast.py::test&#95;rr&#95;bank&#95;conflict&#95;candidate&#95;and&#95;registered&#95;fields&#91;kill-blocks---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-RRBANK-CANDIDATE
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024082405027002096 | not recorded |
| call | passed | 0.016442558960989118 | not recorded |
| teardown | passed | 0.0315951369702816 | not recorded |

</details>

<a id="case-174"></a>

<details><summary>C174 · PASS · tests/test&#95;fast.py::test&#95;rr&#95;bank&#95;conflict&#95;candidate&#95;and&#95;registered&#95;fields&#91;rr-bank-conflict-low---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-RRBANK-CANDIDATE
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02422841894440353 | not recorded |
| call | passed | 0.016251761000603437 | not recorded |
| teardown | passed | 0.03065867000259459 | not recorded |

</details>

<a id="case-175"></a>

<details><summary>C175 · PASS · tests/test&#95;fast.py::test&#95;rr&#95;bank&#95;conflict&#95;candidate&#95;and&#95;registered&#95;fields&#91;valid-low---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-RRBANK-CANDIDATE
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02427997486665845 | not recorded |
| call | passed | 0.010546280071139336 | not recorded |
| teardown | passed | 0.030445145908743143 | not recorded |

</details>

<a id="case-176"></a>

<details><summary>C176 · PASS · tests/test&#95;fixture&#95;env.py::test&#95;env&#95;fixture&#95;wraps&#95;native&#95;dut</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024809890892356634 | not recorded |
| call | passed | 0.01854108111001551 | not recorded |
| teardown | passed | 0.02265212289057672 | not recorded |

</details>

<a id="case-177"></a>

<details><summary>C177 · PASS · tests/test&#95;fixture&#95;env.py::test&#95;native&#95;dut&#95;fixture&#95;lifecycle</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01737217605113983 | not recorded |
| call | passed | 0.00023470795713365078 | not recorded |
| teardown | passed | 0.020687571028247476 | not recorded |

</details>

<a id="case-178"></a>

<details><summary>C178 · PASS · tests/test&#95;functional&#95;refinement.py::test&#95;cause3&#95;special&#95;under&#95;tm0&#95;and&#95;tlb&#95;miss</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-SPECIAL-CAUSE3
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024443012895062566 | not recorded |
| call | passed | 0.022279289085417986 | not recorded |
| teardown | passed | 0.03349160007201135 | not recorded |

</details>

<a id="case-179"></a>

<details><summary>C179 · PASS · tests/test&#95;functional&#95;refinement.py::test&#95;cause&#95;gating&#95;combo&#95;missing&#95;cases&#91;it20-exc1-mmioreplay1--&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-TROUBLEMAKER
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024391890037804842 | not recorded |
| call | passed | 0.021908564027398825 | not recorded |
| teardown | passed | 0.030736072920262814 | not recorded |

</details>

<a id="case-180"></a>

<details><summary>C180 · PASS · tests/test&#95;functional&#95;refinement.py::test&#95;cause&#95;gating&#95;combo&#95;missing&#95;cases&#91;it21-exc0-mmioreplay1--&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-TROUBLEMAKER
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024931440129876137 | not recorded |
| call | passed | 0.022849828004837036 | not recorded |
| teardown | passed | 0.03494584793224931 | not recorded |

</details>

<a id="case-181"></a>

<details><summary>C181 · PASS · tests/test&#95;functional&#95;refinement.py::test&#95;cause&#95;gating&#95;combo&#95;missing&#95;cases&#91;it21-exc1-mmioreplay0--&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-TROUBLEMAKER
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.025349898962303996 | not recorded |
| call | passed | 0.022344962926581502 | not recorded |
| teardown | passed | 0.03243693080730736 | not recorded |

</details>

<a id="case-182"></a>

<details><summary>C182 · PASS · tests/test&#95;functional&#95;refinement.py::test&#95;cause&#95;gating&#95;combo&#95;missing&#95;cases&#91;it21-exc1-mmioreplay1--&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-TROUBLEMAKER
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024775326019153 | not recorded |
| call | passed | 0.021993311122059822 | not recorded |
| teardown | passed | 0.054053250001743436 | not recorded |

</details>

<a id="case-183"></a>

<details><summary>C183 · PASS · tests/test&#95;functional&#95;refinement.py::test&#95;cause&#95;gating&#95;combo&#95;missing&#95;cases&#91;it21-trigger-noexc--&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-TROUBLEMAKER
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02540488517843187 | not recorded |
| call | passed | 0.022134756902232766 | not recorded |
| teardown | passed | 0.0320329440291971 | not recorded |

</details>

<a id="case-184"></a>

<details><summary>C184 · PASS · tests/test&#95;functional&#95;refinement.py::test&#95;fast&#95;replay&#95;exception&#95;with&#95;pipe&#95;label</summary>

- selftest: false; roles: —; scenario tags: S-FAST-PATHS
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027766680112108588 | not recorded |
| call | passed | 0.022947503020986915 | not recorded |
| teardown | passed | 0.037183997919782996 | not recorded |

</details>

<a id="case-185"></a>

<details><summary>C185 · PASS · tests/test&#95;functional&#95;refinement.py::test&#95;fast&#95;replay&#95;nuke&#95;first&#95;sources&#91;multiple--&#93;</summary>

- selftest: false; roles: —; scenario tags: S-FAST-ELIG
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.031219562981277704 | not recorded |
| call | passed | 0.022980584064498544 | not recorded |
| teardown | passed | 0.033774688141420484 | not recorded |

</details>

<a id="case-186"></a>

<details><summary>C186 · PASS · tests/test&#95;functional&#95;refinement.py::test&#95;fast&#95;replay&#95;nuke&#95;first&#95;sources&#91;pipe&#95;label--&#93;</summary>

- selftest: false; roles: —; scenario tags: S-FAST-ELIG
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02636000793427229 | not recorded |
| call | passed | 0.022691910853609443 | not recorded |
| teardown | passed | 0.03535762499086559 | not recorded |

</details>

<a id="case-187"></a>

<details><summary>C187 · PASS · tests/test&#95;functional&#95;refinement.py::test&#95;fast&#95;replay&#95;nuke&#95;first&#95;sources&#91;sta0&#95;sqidx&#95;match--&#93;</summary>

- selftest: false; roles: —; scenario tags: S-FAST-ELIG
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.025820421054959297 | not recorded |
| call | passed | 0.02261864999309182 | not recorded |
| teardown | passed | 0.033643865026533604 | not recorded |

</details>

<a id="case-188"></a>

<details><summary>C188 · PASS · tests/test&#95;functional&#95;refinement.py::test&#95;fast&#95;replay&#95;nuke&#95;first&#95;sources&#91;sta1&#95;sqidx&#95;match--&#93;</summary>

- selftest: false; roles: —; scenario tags: S-FAST-ELIG
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026217896956950426 | not recorded |
| call | passed | 0.02301284996792674 | not recorded |
| teardown | passed | 0.040727626997977495 | not recorded |

</details>

<a id="case-189"></a>

<details><summary>C189 · PASS · tests/test&#95;functional&#95;refinement.py::test&#95;fast&#95;std&#95;data&#95;write&#95;slots&#91;current1-&#93;</summary>

- selftest: false; roles: —; scenario tags: S-FAST-ELIG
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.025516683934256434 | not recorded |
| call | passed | 0.022309272084385157 | not recorded |
| teardown | passed | 0.034358999924734235 | not recorded |

</details>

<a id="case-190"></a>

<details><summary>C190 · PASS · tests/test&#95;functional&#95;refinement.py::test&#95;fast&#95;std&#95;data&#95;write&#95;slots&#91;multiple-&#93;</summary>

- selftest: false; roles: —; scenario tags: S-FAST-ELIG
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026628438849002123 | not recorded |
| call | passed | 0.02297428296878934 | not recorded |
| teardown | passed | 0.3433674480766058 | not recorded |

</details>

<a id="case-191"></a>

<details><summary>C191 · PASS · tests/test&#95;functional&#95;refinement.py::test&#95;fast&#95;std&#95;data&#95;write&#95;slots&#91;previous0-&#93;</summary>

- selftest: false; roles: —; scenario tags: S-FAST-ELIG
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02573003200814128 | not recorded |
| call | passed | 0.022301443852484226 | not recorded |
| teardown | passed | 0.03372477204538882 | not recorded |

</details>

<a id="case-192"></a>

<details><summary>C192 · PASS · tests/test&#95;functional&#95;refinement.py::test&#95;fast&#95;std&#95;data&#95;write&#95;slots&#91;previous1-&#93;</summary>

- selftest: false; roles: —; scenario tags: S-FAST-ELIG
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026896414114162326 | not recorded |
| call | passed | 0.023198559880256653 | not recorded |
| teardown | passed | 0.03772957902401686 | not recorded |

</details>

<a id="case-193"></a>

<details><summary>C193 · PASS · tests/test&#95;functional&#95;refinement.py::test&#95;forward&#95;store&#95;and&#95;mshr&#95;full&#95;and&#95;three&#95;terms</summary>

- selftest: false; roles: —; scenario tags: S-FWD-COVER-FULL, S-FWD-PARTIAL-BOUNDARY
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024569139117375016 | not recorded |
| call | passed | 0.02796247904188931 | not recorded |
| teardown | passed | 0.3367745880968869 | not recorded |

</details>

<a id="case-194"></a>

<details><summary>C194 · PASS · tests/test&#95;functional&#95;refinement.py::test&#95;hwe&#95;multiple&#95;sources&#95;simultaneously</summary>

- selftest: false; roles: —; scenario tags: S-HWE-SOURCES
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.025024161906912923 | not recorded |
| call | passed | 0.022199488012120128 | not recorded |
| teardown | passed | 0.033198805060237646 | not recorded |

</details>

<a id="case-195"></a>

<details><summary>C195 · PASS · tests/test&#95;functional&#95;refinement.py::test&#95;mem&#95;cause&#95;bits&#95;all&#95;combinations&#91;0&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-MEM-NEEDDC
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027810778003185987 | not recorded |
| call | passed | 0.02327156811952591 | not recorded |
| teardown | passed | 0.03468337608501315 | not recorded |

</details>

<a id="case-196"></a>

<details><summary>C196 · PASS · tests/test&#95;functional&#95;refinement.py::test&#95;mem&#95;cause&#95;bits&#95;all&#95;combinations&#91;1&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-MEM-NEEDDC
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02586132800206542 | not recorded |
| call | passed | 0.022550044814124703 | not recorded |
| teardown | passed | 0.034593068063259125 | not recorded |

</details>

<a id="case-197"></a>

<details><summary>C197 · PASS · tests/test&#95;functional&#95;refinement.py::test&#95;mem&#95;cause&#95;bits&#95;all&#95;combinations&#91;2&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-MEM-NEEDDC
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.025736846029758453 | not recorded |
| call | passed | 0.022457491839304566 | not recorded |
| teardown | passed | 0.03290222608484328 | not recorded |

</details>

<a id="case-198"></a>

<details><summary>C198 · PASS · tests/test&#95;functional&#95;refinement.py::test&#95;mem&#95;cause&#95;bits&#95;all&#95;combinations&#91;3&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-MEM-NEEDDC
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.025204126024618745 | not recorded |
| call | passed | 0.0223151498939842 | not recorded |
| teardown | passed | 0.06869279802776873 | not recorded |

</details>

<a id="case-199"></a>

<details><summary>C199 · PASS · tests/test&#95;functional&#95;refinement.py::test&#95;mem&#95;cause&#95;bits&#95;all&#95;combinations&#91;4&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-MEM-NEEDDC
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027704858919605613 | not recorded |
| call | passed | 0.02272783685475588 | not recorded |
| teardown | passed | 0.340059899026528 | not recorded |

</details>

<a id="case-200"></a>

<details><summary>C200 · PASS · tests/test&#95;functional&#95;refinement.py::test&#95;mem&#95;cause&#95;bits&#95;all&#95;combinations&#91;5&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-MEM-NEEDDC
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02762995194643736 | not recorded |
| call | passed | 0.0230014780536294 | not recorded |
| teardown | passed | 0.03561919811181724 | not recorded |

</details>

<a id="case-201"></a>

<details><summary>C201 · PASS · tests/test&#95;functional&#95;refinement.py::test&#95;mem&#95;cause&#95;bits&#95;all&#95;combinations&#91;6&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-MEM-NEEDDC
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027355691883713007 | not recorded |
| call | passed | 0.022997122025117278 | not recorded |
| teardown | passed | 0.03488295013085008 | not recorded |

</details>

<a id="case-202"></a>

<details><summary>C202 · PASS · tests/test&#95;functional&#95;refinement.py::test&#95;mem&#95;cause&#95;bits&#95;all&#95;combinations&#91;7&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-MEM-NEEDDC
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02629934996366501 | not recorded |
| call | passed | 0.022850240813568234 | not recorded |
| teardown | passed | 0.03556367405690253 | not recorded |

</details>

<a id="case-203"></a>

<details><summary>C203 · PASS · tests/test&#95;functional&#95;refinement.py::test&#95;nuke&#95;age&#95;boundary&#95;classes&#91;same&#95;idx&#95;same&#95;former----&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-NUKE-AGE
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02553325705230236 | not recorded |
| call | passed | 0.02427408006042242 | not recorded |
| teardown | passed | 0.03672893112525344 | not recorded |

</details>

<a id="case-204"></a>

<details><summary>C204 · PASS · tests/test&#95;functional&#95;refinement.py::test&#95;nuke&#95;age&#95;boundary&#95;classes&#91;wrap&#95;value&#95;boundary&#95;not&#95;older----&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-NUKE-AGE
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.025331735843792558 | not recorded |
| call | passed | 0.02245463291183114 | not recorded |
| teardown | passed | 0.03407057700678706 | not recorded |

</details>

<a id="case-205"></a>

<details><summary>C205 · PASS · tests/test&#95;functional&#95;refinement.py::test&#95;nuke&#95;age&#95;boundary&#95;classes&#91;wrap&#95;value&#95;boundary&#95;older----&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-NUKE-AGE
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026261958060786128 | not recorded |
| call | passed | 0.022720507811754942 | not recorded |
| teardown | passed | 0.03321758098900318 | not recorded |

</details>

<a id="case-206"></a>

<details><summary>C206 · PASS · tests/test&#95;functional&#95;refinement.py::test&#95;nuke&#95;both&#95;sta&#95;requests&#95;match&#95;effective</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-NUKE-MATCH
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026756237959489226 | not recorded |
| call | passed | 0.022692971164360642 | not recorded |
| teardown | passed | 0.033813378075137734 | not recorded |

</details>

<a id="case-207"></a>

<details><summary>C207 · PASS · tests/test&#95;functional&#95;refinement.py::test&#95;payload&#95;kill&#95;writes&#95;identical&#95;payload&#95;and&#95;suppresses&#95;valid</summary>

- selftest: false; roles: —; scenario tags: S-PAYLOAD-KILL-WRITE
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023976157885044813 | not recorded |
| call | passed | 0.02768334001302719 | not recorded |
| teardown | passed | 0.03233463689684868 | not recorded |

</details>

<a id="case-208"></a>

<details><summary>C208 · UNCERTAIN · tests/test&#95;functional&#95;refinement.py::test&#95;pmp&#95;instr&#95;hlvx&#95;hit&#95;conflict&#95;observation</summary>

- selftest: false; roles: —; scenario tags: S-AF-PMP-HLVX
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02431779494509101 | not recorded |
| call | passed | 0.022324755089357495 | not recorded |
| teardown | passed | 0.03259242489002645 | not recorded |

**setup uncertainty:** reason: S-AF-PMP-HLVX summary omits the HLVX term while RTL/Scala include it; observed value recorded without judging either side; reference: ut&#95;project/docs/spec/verification/LoadUnitS2.md&#35;4

**call uncertainty:** reason: S-AF-PMP-HLVX summary omits the HLVX term while RTL/Scala include it; observed value recorded without judging either side; reference: ut&#95;project/docs/spec/verification/LoadUnitS2.md&#35;4

**teardown uncertainty:** reason: S-AF-PMP-HLVX summary omits the HLVX term while RTL/Scala include it; observed value recorded without judging either side; reference: ut&#95;project/docs/spec/verification/LoadUnitS2.md&#35;4

</details>

<a id="case-209"></a>

<details><summary>C209 · PASS · tests/test&#95;functional&#95;refinement.py::test&#95;pmp&#95;instr&#95;nonhlvx&#95;and&#95;hlvx&#95;miss&#95;do&#95;not&#95;set&#95;af&#91;instr-hlvx-miss---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-AF-PMP-LD, S-AF-SOURCES
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024611656786873937 | not recorded |
| call | passed | 0.022428581025451422 | not recorded |
| teardown | passed | 0.03355499100871384 | not recorded |

</details>

<a id="case-210"></a>

<details><summary>C210 · PASS · tests/test&#95;functional&#95;refinement.py::test&#95;pmp&#95;instr&#95;nonhlvx&#95;and&#95;hlvx&#95;miss&#95;do&#95;not&#95;set&#95;af&#91;instr-nonhlvx-hit---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-AF-PMP-LD, S-AF-SOURCES
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.025732961017638445 | not recorded |
| call | passed | 0.022942105075344443 | not recorded |
| teardown | passed | 0.03513775998726487 | not recorded |

</details>

<a id="case-211"></a>

<details><summary>C211 · PASS · tests/test&#95;functional&#95;refinement.py::test&#95;pmp&#95;instr&#95;nonhlvx&#95;and&#95;hlvx&#95;miss&#95;do&#95;not&#95;set&#95;af&#91;instr-nonhlvx-miss---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-AF-PMP-LD, S-AF-SOURCES
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02583895600400865 | not recorded |
| call | passed | 0.022941865026950836 | not recorded |
| teardown | passed | 0.03266776097007096 | not recorded |

</details>

<a id="case-212"></a>

<details><summary>C212 · PASS · tests/test&#95;functional&#95;refinement.py::test&#95;query&#95;blocked&#95;multiple&#95;and&#95;data&#95;source&#95;multiple</summary>

- selftest: false; roles: —; scenario tags: S-QUERY-REQ
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02585180406458676 | not recorded |
| call | passed | 0.032591380877420306 | not recorded |
| teardown | passed | 0.03504109289497137 | not recorded |

</details>

<a id="case-213"></a>

<details><summary>C213 · PASS · tests/test&#95;functional&#95;refinement.py::test&#95;query&#95;both&#95;nack&#95;sets&#95;cause9&#95;and&#95;cause10</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-NACK-9-10, S-QUERY-NACK
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02548998105339706 | not recorded |
| call | passed | 0.022409167140722275 | not recorded |
| teardown | passed | 0.035891581093892455 | not recorded |

</details>

<a id="case-214"></a>

<details><summary>C214 · PASS · tests/test&#95;functional&#95;refinement.py::test&#95;reset&#95;payload&#95;zero&#95;observation</summary>

- selftest: false; roles: —; scenario tags: S-PAYLOAD-HOLD-IDLE, S-RESET-ASYNC-CLEAR
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024736158084124327 | not recorded |
| call | passed | 0.04497881606221199 | not recorded |
| teardown | passed | 0.03429928910918534 | not recorded |

</details>

<a id="case-215"></a>

<details><summary>C215 · PASS · tests/test&#95;functional&#95;refinement.py::test&#95;reset&#95;release&#95;first&#95;valid&#95;transaction</summary>

- selftest: false; roles: —; scenario tags: S-RESET-ASYNC-CLEAR
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02466215705499053 | not recorded |
| call | passed | 0.02749444986693561 | not recorded |
| teardown | passed | 0.031196442898362875 | not recorded |

</details>

<a id="case-216"></a>

<details><summary>C216 · PASS · tests/test&#95;functional&#95;refinement.py::test&#95;status&#95;replay&#95;flag&#95;combinations&#91;flags3&#93;</summary>

- selftest: false; roles: —; scenario tags: S-STATUS-FIELDS
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02677477989345789 | not recorded |
| call | passed | 0.024657679023221135 | not recorded |
| teardown | passed | 0.03959200601093471 | not recorded |

</details>

<a id="case-217"></a>

<details><summary>C217 · PASS · tests/test&#95;functional&#95;refinement.py::test&#95;status&#95;replay&#95;flag&#95;combinations&#91;flags5&#93;</summary>

- selftest: false; roles: —; scenario tags: S-STATUS-FIELDS
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02833452494814992 | not recorded |
| call | passed | 0.02269766083918512 | not recorded |
| teardown | passed | 0.03611189289949834 | not recorded |

</details>

<a id="case-218"></a>

<details><summary>C218 · PASS · tests/test&#95;functional&#95;refinement.py::test&#95;store&#95;cause&#95;bits&#95;all&#95;combinations&#91;0&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-STORE-PATHS, S-CAUSE-STORE-UNCACHE0
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02432873100042343 | not recorded |
| call | passed | 0.022077766014263034 | not recorded |
| teardown | passed | 0.030927074141800404 | not recorded |

</details>

<a id="case-219"></a>

<details><summary>C219 · PASS · tests/test&#95;functional&#95;refinement.py::test&#95;store&#95;cause&#95;bits&#95;all&#95;combinations&#91;10&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-STORE-PATHS, S-CAUSE-STORE-UNCACHE0
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02513738302513957 | not recorded |
| call | passed | 0.022402304923161864 | not recorded |
| teardown | passed | 0.03151593101210892 | not recorded |

</details>

<a id="case-220"></a>

<details><summary>C220 · PASS · tests/test&#95;functional&#95;refinement.py::test&#95;store&#95;cause&#95;bits&#95;all&#95;combinations&#91;11&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-STORE-PATHS, S-CAUSE-STORE-UNCACHE0
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.025172110181301832 | not recorded |
| call | passed | 0.022334074834361672 | not recorded |
| teardown | passed | 0.033636684995144606 | not recorded |

</details>

<a id="case-221"></a>

<details><summary>C221 · PASS · tests/test&#95;functional&#95;refinement.py::test&#95;store&#95;cause&#95;bits&#95;all&#95;combinations&#91;12&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-STORE-PATHS, S-CAUSE-STORE-UNCACHE0
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03213153104297817 | not recorded |
| call | passed | 0.030311058973893523 | not recorded |
| teardown | passed | 0.043049182975664735 | not recorded |

</details>

<a id="case-222"></a>

<details><summary>C222 · PASS · tests/test&#95;functional&#95;refinement.py::test&#95;store&#95;cause&#95;bits&#95;all&#95;combinations&#91;13&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-STORE-PATHS, S-CAUSE-STORE-UNCACHE0
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.029617747059091926 | not recorded |
| call | passed | 0.02284283796325326 | not recorded |
| teardown | passed | 0.03558624512515962 | not recorded |

</details>

<a id="case-223"></a>

<details><summary>C223 · PASS · tests/test&#95;functional&#95;refinement.py::test&#95;store&#95;cause&#95;bits&#95;all&#95;combinations&#91;14&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-STORE-PATHS, S-CAUSE-STORE-UNCACHE0
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026432192884385586 | not recorded |
| call | passed | 0.02271353406831622 | not recorded |
| teardown | passed | 0.03433249704539776 | not recorded |

</details>

<a id="case-224"></a>

<details><summary>C224 · PASS · tests/test&#95;functional&#95;refinement.py::test&#95;store&#95;cause&#95;bits&#95;all&#95;combinations&#91;15&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-STORE-PATHS, S-CAUSE-STORE-UNCACHE0
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.025649346876889467 | not recorded |
| call | passed | 0.022429540986195207 | not recorded |
| teardown | passed | 0.036281744949519634 | not recorded |

</details>

<a id="case-225"></a>

<details><summary>C225 · PASS · tests/test&#95;functional&#95;refinement.py::test&#95;store&#95;cause&#95;bits&#95;all&#95;combinations&#91;1&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-STORE-PATHS, S-CAUSE-STORE-UNCACHE0
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02438482199795544 | not recorded |
| call | passed | 0.022374792024493217 | not recorded |
| teardown | passed | 0.033135744044557214 | not recorded |

</details>

<a id="case-226"></a>

<details><summary>C226 · PASS · tests/test&#95;functional&#95;refinement.py::test&#95;store&#95;cause&#95;bits&#95;all&#95;combinations&#91;2&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-STORE-PATHS, S-CAUSE-STORE-UNCACHE0
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024326340993866324 | not recorded |
| call | passed | 0.022261247038841248 | not recorded |
| teardown | passed | 0.030908480985090137 | not recorded |

</details>

<a id="case-227"></a>

<details><summary>C227 · PASS · tests/test&#95;functional&#95;refinement.py::test&#95;store&#95;cause&#95;bits&#95;all&#95;combinations&#91;3&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-STORE-PATHS, S-CAUSE-STORE-UNCACHE0
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0241481710691005 | not recorded |
| call | passed | 0.02324511599726975 | not recorded |
| teardown | passed | 0.034486375050619245 | not recorded |

</details>

<a id="case-228"></a>

<details><summary>C228 · PASS · tests/test&#95;functional&#95;refinement.py::test&#95;store&#95;cause&#95;bits&#95;all&#95;combinations&#91;4&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-STORE-PATHS, S-CAUSE-STORE-UNCACHE0
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02475636312738061 | not recorded |
| call | passed | 0.02233877405524254 | not recorded |
| teardown | passed | 0.33519175299443305 | not recorded |

</details>

<a id="case-229"></a>

<details><summary>C229 · PASS · tests/test&#95;functional&#95;refinement.py::test&#95;store&#95;cause&#95;bits&#95;all&#95;combinations&#91;5&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-STORE-PATHS, S-CAUSE-STORE-UNCACHE0
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.025411381851881742 | not recorded |
| call | passed | 0.022279697936028242 | not recorded |
| teardown | passed | 0.03447887720540166 | not recorded |

</details>

<a id="case-230"></a>

<details><summary>C230 · PASS · tests/test&#95;functional&#95;refinement.py::test&#95;store&#95;cause&#95;bits&#95;all&#95;combinations&#91;6&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-STORE-PATHS, S-CAUSE-STORE-UNCACHE0
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.025492826011031866 | not recorded |
| call | passed | 0.022443652851507068 | not recorded |
| teardown | passed | 0.03232611296698451 | not recorded |

</details>

<a id="case-231"></a>

<details><summary>C231 · PASS · tests/test&#95;functional&#95;refinement.py::test&#95;store&#95;cause&#95;bits&#95;all&#95;combinations&#91;7&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-STORE-PATHS, S-CAUSE-STORE-UNCACHE0
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024479480925947428 | not recorded |
| call | passed | 0.022250785026699305 | not recorded |
| teardown | passed | 0.03335628495551646 | not recorded |

</details>

<a id="case-232"></a>

<details><summary>C232 · PASS · tests/test&#95;functional&#95;refinement.py::test&#95;store&#95;cause&#95;bits&#95;all&#95;combinations&#91;8&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-STORE-PATHS, S-CAUSE-STORE-UNCACHE0
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.025194816989824176 | not recorded |
| call | passed | 0.022596360882744193 | not recorded |
| teardown | passed | 0.03245123405940831 | not recorded |

</details>

<a id="case-233"></a>

<details><summary>C233 · PASS · tests/test&#95;functional&#95;refinement.py::test&#95;store&#95;cause&#95;bits&#95;all&#95;combinations&#91;9&#93;</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-STORE-PATHS, S-CAUSE-STORE-UNCACHE0
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024169963086023927 | not recorded |
| call | passed | 0.02219086792320013 | not recorded |
| teardown | passed | 0.03578594699501991 | not recorded |

</details>

<a id="case-234"></a>

<details><summary>C234 · PASS · tests/test&#95;functional&#95;refinement.py::test&#95;train&#95;meta&#95;source&#95;values&#91;1&#93;</summary>

- selftest: false; roles: —; scenario tags: S-TRAIN-BITS
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.025894109858199954 | not recorded |
| call | passed | 0.022643597098067403 | not recorded |
| teardown | passed | 0.03294970002025366 | not recorded |

</details>

<a id="case-235"></a>

<details><summary>C235 · PASS · tests/test&#95;functional&#95;refinement.py::test&#95;train&#95;meta&#95;source&#95;values&#91;2&#93;</summary>

- selftest: false; roles: —; scenario tags: S-TRAIN-BITS
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.025652192067354918 | not recorded |
| call | passed | 0.023367420071735978 | not recorded |
| teardown | passed | 0.06697132205590606 | not recorded |

</details>

<a id="case-236"></a>

<details><summary>C236 · PASS · tests/test&#95;functional&#95;refinement.py::test&#95;train&#95;meta&#95;source&#95;values&#91;4&#93;</summary>

- selftest: false; roles: —; scenario tags: S-TRAIN-BITS
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.028030670015141368 | not recorded |
| call | passed | 0.02278159698471427 | not recorded |
| teardown | passed | 0.03495239187031984 | not recorded |

</details>

<a id="case-237"></a>

<details><summary>C237 · PASS · tests/test&#95;functional&#95;refinement.py::test&#95;train&#95;meta&#95;source&#95;values&#91;6&#93;</summary>

- selftest: false; roles: —; scenario tags: S-TRAIN-BITS
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02583169285207987 | not recorded |
| call | passed | 0.024096776032820344 | not recorded |
| teardown | passed | 0.034615088952705264 | not recorded |

</details>

<a id="case-238"></a>

<details><summary>C238 · PASS · tests/test&#95;functional&#95;refinement.py::test&#95;train&#95;meta&#95;source&#95;values&#91;7&#93;</summary>

- selftest: false; roles: —; scenario tags: S-TRAIN-BITS
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02617795509286225 | not recorded |
| call | passed | 0.02330894721671939 | not recorded |
| teardown | passed | 0.03599484986625612 | not recorded |

</details>

<a id="case-239"></a>

<details><summary>C239 · PASS · tests/test&#95;functional&#95;refinement.py::test&#95;zero&#95;payload&#95;fields&#95;and&#95;reset&#95;payload&#95;observation</summary>

- selftest: false; roles: —; scenario tags: S-PAYLOAD-PASS-THROUGH, S-RESET-ASYNC-CLEAR
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024621831020340323 | not recorded |
| call | passed | 0.045001809019595385 | not recorded |
| teardown | passed | 0.032154224114492536 | not recorded |

</details>

<a id="case-240"></a>

<details><summary>C240 · PASS · tests/test&#95;fwd.py::test&#95;fwd&#95;cover&#95;full&#95;classification&#91;mask-zero--------&#93;</summary>

- selftest: false; roles: —; scenario tags: S-FWD-COVER-FULL
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03059537406079471 | not recorded |
| call | passed | 0.01797851314768195 | not recorded |
| teardown | passed | 0.034921924117952585 | not recorded |

</details>

<a id="case-241"></a>

<details><summary>C241 · PASS · tests/test&#95;fwd.py::test&#95;fwd&#95;cover&#95;full&#95;classification&#91;mshr-full--------&#93;</summary>

- selftest: false; roles: —; scenario tags: S-FWD-COVER-FULL
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026186436880379915 | not recorded |
| call | passed | 0.017360921949148178 | not recorded |
| teardown | passed | 0.03365845698863268 | not recorded |

</details>

<a id="case-242"></a>

<details><summary>C242 · PASS · tests/test&#95;fwd.py::test&#95;fwd&#95;cover&#95;full&#95;classification&#91;sq-full--------&#93;</summary>

- selftest: false; roles: —; scenario tags: S-FWD-COVER-FULL
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.025985438842326403 | not recorded |
| call | passed | 0.01745658996514976 | not recorded |
| teardown | passed | 0.033790688030421734 | not recorded |

</details>

<a id="case-243"></a>

<details><summary>C243 · PASS · tests/test&#95;fwd.py::test&#95;fwd&#95;cover&#95;full&#95;classification&#91;store-and-mshr-not-union--------&#93;</summary>

- selftest: false; roles: —; scenario tags: S-FWD-COVER-FULL
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026166539872065187 | not recorded |
| call | passed | 0.01750326412729919 | not recorded |
| teardown | passed | 0.3449282390065491 | not recorded |

</details>

<a id="case-244"></a>

<details><summary>C244 · PASS · tests/test&#95;fwd.py::test&#95;fwd&#95;cover&#95;full&#95;classification&#91;store-union-full--------&#93;</summary>

- selftest: false; roles: —; scenario tags: S-FWD-COVER-FULL
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0262943129055202 | not recorded |
| call | passed | 0.017807528842240572 | not recorded |
| teardown | passed | 0.036323109874501824 | not recorded |

</details>

<a id="case-245"></a>

<details><summary>C245 · PASS · tests/test&#95;fwd.py::test&#95;fwd&#95;cover&#95;full&#95;classification&#91;tld-valid--------&#93;</summary>

- selftest: false; roles: —; scenario tags: S-FWD-COVER-FULL
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02685197489336133 | not recorded |
| call | passed | 0.017385219922289252 | not recorded |
| teardown | passed | 0.036089705070480704 | not recorded |

</details>

<a id="case-246"></a>

<details><summary>C246 · PASS · tests/test&#95;fwd.py::test&#95;fwd&#95;cover&#95;full&#95;classification&#91;uncovered--------&#93;</summary>

- selftest: false; roles: —; scenario tags: S-FWD-COVER-FULL
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02871775906533003 | not recorded |
| call | passed | 0.01773525821045041 | not recorded |
| teardown | passed | 0.03433447307907045 | not recorded |

</details>

<a id="case-247"></a>

<details><summary>C247 · PASS · tests/test&#95;fwd.py::test&#95;fwd&#95;partial&#95;byte&#95;boundary&#91;full16-mask-uncovered-------&#93;</summary>

- selftest: false; roles: —; scenario tags: S-FWD-PARTIAL-BOUNDARY
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027603001799434423 | not recorded |
| call | passed | 0.017392774811014533 | not recorded |
| teardown | passed | 0.03348129987716675 | not recorded |

</details>

<a id="case-248"></a>

<details><summary>C248 · PASS · tests/test&#95;fwd.py::test&#95;fwd&#95;partial&#95;byte&#95;boundary&#91;mshr-partial-------&#93;</summary>

- selftest: false; roles: —; scenario tags: S-FWD-PARTIAL-BOUNDARY
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027255608001723886 | not recorded |
| call | passed | 0.01739407004788518 | not recorded |
| teardown | passed | 0.03385733999311924 | not recorded |

</details>

<a id="case-249"></a>

<details><summary>C249 · PASS · tests/test&#95;fwd.py::test&#95;fwd&#95;partial&#95;byte&#95;boundary&#91;single-byte-covered-------&#93;</summary>

- selftest: false; roles: —; scenario tags: S-FWD-PARTIAL-BOUNDARY
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027368254028260708 | not recorded |
| call | passed | 0.018129252130165696 | not recorded |
| teardown | passed | 0.03548594005405903 | not recorded |

</details>

<a id="case-250"></a>

<details><summary>C250 · PASS · tests/test&#95;fwd.py::test&#95;fwd&#95;partial&#95;byte&#95;boundary&#91;single-byte-uncovered-------&#93;</summary>

- selftest: false; roles: —; scenario tags: S-FWD-PARTIAL-BOUNDARY
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.025721192127093673 | not recorded |
| call | passed | 0.01768779498524964 | not recorded |
| teardown | passed | 0.034446378936991096 | not recorded |

</details>

<a id="case-251"></a>

<details><summary>C251 · PASS · tests/test&#95;fwd.py::test&#95;fwd&#95;partial&#95;byte&#95;boundary&#91;sq-missing-byte3-------&#93;</summary>

- selftest: false; roles: —; scenario tags: S-FWD-PARTIAL-BOUNDARY
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.030272039119154215 | not recorded |
| call | passed | 0.017939517041668296 | not recorded |
| teardown | passed | 0.037674660095945 | not recorded |

</details>

<a id="case-252"></a>

<details><summary>C252 · PASS · tests/test&#95;fwd.py::test&#95;fwd&#95;partial&#95;byte&#95;boundary&#91;tld-valid-alone-------&#93;</summary>

- selftest: false; roles: —; scenario tags: S-FWD-PARTIAL-BOUNDARY
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0257603011559695 | not recorded |
| call | passed | 0.017432647990062833 | not recorded |
| teardown | passed | 0.033143830951303244 | not recorded |

</details>

<a id="case-253"></a>

<details><summary>C253 · PASS · tests/test&#95;fwd.py::test&#95;fwd&#95;partial&#95;byte&#95;boundary&#91;union-covers-byte3-------&#93;</summary>

- selftest: false; roles: —; scenario tags: S-FWD-PARTIAL-BOUNDARY
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02783816307783127 | not recorded |
| call | passed | 0.018072472885251045 | not recorded |
| teardown | passed | 0.03484957502223551 | not recorded |

</details>

<a id="case-254"></a>

<details><summary>C254 · PASS · tests/test&#95;fwd.py::test&#95;fwd&#95;partial&#95;byte&#95;boundary&#91;zero-mask-------&#93;</summary>

- selftest: false; roles: —; scenario tags: S-FWD-PARTIAL-BOUNDARY
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02572098793461919 | not recorded |
| call | passed | 0.017310220981016755 | not recorded |
| teardown | passed | 0.03370669693686068 | not recorded |

</details>

<a id="case-255"></a>

<details><summary>C255 · PASS · tests/test&#95;fwd.py::test&#95;fwd&#95;sq&#95;data&#95;invalid&#95;gate&#95;and&#95;idx&#95;passthrough&#91;sq0-dinv0&#93;</summary>

- selftest: false; roles: —; scenario tags: S-FWD-SQINVALID
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02830320899374783 | not recorded |
| call | passed | 0.01829216000624001 | not recorded |
| teardown | passed | 0.03603748488239944 | not recorded |

</details>

<a id="case-256"></a>

<details><summary>C256 · PASS · tests/test&#95;fwd.py::test&#95;fwd&#95;sq&#95;data&#95;invalid&#95;gate&#95;and&#95;idx&#95;passthrough&#91;sq0-dinv1&#93;</summary>

- selftest: false; roles: —; scenario tags: S-FWD-SQINVALID
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02795171900652349 | not recorded |
| call | passed | 0.04989015590399504 | not recorded |
| teardown | passed | 0.0383885798510164 | not recorded |

</details>

<a id="case-257"></a>

<details><summary>C257 · PASS · tests/test&#95;fwd.py::test&#95;fwd&#95;sq&#95;data&#95;invalid&#95;gate&#95;and&#95;idx&#95;passthrough&#91;sq1-dinv0&#93;</summary>

- selftest: false; roles: —; scenario tags: S-FWD-SQINVALID
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.025565849849954247 | not recorded |
| call | passed | 0.017330131959170103 | not recorded |
| teardown | passed | 0.03361486201174557 | not recorded |

</details>

<a id="case-258"></a>

<details><summary>C258 · PASS · tests/test&#95;fwd.py::test&#95;fwd&#95;sq&#95;data&#95;invalid&#95;gate&#95;and&#95;idx&#95;passthrough&#91;sq1-dinv1&#93;</summary>

- selftest: false; roles: —; scenario tags: S-FWD-SQINVALID
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.028782342094928026 | not recorded |
| call | passed | 0.017714276909828186 | not recorded |
| teardown | passed | 0.033983519999310374 | not recorded |

</details>

<a id="case-259"></a>

<details><summary>C259 · PASS · tests/test&#95;misc.py::test&#95;misc&#95;dcache&#95;kill&#95;or&#95;sources&#95;and&#95;zero&#95;control&#91;exc13-pipe&#95;updates5-channel&#95;updates5-1&#93;</summary>

- selftest: false; roles: —; scenario tags: S-MISC-DCACHEKILL
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0276181239169091 | not recorded |
| call | passed | 0.017162094125524163 | not recorded |
| teardown | passed | 0.03457997809164226 | not recorded |

</details>

<a id="case-260"></a>

<details><summary>C260 · PASS · tests/test&#95;misc.py::test&#95;misc&#95;dcache&#95;kill&#95;or&#95;sources&#95;and&#95;zero&#95;control&#91;exc15-pipe&#95;updates6-channel&#95;updates6-1&#93;</summary>

- selftest: false; roles: —; scenario tags: S-MISC-DCACHEKILL
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027505717938765883 | not recorded |
| call | passed | 0.016694393008947372 | not recorded |
| teardown | passed | 0.0337201280053705 | not recorded |

</details>

<a id="case-261"></a>

<details><summary>C261 · PASS · tests/test&#95;misc.py::test&#95;misc&#95;dcache&#95;kill&#95;or&#95;sources&#95;and&#95;zero&#95;control&#91;exc19-pipe&#95;updates7-channel&#95;updates7-1&#93;</summary>

- selftest: false; roles: —; scenario tags: S-MISC-DCACHEKILL
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.025992398848757148 | not recorded |
| call | passed | 0.01681057596579194 | not recorded |
| teardown | passed | 0.03378850105218589 | not recorded |

</details>

<a id="case-262"></a>

<details><summary>C262 · PASS · tests/test&#95;misc.py::test&#95;misc&#95;dcache&#95;kill&#95;or&#95;sources&#95;and&#95;zero&#95;control&#91;exc21-pipe&#95;updates8-channel&#95;updates8-1&#93;</summary>

- selftest: false; roles: —; scenario tags: S-MISC-DCACHEKILL
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027254151878878474 | not recorded |
| call | passed | 0.016808687010779977 | not recorded |
| teardown | passed | 0.036736530950292945 | not recorded |

</details>

<a id="case-263"></a>

<details><summary>C263 · PASS · tests/test&#95;misc.py::test&#95;misc&#95;dcache&#95;kill&#95;or&#95;sources&#95;and&#95;zero&#95;control&#91;exc23-pipe&#95;updates9-channel&#95;updates9-1&#93;</summary>

- selftest: false; roles: —; scenario tags: S-MISC-DCACHEKILL
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027496166992932558 | not recorded |
| call | passed | 0.017295596888288856 | not recorded |
| teardown | passed | 0.035515911877155304 | not recorded |

</details>

<a id="case-264"></a>

<details><summary>C264 · PASS · tests/test&#95;misc.py::test&#95;misc&#95;dcache&#95;kill&#95;or&#95;sources&#95;and&#95;zero&#95;control&#91;exc3-pipe&#95;updates2-channel&#95;updates2-1&#93;</summary>

- selftest: false; roles: —; scenario tags: S-MISC-DCACHEKILL
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.028144681127741933 | not recorded |
| call | passed | 0.016902255127206445 | not recorded |
| teardown | passed | 0.03461650898680091 | not recorded |

</details>

<a id="case-265"></a>

<details><summary>C265 · PASS · tests/test&#95;misc.py::test&#95;misc&#95;dcache&#95;kill&#95;or&#95;sources&#95;and&#95;zero&#95;control&#91;exc6-pipe&#95;updates3-channel&#95;updates3-1&#93;</summary>

- selftest: false; roles: —; scenario tags: S-MISC-DCACHEKILL
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02609558799304068 | not recorded |
| call | passed | 0.016946059884503484 | not recorded |
| teardown | passed | 0.03386147087439895 | not recorded |

</details>

<a id="case-266"></a>

<details><summary>C266 · PASS · tests/test&#95;misc.py::test&#95;misc&#95;dcache&#95;kill&#95;or&#95;sources&#95;and&#95;zero&#95;control&#91;exc7-pipe&#95;updates4-channel&#95;updates4-1&#93;</summary>

- selftest: false; roles: —; scenario tags: S-MISC-DCACHEKILL
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027073929086327553 | not recorded |
| call | passed | 0.016587094869464636 | not recorded |
| teardown | passed | 0.03380801901221275 | not recorded |

</details>

<a id="case-267"></a>

<details><summary>C267 · PASS · tests/test&#95;misc.py::test&#95;misc&#95;dcache&#95;kill&#95;or&#95;sources&#95;and&#95;zero&#95;control&#91;is-uncache-pipe&#95;updates13-channel&#95;updates13-1&#93;</summary>

- selftest: false; roles: —; scenario tags: S-MISC-DCACHEKILL
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02618666412308812 | not recorded |
| call | passed | 0.016601939918473363 | not recorded |
| teardown | passed | 0.03364434186369181 | not recorded |

</details>

<a id="case-268"></a>

<details><summary>C268 · PASS · tests/test&#95;misc.py::test&#95;misc&#95;dcache&#95;kill&#95;or&#95;sources&#95;and&#95;zero&#95;control&#91;kill-redirect-pipe&#95;updates1-channel&#95;updates1-1&#93;</summary>

- selftest: false; roles: —; scenario tags: S-MISC-DCACHEKILL
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02704422501847148 | not recorded |
| call | passed | 0.017307111993432045 | not recorded |
| teardown | passed | 0.03603258798830211 | not recorded |

</details>

<a id="case-269"></a>

<details><summary>C269 · PASS · tests/test&#95;misc.py::test&#95;misc&#95;dcache&#95;kill&#95;or&#95;sources&#95;and&#95;zero&#95;control&#91;recomputed-af-pipe&#95;updates10-channel&#95;updates10-1&#93;</summary>

- selftest: false; roles: —; scenario tags: S-MISC-DCACHEKILL
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.028328598011285067 | not recorded |
| call | passed | 0.017223551170900464 | not recorded |
| teardown | passed | 0.035207889042794704 | not recorded |

</details>

<a id="case-270"></a>

<details><summary>C270 · PASS · tests/test&#95;misc.py::test&#95;misc&#95;dcache&#95;kill&#95;or&#95;sources&#95;and&#95;zero&#95;control&#91;recomputed-am-pipe&#95;updates11-channel&#95;updates11-1&#93;</summary>

- selftest: false; roles: —; scenario tags: S-MISC-DCACHEKILL
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026573481038212776 | not recorded |
| call | passed | 0.017000152030959725 | not recorded |
| teardown | passed | 0.03449623100459576 | not recorded |

</details>

<a id="case-271"></a>

<details><summary>C271 · PASS · tests/test&#95;misc.py::test&#95;misc&#95;dcache&#95;kill&#95;or&#95;sources&#95;and&#95;zero&#95;control&#91;recomputed-hwe-pipe&#95;updates12-channel&#95;updates12-1&#93;</summary>

- selftest: false; roles: —; scenario tags: S-MISC-DCACHEKILL
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027782568940892816 | not recorded |
| call | passed | 0.017339023062959313 | not recorded |
| teardown | passed | 0.035993514116853476 | not recorded |

</details>

<a id="case-272"></a>

<details><summary>C272 · PASS · tests/test&#95;misc.py::test&#95;misc&#95;dcache&#95;kill&#95;or&#95;sources&#95;and&#95;zero&#95;control&#91;special-mode-replay-pipe&#95;updates15-channel&#95;updates15-1&#93;</summary>

- selftest: false; roles: —; scenario tags: S-MISC-DCACHEKILL
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02564070001244545 | not recorded |
| call | passed | 0.016670390032231808 | not recorded |
| teardown | passed | 0.3413532378617674 | not recorded |

</details>

<a id="case-273"></a>

<details><summary>C273 · PASS · tests/test&#95;misc.py::test&#95;misc&#95;dcache&#95;kill&#95;or&#95;sources&#95;and&#95;zero&#95;control&#91;uncache-replay-pipe&#95;updates14-channel&#95;updates14-1&#93;</summary>

- selftest: false; roles: —; scenario tags: S-MISC-DCACHEKILL
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02721740514971316 | not recorded |
| call | passed | 0.016753277042880654 | not recorded |
| teardown | passed | 0.03341061994433403 | not recorded |

</details>

<a id="case-274"></a>

<details><summary>C274 · PASS · tests/test&#95;misc.py::test&#95;misc&#95;dcache&#95;kill&#95;or&#95;sources&#95;and&#95;zero&#95;control&#91;zero-control-pipe&#95;updates0-channel&#95;updates0-0&#93;</summary>

- selftest: false; roles: —; scenario tags: S-MISC-DCACHEKILL
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.030607995111495256 | not recorded |
| call | passed | 0.017195711145177484 | not recorded |
| teardown | passed | 0.034838704857975245 | not recorded |

</details>

<a id="case-275"></a>

<details><summary>C275 · PASS · tests/test&#95;misc.py::test&#95;misc&#95;unalign&#95;tail&#95;comb&#95;truth&#95;table&#91;valid0-ent0&#93;</summary>

- selftest: false; roles: —; scenario tags: S-MISC-UNALIGN-TAIL
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.028569313930347562 | not recorded |
| call | passed | 0.010893969098106027 | not recorded |
| teardown | passed | 0.03713266202248633 | not recorded |

</details>

<a id="case-276"></a>

<details><summary>C276 · PASS · tests/test&#95;misc.py::test&#95;misc&#95;unalign&#95;tail&#95;comb&#95;truth&#95;table&#91;valid0-ent1&#93;</summary>

- selftest: false; roles: —; scenario tags: S-MISC-UNALIGN-TAIL
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02735063899308443 | not recorded |
| call | passed | 0.01076643611304462 | not recorded |
| teardown | passed | 0.03623001114465296 | not recorded |

</details>

<a id="case-277"></a>

<details><summary>C277 · PASS · tests/test&#95;misc.py::test&#95;misc&#95;unalign&#95;tail&#95;comb&#95;truth&#95;table&#91;valid1-ent0&#93;</summary>

- selftest: false; roles: —; scenario tags: S-MISC-UNALIGN-TAIL
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02858103602193296 | not recorded |
| call | passed | 0.017845398979261518 | not recorded |
| teardown | passed | 0.04801486595533788 | not recorded |

</details>

<a id="case-278"></a>

<details><summary>C278 · PASS · tests/test&#95;misc.py::test&#95;misc&#95;unalign&#95;tail&#95;comb&#95;truth&#95;table&#91;valid1-ent1&#93;</summary>

- selftest: false; roles: —; scenario tags: S-MISC-UNALIGN-TAIL
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0322346028406173 | not recorded |
| call | passed | 0.02086490113288164 | not recorded |
| teardown | passed | 0.35096305212937295 | not recorded |

</details>

<a id="case-279"></a>

<details><summary>C279 · PASS · tests/test&#95;payload.py::test&#95;payload&#95;written&#95;on&#95;killed&#95;valid&#95;cycle</summary>

- selftest: false; roles: —; scenario tags: S-PAYLOAD-KILL-WRITE
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03060029703192413 | not recorded |
| call | passed | 0.07401801901869476 | not recorded |
| teardown | passed | 0.037270304979756474 | not recorded |

</details>

<a id="case-280"></a>

<details><summary>C280 · PASS · tests/test&#95;pipe.py::test&#95;pipe&#95;advance&#95;with&#95;exception&#95;or&#95;trigger&#91;exc13&#93;</summary>

- selftest: false; roles: —; scenario tags: S-PIPE-ADV-EXC-TRIGGER
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.025694132084026933 | not recorded |
| call | passed | 0.016622080001980066 | not recorded |
| teardown | passed | 0.036169531056657434 | not recorded |

</details>

<a id="case-281"></a>

<details><summary>C281 · PASS · tests/test&#95;pipe.py::test&#95;pipe&#95;advance&#95;with&#95;exception&#95;or&#95;trigger&#91;exc15&#93;</summary>

- selftest: false; roles: —; scenario tags: S-PIPE-ADV-EXC-TRIGGER
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027745648054406047 | not recorded |
| call | passed | 0.01716266293078661 | not recorded |
| teardown | passed | 0.03404885018244386 | not recorded |

</details>

<a id="case-282"></a>

<details><summary>C282 · PASS · tests/test&#95;pipe.py::test&#95;pipe&#95;advance&#95;with&#95;exception&#95;or&#95;trigger&#91;exc19&#93;</summary>

- selftest: false; roles: —; scenario tags: S-PIPE-ADV-EXC-TRIGGER
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.025519273011013865 | not recorded |
| call | passed | 0.016682051122188568 | not recorded |
| teardown | passed | 0.03497659391723573 | not recorded |

</details>

<a id="case-283"></a>

<details><summary>C283 · PASS · tests/test&#95;pipe.py::test&#95;pipe&#95;advance&#95;with&#95;exception&#95;or&#95;trigger&#91;exc21&#93;</summary>

- selftest: false; roles: —; scenario tags: S-PIPE-ADV-EXC-TRIGGER
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.025755633832886815 | not recorded |
| call | passed | 0.016681069042533636 | not recorded |
| teardown | passed | 0.03272096416912973 | not recorded |

</details>

<a id="case-284"></a>

<details><summary>C284 · PASS · tests/test&#95;pipe.py::test&#95;pipe&#95;advance&#95;with&#95;exception&#95;or&#95;trigger&#91;exc23&#93;</summary>

- selftest: false; roles: —; scenario tags: S-PIPE-ADV-EXC-TRIGGER
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02532099699601531 | not recorded |
| call | passed | 0.01679782592691481 | not recorded |
| teardown | passed | 0.03749308409169316 | not recorded |

</details>

<a id="case-285"></a>

<details><summary>C285 · PASS · tests/test&#95;pipe.py::test&#95;pipe&#95;advance&#95;with&#95;exception&#95;or&#95;trigger&#91;exc3-and-trigger&#93;</summary>

- selftest: false; roles: —; scenario tags: S-PIPE-ADV-EXC-TRIGGER
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026181446854025126 | not recorded |
| call | passed | 0.01681788801215589 | not recorded |
| teardown | passed | 0.032848672941327095 | not recorded |

</details>

<a id="case-286"></a>

<details><summary>C286 · PASS · tests/test&#95;pipe.py::test&#95;pipe&#95;advance&#95;with&#95;exception&#95;or&#95;trigger&#91;exc3&#93;</summary>

- selftest: false; roles: —; scenario tags: S-PIPE-ADV-EXC-TRIGGER
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026896035997197032 | not recorded |
| call | passed | 0.01790583715774119 | not recorded |
| teardown | passed | 0.036291403928771615 | not recorded |

</details>

<a id="case-287"></a>

<details><summary>C287 · PASS · tests/test&#95;pipe.py::test&#95;pipe&#95;advance&#95;with&#95;exception&#95;or&#95;trigger&#91;exc5&#93;</summary>

- selftest: false; roles: —; scenario tags: S-PIPE-ADV-EXC-TRIGGER
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02699184510856867 | not recorded |
| call | passed | 0.01748713105916977 | not recorded |
| teardown | passed | 0.03674802999012172 | not recorded |

</details>

<a id="case-288"></a>

<details><summary>C288 · PASS · tests/test&#95;pipe.py::test&#95;pipe&#95;advance&#95;with&#95;exception&#95;or&#95;trigger&#91;exc6&#93;</summary>

- selftest: false; roles: —; scenario tags: S-PIPE-ADV-EXC-TRIGGER
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026124648051336408 | not recorded |
| call | passed | 0.01682362798601389 | not recorded |
| teardown | passed | 0.03507679398171604 | not recorded |

</details>

<a id="case-289"></a>

<details><summary>C289 · PASS · tests/test&#95;pipe.py::test&#95;pipe&#95;advance&#95;with&#95;exception&#95;or&#95;trigger&#91;exc7&#93;</summary>

- selftest: false; roles: —; scenario tags: S-PIPE-ADV-EXC-TRIGGER
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026098462054505944 | not recorded |
| call | passed | 0.016713712830096483 | not recorded |
| teardown | passed | 0.033052015816792846 | not recorded |

</details>

<a id="case-290"></a>

<details><summary>C290 · PASS · tests/test&#95;pipe.py::test&#95;pipe&#95;advance&#95;with&#95;exception&#95;or&#95;trigger&#91;trigger-bit3&#93;</summary>

- selftest: false; roles: —; scenario tags: S-PIPE-ADV-EXC-TRIGGER
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.025377091951668262 | not recorded |
| call | passed | 0.016508262837305665 | not recorded |
| teardown | passed | 0.03506010980345309 | not recorded |

</details>

<a id="case-291"></a>

<details><summary>C291 · PASS · tests/test&#95;pipe.py::test&#95;pipe&#95;advance&#95;with&#95;exception&#95;or&#95;trigger&#91;trigger&#93;</summary>

- selftest: false; roles: —; scenario tags: S-PIPE-ADV-EXC-TRIGGER
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026559313060715795 | not recorded |
| call | passed | 0.016951223136857152 | not recorded |
| teardown | passed | 0.03327548108063638 | not recorded |

</details>

<a id="case-292"></a>

<details><summary>C292 · PASS · tests/test&#95;pipe.py::test&#95;pipe&#95;redirect&#95;robidx&#95;kill&#95;control&#91;adjacent-newer-value&#93;</summary>

- selftest: false; roles: —; scenario tags: S-PIPE-KILL-CONTROL
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02522136806510389 | not recorded |
| call | passed | 0.016695338999852538 | not recorded |
| teardown | passed | 0.03711884003132582 | not recorded |

</details>

<a id="case-293"></a>

<details><summary>C293 · PASS · tests/test&#95;pipe.py::test&#95;pipe&#95;redirect&#95;robidx&#95;kill&#95;control&#91;informer-mismatch&#93;</summary>

- selftest: false; roles: —; scenario tags: S-PIPE-KILL-CONTROL
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026213962119072676 | not recorded |
| call | passed | 0.016745967091992497 | not recorded |
| teardown | passed | 0.03283929289318621 | not recorded |

</details>

<a id="case-294"></a>

<details><summary>C294 · PASS · tests/test&#95;pipe.py::test&#95;pipe&#95;redirect&#95;robidx&#95;kill&#95;control&#91;level0-isformer-equal&#93;</summary>

- selftest: false; roles: —; scenario tags: S-PIPE-KILL-CONTROL
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02557465899735689 | not recorded |
| call | passed | 0.016556615009903908 | not recorded |
| teardown | passed | 0.03266856912523508 | not recorded |

</details>

<a id="case-295"></a>

<details><summary>C295 · PASS · tests/test&#95;pipe.py::test&#95;pipe&#95;redirect&#95;robidx&#95;kill&#95;control&#91;no-redirect&#93;</summary>

- selftest: false; roles: —; scenario tags: S-PIPE-KILL-CONTROL
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02548055094666779 | not recorded |
| call | passed | 0.016310448991134763 | not recorded |
| teardown | passed | 0.034532461082562804 | not recorded |

</details>

<a id="case-296"></a>

<details><summary>C296 · PASS · tests/test&#95;pipe.py::test&#95;pipe&#95;redirect&#95;robidx&#95;kill&#95;control&#91;ring-wrap-0-vs-7&#93;</summary>

- selftest: false; roles: —; scenario tags: S-PIPE-KILL-CONTROL
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0255247640889138 | not recorded |
| call | passed | 0.01662841998040676 | not recorded |
| teardown | passed | 0.034569979179650545 | not recorded |

</details>

<a id="case-297"></a>

<details><summary>C297 · PASS · tests/test&#95;pipe.py::test&#95;pipe&#95;redirect&#95;robidx&#95;kill&#95;match&#91;age-flag-diff&#93;</summary>

- selftest: false; roles: —; scenario tags: S-PIPE-KILL-MATCH
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026021216996014118 | not recorded |
| call | passed | 0.01668536406941712 | not recorded |
| teardown | passed | 0.3925651970785111 | not recorded |

</details>

<a id="case-298"></a>

<details><summary>C298 · PASS · tests/test&#95;pipe.py::test&#95;pipe&#95;redirect&#95;robidx&#95;kill&#95;match&#91;age-value-greater&#93;</summary>

- selftest: false; roles: —; scenario tags: S-PIPE-KILL-MATCH
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027445873944088817 | not recorded |
| call | passed | 0.01716196211054921 | not recorded |
| teardown | passed | 0.03440125100314617 | not recorded |

</details>

<a id="case-299"></a>

<details><summary>C299 · PASS · tests/test&#95;pipe.py::test&#95;pipe&#95;redirect&#95;robidx&#95;kill&#95;match&#91;informer-redirect-former&#93;</summary>

- selftest: false; roles: —; scenario tags: S-PIPE-KILL-MATCH
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02844186103902757 | not recorded |
| call | passed | 0.01719112414866686 | not recorded |
| teardown | passed | 0.03408740204758942 | not recorded |

</details>

<a id="case-300"></a>

<details><summary>C300 · PASS · tests/test&#95;pipe.py::test&#95;pipe&#95;redirect&#95;robidx&#95;kill&#95;match&#91;level-same-rob&#93;</summary>

- selftest: false; roles: —; scenario tags: S-PIPE-KILL-MATCH
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026797770988196135 | not recorded |
| call | passed | 0.01725978497415781 | not recorded |
| teardown | passed | 0.03719479404389858 | not recorded |

</details>

<a id="case-301"></a>

<details><summary>C301 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;constrained&#95;pipeline&#95;payload&#95;and&#95;control&#95;stream</summary>

- selftest: false; roles: random; scenario tags: S-AF-SOURCES, S-AM-TRUTH, S-CAUSE-MEM-NEEDDC, S-CAUSE-NUKE-AGE, S-CAUSE-NUKE-MATCH, S-CAUSE-STORE-PATHS, S-CAUSE-STORE-UNCACHE0, S-CAUSE-TROUBLEMAKER, S-CLASS-NCMMIO, S-CLASS-REPLAY-DERIVE, S-FAST-ELIG, S-FAST-PATHS, S-HWE-SOURCES, S-MISC-DCACHEKILL, S-PAYLOAD-HOLD-IDLE, S-PAYLOAD-KILL-WRITE, S-PAYLOAD-PASS-THROUGH, S-PERF-PULSES, S-PIPE-ADV-NORMAL, S-PIPE-KILL-CONTROL, S-PIPE-KILL-MATCH, S-QUERY-REQ, S-RRBANK-CANDIDATE, S-STATUS-FIELDS, S-STATUS-WAKE-COMMON, S-TRAIN-BITS
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.06080573215149343 | not recorded |
| call | passed | 0.3074189550243318 | not recorded |
| teardown | passed | 0.0375883630476892 | not recorded |

</details>

<a id="case-302"></a>

<details><summary>C302 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;forward&#95;mask&#95;byte&#95;coverage</summary>

- selftest: false; roles: random; scenario tags: S-CAUSE-MEM-NEEDDC, S-FWD-COVER-FULL, S-FWD-PARTIAL-BOUNDARY, S-QUERY-REQ
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026756075909361243 | not recorded |
| call | passed | 0.4994107570964843 | not recorded |
| teardown | passed | 0.036655763164162636 | not recorded |

</details>

<a id="case-303"></a>

<details><summary>C303 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;nuke&#95;address&#95;mask&#95;and&#95;age&#95;matching</summary>

- selftest: false; roles: random; scenario tags: S-CAUSE-NUKE-AGE, S-CAUSE-NUKE-MATCH
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026455110171809793 | not recorded |
| call | passed | 0.43922972586005926 | not recorded |
| teardown | passed | 0.03668140014633536 | not recorded |

</details>

<a id="case-304"></a>

<details><summary>C304 · PASS · tests/test&#95;reset.py::test&#95;reset&#95;asynchronously&#95;clears&#95;pipe&#95;out&#95;valid</summary>

- selftest: false; roles: —; scenario tags: S-RESET-ASYNC-CLEAR
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027039559092372656 | not recorded |
| call | passed | 0.04587868112139404 | not recorded |
| teardown | passed | 0.0350229952018708 | not recorded |

</details>

<a id="case-305"></a>

<details><summary>C305 · UNCERTAIN · tests/test&#95;static&#95;candidates.py::test&#95;static&#95;perf3&#95;hw&#95;prefetch&#95;miss&#95;observation</summary>

- selftest: false; roles: —; scenario tags: S-PERF-PERF3
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026298173936083913 | not recorded |
| call | passed | 0.05800267914310098 | not recorded |
| teardown | passed | 0.034210524056106806 | not recorded |

**setup uncertainty:** reason: S-PERF3-1: perf&#95;3 requires isHwPrefetch (instrType&#91;2&#93;=1) and cause&#95;6 (troubleMaker requires instrType&#91;2&#93;=0); observed hw-prefetch-miss perf&#95;3=0 without an independent performance-owner expectation; reference: ut&#95;project/docs/spec/verification/LoadUnitS2.md&#35;4

**call uncertainty:** reason: S-PERF3-1: perf&#95;3 requires isHwPrefetch (instrType&#91;2&#93;=1) and cause&#95;6 (troubleMaker requires instrType&#91;2&#93;=0); observed hw-prefetch-miss perf&#95;3=0 without an independent performance-owner expectation; reference: ut&#95;project/docs/spec/verification/LoadUnitS2.md&#35;4

**teardown uncertainty:** reason: S-PERF3-1: perf&#95;3 requires isHwPrefetch (instrType&#91;2&#93;=1) and cause&#95;6 (troubleMaker requires instrType&#91;2&#93;=0); observed hw-prefetch-miss perf&#95;3=0 without an independent performance-owner expectation; reference: ut&#95;project/docs/spec/verification/LoadUnitS2.md&#35;4

</details>

<a id="case-306"></a>

<details><summary>C306 · UNCERTAIN · tests/test&#95;static&#95;candidates.py::test&#95;static&#95;prefetch&#95;valid&#95;and&#95;status&#95;observation</summary>

- selftest: false; roles: —; scenario tags: S-PIPE-HWPREF-END, S-STATUS-WAKE-CONFLICT
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.025210705120116472 | not recorded |
| call | passed | 0.041139412904158235 | not recorded |
| teardown | passed | 0.037229344015941024 | not recorded |

**setup uncertainty:** reason: S-PIPE-HWPREF-1 / S-STATUS-WAKE-1 / S-STATUS-SWPREF-WB-1: summary wording conflicts with RTL/Scala for prefetch output valid and status; observed RTL-side values recorded without judging; reference: ut&#95;project/docs/spec/verification/LoadUnitS2.md&#35;4

**call uncertainty:** reason: S-PIPE-HWPREF-1 / S-STATUS-WAKE-1 / S-STATUS-SWPREF-WB-1: summary wording conflicts with RTL/Scala for prefetch output valid and status; observed RTL-side values recorded without judging; reference: ut&#95;project/docs/spec/verification/LoadUnitS2.md&#35;4

**teardown uncertainty:** reason: S-PIPE-HWPREF-1 / S-STATUS-WAKE-1 / S-STATUS-SWPREF-WB-1: summary wording conflicts with RTL/Scala for prefetch output valid and status; observed RTL-side values recorded without judging; reference: ut&#95;project/docs/spec/verification/LoadUnitS2.md&#35;4

</details>

<a id="case-307"></a>

<details><summary>C307 · UNCERTAIN · tests/test&#95;static&#95;candidates.py::test&#95;static&#95;reset&#95;payload&#95;retention&#95;observation</summary>

- selftest: false; roles: —; scenario tags: S-RESET-PAYLOAD-PERF
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02574046002700925 | not recorded |
| call | passed | 0.04136826004832983 | not recorded |
| teardown | passed | 0.03476634109392762 | not recorded |

**setup uncertainty:** reason: S-RESET-PAYLOAD-1: reset asynchronously clears only pipeOutValid; payload/perf registers have no reset branch and design owner has not confirmed whether reset clearing is required; observed retained nonzero payload after reset; reference: ut&#95;project/docs/spec/verification/LoadUnitS2.md&#35;4

**call uncertainty:** reason: S-RESET-PAYLOAD-1: reset asynchronously clears only pipeOutValid; payload/perf registers have no reset branch and design owner has not confirmed whether reset clearing is required; observed retained nonzero payload after reset; reference: ut&#95;project/docs/spec/verification/LoadUnitS2.md&#35;4

**teardown uncertainty:** reason: S-RESET-PAYLOAD-1: reset asynchronously clears only pipeOutValid; payload/perf registers have no reset branch and design owner has not confirmed whether reset clearing is required; observed retained nonzero payload after reset; reference: ut&#95;project/docs/spec/verification/LoadUnitS2.md&#35;4

</details>

<a id="case-308"></a>

<details><summary>C308 · UNCERTAIN · tests/test&#95;static&#95;candidates.py::test&#95;static&#95;trigger&#95;conflict&#95;observation</summary>

- selftest: false; roles: —; scenario tags: S-CAUSE-TRIGGER-CONFLICT
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026019111974164844 | not recorded |
| call | passed | 0.040852912003174424 | not recorded |
| teardown | passed | 0.033946100855246186 | not recorded |

**setup uncertainty:** reason: S-CAUSE-TRIGGER-1: summary gen/dcacheKill/prefetchTrain include trigger==1 while RTL/Scala exception excludes trigger; observed RTL-side values recorded without judging; reference: ut&#95;project/docs/spec/verification/LoadUnitS2.md&#35;4

**call uncertainty:** reason: S-CAUSE-TRIGGER-1: summary gen/dcacheKill/prefetchTrain include trigger==1 while RTL/Scala exception excludes trigger; observed RTL-side values recorded without judging; reference: ut&#95;project/docs/spec/verification/LoadUnitS2.md&#35;4

**teardown uncertainty:** reason: S-CAUSE-TRIGGER-1: summary gen/dcacheKill/prefetchTrain include trigger==1 while RTL/Scala exception excludes trigger; observed RTL-side values recorded without judging; reference: ut&#95;project/docs/spec/verification/LoadUnitS2.md&#35;4

</details>

<a id="case-309"></a>

<details><summary>C309 · PASS · tests/test&#95;status.py::test&#95;status&#95;fields&#95;match&#95;invalid&#95;gate&#95;and&#95;passthrough&#91;all-three-sources---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-STATUS-FIELDS
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02588117914274335 | not recorded |
| call | passed | 0.017983133904635906 | not recorded |
| teardown | passed | 0.03321597818285227 | not recorded |

</details>

<a id="case-310"></a>

<details><summary>C310 · PASS · tests/test&#95;status.py::test&#95;status&#95;fields&#95;match&#95;invalid&#95;gate&#95;and&#95;passthrough&#91;sbuffer-match-invalid---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-STATUS-FIELDS
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026327401865273714 | not recorded |
| call | passed | 0.01795595488511026 | not recorded |
| teardown | passed | 0.03381263208575547 | not recorded |

</details>

<a id="case-311"></a>

<details><summary>C311 · PASS · tests/test&#95;status.py::test&#95;status&#95;fields&#95;match&#95;invalid&#95;gate&#95;and&#95;passthrough&#91;sq-match-invalid---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-STATUS-FIELDS
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02812552684918046 | not recorded |
| call | passed | 0.01714955596253276 | not recorded |
| teardown | passed | 0.03537991479970515 | not recorded |

</details>

<a id="case-312"></a>

<details><summary>C312 · PASS · tests/test&#95;status.py::test&#95;status&#95;fields&#95;match&#95;invalid&#95;gate&#95;and&#95;passthrough&#91;sq-matchinvalid-tm0---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-STATUS-FIELDS
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026737978914752603 | not recorded |
| call | passed | 0.01703612692654133 | not recorded |
| teardown | passed | 0.03442132193595171 | not recorded |

</details>

<a id="case-313"></a>

<details><summary>C313 · PASS · tests/test&#95;status.py::test&#95;status&#95;fields&#95;match&#95;invalid&#95;gate&#95;and&#95;passthrough&#91;sq-valid0-matchinvalid1---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-STATUS-FIELDS
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02612203313037753 | not recorded |
| call | passed | 0.017915873788297176 | not recorded |
| teardown | passed | 0.03670364688150585 | not recorded |

</details>

<a id="case-314"></a>

<details><summary>C314 · PASS · tests/test&#95;status.py::test&#95;status&#95;fields&#95;match&#95;invalid&#95;gate&#95;and&#95;passthrough&#91;state-fields-passthrough---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-STATUS-FIELDS
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.025552399922162294 | not recorded |
| call | passed | 0.016949984012171626 | not recorded |
| teardown | passed | 0.033821336925029755 | not recorded |

</details>

<a id="case-315"></a>

<details><summary>C315 · PASS · tests/test&#95;status.py::test&#95;status&#95;fields&#95;match&#95;invalid&#95;gate&#95;and&#95;passthrough&#91;uncache-match-invalid---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-STATUS-FIELDS
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.025831028819084167 | not recorded |
| call | passed | 0.016755939926952124 | not recorded |
| teardown | passed | 0.03435151814483106 | not recorded |

</details>

<a id="case-316"></a>

<details><summary>C316 · PASS · tests/test&#95;status.py::test&#95;status&#95;wakeup&#95;writeback&#95;common&#95;factors&#91;all-blocked-exception----&#93;</summary>

- selftest: false; roles: —; scenario tags: S-STATUS-WAKE-COMMON
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02578995213843882 | not recorded |
| call | passed | 0.01699404581449926 | not recorded |
| teardown | passed | 0.03524246602319181 | not recorded |

</details>

<a id="case-317"></a>

<details><summary>C317 · PASS · tests/test&#95;status.py::test&#95;status&#95;wakeup&#95;writeback&#95;common&#95;factors&#91;baseline----&#93;</summary>

- selftest: false; roles: —; scenario tags: S-STATUS-WAKE-COMMON
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02757423697039485 | not recorded |
| call | passed | 0.017131477827206254 | not recorded |
| teardown | passed | 0.036013857927173376 | not recorded |

</details>

<a id="case-318"></a>

<details><summary>C318 · PASS · tests/test&#95;status.py::test&#95;status&#95;wakeup&#95;writeback&#95;common&#95;factors&#91;cause9-rar-nack----&#93;</summary>

- selftest: false; roles: —; scenario tags: S-STATUS-WAKE-COMMON
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0267855329439044 | not recorded |
| call | passed | 0.01821456220932305 | not recorded |
| teardown | passed | 0.3738728519529104 | not recorded |

</details>

<a id="case-319"></a>

<details><summary>C319 · PASS · tests/test&#95;status.py::test&#95;status&#95;wakeup&#95;writeback&#95;common&#95;factors&#91;exception-exc3----&#93;</summary>

- selftest: false; roles: —; scenario tags: S-STATUS-WAKE-COMMON
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.025820086942985654 | not recorded |
| call | passed | 0.016583621967583895 | not recorded |
| teardown | passed | 0.03369449102319777 | not recorded |

</details>

<a id="case-320"></a>

<details><summary>C320 · PASS · tests/test&#95;status.py::test&#95;status&#95;wakeup&#95;writeback&#95;common&#95;factors&#91;fast-replay-label-with-match-invalid----&#93;</summary>

- selftest: false; roles: —; scenario tags: S-STATUS-WAKE-COMMON
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02653567702509463 | not recorded |
| call | passed | 0.018499090103432536 | not recorded |
| teardown | passed | 0.034877900034189224 | not recorded |

</details>

<a id="case-321"></a>

<details><summary>C321 · PASS · tests/test&#95;status.py::test&#95;status&#95;wakeup&#95;writeback&#95;common&#95;factors&#91;is-uncache----&#93;</summary>

- selftest: false; roles: —; scenario tags: S-STATUS-WAKE-COMMON
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02730488497763872 | not recorded |
| call | passed | 0.018464013002812862 | not recorded |
| teardown | passed | 0.03460108512081206 | not recorded |

</details>

<a id="case-322"></a>

<details><summary>C322 · PASS · tests/test&#95;status.py::test&#95;status&#95;wakeup&#95;writeback&#95;common&#95;factors&#91;match-invalid-raw----&#93;</summary>

- selftest: false; roles: —; scenario tags: S-STATUS-WAKE-COMMON
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02547694300301373 | not recorded |
| call | passed | 0.016793579095974565 | not recorded |
| teardown | passed | 0.03546208399347961 | not recorded |

</details>

<a id="case-323"></a>

<details><summary>C323 · PASS · tests/test&#95;status.py::test&#95;status&#95;wakeup&#95;writeback&#95;common&#95;factors&#91;match-invalid-raw-with-cause----&#93;</summary>

- selftest: false; roles: —; scenario tags: S-STATUS-WAKE-COMMON
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02634813589975238 | not recorded |
| call | passed | 0.01816966012120247 | not recorded |
| teardown | passed | 0.03425596607849002 | not recorded |

</details>

<a id="case-324"></a>

<details><summary>C324 · PASS · tests/test&#95;status.py::test&#95;status&#95;wakeup&#95;writeback&#95;common&#95;factors&#91;pipe-fast-replay-label----&#93;</summary>

- selftest: false; roles: —; scenario tags: S-STATUS-WAKE-COMMON
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.029276448069140315 | not recorded |
| call | passed | 0.017171140993013978 | not recorded |
| teardown | passed | 0.03498671320267022 | not recorded |

</details>

<a id="case-325"></a>

<details><summary>C325 · PASS · tests/test&#95;status.py::test&#95;status&#95;wakeup&#95;writeback&#95;common&#95;factors&#91;recomputed-af-exc5----&#93;</summary>

- selftest: false; roles: —; scenario tags: S-STATUS-WAKE-COMMON
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.025287871016189456 | not recorded |
| call | passed | 0.017644436098635197 | not recorded |
| teardown | passed | 0.033192954026162624 | not recorded |

</details>

<a id="case-326"></a>

<details><summary>C326 · PASS · tests/test&#95;train.py::test&#95;train&#95;exported&#95;bits&#95;fields&#91;entrance6-first-issue---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-TRAIN-BITS
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.025958172045648098 | not recorded |
| call | passed | 0.018230793997645378 | not recorded |
| teardown | passed | 0.0345842600800097 | not recorded |

</details>

<a id="case-327"></a>

<details><summary>C327 · PASS · tests/test&#95;train.py::test&#95;train&#95;exported&#95;bits&#95;fields&#91;full-prefetch-not-hw---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-TRAIN-BITS
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02640874101780355 | not recorded |
| call | passed | 0.01811820501461625 | not recorded |
| teardown | passed | 0.034632924012839794 | not recorded |

</details>

<a id="case-328"></a>

<details><summary>C328 · PASS · tests/test&#95;train.py::test&#95;train&#95;exported&#95;bits&#95;fields&#91;hw-prefetch-candidate---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-TRAIN-BITS
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026244200067594647 | not recorded |
| call | passed | 0.017496351851150393 | not recorded |
| teardown | passed | 0.036001347936689854 | not recorded |

</details>

<a id="case-329"></a>

<details><summary>C329 · PASS · tests/test&#95;train.py::test&#95;train&#95;exported&#95;bits&#95;fields&#91;miss0-meta3---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-TRAIN-BITS
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.025917344028130174 | not recorded |
| call | passed | 0.016649584053084254 | not recorded |
| teardown | passed | 0.03672490199096501 | not recorded |

</details>

<a id="case-330"></a>

<details><summary>C330 · PASS · tests/test&#95;train.py::test&#95;train&#95;exported&#95;bits&#95;fields&#91;rob-vaddr-paddr-miss-meta---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-TRAIN-BITS
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.025836067041382194 | not recorded |
| call | passed | 0.01678266399540007 | not recorded |
| teardown | passed | 0.03329876414500177 | not recorded |

</details>

<a id="case-331"></a>

<details><summary>C331 · PASS · tests/test&#95;train.py::test&#95;train&#95;valid&#95;gating&#95;factors&#91;baseline-entrance5---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-TRAIN-VALID-GATE
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026873427908867598 | not recorded |
| call | passed | 0.01861260994337499 | not recorded |
| teardown | passed | 0.3418767850380391 | not recorded |

</details>

<a id="case-332"></a>

<details><summary>C332 · PASS · tests/test&#95;train.py::test&#95;train&#95;valid&#95;gating&#95;factors&#91;entrance-no-first-issue---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-TRAIN-VALID-GATE
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02624806109815836 | not recorded |
| call | passed | 0.018246136140078306 | not recorded |
| teardown | passed | 0.0344499668572098 | not recorded |

</details>

<a id="case-333"></a>

<details><summary>C333 · PASS · tests/test&#95;train.py::test&#95;train&#95;valid&#95;gating&#95;factors&#91;entrance5-or-6---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-TRAIN-VALID-GATE
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.025748463114723563 | not recorded |
| call | passed | 0.017863953951746225 | not recorded |
| teardown | passed | 0.034572110045701265 | not recorded |

</details>

<a id="case-334"></a>

<details><summary>C334 · PASS · tests/test&#95;train.py::test&#95;train&#95;valid&#95;gating&#95;factors&#91;entrance6---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-TRAIN-VALID-GATE
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02860162197612226 | not recorded |
| call | passed | 0.017002596985548735 | not recorded |
| teardown | passed | 0.03648028499446809 | not recorded |

</details>

<a id="case-335"></a>

<details><summary>C335 · PASS · tests/test&#95;train.py::test&#95;train&#95;valid&#95;gating&#95;factors&#91;exception-blocks---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-TRAIN-VALID-GATE
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02685077697969973 | not recorded |
| call | passed | 0.017116387141868472 | not recorded |
| teardown | passed | 0.03534793108701706 | not recorded |

</details>

<a id="case-336"></a>

<details><summary>C336 · PASS · tests/test&#95;train.py::test&#95;train&#95;valid&#95;gating&#95;factors&#91;instrtype1-blocks---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-TRAIN-VALID-GATE
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.025801069103181362 | not recorded |
| call | passed | 0.01665502297692001 | not recorded |
| teardown | passed | 0.03365851193666458 | not recorded |

</details>

<a id="case-337"></a>

<details><summary>C337 · PASS · tests/test&#95;train.py::test&#95;train&#95;valid&#95;gating&#95;factors&#91;is-uncache-blocks---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-TRAIN-VALID-GATE
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0268112700432539 | not recorded |
| call | passed | 0.018483533058315516 | not recorded |
| teardown | passed | 0.07830643397755921 | not recorded |

</details>

<a id="case-338"></a>

<details><summary>C338 · PASS · tests/test&#95;train.py::test&#95;train&#95;valid&#95;gating&#95;factors&#91;tlb-miss---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-TRAIN-VALID-GATE
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027327363844960928 | not recorded |
| call | passed | 0.019089977955445647 | not recorded |
| teardown | passed | 0.03743820311501622 | not recorded |

</details>

<a id="case-339"></a>

<details><summary>C339 · PASS · tests/test&#95;train.py::test&#95;train&#95;valid&#95;gating&#95;factors&#91;trigger0-baseline---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-TRAIN-VALID-GATE
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027547921985387802 | not recorded |
| call | passed | 0.018460514023900032 | not recorded |
| teardown | passed | 0.03448892408050597 | not recorded |

</details>

<a id="case-340"></a>

<details><summary>C340 · PASS · tests/test&#95;train.py::test&#95;train&#95;valid&#95;gating&#95;factors&#91;uncache-replay-blocks---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-TRAIN-VALID-GATE
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.028207377064973116 | not recorded |
| call | passed | 0.016787354135885835 | not recorded |
| teardown | passed | 0.03485279297456145 | not recorded |

</details>

<a id="case-341"></a>

<details><summary>C341 · PASS · tests/test&#95;train.py::test&#95;train&#95;valid&#95;gating&#95;factors&#91;valid-low---&#93;</summary>

- selftest: false; roles: —; scenario tags: S-TRAIN-VALID-GATE
- declared_native_seed: 138496; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS2; source: /home/piyan/XS/workspace/output/task-000045/workspace/ut&#95;project/dut/LoadUnitS2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026633534114807844 | not recorded |
| call | passed | 0.011595407035201788 | not recorded |
| teardown | passed | 0.03737525292672217 | not recorded |

</details>

### Run provenance and original artifacts

- Recorded runtime: python: /home/piyan/.venvs/ucagent/bin/python; toffee&#95;module: /home/piyan/.venvs/ucagent/lib/python3.12/site-packages/toffee/&#95;&#95;init&#95;&#95;.py; toffee&#95;version: 2.4.1; xcomm&#95;version: 2.1.0
- Recorded selection: keyword: ; markers: ; targets: tests
- Recorded exit code: 0 (not a hardware verdict)
- Source-map identity: files: 66; sha256: cae50c9db7696ca55fd86b25afd3006e6ba751c7006fdf2ead925dfd7c54ace3
- Receipt signature: 015492527d9f9a1195e0517e882a3069a797b33472c322ed8c25895c85942b4c

The receipt and manifest retain source hashes and build identities. Equal requested or declared seeds do not establish identical native stimulus across versions.

- [results/20261226T065736Z-8580633a/cases.json](../results/20261226T065736Z-8580633a/cases.json)
- [results/20261226T065736Z-8580633a/junit.xml](../results/20261226T065736Z-8580633a/junit.xml)
- [results/20261226T065736Z-8580633a/manifest.json](../results/20261226T065736Z-8580633a/manifest.json)
- [results/20261226T065736Z-8580633a/receipt.json](../results/20261226T065736Z-8580633a/receipt.json)
- [results/20261226T065736Z-8580633a/stderr.log](../results/20261226T065736Z-8580633a/stderr.log)
- [results/20261226T065736Z-8580633a/stdout.log](../results/20261226T065736Z-8580633a/stdout.log)

<!-- toffee-ut-summary:end -->
