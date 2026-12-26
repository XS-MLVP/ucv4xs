
# AgeDetector_36 分阶段复核证据

## 当前全量与功能覆盖

当前签名全量为 `results/20261225T145209Z-a2bca074`（full_selection=true，seed=289297，完整选择 34 个用例：15 个 api + 10 个 random 功能节点与 9 个 selftest 节点，结果 34 PASS / 0 FAIL / 0 ERROR / 0 UNCERTAIN）。功能覆盖报告为 `results/20261225T145209Z-a2bca074/functional-coverage.json` 与 `coverage.html`：9 个正式功能组（reset 1139、order 2213、ready 2213、remove 2213、overlap 2213、reuse 1139、timing 2213、hold 1139、pool12 2213 samples）均达到 goal=100%，总功能覆盖 100%（covered=true）；未使用非法 ready、stale-ready post-edge 或辅助自检组 `G-AUX-SELFCHECK` 作为功能覆盖信用。前一签名全量 `results/20261225T144749Z-31bc25d1` 与 refine 阶段全量 `results/20261225T143341Z-a38b40a0`（24 用例，seed=17）仅作对比与历史引用，不替代当前全量。

refine_tests 阶段此前的签名全量 `results/20261225T142529Z-4425a337` 的功能覆盖为 84.79%，暴露 remove（56.67%）、overlap（68.33%）、timing（75%）、reset（85%）、order（90.625%）、reuse（91.67%）、ready（95.83%）未达 100%。本阶段按设计规格 requirements/checkpoints 与验证规格 12 个 active 场景反查测试节点、合法输入域、观察/比较位置及禁止副作用，定位并修正如下采样缺陷与合法刺激缺口，随后发布新全量；当前签名全量功能覆盖已重查为 100%（见上文与综合复核）。

## 采样缺陷与覆盖修订

1. 删除拍 post-edge 归属缺少上一拍 pre 状态：`checker.py` 原 `_prev` 只保存上一拍 post 状态，导致 `coverage.py` 无法识别上一拍被删 ID 与删除前最老项。现新增 `prev_pre_alive/prev_pre_order` 传递上一拍 pre 状态，remove/timing 的 post-edge 后继、剩余顺序、全部删除归零、删除最老后继及 deleted-absent 归因恢复正确。
2. 复用/重建/同 ID 删除优先后独立重建的选中发生在后续合法拍：合法 `io_ready` 必须是 pre 存活子集，不能包含当拍新入队 ID，原采样只在入队当拍查找选中项因而结构不可达。现改为跨拍 pending 跟踪（`_pending_reused`、`_pending_suppressed`），在实际选中该 ID 的合法比较拍记录 `reuse_result.reused_selected_as_oldest_eligible`、`removed_absent.removed_rebuild_selected`、`overlap_result.same_next_independent_enq_selected`；复位时清理跨 epoch 跟踪集合。
3. 原 `reset_context.other`、`reset_result_domain.other`、`ready_cross.other` 是仅由非法/错误输出触发的 catch-all，在合法且已比较拍上结构不可达。按独立合法行为修订为 `post_reset_state_change_activity`（复位后含 enq/deq 状态更新的合法拍）与 `subset_excluding_oldest_next`（ready 多项子集排除全局最老时选择次老项）。bin 数量与 100% goal 保持不变，未删除 bin、未降低目标、未缩小交叉，验收范围未缩小。

## 合法刺激补齐与逐场景复核

均补在既有 active 场景用例中（未新增场景、未新增占位测试；15 个 api nodeid 保持不变）：

- S-RESET-INIT / S-RESET-ACTIVE：初始复位、活动复位（旧池非空）、释放后空 ready 全 0、反向重建顺序与非空 ready 选择均经独立模型比较；复位取消旧生命周期仅计 `cancelled_lifecycles`，不以复位期输出 0 单独结清旧项；断言与完成义务满足 C-RESET。
- S-ORDER-SINGLE / S-ORDER-MULTI：单路与多路/稀疏/ID 逆序同拍 enq 均与独立到达序列比较；补充在已有存活项且 ready 指向存活旧项时执行多端口、稀疏端口、ID 逆序 enq 的合法 pre/post 比较，命中 order_cross 全部选择交叉；不按 ID 数值排序。
- S-READY-DOMAINS：空/单/全/屏蔽全局最老/多项改 ready 与恢复重复查询均逐位比较；补充四项池中 ready 为排除全局最老且非 all-minus-oldest 的多项子集，命中 `subset_excluding_oldest_next`，年龄顺序保持不变。
- S-REMOVE-SINGLE-MULTI：单删最老/非最老、同拍多项部分删除、全部删除、非存活 ID 幂等删除、删除后合法后继与重建选中均逐位比较；删除拍 pre-edge 用旧状态，stale-ready post-edge 不比较；被删项生命周期由后续不含该 ID 的合法选择或重建选中结清，不以 deq 位置位判完成。
- S-OVERLAP-DIFF / S-OVERLAP-SAME：同拍不同 ID 删旧+入新与同 ID 删除优先均在 pre-edge 与合法 post-edge 比较；补充 ready 排除被删 ID 的合法 post-edge 拍，确认新入队项较年轻、同 ID 当拍 enq 不建立生命周期、下一独立拍重建后实际选中；stale-ready post-edge 保持不比较。
- S-REUSE-ROUNDS：删除旧最老后独立重新 enq 同一 ID 成为最年轻项，多轮复用与 12 槽乱序循环均逐位比较；旧生命周期先由删除后选择结清，复用后实际选中被记录并比较，不继承旧年龄。
- S-TIMING-PRE-POST：删除拍 pre-edge 选旧寄存年龄最老项，上升沿后合法 ready 选剩余最老后继；采样修正后 post 后继与 pre/post 交叉实际命中；stale-ready post-edge 不比较、不伪造过滤结果。
- S-HOLD-IDLE-READY：无 enq/deq 空闲保持、仅改 ready 与恢复后重复查询逐位一致，年龄顺序不变。
- S-POOL-RTL12：实际 12 槽位 0..11 全部被实际选中并比较，0/11 两端区分，反序满池与删除复用后选择符合到达顺序；仅覆盖 12-entry RTL 可观察域，不宣称 40-entry 合同。

断言与完成义务复核结果：所有 api 测试仅通过 env 事务 API 驱动合法 held-level BeatRequest，不直接写物理引脚；checker 在 DriveStable/RisingEdge 采样公开 `io_out[11:0]` 并与独立有序 ID 列表模型逐位比较，不读取内部 `age_*`；`_finish` 核对 failures/scoreboard_failed/failed_beats/rejected_requests/outstanding/conservation_ok 及 pre/post compared 守恒；无 assert False 或 pass/return None 占位；无真实 FAIL，无需创建 bug 报告。

## 仍未验证项

- AGE-POOL 的 40-entry 合同（design__age.md 第 3/34 行）与实际 12-entry/3-enq RTL（12-bit 端口、66 上三角 + 12 对角 = 78 寄存器）冲突保持 open；S-POOL-40 仍为 deferred/gap，当前端口无法合法驱动槽位 12..39，未计 checked 或 PASS，待设计/接口负责人确认目标规模与对应 RTL。
- derive/document-free 模式下所有候选要求保持 inferred（AGE-POOL open），未取得启动时独立确认文档，不冒充 confirmed oracle。
- 内部 age_* 年龄矩阵（OBS-AGE）、未导出的 valid/occupancy（OBS-LIVE）、Scala apply helper 的 one-hot 断言（OBS-ASSERT）及三个 bank 实例组合行为不在本 DUT 可观察范围，保持未证明。
- 非法 ready 与删除后 ready 未撤回的 stale-ready post-edge 保持 out-of-domain，不比较、不采样、不计 PASS。

## 约束随机复核（generate_random_test_cases）

按验证规格 15 个已声明场景逐一评估随机是否增加合法输入、历史或组合空间，10 个 active 场景适用随机并通过真实原生 DUT 定向执行，5 个场景判定 not-applicable（复位初始化单值输入、空闲拍无状态更新、40-entry deferred/open 冲突、非法 ready 与 stale-ready post-edge 合法域外）。

- 适用场景与节点：`tests/test_random_scenarios.py` 中 10 个 `@pytest.mark.random` 节点分别对应 S-RESET-ACTIVE、S-ORDER-SINGLE、S-ORDER-MULTI、S-READY-DOMAINS、S-REMOVE-SINGLE-MULTI、S-OVERLAP-DIFF、S-OVERLAP-SAME、S-REUSE-ROUNDS、S-TIMING-PRE-POST、S-POOL-RTL12；均只经 `env` 事务 API 驱动合法 held-level `BeatRequest`，由 checker 独立有序 ID 列表模型比较 `io_out[11:0]`，并用本地独立到达顺序公式逐拍断言 pre/post 相位、完成义务与守恒。
- 定向执行：`RunToffee(targets=[10 个精确 nodeid], seed=289297)` 生成 `results/20261225T144334Z-f9d6439e`（full_selection=false，seed=289297），结果 10 PASS / 0 FAIL / 0 ERROR / 0 UNCERTAIN；各节点 cases.json 的 `roles=["random"]`、`native_duts=["DUTAgeDetector_36"]`、`declared_native_seed=289297` 与 receipt seed 一致，无 `waveform_errors`。
- 种子接线核对：根 `conftest.py` 的 `_requested_seed` 读取 `--toffee-ut-seed`，写入 user_property `toffee_ut_seed` 并以 `+verilator+seed+<seed>` 构造 `DUTAgeDetector_36`；随机测试用同一 `--toffee-ut-seed` 播种 `random.Random`，使激励可复现且与原生 seed 声明一致。
- 合法性边界：随机生成器始终以当前存活集校验 enq/ready；删除拍后若 ready 仍含已删 ID 则 post-edge 保持不比较（S-TIMING-PRE-POST 仅在下一拍恢复合法 ready 后继续比较）；不生成非存活 ready，不驱动 12-bit 端口之外的槽位。
- 残余：随机未替代缺失的独立 expected 或关键定向组合；未暴露真实 FAIL，未新增问题报告；AGE-POOL 40-entry 冲突保持 open，全部候选要求保持 inferred，S-POOL-40 deferred/gap 与两个 out-of-domain 场景保持未计通过。

## 原生覆盖复盘（line_coverage_analysis_and_improvement）

当前签名全量 `results/20261225T145209Z-a2bca074`（full_selection=true，seed=289297，完整选择 34 PASS / 0 FAIL / 0 ERROR / 0 UNCERTAIN）为综合复核重新获取的当前全量；前一份全量 `results/20261225T144749Z-31bc25d1` 与更早 `results/20261225T143341Z-a38b40a0` 仅作对比。全量包含 `tests/test_random_scenarios.py` 的 10 个随机节点，其随机 seed=289297 与 receipt 一致。

原生计数（`CoverageInfo` 查询当前全量）：line 844 found / 764 hit / 80 zero（90.52%），branch 4 found / 3 hit / 1 zero（75%），toggle 236 found / 236 hit / 0 zero（100%）；配置阈值 line 99 / branch 99 / toggle 90。全部 81 个零点已逐点核对并在 `reviews.line_coverage.uncovered` 记录为 justified（build `19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b`）：

- `AgeDetector_36.sv:1011-1088`（78 个 line）与 `AgeDetector_36.sv:1010`（1 个 branch）：`ENABLE_INITIAL_REG_` 时间 0 `initial` 块中 `if (reset)` 的 age_* 清零赋值与 true 分支。该 initial 块在 Verilator 模型构造时以默认 `reset=0` 执行一次，公共接口在构造完成后才能写 reset（`conftest.py:24-31`），当前构建/测试台不可达。功能异步复位 `always @(posedge clock or posedge reset)` 块（`:156-236`）已全部命中，并由 S-RESET-INIT / S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
- `AgeDetector_36_top.sv:37-38`（2 个 line）：picker 生成顶层 wrapper 中 `export "DPI-C"` 的 `finish_PfBDHOLo6Ex` / `$finish` 辅助函数（`:36-39`）；当前 fixture 通过 `dut.Finish()` 结束模型且未调用该 DPI 钩子，且该函数不属于 AgeDetector_36 DUT 功能行为。

处置后有效覆盖率 line 764/764=100%、branch 3/3=100%、toggle 236/236=100%，达到配置阈值；无新增必验缺口需要补例。本结论只针对当前构建/源文件的覆盖审阅，不改变 AGE-POOL 40-entry 冲突 open、全部候选要求 inferred 依据、S-POOL-40 deferred/gap 与 out-of-domain 残余，也不宣称整体硬件验收通过。

## 综合复核（verification_review_and_summary）

对当前工件依次调用 `UTProject(action="audit", phase="groups")`、`checkpoints`、`refine`、`random`（以及 `line_coverage`、`review`），按全量范围对账需求、场景矩阵、实际比较、静态候选、功能覆盖目标和已启用的原生覆盖审阅。

- 当前签名全量：`results/20261225T145209Z-a2bca074`（full_selection=true，requested/declared seed=289297，receipt signature `85dc4001e08223b16279dfb243b742016e2942df0a3af3c7f2115e9d8196a77b`）。实际来源：`ut_project/results/20261225T145209Z-a2bca074/receipt.json`、`cases.json`、`manifest.json`、`functional-coverage.json`、`ut_project/docs/spec/design/AgeDetector_36.md`、`ut_project/docs/spec/verification/AgeDetector_36.md`、`ut_project/docs/reviews/AgeDetector_36-static-review.md` 与 `CoverageInfo` 当前计数。
- 用例与行为对账：34 PASS / 0 FAIL / 0 ERROR / 0 UNCERTAIN（25 个功能节点：15 个 `tests/test_basic_api.py` api 节点 + 10 个 `tests/test_random_scenarios.py` random 节点；9 个 selftest：7 个 `tests/test_env_selftest.py` + 2 个 `tests/test_scenario_traceability.py`）。验证规格 15 个已声明场景中，12 个 active 场景均由上述功能节点实际执行并与独立有序 ID 列表模型逐位比较 `io_out[11:0]`；`S-POOL-40` 保持 deferred/gap，`S-ILLEGAL-READY` 与 `S-STALE-READY-POSTEDGE` 保持 out-of-domain。设计规格 9 个 requirements/behavior_groups 与 9 个 checkpoints 均在 `groups`/`checkpoints` 审计中结构通过。无失败节点，无新增 bug 报告。
- 实际比较与完成义务：所有功能节点仅通过 `ut_project/env/__init__.py` 的合法事务 API 驱动合法 held-level `BeatRequest`，monitor 在 DriveStable 与 RisingEdge 采样公开 `io_out[11:0]`，checker 用独立有序 ID 列表模型逐位比较（不读取内部 `age_*`），`_finish` 核对 outstanding、failures、scoreboard_failed、failed_beats、rejected_requests 与守恒；无 assert False/pass/return None 占位，无域外输入用于覆盖或 PASS。
- 功能覆盖：当前全量 `functional-coverage.json` 总覆盖率 100%，`covered: true`；9 个正式功能组 `agedetector36_reset/order/ready/remove/overlap/reuse/timing/hold/pool12` 均 goal=100%、goal_met=true（samples 1139/2213/2213/2213/2213/1139/2213/1139/2213）；辅助自检组隔离且未计入正式覆盖。
- 原生覆盖：`CoverageInfo` 当前全量 line 844 found / 764 hit / 80 zero（90.52%）、branch 4 found / 3 hit / 1 zero（75%）、toggle 236 found / 236 hit / 0 zero（100%）；81 个零点与上一轮相同（AgeDetector_36.sv:1011-1088 的 78 line 与 :1010 的 1 branch；AgeDetector_36_top.sv:37-38 的 2 line），均以独立结构/配置依据记为 justified（build `19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b`），处置后有效覆盖率 line 764/764=100%、branch 3/3=100%、toggle 236/236=100%，达到配置阈值 99/99/90。`reviews.line_coverage.run` 已更新为当前 run，`UTProject(action="audit", phase="line_coverage")` 通过。
- 静态候选：`S-POOL-1`（12-entry RTL vs 40-entry 合同）与 `S-RESET-OUT-1`（reset=1 且 io_ready!=0）保持 out-of-domain，无 rtl 根因、无 waveform 证据；当前全量中合法域相关用例 `test_pool_12_slots_reverse_fill_and_endpoints`、`test_reset_init_rebuild_order`、`test_active_reset_clears_and_rebuilds_reverse_order` 均为 PASS，只证明 12 槽合法域与合法 reset=1/ready=0 重建，不扩成 40-entry 或 reset 期非零 ready 结论。
- 随机策略：当前全量 cases.json 中 10 个 random 节点全部 PASS，`roles=["random"]`、`native_duts=["DUTAgeDetector_36"]`、`declared_native_seed=289297`，与 receipt seed=289297 一致；`UTProject(action="audit", phase="random")` 通过；5 个 not-applicable 场景的依据保留在 `reviews.random.strategies`。
- 未确认依据、观察限制与必验残余：derive/document-free 下所有候选要求仍为 inferred（AGE-POOL 为 open）；40-entry 合同与 12-entry/3-enq RTL（12-bit 端口、66 上三角 + 12 对角 = 78 寄存器）冲突保持 open，`S-POOL-40` deferred/gap 未计 checked 或 PASS；OBS-LIVE（无公开 valid/occupancy）、OBS-AGE（内部年龄位不作 oracle）、OBS-ASSERT（导出 RTL 无 one-hot 断言）、OBS-WIDTH（参数冲突）与三个 bank 实例组合行为保持未证明；非法 ready 与 stale-ready post-edge 保持 out-of-domain。登记残余不等于硬件验收。
- 设施与波形限制（持续披露）：当前全量 `cases.json` 的 25 个功能节点均记录 `waveform_errors: ["Native DUT produced no waveform; check trace build and registration before simulation"]`，receipt `waveforms: {}`（此前定向随机 run `results/20261225T144334Z-f9d6439e` 的 cases 中 `waveforms` 为空且 `waveform_errors` 为空）。当前无真实 FAIL 节点，故无需 `WaveInfo` 根因分析；但该波形采集限制是验证设施自检项，保持披露，若后续需要波形证据须先检查 trace 构建/注册并重跑受影响节点；不得以日志代替采样沿。
- 下一动作与残余责任：设计/接口负责人确认目标规模（12-entry RTL 或 40-entry 参数化）与对应 RTL；负责人提供启动时独立确认文档以升级 inferred 依据；提供 reset 期间任意 ready 的消费者合同后再判定 OBS-RESETOUT；验证侧若修订测试/种子/构建则按影响范围重跑全量并重新审阅受影响零点；设施维护者检查 native trace build/registration 以解释/消除 waveform_errors。整体结论保持 INCOMPLETE（交付证据可如实披露，不等于硬件 PASS）。

## 阶段复核记录

```yaml
kind: stage_evidence
dut: AgeDetector_36
reviews:
  refine_tests:
    run: results/20261225T145209Z-a2bca074
    source: ut_project/docs/spec/verification/AgeDetector_36.md#功能点反查与覆盖采样修订refine_tests-阶段
    observation: 已对照设计规格 9 个 requirements/checkpoints 与验证规格 12 个 active 场景反查合法输入、观察/比较位置和禁止副作用；修正 remove/timing post-edge 与复用/重建选中的采样缺陷，补齐 order/ready/remove/overlap 缺失合法刺激，并将 3 个非法输出 catch-all bin 按合法行为修订（bin 数/100% goal 不变）；当前签名全量 34 PASS（25 功能 + 9 selftest），9 个功能组功能覆盖均 100%；断言与完成义务复核通过；S-POOL-40/40-entry 冲突与 inferred/open 依据保持未证明。
    next_action: 保留 AGE-POOL open 与 inferred 依据，待负责人确认参数规模并确认独立来源后再升级；进入原生覆盖阶段时按当前全量复核原生零点。
  review:
    run: results/20261225T145209Z-a2bca074
    source: ut_project/docs/reviews/AgeDetector_36-static-review.md#动态复核与后续实验
    observation: 已逐项复核 S-POOL-1 与 S-RESET-OUT-1 的合法可达性、独立依据与当前签名全量证据：S-POOL-1 因 RTL 仅 12-bit 端口不能合法驱动索引 12..39 判为 out-of-domain（承接设计/接口负责人确认
      40-entry 合同，AGE-POOL open、S-POOL-40 deferred，现有 tests/test_basic_api.py::test_pool_12_slots_reverse_fill_and_endpoints
      PASS 仅证 12 槽 0..11）；S-RESET-OUT-1 因 reset=1 且 io_ready!=0 超出合法输入域判为 out-of-domain（OBS-RESETOUT 保持域外，现有 test_reset_init_rebuild_order
      与 test_active_reset_clears_and_rebuilds_reverse_order PASS 仅证合法 ready=0 复位与重建）。当前签名全量 results/20261225T145209Z-a2bca074 为 34 PASS/0 FAIL/0 ERROR/0 UNCERTAIN，无失败节点；同时复核 9 个正式功能组 100% 与 81 个原生零点 justified 处置；不新增动态仿真、不声称 rtl 根因或波形证据；当前全量 25 个功能节点的 waveform_errors 已作为设施自检限制持续披露。
    next_action: 保留 AGE-POOL open 与 inferred 依据；待设计/接口负责人确认 12-entry 目标或提供 40-entry 参数化 RTL、以及负责人提供 reset 期间任意 ready 的消费者合同后再定义定向实验；如后续合法运行出现真实
      FAIL 则按 guide_doc/ut_waveform.md 用 WaveInfo 归因。
  random:
    source: ut_project/docs/spec/verification/AgeDetector_36.md#未分类项抽样策略与残余
    observation: 按验证规格逐场景评估随机是否增加合法输入、历史或组合空间：10 个 active 场景适用（S-RESET-ACTIVE、S-ORDER-SINGLE、S-ORDER-MULTI、S-READY-DOMAINS、S-REMOVE-SINGLE-MULTI、S-OVERLAP-DIFF、S-OVERLAP-SAME、S-REUSE-ROUNDS、S-TIMING-PRE-POST、S-POOL-RTL12），已在
      tests/test_random_scenarios.py 增加 10 个 @pytest.mark.random 真实 DUT 节点，经 RunToffee(targets=[精确 nodeid], seed=289297) 定向运行
      results/20261225T144334Z-f9d6439e 全部 PASS（10 PASS / 0 FAIL / 0 ERROR / 0 UNCERTAIN）；cases.json 每个随机节点 roles=[random]、native_duts=[DUTAgeDetector_36]、declared_native_seed=289297
      与 receipt seed=289297 一致；conftest.py 读取 --toffee-ut-seed，追加 user_property toffee_ut_seed 并以 +verilator+seed+<seed> 构造原生
      DUT，测试以同一选项播种 Python random.Random；随机仅经 env 事务 API 驱动合法 held-level 请求，由 checker 独立有序 ID 列表模型比较 io_out，并用本地独立公式逐拍断言，未生成非法
      ready 或 stale-ready post-edge 比较。5 个场景判定 not-applicable（S-RESET-INIT 复位输入单值且重建顺序由随机 order/pool 覆盖；S-HOLD-IDLE-READY 无状态更新；S-POOL-40
      为 deferred/open 的 40-entry 合同冲突且 12-bit 端口无法合法驱动；S-ILLEGAL-READY 与 S-STALE-READY-POSTEDGE 属合法输入域外）。随机未替代定向场景、独立 expected
      或关键组合；当前签名全量 results/20261225T145209Z-a2bca074 的 cases.json 同样包含这 10 个随机节点，均为 PASS，roles=[random]、native_duts=[DUTAgeDetector_36]、declared_native_seed=289297 与 receipt seed=289297 一致；本轮无真实 FAIL，无需新增问题报告；basis inferred/open 与 AGE-POOL open 保持。
    next_action: 保留随机节点与当前定向证据；后续全量包含这些节点时按当前全量复核精确 nodeid 与 seed；不新增非法刺激，待设计/接口负责人确认 40-entry 规模与独立确认文档后再升级依据。
    strategies:
    - scenario: S-RESET-INIT
      status: not-applicable
      reason: 复位初始化合法输入为单值事件（reset=1 要求 enq/deq/ready 全 0），释放后空 ready 与重建顺序遵循同一到达顺序规则，已由随机 S-ORDER-SINGLE 与 S-POOL-RTL12 覆盖；随机化复位初始化不增加输入或状态组合空间
    - scenario: S-RESET-ACTIVE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_reset_active_arbitrary_history
    - scenario: S-ORDER-SINGLE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_order_single_permutations
    - scenario: S-ORDER-MULTI
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_order_multi_sparse_ports
    - scenario: S-READY-DOMAINS
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_ready_subset_domains
    - scenario: S-REMOVE-SINGLE-MULTI
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_remove_multi_idempotent
    - scenario: S-OVERLAP-DIFF
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_overlap_diff_delete_and_enq
    - scenario: S-OVERLAP-SAME
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_overlap_same_delete_priority
    - scenario: S-REUSE-ROUNDS
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_reuse_rounds_twelve_slots
    - scenario: S-TIMING-PRE-POST
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_timing_pre_post_delete_oldest
    - scenario: S-HOLD-IDLE-READY
      status: not-applicable
      reason: 空闲拍 enq/deq=0 不更新状态，随机化历史不能产生新的年龄或顺序状态；仅改 ready 的子集组合已由随机 S-READY-DOMAINS 覆盖，保持拍本身是确定性重复检查
    - scenario: S-POOL-RTL12
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_pool_12_slots_permutations
    - scenario: S-POOL-40
      status: not-applicable
      reason: 规格标记 deferred/gap：design__age.md 的 40-entry 合同与当前 12-bit RTL 冲突且 AGE-POOL 保持 open；合法驱动无法表达槽位 12..39，随机化不能创造合法刺激
    - scenario: S-ILLEGAL-READY
      status: not-applicable
      reason: 规格标记 out-of-domain：io_ready 含非存活 ID 属合法输入域外，结果未定义且禁止用于覆盖或 PASS；随机策略不生成非法 ready
    - scenario: S-STALE-READY-POSTEDGE
      status: not-applicable
      reason: 规格标记 out-of-domain：删除拍后 ready 未撤回的 post-edge 瞬态不比较也不采样；随机时序用例在删除拍后下一拍恢复合法 ready 再比较，不把该瞬态作为随机目标
  line_coverage:
    run: results/20261225T145209Z-a2bca074
    source: ut_project/docs/spec/design/AgeDetector_36.md
    observation: 当前签名全量 results/20261225T145209Z-a2bca074 完整选择 34 PASS/0 FAIL/0 ERROR/0 UNCERTAIN。原生计数：line 844 found / 764
      hit / 80 zero（90.52%），branch 4 found / 3 hit / 1 zero（75%），toggle 236 found / 236 hit / 0 zero（100%）。已逐点核对全部 81 个零点：78
      个 line 零点与 1 个 branch 零点位于 AgeDetector_36.sv 的 ENABLE_INITIAL_REG_ 时间 0 initial 块 if(reset) 分支（行 1010-1088）；该 initial
      块在模型构造时以默认 reset=0 执行一次，公共接口在构造后才能驱动 reset（conftest.py:24-31），当前构建/测试台不可达；功能异步复位 always 块（:156-236）已全部命中并由 S-RESET-INIT/S-RESET-ACTIVE
      在复位释放后按独立有序列表模型比较。另外 2 个 line 零点（AgeDetector_36_top.sv:37-38）是 picker 生成顶层 wrapper 的 DPI-C finish_PfBDHOLo6Ex/$finish
      辅助函数，当前 Finish 流程未调用且不属于 DUT 功能行为。toggle 无零点。全部 81 个零点有独立结构/配置依据判为 justified，处置后有效覆盖率 line 764/764=100%、branch 3/3=100%、toggle
      236/236=100%，达到配置阈值（line 99 / branch 99 / toggle 90）。此结论仅针对原生覆盖审阅，不改变 AGE-POOL 40-entry 冲突 open、inferred 依据与 out-of-domain
      残余结论，也不宣称整体硬件验收通过。
    next_action: 保留当前全量与 justified 依据的绑定；若 RTL、构建配方或复位/测试台初始化时序改变，重新采集当前全量并复核受影响零点。无新增必验缺口需要补例；AGE-POOL 40-entry 冲突与 inferred/open
      依据继续按既有残余处理。
    uncovered:
    - metric: branch
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1010
      group:
        scope: source-line
      status: justified
      reason: AgeDetector_36.sv:1010 的 if(reset) 分支属于 ENABLE_INITIAL_REG_ 时间 0 initial 块；模型构造时以引脚默认值 reset=0 执行，公共接口无法在 initial
        块之前写 reset（conftest.py:24-31），因此该 true 分支在当前构建/测试台不可达。功能异步复位分支位于 always 块（:156-236）且已命中并由 S-RESET-* 场景比较验证，此 initial
        块分支为仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1011
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1012
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1013
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1014
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1015
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1016
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1017
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1018
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1019
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1020
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1021
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1022
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1023
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1024
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1025
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1026
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1027
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1028
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1029
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1030
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1031
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1032
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1033
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1034
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1035
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1036
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1037
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1038
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1039
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1040
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1041
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1042
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1043
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1044
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1045
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1046
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1047
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1048
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1049
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1050
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1051
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1052
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1053
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1054
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1055
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1056
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1057
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1058
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1059
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1060
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1061
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1062
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1063
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1064
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1065
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1066
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1067
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1068
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1069
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1070
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1071
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1072
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1073
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1074
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1075
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1076
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1077
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1078
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1079
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1080
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1081
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1082
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1083
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1084
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1085
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1086
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1087
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36.sv
      line: 1088
      status: justified
      reason: AgeDetector_36.sv:1011-1088 为 ENABLE_INITIAL_REG_ 时间 0 initial 块内 if(reset) 的 78 个 age_* 清零赋值；该 initial 块在 Verilator
        模型构造时以引脚默认值 reset=0 执行一次，公共接口在构造完成后才可写 reset（conftest.py:24-31），当前构建/测试台不可达。功能复位由 always @(posedge clock or posedge
        reset) 块（:156-236）实现且已全部命中，S-RESET-INIT/S-RESET-ACTIVE 在复位释放后与独立有序列表模型比较；这些点是生成 RTL 的仿真初始化冗余路径，不是必验功能缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36_top.sv
      line: 37
      status: justified
      reason: AgeDetector_36_top.sv:37-38 是 picker 生成顶层 wrapper 中 export DPI-C 的 finish_PfBDHOLo6Ex/$finish 辅助函数（:36-39），仅当外部调用该
        DPI 完成钩子时执行；当前 fixture 通过 dut.Finish() 结束模型且未调用该 DPI 钩子，该函数也不属于 AgeDetector_36 DUT 功能行为（wrapper 仅实例化 DUT 与导出此辅助函数）。属于测试台/仿真基础设施未使用路径，不是设计行为缺口。
    - metric: line
      build: 19b8bda60a0c71c39a78d7c52f662d041a254da59db53eab757cf09e4e8bc42b
      source: /home/piyan/XS/workspace/output/task-000029/workspace/ut_project/dut/AgeDetector_36/AgeDetector_36_top.sv
      line: 38
      status: justified
      reason: AgeDetector_36_top.sv:37-38 是 picker 生成顶层 wrapper 中 export DPI-C 的 finish_PfBDHOLo6Ex/$finish 辅助函数（:36-39），仅当外部调用该
        DPI 完成钩子时执行；当前 fixture 通过 dut.Finish() 结束模型且未调用该 DPI 钩子，该函数也不属于 AgeDetector_36 DUT 功能行为（wrapper 仅实例化 DUT 与导出此辅助函数）。属于测试台/仿真基础设施未使用路径，不是设计行为缺口。
```

## 交付与缺陷报告（record_and_report_bugs）

- 当前签名全量：`results/20261225T145209Z-a2bca074`（full_selection=true，requested seed 289297，receipt signature `85dc4001e08223b16279dfb243b742016e2942df0a3af3c7f2115e9d8196a77b`）；34 PASS / 0 FAIL / 0 ERROR / 0 UNCERTAIN（25 功能节点 = 15 api + 10 random；9 selftest = 7 env_selftest + 2 scenario_traceability）。失败节点为 0，因此逐例对账为空：未创建 `docs/bugs/open/` CASE 目录，未预建 reproduce.md/fix.md 占位；静态候选 `S-POOL-1`、`S-RESET-OUT-1` 维持 out-of-domain，无 `rtl` 根因确认，旧轮记录未改写。
- 交付摘要：调用 `UTProject(action="summary")` 生成/更新 `ut_project/docs/README.md` 与 `ut_project/docs/delivery-summary.json`（status INCOMPLETE，tests PASS=34，problems=[], issue_problems=[], issues_total=0，unconfirmed_requirements 9 个，scope_exclusions 5 项）。生成区之外补充了实际验收范围、已知缺口、覆盖要求/采集/复核状态、设施限制与下一步；未手写 PASS 计数或覆盖结果。
- 设施限制（持续披露）：当前全量 25 个功能节点 `cases.json` 均带 `waveform_errors: ["Native DUT produced no waveform; check trace build and registration before simulation"]`，receipt `waveforms: {}`；本轮无可用波形，因无失败节点未做 `WaveInfo` 根因分析，不将日志当采样沿。
- 覆盖：功能覆盖 9 个正式组 goal=100% / covered=true；原生覆盖已采集并审阅（line 764/844 原始 90.52%，80 zero 全 justified 后有效 100%；branch 3/4 原始 75%，1 zero justified 后有效 100%；toggle 236/236 100%），阈值 99/99/90 均 met；`line_coverage_required=true`，review state complete。
- Skill：读取并应用 `ext/toffee-ut/triage-and-evidence` SKILL.md；当前全量无失败节点，无失败归因/复验/记录脚本对象，故记录 use=false（无适用对象）。整体结论保持 INCOMPLETE，不宣称硬件验收通过。
