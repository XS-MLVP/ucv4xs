
# Verification report

## 当前结论

本轮按 full configured scope（`toffee-ut:ut`）交付 DCacheEccDetect 的验证结果。当前有效签名全量为 `results/20261225T114259Z-9b2cbcff`（full_selection=true，build `6bfe4ebd97606c82f1de1cbeb0fc77838f5bc00fc61bf497532ef2722523382f`，requested seed 819915）。当前全量没有失败节点（含 selftest 自检）：无 FAIL/ERROR/UNCERTAIN，因此未创建 `docs/bugs/open/` 或 `docs/bugs/closed/` 下的 CASE 目录，也没有在册缺陷报告。逐例原始判定、通过/失败数量与覆盖计数以本页生成摘要区和 [delivery-summary.json](delivery-summary.json) 为准，本文不手写这些计数。

**硬件通过目标未达到**：当前全部 8 条 requirement 均为 `inferred`/`open`，没有可引用的 `confirmed` 独立规格来源，因此本轮全量 PASS 只证明“按独立软件 SECDED oracle 与 inferred 合同执行并逐字段比较通过”，不能宣称为 confirmed 硬件验收通过。**RTL 根因确认目标也未达到**：当前无失败节点，没有 `rtl` 分类问题；静态候选 S-SYNDROME-HIGH 保持 `unconfirmed`、S-LOAD-MASK-UNUSED 为 `out-of-domain`，均未确认为 RTL 缺陷。

## 实际验收范围

- DUT 与端口：`DCacheEccDetect/DCacheEccDetect.sv` 生成的 16 位数据/22 位编码字纯组合顶层，仅覆盖端口 `io_encoded[21:0]`、`io_valid`、`io_errorMask[15:0]`、`io_correctable`、`io_uncorrectable`。
- 场景：verification spec 中 7 个 active 场景（S-VALID-GATE-ZERO、S-NO-ERROR-BOUNDARY、S-SEC-DATA-BIT、S-SEC-PARITY-BIT、S-DED-ALL-PAIRS、S-CLASS-MUTEX、S-COMB-HISTORY）均已执行并逐字段比较；S-MULTI-BIT-OPEN 为 deferred，未作为通过场景。功能候选与 selftest 节点的原始结果见生成摘要区逐例明细及 `results/20261225T114259Z-9b2cbcff/cases.json`。
- 覆盖要求：功能覆盖为必需项，目标为 4 个正式组（valid_gate/decode_class/error_mask/comb_structure）100%；当前签名全量已真实采集并完成审阅，目标已达标，辅助观测组 `multi_bit_open_observation` 按 capture=False 排除在正式目标之外。具体组样本数与命中率见生成摘要区与 `results/20261225T114259Z-9b2cbcff/functional-coverage.json`。
- 原生覆盖：要求采集并审阅（line/toggle，branch 未采集）。当前签名全量的原生覆盖审阅状态为 `complete`，零点均已按独立依据处置（generated wrapper 的 `$finish` 关闭辅助函数两行 justified），有效覆盖率达标；审阅明细见 `docs/reviews/DCacheEccDetect-stage-evidence.md` 及生成摘要区原生覆盖表。
- 设施与实施状态：`env/`、`transactions/`、`model/`、`checker/`、`coverage/`、`tests/` 已实现并经当前签名全量执行；driver/monitor/独立 SECDED model/逐字段 checker/completion 与自检设施均正常，无 setup/teardown 设施错误。具体实现与验证状态见 `docs/spec/design/DCacheEccDetect.md`、`docs/spec/verification/DCacheEccDetect.md` 与 `docs/reviews/DCacheEccDetect-stage-evidence.md`。

## 已知 gap 与未证明范围

- 8 条 requirement（R-VALID-GATE、R-NO-ERROR、R-SEC-DATA-MASK、R-SEC-PARITY-MASK、R-DED、R-CLASS-MUTEX、R-COMB-NOCLK、R-MULTI-OPEN）均为 `inferred`/`open`：输入盘点 `documents: {}`，`utility.Code`、`dcacheParameters.dataCode` 与 `ucv.json` 未提供，源码目录两份草稿仍为 TODO。因此 oracle 的码矩阵、编码位序、掩码映射与分类语义只来自 RTL 推断。
- S-MULTI-BIT-OPEN（R-MULTI-OPEN）：≥3 比特翻转缺少独立保证域合同与 expected oracle，保持 deferred/gap，未定义 PASS/FAIL，也不把 RTL 观测当作正常期望或设计反例。
- 观察义务 OBS-ENC-LAYOUT、OBS-MASK-MAP、OBS-PARITY-MASK、OBS-VALID、OBS-CLASS 仍未确认（校验位错误位置是否需要报告、valid 门控与上层时序合同、权威码定义缺失）。
- 静态候选：S-SYNDROME-HIGH 为 `unconfirmed`（动态观测与静态推导一致，但属 ≥3 比特 open 域，缺权威合同）；S-LOAD-MASK-UNUSED 为 `out-of-domain`（承接 BankedDataArray 上层消费者合同）。
- 大空间抽样残余：数据值 2^16 与错误位对全笛卡尔积未全枚举，按完整位位置/位对边界与定向数据值交叉抽样；其他 `dataBits`/`code` 参数实例未构建或验证。
- 不适用项（无时钟、复位、背压、握手、事务身份、flush/redirect、异常优先级、取消边界）按无对应端口/内部状态记为 na，不编造合同。

## 阻塞条件与下一步

- 阻塞条件（需设计负责人提供，验证侧无法自行补造）：带版本的权威 design/verification 规格与编码矩阵、编码位序、掩码映射、分类语义；`utility.Code` 与 `dcacheParameters.dataCode` 定义；`io_valid` 门控与上层 valid 时序合同；校验位错误位置报告合同；≥3 比特翻转是否属于保证域及期望行为；`ucv.json` 基线。提供后需重启并重建 `confirmed` 依据。
- 下一步：① 设计负责人补齐上述权威资料后，将 8 条 requirement 从 inferred/open 转为 confirmed；② 为 S-MULTI-BIT-OPEN 定义独立 oracle 并转为 active 场景；③ 按新依据补齐/复验 oracle 与场景，重新运行全量并复核功能/原生覆盖审阅；④ 在此之前保留当前签名全量证据与残余清单，不宣称硬件通过或 RTL 根因确认。
- 缺陷报告：当前签名全量无失败节点（含 selftest），按流程不创建 CASE 目录、不写缺陷报告；若后续出现失败节点，再按 `docs/bugs/issue_template.md` 逐例发布。

<!-- toffee-ut-summary:start -->

## ToffeeUT result

**Delivery status: INCOMPLETE**

- Run: [results/20261225T114259Z-9b2cbcff](../results/20261225T114259Z-9b2cbcff)
- Full selection: true; requested seed: 819915
- Full machine evidence: [delivery-summary.json](delivery-summary.json)

Counts are exact pytest nodeids. Non-selftest means functional-candidate selection, not proof of implementation or checking. Exit code 0 and coverage hits are not hardware PASS.

| Case population | Total | Raw outcomes |
|---|---:|---|
| all | 25 | PASS: 25 |
| functional | 12 | PASS: 12 |
| selftest | 13 | PASS: 13 |

### Scope and evidence gaps

- Unconfirmed requirements: R-VALID-GATE, R-NO-ERROR, R-SEC-DATA-MASK, R-SEC-PARITY-MASK, R-DED, R-CLASS-MUTEX, R-COMB-NOCLK, R-MULTI-OPEN
- Scope exclusions: S-MULTI-BIT-OPEN, static:S-SYNDROME-HIGH, static:S-LOAD-MASK-UNUSED
- Static candidates: id: S-SYNDROME-HIGH; source: DCacheEccDetect/DCacheEccDetect.sv; status: unconfirmed, id: S-LOAD-MASK-UNUSED; source: DCacheEccDetect/BankedDataArray.scala; status: out-of-domain

Functional coverage target met: true. Native coverage required: true; review state: complete.

| Native metric | Collection | Hit / found | Zero points | Raw | Effective | Justified | Optional gaps | Target |
|---|---|---:|---:|---:|---:|---:|---:|---|
| line | collected | 3 / 5 | 2 | 60.00% | 100.00% | 2 | 0 | 99% (met) |
| branch | not&#95;collected | 0 / 0 | 0 | — | — | 0 | 0 | — |
| toggle | collected | 85 / 85 | 0 | 100.00% | 100.00% | 0 | 0 | 90% (met) |

Coverage artifacts: [/home/piyan/XS/workspace/output/task-000014/workspace/ut&#95;project/results/20261225T114259Z-9b2cbcff/functional-coverage.json](../results/20261225T114259Z-9b2cbcff/functional-coverage.json); [/home/piyan/XS/workspace/output/task-000014/workspace/ut&#95;project/results/20261225T114259Z-9b2cbcff/coverage.html](../results/20261225T114259Z-9b2cbcff/coverage.html); [/home/piyan/XS/workspace/output/task-000014/workspace/ut&#95;project/results/20261225T114259Z-9b2cbcff/native/6bfe4ebd97606c82f1de1cbeb0fc77838f5bc00fc61bf497532ef2722523382f/coverage.dat](../results/20261225T114259Z-9b2cbcff/native/6bfe4ebd97606c82f1de1cbeb0fc77838f5bc00fc61bf497532ef2722523382f/coverage.dat)

### Scenario-to-case traceability

Each row is a planned contract. Matches are non-selftest cases with a tagged, passed/failed call phase, not proof of native execution or field checking. Raw outcomes are not requirement verdicts; rows can share nodeids.

Maintained contracts: [design](spec/design/DCacheEccDetect.md); [verification](spec/verification/DCacheEccDetect.md); [manual reviews](reviews).

| Scenario | Requirement / basis | Source | Scope / reason | Call-phase cases | Raw outcomes |
|---|---|---|---|---|---|
| S-CLASS-MUTEX | R-CLASS-MUTEX / inferred | [DCacheEccDetect/DCacheEccDetect.sv&#35;L24-L31,L40-L41](../../DCacheEccDetect/DCacheEccDetect.sv#L24-L31%2CL40-L41) | active | [C12](#case-12), [C16](#case-16) | PASS: 2 |
| S-COMB-HISTORY | R-COMB-NOCLK / inferred | [DCacheEccDetect/DCacheEccDetect.sv&#35;L1-L43](../../DCacheEccDetect/DCacheEccDetect.sv#L1-L43) | active | [C17](#case-17) | PASS: 1 |
| S-DED-ALL-PAIRS | R-DED / inferred | [DCacheEccDetect/DCacheEccDetect.sv&#35;L23-L31,L40-L41](../../DCacheEccDetect/DCacheEccDetect.sv#L23-L31%2CL40-L41) | active | [C11](#case-11), [C18](#case-18) | PASS: 2 |
| S-MULTI-BIT-OPEN | R-MULTI-OPEN / open | [pending-owner-confirmation](../../pending-owner-confirmation) | deferred / ≥3 比特翻转不在 SECDED 保证域，缺少独立规格或权威码定义；需设计负责人提供保证域与期望行为后方可转为 active 场景。 | No matching call-phase candidates recorded | — |
| S-NO-ERROR-BOUNDARY | R-NO-ERROR / inferred | [DCacheEccDetect/DCacheEccDetect.sv&#35;L23-L41](../../DCacheEccDetect/DCacheEccDetect.sv#L23-L41) | active | [C13](#case-13), [C23](#case-23) | PASS: 2 |
| S-SEC-DATA-BIT | R-SEC-DATA-MASK / inferred | [DCacheEccDetect/DCacheEccDetect.sv&#35;L10-L41](../../DCacheEccDetect/DCacheEccDetect.sv#L10-L41) | active | [C14](#case-14), [C19](#case-19) | PASS: 2 |
| S-SEC-PARITY-BIT | R-SEC-PARITY-MASK / inferred | [DCacheEccDetect/DCacheEccDetect.sv&#35;L10-L41](../../DCacheEccDetect/DCacheEccDetect.sv#L10-L41) | active | [C15](#case-15), [C20](#case-20) | PASS: 2 |
| S-VALID-GATE-ZERO | R-VALID-GATE / inferred | [DCacheEccDetect/DCacheEccDetect.sv&#35;L31-L41](../../DCacheEccDetect/DCacheEccDetect.sv#L31-L41) | active | [C25](#case-25) | PASS: 1 |

### Bug / issue records

Failed case count: 0. Current-run issue record count: 0. Independent root-cause count: not established. Each current failure needs its own CASE report.

### Detailed cases

Look up the exact nodeid in [cases.json](../results/20261225T114259Z-9b2cbcff/cases.json) for full phase fields, capture text and truncation counts. Scenario tags refer to the planned contracts above. Implementation status, accepted stimulus, actual comparisons and per-UID completion are not established by this run receipt. Captured messages are not parsed into comparisons, completion or effective seed evidence. Waveform links do not prove analysis or continued file availability.

<a id="case-1"></a>

<details><summary>C1 · PASS · tests/test&#95;env&#95;fixture.py::test&#95;bundle&#95;direction&#95;mismatch&#95;is&#95;rejected</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00011258409358561039 | not recorded |
| call | passed | 0.00025281705893576145 | not recorded |
| teardown | passed | 0.00010201893746852875 | not recorded |

</details>

<a id="case-2"></a>

<details><summary>C2 · PASS · tests/test&#95;env&#95;fixture.py::test&#95;bundle&#95;missing&#95;port&#95;is&#95;rejected&#95;not&#95;zero&#95;filled</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00016213790513575077 | not recorded |
| call | passed | 0.00029508513398468494 | not recorded |
| teardown | passed | 0.00013895193114876747 | not recorded |

</details>

<a id="case-3"></a>

<details><summary>C3 · PASS · tests/test&#95;env&#95;fixture.py::test&#95;bundle&#95;unexpected&#95;extra&#95;port&#95;is&#95;rejected</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00011108000762760639 | not recorded |
| call | passed | 0.00020330608822405338 | not recorded |
| teardown | passed | 9.402912110090256e-05 | not recorded |

</details>

<a id="case-4"></a>

<details><summary>C4 · PASS · tests/test&#95;env&#95;fixture.py::test&#95;bundle&#95;width&#95;mismatch&#95;is&#95;rejected</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0001076417975127697 | not recorded |
| call | passed | 0.00025868206284940243 | not recorded |
| teardown | passed | 9.832181967794895e-05 | not recorded |

</details>

<a id="case-5"></a>

<details><summary>C5 · PASS · tests/test&#95;env&#95;fixture.py::test&#95;checker&#95;rejects&#95;mutex&#95;violation</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 819915; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccDetect; source: /home/piyan/XS/workspace/output/task-000014/workspace/ut&#95;project/dut/DCacheEccDetect/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6bfe4ebd97606c82f1de1cbeb0fc77838f5bc00fc61bf497532ef2722523382f

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0041871811263263226 | not recorded |
| call | passed | 0.0004384559579193592 | not recorded |
| teardown | passed | 0.0029271540697664022 | not recorded |

</details>

<a id="case-6"></a>

<details><summary>C6 · PASS · tests/test&#95;env&#95;fixture.py::test&#95;checker&#95;rejects&#95;wrong&#95;actual&#95;field</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 819915; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccDetect; source: /home/piyan/XS/workspace/output/task-000014/workspace/ut&#95;project/dut/DCacheEccDetect/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6bfe4ebd97606c82f1de1cbeb0fc77838f5bc00fc61bf497532ef2722523382f

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.004339738981798291 | not recorded |
| call | passed | 0.0010557000059634447 | not recorded |
| teardown | passed | 0.003529872978106141 | not recorded |

</details>

<a id="case-7"></a>

<details><summary>C7 · PASS · tests/test&#95;env&#95;fixture.py::test&#95;checker&#95;rejects&#95;wrong&#95;expected&#95;at&#95;comparison&#95;point</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 819915; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccDetect; source: /home/piyan/XS/workspace/output/task-000014/workspace/ut&#95;project/dut/DCacheEccDetect/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6bfe4ebd97606c82f1de1cbeb0fc77838f5bc00fc61bf497532ef2722523382f

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.004274535924196243 | not recorded |
| call | passed | 0.0010371289681643248 | not recorded |
| teardown | passed | 0.0033246150705963373 | not recorded |

</details>

<a id="case-8"></a>

<details><summary>C8 · PASS · tests/test&#95;env&#95;fixture.py::test&#95;duplicate&#95;driver&#95;and&#95;monitor&#95;claims&#95;rejected</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 819915; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccDetect; source: /home/piyan/XS/workspace/output/task-000014/workspace/ut&#95;project/dut/DCacheEccDetect/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6bfe4ebd97606c82f1de1cbeb0fc77838f5bc00fc61bf497532ef2722523382f

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.004427682142704725 | not recorded |
| call | passed | 0.0003642309457063675 | not recorded |
| teardown | passed | 0.003266663057729602 | not recorded |

</details>

<a id="case-9"></a>

<details><summary>C9 · PASS · tests/test&#95;env&#95;fixture.py::test&#95;env&#95;fixture&#95;positive&#95;comparison&#95;chain</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 819915; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccDetect; source: /home/piyan/XS/workspace/output/task-000014/workspace/ut&#95;project/dut/DCacheEccDetect/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6bfe4ebd97606c82f1de1cbeb0fc77838f5bc00fc61bf497532ef2722523382f

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.010250039864331484 | not recorded |
| call | passed | 0.001445472938939929 | not recorded |
| teardown | passed | 0.004464111989364028 | not recorded |

</details>

<a id="case-10"></a>

<details><summary>C10 · PASS · tests/test&#95;env&#95;fixture.py::test&#95;finish&#95;rejects&#95;unsettled&#95;obligation&#95;without&#95;clearing</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 819915; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccDetect; source: /home/piyan/XS/workspace/output/task-000014/workspace/ut&#95;project/dut/DCacheEccDetect/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6bfe4ebd97606c82f1de1cbeb0fc77838f5bc00fc61bf497532ef2722523382f

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.004154502879828215 | not recorded |
| call | passed | 0.0005813399329781532 | not recorded |
| teardown | passed | 0.0031578540802001953 | not recorded |

</details>

<a id="case-11"></a>

<details><summary>C11 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;ded&#95;two&#95;bit&#95;pairs</summary>

- selftest: false; roles: random; scenario tags: S-DED-ALL-PAIRS
- declared_native_seed: 819915; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccDetect; source: /home/piyan/XS/workspace/output/task-000014/workspace/ut&#95;project/dut/DCacheEccDetect/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6bfe4ebd97606c82f1de1cbeb0fc77838f5bc00fc61bf497532ef2722523382f
- Waveform: [results/20261225T114259Z-9b2cbcff/waveforms/main/dut-3.fst](../results/20261225T114259Z-9b2cbcff/waveforms/main/dut-3.fst); DUT: class: DUTDCacheEccDetect; source: /home/piyan/XS/workspace/output/task-000014/workspace/ut&#95;project/dut/DCacheEccDetect/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.004786735866218805 | not recorded |
| call | passed | 0.01300489204004407 | not recorded |
| teardown | passed | 0.005008770851418376 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 64/64; truncated at capture: false): S-DED-ALL-PAIRS random: seed=819915 samples=64 data&#95;space=65536<br>

</details>

<a id="case-12"></a>

<details><summary>C12 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;irregular&#95;class&#95;mutex&#95;invariant</summary>

- selftest: false; roles: random; scenario tags: S-CLASS-MUTEX
- declared_native_seed: 819915; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccDetect; source: /home/piyan/XS/workspace/output/task-000014/workspace/ut&#95;project/dut/DCacheEccDetect/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6bfe4ebd97606c82f1de1cbeb0fc77838f5bc00fc61bf497532ef2722523382f
- Waveform: [results/20261225T114259Z-9b2cbcff/waveforms/main/dut-4.fst](../results/20261225T114259Z-9b2cbcff/waveforms/main/dut-4.fst); DUT: class: DUTDCacheEccDetect; source: /home/piyan/XS/workspace/output/task-000014/workspace/ut&#95;project/dut/DCacheEccDetect/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.004836105043068528 | not recorded |
| call | passed | 0.011237252969294786 | not recorded |
| teardown | passed | 0.00527405203320086 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 67/67; truncated at capture: false): S-CLASS-MUTEX random: seed=819915 samples=64 encoded&#95;space=4194304<br>

</details>

<a id="case-13"></a>

<details><summary>C13 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;no&#95;error&#95;boundary</summary>

- selftest: false; roles: random; scenario tags: S-NO-ERROR-BOUNDARY
- declared_native_seed: 819915; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccDetect; source: /home/piyan/XS/workspace/output/task-000014/workspace/ut&#95;project/dut/DCacheEccDetect/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6bfe4ebd97606c82f1de1cbeb0fc77838f5bc00fc61bf497532ef2722523382f
- Waveform: [results/20261225T114259Z-9b2cbcff/waveforms/main/dut-0.fst](../results/20261225T114259Z-9b2cbcff/waveforms/main/dut-0.fst); DUT: class: DUTDCacheEccDetect; source: /home/piyan/XS/workspace/output/task-000014/workspace/ut&#95;project/dut/DCacheEccDetect/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00476291892118752 | not recorded |
| call | passed | 0.013149617938324809 | not recorded |
| teardown | passed | 0.00522332196123898 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 68/68; truncated at capture: false): S-NO-ERROR-BOUNDARY random: seed=819915 samples=64 data&#95;space=65536<br>

</details>

<a id="case-14"></a>

<details><summary>C14 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;sec&#95;data&#95;bit&#95;single&#95;error&#95;mask</summary>

- selftest: false; roles: random; scenario tags: S-SEC-DATA-BIT
- declared_native_seed: 819915; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccDetect; source: /home/piyan/XS/workspace/output/task-000014/workspace/ut&#95;project/dut/DCacheEccDetect/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6bfe4ebd97606c82f1de1cbeb0fc77838f5bc00fc61bf497532ef2722523382f
- Waveform: [results/20261225T114259Z-9b2cbcff/waveforms/main/dut-1.fst](../results/20261225T114259Z-9b2cbcff/waveforms/main/dut-1.fst); DUT: class: DUTDCacheEccDetect; source: /home/piyan/XS/workspace/output/task-000014/workspace/ut&#95;project/dut/DCacheEccDetect/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0049486360512673855 | not recorded |
| call | passed | 0.013610545080155134 | not recorded |
| teardown | passed | 0.005606487859040499 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 63/63; truncated at capture: false): S-SEC-DATA-BIT random: seed=819915 samples=64 data&#95;space=65536<br>

</details>

<a id="case-15"></a>

<details><summary>C15 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;sec&#95;parity&#95;bit&#95;single&#95;error&#95;mask</summary>

- selftest: false; roles: random; scenario tags: S-SEC-PARITY-BIT
- declared_native_seed: 819915; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccDetect; source: /home/piyan/XS/workspace/output/task-000014/workspace/ut&#95;project/dut/DCacheEccDetect/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6bfe4ebd97606c82f1de1cbeb0fc77838f5bc00fc61bf497532ef2722523382f
- Waveform: [results/20261225T114259Z-9b2cbcff/waveforms/main/dut-2.fst](../results/20261225T114259Z-9b2cbcff/waveforms/main/dut-2.fst); DUT: class: DUTDCacheEccDetect; source: /home/piyan/XS/workspace/output/task-000014/workspace/ut&#95;project/dut/DCacheEccDetect/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.004805106902495027 | not recorded |
| call | passed | 0.012950730975717306 | not recorded |
| teardown | passed | 0.0049297320656478405 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 65/65; truncated at capture: false): S-SEC-PARITY-BIT random: seed=819915 samples=64 data&#95;space=65536<br>

</details>

<a id="case-16"></a>

<details><summary>C16 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;class&#95;mutex&#95;invariant</summary>

- selftest: false; roles: —; scenario tags: S-CLASS-MUTEX
- declared_native_seed: 819915; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccDetect; source: /home/piyan/XS/workspace/output/task-000014/workspace/ut&#95;project/dut/DCacheEccDetect/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6bfe4ebd97606c82f1de1cbeb0fc77838f5bc00fc61bf497532ef2722523382f
- Waveform: [results/20261225T114259Z-9b2cbcff/waveforms/main/dut-8.fst](../results/20261225T114259Z-9b2cbcff/waveforms/main/dut-8.fst); DUT: class: DUTDCacheEccDetect; source: /home/piyan/XS/workspace/output/task-000014/workspace/ut&#95;project/dut/DCacheEccDetect/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.006792495027184486 | not recorded |
| call | passed | 0.013494831044226885 | not recorded |
| teardown | passed | 0.007779634092003107 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 56/56; truncated at capture: false): S-CLASS-MUTEX: valid&#95;levels=&#91;0, 1&#93; vectors=29 checks=58<br>

</details>

<a id="case-17"></a>

<details><summary>C17 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;comb&#95;history&#95;consistency</summary>

- selftest: false; roles: —; scenario tags: S-COMB-HISTORY
- declared_native_seed: 819915; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccDetect; source: /home/piyan/XS/workspace/output/task-000014/workspace/ut&#95;project/dut/DCacheEccDetect/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6bfe4ebd97606c82f1de1cbeb0fc77838f5bc00fc61bf497532ef2722523382f
- Waveform: [results/20261225T114259Z-9b2cbcff/waveforms/main/dut-9.fst](../results/20261225T114259Z-9b2cbcff/waveforms/main/dut-9.fst); DUT: class: DUTDCacheEccDetect; source: /home/piyan/XS/workspace/output/task-000014/workspace/ut&#95;project/dut/DCacheEccDetect/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.006827813107520342 | not recorded |
| call | passed | 0.0026430750731378794 | not recorded |
| teardown | passed | 0.08618108904920518 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 86/86; truncated at capture: false): S-COMB-HISTORY: points=5 A&#95;phases=&#91;0, 2, 4&#93; repeat&#95;consistent=True A&#95;output=(0, 0, 0)<br>

</details>

<a id="case-18"></a>

<details><summary>C18 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;ded&#95;all&#95;pairs</summary>

- selftest: false; roles: —; scenario tags: S-DED-ALL-PAIRS
- declared_native_seed: 819915; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccDetect; source: /home/piyan/XS/workspace/output/task-000014/workspace/ut&#95;project/dut/DCacheEccDetect/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6bfe4ebd97606c82f1de1cbeb0fc77838f5bc00fc61bf497532ef2722523382f
- Waveform: [results/20261225T114259Z-9b2cbcff/waveforms/main/dut-7.fst](../results/20261225T114259Z-9b2cbcff/waveforms/main/dut-7.fst); DUT: class: DUTDCacheEccDetect; source: /home/piyan/XS/workspace/output/task-000014/workspace/ut&#95;project/dut/DCacheEccDetect/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023995835101231933 | not recorded |
| call | passed | 0.04218184691853821 | not recorded |
| teardown | passed | 0.01868294202722609 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 49/49; truncated at capture: false): S-DED-ALL-PAIRS: unique pairs=231/231 checks=231<br>

</details>

<a id="case-19"></a>

<details><summary>C19 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;sec&#95;data&#95;bit&#95;single&#95;error&#95;mask</summary>

- selftest: false; roles: —; scenario tags: S-SEC-DATA-BIT
- declared_native_seed: 819915; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccDetect; source: /home/piyan/XS/workspace/output/task-000014/workspace/ut&#95;project/dut/DCacheEccDetect/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6bfe4ebd97606c82f1de1cbeb0fc77838f5bc00fc61bf497532ef2722523382f
- Waveform: [results/20261225T114259Z-9b2cbcff/waveforms/main/dut-5.fst](../results/20261225T114259Z-9b2cbcff/waveforms/main/dut-5.fst); DUT: class: DUTDCacheEccDetect; source: /home/piyan/XS/workspace/output/task-000014/workspace/ut&#95;project/dut/DCacheEccDetect/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.004974345909431577 | not recorded |
| call | passed | 0.01963566103950143 | not recorded |
| teardown | passed | 0.013175338041037321 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 61/61; truncated at capture: false): S-SEC-DATA-BIT: data positions=16/16 bitmap=0xffff checks=96<br>

</details>

<a id="case-20"></a>

<details><summary>C20 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;sec&#95;parity&#95;bit&#95;single&#95;error&#95;mask</summary>

- selftest: false; roles: —; scenario tags: S-SEC-PARITY-BIT
- declared_native_seed: 819915; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccDetect; source: /home/piyan/XS/workspace/output/task-000014/workspace/ut&#95;project/dut/DCacheEccDetect/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6bfe4ebd97606c82f1de1cbeb0fc77838f5bc00fc61bf497532ef2722523382f
- Waveform: [results/20261225T114259Z-9b2cbcff/waveforms/main/dut-6.fst](../results/20261225T114259Z-9b2cbcff/waveforms/main/dut-6.fst); DUT: class: DUTDCacheEccDetect; source: /home/piyan/XS/workspace/output/task-000014/workspace/ut&#95;project/dut/DCacheEccDetect/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.004934763070195913 | not recorded |
| call | passed | 0.00738618103787303 | not recorded |
| teardown | passed | 0.009126235963776708 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 65/65; truncated at capture: false): S-SEC-PARITY-BIT: parity positions=6/6 bitmap=0x3f0000 checks=36<br>

</details>

<a id="case-21"></a>

<details><summary>C21 · PASS · tests/test&#95;transaction&#95;api.py::test&#95;env&#95;request&#95;validation&#95;and&#95;emit&#95;does&#95;not&#95;touch&#95;pins</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 819915; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccDetect; source: /home/piyan/XS/workspace/output/task-000014/workspace/ut&#95;project/dut/DCacheEccDetect/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6bfe4ebd97606c82f1de1cbeb0fc77838f5bc00fc61bf497532ef2722523382f

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0043701590038836 | not recorded |
| call | passed | 0.0006653990130871534 | not recorded |
| teardown | passed | 0.0034945779480040073 | not recorded |

</details>

<a id="case-22"></a>

<details><summary>C22 · PASS · tests/test&#95;transaction&#95;api.py::test&#95;lifecycle&#95;transitions&#95;reject&#95;out&#95;of&#95;order&#95;and&#95;duplicates</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 819915; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccDetect; source: /home/piyan/XS/workspace/output/task-000014/workspace/ut&#95;project/dut/DCacheEccDetect/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6bfe4ebd97606c82f1de1cbeb0fc77838f5bc00fc61bf497532ef2722523382f

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.004323980072513223 | not recorded |
| call | passed | 0.0014838669449090958 | not recorded |
| teardown | passed | 0.003841270925477147 | not recorded |

</details>

<a id="case-23"></a>

<details><summary>C23 · PASS · tests/test&#95;transaction&#95;api.py::test&#95;minimal&#95;legal&#95;transaction&#95;through&#95;basic&#95;api</summary>

- selftest: false; roles: api; scenario tags: S-NO-ERROR-BOUNDARY
- declared_native_seed: 819915; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccDetect; source: /home/piyan/XS/workspace/output/task-000014/workspace/ut&#95;project/dut/DCacheEccDetect/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6bfe4ebd97606c82f1de1cbeb0fc77838f5bc00fc61bf497532ef2722523382f
- Waveform: [results/20261225T114259Z-9b2cbcff/waveforms/main/dut-10.fst](../results/20261225T114259Z-9b2cbcff/waveforms/main/dut-10.fst); DUT: class: DUTDCacheEccDetect; source: /home/piyan/XS/workspace/output/task-000014/workspace/ut&#95;project/dut/DCacheEccDetect/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0052579420153051615 | not recorded |
| call | passed | 0.001673972001299262 | not recorded |
| teardown | passed | 0.005143827060237527 | not recorded |

</details>

<a id="case-24"></a>

<details><summary>C24 · PASS · tests/test&#95;transaction&#95;api.py::test&#95;request&#95;admission&#95;rejects&#95;missing&#95;unknown&#95;and&#95;out&#95;of&#95;range&#95;fields</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0001296240370720625 | not recorded |
| call | passed | 0.0008026130963116884 | not recorded |
| teardown | passed | 0.00010554585605859756 | not recorded |

</details>

<a id="case-25"></a>

<details><summary>C25 · PASS · tests/test&#95;transaction&#95;api.py::test&#95;valid&#95;zero&#95;gates&#95;outputs&#95;through&#95;basic&#95;api</summary>

- selftest: false; roles: api; scenario tags: S-VALID-GATE-ZERO
- declared_native_seed: 819915; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCacheEccDetect; source: /home/piyan/XS/workspace/output/task-000014/workspace/ut&#95;project/dut/DCacheEccDetect/&#95;&#95;init&#95;&#95;.py; matching build IDs: 6bfe4ebd97606c82f1de1cbeb0fc77838f5bc00fc61bf497532ef2722523382f
- Waveform: [results/20261225T114259Z-9b2cbcff/waveforms/main/dut-11.fst](../results/20261225T114259Z-9b2cbcff/waveforms/main/dut-11.fst); DUT: class: DUTDCacheEccDetect; source: /home/piyan/XS/workspace/output/task-000014/workspace/ut&#95;project/dut/DCacheEccDetect/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.004589807009324431 | not recorded |
| call | passed | 0.0017891349270939827 | not recorded |
| teardown | passed | 0.004411429865285754 | not recorded |

</details>

### Run provenance and original artifacts

- Recorded runtime: python: /home/piyan/.venvs/ucagent/bin/python; toffee&#95;module: /home/piyan/.venvs/ucagent/lib/python3.12/site-packages/toffee/&#95;&#95;init&#95;&#95;.py; toffee&#95;version: 2.4.1; xcomm&#95;version: 2.1.0
- Recorded selection: keyword: ; markers: ; targets: tests
- Recorded exit code: 0 (not a hardware verdict)
- Source-map identity: files: 45; sha256: 84d8c500db0dd50ea243740b2eecc606ff8ed1e16245e4446d0bc131fd081ddb
- Receipt signature: 09b14e5a37dd55bd5f950a1dda8ab0e6c5a31e773164958f08dddb36b98467c5

The receipt and manifest retain source hashes and build identities. Equal requested or declared seeds do not establish identical native stimulus across versions.

- [results/20261225T114259Z-9b2cbcff/cases.json](../results/20261225T114259Z-9b2cbcff/cases.json)
- [results/20261225T114259Z-9b2cbcff/junit.xml](../results/20261225T114259Z-9b2cbcff/junit.xml)
- [results/20261225T114259Z-9b2cbcff/manifest.json](../results/20261225T114259Z-9b2cbcff/manifest.json)
- [results/20261225T114259Z-9b2cbcff/receipt.json](../results/20261225T114259Z-9b2cbcff/receipt.json)
- [results/20261225T114259Z-9b2cbcff/stderr.log](../results/20261225T114259Z-9b2cbcff/stderr.log)
- [results/20261225T114259Z-9b2cbcff/stdout.log](../results/20261225T114259Z-9b2cbcff/stdout.log)

<!-- toffee-ut-summary:end -->
