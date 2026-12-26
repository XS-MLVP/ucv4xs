
# Verification report

## 当前结论

**交付状态：INCOMPLETE（可交付验证报告，不等于硬件验收通过）。**

本任务对 `AgeDetector_36` 在真实原生 DUT 上完成了 Toffee UT 环境、12 个 active 场景的定向与约束随机测试、功能覆盖与原生行/分支/翻转覆盖审阅。当前签名全量运行 `results/20261225T145209Z-a2bca074`（full_selection=true，requested seed 289297，receipt signature `85dc4001e08223b16279dfb243b742016e2942df0a3af3c7f2115e9d8196a77b`）共执行 34 个精确 pytest nodeid：25 个功能候选（15 个 api + 10 个 random）与 9 个设施自检（7 个 env_selftest + 2 个 scenario_traceability），全部 PASS，0 FAIL / 0 ERROR / 0 UNCERTAIN。因此当前没有失败节点，未创建任何 `docs/bugs/open/` CASE 目录或问题报告（按规则零失败不建占位 CASE）。所有比较由 `ut_project/checker.py` 用独立有序 ID 列表模型在 `io_out[11:0]` 上逐位完成；所有功能节点均经 `ut_project/env/__init__.py` 事务 API 驱动合法输入。

### 实际验收范围

- 已执行并 PASS：验证规格中 12 个 active 场景（S-RESET-INIT、S-RESET-ACTIVE、S-ORDER-SINGLE、S-ORDER-MULTI、S-READY-DOMAINS、S-REMOVE-SINGLE-MULTI、S-OVERLAP-DIFF、S-OVERLAP-SAME、S-REUSE-ROUNDS、S-TIMING-PRE-POST、S-HOLD-IDLE-READY、S-POOL-RTL12）的定向 api 与约束随机节点；具体 nodeid、阶段与诊断见上方生成区与 `results/20261225T145209Z-a2bca074/cases.json`。
- 未执行/未计通过：`S-POOL-40`（deferred/gap）、`S-ILLEGAL-READY` 与 `S-STALE-READY-POSTEDGE`（out-of-domain）；静态候选 `S-POOL-1` 与 `S-RESET-OUT-1` 维持 out-of-domain，无 `rtl` 根因确认。
- 本 DUT 责任边界：只验证单个 12-entry rport 切片；三个 bank 实例（AgeDetector_36..38）组合行为与上游 `LoadQueueReplay` 调度不在本层证明范围。

### 已知缺口与未证明义务

- **40-entry 合同 vs 12-entry RTL 冲突（AGE-POOL open）**：`AgeDetector_36/design__age.md:3,34` 记录 40 entries，而受验 `AgeDetector_36/AgeDetector_36.sv:49-55` 仅有 12-bit 端口（78 个年龄/对角寄存器），`LoadQueueReplay.scala:709` 实例化为 12-entry 切片。当前合法驱动无法表达索引 12..39，`S-POOL-40` 保持 deferred/gap；已执行的 `test_pool_12_slots_reverse_fill_and_endpoints` 只证明 12 槽 0..11。
- **要求依据仍为 inferred/open**：`UTProject(action="inspect")` 为 `document_mode: derive`、`documents: {}`，9 个候选要求（AGE-RESET/ORDER/READY/REMOVE/OVERLAP/REUSE/TIMING/HOLD/POOL）均未升级为 `confirmed`；没有启动时独立确认文档，不能冒充独立 oracle。
- **观察精度/隐藏义务**：OBS-LIVE（无公开 valid/occupancy 输出）、OBS-AGE（内部 age_* 不作为 oracle）、OBS-ASSERT（Scala 第 710 行 one-hot 断言未导出到 RTL）、OBS-WIDTH 与 OBS-RESETOUT（reset=1 且 io_ready!=0 属合法域外）保持未证明；非法 ready 与删除后 stale-ready post-edge 保持 out-of-domain，不比较、不采样、不计 PASS。

### 覆盖状态（要求 / 采集 / 复核）

- 功能覆盖：本任务未给出具体百分比阈值，但已采集当前全量 `functional-coverage.json`，9 个正式功能组（reset/order/ready/remove/overlap/reuse/timing/hold/pool12）均达 goal=100%，`covered: true`；辅助自检组 `G-AUX-SELFCHECK` 隔离且不计入功能覆盖。
- 原生覆盖：`line_coverage_required: true`，已采集并逐点复核。原始计数 line 764/844（90.52%，80 零）、branch 3/4（75%，1 零）、toggle 236/236（100%，0 零），配置阈值 99/99/90。81 个零点全部有独立结构/配置依据判为 justified：`AgeDetector_36.sv:1011-1088`（78 line）与 `:1010`（1 branch）为 `ENABLE_INITIAL_REG_` 时间 0 initial 块在构造时以 reset=0 执行、公共接口无法在构造前写 reset 的仿真初始化冗余路径（功能异步复位 always 块 :156-236 已命中并由 S-RESET-* 比较）；`AgeDetector_36_top.sv:37-38`（2 line）为未调用的 DPI finish 辅助函数。处置后有效覆盖 line/branch/toggle 均 100%，达到阈值；审阅状态 complete。
- 覆盖结论仅对当前构建/源文件（build `19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b`）与当前全量有效，不改变上述未证明项。

### 设施状态与限制

- 当前全量 25 个功能节点的 `cases.json` 均记录 `waveform_errors: ["Native DUT produced no waveform; check trace build and registration before simulation"]`，receipt `waveforms: {}`：本轮**未获得任何可用原生波形**。当前无失败节点，因此未调用 `WaveInfo` 做根因分析；但该限制是验证设施自检缺口，任何需要波形证据的根因确认或硬件验收都不能据此声称已取得，也不能以日志代替采样沿。需设施维护者检查 native trace build/registration 后重跑受影响节点。
- 其余设施自检（7 个 env_selftest + 2 个 scenario_traceability）全部 PASS；Python/toffee 运行时与构建身份见上方 Run provenance。

### 下一步

1. 设计/接口负责人确认本次目标规模：确认 12-entry 切片即目标，或提供 40-entry 参数化 RTL；确认后重开 `AGE-POOL` 并补索引 12..39 / 端点 0、39 的定向实验。
2. 用户/操作者提供启动时独立确认的需求文档并重启盘点，以将 9 个 inferred/open 要求升级为 confirmed。
3. 若需判定 reset 期间任意 ready 的输出合同，请消费者/系统负责人提供独立定义后再补定向样本。
4. 设施维护者排查 native trace 构建/注册，使波形采集可用；后续若需波形根因证据先补采对应节点。
5. 若修订测试、种子、构建或 RTL，按影响范围重跑并重新审阅当前全量与受影响原生零点。

> 说明：以上人工结论位于工具生成摘要块之外；生成区的计数、链接与 provenance 由 `UTProject(action="summary")` 从当前签名全量生成，未手写修改。

<!-- toffee-ut-summary:start -->

## ToffeeUT result

**Delivery status: INCOMPLETE**

- Run: [results/20261225T145209Z-a2bca074](../results/20261225T145209Z-a2bca074)
- Full selection: true; requested seed: 289297
- Full machine evidence: [delivery-summary.json](delivery-summary.json)

Counts are exact pytest nodeids. Non-selftest means functional-candidate selection, not proof of implementation or checking. Exit code 0 and coverage hits are not hardware PASS.

| Case population | Total | Raw outcomes |
|---|---:|---|
| all | 34 | PASS: 34 |
| functional | 25 | PASS: 25 |
| selftest | 9 | PASS: 9 |

### Scope and evidence gaps

- Unconfirmed requirements: AGE-RESET, AGE-ORDER, AGE-READY, AGE-REMOVE, AGE-OVERLAP, AGE-REUSE, AGE-TIMING, AGE-HOLD, AGE-POOL
- Scope exclusions: S-POOL-40, S-ILLEGAL-READY, S-STALE-READY-POSTEDGE, static:S-POOL-1, static:S-RESET-OUT-1
- Static candidates: id: S-POOL-1; source: AgeDetector&#95;36/AgeDetector&#95;36.sv; status: out-of-domain, id: S-RESET-OUT-1; source: AgeDetector&#95;36/AgeDetector&#95;36.sv; status: out-of-domain

Functional coverage target met: true. Native coverage required: true; review state: complete.

| Native metric | Collection | Hit / found | Zero points | Raw | Effective | Justified | Optional gaps | Target |
|---|---|---:|---:|---:|---:|---:|---:|---|
| line | collected | 764 / 844 | 80 | 90.52% | 100.00% | 80 | 0 | 99% (met) |
| branch | collected | 3 / 4 | 1 | 75.00% | 100.00% | 1 | 0 | 99% (met) |
| toggle | collected | 236 / 236 | 0 | 100.00% | 100.00% | 0 | 0 | 90% (met) |

Coverage artifacts: [/home/piyan/XS/workspace/output/task-000029/workspace/ut&#95;project/results/20261225T145209Z-a2bca074/functional-coverage.json](../results/20261225T145209Z-a2bca074/functional-coverage.json); [/home/piyan/XS/workspace/output/task-000029/workspace/ut&#95;project/results/20261225T145209Z-a2bca074/coverage.html](../results/20261225T145209Z-a2bca074/coverage.html); [/home/piyan/XS/workspace/output/task-000029/workspace/ut&#95;project/results/20261225T145209Z-a2bca074/native/19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b/coverage.dat](../results/20261225T145209Z-a2bca074/native/19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b/coverage.dat)

### Scenario-to-case traceability

Each row is a planned contract. Matches are non-selftest cases with a tagged, passed/failed call phase, not proof of native execution or field checking. Raw outcomes are not requirement verdicts; rows can share nodeids.

Maintained contracts: [design](spec/design/AgeDetector_36.md); [verification](spec/verification/AgeDetector_36.md); [manual reviews](reviews).

| Scenario | Requirement / basis | Source | Scope / reason | Call-phase cases | Raw outcomes |
|---|---|---|---|---|---|
| S-HOLD-IDLE-READY | AGE-HOLD / inferred | [AgeDetector&#95;36/design&#95;&#95;age.md&#35;人类可读功能点](../../AgeDetector_36/design__age.md#%E4%BA%BA%E7%B1%BB%E5%8F%AF%E8%AF%BB%E5%8A%9F%E8%83%BD%E7%82%B9) | active | [C3](#case-3) | PASS: 1 |
| S-ILLEGAL-READY | AGE-READY / inferred | [AgeDetector&#95;36/design&#95;&#95;age.md&#35;人类可读功能点](../../AgeDetector_36/design__age.md#%E4%BA%BA%E7%B1%BB%E5%8F%AF%E8%AF%BB%E5%8A%9F%E8%83%BD%E7%82%B9) | out-of-domain / io&#95;ready 非当前存活项子集属合法输入域外，结果未定义；design&#95;&#95;age.md 第 17 行禁止用该输入提高覆盖或宣称无效项过滤已测。 | No matching call-phase candidates recorded | — |
| S-ORDER-MULTI | AGE-ORDER / inferred | [AgeDetector&#95;36/design&#95;&#95;age.md&#35;业务语义与边界](../../AgeDetector_36/design__age.md#%E4%B8%9A%E5%8A%A1%E8%AF%AD%E4%B9%89%E4%B8%8E%E8%BE%B9%E7%95%8C) | active | [C4](#case-4), [C23](#case-23) | PASS: 2 |
| S-ORDER-SINGLE | AGE-ORDER / inferred | [AgeDetector&#95;36/design&#95;&#95;age.md&#35;业务语义与边界](../../AgeDetector_36/design__age.md#%E4%B8%9A%E5%8A%A1%E8%AF%AD%E4%B9%89%E4%B8%8E%E8%BE%B9%E7%95%8C) | active | [C5](#case-5), [C2](#case-2), [C24](#case-24) | PASS: 3 |
| S-OVERLAP-DIFF | AGE-OVERLAP / inferred | [AgeDetector&#95;36/design&#95;&#95;age.md&#35;合法输入、复位和观察域](../../AgeDetector_36/design__age.md#%E5%90%88%E6%B3%95%E8%BE%93%E5%85%A5%E3%80%81%E5%A4%8D%E4%BD%8D%E5%92%8C%E8%A7%82%E5%AF%9F%E5%9F%9F) | active | [C6](#case-6), [C25](#case-25) | PASS: 2 |
| S-OVERLAP-SAME | AGE-OVERLAP / inferred | [AgeDetector&#95;36/design&#95;&#95;age.md&#35;合法输入、复位和观察域](../../AgeDetector_36/design__age.md#%E5%90%88%E6%B3%95%E8%BE%93%E5%85%A5%E3%80%81%E5%A4%8D%E4%BD%8D%E5%92%8C%E8%A7%82%E5%AF%9F%E5%9F%9F) | active | [C7](#case-7), [C8](#case-8), [C9](#case-9), [C26](#case-26) | PASS: 4 |
| S-POOL-40 | AGE-POOL / open | [AgeDetector&#95;36/design&#95;&#95;age.md&#35;人类可读功能点](../../AgeDetector_36/design__age.md#%E4%BA%BA%E7%B1%BB%E5%8F%AF%E8%AF%BB%E5%8A%9F%E8%83%BD%E7%82%B9) | deferred / design&#95;&#95;age.md 记录 40 entries 与实际 12-bit RTL 冲突，AGE-POOL 保持 open；当前端口无法合法驱动 40-entry 槽位，需负责人确认目标参数化/RTL 后补例，承接方为设计/接口负责人。 | No matching call-phase candidates recorded | — |
| S-POOL-RTL12 | AGE-POOL / open | [AgeDetector&#95;36/design&#95;&#95;age.md&#35;人类可读功能点](../../AgeDetector_36/design__age.md#%E4%BA%BA%E7%B1%BB%E5%8F%AF%E8%AF%BB%E5%8A%9F%E8%83%BD%E7%82%B9) | active | [C10](#case-10), [C27](#case-27) | PASS: 2 |
| S-READY-DOMAINS | AGE-READY / inferred | [AgeDetector&#95;36/design&#95;&#95;age.md&#35;人类可读功能点](../../AgeDetector_36/design__age.md#%E4%BA%BA%E7%B1%BB%E5%8F%AF%E8%AF%BB%E5%8A%9F%E8%83%BD%E7%82%B9) | active | [C11](#case-11), [C28](#case-28) | PASS: 2 |
| S-REMOVE-SINGLE-MULTI | AGE-REMOVE / inferred | [AgeDetector&#95;36/design&#95;&#95;age.md&#35;业务语义与边界](../../AgeDetector_36/design__age.md#%E4%B8%9A%E5%8A%A1%E8%AF%AD%E4%B9%89%E4%B8%8E%E8%BE%B9%E7%95%8C) | active | [C12](#case-12), [C29](#case-29) | PASS: 2 |
| S-RESET-ACTIVE | AGE-RESET / inferred | [AgeDetector&#95;36/design&#95;&#95;age.md&#35;人类可读功能点](../../AgeDetector_36/design__age.md#%E4%BA%BA%E7%B1%BB%E5%8F%AF%E8%AF%BB%E5%8A%9F%E8%83%BD%E7%82%B9) | active | [C1](#case-1), [C30](#case-30) | PASS: 2 |
| S-RESET-INIT | AGE-RESET / inferred | [AgeDetector&#95;36/design&#95;&#95;age.md&#35;人类可读功能点](../../AgeDetector_36/design__age.md#%E4%BA%BA%E7%B1%BB%E5%8F%AF%E8%AF%BB%E5%8A%9F%E8%83%BD%E7%82%B9) | active | [C13](#case-13) | PASS: 1 |
| S-REUSE-ROUNDS | AGE-REUSE / inferred | [AgeDetector&#95;36/design&#95;&#95;age.md&#35;人类可读功能点](../../AgeDetector_36/design__age.md#%E4%BA%BA%E7%B1%BB%E5%8F%AF%E8%AF%BB%E5%8A%9F%E8%83%BD%E7%82%B9) | active | [C14](#case-14), [C31](#case-31) | PASS: 2 |
| S-STALE-READY-POSTEDGE | AGE-TIMING / inferred | [AgeDetector&#95;36/design&#95;&#95;age.md&#35;合法输入、复位和观察域](../../AgeDetector_36/design__age.md#%E5%90%88%E6%B3%95%E8%BE%93%E5%85%A5%E3%80%81%E5%A4%8D%E4%BD%8D%E5%92%8C%E8%A7%82%E5%AF%9F%E5%9F%9F) | out-of-domain / 删除后 ready 未撤回导致 post-edge 已删 ID 不属于新存活集，属合法域外瞬态；不比较且不作为 PASS 证据。 | No matching call-phase candidates recorded | — |
| S-TIMING-PRE-POST | AGE-TIMING / inferred | [AgeDetector&#95;36/design&#95;&#95;age.md&#35;合法输入、复位和观察域](../../AgeDetector_36/design__age.md#%E5%90%88%E6%B3%95%E8%BE%93%E5%85%A5%E3%80%81%E5%A4%8D%E4%BD%8D%E5%92%8C%E8%A7%82%E5%AF%9F%E5%9F%9F) | active | [C15](#case-15), [C32](#case-32) | PASS: 2 |

### Bug / issue records

Failed case count: 0. Current-run issue record count: 0. Independent root-cause count: not established. Each current failure needs its own CASE report.

### Detailed cases

Look up the exact nodeid in [cases.json](../results/20261225T145209Z-a2bca074/cases.json) for full phase fields, capture text and truncation counts. Scenario tags refer to the planned contracts above. Implementation status, accepted stimulus, actual comparisons and per-UID completion are not established by this run receipt. Captured messages are not parsed into comparisons, completion or effective seed evidence. Waveform links do not prove analysis or continued file availability.

<a id="case-1"></a>

<details><summary>C1 · PASS · tests/test&#95;basic&#95;api.py::test&#95;active&#95;reset&#95;clears&#95;and&#95;rebuilds&#95;reverse&#95;order</summary>

- selftest: false; roles: api; scenario tags: S-RESET-ACTIVE
- declared_native_seed: 289297; effective native seed: not proved by receipt.
- Native DUT: class: DUTAgeDetector&#95;36; source: /home/piyan/XS/workspace/output/task-000029/workspace/ut&#95;project/dut/AgeDetector&#95;36/&#95;&#95;init&#95;&#95;.py; matching build IDs: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.007607191102579236 | not recorded |
| call | passed | 0.01485884515568614 | not recorded |
| teardown | passed | 0.00972673506475985 | not recorded |

</details>

<a id="case-2"></a>

<details><summary>C2 · PASS · tests/test&#95;basic&#95;api.py::test&#95;api&#95;lifecycle&#95;and&#95;first&#95;contract&#95;response</summary>

- selftest: false; roles: api; scenario tags: S-ORDER-SINGLE
- declared_native_seed: 289297; effective native seed: not proved by receipt.
- Native DUT: class: DUTAgeDetector&#95;36; source: /home/piyan/XS/workspace/output/task-000029/workspace/ut&#95;project/dut/AgeDetector&#95;36/&#95;&#95;init&#95;&#95;.py; matching build IDs: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.007297022035345435 | not recorded |
| call | passed | 0.0068742940202355385 | not recorded |
| teardown | passed | 0.009648591978475451 | not recorded |

</details>

<a id="case-3"></a>

<details><summary>C3 · PASS · tests/test&#95;basic&#95;api.py::test&#95;hold&#95;idle&#95;and&#95;ready&#95;only&#95;changes</summary>

- selftest: false; roles: api; scenario tags: S-HOLD-IDLE-READY
- declared_native_seed: 289297; effective native seed: not proved by receipt.
- Native DUT: class: DUTAgeDetector&#95;36; source: /home/piyan/XS/workspace/output/task-000029/workspace/ut&#95;project/dut/AgeDetector&#95;36/&#95;&#95;init&#95;&#95;.py; matching build IDs: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0081644500605762 | not recorded |
| call | passed | 0.010541585041210055 | not recorded |
| teardown | passed | 0.009132253006100655 | not recorded |

</details>

<a id="case-4"></a>

<details><summary>C4 · PASS · tests/test&#95;basic&#95;api.py::test&#95;order&#95;multi&#95;port&#95;order&#95;and&#95;sparse&#95;ports</summary>

- selftest: false; roles: api; scenario tags: S-ORDER-MULTI
- declared_native_seed: 289297; effective native seed: not proved by receipt.
- Native DUT: class: DUTAgeDetector&#95;36; source: /home/piyan/XS/workspace/output/task-000029/workspace/ut&#95;project/dut/AgeDetector&#95;36/&#95;&#95;init&#95;&#95;.py; matching build IDs: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0073046821635216475 | not recorded |
| call | passed | 0.03569235419854522 | not recorded |
| teardown | passed | 0.010113992029801011 | not recorded |

</details>

<a id="case-5"></a>

<details><summary>C5 · PASS · tests/test&#95;basic&#95;api.py::test&#95;order&#95;single&#95;arrival&#95;not&#95;numeric</summary>

- selftest: false; roles: api; scenario tags: S-ORDER-SINGLE
- declared_native_seed: 289297; effective native seed: not proved by receipt.
- Native DUT: class: DUTAgeDetector&#95;36; source: /home/piyan/XS/workspace/output/task-000029/workspace/ut&#95;project/dut/AgeDetector&#95;36/&#95;&#95;init&#95;&#95;.py; matching build IDs: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.007976640947163105 | not recorded |
| call | passed | 0.014100051019340754 | not recorded |
| teardown | passed | 0.009410504950210452 | not recorded |

</details>

<a id="case-6"></a>

<details><summary>C6 · PASS · tests/test&#95;basic&#95;api.py::test&#95;overlap&#95;different&#95;id&#95;delete&#95;and&#95;enqueue&#95;atomic</summary>

- selftest: false; roles: api; scenario tags: S-OVERLAP-DIFF
- declared_native_seed: 289297; effective native seed: not proved by receipt.
- Native DUT: class: DUTAgeDetector&#95;36; source: /home/piyan/XS/workspace/output/task-000029/workspace/ut&#95;project/dut/AgeDetector&#95;36/&#95;&#95;init&#95;&#95;.py; matching build IDs: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.008965915068984032 | not recorded |
| call | passed | 0.01800751406699419 | not recorded |
| teardown | passed | 0.009896054165437818 | not recorded |

</details>

<a id="case-7"></a>

<details><summary>C7 · PASS · tests/test&#95;basic&#95;api.py::test&#95;overlap&#95;same&#95;id&#95;delete&#95;wins&#95;then&#95;independent&#95;enqueue&#91;0&#93;</summary>

- selftest: false; roles: api; scenario tags: S-OVERLAP-SAME
- declared_native_seed: 289297; effective native seed: not proved by receipt.
- Native DUT: class: DUTAgeDetector&#95;36; source: /home/piyan/XS/workspace/output/task-000029/workspace/ut&#95;project/dut/AgeDetector&#95;36/&#95;&#95;init&#95;&#95;.py; matching build IDs: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.007602734956890345 | not recorded |
| call | passed | 0.026002810103818774 | not recorded |
| teardown | passed | 0.012715267948806286 | not recorded |

</details>

<a id="case-8"></a>

<details><summary>C8 · PASS · tests/test&#95;basic&#95;api.py::test&#95;overlap&#95;same&#95;id&#95;delete&#95;wins&#95;then&#95;independent&#95;enqueue&#91;1&#93;</summary>

- selftest: false; roles: api; scenario tags: S-OVERLAP-SAME
- declared_native_seed: 289297; effective native seed: not proved by receipt.
- Native DUT: class: DUTAgeDetector&#95;36; source: /home/piyan/XS/workspace/output/task-000029/workspace/ut&#95;project/dut/AgeDetector&#95;36/&#95;&#95;init&#95;&#95;.py; matching build IDs: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.007380822906270623 | not recorded |
| call | passed | 0.021996036171913147 | not recorded |
| teardown | passed | 0.010009414050728083 | not recorded |

</details>

<a id="case-9"></a>

<details><summary>C9 · PASS · tests/test&#95;basic&#95;api.py::test&#95;overlap&#95;same&#95;id&#95;delete&#95;wins&#95;then&#95;independent&#95;enqueue&#91;2&#93;</summary>

- selftest: false; roles: api; scenario tags: S-OVERLAP-SAME
- declared_native_seed: 289297; effective native seed: not proved by receipt.
- Native DUT: class: DUTAgeDetector&#95;36; source: /home/piyan/XS/workspace/output/task-000029/workspace/ut&#95;project/dut/AgeDetector&#95;36/&#95;&#95;init&#95;&#95;.py; matching build IDs: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00793469394557178 | not recorded |
| call | passed | 0.023827906930819154 | not recorded |
| teardown | passed | 0.00990491989068687 | not recorded |

</details>

<a id="case-10"></a>

<details><summary>C10 · PASS · tests/test&#95;basic&#95;api.py::test&#95;pool&#95;12&#95;slots&#95;reverse&#95;fill&#95;and&#95;endpoints</summary>

- selftest: false; roles: api; scenario tags: S-POOL-RTL12
- declared_native_seed: 289297; effective native seed: not proved by receipt.
- Native DUT: class: DUTAgeDetector&#95;36; source: /home/piyan/XS/workspace/output/task-000029/workspace/ut&#95;project/dut/AgeDetector&#95;36/&#95;&#95;init&#95;&#95;.py; matching build IDs: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0071582619566470385 | not recorded |
| call | passed | 0.04258687817491591 | not recorded |
| teardown | passed | 0.009950117906555533 | not recorded |

</details>

<a id="case-11"></a>

<details><summary>C11 · PASS · tests/test&#95;basic&#95;api.py::test&#95;ready&#95;subset&#95;domains&#95;and&#95;rewrites</summary>

- selftest: false; roles: api; scenario tags: S-READY-DOMAINS
- declared_native_seed: 289297; effective native seed: not proved by receipt.
- Native DUT: class: DUTAgeDetector&#95;36; source: /home/piyan/XS/workspace/output/task-000029/workspace/ut&#95;project/dut/AgeDetector&#95;36/&#95;&#95;init&#95;&#95;.py; matching build IDs: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.007591148838400841 | not recorded |
| call | passed | 0.031596495071426034 | not recorded |
| teardown | passed | 0.011782899033278227 | not recorded |

</details>

<a id="case-12"></a>

<details><summary>C12 · PASS · tests/test&#95;basic&#95;api.py::test&#95;remove&#95;single&#95;multi&#95;and&#95;idempotent</summary>

- selftest: false; roles: api; scenario tags: S-REMOVE-SINGLE-MULTI
- declared_native_seed: 289297; effective native seed: not proved by receipt.
- Native DUT: class: DUTAgeDetector&#95;36; source: /home/piyan/XS/workspace/output/task-000029/workspace/ut&#95;project/dut/AgeDetector&#95;36/&#95;&#95;init&#95;&#95;.py; matching build IDs: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.008940133964642882 | not recorded |
| call | passed | 0.03963549993932247 | not recorded |
| teardown | passed | 0.010471238056197762 | not recorded |

</details>

<a id="case-13"></a>

<details><summary>C13 · PASS · tests/test&#95;basic&#95;api.py::test&#95;reset&#95;init&#95;rebuild&#95;order</summary>

- selftest: false; roles: api; scenario tags: S-RESET-INIT
- declared_native_seed: 289297; effective native seed: not proved by receipt.
- Native DUT: class: DUTAgeDetector&#95;36; source: /home/piyan/XS/workspace/output/task-000029/workspace/ut&#95;project/dut/AgeDetector&#95;36/&#95;&#95;init&#95;&#95;.py; matching build IDs: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03086432791315019 | not recorded |
| call | passed | 0.010150525951758027 | not recorded |
| teardown | passed | 0.011529359966516495 | not recorded |

</details>

<a id="case-14"></a>

<details><summary>C14 · PASS · tests/test&#95;basic&#95;api.py::test&#95;reuse&#95;rounds&#95;and&#95;twelve&#95;slot&#95;cycle</summary>

- selftest: false; roles: api; scenario tags: S-REUSE-ROUNDS
- declared_native_seed: 289297; effective native seed: not proved by receipt.
- Native DUT: class: DUTAgeDetector&#95;36; source: /home/piyan/XS/workspace/output/task-000029/workspace/ut&#95;project/dut/AgeDetector&#95;36/&#95;&#95;init&#95;&#95;.py; matching build IDs: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.007244125008583069 | not recorded |
| call | passed | 0.10136844799853861 | not recorded |
| teardown | passed | 0.011713731102645397 | not recorded |

</details>

<a id="case-15"></a>

<details><summary>C15 · PASS · tests/test&#95;basic&#95;api.py::test&#95;timing&#95;registered&#95;age&#95;pre&#95;post</summary>

- selftest: false; roles: api; scenario tags: S-TIMING-PRE-POST
- declared_native_seed: 289297; effective native seed: not proved by receipt.
- Native DUT: class: DUTAgeDetector&#95;36; source: /home/piyan/XS/workspace/output/task-000029/workspace/ut&#95;project/dut/AgeDetector&#95;36/&#95;&#95;init&#95;&#95;.py; matching build IDs: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.009086862904950976 | not recorded |
| call | passed | 0.009120814967900515 | not recorded |
| teardown | passed | 0.008910211967304349 | not recorded |

</details>

<a id="case-16"></a>

<details><summary>C16 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;aux&#95;selfcheck&#95;group&#95;isolated</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 289297; effective native seed: not proved by receipt.
- Native DUT: class: DUTAgeDetector&#95;36; source: /home/piyan/XS/workspace/output/task-000029/workspace/ut&#95;project/dut/AgeDetector&#95;36/&#95;&#95;init&#95;&#95;.py; matching build IDs: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.006516705034300685 | not recorded |
| call | passed | 0.0006895910482853651 | not recorded |
| teardown | passed | 0.004634299082681537 | not recorded |

</details>

<a id="case-17"></a>

<details><summary>C17 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;positive&#95;control&#95;chain</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 289297; effective native seed: not proved by receipt.
- Native DUT: class: DUTAgeDetector&#95;36; source: /home/piyan/XS/workspace/output/task-000029/workspace/ut&#95;project/dut/AgeDetector&#95;36/&#95;&#95;init&#95;&#95;.py; matching build IDs: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.007521797902882099 | not recorded |
| call | passed | 0.013395097805187106 | not recorded |
| teardown | passed | 0.08729475713334978 | not recorded |

</details>

<a id="case-18"></a>

<details><summary>C18 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;reset&#95;cancels&#95;lifecycles&#95;accounting</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 289297; effective native seed: not proved by receipt.
- Native DUT: class: DUTAgeDetector&#95;36; source: /home/piyan/XS/workspace/output/task-000029/workspace/ut&#95;project/dut/AgeDetector&#95;36/&#95;&#95;init&#95;&#95;.py; matching build IDs: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.006800554925575852 | not recorded |
| call | passed | 0.005352634005248547 | not recorded |
| teardown | passed | 0.005646995967254043 | not recorded |

</details>

<a id="case-19"></a>

<details><summary>C19 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;single&#95;error&#95;illegal&#95;domain&#95;rejected</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 289297; effective native seed: not proved by receipt.
- Native DUT: class: DUTAgeDetector&#95;36; source: /home/piyan/XS/workspace/output/task-000029/workspace/ut&#95;project/dut/AgeDetector&#95;36/&#95;&#95;init&#95;&#95;.py; matching build IDs: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0059439619071781635 | not recorded |
| call | passed | 0.0030527631752192974 | not recorded |
| teardown | passed | 0.004717082949355245 | not recorded |

</details>

<a id="case-20"></a>

<details><summary>C20 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;single&#95;error&#95;snapshot&#95;consistency</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 289297; effective native seed: not proved by receipt.
- Native DUT: class: DUTAgeDetector&#95;36; source: /home/piyan/XS/workspace/output/task-000029/workspace/ut&#95;project/dut/AgeDetector&#95;36/&#95;&#95;init&#95;&#95;.py; matching build IDs: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.006054058903828263 | not recorded |
| call | passed | 0.002262075897306204 | not recorded |
| teardown | passed | 0.005543272942304611 | not recorded |

</details>

<a id="case-21"></a>

<details><summary>C21 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;single&#95;error&#95;wrong&#95;expected</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 289297; effective native seed: not proved by receipt.
- Native DUT: class: DUTAgeDetector&#95;36; source: /home/piyan/XS/workspace/output/task-000029/workspace/ut&#95;project/dut/AgeDetector&#95;36/&#95;&#95;init&#95;&#95;.py; matching build IDs: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01039324002340436 | not recorded |
| call | passed | 0.003676418913528323 | not recorded |
| teardown | passed | 0.005150877172127366 | not recorded |

</details>

<a id="case-22"></a>

<details><summary>C22 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;transaction&#95;lifecycle&#95;phases</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 289297; effective native seed: not proved by receipt.
- Native DUT: class: DUTAgeDetector&#95;36; source: /home/piyan/XS/workspace/output/task-000029/workspace/ut&#95;project/dut/AgeDetector&#95;36/&#95;&#95;init&#95;&#95;.py; matching build IDs: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0068886729422956705 | not recorded |
| call | passed | 0.003714438062161207 | not recorded |
| teardown | passed | 0.005811255890876055 | not recorded |

</details>

<a id="case-23"></a>

<details><summary>C23 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;order&#95;multi&#95;sparse&#95;ports</summary>

- selftest: false; roles: random; scenario tags: S-ORDER-MULTI
- declared_native_seed: 289297; effective native seed: not proved by receipt.
- Native DUT: class: DUTAgeDetector&#95;36; source: /home/piyan/XS/workspace/output/task-000029/workspace/ut&#95;project/dut/AgeDetector&#95;36/&#95;&#95;init&#95;&#95;.py; matching build IDs: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.008398710982874036 | not recorded |
| call | passed | 0.1294447728432715 | not recorded |
| teardown | passed | 0.016103578032925725 | not recorded |

</details>

<a id="case-24"></a>

<details><summary>C24 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;order&#95;single&#95;permutations</summary>

- selftest: false; roles: random; scenario tags: S-ORDER-SINGLE
- declared_native_seed: 289297; effective native seed: not proved by receipt.
- Native DUT: class: DUTAgeDetector&#95;36; source: /home/piyan/XS/workspace/output/task-000029/workspace/ut&#95;project/dut/AgeDetector&#95;36/&#95;&#95;init&#95;&#95;.py; matching build IDs: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.007481963839381933 | not recorded |
| call | passed | 0.07352973916567862 | not recorded |
| teardown | passed | 0.010548303835093975 | not recorded |

</details>

<a id="case-25"></a>

<details><summary>C25 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;overlap&#95;diff&#95;delete&#95;and&#95;enq</summary>

- selftest: false; roles: random; scenario tags: S-OVERLAP-DIFF
- declared_native_seed: 289297; effective native seed: not proved by receipt.
- Native DUT: class: DUTAgeDetector&#95;36; source: /home/piyan/XS/workspace/output/task-000029/workspace/ut&#95;project/dut/AgeDetector&#95;36/&#95;&#95;init&#95;&#95;.py; matching build IDs: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01284518907777965 | not recorded |
| call | passed | 0.16309270705096424 | not recorded |
| teardown | passed | 0.011389481835067272 | not recorded |

</details>

<a id="case-26"></a>

<details><summary>C26 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;overlap&#95;same&#95;delete&#95;priority</summary>

- selftest: false; roles: random; scenario tags: S-OVERLAP-SAME
- declared_native_seed: 289297; effective native seed: not proved by receipt.
- Native DUT: class: DUTAgeDetector&#95;36; source: /home/piyan/XS/workspace/output/task-000029/workspace/ut&#95;project/dut/AgeDetector&#95;36/&#95;&#95;init&#95;&#95;.py; matching build IDs: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.010620449902489781 | not recorded |
| call | passed | 0.19098056200891733 | not recorded |
| teardown | passed | 0.011566872941330075 | not recorded |

</details>

<a id="case-27"></a>

<details><summary>C27 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;pool&#95;12&#95;slots&#95;permutations</summary>

- selftest: false; roles: random; scenario tags: S-POOL-RTL12
- declared_native_seed: 289297; effective native seed: not proved by receipt.
- Native DUT: class: DUTAgeDetector&#95;36; source: /home/piyan/XS/workspace/output/task-000029/workspace/ut&#95;project/dut/AgeDetector&#95;36/&#95;&#95;init&#95;&#95;.py; matching build IDs: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.009768008021637797 | not recorded |
| call | passed | 0.18791648908518255 | not recorded |
| teardown | passed | 0.1800131641793996 | not recorded |

</details>

<a id="case-28"></a>

<details><summary>C28 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;ready&#95;subset&#95;domains</summary>

- selftest: false; roles: random; scenario tags: S-READY-DOMAINS
- declared_native_seed: 289297; effective native seed: not proved by receipt.
- Native DUT: class: DUTAgeDetector&#95;36; source: /home/piyan/XS/workspace/output/task-000029/workspace/ut&#95;project/dut/AgeDetector&#95;36/&#95;&#95;init&#95;&#95;.py; matching build IDs: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.012531196931377053 | not recorded |
| call | passed | 0.14141081599518657 | not recorded |
| teardown | passed | 0.01350375497713685 | not recorded |

</details>

<a id="case-29"></a>

<details><summary>C29 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;remove&#95;multi&#95;idempotent</summary>

- selftest: false; roles: random; scenario tags: S-REMOVE-SINGLE-MULTI
- declared_native_seed: 289297; effective native seed: not proved by receipt.
- Native DUT: class: DUTAgeDetector&#95;36; source: /home/piyan/XS/workspace/output/task-000029/workspace/ut&#95;project/dut/AgeDetector&#95;36/&#95;&#95;init&#95;&#95;.py; matching build IDs: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.008826063945889473 | not recorded |
| call | passed | 0.1695629160385579 | not recorded |
| teardown | passed | 0.013185106916353106 | not recorded |

</details>

<a id="case-30"></a>

<details><summary>C30 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;reset&#95;active&#95;arbitrary&#95;history</summary>

- selftest: false; roles: random; scenario tags: S-RESET-ACTIVE
- declared_native_seed: 289297; effective native seed: not proved by receipt.
- Native DUT: class: DUTAgeDetector&#95;36; source: /home/piyan/XS/workspace/output/task-000029/workspace/ut&#95;project/dut/AgeDetector&#95;36/&#95;&#95;init&#95;&#95;.py; matching build IDs: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.006482088938355446 | not recorded |
| call | passed | 0.1322851930744946 | not recorded |
| teardown | passed | 0.014767373912036419 | not recorded |

</details>

<a id="case-31"></a>

<details><summary>C31 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;reuse&#95;rounds&#95;twelve&#95;slots</summary>

- selftest: false; roles: random; scenario tags: S-REUSE-ROUNDS
- declared_native_seed: 289297; effective native seed: not proved by receipt.
- Native DUT: class: DUTAgeDetector&#95;36; source: /home/piyan/XS/workspace/output/task-000029/workspace/ut&#95;project/dut/AgeDetector&#95;36/&#95;&#95;init&#95;&#95;.py; matching build IDs: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.007900252006947994 | not recorded |
| call | passed | 0.06421984499320388 | not recorded |
| teardown | passed | 0.01046632812358439 | not recorded |

</details>

<a id="case-32"></a>

<details><summary>C32 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;timing&#95;pre&#95;post&#95;delete&#95;oldest</summary>

- selftest: false; roles: random; scenario tags: S-TIMING-PRE-POST
- declared_native_seed: 289297; effective native seed: not proved by receipt.
- Native DUT: class: DUTAgeDetector&#95;36; source: /home/piyan/XS/workspace/output/task-000029/workspace/ut&#95;project/dut/AgeDetector&#95;36/&#95;&#95;init&#95;&#95;.py; matching build IDs: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.022583885118365288 | not recorded |
| call | passed | 0.13344380701892078 | not recorded |
| teardown | passed | 0.013170748949050903 | not recorded |

</details>

<a id="case-33"></a>

<details><summary>C33 · PASS · tests/test&#95;scenario&#95;traceability.py::test&#95;active&#95;scenarios&#95;have&#95;registered&#95;test&#95;entries</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0003074849955737591 | not recorded |
| call | passed | 0.04530914407223463 | not recorded |
| teardown | passed | 0.0002801408991217613 | not recorded |

</details>

<a id="case-34"></a>

<details><summary>C34 · PASS · tests/test&#95;scenario&#95;traceability.py::test&#95;coverage&#95;traceability&#95;ledger&#95;consistent</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0002037310041487217 | not recorded |
| call | passed | 0.0002775350585579872 | not recorded |
| teardown | passed | 0.0008543310686945915 | not recorded |

</details>

### Run provenance and original artifacts

- Recorded runtime: python: /home/piyan/.venvs/ucagent/bin/python; toffee&#95;module: /home/piyan/.venvs/ucagent/lib/python3.12/site-packages/toffee/&#95;&#95;init&#95;&#95;.py; toffee&#95;version: 2.4.1; xcomm&#95;version: 2.1.0
- Recorded selection: keyword: ; markers: ; targets: tests
- Recorded exit code: 0 (not a hardware verdict)
- Source-map identity: files: 45; sha256: a81be36ed3e1f540f75574ca8b2cee02cb797472e5ea606a2a1fe650fed73245
- Receipt signature: 85dc4001e08223b16279dfb243b742016e2942df0a3af3c7f2115e9d8196a77b

The receipt and manifest retain source hashes and build identities. Equal requested or declared seeds do not establish identical native stimulus across versions.

- [results/20261225T145209Z-a2bca074/cases.json](../results/20261225T145209Z-a2bca074/cases.json)
- [results/20261225T145209Z-a2bca074/junit.xml](../results/20261225T145209Z-a2bca074/junit.xml)
- [results/20261225T145209Z-a2bca074/manifest.json](../results/20261225T145209Z-a2bca074/manifest.json)
- [results/20261225T145209Z-a2bca074/receipt.json](../results/20261225T145209Z-a2bca074/receipt.json)
- [results/20261225T145209Z-a2bca074/stderr.log](../results/20261225T145209Z-a2bca074/stderr.log)
- [results/20261225T145209Z-a2bca074/stdout.log](../results/20261225T145209Z-a2bca074/stdout.log)

<!-- toffee-ut-summary:end -->
