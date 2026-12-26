
# Arbiter3_StoreStageIO 分阶段复核证据

## 当前运行与范围

前序随机阶段（generate_random_test_cases）与本阶段全局复核（verification_review_and_summary）均基于当前有效全量运行 `results/20261226T053220Z-3373ef7c`（`full_selection=true`，种子 112514，原生构建 `1534c3803ad2191a7c6c2a8096a9f4f8841d2d5971edbb87a889f1ca18ddea3b`，DUT RTL、测试与构建未变）。本轮全量 15 个节点全部 PASS（0 FAIL、0 ERROR、0 XPASS、0 uncertain）；本次全量相对上一全量 `results/20261226T052023Z-c4e55e9a` 仅把验证规格中 2 个 open gap 行移入独立 deferred 场景（S-BUBBLE-CONTRACT、S-OBS-CONSUMER-CONTRACT）并重新发布；随机节点此前相对更早全量 `results/20261226T051134Z-bbc6e10e` `tests/test_random_bernoulli.py::test_random_bernoulli_legal_evaluations` 补强为合法反压历史（in_1 在 valid && !ready 时保持请求与载荷直到接受）并增加 S-COMB 场景标记。

已发布历史全量 `results/20261226T052023Z-c4e55e9a` 与 `results/20261226T051134Z-bbc6e10e` 的功能覆盖已为 100.0%（7 个正式覆盖组，`unhit=0`）。本阶段更新后的随机节点在真实 DUT 上执行 64 次合法独立 Bernoulli(p=0.5) 组合求值（定向运行 `results/20261226T052013Z-3689776e`，`declared_native_seed=112514`），其中 `arbiter.arbitration.stimulus_mode.random_bernoulli` 计数 64；新全量 `results/20261226T053220Z-3373ef7c` 功能覆盖保持 100.0%，7 个正式覆盖组全部达标，`unhit=0`，`missing_checkpoints=[]`，41 个 planned 矩阵单元均由本轮全量的 `ut_check` 实际比较。M-BUBBLE-CONTRACT 与 M-OBS-CONSUMER-CONTRACT 两个 gap 保持并归属 deferred 场景，未用覆盖或随机结果冒充关闭。

## 约束随机策略与种子接线

随机节点 `tests/test_random_bernoulli.py::test_random_bernoulli_legal_evaluations` 带 `@pytest.mark.random`，在真实 DUT 上连续执行 64 次合法独立 Bernoulli(p=0.5) 组合求值：in_0 每轮独立随机；in_1 在 valid && !ready 反压期间按 S-READY 合法历史保持请求与载荷不变直到后续求值接受；两路 19+19 个载荷字段全宽随机（valid=0 也驱动随机 don't-care 值以暴露泄漏）。fixture `ut_project/conftest.py:10-20` 读取 `toffee_ut_seed` 并以 `+verilator+seed+{seed}` 传入原生 DUT，测试 `ut_project/tests/test_random_bernoulli.py:126-127` 用同一选项构造 Python `Random`；定向运行 `results/20261226T052013Z-3689776e` 与全量 `results/20261226T053220Z-3373ef7c` 的 `cases.json` 均记录 `requested_seed=112514`、`declared_native_seed=112514`，该节点为 `roles=[random]`、真实原生 DUT。

逐场景随机策略（与 YAML `reviews.random.strategies` 一致）：

- `tested`（同一节点 `tests/test_random_bernoulli.py::test_random_bernoulli_legal_evaluations`）：S-PRIORITY、S-READY、S-IN0-PASS、S-IN1-PASS、S-ISOLATION、S-BUBBLE、S-COMB。相对定向用例新增 64 组全宽随机载荷组合与连续合法历史序列，覆盖四 valid 组合、in_0/in_1/bubble 三种选择类与 11 个 gated 字段；该节点实际比较 29 个 planned 矩阵单元全部 PASS。
- `not-applicable`：S-OBS（常量观察与端口清单/合同核对不增加随机空间，定向 `test_scenario_obs` 已覆盖观察，消费者合同仍为 open gap）及 2 个 deferred 场景 S-BUBBLE-CONTRACT、S-OBS-CONSUMER-CONTRACT（等待设计 owner/消费者合同确认，当前无可执行随机激励，M-BUBBLE-CONTRACT 与 M-OBS-CONSUMER-CONTRACT 保持 gap）。

随机未暴露 FAIL。固定种子 112514 的 64 次样本不保证覆盖全部载荷边界，全 1/交替/单比特边界及相同重复/四组合交替/固定 valid 载荷变化三类序列由定向节点覆盖；两个 open gap 保持。

## 逐场景断言与完成义务复核

| 场景 / CK | 节点 | 独立预期来源与比较位置 | 完成义务复核 |
|---|---|---|---|
| S-PRIORITY / CK-PRIORITY | `test_scenario_priority`、`test_basic_api_priority_in0`、`test_random_bernoulli_legal_evaluations` | 显式 00/01/10/11 真值表及输入快照模型；在组合稳定快照比较 `io_out_valid` 与 `io_out_bits_entrance`（M-PRIORITY-00/01/10/11） | 四种 valid 组合全比较；随机序列 64 次中四组合均出现并按对应 M-PRIORITY 单元比较 |
| S-READY / CK-READY | `test_scenario_ready`、`test_random_bernoulli_legal_evaluations` | 独立模型 `io_in_1_ready = ~io_in_0_valid` 与接受规则；比较 ready/out_valid/entrance/accepted（M-READY-IN0-LOW/HIGH/ACCEPT、M-READY-IN1-HANDSHAKE） | 4 组合 ready 全比较；`in_0_valid=1` 每笔均确认 out_valid=1/entrance=0x1；in_1 仅在 01 计一次接受，11 反压不计响应 |
| S-IN0-PASS / CK-IN0-PASS | `test_scenario_in0_pass`、`test_random_bernoulli_legal_evaluations` | 输入快照透传模型；v1=0/1 x 5 种载荷共 10 次评估逐字段比较 19 源字段与 `ssid=0`/`storeSetHit=0`；M-IN0-PASS-FIELDS/SYNTH-SSID/SYNTH-SET/BOUNDARY | 两种 in_1_valid、翻转与全1/交替/单比特边界均比较；同输入重复一致；in_1 状态变化不改变输出 |
| S-IN1-PASS / CK-IN1-PASS | `test_scenario_in1_pass`、`test_random_bernoulli_legal_evaluations` | 输入快照透传模型与常量表；5 种载荷及额外稳定性样本比较 19 源字段、`instrType=3'h1`、`exceptionVec_19=0`；M-IN1-PASS-FIELDS/INSTRTYPE/EXCV19/BOUNDARY | 5 种载荷含翻转/全1/交替/单比特均比较；A 的 don't-care 载荷翻转不改变输出；重复一致 |
| S-ISOLATION / CK-ISOLATION | `test_scenario_isolation`、`test_random_bernoulli_legal_evaluations` | 独立门控规则（选中源取值否则 0）与成对翻转不变性；5 个条件对 11 个 gated 字段逐字段比较（M-ISOL-GATED-*），3 对未选中源翻转比较 23 个输出（M-ISOL-FLIP-IN0SEL/IN1SEL/BUBBLE），并采样 flip 覆盖 | 11 个字段的 selected-zero/selected-nonzero/unselected-zero 三态条件均命中并比较；三种选中情形的翻转不变性断言完成 |
| S-BUBBLE / CK-BUBBLE | `test_scenario_bubble`、`test_random_bernoulli_legal_evaluations` | 生成 RTL 候选 bubble 常量表（依据 open）与载荷翻转不变性；比较 out_valid=0、ready=1、entrance=0x2、instrType=4/size=4/mask=FFFF 与其余 18 字段 0（M-BUBBLE-CTRL/ENTRANCE/CONST-NONZERO/CONST-ZERO） | 双无效下全 1/交替载荷完成全字段比较；常量结果仅作 open 表征，不关闭 M-BUBBLE-CONTRACT |
| S-COMB / CK-COMB | `test_scenario_comb`、`test_random_bernoulli_legal_evaluations` | 无状态组合模型；相同重复、四组合交替、固定 valid 载荷变化三类序列比较（M-COMB-REPEAT/ALTERNATE/PAYLOAD-CHANGE），并采样 stateless_sequence 覆盖 | 三类序列全部执行并比较；每次输出仅跟随当前输入快照，无历史残留；随机连续求值同样只与当前快照模型一致 |
| S-OBS / CK-OBS-FIELDS | `test_scenario_obs` | 端口清单对账与选中源观察；in_1 选中观察 instrType=0x1/exceptionVec_19=0，in_0 选中观察 ssid=0/storeSetHit=0（M-OBS-*），并断言四个输入端口缺失 | 四个字段在对应源选中时均完成观察与端口清单对账；消费者合同缺失，open 状态保留；随机策略为 not-applicable（常量观察与端口清单/合同核对不增加随机空间） |

## 覆盖计数来源与配对复核

- 实际激励：`arbiter.arbitration.stimulus_mode` 的 `random_bernoulli` 由新增随机节点的 64 次真实 `env.evaluate(..., stimulus_mode="random_bernoulli")` 计数，`directed` 由定向节点计数。
- DUT 实测：`valid_combo`、`entrance_value`、`out_valid`、`in1_ready`、`in1_handshake`、`in0_accept_state`、`isolation_gating`、`bubble_default`、`observation_fields` 均从同一稳定实拍输出采样。
- 独立预期与比较事件：`payload_passthrough` 的 21 字段 match mask 只在输入快照模型的 `expected_outputs` 与实拍字段相等时置位；`isolation_flip` 与 `comb_timing` 只在成对/序列比较成立时计命中。覆盖投影不回传给比较器。
- 断言与完成义务：所有用例在 `env.receive` 内先采样覆盖再比较；比较通过 `ut_check` 保留矩阵关联；每个节点以 `env.finish` 结清请求令牌；新增随机节点断言四种 valid 组合与 in0/in1/bubble 三种选择类均出现后才比较并收尾。

## 原生覆盖计数与逐点处置（line/branch/toggle）

依据当前有效全量 `results/20261226T053220Z-3373ef7c`（`full_selection=true`，种子 112514，原生构建 `1534c3803ad2191a7c6c2a8096a9f4f8841d2d5971edbb87a889f1ca18ddea3b`）的 `CoverageInfo` 与同轮 `coverage.dat` 核对：DUT RTL 没有未命中的行、分支或翻转行为，本轮不新增用例。

| 指标 | 原始计数 | 阈值 / 状态 | 零点与处置 |
|---|---|---|---|
| line | found=5，hit=3（60%） | 阈值 99%，有效 100%（排除 2 个 justified） | 零点仅 testbench 包装 `Arbiter3_StoreStageIO_top.sv` 第 149、150 行（Picker 生成的 DPI `$finish` 钩子），登记 `justified` 并保留原始计数 |
| branch | not_collected，found=0 | 阈值 null | 纯连续赋值 RTL 未生成分支点，无零点可处置 |
| toggle | found=1128，hit=1128（100%） | 阈值 90%，已达标 | 无零点；全部 toggle 点来自 DUT RTL `Arbiter3_StoreStageIO.sv` |

- 行覆盖的两个零点不在 DUT RTL：本 DUT `Arbiter3_StoreStageIO.sv` 共 138 行全为连续赋值，Verilator 未在该文件产生任何行/分支覆盖点；`Arbiter3_StoreStageIO_top.sv` 为 Picker 生成的 testbench 包装（见 `ut_project/results/build-20261226T043518Z-78d14ee8/build.json` 的 `package_files`），其 143-145 行 `initial` 块（`$dumpfile`/`$dumpvars`）已命中 15 次，148-151 行的 DPI finish 函数未被调用。该函数仅在外部 harness 显式调用导出的 DPI finish 时执行；正常 pytest 收尾走 xspcomm `DUT.Finish()`，不经过该函数，任何 DUT 输入组合也无法到达，属测试基础设施出本层责任。
- 覆盖证据与功能结论分开：功能覆盖仍为 7 个正式组 100%（`unhit=0`，15 个节点全部 PASS）；`derive` 模式下 M-BUBBLE-CONTRACT 与 M-OBS-CONSUMER-CONTRACT 仍为 open gap，覆盖达标不关闭它们，也不构成硬件通过。
- 全部 2 个已采集零点已在 YAML `reviews.line_coverage.uncovered` 中逐点登记为 `justified`；`CoverageInfo.review.state=complete`，`unreviewed_total=0`。

## 全局复核（verification_review_and_summary）

本阶段以当前有效全量 `results/20261226T053220Z-3373ef7c` 重新核对 `UTProject(action="audit", phase=...)`：`groups`（4 FG / 8 FC）、`checkpoints`（8 CK / 8 FC）、`refine`（10 场景：8 active + 2 deferred / 43 矩阵单元：41 planned、2 gap）、`random`（10 策略：7 个 tested 场景共用 1 个节点、3 个 not-applicable 场景）均返回 ok；`triage`/`comprehensive` 返回 `failures=0`、`issues=0`、`checkpoints_for_review=[]`、`targeted_conflicts=[]`、`missing_scenarios=[]`，整体 `verification_status=INCOMPLETE`。当前全量 15 个节点全部 PASS（功能候选 10 个、设施自检 5 个；0 FAIL、0 ERROR、0 XPASS、0 uncertain）；41 个 planned 矩阵单元均由非自检节点的 `ut_check` 实际比较覆盖，未发现漏比较；M-BUBBLE-CONTRACT 与 M-OBS-CONSUMER-CONTRACT 两个 gap 保持未关闭，不以覆盖达标或随机 PASS 冒充关闭，也不构成硬件通过。

- **FG / FC / CK 对账**：4 个行为组（FG-ARBITRATION、FG-PAYLOAD、FG-BUBBLE、FG-TIMING）覆盖 8 条 FC 且每条 FC 仅归一组；8 条 FC 均有一一对应 CK；8 个 active 场景均至少有 `tests/test_scenario_templates.py` 的真实 DUT 用例，随机节点 `tests/test_random_bernoulli.py::test_random_bernoulli_legal_evaluations` 关联 7 个场景并实际比较 29 个矩阵单元，S-OBS 由 `test_scenario_obs` 定向覆盖；2 个 deferred 场景 S-BUBBLE-CONTRACT、S-OBS-CONSUMER-CONTRACT 各有 1 个 gap 单元和理由，不参与执行。
- **实际比较与 selftest 负对照**：非自检节点中 M-IN0-PASS-FIELDS 的 2 次 PASS 来自 `test_scenario_in0_pass` 与随机节点；`tests/test_env_selftest.py::test_env_known_correct_and_single_field_wrong` 与 `test_env_width_controlled_snapshots` 记录的同名 FAIL 是故意注入单字段与高位宽度错误并捕获 `ScoreboardMismatch` 的负对照，节点带 `selftest=true` 且 call passed，不归入 DUT 结果，也不构成失败 CASE。
- **覆盖复核**：当前全量 `functional-coverage.json` 的 `coverage=100.0`、`covered=true`，7 个正式覆盖组（arbitration、payload_passthrough、isolation_gating、bubble_default、observation_fields、isolation_flip、comb_timing）均为 100%；`CoverageInfo` 复核 line found=5/hit=3（2 个 wrapper 行 justified，有效 100%）、branch not_collected（found=0）、toggle 1128/1128=100%，`review.state=complete`、`unreviewed_total=0`，与 `reviews.line_coverage.uncovered` 一致。
- **静态候选对账**：`docs/reviews/Arbiter3_StoreStageIO-static-review.md` 的 8 个候选在当前全量下维持 5 个 `unconfirmed`（S-OBS-IN1-EXCV19、S-OBS-IN1-INSTRTYPE、S-OBS-IN0-SSID-SET、S-GATE-IN1-FIELDS、S-BUBBLE-CONST）与 3 个 `out-of-domain`（S-PREFETCH-ELIM、S-UNALIGN-NO-READY、S-ARB-PRIORITY-ORDER），无 `ruled-out` 或 `rtl` 确认；其动态证据引用已从旧全量 `results/20261226T051134Z-bbc6e10e` 经 `results/20261226T052023Z-c4e55e9a` 更新为本轮当前全量并保留历史说明，RTL（SHA-256 `5c65300c...`）与原生构建 `1534c380...` 未变。
- **逐例问题与冲突**：当前全量无 FAIL/ERROR/XPASS 节点，`docs/bugs/open/` 无需建立失败 CASE；`checkpoints_for_review=[]` 表示没有同场景失败需要回查 CK 判定。两个 gap 属于未确认依据而非实测失败，保留两侧证据，不删项、不降低目标、不改写生成统计。

## 仍未验证与残余

- 本任务资料模式为 derive，`UTProject(action="inspect")` 仍返回 `documents={}`：6 条 inferred 与 2 条 open 要求没有独立已确认来源，交付 A 仍不成立，本轮 PASS 仅是候选判据下的实测结果。
- M-BUBBLE-CONTRACT 与 M-OBS-CONSUMER-CONTRACT 保持 gap，需要设计 owner/消费者合同确认后才能关闭。
- 随机节点固定种子 112514 的 64 次样本不保证覆盖全部载荷边界；全 1/交替/单比特边界与三类无状态序列由定向节点覆盖，本轮随机未暴露 FAIL。
- 原生 line/branch/toggle 覆盖已在本阶段复核（见上节：0 个必验缺口，2 个 testbench 包装零点 justified，branch 未采集）；OBS-NO-OUT-READY 与 OBS-PREFETCH-ELIM 属上层/父块范围，本层未证明。

```yaml
kind: stage_evidence
dut: Arbiter3_StoreStageIO
reviews:
  review:
    run: results/20261226T053220Z-3373ef7c
    source: ut_project/docs/spec/verification/Arbiter3_StoreStageIO.md
    observation: 当前全量 results/20261226T053220Z-3373ef7c 的 15 个节点全部 PASS（功能候选 10、selftest 5；0 FAIL/ERROR/XPASS/uncertain），41 个 planned 矩阵单元均由非自检 ut_check 实际比较，2 个 gap（M-BUBBLE-CONTRACT、M-OBS-CONSUMER-CONTRACT）保持未关闭；UTProject audit 的 groups/checkpoints/refine/random 均 ok（4 FG、8 FC、8 CK、10 场景（8 active + 2 deferred）、43 单元、10 随机策略（7 tested + 3 not-applicable）），triage/comprehensive 报告 failures=0、issues=0、checkpoints_for_review=[]、verification_status=INCOMPLETE；功能覆盖 7 组 100%，原生 line 有效 100%（2 个 wrapper justified）、branch not_collected、toggle 100%，review.state=complete 且 unreviewed_total=0；静态 8 候选维持 5 unconfirmed + 3 out-of-domain 并已更新到当前全量；两个 selftest 负对照的 M-IN0-PASS-FIELDS FAIL 为故意注错，未影响 DUT 结果。
    next_action: 保留 derive 模式下 6 inferred + 2 open 依据与两个 open gap，不宣称硬件通过；待提供独立设计/消费者合同并重启任务后重新 inspect 并关闭确认缺口；若 RTL、构建、测试或覆盖定义变化，按影响复验并发布新全量。
  refine_tests:
    run: results/20261226T053220Z-3373ef7c
    source: ut_project/docs/spec/verification/Arbiter3_StoreStageIO.md
    observation: 当前全量 15 PASS（0 FAIL、0 uncertain）且功能覆盖 100%（7 组，unhit=0，missing_checkpoints=[]）；随机节点 test_random_bernoulli_legal_evaluations
      已按合法反压历史补强并带 S-COMB 标记，以 64 次合法独立 Bernoulli 求值命中 arbiter.arbitration.stimulus_mode.random_bernoulli，并用输入快照独立模型在 29 个 planned
      矩阵单元比较控制/反压/21 字段透传/11 gated 字段/bubble 常量；8 个 active 场景的断言、合法输入、同快照比较与 finish 完成义务均已逐项复核；M-BUBBLE-CONTRACT 与 M-OBS-CONSUMER-CONTRACT
      仍为 open gap。
    next_action: 保留 infer/open 依据与两个 gap；后续原生覆盖阶段按 CoverageInfo 审阅实际零点；补齐独立设计/消费者合同后重启核对以关闭确认缺口。
  random:
    source: ut_project/docs/spec/verification/Arbiter3_StoreStageIO.md#4-大空间与抽样说明
    observation: 当前有效全量 results/20261226T053220Z-3373ef7c（full_selection=true，种子 112514，原生构建 1534c3803ad2191a7c6c2a8096a9f4f8841d2d5971edbb87a889f1ca18ddea3b，15
      PASS、0 FAIL，功能覆盖 7 组 100%）包含唯一随机节点 tests/test_random_bernoulli.py::test_random_bernoulli_legal_evaluations（@pytest.mark.random，真实
      DUT）。该节点连续执行 64 次合法独立 Bernoulli(p=0.5) 组合求值：in_0 每轮独立随机；in_1 在 valid && !ready 反压期间按规格保持请求与载荷不变直到后续求值接受；两路载荷全宽随机且 valid=0
      也驱动随机 don't-care 值以暴露泄漏。fixture ut_project/conftest.py:10-20 将 toffee_ut_seed 作为 +verilator+seed+112514 传入原生 DUT，测试用同一种子构造
      Python Random；定向复跑 results/20261226T052013Z-3689776e 与全量 cases.json 均记录 requested_seed=112514、declared_native_seed=112514。该节点实际比较
      29 个 planned 矩阵单元全部 PASS，functional coverage 的 stimulus_mode.random_bernoulli 计数为 64。相对定向用例新增 64 组全宽随机载荷组合与连续合法历史序列（含
      in_1 反压保持），用于 S-PRIORITY、S-READY、S-IN0-PASS、S-IN1-PASS、S-ISOLATION、S-BUBBLE、S-COMB；S-OBS 的缺端口常量观察与端口清单/消费者合同核对不随随机载荷增加可区分输入、历史或组合空间，登记为
      not-applicable。未到达范围：固定种子不保证覆盖全部载荷边界（全 1/交替/单比特边界由定向节点覆盖）；M-BUBBLE-CONTRACT 与 M-OBS-CONSUMER-CONTRACT 仍为 open gap；本轮随机未暴露
      FAIL。
    next_action: 保留种子 112514 的定向与全量回执；后续若变更随机策略、种子、场景或输入，重新定向执行随机节点并更新本条策略与回执；补齐独立设计/消费者合同后关闭两个 gap。
    strategies:
    - scenario: S-PRIORITY
      status: tested
      nodeid: tests/test_random_bernoulli.py::test_random_bernoulli_legal_evaluations
    - scenario: S-READY
      status: tested
      nodeid: tests/test_random_bernoulli.py::test_random_bernoulli_legal_evaluations
    - scenario: S-IN0-PASS
      status: tested
      nodeid: tests/test_random_bernoulli.py::test_random_bernoulli_legal_evaluations
    - scenario: S-IN1-PASS
      status: tested
      nodeid: tests/test_random_bernoulli.py::test_random_bernoulli_legal_evaluations
    - scenario: S-ISOLATION
      status: tested
      nodeid: tests/test_random_bernoulli.py::test_random_bernoulli_legal_evaluations
    - scenario: S-BUBBLE
      status: tested
      nodeid: tests/test_random_bernoulli.py::test_random_bernoulli_legal_evaluations
    - scenario: S-COMB
      status: tested
      nodeid: tests/test_random_bernoulli.py::test_random_bernoulli_legal_evaluations
    - scenario: S-OBS
      status: not-applicable
      reason: S-OBS 的四个缺失输入端口字段（in_1 的 instrType/exceptionVec_19、in_0 的 ssid/storeSetHit）在选中对应源时为常量观察，且义务包含端口清单对账与独立消费者合同确认；随机载荷不增加可区分输入、历史或组合空间，定向
        test_scenario_obs 已覆盖观察，消费者合同仍为 open gap。
    - scenario: S-BUBBLE-CONTRACT
      status: not-applicable
      reason: 该场景为 deferred，等待设计 owner 确认 bubble 载荷是否属架构合同承诺；当前没有可执行随机激励，M-BUBBLE-CONTRACT 保持 gap，合同确认并重启核对后关闭。
    - scenario: S-OBS-CONSUMER-CONTRACT
      status: not-applicable
      reason: 该场景为 deferred，等待独立消费者/父块接口合同确认；当前仅保留 S-OBS 定向常量观察与端口清单对账，随机载荷不增加可区分输入或组合空间，合同确认后关闭 gap。
  line_coverage:
    run: results/20261226T053220Z-3373ef7c
    source: ut_project/docs/spec/design/Arbiter3_StoreStageIO.md
    observation: 当前全量 results/20261226T053220Z-3373ef7c（full_selection=true，原生构建 1534c3803ad2191a7c6c2a8096a9f4f8841d2d5971edbb87a889f1ca18ddea3b）的
      native 计数：line 5 个物理行中 3 命中、2 零命中（仅 Arbiter3_StoreStageIO_top.sv 第 149-150 行，Picker 生成的 DPI $finish 钩子）；branch 未采集（纯连续赋值
      RTL 未生成分支点，found=0，阈值 null）；toggle 1128/1128=100%（全部来自 DUT RTL Arbiter3_StoreStageIO.sv，无零点）。DUT RTL Arbiter3_StoreStageIO.sv
      本身无显式行覆盖点（全 138 行为连续赋值），0 个未命中 DUT 行；功能覆盖 7 组 100%（15 PASS）。
    next_action: 保留两处 wrapper 行零点的 justified 处置与原始计数；无需补测 DUT 行为。若后续更换构建配方或 Picker 模板，重新核对 top.sv 行号并复核该处置；独立设计/消费者合同仍缺失（derive
      模式另一阶段记录 M-BUBBLE-CONTRACT 与 M-OBS-CONSUMER-CONTRACT），不因覆盖达标而关闭。
    uncovered:
    - metric: line
      build: 1534c3803ad2191a7c6c2a8096a9f4f8841d2d5971edbb87a889f1ca18ddea3b
      source: /home/piyan/XS/workspace_new/task-16@Arbiter3_StoreStageIO@toffee-ut@ut@Arbiter3_StoreStageIO_continue/ut_project/dut/Arbiter3_StoreStageIO/Arbiter3_StoreStageIO_top.sv
      line: 149
      status: justified
      reason: 第149-150行属于 Picker 生成的测试包装顶层 Arbiter3_StoreStageIO_top.sv 的 DPI 函数 finish_CEIBYbBTx7x（148-151行：export DPI-C /
        function void / $finish / endfunction），用于外部 harness 请求终止仿真；不是 DUT RTL Arbiter3_StoreStageIO.sv 的行为语句（该 DUT 全 138 行为连续赋值，无行覆盖点）。正常
        pytest 收尾由 xspcomm DUT.Finish() 完成，不调用该 DPI 函数；任何 DUT 输入组合都无法到达该行，属测试基础设施出本层责任，保留原始计数 0。
    - metric: line
      build: 1534c3803ad2191a7c6c2a8096a9f4f8841d2d5971edbb87a889f1ca18ddea3b
      source: /home/piyan/XS/workspace_new/task-16@Arbiter3_StoreStageIO@toffee-ut@ut@Arbiter3_StoreStageIO_continue/ut_project/dut/Arbiter3_StoreStageIO/Arbiter3_StoreStageIO_top.sv
      line: 150
      status: justified
      reason: 第149-150行属于 Picker 生成的测试包装顶层 Arbiter3_StoreStageIO_top.sv 的 DPI 函数 finish_CEIBYbBTx7x（148-151行：export DPI-C /
        function void / $finish / endfunction），用于外部 harness 请求终止仿真；不是 DUT RTL Arbiter3_StoreStageIO.sv 的行为语句（该 DUT 全 138 行为连续赋值，无行覆盖点）。正常
        pytest 收尾由 xspcomm DUT.Finish() 完成，不调用该 DPI 函数；任何 DUT 输入组合都无法到达该行，属测试基础设施出本层责任，保留原始计数 0。
```
