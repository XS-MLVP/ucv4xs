
# Verification report

## 当前结论（人工说明，位于自动生成摘要块之外）

本次按完整配置范围完成 Uncache Toffee UT 验证交付。当前有效完整运行为 `results/20261225T135011Z-929fa5f5`（full_selection=true，requested seed=498874，构建 DUTUncache build_id `3f6bd6e008f86fde8fa62acadeae3093b81d9624e16e33a5ce28af7adc38e1`）。共执行 87 个 pytest 节点：功能候选 43 个（39 PASS / 4 FAIL），设施自检 44 个（44 PASS）。设施自检全部通过，无设施错误；4 个 FAIL 均为真实执行的功能候选断言失败，保留原始判定，未改 RTL、未应用修复建议、未复验。

- 失败节点与在册缺陷报告一一对应（均为 open / unconfirmed；需求 basis 为 inferred，输入盘点无 confirmed 独立文档）：
  - `tests/test_scenarios.py::test_s_flush_tag_mismatch` → [BUG-001-CASE-003](bugs/open/BUG-001-CASE-003-tag-mismatch-leaks-forward-mask-data/report.md)（首错 tests/test_scenarios.py:1496，assert fwd.forward_mask == 0，实测 255）
  - `tests/test_scenarios.py::test_s_forward_tag_mismatch` → [BUG-001-CASE-004](bugs/open/BUG-001-CASE-004-forward-tag-mismatch-leaks-forward-mask-data/report.md)（首错 tests/test_scenarios.py:1680，assert fwd.forward_mask == 0，实测 255）
  - `tests/test_scenarios.py::test_s_forward_s1kill` → [BUG-002-CASE-002](bugs/open/BUG-002-CASE-002-s1kill-does-not-suppress-forward-response/report.md)（首错 tests/test_scenarios.py:1737，assert fwd_kill.forward_mask == 0，实测 255）
  - `tests/test_scenarios.py::test_s_wfi_pending` → [BUG-003-CASE-002](bugs/open/BUG-003-CASE-002-wfi-safe-asserts-with-unsettled-entry/report.md)（首错 tests/test_scenarios.py:1882，assert waitreturn_safe == 0，实测 1）
- 覆盖：功能覆盖要求并已采集，`results/20261225T135011Z-929fa5f5/functional-coverage.json` 顶层 coverage=100.0、covered=true，12 个正式组全部 covered=true、goal_met=true；原生覆盖要求并已采集与复核，line/branch/toggle 有效覆盖率均 100.00%（86 line、2 branch、18 toggle 为 justified，0 optional gap），审阅绑定当前全量，review state=complete。
- 已知 gap 与未证明范围：全部 14 条 requirement 均为 inferred/open；deferred 与 out-of-domain 场景保持不计通过（S-IDRESP-NC-GAP、S-LSQRESP-FIELDS-GAP、S-RESET-IDLE/INFLIGHT/REQVALID、S-LEGAL-BOUNDARY、S-LEGAL-OOD-ISOLATED、S-TLRESP-OOD-SOURCE 及静态候选残余）；父级行为（RERI 消费、WFI 顶层控制、flush 全局重定向、TL 下游响应合法性、loadunit 消费时序、difftest）未由本层证明。4 个 FAIL 的根因/需求合同尚无独立来源确认，分类保持 unconfirmed。
- 交付与验收边界：本轮交付的是验证报告与逐例缺陷报告，不等同于硬件验收通过；当前整体判定保持 FAIL。下一步需设计/接口负责人确认 Q-FLUSH/Q-FORWARD/Q-WFI 独立合同，评估并应用候选修复（各报告第 10 节均标注“候选，未应用／未复验”），修后按报告第 11 节的预期与相邻对照复跑原节点；验证侧可继续补齐 deferred/观察缺口所需的外部合同与观察路径。




<!-- toffee-ut-summary:start -->

## ToffeeUT result

**Delivery status: FAIL**

- Run: [results/20261225T135011Z-929fa5f5](../results/20261225T135011Z-929fa5f5)
- Full selection: true; requested seed: 498874
- Full machine evidence: [delivery-summary.json](delivery-summary.json)

Counts are exact pytest nodeids. Non-selftest means functional-candidate selection, not proof of implementation or checking. Exit code 0 and coverage hits are not hardware PASS.

| Case population | Total | Raw outcomes |
|---|---:|---|
| all | 87 | FAIL: 4; PASS: 83 |
| functional | 43 | FAIL: 4; PASS: 39 |
| selftest | 44 | PASS: 44 |

### Scope and evidence gaps

- Unconfirmed requirements: Q-DUT-IDENTITY, Q-REQ-ACCEPT, Q-REQ-MERGE, Q-REQ-IDRESP, Q-TL-ISSUE, Q-OUTSTANDING, Q-TL-RESP, Q-LSQ-RESP, Q-FLUSH, Q-FORWARD, Q-WFI, Q-RERI, Q-RESET, Q-LEGAL
- Scope exclusions: S-IDRESP-NC-GAP, S-TLRESP-OOD-SOURCE, S-LSQRESP-FIELDS-GAP, S-RESET-IDLE, S-RESET-INFLIGHT, S-RESET-REQVALID, S-LEGAL-BOUNDARY, S-LEGAL-OOD-ISOLATED, static:S-DRAIN-1, static:S-WFI-PENDING, static:S-FWD-KILL, static:S-FWD-STALE, static:S-RESET-IDRESP, static:S-RESET-STATE, static:S-EMPTY-FALLTHROUGH
- Static candidates: id: S-DRAIN-1; source: Uncache/Uncache.scala; status: unconfirmed, id: S-WFI-PENDING; source: Uncache/Uncache.scala; status: unconfirmed, id: S-WFI-INFLIGHT; source: Uncache/Uncache.scala; status: ruled-out, id: S-FWD-KILL; source: Uncache/Uncache.scala; status: unconfirmed, id: S-FWD-STALE; source: Uncache/Uncache.scala; status: unconfirmed, id: S-RESET-IDRESP; source: Uncache/Uncache.scala; status: out-of-domain, id: S-RESET-STATE; source: Uncache/Uncache.scala; status: out-of-domain, id: S-EMPTY-FALLTHROUGH; source: Uncache/Uncache.scala; status: out-of-domain

Functional coverage target met: true. Native coverage required: true; review state: complete.

| Native metric | Collection | Hit / found | Zero points | Raw | Effective | Justified | Optional gaps | Target |
|---|---|---:|---:|---:|---:|---:|---:|---|
| line | collected | 1095 / 1181 | 86 | 92.72% | 100.00% | 86 | 0 | 99% (met) |
| branch | collected | 284 / 286 | 2 | 99.30% | 100.00% | 2 | 0 | 99% (met) |
| toggle | collected | 10699 / 10717 | 18 | 99.83% | 100.00% | 18 | 0 | 90% (met) |

Coverage artifacts: [/home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/results/20261225T135011Z-929fa5f5/functional-coverage.json](../results/20261225T135011Z-929fa5f5/functional-coverage.json); [/home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/results/20261225T135011Z-929fa5f5/coverage.html](../results/20261225T135011Z-929fa5f5/coverage.html); [/home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/results/20261225T135011Z-929fa5f5/native/3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1/coverage.dat](../results/20261225T135011Z-929fa5f5/native/3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1/coverage.dat)

### Scenario-to-case traceability

Each row is a planned contract. Matches are non-selftest cases with a tagged, passed/failed call phase, not proof of native execution or field checking. Raw outcomes are not requirement verdicts; rows can share nodeids.

Maintained contracts: [design](spec/design/Uncache.md); [verification](spec/verification/Uncache.md); [manual reviews](reviews).

| Scenario | Requirement / basis | Source | Scope / reason | Call-phase cases | Raw outcomes |
|---|---|---|---|---|---|
| S-ACCEPT-CONFLICT-REJECT | Q-REQ-ACCEPT / inferred | [Uncache/Uncache.scala&#35;L258-L264,L346-L391; Uncache/skidBufferConnect&#95;1.sv&#35;L84-L91](../../Uncache/Uncache.scala#L258-L264%2CL346-L391%3B%20Uncache%2FskidBufferConnect_1.sv%23L84-L91) | active | [C53](#case-53) | PASS: 1 |
| S-ACCEPT-SINGLE | Q-REQ-ACCEPT / inferred | [Uncache/Uncache.scala&#35;L258-L264,L346-L391; Uncache/skidBufferConnect&#95;1.sv&#35;L84-L91](../../Uncache/Uncache.scala#L258-L264%2CL346-L391%3B%20Uncache%2FskidBufferConnect_1.sv%23L84-L91) | active | [C15](#case-15), [C16](#case-16) | PASS: 2 |
| S-ACCEPT-SKID-BACKPRESSURE | Q-REQ-ACCEPT / inferred | [Uncache/Uncache.scala&#35;L258-L264,L346-L391; Uncache/skidBufferConnect&#95;1.sv&#35;L84-L91](../../Uncache/Uncache.scala#L258-L264%2CL346-L391%3B%20Uncache%2FskidBufferConnect_1.sv%23L84-L91) | active | [C54](#case-54), [C77](#case-77) | PASS: 2 |
| S-DUT-IDENTITY | Q-DUT-IDENTITY / inferred | [Uncache/design&#95;&#95;uncache.md&#35;切分与硬件绑定](../../Uncache/design__uncache.md#%E5%88%87%E5%88%86%E4%B8%8E%E7%A1%AC%E4%BB%B6%E7%BB%91%E5%AE%9A) | active | [C56](#case-56) | PASS: 1 |
| S-FLUSH-EXPLICIT | Q-FLUSH / inferred | [Uncache/Uncache.scala&#35;L244-L264,L369-L373,L510-L512](../../Uncache/Uncache.scala#L244-L264%2CL369-L373%2CL510-L512) | active | [C57](#case-57) | PASS: 1 |
| S-FLUSH-TAG-MISMATCH | Q-FLUSH / inferred | [Uncache/Uncache.scala&#35;L244-L264,L369-L373,L510-L512](../../Uncache/Uncache.scala#L244-L264%2CL369-L373%2CL510-L512) | active | [C58](#case-58) | FAIL: 1 |
| S-FORWARD-CROSS-MASK | Q-FORWARD / inferred | [Uncache/Uncache.scala&#35;L522-L592](../../Uncache/Uncache.scala#L522-L592) | active | [C44](#case-44), [C59](#case-59), [C55](#case-55) | PASS: 3 |
| S-FORWARD-HIT-PARTIAL | Q-FORWARD / inferred | [Uncache/Uncache.scala&#35;L522-L592](../../Uncache/Uncache.scala#L522-L592) | active | [C45](#case-45), [C60](#case-60), [C55](#case-55), [C80](#case-80) | PASS: 4 |
| S-FORWARD-MISS | Q-FORWARD / inferred | [Uncache/Uncache.scala&#35;L522-L592](../../Uncache/Uncache.scala#L522-L592) | active | [C61](#case-61) | PASS: 1 |
| S-FORWARD-S1KILL | Q-FORWARD / inferred | [Uncache/Uncache.scala&#35;L522-L592](../../Uncache/Uncache.scala#L522-L592) | active | [C62](#case-62) | FAIL: 1 |
| S-FORWARD-TAG-MISMATCH | Q-FORWARD / inferred | [Uncache/Uncache.scala&#35;L522-L592](../../Uncache/Uncache.scala#L522-L592) | active | [C63](#case-63) | FAIL: 1 |
| S-IDRESP-ALLOC-MERGE | Q-REQ-IDRESP / inferred | [Uncache/Uncache.scala&#35;L386-L391](../../Uncache/Uncache.scala#L386-L391) | active | [C46](#case-46), [C64](#case-64), [C52](#case-52) | PASS: 3 |
| S-IDRESP-NC-GAP | Q-REQ-IDRESP / inferred | [Uncache/Uncache.scala&#35;L386-L391](../../Uncache/Uncache.scala#L386-L391) | deferred / OBS-IDRESP-NC：生成 RTL 未导出 io&#95;lsq&#95;idResp&#95;bits&#95;nc，且缺少独立消费者合同与观察路径；关闭条件为确认字段语义并新增观察或确认不适用，承接方 LSQ 接口负责人。 | No matching call-phase candidates recorded | — |
| S-ISSUE-FIELDS | Q-TL-ISSUE / inferred | [Uncache/Uncache.scala&#35;L405-L450](../../Uncache/Uncache.scala#L405-L450) | active | [C47](#case-47), [C65](#case-65) | PASS: 2 |
| S-ISSUE-SAME-BLOCK-WAIT | Q-TL-ISSUE / inferred | [Uncache/Uncache.scala&#35;L405-L450](../../Uncache/Uncache.scala#L405-L450) | active | [C66](#case-66) | PASS: 1 |
| S-ISSUE-STATE-EXCLUDE | Q-TL-ISSUE / inferred | [Uncache/Uncache.scala&#35;L405-L450](../../Uncache/Uncache.scala#L405-L450) | active | [C67](#case-67) | PASS: 1 |
| S-LEGAL-BOUNDARY | Q-LEGAL / open | [pending-producer-contract](../../pending-producer-contract) | deferred / Q-LEGAL open：LSQ 合法 cmd/mask/地址与保持协议、TL 下游 D 响应单拍/source 约束、loadunit forward 时序合同缺失；关闭条件为取得各接口生产者合同后逐条核对，承接方 LSQ/内存/loadunit 接口负责人。 | No matching call-phase candidates recorded | — |
| S-LEGAL-OOD-ISOLATED | Q-LEGAL / open | [pending-producer-contract](../../pending-producer-contract) | out-of-domain / Q-LEGAL open：非 XRD/XWR cmd、非连续对齐 mask、非在途 source 响应、复位期 req.valid=1 在生产者合同确认前属于域外，由 LSQ/TL/loadunit 接口合同承接。 | No matching call-phase candidates recorded | — |
| S-LSQRESP-FIELDS-GAP | Q-LSQ-RESP / inferred | [Uncache/Uncache.scala&#35;L113-L130,L467-L503](../../Uncache/Uncache.scala#L113-L130%2CL467-L503) | deferred / OBS-RESP-FIELDS：生成 RTL 未导出 nc/miss/replay/tag&#95;error，缺少独立消费者合同与观察路径；关闭条件为确认字段是否被消费并新增观察或确认不适用，承接方 LSQ 接口负责人。 | No matching call-phase candidates recorded | — |
| S-LSQRESP-ORDER-BACKPRESSURE | Q-LSQ-RESP / inferred | [Uncache/Uncache.scala&#35;L113-L130,L467-L503](../../Uncache/Uncache.scala#L113-L130%2CL467-L503) | active | [C48](#case-48), [C68](#case-68) | PASS: 2 |
| S-LSQRESP-REUSE | Q-LSQ-RESP / inferred | [Uncache/Uncache.scala&#35;L113-L130,L467-L503](../../Uncache/Uncache.scala#L113-L130%2CL467-L503) | active | [C69](#case-69) | PASS: 1 |
| S-MERGE-BUSY-ALLOC-WAITSAME | Q-REQ-MERGE / inferred | [Uncache/Uncache.scala&#35;L35-L41,L88-L98,L283-L309,L350-L384](../../Uncache/Uncache.scala#L35-L41%2CL88-L98%2CL283-L309%2CL350-L384) | active | [C70](#case-70), [C80](#case-80) | PASS: 2 |
| S-MERGE-COMPAT | Q-REQ-MERGE / inferred | [Uncache/Uncache.scala&#35;L35-L41,L88-L98,L283-L309,L350-L384](../../Uncache/Uncache.scala#L35-L41%2CL88-L98%2CL283-L309%2CL350-L384) | active | [C49](#case-49), [C71](#case-71), [C55](#case-55) | PASS: 3 |
| S-MERGE-INCOMPATIBLE | Q-REQ-MERGE / inferred | [Uncache/Uncache.scala&#35;L35-L41,L88-L98,L283-L309,L350-L384](../../Uncache/Uncache.scala#L35-L41%2CL88-L98%2CL283-L309%2CL350-L384) | active | [C50](#case-50), [C72](#case-72) | PASS: 2 |
| S-OUTSTANDING-CONCURRENT | Q-OUTSTANDING / inferred | [Uncache/Uncache.scala&#35;L315-L331,L408](../../Uncache/Uncache.scala#L315-L331%2CL408) | active | [C51](#case-51), [C73](#case-73) | PASS: 2 |
| S-OUTSTANDING-SERIAL | Q-OUTSTANDING / inferred | [Uncache/Uncache.scala&#35;L315-L331,L408](../../Uncache/Uncache.scala#L315-L331%2CL408) | active | [C74](#case-74) | PASS: 1 |
| S-RERI-NO-EVENT | Q-RERI / inferred | [Uncache/Uncache.scala&#35;L484-L490](../../Uncache/Uncache.scala#L484-L490) | active | [C75](#case-75) | PASS: 1 |
| S-RERI-STORE-ERROR | Q-RERI / inferred | [Uncache/Uncache.scala&#35;L484-L490](../../Uncache/Uncache.scala#L484-L490) | active | [C76](#case-76) | PASS: 1 |
| S-RESET-IDLE | Q-RESET / open | [Uncache/Uncache.sv&#35;L3458-L3543,L2272-L3252; Uncache/skidBufferConnect&#95;1.sv&#35;L85-L104](../../Uncache/Uncache.sv#L3458-L3543%2CL2272-L3252%3B%20Uncache%2FskidBufferConnect_1.sv%23L85-L104) | deferred / Q-RESET open：缺少独立复位合同（异步生效/释放相位、无复位 payload 初值、释放后首拍受理条件未确认）；关闭条件为负责人确认合同后补动态比较，承接方设计/接口负责人。 | No matching call-phase candidates recorded | — |
| S-RESET-INFLIGHT | Q-RESET / open | [Uncache/Uncache.sv&#35;L3458-L3543,L2272-L3252; Uncache/skidBufferConnect&#95;1.sv&#35;L85-L104](../../Uncache/Uncache.sv#L3458-L3543%2CL2272-L3252%3B%20Uncache%2FskidBufferConnect_1.sv%23L85-L104) | deferred / Q-RESET open：在途/已接受请求的复位取消语义与复位生效/释放时序未确认；需负责人提供独立复位合同，承接方设计/接口负责人。 | No matching call-phase candidates recorded | — |
| S-RESET-REQVALID | Q-RESET / open | [Uncache/Uncache.sv&#35;L3458-L3543,L2272-L3252; Uncache/skidBufferConnect&#95;1.sv&#35;L85-L104](../../Uncache/Uncache.sv#L3458-L3543%2CL2272-L3252%3B%20Uncache%2FskidBufferConnect_1.sv%23L85-L104) | deferred / Q-RESET/Q-LEGAL open：复位期间 req.valid 是否允许及无复位 entries/idResp 寄存器写入边界未确认；关闭条件为取得生产者/设计合同，承接方 LSQ/设计负责人。 | No matching call-phase candidates recorded | — |
| S-TLRESP-DATA-NORMAL | Q-TL-RESP / inferred | [Uncache/Uncache.scala&#35;L100-L106,L467-L483](../../Uncache/Uncache.scala#L100-L106%2CL467-L483) | active | [C15](#case-15), [C16](#case-16) | PASS: 2 |
| S-TLRESP-ERRORS | Q-TL-RESP / inferred | [Uncache/Uncache.scala&#35;L100-L106,L467-L483](../../Uncache/Uncache.scala#L100-L106%2CL467-L483) | active | [C78](#case-78) | PASS: 1 |
| S-TLRESP-OOD-SOURCE | Q-TL-RESP / inferred | [Uncache/Uncache.scala&#35;L100-L106,L467-L483](../../Uncache/Uncache.scala#L100-L106%2CL467-L483) | out-of-domain / Q-LEGAL open：非在途 source 的 D 响应不在候选合法域内；需下游内存/LSQ 接口负责人确认合法响应对应关系，由生产者合同承接。 | No matching call-phase candidates recorded | — |
| S-TLRESP-WAITSAME-CLEAR | Q-TL-RESP / inferred | [Uncache/Uncache.scala&#35;L100-L106,L467-L483](../../Uncache/Uncache.scala#L100-L106%2CL467-L483) | active | [C79](#case-79) | PASS: 1 |
| S-WFI-IDLE | Q-WFI / inferred | [Uncache/Uncache.scala&#35;L241,L442,L474,L492](../../Uncache/Uncache.scala#L241%2CL442%2CL474%2CL492) | active | [C81](#case-81) | PASS: 1 |
| S-WFI-PENDING | Q-WFI / inferred | [Uncache/Uncache.scala&#35;L241,L442,L474,L492](../../Uncache/Uncache.scala#L241%2CL442%2CL474%2CL492) | active | [C82](#case-82) | FAIL: 1 |
| S-WFI-RELEASE | Q-WFI / inferred | [Uncache/Uncache.scala&#35;L241,L442,L474,L492](../../Uncache/Uncache.scala#L241%2CL442%2CL474%2CL492) | active | [C83](#case-83) | PASS: 1 |

### Bug / issue records

Failed case count: 4. Current-run issue record count: 4. Independent root-cause count: not established. Each current failure needs its own CASE report.

BUG numbers group suspected-related cases; sharing a BUG number is not a root-cause claim and is not an independent root-cause count. Each current failing nodeid owns one open CASE report.

| Maintained issue | BUG / CASE | Classification | State | Source requirement | Cases |
|---|---|---|---|---|---|
| [docs/bugs/open/BUG-001-CASE-003-tag-mismatch-leaks-forward-mask-data/report.md](bugs/open/BUG-001-CASE-003-tag-mismatch-leaks-forward-mask-data/report.md) | 001 / 003 | unconfirmed | open | Q-FLUSH | [C58](#case-58) |
| [docs/bugs/open/BUG-001-CASE-004-forward-tag-mismatch-leaks-forward-mask-data/report.md](bugs/open/BUG-001-CASE-004-forward-tag-mismatch-leaks-forward-mask-data/report.md) | 001 / 004 | unconfirmed | open | Q-FORWARD | [C63](#case-63) |
| [docs/bugs/open/BUG-002-CASE-002-s1kill-does-not-suppress-forward-response/report.md](bugs/open/BUG-002-CASE-002-s1kill-does-not-suppress-forward-response/report.md) | 002 / 002 | unconfirmed | open | Q-FORWARD | [C62](#case-62) |
| [docs/bugs/open/BUG-003-CASE-002-wfi-safe-asserts-with-unsettled-entry/report.md](bugs/open/BUG-003-CASE-002-wfi-safe-asserts-with-unsettled-entry/report.md) | 003 / 002 | unconfirmed | open | Q-WFI | [C82](#case-82) |

### Detailed cases

Look up the exact nodeid in [cases.json](../results/20261225T135011Z-929fa5f5/cases.json) for full phase fields, capture text and truncation counts. Scenario tags refer to the planned contracts above. Implementation status, accepted stimulus, actual comparisons and per-UID completion are not established by this run receipt. Captured messages are not parsed into comparisons, completion or effective seed evidence. Waveform links do not prove analysis or continued file availability.

<a id="case-1"></a>

<details><summary>C1 · PASS · tests/test&#95;api&#95;basic.py::test&#95;finish&#95;reports&#95;outstanding&#95;obligation</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 498874; effective native seed: not proved by receipt.
- Native DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.043463118840008974 | not recorded |
| call | passed | 0.013239993946626782 | not recorded |
| teardown | passed | 0.06641345797106624 | not recorded |

</details>

<a id="case-2"></a>

<details><summary>C2 · PASS · tests/test&#95;api&#95;basic.py::test&#95;illegal&#95;request&#95;domain&#95;rejected&#91;addr-281474976710656&#93;</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.000181928975507617 | not recorded |
| call | passed | 0.0001438870094716549 | not recorded |
| teardown | passed | 0.0001106651034206152 | not recorded |

</details>

<a id="case-3"></a>

<details><summary>C3 · PASS · tests/test&#95;api&#95;basic.py::test&#95;illegal&#95;request&#95;domain&#95;rejected&#91;addr-True&#93;</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00019094510935246944 | not recorded |
| call | passed | 0.00013915100134909153 | not recorded |
| teardown | passed | 0.00011706002987921238 | not recorded |

</details>

<a id="case-4"></a>

<details><summary>C4 · PASS · tests/test&#95;api&#95;basic.py::test&#95;illegal&#95;request&#95;domain&#95;rejected&#91;cmd--1&#93;</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00019161496311426163 | not recorded |
| call | passed | 0.00014270609244704247 | not recorded |
| teardown | passed | 0.00011370214633643627 | not recorded |

</details>

<a id="case-5"></a>

<details><summary>C5 · PASS · tests/test&#95;api&#95;basic.py::test&#95;illegal&#95;request&#95;domain&#95;rejected&#91;cmd-2&#93;</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00023410096764564514 | not recorded |
| call | passed | 0.00015196390450000763 | not recorded |
| teardown | passed | 0.0001240761484950781 | not recorded |

</details>

<a id="case-6"></a>

<details><summary>C6 · PASS · tests/test&#95;api&#95;basic.py::test&#95;illegal&#95;request&#95;domain&#95;rejected&#91;data-18446744073709551616&#93;</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00017897295765578747 | not recorded |
| call | passed | 0.000130730913951993 | not recorded |
| teardown | passed | 0.00010897009633481503 | not recorded |

</details>

<a id="case-7"></a>

<details><summary>C7 · PASS · tests/test&#95;api&#95;basic.py::test&#95;illegal&#95;request&#95;domain&#95;rejected&#91;id-128&#93;</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00017853407189249992 | not recorded |
| call | passed | 0.00012909597717225552 | not recorded |
| teardown | passed | 0.00010829907841980457 | not recorded |

</details>

<a id="case-8"></a>

<details><summary>C8 · PASS · tests/test&#95;api&#95;basic.py::test&#95;illegal&#95;request&#95;domain&#95;rejected&#91;mask-0&#93;</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00019473815336823463 | not recorded |
| call | passed | 0.00013605202548205853 | not recorded |
| teardown | passed | 0.00010892795398831367 | not recorded |

</details>

<a id="case-9"></a>

<details><summary>C9 · PASS · tests/test&#95;api&#95;basic.py::test&#95;illegal&#95;request&#95;domain&#95;rejected&#91;mask-5&#93;</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00020454288460314274 | not recorded |
| call | passed | 0.00014296011067926884 | not recorded |
| teardown | passed | 0.0001118839718401432 | not recorded |

</details>

<a id="case-10"></a>

<details><summary>C10 · PASS · tests/test&#95;api&#95;basic.py::test&#95;illegal&#95;request&#95;domain&#95;rejected&#91;mask-7&#93;</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00020127813331782818 | not recorded |
| call | passed | 0.00013670301996171474 | not recorded |
| teardown | passed | 0.00011220504529774189 | not recorded |

</details>

<a id="case-11"></a>

<details><summary>C11 · PASS · tests/test&#95;api&#95;basic.py::test&#95;illegal&#95;request&#95;domain&#95;rejected&#91;memBackTypeMM--1&#93;</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0001862619537860155 | not recorded |
| call | passed | 0.00013375305570662022 | not recorded |
| teardown | passed | 0.00011021201498806477 | not recorded |

</details>

<a id="case-12"></a>

<details><summary>C12 · PASS · tests/test&#95;api&#95;basic.py::test&#95;illegal&#95;request&#95;domain&#95;rejected&#91;nc-2&#93;</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.000334535026922822 | not recorded |
| call | passed | 0.0001330061350017786 | not recorded |
| teardown | passed | 0.0001269050408154726 | not recorded |

</details>

<a id="case-13"></a>

<details><summary>C13 · PASS · tests/test&#95;api&#95;basic.py::test&#95;illegal&#95;request&#95;domain&#95;rejected&#91;vaddr-1125899906842624&#93;</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0001843899954110384 | not recorded |
| call | passed | 0.00013970118016004562 | not recorded |
| teardown | passed | 0.00011275219731032848 | not recorded |

</details>

<a id="case-14"></a>

<details><summary>C14 · PASS · tests/test&#95;api&#95;basic.py::test&#95;minimal&#95;legal&#95;requests&#95;and&#95;mapping&#95;roundtrip</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00034584105014801025 | not recorded |
| call | passed | 0.0002003468107432127 | not recorded |
| teardown | passed | 0.00020261318422853947 | not recorded |

</details>

<a id="case-15"></a>

<details><summary>C15 · PASS · tests/test&#95;api&#95;basic.py::test&#95;minimal&#95;load&#95;transaction&#95;api&#95;phases</summary>

- selftest: false; roles: api; scenario tags: S-ACCEPT-SINGLE, S-TLRESP-DATA-NORMAL
- declared_native_seed: 498874; effective native seed: not proved by receipt.
- Native DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
- Waveform: [results/20261225T135011Z-929fa5f5/waveforms/main/dut-0.fst](../results/20261225T135011Z-929fa5f5/waveforms/main/dut-0.fst); DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.05887191416695714 | not recorded |
| call | passed | 0.016396587947383523 | not recorded |
| teardown | passed | 0.07484016893431544 | not recorded |

</details>

<a id="case-16"></a>

<details><summary>C16 · PASS · tests/test&#95;api&#95;basic.py::test&#95;minimal&#95;store&#95;transaction&#95;api&#95;phases</summary>

- selftest: false; roles: api; scenario tags: S-ACCEPT-SINGLE, S-TLRESP-DATA-NORMAL
- declared_native_seed: 498874; effective native seed: not proved by receipt.
- Native DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
- Waveform: [results/20261225T135011Z-929fa5f5/waveforms/main/dut-1.fst](../results/20261225T135011Z-929fa5f5/waveforms/main/dut-1.fst); DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.04224095097742975 | not recorded |
| call | passed | 0.016241519944742322 | not recorded |
| teardown | passed | 0.07240734691731632 | not recorded |

</details>

<a id="case-17"></a>

<details><summary>C17 · PASS · tests/test&#95;api&#95;basic.py::test&#95;response&#95;wait&#95;timeout&#95;is&#95;bounded</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 498874; effective native seed: not proved by receipt.
- Native DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.04115189611911774 | not recorded |
| call | passed | 0.009993053041398525 | not recorded |
| teardown | passed | 0.06454955018125474 | not recorded |

</details>

<a id="case-18"></a>

<details><summary>C18 · PASS · tests/test&#95;api&#95;basic.py::test&#95;tl&#95;d&#95;and&#95;forward&#95;contract&#95;validation</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 9.422795847058296e-05 | not recorded |
| call | passed | 0.00022602896206080914 | not recorded |
| teardown | passed | 9.246100671589375e-05 | not recorded |

</details>

<a id="case-19"></a>

<details><summary>C19 · PASS · tests/test&#95;api&#95;basic.py::test&#95;unknown&#95;and&#95;missing&#95;request&#95;fields&#95;are&#95;rejected</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00013614189811050892 | not recorded |
| call | passed | 0.00035309907980263233 | not recorded |
| teardown | passed | 0.00011103297583758831 | not recorded |

</details>

<a id="case-20"></a>

<details><summary>C20 · PASS · tests/test&#95;coverage&#95;model.py::test&#95;auxiliary&#95;group&#95;is&#95;local&#95;capture&#95;false</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00011427700519561768 | not recorded |
| call | passed | 0.0003512399271130562 | not recorded |
| teardown | passed | 0.00010235002264380455 | not recorded |

</details>

<a id="case-21"></a>

<details><summary>C21 · PASS · tests/test&#95;coverage&#95;model.py::test&#95;classification&#95;helpers&#95;cover&#95;result&#95;domains</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00010096793994307518 | not recorded |
| call | passed | 0.00012670387513935566 | not recorded |
| teardown | passed | 9.133107960224152e-05 | not recorded |

</details>

<a id="case-22"></a>

<details><summary>C22 · PASS · tests/test&#95;coverage&#95;model.py::test&#95;coverage&#95;facade&#95;samples&#95;every&#95;group&#95;without&#95;unmatched&#95;values</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 9.887292981147766e-05 | not recorded |
| call | passed | 0.007192860124632716 | not recorded |
| teardown | passed | 0.00012861192226409912 | not recorded |

</details>

<a id="case-23"></a>

<details><summary>C23 · PASS · tests/test&#95;coverage&#95;model.py::test&#95;coverage&#95;groups&#95;match&#95;structured&#95;spec&#95;checkpoints</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00018901587463915348 | not recorded |
| call | passed | 0.0011787267867475748 | not recorded |
| teardown | passed | 0.00013345200568437576 | not recorded |

</details>

<a id="case-24"></a>

<details><summary>C24 · PASS · tests/test&#95;coverage&#95;model.py::test&#95;formal&#95;groups&#95;have&#95;points&#95;bins&#95;and&#95;crosses</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00011995411477982998 | not recorded |
| call | passed | 0.00016417098231613636 | not recorded |
| teardown | passed | 0.00010569789446890354 | not recorded |

</details>

<a id="case-25"></a>

<details><summary>C25 · PASS · tests/test&#95;env&#95;api&#95;basic.py::test&#95;basic&#95;load&#95;transaction&#95;api</summary>

- selftest: false; roles: api; scenario tags: —
- declared_native_seed: 498874; effective native seed: not proved by receipt.
- Native DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
- Waveform: [results/20261225T135011Z-929fa5f5/waveforms/main/dut-2.fst](../results/20261225T135011Z-929fa5f5/waveforms/main/dut-2.fst); DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.04241812299005687 | not recorded |
| call | passed | 0.017864858033135533 | not recorded |
| teardown | passed | 0.08193245995789766 | not recorded |

</details>

<a id="case-26"></a>

<details><summary>C26 · PASS · tests/test&#95;envcheck&#95;negative.py::test&#95;negative&#95;accepted&#95;not&#95;complete</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00012440793216228485 | not recorded |
| call | passed | 0.0006033699028193951 | not recorded |
| teardown | passed | 0.00011712685227394104 | not recorded |

</details>

<a id="case-27"></a>

<details><summary>C27 · PASS · tests/test&#95;envcheck&#95;negative.py::test&#95;negative&#95;control&#95;positive&#95;sequence&#95;passes</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00021087005734443665 | not recorded |
| call | passed | 0.0007366300560534 | not recorded |
| teardown | passed | 0.00012945011258125305 | not recorded |

</details>

<a id="case-28"></a>

<details><summary>C28 · PASS · tests/test&#95;envcheck&#95;negative.py::test&#95;negative&#95;duplicate&#95;idresp</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00012809713371098042 | not recorded |
| call | passed | 0.0006018581334501505 | not recorded |
| teardown | passed | 0.0001361309550702572 | not recorded |

</details>

<a id="case-29"></a>

<details><summary>C29 · PASS · tests/test&#95;envcheck&#95;negative.py::test&#95;negative&#95;duplicate&#95;response</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00012001814320683479 | not recorded |
| call | passed | 0.005131967132911086 | not recorded |
| teardown | passed | 0.00012947595678269863 | not recorded |

</details>

<a id="case-30"></a>

<details><summary>C30 · PASS · tests/test&#95;envcheck&#95;negative.py::test&#95;negative&#95;missing&#95;response&#95;obligation</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00016973004676401615 | not recorded |
| call | passed | 0.0008816579356789589 | not recorded |
| teardown | passed | 0.00011758296750485897 | not recorded |

</details>

<a id="case-31"></a>

<details><summary>C31 · PASS · tests/test&#95;envcheck&#95;negative.py::test&#95;negative&#95;wrong&#95;field&#95;tl&#95;a&#95;mask</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0001530300360172987 | not recorded |
| call | passed | 0.0007244669832289219 | not recorded |
| teardown | passed | 0.00014170981012284756 | not recorded |

</details>

<a id="case-32"></a>

<details><summary>C32 · PASS · tests/test&#95;envcheck&#95;negative.py::test&#95;negative&#95;wrong&#95;identity&#95;idresp&#95;mid</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00013066106475889683 | not recorded |
| call | passed | 0.0005562531296163797 | not recorded |
| teardown | passed | 0.00016983994282782078 | not recorded |

</details>

<a id="case-33"></a>

<details><summary>C33 · PASS · tests/test&#95;envcheck&#95;negative.py::test&#95;negative&#95;wrong&#95;resp&#95;data</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.000131482956930995 | not recorded |
| call | passed | 0.0006578969769179821 | not recorded |
| teardown | passed | 0.00012514903210103512 | not recorded |

</details>

<a id="case-34"></a>

<details><summary>C34 · PASS · tests/test&#95;envcheck&#95;negative.py::test&#95;negative&#95;zero&#95;accept&#95;idresp</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0001242940779775381 | not recorded |
| call | passed | 0.0004776238929480314 | not recorded |
| teardown | passed | 0.00012202607467770576 | not recorded |

</details>

<a id="case-35"></a>

<details><summary>C35 · PASS · tests/test&#95;envcheck&#95;positive.py::test&#95;envcheck&#95;flush&#95;drain</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 498874; effective native seed: not proved by receipt.
- Native DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.052111485973000526 | not recorded |
| call | passed | 0.025769430911168456 | not recorded |
| teardown | passed | 0.0671571281272918 | not recorded |

</details>

<a id="case-36"></a>

<details><summary>C36 · PASS · tests/test&#95;envcheck&#95;positive.py::test&#95;envcheck&#95;forward&#95;hit</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 498874; effective native seed: not proved by receipt.
- Native DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.05391762708313763 | not recorded |
| call | passed | 0.025470955995842814 | not recorded |
| teardown | passed | 0.08403830509632826 | not recorded |

</details>

<a id="case-37"></a>

<details><summary>C37 · PASS · tests/test&#95;envcheck&#95;positive.py::test&#95;envcheck&#95;load&#95;full</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 498874; effective native seed: not proved by receipt.
- Native DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.054043838987126946 | not recorded |
| call | passed | 0.022670272970572114 | not recorded |
| teardown | passed | 0.10461867810226977 | not recorded |

</details>

<a id="case-38"></a>

<details><summary>C38 · PASS · tests/test&#95;envcheck&#95;positive.py::test&#95;envcheck&#95;merge&#95;two&#95;loads</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 498874; effective native seed: not proved by receipt.
- Native DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.04948452394455671 | not recorded |
| call | passed | 0.02216193312779069 | not recorded |
| teardown | passed | 0.09910205192863941 | not recorded |

</details>

<a id="case-39"></a>

<details><summary>C39 · PASS · tests/test&#95;envcheck&#95;positive.py::test&#95;envcheck&#95;resp&#95;backpressure</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 498874; effective native seed: not proved by receipt.
- Native DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.05521927191875875 | not recorded |
| call | passed | 0.028162060072645545 | not recorded |
| teardown | passed | 0.08081177296116948 | not recorded |

</details>

<a id="case-40"></a>

<details><summary>C40 · PASS · tests/test&#95;envcheck&#95;positive.py::test&#95;envcheck&#95;store&#95;denied&#95;error</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 498874; effective native seed: not proved by receipt.
- Native DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.06399976694956422 | not recorded |
| call | passed | 0.02179299504496157 | not recorded |
| teardown | passed | 0.07938524894416332 | not recorded |

</details>

<a id="case-41"></a>

<details><summary>C41 · PASS · tests/test&#95;envcheck&#95;positive.py::test&#95;envcheck&#95;store&#95;full</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 498874; effective native seed: not proved by receipt.
- Native DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.05051391990855336 | not recorded |
| call | passed | 0.015605350024998188 | not recorded |
| teardown | passed | 0.09253291203640401 | not recorded |

</details>

<a id="case-42"></a>

<details><summary>C42 · PASS · tests/test&#95;envcheck&#95;positive.py::test&#95;envcheck&#95;wfi&#95;safe</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 498874; effective native seed: not proved by receipt.
- Native DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.053013327065855265 | not recorded |
| call | passed | 0.01980846910737455 | not recorded |
| teardown | passed | 0.09362000087276101 | not recorded |

</details>

<a id="case-43"></a>

<details><summary>C43 · PASS · tests/test&#95;native&#95;fixture&#95;probe.py::test&#95;native&#95;dut&#95;fixture&#95;registers&#95;and&#95;uses&#95;requested&#95;seed</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 498874; effective native seed: not proved by receipt.
- Native DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03880198113620281 | not recorded |
| call | passed | 0.002046008128672838 | not recorded |
| teardown | passed | 0.08073839009739459 | not recorded |

</details>

<a id="case-44"></a>

<details><summary>C44 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;forward&#95;cross&#95;mask</summary>

- selftest: false; roles: random; scenario tags: S-FORWARD-CROSS-MASK
- declared_native_seed: 498874; effective native seed: not proved by receipt.
- Native DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
- Waveform: [results/20261225T135011Z-929fa5f5/waveforms/main/dut-9.fst](../results/20261225T135011Z-929fa5f5/waveforms/main/dut-9.fst); DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.04415862401947379 | not recorded |
| call | passed | 0.06452109105885029 | not recorded |
| teardown | passed | 0.07633624412119389 | not recorded |

</details>

<a id="case-45"></a>

<details><summary>C45 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;forward&#95;hit&#95;partial</summary>

- selftest: false; roles: random; scenario tags: S-FORWARD-HIT-PARTIAL
- declared_native_seed: 498874; effective native seed: not proved by receipt.
- Native DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
- Waveform: [results/20261225T135011Z-929fa5f5/waveforms/main/dut-10.fst](../results/20261225T135011Z-929fa5f5/waveforms/main/dut-10.fst); DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.044513070955872536 | not recorded |
| call | passed | 0.07293461705558002 | not recorded |
| teardown | passed | 0.07558337599039078 | not recorded |

</details>

<a id="case-46"></a>

<details><summary>C46 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;idresp&#95;alloc&#95;merge</summary>

- selftest: false; roles: random; scenario tags: S-IDRESP-ALLOC-MERGE
- declared_native_seed: 498874; effective native seed: not proved by receipt.
- Native DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
- Waveform: [results/20261225T135011Z-929fa5f5/waveforms/main/dut-5.fst](../results/20261225T135011Z-929fa5f5/waveforms/main/dut-5.fst); DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.05422629090026021 | not recorded |
| call | passed | 0.06329506891779602 | not recorded |
| teardown | passed | 0.09228376694954932 | not recorded |

</details>

<a id="case-47"></a>

<details><summary>C47 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;issue&#95;fields</summary>

- selftest: false; roles: random; scenario tags: S-ISSUE-FIELDS
- declared_native_seed: 498874; effective native seed: not proved by receipt.
- Native DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
- Waveform: [results/20261225T135011Z-929fa5f5/waveforms/main/dut-6.fst](../results/20261225T135011Z-929fa5f5/waveforms/main/dut-6.fst); DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.04392700898461044 | not recorded |
| call | passed | 0.097120082937181 | not recorded |
| teardown | passed | 0.08417094708420336 | not recorded |

</details>

<a id="case-48"></a>

<details><summary>C48 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;lsqresp&#95;backpressure</summary>

- selftest: false; roles: random; scenario tags: S-LSQRESP-ORDER-BACKPRESSURE
- declared_native_seed: 498874; effective native seed: not proved by receipt.
- Native DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
- Waveform: [results/20261225T135011Z-929fa5f5/waveforms/main/dut-8.fst](../results/20261225T135011Z-929fa5f5/waveforms/main/dut-8.fst); DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.043905935948714614 | not recorded |
| call | passed | 0.062146918149665 | not recorded |
| teardown | passed | 0.08450991311110556 | not recorded |

</details>

<a id="case-49"></a>

<details><summary>C49 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;merge&#95;compat</summary>

- selftest: false; roles: random; scenario tags: S-MERGE-COMPAT
- declared_native_seed: 498874; effective native seed: not proved by receipt.
- Native DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
- Waveform: [results/20261225T135011Z-929fa5f5/waveforms/main/dut-3.fst](../results/20261225T135011Z-929fa5f5/waveforms/main/dut-3.fst); DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.05206145206466317 | not recorded |
| call | passed | 0.11696679214946926 | not recorded |
| teardown | passed | 0.08855084702372551 | not recorded |

</details>

<a id="case-50"></a>

<details><summary>C50 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;merge&#95;incompatible</summary>

- selftest: false; roles: random; scenario tags: S-MERGE-INCOMPATIBLE
- declared_native_seed: 498874; effective native seed: not proved by receipt.
- Native DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
- Waveform: [results/20261225T135011Z-929fa5f5/waveforms/main/dut-4.fst](../results/20261225T135011Z-929fa5f5/waveforms/main/dut-4.fst); DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.05187964509241283 | not recorded |
| call | passed | 0.14025043696165085 | not recorded |
| teardown | passed | 1.0973590319044888 | not recorded |

</details>

<a id="case-51"></a>

<details><summary>C51 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;outstanding&#95;concurrent</summary>

- selftest: false; roles: random; scenario tags: S-OUTSTANDING-CONCURRENT
- declared_native_seed: 498874; effective native seed: not proved by receipt.
- Native DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
- Waveform: [results/20261225T135011Z-929fa5f5/waveforms/main/dut-7.fst](../results/20261225T135011Z-929fa5f5/waveforms/main/dut-7.fst); DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.04580696299672127 | not recorded |
| call | passed | 0.0457317519467324 | not recorded |
| teardown | passed | 0.08726071007549763 | not recorded |

</details>

<a id="case-52"></a>

<details><summary>C52 · PASS · tests/test&#95;scenarios.py::test&#95;idresp&#95;mid&#95;range&#95;extremes</summary>

- selftest: false; roles: —; scenario tags: S-IDRESP-ALLOC-MERGE
- declared_native_seed: 498874; effective native seed: not proved by receipt.
- Native DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
- Waveform: [results/20261225T135011Z-929fa5f5/waveforms/main/dut-18.fst](../results/20261225T135011Z-929fa5f5/waveforms/main/dut-18.fst); DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.042806955985724926 | not recorded |
| call | passed | 0.025717878015711904 | not recorded |
| teardown | passed | 0.07317125797271729 | not recorded |

</details>

<a id="case-53"></a>

<details><summary>C53 · PASS · tests/test&#95;scenarios.py::test&#95;s&#95;accept&#95;conflict&#95;reject</summary>

- selftest: false; roles: —; scenario tags: S-ACCEPT-CONFLICT-REJECT
- declared_native_seed: 498874; effective native seed: not proved by receipt.
- Native DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
- Waveform: [results/20261225T135011Z-929fa5f5/waveforms/main/dut-13.fst](../results/20261225T135011Z-929fa5f5/waveforms/main/dut-13.fst); DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0447979629971087 | not recorded |
| call | passed | 0.036969543900340796 | not recorded |
| teardown | passed | 0.08275324711576104 | not recorded |

</details>

<a id="case-54"></a>

<details><summary>C54 · PASS · tests/test&#95;scenarios.py::test&#95;s&#95;accept&#95;skid&#95;backpressure</summary>

- selftest: false; roles: —; scenario tags: S-ACCEPT-SKID-BACKPRESSURE
- declared_native_seed: 498874; effective native seed: not proved by receipt.
- Native DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
- Waveform: [results/20261225T135011Z-929fa5f5/waveforms/main/dut-12.fst](../results/20261225T135011Z-929fa5f5/waveforms/main/dut-12.fst); DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0454127280972898 | not recorded |
| call | passed | 0.15498577989637852 | not recorded |
| teardown | passed | 0.07603834499605 | not recorded |

</details>

<a id="case-55"></a>

<details><summary>C55 · PASS · tests/test&#95;scenarios.py::test&#95;s&#95;all&#95;slots&#95;merge&#95;forward&#95;coverage</summary>

- selftest: false; roles: —; scenario tags: S-FORWARD-CROSS-MASK, S-FORWARD-HIT-PARTIAL, S-MERGE-COMPAT
- declared_native_seed: 498874; effective native seed: not proved by receipt.
- Native DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
- Waveform: [results/20261225T135011Z-929fa5f5/waveforms/main/dut-40.fst](../results/20261225T135011Z-929fa5f5/waveforms/main/dut-40.fst); DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.043964475858956575 | not recorded |
| call | passed | 1.4600681390147656 | not recorded |
| teardown | passed | 0.07652260293252766 | not recorded |

</details>

<a id="case-56"></a>

<details><summary>C56 · PASS · tests/test&#95;scenarios.py::test&#95;s&#95;dut&#95;identity</summary>

- selftest: false; roles: —; scenario tags: S-DUT-IDENTITY
- declared_native_seed: 498874; effective native seed: not proved by receipt.
- Native DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
- Waveform: [results/20261225T135011Z-929fa5f5/waveforms/main/dut-11.fst](../results/20261225T135011Z-929fa5f5/waveforms/main/dut-11.fst); DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03991151391528547 | not recorded |
| call | passed | 0.001959367888048291 | not recorded |
| teardown | passed | 0.06546299019828439 | not recorded |

</details>

<a id="case-57"></a>

<details><summary>C57 · PASS · tests/test&#95;scenarios.py::test&#95;s&#95;flush&#95;explicit</summary>

- selftest: false; roles: —; scenario tags: S-FLUSH-EXPLICIT
- declared_native_seed: 498874; effective native seed: not proved by receipt.
- Native DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
- Waveform: [results/20261225T135011Z-929fa5f5/waveforms/main/dut-28.fst](../results/20261225T135011Z-929fa5f5/waveforms/main/dut-28.fst); DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.04416645993478596 | not recorded |
| call | passed | 0.05175149207934737 | not recorded |
| teardown | passed | 0.07375396299175918 | not recorded |

</details>

<a id="case-58"></a>

<details><summary>C58 · FAIL · tests/test&#95;scenarios.py::test&#95;s&#95;flush&#95;tag&#95;mismatch</summary>

- selftest: false; roles: —; scenario tags: S-FLUSH-TAG-MISMATCH
- declared_native_seed: 498874; effective native seed: not proved by receipt.
- Native DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
- Waveform: [results/20261225T135011Z-929fa5f5/waveforms/main/dut-29.fst](../results/20261225T135011Z-929fa5f5/waveforms/main/dut-29.fst); DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py
- Associated issues: [docs/bugs/open/BUG-001-CASE-003-tag-mismatch-leaks-forward-mask-data/report.md](bugs/open/BUG-001-CASE-003-tag-mismatch-leaks-forward-mask-data/report.md)

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.04380164691247046 | not recorded |
| call | failed | 0.0424927098210901 | not recorded |
| teardown | passed | 0.07498484221287072 | not recorded |

**call failure:** env = &lt;env.UncacheEnv object at 0x7adf3a886b10&gt;<br><br>    @pytest.mark.scenario(&quot;S-FLUSH-TAG-MISMATCH&quot;)<br>    async def test&#95;s&#95;flush&#95;tag&#95;mismatch(env):<br>        &quot;&quot;&quot;S-FLUSH-TAG-MISMATCH (requirement Q-FLUSH).<br>    <br>        Stimulus: establish at least one valid store entry so the buffer is<br>        non-empty;  … (see cases.json) … ert fwd.match&#95;invalid == 1<br>&gt;       assert fwd.forward&#95;mask == 0<br>E       assert 255 == 0<br>E        +  where 255 = ForwardResp(port=0, forward&#95;mask=255, forward&#95;data=(239, 205, 171, 137, 103, 69, 35, 1, 0, 0, 0, 0, 0, 0, 0, 0), match&#95;invalid=1).forward&#95;mask<br><br>tests/test&#95;scenarios.py:1496: AssertionError

</details>

<a id="case-59"></a>

<details><summary>C59 · PASS · tests/test&#95;scenarios.py::test&#95;s&#95;forward&#95;cross&#95;mask</summary>

- selftest: false; roles: —; scenario tags: S-FORWARD-CROSS-MASK
- declared_native_seed: 498874; effective native seed: not proved by receipt.
- Native DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
- Waveform: [results/20261225T135011Z-929fa5f5/waveforms/main/dut-34.fst](../results/20261225T135011Z-929fa5f5/waveforms/main/dut-34.fst); DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.043017535004764795 | not recorded |
| call | passed | 0.04404097702354193 | not recorded |
| teardown | passed | 0.07322001294232905 | not recorded |

</details>

<a id="case-60"></a>

<details><summary>C60 · PASS · tests/test&#95;scenarios.py::test&#95;s&#95;forward&#95;hit&#95;partial</summary>

- selftest: false; roles: —; scenario tags: S-FORWARD-HIT-PARTIAL
- declared_native_seed: 498874; effective native seed: not proved by receipt.
- Native DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
- Waveform: [results/20261225T135011Z-929fa5f5/waveforms/main/dut-30.fst](../results/20261225T135011Z-929fa5f5/waveforms/main/dut-30.fst); DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.04509892803616822 | not recorded |
| call | passed | 0.046639042906463146 | not recorded |
| teardown | passed | 0.07521892804652452 | not recorded |

</details>

<a id="case-61"></a>

<details><summary>C61 · PASS · tests/test&#95;scenarios.py::test&#95;s&#95;forward&#95;miss</summary>

- selftest: false; roles: —; scenario tags: S-FORWARD-MISS
- declared_native_seed: 498874; effective native seed: not proved by receipt.
- Native DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
- Waveform: [results/20261225T135011Z-929fa5f5/waveforms/main/dut-31.fst](../results/20261225T135011Z-929fa5f5/waveforms/main/dut-31.fst); DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.044302927097305655 | not recorded |
| call | passed | 0.03596928785555065 | not recorded |
| teardown | passed | 0.07482545915991068 | not recorded |

</details>

<a id="case-62"></a>

<details><summary>C62 · FAIL · tests/test&#95;scenarios.py::test&#95;s&#95;forward&#95;s1kill</summary>

- selftest: false; roles: —; scenario tags: S-FORWARD-S1KILL
- declared_native_seed: 498874; effective native seed: not proved by receipt.
- Native DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
- Waveform: [results/20261225T135011Z-929fa5f5/waveforms/main/dut-33.fst](../results/20261225T135011Z-929fa5f5/waveforms/main/dut-33.fst); DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py
- Associated issues: [docs/bugs/open/BUG-002-CASE-002-s1kill-does-not-suppress-forward-response/report.md](bugs/open/BUG-002-CASE-002-s1kill-does-not-suppress-forward-response/report.md)

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0429620819631964 | not recorded |
| call | failed | 0.028061903081834316 | not recorded |
| teardown | passed | 0.0727905489038676 | not recorded |

**call failure:** env = &lt;env.UncacheEnv object at 0x7adf395325d0&gt;<br><br>    @pytest.mark.scenario(&quot;S-FORWARD-S1KILL&quot;)<br>    async def test&#95;s&#95;forward&#95;s1kill(env):<br>        &quot;&quot;&quot;S-FORWARD-S1KILL (requirement Q-FORWARD).<br>    <br>        Stimulus: with a matching valid store entry, inject a forward request<br>        with io&#95;forward&#95;0&#95;s … (see cases.json) … ill.match&#95;invalid == 0<br>&gt;       assert fwd&#95;kill.forward&#95;mask == 0<br>E       assert 255 == 0<br>E        +  where 255 = ForwardResp(port=0, forward&#95;mask=255, forward&#95;data=(136, 119, 102, 85, 68, 51, 34, 17, 0, 0, 0, 0, 0, 0, 0, 0), match&#95;invalid=0).forward&#95;mask<br><br>tests/test&#95;scenarios.py:1737: AssertionError

</details>

<a id="case-63"></a>

<details><summary>C63 · FAIL · tests/test&#95;scenarios.py::test&#95;s&#95;forward&#95;tag&#95;mismatch</summary>

- selftest: false; roles: —; scenario tags: S-FORWARD-TAG-MISMATCH
- declared_native_seed: 498874; effective native seed: not proved by receipt.
- Native DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
- Waveform: [results/20261225T135011Z-929fa5f5/waveforms/main/dut-32.fst](../results/20261225T135011Z-929fa5f5/waveforms/main/dut-32.fst); DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py
- Associated issues: [docs/bugs/open/BUG-001-CASE-004-forward-tag-mismatch-leaks-forward-mask-data/report.md](bugs/open/BUG-001-CASE-004-forward-tag-mismatch-leaks-forward-mask-data/report.md)

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.04341729683801532 | not recorded |
| call | failed | 0.05948562687262893 | not recorded |
| teardown | passed | 0.07484616688452661 | not recorded |

**call failure:** env = &lt;env.UncacheEnv object at 0x7adf3950b080&gt;<br><br>    @pytest.mark.scenario(&quot;S-FORWARD-TAG-MISMATCH&quot;)<br>    async def test&#95;s&#95;forward&#95;tag&#95;mismatch(env):<br>        &quot;&quot;&quot;S-FORWARD-TAG-MISMATCH (requirement Q-FORWARD).<br>    <br>        Stimulus: with a valid store entry in the buffer, on the loadunit<br>        inter … (see cases.json) … sert fwd.match&#95;invalid == 1<br>&gt;       assert fwd.forward&#95;mask == 0<br>E       assert 255 == 0<br>E        +  where 255 = ForwardResp(port=0, forward&#95;mask=255, forward&#95;data=(17, 34, 51, 68, 85, 102, 119, 136, 0, 0, 0, 0, 0, 0, 0, 0), match&#95;invalid=1).forward&#95;mask<br><br>tests/test&#95;scenarios.py:1680: AssertionError

</details>

<a id="case-64"></a>

<details><summary>C64 · PASS · tests/test&#95;scenarios.py::test&#95;s&#95;idresp&#95;alloc&#95;merge</summary>

- selftest: false; roles: —; scenario tags: S-IDRESP-ALLOC-MERGE
- declared_native_seed: 498874; effective native seed: not proved by receipt.
- Native DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
- Waveform: [results/20261225T135011Z-929fa5f5/waveforms/main/dut-17.fst](../results/20261225T135011Z-929fa5f5/waveforms/main/dut-17.fst); DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.044386533088982105 | not recorded |
| call | passed | 0.03954979288391769 | not recorded |
| teardown | passed | 0.07269286597147584 | not recorded |

</details>

<a id="case-65"></a>

<details><summary>C65 · PASS · tests/test&#95;scenarios.py::test&#95;s&#95;issue&#95;fields</summary>

- selftest: false; roles: —; scenario tags: S-ISSUE-FIELDS
- declared_native_seed: 498874; effective native seed: not proved by receipt.
- Native DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
- Waveform: [results/20261225T135011Z-929fa5f5/waveforms/main/dut-19.fst](../results/20261225T135011Z-929fa5f5/waveforms/main/dut-19.fst); DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.04499184084124863 | not recorded |
| call | passed | 0.09855786897242069 | not recorded |
| teardown | passed | 0.09252525912597775 | not recorded |

</details>

<a id="case-66"></a>

<details><summary>C66 · PASS · tests/test&#95;scenarios.py::test&#95;s&#95;issue&#95;same&#95;block&#95;wait</summary>

- selftest: false; roles: —; scenario tags: S-ISSUE-SAME-BLOCK-WAIT
- declared_native_seed: 498874; effective native seed: not proved by receipt.
- Native DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
- Waveform: [results/20261225T135011Z-929fa5f5/waveforms/main/dut-20.fst](../results/20261225T135011Z-929fa5f5/waveforms/main/dut-20.fst); DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.056564741069450974 | not recorded |
| call | passed | 0.049140242859721184 | not recorded |
| teardown | passed | 1.1508942879736423 | not recorded |

</details>

<a id="case-67"></a>

<details><summary>C67 · PASS · tests/test&#95;scenarios.py::test&#95;s&#95;issue&#95;state&#95;exclude</summary>

- selftest: false; roles: —; scenario tags: S-ISSUE-STATE-EXCLUDE
- declared_native_seed: 498874; effective native seed: not proved by receipt.
- Native DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
- Waveform: [results/20261225T135011Z-929fa5f5/waveforms/main/dut-21.fst](../results/20261225T135011Z-929fa5f5/waveforms/main/dut-21.fst); DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.053831316996365786 | not recorded |
| call | passed | 0.0559130699839443 | not recorded |
| teardown | passed | 0.09601970994845033 | not recorded |

</details>

<a id="case-68"></a>

<details><summary>C68 · PASS · tests/test&#95;scenarios.py::test&#95;s&#95;lsqresp&#95;order&#95;backpressure</summary>

- selftest: false; roles: —; scenario tags: S-LSQRESP-ORDER-BACKPRESSURE
- declared_native_seed: 498874; effective native seed: not proved by receipt.
- Native DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
- Waveform: [results/20261225T135011Z-929fa5f5/waveforms/main/dut-26.fst](../results/20261225T135011Z-929fa5f5/waveforms/main/dut-26.fst); DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.05388732487335801 | not recorded |
| call | passed | 0.09574394696392119 | not recorded |
| teardown | passed | 0.08322468609549105 | not recorded |

</details>

<a id="case-69"></a>

<details><summary>C69 · PASS · tests/test&#95;scenarios.py::test&#95;s&#95;lsqresp&#95;reuse</summary>

- selftest: false; roles: —; scenario tags: S-LSQRESP-REUSE
- declared_native_seed: 498874; effective native seed: not proved by receipt.
- Native DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
- Waveform: [results/20261225T135011Z-929fa5f5/waveforms/main/dut-27.fst](../results/20261225T135011Z-929fa5f5/waveforms/main/dut-27.fst); DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.052192794159054756 | not recorded |
| call | passed | 0.03755222889594734 | not recorded |
| teardown | passed | 0.10107554215937853 | not recorded |

</details>

<a id="case-70"></a>

<details><summary>C70 · PASS · tests/test&#95;scenarios.py::test&#95;s&#95;merge&#95;busy&#95;alloc&#95;waitsame</summary>

- selftest: false; roles: —; scenario tags: S-MERGE-BUSY-ALLOC-WAITSAME
- declared_native_seed: 498874; effective native seed: not proved by receipt.
- Native DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
- Waveform: [results/20261225T135011Z-929fa5f5/waveforms/main/dut-16.fst](../results/20261225T135011Z-929fa5f5/waveforms/main/dut-16.fst); DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.05598789895884693 | not recorded |
| call | passed | 0.08247198793105781 | not recorded |
| teardown | passed | 0.0746121178381145 | not recorded |

</details>

<a id="case-71"></a>

<details><summary>C71 · PASS · tests/test&#95;scenarios.py::test&#95;s&#95;merge&#95;compat</summary>

- selftest: false; roles: —; scenario tags: S-MERGE-COMPAT
- declared_native_seed: 498874; effective native seed: not proved by receipt.
- Native DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
- Waveform: [results/20261225T135011Z-929fa5f5/waveforms/main/dut-14.fst](../results/20261225T135011Z-929fa5f5/waveforms/main/dut-14.fst); DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.05367811908945441 | not recorded |
| call | passed | 0.04738763510249555 | not recorded |
| teardown | passed | 0.08679735008627176 | not recorded |

</details>

<a id="case-72"></a>

<details><summary>C72 · PASS · tests/test&#95;scenarios.py::test&#95;s&#95;merge&#95;incompatible</summary>

- selftest: false; roles: —; scenario tags: S-MERGE-INCOMPATIBLE
- declared_native_seed: 498874; effective native seed: not proved by receipt.
- Native DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
- Waveform: [results/20261225T135011Z-929fa5f5/waveforms/main/dut-15.fst](../results/20261225T135011Z-929fa5f5/waveforms/main/dut-15.fst); DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.057765471981838346 | not recorded |
| call | passed | 0.15293018310330808 | not recorded |
| teardown | passed | 0.09510752814821899 | not recorded |

</details>

<a id="case-73"></a>

<details><summary>C73 · PASS · tests/test&#95;scenarios.py::test&#95;s&#95;outstanding&#95;concurrent</summary>

- selftest: false; roles: —; scenario tags: S-OUTSTANDING-CONCURRENT
- declared_native_seed: 498874; effective native seed: not proved by receipt.
- Native DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
- Waveform: [results/20261225T135011Z-929fa5f5/waveforms/main/dut-23.fst](../results/20261225T135011Z-929fa5f5/waveforms/main/dut-23.fst); DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.055583684938028455 | not recorded |
| call | passed | 0.04400675417855382 | not recorded |
| teardown | passed | 0.1082793849054724 | not recorded |

</details>

<a id="case-74"></a>

<details><summary>C74 · PASS · tests/test&#95;scenarios.py::test&#95;s&#95;outstanding&#95;serial</summary>

- selftest: false; roles: —; scenario tags: S-OUTSTANDING-SERIAL
- declared_native_seed: 498874; effective native seed: not proved by receipt.
- Native DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
- Waveform: [results/20261225T135011Z-929fa5f5/waveforms/main/dut-22.fst](../results/20261225T135011Z-929fa5f5/waveforms/main/dut-22.fst); DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.054999083979055285 | not recorded |
| call | passed | 0.059478149050846696 | not recorded |
| teardown | passed | 0.08874568901956081 | not recorded |

</details>

<a id="case-75"></a>

<details><summary>C75 · PASS · tests/test&#95;scenarios.py::test&#95;s&#95;reri&#95;no&#95;event</summary>

- selftest: false; roles: —; scenario tags: S-RERI-NO-EVENT
- declared_native_seed: 498874; effective native seed: not proved by receipt.
- Native DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
- Waveform: [results/20261225T135011Z-929fa5f5/waveforms/main/dut-39.fst](../results/20261225T135011Z-929fa5f5/waveforms/main/dut-39.fst); DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.045389571925625205 | not recorded |
| call | passed | 0.10171057307161391 | not recorded |
| teardown | passed | 0.07791541190817952 | not recorded |

</details>

<a id="case-76"></a>

<details><summary>C76 · PASS · tests/test&#95;scenarios.py::test&#95;s&#95;reri&#95;store&#95;error</summary>

- selftest: false; roles: —; scenario tags: S-RERI-STORE-ERROR
- declared_native_seed: 498874; effective native seed: not proved by receipt.
- Native DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
- Waveform: [results/20261225T135011Z-929fa5f5/waveforms/main/dut-38.fst](../results/20261225T135011Z-929fa5f5/waveforms/main/dut-38.fst); DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.04423270095139742 | not recorded |
| call | passed | 0.03453694796189666 | not recorded |
| teardown | passed | 0.08211859804578125 | not recorded |

</details>

<a id="case-77"></a>

<details><summary>C77 · PASS · tests/test&#95;scenarios.py::test&#95;s&#95;skid&#95;occupied&#95;fields&#95;toggle</summary>

- selftest: false; roles: —; scenario tags: S-ACCEPT-SKID-BACKPRESSURE
- declared_native_seed: 498874; effective native seed: not proved by receipt.
- Native DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
- Waveform: [results/20261225T135011Z-929fa5f5/waveforms/main/dut-41.fst](../results/20261225T135011Z-929fa5f5/waveforms/main/dut-41.fst); DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.044983769999817014 | not recorded |
| call | passed | 0.32735947612673044 | not recorded |
| teardown | passed | 0.07601585704833269 | not recorded |

</details>

<a id="case-78"></a>

<details><summary>C78 · PASS · tests/test&#95;scenarios.py::test&#95;s&#95;tlresp&#95;errors</summary>

- selftest: false; roles: —; scenario tags: S-TLRESP-ERRORS
- declared_native_seed: 498874; effective native seed: not proved by receipt.
- Native DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
- Waveform: [results/20261225T135011Z-929fa5f5/waveforms/main/dut-24.fst](../results/20261225T135011Z-929fa5f5/waveforms/main/dut-24.fst); DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.057439150055870414 | not recorded |
| call | passed | 0.10223247087560594 | not recorded |
| teardown | passed | 0.0983625459484756 | not recorded |

</details>

<a id="case-79"></a>

<details><summary>C79 · PASS · tests/test&#95;scenarios.py::test&#95;s&#95;tlresp&#95;waitsame&#95;clear</summary>

- selftest: false; roles: —; scenario tags: S-TLRESP-WAITSAME-CLEAR
- declared_native_seed: 498874; effective native seed: not proved by receipt.
- Native DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
- Waveform: [results/20261225T135011Z-929fa5f5/waveforms/main/dut-25.fst](../results/20261225T135011Z-929fa5f5/waveforms/main/dut-25.fst); DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0564425908960402 | not recorded |
| call | passed | 0.046425222884863615 | not recorded |
| teardown | passed | 0.09767496702261269 | not recorded |

</details>

<a id="case-80"></a>

<details><summary>C80 · PASS · tests/test&#95;scenarios.py::test&#95;s&#95;wait&#95;same&#95;slots&#95;forward&#95;coverage</summary>

- selftest: false; roles: —; scenario tags: S-FORWARD-HIT-PARTIAL, S-MERGE-BUSY-ALLOC-WAITSAME
- declared_native_seed: 498874; effective native seed: not proved by receipt.
- Native DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
- Waveform: [results/20261225T135011Z-929fa5f5/waveforms/main/dut-42.fst](../results/20261225T135011Z-929fa5f5/waveforms/main/dut-42.fst); DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.04381788894534111 | not recorded |
| call | passed | 0.39306786097586155 | not recorded |
| teardown | passed | 0.07361254096031189 | not recorded |

</details>

<a id="case-81"></a>

<details><summary>C81 · PASS · tests/test&#95;scenarios.py::test&#95;s&#95;wfi&#95;idle</summary>

- selftest: false; roles: —; scenario tags: S-WFI-IDLE
- declared_native_seed: 498874; effective native seed: not proved by receipt.
- Native DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
- Waveform: [results/20261225T135011Z-929fa5f5/waveforms/main/dut-35.fst](../results/20261225T135011Z-929fa5f5/waveforms/main/dut-35.fst); DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.04373122099786997 | not recorded |
| call | passed | 0.014328131917864084 | not recorded |
| teardown | passed | 0.07315918593667448 | not recorded |

</details>

<a id="case-82"></a>

<details><summary>C82 · FAIL · tests/test&#95;scenarios.py::test&#95;s&#95;wfi&#95;pending</summary>

- selftest: false; roles: —; scenario tags: S-WFI-PENDING
- declared_native_seed: 498874; effective native seed: not proved by receipt.
- Native DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
- Waveform: [results/20261225T135011Z-929fa5f5/waveforms/main/dut-36.fst](../results/20261225T135011Z-929fa5f5/waveforms/main/dut-36.fst); DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py
- Associated issues: [docs/bugs/open/BUG-003-CASE-002-wfi-safe-asserts-with-unsettled-entry/report.md](bugs/open/BUG-003-CASE-002-wfi-safe-asserts-with-unsettled-entry/report.md)

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.04551600990816951 | not recorded |
| call | failed | 0.03431888297200203 | not recorded |
| teardown | passed | 0.9867635541595519 | not recorded |

**call failure:** env = &lt;env.UncacheEnv object at 0x7adf38a47800&gt;<br><br>    @pytest.mark.scenario(&quot;S-WFI-PENDING&quot;)<br>    async def test&#95;s&#95;wfi&#95;pending(env):<br>        &quot;&quot;&quot;S-WFI-PENDING (requirement Q-WFI).<br>    <br>        Stimulus: in three phases place one request into an entry before issue<br>        (noPending not cleared), issued … (see cases.json) … 2)<br>        settled&#95;safe = env.wfi&#95;safe()<br>        env.set&#95;wfi&#95;req(0)<br>        await env.wait&#95;cycles(1)<br>        await env.finish(timeout&#95;cycles=16, observe&#95;cycles=2)<br>        assert inflight&#95;safe == 0<br>&gt;       assert waitreturn&#95;safe == 0<br>E       assert 1 == 0<br><br>tests/test&#95;scenarios.py:1882: AssertionError

</details>

<a id="case-83"></a>

<details><summary>C83 · PASS · tests/test&#95;scenarios.py::test&#95;s&#95;wfi&#95;release</summary>

- selftest: false; roles: —; scenario tags: S-WFI-RELEASE
- declared_native_seed: 498874; effective native seed: not proved by receipt.
- Native DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1
- Waveform: [results/20261225T135011Z-929fa5f5/waveforms/main/dut-37.fst](../results/20261225T135011Z-929fa5f5/waveforms/main/dut-37.fst); DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.043450355995446444 | not recorded |
| call | passed | 0.019692600006237626 | not recorded |
| teardown | passed | 0.07195781008340418 | not recorded |

</details>

<a id="case-84"></a>

<details><summary>C84 · PASS · tests/test&#95;toffee&#95;api&#95;probe.py::test&#95;bundle&#95;binds&#95;all&#95;real&#95;ports</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 498874; effective native seed: not proved by receipt.
- Native DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0377411178778857 | not recorded |
| call | passed | 0.0036952397786080837 | not recorded |
| teardown | passed | 0.06705117295496166 | not recorded |

</details>

<a id="case-85"></a>

<details><summary>C85 · PASS · tests/test&#95;toffee&#95;api&#95;probe.py::test&#95;bundle&#95;ownership&#95;rejects&#95;duplicate&#95;and&#95;wrong&#95;direction&#95;claims</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00029912800528109074 | not recorded |
| call | passed | 0.000539073022082448 | not recorded |
| teardown | passed | 0.00013702386058866978 | not recorded |

</details>

<a id="case-86"></a>

<details><summary>C86 · PASS · tests/test&#95;toffee&#95;api&#95;probe.py::test&#95;bundle&#95;rejects&#95;missing&#95;and&#95;extra&#95;ports</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 498874; effective native seed: not proved by receipt.
- Native DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03758281306363642 | not recorded |
| call | passed | 0.0009288911242038012 | not recorded |
| teardown | passed | 0.06685184617526829 | not recorded |

</details>

<a id="case-87"></a>

<details><summary>C87 · PASS · tests/test&#95;toffee&#95;api&#95;probe.py::test&#95;bundle&#95;rejects&#95;wrong&#95;width&#95;and&#95;missing&#95;field</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 498874; effective native seed: not proved by receipt.
- Native DUT: class: DUTUncache; source: /home/piyan/XS/workspace/output/task-000013/workspace/ut&#95;project/dut/Uncache/&#95;&#95;init&#95;&#95;.py; matching build IDs: 3f6bd6e008f86fde8fa62acadeae3093b81dcd9624e16e33a5ce28af7adc38e1

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.039876032853499055 | not recorded |
| call | passed | 0.0004029290284961462 | not recorded |
| teardown | passed | 0.06787767796777189 | not recorded |

</details>

### Run provenance and original artifacts

- Recorded runtime: python: /home/piyan/.venvs/ucagent/bin/python; toffee&#95;module: /home/piyan/.venvs/ucagent/lib/python3.12/site-packages/toffee/&#95;&#95;init&#95;&#95;.py; toffee&#95;version: 2.4.1; xcomm&#95;version: 2.1.0
- Recorded selection: keyword: ; markers: ; targets: tests
- Recorded exit code: 1 (not a hardware verdict)
- Source-map identity: files: 55; sha256: 18069d2fda2834a472fcbc480fa58bd105c93f623f37051db3162d74dd64746a
- Receipt signature: 72e6227cb2dd7685e99a84ba43d076dc2efdaec922dfa6f180f86ebd060ec3b9

The receipt and manifest retain source hashes and build identities. Equal requested or declared seeds do not establish identical native stimulus across versions.

- [results/20261225T135011Z-929fa5f5/cases.json](../results/20261225T135011Z-929fa5f5/cases.json)
- [results/20261225T135011Z-929fa5f5/junit.xml](../results/20261225T135011Z-929fa5f5/junit.xml)
- [results/20261225T135011Z-929fa5f5/manifest.json](../results/20261225T135011Z-929fa5f5/manifest.json)
- [results/20261225T135011Z-929fa5f5/receipt.json](../results/20261225T135011Z-929fa5f5/receipt.json)
- [results/20261225T135011Z-929fa5f5/stderr.log](../results/20261225T135011Z-929fa5f5/stderr.log)
- [results/20261225T135011Z-929fa5f5/stdout.log](../results/20261225T135011Z-929fa5f5/stdout.log)

<!-- toffee-ut-summary:end -->
