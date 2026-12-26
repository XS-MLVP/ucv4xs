
# Verification report

## 人工说明：交付范围、结论与残余

### 可交付内容与结论

本次只对单 DUT `BitMapFreeList_2` 做 Toffee UT 验证：受验源码为 `BitMapFreeList_2/BitMapFreeList_2.sv`（36 槽配置，仅有 clock/reset/io_freeBitmap/io_allocateCount/io_allocateSlot_0..2 端口）；不包含 LoadQueueReplay 父块、其他 FreeList 变体或 120 槽配置。

当前有效证据是签名全量 [results/20261225T164501Z-47ed8c38](../results/20261225T164501Z-47ed8c38)（`full_selection=true`，请求/声明原生 seed 285987，build `0390144c2c408faa3ac0f124ea388f7a4d9dc1c6a45578550044e788c54e0198`，receipt signature `b2c310c93d4a2ad022c55c1818d4cbe8841ee37ba0e6bd41396a30fc215c7615`）。实际核对该轮 cases.json、manifest.json 与 receipt.json：40 个 pytest 节点为 PASS（26 个非 selftest 功能候选 + 14 个 selftest 自检），0 FAIL、0 ERROR、0 UNCERTAIN；25 个带场景标签节点（16 定向 + 9 随机，随机节点 declared_native_seed=285987）。所有节点经 env 事务 API 驱动真实 DUTBitMapFreeList_2，按独立模型/checker 逐拍比较并完成 outstanding=0 结算；本次无真实失败节点，因此 `docs/bugs/open/` 未建立任何 CASE 目录，也没有缺陷报告。

功能覆盖：当前全量 5 个正式覆盖组 cg_reset、cg_alloc、cg_capacity、cg_window、cg_wrap 均 coverage=100%、covered=true、has_illegal=false、illegal_hits=[]，顶层 coverage=100%，manifest functional_groups=5，无未完整采集。功能覆盖达标只说明本任务声明的功能覆盖点被采样命中，不等于所有行为或硬件通过。

原生覆盖：本任务要求采集 line（line_coverage_required=true）。当前全量已采集 line 192/194（98.97%）、branch 15/16（93.75%）、toggle 703/703（100%）；原始阈值 99%/99%/90% 均 met，经逐项源审阅后有效覆盖率 100%。复核状态 complete，gap_points=0。3 个 justified 零点为：`BitMapFreeList_2_top.sv` 第 35、36 行（生成包装的 DPI-C finish/$finish，运行器不调用，不属 DUT 设计逻辑），以及 `BitMapFreeList_2.sv` 第 1008 行（受 ifdef 保护的 initial 块 else 分支，当前协议起点复位故不适用）；依据见 [阶段证据复核](reviews/BitMapFreeList_2-stage-evidence.md) 的 line_coverage 条目。未发现必验原生覆盖 gap。

静态候选：静态复核无 `rtl` 分类。`S-PARAM-IF-1` 保持 unconfirmed；`S-OBS-ASSERT-1`、`S-WRAP-1`、`S-RESET-1` 为 ruled-out；`S-REFILL-TIMING-1`、`S-LEGAL-DOMAIN-1`、`S-LQR-IF-1`、`S-FREEBITMAP-SYNC-1` 为 out-of-domain。详见 [静态候选复核](reviews/BitMapFreeList_2-static-review.md)。

### 未确认范围与残余（未关闭）

- 交付状态为 INCOMPLETE（report delivery with limitations），不是硬件 PASS。输入盘点为 derive 且 documents={}，无启动时登记的独立文档，因此全部 11 条要求无 confirmed：FL-RESET、FL-ALLOC、FL-IDLE、FL-CAPACITY、FL-PREFETCH、FL-OVERLAP、FL-WRAP 为 inferred；FL-RETURN、FL-CONGESTION、FL-ORDER、FL-PARAM-IF 为 open。候选行为模型与 RTL/FreeList.scala 同源推断，不能独立证明正确性。
- 场景缺口保持：S-CAP-RECOVER、S-CAP-OBS-GAP、S-RETURN、S-CONGESTION、S-ORDER、S-PARAM-IF-CONFLICT 为 deferred（gaps/open）；S-PARAM-IF-ALT、S-IFACE-HANDSHAKE-NA、S-SPARSE-LANE-OOD、S-OVERCONFIRM-OOD 为 out-of-domain/na。上述场景没有动态通过证据。
- 观察与接口缺口保持：实际 SV 无 canAllocate/empty/validCount 端口（OBS-CANALLOC/OBS-EMPTY/OBS-VALIDCOUNT），无法直接观测容量/池空/有效位；SV 无 assert/printf，源码 6 条 XSError 未保留（OBS-ASSERT）；不能把现有端口裁剪当作已测要求。
- 版本/配置冲突保持 open：文档基线字符串不一致；文档称 120 槽与 empty 输出、FreeList.scala 声明 canAllocate[3]、实际 SV 为 36 槽且无这些端口，且 LoadQueueReplay.scala:428 仍引用 canAllocate（FL-PARAM-IF）。未验证 120 槽配置、父层集成或稀疏 lane 映射；无复位上电初态 X 行为未作为合法场景驱动。
- 本次运行未产生失败节点或未分类失败；但上述未确认要求、deferred/gap/out-of-domain 项与观察缺口仍保留在机器汇总的 Unconfirmed requirements、Scope exclusions 与静态候选中，不因生成摘要或工作流推进转为通过。

### 设施状态与下一步

本轮未发现验证设施错误（driver/monitor/checker/model/覆盖采样均正常；40 节点 setup/call/teardown 全 passed，波形采集正常）。下一步：请操作者/设计负责人确认受验版本与独立规格（36 vs 120 槽、canAllocate/empty/validCount 是否存在、归还时序 FL-RETURN 与回收顺序 FL-ORDER、复位边界），并在登记匹配独立规格后重启或更新依据；随后按已确认合同补充对应端口/场景验证并关闭 deferred/open 项。若 RTL、构建输入、测试或覆盖定义变化，按既有配方重建、重跑当前全量并复核受影响审阅与交付摘要。

<!-- toffee-ut-summary:start -->

## ToffeeUT result

**Delivery status: INCOMPLETE**

- Run: [results/20261225T164501Z-47ed8c38](../results/20261225T164501Z-47ed8c38)
- Full selection: true; requested seed: 285987
- Full machine evidence: [delivery-summary.json](delivery-summary.json)

Counts are exact pytest nodeids. Non-selftest means functional-candidate selection, not proof of implementation or checking. Exit code 0 and coverage hits are not hardware PASS.

| Case population | Total | Raw outcomes |
|---|---:|---|
| all | 40 | PASS: 40 |
| functional | 26 | PASS: 26 |
| selftest | 14 | PASS: 14 |

### Scope and evidence gaps

- Unconfirmed requirements: FL-RESET, FL-ALLOC, FL-IDLE, FL-CAPACITY, FL-PREFETCH, FL-OVERLAP, FL-WRAP, FL-RETURN, FL-CONGESTION, FL-ORDER, FL-PARAM-IF
- Scope exclusions: S-CAP-RECOVER, S-CAP-OBS-GAP, S-RETURN, S-CONGESTION, S-ORDER, S-PARAM-IF-CONFLICT, S-PARAM-IF-ALT, S-IFACE-HANDSHAKE-NA, S-SPARSE-LANE-OOD, S-OVERCONFIRM-OOD, static:S-PARAM-IF-1, static:S-REFILL-TIMING-1, static:S-LEGAL-DOMAIN-1, static:S-LQR-IF-1, static:S-FREEBITMAP-SYNC-1
- Static candidates: id: S-PARAM-IF-1; source: BitMapFreeList&#95;2/BitMapFreeList&#95;2.sv; status: unconfirmed, id: S-OBS-ASSERT-1; source: BitMapFreeList&#95;2/FreeList.scala; status: ruled-out, id: S-WRAP-1; source: BitMapFreeList&#95;2/BitMapFreeList&#95;2.sv; status: ruled-out, id: S-REFILL-TIMING-1; source: BitMapFreeList&#95;2/BitMapFreeList&#95;2.sv; status: out-of-domain, id: S-LEGAL-DOMAIN-1; source: BitMapFreeList&#95;2/BitMapFreeList&#95;2.sv; status: out-of-domain, id: S-RESET-1; source: BitMapFreeList&#95;2/BitMapFreeList&#95;2.sv; status: ruled-out, id: S-LQR-IF-1; source: BitMapFreeList&#95;2/LoadQueueReplay.scala; status: out-of-domain, id: S-FREEBITMAP-SYNC-1; source: BitMapFreeList&#95;2/BitMapFreeList&#95;2.sv; status: out-of-domain

Functional coverage target met: true. Native coverage required: true; review state: complete.

| Native metric | Collection | Hit / found | Zero points | Raw | Effective | Justified | Optional gaps | Target |
|---|---|---:|---:|---:|---:|---:|---:|---|
| line | collected | 192 / 194 | 2 | 98.97% | 100.00% | 2 | 0 | 99% (met) |
| branch | collected | 15 / 16 | 1 | 93.75% | 100.00% | 1 | 0 | 99% (met) |
| toggle | collected | 703 / 703 | 0 | 100.00% | 100.00% | 0 | 0 | 90% (met) |

Coverage artifacts: [/home/piyan/XS/workspace/output/task-000024/workspace/ut&#95;project/results/20261225T164501Z-47ed8c38/functional-coverage.json](../results/20261225T164501Z-47ed8c38/functional-coverage.json); [/home/piyan/XS/workspace/output/task-000024/workspace/ut&#95;project/results/20261225T164501Z-47ed8c38/coverage.html](../results/20261225T164501Z-47ed8c38/coverage.html); [/home/piyan/XS/workspace/output/task-000024/workspace/ut&#95;project/results/20261225T164501Z-47ed8c38/native/0390144c2c408faa3ac0f124ea388f7a4d9dc1c6a45578550044e788c54e0198/coverage.dat](../results/20261225T164501Z-47ed8c38/native/0390144c2c408faa3ac0f124ea388f7a4d9dc1c6a45578550044e788c54e0198/coverage.dat)

### Scenario-to-case traceability

Each row is a planned contract. Matches are non-selftest cases with a tagged, passed/failed call phase, not proof of native execution or field checking. Raw outcomes are not requirement verdicts; rows can share nodeids.

Maintained contracts: [design](spec/design/BitMapFreeList_2.md); [verification](spec/verification/BitMapFreeList_2.md); [manual reviews](reviews).

| Scenario | Requirement / basis | Source | Scope / reason | Call-phase cases | Raw outcomes |
|---|---|---|---|---|---|
| S-ALLOC-FULL | FL-ALLOC / inferred | [BitMapFreeList&#95;2/design&#95;&#95;freelist.md&#35;微架构行为；BitMapFreeList&#95;2/LoadQueueReplay.scala&#35;L413-L420](../../BitMapFreeList_2/design__freelist.md#%E5%BE%AE%E6%9E%B6%E6%9E%84%E8%A1%8C%E4%B8%BA%EF%BC%9BBitMapFreeList_2%2FLoadQueueReplay.scala%23L413-L420) | active | [C6](#case-6), [C31](#case-31) | PASS: 2 |
| S-ALLOC-PARTIAL | FL-ALLOC / inferred | [BitMapFreeList&#95;2/design&#95;&#95;freelist.md&#35;微架构行为；BitMapFreeList&#95;2/LoadQueueReplay.scala&#35;L413-L420](../../BitMapFreeList_2/design__freelist.md#%E5%BE%AE%E6%9E%B6%E6%9E%84%E8%A1%8C%E4%B8%BA%EF%BC%9BBitMapFreeList_2%2FLoadQueueReplay.scala%23L413-L420) | active | [C7](#case-7), [C32](#case-32) | PASS: 2 |
| S-ALLOC-SINGLE | FL-ALLOC / inferred | [BitMapFreeList&#95;2/design&#95;&#95;freelist.md&#35;微架构行为；BitMapFreeList&#95;2/LoadQueueReplay.scala&#35;L413-L420](../../BitMapFreeList_2/design__freelist.md#%E5%BE%AE%E6%9E%B6%E6%9E%84%E8%A1%8C%E4%B8%BA%EF%BC%9BBitMapFreeList_2%2FLoadQueueReplay.scala%23L413-L420) | active | [C8](#case-8), [C5](#case-5), [C33](#case-33) | PASS: 3 |
| S-CAP-DEPLETE | FL-CAPACITY / inferred | [BitMapFreeList&#95;2/design&#95;&#95;freelist.md&#35;人类可读功能点；BitMapFreeList&#95;2/design&#95;&#95;freelist.md&#35;微架构行为；BitMapFreeList&#95;2/BitMapFreeList&#95;2.sv&#35;L46-L54](../../BitMapFreeList_2/design__freelist.md#%E4%BA%BA%E7%B1%BB%E5%8F%AF%E8%AF%BB%E5%8A%9F%E8%83%BD%E7%82%B9%EF%BC%9BBitMapFreeList_2%2Fdesign__freelist.md%23%E5%BE%AE%E6%9E%B6%E6%9E%84%E8%A1%8C%E4%B8%BA%EF%BC%9BBitMapFreeList_2%2FBitMapFreeList_2.sv%23L46-L54) | active | [C9](#case-9) | PASS: 1 |
| S-CAP-LIMIT | FL-CAPACITY / inferred | [BitMapFreeList&#95;2/design&#95;&#95;freelist.md&#35;人类可读功能点；BitMapFreeList&#95;2/design&#95;&#95;freelist.md&#35;微架构行为；BitMapFreeList&#95;2/BitMapFreeList&#95;2.sv&#35;L46-L54](../../BitMapFreeList_2/design__freelist.md#%E4%BA%BA%E7%B1%BB%E5%8F%AF%E8%AF%BB%E5%8A%9F%E8%83%BD%E7%82%B9%EF%BC%9BBitMapFreeList_2%2Fdesign__freelist.md%23%E5%BE%AE%E6%9E%B6%E6%9E%84%E8%A1%8C%E4%B8%BA%EF%BC%9BBitMapFreeList_2%2FBitMapFreeList_2.sv%23L46-L54) | active | [C10](#case-10) | PASS: 1 |
| S-CAP-OBS-GAP | FL-CAPACITY / inferred | [BitMapFreeList&#95;2/design&#95;&#95;freelist.md&#35;人类可读功能点；BitMapFreeList&#95;2/design&#95;&#95;freelist.md&#35;微架构行为；BitMapFreeList&#95;2/BitMapFreeList&#95;2.sv&#35;L46-L54](../../BitMapFreeList_2/design__freelist.md#%E4%BA%BA%E7%B1%BB%E5%8F%AF%E8%AF%BB%E5%8A%9F%E8%83%BD%E7%82%B9%EF%BC%9BBitMapFreeList_2%2Fdesign__freelist.md%23%E5%BE%AE%E6%9E%B6%E6%9E%84%E8%A1%8C%E4%B8%BA%EF%BC%9BBitMapFreeList_2%2FBitMapFreeList_2.sv%23L46-L54) | deferred / 实际 SV 无 canAllocate/empty/validCount 导出（OBS-CANALLOC/OBS-EMPTY/OBS-VALIDCOUNT），容量只能由独立模型 windowCount 与合法域间接约束；不得按现有端口改小要求。 | No matching call-phase candidates recorded | — |
| S-CAP-RECOVER | FL-CAPACITY / inferred | [BitMapFreeList&#95;2/design&#95;&#95;freelist.md&#35;人类可读功能点；BitMapFreeList&#95;2/design&#95;&#95;freelist.md&#35;微架构行为；BitMapFreeList&#95;2/BitMapFreeList&#95;2.sv&#35;L46-L54](../../BitMapFreeList_2/design__freelist.md#%E4%BA%BA%E7%B1%BB%E5%8F%AF%E8%AF%BB%E5%8A%9F%E8%83%BD%E7%82%B9%EF%BC%9BBitMapFreeList_2%2Fdesign__freelist.md%23%E5%BE%AE%E6%9E%B6%E6%9E%84%E8%A1%8C%E4%B8%BA%EF%BC%9BBitMapFreeList_2%2FBitMapFreeList_2.sv%23L46-L54) | deferred / 容量恢复依赖归还到可用窗口的时延，参考文档通道流水与 SV 位图单拍补充冲突未确认（FL-RETURN open）；禁止为追覆盖率擅选时序或扩大非法激励。 | No matching call-phase candidates recorded | — |
| S-CONGESTION | FL-CONGESTION / open | [BitMapFreeList&#95;2/design&#95;&#95;freelist.md&#35;微架构行为；BitMapFreeList&#95;2/BitMapFreeList&#95;2.sv&#35;L93-L130](../../BitMapFreeList_2/design__freelist.md#%E5%BE%AE%E6%9E%B6%E6%9E%84%E8%A1%8C%E4%B8%BA%EF%BC%9BBitMapFreeList_2%2FBitMapFreeList_2.sv%23L93-L130) | deferred / 实际 SV/FreeList.scala 无 slot modulo4 通道结构；通道积压语义是否适用待确认；不虚构通道端口或积压义务。 | No matching call-phase candidates recorded | — |
| S-IDLE-AVAILABLE | FL-IDLE / inferred | [BitMapFreeList&#95;2/design&#95;&#95;freelist.md&#35;人类可读功能点；BitMapFreeList&#95;2/BitMapFreeList&#95;2.sv&#35;L66-L92](../../BitMapFreeList_2/design__freelist.md#%E4%BA%BA%E7%B1%BB%E5%8F%AF%E8%AF%BB%E5%8A%9F%E8%83%BD%E7%82%B9%EF%BC%9BBitMapFreeList_2%2FBitMapFreeList_2.sv%23L66-L92) | active | [C11](#case-11), [C5](#case-5) | PASS: 2 |
| S-IDLE-EXHAUSTED | FL-IDLE / inferred | [BitMapFreeList&#95;2/design&#95;&#95;freelist.md&#35;人类可读功能点；BitMapFreeList&#95;2/BitMapFreeList&#95;2.sv&#35;L66-L92](../../BitMapFreeList_2/design__freelist.md#%E4%BA%BA%E7%B1%BB%E5%8F%AF%E8%AF%BB%E5%8A%9F%E8%83%BD%E7%82%B9%EF%BC%9BBitMapFreeList_2%2FBitMapFreeList_2.sv%23L66-L92) | active | [C12](#case-12) | PASS: 1 |
| S-IDLE-FULL | FL-IDLE / inferred | [BitMapFreeList&#95;2/design&#95;&#95;freelist.md&#35;人类可读功能点；BitMapFreeList&#95;2/BitMapFreeList&#95;2.sv&#35;L66-L92](../../BitMapFreeList_2/design__freelist.md#%E4%BA%BA%E7%B1%BB%E5%8F%AF%E8%AF%BB%E5%8A%9F%E8%83%BD%E7%82%B9%EF%BC%9BBitMapFreeList_2%2FBitMapFreeList_2.sv%23L66-L92) | active | [C13](#case-13), [C36](#case-36) | PASS: 2 |
| S-IFACE-HANDSHAKE-NA | FL-ALLOC / inferred | [BitMapFreeList&#95;2/design&#95;&#95;freelist.md&#35;微架构行为；BitMapFreeList&#95;2/LoadQueueReplay.scala&#35;L413-L420](../../BitMapFreeList_2/design__freelist.md#%E5%BE%AE%E6%9E%B6%E6%9E%84%E8%A1%8C%E4%B8%BA%EF%BC%9BBitMapFreeList_2%2FLoadQueueReplay.scala%23L413-L420) | out-of-domain / DUT 无物理握手/背压/释放通道接口，非本层合法观察域；上游 LoadQueueReplay 负责调用合法性与信用。 | No matching call-phase candidates recorded | — |
| S-ORDER | FL-ORDER / open | [BitMapFreeList&#95;2/design&#95;&#95;freelist.md&#35;人类可读功能点；BitMapFreeList&#95;2/FreeList.scala&#35;L62-L101；BitMapFreeList&#95;2/BitMapFreeList&#95;2.sv&#35;L93-L129,L418-L622](../../BitMapFreeList_2/design__freelist.md#%E4%BA%BA%E7%B1%BB%E5%8F%AF%E8%AF%BB%E5%8A%9F%E8%83%BD%E7%82%B9%EF%BC%9BBitMapFreeList_2%2FFreeList.scala%23L62-L101%EF%BC%9BBitMapFreeList_2%2FBitMapFreeList_2.sv%23L93-L129%2CL418-L622) | deferred / 通道/积压决定的回收顺序与实际候选最低编号前缀补充加窗口 FIFO 冲突；独立顺序 oracle 未确认。 | No matching call-phase candidates recorded | — |
| S-OVERCONFIRM-OOD | FL-CAPACITY / inferred | [BitMapFreeList&#95;2/design&#95;&#95;freelist.md&#35;人类可读功能点；BitMapFreeList&#95;2/design&#95;&#95;freelist.md&#35;微架构行为；BitMapFreeList&#95;2/BitMapFreeList&#95;2.sv&#35;L46-L54](../../BitMapFreeList_2/design__freelist.md#%E4%BA%BA%E7%B1%BB%E5%8F%AF%E8%AF%BB%E5%8A%9F%E8%83%BD%E7%82%B9%EF%BC%9BBitMapFreeList_2%2Fdesign__freelist.md%23%E5%BE%AE%E6%9E%B6%E6%9E%84%E8%A1%8C%E4%B8%BA%EF%BC%9BBitMapFreeList_2%2FBitMapFreeList_2.sv%23L46-L54) | out-of-domain / 非法输入域，不产生合法功能判定；仅静态分析，非本 DUT 合法动态场景。 | No matching call-phase candidates recorded | — |
| S-OVERLAP | FL-OVERLAP / inferred | [BitMapFreeList&#95;2/design&#95;&#95;freelist.md&#35;人类可读功能点；BitMapFreeList&#95;2/FreeList.scala&#35;L86-L110](../../BitMapFreeList_2/design__freelist.md#%E4%BA%BA%E7%B1%BB%E5%8F%AF%E8%AF%BB%E5%8A%9F%E8%83%BD%E7%82%B9%EF%BC%9BBitMapFreeList_2%2FFreeList.scala%23L86-L110) | active | [C14](#case-14), [C34](#case-34) | PASS: 2 |
| S-PARAM-IF-ALT | FL-PARAM-IF / open | [BitMapFreeList&#95;2/design&#95;&#95;freelist.md&#35;微架构行为；BitMapFreeList&#95;2/BitMapFreeList&#95;2.sv&#35;L46-L54；BitMapFreeList&#95;2/FreeList.scala&#35;L24-L56；BitMapFreeList&#95;2/LoadQueueReplay.scala&#35;L343-L346,L428](../../BitMapFreeList_2/design__freelist.md#%E5%BE%AE%E6%9E%B6%E6%9E%84%E8%A1%8C%E4%B8%BA%EF%BC%9BBitMapFreeList_2%2FBitMapFreeList_2.sv%23L46-L54%EF%BC%9BBitMapFreeList_2%2FFreeList.scala%23L24-L56%EF%BC%9BBitMapFreeList_2%2FLoadQueueReplay.scala%23L343-L346%2CL428) | out-of-domain / 本次唯一编译 RTL 为36槽 BitMapFreeList&#95;2.sv 且无 empty/canAllocate/validCount；120槽/这些输出的验证须在匹配配置或独立规格确认后另行承接，不属于当前可观察域。 | No matching call-phase candidates recorded | — |
| S-PARAM-IF-CONFLICT | FL-PARAM-IF / open | [BitMapFreeList&#95;2/design&#95;&#95;freelist.md&#35;微架构行为；BitMapFreeList&#95;2/BitMapFreeList&#95;2.sv&#35;L46-L54；BitMapFreeList&#95;2/FreeList.scala&#35;L24-L56；BitMapFreeList&#95;2/LoadQueueReplay.scala&#35;L343-L346,L428](../../BitMapFreeList_2/design__freelist.md#%E5%BE%AE%E6%9E%B6%E6%9E%84%E8%A1%8C%E4%B8%BA%EF%BC%9BBitMapFreeList_2%2FBitMapFreeList_2.sv%23L46-L54%EF%BC%9BBitMapFreeList_2%2FFreeList.scala%23L24-L56%EF%BC%9BBitMapFreeList_2%2FLoadQueueReplay.scala%23L343-L346%2CL428) | deferred / 文档称120槽/empty/无canAllocate，源码有 canAllocate&#91;3&#93; 且无 empty，SV 为36槽且无 empty/canAllocate/validCount，LoadQueueReplay.scala:428 引用不存在的 canAllocate，基线字符串不一致；文档未登记独立输入。 | No matching call-phase candidates recorded | — |
| S-PREFETCH-EMPTY | FL-PREFETCH / inferred | [BitMapFreeList&#95;2/design&#95;&#95;freelist.md&#35;微架构行为；BitMapFreeList&#95;2/FreeList.scala&#35;L59-L101](../../BitMapFreeList_2/design__freelist.md#%E5%BE%AE%E6%9E%B6%E6%9E%84%E8%A1%8C%E4%B8%BA%EF%BC%9BBitMapFreeList_2%2FFreeList.scala%23L59-L101) | active | [C15](#case-15), [C35](#case-35) | PASS: 2 |
| S-PREFETCH-FULL | FL-PREFETCH / inferred | [BitMapFreeList&#95;2/design&#95;&#95;freelist.md&#35;微架构行为；BitMapFreeList&#95;2/FreeList.scala&#35;L59-L101](../../BitMapFreeList_2/design__freelist.md#%E5%BE%AE%E6%9E%B6%E6%9E%84%E8%A1%8C%E4%B8%BA%EF%BC%9BBitMapFreeList_2%2FFreeList.scala%23L59-L101) | active | [C16](#case-16), [C36](#case-36) | PASS: 2 |
| S-PREFETCH-NEXT | FL-PREFETCH / inferred | [BitMapFreeList&#95;2/design&#95;&#95;freelist.md&#35;微架构行为；BitMapFreeList&#95;2/FreeList.scala&#35;L59-L101](../../BitMapFreeList_2/design__freelist.md#%E5%BE%AE%E6%9E%B6%E6%9E%84%E8%A1%8C%E4%B8%BA%EF%BC%9BBitMapFreeList_2%2FFreeList.scala%23L59-L101) | active | [C17](#case-17), [C37](#case-37) | PASS: 2 |
| S-RESET-ACTIVE | FL-RESET / inferred | [BitMapFreeList&#95;2/design&#95;&#95;freelist.md&#35;微架构行为；BitMapFreeList&#95;2/FreeList.scala&#35;L40-L49；BitMapFreeList&#95;2/BitMapFreeList&#95;2.sv&#35;L804-L816](../../BitMapFreeList_2/design__freelist.md#%E5%BE%AE%E6%9E%B6%E6%9E%84%E8%A1%8C%E4%B8%BA%EF%BC%9BBitMapFreeList_2%2FFreeList.scala%23L40-L49%EF%BC%9BBitMapFreeList_2%2FBitMapFreeList_2.sv%23L804-L816) | active | [C18](#case-18), [C5](#case-5), [C38](#case-38) | PASS: 3 |
| S-RESET-INIT | FL-RESET / inferred | [BitMapFreeList&#95;2/design&#95;&#95;freelist.md&#35;微架构行为；BitMapFreeList&#95;2/FreeList.scala&#35;L40-L49；BitMapFreeList&#95;2/BitMapFreeList&#95;2.sv&#35;L804-L816](../../BitMapFreeList_2/design__freelist.md#%E5%BE%AE%E6%9E%B6%E6%9E%84%E8%A1%8C%E4%B8%BA%EF%BC%9BBitMapFreeList_2%2FFreeList.scala%23L40-L49%EF%BC%9BBitMapFreeList_2%2FBitMapFreeList_2.sv%23L804-L816) | active | [C19](#case-19) | PASS: 1 |
| S-RETURN | FL-RETURN / open | [BitMapFreeList&#95;2/design&#95;&#95;freelist.md&#35;微架构行为；BitMapFreeList&#95;2/FreeList.scala&#35;L59-L110；BitMapFreeList&#95;2/BitMapFreeList&#95;2.sv&#35;L93-L130,L623-L627,L804-L981](../../BitMapFreeList_2/design__freelist.md#%E5%BE%AE%E6%9E%B6%E6%9E%84%E8%A1%8C%E4%B8%BA%EF%BC%9BBitMapFreeList_2%2FFreeList.scala%23L59-L110%EF%BC%9BBitMapFreeList_2%2FBitMapFreeList_2.sv%23L93-L130%2CL623-L627%2CL804-L981) | deferred / 参考文档通道流水时序与 SV/FreeList.scala 位图单拍补充冲突；无匹配独立规格；待负责人确认适用版本与归还时序。 | No matching call-phase candidates recorded | — |
| S-SPARSE-LANE-OOD | FL-ALLOC / inferred | [BitMapFreeList&#95;2/design&#95;&#95;freelist.md&#35;微架构行为；BitMapFreeList&#95;2/LoadQueueReplay.scala&#35;L413-L420](../../BitMapFreeList_2/design__freelist.md#%E5%BE%AE%E6%9E%B6%E6%9E%84%E8%A1%8C%E4%B8%BA%EF%BC%9BBitMapFreeList_2%2FLoadQueueReplay.scala%23L413-L420) | out-of-domain / 稀疏 lane 选择由 LoadQueueReplay PopCount 完成，本层只接收已确认计数；父层业务不在本 DUT 观察域。 | No matching call-phase candidates recorded | — |
| S-WRAP | FL-WRAP / inferred | [BitMapFreeList&#95;2/design&#95;&#95;freelist.md&#35;人类可读功能点；BitMapFreeList&#95;2/BitMapFreeList&#95;2.sv&#35;L797-L863](../../BitMapFreeList_2/design__freelist.md#%E4%BA%BA%E7%B1%BB%E5%8F%AF%E8%AF%BB%E5%8A%9F%E8%83%BD%E7%82%B9%EF%BC%9BBitMapFreeList_2%2FBitMapFreeList_2.sv%23L797-L863) | active | [C20](#case-20), [C39](#case-39), [C40](#case-40) | PASS: 3 |

### Bug / issue records

Failed case count: 0. Current-run issue record count: 0. Independent root-cause count: not established. Each current failure needs its own CASE report.

### Detailed cases

Look up the exact nodeid in [cases.json](../results/20261225T164501Z-47ed8c38/cases.json) for full phase fields, capture text and truncation counts. Scenario tags refer to the planned contracts above. Implementation status, accepted stimulus, actual comparisons and per-UID completion are not established by this run receipt. Captured messages are not parsed into comparisons, completion or effective seed evidence. Waveform links do not prove analysis or continued file availability.

<a id="case-1"></a>

<details><summary>C1 · PASS · tests/test&#95;api&#95;contract.py::test&#95;api&#95;minimal&#95;legal&#95;transactions&#95;fixed&#95;expected</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 285987; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;2; source: /home/piyan/XS/workspace/output/task-000024/workspace/ut&#95;project/dut/BitMapFreeList&#95;2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0390144c2c408faa3ac0f124ea388f7a4d9dc1c6a45578550044e788c54e0198

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00708492798730731 | not recorded |
| call | passed | 0.011836546938866377 | not recorded |
| teardown | passed | 0.012613216880708933 | not recorded |

</details>

<a id="case-2"></a>

<details><summary>C2 · PASS · tests/test&#95;api&#95;contract.py::test&#95;api&#95;overconfirm&#95;rejected&#95;before&#95;drive</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 285987; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;2; source: /home/piyan/XS/workspace/output/task-000024/workspace/ut&#95;project/dut/BitMapFreeList&#95;2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0390144c2c408faa3ac0f124ea388f7a4d9dc1c6a45578550044e788c54e0198

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.014785618055611849 | not recorded |
| call | passed | 0.018828531028702855 | not recorded |
| teardown | passed | 0.01208883197978139 | not recorded |

</details>

<a id="case-3"></a>

<details><summary>C3 · PASS · tests/test&#95;api&#95;contract.py::test&#95;api&#95;phases&#95;request&#95;response&#95;accept&#95;and&#95;completion</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 285987; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;2; source: /home/piyan/XS/workspace/output/task-000024/workspace/ut&#95;project/dut/BitMapFreeList&#95;2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0390144c2c408faa3ac0f124ea388f7a4d9dc1c6a45578550044e788c54e0198

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00880842818878591 | not recorded |
| call | passed | 0.003354463027790189 | not recorded |
| teardown | passed | 0.02261947887018323 | not recorded |

</details>

<a id="case-4"></a>

<details><summary>C4 · PASS · tests/test&#95;api&#95;contract.py::test&#95;api&#95;rejects&#95;missing&#95;unknown&#95;and&#95;illegal&#95;before&#95;drive</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 285987; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;2; source: /home/piyan/XS/workspace/output/task-000024/workspace/ut&#95;project/dut/BitMapFreeList&#95;2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0390144c2c408faa3ac0f124ea388f7a4d9dc1c6a45578550044e788c54e0198

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.015119947027415037 | not recorded |
| call | passed | 0.0012065297923982143 | not recorded |
| teardown | passed | 0.008579331915825605 | not recorded |

</details>

<a id="case-5"></a>

<details><summary>C5 · PASS · tests/test&#95;api&#95;scenarios.py::test&#95;functional&#95;coverage&#95;reset&#95;active&#95;contexts&#95;and&#95;window2&#95;boundaries</summary>

- selftest: false; roles: api; scenario tags: S-ALLOC-SINGLE, S-IDLE-AVAILABLE, S-RESET-ACTIVE
- declared_native_seed: 285987; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;2; source: /home/piyan/XS/workspace/output/task-000024/workspace/ut&#95;project/dut/BitMapFreeList&#95;2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0390144c2c408faa3ac0f124ea388f7a4d9dc1c6a45578550044e788c54e0198
- Waveform: [results/20261225T164501Z-47ed8c38/waveforms/main/dut-15.fst](../results/20261225T164501Z-47ed8c38/waveforms/main/dut-15.fst); DUT: class: DUTBitMapFreeList&#95;2; source: /home/piyan/XS/workspace/output/task-000024/workspace/ut&#95;project/dut/BitMapFreeList&#95;2/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.007792823947966099 | not recorded |
| call | passed | 0.018806995125487447 | not recorded |
| teardown | passed | 0.010337313869968057 | not recorded |

</details>

<a id="case-6"></a>

<details><summary>C6 · PASS · tests/test&#95;api&#95;scenarios.py::test&#95;s&#95;alloc&#95;full&#95;bandwidth&#95;with&#95;refill</summary>

- selftest: false; roles: api; scenario tags: S-ALLOC-FULL
- declared_native_seed: 285987; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;2; source: /home/piyan/XS/workspace/output/task-000024/workspace/ut&#95;project/dut/BitMapFreeList&#95;2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0390144c2c408faa3ac0f124ea388f7a4d9dc1c6a45578550044e788c54e0198
- Waveform: [results/20261225T164501Z-47ed8c38/waveforms/main/dut-4.fst](../results/20261225T164501Z-47ed8c38/waveforms/main/dut-4.fst); DUT: class: DUTBitMapFreeList&#95;2; source: /home/piyan/XS/workspace/output/task-000024/workspace/ut&#95;project/dut/BitMapFreeList&#95;2/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.007650795858353376 | not recorded |
| call | passed | 0.014476883923634887 | not recorded |
| teardown | passed | 0.01009567198343575 | not recorded |

</details>

<a id="case-7"></a>

<details><summary>C7 · PASS · tests/test&#95;api&#95;scenarios.py::test&#95;s&#95;alloc&#95;partial&#95;two&#95;slot&#95;batches&#95;with&#95;release</summary>

- selftest: false; roles: api; scenario tags: S-ALLOC-PARTIAL
- declared_native_seed: 285987; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;2; source: /home/piyan/XS/workspace/output/task-000024/workspace/ut&#95;project/dut/BitMapFreeList&#95;2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0390144c2c408faa3ac0f124ea388f7a4d9dc1c6a45578550044e788c54e0198
- Waveform: [results/20261225T164501Z-47ed8c38/waveforms/main/dut-3.fst](../results/20261225T164501Z-47ed8c38/waveforms/main/dut-3.fst); DUT: class: DUTBitMapFreeList&#95;2; source: /home/piyan/XS/workspace/output/task-000024/workspace/ut&#95;project/dut/BitMapFreeList&#95;2/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.007776281097903848 | not recorded |
| call | passed | 0.005788033129647374 | not recorded |
| teardown | passed | 0.010043208952993155 | not recorded |

</details>

<a id="case-8"></a>

<details><summary>C8 · PASS · tests/test&#95;api&#95;scenarios.py::test&#95;s&#95;alloc&#95;single&#95;sequence&#95;and&#95;no&#95;duplicate</summary>

- selftest: false; roles: api; scenario tags: S-ALLOC-SINGLE
- declared_native_seed: 285987; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;2; source: /home/piyan/XS/workspace/output/task-000024/workspace/ut&#95;project/dut/BitMapFreeList&#95;2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0390144c2c408faa3ac0f124ea388f7a4d9dc1c6a45578550044e788c54e0198
- Waveform: [results/20261225T164501Z-47ed8c38/waveforms/main/dut-2.fst](../results/20261225T164501Z-47ed8c38/waveforms/main/dut-2.fst); DUT: class: DUTBitMapFreeList&#95;2; source: /home/piyan/XS/workspace/output/task-000024/workspace/ut&#95;project/dut/BitMapFreeList&#95;2/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.008181580109521747 | not recorded |
| call | passed | 0.00845380499958992 | not recorded |
| teardown | passed | 0.010282913921400905 | not recorded |

</details>

<a id="case-9"></a>

<details><summary>C9 · PASS · tests/test&#95;api&#95;scenarios.py::test&#95;s&#95;cap&#95;deplete&#95;exhausted&#95;window&#95;stays&#95;stable</summary>

- selftest: false; roles: api; scenario tags: S-CAP-DEPLETE
- declared_native_seed: 285987; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;2; source: /home/piyan/XS/workspace/output/task-000024/workspace/ut&#95;project/dut/BitMapFreeList&#95;2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0390144c2c408faa3ac0f124ea388f7a4d9dc1c6a45578550044e788c54e0198
- Waveform: [results/20261225T164501Z-47ed8c38/waveforms/main/dut-9.fst](../results/20261225T164501Z-47ed8c38/waveforms/main/dut-9.fst); DUT: class: DUTBitMapFreeList&#95;2; source: /home/piyan/XS/workspace/output/task-000024/workspace/ut&#95;project/dut/BitMapFreeList&#95;2/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.007818812970072031 | not recorded |
| call | passed | 0.015160510083660483 | not recorded |
| teardown | passed | 0.010416510049253702 | not recorded |

</details>

<a id="case-10"></a>

<details><summary>C10 · PASS · tests/test&#95;api&#95;scenarios.py::test&#95;s&#95;cap&#95;limit&#95;boundaries&#95;remaining&#95;3&#95;2&#95;1&#95;0</summary>

- selftest: false; roles: api; scenario tags: S-CAP-LIMIT
- declared_native_seed: 285987; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;2; source: /home/piyan/XS/workspace/output/task-000024/workspace/ut&#95;project/dut/BitMapFreeList&#95;2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0390144c2c408faa3ac0f124ea388f7a4d9dc1c6a45578550044e788c54e0198
- Waveform: [results/20261225T164501Z-47ed8c38/waveforms/main/dut-8.fst](../results/20261225T164501Z-47ed8c38/waveforms/main/dut-8.fst); DUT: class: DUTBitMapFreeList&#95;2; source: /home/piyan/XS/workspace/output/task-000024/workspace/ut&#95;project/dut/BitMapFreeList&#95;2/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.007826893823221326 | not recorded |
| call | passed | 0.04873346909880638 | not recorded |
| teardown | passed | 0.01099643879570067 | not recorded |

</details>

<a id="case-11"></a>

<details><summary>C11 · PASS · tests/test&#95;api&#95;scenarios.py::test&#95;s&#95;idle&#95;available&#95;keeps&#95;window&#95;and&#95;ownership</summary>

- selftest: false; roles: api; scenario tags: S-IDLE-AVAILABLE
- declared_native_seed: 285987; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;2; source: /home/piyan/XS/workspace/output/task-000024/workspace/ut&#95;project/dut/BitMapFreeList&#95;2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0390144c2c408faa3ac0f124ea388f7a4d9dc1c6a45578550044e788c54e0198
- Waveform: [results/20261225T164501Z-47ed8c38/waveforms/main/dut-5.fst](../results/20261225T164501Z-47ed8c38/waveforms/main/dut-5.fst); DUT: class: DUTBitMapFreeList&#95;2; source: /home/piyan/XS/workspace/output/task-000024/workspace/ut&#95;project/dut/BitMapFreeList&#95;2/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.007705315947532654 | not recorded |
| call | passed | 0.014313901076093316 | not recorded |
| teardown | passed | 0.010281468974426389 | not recorded |

</details>

<a id="case-12"></a>

<details><summary>C12 · PASS · tests/test&#95;api&#95;scenarios.py::test&#95;s&#95;idle&#95;exhausted&#95;no&#95;valid&#95;offer&#95;and&#95;stable&#95;ledger</summary>

- selftest: false; roles: api; scenario tags: S-IDLE-EXHAUSTED
- declared_native_seed: 285987; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;2; source: /home/piyan/XS/workspace/output/task-000024/workspace/ut&#95;project/dut/BitMapFreeList&#95;2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0390144c2c408faa3ac0f124ea388f7a4d9dc1c6a45578550044e788c54e0198
- Waveform: [results/20261225T164501Z-47ed8c38/waveforms/main/dut-6.fst](../results/20261225T164501Z-47ed8c38/waveforms/main/dut-6.fst); DUT: class: DUTBitMapFreeList&#95;2; source: /home/piyan/XS/workspace/output/task-000024/workspace/ut&#95;project/dut/BitMapFreeList&#95;2/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.009346517967060208 | not recorded |
| call | passed | 0.014377061976119876 | not recorded |
| teardown | passed | 0.010012202896177769 | not recorded |

</details>

<a id="case-13"></a>

<details><summary>C13 · PASS · tests/test&#95;api&#95;scenarios.py::test&#95;s&#95;idle&#95;full&#95;holds&#95;window&#95;and&#95;defers&#95;released&#95;slot</summary>

- selftest: false; roles: api; scenario tags: S-IDLE-FULL
- declared_native_seed: 285987; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;2; source: /home/piyan/XS/workspace/output/task-000024/workspace/ut&#95;project/dut/BitMapFreeList&#95;2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0390144c2c408faa3ac0f124ea388f7a4d9dc1c6a45578550044e788c54e0198
- Waveform: [results/20261225T164501Z-47ed8c38/waveforms/main/dut-7.fst](../results/20261225T164501Z-47ed8c38/waveforms/main/dut-7.fst); DUT: class: DUTBitMapFreeList&#95;2; source: /home/piyan/XS/workspace/output/task-000024/workspace/ut&#95;project/dut/BitMapFreeList&#95;2/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00786372902803123 | not recorded |
| call | passed | 0.009730800986289978 | not recorded |
| teardown | passed | 0.010157807031646371 | not recorded |

</details>

<a id="case-14"></a>

<details><summary>C14 · PASS · tests/test&#95;api&#95;scenarios.py::test&#95;s&#95;overlap&#95;same&#95;cycle&#95;allocate&#95;and&#95;multi&#95;release</summary>

- selftest: false; roles: api; scenario tags: S-OVERLAP
- declared_native_seed: 285987; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;2; source: /home/piyan/XS/workspace/output/task-000024/workspace/ut&#95;project/dut/BitMapFreeList&#95;2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0390144c2c408faa3ac0f124ea388f7a4d9dc1c6a45578550044e788c54e0198
- Waveform: [results/20261225T164501Z-47ed8c38/waveforms/main/dut-13.fst](../results/20261225T164501Z-47ed8c38/waveforms/main/dut-13.fst); DUT: class: DUTBitMapFreeList&#95;2; source: /home/piyan/XS/workspace/output/task-000024/workspace/ut&#95;project/dut/BitMapFreeList&#95;2/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.009234259836375713 | not recorded |
| call | passed | 0.008225516881793737 | not recorded |
| teardown | passed | 0.013960667885839939 | not recorded |

</details>

<a id="case-15"></a>

<details><summary>C15 · PASS · tests/test&#95;api&#95;scenarios.py::test&#95;s&#95;prefetch&#95;empty&#95;release&#95;enters&#95;empty&#95;window</summary>

- selftest: false; roles: api; scenario tags: S-PREFETCH-EMPTY
- declared_native_seed: 285987; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;2; source: /home/piyan/XS/workspace/output/task-000024/workspace/ut&#95;project/dut/BitMapFreeList&#95;2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0390144c2c408faa3ac0f124ea388f7a4d9dc1c6a45578550044e788c54e0198
- Waveform: [results/20261225T164501Z-47ed8c38/waveforms/main/dut-12.fst](../results/20261225T164501Z-47ed8c38/waveforms/main/dut-12.fst); DUT: class: DUTBitMapFreeList&#95;2; source: /home/piyan/XS/workspace/output/task-000024/workspace/ut&#95;project/dut/BitMapFreeList&#95;2/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.014222854981198907 | not recorded |
| call | passed | 0.020111067919060588 | not recorded |
| teardown | passed | 0.012490057852119207 | not recorded |

</details>

<a id="case-16"></a>

<details><summary>C16 · PASS · tests/test&#95;api&#95;scenarios.py::test&#95;s&#95;prefetch&#95;full&#95;does&#95;not&#95;overwrite&#95;full&#95;window</summary>

- selftest: false; roles: api; scenario tags: S-PREFETCH-FULL
- declared_native_seed: 285987; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;2; source: /home/piyan/XS/workspace/output/task-000024/workspace/ut&#95;project/dut/BitMapFreeList&#95;2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0390144c2c408faa3ac0f124ea388f7a4d9dc1c6a45578550044e788c54e0198
- Waveform: [results/20261225T164501Z-47ed8c38/waveforms/main/dut-11.fst](../results/20261225T164501Z-47ed8c38/waveforms/main/dut-11.fst); DUT: class: DUTBitMapFreeList&#95;2; source: /home/piyan/XS/workspace/output/task-000024/workspace/ut&#95;project/dut/BitMapFreeList&#95;2/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0077115329913794994 | not recorded |
| call | passed | 0.008387311827391386 | not recorded |
| teardown | passed | 0.1619009249843657 | not recorded |

</details>

<a id="case-17"></a>

<details><summary>C17 · PASS · tests/test&#95;api&#95;scenarios.py::test&#95;s&#95;prefetch&#95;next&#95;released&#95;slot&#95;visible&#95;next&#95;cycle</summary>

- selftest: false; roles: api; scenario tags: S-PREFETCH-NEXT
- declared_native_seed: 285987; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;2; source: /home/piyan/XS/workspace/output/task-000024/workspace/ut&#95;project/dut/BitMapFreeList&#95;2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0390144c2c408faa3ac0f124ea388f7a4d9dc1c6a45578550044e788c54e0198
- Waveform: [results/20261225T164501Z-47ed8c38/waveforms/main/dut-10.fst](../results/20261225T164501Z-47ed8c38/waveforms/main/dut-10.fst); DUT: class: DUTBitMapFreeList&#95;2; source: /home/piyan/XS/workspace/output/task-000024/workspace/ut&#95;project/dut/BitMapFreeList&#95;2/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.007754198042675853 | not recorded |
| call | passed | 0.005821655970066786 | not recorded |
| teardown | passed | 0.01024798396974802 | not recorded |

</details>

<a id="case-18"></a>

<details><summary>C18 · PASS · tests/test&#95;api&#95;scenarios.py::test&#95;s&#95;reset&#95;active&#95;clears&#95;old&#95;window&#95;and&#95;ownership</summary>

- selftest: false; roles: api; scenario tags: S-RESET-ACTIVE
- declared_native_seed: 285987; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;2; source: /home/piyan/XS/workspace/output/task-000024/workspace/ut&#95;project/dut/BitMapFreeList&#95;2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0390144c2c408faa3ac0f124ea388f7a4d9dc1c6a45578550044e788c54e0198
- Waveform: [results/20261225T164501Z-47ed8c38/waveforms/main/dut-1.fst](../results/20261225T164501Z-47ed8c38/waveforms/main/dut-1.fst); DUT: class: DUTBitMapFreeList&#95;2; source: /home/piyan/XS/workspace/output/task-000024/workspace/ut&#95;project/dut/BitMapFreeList&#95;2/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.007688130950555205 | not recorded |
| call | passed | 0.027132718125358224 | not recorded |
| teardown | passed | 0.017771964892745018 | not recorded |

</details>

<a id="case-19"></a>

<details><summary>C19 · PASS · tests/test&#95;api&#95;scenarios.py::test&#95;s&#95;reset&#95;init&#95;initial&#95;window&#95;and&#95;ownership</summary>

- selftest: false; roles: api; scenario tags: S-RESET-INIT
- declared_native_seed: 285987; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;2; source: /home/piyan/XS/workspace/output/task-000024/workspace/ut&#95;project/dut/BitMapFreeList&#95;2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0390144c2c408faa3ac0f124ea388f7a4d9dc1c6a45578550044e788c54e0198
- Waveform: [results/20261225T164501Z-47ed8c38/waveforms/main/dut-0.fst](../results/20261225T164501Z-47ed8c38/waveforms/main/dut-0.fst); DUT: class: DUTBitMapFreeList&#95;2; source: /home/piyan/XS/workspace/output/task-000024/workspace/ut&#95;project/dut/BitMapFreeList&#95;2/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.023301145993173122 | not recorded |
| call | passed | 0.003846260951831937 | not recorded |
| teardown | passed | 0.01508976798504591 | not recorded |

</details>

<a id="case-20"></a>

<details><summary>C20 · PASS · tests/test&#95;api&#95;scenarios.py::test&#95;s&#95;wrap&#95;two&#95;full&#95;pool&#95;rounds&#95;with&#95;pointer&#95;wraps</summary>

- selftest: false; roles: api; scenario tags: S-WRAP
- declared_native_seed: 285987; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;2; source: /home/piyan/XS/workspace/output/task-000024/workspace/ut&#95;project/dut/BitMapFreeList&#95;2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0390144c2c408faa3ac0f124ea388f7a4d9dc1c6a45578550044e788c54e0198
- Waveform: [results/20261225T164501Z-47ed8c38/waveforms/main/dut-14.fst](../results/20261225T164501Z-47ed8c38/waveforms/main/dut-14.fst); DUT: class: DUTBitMapFreeList&#95;2; source: /home/piyan/XS/workspace/output/task-000024/workspace/ut&#95;project/dut/BitMapFreeList&#95;2/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.011961654061451554 | not recorded |
| call | passed | 0.05389987793751061 | not recorded |
| teardown | passed | 0.01102377800270915 | not recorded |

</details>

<a id="case-21"></a>

<details><summary>C21 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;bundle&#95;audit&#95;rejects&#95;mapped&#95;port&#95;mismatch</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00015934300608932972 | not recorded |
| call | passed | 0.000439265975728631 | not recorded |
| teardown | passed | 0.00011090608313679695 | not recorded |

</details>

<a id="case-22"></a>

<details><summary>C22 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;bundle&#95;positive</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 285987; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;2; source: /home/piyan/XS/workspace/output/task-000024/workspace/ut&#95;project/dut/BitMapFreeList&#95;2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0390144c2c408faa3ac0f124ea388f7a4d9dc1c6a45578550044e788c54e0198

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.005678568035364151 | not recorded |
| call | passed | 0.0006533670239150524 | not recorded |
| teardown | passed | 0.006845325930044055 | not recorded |

</details>

<a id="case-23"></a>

<details><summary>C23 · PASS · tests/test&#95;bundle&#95;selftest.py::test&#95;bundle&#95;rejects&#95;conflicts</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 285987; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;2; source: /home/piyan/XS/workspace/output/task-000024/workspace/ut&#95;project/dut/BitMapFreeList&#95;2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0390144c2c408faa3ac0f124ea388f7a4d9dc1c6a45578550044e788c54e0198

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.005659652873873711 | not recorded |
| call | passed | 0.0007833000272512436 | not recorded |
| teardown | passed | 0.006784131983295083 | not recorded |

</details>

<a id="case-24"></a>

<details><summary>C24 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;completion&#95;and&#95;order&#95;controls</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0005349901039153337 | not recorded |
| call | passed | 0.0004448019899427891 | not recorded |
| teardown | passed | 0.00010340102016925812 | not recorded |

</details>

<a id="case-25"></a>

<details><summary>C25 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;invalid&#95;ranks&#95;are&#95;dont&#95;care</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00011755898594856262 | not recorded |
| call | passed | 0.0008001381065696478 | not recorded |
| teardown | passed | 0.00012275693006813526 | not recorded |

</details>

<a id="case-26"></a>

<details><summary>C26 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;negative&#95;illegal&#95;stimulus&#95;controls</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00011401507072150707 | not recorded |
| call | passed | 0.0010044688824564219 | not recorded |
| teardown | passed | 0.00011233100667595863 | not recorded |

</details>

<a id="case-27"></a>

<details><summary>C27 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;negative&#95;wrong&#95;slot&#95;detected&#95;at&#95;rank</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00016682897694408894 | not recorded |
| call | passed | 0.0019356689881533384 | not recorded |
| teardown | passed | 0.00012212013825774193 | not recorded |

</details>

<a id="case-28"></a>

<details><summary>C28 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;finish&#95;zero&#95;cycles&#95;and&#95;empty&#95;observe</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 285987; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;2; source: /home/piyan/XS/workspace/output/task-000024/workspace/ut&#95;project/dut/BitMapFreeList&#95;2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0390144c2c408faa3ac0f124ea388f7a4d9dc1c6a45578550044e788c54e0198

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.007273446070030332 | not recorded |
| call | passed | 0.0005823681131005287 | not recorded |
| teardown | passed | 0.00784208090044558 | not recorded |

</details>

<a id="case-29"></a>

<details><summary>C29 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;positive&#95;cycle&#95;chain</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 285987; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;2; source: /home/piyan/XS/workspace/output/task-000024/workspace/ut&#95;project/dut/BitMapFreeList&#95;2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0390144c2c408faa3ac0f124ea388f7a4d9dc1c6a45578550044e788c54e0198

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.007114629028365016 | not recorded |
| call | passed | 0.004771022126078606 | not recorded |
| teardown | passed | 0.007943322882056236 | not recorded |

</details>

<a id="case-30"></a>

<details><summary>C30 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;transaction&#95;fields&#95;and&#95;widths&#95;reject&#95;silent&#95;padding</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00011088396422564983 | not recorded |
| call | passed | 0.00042635994032025337 | not recorded |
| teardown | passed | 0.00010317796841263771 | not recorded |

</details>

<a id="case-31"></a>

<details><summary>C31 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;s&#95;alloc&#95;full&#95;random&#95;history</summary>

- selftest: false; roles: random; scenario tags: S-ALLOC-FULL
- declared_native_seed: 285987; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;2; source: /home/piyan/XS/workspace/output/task-000024/workspace/ut&#95;project/dut/BitMapFreeList&#95;2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0390144c2c408faa3ac0f124ea388f7a4d9dc1c6a45578550044e788c54e0198
- Waveform: [results/20261225T164501Z-47ed8c38/waveforms/main/dut-20.fst](../results/20261225T164501Z-47ed8c38/waveforms/main/dut-20.fst); DUT: class: DUTBitMapFreeList&#95;2; source: /home/piyan/XS/workspace/output/task-000024/workspace/ut&#95;project/dut/BitMapFreeList&#95;2/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.009418566012755036 | not recorded |
| call | passed | 0.0858895790297538 | not recorded |
| teardown | passed | 0.012678707018494606 | not recorded |

</details>

<a id="case-32"></a>

<details><summary>C32 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;s&#95;alloc&#95;partial&#95;random&#95;history</summary>

- selftest: false; roles: random; scenario tags: S-ALLOC-PARTIAL
- declared_native_seed: 285987; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;2; source: /home/piyan/XS/workspace/output/task-000024/workspace/ut&#95;project/dut/BitMapFreeList&#95;2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0390144c2c408faa3ac0f124ea388f7a4d9dc1c6a45578550044e788c54e0198
- Waveform: [results/20261225T164501Z-47ed8c38/waveforms/main/dut-19.fst](../results/20261225T164501Z-47ed8c38/waveforms/main/dut-19.fst); DUT: class: DUTBitMapFreeList&#95;2; source: /home/piyan/XS/workspace/output/task-000024/workspace/ut&#95;project/dut/BitMapFreeList&#95;2/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0115907930303365 | not recorded |
| call | passed | 0.08830859302543104 | not recorded |
| teardown | passed | 0.013322320999577641 | not recorded |

</details>

<a id="case-33"></a>

<details><summary>C33 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;s&#95;alloc&#95;single&#95;random&#95;history</summary>

- selftest: false; roles: random; scenario tags: S-ALLOC-SINGLE
- declared_native_seed: 285987; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;2; source: /home/piyan/XS/workspace/output/task-000024/workspace/ut&#95;project/dut/BitMapFreeList&#95;2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0390144c2c408faa3ac0f124ea388f7a4d9dc1c6a45578550044e788c54e0198
- Waveform: [results/20261225T164501Z-47ed8c38/waveforms/main/dut-18.fst](../results/20261225T164501Z-47ed8c38/waveforms/main/dut-18.fst); DUT: class: DUTBitMapFreeList&#95;2; source: /home/piyan/XS/workspace/output/task-000024/workspace/ut&#95;project/dut/BitMapFreeList&#95;2/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00933419493958354 | not recorded |
| call | passed | 0.0834077789913863 | not recorded |
| teardown | passed | 0.013653542147949338 | not recorded |

</details>

<a id="case-34"></a>

<details><summary>C34 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;s&#95;overlap&#95;same&#95;cycle&#95;alloc&#95;and&#95;multi&#95;release</summary>

- selftest: false; roles: random; scenario tags: S-OVERLAP
- declared_native_seed: 285987; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;2; source: /home/piyan/XS/workspace/output/task-000024/workspace/ut&#95;project/dut/BitMapFreeList&#95;2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0390144c2c408faa3ac0f124ea388f7a4d9dc1c6a45578550044e788c54e0198
- Waveform: [results/20261225T164501Z-47ed8c38/waveforms/main/dut-17.fst](../results/20261225T164501Z-47ed8c38/waveforms/main/dut-17.fst); DUT: class: DUTBitMapFreeList&#95;2; source: /home/piyan/XS/workspace/output/task-000024/workspace/ut&#95;project/dut/BitMapFreeList&#95;2/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00830019498243928 | not recorded |
| call | passed | 0.09115783614106476 | not recorded |
| teardown | passed | 0.014495772076770663 | not recorded |

</details>

<a id="case-35"></a>

<details><summary>C35 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;s&#95;prefetch&#95;empty&#95;release&#95;into&#95;empty&#95;window</summary>

- selftest: false; roles: random; scenario tags: S-PREFETCH-EMPTY
- declared_native_seed: 285987; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;2; source: /home/piyan/XS/workspace/output/task-000024/workspace/ut&#95;project/dut/BitMapFreeList&#95;2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0390144c2c408faa3ac0f124ea388f7a4d9dc1c6a45578550044e788c54e0198
- Waveform: [results/20261225T164501Z-47ed8c38/waveforms/main/dut-23.fst](../results/20261225T164501Z-47ed8c38/waveforms/main/dut-23.fst); DUT: class: DUTBitMapFreeList&#95;2; source: /home/piyan/XS/workspace/output/task-000024/workspace/ut&#95;project/dut/BitMapFreeList&#95;2/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.010765160899609327 | not recorded |
| call | passed | 0.03533300384879112 | not recorded |
| teardown | passed | 0.17055354407057166 | not recorded |

</details>

<a id="case-36"></a>

<details><summary>C36 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;s&#95;prefetch&#95;full&#95;and&#95;idle&#95;full&#95;hold&#95;window</summary>

- selftest: false; roles: random; scenario tags: S-IDLE-FULL, S-PREFETCH-FULL
- declared_native_seed: 285987; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;2; source: /home/piyan/XS/workspace/output/task-000024/workspace/ut&#95;project/dut/BitMapFreeList&#95;2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0390144c2c408faa3ac0f124ea388f7a4d9dc1c6a45578550044e788c54e0198
- Waveform: [results/20261225T164501Z-47ed8c38/waveforms/main/dut-22.fst](../results/20261225T164501Z-47ed8c38/waveforms/main/dut-22.fst); DUT: class: DUTBitMapFreeList&#95;2; source: /home/piyan/XS/workspace/output/task-000024/workspace/ut&#95;project/dut/BitMapFreeList&#95;2/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0094512898940593 | not recorded |
| call | passed | 0.09518906916491687 | not recorded |
| teardown | passed | 0.012555577792227268 | not recorded |

</details>

<a id="case-37"></a>

<details><summary>C37 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;s&#95;prefetch&#95;next&#95;release&#95;visibility</summary>

- selftest: false; roles: random; scenario tags: S-PREFETCH-NEXT
- declared_native_seed: 285987; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;2; source: /home/piyan/XS/workspace/output/task-000024/workspace/ut&#95;project/dut/BitMapFreeList&#95;2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0390144c2c408faa3ac0f124ea388f7a4d9dc1c6a45578550044e788c54e0198
- Waveform: [results/20261225T164501Z-47ed8c38/waveforms/main/dut-21.fst](../results/20261225T164501Z-47ed8c38/waveforms/main/dut-21.fst); DUT: class: DUTBitMapFreeList&#95;2; source: /home/piyan/XS/workspace/output/task-000024/workspace/ut&#95;project/dut/BitMapFreeList&#95;2/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.009373734937980771 | not recorded |
| call | passed | 0.06987940496765077 | not recorded |
| teardown | passed | 0.012603671057149768 | not recorded |

</details>

<a id="case-38"></a>

<details><summary>C38 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;s&#95;reset&#95;active&#95;from&#95;random&#95;history</summary>

- selftest: false; roles: random; scenario tags: S-RESET-ACTIVE
- declared_native_seed: 285987; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;2; source: /home/piyan/XS/workspace/output/task-000024/workspace/ut&#95;project/dut/BitMapFreeList&#95;2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0390144c2c408faa3ac0f124ea388f7a4d9dc1c6a45578550044e788c54e0198
- Waveform: [results/20261225T164501Z-47ed8c38/waveforms/main/dut-24.fst](../results/20261225T164501Z-47ed8c38/waveforms/main/dut-24.fst); DUT: class: DUTBitMapFreeList&#95;2; source: /home/piyan/XS/workspace/output/task-000024/workspace/ut&#95;project/dut/BitMapFreeList&#95;2/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.008207487873733044 | not recorded |
| call | passed | 0.12389775086194277 | not recorded |
| teardown | passed | 0.011884371982887387 | not recorded |

</details>

<a id="case-39"></a>

<details><summary>C39 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;s&#95;wrap&#95;multi&#95;round&#95;full&#95;pool</summary>

- selftest: false; roles: random; scenario tags: S-WRAP
- declared_native_seed: 285987; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;2; source: /home/piyan/XS/workspace/output/task-000024/workspace/ut&#95;project/dut/BitMapFreeList&#95;2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0390144c2c408faa3ac0f124ea388f7a4d9dc1c6a45578550044e788c54e0198
- Waveform: [results/20261225T164501Z-47ed8c38/waveforms/main/dut-16.fst](../results/20261225T164501Z-47ed8c38/waveforms/main/dut-16.fst); DUT: class: DUTBitMapFreeList&#95;2; source: /home/piyan/XS/workspace/output/task-000024/workspace/ut&#95;project/dut/BitMapFreeList&#95;2/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.008005006005987525 | not recorded |
| call | passed | 0.0768247488886118 | not recorded |
| teardown | passed | 0.011611518217250705 | not recorded |

</details>

<a id="case-40"></a>

<details><summary>C40 · PASS · tests/test&#95;static&#95;wrap&#95;boundaries.py::test&#95;s&#95;wrap&#95;boundary&#95;head5&#95;and&#95;tail4&#95;tail5</summary>

- selftest: false; roles: api; scenario tags: S-WRAP
- declared_native_seed: 285987; effective native seed: not proved by receipt.
- Native DUT: class: DUTBitMapFreeList&#95;2; source: /home/piyan/XS/workspace/output/task-000024/workspace/ut&#95;project/dut/BitMapFreeList&#95;2/&#95;&#95;init&#95;&#95;.py; matching build IDs: 0390144c2c408faa3ac0f124ea388f7a4d9dc1c6a45578550044e788c54e0198
- Waveform: [results/20261225T164501Z-47ed8c38/waveforms/main/dut-25.fst](../results/20261225T164501Z-47ed8c38/waveforms/main/dut-25.fst); DUT: class: DUTBitMapFreeList&#95;2; source: /home/piyan/XS/workspace/output/task-000024/workspace/ut&#95;project/dut/BitMapFreeList&#95;2/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.008008604869246483 | not recorded |
| call | passed | 0.018524894956499338 | not recorded |
| teardown | passed | 0.010863537900149822 | not recorded |

</details>

### Run provenance and original artifacts

- Recorded runtime: python: /home/piyan/.venvs/ucagent/bin/python; toffee&#95;module: /home/piyan/.venvs/ucagent/lib/python3.12/site-packages/toffee/&#95;&#95;init&#95;&#95;.py; toffee&#95;version: 2.4.1; xcomm&#95;version: 2.1.0
- Recorded selection: keyword: ; markers: ; targets: tests
- Recorded exit code: 0 (not a hardware verdict)
- Source-map identity: files: 48; sha256: 571511efe9dd8cf3959cdcf3ff9ea52217b65f796a005a4b3b5445d501b6c8ff
- Receipt signature: b2c310c93d4a2ad022c55c1818d4cbe8841ee37ba0e6bd41396a30fc215c7615

The receipt and manifest retain source hashes and build identities. Equal requested or declared seeds do not establish identical native stimulus across versions.

- [results/20261225T164501Z-47ed8c38/cases.json](../results/20261225T164501Z-47ed8c38/cases.json)
- [results/20261225T164501Z-47ed8c38/junit.xml](../results/20261225T164501Z-47ed8c38/junit.xml)
- [results/20261225T164501Z-47ed8c38/manifest.json](../results/20261225T164501Z-47ed8c38/manifest.json)
- [results/20261225T164501Z-47ed8c38/receipt.json](../results/20261225T164501Z-47ed8c38/receipt.json)
- [results/20261225T164501Z-47ed8c38/stderr.log](../results/20261225T164501Z-47ed8c38/stderr.log)
- [results/20261225T164501Z-47ed8c38/stdout.log](../results/20261225T164501Z-47ed8c38/stdout.log)

<!-- toffee-ut-summary:end -->
