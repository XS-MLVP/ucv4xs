
# Verification report

## 当前结论与验收范围

本轮 NewLoadUnit Toffee UT 在真实原生 NewLoadUnit 上执行当前签名全量运行 results/20261226T081053Z-168ecd33（requested seed 664997），共 66 个 pytest 节点：59 个功能候选节点 + 7 个环境自检节点，全部 PASS，0 FAIL / 0 ERROR / 0 UNCERTAIN。全量功能覆盖目标已达标（14/14 行为组 covered、无 illegal 命中）。该结果只代表当前候选判据下已执行场景通过，不代表硬件通过或设计正确性已被独立确认。

- 实际验收范围：验证规格的 14 个 behavior_groups、26 条 requirements、26 个 checkpoints 与 48 个 active 场景（另有 1 个 deferred 场景 S-RST-01-INFLIGHT）均已映射到当前全量中的功能节点；观察仅限顶层导出端口，OBS-13 列出的内部信号不可直接观察。
- 失败节点与缺陷报告：当前全量 66 个节点（含 7 个设施自检）无失败节点；docs/bugs/open/ 未建立任何 CASE 目录，仅保留 docs/bugs/issue_template.md。22 条静态候选（19 条 unconfirmed、3 条 out-of-domain）保留在 docs/reviews/NewLoadUnit-static-review.md，未转为动态缺陷。

## 已知 gap 与未达成目标

- 全部 26 条 requirements 的 oracle basis 仍为 inferred 或 open；R1–R9 与 OBS-1..13 均未闭合，缺失 load-s0..s4 / load-datapath / load-arbiter / gaps/load_*.json / manifest 等子合同与设计 owner 签核（见 specs/design 与 specs/verification，未按 RTL 静默改写要求）。
- R4 外部 producer/consumer 合法域不完整：端口压力只记边界，不冒充生产可达；S-RST-01-INFLIGHT（在途复位取消终态）因缺 reset 合同保持 deferred。
- 历史问题 LSU-HWPF-MISS-001、LSU-MATCHINV-CAUSE-001、LSU-S3-KILL-WB-001 尚未在当前基线归因闭合；22 条静态候选保持 unconfirmed/out-of-domain，未确认 RTL 缺陷。
- 硬件通过（hardware PASS）与 RTL 根因确认目标未达到；交付状态 INCOMPLETE 来自未确认依据与范围排除，而非功能节点 FAIL。

## 覆盖要求、采集与复核

- 功能覆盖：要求 100% 目标；已采集（results/20261226T081053Z-168ecd33/functional-coverage.json）且目标达标（Functional coverage target met: true），14/14 组 covered，无非法命中。
- 原生覆盖：required=true；已采集（results/20261226T081053Z-168ecd33/native/8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8/coverage.dat）且审阅 state=complete。阈值 line 99% / branch 99% / toggle 90% 均 met：line raw 99.74%（759/761，effective 100%，justified 2）；branch raw 86.96%（40/46，effective 100%，justified 6）；toggle raw 99.38%（23578/23726，effective 99.85%，justified 112、optional 36）。justified 为生成 RTL 的 RANDOMIZE_REG_INIT 隐式 else、DPI finish 回调等有独立依据的零点；optional 36 点为 producer 编码合同未确认的 fuOpType 高位（见 docs/reviews/NewLoadUnit-stage-evidence.md 的 line_coverage 条目），无必验 gap 阻塞覆盖门槛。

## 设施状态与下一步

- 设施状态：7 个环境自检节点（tests/test_env_selftest.py）全部 PASS；构建 ID 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8，源映射 sha256 753b3d862deb00c5bf5660aa2c61528327ee21f4796e4232c20709b20eeae857，回执签名 31bdf672e7991de25a9d85bc4048a68c6e41733bcea3144a24d54ae109ad4858；全部用例归档波形，无设施首错。
- 下一步：请设计/接口 owner 提供带版本号的权威基线与 elaboration 配置（R1）、273 vs 276 输出范围裁定（R2/OBS-11）、load-* 子合同与签核（R3/R5）、外部 producer/consumer 合法域（R4）以及 OBS-1..13 的裁剪/宽度/消费者依据（详见 docs/reviews/NewLoadUnit-handoff-inventory.md）；提供后在受影响场景与覆盖点上重新评估，先定向复验再发布新全量，不替换当前已签名全量证据。

<!-- toffee-ut-summary:start -->

## ToffeeUT result

**Delivery status: INCOMPLETE**

- Run: [results/20261226T081053Z-168ecd33](../results/20261226T081053Z-168ecd33)
- Full selection: true; requested seed: 664997
- Full machine evidence: [delivery-summary.json](delivery-summary.json)

Counts are exact pytest nodeids. Non-selftest means functional-candidate selection, not proof of implementation or checking. Exit code 0 and coverage hits are not hardware PASS.

| Case population | Total | Raw outcomes |
|---|---:|---|
| all | 66 | PASS: 66 |
| functional | 59 | PASS: 59 |
| selftest | 7 | PASS: 7 |

### Scope and evidence gaps

- Unconfirmed requirements: R-RST-01, R-RST-02, R-PORT-01, R-PORT-02, R-PORT-03, R-S0-01, R-S0-02, R-S0-03, R-WB-01, R-WB-02, R-TAIL-01, R-REPLAY-01, R-REPLAY-02, R-KILL-01, R-TLB-01, R-FWD-01, R-UNCACHE-01, R-VEC-01, R-TRIG-01, R-NUKE-01, R-PERF-01, R-OBS-01, R-WB-03, R-REPLAY-03, R-NUKE-02, R-PREFETCH-01
- Scope exclusions: S-RST-01-INFLIGHT, static:S3-KILL-WB-1, static:S3-EXC-ISHYPER-1, static:S1-FULLVA-NOQUERY-1, static:S1-PMPADDR-1, static:S0-LDIN-FUOPTYPE-1, static:S1-TAIL-MASK-1, static:S2-FWD-VALID-1, static:S2-NUKE-QUERY-KILL-1, static:S2-HWPF-MISS-1, static:S2-MATCHINV-CAUSE-1, static:S2-PREFETCH-WB-1, static:S2-TLD-ASSERT-1, static:S0-REPLAY-PFTCOH-1, static:S0-ARB-NOQUERY-1, static:S3-VEC-PDEST-1, static:S3-LQ-CAUSE-7-12-1, static:S3-LASTBEAT-1, static:S1-KILL-DELAY-1, static:S1-TLB-RESP-1, static:MEMTRIG-CHAIN-1, static:MB-PREFETCH-OBS-1, static:S3-V0WIDTH-1
- Static candidates: id: S3-KILL-WB-1; source: NewLoadUnit/LoadUnitS3.sv; status: unconfirmed, id: S3-EXC-ISHYPER-1; source: NewLoadUnit/LoadUnitS3.sv; status: unconfirmed, id: S1-FULLVA-NOQUERY-1; source: NewLoadUnit/LoadUnitS1.sv; status: unconfirmed, id: S1-PMPADDR-1; source: NewLoadUnit/LoadUnitS1.sv; status: unconfirmed, id: S0-LDIN-FUOPTYPE-1; source: NewLoadUnit/LoadUnitS0.sv; status: unconfirmed, id: S1-TAIL-MASK-1; source: NewLoadUnit/LoadUnitS1.sv; status: unconfirmed, id: S2-FWD-VALID-1; source: NewLoadUnit/LoadUnitDataPath.sv; status: unconfirmed, id: S2-NUKE-QUERY-KILL-1; source: NewLoadUnit/LoadUnitS2.sv; status: unconfirmed, id: S2-HWPF-MISS-1; source: NewLoadUnit/LoadUnitS2.sv; status: unconfirmed, id: S2-MATCHINV-CAUSE-1; source: NewLoadUnit/LoadUnitS2.sv; status: unconfirmed, id: S2-PREFETCH-WB-1; source: NewLoadUnit/LoadUnitS2.sv; status: unconfirmed, id: S2-TLD-ASSERT-1; source: NewLoadUnit/NewLoadUnit.sv; status: out-of-domain, id: S0-REPLAY-PFTCOH-1; source: NewLoadUnit/Arbiter7&#95;LoadStageIO.sv; status: unconfirmed, id: S0-ARB-NOQUERY-1; source: NewLoadUnit/Arbiter7&#95;LoadStageIO.sv; status: unconfirmed, id: S3-VEC-PDEST-1; source: NewLoadUnit/LoadUnitS3.sv; status: unconfirmed, id: S3-LQ-CAUSE-7-12-1; source: NewLoadUnit/LoadUnitS3.sv; status: unconfirmed, id: S3-LASTBEAT-1; source: NewLoadUnit/LoadUnitS3.sv; status: unconfirmed, id: S1-KILL-DELAY-1; source: NewLoadUnit/LoadUnitS1.sv; status: unconfirmed, id: S1-TLB-RESP-1; source: NewLoadUnit/LoadUnitS1.sv; status: out-of-domain, id: MEMTRIG-CHAIN-1; source: NewLoadUnit/MemTrigger.sv; status: unconfirmed, id: MB-PREFETCH-OBS-1; source: NewLoadUnit/MemBlock.scala; status: out-of-domain, id: S3-V0WIDTH-1; source: NewLoadUnit/NewLoadUnit.sv; status: unconfirmed

Functional coverage target met: true. Native coverage required: true; review state: complete.

| Native metric | Collection | Hit / found | Zero points | Raw | Effective | Justified | Optional gaps | Target |
|---|---|---:|---:|---:|---:|---:|---:|---|
| line | collected | 759 / 761 | 2 | 99.74% | 100.00% | 2 | 0 | 99% (met) |
| branch | collected | 40 / 46 | 6 | 86.96% | 100.00% | 6 | 0 | 99% (met) |
| toggle | collected | 23578 / 23726 | 148 | 99.38% | 99.85% | 112 | 36 | 90% (met) |

Coverage artifacts: [/home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/results/20261226T081053Z-168ecd33/functional-coverage.json](../results/20261226T081053Z-168ecd33/functional-coverage.json); [/home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/results/20261226T081053Z-168ecd33/coverage.html](../results/20261226T081053Z-168ecd33/coverage.html); [/home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/results/20261226T081053Z-168ecd33/native/8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8/coverage.dat](../results/20261226T081053Z-168ecd33/native/8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8/coverage.dat)

### Scenario-to-case traceability

Each row is a planned contract. Matches are non-selftest cases with a tagged, passed/failed call phase, not proof of native execution or field checking. Raw outcomes are not requirement verdicts; rows can share nodeids.

Maintained contracts: [design](spec/design/NewLoadUnit.md); [verification](spec/verification/NewLoadUnit.md); [manual reviews](reviews).

| Scenario | Requirement / basis | Source | Scope / reason | Call-phase cases | Raw outcomes |
|---|---|---|---|---|---|
| S-FWD-01-CAUSE | R-FWD-01 / inferred | [NewLoadUnit/LoadUnitS2.sv&#35;L409-L580,L687-L717,L1076-L1130; NewLoadUnit/LoadUnitS3.sv&#35;L447-L545,L555-L590,L1000-L1035](../../NewLoadUnit/LoadUnitS2.sv#L409-L580%2CL687-L717%2CL1076-L1130%3B%20NewLoadUnit%2FLoadUnitS3.sv%23L447-L545%2CL555-L590%2CL1000-L1035) | active | [C22](#case-22) | PASS: 1 |
| S-FWD-01-CLASS | R-FWD-01 / inferred | [NewLoadUnit/LoadUnitS2.sv&#35;L409-L580,L687-L717,L1076-L1130; NewLoadUnit/LoadUnitS3.sv&#35;L447-L545,L555-L590,L1000-L1035](../../NewLoadUnit/LoadUnitS2.sv#L409-L580%2CL687-L717%2CL1076-L1130%3B%20NewLoadUnit%2FLoadUnitS3.sv%23L447-L545%2CL555-L590%2CL1000-L1035) | active | [C23](#case-23) | PASS: 1 |
| S-FWD-01-FORWARD | R-FWD-01 / inferred | [NewLoadUnit/LoadUnitS2.sv&#35;L409-L580,L687-L717,L1076-L1130; NewLoadUnit/LoadUnitS3.sv&#35;L447-L545,L555-L590,L1000-L1035](../../NewLoadUnit/LoadUnitS2.sv#L409-L580%2CL687-L717%2CL1076-L1130%3B%20NewLoadUnit%2FLoadUnitS3.sv%23L447-L545%2CL555-L590%2CL1000-L1035) | active | [C9](#case-9), [C17](#case-17), [C24](#case-24) | PASS: 3 |
| S-FWD-01-ROLLBACK | R-FWD-01 / inferred | [NewLoadUnit/LoadUnitS2.sv&#35;L409-L580,L687-L717,L1076-L1130; NewLoadUnit/LoadUnitS3.sv&#35;L447-L545,L555-L590,L1000-L1035](../../NewLoadUnit/LoadUnitS2.sv#L409-L580%2CL687-L717%2CL1076-L1130%3B%20NewLoadUnit%2FLoadUnitS3.sv%23L447-L545%2CL555-L590%2CL1000-L1035) | active | [C25](#case-25) | PASS: 1 |
| S-KILL-01-BASIC | R-KILL-01 / inferred | [NewLoadUnit/LoadUnitS1.sv&#35;L340-L361,L450-L461,L809-L821; NewLoadUnit/LoadUnitS2.sv&#35;L397-L408,L680-L686,L1077-L1089; NewLoadUnit/LoadUnitS3.sv&#35;L434-L445,L637-L642](../../NewLoadUnit/LoadUnitS1.sv#L340-L361%2CL450-L461%2CL809-L821%3B%20NewLoadUnit%2FLoadUnitS2.sv%23L397-L408%2CL680-L686%2CL1077-L1089%3B%20NewLoadUnit%2FLoadUnitS3.sv%23L434-L445%2CL637-L642) | active | [C26](#case-26) | PASS: 1 |
| S-KILL-01-DELAY | R-KILL-01 / inferred | [NewLoadUnit/LoadUnitS1.sv&#35;L340-L361,L450-L461,L809-L821; NewLoadUnit/LoadUnitS2.sv&#35;L397-L408,L680-L686,L1077-L1089; NewLoadUnit/LoadUnitS3.sv&#35;L434-L445,L637-L642](../../NewLoadUnit/LoadUnitS1.sv#L340-L361%2CL450-L461%2CL809-L821%3B%20NewLoadUnit%2FLoadUnitS2.sv%23L397-L408%2CL680-L686%2CL1077-L1089%3B%20NewLoadUnit%2FLoadUnitS3.sv%23L434-L445%2CL637-L642) | active | [C8](#case-8), [C27](#case-27) | PASS: 2 |
| S-KILL-01-KILLCOND | R-KILL-01 / inferred | [NewLoadUnit/LoadUnitS1.sv&#35;L340-L361,L450-L461,L809-L821; NewLoadUnit/LoadUnitS2.sv&#35;L397-L408,L680-L686,L1077-L1089; NewLoadUnit/LoadUnitS3.sv&#35;L434-L445,L637-L642](../../NewLoadUnit/LoadUnitS1.sv#L340-L361%2CL450-L461%2CL809-L821%3B%20NewLoadUnit%2FLoadUnitS2.sv%23L397-L408%2CL680-L686%2CL1077-L1089%3B%20NewLoadUnit%2FLoadUnitS3.sv%23L434-L445%2CL637-L642) | active | [C28](#case-28) | PASS: 1 |
| S-KILL-01-NOMATCH | R-KILL-01 / inferred | [NewLoadUnit/LoadUnitS1.sv&#35;L340-L361,L450-L461,L809-L821; NewLoadUnit/LoadUnitS2.sv&#35;L397-L408,L680-L686,L1077-L1089; NewLoadUnit/LoadUnitS3.sv&#35;L434-L445,L637-L642](../../NewLoadUnit/LoadUnitS1.sv#L340-L361%2CL450-L461%2CL809-L821%3B%20NewLoadUnit%2FLoadUnitS2.sv%23L397-L408%2CL680-L686%2CL1077-L1089%3B%20NewLoadUnit%2FLoadUnitS3.sv%23L434-L445%2CL637-L642) | active | [C29](#case-29) | PASS: 1 |
| S-NUKE-01-QUERY | R-NUKE-01 / inferred | [NewLoadUnit/LoadUnitS2.sv&#35;L669-L671,L1092-L1114; NewLoadUnit/LoadUnitS3.sv&#35;L534-L542,L998-L1011](../../NewLoadUnit/LoadUnitS2.sv#L669-L671%2CL1092-L1114%3B%20NewLoadUnit%2FLoadUnitS3.sv%23L534-L542%2CL998-L1011) | active | [C30](#case-30) | PASS: 1 |
| S-NUKE-02-STA | R-NUKE-02 / inferred | [NewLoadUnit/LoadUnitS1.sv&#35;L535-L601; NewLoadUnit/LoadUnitS2.sv&#35;L524-L547,L579,L669-L671,L699-L700,L801-L822; NewLoadUnit/design&#95;&#95;new-load-unit.md&#35;1-模块边界; NewLoadUnit/verification&#95;&#95;README.md&#35;4-当前问题](../../NewLoadUnit/LoadUnitS1.sv#L535-L601%3B%20NewLoadUnit%2FLoadUnitS2.sv%23L524-L547%2CL579%2CL669-L671%2CL699-L700%2CL801-L822%3B%20NewLoadUnit%2Fdesign__new-load-unit.md%231-%E6%A8%A1%E5%9D%97%E8%BE%B9%E7%95%8C%3B%20NewLoadUnit%2Fverification__README.md%234-%E5%BD%93%E5%89%8D%E9%97%AE%E9%A2%98) | active | [C31](#case-31) | PASS: 1 |
| S-OBS-01-STATIC | R-OBS-01 / open | [NewLoadUnit/NewLoadUnit.sv&#35;L46-L719,L2820-L2823; NewLoadUnit/NewLoadUnit.scala&#35;L2035-L2098; NewLoadUnit/LoadUnitS3.sv&#35;L555-L590; NewLoadUnit/design&#95;&#95;new-load-unit.md&#35;6-输出合同](../../NewLoadUnit/NewLoadUnit.sv#L46-L719%2CL2820-L2823%3B%20NewLoadUnit%2FNewLoadUnit.scala%23L2035-L2098%3B%20NewLoadUnit%2FLoadUnitS3.sv%23L555-L590%3B%20NewLoadUnit%2Fdesign__new-load-unit.md%236-%E8%BE%93%E5%87%BA%E5%90%88%E5%90%8C) | active | [C32](#case-32) | PASS: 1 |
| S-PERF-01-PERF | R-PERF-01 / inferred | [NewLoadUnit/LoadUnitS1.sv&#35;L317-L319,L603-L606,L874-L878; NewLoadUnit/LoadUnitS2.sv&#35;L859-L866,L1115-L1130; NewLoadUnit/NewLoadUnit.sv&#35;L1151-L1186; NewLoadUnit/design&#95;&#95;new-load-unit.md&#35;6-输出合同](../../NewLoadUnit/LoadUnitS1.sv#L317-L319%2CL603-L606%2CL874-L878%3B%20NewLoadUnit%2FLoadUnitS2.sv%23L859-L866%2CL1115-L1130%3B%20NewLoadUnit%2FNewLoadUnit.sv%23L1151-L1186%3B%20NewLoadUnit%2Fdesign__new-load-unit.md%236-%E8%BE%93%E5%87%BA%E5%90%88%E5%90%8C) | active | [C33](#case-33) | PASS: 1 |
| S-PERF-01-SWINSTR | R-PERF-01 / inferred | [NewLoadUnit/LoadUnitS1.sv&#35;L317-L319,L603-L606,L874-L878; NewLoadUnit/LoadUnitS2.sv&#35;L859-L866,L1115-L1130; NewLoadUnit/NewLoadUnit.sv&#35;L1151-L1186; NewLoadUnit/design&#95;&#95;new-load-unit.md&#35;6-输出合同](../../NewLoadUnit/LoadUnitS1.sv#L317-L319%2CL603-L606%2CL874-L878%3B%20NewLoadUnit%2FLoadUnitS2.sv%23L859-L866%2CL1115-L1130%3B%20NewLoadUnit%2FNewLoadUnit.sv%23L1151-L1186%3B%20NewLoadUnit%2Fdesign__new-load-unit.md%236-%E8%BE%93%E5%87%BA%E5%90%88%E5%90%8C) | active | [C34](#case-34) | PASS: 1 |
| S-PERF-01-TRAIN | R-PERF-01 / inferred | [NewLoadUnit/LoadUnitS1.sv&#35;L317-L319,L603-L606,L874-L878; NewLoadUnit/LoadUnitS2.sv&#35;L859-L866,L1115-L1130; NewLoadUnit/NewLoadUnit.sv&#35;L1151-L1186; NewLoadUnit/design&#95;&#95;new-load-unit.md&#35;6-输出合同](../../NewLoadUnit/LoadUnitS1.sv#L317-L319%2CL603-L606%2CL874-L878%3B%20NewLoadUnit%2FLoadUnitS2.sv%23L859-L866%2CL1115-L1130%3B%20NewLoadUnit%2FNewLoadUnit.sv%23L1151-L1186%3B%20NewLoadUnit%2Fdesign__new-load-unit.md%236-%E8%BE%93%E5%87%BA%E5%90%88%E5%90%8C) | active | [C35](#case-35) | PASS: 1 |
| S-PORT-01-STATIC | R-PORT-01 / inferred | [NewLoadUnit/NewLoadUnit.sv&#35;L46-L719; ut&#95;project/results/input&#95;inventory.json&#35;interface&#95;summary](../../NewLoadUnit/NewLoadUnit.sv#L46-L719%3B%20ut_project%2Fresults%2Finput_inventory.json%23interface_summary) | active | [C36](#case-36) | PASS: 1 |
| S-PORT-02-DIFF | R-PORT-02 / open | [NewLoadUnit/NewLoadUnit.scala&#35;L2035-L2098; NewLoadUnit/NewLoadUnit.sv&#35;L46-L719](../../NewLoadUnit/NewLoadUnit.scala#L2035-L2098%3B%20NewLoadUnit%2FNewLoadUnit.sv%23L46-L719) | active | [C37](#case-37) | PASS: 1 |
| S-PORT-03-LEGAL | R-PORT-03 / open | [NewLoadUnit/design&#95;&#95;new-load-unit.md&#35;1-模块边界; NewLoadUnit/NewLoadUnit.scala&#35;L2124-L2131; NewLoadUnit/NewLoadUnit.sv&#35;L1123-L1126](../../NewLoadUnit/design__new-load-unit.md#1-%E6%A8%A1%E5%9D%97%E8%BE%B9%E7%95%8C%3B%20NewLoadUnit%2FNewLoadUnit.scala%23L2124-L2131%3B%20NewLoadUnit%2FNewLoadUnit.sv%23L1123-L1126) | active | [C6](#case-6), [C38](#case-38) | PASS: 2 |
| S-PREFETCH-01-HW | R-PREFETCH-01 / open | [NewLoadUnit/LoadUnitS1.sv&#35;L317-L319,L874-L878; NewLoadUnit/LoadUnitS2.sv&#35;L684-L685,L713-L717,L1115-L1130; NewLoadUnit/design&#95;&#95;new-load-unit.md&#35;5-手摇与取消; NewLoadUnit/verification&#95;&#95;README.md&#35;2.2-Load-事务适配接口（当前）](../../NewLoadUnit/LoadUnitS1.sv#L317-L319%2CL874-L878%3B%20NewLoadUnit%2FLoadUnitS2.sv%23L684-L685%2CL713-L717%2CL1115-L1130%3B%20NewLoadUnit%2Fdesign__new-load-unit.md%235-%E6%89%8B%E6%91%87%E4%B8%8E%E5%8F%96%E6%B6%88%3B%20NewLoadUnit%2Fverification__README.md%232.2-Load-%E4%BA%8B%E5%8A%A1%E9%80%82%E9%85%8D%E6%8E%A5%E5%8F%A3%EF%BC%88%E5%BD%93%E5%89%8D%EF%BC%89) | active | [C39](#case-39) | PASS: 1 |
| S-PREFETCH-01-SW | R-PREFETCH-01 / open | [NewLoadUnit/LoadUnitS1.sv&#35;L317-L319,L874-L878; NewLoadUnit/LoadUnitS2.sv&#35;L684-L685,L713-L717,L1115-L1130; NewLoadUnit/design&#95;&#95;new-load-unit.md&#35;5-手摇与取消; NewLoadUnit/verification&#95;&#95;README.md&#35;2.2-Load-事务适配接口（当前）](../../NewLoadUnit/LoadUnitS1.sv#L317-L319%2CL874-L878%3B%20NewLoadUnit%2FLoadUnitS2.sv%23L684-L685%2CL713-L717%2CL1115-L1130%3B%20NewLoadUnit%2Fdesign__new-load-unit.md%235-%E6%89%8B%E6%91%87%E4%B8%8E%E5%8F%96%E6%B6%88%3B%20NewLoadUnit%2Fverification__README.md%232.2-Load-%E4%BA%8B%E5%8A%A1%E9%80%82%E9%85%8D%E6%8E%A5%E5%8F%A3%EF%BC%88%E5%BD%93%E5%89%8D%EF%BC%89) | active | [C40](#case-40) | PASS: 1 |
| S-REPLAY-01-HIPRIO | R-REPLAY-01 / inferred | [NewLoadUnit/LoadUnitS0.sv&#35;L360-L366,L969-L973; NewLoadUnit/Arbiter7&#95;LoadStageIO.sv&#35;L262-L269; NewLoadUnit/LoadUnitS1.sv&#35;L482-L601](../../NewLoadUnit/LoadUnitS0.sv#L360-L366%2CL969-L973%3B%20NewLoadUnit%2FArbiter7_LoadStageIO.sv%23L262-L269%3B%20NewLoadUnit%2FLoadUnitS1.sv%23L482-L601) | active | [C8](#case-8), [C41](#case-41) | PASS: 2 |
| S-REPLAY-01-LOPRIO | R-REPLAY-01 / inferred | [NewLoadUnit/LoadUnitS0.sv&#35;L360-L366,L969-L973; NewLoadUnit/Arbiter7&#95;LoadStageIO.sv&#35;L262-L269; NewLoadUnit/LoadUnitS1.sv&#35;L482-L601](../../NewLoadUnit/LoadUnitS0.sv#L360-L366%2CL969-L973%3B%20NewLoadUnit%2FArbiter7_LoadStageIO.sv%23L262-L269%3B%20NewLoadUnit%2FLoadUnitS1.sv%23L482-L601) | active | [C42](#case-42) | PASS: 1 |
| S-REPLAY-02-FAST | R-REPLAY-02 / inferred | [NewLoadUnit/LoadUnitS1.sv&#35;L600-L601; NewLoadUnit/LoadUnitS2.sv&#35;L524-L579,L667-L668,L801-L819,L1089-L1091; NewLoadUnit/LoadUnitS3.sv&#35;L531-L533,L846-L849,L951-L953](../../NewLoadUnit/LoadUnitS1.sv#L600-L601%3B%20NewLoadUnit%2FLoadUnitS2.sv%23L524-L579%2CL667-L668%2CL801-L819%2CL1089-L1091%3B%20NewLoadUnit%2FLoadUnitS3.sv%23L531-L533%2CL846-L849%2CL951-L953) | active | [C5](#case-5), [C43](#case-43) | PASS: 2 |
| S-REPLAY-03-SPECIAL | R-REPLAY-03 / inferred | [NewLoadUnit/LoadUnitS1.sv&#35;L364-L375,L579,L809-L821; NewLoadUnit/LoadUnitS2.sv&#35;L552-L555,L569-L570; NewLoadUnit/LoadUnitS3.sv&#35;L898-L901](../../NewLoadUnit/LoadUnitS1.sv#L364-L375%2CL579%2CL809-L821%3B%20NewLoadUnit%2FLoadUnitS2.sv%23L552-L555%2CL569-L570%3B%20NewLoadUnit%2FLoadUnitS3.sv%23L898-L901) | active | [C44](#case-44) | PASS: 1 |
| S-RST-01-INFLIGHT | R-RST-01 / inferred | [NewLoadUnit/LoadUnitS0.sv&#35;L496-L501; NewLoadUnit/LoadUnitS1.sv&#35;L450-L461; NewLoadUnit/LoadUnitS2.sv&#35;L680-L686; NewLoadUnit/LoadUnitS3.sv&#35;L637-L642; NewLoadUnit/LoadUnitDataPath.sv&#35;L314-L325; NewLoadUnit/NewLoadUnit.sv&#35;L1151-L1156](../../NewLoadUnit/LoadUnitS0.sv#L496-L501%3B%20NewLoadUnit%2FLoadUnitS1.sv%23L450-L461%3B%20NewLoadUnit%2FLoadUnitS2.sv%23L680-L686%3B%20NewLoadUnit%2FLoadUnitS3.sv%23L637-L642%3B%20NewLoadUnit%2FLoadUnitDataPath.sv%23L314-L325%3B%20NewLoadUnit%2FNewLoadUnit.sv%23L1151-L1156) | deferred / 在途复位取消终态与生效沿未确认；需 owner 提供 reset 合同后关闭。 | No matching call-phase candidates recorded | — |
| S-RST-01-POR | R-RST-01 / inferred | [NewLoadUnit/LoadUnitS0.sv&#35;L496-L501; NewLoadUnit/LoadUnitS1.sv&#35;L450-L461; NewLoadUnit/LoadUnitS2.sv&#35;L680-L686; NewLoadUnit/LoadUnitS3.sv&#35;L637-L642; NewLoadUnit/LoadUnitDataPath.sv&#35;L314-L325; NewLoadUnit/NewLoadUnit.sv&#35;L1151-L1156](../../NewLoadUnit/LoadUnitS0.sv#L496-L501%3B%20NewLoadUnit%2FLoadUnitS1.sv%23L450-L461%3B%20NewLoadUnit%2FLoadUnitS2.sv%23L680-L686%3B%20NewLoadUnit%2FLoadUnitS3.sv%23L637-L642%3B%20NewLoadUnit%2FLoadUnitDataPath.sv%23L314-L325%3B%20NewLoadUnit%2FNewLoadUnit.sv%23L1151-L1156) | active | [C2](#case-2) | PASS: 1 |
| S-RST-02-PIPE | R-RST-02 / open | [NewLoadUnit/design&#95;&#95;new-load-unit.md&#35;2-流水与时序实测; NewLoadUnit/LoadUnitS0.sv&#35;L379-L389,L496-L501; NewLoadUnit/LoadUnitS1.sv&#35;L459; NewLoadUnit/LoadUnitS2.sv&#35;L684-L685; NewLoadUnit/LoadUnitS3.sv&#35;L549-L553,L641](../../NewLoadUnit/design__new-load-unit.md#2-%E6%B5%81%E6%B0%B4%E4%B8%8E%E6%97%B6%E5%BA%8F%E5%AE%9E%E6%B5%8B%3B%20NewLoadUnit%2FLoadUnitS0.sv%23L379-L389%2CL496-L501%3B%20NewLoadUnit%2FLoadUnitS1.sv%23L459%3B%20NewLoadUnit%2FLoadUnitS2.sv%23L684-L685%3B%20NewLoadUnit%2FLoadUnitS3.sv%23L549-L553%2CL641) | active | [C45](#case-45) | PASS: 1 |
| S-S0-01-ARB | R-S0-01 / inferred | [NewLoadUnit/LoadUnitS0.sv&#35;L360-L390,L969-L974; NewLoadUnit/Arbiter7&#95;LoadStageIO.sv&#35;L253-L261](../../NewLoadUnit/LoadUnitS0.sv#L360-L390%2CL969-L974%3B%20NewLoadUnit%2FArbiter7_LoadStageIO.sv%23L253-L261) | active | [C46](#case-46) | PASS: 1 |
| S-S0-01-BACKPRESSURE | R-S0-01 / inferred | [NewLoadUnit/LoadUnitS0.sv&#35;L360-L390,L969-L974; NewLoadUnit/Arbiter7&#95;LoadStageIO.sv&#35;L253-L261](../../NewLoadUnit/LoadUnitS0.sv#L360-L390%2CL969-L974%3B%20NewLoadUnit%2FArbiter7_LoadStageIO.sv%23L253-L261) | active | [C47](#case-47) | PASS: 1 |
| S-S0-01-LOPRIO | R-S0-01 / inferred | [NewLoadUnit/LoadUnitS0.sv&#35;L360-L390,L969-L974; NewLoadUnit/Arbiter7&#95;LoadStageIO.sv&#35;L253-L261](../../NewLoadUnit/LoadUnitS0.sv#L360-L390%2CL969-L974%3B%20NewLoadUnit%2FArbiter7_LoadStageIO.sv%23L253-L261) | active | [C48](#case-48) | PASS: 1 |
| S-S0-02-ADDR | R-S0-02 / inferred | [NewLoadUnit/LoadUnitS0.sv&#35;L367-L425,L552-L587,L1004-L1035](../../NewLoadUnit/LoadUnitS0.sv#L367-L425%2CL552-L587%2CL1004-L1035) | active | [C7](#case-7), [C18](#case-18), [C49](#case-49) | PASS: 3 |
| S-S0-03-REQ | R-S0-03 / inferred | [NewLoadUnit/LoadUnitS0.sv&#35;L428-L441,L489-L491,L975-L1073,L1004-L1035](../../NewLoadUnit/LoadUnitS0.sv#L428-L441%2CL489-L491%2CL975-L1073%2CL1004-L1035) | active | [C50](#case-50) | PASS: 1 |
| S-TAIL-01 | R-TAIL-01 / inferred | [NewLoadUnit/LoadUnitS1.sv&#35;L376-L386,L831-L873; NewLoadUnit/LoadUnitS3.sv&#35;L446-L448,L524-L553; NewLoadUnit/LoadUnitS4.sv&#35;L1-L60; NewLoadUnit/design&#95;&#95;new-load-unit.md&#35;3-跨级数据通路](../../NewLoadUnit/LoadUnitS1.sv#L376-L386%2CL831-L873%3B%20NewLoadUnit%2FLoadUnitS3.sv%23L446-L448%2CL524-L553%3B%20NewLoadUnit%2FLoadUnitS4.sv%23L1-L60%3B%20NewLoadUnit%2Fdesign__new-load-unit.md%233-%E8%B7%A8%E7%BA%A7%E6%95%B0%E6%8D%AE%E9%80%9A%E8%B7%AF) | active | [C6](#case-6), [C51](#case-51) | PASS: 2 |
| S-TLB-01-FAULT | R-TLB-01 / inferred | [NewLoadUnit/LoadUnitS1.sv&#35;L362-L375,L522-L533,L813-L820; NewLoadUnit/LoadUnitS2.sv&#35;L797-L798; NewLoadUnit/LoadUnitS3.sv&#35;L946-L949](../../NewLoadUnit/LoadUnitS1.sv#L362-L375%2CL522-L533%2CL813-L820%3B%20NewLoadUnit%2FLoadUnitS2.sv%23L797-L798%3B%20NewLoadUnit%2FLoadUnitS3.sv%23L946-L949) | active | [C52](#case-52) | PASS: 1 |
| S-TLB-01-HIT | R-TLB-01 / inferred | [NewLoadUnit/LoadUnitS1.sv&#35;L362-L375,L522-L533,L813-L820; NewLoadUnit/LoadUnitS2.sv&#35;L797-L798; NewLoadUnit/LoadUnitS3.sv&#35;L946-L949](../../NewLoadUnit/LoadUnitS1.sv#L362-L375%2CL522-L533%2CL813-L820%3B%20NewLoadUnit%2FLoadUnitS2.sv%23L797-L798%3B%20NewLoadUnit%2FLoadUnitS3.sv%23L946-L949) | active | [C7](#case-7), [C53](#case-53) | PASS: 2 |
| S-TLB-01-MISS | R-TLB-01 / inferred | [NewLoadUnit/LoadUnitS1.sv&#35;L362-L375,L522-L533,L813-L820; NewLoadUnit/LoadUnitS2.sv&#35;L797-L798; NewLoadUnit/LoadUnitS3.sv&#35;L946-L949](../../NewLoadUnit/LoadUnitS1.sv#L362-L375%2CL522-L533%2CL813-L820%3B%20NewLoadUnit%2FLoadUnitS2.sv%23L797-L798%3B%20NewLoadUnit%2FLoadUnitS3.sv%23L946-L949) | active | [C54](#case-54) | PASS: 1 |
| S-TLB-01-NOQUERY | R-TLB-01 / inferred | [NewLoadUnit/LoadUnitS1.sv&#35;L362-L375,L522-L533,L813-L820; NewLoadUnit/LoadUnitS2.sv&#35;L797-L798; NewLoadUnit/LoadUnitS3.sv&#35;L946-L949](../../NewLoadUnit/LoadUnitS1.sv#L362-L375%2CL522-L533%2CL813-L820%3B%20NewLoadUnit%2FLoadUnitS2.sv%23L797-L798%3B%20NewLoadUnit%2FLoadUnitS3.sv%23L946-L949) | active | [C55](#case-55) | PASS: 1 |
| S-TRIG-01-ISVEC | R-TRIG-01 / inferred | [NewLoadUnit/LoadUnitS1.sv&#35;L462-L464,L707-L748; NewLoadUnit/MemTrigger.sv&#35;L44-L60; NewLoadUnit/LoadUnitS3.sv&#35;L497-L498,L817,L841](../../NewLoadUnit/LoadUnitS1.sv#L462-L464%2CL707-L748%3B%20NewLoadUnit%2FMemTrigger.sv%23L44-L60%3B%20NewLoadUnit%2FLoadUnitS3.sv%23L497-L498%2CL817%2CL841) | active | [C56](#case-56) | PASS: 1 |
| S-TRIG-01-MATCH | R-TRIG-01 / inferred | [NewLoadUnit/LoadUnitS1.sv&#35;L462-L464,L707-L748; NewLoadUnit/MemTrigger.sv&#35;L44-L60; NewLoadUnit/LoadUnitS3.sv&#35;L497-L498,L817,L841](../../NewLoadUnit/LoadUnitS1.sv#L462-L464%2CL707-L748%3B%20NewLoadUnit%2FMemTrigger.sv%23L44-L60%3B%20NewLoadUnit%2FLoadUnitS3.sv%23L497-L498%2CL817%2CL841) | active | [C19](#case-19), [C57](#case-57) | PASS: 2 |
| S-TRIG-01-NOQUERY | R-TRIG-01 / inferred | [NewLoadUnit/LoadUnitS1.sv&#35;L462-L464,L707-L748; NewLoadUnit/MemTrigger.sv&#35;L44-L60; NewLoadUnit/LoadUnitS3.sv&#35;L497-L498,L817,L841](../../NewLoadUnit/LoadUnitS1.sv#L462-L464%2CL707-L748%3B%20NewLoadUnit%2FMemTrigger.sv%23L44-L60%3B%20NewLoadUnit%2FLoadUnitS3.sv%23L497-L498%2CL817%2CL841) | active | [C58](#case-58) | PASS: 1 |
| S-UNCACHE-01-MMIO | R-UNCACHE-01 / inferred | [NewLoadUnit/LoadUnitS0.sv&#35;L1004-L1008,L1055-L1067; NewLoadUnit/LoadUnitDataPath.sv&#35;L326-L329; NewLoadUnit/LoadUnitS2.sv&#35;L412-L429,L522-L523; NewLoadUnit/LoadUnitS3.sv&#35;L550-L551,L818-L820,L893-L895,L1012-L1013](../../NewLoadUnit/LoadUnitS0.sv#L1004-L1008%2CL1055-L1067%3B%20NewLoadUnit%2FLoadUnitDataPath.sv%23L326-L329%3B%20NewLoadUnit%2FLoadUnitS2.sv%23L412-L429%2CL522-L523%3B%20NewLoadUnit%2FLoadUnitS3.sv%23L550-L551%2CL818-L820%2CL893-L895%2CL1012-L1013) | active | [C59](#case-59) | PASS: 1 |
| S-UNCACHE-01-NC | R-UNCACHE-01 / inferred | [NewLoadUnit/LoadUnitS0.sv&#35;L1004-L1008,L1055-L1067; NewLoadUnit/LoadUnitDataPath.sv&#35;L326-L329; NewLoadUnit/LoadUnitS2.sv&#35;L412-L429,L522-L523; NewLoadUnit/LoadUnitS3.sv&#35;L550-L551,L818-L820,L893-L895,L1012-L1013](../../NewLoadUnit/LoadUnitS0.sv#L1004-L1008%2CL1055-L1067%3B%20NewLoadUnit%2FLoadUnitDataPath.sv%23L326-L329%3B%20NewLoadUnit%2FLoadUnitS2.sv%23L412-L429%2CL522-L523%3B%20NewLoadUnit%2FLoadUnitS3.sv%23L550-L551%2CL818-L820%2CL893-L895%2CL1012-L1013) | active | [C60](#case-60) | PASS: 1 |
| S-VEC-01 | R-VEC-01 / inferred | [NewLoadUnit/LoadUnitS3.sv&#35;L543-L553,L801-L845; NewLoadUnit/NewLoadUnit.sv&#35;L2820-L2823](../../NewLoadUnit/LoadUnitS3.sv#L543-L553%2CL801-L845%3B%20NewLoadUnit%2FNewLoadUnit.sv%23L2820-L2823) | active | [C61](#case-61) | PASS: 1 |
| S-WB-01-EXC | R-WB-01 / inferred | [NewLoadUnit/LoadUnitS2.sv&#35;L713-L715,L846-L857; NewLoadUnit/LoadUnitS3.sv&#35;L446-L553,L803-L849,L893-L945,L1000-L1037; NewLoadUnit/LoadUnitS4.sv&#35;L1-L60](../../NewLoadUnit/LoadUnitS2.sv#L713-L715%2CL846-L857%3B%20NewLoadUnit%2FLoadUnitS3.sv%23L446-L553%2CL803-L849%2CL893-L945%2CL1000-L1037%3B%20NewLoadUnit%2FLoadUnitS4.sv%23L1-L60) | active | [C62](#case-62) | PASS: 1 |
| S-WB-01-FP | R-WB-01 / inferred | [NewLoadUnit/LoadUnitS2.sv&#35;L713-L715,L846-L857; NewLoadUnit/LoadUnitS3.sv&#35;L446-L553,L803-L849,L893-L945,L1000-L1037; NewLoadUnit/LoadUnitS4.sv&#35;L1-L60](../../NewLoadUnit/LoadUnitS2.sv#L713-L715%2CL846-L857%3B%20NewLoadUnit%2FLoadUnitS3.sv%23L446-L553%2CL803-L849%2CL893-L945%2CL1000-L1037%3B%20NewLoadUnit%2FLoadUnitS4.sv%23L1-L60) | active | [C1](#case-1) | PASS: 1 |
| S-WB-01-SCALAR | R-WB-01 / inferred | [NewLoadUnit/LoadUnitS2.sv&#35;L713-L715,L846-L857; NewLoadUnit/LoadUnitS3.sv&#35;L446-L553,L803-L849,L893-L945,L1000-L1037; NewLoadUnit/LoadUnitS4.sv&#35;L1-L60](../../NewLoadUnit/LoadUnitS2.sv#L713-L715%2CL846-L857%3B%20NewLoadUnit%2FLoadUnitS3.sv%23L446-L553%2CL803-L849%2CL893-L945%2CL1000-L1037%3B%20NewLoadUnit%2FLoadUnitS4.sv%23L1-L60) | active | [C3](#case-3), [C4](#case-4) | PASS: 2 |
| S-WB-01-WAKEUP | R-WB-01 / inferred | [NewLoadUnit/LoadUnitS2.sv&#35;L713-L715,L846-L857; NewLoadUnit/LoadUnitS3.sv&#35;L446-L553,L803-L849,L893-L945,L1000-L1037; NewLoadUnit/LoadUnitS4.sv&#35;L1-L60](../../NewLoadUnit/LoadUnitS2.sv#L713-L715%2CL846-L857%3B%20NewLoadUnit%2FLoadUnitS3.sv%23L446-L553%2CL803-L849%2CL893-L945%2CL1000-L1037%3B%20NewLoadUnit%2FLoadUnitS4.sv%23L1-L60) | active | [C63](#case-63) | PASS: 1 |
| S-WB-02-EXT | R-WB-02 / inferred | [NewLoadUnit/LoadUnitDataPath.sv&#35;L326-L419,L296-L313,L703-L714; NewLoadUnit/NewLoadUnit.sv&#35;L2820-L2823](../../NewLoadUnit/LoadUnitDataPath.sv#L326-L419%2CL296-L313%2CL703-L714%3B%20NewLoadUnit%2FNewLoadUnit.sv%23L2820-L2823) | active | [C20](#case-20), [C64](#case-64) | PASS: 2 |
| S-WB-02-MERGE | R-WB-02 / inferred | [NewLoadUnit/LoadUnitDataPath.sv&#35;L326-L419,L296-L313,L703-L714; NewLoadUnit/NewLoadUnit.sv&#35;L2820-L2823](../../NewLoadUnit/LoadUnitDataPath.sv#L326-L419%2CL296-L313%2CL703-L714%3B%20NewLoadUnit%2FNewLoadUnit.sv%23L2820-L2823) | active | [C9](#case-9), [C21](#case-21), [C65](#case-65) | PASS: 3 |
| S-WB-03-DCERR | R-WB-03 / inferred | [NewLoadUnit/LoadUnitS3.sv&#35;L449-L453,L511-L530,L534-L542,L549-L553,L568-L573,L846-L849,L951-L953,L1012-L1013; NewLoadUnit/LoadUnitS2.sv&#35;L548-L549; NewLoadUnit/NewLoadUnit.sv&#35;L288-L307](../../NewLoadUnit/LoadUnitS3.sv#L449-L453%2CL511-L530%2CL534-L542%2CL549-L553%2CL568-L573%2CL846-L849%2CL951-L953%2CL1012-L1013%3B%20NewLoadUnit%2FLoadUnitS2.sv%23L548-L549%3B%20NewLoadUnit%2FNewLoadUnit.sv%23L288-L307) | active | [C66](#case-66) | PASS: 1 |

### Bug / issue records

Failed case count: 0. Current-run issue record count: 0. Independent root-cause count: not established. Each current failure needs its own CASE report.

### Detailed cases

Look up the exact nodeid in [cases.json](../results/20261226T081053Z-168ecd33/cases.json) for full phase fields, capture text and truncation counts. Scenario tags refer to the planned contracts above. Implementation status, accepted stimulus, actual comparisons and per-UID completion are not established by this run receipt. Captured messages are not parsed into comparisons, completion or effective seed evidence. Waveform links do not prove analysis or continued file availability.

<a id="case-1"></a>

<details><summary>C1 · PASS · tests/test&#95;basic&#95;api.py::test&#95;api&#95;fp&#95;load&#95;identity&#95;and&#95;bounded&#95;completion</summary>

- selftest: false; roles: api; scenario tags: S-WB-01-FP
- declared_native_seed: 664997; effective native seed: not proved by receipt.
- Native DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
- Waveform: [results/20261226T081053Z-168ecd33/waveforms/main/dut-3.fst](../results/20261226T081053Z-168ecd33/waveforms/main/dut-3.fst); DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09283033106476068 | not recorded |
| call | passed | 0.07867655996233225 | not recorded |
| teardown | passed | 0.16110349516384304 | not recorded |

</details>

<a id="case-2"></a>

<details><summary>C2 · PASS · tests/test&#95;basic&#95;api.py::test&#95;api&#95;reset&#95;release&#95;clears&#95;control&#95;valids</summary>

- selftest: false; roles: api; scenario tags: S-RST-01-POR
- declared_native_seed: 664997; effective native seed: not proved by receipt.
- Native DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
- Waveform: [results/20261226T081053Z-168ecd33/waveforms/main/dut-0.fst](../results/20261226T081053Z-168ecd33/waveforms/main/dut-0.fst); DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.1218654119875282 | not recorded |
| call | passed | 0.05087407189421356 | not recorded |
| teardown | passed | 0.17700322601012886 | not recorded |

</details>

<a id="case-3"></a>

<details><summary>C3 · PASS · tests/test&#95;basic&#95;api.py::test&#95;api&#95;scalar&#95;load&#95;identity&#95;and&#95;bounded&#95;completion</summary>

- selftest: false; roles: api; scenario tags: S-WB-01-SCALAR
- declared_native_seed: 664997; effective native seed: not proved by receipt.
- Native DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
- Waveform: [results/20261226T081053Z-168ecd33/waveforms/main/dut-1.fst](../results/20261226T081053Z-168ecd33/waveforms/main/dut-1.fst); DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09357972396537662 | not recorded |
| call | passed | 0.07693623402155936 | not recorded |
| teardown | passed | 0.15926108392886817 | not recorded |

</details>

<a id="case-4"></a>

<details><summary>C4 · PASS · tests/test&#95;basic&#95;api.py::test&#95;api&#95;two&#95;distinct&#95;identities&#95;no&#95;extra&#95;responses</summary>

- selftest: false; roles: api; scenario tags: S-WB-01-SCALAR
- declared_native_seed: 664997; effective native seed: not proved by receipt.
- Native DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
- Waveform: [results/20261226T081053Z-168ecd33/waveforms/main/dut-2.fst](../results/20261226T081053Z-168ecd33/waveforms/main/dut-2.fst); DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09325636783614755 | not recorded |
| call | passed | 0.10495725204236805 | not recorded |
| teardown | passed | 0.16330347303301096 | not recorded |

</details>

<a id="case-5"></a>

<details><summary>C5 · PASS · tests/test&#95;coverage&#95;closure.py::test&#95;cov&#95;closure&#95;fast&#95;replay&#95;paddr</summary>

- selftest: false; roles: —; scenario tags: S-REPLAY-02-FAST
- declared_native_seed: 664997; effective native seed: not proved by receipt.
- Native DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
- Waveform: [results/20261226T081053Z-168ecd33/waveforms/main/dut-8.fst](../results/20261226T081053Z-168ecd33/waveforms/main/dut-8.fst); DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09433957817964256 | not recorded |
| call | passed | 0.6909913718700409 | not recorded |
| teardown | passed | 0.16188862011767924 | not recorded |

</details>

<a id="case-6"></a>

<details><summary>C6 · PASS · tests/test&#95;coverage&#95;closure.py::test&#95;cov&#95;closure&#95;idle&#95;payload&#95;sweep</summary>

- selftest: false; roles: —; scenario tags: S-PORT-03-LEGAL, S-TAIL-01
- declared_native_seed: 664997; effective native seed: not proved by receipt.
- Native DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
- Waveform: [results/20261226T081053Z-168ecd33/waveforms/main/dut-7.fst](../results/20261226T081053Z-168ecd33/waveforms/main/dut-7.fst); DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0934988318476826 | not recorded |
| call | passed | 0.5076650190167129 | not recorded |
| teardown | passed | 0.1631318680010736 | not recorded |

</details>

<a id="case-7"></a>

<details><summary>C7 · PASS · tests/test&#95;coverage&#95;closure.py::test&#95;cov&#95;closure&#95;ldin&#95;full&#95;width&#95;fields</summary>

- selftest: false; roles: —; scenario tags: S-S0-02-ADDR, S-TLB-01-HIT
- declared_native_seed: 664997; effective native seed: not proved by receipt.
- Native DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
- Waveform: [results/20261226T081053Z-168ecd33/waveforms/main/dut-4.fst](../results/20261226T081053Z-168ecd33/waveforms/main/dut-4.fst); DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0934079959988594 | not recorded |
| call | passed | 1.214927189052105 | not recorded |
| teardown | passed | 0.16585352481342852 | not recorded |

</details>

<a id="case-8"></a>

<details><summary>C8 · PASS · tests/test&#95;coverage&#95;closure.py::test&#95;cov&#95;closure&#95;replay&#95;full&#95;fields</summary>

- selftest: false; roles: —; scenario tags: S-KILL-01-DELAY, S-REPLAY-01-HIPRIO
- declared_native_seed: 664997; effective native seed: not proved by receipt.
- Native DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
- Waveform: [results/20261226T081053Z-168ecd33/waveforms/main/dut-6.fst](../results/20261226T081053Z-168ecd33/waveforms/main/dut-6.fst); DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09413805417716503 | not recorded |
| call | passed | 0.6008399499114603 | not recorded |
| teardown | passed | 0.15969425509683788 | not recorded |

</details>

<a id="case-9"></a>

<details><summary>C9 · PASS · tests/test&#95;coverage&#95;closure.py::test&#95;cov&#95;closure&#95;wide&#95;forward&#95;and&#95;tld&#95;channels</summary>

- selftest: false; roles: —; scenario tags: S-FWD-01-FORWARD, S-WB-02-MERGE
- declared_native_seed: 664997; effective native seed: not proved by receipt.
- Native DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
- Waveform: [results/20261226T081053Z-168ecd33/waveforms/main/dut-5.fst](../results/20261226T081053Z-168ecd33/waveforms/main/dut-5.fst); DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09360831300728023 | not recorded |
| call | passed | 0.9666598839685321 | not recorded |
| teardown | passed | 0.16556986700743437 | not recorded |

</details>

<a id="case-10"></a>

<details><summary>C10 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;envcheck&#95;bundle&#95;ownership&#95;and&#95;port&#95;errors</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 664997; effective native seed: not proved by receipt.
- Native DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.07558584492653608 | not recorded |
| call | passed | 0.013274800032377243 | not recorded |
| teardown | passed | 0.15529470890760422 | not recorded |

</details>

<a id="case-11"></a>

<details><summary>C11 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;envcheck&#95;checker&#95;legal&#95;and&#95;wrong&#95;field</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0004973488394171 | not recorded |
| call | passed | 0.0006313628982752562 | not recorded |
| teardown | passed | 0.00027608894743025303 | not recorded |

</details>

<a id="case-12"></a>

<details><summary>C12 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;envcheck&#95;checker&#95;wrong&#95;identity&#95;and&#95;duplicate</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00011244998313486576 | not recorded |
| call | passed | 0.0002797790803015232 | not recorded |
| teardown | passed | 9.925104677677155e-05 | not recorded |

</details>

<a id="case-13"></a>

<details><summary>C13 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;envcheck&#95;emit&#95;accept&#95;receive&#95;finish&#95;distinction</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 664997; effective native seed: not proved by receipt.
- Native DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09326247405260801 | not recorded |
| call | passed | 0.07685621385462582 | not recorded |
| teardown | passed | 0.14859893708489835 | not recorded |

</details>

<a id="case-14"></a>

<details><summary>C14 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;envcheck&#95;legal&#95;interaction&#95;control</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: 664997; effective native seed: not proved by receipt.
- Native DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.08375724288634956 | not recorded |
| call | passed | 0.08426734083332121 | not recorded |
| teardown | passed | 0.162468867842108 | not recorded |

</details>

<a id="case-15"></a>

<details><summary>C15 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;envcheck&#95;lost&#95;response&#95;and&#95;zero&#95;acceptance</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00010244990698993206 | not recorded |
| call | passed | 0.00015566102229058743 | not recorded |
| teardown | passed | 9.171199053525925e-05 | not recorded |

</details>

<a id="case-16"></a>

<details><summary>C16 · PASS · tests/test&#95;env&#95;selftest.py::test&#95;envcheck&#95;no&#95;silent&#95;zero&#95;fill</summary>

- selftest: true; roles: envcheck; scenario tags: —
- declared_native_seed: not recorded; effective native seed: not proved by receipt.
- No native DUT registered; no native execution credit inferred.

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.00017757900059223175 | not recorded |
| call | passed | 0.00028602592647075653 | not recorded |
| teardown | passed | 0.00010765506885945797 | not recorded |

</details>

<a id="case-17"></a>

<details><summary>C17 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;fwd&#95;01&#95;forward&#95;priority</summary>

- selftest: false; roles: random; scenario tags: S-FWD-01-FORWARD
- declared_native_seed: 664997; effective native seed: not proved by receipt.
- Native DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
- Waveform: [results/20261226T081053Z-168ecd33/waveforms/main/dut-12.fst](../results/20261226T081053Z-168ecd33/waveforms/main/dut-12.fst); DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09376050997525454 | not recorded |
| call | passed | 0.3252421668730676 | not recorded |
| teardown | passed | 1.9806893791537732 | not recorded |

**setup — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout setup; retained/original chars: 94/94; truncated at capture: false): &#91;random&#93; node=tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;fwd&#95;01&#95;forward&#95;priority seed=664997<br>

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 47/47; truncated at capture: false): &#91;random&#93; S-FWD-01-FORWARD seed=664997 cases=10<br>

</details>

<a id="case-18"></a>

<details><summary>C18 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;s0&#95;02&#95;addr&#95;matrix</summary>

- selftest: false; roles: random; scenario tags: S-S0-02-ADDR
- declared_native_seed: 664997; effective native seed: not proved by receipt.
- Native DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
- Waveform: [results/20261226T081053Z-168ecd33/waveforms/main/dut-9.fst](../results/20261226T081053Z-168ecd33/waveforms/main/dut-9.fst); DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09622571105137467 | not recorded |
| call | passed | 1.5153163350187242 | not recorded |
| teardown | passed | 0.16584704094566405 | not recorded |

**setup — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout setup; retained/original chars: 88/88; truncated at capture: false): &#91;random&#93; node=tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;s0&#95;02&#95;addr&#95;matrix seed=664997<br>

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 43/43; truncated at capture: false): &#91;random&#93; S-S0-02-ADDR seed=664997 cases=10<br>

</details>

<a id="case-19"></a>

<details><summary>C19 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;trig&#95;01&#95;match&#95;slots</summary>

- selftest: false; roles: random; scenario tags: S-TRIG-01-MATCH
- declared_native_seed: 664997; effective native seed: not proved by receipt.
- Native DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
- Waveform: [results/20261226T081053Z-168ecd33/waveforms/main/dut-13.fst](../results/20261226T081053Z-168ecd33/waveforms/main/dut-13.fst); DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09366355882957578 | not recorded |
| call | passed | 0.8270637518726289 | not recorded |
| teardown | passed | 0.25342832901515067 | not recorded |

**setup — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout setup; retained/original chars: 90/90; truncated at capture: false): &#91;random&#93; node=tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;trig&#95;01&#95;match&#95;slots seed=664997<br>

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 46/46; truncated at capture: false): &#91;random&#93; S-TRIG-01-MATCH seed=664997 cases=10<br>

</details>

<a id="case-20"></a>

<details><summary>C20 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;wb&#95;02&#95;ext&#95;matrix</summary>

- selftest: false; roles: random; scenario tags: S-WB-02-EXT
- declared_native_seed: 664997; effective native seed: not proved by receipt.
- Native DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
- Waveform: [results/20261226T081053Z-168ecd33/waveforms/main/dut-11.fst](../results/20261226T081053Z-168ecd33/waveforms/main/dut-11.fst); DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09411026490852237 | not recorded |
| call | passed | 0.6807621181942523 | not recorded |
| teardown | passed | 0.15752722695469856 | not recorded |

**setup — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout setup; retained/original chars: 87/87; truncated at capture: false): &#91;random&#93; node=tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;wb&#95;02&#95;ext&#95;matrix seed=664997<br>

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 42/42; truncated at capture: false): &#91;random&#93; S-WB-02-EXT seed=664997 cases=10<br>

</details>

<a id="case-21"></a>

<details><summary>C21 · PASS · tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;wb&#95;02&#95;merge&#95;priority</summary>

- selftest: false; roles: random; scenario tags: S-WB-02-MERGE
- declared_native_seed: 664997; effective native seed: not proved by receipt.
- Native DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
- Waveform: [results/20261226T081053Z-168ecd33/waveforms/main/dut-10.fst](../results/20261226T081053Z-168ecd33/waveforms/main/dut-10.fst); DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0941792968660593 | not recorded |
| call | passed | 0.6955293049104512 | not recorded |
| teardown | passed | 0.16273082210682333 | not recorded |

**setup — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout setup; retained/original chars: 91/91; truncated at capture: false): &#91;random&#93; node=tests/test&#95;random&#95;scenarios.py::test&#95;random&#95;wb&#95;02&#95;merge&#95;priority seed=664997<br>

**call — runtime captured diagnostics, not independent proof:** 1 retained sections; omitted_sections: 0; omitted_chars: 0.
First section preview (Captured stdout call; retained/original chars: 44/44; truncated at capture: false): &#91;random&#93; S-WB-02-MERGE seed=664997 cases=10<br>

</details>

<a id="case-22"></a>

<details><summary>C22 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;fwd&#95;01&#95;cause</summary>

- selftest: false; roles: —; scenario tags: S-FWD-01-CAUSE
- declared_native_seed: 664997; effective native seed: not proved by receipt.
- Native DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
- Waveform: [results/20261226T081053Z-168ecd33/waveforms/main/dut-43.fst](../results/20261226T081053Z-168ecd33/waveforms/main/dut-43.fst); DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09398539899848402 | not recorded |
| call | passed | 0.48635967914015055 | not recorded |
| teardown | passed | 0.15772030781954527 | not recorded |

</details>

<a id="case-23"></a>

<details><summary>C23 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;fwd&#95;01&#95;class</summary>

- selftest: false; roles: —; scenario tags: S-FWD-01-CLASS
- declared_native_seed: 664997; effective native seed: not proved by receipt.
- Native DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
- Waveform: [results/20261226T081053Z-168ecd33/waveforms/main/dut-41.fst](../results/20261226T081053Z-168ecd33/waveforms/main/dut-41.fst); DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09499100712127984 | not recorded |
| call | passed | 0.2655443139374256 | not recorded |
| teardown | passed | 0.16362108406610787 | not recorded |

</details>

<a id="case-24"></a>

<details><summary>C24 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;fwd&#95;01&#95;forward</summary>

- selftest: false; roles: —; scenario tags: S-FWD-01-FORWARD
- declared_native_seed: 664997; effective native seed: not proved by receipt.
- Native DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
- Waveform: [results/20261226T081053Z-168ecd33/waveforms/main/dut-42.fst](../results/20261226T081053Z-168ecd33/waveforms/main/dut-42.fst); DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09394711093045771 | not recorded |
| call | passed | 0.296179834054783 | not recorded |
| teardown | passed | 0.16270927479490638 | not recorded |

</details>

<a id="case-25"></a>

<details><summary>C25 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;fwd&#95;01&#95;rollback</summary>

- selftest: false; roles: —; scenario tags: S-FWD-01-ROLLBACK
- declared_native_seed: 664997; effective native seed: not proved by receipt.
- Native DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
- Waveform: [results/20261226T081053Z-168ecd33/waveforms/main/dut-44.fst](../results/20261226T081053Z-168ecd33/waveforms/main/dut-44.fst); DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09403128083795309 | not recorded |
| call | passed | 0.24218339286744595 | not recorded |
| teardown | passed | 1.9794327039271593 | not recorded |

</details>

<a id="case-26"></a>

<details><summary>C26 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;kill&#95;01&#95;basic</summary>

- selftest: false; roles: —; scenario tags: S-KILL-01-BASIC
- declared_native_seed: 664997; effective native seed: not proved by receipt.
- Native DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
- Waveform: [results/20261226T081053Z-168ecd33/waveforms/main/dut-33.fst](../results/20261226T081053Z-168ecd33/waveforms/main/dut-33.fst); DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09376116702333093 | not recorded |
| call | passed | 0.31038931710645556 | not recorded |
| teardown | passed | 0.16252261702902615 | not recorded |

</details>

<a id="case-27"></a>

<details><summary>C27 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;kill&#95;01&#95;delay</summary>

- selftest: false; roles: —; scenario tags: S-KILL-01-DELAY
- declared_native_seed: 664997; effective native seed: not proved by receipt.
- Native DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
- Waveform: [results/20261226T081053Z-168ecd33/waveforms/main/dut-35.fst](../results/20261226T081053Z-168ecd33/waveforms/main/dut-35.fst); DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09411618602462113 | not recorded |
| call | passed | 0.4212774250190705 | not recorded |
| teardown | passed | 0.16539015900343657 | not recorded |

</details>

<a id="case-28"></a>

<details><summary>C28 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;kill&#95;01&#95;killcond</summary>

- selftest: false; roles: —; scenario tags: S-KILL-01-KILLCOND
- declared_native_seed: 664997; effective native seed: not proved by receipt.
- Native DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
- Waveform: [results/20261226T081053Z-168ecd33/waveforms/main/dut-36.fst](../results/20261226T081053Z-168ecd33/waveforms/main/dut-36.fst); DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09365314315073192 | not recorded |
| call | passed | 0.28617136110551655 | not recorded |
| teardown | passed | 0.16063979896716774 | not recorded |

</details>

<a id="case-29"></a>

<details><summary>C29 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;kill&#95;01&#95;nomatch</summary>

- selftest: false; roles: —; scenario tags: S-KILL-01-NOMATCH
- declared_native_seed: 664997; effective native seed: not proved by receipt.
- Native DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
- Waveform: [results/20261226T081053Z-168ecd33/waveforms/main/dut-34.fst](../results/20261226T081053Z-168ecd33/waveforms/main/dut-34.fst); DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09441913804039359 | not recorded |
| call | passed | 0.30187447811476886 | not recorded |
| teardown | passed | 0.1608845959417522 | not recorded |

</details>

<a id="case-30"></a>

<details><summary>C30 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;nuke&#95;01&#95;query</summary>

- selftest: false; roles: —; scenario tags: S-NUKE-01-QUERY
- declared_native_seed: 664997; effective native seed: not proved by receipt.
- Native DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
- Waveform: [results/20261226T081053Z-168ecd33/waveforms/main/dut-51.fst](../results/20261226T081053Z-168ecd33/waveforms/main/dut-51.fst); DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09429575107060373 | not recorded |
| call | passed | 0.2741760900244117 | not recorded |
| teardown | passed | 0.16438627196475863 | not recorded |

</details>

<a id="case-31"></a>

<details><summary>C31 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;nuke&#95;02&#95;sta</summary>

- selftest: false; roles: —; scenario tags: S-NUKE-02-STA
- declared_native_seed: 664997; effective native seed: not proved by receipt.
- Native DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
- Waveform: [results/20261226T081053Z-168ecd33/waveforms/main/dut-52.fst](../results/20261226T081053Z-168ecd33/waveforms/main/dut-52.fst); DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09512678789906204 | not recorded |
| call | passed | 0.46266354504041374 | not recorded |
| teardown | passed | 0.1616648300550878 | not recorded |

</details>

<a id="case-32"></a>

<details><summary>C32 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;obs&#95;01&#95;static</summary>

- selftest: false; roles: —; scenario tags: S-OBS-01-STATIC
- declared_native_seed: 664997; effective native seed: not proved by receipt.
- Native DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
- Waveform: [results/20261226T081053Z-168ecd33/waveforms/main/dut-58.fst](../results/20261226T081053Z-168ecd33/waveforms/main/dut-58.fst); DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09463773691095412 | not recorded |
| call | passed | 0.023884547874331474 | not recorded |
| teardown | passed | 0.16931269806809723 | not recorded |

</details>

<a id="case-33"></a>

<details><summary>C33 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;perf&#95;01&#95;perf</summary>

- selftest: false; roles: —; scenario tags: S-PERF-01-PERF
- declared_native_seed: 664997; effective native seed: not proved by receipt.
- Native DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
- Waveform: [results/20261226T081053Z-168ecd33/waveforms/main/dut-55.fst](../results/20261226T081053Z-168ecd33/waveforms/main/dut-55.fst); DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0945303610060364 | not recorded |
| call | passed | 0.5992274549789727 | not recorded |
| teardown | passed | 0.16391699691303074 | not recorded |

</details>

<a id="case-34"></a>

<details><summary>C34 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;perf&#95;01&#95;swinstr</summary>

- selftest: false; roles: —; scenario tags: S-PERF-01-SWINSTR
- declared_native_seed: 664997; effective native seed: not proved by receipt.
- Native DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
- Waveform: [results/20261226T081053Z-168ecd33/waveforms/main/dut-54.fst](../results/20261226T081053Z-168ecd33/waveforms/main/dut-54.fst); DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09481527493335307 | not recorded |
| call | passed | 0.2586706909351051 | not recorded |
| teardown | passed | 0.16644979803822935 | not recorded |

</details>

<a id="case-35"></a>

<details><summary>C35 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;perf&#95;01&#95;train</summary>

- selftest: false; roles: —; scenario tags: S-PERF-01-TRAIN
- declared_native_seed: 664997; effective native seed: not proved by receipt.
- Native DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
- Waveform: [results/20261226T081053Z-168ecd33/waveforms/main/dut-53.fst](../results/20261226T081053Z-168ecd33/waveforms/main/dut-53.fst); DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0947175060864538 | not recorded |
| call | passed | 0.3543722617905587 | not recorded |
| teardown | passed | 0.164196367142722 | not recorded |

</details>

<a id="case-36"></a>

<details><summary>C36 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;port&#95;01&#95;static</summary>

- selftest: false; roles: —; scenario tags: S-PORT-01-STATIC
- declared_native_seed: 664997; effective native seed: not proved by receipt.
- Native DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
- Waveform: [results/20261226T081053Z-168ecd33/waveforms/main/dut-15.fst](../results/20261226T081053Z-168ecd33/waveforms/main/dut-15.fst); DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09362033987417817 | not recorded |
| call | passed | 0.048175395000725985 | not recorded |
| teardown | passed | 0.16382439597509801 | not recorded |

</details>

<a id="case-37"></a>

<details><summary>C37 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;port&#95;02&#95;diff</summary>

- selftest: false; roles: —; scenario tags: S-PORT-02-DIFF
- declared_native_seed: 664997; effective native seed: not proved by receipt.
- Native DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
- Waveform: [results/20261226T081053Z-168ecd33/waveforms/main/dut-16.fst](../results/20261226T081053Z-168ecd33/waveforms/main/dut-16.fst); DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09364433796145022 | not recorded |
| call | passed | 0.022547770058736205 | not recorded |
| teardown | passed | 0.16092748008668423 | not recorded |

</details>

<a id="case-38"></a>

<details><summary>C38 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;port&#95;03&#95;legal</summary>

- selftest: false; roles: —; scenario tags: S-PORT-03-LEGAL
- declared_native_seed: 664997; effective native seed: not proved by receipt.
- Native DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
- Waveform: [results/20261226T081053Z-168ecd33/waveforms/main/dut-17.fst](../results/20261226T081053Z-168ecd33/waveforms/main/dut-17.fst); DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09389801206998527 | not recorded |
| call | passed | 0.3877824288792908 | not recorded |
| teardown | passed | 0.16204927093349397 | not recorded |

</details>

<a id="case-39"></a>

<details><summary>C39 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;prefetch&#95;01&#95;hw</summary>

- selftest: false; roles: —; scenario tags: S-PREFETCH-01-HW
- declared_native_seed: 664997; effective native seed: not proved by receipt.
- Native DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
- Waveform: [results/20261226T081053Z-168ecd33/waveforms/main/dut-56.fst](../results/20261226T081053Z-168ecd33/waveforms/main/dut-56.fst); DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09542200807482004 | not recorded |
| call | passed | 0.24724739789962769 | not recorded |
| teardown | passed | 0.16752019803971052 | not recorded |

</details>

<a id="case-40"></a>

<details><summary>C40 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;prefetch&#95;01&#95;sw</summary>

- selftest: false; roles: —; scenario tags: S-PREFETCH-01-SW
- declared_native_seed: 664997; effective native seed: not proved by receipt.
- Native DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
- Waveform: [results/20261226T081053Z-168ecd33/waveforms/main/dut-57.fst](../results/20261226T081053Z-168ecd33/waveforms/main/dut-57.fst); DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09485822496935725 | not recorded |
| call | passed | 0.17687517195008695 | not recorded |
| teardown | passed | 0.1805118340998888 | not recorded |

</details>

<a id="case-41"></a>

<details><summary>C41 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;replay&#95;01&#95;hiprio</summary>

- selftest: false; roles: —; scenario tags: S-REPLAY-01-HIPRIO
- declared_native_seed: 664997; effective native seed: not proved by receipt.
- Native DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
- Waveform: [results/20261226T081053Z-168ecd33/waveforms/main/dut-29.fst](../results/20261226T081053Z-168ecd33/waveforms/main/dut-29.fst); DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.0937410390470177 | not recorded |
| call | passed | 0.20650658197700977 | not recorded |
| teardown | passed | 0.16347930300980806 | not recorded |

</details>

<a id="case-42"></a>

<details><summary>C42 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;replay&#95;01&#95;loprio</summary>

- selftest: false; roles: —; scenario tags: S-REPLAY-01-LOPRIO
- declared_native_seed: 664997; effective native seed: not proved by receipt.
- Native DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
- Waveform: [results/20261226T081053Z-168ecd33/waveforms/main/dut-30.fst](../results/20261226T081053Z-168ecd33/waveforms/main/dut-30.fst); DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09432891383767128 | not recorded |
| call | passed | 0.31071727396920323 | not recorded |
| teardown | passed | 0.15891396417282522 | not recorded |

</details>

<a id="case-43"></a>

<details><summary>C43 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;replay&#95;02&#95;fast</summary>

- selftest: false; roles: —; scenario tags: S-REPLAY-02-FAST
- declared_native_seed: 664997; effective native seed: not proved by receipt.
- Native DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
- Waveform: [results/20261226T081053Z-168ecd33/waveforms/main/dut-31.fst](../results/20261226T081053Z-168ecd33/waveforms/main/dut-31.fst); DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09374252101406455 | not recorded |
| call | passed | 0.36934305005706847 | not recorded |
| teardown | passed | 0.16074587916955352 | not recorded |

</details>

<a id="case-44"></a>

<details><summary>C44 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;replay&#95;03&#95;special</summary>

- selftest: false; roles: —; scenario tags: S-REPLAY-03-SPECIAL
- declared_native_seed: 664997; effective native seed: not proved by receipt.
- Native DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
- Waveform: [results/20261226T081053Z-168ecd33/waveforms/main/dut-32.fst](../results/20261226T081053Z-168ecd33/waveforms/main/dut-32.fst); DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09391389787197113 | not recorded |
| call | passed | 0.2670424208045006 | not recorded |
| teardown | passed | 0.15935497195459902 | not recorded |

</details>

<a id="case-45"></a>

<details><summary>C45 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;rst&#95;02&#95;pipe</summary>

- selftest: false; roles: —; scenario tags: S-RST-02-PIPE
- declared_native_seed: 664997; effective native seed: not proved by receipt.
- Native DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
- Waveform: [results/20261226T081053Z-168ecd33/waveforms/main/dut-14.fst](../results/20261226T081053Z-168ecd33/waveforms/main/dut-14.fst); DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09406408597715199 | not recorded |
| call | passed | 0.12854607496410608 | not recorded |
| teardown | passed | 0.1640310490038246 | not recorded |

</details>

<a id="case-46"></a>

<details><summary>C46 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;s0&#95;01&#95;arb</summary>

- selftest: false; roles: —; scenario tags: S-S0-01-ARB
- declared_native_seed: 664997; effective native seed: not proved by receipt.
- Native DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
- Waveform: [results/20261226T081053Z-168ecd33/waveforms/main/dut-18.fst](../results/20261226T081053Z-168ecd33/waveforms/main/dut-18.fst); DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09367779293097556 | not recorded |
| call | passed | 0.2069651880301535 | not recorded |
| teardown | passed | 0.1624775140080601 | not recorded |

</details>

<a id="case-47"></a>

<details><summary>C47 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;s0&#95;01&#95;backpressure</summary>

- selftest: false; roles: —; scenario tags: S-S0-01-BACKPRESSURE
- declared_native_seed: 664997; effective native seed: not proved by receipt.
- Native DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
- Waveform: [results/20261226T081053Z-168ecd33/waveforms/main/dut-20.fst](../results/20261226T081053Z-168ecd33/waveforms/main/dut-20.fst); DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09468907886184752 | not recorded |
| call | passed | 0.21571426186710596 | not recorded |
| teardown | passed | 0.16018582205288112 | not recorded |

</details>

<a id="case-48"></a>

<details><summary>C48 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;s0&#95;01&#95;loprio</summary>

- selftest: false; roles: —; scenario tags: S-S0-01-LOPRIO
- declared_native_seed: 664997; effective native seed: not proved by receipt.
- Native DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
- Waveform: [results/20261226T081053Z-168ecd33/waveforms/main/dut-19.fst](../results/20261226T081053Z-168ecd33/waveforms/main/dut-19.fst); DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09454204491339624 | not recorded |
| call | passed | 0.3111658950801939 | not recorded |
| teardown | passed | 0.16215780307538807 | not recorded |

</details>

<a id="case-49"></a>

<details><summary>C49 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;s0&#95;02&#95;addr</summary>

- selftest: false; roles: —; scenario tags: S-S0-02-ADDR
- declared_native_seed: 664997; effective native seed: not proved by receipt.
- Native DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
- Waveform: [results/20261226T081053Z-168ecd33/waveforms/main/dut-21.fst](../results/20261226T081053Z-168ecd33/waveforms/main/dut-21.fst); DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09416502784006298 | not recorded |
| call | passed | 1.5434257809538394 | not recorded |
| teardown | passed | 0.16005863202735782 | not recorded |

</details>

<a id="case-50"></a>

<details><summary>C50 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;s0&#95;03&#95;req</summary>

- selftest: false; roles: —; scenario tags: S-S0-03-REQ
- declared_native_seed: 664997; effective native seed: not proved by receipt.
- Native DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
- Waveform: [results/20261226T081053Z-168ecd33/waveforms/main/dut-22.fst](../results/20261226T081053Z-168ecd33/waveforms/main/dut-22.fst); DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09596503200009465 | not recorded |
| call | passed | 0.5850708039943129 | not recorded |
| teardown | passed | 0.15857006516307592 | not recorded |

</details>

<a id="case-51"></a>

<details><summary>C51 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;tail&#95;01</summary>

- selftest: false; roles: —; scenario tags: S-TAIL-01
- declared_native_seed: 664997; effective native seed: not proved by receipt.
- Native DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
- Waveform: [results/20261226T081053Z-168ecd33/waveforms/main/dut-28.fst](../results/20261226T081053Z-168ecd33/waveforms/main/dut-28.fst); DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09376337798312306 | not recorded |
| call | passed | 0.2432871840428561 | not recorded |
| teardown | passed | 1.9047019220888615 | not recorded |

</details>

<a id="case-52"></a>

<details><summary>C52 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;tlb&#95;01&#95;fault</summary>

- selftest: false; roles: —; scenario tags: S-TLB-01-FAULT
- declared_native_seed: 664997; effective native seed: not proved by receipt.
- Native DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
- Waveform: [results/20261226T081053Z-168ecd33/waveforms/main/dut-39.fst](../results/20261226T081053Z-168ecd33/waveforms/main/dut-39.fst); DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09575223783031106 | not recorded |
| call | passed | 0.2862253189086914 | not recorded |
| teardown | passed | 0.1644894180353731 | not recorded |

</details>

<a id="case-53"></a>

<details><summary>C53 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;tlb&#95;01&#95;hit</summary>

- selftest: false; roles: —; scenario tags: S-TLB-01-HIT
- declared_native_seed: 664997; effective native seed: not proved by receipt.
- Native DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
- Waveform: [results/20261226T081053Z-168ecd33/waveforms/main/dut-37.fst](../results/20261226T081053Z-168ecd33/waveforms/main/dut-37.fst); DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09400945203378797 | not recorded |
| call | passed | 0.14567090501077473 | not recorded |
| teardown | passed | 0.15916981012560427 | not recorded |

</details>

<a id="case-54"></a>

<details><summary>C54 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;tlb&#95;01&#95;miss</summary>

- selftest: false; roles: —; scenario tags: S-TLB-01-MISS
- declared_native_seed: 664997; effective native seed: not proved by receipt.
- Native DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
- Waveform: [results/20261226T081053Z-168ecd33/waveforms/main/dut-38.fst](../results/20261226T081053Z-168ecd33/waveforms/main/dut-38.fst); DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09385538101196289 | not recorded |
| call | passed | 0.17527045006863773 | not recorded |
| teardown | passed | 0.1791278040036559 | not recorded |

</details>

<a id="case-55"></a>

<details><summary>C55 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;tlb&#95;01&#95;noquery</summary>

- selftest: false; roles: —; scenario tags: S-TLB-01-NOQUERY
- declared_native_seed: 664997; effective native seed: not proved by receipt.
- Native DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
- Waveform: [results/20261226T081053Z-168ecd33/waveforms/main/dut-40.fst](../results/20261226T081053Z-168ecd33/waveforms/main/dut-40.fst); DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09462627908214927 | not recorded |
| call | passed | 0.3114228011108935 | not recorded |
| teardown | passed | 0.16701390105299652 | not recorded |

</details>

<a id="case-56"></a>

<details><summary>C56 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;trig&#95;01&#95;isvec</summary>

- selftest: false; roles: —; scenario tags: S-TRIG-01-ISVEC
- declared_native_seed: 664997; effective native seed: not proved by receipt.
- Native DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
- Waveform: [results/20261226T081053Z-168ecd33/waveforms/main/dut-50.fst](../results/20261226T081053Z-168ecd33/waveforms/main/dut-50.fst); DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09358946606516838 | not recorded |
| call | passed | 0.46895070699974895 | not recorded |
| teardown | passed | 0.16341702383942902 | not recorded |

</details>

<a id="case-57"></a>

<details><summary>C57 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;trig&#95;01&#95;match</summary>

- selftest: false; roles: —; scenario tags: S-TRIG-01-MATCH
- declared_native_seed: 664997; effective native seed: not proved by receipt.
- Native DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
- Waveform: [results/20261226T081053Z-168ecd33/waveforms/main/dut-48.fst](../results/20261226T081053Z-168ecd33/waveforms/main/dut-48.fst); DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09419857803732157 | not recorded |
| call | passed | 1.265612425049767 | not recorded |
| teardown | passed | 0.16097025200724602 | not recorded |

</details>

<a id="case-58"></a>

<details><summary>C58 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;trig&#95;01&#95;noquery</summary>

- selftest: false; roles: —; scenario tags: S-TRIG-01-NOQUERY
- declared_native_seed: 664997; effective native seed: not proved by receipt.
- Native DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
- Waveform: [results/20261226T081053Z-168ecd33/waveforms/main/dut-49.fst](../results/20261226T081053Z-168ecd33/waveforms/main/dut-49.fst); DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09481672593392432 | not recorded |
| call | passed | 0.19023704016581178 | not recorded |
| teardown | passed | 0.16259833192452788 | not recorded |

</details>

<a id="case-59"></a>

<details><summary>C59 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;uncache&#95;01&#95;mmio</summary>

- selftest: false; roles: —; scenario tags: S-UNCACHE-01-MMIO
- declared_native_seed: 664997; effective native seed: not proved by receipt.
- Native DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
- Waveform: [results/20261226T081053Z-168ecd33/waveforms/main/dut-46.fst](../results/20261226T081053Z-168ecd33/waveforms/main/dut-46.fst); DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09427730902098119 | not recorded |
| call | passed | 0.3289109591860324 | not recorded |
| teardown | passed | 0.16430122801102698 | not recorded |

</details>

<a id="case-60"></a>

<details><summary>C60 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;uncache&#95;01&#95;nc</summary>

- selftest: false; roles: —; scenario tags: S-UNCACHE-01-NC
- declared_native_seed: 664997; effective native seed: not proved by receipt.
- Native DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
- Waveform: [results/20261226T081053Z-168ecd33/waveforms/main/dut-45.fst](../results/20261226T081053Z-168ecd33/waveforms/main/dut-45.fst); DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09516114299185574 | not recorded |
| call | passed | 0.19148123683407903 | not recorded |
| teardown | passed | 0.15919574885629117 | not recorded |

</details>

<a id="case-61"></a>

<details><summary>C61 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;vec&#95;01</summary>

- selftest: false; roles: —; scenario tags: S-VEC-01
- declared_native_seed: 664997; effective native seed: not proved by receipt.
- Native DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
- Waveform: [results/20261226T081053Z-168ecd33/waveforms/main/dut-47.fst](../results/20261226T081053Z-168ecd33/waveforms/main/dut-47.fst); DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09532911702990532 | not recorded |
| call | passed | 0.17224101698957384 | not recorded |
| teardown | passed | 0.15932737104594707 | not recorded |

</details>

<a id="case-62"></a>

<details><summary>C62 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;wb&#95;01&#95;exc</summary>

- selftest: false; roles: —; scenario tags: S-WB-01-EXC
- declared_native_seed: 664997; effective native seed: not proved by receipt.
- Native DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
- Waveform: [results/20261226T081053Z-168ecd33/waveforms/main/dut-23.fst](../results/20261226T081053Z-168ecd33/waveforms/main/dut-23.fst); DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.093452338129282 | not recorded |
| call | passed | 0.4735069628804922 | not recorded |
| teardown | passed | 0.16005302988924086 | not recorded |

</details>

<a id="case-63"></a>

<details><summary>C63 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;wb&#95;01&#95;wakeup</summary>

- selftest: false; roles: —; scenario tags: S-WB-01-WAKEUP
- declared_native_seed: 664997; effective native seed: not proved by receipt.
- Native DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
- Waveform: [results/20261226T081053Z-168ecd33/waveforms/main/dut-24.fst](../results/20261226T081053Z-168ecd33/waveforms/main/dut-24.fst); DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09391706809401512 | not recorded |
| call | passed | 0.8786083238665015 | not recorded |
| teardown | passed | 0.16173983900807798 | not recorded |

</details>

<a id="case-64"></a>

<details><summary>C64 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;wb&#95;02&#95;ext</summary>

- selftest: false; roles: —; scenario tags: S-WB-02-EXT
- declared_native_seed: 664997; effective native seed: not proved by receipt.
- Native DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
- Waveform: [results/20261226T081053Z-168ecd33/waveforms/main/dut-26.fst](../results/20261226T081053Z-168ecd33/waveforms/main/dut-26.fst); DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09338733786717057 | not recorded |
| call | passed | 1.5870225308462977 | not recorded |
| teardown | passed | 0.15981897595338523 | not recorded |

</details>

<a id="case-65"></a>

<details><summary>C65 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;wb&#95;02&#95;merge</summary>

- selftest: false; roles: —; scenario tags: S-WB-02-MERGE
- declared_native_seed: 664997; effective native seed: not proved by receipt.
- Native DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
- Waveform: [results/20261226T081053Z-168ecd33/waveforms/main/dut-25.fst](../results/20261226T081053Z-168ecd33/waveforms/main/dut-25.fst); DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09397855214774609 | not recorded |
| call | passed | 0.4344963429030031 | not recorded |
| teardown | passed | 0.15974686481058598 | not recorded |

</details>

<a id="case-66"></a>

<details><summary>C66 · PASS · tests/test&#95;scenario&#95;templates.py::test&#95;template&#95;s&#95;wb&#95;03&#95;dcerr</summary>

- selftest: false; roles: —; scenario tags: S-WB-03-DCERR
- declared_native_seed: 664997; effective native seed: not proved by receipt.
- Native DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py; matching build IDs: 8dc929e08e977aba1af13377d3c6a82b330f08b0174671c848d77741a56e94c8
- Waveform: [results/20261226T081053Z-168ecd33/waveforms/main/dut-27.fst](../results/20261226T081053Z-168ecd33/waveforms/main/dut-27.fst); DUT: class: DUTNewLoadUnit; source: /home/piyan/XS/workspace/output/task-000048/workspace/ut&#95;project/dut/NewLoadUnit/&#95;&#95;init&#95;&#95;.py

| Phase | Outcome | Duration (s) | wasxfail |
|---|---|---:|---|
| setup | passed | 0.09363318583928049 | not recorded |
| call | passed | 0.8273272030055523 | not recorded |
| teardown | passed | 0.16443851497024298 | not recorded |

</details>

### Run provenance and original artifacts

- Recorded runtime: python: /home/piyan/.venvs/ucagent/bin/python; toffee&#95;module: /home/piyan/.venvs/ucagent/lib/python3.12/site-packages/toffee/&#95;&#95;init&#95;&#95;.py; toffee&#95;version: 2.4.1; xcomm&#95;version: 2.1.0
- Recorded selection: keyword: ; markers: ; targets: tests
- Recorded exit code: 0 (not a hardware verdict)
- Source-map identity: files: 58; sha256: 753b3d862deb00c5bf5660aa2c61528327ee21f4796e4232c20709b20eeae857
- Receipt signature: 31bdf672e7991de25a9d85bc4048a68c6e41733bcea3144a24d54ae109ad4858

The receipt and manifest retain source hashes and build identities. Equal requested or declared seeds do not establish identical native stimulus across versions.

- [results/20261226T081053Z-168ecd33/cases.json](../results/20261226T081053Z-168ecd33/cases.json)
- [results/20261226T081053Z-168ecd33/junit.xml](../results/20261226T081053Z-168ecd33/junit.xml)
- [results/20261226T081053Z-168ecd33/manifest.json](../results/20261226T081053Z-168ecd33/manifest.json)
- [results/20261226T081053Z-168ecd33/receipt.json](../results/20261226T081053Z-168ecd33/receipt.json)
- [results/20261226T081053Z-168ecd33/stderr.log](../results/20261226T081053Z-168ecd33/stderr.log)
- [results/20261226T081053Z-168ecd33/stdout.log](../results/20261226T081053Z-168ecd33/stdout.log)

<!-- toffee-ut-summary:end -->
