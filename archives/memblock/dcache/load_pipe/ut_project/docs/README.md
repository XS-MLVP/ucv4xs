
# Verification report

## 当前结论与验收范围

本次 LoadPipe UT 交付对应 full configured scope，使用当前有效完整运行
[results/20261225T121749Z-becb17e8](../results/20261225T121749Z-becb17e8)
（`full_selection=true`，请求 seed 39705，原生构建
`a8cc573827b98f513839f2fa340a1113e6b4a078f7d7713bd4561ef6e2e0e006`）。
该全量 32/32 PASS（functional 21、selftest 11），无 FAIL/ERROR/UNCERTAIN，
因此当前没有失败节点，也没有 open/closed CASE 或缺陷报告目录；本次未创建空 CASE。
自动生成区中的计数与覆盖结果以工具回执为准，本人工说明不重复手写 PASS 计数。

## 已知 gap 与未确认范围

- 输入盘点为 `document_mode: derive`、`documents: {}`，没有启动时提供的独立规格输入；
  `LP-REQ-001..010` 在本轮保持 inferred/open，无法作为 confirmed 独立正确性依据，
  自动摘要据此判为 **INCOMPLETE**。
- 场景 `LP-SC-KILL-S2`（LP-REQ-010/OBS-008，s2_kill 取消语义 open）与
  `LP-SC-RESET`（LP-REQ-009/OBS-009，复位合同 open）为 deferred，当前无测试入口，
  未运行、未验证，不得视为 PASS。
- 观察与边界缺口 OBS-001..013（响应 valid/ready 端口、S1 反压、缺失 miss 字段、
  bank ready 合同、s1/s2 kill 副作用、tag ECC 编码、spec candidate/grow/grant_bits
  默认值等）保持 open；10 个静态候选中 8 个 unconfirmed、1 个 out-of-domain
  （S-SPEC-GRANT-ALIGN）、1 个 ruled-out（S-VADDRSET-SOURCE），详见
  [LoadPipe-static-review.md](reviews/LoadPipe-static-review.md)。
- 本轮运行未采集到原生 DUT 波形（cases.json 记录 waveform_errors），因此没有
  rtl 分类的根因结论或波形证据；不将日志或比较结果冒充波形观察。

## 覆盖要求、采集与复核

- 功能覆盖为任务要求且已采集：3/3 组达到 100%（`transaction`、`miss`、`conflict`），
  `collection_complete=true`；目标已满足。
- 原生覆盖为任务要求且已采集并复核：line 131/133（原始 98.50%、有效 100%，
  2 个零命中点为生成顶层 `LoadPipe_top.sv` 313-314 的 harness `$finish`，
  已按责任边界 justified）、branch 10/10=100%、toggle 3947/3947=100%；
  当前全量对应 review state = complete，与
  [LoadPipe-stage-evidence.md](reviews/LoadPipe-stage-evidence.md) 一致。
- 覆盖命中不代表设计正确，也不替代独立 expected 与逐 UID 完成义务；未确认的
  requirement 仍保留在自动摘要的 Scope and evidence gaps 中。

## 设施状态与下一步

- 设施与构建正常：11 个 selftest 全部 PASS（含负对照），32 个真实 native DUT 节点
  使用同一构建执行；用例、原始日志与回执保留在结果目录，入口见生成区的
  Run provenance and original artifacts。
- 下一步需由设计/接口负责人提供独立合同（权限/coh 编码、s2_kill valid/cancel 与
  副作用、s1_kill 同拍 bank 读、缺失响应 valid/ready 端口、delayed ECC 合法域、
  复位合同、非 spec grant_bits 默认值等），随后按静态审阅的下一实验补充最小合法
  定向对照并采集波形；在此之前本交付维持 INCOMPLETE，不宣称硬件验收通过。
      
<!-- toffee-ut-summary:start -->

## ToffeeUT result

**Delivery status: INCOMPLETE**

- Run: [results/20261225T121749Z-becb17e8](../results/20261225T121749Z-becb17e8)
- Full selection: true; requested seed: 39705
- Full machine evidence: [delivery-summary.json](delivery-summary.json)

Counts are exact pytest nodeids. Non-selftest means functional-candidate selection, not proof of implementation or checking. Exit code 0 and coverage hits are not hardware PASS.

| Case population | Total | Raw outcomes |
|---|---:|---|
| all | 32 | PASS: 32 |
| functional | 21 | PASS: 21 |
| selftest | 11 | PASS: 11 |

### Scope and evidence gaps

- Unconfirmed requirements: LP-REQ-001, LP-REQ-002, LP-REQ-003, LP-REQ-004, LP-REQ-005, LP-REQ-006, LP-REQ-007, LP-REQ-008, LP-REQ-009, LP-REQ-010
- Scope exclusions: LP-SC-KILL-S2, LP-SC-RESET, static:S-PERM-MISS, static:S-S2KILL-MISS, static:S-S1KILL-BANKREAD, static:S-REQ-READY-CROP, static:S-DATAEVICT-KILL, static:S-SPEC-GRANT-ALIGN, static:S-RESET-PAYLOAD, static:S-CONFLICT-UNGATED, static:S-MISS-ID-GRANT
- Static candidates: id: S-PERM-MISS; source: LoadPipe/LoadPipe.sv; status: unconfirmed, id: S-S2KILL-MISS; source: LoadPipe/LoadPipe.sv; status: unconfirmed, id: S-S1KILL-BANKREAD; source: LoadPipe/LoadPipe.sv; status: unconfirmed, id: S-REQ-READY-CROP; source: LoadPipe/LoadPipe.sv; status: unconfirmed, id: S-DATAEVICT-KILL; source: LoadPipe/LoadPipe.sv; status: unconfirmed, id: S-SPEC-GRANT-ALIGN; source: LoadPipe/LoadPipe.sv; status: out-of-domain, id: S-RESET-PAYLOAD; source: LoadPipe/LoadPipe.sv; status: unconfirmed, id: S-CONFLICT-UNGATED; source: LoadPipe/LoadPipe.sv; status: unconfirmed, id: S-MISS-ID-GRANT; source: LoadPipe/LoadPipe.sv; status: unconfirmed, id: S-VADDRSET-SOURCE; source: LoadPipe/LoadPipe.sv; status: ruled-out

Functional coverage target met: true. Native coverage required: true; review state: complete.

| Native metric | Collection | Hit / found | Zero points | Raw | Effective | Justified | Optional gaps | Target |
|---|---|---:|---:|---:|---:|---:|---:|---|
| line | collected | 131 / 133 | 2 | 98.50% | 100.00% | 2 | 0 | 99% (met) |
| branch | collected | 10 / 10 | 0 | 100.00% | 100.00% | 0 | 0 | 99% (met) |
| toggle | collected | 3947 / 3947 | 0 | 100.00% | 100.00% | 0 | 0 | 90% (met) |

Coverage artifacts: [/home/piyan/XS/workspace/output/task-000005/workspace/ut&#95;project/results/20261225T121749Z-becb17e8/functional-coverage.json](../results/20261225T121749Z-becb17e8/functional-coverage.json); [/home/piyan/XS/workspace/output/task-000005/workspace/ut&#95;project/results/20261225T121749Z-becb17e8/coverage.html](../results/20261225T121749Z-becb17e8/coverage.html); [/home/piyan/XS/workspace/output/task-000005/workspace/ut&#95;project/results/20261225T121749Z-becb17e8/native/a8cc573827b98f513839f2fa340a1113e6b4a078f7d7713bd4561ef6e2e0e006/coverage.dat](../results/20261225T121749Z-becb17e8/native/a8cc573827b98f513839f2fa340a1113e6b4a078f7d7713bd4561ef6e2e0e006/coverage.dat)

### Scenario-to-case traceability

Each row is a planned contract. Matches are non-selftest cases with a tagged, passed/failed call phase, not proof of native execution or field checking. Raw outcomes are not requirement verdicts; rows can share nodeids.

Maintained contracts: [design](spec/design/LoadPipe.md); [verification](spec/verification/LoadPipe.md); [manual reviews](reviews).

| Scenario | Requirement / basis | Source | Scope / reason | Call-phase cases | Raw outcomes |
|---|---|---|---|---|---|
| LP-SC-ADDR-BOUNDARY | LP-REQ-002 / inferred | [LoadPipe/design&#95;&#95;functional-points-load-pipe.md&#35;LP-FP-002; LoadPipe/LoadPipe.sv&#35;L205-L217,L529-L536,L775-L776,L780-L810,L846-L850](../../LoadPipe/design__functional-points-load-pipe.md#LP-FP-002%3B%20LoadPipe%2FLoadPipe.sv%23L205-L217%2CL529-L536%2CL775-L776%2CL780-L810%2CL846-L850) | active | [C6](#case-6), [C26](#case-26) | PASS: 2 |
| LP-SC-ADDR-MAP | LP-REQ-002 / inferred | [LoadPipe/design&#95;&#95;functional-points-load-pipe.md&#35;LP-FP-002; LoadPipe/LoadPipe.sv&#35;L205-L217,L529-L536,L775-L776,L780-L810,L846-L850](../../LoadPipe/design__functional-points-load-pipe.md#LP-FP-002%3B%20LoadPipe%2FLoadPipe.sv%23L205-L217%2CL529-L536%2CL775-L776%2CL780-L810%2CL846-L850) | active | [C7](#case-7), [C27](#case-27) | PASS: 2 |
| LP-SC-CONFLICT | LP-REQ-006 / inferred | [LoadPipe/design&#95;&#95;functional-points-load-pipe.md&#35;LP-FP-006; LoadPipe/LoadPipe.sv&#35;L758-L759](../../LoadPipe/design__functional-points-load-pipe.md#LP-FP-006%3B%20LoadPipe%2FLoadPipe.sv%23L758-L759) | active | [C8](#case-8) | PASS: 1 |
| LP-SC-HIT-MISS | LP-REQ-003 / inferred | [LoadPipe/design&#95;&#95;functional-points-load-pipe.md&#35;LP-FP-003; LoadPipe/LoadPipe.sv&#35;L219-L250,L305-L346,L733-L745,L803-L813](../../LoadPipe/design__functional-points-load-pipe.md#LP-FP-003%3B%20LoadPipe%2FLoadPipe.sv%23L219-L250%2CL305-L346%2CL733-L745%2CL803-L813) | active | [C9](#case-9), [C28](#case-28) | PASS: 2 |
| LP-SC-HIT-WAY | LP-REQ-003 / inferred | [LoadPipe/design&#95;&#95;functional-points-load-pipe.md&#35;LP-FP-003; LoadPipe/LoadPipe.sv&#35;L219-L250,L305-L346,L733-L745,L803-L813](../../LoadPipe/design__functional-points-load-pipe.md#LP-FP-003%3B%20LoadPipe%2FLoadPipe.sv%23L219-L250%2CL305-L346%2CL733-L745%2CL803-L813) | active | [C10](#case-10), [C29](#case-29) | PASS: 2 |
| LP-SC-KILL-S1 | LP-REQ-005 / inferred | [LoadPipe/design&#95;&#95;functional-points-load-pipe.md&#35;LP-FP-005; LoadPipe/LoadPipe.sv&#35;L333-L334,L398-L400,L773-L774,L803-L813](../../LoadPipe/design__functional-points-load-pipe.md#LP-FP-005%3B%20LoadPipe%2FLoadPipe.sv%23L333-L334%2CL398-L400%2CL773-L774%2CL803-L813) | active | [C11](#case-11) | PASS: 1 |
| LP-SC-KILL-S2 | LP-REQ-010 / open | [LoadPipe/design&#95;&#95;functional-points-load-pipe.md&#35;LP-FP-005; LoadPipe/LoadPipe.sv&#35;L333-L334,L584,L760-L762,L767-L770,L855-L858,L861,L871-L872](../../LoadPipe/design__functional-points-load-pipe.md#LP-FP-005%3B%20LoadPipe%2FLoadPipe.sv%23L333-L334%2CL584%2CL760-L762%2CL767-L770%2CL855-L858%2CL861%2CL871-L872) | deferred / LP-REQ-010/OBS-008 取消语义 open：s2&#95;kill 下 miss&#95;req.valid 与 bits&#95;cancel 关系、handled/mq&#95;nack/mtrack/evict/S3 写副作用无独立合同；需设计/接口负责人确认，当前不运行也不声称验证。 | No matching call-phase candidates recorded | — |
| LP-SC-MASK-LOAD128 | LP-REQ-007 / inferred | [LoadPipe/design&#95;&#95;functional-points-load-pipe.md&#35;LP-FP-007; LoadPipe/LoadPipe.sv&#35;L205-L217,L403-L413,L505-L514,L803-L813](../../LoadPipe/design__functional-points-load-pipe.md#LP-FP-007%3B%20LoadPipe%2FLoadPipe.sv%23L205-L217%2CL403-L413%2CL505-L514%2CL803-L813) | active | [C12](#case-12) | PASS: 1 |
| LP-SC-MASK-NORMAL | LP-REQ-007 / inferred | [LoadPipe/design&#95;&#95;functional-points-load-pipe.md&#35;LP-FP-007; LoadPipe/LoadPipe.sv&#35;L205-L217,L403-L413,L505-L514,L803-L813](../../LoadPipe/design__functional-points-load-pipe.md#LP-FP-007%3B%20LoadPipe%2FLoadPipe.sv%23L205-L217%2CL403-L413%2CL505-L514%2CL803-L813) | active | [C13](#case-13), [C30](#case-30) | PASS: 2 |
| LP-SC-MASK-PREFETCH | LP-REQ-007 / inferred | [LoadPipe/design&#95;&#95;functional-points-load-pipe.md&#35;LP-FP-007; LoadPipe/LoadPipe.sv&#35;L205-L217,L403-L413,L505-L514,L803-L813](../../LoadPipe/design__functional-points-load-pipe.md#LP-FP-007%3B%20LoadPipe%2FLoadPipe.sv%23L205-L217%2CL403-L413%2CL505-L514%2CL803-L813) | active | [C14](#case-14) | PASS: 1 |
| LP-SC-MISS-BLOCK | LP-REQ-004 / inferred | [LoadPipe/design&#95;&#95;functional-points-load-pipe.md&#35;LP-FP-004; LoadPipe/LoadPipe.sv&#35;L335-L337,L488-L494,L743-L748,L760-L762,L840-L860](../../LoadPipe/design__functional-points-load-pipe.md#LP-FP-004%3B%20LoadPipe%2FLoadPipe.sv%23L335-L337%2CL488-L494%2CL743-L748%2CL760-L762%2CL840-L860) | active | [C15](#case-15) | PASS: 1 |
| LP-SC-MISS-NORMAL | LP-REQ-004 / inferred | [LoadPipe/design&#95;&#95;functional-points-load-pipe.md&#35;LP-FP-004; LoadPipe/LoadPipe.sv&#35;L335-L337,L488-L494,L743-L748,L760-L762,L840-L860](../../LoadPipe/design__functional-points-load-pipe.md#LP-FP-004%3B%20LoadPipe%2FLoadPipe.sv%23L335-L337%2CL488-L494%2CL743-L748%2CL760-L762%2CL840-L860) | active | [C16](#case-16), [C31](#case-31) | PASS: 2 |
| LP-SC-PIPE-SINGLE | LP-REQ-001 / inferred | [LoadPipe/design&#95;&#95;functional-points-load-pipe.md&#35;LP-FP-001; LoadPipe/LoadPipe.sv&#35;L46-L193,L204,L391-L402,L733,L779-L803; LoadPipe/LoadPipe.scala&#35;L103-L198,L559-L571](../../LoadPipe/design__functional-points-load-pipe.md#LP-FP-001%3B%20LoadPipe%2FLoadPipe.sv%23L46-L193%2CL204%2CL391-L402%2CL733%2CL779-L803%3B%20LoadPipe%2FLoadPipe.scala%23L103-L198%2CL559-L571) | active | [C17](#case-17) | PASS: 1 |
| LP-SC-PIPE-STREAM | LP-REQ-001 / inferred | [LoadPipe/design&#95;&#95;functional-points-load-pipe.md&#35;LP-FP-001; LoadPipe/LoadPipe.sv&#35;L46-L193,L204,L391-L402,L733,L779-L803; LoadPipe/LoadPipe.scala&#35;L103-L198,L559-L571](../../LoadPipe/design__functional-points-load-pipe.md#LP-FP-001%3B%20LoadPipe%2FLoadPipe.sv%23L46-L193%2CL204%2CL391-L402%2CL733%2CL779-L803%3B%20LoadPipe%2FLoadPipe.scala%23L103-L198%2CL559-L571) | active | [C18](#case-18), [C32](#case-32) | PASS: 2 |
| LP-SC-RESET | LP-REQ-009 / open | [pending-owner-confirmation](../../pending-owner-confirmation) | deferred / LP-REQ-009/OBS-009 复位合同 open：生效沿/极性、在途取消、输出默认值和释放后首笔窗口未定义，生成 RTL 仅清 valid 链；需设计/接口负责人确认，当前不运行也不声称验证。 | No matching call-phase candidates recorded | — |
| LP-SC-SPEC-QUERY | LP-REQ-008 / inferred | [LoadPipe/design&#95;&#95;functional-points-load-pipe.md&#35;LP-FP-008; LoadPipe/LoadPipe.sv&#35;L251-L304,L773-L778,L851,L855-L858](../../LoadPipe/design__functional-points-load-pipe.md#LP-FP-008%3B%20LoadPipe%2FLoadPipe.sv%23L251-L304%2CL773-L778%2CL851%2CL855-L858) | active | [C19](#case-19) | PASS: 1 |

### Bug / issue records

Failed case count: 0. Current-run issue record count: 0. Independent root-cause count: not established. Each current failure needs its own CASE report.

### Detailed cases

Look up the exact nodeid in [cases.json](../results/20261225T121749Z-becb17e8/cases.json) for full phase fields, capture text and truncation counts. Scenario tags refer to the planned contracts above. Implementation status, accepted stimulus, actual comparisons and per-UID completion are not established by this run receipt. Captured messages are not parsed into comparisons, completion or effective seed evidence. Waveform links do not prove analysis or continued file availability.

<a id="case-1"></a>

<details><summary>C1 · PASS · tests/test&#95;api&#95;selftest.py::test&#95;launch&#95;acceptance&#95;and&#95;completion&#95;are&#95;distinct</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 39705; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadPipe; source: /home/piyan/XS/workspace/output/task-000005/workspace/ut&#95;project/dut/LoadPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: a8cc573827b98f513839f2fa340a1113e6b4a078f7d7713bd4561ef6e2e0e006

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02045106398873031 | not recorded |
| call | passed | 0.004825674928724766 | not recorded |
| teardown | passed | 0.024767766939476132 | not recorded |

</details>

<a id="case-2"></a>

<details><summary>C2 · PASS · tests/test&#95;api&#95;selftest.py::test&#95;minimal&#95;legal&#95;api&#95;lifecycle&#95;and&#95;independent&#95;expected</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 39705; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadPipe; source: /home/piyan/XS/workspace/output/task-000005/workspace/ut&#95;project/dut/LoadPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: a8cc573827b98f513839f2fa340a1113e6b4a078f7d7713bd4561ef6e2e0e006

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.020419273991137743 | not recorded |
| call | passed | 0.005210695788264275 | not recorded |
| teardown | passed | 0.024917672155424953 | not recorded |

</details>

<a id="case-3"></a>

<details><summary>C3 · PASS · tests/test&#95;api&#95;selftest.py::test&#95;ready&#95;pattern&#95;holds&#95;request&#95;until&#95;acceptance</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 39705; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadPipe; source: /home/piyan/XS/workspace/output/task-000005/workspace/ut&#95;project/dut/LoadPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: a8cc573827b98f513839f2fa340a1113e6b4a078f7d7713bd4561ef6e2e0e006

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.019614356104284525 | not recorded |
| call | passed | 0.005019268020987511 | not recorded |
| teardown | passed | 0.024690340971574187 | not recorded |

</details>

<a id="case-4"></a>

<details><summary>C4 · PASS · tests/test&#95;api&#95;selftest.py::test&#95;transaction&#95;api&#95;blocks&#95;raw&#95;dut&#95;and&#95;multi&#95;step</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 39705; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadPipe; source: /home/piyan/XS/workspace/output/task-000005/workspace/ut&#95;project/dut/LoadPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: a8cc573827b98f513839f2fa340a1113e6b4a078f7d7713bd4561ef6e2e0e006

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.020154688972979784 | not recorded |
| call | passed | 0.0014724379871040583 | not recorded |
| teardown | passed | 0.025103577878326178 | not recorded |

</details>

<a id="case-5"></a>

<details><summary>C5 · PASS · tests/test&#95;api&#95;selftest.py::test&#95;transaction&#95;schema&#95;rejects&#95;unknown&#95;and&#95;missing&#95;fields</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 39705; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadPipe; source: /home/piyan/XS/workspace/output/task-000005/workspace/ut&#95;project/dut/LoadPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: a8cc573827b98f513839f2fa340a1113e6b4a078f7d7713bd4561ef6e2e0e006

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03418861096724868 | not recorded |
| call | passed | 0.0007087469566613436 | not recorded |
| teardown | passed | 0.024868350010365248 | not recorded |

</details>

<a id="case-6"></a>

<details><summary>C6 · PASS · tests/test&#95;basic&#95;api.py::test&#95;addr&#95;boundary&#95;set&#95;hash&#95;and&#95;duplicate&#95;addresses</summary>

- selftest: false; roles: api; scenario tags: LP-SC-ADDR-BOUNDARY
- declared_native_seed: 39705; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadPipe; source: /home/piyan/XS/workspace/output/task-000005/workspace/ut&#95;project/dut/LoadPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: a8cc573827b98f513839f2fa340a1113e6b4a078f7d7713bd4561ef6e2e0e006

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.019753598142415285 | not recorded |
| call | passed | 0.03659071400761604 | not recorded |
| teardown | passed | 0.03042664285749197 | not recorded |

</details>

<a id="case-7"></a>

<details><summary>C7 · PASS · tests/test&#95;basic&#95;api.py::test&#95;addr&#95;map&#95;miss&#95;fields&#95;match&#95;independent&#95;address&#95;model</summary>

- selftest: false; roles: api; scenario tags: LP-SC-ADDR-MAP
- declared_native_seed: 39705; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadPipe; source: /home/piyan/XS/workspace/output/task-000005/workspace/ut&#95;project/dut/LoadPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: a8cc573827b98f513839f2fa340a1113e6b4a078f7d7713bd4561ef6e2e0e006

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.020439350977540016 | not recorded |
| call | passed | 0.0051777660846710205 | not recorded |
| teardown | passed | 0.027387344045564532 | not recorded |

</details>

<a id="case-8"></a>

<details><summary>C8 · PASS · tests/test&#95;basic&#95;api.py::test&#95;conflict&#95;same&#95;cycle&#95;passthrough&#95;combinations</summary>

- selftest: false; roles: api; scenario tags: LP-SC-CONFLICT
- declared_native_seed: 39705; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadPipe; source: /home/piyan/XS/workspace/output/task-000005/workspace/ut&#95;project/dut/LoadPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: a8cc573827b98f513839f2fa340a1113e6b4a078f7d7713bd4561ef6e2e0e006

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.020034593995660543 | not recorded |
| call | passed | 0.015475965104997158 | not recorded |
| teardown | passed | 0.0275092339143157 | not recorded |

</details>

<a id="case-9"></a>

<details><summary>C9 · PASS · tests/test&#95;basic&#95;api.py::test&#95;hit&#95;miss&#95;no&#95;match&#95;and&#95;zero&#95;coh</summary>

- selftest: false; roles: api; scenario tags: LP-SC-HIT-MISS
- declared_native_seed: 39705; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadPipe; source: /home/piyan/XS/workspace/output/task-000005/workspace/ut&#95;project/dut/LoadPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: a8cc573827b98f513839f2fa340a1113e6b4a078f7d7713bd4561ef6e2e0e006

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023655812023207545 | not recorded |
| call | passed | 0.010698558064177632 | not recorded |
| teardown | passed | 0.03339758003130555 | not recorded |

</details>

<a id="case-10"></a>

<details><summary>C10 · PASS · tests/test&#95;basic&#95;api.py::test&#95;hit&#95;way&#95;one&#95;hot&#95;and&#95;data&#95;patterns</summary>

- selftest: false; roles: api; scenario tags: LP-SC-HIT-WAY
- declared_native_seed: 39705; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadPipe; source: /home/piyan/XS/workspace/output/task-000005/workspace/ut&#95;project/dut/LoadPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: a8cc573827b98f513839f2fa340a1113e6b4a078f7d7713bd4561ef6e2e0e006

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02405144297517836 | not recorded |
| call | passed | 0.01826308388262987 | not recorded |
| teardown | passed | 0.03235752694308758 | not recorded |

</details>

<a id="case-11"></a>

<details><summary>C11 · PASS · tests/test&#95;basic&#95;api.py::test&#95;kill&#95;s1&#95;suppresses&#95;s2&#95;and&#95;next&#95;request&#95;completes</summary>

- selftest: false; roles: api; scenario tags: LP-SC-KILL-S1
- declared_native_seed: 39705; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadPipe; source: /home/piyan/XS/workspace/output/task-000005/workspace/ut&#95;project/dut/LoadPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: a8cc573827b98f513839f2fa340a1113e6b4a078f7d7713bd4561ef6e2e0e006

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.020532998954877257 | not recorded |
| call | passed | 0.020762211875990033 | not recorded |
| teardown | passed | 0.02714639902114868 | not recorded |

</details>

<a id="case-12"></a>

<details><summary>C12 · PASS · tests/test&#95;basic&#95;api.py::test&#95;mask&#95;load128&#95;contiguous&#95;banks&#95;and&#95;control</summary>

- selftest: false; roles: api; scenario tags: LP-SC-MASK-LOAD128
- declared_native_seed: 39705; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadPipe; source: /home/piyan/XS/workspace/output/task-000005/workspace/ut&#95;project/dut/LoadPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: a8cc573827b98f513839f2fa340a1113e6b4a078f7d7713bd4561ef6e2e0e006

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.020158617990091443 | not recorded |
| call | passed | 0.01808645506389439 | not recorded |
| teardown | passed | 0.026940623996779323 | not recorded |

</details>

<a id="case-13"></a>

<details><summary>C13 · PASS · tests/test&#95;basic&#95;api.py::test&#95;mask&#95;normal&#95;pair&#95;or&#95;shift&#95;and&#95;lqidx</summary>

- selftest: false; roles: api; scenario tags: LP-SC-MASK-NORMAL
- declared_native_seed: 39705; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadPipe; source: /home/piyan/XS/workspace/output/task-000005/workspace/ut&#95;project/dut/LoadPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: a8cc573827b98f513839f2fa340a1113e6b4a078f7d7713bd4561ef6e2e0e006

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.019914750009775162 | not recorded |
| call | passed | 0.05215041106566787 | not recorded |
| teardown | passed | 0.367861851118505 | not recorded |

</details>

<a id="case-14"></a>

<details><summary>C14 · PASS · tests/test&#95;basic&#95;api.py::test&#95;mask&#95;prefetch&#95;excludes&#95;bank&#95;read&#95;with&#95;control</summary>

- selftest: false; roles: api; scenario tags: LP-SC-MASK-PREFETCH
- declared_native_seed: 39705; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadPipe; source: /home/piyan/XS/workspace/output/task-000005/workspace/ut&#95;project/dut/LoadPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: a8cc573827b98f513839f2fa340a1113e6b4a078f7d7713bd4561ef6e2e0e006

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.020318648079410195 | not recorded |
| call | passed | 0.011244748020544648 | not recorded |
| teardown | passed | 0.026995372958481312 | not recorded |

</details>

<a id="case-15"></a>

<details><summary>C15 · PASS · tests/test&#95;basic&#95;api.py::test&#95;miss&#95;block&#95;control&#95;combinations</summary>

- selftest: false; roles: api; scenario tags: LP-SC-MISS-BLOCK
- declared_native_seed: 39705; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadPipe; source: /home/piyan/XS/workspace/output/task-000005/workspace/ut&#95;project/dut/LoadPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: a8cc573827b98f513839f2fa340a1113e6b4a078f7d7713bd4561ef6e2e0e006

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024057442788034678 | not recorded |
| call | passed | 0.02873822092078626 | not recorded |
| teardown | passed | 0.027771812863647938 | not recorded |

</details>

<a id="case-16"></a>

<details><summary>C16 · PASS · tests/test&#95;basic&#95;api.py::test&#95;miss&#95;normal&#95;fields&#95;and&#95;handled&#95;ack</summary>

- selftest: false; roles: api; scenario tags: LP-SC-MISS-NORMAL
- declared_native_seed: 39705; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadPipe; source: /home/piyan/XS/workspace/output/task-000005/workspace/ut&#95;project/dut/LoadPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: a8cc573827b98f513839f2fa340a1113e6b4a078f7d7713bd4561ef6e2e0e006

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023848205106332898 | not recorded |
| call | passed | 0.006591032026335597 | not recorded |
| teardown | passed | 0.032407013000920415 | not recorded |

</details>

<a id="case-17"></a>

<details><summary>C17 · PASS · tests/test&#95;basic&#95;api.py::test&#95;pipe&#95;single&#95;first&#95;response&#95;and&#95;settlement</summary>

- selftest: false; roles: api; scenario tags: LP-SC-PIPE-SINGLE
- declared_native_seed: 39705; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadPipe; source: /home/piyan/XS/workspace/output/task-000005/workspace/ut&#95;project/dut/LoadPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: a8cc573827b98f513839f2fa340a1113e6b4a078f7d7713bd4561ef6e2e0e006

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.019962675869464874 | not recorded |
| call | passed | 0.0051602949388325214 | not recorded |
| teardown | passed | 0.02763900998979807 | not recorded |

</details>

<a id="case-18"></a>

<details><summary>C18 · PASS · tests/test&#95;basic&#95;api.py::test&#95;pipe&#95;stream&#95;ready&#95;gating&#95;gap&#95;and&#95;back&#95;to&#95;back</summary>

- selftest: false; roles: api; scenario tags: LP-SC-PIPE-STREAM
- declared_native_seed: 39705; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadPipe; source: /home/piyan/XS/workspace/output/task-000005/workspace/ut&#95;project/dut/LoadPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: a8cc573827b98f513839f2fa340a1113e6b4a078f7d7713bd4561ef6e2e0e006

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.020650423131883144 | not recorded |
| call | passed | 0.020069658989086747 | not recorded |
| teardown | passed | 0.02733583003282547 | not recorded |

</details>

<a id="case-19"></a>

<details><summary>C19 · PASS · tests/test&#95;basic&#95;api.py::test&#95;spec&#95;query&#95;conditions&#95;and&#95;grant&#95;qualified&#95;is&#95;spec&#95;miss</summary>

- selftest: false; roles: api; scenario tags: LP-SC-SPEC-QUERY
- declared_native_seed: 39705; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadPipe; source: /home/piyan/XS/workspace/output/task-000005/workspace/ut&#95;project/dut/LoadPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: a8cc573827b98f513839f2fa340a1113e6b4a078f7d7713bd4561ef6e2e0e006

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.020100886933505535 | not recorded |
| call | passed | 0.02132803900167346 | not recorded |
| teardown | passed | 0.027126970933750272 | not recorded |

</details>

<a id="case-20"></a>

<details><summary>C20 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;bundle&#95;mapping&#95;and&#95;ownership&#95;controls</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 39705; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadPipe; source: /home/piyan/XS/workspace/output/task-000005/workspace/ut&#95;project/dut/LoadPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: a8cc573827b98f513839f2fa340a1113e6b4a078f7d7713bd4561ef6e2e0e006

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.019826621981337667 | not recorded |
| call | passed | 0.0005712739657610655 | not recorded |
| teardown | passed | 0.03675974300131202 | not recorded |

</details>

<a id="case-21"></a>

<details><summary>C21 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;legal&#95;back&#95;to&#95;back&#95;stream&#95;environment</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 39705; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadPipe; source: /home/piyan/XS/workspace/output/task-000005/workspace/ut&#95;project/dut/LoadPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: a8cc573827b98f513839f2fa340a1113e6b4a078f7d7713bd4561ef6e2e0e006

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.029378563165664673 | not recorded |
| call | passed | 0.007825246080756187 | not recorded |
| teardown | passed | 0.036262223962694407 | not recorded |

</details>

<a id="case-22"></a>

<details><summary>C22 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;legal&#95;hit&#95;environment&#95;chain</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 39705; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadPipe; source: /home/piyan/XS/workspace/output/task-000005/workspace/ut&#95;project/dut/LoadPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: a8cc573827b98f513839f2fa340a1113e6b4a078f7d7713bd4561ef6e2e0e006

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027605131966993213 | not recorded |
| call | passed | 0.006247116019949317 | not recorded |
| teardown | passed | 0.03361891186796129 | not recorded |

</details>

<a id="case-23"></a>

<details><summary>C23 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;legal&#95;miss&#95;environment&#95;chain</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 39705; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadPipe; source: /home/piyan/XS/workspace/output/task-000005/workspace/ut&#95;project/dut/LoadPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: a8cc573827b98f513839f2fa340a1113e6b4a078f7d7713bd4561ef6e2e0e006

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02673412999138236 | not recorded |
| call | passed | 0.006343824090436101 | not recorded |
| teardown | passed | 0.032202235190197825 | not recorded |

</details>

<a id="case-24"></a>

<details><summary>C24 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;negative&#95;single&#95;field&#95;mismatch&#95;is&#95;caught</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 39705; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadPipe; source: /home/piyan/XS/workspace/output/task-000005/workspace/ut&#95;project/dut/LoadPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: a8cc573827b98f513839f2fa340a1113e6b4a078f7d7713bd4561ef6e2e0e006

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027587917167693377 | not recorded |
| call | passed | 0.006704885978251696 | not recorded |
| teardown | passed | 0.0360190758947283 | not recorded |

</details>

<a id="case-25"></a>

<details><summary>C25 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;negative&#95;zero&#95;accept&#95;completion&#95;is&#95;rejected</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 39705; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadPipe; source: /home/piyan/XS/workspace/output/task-000005/workspace/ut&#95;project/dut/LoadPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: a8cc573827b98f513839f2fa340a1113e6b4a078f7d7713bd4561ef6e2e0e006

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.030453807907178998 | not recorded |
| call | passed | 0.0043782200664281845 | not recorded |
| teardown | passed | 0.03371653403155506 | not recorded |

</details>

<a id="case-26"></a>

<details><summary>C26 · PASS · tests/test&#95;random.py::test&#95;random&#95;addr&#95;boundary&#95;hash&#95;combinations</summary>

- selftest: false; roles: random; scenario tags: LP-SC-ADDR-BOUNDARY
- declared_native_seed: 39705; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadPipe; source: /home/piyan/XS/workspace/output/task-000005/workspace/ut&#95;project/dut/LoadPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: a8cc573827b98f513839f2fa340a1113e6b4a078f7d7713bd4561ef6e2e0e006

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02453972608782351 | not recorded |
| call | passed | 0.051114996895194054 | not recorded |
| teardown | passed | 0.03396477201022208 | not recorded |

</details>

<a id="case-27"></a>

<details><summary>C27 · PASS · tests/test&#95;random.py::test&#95;random&#95;addr&#95;map&#95;independent&#95;model</summary>

- selftest: false; roles: random; scenario tags: LP-SC-ADDR-MAP
- declared_native_seed: 39705; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadPipe; source: /home/piyan/XS/workspace/output/task-000005/workspace/ut&#95;project/dut/LoadPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: a8cc573827b98f513839f2fa340a1113e6b4a078f7d7713bd4561ef6e2e0e006

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0346023531164974 | not recorded |
| call | passed | 0.06445165607146919 | not recorded |
| teardown | passed | 0.0422082410659641 | not recorded |

</details>

<a id="case-28"></a>

<details><summary>C28 · PASS · tests/test&#95;random.py::test&#95;random&#95;hit&#95;miss&#95;nonmatching&#95;tags</summary>

- selftest: false; roles: random; scenario tags: LP-SC-HIT-MISS
- declared_native_seed: 39705; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadPipe; source: /home/piyan/XS/workspace/output/task-000005/workspace/ut&#95;project/dut/LoadPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: a8cc573827b98f513839f2fa340a1113e6b4a078f7d7713bd4561ef6e2e0e006

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.024627461098134518 | not recorded |
| call | passed | 0.041693240869790316 | not recorded |
| teardown | passed | 0.030666806967929006 | not recorded |

</details>

<a id="case-29"></a>

<details><summary>C29 · PASS · tests/test&#95;random.py::test&#95;random&#95;hit&#95;way&#95;data&#95;patterns</summary>

- selftest: false; roles: random; scenario tags: LP-SC-HIT-WAY
- declared_native_seed: 39705; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadPipe; source: /home/piyan/XS/workspace/output/task-000005/workspace/ut&#95;project/dut/LoadPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: a8cc573827b98f513839f2fa340a1113e6b4a078f7d7713bd4561ef6e2e0e006

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.025084411026909947 | not recorded |
| call | passed | 0.06358295492827892 | not recorded |
| teardown | passed | 0.03461043513379991 | not recorded |

</details>

<a id="case-30"></a>

<details><summary>C30 · PASS · tests/test&#95;random.py::test&#95;random&#95;mask&#95;normal&#95;pair&#95;or&#95;shift</summary>

- selftest: false; roles: random; scenario tags: LP-SC-MASK-NORMAL
- declared_native_seed: 39705; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadPipe; source: /home/piyan/XS/workspace/output/task-000005/workspace/ut&#95;project/dut/LoadPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: a8cc573827b98f513839f2fa340a1113e6b4a078f7d7713bd4561ef6e2e0e006

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02034605504013598 | not recorded |
| call | passed | 0.06551906582899392 | not recorded |
| teardown | passed | 0.38601708807982504 | not recorded |

</details>

<a id="case-31"></a>

<details><summary>C31 · PASS · tests/test&#95;random.py::test&#95;random&#95;miss&#95;normal&#95;fields</summary>

- selftest: false; roles: random; scenario tags: LP-SC-MISS-NORMAL
- declared_native_seed: 39705; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadPipe; source: /home/piyan/XS/workspace/output/task-000005/workspace/ut&#95;project/dut/LoadPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: a8cc573827b98f513839f2fa340a1113e6b4a078f7d7713bd4561ef6e2e0e006

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023886852897703648 | not recorded |
| call | passed | 0.04658019612543285 | not recorded |
| teardown | passed | 0.02864492405205965 | not recorded |

</details>

<a id="case-32"></a>

<details><summary>C32 · PASS · tests/test&#95;random.py::test&#95;random&#95;pipe&#95;stream&#95;ready&#95;gap&#95;history</summary>

- selftest: false; roles: random; scenario tags: LP-SC-PIPE-STREAM
- declared_native_seed: 39705; effective native seed: not proved by receipt.
- Native DUT: class: DUTLoadPipe; source: /home/piyan/XS/workspace/output/task-000005/workspace/ut&#95;project/dut/LoadPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: a8cc573827b98f513839f2fa340a1113e6b4a078f7d7713bd4561ef6e2e0e006

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027137520955875516 | not recorded |
| call | passed | 0.07219905895181 | not recorded |
| teardown | passed | 0.039351834915578365 | not recorded |

</details>

### Run provenance and original artifacts

- Recorded runtime: python: /home/piyan/.venvs/ucagent/bin/python; toffee&#95;module: /home/piyan/.venvs/ucagent/lib/python3.12/site-packages/toffee/&#95;&#95;init&#95;&#95;.py; toffee&#95;version: 2.4.1; xcomm&#95;version: 2.1.0
- Recorded selection: keyword: ; markers: ; targets: tests
- Recorded exit code: 0 (not a hardware verdict)
- Source-map identity: files: 49; sha256: 531bba326977ef6e56b038db7874d7f12f706441b90fe5c96977cf29f288a422
- Receipt signature: 1926df4043d7259c2afe2415558021206c97d01d569a4eb3954420ea48c40d76

The receipt and manifest retain source hashes and build identities. Equal requested or declared seeds do not establish identical native stimulus across versions.

- [results/20261225T121749Z-becb17e8/cases.json](../results/20261225T121749Z-becb17e8/cases.json)
- [results/20261225T121749Z-becb17e8/junit.xml](../results/20261225T121749Z-becb17e8/junit.xml)
- [results/20261225T121749Z-becb17e8/manifest.json](../results/20261225T121749Z-becb17e8/manifest.json)
- [results/20261225T121749Z-becb17e8/receipt.json](../results/20261225T121749Z-becb17e8/receipt.json)
- [results/20261225T121749Z-becb17e8/stderr.log](../results/20261225T121749Z-becb17e8/stderr.log)
- [results/20261225T121749Z-becb17e8/stdout.log](../results/20261225T121749Z-becb17e8/stdout.log)

<!-- toffee-ut-summary:end -->
