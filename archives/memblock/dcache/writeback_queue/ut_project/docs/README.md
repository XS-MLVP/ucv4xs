
# Verification report



## 交付说明

### 本轮结论

本报告基于当前签名完整运行 `results/20261225T123309Z-848fd0ca`（order 79，status complete，full_selection=true，requested seed=136891，native build `853f21791e4f4a74283f4ae9653de79beae8b441523227c0bee73291355c9b76`）。本次共执行 39 个 pytest nodeid：25 个功能候选节点（16 个定向功能节点 + 9 个 `@pytest.mark.random` 随机节点，覆盖全部 12 个 active 场景）和 14 个设施自检节点，原始结果均为 PASS（39 PASS / 0 FAIL / 0 ERROR / 0 UNCERTAIN）。运行未修改 RTL，未放宽 expected、覆盖 bin 或目标。精确 nodeid 与逐阶段结果见下方生成区及 `../results/20261225T123309Z-848fd0ca/cases.json`。

当前交付状态为 **INCOMPLETE**，不等于硬件验收通过，也不等于全部要求已证明：文档模式为 `derive`、`UTProject(action="inspect")` 返回 `documents: {}`，全部 11 条 requirement（WQ-REQ-ACCEPT、WQ-ADDR-CONFLICT、WQ-RESP-TYPE、WQ-CHANNEL、WQ-LIFECYCLE、WQ-MULTIBEAT、WQ-ARB、WQ-MISS-BLOCK、WQ-RESET-RECOVER、WQ-RESET-INFLIGHT、WQ-PERF）均为 inferred 或 open，没有独立 confirmed 依据。

### 缺陷报告对账

- 当前签名 full 的失败节点（含 14 个设施自检）为 0，因此不创建 `docs/bugs/open/` 下的 CASE 目录，也不预建 `reproduce.md` 或 `fix.md`；`docs/bugs/open/` 当前无失败问题记录。
- 6 个静态候选（S-WQ-C-STABLE、S-WQ-GRANT-CH、S-WQ-ADDR-CONFLICT-GRAN、S-WQ-MISS-BLOCK-GRAN、S-WQ-RESET-INFLIGHT、S-WQ-PERF-GAP）缺少独立合同或区分性实验，全部保持 `unconfirmed`，仅记录在 [静态候选审查](reviews/WritebackQueue-static-review.md)，未当作动态缺陷或 RTL 根因确认。

### 实际验证范围与覆盖

- 功能覆盖（是否要求：是；是否采集：是；是否复核：是）：`functional-coverage.json` 顶层 coverage=100%，6 组 `writeback_queue.{request,release,ack,multibeat,arb,reset}` 均 coverage=100%、goal_met=true、collection_complete=true、has_illegal=false，samples 分别为 541/177/141/443/177/104。
- 原生覆盖（是否要求：是；是否采集：是；是否复核：是，review state=complete）：line 294/296（2 个 justified，原始 99.32%，有效 100%）、branch 31/34（3 个 justified，原始 91.18%，有效 100%）、toggle 3302/3302（100%），均达到配置阈值（line 99%、branch 99%、toggle 90%）。
- 5 个 justified 零点均为生成包装/初始块结构点：`WritebackQueue_top.sv:123-124`（DPI finish 回调外壳，2 line）与 `WritebackEntry.sv:180`、`WritebackEntry_15.sv:180`、`ut_project/dut/WritebackQueue/WritebackQueue.sv:1021`（三处 `ENABLE_INITIAL_REG_` initial 块的 `if(reset)` else 分支，3 branch）；无功能 RTL 行为零点。独立依据记录在 [阶段复核证据](reviews/WritebackQueue-stage-evidence.md) 的 `line_coverage` 条目，覆盖审阅 `run` 指向当前签名 full。

### 已知缺口与未证明范围

- 6 个 deferred/open 场景无独立判据，不计验证信用：WQ-SC-ADDR-GRANULARITY、WQ-SC-LIFECYCLE-DACK-CHANNEL、WQ-SC-ARB-PRIORITY、WQ-SC-MISS-BLOCK-GRANULARITY、WQ-SC-RESET-INFLIGHT、WQ-SC-PERF-EVENTS。
- 全部 inferred/open requirement 与上述 6 个场景的关闭条件：设计 owner 需提供独立规格/合同，包括 io.req 地址冲突粒度、miss 阻塞粒度、复位取消与覆盖范围、仲裁优先级/公平性及 TileLink C 背压稳定性、D ack 通道关联、perf 事件/阈值/复位语义等；详见 [验证规格](spec/verification/WritebackQueue.md) 第 7 节与 [设计规格](spec/design/WritebackQueue.md) 第 5 节。
- 观察限制/出域项保持 open：D 通道其余字段（OBS-WQ-GRANT，由父层/总线层承接）、C 背压稳定性（OBS-WQ-C-STABLE）、粒度冲突（OBS-WQ-GRANULARITY）、非复位寄存器残留（OBS-WQ-RESET-REGS）、perf 寄存初值（OBS-WQ-PERF-REG）、`req_ready_dup` 本配置不存在（OBS-WQ-REQREADYDUP）、内部条目/仲裁状态不可直接观察。
- 设施状态：14 个 selftest 全部 PASS（含 checker 正反例、bundle/ownership/payload 校验、最小合法事务独立 expected、真实 DUT 合法控制），本次运行 setup/call/teardown 无失败；设施自检不替代 DUT 功能验证。

### 下一步

1. 请用户/设计 owner 针对 6 个 deferred/open 场景与 11 条 inferred/open requirement 提供独立合同或裁决（尤其是 io.req 冲突粒度与 miss 阻塞粒度、复位取消语义、仲裁/C 稳定性、D ack 通道关联、perf 合同）。
2. 取得独立依据后，在 `docs/spec/design` 与 `docs/spec/verification` 更新 basis 与 expected，补齐定向比较与成对控制，并对受影响节点定向复跑后按需重新发布全量。
3. 更新阶段审阅与 `UTProject(action="summary")`，再按新证据重新评估交付状态；在此之前不得宣称硬件完整通过或 RTL 根因确认。

### 原件入口

- 设计规格：[spec/design/WritebackQueue.md](spec/design/WritebackQueue.md)
- 验证规格：[spec/verification/WritebackQueue.md](spec/verification/WritebackQueue.md)
- 阶段复核证据：[reviews/WritebackQueue-stage-evidence.md](reviews/WritebackQueue-stage-evidence.md)
- 静态候选审查：[reviews/WritebackQueue-static-review.md](reviews/WritebackQueue-static-review.md)
- 完整机器证据：[delivery-summary.json](delivery-summary.json)
- 当前签名运行原件：`../results/20261225T123309Z-848fd0ca/`（`cases.json`、`receipt.json`、`manifest.json`、`stdout.log`、`stderr.log`、`junit.xml`、波形 `waveforms/main/dut-*.fst`）

<!-- toffee-ut-summary:start -->

## ToffeeUT result

**Delivery status: INCOMPLETE**

- Run: [results/20261225T123309Z-848fd0ca](../results/20261225T123309Z-848fd0ca)
- Full selection: true; requested seed: 136891
- Full machine evidence: [delivery-summary.json](delivery-summary.json)

Counts are exact pytest nodeids. Non-selftest means functional-candidate selection, not proof of implementation or checking. Exit code 0 and coverage hits are not hardware PASS.

| Case population | Total | Raw outcomes |
|---|---:|---|
| all | 39 | PASS: 39 |
| functional | 25 | PASS: 25 |
| selftest | 14 | PASS: 14 |

### Scope and evidence gaps

- Unconfirmed requirements: WQ-REQ-ACCEPT, WQ-ADDR-CONFLICT, WQ-RESP-TYPE, WQ-CHANNEL, WQ-LIFECYCLE, WQ-MULTIBEAT, WQ-ARB, WQ-MISS-BLOCK, WQ-RESET-RECOVER, WQ-RESET-INFLIGHT, WQ-PERF
- Scope exclusions: WQ-SC-ADDR-GRANULARITY, WQ-SC-LIFECYCLE-DACK-CHANNEL, WQ-SC-ARB-PRIORITY, WQ-SC-MISS-BLOCK-GRANULARITY, WQ-SC-RESET-INFLIGHT, WQ-SC-PERF-EVENTS, static:S-WQ-C-STABLE, static:S-WQ-GRANT-CH, static:S-WQ-ADDR-CONFLICT-GRAN, static:S-WQ-MISS-BLOCK-GRAN, static:S-WQ-RESET-INFLIGHT, static:S-WQ-PERF-GAP
- Static candidates: id: S-WQ-C-STABLE; source: WritebackQueue/WritebackQueue.sv; status: unconfirmed, id: S-WQ-GRANT-CH; source: WritebackQueue/WritebackQueue.sv; status: unconfirmed, id: S-WQ-ADDR-CONFLICT-GRAN; source: WritebackQueue/WritebackQueue.sv; status: unconfirmed, id: S-WQ-MISS-BLOCK-GRAN; source: WritebackQueue/WritebackQueue.sv; status: unconfirmed, id: S-WQ-RESET-INFLIGHT; source: WritebackQueue/WritebackEntry.sv; status: unconfirmed, id: S-WQ-PERF-GAP; source: WritebackQueue/WritebackQueue.sv; status: unconfirmed

Functional coverage target met: true. Native coverage required: true; review state: complete.

| Native metric | Collection | Hit / found | Zero points | Raw | Effective | Justified | Optional gaps | Target |
|---|---|---:|---:|---:|---:|---:|---:|---|
| line | collected | 294 / 296 | 2 | 99.32% | 100.00% | 2 | 0 | 99% (met) |
| branch | collected | 31 / 34 | 3 | 91.18% | 100.00% | 3 | 0 | 99% (met) |
| toggle | collected | 3302 / 3302 | 0 | 100.00% | 100.00% | 0 | 0 | 90% (met) |

Coverage artifacts: [/home/piyan/XS/workspace/output/task-000010/workspace/ut&#95;project/results/20261225T123309Z-848fd0ca/functional-coverage.json](../results/20261225T123309Z-848fd0ca/functional-coverage.json); [/home/piyan/XS/workspace/output/task-000010/workspace/ut&#95;project/results/20261225T123309Z-848fd0ca/coverage.html](../results/20261225T123309Z-848fd0ca/coverage.html); [/home/piyan/XS/workspace/output/task-000010/workspace/ut&#95;project/results/20261225T123309Z-848fd0ca/native/853f21791e4f4a74283f4ae9653de79beae8b441523227c0bee73291355c9b76/coverage.dat](../results/20261225T123309Z-848fd0ca/native/853f21791e4f4a74283f4ae9653de79beae8b441523227c0bee73291355c9b76/coverage.dat)

### Scenario-to-case traceability

Each row is a planned contract. Matches are non-selftest cases with a tagged, passed/failed call phase, not proof of native execution or field checking. Raw outcomes are not requirement verdicts; rows can share nodeids.

Maintained contracts: [design](spec/design/WritebackQueue.md); [verification](spec/verification/WritebackQueue.md); [manual reviews](reviews).

| Scenario | Requirement / basis | Source | Scope / reason | Call-phase cases | Raw outcomes |
|---|---|---|---|---|---|
| WQ-SC-ADDR-GRANULARITY | WQ-ADDR-CONFLICT / open | [WritebackQueue/WritebackQueue.sv&#35;&#95;block&#95;conflict&#95;T&#95;36; WritebackQueue/WritebackQueue.scala&#35;block&#95;conflict; WritebackQueue/design&#95;&#95;functional-points-writeback-queue.md&#35;WQ-FP-001,WQ-FP-005](../../WritebackQueue/WritebackQueue.sv#_block_conflict_T_36%3B%20WritebackQueue%2FWritebackQueue.scala%23block_conflict%3B%20WritebackQueue%2Fdesign__functional-points-writeback-queue.md%23WQ-FP-001%2CWQ-FP-005) | deferred / WQ-ADDR-CONFLICT 粒度 open：文档未定义 io.req 冲突粒度，RTL 完整 48-bit 相等只是实现观察；关闭条件为设计 owner 用独立规格裁决粒度，承接方设计 owner；当前不扩大非法激励、不判 PASS/FAIL。 | No matching call-phase candidates recorded | — |
| WQ-SC-ARB-LOCK | WQ-ARB / inferred | [WritebackQueue/WritebackQueue.sv&#35;&#95;readys&#95;T,winners,beatsLeft,state&#95;&#42;,allowed&#95;&#42;,muxState&#95;&#42;; WritebackQueue/WritebackQueue.scala&#35;TLArbiter.lowest; 无独立仲裁文档](../../WritebackQueue/WritebackQueue.sv#_readys_T%2Cwinners%2CbeatsLeft%2Cstate_%2A%2Callowed_%2A%2CmuxState_%2A%3B%20WritebackQueue%2FWritebackQueue.scala%23TLArbiter.lowest%3B%20%E6%97%A0%E7%8B%AC%E7%AB%8B%E4%BB%B2%E8%A3%81%E6%96%87%E6%A1%A3) | active | [C1](#case-1), [C17](#case-17) | PASS: 2 |
| WQ-SC-ARB-PRIORITY | WQ-ARB / inferred | [WritebackQueue/WritebackQueue.sv&#35;&#95;readys&#95;T,winners,beatsLeft,state&#95;&#42;,allowed&#95;&#42;,muxState&#95;&#42;; WritebackQueue/WritebackQueue.scala&#35;TLArbiter.lowest; 无独立仲裁文档](../../WritebackQueue/WritebackQueue.sv#_readys_T%2Cwinners%2CbeatsLeft%2Cstate_%2A%2Callowed_%2A%2CmuxState_%2A%3B%20WritebackQueue%2FWritebackQueue.scala%23TLArbiter.lowest%3B%20%E6%97%A0%E7%8B%AC%E7%AB%8B%E4%BB%B2%E8%A3%81%E6%96%87%E6%A1%A3) | deferred / WQ-ARB 优先级与未锁定重仲裁仅由 RTL TLArbiter.lowest 结构推断，无独立仲裁/公平性/TileLink C 稳定性条款（OBS-WQ-C-STABLE open）；关闭条件为设计 owner 提供独立仲裁与 ready 等待稳定性规格，承接方设计 owner；当前不把 RTL 结构当作 expected。 | No matching call-phase candidates recorded | — |
| WQ-SC-CHANNEL-SELECT | WQ-CHANNEL / inferred | [WritebackQueue/WritebackQueue.sv&#35;demuxedEntryReleases&#95;&#42;&#95;&#91;01&#93;,io&#95;mem&#95;release&#95;ready,io&#95;mem&#95;release&#95;0/1; WritebackQueue/WritebackQueue.scala&#35;selectChannel,demuxByChannel; WritebackQueue/design&#95;&#95;functional-points-writeback-queue.md&#35;WQ-FP-003; WritebackQueue/DCacheWrapper.scala&#35;L1718-L1720](../../WritebackQueue/WritebackQueue.sv#demuxedEntryReleases_%2A_%5B01%5D%2Cio_mem_release_ready%2Cio_mem_release_0%2F1%3B%20WritebackQueue%2FWritebackQueue.scala%23selectChannel%2CdemuxByChannel%3B%20WritebackQueue%2Fdesign__functional-points-writeback-queue.md%23WQ-FP-003%3B%20WritebackQueue%2FDCacheWrapper.scala%23L1718-L1720) | active | [C3](#case-3) | PASS: 1 |
| WQ-SC-LIFECYCLE-ACK | WQ-LIFECYCLE / inferred | [WritebackQueue/WritebackEntry.sv&#35;state,remain,r&#95;counter,io&#95;mem&#95;grant&#95;ready,io&#95;block&#95;addr&#95;valid; WritebackQueue/WritebackQueue.sv&#35;&#95;GEN&#95;0..34,io&#95;mem&#95;grant&#95;&#42;&#95;ready; WritebackQueue/WritebackQueue.scala&#35;s&#95;release&#95;resp; WritebackQueue/design&#95;&#95;functional-points-writeback-queue.md&#35;WQ-FP-004; WritebackQueue/DCacheWrapper.scala&#35;L1741-L1751](../../WritebackQueue/WritebackEntry.sv#state%2Cremain%2Cr_counter%2Cio_mem_grant_ready%2Cio_block_addr_valid%3B%20WritebackQueue%2FWritebackQueue.sv%23_GEN_0..34%2Cio_mem_grant_%2A_ready%3B%20WritebackQueue%2FWritebackQueue.scala%23s_release_resp%3B%20WritebackQueue%2Fdesign__functional-points-writeback-queue.md%23WQ-FP-004%3B%20WritebackQueue%2FDCacheWrapper.scala%23L1741-L1751) | active | [C5](#case-5), [C20](#case-20) | PASS: 2 |
| WQ-SC-LIFECYCLE-DACK-CHANNEL | WQ-LIFECYCLE / inferred | [WritebackQueue/WritebackEntry.sv&#35;state,remain,r&#95;counter,io&#95;mem&#95;grant&#95;ready,io&#95;block&#95;addr&#95;valid; WritebackQueue/WritebackQueue.sv&#35;&#95;GEN&#95;0..34,io&#95;mem&#95;grant&#95;&#42;&#95;ready; WritebackQueue/WritebackQueue.scala&#35;s&#95;release&#95;resp; WritebackQueue/design&#95;&#95;functional-points-writeback-queue.md&#35;WQ-FP-004; WritebackQueue/DCacheWrapper.scala&#35;L1741-L1751](../../WritebackQueue/WritebackEntry.sv#state%2Cremain%2Cr_counter%2Cio_mem_grant_ready%2Cio_block_addr_valid%3B%20WritebackQueue%2FWritebackQueue.sv%23_GEN_0..34%2Cio_mem_grant_%2A_ready%3B%20WritebackQueue%2FWritebackQueue.scala%23s_release_resp%3B%20WritebackQueue%2Fdesign__functional-points-writeback-queue.md%23WQ-FP-004%3B%20WritebackQueue%2FDCacheWrapper.scala%23L1741-L1751) | deferred / D ack 通道关联义务未确认：RTL 仅按 source 匹配，不检查 grant 所在通道与 C 发送通道是否一致；关闭条件为独立 TileLink/DCacheWrapper 合同或设计 owner 确认通道关联，承接方设计 owner/协议负责人；当前不把 RTL 行为当作 expected。 | No matching call-phase candidates recorded | — |
| WQ-SC-LIFECYCLE-HOLD | WQ-LIFECYCLE / inferred | [WritebackQueue/WritebackEntry.sv&#35;state,remain,r&#95;counter,io&#95;mem&#95;grant&#95;ready,io&#95;block&#95;addr&#95;valid; WritebackQueue/WritebackQueue.sv&#35;&#95;GEN&#95;0..34,io&#95;mem&#95;grant&#95;&#42;&#95;ready; WritebackQueue/WritebackQueue.scala&#35;s&#95;release&#95;resp; WritebackQueue/design&#95;&#95;functional-points-writeback-queue.md&#35;WQ-FP-004; WritebackQueue/DCacheWrapper.scala&#35;L1741-L1751](../../WritebackQueue/WritebackEntry.sv#state%2Cremain%2Cr_counter%2Cio_mem_grant_ready%2Cio_block_addr_valid%3B%20WritebackQueue%2FWritebackQueue.sv%23_GEN_0..34%2Cio_mem_grant_%2A_ready%3B%20WritebackQueue%2FWritebackQueue.scala%23s_release_resp%3B%20WritebackQueue%2Fdesign__functional-points-writeback-queue.md%23WQ-FP-004%3B%20WritebackQueue%2FDCacheWrapper.scala%23L1741-L1751) | active | [C6](#case-6), [C21](#case-21) | PASS: 2 |
| WQ-SC-LIFECYCLE-PROBE | WQ-LIFECYCLE / inferred | [WritebackQueue/WritebackEntry.sv&#35;state,remain,r&#95;counter,io&#95;mem&#95;grant&#95;ready,io&#95;block&#95;addr&#95;valid; WritebackQueue/WritebackQueue.sv&#35;&#95;GEN&#95;0..34,io&#95;mem&#95;grant&#95;&#42;&#95;ready; WritebackQueue/WritebackQueue.scala&#35;s&#95;release&#95;resp; WritebackQueue/design&#95;&#95;functional-points-writeback-queue.md&#35;WQ-FP-004; WritebackQueue/DCacheWrapper.scala&#35;L1741-L1751](../../WritebackQueue/WritebackEntry.sv#state%2Cremain%2Cr_counter%2Cio_mem_grant_ready%2Cio_block_addr_valid%3B%20WritebackQueue%2FWritebackQueue.sv%23_GEN_0..34%2Cio_mem_grant_%2A_ready%3B%20WritebackQueue%2FWritebackQueue.scala%23s_release_resp%3B%20WritebackQueue%2Fdesign__functional-points-writeback-queue.md%23WQ-FP-004%3B%20WritebackQueue%2FDCacheWrapper.scala%23L1741-L1751) | active | [C7](#case-7) | PASS: 1 |
| WQ-SC-MISS-BLOCK-GRANULARITY | WQ-MISS-BLOCK / open | [WritebackQueue/WritebackQueue.sv&#35;io&#95;block&#95;miss&#95;req&#95;0..3; WritebackQueue/WritebackEntry.sv&#35;io&#95;block&#95;addr&#95;valid,io&#95;block&#95;addr&#95;bits; WritebackQueue/WritebackQueue.scala&#35;miss&#95;req&#95;conflict,block&#95;miss&#95;req; WritebackQueue/design&#95;&#95;functional-points-writeback-queue.md&#35;WQ-FP-005; WritebackQueue/DCacheWrapper.scala&#35;L1595-L1609](../../WritebackQueue/WritebackQueue.sv#io_block_miss_req_0..3%3B%20WritebackQueue%2FWritebackEntry.sv%23io_block_addr_valid%2Cio_block_addr_bits%3B%20WritebackQueue%2FWritebackQueue.scala%23miss_req_conflict%2Cblock_miss_req%3B%20WritebackQueue%2Fdesign__functional-points-writeback-queue.md%23WQ-FP-005%3B%20WritebackQueue%2FDCacheWrapper.scala%23L1595-L1609) | deferred / WQ-MISS-BLOCK 粒度冲突 open：文档 WQ-FP-005 写同块 addr&#91;47:6&#93;，RTL 比较完整 48-bit 地址；关闭条件为设计 owner 用独立规格裁决并确认 valid 门控与释放解除，承接方设计 owner；当前不按 RTL 改平文档。 | No matching call-phase candidates recorded | — |
| WQ-SC-MULTIBEAT-ORDER | WQ-MULTIBEAT / inferred | [WritebackQueue/WritebackEntry.sv&#35;remain,remain&#95;clr,busy,io&#95;mem&#95;release&#95;bits&#95;data,data update; WritebackQueue/WritebackQueue.sv&#35;req&#95;data&#95;data; WritebackQueue/design&#95;&#95;functional-points-writeback-queue.md&#35;WQ-FP-002](../../WritebackQueue/WritebackEntry.sv#remain%2Cremain_clr%2Cbusy%2Cio_mem_release_bits_data%2Cdata%20update%3B%20WritebackQueue%2FWritebackQueue.sv%23req_data_data%3B%20WritebackQueue%2Fdesign__functional-points-writeback-queue.md%23WQ-FP-002) | active | [C8](#case-8), [C22](#case-22) | PASS: 2 |
| WQ-SC-MULTIBEAT-STALL | WQ-MULTIBEAT / inferred | [WritebackQueue/WritebackEntry.sv&#35;remain,remain&#95;clr,busy,io&#95;mem&#95;release&#95;bits&#95;data,data update; WritebackQueue/WritebackQueue.sv&#35;req&#95;data&#95;data; WritebackQueue/design&#95;&#95;functional-points-writeback-queue.md&#35;WQ-FP-002](../../WritebackQueue/WritebackEntry.sv#remain%2Cremain_clr%2Cbusy%2Cio_mem_release_bits_data%2Cdata%20update%3B%20WritebackQueue%2FWritebackQueue.sv%23req_data_data%3B%20WritebackQueue%2Fdesign__functional-points-writeback-queue.md%23WQ-FP-002) | active | [C9](#case-9), [C23](#case-23) | PASS: 2 |
| WQ-SC-PERF-EVENTS | WQ-PERF / inferred | [WritebackQueue/WritebackQueue.sv&#35;io&#95;perf&#95;0..4&#95;value,perfValidCount,io&#95;perf&#95;&#42;&#95;value&#95;REG&#42;; WritebackQueue/WritebackQueue.scala&#35;perfEvents,generatePerfEvent](../../WritebackQueue/WritebackQueue.sv#io_perf_0..4_value%2CperfValidCount%2Cio_perf_%2A_value_REG%2A%3B%20WritebackQueue%2FWritebackQueue.scala%23perfEvents%2CgeneratePerfEvent) | deferred / WQ-PERF 独立判据缺失：阈值边界（count==4 不落入任何 bin）、两级寄存延迟与无 reset 初值仅由 RTL 推断；关闭条件为设计 owner 提供独立 perf 事件与复位合同，承接方设计 owner；当前不作为主功能 oracle。 | No matching call-phase candidates recorded | — |
| WQ-SC-REQ-CAPACITY | WQ-REQ-ACCEPT / inferred | [WritebackQueue/WritebackQueue.sv&#35;io&#95;req&#95;ready&#95;0,&#95;block&#95;conflict&#95;T&#95;36,entries&#95;&#42;io&#95;primary&#95;valid; WritebackQueue/WritebackQueue.scala&#35;req.ready,entry&#95;id,primary&#95;ready; WritebackQueue/design&#95;&#95;functional-points-writeback-queue.md&#35;WQ-FP-001; WritebackQueue/DCacheWrapper.scala&#35;L1717](../../WritebackQueue/WritebackQueue.sv#io_req_ready_0%2C_block_conflict_T_36%2Centries_%2Aio_primary_valid%3B%20WritebackQueue%2FWritebackQueue.scala%23req.ready%2Centry_id%2Cprimary_ready%3B%20WritebackQueue%2Fdesign__functional-points-writeback-queue.md%23WQ-FP-001%3B%20WritebackQueue%2FDCacheWrapper.scala%23L1717) | active | [C2](#case-2), [C18](#case-18) | PASS: 2 |
| WQ-SC-REQ-HANDSHAKE | WQ-REQ-ACCEPT / inferred | [WritebackQueue/WritebackQueue.sv&#35;io&#95;req&#95;ready&#95;0,&#95;block&#95;conflict&#95;T&#95;36,entries&#95;&#42;io&#95;primary&#95;valid; WritebackQueue/WritebackQueue.scala&#35;req.ready,entry&#95;id,primary&#95;ready; WritebackQueue/design&#95;&#95;functional-points-writeback-queue.md&#35;WQ-FP-001; WritebackQueue/DCacheWrapper.scala&#35;L1717](../../WritebackQueue/WritebackQueue.sv#io_req_ready_0%2C_block_conflict_T_36%2Centries_%2Aio_primary_valid%3B%20WritebackQueue%2FWritebackQueue.scala%23req.ready%2Centry_id%2Cprimary_ready%3B%20WritebackQueue%2Fdesign__functional-points-writeback-queue.md%23WQ-FP-001%3B%20WritebackQueue%2FDCacheWrapper.scala%23L1717) | active | [C4](#case-4), [C10](#case-10), [C19](#case-19) | PASS: 3 |
| WQ-SC-RESET-INFLIGHT | WQ-RESET-INFLIGHT / open | [pending-owner-confirmation; WritebackQueue/WritebackEntry.sv&#35;reset; WritebackQueue/WritebackQueue.sv&#35;reset](../../pending-owner-confirmation%3B%20WritebackQueue/WritebackEntry.sv#reset%3B%20WritebackQueue%2FWritebackQueue.sv%23reset) | deferred / WQ-RESET-INFLIGHT 取消语义 open：是否允许静默丢弃已接受请求、补发/取消回报及复位生效/释放时序未确认；关闭条件为用户/设计 owner 提供复位取消合同，承接方用户/设计 owner；当前不把 RTL 清空现象当作正确性证明。 | No matching call-phase candidates recorded | — |
| WQ-SC-RESET-RECOVER | WQ-RESET-RECOVER / inferred | [WritebackQueue/WritebackEntry.sv&#35;always posedge clock or posedge reset,initial reset; WritebackQueue/WritebackQueue.sv&#35;always posedge clock or posedge reset; WritebackQueue/WritebackQueue.sv&#35;always posedge clock perf; WritebackQueue/WritebackQueue.scala&#35;RegInit](../../WritebackQueue/WritebackEntry.sv#always%20posedge%20clock%20or%20posedge%20reset%2Cinitial%20reset%3B%20WritebackQueue%2FWritebackQueue.sv%23always%20posedge%20clock%20or%20posedge%20reset%3B%20WritebackQueue%2FWritebackQueue.sv%23always%20posedge%20clock%20perf%3B%20WritebackQueue%2FWritebackQueue.scala%23RegInit) | active | [C11](#case-11), [C24](#case-24) | PASS: 2 |
| WQ-SC-RESP-OPCODE | WQ-RESP-TYPE / inferred | [WritebackQueue/WritebackEntry.sv&#35;io&#95;mem&#95;release&#95;bits&#95;opcode,io&#95;mem&#95;release&#95;bits&#95;param,io&#95;mem&#95;release&#95;bits&#95;source,io&#95;mem&#95;release&#95;bits&#95;address,io&#95;mem&#95;release&#95;bits&#95;corrupt; WritebackQueue/WritebackQueue.sv&#35;io&#95;mem&#95;release&#95;&#42;&#95;bits&#95;&#42;; WritebackQueue/design&#95;&#95;functional-points-writeback-queue.md&#35;WQ-FP-002](../../WritebackQueue/WritebackEntry.sv#io_mem_release_bits_opcode%2Cio_mem_release_bits_param%2Cio_mem_release_bits_source%2Cio_mem_release_bits_address%2Cio_mem_release_bits_corrupt%3B%20WritebackQueue%2FWritebackQueue.sv%23io_mem_release_%2A_bits_%2A%3B%20WritebackQueue%2Fdesign__functional-points-writeback-queue.md%23WQ-FP-002) | active | [C14](#case-14), [C12](#case-12), [C15](#case-15), [C13](#case-13) | PASS: 4 |
| WQ-SC-RESP-PARAM-BOUNDARY | WQ-RESP-TYPE / inferred | [WritebackQueue/WritebackEntry.sv&#35;io&#95;mem&#95;release&#95;bits&#95;opcode,io&#95;mem&#95;release&#95;bits&#95;param,io&#95;mem&#95;release&#95;bits&#95;source,io&#95;mem&#95;release&#95;bits&#95;address,io&#95;mem&#95;release&#95;bits&#95;corrupt; WritebackQueue/WritebackQueue.sv&#35;io&#95;mem&#95;release&#95;&#42;&#95;bits&#95;&#42;; WritebackQueue/design&#95;&#95;functional-points-writeback-queue.md&#35;WQ-FP-002](../../WritebackQueue/WritebackEntry.sv#io_mem_release_bits_opcode%2Cio_mem_release_bits_param%2Cio_mem_release_bits_source%2Cio_mem_release_bits_address%2Cio_mem_release_bits_corrupt%3B%20WritebackQueue%2FWritebackQueue.sv%23io_mem_release_%2A_bits_%2A%3B%20WritebackQueue%2Fdesign__functional-points-writeback-queue.md%23WQ-FP-002) | active | [C16](#case-16), [C25](#case-25) | PASS: 2 |

### Bug / issue records

Failed case count: 0. Current-run issue record count: 0. Independent root-cause count: not established. Each current failure needs its own CASE report.

### Detailed cases

Look up the exact nodeid in [cases.json](../results/20261225T123309Z-848fd0ca/cases.json) for full phase fields, capture text and truncation counts. Scenario tags refer to the planned contracts above. Implementation status, accepted stimulus, actual comparisons and per-UID completion are not established by this run receipt. Captured messages are not parsed into comparisons, completion or effective seed evidence. Waveform links do not prove analysis or continued file availability.

<a id="case-1"></a>

<details><summary>C1 · PASS · tests/test&#95;api&#95;functional.py::test&#95;arb&#95;lock&#95;no&#95;interleave&#95;and&#95;channel&#95;independence</summary>

- selftest: false; roles: api; scenario tags: WQ-SC-ARB-LOCK
- declared_native_seed: 136891; effective native seed: not proved by receipt.
- Native DUT: class: DUTWritebackQueue; source: /home/piyan/XS/workspace/output/task-000010/workspace/ut&#95;project/dut/WritebackQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 853f21791e4f4a74283f4ae9653de79beae8b441523227c0bee73291355c9b76
- Waveform: [results/20261225T123309Z-848fd0ca/waveforms/main/dut-14.fst](../results/20261225T123309Z-848fd0ca/waveforms/main/dut-14.fst); DUT: class: DUTWritebackQueue; source: /home/piyan/XS/workspace/output/task-000010/workspace/ut&#95;project/dut/WritebackQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.057176458882167935 | not recorded |
| call | passed | 0.022257382050156593 | not recorded |
| teardown | passed | 0.056129876989871264 | not recorded |

</details>

<a id="case-2"></a>

<details><summary>C2 · PASS · tests/test&#95;api&#95;functional.py::test&#95;capacity&#95;block&#95;source&#95;boundary&#95;and&#95;reuse</summary>

- selftest: false; roles: api; scenario tags: WQ-SC-REQ-CAPACITY
- declared_native_seed: 136891; effective native seed: not proved by receipt.
- Native DUT: class: DUTWritebackQueue; source: /home/piyan/XS/workspace/output/task-000010/workspace/ut&#95;project/dut/WritebackQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 853f21791e4f4a74283f4ae9653de79beae8b441523227c0bee73291355c9b76
- Waveform: [results/20261225T123309Z-848fd0ca/waveforms/main/dut-2.fst](../results/20261225T123309Z-848fd0ca/waveforms/main/dut-2.fst); DUT: class: DUTWritebackQueue; source: /home/piyan/XS/workspace/output/task-000010/workspace/ut&#95;project/dut/WritebackQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.051062081940472126 | not recorded |
| call | passed | 0.05185423186048865 | not recorded |
| teardown | passed | 0.16264375089667737 | not recorded |

</details>

<a id="case-3"></a>

<details><summary>C3 · PASS · tests/test&#95;api&#95;functional.py::test&#95;channel&#95;select&#95;single&#95;and&#95;concurrent</summary>

- selftest: false; roles: api; scenario tags: WQ-SC-CHANNEL-SELECT
- declared_native_seed: 136891; effective native seed: not proved by receipt.
- Native DUT: class: DUTWritebackQueue; source: /home/piyan/XS/workspace/output/task-000010/workspace/ut&#95;project/dut/WritebackQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 853f21791e4f4a74283f4ae9653de79beae8b441523227c0bee73291355c9b76
- Waveform: [results/20261225T123309Z-848fd0ca/waveforms/main/dut-8.fst](../results/20261225T123309Z-848fd0ca/waveforms/main/dut-8.fst); DUT: class: DUTWritebackQueue; source: /home/piyan/XS/workspace/output/task-000010/workspace/ut&#95;project/dut/WritebackQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.049290993018075824 | not recorded |
| call | passed | 0.01668004901148379 | not recorded |
| teardown | passed | 0.06712392414920032 | not recorded |

</details>

<a id="case-4"></a>

<details><summary>C4 · PASS · tests/test&#95;api&#95;functional.py::test&#95;handshake&#95;and&#95;idle</summary>

- selftest: false; roles: api; scenario tags: WQ-SC-REQ-HANDSHAKE
- declared_native_seed: 136891; effective native seed: not proved by receipt.
- Native DUT: class: DUTWritebackQueue; source: /home/piyan/XS/workspace/output/task-000010/workspace/ut&#95;project/dut/WritebackQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 853f21791e4f4a74283f4ae9653de79beae8b441523227c0bee73291355c9b76
- Waveform: [results/20261225T123309Z-848fd0ca/waveforms/main/dut-0.fst](../results/20261225T123309Z-848fd0ca/waveforms/main/dut-0.fst); DUT: class: DUTWritebackQueue; source: /home/piyan/XS/workspace/output/task-000010/workspace/ut&#95;project/dut/WritebackQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.055204088101163507 | not recorded |
| call | passed | 0.015182611998170614 | not recorded |
| teardown | passed | 0.06781212193891406 | not recorded |

</details>

<a id="case-5"></a>

<details><summary>C5 · PASS · tests/test&#95;api&#95;functional.py::test&#95;lifecycle&#95;ack&#95;and&#95;negative&#95;controls</summary>

- selftest: false; roles: api; scenario tags: WQ-SC-LIFECYCLE-ACK
- declared_native_seed: 136891; effective native seed: not proved by receipt.
- Native DUT: class: DUTWritebackQueue; source: /home/piyan/XS/workspace/output/task-000010/workspace/ut&#95;project/dut/WritebackQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 853f21791e4f4a74283f4ae9653de79beae8b441523227c0bee73291355c9b76
- Waveform: [results/20261225T123309Z-848fd0ca/waveforms/main/dut-9.fst](../results/20261225T123309Z-848fd0ca/waveforms/main/dut-9.fst); DUT: class: DUTWritebackQueue; source: /home/piyan/XS/workspace/output/task-000010/workspace/ut&#95;project/dut/WritebackQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0739162100944668 | not recorded |
| call | passed | 0.02277600602246821 | not recorded |
| teardown | passed | 0.0628583540674299 | not recorded |

</details>

<a id="case-6"></a>

<details><summary>C6 · PASS · tests/test&#95;api&#95;functional.py::test&#95;lifecycle&#95;hold&#95;and&#95;reuse</summary>

- selftest: false; roles: api; scenario tags: WQ-SC-LIFECYCLE-HOLD
- declared_native_seed: 136891; effective native seed: not proved by receipt.
- Native DUT: class: DUTWritebackQueue; source: /home/piyan/XS/workspace/output/task-000010/workspace/ut&#95;project/dut/WritebackQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 853f21791e4f4a74283f4ae9653de79beae8b441523227c0bee73291355c9b76
- Waveform: [results/20261225T123309Z-848fd0ca/waveforms/main/dut-11.fst](../results/20261225T123309Z-848fd0ca/waveforms/main/dut-11.fst); DUT: class: DUTWritebackQueue; source: /home/piyan/XS/workspace/output/task-000010/workspace/ut&#95;project/dut/WritebackQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.05464339395985007 | not recorded |
| call | passed | 0.02066571405157447 | not recorded |
| teardown | passed | 0.053789864061400294 | not recorded |

</details>

<a id="case-7"></a>

<details><summary>C7 · PASS · tests/test&#95;api&#95;functional.py::test&#95;lifecycle&#95;probe&#95;no&#95;ack</summary>

- selftest: false; roles: api; scenario tags: WQ-SC-LIFECYCLE-PROBE
- declared_native_seed: 136891; effective native seed: not proved by receipt.
- Native DUT: class: DUTWritebackQueue; source: /home/piyan/XS/workspace/output/task-000010/workspace/ut&#95;project/dut/WritebackQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 853f21791e4f4a74283f4ae9653de79beae8b441523227c0bee73291355c9b76
- Waveform: [results/20261225T123309Z-848fd0ca/waveforms/main/dut-10.fst](../results/20261225T123309Z-848fd0ca/waveforms/main/dut-10.fst); DUT: class: DUTWritebackQueue; source: /home/piyan/XS/workspace/output/task-000010/workspace/ut&#95;project/dut/WritebackQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.05360506591387093 | not recorded |
| call | passed | 0.01903378777205944 | not recorded |
| teardown | passed | 0.04882233287207782 | not recorded |

</details>

<a id="case-8"></a>

<details><summary>C8 · PASS · tests/test&#95;api&#95;functional.py::test&#95;multibeat&#95;order&#95;and&#95;first&#95;response&#95;phase</summary>

- selftest: false; roles: api; scenario tags: WQ-SC-MULTIBEAT-ORDER
- declared_native_seed: 136891; effective native seed: not proved by receipt.
- Native DUT: class: DUTWritebackQueue; source: /home/piyan/XS/workspace/output/task-000010/workspace/ut&#95;project/dut/WritebackQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 853f21791e4f4a74283f4ae9653de79beae8b441523227c0bee73291355c9b76
- Waveform: [results/20261225T123309Z-848fd0ca/waveforms/main/dut-12.fst](../results/20261225T123309Z-848fd0ca/waveforms/main/dut-12.fst); DUT: class: DUTWritebackQueue; source: /home/piyan/XS/workspace/output/task-000010/workspace/ut&#95;project/dut/WritebackQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03963024099357426 | not recorded |
| call | passed | 0.015502066817134619 | not recorded |
| teardown | passed | 0.057085893116891384 | not recorded |

</details>

<a id="case-9"></a>

<details><summary>C9 · PASS · tests/test&#95;api&#95;functional.py::test&#95;multibeat&#95;stall&#95;backpressure</summary>

- selftest: false; roles: api; scenario tags: WQ-SC-MULTIBEAT-STALL
- declared_native_seed: 136891; effective native seed: not proved by receipt.
- Native DUT: class: DUTWritebackQueue; source: /home/piyan/XS/workspace/output/task-000010/workspace/ut&#95;project/dut/WritebackQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 853f21791e4f4a74283f4ae9653de79beae8b441523227c0bee73291355c9b76
- Waveform: [results/20261225T123309Z-848fd0ca/waveforms/main/dut-13.fst](../results/20261225T123309Z-848fd0ca/waveforms/main/dut-13.fst); DUT: class: DUTWritebackQueue; source: /home/piyan/XS/workspace/output/task-000010/workspace/ut&#95;project/dut/WritebackQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03969108616001904 | not recorded |
| call | passed | 0.036437541944906116 | not recorded |
| teardown | passed | 0.07066104304976761 | not recorded |

</details>

<a id="case-10"></a>

<details><summary>C10 · PASS · tests/test&#95;api&#95;functional.py::test&#95;request&#95;backpressure&#95;hold</summary>

- selftest: false; roles: api; scenario tags: WQ-SC-REQ-HANDSHAKE
- declared_native_seed: 136891; effective native seed: not proved by receipt.
- Native DUT: class: DUTWritebackQueue; source: /home/piyan/XS/workspace/output/task-000010/workspace/ut&#95;project/dut/WritebackQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 853f21791e4f4a74283f4ae9653de79beae8b441523227c0bee73291355c9b76
- Waveform: [results/20261225T123309Z-848fd0ca/waveforms/main/dut-1.fst](../results/20261225T123309Z-848fd0ca/waveforms/main/dut-1.fst); DUT: class: DUTWritebackQueue; source: /home/piyan/XS/workspace/output/task-000010/workspace/ut&#95;project/dut/WritebackQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.05055859801359475 | not recorded |
| call | passed | 0.05492155998945236 | not recorded |
| teardown | passed | 0.06280465214513242 | not recorded |

</details>

<a id="case-11"></a>

<details><summary>C11 · PASS · tests/test&#95;api&#95;functional.py::test&#95;reset&#95;recover&#95;idle&#95;and&#95;after&#95;completion</summary>

- selftest: false; roles: api; scenario tags: WQ-SC-RESET-RECOVER
- declared_native_seed: 136891; effective native seed: not proved by receipt.
- Native DUT: class: DUTWritebackQueue; source: /home/piyan/XS/workspace/output/task-000010/workspace/ut&#95;project/dut/WritebackQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 853f21791e4f4a74283f4ae9653de79beae8b441523227c0bee73291355c9b76
- Waveform: [results/20261225T123309Z-848fd0ca/waveforms/main/dut-15.fst](../results/20261225T123309Z-848fd0ca/waveforms/main/dut-15.fst); DUT: class: DUTWritebackQueue; source: /home/piyan/XS/workspace/output/task-000010/workspace/ut&#95;project/dut/WritebackQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0531532121822238 | not recorded |
| call | passed | 0.022702347952872515 | not recorded |
| teardown | passed | 0.5661961541045457 | not recorded |

</details>

<a id="case-12"></a>

<details><summary>C12 · PASS · tests/test&#95;api&#95;functional.py::test&#95;response&#95;opcode&#91;ProbeAckData&#93;</summary>

- selftest: false; roles: api; scenario tags: WQ-SC-RESP-OPCODE
- declared_native_seed: 136891; effective native seed: not proved by receipt.
- Native DUT: class: DUTWritebackQueue; source: /home/piyan/XS/workspace/output/task-000010/workspace/ut&#95;project/dut/WritebackQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 853f21791e4f4a74283f4ae9653de79beae8b441523227c0bee73291355c9b76
- Waveform: [results/20261225T123309Z-848fd0ca/waveforms/main/dut-4.fst](../results/20261225T123309Z-848fd0ca/waveforms/main/dut-4.fst); DUT: class: DUTWritebackQueue; source: /home/piyan/XS/workspace/output/task-000010/workspace/ut&#95;project/dut/WritebackQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0642979801632464 | not recorded |
| call | passed | 0.019310580799356103 | not recorded |
| teardown | passed | 0.06192369409836829 | not recorded |

</details>

<a id="case-13"></a>

<details><summary>C13 · PASS · tests/test&#95;api&#95;functional.py::test&#95;response&#95;opcode&#91;ProbeAck&#93;</summary>

- selftest: false; roles: api; scenario tags: WQ-SC-RESP-OPCODE
- declared_native_seed: 136891; effective native seed: not proved by receipt.
- Native DUT: class: DUTWritebackQueue; source: /home/piyan/XS/workspace/output/task-000010/workspace/ut&#95;project/dut/WritebackQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 853f21791e4f4a74283f4ae9653de79beae8b441523227c0bee73291355c9b76
- Waveform: [results/20261225T123309Z-848fd0ca/waveforms/main/dut-6.fst](../results/20261225T123309Z-848fd0ca/waveforms/main/dut-6.fst); DUT: class: DUTWritebackQueue; source: /home/piyan/XS/workspace/output/task-000010/workspace/ut&#95;project/dut/WritebackQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.04695003409869969 | not recorded |
| call | passed | 0.011359411990270019 | not recorded |
| teardown | passed | 0.05302856513299048 | not recorded |

</details>

<a id="case-14"></a>

<details><summary>C14 · PASS · tests/test&#95;api&#95;functional.py::test&#95;response&#95;opcode&#91;ReleaseData&#93;</summary>

- selftest: false; roles: api; scenario tags: WQ-SC-RESP-OPCODE
- declared_native_seed: 136891; effective native seed: not proved by receipt.
- Native DUT: class: DUTWritebackQueue; source: /home/piyan/XS/workspace/output/task-000010/workspace/ut&#95;project/dut/WritebackQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 853f21791e4f4a74283f4ae9653de79beae8b441523227c0bee73291355c9b76
- Waveform: [results/20261225T123309Z-848fd0ca/waveforms/main/dut-3.fst](../results/20261225T123309Z-848fd0ca/waveforms/main/dut-3.fst); DUT: class: DUTWritebackQueue; source: /home/piyan/XS/workspace/output/task-000010/workspace/ut&#95;project/dut/WritebackQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.05512510007247329 | not recorded |
| call | passed | 0.021169680170714855 | not recorded |
| teardown | passed | 0.053307330003008246 | not recorded |

</details>

<a id="case-15"></a>

<details><summary>C15 · PASS · tests/test&#95;api&#95;functional.py::test&#95;response&#95;opcode&#91;Release&#93;</summary>

- selftest: false; roles: api; scenario tags: WQ-SC-RESP-OPCODE
- declared_native_seed: 136891; effective native seed: not proved by receipt.
- Native DUT: class: DUTWritebackQueue; source: /home/piyan/XS/workspace/output/task-000010/workspace/ut&#95;project/dut/WritebackQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 853f21791e4f4a74283f4ae9653de79beae8b441523227c0bee73291355c9b76
- Waveform: [results/20261225T123309Z-848fd0ca/waveforms/main/dut-5.fst](../results/20261225T123309Z-848fd0ca/waveforms/main/dut-5.fst); DUT: class: DUTWritebackQueue; source: /home/piyan/XS/workspace/output/task-000010/workspace/ut&#95;project/dut/WritebackQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.05288016819395125 | not recorded |
| call | passed | 0.014045405201613903 | not recorded |
| teardown | passed | 0.059034303994849324 | not recorded |

</details>

<a id="case-16"></a>

<details><summary>C16 · PASS · tests/test&#95;api&#95;functional.py::test&#95;response&#95;param&#95;and&#95;address&#95;boundaries</summary>

- selftest: false; roles: api; scenario tags: WQ-SC-RESP-PARAM-BOUNDARY
- declared_native_seed: 136891; effective native seed: not proved by receipt.
- Native DUT: class: DUTWritebackQueue; source: /home/piyan/XS/workspace/output/task-000010/workspace/ut&#95;project/dut/WritebackQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 853f21791e4f4a74283f4ae9653de79beae8b441523227c0bee73291355c9b76
- Waveform: [results/20261225T123309Z-848fd0ca/waveforms/main/dut-7.fst](../results/20261225T123309Z-848fd0ca/waveforms/main/dut-7.fst); DUT: class: DUTWritebackQueue; source: /home/piyan/XS/workspace/output/task-000010/workspace/ut&#95;project/dut/WritebackQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.04063714691437781 | not recorded |
| call | passed | 0.03406608896329999 | not recorded |
| teardown | passed | 0.05217204103246331 | not recorded |

</details>

<a id="case-17"></a>

<details><summary>C17 · PASS · tests/test&#95;api&#95;random.py::test&#95;random&#95;arb&#95;lock&#95;and&#95;channel&#95;independence</summary>

- selftest: false; roles: random; scenario tags: WQ-SC-ARB-LOCK
- declared_native_seed: 136891; effective native seed: not proved by receipt.
- Native DUT: class: DUTWritebackQueue; source: /home/piyan/XS/workspace/output/task-000010/workspace/ut&#95;project/dut/WritebackQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 853f21791e4f4a74283f4ae9653de79beae8b441523227c0bee73291355c9b76
- Waveform: [results/20261225T123309Z-848fd0ca/waveforms/main/dut-23.fst](../results/20261225T123309Z-848fd0ca/waveforms/main/dut-23.fst); DUT: class: DUTWritebackQueue; source: /home/piyan/XS/workspace/output/task-000010/workspace/ut&#95;project/dut/WritebackQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.043147925985977054 | not recorded |
| call | passed | 0.026876550167798996 | not recorded |
| teardown | passed | 0.04852449405007064 | not recorded |

</details>

<a id="case-18"></a>

<details><summary>C18 · PASS · tests/test&#95;api&#95;random.py::test&#95;random&#95;capacity&#95;fill&#95;block&#95;and&#95;reuse</summary>

- selftest: false; roles: random; scenario tags: WQ-SC-REQ-CAPACITY
- declared_native_seed: 136891; effective native seed: not proved by receipt.
- Native DUT: class: DUTWritebackQueue; source: /home/piyan/XS/workspace/output/task-000010/workspace/ut&#95;project/dut/WritebackQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 853f21791e4f4a74283f4ae9653de79beae8b441523227c0bee73291355c9b76
- Waveform: [results/20261225T123309Z-848fd0ca/waveforms/main/dut-17.fst](../results/20261225T123309Z-848fd0ca/waveforms/main/dut-17.fst); DUT: class: DUTWritebackQueue; source: /home/piyan/XS/workspace/output/task-000010/workspace/ut&#95;project/dut/WritebackQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.04311526706442237 | not recorded |
| call | passed | 0.10752940201200545 | not recorded |
| teardown | passed | 0.05006593908183277 | not recorded |

</details>

<a id="case-19"></a>

<details><summary>C19 · PASS · tests/test&#95;api&#95;random.py::test&#95;random&#95;handshake&#95;stream</summary>

- selftest: false; roles: random; scenario tags: WQ-SC-REQ-HANDSHAKE
- declared_native_seed: 136891; effective native seed: not proved by receipt.
- Native DUT: class: DUTWritebackQueue; source: /home/piyan/XS/workspace/output/task-000010/workspace/ut&#95;project/dut/WritebackQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 853f21791e4f4a74283f4ae9653de79beae8b441523227c0bee73291355c9b76
- Waveform: [results/20261225T123309Z-848fd0ca/waveforms/main/dut-16.fst](../results/20261225T123309Z-848fd0ca/waveforms/main/dut-16.fst); DUT: class: DUTWritebackQueue; source: /home/piyan/XS/workspace/output/task-000010/workspace/ut&#95;project/dut/WritebackQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0662606570404023 | not recorded |
| call | passed | 0.04205181100405753 | not recorded |
| teardown | passed | 0.056526453932747245 | not recorded |

</details>

<a id="case-20"></a>

<details><summary>C20 · PASS · tests/test&#95;api&#95;random.py::test&#95;random&#95;lifecycle&#95;ack&#95;and&#95;negative&#95;controls</summary>

- selftest: false; roles: random; scenario tags: WQ-SC-LIFECYCLE-ACK
- declared_native_seed: 136891; effective native seed: not proved by receipt.
- Native DUT: class: DUTWritebackQueue; source: /home/piyan/XS/workspace/output/task-000010/workspace/ut&#95;project/dut/WritebackQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 853f21791e4f4a74283f4ae9653de79beae8b441523227c0bee73291355c9b76
- Waveform: [results/20261225T123309Z-848fd0ca/waveforms/main/dut-19.fst](../results/20261225T123309Z-848fd0ca/waveforms/main/dut-19.fst); DUT: class: DUTWritebackQueue; source: /home/piyan/XS/workspace/output/task-000010/workspace/ut&#95;project/dut/WritebackQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.042380759958177805 | not recorded |
| call | passed | 0.020893855020403862 | not recorded |
| teardown | passed | 0.04847461613826454 | not recorded |

</details>

<a id="case-21"></a>

<details><summary>C21 · PASS · tests/test&#95;api&#95;random.py::test&#95;random&#95;lifecycle&#95;hold&#95;and&#95;reuse</summary>

- selftest: false; roles: random; scenario tags: WQ-SC-LIFECYCLE-HOLD
- declared_native_seed: 136891; effective native seed: not proved by receipt.
- Native DUT: class: DUTWritebackQueue; source: /home/piyan/XS/workspace/output/task-000010/workspace/ut&#95;project/dut/WritebackQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 853f21791e4f4a74283f4ae9653de79beae8b441523227c0bee73291355c9b76
- Waveform: [results/20261225T123309Z-848fd0ca/waveforms/main/dut-20.fst](../results/20261225T123309Z-848fd0ca/waveforms/main/dut-20.fst); DUT: class: DUTWritebackQueue; source: /home/piyan/XS/workspace/output/task-000010/workspace/ut&#95;project/dut/WritebackQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.042864985996857285 | not recorded |
| call | passed | 0.02595443814061582 | not recorded |
| teardown | passed | 0.04914469690993428 | not recorded |

</details>

<a id="case-22"></a>

<details><summary>C22 · PASS · tests/test&#95;api&#95;random.py::test&#95;random&#95;multibeat&#95;order&#95;and&#95;data</summary>

- selftest: false; roles: random; scenario tags: WQ-SC-MULTIBEAT-ORDER
- declared_native_seed: 136891; effective native seed: not proved by receipt.
- Native DUT: class: DUTWritebackQueue; source: /home/piyan/XS/workspace/output/task-000010/workspace/ut&#95;project/dut/WritebackQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 853f21791e4f4a74283f4ae9653de79beae8b441523227c0bee73291355c9b76
- Waveform: [results/20261225T123309Z-848fd0ca/waveforms/main/dut-21.fst](../results/20261225T123309Z-848fd0ca/waveforms/main/dut-21.fst); DUT: class: DUTWritebackQueue; source: /home/piyan/XS/workspace/output/task-000010/workspace/ut&#95;project/dut/WritebackQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.04364129388704896 | not recorded |
| call | passed | 0.02853086800314486 | not recorded |
| teardown | passed | 0.05287341121584177 | not recorded |

</details>

<a id="case-23"></a>

<details><summary>C23 · PASS · tests/test&#95;api&#95;random.py::test&#95;random&#95;multibeat&#95;stall&#95;patterns</summary>

- selftest: false; roles: random; scenario tags: WQ-SC-MULTIBEAT-STALL
- declared_native_seed: 136891; effective native seed: not proved by receipt.
- Native DUT: class: DUTWritebackQueue; source: /home/piyan/XS/workspace/output/task-000010/workspace/ut&#95;project/dut/WritebackQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 853f21791e4f4a74283f4ae9653de79beae8b441523227c0bee73291355c9b76
- Waveform: [results/20261225T123309Z-848fd0ca/waveforms/main/dut-22.fst](../results/20261225T123309Z-848fd0ca/waveforms/main/dut-22.fst); DUT: class: DUTWritebackQueue; source: /home/piyan/XS/workspace/output/task-000010/workspace/ut&#95;project/dut/WritebackQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.042937332997098565 | not recorded |
| call | passed | 0.022217310033738613 | not recorded |
| teardown | passed | 0.04860097705386579 | not recorded |

</details>

<a id="case-24"></a>

<details><summary>C24 · PASS · tests/test&#95;api&#95;random.py::test&#95;random&#95;reset&#95;recover&#95;sequence</summary>

- selftest: false; roles: random; scenario tags: WQ-SC-RESET-RECOVER
- declared_native_seed: 136891; effective native seed: not proved by receipt.
- Native DUT: class: DUTWritebackQueue; source: /home/piyan/XS/workspace/output/task-000010/workspace/ut&#95;project/dut/WritebackQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 853f21791e4f4a74283f4ae9653de79beae8b441523227c0bee73291355c9b76
- Waveform: [results/20261225T123309Z-848fd0ca/waveforms/main/dut-24.fst](../results/20261225T123309Z-848fd0ca/waveforms/main/dut-24.fst); DUT: class: DUTWritebackQueue; source: /home/piyan/XS/workspace/output/task-000010/workspace/ut&#95;project/dut/WritebackQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.044218030059710145 | not recorded |
| call | passed | 0.05579050909727812 | not recorded |
| teardown | passed | 0.04940007487311959 | not recorded |

</details>

<a id="case-25"></a>

<details><summary>C25 · PASS · tests/test&#95;api&#95;random.py::test&#95;random&#95;response&#95;field&#95;boundaries</summary>

- selftest: false; roles: random; scenario tags: WQ-SC-RESP-PARAM-BOUNDARY
- declared_native_seed: 136891; effective native seed: not proved by receipt.
- Native DUT: class: DUTWritebackQueue; source: /home/piyan/XS/workspace/output/task-000010/workspace/ut&#95;project/dut/WritebackQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 853f21791e4f4a74283f4ae9653de79beae8b441523227c0bee73291355c9b76
- Waveform: [results/20261225T123309Z-848fd0ca/waveforms/main/dut-18.fst](../results/20261225T123309Z-848fd0ca/waveforms/main/dut-18.fst); DUT: class: DUTWritebackQueue; source: /home/piyan/XS/workspace/output/task-000010/workspace/ut&#95;project/dut/WritebackQueue/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.04310375917702913 | not recorded |
| call | passed | 0.04286311799660325 | not recorded |
| teardown | passed | 0.051090684020891786 | not recorded |

</details>

<a id="case-26"></a>

<details><summary>C26 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;bundle&#95;contract&#95;rejects&#95;missing&#95;extra&#95;width&#95;direction&#95;duplicate</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00010615005157887936 | not recorded |
| call | passed | 0.001560102915391326 | not recorded |
| teardown | passed | 0.00010157190263271332 | not recorded |

</details>

<a id="case-27"></a>

<details><summary>C27 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;bundle&#95;ownership&#95;rejects&#95;claim&#95;conflict&#95;and&#95;duplicate&#95;drive</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00010381406173110008 | not recorded |
| call | passed | 0.0007668419275432825 | not recorded |
| teardown | passed | 0.0004708890337496996 | not recorded |

</details>

<a id="case-28"></a>

<details><summary>C28 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;legal&#95;synthetic&#95;control</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00025342614389956 | not recorded |
| call | passed | 0.0004720569122582674 | not recorded |
| teardown | passed | 0.00011818017810583115 | not recorded |

</details>

<a id="case-29"></a>

<details><summary>C29 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;rejects&#95;accepted&#95;not&#95;completed&#95;at&#95;finish</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 9.98231116682291e-05 | not recorded |
| call | passed | 0.0002561449073255062 | not recorded |
| teardown | passed | 0.00010283500887453556 | not recorded |

</details>

<a id="case-30"></a>

<details><summary>C30 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;rejects&#95;dropped&#95;response&#95;at&#95;finish</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00010010693222284317 | not recorded |
| call | passed | 0.00021398300305008888 | not recorded |
| teardown | passed | 0.00010800990276038647 | not recorded |

</details>

<a id="case-31"></a>

<details><summary>C31 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;rejects&#95;duplicate&#95;response&#95;at&#95;release&#95;fire</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00010196608491241932 | not recorded |
| call | passed | 0.0003377229440957308 | not recorded |
| teardown | passed | 0.00010189320892095566 | not recorded |

</details>

<a id="case-32"></a>

<details><summary>C32 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;rejects&#95;early&#95;or&#95;wrong&#95;grant&#95;ready</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 9.844801388680935e-05 | not recorded |
| call | passed | 0.0003502247855067253 | not recorded |
| teardown | passed | 9.738793596625328e-05 | not recorded |

</details>

<a id="case-33"></a>

<details><summary>C33 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;rejects&#95;wrong&#95;channel&#95;at&#95;release&#95;fire</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00010230601765215397 | not recorded |
| call | passed | 0.00022645294666290283 | not recorded |
| teardown | passed | 9.834207594394684e-05 | not recorded |

</details>

<a id="case-34"></a>

<details><summary>C34 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;rejects&#95;wrong&#95;field&#95;at&#95;release&#95;fire</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00010781711898744106 | not recorded |
| call | passed | 0.0004958249628543854 | not recorded |
| teardown | passed | 0.00010376912541687489 | not recorded |

</details>

<a id="case-35"></a>

<details><summary>C35 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;rejects&#95;wrong&#95;identity&#95;at&#95;release&#95;fire</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00011305301450192928 | not recorded |
| call | passed | 0.00024180696345865726 | not recorded |
| teardown | passed | 0.00010643480345606804 | not recorded |

</details>

<a id="case-36"></a>

<details><summary>C36 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;rejects&#95;zero&#95;acceptance&#95;at&#95;finish</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 9.995303116738796e-05 | not recorded |
| call | passed | 0.0001542367972433567 | not recorded |
| teardown | passed | 9.453482925891876e-05 | not recorded |

</details>

<a id="case-37"></a>

<details><summary>C37 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;real&#95;legal&#95;controls</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 136891; effective native seed: not proved by receipt.
- Native DUT: class: DUTWritebackQueue; source: /home/piyan/XS/workspace/output/task-000010/workspace/ut&#95;project/dut/WritebackQueue/&#95;&#95;init&#95;&#95;.py; matching build IDs: 853f21791e4f4a74283f4ae9653de79beae8b441523227c0bee73291355c9b76

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.04084639996290207 | not recorded |
| call | passed | 0.01731956982985139 | not recorded |
| teardown | passed | 0.04410228808410466 | not recorded |

</details>

<a id="case-38"></a>

<details><summary>C38 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;minimal&#95;legal&#95;transactions&#95;have&#95;independent&#95;expected</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 9.970902465283871e-05 | not recorded |
| call | passed | 0.00014215800911188126 | not recorded |
| teardown | passed | 0.00010135211050510406 | not recorded |

</details>

<a id="case-39"></a>

<details><summary>C39 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;payload&#95;validation&#95;rejects&#95;missing&#95;and&#95;extra&#95;fields</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0002008590381592512 | not recorded |
| call | passed | 0.00026203994639217854 | not recorded |
| teardown | passed | 0.00018864287994801998 | not recorded |

</details>

### Run provenance and original artifacts

- Recorded runtime: python: /home/piyan/.venvs/ucagent/bin/python; toffee&#95;module: /home/piyan/.venvs/ucagent/lib/python3.12/site-packages/toffee/&#95;&#95;init&#95;&#95;.py; toffee&#95;version: 2.4.1; xcomm&#95;version: 2.1.0
- Recorded selection: keyword: ; markers: ; targets: tests
- Recorded exit code: 0 (not a hardware verdict)
- Source-map identity: files: 45; sha256: fa700179dda27bcf2167c106bafddd942e2a7067754ec97908663a19f2b30046
- Receipt signature: 1eef35e2b1f0cb3a752c922cb5e113dc4088c15d441f07a57df1795091e1b973

The receipt and manifest retain source hashes and build identities. Equal requested or declared seeds do not establish identical native stimulus across versions.

- [results/20261225T123309Z-848fd0ca/cases.json](../results/20261225T123309Z-848fd0ca/cases.json)
- [results/20261225T123309Z-848fd0ca/junit.xml](../results/20261225T123309Z-848fd0ca/junit.xml)
- [results/20261225T123309Z-848fd0ca/manifest.json](../results/20261225T123309Z-848fd0ca/manifest.json)
- [results/20261225T123309Z-848fd0ca/receipt.json](../results/20261225T123309Z-848fd0ca/receipt.json)
- [results/20261225T123309Z-848fd0ca/stderr.log](../results/20261225T123309Z-848fd0ca/stderr.log)
- [results/20261225T123309Z-848fd0ca/stdout.log](../results/20261225T123309Z-848fd0ca/stdout.log)

<!-- toffee-ut-summary:end -->
