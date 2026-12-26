
# Verification report

## 当前结论

本任务是 MainPipe 单 DUT 的完整配置 Toffee UT（full configured scope）。当前有效证据为已验签完整运行 `results/20261225T134749Z-f970e336`（`full_selection=true`，请求 seed 37646，构建 ID `8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf`，受验 `MainPipe/MainPipe.sv` sha256=`329904c2684bf066bff5caa792bd424d446e9dd398ebe4cdf0de1250216cacd4`）：101 个用例 = 99 PASS / 2 FAIL（非 selftest 功能候选 90 = 88 PASS / 2 FAIL；selftest 11 PASS；uncertain 为空）。**整体交付状态仍为 FAIL/INCOMPLETE，不构成硬件通过或 RTL 根因确认。**

本轮两个真实失败节点均保留原始 FAIL、分类 `unconfirmed`，并各自在当前运行下有 open 报告：

- [BUG-001-CASE-003：WBQ 阻塞 store miss 重放拍仍与 replay 响应同拍完成 miss_req 握手](bugs/open/BUG-001-CASE-003-wbq%E9%98%BB%E5%A1%9Estore%E9%87%8D%E6%94%BE%E5%90%8C%E6%8B%8D%E5%8F%91%E5%87%BAmiss_req%E6%8F%A1%E6%89%8B/report.md) — 节点 `tests/test_basic_api.py::test_store_miss_wbq_block_replay_then_retry`（call 失败，S2 拍 `io_miss_req_valid=1 && io_miss_req_ready=1`）。
- [BUG-001-CASE-004：WBQ 阻塞 miss 请求时仍与重放响应同拍发出 miss_req 握手](bugs/open/BUG-001-CASE-004-wbq%E9%98%BB%E5%A1%9E%E9%87%8D%E6%94%BE%E5%90%8C%E6%8B%8D%E5%8F%91%E5%87%BAmiss_req%E6%8F%A1%E6%89%8B/report.md) — 节点 `tests/test_scenario_templates.py::test_amo_replay_then_retry_completes[wbq_block]`（call 失败，S2 拍 `io_miss_req_valid=1 && io_miss_req_ready=1`，`io_atomic_resp` 同时为 `miss=1,replay=1`）。

两例共用 BUG-001 号只表示疑似同源，不构成根因裁定，须独立复验、独立结案。历史轮报告 CASE-001（AMO，run `results/20261225T130321Z-0161ba60`）与 CASE-002（store，run `results/20261225T132504Z-695b3b05`）保留原 run 绑定和原义，未重写、未改绑当前 run。

## 验收范围与已知缺口

- 需求依据：derive 模式无启动时已提供且未变的独立输入文件，全部 20 条需求（MP-FP-001..018、MP-RESET、MP-EXTRA-001）保持 `inferred/open`；没有 `confirmed` 来源，故无 `rtl` 分类的失败。
- 7 个 deferred 场景未执行、未证明：S-FP-010-IO-ERROR、S-FP-013-LRSC-MATCH、S-FP-013-LRSC-MISMATCH-INVALIDATE、S-FP-016-EXTRA-META-ERROR、S-FP-017-ECC-ERROR、S-RESET-BOUNDARY、S-EXTRA-001-UNCLASSIFIED。关闭需设计/接口负责人确认合同与合法域后补合法激励与独立判据。
- 观察缺口 OBS-V-01..10 保持 open（store_mask 64→32 映射、atomic 16B 窗口映射、probe_resp coh/data 与 id、store_hit_resp.miss、错误上报字段映射、prefetch_stat 口径、ECC 恢复门控、未映射接口等），未以端口现状替代需求或降低目标。
- 13 个静态候选维持 11 个 `unconfirmed`、1 个 `ruled-out`（S-S3-MISS-READY-1，仅针对当前编译 SV）、1 个 `out-of-domain`（S-SCALA-SV-VERSION-1，Scala/SV 版本与输入一致性由设计负责人承接），详见 [MainPipe-static-review.md](reviews/MainPipe-static-review.md)。
- 两个真实 FAIL 的关闭前提：接口负责人确认 `io_wbq_block_miss_req` 与 `io_miss_req.valid/ready` 的合法关系并给出独立条款；按合同修正 RTL 或激励后成对复验原节点与相邻控制（`io_miss_req_ready=0` 的 `test_store_miss_replay_then_retry` 与 `[miss_ready_low]`）；并重新发布新的完整运行证据。

## 覆盖是否要求、采集与复核

- 功能覆盖：要求且已采集、复核。正式功能覆盖 7/7 组 `goal_met=true`、coverage=100%、`has_illegal=false`（store=15、atomic=19、probe=11、refill=8、address=9、growth=7、pipeline=2 样本）。功能覆盖命中不替代逐例比较、完成义务或需求确认。
- 原生覆盖：要求（`ut_line_coverage=true`），已采集并完成当前签名运行的逐零点复核（review state=complete）。有效覆盖达标：line 3537/3587（raw 98.61%，effective 100%，50 justified，目标 99%）；branch 41/46（raw 89.13%，effective 100%，5 justified，目标 99%）；toggle 31192/34481（raw 90.46%，effective 90.63%，63 justified，3226 optional，目标 90%）。justified/optional 处置不关闭任何必需行为，7 个 deferred 场景与 OBS-V 缺口仍保留。
- 覆盖原件与审阅链接见生成摘要区及 [MainPipe-stage-evidence.md](reviews/MainPipe-stage-evidence.md)。

## 设施状态与下一步

- 设施状态：本轮 11 个 selftest 全部 PASS，无设施自检失败、无 unclassified failure。但本轮没有任何节点取得有效原生波形：`cases.json` 记录 `Native DUT produced no waveform`，两个失败节点的 `WaveInfo` 均返回 `UT_WAVEFORM_INVALID`（`results/20261225T134749Z-f970e336/waveforms/main` 为空）。因此当前缺陷报告无可引用的同轮波形时刻与信号取值，证据止于测试引脚快照/日志，必须注明来自日志，根因确认受阻。
- 下一步：(1) 设计/版本负责人确认权威 RTL 版本、构建输入与端口合同（OPEN-01/06、S-SCALA-SV-VERSION-1）、`io_wbq_block_miss_req` 合同（BUG-001-CASE-003/004）、错误上报/ECC/flag 定义（OPEN-02/05）、LR/SC 范围（OPEN-03）与复位合同（MP-RESET）；(2) 修复原生波形 trace 构建/注册后对两个 FAIL 节点定向复跑并用 `WaveInfo` 读取同轮窗口；(3) 合同确认后为 7 个 deferred 场景与 13 个静态候选补合法实验并重审覆盖零点；(4) 若需以带残余披露的有限范围报告交付，须用户确认 OPEN-04，否则维持 FAIL/INCOMPLETE。

<!-- toffee-ut-summary:start -->

## ToffeeUT result

**Delivery status: FAIL**

- Run: [results/20261225T134749Z-f970e336](../results/20261225T134749Z-f970e336)
- Full selection: true; requested seed: 37646
- Full machine evidence: [delivery-summary.json](delivery-summary.json)

Counts are exact pytest nodeids. Non-selftest means functional-candidate selection, not proof of implementation or checking. Exit code 0 and coverage hits are not hardware PASS.

| Case population | Total | Raw outcomes |
|---|---:|---|
| all | 101 | FAIL: 2; PASS: 99 |
| functional | 90 | FAIL: 2; PASS: 88 |
| selftest | 11 | PASS: 11 |

### Scope and evidence gaps

- Unconfirmed requirements: MP-FP-001, MP-FP-002, MP-FP-003, MP-FP-004, MP-FP-005, MP-FP-006, MP-FP-007, MP-FP-008, MP-FP-009, MP-FP-010, MP-FP-011, MP-FP-012, MP-FP-013, MP-FP-014, MP-FP-015, MP-FP-016, MP-FP-017, MP-FP-018, MP-RESET, MP-EXTRA-001
- Scope exclusions: S-FP-010-IO-ERROR, S-FP-013-LRSC-MATCH, S-FP-013-LRSC-MISMATCH-INVALIDATE, S-FP-016-EXTRA-META-ERROR, S-FP-017-ECC-ERROR, S-RESET-BOUNDARY, S-EXTRA-001-UNCLASSIFIED, static:S-ATOMIC-ID-1, static:S-EVT-HOLD-1, static:S-RESET-UNINIT-1, static:S-STORE-HIT-MISS-1, static:S-PROBE-ID-1, static:S-PREFETCH-STAT-1, static:S-SCALA-SV-VERSION-1, static:S-STORE-MISS-READLINE-1, static:S-GROW-PERM-1, static:S-ERR-REPORT-1, static:S-PROBE-TAGCE-1, static:S-ARB-PRIORITY-1
- Static candidates: id: S-ATOMIC-ID-1; source: MainPipe/MainPipe.sv; status: unconfirmed, id: S-EVT-HOLD-1; source: MainPipe/MainPipe.sv; status: unconfirmed, id: S-RESET-UNINIT-1; source: MainPipe/MainPipe.sv; status: unconfirmed, id: S-STORE-HIT-MISS-1; source: MainPipe/MainPipe.sv; status: unconfirmed, id: S-PROBE-ID-1; source: MainPipe/MainPipe.sv; status: unconfirmed, id: S-PREFETCH-STAT-1; source: MainPipe/MainPipe.sv; status: unconfirmed, id: S-SCALA-SV-VERSION-1; source: MainPipe/MainPipe.scala; status: out-of-domain, id: S-S3-MISS-READY-1; source: MainPipe/MainPipe.scala; status: ruled-out, id: S-STORE-MISS-READLINE-1; source: MainPipe/MainPipe.sv; status: unconfirmed, id: S-GROW-PERM-1; source: MainPipe/MainPipe.sv; status: unconfirmed, id: S-ERR-REPORT-1; source: MainPipe/MainPipe.sv; status: unconfirmed, id: S-PROBE-TAGCE-1; source: MainPipe/MainPipe.sv; status: unconfirmed, id: S-ARB-PRIORITY-1; source: MainPipe/Arbiter5&#95;MainPipeReq.sv; status: unconfirmed

Functional coverage target met: true. Native coverage required: true; review state: complete.

| Native metric | Collection | Hit / found | Zero points | Raw | Effective | Justified | Optional gaps | Target |
|---|---|---:|---:|---:|---:|---:|---:|---|
| line | collected | 3537 / 3587 | 50 | 98.61% | 100.00% | 50 | 0 | 99% (met) |
| branch | collected | 41 / 46 | 5 | 89.13% | 100.00% | 5 | 0 | 99% (met) |
| toggle | collected | 31192 / 34481 | 3289 | 90.46% | 90.63% | 63 | 3226 | 90% (met) |

Coverage artifacts: [/home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/results/20261225T134749Z-f970e336/functional-coverage.json](../results/20261225T134749Z-f970e336/functional-coverage.json); [/home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/results/20261225T134749Z-f970e336/coverage.html](../results/20261225T134749Z-f970e336/coverage.html); [/home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/results/20261225T134749Z-f970e336/native/8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf/coverage.dat](../results/20261225T134749Z-f970e336/native/8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf/coverage.dat)

### Scenario-to-case traceability

Each row is a planned contract. Matches are non-selftest cases with a tagged, passed/failed call phase, not proof of native execution or field checking. Raw outcomes are not requirement verdicts; rows can share nodeids.

Maintained contracts: [design](spec/design/MainPipe.md); [verification](spec/verification/MainPipe.md); [manual reviews](reviews).

| Scenario | Requirement / basis | Source | Scope / reason | Call-phase cases | Raw outcomes |
|---|---|---|---|---|---|
| S-EXTRA-001-UNCLASSIFIED | MP-EXTRA-001 / open | [MainPipe/MainPipe.scala (OPEN-06，仅实现事实，非独立依据)](../../MainPipe/MainPipe.scala%20%28OPEN-06%EF%BC%8C%E4%BB%85%E5%AE%9E%E7%8E%B0%E4%BA%8B%E5%AE%9E%EF%BC%8C%E9%9D%9E%E7%8B%AC%E7%AB%8B%E4%BE%9D%E6%8D%AE%29) | deferred / OPEN-06：RTL 额外路径（ECC recovery、s3&#95;replay&#95;to&#95;mq、s3&#95;error&#95;beu、suppress&#95;clean&#95;only&#95;uec 等）尚未分类且缺独立行为合同。关闭条件：设计负责人确认范围与独立行为合同；承接方：设计负责人。 | No matching call-phase candidates recorded | — |
| S-FP-001-STORE-HIT | MP-FP-001 / inferred | [MainPipe/design&#95;&#95;functional-points-main-pipe.md&#35;MP-FP-001](../../MainPipe/design__functional-points-main-pipe.md#MP-FP-001) | active | [C23](#case-23), [C22](#case-22), [C66](#case-66) | PASS: 3 |
| S-FP-002-STORE-MASK | MP-FP-002 / inferred | [MainPipe/design&#95;&#95;functional-points-main-pipe.md&#35;MP-FP-002](../../MainPipe/design__functional-points-main-pipe.md#MP-FP-002) | active | [C27](#case-27), [C21](#case-21), [C24](#case-24), [C25](#case-25), [C26](#case-26), [C67](#case-67) | PASS: 6 |
| S-FP-003-STORE-MISS | MP-FP-003 / inferred | [MainPipe/design&#95;&#95;functional-points-main-pipe.md&#35;MP-FP-003](../../MainPipe/design__functional-points-main-pipe.md#MP-FP-003) | active | [C29](#case-29), [C30](#case-30), [C68](#case-68) | PASS: 3 |
| S-FP-004-STORE-REPLAY | MP-FP-004 / inferred | [MainPipe/design&#95;&#95;functional-points-main-pipe.md&#35;MP-FP-004](../../MainPipe/design__functional-points-main-pipe.md#MP-FP-004) | active | [C28](#case-28), [C31](#case-31) | FAIL: 1; PASS: 1 |
| S-FP-005-AMO-HIT | MP-FP-005 / inferred | [MainPipe/design&#95;&#95;functional-points-main-pipe.md&#35;MP-FP-005](../../MainPipe/design__functional-points-main-pipe.md#MP-FP-005) | active | [C1](#case-1), [C2](#case-2), [C53](#case-53) | PASS: 3 |
| S-FP-006-AMO-MISS-REFILL | MP-FP-006 / inferred | [MainPipe/design&#95;&#95;functional-points-main-pipe.md&#35;MP-FP-006](../../MainPipe/design__functional-points-main-pipe.md#MP-FP-006) | active | [C54](#case-54), [C78](#case-78) | PASS: 2 |
| S-FP-006-AMO-REPLAY | MP-FP-006 / inferred | [MainPipe/design&#95;&#95;functional-points-main-pipe.md&#35;MP-FP-006](../../MainPipe/design__functional-points-main-pipe.md#MP-FP-006) | active | [C79](#case-79), [C80](#case-80), [C81](#case-81) | FAIL: 1; PASS: 2 |
| S-FP-007-PROBE-CLEAN-DATA | MP-FP-007 / inferred | [MainPipe/design&#95;&#95;functional-points-main-pipe.md&#35;MP-FP-007](../../MainPipe/design__functional-points-main-pipe.md#MP-FP-007) | active | [C7](#case-7), [C6](#case-6), [C8](#case-8), [C11](#case-11), [C12](#case-12), [C13](#case-13), [C9](#case-9), [C10](#case-10), [C59](#case-59) | PASS: 9 |
| S-FP-007-PROBE-DIRTY | MP-FP-007 / inferred | [MainPipe/design&#95;&#95;functional-points-main-pipe.md&#35;MP-FP-007](../../MainPipe/design__functional-points-main-pipe.md#MP-FP-007) | active | [C14](#case-14), [C60](#case-60) | PASS: 2 |
| S-FP-007-WB-BACKPRESSURE | MP-FP-007 / inferred | [MainPipe/design&#95;&#95;functional-points-main-pipe.md&#35;MP-FP-007](../../MainPipe/design__functional-points-main-pipe.md#MP-FP-007) | active | [C100](#case-100) | PASS: 1 |
| S-FP-008-PROBE-MISS | MP-FP-008 / inferred | [MainPipe/design&#95;&#95;functional-points-main-pipe.md&#35;MP-FP-008](../../MainPipe/design__functional-points-main-pipe.md#MP-FP-008) | active | [C15](#case-15), [C61](#case-61) | PASS: 2 |
| S-FP-009-REFILL-LOAD | MP-FP-009 / inferred | [MainPipe/design&#95;&#95;functional-points-main-pipe.md&#35;MP-FP-009](../../MainPipe/design__functional-points-main-pipe.md#MP-FP-009) | active | [C19](#case-19), [C63](#case-63) | PASS: 2 |
| S-FP-009-REFILL-STORE | MP-FP-009 / inferred | [MainPipe/design&#95;&#95;functional-points-main-pipe.md&#35;MP-FP-009](../../MainPipe/design__functional-points-main-pipe.md#MP-FP-009) | active | [C20](#case-20), [C64](#case-64) | PASS: 2 |
| S-FP-010-ERROR-FLAG | MP-FP-010 / open | [MainPipe/design&#95;&#95;functional-points-main-pipe.md&#35;MP-FP-010](../../MainPipe/design__functional-points-main-pipe.md#MP-FP-010) | active | [C18](#case-18), [C17](#case-17), [C16](#case-16), [C62](#case-62) | PASS: 4 |
| S-FP-010-IO-ERROR | MP-FP-010 / open | [MainPipe/design&#95;&#95;functional-points-main-pipe.md&#35;MP-FP-010](../../MainPipe/design__functional-points-main-pipe.md#MP-FP-010) | deferred / OPEN-02：文档要求 refill flag 错误产生 io&#95;error.valid(report&#95;to&#95;beu=0)，当前 RTL 仅 tag/data UEC 与 local&#95;evict CE 路径驱动 io.error；缺独立合同与 report&#95;to&#95;beu 到 errorSource/severity 映射。关闭条件：设计负责人确认合同版本与字段映射；承接方：设计负责人及 RERI-BEU 接口合同。 | No matching call-phase candidates recorded | — |
| S-FP-011-PREFETCH-HIT | MP-FP-011 / inferred | [MainPipe/design&#95;&#95;functional-points-main-pipe.md&#35;MP-FP-011](../../MainPipe/design__functional-points-main-pipe.md#MP-FP-011) | active | [C3](#case-3), [C57](#case-57) | PASS: 2 |
| S-FP-011-PREFETCH-MISS | MP-FP-011 / inferred | [MainPipe/design&#95;&#95;functional-points-main-pipe.md&#35;MP-FP-011](../../MainPipe/design__functional-points-main-pipe.md#MP-FP-011) | active | [C5](#case-5), [C4](#case-4), [C58](#case-58) | PASS: 3 |
| S-FP-012-ADDR-WAY | MP-FP-012 / inferred | [MainPipe/design&#95;&#95;functional-points-main-pipe.md&#35;MP-FP-012](../../MainPipe/design__functional-points-main-pipe.md#MP-FP-012) | active | [C52](#case-52), [C75](#case-75), [C76](#case-76), [C77](#case-77), [C69](#case-69), [C70](#case-70), [C72](#case-72), [C74](#case-74), [C71](#case-71), [C73](#case-73) | PASS: 10 |
| S-FP-013-LRSC-MATCH | MP-FP-013 / open | [MainPipe/design&#95;&#95;functional-points-main-pipe.md&#35;MP-FP-013](../../MainPipe/design__functional-points-main-pipe.md#MP-FP-013) | deferred / OPEN-03：候选文档简介称 LR/SC 保留集不纳入本轮，但 MP-FP-013 与历史报告包含；保留集时效、invalid&#95;resv&#95;set/block&#95;lr 协议与 MissQueue 交接无独立合同。关闭条件：设计负责人确认范围与保留集合同；承接方：MainPipe 负责人及 LSU/MissQueue 接口合同。 | No matching call-phase candidates recorded | — |
| S-FP-013-LRSC-MISMATCH-INVALIDATE | MP-FP-013 / open | [MainPipe/design&#95;&#95;functional-points-main-pipe.md&#35;MP-FP-013](../../MainPipe/design__functional-points-main-pipe.md#MP-FP-013) | deferred / OPEN-03：保留集清除/失配路径缺独立合同与合法性定义；关闭条件同 S-FP-013-LRSC-MATCH；承接方：设计负责人及 LSU/MissQueue 接口合同。 | No matching call-phase candidates recorded | — |
| S-FP-014-AMOCAS-MATCH | MP-FP-014 / inferred | [MainPipe/design&#95;&#95;functional-points-main-pipe.md&#35;MP-FP-014](../../MainPipe/design__functional-points-main-pipe.md#MP-FP-014) | active | [C55](#case-55), [C82](#case-82), [C85](#case-85), [C87](#case-87), [C83](#case-83), [C84](#case-84), [C86](#case-86) | PASS: 7 |
| S-FP-014-AMOCAS-MISMATCH | MP-FP-014 / inferred | [MainPipe/design&#95;&#95;functional-points-main-pipe.md&#35;MP-FP-014](../../MainPipe/design__functional-points-main-pipe.md#MP-FP-014) | active | [C56](#case-56), [C88](#case-88), [C90](#case-90), [C92](#case-92), [C89](#case-89), [C91](#case-91) | PASS: 6 |
| S-FP-015-BTOT-GROW | MP-FP-015 / inferred | [MainPipe/design&#95;&#95;functional-points-main-pipe.md&#35;MP-FP-015](../../MainPipe/design__functional-points-main-pipe.md#MP-FP-015) | active | [C93](#case-93), [C94](#case-94), [C97](#case-97), [C96](#case-96), [C95](#case-95) | PASS: 5 |
| S-FP-015-BTOT-SATURATE | MP-FP-015 / inferred | [MainPipe/design&#95;&#95;functional-points-main-pipe.md&#35;MP-FP-015](../../MainPipe/design__functional-points-main-pipe.md#MP-FP-015) | active | [C98](#case-98), [C99](#case-99) | PASS: 2 |
| S-FP-016-EXTRA-META-ERROR | MP-FP-016 / open | [MainPipe/design&#95;&#95;functional-points-main-pipe.md&#35;MP-FP-016](../../MainPipe/design__functional-points-main-pipe.md#MP-FP-016) | deferred / OPEN-02：文档要求 extra&#95;meta flag 错误触发 io&#95;error.valid(report&#95;to&#95;beu=0)，当前 RTL 注释称 flag/L2 错误由 L2 上报并仅保留本地正确性位；缺独立合同与端口字段映射。关闭条件：设计负责人确认适用合同版本；承接方：设计负责人及 RERI-BEU 接口。 | No matching call-phase candidates recorded | — |
| S-FP-017-ECC-ERROR | MP-FP-017 / inferred | [MainPipe/design&#95;&#95;functional-points-main-pipe.md&#35;MP-FP-017](../../MainPipe/design__functional-points-main-pipe.md#MP-FP-017) | deferred / C-FP-017 依赖独立 ECC 编码/错误分类合同与 report&#95;to&#95;beu 到 errorSource/severity 映射（OPEN-05/OPEN-02）；缺独立判据和观察映射。关闭条件：设计负责人提供 ECC/flag 位定义与错误报告字段合同；承接方：设计负责人及阵列/ECC 接口合同。 | No matching call-phase candidates recorded | — |
| S-FP-018-SET-CONFLICT | MP-FP-018 / inferred | [MainPipe/design&#95;&#95;functional-points-main-pipe.md&#35;MP-FP-018](../../MainPipe/design__functional-points-main-pipe.md#MP-FP-018) | active | [C65](#case-65), [C101](#case-101) | PASS: 2 |
| S-RESET-BOUNDARY | MP-RESET / open | [MainPipe/MainPipe.sv&#35;L47-L48,L4068 (仅实现事实，非独立依据)](../../MainPipe/MainPipe.sv#L47-L48%2CL4068%20%28%E4%BB%85%E5%AE%9E%E7%8E%B0%E4%BA%8B%E5%AE%9E%EF%BC%8C%E9%9D%9E%E7%8B%AC%E7%AB%8B%E4%BE%9D%E6%8D%AE%29) | deferred / MP-RESET basis=open：reset 断言/释放沿、在途取消终态、复位后首拍 ready/valid 义务无独立合同；不得以清零即正确作为依据。关闭条件：取得接口负责人/设计负责人复位合同；承接方：MainPipe 接口合同。 | No matching call-phase candidates recorded | — |

### Bug / issue records

Failed case count: 2. Current-run issue record count: 2. Independent root-cause count: not established. Each current failure needs its own CASE report.

BUG numbers group suspected-related cases; sharing a BUG number is not a root-cause claim and is not an independent root-cause count. Each current failing nodeid owns one open CASE report.

| Maintained issue | BUG / CASE | Classification | State | Source requirement | Cases |
|---|---|---|---|---|---|
| [docs/bugs/open/BUG-001-CASE-003-wbq阻塞store重放同拍发出miss&#95;req握手/report.md](bugs/open/BUG-001-CASE-003-wbq%E9%98%BB%E5%A1%9Estore%E9%87%8D%E6%94%BE%E5%90%8C%E6%8B%8D%E5%8F%91%E5%87%BAmiss_req%E6%8F%A1%E6%89%8B/report.md) | 001 / 003 | unconfirmed | open | MP-FP-004 | [C31](#case-31) |
| [docs/bugs/open/BUG-001-CASE-004-wbq阻塞重放同拍发出miss&#95;req握手/report.md](bugs/open/BUG-001-CASE-004-wbq%E9%98%BB%E5%A1%9E%E9%87%8D%E6%94%BE%E5%90%8C%E6%8B%8D%E5%8F%91%E5%87%BAmiss_req%E6%8F%A1%E6%89%8B/report.md) | 001 / 004 | unconfirmed | open | MP-FP-006 | [C80](#case-80) |

### Detailed cases

Look up the exact nodeid in [cases.json](../results/20261225T134749Z-f970e336/cases.json) for full phase fields, capture text and truncation counts. Scenario tags refer to the planned contracts above. Implementation status, accepted stimulus, actual comparisons and per-UID completion are not established by this run receipt. Captured messages are not parsed into comparisons, completion or effective seed evidence. Waveform links do not prove analysis or continued file availability.

<a id="case-1"></a>

<details><summary>C1 · PASS · tests/test&#95;basic&#95;api.py::test&#95;atomic&#95;add&#95;hit&#95;returns&#95;old&#95;window&#95;and&#95;writes&#95;sum</summary>

- selftest: false; roles: api; scenario tags: S-FP-005-AMO-HIT
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.19641029788181186 | not recorded |
| call | passed | 0.042493198066949844 | not recorded |
| teardown | passed | 0.2712463678326458 | not recorded |

</details>

<a id="case-2"></a>

<details><summary>C2 · PASS · tests/test&#95;basic&#95;api.py::test&#95;atomic&#95;swap&#95;partial&#95;mask&#95;preserves&#95;unmasked&#95;bytes</summary>

- selftest: false; roles: api; scenario tags: S-FP-005-AMO-HIT
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.21848732302896678 | not recorded |
| call | passed | 0.04069303395226598 | not recorded |
| teardown | passed | 0.2853578708600253 | not recorded |

</details>

<a id="case-3"></a>

<details><summary>C3 · PASS · tests/test&#95;basic&#95;api.py::test&#95;prefetch&#95;hit&#95;writes&#95;only&#95;access&#95;flag</summary>

- selftest: false; roles: api; scenario tags: S-FP-011-PREFETCH-HIT
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.20621824287809432 | not recorded |
| call | passed | 0.03568310500122607 | not recorded |
| teardown | passed | 0.2988720149733126 | not recorded |

</details>

<a id="case-4"></a>

<details><summary>C4 · PASS · tests/test&#95;basic&#95;api.py::test&#95;prefetch&#95;miss&#95;request&#95;and&#95;refill&#95;flags&#91;pf-nonzero&#93;</summary>

- selftest: false; roles: api; scenario tags: S-FP-011-PREFETCH-MISS
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.1985710128210485 | not recorded |
| call | passed | 0.06368366302922368 | not recorded |
| teardown | passed | 0.33553441404365003 | not recorded |

</details>

<a id="case-5"></a>

<details><summary>C5 · PASS · tests/test&#95;basic&#95;api.py::test&#95;prefetch&#95;miss&#95;request&#95;and&#95;refill&#95;flags&#91;pf-zero&#93;</summary>

- selftest: false; roles: api; scenario tags: S-FP-011-PREFETCH-MISS
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.22041345201432705 | not recorded |
| call | passed | 0.08951569208875299 | not recorded |
| teardown | passed | 0.300888713914901 | not recorded |

</details>

<a id="case-6"></a>

<details><summary>C6 · PASS · tests/test&#95;basic&#95;api.py::test&#95;probe&#95;clean&#95;to&#95;branch&#95;has&#95;data&#95;condition&#91;need-data&#93;</summary>

- selftest: false; roles: api; scenario tags: S-FP-007-PROBE-CLEAN-DATA
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.18290120898745954 | not recorded |
| call | passed | 0.034097461961209774 | not recorded |
| teardown | passed | 3.0467833229340613 | not recorded |

</details>

<a id="case-7"></a>

<details><summary>C7 · PASS · tests/test&#95;basic&#95;api.py::test&#95;probe&#95;clean&#95;to&#95;branch&#95;has&#95;data&#95;condition&#91;no-data&#93;</summary>

- selftest: false; roles: api; scenario tags: S-FP-007-PROBE-CLEAN-DATA
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.2022491421084851 | not recorded |
| call | passed | 0.03801490995101631 | not recorded |
| teardown | passed | 0.2555287890136242 | not recorded |

</details>

<a id="case-8"></a>

<details><summary>C8 · PASS · tests/test&#95;basic&#95;api.py::test&#95;probe&#95;clean&#95;unchanged&#95;coh&#95;skips&#95;meta&#95;write</summary>

- selftest: false; roles: api; scenario tags: S-FP-007-PROBE-CLEAN-DATA
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.22755283606238663 | not recorded |
| call | passed | 0.03090282715857029 | not recorded |
| teardown | passed | 0.22945190407335758 | not recorded |

</details>

<a id="case-9"></a>

<details><summary>C9 · PASS · tests/test&#95;basic&#95;api.py::test&#95;probe&#95;coh&#95;param&#95;matrix&#91;branch-toB&#93;</summary>

- selftest: false; roles: api; scenario tags: S-FP-007-PROBE-CLEAN-DATA
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.22340820799581707 | not recorded |
| call | passed | 0.03365106089040637 | not recorded |
| teardown | passed | 0.27683424507267773 | not recorded |

</details>

<a id="case-10"></a>

<details><summary>C10 · PASS · tests/test&#95;basic&#95;api.py::test&#95;probe&#95;coh&#95;param&#95;matrix&#91;branch-toN&#93;</summary>

- selftest: false; roles: api; scenario tags: S-FP-007-PROBE-CLEAN-DATA
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.22126792604103684 | not recorded |
| call | passed | 0.03697450109757483 | not recorded |
| teardown | passed | 0.289824903011322 | not recorded |

</details>

<a id="case-11"></a>

<details><summary>C11 · PASS · tests/test&#95;basic&#95;api.py::test&#95;probe&#95;coh&#95;param&#95;matrix&#91;dirty-toB&#93;</summary>

- selftest: false; roles: api; scenario tags: S-FP-007-PROBE-CLEAN-DATA
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.16768847103230655 | not recorded |
| call | passed | 0.03199398401193321 | not recorded |
| teardown | passed | 0.23346727900207043 | not recorded |

</details>

<a id="case-12"></a>

<details><summary>C12 · PASS · tests/test&#95;basic&#95;api.py::test&#95;probe&#95;coh&#95;param&#95;matrix&#91;dirty-toN&#93;</summary>

- selftest: false; roles: api; scenario tags: S-FP-007-PROBE-CLEAN-DATA
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.16733694286085665 | not recorded |
| call | passed | 0.030837408965453506 | not recorded |
| teardown | passed | 0.2796873040497303 | not recorded |

</details>

<a id="case-13"></a>

<details><summary>C13 · PASS · tests/test&#95;basic&#95;api.py::test&#95;probe&#95;coh&#95;param&#95;matrix&#91;trunk-toN&#93;</summary>

- selftest: false; roles: api; scenario tags: S-FP-007-PROBE-CLEAN-DATA
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.21777983801439404 | not recorded |
| call | passed | 0.0467919169459492 | not recorded |
| teardown | passed | 0.2876882250420749 | not recorded |

</details>

<a id="case-14"></a>

<details><summary>C14 · PASS · tests/test&#95;basic&#95;api.py::test&#95;probe&#95;dirty&#95;to&#95;trunk</summary>

- selftest: false; roles: api; scenario tags: S-FP-007-PROBE-DIRTY
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.16663976502604783 | not recorded |
| call | passed | 0.031186981825158 | not recorded |
| teardown | passed | 0.25607588002458215 | not recorded |

</details>

<a id="case-15"></a>

<details><summary>C15 · PASS · tests/test&#95;basic&#95;api.py::test&#95;probe&#95;miss&#95;reports&#95;ntoN</summary>

- selftest: false; roles: api; scenario tags: S-FP-008-PROBE-MISS
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.1614910450298339 | not recorded |
| call | passed | 0.031442230101674795 | not recorded |
| teardown | passed | 0.23042152216657996 | not recorded |

</details>

<a id="case-16"></a>

<details><summary>C16 · PASS · tests/test&#95;basic&#95;api.py::test&#95;refill&#95;error&#95;flag&#95;passthrough&#91;clear&#93;</summary>

- selftest: false; roles: api; scenario tags: S-FP-010-ERROR-FLAG
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.18264889507554471 | not recorded |
| call | passed | 0.035017395159229636 | not recorded |
| teardown | passed | 0.264409160008654 | not recorded |

</details>

<a id="case-17"></a>

<details><summary>C17 · PASS · tests/test&#95;basic&#95;api.py::test&#95;refill&#95;error&#95;flag&#95;passthrough&#91;corrupt&#93;</summary>

- selftest: false; roles: api; scenario tags: S-FP-010-ERROR-FLAG
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.2750558771658689 | not recorded |
| call | passed | 0.04932182398624718 | not recorded |
| teardown | passed | 0.25899319094605744 | not recorded |

</details>

<a id="case-18"></a>

<details><summary>C18 · PASS · tests/test&#95;basic&#95;api.py::test&#95;refill&#95;error&#95;flag&#95;passthrough&#91;denied&#93;</summary>

- selftest: false; roles: api; scenario tags: S-FP-010-ERROR-FLAG
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.22877221694216132 | not recorded |
| call | passed | 0.04889500420540571 | not recorded |
| teardown | passed | 0.3672915790230036 | not recorded |

</details>

<a id="case-19"></a>

<details><summary>C19 · PASS · tests/test&#95;basic&#95;api.py::test&#95;refill&#95;load&#95;install</summary>

- selftest: false; roles: api; scenario tags: S-FP-009-REFILL-LOAD
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.24557641195133328 | not recorded |
| call | passed | 0.05082969181239605 | not recorded |
| teardown | passed | 0.31754427403211594 | not recorded |

</details>

<a id="case-20"></a>

<details><summary>C20 · PASS · tests/test&#95;basic&#95;api.py::test&#95;refill&#95;store&#95;install</summary>

- selftest: false; roles: api; scenario tags: S-FP-009-REFILL-STORE
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.22577479109168053 | not recorded |
| call | passed | 0.047991804080083966 | not recorded |
| teardown | passed | 0.28049105079844594 | not recorded |

</details>

<a id="case-21"></a>

<details><summary>C21 · PASS · tests/test&#95;basic&#95;api.py::test&#95;store&#95;hit&#95;full&#95;bank&#95;mask&#95;skips&#95;readline</summary>

- selftest: false; roles: api; scenario tags: S-FP-002-STORE-MASK
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.17019596602767706 | not recorded |
| call | passed | 0.02960164099931717 | not recorded |
| teardown | passed | 0.3393826049286872 | not recorded |

</details>

<a id="case-22"></a>

<details><summary>C22 · PASS · tests/test&#95;basic&#95;api.py::test&#95;store&#95;hit&#95;full&#95;line&#95;dirty&#95;no&#95;meta&#95;write</summary>

- selftest: false; roles: api; scenario tags: S-FP-001-STORE-HIT
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.16755711287260056 | not recorded |
| call | passed | 0.03068677196279168 | not recorded |
| teardown | passed | 0.30093027302064 | not recorded |

</details>

<a id="case-23"></a>

<details><summary>C23 · PASS · tests/test&#95;basic&#95;api.py::test&#95;store&#95;hit&#95;full&#95;line&#95;trunk&#95;to&#95;dirty</summary>

- selftest: false; roles: api; scenario tags: S-FP-001-STORE-HIT
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.22864427487365901 | not recorded |
| call | passed | 0.0419723610393703 | not recorded |
| teardown | passed | 0.2555059469304979 | not recorded |

</details>

<a id="case-24"></a>

<details><summary>C24 · PASS · tests/test&#95;basic&#95;api.py::test&#95;store&#95;hit&#95;mask&#95;forms&#91;aligned-word&#93;</summary>

- selftest: false; roles: api; scenario tags: S-FP-002-STORE-MASK
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.25329210702329874 | not recorded |
| call | passed | 0.04166144412010908 | not recorded |
| teardown | passed | 0.3475555449258536 | not recorded |

</details>

<a id="case-25"></a>

<details><summary>C25 · PASS · tests/test&#95;basic&#95;api.py::test&#95;store&#95;hit&#95;mask&#95;forms&#91;low-8b&#93;</summary>

- selftest: false; roles: api; scenario tags: S-FP-002-STORE-MASK
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.24356267810799181 | not recorded |
| call | passed | 0.04008148983120918 | not recorded |
| teardown | passed | 0.30347386305220425 | not recorded |

</details>

<a id="case-26"></a>

<details><summary>C26 · PASS · tests/test&#95;basic&#95;api.py::test&#95;store&#95;hit&#95;mask&#95;forms&#91;partial-bank&#93;</summary>

- selftest: false; roles: api; scenario tags: S-FP-002-STORE-MASK
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.20712709287181497 | not recorded |
| call | passed | 0.03901359788142145 | not recorded |
| teardown | passed | 0.28549019107595086 | not recorded |

</details>

<a id="case-27"></a>

<details><summary>C27 · PASS · tests/test&#95;basic&#95;api.py::test&#95;store&#95;hit&#95;partial&#95;byte&#95;mask</summary>

- selftest: false; roles: api; scenario tags: S-FP-002-STORE-MASK
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.20906383404508233 | not recorded |
| call | passed | 0.04142198897898197 | not recorded |
| teardown | passed | 0.304690508171916 | not recorded |

</details>

<a id="case-28"></a>

<details><summary>C28 · PASS · tests/test&#95;basic&#95;api.py::test&#95;store&#95;miss&#95;replay&#95;then&#95;retry</summary>

- selftest: false; roles: api; scenario tags: S-FP-004-STORE-REPLAY
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.18938932102173567 | not recorded |
| call | passed | 0.05102205090224743 | not recorded |
| teardown | passed | 0.27252311795018613 | not recorded |

</details>

<a id="case-29"></a>

<details><summary>C29 · PASS · tests/test&#95;basic&#95;api.py::test&#95;store&#95;miss&#95;request&#95;fields&#95;and&#95;response&#91;full-line&#93;</summary>

- selftest: false; roles: api; scenario tags: S-FP-003-STORE-MISS
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.23173369001597166 | not recorded |
| call | passed | 0.03398068412207067 | not recorded |
| teardown | passed | 0.25095612299628556 | not recorded |

</details>

<a id="case-30"></a>

<details><summary>C30 · PASS · tests/test&#95;basic&#95;api.py::test&#95;store&#95;miss&#95;request&#95;fields&#95;and&#95;response&#91;partial&#93;</summary>

- selftest: false; roles: api; scenario tags: S-FP-003-STORE-MISS
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.23236146196722984 | not recorded |
| call | passed | 0.037777456222102046 | not recorded |
| teardown | passed | 0.26118843094445765 | not recorded |

</details>

<a id="case-31"></a>

<details><summary>C31 · FAIL · tests/test&#95;basic&#95;api.py::test&#95;store&#95;miss&#95;wbq&#95;block&#95;replay&#95;then&#95;retry</summary>

- selftest: false; roles: api; scenario tags: S-FP-004-STORE-REPLAY
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation
- Associated issues: [docs/bugs/open/BUG-001-CASE-003-wbq阻塞store重放同拍发出miss&#95;req握手/report.md](bugs/open/BUG-001-CASE-003-wbq%E9%98%BB%E5%A1%9Estore%E9%87%8D%E6%94%BE%E5%90%8C%E6%8B%8D%E5%8F%91%E5%87%BAmiss_req%E6%8F%A1%E6%89%8B/report.md)

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.21875569387339056 | not recorded |
| call | failed | 0.03312590019777417 | not recorded |
| teardown | passed | 0.3055392459500581 | not recorded |

**call failure:** env = &lt;env.runtime.MainPipeEnv object at 0x755b3f7b7980&gt;<br><br>    @pytest.mark.api<br>    @pytest.mark.scenario(&quot;S-FP-004-STORE-REPLAY&quot;)<br>    async def test&#95;store&#95;miss&#95;wbq&#95;block&#95;replay&#95;then&#95;retry(env):<br>        set&#95;index, tag, req&#95;id = 21, 0x555, 22<br>        vaddr = &#95;vaddr&#95;for(set&#95;index)<br>        addr = &#95;addr&#95; … (see cases.json) … x755b3e33eb00&gt;(&&#35;x27;io&#95;miss&#95;req&#95;ready&&#35;x27;, 0)<br>E            +    where &lt;built-in method get of dict object at 0x755b3e33eb00&gt; = {&&#35;x27;clock&&#35;x27;: 0, &&#35;x27;io&#95;access&#95;flag&#95;write&#95;bits&#95;flag&&#35;x27;: 1, &&#35;x27;io&#95;access&#95;flag&#95;write&#95;bits&#95;idx&&#35;x27;: 241, &&#35;x27;io&#95;access&#95;flag&#95;write&#95;bits&#95;way&#95;en&&#35;x27;: 6, ...}.get<br><br>tests/test&#95;basic&#95;api.py:689: AssertionError

</details>

<a id="case-32"></a>

<details><summary>C32 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;bundle&#95;claim&#95;conflict&#95;and&#95;output&#95;rejection</summary>

- selftest: false; roles: —; scenario tags: —
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.1837762959767133 | not recorded |
| call | passed | 0.0017338341567665339 | not recorded |
| teardown | passed | 0.241908289026469 | not recorded |

</details>

<a id="case-33"></a>

<details><summary>C33 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;bundle&#95;drive&#95;requires&#95;claim&#95;and&#95;complete&#95;shape</summary>

- selftest: false; roles: —; scenario tags: —
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.15932930493727326 | not recorded |
| call | passed | 0.0014938870444893837 | not recorded |
| teardown | passed | 0.23519286792725325 | not recorded |

</details>

<a id="case-34"></a>

<details><summary>C34 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;bundle&#95;maps&#95;all&#95;exported&#95;ports</summary>

- selftest: false; roles: —; scenario tags: —
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.2536640749312937 | not recorded |
| call | passed | 0.0005957791581749916 | not recorded |
| teardown | passed | 3.4960153901483864 | not recorded |

</details>

<a id="case-35"></a>

<details><summary>C35 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;bundle&#95;preserves&#95;observation&#95;gaps</summary>

- selftest: false; roles: —; scenario tags: —
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.15834742598235607 | not recorded |
| call | passed | 0.0005148558411747217 | not recorded |
| teardown | passed | 0.24368096399120986 | not recorded |

</details>

<a id="case-36"></a>

<details><summary>C36 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;bundle&#95;rejects&#95;direction&#95;mismatch</summary>

- selftest: false; roles: —; scenario tags: —
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.13410063204355538 | not recorded |
| call | passed | 0.0037854108959436417 | not recorded |
| teardown | passed | 0.2523253648541868 | not recorded |

</details>

<a id="case-37"></a>

<details><summary>C37 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;bundle&#95;rejects&#95;missing&#95;declared&#95;port</summary>

- selftest: false; roles: —; scenario tags: —
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.13303086487576365 | not recorded |
| call | passed | 0.001583389937877655 | not recorded |
| teardown | passed | 0.25507590593770146 | not recorded |

</details>

<a id="case-38"></a>

<details><summary>C38 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;bundle&#95;rejects&#95;unexpected&#95;exported&#95;port</summary>

- selftest: false; roles: —; scenario tags: —
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.1921348429750651 | not recorded |
| call | passed | 0.002109027933329344 | not recorded |
| teardown | passed | 0.3723401380702853 | not recorded |

</details>

<a id="case-39"></a>

<details><summary>C39 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;bundle&#95;rejects&#95;width&#95;mismatch</summary>

- selftest: false; roles: —; scenario tags: —
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.1630858110729605 | not recorded |
| call | passed | 0.004615728044882417 | not recorded |
| teardown | passed | 0.25692912796512246 | not recorded |

</details>

<a id="case-40"></a>

<details><summary>C40 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;bundle&#95;role&#95;port&#95;table&#95;covers&#95;inputs</summary>

- selftest: false; roles: —; scenario tags: —
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.19979121396318078 | not recorded |
| call | passed | 0.000858549028635025 | not recorded |
| teardown | passed | 0.22855645301751792 | not recorded |

</details>

<a id="case-41"></a>

<details><summary>C41 · PASS · tests/test&#95;coverage&#95;model.py::test&#95;coverage&#95;model&#95;selfcheck</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00024315901100635529 | not recorded |
| call | passed | 0.017000951804220676 | not recorded |
| teardown | passed | 0.00013807113282382488 | not recorded |

</details>

<a id="case-42"></a>

<details><summary>C42 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;accepted&#95;not&#95;completed&#95;negative</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.21082442300394177 | not recorded |
| call | passed | 0.05646133818663657 | not recorded |
| teardown | passed | 3.4821780889760703 | not recorded |

</details>

<a id="case-43"></a>

<details><summary>C43 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;drop&#95;response&#95;negative</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.17931752698495984 | not recorded |
| call | passed | 0.06401353585533798 | not recorded |
| teardown | passed | 0.3095457919407636 | not recorded |

</details>

<a id="case-44"></a>

<details><summary>C44 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;duplicate&#95;response&#95;negative</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.2045522779226303 | not recorded |
| call | passed | 0.03871342889033258 | not recorded |
| teardown | passed | 0.32351341703906655 | not recorded |

</details>

<a id="case-45"></a>

<details><summary>C45 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;request&#95;validation</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.21969626704230905 | not recorded |
| call | passed | 0.001302079064771533 | not recorded |
| teardown | passed | 0.32999076205305755 | not recorded |

</details>

<a id="case-46"></a>

<details><summary>C46 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;store&#95;hit&#95;positive</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.16785220499150455 | not recorded |
| call | passed | 0.02899999707005918 | not recorded |
| teardown | passed | 0.23295826301909983 | not recorded |

</details>

<a id="case-47"></a>

<details><summary>C47 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;store&#95;partial&#95;byte&#95;positive</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.168645148165524 | not recorded |
| call | passed | 0.03302057716064155 | not recorded |
| teardown | passed | 0.23089063190855086 | not recorded |

</details>

<a id="case-48"></a>

<details><summary>C48 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;wrong&#95;field&#95;negative</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.16988280415534973 | not recorded |
| call | passed | 0.02667320379987359 | not recorded |
| teardown | passed | 0.2325947959907353 | not recorded |

</details>

<a id="case-49"></a>

<details><summary>C49 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;wrong&#95;identity&#95;negative</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.16890854900702834 | not recorded |
| call | passed | 0.034600508864969015 | not recorded |
| teardown | passed | 0.22960597509518266 | not recorded |

</details>

<a id="case-50"></a>

<details><summary>C50 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;zero&#95;accept&#95;negative</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.22353058401495218 | not recorded |
| call | passed | 0.03716153302229941 | not recorded |
| teardown | passed | 0.3400304219685495 | not recorded |

</details>

<a id="case-51"></a>

<details><summary>C51 · PASS · tests/test&#95;native&#95;fixture.py::test&#95;native&#95;dut&#95;fixture</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.18887045606970787 | not recorded |
| call | passed | 0.0006149921100586653 | not recorded |
| teardown | passed | 0.26540637598372996 | not recorded |

</details>

<a id="case-52"></a>

<details><summary>C52 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;addr&#95;way</summary>

- selftest: false; roles: random; scenario tags: S-FP-012-ADDR-WAY
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.17135709105059505 | not recorded |
| call | passed | 0.028368190862238407 | not recorded |
| teardown | passed | 0.253927816869691 | not recorded |

</details>

<a id="case-53"></a>

<details><summary>C53 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;amo&#95;hit</summary>

- selftest: false; roles: random; scenario tags: S-FP-005-AMO-HIT
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.1675502599682659 | not recorded |
| call | passed | 0.03458283096551895 | not recorded |
| teardown | passed | 0.2393208430148661 | not recorded |

</details>

<a id="case-54"></a>

<details><summary>C54 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;amo&#95;miss&#95;refill</summary>

- selftest: false; roles: random; scenario tags: S-FP-006-AMO-MISS-REFILL
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.17569443094544113 | not recorded |
| call | passed | 0.048475446878001094 | not recorded |
| teardown | passed | 0.29042807104997337 | not recorded |

</details>

<a id="case-55"></a>

<details><summary>C55 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;amocas&#95;match</summary>

- selftest: false; roles: random; scenario tags: S-FP-014-AMOCAS-MATCH
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.21739844209514558 | not recorded |
| call | passed | 0.04683606303296983 | not recorded |
| teardown | passed | 0.29307571495883167 | not recorded |

</details>

<a id="case-56"></a>

<details><summary>C56 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;amocas&#95;mismatch</summary>

- selftest: false; roles: random; scenario tags: S-FP-014-AMOCAS-MISMATCH
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.1826972751878202 | not recorded |
| call | passed | 0.03336876421235502 | not recorded |
| teardown | passed | 0.26350700994953513 | not recorded |

</details>

<a id="case-57"></a>

<details><summary>C57 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;prefetch&#95;hit</summary>

- selftest: false; roles: random; scenario tags: S-FP-011-PREFETCH-HIT
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.17470638686791062 | not recorded |
| call | passed | 0.029178649885579944 | not recorded |
| teardown | passed | 3.1380330638494343 | not recorded |

</details>

<a id="case-58"></a>

<details><summary>C58 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;prefetch&#95;miss</summary>

- selftest: false; roles: random; scenario tags: S-FP-011-PREFETCH-MISS
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.16974667902104557 | not recorded |
| call | passed | 0.04276746395044029 | not recorded |
| teardown | passed | 0.23756483593024313 | not recorded |

</details>

<a id="case-59"></a>

<details><summary>C59 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;probe&#95;clean&#95;data</summary>

- selftest: false; roles: random; scenario tags: S-FP-007-PROBE-CLEAN-DATA
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.2414632469881326 | not recorded |
| call | passed | 0.04193845298141241 | not recorded |
| teardown | passed | 0.2891303990036249 | not recorded |

</details>

<a id="case-60"></a>

<details><summary>C60 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;probe&#95;dirty</summary>

- selftest: false; roles: random; scenario tags: S-FP-007-PROBE-DIRTY
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.17954947194084525 | not recorded |
| call | passed | 0.04892899212427437 | not recorded |
| teardown | passed | 0.3334660071413964 | not recorded |

</details>

<a id="case-61"></a>

<details><summary>C61 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;probe&#95;miss</summary>

- selftest: false; roles: random; scenario tags: S-FP-008-PROBE-MISS
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.17348388698883355 | not recorded |
| call | passed | 0.0352121249306947 | not recorded |
| teardown | passed | 0.2784477591048926 | not recorded |

</details>

<a id="case-62"></a>

<details><summary>C62 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;refill&#95;error&#95;flag</summary>

- selftest: false; roles: random; scenario tags: S-FP-010-ERROR-FLAG
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.16825196309946477 | not recorded |
| call | passed | 0.031753467163071036 | not recorded |
| teardown | passed | 0.240885267034173 | not recorded |

</details>

<a id="case-63"></a>

<details><summary>C63 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;refill&#95;load</summary>

- selftest: false; roles: random; scenario tags: S-FP-009-REFILL-LOAD
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.49406842910684645 | not recorded |
| call | passed | 0.03561847610399127 | not recorded |
| teardown | passed | 0.25987200904637575 | not recorded |

</details>

<a id="case-64"></a>

<details><summary>C64 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;refill&#95;store</summary>

- selftest: false; roles: random; scenario tags: S-FP-009-REFILL-STORE
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.16984984488226473 | not recorded |
| call | passed | 0.033046226017177105 | not recorded |
| teardown | passed | 0.2372426970396191 | not recorded |

</details>

<a id="case-65"></a>

<details><summary>C65 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;set&#95;conflict</summary>

- selftest: false; roles: random; scenario tags: S-FP-018-SET-CONFLICT
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.16988215688616037 | not recorded |
| call | passed | 0.041041707852855325 | not recorded |
| teardown | passed | 0.2749386769719422 | not recorded |

</details>

<a id="case-66"></a>

<details><summary>C66 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;store&#95;hit&#95;full&#95;line</summary>

- selftest: false; roles: random; scenario tags: S-FP-001-STORE-HIT
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.2384639570955187 | not recorded |
| call | passed | 0.03625933383591473 | not recorded |
| teardown | passed | 0.26246182690374553 | not recorded |

</details>

<a id="case-67"></a>

<details><summary>C67 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;store&#95;mask&#95;forms</summary>

- selftest: false; roles: random; scenario tags: S-FP-002-STORE-MASK
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.1866384381428361 | not recorded |
| call | passed | 0.052994475001469254 | not recorded |
| teardown | passed | 0.29323579114861786 | not recorded |

</details>

<a id="case-68"></a>

<details><summary>C68 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;store&#95;miss&#95;fields</summary>

- selftest: false; roles: random; scenario tags: S-FP-003-STORE-MISS
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.19051395589485765 | not recorded |
| call | passed | 0.03558313590474427 | not recorded |
| teardown | passed | 0.2450098767876625 | not recorded |

</details>

<a id="case-69"></a>

<details><summary>C69 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;addr&#95;way&#95;index&#95;and&#95;write&#95;target&#91;amo-set240-way1&#93;</summary>

- selftest: false; roles: api; scenario tags: S-FP-012-ADDR-WAY
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.16739351791329682 | not recorded |
| call | passed | 0.03266749205067754 | not recorded |
| teardown | passed | 0.2980351750738919 | not recorded |

</details>

<a id="case-70"></a>

<details><summary>C70 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;addr&#95;way&#95;index&#95;and&#95;write&#95;target&#91;amo-set255-way2&#93;</summary>

- selftest: false; roles: api; scenario tags: S-FP-012-ADDR-WAY
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.17214846215210855 | not recorded |
| call | passed | 0.033199653029441833 | not recorded |
| teardown | passed | 0.2634554950054735 | not recorded |

</details>

<a id="case-71"></a>

<details><summary>C71 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;addr&#95;way&#95;index&#95;and&#95;write&#95;target&#91;refill-set2-way1-taglow&#93;</summary>

- selftest: false; roles: api; scenario tags: S-FP-012-ADDR-WAY
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.21043953392654657 | not recorded |
| call | passed | 0.04048893810249865 | not recorded |
| teardown | passed | 0.2700946719851345 | not recorded |

</details>

<a id="case-72"></a>

<details><summary>C72 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;addr&#95;way&#95;index&#95;and&#95;write&#95;target&#91;refill-set200-way0-tagmid&#93;</summary>

- selftest: false; roles: api; scenario tags: S-FP-012-ADDR-WAY
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.2271650789771229 | not recorded |
| call | passed | 0.031411857111379504 | not recorded |
| teardown | passed | 0.23604093305766582 | not recorded |

</details>

<a id="case-73"></a>

<details><summary>C73 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;addr&#95;way&#95;index&#95;and&#95;write&#95;target&#91;refill-set250-way2-tagmid&#93;</summary>

- selftest: false; roles: api; scenario tags: S-FP-012-ADDR-WAY
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.17049990501254797 | not recorded |
| call | passed | 0.03304729796946049 | not recorded |
| teardown | passed | 0.24066300690174103 | not recorded |

</details>

<a id="case-74"></a>

<details><summary>C74 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;addr&#95;way&#95;index&#95;and&#95;write&#95;target&#91;refill-set255-way3-taghigh&#93;</summary>

- selftest: false; roles: api; scenario tags: S-FP-012-ADDR-WAY
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.1693707900121808 | not recorded |
| call | passed | 0.032051781890913844 | not recorded |
| teardown | passed | 0.26327450992539525 | not recorded |

</details>

<a id="case-75"></a>

<details><summary>C75 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;addr&#95;way&#95;index&#95;and&#95;write&#95;target&#91;store-set0-way0&#93;</summary>

- selftest: false; roles: api; scenario tags: S-FP-012-ADDR-WAY
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.21874389797449112 | not recorded |
| call | passed | 0.043599070981144905 | not recorded |
| teardown | passed | 0.33055689092725515 | not recorded |

</details>

<a id="case-76"></a>

<details><summary>C76 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;addr&#95;way&#95;index&#95;and&#95;write&#95;target&#91;store-set1-way3&#93;</summary>

- selftest: false; roles: api; scenario tags: S-FP-012-ADDR-WAY
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.17048750794492662 | not recorded |
| call | passed | 0.03204506798647344 | not recorded |
| teardown | passed | 0.272562141995877 | not recorded |

</details>

<a id="case-77"></a>

<details><summary>C77 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;addr&#95;way&#95;index&#95;and&#95;write&#95;target&#91;store-set63-way2&#93;</summary>

- selftest: false; roles: api; scenario tags: S-FP-012-ADDR-WAY
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.17003094218671322 | not recorded |
| call | passed | 0.029063781024888158 | not recorded |
| teardown | passed | 0.252924419939518 | not recorded |

</details>

<a id="case-78"></a>

<details><summary>C78 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;amo&#95;miss&#95;refill&#95;completes&#95;unique&#95;response</summary>

- selftest: false; roles: api; scenario tags: S-FP-006-AMO-MISS-REFILL
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.22392599587328732 | not recorded |
| call | passed | 0.09030368993990123 | not recorded |
| teardown | passed | 0.3143963390029967 | not recorded |

</details>

<a id="case-79"></a>

<details><summary>C79 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;amo&#95;replay&#95;then&#95;retry&#95;completes&#91;miss&#95;ready&#95;low&#93;</summary>

- selftest: false; roles: api; scenario tags: S-FP-006-AMO-REPLAY
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.21959559503011405 | not recorded |
| call | passed | 0.08999602613039315 | not recorded |
| teardown | passed | 0.27569077303633094 | not recorded |

</details>

<a id="case-80"></a>

<details><summary>C80 · FAIL · tests/test&#95;scenario&#95;templates.py::test&#95;amo&#95;replay&#95;then&#95;retry&#95;completes&#91;wbq&#95;block&#93;</summary>

- selftest: false; roles: api; scenario tags: S-FP-006-AMO-REPLAY
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation
- Associated issues: [docs/bugs/open/BUG-001-CASE-004-wbq阻塞重放同拍发出miss&#95;req握手/report.md](bugs/open/BUG-001-CASE-004-wbq%E9%98%BB%E5%A1%9E%E9%87%8D%E6%94%BE%E5%90%8C%E6%8B%8D%E5%8F%91%E5%87%BAmiss_req%E6%8F%A1%E6%89%8B/report.md)

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.26484429696574807 | not recorded |
| call | failed | 0.027706032153218985 | not recorded |
| teardown | passed | 0.30283635086379945 | not recorded |

**call failure:** env = &lt;env.runtime.MainPipeEnv object at 0x755b3e49a420&gt;, cause = &&#35;x27;wbq&#95;block&&#35;x27;<br><br>    @pytest.mark.api<br>    @pytest.mark.scenario(&quot;S-FP-006-AMO-REPLAY&quot;)<br>    @pytest.mark.parametrize(&quot;cause&quot;, &#91;&quot;miss&#95;ready&#95;low&quot;, &quot;wbq&#95;block&quot;&#93;)<br>    async def test&#95;amo&#95;replay&#95;then&#95;retry&#95;completes(env, cause):<br>        set&#95;inde … (see cases.json) … 91c0&gt;(&&#35;x27;io&#95;miss&#95;req&#95;ready&&#35;x27;, 0)<br>E            +    where &lt;built-in method get of dict object at 0x755b3ddb91c0&gt; = {&&#35;x27;clock&&#35;x27;: 0, &&#35;x27;io&#95;access&#95;flag&#95;write&#95;bits&#95;flag&&#35;x27;: 1, &&#35;x27;io&#95;access&#95;flag&#95;write&#95;bits&#95;idx&&#35;x27;: 241, &&#35;x27;io&#95;access&#95;flag&#95;write&#95;bits&#95;way&#95;en&&#35;x27;: 6, ...}.get<br><br>tests/test&#95;scenario&#95;templates.py:485: AssertionError

</details>

<a id="case-81"></a>

<details><summary>C81 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;amo&#95;swap&#95;replay&#95;miss&#95;ready&#95;low&#95;then&#95;retry</summary>

- selftest: false; roles: api; scenario tags: S-FP-006-AMO-REPLAY
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.2348837498575449 | not recorded |
| call | passed | 0.08545627212151885 | not recorded |
| teardown | passed | 0.3073508769739419 | not recorded |

</details>

<a id="case-82"></a>

<details><summary>C82 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;amocas&#95;match&#95;writes&#95;replacement&#91;casb-w0&#93;</summary>

- selftest: false; roles: api; scenario tags: S-FP-014-AMOCAS-MATCH
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.22295306785963476 | not recorded |
| call | passed | 0.04143165401183069 | not recorded |
| teardown | passed | 0.3183715441264212 | not recorded |

</details>

<a id="case-83"></a>

<details><summary>C83 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;amocas&#95;match&#95;writes&#95;replacement&#91;casd-w3&#93;</summary>

- selftest: false; roles: api; scenario tags: S-FP-014-AMOCAS-MATCH
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.2068536328151822 | not recorded |
| call | passed | 0.033614493906497955 | not recorded |
| teardown | passed | 0.2770074778236449 | not recorded |

</details>

<a id="case-84"></a>

<details><summary>C84 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;amocas&#95;match&#95;writes&#95;replacement&#91;casd-w7&#93;</summary>

- selftest: false; roles: api; scenario tags: S-FP-014-AMOCAS-MATCH
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.1945662230718881 | not recorded |
| call | passed | 0.03439262602478266 | not recorded |
| teardown | passed | 0.3332568740006536 | not recorded |

</details>

<a id="case-85"></a>

<details><summary>C85 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;amocas&#95;match&#95;writes&#95;replacement&#91;cash-w1&#93;</summary>

- selftest: false; roles: api; scenario tags: S-FP-014-AMOCAS-MATCH
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.22725662495940924 | not recorded |
| call | passed | 0.04529107501730323 | not recorded |
| teardown | passed | 0.303702468983829 | not recorded |

</details>

<a id="case-86"></a>

<details><summary>C86 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;amocas&#95;match&#95;writes&#95;replacement&#91;casq-w4&#93;</summary>

- selftest: false; roles: api; scenario tags: S-FP-014-AMOCAS-MATCH
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.23377462103962898 | not recorded |
| call | passed | 0.051085849991068244 | not recorded |
| teardown | passed | 0.358896825928241 | not recorded |

</details>

<a id="case-87"></a>

<details><summary>C87 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;amocas&#95;match&#95;writes&#95;replacement&#91;casw-w2&#93;</summary>

- selftest: false; roles: api; scenario tags: S-FP-014-AMOCAS-MATCH
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.24564376613125205 | not recorded |
| call | passed | 0.04008062300272286 | not recorded |
| teardown | passed | 0.311754132155329 | not recorded |

</details>

<a id="case-88"></a>

<details><summary>C88 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;amocas&#95;mismatch&#95;skips&#95;data&#95;write&#91;casb-w0&#93;</summary>

- selftest: false; roles: api; scenario tags: S-FP-014-AMOCAS-MISMATCH
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.2074020600412041 | not recorded |
| call | passed | 0.03699194989167154 | not recorded |
| teardown | passed | 0.3237349991686642 | not recorded |

</details>

<a id="case-89"></a>

<details><summary>C89 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;amocas&#95;mismatch&#95;skips&#95;data&#95;write&#91;casd-w3&#93;</summary>

- selftest: false; roles: api; scenario tags: S-FP-014-AMOCAS-MISMATCH
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.21026396984234452 | not recorded |
| call | passed | 0.03781132400035858 | not recorded |
| teardown | passed | 0.2628079829737544 | not recorded |

</details>

<a id="case-90"></a>

<details><summary>C90 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;amocas&#95;mismatch&#95;skips&#95;data&#95;write&#91;cash-w1&#93;</summary>

- selftest: false; roles: api; scenario tags: S-FP-014-AMOCAS-MISMATCH
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.2335385021287948 | not recorded |
| call | passed | 0.048561512026935816 | not recorded |
| teardown | passed | 0.3762227308470756 | not recorded |

</details>

<a id="case-91"></a>

<details><summary>C91 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;amocas&#95;mismatch&#95;skips&#95;data&#95;write&#91;casq-w4&#93;</summary>

- selftest: false; roles: api; scenario tags: S-FP-014-AMOCAS-MISMATCH
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.18810063204728067 | not recorded |
| call | passed | 0.03085844195447862 | not recorded |
| teardown | passed | 0.2735642921179533 | not recorded |

</details>

<a id="case-92"></a>

<details><summary>C92 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;amocas&#95;mismatch&#95;skips&#95;data&#95;write&#91;casw-w2&#93;</summary>

- selftest: false; roles: api; scenario tags: S-FP-014-AMOCAS-MISMATCH
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.2872544361744076 | not recorded |
| call | passed | 0.03958730003796518 | not recorded |
| teardown | passed | 3.526427835924551 | not recorded |

</details>

<a id="case-93"></a>

<details><summary>C93 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;btot&#95;grow&#95;miss&#95;and&#95;refill&#91;btot0-way0&#93;</summary>

- selftest: false; roles: api; scenario tags: S-FP-015-BTOT-GROW
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.16906020208261907 | not recorded |
| call | passed | 0.04667143593542278 | not recorded |
| teardown | passed | 0.2417352949269116 | not recorded |

</details>

<a id="case-94"></a>

<details><summary>C94 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;btot&#95;grow&#95;miss&#95;and&#95;refill&#91;btot1-way1&#93;</summary>

- selftest: false; roles: api; scenario tags: S-FP-015-BTOT-GROW
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.16732351086102426 | not recorded |
| call | passed | 0.04701398895122111 | not recorded |
| teardown | passed | 0.23731553507968783 | not recorded |

</details>

<a id="case-95"></a>

<details><summary>C95 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;btot&#95;grow&#95;miss&#95;and&#95;refill&#91;btot2-free-way0&#93;</summary>

- selftest: false; roles: api; scenario tags: S-FP-015-BTOT-GROW
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.19328905083239079 | not recorded |
| call | passed | 0.0593872859608382 | not recorded |
| teardown | passed | 0.2658080661203712 | not recorded |

</details>

<a id="case-96"></a>

<details><summary>C96 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;btot&#95;grow&#95;miss&#95;and&#95;refill&#91;btot2-free-way1&#93;</summary>

- selftest: false; roles: api; scenario tags: S-FP-015-BTOT-GROW
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.16809223406016827 | not recorded |
| call | passed | 0.04561307094991207 | not recorded |
| teardown | passed | 3.147204556968063 | not recorded |

</details>

<a id="case-97"></a>

<details><summary>C97 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;btot&#95;grow&#95;miss&#95;and&#95;refill&#91;btot2-way2&#93;</summary>

- selftest: false; roles: api; scenario tags: S-FP-015-BTOT-GROW
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.16844992199912667 | not recorded |
| call | passed | 0.04510704893618822 | not recorded |
| teardown | passed | 0.2368484348990023 | not recorded |

</details>

<a id="case-98"></a>

<details><summary>C98 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;btot&#95;saturate&#95;cancel&#95;and&#95;replay&#91;btot3&#93;</summary>

- selftest: false; roles: api; scenario tags: S-FP-015-BTOT-SATURATE
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.18406564113683999 | not recorded |
| call | passed | 0.03513466496951878 | not recorded |
| teardown | passed | 0.263988264137879 | not recorded |

</details>

<a id="case-99"></a>

<details><summary>C99 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;btot&#95;saturate&#95;cancel&#95;and&#95;replay&#91;btot4&#93;</summary>

- selftest: false; roles: api; scenario tags: S-FP-015-BTOT-SATURATE
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.2817330958787352 | not recorded |
| call | passed | 0.039003063924610615 | not recorded |
| teardown | passed | 0.2959474411327392 | not recorded |

</details>

<a id="case-100"></a>

<details><summary>C100 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;probe&#95;wb&#95;backpressure&#95;holds&#95;until&#95;ready</summary>

- selftest: false; roles: api; scenario tags: S-FP-007-WB-BACKPRESSURE
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.205115427961573 | not recorded |
| call | passed | 0.050432100193575025 | not recorded |
| teardown | passed | 0.28736601094715297 | not recorded |

</details>

<a id="case-101"></a>

<details><summary>C101 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;set&#95;conflict&#95;skid&#95;holds&#95;and&#95;orders&#95;two&#95;stores</summary>

- selftest: false; roles: api; scenario tags: S-FP-018-SET-CONFLICT
- declared_native_seed: 37646; effective native seed: not proved by receipt.
- Native DUT: class: DUTMainPipe; source: /home/piyan/XS/workspace/output/task-000007/workspace/ut&#95;project/dut/MainPipe/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8d0b2531b6a1c1b7d1113437bcccdbe2bbfda661f746eba0e378485c02efa0cf
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.21521389205008745 | not recorded |
| call | passed | 0.06320415809750557 | not recorded |
| teardown | passed | 0.2769382609985769 | not recorded |

</details>

### Run provenance and original artifacts

- Recorded runtime: python: /home/piyan/.venvs/ucagent/bin/python; toffee&#95;module: /home/piyan/.venvs/ucagent/lib/python3.12/site-packages/toffee/&#95;&#95;init&#95;&#95;.py; toffee&#95;version: 2.4.1; xcomm&#95;version: 2.1.0
- Recorded selection: keyword: ; markers: ; targets: tests
- Recorded exit code: 1 (not a hardware verdict)
- Source-map identity: files: 51; sha256: 7ec73ff78aa9fd4a61cbaece15d6a8365f43ab541d99c04bafdcd519bd501cf3
- Receipt signature: 185844ff34d8ac3b80238dd12b6c40e96a66f25bfa8ceede7c0dadeadfa23fa7

The receipt and manifest retain source hashes and build identities. Equal requested or declared seeds do not establish identical native stimulus across versions.

- [results/20261225T134749Z-f970e336/cases.json](../results/20261225T134749Z-f970e336/cases.json)
- [results/20261225T134749Z-f970e336/junit.xml](../results/20261225T134749Z-f970e336/junit.xml)
- [results/20261225T134749Z-f970e336/manifest.json](../results/20261225T134749Z-f970e336/manifest.json)
- [results/20261225T134749Z-f970e336/receipt.json](../results/20261225T134749Z-f970e336/receipt.json)
- [results/20261225T134749Z-f970e336/stderr.log](../results/20261225T134749Z-f970e336/stderr.log)
- [results/20261225T134749Z-f970e336/stdout.log](../results/20261225T134749Z-f970e336/stdout.log)

<!-- toffee-ut-summary:end -->
