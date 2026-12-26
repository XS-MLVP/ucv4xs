
# Verification report

## 人工说明：验收范围、覆盖状态、缺口与下一步

本轮交付基于当前签名全量 `results/20261225T145746Z-c9902b4a`（full_selection=true，requested seed 441401，构建 `b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90`）：37/37 个 pytest 节点 PASS（functional 22、selftest 15），0 FAIL、0 ERROR、0 UNCERTAIN，无失败节点；当前完整运行无失败用例，因此本阶段不创建 `docs/bugs/open/` 下的 CASE 目录或 `report.md`。自动汇总的 Delivery status 仍为 **INCOMPLETE**，因为独立来源和若干合同缺口尚未关闭，37/37 PASS 不等于完整硬件验收。

### 实际验收范围

- 已执行并逐例通过：三路 `icache` / `icachectrl` / `instr_uncache` 的 A 请求与 D 响应端口级传输，对应 17 个 active 场景（S-A-SINGLE、S-A-BURST、S-A-FIELDS、S-A-BACKPRESSURE、S-D-SINGLE、S-D-BURST、S-D-FIELDS、S-D-BACKPRESSURE-ICACHECTRL、S-D-NOREADY、S-FIXED-ICACHE-A、S-FIXED-INSTRUNCACHE-A、S-FIXED-ICACHECTRL-D、S-INDEPENDENCE-AD、S-INDEPENDENCE-STALL、S-CAPACITY-A、S-CAPACITY-D-ICACHECTRL、S-CAPACITY-SAME-CYCLE）。
- 判据：每路独立输入 FIFO 账本按握手沿接受快照推导 expected，与导出字段和顺序比较；背压窗口逐拍稳定性比较；固定字段规则表比较；有界 finish 结清在途账本并检查空闲窗口。所有 expected 来源与依据状态见 [验证规格](spec/verification/FrontendBridge.md) 与 [设计规格](spec/design/FrontendBridge.md)。
- 本任务 `document_mode=derive`，启动时无独立输入文档（`documents={}`），10 条要求 FBR-INT-01..10 的 basis 均为 inferred/open，本报告保留该限制，不将 RTL 或本轮的推断当作独立正确性证明。

### 已知 gap 与残余

详细矩阵见 [验证规格](spec/verification/FrontendBridge.md) 与 [分阶段复核证据](reviews/FrontendBridge-stage-evidence.md)。

- FBR-INT-04 复位合同 open：S-RESET-EMPTY、S-RESET-INFLIGHT 为 deferred/gap，未执行，不计通过；需设计/接口负责人提供独立 reset 合同。
- OBS 观察缺口：ICache A 的 mask/data、ICacheCtrl A 的 param/corrupt、InstrUncache A 的 opcode/size/source/mask/data、ICache D 的 param/size/sink、InstrUncache D 的 opcode/param/size/sink 未从顶层导出，无合法观察路径；ICache/InstrUncache D 无 `in_d_ready` 端口，反压/容量满边界仅在“消费者每拍恒接受”前提下观察，不声称支持反压。
- 上层出域：S-OOD-TL-LEGALITY、S-OOD-PAIRING、S-OOD-FETCH-CANCEL、S-OOD-INTEGRATION 不计入本层通过范围，由 TL 协议层/Frontend/MemBlock 上层承接。
- 静态候选见 [静态复核](reviews/FrontendBridge-static-review.md)：3 项 unconfirmed（S-Q2-RESET-1、S-ICC-A-PARAM-CORRUPT-1、S-IU-A-FIXED-UNEXPORTED-1）、1 项 ruled-out（S-Q2-FULL-THROUGHPUT-1）、2 项 out-of-domain（S-IC-IND-READY-1、S-IU-IND-READY-1）；没有 rtl 根因结论，也无对应的当前失败节点。

### 功能与原生覆盖状态

- 功能覆盖：本轮要求达标且已采集复核。当前全量 `results/20261225T145746Z-c9902b4a/functional-coverage.json` 为 covered=true、coverage=100%，a_transport / d_transport / fixed_fields / independence / capacity 五组均 goal_met=true、items_goal_met=true（samples 333/238/116/370/288，has_illegal=false，collection_complete=true）。
- 原生覆盖：本轮要求采集并已复核（review state: complete）。line 111/131（raw 84.73%，effective 100%，justified 20/20，target 99% met）；branch 66/72（raw 91.67%，effective 100%，justified 6/6，target 99% met）；toggle 7474/7553（raw 98.95%，effective 100%，justified 79/79，target 90% met）。全部零点在 [分阶段复核证据](reviews/FrontendBridge-stage-evidence.md) 的 `line_coverage` 审阅中逐项 justified（Queue2 initial 初始化分支、wrapper DPI finish、合同固定字段常量与无 ready 通路结构常数）。无已采集未处置缺口。
- 证据原件：`results/20261225T145746Z-c9902b4a/` 下的 `cases.json`、`manifest.json`、`receipt.json`、`coverage.html` 与原生覆盖数据；机器汇总见 [delivery-summary.json](delivery-summary.json)。

### 设施状态与残余限制

- 仪器/环境自检：15 个 selftest（含 env bundle、checker 负对照、合法事务与完成义务控制）全部 PASS；无 setup/teardown 阶段错误，无设施首错。
- 波形限制：本轮所有原生 DUT 用例的捕获诊断均为“Native DUT produced no waveform; check trace build and registration before simulation”，即本轮未产出可读波形。由于 37/37 无失败节点，本轮不需要也不使用波形证据作根因确认；任何后续失败节点若要标 `rtl` 需先修复原生波形采集登记并定向重采。
- 生效原生种子：receipt 仅记录 declared_native_seed=441401（随机节点），不代表原生 argv 生效已独立证明；随机节点的种子接线复核见 [分阶段复核证据](reviews/FrontendBridge-stage-evidence.md)。

### 下一步

1. 取得设计/接口负责人确认的独立 reset、TL 合法域、消费者合同后，补 S-RESET-EMPTY / S-RESET-INFLIGHT 与 OBS 缺口场景的合法激励和独立 expected，再定向复验受影响节点。
2. 若 RTL、参数、原生构建输入、测试台结构或规格变化，按既有配方重建并重新运行完整选择，重查功能覆盖与原生覆盖审阅。
3. 如需波形级根因证据，先排查原生波形采集/登记（trace build）问题后定向采集；不将本轮无波形情况当作已分析。
4. 本交付为验证报告与机器汇总；不宣称硬件通过或根因确认。当前有效完整运行与全部残余如上，自动汇总保持 INCOMPLETE。




<!-- toffee-ut-summary:start -->

## ToffeeUT result

**Delivery status: INCOMPLETE**

- Run: [results/20261225T145746Z-c9902b4a](../results/20261225T145746Z-c9902b4a)
- Full selection: true; requested seed: 441401
- Full machine evidence: [delivery-summary.json](delivery-summary.json)

Counts are exact pytest nodeids. Non-selftest means functional-candidate selection, not proof of implementation or checking. Exit code 0 and coverage hits are not hardware PASS.

| Case population | Total | Raw outcomes |
|---|---:|---|
| all | 37 | PASS: 37 |
| functional | 22 | PASS: 22 |
| selftest | 15 | PASS: 15 |

### Scope and evidence gaps

- Unconfirmed requirements: FBR-INT-01, FBR-INT-02, FBR-INT-03, FBR-INT-04, FBR-INT-05, FBR-INT-06, FBR-INT-07, FBR-INT-08, FBR-INT-09, FBR-INT-10
- Scope exclusions: S-RESET-EMPTY, S-RESET-INFLIGHT, S-OOD-TL-LEGALITY, S-OOD-PAIRING, S-OOD-FETCH-CANCEL, S-OOD-INTEGRATION, static:S-Q2-RESET-1, static:S-IC-IND-READY-1, static:S-IU-IND-READY-1, static:S-ICC-A-PARAM-CORRUPT-1, static:S-IU-A-FIXED-UNEXPORTED-1
- Static candidates: id: S-Q2-RESET-1; source: FrontendBridge/Queue2&#95;TLBundleA&#95;7.sv; status: unconfirmed, id: S-Q2-FULL-THROUGHPUT-1; source: FrontendBridge/Queue2&#95;TLBundleA&#95;7.sv; status: ruled-out, id: S-IC-IND-READY-1; source: FrontendBridge/ICacheBuffer.sv; status: out-of-domain, id: S-IU-IND-READY-1; source: FrontendBridge/InstrUncacheBuffer.sv; status: out-of-domain, id: S-ICC-A-PARAM-CORRUPT-1; source: FrontendBridge/ICacheCtrlBuffer.sv; status: unconfirmed, id: S-IU-A-FIXED-UNEXPORTED-1; source: FrontendBridge/InstrUncacheBuffer.sv; status: unconfirmed

Functional coverage target met: true. Native coverage required: true; review state: complete.

| Native metric | Collection | Hit / found | Zero points | Raw | Effective | Justified | Optional gaps | Target |
|---|---|---:|---:|---:|---:|---:|---:|---|
| line | collected | 111 / 131 | 20 | 84.73% | 100.00% | 20 | 0 | 99% (met) |
| branch | collected | 66 / 72 | 6 | 91.67% | 100.00% | 6 | 0 | 99% (met) |
| toggle | collected | 7474 / 7553 | 79 | 98.95% | 100.00% | 79 | 0 | 90% (met) |

Coverage artifacts: [/home/piyan/XS/workspace/output/task-000021/workspace/ut&#95;project/results/20261225T145746Z-c9902b4a/functional-coverage.json](../results/20261225T145746Z-c9902b4a/functional-coverage.json); [/home/piyan/XS/workspace/output/task-000021/workspace/ut&#95;project/results/20261225T145746Z-c9902b4a/coverage.html](../results/20261225T145746Z-c9902b4a/coverage.html); [/home/piyan/XS/workspace/output/task-000021/workspace/ut&#95;project/results/20261225T145746Z-c9902b4a/native/b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90/coverage.dat](../results/20261225T145746Z-c9902b4a/native/b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90/coverage.dat)

### Scenario-to-case traceability

Each row is a planned contract. Matches are non-selftest cases with a tagged, passed/failed call phase, not proof of native execution or field checking. Raw outcomes are not requirement verdicts; rows can share nodeids.

Maintained contracts: [design](spec/design/FrontendBridge.md); [verification](spec/verification/FrontendBridge.md); [manual reviews](reviews).

| Scenario | Requirement / basis | Source | Scope / reason | Call-phase cases | Raw outcomes |
|---|---|---|---|---|---|
| S-A-BACKPRESSURE | FBR-INT-08 / inferred | [FrontendBridge/FrontendBridge.sv](../../FrontendBridge/FrontendBridge.sv) | active | [C1](#case-1), [C32](#case-32) | PASS: 2 |
| S-A-BURST | FBR-INT-01 / inferred | [FrontendBridge/verification&#95;&#95;frontend&#95;bridge.md&#35;要求到验证项](../../FrontendBridge/verification__frontend_bridge.md#%E8%A6%81%E6%B1%82%E5%88%B0%E9%AA%8C%E8%AF%81%E9%A1%B9) | active | [C2](#case-2), [C32](#case-32) | PASS: 2 |
| S-A-FIELDS | FBR-INT-07 / inferred | [FrontendBridge/FrontendBridge.sv](../../FrontendBridge/FrontendBridge.sv) | active | [C3](#case-3), [C16](#case-16), [C32](#case-32) | PASS: 3 |
| S-A-SINGLE | FBR-INT-01 / inferred | [FrontendBridge/verification&#95;&#95;frontend&#95;bridge.md&#35;要求到验证项](../../FrontendBridge/verification__frontend_bridge.md#%E8%A6%81%E6%B1%82%E5%88%B0%E9%AA%8C%E8%AF%81%E9%A1%B9) | active | [C4](#case-4), [C32](#case-32) | PASS: 2 |
| S-CAPACITY-A | FBR-INT-06 / inferred | [FrontendBridge/Queue2&#95;TLBundleA&#95;7.sv&#35;75-98](../../FrontendBridge/Queue2_TLBundleA_7.sv#75-98) | active | [C5](#case-5), [C32](#case-32), [C34](#case-34) | PASS: 3 |
| S-CAPACITY-D-ICACHECTRL | FBR-INT-06 / inferred | [FrontendBridge/Queue2&#95;TLBundleA&#95;7.sv&#35;75-98](../../FrontendBridge/Queue2_TLBundleA_7.sv#75-98) | active | [C6](#case-6), [C33](#case-33), [C34](#case-34) | PASS: 3 |
| S-CAPACITY-SAME-CYCLE | FBR-INT-06 / inferred | [FrontendBridge/Queue2&#95;TLBundleA&#95;7.sv&#35;75-98](../../FrontendBridge/Queue2_TLBundleA_7.sv#75-98) | active | [C15](#case-15), [C32](#case-32), [C33](#case-33), [C34](#case-34) | PASS: 4 |
| S-D-BACKPRESSURE-ICACHECTRL | FBR-INT-10 / inferred | [FrontendBridge/FrontendBridge.sv](../../FrontendBridge/FrontendBridge.sv) | active | [C8](#case-8), [C33](#case-33) | PASS: 2 |
| S-D-BURST | FBR-INT-02 / inferred | [FrontendBridge/verification&#95;&#95;frontend&#95;bridge.md&#35;要求到验证项](../../FrontendBridge/verification__frontend_bridge.md#%E8%A6%81%E6%B1%82%E5%88%B0%E9%AA%8C%E8%AF%81%E9%A1%B9) | active | [C33](#case-33), [C35](#case-35) | PASS: 2 |
| S-D-FIELDS | FBR-INT-09 / inferred | [FrontendBridge/FrontendBridge.sv](../../FrontendBridge/FrontendBridge.sv) | active | [C7](#case-7), [C16](#case-16), [C33](#case-33) | PASS: 3 |
| S-D-NOREADY | FBR-INT-10 / inferred | [FrontendBridge/FrontendBridge.sv](../../FrontendBridge/FrontendBridge.sv) | active | [C9](#case-9), [C33](#case-33), [C34](#case-34) | PASS: 3 |
| S-D-SINGLE | FBR-INT-02 / inferred | [FrontendBridge/verification&#95;&#95;frontend&#95;bridge.md&#35;要求到验证项](../../FrontendBridge/verification__frontend_bridge.md#%E8%A6%81%E6%B1%82%E5%88%B0%E9%AA%8C%E8%AF%81%E9%A1%B9) | active | [C10](#case-10), [C33](#case-33) | PASS: 2 |
| S-FIXED-ICACHE-A | FBR-INT-03 / inferred | [FrontendBridge/design&#95;&#95;frontend&#95;bridge.md&#35;接口、配置与合法输入](../../FrontendBridge/design__frontend_bridge.md#%E6%8E%A5%E5%8F%A3%E3%80%81%E9%85%8D%E7%BD%AE%E4%B8%8E%E5%90%88%E6%B3%95%E8%BE%93%E5%85%A5) | active | [C11](#case-11), [C32](#case-32) | PASS: 2 |
| S-FIXED-ICACHECTRL-D | FBR-INT-03 / inferred | [FrontendBridge/design&#95;&#95;frontend&#95;bridge.md&#35;接口、配置与合法输入](../../FrontendBridge/design__frontend_bridge.md#%E6%8E%A5%E5%8F%A3%E3%80%81%E9%85%8D%E7%BD%AE%E4%B8%8E%E5%90%88%E6%B3%95%E8%BE%93%E5%85%A5) | active | [C12](#case-12), [C33](#case-33) | PASS: 2 |
| S-FIXED-INSTRUNCACHE-A | FBR-INT-03 / inferred | [FrontendBridge/design&#95;&#95;frontend&#95;bridge.md&#35;接口、配置与合法输入](../../FrontendBridge/design__frontend_bridge.md#%E6%8E%A5%E5%8F%A3%E3%80%81%E9%85%8D%E7%BD%AE%E4%B8%8E%E5%90%88%E6%B3%95%E8%BE%93%E5%85%A5) | active | [C13](#case-13), [C32](#case-32) | PASS: 2 |
| S-INDEPENDENCE-AD | FBR-INT-05 / inferred | [FrontendBridge/verification&#95;&#95;frontend&#95;bridge.md&#35;范围与假设](../../FrontendBridge/verification__frontend_bridge.md#%E8%8C%83%E5%9B%B4%E4%B8%8E%E5%81%87%E8%AE%BE) | active | [C14](#case-14), [C34](#case-34), [C37](#case-37) | PASS: 3 |
| S-INDEPENDENCE-STALL | FBR-INT-05 / inferred | [FrontendBridge/verification&#95;&#95;frontend&#95;bridge.md&#35;范围与假设](../../FrontendBridge/verification__frontend_bridge.md#%E8%8C%83%E5%9B%B4%E4%B8%8E%E5%81%87%E8%AE%BE) | active | [C34](#case-34), [C36](#case-36) | PASS: 2 |
| S-OOD-FETCH-CANCEL | FBR-INT-04 / open | [FrontendBridge/design&#95;&#95;frontend&#95;bridge.md&#35;依据与待确认问题](../../FrontendBridge/design__frontend_bridge.md#%E4%BE%9D%E6%8D%AE%E4%B8%8E%E5%BE%85%E7%A1%AE%E8%AE%A4%E9%97%AE%E9%A2%98) | out-of-domain / Frontend 取指取消合同属上游取指语义，不属本 DUT 复位清理行为；本 DUT 仅有顶层 reset 输入且其取消合同为 open；承接方：Frontend/MemBlock 上层。 | No matching call-phase candidates recorded | — |
| S-OOD-INTEGRATION | FBR-INT-05 / inferred | [FrontendBridge/verification&#95;&#95;frontend&#95;bridge.md&#35;范围与假设](../../FrontendBridge/verification__frontend_bridge.md#%E8%8C%83%E5%9B%B4%E4%B8%8E%E5%81%87%E8%AE%BE) | out-of-domain / L2/MemBlock 集成、总线死锁/活性、真实缓存一致性与上游仲裁不属本 DUT；本层只验证三路独立传输与候选容量/背压；承接方：MemBlock/L2 集成与上层系统验证。 | No matching call-phase candidates recorded | — |
| S-OOD-PAIRING | FBR-INT-09 / inferred | [FrontendBridge/FrontendBridge.sv](../../FrontendBridge/FrontendBridge.sv) | out-of-domain / 本 DUT 为纯结构桥，不含 A/D 请求-响应配对或请求终结状态逻辑；配对与终结语义属 MemBlock/Frontend 上层，本层仅按 FBR-INT-09 保持导出身份字段；承接方：MemBlock/Frontend 上层。 | No matching call-phase candidates recorded | — |
| S-OOD-TL-LEGALITY | FBR-INT-01 / inferred | [FrontendBridge/verification&#95;&#95;frontend&#95;bridge.md&#35;要求到验证项](../../FrontendBridge/verification__frontend_bridge.md#%E8%A6%81%E6%B1%82%E5%88%B0%E9%AA%8C%E8%AF%81%E9%A1%B9) | out-of-domain / TL 协议编码合法性、Get/响应字段语义与上游事务合法性由 Frontend/MemBlock 及 TL 协议层承接；本 DUT 仅作结构桥，无协议检查端口，本层只用端口位宽内且遵守 valid/ready 稳定的值；承接方：TL 协议层/Frontend/MemBlock 上层。 | No matching call-phase candidates recorded | — |
| S-RESET-EMPTY | FBR-INT-04 / open | [FrontendBridge/design&#95;&#95;frontend&#95;bridge.md&#35;依据与待确认问题](../../FrontendBridge/design__frontend_bridge.md#%E4%BE%9D%E6%8D%AE%E4%B8%8E%E5%BE%85%E7%A1%AE%E8%AE%A4%E9%97%AE%E9%A2%98) | deferred / 复位生效沿、复位期间输出/ready 要求与复位后恢复合同缺少独立来源（documents={}，design basis=open）；关闭条件：设计/接口负责人确认并给出独立 reset 合同；承接方：设计/接口负责人；当前不赋予通过信用，也不从 RTL 清指针现象推定正确。 | No matching call-phase candidates recorded | — |
| S-RESET-INFLIGHT | FBR-INT-04 / open | [FrontendBridge/design&#95;&#95;frontend&#95;bridge.md&#35;依据与待确认问题](../../FrontendBridge/design__frontend_bridge.md#%E4%BE%9D%E6%8D%AE%E4%B8%8E%E5%BE%85%E7%A1%AE%E8%AE%A4%E9%97%AE%E9%A2%98) | deferred / 在途条目取消范围、生效沿与复位后新事务行为未确认（FBR-INT-04 open，无 confirmed 源）；关闭条件：设计/接口负责人确认取消语义与释放后行为并提供独立合同；承接方：设计/接口负责人；当前不赋予通过信用。 | No matching call-phase candidates recorded | — |

### Bug / issue records

Failed case count: 0. Current-run issue record count: 0. Independent root-cause count: not established. Each current failure needs its own CASE report.

### Detailed cases

Look up the exact nodeid in [cases.json](../results/20261225T145746Z-c9902b4a/cases.json) for full phase fields, capture text and truncation counts. Scenario tags refer to the planned contracts above. Implementation status, accepted stimulus, actual comparisons and per-UID completion are not established by this run receipt. Captured messages are not parsed into comparisons, completion or effective seed evidence. Waveform links do not prove analysis or continued file availability.

<a id="case-1"></a>

<details><summary>C1 · PASS · tests/test&#95;api&#95;basic.py::test&#95;api&#95;a&#95;backpressure&#95;and&#95;recovery</summary>

- selftest: false; roles: api; scenario tags: S-A-BACKPRESSURE
- declared_native_seed: 441401; effective native seed: not proved by receipt.
- Native DUT: class: DUTFrontendBridge; source: /home/piyan/XS/workspace/output/task-000021/workspace/ut&#95;project/dut/FrontendBridge/&#95;&#95;init&#95;&#95;.py; matching build IDs: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.041185101959854364 | not recorded |
| call | passed | 0.034289492992684245 | not recorded |
| teardown | passed | 0.0570375588722527 | not recorded |

</details>

<a id="case-2"></a>

<details><summary>C2 · PASS · tests/test&#95;api&#95;basic.py::test&#95;api&#95;a&#95;burst&#95;order&#95;all&#95;paths</summary>

- selftest: false; roles: api; scenario tags: S-A-BURST
- declared_native_seed: 441401; effective native seed: not proved by receipt.
- Native DUT: class: DUTFrontendBridge; source: /home/piyan/XS/workspace/output/task-000021/workspace/ut&#95;project/dut/FrontendBridge/&#95;&#95;init&#95;&#95;.py; matching build IDs: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.04406551108695567 | not recorded |
| call | passed | 0.057993387803435326 | not recorded |
| teardown | passed | 0.06552895391359925 | not recorded |

</details>

<a id="case-3"></a>

<details><summary>C3 · PASS · tests/test&#95;api&#95;basic.py::test&#95;api&#95;a&#95;field&#95;mapping&#95;all&#95;paths</summary>

- selftest: false; roles: api; scenario tags: S-A-FIELDS
- declared_native_seed: 441401; effective native seed: not proved by receipt.
- Native DUT: class: DUTFrontendBridge; source: /home/piyan/XS/workspace/output/task-000021/workspace/ut&#95;project/dut/FrontendBridge/&#95;&#95;init&#95;&#95;.py; matching build IDs: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.04316510492935777 | not recorded |
| call | passed | 0.031582566909492016 | not recorded |
| teardown | passed | 0.05758983502164483 | not recorded |

</details>

<a id="case-4"></a>

<details><summary>C4 · PASS · tests/test&#95;api&#95;basic.py::test&#95;api&#95;a&#95;single&#95;request&#95;all&#95;paths</summary>

- selftest: false; roles: api; scenario tags: S-A-SINGLE
- declared_native_seed: 441401; effective native seed: not proved by receipt.
- Native DUT: class: DUTFrontendBridge; source: /home/piyan/XS/workspace/output/task-000021/workspace/ut&#95;project/dut/FrontendBridge/&#95;&#95;init&#95;&#95;.py; matching build IDs: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.06216524192132056 | not recorded |
| call | passed | 0.018371749902144074 | not recorded |
| teardown | passed | 0.05869852099567652 | not recorded |

</details>

<a id="case-5"></a>

<details><summary>C5 · PASS · tests/test&#95;api&#95;basic.py::test&#95;api&#95;capacity&#95;a&#95;submit&#95;and&#95;recovery</summary>

- selftest: false; roles: api; scenario tags: S-CAPACITY-A
- declared_native_seed: 441401; effective native seed: not proved by receipt.
- Native DUT: class: DUTFrontendBridge; source: /home/piyan/XS/workspace/output/task-000021/workspace/ut&#95;project/dut/FrontendBridge/&#95;&#95;init&#95;&#95;.py; matching build IDs: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.053320659790188074 | not recorded |
| call | passed | 0.057358707068488 | not recorded |
| teardown | passed | 0.05679972702637315 | not recorded |

</details>

<a id="case-6"></a>

<details><summary>C6 · PASS · tests/test&#95;api&#95;basic.py::test&#95;api&#95;capacity&#95;d&#95;icachectrl&#95;submit&#95;and&#95;recovery</summary>

- selftest: false; roles: api; scenario tags: S-CAPACITY-D-ICACHECTRL
- declared_native_seed: 441401; effective native seed: not proved by receipt.
- Native DUT: class: DUTFrontendBridge; source: /home/piyan/XS/workspace/output/task-000021/workspace/ut&#95;project/dut/FrontendBridge/&#95;&#95;init&#95;&#95;.py; matching build IDs: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.04238864011131227 | not recorded |
| call | passed | 0.023367040790617466 | not recorded |
| teardown | passed | 0.064190364908427 | not recorded |

</details>

<a id="case-7"></a>

<details><summary>C7 · PASS · tests/test&#95;api&#95;basic.py::test&#95;api&#95;d&#95;field&#95;mapping&#95;all&#95;paths</summary>

- selftest: false; roles: api; scenario tags: S-D-FIELDS
- declared_native_seed: 441401; effective native seed: not proved by receipt.
- Native DUT: class: DUTFrontendBridge; source: /home/piyan/XS/workspace/output/task-000021/workspace/ut&#95;project/dut/FrontendBridge/&#95;&#95;init&#95;&#95;.py; matching build IDs: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.053432219894602895 | not recorded |
| call | passed | 0.04660324798896909 | not recorded |
| teardown | passed | 0.07154311588965356 | not recorded |

</details>

<a id="case-8"></a>

<details><summary>C8 · PASS · tests/test&#95;api&#95;basic.py::test&#95;api&#95;d&#95;icachectrl&#95;backpressure&#95;and&#95;recovery</summary>

- selftest: false; roles: api; scenario tags: S-D-BACKPRESSURE-ICACHECTRL
- declared_native_seed: 441401; effective native seed: not proved by receipt.
- Native DUT: class: DUTFrontendBridge; source: /home/piyan/XS/workspace/output/task-000021/workspace/ut&#95;project/dut/FrontendBridge/&#95;&#95;init&#95;&#95;.py; matching build IDs: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.05146093503572047 | not recorded |
| call | passed | 0.014211757807061076 | not recorded |
| teardown | passed | 0.07618336891755462 | not recorded |

</details>

<a id="case-9"></a>

<details><summary>C9 · PASS · tests/test&#95;api&#95;basic.py::test&#95;api&#95;d&#95;no&#95;ready&#95;paths&#95;every&#95;cycle</summary>

- selftest: false; roles: api; scenario tags: S-D-NOREADY
- declared_native_seed: 441401; effective native seed: not proved by receipt.
- Native DUT: class: DUTFrontendBridge; source: /home/piyan/XS/workspace/output/task-000021/workspace/ut&#95;project/dut/FrontendBridge/&#95;&#95;init&#95;&#95;.py; matching build IDs: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.05261408700607717 | not recorded |
| call | passed | 0.03623633808456361 | not recorded |
| teardown | passed | 0.07556905993260443 | not recorded |

</details>

<a id="case-10"></a>

<details><summary>C10 · PASS · tests/test&#95;api&#95;basic.py::test&#95;api&#95;d&#95;single&#95;response&#95;all&#95;paths</summary>

- selftest: false; roles: api; scenario tags: S-D-SINGLE
- declared_native_seed: 441401; effective native seed: not proved by receipt.
- Native DUT: class: DUTFrontendBridge; source: /home/piyan/XS/workspace/output/task-000021/workspace/ut&#95;project/dut/FrontendBridge/&#95;&#95;init&#95;&#95;.py; matching build IDs: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.04125872696749866 | not recorded |
| call | passed | 0.016927394084632397 | not recorded |
| teardown | passed | 0.07131086103618145 | not recorded |

</details>

<a id="case-11"></a>

<details><summary>C11 · PASS · tests/test&#95;api&#95;basic.py::test&#95;api&#95;fixed&#95;fields&#95;icache&#95;a</summary>

- selftest: false; roles: api; scenario tags: S-FIXED-ICACHE-A
- declared_native_seed: 441401; effective native seed: not proved by receipt.
- Native DUT: class: DUTFrontendBridge; source: /home/piyan/XS/workspace/output/task-000021/workspace/ut&#95;project/dut/FrontendBridge/&#95;&#95;init&#95;&#95;.py; matching build IDs: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.05098546901717782 | not recorded |
| call | passed | 0.020828695967793465 | not recorded |
| teardown | passed | 0.06988863879814744 | not recorded |

</details>

<a id="case-12"></a>

<details><summary>C12 · PASS · tests/test&#95;api&#95;basic.py::test&#95;api&#95;fixed&#95;fields&#95;icachectrl&#95;d</summary>

- selftest: false; roles: api; scenario tags: S-FIXED-ICACHECTRL-D
- declared_native_seed: 441401; effective native seed: not proved by receipt.
- Native DUT: class: DUTFrontendBridge; source: /home/piyan/XS/workspace/output/task-000021/workspace/ut&#95;project/dut/FrontendBridge/&#95;&#95;init&#95;&#95;.py; matching build IDs: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.049875234020873904 | not recorded |
| call | passed | 0.021127396961674094 | not recorded |
| teardown | passed | 0.0743960589170456 | not recorded |

</details>

<a id="case-13"></a>

<details><summary>C13 · PASS · tests/test&#95;api&#95;basic.py::test&#95;api&#95;fixed&#95;fields&#95;instr&#95;uncache&#95;a</summary>

- selftest: false; roles: api; scenario tags: S-FIXED-INSTRUNCACHE-A
- declared_native_seed: 441401; effective native seed: not proved by receipt.
- Native DUT: class: DUTFrontendBridge; source: /home/piyan/XS/workspace/output/task-000021/workspace/ut&#95;project/dut/FrontendBridge/&#95;&#95;init&#95;&#95;.py; matching build IDs: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.05093561206012964 | not recorded |
| call | passed | 0.02077457378618419 | not recorded |
| teardown | passed | 0.08420535805635154 | not recorded |

</details>

<a id="case-14"></a>

<details><summary>C14 · PASS · tests/test&#95;api&#95;basic.py::test&#95;api&#95;independence&#95;ad&#95;and&#95;stall&#95;isolation</summary>

- selftest: false; roles: api; scenario tags: S-INDEPENDENCE-AD
- declared_native_seed: 441401; effective native seed: not proved by receipt.
- Native DUT: class: DUTFrontendBridge; source: /home/piyan/XS/workspace/output/task-000021/workspace/ut&#95;project/dut/FrontendBridge/&#95;&#95;init&#95;&#95;.py; matching build IDs: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.042330865981057286 | not recorded |
| call | passed | 0.02070075203664601 | not recorded |
| teardown | passed | 0.0585730888415128 | not recorded |

</details>

<a id="case-15"></a>

<details><summary>C15 · PASS · tests/test&#95;api&#95;basic.py::test&#95;api&#95;same&#95;cycle&#95;accept&#95;and&#95;deliver</summary>

- selftest: false; roles: api; scenario tags: S-CAPACITY-SAME-CYCLE
- declared_native_seed: 441401; effective native seed: not proved by receipt.
- Native DUT: class: DUTFrontendBridge; source: /home/piyan/XS/workspace/output/task-000021/workspace/ut&#95;project/dut/FrontendBridge/&#95;&#95;init&#95;&#95;.py; matching build IDs: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.04227526509203017 | not recorded |
| call | passed | 0.013252499978989363 | not recorded |
| teardown | passed | 0.058212664909660816 | not recorded |

</details>

<a id="case-16"></a>

<details><summary>C16 · PASS · tests/test&#95;coverage&#95;closure.py::test&#95;api&#95;toggle&#95;complementary&#95;payloads</summary>

- selftest: false; roles: api; scenario tags: S-A-FIELDS, S-D-FIELDS
- declared_native_seed: 441401; effective native seed: not proved by receipt.
- Native DUT: class: DUTFrontendBridge; source: /home/piyan/XS/workspace/output/task-000021/workspace/ut&#95;project/dut/FrontendBridge/&#95;&#95;init&#95;&#95;.py; matching build IDs: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.04875132907181978 | not recorded |
| call | passed | 0.11221877788193524 | not recorded |
| teardown | passed | 0.8683705381117761 | not recorded |

</details>

<a id="case-17"></a>

<details><summary>C17 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;aux&#95;coverage&#95;local&#95;sampling&#95;control</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00010485504753887653 | not recorded |
| call | passed | 0.00045033590868115425 | not recorded |
| teardown | passed | 0.000124284066259861 | not recorded |

</details>

<a id="case-18"></a>

<details><summary>C18 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;bundle&#95;contract&#95;negative&#95;controls</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00021287985146045685 | not recorded |
| call | passed | 0.0005738930776715279 | not recorded |
| teardown | passed | 0.00012451503425836563 | not recorded |

</details>

<a id="case-19"></a>

<details><summary>C19 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;backpressure&#95;stability&#95;controls</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00010843505151569843 | not recorded |
| call | passed | 0.0020498379599303007 | not recorded |
| teardown | passed | 0.00010445201769471169 | not recorded |

</details>

<a id="case-20"></a>

<details><summary>C20 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;d&#95;no&#95;ready&#95;controls</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0001191459596157074 | not recorded |
| call | passed | 0.0006806240417063236 | not recorded |
| teardown | passed | 0.00011746096424758434 | not recorded |

</details>

<a id="case-21"></a>

<details><summary>C21 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;duplicate&#95;response&#95;control</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00010875798761844635 | not recorded |
| call | passed | 0.0007705821190029383 | not recorded |
| teardown | passed | 0.00010673003271222115 | not recorded |

</details>

<a id="case-22"></a>

<details><summary>C22 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;legal&#95;accept&#95;deliver&#95;control</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00010851002298295498 | not recorded |
| call | passed | 0.0011037068907171488 | not recorded |
| teardown | passed | 0.00011087278835475445 | not recorded |

</details>

<a id="case-23"></a>

<details><summary>C23 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;wrong&#95;field&#95;control</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00013289088383316994 | not recorded |
| call | passed | 0.0007207139860838652 | not recorded |
| teardown | passed | 0.00011587678454816341 | not recorded |

</details>

<a id="case-24"></a>

<details><summary>C24 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;wrong&#95;order&#95;control</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00011329306289553642 | not recorded |
| call | passed | 0.0009703009855002165 | not recorded |
| teardown | passed | 0.00010500987991690636 | not recorded |

</details>

<a id="case-25"></a>

<details><summary>C25 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;checker&#95;zero&#95;accept&#95;control</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0001258309930562973 | not recorded |
| call | passed | 0.0006933070253580809 | not recorded |
| teardown | passed | 0.00010427483357489109 | not recorded |

</details>

<a id="case-26"></a>

<details><summary>C26 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;backpressure&#95;recovery&#95;control</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 441401; effective native seed: not proved by receipt.
- Native DUT: class: DUTFrontendBridge; source: /home/piyan/XS/workspace/output/task-000021/workspace/ut&#95;project/dut/FrontendBridge/&#95;&#95;init&#95;&#95;.py; matching build IDs: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.05029541999101639 | not recorded |
| call | passed | 0.014912571059539914 | not recorded |
| teardown | passed | 0.06679780199192464 | not recorded |

</details>

<a id="case-27"></a>

<details><summary>C27 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;finish&#95;rejects&#95;outstanding&#95;control</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 441401; effective native seed: not proved by receipt.
- Native DUT: class: DUTFrontendBridge; source: /home/piyan/XS/workspace/output/task-000021/workspace/ut&#95;project/dut/FrontendBridge/&#95;&#95;init&#95;&#95;.py; matching build IDs: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0660360911861062 | not recorded |
| call | passed | 0.011770580895245075 | not recorded |
| teardown | passed | 0.07420964003540576 | not recorded |

</details>

<a id="case-28"></a>

<details><summary>C28 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;legal&#95;transaction&#95;controls</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 441401; effective native seed: not proved by receipt.
- Native DUT: class: DUTFrontendBridge; source: /home/piyan/XS/workspace/output/task-000021/workspace/ut&#95;project/dut/FrontendBridge/&#95;&#95;init&#95;&#95;.py; matching build IDs: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.04536461713723838 | not recorded |
| call | passed | 0.02603482687845826 | not recorded |
| teardown | passed | 0.07030576700344682 | not recorded |

</details>

<a id="case-29"></a>

<details><summary>C29 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;submit&#95;offer&#95;vs&#95;accept&#95;control</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 441401; effective native seed: not proved by receipt.
- Native DUT: class: DUTFrontendBridge; source: /home/piyan/XS/workspace/output/task-000021/workspace/ut&#95;project/dut/FrontendBridge/&#95;&#95;init&#95;&#95;.py; matching build IDs: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.05207284493371844 | not recorded |
| call | passed | 0.029118313919752836 | not recorded |
| teardown | passed | 0.07130264304578304 | not recorded |

</details>

<a id="case-30"></a>

<details><summary>C30 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;minimal&#95;legal&#95;transaction&#95;controls</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00010860105976462364 | not recorded |
| call | passed | 0.00030062999576330185 | not recorded |
| teardown | passed | 0.00010413490235805511 | not recorded |

</details>

<a id="case-31"></a>

<details><summary>C31 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;transaction&#95;field&#95;controls</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00012742704711854458 | not recorded |
| call | passed | 0.00022490182891488075 | not recorded |
| teardown | passed | 0.00010402803309261799 | not recorded |

</details>

<a id="case-32"></a>

<details><summary>C32 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;a&#95;fields&#95;burst&#95;backpressure</summary>

- selftest: false; roles: random; scenario tags: S-A-BACKPRESSURE, S-A-BURST, S-A-FIELDS, S-A-SINGLE, S-CAPACITY-A, S-CAPACITY-SAME-CYCLE, S-FIXED-ICACHE-A, S-FIXED-INSTRUNCACHE-A
- declared_native_seed: 441401; effective native seed: not proved by receipt.
- Native DUT: class: DUTFrontendBridge; source: /home/piyan/XS/workspace/output/task-000021/workspace/ut&#95;project/dut/FrontendBridge/&#95;&#95;init&#95;&#95;.py; matching build IDs: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.05657971394248307 | not recorded |
| call | passed | 0.12741916114464402 | not recorded |
| teardown | passed | 0.07962470292113721 | not recorded |

</details>

<a id="case-33"></a>

<details><summary>C33 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;d&#95;fields&#95;burst&#95;backpressure</summary>

- selftest: false; roles: random; scenario tags: S-CAPACITY-D-ICACHECTRL, S-CAPACITY-SAME-CYCLE, S-D-BACKPRESSURE-ICACHECTRL, S-D-BURST, S-D-FIELDS, S-D-NOREADY, S-D-SINGLE, S-FIXED-ICACHECTRL-D
- declared_native_seed: 441401; effective native seed: not proved by receipt.
- Native DUT: class: DUTFrontendBridge; source: /home/piyan/XS/workspace/output/task-000021/workspace/ut&#95;project/dut/FrontendBridge/&#95;&#95;init&#95;&#95;.py; matching build IDs: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.056601231917738914 | not recorded |
| call | passed | 0.06343033909797668 | not recorded |
| teardown | passed | 0.06410206202417612 | not recorded |

</details>

<a id="case-34"></a>

<details><summary>C34 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;mixed&#95;concurrency&#95;stall&#95;isolation</summary>

- selftest: false; roles: random; scenario tags: S-CAPACITY-A, S-CAPACITY-D-ICACHECTRL, S-CAPACITY-SAME-CYCLE, S-D-NOREADY, S-INDEPENDENCE-AD, S-INDEPENDENCE-STALL
- declared_native_seed: 441401; effective native seed: not proved by receipt.
- Native DUT: class: DUTFrontendBridge; source: /home/piyan/XS/workspace/output/task-000021/workspace/ut&#95;project/dut/FrontendBridge/&#95;&#95;init&#95;&#95;.py; matching build IDs: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.051411395194008946 | not recorded |
| call | passed | 0.025234613101929426 | not recorded |
| teardown | passed | 0.06651644385419786 | not recorded |

</details>

<a id="case-35"></a>

<details><summary>C35 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;d&#95;burst&#95;order&#95;all&#95;paths</summary>

- selftest: false; roles: api; scenario tags: S-D-BURST
- declared_native_seed: 441401; effective native seed: not proved by receipt.
- Native DUT: class: DUTFrontendBridge; source: /home/piyan/XS/workspace/output/task-000021/workspace/ut&#95;project/dut/FrontendBridge/&#95;&#95;init&#95;&#95;.py; matching build IDs: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.04397309198975563 | not recorded |
| call | passed | 0.07045497791841626 | not recorded |
| teardown | passed | 0.07270351913757622 | not recorded |

</details>

<a id="case-36"></a>

<details><summary>C36 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;independence&#95;stall</summary>

- selftest: false; roles: api; scenario tags: S-INDEPENDENCE-STALL
- declared_native_seed: 441401; effective native seed: not proved by receipt.
- Native DUT: class: DUTFrontendBridge; source: /home/piyan/XS/workspace/output/task-000021/workspace/ut&#95;project/dut/FrontendBridge/&#95;&#95;init&#95;&#95;.py; matching build IDs: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.052921341033652425 | not recorded |
| call | passed | 0.030006798217073083 | not recorded |
| teardown | passed | 0.09132248512469232 | not recorded |

</details>

<a id="case-37"></a>

<details><summary>C37 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;independence&#95;three&#95;paths&#95;pure&#95;a&#95;and&#95;pure&#95;d</summary>

- selftest: false; roles: api; scenario tags: S-INDEPENDENCE-AD
- declared_native_seed: 441401; effective native seed: not proved by receipt.
- Native DUT: class: DUTFrontendBridge; source: /home/piyan/XS/workspace/output/task-000021/workspace/ut&#95;project/dut/FrontendBridge/&#95;&#95;init&#95;&#95;.py; matching build IDs: b084afc81d8c91cc27f5282db1aeb79598ff308e51d3c065a2379fad39e75a90
- Waveform capture diagnostics: Native DUT produced no waveform; check trace build and registration before simulation

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0568133529741317 | not recorded |
| call | passed | 0.03226214600726962 | not recorded |
| teardown | passed | 0.07857647887431085 | not recorded |

</details>

### Run provenance and original artifacts

- Recorded runtime: python: /home/piyan/.venvs/ucagent/bin/python; toffee&#95;module: /home/piyan/.venvs/ucagent/lib/python3.12/site-packages/toffee/&#95;&#95;init&#95;&#95;.py; toffee&#95;version: 2.4.1; xcomm&#95;version: 2.1.0
- Recorded selection: keyword: ; markers: ; targets: tests
- Recorded exit code: 0 (not a hardware verdict)
- Source-map identity: files: 60; sha256: b8ee191e9510f2c61ed89234f980b27f284f5dcafd8e0cbbe780fe9171066bc5
- Receipt signature: b0a42ea65c413b67aa59d122e5cb665c9f12efa099313cadb82b236a36e80a94

The receipt and manifest retain source hashes and build identities. Equal requested or declared seeds do not establish identical native stimulus across versions.

- [results/20261225T145746Z-c9902b4a/cases.json](../results/20261225T145746Z-c9902b4a/cases.json)
- [results/20261225T145746Z-c9902b4a/junit.xml](../results/20261225T145746Z-c9902b4a/junit.xml)
- [results/20261225T145746Z-c9902b4a/manifest.json](../results/20261225T145746Z-c9902b4a/manifest.json)
- [results/20261225T145746Z-c9902b4a/receipt.json](../results/20261225T145746Z-c9902b4a/receipt.json)
- [results/20261225T145746Z-c9902b4a/stderr.log](../results/20261225T145746Z-c9902b4a/stderr.log)
- [results/20261225T145746Z-c9902b4a/stdout.log](../results/20261225T145746Z-c9902b4a/stdout.log)

<!-- toffee-ut-summary:end -->
