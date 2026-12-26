
# DCache 验证交付报告

## 当前结论

本任务当前有效签名全量为 `results/20261226T043012Z-eba986db`（full_selection=true，requested seed=124186），共 49 个 pytest 节点：40 PASS、8 UNCERTAIN、1 FAIL（其中 7 个 selftest 全部 PASS，42 个功能候选节点为 33 PASS / 8 UNCERTAIN / 1 FAIL）。当前整体交付状态为 **FAIL**，不是硬件验收通过：唯一失败节点为 `tests/test_scenario_templates.py::test_err_refill_d_denied_corrupt_error_propagation`（场景 S-ERR-REFILL，call 阶段断言失败），已对应在册 open 报告 [BUG-001-CASE-002：D 通道 denied/corrupt refill 未产生 io_error_valid 事件](bugs/open/BUG-001-CASE-002-denied_corrupt_refill_no_io_error/report.md)，分类保持 `unconfirmed`。旧轮报告 [BUG-001-CASE-001](bugs/open/BUG-001-CASE-001-denied_corrupt_refill_no_io_error/report.md) 保留为历史记录（对应旧 run `results/20261226T012837Z-ad80932c`），未改绑、未删除。

## 实际验收范围与失败对账

- 范围：当前 full 的 49 个节点（40 PASS / 8 UNCERTAIN / 1 FAIL）。逐例对账确认当前失败集合仅含 1 个 FAIL 节点，与 open 中 BUG-001-CASE-002 一一对应；该报告经 `UTProject(action="export_case", report=...)` 核验绑定当前 run、精确 nodeid、call 阶段失败与同轮波形。无设施自检失败，无编号冲突或重复。
- 首错：call 阶段 `tests/test_scenario_templates.py:2403` 报 `AssertionError: io_error_valid event not observed after injected D error domains: load-denied, load-corrupt, atomic-denied, atomic-corrupt (load/atomics response error fields matched the injected domain)`；同轮 call 诊断记录 4 个注入域（load-denied、load-corrupt、atomic-denied、atomic-corrupt）。
- 证据边界：同轮波形 `results/20261226T043012Z-eba986db/waveforms/main/dut-34.fst`（WaveInfo 窗口约 530..580）显示 t=541/543 的 D 通道 GrantData 握手 `d_valid=1 && d_ready=1 && d_bits_denied=1`，t=549 内部 `s3_l2_error_wb_tl_denied=1`、`s3_error_wb_r=1`，同时 `s3_uec_event=0`、`s3_local_ce_event=0`，`io_error_valid=0`，t=573/574 load 响应 `tl_error_delayed_tl_denied=1`。受验 RTL `DCache/MainPipe.sv:10829` 的 `io_error_valid = s3_uec_event | s3_local_ce_event` 与 `DCache/DCache.sv:26039` 的顶层连接解释了当前行为；但 DC-R-014 与 OBS-09（errorPaddr/severity/errorSource 与 BEU 消费合同）仍为 inferred/open，没有启动时独立确认来源，故保留 FAIL 与 `unconfirmed`，不宣称 RTL 根因已确认。
- 8 个 UNCERTAIN 节点（均真实执行且检查通过，但依据不足，不计 PASS）：
  - `test_load_conflict_same_line_or_bank`：same-beat conflict 合法域与仲裁语义未确认（DC-R-004），仅记录候选冲突输出为 gap。
  - `test_load_kill_s1_s2`：s1_kill/s2_kill 合法拍与取消合同未确认（DC-R-016），仅覆盖 no-kill 合法边界。
  - `test_misspool_sources_unique_and_capacity_recovery`：16+4 饱和阈值、阻塞响应形态与恢复拍未确认（DC-R-024），记录 21 行 miss burst 的原始池行为与 source ledger。
  - `test_perf_bore_idle_tieoff_nonx_no_spurious`：idle bore/SRAM tie-off 合法值与 perf/bore 功能语义未确认（DC-R-023），仅检查非 X/无伪事件与合法事务。
  - `test_sideband_idle_nonx_no_spurious_events`：sideband 功能语义与候选全 0 idle tie-off 未确认（DC-R-015），仅检查非 X/无伪事件与计划 load/store 事务。
  - `test_status_store_empty_l1miss_evict_outputs`：status 输出语义与寄存采样拍未确认（DC-R-022），原始快照对照独立 ledger 记录。
  - `test_wakeup_load_d_event_and_mshrid`：loadWakeup 触发条件、有效拍与 mshrId 消费未确认（DC-R-017），记录 D source 与原始 loadWakeup 对应。
  - `test_wfi_safe_and_a_channel_masking`：wfiReq/wfiSafe pending 定义、寄存拍与 drain 保证未确认（DC-R-020/OBS-12），记录原始观察。

## 已知 gap 与残余披露

- 需求 `DC-R-001`..`DC-R-024` 全部为 inferred/open，无 confirmed 独立需求来源；不据此宣称硬件通过。
- 静态候选：24 个 unconfirmed、1 个 ruled-out（S-ARB5-ID-1）、3 个 out-of-domain（S-MBIST-TAG-RANGE-1、S-SRAM-ADDR-1、S-SRAM-DFT-BYPASS-1），详见 [DCache-static-review.md](reviews/DCache-static-review.md)。
- 场景范围：7 个 deferred（S-RST-CANCEL、S-LOAD-128、S-ATOMIC-LRSC、S-ECC、S-FORWARD、S-L2HINT、S-SPEC）与 5 个 out-of-domain（S-PREFETCH-ALGO、S-STORE-OOD、S-CMO-UPSTREAM、S-FORWARD-OOD、S-DFT-OOD），均在生成区 Scope and evidence gaps 中列出。
- 功能覆盖合法域修正冲突：`coverage.py` 已按合法公开域将 `dcache.raw` 的 `error_valid`/`candidate0_ready` high bin 收敛为 low（已报告 issue_id `d1b744fc562b44448e1931220ef0de98`），两侧依据均保留，未删除覆盖目标或改判 FAIL。
- 13 个派生行为族覆盖组未在当前环境注册采样，属未证明范围；随机用例仅以 seed=124186 的合法子集运行，非穷举。
- 原始 FAIL、UNCERTAIN、旧 CASE-001、既有断言/期望/回执均保留，未改绑或删除。

## 覆盖要求、采集与复核

- 功能覆盖：当前 full 的 `functional-coverage.json` 为 100%（28 点 goal_met，coverage=true，has_illegal=false，collection_complete=true）；该结果包含上述合法域修正与未注册派生组披露，不替代逐条行为证明。数值以生成区与 `delivery-summary.json` 为准。
- 原生覆盖：已要求、已采集并经当前 full 复核（review state: complete）；line/branch/toggle 有效覆盖率分别为 99.59% / 99.72% / 91.96%，达到 99% / 99% / 90% 阈值，0 gap；justified/optional 项依赖 owner 合同确认，详见生成区表格与 [DCache-stage-evidence.md](reviews/DCache-stage-evidence.md)。

## 设施状态

7 个 selftest/envcheck 节点全部 PASS（含端口绑定、复位 idle 已知、同拍通道快照、checker 完成与 oracle 负对照、事务 API 严格字段、响应与完成区分）；无已知设施错误。真实 DUT 构建为 `DUTDCache`，native build_id `a132a72483b5b4ef90f8d1305e54e423899267b9afb3b3b9aec77df8937a6311`。

## 下一步与阻塞

1. 需 design/接口 owner 提供 DC-R-014/OBS-09 的 refill denied/corrupt 是否上报 io_error 及 errorPaddr/severity/errorSource/BEU 消费合同，并确认 DC-R-001..024 其余 inferred/open 需求的权威版本；确认前本失败保留 FAIL 与 `unconfirmed`。
2. owner 确认 `error_valid`/`candidate0_ready` high bin 合法域修正与 13 个派生覆盖组采样定义后，补合法激励、恢复对应 high bin/派生组，并重新发布全量复验。
3. 确认 deferred/out-of-domain 场景的承接层与合法输入域后，补充对应定向场景；对当前 8 个 UNCERTAIN 节点按确认后的合同升级判据并复验。
4. 当前仅交付带残余披露的验证报告（整体 FAIL），未硬件通过，未宣称 RTL 根因确认；后续复验须保留旧轮证据并按逐例迁移判断影响。

## 相关原件

- 当前全量证据：[results/20261226T043012Z-eba986db](../results/20261226T043012Z-eba986db)
- 机器可读交付数据：[delivery-summary.json](delivery-summary.json)
- 在册缺陷报告：[BUG-001-CASE-002](bugs/open/BUG-001-CASE-002-denied_corrupt_refill_no_io_error/report.md)、历史 [BUG-001-CASE-001](bugs/open/BUG-001-CASE-001-denied_corrupt_refill_no_io_error/report.md)
- 规格与复核：[设计规格](spec/design/DCache.md)、[验证规格](spec/verification/DCache.md)、[阶段证据](reviews/DCache-stage-evidence.md)、[静态候选审查](reviews/DCache-static-review.md)
- 模板：[docs/bugs/issue_template.md](bugs/issue_template.md)



<!-- toffee-ut-summary:start -->

## ToffeeUT result

**Delivery status: FAIL**

- Run: [results/20261226T043012Z-eba986db](../results/20261226T043012Z-eba986db)
- Full selection: true; requested seed: 124186
- Full machine evidence: [delivery-summary.json](delivery-summary.json)

Counts are exact pytest nodeids. Non-selftest means functional-candidate selection, not proof of implementation or checking. Exit code 0 and coverage hits are not hardware PASS.

| Case population | Total | Raw outcomes |
|---|---:|---|
| all | 49 | FAIL: 1; PASS: 40; UNCERTAIN: 8 |
| functional | 42 | FAIL: 1; PASS: 33; UNCERTAIN: 8 |
| selftest | 7 | PASS: 7 |

### Scope and evidence gaps

- Unconfirmed requirements: DC-R-001, DC-R-002, DC-R-003, DC-R-004, DC-R-005, DC-R-006, DC-R-007, DC-R-008, DC-R-009, DC-R-010, DC-R-011, DC-R-012, DC-R-013, DC-R-014, DC-R-015, DC-R-016, DC-R-017, DC-R-018, DC-R-019, DC-R-020, DC-R-021, DC-R-022, DC-R-023, DC-R-024
- Scope exclusions: S-RST-CANCEL, S-LOAD-128, S-PREFETCH-ALGO, S-STORE-OOD, S-ATOMIC-LRSC, S-CMO-UPSTREAM, S-ECC, S-FORWARD, S-FORWARD-OOD, S-SPEC, S-L2HINT, S-DFT-OOD, static:S-BANK-LQIDX-1, static:S-BANK-RESET-1, static:S-CMO-WFI-1, static:S-CMO-NOPENDING-1, static:S-CMO-OPCODE-1, static:S-CMO-ADDR-1, static:S-DCACHE-FWD-RESET-1, static:S-DCACHE-RELEASE-1, static:S-DCACHE-WAKEUP-1, static:S-DUP-TAG-SWEEP-1, static:S-PREF-SRC-BYPASS-1, static:S-PREF-SRC-PRIO-1, static:S-FLAG-BYPASS-1, static:S-MON-CONF-1, static:S-LOADPIPE-PADDR-1, static:S-MTRACK-S0-EVENT-1, static:S-LAT-BYPASS-1, static:S-MBIST-TAG-RANGE-1, static:S-MQ-PF0-1, static:S-MQ-PF-READY-1, static:S-MAINPIPE-ACCESS-PF-1, static:S-ARB4-EVICT-READY-1, static:S-PFMON-CLEAR-1, static:S-PFMON-LOADINFO-1, static:S-SRAM-ADDR-1, static:S-MAINPIPE-WBQ-CONFLICT-1, static:S-SRAM-DFT-BYPASS-1
- Static candidates: id: S-ARB5-ID-1; source: DCache/Arbiter5&#95;MainPipeReq.sv; status: ruled-out, id: S-BANK-LQIDX-1; source: DCache/BankedDataArray.sv; status: unconfirmed, id: S-BANK-RESET-1; source: DCache/BankedDataArray.sv; status: unconfirmed, id: S-CMO-WFI-1; source: DCache/CMOUnit.sv; status: unconfirmed, id: S-CMO-NOPENDING-1; source: DCache/CMOUnit.sv; status: unconfirmed, id: S-CMO-OPCODE-1; source: DCache/CMOUnit.sv; status: unconfirmed, id: S-CMO-ADDR-1; source: DCache/CMOUnit.sv; status: unconfirmed, id: S-DCACHE-FWD-RESET-1; source: DCache/DCache.sv; status: unconfirmed, id: S-DCACHE-RELEASE-1; source: DCache/DCache.sv; status: unconfirmed, id: S-DCACHE-WAKEUP-1; source: DCache/DCache.sv; status: unconfirmed, id: S-DUP-TAG-SWEEP-1; source: DCache/DuplicatedTagArray.sv; status: unconfirmed, id: S-PREF-SRC-BYPASS-1; source: DCache/L1PrefetchSourceArray.sv; status: unconfirmed, id: S-PREF-SRC-PRIO-1; source: DCache/L1PrefetchSourceArray.sv; status: unconfirmed, id: S-FLAG-BYPASS-1; source: DCache/L1FlagMetaArray.sv; status: unconfirmed, id: S-MON-CONF-1; source: DCache/L1PrefetchMonitor.sv; status: unconfirmed, id: S-LOADPIPE-PADDR-1; source: DCache/LoadPipe.sv; status: unconfirmed, id: S-MTRACK-S0-EVENT-1; source: DCache/MissTrack.sv; status: unconfirmed, id: S-LAT-BYPASS-1; source: DCache/L1RefillLatencyArray.sv; status: unconfirmed, id: S-MBIST-TAG-RANGE-1; source: DCache/MbistPipeDcacheTag.sv; status: out-of-domain, id: S-MQ-PF0-1; source: DCache/MissQueue.sv; status: unconfirmed, id: S-MQ-PF-READY-1; source: DCache/MissQueue.sv; status: unconfirmed, id: S-MAINPIPE-ACCESS-PF-1; source: DCache/MainPipe.sv; status: unconfirmed, id: S-ARB4-EVICT-READY-1; source: DCache/RRArbiter4&#95;EccEvictReq.sv; status: unconfirmed, id: S-PFMON-CLEAR-1; source: DCache/PrefetcherMonitor.sv; status: unconfirmed, id: S-PFMON-LOADINFO-1; source: DCache/PrefetcherMonitor.sv; status: unconfirmed, id: S-SRAM-ADDR-1; source: DCache/SRAMTemplate&#95;246.sv; status: out-of-domain, id: S-MAINPIPE-WBQ-CONFLICT-1; source: DCache/WritebackQueue.sv; status: unconfirmed, id: S-SRAM-DFT-BYPASS-1; source: DCache/sram&#95;array&#95;1p256x88m1s1h0l1b&#95;dcsh&#95;dat.sv; status: out-of-domain

Functional coverage target met: true. Native coverage required: true; review state: complete.

| Native metric | Collection | Hit / found | Zero points | Raw | Effective | Justified | Optional gaps | Target |
|---|---|---:|---:|---:|---:|---:|---:|---|
| line | collected | 48756 / 49009 | 253 | 99.48% | 99.59% | 53 | 200 | 99% (met) |
| branch | collected | 9893 / 10224 | 331 | 96.76% | 99.72% | 303 | 28 | 99% (met) |
| toggle | collected | 126970 / 158703 | 31733 | 80.00% | 91.96% | 20627 | 11106 | 90% (met) |

Coverage artifacts: [/home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/results/20261226T043012Z-eba986db/functional-coverage.json](../results/20261226T043012Z-eba986db/functional-coverage.json); [/home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/results/20261226T043012Z-eba986db/coverage.html](../results/20261226T043012Z-eba986db/coverage.html); [/home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/results/20261226T043012Z-eba986db/native/a132a72483b5b4ef90f8d1305e54e423899267b9afb3b3b9aec77df8937a6311/coverage.dat](../results/20261226T043012Z-eba986db/native/a132a72483b5b4ef90f8d1305e54e423899267b9afb3b3b9aec77df8937a6311/coverage.dat)

### Scenario-to-case traceability

Each row is a planned contract. Matches are non-selftest cases with a tagged, passed/failed call phase, not proof of native execution or field checking. Raw outcomes are not requirement verdicts; rows can share nodeids.

Maintained contracts: [design](spec/design/DCache.md); [verification](spec/verification/DCache.md); [manual reviews](reviews).

| Scenario | Requirement / basis | Source | Scope / reason | Call-phase cases | Raw outcomes |
|---|---|---|---|---|---|
| S-ATOMIC-HIT | DC-R-012 / inferred | [DCache/MainPipe.sv&#35;L9055-L9073; DCache/DCache.sv&#35;L274](../../DCache/MainPipe.sv#L9055-L9073%3B%20DCache%2FDCache.sv%23L274) | active | [C13](#case-13), [C26](#case-26) | PASS: 2 |
| S-ATOMIC-LRSC | DC-R-012 / inferred | [DCache/MainPipe.sv&#35;L9055-L9073; DCache/DCache.sv&#35;L274](../../DCache/MainPipe.sv#L9055-L9073%3B%20DCache%2FDCache.sv%23L274) | deferred / LR/SC 命令集合、成功/失败结果编码与 block&#95;lr/io&#95;lsu&#95;release 语义未确认（OBS-05），承接 LSU/atomic owner。 | No matching call-phase candidates recorded | — |
| S-ATOMIC-MISS | DC-R-012 / inferred | [DCache/MainPipe.sv&#35;L9055-L9073; DCache/DCache.sv&#35;L274](../../DCache/MainPipe.sv#L9055-L9073%3B%20DCache%2FDCache.sv%23L274) | active | [C14](#case-14), [C27](#case-27) | PASS: 2 |
| S-CMO-BASIC | DC-R-013 / inferred | [DCache/CMOUnit.sv&#35;L79-L120,L165-L174](../../DCache/CMOUnit.sv#L79-L120%2CL165-L174) | active | [C28](#case-28) | PASS: 1 |
| S-CMO-UPSTREAM | DC-R-013 / inferred | [DCache/CMOUnit.sv&#35;L79-L120,L165-L174](../../DCache/CMOUnit.sv#L79-L120%2CL165-L174) | out-of-domain / CMO 软件语义、地址范围检查与上层串行化由 CSR/发起方承接；本层只验证公开 io&#95;cmoOpReq/Resp 与 L2 A 映射（S-CMO-BASIC）。 | No matching call-phase candidates recorded | — |
| S-DFT-OOD | DC-R-023 / open | [DCache/DCache.sv&#35;L560-L903](../../DCache/DCache.sv#L560-L903) | out-of-domain / MBIST/DFT 模式与 SRAM bore 协议属 wrapper/DFT/SRAM 基础设施，由 owner 承接；本层只提供合法 idle tie-off 并核对非 X。 | No matching call-phase candidates recorded | — |
| S-ECC | DC-R-014 / inferred | [DCache/DCache.sv&#35;L529-L532; DCache/LoadPipe.sv&#35;L749-L757](../../DCache/DCache.sv#L529-L532%3B%20DCache%2FLoadPipe.sv%23L749-L757) | deferred / 当前无公开合法 ECC 注入路径、SECDED 模式与错误编码合同未提供，承接 design owner；不得用内部后门冒充合法激励。 | No matching call-phase candidates recorded | — |
| S-ERR-REFILL | DC-R-014 / inferred | [DCache/DCache.sv&#35;L529-L532; DCache/LoadPipe.sv&#35;L749-L757](../../DCache/DCache.sv#L529-L532%3B%20DCache%2FLoadPipe.sv%23L749-L757) | active | [C29](#case-29) | FAIL: 1 |
| S-EVICT-BLOCK | DC-R-010 / inferred | [DCache/WritebackEntry.sv&#35;L96-L119,L193-L203; DCache/WritebackQueue.sv&#35;L1069-L1712](../../DCache/WritebackEntry.sv#L96-L119%2CL193-L203%3B%20DCache%2FWritebackQueue.sv%23L1069-L1712) | active | [C30](#case-30) | PASS: 1 |
| S-EVICT-CLEAN | DC-R-010 / inferred | [DCache/WritebackEntry.sv&#35;L96-L119,L193-L203; DCache/WritebackQueue.sv&#35;L1069-L1712](../../DCache/WritebackEntry.sv#L96-L119%2CL193-L203%3B%20DCache%2FWritebackQueue.sv%23L1069-L1712) | active | [C15](#case-15), [C31](#case-31) | PASS: 2 |
| S-EVICT-DIRTY | DC-R-010 / inferred | [DCache/WritebackEntry.sv&#35;L96-L119,L193-L203; DCache/WritebackQueue.sv&#35;L1069-L1712](../../DCache/WritebackEntry.sv#L96-L119%2CL193-L203%3B%20DCache%2FWritebackQueue.sv%23L1069-L1712) | active | [C16](#case-16), [C32](#case-32) | PASS: 2 |
| S-FORWARD | DC-R-018 / open | [DCache/DCache.sv&#35;L277-L528; DCache/MissQueue.sv&#35;L289-L411](../../DCache/DCache.sv#L277-L528%3B%20DCache%2FMissQueue.sv%23L289-L411) | deferred / forward 触发条件、匹配规则与 mask/denied/corrupt 语义未提供（DC-R-018 open），承接 LSU/Sbuffer owner。 | No matching call-phase candidates recorded | — |
| S-FORWARD-OOD | DC-R-018 / open | [DCache/DCache.sv&#35;L277-L528; DCache/MissQueue.sv&#35;L289-L411](../../DCache/DCache.sv#L277-L528%3B%20DCache%2FMissQueue.sv%23L289-L411) | out-of-domain / Sbuffer/LSU 的转发触发、优先级与消费者策略属上层，由 LSU/Sbuffer 承接；本层仅观察公开 s2Resp（见 S-FORWARD gap）。 | No matching call-phase candidates recorded | — |
| S-L2HINT | DC-R-021 / open | [DCache/MissQueue.sv&#35;L228-L231,L412; DCache/PrefetcherMonitor.sv&#35;L46-L74](../../DCache/MissQueue.sv#L228-L231%2CL412%3B%20DCache%2FPrefetcherMonitor.sv%23L46-L74) | deferred / l2&#95;hint/sourceId、l2&#95;pf&#95;store&#95;only 编码与 pf&#95;ctrl 语义未提供（DC-R-021 open），承接 L2/预取 owner。 | No matching call-phase candidates recorded | — |
| S-LOAD-128 | DC-R-016 / inferred | [DCache/LoadPipe.sv&#35;L204-L206,L333-L334,L391-L401,L566,L584,L733-L760](../../DCache/LoadPipe.sv#L204-L206%2CL333-L334%2CL391-L401%2CL566%2CL584%2CL733-L760) | deferred / is128Req 的合法对齐、mask 关系及响应窗口合同未确认（OBS-17），承接 LSU/DCache owner；确认后补定向场景。 | No matching call-phase candidates recorded | — |
| S-LOAD-BASIC | DC-R-002 / inferred | [DCache/LoadPipe.sv&#35;L204-L206,L391-L401,L733-L760](../../DCache/LoadPipe.sv#L204-L206%2CL391-L401%2CL733-L760) | active | [C1](#case-1), [C4](#case-4) | PASS: 2 |
| S-LOAD-CONFLICT | DC-R-004 / inferred | [DCache/LoadPipe.sv&#35;L758-L762](../../DCache/LoadPipe.sv#L758-L762) | active | [C33](#case-33) | UNCERTAIN: 1 |
| S-LOAD-KILL | DC-R-016 / inferred | [DCache/LoadPipe.sv&#35;L204-L206,L333-L334,L391-L401,L566,L584,L733-L760](../../DCache/LoadPipe.sv#L204-L206%2CL333-L334%2CL391-L401%2CL566%2CL584%2CL733-L760) | active | [C34](#case-34) | UNCERTAIN: 1 |
| S-LOAD-LANE | DC-R-004 / inferred | [DCache/LoadPipe.sv&#35;L758-L762](../../DCache/LoadPipe.sv#L758-L762) | active | [C17](#case-17), [C35](#case-35) | PASS: 2 |
| S-LOAD-MASK | DC-R-003 / inferred | [DCache/LoadPipe.sv&#35;L505-L514,L734-L742](../../DCache/LoadPipe.sv#L505-L514%2CL734-L742) | active | [C2](#case-2), [C18](#case-18) | PASS: 2 |
| S-MISS-CH | DC-R-007 / inferred | [DCache/MissEntry.sv&#35;L1344; DCache/MissQueue.sv&#35;L4554-L4558](../../DCache/MissEntry.sv#L1344%3B%20DCache%2FMissQueue.sv%23L4554-L4558) | active | [C19](#case-19), [C36](#case-36) | PASS: 2 |
| S-MISS-LOAD | DC-R-005 / inferred | [DCache/MissEntry.sv&#35;L1322-L1325,L1344; DCache/MissQueue.sv&#35;L13484-L13490](../../DCache/MissEntry.sv#L1322-L1325%2CL1344%3B%20DCache%2FMissQueue.sv%23L13484-L13490) | active | [C20](#case-20), [C37](#case-37) | PASS: 2 |
| S-MISSPOOL | DC-R-024 / inferred | [DCache/LoadPipe.sv&#35;L746-L762; DCache/MainPipe.sv&#35;L9048-L9054; DCache/MissQueue.sv&#35;L2066-L2098,L14599-L14619](../../DCache/LoadPipe.sv#L746-L762%3B%20DCache%2FMainPipe.sv%23L9048-L9054%3B%20DCache%2FMissQueue.sv%23L2066-L2098%2CL14599-L14619) | active | [C38](#case-38) | UNCERTAIN: 1 |
| S-PERF-BORE | DC-R-023 / open | [DCache/DCache.sv&#35;L560-L903](../../DCache/DCache.sv#L560-L903) | active | [C39](#case-39) | UNCERTAIN: 1 |
| S-PREFETCH | DC-R-008 / inferred | [DCache/LoadPipe.sv&#35;L344,L745,L824-L842,L889-L892](../../DCache/LoadPipe.sv#L344%2CL745%2CL824-L842%2CL889-L892) | active | [C5](#case-5), [C21](#case-21), [C40](#case-40) | PASS: 3 |
| S-PREFETCH-ALGO | DC-R-008 / inferred | [DCache/LoadPipe.sv&#35;L344,L745,L824-L842,L889-L892](../../DCache/LoadPipe.sv#L344%2CL745%2CL824-L842%2CL889-L892) | out-of-domain / stride/stream 等预取算法与 L2 hint 生成属上层预取策略，由上层承接；本层只验证公开 io&#95;prefetch&#95;req 与标记回显（S-PREFETCH）。 | No matching call-phase candidates recorded | — |
| S-PROBE | DC-R-011 / inferred | [DCache/ProbeQueue.sv&#35;L46-L95; DCache/ProbeEntry.sv&#35;L72-L97; DCache/WritebackEntry.sv&#35;L108-L109,L194](../../DCache/ProbeQueue.sv#L46-L95%3B%20DCache%2FProbeEntry.sv%23L72-L97%3B%20DCache%2FWritebackEntry.sv%23L108-L109%2CL194) | active | [C22](#case-22), [C42](#case-42), [C41](#case-41) | PASS: 3 |
| S-RST-CANCEL | DC-R-001 / open | [DCache/DCache.sv&#35;L13998; DCache/L1CohMetaArray.sv&#35;L1167](../../DCache/DCache.sv#L13998%3B%20DCache%2FL1CohMetaArray.sv%23L1167) | deferred / 复位清扫拍数、在途取消与释放后准入窗口未独立确认（DC-R-001 open）；承接 design owner，合同确认后补定向场景。 | No matching call-phase candidates recorded | — |
| S-RST-IDLE | DC-R-001 / open | [DCache/DCache.sv&#35;L13998; DCache/L1CohMetaArray.sv&#35;L1167](../../DCache/DCache.sv#L13998%3B%20DCache%2FL1CohMetaArray.sv%23L1167) | active | [C3](#case-3) | PASS: 1 |
| S-SIDEBAND-IDLE | DC-R-015 / open | [DCache/DCache.sv&#35;L529-L903](../../DCache/DCache.sv#L529-L903) | active | [C43](#case-43) | UNCERTAIN: 1 |
| S-SPEC | DC-R-019 / open | [DCache/MissQueue.sv&#35;L126-L179; DCache/DCache.sv&#35;L127-L162](../../DCache/MissQueue.sv#L126-L179%3B%20DCache%2FDCache.sv%23L127-L162) | deferred / spec fabric 匹配/提交/回滚合同与合法输入域未提供（DC-R-019 open），承接 spec fabric owner。 | No matching call-phase candidates recorded | — |
| S-STATUS | DC-R-022 / open | [DCache/MissQueue.sv&#35;L14599-L14648; DCache/DCache.sv&#35;L533-L539](../../DCache/MissQueue.sv#L14599-L14648%3B%20DCache%2FDCache.sv%23L533-L539) | active | [C44](#case-44) | UNCERTAIN: 1 |
| S-STORE-HIT | DC-R-009 / inferred | [DCache/MainPipe.sv&#35;L9048-L9054; DCache/MissEntry.sv&#35;L728-L735](../../DCache/MainPipe.sv#L9048-L9054%3B%20DCache%2FMissEntry.sv%23L728-L735) | active | [C23](#case-23), [C45](#case-45) | PASS: 2 |
| S-STORE-MERGE | DC-R-009 / inferred | [DCache/MainPipe.sv&#35;L9048-L9054; DCache/MissEntry.sv&#35;L728-L735](../../DCache/MainPipe.sv#L9048-L9054%3B%20DCache%2FMissEntry.sv%23L728-L735) | active | [C24](#case-24), [C46](#case-46) | PASS: 2 |
| S-STORE-MISS | DC-R-006 / inferred | [DCache/MissEntry.sv&#35;L1322; DCache/MainPipe.sv&#35;L9033-L9034](../../DCache/MissEntry.sv#L1322%3B%20DCache%2FMainPipe.sv%23L9033-L9034) | active | [C25](#case-25), [C47](#case-47) | PASS: 2 |
| S-STORE-OOD | DC-R-009 / inferred | [DCache/MainPipe.sv&#35;L9048-L9054; DCache/MissEntry.sv&#35;L728-L735](../../DCache/MainPipe.sv#L9048-L9054%3B%20DCache%2FMissEntry.sv%23L728-L735) | out-of-domain / Sbuffer 转发、store 提交与 store 错误消费属上层，由 LSU/Sbuffer 承接；本层只验证公开 store 接口与数组字节结果（S-STORE-HIT/MERGE）。 | No matching call-phase candidates recorded | — |
| S-WAKEUP | DC-R-017 / open | [DCache/DCache.sv&#35;L2135-L2138,L25893-L25898](../../DCache/DCache.sv#L2135-L2138%2CL25893-L25898) | active | [C48](#case-48) | UNCERTAIN: 1 |
| S-WFI | DC-R-020 / open | [DCache/CMOUnit.sv&#35;L81,L120; DCache/MissQueue.sv&#35;L14641-L14647](../../DCache/CMOUnit.sv#L81%2CL120%3B%20DCache%2FMissQueue.sv%23L14641-L14647) | active | [C49](#case-49) | UNCERTAIN: 1 |

### Bug / issue records

Failed case count: 1. Current-run issue record count: 1. Independent root-cause count: not established. Each current failure needs its own CASE report.

BUG numbers group suspected-related cases; sharing a BUG number is not a root-cause claim and is not an independent root-cause count. Each current failing nodeid owns one open CASE report.

| Maintained issue | BUG / CASE | Classification | State | Source requirement | Cases |
|---|---|---|---|---|---|
| [docs/bugs/open/BUG-001-CASE-002-denied&#95;corrupt&#95;refill&#95;no&#95;io&#95;error/report.md](bugs/open/BUG-001-CASE-002-denied_corrupt_refill_no_io_error/report.md) | 001 / 002 | unconfirmed | open | DC-R-014 | [C29](#case-29) |

### Detailed cases

Look up the exact nodeid in [cases.json](../results/20261226T043012Z-eba986db/cases.json) for full phase fields, capture text and truncation counts. Scenario tags refer to the planned contracts above. Implementation status, accepted stimulus, actual comparisons and per-UID completion are not established by this run receipt. Captured messages are not parsed into comparisons, completion or effective seed evidence. Waveform links do not prove analysis or continued file availability.

<a id="case-1"></a>

<details><summary>C1 · PASS · tests/test&#95;basic&#95;api.py::test&#95;load&#95;basic&#95;miss&#95;refill&#95;and&#95;replay</summary>

- selftest: false; roles: api; scenario tags: S-LOAD-BASIC
- declared_native_seed: 124186; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py; matching build IDs: a132a72483b5b4ef90f8d1305e54e423899267b9afb3b3b9aec77df8937a6311
- Waveform: [results/20261226T043012Z-eba986db/waveforms/main/dut-1.fst](../results/20261226T043012Z-eba986db/waveforms/main/dut-1.fst); DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.210568495793268 | not recorded |
| call | passed | 2.718069382943213 | not recorded |
| teardown | passed | 1.7725541638210416 | not recorded |

</details>

<a id="case-2"></a>

<details><summary>C2 · PASS · tests/test&#95;basic&#95;api.py::test&#95;load&#95;mask&#95;selected&#95;bytes</summary>

- selftest: false; roles: api; scenario tags: S-LOAD-MASK
- declared_native_seed: 124186; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py; matching build IDs: a132a72483b5b4ef90f8d1305e54e423899267b9afb3b3b9aec77df8937a6311
- Waveform: [results/20261226T043012Z-eba986db/waveforms/main/dut-2.fst](../results/20261226T043012Z-eba986db/waveforms/main/dut-2.fst); DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.1953373479191214 | not recorded |
| call | passed | 2.9297135518863797 | not recorded |
| teardown | passed | 1.5759689479600638 | not recorded |

</details>

<a id="case-3"></a>

<details><summary>C3 · PASS · tests/test&#95;basic&#95;api.py::test&#95;reset&#95;idle&#95;and&#95;first&#95;load&#95;after&#95;reset</summary>

- selftest: false; roles: api; scenario tags: S-RST-IDLE
- declared_native_seed: 124186; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py; matching build IDs: a132a72483b5b4ef90f8d1305e54e423899267b9afb3b3b9aec77df8937a6311
- Waveform: [results/20261226T043012Z-eba986db/waveforms/main/dut-0.fst](../results/20261226T043012Z-eba986db/waveforms/main/dut-0.fst); DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.417500080075115 | not recorded |
| call | passed | 2.554528488079086 | not recorded |
| teardown | passed | 1.6991151380352676 | not recorded |

</details>

<a id="case-4"></a>

<details><summary>C4 · PASS · tests/test&#95;coverage&#95;gaps.py::test&#95;all&#95;sets&#95;all&#95;ways&#95;fill&#95;touch&#95;state&#95;and&#95;meta</summary>

- selftest: false; roles: api; scenario tags: S-LOAD-BASIC
- declared_native_seed: 124186; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py; matching build IDs: a132a72483b5b4ef90f8d1305e54e423899267b9afb3b3b9aec77df8937a6311
- Waveform: [results/20261226T043012Z-eba986db/waveforms/main/dut-3.fst](../results/20261226T043012Z-eba986db/waveforms/main/dut-3.fst); DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.1716976868920028 | not recorded |
| call | passed | 322.9508224190213 | not recorded |
| teardown | passed | 1.8169166271109134 | not recorded |

</details>

<a id="case-5"></a>

<details><summary>C5 · PASS · tests/test&#95;coverage&#95;gaps.py::test&#95;prefetch&#95;all&#95;sets&#95;all&#95;ways&#95;install&#95;and&#95;clear&#95;sweep</summary>

- selftest: false; roles: api; scenario tags: S-PREFETCH
- declared_native_seed: 124186; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py; matching build IDs: a132a72483b5b4ef90f8d1305e54e423899267b9afb3b3b9aec77df8937a6311
- Waveform: [results/20261226T043012Z-eba986db/waveforms/main/dut-4.fst](../results/20261226T043012Z-eba986db/waveforms/main/dut-4.fst); DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.2280906199011952 | not recorded |
| call | passed | 308.9172743789386 | not recorded |
| teardown | passed | 1.6856780759990215 | not recorded |

</details>

<a id="case-6"></a>

<details><summary>C6 · PASS · tests/test&#95;env&#95;selftests.py::test&#95;bundle&#95;binds&#95;all&#95;real&#95;ports&#95;and&#95;rejects&#95;mismatch</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 124186; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py; matching build IDs: a132a72483b5b4ef90f8d1305e54e423899267b9afb3b3b9aec77df8937a6311

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.2441208420787007 | not recorded |
| call | passed | 0.015380782075226307 | not recorded |
| teardown | passed | 1.545925424899906 | not recorded |

</details>

<a id="case-7"></a>

<details><summary>C7 · PASS · tests/test&#95;env&#95;selftests.py::test&#95;checker&#95;completion&#95;and&#95;oracle&#95;negative&#95;controls</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 124186; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py; matching build IDs: a132a72483b5b4ef90f8d1305e54e423899267b9afb3b3b9aec77df8937a6311

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.163855544058606 | not recorded |
| call | passed | 0.0009086651261895895 | not recorded |
| teardown | passed | 1.6203240351751447 | not recorded |

</details>

<a id="case-8"></a>

<details><summary>C8 · PASS · tests/test&#95;env&#95;selftests.py::test&#95;duplicate&#95;driver&#95;claim&#95;is&#95;rejected</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 124186; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py; matching build IDs: a132a72483b5b4ef90f8d1305e54e423899267b9afb3b3b9aec77df8937a6311

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.1583530369680375 | not recorded |
| call | passed | 0.0006404118612408638 | not recorded |
| teardown | passed | 1.5733199000824243 | not recorded |

</details>

<a id="case-9"></a>

<details><summary>C9 · PASS · tests/test&#95;env&#95;selftests.py::test&#95;load&#95;handshake&#95;and&#95;same&#95;edge&#95;channel&#95;snapshot</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 124186; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py; matching build IDs: a132a72483b5b4ef90f8d1305e54e423899267b9afb3b3b9aec77df8937a6311

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.3706578428391367 | not recorded |
| call | passed | 0.16408172203227878 | not recorded |
| teardown | passed | 1.557988682994619 | not recorded |

</details>

<a id="case-10"></a>

<details><summary>C10 · PASS · tests/test&#95;env&#95;selftests.py::test&#95;obligation&#95;response&#95;is&#95;distinct&#95;from&#95;completion</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00012878002598881721 | not recorded |
| call | passed | 0.00032447907142341137 | not recorded |
| teardown | passed | 0.00012972392141819 | not recorded |

</details>

<a id="case-11"></a>

<details><summary>C11 · PASS · tests/test&#95;env&#95;selftests.py::test&#95;reset&#95;idle&#95;outputs&#95;known&#95;and&#95;snapshot&#95;immutable</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 124186; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py; matching build IDs: a132a72483b5b4ef90f8d1305e54e423899267b9afb3b3b9aec77df8937a6311

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.1381356730125844 | not recorded |
| call | passed | 0.09108635992743075 | not recorded |
| teardown | passed | 1.6100375149399042 | not recorded |

</details>

<a id="case-12"></a>

<details><summary>C12 · PASS · tests/test&#95;env&#95;selftests.py::test&#95;transaction&#95;api&#95;strict&#95;fields&#95;minimal&#95;legal&#95;and&#95;oracle&#95;window</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0002076460514217615 | not recorded |
| call | passed | 0.0007010099943727255 | not recorded |
| teardown | passed | 0.0001585769932717085 | not recorded |

</details>

<a id="case-13"></a>

<details><summary>C13 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;atomic&#95;hit&#95;alu&#95;writeback</summary>

- selftest: false; roles: random; scenario tags: S-ATOMIC-HIT
- declared_native_seed: 124186; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py; matching build IDs: a132a72483b5b4ef90f8d1305e54e423899267b9afb3b3b9aec77df8937a6311
- Waveform: [results/20261226T043012Z-eba986db/waveforms/main/dut-16.fst](../results/20261226T043012Z-eba986db/waveforms/main/dut-16.fst); DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.1993250008672476 | not recorded |
| call | passed | 2.836870296858251 | not recorded |
| teardown | passed | 1.6488011269830167 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 215/215; truncated at capture: false): RANDOM-ATOMIC-HIT swap: addr=0x30d12f0c0 old=0xb28d68431ef9d4af8a65401bf6d1ac87 amo&#95;data=0xbd3769b1bc20f2a3<br>RANDOM-ATOMIC-HIT add: addr=0x30d12f0c0 old=0xb28d68431ef9d4afbd3769b1bc20f2a3 amo&#95;data=0xe338d877c13022b7<br>

</details>

<a id="case-14"></a>

<details><summary>C14 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;atomic&#95;miss&#95;refill&#95;writeback</summary>

- selftest: false; roles: random; scenario tags: S-ATOMIC-MISS
- declared_native_seed: 124186; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py; matching build IDs: a132a72483b5b4ef90f8d1305e54e423899267b9afb3b3b9aec77df8937a6311
- Waveform: [results/20261226T043012Z-eba986db/waveforms/main/dut-17.fst](../results/20261226T043012Z-eba986db/waveforms/main/dut-17.fst); DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.3566324890125543 | not recorded |
| call | passed | 3.00759508786723 | not recorded |
| teardown | passed | 1.5791669220197946 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 217/217; truncated at capture: false): RANDOM-ATOMIC-MISS swap: addr=0x30d12f0c0 old=0xb28d68431ef9d4af8a65401bf6d1ac87 amo&#95;data=0xbd3769b1bc20f2a3<br>RANDOM-ATOMIC-MISS add: addr=0x1cdc1fec0 old=0x623d18f3cea9845f3a15f0cba6815c37 amo&#95;data=0x087841cf37452127<br>

</details>

<a id="case-15"></a>

<details><summary>C15 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;evict&#95;clean&#95;release</summary>

- selftest: false; roles: random; scenario tags: S-EVICT-CLEAN
- declared_native_seed: 124186; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py; matching build IDs: a132a72483b5b4ef90f8d1305e54e423899267b9afb3b3b9aec77df8937a6311
- Waveform: [results/20261226T043012Z-eba986db/waveforms/main/dut-14.fst](../results/20261226T043012Z-eba986db/waveforms/main/dut-14.fst); DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.338559596100822 | not recorded |
| call | passed | 4.188516868045554 | not recorded |
| teardown | passed | 1.6391942910850048 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 125/125; truncated at capture: false): RANDOM-EVICT-CLEAN set=0xf0 lines=&#91;&&#35;x27;0xa7e8ce04fc00&&#35;x27;, &&#35;x27;0x9a8e51ef2c00&&#35;x27;, &&#35;x27;0x10b58a104c00&&#35;x27;, &&#35;x27;0xd7e3244e3c00&&#35;x27;, &&#35;x27;0xd33657bf0c00&&#35;x27;&#93;<br>

</details>

<a id="case-16"></a>

<details><summary>C16 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;evict&#95;dirty&#95;release</summary>

- selftest: false; roles: random; scenario tags: S-EVICT-DIRTY
- declared_native_seed: 124186; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py; matching build IDs: a132a72483b5b4ef90f8d1305e54e423899267b9afb3b3b9aec77df8937a6311
- Waveform: [results/20261226T043012Z-eba986db/waveforms/main/dut-13.fst](../results/20261226T043012Z-eba986db/waveforms/main/dut-13.fst); DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.1779661187902093 | not recorded |
| call | passed | 3.8981250659562647 | not recorded |
| teardown | passed | 1.657888988032937 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 125/125; truncated at capture: false): RANDOM-EVICT-DIRTY set=0xf0 lines=&#91;&&#35;x27;0xa7e8ce04fc00&&#35;x27;, &&#35;x27;0x9a8e51ef2c00&&#35;x27;, &&#35;x27;0x10b58a104c00&&#35;x27;, &&#35;x27;0xd7e3244e3c00&&#35;x27;, &&#35;x27;0xd33657bf0c00&&#35;x27;&#93;<br>

</details>

<a id="case-17"></a>

<details><summary>C17 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;load&#95;lane&#95;concurrent</summary>

- selftest: false; roles: random; scenario tags: S-LOAD-LANE
- declared_native_seed: 124186; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py; matching build IDs: a132a72483b5b4ef90f8d1305e54e423899267b9afb3b3b9aec77df8937a6311
- Waveform: [results/20261226T043012Z-eba986db/waveforms/main/dut-6.fst](../results/20261226T043012Z-eba986db/waveforms/main/dut-6.fst); DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.1872885301709175 | not recorded |
| call | passed | 3.2538870030548424 | not recorded |
| teardown | passed | 1.7232178361155093 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 279/279; truncated at capture: false): RANDOM-LOAD-LANE lane=0 addr=0x30d12f0c0 mask=0x0038 data=0x00000000000000000000f0cba6000000<br>RANDOM-LOAD-LANE lane=1 addr=0x2f08421c0 mask=0x0f00 data=0x00000000a7825d380000000000000000<br>RANDOM-LOAD-LANE lane=2 addr=0x1cdc1fec0 mask=0xb000 data=0x4c0002dd000000000000000000000000<br>

</details>

<a id="case-18"></a>

<details><summary>C18 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;load&#95;mask&#95;windows</summary>

- selftest: false; roles: random; scenario tags: S-LOAD-MASK
- declared_native_seed: 124186; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py; matching build IDs: a132a72483b5b4ef90f8d1305e54e423899267b9afb3b3b9aec77df8937a6311
- Waveform: [results/20261226T043012Z-eba986db/waveforms/main/dut-5.fst](../results/20261226T043012Z-eba986db/waveforms/main/dut-5.fst); DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.203880829969421 | not recorded |
| call | passed | 3.2082078349776566 | not recorded |
| teardown | passed | 1.6223382698372006 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 774/774; truncated at capture: false): RANDOM-LOAD-MASK addr=0x30d12f0f0 mask=0x7371 data=0x007d58330000c49f0055300b00000077<br>RANDOM-LOAD-MASK addr=0x30d12f0c0 mask=0x3746 data=0x0000684300f9d4af00650 … (see cases.json) … MASK addr=0x150fe4b30 mask=0x39c0 data=0x0000724d280000b9946f000000000000<br>RANDOM-LOAD-MASK addr=0x150fe4b20 mask=0xfe4a data=0x6c4722fdd8b38e00001f0000b0006600<br>

</details>

<a id="case-19"></a>

<details><summary>C19 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;miss&#95;channel&#95;backpressure</summary>

- selftest: false; roles: random; scenario tags: S-MISS-CH
- declared_native_seed: 124186; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py; matching build IDs: a132a72483b5b4ef90f8d1305e54e423899267b9afb3b3b9aec77df8937a6311
- Waveform: [results/20261226T043012Z-eba986db/waveforms/main/dut-9.fst](../results/20261226T043012Z-eba986db/waveforms/main/dut-9.fst); DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.2251308031845838 | not recorded |
| call | passed | 3.0800686259754 | not recorded |
| teardown | passed | 1.6321627399884164 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 133/133; truncated at capture: false): RANDOM-MISS-CH addr0=0x30d12f080 addr1=0x2f08421c0 line0=0x2601dcb7926d4823fed9b48f6a4520fb line1=0x11ecc7a27d58330ee9c49f7a55300be6<br>

</details>

<a id="case-20"></a>

<details><summary>C20 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;miss&#95;load&#95;refill&#95;readback</summary>

- selftest: false; roles: random; scenario tags: S-MISS-LOAD
- declared_native_seed: 124186; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py; matching build IDs: a132a72483b5b4ef90f8d1305e54e423899267b9afb3b3b9aec77df8937a6311
- Waveform: [results/20261226T043012Z-eba986db/waveforms/main/dut-7.fst](../results/20261226T043012Z-eba986db/waveforms/main/dut-7.fst); DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.205730743939057 | not recorded |
| call | passed | 3.0226566570345312 | not recorded |
| teardown | passed | 1.5479475460015237 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 344/344; truncated at capture: false): RANDOM-MISS-LOAD addr=0x30d12f0c0 mask=0xbc21 data=0xb20068431ef900000000400000000087<br>RANDOM-MISS-LOAD addr=0x30d12f0d0 mask=0xbd38 data=0x0200b8936e4900ff00009 … (see cases.json) … LOAD addr=0x1cdc1fec0 mask=0x3746 data=0x000018f300a9845f0015000000815c00<br>RANDOM-MISS-LOAD addr=0x1cdc1fed0 mask=0x0879 data=0x000000001e0000000065401bf6000087<br>

</details>

<a id="case-21"></a>

<details><summary>C21 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;prefetch&#95;install&#95;demand&#95;load</summary>

- selftest: false; roles: random; scenario tags: S-PREFETCH
- declared_native_seed: 124186; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py; matching build IDs: a132a72483b5b4ef90f8d1305e54e423899267b9afb3b3b9aec77df8937a6311
- Waveform: [results/20261226T043012Z-eba986db/waveforms/main/dut-10.fst](../results/20261226T043012Z-eba986db/waveforms/main/dut-10.fst); DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.1945988510269672 | not recorded |
| call | passed | 2.7773007007781416 | not recorded |
| teardown | passed | 15.822646650951356 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 202/202; truncated at capture: false): RANDOM-PREFETCH addr=0x30d12f0c0 pf&#95;source=2 meta&#95;prefetch=2 data=0xb28d68431ef9d4af8a65401bf6d1ac87<br>RANDOM-PREFETCH addr=0x1cdc1fec0 pf&#95;source=2 meta&#95;prefetch=2 data=0x623d18f3cea9845f3a15f0cba6815c37<br>

</details>

<a id="case-22"></a>

<details><summary>C22 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;probe&#95;resident&#95;response</summary>

- selftest: false; roles: random; scenario tags: S-PROBE
- declared_native_seed: 124186; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py; matching build IDs: a132a72483b5b4ef90f8d1305e54e423899267b9afb3b3b9aec77df8937a6311
- Waveform: [results/20261226T043012Z-eba986db/waveforms/main/dut-15.fst](../results/20261226T043012Z-eba986db/waveforms/main/dut-15.fst); DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.241152587113902 | not recorded |
| call | passed | 3.6739546589087695 | not recorded |
| teardown | passed | 1.7727278769016266 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 206/206; truncated at capture: false): RANDOM-PROBE clean: addr=0x2f0842180 backpressure=True C=&#91;(0, 4, &&#35;x27;0x2f0842180&&#35;x27;, &&#35;x27;0x11&&#35;x27;)&#93;<br>RANDOM-PROBE dirty: addr=0xdd14cd80 backpressure=True C=&#91;(0, 5, &&#35;x27;0xdd14cd80&&#35;x27;, &&#35;x27;0x11&&#35;x27;), (0, 5, &&#35;x27;0xdd14cd80&&#35;x27;, &&#35;x27;0x11&&#35;x27;)&#93;<br>

</details>

<a id="case-23"></a>

<details><summary>C23 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;store&#95;hit&#95;mask&#95;update</summary>

- selftest: false; roles: random; scenario tags: S-STORE-HIT
- declared_native_seed: 124186; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py; matching build IDs: a132a72483b5b4ef90f8d1305e54e423899267b9afb3b3b9aec77df8937a6311
- Waveform: [results/20261226T043012Z-eba986db/waveforms/main/dut-11.fst](../results/20261226T043012Z-eba986db/waveforms/main/dut-11.fst); DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.2090886139776558 | not recorded |
| call | passed | 3.7428975170478225 | not recorded |
| teardown | passed | 1.6142114021349698 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 843/843; truncated at capture: false): RANDOM-STORE-HIT addr=0x30d12f0c0 mask=0x9fc30bba7370ff3f id=13<br>RANDOM-READBACK random-store-hit addr=0x30d12f0c0 data=0x2601dcb7926d48238a65b48f6a4520fb<br>RANDOM … (see cases.json) … ndom-store-hit addr=0x21e15ba0 data=0x73c72904df330ee94b2601dcb70b6dc1<br>RANDOM-READBACK random-store-hit addr=0x21e15bb0 data=0xc39e7954a80a5e391476512c80e2bd11<br>

</details>

<a id="case-24"></a>

<details><summary>C24 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;store&#95;merge&#95;partial&#95;masks</summary>

- selftest: false; roles: random; scenario tags: S-STORE-MERGE
- declared_native_seed: 124186; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py; matching build IDs: a132a72483b5b4ef90f8d1305e54e423899267b9afb3b3b9aec77df8937a6311
- Waveform: [results/20261226T043012Z-eba986db/waveforms/main/dut-12.fst](../results/20261226T043012Z-eba986db/waveforms/main/dut-12.fst); DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.1937227118760347 | not recorded |
| call | passed | 3.062463189009577 | not recorded |
| teardown | passed | 1.5784223428927362 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 483/483; truncated at capture: false): RANDOM-STORE-MERGE addr=0x30d12f0c0 mask1=0xf21c07519fc31bbb mask2=0x087841cf3745e17f first=hit@269 second=hit@272<br>RANDOM-READBACK random-store-merge addr=0x30d … (see cases.json) … tore-merge addr=0x30d12f0e0 data=0x528c08e3be0de8ae8964e02ff5d0ab86<br>RANDOM-READBACK random-store-merge addr=0x30d12f0f0 data=0x16f1cca76de9389f7ab48f6a45359c77<br>

</details>

<a id="case-25"></a>

<details><summary>C25 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;store&#95;miss&#95;full&#95;partial</summary>

- selftest: false; roles: random; scenario tags: S-STORE-MISS
- declared_native_seed: 124186; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py; matching build IDs: a132a72483b5b4ef90f8d1305e54e423899267b9afb3b3b9aec77df8937a6311
- Waveform: [results/20261226T043012Z-eba986db/waveforms/main/dut-8.fst](../results/20261226T043012Z-eba986db/waveforms/main/dut-8.fst); DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.3235187700483948 | not recorded |
| call | passed | 3.0726007618941367 | not recorded |
| teardown | passed | 1.8575148310046643 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 938/938; truncated at capture: false): RANDOM-STORE-MISS full: addr=0x30d12f0c0 mask=0xffffffffffffffff kind=hit id=57<br>RANDOM-READBACK random-store-miss-full addr=0x30d12f0c0 data=0x2601dcb7926d4823f … (see cases.json) … rtial addr=0xdd14cde0 data=0xecc7a27d58330ed8c48e7a551f0be6b0<br>RANDOM-READBACK random-store-miss-partial addr=0xdd14cdf0 data=0x2b17e1cd97834d2803deb9a56f4a3600<br>

</details>

<a id="case-26"></a>

<details><summary>C26 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;atomic&#95;hit&#95;swap&#95;add&#95;old&#95;value&#95;and&#95;writeback</summary>

- selftest: false; roles: —; scenario tags: S-ATOMIC-HIT
- declared_native_seed: 124186; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py; matching build IDs: a132a72483b5b4ef90f8d1305e54e423899267b9afb3b3b9aec77df8937a6311
- Waveform: [results/20261226T043012Z-eba986db/waveforms/main/dut-31.fst](../results/20261226T043012Z-eba986db/waveforms/main/dut-31.fst); DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.1824849729891866 | not recorded |
| call | passed | 3.328644944122061 | not recorded |
| teardown | passed | 1.598727251868695 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 91/91; truncated at capture: false): ATOMIC-HIT swap: resp miss=0 replay=0 error=0<br>ATOMIC-HIT add: resp miss=0 replay=0 error=0<br>

</details>

<a id="case-27"></a>

<details><summary>C27 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;atomic&#95;miss&#95;refill&#95;alu&#95;and&#95;single&#95;response</summary>

- selftest: false; roles: —; scenario tags: S-ATOMIC-MISS
- declared_native_seed: 124186; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py; matching build IDs: a132a72483b5b4ef90f8d1305e54e423899267b9afb3b3b9aec77df8937a6311
- Waveform: [results/20261226T043012Z-eba986db/waveforms/main/dut-32.fst](../results/20261226T043012Z-eba986db/waveforms/main/dut-32.fst); DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.2816896829754114 | not recorded |
| call | passed | 3.4197128377854824 | not recorded |
| teardown | passed | 1.6023663799278438 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 222/222; truncated at capture: false): ATOMIC-MISS swap: candidate A opcode=6 size=6 channel=0 source=0<br>ATOMIC-MISS swap: resp miss=0 replay=0 error=0<br>ATOMIC-MISS add: candidate A opcode=6 size=6 channel=0 source=0<br>ATOMIC-MISS add: resp miss=0 replay=0 error=0<br>

</details>

<a id="case-28"></a>

<details><summary>C28 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;cmo&#95;basic&#95;handshake&#95;address&#95;and&#95;error&#95;response</summary>

- selftest: false; roles: —; scenario tags: S-CMO-BASIC
- declared_native_seed: 124186; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py; matching build IDs: a132a72483b5b4ef90f8d1305e54e423899267b9afb3b3b9aec77df8937a6311
- Waveform: [results/20261226T043012Z-eba986db/waveforms/main/dut-33.fst](../results/20261226T043012Z-eba986db/waveforms/main/dut-33.fst); DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.3682769269216806 | not recorded |
| call | passed | 2.950520794838667 | not recorded |
| teardown | passed | 1.713453448144719 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 285/285; truncated at capture: false): CMO-BASIC op0-ok: candidate A opcode=12 size=6 channel=0 source=0x11<br>CMO-BASIC op1-denied: candidate A opcode=13 size=6 channel=1 source=0x11<br>CMO-BASIC op2-corrupt: candidate A opcode=14 size=6 channel=0 source=0x11<br>CMO-BASIC op0-ok: candidate A opcode=12 size=6 channel=1 source=0x11<br>

</details>

<a id="case-29"></a>

<details><summary>C29 · FAIL · tests/test&#95;scenario&#95;templates.py::test&#95;err&#95;refill&#95;d&#95;denied&#95;corrupt&#95;error&#95;propagation</summary>

- selftest: false; roles: —; scenario tags: S-ERR-REFILL
- declared_native_seed: 124186; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py; matching build IDs: a132a72483b5b4ef90f8d1305e54e423899267b9afb3b3b9aec77df8937a6311
- Waveform: [results/20261226T043012Z-eba986db/waveforms/main/dut-34.fst](../results/20261226T043012Z-eba986db/waveforms/main/dut-34.fst); DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py
- Associated issues: [docs/bugs/open/BUG-001-CASE-002-denied&#95;corrupt&#95;refill&#95;no&#95;io&#95;error/report.md](bugs/open/BUG-001-CASE-002-denied_corrupt_refill_no_io_error/report.md)

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.2183537168893963 | not recorded |
| call | failed | 3.8357307319529355 | not recorded |
| teardown | passed | 1.6484711158555 | not recorded |

**call failure:**        domain&#95;end = env.monitor.cycle<br>            observed = &#91;<br>                snap<br>                for snap in env.snapshots()<br>                if grant&#95;start &lt;= snap.cycle &lt;= domain&#95;end<br>                and snap.u(&quot;io&#95;error&#95;valid&quot;) == 1<br>            &#93;<br>            if observed:<br>                for snap … (see cases.json) … erved after injected D error domains: load-denied, load-corrupt, atomic-denied, atomic-corrupt (load/atomics response error fields matched the injected domain)<br>E       assert not &#91;&&#35;x27;load-denied&&#35;x27;, &&#35;x27;load-corrupt&&#35;x27;, &&#35;x27;atomic-denied&&#35;x27;, &&#35;x27;atomic-corrupt&&#35;x27;&#93;<br><br>tests/test&#95;scenario&#95;templates.py:2403: AssertionError

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 266/266; truncated at capture: false): ERR-REFILL load denied: followup cycle=287 denied=1 corrupt=0<br>ERR-REFILL load corrupt: followup cycle=326 denied=0 corrupt=1<br>ERR-REFILL atomic denied: cycle=355 denied=1 corrupt=0 error=1 miss=0<br>ERR-REFILL atomic corrupt: cycle=374 denied=0 corrupt=1 error=1 miss=0<br>

</details>

<a id="case-30"></a>

<details><summary>C30 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;evict&#95;block&#95;blocks&#95;same&#95;block&#95;miss&#95;until&#95;ack</summary>

- selftest: false; roles: —; scenario tags: S-EVICT-BLOCK
- declared_native_seed: 124186; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py; matching build IDs: a132a72483b5b4ef90f8d1305e54e423899267b9afb3b3b9aec77df8937a6311
- Waveform: [results/20261226T043012Z-eba986db/waveforms/main/dut-29.fst](../results/20261226T043012Z-eba986db/waveforms/main/dut-29.fst); DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.2327635628171265 | not recorded |
| call | passed | 4.245408243034035 | not recorded |
| teardown | passed | 1.6691995209548622 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 50/50; truncated at capture: false): EVICT-BLOCK 6th response: miss=1 handled=0 mshr=0<br>

</details>

<a id="case-31"></a>

<details><summary>C31 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;evict&#95;clean&#95;release&#95;and&#95;refill</summary>

- selftest: false; roles: —; scenario tags: S-EVICT-CLEAN
- declared_native_seed: 124186; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py; matching build IDs: a132a72483b5b4ef90f8d1305e54e423899267b9afb3b3b9aec77df8937a6311
- Waveform: [results/20261226T043012Z-eba986db/waveforms/main/dut-28.fst](../results/20261226T043012Z-eba986db/waveforms/main/dut-28.fst); DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.241392137017101 | not recorded |
| call | passed | 3.65689662611112 | not recorded |
| teardown | passed | 1.5491593370679766 | not recorded |

</details>

<a id="case-32"></a>

<details><summary>C32 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;evict&#95;dirty&#95;release&#95;data&#95;and&#95;ack</summary>

- selftest: false; roles: —; scenario tags: S-EVICT-DIRTY
- declared_native_seed: 124186; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py; matching build IDs: a132a72483b5b4ef90f8d1305e54e423899267b9afb3b3b9aec77df8937a6311
- Waveform: [results/20261226T043012Z-eba986db/waveforms/main/dut-27.fst](../results/20261226T043012Z-eba986db/waveforms/main/dut-27.fst); DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.2322583459317684 | not recorded |
| call | passed | 4.025902722030878 | not recorded |
| teardown | passed | 1.7064855208154768 | not recorded |

</details>

<a id="case-33"></a>

<details><summary>C33 · UNCERTAIN · tests/test&#95;scenario&#95;templates.py::test&#95;load&#95;conflict&#95;same&#95;line&#95;or&#95;bank</summary>

- selftest: false; roles: —; scenario tags: S-LOAD-CONFLICT
- declared_native_seed: 124186; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py; matching build IDs: a132a72483b5b4ef90f8d1305e54e423899267b9afb3b3b9aec77df8937a6311
- Waveform: [results/20261226T043012Z-eba986db/waveforms/main/dut-19.fst](../results/20261226T043012Z-eba986db/waveforms/main/dut-19.fst); DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.1838688380084932 | not recorded |
| call | passed | 2.9393507689237595 | not recorded |
| teardown | passed | 1.5574203950818628 | not recorded |

**setup uncertainty:** reason: same-beat conflict legal domain and arbitration semantics are unconfirmed (DC-R-004); candidate conflict outputs are recorded as a gap; reference: ut&#95;project/docs/spec/verification/DCache.md&#35;S-LOAD-CONFLICT

**call uncertainty:** reason: same-beat conflict legal domain and arbitration semantics are unconfirmed (DC-R-004); candidate conflict outputs are recorded as a gap; reference: ut&#95;project/docs/spec/verification/DCache.md&#35;S-LOAD-CONFLICT

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 262/262; truncated at capture: false): LOAD-CONFLICT candidate conflict pins: {&&#35;x27;io&#95;lsu&#95;load&#95;0&#95;s2&#95;bank&#95;conflict&&#35;x27;: &#91;&#93;, &&#35;x27;io&#95;lsu&#95;load&#95;0&#95;s2&#95;rr&#95;bank&#95;conflict&&#35;x27;: &#91;&#93;, &&#35;x27;io&#95;lsu&#95;load&#95;0&#95;s2&#95;mq&#95;nack&&#35;x27;: &#91;&#93;, &&#35;x27;io&#95;lsu&#95;load&#95;1&#95;s2&#95;bank&#95;conflict&&#35;x27;: &#91;&#93;, &&#35;x27;io&#95;lsu&#95;load&#95;1&#95;s2&#95;rr&#95;bank&#95;conflict&&#35;x27;: &#91;&#93;, &&#35;x27;io&#95;lsu&#95;load&#95;1&#95;s2&#95;mq&#95;nack&&#35;x27;: &#91;&#93;}<br>

**teardown uncertainty:** reason: same-beat conflict legal domain and arbitration semantics are unconfirmed (DC-R-004); candidate conflict outputs are recorded as a gap; reference: ut&#95;project/docs/spec/verification/DCache.md&#35;S-LOAD-CONFLICT

</details>

<a id="case-34"></a>

<details><summary>C34 · UNCERTAIN · tests/test&#95;scenario&#95;templates.py::test&#95;load&#95;kill&#95;s1&#95;s2</summary>

- selftest: false; roles: —; scenario tags: S-LOAD-KILL
- declared_native_seed: 124186; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py; matching build IDs: a132a72483b5b4ef90f8d1305e54e423899267b9afb3b3b9aec77df8937a6311
- Waveform: [results/20261226T043012Z-eba986db/waveforms/main/dut-20.fst](../results/20261226T043012Z-eba986db/waveforms/main/dut-20.fst); DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.2204231440555304 | not recorded |
| call | passed | 2.911216043168679 | not recorded |
| teardown | passed | 1.7500414720270783 | not recorded |

**setup uncertainty:** reason: s1&#95;kill/s2&#95;kill legal beat and cancellation contract are unconfirmed (DC-R-016); only the no-kill legal boundary is exercised; reference: ut&#95;project/docs/spec/verification/DCache.md&#35;S-LOAD-KILL

**call uncertainty:** reason: s1&#95;kill/s2&#95;kill legal beat and cancellation contract are unconfirmed (DC-R-016); only the no-kill legal boundary is exercised; reference: ut&#95;project/docs/spec/verification/DCache.md&#35;S-LOAD-KILL

**teardown uncertainty:** reason: s1&#95;kill/s2&#95;kill legal beat and cancellation contract are unconfirmed (DC-R-016); only the no-kill legal boundary is exercised; reference: ut&#95;project/docs/spec/verification/DCache.md&#35;S-LOAD-KILL

</details>

<a id="case-35"></a>

<details><summary>C35 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;load&#95;lane&#95;independent</summary>

- selftest: false; roles: —; scenario tags: S-LOAD-LANE
- declared_native_seed: 124186; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py; matching build IDs: a132a72483b5b4ef90f8d1305e54e423899267b9afb3b3b9aec77df8937a6311
- Waveform: [results/20261226T043012Z-eba986db/waveforms/main/dut-18.fst](../results/20261226T043012Z-eba986db/waveforms/main/dut-18.fst); DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.2021704870276153 | not recorded |
| call | passed | 3.1998179291840643 | not recorded |
| teardown | passed | 1.8178162728436291 | not recorded |

</details>

<a id="case-36"></a>

<details><summary>C36 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;miss&#95;channel&#95;selection&#95;paddr&#95;bit6</summary>

- selftest: false; roles: —; scenario tags: S-MISS-CH
- declared_native_seed: 124186; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py; matching build IDs: a132a72483b5b4ef90f8d1305e54e423899267b9afb3b3b9aec77df8937a6311
- Waveform: [results/20261226T043012Z-eba986db/waveforms/main/dut-23.fst](../results/20261226T043012Z-eba986db/waveforms/main/dut-23.fst); DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.17708968417719 | not recorded |
| call | passed | 2.9196181120350957 | not recorded |
| teardown | passed | 1.719271880807355 | not recorded |

</details>

<a id="case-37"></a>

<details><summary>C37 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;miss&#95;load&#95;acquire&#95;grantdata&#95;two&#95;beats</summary>

- selftest: false; roles: —; scenario tags: S-MISS-LOAD
- declared_native_seed: 124186; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py; matching build IDs: a132a72483b5b4ef90f8d1305e54e423899267b9afb3b3b9aec77df8937a6311
- Waveform: [results/20261226T043012Z-eba986db/waveforms/main/dut-21.fst](../results/20261226T043012Z-eba986db/waveforms/main/dut-21.fst); DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.2581937848590314 | not recorded |
| call | passed | 2.85417567496188 | not recorded |
| teardown | passed | 1.5527444139588624 | not recorded |

</details>

<a id="case-38"></a>

<details><summary>C38 · UNCERTAIN · tests/test&#95;scenario&#95;templates.py::test&#95;misspool&#95;sources&#95;unique&#95;and&#95;capacity&#95;recovery</summary>

- selftest: false; roles: —; scenario tags: S-MISSPOOL
- declared_native_seed: 124186; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py; matching build IDs: a132a72483b5b4ef90f8d1305e54e423899267b9afb3b3b9aec77df8937a6311
- Waveform: [results/20261226T043012Z-eba986db/waveforms/main/dut-38.fst](../results/20261226T043012Z-eba986db/waveforms/main/dut-38.fst); DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.221161943860352 | not recorded |
| call | passed | 5.405055626062676 | not recorded |
| teardown | passed | 1.824573874939233 | not recorded |

**setup uncertainty:** reason: 16+4 saturation threshold, blocked response form and recovery beat are unconfirmed (DC-R-024); raw pool behavior and source ledger are recorded with legal 21-line miss burst; reference: ut&#95;project/docs/spec/verification/DCache.md&#35;S-MISSPOOL

**call uncertainty:** reason: 16+4 saturation threshold, blocked response form and recovery beat are unconfirmed (DC-R-024); raw pool behavior and source ledger are recorded with legal 21-line miss burst; reference: ut&#95;project/docs/spec/verification/DCache.md&#35;S-MISSPOOL

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 867/867; truncated at capture: false): MISSPOOL initial A wave: count=16 sources=&#91;0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15&#93;<br>MISSPOOL responses: &#35;0:miss=1,handled=0,nack=0, &#35;1:miss=1,handl … (see cases.json) … ,nack=0<br>MISSPOOL A handshakes=16 served=16 unique&#95;sources=16<br>MISSPOOL classified: allocated=16 blocked=5 nack&#95;seen=&#91;10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20&#93;<br>

**teardown uncertainty:** reason: 16+4 saturation threshold, blocked response form and recovery beat are unconfirmed (DC-R-024); raw pool behavior and source ledger are recorded with legal 21-line miss burst; reference: ut&#95;project/docs/spec/verification/DCache.md&#35;S-MISSPOOL

</details>

<a id="case-39"></a>

<details><summary>C39 · UNCERTAIN · tests/test&#95;scenario&#95;templates.py::test&#95;perf&#95;bore&#95;idle&#95;tieoff&#95;nonx&#95;no&#95;spurious</summary>

- selftest: false; roles: —; scenario tags: S-PERF-BORE
- declared_native_seed: 124186; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py; matching build IDs: a132a72483b5b4ef90f8d1305e54e423899267b9afb3b3b9aec77df8937a6311
- Waveform: [results/20261226T043012Z-eba986db/waveforms/main/dut-37.fst](../results/20261226T043012Z-eba986db/waveforms/main/dut-37.fst); DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.2504706629551947 | not recorded |
| call | passed | 2.968667143024504 | not recorded |
| teardown | passed | 1.7417384048458189 | not recorded |

**setup uncertainty:** reason: idle bore/SRAM tie-off legal values and perf/bore functional semantics are unconfirmed (DC-R-023); only non-X/no-spurious and the legal transaction are checked; reference: ut&#95;project/docs/spec/verification/DCache.md&#35;S-PERF-BORE

**call uncertainty:** reason: idle bore/SRAM tie-off legal values and perf/bore functional semantics are unconfirmed (DC-R-023); only non-X/no-spurious and the legal transaction are checked; reference: ut&#95;project/docs/spec/verification/DCache.md&#35;S-PERF-BORE

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 2518/2518; truncated at capture: false): PERF-BORE idle outdata raw=&#91;(259, 258969149639016367303433234, 0), (260, 258969149639016367303433234, 0), (261, 258969149639016367303433234, 0), (262, 258969149 … (see cases.json) …  io&#95;perf&#95;34&#95;value=0, io&#95;perf&#95;35&#95;value=0, io&#95;perf&#95;36&#95;value=0, io&#95;perf&#95;37&#95;value=0, io&#95;perf&#95;38&#95;value=0, io&#95;perf&#95;39&#95;value=0, io&#95;perf&#95;40&#95;value=0, io&#95;perf&#95;41&#95;value=0<br>

**teardown uncertainty:** reason: idle bore/SRAM tie-off legal values and perf/bore functional semantics are unconfirmed (DC-R-023); only non-X/no-spurious and the legal transaction are checked; reference: ut&#95;project/docs/spec/verification/DCache.md&#35;S-PERF-BORE

</details>

<a id="case-40"></a>

<details><summary>C40 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;prefetch&#95;handshake&#95;row&#95;install&#95;and&#95;demand&#95;load</summary>

- selftest: false; roles: —; scenario tags: S-PREFETCH
- declared_native_seed: 124186; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py; matching build IDs: a132a72483b5b4ef90f8d1305e54e423899267b9afb3b3b9aec77df8937a6311
- Waveform: [results/20261226T043012Z-eba986db/waveforms/main/dut-24.fst](../results/20261226T043012Z-eba986db/waveforms/main/dut-24.fst); DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.1786516541615129 | not recorded |
| call | passed | 2.86934732994996 | not recorded |
| teardown | passed | 1.6911967978812754 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 47/47; truncated at capture: false): PREFETCH meta&#95;prefetch raw=2 pf&#95;source&#95;value=2<br>

</details>

<a id="case-41"></a>

<details><summary>C41 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;probe&#95;backpressure&#95;fills&#95;probe&#95;queue&#95;b&#95;ready&#95;low</summary>

- selftest: false; roles: —; scenario tags: S-PROBE
- declared_native_seed: 124186; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py; matching build IDs: a132a72483b5b4ef90f8d1305e54e423899267b9afb3b3b9aec77df8937a6311
- Waveform: [results/20261226T043012Z-eba986db/waveforms/main/dut-41.fst](../results/20261226T043012Z-eba986db/waveforms/main/dut-41.fst); DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.2330780059564859 | not recorded |
| call | passed | 12.175597158959135 | not recorded |
| teardown | passed | 1.6093501839786768 | not recorded |

</details>

<a id="case-42"></a>

<details><summary>C42 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;probe&#95;resident&#95;b&#95;to&#95;c&#95;response</summary>

- selftest: false; roles: —; scenario tags: S-PROBE
- declared_native_seed: 124186; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py; matching build IDs: a132a72483b5b4ef90f8d1305e54e423899267b9afb3b3b9aec77df8937a6311
- Waveform: [results/20261226T043012Z-eba986db/waveforms/main/dut-30.fst](../results/20261226T043012Z-eba986db/waveforms/main/dut-30.fst); DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.3336508970241994 | not recorded |
| call | passed | 3.770487836096436 | not recorded |
| teardown | passed | 1.5543320418801159 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 124/124; truncated at capture: false): PROBE clean: C events=&#91;(0, 4, &&#35;x27;0x9800&&#35;x27;, &&#35;x27;0x11&&#35;x27;)&#93;<br>PROBE dirty: C events=&#91;(0, 5, &&#35;x27;0xa400&&#35;x27;, &&#35;x27;0x11&&#35;x27;), (0, 5, &&#35;x27;0xa400&&#35;x27;, &&#35;x27;0x11&&#35;x27;)&#93;<br>

</details>

<a id="case-43"></a>

<details><summary>C43 · UNCERTAIN · tests/test&#95;scenario&#95;templates.py::test&#95;sideband&#95;idle&#95;nonx&#95;no&#95;spurious&#95;events</summary>

- selftest: false; roles: —; scenario tags: S-SIDEBAND-IDLE
- declared_native_seed: 124186; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py; matching build IDs: a132a72483b5b4ef90f8d1305e54e423899267b9afb3b3b9aec77df8937a6311
- Waveform: [results/20261226T043012Z-eba986db/waveforms/main/dut-39.fst](../results/20261226T043012Z-eba986db/waveforms/main/dut-39.fst); DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.4648704950232059 | not recorded |
| call | passed | 3.14856210607104 | not recorded |
| teardown | passed | 1.7633081139065325 | not recorded |

**setup uncertainty:** reason: sideband functional semantics and candidate all-0 idle tie-off are unconfirmed (DC-R-015); only non-X/no-spurious and the planned load/store transaction are checked; reference: ut&#95;project/docs/spec/verification/DCache.md&#35;S-SIDEBAND-IDLE

**call uncertainty:** reason: sideband functional semantics and candidate all-0 idle tie-off are unconfirmed (DC-R-015); only non-X/no-spurious and the planned load/store transaction are checked; reference: ut&#95;project/docs/spec/verification/DCache.md&#35;S-SIDEBAND-IDLE

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 512/512; truncated at capture: false): SIDEBAND-IDLE candidate tie-off inputs: io&#95;l2&#95;hint&#95;0&#95;valid=0, io&#95;l2&#95;hint&#95;0&#95;bits&#95;sourceId=0, io&#95;l2&#95;hint&#95;1&#95;valid=0, io&#95;l2&#95;hint&#95;1&#95;bits&#95;sourceId=0, io&#95;l2&#95;pf&#95;store&#95;o … (see cases.json) … andidate/resolve raw events=&#91;(267, &&#35;x27;auto&#95;spec&#95;fabric&#95;source&#95;out&#95;candidate&#95;0&#95;valid&&#35;x27;)&#93; E GrantAck raw events=&#91;(271, 0, 1, 0)&#93; evict&#95;req raw events=&#91;(275, &&#35;x27;0x0&&#35;x27;)&#93;<br>

**teardown uncertainty:** reason: sideband functional semantics and candidate all-0 idle tie-off are unconfirmed (DC-R-015); only non-X/no-spurious and the planned load/store transaction are checked; reference: ut&#95;project/docs/spec/verification/DCache.md&#35;S-SIDEBAND-IDLE

</details>

<a id="case-44"></a>

<details><summary>C44 · UNCERTAIN · tests/test&#95;scenario&#95;templates.py::test&#95;status&#95;store&#95;empty&#95;l1miss&#95;evict&#95;outputs</summary>

- selftest: false; roles: —; scenario tags: S-STATUS
- declared_native_seed: 124186; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py; matching build IDs: a132a72483b5b4ef90f8d1305e54e423899267b9afb3b3b9aec77df8937a6311
- Waveform: [results/20261226T043012Z-eba986db/waveforms/main/dut-36.fst](../results/20261226T043012Z-eba986db/waveforms/main/dut-36.fst); DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.1776188400108367 | not recorded |
| call | passed | 4.382036300143227 | not recorded |
| teardown | passed | 1.6486336451489478 | not recorded |

**setup uncertainty:** reason: status output semantics and registered sampling beat are unconfirmed (DC-R-022); raw snapshots recorded against independent ledger; reference: ut&#95;project/docs/spec/verification/DCache.md&#35;S-STATUS

**call uncertainty:** reason: status output semantics and registered sampling beat are unconfirmed (DC-R-022); raw snapshots recorded against independent ledger; reference: ut&#95;project/docs/spec/verification/DCache.md&#35;S-STATUS

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 716/716; truncated at capture: false): STATUS idle: mshr&#95;store&#95;empty=1 l1Miss=0 evict&#95;valid=0 evict&#95;vaddr=0xfbbab1eca9e7<br>STATUS store-miss: kind=hit response&#95;cycle=269 mshr&#95;store&#95;empty&#95;trace=&#91;(266, 1 … (see cases.json) …  408, 409, 410&#93; mshr&#95;store&#95;empty&#95;trace=&#91;(399, 1), (400, 1), (401, 1), (402, 1), (403, 1), (404, 1), (405, 1), (406, 1), (407, 1), (408, 1), (409, 1), (410, 1)&#93;<br>

**teardown uncertainty:** reason: status output semantics and registered sampling beat are unconfirmed (DC-R-022); raw snapshots recorded against independent ledger; reference: ut&#95;project/docs/spec/verification/DCache.md&#35;S-STATUS

</details>

<a id="case-45"></a>

<details><summary>C45 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;store&#95;hit&#95;mask&#95;update&#95;and&#95;load&#95;readback</summary>

- selftest: false; roles: —; scenario tags: S-STORE-HIT
- declared_native_seed: 124186; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py; matching build IDs: a132a72483b5b4ef90f8d1305e54e423899267b9afb3b3b9aec77df8937a6311
- Waveform: [results/20261226T043012Z-eba986db/waveforms/main/dut-25.fst](../results/20261226T043012Z-eba986db/waveforms/main/dut-25.fst); DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.26679498096928 | not recorded |
| call | passed | 2.728964490117505 | not recorded |
| teardown | passed | 1.631083345040679 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 45/45; truncated at capture: false): STORE-HIT response: kind=hit cycle=295 id=17<br>

</details>

<a id="case-46"></a>

<details><summary>C46 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;store&#95;merge&#95;same&#95;line&#95;partial&#95;masks</summary>

- selftest: false; roles: —; scenario tags: S-STORE-MERGE
- declared_native_seed: 124186; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py; matching build IDs: a132a72483b5b4ef90f8d1305e54e423899267b9afb3b3b9aec77df8937a6311
- Waveform: [results/20261226T043012Z-eba986db/waveforms/main/dut-26.fst](../results/20261226T043012Z-eba986db/waveforms/main/dut-26.fst); DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.200601581018418 | not recorded |
| call | passed | 2.9803780410438776 | not recorded |
| teardown | passed | 16.23765529296361 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 52/52; truncated at capture: false): STORE-MERGE responses: first=hit@269 second=hit@272<br>

</details>

<a id="case-47"></a>

<details><summary>C47 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;store&#95;miss&#95;full&#95;overwrite&#95;vs&#95;partial&#95;mask</summary>

- selftest: false; roles: —; scenario tags: S-STORE-MISS
- declared_native_seed: 124186; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py; matching build IDs: a132a72483b5b4ef90f8d1305e54e423899267b9afb3b3b9aec77df8937a6311
- Waveform: [results/20261226T043012Z-eba986db/waveforms/main/dut-22.fst](../results/20261226T043012Z-eba986db/waveforms/main/dut-22.fst); DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.2013512889388949 | not recorded |
| call | passed | 3.1144468300044537 | not recorded |
| teardown | passed | 1.584039402892813 | not recorded |

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 242/242; truncated at capture: false): STORE-MISS full: A opcode=7 param=1 size=6 channel=0 source=0<br>STORE-MISS full: store response kind=hit cycle=269 id=5<br>STORE-MISS partial: A opcode=6 param=1 size=6 channel=1 source=0<br>STORE-MISS partial: store response kind=hit cycle=298 id=6<br>

</details>

<a id="case-48"></a>

<details><summary>C48 · UNCERTAIN · tests/test&#95;scenario&#95;templates.py::test&#95;wakeup&#95;load&#95;d&#95;event&#95;and&#95;mshrid</summary>

- selftest: false; roles: —; scenario tags: S-WAKEUP
- declared_native_seed: 124186; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py; matching build IDs: a132a72483b5b4ef90f8d1305e54e423899267b9afb3b3b9aec77df8937a6311
- Waveform: [results/20261226T043012Z-eba986db/waveforms/main/dut-40.fst](../results/20261226T043012Z-eba986db/waveforms/main/dut-40.fst); DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.335852304007858 | not recorded |
| call | passed | 3.4088076120242476 | not recorded |
| teardown | passed | 1.628291335888207 | not recorded |

**setup uncertainty:** reason: loadWakeup trigger condition, valid beat and mshrId consumption are unconfirmed (DC-R-017); D source and raw loadWakeup correspondence are recorded; reference: ut&#95;project/docs/spec/verification/DCache.md&#35;S-WAKEUP

**call uncertainty:** reason: loadWakeup trigger condition, valid beat and mshrId consumption are unconfirmed (DC-R-017); D source and raw loadWakeup correspondence are recorded; reference: ut&#95;project/docs/spec/verification/DCache.md&#35;S-WAKEUP

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 376/376; truncated at capture: false): WAKEUP ch0 cycle=271: opcode=5 d&#95;source=0x0 wakeup&#95;valid=1 wakeup&#95;mshr=0 candidate&#95;match=True<br>WAKEUP ch0 cycle=272: opcode=5 d&#95;source=0x0 wakeup&#95;valid=1 wakeup&#95; … (see cases.json) … =5 d&#95;source=0x0 wakeup&#95;valid=1 wakeup&#95;mshr=0 candidate&#95;match=True<br>WAKEUP ch1 cycle=301: opcode=5 d&#95;source=0x0 wakeup&#95;valid=1 wakeup&#95;mshr=0 candidate&#95;match=True<br>

**teardown uncertainty:** reason: loadWakeup trigger condition, valid beat and mshrId consumption are unconfirmed (DC-R-017); D source and raw loadWakeup correspondence are recorded; reference: ut&#95;project/docs/spec/verification/DCache.md&#35;S-WAKEUP

</details>

<a id="case-49"></a>

<details><summary>C49 · UNCERTAIN · tests/test&#95;scenario&#95;templates.py::test&#95;wfi&#95;safe&#95;and&#95;a&#95;channel&#95;masking</summary>

- selftest: false; roles: —; scenario tags: S-WFI
- declared_native_seed: 124186; effective native seed: not proved by receipt.
- Native DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py; matching build IDs: a132a72483b5b4ef90f8d1305e54e423899267b9afb3b3b9aec77df8937a6311
- Waveform: [results/20261226T043012Z-eba986db/waveforms/main/dut-35.fst](../results/20261226T043012Z-eba986db/waveforms/main/dut-35.fst); DUT: class: DUTDCache; source: /home/piyan/XS/workspace/output/task-000011/workspace/ut&#95;project/dut/DCache/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.2357918689958751 | not recorded |
| call | passed | 3.4607903531286865 | not recorded |
| teardown | passed | 1.7214735050220042 | not recorded |

**setup uncertainty:** reason: wfiReq/wfiSafe pending definition, registered beat and drain guarantee are unconfirmed (DC-R-020/OBS-12); raw observations recorded; reference: ut&#95;project/docs/spec/verification/DCache.md&#35;S-WFI

**call uncertainty:** reason: wfiReq/wfiSafe pending definition, registered beat and drain guarantee are unconfirmed (DC-R-020/OBS-12); raw observations recorded; reference: ut&#95;project/docs/spec/verification/DCache.md&#35;S-WFI

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 391/391; truncated at capture: false): WFI idle wfiReq=1: c267:safe=0,a0=0,a1=0, c268:safe=1,a0=0,a1=0, c269:safe=1,a0=0,a1=0, c270:safe=1,a0=0,a1=0<br>WFI pending miss wfiReq=1: c276:safe=0,a0=0,a1=0,  … (see cases.json) …  CMO pending wfiReq=1: c308:safe=1,a0=0,a1=0, c309:safe=1,a0=0,a1=0, c310:safe=1,a0=0,a1=0, c311:safe=1,a0=0,a1=0, c312:safe=1,a0=0,a1=0, c313:safe=1,a0=0,a1=0<br>

**teardown uncertainty:** reason: wfiReq/wfiSafe pending definition, registered beat and drain guarantee are unconfirmed (DC-R-020/OBS-12); raw observations recorded; reference: ut&#95;project/docs/spec/verification/DCache.md&#35;S-WFI

</details>

### Run provenance and original artifacts

- Recorded runtime: python: /home/piyan/.venvs/ucagent/bin/python; toffee&#95;module: /home/piyan/.venvs/ucagent/lib/python3.12/site-packages/toffee/&#95;&#95;init&#95;&#95;.py; toffee&#95;version: 2.4.1; xcomm&#95;version: 2.1.0
- Recorded selection: keyword: ; markers: ; targets: tests
- Recorded exit code: 1 (not a hardware verdict)
- Source-map identity: files: 104; sha256: 3a125febd50ba2c87d1ea215f53cad3df92eac648db3ede0fffa7348c1889ec2
- Receipt signature: a906fdc003f557c99f36a6bf8b2ad33988b7cf1af4f8749d4fe9c646f327ac2b

The receipt and manifest retain source hashes and build identities. Equal requested or declared seeds do not establish identical native stimulus across versions.

- [results/20261226T043012Z-eba986db/cases.json](../results/20261226T043012Z-eba986db/cases.json)
- [results/20261226T043012Z-eba986db/junit.xml](../results/20261226T043012Z-eba986db/junit.xml)
- [results/20261226T043012Z-eba986db/manifest.json](../results/20261226T043012Z-eba986db/manifest.json)
- [results/20261226T043012Z-eba986db/receipt.json](../results/20261226T043012Z-eba986db/receipt.json)
- [results/20261226T043012Z-eba986db/stderr.log](../results/20261226T043012Z-eba986db/stderr.log)
- [results/20261226T043012Z-eba986db/stdout.log](../results/20261226T043012Z-eba986db/stdout.log)

<!-- toffee-ut-summary:end -->
