
# Verification report

## 当前结论

本轮 BankedDataArray UT 在当前签名全量 `results/20261225T130310Z-474721eb`（full_selection=true，requested seed=844146）下 47 个 pytest 节点全部 PASS（33 个非 selftest 功能候选、14 个 selftest），0 FAIL / 0 UNCERTAIN；当前无失败节点，因此不创建 CASE 目录或缺陷报告。交付状态仍为 INCOMPLETE：全部 19 条要求依据在 derive 模式下仅为 inferred/open，无启动时提供的独立确认合同；多项 deferred/open 场景与 7 个 unconfirmed 静态候选未证明，不能据此宣称硬件通过。

## 验收范围与已知缺口

- 实际验收范围：tests/ 下当前登记的全部 47 个节点，覆盖 39 个已声明场景中的 active 场景（写门控/隔离/时序、3 读端口窗口与 way、readline rmask/典型控制、读-读/读-线/写-读/写-线冲突、clean ECC 往返与 load flags slow、初始化已写行基线、低地址字段与 codeword 覆盖闭合、11 个随机节点和 1 个静态候选探针）；完整选择与精确 nodeid 见下方生成区及 `results/20261225T130310Z-474721eb/cases.json`。
- 已知未证明范围：deferred/gap/open 场景 S-WRITE-GATE-UNALIGNED、S-WRITE-BACKPRESSURE（out-of-domain）、S-READ-ADDRDUP-HALF/HASH、S-READ-HOLD-UNSELECTED/OVERLAP、S-LINE-DATA-RMASK-ZERO、S-LINE-CTRL-ATYPICAL、S-CONFLICT-RR-TIE、S-CONFLICT-LINE-EFFECT、S-ECC-LOAD-FLAGS-CORRUPT、S-ECC-LINE-CORRUPT、S-PSEUDO-INJECT、S-INIT-INFLIGHT-RESET、S-MBIST-DFT-SCOPE、S-DELIVERY-GATE；S-ECC-ROUNDTRIP-ALL-ROWS 仅抽样低地址 set 0/21。静态候选 S-BDA-MBIST-ADDR、S-BDA-RD-SIDEEFF、S-BDA-ADDRDUP-CONFLICT、S-BDA-LQIDX-ORDER、S-BDA-RESET-STALE、S-BDA-READLINE-CTRL、S-BDA-IF-MISMATCH 均保持 unconfirmed。详见 [验证规格](spec/verification/BankedDataArray.md)、[阶段复核证据](reviews/BankedDataArray-stage-evidence.md) 与 [静态候选审阅](reviews/BankedDataArray-static-review.md)。
- 覆盖状态：功能覆盖要求 6 组 write/read/line/conflict/ecc/init 已采集且 100.0%（covered/goal_met=true）；原生覆盖要求已启用并采集，line 有效 100.00%（2639/2695，justified 56）、branch 有效 100.00%（294/304，justified 10）、toggle 有效 98.62%（45546/52212，justified 6030，optional 636），阈值 99/99/90 均 met，原生覆盖审阅 state=complete（同轮 `results/20261225T130310Z-474721eb/native/9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a/coverage.dat` 与 coverview）。optional 636 点为高地址 hash 位，按验证规格 deferred/open 保留，不作为已验证。
- 设施状态：当前原生构建 `9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a` 可编译并完成全部 47 个节点；但本轮回执 `waveforms` 为空，cases 诊断记录 “Native DUT produced no waveform; check trace build and registration before simulation”。因当前无 FAIL 节点、无需波形根因分析，该缺口不改变本轮 PASS 计数；若后续出现失败并需 rtl 波形证据，须先修正 trace 构建/注册并重新采集同轮波形，不能拿旧轮或日志代替。
- 下一步：保留当前签名全量与覆盖审阅；请用户/设计 owner 对 deferred/open 场景、静态候选、BDA-DELIVERY 交付门禁及独立合同（hash/addr_dup、共享 bank 保持、LqPtr、非典型控制、错误注入、复位、MBIST/DFT）给出确认后再扩展验证；修前根因与硬件通过均未宣称。

<!-- toffee-ut-summary:start -->

## ToffeeUT result

**Delivery status: INCOMPLETE**

- Run: [results/20261225T130310Z-474721eb](../results/20261225T130310Z-474721eb)
- Full selection: true; requested seed: 844146
- Full machine evidence: [delivery-summary.json](delivery-summary.json)

Counts are exact pytest nodeids. Non-selftest means functional-candidate selection, not proof of implementation or checking. Exit code 0 and coverage hits are not hardware PASS.

| Case population | Total | Raw outcomes |
|---|---:|---|
| all | 47 | PASS: 47 |
| functional | 33 | PASS: 33 |
| selftest | 14 | PASS: 14 |

### Scope and evidence gaps

- Unconfirmed requirements: BDA-WRITE-INDEP, BDA-WRITE-GATE, BDA-WRITE-TIMING, BDA-READ-WINDOW, BDA-READ-WAY, BDA-READ-ADDRDUP, BDA-READ-HOLD, BDA-LINE-DATA, BDA-LINE-CTRL, BDA-CONFLICT-RR, BDA-CONFLICT-LINE, BDA-CONFLICT-WR, BDA-ECC-ROUNDTRIP, BDA-ECC-LOAD-FLAGS, BDA-ECC-LINE, BDA-PSEUDO, BDA-INIT, BDA-MBIST-DFT, BDA-DELIVERY
- Scope exclusions: S-WRITE-GATE-UNALIGNED, S-WRITE-BACKPRESSURE, S-READ-ADDRDUP-HALF, S-READ-ADDRDUP-HASH, S-READ-HOLD-UNSELECTED, S-READ-HOLD-OVERLAP, S-LINE-DATA-RMASK-ZERO, S-LINE-CTRL-ATYPICAL, S-CONFLICT-RR-TIE, S-CONFLICT-LINE-EFFECT, S-ECC-LOAD-FLAGS-CORRUPT, S-ECC-LINE-CORRUPT, S-PSEUDO-INJECT, S-INIT-INFLIGHT-RESET, S-MBIST-DFT-SCOPE, S-DELIVERY-GATE, static:S-BDA-MBIST-ADDR, static:S-BDA-RD-SIDEEFF, static:S-BDA-ADDRDUP-CONFLICT, static:S-BDA-LQIDX-ORDER, static:S-BDA-RESET-STALE, static:S-BDA-READLINE-CTRL, static:S-BDA-IF-MISMATCH
- Static candidates: id: S-BDA-MBIST-ADDR; source: BankedDataArray/SRAMTemplate&#95;246.sv; status: unconfirmed, id: S-BDA-RD-SIDEEFF; source: BankedDataArray/BankedDataArray.sv; status: unconfirmed, id: S-BDA-ADDRDUP-CONFLICT; source: BankedDataArray/BankedDataArray.sv; status: unconfirmed, id: S-BDA-LQIDX-ORDER; source: BankedDataArray/BankedDataArray.sv; status: unconfirmed, id: S-BDA-RESET-STALE; source: BankedDataArray/BankedDataArray.sv; status: unconfirmed, id: S-BDA-READLINE-CTRL; source: BankedDataArray/BankedDataArray.sv; status: unconfirmed, id: S-BDA-IF-MISMATCH; source: BankedDataArray/BankedDataArray.scala; status: unconfirmed

Functional coverage target met: true. Native coverage required: true; review state: complete.

| Native metric | Collection | Hit / found | Zero points | Raw | Effective | Justified | Optional gaps | Target |
|---|---|---:|---:|---:|---:|---:|---:|---|
| line | collected | 2639 / 2695 | 56 | 97.92% | 100.00% | 56 | 0 | 99% (met) |
| branch | collected | 294 / 304 | 10 | 96.71% | 100.00% | 10 | 0 | 99% (met) |
| toggle | collected | 45546 / 52212 | 6666 | 87.23% | 98.62% | 6030 | 636 | 90% (met) |

Coverage artifacts: [/home/piyan/XS/workspace/output/task-000006/workspace/ut&#95;project/results/20261225T130310Z-474721eb/functional-coverage.json](../results/20261225T130310Z-474721eb/functional-coverage.json); [/home/piyan/XS/workspace/output/task-000006/workspace/ut&#95;project/results/20261225T130310Z-474721eb/coverage.html](../results/20261225T130310Z-474721eb/coverage.html); [/home/piyan/XS/workspace/output/task-000006/workspace/ut&#95;project/results/20261225T130310Z-474721eb/native/9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a/coverage.dat](../results/20261225T130310Z-474721eb/native/9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a/coverage.dat)

### Scenario-to-case traceability

Each row is a planned contract. Matches are non-selftest cases with a tagged, passed/failed call phase, not proof of native execution or field checking. Raw outcomes are not requirement verdicts; rows can share nodeids.

Maintained contracts: [design](spec/design/BankedDataArray.md); [verification](spec/verification/BankedDataArray.md); [manual reviews](reviews).

| Scenario | Requirement / basis | Source | Scope / reason | Call-phase cases | Raw outcomes |
|---|---|---|---|---|---|
| S-CONFLICT-LINE-DETECT | BDA-CONFLICT-LINE / inferred | [BankedDataArray/design&#95;&#95;functional-points-banked-data-array.md&#35;BDA-FP-007;BankedDataArray/BankedDataArray.sv lines 1342-1433,4230-4261;BankedDataArray/BankedDataArray.scala lines 390-412,757-818](../../BankedDataArray/design__functional-points-banked-data-array.md#BDA-FP-007%3BBankedDataArray%2FBankedDataArray.sv%20lines%201342-1433%2C4230-4261%3BBankedDataArray%2FBankedDataArray.scala%20lines%20390-412%2C757-818) | active | [C28](#case-28), [C39](#case-39) | PASS: 2 |
| S-CONFLICT-LINE-EFFECT | BDA-CONFLICT-LINE / inferred | [BankedDataArray/design&#95;&#95;functional-points-banked-data-array.md&#35;BDA-FP-007;BankedDataArray/BankedDataArray.sv lines 1342-1433,4230-4261;BankedDataArray/BankedDataArray.scala lines 390-412,757-818](../../BankedDataArray/design__functional-points-banked-data-array.md#BDA-FP-007%3BBankedDataArray%2FBankedDataArray.sv%20lines%201342-1433%2C4230-4261%3BBankedDataArray%2FBankedDataArray.scala%20lines%20390-412%2C757-818) | deferred / readline 读使能不被 ready 门控的副作用及冲突比较范围未确认。 | No matching call-phase candidates recorded | — |
| S-CONFLICT-LINE-NOCONFLICT | BDA-CONFLICT-LINE / inferred | [BankedDataArray/design&#95;&#95;functional-points-banked-data-array.md&#35;BDA-FP-007;BankedDataArray/BankedDataArray.sv lines 1342-1433,4230-4261;BankedDataArray/BankedDataArray.scala lines 390-412,757-818](../../BankedDataArray/design__functional-points-banked-data-array.md#BDA-FP-007%3BBankedDataArray%2FBankedDataArray.sv%20lines%201342-1433%2C4230-4261%3BBankedDataArray%2FBankedDataArray.scala%20lines%20390-412%2C757-818) | active | [C29](#case-29), [C40](#case-40) | PASS: 2 |
| S-CONFLICT-RR-DETECT | BDA-CONFLICT-RR / inferred | [BankedDataArray/design&#95;&#95;functional-points-banked-data-array.md&#35;BDA-FP-006;BankedDataArray/BankedDataArray.sv lines 1342-1433,9541-9544;BankedDataArray/BankedDataArray.scala lines 757-818](../../BankedDataArray/design__functional-points-banked-data-array.md#BDA-FP-006%3BBankedDataArray%2FBankedDataArray.sv%20lines%201342-1433%2C9541-9544%3BBankedDataArray%2FBankedDataArray.scala%20lines%20757-818) | active | [C30](#case-30), [C41](#case-41) | PASS: 2 |
| S-CONFLICT-RR-NOCONFLICT | BDA-CONFLICT-RR / inferred | [BankedDataArray/design&#95;&#95;functional-points-banked-data-array.md&#35;BDA-FP-006;BankedDataArray/BankedDataArray.sv lines 1342-1433,9541-9544;BankedDataArray/BankedDataArray.scala lines 757-818](../../BankedDataArray/design__functional-points-banked-data-array.md#BDA-FP-006%3BBankedDataArray%2FBankedDataArray.sv%20lines%201342-1433%2C9541-9544%3BBankedDataArray%2FBankedDataArray.scala%20lines%20757-818) | active | [C31](#case-31), [C42](#case-42) | PASS: 2 |
| S-CONFLICT-RR-TIE | BDA-CONFLICT-RR / inferred | [BankedDataArray/design&#95;&#95;functional-points-banked-data-array.md&#35;BDA-FP-006;BankedDataArray/BankedDataArray.sv lines 1342-1433,9541-9544;BankedDataArray/BankedDataArray.scala lines 757-818](../../BankedDataArray/design__functional-points-banked-data-array.md#BDA-FP-006%3BBankedDataArray%2FBankedDataArray.sv%20lines%201342-1433%2C9541-9544%3BBankedDataArray%2FBankedDataArray.scala%20lines%20757-818) | deferred / RTL lqIdx&#95;flag XOR/value 比较与文档数值最小不等价，同 lqIdx 并列与 LqPtr 顺序未确认。 | No matching call-phase candidates recorded | — |
| S-CONFLICT-WR-LINE | BDA-CONFLICT-WR / inferred | [BankedDataArray/design&#95;&#95;functional-points-banked-data-array.md&#35;BDA-FP-007;BankedDataArray/BankedDataArray.sv lines 4230-4261,9541-9544;BankedDataArray/BankedDataArray.scala lines 390-412](../../BankedDataArray/design__functional-points-banked-data-array.md#BDA-FP-007%3BBankedDataArray%2FBankedDataArray.sv%20lines%204230-4261%2C9541-9544%3BBankedDataArray%2FBankedDataArray.scala%20lines%20390-412) | active | [C13](#case-13), [C32](#case-32) | PASS: 2 |
| S-CONFLICT-WR-READ | BDA-CONFLICT-WR / inferred | [BankedDataArray/design&#95;&#95;functional-points-banked-data-array.md&#35;BDA-FP-007;BankedDataArray/BankedDataArray.sv lines 4230-4261,9541-9544;BankedDataArray/BankedDataArray.scala lines 390-412](../../BankedDataArray/design__functional-points-banked-data-array.md#BDA-FP-007%3BBankedDataArray%2FBankedDataArray.sv%20lines%204230-4261%2C9541-9544%3BBankedDataArray%2FBankedDataArray.scala%20lines%20390-412) | active | [C14](#case-14), [C18](#case-18), [C33](#case-33) | PASS: 3 |
| S-DELIVERY-GATE | BDA-DELIVERY / open | [task-contract-and-user-request](../../task-contract-and-user-request) | deferred / 交付门禁类型尚未由用户确认（BDA-DELIVERY）。 | No matching call-phase candidates recorded | — |
| S-ECC-LINE-CLEAN | BDA-ECC-LINE / open | [BankedDataArray/design&#95;&#95;functional-points-banked-data-array.md&#35;BDA-FP-008;BankedDataArray/BankedDataArray.sv lines 5611-5670,9263-9270,9545-9699;BankedDataArray/DCacheEccDetect.sv lines 10-41](../../BankedDataArray/design__functional-points-banked-data-array.md#BDA-FP-008%3BBankedDataArray%2FBankedDataArray.sv%20lines%205611-5670%2C9263-9270%2C9545-9699%3BBankedDataArray%2FDCacheEccDetect.sv%20lines%2010-41) | active | [C12](#case-12) | PASS: 1 |
| S-ECC-LINE-CORRUPT | BDA-ECC-LINE / open | [BankedDataArray/design&#95;&#95;functional-points-banked-data-array.md&#35;BDA-FP-008;BankedDataArray/BankedDataArray.sv lines 5611-5670,9263-9270,9545-9699;BankedDataArray/DCacheEccDetect.sv lines 10-41](../../BankedDataArray/design__functional-points-banked-data-array.md#BDA-FP-008%3BBankedDataArray%2FBankedDataArray.sv%20lines%205611-5670%2C9263-9270%2C9545-9699%3BBankedDataArray%2FDCacheEccDetect.sv%20lines%2010-41) | deferred / 错误注入路径 open（OBS-READLINE-ECC/OBS-PSEUDO）；clean 行全 0 不能外推错误行。 | No matching call-phase candidates recorded | — |
| S-ECC-LOAD-FLAGS-CLEAN | BDA-ECC-LOAD-FLAGS / inferred | [BankedDataArray/design&#95;&#95;functional-points-banked-data-array.md&#35;BDA-FP-008;BankedDataArray/BankedDataArray.sv lines 4406-4460,9263-9270,9545-9699;BankedDataArray/DCacheEccDetect.sv lines 10-41](../../BankedDataArray/design__functional-points-banked-data-array.md#BDA-FP-008%3BBankedDataArray%2FBankedDataArray.sv%20lines%204406-4460%2C9263-9270%2C9545-9699%3BBankedDataArray%2FDCacheEccDetect.sv%20lines%2010-41) | active | [C6](#case-6) | PASS: 1 |
| S-ECC-LOAD-FLAGS-CORRUPT | BDA-ECC-LOAD-FLAGS / inferred | [BankedDataArray/design&#95;&#95;functional-points-banked-data-array.md&#35;BDA-FP-008;BankedDataArray/BankedDataArray.sv lines 4406-4460,9263-9270,9545-9699;BankedDataArray/DCacheEccDetect.sv lines 10-41](../../BankedDataArray/design__functional-points-banked-data-array.md#BDA-FP-008%3BBankedDataArray%2FBankedDataArray.sv%20lines%204406-4460%2C9263-9270%2C9545-9699%3BBankedDataArray%2FDCacheEccDetect.sv%20lines%2010-41) | deferred / 错误注入路径 open，无法构造合法 corrupt 行；clean 行通过不能外推错误行标志。 | No matching call-phase candidates recorded | — |
| S-ECC-LOAD-FLAGS-SLOW | BDA-ECC-LOAD-FLAGS / inferred | [BankedDataArray/design&#95;&#95;functional-points-banked-data-array.md&#35;BDA-FP-008;BankedDataArray/BankedDataArray.sv lines 4406-4460,9263-9270,9545-9699;BankedDataArray/DCacheEccDetect.sv lines 10-41](../../BankedDataArray/design__functional-points-banked-data-array.md#BDA-FP-008%3BBankedDataArray%2FBankedDataArray.sv%20lines%204406-4460%2C9263-9270%2C9545-9699%3BBankedDataArray%2FDCacheEccDetect.sv%20lines%2010-41) | active | [C43](#case-43) | PASS: 1 |
| S-ECC-ROUNDTRIP-ALL-ROWS | BDA-ECC-ROUNDTRIP / inferred | [BankedDataArray/design&#95;&#95;functional-points-banked-data-array.md&#35;BDA-FP-008;BankedDataArray/DCacheEccDetect.sv lines 10-41;BankedDataArray/BankedDataArray.sv lines 3381-3392,4406-4460;BankedDataArray/BankedDataArray.scala lines 277-323](../../BankedDataArray/design__functional-points-banked-data-array.md#BDA-FP-008%3BBankedDataArray%2FDCacheEccDetect.sv%20lines%2010-41%3BBankedDataArray%2FBankedDataArray.sv%20lines%203381-3392%2C4406-4460%3BBankedDataArray%2FBankedDataArray.scala%20lines%20277-323) | active | [C34](#case-34), [C44](#case-44) | PASS: 2 |
| S-ECC-ROUNDTRIP-PATTERN | BDA-ECC-ROUNDTRIP / inferred | [BankedDataArray/design&#95;&#95;functional-points-banked-data-array.md&#35;BDA-FP-008;BankedDataArray/DCacheEccDetect.sv lines 10-41;BankedDataArray/BankedDataArray.sv lines 3381-3392,4406-4460;BankedDataArray/BankedDataArray.scala lines 277-323](../../BankedDataArray/design__functional-points-banked-data-array.md#BDA-FP-008%3BBankedDataArray%2FDCacheEccDetect.sv%20lines%2010-41%3BBankedDataArray%2FBankedDataArray.sv%20lines%203381-3392%2C4406-4460%3BBankedDataArray%2FBankedDataArray.scala%20lines%20277-323) | active | [C6](#case-6), [C19](#case-19), [C35](#case-35) | PASS: 3 |
| S-INIT-INFLIGHT-RESET | BDA-INIT / open | [BankedDataArray/BankedDataArray.sv lines 47-48,3346,5709-5778,6487-6520;BankedDataArray/BankedDataArray.scala lines 114-123,181-193;BankedDataArray/SRAMTemplate&#95;246.sv lines 95-104;BankedDataArray/array&#95;256x88.sv lines 70-76;BankedDataArray/verification&#95;&#95;banked-data-array-20261024.md&#35;4](../../BankedDataArray/BankedDataArray.sv%20lines%2047-48%2C3346%2C5709-5778%2C6487-6520%3BBankedDataArray/BankedDataArray.scala%20lines%20114-123%2C181-193%3BBankedDataArray/SRAMTemplate_246.sv%20lines%2095-104%3BBankedDataArray/array_256x88.sv%20lines%2070-76%3BBankedDataArray/verification__banked-data-array-20261024.md#4) | deferred / 独立资料未定义在途复位取消/保持范围及未复位寄存器初值（OBS-RESET）；当前只把复位作为环境初始化。 | No matching call-phase candidates recorded | — |
| S-INIT-PRIMED-NONPRIMED | BDA-INIT / open | [BankedDataArray/BankedDataArray.sv lines 47-48,3346,5709-5778,6487-6520;BankedDataArray/BankedDataArray.scala lines 114-123,181-193;BankedDataArray/SRAMTemplate&#95;246.sv lines 95-104;BankedDataArray/array&#95;256x88.sv lines 70-76;BankedDataArray/verification&#95;&#95;banked-data-array-20261024.md&#35;4](../../BankedDataArray/BankedDataArray.sv%20lines%2047-48%2C3346%2C5709-5778%2C6487-6520%3BBankedDataArray/BankedDataArray.scala%20lines%20114-123%2C181-193%3BBankedDataArray/SRAMTemplate_246.sv%20lines%2095-104%3BBankedDataArray/array_256x88.sv%20lines%2070-76%3BBankedDataArray/verification__banked-data-array-20261024.md#4) | active | [C7](#case-7) | PASS: 1 |
| S-LINE-CTRL-ATYPICAL | BDA-LINE-CTRL / open | [BankedDataArray/design&#95;&#95;functional-points-banked-data-array.md&#35;BDA-FP-005;BankedDataArray/BankedDataArray.sv lines 73-80,2161-2176,5512-5615,9544-9577](../../BankedDataArray/design__functional-points-banked-data-array.md#BDA-FP-005%3BBankedDataArray%2FBankedDataArray.sv%20lines%2073-80%2C2161-2176%2C5512-5615%2C9544-9577) | deferred / 非典型控制组合及无对应 readline 的 can&#95;resp 语义未由独立合同定义（OBS-READLINE-CTRL）。 | No matching call-phase candidates recorded | — |
| S-LINE-CTRL-TYPICAL | BDA-LINE-CTRL / open | [BankedDataArray/design&#95;&#95;functional-points-banked-data-array.md&#35;BDA-FP-005;BankedDataArray/BankedDataArray.sv lines 73-80,2161-2176,5512-5615,9544-9577](../../BankedDataArray/design__functional-points-banked-data-array.md#BDA-FP-005%3BBankedDataArray%2FBankedDataArray.sv%20lines%2073-80%2C2161-2176%2C5512-5615%2C9544-9577) | active | [C12](#case-12), [C19](#case-19) | PASS: 2 |
| S-LINE-DATA-RMASK | BDA-LINE-DATA / inferred | [BankedDataArray/design&#95;&#95;functional-points-banked-data-array.md&#35;BDA-FP-005;BankedDataArray/BankedDataArray.sv lines 73-80,1134-1145,2096,2161-2176,5410-5411,5512-5615,9263-9270,9544-9577;BankedDataArray/BankedDataArray.scala lines 277-290,934-966](../../BankedDataArray/design__functional-points-banked-data-array.md#BDA-FP-005%3BBankedDataArray%2FBankedDataArray.sv%20lines%2073-80%2C1134-1145%2C2096%2C2161-2176%2C5410-5411%2C5512-5615%2C9263-9270%2C9544-9577%3BBankedDataArray%2FBankedDataArray.scala%20lines%20277-290%2C934-966) | active | [C11](#case-11), [C19](#case-19), [C36](#case-36) | PASS: 3 |
| S-LINE-DATA-RMASK-ZERO | BDA-LINE-DATA / inferred | [BankedDataArray/design&#95;&#95;functional-points-banked-data-array.md&#35;BDA-FP-005;BankedDataArray/BankedDataArray.sv lines 73-80,1134-1145,2096,2161-2176,5410-5411,5512-5615,9263-9270,9544-9577;BankedDataArray/BankedDataArray.scala lines 277-290,934-966](../../BankedDataArray/design__functional-points-banked-data-array.md#BDA-FP-005%3BBankedDataArray%2FBankedDataArray.sv%20lines%2073-80%2C1134-1145%2C2096%2C2161-2176%2C5410-5411%2C5512-5615%2C9263-9270%2C9544-9577%3BBankedDataArray%2FBankedDataArray.scala%20lines%20277-290%2C934-966) | deferred / 独立资料未定义 rmask=0 的输出与读使能含义。 | No matching call-phase candidates recorded | — |
| S-LINE-DATA-WAY | BDA-LINE-DATA / inferred | [BankedDataArray/design&#95;&#95;functional-points-banked-data-array.md&#35;BDA-FP-005;BankedDataArray/BankedDataArray.sv lines 73-80,1134-1145,2096,2161-2176,5410-5411,5512-5615,9263-9270,9544-9577;BankedDataArray/BankedDataArray.scala lines 277-290,934-966](../../BankedDataArray/design__functional-points-banked-data-array.md#BDA-FP-005%3BBankedDataArray%2FBankedDataArray.sv%20lines%2073-80%2C1134-1145%2C2096%2C2161-2176%2C5410-5411%2C5512-5615%2C9263-9270%2C9544-9577%3BBankedDataArray%2FBankedDataArray.scala%20lines%20277-290%2C934-966) | active | [C12](#case-12) | PASS: 1 |
| S-MBIST-DFT-SCOPE | BDA-MBIST-DFT / open | [BankedDataArray/BankedDataArray.sv lines 375-609;BankedDataArray/BankedDataArray.scala line 699;BankedDataArray/MbistPipeDCacheData.sv lines 46-79;BankedDataArray/verification&#95;&#95;banked-data-array-20261024.md&#35;3](../../BankedDataArray/BankedDataArray.sv%20lines%20375-609%3BBankedDataArray/BankedDataArray.scala%20line%20699%3BBankedDataArray/MbistPipeDCacheData.sv%20lines%2046-79%3BBankedDataArray/verification__banked-data-array-20261024.md#3) | deferred / MBIST/DFT 与存储宏侧带功能合同缺失，范围未确认（OBS-MBIST）。 | No matching call-phase candidates recorded | — |
| S-PSEUDO-INJECT | BDA-PSEUDO / open | [BankedDataArray/design&#95;&#95;functional-points-banked-data-array.md&#35;BDA-FP-008;BankedDataArray/BankedDataArray.sv lines 46-610,339-374](../../BankedDataArray/design__functional-points-banked-data-array.md#BDA-FP-008%3BBankedDataArray%2FBankedDataArray.sv%20lines%2046-610%2C339-374) | deferred / 生成顶层无 io&#95;pseudo&#95;error&#95;0&#95;mask/valid 与 read&#95;error&#95;delayed&#95;&#42; 端口（OBS-PSEUDO）；需求与 RTL 冲突待用户确认。 | No matching call-phase candidates recorded | — |
| S-READ-ADDRDUP-HALF | BDA-READ-ADDRDUP / open | [BankedDataArray/design&#95;&#95;functional-points-banked-data-array.md&#35;BDA-FP-001;BankedDataArray/BankedDataArray.sv lines 1276-1341,1815-2096;BankedDataArray/DCacheWrapper.scala lines 1094,1332-1362](../../BankedDataArray/design__functional-points-banked-data-array.md#BDA-FP-001%3BBankedDataArray%2FBankedDataArray.sv%20lines%201276-1341%2C1815-2096%3BBankedDataArray%2FDCacheWrapper.scala%20lines%201094%2C1332-1362) | deferred / 精确 set hash 与 addr&#95;dup 生产者合法域未提供；任意改变 addr&#95;dup 可能制造非法探针。 | No matching call-phase candidates recorded | — |
| S-READ-ADDRDUP-HASH | BDA-READ-ADDRDUP / open | [BankedDataArray/design&#95;&#95;functional-points-banked-data-array.md&#35;BDA-FP-001;BankedDataArray/BankedDataArray.sv lines 1276-1341,1815-2096;BankedDataArray/DCacheWrapper.scala lines 1094,1332-1362](../../BankedDataArray/design__functional-points-banked-data-array.md#BDA-FP-001%3BBankedDataArray%2FBankedDataArray.sv%20lines%201276-1341%2C1815-2096%3BBankedDataArray%2FDCacheWrapper.scala%20lines%201094%2C1332-1362) | deferred / hashBitPairs 定义不在工作区，仅有 RTL 推断，不能标 confirmed。 | No matching call-phase candidates recorded | — |
| S-READ-HOLD-OVERLAP | BDA-READ-HOLD / open | [BankedDataArray/design&#95;&#95;functional-points-banked-data-array.md&#35;BDA-FP-001;BankedDataArray/BankedDataArray.sv lines 1276-1341,4390-4405,6535-6555](../../BankedDataArray/design__functional-points-banked-data-array.md#BDA-FP-001%3BBankedDataArray%2FBankedDataArray.sv%20lines%201276-1341%2C4390-4405%2C6535-6555) | deferred / 跨端口共享 bank 更新与未置位槽位观察责任未确认。 | No matching call-phase candidates recorded | — |
| S-READ-HOLD-UNSELECTED | BDA-READ-HOLD / open | [BankedDataArray/design&#95;&#95;functional-points-banked-data-array.md&#35;BDA-FP-001;BankedDataArray/BankedDataArray.sv lines 1276-1341,4390-4405,6535-6555](../../BankedDataArray/design__functional-points-banked-data-array.md#BDA-FP-001%3BBankedDataArray%2FBankedDataArray.sv%20lines%201276-1341%2C4390-4405%2C6535-6555) | deferred / 共享 bank 保持语义未由独立合同定义；当前只记录实际值，不以 RTL 值作确定期望。 | No matching call-phase candidates recorded | — |
| S-READ-WAY-EACH | BDA-READ-WAY / inferred | [BankedDataArray/design&#95;&#95;functional-points-banked-data-array.md&#35;BDA-FP-001;BankedDataArray/BankedDataArray.sv lines 1276-1341,1434-1449;BankedDataArray/BankedDataArray.scala lines 277-290](../../BankedDataArray/design__functional-points-banked-data-array.md#BDA-FP-001%3BBankedDataArray%2FBankedDataArray.sv%20lines%201276-1341%2C1434-1449%3BBankedDataArray%2FBankedDataArray.scala%20lines%20277-290) | active | [C9](#case-9) | PASS: 1 |
| S-READ-WINDOW-BASE | BDA-READ-WINDOW / inferred | [BankedDataArray/design&#95;&#95;functional-points-banked-data-array.md&#35;BDA-FP-001;BankedDataArray/BankedDataArray.sv lines 1276-1341,1434-1449,1815-2096,4390-4405,6535-6555,7303-7365](../../BankedDataArray/design__functional-points-banked-data-array.md#BDA-FP-001%3BBankedDataArray%2FBankedDataArray.sv%20lines%201276-1341%2C1434-1449%2C1815-2096%2C4390-4405%2C6535-6555%2C7303-7365) | active | [C10](#case-10), [C18](#case-18), [C37](#case-37) | PASS: 3 |
| S-READ-WINDOW-PARALLEL | BDA-READ-WINDOW / inferred | [BankedDataArray/design&#95;&#95;functional-points-banked-data-array.md&#35;BDA-FP-001;BankedDataArray/BankedDataArray.sv lines 1276-1341,1434-1449,1815-2096,4390-4405,6535-6555,7303-7365](../../BankedDataArray/design__functional-points-banked-data-array.md#BDA-FP-001%3BBankedDataArray%2FBankedDataArray.sv%20lines%201276-1341%2C1434-1449%2C1815-2096%2C4390-4405%2C6535-6555%2C7303-7365) | active | [C8](#case-8), [C38](#case-38) | PASS: 2 |
| S-WRITE-BACKPRESSURE | BDA-WRITE-TIMING / inferred | [BankedDataArray/design&#95;&#95;functional-points-banked-data-array.md&#35;BDA-FP-004;BankedDataArray/BankedDataArray.sv lines 3346-3400,4230-4246](../../BankedDataArray/design__functional-points-banked-data-array.md#BDA-FP-004%3BBankedDataArray%2FBankedDataArray.sv%20lines%203346-3400%2C4230-4246) | out-of-domain / 生成顶层无写 ready 端口，无法在本层观察写反压；由 MainPipe/接口合同承接（OBS-WRITE-READY）。 | No matching call-phase candidates recorded | — |
| S-WRITE-GATE-COMBINED | BDA-WRITE-GATE / inferred | [BankedDataArray/design&#95;&#95;functional-points-banked-data-array.md&#35;BDA-FP-003;BankedDataArray/BankedDataArray.sv lines 3346-3400,4230-4246,6535-6545;BankedDataArray/BankedDataArray.scala lines 722-728,968-982](../../BankedDataArray/design__functional-points-banked-data-array.md#BDA-FP-003%3BBankedDataArray%2FBankedDataArray.sv%20lines%203346-3400%2C4230-4246%2C6535-6545%3BBankedDataArray%2FBankedDataArray.scala%20lines%20722-728%2C968-982) | active | [C15](#case-15), [C16](#case-16), [C18](#case-18) | PASS: 3 |
| S-WRITE-GATE-UNALIGNED | BDA-WRITE-GATE / inferred | [BankedDataArray/design&#95;&#95;functional-points-banked-data-array.md&#35;BDA-FP-003;BankedDataArray/BankedDataArray.sv lines 3346-3400,4230-4246,6535-6545;BankedDataArray/BankedDataArray.scala lines 722-728,968-982](../../BankedDataArray/design__functional-points-banked-data-array.md#BDA-FP-003%3BBankedDataArray%2FBankedDataArray.sv%20lines%203346-3400%2C4230-4246%2C6535-6545%3BBankedDataArray%2FBankedDataArray.scala%20lines%20722-728%2C968-982) | deferred / write&#95;dup valid 与主写 valid 对齐前提未确认；错拍激励可能为非法探针，不能作为正常功能反例。 | No matching call-phase candidates recorded | — |
| S-WRITE-INDEP-ISOLATION | BDA-WRITE-INDEP / inferred | [BankedDataArray/design&#95;&#95;functional-points-banked-data-array.md&#35;BDA-FP-002;BankedDataArray/BankedDataArray.sv lines 3346-3400,6535-6545;BankedDataArray/BankedDataArray.scala lines 722-728](../../BankedDataArray/design__functional-points-banked-data-array.md#BDA-FP-002%3BBankedDataArray%2FBankedDataArray.sv%20lines%203346-3400%2C6535-6545%3BBankedDataArray%2FBankedDataArray.scala%20lines%20722-728) | active | [C17](#case-17) | PASS: 1 |
| S-WRITE-INDEP-MATRIX | BDA-WRITE-INDEP / inferred | [BankedDataArray/design&#95;&#95;functional-points-banked-data-array.md&#35;BDA-FP-002;BankedDataArray/BankedDataArray.sv lines 3346-3400,6535-6545;BankedDataArray/BankedDataArray.scala lines 722-728](../../BankedDataArray/design__functional-points-banked-data-array.md#BDA-FP-002%3BBankedDataArray%2FBankedDataArray.sv%20lines%203346-3400%2C6535-6545%3BBankedDataArray%2FBankedDataArray.scala%20lines%20722-728) | active | [C45](#case-45) | PASS: 1 |
| S-WRITE-TIMING-COMMIT | BDA-WRITE-TIMING / inferred | [BankedDataArray/design&#95;&#95;functional-points-banked-data-array.md&#35;BDA-FP-004;BankedDataArray/BankedDataArray.sv lines 3346-3400,4230-4246](../../BankedDataArray/design__functional-points-banked-data-array.md#BDA-FP-004%3BBankedDataArray%2FBankedDataArray.sv%20lines%203346-3400%2C4230-4246) | active | [C14](#case-14) | PASS: 1 |
| S-WRITE-TIMING-SAMECYCLE | BDA-WRITE-TIMING / inferred | [BankedDataArray/design&#95;&#95;functional-points-banked-data-array.md&#35;BDA-FP-004;BankedDataArray/BankedDataArray.sv lines 3346-3400,4230-4246](../../BankedDataArray/design__functional-points-banked-data-array.md#BDA-FP-004%3BBankedDataArray%2FBankedDataArray.sv%20lines%203346-3400%2C4230-4246) | active | [C46](#case-46) | PASS: 1 |

### Bug / issue records

Failed case count: 0. Current-run issue record count: 0. Independent root-cause count: not established. Each current failure needs its own CASE report.

### Detailed cases

Look up the exact nodeid in [cases.json](../results/20261225T130310Z-474721eb/cases.json) for full phase fields, capture text and truncation counts. Scenario tags refer to the planned contracts above. Implementation status, accepted stimulus, actual comparisons and per-UID completion are not established by this run receipt. Captured messages are not parsed into comparisons, completion or effective seed evidence. Waveform links do not prove analysis or continued file availability.

<a id="case-1"></a>

<details><summary>C1 · PASS · tests/test&#95;api&#95;contract&#95;selftest.py::test&#95;env&#95;api&#95;rejects&#95;misuse&#95;before&#95;clock</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 844146; effective native seed: not proved by receipt.
- Native DUT: class: DUTBankedDataArray; source: /home/piyan/XS/workspace/output/task-000006/workspace/ut&#95;project/dut/BankedDataArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.6035594760905951 | not recorded |
| call | passed | 0.0006944579072296619 | not recorded |
| teardown | passed | 0.5911765608470887 | not recorded |

</details>

<a id="case-2"></a>

<details><summary>C2 · PASS · tests/test&#95;api&#95;contract&#95;selftest.py::test&#95;env&#95;api&#95;requires&#95;started&#95;environment</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 844146; effective native seed: not proved by receipt.
- Native DUT: class: DUTBankedDataArray; source: /home/piyan/XS/workspace/output/task-000006/workspace/ut&#95;project/dut/BankedDataArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.4771007429808378 | not recorded |
| call | passed | 0.007718457840383053 | not recorded |
| teardown | passed | 0.552056510001421 | not recorded |

</details>

<a id="case-3"></a>

<details><summary>C3 · PASS · tests/test&#95;api&#95;contract&#95;selftest.py::test&#95;response&#95;records&#95;validate&#95;domain</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00012347404845058918 | not recorded |
| call | passed | 0.00021962798200547695 | not recorded |
| teardown | passed | 0.00011437106877565384 | not recorded |

</details>

<a id="case-4"></a>

<details><summary>C4 · PASS · tests/test&#95;api&#95;contract&#95;selftest.py::test&#95;transaction&#95;legal&#95;domain&#95;rejected</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00016744202002882957 | not recorded |
| call | passed | 0.0003806769382208586 | not recorded |
| teardown | passed | 0.00013064290396869183 | not recorded |

</details>

<a id="case-5"></a>

<details><summary>C5 · PASS · tests/test&#95;api&#95;contract&#95;selftest.py::test&#95;transaction&#95;unknown&#95;and&#95;missing&#95;fields&#95;rejected</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00048459391109645367 | not recorded |
| call | passed | 0.000356131000444293 | not recorded |
| teardown | passed | 0.00027834787033498287 | not recorded |

</details>

<a id="case-6"></a>

<details><summary>C6 · PASS · tests/test&#95;basic&#95;api.py::test&#95;api&#95;ecc&#95;roundtrip&#95;patterns</summary>

- selftest: false; roles: api; scenario tags: S-ECC-LOAD-FLAGS-CLEAN, S-ECC-ROUNDTRIP-PATTERN
- declared_native_seed: 844146; effective native seed: not proved by receipt.
- Native DUT: class: DUTBankedDataArray; source: /home/piyan/XS/workspace/output/task-000006/workspace/ut&#95;project/dut/BankedDataArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.515073373913765 | not recorded |
| call | passed | 0.41897076880559325 | not recorded |
| teardown | passed | 0.5179879509378225 | not recorded |

</details>

<a id="case-7"></a>

<details><summary>C7 · PASS · tests/test&#95;basic&#95;api.py::test&#95;api&#95;init&#95;primed&#95;and&#95;unprimed</summary>

- selftest: false; roles: api; scenario tags: S-INIT-PRIMED-NONPRIMED
- declared_native_seed: 844146; effective native seed: not proved by receipt.
- Native DUT: class: DUTBankedDataArray; source: /home/piyan/XS/workspace/output/task-000006/workspace/ut&#95;project/dut/BankedDataArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.41110970498993993 | not recorded |
| call | passed | 0.05850965902209282 | not recorded |
| teardown | passed | 0.6166484318673611 | not recorded |

</details>

<a id="case-8"></a>

<details><summary>C8 · PASS · tests/test&#95;basic&#95;api.py::test&#95;api&#95;read&#95;parallel&#95;ports</summary>

- selftest: false; roles: api; scenario tags: S-READ-WINDOW-PARALLEL
- declared_native_seed: 844146; effective native seed: not proved by receipt.
- Native DUT: class: DUTBankedDataArray; source: /home/piyan/XS/workspace/output/task-000006/workspace/ut&#95;project/dut/BankedDataArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.4889703569933772 | not recorded |
| call | passed | 0.08266626903787255 | not recorded |
| teardown | passed | 0.5458126158919185 | not recorded |

</details>

<a id="case-9"></a>

<details><summary>C9 · PASS · tests/test&#95;basic&#95;api.py::test&#95;api&#95;read&#95;way&#95;select</summary>

- selftest: false; roles: api; scenario tags: S-READ-WAY-EACH
- declared_native_seed: 844146; effective native seed: not proved by receipt.
- Native DUT: class: DUTBankedDataArray; source: /home/piyan/XS/workspace/output/task-000006/workspace/ut&#95;project/dut/BankedDataArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.432884702924639 | not recorded |
| call | passed | 0.22190918284468353 | not recorded |
| teardown | passed | 1.0846629638690501 | not recorded |

</details>

<a id="case-10"></a>

<details><summary>C10 · PASS · tests/test&#95;basic&#95;api.py::test&#95;api&#95;read&#95;window&#95;base&#95;and&#95;mask</summary>

- selftest: false; roles: api; scenario tags: S-READ-WINDOW-BASE
- declared_native_seed: 844146; effective native seed: not proved by receipt.
- Native DUT: class: DUTBankedDataArray; source: /home/piyan/XS/workspace/output/task-000006/workspace/ut&#95;project/dut/BankedDataArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.4288614729885012 | not recorded |
| call | passed | 0.15400801110081375 | not recorded |
| teardown | passed | 0.6247995470184833 | not recorded |

</details>

<a id="case-11"></a>

<details><summary>C11 · PASS · tests/test&#95;basic&#95;api.py::test&#95;api&#95;readline&#95;rmask&#95;partial</summary>

- selftest: false; roles: api; scenario tags: S-LINE-DATA-RMASK
- declared_native_seed: 844146; effective native seed: not proved by receipt.
- Native DUT: class: DUTBankedDataArray; source: /home/piyan/XS/workspace/output/task-000006/workspace/ut&#95;project/dut/BankedDataArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.40481918305158615 | not recorded |
| call | passed | 0.12246909900568426 | not recorded |
| teardown | passed | 0.499161581043154 | not recorded |

</details>

<a id="case-12"></a>

<details><summary>C12 · PASS · tests/test&#95;basic&#95;api.py::test&#95;api&#95;readline&#95;typical&#95;and&#95;way</summary>

- selftest: false; roles: api; scenario tags: S-ECC-LINE-CLEAN, S-LINE-CTRL-TYPICAL, S-LINE-DATA-WAY
- declared_native_seed: 844146; effective native seed: not proved by receipt.
- Native DUT: class: DUTBankedDataArray; source: /home/piyan/XS/workspace/output/task-000006/workspace/ut&#95;project/dut/BankedDataArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.5272154398262501 | not recorded |
| call | passed | 0.18442633817903697 | not recorded |
| teardown | passed | 0.5025473420973867 | not recorded |

</details>

<a id="case-13"></a>

<details><summary>C13 · PASS · tests/test&#95;basic&#95;api.py::test&#95;api&#95;readline&#95;write&#95;block</summary>

- selftest: false; roles: api; scenario tags: S-CONFLICT-WR-LINE
- declared_native_seed: 844146; effective native seed: not proved by receipt.
- Native DUT: class: DUTBankedDataArray; source: /home/piyan/XS/workspace/output/task-000006/workspace/ut&#95;project/dut/BankedDataArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.4058412679005414 | not recorded |
| call | passed | 0.07222369383089244 | not recorded |
| teardown | passed | 0.5560194379650056 | not recorded |

</details>

<a id="case-14"></a>

<details><summary>C14 · PASS · tests/test&#95;basic&#95;api.py::test&#95;api&#95;write&#95;commit&#95;blocks&#95;overlap&#95;read</summary>

- selftest: false; roles: api; scenario tags: S-CONFLICT-WR-READ, S-WRITE-TIMING-COMMIT
- declared_native_seed: 844146; effective native seed: not proved by receipt.
- Native DUT: class: DUTBankedDataArray; source: /home/piyan/XS/workspace/output/task-000006/workspace/ut&#95;project/dut/BankedDataArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.4662111969664693 | not recorded |
| call | passed | 0.15165387699380517 | not recorded |
| teardown | passed | 0.6430652199778706 | not recorded |

</details>

<a id="case-15"></a>

<details><summary>C15 · PASS · tests/test&#95;basic&#95;api.py::test&#95;api&#95;write&#95;gate&#95;combined</summary>

- selftest: false; roles: api; scenario tags: S-WRITE-GATE-COMBINED
- declared_native_seed: 844146; effective native seed: not proved by receipt.
- Native DUT: class: DUTBankedDataArray; source: /home/piyan/XS/workspace/output/task-000006/workspace/ut&#95;project/dut/BankedDataArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.4048477679025382 | not recorded |
| call | passed | 0.09785327990539372 | not recorded |
| teardown | passed | 0.5416574950795621 | not recorded |

</details>

<a id="case-16"></a>

<details><summary>C16 · PASS · tests/test&#95;basic&#95;api.py::test&#95;api&#95;write&#95;gate&#95;mask&#95;cross</summary>

- selftest: false; roles: api; scenario tags: S-WRITE-GATE-COMBINED
- declared_native_seed: 844146; effective native seed: not proved by receipt.
- Native DUT: class: DUTBankedDataArray; source: /home/piyan/XS/workspace/output/task-000006/workspace/ut&#95;project/dut/BankedDataArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.4046405339613557 | not recorded |
| call | passed | 0.5876286309212446 | not recorded |
| teardown | passed | 0.5508595970459282 | not recorded |

</details>

<a id="case-17"></a>

<details><summary>C17 · PASS · tests/test&#95;basic&#95;api.py::test&#95;api&#95;write&#95;read&#95;isolation</summary>

- selftest: false; roles: api; scenario tags: S-WRITE-INDEP-ISOLATION
- declared_native_seed: 844146; effective native seed: not proved by receipt.
- Native DUT: class: DUTBankedDataArray; source: /home/piyan/XS/workspace/output/task-000006/workspace/ut&#95;project/dut/BankedDataArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.4069821669254452 | not recorded |
| call | passed | 0.12420640094205737 | not recorded |
| teardown | passed | 0.6179431250784546 | not recorded |

</details>

<a id="case-18"></a>

<details><summary>C18 · PASS · tests/test&#95;coverage&#95;closure.py::test&#95;low&#95;address&#95;field&#95;toggle&#95;closure</summary>

- selftest: false; roles: —; scenario tags: S-CONFLICT-WR-READ, S-READ-WINDOW-BASE, S-WRITE-GATE-COMBINED
- declared_native_seed: 844146; effective native seed: not proved by receipt.
- Native DUT: class: DUTBankedDataArray; source: /home/piyan/XS/workspace/output/task-000006/workspace/ut&#95;project/dut/BankedDataArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.45171387516893446 | not recorded |
| call | passed | 0.7710618309210986 | not recorded |
| teardown | passed | 0.5262195048853755 | not recorded |

</details>

<a id="case-19"></a>

<details><summary>C19 · PASS · tests/test&#95;coverage&#95;closure.py::test&#95;readline&#95;codeword&#95;pattern&#95;toggle&#95;closure</summary>

- selftest: false; roles: —; scenario tags: S-ECC-ROUNDTRIP-PATTERN, S-LINE-CTRL-TYPICAL, S-LINE-DATA-RMASK
- declared_native_seed: 844146; effective native seed: not proved by receipt.
- Native DUT: class: DUTBankedDataArray; source: /home/piyan/XS/workspace/output/task-000006/workspace/ut&#95;project/dut/BankedDataArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.39904656121507287 | not recorded |
| call | passed | 2.2859414049889892 | not recorded |
| teardown | passed | 4.861054529901594 | not recorded |

</details>

<a id="case-20"></a>

<details><summary>C20 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;blocked&#95;read&#95;and&#95;recovery</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 844146; effective native seed: not proved by receipt.
- Native DUT: class: DUTBankedDataArray; source: /home/piyan/XS/workspace/output/task-000006/workspace/ut&#95;project/dut/BankedDataArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.47746035479940474 | not recorded |
| call | passed | 0.03341359505429864 | not recorded |
| teardown | passed | 0.5444294170010835 | not recorded |

</details>

<a id="case-21"></a>

<details><summary>C21 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;bundle&#95;contract&#95;negative&#95;controls</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 844146; effective native seed: not proved by receipt.
- Native DUT: class: DUTBankedDataArray; source: /home/piyan/XS/workspace/output/task-000006/workspace/ut&#95;project/dut/BankedDataArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.4705790779553354 | not recorded |
| call | passed | 0.0065835879649966955 | not recorded |
| teardown | passed | 0.5014753509312868 | not recorded |

</details>

<a id="case-22"></a>

<details><summary>C22 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;checker&#95;rejects&#95;wrong&#95;expected</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 844146; effective native seed: not proved by receipt.
- Native DUT: class: DUTBankedDataArray; source: /home/piyan/XS/workspace/output/task-000006/workspace/ut&#95;project/dut/BankedDataArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.40531926904805005 | not recorded |
| call | passed | 0.06312706018798053 | not recorded |
| teardown | passed | 0.5392667409032583 | not recorded |

</details>

<a id="case-23"></a>

<details><summary>C23 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;duplicate&#95;driver&#95;claim&#95;rejected</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 844146; effective native seed: not proved by receipt.
- Native DUT: class: DUTBankedDataArray; source: /home/piyan/XS/workspace/output/task-000006/workspace/ut&#95;project/dut/BankedDataArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.40909136505797505 | not recorded |
| call | passed | 0.0006619440391659737 | not recorded |
| teardown | passed | 0.5638185520656407 | not recorded |

</details>

<a id="case-24"></a>

<details><summary>C24 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;finish&#95;rejects&#95;unobserved&#95;response</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 844146; effective native seed: not proved by receipt.
- Native DUT: class: DUTBankedDataArray; source: /home/piyan/XS/workspace/output/task-000006/workspace/ut&#95;project/dut/BankedDataArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.4335245839320123 | not recorded |
| call | passed | 0.03611269989050925 | not recorded |
| teardown | passed | 0.5345902659464628 | not recorded |

</details>

<a id="case-25"></a>

<details><summary>C25 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;readline&#95;positive</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 844146; effective native seed: not proved by receipt.
- Native DUT: class: DUTBankedDataArray; source: /home/piyan/XS/workspace/output/task-000006/workspace/ut&#95;project/dut/BankedDataArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.4050502360332757 | not recorded |
| call | passed | 0.04722845205105841 | not recorded |
| teardown | passed | 0.5840370100922883 | not recorded |

</details>

<a id="case-26"></a>

<details><summary>C26 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;write&#95;read&#95;positive</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 844146; effective native seed: not proved by receipt.
- Native DUT: class: DUTBankedDataArray; source: /home/piyan/XS/workspace/output/task-000006/workspace/ut&#95;project/dut/BankedDataArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.40322501002810895 | not recorded |
| call | passed | 0.04948217188939452 | not recorded |
| teardown | passed | 0.5059001001063734 | not recorded |

</details>

<a id="case-27"></a>

<details><summary>C27 · PASS · tests/test&#95;fixture&#95;selftest.py::test&#95;native&#95;dut&#95;fixture&#95;lifecycle</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 844146; effective native seed: not proved by receipt.
- Native DUT: class: DUTBankedDataArray; source: /home/piyan/XS/workspace/output/task-000006/workspace/ut&#95;project/dut/BankedDataArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.40161516005173326 | not recorded |
| call | passed | 0.0008215918205678463 | not recorded |
| teardown | passed | 0.5443089830223471 | not recorded |

</details>

<a id="case-28"></a>

<details><summary>C28 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;conflict&#95;line&#95;detect</summary>

- selftest: false; roles: random; scenario tags: S-CONFLICT-LINE-DETECT
- declared_native_seed: 844146; effective native seed: not proved by receipt.
- Native DUT: class: DUTBankedDataArray; source: /home/piyan/XS/workspace/output/task-000006/workspace/ut&#95;project/dut/BankedDataArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.40355242299847305 | not recorded |
| call | passed | 0.22996868193149567 | not recorded |
| teardown | passed | 5.497747296001762 | not recorded |

</details>

<a id="case-29"></a>

<details><summary>C29 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;conflict&#95;line&#95;noconflict</summary>

- selftest: false; roles: random; scenario tags: S-CONFLICT-LINE-NOCONFLICT
- declared_native_seed: 844146; effective native seed: not proved by receipt.
- Native DUT: class: DUTBankedDataArray; source: /home/piyan/XS/workspace/output/task-000006/workspace/ut&#95;project/dut/BankedDataArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.41196655901148915 | not recorded |
| call | passed | 0.30277252406813204 | not recorded |
| teardown | passed | 0.5269109748769552 | not recorded |

</details>

<a id="case-30"></a>

<details><summary>C30 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;conflict&#95;rr&#95;detect</summary>

- selftest: false; roles: random; scenario tags: S-CONFLICT-RR-DETECT
- declared_native_seed: 844146; effective native seed: not proved by receipt.
- Native DUT: class: DUTBankedDataArray; source: /home/piyan/XS/workspace/output/task-000006/workspace/ut&#95;project/dut/BankedDataArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.4564684140495956 | not recorded |
| call | passed | 0.2353279299568385 | not recorded |
| teardown | passed | 0.5246980970259756 | not recorded |

</details>

<a id="case-31"></a>

<details><summary>C31 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;conflict&#95;rr&#95;noconflict</summary>

- selftest: false; roles: random; scenario tags: S-CONFLICT-RR-NOCONFLICT
- declared_native_seed: 844146; effective native seed: not proved by receipt.
- Native DUT: class: DUTBankedDataArray; source: /home/piyan/XS/workspace/output/task-000006/workspace/ut&#95;project/dut/BankedDataArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.4038615741301328 | not recorded |
| call | passed | 0.2541021038778126 | not recorded |
| teardown | passed | 0.5198112330399454 | not recorded |

</details>

<a id="case-32"></a>

<details><summary>C32 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;conflict&#95;wr&#95;line</summary>

- selftest: false; roles: random; scenario tags: S-CONFLICT-WR-LINE
- declared_native_seed: 844146; effective native seed: not proved by receipt.
- Native DUT: class: DUTBankedDataArray; source: /home/piyan/XS/workspace/output/task-000006/workspace/ut&#95;project/dut/BankedDataArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.4031339280772954 | not recorded |
| call | passed | 0.243209628155455 | not recorded |
| teardown | passed | 0.5677507829386741 | not recorded |

</details>

<a id="case-33"></a>

<details><summary>C33 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;conflict&#95;wr&#95;read</summary>

- selftest: false; roles: random; scenario tags: S-CONFLICT-WR-READ
- declared_native_seed: 844146; effective native seed: not proved by receipt.
- Native DUT: class: DUTBankedDataArray; source: /home/piyan/XS/workspace/output/task-000006/workspace/ut&#95;project/dut/BankedDataArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.41187227005138993 | not recorded |
| call | passed | 0.1977881328202784 | not recorded |
| teardown | passed | 0.5064803399145603 | not recorded |

</details>

<a id="case-34"></a>

<details><summary>C34 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;ecc&#95;roundtrip&#95;all&#95;rows</summary>

- selftest: false; roles: random; scenario tags: S-ECC-ROUNDTRIP-ALL-ROWS
- declared_native_seed: 844146; effective native seed: not proved by receipt.
- Native DUT: class: DUTBankedDataArray; source: /home/piyan/XS/workspace/output/task-000006/workspace/ut&#95;project/dut/BankedDataArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.40575921488925815 | not recorded |
| call | passed | 0.9442050780635327 | not recorded |
| teardown | passed | 0.5631449080538005 | not recorded |

</details>

<a id="case-35"></a>

<details><summary>C35 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;ecc&#95;roundtrip&#95;patterns</summary>

- selftest: false; roles: random; scenario tags: S-ECC-ROUNDTRIP-PATTERN
- declared_native_seed: 844146; effective native seed: not proved by receipt.
- Native DUT: class: DUTBankedDataArray; source: /home/piyan/XS/workspace/output/task-000006/workspace/ut&#95;project/dut/BankedDataArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.46500917081721127 | not recorded |
| call | passed | 0.2716635651886463 | not recorded |
| teardown | passed | 0.5698896099347621 | not recorded |

</details>

<a id="case-36"></a>

<details><summary>C36 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;line&#95;data&#95;rmask</summary>

- selftest: false; roles: random; scenario tags: S-LINE-DATA-RMASK
- declared_native_seed: 844146; effective native seed: not proved by receipt.
- Native DUT: class: DUTBankedDataArray; source: /home/piyan/XS/workspace/output/task-000006/workspace/ut&#95;project/dut/BankedDataArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.49261390301398933 | not recorded |
| call | passed | 0.40280484198592603 | not recorded |
| teardown | passed | 0.5468362879473716 | not recorded |

</details>

<a id="case-37"></a>

<details><summary>C37 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;read&#95;window&#95;base</summary>

- selftest: false; roles: random; scenario tags: S-READ-WINDOW-BASE
- declared_native_seed: 844146; effective native seed: not proved by receipt.
- Native DUT: class: DUTBankedDataArray; source: /home/piyan/XS/workspace/output/task-000006/workspace/ut&#95;project/dut/BankedDataArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.4097681900020689 | not recorded |
| call | passed | 0.5779033659491688 | not recorded |
| teardown | passed | 0.5191701098810881 | not recorded |

</details>

<a id="case-38"></a>

<details><summary>C38 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;read&#95;window&#95;parallel</summary>

- selftest: false; roles: random; scenario tags: S-READ-WINDOW-PARALLEL
- declared_native_seed: 844146; effective native seed: not proved by receipt.
- Native DUT: class: DUTBankedDataArray; source: /home/piyan/XS/workspace/output/task-000006/workspace/ut&#95;project/dut/BankedDataArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.42440571007318795 | not recorded |
| call | passed | 0.31666703009977937 | not recorded |
| teardown | passed | 0.600288923131302 | not recorded |

</details>

<a id="case-39"></a>

<details><summary>C39 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;conflict&#95;line&#95;detect</summary>

- selftest: false; roles: —; scenario tags: S-CONFLICT-LINE-DETECT
- declared_native_seed: 844146; effective native seed: not proved by receipt.
- Native DUT: class: DUTBankedDataArray; source: /home/piyan/XS/workspace/output/task-000006/workspace/ut&#95;project/dut/BankedDataArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.4039072298910469 | not recorded |
| call | passed | 0.11693015205673873 | not recorded |
| teardown | passed | 0.5070211139973253 | not recorded |

</details>

<a id="case-40"></a>

<details><summary>C40 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;conflict&#95;line&#95;noconflict</summary>

- selftest: false; roles: —; scenario tags: S-CONFLICT-LINE-NOCONFLICT
- declared_native_seed: 844146; effective native seed: not proved by receipt.
- Native DUT: class: DUTBankedDataArray; source: /home/piyan/XS/workspace/output/task-000006/workspace/ut&#95;project/dut/BankedDataArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.39915323187597096 | not recorded |
| call | passed | 0.09355149511247873 | not recorded |
| teardown | passed | 0.4954473520629108 | not recorded |

</details>

<a id="case-41"></a>

<details><summary>C41 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;conflict&#95;rr&#95;detect</summary>

- selftest: false; roles: —; scenario tags: S-CONFLICT-RR-DETECT
- declared_native_seed: 844146; effective native seed: not proved by receipt.
- Native DUT: class: DUTBankedDataArray; source: /home/piyan/XS/workspace/output/task-000006/workspace/ut&#95;project/dut/BankedDataArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.4900028819683939 | not recorded |
| call | passed | 0.15362646500580013 | not recorded |
| teardown | passed | 0.5234237620607018 | not recorded |

</details>

<a id="case-42"></a>

<details><summary>C42 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;conflict&#95;rr&#95;noconflict</summary>

- selftest: false; roles: —; scenario tags: S-CONFLICT-RR-NOCONFLICT
- declared_native_seed: 844146; effective native seed: not proved by receipt.
- Native DUT: class: DUTBankedDataArray; source: /home/piyan/XS/workspace/output/task-000006/workspace/ut&#95;project/dut/BankedDataArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.4582301590126008 | not recorded |
| call | passed | 0.07748137577436864 | not recorded |
| teardown | passed | 0.5373855549842119 | not recorded |

</details>

<a id="case-43"></a>

<details><summary>C43 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;ecc&#95;load&#95;flags&#95;slow</summary>

- selftest: false; roles: —; scenario tags: S-ECC-LOAD-FLAGS-SLOW
- declared_native_seed: 844146; effective native seed: not proved by receipt.
- Native DUT: class: DUTBankedDataArray; source: /home/piyan/XS/workspace/output/task-000006/workspace/ut&#95;project/dut/BankedDataArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.4084640338551253 | not recorded |
| call | passed | 0.07449303288012743 | not recorded |
| teardown | passed | 0.5839084009639919 | not recorded |

</details>

<a id="case-44"></a>

<details><summary>C44 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;ecc&#95;roundtrip&#95;all&#95;rows</summary>

- selftest: false; roles: —; scenario tags: S-ECC-ROUNDTRIP-ALL-ROWS
- declared_native_seed: 844146; effective native seed: not proved by receipt.
- Native DUT: class: DUTBankedDataArray; source: /home/piyan/XS/workspace/output/task-000006/workspace/ut&#95;project/dut/BankedDataArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.4014621248934418 | not recorded |
| call | passed | 0.8604798698797822 | not recorded |
| teardown | passed | 0.5091892799828202 | not recorded |

</details>

<a id="case-45"></a>

<details><summary>C45 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;write&#95;indep&#95;matrix</summary>

- selftest: false; roles: —; scenario tags: S-WRITE-INDEP-MATRIX
- declared_native_seed: 844146; effective native seed: not proved by receipt.
- Native DUT: class: DUTBankedDataArray; source: /home/piyan/XS/workspace/output/task-000006/workspace/ut&#95;project/dut/BankedDataArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.4620731531176716 | not recorded |
| call | passed | 1.1049999129027128 | not recorded |
| teardown | passed | 0.5446684488561004 | not recorded |

</details>

<a id="case-46"></a>

<details><summary>C46 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;scenario&#95;write&#95;timing&#95;samecycle</summary>

- selftest: false; roles: —; scenario tags: S-WRITE-TIMING-SAMECYCLE
- declared_native_seed: 844146; effective native seed: not proved by receipt.
- Native DUT: class: DUTBankedDataArray; source: /home/piyan/XS/workspace/output/task-000006/workspace/ut&#95;project/dut/BankedDataArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.4052884238772094 | not recorded |
| call | passed | 0.051740196999162436 | not recorded |
| teardown | passed | 0.5423361731227487 | not recorded |

</details>

<a id="case-47"></a>

<details><summary>C47 · PASS · tests/test&#95;static&#95;candidate&#95;probe.py::test&#95;static&#95;probe&#95;blocked&#95;read&#95;updates&#95;shared&#95;bank</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 844146; effective native seed: not proved by receipt.
- Native DUT: class: DUTBankedDataArray; source: /home/piyan/XS/workspace/output/task-000006/workspace/ut&#95;project/dut/BankedDataArray/&#95;&#95;init&#95;&#95;.py; matching build IDs: 9d807f13573bbff80f41605fafaa792b9bf065ea15f1fa01201e01997dff243a

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.4032326939050108 | not recorded |
| call | passed | 0.09353364491835237 | not recorded |
| teardown | passed | 0.5257718600332737 | not recorded |

</details>

### Run provenance and original artifacts

- Recorded runtime: python: /home/piyan/.venvs/ucagent/bin/python; toffee&#95;module: /home/piyan/.venvs/ucagent/lib/python3.12/site-packages/toffee/&#95;&#95;init&#95;&#95;.py; toffee&#95;version: 2.4.1; xcomm&#95;version: 2.1.0
- Recorded selection: keyword: ; markers: ; targets: tests
- Recorded exit code: 0 (not a hardware verdict)
- Source-map identity: files: 65; sha256: 50f1d8fa2a47d208c36f64390709bb8d54cbbafc6d8868c7074211781da658d5
- Receipt signature: 791581b55444a9b5a04048dd4eae17493063807e82af6dba056130881d465366

The receipt and manifest retain source hashes and build identities. Equal requested or declared seeds do not establish identical native stimulus across versions.

- [results/20261225T130310Z-474721eb/cases.json](../results/20261225T130310Z-474721eb/cases.json)
- [results/20261225T130310Z-474721eb/junit.xml](../results/20261225T130310Z-474721eb/junit.xml)
- [results/20261225T130310Z-474721eb/manifest.json](../results/20261225T130310Z-474721eb/manifest.json)
- [results/20261225T130310Z-474721eb/receipt.json](../results/20261225T130310Z-474721eb/receipt.json)
- [results/20261225T130310Z-474721eb/stderr.log](../results/20261225T130310Z-474721eb/stderr.log)
- [results/20261225T130310Z-474721eb/stdout.log](../results/20261225T130310Z-474721eb/stdout.log)

<!-- toffee-ut-summary:end -->
