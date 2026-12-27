# Arbiter16_CHIDAT 验证合同

## 2026-12-27 新基线接入

本次绑定 `public-9b0eeb0a5 / DefaultConfig`，顶层为 `Arbiter16_CHIDAT`。已核对完整叶级 RTL，仅第一行生成工具版本注释不同。构建选项除并发数与超时外一致。复用范围限于此叶模块，父级行为需另行确认。

原任务 `task-000075` 在 `public-292ba8ef6` 完成，原始行覆盖率 3/5（60%），全选 93 PASS。保留 **INCOMPLETE** 和全部开放义务。详见[来源清单](../../../manifest/arbiter.json)。下文的版本、运行及验收描述均按原任务日期理解，未将旧结果计作新基线实测。

## 当前接入（2026-12-06）

现有 `l2/arbiter` DUT 使用 `public-292ba8ef6 / DefaultConfig`，top `Arbiter16_CHIDAT`。UCAgent task75 的规格和六职责实现接入现有 `testbenches/arbiter/`，通过仓库 `ucv build/run` 独立重建和测试。工作流最终状态、原签名、当前 build、节点保留和覆盖明细见[来源与验收索引](../../../manifest/arbiter.json)。工程唯一 conftest 注册带 DUT 前缀的 fixture，功能用例通过公开事务环境执行。

以下保留原任务接受正文中的来源路径、时间及阶段边界；`inputs/`、`ut_project/`、`tests/` 和阶段性未运行描述不是仓库当前执行结论。当前仓库测试位于 `testbenches/arbiter/tests/`。历史骨架原文保留在文末。独立生产合同 OPEN、推断判据和系统验收范围沿用原正文；已完成的叶级运行不代替生产协议批准或系统签核。

## 增量验收证据（2026-12-08）

`public-292ba8ef6 / DefaultConfig`，使用 `task-000075` 已登记的原 RTL，
SHA-256 为 `7d7a634202288715ae15c4562b02080f73b0169d3c4013bce984dbe86d7f36af`。
Yosys SAT 用[锁定 Chisel 库语义](../design/arbiter.md)构造一热优先级参考，
而不是复制 DUT 的多级 payload 选择。允许任意已定义的 16 路 valid、出口
ready 及每路 354 位 payload。证明同时比较所有 ready、出口 valid 和入口
接受集合，以及全部输出 payload（含无有效输入的末路原始值）。反转参考
优先级后，双路同时有效的负对照产生 payload 比较反例。
本地复现输入和日志在 Master 结果目录的 `controller/arbiter-chisel-contract-20261208/`；
正向 `proof.log` SHA-256 为
`abdd2b54dc5a65b2d47e9f8ce95a42b7d84558236afc03904a8dc402613b515c`。

| 要求 | 新证据的适用范围 | 后续验收 |
| --- | --- | --- |
| `ARB-SELECT`、`ARB-READY`、`ARB-ACCEPT`、`ARB-FORWARD`、`ARB-EMPTY` | 当前叶口、稳定二态快照、已定义输入；正向证明适用于全 payload，包括并发及 idle | 将锁定 Chisel 库及当前绑定证据独立登记为增量启动输入，按授权叶级合同复核签名用例。raw 转发不是 CHI 字段合法性。 |
| `ARB-PREEMPT`、`ARB-CAPACITY`、`ARB-ENV` | 组合输出来自当前快照。已有带 UID 的定向历史和设施负对照提供本地运行证据 | 叶口不持有不等于父级允许重选或不丢失。输入保持和 settled sampling 的设施边界要单列；停顿、接受及复位隔离的生产保证由真实两端核对。 |
| `OPEN-CHI-01`、`OPEN-FAIR-01`、`OPEN-STABILITY-01`、`OPEN-CONTRACT-01`、`OPEN-VERIFY-01` | 以上不证明生产合法域、服务上界、时间/四态行为或系统签核 | 保留父级与协议承接。未经批准不能把现有标记改为 confirmed，或关闭这些 OPEN。 |

以原 Picker wrapper 和 RTL 复核计数生成：5.020 在 DUT 中未生成 branch，
仓库锁定的 5.052 生成 300 个 DUT branch 和 110 个独立的 expression 计数，
与已有仓库回归的 300/300 实测对应。单独的 `if/else` 正负对照验证了分支
计数开关。该对比未构建或运行仿真，不是新的签名覆盖结果。原 `order 111`
已按框架归档校验器复核，仍是 93 PASS 的历史签名，产品结论保持 `INCOMPLETE`。
后续增量验收应核实 managed Picker 实际采用 5.052，复核该构建的 wrapper 原始
零计数，再保持 `99/99/90` 与功能 100% 取得新签名全量和实际 Checker 结论。

## UCAgent 接受正文

当前 UCAgent task75 已正常完成，Master 为 succeeded/accepted、exit0。任务签名完整运行 `20261206T122415Z-5029135c` 为93 PASS，包含原92节点和外来析构隔离对照。仓库独立完整运行 `results/l2-arbiter-task75-final-20261206` 为94 PASS，保留93个节点及比较，新增公开事务冒烟；四组2018个功能 bin 均100%。当前原生 branch300/300、toggle24208/24208；line原始163/165，仅生成 wrapper 的DPI终止入口429–430逐点审阅后有效163/163。原任务旧工具未采集branch，当前工具已实际采集，两个构建的分母分别记录。五项独立 OPEN 与系统 INCOMPLETE 保留，详细身份、来源及逐点依据见本页验收索引。


# Arbiter verification specification

## Scope and sample convention

The verification cut is the `Arbiter16_CHIDAT` leaf at `mmioBridge.mmio_txdat_arb` on `public-292ba8ef6 / DefaultConfig`, commit `292ba8ef6aa8095595a480d08030cbfbd1947259`. The accepted RTL2Spec design and quality review for `task-000004` describe the same supplied RTL implementation. Their line map and the existing design contract establish the eight groups, 13 requirements and 15 checkpoints used here. The inferred policy applies to fully assigned, settled two-state inputs. Arbitrary in-width DAT encodings, masks and the arrival schedules below are port characterization. Production reachability, approval of field combinations and permission to preempt a stalled outlet require the named OPEN evidence. [Design scope](../design/arbiter.md) · [Source line map](#arbiter-source-line-map)

The unit harness stands in for the 16 upstream DAT producers and the downstream DAT consumer. Producer `i` drives `io_in_<i>_valid` and all ten `io_in_<i>_bits_<field>` ports, even on invalid lanes, and observes `io_in_<i>_ready`. The consumer drives `io_out_ready` and observes `io_out_valid` and all ten `io_out_bits_<field>` ports. The same 354 bits on each lane and the outlet are `tgtID[10:0]`, `txnID[11:0]`, `respErr[1:0]`, `ccID[1:0]`, `dataID[1:0]`, `traceTag`, `be[31:0]`, `data[255:0]`, `dataCheck[31:0]` and `poison[3:0]`. Compare the complete vector from one input, including data under deasserted byte enables. Set all unused valids low and assign their payloads known values. Use distinguishing bits wherever lane or offer attribution matters.

After each drive, evaluate to combinational quiescence, then take one designated **external settled sample** of all inputs and all 27 outputs with no intervening writes. The leaf has no clock or reset pin. The designation is a harness event after settling. First evaluation starts from fully assigned inputs. Producer acceptance is the set of lanes for which `io_in_<i>_valid && io_in_<i>_ready` is true. Consumer acceptance is `io_out_valid && io_out_ready`. Check the exact set and the egress Boolean separately against the input-derived offer or absence of one at the same sample. A high ready on an invalid lane carries no offer. With ready low, a valid winner and its bits are visible but neither predicate registers a transfer. All-invalid input exposes raw idle bits with zero accepts at either ready value. In independent snapshots the predicates measure eligibility only. In histories, count transfers once per designated sample. Repeated reads and intermediate evaluations create no extra event.

In a provisional `ENV-001/002/004` history, tag each producer offer occurrence with a unique harness identity (UID) at issue and hold each unaccepted lane's valid and full payload through its acceptance. Use distinguishable payloads when attributing identities. `txnID` is a payload field and may repeat. A pending UID remains at its producer when visibility changes. Keep the expected ledger from the planned inputs and schedule and track actual deliveries separately from observed predicates and checked payloads. Compare each scheduled event, including its lane, full bits and UID attribution, before changing any producer drive for the next sample. A missed, unexpected, wrong or duplicate accept fails that comparison even if aggregate counts agree.

For a finite drain, stop arrivals, keep all `N` pending offers valid, assert ready, and require one correct shared accept at each of the next `N` settled samples. Retire each accepted producer offer before the next sample. Require both ledgers empty, exactly one checked delivery for each issued UID and no others. Then observe two consecutive ready-high all-invalid settled samples with `io_out_valid=0`, all readies high, zero accepts and full current lane-15 raw bits. This gives the declared prefix plus `N+2` bound, with any added transition samples indicated in the scenario. The bound applies to that finite schedule. Snapshot-only and isolated harness-control cases have no real offer ledger to drain.

## Trace from behavior groups to matrix outcomes

Each YAML scenario has one primary requirement. The table links companion comparisons when one schedule exercises several requirements. A matrix cell describes a scoped result domain for its scenario. `planned` schedules an active check with its stated basis. `gap` needs evidence or authority, `na` identifies an inapplicable outcome within an applicable scenario, and `out-of-domain` assigns work outside this leaf. Deferred and out-of-domain scenarios carry reasons. All rows here describe plans or dispositions.

| Group | Requirement and checkpoint | Scenario IDs and matrix disposition |
|---|---|---|
| `G-SELECT` | `ARB-SELECT` · `CK-SELECT` | `S-SINGLE`, `S-CONTEND` planned. `S-READY-PREFIX`, `S-MASK-SWEEP`, `S-TRANSITION`, `S-HISTORY` supply companion valid and selection checks. |
| `G-HANDSHAKE` | `ARB-READY` · `CK-READY` | `S-READY-PREFIX` planned. `S-MASK-SWEEP` checks each bit for every mask and ready value. |
| `G-HANDSHAKE` | `ARB-ACCEPT` · `CK-ACCEPT` | `S-MASK-SWEEP` planned for eligibility. `S-SINGLE`, `S-CONTEND`, `S-TRANSITION`, `S-PAYLOAD`, `S-PREEMPT`, `S-NONPREEMPT`, `S-REPLENISH`, `S-SERVICE-CONTROL`, `S-HISTORY`, `S-ENV-HOLD` check shared events and completion. `S-IDLE` checks zero accepts. |
| `G-FORWARD` | `ARB-FORWARD` · `CK-PAYLOAD` | `S-PAYLOAD` planned, with full comparisons also in selection, release and service scenarios. |
| `G-FORWARD` | `OPEN-CHI-01` · `CK-CHI-OPEN` | `S-CHI` gap for approved encodings and meanings. `S-PARENT-PROTOCOL` assigns system effects out-of-domain. |
| `G-EMPTY-CAPACITY` | `ARB-EMPTY` · `CK-EMPTY` | `S-IDLE`, `S-TRANSITION` planned. Finite histories repeat the raw idle check in their tails. |
| `G-EMPTY-CAPACITY` | `ARB-CAPACITY` · `CK-CAPACITY` | `S-HISTORY` planned for current-input dependence and absence of visible replay. `S-ABSENT-LEAF` assigns absent operations out-of-domain. |
| `G-PREEMPT-STABILITY` | `ARB-PREEMPT` · `CK-PREEMPT` | `S-PREEMPT`, `S-NONPREEMPT` planned for the arrival/release pair and its control. |
| `G-PREEMPT-STABILITY` | `OPEN-STABILITY-01` · `CK-STABILITY-OPEN` | `S-STABILITY` gap for the actual irrevocability contract. |
| `G-SERVICE` | `ARB-PREEMPT` · `CK-SERVICE-PROBE` | `S-REPLENISH`, `S-SERVICE-CONTROL` planned for the finite prefix and its control. |
| `G-SERVICE` | `OPEN-FAIR-01` · `CK-FAIR-OPEN` | `S-FAIR` gap for required policy and any production service bound. |
| `G-ENV-CONTRACT` | `ARB-ENV` · `CK-API` | `S-ENV-HOLD` plans the native positive history. `S-ENV-NEGATIVE` tracks facility qualification outside the leaf functional domain. |
| `G-ENV-CONTRACT` | `OPEN-CONTRACT-01` · `CK-CONTRACT-OPEN` | `S-CONTRACT` gap for normative expectations, production histories and actual sampling. |
| `G-VERIFICATION` | `OPEN-VERIFY-01` · `CK-BIND`, `CK-COVER`, `CK-VERIFY-OPEN` | `S-BIND` pairs native settled comparisons with inventory and fixture selftests. `S-COVER` plans checked qualification. `S-SIGNOFF` is a gap for actual run, closure and approvals. |

Provisional `ENV-001`, `ENV-002` and `ENV-004` assign offer retention, consumer accounting and settled sampling to the harness roles at this cut. `CK-API` still requires paired legal and single-fault controls for `S-ENV-NEGATIVE`. Existing selftests are `tests/test_environment.py::test_intent_rejection_never_drives_or_consumes_a_sample` for withdrawal and held-field mutation, `tests/test_environment.py::test_sampling_guard[early]` for early sampling, and `tests/test_reference_model.py::test_injected_consumer_log[spurious-at-stall]` for a false consumer event. `tests/test_arbiter_scenarios.py::test_consumer_log_rejects_delivery_during_ready_high_idle` adds a false consumer event for the retired UID at the first ready-high idle sample. The same prepared sample then uses the unchanged empty consumer log and the checker finishes with one delivery and two ready-high idle samples. This selftest has facility scope.

The arbiter verification owner closes facility qualification when each isolated fault triggers its specified diagnostic and its paired unmodified control completes. For the idle injection, the unchanged lane-7 record must have one shared accept and two checked ready-high idle samples, and the edited copy must raise the `CK-API` consumer-accounting diagnostic at the injected sample. These controls carry facility evidence only. The native `S-ENV-HOLD` retains the full comparison and completion obligations. [Accepted ENV clauses](../design/arbiter.md) · [CK-API](../design/arbiter.md)

## Oracle sources and distinguishing controls

| Oracle | Planned computation and applicability |
|---|---|
| Input-derived characterization model | From the driven input record, cross-checked against settled input readback, build the set of offered lanes and choose its minimum if nonempty. Predict egress valid from set nonemptiness. Construct the ready vector separately as all zero for ready low, a prefix through the minimum for ready high and a winner, or all one for ready-high empty. Select the entire input tuple from the minimum lane, using the current lane-15 tuple for empty raw bits. Predict the shared accept from consumer readiness and the input offer set. In histories the input schedule predicts when each planned UID should retire. Sources are RTL2Spec `P-SELECT`, `P-HANDSHAKE`, `P-FORWARD`, `P-EMPTY`, `ENV-001/002/004` and D303 in the mapped `task-000004` sources. This set-and-tuple computation characterizes the candidate policy without copying the RTL mux chains or reading any DUT output into expected values. |
| Hand-entered cases | Under the same inferred policy, ready-high empty has 16 readies asserted, zero accepts and current lane-15 raw bits. Ready-high `{15}` also has 16 readies asserted, with exactly `{15}` and one egress accept. Ready-high `{0,15}` has only lane 0 ready and accepted. Ready-low `{15}` and `{0,15}` retain the corresponding selected bits with all readies and both accepts zero. For a stalled `{15}` followed by `{0,15}`, hand-enter visible source 15 then 0 and drain 0 then 15. Reverse the arrivals for the control, expecting source 0 throughout both stalls and the same drain lane order with the old UID first. Freeze these expectations and a fixed two-offer release trace independently of the model. They distinguish max-index selection, own-valid or one-hot ready, a locked grant, and ready-only acceptance. |
| Property-based controls | For fixed valid and payload inputs, changing only ready keeps valid and the full raw tuple equal. For identical current inputs after different completed histories, all outputs must agree. The exact ingress set and egress event must agree with the input expectation as well as each other. Holds and consumer accounting are separate harness properties derived from `ENV-001/002/004` and `CK-API`. The first two properties are scoped to settled characterization under `P-SELECT`, `P-FORWARD`, `P-EMPTY` and the unbuffered leaf structure. |
| Normative oracle | `S-CONTRACT` remains a gap. Register an applicable independent, versioned arbiter/interface contract and reconcile its policy, idle raw-bit obligations, histories, sample event and field rules with the baseline wiring. Compare any difference explicitly. Neither the independent software computation nor agreement between accepted RTL-derived sources establishes production correctness. |

Later self-checks should reject representative bad algorithms on the frozen inputs, including highest-index or rotating selection, stale winner, ready-gated valid/payload, own-valid/one-hot/off-by-one ready and a ledger driven by counts alone. Inject wrong actual records separately to exercise high-bit truncation, cross-lane field mixing, wrong/missed/duplicate or unscheduled UID, absent matching ingress/egress events and an early sample. Pair each injection with the unmodified record. The frozen cases and properties check semantic distinctions. Injected records check comparator sensitivity and confer no RTL mutation or hardware coverage credit.

## Required coverage and sampling plan

| Goal | Qualified event and required cross | Scenario sources |
|---|---|---|
| `COV-NORMAL` | Checked shared accept at a designated history sample. Keep winner (all 16) × field (all ten) × data mode (zero, one, alternating, walking bit). Compare full DAT and identity. | `S-SINGLE`, `S-PAYLOAD` |
| `COV-BOUNDARY` | Checked accept or settled valid stall. Keep all 120 two-lane masks and full contention at both ready values and concurrency count × lowest index × ready. Use a witness for each feasible cross cell with `1 <= count <= 16` and `0 <= lowest <= 16-count`. Keep all 120 ordered priority preemption pairs, credited from the two checked ready-low samples with old and new masks and distinguishing payload. Check subsequent releases separately. | `S-SINGLE`, `S-CONTEND`, `S-PREEMPT`, `S-NONPREEMPT` |
| `COV-EMPTY` | Checked input-zero sample with ready at either value and changing lane-15 raw bits. Keep empty-side ready × transition direction using adjacent settled samples and compare both endpoints. | `S-IDLE`, `S-TRANSITION` |
| `COV-ERROR` | Checked valid snapshot at either ready value. Keep winner × sideband mode × ready, enumerating `respErr=0..3`, `poison=0..15` and all-zero, all-one and walking-bit `dataCheck`. This is bit forwarding under `OPEN-CHI-01`. | `S-PAYLOAD` |

Apply the applicable `CK-API`, `CK-SELECT`, `CK-READY`, `CK-ACCEPT`, `CK-PAYLOAD`, `CK-EMPTY` and `CK-PREEMPT` comparisons before awarding their event-class credit. An unqualified observation, unknown or unsettled input, violated history, missed comparison or harness-only negative earns zero applicable credit. Ready-high mask sweep observations report eligibility independently of checked transaction accepts. A stalled observation does not wait for a later handshake to qualify its stall bin. Empty events are keyed from the input mask. Keep separate evidence of release order and completed obligations.

Enumerate all 65,536 valid masks × both ready values for `CK-ACCEPT` and `CK-READY` without treating changes of mask as transactions. For payloads, preserve each required cross and use directed zero/one and complementary alternating values, walking one at each field's bit positions, and distinct lane/field/offer signatures. Target high bits of `data`, `dataCheck` and `be`, single-bit differences, zero/sparse/full `be` with nonzero data, and sideband-to-winner interactions. Vary one field while keeping unrelated fields distinctive and include mixed patterns with competing lanes to reveal a split source. Exhausting the product of all 354-bit tuples across lanes and masks is unnecessary for these distinguishing checks. Supplement with reproducibly seeded mixed patterns and constrained finite histories over winner locations, stall length, ready changes and UID reuse of payload IDs. Preserve all required pairs and crosses before supplemental sampling. Choose bounded hold, arrival, replenishment and release schedules that distinguish retention, rotation and identity faults. Arbitrary longer histories and higher-order field interactions remain sampled. X/Z, production reachability or field legality, allowed withdrawals, parent capture and physical timing await their respective contracts and observations.

Functional goals, including the ToffeeUT default 100% where unspecified, and required scenario and gap review remain as configured. The one-file 561-line closure retains native goals of 99% line, 99% branch and 90% toggle. Later use the signed full native run's instrumented denominators, with explicit dispositions for residual zeros or missing data. [Coverage policy and current-build results](../../../manifest/arbiter.json)

## Later implementation and evidence

Plan tests around DAT offer occurrences, producer roles, consumer availability, observed delivery and bounded drain. Keep physical port names and drive/settle/readback in the environment binding. Test bodies should express singleton, contention, backpressure, arrival, release and completion through a transaction-level interface independent of pin names and sampling mechanics. Put the exhaustive combination probes and focused binding checks behind environment facilities. Keep the input-derived model, observed checker/ledgers and coverage qualification separate. Model checks exercise the frozen examples and properties, and harness tests exercise isolated negative records. Real DUT tests should reference exact `@pytest.mark.scenario` IDs and retain the run, node, checked comparisons, sample class and completion evidence. Later add a consistency self-check against the matrix, requirement/checkpoint trace, collected IDs and required event bins. Structural checks and markers convey plan linkage.

All five OPENs retain the owners and closure evidence stated below. `MMIOBridge` and the endpoints own parent capture, clock/reset/flush/cancel isolation, buffering or lock, routing and lifecycle where applicable. CHI integration owns DAT construction, field semantics, links and credits, decode and system response/retry/recovery. The leaf has no reset, clock, occupancy, independent response, replay, flush or cancel operation. Physical timing and glitch behavior belong to integration/timing evidence. The plan below does not claim execution or closure.

## Stage 9 scenario API and minimum API-test seed

Open the sole fixture with `async with env(sample_budget=N) as arbiter`, where `N` is a positive integer bound on designated samples. Construct `InputFrame(valid_mask, ready, lane_payloads)` with all three arguments, 16 ordered lane payloads, and ten ordered unsigned fields per lane (see the field order above). Lane/field containers are tuples or lists, not mappings; mutable lists are copied. Python rejects unknown and missing constructor or method arguments. No unused-lane fields default to zero. Port values are exact integers, not booleans or coerced strings. `evaluate(frame, kind=SampleKind.HISTORY, offers=..., series=0)` requires a map from every valid lane (integer 0–15) to a distinct harness UID (integer or string), and an explicit `{}` for the empty history sample. Pending offers preserve their UID and full DAT until accepted; retired UIDs cannot be reissued in that environment. The separate snapshot and mask-sweep modes take no UIDs and report eligibility, not deliveries. `series` is a nonnegative label for adjacent samples; it does not reset or reassign obligations. Optional `FieldProbe` metadata names a known DAT field and data mode; it does not override the checked bits or guarantee coverage credit.

Admission checks run before changing the series, driving pins or consuming the sample budget. A rejected call makes no progress. A valid call presents the authored inputs through the sole driver, takes one real native settle, and returns a `CheckedSample` for that immutable all-channel observation. The first drive of a new UID is its offer; a held drive is not a new offer. Stall can expose a valid full tuple without either side accepting. A history handoff requires both predicates on the *same* sample: exact valid-and-ready ingress set and egress valid-and-ready. `accepted_uid` attributes that checked handoff to the input-side occurrence; it is not an observed UID pin, a later response, or evidence of parent/CHI completion. Check every ready bit, valid, full payload and both predicates before ledger retirement or coverage. `finish()` (also checked on normal fixture exit) requires all history UIDs delivered once with no pending offers and two consecutive checked ready-high idle samples at the end, within the authored bound. It does not drive, wait, synthesize a delivery, or cancel anything.

For the future `@pytest.mark.api` / `S-SINGLE` test use this four-sample history. In `FIELD_WIDTHS` order define the complete input tuples up front:

```python
from coverage import SampleKind
from transactions import InputFrame

DISTRACTOR = (0, 0, 0, 0, 0, 0, 0, 0, 0, 0)
OFFER = (0x421, 0xA53, 2, 1, 3, 1, 0x80000000,
         (1 << 255) | 0xA5, 0x80000003, 0xD)
IDLE_RAW = (0x152, 0x604, 1, 2, 0, 0, 0x01000001,
            (1 << 254) | 0x5A, 0x41200004, 0x2)
UID = "lane15-first"
# Each expected tuple is (all 16 ready bits, out valid, full raw DAT,
#                         ingress accept lanes, egress accept, history UID).
PLAN = (
    (InputFrame(0x8000, 0, (DISTRACTOR,) * 15 + (OFFER,)), {15: UID},
     (0x0000, 1, OFFER, (), False, None)),
    (InputFrame(0x8000, 1, (DISTRACTOR,) * 15 + (OFFER,)), {15: UID},
     (0xFFFF, 1, OFFER, (15,), True, UID)),
    (InputFrame(0, 1, (DISTRACTOR,) * 15 + (IDLE_RAW,)), {},
     (0xFFFF, 0, IDLE_RAW, (), False, None)),
    (InputFrame(0, 1, (DISTRACTOR,) * 15 + (IDLE_RAW,)), {},
     (0xFFFF, 0, IDLE_RAW, (), False, None)),
)
```

Use budget 4; evaluate each row once as `SampleKind.HISTORY` and assert the result against its authored tuple, in order. Compare settled input readback to that row's frame and compute only the *actual* accept predicates from the returned observation. Assert that the sole delivered UID is `lane15-first`, with no replay in either idle sample; require finish. The fixed expected rows come from the hand-entered `{15}` and empty cases above (`P-SELECT`, `P-HANDSHAKE`, `P-FORWARD`, `P-EMPTY`); they do not call the checker or derive expected from actual. Lane 15 distinguishes the full ready prefix from ready qualified by own valid or by a one-hot grant. Nonzero DAT under disabled bytes distinguishes full forwarding from masking; the changed nonzero idle tuple distinguishes current raw bits from zero or stale offer bits. This defines the next API test, not a result for it or the 16-lane `S-SINGLE` matrix.

The example is admitted only as a two-state port history under `ENV-001/002/004` in the [accepted design contract](../design/arbiter.md). `ENV-003` does not establish that MMIOBridge produces the chosen IDs, byte enables, errors or check bits under the applicable CHI revision. `ENV-005` does not establish where the parent captures or holds a stalled outlet. CHI and endpoint owners must provide field construction, legal examples and endpoint terminal rules (`OPEN-CHI-01`). MMIOBridge/consumer owners must provide baseline wiring, actual capture and hold/withdrawal rules (`OPEN-STABILITY-01`, `OPEN-CONTRACT-01`); design/interface owners must supply an applicable independent contract before the characterization is normative. The four-sample bound is a harness schedule, not a production service guarantee (`OPEN-FAIR-01`). Current exit approvals and coverage remain separate (`OPEN-VERIFY-01`).

## Stage 10 reference model and comparison boundary

`model.py` applies to `public-292ba8ef6 / DefaultConfig`, commit `292ba8ef6aa8095595a480d08030cbfbd1947259`, at `XSTop.core_with_l2.l2top.inner_l2cache.mmioBridge.mmio_txdat_arb` (`Arbiter16_CHIDAT`). The accepted leaf has 16 lanes indexed 0–15 and one DAT outlet. The ten unsigned fields occupy 354 bits in order: `tgtID` 11, `txnID` 12, `respErr` 2, `ccID` 2, `dataID` 2, `traceTag` 1, `be` 32, `data` 256, `dataCheck` 32 and `poison` 4. `InputFrame` freezes all 177 inputs, including the fields on invalid lanes. One unit of evaluation is one designated settled, fully assigned two-state sample of all those inputs and the 27 outputs. The leaf has zero register cycles and no clock, reset or storage. The sample index orders testbench observations. It carries no physical time unit or parent capture claim. See [the design scope and pin table](../design/arbiter.md#elaborated-interface-and-responsibility).

The registered design and quality-review documents are both RTL2Spec outputs from `task-000004`. Their accepted hashes are in `results/input_inventory.json`. Neither supplies an applicable independent behavioral contract. The computations below are independent of live measurements and the RTL mux implementation. Their policy remains inferred characterization. The fixed answers and properties provide cross-checks on that computation under the same source limits. See [the design source review and OPENs](../design/arbiter.md#independent-requirements-and-open-residuals).

| Clause and applicability | Expected computation and independent cross-check |
|---|---|
| `P-SELECT` D146–160, `CK-SELECT` | Form the set of requesting lane indices and take its minimum. Nonemptiness predicts outlet valid. Fixed solo-15 and `{0,15}` answers distinguish reversed or retained selection. Holding inputs while toggling only ready preserves winner, valid and raw DAT. |
| `P-HANDSHAKE` D162–176, D303, `CK-READY` / `CK-ACCEPT` | Construct a prefix of lane indices ending at the minimum valid lane, or use all lanes for an empty set. Ready low empties that prefix. Predict the accepted lane and egress event from the offered set and downstream ready. The table below fixes `0xffff`, `0x0001` and `0x0000` explicitly. A separate property can count the valid ready-marked lanes and require zero or one, with cardinality equal to the egress predicate. This property supplements the exact-lane and exact-vector checks. |
| `P-FORWARD` D178–192, `CK-PAYLOAD` | Index one whole authored tuple once, including at stall. The literal tuples below distinguish mixed-lane, masked-byte, ready-gated and narrowed results. |
| `P-EMPTY` D194–208, `CK-EMPTY` / `CK-CAPACITY` | At input zero, predict invalid and no accept, with the current lane-15 tuple on the raw pins. Vary only invalid lane-15 bits and check the literal raw answers. Identical complete current frames after different completed histories have equal pin predictions, regardless of earlier UID or winner. Characterizing raw idle bits leaves their production obligation open. |
| `P-FORWARD` D186, D282 and D316–317, `CK-PREEMPT` / `CK-SERVICE-PROBE` | Reevaluate the current input set at each settled sample. The fixed two-arrival traces below distinguish locking the stalled winner and granting on every new arrival. Finite release expectations apply to the declared schedule. |
| `ENV-001/002/004` D76–79, D226–229, `CK-API` | Freeze the producer map before driving. Keep each unaccepted `Transfer` (lane, UID and complete DAT) in model pending state. Retire only the input-predicted handoff, and require conservation and a two-sample ready-high idle tail within the authored bound. The fixed transfer sequences below and a pending-withdrawal control check these model obligations separately from the actual comparisons. |

`predict_leaf(InputFrame)` is stateless. `ArbiterModel.prepare(frame, kind=..., offers=...)` returns a frozen `PlannedSample` with that pin prediction, current planned offers and expected UID transfers. `commit(plan)` advances the model from the authored plan, and `finish()` checks the resulting prefix without consuming a slot. The model can be imported with the transaction records and standard library alone. `SNAPSHOT` and `MASK_SWEEP` yield eligibility predicates and leave the UID ledger empty. `HISTORY` predicts handoffs and keeps pending, issued and completed UIDs from the producer schedule. One UID identifies one offer occurrence and persists even when a different lane becomes visible. A later offer can reuse the lane or the 12-bit `txnID` with a new UID. UID metadata originates in the producer sequence and has no leaf pin. The transaction module owns the shared field schema and sample enum. The coverage module retains imports for existing callers.

`ArbiterEnvironment.evaluate` calls the checker to prepare before the drive. At the first settled observation `ArbiterChecker` checks settlement, sequence and series, then full input readback, egress valid, both accept predicates, all 16 ready bits and all ten raw DAT fields, in that order. In history mode it also compares the held observed ingress record, the observed leaf handoff against the harness consumer record, and the record against the frozen expected transfer. The default live consumer record represents the sampled shared handoff at this cut. The record-level entry allows an explicit consumer log for isolated controls. The checker fails on the first discrepancy. Its observed ledger uses actual ingress acceptance and the checked delivery record. Only a successful comparison commits the authored plan and yields a `CheckedSample` for coverage. The model consumes no DUT, monitor, actual ledger or coverage results when predicting or retiring a UID. The finish checks require both ledgers to reconcile and the already compared ready-high idle tail to be present. No drive, fictitious response or automatic cancellation supplies completion.

### Fixed answers for Stage 11 model self-checks

Use these hand-entered tuples in the field order above. Each nonlisted lane drives the explicit ten-zero tuple `Z`. In tables the letters in the raw column identify these literals. `data[255]` differs between `A` and `B`, `A` has zero byte enables with nonzero data, and `A` and `B` share `txnID=0xA51`.

```python
Z = (0, 0, 0, 0, 0, 0, 0, 0, 0, 0)
A = (0x401, 0xA51, 1, 2, 3, 0, 0, (1 << 255) | 0x25, 0x80000003, 0xB)
B = (0x712, 0xA51, 2, 1, 0, 1, 0x80000001, (1 << 254) | 0x5A, 0x40000004, 0x4)
C = (0x102, 0x053, 3, 3, 2, 0, 0x00000010, (1 << 192) | 0xC3, 0x80000007, 0x8)
```

The normal frame drives lane 0 with `A` and lane 15 with `B`. The `C` rows change only lane 15's payload on an invalid lane. Expected ready masks below enumerate the full vectors, with bit `i` corresponding to lane `i`. Expand masks into lane tuples for comparison with `LeafExpectation.ready_lanes`.

| Port probe | Valid mask | Ready | Lane 15 bits | Winner | Out valid | Ready mask | Raw | Ingress accepts | Egress accept |
|---|---:|---:|---|---|---:|---:|---|---|---|
| Empty low | `0x0000` | 0 | B | none | 0 | `0x0000` | B | `()` | false |
| Empty high | `0x0000` | 1 | B | none | 0 | `0xffff` | B | `()` | false |
| Empty changed | `0x0000` | 1 | C | none | 0 | `0xffff` | C | `()` | false |
| Solo 15 low | `0x8000` | 0 | B | 15 | 1 | `0x0000` | B | `()` | false |
| Solo 15 high | `0x8000` | 1 | B | 15 | 1 | `0xffff` | B | `(15,)` | true |
| Contention low | `0x8001` | 0 | B | 0 | 1 | `0x0000` | A | `()` | false |
| Contention high | `0x8001` | 1 | B | 0 | 1 | `0x0001` | A | `(0,)` | true |

Both independent sample kinds have `offers=()` and `transfers=()` in the resulting plan, including the ready-high probes. The history sequences below use a fresh model of budget six for each and `SampleKind.HISTORY`. Each named probe supplies all of the pin answers fixed in the table. Every `transfers` entry with a UID uses the explicitly shown lane and tuple.

| Step | 15-then-0 probe and producer map | Expected transfers | 0-then-15 probe and producer map | Expected transfers |
|---:|---|---|---|---|
| 0 | Solo 15 low `{15: "old15"}` | `()` | Lane-0-only low `0x0001`, `{0: "old0"}` | `()` |
| 1 | Contention low `{15: "old15", 0: "new0"}` | `()` | Contention low `{0: "old0", 15: "new15"}` | `()` |
| 2 | Contention high `{15: "old15", 0: "new0"}` | `(Transfer(0, "new0", A),)` | Contention high `{0: "old0", 15: "new15"}` | `(Transfer(0, "old0", A),)` |
| 3 | Solo 15 high `{15: "old15"}` | `(Transfer(15, "old15", B),)` | Solo 15 high `{15: "new15"}` | `(Transfer(15, "new15", B),)` |
| 4 | Empty changed `{}` | `()` | Empty changed `{}` | `()` |
| 5 | Empty high `{}` | `()` | Empty high `{}` | `()` |

The lane-0-only low row has winner 0, out valid 1, ready mask `0x0000`, raw `A`, ingress `()` and egress false. Both histories finish at step 5 with two distinct issued UIDs. The first changes visible source from 15 to 0 during stall and delivers new then old. The reverse keeps source 0 and delivers old then new. Both share the same contention input frame but differ in the input UIDs to retire. A post-drain comparison can use the exact `Empty changed` frame again in a fresh pure prediction and after either history. Its fixed answer includes zero accepts and raw `C`.

| Proposed wrong rule or bad record | Paired discriminator and required difference |
|---|---|
| Raw zero, old winner or stale lane-15 value in idle | `Empty high` then `Empty changed` requires raw `B` then `C`, with every predicate unchanged. Using a previous valid lane-0 tuple `A` before idle also distinguishes retention. |
| Highest index or grant rotation | `Solo 15 high` then `Contention high` in snapshots requires winner 15 then 0. Repeating `Contention high` as an independent snapshot keeps winner 0 regardless of the previous snapshot. |
| One-hot, own-valid or off-by-one ready | `Solo 15 high` requires all 16 ready bits and only lane 15 eligible. `Contention high` requires only bit 0 ready and only lane 0 eligible. `Empty high` independently requires all 16 ready bits with zero accepts. |
| Ready-gated valid/payload or stall treated as an accept | Contention low/high holds the entire frame except ready. Raw `A` and valid 1 persist while accepts change from `()/false` to `(0,)/true`. |
| Locked stalled selection, newest arrival always wins or completion by visibility, lane, count or `txnID` | Compare the two histories above. The held lane-15 offer in the first history must wait until step 3 even though it was visible at step 0. Distinct UIDs with equal `txnID` both complete. In a separate four-sample history, the first two samples use mask `0x0001` and ready 1. Both have winner 0, out valid 1, ready mask `0x0001`, raw `A`, ingress `(0,)` and egress true. Require `(Transfer(0, "first", A),)` then `(Transfer(0, "second", A),)` and finish after two `Empty high` samples. The alternative reusing `first` in the second row must be rejected as a reused UID before consuming a slot. |
| Withdrawal or corrupted delivery | In the first history, replace step 1 with `Empty low` and `{}` to reject withdrawal following the valid step 0. Separately compare hand-authored observations and logs to the unchanged history. Pair correct `Transfer(0, "new0", A)` at step 2 with an empty log, wrong UID or duplicate delivery, and pair zero logged transfers at step 1 with a spurious transfer. These are checker controls with fixed pin records, distinct from model mutations. |

Use the fixed values directly for the later self-checks. For broader property checks, vary authored frames while holding the specified inputs equal across each pair, and compare the full predicted pins and both predicates. Exercise each representative wrong expected variant against the applicable literal row or trace independently of DUT and model output. Keep checker injections separate from that exercise. These samples are prepared for Stage 11. The documented pin patterns and provisional holds do not constrain production reachability, withdrawals, outlet irrevocability, CHI semantics, X/Z behavior or physical timing. The five OPENs and their owners continue under the existing design requirements. Coverage goals and scenario plans remain in force.

### Stage 11 self-check entry and execution scope

The function-scoped `reference_model` in `conftest.py` constructs `ArbiterModel` with a case-local budget. Use indirect parametrization when a case specifies that budget. The test commits only its authored model samples and explicitly checks `finish()` against the budget, UID ledger, and idle tail. The fixture owns no external resources. Snapshot checks also call the pure `predict_leaf` entry directly.

`tests/test_reference_model.py` transcribes the literal tables above. Its `selftest and modelcheck` selection checks all predicted pins and both accept predicates, the ordered handoffs, and the first assertion that rejects each wrong answer. It also checks that repeated cases can start at sequence zero and issue the same fixture-local UIDs. A separate `selftest` selection supplies authored pin records to the checker and changes only consumer logs. Targeted acceptance requires zero native execution or current DUT coverage credit in both selections. Recheck users of the shared native and environment fixtures for seed forwarding/registration, settled sampling, comparison, and teardown after moving the imports into the fixtures. Model agreement remains scoped to the inferred two-state leaf characterization and the stated harness schedules.

## Structured scenario and outcome plan

```yaml
kind: verification
dut: arbiter
behavior_matrix:
  - {scenario: S-SINGLE, outcome: Sole visible offer at either ready value and one shared accept, status: planned}
  - {scenario: S-CONTEND, outcome: Lowest-index visibility and ordered finite drain, status: planned}
  - {scenario: S-READY-PREFIX, outcome: Exact prefix readies distinct from accept eligibility, status: planned}
  - {scenario: S-MASK-SWEEP, outcome: Shared accept eligibility for each mask and ready value, status: planned}
  - {scenario: S-MASK-SWEEP, outcome: Per-offer terminal delivery, status: na, reason: Independent snapshots carry no issued offers. Designated history scenarios own UID delivery and drain.}
  - {scenario: S-PAYLOAD, outcome: Same-lane full-width forwarding on stall and accept, status: planned}
  - {scenario: S-IDLE, outcome: No accepts and current raw idle fields, status: planned}
  - {scenario: S-TRANSITION, outcome: Fresh selection and return to checked idle, status: planned}
  - {scenario: S-PREEMPT, outcome: Stalled winner changes and both UIDs drain, status: planned}
  - {scenario: S-NONPREEMPT, outcome: Higher-index arrival leaves stalled winner unchanged and both UIDs drain, status: planned}
  - {scenario: S-REPLENISH, outcome: Finite deferral followed by immediate eligible service, status: planned}
  - {scenario: S-SERVICE-CONTROL, outcome: First-sample service with no competing stream, status: planned}
  - {scenario: S-HISTORY, outcome: Equal results on equal current inputs and fresh service after completed histories, status: planned}
  - {scenario: S-ENV-HOLD, outcome: Valid hold and valid-qualified consumer accounting, status: planned}
  - {scenario: S-ENV-NEGATIVE, outcome: Harness detects invalid input history or invalid consumer accounting, status: out-of-domain, reason: Isolated ENV-001/002/004 faults exercise CK-API facility guards. The paired controls include the ready-high idle injection and unchanged consumer log.}
  - {scenario: S-BIND, outcome: Native export pin reconciliation and non-aliased full-width observations, status: planned}
  - {scenario: S-COVER, outcome: Credit only after the applicable comparisons at each event class, status: planned}
  - {scenario: S-CHI, outcome: Production-legal field values and semantics, status: gap, reason: CHI and endpoint owners must supply applicable CHI E.b rules and baseline wiring and approve the legal stimuli.}
  - {scenario: S-FAIR, outcome: Required service policy and wait bound, status: gap, reason: MMIOBridge and system owners must decide policy with admitted traffic and readiness assumptions.}
  - {scenario: S-STABILITY, outcome: Outlet hold through the actual acceptance interval, status: gap, reason: Consumer and parent owners must resolve ENV-005 and supply the real hold contract and enforcing layer evidence.}
  - {scenario: S-CONTRACT, outcome: Normative expected correctness and admissible interface domain, status: gap, reason: Design and interface owners with the assigned verifier must register an independent contract and confirm real wiring and capture.}
  - {scenario: S-SIGNOFF, outcome: Run-bound verification closure and applicable approvals, status: gap, reason: Verification and approval owners require current execution evidence and separately applicable physical and formal artifacts.}
  - {scenario: S-PARENT-PROTOCOL, outcome: Protocol lifecycle and system error effects, status: out-of-domain, reason: The leaf only forwards DAT bits and acceptance. CHI and integration owners observe these effects at the actual endpoints.}
  - {scenario: S-ABSENT-LEAF, outcome: Reset or cancellation of retained work and separate response or replay, status: out-of-domain, reason: The leaf has no such state or operation. Applicable upstream and downstream effects belong to MMIOBridge and the endpoints.}
scenarios:
  - id: S-SINGLE
    requirement: ARB-SELECT
    stimulus: >-
      Start empty with no pending UID. For each i=0..15, producer i asserts io_in_<i>_valid with a distinct marked full DAT on its bits ports. All other producers remain invalid with known distractor fields. The consumer drives io_out_ready low for one external settled sample, then high for the next, with the offer held through both.
    expected: >-
      The consumer sees io_out_valid high and the same complete lane-i tuple at both samples. Stall has all readies zero and no accepts. Release has the prefix through i and accepts only the lane-i UID at both boundaries.
    oracle: Input-set characterization from P-SELECT and P-HANDSHAKE, with the lane-15 ready-low and ready-high fixed answers.
    completion: One stall plus one acceptance sample and the two ready-high idle tail samples per lane. Compare both predicates, full payload and per-UID completion.
    status: active
  - id: S-CONTEND
    requirement: ARB-SELECT
    stimulus: >-
      From empty per case, simultaneously drive marked DAT and valid from each selected ingress producer. Use all 120 two-lane masks, the full mask and a representative mask for every other feasible concurrency/lowest-index cell with two or more contenders. S-SINGLE supplies the one-offer cells. All other producers drive valid low and known bits. With io_out_ready=0 take a settled stall sample. Keep each offer held and switch io_out_ready to 1 for the next external settled sample and the rest of the drain.
    expected: >-
      The minimum lane supplies io_out_valid and the complete tuple with either ready value. All lanes stall initially. On release, check all 16 readies and both accepts, then observe outstanding UIDs in ascending lane order as accepted producers retire.
    oracle: P-SELECT, P-HANDSHAKE and P-FORWARD characterization with the fixed 0-versus-15 control and ready-only invariance.
    completion: One stall plus N accepts for the N initial UIDs with no new arrivals, then two ready-high idle tail samples per mask.
    status: active
  - id: S-READY-PREFIX
    requirement: ARB-READY
    stimulus: >-
      With no transaction prestate, DAT producers assign full distinct payloads and drive independent valid masks empty, {15}, {0,15} and a middle winner with a higher-index competitor. Drive consumer io_out_ready at 0 and 1 with fields and mask unchanged within each pair. Sample after each drive settles at the external point.
    expected: >-
      Observe all 16 ready outputs. Ready low gives all zero. Ready high gives all one for empty and {15}, only lane 0 for {0,15}, and exactly through the middle winner in the middle case. Compare eligibility separately, including no ingress or egress accept for empty despite 16 high readies and exactly lane 15 plus egress for ready-high {15}.
    oracle: Hand-entered vectors from P-HANDSHAKE and quality review L15, cross-checked against the input model.
    completion: Compare every ready bit, valid, raw tuple and both eligibility predicates for every pair. No transaction ledger is issued.
    status: active
  - id: S-MASK-SWEEP
    requirement: ARB-ACCEPT
    stimulus: >-
      From independent two-state assignments with no prior offer obligations, each of the 16 DAT producers drives marked full io_in_<i>_bits values and its valid bit of the mask. Drive consumer io_out_ready=0 then 1 for each of the 65,536 masks. Read all ingress and outlet ports together at each external settled sample.
    expected: >-
      For a nonempty mask with ready high expect the ingress set to be exactly the minimum lane and the egress predicate true with its full tuple. Otherwise expect empty set and false, with any valid stalled winner still visible and an empty mask supplying raw lane-15 bits. Check all 16 prefix ready bits and valid independently from the two eligibility predicates.
    oracle: Input-set and ready-vector model from P-SELECT, P-HANDSHAKE, P-FORWARD and P-EMPTY, cross-checked with S-READY-PREFIX.
    completion: Close 131,072 checked snapshot entries, including both ready values per mask. Two contiguous mask ranges use one environment per parameter to respect the Toffee same-tick settle limit. Adjacent assignments create no history or transfer ledger.
    status: active
  - id: S-PAYLOAD
    requirement: ARB-FORWARD
    stimulus: >-
      From empty per pattern, place a full DAT with the directed field modes on each designated winner k in turn by asserting io_in_<k>_valid and driving its bits. Give each other producer different known field markings. In mixed-source trials assert at least one higher-index competitor valid and retain its distinguishable DAT. Drive io_out_ready=0 then 1 on successive external settled samples while holding all offers. Exercise every required winner/field/mode and winner/sideband/ready cell described above.
    expected: >-
      At stall and release compare all 354 output bits to the same chosen ingress tuple. Include upper bits and data with disabled bytes. The ready-only change keeps valid and the full payload equal while changing the eligibility. Stall has zero accepts and release accepts exactly the predicted UID at both boundaries.
    oracle: Input tuple and P-FORWARD with ready-only invariance and high-bit and lane-mix sensitivity controls. Field values have raw-bit scope under ENV-003.
    completion: One checked stall then N checked accepts for the N issued UIDs, including any held competitors, followed by two ready-high idle tail samples per pattern.
    status: active
  - id: S-IDLE
    requirement: ARB-EMPTY
    stimulus: >-
      Begin with no issued offers. Each DAT producer drives io_in_<i>_valid=0 and known full bits. At each value of consumer io_out_ready, switch between two distinguishable full lane-15 tuples that are each nonzero and differ in every field. Toggle traceTag from 0 to 1. Use different known patterns on other lanes. Take each external settled idle sample after the drive.
    expected: >-
      Egress valid is low and all 16 readies follow consumer ready. Both accept predicates remain zero or empty as appropriate. All ten raw outlet fields follow current lane 15 even as its fields change.
    oracle: P-EMPTY and the hand-entered empty control distinguish constant zero, wrong-lane default and retained payload.
    completion: Check both raw patterns at both ready values with zero consumed IDs. The ready-high pattern pair supplies two idle samples and no outstanding transfers.
    status: active
  - id: S-TRANSITION
    requirement: ARB-EMPTY
    stimulus: >-
      Begin all-invalid with known distinct current lane-15 bits at the external settled sample. Run both initial idle ready values. A non-15 DAT producer then raises its valid with fresh marked bits, others stay invalid, and the consumer drives io_out_ready high for its designated settled accept sample. Retire that UID before the next settled sample and update the invalid lane-15 bits. Exercise both ready values at this first return-to-empty sample in independent histories.
    expected: >-
      On each empty endpoint compare readies, zero valid, zero accepts and current lane-15 raw bits. On the adjacent valid endpoint compare first-settlement valid, the predicted fresh full payload, exact prefix readies and the two shared accepts for the one UID. The return to empty carries no replay.
    oracle: Input schedule and P-EMPTY, P-SELECT and P-HANDSHAKE plus the fixed empty control.
    completion: >-
      One accept for the single UID, then two ready-high idle tail samples. The first return-to-empty sample counts as the first tail sample when ready is high. With a ready-low return sample, add two ready-high idle samples after it. Cover both directions at both empty-side ready values.
    status: active
  - id: S-PREEMPT
    requirement: ARB-PREEMPT
    stimulus: >-
      From empty for each ordered pair (old j, new i) with i<j, producer j asserts io_in_<j>_valid with a marked full DAT. The consumer holds io_out_ready=0 across two external settled samples. Between them producer i asserts valid with its distinct full DAT while j holds all pins. Other lanes are invalid with known bits. Then the consumer raises ready and arrivals stop for the two settled drain samples.
    expected: >-
      Visible source changes from j to i as the new inputs settle. At both stalls egress valid stays high, readies stay zero and neither side accepts. In the drain compare full payload and both predicates for new i first and old j next, with j held until its own accept.
    oracle: P-SELECT and P-FORWARD with D186 and CK-PREEMPT, plus the independently entered 15-then-0 arrival answers. Applicability is the unrestricted provisional leaf history under unresolved ENV-005.
    completion: For all 120 pairs check the two stalled snapshots, two exact shared accepts and two ready-high idle tail samples. Account for the old and new UIDs exactly once.
    status: active
  - id: S-NONPREEMPT
    requirement: ARB-PREEMPT
    stimulus: >-
      From empty, order the boundary pair in reverse. Producer 0 raises io_in_0_valid and drives its marked full DAT first. Producer 15 raises io_in_15_valid and drives distinct full DAT before the second external settled sample. Consumer io_out_ready remains low for both stalls and producer 0 holds. Other producers drive valid low and known fields. Raise ready after the second stall with no new arrivals.
    expected: >-
      The visible valid tuple remains from lane 0 after lane 15 arrives. Readies and accepts remain zero through both stalls. On release compare the old lane-0 UID then the new lane-15 UID in two shared accepts.
    oracle: Hand-entered same-pair reversed arrival control from P-SELECT and CK-PREEMPT. It distinguishes priority from reacting to every new arrival.
    completion: Two stalls plus two drain accepts with both UIDs delivered once, then two ready-high idle tail samples.
    status: active
  - id: S-REPLENISH
    requirement: ARB-PREEMPT
    stimulus: >-
      From empty, producer 15 raises io_in_15_valid with one marked DAT and holds the full offer. Producer 0 raises io_in_0_valid with a distinct DAT and offers K fresh UIDs in succession, one at each ready-high external settled sample. Use K=1 and K=4 as finite prefixes. After each scheduled accept, retire the lane-0 UID before driving its successor. Use repeated txnID with other fields distinguishing successive UIDs. Other lanes drive valid low with known bits. Stop lane-0 arrivals after the Kth accept and keep consumer io_out_ready high.
    expected: >-
      Each prefix sample accepts only the scheduled lane-0 UID and its full DAT at both boundaries while lane 15 remains pending. At the first eligible settled sample without the lane-0 offer, accept the held lane-15 UID. Compare all readies and raw payload as well as accept events.
    oracle: Input schedule plus the fixed-priority candidate in D154 and D282 and the CK-SERVICE-PROBE finite trace. Rotating selection or retirement by txnID changes the K=4 result.
    completion: K checked lane-0 accepts plus the one-offer drain, then two ready-high idle tail samples, with every UID retired once.
    status: active
  - id: S-SERVICE-CONTROL
    requirement: ARB-PREEMPT
    stimulus: >-
      Start empty. Replay the same lane-15 DAT at io_in_15_bits with valid high on its first external settled offer sample. Match consumer io_out_ready=1 and the invalid lanes' known driven fields, with lane 0 invalid throughout and no competing arrivals.
    expected: The producer and the consumer accept the lane-15 offer at its first settled sample. The full lane-15 tuple is visible and all readies are high.
    oracle: Fixed first-eligible-sample control under P-HANDSHAKE and CK-SERVICE-PROBE for this input schedule.
    completion: One correct shared accept for the only UID and two ready-high idle tail samples.
    status: active
  - id: S-HISTORY
    requirement: ARB-CAPACITY
    stimulus: >-
      Compare first fully driven evaluation with two completed prefixes. In one prefix producer 0 drives marked valid DAT while ready is high, then retires it. In the other producer 15 drives a different valid DAT, holds it for one ready-low settled stall, then retires after a ready-high settled accept. Complete each prefix with two ready-high idle samples driven by all producers. For both histories and first evaluation, set identical full current input assignments and compare at external settlement. Use empty inputs and a fresh marked valid offer from producer 7 with both consumer ready values. Separately, in snapshots without a ledger, change only the full DAT of the currently valid lane while retaining the mask and ready.
    expected: >-
      Matching current inputs yield identical all-pin responses regardless of prior winner and stall history. Idle exposes current lane-15 bits and zero accepts. The fresh DAT is visible at its first settlement, with zero accepts at ready low and a shared accept when ready high. Independent field probes follow the changed current bits without retention.
    oracle: Current-input equality property and P-EMPTY and CK-CAPACITY characterization, with the zero-storage structure sourced to accepted RTL L2-L560.
    completion: >-
      Compare all matching snapshots. Each prefix accepts its single UID and drains to its two idle samples. In each fresh-offer history, hold through any single stalled sample, accept once at ready high and observe two ready-high idle tail samples. Snapshot-only field changes have no UID drain.
    status: active
  - id: S-ENV-HOLD
    requirement: ARB-ENV
    stimulus: >-
      From an empty ledger producer 7 asserts io_in_7_valid with a known marked full DAT while others drive invalid with known bits. The consumer drives io_out_ready=0 for two external settled samples and 1 for a third. The producer holds valid and every field through sample three, then retires.
    expected: >-
      Input assignment and settled readback agree. The pending lane's valid and full payload are held. The harness consumer records zero events at stall and idle and one at the ready-high valid sample. Separately compare the two DUT accept predicates, full payload and UID under CK-ACCEPT.
    oracle: Provisional ENV-001/002/004 and CK-API for harness hold and logging, plus independent input-derived characterization for the leaf.
    completion: Two stalls, one checked shared accept, one matching consumer log entry and two ready-high idle tail samples with empty ledgers.
    status: active
  - id: S-ENV-NEGATIVE
    requirement: ARB-ENV
    stimulus: >-
      Use isolated harness records of the physical roles at designated settled samples. Start from a passing S-ENV-HOLD-shaped record with producer 7 valid and carrying full marked DAT at two stalls with consumer ready low, a ready-high release and a checked idle tail. In separate copies, remove valid on the pending lane before release, flip one held field bit, or add a harness consumer event at stall or at an all-invalid ready-high sample. Also present an early sample marker to the input-sampling guard. Keep these copies in the harness self-check.
    expected: >-
      Reject withdrawal, mutation, false consumption and early sampling at their respective guards; the unmodified control satisfies them. These record edits produce facility diagnostics with no DUT outcome or functional bin credit.
    oracle: ENV-001/002/004 and CK-API harness properties, with paired unmodified records.
    completion: Each injected fault is diagnosed and isolated with no live DUT ledger. The positive record includes its accept and two idle tail samples.
    status: out-of-domain
    reason: These isolated facility faults exercise provisional ENV-001/002/004 and CK-API guards. The paired diagnostics and ready-high idle control are linked in the prose above.
  - id: S-BIND
    requirement: OPEN-VERIFY-01
    stimulus: >-
      With the current native export and no outstanding offers, reconcile the exact listed pin names, directions and widths. Each DAT producer drives its own distinct in-width io_in_<i>_bits and alternates the singleton io_in_<i>_valid; others are invalid with known bits. Drive consumer io_out_ready=0 for external settled readbacks and include an all-invalid control. Vary upper bits of data, dataCheck and be and field markings to expose aliases. Treat each assignment as an independent probe.
    expected: >-
      The export represents 204 pins, 177 inputs and 27 outputs, with all 16 lane interfaces and the outlet mapped at full width. Settled input readbacks agree with the drive, the valid raw tuple matches its marked lane, and idle raw fields follow lane 15. No shared accept occurs.
    oracle: Accepted RTL L2-L207 and ports.csv for binding, P-SELECT and P-FORWARD and P-EMPTY for raw-bit characterization.
    completion: Reconcile every pin and compare readbacks, all readies, valid and full observable output vectors for the directed probes. Report missing, aliased or narrowed bindings as facility errors. No issued UIDs.
    status: active
  - id: S-COVER
    requirement: OPEN-VERIFY-01
    stimulus: >-
      From empty use the physical DAT producer and io_out_ready drives of the coverage-source histories above, including singleton and contention, stalled arrival, ready-high release, all-invalid transitions and sideband tuples. Record each designated external settled sample with its applicable checks. In separate harness controls reuse a qualified record with a comparison missing or failed, an early marker or a violated hold. Include pure idle, valid stall and shared accept records to exercise cross-class filtering.
    expected: >-
      Award each required cross only at its own checked event class and when the comparisons required for that bin pass. No accept credit during stall or idle. No applicable credit for invalid control records. Preemption coverage uses its two stalled samples; release and completion are accounted for separately.
    oracle: RTL2Spec Coverage Summary D269-D272, D307 and design CK-COVER for qualification. Use hand-labeled event records independently of bin implementation.
    completion: Reconcile the required bins and witnesses with their checked records and exclusion controls. Live histories use the respective finite drains, including two ready-high idle tail samples. Report missing comparisons or bins explicitly.
    status: active
  - id: S-CHI
    requirement: OPEN-CHI-01
    stimulus: Await production DAT encoding and cross-field constraints for the assigned cut.
    expected: Check approved legal encodings and field semantics at the applicable interfaces once defined.
    oracle: Pending applicable CHI E.b clauses and MMIOBridge producer and consumer contracts.
    completion: CHI, MMIOBridge and endpoint owners provide and approve clauses, wiring and legal examples, including be, IDs, respErr, dataCheck and poison.
    status: deferred
    reason: Only raw forwarding is scoped now. Legal encodings and reachability need owner contracts and evidence before normative tests.
  - id: S-FAIR
    requirement: OPEN-FAIR-01
    stimulus: Await approved traffic and consumer readiness constraints for service histories.
    expected: Apply the required policy and any service bound to tracked offers at the responsible interface.
    oracle: Pending MMIOBridge and system owner approval of priority and service requirements.
    completion: Owners register approved policy, traffic/readiness assumptions, observation layer and any required bound, then collect applicable service evidence.
    status: deferred
    reason: Finite replenishment and release characterize declared schedules only. Neither policy acceptance nor a production finite-wait guarantee is established.
  - id: S-STABILITY
    requirement: OPEN-STABILITY-01
    stimulus: At the authorized integration cut, pair a stalled later higher-priority arrival with any approved hold mechanism or traffic restriction. Preserve S-PREEMPT as the unrestricted leaf control.
    expected: Observe every output field, valid and ready through actual acceptance against the consumer hold interval once defined.
    oracle: Pending downstream hold/acceptance contract and MMIOBridge wiring or traffic restrictions resolving ENV-005.
    completion: Consumer and MMIOBridge owners supply the contract and baseline evidence for any external lock, buffer, arrival constraint or approved reselection, and validate the actual observation point.
    status: deferred
    reason: ENV-001 producer holds alone do not establish outlet irrevocability. The hold requirement and enforcing layer remain open.
  - id: S-CONTRACT
    requirement: OPEN-CONTRACT-01
    stimulus: Review settled comparisons and provisional histories against the independent baseline contract when registered.
    expected: Reconcile required priority, ready and shared acceptance, payload and idle rules, capacity, hold and withdrawal, real capture and X/Z scope. Retain disagreements with characterization.
    oracle: Pending applicable versioned independent arbiter and interface contract, including baseline parent mapping and applicable dependency revision.
    completion: Verifier gc and design and endpoint owners register evidence, approve legal stimuli and actual sample obligations, and review expected model and distinguishing controls.
    status: deferred
    reason: The available RTL2Spec sources characterize the leaf. Independent correctness and production applicability require separate owner evidence.
  - id: S-SIGNOFF
    requirement: OPEN-VERIFY-01
    stimulus: Later execute the registered native build, smoke and selected full regression. Schedule any required assertion compilation, formal, synthesis and timing work in its authorized scope.
    expected: Apply configured functional and native targets and exit criteria to run-bound compared and completed scenarios and residuals. Obtain separate applicable approvals.
    oracle: Design exit obligations, COVERAGE-POLICY.json and any future applicable independent contract or formal and physical sign-off criteria.
    completion: Verification owner obtains current build/export and signed full results with exact nodes, checked comparisons, completion and coverage. Formal, integration and timing owners supply applicable results, and design owner supplies any authorized final sign-off.
    status: deferred
    reason: Execution and approvals are pending. Accepted RTL2Spec document provenance has its own review scope.
  - id: S-PARENT-PROTOCOL
    requirement: OPEN-CHI-01
    stimulus: Use actual supported CHI and MMIOBridge producer, consumer and link events in the applicable integration scope.
    expected: Evaluate field construction, link and credit behavior, decode, error response, recovery and final transaction completion according to the applicable endpoint contracts.
    oracle: Pending CHI E.b and baseline integration evidence as in S-CHI.
    completion: CHI, MMIOBridge and endpoint owners identify responsible interfaces and capture evidence for the required effects there.
    status: out-of-domain
    reason: The leaf exposes payload bits and shared acceptance, with no independent protocol-effect observation. System-level tests belong at the integration boundary.
  - id: S-ABSENT-LEAF
    requirement: ARB-CAPACITY
    stimulus: No leaf operation is available for clock/reset, flush, cancel, enqueue, replay, recovery or separate response. Parent owners define any applicable parent triggers.
    expected: No leaf storage or separate event is part of this cut. Any buffered work, isolation, teardown and endpoint lifecycle require observations at the responsible layer.
    oracle: Accepted RTL L2-L560 and the design responsibility map, with parent semantics pending.
    completion: MMIOBridge and endpoint owners supply the actual capture, storage, reset and lifecycle contracts and observations if required. Timing owners supply applicable propagation or glitch evidence.
    status: out-of-domain
    reason: There is no leaf interface or state for these operations. This disposition leaves any parent obligation with its responsible owners.
```


## 2026-11-16 骨架记录（历史）

# Arbiter16_CHIDAT — Verification spec

状态：草稿，尚未实现验证。

## 范围与假设

TODO

## 要求到验证项

| 设计要求 ID | 场景与合法前态 | 独立预期依据 | 观察与 checker | 用例/覆盖 |
|---|---|---|---|---|

## 完成条件与缺口

TODO
## 接入状态（2026-11-16）

`l2/arbiter` 当前为显式失败骨架，尚未完成真实 DUT 环境、合法激励、独立 oracle、checker 或覆盖。源码和 RTL 的绑定见对应设计规格及 `ucv info`。

本 DUT 负责自身合同，父级负责跨接口协作。参数变体逐一记录实际选择与结果；先审查合同是否一致，再决定完整 testbench 的复用。未执行的构建、冒烟及功能回归保持未验证。

## Arbiter source line map

### Source versions and mapping scope

Revision 1 traces the two Markdown documents registered by `UTProject inspect` in `provided` mode for RTL2Spec `task-000004`, template `v6.0.0`, capture `Generic`, assigned baseline `public-292ba8ef6`. The design document has 671 physical lines and SHA-256 `fa13eadbb8723596c5467506d764bb76d05236776b8bc70c528e51c35e258e0a`. The quality review has 85 physical lines and SHA-256 `456b4a41743c6a512fa37e23eb88b4a50d167710c6134920497220453830a462`. The common RTL hash is `7d7a634202288715ae15c4562b02080f73b0169d3c4013bce984dbe86d7f36af`. Pin names and widths use the registered RTL and the accepted port inventory.

The ranges below use one-based inclusive physical lines. Blank lines have no entries. Each row names the primary checkpoint from `../design/arbiter.md`. The review table after the YAML gives companion checkpoints for lines that carry multiple independent obligations. `IGNORE` records editorial or provenance material with a reason. Re-review affected lines and companion links when a source hash, requirement or checkpoint changes. All checkpoints here are plans or OPEN dispositions.

```yaml
kind: line_map
dut: arbiter
sources:
  - path: inputs/rtl2spec/Arbiter16_CHIDAT_design_document_zh.md
    lines:
      - {start: 2, end: 2, checkpoint: IGNORE, reason: Document title identifies the artifact.}
      - {start: 4, end: 4, checkpoint: IGNORE, reason: Template version metadata.}
      - {start: 6, end: 6, checkpoint: IGNORE, reason: Editorial summary heading.}
      - {start: 8, end: 8, checkpoint: CK-CAPACITY}
      - {start: 10, end: 10, checkpoint: CK-CAPACITY}
      - {start: 12, end: 12, checkpoint: CK-BIND}
      - {start: 14, end: 15, checkpoint: CK-BIND}
      - {start: 17, end: 17, checkpoint: CK-BIND}
      - {start: 19, end: 19, checkpoint: CK-PAYLOAD}
      - {start: 20, end: 20, checkpoint: CK-READY}
      - {start: 22, end: 22, checkpoint: IGNORE, reason: Generic concept heading.}
      - {start: 24, end: 24, checkpoint: CK-SELECT}
      - {start: 25, end: 25, checkpoint: CK-CAPACITY}
      - {start: 27, end: 27, checkpoint: CK-CAPACITY}
      - {start: 29, end: 30, checkpoint: CK-CAPACITY}
      - {start: 32, end: 32, checkpoint: CK-VERIFY-OPEN}
      - {start: 34, end: 34, checkpoint: CK-VERIFY-OPEN}
      - {start: 36, end: 36, checkpoint: CK-VERIFY-OPEN}
      - {start: 38, end: 38, checkpoint: CK-VERIFY-OPEN}
      - {start: 40, end: 40, checkpoint: IGNORE, reason: Document control heading.}
      - {start: 42, end: 43, checkpoint: IGNORE, reason: Document-control table column labels and separator.}
      - {start: 44, end: 51, checkpoint: IGNORE, reason: 'Module and work-item identifiers, capture and project baselines, ownership and digest locator only.'}
      - {start: 52, end: 52, checkpoint: CK-VERIFY-OPEN}
      - {start: 54, end: 54, checkpoint: IGNORE, reason: Design overview heading only.}
      - {start: 56, end: 56, checkpoint: CK-CAPACITY}
      - {start: 58, end: 58, checkpoint: CK-SELECT}
      - {start: 60, end: 60, checkpoint: CK-CAPACITY}
      - {start: 62, end: 62, checkpoint: IGNORE, reason: Editorial label for the static fact list.}
      - {start: 64, end: 65, checkpoint: IGNORE, reason: Fact table column labels and separator.}
      - {start: 66, end: 66, checkpoint: CK-BIND}
      - {start: 67, end: 68, checkpoint: CK-SELECT}
      - {start: 69, end: 69, checkpoint: CK-READY}
      - {start: 70, end: 70, checkpoint: CK-EMPTY}
      - {start: 71, end: 71, checkpoint: CK-PAYLOAD}
      - {start: 72, end: 72, checkpoint: CK-CAPACITY}
      - {start: 74, end: 74, checkpoint: CK-API}
      - {start: 76, end: 77, checkpoint: CK-API}
      - {start: 78, end: 78, checkpoint: CK-CHI-OPEN}
      - {start: 79, end: 79, checkpoint: CK-API}
      - {start: 80, end: 80, checkpoint: CK-STABILITY-OPEN}
      - {start: 82, end: 82, checkpoint: CK-ACCEPT}
      - {start: 84, end: 85, checkpoint: IGNORE, reason: Acceptance table column labels and separator.}
      - {start: 86, end: 88, checkpoint: CK-ACCEPT}
      - {start: 90, end: 90, checkpoint: CK-ACCEPT}
      - {start: 92, end: 92, checkpoint: CK-ACCEPT}
      - {start: 94, end: 94, checkpoint: CK-SELECT}
      - {start: 95, end: 95, checkpoint: CK-ACCEPT}
      - {start: 96, end: 96, checkpoint: CK-PAYLOAD}
      - {start: 97, end: 97, checkpoint: CK-ACCEPT}
      - {start: 98, end: 98, checkpoint: CK-CAPACITY}
      - {start: 100, end: 100, checkpoint: CK-BIND}
      - {start: 102, end: 103, checkpoint: IGNORE, reason: Interface table column labels and separator.}
      - {start: 104, end: 119, checkpoint: CK-ACCEPT}
      - {start: 120, end: 120, checkpoint: CK-ACCEPT}
      - {start: 122, end: 122, checkpoint: CK-PAYLOAD}
      - {start: 124, end: 124, checkpoint: CK-CAPACITY}
      - {start: 126, end: 127, checkpoint: IGNORE, reason: Resource table column labels and separator.}
      - {start: 128, end: 128, checkpoint: CK-SELECT}
      - {start: 129, end: 129, checkpoint: CK-CAPACITY}
      - {start: 131, end: 131, checkpoint: CK-CAPACITY}
      - {start: 133, end: 133, checkpoint: CK-CAPACITY}
      - {start: 135, end: 136, checkpoint: IGNORE, reason: Diagram fence and layout syntax.}
      - {start: 137, end: 137, checkpoint: CK-SELECT}
      - {start: 138, end: 138, checkpoint: CK-PAYLOAD}
      - {start: 139, end: 141, checkpoint: CK-READY}
      - {start: 142, end: 142, checkpoint: IGNORE, reason: Closing diagram fence.}
      - {start: 144, end: 144, checkpoint: IGNORE, reason: Generic section heading.}
      - {start: 146, end: 146, checkpoint: CK-SELECT}
      - {start: 148, end: 148, checkpoint: CK-SELECT}
      - {start: 150, end: 150, checkpoint: CK-SELECT}
      - {start: 152, end: 152, checkpoint: CK-SELECT}
      - {start: 154, end: 154, checkpoint: CK-SERVICE-PROBE}
      - {start: 156, end: 156, checkpoint: CK-SELECT}
      - {start: 158, end: 158, checkpoint: CK-CAPACITY}
      - {start: 160, end: 160, checkpoint: CK-FAIR-OPEN}
      - {start: 162, end: 162, checkpoint: CK-ACCEPT}
      - {start: 164, end: 164, checkpoint: CK-ACCEPT}
      - {start: 166, end: 166, checkpoint: CK-READY}
      - {start: 168, end: 168, checkpoint: CK-ACCEPT}
      - {start: 170, end: 170, checkpoint: CK-ACCEPT}
      - {start: 172, end: 172, checkpoint: CK-ACCEPT}
      - {start: 174, end: 174, checkpoint: CK-CAPACITY}
      - {start: 176, end: 176, checkpoint: IGNORE, reason: Evidence pointers for P-HANDSHAKE already traced in its behavioral sentences.}
      - {start: 178, end: 178, checkpoint: CK-PAYLOAD}
      - {start: 180, end: 180, checkpoint: CK-PAYLOAD}
      - {start: 182, end: 182, checkpoint: CK-PAYLOAD}
      - {start: 184, end: 184, checkpoint: CK-PAYLOAD}
      - {start: 186, end: 186, checkpoint: CK-PREEMPT}
      - {start: 188, end: 188, checkpoint: CK-PAYLOAD}
      - {start: 190, end: 190, checkpoint: CK-CAPACITY}
      - {start: 192, end: 192, checkpoint: CK-STABILITY-OPEN}
      - {start: 194, end: 194, checkpoint: CK-EMPTY}
      - {start: 196, end: 196, checkpoint: CK-EMPTY}
      - {start: 198, end: 198, checkpoint: CK-EMPTY}
      - {start: 200, end: 200, checkpoint: CK-EMPTY}
      - {start: 202, end: 202, checkpoint: CK-EMPTY}
      - {start: 204, end: 204, checkpoint: CK-EMPTY}
      - {start: 206, end: 206, checkpoint: CK-CAPACITY}
      - {start: 208, end: 208, checkpoint: IGNORE, reason: Evidence pointers for P-EMPTY already traced in its behavioral sentences.}
      - {start: 210, end: 210, checkpoint: IGNORE, reason: Testplan section label.}
      - {start: 212, end: 212, checkpoint: IGNORE, reason: Verification strategy heading.}
      - {start: 214, end: 214, checkpoint: CK-CONTRACT-OPEN}
      - {start: 216, end: 216, checkpoint: IGNORE, reason: Verification planning priority label.}
      - {start: 218, end: 218, checkpoint: CK-ACCEPT}
      - {start: 219, end: 219, checkpoint: CK-PREEMPT}
      - {start: 220, end: 220, checkpoint: CK-COVER}
      - {start: 222, end: 222, checkpoint: CK-API}
      - {start: 224, end: 225, checkpoint: IGNORE, reason: Sampling architecture table column labels and separator.}
      - {start: 226, end: 227, checkpoint: CK-API}
      - {start: 228, end: 228, checkpoint: CK-CONTRACT-OPEN}
      - {start: 229, end: 229, checkpoint: CK-VERIFY-OPEN}
      - {start: 231, end: 231, checkpoint: CK-BIND}
      - {start: 233, end: 233, checkpoint: IGNORE, reason: Group index heading.}
      - {start: 235, end: 235, checkpoint: IGNORE, reason: Group delimiter with no criterion.}
      - {start: 237, end: 237, checkpoint: CK-API}
      - {start: 238, end: 238, checkpoint: CK-ACCEPT}
      - {start: 240, end: 240, checkpoint: IGNORE, reason: Group delimiter with no criterion.}
      - {start: 242, end: 242, checkpoint: CK-SELECT}
      - {start: 243, end: 243, checkpoint: CK-PAYLOAD}
      - {start: 244, end: 244, checkpoint: CK-PREEMPT}
      - {start: 246, end: 246, checkpoint: IGNORE, reason: Group delimiter with no criterion.}
      - {start: 248, end: 248, checkpoint: CK-EMPTY}
      - {start: 249, end: 249, checkpoint: CK-COVER}
      - {start: 251, end: 251, checkpoint: CK-CAPACITY}
      - {start: 253, end: 253, checkpoint: IGNORE, reason: Testplan heading.}
      - {start: 255, end: 256, checkpoint: IGNORE, reason: Testplan table column labels and separator.}
      - {start: 257, end: 257, checkpoint: CK-API}
      - {start: 258, end: 258, checkpoint: CK-SELECT}
      - {start: 259, end: 259, checkpoint: CK-ACCEPT}
      - {start: 260, end: 260, checkpoint: CK-PAYLOAD}
      - {start: 261, end: 261, checkpoint: CK-EMPTY}
      - {start: 262, end: 262, checkpoint: CK-PREEMPT}
      - {start: 263, end: 263, checkpoint: CK-COVER}
      - {start: 265, end: 265, checkpoint: CK-COVER}
      - {start: 267, end: 268, checkpoint: IGNORE, reason: Coverage table column labels and separator.}
      - {start: 269, end: 272, checkpoint: CK-COVER}
      - {start: 274, end: 274, checkpoint: CK-VERIFY-OPEN}
      - {start: 276, end: 276, checkpoint: CK-API}
      - {start: 278, end: 279, checkpoint: IGNORE, reason: Formal boundary table column labels and separator.}
      - {start: 280, end: 280, checkpoint: CK-CAPACITY}
      - {start: 281, end: 281, checkpoint: CK-CONTRACT-OPEN}
      - {start: 282, end: 282, checkpoint: CK-SERVICE-PROBE}
      - {start: 283, end: 283, checkpoint: CK-API}
      - {start: 285, end: 285, checkpoint: IGNORE, reason: Property implementation status heading.}
      - {start: 287, end: 288, checkpoint: IGNORE, reason: Property table column labels and separator.}
      - {start: 289, end: 289, checkpoint: CK-API}
      - {start: 290, end: 290, checkpoint: CK-SELECT}
      - {start: 291, end: 291, checkpoint: CK-ACCEPT}
      - {start: 292, end: 292, checkpoint: CK-PAYLOAD}
      - {start: 293, end: 293, checkpoint: CK-EMPTY}
      - {start: 294, end: 294, checkpoint: CK-PREEMPT}
      - {start: 295, end: 295, checkpoint: CK-COVER}
      - {start: 297, end: 297, checkpoint: IGNORE, reason: Formal property category label.}
      - {start: 299, end: 299, checkpoint: CK-API}
      - {start: 301, end: 301, checkpoint: IGNORE, reason: Formal property category label.}
      - {start: 303, end: 303, checkpoint: CK-ACCEPT}
      - {start: 305, end: 305, checkpoint: IGNORE, reason: Formal property category label.}
      - {start: 307, end: 307, checkpoint: CK-COVER}
      - {start: 309, end: 309, checkpoint: CK-VERIFY-OPEN}
      - {start: 311, end: 311, checkpoint: IGNORE, reason: Open item table heading.}
      - {start: 313, end: 314, checkpoint: IGNORE, reason: Open item table column labels and separator.}
      - {start: 315, end: 315, checkpoint: CK-CHI-OPEN}
      - {start: 316, end: 316, checkpoint: CK-FAIR-OPEN}
      - {start: 317, end: 317, checkpoint: CK-STABILITY-OPEN}
      - {start: 318, end: 318, checkpoint: CK-CONTRACT-OPEN}
      - {start: 319, end: 319, checkpoint: CK-VERIFY-OPEN}
      - {start: 321, end: 321, checkpoint: CK-VERIFY-OPEN}
      - {start: 323, end: 324, checkpoint: IGNORE, reason: Sign-off table column labels and separator.}
      - {start: 325, end: 325, checkpoint: CK-BIND}
      - {start: 326, end: 329, checkpoint: CK-VERIFY-OPEN}
      - {start: 331, end: 331, checkpoint: CK-BIND}
      - {start: 333, end: 333, checkpoint: CK-BIND}
      - {start: 335, end: 336, checkpoint: IGNORE, reason: Port table column labels and separator.}
      - {start: 337, end: 432, checkpoint: CK-BIND}
      - {start: 433, end: 528, checkpoint: CK-BIND}
      - {start: 529, end: 540, checkpoint: CK-BIND}
      - {start: 542, end: 542, checkpoint: CK-CAPACITY}
      - {start: 544, end: 544, checkpoint: CK-BIND}
      - {start: 546, end: 547, checkpoint: IGNORE, reason: Parameter table column labels and separator.}
      - {start: 548, end: 549, checkpoint: CK-BIND}
      - {start: 551, end: 551, checkpoint: CK-CAPACITY}
      - {start: 553, end: 553, checkpoint: CK-CAPACITY}
      - {start: 555, end: 556, checkpoint: IGNORE, reason: Empty state table column labels and separator.}
      - {start: 558, end: 558, checkpoint: CK-CAPACITY}
      - {start: 560, end: 560, checkpoint: IGNORE, reason: Provenance appendix heading.}
      - {start: 562, end: 562, checkpoint: IGNORE, reason: Document-control heading.}
      - {start: 564, end: 575, checkpoint: IGNORE, reason: Capture version and document-control metadata.}
      - {start: 577, end: 578, checkpoint: IGNORE, reason: Scope table column labels and separator.}
      - {start: 579, end: 579, checkpoint: CK-CAPACITY}
      - {start: 580, end: 580, checkpoint: CK-CONTRACT-OPEN}
      - {start: 581, end: 581, checkpoint: CK-VERIFY-OPEN}
      - {start: 582, end: 582, checkpoint: CK-CAPACITY}
      - {start: 584, end: 584, checkpoint: IGNORE, reason: Evidence catalog heading.}
      - {start: 586, end: 587, checkpoint: IGNORE, reason: Evidence table column labels and separator.}
      - {start: 588, end: 588, checkpoint: CK-BIND}
      - {start: 589, end: 589, checkpoint: CK-READY}
      - {start: 590, end: 590, checkpoint: CK-PAYLOAD}
      - {start: 591, end: 595, checkpoint: IGNORE, reason: Source provenance catalog for contextual inputs.}
      - {start: 597, end: 599, checkpoint: IGNORE, reason: Document change history only.}
      - {start: 601, end: 601, checkpoint: IGNORE, reason: Traceability appendix heading.}
      - {start: 603, end: 603, checkpoint: IGNORE, reason: Functional group index heading.}
      - {start: 605, end: 606, checkpoint: IGNORE, reason: Traceability table column labels and separator.}
      - {start: 607, end: 607, checkpoint: CK-API}
      - {start: 608, end: 608, checkpoint: CK-SELECT}
      - {start: 609, end: 609, checkpoint: CK-ACCEPT}
      - {start: 610, end: 610, checkpoint: CK-PAYLOAD}
      - {start: 611, end: 611, checkpoint: CK-EMPTY}
      - {start: 612, end: 612, checkpoint: CK-PREEMPT}
      - {start: 613, end: 613, checkpoint: CK-COVER}
      - {start: 615, end: 615, checkpoint: IGNORE, reason: Checkpoint index heading.}
      - {start: 617, end: 618, checkpoint: IGNORE, reason: Checkpoint table column labels and separator.}
      - {start: 619, end: 619, checkpoint: CK-API}
      - {start: 620, end: 620, checkpoint: CK-SELECT}
      - {start: 621, end: 621, checkpoint: CK-ACCEPT}
      - {start: 622, end: 622, checkpoint: CK-PAYLOAD}
      - {start: 623, end: 623, checkpoint: CK-EMPTY}
      - {start: 624, end: 624, checkpoint: CK-PREEMPT}
      - {start: 625, end: 625, checkpoint: CK-COVER}
      - {start: 627, end: 627, checkpoint: IGNORE, reason: Scenario appendix heading.}
      - {start: 629, end: 629, checkpoint: CK-PAYLOAD}
      - {start: 631, end: 632, checkpoint: IGNORE, reason: Scenario table column labels and separator.}
      - {start: 633, end: 633, checkpoint: CK-ACCEPT}
      - {start: 635, end: 635, checkpoint: CK-API}
      - {start: 637, end: 638, checkpoint: CK-ACCEPT}
      - {start: 640, end: 640, checkpoint: CK-COVER}
      - {start: 642, end: 642, checkpoint: CK-PREEMPT}
      - {start: 644, end: 645, checkpoint: IGNORE, reason: Scenario table column labels and separator.}
      - {start: 646, end: 646, checkpoint: CK-PREEMPT}
      - {start: 648, end: 648, checkpoint: CK-API}
      - {start: 650, end: 650, checkpoint: CK-PREEMPT}
      - {start: 651, end: 651, checkpoint: CK-ACCEPT}
      - {start: 653, end: 653, checkpoint: CK-COVER}
      - {start: 655, end: 655, checkpoint: CK-EMPTY}
      - {start: 657, end: 658, checkpoint: IGNORE, reason: Scenario table column labels and separator.}
      - {start: 659, end: 659, checkpoint: CK-EMPTY}
      - {start: 661, end: 661, checkpoint: CK-EMPTY}
      - {start: 663, end: 663, checkpoint: CK-PAYLOAD}
      - {start: 665, end: 666, checkpoint: IGNORE, reason: Scenario table column labels and separator.}
      - {start: 667, end: 667, checkpoint: CK-PAYLOAD}
      - {start: 669, end: 669, checkpoint: CK-PAYLOAD}
      - {start: 671, end: 671, checkpoint: IGNORE, reason: Machine-readable capture metadata.}
  - path: inputs/rtl2spec/Arbiter16_CHIDAT_document_quality_review.md
    lines:
      - {start: 2, end: 2, checkpoint: IGNORE, reason: Review document title.}
      - {start: 4, end: 4, checkpoint: IGNORE, reason: Input baseline heading.}
      - {start: 6, end: 7, checkpoint: IGNORE, reason: Capture and project version metadata.}
      - {start: 8, end: 8, checkpoint: CK-BIND}
      - {start: 10, end: 10, checkpoint: IGNORE, reason: Review findings heading.}
      - {start: 12, end: 13, checkpoint: IGNORE, reason: Findings table column labels and separator.}
      - {start: 14, end: 14, checkpoint: CK-SELECT}
      - {start: 15, end: 15, checkpoint: CK-ACCEPT}
      - {start: 16, end: 16, checkpoint: CK-PAYLOAD}
      - {start: 17, end: 17, checkpoint: CK-EMPTY}
      - {start: 19, end: 19, checkpoint: IGNORE, reason: Structural statistics heading.}
      - {start: 21, end: 22, checkpoint: IGNORE, reason: Structural statistics table column labels and separator.}
      - {start: 23, end: 23, checkpoint: IGNORE, reason: Count and names of the four behavior records already mapped in the findings.}
      - {start: 24, end: 25, checkpoint: CK-VERIFY-OPEN}
      - {start: 26, end: 26, checkpoint: IGNORE, reason: Counts the five unresolved entries individually mapped at Q32 through Q36.}
      - {start: 28, end: 28, checkpoint: IGNORE, reason: Open item table heading.}
      - {start: 30, end: 31, checkpoint: IGNORE, reason: Open item table column labels and separator.}
      - {start: 32, end: 32, checkpoint: CK-CHI-OPEN}
      - {start: 33, end: 33, checkpoint: CK-FAIR-OPEN}
      - {start: 34, end: 34, checkpoint: CK-STABILITY-OPEN}
      - {start: 35, end: 35, checkpoint: CK-CONTRACT-OPEN}
      - {start: 36, end: 36, checkpoint: CK-VERIFY-OPEN}
      - {start: 38, end: 38, checkpoint: CK-VERIFY-OPEN}
      - {start: 40, end: 40, checkpoint: CK-VERIFY-OPEN}
      - {start: 42, end: 43, checkpoint: IGNORE, reason: Unrun activities table column labels and separator.}
      - {start: 44, end: 48, checkpoint: CK-VERIFY-OPEN}
      - {start: 49, end: 49, checkpoint: CK-COVER}
      - {start: 51, end: 51, checkpoint: CK-VERIFY-OPEN}
      - {start: 53, end: 53, checkpoint: CK-VERIFY-OPEN}
      - {start: 55, end: 55, checkpoint: IGNORE, reason: Machine delimiter for provenance references.}
      - {start: 57, end: 57, checkpoint: IGNORE, reason: Provenance appendix heading.}
      - {start: 59, end: 59, checkpoint: IGNORE, reason: Evidence indexing instructions.}
      - {start: 61, end: 67, checkpoint: IGNORE, reason: Context source paths and digests.}
      - {start: 69, end: 69, checkpoint: IGNORE, reason: Machine delimiter for provenance references.}
      - {start: 71, end: 71, checkpoint: IGNORE, reason: Machine-readable capture metadata.}
      - {start: 73, end: 73, checkpoint: IGNORE, reason: Machine delimiter for document acceptance report.}
      - {start: 75, end: 75, checkpoint: IGNORE, reason: Document acceptance heading.}
      - {start: 77, end: 77, checkpoint: CK-VERIFY-OPEN}
      - {start: 79, end: 80, checkpoint: IGNORE, reason: Document acceptance table column labels and separator.}
      - {start: 81, end: 81, checkpoint: CK-BIND}
      - {start: 82, end: 83, checkpoint: CK-VERIFY-OPEN}
      - {start: 85, end: 85, checkpoint: IGNORE, reason: Closing document acceptance delimiter.}
```

### Review of lines with multiple obligations

`D` refers to the design source and `Q` to the quality review, using their physical line numbers and hashes above. These links supplement the primary checkpoint in each mapping row.

| Source lines | Obligations and checkpoint review |
|---|---|
| D10, D25, D29–30, D58, D60 | `CK-BIND` checks 16-to-1 interface shape. `CK-SELECT`, `CK-READY`, `CK-ACCEPT` and `CK-PAYLOAD` distinguish priority, ready propagation, one shared acceptance and bit preservation. `CK-CAPACITY` covers history independence, lack of storage and zero register cycles after settling. |
| D14–20, D104–120, D137–141, D333 | All 16 logical producers and the one consumer have defined pin directions under `CK-BIND`. `CK-API` checks held offers and valid-qualified consumption. `CK-READY` and `CK-ACCEPT` distinguish any lane ready from its valid-gated accept. D104 and D119 pin highest and lowest priority for `CK-SELECT`. D120 also calls for valid reduction, global backpressure and the unresolved outlet hold under `CK-SELECT`, `CK-READY` and `CK-STABILITY-OPEN`. Actual wiring needs `CK-CONTRACT-OPEN`. |
| D34, D38, D66–72 | `CK-VERIFY-OPEN` tracks unrun activities. The source static facts split into exact bindings, valid reduction, selection, prefix ready, empty raw bits, full payload and structural capacity. See `CK-BIND`, `CK-SELECT`, `CK-READY`, `CK-EMPTY`, `CK-PAYLOAD`, `CK-CAPACITY`. D38 also points to `CK-CHI-OPEN` and `CK-FAIR-OPEN`. |
| D76–80, D214, D226–229, D280–283, D289, D299 | `CK-API` checks the provisional settled sampling, producer hold and consumer behavior. `CK-CHI-OPEN` tracks production legality. `CK-CONTRACT-OPEN` tracks independent oracle, actual capture and X/Z. `CK-PREEMPT` retains an unrestricted arrival control even if a separate integration case applies `CK-STABILITY-OPEN`. `CK-VERIFY-OPEN` tracks clockless combinational properties, harness sampling of history properties, pin-facing bindings, review of assumptions for DUT outputs and formal evidence. |
| D86–90, D94–98, D128–129, D133 | `CK-ACCEPT` compares same-sample ingress set and egress handshake and the offered identity, including zero accepts in stalls. `CK-READY` checks every lane, `CK-PAYLOAD` compares valid raw fields during backpressure and `CK-SELECT` checks current nonrotating priority. `CK-CAPACITY` checks visible retention or delay with a ready-high idle tail and uses the source structure for zero storage and absence of reset or completion pins. D133 adds `CK-PREEMPT` and `CK-STABILITY-OPEN`. External timing and reset isolation remain owner evidence. |
| D148–160, D282, Q14, Q33 | `CK-SELECT` covers the nonempty minimum index and valid reduction under both ready values and independent of histories. `CK-EMPTY` handles empty. `CK-CAPACITY` handles absence of configuration or retained winner. `CK-SERVICE-PROBE` distinguishes fixed priority from rotation during a finite replenishment window. `CK-FAIR-OPEN` requires the owner policy, traffic assumptions and any service bound. |
| D164–174, D259, D291, D609, D621, Q15 | `CK-READY` checks the prefix rule on all 16 lanes, including lane 0 and invalid ready-high lanes. `CK-ACCEPT` separately compares cardinality, exact lane and egress event using the same input-derived expected offer. `CK-EMPTY` and `CK-CAPACITY` cover empty and absence of state or residual response. The exhaustive mask sweep is independent settled observation. History completion uses a finite drain with tracked offers. |
| D122, D180–192, D251, D260, D292, D667–669, Q16, Q32, Q34 | `CK-PAYLOAD` checks all ten fields at their full widths, including raw stalled visibility and error sidebands. `CK-PREEMPT` compares separate stall snapshots and then checks release and the displaced offer's terminal accept with `CK-ACCEPT`. `CK-CAPACITY` covers absent leaf retry, reset and recovery. `CK-CHI-OPEN` and `CK-STABILITY-OPEN` respectively track unresolved semantic rules and irrevocable hold. |
| D196–206, D261, D293, D558, D659–661, Q17 | `CK-EMPTY` observes lane-15 bits while egress valid stays low, at both ready values. `CK-READY` and `CK-ACCEPT` check the entire ready vector and zero accepts. `CK-SELECT` checks immediate reselection on re-entry. `CK-CAPACITY` addresses zero storage, external reset influence only through drives and absent recovery or configuration. `CK-COVER` qualifies empty transitions by masks. D558 also retains CHI encoding under `CK-CHI-OPEN`. |
| D257–263, D269–272, D289–295, D303, D307 | The source combines ready and accepts under one CK label. The local `CK-READY` and `CK-ACCEPT` split preserves both. D303 additionally checks `CK-SELECT` for validity and priority, `CK-PAYLOAD` for all valid fields, `CK-EMPTY` for all three empty outputs and `CK-PREEMPT` across two stall samples. `CK-COVER` preserves the required crosses and separate event gates. Formal implementation and proof remain under `CK-VERIFY-OPEN`. |
| D315–319, D325–329, D579–582, Q32–38, Q44–49, Q53, Q77–83 | Preserve the five OPEN dispositions and closure owners under the corresponding OPEN checkpoints. `CK-BIND` records the distinction between the source static mapping and later native bindings. `CK-COVER` records distinct empty and stalled samples. Hold, timing and other parent effects stay under their integration owners. |
| D588–590 | `CK-BIND` uses exact port widths and directions. `CK-SELECT`, `CK-READY` and `CK-CAPACITY` trace valid reduction, prefix ready and no retained arbitration state. `CK-PAYLOAD` and `CK-EMPTY` cover the common mux policy and lane-15 fallback. |
| D633–640, D646–653, D659–661, D667–669 | Normal cases need `CK-API`, `CK-SELECT`, `CK-ACCEPT`, `CK-PAYLOAD`, `CK-CAPACITY` and qualified `CK-COVER`. Boundary cases add `CK-READY` and `CK-PREEMPT`. The stall pair contributes coverage before any release, and history termination requires the correct release and drain. Empty cases add `CK-EMPTY` and use the empty mask. Error cases use `CK-PAYLOAD`, `CK-COVER`, `CK-CAPACITY` and `CK-CHI-OPEN` for widths, sample eligibility, absent retry and unresolved system effects. |

The following links make additional compound clauses explicit.

| Source lines | Companion obligations |
|---|---|
| D19–20, D58, D70, D90, D95–98 | In addition to the primary checkpoint, `CK-SELECT` covers egress valid and current winner, `CK-ACCEPT` covers the valid-gated shared transfer, and `CK-API` covers the producer hold in D95. `CK-EMPTY` covers the valid drop in D98. Its live-input forwarding during external reset is a leaf structural observation under `CK-CAPACITY`. Parent reset isolation still needs integration evidence under `CK-CONTRACT-OPEN`. |
| D137–138, D150–154, D182–188 | `CK-PAYLOAD` covers complete same-lane forwarding. `CK-SELECT` covers valid reduction and ready independence. `CK-CAPACITY` covers zero-cycle settling and no retention. `CK-API` supplies the held-offer precondition for `CK-PREEMPT`. `CK-FAIR-OPEN` retains the unresolved service contract and `CK-STABILITY-OPEN` the conditional outlet hold. |
| D214, D218–219, D262, D269–272, D303 | `CK-CONTRACT-OPEN` tracks approval of the input-derived characterization policy and controls. Use `CK-SELECT`, `CK-READY`, `CK-ACCEPT` and `CK-PAYLOAD` on their applicable samples. D219 and D271 also use `CK-EMPTY`. D262 requires `CK-ACCEPT` after the stalled pair, while `CK-COVER` assigns stall-pair credit at the stalled observations. D272 also needs the `CK-CHI-OPEN` legality disposition. |
| D333, D548–551, D558, D579–582, D588 | Exact fixed pin shape and field widths go to `CK-BIND`. `CK-CAPACITY` addresses absent runtime configuration, storage, reset and separate response. `CK-API` covers provisional producer/consumer assumptions in D333. `CK-STABILITY-OPEN` and `CK-VERIFY-OPEN` track excluded parent hold and timing at D579. D580 separates the sole leaf closure from contextual assignment and baseline evidence. D581 retains the evidence gap and absent leaf recovery operation separately. |
| Q8, Q14–17, Q24–25, Q38, Q49 | Q8 identifies the static pin, control and mux review scope. `CK-SELECT`, `CK-READY` and `CK-PAYLOAD` carry its behavioral trace, while `CK-VERIFY-OPEN` retains the execution gap. Q16 needs `CK-COVER` for stall sampling and `CK-ACCEPT` for the separate release. Q24–25 identify source assignment evidence and its proof limits. Q38 also retains the parent, physical and four-state limits under `CK-CONTRACT-OPEN` and `CK-VERIFY-OPEN`. Q49 plans distinct checked stall and empty samples without requiring a transfer. |

The substantive additions are `ARB-ENV` for the previously prose-only harness obligation, `CK-BIND` for native observability of the source port declarations, and separate ready, accepted-identity and completion comparisons. Later scenario planning needs to retain the standalone mask sweep, paired characterization controls and explicit dispositions for the five OPENs. The independent oracle, integration observations and execution evidence remain pending.
