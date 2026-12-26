
# LoadUnitS2 阶段证据

## refine_tests（阶段 15：按功能点补充测试）

本轮以当前签名全量 `results/20261226T063011Z-6e58097b` 为证据，重新核对
`ut_project/docs/spec/design/LoadUnitS2.md` 的 22 条 requirements / 33 个 checkpoints 与
`ut_project/docs/spec/verification/LoadUnitS2.md` 的 38 个 active 场景、9 个 deferred/gap
场景和 3 个 out-of-domain 场景。所有 active 场景在签名全量中都有真实执行、绑定原生
DUTLoadUnitS2 的 call-phase 记录；每拍由 `model.py`/`checker.py` 对 331 个导出端口
的投影做独立比较，`env.finish()` 核对 offered/accepted/completed/cancelled/outstanding
守恒与 scoreboard 零失败。

本轮实际修复与补充：

1. 修正功能覆盖采样时序：`coverage/derive_core.py`、`coverage/derive_control.py`
   现在把 snapshot t-1 的输入/组合输出与 snapshot t 的寄存 pipeOut 输出归到同一请求
   （1 拍 S2 延迟），perf 对齐按 t-2 请求的两级事件与 snapshot t 的 perf 输出比较；
   `env/__init__.py` 在每个 DUT 会话开始时清空跨测试的覆盖历史，避免新 DUT 实例混入
   上一用例的寄存器快照。
2. 校正覆盖模型中的不可达/冲突 bin：把合同禁止的结果声明为 illegal（违反时
   IllegalBinError 失败），把 deferred 冲突与已知缺陷替代结果声明为 ignored 并写明依据
   （S-PIPE-HWPREF-END 的 full_prefetch_advanced/valid_advanced_against_prefetch、
   S-PERF-PERF3/LSU-HWPF-MISS-001 的 perf_3=1 与联合事件、无合法组合可达的
   fast_replay_other）；未删除任何可达正常 bin，未降低 goal。
3. 新增 `tests/test_functional_refinement.py`（61 PASS + 1 UNCERTAIN），覆盖零 payload
   字段与 reset 边界、kill 保持、forward store+MSHR/TLD 覆盖、PMP 非 HLVX 与 HLVX miss、
   HWE 多来源、gating/cause3/store 16 组合/mem 8 组合、双 nuke 匹配与年龄边界、双 nack、
   nukeFirst 各来源、stdDataWrite 各槽、exception+fast replay、replay flags 3/5、
   train metaSource 1/2/4/6/7、query blocked_multiple 与多 dataValid 来源。
4. 当前全量结果：332 PASS / 0 FAIL / 0 ERROR / 1 UNCERTAIN（HLVX-hit 观察用例因
   S-AF-PMP-HLVX 摘要与 RTL 冲突未裁定，按 uncertain 记录而不宣称 PASS）。功能覆盖
   13/13 组均 100%，`covered=true`，无 illegal hit，采集完整。

仍未验证或未裁定：S-AF-PMP-HLVX（HLVX AF 项冲突）、S-PIPE-HWPREF-END（全预取抑制
口径冲突）、S-CAUSE-TRIGGER-CONFLICT（trigger 归属）、S-STATUS-WAKE-CONFLICT
（wakeup/writeback 摘要差异）、S-PERF-PERF3（LSU-HWPF-MISS-001 独立期望）、
S-RESET-PAYLOAD-PERF（reset 对 payload/perf 初值期望）、S-LEGAL-DOMAIN（producer 编码
合同）、S-OBS-GAP（缺失端口/字段）、S-VERSION-PARAM（权威 commit 与参数配置），以及
S-OOD-BACKPRESSURE、S-OOD-UPPER-INTEGRATION、S-OOD-EXTERNAL-SUBSYS 三个出域范围。
全部 requirements 仍为 inferred/open，本结论不构成硬件验收 PASS。

## static_validation（阶段 16：静态候选动态验证）

本轮以 `ut_project/docs/reviews/LoadUnitS2-static-review.md` 的 10 个候选为对象，逐项复核合法可达性、独立要求与真实原件，并把结论写入该审查的 typed YAML：

1. 对 4 类既有全量未直接记录的区分性观察新增定向测试 `ut_project/tests/test_static_candidates.py`（4 个 `uncertain` 节点，覆盖 S-PERF3-1 硬件预取 miss、S-PIPE-HWPREF-1/S-STATUS-WAKE-1/S-STATUS-SWPREF-WB-1 预取 valid/状态、S-CAUSE-TRIGGER-1 trigger-only/prefetchTrain/shouldWriteback、S-RESET-PAYLOAD-1 非零 payload 复位保持）。`RunToffee(targets=["tests/test_static_candidates.py"])` 得到 `results/20261226T063857Z-f5985f4f`：4 UNCERTAIN（setup/call/teardown 全 passed，`native_duts` 为真实 `DUTLoadUnitS2`，`declared_native_seed=138496`，`waveforms=[]`，`waveform_errors` 为 `Native DUT produced no waveform`）。未安排额外全量仿真。
2. 其余候选复用既有签名全量 `results/20261226T063011Z-6e58097b` 的真实 nodeid：S-PMPU-HLVX-1（`test_pmp_instr_hlvx_hit_conflict_observation`，UNCERTAIN）、S-PIPE-HWPREF-1/S-STATUS-*（`test_train_exported_bits_fields[hw-prefetch-candidate---]` / `[full-prefetch-not-hw---]`）、S-CAUSE-TRIGGER-1（`test_pipe_advance_with_exception_or_trigger[trigger]`）、S-QUERY-RAW-NC-1（`test_status_fields_match_invalid_gate_and_passthrough[state-fields-passthrough---]`）、S-PERF-WIDTH-1（`test_api_idle_payload_hold_and_two_stage_perf`）、S-RESET-PAYLOAD-1（`test_reset_asynchronously_clears_pipe_out_valid`）。
3. 结论：9 项保持 `unconfirmed`（摘要与 RTL/Scala 冲突或缺独立 owner 合同；22 条 requirements 全为 inferred/open，无 confirmed requirement、无真实 FAIL 节点、无波形原件，故不标 `rtl`），S-PIPE-READY-1 标 `out-of-domain`（本层无 ready 端口，承接 `S-OOD-BACKPRESSURE` 与 NewLoadUnit/S3 接口 owner）。每项证据均写明缺失证据与下一实验；未修改 RTL，未伪造 run/nodeid/波形或 Bug 文件。Check 通过（static_validation）。
4. 注意：新增测试文件改变了当前输入集合，既有全量 `results/20261226T063011Z-6e58097b` 作为阶段证据保留；后续需要完整选择证据的阶段应在授权后重新发布全量。

## random（阶段 17：有约束的随机场景）

本轮按 `ut_project/docs/spec/verification/LoadUnitS2.md` 的 50 个已声明场景逐项判断随机是否增加输入、历史或组合空间，并在当前签名全量 `results/20261226T064906Z-95d0dc8b`（340 项：335 PASS / 5 UNCERTAIN / 0 FAIL）中绑定真实节点与 seed 138496。新增 `ut_project/tests/test_random_scenarios.py` 的 3 个 `@pytest.mark.random` 真实 DUT 节点：

1. `test_random_constrained_pipeline_payload_and_control_stream`：48 拍约束随机流，覆盖 valid/idle、kill 匹配与对照、payload 透传/保持、分类/异常/cause/fast/status/query/train/perf 组合；diversity 断言确认关键行为确实出现。
2. `test_random_forward_mask_byte_coverage`：64 拍五路 forward mask 随机（0、单字节、随机 16 位、字节块及部分/并集子掩码），以 miss=1 与无 uncache 分类把 `fullForward`/`needDCacheAccess` 投影到 `dataValid`/`cause_6`。
3. `test_random_nuke_address_mask_and_age_matching`：64 拍 nuke 地址粒度、mask 重叠与 robIdx 年龄边界随机，覆盖 req0/req1 与 tlb miss/cause_11。

`conftest.py` 的 `_requested_seed` 同时驱动 `native_dut` 的 `+verilator+seed+{seed}` 与新增 `run_seed` fixture，随机生成器与 DUT 使用同一请求种子；所有周期仍由 `model.py`/`checker.py` 逐拍比较全部导出端口。随机约束避开 deferred 冲突域（`trigger=0`、`pmp_instr=0`、`pftType[1]=0`），不替代独立 expected 或关键定向组合。其余 22 个场景（简单穷举、deferred 冲突/缺合同/无观察、out-of-domain）逐项写明 `not-applicable` 理由。详细策略见下方 YAML 的 `reviews.random.strategies`。

## review（阶段 19：综合复核与残余）

本轮按当前签名全量 `results/20261226T065736Z-8580633a`（build `1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d`，341 项：336 PASS / 5 UNCERTAIN / 0 FAIL，full_selection=true，seed 138496）完成综合复核：

- 依次执行 `UTProject(action="audit", phase="groups"/"checkpoints"/"refine"/"line_map"/"refine_tests"/"static_validation"/"random"/"line_coverage")` 均通过；本工程 `document_mode=derive`、`documents={}`，无输入文档逐行映射可补，line_map 审计通过。
- 对账 22 条 requirements（16 inferred / 6 open / 0 confirmed）、16 个 behavior_groups、33 个 checkpoints、50 个声明场景（38 active / 9 deferred / 3 out-of-domain）及 50 条 behavior_matrix 记录；所有 active 场景在签名全量中有真实 `DUTLoadUnitS2` call-phase 执行，由独立 `model.py`/`checker.py` 逐拍比较全部导出端口投影并校验输入投递，`env.finish()` 核对事务守恒。
- 10 个静态候选保持 9 `unconfirmed` / 1 `out-of-domain`；5 个 UNCERTAIN 节点（HLVX 冲突、perf_3 硬件预取 miss、prefetch valid/status、reset payload 保持、trigger 冲突）保留原观察，不改判 PASS。
- 当前全量功能覆盖 13/13 组 100%（`coverage=true`、无 illegal hit、采集完整）；原生覆盖 line 159/161、branch 5/6、toggle 3294/3315（阈值 99/99/90 均 met，有效覆盖率 100/100/99.909），零点 justified/optional 依据见下方 `reviews.line_coverage`；随机 28 个 tested 策略对应 3 个 `@pytest.mark.random` 节点及 seed 138496。
- 源码、测试、模型、覆盖定义哈希与当前回执 `source_after` 一致，代码未变化，复用当前有效完整运行；未决冲突与出域范围继续在规格和残余中披露，不构成硬件验收 PASS。

```yaml
kind: stage_evidence
dut: LoadUnitS2
reviews:
  refine_tests:
    run: results/20261226T065736Z-8580633a
    source: ut_project/docs/spec/verification/LoadUnitS2.md
    observation: 已按当前签名全量 results/20261226T065736Z-8580633a（build 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d，341
      项：336 PASS/5 UNCERTAIN/0 FAIL，full_selection=true，seed 138496）复核 22 条 requirements / 16 个 behavior_groups / 33 个 checkpoints
      与 38 个 active 场景：所有 active 场景均有真实 DUTLoadUnitS2 call-phase 执行，model.py/checker.py 逐拍比较全部导出端口投影并校验输入投递，env.finish 核对 offered/accepted/completed/cancelled/outstanding
      守恒与 scoreboard 零失败；13/13 功能覆盖组 100%（covered=true、无 illegal hit、collection_complete=true）。当前代码/规格哈希与回执 source_after 一致，沿用原阶段证据结论并更新到当前签名全量。
    next_action: 保持当前签名全量作为阶段证据；向 design/perf/接口 owner 取得 S-AF-PMP-HLVX、S-PIPE-HWPREF-END、S-CAUSE-TRIGGER-CONFLICT、S-STATUS-WAKE-CONFLICT、S-PERF-PERF3、S-LEGAL-DOMAIN、S-OBS-GAP、S-VERSION-PARAM 的书面裁定或合同后再升级 confirmed 期望；不将 deferred/gap 或出域范围宣称为已通过。
  static_validation:
    run: results/20261226T063857Z-f5985f4f
    source: ut_project/docs/reviews/LoadUnitS2-static-review.md
    observation: 逐项复核 10 个静态候选并绑定真实 run/nodeid；新增 4 个 uncertain 定向观察节点覆盖 perf_3 硬件预取 miss、prefetch valid/status、trigger 冲突与 reset payload 保持，其余复用既有全量 results/20261226T063011Z-6e58097b 节点。9 项 unconfirmed（缺 design/perf/LQ owner 独立裁定或合同，且原生构建无波形、无 confirmed requirement 与 FAIL 节点，不标 rtl），S-PIPE-READY-1 为 out-of-domain（承接 S-OOD-BACKPRESSURE 与 NewLoadUnit/S3 接口 owner）；未修改 RTL，未伪造证据。
    next_action: 向 design/perf/LQ owner 取得 S-PERF3-1、S-PIPE-HWPREF-1、S-PMPU-HLVX-1、S-STATUS-WAKE-1、S-STATUS-SWPREF-WB-1、S-CAUSE-TRIGGER-1、S-QUERY-RAW-NC-1、S-PERF-WIDTH-1、S-RESET-PAYLOAD-1 的书面独立要求与裁定，并在 waveform-enabled 构建上取得真实 FAIL 节点与 WaveInfo 窗口后再考虑升级 rtl；S-PIPE-READY-1 由 NewLoadUnit/S3 集成与接口 owner 承接。
  random:
    source: ut_project/docs/spec/verification/LoadUnitS2.md
    observation: 按 50 个已声明场景逐项判断随机是否增加输入/历史/组合空间：28 个宽输入或组合空间场景由 3 个 @pytest.mark.random 真实 DUT 节点补充（tests/test_random_scenarios.py，seed
      138496，当前签名全量 results/20261226T065736Z-8580633a 中 341 项含 336 PASS/5 UNCERTAIN/0 FAIL）。conftest._requested_seed 同时驱动 native_dut
      的 +verilator+seed+{seed} 与 run_seed fixture，随机生成器与 DUT 使用同一请求种子；每拍仍由独立 model/checker 比较全部导出端口，测试内 diversity 断言确认 valid/idle、kill、fullForward、needDCacheAccess、nuke
      命中、prefetchTrain、perf 脉冲等确实出现。随机约束避开 deferred 冲突域（trigger=0、pmp_instr=0、pftType[1]=0），不替代独立 expected 或定向关键组合。其余 22 个场景为简单穷举、deferred
      冲突/缺合同/无观察或出域，写明不适用理由。
    next_action: 保持 28 个 tested 策略与当前全量真实随机节点及 seed 绑定；仅当随机激励、模型或 RTL/输入变化时重跑受影响节点并复核。9 个 deferred/gap 与 3 个 out-of-domain 场景继续保留缺项与承接方，不宣称通过。
    strategies:
    - scenario: S-PIPE-ADV-NORMAL
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_constrained_pipeline_payload_and_control_stream
    - scenario: S-PIPE-KILL-MATCH
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_constrained_pipeline_payload_and_control_stream
    - scenario: S-PIPE-KILL-CONTROL
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_constrained_pipeline_payload_and_control_stream
    - scenario: S-PAYLOAD-PASS-THROUGH
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_constrained_pipeline_payload_and_control_stream
    - scenario: S-PAYLOAD-HOLD-IDLE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_constrained_pipeline_payload_and_control_stream
    - scenario: S-PAYLOAD-KILL-WRITE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_constrained_pipeline_payload_and_control_stream
    - scenario: S-CLASS-NCMMIO
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_constrained_pipeline_payload_and_control_stream
    - scenario: S-CLASS-REPLAY-DERIVE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_constrained_pipeline_payload_and_control_stream
    - scenario: S-AF-SOURCES
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_constrained_pipeline_payload_and_control_stream
    - scenario: S-AM-TRUTH
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_constrained_pipeline_payload_and_control_stream
    - scenario: S-HWE-SOURCES
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_constrained_pipeline_payload_and_control_stream
    - scenario: S-CAUSE-TROUBLEMAKER
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_constrained_pipeline_payload_and_control_stream
    - scenario: S-CAUSE-STORE-PATHS
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_constrained_pipeline_payload_and_control_stream
    - scenario: S-CAUSE-STORE-UNCACHE0
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_constrained_pipeline_payload_and_control_stream
    - scenario: S-FAST-ELIG
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_constrained_pipeline_payload_and_control_stream
    - scenario: S-FAST-PATHS
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_constrained_pipeline_payload_and_control_stream
    - scenario: S-RRBANK-CANDIDATE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_constrained_pipeline_payload_and_control_stream
    - scenario: S-QUERY-REQ
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_constrained_pipeline_payload_and_control_stream
    - scenario: S-STATUS-WAKE-COMMON
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_constrained_pipeline_payload_and_control_stream
    - scenario: S-STATUS-FIELDS
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_constrained_pipeline_payload_and_control_stream
    - scenario: S-TRAIN-BITS
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_constrained_pipeline_payload_and_control_stream
    - scenario: S-MISC-DCACHEKILL
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_constrained_pipeline_payload_and_control_stream
    - scenario: S-PERF-PULSES
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_constrained_pipeline_payload_and_control_stream
    - scenario: S-FWD-COVER-FULL
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_forward_mask_byte_coverage
    - scenario: S-FWD-PARTIAL-BOUNDARY
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_forward_mask_byte_coverage
    - scenario: S-CAUSE-MEM-NEEDDC
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_forward_mask_byte_coverage
    - scenario: S-CAUSE-NUKE-MATCH
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_nuke_address_mask_and_age_matching
    - scenario: S-CAUSE-NUKE-AGE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_nuke_address_mask_and_age_matching
    - scenario: S-PIPE-ADV-EXC-TRIGGER
      status: not-applicable
      reason: trigger!=0 样本属于未裁定的 S-CAUSE-TRIGGER-CONFLICT 冲突域，10 个异常位已由定向参数化用例逐位穷举；随机不能为未裁定 trigger 提供独立 expected。
    - scenario: S-PIPE-HWPREF-END
      status: not-applicable
      reason: 摘要与 RTL/Scala 对全预取抑制口径冲突（deferred），无唯一独立期望；随机不能代替 owner 裁定。
    - scenario: S-RESET-ASYNC-CLEAR
      status: not-applicable
      reason: 异步 reset 仅 0/1 单比特且仅相对时钟沿两个相位，定向用例已穷举相位边界；无额外输入/历史空间。
    - scenario: S-RESET-PAYLOAD-PERF
      status: not-applicable
      reason: payload/perf 无复位分支且初值期望待 design owner 确认（deferred），随机不能为无规范初值建立独立 expected。
    - scenario: S-FWD-SQINVALID
      status: not-applicable
      reason: sqForwardResp.valid × dataInvalid_valid 仅 4 组合，定向参数化用例已穷举四组合与 valid=0 对照；随机不增加输入空间。
    - scenario: S-CLASS-FAULT-BLOCK
      status: not-applicable
      reason: fault 位 5/13/21 与 tlb miss 的阻断对照已由定向用例逐项隔离穷举；随机不增加该有限控制空间。
    - scenario: S-AF-PMP-LD
      status: not-applicable
      reason: pmp_ld × tlb hit 仅 4 组合，定向用例已穷举正负对照；随机不增加输入空间。
    - scenario: S-AF-PMP-HLVX
      status: not-applicable
      reason: HLVX 项摘要省略而 RTL/Scala 包含（deferred 冲突），无独立 expected；随机不能代替 owner 裁定。
    - scenario: S-CAUSE-TRIGGER-CONFLICT
      status: not-applicable
      reason: trigger 归属及 gen/dcacheKill/prefetchTrain 口径在摘要与 RTL/Scala 冲突（deferred），随机不能代替 owner 裁定。
    - scenario: S-CAUSE-SPECIAL-CAUSE3
      status: not-applicable
      reason: troubleMaker 来源 × tlb[2] × specialModeReplay 的小组合已由定向用例覆盖两来源全部组合与 TM 阻断；随机不增加空间。
    - scenario: S-CAUSE-NACK-9-10
      status: not-applicable
      reason: queryValid × rar/raw ready × troubleMaker 的有限组合已由定向参数化用例穷举；随机不增加输入空间。
    - scenario: S-QUERY-NACK
      status: not-applicable
      reason: queryValid × rar/raw ready × troubleMaker 的有限组合已由定向参数化用例穷举；随机不增加输入空间。
    - scenario: S-STATUS-WAKE-CONFLICT
      status: not-applicable
      reason: shouldWakeup/shouldWriteback 摘要差异项冲突未裁定（deferred），无唯一独立 expected；随机不能代替 owner 裁定。
    - scenario: S-TRAIN-VALID-GATE
      status: not-applicable
      reason: 7 个 valid 门控已由单变量翻转对照逐一证明；随机组合不增加对 AND 门控独立 expected 的区分力。
    - scenario: S-MISC-UNALIGN-TAIL
      status: not-applicable
      reason: pipeIn_valid × entrance[0] 仅 4 组合，定向用例已穷举真值表；随机不增加输入空间。
    - scenario: S-PERF-PERF3
      status: not-applicable
      reason: perf_3 为已登记 LSU-HWPF-MISS-001 结构恒 0（deferred），独立性能期望未裁定；随机不能把缺陷观察变成 PASS。
    - scenario: S-LEGAL-DOMAIN
      status: not-applicable
      reason: producer 编码合法域合同缺失（deferred），无法用随机构造有独立合法依据的输入；非法探针不能充正常反例。
    - scenario: S-OBS-GAP
      status: not-applicable
      reason: 缺失端口/字段无硬件观察路径（deferred），随机不能观察未导出字段。
    - scenario: S-VERSION-PARAM
      status: not-applicable
      reason: 版本基线与参数身份为静态核对项（deferred），随机仿真不增加身份证据。
    - scenario: S-OOD-BACKPRESSURE
      status: not-applicable
      reason: 本层无 ready 端口且合同为每拍推进（out-of-domain），背压/握手不适用，随机不构造该域。
    - scenario: S-OOD-UPPER-INTEGRATION
      status: not-applicable
      reason: NewLoadUnit 父块与整核集成属上层范围（out-of-domain），本层随机不证明父块行为。
    - scenario: S-OOD-EXTERNAL-SUBSYS
      status: not-applicable
      reason: LSQ/TLB/PMP/DCache/StoreUnit 内部行为属外部子系统（out-of-domain），随机代理响应不证明子系统正确。
  line_coverage:
    run: results/20261226T065736Z-8580633a
    source: ut_project/docs/spec/verification/LoadUnitS2.md
    observation: 已逐项核对当前全量 results/20261226T065736Z-8580633a（build 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d，341
      项：336 PASS/5 UNCERTAIN/0 FAIL，full_selection=true）的全部 24 个已采集零点：line 159/161、branch 5/6、toggle 3294/3315。与基线全量 results/20261226T064906Z-95d0dc8b
      双向对账：toggle 新增命中 2 点（LoadUnitS2.sv:63 与 LoadUnitS2_top.sv:20 的 io_pipeIn_bits_uop_trigger[3]，由新增 tests/test_pipe.py::test_pipe_advance_with_exception_or_trigger[trigger-bit3]
      的合法 trigger=8 刺激覆盖，定向 run results/20261226T065720Z-1caa97c3 PASS），回零点 0；line/branch 无新增命中、无回零；五个既有 UNCERTAIN 原样保留。仍余零点逐类核对：LoadUnitS2_top.sv:683-684
      为生成仿真 wrapper 的 DPI-C finish_* $finish 钩子（input_inventory.json 受验 RTL 仅 LoadUnitS2/LoadUnitS2.sv 与 NewLoadUnit.scala）；LoadUnitS2.sv:977
      else 为 ifndef SYNTHESIS/ENABLE_INITIAL_REG_ 初始化块 if(reset) 的假分支（conftest.py:44-52 在首次求值前固定 reset=1）；perf_0..3 输出高位 [5:1]
      由 design S2-PERF 合同 io_perf_k_value={5'b0,Reg2(event_k)}（RTL 1131-1134）固定为常量 0；perf_3_value[0]（dut 377/top 334）与 io_perf_3_value_REG（678）为已登记
      LSU-HWPF-MISS-001 结构恒 0（RTL 548-549/572-574/716-717/865），verification S-PERF-PERF3 为 deferred、design BEH-PERF3/S2-PERF
      标注非规范已知缺陷，性能 owner 未裁定且 toggle 阈值 90% 已满足（99.37%），按项目依据登记 optional 并保留在分母。
    next_action: 保留当前全量的 18 个常量高位 justified 与 3 个 perf_3 optional 零点；待性能/design owner 对 LSU-HWPF-MISS-001（S-PERF-PERF3）给出修复或接受观察项的独立裁定后重开该点；若
      RTL、测试或构建变化，重新发布当前全量并复核受影响零点。
    uncovered:
    - metric: branch
      build: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
      source: /home/piyan/XS/workspace/output/task-000045/workspace/ut_project/dut/LoadUnitS2/LoadUnitS2.sv
      line: 977
      group:
        scope: source-line
      status: justified
      reason: 该 else 是 ifndef SYNTHESIS/ENABLE_INITIAL_REG_ 非可综合初始化块（LoadUnitS2.sv:868-983）中 if (reset) pipeOutValid = 1'h0
        的条件假分支；项目 fixture 在首次求值前固定驱动 reset=1（conftest.py:44-52），因此该初始化块只在 t=0 看到 reset 真路径，其假分支不是可综合硬件行为，也不存在合法测试协议需要在 t=0 释放
        reset；设计 G-RESET/S2-RESET 的复位行为已由其他已覆盖行与用例验证。
    - metric: line
      build: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
      source: /home/piyan/XS/workspace/output/task-000045/workspace/ut_project/dut/LoadUnitS2/LoadUnitS2_top.sv
      line: 683
      status: justified
      reason: LoadUnitS2_top.sv 是构建生成的仿真 wrapper（input_inventory.json 的受验 RTL 只有 LoadUnitS2/LoadUnitS2.sv 与 NewLoadUnit.scala；manifest
        中该文件为构建输入 harness）；683-684 是 export DPI-C function finish_PfBDHODW4u1 的 $finish 本体，仅用于仿真终止钩子，不属 DUT 功能行为，测试正常通过 dut.Finish()
        结束而未调用该 DPI，覆盖它必须提前终止仿真且无验证义务。
    - metric: line
      build: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
      source: /home/piyan/XS/workspace/output/task-000045/workspace/ut_project/dut/LoadUnitS2/LoadUnitS2_top.sv
      line: 684
      status: justified
      reason: LoadUnitS2_top.sv 是构建生成的仿真 wrapper（input_inventory.json 的受验 RTL 只有 LoadUnitS2/LoadUnitS2.sv 与 NewLoadUnit.scala；manifest
        中该文件为构建输入 harness）；683-684 是 export DPI-C function finish_PfBDHODW4u1 的 $finish 本体，仅用于仿真终止钩子，不属 DUT 功能行为，测试正常通过 dut.Finish()
        结束而未调用该 DPI，覆盖它必须提前终止仿真且无验证义务。
    - metric: toggle
      build: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
      source: /home/piyan/XS/workspace/output/task-000045/workspace/ut_project/dut/LoadUnitS2/LoadUnitS2.sv
      line: 374
      group:
        scope: source-line
      status: justified
      reason: io_perf_0_value[1..4] 是 6 位输出 {5'b0, Reg2(event_0)} 的高位（design LoadUnitS2.md S2-PERF 明确 io_perf_k_value={5'b0,Reg2(event_k)}，RTL
        LoadUnitS2.sv:1131-1134 零扩展），按合同恒为常量 0，任何合法输入下都不翻转。
    - metric: toggle
      build: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
      source: /home/piyan/XS/workspace/output/task-000045/workspace/ut_project/dut/LoadUnitS2/LoadUnitS2.sv
      line: 375
      group:
        scope: source-line
      status: justified
      reason: io_perf_1_value[1],[5] 是 S2-PERF 合同 {5'b0,Reg2(event_1)} 的高位零扩展常量（RTL 1131-1134），任何合法输入下恒 0 不翻转。
    - metric: toggle
      build: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
      source: /home/piyan/XS/workspace/output/task-000045/workspace/ut_project/dut/LoadUnitS2/LoadUnitS2.sv
      line: 376
      group:
        scope: source-line
      status: justified
      reason: io_perf_2_value[4],[5] 是 S2-PERF 合同 {5'b0,Reg2(event_2)} 的高位零扩展常量（RTL 1131-1134），任何合法输入下恒 0 不翻转。
    - metric: toggle
      build: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
      source: /home/piyan/XS/workspace/output/task-000045/workspace/ut_project/dut/LoadUnitS2/LoadUnitS2.sv
      line: 377
      point: "\x01f\x02/home/piyan/XS/workspace/output/task-000045/workspace/ut_project/dut/LoadUnitS2/LoadUnitS2.sv\x01l\x02\
        377\x01n\x0217\x01page\x02v_toggle/LoadUnitS2\x01o\x02io_perf_3_value[0]\x01h\x02TOP.LoadUnitS2_top.LoadUnitS2"
      status: optional
      reason: io_perf_3_value[0] 是 event_3 输出位；已登记缺陷 LSU-HWPF-MISS-001 使 isHwPrefetch（要求 instrType[2]=1，RTL 716-717）与 cause_6
        的 troubleMaker（要求 ~instrType[2]，RTL 548-549/572-574）互斥，perf_3 条件（RTL 865）结构恒 0。design BEH-PERF3/S2-PERF 标注为非规范已知缺陷，verification
        S-PERF-PERF3=deferred 且独立性能期望待性能 owner 裁定；项目依据确定该点非本阶段必验，toggle 指标阈值 90% 已满足（3294/3315=99.37%），保留原计数和分母并随审阅呈现。
    - metric: toggle
      build: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
      source: /home/piyan/XS/workspace/output/task-000045/workspace/ut_project/dut/LoadUnitS2/LoadUnitS2.sv
      line: 377
      point: "\x01f\x02/home/piyan/XS/workspace/output/task-000045/workspace/ut_project/dut/LoadUnitS2/LoadUnitS2.sv\x01l\x02\
        377\x01n\x0217\x01page\x02v_toggle/LoadUnitS2\x01o\x02io_perf_3_value[1]\x01h\x02TOP.LoadUnitS2_top.LoadUnitS2"
      status: justified
      reason: io_perf_3_value[1] 是 S2-PERF 合同 {5'b0,Reg2(event_3)} 的高位零扩展常量（RTL 1131-1134），与 event_3 是否可达无关，恒 0 不翻转。
    - metric: toggle
      build: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
      source: /home/piyan/XS/workspace/output/task-000045/workspace/ut_project/dut/LoadUnitS2/LoadUnitS2.sv
      line: 678
      group:
        scope: source-line
      status: optional
      reason: io_perf_3_value_REG 是 event_3 第一级寄存器，因 LSU-HWPF-MISS-001 的 isHwPrefetch 与 cause_6/troubleMaker 互斥（RTL 548-549/572-574/716-717/865）在任何合法输入下
        D=0，结构恒 0 不翻转；design BEH-PERF3/S2-PERF 与 verification S-PERF-PERF3=deferred 表明独立性能期望未裁定、非本阶段必验；toggle 阈值 90% 已满足，保留原计数和分母。
    - metric: toggle
      build: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
      source: /home/piyan/XS/workspace/output/task-000045/workspace/ut_project/dut/LoadUnitS2/LoadUnitS2_top.sv
      line: 331
      group:
        scope: source-line
      status: justified
      reason: wrapper 端口 io_perf_0_value[1..4] 与 DUT 端口同源，遵循 S2-PERF 合同 {5'b0,Reg2(event_0)} 零扩展常量（RTL LoadUnitS2.sv:1131-1134
        经 top 连线），恒 0 不翻转。
    - metric: toggle
      build: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
      source: /home/piyan/XS/workspace/output/task-000045/workspace/ut_project/dut/LoadUnitS2/LoadUnitS2_top.sv
      line: 332
      group:
        scope: source-line
      status: justified
      reason: wrapper 端口 io_perf_1_value[1],[5] 与 DUT 端口同源，是 S2-PERF 合同 {5'b0,Reg2(event_1)} 的高位零扩展常量，恒 0 不翻转。
    - metric: toggle
      build: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
      source: /home/piyan/XS/workspace/output/task-000045/workspace/ut_project/dut/LoadUnitS2/LoadUnitS2_top.sv
      line: 333
      group:
        scope: source-line
      status: justified
      reason: wrapper 端口 io_perf_2_value[4],[5] 与 DUT 端口同源，是 S2-PERF 合同 {5'b0,Reg2(event_2)} 的高位零扩展常量，恒 0 不翻转。
    - metric: toggle
      build: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
      source: /home/piyan/XS/workspace/output/task-000045/workspace/ut_project/dut/LoadUnitS2/LoadUnitS2_top.sv
      line: 334
      point: "\x01f\x02/home/piyan/XS/workspace/output/task-000045/workspace/ut_project/dut/LoadUnitS2/LoadUnitS2_top.sv\x01\
        l\x02334\x01n\x0215\x01page\x02v_toggle/LoadUnitS2_top\x01o\x02io_perf_3_value[0]\x01h\x02TOP.LoadUnitS2_top"
      status: optional
      reason: wrapper 端口 io_perf_3_value[0] 镜像 DUT event_3 输出位（LoadUnitS2.sv:377），受已登记 LSU-HWPF-MISS-001 结构恒 0 影响；design BEH-PERF3/S2-PERF
        为非规范已知缺陷，verification S-PERF-PERF3=deferred 待性能 owner 裁定，项目依据确定非本阶段必验；toggle 阈值 90% 已满足，保留原计数和分母。
    - metric: toggle
      build: 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d
      source: /home/piyan/XS/workspace/output/task-000045/workspace/ut_project/dut/LoadUnitS2/LoadUnitS2_top.sv
      line: 334
      point: "\x01f\x02/home/piyan/XS/workspace/output/task-000045/workspace/ut_project/dut/LoadUnitS2/LoadUnitS2_top.sv\x01\
        l\x02334\x01n\x0215\x01page\x02v_toggle/LoadUnitS2_top\x01o\x02io_perf_3_value[1]\x01h\x02TOP.LoadUnitS2_top"
      status: justified
      reason: wrapper 端口 io_perf_3_value[1] 与 DUT 同源，是 S2-PERF 合同 {5'b0,Reg2(event_3)} 的高位零扩展常量，恒 0 不翻转。
  review:
    run: results/20261226T065736Z-8580633a
    source: ut_project/docs/spec/verification/LoadUnitS2.md
    observation: 已按当前签名全量（build 1162b35e475752a55e0265277efa1fdd3b0b056b7e6dff893668d41d93f3013d，341 项：336 PASS/5 UNCERTAIN/0
      FAIL，full_selection=true，seed 138496）完成综合对账：22 条 requirements（16 inferred/6 open/0 confirmed）、16 behavior_groups、33 checkpoints
      与 50 个声明场景（38 active/9 deferred/3 out-of-domain）均有对应执行或残余记录；groups/checkpoints/refine/line_map/refine_tests/static_validation/random/line_coverage
      审计通过。所有 active 场景经真实 DUTLoadUnitS2 执行并由独立 model.py/checker.py 逐拍比较导出端口投影、校验输入投递与 finish 守恒；10 个静态候选保持 9 unconfirmed/1
      out-of-domain；功能覆盖 13/13 组 100%（covered=true、无 illegal hit、collection_complete=true）；原生覆盖当前全量 line 159/161、branch 5/6、toggle
      3294/3315（阈值 99/99/90 均 met，有效覆盖率 100/100/99.909，零点 justified/optional 见 line_coverage）；random 28 个 tested 策略对应 3 个 @pytest.mark.random
      节点且 seed 138496。未决冲突（S-AF-PMP-HLVX、S-PIPE-HWPREF-END、S-CAUSE-TRIGGER-CONFLICT、S-STATUS-WAKE-CONFLICT、S-PERF-PERF3、S-RESET-PAYLOAD-PERF、S-LEGAL-DOMAIN、S-OBS-GAP、S-VERSION-PARAM）与出域范围继续披露，不构成硬件验收
      PASS。
    next_action: 向 design/perf/LQ/接口 owner 取得上述冲突与缺口的书面独立裁定或合同，并在 waveform-enabled 构建上复验后再升级 confirmed 或 rtl；当前保留签名全量与残余清单，不宣称硬件通过。
```
