
# DeqModule 验证报告

## 当前结论

本轮针对 DeqModule 的 Toffee UT 验证在签名全量运行 `results/20261226T020406Z-d04013bb`（full_selection=true，requested seed=636817，build `1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230`）上完成：97 个 pytest 节点全部 PASS（74 个非 selftest 功能候选节点 + 23 个设施自检节点），0 FAIL / 0 UNCERTAIN。当前运行没有失败节点（含设施自检），因此未建立 `docs/bugs/open/` 下的 CASE 目录，也没有逐例 report.md 可链接。**交付状态为 INCOMPLETE**：`UTProject(action="inspect")` 返回 `document_mode=derive`、`documents={}`，启动时没有独立输入文档；21 条需求全部为 inferred/open（0 条 confirmed），9 个场景仍为 deferred，OBS-01..OBS-16 观察精度限制与 9 个 unconfirmed 静态候选未证明。功能覆盖与原生覆盖达标不等于硬件验收通过，也不能把当前 PASS 计为所有设计行为已证明。

## 实际验收范围与已知 gap

- 本轮实际执行的是当前登记的 `ut_project/tests` 全量选择（`targets=tests`，`full_selection=true`，requested seed=636817）；74 个带 `@pytest.mark.scenario` 的功能候选节点覆盖 40 个 active 场景，均驱动真实 native `DUTDeqModule` 并由 `env.finish()` 结清完成义务。23 个 selftest 覆盖环境、fixture、bundle、事务 API 与覆盖采集自检。
- 需求依据：21 条需求（R-RESET、R-CACHE、R-LANE1、R-SPLIT、R-BACKPRESSURE、R-WLINE、R-CREDIT、R-RDATAMOVE、R-UQREADY、R-VECINACTIVE、R-UNCACHE、R-NC、R-MMIO、R-MMIOBUSY、R-CBO、R-FORCEWRITE、R-WB、R-WB-HOLD、R-EXC、R-IDLE、R-DOMAIN）均未取得 confirmed 独立输入依据；其中 R-RESET、R-BACKPRESSURE、R-WB-HOLD、R-DOMAIN 为 open，其余为 inferred。
- 未执行场景（9 个 deferred）：S-RESET-INFLIGHT、S-BP-ASYMMETRIC-READY、S-WLINE-CROSS16-CBOZERO、S-CREDIT-WRAP-DOMAIN、S-VECINACTIVE-OVERLAP、S-UNCACHE-PAYLOAD-CHANGE、S-WB-HOLD-CBO-EXC、S-WB-HOLD-MMIO-CBO-CONFLICT、S-DOMAIN-UNCONFIRMED-BOUNDARIES。其共同原因是缺少独立接口合同，不能构造合法 expected；具体原因与承接方见 [verification spec](spec/verification/DeqModule.md)。
- 静态候选（[DeqModule-static-review.md](reviews/DeqModule-static-review.md)）：13 项中 9 项 unconfirmed（S-WB-HOLD-1、S-CBO-ZERO-X16-1、S-VECINACTIVE-ENTRY-1、S-CBO-WRITEZERO-STALL-1、S-UNCACHE-ID-TRUNC-1、S-LANE1-MASK-1、S-UQ-LANE1-ADDR-1、S-EXC-CONCURRENT-1、S-RESET-ENTRIES-1）、1 项 out-of-domain（S-UNCACHE-ERR-PORT-1，承接 UncacheBuffer/上层集成）、3 项 ruled-out（S-SBQ-READY-1、S-SBUF-VALID-READY-1、S-DEBUGINFO-MMIO-1）、0 项 rtl。在取得独立合同前，这些候选保持未确认，不升级为 rtl。
- 观察限制 OBS-01..OBS-16：credit、内部 FSM、队列占用等无直接端口，只能通过可观察输出与独立公式间接核对；Uncache denied/corrupt 无对应输入端口，属于 out-of-domain 边界。

## 覆盖状态

- 功能覆盖：**要求且已采集、已复核**。当前全量 `functional-coverage.json` 顶层 coverage=100.0、covered=true；7 个功能组 G-RESET/G-CACHE/G-CREDIT/G-UNCACHE/G-CBO/G-WB/G-IDLE 均 coverage=100、goal=100、goal_met=true、items_goal_met=true、has_illegal=false；G-CACHE cross `sbuf_occupancy_x_ready` 的 6 个 bin 全部命中；未删 bin、未降 goal、未扩大排除。功能覆盖目标达成，但不替代独立合同确认。
- 原生覆盖：**要求且已采集、已复核**（review state: complete，line_coverage 审阅 run 与当前全量一致）。line 125/127（raw 98.43%，effective 100.00%，2 个 justified 零点）；branch 20/22（raw 90.91%，effective 100.00%，2 个 justified 零点）；toggle 4575/4629（raw 98.83%，effective 99.93%，51 个 justified + 3 个 optional，阈值 90% 已 met）。58 个零点全部处置，gaps_total=0；零点依据见 [stage-evidence review](reviews/DeqModule-stage-evidence.md) 的 line_coverage 条目与 `line_coverage` 记录。原始计数与覆盖网页链接见下方生成区。
- 复核状态：groups、checkpoints、refine、random、static、static_validation、coverage_checks、comprehensive、line_coverage 审计均 ok；env_review 未启用（非本阶段必需）。

## 设施状态与历史原件

- 当前全量中 23 个设施自检节点全部 PASS，没有设施自检失败，无 assert False/pass 占位；`env.finish()` 结清完成义务。
- 历史定向运行 `results/20261226T015419Z-6cd33200` 有 2 个验证侧失败（CBO 非 zero 随机节点断言了未确认的 S-WB-HOLD-CBO-EXC 保持义务；deq 随机抽到 0 次 store 时 `require_offer=True` 触发 `ZeroAcceptError`），已在 `results/20261226T015502Z-0abf87ec` 修正并通过后并入当前全量；该历史失败运行保留为原件，不覆盖、不改写为 PASS。

## 下一步

1. 请需求/设计/接口负责人提供独立合同：复位取消终态与 entries 不复位、Sbuffer 非对称 ready 与 per-port valid 保持、CBO.zero 编码与 cross16 组合、writeBack/exceptionInfo 背压保持与异常清除、vecInactive 与 dataValid/addrValid/Uncache/CBO 互斥域、UncacheBuffer id 与错误字段、MemoryType 边界编码 011/110、lane1 mask/UQ 合法域、credit 回绕、并发 FSM 合法域。
2. 取得合同后为 9 个 deferred 场景与 9 个 unconfirmed 静态候选补充定向比较并重跑全量；必要时按既有配方重建。
3. 当前有证据支持的结论仅为：在当前推断合同下 74 个功能候选与 23 个设施自检节点 PASS，功能覆盖与原生覆盖达标；硬件验收与 RTL 根因确认尚未达成，保持 INCOMPLETE。

## 原件与链接

- 规格与审阅：[design spec](spec/design/DeqModule.md)、[verification spec](spec/verification/DeqModule.md)、[静态候选审查](reviews/DeqModule-static-review.md)、[阶段证据审阅](reviews/DeqModule-stage-evidence.md)。
- 当前全量证据：[cases.json](../results/20261226T020406Z-d04013bb/cases.json)、[manifest.json](../results/20261226T020406Z-d04013bb/manifest.json)、[receipt.json](../results/20261226T020406Z-d04013bb/receipt.json)、[delivery-summary.json](delivery-summary.json)。



<!-- toffee-ut-summary:start -->

## ToffeeUT result

**Delivery status: INCOMPLETE**

- Run: [results/20261226T020406Z-d04013bb](../results/20261226T020406Z-d04013bb)
- Full selection: true; requested seed: 636817
- Full machine evidence: [delivery-summary.json](delivery-summary.json)

Counts are exact pytest nodeids. Non-selftest means functional-candidate selection, not proof of implementation or checking. Exit code 0 and coverage hits are not hardware PASS.

| Case population | Total | Raw outcomes |
|---|---:|---|
| all | 97 | PASS: 97 |
| functional | 74 | PASS: 74 |
| selftest | 23 | PASS: 23 |

### Scope and evidence gaps

- Unconfirmed requirements: R-RESET, R-CACHE, R-LANE1, R-SPLIT, R-BACKPRESSURE, R-WLINE, R-CREDIT, R-RDATAMOVE, R-UQREADY, R-VECINACTIVE, R-UNCACHE, R-NC, R-MMIO, R-MMIOBUSY, R-CBO, R-FORCEWRITE, R-WB, R-WB-HOLD, R-EXC, R-IDLE, R-DOMAIN
- Scope exclusions: S-RESET-INFLIGHT, S-BP-ASYMMETRIC-READY, S-WLINE-CROSS16-CBOZERO, S-CREDIT-WRAP-DOMAIN, S-VECINACTIVE-OVERLAP, S-UNCACHE-PAYLOAD-CHANGE, S-WB-HOLD-CBO-EXC, S-WB-HOLD-MMIO-CBO-CONFLICT, S-DOMAIN-UNCONFIRMED-BOUNDARIES, static:S-WB-HOLD-1, static:S-CBO-ZERO-X16-1, static:S-VECINACTIVE-ENTRY-1, static:S-CBO-WRITEZERO-STALL-1, static:S-UNCACHE-ID-TRUNC-1, static:S-UNCACHE-ERR-PORT-1, static:S-LANE1-MASK-1, static:S-UQ-LANE1-ADDR-1, static:S-EXC-CONCURRENT-1, static:S-RESET-ENTRIES-1
- Static candidates: id: S-WB-HOLD-1; source: DeqModule/DeqModule.sv; status: unconfirmed, id: S-SBQ-READY-1; source: DeqModule/EnterSbufferQueue.sv; status: ruled-out, id: S-CBO-ZERO-X16-1; source: DeqModule/DeqModule.sv; status: unconfirmed, id: S-VECINACTIVE-ENTRY-1; source: DeqModule/DeqModule.sv; status: unconfirmed, id: S-CBO-WRITEZERO-STALL-1; source: DeqModule/DeqModule.sv; status: unconfirmed, id: S-UNCACHE-ID-TRUNC-1; source: DeqModule/DeqModule.sv; status: unconfirmed, id: S-UNCACHE-ERR-PORT-1; source: DeqModule/DeqModule.sv; status: out-of-domain, id: S-DEBUGINFO-MMIO-1; source: DeqModule/DeqModule.sv; status: ruled-out, id: S-LANE1-MASK-1; source: DeqModule/DeqModule.sv; status: unconfirmed, id: S-UQ-LANE1-ADDR-1; source: DeqModule/DeqModule.sv; status: unconfirmed, id: S-SBUF-VALID-READY-1; source: DeqModule/DeqModule.sv; status: ruled-out, id: S-EXC-CONCURRENT-1; source: DeqModule/DeqModule.sv; status: unconfirmed, id: S-RESET-ENTRIES-1; source: DeqModule/EnterSbufferQueue.sv; status: unconfirmed

Functional coverage target met: true. Native coverage required: true; review state: complete.

| Native metric | Collection | Hit / found | Zero points | Raw | Effective | Justified | Optional gaps | Target |
|---|---|---:|---:|---:|---:|---:|---:|---|
| line | collected | 125 / 127 | 2 | 98.43% | 100.00% | 2 | 0 | 99% (met) |
| branch | collected | 20 / 22 | 2 | 90.91% | 100.00% | 2 | 0 | 99% (met) |
| toggle | collected | 4575 / 4629 | 54 | 98.83% | 99.93% | 51 | 3 | 90% (met) |

Coverage artifacts: [/home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/results/20261226T020406Z-d04013bb/functional-coverage.json](../results/20261226T020406Z-d04013bb/functional-coverage.json); [/home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/results/20261226T020406Z-d04013bb/coverage.html](../results/20261226T020406Z-d04013bb/coverage.html); [/home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/results/20261226T020406Z-d04013bb/native/1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230/coverage.dat](../results/20261226T020406Z-d04013bb/native/1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230/coverage.dat)

### Scenario-to-case traceability

Each row is a planned contract. Matches are non-selftest cases with a tagged, passed/failed call phase, not proof of native execution or field checking. Raw outcomes are not requirement verdicts; rows can share nodeids.

Maintained contracts: [design](spec/design/DeqModule.md); [verification](spec/verification/DeqModule.md); [manual reviews](reviews).

| Scenario | Requirement / basis | Source | Scope / reason | Call-phase cases | Raw outcomes |
|---|---|---|---|---|---|
| S-BP-ASYMMETRIC-READY | R-BACKPRESSURE / open | [DeqModule/EnterSbufferQueue.sv&#35;L87-L201,L265-L296; DeqModule/NewStoreQueue.scala&#35;L749-L867](../../DeqModule/EnterSbufferQueue.sv#L87-L201%2CL265-L296%3B%20DeqModule%2FNewStoreQueue.scala%23L749-L867) | deferred / R-BACKPRESSURE basis=open；缺 req&#95;0/req&#95;1 ready 对称性、per-port valid 保持与严格先后顺序合同，以及低端口无效 XSError 被生成 RTL 移除是否可接受；承接方 Sbuffer 接口负责人。 | No matching call-phase candidates recorded | — |
| S-BP-FILL-DRAIN | R-BACKPRESSURE / open | [DeqModule/EnterSbufferQueue.sv&#35;L87-L201,L265-L296; DeqModule/NewStoreQueue.scala&#35;L749-L867](../../DeqModule/EnterSbufferQueue.sv#L87-L201%2CL265-L296%3B%20DeqModule%2FNewStoreQueue.scala%23L749-L867) | active | [C1](#case-1), [C51](#case-51), [C60](#case-60) | PASS: 3 |
| S-BP-SAME-CYCLE-REUSE | R-BACKPRESSURE / open | [DeqModule/EnterSbufferQueue.sv&#35;L87-L201,L265-L296; DeqModule/NewStoreQueue.scala&#35;L749-L867](../../DeqModule/EnterSbufferQueue.sv#L87-L201%2CL265-L296%3B%20DeqModule%2FNewStoreQueue.scala%23L749-L867) | active | [C2](#case-2) | PASS: 1 |
| S-CACHE-LANE0-ALIGN | R-CACHE / inferred | [DeqModule/DeqModule.sv&#35;L180-L290,L326-L341,L493-L502](../../DeqModule/DeqModule.sv#L180-L290%2CL326-L341%2CL493-L502) | active | [C3](#case-3), [C10](#case-10), [C11](#case-11), [C12](#case-12), [C13](#case-13), [C14](#case-14), [C15](#case-15), [C16](#case-16), [C17](#case-17), [C18](#case-18), [C4](#case-4), [C5](#case-5), [C6](#case-6), [C7](#case-7), [C8](#case-8), [C9](#case-9), [C55](#case-55), [C61](#case-61) | PASS: 18 |
| S-CACHE-LANE0-GATE-IGNORE | R-CACHE / inferred | [DeqModule/DeqModule.sv&#35;L180-L290,L326-L341,L493-L502](../../DeqModule/DeqModule.sv#L180-L290%2CL326-L341%2CL493-L502) | active | [C69](#case-69) | PASS: 1 |
| S-CBO-NONZERO-FLOW | R-CBO / inferred | [DeqModule/DeqModule.sv&#35;L310-L320,L383-L402,L674-L700; DeqModule/NewStoreQueue.scala&#35;L914-L921](../../DeqModule/DeqModule.sv#L310-L320%2CL383-L402%2CL674-L700%3B%20DeqModule%2FNewStoreQueue.scala%23L914-L921) | active | [C19](#case-19), [C20](#case-20), [C21](#case-21), [C53](#case-53), [C62](#case-62), [C87](#case-87) | PASS: 6 |
| S-CBO-WAIT-BOUNDARY | R-CBO / inferred | [DeqModule/DeqModule.sv&#35;L310-L320,L383-L402,L674-L700; DeqModule/NewStoreQueue.scala&#35;L914-L921](../../DeqModule/DeqModule.sv#L310-L320%2CL383-L402%2CL674-L700%3B%20DeqModule%2FNewStoreQueue.scala%23L914-L921) | active | [C19](#case-19), [C20](#case-20), [C21](#case-21), [C52](#case-52), [C63](#case-63), [C62](#case-62) | PASS: 6 |
| S-CBO-ZERO-FLOW | R-CBO / inferred | [DeqModule/DeqModule.sv&#35;L310-L320,L383-L402,L674-L700; DeqModule/NewStoreQueue.scala&#35;L914-L921](../../DeqModule/DeqModule.sv#L310-L320%2CL383-L402%2CL674-L700%3B%20DeqModule%2FNewStoreQueue.scala%23L914-L921) | active | [C22](#case-22), [C52](#case-52), [C63](#case-63) | PASS: 3 |
| S-CREDIT-DEQ-BOUNDARY | R-CREDIT / inferred | [DeqModule/DeqModule.sv&#35;L344-L371,L447-L454,L652-L654,L702-L719; DeqModule/EnterSbufferQueue.sv&#35;L289-L294](../../DeqModule/DeqModule.sv#L344-L371%2CL447-L454%2CL652-L654%2CL702-L719%3B%20DeqModule%2FEnterSbufferQueue.sv%23L289-L294) | active | [C23](#case-23), [C54](#case-54), [C64](#case-64) | PASS: 3 |
| S-CREDIT-DEQ-INDEPENDENCE | R-CREDIT / inferred | [DeqModule/DeqModule.sv&#35;L344-L371,L447-L454,L652-L654,L702-L719; DeqModule/EnterSbufferQueue.sv&#35;L289-L294](../../DeqModule/DeqModule.sv#L344-L371%2CL447-L454%2CL652-L654%2CL702-L719%3B%20DeqModule%2FEnterSbufferQueue.sv%23L289-L294) | active | [C24](#case-24), [C54](#case-54) | PASS: 2 |
| S-CREDIT-WRAP-DOMAIN | R-CREDIT / inferred | [DeqModule/DeqModule.sv&#35;L344-L371,L447-L454,L652-L654,L702-L719; DeqModule/EnterSbufferQueue.sv&#35;L289-L294](../../DeqModule/DeqModule.sv#L344-L371%2CL447-L454%2CL652-L654%2CL702-L719%3B%20DeqModule%2FEnterSbufferQueue.sv%23L289-L294) | deferred / R-CREDIT basis=inferred/open，OBS-11；7 位 credit 回绕/下溢保护与合法并发上限未确认；承接方设计负责人，取得 credit 合同并建立间接可观察性证明后关闭。 | No matching call-phase candidates recorded | — |
| S-DOMAIN-CONFORMANCE | R-DOMAIN / open | [DeqModule/DeqModule.sv; DeqModule/EnterSbufferQueue.sv; DeqModule/NewStoreQueue.scala（仅 RTL/源码线索，未登记独立文档）](../../DeqModule/DeqModule.sv%3B%20DeqModule/EnterSbufferQueue.sv%3B%20DeqModule/NewStoreQueue.scala%EF%BC%88%E4%BB%85%20RTL/%E6%BA%90%E7%A0%81%E7%BA%BF%E7%B4%A2%EF%BC%8C%E6%9C%AA%E7%99%BB%E8%AE%B0%E7%8B%AC%E7%AB%8B%E6%96%87%E6%A1%A3%EF%BC%89) | active | [C68](#case-68), [C70](#case-70) | PASS: 2 |
| S-DOMAIN-UNCONFIRMED-BOUNDARIES | R-DOMAIN / open | [DeqModule/DeqModule.sv; DeqModule/EnterSbufferQueue.sv; DeqModule/NewStoreQueue.scala（仅 RTL/源码线索，未登记独立文档）](../../DeqModule/DeqModule.sv%3B%20DeqModule/EnterSbufferQueue.sv%3B%20DeqModule/NewStoreQueue.scala%EF%BC%88%E4%BB%85%20RTL/%E6%BA%90%E7%A0%81%E7%BA%BF%E7%B4%A2%EF%BC%8C%E6%9C%AA%E7%99%BB%E8%AE%B0%E7%8B%AC%E7%AB%8B%E6%96%87%E6%A1%A3%EF%BC%89) | deferred / R-DOMAIN basis=open；011/110 编码、vecInactive/hasException 互斥、非对称 ready、背压输入变化、credit 回绕等边界缺独立合同；承接方需求/设计/上游接口负责人，取得独立合同后关闭。 | No matching call-phase candidates recorded | — |
| S-EXC-CAPTURE-MAP | R-EXC / inferred | [DeqModule/DeqModule.sv&#35;L415-L424,L684-L699](../../DeqModule/DeqModule.sv#L415-L424%2CL684-L699) | active | [C62](#case-62), [C71](#case-71) | PASS: 2 |
| S-EXC-STATE3-CLEAR | R-EXC / inferred | [DeqModule/DeqModule.sv&#35;L415-L424,L684-L699](../../DeqModule/DeqModule.sv#L415-L424%2CL684-L699) | active | [C59](#case-59), [C72](#case-72), [C88](#case-88) | PASS: 3 |
| S-FORCEWRITE-HYSTERESIS | R-FORCEWRITE / inferred | [DeqModule/DeqModule.sv&#35;L403-L414,L701; DeqModule/NewStoreQueue.scala&#35;L934-L944](../../DeqModule/DeqModule.sv#L403-L414%2CL701%3B%20DeqModule%2FNewStoreQueue.scala%23L934-L944) | active | [C25](#case-25), [C66](#case-66) | PASS: 2 |
| S-FORCEWRITE-RESET-RANGE | R-FORCEWRITE / inferred | [DeqModule/DeqModule.sv&#35;L403-L414,L701; DeqModule/NewStoreQueue.scala&#35;L934-L944](../../DeqModule/DeqModule.sv#L403-L414%2CL701%3B%20DeqModule%2FNewStoreQueue.scala%23L934-L944) | active | [C25](#case-25), [C66](#case-66) | PASS: 2 |
| S-IDLE-OUT-OF-STATE-HANDSHAKES | R-IDLE / inferred | [DeqModule/DeqModule.sv&#35;L326-L363,L381-L446,L498-L524,L656-L701](../../DeqModule/DeqModule.sv#L326-L363%2CL381-L446%2CL498-L524%2CL656-L701) | active | [C26](#case-26), [C58](#case-58) | PASS: 2 |
| S-IDLE-PATH-GATES | R-IDLE / inferred | [DeqModule/DeqModule.sv&#35;L326-L363,L381-L446,L498-L524,L656-L701](../../DeqModule/DeqModule.sv#L326-L363%2CL381-L446%2CL498-L524%2CL656-L701) | active | [C52](#case-52), [C56](#case-56), [C73](#case-73) | PASS: 3 |
| S-LANE1-NORMAL-PAIR | R-LANE1 / inferred | [DeqModule/DeqModule.sv&#35;L291-L307,L321-L343,L505-L637](../../DeqModule/DeqModule.sv#L291-L307%2CL321-L343%2CL505-L637) | active | [C65](#case-65), [C74](#case-74) | PASS: 2 |
| S-LANE1-STALL-AND-ORDER | R-LANE1 / inferred | [DeqModule/DeqModule.sv&#35;L291-L307,L321-L343,L505-L637](../../DeqModule/DeqModule.sv#L291-L307%2CL321-L343%2CL505-L637) | active | [C56](#case-56), [C75](#case-75) | PASS: 2 |
| S-LANE1-UQ-ADDR-REPLACE | R-LANE1 / inferred | [DeqModule/DeqModule.sv&#35;L291-L307,L321-L343,L505-L637](../../DeqModule/DeqModule.sv#L291-L307%2CL321-L343%2CL505-L637) | active | [C57](#case-57), [C65](#case-65), [C76](#case-76) | PASS: 3 |
| S-MMIO-RESP-WB | R-MMIO / inferred | [DeqModule/DeqModule.sv&#35;L313-L317,L415-L424,L437-L446,L680-L699,L708-L718](../../DeqModule/DeqModule.sv#L313-L317%2CL415-L424%2CL437-L446%2CL680-L699%2CL708-L718) | active | [C27](#case-27), [C28](#case-28), [C59](#case-59), [C68](#case-68) | PASS: 4 |
| S-MMIOBUSY-SCOPE | R-MMIOBUSY / inferred | [DeqModule/DeqModule.sv&#35;L679,L426-L446](../../DeqModule/DeqModule.sv#L679%2CL426-L446) | active | [C29](#case-29), [C27](#case-27), [C28](#case-28) | PASS: 3 |
| S-NC-IDRESP-COMPLETE | R-NC / inferred | [DeqModule/DeqModule.sv&#35;L314-L316,L433-L440,L679,L708-L718](../../DeqModule/DeqModule.sv#L314-L316%2CL433-L440%2CL679%2CL708-L718) | active | [C29](#case-29), [C68](#case-68) | PASS: 2 |
| S-NC-WAIT-AND-STRAY-IDRESP | R-NC / inferred | [DeqModule/DeqModule.sv&#35;L314-L316,L433-L440,L679,L708-L718](../../DeqModule/DeqModule.sv#L314-L316%2CL433-L440%2CL679%2CL708-L718) | active | [C59](#case-59), [C77](#case-77) | PASS: 2 |
| S-RDATAMOVE-COMPLETE-A | R-RDATAMOVE / inferred | [DeqModule/DeqModule.sv&#35;L319-L320,L372-L380,L638-L654,L708-L718,L426-L446](../../DeqModule/DeqModule.sv#L319-L320%2CL372-L380%2CL638-L654%2CL708-L718%2CL426-L446) | active | [C29](#case-29), [C27](#case-27), [C28](#case-28), [C19](#case-19), [C20](#case-20), [C21](#case-21) | PASS: 6 |
| S-RDATAMOVE-INACTIVE-PREFIX | R-RDATAMOVE / inferred | [DeqModule/DeqModule.sv&#35;L319-L320,L372-L380,L638-L654,L708-L718,L426-L446](../../DeqModule/DeqModule.sv#L319-L320%2CL372-L380%2CL638-L654%2CL708-L718%2CL426-L446) | active | [C78](#case-78) | PASS: 1 |
| S-RDATAMOVE-SBUF-ENQ | R-RDATAMOVE / inferred | [DeqModule/DeqModule.sv&#35;L319-L320,L372-L380,L638-L654,L708-L718,L426-L446](../../DeqModule/DeqModule.sv#L319-L320%2CL372-L380%2CL638-L654%2CL708-L718%2CL426-L446) | active | [C79](#case-79) | PASS: 1 |
| S-RESET-IDLE | R-RESET / open | [DeqModule/DeqModule.sv&#35;L403-L456; DeqModule/EnterSbufferQueue.sv&#35;L130-L201](../../DeqModule/DeqModule.sv#L403-L456%3B%20DeqModule%2FEnterSbufferQueue.sv%23L130-L201) | active | [C30](#case-30) | PASS: 1 |
| S-RESET-INFLIGHT | R-RESET / open | [DeqModule/DeqModule.sv&#35;L403-L456; DeqModule/EnterSbufferQueue.sv&#35;L130-L201](../../DeqModule/DeqModule.sv#L403-L456%3B%20DeqModule%2FEnterSbufferQueue.sv%23L130-L201) | deferred / R-RESET basis=open；缺在途事务取消终态、复位生效沿、旧 credit 清零与 entries 不复位可接受性的独立合同；承接方设计/规格负责人，取得合同并补定向比较后关闭。 | No matching call-phase candidates recorded | — |
| S-SPLIT-CAPACITY-ATOMIC | R-SPLIT / inferred | [DeqModule/DeqModule.sv&#35;L319-L325,L330-L343,L488-L502,L505-L637,L652-L654,L708-L718](../../DeqModule/DeqModule.sv#L319-L325%2CL330-L343%2CL488-L502%2CL505-L637%2CL652-L654%2CL708-L718) | active | [C80](#case-80) | PASS: 1 |
| S-SPLIT-SAME-PAGE | R-SPLIT / inferred | [DeqModule/DeqModule.sv&#35;L319-L325,L330-L343,L488-L502,L505-L637,L652-L654,L708-L718](../../DeqModule/DeqModule.sv#L319-L325%2CL330-L343%2CL488-L502%2CL505-L637%2CL652-L654%2CL708-L718) | active | [C67](#case-67), [C81](#case-81) | PASS: 2 |
| S-SPLIT-UQ-CROSS-PAGE | R-SPLIT / inferred | [DeqModule/DeqModule.sv&#35;L319-L325,L330-L343,L488-L502,L505-L637,L652-L654,L708-L718](../../DeqModule/DeqModule.sv#L319-L325%2CL330-L343%2CL488-L502%2CL505-L637%2CL652-L654%2CL708-L718) | active | [C67](#case-67), [C82](#case-82) | PASS: 2 |
| S-UNCACHE-BACKPRESSURE-HOLD | R-UNCACHE / inferred | [DeqModule/DeqModule.sv&#35;L180-L290,L313-L316,L426-L436,L656-L673](../../DeqModule/DeqModule.sv#L180-L290%2CL313-L316%2CL426-L436%2CL656-L673) | active | [C33](#case-33), [C31](#case-31), [C34](#case-34), [C32](#case-32), [C68](#case-68) | PASS: 5 |
| S-UNCACHE-ENTRY-GATE | R-UNCACHE / inferred | [DeqModule/DeqModule.sv&#35;L180-L290,L313-L316,L426-L436,L656-L673](../../DeqModule/DeqModule.sv#L180-L290%2CL313-L316%2CL426-L436%2CL656-L673) | active | [C83](#case-83) | PASS: 1 |
| S-UNCACHE-PAYLOAD-CHANGE | R-UNCACHE / inferred | [DeqModule/DeqModule.sv&#35;L180-L290,L313-L316,L426-L436,L656-L673](../../DeqModule/DeqModule.sv#L180-L290%2CL313-L316%2CL426-L436%2CL656-L673) | deferred / R-UNCACHE basis=open；state1 背压下上游输入变化时 payload 组合直通、保持责任方未确认；承接方需求/上游接口负责人，取得接口合同后关闭。 | No matching call-phase candidates recorded | — |
| S-UNCACHE-REQ-FIELDS | R-UNCACHE / inferred | [DeqModule/DeqModule.sv&#35;L180-L290,L313-L316,L426-L436,L656-L673](../../DeqModule/DeqModule.sv#L180-L290%2CL313-L316%2CL426-L436%2CL656-L673) | active | [C33](#case-33), [C31](#case-31), [C34](#case-34), [C32](#case-32), [C68](#case-68), [C89](#case-89) | PASS: 6 |
| S-UQREADY-MATCH-MISMATCH | R-UQREADY / inferred | [DeqModule/DeqModule.sv&#35;L321-L324,L364,L720-L723](../../DeqModule/DeqModule.sv#L321-L324%2CL364%2CL720-L723) | active | [C23](#case-23), [C54](#case-54), [C64](#case-64) | PASS: 3 |
| S-VECINACTIVE-OVERLAP | R-VECINACTIVE / inferred | [DeqModule/DeqModule.sv&#35;L330-L341,L351-L363,L378-L380,L381-L402,L426-L431,L713-L718](../../DeqModule/DeqModule.sv#L330-L341%2CL351-L363%2CL378-L380%2CL381-L402%2CL426-L431%2CL713-L718) | deferred / R-VECINACTIVE/R-DOMAIN basis=open；vecInactive 与 dataValid/addrValid/Uncache/CBO 入口互斥合法域未确认；承接方需求/设计/上游接口负责人，确认互斥后关闭。 | No matching call-phase candidates recorded | — |
| S-VECINACTIVE-PREFIX | R-VECINACTIVE / inferred | [DeqModule/DeqModule.sv&#35;L330-L341,L351-L363,L378-L380,L381-L402,L426-L431,L713-L718](../../DeqModule/DeqModule.sv#L330-L341%2CL351-L363%2CL378-L380%2CL381-L402%2CL426-L431%2CL713-L718) | active | [C64](#case-64), [C84](#case-84) | PASS: 2 |
| S-WB-CBO-PAYLOAD | R-WB / inferred | [DeqModule/DeqModule.sv&#35;L317,L383-L388,L680-L690,L445-L446](../../DeqModule/DeqModule.sv#L317%2CL383-L388%2CL680-L690%2CL445-L446) | active | [C19](#case-19), [C20](#case-20), [C21](#case-21), [C22](#case-22), [C53](#case-53), [C63](#case-63), [C62](#case-62), [C90](#case-90), [C88](#case-88), [C87](#case-87) | PASS: 10 |
| S-WB-HOLD-CBO-EXC | R-WB-HOLD / open | [DeqModule/DeqModule.sv&#35;L415-L424,L680-L699,L383-L424](../../DeqModule/DeqModule.sv#L415-L424%2CL680-L699%2CL383-L424) | deferred / R-WB-HOLD basis=open，OBS-15；writeBack/exceptionInfo 背压保持义务与 RTL 第二拍异常位清 0 冲突待 owner 判定；承接方设计/ROB 负责人。 | No matching call-phase candidates recorded | — |
| S-WB-HOLD-MMIO-CBO-CONFLICT | R-WB-HOLD / open | [DeqModule/DeqModule.sv&#35;L415-L424,L680-L699,L383-L424](../../DeqModule/DeqModule.sv#L415-L424%2CL680-L699%2CL383-L424) | deferred / R-WB-HOLD/R-EXC basis=open；uncacheState3 与 CBO state4 并发响应清除优先及写回保持未确认；承接方设计/ROB 负责人。 | No matching call-phase candidates recorded | — |
| S-WB-MMIO-PAYLOAD | R-WB / inferred | [DeqModule/DeqModule.sv&#35;L317,L383-L388,L680-L690,L445-L446](../../DeqModule/DeqModule.sv#L317%2CL383-L388%2CL680-L690%2CL445-L446) | active | [C27](#case-27), [C28](#case-28), [C68](#case-68) | PASS: 3 |
| S-WLINE-CBO-NONZERO | R-WLINE / inferred | [DeqModule/DeqModule.sv&#35;L318-L320,L495-L497,L518-L520,L501-L502,L372-L377](../../DeqModule/DeqModule.sv#L318-L320%2CL495-L497%2CL518-L520%2CL501-L502%2CL372-L377) | active | [C62](#case-62), [C85](#case-85) | PASS: 2 |
| S-WLINE-CBO-ZERO | R-WLINE / inferred | [DeqModule/DeqModule.sv&#35;L318-L320,L495-L497,L518-L520,L501-L502,L372-L377](../../DeqModule/DeqModule.sv#L318-L320%2CL495-L497%2CL518-L520%2CL501-L502%2CL372-L377) | active | [C22](#case-22), [C63](#case-63) | PASS: 2 |
| S-WLINE-CROSS16-CBOZERO | R-WLINE / inferred | [DeqModule/DeqModule.sv&#35;L318-L320,L495-L497,L518-L520,L501-L502,L372-L377](../../DeqModule/DeqModule.sv#L318-L320%2CL495-L497%2CL518-L520%2CL501-L502%2CL372-L377) | deferred / R-WLINE/R-SPLIT basis=open，OBS-01/OBS-11；cross16Byte&#95;0 与 CBO.zero 组合合法性及 lane1 deqPtrMove/credit 影响未确认；承接方设计/CBO 负责人，取得独立 CBO 与跨页合同后补定向比较。 | No matching call-phase candidates recorded | — |
| S-WLINE-STORE | R-WLINE / inferred | [DeqModule/DeqModule.sv&#35;L318-L320,L495-L497,L518-L520,L501-L502,L372-L377](../../DeqModule/DeqModule.sv#L318-L320%2CL495-L497%2CL518-L520%2CL501-L502%2CL372-L377) | active | [C61](#case-61), [C86](#case-86) | PASS: 2 |

### Bug / issue records

Failed case count: 0. Current-run issue record count: 0. Independent root-cause count: not established. Each current failure needs its own CASE report.

### Detailed cases

Look up the exact nodeid in [cases.json](../results/20261226T020406Z-d04013bb/cases.json) for full phase fields, capture text and truncation counts. Scenario tags refer to the planned contracts above. Implementation status, accepted stimulus, actual comparisons and per-UID completion are not established by this run receipt. Captured messages are not parsed into comparisons, completion or effective seed evidence. Waveform links do not prove analysis or continued file availability.

<a id="case-1"></a>

<details><summary>C1 · PASS · tests/test&#95;basic&#95;api.py::test&#95;backpressure&#95;fill&#95;drain&#95;order</summary>

- selftest: false; roles: api; scenario tags: S-BP-FILL-DRAIN
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-28.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-28.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026841785991564393 | not recorded |
| call | passed | 0.01994376303628087 | not recorded |
| teardown | passed | 0.038425980135798454 | not recorded |

</details>

<a id="case-2"></a>

<details><summary>C2 · PASS · tests/test&#95;basic&#95;api.py::test&#95;backpressure&#95;same&#95;cycle&#95;reuse</summary>

- selftest: false; roles: api; scenario tags: S-BP-SAME-CYCLE-REUSE
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-29.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-29.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027380162151530385 | not recorded |
| call | passed | 0.02294269693084061 | not recorded |
| teardown | passed | 0.037278089905157685 | not recorded |

</details>

<a id="case-3"></a>

<details><summary>C3 · PASS · tests/test&#95;basic&#95;api.py::test&#95;cacheable&#95;store&#95;lane0&#95;alignment&#91;0&#93;</summary>

- selftest: false; roles: api; scenario tags: S-CACHE-LANE0-ALIGN
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-1.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-1.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026968457968905568 | not recorded |
| call | passed | 0.014350126963108778 | not recorded |
| teardown | passed | 0.036344788037240505 | not recorded |

</details>

<a id="case-4"></a>

<details><summary>C4 · PASS · tests/test&#95;basic&#95;api.py::test&#95;cacheable&#95;store&#95;lane0&#95;alignment&#91;10&#93;</summary>

- selftest: false; roles: api; scenario tags: S-CACHE-LANE0-ALIGN
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-11.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-11.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02833378012292087 | not recorded |
| call | passed | 0.013967456063255668 | not recorded |
| teardown | passed | 0.03618841804563999 | not recorded |

</details>

<a id="case-5"></a>

<details><summary>C5 · PASS · tests/test&#95;basic&#95;api.py::test&#95;cacheable&#95;store&#95;lane0&#95;alignment&#91;11&#93;</summary>

- selftest: false; roles: api; scenario tags: S-CACHE-LANE0-ALIGN
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-12.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-12.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026526609901338816 | not recorded |
| call | passed | 0.014589298982173204 | not recorded |
| teardown | passed | 0.036818881053477526 | not recorded |

</details>

<a id="case-6"></a>

<details><summary>C6 · PASS · tests/test&#95;basic&#95;api.py::test&#95;cacheable&#95;store&#95;lane0&#95;alignment&#91;12&#93;</summary>

- selftest: false; roles: api; scenario tags: S-CACHE-LANE0-ALIGN
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-13.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-13.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02697007986716926 | not recorded |
| call | passed | 0.015521802008152008 | not recorded |
| teardown | passed | 0.03671602299436927 | not recorded |

</details>

<a id="case-7"></a>

<details><summary>C7 · PASS · tests/test&#95;basic&#95;api.py::test&#95;cacheable&#95;store&#95;lane0&#95;alignment&#91;13&#93;</summary>

- selftest: false; roles: api; scenario tags: S-CACHE-LANE0-ALIGN
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-14.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-14.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027561463881284 | not recorded |
| call | passed | 0.014398375991731882 | not recorded |
| teardown | passed | 0.03625831101089716 | not recorded |

</details>

<a id="case-8"></a>

<details><summary>C8 · PASS · tests/test&#95;basic&#95;api.py::test&#95;cacheable&#95;store&#95;lane0&#95;alignment&#91;14&#93;</summary>

- selftest: false; roles: api; scenario tags: S-CACHE-LANE0-ALIGN
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-15.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-15.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027245123172178864 | not recorded |
| call | passed | 0.015798281878232956 | not recorded |
| teardown | passed | 0.4147181410808116 | not recorded |

</details>

<a id="case-9"></a>

<details><summary>C9 · PASS · tests/test&#95;basic&#95;api.py::test&#95;cacheable&#95;store&#95;lane0&#95;alignment&#91;15&#93;</summary>

- selftest: false; roles: api; scenario tags: S-CACHE-LANE0-ALIGN
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-16.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-16.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02725412603467703 | not recorded |
| call | passed | 0.01448281784541905 | not recorded |
| teardown | passed | 0.03666579886339605 | not recorded |

</details>

<a id="case-10"></a>

<details><summary>C10 · PASS · tests/test&#95;basic&#95;api.py::test&#95;cacheable&#95;store&#95;lane0&#95;alignment&#91;1&#93;</summary>

- selftest: false; roles: api; scenario tags: S-CACHE-LANE0-ALIGN
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-2.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-2.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02726499899290502 | not recorded |
| call | passed | 0.013964422978460789 | not recorded |
| teardown | passed | 0.0379279179032892 | not recorded |

</details>

<a id="case-11"></a>

<details><summary>C11 · PASS · tests/test&#95;basic&#95;api.py::test&#95;cacheable&#95;store&#95;lane0&#95;alignment&#91;2&#93;</summary>

- selftest: false; roles: api; scenario tags: S-CACHE-LANE0-ALIGN
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-3.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-3.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02688766596838832 | not recorded |
| call | passed | 0.01484311604872346 | not recorded |
| teardown | passed | 0.037234568037092686 | not recorded |

</details>

<a id="case-12"></a>

<details><summary>C12 · PASS · tests/test&#95;basic&#95;api.py::test&#95;cacheable&#95;store&#95;lane0&#95;alignment&#91;3&#93;</summary>

- selftest: false; roles: api; scenario tags: S-CACHE-LANE0-ALIGN
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-4.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-4.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026947040110826492 | not recorded |
| call | passed | 0.01398388296365738 | not recorded |
| teardown | passed | 0.035611867904663086 | not recorded |

</details>

<a id="case-13"></a>

<details><summary>C13 · PASS · tests/test&#95;basic&#95;api.py::test&#95;cacheable&#95;store&#95;lane0&#95;alignment&#91;4&#93;</summary>

- selftest: false; roles: api; scenario tags: S-CACHE-LANE0-ALIGN
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-5.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-5.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.028819649945944548 | not recorded |
| call | passed | 0.014396705897524953 | not recorded |
| teardown | passed | 0.03533280501142144 | not recorded |

</details>

<a id="case-14"></a>

<details><summary>C14 · PASS · tests/test&#95;basic&#95;api.py::test&#95;cacheable&#95;store&#95;lane0&#95;alignment&#91;5&#93;</summary>

- selftest: false; roles: api; scenario tags: S-CACHE-LANE0-ALIGN
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-6.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-6.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02689282805658877 | not recorded |
| call | passed | 0.016992195043712854 | not recorded |
| teardown | passed | 0.03556519211269915 | not recorded |

</details>

<a id="case-15"></a>

<details><summary>C15 · PASS · tests/test&#95;basic&#95;api.py::test&#95;cacheable&#95;store&#95;lane0&#95;alignment&#91;6&#93;</summary>

- selftest: false; roles: api; scenario tags: S-CACHE-LANE0-ALIGN
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-7.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-7.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02836166205815971 | not recorded |
| call | passed | 0.014107281109318137 | not recorded |
| teardown | passed | 0.03758311993442476 | not recorded |

</details>

<a id="case-16"></a>

<details><summary>C16 · PASS · tests/test&#95;basic&#95;api.py::test&#95;cacheable&#95;store&#95;lane0&#95;alignment&#91;7&#93;</summary>

- selftest: false; roles: api; scenario tags: S-CACHE-LANE0-ALIGN
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-8.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-8.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027677956968545914 | not recorded |
| call | passed | 0.014142410829663277 | not recorded |
| teardown | passed | 0.03623357089236379 | not recorded |

</details>

<a id="case-17"></a>

<details><summary>C17 · PASS · tests/test&#95;basic&#95;api.py::test&#95;cacheable&#95;store&#95;lane0&#95;alignment&#91;8&#93;</summary>

- selftest: false; roles: api; scenario tags: S-CACHE-LANE0-ALIGN
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-9.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-9.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.029336148872971535 | not recorded |
| call | passed | 0.014136910904198885 | not recorded |
| teardown | passed | 0.03634439595043659 | not recorded |

</details>

<a id="case-18"></a>

<details><summary>C18 · PASS · tests/test&#95;basic&#95;api.py::test&#95;cacheable&#95;store&#95;lane0&#95;alignment&#91;9&#93;</summary>

- selftest: false; roles: api; scenario tags: S-CACHE-LANE0-ALIGN
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-10.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-10.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02731021190993488 | not recorded |
| call | passed | 0.014642755966633558 | not recorded |
| teardown | passed | 0.036229946883395314 | not recorded |

</details>

<a id="case-19"></a>

<details><summary>C19 · PASS · tests/test&#95;basic&#95;api.py::test&#95;cbo&#95;nonzero&#95;dcache&#95;flow&#91;cbo0&#93;</summary>

- selftest: false; roles: api; scenario tags: S-CBO-NONZERO-FLOW, S-CBO-WAIT-BOUNDARY, S-RDATAMOVE-COMPLETE-A, S-WB-CBO-PAYLOAD
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-24.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-24.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026775429025292397 | not recorded |
| call | passed | 0.023509574821218848 | not recorded |
| teardown | passed | 0.035496258875355124 | not recorded |

</details>

<a id="case-20"></a>

<details><summary>C20 · PASS · tests/test&#95;basic&#95;api.py::test&#95;cbo&#95;nonzero&#95;dcache&#95;flow&#91;cbo1&#93;</summary>

- selftest: false; roles: api; scenario tags: S-CBO-NONZERO-FLOW, S-CBO-WAIT-BOUNDARY, S-RDATAMOVE-COMPLETE-A, S-WB-CBO-PAYLOAD
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-25.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-25.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027859540889039636 | not recorded |
| call | passed | 0.023474408080801368 | not recorded |
| teardown | passed | 0.03606572817079723 | not recorded |

</details>

<a id="case-21"></a>

<details><summary>C21 · PASS · tests/test&#95;basic&#95;api.py::test&#95;cbo&#95;nonzero&#95;dcache&#95;flow&#91;cbo2&#93;</summary>

- selftest: false; roles: api; scenario tags: S-CBO-NONZERO-FLOW, S-CBO-WAIT-BOUNDARY, S-RDATAMOVE-COMPLETE-A, S-WB-CBO-PAYLOAD
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-26.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-26.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026650394080206752 | not recorded |
| call | passed | 0.02340131299570203 | not recorded |
| teardown | passed | 0.03717800392769277 | not recorded |

</details>

<a id="case-22"></a>

<details><summary>C22 · PASS · tests/test&#95;basic&#95;api.py::test&#95;cbo&#95;zero&#95;flow&#95;wline</summary>

- selftest: false; roles: api; scenario tags: S-CBO-ZERO-FLOW, S-WB-CBO-PAYLOAD, S-WLINE-CBO-ZERO
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-27.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-27.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026875014882534742 | not recorded |
| call | passed | 0.019445279147475958 | not recorded |
| teardown | passed | 0.03704836801625788 | not recorded |

</details>

<a id="case-23"></a>

<details><summary>C23 · PASS · tests/test&#95;basic&#95;api.py::test&#95;deq&#95;credit&#95;boundary&#95;and&#95;uq&#95;ready</summary>

- selftest: false; roles: api; scenario tags: S-CREDIT-DEQ-BOUNDARY, S-UQREADY-MATCH-MISMATCH
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-30.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-30.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027087301947176456 | not recorded |
| call | passed | 0.043683302123099566 | not recorded |
| teardown | passed | 0.038327335845679045 | not recorded |

</details>

<a id="case-24"></a>

<details><summary>C24 · PASS · tests/test&#95;basic&#95;api.py::test&#95;deq&#95;credit&#95;independence&#95;from&#95;rdata&#95;gates</summary>

- selftest: false; roles: api; scenario tags: S-CREDIT-DEQ-INDEPENDENCE
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-31.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-31.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027016706997528672 | not recorded |
| call | passed | 0.015217999927699566 | not recorded |
| teardown | passed | 0.4674354479648173 | not recorded |

</details>

<a id="case-25"></a>

<details><summary>C25 · PASS · tests/test&#95;basic&#95;api.py::test&#95;forcewrite&#95;hysteresis&#95;and&#95;reset</summary>

- selftest: false; roles: api; scenario tags: S-FORCEWRITE-HYSTERESIS, S-FORCEWRITE-RESET-RANGE
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-32.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-32.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03336642519570887 | not recorded |
| call | passed | 0.07741370284929872 | not recorded |
| teardown | passed | 0.03677781205624342 | not recorded |

</details>

<a id="case-26"></a>

<details><summary>C26 · PASS · tests/test&#95;basic&#95;api.py::test&#95;idle&#95;out&#95;of&#95;state&#95;handshakes&#95;have&#95;no&#95;effect</summary>

- selftest: false; roles: api; scenario tags: S-IDLE-OUT-OF-STATE-HANDSHAKES
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-33.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-33.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027487813029438257 | not recorded |
| call | passed | 0.013727445155382156 | not recorded |
| teardown | passed | 0.0373995138797909 | not recorded |

</details>

<a id="case-27"></a>

<details><summary>C27 · PASS · tests/test&#95;basic&#95;api.py::test&#95;mmio&#95;resp&#95;writeback&#95;payload&#91;mmio010&#93;</summary>

- selftest: false; roles: api; scenario tags: S-MMIO-RESP-WB, S-MMIOBUSY-SCOPE, S-RDATAMOVE-COMPLETE-A, S-WB-MMIO-PAYLOAD
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-22.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-22.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.028492280980572104 | not recorded |
| call | passed | 0.02032504603266716 | not recorded |
| teardown | passed | 0.03896416211500764 | not recorded |

</details>

<a id="case-28"></a>

<details><summary>C28 · PASS · tests/test&#95;basic&#95;api.py::test&#95;mmio&#95;resp&#95;writeback&#95;payload&#91;mmio111&#93;</summary>

- selftest: false; roles: api; scenario tags: S-MMIO-RESP-WB, S-MMIOBUSY-SCOPE, S-RDATAMOVE-COMPLETE-A, S-WB-MMIO-PAYLOAD
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-23.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-23.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.028096654918044806 | not recorded |
| call | passed | 0.020473900949582458 | not recorded |
| teardown | passed | 0.0386827711481601 | not recorded |

</details>

<a id="case-29"></a>

<details><summary>C29 · PASS · tests/test&#95;basic&#95;api.py::test&#95;nc&#95;idresp&#95;completion</summary>

- selftest: false; roles: api; scenario tags: S-MMIOBUSY-SCOPE, S-NC-IDRESP-COMPLETE, S-RDATAMOVE-COMPLETE-A
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-21.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-21.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.042516496032476425 | not recorded |
| call | passed | 0.028152397135272622 | not recorded |
| teardown | passed | 0.04785362211987376 | not recorded |

</details>

<a id="case-30"></a>

<details><summary>C30 · PASS · tests/test&#95;basic&#95;api.py::test&#95;reset&#95;idle&#95;converges&#95;and&#95;accepts&#95;store</summary>

- selftest: false; roles: api; scenario tags: S-RESET-IDLE
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-0.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-0.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.04516452387906611 | not recorded |
| call | passed | 0.01633403217419982 | not recorded |
| teardown | passed | 0.03646094002760947 | not recorded |

</details>

<a id="case-31"></a>

<details><summary>C31 · PASS · tests/test&#95;basic&#95;api.py::test&#95;uncache&#95;request&#95;fields&#95;and&#95;backpressure&#91;mmio010&#93;</summary>

- selftest: false; roles: api; scenario tags: S-UNCACHE-BACKPRESSURE-HOLD, S-UNCACHE-REQ-FIELDS
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-18.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-18.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02816894301213324 | not recorded |
| call | passed | 0.02256591315381229 | not recorded |
| teardown | passed | 0.04357115412130952 | not recorded |

</details>

<a id="case-32"></a>

<details><summary>C32 · PASS · tests/test&#95;basic&#95;api.py::test&#95;uncache&#95;request&#95;fields&#95;and&#95;backpressure&#91;mmio111&#93;</summary>

- selftest: false; roles: api; scenario tags: S-UNCACHE-BACKPRESSURE-HOLD, S-UNCACHE-REQ-FIELDS
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-20.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-20.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02680842997506261 | not recorded |
| call | passed | 0.02276743296533823 | not recorded |
| teardown | passed | 0.049193542217835784 | not recorded |

</details>

<a id="case-33"></a>

<details><summary>C33 · PASS · tests/test&#95;basic&#95;api.py::test&#95;uncache&#95;request&#95;fields&#95;and&#95;backpressure&#91;nc001&#93;</summary>

- selftest: false; roles: api; scenario tags: S-UNCACHE-BACKPRESSURE-HOLD, S-UNCACHE-REQ-FIELDS
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-17.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-17.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026835747063159943 | not recorded |
| call | passed | 0.021418070886284113 | not recorded |
| teardown | passed | 0.06576686119660735 | not recorded |

</details>

<a id="case-34"></a>

<details><summary>C34 · PASS · tests/test&#95;basic&#95;api.py::test&#95;uncache&#95;request&#95;fields&#95;and&#95;backpressure&#91;nc101&#93;</summary>

- selftest: false; roles: api; scenario tags: S-UNCACHE-BACKPRESSURE-HOLD, S-UNCACHE-REQ-FIELDS
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-19.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-19.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02758777211420238 | not recorded |
| call | passed | 0.02206985210068524 | not recorded |
| teardown | passed | 0.04406293807551265 | not recorded |

</details>

<a id="case-35"></a>

<details><summary>C35 · PASS · tests/test&#95;coverage&#95;selftest.py::test&#95;auxiliary&#95;capture&#95;false&#95;local&#95;sampling</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00010713096708059311 | not recorded |
| call | passed | 0.0010604939889162779 | not recorded |
| teardown | passed | 0.00011693197302520275 | not recorded |

</details>

<a id="case-36"></a>

<details><summary>C36 · PASS · tests/test&#95;coverage&#95;selftest.py::test&#95;formal&#95;group&#95;schema&#95;and&#95;checkpoints</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00017501809634268284 | not recorded |
| call | passed | 0.0011672468390315771 | not recorded |
| teardown | passed | 0.00011807889677584171 | not recorded |

</details>

<a id="case-37"></a>

<details><summary>C37 · PASS · tests/test&#95;coverage&#95;selftest.py::test&#95;snapshot&#95;and&#95;real&#95;native&#95;dut&#95;binding</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01787615893408656 | not recorded |
| call | passed | 0.0005689321551471949 | not recorded |
| teardown | passed | 0.029205462895333767 | not recorded |

</details>

<a id="case-38"></a>

<details><summary>C38 · PASS · tests/test&#95;env&#95;bundle&#95;selftest.py::test&#95;bundle&#95;port&#95;map&#95;covers&#95;real&#95;dut&#95;exactly</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.01818866189569235 | not recorded |
| call | passed | 0.0024396958760917187 | not recorded |
| teardown | passed | 0.034474557964131236 | not recorded |

</details>

<a id="case-39"></a>

<details><summary>C39 · PASS · tests/test&#95;env&#95;bundle&#95;selftest.py::test&#95;missing&#95;duplicate&#95;direction&#95;and&#95;width&#95;are&#95;rejected</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.021958817960694432 | not recorded |
| call | passed | 0.0024819630198180676 | not recorded |
| teardown | passed | 0.03650161484256387 | not recorded |

</details>

<a id="case-40"></a>

<details><summary>C40 · PASS · tests/test&#95;env&#95;bundle&#95;selftest.py::test&#95;ownership&#95;conflicts&#95;and&#95;release</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0270501880440861 | not recorded |
| call | passed | 0.0020772579591721296 | not recorded |
| teardown | passed | 0.037798993987962604 | not recorded |

</details>

<a id="case-41"></a>

<details><summary>C41 · PASS · tests/test&#95;env&#95;fixture&#95;selftest.py::test&#95;env&#95;fixture&#95;reset&#95;and&#95;idle&#95;cycles</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03456972516141832 | not recorded |
| call | passed | 0.0141733861528337 | not recorded |
| teardown | passed | 0.04858767706900835 | not recorded |

</details>

<a id="case-42"></a>

<details><summary>C42 · PASS · tests/test&#95;env&#95;fixture&#95;selftest.py::test&#95;env&#95;simple&#95;cacheable&#95;store&#95;positive</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03204375714994967 | not recorded |
| call | passed | 0.013749954989179969 | not recorded |
| teardown | passed | 0.03419808088801801 | not recorded |

</details>

<a id="case-43"></a>

<details><summary>C43 · PASS · tests/test&#95;env&#95;fixture&#95;selftest.py::test&#95;envcheck&#95;accept&#95;without&#95;completion&#95;outstanding</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03520586108788848 | not recorded |
| call | passed | 0.01498073199763894 | not recorded |
| teardown | passed | 0.03030195296742022 | not recorded |

</details>

<a id="case-44"></a>

<details><summary>C44 · PASS · tests/test&#95;env&#95;fixture&#95;selftest.py::test&#95;envcheck&#95;auxiliary&#95;group&#95;local&#95;sampling</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02829015301540494 | not recorded |
| call | passed | 0.005945669021457434 | not recorded |
| teardown | passed | 0.035418503917753696 | not recorded |

</details>

<a id="case-45"></a>

<details><summary>C45 · PASS · tests/test&#95;env&#95;fixture&#95;selftest.py::test&#95;envcheck&#95;duplicate&#95;response&#95;and&#95;completion&#95;rejected</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0001730180811136961 | not recorded |
| call | passed | 0.0001790469978004694 | not recorded |
| teardown | passed | 0.00010760501027107239 | not recorded |

</details>

<a id="case-46"></a>

<details><summary>C46 · PASS · tests/test&#95;env&#95;fixture&#95;selftest.py::test&#95;envcheck&#95;lost&#95;response&#95;remains&#95;outstanding</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03149521094746888 | not recorded |
| call | passed | 0.015971940010786057 | not recorded |
| teardown | passed | 0.03695546602830291 | not recorded |

</details>

<a id="case-47"></a>

<details><summary>C47 · PASS · tests/test&#95;env&#95;fixture&#95;selftest.py::test&#95;envcheck&#95;wrong&#95;field&#95;rejected&#95;at&#95;comparison</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026554427109658718 | not recorded |
| call | passed | 0.008819939102977514 | not recorded |
| teardown | passed | 0.04301339900121093 | not recorded |

</details>

<a id="case-48"></a>

<details><summary>C48 · PASS · tests/test&#95;env&#95;fixture&#95;selftest.py::test&#95;envcheck&#95;wrong&#95;identity&#95;rejected&#95;at&#95;comparison</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.041663294890895486 | not recorded |
| call | passed | 0.010847169905900955 | not recorded |
| teardown | passed | 0.0363073640037328 | not recorded |

</details>

<a id="case-49"></a>

<details><summary>C49 · PASS · tests/test&#95;env&#95;fixture&#95;selftest.py::test&#95;envcheck&#95;zero&#95;accept&#95;reported</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02635522116906941 | not recorded |
| call | passed | 0.00989400316029787 | not recorded |
| teardown | passed | 0.030081415083259344 | not recorded |

</details>

<a id="case-50"></a>

<details><summary>C50 · PASS · tests/test&#95;fixture&#95;selftest.py::test&#95;native&#95;dut&#95;fixture&#95;registers&#95;real&#95;dut</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.019216001965105534 | not recorded |
| call | passed | 0.00025008898228406906 | not recorded |
| teardown | passed | 0.028811327880248427 | not recorded |

</details>

<a id="case-51"></a>

<details><summary>C51 · PASS · tests/test&#95;functional&#95;point&#95;refinement.py::test&#95;refine&#95;asymmetric&#95;ready&#95;port1&#95;fire&#95;and&#95;migration</summary>

- selftest: false; roles: —; scenario tags: S-BP-FILL-DRAIN
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-35.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-35.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02808639802969992 | not recorded |
| call | passed | 0.022881112061440945 | not recorded |
| teardown | passed | 0.08384294901043177 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 68/68; truncated at capture: false): candidate gap retained: asymmetric ready migration is deferred/open<br>

</details>

<a id="case-52"></a>

<details><summary>C52 · PASS · tests/test&#95;functional&#95;point&#95;refinement.py::test&#95;refine&#95;cbo&#95;entry&#95;committed&#95;gate&#95;and&#95;flush&#95;wait&#95;queue</summary>

- selftest: false; roles: —; scenario tags: S-CBO-WAIT-BOUNDARY, S-CBO-ZERO-FLOW, S-IDLE-PATH-GATES
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-37.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-37.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02869219402782619 | not recorded |
| call | passed | 0.03997944900766015 | not recorded |
| teardown | passed | 0.03733989899046719 | not recorded |

</details>

<a id="case-53"></a>

<details><summary>C53 · PASS · tests/test&#95;functional&#95;point&#95;refinement.py::test&#95;refine&#95;cbo&#95;writeback&#95;ncio&#95;debug&#95;decode</summary>

- selftest: false; roles: —; scenario tags: S-CBO-NONZERO-FLOW, S-WB-CBO-PAYLOAD
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-39.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-39.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027789443964138627 | not recorded |
| call | passed | 0.021841735113412142 | not recorded |
| teardown | passed | 0.03735095798037946 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 62/62; truncated at capture: false): candidate gap retained: debugInfo decode OBS-14 inferred/open<br>

</details>

<a id="case-54"></a>

<details><summary>C54 · PASS · tests/test&#95;functional&#95;point&#95;refinement.py::test&#95;refine&#95;deq&#95;gate&#95;pair&#95;and&#95;pointer&#95;boundaries</summary>

- selftest: false; roles: —; scenario tags: S-CREDIT-DEQ-BOUNDARY, S-CREDIT-DEQ-INDEPENDENCE, S-UQREADY-MATCH-MISMATCH
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-36.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-36.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027474625036120415 | not recorded |
| call | passed | 0.027840988943353295 | not recorded |
| teardown | passed | 0.036461673909798265 | not recorded |

</details>

<a id="case-55"></a>

<details><summary>C55 · PASS · tests/test&#95;functional&#95;point&#95;refinement.py::test&#95;refine&#95;lane0&#95;single&#95;byte&#95;mask</summary>

- selftest: false; roles: —; scenario tags: S-CACHE-LANE0-ALIGN
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-34.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-34.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027877370128408074 | not recorded |
| call | passed | 0.022465549875050783 | not recorded |
| teardown | passed | 0.4433286259882152 | not recorded |

</details>

<a id="case-56"></a>

<details><summary>C56 · PASS · tests/test&#95;functional&#95;point&#95;refinement.py::test&#95;refine&#95;lane1&#95;non&#95;cacheable&#95;memorytype&#95;gate</summary>

- selftest: false; roles: —; scenario tags: S-IDLE-PATH-GATES, S-LANE1-STALL-AND-ORDER
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-41.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-41.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027515377150848508 | not recorded |
| call | passed | 0.03344596014358103 | not recorded |
| teardown | passed | 0.03746348014101386 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 95/95; truncated at capture: false): candidate gap retained: lane1 non-cacheable memoryType is gated (R-LANE1/R-IDLE inferred/open)<br>

</details>

<a id="case-57"></a>

<details><summary>C57 · PASS · tests/test&#95;functional&#95;point&#95;refinement.py::test&#95;refine&#95;slot&#95;rotation&#95;uq&#95;lane1&#95;addr&#95;low&#95;bits</summary>

- selftest: false; roles: —; scenario tags: S-LANE1-UQ-ADDR-REPLACE
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-42.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-42.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027579544112086296 | not recorded |
| call | passed | 0.02197494893334806 | not recorded |
| teardown | passed | 0.03895894507877529 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 70/70; truncated at capture: false): candidate gap retained: UQ lane1 address replacement is inferred/open<br>

</details>

<a id="case-58"></a>

<details><summary>C58 · PASS · tests/test&#95;functional&#95;point&#95;refinement.py::test&#95;refine&#95;stray&#95;dcache&#95;resp&#95;in&#95;idle</summary>

- selftest: false; roles: —; scenario tags: S-IDLE-OUT-OF-STATE-HANDSHAKES
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-40.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-40.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027726269094273448 | not recorded |
| call | passed | 0.015630259877070785 | not recorded |
| teardown | passed | 0.03881051717326045 | not recorded |

</details>

<a id="case-59"></a>

<details><summary>C59 · PASS · tests/test&#95;functional&#95;point&#95;refinement.py::test&#95;refine&#95;uncache&#95;stray&#95;and&#95;concurrent&#95;contexts</summary>

- selftest: false; roles: —; scenario tags: S-EXC-STATE3-CLEAR, S-MMIO-RESP-WB, S-NC-WAIT-AND-STRAY-IDRESP
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-38.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-38.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027239841874688864 | not recorded |
| call | passed | 0.062348345993086696 | not recorded |
| teardown | passed | 0.03909612889401615 | not recorded |

</details>

<a id="case-60"></a>

<details><summary>C60 · PASS · tests/test&#95;random&#95;constrained.py::test&#95;random&#95;backpressure&#95;fill&#95;drain&#95;interleave</summary>

- selftest: false; roles: random; scenario tags: S-BP-FILL-DRAIN
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-46.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-46.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02756564598530531 | not recorded |
| call | passed | 0.023146365070715547 | not recorded |
| teardown | passed | 0.04270292189903557 | not recorded |

</details>

<a id="case-61"></a>

<details><summary>C61 · PASS · tests/test&#95;random&#95;constrained.py::test&#95;random&#95;cacheable&#95;lane0&#95;payload&#95;alignment</summary>

- selftest: false; roles: random; scenario tags: S-CACHE-LANE0-ALIGN, S-WLINE-STORE
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-43.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-43.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027992792893201113 | not recorded |
| call | passed | 0.14396362309344113 | not recorded |
| teardown | passed | 0.03877667221240699 | not recorded |

</details>

<a id="case-62"></a>

<details><summary>C62 · PASS · tests/test&#95;random&#95;constrained.py::test&#95;random&#95;cbo&#95;nonzero&#95;flow&#95;exception&#95;and&#95;waits</summary>

- selftest: false; roles: random; scenario tags: S-CBO-NONZERO-FLOW, S-CBO-WAIT-BOUNDARY, S-EXC-CAPTURE-MAP, S-WB-CBO-PAYLOAD, S-WLINE-CBO-NONZERO
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-48.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-48.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02867821487598121 | not recorded |
| call | passed | 0.2419313050340861 | not recorded |
| teardown | passed | 0.04652618709951639 | not recorded |

</details>

<a id="case-63"></a>

<details><summary>C63 · PASS · tests/test&#95;random&#95;constrained.py::test&#95;random&#95;cbo&#95;zero&#95;flow&#95;payload&#95;and&#95;waits</summary>

- selftest: false; roles: random; scenario tags: S-CBO-WAIT-BOUNDARY, S-CBO-ZERO-FLOW, S-WB-CBO-PAYLOAD, S-WLINE-CBO-ZERO
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-47.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-47.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03490243083797395 | not recorded |
| call | passed | 0.17769253510050476 | not recorded |
| teardown | passed | 0.04417716898024082 | not recorded |

</details>

<a id="case-64"></a>

<details><summary>C64 · PASS · tests/test&#95;random&#95;constrained.py::test&#95;random&#95;deq&#95;credit&#95;ledger</summary>

- selftest: false; roles: random; scenario tags: S-CREDIT-DEQ-BOUNDARY, S-UQREADY-MATCH-MISMATCH, S-VECINACTIVE-PREFIX
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-50.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-50.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02863046806305647 | not recorded |
| call | passed | 0.031144706066697836 | not recorded |
| teardown | passed | 0.45600919891148806 | not recorded |

</details>

<a id="case-65"></a>

<details><summary>C65 · PASS · tests/test&#95;random&#95;constrained.py::test&#95;random&#95;dual&#95;lane&#95;normal&#95;and&#95;uq&#95;replace</summary>

- selftest: false; roles: random; scenario tags: S-LANE1-NORMAL-PAIR, S-LANE1-UQ-ADDR-REPLACE
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-44.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-44.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027789480984210968 | not recorded |
| call | passed | 0.12422807398252189 | not recorded |
| teardown | passed | 0.0380819090642035 | not recorded |

</details>

<a id="case-66"></a>

<details><summary>C66 · PASS · tests/test&#95;random&#95;constrained.py::test&#95;random&#95;forcewrite&#95;valid&#95;cnt&#95;hysteresis</summary>

- selftest: false; roles: random; scenario tags: S-FORCEWRITE-HYSTERESIS, S-FORCEWRITE-RESET-RANGE
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-51.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-51.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027942629996687174 | not recorded |
| call | passed | 0.05844979197718203 | not recorded |
| teardown | passed | 0.04202672094106674 | not recorded |

</details>

<a id="case-67"></a>

<details><summary>C67 · PASS · tests/test&#95;random&#95;constrained.py::test&#95;random&#95;split&#95;cross16&#95;segments</summary>

- selftest: false; roles: random; scenario tags: S-SPLIT-SAME-PAGE, S-SPLIT-UQ-CROSS-PAGE
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-45.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-45.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02917193714529276 | not recorded |
| call | passed | 0.17354536685161293 | not recorded |
| teardown | passed | 0.03769508400000632 | not recorded |

</details>

<a id="case-68"></a>

<details><summary>C68 · PASS · tests/test&#95;random&#95;constrained.py::test&#95;random&#95;uncache&#95;request&#95;and&#95;mmio&#95;backpressure</summary>

- selftest: false; roles: random; scenario tags: S-DOMAIN-CONFORMANCE, S-MMIO-RESP-WB, S-NC-IDRESP-COMPLETE, S-UNCACHE-BACKPRESSURE-HOLD, S-UNCACHE-REQ-FIELDS, S-WB-MMIO-PAYLOAD
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-49.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-49.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03475469397380948 | not recorded |
| call | passed | 0.27921927091665566 | not recorded |
| teardown | passed | 0.038905442925170064 | not recorded |

</details>

<a id="case-69"></a>

<details><summary>C69 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;cache&#95;lane0&#95;gate&#95;ignore</summary>

- selftest: false; roles: —; scenario tags: S-CACHE-LANE0-GATE-IGNORE
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-52.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-52.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.033374276012182236 | not recorded |
| call | passed | 0.12197390594519675 | not recorded |
| teardown | passed | 0.04205254418775439 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 873/873; truncated at capture: false): S-CACHE-LANE0-GATE-IGNORE observations: &#91;{&&#35;x27;data&#95;valid&&#35;x27;: 0, &&#35;x27;addr&#95;valid&&#35;x27;: 0, &&#35;x27;has&#95;exception&&#35;x27;: 0, &&#35;x27;sbuffer&#95;req&&#35;x27;: 1, &&#35;x27;payload&&#35;x27;: &&#35;x27;candidate-match&&#35;x27;}, {&&#35;x27;data&#95;valid&&#35;x27;:  … (see cases.json) … n&&#35;x27;: 1, &&#35;x27;sbuffer&#95;req&&#35;x27;: 1, &&#35;x27;payload&&#35;x27;: &&#35;x27;candidate-match&&#35;x27;}, {&&#35;x27;data&#95;valid&&#35;x27;: 1, &&#35;x27;addr&#95;valid&&#35;x27;: 1, &&#35;x27;has&#95;exception&&#35;x27;: 1, &&#35;x27;sbuffer&#95;req&&#35;x27;: 1, &&#35;x27;payload&&#35;x27;: &&#35;x27;candidate-match&&#35;x27;}&#93;<br>

</details>

<a id="case-70"></a>

<details><summary>C70 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;domain&#95;conformance</summary>

- selftest: false; roles: —; scenario tags: S-DOMAIN-CONFORMANCE
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-69.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-69.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027747165877372026 | not recorded |
| call | passed | 0.21572110103443265 | not recorded |
| teardown | passed | 0.03977180505171418 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 4386/4386; truncated at capture: false): S-DOMAIN-CONFORMANCE records: &#91;{&&#35;x27;field&&#35;x27;: &&#35;x27;memoryType&&#35;x27;, &&#35;x27;value&&#35;x27;: &&#35;x27;000&&#35;x27;, &&#35;x27;source&&#35;x27;: &&#35;x27;PSQ/VSQ candidate producer (R-DOMAIN inferred/open)&&#35;x27;, &&#35;x27;basis&&#35;x27;: &&#35;x27;inferred/open&&#35;x27; … (see cases.json) … SbufferQueue internal ready/empty/entries not exported&&#35;x27;}&#93;<br>gap retained: independent interface contract for memoryType/cboType/mutex/hold/ready fairness is open<br>

</details>

<a id="case-71"></a>

<details><summary>C71 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;exc&#95;capture&#95;map</summary>

- selftest: false; roles: —; scenario tags: S-EXC-CAPTURE-MAP
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-66.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-66.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.028166172094643116 | not recorded |
| call | passed | 0.09484552894718945 | not recorded |
| teardown | passed | 0.4328947518952191 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 70/70; truncated at capture: false): out-of-domain: Uncache path has no denied/corrupt input port (OBS-16)<br>

</details>

<a id="case-72"></a>

<details><summary>C72 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;exc&#95;state3&#95;clear</summary>

- selftest: false; roles: —; scenario tags: S-EXC-STATE3-CLEAR
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-67.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-67.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.028085281839594245 | not recorded |
| call | passed | 0.04942655493505299 | not recorded |
| teardown | passed | 0.037668673088774085 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 123/123; truncated at capture: false): candidate gap retained: uncacheState=3 clear priority observed (0, 0) vs control (1, 1) is inferred/open and not confirmed<br>

</details>

<a id="case-73"></a>

<details><summary>C73 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;idle&#95;path&#95;gates</summary>

- selftest: false; roles: —; scenario tags: S-IDLE-PATH-GATES
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-68.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-68.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027812614105641842 | not recorded |
| call | passed | 0.19357849285006523 | not recorded |
| teardown | passed | 0.038192588835954666 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 99/99; truncated at capture: false): candidate gap retained: hasException not blocking Sbuffer and vecInactive not blocking Uncache/CBO<br>

</details>

<a id="case-74"></a>

<details><summary>C74 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;lane1&#95;normal&#95;pair</summary>

- selftest: false; roles: —; scenario tags: S-LANE1-NORMAL-PAIR
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-53.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-53.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0958718138281256 | not recorded |
| call | passed | 0.1138308069203049 | not recorded |
| teardown | passed | 0.04316653194837272 | not recorded |

</details>

<a id="case-75"></a>

<details><summary>C75 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;lane1&#95;stall&#95;and&#95;order</summary>

- selftest: false; roles: —; scenario tags: S-LANE1-STALL-AND-ORDER
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-54.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-54.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02820433396846056 | not recorded |
| call | passed | 0.07733465195633471 | not recorded |
| teardown | passed | 0.048300025053322315 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 94/94; truncated at capture: false): candidate gaps retained: unalignStall&#95;1 blocking and UQ lane1-path priority are inferred/open<br>

</details>

<a id="case-76"></a>

<details><summary>C76 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;lane1&#95;uq&#95;addr&#95;replace</summary>

- selftest: false; roles: —; scenario tags: S-LANE1-UQ-ADDR-REPLACE
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-55.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-55.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03354194201529026 | not recorded |
| call | passed | 0.072705646045506 | not recorded |
| teardown | passed | 0.04728104802779853 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 83/83; truncated at capture: false): candidate gap retained: UQ address replacement on all lane1 paths is inferred/open<br>

</details>

<a id="case-77"></a>

<details><summary>C77 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;nc&#95;wait&#95;and&#95;stray&#95;idresp</summary>

- selftest: false; roles: —; scenario tags: S-NC-WAIT-AND-STRAY-IDRESP
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-65.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-65.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02750497590750456 | not recorded |
| call | passed | 0.04839517083019018 | not recorded |
| teardown | passed | 0.038614089135080576 | not recorded |

</details>

<a id="case-78"></a>

<details><summary>C78 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;rdatamove&#95;inactive&#95;prefix</summary>

- selftest: false; roles: —; scenario tags: S-RDATAMOVE-INACTIVE-PREFIX
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-62.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-62.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02782096015289426 | not recorded |
| call | passed | 0.09965655882842839 | not recorded |
| teardown | passed | 0.03768453001976013 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 86/86; truncated at capture: false): candidate behavior: lane1 inactive prefix B depends on C or pipelineConnectFireNum&#91;0&#93;<br>

</details>

<a id="case-79"></a>

<details><summary>C79 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;rdatamove&#95;sbuf&#95;enq</summary>

- selftest: false; roles: —; scenario tags: S-RDATAMOVE-SBUF-ENQ
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-61.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-61.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.028195355087518692 | not recorded |
| call | passed | 0.04476886987686157 | not recorded |
| teardown | passed | 0.03901594504714012 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 88/88; truncated at capture: false): enqueue acceptance vs downstream fire timing recorded across single/dual/split/CBO.zero<br>

</details>

<a id="case-80"></a>

<details><summary>C80 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;split&#95;capacity&#95;atomic</summary>

- selftest: false; roles: —; scenario tags: S-SPLIT-CAPACITY-ATOMIC
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-58.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-58.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027943304972723126 | not recorded |
| call | passed | 0.05641492293216288 | not recorded |
| teardown | passed | 0.038835383020341396 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 81/81; truncated at capture: false): observation limit OBS-10: internal dataQueue ready inferred from handshakes only<br>

</details>

<a id="case-81"></a>

<details><summary>C81 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;split&#95;same&#95;page</summary>

- selftest: false; roles: —; scenario tags: S-SPLIT-SAME-PAGE
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-56.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-56.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.033795933006331325 | not recorded |
| call | passed | 0.2795018278993666 | not recorded |
| teardown | passed | 0.039170570904389024 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 78/78; truncated at capture: false): candidate gap retained: UQ mismatch same-page +0x10 fallback is inferred/open<br>

</details>

<a id="case-82"></a>

<details><summary>C82 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;split&#95;uq&#95;cross&#95;page</summary>

- selftest: false; roles: —; scenario tags: S-SPLIT-UQ-CROSS-PAGE
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-57.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-57.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02773621492087841 | not recorded |
| call | passed | 0.056995256105437875 | not recorded |
| teardown | passed | 0.038803857984021306 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 85/85; truncated at capture: false): candidate gap retained: cross-page second-segment identity contract is inferred/open<br>

</details>

<a id="case-83"></a>

<details><summary>C83 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;uncache&#95;entry&#95;gate</summary>

- selftest: false; roles: —; scenario tags: S-UNCACHE-ENTRY-GATE
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-64.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-64.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027573593892157078 | not recorded |
| call | passed | 0.10176855209283531 | not recorded |
| teardown | passed | 0.038693052949383855 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 73/73; truncated at capture: false): candidate gap retained: vecInactive=1 still enters Uncache state1 in RTL<br>

</details>

<a id="case-84"></a>

<details><summary>C84 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;vecinactive&#95;prefix</summary>

- selftest: false; roles: —; scenario tags: S-VECINACTIVE-PREFIX
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-63.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-63.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.027847941033542156 | not recorded |
| call | passed | 0.08507839520461857 | not recorded |
| teardown | passed | 0.037500626873224974 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 77/77; truncated at capture: false): candidate gap retained: vecInactive overlap with Uncache/CBO entries is open<br>

</details>

<a id="case-85"></a>

<details><summary>C85 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;wline&#95;cbo&#95;nonzero</summary>

- selftest: false; roles: —; scenario tags: S-WLINE-CBO-NONZERO
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-60.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-60.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.029173649149015546 | not recorded |
| call | passed | 0.07378642400726676 | not recorded |
| teardown | passed | 0.03860348602756858 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 74/74; truncated at capture: false): observation: non-zero CBO has no Sbuffer write; wline not applicable here<br>

</details>

<a id="case-86"></a>

<details><summary>C86 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;wline&#95;store</summary>

- selftest: false; roles: —; scenario tags: S-WLINE-STORE
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-59.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-59.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.028023044113069773 | not recorded |
| call | passed | 0.05014192289672792 | not recorded |
| teardown | passed | 0.03842652612365782 | not recorded |

</details>

<a id="case-87"></a>

<details><summary>C87 · PASS · tests/test&#95;static&#95;candidate&#95;validation.py::test&#95;static&#95;debuginfo&#95;mmio&#95;decode&#95;legal&#95;memory&#95;types</summary>

- selftest: false; roles: —; scenario tags: S-CBO-NONZERO-FLOW, S-WB-CBO-PAYLOAD
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-72.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-72.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02810225891880691 | not recorded |
| call | passed | 0.09246089612133801 | not recorded |
| teardown | passed | 0.03933051903732121 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 151/151; truncated at capture: false): candidate legal encodings 000/001/010/101/111 writeBack debug decode matches memoryType&#91;1&#93; and isNC bit formula; boundary 011/110 remain out-of-domain<br>

</details>

<a id="case-88"></a>

<details><summary>C88 · PASS · tests/test&#95;static&#95;candidate&#95;validation.py::test&#95;static&#95;exc&#95;concurrent&#95;mmio&#95;and&#95;cbo&#95;writeback&#95;collision</summary>

- selftest: false; roles: —; scenario tags: S-EXC-STATE3-CLEAR, S-WB-CBO-PAYLOAD
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-71.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-71.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.028275850927457213 | not recorded |
| call | passed | 0.03033525194041431 | not recorded |
| teardown | passed | 0.03964172396808863 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 202/202; truncated at capture: false): candidate behavior observed: simultaneous uncacheState4 + cboState5 writeBack emits one shared writeBack and both FSMs return idle; concurrent legal domain and payload ownership remain open/unconfirmed<br>

</details>

<a id="case-89"></a>

<details><summary>C89 · PASS · tests/test&#95;static&#95;candidate&#95;validation.py::test&#95;static&#95;uncache&#95;id&#95;truncates&#95;flags&#95;across&#95;sequential&#95;requests</summary>

- selftest: false; roles: —; scenario tags: S-UNCACHE-REQ-FIELDS
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-73.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-73.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.029621704947203398 | not recorded |
| call | passed | 0.027339889900758862 | not recorded |
| teardown | passed | 0.038071796065196395 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 209/209; truncated at capture: false): candidate behavior observed: sequential NC requests with same value 0x2A and different flags both emit id 0x2A; single uncache FSM forbids two in-flight requests; UncacheBuffer id contract OBS-03 remains open<br>

</details>

<a id="case-90"></a>

<details><summary>C90 · PASS · tests/test&#95;static&#95;candidate&#95;validation.py::test&#95;static&#95;wb&#95;hold&#95;cbo&#95;exception&#95;clears&#95;on&#95;second&#95;wait&#95;cycle</summary>

- selftest: false; roles: —; scenario tags: S-WB-CBO-PAYLOAD
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230
- Waveform: [results/20261226T020406Z-d04013bb/waveforms/main/dut-70.fst](../results/20261226T020406Z-d04013bb/waveforms/main/dut-70.fst); DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09799319389276206 | not recorded |
| call | passed | 0.02562217111699283 | not recorded |
| teardown | passed | 0.03860786696895957 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 131/131; truncated at capture: false): candidate behavior observed: CBO state5 ready=0 second cycle clears exceptionVec&#95;19/7; R-WB-HOLD contract remains open/unconfirmed<br>

</details>

<a id="case-91"></a>

<details><summary>C91 · PASS · tests/test&#95;transaction&#95;api&#95;selftest.py::test&#95;transaction&#95;api&#95;cbo&#95;offer&#95;accept&#95;response&#95;complete</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02871275693178177 | not recorded |
| call | passed | 0.014620284084230661 | not recorded |
| teardown | passed | 0.030737567925825715 | not recorded |

</details>

<a id="case-92"></a>

<details><summary>C92 · PASS · tests/test&#95;transaction&#95;api&#95;selftest.py::test&#95;transaction&#95;api&#95;deq&#95;boundary&#95;and&#95;uq&#95;ready</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02669343608431518 | not recorded |
| call | passed | 0.007771647069603205 | not recorded |
| teardown | passed | 0.030086440034210682 | not recorded |

</details>

<a id="case-93"></a>

<details><summary>C93 · PASS · tests/test&#95;transaction&#95;api&#95;selftest.py::test&#95;transaction&#95;api&#95;finish&#95;rejects&#95;unsettled&#95;and&#95;reset&#95;cancels</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026656690053641796 | not recorded |
| call | passed | 0.016508620930835605 | not recorded |
| teardown | passed | 0.03155708312988281 | not recorded |

</details>

<a id="case-94"></a>

<details><summary>C94 · PASS · tests/test&#95;transaction&#95;api&#95;selftest.py::test&#95;transaction&#95;api&#95;mmio&#95;response&#95;writeback</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02668548794463277 | not recorded |
| call | passed | 0.015060645993798971 | not recorded |
| teardown | passed | 0.0312689458951354 | not recorded |

</details>

<a id="case-95"></a>

<details><summary>C95 · PASS · tests/test&#95;transaction&#95;api&#95;selftest.py::test&#95;transaction&#95;api&#95;nc&#95;offer&#95;accept&#95;response&#95;complete</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.026050997199490666 | not recorded |
| call | passed | 0.01210872596129775 | not recorded |
| teardown | passed | 0.02975301188416779 | not recorded |

</details>

<a id="case-96"></a>

<details><summary>C96 · PASS · tests/test&#95;transaction&#95;api&#95;selftest.py::test&#95;transaction&#95;api&#95;store&#95;offer&#95;accept&#95;complete</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 636817; effective native seed: not proved by receipt.
- Native DUT: class: DUTDeqModule; source: /home/piyan/XS/workspace/output/task-000039/workspace/ut&#95;project/dut/DeqModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: 1cd878ad11ddff228547381e6f28a3ce49b044985b2b3b5ba52469d8ba21b230

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02615490392781794 | not recorded |
| call | passed | 0.011366446036845446 | not recorded |
| teardown | passed | 0.029796574031934142 | not recorded |

</details>

<a id="case-97"></a>

<details><summary>C97 · PASS · tests/test&#95;transaction&#95;api&#95;selftest.py::test&#95;transaction&#95;domain&#95;and&#95;controls&#95;validation</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0001658101100474596 | not recorded |
| call | passed | 0.0010006409138441086 | not recorded |
| teardown | passed | 0.00011594616807997227 | not recorded |

</details>

### Run provenance and original artifacts

- Recorded runtime: python: /home/piyan/.venvs/ucagent/bin/python; toffee&#95;module: /home/piyan/.venvs/ucagent/lib/python3.12/site-packages/toffee/&#95;&#95;init&#95;&#95;.py; toffee&#95;version: 2.4.1; xcomm&#95;version: 2.1.0
- Recorded selection: keyword: ; markers: ; targets: tests
- Recorded exit code: 0 (not a hardware verdict)
- Source-map identity: files: 50; sha256: 3e5192d322d48c300f95548e2e679e4aae210d367a0ded1dfb50cf3bd9f8f259
- Receipt signature: 7dc3672d3a5e1a96dc8570795194bba1698a7ed63ee3ba4cbe614d194f33419a

The receipt and manifest retain source hashes and build identities. Equal requested or declared seeds do not establish identical native stimulus across versions.

- [results/20261226T020406Z-d04013bb/cases.json](../results/20261226T020406Z-d04013bb/cases.json)
- [results/20261226T020406Z-d04013bb/junit.xml](../results/20261226T020406Z-d04013bb/junit.xml)
- [results/20261226T020406Z-d04013bb/manifest.json](../results/20261226T020406Z-d04013bb/manifest.json)
- [results/20261226T020406Z-d04013bb/receipt.json](../results/20261226T020406Z-d04013bb/receipt.json)
- [results/20261226T020406Z-d04013bb/stderr.log](../results/20261226T020406Z-d04013bb/stderr.log)
- [results/20261226T020406Z-d04013bb/stdout.log](../results/20261226T020406Z-d04013bb/stdout.log)

<!-- toffee-ut-summary:end -->
