
# LoadQueueReplay 分阶段复核证据

## 来源与范围

本文件记录 LoadQueueReplay Toffee UT 的复核证据。当前条目对应综合复核与残余阶段（19-verification_review_and_summary）：对当前签名全量 results/20261226T020915Z-32bcc142 全量对账需求、场景矩阵、实际比较、静态候选状态、功能覆盖目标与已启用原生覆盖审阅，并保留 refine_tests、random、line_coverage 历史有效证据及完整 uncovered 列表。

```yaml
kind: stage_evidence
dut: LoadQueueReplay
reviews:
  refine_tests:
    run: results/20261226T020915Z-32bcc142
    source: ut_project/docs/spec/verification/LoadQueueReplay.md
    observation: |
      当前签名全量 results/20261226T020915Z-32bcc142（full_selection=true，seed=404775，95 tests：94 PASS / 1 FAIL / 0 ERROR / 0 UNCERTAIN；functional 72 项中 71 PASS / 1 FAIL，selftest 23 项全 PASS）功能覆盖 100.0%、covered=true，全部 16 个正式覆盖组 goal_met=true。42 个 active 场景在 cases.json 中均有至少一个真实 PASS 节点；唯一 FAIL 为保留的 tests/test_static_candidates.py::test_static_s1_same_slot_refeed_payload_stable（SC-HOLD-BACKPRESSURE-STABLE，unconfirmed，不掩盖/不改判），该场景另有 2 个 PASS 节点。阶段 15 之后新增的 tests/test_random_scenarios.py（13 个 random 节点）与 tests/test_lane_sweep_coverage.py（2 个节点）在当前全量均 PASS。
      以下为阶段 15 针对当时上一全量 results/20261225T184953Z-30738384 的 5 个未达标组逐零点复核并修正/补测的历史证据（测试源码哈希在当前签名全量 receipt 中未变，相关节点在当前全量仍通过）：
      1) lqr.select.control / cooldown_state redirect_recovery：SC-COOLDOWN-THRESHOLD 原测试仅持续 ready 连续握手，未覆盖 ready 打断与 redirect 恢复。新增 5 次握手后 ready=0 两拍打断（独立断言恢复后仍需 >=12 次连续握手才出现冷却间隔，证明计数归零），并在冷却窗口施加非匹配 redirect 后继续握手；独立预期仍为握手历史/冷却模型，测试断言唯一握手与 payload 比较、占用结清。定向 run results/20261226T010917Z-146ed2dd 与全量中 redirect_recovery=1、interrupt_resets_zero>=4、counter_wrap_16=1。
      2) lqr.cause.unlock / enq_fast_data：SC-CAUSE-FF-ENQ-FAST Positive B 原把 storeDataWakeup 与 C_FF 入队放同一拍，实际命中的是驻留延迟唤醒路径而非入队当拍延迟快路径（observer 以 enq 拍前已寄存的 wakeup 匹配分类 ENQ_FAST）。改为先一拍 pulse 匹配 data_inv_sq_idx 的 storeDataWakeup，下一拍再入队且不再补 wakeup；若入队快路径失效槽位将永不解除，从而与驻留路径可区分。定向/全量中 enq_fast_data=1。
      3) lqr.payload / scalar_size_class(size_1b,size_2b,size_16b)、vector_aligned_type_class(low,high)、exception_vec_cleared(input_zero_output_zero)：原测试只覆盖 fuOpType=0x4/0x6 与 alignedType=3 及 exceptionVec 输入全 1。新增 SC-PAYLOAD-SCALAR 参数化用例覆盖 fuOpType[3:1]=0..4（1B/2B/4B/8B/16B，含跨 16B vaddr 样本），新增全零 exceptionVec 输入用例断言导出 5 位仍为 0；新增 SC-PAYLOAD-VECTOR 参数化用例覆盖 alignedType 0/1/5 的低/中/高类与保存 mask 保留。全部经 expected_replay_payload 独立保存记录逐字段比较并完成反馈释放。定向/全量中 size_1b=size_2b=size_16b=1、low/high>0、input_zero_output_zero=1。
      4) lqr.special.mode / former_latter_change_exit：observer 原 moved 判定只比较 robHeadPtr flag/value，漏掉 isFormer 变化，与 RTL _borrowAllowed_T 及设计规格 LRQ-SPECIAL（同槽含 isFormer）不一致；修正为比较完整 (flag,value,isFormer)，并新增退出用例仅翻转 isFormer 断言 specialMode 清零。全量中 former_latter_change_exit=1。
      5) lqr.special.mode / premature_not_load_no_entry、rob_head_wrap_exit、same_slot_refeedback_keeps_counter：SC-SPECIAL-ENTRY-EXIT 新增 100 周期后 robHeadIsLoad 下降的反例（不进 specialMode）、0xFF->0x00+flag 回绕退出用例、以及入队驻留中途同槽 isLoadReplay=1/need_rep=1 refeed 后仍按 2048 周期边界进入 specialMode（证明反馈不重置驻留计数）。全量中三者计数均为 1。
      6) lqr.special.control / ldwb_progressed_next_selected：SC-SPECIAL-SELECTION-LIMIT 新增第三槽位，在 specialMode 保持有效期间推进 ldWbPtr 0x20->0x21 使下一匹配槽被选择，并验证非匹配槽仍阻塞、退出 specialMode 后剩余槽恢复正常选择。全量中 ldwb_progressed_next_selected=1。
      逐场景断言与完成义务复核（当前全量复核）：42 个 active 场景在 cases.json 中均有真实通过节点（参数化与新增节点均带 @pytest.mark.scenario 并真实驱动 DUT、经 expected_replay_payload/独立账本比较、最后 finish(require_settled=True) 结清全部 UID）；23 个自检节点全部 PASS；仅保留 1 个 static candidate FAIL，未放宽断言、未删除 bin 或降低 goal。
    next_action: 当前功能覆盖目标已达成，但整体交付保持 INCOMPLETE/FAIL：保留 1 个 static candidate FAIL（test_static_s1_same_slot_refeed_payload_stable，unconfirmed，缺独立确认与同轮波形）不计 PASS；未验证项仍为 deferred 的 SC-CAPACITY-DOC-BASELINE（120 项/3x40 基线冲突待独立文档）与 out-of-domain 的 SC-CAPACITY-OOD-INDEX、SC-OWNER-OOD-FEEDBACK、SC-CAUSE-OOD-MF，以及验证规格已登记的 OBS-* 残余（未导出字段/未复位寄存器初值/精确拍相位等）；不将其计为 PASS。
  random:
    source: ut_project/docs/spec/verification/LoadQueueReplay.md#大空间与组合策略
    observation: 当前签名全量 results/20261226T020915Z-32bcc142（full_selection=true，seed=404775，95 tests：94 PASS / 1 FAIL）中，13
      个 @pytest.mark.random 真实 DUT 节点全部 PASS，且每例 roles=[random]、selftest=false、declared_native_seed=404775 与请求种子一致；唯一 FAIL 为阶段
      16 保留的 tests/test_static_candidates.py::test_static_s1_same_slot_refeed_payload_stable（LRQ-HOLD 依据仍 inferred、无波形），未掩盖或重分类。逐场景判断约束随机是否增加输入/历史/组合空间：仅对多
      lane 并发与背压×握手×换入（SC-BANK-PARALLEL-3LANE、SC-HOLD-BACKPRESSURE-STABLE、SC-HOLD-SEND-AND-RELOAD）、分配与回收/redirect/反馈竞争（SC-ALLOC-SPARSE、SC-ALLOC-CONTIG-REFILL、SC-RECYCLE-MULTI-ROUND、SC-REDIRECT-CANCEL-STATES、SC-REDIRECT-RELEASE-OVERLAP、SC-OWNER-LIFECYCLE）、较大字段/组合空间（SC-PAYLOAD-SCALAR、SC-PAYLOAD-VECTOR、SC-PAYLOAD-ENTRANCE-FLAGS）以及负向隔离噪声（SC-IDLE-NEGATIVE-ISOLATION）共
      13 个场景新增随机用例；其余 33 个已声明场景（含 29 个 active 的确定性/有限穷举/相位推断类、1 个 deferred、3 个 out-of-domain）按各 strategies.reason 判为 not-applicable。随机用例均通过
      rng fixture 读取 native_dut 声明的 toffee_ut_seed 并驱动 random.Random(seed)，使用现有事务账本/expected_replay_payload 逐次 env.check_replay
      比较完整导出 payload、逐 UID 跟踪可调度资格与重复调度、并调用 finish(require_settled=True) 结清；未以随机命中或覆盖 bin 代替独立比较。定向复跑 results/20261226T015243Z-ec093d5d
      与全量节点一致。另观察到一项合同边界：重用槽位时若旧 owner 曾以 handledByMSHR=1 写入 missMSHRId，而新 owner 以 handledByMSHR=0 入队，DUT 输出保留旧 missMSHRId（ledger
      新 SlotRecord 假设 stored_mshr_id=0）；因 inferred 合同对“mshrId 保持至再次反馈更新”与“无旧 mshrId 残留”存在歧义且当前构建无波形，未将其作为确认 PASS 或已确认 RTL 缺陷，随机复用用例约束在
      handledByMSHR=1 的明确域内。
    next_action: 保持既有非随机 FAIL 原判与 inferred 残余；随机策略已覆盖 13 个适用场景并逐节点对账。后续如需确认重用槽 handledByMSHR=0 的旧 missMSHRId 保留行为，需独立规格或同轮波形证据后再判定，当前不计为已证明或已确认缺陷。
    strategies:
    - scenario: SC-HOLD-BACKPRESSURE-STABLE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_hold_backpressure_payload
      seed: 404775
    - scenario: SC-BANK-PARALLEL-3LANE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_parallel_3lane_backpressure
      seed: 404775
    - scenario: SC-HOLD-SEND-AND-RELOAD
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_hold_send_reload
      seed: 404775
    - scenario: SC-ALLOC-SPARSE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_alloc_sparse
      seed: 404775
    - scenario: SC-ALLOC-CONTIG-REFILL
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_alloc_contig_refill
      seed: 404775
    - scenario: SC-RECYCLE-MULTI-ROUND
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_recycle_multi_round
      seed: 404775
    - scenario: SC-REDIRECT-CANCEL-STATES
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_redirect_cancel_states
      seed: 404775
    - scenario: SC-REDIRECT-RELEASE-OVERLAP
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_redirect_release_overlap
      seed: 404775
    - scenario: SC-OWNER-LIFECYCLE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_owner_lifecycle
      seed: 404775
    - scenario: SC-PAYLOAD-SCALAR
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_payload_scalar
      seed: 404775
    - scenario: SC-PAYLOAD-VECTOR
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_payload_vector
      seed: 404775
    - scenario: SC-PAYLOAD-ENTRANCE-FLAGS
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_payload_entrance_flags
      seed: 404775
    - scenario: SC-IDLE-NEGATIVE-ISOLATION
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_idle_negative_isolation
      seed: 404775
    - scenario: SC-RESET-IDLE
      status: not-applicable
      reason: 异步复位是单次确定事件，无大空间输入/时序组合；定向已覆盖沿上/沿间断言与释放后新 UID 走通，随机不增加合法等价类。
    - scenario: SC-RESET-OUTSTANDING
      status: not-applicable
      reason: 各在途前态的复位中止是有限前态集合，定向已逐一建立并断言旧 UID 静默与占用清零；随机交错不增加独立判据。
    - scenario: SC-CAPACITY-FULL36
      status: not-applicable
      reason: 36 槽满池与 6-bit 索引边界是有限穷举域，定向已填满全部 36 槽并逐项释放；随机不扩大槽集合。
    - scenario: SC-OWNER-REFEEDBACK-AGE
      status: not-applicable
      reason: 年龄顺序与再反馈不改年龄是确定规则，定向已成对构造年龄/槽号相反与同拍端口顺序控制；随机再反馈时序不改变独立年龄判据。
    - scenario: SC-BANK-MOD3-ALL36
      status: not-applicable
      reason: 36 槽 mod3 映射是有限穷举，定向已覆盖全部槽与每 bank 12 项；跨 bank 并行时序由 SC-BANK-PARALLEL-3LANE 随机覆盖。
    - scenario: SC-ORDER-GROUP-PRIORITY
      status: not-applicable
      reason: 高低组优先级是有限 cause 类别的确定规则，定向已成对翻转 cause；随机候选集合需完整选择模型而精确 s1/冷却相位仍为 inferred，不新增可判等价类。
    - scenario: SC-ORDER-WINDOW
      status: not-applicable
      reason: 头窗口 exact/+1..+3/回绕是有限指针关系类别，定向已成对覆盖；随机 lqIdx 组合不改变窗口优先规则且精确相位未独立确认。
    - scenario: SC-ORDER-AGE-FIRST-ALLOC
      status: not-applicable
      reason: 首次分配年龄/同拍端口顺序为确定规则，定向已成对验证；随机候选排列不增加独立判据。
    - scenario: SC-COOLDOWN-THRESHOLD
      status: not-applicable
      reason: 冷却阈值 12/16 与 4-bit 回绕为确定序列，定向已覆盖连续握手/打断归零/redirect 恢复；阈值与精确相位仍 inferred，随机 ready 模式不增加合法边界。
    - scenario: SC-CAUSE-MA-STORE-READY
      status: not-applicable
      reason: C_MA 依赖解除按有限 SqPtr/ready/upper/strict 身份与窗口类别成对定义，定向已逐正反覆盖；精确延迟 inferred，随机时序不增加独立 expected。
    - scenario: SC-CAUSE-MA-WAKEUP
      status: not-applicable
      reason: 延迟 addr wakeup 身份/物理窗口类别有限，定向已正反成对；cancel 端口已删除属域外；随机不增加合法输入类。
    - scenario: SC-CAUSE-FF-ENQ-FAST
      status: not-applicable
      reason: 入队当拍 data wakeup / storeDataWrite 快路径是有限触发条件，定向已区分快路径与驻留路径；随机时序不增加合法等价类。
    - scenario: SC-CAUSE-FF-RESIDENT
      status: not-applicable
      reason: 驻留 C_FF 的 ready 指针/向量/延迟 wakeup 解除类别有限，定向已正反覆盖；随机不增加独立判据。
    - scenario: SC-CAUSE-TM-HINT-SLOW
      status: not-applicable
      reason: 慢 hint id/replay_all/历史窗口类别有限，定向已正反覆盖普通/非对齐头历史边界；精确延迟 inferred，随机不增加合法输入类。
    - scenario: SC-CAUSE-TM-FAST-AND-SPECIALREQ
      status: not-applicable
      reason: fast_tlb_hint 选择拍与 specialModeRequest 来源门控是有限正反类，定向已成对；随机不增加独立可判组合。
    - scenario: SC-CAUSE-DM-REFILL
      status: not-applicable
      reason: loadWakeup 当前/前/前前历史与错 ID 类别有限，定向已正反覆盖；full_fwd 配置边界为残余；随机不增加合法域。
    - scenario: SC-CAUSE-DM-L2HINT
      status: not-applicable
      reason: 两 channel × lastBeat × isKeyword 是有限组合，定向已逐组合正反覆盖；同 MSHR 双 channel 域外；随机不新增。
    - scenario: SC-CAUSE-DM-NONMSHR
      status: not-applicable
      reason: handledByMSHR=0 保持阻塞与 redirect 清理是单一定向前态；full_fwd 不可驱动属残余；随机不增加合法条件。
    - scenario: SC-CAUSE-DIRECT
      status: not-applicable
      reason: 四种直接 cause 是有限枚举，定向已各走通入队/握手/再反馈/释放；随机 payload 字段由 SC-PAYLOAD-* 随机覆盖。
    - scenario: SC-CAUSE-RAR-RAW
      status: not-applicable
      reason: rarFull/rawFull 与环形指针比较是有限正反类别，定向已成对覆盖；随机不增加独立 expected。
    - scenario: SC-CAUSE-SMF
      status: not-applicable
      reason: sqDeqPtr 越过 blockSqIdx 含四圈回绕为有限指针关系，定向已正反覆盖；随机不新增。
    - scenario: SC-CAUSE-UNCACHE
      status: not-applicable
      reason: mmio/nc 完整 LqPtr 匹配与错身份反例类别有限，定向已正反覆盖；随机 payload 字段由 SC-PAYLOAD-* 随机覆盖。
    - scenario: SC-SPECIAL-ENTRY-EXIT
      status: not-applicable
      reason: 2048 周期驻留阈值与退出条件是确定长序列，定向已覆盖边界/退出/反例；随机不增加合法等价类且精确拍 inferred。
    - scenario: SC-SPECIAL-SELECTION-LIMIT
      status: not-applicable
      reason: specialMode 期间仅 lqIdx==ldWbPtr 可选是确定规则，定向已覆盖头推进与退出；随机不增加独立判据。
    - scenario: SC-SPECIAL-REQUEST-CTM
      status: not-applicable
      reason: specialModeRequest 标记与普通 C_TM 对照是有限正反类，定向已成对；随机不新增。
    - scenario: SC-STATUS-PERF
      status: not-applicable
      reason: 13 个 perf 输出与事件组合已由定向覆盖全部映射与重叠拍并逐拍对独立事件账本；随机事件交错不增加缺失映射，未复位初值/未导出统计为残余。
    - scenario: SC-STATUS-CREDIT
      status: not-applicable
      reason: returned/snapshot/borrowAllowed 相位与内容已由定向正反及重叠拍覆盖；精确相位 inferred，随机不增加独立可判条件。
    - scenario: SC-STATUS-OCCUPANCY
      status: not-applicable
      reason: lqFull/replayAllocate 随占用/释放/取消/复位的有限状态转移已定向逐阶段覆盖；随机占用序列不增加规则类别。
    - scenario: SC-IDLE-EMPTY
      status: not-applicable
      reason: 空窗口无输出是单一负向性质，定向已覆盖全部 ready 组合与旧/无效提示并配对正例；随机不增加合法输入类。
    - scenario: SC-CAPACITY-DOC-BASELINE
      status: not-applicable
      reason: deferred：120 项/3×40、7-bit 基线待设计负责人提供独立未变文档确认，导出 top 仅 36 槽无法驱动，当前无可执行 expected。
    - scenario: SC-CAPACITY-OOD-INDEX
      status: not-applicable
      reason: out-of-domain：schedIndex/replayQueueIdx 36..63 超出导出 36 槽容量，不作为合法随机激励。
    - scenario: SC-OWNER-OOD-FEEDBACK
      status: not-applicable
      reason: out-of-domain：未分配/未调度/重复/同拍同槽反馈超出上游单 owner 合法域，源 XSError 已删除，不用于随机。
    - scenario: SC-CAUSE-OOD-MF
      status: not-applicable
      reason: out-of-domain：C_MF(12)/多 hot/零 cause 超出单 hot 生产者合法域，不作为合法随机激励。
  review:
    run: results/20261226T020915Z-32bcc142
    source: ut_project/docs/spec/verification/LoadQueueReplay.md
    observation: |
      对当前签名全量 results/20261226T020915Z-32bcc142（full_selection=true，seed=404775，build 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f；95 tests：94 PASS / 1 FAIL，其中 functional 72 项 71 PASS / 1 FAIL、selftest 23 项全 PASS）完成全量对账。
      审计结果：UTProject(action="audit", phase="groups")、phase="checkpoints"、phase="refine"、phase="line_map"、phase="random"、phase="static_validation" 均 ok=true；phase="refine_tests" ok=true（引用已更新到本当前签名全量，见 refine_tests 条目）。
      需求/场景对账：设计规格 9 behavior_groups、19 requirements、19 checkpoints 与验证规格 46 个场景（42 active / 1 deferred / 3 out-of-domain）一致；当前 cases.json 覆盖全部 42 个 active 场景且每场景至少一个真实 PASS 节点，active 场景标签与真实 DUT 节点对应；1 个 FAIL（tests/test_static_candidates.py::test_static_s1_same_slot_refeed_payload_stable，SC-HOLD-BACKPRESSURE-STABLE）为阶段 16 保留的静态候选实验，保持原判 unconfirmed（缺独立确认与同轮波形，cases.json 的 waveform_errors 报告 Native DUT produced no waveform），不掩盖、不改判；SC-HOLD-BACKPRESSURE-STABLE 另有 2 个 PASS 节点。
      功能覆盖：当前全量 functional-coverage.json coverage=100.0、covered=true，16/16 个覆盖组 goal_met=true；未改 bin、goal 或排除范围。
      原生覆盖审阅：audit phase="line_coverage" 返回 line threshold 99 effective 100（eligible 10056, justified 511）、branch threshold 99 effective 100（eligible 501, justified 3）、toggle threshold 90 effective 96.414（eligible 12633, justified 89, optional 453），与 line_coverage 条目当前 run 的完整 uncovered 列表（initial if(reset) 结构与 DPI finish 结构 justified、合同常量/域外位 justified、可选翻转 optional）一致；line_coverage.run 已是当前 run，无需重写 uncovered 或生成统计。
      随机对账：audit phase="random" ok=true；当前全量中 13 个 @pytest.mark.random 节点全部 PASS、roles=[random]、selftest=false、declared_native_seed=404775 与请求 seed 一致；random 条目的 strategies 与实际节点对应，无需重跑仿真（仅更新引用与观察文字）。
      残余与未证明范围：deferred SC-CAPACITY-DOC-BASELINE（120 项/3x40 基线冲突待设计负责人独立文档）；out-of-domain SC-CAPACITY-OOD-INDEX、SC-OWNER-OOD-FEEDBACK、SC-CAUSE-OOD-MF；OBS-CAUSE/FULLFWD/VECMETA/UOP/EXC 其余位/DEBUG/STATS/PERF/SCHED/RESET/ENQREADY/ASSERTS；静态候选 S-MASK-WIDTH-1 与 S-RESET-INIT-5 unconfirmed，S-COOLDOWN-4 与 S-ALLOC-BLOCKING-7 ruled-out，S-INDEX-ALIAS-2/S-CMF-ASSERT-3/S-FREELIST-UNDERFLOW-8/S-AGEDET-DUP-9 out-of-domain，S-S1-PAYLOAD-HOLD-6 unconfirmed 且保留真实 FAIL；无可用波形（WaveInfo 无波形原件）、未复位寄存器初值与精确拍相位 inferred 仍披露；已按 guide_doc/ut_results.md 通过 UTProject(action="export_case") 发布失败节点逐例 CASE（ut_project/docs/bugs/open/BUG-001-CASE-001-背压保持期间同槽重反馈改变replay-payload/report.md，classification unconfirmed，保留真实 FAIL），audit phase="comprehensive"/"triage"/"review" 均 ok=true。上述均不计 PASS，硬件验收未达成；本轮仅复核/更新引用，测试与源码哈希未变，复用当前签名全量，不另跑仿真。
    next_action: 保持当前签名全量 results/20261226T020915Z-32bcc142 作为交付证据；对保留的 FAIL 节点完成 docs/bugs/open 逐例归因与用户/设计确认（含波形采集修复后补采），补齐 deferred/out-of-domain/OBS-* 残余的独立依据；后续仅在修复或规格变化影响范围内更新审阅并重新对账，不将残余或 Check 通过当作硬件通过。
  line_coverage:
    run: results/20261226T020915Z-32bcc142
    source: ut_project/docs/spec/verification/LoadQueueReplay.md
    observation: 当前签名全量 results/20261226T020915Z-32bcc142（full_selection=true，95 tests：94 PASS / 1 FAIL；唯一 FAIL 为保留的 tests/test_static_candidates.py::test_static_s1_same_slot_refeed_payload_stable，原判不变；seed=404775，build
      511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f）。与上一全量 results/20261226T015302Z-7dcd6206 同构建双向对账：line
      新增命中 2155、回零 0（7901→10056/10567，95.16%）；branch 新增命中 124、回零 0（377→501/504，99.40%）；toggle 新增命中 286、回零 0（11894→12180/12722，95.74%）。新增
      ut_project/tests/test_lane_sweep_coverage.py 两个合法激励+独立比较用例覆盖全部 36 槽×3 alloc lane 与 36 槽×3 enq lane 的寄存器更新分支（C_MA handledByMSHR=1
      且 sqEmpty=1 解除、C_TM tlb_full=1 非阻塞，经 env.check_replay 逐字段比较并完成反馈释放）。剩余 line 511 点=initial 块 if(reset) 赋值 509（LoadQueueReplay.sv
      22940-23360=421、AgeDetector_36.sv 1011-1088=78、BitMapFreeList_2.sv 1009-1018=10）+ LoadQueueReplay_top.sv DPI $finish 函数体
      2（1141-1142）；branch 3 点=三处 initial 块 if(reset) 分支（AgeDetector 1010、BitMapFreeList_2 1008、LoadQueueReplay 22939）；toggle
      542 点中 89 点为合同常量/清零/域外位 justified（fullva bit>=50、entrance 非 bit1/3、instrType[2]、replay 导出 exceptionVec、C_MF cause_12），其余
      453 点为等价类定向范围外可选翻转（optional，toggle 阈值 90% 已满足）。功能覆盖 100% 不变，未改断言或放宽判据。
    next_action: 保留 initial/DPI 结构性排除依据；后续若扩展 RTL 参数、测试平台 time-0 reset 驱动或增加 payload/cause/时序组合，按影响范围复核本审阅并更新当前全量；保持已知 FAIL
      原判与 deferred/out-of-domain 残余不计 PASS。
    uncovered:
    - metric: branch
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1010
      group:
        scope: source-line
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 分支；initial 仅在 time 0 执行一次而测试平台在构造后驱动 reset，故本流程不可达；功能复位由 always_ff reset 分支及 SC-RESET-*
        用例验证。
    - metric: branch
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/BitMapFreeList_2.sv
      line: 1008
      group:
        scope: source-line
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 分支；initial 仅在 time 0 执行一次而测试平台在构造后驱动 reset，故本流程不可达；功能复位由 always_ff reset 分支及 SC-RESET-*
        用例验证。
    - metric: branch
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 22939
      group:
        scope: source-line
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 分支；initial 仅在 time 0 执行一次而测试平台在构造后驱动 reset，故本流程不可达；功能复位由 always_ff reset 分支及 SC-RESET-*
        用例验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1011
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1012
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1013
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1014
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1015
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1016
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1017
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1018
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1019
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1020
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1021
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1022
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1023
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1024
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1025
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1026
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1027
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1028
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1029
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1030
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1031
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1032
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1033
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1034
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1035
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1036
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1037
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1038
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1039
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1040
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1041
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1042
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1043
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1044
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1045
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1046
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1047
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1048
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1049
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1050
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1051
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1052
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1053
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1054
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1055
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1056
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1057
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1058
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1059
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1060
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1061
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1062
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1063
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1064
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1065
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1066
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1067
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1068
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1069
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1070
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1071
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1072
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1073
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1074
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1075
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1076
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1077
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1078
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1079
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1080
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1081
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1082
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1083
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1084
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1085
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1086
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1087
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/AgeDetector_36.sv
      line: 1088
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/BitMapFreeList_2.sv
      line: 1009
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/BitMapFreeList_2.sv
      line: 1010
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/BitMapFreeList_2.sv
      line: 1011
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/BitMapFreeList_2.sv
      line: 1012
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/BitMapFreeList_2.sv
      line: 1013
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/BitMapFreeList_2.sv
      line: 1014
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/BitMapFreeList_2.sv
      line: 1015
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/BitMapFreeList_2.sv
      line: 1016
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/BitMapFreeList_2.sv
      line: 1017
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/BitMapFreeList_2.sv
      line: 1018
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 22940
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 22941
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 22942
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 22943
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 22944
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 22945
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 22946
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 22947
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 22948
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 22949
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 22950
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 22951
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 22952
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 22953
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 22954
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 22955
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 22956
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 22957
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 22958
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 22959
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 22960
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 22961
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 22962
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 22963
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 22964
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 22965
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 22966
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 22967
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 22968
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 22969
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 22970
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 22971
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 22972
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 22973
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 22974
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 22975
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 22976
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 22977
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 22978
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 22979
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 22980
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 22981
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 22982
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 22983
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 22984
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 22985
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 22986
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 22987
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 22988
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 22989
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 22990
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 22991
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 22992
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 22993
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 22994
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 22995
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 22996
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 22997
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 22998
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 22999
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23000
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23001
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23002
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23003
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23004
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23005
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23006
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23007
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23008
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23009
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23010
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23011
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23012
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23013
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23014
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23015
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23016
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23017
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23018
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23019
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23020
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23021
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23022
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23023
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23024
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23025
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23026
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23027
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23028
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23029
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23030
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23031
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23032
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23033
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23034
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23035
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23036
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23037
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23038
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23039
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23040
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23041
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23042
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23043
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23044
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23045
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23046
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23047
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23048
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23049
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23050
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23051
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23052
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23053
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23054
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23055
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23056
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23057
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23058
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23059
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23060
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23061
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23062
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23063
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23064
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23065
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23066
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23067
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23068
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23069
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23070
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23071
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23072
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23073
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23074
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23075
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23076
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23077
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23078
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23079
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23080
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23081
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23082
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23083
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23084
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23085
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23086
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23087
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23088
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23089
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23090
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23091
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23092
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23093
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23094
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23095
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23096
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23097
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23098
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23099
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23100
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23101
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23102
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23103
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23104
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23105
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23106
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23107
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23108
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23109
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23110
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23111
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23112
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23113
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23114
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23115
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23116
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23117
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23118
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23119
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23120
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23121
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23122
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23123
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23124
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23125
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23126
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23127
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23128
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23129
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23130
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23131
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23132
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23133
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23134
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23135
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23136
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23137
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23138
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23139
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23140
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23141
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23142
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23143
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23144
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23145
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23146
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23147
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23148
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23149
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23150
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23151
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23152
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23153
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23154
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23155
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23156
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23157
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23158
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23159
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23160
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23161
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23162
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23163
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23164
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23165
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23166
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23167
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23168
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23169
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23170
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23171
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23172
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23173
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23174
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23175
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23176
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23177
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23178
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23179
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23180
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23181
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23182
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23183
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23184
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23185
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23186
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23187
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23188
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23189
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23190
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23191
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23192
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23193
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23194
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23195
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23196
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23197
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23198
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23199
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23200
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23201
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23202
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23203
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23204
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23205
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23206
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23207
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23208
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23209
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23210
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23211
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23212
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23213
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23214
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23215
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23216
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23217
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23218
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23219
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23220
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23221
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23222
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23223
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23224
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23225
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23226
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23227
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23228
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23229
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23230
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23231
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23232
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23233
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23234
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23235
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23236
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23237
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23238
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23239
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23240
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23241
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23242
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23243
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23244
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23245
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23246
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23247
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23248
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23249
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23250
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23251
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23252
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23253
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23254
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23255
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23256
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23257
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23258
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23259
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23260
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23261
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23262
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23263
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23264
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23265
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23266
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23267
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23268
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23269
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23270
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23271
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23272
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23273
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23274
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23275
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23276
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23277
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23278
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23279
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23280
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23281
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23282
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23283
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23284
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23285
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23286
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23287
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23288
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23289
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23290
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23291
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23292
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23293
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23294
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23295
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23296
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23297
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23298
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23299
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23300
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23301
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23302
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23303
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23304
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23305
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23306
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23307
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23308
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23309
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23310
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23311
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23312
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23313
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23314
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23315
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23316
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23317
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23318
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23319
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23320
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23321
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23322
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23323
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23324
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23325
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23326
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23327
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23328
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23329
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23330
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23331
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23332
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23333
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23334
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23335
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23336
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23337
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23338
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23339
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23340
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23341
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23342
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23343
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23344
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23345
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23346
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23347
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23348
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23349
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23350
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23351
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23352
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23353
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23354
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23355
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23356
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23357
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23358
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23359
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 23360
      status: justified
      reason: CIRCT 生成 initial 块 if(reset) 的寄存器初始化赋值；该块仅在 time 0 执行一次，xspcomm 在测试平台驱动 reset 前构造 DUT（conftest.py native_dut 构造后设
        reset=1），故本测试平台流程不可达；功能复位由 always_ff 的 reset 分支及 SC-RESET-IDLE/SC-RESET-OUTSTANDING 验证。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay_top.sv
      line: 1141
      status: justified
      reason: LoadQueueReplay_top.sv 生成的 DPI 导出 finish_BcMxAscxhEs 函数体($finish)；xspcomm 库模式通过 Dut.Finish()（__init__.py:2008）收尾，不调用该
        DPI 导出函数，当前构建/测试平台不可达。
    - metric: line
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay_top.sv
      line: 1142
      status: justified
      reason: LoadQueueReplay_top.sv 生成的 DPI 导出 finish_BcMxAscxhEs 函数体($finish)；xspcomm 库模式通过 Dut.Finish()（__init__.py:2008）收尾，不调用该
        DPI 导出函数，当前构建/测试平台不可达。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/BitMapFreeList_2.sv
      line: 68
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/BitMapFreeList_2.sv
      line: 70
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/BitMapFreeList_2.sv
      line: 167
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/LoadQueueReplay/BitMapFreeList_2.sv
      line: 681
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 143
      group:
        scope: source-line
      status: justified
      reason: 验证规格 RES-OOD：C_MF(12) 超出合法生产者域，合法单 hot cause 为 0..11，cause_12 恒为 0。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 165
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：顶层输入端口位按验证规格等价类定向驱动，未穷举全部输入位组合；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 180
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：顶层输入端口位按验证规格等价类定向驱动，未穷举全部输入位组合；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 195
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：顶层输入端口位按验证规格等价类定向驱动，未穷举全部输入位组合；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 196
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：顶层输入端口位按验证规格等价类定向驱动，未穷举全部输入位组合；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 201
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：顶层输入端口位按验证规格等价类定向驱动，未穷举全部输入位组合；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 263
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：顶层输入端口位按验证规格等价类定向驱动，未穷举全部输入位组合；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 268
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：顶层输入端口位按验证规格等价类定向驱动，未穷举全部输入位组合；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 269
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：顶层输入端口位按验证规格等价类定向驱动，未穷举全部输入位组合；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 274
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：顶层输入端口位按验证规格等价类定向驱动，未穷举全部输入位组合；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 282
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：st store/ready 原始输入端口位按等价类定向驱动，未穷举全部 64 位向量与 lane1 端口组合；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 289
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：st store/ready 原始输入端口位按等价类定向驱动，未穷举全部 64 位向量与 lane1 端口组合；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 290
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：st store/ready 原始输入端口位按等价类定向驱动，未穷举全部 64 位向量与 lane1 端口组合；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 295
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：st store/ready 原始输入端口位按等价类定向驱动，未穷举全部 64 位向量与 lane1 端口组合；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 298
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：st store/ready 原始输入端口位按等价类定向驱动，未穷举全部 64 位向量与 lane1 端口组合；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 301
      group:
        scope: source-line
      status: justified
      reason: 独立合同 entrance 仅取 0x02(C_DM/C_UNCACHE) 或 0x08(其他 cause)，该位恒为 0，不可翻转。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 333
      group:
        scope: source-line
      status: justified
      reason: 独立合同 fullva={14'b0,vaddr[49:0]}（设计规格 LRQ-PAYLOAD / expected_replay_payload 零扩展规则），bit>=50 恒为 0，不可翻转。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 343
      group:
        scope: source-line
      status: justified
      reason: 独立合同 entrance 仅取 0x02(C_DM/C_UNCACHE) 或 0x08(其他 cause)，该位恒为 0，不可翻转。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 344
      group:
        scope: source-line
      status: justified
      reason: 独立合同 accessType_instrType 仅取 1(标量) 或 2(向量)，bit2 恒为 0，不可翻转。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 348
      group:
        scope: source-line
      status: justified
      reason: 独立合同导出 exceptionVec 5 位在 replay 时清零（设计规格 LRQ-PAYLOAD / FP-PAYLOAD-EXC），恒为 0。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 362
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：replay 输出 payload 位按等价类定向场景采样，未穷举所有字段位组合；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 375
      group:
        scope: source-line
      status: justified
      reason: 独立合同 fullva={14'b0,vaddr[49:0]}（设计规格 LRQ-PAYLOAD / expected_replay_payload 零扩展规则），bit>=50 恒为 0，不可翻转。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 385
      group:
        scope: source-line
      status: justified
      reason: 独立合同 entrance 仅取 0x02(C_DM/C_UNCACHE) 或 0x08(其他 cause)，该位恒为 0，不可翻转。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 417
      group:
        scope: source-line
      status: justified
      reason: 独立合同 fullva={14'b0,vaddr[49:0]}（设计规格 LRQ-PAYLOAD / expected_replay_payload 零扩展规则），bit>=50 恒为 0，不可翻转。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 457
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：st store/ready 原始输入端口位按等价类定向驱动，未穷举全部 64 位向量与 lane1 端口组合；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 461
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：st store/ready 原始输入端口位按等价类定向驱动，未穷举全部 64 位向量与 lane1 端口组合；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 462
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：st store/ready 原始输入端口位按等价类定向驱动，未穷举全部 64 位向量与 lane1 端口组合；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 472
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：st store/ready 原始输入端口位按等价类定向驱动，未穷举全部 64 位向量与 lane1 端口组合；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 482
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：st store/ready 原始输入端口位按等价类定向驱动，未穷举全部 64 位向量与 lane1 端口组合；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 484
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：st store/ready 原始输入端口位按等价类定向驱动，未穷举全部 64 位向量与 lane1 端口组合；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 490
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：st store/ready 原始输入端口位按等价类定向驱动，未穷举全部 64 位向量与 lane1 端口组合；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 496
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：st store/ready 原始输入端口位按等价类定向驱动，未穷举全部 64 位向量与 lane1 端口组合；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 499
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：st store/ready 原始输入端口位按等价类定向驱动，未穷举全部 64 位向量与 lane1 端口组合；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 500
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：st store/ready 原始输入端口位按等价类定向驱动，未穷举全部 64 位向量与 lane1 端口组合；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 509
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：st store/ready 原始输入端口位按等价类定向驱动，未穷举全部 64 位向量与 lane1 端口组合；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 512
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：st store/ready 原始输入端口位按等价类定向驱动，未穷举全部 64 位向量与 lane1 端口组合；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 514
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：st store/ready 原始输入端口位按等价类定向驱动，未穷举全部 64 位向量与 lane1 端口组合；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 526
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：st store/ready 原始输入端口位按等价类定向驱动，未穷举全部 64 位向量与 lane1 端口组合；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 529
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：st store/ready 原始输入端口位按等价类定向驱动，未穷举全部 64 位向量与 lane1 端口组合；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 549
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：st store/ready 原始输入端口位按等价类定向驱动，未穷举全部 64 位向量与 lane1 端口组合；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 550
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：st store/ready 原始输入端口位按等价类定向驱动，未穷举全部 64 位向量与 lane1 端口组合；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 552
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：st store/ready 原始输入端口位按等价类定向驱动，未穷举全部 64 位向量与 lane1 端口组合；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 557
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：st store/ready 原始输入端口位按等价类定向驱动，未穷举全部 64 位向量与 lane1 端口组合；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 560
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：st store/ready 原始输入端口位按等价类定向驱动，未穷举全部 64 位向量与 lane1 端口组合；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 568
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：st store/ready 原始输入端口位按等价类定向驱动，未穷举全部 64 位向量与 lane1 端口组合；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 594
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：perf 计数器高位需极大事件数才翻转，验证规格按事件类型定向而非计数满量程；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 595
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：perf 计数器高位需极大事件数才翻转，验证规格按事件类型定向而非计数满量程；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 596
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：perf 计数器高位需极大事件数才翻转，验证规格按事件类型定向而非计数满量程；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 597
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：perf 计数器高位需极大事件数才翻转，验证规格按事件类型定向而非计数满量程；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 598
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：perf 计数器高位需极大事件数才翻转，验证规格按事件类型定向而非计数满量程；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 599
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：perf 计数器高位需极大事件数才翻转，验证规格按事件类型定向而非计数满量程；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 600
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：perf 计数器高位需极大事件数才翻转，验证规格按事件类型定向而非计数满量程；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 601
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：perf 计数器高位需极大事件数才翻转，验证规格按事件类型定向而非计数满量程；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 603
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：perf 计数器高位需极大事件数才翻转，验证规格按事件类型定向而非计数满量程；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 604
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：perf 计数器高位需极大事件数才翻转，验证规格按事件类型定向而非计数满量程；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 605
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：perf 计数器高位需极大事件数才翻转，验证规格按事件类型定向而非计数满量程；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 606
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：perf 计数器高位需极大事件数才翻转，验证规格按事件类型定向而非计数满量程；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 613
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 614
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 615
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 731
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：uop 数据字段位按验证规格等价类定向采样，未要求每槽每字段全 0/1 翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 733
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：uop 数据字段位按验证规格等价类定向采样，未要求每槽每字段全 0/1 翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 763
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：uop 数据字段位按验证规格等价类定向采样，未要求每槽每字段全 0/1 翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 788
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：uop 数据字段位按验证规格等价类定向采样，未要求每槽每字段全 0/1 翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 790
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：uop 数据字段位按验证规格等价类定向采样，未要求每槽每字段全 0/1 翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 791
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：uop 数据字段位按验证规格等价类定向采样，未要求每槽每字段全 0/1 翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 819
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：uop 数据字段位按验证规格等价类定向采样，未要求每槽每字段全 0/1 翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 820
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：uop 数据字段位按验证规格等价类定向采样，未要求每槽每字段全 0/1 翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 821
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：uop 数据字段位按验证规格等价类定向采样，未要求每槽每字段全 0/1 翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 876
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：uop 数据字段位按验证规格等价类定向采样，未要求每槽每字段全 0/1 翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 906
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：uop 数据字段位按验证规格等价类定向采样，未要求每槽每字段全 0/1 翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 936
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：uop 数据字段位按验证规格等价类定向采样，未要求每槽每字段全 0/1 翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 937
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：uop 数据字段位按验证规格等价类定向采样，未要求每槽每字段全 0/1 翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 964
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：uop 数据字段位按验证规格等价类定向采样，未要求每槽每字段全 0/1 翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 965
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：uop 数据字段位按验证规格等价类定向采样，未要求每槽每字段全 0/1 翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1023
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：uop 数据字段位按验证规格等价类定向采样，未要求每槽每字段全 0/1 翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1024
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：uop 数据字段位按验证规格等价类定向采样，未要求每槽每字段全 0/1 翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1050
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：uop 数据字段位按验证规格等价类定向采样，未要求每槽每字段全 0/1 翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1052
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：uop 数据字段位按验证规格等价类定向采样，未要求每槽每字段全 0/1 翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1053
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：uop 数据字段位按验证规格等价类定向采样，未要求每槽每字段全 0/1 翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1078
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：uop 数据字段位按验证规格等价类定向采样，未要求每槽每字段全 0/1 翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1080
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：uop 数据字段位按验证规格等价类定向采样，未要求每槽每字段全 0/1 翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1095
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：uop 数据字段位按验证规格等价类定向采样，未要求每槽每字段全 0/1 翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1110
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：uop 数据字段位按验证规格等价类定向采样，未要求每槽每字段全 0/1 翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1124
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：uop 数据字段位按验证规格等价类定向采样，未要求每槽每字段全 0/1 翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1136
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：uop 数据字段位按验证规格等价类定向采样，未要求每槽每字段全 0/1 翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1139
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：uop 数据字段位按验证规格等价类定向采样，未要求每槽每字段全 0/1 翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1165
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：uop 数据字段位按验证规格等价类定向采样，未要求每槽每字段全 0/1 翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1166
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：uop 数据字段位按验证规格等价类定向采样，未要求每槽每字段全 0/1 翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1174
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：uop 数据字段位按验证规格等价类定向采样，未要求每槽每字段全 0/1 翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1198
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：uop 数据字段位按验证规格等价类定向采样，未要求每槽每字段全 0/1 翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1232
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：uop 数据字段位按验证规格等价类定向采样，未要求每槽每字段全 0/1 翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1240
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：uop 数据字段位按验证规格等价类定向采样，未要求每槽每字段全 0/1 翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1254
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：uop 数据字段位按验证规格等价类定向采样，未要求每槽每字段全 0/1 翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1281
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：uop 数据字段位按验证规格等价类定向采样，未要求每槽每字段全 0/1 翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1283
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：uop 数据字段位按验证规格等价类定向采样，未要求每槽每字段全 0/1 翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1310
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：uop 数据字段位按验证规格等价类定向采样，未要求每槽每字段全 0/1 翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1313
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：uop 数据字段位按验证规格等价类定向采样，未要求每槽每字段全 0/1 翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1342
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：uop 数据字段位按验证规格等价类定向采样，未要求每槽每字段全 0/1 翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1348
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：uop 数据字段位按验证规格等价类定向采样，未要求每槽每字段全 0/1 翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1385
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：uop 数据字段位按验证规格等价类定向采样，未要求每槽每字段全 0/1 翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1398
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：uop 数据字段位按验证规格等价类定向采样，未要求每槽每字段全 0/1 翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1401
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：uop 数据字段位按验证规格等价类定向采样，未要求每槽每字段全 0/1 翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1427
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：uop 数据字段位按验证规格等价类定向采样，未要求每槽每字段全 0/1 翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1430
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：uop 数据字段位按验证规格等价类定向采样，未要求每槽每字段全 0/1 翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1456
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：uop 数据字段位按验证规格等价类定向采样，未要求每槽每字段全 0/1 翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1459
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：uop 数据字段位按验证规格等价类定向采样，未要求每槽每字段全 0/1 翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1485
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：uop 数据字段位按验证规格等价类定向采样，未要求每槽每字段全 0/1 翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1501
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：uop 数据字段位按验证规格等价类定向采样，未要求每槽每字段全 0/1 翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1517
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：uop 数据字段位按验证规格等价类定向采样，未要求每槽每字段全 0/1 翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1544
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：uop 数据字段位按验证规格等价类定向采样，未要求每槽每字段全 0/1 翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1545
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：uop 数据字段位按验证规格等价类定向采样，未要求每槽每字段全 0/1 翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1546
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：uop 数据字段位按验证规格等价类定向采样，未要求每槽每字段全 0/1 翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1573
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：uop 数据字段位按验证规格等价类定向采样，未要求每槽每字段全 0/1 翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1575
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：uop 数据字段位按验证规格等价类定向采样，未要求每槽每字段全 0/1 翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1580
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：uop 数据字段位按验证规格等价类定向采样，未要求每槽每字段全 0/1 翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1588
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：uop 数据字段位按验证规格等价类定向采样，未要求每槽每字段全 0/1 翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1631
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：uop 数据字段位按验证规格等价类定向采样，未要求每槽每字段全 0/1 翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1646
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：uop 数据字段位按验证规格等价类定向采样，未要求每槽每字段全 0/1 翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1688
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：uop 数据字段位按验证规格等价类定向采样，未要求每槽每字段全 0/1 翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1689
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：uop 数据字段位按验证规格等价类定向采样，未要求每槽每字段全 0/1 翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1690
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：uop 数据字段位按验证规格等价类定向采样，未要求每槽每字段全 0/1 翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1717
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：uop 数据字段位按验证规格等价类定向采样，未要求每槽每字段全 0/1 翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1719
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：uop 数据字段位按验证规格等价类定向采样，未要求每槽每字段全 0/1 翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1725
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：uop 数据字段位按验证规格等价类定向采样，未要求每槽每字段全 0/1 翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1745
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：uop 数据字段位按验证规格等价类定向采样，未要求每槽每字段全 0/1 翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1748
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：uop 数据字段位按验证规格等价类定向采样，未要求每槽每字段全 0/1 翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1762
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：uop 数据字段位按验证规格等价类定向采样，未要求每槽每字段全 0/1 翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1776
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1778
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1787
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1788
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1789
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1792
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1797
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1798
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1806
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1956
      point: "\x01f\x02/home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv\x01\
        l\x021956\x01n\x0219\x01page\x02v_toggle/LoadQueueReplay\x01o\x02cause_2[10]\x01h\x02TOP.LoadQueueReplay_top.LoadQueueReplay"
      status: optional
      reason: 非必验翻转：验证规格按 cause 等价类（0..11 单 hot）定向覆盖，未要求每槽全 cause 位翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1956
      point: "\x01f\x02/home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv\x01\
        l\x021956\x01n\x0219\x01page\x02v_toggle/LoadQueueReplay\x01o\x02cause_2[12]\x01h\x02TOP.LoadQueueReplay_top.LoadQueueReplay"
      status: justified
      reason: 验证规格 RES-OOD：C_MF(12) 超出合法生产者域，合法单 hot cause 为 0..11，cause_12 恒为 0。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1956
      point: "\x01f\x02/home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv\x01\
        l\x021956\x01n\x0219\x01page\x02v_toggle/LoadQueueReplay\x01o\x02cause_2[9]\x01h\x02TOP.LoadQueueReplay_top.LoadQueueReplay"
      status: optional
      reason: 非必验翻转：验证规格按 cause 等价类（0..11 单 hot）定向覆盖，未要求每槽全 cause 位翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1958
      point: "\x01f\x02/home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv\x01\
        l\x021958\x01n\x0219\x01page\x02v_toggle/LoadQueueReplay\x01o\x02cause_4[10]\x01h\x02TOP.LoadQueueReplay_top.LoadQueueReplay"
      status: optional
      reason: 非必验翻转：验证规格按 cause 等价类（0..11 单 hot）定向覆盖，未要求每槽全 cause 位翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1958
      point: "\x01f\x02/home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv\x01\
        l\x021958\x01n\x0219\x01page\x02v_toggle/LoadQueueReplay\x01o\x02cause_4[12]\x01h\x02TOP.LoadQueueReplay_top.LoadQueueReplay"
      status: justified
      reason: 验证规格 RES-OOD：C_MF(12) 超出合法生产者域，合法单 hot cause 为 0..11，cause_12 恒为 0。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1958
      point: "\x01f\x02/home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv\x01\
        l\x021958\x01n\x0219\x01page\x02v_toggle/LoadQueueReplay\x01o\x02cause_4[4]\x01h\x02TOP.LoadQueueReplay_top.LoadQueueReplay"
      status: optional
      reason: 非必验翻转：验证规格按 cause 等价类（0..11 单 hot）定向覆盖，未要求每槽全 cause 位翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1958
      point: "\x01f\x02/home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv\x01\
        l\x021958\x01n\x0219\x01page\x02v_toggle/LoadQueueReplay\x01o\x02cause_4[9]\x01h\x02TOP.LoadQueueReplay_top.LoadQueueReplay"
      status: optional
      reason: 非必验翻转：验证规格按 cause 等价类（0..11 单 hot）定向覆盖，未要求每槽全 cause 位翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1959
      point: "\x01f\x02/home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv\x01\
        l\x021959\x01n\x0219\x01page\x02v_toggle/LoadQueueReplay\x01o\x02cause_5[12]\x01h\x02TOP.LoadQueueReplay_top.LoadQueueReplay"
      status: justified
      reason: 验证规格 RES-OOD：C_MF(12) 超出合法生产者域，合法单 hot cause 为 0..11，cause_12 恒为 0。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1959
      point: "\x01f\x02/home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv\x01\
        l\x021959\x01n\x0219\x01page\x02v_toggle/LoadQueueReplay\x01o\x02cause_5[1]\x01h\x02TOP.LoadQueueReplay_top.LoadQueueReplay"
      status: optional
      reason: 非必验翻转：验证规格按 cause 等价类（0..11 单 hot）定向覆盖，未要求每槽全 cause 位翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1959
      point: "\x01f\x02/home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv\x01\
        l\x021959\x01n\x0219\x01page\x02v_toggle/LoadQueueReplay\x01o\x02cause_5[4]\x01h\x02TOP.LoadQueueReplay_top.LoadQueueReplay"
      status: optional
      reason: 非必验翻转：验证规格按 cause 等价类（0..11 单 hot）定向覆盖，未要求每槽全 cause 位翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1960
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：验证规格按 cause 等价类（0..11 单 hot）定向覆盖，未要求每槽全 cause 位翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1961
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：验证规格按 cause 等价类（0..11 单 hot）定向覆盖，未要求每槽全 cause 位翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1964
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：验证规格按 cause 等价类（0..11 单 hot）定向覆盖，未要求每槽全 cause 位翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1965
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：验证规格按 cause 等价类（0..11 单 hot）定向覆盖，未要求每槽全 cause 位翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1966
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：验证规格按 cause 等价类（0..11 单 hot）定向覆盖，未要求每槽全 cause 位翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1967
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：验证规格按 cause 等价类（0..11 单 hot）定向覆盖，未要求每槽全 cause 位翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1968
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：验证规格按 cause 等价类（0..11 单 hot）定向覆盖，未要求每槽全 cause 位翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1970
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：验证规格按 cause 等价类（0..11 单 hot）定向覆盖，未要求每槽全 cause 位翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1971
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：验证规格按 cause 等价类（0..11 单 hot）定向覆盖，未要求每槽全 cause 位翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1972
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：验证规格按 cause 等价类（0..11 单 hot）定向覆盖，未要求每槽全 cause 位翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1973
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：验证规格按 cause 等价类（0..11 单 hot）定向覆盖，未要求每槽全 cause 位翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1974
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：验证规格按 cause 等价类（0..11 单 hot）定向覆盖，未要求每槽全 cause 位翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1975
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：验证规格按 cause 等价类（0..11 单 hot）定向覆盖，未要求每槽全 cause 位翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1976
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：验证规格按 cause 等价类（0..11 单 hot）定向覆盖，未要求每槽全 cause 位翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1977
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：验证规格按 cause 等价类（0..11 单 hot）定向覆盖，未要求每槽全 cause 位翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1978
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：验证规格按 cause 等价类（0..11 单 hot）定向覆盖，未要求每槽全 cause 位翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1979
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：验证规格按 cause 等价类（0..11 单 hot）定向覆盖，未要求每槽全 cause 位翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1980
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：验证规格按 cause 等价类（0..11 单 hot）定向覆盖，未要求每槽全 cause 位翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1981
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：验证规格按 cause 等价类（0..11 单 hot）定向覆盖，未要求每槽全 cause 位翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1983
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：验证规格按 cause 等价类（0..11 单 hot）定向覆盖，未要求每槽全 cause 位翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1984
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：验证规格按 cause 等价类（0..11 单 hot）定向覆盖，未要求每槽全 cause 位翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1985
      point: "\x01f\x02/home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv\x01\
        l\x021985\x01n\x0219\x01page\x02v_toggle/LoadQueueReplay\x01o\x02cause_31[12]\x01h\x02TOP.LoadQueueReplay_top.LoadQueueReplay"
      status: justified
      reason: 验证规格 RES-OOD：C_MF(12) 超出合法生产者域，合法单 hot cause 为 0..11，cause_12 恒为 0。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1985
      point: "\x01f\x02/home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv\x01\
        l\x021985\x01n\x0219\x01page\x02v_toggle/LoadQueueReplay\x01o\x02cause_31[1]\x01h\x02TOP.LoadQueueReplay_top.LoadQueueReplay"
      status: optional
      reason: 非必验翻转：验证规格按 cause 等价类（0..11 单 hot）定向覆盖，未要求每槽全 cause 位翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1986
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：验证规格按 cause 等价类（0..11 单 hot）定向覆盖，未要求每槽全 cause 位翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1987
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：验证规格按 cause 等价类（0..11 单 hot）定向覆盖，未要求每槽全 cause 位翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1988
      group:
        scope: source-line
      status: justified
      reason: 验证规格 RES-OOD：C_MF(12) 超出合法生产者域，合法单 hot cause 为 0..11，cause_12 恒为 0。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 1989
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：验证规格按 cause 等价类（0..11 单 hot）定向覆盖，未要求每槽全 cause 位翻转；toggle 覆盖率 95.74% 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 2031
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 2037
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 2045
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 2107
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 2111
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 2117
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 2124
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 2127
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 2128
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 2135
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 2139
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 2140
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 2143
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 2146
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 2147
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 2155
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 2161
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 2164
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 2166
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 2167
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 2169
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 2170
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 2189
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 2190
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 2200
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 2211
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 2212
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 2213
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 2220
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 2221
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 2225
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 2228
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 2232
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 2233
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 2236
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 2242
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 2244
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 2246
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 2247
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 2268
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 2269
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 2271
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 2272
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 2274
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 2275
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 2278
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 2328
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 2329
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 2330
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 3194
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 3201
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 3202
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 3203
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 3208
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 3209
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 3215
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 3216
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 3222
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 3247
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 3251
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 3259
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 3263
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 3275
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 3277
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 3279
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 3281
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 3283
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 3285
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 3287
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 3289
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 3301
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 3303
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 3309
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 3707
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 3708
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 3741
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 3744
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 3750
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 3756
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 3762
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 3768
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 3774
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 3780
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 3801
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 3804
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 3813
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 3819
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 3825
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 3828
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 3834
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 3840
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 3843
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 3932
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 4021
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 4220
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 4255
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 5872
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：perf 计数器高位需极大事件数才翻转，验证规格按事件类型定向而非计数满量程；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 5874
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：perf 计数器高位需极大事件数才翻转，验证规格按事件类型定向而非计数满量程；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 5887
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：perf 计数器高位需极大事件数才翻转，验证规格按事件类型定向而非计数满量程；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 5888
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：perf 计数器高位需极大事件数才翻转，验证规格按事件类型定向而非计数满量程；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 6747
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 7025
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 7031
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 7035
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 7045
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 7049
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 7059
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 7063
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 7067
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 7081
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 7095
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 7109
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 7123
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 7129
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 7133
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 7143
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 7147
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 7157
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 7161
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 7165
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 7171
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 7175
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 7185
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 7189
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 7207
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 7213
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 7217
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 7221
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 7235
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 7241
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 7245
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 7249
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 7255
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 7259
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 7263
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 7277
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 7297
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 7301
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 7347
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 7375
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 7389
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 7395
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 7399
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 7409
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 7413
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 7417
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 7431
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 7437
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 7441
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 7465
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 7469
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 7473
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 7493
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 7497
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay.sv
      line: 7501
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：内部选择/状态/指针组合位在等价类定向与随机范围内未全部翻转，验证规格声明不穷举全部槽×时序交叉；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay_top.sv
      line: 100
      group:
        scope: source-line
      status: justified
      reason: 验证规格 RES-OOD：C_MF(12) 超出合法生产者域，合法单 hot cause 为 0..11，cause_12 恒为 0。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay_top.sv
      line: 122
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：顶层输入端口位按验证规格等价类定向驱动，未穷举全部输入位组合；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay_top.sv
      line: 137
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：顶层输入端口位按验证规格等价类定向驱动，未穷举全部输入位组合；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay_top.sv
      line: 152
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：顶层输入端口位按验证规格等价类定向驱动，未穷举全部输入位组合；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay_top.sv
      line: 153
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：顶层输入端口位按验证规格等价类定向驱动，未穷举全部输入位组合；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay_top.sv
      line: 158
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：顶层输入端口位按验证规格等价类定向驱动，未穷举全部输入位组合；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay_top.sv
      line: 220
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：顶层输入端口位按验证规格等价类定向驱动，未穷举全部输入位组合；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay_top.sv
      line: 225
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：顶层输入端口位按验证规格等价类定向驱动，未穷举全部输入位组合；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay_top.sv
      line: 226
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：顶层输入端口位按验证规格等价类定向驱动，未穷举全部输入位组合；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay_top.sv
      line: 231
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：顶层输入端口位按验证规格等价类定向驱动，未穷举全部输入位组合；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay_top.sv
      line: 239
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：st store/ready 原始输入端口位按等价类定向驱动，未穷举全部 64 位向量与 lane1 端口组合；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay_top.sv
      line: 246
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：st store/ready 原始输入端口位按等价类定向驱动，未穷举全部 64 位向量与 lane1 端口组合；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay_top.sv
      line: 247
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：st store/ready 原始输入端口位按等价类定向驱动，未穷举全部 64 位向量与 lane1 端口组合；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay_top.sv
      line: 252
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：st store/ready 原始输入端口位按等价类定向驱动，未穷举全部 64 位向量与 lane1 端口组合；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay_top.sv
      line: 255
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：st store/ready 原始输入端口位按等价类定向驱动，未穷举全部 64 位向量与 lane1 端口组合；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay_top.sv
      line: 258
      group:
        scope: source-line
      status: justified
      reason: 独立合同 entrance 仅取 0x02(C_DM/C_UNCACHE) 或 0x08(其他 cause)，该位恒为 0，不可翻转。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay_top.sv
      line: 290
      group:
        scope: source-line
      status: justified
      reason: 独立合同 fullva={14'b0,vaddr[49:0]}（设计规格 LRQ-PAYLOAD / expected_replay_payload 零扩展规则），bit>=50 恒为 0，不可翻转。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay_top.sv
      line: 300
      group:
        scope: source-line
      status: justified
      reason: 独立合同 entrance 仅取 0x02(C_DM/C_UNCACHE) 或 0x08(其他 cause)，该位恒为 0，不可翻转。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay_top.sv
      line: 301
      group:
        scope: source-line
      status: justified
      reason: 独立合同 accessType_instrType 仅取 1(标量) 或 2(向量)，bit2 恒为 0，不可翻转。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay_top.sv
      line: 305
      group:
        scope: source-line
      status: justified
      reason: 独立合同导出 exceptionVec 5 位在 replay 时清零（设计规格 LRQ-PAYLOAD / FP-PAYLOAD-EXC），恒为 0。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay_top.sv
      line: 319
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：replay 输出 payload 位按等价类定向场景采样，未穷举所有字段位组合；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay_top.sv
      line: 332
      group:
        scope: source-line
      status: justified
      reason: 独立合同 fullva={14'b0,vaddr[49:0]}（设计规格 LRQ-PAYLOAD / expected_replay_payload 零扩展规则），bit>=50 恒为 0，不可翻转。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay_top.sv
      line: 342
      group:
        scope: source-line
      status: justified
      reason: 独立合同 entrance 仅取 0x02(C_DM/C_UNCACHE) 或 0x08(其他 cause)，该位恒为 0，不可翻转。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay_top.sv
      line: 374
      group:
        scope: source-line
      status: justified
      reason: 独立合同 fullva={14'b0,vaddr[49:0]}（设计规格 LRQ-PAYLOAD / expected_replay_payload 零扩展规则），bit>=50 恒为 0，不可翻转。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay_top.sv
      line: 414
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：st store/ready 原始输入端口位按等价类定向驱动，未穷举全部 64 位向量与 lane1 端口组合；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay_top.sv
      line: 418
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：st store/ready 原始输入端口位按等价类定向驱动，未穷举全部 64 位向量与 lane1 端口组合；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay_top.sv
      line: 419
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：st store/ready 原始输入端口位按等价类定向驱动，未穷举全部 64 位向量与 lane1 端口组合；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay_top.sv
      line: 429
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：st store/ready 原始输入端口位按等价类定向驱动，未穷举全部 64 位向量与 lane1 端口组合；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay_top.sv
      line: 439
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：st store/ready 原始输入端口位按等价类定向驱动，未穷举全部 64 位向量与 lane1 端口组合；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay_top.sv
      line: 441
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：st store/ready 原始输入端口位按等价类定向驱动，未穷举全部 64 位向量与 lane1 端口组合；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay_top.sv
      line: 447
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：st store/ready 原始输入端口位按等价类定向驱动，未穷举全部 64 位向量与 lane1 端口组合；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay_top.sv
      line: 453
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：st store/ready 原始输入端口位按等价类定向驱动，未穷举全部 64 位向量与 lane1 端口组合；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay_top.sv
      line: 456
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：st store/ready 原始输入端口位按等价类定向驱动，未穷举全部 64 位向量与 lane1 端口组合；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay_top.sv
      line: 457
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：st store/ready 原始输入端口位按等价类定向驱动，未穷举全部 64 位向量与 lane1 端口组合；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay_top.sv
      line: 466
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：st store/ready 原始输入端口位按等价类定向驱动，未穷举全部 64 位向量与 lane1 端口组合；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay_top.sv
      line: 469
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：st store/ready 原始输入端口位按等价类定向驱动，未穷举全部 64 位向量与 lane1 端口组合；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay_top.sv
      line: 471
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：st store/ready 原始输入端口位按等价类定向驱动，未穷举全部 64 位向量与 lane1 端口组合；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay_top.sv
      line: 483
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：st store/ready 原始输入端口位按等价类定向驱动，未穷举全部 64 位向量与 lane1 端口组合；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay_top.sv
      line: 486
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：st store/ready 原始输入端口位按等价类定向驱动，未穷举全部 64 位向量与 lane1 端口组合；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay_top.sv
      line: 506
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：st store/ready 原始输入端口位按等价类定向驱动，未穷举全部 64 位向量与 lane1 端口组合；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay_top.sv
      line: 507
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：st store/ready 原始输入端口位按等价类定向驱动，未穷举全部 64 位向量与 lane1 端口组合；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay_top.sv
      line: 509
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：st store/ready 原始输入端口位按等价类定向驱动，未穷举全部 64 位向量与 lane1 端口组合；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay_top.sv
      line: 514
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：st store/ready 原始输入端口位按等价类定向驱动，未穷举全部 64 位向量与 lane1 端口组合；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay_top.sv
      line: 517
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：st store/ready 原始输入端口位按等价类定向驱动，未穷举全部 64 位向量与 lane1 端口组合；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay_top.sv
      line: 525
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：st store/ready 原始输入端口位按等价类定向驱动，未穷举全部 64 位向量与 lane1 端口组合；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay_top.sv
      line: 551
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：perf 计数器高位需极大事件数才翻转，验证规格按事件类型定向而非计数满量程；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay_top.sv
      line: 552
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：perf 计数器高位需极大事件数才翻转，验证规格按事件类型定向而非计数满量程；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay_top.sv
      line: 553
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：perf 计数器高位需极大事件数才翻转，验证规格按事件类型定向而非计数满量程；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay_top.sv
      line: 554
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：perf 计数器高位需极大事件数才翻转，验证规格按事件类型定向而非计数满量程；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay_top.sv
      line: 555
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：perf 计数器高位需极大事件数才翻转，验证规格按事件类型定向而非计数满量程；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay_top.sv
      line: 556
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：perf 计数器高位需极大事件数才翻转，验证规格按事件类型定向而非计数满量程；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay_top.sv
      line: 557
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：perf 计数器高位需极大事件数才翻转，验证规格按事件类型定向而非计数满量程；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay_top.sv
      line: 558
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：perf 计数器高位需极大事件数才翻转，验证规格按事件类型定向而非计数满量程；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay_top.sv
      line: 560
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：perf 计数器高位需极大事件数才翻转，验证规格按事件类型定向而非计数满量程；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay_top.sv
      line: 561
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：perf 计数器高位需极大事件数才翻转，验证规格按事件类型定向而非计数满量程；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay_top.sv
      line: 562
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：perf 计数器高位需极大事件数才翻转，验证规格按事件类型定向而非计数满量程；toggle 已满足 90% 阈值，保留为可选缺口。
    - metric: toggle
      build: 511212b17329be331a5e82f1df327716ea4064c459da745864023780752a954f
      source: /home/piyan/XS/workspace/output/task-000034/workspace/ut_project/dut/LoadQueueReplay/LoadQueueReplay_top.sv
      line: 563
      group:
        scope: source-line
      status: optional
      reason: 非必验翻转：perf 计数器高位需极大事件数才翻转，验证规格按事件类型定向而非计数满量程；toggle 已满足 90% 阈值，保留为可选缺口。
```
