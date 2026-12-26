
# Verification report



## 本轮交付说明与验收边界

本节位于生成摘要块之外，用于说明实际范围、残余和下一步；生成块内的计数、覆盖与追溯表由 `UTProject(action="summary")` 从当前全量生成，未手工改写。

### 实际验收范围与结果

- 本轮实际验收仅覆盖 LqPAddrModule 当前导出端口和声明合法输入域：3 个写口（`io_wen_0..2`、`io_waddr_0..2` 限 0..95、`io_wdata_0..2` 16 位）、96 槽位 CAM 存储、释放口 `io_releaseMdata_2/io_releaseMmask_2_*` 与三个违例口 `io_releaseViolationMdata_0..2/io_releaseViolationMmask_*` 的完整 16 位相等比较；同拍使能写口地址互异、禁用写口使用合法毒化负载。无 reset 端口，未写槽位初值语义保持 open。
- 当前签名全量为 [results/20261225T170611Z-9394365c](../results/20261225T170611Z-9394365c)（`full_selection=true`，requested seed 537762，构建 `d243d4b3dff294d8f18db2d42d41065994a430580ac16cbaaf63ad71017d1472`，receipt signature `4aac4421caf386ab4e8490bafc058518921d2045aaee67d6acd4f61ca73ed7c7`）：42/42 PASS、0 FAIL、0 UNCERTAIN（28 个非 selftest 功能用例 + 14 个 selftest 设施自检）。
- 失败节点清单为空（当前运行 0 个失败 nodeid，含设施自检），因此 `docs/bugs/open/` 与 `docs/bugs/closed/` 下无在册 CASE 报告，未创建空 CASE 目录或占位 `report.md`；生成块 Bug / issue records 显示 failed case count 0、current-run issue record count 0。旧轮记录与历史运行原件保持历史原义，不当作当前全量通过依据。

### 覆盖要求、采集与复核

- 功能覆盖：当前全量 manifest 记录 `functional_groups=8`、`coverage_complete=true`；正式覆盖报告 8 组（write/timing/hold/match/ports/reuse/init/domain）覆盖点与交叉均达 goal=100%，辅助自检组以 capture=False 隔离。功能覆盖仅在检查器对真实 DUT 快照与独立 96 槽位模型比较通过后采样。
- 原生覆盖：当前全量原始计数为 line 485/487、branch 192/192、toggle 3262/3308；审阅后的有效覆盖率均达配置阈值（line 99%、branch 99%、toggle 90%），其中 2 个 line 零点（生成 wrapper 的 DPI finish 辅助 `LqPAddrModule_top.sv:817-818`）与 46 个 toggle 零点（合法域 waddr 0..95 下不可达的 `writeAddrDec_k[96..127]`，`LqPAddrModule.sv:615-617`）全部标为 justified，无 gap、无 optional 缺口，review state 为 complete。逐项理由见 [stage-evidence review](reviews/LqPAddrModule-stage-evidence.md) 与 [LqPAddrModule-static-review.md](reviews/LqPAddrModule-static-review.md)。

### 仍达标的交付条件与未达成项

- 已达成的交付条件：设施自检 14 项 PASS，验证环境与公共事务 API 就绪；当前签名全量完整执行，功能覆盖 8 组达到目标、原生覆盖审阅 complete；`UTProject(action="summary")` 已从当前全量重新生成本报告生成区与 [delivery-summary.json](delivery-summary.json)，两者与当前 receipt、manifest、CoverageInfo 及场景追溯一致。
- 未达成/待确认项（不因本报告生成而关闭）：当前为 `ut_document_mode=derive`，[设计规格](spec/design/LqPAddrModule.md) 与 [验证规格](spec/verification/LqPAddrModule.md) 的 8 项 requirements（CAM-WRITE、CAM-TIMING、CAM-HOLD、CAM-MATCH、CAM-PORTS、CAM-REUSE、CAM-INIT、CAM-DOMAIN）全部为 inferred/open，无设计 owner 独立确认来源；O-1..O-4 待用户或设计 owner 确认。
- out-of-domain 场景保持不纳入合法激励与正向覆盖：S-PORTS-CROPPED（releaseM port 0/1 与 violationMmask/violationCheckLine 未导出）、S-DOMAIN-OUT-OF-RANGE（waddr 96..127 越界）、S-DOMAIN-CONFLICT（同拍同地址多写为源码断言禁止的非法输入）。
- 未关闭 gap/open：CAM-INIT 的未写槽位初值查询语义（无 reset，`data_*` 无初值；S-INIT-PREAMBLE 只比较已写槽位并由 written_bitmask 屏蔽未写槽）；S-TIMING-EDGE 中 `LoadQueueRAR.scala:123-124` “PAddr write needs 2 cycles” 注释与生成 RTL 单上升沿可见的差异保持 gap，需 owner 确认注释含义及独立时序规格。
- 静态候选 5 个保持原判：`S-TIMING-2CYCLE-1`、`S-INIT-UNWRITTEN-1` 为 unconfirmed（依赖 O-1/O-2 及初值语义确认）；`S-CONFLICT-OR-1`、`S-WADDR-RANGE-1`、`S-PORTS-CROPPED-1` 为 out-of-domain；无 confirmed rtl 候选，也无与失败 nodeid 对应的 Bug 报告。详见 [LqPAddrModule-static-review.md](reviews/LqPAddrModule-static-review.md)。

### 设施自检与下一步

- 设施自检：当前全量含 14 项 selftest 全部 PASS，覆盖端口绑定、事务合法域校验、检查器负对照、完成义务与重复驱动控制、保持/毒化/复用比较链、时序前后沿采样与写查询冒烟。设施就绪不等于全部行为已由 DUT 比较证明。
- 下一步：设计 owner 提供独立规格或确认 O-1..O-4（含无 reset 未写槽位初值语义、`LoadQueueRAR.scala:123-124` 两拍注释含义、waddr 96..127 与同拍同地址多写是否需定义行为、releaseM port 0/1 与 violationM 等裁剪端口是否属父块其他变体）；确认后再决定是否扩展合法输入域、重新定义场景并补充定向/随机用例与原生覆盖审阅。若仅需复核当前合法域验证，可直接引用本报告和当前全量原件。
- 残余关闭条件：全部 inferred/open requirements 获得可引用独立来源；gap/open 项（CAM-INIT、S-TIMING-EDGE 注释差异）得到 owner 裁定或补充独立实验；静态候选按结论关闭或重分类。结论：本报告只覆盖 LqPAddrModule 当前导出端口与声明合法输入域，不构成父块过滤、partial-address 编码或整机硬件验收通过；未确认规则不写成已确认，出域与未验证项不静默消失。当前全量无原始 FAIL，但受未确认规格约束，交付状态仍按工具真实证据保持 INCOMPLETE。

<!-- toffee-ut-summary:start -->

## ToffeeUT result

**Delivery status: INCOMPLETE**

- Run: [results/20261225T170611Z-9394365c](../results/20261225T170611Z-9394365c)
- Full selection: true; requested seed: 537762
- Full machine evidence: [delivery-summary.json](delivery-summary.json)

Counts are exact pytest nodeids. Non-selftest means functional-candidate selection, not proof of implementation or checking. Exit code 0 and coverage hits are not hardware PASS.

| Case population | Total | Raw outcomes |
|---|---:|---|
| all | 42 | PASS: 42 |
| functional | 28 | PASS: 28 |
| selftest | 14 | PASS: 14 |

### Scope and evidence gaps

- Unconfirmed requirements: CAM-WRITE, CAM-TIMING, CAM-HOLD, CAM-MATCH, CAM-PORTS, CAM-REUSE, CAM-INIT, CAM-DOMAIN
- Scope exclusions: S-PORTS-CROPPED, S-DOMAIN-OUT-OF-RANGE, S-DOMAIN-CONFLICT, static:S-TIMING-2CYCLE-1, static:S-CONFLICT-OR-1, static:S-WADDR-RANGE-1, static:S-INIT-UNWRITTEN-1, static:S-PORTS-CROPPED-1
- Static candidates: id: S-TIMING-2CYCLE-1; source: LqPAddrModule/LoadQueueRAR.scala; status: unconfirmed, id: S-CONFLICT-OR-1; source: LqPAddrModule/LqPAddrModule.sv; status: out-of-domain, id: S-WADDR-RANGE-1; source: LqPAddrModule/LqPAddrModule.sv; status: out-of-domain, id: S-INIT-UNWRITTEN-1; source: LqPAddrModule/LqPAddrModule.sv; status: unconfirmed, id: S-PORTS-CROPPED-1; source: LqPAddrModule/LqPAddrModule.sv; status: out-of-domain

Functional coverage target met: true. Native coverage required: true; review state: complete.

| Native metric | Collection | Hit / found | Zero points | Raw | Effective | Justified | Optional gaps | Target |
|---|---|---:|---:|---:|---:|---:|---:|---|
| line | collected | 485 / 487 | 2 | 99.59% | 100.00% | 2 | 0 | 99% (met) |
| branch | collected | 192 / 192 | 0 | 100.00% | 100.00% | 0 | 0 | 99% (met) |
| toggle | collected | 3262 / 3308 | 46 | 98.61% | 100.00% | 46 | 0 | 90% (met) |

Coverage artifacts: [/home/piyan/XS/workspace/output/task-000026/workspace/ut&#95;project/results/20261225T170611Z-9394365c/functional-coverage.json](../results/20261225T170611Z-9394365c/functional-coverage.json); [/home/piyan/XS/workspace/output/task-000026/workspace/ut&#95;project/results/20261225T170611Z-9394365c/coverage.html](../results/20261225T170611Z-9394365c/coverage.html); [/home/piyan/XS/workspace/output/task-000026/workspace/ut&#95;project/results/20261225T170611Z-9394365c/native/d243d4b3dff294d8f18db2d42d41065994a430580ac16cbaaf63ad71017d1472/coverage.dat](../results/20261225T170611Z-9394365c/native/d243d4b3dff294d8f18db2d42d41065994a430580ac16cbaaf63ad71017d1472/coverage.dat)

### Scenario-to-case traceability

Each row is a planned contract. Matches are non-selftest cases with a tagged, passed/failed call phase, not proof of native execution or field checking. Raw outcomes are not requirement verdicts; rows can share nodeids.

Maintained contracts: [design](spec/design/LqPAddrModule.md); [verification](spec/verification/LqPAddrModule.md); [manual reviews](reviews).

| Scenario | Requirement / basis | Source | Scope / reason | Call-phase cases | Raw outcomes |
|---|---|---|---|---|---|
| S-DOMAIN-CONFLICT | CAM-DOMAIN / open | [LqPAddrModule/LoadQueueRAR.scala:143-167; LqPAddrModule/LoadQueueData.scala:127-132; LqPAddrModule/design&#95;&#95;cam.md&#35;合法域、未知值与采样](../../LqPAddrModule/LoadQueueRAR.scala%3A143-167%3B%20LqPAddrModule/LoadQueueData.scala%3A127-132%3B%20LqPAddrModule/design__cam.md#%E5%90%88%E6%B3%95%E5%9F%9F%E3%80%81%E6%9C%AA%E7%9F%A5%E5%80%BC%E4%B8%8E%E9%87%87%E6%A0%B7) | out-of-domain / 同拍同地址多写是源码断言禁止的非法输入（LoadQueueData.scala:127-132），父块分配互异槽位；生成 RTL 不保留断言且无独立优先级规格，不作为合法激励或正向覆盖。 | No matching call-phase candidates recorded | — |
| S-DOMAIN-LEGAL-BOUNDS | CAM-DOMAIN / open | [LqPAddrModule/LoadQueueRAR.scala:143-167; LqPAddrModule/LoadQueueData.scala:127-132; LqPAddrModule/design&#95;&#95;cam.md&#35;合法域、未知值与采样](../../LqPAddrModule/LoadQueueRAR.scala%3A143-167%3B%20LqPAddrModule/LoadQueueData.scala%3A127-132%3B%20LqPAddrModule/design__cam.md#%E5%90%88%E6%B3%95%E5%9F%9F%E3%80%81%E6%9C%AA%E7%9F%A5%E5%80%BC%E4%B8%8E%E9%87%87%E6%A0%B7) | active | [C40](#case-40) | PASS: 1 |
| S-DOMAIN-OUT-OF-RANGE | CAM-DOMAIN / open | [LqPAddrModule/LoadQueueRAR.scala:143-167; LqPAddrModule/LoadQueueData.scala:127-132; LqPAddrModule/design&#95;&#95;cam.md&#35;合法域、未知值与采样](../../LqPAddrModule/LoadQueueRAR.scala%3A143-167%3B%20LqPAddrModule/LoadQueueData.scala%3A127-132%3B%20LqPAddrModule/design__cam.md#%E5%90%88%E6%B3%95%E5%9F%9F%E3%80%81%E6%9C%AA%E7%9F%A5%E5%80%BC%E4%B8%8E%E9%87%87%E6%A0%B7) | out-of-domain / 7 位 waddr 的 96..127 超出合法域 0..95；父块 freeList 保证合法索引，生成 RTL 仅切片 95:0 参与写入且无正向语义保证；待用户/设计 owner 确认 O-4，不把越界探针当正常功能反例。 | No matching call-phase candidates recorded | — |
| S-HOLD-DISABLED-POISON | CAM-HOLD / inferred | [LqPAddrModule/design&#95;&#95;cam.md&#35;人类可读功能点与用例义务 (CAM-HOLD); LqPAddrModule/LqPAddrModule.sv:615-617,1194-1675](../../LqPAddrModule/design__cam.md#%E4%BA%BA%E7%B1%BB%E5%8F%AF%E8%AF%BB%E5%8A%9F%E8%83%BD%E7%82%B9%E4%B8%8E%E7%94%A8%E4%BE%8B%E4%B9%89%E5%8A%A1%20%28CAM-HOLD%29%3B%20LqPAddrModule%2FLqPAddrModule.sv%3A615-617%2C1194-1675) | active | [C3](#case-3), [C2](#case-2), [C32](#case-32) | PASS: 3 |
| S-HOLD-IDLE | CAM-HOLD / inferred | [LqPAddrModule/design&#95;&#95;cam.md&#35;人类可读功能点与用例义务 (CAM-HOLD); LqPAddrModule/LqPAddrModule.sv:615-617,1194-1675](../../LqPAddrModule/design__cam.md#%E4%BA%BA%E7%B1%BB%E5%8F%AF%E8%AF%BB%E5%8A%9F%E8%83%BD%E7%82%B9%E4%B8%8E%E7%94%A8%E4%BE%8B%E4%B9%89%E5%8A%A1%20%28CAM-HOLD%29%3B%20LqPAddrModule%2FLqPAddrModule.sv%3A615-617%2C1194-1675) | active | [C6](#case-6) | PASS: 1 |
| S-INIT-PREAMBLE | CAM-INIT / open | [LqPAddrModule/LoadQueueData.scala:71; LqPAddrModule/LqPAddrModule.sv:46-445,1194-1675; LqPAddrModule/design&#95;&#95;cam.md&#35;合法域、未知值与采样](../../LqPAddrModule/LoadQueueData.scala%3A71%3B%20LqPAddrModule/LqPAddrModule.sv%3A46-445%2C1194-1675%3B%20LqPAddrModule/design__cam.md#%E5%90%88%E6%B3%95%E5%9F%9F%E3%80%81%E6%9C%AA%E7%9F%A5%E5%80%BC%E4%B8%8E%E9%87%87%E6%A0%B7) | active | [C7](#case-7) | PASS: 1 |
| S-MATCH-KEY-BOUNDARY | CAM-MATCH / inferred | [LqPAddrModule/design&#95;&#95;cam.md&#35;人类可读功能点与用例义务 (CAM-MATCH); LqPAddrModule/LoadQueueData.scala:152-180; LqPAddrModule/LqPAddrModule.sv:2079-2462](../../LqPAddrModule/design__cam.md#%E4%BA%BA%E7%B1%BB%E5%8F%AF%E8%AF%BB%E5%8A%9F%E8%83%BD%E7%82%B9%E4%B8%8E%E7%94%A8%E4%BE%8B%E4%B9%89%E5%8A%A1%20%28CAM-MATCH%29%3B%20LqPAddrModule%2FLoadQueueData.scala%3A152-180%3B%20LqPAddrModule%2FLqPAddrModule.sv%3A2079-2462) | active | [C8](#case-8) | PASS: 1 |
| S-MATCH-RELEASE | CAM-MATCH / inferred | [LqPAddrModule/design&#95;&#95;cam.md&#35;人类可读功能点与用例义务 (CAM-MATCH); LqPAddrModule/LoadQueueData.scala:152-180; LqPAddrModule/LqPAddrModule.sv:2079-2462](../../LqPAddrModule/design__cam.md#%E4%BA%BA%E7%B1%BB%E5%8F%AF%E8%AF%BB%E5%8A%9F%E8%83%BD%E7%82%B9%E4%B8%8E%E7%94%A8%E4%BE%8B%E4%B9%89%E5%8A%A1%20%28CAM-MATCH%29%3B%20LqPAddrModule%2FLoadQueueData.scala%3A152-180%3B%20LqPAddrModule%2FLqPAddrModule.sv%3A2079-2462) | active | [C10](#case-10), [C35](#case-35) | PASS: 2 |
| S-MATCH-VIOL | CAM-MATCH / inferred | [LqPAddrModule/design&#95;&#95;cam.md&#35;人类可读功能点与用例义务 (CAM-MATCH); LqPAddrModule/LoadQueueData.scala:152-180; LqPAddrModule/LqPAddrModule.sv:2079-2462](../../LqPAddrModule/design__cam.md#%E4%BA%BA%E7%B1%BB%E5%8F%AF%E8%AF%BB%E5%8A%9F%E8%83%BD%E7%82%B9%E4%B8%8E%E7%94%A8%E4%BE%8B%E4%B9%89%E5%8A%A1%20%28CAM-MATCH%29%3B%20LqPAddrModule%2FLoadQueueData.scala%3A152-180%3B%20LqPAddrModule%2FLqPAddrModule.sv%3A2079-2462) | active | [C14](#case-14), [C37](#case-37) | PASS: 2 |
| S-PORTS-CROPPED | CAM-PORTS / inferred | [LqPAddrModule/design&#95;&#95;cam.md&#35;人类可读功能点与用例义务 (CAM-PORTS), &#35;业务含义与真实边界; LqPAddrModule/LoadQueueRAR.scala:226-258](../../LqPAddrModule/design__cam.md#%E4%BA%BA%E7%B1%BB%E5%8F%AF%E8%AF%BB%E5%8A%9F%E8%83%BD%E7%82%B9%E4%B8%8E%E7%94%A8%E4%BE%8B%E4%B9%89%E5%8A%A1%20%28CAM-PORTS%29%2C%20%23%E4%B8%9A%E5%8A%A1%E5%90%AB%E4%B9%89%E4%B8%8E%E7%9C%9F%E5%AE%9E%E8%BE%B9%E7%95%8C%3B%20LqPAddrModule%2FLoadQueueRAR.scala%3A226-258) | out-of-domain / 生成端口不存在 releaseM port0/1 与 violationMmask/violationCheckLine（enableCacheLineCheck=false、paddrOffset=0，父块只消费 releaseM port2）；无合法驱动/观察点，不是已通过或遗漏，承接方为父块/其他变体；待确认 O-1/O-4 后再决定是否扩展。 | No matching call-phase candidates recorded | — |
| S-PORTS-INDEP | CAM-PORTS / inferred | [LqPAddrModule/design&#95;&#95;cam.md&#35;人类可读功能点与用例义务 (CAM-PORTS), &#35;业务含义与真实边界; LqPAddrModule/LoadQueueRAR.scala:226-258](../../LqPAddrModule/design__cam.md#%E4%BA%BA%E7%B1%BB%E5%8F%AF%E8%AF%BB%E5%8A%9F%E8%83%BD%E7%82%B9%E4%B8%8E%E7%94%A8%E4%BE%8B%E4%B9%89%E5%8A%A1%20%28CAM-PORTS%29%2C%20%23%E4%B8%9A%E5%8A%A1%E5%90%AB%E4%B9%89%E4%B8%8E%E7%9C%9F%E5%AE%9E%E8%BE%B9%E7%95%8C%3B%20LqPAddrModule%2FLoadQueueRAR.scala%3A226-258) | active | [C5](#case-5), [C33](#case-33) | PASS: 2 |
| S-REUSE-CROSS-BANK | CAM-REUSE / inferred | [LqPAddrModule/design&#95;&#95;cam.md&#35;人类可读功能点与用例义务 (CAM-REUSE); LqPAddrModule/LoadQueueData.scala:110-124; LqPAddrModule/LqPAddrModule.sv:1194-1675](../../LqPAddrModule/design__cam.md#%E4%BA%BA%E7%B1%BB%E5%8F%AF%E8%AF%BB%E5%8A%9F%E8%83%BD%E7%82%B9%E4%B8%8E%E7%94%A8%E4%BE%8B%E4%B9%89%E5%8A%A1%20%28CAM-REUSE%29%3B%20LqPAddrModule%2FLoadQueueData.scala%3A110-124%3B%20LqPAddrModule%2FLqPAddrModule.sv%3A1194-1675) | active | [C31](#case-31), [C39](#case-39) | PASS: 2 |
| S-REUSE-SAME-SLOT | CAM-REUSE / inferred | [LqPAddrModule/design&#95;&#95;cam.md&#35;人类可读功能点与用例义务 (CAM-REUSE); LqPAddrModule/LoadQueueData.scala:110-124; LqPAddrModule/LqPAddrModule.sv:1194-1675](../../LqPAddrModule/design__cam.md#%E4%BA%BA%E7%B1%BB%E5%8F%AF%E8%AF%BB%E5%8A%9F%E8%83%BD%E7%82%B9%E4%B8%8E%E7%94%A8%E4%BE%8B%E4%B9%89%E5%8A%A1%20%28CAM-REUSE%29%3B%20LqPAddrModule%2FLoadQueueData.scala%3A110-124%3B%20LqPAddrModule%2FLqPAddrModule.sv%3A1194-1675) | active | [C1](#case-1), [C30](#case-30) | PASS: 2 |
| S-TIMING-EDGE | CAM-TIMING / inferred | [LqPAddrModule/design&#95;&#95;cam.md&#35;合法域、未知值与采样; LqPAddrModule/LoadQueueRAR.scala:109,123-124; LqPAddrModule/LoadQueueData.scala:94-98; LqPAddrModule/LqPAddrModule.sv:1194-1675; LqPAddrModule/DelayNWithValid&#95;14.sv:7; LqPAddrModule/DelayN&#95;159.sv:7](../../LqPAddrModule/design__cam.md#%E5%90%88%E6%B3%95%E5%9F%9F%E3%80%81%E6%9C%AA%E7%9F%A5%E5%80%BC%E4%B8%8E%E9%87%87%E6%A0%B7%3B%20LqPAddrModule%2FLoadQueueRAR.scala%3A109%2C123-124%3B%20LqPAddrModule%2FLoadQueueData.scala%3A94-98%3B%20LqPAddrModule%2FLqPAddrModule.sv%3A1194-1675%3B%20LqPAddrModule%2FDelayNWithValid_14.sv%3A7%3B%20LqPAddrModule%2FDelayN_159.sv%3A7) | active | [C15](#case-15) | PASS: 1 |
| S-WRITE-PARALLEL | CAM-WRITE / inferred | [LqPAddrModule/design&#95;&#95;cam.md&#35;人类可读功能点与用例义务 (CAM-WRITE); LqPAddrModule/LoadQueueData.scala:77-125; LqPAddrModule/LqPAddrModule.sv:615-617,1194-1675](../../LqPAddrModule/design__cam.md#%E4%BA%BA%E7%B1%BB%E5%8F%AF%E8%AF%BB%E5%8A%9F%E8%83%BD%E7%82%B9%E4%B8%8E%E7%94%A8%E4%BE%8B%E4%B9%89%E5%8A%A1%20%28CAM-WRITE%29%3B%20LqPAddrModule%2FLoadQueueData.scala%3A77-125%3B%20LqPAddrModule%2FLqPAddrModule.sv%3A615-617%2C1194-1675) | active | [C34](#case-34), [C41](#case-41) | PASS: 2 |
| S-WRITE-SINGLE | CAM-WRITE / inferred | [LqPAddrModule/design&#95;&#95;cam.md&#35;人类可读功能点与用例义务 (CAM-WRITE); LqPAddrModule/LoadQueueData.scala:77-125; LqPAddrModule/LqPAddrModule.sv:615-617,1194-1675](../../LqPAddrModule/design__cam.md#%E4%BA%BA%E7%B1%BB%E5%8F%AF%E8%AF%BB%E5%8A%9F%E8%83%BD%E7%82%B9%E4%B8%8E%E7%94%A8%E4%BE%8B%E4%B9%89%E5%8A%A1%20%28CAM-WRITE%29%3B%20LqPAddrModule%2FLoadQueueData.scala%3A77-125%3B%20LqPAddrModule%2FLqPAddrModule.sv%3A615-617%2C1194-1675) | active | [C9](#case-9), [C11](#case-11), [C12](#case-12), [C13](#case-13), [C4](#case-4), [C36](#case-36) | PASS: 6 |
| S-WRITE-SLOT-SWEEP | CAM-WRITE / inferred | [LqPAddrModule/design&#95;&#95;cam.md&#35;人类可读功能点与用例义务 (CAM-WRITE); LqPAddrModule/LoadQueueData.scala:77-125; LqPAddrModule/LqPAddrModule.sv:615-617,1194-1675](../../LqPAddrModule/design__cam.md#%E4%BA%BA%E7%B1%BB%E5%8F%AF%E8%AF%BB%E5%8A%9F%E8%83%BD%E7%82%B9%E4%B8%8E%E7%94%A8%E4%BE%8B%E4%B9%89%E5%8A%A1%20%28CAM-WRITE%29%3B%20LqPAddrModule%2FLoadQueueData.scala%3A77-125%3B%20LqPAddrModule%2FLqPAddrModule.sv%3A615-617%2C1194-1675) | active | [C19](#case-19), [C38](#case-38) | PASS: 2 |

### Bug / issue records

Failed case count: 0. Current-run issue record count: 0. Independent root-cause count: not established. Each current failure needs its own CASE report.

### Detailed cases

Look up the exact nodeid in [cases.json](../results/20261225T170611Z-9394365c/cases.json) for full phase fields, capture text and truncation counts. Scenario tags refer to the planned contracts above. Implementation status, accepted stimulus, actual comparisons and per-UID completion are not established by this run receipt. Captured messages are not parsed into comparisons, completion or effective seed evidence. Waveform links do not prove analysis or continued file availability.

<a id="case-1"></a>

<details><summary>C1 · PASS · tests/test&#95;api&#95;functional.py::test&#95;adjacent&#95;cycle&#95;same&#95;slot&#95;overwrite&#95;has&#95;no&#95;stale&#95;key</summary>

- selftest: false; roles: api; scenario tags: S-REUSE-SAME-SLOT
- declared_native_seed: 537762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqPAddrModule; source: /home/piyan/XS/workspace/output/task-000026/workspace/ut&#95;project/dut/LqPAddrModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: d243d4b3dff294d8f18db2d42d41065994a430580ac16cbaaf63ad71017d1472
- Waveform: [results/20261225T170611Z-9394365c/waveforms/main/dut-12.fst](../results/20261225T170611Z-9394365c/waveforms/main/dut-12.fst); DUT: class: DUTLqPAddrModule; source: /home/piyan/XS/workspace/output/task-000026/workspace/ut&#95;project/dut/LqPAddrModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.47302074008621275 | not recorded |
| call | passed | 0.12112705782055855 | not recorded |
| teardown | passed | 0.5386412600055337 | not recorded |

</details>

<a id="case-2"></a>

<details><summary>C2 · PASS · tests/test&#95;api&#95;functional.py::test&#95;all&#95;disabled&#95;poison&#95;cycle&#95;with&#95;multi&#95;hit&#95;query&#95;holds&#95;state</summary>

- selftest: false; roles: api; scenario tags: S-HOLD-DISABLED-POISON
- declared_native_seed: 537762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqPAddrModule; source: /home/piyan/XS/workspace/output/task-000026/workspace/ut&#95;project/dut/LqPAddrModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: d243d4b3dff294d8f18db2d42d41065994a430580ac16cbaaf63ad71017d1472
- Waveform: [results/20261225T170611Z-9394365c/waveforms/main/dut-7.fst](../results/20261225T170611Z-9394365c/waveforms/main/dut-7.fst); DUT: class: DUTLqPAddrModule; source: /home/piyan/XS/workspace/output/task-000026/workspace/ut&#95;project/dut/LqPAddrModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.5386619679629803 | not recorded |
| call | passed | 0.04506479389965534 | not recorded |
| teardown | passed | 0.7040938402060419 | not recorded |

</details>

<a id="case-3"></a>

<details><summary>C3 · PASS · tests/test&#95;api&#95;functional.py::test&#95;disabled&#95;write&#95;ports&#95;do&#95;not&#95;modify&#95;storage</summary>

- selftest: false; roles: api; scenario tags: S-HOLD-DISABLED-POISON
- declared_native_seed: 537762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqPAddrModule; source: /home/piyan/XS/workspace/output/task-000026/workspace/ut&#95;project/dut/LqPAddrModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: d243d4b3dff294d8f18db2d42d41065994a430580ac16cbaaf63ad71017d1472
- Waveform: [results/20261225T170611Z-9394365c/waveforms/main/dut-6.fst](../results/20261225T170611Z-9394365c/waveforms/main/dut-6.fst); DUT: class: DUTLqPAddrModule; source: /home/piyan/XS/workspace/output/task-000026/workspace/ut&#95;project/dut/LqPAddrModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.04383731307461858 | not recorded |
| call | passed | 0.04913837183266878 | not recorded |
| teardown | passed | 0.3314391861204058 | not recorded |

</details>

<a id="case-4"></a>

<details><summary>C4 · PASS · tests/test&#95;api&#95;functional.py::test&#95;finish&#95;requires&#95;acceptance&#95;and&#95;quiesce&#95;leaves&#95;no&#95;side&#95;effect</summary>

- selftest: false; roles: api; scenario tags: S-WRITE-SINGLE
- declared_native_seed: 537762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqPAddrModule; source: /home/piyan/XS/workspace/output/task-000026/workspace/ut&#95;project/dut/LqPAddrModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: d243d4b3dff294d8f18db2d42d41065994a430580ac16cbaaf63ad71017d1472
- Waveform: [results/20261225T170611Z-9394365c/waveforms/main/dut-14.fst](../results/20261225T170611Z-9394365c/waveforms/main/dut-14.fst); DUT: class: DUTLqPAddrModule; source: /home/piyan/XS/workspace/output/task-000026/workspace/ut&#95;project/dut/LqPAddrModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.045105656143277884 | not recorded |
| call | passed | 0.29855478811077774 | not recorded |
| teardown | passed | 0.6928113580215722 | not recorded |

</details>

<a id="case-5"></a>

<details><summary>C5 · PASS · tests/test&#95;api&#95;functional.py::test&#95;four&#95;query&#95;ports&#95;are&#95;independent&#95;in&#95;same&#95;window</summary>

- selftest: false; roles: api; scenario tags: S-PORTS-INDEP
- declared_native_seed: 537762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqPAddrModule; source: /home/piyan/XS/workspace/output/task-000026/workspace/ut&#95;project/dut/LqPAddrModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: d243d4b3dff294d8f18db2d42d41065994a430580ac16cbaaf63ad71017d1472
- Waveform: [results/20261225T170611Z-9394365c/waveforms/main/dut-11.fst](../results/20261225T170611Z-9394365c/waveforms/main/dut-11.fst); DUT: class: DUTLqPAddrModule; source: /home/piyan/XS/workspace/output/task-000026/workspace/ut&#95;project/dut/LqPAddrModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.047882796032354236 | not recorded |
| call | passed | 0.11657491885125637 | not recorded |
| teardown | passed | 0.08935664501041174 | not recorded |

</details>

<a id="case-6"></a>

<details><summary>C6 · PASS · tests/test&#95;api&#95;functional.py::test&#95;idle&#95;cycles&#95;hold&#95;state&#95;and&#95;query&#95;results</summary>

- selftest: false; roles: api; scenario tags: S-HOLD-IDLE
- declared_native_seed: 537762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqPAddrModule; source: /home/piyan/XS/workspace/output/task-000026/workspace/ut&#95;project/dut/LqPAddrModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: d243d4b3dff294d8f18db2d42d41065994a430580ac16cbaaf63ad71017d1472
- Waveform: [results/20261225T170611Z-9394365c/waveforms/main/dut-5.fst](../results/20261225T170611Z-9394365c/waveforms/main/dut-5.fst); DUT: class: DUTLqPAddrModule; source: /home/piyan/XS/workspace/output/task-000026/workspace/ut&#95;project/dut/LqPAddrModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.28774516098201275 | not recorded |
| call | passed | 0.05530711798928678 | not recorded |
| teardown | passed | 0.22003230708651245 | not recorded |

</details>

<a id="case-7"></a>

<details><summary>C7 · PASS · tests/test&#95;api&#95;functional.py::test&#95;init&#95;preamble&#95;masks&#95;unwritten&#95;slots&#95;and&#95;establishes&#95;state</summary>

- selftest: false; roles: api; scenario tags: S-INIT-PREAMBLE
- declared_native_seed: 537762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqPAddrModule; source: /home/piyan/XS/workspace/output/task-000026/workspace/ut&#95;project/dut/LqPAddrModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: d243d4b3dff294d8f18db2d42d41065994a430580ac16cbaaf63ad71017d1472
- Waveform: [results/20261225T170611Z-9394365c/waveforms/main/dut-13.fst](../results/20261225T170611Z-9394365c/waveforms/main/dut-13.fst); DUT: class: DUTLqPAddrModule; source: /home/piyan/XS/workspace/output/task-000026/workspace/ut&#95;project/dut/LqPAddrModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.12888829316943884 | not recorded |
| call | passed | 0.2160041758324951 | not recorded |
| teardown | passed | 0.2355838310904801 | not recorded |

</details>

<a id="case-8"></a>

<details><summary>C8 · PASS · tests/test&#95;api&#95;functional.py::test&#95;key&#95;boundary&#95;requires&#95;full&#95;16bit&#95;equality</summary>

- selftest: false; roles: api; scenario tags: S-MATCH-KEY-BOUNDARY
- declared_native_seed: 537762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqPAddrModule; source: /home/piyan/XS/workspace/output/task-000026/workspace/ut&#95;project/dut/LqPAddrModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: d243d4b3dff294d8f18db2d42d41065994a430580ac16cbaaf63ad71017d1472
- Waveform: [results/20261225T170611Z-9394365c/waveforms/main/dut-10.fst](../results/20261225T170611Z-9394365c/waveforms/main/dut-10.fst); DUT: class: DUTLqPAddrModule; source: /home/piyan/XS/workspace/output/task-000026/workspace/ut&#95;project/dut/LqPAddrModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.05517360707744956 | not recorded |
| call | passed | 0.6688731990288943 | not recorded |
| teardown | passed | 0.22470976901240647 | not recorded |

</details>

<a id="case-9"></a>

<details><summary>C9 · PASS · tests/test&#95;api&#95;functional.py::test&#95;minimal&#95;legal&#95;transaction&#95;phases&#95;and&#95;fixed&#95;expected</summary>

- selftest: false; roles: api; scenario tags: S-WRITE-SINGLE
- declared_native_seed: 537762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqPAddrModule; source: /home/piyan/XS/workspace/output/task-000026/workspace/ut&#95;project/dut/LqPAddrModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: d243d4b3dff294d8f18db2d42d41065994a430580ac16cbaaf63ad71017d1472
- Waveform: [results/20261225T170611Z-9394365c/waveforms/main/dut-0.fst](../results/20261225T170611Z-9394365c/waveforms/main/dut-0.fst); DUT: class: DUTLqPAddrModule; source: /home/piyan/XS/workspace/output/task-000026/workspace/ut&#95;project/dut/LqPAddrModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.05995485093444586 | not recorded |
| call | passed | 0.01723774685524404 | not recorded |
| teardown | passed | 1.2403620770201087 | not recorded |

</details>

<a id="case-10"></a>

<details><summary>C10 · PASS · tests/test&#95;api&#95;functional.py::test&#95;release&#95;port2&#95;full&#95;equality&#95;and&#95;no&#95;cross&#95;port&#95;mapping</summary>

- selftest: false; roles: api; scenario tags: S-MATCH-RELEASE
- declared_native_seed: 537762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqPAddrModule; source: /home/piyan/XS/workspace/output/task-000026/workspace/ut&#95;project/dut/LqPAddrModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: d243d4b3dff294d8f18db2d42d41065994a430580ac16cbaaf63ad71017d1472
- Waveform: [results/20261225T170611Z-9394365c/waveforms/main/dut-9.fst](../results/20261225T170611Z-9394365c/waveforms/main/dut-9.fst); DUT: class: DUTLqPAddrModule; source: /home/piyan/XS/workspace/output/task-000026/workspace/ut&#95;project/dut/LqPAddrModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.6525650480762124 | not recorded |
| call | passed | 0.14332345919683576 | not recorded |
| teardown | passed | 0.5229262290522456 | not recorded |

</details>

<a id="case-11"></a>

<details><summary>C11 · PASS · tests/test&#95;api&#95;functional.py::test&#95;single&#95;write&#95;routes&#95;target&#95;slot&#95;only&#91;0-0-1-1&#93;</summary>

- selftest: false; roles: api; scenario tags: S-WRITE-SINGLE
- declared_native_seed: 537762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqPAddrModule; source: /home/piyan/XS/workspace/output/task-000026/workspace/ut&#95;project/dut/LqPAddrModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: d243d4b3dff294d8f18db2d42d41065994a430580ac16cbaaf63ad71017d1472
- Waveform: [results/20261225T170611Z-9394365c/waveforms/main/dut-1.fst](../results/20261225T170611Z-9394365c/waveforms/main/dut-1.fst); DUT: class: DUTLqPAddrModule; source: /home/piyan/XS/workspace/output/task-000026/workspace/ut&#95;project/dut/LqPAddrModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.2661644860636443 | not recorded |
| call | passed | 0.036738134920597076 | not recorded |
| teardown | passed | 0.6934937969781458 | not recorded |

</details>

<a id="case-12"></a>

<details><summary>C12 · PASS · tests/test&#95;api&#95;functional.py::test&#95;single&#95;write&#95;routes&#95;target&#95;slot&#95;only&#91;1-11-2-12&#93;</summary>

- selftest: false; roles: api; scenario tags: S-WRITE-SINGLE
- declared_native_seed: 537762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqPAddrModule; source: /home/piyan/XS/workspace/output/task-000026/workspace/ut&#95;project/dut/LqPAddrModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: d243d4b3dff294d8f18db2d42d41065994a430580ac16cbaaf63ad71017d1472
- Waveform: [results/20261225T170611Z-9394365c/waveforms/main/dut-2.fst](../results/20261225T170611Z-9394365c/waveforms/main/dut-2.fst); DUT: class: DUTLqPAddrModule; source: /home/piyan/XS/workspace/output/task-000026/workspace/ut&#95;project/dut/LqPAddrModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.4211853470187634 | not recorded |
| call | passed | 0.07087683002464473 | not recorded |
| teardown | passed | 1.744314098963514 | not recorded |

</details>

<a id="case-13"></a>

<details><summary>C13 · PASS · tests/test&#95;api&#95;functional.py::test&#95;single&#95;write&#95;routes&#95;target&#95;slot&#95;only&#91;2-95-0-94&#93;</summary>

- selftest: false; roles: api; scenario tags: S-WRITE-SINGLE
- declared_native_seed: 537762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqPAddrModule; source: /home/piyan/XS/workspace/output/task-000026/workspace/ut&#95;project/dut/LqPAddrModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: d243d4b3dff294d8f18db2d42d41065994a430580ac16cbaaf63ad71017d1472
- Waveform: [results/20261225T170611Z-9394365c/waveforms/main/dut-3.fst](../results/20261225T170611Z-9394365c/waveforms/main/dut-3.fst); DUT: class: DUTLqPAddrModule; source: /home/piyan/XS/workspace/output/task-000026/workspace/ut&#95;project/dut/LqPAddrModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 1.1327080810442567 | not recorded |
| call | passed | 0.1744231330230832 | not recorded |
| teardown | passed | 0.7733526909723878 | not recorded |

</details>

<a id="case-14"></a>

<details><summary>C14 · PASS · tests/test&#95;api&#95;functional.py::test&#95;violation&#95;ports&#95;full&#95;16bit&#95;equality&#95;masks</summary>

- selftest: false; roles: api; scenario tags: S-MATCH-VIOL
- declared_native_seed: 537762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqPAddrModule; source: /home/piyan/XS/workspace/output/task-000026/workspace/ut&#95;project/dut/LqPAddrModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: d243d4b3dff294d8f18db2d42d41065994a430580ac16cbaaf63ad71017d1472
- Waveform: [results/20261225T170611Z-9394365c/waveforms/main/dut-8.fst](../results/20261225T170611Z-9394365c/waveforms/main/dut-8.fst); DUT: class: DUTLqPAddrModule; source: /home/piyan/XS/workspace/output/task-000026/workspace/ut&#95;project/dut/LqPAddrModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.052770892856642604 | not recorded |
| call | passed | 0.04930236213840544 | not recorded |
| teardown | passed | 0.39488081191666424 | not recorded |

</details>

<a id="case-15"></a>

<details><summary>C15 · PASS · tests/test&#95;api&#95;functional.py::test&#95;write&#95;visible&#95;after&#95;accepting&#95;edge&#95;with&#95;pre&#95;post&#95;snapshots</summary>

- selftest: false; roles: api; scenario tags: S-TIMING-EDGE
- declared_native_seed: 537762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqPAddrModule; source: /home/piyan/XS/workspace/output/task-000026/workspace/ut&#95;project/dut/LqPAddrModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: d243d4b3dff294d8f18db2d42d41065994a430580ac16cbaaf63ad71017d1472
- Waveform: [results/20261225T170611Z-9394365c/waveforms/main/dut-4.fst](../results/20261225T170611Z-9394365c/waveforms/main/dut-4.fst); DUT: class: DUTLqPAddrModule; source: /home/piyan/XS/workspace/output/task-000026/workspace/ut&#95;project/dut/LqPAddrModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.791880413889885 | not recorded |
| call | passed | 0.17928068502806127 | not recorded |
| teardown | passed | 0.3416691040620208 | not recorded |

</details>

<a id="case-16"></a>

<details><summary>C16 · PASS · tests/test&#95;api&#95;selftest.py::test&#95;env&#95;api&#95;phase&#95;separation&#95;and&#95;minimal&#95;fixed&#95;oracle</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 537762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqPAddrModule; source: /home/piyan/XS/workspace/output/task-000026/workspace/ut&#95;project/dut/LqPAddrModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: d243d4b3dff294d8f18db2d42d41065994a430580ac16cbaaf63ad71017d1472

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.2734487261623144 | not recorded |
| call | passed | 0.0576699401717633 | not recorded |
| teardown | passed | 1.9215719241183251 | not recorded |

</details>

<a id="case-17"></a>

<details><summary>C17 · PASS · tests/test&#95;api&#95;selftest.py::test&#95;env&#95;api&#95;rejects&#95;illegal&#95;calls&#95;without&#95;side&#95;effects</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 537762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqPAddrModule; source: /home/piyan/XS/workspace/output/task-000026/workspace/ut&#95;project/dut/LqPAddrModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: d243d4b3dff294d8f18db2d42d41065994a430580ac16cbaaf63ad71017d1472

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.05356750194914639 | not recorded |
| call | passed | 0.0013062600046396255 | not recorded |
| teardown | passed | 0.4152012059930712 | not recorded |

</details>

<a id="case-18"></a>

<details><summary>C18 · PASS · tests/test&#95;api&#95;selftest.py::test&#95;transactions&#95;validate&#95;legal&#95;domain&#95;and&#95;fields</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0006211448926478624 | not recorded |
| call | passed | 0.002507362049072981 | not recorded |
| teardown | passed | 0.00029075401835143566 | not recorded |

</details>

<a id="case-19"></a>

<details><summary>C19 · PASS · tests/test&#95;coverage&#95;closure.py::test&#95;all&#95;slots&#95;each&#95;write&#95;port&#95;and&#95;complement&#95;keys&#95;toggle&#95;closure</summary>

- selftest: false; roles: api; scenario tags: S-WRITE-SLOT-SWEEP
- declared_native_seed: 537762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqPAddrModule; source: /home/piyan/XS/workspace/output/task-000026/workspace/ut&#95;project/dut/LqPAddrModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: d243d4b3dff294d8f18db2d42d41065994a430580ac16cbaaf63ad71017d1472
- Waveform: [results/20261225T170611Z-9394365c/waveforms/main/dut-15.fst](../results/20261225T170611Z-9394365c/waveforms/main/dut-15.fst); DUT: class: DUTLqPAddrModule; source: /home/piyan/XS/workspace/output/task-000026/workspace/ut&#95;project/dut/LqPAddrModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.08383508981205523 | not recorded |
| call | passed | 1.5311906489077955 | not recorded |
| teardown | passed | 0.5103170240763575 | not recorded |

</details>

<a id="case-20"></a>

<details><summary>C20 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;bundle&#95;binds&#95;all&#95;exported&#95;ports</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 537762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqPAddrModule; source: /home/piyan/XS/workspace/output/task-000026/workspace/ut&#95;project/dut/LqPAddrModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: d243d4b3dff294d8f18db2d42d41065994a430580ac16cbaaf63ad71017d1472

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.06199556193314493 | not recorded |
| call | passed | 0.019271716009825468 | not recorded |
| teardown | passed | 0.1347917248494923 | not recorded |

</details>

<a id="case-21"></a>

<details><summary>C21 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;bundle&#95;rejects&#95;interface&#95;mismatches</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 537762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqPAddrModule; source: /home/piyan/XS/workspace/output/task-000026/workspace/ut&#95;project/dut/LqPAddrModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: d243d4b3dff294d8f18db2d42d41065994a430580ac16cbaaf63ad71017d1472

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.05793922091834247 | not recorded |
| call | passed | 0.014837225899100304 | not recorded |
| teardown | passed | 0.08620631997473538 | not recorded |

</details>

<a id="case-22"></a>

<details><summary>C22 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;checker&#95;negative&#95;controls</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 537762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqPAddrModule; source: /home/piyan/XS/workspace/output/task-000026/workspace/ut&#95;project/dut/LqPAddrModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: d243d4b3dff294d8f18db2d42d41065994a430580ac16cbaaf63ad71017d1472

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.08416826999746263 | not recorded |
| call | passed | 0.047756430925801396 | not recorded |
| teardown | passed | 0.08911455399356782 | not recorded |

</details>

<a id="case-23"></a>

<details><summary>C23 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;completion&#95;and&#95;duplicate&#95;driver&#95;controls</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 537762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqPAddrModule; source: /home/piyan/XS/workspace/output/task-000026/workspace/ut&#95;project/dut/LqPAddrModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: d243d4b3dff294d8f18db2d42d41065994a430580ac16cbaaf63ad71017d1472

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.04505028808489442 | not recorded |
| call | passed | 0.03112545609474182 | not recorded |
| teardown | passed | 0.03541761380620301 | not recorded |

</details>

<a id="case-24"></a>

<details><summary>C24 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;hold&#95;poison&#95;and&#95;reuse&#95;compare&#95;chain</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 537762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqPAddrModule; source: /home/piyan/XS/workspace/output/task-000026/workspace/ut&#95;project/dut/LqPAddrModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: d243d4b3dff294d8f18db2d42d41065994a430580ac16cbaaf63ad71017d1472

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03393992013297975 | not recorded |
| call | passed | 0.040726167848333716 | not recorded |
| teardown | passed | 0.11553299310617149 | not recorded |

</details>

<a id="case-25"></a>

<details><summary>C25 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;timing&#95;pre&#95;post&#95;edge&#95;samples</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 537762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqPAddrModule; source: /home/piyan/XS/workspace/output/task-000026/workspace/ut&#95;project/dut/LqPAddrModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: d243d4b3dff294d8f18db2d42d41065994a430580ac16cbaaf63ad71017d1472

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.06597892893478274 | not recorded |
| call | passed | 0.06786520290188491 | not recorded |
| teardown | passed | 0.08527008001692593 | not recorded |

</details>

<a id="case-26"></a>

<details><summary>C26 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;env&#95;write&#95;and&#95;query&#95;smoke</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 537762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqPAddrModule; source: /home/piyan/XS/workspace/output/task-000026/workspace/ut&#95;project/dut/LqPAddrModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: d243d4b3dff294d8f18db2d42d41065994a430580ac16cbaaf63ad71017d1472

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.06697789602912962 | not recorded |
| call | passed | 0.080791822867468 | not recorded |
| teardown | passed | 0.0716823311522603 | not recorded |

</details>

<a id="case-27"></a>

<details><summary>C27 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;port&#95;ownership&#95;rejects&#95;duplicate&#95;claims</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0004340291488915682 | not recorded |
| call | passed | 0.0015601040795445442 | not recorded |
| teardown | passed | 0.0002280490007251501 | not recorded |

</details>

<a id="case-28"></a>

<details><summary>C28 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;transactions&#95;reject&#95;illegal&#95;requests</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00021689408458769321 | not recorded |
| call | passed | 0.0002764379605650902 | not recorded |
| teardown | passed | 0.0001292899250984192 | not recorded |

</details>

<a id="case-29"></a>

<details><summary>C29 · PASS · tests/test&#95;fixture&#95;smoke.py::test&#95;native&#95;dut&#95;fixture</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: 537762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqPAddrModule; source: /home/piyan/XS/workspace/output/task-000026/workspace/ut&#95;project/dut/LqPAddrModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: d243d4b3dff294d8f18db2d42d41065994a430580ac16cbaaf63ad71017d1472

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03323013219051063 | not recorded |
| call | passed | 0.026335732080042362 | not recorded |
| teardown | passed | 0.09469756600446999 | not recorded |

</details>

<a id="case-30"></a>

<details><summary>C30 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;adjacent&#95;same&#95;slot&#95;overwrites</summary>

- selftest: false; roles: random; scenario tags: S-REUSE-SAME-SLOT
- declared_native_seed: 537762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqPAddrModule; source: /home/piyan/XS/workspace/output/task-000026/workspace/ut&#95;project/dut/LqPAddrModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: d243d4b3dff294d8f18db2d42d41065994a430580ac16cbaaf63ad71017d1472
- Waveform: [results/20261225T170611Z-9394365c/waveforms/main/dut-22.fst](../results/20261225T170611Z-9394365c/waveforms/main/dut-22.fst); DUT: class: DUTLqPAddrModule; source: /home/piyan/XS/workspace/output/task-000026/workspace/ut&#95;project/dut/LqPAddrModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.046525818994268775 | not recorded |
| call | passed | 0.2657844629138708 | not recorded |
| teardown | passed | 0.05932760308496654 | not recorded |

</details>

<a id="case-31"></a>

<details><summary>C31 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;cross&#95;bank&#95;interleaved&#95;overwrite&#95;sequence</summary>

- selftest: false; roles: random; scenario tags: S-REUSE-CROSS-BANK
- declared_native_seed: 537762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqPAddrModule; source: /home/piyan/XS/workspace/output/task-000026/workspace/ut&#95;project/dut/LqPAddrModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: d243d4b3dff294d8f18db2d42d41065994a430580ac16cbaaf63ad71017d1472
- Waveform: [results/20261225T170611Z-9394365c/waveforms/main/dut-23.fst](../results/20261225T170611Z-9394365c/waveforms/main/dut-23.fst); DUT: class: DUTLqPAddrModule; source: /home/piyan/XS/workspace/output/task-000026/workspace/ut&#95;project/dut/LqPAddrModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.04485909710638225 | not recorded |
| call | passed | 0.30791484098881483 | not recorded |
| teardown | passed | 0.05743102403357625 | not recorded |

</details>

<a id="case-32"></a>

<details><summary>C32 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;disabled&#95;poison&#95;payloads&#95;never&#95;write</summary>

- selftest: false; roles: random; scenario tags: S-HOLD-DISABLED-POISON
- declared_native_seed: 537762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqPAddrModule; source: /home/piyan/XS/workspace/output/task-000026/workspace/ut&#95;project/dut/LqPAddrModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: d243d4b3dff294d8f18db2d42d41065994a430580ac16cbaaf63ad71017d1472
- Waveform: [results/20261225T170611Z-9394365c/waveforms/main/dut-18.fst](../results/20261225T170611Z-9394365c/waveforms/main/dut-18.fst); DUT: class: DUTLqPAddrModule; source: /home/piyan/XS/workspace/output/task-000026/workspace/ut&#95;project/dut/LqPAddrModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03125375299714506 | not recorded |
| call | passed | 0.19498194893822074 | not recorded |
| teardown | passed | 0.046572044026106596 | not recorded |

</details>

<a id="case-33"></a>

<details><summary>C33 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;four&#95;query&#95;ports&#95;independent&#95;windows</summary>

- selftest: false; roles: random; scenario tags: S-PORTS-INDEP
- declared_native_seed: 537762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqPAddrModule; source: /home/piyan/XS/workspace/output/task-000026/workspace/ut&#95;project/dut/LqPAddrModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: d243d4b3dff294d8f18db2d42d41065994a430580ac16cbaaf63ad71017d1472
- Waveform: [results/20261225T170611Z-9394365c/waveforms/main/dut-21.fst](../results/20261225T170611Z-9394365c/waveforms/main/dut-21.fst); DUT: class: DUTLqPAddrModule; source: /home/piyan/XS/workspace/output/task-000026/workspace/ut&#95;project/dut/LqPAddrModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.028734525199979544 | not recorded |
| call | passed | 0.1398159801028669 | not recorded |
| teardown | passed | 0.6039266639854759 | not recorded |

</details>

<a id="case-34"></a>

<details><summary>C34 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;parallel&#95;writes&#95;same&#95;and&#95;cross&#95;bank</summary>

- selftest: false; roles: random; scenario tags: S-WRITE-PARALLEL
- declared_native_seed: 537762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqPAddrModule; source: /home/piyan/XS/workspace/output/task-000026/workspace/ut&#95;project/dut/LqPAddrModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: d243d4b3dff294d8f18db2d42d41065994a430580ac16cbaaf63ad71017d1472
- Waveform: [results/20261225T170611Z-9394365c/waveforms/main/dut-17.fst](../results/20261225T170611Z-9394365c/waveforms/main/dut-17.fst); DUT: class: DUTLqPAddrModule; source: /home/piyan/XS/workspace/output/task-000026/workspace/ut&#95;project/dut/LqPAddrModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.051876765908673406 | not recorded |
| call | passed | 0.19261639611795545 | not recorded |
| teardown | passed | 0.06485520489513874 | not recorded |

</details>

<a id="case-35"></a>

<details><summary>C35 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;release&#95;port2&#95;full&#95;equality&#95;queries</summary>

- selftest: false; roles: random; scenario tags: S-MATCH-RELEASE
- declared_native_seed: 537762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqPAddrModule; source: /home/piyan/XS/workspace/output/task-000026/workspace/ut&#95;project/dut/LqPAddrModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: d243d4b3dff294d8f18db2d42d41065994a430580ac16cbaaf63ad71017d1472
- Waveform: [results/20261225T170611Z-9394365c/waveforms/main/dut-20.fst](../results/20261225T170611Z-9394365c/waveforms/main/dut-20.fst); DUT: class: DUTLqPAddrModule; source: /home/piyan/XS/workspace/output/task-000026/workspace/ut&#95;project/dut/LqPAddrModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.03925201785750687 | not recorded |
| call | passed | 0.11879668082110584 | not recorded |
| teardown | passed | 0.045388286001980305 | not recorded |

</details>

<a id="case-36"></a>

<details><summary>C36 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;single&#95;port&#95;writes&#95;route&#95;and&#95;expire&#95;old&#95;keys</summary>

- selftest: false; roles: random; scenario tags: S-WRITE-SINGLE
- declared_native_seed: 537762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqPAddrModule; source: /home/piyan/XS/workspace/output/task-000026/workspace/ut&#95;project/dut/LqPAddrModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: d243d4b3dff294d8f18db2d42d41065994a430580ac16cbaaf63ad71017d1472
- Waveform: [results/20261225T170611Z-9394365c/waveforms/main/dut-16.fst](../results/20261225T170611Z-9394365c/waveforms/main/dut-16.fst); DUT: class: DUTLqPAddrModule; source: /home/piyan/XS/workspace/output/task-000026/workspace/ut&#95;project/dut/LqPAddrModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.04957716120406985 | not recorded |
| call | passed | 0.19058058108203113 | not recorded |
| teardown | passed | 0.07263868791051209 | not recorded |

</details>

<a id="case-37"></a>

<details><summary>C37 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;violation&#95;ports&#95;full&#95;equality&#95;queries</summary>

- selftest: false; roles: random; scenario tags: S-MATCH-VIOL
- declared_native_seed: 537762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqPAddrModule; source: /home/piyan/XS/workspace/output/task-000026/workspace/ut&#95;project/dut/LqPAddrModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: d243d4b3dff294d8f18db2d42d41065994a430580ac16cbaaf63ad71017d1472
- Waveform: [results/20261225T170611Z-9394365c/waveforms/main/dut-19.fst](../results/20261225T170611Z-9394365c/waveforms/main/dut-19.fst); DUT: class: DUTLqPAddrModule; source: /home/piyan/XS/workspace/output/task-000026/workspace/ut&#95;project/dut/LqPAddrModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.02973820921033621 | not recorded |
| call | passed | 0.12579688499681652 | not recorded |
| teardown | passed | 0.07975189108401537 | not recorded |

</details>

<a id="case-38"></a>

<details><summary>C38 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;all&#95;96&#95;slots&#95;unique&#95;key&#95;sweep&#95;port&#95;rotation</summary>

- selftest: false; roles: —; scenario tags: S-WRITE-SLOT-SWEEP
- declared_native_seed: 537762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqPAddrModule; source: /home/piyan/XS/workspace/output/task-000026/workspace/ut&#95;project/dut/LqPAddrModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: d243d4b3dff294d8f18db2d42d41065994a430580ac16cbaaf63ad71017d1472
- Waveform: [results/20261225T170611Z-9394365c/waveforms/main/dut-25.fst](../results/20261225T170611Z-9394365c/waveforms/main/dut-25.fst); DUT: class: DUTLqPAddrModule; source: /home/piyan/XS/workspace/output/task-000026/workspace/ut&#95;project/dut/LqPAddrModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.048801371129229665 | not recorded |
| call | passed | 0.600022393045947 | not recorded |
| teardown | passed | 0.04769660998135805 | not recorded |

</details>

<a id="case-39"></a>

<details><summary>C39 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;cross&#95;bank&#95;interleaved&#95;overwrite&#95;sequence&#95;per&#95;cycle&#95;model</summary>

- selftest: false; roles: —; scenario tags: S-REUSE-CROSS-BANK
- declared_native_seed: 537762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqPAddrModule; source: /home/piyan/XS/workspace/output/task-000026/workspace/ut&#95;project/dut/LqPAddrModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: d243d4b3dff294d8f18db2d42d41065994a430580ac16cbaaf63ad71017d1472
- Waveform: [results/20261225T170611Z-9394365c/waveforms/main/dut-26.fst](../results/20261225T170611Z-9394365c/waveforms/main/dut-26.fst); DUT: class: DUTLqPAddrModule; source: /home/piyan/XS/workspace/output/task-000026/workspace/ut&#95;project/dut/LqPAddrModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.04003446688875556 | not recorded |
| call | passed | 0.11976048187352717 | not recorded |
| teardown | passed | 0.050384317990392447 | not recorded |

</details>

<a id="case-40"></a>

<details><summary>C40 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;legal&#95;boundary&#95;addresses&#95;and&#95;distinct&#95;multiport&#95;writes</summary>

- selftest: false; roles: —; scenario tags: S-DOMAIN-LEGAL-BOUNDS
- declared_native_seed: 537762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqPAddrModule; source: /home/piyan/XS/workspace/output/task-000026/workspace/ut&#95;project/dut/LqPAddrModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: d243d4b3dff294d8f18db2d42d41065994a430580ac16cbaaf63ad71017d1472
- Waveform: [results/20261225T170611Z-9394365c/waveforms/main/dut-27.fst](../results/20261225T170611Z-9394365c/waveforms/main/dut-27.fst); DUT: class: DUTLqPAddrModule; source: /home/piyan/XS/workspace/output/task-000026/workspace/ut&#95;project/dut/LqPAddrModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.028154927073046565 | not recorded |
| call | passed | 0.10736576491035521 | not recorded |
| teardown | passed | 0.0604260649997741 | not recorded |

</details>

<a id="case-41"></a>

<details><summary>C41 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;parallel&#95;writes&#95;same&#95;and&#95;cross&#95;bank&#95;no&#95;crosstalk</summary>

- selftest: false; roles: —; scenario tags: S-WRITE-PARALLEL
- declared_native_seed: 537762; effective native seed: not proved by receipt.
- Native DUT: class: DUTLqPAddrModule; source: /home/piyan/XS/workspace/output/task-000026/workspace/ut&#95;project/dut/LqPAddrModule/&#95;&#95;init&#95;&#95;.py; matching build IDs: d243d4b3dff294d8f18db2d42d41065994a430580ac16cbaaf63ad71017d1472
- Waveform: [results/20261225T170611Z-9394365c/waveforms/main/dut-24.fst](../results/20261225T170611Z-9394365c/waveforms/main/dut-24.fst); DUT: class: DUTLqPAddrModule; source: /home/piyan/XS/workspace/output/task-000026/workspace/ut&#95;project/dut/LqPAddrModule/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.04114693612791598 | not recorded |
| call | passed | 0.07325193914584816 | not recorded |
| teardown | passed | 0.046164730098098516 | not recorded |

</details>

<a id="case-42"></a>

<details><summary>C42 · PASS · tests/test&#95;zz&#95;probe.py::test&#95;coverage&#95;definition&#95;structure</summary>

- selftest: true; roles: —; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00022388598881661892 | not recorded |
| call | passed | 0.013801389839500189 | not recorded |
| teardown | passed | 0.000680041965097189 | not recorded |

</details>

### Run provenance and original artifacts

- Recorded runtime: python: /home/piyan/.venvs/ucagent/bin/python; toffee&#95;module: /home/piyan/.venvs/ucagent/lib/python3.12/site-packages/toffee/&#95;&#95;init&#95;&#95;.py; toffee&#95;version: 2.4.1; xcomm&#95;version: 2.1.0
- Recorded selection: keyword: ; markers: ; targets: tests
- Recorded exit code: 0 (not a hardware verdict)
- Source-map identity: files: 55; sha256: 56062f467236effcc9e12cf0378d7ee97a44c2367f78c85654876e973cd4ffe6
- Receipt signature: 4aac4421caf386ab4e8490bafc058518921d2045aaee67d6acd4f61ca73ed7c7

The receipt and manifest retain source hashes and build identities. Equal requested or declared seeds do not establish identical native stimulus across versions.

- [results/20261225T170611Z-9394365c/cases.json](../results/20261225T170611Z-9394365c/cases.json)
- [results/20261225T170611Z-9394365c/junit.xml](../results/20261225T170611Z-9394365c/junit.xml)
- [results/20261225T170611Z-9394365c/manifest.json](../results/20261225T170611Z-9394365c/manifest.json)
- [results/20261225T170611Z-9394365c/receipt.json](../results/20261225T170611Z-9394365c/receipt.json)
- [results/20261225T170611Z-9394365c/stderr.log](../results/20261225T170611Z-9394365c/stderr.log)
- [results/20261225T170611Z-9394365c/stdout.log](../results/20261225T170611Z-9394365c/stdout.log)

<!-- toffee-ut-summary:end -->
