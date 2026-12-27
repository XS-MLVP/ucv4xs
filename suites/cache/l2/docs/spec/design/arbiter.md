# Arbiter16_CHIDAT 设计合同

## 2026-12-27 新基线接入

本次绑定 `public-9b0eeb0a5 / DefaultConfig`，顶层为 `Arbiter16_CHIDAT`。已核对完整叶级 RTL，仅第一行生成工具版本注释不同。构建选项除并发数与超时外一致。复用范围限于此叶模块，父级行为需另行确认。

原任务 `task-000075` 在 `public-292ba8ef6` 完成，原始行覆盖率 3/5（60%），全选 93 PASS。保留 **INCOMPLETE** 和全部开放义务。详见[来源清单](../../../manifest/arbiter.json)。下文的版本、运行及验收描述均按原任务日期理解，未将旧结果计作新基线实测。

## 当前接入（2026-12-06）

现有 `l2/arbiter` DUT 使用 `public-292ba8ef6 / DefaultConfig`，top `Arbiter16_CHIDAT`。UCAgent task75 的规格和六职责实现接入现有 `testbenches/arbiter/`，通过仓库 `ucv build/run` 独立重建和测试。工作流最终状态、原签名、当前 build、节点保留和覆盖明细见[来源与验收索引](../../../manifest/arbiter.json)。工程唯一 conftest 注册带 DUT 前缀的 fixture，功能用例通过公开事务环境执行。

以下保留原任务接受正文中的来源路径、时间及阶段边界；`inputs/`、`ut_project/`、`tests/` 和阶段性未运行描述不是仓库当前执行结论。当前仓库测试位于 `testbenches/arbiter/tests/`。历史骨架原文保留在文末。独立生产合同 OPEN、推断判据和系统验收范围沿用原正文；已完成的叶级运行不代替生产协议批准或系统签核。

## 当前基线的父级证据（2026-12-07）

香山 `292ba8ef6aa8095595a480d08030cbfbd1947259` 的 gitlink 与本机 XSCache 检出均为
`a041f0750e8aa2a831298977e3fac3fbdde7c93b`。锁定 release 与 `task-000075` 已登记的
`Arbiter16_CHIDAT.sv` 同为 SHA-256 `7d7a634202288715ae15c4562b02080f73b0169d3c4013bce984dbe86d7f36af`。
原任务正文中父级源码尚不可用的记录保留为历史。

| 依据 | 可用于后续验证的结论 |
| --- | --- |
| **库语义**。Chisel 7.13.0 `chisel3/util/Arbiter.scala` 第 17–36、39–45、136–170 行，`Decoupled.scala` 第 12–19、52 行。 | `ARB-SELECT/READY/ACCEPT/FORWARD/EMPTY` 可由库语义和已绑定实例复核。对同一稳定快照，输出有效表示至少一路有效；选择最小有效索引，否则原始 payload 走末路。输入 `i` 的 ready 等于输出 ready 且没有更小索引有效，接受事件另要求该路 valid。Decoupled 类型允许当前输入变化时重新选择，未提供停顿时的 irrevocable 保持约定。 |
| **设计调用**。XSCache `coupledL2/MMIOBridge.scala` 第 360、405 行，`coupledL2/CoupledL2.scala` 第 253–258、768–769、888–905 行。 | 各 MMIO entry 按索引顺序进入 Chisel `Arbiter`。该叶级出口经 CoupledL2 的 `txdat` 仲裁进入 `LinkMonitor`，外部 CHI 链路的信用与 flit 生命周期由后级承担。 |
| **生成接线**。`MMIOBridge.sv` 的 `mmio_txdat_arb` 第 2226–2431 行，`CoupledL2.sv` 的 `mmioBridge`、`txdat_arb`、`linkMonitor` 实例。 | 已机械对账全 16 路 `entries_i` 与 `io_in_i` 的 ready、valid 和 10 个物理 payload 字段。逐段对账同一组 12 个信号在出口、`FastArbiter_96` 第 4 号输入及 `LinkMonitor` DAT 输入的对应关系。全路径适用于本 `DefaultConfig`。 |
| **消费事件**。XSCache `coupledL2/LinkMonitor.scala` 第 47–49、82–86 行，`xscache/chi/LinkLayer.scala` 第 269–299 行；生成 `LinkMonitor.sv` 的 `Decoupled2LCredit_txdat` 实例。 | 链路适配器在数据的 `in.valid && in.ready` 接受事件上采集 payload，ready 由当前链路状态与信用池共同约束。另有信用归还 flit，观察时须与叶级数据传输分开。`srcID` 在后级注入，属于父级字段义务。 |

库源码取自 `chipsalliance/chisel` 标签 `v7.13.0`，`Arbiter.scala` 的 SHA-256 为
`cc6469b7aafe5f8db7c34287c41c08b2b859861800f1e0e237fe41e21e441f81`，`Decoupled.scala` 为
`8cbcde8e78d56e9a42b3319e968969c9266cdcea48bea060b6300b2357af3ccf`。
`MMIOBridge.sv` 与 `CoupledL2.sv` 的 SHA-256 分别为
`6b3876b25288d36e33df39475c0492fa4f10d57988d461bf50e58ee849349b9f` 和
`ff61fd5984cae38c6fcf79c80df19417f2976a3c72f5777cbfc684c966eec4d7`。

`S-PREEMPT`／`S-NONPREEMPT` 可检查叶口停顿时无接受、恢复 ready 后单路接受和相应 payload。
生产可达性应在父级用两笔合法 MMIO 写和信用停顿验证，跟踪各 entry 的接受与最终 DAT
发送，并用无停顿或无竞争场景作对照。`OPEN-CHI-01` 的字段合法组合、`OPEN-FAIR-01`
的服务时限、`OPEN-STABILITY-01` 的实际端到端承诺和其余合同项保持 OPEN。该静态证据
可作为后续增量任务登记输入。现有 `task-000075` 签名回归及最终 `INCOMPLETE` 保持原结论。

## UCAgent 接受正文


# arbiter design scope and acceptance plan

## DUT and baseline

The assigned work item is `dut:l2/arbiter`, with logical DUT ID `arbiter`, physical RTL top `Arbiter16_CHIDAT`, and module ID `M-073bd47f3791`. This plan covers the leaf DAT arbiter in XiangShan `public-292ba8ef6 / DefaultConfig`, commit `292ba8ef6aa8095595a480d08030cbfbd1947259`. The observed instance in the root schema-2 `workspace.json` is `XSTop.core_with_l2.l2top.inner_l2cache.mmioBridge.mmio_txdat_arb`. The map records parent `MMIOBridge`, `XSCache/src/main/scala/coupledL2/MMIOBridge.scala:2226`, and the locked-dependency declaration `src/main/scala/chisel3/util/Arbiter.scala:149`. The instance evidence comes from the map. The supplied one-module closure contains the leaf only, and the parent wiring and locked Chisel source are unavailable locally. The sample establishes the cut point. It leaves per-lane producer wiring, the downstream hookup, reachable traffic and parent timing to integration evidence. See `inputs/context/assignment.md`, `inputs/context/baseline.json` and root `workspace.json`.

`Generic` identifies the RTL2Spec capture. `DefaultConfig` identifies the project assignment. The older `public-e716c7658` binding in `inputs/context/current_design_spec.md` is historical, including its elaboration flags. Scope and future coverage credit are confined to the accepted current leaf bytes and the selected regression.

## Accepted inputs and effective project

`INPUT-PROVENANCE.md` and `INPUT-PROVENANCE.json` identify RTL2Spec task `task-000004`. The acceptance signature field in `inputs/rtl2spec/validation.json` matches the recorded `validation_signature`. Actual artifact hashes match the entries in `validation.json` for the design document, quality review, semantic review and the five files under `inputs/rtl2spec/evidence/`. The five `inputs/context/` hashes match the evidence manifest. The accepted documents establish document provenance and source-review traceability. The validation record marks semantic proof, simulation and formal `Unrun`. The context design and verification drafts and testbench README supply assignment and entry-point history. Independent correctness approval remains OPEN.

| Role | Workspace input and observed identity |
|---|---|
| Accepted compilation closure | `inputs/rtl/Arbiter16_CHIDAT.sv`, one distinct file, 561 physical lines and 25,703 bytes. Actual SHA-256 `7d7a634202288715ae15c4562b02080f73b0169d3c4013bce984dbe86d7f36af` matches `INPUT-PROVENANCE.json`. The count and size tier match `COVERAGE-POLICY.json`. The source is a standalone generated module with no includes or child module instances. |
| RTL2Spec capture and preprocessed view | `inputs/rtl2spec/evidence/Arbiter16_CHIDAT.sv` is a byte-identical evidence copy. `inputs/rtl2spec/evidence/Arbiter16_CHIDAT.preprocessed.sv` has SHA-256 `3c4f26351b6fb331237d8d1bbb35aa2f6e6272ace189994f0144ca380c993f4d`. Both are review evidence outside the compilation closure. |
| RTL2Spec evidence map | `manifest.json`, `ports.csv`, `ports.md` and `source_map.json` under `inputs/rtl2spec/evidence/` describe the `provided` capture, precise source pins and path/line provenance. `inputs/Arbiter16_CHIDAT/Arbiter16_CHIDAT.sv` in the source map is the original capture path. The capture manifest's include setting `.` belongs to RTL2Spec. |

Fresh `UTProject(action="inspect")` on the operator-fixed launch returned `ok: true`, DUT and testbench `arbiter`, project `ut_project`, bench `.`, and mode `provided`. `ut_project/results/input_inventory.json` now records the sole RTL registration `inputs/rtl/Arbiter16_CHIDAT.sv` and the two registered design and quality-review Markdown files under `inputs/rtl2spec/`. The tool-reported source SHA-256 matches the accepted compilation hash above. The registered document SHA-256 values `fa13eadbb8723596c5467506d764bb76d05236776b8bc70c528e51c35e258e0a` (design) and `456b4a41743c6a512fa37e23eb88b4a50d167710c6134920497220453830a462` (quality review) match `validation.json` and the files read in the workspace. Registration supplies source identity. The RTL-derived behavioral assertions retain their `inferred` basis and the independent contracts remain OPEN.

Fresh `UTProject(action="scaffold")` returned `ok: true`, package `workspace.ut_project`, `adopted: true` and `created: []`. It preserved the standalone `ut_project/workspace.json` and `ut_project/pytest.ini`. The schema-2 map registers `env/__init__.py`, `tests`, `docs/spec/design/arbiter.md` and `docs/spec/verification/arbiter.md` relative to `ut_project`, with `ut_project/conftest.py` as the sole fixture root for later stages. The fixture and environment entry are pending implementation. `ut_project/pytest.ini` selects `tests` and sets `asyncio_mode = auto`. `ut_project/toffee.toml` points to `dut`. The standalone tests and native package directories are still skeletons, with no registered standalone smoke node, verified native export or build receipt.

The root schema-2 map and pytest files record the historical parent suite. They register the same logical DUT and spec basenames under that root, `testbenches/arbiter/env.py`, `testbenches/arbiter/tests`, and `testbenches/arbiter/tests/test_arbiter_smoke.py::test_smoke`. The root `pytest.ini` selects `testbenches`, and the root `conftest.py` lists `ucv.pytest_selftest` and the bus-error-unit fixture plugin. The root `ucv.json` and context README identify `ArbiterDut` as the suite export. The historical smoke is an explicit `pytest.fail` placeholder by source inspection. Later stages use the active standalone entries and fixture root.

The current `.ucagent/runtime_config.json` names `ucagent-ut.yaml` in `launch_context.config_file` and matches its input and build registrations. The native recipe uses `source_file: inputs/rtl/Arbiter16_CHIDAT.sv`, `top: Arbiter16_CHIDAT`, `filelist: []`, `include_dirs: []`, `rtl_defines: []`, `timing: false`, `jobs: 2` and `build_timeout: 1800`. With `ut_dut_package: null`, native build is scheduled for the later build stage via the registered recipe. The launch selects the full configured scope (`ut_task_stages: null`), enables the reference-model and native line-coverage stages and coverage batch preflight, and disables mock components. It configures seed 1, one test worker and a separate 1800-second run timeout. Its explicit line/branch/toggle map requires data for all three metrics.

## Launch history

- The original launch had `launch_context.config_file: null`, `derive` mode, null RTL/document and native recipe settings, an unset seed, a 1200-second run timeout, the reference model disabled, and native thresholds set to `default`. In that mode branch and toggle thresholds applied only when data were collected. Historical `inspect` recorded `documents: {}` and `rtl: {}` in the inventory (SHA-256 `855d571399be38e6f6707ae9a135a0392d72c616ded2f1a402f34b13c4c515ca`). Initial scaffold returned `adopted: false` and created the standalone skeleton. The requirements checker returned `UT_ARTIFACT_INVALID` with `No RTL input found; configure runtime_options.ut_rtl_dirs`. The current inventory replaces that stale snapshot.
- After the launch configuration fix, an earlier worker startup timed out probing the Responses API. The last dispatch before this resumption was blocked by the attempt budget before startup and produced no stage evidence. This resumption uses the operator's recorded `task_max_attempts=2` grant and the fresh inspect/scaffold evidence above.

## Elaborated interface and responsibility

The accepted `inputs/rtl/Arbiter16_CHIDAT.sv` (CIRCT firtool-1.149.0) declares 16 ingress lanes numbered 0–15 and one egress. Each ingress has a one-bit input `io_in_<i>_valid`, a one-bit output `io_in_<i>_ready` and ten input fields `io_in_<i>_bits_<field>`. Egress has one-bit `io_out_ready` input, one-bit `io_out_valid` output and ten outputs `io_out_bits_<field>`. Each lane presents one 354-bit vector of fields with these unsigned widths in bits.

For every lane `i=0..15`, RTL lines `3+12*i` and `4+12*i` declare its output ready and input valid. The ten succeeding lines declare its producer-driven fields in the order below. RTL lines 195–196 declare the consumer-driven `io_out_ready` and DUT-driven `io_out_valid`. The table reconciles the RTL2Spec payload candidate with the actual source declarations and mux readers. Each row applies to `io_in_<i>_bits_<field>` (input on all 16 lanes) and `io_out_bits_<field>` (output to the downstream DAT consumer). `ports.csv` rows with indices 0–203 match the RTL names, directions, ranges and declaration lines. `source_map.json` maps the preprocessed lines back to the original capture with the same line numbers in this closure.

| Field | Full width and range | Ingress declaration line | Egress declaration line | Leaf mux lines |
|---|---|---:|---:|---|
| `tgtID` | 11 `[10:0]` | `5+12*i` | 197 | 240–271 |
| `txnID` | 12 `[11:0]` | `6+12*i` | 198 | 272–303 |
| `respErr` | 2 `[1:0]` | `7+12*i` | 199 | 304–335 |
| `ccID` | 2 `[1:0]` | `8+12*i` | 200 | 336–367 |
| `dataID` | 2 `[1:0]` | `9+12*i` | 201 | 368–399 |
| `traceTag` | 1 scalar | `10+12*i` | 202 | 400–431 |
| `be` | 32 `[31:0]` | `11+12*i` | 203 | 432–463 |
| `data` | 256 `[255:0]` | `12+12*i` | 204 | 464–495 |
| `dataCheck` | 32 `[31:0]` | `13+12*i` | 205 | 496–527 |
| `poison` | 4 `[3:0]` | `14+12*i` | 206 | 528–559 |

The 204 source ports comprise 177 inputs and 27 outputs with no inouts. Lane count and widths are fixed as elaborated, with no overridable RTL parameters or runtime configuration. There is no leaf clock, reset, flush, cancel, separate response or storage. The contiguous control and mux assignments give a zero-register-cycle boundary with zero internal transaction capacity. An external sampling convention and settling time are needed for stable comparisons. Physical delay, glitches and parent clock/reset behavior belong to later applicable integration or timing work. See accepted RTL lines 2–207 and 209–559 and the RTL2Spec port artifacts.

| Boundary | Planning responsibility and evidence limit |
|---|---|
| Ingress producers | Each lane's upstream DAT source drives valid and its complete payload and observes its own ready. The producer owns field construction, encoding, outstanding offers and any approved withdrawal or reset behavior. Preserve an unaccepted lane's valid and fields in normal planned histories under the provisional `ENV-001` assumption. The leaf has no monitor or retained copy to enforce this. |
| Arbiter leaf | The proposed scope is selection among concurrent DAT offers, propagation of backpressure, bit-preserving forwarding and the simultaneous ingress/egress transfer at the cut. Compare all 16 ready outputs, egress valid and all ten fields where applicable, with identities distinguished by stimulus tracking rather than assuming `txnID` alone is unique. |
| Egress consumer | The downstream DAT consumer supplies ready, qualifies payload with valid and consumes only on `io_out_valid && io_out_ready` at the agreed sampling point, per provisional `ENV-002`. Producer acceptance is `io_in_<i>_valid && io_in_<i>_ready` at that same point. Any system response represented by DAT is consumed at this transfer boundary. |
| Parent and CHI integration | `MMIOBridge` and downstream logic own lane wiring, traffic constraints, link/credit protocol, transaction lifecycle, any required outlet stability mechanism, decode, error handling and reset isolation. The leaf does not create DAT, check CHI fields, buffer, replay or recover transactions. Benefit from any parent guarantee requires integration evidence on this baseline. |

Plan deterministic, fully assigned in-width two-state drives and settled simultaneous observations. Concurrent valids and either ready value are admitted to leaf bit-level checks. For histories under `ENV-001`, continue to hold each pending offer through contention or backpressure and reach empty after any held offers are accepted. Independent combination snapshots may sweep masks and payload bits without asserting that arbitrary adjacent values form a legal history. Treat arbitrary encodings, exhaustive masks without producer reachability evidence, and deliberate environment violations as separately labeled port probes or negative controls. CHI E.b legality, actual reachable masks and field combinations, identity and encoding constraints (including byte enable and sidebands), any allowed withdrawal and X/Z requirements need owner evidence. Harness-only time and initialization must not introduce imaginary leaf reset or clock events. See RTL2Spec `ENV-001`–`ENV-005` and the OPEN items below.

## Static observations and verification risks

The accepted RTL statically supports the following observations for settled two-state inputs. Lines 209–239 implement valid reduction and forward `io_out_ready` to lane `i` only when no smaller index is valid. Several ready outputs may be high together, including on invalid lanes. Lines 240–559 implement a common lowest-index selection across the ten field muxes, with lane 15 as the last arm. A valid selection is visible while stalled. With all valids low, egress valid is low, all ingress readies follow egress ready and the current lane-15 bits are visible without a transfer. This is a static description of the supplied implementation. RTL2Spec `P-SELECT`, `P-HANDSHAKE`, `P-FORWARD` and `P-EMPTY` supply implementation-derived (`inferred`) candidates for the structured contract below. No accepted independent contract currently makes them `confirmed` expected behavior. Compare future independent evidence against both the candidate behavior and the actual source, retaining any conflict.

- Priority inversion, boundary indexing and loss, duplication or false acceptance are key risks. Ready-only monitors and tests that miss individual ready bits can hide failures, particularly when only lane 15 is valid or all are invalid.
- All fields, including the wide data and error/check/poison sidebands, need distinct lane patterns that expose truncation, bit swaps and cross-lane mixing. Idle mux values can expose a stale or misrouted selection, and their observable value must stay outside the consumed-transaction stream.
- A new lower-index request can replace a stalled outlet offer while the older producer holds its offer. Stable producer history alone leaves outlet irrevocability unresolved. Persistent low-index traffic can starve higher-index requests even with downstream readiness. Characterize both under explicit conditions and retain the integration questions below.

## Independent requirements and OPEN residuals

The five IDs below carry over the accepted design document's `Sign-off 与开放项` and the document quality review's `OPEN 与限制`. All remain OPEN. Independent evidence used for `confirmed` requirements must be supplied and registered for the run under the rules in `Guide_Doc/ut-contracts.md`.

| ID | Decision blocked | Evidence or owner action needed to close |
|---|---|---|
| `OPEN-CHI-01` | Production-legal DAT encodings, cross-field combinations and system error/recovery expectations | CHI/MMIOBridge owner to supply applicable CHI E.b clauses and baseline producer/consumer field contracts or wiring-backed legality evidence, including `respErr`, `dataCheck`, `poison`, and the contract for interpreting `be` and the IDs. Approve legal samples and system error handling separately from raw bit forwarding. |
| `OPEN-FAIR-01` | Any finite-wait or fairness claim | MMIOBridge/system owner to confirm the intended priority policy and whether bounded service is required. Supply admissible traffic and readiness constraints and any required service bound, or document the approved fixed-priority scope. |
| `OPEN-STABILITY-01` | Whether stalled reselection is permitted or violates a required irrevocable outlet | Consumer and integration owners to provide the actual downstream hold/acceptance contract and baseline evidence of any external holding buffer, lock or no-preemption constraint. Decide `ENV-005` applicability and trace the obligation to the responsible layer. |
| `OPEN-CONTRACT-01` | Correctness judgments for inferred behaviors and the admissible history and X/Z domain | Verifier gc and the design owner to supply or approve a versioned independent arbiter/interface contract with priority, handshake, idle and field behavior, constraints and X/Z scope. Review the stimulus, independent oracle and positive/negative controls against it. An implementation-shaped model can characterize the leaf while this remains open. |
| `OPEN-VERIFY-01` | Hardware acceptance and any final design-owner document sign-off | Verification owner to obtain a current bound native build/export, real smoke and selected full regression, per-node outcomes, completed comparisons and functional/native coverage closure. Track formal, assertion compilation, synthesis and timing separately where required and obtain any separately authorized document sign-off. RTL2Spec document acceptance is already recorded at its provenance scope. |

## Coverage and exit obligations

Functional goals remain unchanged under `COVERAGE-POLICY.json`. Apply the configured goals for required bins and crosses (ToffeeUT default 100% where a goal is unspecified) and retain required scenario and gap review. Carry forward the accepted planning targets in RTL2Spec `Testplan` and `Coverage Summary`: `COV-NORMAL` checked accept samples across all 16 winners and all ten fields and data modes, `COV-BOUNDARY` the 120 lane pairs and full contention with both ready values and all 120 ordered priority preemption pairs, `COV-EMPTY` both ready states, lane-15 idle-bit observation and empty/valid transitions, and `COV-ERROR` sideband bit patterns across winners and ready states. Preserve the stated `CK-ACCEPT` sweep of 65,536 masks × both ready values as independent settled port snapshots. Count accepted, stalled and empty observations on their respective predicates. Bit-pattern coverage carries only its approved characterization or functional scope. Later stages own the detailed bin definitions, behavior groups, checkpoints and scenarios. All are unrun here.

The native coverage targets remain **99% line, 99% branch and 90% toggle**. Policy `rtl-line-by-size-v1` uses the sum of physical lines of distinct accepted compilation sources, including comments and blanks, once per file. The single 561-line closure is below 3,000 lines and selects the specified tier. Use tool-reported denominators from the current signed full native regression: instrumented physical source-line projection for line and collected points for branch and toggle, with documented justified dispositions retained alongside raw counts. Treat missing counters and unsupported exclusions as visible gaps per the policy and guides. Feed zeros and missing functional bins back to missing requirements, stimulus or observability work. Retain owners and closure evidence for remaining unresolved points.

| Obligation | Evidence required later |
|---|---|
| Reach | Show that the real DUT saw the intended input condition or history, with stable, simultaneous, run-bound observations of relevant ingress and egress pins. Record the exact selected build, native seed, run and pytest node ID. |
| Actual comparisons | Exercise applicable checks on observed ports, including all sixteen ready values, egress validity, winning lane/identity and all ten payload fields wherever specified, and compare absence of false acceptance or extra transfer. Use distinguishing positive and negative controls to show the checker can fail for a representative error. A marker or counter hit only records reach. |
| Independent oracle | Tie a correctness expectation to an applicable, versioned independent contract and use input-side observations and transaction history. Use of observed DUT outputs as expected answers or use of the RTL equations as sole authority only supports characterization. Document unresolved bounds, fields or legal input conditions. |
| Scenario completion | For each distinct input offer in a transaction history, account for its required terminal event at the shared ingress/egress sampling point. Require the expected identity to transfer exactly once when the planned release conditions are met. Drain the scenario's obligations within its justified test bound, check for no duplicates or extra transfer and separately verify no transfer during intended empty or stalled observations. The test bound carries no general fairness guarantee. |
| Regression and disposition | Use current reproducible real DUT evidence and same-run functional/native results. Report raw outcomes and link each mandatory requirement to covered-and-checked evidence, a source-backed disposition or an OPEN gap with an owner and closure action. Preserve reproducible actual FAIL, facility ERROR and run-bound UNCERTAIN when the basis is insufficient. Triage and repair verification-side errors, and keep unrun/unobservable work explicitly incomplete. |

**Workflow report delivery.** Run the full configured workflow and disclose the actual results and residuals with their evidence, impact, owner, next action and blocking status. Reproducible DUT failures can be delivered with run-bound evidence and completed triage. Preserve facility errors in the record, repair them and rerun affected work. If a facility blocker persists, report the affected scope as incomplete. Keep executed checks with insufficient independent basis marked UNCERTAIN and unrun or unobservable obligations marked incomplete. Required gates retain their configured criteria.

**Hardware acceptance.** Require an applicable independent contract, a verified current native build, real smoke and signed full regression, checked and completed mandatory scenarios, and closure of the functional and native coverage requirements. An unresolved mandatory obligation, affected verification error, reproducible DUT failure, or missing required coverage evidence blocks acceptance of the corresponding scope. Integration and final design-owner sign-off require their own evidence where applicable.

## DUT function-understanding requirements

The requirement basis uses the accepted `task-000004` provenance and the refreshed `provided` inventory (`ut_project/results/input_inventory.json`, SHA-256 `3471fd5375ad8d949cb1bfbdaad556eb64912645fec425496e00f8a3d113331d`). RTL2Spec `P-SELECT`, `P-HANDSHAKE`, `P-FORWARD` and `P-EMPTY` and the quality review (lines 10–17) describe the same implementation as the registered RTL. Their agreement and the port evidence support static characterization. The assignment (lines 22–33) requires independent expectations. The context design spec leaves interface semantics pending and records an older binding. The context verification spec describes an unimplemented scaffold. The current assignment, baseline and root map establish instance applicability. There is no registered independent behavioral contract for that instance, so the block uses only `inferred` and `open`. For a future `confirmed` basis, obtain a versioned independent source applicable to this cut, register it at launch and check its identity and applicability against the refreshed inventory. Retain any conflict with the RTL and revise the affected requirements, legal domains, observations and downstream scenario links together.

### Sampling, input domains and identity

- **Settled snapshot.** The harness fully sets all 177 inputs to known in-width two-state values, including payload on invalid lanes, evaluates the DUT to combinational quiescence and reads back inputs and all 27 outputs without an intervening drive. The monitor derives selection implications and both sides of the handshake from the same snapshot. Zero register cycles allows propagation and evaluation time. The continuous assignments require no DUT edge or reset sequence. A harness step or sampling clock only orders drives and observations. Initialization is an input drive and settling operation. Treat an unsynchronized read during a drive as a harness issue. Physical delay, glitches, parent setup/hold and sampling edges require separate evidence. This is the `ENV-004` domain. X/Z behavior stays in `OPEN-CONTRACT-01`.
- **Independent port snapshots.** All 16-bit valid masks, either consumer ready value and all unsigned in-width field patterns are available to characterize the leaf after settling. Adjacent snapshots in a sweep carry no transaction history. In particular, a high `valid && ready` predicate shows acceptance eligibility at that sample. Test traffic and per-offer completion are accounted for only at designated transfer samples in a history. Arbitrary masks and bit patterns convey no production reachability or CHI encoding guarantee (`ENV-003`).
- **Provisional transaction histories.** Under `ENV-001`, a producer with `valid && !ready` keeps that lane's valid and all ten fields until the shared acceptance sample. An accepted lane may go idle or present a new offer at the next sample. Reach idle by accepting outstanding offers before removing them. Under `ENV-002`, the consumer qualifies DAT with valid and consumes only when valid and ready coincide at a designated sample. Consumer readiness may change between samples. Keep deliberately broken holds or withdrawals labeled as environment probes. `ENV-005` is an unresolved integration constraint. The preemption candidate admits a new higher-priority offer while the earlier offer is held, with no assumed external lock or restriction on the new arrival. Production legality of that history still needs baseline evidence.
- **Event predicates.** A nonempty input mask calls for a raw valid selection at settlement, with either ready value. Compare observed egress valid to that input-derived predicate before using valid to qualify fields. A valid stall is `io_out_valid && !io_out_ready` and carries raw payload but zero shared accepts. Empty is defined by all input valids low and has its own raw-bit comparison. At designated transfer samples, ingress events are the set of all `io_in_<i>_valid && io_in_<i>_ready` and the egress event is `io_out_valid && io_out_ready`. Compare both to the same expected input-side offer or absence of an offer.
- **One transfer unit.** An offer is one complete DAT payload at the leaf. Carry a harness identity per lane and offer occurrence from the inputs. The identity persists through all waits, including a change of the visible winner. Compare the accepted lane and all 354 bits, with distinguishing input markings across lanes and successive offers when attributing identity. A harness identity has no dedicated RTL pin. `txnID` is 12 payload bits and its protocol uniqueness is unconfirmed. Repeated reads of one snapshot record one observation. Back-to-back accepted offers may have identical pin values and need producer history to distinguish them. A completed leaf transfer provides no later CHI completion observation.

### Integration and observation limits

The port table covers the full width of each candidate field. At the leaf, the RTL reads each producer's matching field, drives the corresponding egress field and returns ready to each producer. Actual upstream expressions, downstream reads, reassembly and externally required widths are unavailable in the leaf closure. The producer/consumer owners must trace each field through the current `MMIOBridge` wiring and supply the consumer contract. Compare all bits, including `data` under every `be` pattern used for characterization, with no masked bytes, truncation, default padding or omitted sidebands. If a required field or bit lacks an observation path, keep the obligation open and seek a supported export or integration observation. The observation gap cannot establish that the consumer discards it. Recheck the mapping when the baseline, elaboration or eventual binding changes.

| Additional obligation | Observation boundary | Owner and evidence needed |
|---|---|---|
| DAT construction, link/credits, address and ID interpretation, CHI legality and error handling | Leaf exposes field bits and shared accept only. Downstream decode, retry, recovery and end-to-end completion have no leaf observation. | CHI and MMIOBridge owners to provide applicable protocol clauses, field widths/encodings, actual connections and an integration observation for each required effect (`OPEN-CHI-01`). |
| Outlet hold, priority policy and service bounds | Settled leaf pins expose current selection and acceptance. The parent lock, buffer, no-preemption constraint, admissible traffic and bounded service remain unproven. | Consumer and MMIOBridge/system owners to identify the layer that must hold the outlet or ensure service and provide baseline wiring, constraints and populated observations there (`OPEN-STABILITY-01`, `OPEN-FAIR-01`). |
| Parent capture and clock/reset/flush/cancel, response, replay and lifecycle | Leaf has no clock, reset, flush, cancel, replay, independent response or occupancy interface. Such events have no leaf stimulus/observation and are inapplicable as leaf operations. Parent-side obligations, including reset isolation of live offers, remain unverified. | Parent and endpoint owners to identify applicable triggers, terminal events and timing bounds, and supply parent signals and integration evidence. The integration timing owner owns physical propagation and glitch/edge constraints (`OPEN-CONTRACT-01`, `OPEN-VERIFY-01`). |

## Source and checkpoint review

This review uses the two hashed source documents and physical ranges in [the source line map](../verification/arbiter.md#arbiter-source-line-map). `D` identifies the design document and `Q` the quality review. The table traces clauses through the behavior families and planned comparisons and assigns evidence outside the leaf to its owners.

| Source clauses | Family and requirements | Planned comparison and evidence boundary |
|---|---|---|
| D146–160, D258, Q14 | `G-SELECT` / `ARB-SELECT` | `CK-SELECT` compares valid reduction and the lowest valid index through distinguishable full payloads. Both ready values and identical current masks after different histories distinguish gating and retention. |
| D76–77, D86–90, D162–174, D259, D291, D303, Q15 | `G-HANDSHAKE` / `ARB-READY`, `ARB-ACCEPT` | `CK-READY` compares each prefix-ready bit across all 65,536 masks × two ready values. `CK-ACCEPT` separately compares the ingress set and egress handshake to one input-derived offer or none, including lane and full payload. Mask sweeps observe eligibility. Histories require designated accept samples and per-offer completion. |
| D78, D178–192, D260, D272, D667–669, Q16, Q32 | `G-FORWARD` / `ARB-FORWARD`, `OPEN-CHI-01` | `CK-PAYLOAD` compares all 354 bits from one selected lane at either ready value. `CK-CHI-OPEN` assigns production encodings, consumer interpretation and system error effects to the CHI and endpoint owners. |
| D29–30, D60, D98, D194–206, D261, D558, D659–661, Q17 | `G-EMPTY-CAPACITY` / `ARB-EMPTY`, `ARB-CAPACITY` | `CK-EMPTY` compares all idle pins, including changing lane-15 raw fields, and checks fresh selection on exit. `CK-CAPACITY` checks settled first evaluation and history independence. The source structure supplies zero storage and the absence of leaf reset, recovery and separate response interfaces. Parent isolation and capture require separate observations. |
| D80, D154, D186, D262, D282, D316–317, D646–653, Q14, Q16, Q33–34 | `G-PREEMPT-STABILITY`, `G-SERVICE` / `ARB-PREEMPT`, `OPEN-STABILITY-01`, `OPEN-FAIR-01` | `CK-PREEMPT` observes change and its higher-index arrival control under stall, then accounts for both offers at release. `CK-SERVICE-PROBE` checks finite replenishment and quiescent release. `CK-STABILITY-OPEN` and `CK-FAIR-OPEN` retain the consumer and system contracts. |
| D76–80, D214, D226–229, D257, D280–283, D299, D318, Q35, Q38 | `G-ENV-CONTRACT` / `ARB-ENV`, `OPEN-CONTRACT-01` | `CK-API` checks settled known drive, ingress hold and the harness consumer log, with separate environment negatives. `CK-CONTRACT-OPEN` requires an applicable independent contract for priority, legality, real endpoint capture and four-state behavior. |
| D263, D269–272, D303–307, D319–329, D333–540, Q8, Q24–25, Q36, Q44–53, Q77–83 | `G-VERIFICATION` / `OPEN-VERIFY-01` | `CK-BIND` plans native pin reconciliation. `CK-COVER` qualifies each event class and cross with its applicable comparisons. `CK-VERIFY-OPEN` retains missing native execution, applicable formal and physical evidence, and design-owner approval. |

Reading back from the interface, producer valid and payload feed selection and forwarding, consumer ready feeds ingress ready, and both sides' handshake predicates feed acceptance. The idle payload comparison covers every outlet field with valid low. No leaf pin supplies parent capture, a retained offer, occupancy, or an independent completion event. The source-based behaviors remain inferred. An input-derived characterization oracle can distinguish the planned controls. Correctness requires the independent, versioned evidence identified by the OPEN checkpoints.

## Structured design contract

Each checkpoint is planned. For leaf comparisons, derive expected lane and payload from independently recorded input pins and offer occurrences, using the candidate policy in the RTL2Spec source. Use an input-set minimum and a separate ready-vector expectation. DUT outputs must never select the expected offer or retire the expected ledger. Check hand-entered boundary examples and inject wrong actual observations as checker controls. This supplies a characterization oracle. An independently approved correctness oracle remains a gap under `CK-CONTRACT-OPEN`.

For a history, assign a unique harness ID to each lane offer occurrence before sampling. Maintain expected and observed ledgers separately. Capture simultaneous input and output observations. Compare the exact observed accept lane, egress event, inferred identity and full payload before retiring the observed obligation. A wrong, unknown or repeated identity, a missed scheduled accept or consumption without a matching ingress event fails the comparison even if later counts match. Mark identities distinguishably across offers where the test needs to attribute them. Identical payloads and absent identity pins limit what can be proven from leaf pins alone.

Declare the number of stall, arrival and release samples in each scenario. At the drain boundary stop creating offers, hold the remaining valid offers and assert ready. With `N` pending distinct offers and at most one per lane (`0 <= N <= 16`), expect one correct shared accept at each of the first `N` settled drain samples and retire each accepted producer offer before the next sample. Require empty expected and observed ledgers, equal issued and delivered ID sets and exactly one delivery per issued ID within the scenario. Check two further ready-high all-invalid samples for zero output valid and zero accepts, including raw idle checks. Bound the run by its planned prefix plus `N + 2` settled samples. This is a test bound for a finite release schedule. A handshake on a standalone mask probe is eligibility only and creates no drain duty.

The behavior families below trace the accepted source clauses to leaf, environment and integration responsibilities. The seven existing inferred leaf requirements remain intact. `ARB-ENV` makes the previously prose-only ENV-001/002/004 sampling and history obligation traceable as a provisional harness requirement. The source review also assigns ENV-003 to the CHI owner and ENV-005 to the consumer and integration owners. The source Testplan and coverage targets are verification obligations under `OPEN-VERIFY-01`. Actual lane wiring, downstream capture and consumer semantics remain pending under their named OPENs.

```yaml
kind: design
dut: arbiter
behavior_groups:
  - id: G-SELECT
    behavior: Reduction of valids and lowest-index selection on concurrent offers.
    source: 'inputs/rtl2spec/Arbiter16_CHIDAT_design_document_zh.md#P-SELECT'
    responsibility: Sixteen DAT producers drive valid and the leaf supplies the current winner and valid to the downstream DAT consumer. The parent owns lane wiring.
    requirements: [ARB-SELECT]
  - id: G-HANDSHAKE
    behavior: Per-lane backpressure and one shared ingress/egress acceptance boundary.
    source: 'inputs/rtl2spec/Arbiter16_CHIDAT_design_document_zh.md#P-HANDSHAKE'
    responsibility: The consumer drives ready, the leaf distributes it and routes the accepted offer, and each producer interprets its own valid and ready together. The producer and consumer teams own the actual capture event.
    requirements: [ARB-READY, ARB-ACCEPT]
  - id: G-FORWARD
    behavior: Full-width bit forwarding of a valid selection during acceptance and stall, including error sidebands.
    source: 'inputs/rtl2spec/Arbiter16_CHIDAT_design_document_zh.md#P-FORWARD'
    responsibility: Producers construct the fields, the leaf preserves them, and the consumer interprets them. CHI and endpoint owners supply production legality and error handling.
    requirements: [ARB-FORWARD, OPEN-CHI-01]
  - id: G-EMPTY-CAPACITY
    behavior: Invalid lane-15 defaults in empty snapshots and the unbuffered leaf boundary.
    source: 'inputs/rtl2spec/Arbiter16_CHIDAT_design_document_zh.md#P-EMPTY'
    responsibility: The leaf drives current default pins and retains no offer. The consumer suppresses invalid consumption. Pending offers, external storage, reset isolation, cancellation and lifecycle belong to the endpoints and MMIOBridge.
    requirements: [ARB-EMPTY, ARB-CAPACITY]
  - id: G-PREEMPT-STABILITY
    behavior: Current winner changes during backpressure with a new higher-priority offer, with outlet hold requirements pending.
    source: 'inputs/rtl2spec/Arbiter16_CHIDAT_design_document_zh.md#L186'
    responsibility: Producers hold pending offers, the leaf reevaluates selection and the consumer drives ready. The consumer and MMIOBridge own evidence for any external hold mechanism or traffic restriction.
    requirements: [ARB-PREEMPT, OPEN-STABILITY-01]
  - id: G-SERVICE
    behavior: Higher-index service under sustained lower-index load.
    source: 'inputs/rtl2spec/Arbiter16_CHIDAT_design_document_zh.md#L154,L316'
    responsibility: Producers and the consumer create the arrival and readiness history. The leaf supplies fixed-priority selection. MMIOBridge and the system owner decide the required priority policy and any bounded service assumptions.
    requirements: [ARB-PREEMPT, OPEN-FAIR-01]
  - id: G-ENV-CONTRACT
    behavior: Settled pin sampling, held ingress offers, valid-qualified consumption and the domain of the independent contract.
    source: 'inputs/rtl2spec/Arbiter16_CHIDAT_design_document_zh.md#L74-L80,L257'
    responsibility: Producers and the consumer own their protocol behavior. The harness samples and diagnoses provisional environment violations. The verifier and interface owners settle the independent contract, including X/Z and real capture.
    requirements: [ARB-ENV, OPEN-CONTRACT-01]
  - id: G-VERIFICATION
    behavior: Qualified functional coverage and evidence required for hardware and document sign-off.
    source: 'inputs/rtl2spec/Arbiter16_CHIDAT_design_document_zh.md#L253-L272,L319-L329'
    responsibility: The verifier consumes pin observations and produces checked, run-bound coverage and completion evidence. Design, integration and timing owners supply their approval evidence at the appropriate boundary.
    requirements: [OPEN-VERIFY-01]
requirements:
  - id: ARB-SELECT
    precondition: Fully assigned settled two-state snapshot of lanes 0 through 15. Any valid mask, complete in-width inputs and either value of io_out_ready.
    statement: >-
      Egress valid is the OR of all 16 ingress valids. For any nonempty valid mask, the current winner is the lowest valid index, with 0 highest and 15 lowest. Selection is independent of downstream ready and earlier winners.
    observation: >-
      At one snapshot observe all io_in_<i>_valid, io_out_ready, io_out_valid, the full distinguishing ingress and outlet payloads and all 16 ingress readies. Infer the winner from the input set and check its identity via the forwarded fields. There is no winner output, and indistinguishable payloads alone cannot identify a selection.
    timing: Current settled inputs determine the result within the same snapshot with zero register cycles.
    responsibility: Producers drive offers. The arbiter selects and drives egress valid. The downstream consumer qualifies payload with valid.
    source: 'inputs/rtl2spec/Arbiter16_CHIDAT_design_document_zh.md#P-SELECT'
    rtl_evidence: 'inputs/rtl/Arbiter16_CHIDAT.sv#L209-L222,L239-L559'
    basis: inferred
    next_action: Obtain independent priority and valid-qualification clauses and the current lane mapping from the design and parent owners under OPEN-CONTRACT-01 and OPEN-FAIR-01.
  - id: ARB-READY
    precondition: Fully assigned settled two-state snapshot, with arbitrary valid mask and io_out_ready equal to 0 or 1.
    statement: >-
      For each i in 0 through 15, io_in_<i>_ready equals io_out_ready AND the absence of any valid lane j<i. The empty prefix makes lane 0 ready equal to io_out_ready. Own valid does not gate ready. With ready high and a winner k, lanes 0 through k are ready and the rest are blocked. With ready low, all 16 readies are zero.
    observation: >-
      Record the 16 ingress valids, all 16 ingress readies, io_out_ready and io_out_valid together. Several readies can be high on invalid lanes, including all 16 readies when lane 15 alone is valid and the consumer is ready.
    timing: Ready propagates combinationally and is observed at the same settled snapshot as valid and payload.
    responsibility: The consumer drives io_out_ready, the arbiter drives the prefix-based ready outputs and each producer reads its own ready.
    source: 'inputs/rtl2spec/Arbiter16_CHIDAT_design_document_zh.md#P-HANDSHAKE'
    rtl_evidence: 'inputs/rtl/Arbiter16_CHIDAT.sv#L209-L239'
    basis: inferred
    next_action: Obtain the baseline interface clause for per-lane ready, including the required behavior of ready on invalid lanes, from the design/interface owner under OPEN-CONTRACT-01.
  - id: ARB-ACCEPT
    precondition: >-
      Fully assigned settled two-state snapshot with any ingress valid mask and either ready value. To count transfers across snapshots, use designated external samples in a provisional ENV-001 and ENV-002 history with tracked offers.
    statement: >-
      Form the accepted ingress set from each lane's valid AND ready. It is exactly the singleton containing the current winner when the mask is nonempty and io_out_ready=1, and empty otherwise. Its cardinality equals io_out_valid AND io_out_ready (zero or one). On acceptance the consumer receives the winning offer's complete DAT payload. No other lane is accepted and there is no separate response or completion transfer at this leaf.
    observation: >-
      Capture all 16 ingress valids and readies, the input offers with complete fields, and egress valid, ready and all ten fields together. Check accepted lane and tracked offer identity as well as count and payload. A visible stalled offer or invalid ready-high lane contributes zero accepts.
    timing: Ingress acceptance, target acceptance and DAT consumption coincide at one agreed settled sample. There is zero register-cycle gap.
    responsibility: Producers and consumer account for the shared accept. The arbiter forwards the selected offer. The harness tracks identity and must account for each offer in a history under its explicitly planned release conditions.
    source: 'inputs/rtl2spec/Arbiter16_CHIDAT_design_document_zh.md#P-HANDSHAKE'
    rtl_evidence: 'inputs/rtl/Arbiter16_CHIDAT.sv#L209-L559'
    basis: inferred
    next_action: Obtain baseline producer/consumer hold, acceptance, timing and offer lifetime clauses and confirm the parent capture event under OPEN-CONTRACT-01.
  - id: ARB-FORWARD
    precondition: >-
      Settled two-state inputs with at least one valid ingress lane and either value of io_out_ready. Supply full in-width payloads, with distinguishing values where source identity is under observation. Raw patterns are port characterization until ENV-003 legality is supported.
    statement: >-
      The current winner supplies every egress field bit, including tgtID[10:0], txnID[11:0], respErr[1:0], ccID[1:0], dataID[1:0], traceTag, be[31:0], data[255:0], dataCheck[31:0] and poison[3:0]. Preserve every bit from the same lane without interpreting or masking the data or sidebands. With io_out_ready=0 the current valid and selected payload remain visible, all 16 readies are zero and no transfer occurs. A ready-only change does not change the selected bits or valid.
    observation: >-
      Compare all ten outlet fields to the same winning ingress snapshot with the full widths in the pin table. Record all ingress valids and readies plus egress valid and ready concurrently to distinguish an accepted transfer from a stalled offer.
    timing: All fields correspond to the current settled input values, including during stalls, with zero register cycles. With a stable valid set and selected input payload, the settled output bits are stable.
    responsibility: Producers supply full fields. The arbiter performs bit-level forwarding. The consumer owns interpretation and uses the shared accept for consumption.
    source: 'inputs/rtl2spec/Arbiter16_CHIDAT_design_document_zh.md#P-FORWARD'
    rtl_evidence: 'inputs/rtl/Arbiter16_CHIDAT.sv#L223-L559'
    basis: inferred
    next_action: Obtain independently specified fields and forwarding expectations from the interface owner and reconcile widths and consumers through baseline wiring under OPEN-CONTRACT-01 and OPEN-CHI-01.
  - id: ARB-EMPTY
    precondition: >-
      Fully assigned settled two-state snapshot with all 16 ingress valids zero, either consumer ready value and known lane-15 bits. In a provisional history, enter idle only after pending offers have been accepted or if none were made.
    statement: >-
      Egress valid is zero, all 16 ingress readies equal io_out_ready and the ten outlet fields mirror the current lane-15 fields as invalid pin values. Changing lane-15 fields can change invalid outputs. There is no accepted identity, no transfer and no replay of a prior winner. A new valid set is eligible immediately after settling.
    observation: >-
      Capture the full zero input valid mask, both sides of ready/valid, all lane-15 fields and all ten outlet fields in the same snapshot. Use the all-invalid mask for idle observations, including the idle end of an empty/valid transition.
    timing: Idle, default bits and selection of a fresh offer reflect the next settled inputs without drain or reset latency.
    responsibility: Producers drive idle and current bits. The arbiter supplies the default observable pins. The consumer excludes invalid payload from the accepted stream.
    source: 'inputs/rtl2spec/Arbiter16_CHIDAT_design_document_zh.md#P-EMPTY'
    rtl_evidence: 'inputs/rtl/Arbiter16_CHIDAT.sv#L209-L559'
    basis: inferred
    next_action: Confirm idle valid and acceptance semantics with the consumer and ask the design/interface owner whether the lane-15 invalid bits are specified or merely implementation characterization under OPEN-CONTRACT-01.
  - id: ARB-PREEMPT
    precondition: >-
      Use either a stalled reselection history or a service probe under provisional ENV-001. For reselection, take two settled two-state samples with ready low. Hold the old winner's valid and full payload while a distinguishable lower-index offer arrives and becomes the lowest valid lane. Leave ENV-005 unrestricted for this leaf probe. For service, hold a higher-index offer while fresh lower-index offers compete at each designated ready-high sample.
    statement: >-
      In the stalled history, the visible winner changes to the newly lowest valid offer. Both stalled samples have zero accepts. The leaf has no lock. On release the current lowest valid offer alone transfers, and the displaced offer remains pending at its producer until eligible. In the service probe, the higher-index offer remains pending while lower-index offers win each ready-high sample. Retire each accepted lower-index offer before counting its successor. When replenishment stops with ready high, the remaining offer transfers at its first eligible sample.
    observation: >-
      At both stalls record every ingress valid and ready, egress valid and ready, and complete old/new input and outlet fields. Check valid stays high, all readies stay low and the ten fields switch source together. Compare the simultaneous accept events and full payload against input-tracked identities during release and at each service sample.
    timing: Reselection is visible after the new inputs settle with zero register cycles. Every release or service sample uses the then-current inputs. The finite probe provides evidence for its declared schedule only.
    responsibility: Producers hold unaccepted offers, the arbiter provides current selection and the consumer supplies backpressure. The consumer and parent owners resolve any outlet hold and service obligations.
    source: 'inputs/rtl2spec/Arbiter16_CHIDAT_design_document_zh.md#L154,L186,L282,L316,L317'
    rtl_evidence: 'inputs/rtl/Arbiter16_CHIDAT.sv#L209-L559'
    basis: inferred
    next_action: Obtain the downstream stalled-outlet contract, applicable no-preemption restrictions or lock/buffer evidence and any service guarantee under OPEN-STABILITY-01 and OPEN-FAIR-01.
  - id: ARB-CAPACITY
    precondition: >-
      Current fixed leaf closure. Compare fully assigned settled two-state inputs at the initial evaluation and after prior offers, respecting ENV-001 for any claimed provisional history.
    statement: >-
      The leaf has zero internal DAT transaction capacity. It evaluates current inputs without retaining selection, payload or an earlier accept. There is no internal enqueue, release, drain, replay, cancel or recovery event. With all ingresses idle no previous offer can produce a valid output.
    observation: >-
      At each snapshot record the full pin observation and relate it to the current inputs and same-sample accept. In histories, use accepted-to-idle observations to detect any visible retained response. Zero internal capacity is grounded in the source structure. There are no occupancy, clock, reset or separate completion pins to observe.
    timing: Zero register cycles from inputs to settled outputs and at most one shared transfer per designated sample. First evaluation needs fully driven inputs and settling. There is no leaf initialization edge or reset recovery interval.
    responsibility: The arbiter owns the combinational cut. Upstream owns pending offers, downstream owns consumed offers and the parent owns any external storage, timing and cancellation mechanism.
    source: 'inputs/rtl2spec/Arbiter16_CHIDAT_design_document_zh.md#P-EMPTY'
    rtl_evidence: 'inputs/rtl/Arbiter16_CHIDAT.sv#L2-L560'
    basis: inferred
    next_action: Confirm the unbuffered boundary and any parent storage or reset/cancel obligations with the design and integration owners under OPEN-CONTRACT-01.
  - id: ARB-ENV
    precondition: Fully driven known two-state port snapshots. Apply provisional ENV-001 and ENV-002 only to designated transaction histories.
    statement: The harness samples after combinational settling. In a transaction history, producers retain each unaccepted valid offer and all ten fields until acceptance. The consumer qualifies payload with valid and records consumption only on the shared accept. Label deliberately broken holds as environment violations and keep independent mask probes outside history accounting.
    observation: Record assigned input pins, full snapshots before and after any hold, and the consumer event log alongside both handshake predicates. There is no DUT hold monitor or consumer event pin.
    timing: Sample after each drive settles. Compare consecutive history samples from the first pending offer through its accepted sample, with no required leaf edge.
    responsibility: Producers hold, the consumer qualifies consumption and the harness checks those responsibilities at the observable cut. Real producer and consumer behavior requires integration evidence.
    source: 'inputs/rtl2spec/Arbiter16_CHIDAT_design_document_zh.md#L76-L79,L257,L299'
    basis: inferred
    next_action: Have producer and consumer owners validate the assumptions, sample event and negative controls with current wiring and the independent contract under OPEN-CONTRACT-01. Track production encodings and outlet hold separately.
  - id: OPEN-CHI-01
    precondition: Production traffic at the assigned MMIOBridge cut, including encoded DAT and sideband combinations.
    statement: The production-legal encodings, cross-field constraints and required system error actions are unresolved.
    observation: Leaf accepts and raw field values are observable together. Required decoded effects, link state and recovery need producer and consumer integration observations.
    timing: Field bits are observable at the shared sample. CHI sequencing, error response and recovery timing require the protocol and endpoint contracts.
    responsibility: CHI, MMIOBridge and endpoint owners own the legal domain, semantic widths, decode and recovery.
    source: 'inputs/rtl2spec/Arbiter16_CHIDAT_document_quality_review.md#OPEN-CHI-01'
    basis: open
    next_action: Register applicable CHI E.b clauses and baseline producer/consumer mapping and width contracts. Approve legal DAT combinations and identify the integration observations for any required error action.
  - id: OPEN-FAIR-01
    precondition: Sustained concurrent traffic at the same cut under production admission and downstream readiness constraints, which remain to be supplied.
    statement: The required priority policy, fairness and any finite service bound remain unresolved.
    observation: Track ingress offer ages, ready and actual shared accepts across agreed samples. A bounded leaf history cannot establish an unqualified system service bound.
    timing: No independent observation interval, admissible traffic constraints or finite wait bound supplied.
    responsibility: MMIOBridge and system owners define service and admissible traffic. The leaf supplies the currently observable selection.
    source: 'inputs/rtl2spec/Arbiter16_CHIDAT_document_quality_review.md#OPEN-FAIR-01'
    basis: open
    next_action: Register owner approval of fixed priority or the required service bound with traffic and ready assumptions, and name the layer and observation at which service must be verified.
  - id: OPEN-STABILITY-01
    precondition: A valid stalled egress and possible higher-priority arrival while existing producers preserve their offers.
    statement: The applicability of outlet irrevocability and responsibility for preventing stalled payload changes remain unresolved.
    observation: >-
      Compare full outlet valid, ready and fields with all ingress offers and ready bits at consecutive settled samples. If the required outlet is beyond a parent lock or buffer, observe that actual consumer interface as well.
    timing: The consumer must define any hold interval from the valid stalled offer through acceptance, including its sampling edge. The leaf pin observations apply only after settling.
    responsibility: Downstream consumer and MMIOBridge owners must establish the hold requirement and identify any enforcing layer.
    source: 'inputs/rtl2spec/Arbiter16_CHIDAT_document_quality_review.md#OPEN-STABILITY-01'
    basis: open
    next_action: Register the consumer hold clause and baseline proof of a lock/buffer, an enforced traffic restriction or approval of stalled reselection. Resolve ENV-005 applicability and document any conflict.
  - id: OPEN-CONTRACT-01
    precondition: Correctness evaluation for this cut and baseline, distinguishing port snapshots from legal transaction histories.
    statement: Independent expectations for selection, ready, acceptance, payload, idle and unbuffered operation and the rules for holds, withdrawals and X/Z remain unresolved.
    observation: Leaf pins support settled two-state characterization. Actual parent capture, producer reachability, four-state obligations and any additional required fields require applicable evidence and observation paths.
    timing: The harness defines its own settled sample. The independent contract must establish the real producer/consumer acceptance point and any history constraints.
    responsibility: Verifier gc and design, producer and consumer owners confirm the cut, legal stimulus, expected results and observation precision.
    source: 'inputs/rtl2spec/Arbiter16_CHIDAT_document_quality_review.md#OPEN-CONTRACT-01'
    basis: open
    next_action: Supply and register a versioned independent interface/arbiter contract, parent wiring and the applicable dependency revision. Reconcile it with static observations and review the independent oracle, legal histories and positive/negative controls.
  - id: OPEN-VERIFY-01
    precondition: Current accepted source, registered native recipe, selected regression and applicable independent requirements.
    statement: Hardware acceptance and any separately authorized final design-owner sign-off await verification evidence.
    observation: Current build and export receipt, real smoke, signed full regression, outcomes, compared and completed offers, coverage counters and residual dispositions. Formal and physical results need their own artifacts when required.
    timing: Collect evidence in the designated later stages on current inputs. Use the settled sample convention for leaf functional results and separate evidence for physical timing.
    responsibility: Verification owner produces and reviews actual results. Design owner provides applicable final approval. Integration and timing owners supply their evidence separately.
    source: 'inputs/rtl2spec/Arbiter16_CHIDAT_document_quality_review.md#OPEN-VERIFY-01'
    basis: open
    next_action: Execute the registered build, smoke and full regression in their assigned scopes, reconcile completed comparisons and functional/native coverage with the accepted goals, then obtain any required independent sign-off.
checkpoints:
  - id: CK-SELECT
    requirement: ARB-SELECT
    stimulus: Drive empty, all 16 singleton masks, all 120 two-lane masks and full contention at both ready values. Repeat the same current mask after differing completed histories and give distinct payload markers to competing lanes.
    observation: Same settled sample of all valids, downstream ready, egress valid and the complete input and output payloads.
    comparison: Derive nonemptiness and the minimum valid index from inputs. Compare egress valid first and require the full predicted payload on every expected-valid sample. Use lane 15 alone, then with lane 0, to distinguish missing final valid, reversed priority and stale winner. Test that toggling ready leaves selection and valid unchanged.
  - id: CK-READY
    requirement: ARB-READY
    stimulus: Check every mask at both downstream ready values in the CK-ACCEPT snapshot sweep. Include an explicit control that compares lanes 0 and 15 both valid against lane 15 alone.
    observation: Read all 16 lane readies with all valids and downstream ready at the same settled sample.
    comparison: Expect a zero vector when downstream ready is low. When high, expect ones through the first valid index, or on all lanes if empty. Compare all 16 entries individually. Lane 15 alone with ready high distinguishes own-valid gating or one-hot ready, and lane 0 competing with lane 15 distinguishes an off-by-one or reversed prefix.
  - id: CK-ACCEPT
    requirement: ARB-ACCEPT
    stimulus: Sweep 65,536 masks at both ready values as independent snapshots. Also plan held histories with controlled release and UID-marked consecutive offers, including repeated txnID with other bits distinguishing the occurrences.
    observation: Record all 16 ingress valid-ready pairs and egress valid-ready together with the full ten input and output fields. Record sampled producer occurrences and designate each transfer sample once.
    comparison: Compare the exact observed ingress accept set and the egress handshake separately against the input-derived expected winner or no offer. Also check cardinality equality and full payload identity. Ready-high idle and lane-15-only distinguish counting readies as accepts. Mutate a trace to deliver the wrong or a duplicate UID at the correct count. Require the history drain and idle tail above.
  - id: CK-PAYLOAD
    requirement: ARB-FORWARD
    stimulus: Rotate all 16 winners through distinguishing lane and field marks, zero, one, alternating and walking-bit patterns. Exercise respErr 0 through 3, poison 0 through 15 and dataCheck zero, one and walking-bit patterns under both ready values. Hold winner inputs while toggling ready. Include be patterns that expose unintended masking.
    observation: At expected-valid settlement compare egress valid and read both sides of all ten fields, including raw fields when stalled. Use the exact names and full widths in the pin table and capture both handshake boundaries with the data.
    comparison: Compare tgtID 11, txnID 12, respErr 2, ccID 2, dataID 2, traceTag 1, be 32, data 256, dataCheck 32 and poison 4 bits to the same predicted input winner. No byte masking or padding. Exercise upper-bit-only mutations, lane mixes and ready-gated payload and valid against positive controls. Require zero accepts during stall and use CK-ACCEPT for any transfer history. System error semantics remain open.
  - id: CK-EMPTY
    requirement: ARB-EMPTY
    stimulus: Drive all-invalid with each ready value and change each lane-15 field, with the prior winner distinct from lane 15. Plan empty-to-valid and accepted-to-empty with no withdrawal of pending offers.
    observation: At each empty endpoint capture both valid-ready boundaries, all lane-15 bits and all ten raw outlet fields, even with egress valid low. At the adjacent nonempty endpoint capture the full valid mask and winning input and outlet fields for CK-SELECT, with both accept predicates for CK-ACCEPT.
    comparison: Expect egress valid zero, all 16 readies equal to downstream ready, both accept predicates empty or false, and exact current lane-15 bits. Nonzero changing bits distinguish zero defaults and last-winner retention. Check fresh selection at the next settled valid endpoint and finish histories with the drain and idle tail above.
  - id: CK-PREEMPT
    requirement: ARB-PREEMPT
    stimulus: For all 120 ordered priority pairs, hold the old higher-index offer at ready low and introduce a marked lower-index offer without withdrawing the old one. Include a paired control with a higher-index arrival that leaves the current winner unchanged.
    observation: Capture both stalls and the separate release and drain samples with all ingress valids, 16 readies, egress valid and ready and all ten fields, including the old and new scheduled identities.
    comparison: On both stalls require valid high, zero readies and zero accepts. Compare all ten fields to the predicted winner before and after arrival, detecting lock or reversed priority. At release hold ready high and stop new arrivals. Require the lower-index UID and then the higher-index UID in two settled accept samples, followed by two ready-high idle samples. This order is new then old for the preemption case and old then new for the higher-index arrival control. Check the complete ledger and retain the distinct ENV-005 obligation.
  - id: CK-SERVICE-PROBE
    requirement: ARB-PREEMPT
    stimulus: At ready high, schedule K fresh lower-index offers, one per prefix sample, while holding a higher-index offer under ENV-001. Check each shared accept before driving the successor of the accepted lower-index offer. Then stop replenishing and hold ready high. Include a control without the competing stream.
    observation: Track distinct input offers, all ingress valid and ready pairs, egress valid and ready, and complete input and outlet fields at each of the K prefix samples, one release sample and two idle samples.
    comparison: Apply CK-ACCEPT to the exact lane, identity and full payload at each sample. Expect one of the K distinct lower-index UIDs per replenishment sample in scheduled order, then the still-pending UID on the first eligible release sample. In the control without contention, expect the higher-index UID at the first ready-high sample. Require zero pending and zero extra transfers through the idle tail. A premature higher-index accept during replenishment distinguishes rotation. The probe covers its finite schedule.
  - id: CK-CAPACITY
    requirement: ARB-CAPACITY
    stimulus: Compare identical current inputs after initial setup and after different completed offer histories. Leave inputs valid with changed current fields in separate port probes, then exercise a fresh offer after a drained idle tail in a history.
    observation: Capture all outputs and accepts at first settlement and at matching current inputs. No leaf clock, reset, occupancy or extra completion pin exists.
    comparison: Require same settled pin results and zero-cycle forwarding or idle behavior. Use distinct fresh bits and a ready-high idle tail to detect visible retention, replay or delayed consumption. Conclude zero internal capacity from the leaf structure. Parent buffering and reset isolation need independent observations.
  - id: CK-API
    requirement: ARB-ENV
    stimulus: Plan a held and correctly released offer. Add separate probes for premature withdrawal, one-bit mutation of a held field, and a harness consume log entry during stall or idle. Keep the mask sweep separate from history obligations.
    observation: Capture known input drive and readback, sample markers after settlement, all fields on pending inputs and both accept events. Use the harness event log at this cut, with parent consumer behavior unobserved.
    comparison: Check complete known in-width drive and matching readback at the settled sample before applying history checks. Compare each pending lane to its previous full held offer through acceptance. Require one harness consumer event on each designated valid-and-ready egress sample and zero on stall and idle. Use CK-ACCEPT separately to check correspondence to the ingress accept and the input-derived expectation. Require the withdrawal, held-field and spurious-consume controls to flag the environment and exclude them from DUT pass and functional coverage. Keep any independent contract and production capture gaps visible.
  - id: CK-CHI-OPEN
    requirement: OPEN-CHI-01
    stimulus: Defer production encoding and error response cases pending the owner contract.
    observation: Plan the actual producer and consumer wiring and semantic effects alongside leaf bits.
    comparison: CHI/MMIOBridge owners must approve legal encodings and expected actions before these checks can close.
  - id: CK-FAIR-OPEN
    requirement: OPEN-FAIR-01
    stimulus: Defer any normative fairness test until traffic and readiness assumptions are defined.
    observation: Observe age and service at the responsible interface.
    comparison: MMIOBridge/system owners must supply the policy and any required bound before evaluating service correctness.
  - id: CK-STABILITY-OPEN
    requirement: OPEN-STABILITY-01
    stimulus: Plan stalled higher-priority arrival with any approved parent constraint and an unrestricted leaf control.
    observation: Observe both leaf and actual consumer boundaries through acceptance if different.
    comparison: Consumer and MMIOBridge owners must specify and evidence any irrevocable hold before evaluating compliance.
  - id: CK-CONTRACT-OPEN
    requirement: OPEN-CONTRACT-01
    stimulus: Review the independent baseline contract when supplied against the settled snapshots and provisional histories.
    observation: Reconcile actual pin mapping, sampling and input legality with producer and consumer evidence.
    comparison: Design and verification owners validate independent expectations and controls before judging correctness.
  - id: CK-BIND
    requirement: OPEN-VERIFY-01
    stimulus: On the current native export, reconcile the exact 204 pin names, directions and widths against RTL declarations and the accepted port evidence. Drive distinguishing patterns on the fully assigned input interface.
    observation: Inspect all native bindings and capture full-width values including upper bits of data, dataCheck and be. Check lane and field attribution at the settled leaf cut.
    comparison: Require the expected 177 inputs and 27 outputs, fixed 16 lanes and ten fields per lane and egress. Fail the facility check for missing, aliased or narrowed bindings. Parent semantic widths and connectivity remain under CK-CHI-OPEN and CK-CONTRACT-OPEN.
  - id: CK-COVER
    requirement: OPEN-VERIFY-01
    stimulus: Plan the required bins and crosses from the Coverage Summary under each applicable event class. Include negative controls for invalid or unqualified samples.
    observation: >-
      For COV-NORMAL, record winner × field × data mode at checked accepts. For COV-BOUNDARY, record the exact lane pair or full-contention mask at each ready value and the concurrency × lowest index × ready cross at checked accepts or valid stalls. Record each ordered preemption pair using its two ready-low snapshots, both masks and distinguishing payloads. For COV-EMPTY, record each ready value and changed lane-15 bits on input-zero snapshots, plus the empty-side ready × transition direction cross on adjacent samples. For COV-ERROR, record winner × sideband mode × ready on checked valid snapshots. Track release and terminal completion separately from stall coverage.
    comparison: Require the applicable CK-API, CK-SELECT, CK-READY, CK-ACCEPT, CK-PAYLOAD, CK-EMPTY and CK-PREEMPT comparisons before awarding their respective bin credit. Verify unqualified samples accrue zero applicable credit. Reconcile observed bins and full native counters against the stated targets and disclose gaps by owner and next evidence.
  - id: CK-VERIFY-OPEN
    requirement: OPEN-VERIFY-01
    stimulus: Later execute the registered native build, smoke and selected full regression. For any applicable formal work, bind candidate properties at the ingress and egress pins and use a harness sample clock for cross-snapshot properties.
    observation: Obtain current run-bound outputs, comparisons, completion and coverage and applicable additional sign-off evidence. For formal work, inspect the bound assumptions, compiled assertions and proof or counterexample records.
    comparison: Apply the documented exit criteria and retain any unsatisfied approval obligation. Ensure that formal environment assumptions constrain input conditions and consumer accounting without assuming the asserted DUT outputs. Check that the unrestricted preemption probe remains available independently of any ENV-005 constraint.
```


## 2026-11-16 骨架记录（历史）

# Arbiter16_CHIDAT — Design spec

状态：草稿，待设计确认。基线：由工程 ucv.json 继承。

## 职责与上下游

TODO

## 接口、配置与合法输入

TODO

## 行为要求、时序与并发

为每条要求分配稳定 ID；记录 reset/redirect/异常及不变量。

## 依据与待确认问题

TODO：规格来源、设计 owner 与 review 结论。
## 切分与硬件绑定（2026-11-16）

逻辑身份：`l2/arbiter`；生成 top：`Arbiter16_CHIDAT`。

源码位置：依赖库 `src/main/scala/chisel3/util/Arbiter.scala`；实例化位置见 workspace。

实例样本：`XSTop.core_with_l2.l2top.inner_l2cache.mmioBridge.mmio_txdat_arb`。

绑定样本为 `public-e716c7658 / DefaultConfig / 单核 / CHI E.b / OpenLLC`，含 `--fpga-platform --reset-gen`。父实例和源码位置登记在 workspace.json。

当前只确认设计身份、来源与切点；上面的接口、合法域和独立行为合同仍待评审。同名类型、参数复用或父级包含关系均不构成覆盖证据。
