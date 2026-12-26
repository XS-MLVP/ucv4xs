
# Verification report

## 当前结论（人工说明）

本报告交付本轮 LoadUnitS1 Toffee UT 的实际运行结果与缺陷记录。当前有效完整运行为
[results/20261226T061458Z-ddfad379](../results/20261226T061458Z-ddfad379)（full_selection=true，请求 seed 101284）：
59 个 pytest 节点全部 PASS（43 个非 selftest 功能候选、16 个 selftest 设施自检），0 FAIL / 0 ERROR / 0 UNCERTAIN。
当前完整运行没有失败节点（含设施自检），因此不创建任何 CASE 目录；本轮 issue 记录数为 0，
已核对 `ut_project/docs/bugs/` 下除模板外没有在册 CASE 报告。

**实际验收范围**：验证针对独立 DUT `LoadUnitS1`（含真实子模块 `MemTrigger`）的导出端口与规格行为族，
按 15 个行为族、22 条需求与对应场景契约执行。当前 PASS 仅表示各用例在现有判据和合法输入下通过，
不代表所有需求均已由独立来源确认，也不构成硬件验收通过或 RTL 根因确认。

**已知缺口与未证明范围**：

- 本次输入为 derive 模式，`inspect` 的独立输入文档为空；22 条需求（S1-KILL、S1-REDIR-PIPE、S1-PADDR、S1-TLB、
  S1-EXC、S1-TRIG、S1-BP、S1-KILLPATH、S1-SPECIAL、S1-TLBREQKILL、S1-TAIL、S1-TAIL-PASS、S1-REPLAY、
  S1-NUKE-CAUSE、S1-NUKE-FAST、S1-META、S1-PREF、S1-PIPEOUT-PASS、S1-REG、S1-PERF、S1-RESET、S1-LEGAL）
  全部保持 `inferred` 或 `open`，没有设计负责人确认的独立依据，因此交付状态为 INCOMPLETE。
- deferred / 未证明场景：SC-TLB-TRACE-RTL、SC-TRIG-UNKNOWN、SC-TRIG-VEC-PORT、SC-BP-ACTION、
  SC-KILLPATH-FWDKILL、SC-SPECIAL-REPLAY、SC-TLBREQKILL-EXT、SC-TAIL-META-GAP、SC-REPLAY-BP、
  SC-NUKE-CAUSE-MATCH、SC-NUKE-FAST-MATCH、SC-PERF-WIDTH、SC-LEGAL-DOMAIN、SC-LEGAL-READY。
- 观察精度缺口保持未证明：OBS-EXCVEC、OBS-TAIL-META、OBS-KILL-IN、OBS-READY、OBS-FWDKILL、OBS-DEBUG、
  OBS-VEC、OBS-TRACERTL、OBS-PERF、OBS-PBMT、OBS-S2NUKE-MT（OBS-TRIG-ACTION 编码语义部分留下）。
- 静态复核 16 个候选：10 个 `unconfirmed`（S-KILL-2、S-TRIG-1、S-SPECIAL-1、S-TLBREQKILL-1、S-TAIL-1、
  S-NUKE-1、S-PBMT-1、S-META-1、S-MEMTRIG-1、S-MEMTRIG-2）、6 个 `out-of-domain`（S-KILL-1、S-TAIL-2、
  S-EXCVEC-1、S-READY-1、S-PERF-1、S-TRACERTL-1），0 个 `rtl`、0 个 `ruled-out`。详见
  [静态复核](reviews/LoadUnitS1-static-review.md) 与 [分阶段证据](reviews/LoadUnitS1-stage-evidence.md)。

**覆盖情况**：功能覆盖已要求、已采集并复核，15 个正式组达到 100% 功能覆盖目标。原生覆盖要求为 true，
已采集且复核状态 complete：line 152/154 原始 98.70%（2 个 justified 后有效 100%）、branch 10/10=100%、
toggle 5292/5312 原始 99.62%（20 个 justified 后有效 100%），无 optional gap；逐零点依据见
[分阶段证据](reviews/LoadUnitS1-stage-evidence.md)。

**设施状态**：16 个 selftest 全部 PASS，无 setup/teardown 错误，用例执行期间已采集原生波形；回执声明请求
seed 101284，但“effective native seed”未由回执证明，不据此宣称种子生效。

**下一步**：请设计负责人提供并确认各需求的权威合同与缺失定义（如 LoadEntrance、AccessType、TriggerAction、
HasNukePAddrMatch、Pbmt.pma、generatePerfEvent、MemTrigger/load-trigger 合同及 S1-BP / S1-SPECIAL /
S1-TLBREQKILL / S1-NUKE-CAUSE / S1-NUKE-FAST / S1-LEGAL 的冲突项），并由父层/S0/S2/ROB/CSR/TLB/性能消费者
确认端口裁剪项的承接。确认后升级依据状态、补充独立 oracle 与定向用例，再重新运行受影响测试与全量。
在上述缺口关闭前，不能将本轮交付报告表述为硬件验收通过或 RTL 根因确认。

**测试记录位置**：完整运行与原始日志见
[results/20261226T061458Z-ddfad379](../results/20261226T061458Z-ddfad379)
（`cases.json`、`manifest.json`、`receipt.json`、`stdout.log`、`functional-coverage.json`、`coverage.html`）；
机器数据见 [delivery-summary.json](delivery-summary.json)；规格见 [设计规格](spec/design/LoadUnitS1.md) 与
[验证规格](spec/verification/LoadUnitS1.md)。

<!-- toffee-ut-summary:start -->

## ToffeeUT result

**Delivery status: INCOMPLETE**

- Run: [results/20261226T061458Z-ddfad379](../results/20261226T061458Z-ddfad379)
- Full selection: true; requested seed: 101284
- Full machine evidence: [delivery-summary.json](delivery-summary.json)

Counts are exact pytest nodeids. Non-selftest means functional-candidate selection, not proof of implementation or checking. Exit code 0 and coverage hits are not hardware PASS.

| Case population | Total | Raw outcomes |
|---|---:|---|
| all | 59 | PASS: 59 |
| functional | 43 | PASS: 43 |
| selftest | 16 | PASS: 16 |

### Scope and evidence gaps

- Unconfirmed requirements: S1-KILL, S1-REDIR-PIPE, S1-PADDR, S1-TLB, S1-EXC, S1-TRIG, S1-BP, S1-KILLPATH, S1-SPECIAL, S1-TLBREQKILL, S1-TAIL, S1-TAIL-PASS, S1-REPLAY, S1-NUKE-CAUSE, S1-NUKE-FAST, S1-META, S1-PREF, S1-PIPEOUT-PASS, S1-REG, S1-PERF, S1-RESET, S1-LEGAL
- Scope exclusions: SC-TLB-TRACE-RTL, SC-TRIG-UNKNOWN, SC-TRIG-VEC-PORT, SC-BP-ACTION, SC-KILLPATH-FWDKILL, SC-SPECIAL-REPLAY, SC-TLBREQKILL-EXT, SC-TAIL-META-GAP, SC-REPLAY-BP, SC-NUKE-CAUSE-MATCH, SC-NUKE-FAST-MATCH, SC-PERF-WIDTH, SC-LEGAL-DOMAIN, SC-LEGAL-READY, static:S-KILL-1, static:S-KILL-2, static:S-TRIG-1, static:S-SPECIAL-1, static:S-TLBREQKILL-1, static:S-TAIL-1, static:S-TAIL-2, static:S-EXCVEC-1, static:S-READY-1, static:S-NUKE-1, static:S-PERF-1, static:S-PBMT-1, static:S-META-1, static:S-TRACERTL-1, static:S-MEMTRIG-1, static:S-MEMTRIG-2
- Static candidates: id: S-KILL-1; source: LoadUnitS1/LoadUnitS1.sv; status: out-of-domain, id: S-KILL-2; source: LoadUnitS1/LoadUnitS1.sv; status: unconfirmed, id: S-TRIG-1; source: LoadUnitS1/LoadUnitS1.sv; status: unconfirmed, id: S-SPECIAL-1; source: LoadUnitS1/LoadUnitS1.sv; status: unconfirmed, id: S-TLBREQKILL-1; source: LoadUnitS1/LoadUnitS1.sv; status: unconfirmed, id: S-TAIL-1; source: LoadUnitS1/LoadUnitS1.sv; status: unconfirmed, id: S-TAIL-2; source: LoadUnitS1/LoadUnitS1.sv; status: out-of-domain, id: S-EXCVEC-1; source: LoadUnitS1/LoadUnitS1.sv; status: out-of-domain, id: S-READY-1; source: LoadUnitS1/LoadUnitS1.sv; status: out-of-domain, id: S-NUKE-1; source: LoadUnitS1/LoadUnitS1.sv; status: unconfirmed, id: S-PERF-1; source: LoadUnitS1/LoadUnitS1.sv; status: out-of-domain, id: S-PBMT-1; source: LoadUnitS1/LoadUnitS1.sv; status: unconfirmed, id: S-META-1; source: LoadUnitS1/LoadUnitS1.sv; status: unconfirmed, id: S-TRACERTL-1; source: LoadUnitS1/LoadUnitS1.sv; status: out-of-domain, id: S-MEMTRIG-1; source: LoadUnitS1/MemTrigger.sv; status: unconfirmed, id: S-MEMTRIG-2; source: LoadUnitS1/MemTrigger.sv; status: unconfirmed

Functional coverage target met: true. Native coverage required: true; review state: complete.

| Native metric | Collection | Hit / found | Zero points | Raw | Effective | Justified | Optional gaps | Target |
|---|---|---:|---:|---:|---:|---:|---:|---|
| line | collected | 152 / 154 | 2 | 98.70% | 100.00% | 2 | 0 | 99% (met) |
| branch | collected | 10 / 10 | 0 | 100.00% | 100.00% | 0 | 0 | 99% (met) |
| toggle | collected | 5292 / 5312 | 20 | 99.62% | 100.00% | 20 | 0 | 90% (met) |

Coverage artifacts: [/home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/results/20261226T061458Z-ddfad379/functional-coverage.json](../results/20261226T061458Z-ddfad379/functional-coverage.json); [/home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/results/20261226T061458Z-ddfad379/coverage.html](../results/20261226T061458Z-ddfad379/coverage.html); [/home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/results/20261226T061458Z-ddfad379/native/78d78550313fd779b9c2d9b1f66b2ee6a4c533dba6806eeaab2bae265cf7c007/coverage.dat](../results/20261226T061458Z-ddfad379/native/78d78550313fd779b9c2d9b1f66b2ee6a4c533dba6806eeaab2bae265cf7c007/coverage.dat)

### Scenario-to-case traceability

Each row is a planned contract. Matches are non-selftest cases with a tagged, passed/failed call phase, not proof of native execution or field checking. Raw outcomes are not requirement verdicts; rows can share nodeids.

Maintained contracts: [design](spec/design/LoadUnitS1.md); [verification](spec/verification/LoadUnitS1.md); [manual reviews](reviews).

| Scenario | Requirement / basis | Source | Scope / reason | Call-phase cases | Raw outcomes |
|---|---|---|---|---|---|
| SC-BP-ACTION | S1-BP / open | [LoadUnitS1/design&#95;&#95;load-s1.md&#35;4; LoadUnitS1/LoadUnitS1.sv&#35;L462-L464,L495,L601; LoadUnitS1/MemTrigger.sv&#35;L143-L155; LoadUnitS1/NewLoadUnit.scala&#35;L654](../../LoadUnitS1/design__load-s1.md#4%3B%20LoadUnitS1%2FLoadUnitS1.sv%23L462-L464%2CL495%2CL601%3B%20LoadUnitS1%2FMemTrigger.sv%23L143-L155%3B%20LoadUnitS1%2FNewLoadUnit.scala%23L654) | deferred / S1-BP 来源冲突（文档 triggerAction==0 对 RTL action∈{0,A,1}），无独立 oracle。 | No matching call-phase candidates recorded | — |
| SC-EXC-FLAGS | S1-EXC / inferred | [LoadUnitS1/LoadUnitS1.sv&#35;L362,L371-L374,L487-L495,L525; LoadUnitS1/design&#95;&#95;load-s1.md&#35;4; LoadUnitS1/NewLoadUnit.scala&#35;L631-L634,L717-L720](../../LoadUnitS1/LoadUnitS1.sv#L362%2CL371-L374%2CL487-L495%2CL525%3B%20LoadUnitS1%2Fdesign__load-s1.md%234%3B%20LoadUnitS1%2FNewLoadUnit.scala%23L631-L634%2CL717-L720) | active | [C8](#case-8), [C37](#case-37) | PASS: 2 |
| SC-KILL-BOUNDARY | S1-KILL / inferred | [LoadUnitS1/LoadUnitS1.sv&#35;L330-L361,L450-L461; LoadUnitS1/design&#95;&#95;load-s1.md&#35;2; LoadUnitS1/NewLoadUnit.scala&#35;L593-L606](../../LoadUnitS1/LoadUnitS1.sv#L330-L361%2CL450-L461%3B%20LoadUnitS1%2Fdesign__load-s1.md%232%3B%20LoadUnitS1%2FNewLoadUnit.scala%23L593-L606) | active | [C38](#case-38), [C51](#case-51) | PASS: 2 |
| SC-KILL-REDIR | S1-KILL / inferred | [LoadUnitS1/LoadUnitS1.sv&#35;L330-L361,L450-L461; LoadUnitS1/design&#95;&#95;load-s1.md&#35;2; LoadUnitS1/NewLoadUnit.scala&#35;L593-L606](../../LoadUnitS1/LoadUnitS1.sv#L330-L361%2CL450-L461%3B%20LoadUnitS1%2Fdesign__load-s1.md%232%3B%20LoadUnitS1%2FNewLoadUnit.scala%23L593-L606) | active | [C12](#case-12) | PASS: 1 |
| SC-KILLPATH-COMB | S1-KILLPATH / inferred | [LoadUnitS1/LoadUnitS1.sv&#35;L375,L809-L822; LoadUnitS1/design&#95;&#95;load-s1.md&#35;5; LoadUnitS1/NewLoadUnit.scala&#35;L636,L758-L772](../../LoadUnitS1/LoadUnitS1.sv#L375%2CL809-L822%3B%20LoadUnitS1%2Fdesign__load-s1.md%235%3B%20LoadUnitS1%2FNewLoadUnit.scala%23L636%2CL758-L772) | active | [C15](#case-15), [C34](#case-34) | PASS: 2 |
| SC-KILLPATH-FWDKILL | S1-KILLPATH / inferred | [LoadUnitS1/LoadUnitS1.sv&#35;L375,L809-L822; LoadUnitS1/design&#95;&#95;load-s1.md&#35;5; LoadUnitS1/NewLoadUnit.scala&#35;L636,L758-L772](../../LoadUnitS1/LoadUnitS1.sv#L375%2CL809-L822%3B%20LoadUnitS1%2Fdesign__load-s1.md%235%3B%20LoadUnitS1%2FNewLoadUnit.scala%23L636%2CL758-L772) | deferred / 生成端口裁剪（OBS-FWDKILL）导致 mshr/tld forward kill 不可观察。 | No matching call-phase candidates recorded | — |
| SC-LEGAL-DOMAIN | S1-LEGAL / open | [LoadUnitS1/LoadUnitS1.sv&#35;L46-L314; LoadUnitS1/NewLoadUnit.scala&#35;L604-L606,L638,L755-L757,L798-L799; LoadUnitS1/design&#95;&#95;load-s1.md&#35;1,&#35;5](../../LoadUnitS1/LoadUnitS1.sv#L46-L314%3B%20LoadUnitS1%2FNewLoadUnit.scala%23L604-L606%2CL638%2CL755-L757%2CL798-L799%3B%20LoadUnitS1%2Fdesign__load-s1.md%231%2C%235) | deferred / S1-LEGAL 合法输入合同与断言强制性未确认，缺少独立依据。 | No matching call-phase candidates recorded | — |
| SC-LEGAL-READY | S1-LEGAL / open | [LoadUnitS1/LoadUnitS1.sv&#35;L46-L314; LoadUnitS1/NewLoadUnit.scala&#35;L604-L606,L638,L755-L757,L798-L799; LoadUnitS1/design&#95;&#95;load-s1.md&#35;1,&#35;5](../../LoadUnitS1/LoadUnitS1.sv#L46-L314%3B%20LoadUnitS1%2FNewLoadUnit.scala%23L604-L606%2CL638%2CL755-L757%2CL798-L799%3B%20LoadUnitS1%2Fdesign__load-s1.md%231%2C%235) | out-of-domain / 生成顶层无 ready/io.kill/mshr/tld forward kill 端口（OBS-READY/OBS-KILL-IN/OBS-FWDKILL），反压/停顿与外部 kill 属父层合同范围，本层不虚构完成义务。 | No matching call-phase candidates recorded | — |
| SC-META | S1-META / inferred | [LoadUnitS1/LoadUnitS1.sv&#35;L816-L830; LoadUnitS1/design&#95;&#95;load-s1.md&#35;8; LoadUnitS1/NewLoadUnit.scala&#35;L622-L628,L765-L780](../../LoadUnitS1/LoadUnitS1.sv#L816-L830%3B%20LoadUnitS1%2Fdesign__load-s1.md%238%3B%20LoadUnitS1%2FNewLoadUnit.scala%23L622-L628%2CL765-L780) | active | [C7](#case-7), [C27](#case-27), [C28](#case-28), [C39](#case-39) | PASS: 4 |
| SC-NUKE-CAUSE-MATCH | S1-NUKE-CAUSE / open | [LoadUnitS1/LoadUnitS1.sv&#35;L535-L578; LoadUnitS1/design&#95;&#95;load-s1.md&#35;7; LoadUnitS1/NewLoadUnit.scala&#35;L689-L700](../../LoadUnitS1/LoadUnitS1.sv#L535-L578%3B%20LoadUnitS1%2Fdesign__load-s1.md%237%3B%20LoadUnitS1%2FNewLoadUnit.scala%23L689-L700) | deferred / S1-NUKE-CAUSE 槽范围/S2Head matchType 冲突且缺独立定义。 | [C29](#case-29), [C36](#case-36) | PASS: 2 |
| SC-NUKE-FAST-MATCH | S1-NUKE-FAST / open | [LoadUnitS1/LoadUnitS1.sv&#35;L465-L468,L580-L597; LoadUnitS1/design&#95;&#95;load-s1.md&#35;7; LoadUnitS1/NewLoadUnit.scala&#35;L689-L700](../../LoadUnitS1/LoadUnitS1.sv#L465-L468%2CL580-L597%3B%20LoadUnitS1%2Fdesign__load-s1.md%237%3B%20LoadUnitS1%2FNewLoadUnit.scala%23L689-L700) | deferred / S1-NUKE-FAST 查询槽范围权威性未确认，缺少独立 oracle。 | [C30](#case-30), [C36](#case-36) | PASS: 2 |
| SC-PADDR-SELECT | S1-PADDR / inferred | [LoadUnitS1/LoadUnitS1.sv&#35;L368-L370,L525,L813-L818; LoadUnitS1/design&#95;&#95;load-s1.md&#35;3; LoadUnitS1/NewLoadUnit.scala&#35;L611-L628](../../LoadUnitS1/LoadUnitS1.sv#L368-L370%2CL525%2CL813-L818%3B%20LoadUnitS1%2Fdesign__load-s1.md%233%3B%20LoadUnitS1%2FNewLoadUnit.scala%23L611-L628) | active | [C9](#case-9) | PASS: 1 |
| SC-PERF | S1-PERF / inferred | [LoadUnitS1/LoadUnitS1.sv&#35;L446-L449,L603-L606,L879-L880; LoadUnitS1/design&#95;&#95;load-s1.md&#35;9; LoadUnitS1/NewLoadUnit.scala&#35;L811-L815](../../LoadUnitS1/LoadUnitS1.sv#L446-L449%2CL603-L606%2CL879-L880%3B%20LoadUnitS1%2Fdesign__load-s1.md%239%3B%20LoadUnitS1%2FNewLoadUnit.scala%23L811-L815) | active | [C40](#case-40), [C52](#case-52) | PASS: 2 |
| SC-PERF-WIDTH | S1-PERF / inferred | [LoadUnitS1/LoadUnitS1.sv&#35;L446-L449,L603-L606,L879-L880; LoadUnitS1/design&#95;&#95;load-s1.md&#35;9; LoadUnitS1/NewLoadUnit.scala&#35;L811-L815](../../LoadUnitS1/LoadUnitS1.sv#L446-L449%2CL603-L606%2CL879-L880%3B%20LoadUnitS1%2Fdesign__load-s1.md%239%3B%20LoadUnitS1%2FNewLoadUnit.scala%23L811-L815) | deferred / OBS-PERF 6 位计数语义未确认，缺少独立依据。 | No matching call-phase candidates recorded | — |
| SC-PIPEOUT-PASS | S1-PIPEOUT-PASS / inferred | [LoadUnitS1/LoadUnitS1.sv&#35;L482-L534,L749-L808; LoadUnitS1/NewLoadUnit.scala&#35;L705-L748](../../LoadUnitS1/LoadUnitS1.sv#L482-L534%2CL749-L808%3B%20LoadUnitS1%2FNewLoadUnit.scala%23L705-L748) | active | [C6](#case-6), [C41](#case-41) | PASS: 2 |
| SC-PREF | S1-PREF / inferred | [LoadUnitS1/LoadUnitS1.sv&#35;L317-L319,L874-L878; LoadUnitS1/design&#95;&#95;load-s1.md&#35;8; LoadUnitS1/NewLoadUnit.scala&#35;L584,L785-L788](../../LoadUnitS1/LoadUnitS1.sv#L317-L319%2CL874-L878%3B%20LoadUnitS1%2Fdesign__load-s1.md%238%3B%20LoadUnitS1%2FNewLoadUnit.scala%23L584%2CL785-L788) | active | [C10](#case-10), [C31](#case-31), [C42](#case-42) | PASS: 3 |
| SC-REDIR-PIPE | S1-REDIR-PIPE / inferred | [LoadUnitS1/LoadUnitS1.sv&#35;L450-L461,L469-L481; LoadUnitS1/design&#95;&#95;load-s1.md&#35;2; LoadUnitS1/NewLoadUnit.scala&#35;L604-L606](../../LoadUnitS1/LoadUnitS1.sv#L450-L461%2CL469-L481%3B%20LoadUnitS1%2Fdesign__load-s1.md%232%3B%20LoadUnitS1%2FNewLoadUnit.scala%23L604-L606) | active | [C43](#case-43), [C53](#case-53) | PASS: 2 |
| SC-REG | S1-REG / inferred | [LoadUnitS1/LoadUnitS1.sv&#35;L450-L461,L482-L602,L749-L808; LoadUnitS1/design&#95;&#95;load-s1.md&#35;9; LoadUnitS1/NewLoadUnit.scala&#35;L705-L748](../../LoadUnitS1/LoadUnitS1.sv#L450-L461%2CL482-L602%2CL749-L808%3B%20LoadUnitS1%2Fdesign__load-s1.md%239%3B%20LoadUnitS1%2FNewLoadUnit.scala%23L705-L748) | active | [C14](#case-14), [C50](#case-50) | PASS: 2 |
| SC-REPLAY | S1-REPLAY / inferred | [LoadUnitS1/LoadUnitS1.sv&#35;L363,L374,L376,L464,L600-L601; LoadUnitS1/design&#95;&#95;load-s1.md&#35;7; LoadUnitS1/NewLoadUnit.scala&#35;L684,L746](../../LoadUnitS1/LoadUnitS1.sv#L363%2CL374%2CL376%2CL464%2CL600-L601%3B%20LoadUnitS1%2Fdesign__load-s1.md%237%3B%20LoadUnitS1%2FNewLoadUnit.scala%23L684%2CL746) | active | [C54](#case-54) | PASS: 1 |
| SC-REPLAY-BP | S1-REPLAY / inferred | [LoadUnitS1/LoadUnitS1.sv&#35;L363,L374,L376,L464,L600-L601; LoadUnitS1/design&#95;&#95;load-s1.md&#35;7; LoadUnitS1/NewLoadUnit.scala&#35;L684,L746](../../LoadUnitS1/LoadUnitS1.sv#L363%2CL374%2CL376%2CL464%2CL600-L601%3B%20LoadUnitS1%2Fdesign__load-s1.md%237%3B%20LoadUnitS1%2FNewLoadUnit.scala%23L684%2CL746) | deferred / shouldFastReplay 的 bp 项依赖 open 的 S1-BP 定义，缺少独立 oracle。 | No matching call-phase candidates recorded | — |
| SC-RESET | S1-RESET / inferred | [LoadUnitS1/LoadUnitS1.sv&#35;L450-L461,L608-L706; LoadUnitS1/design&#95;&#95;load-s1.md&#35;9; LoadUnitS1/NewLoadUnit.scala&#35;L705](../../LoadUnitS1/LoadUnitS1.sv#L450-L461%2CL608-L706%3B%20LoadUnitS1%2Fdesign__load-s1.md%239%3B%20LoadUnitS1%2FNewLoadUnit.scala%23L705) | active | [C13](#case-13), [C35](#case-35) | PASS: 2 |
| SC-SPECIAL-REPLAY | S1-SPECIAL / open | [LoadUnitS1/design&#95;&#95;load-s1.md&#35;5; LoadUnitS1/LoadUnitS1.sv&#35;L364-L367,L375,L579,L810; LoadUnitS1/NewLoadUnit.scala&#35;L617,L636,L758](../../LoadUnitS1/design__load-s1.md#5%3B%20LoadUnitS1%2FLoadUnitS1.sv%23L364-L367%2CL375%2CL579%2CL810%3B%20LoadUnitS1%2FNewLoadUnit.scala%23L617%2CL636%2CL758) | deferred / S1-SPECIAL 文档与源码/RTL 冲突且缺 robHeadPtr 端口，无独立 oracle。 | [C32](#case-32) | PASS: 1 |
| SC-TAIL-ADDR-MASK | S1-TAIL / inferred | [LoadUnitS1/LoadUnitS1.sv&#35;L376-L386,L866-L868; LoadUnitS1/design&#95;&#95;load-s1.md&#35;6; LoadUnitS1/NewLoadUnit.scala&#35;L669-L682,L782-L783](../../LoadUnitS1/LoadUnitS1.sv#L376-L386%2CL866-L868%3B%20LoadUnitS1%2Fdesign__load-s1.md%236%3B%20LoadUnitS1%2FNewLoadUnit.scala%23L669-L682%2CL782-L783) | active | [C44](#case-44), [C55](#case-55) | PASS: 2 |
| SC-TAIL-META-GAP | S1-TAIL / inferred | [LoadUnitS1/LoadUnitS1.sv&#35;L376-L386,L866-L868; LoadUnitS1/design&#95;&#95;load-s1.md&#35;6; LoadUnitS1/NewLoadUnit.scala&#35;L669-L682,L782-L783](../../LoadUnitS1/LoadUnitS1.sv#L376-L386%2CL866-L868%3B%20LoadUnitS1%2Fdesign__load-s1.md%236%3B%20LoadUnitS1%2FNewLoadUnit.scala%23L669-L682%2CL782-L783) | deferred / 生成端口裁剪（OBS-TAIL-META）使 tail 身份/大小/noQuery 字段不可观察。 | No matching call-phase candidates recorded | — |
| SC-TAIL-PASS | S1-TAIL-PASS / inferred | [LoadUnitS1/LoadUnitS1.sv&#35;L832-L873; LoadUnitS1/design&#95;&#95;load-s1.md&#35;6; LoadUnitS1/NewLoadUnit.scala&#35;L669-L682](../../LoadUnitS1/LoadUnitS1.sv#L832-L873%3B%20LoadUnitS1%2Fdesign__load-s1.md%236%3B%20LoadUnitS1%2FNewLoadUnit.scala%23L669-L682) | active | [C45](#case-45), [C56](#case-56) | PASS: 2 |
| SC-TLB-MERGE | S1-TLB / inferred | [LoadUnitS1/LoadUnitS1.sv&#35;L362-L363,L522,L528-L533; LoadUnitS1/design&#95;&#95;load-s1.md&#35;3; LoadUnitS1/NewLoadUnit.scala&#35;L611-L629,L727-L737](../../LoadUnitS1/LoadUnitS1.sv#L362-L363%2CL522%2CL528-L533%3B%20LoadUnitS1%2Fdesign__load-s1.md%233%3B%20LoadUnitS1%2FNewLoadUnit.scala%23L611-L629%2CL727-L737) | active | [C11](#case-11), [C33](#case-33), [C46](#case-46) | PASS: 3 |
| SC-TLB-TRACE-RTL | S1-TLB / inferred | [LoadUnitS1/LoadUnitS1.sv&#35;L362-L363,L522,L528-L533; LoadUnitS1/design&#95;&#95;load-s1.md&#35;3; LoadUnitS1/NewLoadUnit.scala&#35;L611-L629,L727-L737](../../LoadUnitS1/LoadUnitS1.sv#L362-L363%2CL522%2CL528-L533%3B%20LoadUnitS1%2Fdesign__load-s1.md%233%3B%20LoadUnitS1%2FNewLoadUnit.scala%23L611-L629%2CL727-L737) | deferred / 生成端口裁剪（OBS-TRACERTL）导致该配置分支无法激励与观察；需父层提供 traceRTL 合同或确认不属本层范围。 | No matching call-phase candidates recorded | — |
| SC-TLBREQKILL-EXT | S1-TLBREQKILL / open | [LoadUnitS1/design&#95;&#95;load-s1.md&#35;5; LoadUnitS1/LoadUnitS1.sv&#35;L809-L812; LoadUnitS1/NewLoadUnit.scala&#35;L615-L616,L758](../../LoadUnitS1/design__load-s1.md#5%3B%20LoadUnitS1%2FLoadUnitS1.sv%23L809-L812%3B%20LoadUnitS1%2FNewLoadUnit.scala%23L615-L616%2CL758) | deferred / S1-TLBREQKILL 扩展项的权威性与编码未确认，缺少独立 oracle。 | No matching call-phase candidates recorded | — |
| SC-TRIG-CHAIN | S1-TRIG / inferred | [LoadUnitS1/LoadUnitS1.sv&#35;L462-L464,L496,L707-L748; LoadUnitS1/MemTrigger.sv&#35;L44-L156; LoadUnitS1/design&#95;&#95;load-s1.md&#35;4; LoadUnitS1/NewLoadUnit.scala&#35;L643-L654](../../LoadUnitS1/LoadUnitS1.sv#L462-L464%2CL496%2CL707-L748%3B%20LoadUnitS1%2FMemTrigger.sv%23L44-L156%3B%20LoadUnitS1%2Fdesign__load-s1.md%234%3B%20LoadUnitS1%2FNewLoadUnit.scala%23L643-L654) | active | [C36](#case-36), [C47](#case-47), [C57](#case-57) | PASS: 3 |
| SC-TRIG-SCALAR | S1-TRIG / inferred | [LoadUnitS1/LoadUnitS1.sv&#35;L462-L464,L496,L707-L748; LoadUnitS1/MemTrigger.sv&#35;L44-L156; LoadUnitS1/design&#95;&#95;load-s1.md&#35;4; LoadUnitS1/NewLoadUnit.scala&#35;L643-L654](../../LoadUnitS1/LoadUnitS1.sv#L462-L464%2CL496%2CL707-L748%3B%20LoadUnitS1%2FMemTrigger.sv%23L44-L156%3B%20LoadUnitS1%2Fdesign__load-s1.md%234%3B%20LoadUnitS1%2FNewLoadUnit.scala%23L643-L654) | active | [C48](#case-48), [C58](#case-58) | PASS: 2 |
| SC-TRIG-UNKNOWN | S1-TRIG / inferred | [LoadUnitS1/LoadUnitS1.sv&#35;L462-L464,L496,L707-L748; LoadUnitS1/MemTrigger.sv&#35;L44-L156; LoadUnitS1/design&#95;&#95;load-s1.md&#35;4; LoadUnitS1/NewLoadUnit.scala&#35;L643-L654](../../LoadUnitS1/LoadUnitS1.sv#L462-L464%2CL496%2CL707-L748%3B%20LoadUnitS1%2FMemTrigger.sv%23L44-L156%3B%20LoadUnitS1%2Fdesign__load-s1.md%234%3B%20LoadUnitS1%2FNewLoadUnit.scala%23L643-L654) | deferred / matchType=1 与非法 chain 组合属于未确认合法输入域（S1-LEGAL/S1-TRIG），缺少独立依据和 producer 可达性确认。 | No matching call-phase candidates recorded | — |
| SC-TRIG-VEC-PORT | S1-TRIG / inferred | [LoadUnitS1/LoadUnitS1.sv&#35;L462-L464,L496,L707-L748; LoadUnitS1/MemTrigger.sv&#35;L44-L156; LoadUnitS1/design&#95;&#95;load-s1.md&#35;4; LoadUnitS1/NewLoadUnit.scala&#35;L643-L654](../../LoadUnitS1/LoadUnitS1.sv#L462-L464%2CL496%2CL707-L748%3B%20LoadUnitS1%2FMemTrigger.sv%23L44-L156%3B%20LoadUnitS1%2Fdesign__load-s1.md%234%3B%20LoadUnitS1%2FNewLoadUnit.scala%23L643-L654) | deferred / 生成端口裁剪（OBS-VEC）使向量触发偏移/掩码不可观察且缺少独立 MemTrigger 合同。 | No matching call-phase candidates recorded | — |
| SC-TRIG-VECTOR | S1-TRIG / inferred | [LoadUnitS1/LoadUnitS1.sv&#35;L462-L464,L496,L707-L748; LoadUnitS1/MemTrigger.sv&#35;L44-L156; LoadUnitS1/design&#95;&#95;load-s1.md&#35;4; LoadUnitS1/NewLoadUnit.scala&#35;L643-L654](../../LoadUnitS1/LoadUnitS1.sv#L462-L464%2CL496%2CL707-L748%3B%20LoadUnitS1%2FMemTrigger.sv%23L44-L156%3B%20LoadUnitS1%2Fdesign__load-s1.md%234%3B%20LoadUnitS1%2FNewLoadUnit.scala%23L643-L654) | active | [C49](#case-49), [C59](#case-59) | PASS: 2 |

### Bug / issue records

Failed case count: 0. Current-run issue record count: 0. Independent root-cause count: not established. Each current failure needs its own CASE report.

### Detailed cases

Look up the exact nodeid in [cases.json](../results/20261226T061458Z-ddfad379/cases.json) for full phase fields, capture text and truncation counts. Scenario tags refer to the planned contracts above. Implementation status, accepted stimulus, actual comparisons and per-UID completion are not established by this run receipt. Captured messages are not parsed into comparisons, completion or effective seed evidence. Waveform links do not prove analysis or continued file availability.

<a id="case-1"></a>

<details><summary>C1 · PASS · tests/test&#95;api&#95;selftest.py::test&#95;api&#95;cancelled&#95;lifecycle&#95;and&#95;payload&#95;write</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 101284; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 78d78550313fd779b9c2d9b1f66b2ee6a4c533dba6806eeaab2bae265cf7c007

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024281127844005823 | not recorded |
| call | passed | 0.01347095612436533 | not recorded |
| teardown | passed | 0.03197663789615035 | not recorded |

</details>

<a id="case-2"></a>

<details><summary>C2 · PASS · tests/test&#95;api&#95;selftest.py::test&#95;api&#95;idle&#95;drain&#95;and&#95;payload&#95;hold</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 101284; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 78d78550313fd779b9c2d9b1f66b2ee6a4c533dba6806eeaab2bae265cf7c007

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02530712611041963 | not recorded |
| call | passed | 0.01654015900567174 | not recorded |
| teardown | passed | 0.032644945895299315 | not recorded |

</details>

<a id="case-3"></a>

<details><summary>C3 · PASS · tests/test&#95;api&#95;selftest.py::test&#95;api&#95;minimal&#95;offer&#95;lifecycle&#95;and&#95;finish</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 101284; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 78d78550313fd779b9c2d9b1f66b2ee6a4c533dba6806eeaab2bae265cf7c007

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024498549988493323 | not recorded |
| call | passed | 0.013571436982601881 | not recorded |
| teardown | passed | 0.03230490302667022 | not recorded |

</details>

<a id="case-4"></a>

<details><summary>C4 · PASS · tests/test&#95;api&#95;selftest.py::test&#95;api&#95;rejects&#95;illegal&#95;domain&#95;and&#95;conflicting&#95;requests</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 101284; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 78d78550313fd779b9c2d9b1f66b2ee6a4c533dba6806eeaab2bae265cf7c007

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0337892749812454 | not recorded |
| call | passed | 0.011381868971511722 | not recorded |
| teardown | passed | 0.033307981910184026 | not recorded |

</details>

<a id="case-5"></a>

<details><summary>C5 · PASS · tests/test&#95;api&#95;selftest.py::test&#95;api&#95;transaction&#95;field&#95;validation</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00030088494531810284 | not recorded |
| call | passed | 0.0005104870069772005 | not recorded |
| teardown | passed | 0.00014229211956262589 | not recorded |

</details>

<a id="case-6"></a>

<details><summary>C6 · PASS · tests/test&#95;basic&#95;api&#95;functional.py::test&#95;api&#95;minimal&#95;noquery&#95;pipeout&#95;passthrough</summary>

- selftest: false; roles: api; scenario tags: SC-PIPEOUT-PASS
- declared_native_seed: 101284; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 78d78550313fd779b9c2d9b1f66b2ee6a4c533dba6806eeaab2bae265cf7c007
- Waveform: [results/20261226T061458Z-ddfad379/waveforms/main/dut-0.fst](../results/20261226T061458Z-ddfad379/waveforms/main/dut-0.fst); DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.04949708911590278 | not recorded |
| call | passed | 0.022785450099036098 | not recorded |
| teardown | passed | 0.0412380350753665 | not recorded |

</details>

<a id="case-7"></a>

<details><summary>C7 · PASS · tests/test&#95;basic&#95;api&#95;functional.py::test&#95;api&#95;noquery&#95;datapath&#95;meta&#95;mapping</summary>

- selftest: false; roles: api; scenario tags: SC-META
- declared_native_seed: 101284; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 78d78550313fd779b9c2d9b1f66b2ee6a4c533dba6806eeaab2bae265cf7c007
- Waveform: [results/20261226T061458Z-ddfad379/waveforms/main/dut-4.fst](../results/20261226T061458Z-ddfad379/waveforms/main/dut-4.fst); DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026788298971951008 | not recorded |
| call | passed | 0.022528902860358357 | not recorded |
| teardown | passed | 0.04024390107952058 | not recorded |

</details>

<a id="case-8"></a>

<details><summary>C8 · PASS · tests/test&#95;basic&#95;api&#95;functional.py::test&#95;api&#95;noquery&#95;exception&#95;bits&#95;and&#95;tail&#95;subset</summary>

- selftest: false; roles: api; scenario tags: SC-EXC-FLAGS
- declared_native_seed: 101284; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 78d78550313fd779b9c2d9b1f66b2ee6a4c533dba6806eeaab2bae265cf7c007
- Waveform: [results/20261226T061458Z-ddfad379/waveforms/main/dut-3.fst](../results/20261226T061458Z-ddfad379/waveforms/main/dut-3.fst); DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026788641000166535 | not recorded |
| call | passed | 0.022524175001308322 | not recorded |
| teardown | passed | 0.04010838596150279 | not recorded |

</details>

<a id="case-9"></a>

<details><summary>C9 · PASS · tests/test&#95;basic&#95;api&#95;functional.py::test&#95;api&#95;noquery&#95;paddr&#95;selection&#95;outputs</summary>

- selftest: false; roles: api; scenario tags: SC-PADDR-SELECT
- declared_native_seed: 101284; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 78d78550313fd779b9c2d9b1f66b2ee6a4c533dba6806eeaab2bae265cf7c007
- Waveform: [results/20261226T061458Z-ddfad379/waveforms/main/dut-1.fst](../results/20261226T061458Z-ddfad379/waveforms/main/dut-1.fst); DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02641150401905179 | not recorded |
| call | passed | 0.022391826147213578 | not recorded |
| teardown | passed | 0.039298397954553366 | not recorded |

</details>

<a id="case-10"></a>

<details><summary>C10 · PASS · tests/test&#95;basic&#95;api&#95;functional.py::test&#95;api&#95;noquery&#95;prefetch&#95;outputs</summary>

- selftest: false; roles: api; scenario tags: SC-PREF
- declared_native_seed: 101284; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 78d78550313fd779b9c2d9b1f66b2ee6a4c533dba6806eeaab2bae265cf7c007
- Waveform: [results/20261226T061458Z-ddfad379/waveforms/main/dut-5.fst](../results/20261226T061458Z-ddfad379/waveforms/main/dut-5.fst); DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02875227900221944 | not recorded |
| call | passed | 0.022825459018349648 | not recorded |
| teardown | passed | 0.03998279292136431 | not recorded |

</details>

<a id="case-11"></a>

<details><summary>C11 · PASS · tests/test&#95;basic&#95;api&#95;functional.py::test&#95;api&#95;noquery&#95;tlb&#95;fields&#95;passthrough</summary>

- selftest: false; roles: api; scenario tags: SC-TLB-MERGE
- declared_native_seed: 101284; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 78d78550313fd779b9c2d9b1f66b2ee6a4c533dba6806eeaab2bae265cf7c007
- Waveform: [results/20261226T061458Z-ddfad379/waveforms/main/dut-2.fst](../results/20261226T061458Z-ddfad379/waveforms/main/dut-2.fst); DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026546387933194637 | not recorded |
| call | passed | 0.022468676092103124 | not recorded |
| teardown | passed | 0.039408707059919834 | not recorded |

</details>

<a id="case-12"></a>

<details><summary>C12 · PASS · tests/test&#95;basic&#95;api&#95;functional.py::test&#95;api&#95;redirect&#95;kill&#95;cancels&#95;offer&#95;but&#95;writes&#95;payload</summary>

- selftest: false; roles: api; scenario tags: SC-KILL-REDIR
- declared_native_seed: 101284; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 78d78550313fd779b9c2d9b1f66b2ee6a4c533dba6806eeaab2bae265cf7c007
- Waveform: [results/20261226T061458Z-ddfad379/waveforms/main/dut-8.fst](../results/20261226T061458Z-ddfad379/waveforms/main/dut-8.fst); DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026538493810221553 | not recorded |
| call | passed | 0.022525961976498365 | not recorded |
| teardown | passed | 0.03964307997375727 | not recorded |

</details>

<a id="case-13"></a>

<details><summary>C13 · PASS · tests/test&#95;basic&#95;api&#95;functional.py::test&#95;api&#95;reset&#95;clears&#95;valids&#95;preserves&#95;payload</summary>

- selftest: false; roles: api; scenario tags: SC-RESET
- declared_native_seed: 101284; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 78d78550313fd779b9c2d9b1f66b2ee6a4c533dba6806eeaab2bae265cf7c007
- Waveform: [results/20261226T061458Z-ddfad379/waveforms/main/dut-9.fst](../results/20261226T061458Z-ddfad379/waveforms/main/dut-9.fst); DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027050396893173456 | not recorded |
| call | passed | 0.034496734850108624 | not recorded |
| teardown | passed | 0.042718705954030156 | not recorded |

</details>

<a id="case-14"></a>

<details><summary>C14 · PASS · tests/test&#95;basic&#95;api&#95;functional.py::test&#95;api&#95;valid&#95;idle&#95;valid&#95;register&#95;timing</summary>

- selftest: false; roles: api; scenario tags: SC-REG
- declared_native_seed: 101284; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 78d78550313fd779b9c2d9b1f66b2ee6a4c533dba6806eeaab2bae265cf7c007
- Waveform: [results/20261226T061458Z-ddfad379/waveforms/main/dut-6.fst](../results/20261226T061458Z-ddfad379/waveforms/main/dut-6.fst); DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02722821617498994 | not recorded |
| call | passed | 0.026718154083937407 | not recorded |
| teardown | passed | 0.039981554960832 | not recorded |

</details>

<a id="case-15"></a>

<details><summary>C15 · PASS · tests/test&#95;basic&#95;api&#95;functional.py::test&#95;api&#95;valid&#95;killpath&#95;comb&#95;and&#95;idle&#95;kills</summary>

- selftest: false; roles: api; scenario tags: SC-KILLPATH-COMB
- declared_native_seed: 101284; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 78d78550313fd779b9c2d9b1f66b2ee6a4c533dba6806eeaab2bae265cf7c007
- Waveform: [results/20261226T061458Z-ddfad379/waveforms/main/dut-7.fst](../results/20261226T061458Z-ddfad379/waveforms/main/dut-7.fst); DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026883355807513 | not recorded |
| call | passed | 0.02395073790103197 | not recorded |
| teardown | passed | 0.03990006586536765 | not recorded |

</details>

<a id="case-16"></a>

<details><summary>C16 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;bundle&#95;binds&#95;every&#95;exported&#95;port&#95;once</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 101284; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 78d78550313fd779b9c2d9b1f66b2ee6a4c533dba6806eeaab2bae265cf7c007

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.020702301058918238 | not recorded |
| call | passed | 0.004799491027370095 | not recorded |
| teardown | passed | 0.03074331395328045 | not recorded |

</details>

<a id="case-17"></a>

<details><summary>C17 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;bundle&#95;drive&#95;rejects&#95;missing&#95;fields&#95;and&#95;outputs</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 101284; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 78d78550313fd779b9c2d9b1f66b2ee6a4c533dba6806eeaab2bae265cf7c007

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02065951400436461 | not recorded |
| call | passed | 0.0029497279319912195 | not recorded |
| teardown | passed | 0.03064724593423307 | not recorded |

</details>

<a id="case-18"></a>

<details><summary>C18 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;bundle&#95;rejects&#95;missing&#95;wrong&#95;width&#95;and&#95;wrong&#95;direction</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 101284; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 78d78550313fd779b9c2d9b1f66b2ee6a4c533dba6806eeaab2bae265cf7c007

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02068963716737926 | not recorded |
| call | passed | 0.0018557452131062746 | not recorded |
| teardown | passed | 0.461479505058378 | not recorded |

</details>

<a id="case-19"></a>

<details><summary>C19 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;ownership&#95;rejects&#95;duplicate&#95;and&#95;cross&#95;owner&#95;claims</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 101284; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 78d78550313fd779b9c2d9b1f66b2ee6a4c533dba6806eeaab2bae265cf7c007

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.021269629942253232 | not recorded |
| call | passed | 0.0030303129460662603 | not recorded |
| teardown | passed | 0.031269267899915576 | not recorded |

</details>

<a id="case-20"></a>

<details><summary>C20 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;checker&#95;detects&#95;wrong&#95;expected&#95;field</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 101284; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 78d78550313fd779b9c2d9b1f66b2ee6a4c533dba6806eeaab2bae265cf7c007

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.025369764072820544 | not recorded |
| call | passed | 0.013601093087345362 | not recorded |
| teardown | passed | 0.033621442038565874 | not recorded |

</details>

<a id="case-21"></a>

<details><summary>C21 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;checker&#95;finish&#95;rejects&#95;outstanding&#95;obligation</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00015701120719313622 | not recorded |
| call | passed | 0.0002148868516087532 | not recorded |
| teardown | passed | 0.00029298686422407627 | not recorded |

</details>

<a id="case-22"></a>

<details><summary>C22 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;checker&#95;rejects&#95;duplicate&#95;uid&#95;and&#95;unexpected&#95;response</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 101284; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 78d78550313fd779b9c2d9b1f66b2ee6a4c533dba6806eeaab2bae265cf7c007

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024887369014322758 | not recorded |
| call | passed | 0.013453803956508636 | not recorded |
| teardown | passed | 0.03328561596572399 | not recorded |

</details>

<a id="case-23"></a>

<details><summary>C23 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;driver&#95;rejects&#95;bad&#95;shapes&#95;and&#95;output&#95;drive</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 101284; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 78d78550313fd779b9c2d9b1f66b2ee6a4c533dba6806eeaab2bae265cf7c007

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024500277126207948 | not recorded |
| call | passed | 0.013684320030733943 | not recorded |
| teardown | passed | 0.03302429406903684 | not recorded |

</details>

<a id="case-24"></a>

<details><summary>C24 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;finish&#95;never&#95;advances&#95;or&#95;clears&#95;debt</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 101284; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 78d78550313fd779b9c2d9b1f66b2ee6a4c533dba6806eeaab2bae265cf7c007

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024899030104279518 | not recorded |
| call | passed | 0.013275132980197668 | not recorded |
| teardown | passed | 0.03306328202597797 | not recorded |

</details>

<a id="case-25"></a>

<details><summary>C25 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;idle&#95;hold&#95;and&#95;cancelled&#95;obligation</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 101284; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 78d78550313fd779b9c2d9b1f66b2ee6a4c533dba6806eeaab2bae265cf7c007

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.025453389156609774 | not recorded |
| call | passed | 0.019002484856173396 | not recorded |
| teardown | passed | 0.03580861003138125 | not recorded |

</details>

<a id="case-26"></a>

<details><summary>C26 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;reset&#95;and&#95;single&#95;cycle&#95;sampling</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 101284; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 78d78550313fd779b9c2d9b1f66b2ee6a4c533dba6806eeaab2bae265cf7c007

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02464975998736918 | not recorded |
| call | passed | 0.013080772943794727 | not recorded |
| teardown | passed | 0.032525843009352684 | not recorded |

</details>

<a id="case-27"></a>

<details><summary>C27 · PASS · tests/test&#95;functional&#95;coverage&#95;refine.py::test&#95;refine&#95;meta&#95;bank&#95;offset&#95;nibbles</summary>

- selftest: false; roles: api; scenario tags: SC-META
- declared_native_seed: 101284; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 78d78550313fd779b9c2d9b1f66b2ee6a4c533dba6806eeaab2bae265cf7c007
- Waveform: [results/20261226T061458Z-ddfad379/waveforms/main/dut-11.fst](../results/20261226T061458Z-ddfad379/waveforms/main/dut-11.fst); DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027032484067603946 | not recorded |
| call | passed | 0.05047052586451173 | not recorded |
| teardown | passed | 0.040388375986367464 | not recorded |

</details>

<a id="case-28"></a>

<details><summary>C28 · PASS · tests/test&#95;functional&#95;coverage&#95;refine.py::test&#95;refine&#95;meta&#95;uncache&#95;mmio&#95;replay</summary>

- selftest: false; roles: api; scenario tags: SC-META
- declared_native_seed: 101284; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 78d78550313fd779b9c2d9b1f66b2ee6a4c533dba6806eeaab2bae265cf7c007
- Waveform: [results/20261226T061458Z-ddfad379/waveforms/main/dut-12.fst](../results/20261226T061458Z-ddfad379/waveforms/main/dut-12.fst); DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02749153901822865 | not recorded |
| call | passed | 0.024173540994524956 | not recorded |
| teardown | passed | 0.04121930617839098 | not recorded |

</details>

<a id="case-29"></a>

<details><summary>C29 · PASS · tests/test&#95;functional&#95;coverage&#95;refine.py::test&#95;refine&#95;nuke&#95;cause&#95;observation</summary>

- selftest: false; roles: api; scenario tags: SC-NUKE-CAUSE-MATCH
- declared_native_seed: 101284; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 78d78550313fd779b9c2d9b1f66b2ee6a4c533dba6806eeaab2bae265cf7c007
- Waveform: [results/20261226T061458Z-ddfad379/waveforms/main/dut-16.fst](../results/20261226T061458Z-ddfad379/waveforms/main/dut-16.fst); DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027669612085446715 | not recorded |
| call | passed | 0.03582333493977785 | not recorded |
| teardown | passed | 0.04342200793325901 | not recorded |

</details>

<a id="case-30"></a>

<details><summary>C30 · PASS · tests/test&#95;functional&#95;coverage&#95;refine.py::test&#95;refine&#95;nuke&#95;fast&#95;replay&#95;observation</summary>

- selftest: false; roles: api; scenario tags: SC-NUKE-FAST-MATCH
- declared_native_seed: 101284; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 78d78550313fd779b9c2d9b1f66b2ee6a4c533dba6806eeaab2bae265cf7c007
- Waveform: [results/20261226T061458Z-ddfad379/waveforms/main/dut-17.fst](../results/20261226T061458Z-ddfad379/waveforms/main/dut-17.fst); DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027794088935479522 | not recorded |
| call | passed | 0.02333227195776999 | not recorded |
| teardown | passed | 0.4934274619445205 | not recorded |

</details>

<a id="case-31"></a>

<details><summary>C31 · PASS · tests/test&#95;functional&#95;coverage&#95;refine.py::test&#95;refine&#95;pref&#95;entrance&#95;and&#95;pft&#95;bins</summary>

- selftest: false; roles: api; scenario tags: SC-PREF
- declared_native_seed: 101284; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 78d78550313fd779b9c2d9b1f66b2ee6a4c533dba6806eeaab2bae265cf7c007
- Waveform: [results/20261226T061458Z-ddfad379/waveforms/main/dut-13.fst](../results/20261226T061458Z-ddfad379/waveforms/main/dut-13.fst); DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027697118930518627 | not recorded |
| call | passed | 0.03112730593420565 | not recorded |
| teardown | passed | 0.04169175494462252 | not recorded |

</details>

<a id="case-32"></a>

<details><summary>C32 · PASS · tests/test&#95;functional&#95;coverage&#95;refine.py::test&#95;refine&#95;special&#95;mode&#95;observation</summary>

- selftest: false; roles: api; scenario tags: SC-SPECIAL-REPLAY
- declared_native_seed: 101284; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 78d78550313fd779b9c2d9b1f66b2ee6a4c533dba6806eeaab2bae265cf7c007
- Waveform: [results/20261226T061458Z-ddfad379/waveforms/main/dut-15.fst](../results/20261226T061458Z-ddfad379/waveforms/main/dut-15.fst); DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.028026053914800286 | not recorded |
| call | passed | 0.023508019978180528 | not recorded |
| teardown | passed | 0.041457117069512606 | not recorded |

</details>

<a id="case-33"></a>

<details><summary>C33 · PASS · tests/test&#95;functional&#95;coverage&#95;refine.py::test&#95;refine&#95;tlb&#95;pbmt&#95;one&#95;and&#95;two</summary>

- selftest: false; roles: api; scenario tags: SC-TLB-MERGE
- declared_native_seed: 101284; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 78d78550313fd779b9c2d9b1f66b2ee6a4c533dba6806eeaab2bae265cf7c007
- Waveform: [results/20261226T061458Z-ddfad379/waveforms/main/dut-10.fst](../results/20261226T061458Z-ddfad379/waveforms/main/dut-10.fst); DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.029904191847890615 | not recorded |
| call | passed | 0.026993399020284414 | not recorded |
| teardown | passed | 0.04070897097699344 | not recorded |

</details>

<a id="case-34"></a>

<details><summary>C34 · PASS · tests/test&#95;functional&#95;coverage&#95;refine.py::test&#95;refine&#95;tlbreqkill&#95;fastmiss&#95;input&#95;bin</summary>

- selftest: false; roles: api; scenario tags: SC-KILLPATH-COMB
- declared_native_seed: 101284; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 78d78550313fd779b9c2d9b1f66b2ee6a4c533dba6806eeaab2bae265cf7c007
- Waveform: [results/20261226T061458Z-ddfad379/waveforms/main/dut-14.fst](../results/20261226T061458Z-ddfad379/waveforms/main/dut-14.fst); DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0274020719807595 | not recorded |
| call | passed | 0.023149779997766018 | not recorded |
| teardown | passed | 0.07803012104704976 | not recorded |

</details>

<a id="case-35"></a>

<details><summary>C35 · PASS · tests/test&#95;native&#95;coverage&#95;toggle.py::test&#95;native&#95;reset&#95;init&#95;else&#95;branch</summary>

- selftest: false; roles: api; scenario tags: SC-RESET
- declared_native_seed: 101284; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 78d78550313fd779b9c2d9b1f66b2ee6a4c533dba6806eeaab2bae265cf7c007
- Waveform: [results/20261226T061458Z-ddfad379/waveforms/main/dut-19.fst](../results/20261226T061458Z-ddfad379/waveforms/main/dut-19.fst); DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02789870393462479 | not recorded |
| call | passed | 0.02697100304067135 | not recorded |
| teardown | passed | 0.04062626603990793 | not recorded |

</details>

<a id="case-36"></a>

<details><summary>C36 · PASS · tests/test&#95;native&#95;coverage&#95;toggle.py::test&#95;native&#95;toggle&#95;trigger&#95;lq&#95;nuke&#95;inputs</summary>

- selftest: false; roles: api; scenario tags: SC-NUKE-CAUSE-MATCH, SC-NUKE-FAST-MATCH, SC-TRIG-CHAIN
- declared_native_seed: 101284; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 78d78550313fd779b9c2d9b1f66b2ee6a4c533dba6806eeaab2bae265cf7c007
- Waveform: [results/20261226T061458Z-ddfad379/waveforms/main/dut-18.fst](../results/20261226T061458Z-ddfad379/waveforms/main/dut-18.fst); DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027828182093799114 | not recorded |
| call | passed | 0.027588059892877936 | not recorded |
| teardown | passed | 0.04270402202382684 | not recorded |

</details>

<a id="case-37"></a>

<details><summary>C37 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;exception&#95;flags&#95;and&#95;tail&#95;subset</summary>

- selftest: false; roles: random; scenario tags: SC-EXC-FLAGS
- declared_native_seed: 101284; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 78d78550313fd779b9c2d9b1f66b2ee6a4c533dba6806eeaab2bae265cf7c007
- Waveform: [results/20261226T061458Z-ddfad379/waveforms/main/dut-23.fst](../results/20261226T061458Z-ddfad379/waveforms/main/dut-23.fst); DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.028790885116904974 | not recorded |
| call | passed | 0.09987675095908344 | not recorded |
| teardown | passed | 0.04197155707515776 | not recorded |

</details>

<a id="case-38"></a>

<details><summary>C38 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;kill&#95;boundary&#95;sequence</summary>

- selftest: false; roles: random; scenario tags: SC-KILL-BOUNDARY
- declared_native_seed: 101284; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 78d78550313fd779b9c2d9b1f66b2ee6a4c533dba6806eeaab2bae265cf7c007
- Waveform: [results/20261226T061458Z-ddfad379/waveforms/main/dut-20.fst](../results/20261226T061458Z-ddfad379/waveforms/main/dut-20.fst); DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027376529993489385 | not recorded |
| call | passed | 0.115089031169191 | not recorded |
| teardown | passed | 0.04383900691755116 | not recorded |

</details>

<a id="case-39"></a>

<details><summary>C39 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;meta&#95;mapping</summary>

- selftest: false; roles: random; scenario tags: SC-META
- declared_native_seed: 101284; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 78d78550313fd779b9c2d9b1f66b2ee6a4c533dba6806eeaab2bae265cf7c007
- Waveform: [results/20261226T061458Z-ddfad379/waveforms/main/dut-29.fst](../results/20261226T061458Z-ddfad379/waveforms/main/dut-29.fst); DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026775182923302054 | not recorded |
| call | passed | 0.0996891469694674 | not recorded |
| teardown | passed | 0.041428709868341684 | not recorded |

</details>

<a id="case-40"></a>

<details><summary>C40 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;perf&#95;shift&#95;sequence</summary>

- selftest: false; roles: random; scenario tags: SC-PERF
- declared_native_seed: 101284; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 78d78550313fd779b9c2d9b1f66b2ee6a4c533dba6806eeaab2bae265cf7c007
- Waveform: [results/20261226T061458Z-ddfad379/waveforms/main/dut-33.fst](../results/20261226T061458Z-ddfad379/waveforms/main/dut-33.fst); DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.036988914012908936 | not recorded |
| call | passed | 0.13896768004633486 | not recorded |
| teardown | passed | 0.5829845510888845 | not recorded |

</details>

<a id="case-41"></a>

<details><summary>C41 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;pipeout&#95;passthrough&#95;fields</summary>

- selftest: false; roles: random; scenario tags: SC-PIPEOUT-PASS
- declared_native_seed: 101284; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 78d78550313fd779b9c2d9b1f66b2ee6a4c533dba6806eeaab2bae265cf7c007
- Waveform: [results/20261226T061458Z-ddfad379/waveforms/main/dut-31.fst](../results/20261226T061458Z-ddfad379/waveforms/main/dut-31.fst); DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027558437082916498 | not recorded |
| call | passed | 0.09991115098819137 | not recorded |
| teardown | passed | 0.04207399394363165 | not recorded |

</details>

<a id="case-42"></a>

<details><summary>C42 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;prefetch&#95;encoding&#95;combinations</summary>

- selftest: false; roles: random; scenario tags: SC-PREF
- declared_native_seed: 101284; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 78d78550313fd779b9c2d9b1f66b2ee6a4c533dba6806eeaab2bae265cf7c007
- Waveform: [results/20261226T061458Z-ddfad379/waveforms/main/dut-30.fst](../results/20261226T061458Z-ddfad379/waveforms/main/dut-30.fst); DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02699464582838118 | not recorded |
| call | passed | 0.09868699708022177 | not recorded |
| teardown | passed | 0.041683618910610676 | not recorded |

</details>

<a id="case-43"></a>

<details><summary>C43 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;redirect&#95;pipeline&#95;sequence</summary>

- selftest: false; roles: random; scenario tags: SC-REDIR-PIPE
- declared_native_seed: 101284; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 78d78550313fd779b9c2d9b1f66b2ee6a4c533dba6806eeaab2bae265cf7c007
- Waveform: [results/20261226T061458Z-ddfad379/waveforms/main/dut-21.fst](../results/20261226T061458Z-ddfad379/waveforms/main/dut-21.fst); DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027994535164907575 | not recorded |
| call | passed | 0.10429702885448933 | not recorded |
| teardown | passed | 0.042507636826485395 | not recorded |

</details>

<a id="case-44"></a>

<details><summary>C44 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;tail&#95;address&#95;mask</summary>

- selftest: false; roles: random; scenario tags: SC-TAIL-ADDR-MASK
- declared_native_seed: 101284; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 78d78550313fd779b9c2d9b1f66b2ee6a4c533dba6806eeaab2bae265cf7c007
- Waveform: [results/20261226T061458Z-ddfad379/waveforms/main/dut-27.fst](../results/20261226T061458Z-ddfad379/waveforms/main/dut-27.fst); DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.028134357184171677 | not recorded |
| call | passed | 0.11419381690211594 | not recorded |
| teardown | passed | 0.041807461995631456 | not recorded |

</details>

<a id="case-45"></a>

<details><summary>C45 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;tail&#95;passthrough&#95;fields</summary>

- selftest: false; roles: random; scenario tags: SC-TAIL-PASS
- declared_native_seed: 101284; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 78d78550313fd779b9c2d9b1f66b2ee6a4c533dba6806eeaab2bae265cf7c007
- Waveform: [results/20261226T061458Z-ddfad379/waveforms/main/dut-28.fst](../results/20261226T061458Z-ddfad379/waveforms/main/dut-28.fst); DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02693432616069913 | not recorded |
| call | passed | 0.08265196299180388 | not recorded |
| teardown | passed | 0.04244029591791332 | not recorded |

</details>

<a id="case-46"></a>

<details><summary>C46 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;tlb&#95;merge&#95;fields</summary>

- selftest: false; roles: random; scenario tags: SC-TLB-MERGE
- declared_native_seed: 101284; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 78d78550313fd779b9c2d9b1f66b2ee6a4c533dba6806eeaab2bae265cf7c007
- Waveform: [results/20261226T061458Z-ddfad379/waveforms/main/dut-22.fst](../results/20261226T061458Z-ddfad379/waveforms/main/dut-22.fst); DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.028032590867951512 | not recorded |
| call | passed | 0.10413987003266811 | not recorded |
| teardown | passed | 0.04539355309680104 | not recorded |

</details>

<a id="case-47"></a>

<details><summary>C47 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;trigger&#95;chain&#95;combinations</summary>

- selftest: false; roles: random; scenario tags: SC-TRIG-CHAIN
- declared_native_seed: 101284; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 78d78550313fd779b9c2d9b1f66b2ee6a4c533dba6806eeaab2bae265cf7c007
- Waveform: [results/20261226T061458Z-ddfad379/waveforms/main/dut-26.fst](../results/20261226T061458Z-ddfad379/waveforms/main/dut-26.fst); DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027587308082729578 | not recorded |
| call | passed | 0.11731917597353458 | not recorded |
| teardown | passed | 0.04171269200742245 | not recorded |

</details>

<a id="case-48"></a>

<details><summary>C48 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;trigger&#95;scalar&#95;matches</summary>

- selftest: false; roles: random; scenario tags: SC-TRIG-SCALAR
- declared_native_seed: 101284; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 78d78550313fd779b9c2d9b1f66b2ee6a4c533dba6806eeaab2bae265cf7c007
- Waveform: [results/20261226T061458Z-ddfad379/waveforms/main/dut-24.fst](../results/20261226T061458Z-ddfad379/waveforms/main/dut-24.fst); DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0268775240983814 | not recorded |
| call | passed | 0.11737890099175274 | not recorded |
| teardown | passed | 0.04197560506872833 | not recorded |

</details>

<a id="case-49"></a>

<details><summary>C49 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;trigger&#95;vector&#95;matches</summary>

- selftest: false; roles: random; scenario tags: SC-TRIG-VECTOR
- declared_native_seed: 101284; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 78d78550313fd779b9c2d9b1f66b2ee6a4c533dba6806eeaab2bae265cf7c007
- Waveform: [results/20261226T061458Z-ddfad379/waveforms/main/dut-25.fst](../results/20261226T061458Z-ddfad379/waveforms/main/dut-25.fst); DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0273077089805156 | not recorded |
| call | passed | 0.11877163080498576 | not recorded |
| teardown | passed | 0.04257941688410938 | not recorded |

</details>

<a id="case-50"></a>

<details><summary>C50 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;valid&#95;idle&#95;kill&#95;register&#95;timing</summary>

- selftest: false; roles: random; scenario tags: SC-REG
- declared_native_seed: 101284; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 78d78550313fd779b9c2d9b1f66b2ee6a4c533dba6806eeaab2bae265cf7c007
- Waveform: [results/20261226T061458Z-ddfad379/waveforms/main/dut-32.fst](../results/20261226T061458Z-ddfad379/waveforms/main/dut-32.fst); DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027053913800045848 | not recorded |
| call | passed | 0.12805137294344604 | not recorded |
| teardown | passed | 0.06582002900540829 | not recorded |

</details>

<a id="case-51"></a>

<details><summary>C51 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;sc&#95;kill&#95;boundary</summary>

- selftest: false; roles: api; scenario tags: SC-KILL-BOUNDARY
- declared_native_seed: 101284; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 78d78550313fd779b9c2d9b1f66b2ee6a4c533dba6806eeaab2bae265cf7c007
- Waveform: [results/20261226T061458Z-ddfad379/waveforms/main/dut-34.fst](../results/20261226T061458Z-ddfad379/waveforms/main/dut-34.fst); DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07072254782542586 | not recorded |
| call | passed | 0.2431140758562833 | not recorded |
| teardown | passed | 0.046963632106781006 | not recorded |

</details>

<a id="case-52"></a>

<details><summary>C52 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;sc&#95;perf</summary>

- selftest: false; roles: api; scenario tags: SC-PERF
- declared_native_seed: 101284; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 78d78550313fd779b9c2d9b1f66b2ee6a4c533dba6806eeaab2bae265cf7c007
- Waveform: [results/20261226T061458Z-ddfad379/waveforms/main/dut-42.fst](../results/20261226T061458Z-ddfad379/waveforms/main/dut-42.fst); DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027939459076151252 | not recorded |
| call | passed | 0.06075010495260358 | not recorded |
| teardown | passed | 0.04247850505635142 | not recorded |

</details>

<a id="case-53"></a>

<details><summary>C53 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;sc&#95;redir&#95;pipe</summary>

- selftest: false; roles: api; scenario tags: SC-REDIR-PIPE
- declared_native_seed: 101284; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 78d78550313fd779b9c2d9b1f66b2ee6a4c533dba6806eeaab2bae265cf7c007
- Waveform: [results/20261226T061458Z-ddfad379/waveforms/main/dut-35.fst](../results/20261226T061458Z-ddfad379/waveforms/main/dut-35.fst); DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03306070319376886 | not recorded |
| call | passed | 0.1086138910613954 | not recorded |
| teardown | passed | 0.04167855088599026 | not recorded |

</details>

<a id="case-54"></a>

<details><summary>C54 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;sc&#95;replay</summary>

- selftest: false; roles: api; scenario tags: SC-REPLAY
- declared_native_seed: 101284; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 78d78550313fd779b9c2d9b1f66b2ee6a4c533dba6806eeaab2bae265cf7c007
- Waveform: [results/20261226T061458Z-ddfad379/waveforms/main/dut-41.fst](../results/20261226T061458Z-ddfad379/waveforms/main/dut-41.fst); DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027869560988619924 | not recorded |
| call | passed | 0.0807160830590874 | not recorded |
| teardown | passed | 0.04308716906234622 | not recorded |

</details>

<a id="case-55"></a>

<details><summary>C55 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;sc&#95;tail&#95;addr&#95;mask</summary>

- selftest: false; roles: api; scenario tags: SC-TAIL-ADDR-MASK
- declared_native_seed: 101284; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 78d78550313fd779b9c2d9b1f66b2ee6a4c533dba6806eeaab2bae265cf7c007
- Waveform: [results/20261226T061458Z-ddfad379/waveforms/main/dut-39.fst](../results/20261226T061458Z-ddfad379/waveforms/main/dut-39.fst); DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.028070513857528567 | not recorded |
| call | passed | 0.1830541908275336 | not recorded |
| teardown | passed | 0.042688162997365 | not recorded |

</details>

<a id="case-56"></a>

<details><summary>C56 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;sc&#95;tail&#95;pass</summary>

- selftest: false; roles: api; scenario tags: SC-TAIL-PASS
- declared_native_seed: 101284; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 78d78550313fd779b9c2d9b1f66b2ee6a4c533dba6806eeaab2bae265cf7c007
- Waveform: [results/20261226T061458Z-ddfad379/waveforms/main/dut-40.fst](../results/20261226T061458Z-ddfad379/waveforms/main/dut-40.fst); DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027352256001904607 | not recorded |
| call | passed | 0.04256746405735612 | not recorded |
| teardown | passed | 0.041383869014680386 | not recorded |

</details>

<a id="case-57"></a>

<details><summary>C57 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;sc&#95;trig&#95;chain</summary>

- selftest: false; roles: api; scenario tags: SC-TRIG-CHAIN
- declared_native_seed: 101284; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 78d78550313fd779b9c2d9b1f66b2ee6a4c533dba6806eeaab2bae265cf7c007
- Waveform: [results/20261226T061458Z-ddfad379/waveforms/main/dut-38.fst](../results/20261226T061458Z-ddfad379/waveforms/main/dut-38.fst); DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02988657890819013 | not recorded |
| call | passed | 0.09295191382989287 | not recorded |
| teardown | passed | 0.043008629931136966 | not recorded |

</details>

<a id="case-58"></a>

<details><summary>C58 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;sc&#95;trig&#95;scalar</summary>

- selftest: false; roles: api; scenario tags: SC-TRIG-SCALAR
- declared_native_seed: 101284; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 78d78550313fd779b9c2d9b1f66b2ee6a4c533dba6806eeaab2bae265cf7c007
- Waveform: [results/20261226T061458Z-ddfad379/waveforms/main/dut-36.fst](../results/20261226T061458Z-ddfad379/waveforms/main/dut-36.fst); DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02899455209262669 | not recorded |
| call | passed | 0.15093599609099329 | not recorded |
| teardown | passed | 0.053425399819388986 | not recorded |

</details>

<a id="case-59"></a>

<details><summary>C59 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;sc&#95;trig&#95;vector</summary>

- selftest: false; roles: api; scenario tags: SC-TRIG-VECTOR
- declared_native_seed: 101284; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py; matching build IDs: 78d78550313fd779b9c2d9b1f66b2ee6a4c533dba6806eeaab2bae265cf7c007
- Waveform: [results/20261226T061458Z-ddfad379/waveforms/main/dut-37.fst](../results/20261226T061458Z-ddfad379/waveforms/main/dut-37.fst); DUT: class: DUTLoadUnitS1; source: /home/piyan/XS/workspace/output/task-000044/workspace/ut&#95;project/dut/LoadUnitS1/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03046176815405488 | not recorded |
| call | passed | 0.0915538149420172 | not recorded |
| teardown | passed | 0.04462540289387107 | not recorded |

</details>

### Run provenance and original artifacts

- Recorded runtime: python: /home/piyan/.venvs/ucagent/bin/python; toffee&#95;module: /home/piyan/.venvs/ucagent/lib/python3.12/site-packages/toffee/&#95;&#95;init&#95;&#95;.py; toffee&#95;version: 2.4.1; xcomm&#95;version: 2.1.0
- Recorded selection: keyword: ; markers: ; targets: tests
- Recorded exit code: 0 (not a hardware verdict)
- Source-map identity: files: 50; sha256: fb17b269cae34fec475e8edf4439c52de0f2c1e49e1fc72f077b52dcb335ad4d
- Receipt signature: b1f2317329b84c690f439c81e7562f4bd0aeed21b9a4ea326541f5edfff89b52

The receipt and manifest retain source hashes and build identities. Equal requested or declared seeds do not establish identical native stimulus across versions.

- [results/20261226T061458Z-ddfad379/cases.json](../results/20261226T061458Z-ddfad379/cases.json)
- [results/20261226T061458Z-ddfad379/junit.xml](../results/20261226T061458Z-ddfad379/junit.xml)
- [results/20261226T061458Z-ddfad379/manifest.json](../results/20261226T061458Z-ddfad379/manifest.json)
- [results/20261226T061458Z-ddfad379/receipt.json](../results/20261226T061458Z-ddfad379/receipt.json)
- [results/20261226T061458Z-ddfad379/stderr.log](../results/20261226T061458Z-ddfad379/stderr.log)
- [results/20261226T061458Z-ddfad379/stdout.log](../results/20261226T061458Z-ddfad379/stdout.log)

<!-- toffee-ut-summary:end -->
