
# LoadQueue 阶段复核证据

## 当前有效全量运行

本轮在真实 LoadQueue DUT 上以完整选择执行（新增原生覆盖补测节点后重新全量），结果如下。

- run：`results/20261226T113518Z-27c75d56`
- 构建：`ut_project/results/20261226T113518Z-27c75d56/manifest.json`，`build_id=7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3`
- 用例结果：64 PASS（27 个原 active 场景/API 节点 + 18 个 `@pytest.mark.random` 节点 + 5 个环境自检节点 + 14 个原生覆盖补测节点），无 FAIL/ERROR/XPASS/UNCERTAIN
- 功能覆盖：`manifest.json` 的 `functional_groups=8`，`functional-coverage.json` 总体 `coverage=100`、`covered=true`，8 个正式覆盖组全部 100%
- 场景/比较映射修正后的重跑：Check 报错 `UT_STAGE_EVIDENCE_MISSING` 指出覆盖补测节点用 `ut_check` 比较了节点 scenario 之外的矩阵单元；已为 `tests/test_coverage_sweeps.py` 与 `tests/test_payload_toggle_sweeps.py` 的补测节点补齐对应 `@pytest.mark.scenario`（RAR/RAW/REPLAY/Uncache 多场景），随后以 `RunToffee(refresh=true)` 重取本全量；`cases.json` 中所有 `ut_check` 比较均落在本节点已标记 scenario 的 planned 单元下，随机节点仍为 seed 751385，无 FAIL。另因 Check 报 `UT_DELIVERY_MATRIX_GAP`，将 15 个 active 场景下的 gap 单元移入 14 个仅承载该 gap 的 deferred 场景（保留全部 25 个 gap 单元与 2 个 na 单元，未改动任何 planned 比较），随后再次 `RunToffee(refresh=true)` 绑定更新后的验证规格并得到本全量。
- 证据来源：`ut_project/results/20261226T113518Z-27c75d56/cases.json`、`functional-coverage.json`、`manifest.json`、`junit.xml`、`waveforms/`

## 功能覆盖与功能点关联复核

本轮补齐了此前“覆盖模型已声明但未接入真实运行”的采样缺口：环境在非 selftest 节点上把 7 个事务覆盖组挂到唯一的 Monitor 快照消费路径，并把信号绑定组 `loadqueue.top_glue_signals` 交给同一 `Execution` 的 `RisingEdge(backend.clock)`（selftest 节点禁用正式组采样，避免自检命中混入 DUT 覆盖）。

| 覆盖组 | 关联 CK | 当前 samples | 结论 |
|---|---|---|---|
| `loadqueue.vlq_alloc` | CK-VLQ-ALLOC | 8 | 100%，enq_batch/deq_outcome/lqidx_relation 全部 bin 命中 |
| `loadqueue.rar_query` | CK-RAR | 10 | 100%，hit_nuke/miss_nonnuke/released_nohit/keep_unreleased、single/multi、lane0..2、normal/wrap_boundary 命中 |
| `loadqueue.raw_query` | CK-RAW | 7 | 100%，conflict/no_conflict/unready/wrap_conflict、rollback/none、mdpTrain/silent、lane0..2 命中 |
| `loadqueue.replay_lifecycle` | CK-REPLAY | 26 | 100%，alloc/output/backpressure/feedback_release/wrap_reuse/hint_effect、lane0..2、single/multi 背压、replayAllocate/specialMode、released_once/no_early_release 命中 |
| `loadqueue.uncache` | CK-UNCACHE | 24 | 100%，10 个 event、bypass lane0..2、match/mismatch、clean/error/nderr、near_capacity/at_capacity 命中 |
| `loadqueue.top_concurrent` | CK-TOP-GLUE | 6 | 100%，two 与 three_plus 命中 |
| `loadqueue.clock_reset` | CK-CLOCK-RESET | 3 | 100%，idle_new 与 inflight_new 命中 |
| `loadqueue.top_glue_signals` | CK-TOP-GLUE | 3479 | 100%，ldin0..2 valid/idle 与 cause0 not_uncache/uncache、uncache_req valid/idle 与 ready stall/accept 命中 |

CK-REDIR 与 CK-PROTOCOL-DOMAIN 仍只有 gap/na 单元，未建正式 bin，未伪造命中；其缺口保留在验证规格中。

## 断言、比较点与完成义务复核

- 逐场景断言与独立预期：26 个 active 场景均由真实 DUT 节点执行，节点到场景与矩阵 ID 的绑定见 `ut_project/results/20261226T113518Z-27c75d56/cases.json`；41 个 planned 矩阵单元均在 call 阶段实际调用 `ut_check` 比较（comparisons 全部为 PASS），未把覆盖计数当作 PASS。
- 采样与比较位置：VLQ 在 enq/deq 接受拍与有界观察窗采样；RAR 在 req_valid&&req_ready 与 resp_valid 拍按独立 `RarLedger` 比较 `req_ready/resp_valid/resp_bits_nuke`；RAW 在查询握手拍与 rollback/mdpTrain 首有效拍比较完整输出视图并检查静默窗口；Replay 在 alloc/output 握手/背压/反馈释放拍比较分配索引、payload 身份与返回 credit；Uncache 在请求握手、响应匹配、bypass s1/s2、异常与 nack_rollback 有效拍比较完整字段；Top 在同拍共享 ldin 与并发窗口核对过滤、分发与无重复。
- 本轮补充的合法激励与独立比较：RAW 缺失的 lane2 合法查询加入 `S-RAW-UNREADY`（沿用同一独立未就绪模型与既有矩阵单元比较）；Uncache 请求在 ready=0 下保持 valid/payload 的合法背压加入 `S-UNCACHE-REQ-RESP`（并在 ready=1 后比较请求字段），同时新增共享 `ldin_2` 且 `rep_info_cause_0=1` 的合法请求以覆盖 lane2 Uncache 分发路径；其余覆盖采样点均复用各用例已有独立账本与比较快照。
- 完成义务：各用例保持有界等待/观察窗口与“无额外输出/脉冲/响应”检查；`finish(timeout_cycles, observe_cycles)` 与环境 ledger 继续校验已接受义务结清。64 个节点全部 PASS（含 18 个随机节点与 14 个原生覆盖补测节点），未放宽断言。
- 合规实现应通过、单错应在比较点失败：`tests/test_env_selftest.py` 的 5 个 selftest 全部 PASS；其中 `test_env_width_controlled_restored_bit_counterexample` 在受控快照上把恢复位的单个 bit 翻转，断言在 `M-VLQ-SINGLE-COMPLETE` 的 `lqDeq` 字段比较点抛出 `ScoreboardMismatch`；`test_env_sampling_comparison_timing_and_completion` 对同一正例快照只翻转 `resp_bits_nuke` 以及在错误拍送入同内容快照，均在该比较点失败；ledger 缺失完成义务在 `finish` 抛出 `CompletionError`。自检未计入 DUT 功能覆盖。
- 当前源码与构建输入：`ut_project/docs/spec/design/LoadQueue.md`（DUT 责任/端口/观察精度与 9 FC/9 CK）、`ut_project/docs/spec/verification/LoadQueue.md`（26 active 场景、41 planned/25 gap/2 na 矩阵单元）、`ut_project/coverage.py`、`ut_project/env/`、`ut_project/tests/`（含 `test_random_scenarios.py`）；RTL 哈希与 manifest 构建身份一致。

## 约束随机补测范围与剩余缺口

- 新增 `ut_project/tests/test_random_scenarios.py` 中 18 个 `@pytest.mark.random` 真实 DUT 节点，覆盖 S-VLQ-MULTI8/CONTIG、S-RAR-RECORD-QUERY-HIT/MULTIQUERY/RELEASE-RECLAIM、S-RAW-CONFLICT-ROLLBACK/NONCONFLICT、S-REPLAY-ALLOC-EMIT/BACKPRESSURE/FEEDBACK-RELEASE/HINT-WAKEUP、S-UNCACHE-REQ-RESP/ERROR/BYPASS/LATE-ORDER、S-CR-RESET-IDLE/INFLIGHT、S-TOP-SHARED-LDIN；新增随机化输入/历史/组合包括 valid 子集与提交顺序、缺口位置、RAR release 子集与 wb 推进、RAW 地址/字节掩码/年龄/FTQ、Replay 负载与背压时长/反馈顺序/hint id、Uncache 请求/响应乱序/错误位/bypass 匹配组合、reset 脉冲与释放相位、共享 ldin cause_0 路由。
- 种子与 fixture 接线：`ut_project/conftest.py` 的 `native_dut` 从 `request.config.getoption("toffee_ut_seed")` 读取本轮种子并传入 `toffee_ut_sim_args(DUTLoadQueue, f"+verilator+seed+{seed}")`，同时登记 `toffee_ut_seed` 属性；当前全量 `requested_seed=751385`，18 个随机节点 `declared_native_seed=751385` 且 `cases.json` 捕获的 stdout 打印 `seed=751385` 与随机参数。
- 独立判据与完成义务：随机节点只驱动合法域输入，期望来自 `RarLedger`、独立地址/字节/年龄模型、`expected_replay_view`、`expected_uncache_req`、`expected_exception_info`、`expected_bypass_s1/s2` 等输入侧模型，不读取 DUT 输出生成期望；全部 18 节点通过 `ut_check` 对既有矩阵单元比较，保持有界观察与无额外输出检查；随机与定向同 seed 对账，未发现 FAIL。
- 策略登记：`reviews.random.strategies` 对 48 个已声明场景逐项登记；18 个适用场景为 `tested` 并绑定当前全量真实 DUT 随机 nodeid；8 个 active 场景因单笔/边界/固定并发/简单负向判据标 `not-applicable`；22 个 deferred 场景（含 14 个仅承载 gap 单元的 deferred 场景）因缺独立合同标 `not-applicable` 并写明理由。
- 剩余缺口：随机未改变 25 个 `gap` 矩阵单元、2 个 `na` 单元与 8 个 deferred 场景；120/96/56/36/16 回绕与容量边界、Top 五子块随机交织、RAR release 窗口、Replay 反馈编码/hint 非法域、Uncache id 映射/异常裁剪/迟到窗口、协议域与复位优先级仍待独立合同；不将 inferred/open 依据或未测范围标为 PASS。

## 原生行/分支/翻转覆盖收尾

- 当前全量 `results/20261226T113518Z-27c75d56`（64 PASS，`full_selection=true`）的原生计数：line 32367/32429 = 99.81%，toggle 69206/71127 = 97.30%，branch 2156/2190 = 98.45%。按当前 `reviews.line_coverage` 处置后有效覆盖为 line 99.81%（2 justified，60 optional，阈值已达）、branch 99.95%（33 justified，1 optional，阈值已达）、toggle 97.79%（357 justified，1564 optional，阈值已达）；2017 个零点全部处置，无 `gap`、无未审零点。
- 补测来源：`ut_project/tests/test_payload_toggle_sweeps.py` 的 8 个合法激励 sweep 节点（顶层空闲输入端口全位翻转、Uncache NC 全 16 项 payload 与 MMIO 逐项串行 payload、Replay 36 项三 lane 互补 payload、VLQ 120 项互补 robIdx 与全容量 redirect 取消、state1 flush 负向观察、RAW 56 项互补 payload、RAR 96 项互补 payload）；期望全部来自输入侧 `expected_uncache_req`、`expected_bypass_s1/s2`、`expected_exception_info`、`expected_replay_view` 等模型或明确的 no-ghost/no-exception 负向不变量，不读取 DUT 状态生成期望。
- justified 依据：Uncache cmd/data 常量 tie-off（LoadQueueUncache.sv:6704/6773）、uncache id 仅 0..15（:6808-6840）、Replay fullva/entrance/accessType 常量位宽（LoadQueueReplay.sv:23648-23650）、Uncache/Replay 进入 enqueue 时例外向量被门控或强制清零（LoadQueueUncache.sv:1280-1288/1312-1316/1340-1344；LoadQueueReplay.sv:13567-13568 及同构逻辑）、生成 initial 块一次性互补分支、state3 无 wakeup 结构不可达（s2_enqueue 要求 `mmio|nc`）以及构建包装 `LoadQueue_top.sv` 的 DPI `$finish` 行。
- optional 依据：perf 诊断输出/计数（设计规格 FC-TOP-GLUE 说明仅辅助观察）；BitMapFreeList 内部 refill 窗口优先级与 freelist 内部计数位（设计规格将 free list 定义为容量账本，验证矩阵只要求功能分配/释放/回收/回绕）；FC-REDIR/FC-VLQ-ALLOC/FC-RAW/FC-RAR/FC-REPLAY/FC-UNCACHE/FC-PROTOCOL-DOMAIN 的 open/deferred 合同相关内部位（如 redirect 跟踪、rollback 年龄矩阵、store-address 比较中间量、Replay selection/credit、Uncache match/s2 控制与每项 needFlushReg）；阈值达标后带着这些真实残余交付，不声明已关闭 open 合同或硬件通过。

## 仍未验证与残余范围

- 资料模式为 `derive`，启动时无独立文档：9 条 FC 中 7 条为 `inferred`、2 条为 `open`（FC-REDIR、FC-PROTOCOL-DOMAIN），无 `confirmed` 依据；本报告不声明硬件通过。
- 验证规格中 25 个 `gap` 矩阵单元（含 numLsElem 多元素/上限、120/96/56/36 的 flag/槽位映射、redirect/恢复/旧输出抑制、RAR release 窗口、Replay 反馈编码/hint 非法域/bank 映射、Uncache id 映射/异常位裁剪/容量满条件/迟到窗口、Top full/wake 等价与跨块取消、协议域容量/合法生产者、reset 初态/终态/异步混合/优先级）和 2 个 `na` 单元（perf 非功能 oracle）保持原状，未把缺口改成 PASS。
- 8 个 `deferred` 场景（S-VLQ-NUMLSELEM、S-REDIR-INFLIGHT、S-REDIR-RECOVER-NEW、S-REDIR-STALE-SUPPRESS、S-TOP-REDIR-CROSS、S-PDOMAIN-CAPACITY、S-PDOMAIN-ENQ-DOMAIN、S-CR-PRIORITY）未运行，仍标待测。
- 下一步：取得并登记独立接口/复位取消/RAR-RAW-Replay/Uncache 总线合同与版本标识后，重启任务重新 `inspect` 并按合同补做这些 gap 的合法激励与独立比较；在此之前保留现有 64 PASS（含 18 个随机节点与 14 个原生覆盖补测节点）与 8 组功能覆盖证据，不重复声称未测范围已通过。

```yaml
kind: stage_evidence
dut: LoadQueue
reviews:
  refine_tests:
    run: results/20261226T113518Z-27c75d56
    source: ut_project/docs/spec/verification/LoadQueue.md
    observation: 当前完整运行 64 PASS（27 个原 active 场景/API 节点 + 18 个随机节点 + 5 selftest + 14 个原生覆盖补测节点），manifest functional_groups=8，8 个正式功能覆盖组全部 100% 命中且 collection_complete；41 个 planned 矩阵单元均在 cases.json 的 call comparisons 中通过 ut_check 实际比较；覆盖补测节点已补齐其比较单元对应的 scenario 标记，所有比较均落在本节点 scenario 下的 planned 单元；单 bit 恢复位翻转等 selftest 在指定比较点被 ScoreboardMismatch 拒绝，completion ledger 在缺失完成义务时抛出 CompletionError；自检未被计入功能覆盖。
    next_action: 保留 25 个 gap 与 2 个 na 矩阵单元及 8 个 deferred 场景的未验证状态；补充独立接口/复位取消/总线/反馈编码合同后重启任务 inspect 并补测，不将缺口或 inferred/open 要求标为 PASS。
  review:
    run: results/20261226T113518Z-27c75d56
    source: ut_project/docs/spec/design/LoadQueue.md
    observation: 当前全量 results/20261226T113518Z-27c75d56 为 64 PASS、0 FAIL/ERROR/XPASS/UNCERTAIN，full_selection=true，build_id=7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3；设计规格 9 FC/9 CK 分属 6 FG，验证规格 48 场景、68 矩阵单元（41 planned/25 gap/2 na；gap 单元均归属 deferred 场景），41 个 planned 单元均有当前节点 call 阶段 ut_check 实际比较且全部 PASS；8 个正式功能覆盖组（含 top_glue_signals）全部 100% 命中且 collection_complete；原生覆盖 line 32367/32429=99.81%、branch 2156/2190=98.45%、toggle 69206/71127=97.30%，line_coverage 审阅 2017 个零点均已处置（line 2 justified+60 optional，branch 33 justified+1 optional，toggle 357 justified+1564 optional），阈值全部达成；33 个静态候选保持 unconfirmed 并已对齐当前 run；无失败 CASE，docs/bugs/open 为空。
    next_action: 保留 25 个 gap 矩阵单元、2 个 na 单元与 8 个 deferred 场景（含 FC-REDIR/FC-PROTOCOL-DOMAIN open、7 条 inferred FC 及 7 个 OBS 缺口）为未验证状态；需补充独立接口/复位取消/RAR-RAW-Replay/Uncache 总线合同与版本标识后重启 inspect 再补测，当前不声明硬件通过。
  random:
    source: ut_project/docs/spec/verification/LoadQueue.md
    observation: 18 个 active 场景在 ut_project/tests/test_random_scenarios.py 中以 @pytest.mark.random 在真实 LoadQueue DUT 上以任务 seed
      751385 执行；当前全量 results/20261226T113518Z-27c75d56 共 64 PASS（46 个非随机节点 + 18 个随机节点），18 个随机节点的 roles=random、scenario 标记与 declared_native_seed=751385
      均与 requested_seed 一致，且均通过 ut_check 比较既有矩阵单元；独立预期来自输入侧 RarLedger/地址年龄模型/expected_replay_view/expected_uncache_req 等，不读取
      DUT 输出生成期望。
    next_action: 保留 8 个 deferred 场景与既有 gap 矩阵单元；取得独立接口/复位取消/反馈编码/总线合同后重启 inspect 再评估随机补测；不将 inferred/open 要求或未测范围标为 PASS。
    strategies:
    - scenario: S-VLQ-SINGLE
      status: not-applicable
      reason: 单笔合法 enq 只有一条固定完成路径，robIdx 等字段不进入完成输出判据；定向节点已覆盖该结果域，随机不增加输入/历史/组合空间。
    - scenario: S-VLQ-MULTI8
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_vlq_multi8
    - scenario: S-VLQ-CONTIG
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_vlq_contig
    - scenario: S-VLQ-NUMLSELEM
      status: not-applicable
      reason: deferred：numLsElem 合法域与多元素完成粒度无独立合同（OBS-ENQ-NUM-LSELEM），不能构造合法随机激励。
    - scenario: S-VLQ-WRAP120
      status: not-applicable
      reason: 120 非 2 的幂回绕边界需定向序列才能到达；随机样本在有限窗口内难以命中 119→0，且不增加守恒不变式之外的可区分组合。
    - scenario: S-REDIR-INFLIGHT
      status: not-applicable
      reason: deferred：FC-REDIR open，缺独立复位/取消合同，无法定义合法随机激励与终态判据。
    - scenario: S-REDIR-RECOVER-NEW
      status: not-applicable
      reason: deferred：多拍恢复拍数与终止状态未确认，无法定义合法随机恢复序列。
    - scenario: S-REDIR-STALE-SUPPRESS
      status: not-applicable
      reason: deferred：旧输出抑制规则与观察窗口未确认，不能随机扩大非法域。
    - scenario: S-RAR-RECORD-QUERY-HIT
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_rar_record_query_hit
    - scenario: S-RAR-RELEASE-RECLAIM
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_rar_release_reclaim
    - scenario: S-RAR-MULTIQUERY
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_rar_multiquery
    - scenario: S-RAR-WRAP96
      status: not-applicable
      reason: 96 槽回绕边界需定向推进才能命中；随机样本不增加回绕后陈旧命中判据的区分性。
    - scenario: S-RAW-CONFLICT-ROLLBACK
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_raw_conflict_rollback
    - scenario: S-RAW-NONCONFLICT
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_raw_nonconflict
    - scenario: S-RAW-UNREADY
      status: not-applicable
      reason: 单一未就绪布尔条件只有 no-pulse 结果域；定向已覆盖目标与无关查询，随机地址/索引不产生新可判定结果。
    - scenario: S-RAW-WRAP56
      status: not-applicable
      reason: 56 槽回绕边界需定向推进；随机样本不增加回绕一致性判据的区分性。
    - scenario: S-REPLAY-ALLOC-EMIT
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_replay_alloc_emit
    - scenario: S-REPLAY-BACKPRESSURE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_replay_backpressure
    - scenario: S-REPLAY-FEEDBACK-RELEASE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_replay_feedback_release
    - scenario: S-REPLAY-HINT-WAKEUP
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_replay_hint_wakeup
    - scenario: S-REPLAY-WRAP36
      status: not-applicable
      reason: 36 槽（3×12）回绕与容量边界需定向分配/释放序列；随机样本不增加槽位守恒判据。
    - scenario: S-UNCACHE-REQ-RESP
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_uncache_req_resp
    - scenario: S-UNCACHE-ERROR
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_uncache_error
    - scenario: S-UNCACHE-BYPASS
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_uncache_bypass
    - scenario: S-UNCACHE-CAPACITY16
      status: not-applicable
      reason: 16 项容量满/释放/复用边界需定向填满；随机样本不增加容量守恒判据的区分性。
    - scenario: S-UNCACHE-LATE-ORDER
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_uncache_late_order
    - scenario: S-TOP-SHARED-LDIN
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_top_shared_ldin
    - scenario: S-TOP-CONCURRENT
      status: not-applicable
      reason: 五子块固定并发调度已由定向节点覆盖；跨块随机交织需要已确认的时序窗口与完整合并独立账本，当前判别点是并发窗口而非单块字段取值，随机不新增已确认判据。
    - scenario: S-TOP-REDIR-CROSS
      status: not-applicable
      reason: deferred：跨块取消残留缺独立复位/取消合同，无法定义合法随机激励。
    - scenario: S-PDOMAIN-CAPACITY
      status: not-applicable
      reason: deferred：缺容量/ready 端口与合法生产者合同（OBS-CAPACITY-READY），不能构造随机反压场景。
    - scenario: S-PDOMAIN-ENQ-DOMAIN
      status: not-applicable
      reason: deferred：合法生产者域与未导出观察域未确认，不能扩大随机激励。
    - scenario: S-CR-RESET-IDLE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_cr_reset_idle
    - scenario: S-CR-RESET-INFLIGHT
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_cr_reset_inflight
    - scenario: S-CR-PRIORITY
      status: not-applicable
      reason: deferred：reset 与 redirect 优先级合同未确认（OBS-RESET-STATE），无法构造合法随机竞争。
    - scenario: S-VLQ-WRAP-MAP
      status: not-applicable
      reason: deferred：119→0 flag/value 回绕映射缺独立接口合同（OBS-LQIDX-WRAP），无法定义合法随机判据。
    - scenario: S-RAR-RELEASE-WINDOW
      status: not-applicable
      reason: deferred：RAR release/ldWbPtr 合法生产窗口与回写时机未确认，无法构造合法随机窗口。
    - scenario: S-RAR-WRAP-MAP
      status: not-applicable
      reason: deferred：96 项槽位/flag 回绕映射缺独立接口合同（OBS-LQIDX-WRAP）。
    - scenario: S-RAW-WRAP-MAP
      status: not-applicable
      reason: deferred：56 项槽位/flag 回绕映射缺独立接口合同（OBS-LQIDX-WRAP）。
    - scenario: S-REPLAY-FEEDBACK-ENCODE
      status: not-applicable
      reason: deferred：cause/need_rep/credit returned 合法反馈编码未确认，无法随机生成合法反馈。
    - scenario: S-REPLAY-HINT-ILLEGAL-GUARD
      status: not-applicable
      reason: deferred：hint/wakeup 生产者合法域与无效值处置未确认，不能随机扩大非法域。
    - scenario: S-REPLAY-BANK-MAP
      status: not-applicable
      reason: deferred：3 bank×12 槽位/年龄选择映射与 specialMode 边界未确认。
    - scenario: S-UNCACHE-ID-MAP
      status: not-applicable
      reason: deferred：req id/mid/sid/resp id 关联映射缺总线协议合同（OBS-UNCACHE-ID）。
    - scenario: S-UNCACHE-EXC-VEC-GAP
      status: not-applicable
      reason: deferred：未导出异常位与消费者裁剪边界缺消费者合同（OBS-EXCEPTION-VEC）。
    - scenario: S-UNCACHE-CAP-FULL
      status: not-applicable
      reason: deferred：满/容量不足合法生产者域与公开响应缺独立接口合同（OBS-CAPACITY-READY）。
    - scenario: S-UNCACHE-LATE-ORDER-GAP
      status: not-applicable
      reason: deferred：外部总线乱序/迟到合法窗口未确认，无法随机构造合法迟到序列。
    - scenario: S-TOP-FULL-WAKE-EQUIV
      status: not-applicable
      reason: deferred：RAR/RAW full→Replay 与 Uncache wake→Replay 内部连线等价性缺独立顶层组合合同。
    - scenario: S-CR-RESET-IDLE-STATE
      status: not-applicable
      reason: deferred：OBS-RESET-STATE 复位后精确初态与生效沿合同未确认，无法构造合法随机初态判据。
    - scenario: S-CR-RESET-INFLIGHT-GAP
      status: not-applicable
      reason: deferred：OBS-RESET-STATE 在途复位终态与混合异步块初态无独立合同，无法构造合法随机判据。
  line_coverage:
    run: results/20261226T113518Z-27c75d56
    source: ut_project/docs/spec/design/LoadQueue.md
    observation: 'Current full run results/20261226T113518Z-27c75d56 has 64 PASS (full_selection) and adds 8 legal payload/port
      sweep tests in ut_project/tests/test_payload_toggle_sweeps.py. Actual counts: line 32367/32429=99.81% (threshold met), toggle
      69206/71127=97.30% (threshold met), branch 2156/2190=98.45%. All 2017 zero points are dispositioned: line 2 justified +
      60 optional, branch 33 justified + 1 optional, toggle 357 justified + 1564 optional; no gap/unreviewed points. Justified
      zeros are structural constants (uncache cmd/data tie-offs, upper/constant width bits, replay worst-case zero exception vectors,
      initial-block one-shot branches, unreachable state3 arm, wrapper finish). Optional zeros cite project basis in design/verification
      specs (perf diagnostic observation; open FC-REDIR/FC-VLQ-ALLOC/FC-RAW/FC-RAR/FC-REPLAY/FC-UNCACHE contracts; internal freelist/arbitration
      timing).'
    next_action: Retain the open/deferred specification residuals (FC-REDIR, FC-VLQ-ALLOC, FC-RAW, FC-RAR, FC-REPLAY, FC-UNCACHE,
      FC-PROTOCOL-DOMAIN) with their existing gap/open status; obtain independent interface, reset-cancel, bus and feedback contracts
      before expanding mandatory scenarios. Do not treat justified/optional coverage dispositions or this stage closure as hardware
      pass.
    uncovered:
    - metric: branch
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/AgeDetector_36.sv
      line: 1010
      group:
        scope: source-line
      status: justified
      reason: 'Generated one-shot register-initialization initial-block branch (ENABLE_INITIAL_REG_): the complementary arm (reset
        deasserted at time-0 initialization) is unreachable in this harness, which holds reset during time-0 init; functional
        reset behavior is exercised through the async reset always blocks and reset tests (FC-CLOCK-RESET).'
    - metric: branch
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList.sv
      line: 2629
      group:
        scope: source-line
      status: justified
      reason: 'Generated one-shot register-initialization initial-block branch (ENABLE_INITIAL_REG_): the complementary arm (reset
        deasserted at time-0 initialization) is unreachable in this harness, which holds reset during time-0 init; functional
        reset behavior is exercised through the async reset always blocks and reset tests (FC-CLOCK-RESET).'
    - metric: branch
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_1.sv
      line: 1562
      group:
        scope: source-line
      status: justified
      reason: 'Generated one-shot register-initialization initial-block branch (ENABLE_INITIAL_REG_): the complementary arm (reset
        deasserted at time-0 initialization) is unreachable in this harness, which holds reset during time-0 init; functional
        reset behavior is exercised through the async reset always blocks and reset tests (FC-CLOCK-RESET).'
    - metric: branch
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_2.sv
      line: 1008
      group:
        scope: source-line
      status: justified
      reason: 'Generated one-shot register-initialization initial-block branch (ENABLE_INITIAL_REG_): the complementary arm (reset
        deasserted at time-0 initialization) is unreachable in this harness, which holds reset during time-0 init; functional
        reset behavior is exercised through the async reset always blocks and reset tests (FC-CLOCK-RESET).'
    - metric: branch
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_3.sv
      line: 546
      group:
        scope: source-line
      status: justified
      reason: 'Generated one-shot register-initialization initial-block branch (ENABLE_INITIAL_REG_): the complementary arm (reset
        deasserted at time-0 initialization) is unreachable in this harness, which holds reset during time-0 init; functional
        reset behavior is exercised through the async reset always blocks and reset tests (FC-CLOCK-RESET).'
    - metric: branch
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/DelayNWithValid.sv
      line: 94
      group:
        scope: source-line
      status: justified
      reason: 'Generated one-shot register-initialization initial-block branch (ENABLE_INITIAL_REG_): the complementary arm (reset
        deasserted at time-0 initialization) is unreachable in this harness, which holds reset during time-0 init; functional
        reset behavior is exercised through the async reset always blocks and reset tests (FC-CLOCK-RESET).'
    - metric: branch
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/DelayNWithValid_158.sv
      line: 108
      group:
        scope: source-line
      status: justified
      reason: 'Generated one-shot register-initialization initial-block branch (ENABLE_INITIAL_REG_): the complementary arm (reset
        deasserted at time-0 initialization) is unreachable in this harness, which holds reset during time-0 init; functional
        reset behavior is exercised through the async reset always blocks and reset tests (FC-CLOCK-RESET).'
    - metric: branch
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/DelayNWithValid_159.sv
      line: 94
      group:
        scope: source-line
      status: justified
      reason: 'Generated one-shot register-initialization initial-block branch (ENABLE_INITIAL_REG_): the complementary arm (reset
        deasserted at time-0 initialization) is unreachable in this harness, which holds reset during time-0 init; functional
        reset behavior is exercised through the async reset always blocks and reset tests (FC-CLOCK-RESET).'
    - metric: branch
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/FastArbiter_2.sv
      line: 260
      group:
        scope: source-line
      status: justified
      reason: 'Generated one-shot register-initialization initial-block branch (ENABLE_INITIAL_REG_): the complementary arm (reset
        deasserted at time-0 initialization) is unreachable in this harness, which holds reset during time-0 init; functional
        reset behavior is exercised through the async reset always blocks and reset tests (FC-CLOCK-RESET).'
    - metric: branch
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 11011
      group:
        scope: source-line
      status: justified
      reason: 'Generated one-shot register-initialization initial-block branch (ENABLE_INITIAL_REG_): the complementary arm (reset
        deasserted at time-0 initialization) is unreachable in this harness, which holds reset during time-0 init; functional
        reset behavior is exercised through the async reset always blocks and reset tests (FC-CLOCK-RESET).'
    - metric: branch
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 18378
      group:
        scope: source-line
      status: justified
      reason: 'Generated one-shot register-initialization initial-block branch (ENABLE_INITIAL_REG_): the complementary arm (reset
        deasserted at time-0 initialization) is unreachable in this harness, which holds reset during time-0 init; functional
        reset behavior is exercised through the async reset always blocks and reset tests (FC-CLOCK-RESET).'
    - metric: branch
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 22939
      group:
        scope: source-line
      status: justified
      reason: 'Generated one-shot register-initialization initial-block branch (ENABLE_INITIAL_REG_): the complementary arm (reset
        deasserted at time-0 initialization) is unreachable in this harness, which holds reset during time-0 init; functional
        reset behavior is exercised through the async reset always blocks and reset tests (FC-CLOCK-RESET).'
    - metric: branch
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueUncache.sv
      line: 3729
      group:
        scope: source-line
      status: justified
      reason: 'Generated one-shot register-initialization initial-block branch (ENABLE_INITIAL_REG_): the complementary arm (reset
        deasserted at time-0 initialization) is unreachable in this harness, which holds reset during time-0 init; functional
        reset behavior is exercised through the async reset always blocks and reset tests (FC-CLOCK-RESET).'
    - metric: branch
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/PipelineRegModule.sv
      line: 140
      group:
        scope: source-line
      status: justified
      reason: 'Generated one-shot register-initialization initial-block branch (ENABLE_INITIAL_REG_): the complementary arm (reset
        deasserted at time-0 initialization) is unreachable in this harness, which holds reset during time-0 init; functional
        reset behavior is exercised through the async reset always blocks and reset tests (FC-CLOCK-RESET).'
    - metric: branch
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/TwoLevelRRArbiter_1.sv
      line: 266
      group:
        scope: source-line
      status: justified
      reason: 'Generated one-shot register-initialization initial-block branch (ENABLE_INITIAL_REG_): the complementary arm (reset
        deasserted at time-0 initialization) is unreachable in this harness, which holds reset during time-0 init; functional
        reset behavior is exercised through the async reset always blocks and reset tests (FC-CLOCK-RESET).'
    - metric: branch
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry.sv
      line: 268
      group:
        scope: source-line
      status: optional
      reason: Remaining entries_0 state1 stall arm depends on internal arbiter/pipeline backpressure while entries_0 holds state1;
        external ready-low request hold is covered for other entry instances and by S-UNCACHE-REQ-RESP, while the per-entry arbitration
        timing belongs to the open FC-UNCACHE external bus contract (design LoadQueue.md:131); branch threshold is met after justified
        initial-arm exclusions.
    - metric: branch
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry.sv
      line: 278
      group:
        scope: source-line
      status: justified
      reason: 'Structurally unreachable: the state3 no-wakeup arm requires both req_nc and req_mmio to be zero, but legal uncache
        entries are gated by (mmio|nc) at s2_enqueue (LoadQueueUncache.sv:1288/1316/1344); with flush clear, state3 always wakes.'
    - metric: branch
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry.sv
      line: 423
      group:
        scope: source-line
      status: justified
      reason: 'Generated one-shot register-initialization initial-block branch (ENABLE_INITIAL_REG_): the complementary arm (reset
        deasserted at time-0 initialization) is unreachable in this harness, which holds reset during time-0 init; functional
        reset behavior is exercised through the async reset always blocks and reset tests (FC-CLOCK-RESET).'
    - metric: branch
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_1.sv
      line: 426
      group:
        scope: source-line
      status: justified
      reason: 'Generated one-shot register-initialization initial-block branch (ENABLE_INITIAL_REG_): the complementary arm (reset
        deasserted at time-0 initialization) is unreachable in this harness, which holds reset during time-0 init; functional
        reset behavior is exercised through the async reset always blocks and reset tests (FC-CLOCK-RESET).'
    - metric: branch
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_10.sv
      line: 426
      group:
        scope: source-line
      status: justified
      reason: 'Generated one-shot register-initialization initial-block branch (ENABLE_INITIAL_REG_): the complementary arm (reset
        deasserted at time-0 initialization) is unreachable in this harness, which holds reset during time-0 init; functional
        reset behavior is exercised through the async reset always blocks and reset tests (FC-CLOCK-RESET).'
    - metric: branch
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_11.sv
      line: 426
      group:
        scope: source-line
      status: justified
      reason: 'Generated one-shot register-initialization initial-block branch (ENABLE_INITIAL_REG_): the complementary arm (reset
        deasserted at time-0 initialization) is unreachable in this harness, which holds reset during time-0 init; functional
        reset behavior is exercised through the async reset always blocks and reset tests (FC-CLOCK-RESET).'
    - metric: branch
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_12.sv
      line: 426
      group:
        scope: source-line
      status: justified
      reason: 'Generated one-shot register-initialization initial-block branch (ENABLE_INITIAL_REG_): the complementary arm (reset
        deasserted at time-0 initialization) is unreachable in this harness, which holds reset during time-0 init; functional
        reset behavior is exercised through the async reset always blocks and reset tests (FC-CLOCK-RESET).'
    - metric: branch
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_13.sv
      line: 426
      group:
        scope: source-line
      status: justified
      reason: 'Generated one-shot register-initialization initial-block branch (ENABLE_INITIAL_REG_): the complementary arm (reset
        deasserted at time-0 initialization) is unreachable in this harness, which holds reset during time-0 init; functional
        reset behavior is exercised through the async reset always blocks and reset tests (FC-CLOCK-RESET).'
    - metric: branch
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_14.sv
      line: 426
      group:
        scope: source-line
      status: justified
      reason: 'Generated one-shot register-initialization initial-block branch (ENABLE_INITIAL_REG_): the complementary arm (reset
        deasserted at time-0 initialization) is unreachable in this harness, which holds reset during time-0 init; functional
        reset behavior is exercised through the async reset always blocks and reset tests (FC-CLOCK-RESET).'
    - metric: branch
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_15.sv
      line: 426
      group:
        scope: source-line
      status: justified
      reason: 'Generated one-shot register-initialization initial-block branch (ENABLE_INITIAL_REG_): the complementary arm (reset
        deasserted at time-0 initialization) is unreachable in this harness, which holds reset during time-0 init; functional
        reset behavior is exercised through the async reset always blocks and reset tests (FC-CLOCK-RESET).'
    - metric: branch
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_2.sv
      line: 426
      group:
        scope: source-line
      status: justified
      reason: 'Generated one-shot register-initialization initial-block branch (ENABLE_INITIAL_REG_): the complementary arm (reset
        deasserted at time-0 initialization) is unreachable in this harness, which holds reset during time-0 init; functional
        reset behavior is exercised through the async reset always blocks and reset tests (FC-CLOCK-RESET).'
    - metric: branch
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_3.sv
      line: 426
      group:
        scope: source-line
      status: justified
      reason: 'Generated one-shot register-initialization initial-block branch (ENABLE_INITIAL_REG_): the complementary arm (reset
        deasserted at time-0 initialization) is unreachable in this harness, which holds reset during time-0 init; functional
        reset behavior is exercised through the async reset always blocks and reset tests (FC-CLOCK-RESET).'
    - metric: branch
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_4.sv
      line: 426
      group:
        scope: source-line
      status: justified
      reason: 'Generated one-shot register-initialization initial-block branch (ENABLE_INITIAL_REG_): the complementary arm (reset
        deasserted at time-0 initialization) is unreachable in this harness, which holds reset during time-0 init; functional
        reset behavior is exercised through the async reset always blocks and reset tests (FC-CLOCK-RESET).'
    - metric: branch
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_5.sv
      line: 426
      group:
        scope: source-line
      status: justified
      reason: 'Generated one-shot register-initialization initial-block branch (ENABLE_INITIAL_REG_): the complementary arm (reset
        deasserted at time-0 initialization) is unreachable in this harness, which holds reset during time-0 init; functional
        reset behavior is exercised through the async reset always blocks and reset tests (FC-CLOCK-RESET).'
    - metric: branch
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_6.sv
      line: 426
      group:
        scope: source-line
      status: justified
      reason: 'Generated one-shot register-initialization initial-block branch (ENABLE_INITIAL_REG_): the complementary arm (reset
        deasserted at time-0 initialization) is unreachable in this harness, which holds reset during time-0 init; functional
        reset behavior is exercised through the async reset always blocks and reset tests (FC-CLOCK-RESET).'
    - metric: branch
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_7.sv
      line: 426
      group:
        scope: source-line
      status: justified
      reason: 'Generated one-shot register-initialization initial-block branch (ENABLE_INITIAL_REG_): the complementary arm (reset
        deasserted at time-0 initialization) is unreachable in this harness, which holds reset during time-0 init; functional
        reset behavior is exercised through the async reset always blocks and reset tests (FC-CLOCK-RESET).'
    - metric: branch
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_8.sv
      line: 426
      group:
        scope: source-line
      status: justified
      reason: 'Generated one-shot register-initialization initial-block branch (ENABLE_INITIAL_REG_): the complementary arm (reset
        deasserted at time-0 initialization) is unreachable in this harness, which holds reset during time-0 init; functional
        reset behavior is exercised through the async reset always blocks and reset tests (FC-CLOCK-RESET).'
    - metric: branch
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_9.sv
      line: 426
      group:
        scope: source-line
      status: justified
      reason: 'Generated one-shot register-initialization initial-block branch (ENABLE_INITIAL_REG_): the complementary arm (reset
        deasserted at time-0 initialization) is unreachable in this harness, which holds reset during time-0 init; functional
        reset behavior is exercised through the async reset always blocks and reset tests (FC-CLOCK-RESET).'
    - metric: branch
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 22906
      group:
        scope: source-line
      status: justified
      reason: 'Generated one-shot register-initialization initial-block branch (ENABLE_INITIAL_REG_): the complementary arm (reset
        deasserted at time-0 initialization) is unreachable in this harness, which holds reset during time-0 init; functional
        reset behavior is exercised through the async reset always blocks and reset tests (FC-CLOCK-RESET).'
    - metric: line
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList.sv
      line: 2555
      status: optional
      reason: 'Internal BitMapFreeList refill-window priority arms (allocateWindow_0..5 x refillReq_0/1/2 combinations): design
        spec treats these free lists as capacity bookkeeping (LoadQueue.md:111-114) and the verification matrix requires functional
        allocation/release/reclaim/wrap behavior, not every internal multi-window refill schedule; line metric meets 99%.'
    - metric: line
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList.sv
      line: 2556
      status: optional
      reason: 'Internal BitMapFreeList refill-window priority arms (allocateWindow_0..5 x refillReq_0/1/2 combinations): design
        spec treats these free lists as capacity bookkeeping (LoadQueue.md:111-114) and the verification matrix requires functional
        allocation/release/reclaim/wrap behavior, not every internal multi-window refill schedule; line metric meets 99%.'
    - metric: line
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList.sv
      line: 2557
      status: optional
      reason: 'Internal BitMapFreeList refill-window priority arms (allocateWindow_0..5 x refillReq_0/1/2 combinations): design
        spec treats these free lists as capacity bookkeeping (LoadQueue.md:111-114) and the verification matrix requires functional
        allocation/release/reclaim/wrap behavior, not every internal multi-window refill schedule; line metric meets 99%.'
    - metric: line
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList.sv
      line: 2558
      status: optional
      reason: 'Internal BitMapFreeList refill-window priority arms (allocateWindow_0..5 x refillReq_0/1/2 combinations): design
        spec treats these free lists as capacity bookkeeping (LoadQueue.md:111-114) and the verification matrix requires functional
        allocation/release/reclaim/wrap behavior, not every internal multi-window refill schedule; line metric meets 99%.'
    - metric: line
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList.sv
      line: 2561
      status: optional
      reason: 'Internal BitMapFreeList refill-window priority arms (allocateWindow_0..5 x refillReq_0/1/2 combinations): design
        spec treats these free lists as capacity bookkeeping (LoadQueue.md:111-114) and the verification matrix requires functional
        allocation/release/reclaim/wrap behavior, not every internal multi-window refill schedule; line metric meets 99%.'
    - metric: line
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList.sv
      line: 2562
      status: optional
      reason: 'Internal BitMapFreeList refill-window priority arms (allocateWindow_0..5 x refillReq_0/1/2 combinations): design
        spec treats these free lists as capacity bookkeeping (LoadQueue.md:111-114) and the verification matrix requires functional
        allocation/release/reclaim/wrap behavior, not every internal multi-window refill schedule; line metric meets 99%.'
    - metric: line
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList.sv
      line: 2569
      status: optional
      reason: 'Internal BitMapFreeList refill-window priority arms (allocateWindow_0..5 x refillReq_0/1/2 combinations): design
        spec treats these free lists as capacity bookkeeping (LoadQueue.md:111-114) and the verification matrix requires functional
        allocation/release/reclaim/wrap behavior, not every internal multi-window refill schedule; line metric meets 99%.'
    - metric: line
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList.sv
      line: 2570
      status: optional
      reason: 'Internal BitMapFreeList refill-window priority arms (allocateWindow_0..5 x refillReq_0/1/2 combinations): design
        spec treats these free lists as capacity bookkeeping (LoadQueue.md:111-114) and the verification matrix requires functional
        allocation/release/reclaim/wrap behavior, not every internal multi-window refill schedule; line metric meets 99%.'
    - metric: line
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList.sv
      line: 2573
      status: optional
      reason: 'Internal BitMapFreeList refill-window priority arms (allocateWindow_0..5 x refillReq_0/1/2 combinations): design
        spec treats these free lists as capacity bookkeeping (LoadQueue.md:111-114) and the verification matrix requires functional
        allocation/release/reclaim/wrap behavior, not every internal multi-window refill schedule; line metric meets 99%.'
    - metric: line
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList.sv
      line: 2574
      status: optional
      reason: 'Internal BitMapFreeList refill-window priority arms (allocateWindow_0..5 x refillReq_0/1/2 combinations): design
        spec treats these free lists as capacity bookkeeping (LoadQueue.md:111-114) and the verification matrix requires functional
        allocation/release/reclaim/wrap behavior, not every internal multi-window refill schedule; line metric meets 99%.'
    - metric: line
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList.sv
      line: 2575
      status: optional
      reason: 'Internal BitMapFreeList refill-window priority arms (allocateWindow_0..5 x refillReq_0/1/2 combinations): design
        spec treats these free lists as capacity bookkeeping (LoadQueue.md:111-114) and the verification matrix requires functional
        allocation/release/reclaim/wrap behavior, not every internal multi-window refill schedule; line metric meets 99%.'
    - metric: line
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList.sv
      line: 2576
      status: optional
      reason: 'Internal BitMapFreeList refill-window priority arms (allocateWindow_0..5 x refillReq_0/1/2 combinations): design
        spec treats these free lists as capacity bookkeeping (LoadQueue.md:111-114) and the verification matrix requires functional
        allocation/release/reclaim/wrap behavior, not every internal multi-window refill schedule; line metric meets 99%.'
    - metric: line
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList.sv
      line: 2579
      status: optional
      reason: 'Internal BitMapFreeList refill-window priority arms (allocateWindow_0..5 x refillReq_0/1/2 combinations): design
        spec treats these free lists as capacity bookkeeping (LoadQueue.md:111-114) and the verification matrix requires functional
        allocation/release/reclaim/wrap behavior, not every internal multi-window refill schedule; line metric meets 99%.'
    - metric: line
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList.sv
      line: 2580
      status: optional
      reason: 'Internal BitMapFreeList refill-window priority arms (allocateWindow_0..5 x refillReq_0/1/2 combinations): design
        spec treats these free lists as capacity bookkeeping (LoadQueue.md:111-114) and the verification matrix requires functional
        allocation/release/reclaim/wrap behavior, not every internal multi-window refill schedule; line metric meets 99%.'
    - metric: line
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList.sv
      line: 2587
      status: optional
      reason: 'Internal BitMapFreeList refill-window priority arms (allocateWindow_0..5 x refillReq_0/1/2 combinations): design
        spec treats these free lists as capacity bookkeeping (LoadQueue.md:111-114) and the verification matrix requires functional
        allocation/release/reclaim/wrap behavior, not every internal multi-window refill schedule; line metric meets 99%.'
    - metric: line
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList.sv
      line: 2588
      status: optional
      reason: 'Internal BitMapFreeList refill-window priority arms (allocateWindow_0..5 x refillReq_0/1/2 combinations): design
        spec treats these free lists as capacity bookkeeping (LoadQueue.md:111-114) and the verification matrix requires functional
        allocation/release/reclaim/wrap behavior, not every internal multi-window refill schedule; line metric meets 99%.'
    - metric: line
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_1.sv
      line: 1312
      status: optional
      reason: 'Internal BitMapFreeList refill-window priority arms (allocateWindow_0..5 x refillReq_0/1/2 combinations): design
        spec treats these free lists as capacity bookkeeping (LoadQueue.md:111-114) and the verification matrix requires functional
        allocation/release/reclaim/wrap behavior, not every internal multi-window refill schedule; line metric meets 99%.'
    - metric: line
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_1.sv
      line: 1313
      status: optional
      reason: 'Internal BitMapFreeList refill-window priority arms (allocateWindow_0..5 x refillReq_0/1/2 combinations): design
        spec treats these free lists as capacity bookkeeping (LoadQueue.md:111-114) and the verification matrix requires functional
        allocation/release/reclaim/wrap behavior, not every internal multi-window refill schedule; line metric meets 99%.'
    - metric: line
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_1.sv
      line: 1314
      status: optional
      reason: 'Internal BitMapFreeList refill-window priority arms (allocateWindow_0..5 x refillReq_0/1/2 combinations): design
        spec treats these free lists as capacity bookkeeping (LoadQueue.md:111-114) and the verification matrix requires functional
        allocation/release/reclaim/wrap behavior, not every internal multi-window refill schedule; line metric meets 99%.'
    - metric: line
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_1.sv
      line: 1315
      status: optional
      reason: 'Internal BitMapFreeList refill-window priority arms (allocateWindow_0..5 x refillReq_0/1/2 combinations): design
        spec treats these free lists as capacity bookkeeping (LoadQueue.md:111-114) and the verification matrix requires functional
        allocation/release/reclaim/wrap behavior, not every internal multi-window refill schedule; line metric meets 99%.'
    - metric: line
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_1.sv
      line: 1318
      status: optional
      reason: 'Internal BitMapFreeList refill-window priority arms (allocateWindow_0..5 x refillReq_0/1/2 combinations): design
        spec treats these free lists as capacity bookkeeping (LoadQueue.md:111-114) and the verification matrix requires functional
        allocation/release/reclaim/wrap behavior, not every internal multi-window refill schedule; line metric meets 99%.'
    - metric: line
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_1.sv
      line: 1319
      status: optional
      reason: 'Internal BitMapFreeList refill-window priority arms (allocateWindow_0..5 x refillReq_0/1/2 combinations): design
        spec treats these free lists as capacity bookkeeping (LoadQueue.md:111-114) and the verification matrix requires functional
        allocation/release/reclaim/wrap behavior, not every internal multi-window refill schedule; line metric meets 99%.'
    - metric: line
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_1.sv
      line: 1326
      status: optional
      reason: 'Internal BitMapFreeList refill-window priority arms (allocateWindow_0..5 x refillReq_0/1/2 combinations): design
        spec treats these free lists as capacity bookkeeping (LoadQueue.md:111-114) and the verification matrix requires functional
        allocation/release/reclaim/wrap behavior, not every internal multi-window refill schedule; line metric meets 99%.'
    - metric: line
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_1.sv
      line: 1327
      status: optional
      reason: 'Internal BitMapFreeList refill-window priority arms (allocateWindow_0..5 x refillReq_0/1/2 combinations): design
        spec treats these free lists as capacity bookkeeping (LoadQueue.md:111-114) and the verification matrix requires functional
        allocation/release/reclaim/wrap behavior, not every internal multi-window refill schedule; line metric meets 99%.'
    - metric: line
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_1.sv
      line: 1330
      status: optional
      reason: 'Internal BitMapFreeList refill-window priority arms (allocateWindow_0..5 x refillReq_0/1/2 combinations): design
        spec treats these free lists as capacity bookkeeping (LoadQueue.md:111-114) and the verification matrix requires functional
        allocation/release/reclaim/wrap behavior, not every internal multi-window refill schedule; line metric meets 99%.'
    - metric: line
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_1.sv
      line: 1331
      status: optional
      reason: 'Internal BitMapFreeList refill-window priority arms (allocateWindow_0..5 x refillReq_0/1/2 combinations): design
        spec treats these free lists as capacity bookkeeping (LoadQueue.md:111-114) and the verification matrix requires functional
        allocation/release/reclaim/wrap behavior, not every internal multi-window refill schedule; line metric meets 99%.'
    - metric: line
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_1.sv
      line: 1336
      status: optional
      reason: 'Internal BitMapFreeList refill-window priority arms (allocateWindow_0..5 x refillReq_0/1/2 combinations): design
        spec treats these free lists as capacity bookkeeping (LoadQueue.md:111-114) and the verification matrix requires functional
        allocation/release/reclaim/wrap behavior, not every internal multi-window refill schedule; line metric meets 99%.'
    - metric: line
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_1.sv
      line: 1337
      status: optional
      reason: 'Internal BitMapFreeList refill-window priority arms (allocateWindow_0..5 x refillReq_0/1/2 combinations): design
        spec treats these free lists as capacity bookkeeping (LoadQueue.md:111-114) and the verification matrix requires functional
        allocation/release/reclaim/wrap behavior, not every internal multi-window refill schedule; line metric meets 99%.'
    - metric: line
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_1.sv
      line: 1338
      status: optional
      reason: 'Internal BitMapFreeList refill-window priority arms (allocateWindow_0..5 x refillReq_0/1/2 combinations): design
        spec treats these free lists as capacity bookkeeping (LoadQueue.md:111-114) and the verification matrix requires functional
        allocation/release/reclaim/wrap behavior, not every internal multi-window refill schedule; line metric meets 99%.'
    - metric: line
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_1.sv
      line: 1339
      status: optional
      reason: 'Internal BitMapFreeList refill-window priority arms (allocateWindow_0..5 x refillReq_0/1/2 combinations): design
        spec treats these free lists as capacity bookkeeping (LoadQueue.md:111-114) and the verification matrix requires functional
        allocation/release/reclaim/wrap behavior, not every internal multi-window refill schedule; line metric meets 99%.'
    - metric: line
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_1.sv
      line: 1342
      status: optional
      reason: 'Internal BitMapFreeList refill-window priority arms (allocateWindow_0..5 x refillReq_0/1/2 combinations): design
        spec treats these free lists as capacity bookkeeping (LoadQueue.md:111-114) and the verification matrix requires functional
        allocation/release/reclaim/wrap behavior, not every internal multi-window refill schedule; line metric meets 99%.'
    - metric: line
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_1.sv
      line: 1343
      status: optional
      reason: 'Internal BitMapFreeList refill-window priority arms (allocateWindow_0..5 x refillReq_0/1/2 combinations): design
        spec treats these free lists as capacity bookkeeping (LoadQueue.md:111-114) and the verification matrix requires functional
        allocation/release/reclaim/wrap behavior, not every internal multi-window refill schedule; line metric meets 99%.'
    - metric: line
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_1.sv
      line: 1344
      status: optional
      reason: 'Internal BitMapFreeList refill-window priority arms (allocateWindow_0..5 x refillReq_0/1/2 combinations): design
        spec treats these free lists as capacity bookkeeping (LoadQueue.md:111-114) and the verification matrix requires functional
        allocation/release/reclaim/wrap behavior, not every internal multi-window refill schedule; line metric meets 99%.'
    - metric: line
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_1.sv
      line: 1345
      status: optional
      reason: 'Internal BitMapFreeList refill-window priority arms (allocateWindow_0..5 x refillReq_0/1/2 combinations): design
        spec treats these free lists as capacity bookkeeping (LoadQueue.md:111-114) and the verification matrix requires functional
        allocation/release/reclaim/wrap behavior, not every internal multi-window refill schedule; line metric meets 99%.'
    - metric: line
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_2.sv
      line: 818
      status: optional
      reason: 'Internal BitMapFreeList refill-window priority arms (allocateWindow_0..5 x refillReq_0/1/2 combinations): design
        spec treats these free lists as capacity bookkeeping (LoadQueue.md:111-114) and the verification matrix requires functional
        allocation/release/reclaim/wrap behavior, not every internal multi-window refill schedule; line metric meets 99%.'
    - metric: line
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_2.sv
      line: 819
      status: optional
      reason: 'Internal BitMapFreeList refill-window priority arms (allocateWindow_0..5 x refillReq_0/1/2 combinations): design
        spec treats these free lists as capacity bookkeeping (LoadQueue.md:111-114) and the verification matrix requires functional
        allocation/release/reclaim/wrap behavior, not every internal multi-window refill schedule; line metric meets 99%.'
    - metric: line
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_2.sv
      line: 820
      status: optional
      reason: 'Internal BitMapFreeList refill-window priority arms (allocateWindow_0..5 x refillReq_0/1/2 combinations): design
        spec treats these free lists as capacity bookkeeping (LoadQueue.md:111-114) and the verification matrix requires functional
        allocation/release/reclaim/wrap behavior, not every internal multi-window refill schedule; line metric meets 99%.'
    - metric: line
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_2.sv
      line: 821
      status: optional
      reason: 'Internal BitMapFreeList refill-window priority arms (allocateWindow_0..5 x refillReq_0/1/2 combinations): design
        spec treats these free lists as capacity bookkeeping (LoadQueue.md:111-114) and the verification matrix requires functional
        allocation/release/reclaim/wrap behavior, not every internal multi-window refill schedule; line metric meets 99%.'
    - metric: line
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_2.sv
      line: 824
      status: optional
      reason: 'Internal BitMapFreeList refill-window priority arms (allocateWindow_0..5 x refillReq_0/1/2 combinations): design
        spec treats these free lists as capacity bookkeeping (LoadQueue.md:111-114) and the verification matrix requires functional
        allocation/release/reclaim/wrap behavior, not every internal multi-window refill schedule; line metric meets 99%.'
    - metric: line
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_2.sv
      line: 825
      status: optional
      reason: 'Internal BitMapFreeList refill-window priority arms (allocateWindow_0..5 x refillReq_0/1/2 combinations): design
        spec treats these free lists as capacity bookkeeping (LoadQueue.md:111-114) and the verification matrix requires functional
        allocation/release/reclaim/wrap behavior, not every internal multi-window refill schedule; line metric meets 99%.'
    - metric: line
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_2.sv
      line: 832
      status: optional
      reason: 'Internal BitMapFreeList refill-window priority arms (allocateWindow_0..5 x refillReq_0/1/2 combinations): design
        spec treats these free lists as capacity bookkeeping (LoadQueue.md:111-114) and the verification matrix requires functional
        allocation/release/reclaim/wrap behavior, not every internal multi-window refill schedule; line metric meets 99%.'
    - metric: line
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_2.sv
      line: 833
      status: optional
      reason: 'Internal BitMapFreeList refill-window priority arms (allocateWindow_0..5 x refillReq_0/1/2 combinations): design
        spec treats these free lists as capacity bookkeeping (LoadQueue.md:111-114) and the verification matrix requires functional
        allocation/release/reclaim/wrap behavior, not every internal multi-window refill schedule; line metric meets 99%.'
    - metric: line
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_2.sv
      line: 836
      status: optional
      reason: 'Internal BitMapFreeList refill-window priority arms (allocateWindow_0..5 x refillReq_0/1/2 combinations): design
        spec treats these free lists as capacity bookkeeping (LoadQueue.md:111-114) and the verification matrix requires functional
        allocation/release/reclaim/wrap behavior, not every internal multi-window refill schedule; line metric meets 99%.'
    - metric: line
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_2.sv
      line: 837
      status: optional
      reason: 'Internal BitMapFreeList refill-window priority arms (allocateWindow_0..5 x refillReq_0/1/2 combinations): design
        spec treats these free lists as capacity bookkeeping (LoadQueue.md:111-114) and the verification matrix requires functional
        allocation/release/reclaim/wrap behavior, not every internal multi-window refill schedule; line metric meets 99%.'
    - metric: line
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_2.sv
      line: 838
      status: optional
      reason: 'Internal BitMapFreeList refill-window priority arms (allocateWindow_0..5 x refillReq_0/1/2 combinations): design
        spec treats these free lists as capacity bookkeeping (LoadQueue.md:111-114) and the verification matrix requires functional
        allocation/release/reclaim/wrap behavior, not every internal multi-window refill schedule; line metric meets 99%.'
    - metric: line
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_2.sv
      line: 839
      status: optional
      reason: 'Internal BitMapFreeList refill-window priority arms (allocateWindow_0..5 x refillReq_0/1/2 combinations): design
        spec treats these free lists as capacity bookkeeping (LoadQueue.md:111-114) and the verification matrix requires functional
        allocation/release/reclaim/wrap behavior, not every internal multi-window refill schedule; line metric meets 99%.'
    - metric: line
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_2.sv
      line: 842
      status: optional
      reason: 'Internal BitMapFreeList refill-window priority arms (allocateWindow_0..5 x refillReq_0/1/2 combinations): design
        spec treats these free lists as capacity bookkeeping (LoadQueue.md:111-114) and the verification matrix requires functional
        allocation/release/reclaim/wrap behavior, not every internal multi-window refill schedule; line metric meets 99%.'
    - metric: line
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_2.sv
      line: 843
      status: optional
      reason: 'Internal BitMapFreeList refill-window priority arms (allocateWindow_0..5 x refillReq_0/1/2 combinations): design
        spec treats these free lists as capacity bookkeeping (LoadQueue.md:111-114) and the verification matrix requires functional
        allocation/release/reclaim/wrap behavior, not every internal multi-window refill schedule; line metric meets 99%.'
    - metric: line
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_2.sv
      line: 850
      status: optional
      reason: 'Internal BitMapFreeList refill-window priority arms (allocateWindow_0..5 x refillReq_0/1/2 combinations): design
        spec treats these free lists as capacity bookkeeping (LoadQueue.md:111-114) and the verification matrix requires functional
        allocation/release/reclaim/wrap behavior, not every internal multi-window refill schedule; line metric meets 99%.'
    - metric: line
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_2.sv
      line: 851
      status: optional
      reason: 'Internal BitMapFreeList refill-window priority arms (allocateWindow_0..5 x refillReq_0/1/2 combinations): design
        spec treats these free lists as capacity bookkeeping (LoadQueue.md:111-114) and the verification matrix requires functional
        allocation/release/reclaim/wrap behavior, not every internal multi-window refill schedule; line metric meets 99%.'
    - metric: line
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_3.sv
      line: 418
      status: optional
      reason: 'Internal BitMapFreeList refill-window priority arms (allocateWindow_0..5 x refillReq_0/1/2 combinations): design
        spec treats these free lists as capacity bookkeeping (LoadQueue.md:111-114) and the verification matrix requires functional
        allocation/release/reclaim/wrap behavior, not every internal multi-window refill schedule; line metric meets 99%.'
    - metric: line
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_3.sv
      line: 419
      status: optional
      reason: 'Internal BitMapFreeList refill-window priority arms (allocateWindow_0..5 x refillReq_0/1/2 combinations): design
        spec treats these free lists as capacity bookkeeping (LoadQueue.md:111-114) and the verification matrix requires functional
        allocation/release/reclaim/wrap behavior, not every internal multi-window refill schedule; line metric meets 99%.'
    - metric: line
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_3.sv
      line: 422
      status: optional
      reason: 'Internal BitMapFreeList refill-window priority arms (allocateWindow_0..5 x refillReq_0/1/2 combinations): design
        spec treats these free lists as capacity bookkeeping (LoadQueue.md:111-114) and the verification matrix requires functional
        allocation/release/reclaim/wrap behavior, not every internal multi-window refill schedule; line metric meets 99%.'
    - metric: line
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_3.sv
      line: 423
      status: optional
      reason: 'Internal BitMapFreeList refill-window priority arms (allocateWindow_0..5 x refillReq_0/1/2 combinations): design
        spec treats these free lists as capacity bookkeeping (LoadQueue.md:111-114) and the verification matrix requires functional
        allocation/release/reclaim/wrap behavior, not every internal multi-window refill schedule; line metric meets 99%.'
    - metric: line
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_3.sv
      line: 436
      status: optional
      reason: 'Internal BitMapFreeList refill-window priority arms (allocateWindow_0..5 x refillReq_0/1/2 combinations): design
        spec treats these free lists as capacity bookkeeping (LoadQueue.md:111-114) and the verification matrix requires functional
        allocation/release/reclaim/wrap behavior, not every internal multi-window refill schedule; line metric meets 99%.'
    - metric: line
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_3.sv
      line: 437
      status: optional
      reason: 'Internal BitMapFreeList refill-window priority arms (allocateWindow_0..5 x refillReq_0/1/2 combinations): design
        spec treats these free lists as capacity bookkeeping (LoadQueue.md:111-114) and the verification matrix requires functional
        allocation/release/reclaim/wrap behavior, not every internal multi-window refill schedule; line metric meets 99%.'
    - metric: line
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_3.sv
      line: 440
      status: optional
      reason: 'Internal BitMapFreeList refill-window priority arms (allocateWindow_0..5 x refillReq_0/1/2 combinations): design
        spec treats these free lists as capacity bookkeeping (LoadQueue.md:111-114) and the verification matrix requires functional
        allocation/release/reclaim/wrap behavior, not every internal multi-window refill schedule; line metric meets 99%.'
    - metric: line
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_3.sv
      line: 441
      status: optional
      reason: 'Internal BitMapFreeList refill-window priority arms (allocateWindow_0..5 x refillReq_0/1/2 combinations): design
        spec treats these free lists as capacity bookkeeping (LoadQueue.md:111-114) and the verification matrix requires functional
        allocation/release/reclaim/wrap behavior, not every internal multi-window refill schedule; line metric meets 99%.'
    - metric: line
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry.sv
      line: 266
      status: optional
      reason: entries_0 state1 needFlush line requires a redirect matching entry0 while it holds state1; redirect/flush contract
        is open in design LoadQueue.md:122,131 and deferred in the verification matrix, and the new flush sweep only asserts negative
        no-exception behavior; line metric meets 99%.
    - metric: line
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry.sv
      line: 267
      status: optional
      reason: entries_0 state1 needFlush line requires a redirect matching entry0 while it holds state1; redirect/flush contract
        is open in design LoadQueue.md:122,131 and deferred in the verification matrix, and the new flush sweep only asserts negative
        no-exception behavior; line metric meets 99%.
    - metric: line
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue_top.sv
      line: 1817
      status: justified
      reason: Generated build-wrapper DPI $finish lines in LoadQueue_top.sv (not part of the RTL filelist DUT sources) are harness
        test-termination support and cannot execute in normal functional tests.
    - metric: line
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue_top.sv
      line: 1818
      status: justified
      reason: Generated build-wrapper DPI $finish lines in LoadQueue_top.sv (not part of the RTL filelist DUT sources) are harness
        test-termination support and cannot execute in normal functional tests.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList.sv
      line: 59
      group:
        scope: source-line
      status: optional
      reason: BitMapFreeList refillSlotOH_selected/sum/pointer bits for multi-window refill combinations are internal capacity-bookkeeping
        implementation details (design LoadQueue.md:111-114); toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList.sv
      line: 60
      group:
        scope: source-line
      status: optional
      reason: BitMapFreeList refillSlotOH_selected/sum/pointer bits for multi-window refill combinations are internal capacity-bookkeeping
        implementation details (design LoadQueue.md:111-114); toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList.sv
      line: 63
      group:
        scope: source-line
      status: optional
      reason: BitMapFreeList refillSlotOH_selected/sum/pointer bits for multi-window refill combinations are internal capacity-bookkeeping
        implementation details (design LoadQueue.md:111-114); toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList.sv
      line: 64
      group:
        scope: source-line
      status: optional
      reason: BitMapFreeList refillSlotOH_selected/sum/pointer bits for multi-window refill combinations are internal capacity-bookkeeping
        implementation details (design LoadQueue.md:111-114); toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList.sv
      line: 73
      group:
        scope: source-line
      status: optional
      reason: BitMapFreeList refillSlotOH_selected/sum/pointer bits for multi-window refill combinations are internal capacity-bookkeeping
        implementation details (design LoadQueue.md:111-114); toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList.sv
      line: 297
      group:
        scope: source-line
      status: optional
      reason: BitMapFreeList refillSlotOH_selected/sum/pointer bits for multi-window refill combinations are internal capacity-bookkeeping
        implementation details (design LoadQueue.md:111-114); toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList.sv
      line: 299
      group:
        scope: source-line
      status: optional
      reason: BitMapFreeList refillSlotOH_selected/sum/pointer bits for multi-window refill combinations are internal capacity-bookkeeping
        implementation details (design LoadQueue.md:111-114); toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList.sv
      line: 301
      group:
        scope: source-line
      status: optional
      reason: BitMapFreeList refillSlotOH_selected/sum/pointer bits for multi-window refill combinations are internal capacity-bookkeeping
        implementation details (design LoadQueue.md:111-114); toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList.sv
      line: 303
      group:
        scope: source-line
      status: optional
      reason: BitMapFreeList refillSlotOH_selected/sum/pointer bits for multi-window refill combinations are internal capacity-bookkeeping
        implementation details (design LoadQueue.md:111-114); toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList.sv
      line: 305
      group:
        scope: source-line
      status: optional
      reason: BitMapFreeList refillSlotOH_selected/sum/pointer bits for multi-window refill combinations are internal capacity-bookkeeping
        implementation details (design LoadQueue.md:111-114); toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList.sv
      line: 483
      group:
        scope: source-line
      status: optional
      reason: BitMapFreeList refillSlotOH_selected/sum/pointer bits for multi-window refill combinations are internal capacity-bookkeeping
        implementation details (design LoadQueue.md:111-114); toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList.sv
      line: 487
      group:
        scope: source-line
      status: optional
      reason: BitMapFreeList refillSlotOH_selected/sum/pointer bits for multi-window refill combinations are internal capacity-bookkeeping
        implementation details (design LoadQueue.md:111-114); toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList.sv
      line: 491
      group:
        scope: source-line
      status: optional
      reason: BitMapFreeList refillSlotOH_selected/sum/pointer bits for multi-window refill combinations are internal capacity-bookkeeping
        implementation details (design LoadQueue.md:111-114); toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList.sv
      line: 494
      group:
        scope: source-line
      status: optional
      reason: BitMapFreeList refillSlotOH_selected/sum/pointer bits for multi-window refill combinations are internal capacity-bookkeeping
        implementation details (design LoadQueue.md:111-114); toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList.sv
      line: 496
      group:
        scope: source-line
      status: optional
      reason: BitMapFreeList refillSlotOH_selected/sum/pointer bits for multi-window refill combinations are internal capacity-bookkeeping
        implementation details (design LoadQueue.md:111-114); toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList.sv
      line: 669
      group:
        scope: source-line
      status: optional
      reason: BitMapFreeList refillSlotOH_selected/sum/pointer bits for multi-window refill combinations are internal capacity-bookkeeping
        implementation details (design LoadQueue.md:111-114); toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList.sv
      line: 1224
      group:
        scope: source-line
      status: optional
      reason: BitMapFreeList refillSlotOH_selected/sum/pointer bits for multi-window refill combinations are internal capacity-bookkeeping
        implementation details (design LoadQueue.md:111-114); toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList.sv
      line: 1228
      group:
        scope: source-line
      status: optional
      reason: BitMapFreeList refillSlotOH_selected/sum/pointer bits for multi-window refill combinations are internal capacity-bookkeeping
        implementation details (design LoadQueue.md:111-114); toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList.sv
      line: 1410
      group:
        scope: source-line
      status: optional
      reason: BitMapFreeList refillSlotOH_selected/sum/pointer bits for multi-window refill combinations are internal capacity-bookkeeping
        implementation details (design LoadQueue.md:111-114); toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList.sv
      line: 1412
      group:
        scope: source-line
      status: optional
      reason: BitMapFreeList refillSlotOH_selected/sum/pointer bits for multi-window refill combinations are internal capacity-bookkeeping
        implementation details (design LoadQueue.md:111-114); toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList.sv
      line: 1413
      group:
        scope: source-line
      status: optional
      reason: BitMapFreeList refillSlotOH_selected/sum/pointer bits for multi-window refill combinations are internal capacity-bookkeeping
        implementation details (design LoadQueue.md:111-114); toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList.sv
      line: 1417
      group:
        scope: source-line
      status: optional
      reason: BitMapFreeList refillSlotOH_selected/sum/pointer bits for multi-window refill combinations are internal capacity-bookkeeping
        implementation details (design LoadQueue.md:111-114); toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList.sv
      line: 1602
      group:
        scope: source-line
      status: optional
      reason: BitMapFreeList refillSlotOH_selected/sum/pointer bits for multi-window refill combinations are internal capacity-bookkeeping
        implementation details (design LoadQueue.md:111-114); toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList.sv
      line: 1604
      group:
        scope: source-line
      status: optional
      reason: BitMapFreeList refillSlotOH_selected/sum/pointer bits for multi-window refill combinations are internal capacity-bookkeeping
        implementation details (design LoadQueue.md:111-114); toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList.sv
      line: 1606
      group:
        scope: source-line
      status: optional
      reason: BitMapFreeList refillSlotOH_selected/sum/pointer bits for multi-window refill combinations are internal capacity-bookkeeping
        implementation details (design LoadQueue.md:111-114); toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList.sv
      line: 1608
      group:
        scope: source-line
      status: optional
      reason: BitMapFreeList refillSlotOH_selected/sum/pointer bits for multi-window refill combinations are internal capacity-bookkeeping
        implementation details (design LoadQueue.md:111-114); toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList.sv
      line: 2087
      group:
        scope: source-line
      status: optional
      reason: BitMapFreeList refillSlotOH_selected/sum/pointer bits for multi-window refill combinations are internal capacity-bookkeeping
        implementation details (design LoadQueue.md:111-114); toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_1.sv
      line: 60
      group:
        scope: source-line
      status: optional
      reason: BitMapFreeList refillSlotOH_selected/sum/pointer bits for multi-window refill combinations are internal capacity-bookkeeping
        implementation details (design LoadQueue.md:111-114); toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_1.sv
      line: 63
      group:
        scope: source-line
      status: optional
      reason: BitMapFreeList refillSlotOH_selected/sum/pointer bits for multi-window refill combinations are internal capacity-bookkeeping
        implementation details (design LoadQueue.md:111-114); toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_1.sv
      line: 214
      group:
        scope: source-line
      status: optional
      reason: BitMapFreeList refillSlotOH_selected/sum/pointer bits for multi-window refill combinations are internal capacity-bookkeeping
        implementation details (design LoadQueue.md:111-114); toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_1.sv
      line: 217
      group:
        scope: source-line
      status: optional
      reason: BitMapFreeList refillSlotOH_selected/sum/pointer bits for multi-window refill combinations are internal capacity-bookkeeping
        implementation details (design LoadQueue.md:111-114); toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_1.sv
      line: 219
      group:
        scope: source-line
      status: optional
      reason: BitMapFreeList refillSlotOH_selected/sum/pointer bits for multi-window refill combinations are internal capacity-bookkeeping
        implementation details (design LoadQueue.md:111-114); toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_1.sv
      line: 221
      group:
        scope: source-line
      status: optional
      reason: BitMapFreeList refillSlotOH_selected/sum/pointer bits for multi-window refill combinations are internal capacity-bookkeeping
        implementation details (design LoadQueue.md:111-114); toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_1.sv
      line: 223
      group:
        scope: source-line
      status: optional
      reason: BitMapFreeList refillSlotOH_selected/sum/pointer bits for multi-window refill combinations are internal capacity-bookkeeping
        implementation details (design LoadQueue.md:111-114); toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_1.sv
      line: 327
      group:
        scope: source-line
      status: optional
      reason: BitMapFreeList refillSlotOH_selected/sum/pointer bits for multi-window refill combinations are internal capacity-bookkeeping
        implementation details (design LoadQueue.md:111-114); toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_1.sv
      line: 331
      group:
        scope: source-line
      status: optional
      reason: BitMapFreeList refillSlotOH_selected/sum/pointer bits for multi-window refill combinations are internal capacity-bookkeeping
        implementation details (design LoadQueue.md:111-114); toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_1.sv
      line: 426
      group:
        scope: source-line
      status: optional
      reason: BitMapFreeList refillSlotOH_selected/sum/pointer bits for multi-window refill combinations are internal capacity-bookkeeping
        implementation details (design LoadQueue.md:111-114); toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_1.sv
      line: 669
      group:
        scope: source-line
      status: optional
      reason: BitMapFreeList refillSlotOH_selected/sum/pointer bits for multi-window refill combinations are internal capacity-bookkeeping
        implementation details (design LoadQueue.md:111-114); toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_1.sv
      line: 674
      group:
        scope: source-line
      status: optional
      reason: BitMapFreeList refillSlotOH_selected/sum/pointer bits for multi-window refill combinations are internal capacity-bookkeeping
        implementation details (design LoadQueue.md:111-114); toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_1.sv
      line: 676
      group:
        scope: source-line
      status: optional
      reason: BitMapFreeList refillSlotOH_selected/sum/pointer bits for multi-window refill combinations are internal capacity-bookkeeping
        implementation details (design LoadQueue.md:111-114); toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_1.sv
      line: 780
      group:
        scope: source-line
      status: optional
      reason: BitMapFreeList refillSlotOH_selected/sum/pointer bits for multi-window refill combinations are internal capacity-bookkeeping
        implementation details (design LoadQueue.md:111-114); toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_1.sv
      line: 892
      group:
        scope: source-line
      status: optional
      reason: BitMapFreeList refillSlotOH_selected/sum/pointer bits for multi-window refill combinations are internal capacity-bookkeeping
        implementation details (design LoadQueue.md:111-114); toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_1.sv
      line: 894
      group:
        scope: source-line
      status: optional
      reason: BitMapFreeList refillSlotOH_selected/sum/pointer bits for multi-window refill combinations are internal capacity-bookkeeping
        implementation details (design LoadQueue.md:111-114); toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_1.sv
      line: 896
      group:
        scope: source-line
      status: optional
      reason: BitMapFreeList refillSlotOH_selected/sum/pointer bits for multi-window refill combinations are internal capacity-bookkeeping
        implementation details (design LoadQueue.md:111-114); toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_1.sv
      line: 1095
      group:
        scope: source-line
      status: optional
      reason: BitMapFreeList refillSlotOH_selected/sum/pointer bits for multi-window refill combinations are internal capacity-bookkeeping
        implementation details (design LoadQueue.md:111-114); toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_1.sv
      line: 1293
      group:
        scope: source-line
      status: optional
      reason: BitMapFreeList refillSlotOH_selected/sum/pointer bits for multi-window refill combinations are internal capacity-bookkeeping
        implementation details (design LoadQueue.md:111-114); toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_2.sv
      line: 56
      group:
        scope: source-line
      status: optional
      reason: BitMapFreeList refillSlotOH_selected/sum/pointer bits for multi-window refill combinations are internal capacity-bookkeeping
        implementation details (design LoadQueue.md:111-114); toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_2.sv
      line: 58
      group:
        scope: source-line
      status: optional
      reason: BitMapFreeList refillSlotOH_selected/sum/pointer bits for multi-window refill combinations are internal capacity-bookkeeping
        implementation details (design LoadQueue.md:111-114); toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_2.sv
      line: 60
      group:
        scope: source-line
      status: optional
      reason: BitMapFreeList refillSlotOH_selected/sum/pointer bits for multi-window refill combinations are internal capacity-bookkeeping
        implementation details (design LoadQueue.md:111-114); toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_2.sv
      line: 61
      group:
        scope: source-line
      status: optional
      reason: BitMapFreeList refillSlotOH_selected/sum/pointer bits for multi-window refill combinations are internal capacity-bookkeeping
        implementation details (design LoadQueue.md:111-114); toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_2.sv
      line: 174
      group:
        scope: source-line
      status: optional
      reason: BitMapFreeList refillSlotOH_selected/sum/pointer bits for multi-window refill combinations are internal capacity-bookkeeping
        implementation details (design LoadQueue.md:111-114); toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_2.sv
      line: 178
      group:
        scope: source-line
      status: optional
      reason: BitMapFreeList refillSlotOH_selected/sum/pointer bits for multi-window refill combinations are internal capacity-bookkeeping
        implementation details (design LoadQueue.md:111-114); toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_2.sv
      line: 182
      group:
        scope: source-line
      status: optional
      reason: BitMapFreeList refillSlotOH_selected/sum/pointer bits for multi-window refill combinations are internal capacity-bookkeeping
        implementation details (design LoadQueue.md:111-114); toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_2.sv
      line: 492
      group:
        scope: source-line
      status: optional
      reason: BitMapFreeList refillSlotOH_selected/sum/pointer bits for multi-window refill combinations are internal capacity-bookkeeping
        implementation details (design LoadQueue.md:111-114); toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_2.sv
      line: 494
      group:
        scope: source-line
      status: optional
      reason: BitMapFreeList refillSlotOH_selected/sum/pointer bits for multi-window refill combinations are internal capacity-bookkeeping
        implementation details (design LoadQueue.md:111-114); toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_2.sv
      line: 559
      group:
        scope: source-line
      status: optional
      reason: BitMapFreeList refillSlotOH_selected/sum/pointer bits for multi-window refill combinations are internal capacity-bookkeeping
        implementation details (design LoadQueue.md:111-114); toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_2.sv
      line: 561
      group:
        scope: source-line
      status: optional
      reason: BitMapFreeList refillSlotOH_selected/sum/pointer bits for multi-window refill combinations are internal capacity-bookkeeping
        implementation details (design LoadQueue.md:111-114); toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_2.sv
      line: 681
      group:
        scope: source-line
      status: optional
      reason: BitMapFreeList refillSlotOH_selected/sum/pointer bits for multi-window refill combinations are internal capacity-bookkeeping
        implementation details (design LoadQueue.md:111-114); toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_2.sv
      line: 797
      group:
        scope: source-line
      status: optional
      reason: BitMapFreeList refillSlotOH_selected/sum/pointer bits for multi-window refill combinations are internal capacity-bookkeeping
        implementation details (design LoadQueue.md:111-114); toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_3.sv
      line: 130
      group:
        scope: source-line
      status: optional
      reason: BitMapFreeList refillSlotOH_selected/sum/pointer bits for multi-window refill combinations are internal capacity-bookkeeping
        implementation details (design LoadQueue.md:111-114); toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_3.sv
      line: 237
      group:
        scope: source-line
      status: optional
      reason: BitMapFreeList refillSlotOH_selected/sum/pointer bits for multi-window refill combinations are internal capacity-bookkeeping
        implementation details (design LoadQueue.md:111-114); toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_3.sv
      line: 266
      group:
        scope: source-line
      status: optional
      reason: BitMapFreeList refillSlotOH_selected/sum/pointer bits for multi-window refill combinations are internal capacity-bookkeeping
        implementation details (design LoadQueue.md:111-114); toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_3.sv
      line: 272
      group:
        scope: source-line
      status: optional
      reason: BitMapFreeList refillSlotOH_selected/sum/pointer bits for multi-window refill combinations are internal capacity-bookkeeping
        implementation details (design LoadQueue.md:111-114); toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_3.sv
      line: 328
      group:
        scope: source-line
      status: optional
      reason: BitMapFreeList refillSlotOH_selected/sum/pointer bits for multi-window refill combinations are internal capacity-bookkeeping
        implementation details (design LoadQueue.md:111-114); toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_3.sv
      line: 398
      group:
        scope: source-line
      status: optional
      reason: BitMapFreeList refillSlotOH_selected/sum/pointer bits for multi-window refill combinations are internal capacity-bookkeeping
        implementation details (design LoadQueue.md:111-114); toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/BitMapFreeList_3.sv
      line: 400
      group:
        scope: source-line
      status: optional
      reason: BitMapFreeList refillSlotOH_selected/sum/pointer bits for multi-window refill combinations are internal capacity-bookkeeping
        implementation details (design LoadQueue.md:111-114); toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/FastArbiter_2.sv
      line: 68
      group:
        scope: source-line
      status: optional
      reason: Arbiter internal value/id bits are reachable only under specific multi-entry wakeup timing of the open bus/wakeup
        producer contract (design LoadQueue.md:111-114,127); arbitration functional scenarios passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/FastArbiter_2.sv
      line: 79
      group:
        scope: source-line
      status: optional
      reason: Arbiter internal value/id bits are reachable only under specific multi-entry wakeup timing of the open bus/wakeup
        producer contract (design LoadQueue.md:111-114,127); arbitration functional scenarios passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/FastArbiter_2.sv
      line: 90
      group:
        scope: source-line
      status: optional
      reason: Arbiter internal value/id bits are reachable only under specific multi-entry wakeup timing of the open bus/wakeup
        producer contract (design LoadQueue.md:111-114,127); arbitration functional scenarios passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/FastArbiter_2.sv
      line: 101
      group:
        scope: source-line
      status: optional
      reason: Arbiter internal value/id bits are reachable only under specific multi-entry wakeup timing of the open bus/wakeup
        producer contract (design LoadQueue.md:111-114,127); arbitration functional scenarios passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/FastArbiter_2.sv
      line: 112
      group:
        scope: source-line
      status: optional
      reason: Arbiter internal value/id bits are reachable only under specific multi-entry wakeup timing of the open bus/wakeup
        producer contract (design LoadQueue.md:111-114,127); arbitration functional scenarios passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/FastArbiter_2.sv
      line: 123
      group:
        scope: source-line
      status: optional
      reason: Arbiter internal value/id bits are reachable only under specific multi-entry wakeup timing of the open bus/wakeup
        producer contract (design LoadQueue.md:111-114,127); arbitration functional scenarios passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/FastArbiter_2.sv
      line: 134
      group:
        scope: source-line
      status: optional
      reason: Arbiter internal value/id bits are reachable only under specific multi-entry wakeup timing of the open bus/wakeup
        producer contract (design LoadQueue.md:111-114,127); arbitration functional scenarios passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 101
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 102
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 609
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 631
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 637
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 651
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 652
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 699
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 709
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 711
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 719
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 727
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 729
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 731
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 737
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 752
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 756
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 757
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 792
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 812
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 819
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 827
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 832
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 842
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 847
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 851
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 852
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 871
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 876
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 879
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 896
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 911
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 936
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 947
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 962
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 971
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 976
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 977
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 1027
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 1032
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 1049
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 1052
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 1062
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 1067
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 1071
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 1072
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 1741
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 1747
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 1749
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 1751
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 1752
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 1753
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 1754
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 1755
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 1766
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 1767
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 1786
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 1787
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 1808
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 1810
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 1819
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 1824
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 1829
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 1832
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 1870
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 1876
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 1883
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 1888
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 1893
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 1894
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 1899
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 1902
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 1913
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 1915
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 1918
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 1920
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 1928
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 1933
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 1940
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 1943
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 1944
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 1946
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 1947
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 1950
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 1952
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 1962
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 1999
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 2001
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 2004
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 2006
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 2007
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 2011
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 2012
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 2016
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 2020
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 2021
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 2024
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 2028
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 2029
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 2030
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 2031
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 2035
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 2041
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 2043
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 2044
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 2045
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 2046
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 2047
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 2049
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 2052
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 2063
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 2073
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 2075
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 2078
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 2085
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 2088
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 2090
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAR.sv
      line: 2093
      group:
        scope: source-line
      status: optional
      reason: RAR record/uop flags and load-load violation mask bits depend on the open FC-RAR record condition, release window
        and hazard rules (design LoadQueue.md:111,124); functional RAR query/release sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 164
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 165
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 1512
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 1515
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 1558
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 1561
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 1604
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 1606
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 1650
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 1651
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 1696
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 1698
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 1742
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 1744
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 1788
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 1790
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 1874
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 1932
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 1933
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 1979
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 2024
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 2025
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 2026
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 2071
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 2117
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 2163
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 2164
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 2165
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 2209
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 2265
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 4387
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 4389
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 4393
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 4395
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 4399
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 4401
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 4403
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 4405
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 4407
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 4409
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 4411
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 4433
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 4437
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 4439
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 4443
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 4447
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 4449
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 4453
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 4455
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 4461
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 4463
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 4465
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 4467
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 4469
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 4471
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 4477
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 4479
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 4483
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 4487
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 4491
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 4493
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 4497
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 7778
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 7781
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 7784
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 7790
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 7793
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 7808
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 7826
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 7835
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 7844
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 7850
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 7853
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 7862
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 7865
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 7874
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 7889
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 7892
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 7898
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 7904
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 7907
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 7910
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 7916
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 7925
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 7931
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 7940
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 9577
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 9589
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 9595
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 9601
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 9616
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 9619
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 9625
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 9637
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 9643
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 9652
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 9658
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 9664
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 9667
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 9676
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 9679
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 9697
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 9700
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 9709
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 9715
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 9724
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 9727
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 9730
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 9733
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 9736
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 9861
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 9869
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 9901
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 9917
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 9933
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 9957
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 9973
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 10013
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 10021
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 10056
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 10065
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 10083
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 10205
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 10237
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 10253
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 10261
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 10269
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 10285
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 10301
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 10309
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 10317
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 10343
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 10352
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 10361
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 10370
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 10388
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 10461
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 10477
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 10493
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 10501
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 10525
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 10541
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 10549
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 10589
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 10597
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 10605
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 10613
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 10657
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 10684
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 10749
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 10757
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 10765
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 10789
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 10805
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 10821
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 10853
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 10861
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 10885
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 10901
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 10909
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 10926
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 10944
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 10953
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 10962
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 10980
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 11045
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 11053
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 11061
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 11069
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 11141
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 11165
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 11189
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 11205
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 11240
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 11249
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 11276
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 11389
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 11397
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 11405
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 11421
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 11429
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 11437
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 11445
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 11453
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 11527
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 11536
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 11563
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 11637
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 11661
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 11677
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 11709
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 11725
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 11733
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 11741
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 11749
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 11757
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 11765
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 11781
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 11789
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 11823
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 11832
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 11841
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 11868
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 11957
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 11997
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 12013
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 12021
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 12061
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 12085
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 12093
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 12110
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 12128
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 12137
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 12146
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 12155
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 12164
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 12253
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 12269
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 12293
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 12301
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 12309
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 12325
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 12333
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 12341
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 12357
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 12365
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 12373
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 12381
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 12406
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 12424
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 12433
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 12442
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 12541
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 12549
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 12565
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 12573
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 12605
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 12621
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 12645
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 12653
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 12661
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 12702
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 12711
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 12720
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 12729
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 12738
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 12747
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 12756
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 12829
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 12845
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 12869
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 12877
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 12885
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 12893
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 12957
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 12965
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 12973
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 12998
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 13016
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 13025
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 13034
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 13133
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 13141
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 13157
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 13165
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 13189
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 13197
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 13205
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 13213
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 13229
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 13237
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 13245
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 13253
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 13261
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 13303
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 13330
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 13339
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 13348
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 13437
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 13445
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 13461
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 13493
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 13501
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 13517
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 13541
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 13549
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 13590
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 13599
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 13608
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 13617
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 13626
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 13644
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 13725
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 13749
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 13765
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 13773
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 13797
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 13805
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 13813
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 13821
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 13837
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 13845
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 13861
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 13904
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueRAW.sv
      line: 13913
      group:
        scope: source-line
      status: optional
      reason: RAW rollback violation selection/age-matrix/winner combinations depend on the open FC-RAW store age/rollback ordering
        contract (design LoadQueue.md:125; verification matrix RAW rows open/gap); functional RAW payload queries passed and toggle
        metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 81
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 301
      group:
        scope: source-line
      status: justified
      reason: 'Replay output entrance is {4''h0, causes[6]|causes[0] ? 4''h2 : 4''h8} (LoadQueueReplay.sv:23648-23649), so bits
        0,2,4,5,6,7 are structurally constant zero.'
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 302
      group:
        scope: source-line
      status: justified
      reason: 'Replay output accessType_instrType is {1''h0, isvec ? 2''h2 : 2''h1} (LoadQueueReplay.sv:23650), so bit 2 is structurally
        constant zero.'
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 333
      group:
        scope: source-line
      status: justified
      reason: Replay output fullva is the zero-extended 50-bit vaddr (LoadQueueReplay.sv output assignment), so fullva bits [63:50]
        are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 343
      group:
        scope: source-line
      status: justified
      reason: 'Replay output entrance is {4''h0, causes[6]|causes[0] ? 4''h2 : 4''h8} (LoadQueueReplay.sv:23648-23649), so bits
        0,2,4,5,6,7 are structurally constant zero.'
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 346
      group:
        scope: source-line
      status: justified
      reason: Replay entry enqueue forces the stored uop exceptionVec bits to zero in this generated RTL (LoadQueueReplay.sv:13567-13568
        and parallel per-slot logic), so these exceptionVec bits are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 375
      group:
        scope: source-line
      status: justified
      reason: Replay output fullva is the zero-extended 50-bit vaddr (LoadQueueReplay.sv output assignment), so fullva bits [63:50]
        are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 385
      group:
        scope: source-line
      status: justified
      reason: 'Replay output entrance is {4''h0, causes[6]|causes[0] ? 4''h2 : 4''h8} (LoadQueueReplay.sv:23648-23649), so bits
        0,2,4,5,6,7 are structurally constant zero.'
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 387
      group:
        scope: source-line
      status: justified
      reason: Replay entry enqueue forces the stored uop exceptionVec bits to zero in this generated RTL (LoadQueueReplay.sv:13567-13568
        and parallel per-slot logic), so these exceptionVec bits are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 390
      group:
        scope: source-line
      status: justified
      reason: Replay entry enqueue forces the stored uop exceptionVec bits to zero in this generated RTL (LoadQueueReplay.sv:13567-13568
        and parallel per-slot logic), so these exceptionVec bits are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 417
      group:
        scope: source-line
      status: justified
      reason: Replay output fullva is the zero-extended 50-bit vaddr (LoadQueueReplay.sv output assignment), so fullva bits [63:50]
        are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 594
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 595
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 596
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 597
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 598
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 599
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 601
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 602
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 603
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 604
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 605
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 606
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 613
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 614
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 615
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 730
      group:
        scope: source-line
      status: justified
      reason: Replay entry enqueue forces the stored uop exceptionVec bits to zero in this generated RTL (LoadQueueReplay.sv:13567-13568
        and parallel per-slot logic), so these exceptionVec bits are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 731
      group:
        scope: source-line
      status: justified
      reason: Replay entry enqueue forces the stored uop exceptionVec bits to zero in this generated RTL (LoadQueueReplay.sv:13567-13568
        and parallel per-slot logic), so these exceptionVec bits are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 734
      group:
        scope: source-line
      status: justified
      reason: Replay entry enqueue forces the stored uop exceptionVec bits to zero in this generated RTL (LoadQueueReplay.sv:13567-13568
        and parallel per-slot logic), so these exceptionVec bits are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 820
      group:
        scope: source-line
      status: justified
      reason: Replay entry enqueue forces the stored uop exceptionVec bits to zero in this generated RTL (LoadQueueReplay.sv:13567-13568
        and parallel per-slot logic), so these exceptionVec bits are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 821
      group:
        scope: source-line
      status: justified
      reason: Replay entry enqueue forces the stored uop exceptionVec bits to zero in this generated RTL (LoadQueueReplay.sv:13567-13568
        and parallel per-slot logic), so these exceptionVec bits are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 875
      group:
        scope: source-line
      status: justified
      reason: Replay entry enqueue forces the stored uop exceptionVec bits to zero in this generated RTL (LoadQueueReplay.sv:13567-13568
        and parallel per-slot logic), so these exceptionVec bits are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 876
      group:
        scope: source-line
      status: justified
      reason: Replay entry enqueue forces the stored uop exceptionVec bits to zero in this generated RTL (LoadQueueReplay.sv:13567-13568
        and parallel per-slot logic), so these exceptionVec bits are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 877
      group:
        scope: source-line
      status: justified
      reason: Replay entry enqueue forces the stored uop exceptionVec bits to zero in this generated RTL (LoadQueueReplay.sv:13567-13568
        and parallel per-slot logic), so these exceptionVec bits are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 878
      group:
        scope: source-line
      status: justified
      reason: Replay entry enqueue forces the stored uop exceptionVec bits to zero in this generated RTL (LoadQueueReplay.sv:13567-13568
        and parallel per-slot logic), so these exceptionVec bits are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 905
      group:
        scope: source-line
      status: justified
      reason: Replay entry enqueue forces the stored uop exceptionVec bits to zero in this generated RTL (LoadQueueReplay.sv:13567-13568
        and parallel per-slot logic), so these exceptionVec bits are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 934
      group:
        scope: source-line
      status: justified
      reason: Replay entry enqueue forces the stored uop exceptionVec bits to zero in this generated RTL (LoadQueueReplay.sv:13567-13568
        and parallel per-slot logic), so these exceptionVec bits are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 962
      group:
        scope: source-line
      status: justified
      reason: Replay entry enqueue forces the stored uop exceptionVec bits to zero in this generated RTL (LoadQueueReplay.sv:13567-13568
        and parallel per-slot logic), so these exceptionVec bits are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 963
      group:
        scope: source-line
      status: justified
      reason: Replay entry enqueue forces the stored uop exceptionVec bits to zero in this generated RTL (LoadQueueReplay.sv:13567-13568
        and parallel per-slot logic), so these exceptionVec bits are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 965
      group:
        scope: source-line
      status: justified
      reason: Replay entry enqueue forces the stored uop exceptionVec bits to zero in this generated RTL (LoadQueueReplay.sv:13567-13568
        and parallel per-slot logic), so these exceptionVec bits are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 991
      group:
        scope: source-line
      status: justified
      reason: Replay entry enqueue forces the stored uop exceptionVec bits to zero in this generated RTL (LoadQueueReplay.sv:13567-13568
        and parallel per-slot logic), so these exceptionVec bits are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 1049
      group:
        scope: source-line
      status: justified
      reason: Replay entry enqueue forces the stored uop exceptionVec bits to zero in this generated RTL (LoadQueueReplay.sv:13567-13568
        and parallel per-slot logic), so these exceptionVec bits are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 1051
      group:
        scope: source-line
      status: justified
      reason: Replay entry enqueue forces the stored uop exceptionVec bits to zero in this generated RTL (LoadQueueReplay.sv:13567-13568
        and parallel per-slot logic), so these exceptionVec bits are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 1052
      group:
        scope: source-line
      status: justified
      reason: Replay entry enqueue forces the stored uop exceptionVec bits to zero in this generated RTL (LoadQueueReplay.sv:13567-13568
        and parallel per-slot logic), so these exceptionVec bits are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 1078
      group:
        scope: source-line
      status: justified
      reason: Replay entry enqueue forces the stored uop exceptionVec bits to zero in this generated RTL (LoadQueueReplay.sv:13567-13568
        and parallel per-slot logic), so these exceptionVec bits are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 1108
      group:
        scope: source-line
      status: justified
      reason: Replay entry enqueue forces the stored uop exceptionVec bits to zero in this generated RTL (LoadQueueReplay.sv:13567-13568
        and parallel per-slot logic), so these exceptionVec bits are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 1109
      group:
        scope: source-line
      status: justified
      reason: Replay entry enqueue forces the stored uop exceptionVec bits to zero in this generated RTL (LoadQueueReplay.sv:13567-13568
        and parallel per-slot logic), so these exceptionVec bits are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 1111
      group:
        scope: source-line
      status: justified
      reason: Replay entry enqueue forces the stored uop exceptionVec bits to zero in this generated RTL (LoadQueueReplay.sv:13567-13568
        and parallel per-slot logic), so these exceptionVec bits are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 1139
      group:
        scope: source-line
      status: justified
      reason: Replay entry enqueue forces the stored uop exceptionVec bits to zero in this generated RTL (LoadQueueReplay.sv:13567-13568
        and parallel per-slot logic), so these exceptionVec bits are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 1140
      group:
        scope: source-line
      status: justified
      reason: Replay entry enqueue forces the stored uop exceptionVec bits to zero in this generated RTL (LoadQueueReplay.sv:13567-13568
        and parallel per-slot logic), so these exceptionVec bits are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 1196
      group:
        scope: source-line
      status: justified
      reason: Replay entry enqueue forces the stored uop exceptionVec bits to zero in this generated RTL (LoadQueueReplay.sv:13567-13568
        and parallel per-slot logic), so these exceptionVec bits are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 1227
      group:
        scope: source-line
      status: justified
      reason: Replay entry enqueue forces the stored uop exceptionVec bits to zero in this generated RTL (LoadQueueReplay.sv:13567-13568
        and parallel per-slot logic), so these exceptionVec bits are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 1281
      group:
        scope: source-line
      status: justified
      reason: Replay entry enqueue forces the stored uop exceptionVec bits to zero in this generated RTL (LoadQueueReplay.sv:13567-13568
        and parallel per-slot logic), so these exceptionVec bits are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 1313
      group:
        scope: source-line
      status: justified
      reason: Replay entry enqueue forces the stored uop exceptionVec bits to zero in this generated RTL (LoadQueueReplay.sv:13567-13568
        and parallel per-slot logic), so these exceptionVec bits are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 1314
      group:
        scope: source-line
      status: justified
      reason: Replay entry enqueue forces the stored uop exceptionVec bits to zero in this generated RTL (LoadQueueReplay.sv:13567-13568
        and parallel per-slot logic), so these exceptionVec bits are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 1339
      group:
        scope: source-line
      status: justified
      reason: Replay entry enqueue forces the stored uop exceptionVec bits to zero in this generated RTL (LoadQueueReplay.sv:13567-13568
        and parallel per-slot logic), so these exceptionVec bits are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 1399
      group:
        scope: source-line
      status: justified
      reason: Replay entry enqueue forces the stored uop exceptionVec bits to zero in this generated RTL (LoadQueueReplay.sv:13567-13568
        and parallel per-slot logic), so these exceptionVec bits are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 1426
      group:
        scope: source-line
      status: justified
      reason: Replay entry enqueue forces the stored uop exceptionVec bits to zero in this generated RTL (LoadQueueReplay.sv:13567-13568
        and parallel per-slot logic), so these exceptionVec bits are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 1485
      group:
        scope: source-line
      status: justified
      reason: Replay entry enqueue forces the stored uop exceptionVec bits to zero in this generated RTL (LoadQueueReplay.sv:13567-13568
        and parallel per-slot logic), so these exceptionVec bits are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 1486
      group:
        scope: source-line
      status: justified
      reason: Replay entry enqueue forces the stored uop exceptionVec bits to zero in this generated RTL (LoadQueueReplay.sv:13567-13568
        and parallel per-slot logic), so these exceptionVec bits are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 1514
      group:
        scope: source-line
      status: justified
      reason: Replay entry enqueue forces the stored uop exceptionVec bits to zero in this generated RTL (LoadQueueReplay.sv:13567-13568
        and parallel per-slot logic), so these exceptionVec bits are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 1516
      group:
        scope: source-line
      status: justified
      reason: Replay entry enqueue forces the stored uop exceptionVec bits to zero in this generated RTL (LoadQueueReplay.sv:13567-13568
        and parallel per-slot logic), so these exceptionVec bits are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 1517
      group:
        scope: source-line
      status: justified
      reason: Replay entry enqueue forces the stored uop exceptionVec bits to zero in this generated RTL (LoadQueueReplay.sv:13567-13568
        and parallel per-slot logic), so these exceptionVec bits are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 1543
      group:
        scope: source-line
      status: justified
      reason: Replay entry enqueue forces the stored uop exceptionVec bits to zero in this generated RTL (LoadQueueReplay.sv:13567-13568
        and parallel per-slot logic), so these exceptionVec bits are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 1575
      group:
        scope: source-line
      status: justified
      reason: Replay entry enqueue forces the stored uop exceptionVec bits to zero in this generated RTL (LoadQueueReplay.sv:13567-13568
        and parallel per-slot logic), so these exceptionVec bits are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 1601
      group:
        scope: source-line
      status: justified
      reason: Replay entry enqueue forces the stored uop exceptionVec bits to zero in this generated RTL (LoadQueueReplay.sv:13567-13568
        and parallel per-slot logic), so these exceptionVec bits are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 1602
      group:
        scope: source-line
      status: justified
      reason: Replay entry enqueue forces the stored uop exceptionVec bits to zero in this generated RTL (LoadQueueReplay.sv:13567-13568
        and parallel per-slot logic), so these exceptionVec bits are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 1603
      group:
        scope: source-line
      status: justified
      reason: Replay entry enqueue forces the stored uop exceptionVec bits to zero in this generated RTL (LoadQueueReplay.sv:13567-13568
        and parallel per-slot logic), so these exceptionVec bits are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 1630
      group:
        scope: source-line
      status: justified
      reason: Replay entry enqueue forces the stored uop exceptionVec bits to zero in this generated RTL (LoadQueueReplay.sv:13567-13568
        and parallel per-slot logic), so these exceptionVec bits are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 1658
      group:
        scope: source-line
      status: justified
      reason: Replay entry enqueue forces the stored uop exceptionVec bits to zero in this generated RTL (LoadQueueReplay.sv:13567-13568
        and parallel per-slot logic), so these exceptionVec bits are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 1659
      group:
        scope: source-line
      status: justified
      reason: Replay entry enqueue forces the stored uop exceptionVec bits to zero in this generated RTL (LoadQueueReplay.sv:13567-13568
        and parallel per-slot logic), so these exceptionVec bits are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 1687
      group:
        scope: source-line
      status: justified
      reason: Replay entry enqueue forces the stored uop exceptionVec bits to zero in this generated RTL (LoadQueueReplay.sv:13567-13568
        and parallel per-slot logic), so these exceptionVec bits are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 1690
      group:
        scope: source-line
      status: justified
      reason: Replay entry enqueue forces the stored uop exceptionVec bits to zero in this generated RTL (LoadQueueReplay.sv:13567-13568
        and parallel per-slot logic), so these exceptionVec bits are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 1720
      group:
        scope: source-line
      status: justified
      reason: Replay entry enqueue forces the stored uop exceptionVec bits to zero in this generated RTL (LoadQueueReplay.sv:13567-13568
        and parallel per-slot logic), so these exceptionVec bits are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 1745
      group:
        scope: source-line
      status: justified
      reason: Replay entry enqueue forces the stored uop exceptionVec bits to zero in this generated RTL (LoadQueueReplay.sv:13567-13568
        and parallel per-slot logic), so these exceptionVec bits are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 1746
      group:
        scope: source-line
      status: justified
      reason: Replay entry enqueue forces the stored uop exceptionVec bits to zero in this generated RTL (LoadQueueReplay.sv:13567-13568
        and parallel per-slot logic), so these exceptionVec bits are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 1748
      group:
        scope: source-line
      status: justified
      reason: Replay entry enqueue forces the stored uop exceptionVec bits to zero in this generated RTL (LoadQueueReplay.sv:13567-13568
        and parallel per-slot logic), so these exceptionVec bits are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 2116
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 2122
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 2145
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 2149
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 2161
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 2186
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 2190
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 2206
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 2207
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 2211
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 2213
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 2217
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 2218
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 2219
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 2220
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 2221
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 2224
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 2225
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 2226
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 2229
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 2230
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 2231
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 2232
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 2233
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 2234
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 2235
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 2237
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 2238
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 2239
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 2240
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 2245
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 2249
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 2250
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 2251
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 2253
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 2255
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 2256
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 2257
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 2261
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 2263
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 2264
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 2267
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 2269
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 2273
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 2274
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 2275
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 2277
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 2278
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 2319
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 2322
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 2323
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 2326
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 2344
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 2347
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 2348
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 3193
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 3194
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 3195
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 3199
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 3201
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 3202
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 3207
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 3208
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 3209
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 3211
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 3212
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 3217
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 3219
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 3220
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 3222
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 3225
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 3227
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 3228
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 3245
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 3249
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 3251
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 3259
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 3279
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 3281
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 3295
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 3297
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 3307
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 3309
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 3707
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 3708
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 3714
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 3741
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 3753
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 3756
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 3759
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 3765
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 3768
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 3771
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 3777
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 3780
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 3795
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 3798
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 3813
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 3816
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 3822
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 3834
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 3843
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 3932
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 4021
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 4191
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 4192
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 4193
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 4224
      group:
        scope: source-line
      status: justified
      reason: Replay entry enqueue forces the stored uop exceptionVec bits to zero in this generated RTL (LoadQueueReplay.sv:13567-13568
        and parallel per-slot logic), so these exceptionVec bits are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 4252
      group:
        scope: source-line
      status: justified
      reason: Replay entry enqueue forces the stored uop exceptionVec bits to zero in this generated RTL (LoadQueueReplay.sv:13567-13568
        and parallel per-slot logic), so these exceptionVec bits are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 4254
      group:
        scope: source-line
      status: justified
      reason: Replay entry enqueue forces the stored uop exceptionVec bits to zero in this generated RTL (LoadQueueReplay.sv:13567-13568
        and parallel per-slot logic), so these exceptionVec bits are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 4285
      group:
        scope: source-line
      status: justified
      reason: Replay entry enqueue forces the stored uop exceptionVec bits to zero in this generated RTL (LoadQueueReplay.sv:13567-13568
        and parallel per-slot logic), so these exceptionVec bits are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 4814
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 4872
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 4901
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 4930
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 5017
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 5046
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 5104
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 5133
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 5278
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 5394
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 5423
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 5510
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 5539
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 5597
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 5626
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 5684
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 5713
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 5742
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 5771
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 5829
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 5851
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 5863
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 5872
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 5873
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 5876
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 5877
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 5878
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 5879
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 5888
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 6747
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7015
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7017
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7019
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7021
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7025
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7031
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7035
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7039
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7043
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7045
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7047
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7049
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7053
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7057
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7059
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7061
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7063
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7073
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7077
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7087
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7091
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7095
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7099
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7101
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7103
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7105
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7113
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7115
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7117
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7119
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7123
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7127
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7129
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7131
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7133
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7143
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7147
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7165
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7169
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7173
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7183
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7187
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7193
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7197
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7201
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7211
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7213
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7215
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7217
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7221
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7225
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7227
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7229
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7231
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7235
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7239
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7243
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7249
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7267
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7269
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7271
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7273
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7277
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7305
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7309
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7313
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7319
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7323
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7325
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7327
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7329
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7333
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7337
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7339
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7341
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7343
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7347
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7351
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7353
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7355
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7357
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7375
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7381
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7385
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7389
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7393
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7395
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7397
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7399
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7403
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7409
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7413
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7417
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7421
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7423
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7425
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7427
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7437
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7441
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7445
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7459
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7479
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7483
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7487
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7493
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7497
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7505
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueReplay.sv
      line: 7509
      group:
        scope: source-line
      status: optional
      reason: Replay selection/age/credit/cause/blockSqIdx internal timing depends on the open FC-REPLAY cause/hint/release contract
        (design LoadQueue.md:113,126); replay alloc/emit/feedback/wrap and payload sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueUncache.sv
      line: 165
      group:
        scope: source-line
      status: justified
      reason: 'Constant tie-off in generated RTL: LoadQueueUncache.sv:6704 io_in_bits_cmd=5''h0 and LoadQueueUncache.sv:6773 io_in_bits_data=64''h0,
        so the uncache request cmd/data bits are structurally constant zero in this build.'
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueUncache.sv
      line: 168
      group:
        scope: source-line
      status: justified
      reason: 'Constant tie-off in generated RTL: LoadQueueUncache.sv:6704 io_in_bits_cmd=5''h0 and LoadQueueUncache.sv:6773 io_in_bits_data=64''h0,
        so the uncache request cmd/data bits are structurally constant zero in this build.'
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueUncache.sv
      line: 170
      group:
        scope: source-line
      status: justified
      reason: Uncache request id is the entry index 0..15 (LoadQueueUncache.sv:6808-6840 priority mux constants 7'h0..7'hF), so
        upper id bits [6:4] are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueUncache.sv
      line: 218
      group:
        scope: source-line
      status: optional
      reason: Uncache bypass match and s2 request control internals depend on the open FC-UNCACHE bus/id/exception-crop contract
        (design LoadQueue.md:114,127); functional request/idResp/resp/bypass sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueUncache.sv
      line: 219
      group:
        scope: source-line
      status: optional
      reason: Uncache bypass match and s2 request control internals depend on the open FC-UNCACHE bus/id/exception-crop contract
        (design LoadQueue.md:114,127); functional request/idResp/resp/bypass sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueUncache.sv
      line: 233
      group:
        scope: source-line
      status: optional
      reason: Uncache bypass match and s2 request control internals depend on the open FC-UNCACHE bus/id/exception-crop contract
        (design LoadQueue.md:114,127); functional request/idResp/resp/bypass sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueUncache.sv
      line: 1130
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueUncache.sv
      line: 1157
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueUncache.sv
      line: 1161
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueUncache.sv
      line: 1166
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueUncache.sv
      line: 1187
      group:
        scope: source-line
      status: optional
      reason: Uncache bypass match and s2 request control internals depend on the open FC-UNCACHE bus/id/exception-crop contract
        (design LoadQueue.md:114,127); functional request/idResp/resp/bypass sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueUncache.sv
      line: 1192
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueUncache.sv
      line: 1217
      group:
        scope: source-line
      status: optional
      reason: Uncache bypass match and s2 request control internals depend on the open FC-UNCACHE bus/id/exception-crop contract
        (design LoadQueue.md:114,127); functional request/idResp/resp/bypass sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueUncache.sv
      line: 1612
      group:
        scope: source-line
      status: optional
      reason: Uncache bypass match and s2 request control internals depend on the open FC-UNCACHE bus/id/exception-crop contract
        (design LoadQueue.md:114,127); functional request/idResp/resp/bypass sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueUncache.sv
      line: 1624
      group:
        scope: source-line
      status: optional
      reason: Uncache bypass match and s2 request control internals depend on the open FC-UNCACHE bus/id/exception-crop contract
        (design LoadQueue.md:114,127); functional request/idResp/resp/bypass sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueUncache.sv
      line: 1630
      group:
        scope: source-line
      status: optional
      reason: Uncache bypass match and s2 request control internals depend on the open FC-UNCACHE bus/id/exception-crop contract
        (design LoadQueue.md:114,127); functional request/idResp/resp/bypass sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueUncache.sv
      line: 1639
      group:
        scope: source-line
      status: optional
      reason: Uncache bypass match and s2 request control internals depend on the open FC-UNCACHE bus/id/exception-crop contract
        (design LoadQueue.md:114,127); functional request/idResp/resp/bypass sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueUncache.sv
      line: 1645
      group:
        scope: source-line
      status: optional
      reason: Uncache bypass match and s2 request control internals depend on the open FC-UNCACHE bus/id/exception-crop contract
        (design LoadQueue.md:114,127); functional request/idResp/resp/bypass sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueUncache.sv
      line: 1648
      group:
        scope: source-line
      status: optional
      reason: Uncache bypass match and s2 request control internals depend on the open FC-UNCACHE bus/id/exception-crop contract
        (design LoadQueue.md:114,127); functional request/idResp/resp/bypass sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueUncache.sv
      line: 1657
      group:
        scope: source-line
      status: optional
      reason: Uncache bypass match and s2 request control internals depend on the open FC-UNCACHE bus/id/exception-crop contract
        (design LoadQueue.md:114,127); functional request/idResp/resp/bypass sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueUncache.sv
      line: 1660
      group:
        scope: source-line
      status: optional
      reason: Uncache bypass match and s2 request control internals depend on the open FC-UNCACHE bus/id/exception-crop contract
        (design LoadQueue.md:114,127); functional request/idResp/resp/bypass sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueUncache.sv
      line: 1666
      group:
        scope: source-line
      status: optional
      reason: Uncache bypass match and s2 request control internals depend on the open FC-UNCACHE bus/id/exception-crop contract
        (design LoadQueue.md:114,127); functional request/idResp/resp/bypass sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueUncache.sv
      line: 1669
      group:
        scope: source-line
      status: optional
      reason: Uncache bypass match and s2 request control internals depend on the open FC-UNCACHE bus/id/exception-crop contract
        (design LoadQueue.md:114,127); functional request/idResp/resp/bypass sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueUncache.sv
      line: 1684
      group:
        scope: source-line
      status: optional
      reason: Uncache bypass match and s2 request control internals depend on the open FC-UNCACHE bus/id/exception-crop contract
        (design LoadQueue.md:114,127); functional request/idResp/resp/bypass sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueUncache.sv
      line: 1687
      group:
        scope: source-line
      status: optional
      reason: Uncache bypass match and s2 request control internals depend on the open FC-UNCACHE bus/id/exception-crop contract
        (design LoadQueue.md:114,127); functional request/idResp/resp/bypass sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueUncache.sv
      line: 1693
      group:
        scope: source-line
      status: optional
      reason: Uncache bypass match and s2 request control internals depend on the open FC-UNCACHE bus/id/exception-crop contract
        (design LoadQueue.md:114,127); functional request/idResp/resp/bypass sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueUncache.sv
      line: 1696
      group:
        scope: source-line
      status: optional
      reason: Uncache bypass match and s2 request control internals depend on the open FC-UNCACHE bus/id/exception-crop contract
        (design LoadQueue.md:114,127); functional request/idResp/resp/bypass sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueUncache.sv
      line: 1702
      group:
        scope: source-line
      status: optional
      reason: Uncache bypass match and s2 request control internals depend on the open FC-UNCACHE bus/id/exception-crop contract
        (design LoadQueue.md:114,127); functional request/idResp/resp/bypass sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueUncache.sv
      line: 1705
      group:
        scope: source-line
      status: optional
      reason: Uncache bypass match and s2 request control internals depend on the open FC-UNCACHE bus/id/exception-crop contract
        (design LoadQueue.md:114,127); functional request/idResp/resp/bypass sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueUncache.sv
      line: 1734
      group:
        scope: source-line
      status: optional
      reason: Uncache bypass match and s2 request control internals depend on the open FC-UNCACHE bus/id/exception-crop contract
        (design LoadQueue.md:114,127); functional request/idResp/resp/bypass sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueUncache.sv
      line: 1746
      group:
        scope: source-line
      status: optional
      reason: Uncache bypass match and s2 request control internals depend on the open FC-UNCACHE bus/id/exception-crop contract
        (design LoadQueue.md:114,127); functional request/idResp/resp/bypass sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueUncache.sv
      line: 1761
      group:
        scope: source-line
      status: optional
      reason: Uncache bypass match and s2 request control internals depend on the open FC-UNCACHE bus/id/exception-crop contract
        (design LoadQueue.md:114,127); functional request/idResp/resp/bypass sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueUncache.sv
      line: 1770
      group:
        scope: source-line
      status: optional
      reason: Uncache bypass match and s2 request control internals depend on the open FC-UNCACHE bus/id/exception-crop contract
        (design LoadQueue.md:114,127); functional request/idResp/resp/bypass sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueUncache.sv
      line: 1773
      group:
        scope: source-line
      status: optional
      reason: Uncache bypass match and s2 request control internals depend on the open FC-UNCACHE bus/id/exception-crop contract
        (design LoadQueue.md:114,127); functional request/idResp/resp/bypass sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueUncache.sv
      line: 1776
      group:
        scope: source-line
      status: optional
      reason: Uncache bypass match and s2 request control internals depend on the open FC-UNCACHE bus/id/exception-crop contract
        (design LoadQueue.md:114,127); functional request/idResp/resp/bypass sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueUncache.sv
      line: 1779
      group:
        scope: source-line
      status: optional
      reason: Uncache bypass match and s2 request control internals depend on the open FC-UNCACHE bus/id/exception-crop contract
        (design LoadQueue.md:114,127); functional request/idResp/resp/bypass sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueUncache.sv
      line: 1788
      group:
        scope: source-line
      status: optional
      reason: Uncache bypass match and s2 request control internals depend on the open FC-UNCACHE bus/id/exception-crop contract
        (design LoadQueue.md:114,127); functional request/idResp/resp/bypass sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueUncache.sv
      line: 1791
      group:
        scope: source-line
      status: optional
      reason: Uncache bypass match and s2 request control internals depend on the open FC-UNCACHE bus/id/exception-crop contract
        (design LoadQueue.md:114,127); functional request/idResp/resp/bypass sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueUncache.sv
      line: 1794
      group:
        scope: source-line
      status: optional
      reason: Uncache bypass match and s2 request control internals depend on the open FC-UNCACHE bus/id/exception-crop contract
        (design LoadQueue.md:114,127); functional request/idResp/resp/bypass sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueUncache.sv
      line: 1800
      group:
        scope: source-line
      status: optional
      reason: Uncache bypass match and s2 request control internals depend on the open FC-UNCACHE bus/id/exception-crop contract
        (design LoadQueue.md:114,127); functional request/idResp/resp/bypass sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueUncache.sv
      line: 1809
      group:
        scope: source-line
      status: optional
      reason: Uncache bypass match and s2 request control internals depend on the open FC-UNCACHE bus/id/exception-crop contract
        (design LoadQueue.md:114,127); functional request/idResp/resp/bypass sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueUncache.sv
      line: 1812
      group:
        scope: source-line
      status: optional
      reason: Uncache bypass match and s2 request control internals depend on the open FC-UNCACHE bus/id/exception-crop contract
        (design LoadQueue.md:114,127); functional request/idResp/resp/bypass sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueUncache.sv
      line: 1825
      group:
        scope: source-line
      status: optional
      reason: Uncache bypass match and s2 request control internals depend on the open FC-UNCACHE bus/id/exception-crop contract
        (design LoadQueue.md:114,127); functional request/idResp/resp/bypass sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueUncache.sv
      line: 1826
      group:
        scope: source-line
      status: optional
      reason: Uncache bypass match and s2 request control internals depend on the open FC-UNCACHE bus/id/exception-crop contract
        (design LoadQueue.md:114,127); functional request/idResp/resp/bypass sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueUncache.sv
      line: 1853
      group:
        scope: source-line
      status: optional
      reason: Uncache bypass match and s2 request control internals depend on the open FC-UNCACHE bus/id/exception-crop contract
        (design LoadQueue.md:114,127); functional request/idResp/resp/bypass sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LoadQueueUncache.sv
      line: 1885
      group:
        scope: source-line
      status: optional
      reason: Uncache bypass match and s2 request control internals depend on the open FC-UNCACHE bus/id/exception-crop contract
        (design LoadQueue.md:114,127); functional request/idResp/resp/bypass sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqMaskModule.sv
      line: 58
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqMaskModule.sv
      line: 116
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqMaskModule.sv
      line: 117
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqMaskModule.sv
      line: 118
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqMaskModule.sv
      line: 121
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqMaskModule.sv
      line: 123
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqMaskModule.sv
      line: 124
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqMaskModule.sv
      line: 127
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqMaskModule.sv
      line: 130
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqMaskModule.sv
      line: 132
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqMaskModule.sv
      line: 133
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqMaskModule.sv
      line: 134
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqMaskModule.sv
      line: 135
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqMaskModule.sv
      line: 138
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqMaskModule.sv
      line: 139
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqMaskModule.sv
      line: 141
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqMaskModule.sv
      line: 142
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqMaskModule.sv
      line: 143
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqMaskModule.sv
      line: 144
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqMaskModule.sv
      line: 147
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqMaskModule.sv
      line: 149
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqMaskModule.sv
      line: 150
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqMaskModule.sv
      line: 154
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqMaskModule.sv
      line: 156
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqMaskModule.sv
      line: 158
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqMaskModule.sv
      line: 159
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqMaskModule.sv
      line: 161
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqMaskModule.sv
      line: 164
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqMaskModule.sv
      line: 165
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqMaskModule.sv
      line: 166
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqMaskModule.sv
      line: 167
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqMaskModule.sv
      line: 169
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqMaskModule.sv
      line: 301
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqMaskModule.sv
      line: 302
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqMaskModule.sv
      line: 303
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule.sv
      line: 523
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule.sv
      line: 524
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule.sv
      line: 525
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule.sv
      line: 526
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule.sv
      line: 527
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule.sv
      line: 528
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule.sv
      line: 529
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule.sv
      line: 531
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule.sv
      line: 532
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule.sv
      line: 533
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule.sv
      line: 537
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule.sv
      line: 539
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule.sv
      line: 540
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule.sv
      line: 541
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule.sv
      line: 542
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule.sv
      line: 543
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule.sv
      line: 546
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule.sv
      line: 547
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule.sv
      line: 548
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule.sv
      line: 549
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule.sv
      line: 550
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule.sv
      line: 551
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule.sv
      line: 552
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule.sv
      line: 555
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule.sv
      line: 557
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule.sv
      line: 558
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule.sv
      line: 560
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule.sv
      line: 562
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule.sv
      line: 563
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule.sv
      line: 565
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule.sv
      line: 566
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule.sv
      line: 567
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule.sv
      line: 568
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule.sv
      line: 569
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule.sv
      line: 571
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule.sv
      line: 572
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule.sv
      line: 574
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule.sv
      line: 575
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule.sv
      line: 576
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule.sv
      line: 577
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule.sv
      line: 580
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule.sv
      line: 582
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule.sv
      line: 583
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule.sv
      line: 584
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule.sv
      line: 585
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule.sv
      line: 587
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule.sv
      line: 588
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule.sv
      line: 589
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule.sv
      line: 590
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule.sv
      line: 593
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule.sv
      line: 595
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule.sv
      line: 596
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule.sv
      line: 597
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule.sv
      line: 598
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule.sv
      line: 600
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule.sv
      line: 601
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule.sv
      line: 602
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule.sv
      line: 604
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule.sv
      line: 606
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule.sv
      line: 607
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule.sv
      line: 608
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule.sv
      line: 609
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule.sv
      line: 612
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule.sv
      line: 615
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule.sv
      line: 616
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule.sv
      line: 617
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule_1.sv
      line: 64
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule_1.sv
      line: 66
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule_1.sv
      line: 71
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule_1.sv
      line: 72
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule_1.sv
      line: 73
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule_1.sv
      line: 74
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule_1.sv
      line: 75
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule_1.sv
      line: 78
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule_1.sv
      line: 79
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule_1.sv
      line: 80
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule_1.sv
      line: 88
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule_1.sv
      line: 89
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule_1.sv
      line: 90
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule_1.sv
      line: 98
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule_1.sv
      line: 102
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule_1.sv
      line: 103
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule_1.sv
      line: 104
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule_1.sv
      line: 105
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule_1.sv
      line: 111
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule_1.sv
      line: 114
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule_1.sv
      line: 115
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule_1.sv
      line: 118
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule_1.sv
      line: 121
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule_1.sv
      line: 122
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule_1.sv
      line: 124
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule_1.sv
      line: 128
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule_1.sv
      line: 140
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule_1.sv
      line: 148
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule_1.sv
      line: 150
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule_1.sv
      line: 151
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule_1.sv
      line: 152
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule_1.sv
      line: 155
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule_1.sv
      line: 159
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule_1.sv
      line: 160
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule_1.sv
      line: 161
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule_1.sv
      line: 164
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule_1.sv
      line: 166
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule_1.sv
      line: 172
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule_1.sv
      line: 303
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule_1.sv
      line: 304
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/LqPAddrModule_1.sv
      line: 305
      group:
        scope: source-line
      status: optional
      reason: LqPAddrModule/LqMaskModule store-address byte-compare and violation-mask intermediates depend on open FC-RAR/FC-RAW
        compare rules and the StoreQueue address/data-ready producer contract (design LoadQueue.md:112,125,126); toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/PipelineRegModule.sv
      line: 59
      group:
        scope: source-line
      status: justified
      reason: Uncache request id is the entry index 0..15 (LoadQueueUncache.sv:6808-6840 priority mux constants 7'h0..7'hF), so
        upper id bits [6:4] are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/PipelineRegModule.sv
      line: 67
      group:
        scope: source-line
      status: justified
      reason: 'Constant tie-off in generated RTL: LoadQueueUncache.sv:6704 io_in_bits_cmd=5''h0 and LoadQueueUncache.sv:6773 io_in_bits_data=64''h0,
        so the uncache request cmd/data bits are structurally constant zero in this build.'
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/PipelineRegModule.sv
      line: 70
      group:
        scope: source-line
      status: justified
      reason: 'Constant tie-off in generated RTL: LoadQueueUncache.sv:6704 io_in_bits_cmd=5''h0 and LoadQueueUncache.sv:6773 io_in_bits_data=64''h0,
        so the uncache request cmd/data bits are structurally constant zero in this build.'
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/PipelineRegModule.sv
      line: 72
      group:
        scope: source-line
      status: justified
      reason: Uncache request id is the entry index 0..15 (LoadQueueUncache.sv:6808-6840 priority mux constants 7'h0..7'hF), so
        upper id bits [6:4] are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/PipelineRegModule.sv
      line: 87
      group:
        scope: source-line
      status: optional
      reason: Uncache bypass match and s2 request control internals depend on the open FC-UNCACHE bus/id/exception-crop contract
        (design LoadQueue.md:114,127); functional request/idResp/resp/bypass sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/PipelineRegModule.sv
      line: 89
      group:
        scope: source-line
      status: optional
      reason: Uncache bypass match and s2 request control internals depend on the open FC-UNCACHE bus/id/exception-crop contract
        (design LoadQueue.md:114,127); functional request/idResp/resp/bypass sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/TwoLevelRRArbiter_1.sv
      line: 217
      group:
        scope: source-line
      status: optional
      reason: Arbiter internal value/id bits are reachable only under specific multi-entry wakeup timing of the open bus/wakeup
        producer contract (design LoadQueue.md:111-114,127); arbitration functional scenarios passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry.sv
      line: 62
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry.sv
      line: 128
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry.sv
      line: 131
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry.sv
      line: 153
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry.sv
      line: 221
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry.sv
      line: 224
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_1.sv
      line: 62
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_1.sv
      line: 65
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_1.sv
      line: 132
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_1.sv
      line: 133
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_1.sv
      line: 151
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_1.sv
      line: 184
      group:
        scope: source-line
      status: optional
      reason: UncacheEntry per-entry needFlushReg/slaveId/lqIdx response fields depend on the open FC-REDIR/FC-UNCACHE bus and
        flush contract (design LoadQueue.md:122,127,131); payload/MMIO/NC sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_1.sv
      line: 225
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_1.sv
      line: 226
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_10.sv
      line: 62
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_10.sv
      line: 156
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_10.sv
      line: 184
      group:
        scope: source-line
      status: optional
      reason: UncacheEntry per-entry needFlushReg/slaveId/lqIdx response fields depend on the open FC-REDIR/FC-UNCACHE bus and
        flush contract (design LoadQueue.md:122,127,131); payload/MMIO/NC sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_11.sv
      line: 65
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_11.sv
      line: 135
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_11.sv
      line: 150
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_11.sv
      line: 154
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_11.sv
      line: 184
      group:
        scope: source-line
      status: optional
      reason: UncacheEntry per-entry needFlushReg/slaveId/lqIdx response fields depend on the open FC-REDIR/FC-UNCACHE bus and
        flush contract (design LoadQueue.md:122,127,131); payload/MMIO/NC sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_11.sv
      line: 227
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_12.sv
      line: 62
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_12.sv
      line: 153
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_12.sv
      line: 155
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_12.sv
      line: 156
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_12.sv
      line: 157
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_13.sv
      line: 62
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_13.sv
      line: 128
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_13.sv
      line: 131
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_13.sv
      line: 136
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_13.sv
      line: 151
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_13.sv
      line: 152
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_13.sv
      line: 153
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_13.sv
      line: 156
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_13.sv
      line: 222
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_13.sv
      line: 224
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_13.sv
      line: 228
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_14.sv
      line: 62
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_14.sv
      line: 65
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_14.sv
      line: 131
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_14.sv
      line: 135
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_14.sv
      line: 154
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_14.sv
      line: 184
      group:
        scope: source-line
      status: optional
      reason: UncacheEntry per-entry needFlushReg/slaveId/lqIdx response fields depend on the open FC-REDIR/FC-UNCACHE bus and
        flush contract (design LoadQueue.md:122,127,131); payload/MMIO/NC sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_14.sv
      line: 224
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_14.sv
      line: 227
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_15.sv
      line: 62
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_15.sv
      line: 127
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_15.sv
      line: 130
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_15.sv
      line: 154
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_15.sv
      line: 221
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_15.sv
      line: 223
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_2.sv
      line: 62
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_2.sv
      line: 127
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_2.sv
      line: 128
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_2.sv
      line: 131
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_2.sv
      line: 132
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_2.sv
      line: 133
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_2.sv
      line: 151
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_2.sv
      line: 184
      group:
        scope: source-line
      status: optional
      reason: UncacheEntry per-entry needFlushReg/slaveId/lqIdx response fields depend on the open FC-REDIR/FC-UNCACHE bus and
        flush contract (design LoadQueue.md:122,127,131); payload/MMIO/NC sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_2.sv
      line: 221
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_2.sv
      line: 222
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_2.sv
      line: 224
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_2.sv
      line: 225
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_2.sv
      line: 226
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_3.sv
      line: 65
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_3.sv
      line: 128
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_3.sv
      line: 150
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_3.sv
      line: 155
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_3.sv
      line: 222
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_4.sv
      line: 133
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_4.sv
      line: 136
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_4.sv
      line: 155
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_4.sv
      line: 226
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_4.sv
      line: 228
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_5.sv
      line: 62
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_5.sv
      line: 65
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_5.sv
      line: 127
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_5.sv
      line: 128
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_5.sv
      line: 131
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_5.sv
      line: 135
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_5.sv
      line: 150
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_5.sv
      line: 151
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_5.sv
      line: 157
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_5.sv
      line: 184
      group:
        scope: source-line
      status: optional
      reason: UncacheEntry per-entry needFlushReg/slaveId/lqIdx response fields depend on the open FC-REDIR/FC-UNCACHE bus and
        flush contract (design LoadQueue.md:122,127,131); payload/MMIO/NC sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_5.sv
      line: 221
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_5.sv
      line: 222
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_5.sv
      line: 224
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_5.sv
      line: 227
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_6.sv
      line: 62
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_6.sv
      line: 127
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_6.sv
      line: 131
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_6.sv
      line: 132
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_6.sv
      line: 133
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_6.sv
      line: 135
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_6.sv
      line: 150
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_6.sv
      line: 152
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_6.sv
      line: 156
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_6.sv
      line: 221
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_6.sv
      line: 224
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_6.sv
      line: 225
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_6.sv
      line: 226
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_6.sv
      line: 227
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_7.sv
      line: 128
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_7.sv
      line: 133
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_7.sv
      line: 154
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_7.sv
      line: 156
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_7.sv
      line: 184
      group:
        scope: source-line
      status: optional
      reason: UncacheEntry per-entry needFlushReg/slaveId/lqIdx response fields depend on the open FC-REDIR/FC-UNCACHE bus and
        flush contract (design LoadQueue.md:122,127,131); payload/MMIO/NC sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_7.sv
      line: 222
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_7.sv
      line: 226
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_8.sv
      line: 60
      group:
        scope: source-line
      status: optional
      reason: UncacheEntry per-entry needFlushReg/slaveId/lqIdx response fields depend on the open FC-REDIR/FC-UNCACHE bus and
        flush contract (design LoadQueue.md:122,127,131); payload/MMIO/NC sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_8.sv
      line: 65
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_8.sv
      line: 131
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_8.sv
      line: 174
      group:
        scope: source-line
      status: optional
      reason: UncacheEntry per-entry needFlushReg/slaveId/lqIdx response fields depend on the open FC-REDIR/FC-UNCACHE bus and
        flush contract (design LoadQueue.md:122,127,131); payload/MMIO/NC sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_8.sv
      line: 184
      group:
        scope: source-line
      status: optional
      reason: UncacheEntry per-entry needFlushReg/slaveId/lqIdx response fields depend on the open FC-REDIR/FC-UNCACHE bus and
        flush contract (design LoadQueue.md:122,127,131); payload/MMIO/NC sweeps passed and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_8.sv
      line: 224
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_9.sv
      line: 62
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_9.sv
      line: 65
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_9.sv
      line: 128
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_9.sv
      line: 132
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_9.sv
      line: 135
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_9.sv
      line: 150
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_9.sv
      line: 154
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_9.sv
      line: 222
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_9.sv
      line: 225
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/UncacheEntry_9.sv
      line: 227
      group:
        scope: source-line
      status: justified
      reason: Uncache enqueue qualification requires the s2 request exceptionVec bits to be zero (LoadQueueUncache.sv:1280-1288,
        1312-1316, 1340-1344), so exception bits on legal uncache entries are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 125
      group:
        scope: source-line
      status: optional
      reason: Redirect/cancel tracking internals (needCancel/lastNeedCancel, credit snapshot, redirect/lqDeq recovery state) depend
        on the open FC-REDIR contract and deferred redirect scenarios (design LoadQueue.md:122; verification matrix redirect/deferred
        rows); conservation-only redirect sweeps were added and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 896
      group:
        scope: source-line
      status: optional
      reason: Redirect/cancel tracking internals (needCancel/lastNeedCancel, credit snapshot, redirect/lqDeq recovery state) depend
        on the open FC-REDIR contract and deferred redirect scenarios (design LoadQueue.md:122; verification matrix redirect/deferred
        rows); conservation-only redirect sweeps were added and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 908
      group:
        scope: source-line
      status: optional
      reason: Redirect/cancel tracking internals (needCancel/lastNeedCancel, credit snapshot, redirect/lqDeq recovery state) depend
        on the open FC-REDIR contract and deferred redirect scenarios (design LoadQueue.md:122; verification matrix redirect/deferred
        rows); conservation-only redirect sweeps were added and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 920
      group:
        scope: source-line
      status: optional
      reason: Redirect/cancel tracking internals (needCancel/lastNeedCancel, credit snapshot, redirect/lqDeq recovery state) depend
        on the open FC-REDIR contract and deferred redirect scenarios (design LoadQueue.md:122; verification matrix redirect/deferred
        rows); conservation-only redirect sweeps were added and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 932
      group:
        scope: source-line
      status: optional
      reason: Redirect/cancel tracking internals (needCancel/lastNeedCancel, credit snapshot, redirect/lqDeq recovery state) depend
        on the open FC-REDIR contract and deferred redirect scenarios (design LoadQueue.md:122; verification matrix redirect/deferred
        rows); conservation-only redirect sweeps were added and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 944
      group:
        scope: source-line
      status: optional
      reason: Redirect/cancel tracking internals (needCancel/lastNeedCancel, credit snapshot, redirect/lqDeq recovery state) depend
        on the open FC-REDIR contract and deferred redirect scenarios (design LoadQueue.md:122; verification matrix redirect/deferred
        rows); conservation-only redirect sweeps were added and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 964
      group:
        scope: source-line
      status: optional
      reason: Redirect/cancel tracking internals (needCancel/lastNeedCancel, credit snapshot, redirect/lqDeq recovery state) depend
        on the open FC-REDIR contract and deferred redirect scenarios (design LoadQueue.md:122; verification matrix redirect/deferred
        rows); conservation-only redirect sweeps were added and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 967
      group:
        scope: source-line
      status: optional
      reason: Redirect/cancel tracking internals (needCancel/lastNeedCancel, credit snapshot, redirect/lqDeq recovery state) depend
        on the open FC-REDIR contract and deferred redirect scenarios (design LoadQueue.md:122; verification matrix redirect/deferred
        rows); conservation-only redirect sweeps were added and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 978
      group:
        scope: source-line
      status: optional
      reason: Redirect/cancel tracking internals (needCancel/lastNeedCancel, credit snapshot, redirect/lqDeq recovery state) depend
        on the open FC-REDIR contract and deferred redirect scenarios (design LoadQueue.md:122; verification matrix redirect/deferred
        rows); conservation-only redirect sweeps were added and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 1006
      group:
        scope: source-line
      status: optional
      reason: Redirect/cancel tracking internals (needCancel/lastNeedCancel, credit snapshot, redirect/lqDeq recovery state) depend
        on the open FC-REDIR contract and deferred redirect scenarios (design LoadQueue.md:122; verification matrix redirect/deferred
        rows); conservation-only redirect sweeps were added and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 1007
      group:
        scope: source-line
      status: optional
      reason: Redirect/cancel tracking internals (needCancel/lastNeedCancel, credit snapshot, redirect/lqDeq recovery state) depend
        on the open FC-REDIR contract and deferred redirect scenarios (design LoadQueue.md:122; verification matrix redirect/deferred
        rows); conservation-only redirect sweeps were added and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 1013
      group:
        scope: source-line
      status: optional
      reason: Redirect/cancel tracking internals (needCancel/lastNeedCancel, credit snapshot, redirect/lqDeq recovery state) depend
        on the open FC-REDIR contract and deferred redirect scenarios (design LoadQueue.md:122; verification matrix redirect/deferred
        rows); conservation-only redirect sweeps were added and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 1048
      group:
        scope: source-line
      status: optional
      reason: Redirect/cancel tracking internals (needCancel/lastNeedCancel, credit snapshot, redirect/lqDeq recovery state) depend
        on the open FC-REDIR contract and deferred redirect scenarios (design LoadQueue.md:122; verification matrix redirect/deferred
        rows); conservation-only redirect sweeps were added and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 1086
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 1180
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 1225
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 1232
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 1240
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 1248
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 1281
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 1350
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 1373
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 1417
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 1463
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 1526
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 1542
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 1550
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 1558
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 1588
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 1595
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 1648
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 1655
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 1670
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 1722
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 1730
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 1738
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 1768
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 1790
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 1798
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 1858
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 1888
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 1918
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 1948
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 1970
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 2014
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 2023
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 2032
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 2041
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 2050
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 2087
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 2096
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 2123
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 2169
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 2178
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 2242
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 2269
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 2333
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 2342
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 2388
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 2406
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 2415
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 2461
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 2470
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 2488
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 2525
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 2543
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 2607
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 2616
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 2625
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 2634
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 2698
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 2744
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 2771
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 2826
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 2835
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 2844
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 2917
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 2963
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 2999
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 3036
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 3054
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 3118
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 3127
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 3136
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 3191
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 3200
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 3209
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 3273
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 3282
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 3291
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 3337
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 3346
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 3364
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 3419
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 3428
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 3492
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 3547
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 3556
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 3574
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 3629
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 3656
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 3766
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 3775
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 3793
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 3839
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 3848
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 3857
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 3866
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 3875
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 3921
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 3930
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 4012
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 4058
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 4094
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 4140
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 4240
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 4277
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 4304
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 4368
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 4377
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 4450
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 4505
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 4514
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 4523
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 4578
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 4587
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 4642
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 4715
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 4751
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 4797
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 4824
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 4870
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 4888
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 4934
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 4943
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 4961
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 5007
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 5025
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 5089
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 5107
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 5162
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 5244
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 5253
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 5326
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 5381
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 5390
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 5408
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 5445
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 5454
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 5463
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 5559
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 5595
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 5632
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 5668
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 5714
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 5723
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 5741
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 5796
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 5814
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 5851
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 5924
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 6097
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 6106
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 6152
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 6170
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 6179
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 6216
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 6234
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 6243
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 6252
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 6307
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 6325
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 6398
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 6435
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 6444
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 6471
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 6508
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 6517
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 6526
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 6581
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 6590
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 6654
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 6672
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 6690
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 6745
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 6754
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 6763
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 6809
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 6818
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 6827
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 6836
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 6891
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 6900
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 6946
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 6982
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 7019
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 7028
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 7101
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 7128
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 7265
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 7274
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 7311
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 7320
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 7338
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 7402
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 7475
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 7484
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 7530
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 7548
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 7603
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 7630
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 7676
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 7694
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 7712
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 7749
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 7767
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 7822
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 7840
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 7858
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 7895
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 7904
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 7968
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 7977
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 7986
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 8050
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 8077
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 8150
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 8223
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 8279
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 8362
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 8445
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 8492
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 8501
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 8510
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 8519
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 8593
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 8658
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 8732
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 8741
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 8779
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 8806
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 8815
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 8853
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 8871
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 8889
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 8954
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 9001
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 9010
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 9028
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 9084
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 9093
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 9102
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 9111
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 9158
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 9167
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 9176
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 9185
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 9232
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 9241
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 9371
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 9380
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 9398
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 9445
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 9454
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 9463
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 9481
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 9528
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 9537
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 9546
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 9593
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 9602
      group:
        scope: source-line
      status: optional
      reason: Per-entry VLQ enqueue-bound sequence comparison combinations depend on legal enq producer/wrap semantics left open
        in FC-VLQ-ALLOC (design LoadQueue.md:110) and go beyond the planned allocation/dequeue/wrap-120 scenarios; toggle metric
        meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 11179
      group:
        scope: source-line
      status: optional
      reason: Redirect/cancel tracking internals (needCancel/lastNeedCancel, credit snapshot, redirect/lqDeq recovery state) depend
        on the open FC-REDIR contract and deferred redirect scenarios (design LoadQueue.md:122; verification matrix redirect/deferred
        rows); conservation-only redirect sweeps were added and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 11182
      group:
        scope: source-line
      status: optional
      reason: Redirect/cancel tracking internals (needCancel/lastNeedCancel, credit snapshot, redirect/lqDeq recovery state) depend
        on the open FC-REDIR contract and deferred redirect scenarios (design LoadQueue.md:122; verification matrix redirect/deferred
        rows); conservation-only redirect sweeps were added and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 11194
      group:
        scope: source-line
      status: optional
      reason: Redirect/cancel tracking internals (needCancel/lastNeedCancel, credit snapshot, redirect/lqDeq recovery state) depend
        on the open FC-REDIR contract and deferred redirect scenarios (design LoadQueue.md:122; verification matrix redirect/deferred
        rows); conservation-only redirect sweeps were added and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/LoadQueue/VirtualLoadQueue.sv
      line: 11200
      group:
        scope: source-line
      status: optional
      reason: Redirect/cancel tracking internals (needCancel/lastNeedCancel, credit snapshot, redirect/lqDeq recovery state) depend
        on the open FC-REDIR contract and deferred redirect scenarios (design LoadQueue.md:122; verification matrix redirect/deferred
        rows); conservation-only redirect sweeps were added and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue.sv
      line: 663
      group:
        scope: source-line
      status: optional
      reason: Redirect/cancel tracking internals (needCancel/lastNeedCancel, credit snapshot, redirect/lqDeq recovery state) depend
        on the open FC-REDIR contract and deferred redirect scenarios (design LoadQueue.md:122; verification matrix redirect/deferred
        rows); conservation-only redirect sweeps were added and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue.sv
      line: 667
      group:
        scope: source-line
      status: justified
      reason: 'Replay output entrance is {4''h0, causes[6]|causes[0] ? 4''h2 : 4''h8} (LoadQueueReplay.sv:23648-23649), so bits
        0,2,4,5,6,7 are structurally constant zero.'
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue.sv
      line: 668
      group:
        scope: source-line
      status: justified
      reason: 'Replay output accessType_instrType is {1''h0, isvec ? 2''h2 : 2''h1} (LoadQueueReplay.sv:23650), so bit 2 is structurally
        constant zero.'
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue.sv
      line: 699
      group:
        scope: source-line
      status: justified
      reason: Replay output fullva is the zero-extended 50-bit vaddr (LoadQueueReplay.sv output assignment), so fullva bits [63:50]
        are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue.sv
      line: 709
      group:
        scope: source-line
      status: justified
      reason: 'Replay output entrance is {4''h0, causes[6]|causes[0] ? 4''h2 : 4''h8} (LoadQueueReplay.sv:23648-23649), so bits
        0,2,4,5,6,7 are structurally constant zero.'
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue.sv
      line: 712
      group:
        scope: source-line
      status: justified
      reason: Replay entry enqueue forces the stored uop exceptionVec bits to zero in this generated RTL (LoadQueueReplay.sv:13567-13568
        and parallel per-slot logic), so these exceptionVec bits are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue.sv
      line: 741
      group:
        scope: source-line
      status: justified
      reason: Replay output fullva is the zero-extended 50-bit vaddr (LoadQueueReplay.sv output assignment), so fullva bits [63:50]
        are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue.sv
      line: 751
      group:
        scope: source-line
      status: justified
      reason: 'Replay output entrance is {4''h0, causes[6]|causes[0] ? 4''h2 : 4''h8} (LoadQueueReplay.sv:23648-23649), so bits
        0,2,4,5,6,7 are structurally constant zero.'
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue.sv
      line: 753
      group:
        scope: source-line
      status: justified
      reason: Replay entry enqueue forces the stored uop exceptionVec bits to zero in this generated RTL (LoadQueueReplay.sv:13567-13568
        and parallel per-slot logic), so these exceptionVec bits are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue.sv
      line: 756
      group:
        scope: source-line
      status: justified
      reason: Replay entry enqueue forces the stored uop exceptionVec bits to zero in this generated RTL (LoadQueueReplay.sv:13567-13568
        and parallel per-slot logic), so these exceptionVec bits are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue.sv
      line: 783
      group:
        scope: source-line
      status: justified
      reason: Replay output fullva is the zero-extended 50-bit vaddr (LoadQueueReplay.sv output assignment), so fullva bits [63:50]
        are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue.sv
      line: 825
      group:
        scope: source-line
      status: optional
      reason: nack_rollback/exceptionInfo payload-crop bits depend on the open FC-UNCACHE/FC-RAW rollback and exception-mask contract
        (design LoadQueue.md:128-131); toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue.sv
      line: 826
      group:
        scope: source-line
      status: optional
      reason: nack_rollback/exceptionInfo payload-crop bits depend on the open FC-UNCACHE/FC-RAW rollback and exception-mask contract
        (design LoadQueue.md:128-131); toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue.sv
      line: 840
      group:
        scope: source-line
      status: justified
      reason: 'Constant tie-off in generated RTL: LoadQueueUncache.sv:6704 io_in_bits_cmd=5''h0 and LoadQueueUncache.sv:6773 io_in_bits_data=64''h0,
        so the uncache request cmd/data bits are structurally constant zero in this build.'
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue.sv
      line: 843
      group:
        scope: source-line
      status: justified
      reason: 'Constant tie-off in generated RTL: LoadQueueUncache.sv:6704 io_in_bits_cmd=5''h0 and LoadQueueUncache.sv:6773 io_in_bits_data=64''h0,
        so the uncache request cmd/data bits are structurally constant zero in this build.'
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue.sv
      line: 845
      group:
        scope: source-line
      status: justified
      reason: Uncache request id is the entry index 0..15 (LoadQueueUncache.sv:6808-6840 priority mux constants 7'h0..7'hF), so
        upper id bits [6:4] are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue.sv
      line: 866
      group:
        scope: source-line
      status: justified
      reason: Replay entry enqueue forces the stored uop exceptionVec bits to zero in this generated RTL (LoadQueueReplay.sv:13567-13568
        and parallel per-slot logic), so these exceptionVec bits are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue.sv
      line: 875
      group:
        scope: source-line
      status: optional
      reason: Top-level wrapper/core secondary observation bits depend on open protocol-domain/redirect contracts (design LoadQueue.md:128-131);
        toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue.sv
      line: 919
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue.sv
      line: 921
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue.sv
      line: 922
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue.sv
      line: 923
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue.sv
      line: 924
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue.sv
      line: 927
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue.sv
      line: 930
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue.sv
      line: 931
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue.sv
      line: 932
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue.sv
      line: 935
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue.sv
      line: 936
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue.sv
      line: 937
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue.sv
      line: 938
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue.sv
      line: 939
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue.sv
      line: 940
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue.sv
      line: 941
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue.sv
      line: 942
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue.sv
      line: 943
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue.sv
      line: 944
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue.sv
      line: 978
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue.sv
      line: 982
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue.sv
      line: 983
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue.sv
      line: 984
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue.sv
      line: 986
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue.sv
      line: 987
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue.sv
      line: 988
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue.sv
      line: 990
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue.sv
      line: 991
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue.sv
      line: 992
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue.sv
      line: 994
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue.sv
      line: 996
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue.sv
      line: 997
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue.sv
      line: 998
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue.sv
      line: 1000
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue.sv
      line: 1002
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue.sv
      line: 1003
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue.sv
      line: 1004
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue.sv
      line: 1006
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue.sv
      line: 1009
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue.sv
      line: 1010
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue.sv
      line: 1011
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue.sv
      line: 1022
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue.sv
      line: 1023
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue_top.sv
      line: 620
      group:
        scope: source-line
      status: optional
      reason: Redirect/cancel tracking internals (needCancel/lastNeedCancel, credit snapshot, redirect/lqDeq recovery state) depend
        on the open FC-REDIR contract and deferred redirect scenarios (design LoadQueue.md:122; verification matrix redirect/deferred
        rows); conservation-only redirect sweeps were added and toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue_top.sv
      line: 624
      group:
        scope: source-line
      status: justified
      reason: 'Replay output entrance is {4''h0, causes[6]|causes[0] ? 4''h2 : 4''h8} (LoadQueueReplay.sv:23648-23649), so bits
        0,2,4,5,6,7 are structurally constant zero.'
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue_top.sv
      line: 625
      group:
        scope: source-line
      status: justified
      reason: 'Replay output accessType_instrType is {1''h0, isvec ? 2''h2 : 2''h1} (LoadQueueReplay.sv:23650), so bit 2 is structurally
        constant zero.'
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue_top.sv
      line: 656
      group:
        scope: source-line
      status: justified
      reason: Replay output fullva is the zero-extended 50-bit vaddr (LoadQueueReplay.sv output assignment), so fullva bits [63:50]
        are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue_top.sv
      line: 666
      group:
        scope: source-line
      status: justified
      reason: 'Replay output entrance is {4''h0, causes[6]|causes[0] ? 4''h2 : 4''h8} (LoadQueueReplay.sv:23648-23649), so bits
        0,2,4,5,6,7 are structurally constant zero.'
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue_top.sv
      line: 669
      group:
        scope: source-line
      status: justified
      reason: Replay entry enqueue forces the stored uop exceptionVec bits to zero in this generated RTL (LoadQueueReplay.sv:13567-13568
        and parallel per-slot logic), so these exceptionVec bits are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue_top.sv
      line: 698
      group:
        scope: source-line
      status: justified
      reason: Replay output fullva is the zero-extended 50-bit vaddr (LoadQueueReplay.sv output assignment), so fullva bits [63:50]
        are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue_top.sv
      line: 708
      group:
        scope: source-line
      status: justified
      reason: 'Replay output entrance is {4''h0, causes[6]|causes[0] ? 4''h2 : 4''h8} (LoadQueueReplay.sv:23648-23649), so bits
        0,2,4,5,6,7 are structurally constant zero.'
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue_top.sv
      line: 710
      group:
        scope: source-line
      status: justified
      reason: Replay entry enqueue forces the stored uop exceptionVec bits to zero in this generated RTL (LoadQueueReplay.sv:13567-13568
        and parallel per-slot logic), so these exceptionVec bits are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue_top.sv
      line: 713
      group:
        scope: source-line
      status: justified
      reason: Replay entry enqueue forces the stored uop exceptionVec bits to zero in this generated RTL (LoadQueueReplay.sv:13567-13568
        and parallel per-slot logic), so these exceptionVec bits are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue_top.sv
      line: 740
      group:
        scope: source-line
      status: justified
      reason: Replay output fullva is the zero-extended 50-bit vaddr (LoadQueueReplay.sv output assignment), so fullva bits [63:50]
        are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue_top.sv
      line: 782
      group:
        scope: source-line
      status: optional
      reason: nack_rollback/exceptionInfo payload-crop bits depend on the open FC-UNCACHE/FC-RAW rollback and exception-mask contract
        (design LoadQueue.md:128-131); toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue_top.sv
      line: 783
      group:
        scope: source-line
      status: optional
      reason: nack_rollback/exceptionInfo payload-crop bits depend on the open FC-UNCACHE/FC-RAW rollback and exception-mask contract
        (design LoadQueue.md:128-131); toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue_top.sv
      line: 797
      group:
        scope: source-line
      status: justified
      reason: 'Constant tie-off in generated RTL: LoadQueueUncache.sv:6704 io_in_bits_cmd=5''h0 and LoadQueueUncache.sv:6773 io_in_bits_data=64''h0,
        so the uncache request cmd/data bits are structurally constant zero in this build.'
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue_top.sv
      line: 800
      group:
        scope: source-line
      status: justified
      reason: 'Constant tie-off in generated RTL: LoadQueueUncache.sv:6704 io_in_bits_cmd=5''h0 and LoadQueueUncache.sv:6773 io_in_bits_data=64''h0,
        so the uncache request cmd/data bits are structurally constant zero in this build.'
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue_top.sv
      line: 802
      group:
        scope: source-line
      status: justified
      reason: Uncache request id is the entry index 0..15 (LoadQueueUncache.sv:6808-6840 priority mux constants 7'h0..7'hF), so
        upper id bits [6:4] are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue_top.sv
      line: 823
      group:
        scope: source-line
      status: justified
      reason: Replay entry enqueue forces the stored uop exceptionVec bits to zero in this generated RTL (LoadQueueReplay.sv:13567-13568
        and parallel per-slot logic), so these exceptionVec bits are structurally constant zero.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue_top.sv
      line: 832
      group:
        scope: source-line
      status: optional
      reason: Top-level wrapper/core secondary observation bits depend on open protocol-domain/redirect contracts (design LoadQueue.md:128-131);
        toggle metric meets 90%.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue_top.sv
      line: 876
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue_top.sv
      line: 878
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue_top.sv
      line: 879
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue_top.sv
      line: 880
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue_top.sv
      line: 881
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue_top.sv
      line: 884
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue_top.sv
      line: 887
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue_top.sv
      line: 888
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue_top.sv
      line: 889
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue_top.sv
      line: 892
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue_top.sv
      line: 893
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue_top.sv
      line: 894
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue_top.sv
      line: 895
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue_top.sv
      line: 896
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue_top.sv
      line: 897
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue_top.sv
      line: 898
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue_top.sv
      line: 899
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue_top.sv
      line: 900
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
    - metric: toggle
      build: 7f37d9e5d480282ee4ef5b68709b508ae5397f39f06295c52a23e6347a6e63c3
      source: /home/piyan/XS/workspace_new/task-12@LoadQueue@toffee-ut@ut@LoadQueue_continue/ut_project/dut/LoadQueue/LoadQueue_top.sv
      line: 901
      group:
        scope: source-line
      status: optional
      reason: Perf counters/registers are diagnostic-only per design spec LoadQueue.md FC-TOP-GLUE (27 perf outputs are auxiliary
        observation); verification matrix does not make them required obligations, and the toggle threshold is met.
```
