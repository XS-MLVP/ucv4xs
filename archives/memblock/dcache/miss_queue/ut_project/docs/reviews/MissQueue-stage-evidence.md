
# MissQueue 分阶段复核证据

## 来源与范围

本文件记录阶段 `32-refine_test_cases_based_on_functional_points-按功能点补充测试`、`17-constrained_random`、`18-line_coverage_analysis_and_improvement` 与 `19-verification_review_and_summary-综合复核与残余` 的复核结果。当前签名全量为 `results/20261225T141903Z-63ce7a9c`（seed=17，waveforms=false，full_selection=true，80 PASS / 0 FAIL / 11 UNCERTAIN）；复核覆盖 `ut_project/docs/spec/verification/MissQueue.md` 的 52 个 active 场景与 deferred/open 场景，以及 `ut_project/coverage.py` 中 15 个正式 covergroup。全部功能覆盖组在当前全量运行中达到 goal 100%（overall functional coverage 100%，covered=true，15/15 goal_met）。

`document_mode=derive`、`documents={}` 未变：所有需求与独立预期仍为推断/开放状态，本证据不构成硬件 PASS，也不把任何 deferred/open/out-of-domain 场景提升为已确认合同。11 个 `@pytest.mark.uncertain` 观察用例只证明合法激励已执行并产生可记录快照，不计入 PASS，也不作为 RTL 正确性判据。

## 覆盖模型修订说明

- 保留全部 15 个 covergroup 及全部正常 bin/cross，不删除 bin、不降低 goal、不缩减 cross。
- 为使单次采样能同时记录该事件适用的 point，在多点组中新增 `not_applicable` 哨兵 bin（`Bin.ignore(Bin.values(99))`）；忽略 bin 不参与覆盖率分母，也不掩盖任何正常 bin。
- `reset_cancel.reset_contract_state.contract_confirmed` 改为 `Bin.ignore(Bin.values(1))`：derive 模式下不存在可独立确认的 reset/cancel 合同，无法诚实命中；对应状态仍以 `observed_open` 记录。
- 采样接线已覆盖环境 monitor/compare 路径（accept/acquire/reset/bypass 观测）与真实断言后的测试级语义采样；任何功能 bin 命中均不替代断言通过。

## 逐场景断言与完成义务复核

- 请求握手与分配（S-IF-READY-*、S-WBQ-BLOCK-CONTRACT、S-ALLOC-SINGLE/CONSEC-MULTI/SAME-CYCLE/BITMAP-SWEEP/LOWEST-AFTER-FREE）：active 场景逐笔核对 ready/valid 边界、resp_handled/id、最低空闲位图 id 与无重复 owner/Acquire；`S-ALLOC-BITMAP-SWEEP` 对 16 笔块不重叠 load 逐身份对账，`io_full` 仅辅助记录且明确不作为 oracle。`S-WBQ-BLOCK-CONTRACT` 与 `S-ALLOC-LOWEST-AFTER-FREE` 为 uncertain 观察，仅断言协议不变量/快照有效性。
- Acquire/字段/反压（S-ACQ-FIELDS-*、S-ACQ-BACKPRESSURE、S-ACQ-NO-DUP、S-CHANNEL-PAIR）：核对 opcode/address/size/source/user_alias/user_vaddr 与 channel；反压 hold 与释放后 quiet window 均已断言且采样。
- Merge 与多口（S-MERGE-*、S-MULTI-*）：load/store hit、alias/block miss、AMO 不合并、窗口关闭、leader/follower、不兼容组合、port0 间接对账均按独立模型断言；port0 的 resp 观察缺口保持 OBS-RESP0/OBS-MERGED 残余。
- Store/AMO/BtoT（S-STORE-*、S-AMO-FIELDS、S-BTOT-WAY、S-OCCUPY-OUT-OF-DOMAIN）：store 权限/数据合并（full mask、partial、cross-beat、second merge）与 AMO 字段逐项对照独立 64B line 模型；BtoT occupy_way/evict marker/replay 按独立规则断言，`io_occupy_fail` 属 DCache top 域，仅记录。
- Refill/错误/Finish（S-REFILL-*、S-FINISH-*）：双 beat 组装、backpressure、replay、不完整/负向 refill_info 控制、四类 error kind 及 channel0/1 配对均已断言；error 按独立 OR 模型核对，Finish sink/channel 与单次 Finish 断言完成。
- Release/复用（S-REUSE-CONSENSUS-RELEASE、S-REUSE-ALL-FREE-ID0、S-RELEASE-SUBSET-COMBOS、S-RELEASE-AMO-VS-NONAMO）：consensus release 与全空后 id0 复用经真实流程断言并采样；子集组合与 AMO/非 AMO 对照为 uncertain 观察，不声称 release 合同确认。
- CMO（S-CMO-OPCODES、S-CMO-CHANNEL-PAIR、S-CMO-ACK-ERROR、S-CMO-BACKPRESSURE）：三种 opcode × 两通道全部执行并核对 A-channel opcode/address/channel、CBOAck denied/corrupt 传递、串行拒绝与响应反压。
- Store flag/probe/replace/store block/capacity/oos（S-STORE-FLAG-*、S-PROBE-REPLACE-CONFLICT、S-STORE-BLOCK-CONTRACT、S-FULL-16-CONTRACT、S-OOS-IDLE）：store flag 逐周期断言与多 store 释放边沿核对；probe/replace/store block/capacity 观察与不确定场景按 open 合同仅记录配对快照（mismatch 断言 0，冲突阶段只断言位有效）；oos_bypass 仅在真实构建中验证输入 bundle 中性后采样监控域，不作为 PASS oracle。
- Reset/cancel（S-RESET-INFLIGHT、S-CANCEL-REQUEST）：在途 entry、pipe_reg、CMO 复位与 idle/with-owner cancel 均为 uncertain 观察，仅记录前后快照和协议不变量，保持 MQ-RESET/MQ-IF-READY 残余开放。

## 综合复核（19-verification_review_and_summary）

- 当前签名全量：`results/20261225T141903Z-63ce7a9c`（full_selection=true，seed=17，80 PASS / 0 FAIL / 11 UNCERTAIN；91 个 nodeid）。`UTProject(action="audit", phase="groups")`、`phase="checkpoints"`、`phase="refine"` 均通过；`document_mode=derive`、`documents={}` 无独立输入文档，按工作流跳过逐物理行 `line_map`，所有 requirements/checkpoints 保持 inferred/open。
- 功能覆盖：15/15 covergroup 均 goal_met，overall 100%，covered=true。原生覆盖审阅对应当前全量且 `review.state=complete`、`gaps=[]`：raw line 1273/1326=96.00%（effective 100%，阈值 99）、branch 145/156=92.95%（effective 100%，阈值 99）、toggle 21632/23386=92.50%（effective 99.58%，阈值 90，92 个 optional）。
- 随机策略：7 个 `@pytest.mark.random` 真实 DUT 节点在当前全量 PASS，declared_native_seed=17；38 个场景 tested、28 个 not-applicable 逐项给出理由。`UTProject(action="audit", phase="random")` 使用当前全量对账通过。
- 静态候选：`MissQueue-static-review.md` 14 个候选为 1 ruled-out、2 out-of-domain、11 unconfirmed、0 rtl；引用 nodeid 在当前全量仍存在且 PASS，无 FAIL 节点，因此没有 `docs/bugs/open` 报告。
- 复核对应关系：`refine_tests`、`random`、`line_coverage` 与 `review` 条目均引用当前签名全量 `results/20261225T141903Z-63ce7a9c`。代码未变时复用已有完整运行；新增 3 个 native 覆盖扫描测试未改变已复核场景断言/完成义务。
- 残余与未证明：11 个 UNCERTAIN 观察用例（deferred/open 场景）、OBS-RESP0/OBS-MERGED 观察缺口、MQ-RELEASE/MQ-RESET/MQ-PROBE-REPLACE/MQ-STORE-BLOCK/MQ-FULL 等 open 合同、prefetch/L2 hint/WFI/forward/BtoT occupy_fail/OOS 出域范围持续披露。登记残余不构成硬件验收，本报告不宣称硬件 PASS。

## 残余与未确认项

- 11 个 uncertain 观察用例对应的 deferred 场景仍为 open：S-WBQ-BLOCK-CONTRACT、S-RELEASE-SUBSET-COMBOS、S-RELEASE-AMO-VS-NONAMO、S-ALLOC-LOWEST-AFTER-FREE、S-PROBE-REPLACE-CONFLICT、S-STORE-BLOCK-CONTRACT、S-RESET-INFLIGHT（3 个观察）、S-CANCEL-REQUEST（2 个观察）。
- 观察缺口 OBS-RESP0/OBS-MERGED 与 out-of-domain 项（io_full 合同、io_occupy_fail 归属、occupy 输出关系、OOS bypass 域）保持记录，不提升为确认。
- 所有 requirements/checkpoints 仍为 inferred/open；下一步进入收尾复核/交接时需保留这些残余，不得将其表述为硬件通过。

```yaml
kind: stage_evidence
dut: MissQueue
reviews:
  refine_tests:
    run: results/20261225T141903Z-63ce7a9c
    observation: 全量运行 80 PASS/0 FAIL/11 UNCERTAIN；15/15 功能覆盖组 goal 100%（overall 100%，covered=true）。52 个 active 场景逐项复核断言与完成义务：req/alloc/acquire/merge/store-amo/refill/error-finish/release-reuse/cmo/store-flag
      按独立模型断言并采样；S-ALLOC-BITMAP-SWEEP 新增并完成 16 槽位最低空闲位图与容量边界辅助观察；probe/replace、store-block、reset/cancel、release 子集、WBQ block 等
      deferred/open 场景以 @pytest.mark.uncertain 观察执行，仅断言协议不变量与快照有效性，不计 PASS、不确认合同。当前全量相对阶段 32 增加 3 个 native 覆盖扫描测试（API 角色 PASS），未改变已复核
      active 场景的断言与完成义务。覆盖模型保留全部 15 组与正常 bin/cross，仅添加 not_applicable 忽略哨兵与因 derive 模式无法确认而忽略的 reset_contract_state.contract_confirmed；OBS-RESP0/OBS-MERGED、io_full/io_occupy_fail/oos
      等残余保持 open。
    source: ut_project/docs/spec/verification/MissQueue.md
    next_action: >-
      保留 11 个 uncertain 观察场景与 open/out-of-domain 残余，进入后续复核/交接；不得将观察或功能 bin 命中表述为硬件 PASS。
  random:
    run: results/20261225T141903Z-63ce7a9c
    source: ut_project/docs/spec/verification/MissQueue.md#2-行为等价类与结果域矩阵
    observation: 按验证规格 66 个已声明场景逐项评估随机是否增加输入、历史或组合空间：38 个场景由 7 个 @pytest.mark.random 真实 DUT 用例覆盖（seed=17，fixture 声明 toffee_ut_seed=17
      并传入 +verilator+seed+17），覆盖随机字段/通道/别名/掩码/数据/字节合并/错误 OR/背压拍数与 CMO 流程；28 个场景判为 not-applicable，分别因 open 合同/观察缺口/有限可穷举/出域并逐项给出理由。当前签名全量
      results/20261225T141903Z-63ce7a9c（full_selection=true，80 PASS/0 FAIL/11 UNCERTAIN）中 7 个 random 节点全部 PASS，未暴露随机 FAIL；随机不替代定向组合与独立
      expected。
    next_action: 保留 28 个 not-applicable 场景的 open/出域/有限穷举残余；若规格、模型或环境变化，仅复验受影响的 @pytest.mark.random 用例并重新发布全量对账。
    strategies:
    - scenario: S-IF-READY-BASIC
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_multiport_same_cycle_alloc_and_acquire
    - scenario: S-ALLOC-SINGLE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_load_fields_backpressure_refill_and_reuse
    - scenario: S-ALLOC-SAME-CYCLE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_multiport_same_cycle_alloc_and_acquire
    - scenario: S-ACQ-FIELDS-LOAD
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_load_fields_backpressure_refill_and_reuse
    - scenario: S-ACQ-FIELDS-STORE-AMO
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_amo_btot_and_full_store_fields
    - scenario: S-ACQ-BACKPRESSURE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_load_fields_backpressure_refill_and_reuse
    - scenario: S-ACQ-NO-DUP
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_multiport_same_cycle_alloc_and_acquire
    - scenario: S-CHANNEL-PAIR
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_refill_error_finish_backpressure
    - scenario: S-MERGE-LOAD-HIT
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_merge_hit_alias_block_amo_and_window
    - scenario: S-MERGE-STORE-HIT
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_store_byte_merge_second_store_and_flag
    - scenario: S-MERGE-ALIAS-MISS
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_merge_hit_alias_block_amo_and_window
    - scenario: S-MERGE-BLOCK-MISS
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_merge_hit_alias_block_amo_and_window
    - scenario: S-MERGE-AMO-NOMERGE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_merge_hit_alias_block_amo_and_window
    - scenario: S-MERGE-WINDOW-CLOSED
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_merge_hit_alias_block_amo_and_window
    - scenario: S-STORE-PERM-PARTIAL
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_store_byte_merge_second_store_and_flag
    - scenario: S-STORE-DATA-SINGLE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_store_byte_merge_second_store_and_flag
    - scenario: S-STORE-DATA-FULL-MASK
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_amo_btot_and_full_store_fields
    - scenario: S-STORE-DATA-SECOND-MERGE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_store_byte_merge_second_store_and_flag
    - scenario: S-STORE-DATA-CROSS-BEAT
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_store_byte_merge_second_store_and_flag
    - scenario: S-AMO-FIELDS
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_amo_btot_and_full_store_fields
    - scenario: S-BTOT-WAY
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_amo_btot_and_full_store_fields
    - scenario: S-REFILL-ASSEMBLY
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_load_fields_backpressure_refill_and_reuse
    - scenario: S-REFILL-BACKPRESSURE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_load_fields_backpressure_refill_and_reuse
    - scenario: S-REFILL-INCOMPLETE-HOLD
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_load_fields_backpressure_refill_and_reuse
    - scenario: S-REFILL-INFO-HIT
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_refill_error_finish_backpressure
    - scenario: S-REFILL-ERR-DENIED
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_refill_error_finish_backpressure
    - scenario: S-REFILL-ERR-CORRUPT
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_refill_error_finish_backpressure
    - scenario: S-REFILL-ERR-OR-COMBO
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_refill_error_finish_backpressure
    - scenario: S-FINISH-SINK-SAME-CHANNEL
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_refill_error_finish_backpressure
    - scenario: S-FINISH-BACKPRESSURE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_refill_error_finish_backpressure
    - scenario: S-FINISH-ONCE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_refill_error_finish_backpressure
    - scenario: S-REUSE-CONSENSUS-RELEASE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_load_fields_backpressure_refill_and_reuse
    - scenario: S-REUSE-ALL-FREE-ID0
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_load_fields_backpressure_refill_and_reuse
    - scenario: S-CMO-OPCODES
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_cmo_opcode_channel_ack_and_backpressure
    - scenario: S-CMO-CHANNEL-PAIR
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_cmo_opcode_channel_ack_and_backpressure
    - scenario: S-CMO-ACK-ERROR
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_cmo_opcode_channel_ack_and_backpressure
    - scenario: S-CMO-BACKPRESSURE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_cmo_opcode_channel_ack_and_backpressure
    - scenario: S-STORE-FLAG-BASIC
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_store_byte_merge_second_store_and_flag
    - scenario: S-IF-READY-PORT0-INDIRECT
      status: not-applicable
      reason: port 0 handled/id/merged 无直接导出（OBS-RESP0/OBS-MERGED），随机只改变输入值而不增加可判定的观察结果域；间接 Acquire/miss_id 计数由定向用例与随机多口用例覆盖，不能关闭该观察缺口
    - scenario: S-RESET-INFLIGHT
      status: not-applicable
      reason: MQ-RESET 合同 open，缺独立复位生效沿与在途终态 oracle；随机不能为未确认语义制造期望，定向观察保持 uncertain
    - scenario: S-CANCEL-REQUEST
      status: not-applicable
      reason: MQ-RESET/MQ-IF-READY 的 cancel 合法点与拒绝语义 open；无独立 oracle，随机不适用
    - scenario: S-ALLOC-CONSEC-MULTI
      status: not-applicable
      reason: 连续分配的最低空闲位图行为由定向 4 笔测试穷举端口集合；随机单笔与同拍多口已覆盖端口/地址取值空间，不新增结果域
    - scenario: S-ALLOC-BITMAP-SWEEP
      status: not-applicable
      reason: 16 槽位顺序占满与容量边界是确定性系统扫描，定向测试已覆盖每个 id 与边界；随机不增加边界状态
    - scenario: S-ALLOC-LOWEST-AFTER-FREE
      status: not-applicable
      reason: 依赖 MQ-RELEASE open 释放合同，无独立 oracle；随机不能确定释放后最低位规则
    - scenario: S-MERGE-PORT0-INDIRECT
      status: not-applicable
      reason: port 0 merged/handled 直接观察缺失（OBS-RESP0/OBS-MERGED），随机不增加可判定的观察结果域；定向间接计数已覆盖
    - scenario: S-MULTI-LEADER-FOLLOWER
      status: not-applicable
      reason: 同拍端口/类型兼容组合是有限集合，定向多口测试已逐组合覆盖；随机地址/alias 只改变等值关系而非合并类别
    - scenario: S-MULTI-INCOMPATIBLE-NOMERGE
      status: not-applicable
      reason: 不兼容类型组合为有限集合，定向成对测试已覆盖；随机不新增兼容类别
    - scenario: S-MULTI-PORT0-ACCT
      status: not-applicable
      reason: port 0 记账只能间接观察且 OBS-RESP0/OBS-MERGED 为 open 缺口；随机不增加直接可判定结果
    - scenario: S-MULTI-PREFETCH-LEADER
      status: not-applicable
      reason: source≥3 prefetch producer 合同本轮出域，由 DCache 顶层/后续配置承接；随机不适用
    - scenario: S-STORE-PERM-FULL
      status: not-applicable
      reason: full_overwrite=1 为单一固定权限组合，定向固定答案测试已逐字段核对；随机数据由 S-STORE-DATA-FULL-MASK 的随机用例覆盖
    - scenario: S-STORE-PERM-COH-PAIR
      status: not-applicable
      reason: req_coh_state 仅 2 bit（4 值），定向成对控制已覆盖可区分取值；param 映射仍为 inferred，随机不新增权限结果域
    - scenario: S-REFILL-REPLAY
      status: not-applicable
      reason: 单比特 replay 控制的重发规则由定向状态转换用例覆盖；随机时序不产生新的结果域或独立期望
    - scenario: S-REFILL-L2HINT-TRIGGER
      status: not-applicable
      reason: io_l2_hint 属本轮出域旁路，无独立 producer 合同与观察依据；随机不适用
    - scenario: S-REFILL-INFO-NEGATIVE
      status: not-applicable
      reason: 三种负对照（非末拍、s2 未命中、entry 无效）为有限判定表，定向测试已逐项覆盖；随机不新增判定条件
    - scenario: S-REFILL-INFO-PREFETCH-LATENCY
      status: not-applicable
      reason: prefetch 源非零 refill_latency 分支出域且无独立合同；随机不适用
    - scenario: S-REFILL-ERR-NODATA-GRANT
      status: not-applicable
      reason: 无数据 Grant opcode 是单一协议情形且无数据字节空间，定向双通道测试已覆盖；随机不新增输入维度
    - scenario: S-RELEASE-SUBSET-COMBOS
      status: not-applicable
      reason: MQ-RELEASE 合同 open 且文档/RTL 释放条件冲突；无独立 oracle，随机不适用
    - scenario: S-RELEASE-AMO-VS-NONAMO
      status: not-applicable
      reason: MQ-RELEASE open，AMO 与非 AMO 释放差异未确认；无独立 oracle，随机不适用
    - scenario: S-PROBE-REPLACE-CONFLICT
      status: not-applicable
      reason: MQ-PROBE-REPLACE 阻塞条件 open（文档末拍 vs RTL w_grantfirst/地址匹配）；无独立 oracle，随机不适用
    - scenario: S-STORE-BLOCK-CONTRACT
      status: not-applicable
      reason: MQ-STORE-BLOCK 接口语义与 alias/pipe_reg 合同未定义；无独立 oracle，随机不适用
    - scenario: S-STORE-FLAG-PIPE-REG
      status: not-applicable
      reason: pipe_reg 是否计入 io_mshr_store_empty 为 inferred/open 差异；定向不确定观察仅记录，随机不能确认合同
    - scenario: S-STORE-FLAG-MULTI-RELEASE
      status: not-applicable
      reason: 在途 store 数量仅 0/1/2 且释放顺序有限，定向多 store 释放测试已逐拍覆盖；随机不增加状态数
    - scenario: S-FULL-16-CONTRACT
      status: not-applicable
      reason: MQ-FULL open，io_full 门限/是否含 pipe_reg 未确认；无独立 oracle，随机不适用
    - scenario: S-WBQ-BLOCK-CONTRACT
      status: not-applicable
      reason: MQ-WBQ-BLOCK 合法产生条件与事务语义未定义；无独立 oracle，随机不适用
    - scenario: S-OCCUPY-OUT-OF-DOMAIN
      status: not-applicable
      reason: BtoT occupy 集合与 LoadPipe occupy_fail 反馈归 DCache 顶层且 MQ-OCCUPY open；出域，随机不适用
    - scenario: S-OOS-IDLE-MONITOR
      status: not-applicable
      reason: 旁路 producer 合同未确认且仅监控，由 DCache 顶层/后续配置承接；出域，随机不适用
  line_coverage:
    run: results/20261225T141903Z-63ce7a9c
    source: MissQueue/design__functional-points-miss-queue.md
    observation: 已核对当前全量 results/20261225T141903Z-63ce7a9c（seed 17，80 PASS/0 FAIL/11 UNCERTAIN）：行 1273/1326=96.003%，分支 145/156=92.949%，toggle
      21632/23386=92.500%。新增 3 个真实 DUT 覆盖扫描测试在定向运行 results/20261225T140844Z-8a9e27ad 中 3 PASS；相对同 seed 基线 results/20261225T134712Z-74e07854（toggle
      零点 3885）定向 delta 新命中 2131 点且行/分支无新命中，当前 toggle 零点 1754=3885-2131。当前全量与比较全量 results/20261225T141643Z-866f5c87 的差异来自随机 seed（337067
      vs 17），不是回归；line/branch 零点已逐类核对为 forward 快照、prefetch、顶层 DPI $finish 或 initial reset/beatsLeft 结构常量；toggle 零点按未纳入范围/结构常量
      justified，其余在 90% 阈值已满足下按 verification__README.md §3 记为 optional。
    next_action: 保留 3 个新增覆盖扫描测试与当前 review 依据；后续若扩展 forward/spec/prefetch/BtoT 域或修改 RTL，需重新跑全量并复核零点。当前无 gap，11 项 UNCERTAIN 继续按
      deferred/open 观察保留。
    uncovered:
    - metric: branch
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/MissQueue/CMOUnit.sv
      line: 151
      group:
        scope: source-line
      status: justified
      reason: initial 块中 if(reset) 的 else 分支只在 time-0 reset=0 时执行；环境 time 0 保持 reset=1，且该块是寄存器初始化赋值而非功能时序路径（CMOUnit.sv:134-159）。
    - metric: branch
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/MissQueue/MissEntry.sv
      line: 1290
      group:
        scope: source-line
      status: justified
      reason: initial 块中 if(reset) 的 else 分支只在 time-0 reset=0 时执行；环境 time 0 保持 reset=1，且该块是寄存器初始化赋值而非功能时序路径（MissEntry.sv:1290-1313）。
    - metric: branch
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 7824
      group:
        scope: source-line
      status: justified
      reason: MissQueue.sv:7824/7952/8007/8080 为 io_forward_*_s0Req_valid 的 if 分支；forward 旁路不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md
        §未纳入本轮范围）。
    - metric: branch
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 7952
      group:
        scope: source-line
      status: justified
      reason: MissQueue.sv:7824/7952/8007/8080 为 io_forward_*_s0Req_valid 的 if 分支；forward 旁路不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md
        §未纳入本轮范围）。
    - metric: branch
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 8007
      group:
        scope: source-line
      status: justified
      reason: MissQueue.sv:7824/7952/8007/8080 为 io_forward_*_s0Req_valid 的 if 分支；forward 旁路不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md
        §未纳入本轮范围）。
    - metric: branch
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 8080
      group:
        scope: source-line
      status: justified
      reason: MissQueue.sv:7824/7952/8007/8080 为 io_forward_*_s0Req_valid 的 if 分支；forward 旁路不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md
        §未纳入本轮范围）。
    - metric: branch
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 8302
      group:
        scope: source-line
      status: justified
      reason: MissQueue.sv:8302/8330/8370/8398 的 if(beatsLeft*) 真分支不可达：beatsLeft/beatsLeft_2 仅在 opcode[2]==0 时置位，合法 opcode 6/7/12/13/14
        的 bit2 均为 1；beatsLeft_1/_3 更新式从复位 0 起恒不置 1（RTL 8327-8329/8395-8397）。
    - metric: branch
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 8330
      group:
        scope: source-line
      status: justified
      reason: MissQueue.sv:8302/8330/8370/8398 的 if(beatsLeft*) 真分支不可达：beatsLeft/beatsLeft_2 仅在 opcode[2]==0 时置位，合法 opcode 6/7/12/13/14
        的 bit2 均为 1；beatsLeft_1/_3 更新式从复位 0 起恒不置 1（RTL 8327-8329/8395-8397）。
    - metric: branch
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 8370
      group:
        scope: source-line
      status: justified
      reason: MissQueue.sv:8302/8330/8370/8398 的 if(beatsLeft*) 真分支不可达：beatsLeft/beatsLeft_2 仅在 opcode[2]==0 时置位，合法 opcode 6/7/12/13/14
        的 bit2 均为 1；beatsLeft_1/_3 更新式从复位 0 起恒不置 1（RTL 8327-8329/8395-8397）。
    - metric: branch
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 8398
      group:
        scope: source-line
      status: justified
      reason: MissQueue.sv:8302/8330/8370/8398 的 if(beatsLeft*) 真分支不可达：beatsLeft/beatsLeft_2 仅在 opcode[2]==0 时置位，合法 opcode 6/7/12/13/14
        的 bit2 均为 1；beatsLeft_1/_3 更新式从复位 0 起恒不置 1（RTL 8327-8329/8395-8397）。
    - metric: branch
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 8754
      group:
        scope: source-line
      status: justified
      reason: initial 块中 if(reset) 的 else 分支只在 time-0 reset=0 时执行；环境 time 0 保持 reset=1，且该块是寄存器初始化赋值而非功能时序路径（MissQueue.sv:8754-8840）。
    - metric: line
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/MissQueue/MissEntry.sv
      line: 718
      status: justified
      reason: MissEntry.sv:718-719 仅在 prefetch 合并路径写 req_pf_source；prefetch/L2 hint 不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md
        §未纳入本轮范围）。
    - metric: line
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/MissQueue/MissEntry.sv
      line: 719
      status: justified
      reason: MissEntry.sv:718-719 仅在 prefetch 合并路径写 req_pf_source；prefetch/L2 hint 不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md
        §未纳入本轮范围）。
    - metric: line
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 7825
      status: justified
      reason: MissQueue.sv:7825-7840/7953-7968/8008/8081-8096 为 io_forward_* 快照与请求寄存器赋值；forward 旁路不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md
        §未纳入本轮范围）。
    - metric: line
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 7826
      status: justified
      reason: MissQueue.sv:7825-7840/7953-7968/8008/8081-8096 为 io_forward_* 快照与请求寄存器赋值；forward 旁路不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md
        §未纳入本轮范围）。
    - metric: line
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 7827
      status: justified
      reason: MissQueue.sv:7825-7840/7953-7968/8008/8081-8096 为 io_forward_* 快照与请求寄存器赋值；forward 旁路不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md
        §未纳入本轮范围）。
    - metric: line
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 7828
      status: justified
      reason: MissQueue.sv:7825-7840/7953-7968/8008/8081-8096 为 io_forward_* 快照与请求寄存器赋值；forward 旁路不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md
        §未纳入本轮范围）。
    - metric: line
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 7829
      status: justified
      reason: MissQueue.sv:7825-7840/7953-7968/8008/8081-8096 为 io_forward_* 快照与请求寄存器赋值；forward 旁路不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md
        §未纳入本轮范围）。
    - metric: line
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 7830
      status: justified
      reason: MissQueue.sv:7825-7840/7953-7968/8008/8081-8096 为 io_forward_* 快照与请求寄存器赋值；forward 旁路不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md
        §未纳入本轮范围）。
    - metric: line
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 7831
      status: justified
      reason: MissQueue.sv:7825-7840/7953-7968/8008/8081-8096 为 io_forward_* 快照与请求寄存器赋值；forward 旁路不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md
        §未纳入本轮范围）。
    - metric: line
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 7832
      status: justified
      reason: MissQueue.sv:7825-7840/7953-7968/8008/8081-8096 为 io_forward_* 快照与请求寄存器赋值；forward 旁路不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md
        §未纳入本轮范围）。
    - metric: line
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 7833
      status: justified
      reason: MissQueue.sv:7825-7840/7953-7968/8008/8081-8096 为 io_forward_* 快照与请求寄存器赋值；forward 旁路不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md
        §未纳入本轮范围）。
    - metric: line
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 7834
      status: justified
      reason: MissQueue.sv:7825-7840/7953-7968/8008/8081-8096 为 io_forward_* 快照与请求寄存器赋值；forward 旁路不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md
        §未纳入本轮范围）。
    - metric: line
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 7835
      status: justified
      reason: MissQueue.sv:7825-7840/7953-7968/8008/8081-8096 为 io_forward_* 快照与请求寄存器赋值；forward 旁路不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md
        §未纳入本轮范围）。
    - metric: line
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 7836
      status: justified
      reason: MissQueue.sv:7825-7840/7953-7968/8008/8081-8096 为 io_forward_* 快照与请求寄存器赋值；forward 旁路不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md
        §未纳入本轮范围）。
    - metric: line
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 7837
      status: justified
      reason: MissQueue.sv:7825-7840/7953-7968/8008/8081-8096 为 io_forward_* 快照与请求寄存器赋值；forward 旁路不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md
        §未纳入本轮范围）。
    - metric: line
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 7838
      status: justified
      reason: MissQueue.sv:7825-7840/7953-7968/8008/8081-8096 为 io_forward_* 快照与请求寄存器赋值；forward 旁路不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md
        §未纳入本轮范围）。
    - metric: line
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 7839
      status: justified
      reason: MissQueue.sv:7825-7840/7953-7968/8008/8081-8096 为 io_forward_* 快照与请求寄存器赋值；forward 旁路不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md
        §未纳入本轮范围）。
    - metric: line
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 7840
      status: justified
      reason: MissQueue.sv:7825-7840/7953-7968/8008/8081-8096 为 io_forward_* 快照与请求寄存器赋值；forward 旁路不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md
        §未纳入本轮范围）。
    - metric: line
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 7953
      status: justified
      reason: MissQueue.sv:7825-7840/7953-7968/8008/8081-8096 为 io_forward_* 快照与请求寄存器赋值；forward 旁路不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md
        §未纳入本轮范围）。
    - metric: line
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 7954
      status: justified
      reason: MissQueue.sv:7825-7840/7953-7968/8008/8081-8096 为 io_forward_* 快照与请求寄存器赋值；forward 旁路不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md
        §未纳入本轮范围）。
    - metric: line
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 7955
      status: justified
      reason: MissQueue.sv:7825-7840/7953-7968/8008/8081-8096 为 io_forward_* 快照与请求寄存器赋值；forward 旁路不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md
        §未纳入本轮范围）。
    - metric: line
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 7956
      status: justified
      reason: MissQueue.sv:7825-7840/7953-7968/8008/8081-8096 为 io_forward_* 快照与请求寄存器赋值；forward 旁路不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md
        §未纳入本轮范围）。
    - metric: line
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 7957
      status: justified
      reason: MissQueue.sv:7825-7840/7953-7968/8008/8081-8096 为 io_forward_* 快照与请求寄存器赋值；forward 旁路不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md
        §未纳入本轮范围）。
    - metric: line
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 7958
      status: justified
      reason: MissQueue.sv:7825-7840/7953-7968/8008/8081-8096 为 io_forward_* 快照与请求寄存器赋值；forward 旁路不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md
        §未纳入本轮范围）。
    - metric: line
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 7959
      status: justified
      reason: MissQueue.sv:7825-7840/7953-7968/8008/8081-8096 为 io_forward_* 快照与请求寄存器赋值；forward 旁路不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md
        §未纳入本轮范围）。
    - metric: line
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 7960
      status: justified
      reason: MissQueue.sv:7825-7840/7953-7968/8008/8081-8096 为 io_forward_* 快照与请求寄存器赋值；forward 旁路不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md
        §未纳入本轮范围）。
    - metric: line
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 7961
      status: justified
      reason: MissQueue.sv:7825-7840/7953-7968/8008/8081-8096 为 io_forward_* 快照与请求寄存器赋值；forward 旁路不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md
        §未纳入本轮范围）。
    - metric: line
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 7962
      status: justified
      reason: MissQueue.sv:7825-7840/7953-7968/8008/8081-8096 为 io_forward_* 快照与请求寄存器赋值；forward 旁路不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md
        §未纳入本轮范围）。
    - metric: line
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 7963
      status: justified
      reason: MissQueue.sv:7825-7840/7953-7968/8008/8081-8096 为 io_forward_* 快照与请求寄存器赋值；forward 旁路不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md
        §未纳入本轮范围）。
    - metric: line
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 7964
      status: justified
      reason: MissQueue.sv:7825-7840/7953-7968/8008/8081-8096 为 io_forward_* 快照与请求寄存器赋值；forward 旁路不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md
        §未纳入本轮范围）。
    - metric: line
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 7965
      status: justified
      reason: MissQueue.sv:7825-7840/7953-7968/8008/8081-8096 为 io_forward_* 快照与请求寄存器赋值；forward 旁路不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md
        §未纳入本轮范围）。
    - metric: line
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 7966
      status: justified
      reason: MissQueue.sv:7825-7840/7953-7968/8008/8081-8096 为 io_forward_* 快照与请求寄存器赋值；forward 旁路不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md
        §未纳入本轮范围）。
    - metric: line
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 7967
      status: justified
      reason: MissQueue.sv:7825-7840/7953-7968/8008/8081-8096 为 io_forward_* 快照与请求寄存器赋值；forward 旁路不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md
        §未纳入本轮范围）。
    - metric: line
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 7968
      status: justified
      reason: MissQueue.sv:7825-7840/7953-7968/8008/8081-8096 为 io_forward_* 快照与请求寄存器赋值；forward 旁路不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md
        §未纳入本轮范围）。
    - metric: line
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 8008
      status: justified
      reason: MissQueue.sv:7825-7840/7953-7968/8008/8081-8096 为 io_forward_* 快照与请求寄存器赋值；forward 旁路不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md
        §未纳入本轮范围）。
    - metric: line
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 8081
      status: justified
      reason: MissQueue.sv:7825-7840/7953-7968/8008/8081-8096 为 io_forward_* 快照与请求寄存器赋值；forward 旁路不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md
        §未纳入本轮范围）。
    - metric: line
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 8082
      status: justified
      reason: MissQueue.sv:7825-7840/7953-7968/8008/8081-8096 为 io_forward_* 快照与请求寄存器赋值；forward 旁路不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md
        §未纳入本轮范围）。
    - metric: line
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 8083
      status: justified
      reason: MissQueue.sv:7825-7840/7953-7968/8008/8081-8096 为 io_forward_* 快照与请求寄存器赋值；forward 旁路不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md
        §未纳入本轮范围）。
    - metric: line
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 8084
      status: justified
      reason: MissQueue.sv:7825-7840/7953-7968/8008/8081-8096 为 io_forward_* 快照与请求寄存器赋值；forward 旁路不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md
        §未纳入本轮范围）。
    - metric: line
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 8085
      status: justified
      reason: MissQueue.sv:7825-7840/7953-7968/8008/8081-8096 为 io_forward_* 快照与请求寄存器赋值；forward 旁路不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md
        §未纳入本轮范围）。
    - metric: line
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 8086
      status: justified
      reason: MissQueue.sv:7825-7840/7953-7968/8008/8081-8096 为 io_forward_* 快照与请求寄存器赋值；forward 旁路不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md
        §未纳入本轮范围）。
    - metric: line
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 8087
      status: justified
      reason: MissQueue.sv:7825-7840/7953-7968/8008/8081-8096 为 io_forward_* 快照与请求寄存器赋值；forward 旁路不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md
        §未纳入本轮范围）。
    - metric: line
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 8088
      status: justified
      reason: MissQueue.sv:7825-7840/7953-7968/8008/8081-8096 为 io_forward_* 快照与请求寄存器赋值；forward 旁路不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md
        §未纳入本轮范围）。
    - metric: line
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 8089
      status: justified
      reason: MissQueue.sv:7825-7840/7953-7968/8008/8081-8096 为 io_forward_* 快照与请求寄存器赋值；forward 旁路不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md
        §未纳入本轮范围）。
    - metric: line
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 8090
      status: justified
      reason: MissQueue.sv:7825-7840/7953-7968/8008/8081-8096 为 io_forward_* 快照与请求寄存器赋值；forward 旁路不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md
        §未纳入本轮范围）。
    - metric: line
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 8091
      status: justified
      reason: MissQueue.sv:7825-7840/7953-7968/8008/8081-8096 为 io_forward_* 快照与请求寄存器赋值；forward 旁路不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md
        §未纳入本轮范围）。
    - metric: line
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 8092
      status: justified
      reason: MissQueue.sv:7825-7840/7953-7968/8008/8081-8096 为 io_forward_* 快照与请求寄存器赋值；forward 旁路不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md
        §未纳入本轮范围）。
    - metric: line
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 8093
      status: justified
      reason: MissQueue.sv:7825-7840/7953-7968/8008/8081-8096 为 io_forward_* 快照与请求寄存器赋值；forward 旁路不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md
        §未纳入本轮范围）。
    - metric: line
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 8094
      status: justified
      reason: MissQueue.sv:7825-7840/7953-7968/8008/8081-8096 为 io_forward_* 快照与请求寄存器赋值；forward 旁路不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md
        §未纳入本轮范围）。
    - metric: line
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 8095
      status: justified
      reason: MissQueue.sv:7825-7840/7953-7968/8008/8081-8096 为 io_forward_* 快照与请求寄存器赋值；forward 旁路不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md
        §未纳入本轮范围）。
    - metric: line
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 8096
      status: justified
      reason: MissQueue.sv:7825-7840/7953-7968/8008/8081-8096 为 io_forward_* 快照与请求寄存器赋值；forward 旁路不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md
        §未纳入本轮范围）。
    - metric: line
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 775
      status: justified
      reason: MissQueue_top.sv:774-777 的 finish_PfBDHPFeSgP 是 DPI-C $finish 仿真终止辅助函数，正常合法激励不调用，不属于功能逻辑。
    - metric: line
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 776
      status: justified
      reason: MissQueue_top.sv:774-777 的 finish_PfBDHPFeSgP 是 DPI-C $finish 仿真终止辅助函数，正常合法激励不调用，不属于功能逻辑。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/MissQueue/Arbiter16_MainPipeReq.sv
      line: 5
      group:
        scope: source-line
      status: justified
      reason: Arbiter16 输入 k 直接连接固定 entry k，io_main_pipe_req_bits_miss_id=io_id 为常量 k（MissEntry.sv:1375；MissQueue.sv 入口例化固定
        4'hk），该位恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/MissQueue/Arbiter16_MainPipeReq.sv
      line: 8
      group:
        scope: source-line
      status: justified
      reason: 合法 query source 取值为 {0,1,2}（ut_project/docs/spec/verification/MissQueue.md S-IF-READY-BASIC 合法激励），且 MissEntry
        io_mem_acquire_bits_source={2'h0,io_id}；该高位恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/MissQueue/Arbiter16_MainPipeReq.sv
      line: 11
      group:
        scope: source-line
      status: justified
      reason: 合法 miss 输入与 Acquire/安装地址均为 64B 块对齐地址（addr[5:0]=0；ut_project/docs/spec/verification/MissQueue.md 合法激励要求 addr 对齐块地址，RTL
        仅使用 req_addr[47:6] 并拼接 6'h0）；该位恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/MissQueue/Arbiter16_MainPipeReq.sv
      line: 16
      group:
        scope: source-line
      status: justified
      reason: L2 hint/prefetch 统计、alloc_order 与 pf_source 不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/MissQueue/Arbiter16_MainPipeReq.sv
      line: 21
      group:
        scope: source-line
      status: justified
      reason: Arbiter16 输入 k 直接连接固定 entry k，io_main_pipe_req_bits_miss_id=io_id 为常量 k（MissEntry.sv:1375；MissQueue.sv 入口例化固定
        4'hk），该位恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/MissQueue/Arbiter16_MainPipeReq.sv
      line: 32
      group:
        scope: source-line
      status: justified
      reason: L2 hint/prefetch 统计、alloc_order 与 pf_source 不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/MissQueue/Arbiter16_MainPipeReq.sv
      line: 37
      group:
        scope: source-line
      status: justified
      reason: Arbiter16 输入 k 直接连接固定 entry k，io_main_pipe_req_bits_miss_id=io_id 为常量 k（MissEntry.sv:1375；MissQueue.sv 入口例化固定
        4'hk），该位恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/MissQueue/Arbiter16_MainPipeReq.sv
      line: 39
      group:
        scope: source-line
      status: optional
      reason: miss_fail_cause_evict_btot 来自 MainPipe 的 BtoT eviction 反馈输入 io_main_pipe_evict_BtoT_way；该跨模块 BtoT 反馈不在本轮 UT 范围（design__functional-points
        §未纳入本轮范围），且 toggle 非通过标准（verification__README.md §3），作为非必验翻转点保留。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/MissQueue/Arbiter16_MainPipeReq.sv
      line: 40
      group:
        scope: source-line
      status: justified
      reason: 合法 query source 取值为 {0,1,2}（ut_project/docs/spec/verification/MissQueue.md S-IF-READY-BASIC 合法激励），且 MissEntry
        io_mem_acquire_bits_source={2'h0,io_id}；该高位恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/MissQueue/Arbiter16_MainPipeReq.sv
      line: 43
      group:
        scope: source-line
      status: justified
      reason: 合法 miss 输入与 Acquire/安装地址均为 64B 块对齐地址（addr[5:0]=0；ut_project/docs/spec/verification/MissQueue.md 合法激励要求 addr 对齐块地址，RTL
        仅使用 req_addr[47:6] 并拼接 6'h0）；该位恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/MissQueue/Arbiter16_MainPipeReq.sv
      line: 48
      group:
        scope: source-line
      status: justified
      reason: L2 hint/prefetch 统计、alloc_order 与 pf_source 不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/MissQueue/Arbiter16_MainPipeReq.sv
      line: 53
      group:
        scope: source-line
      status: justified
      reason: Arbiter16 输入 k 直接连接固定 entry k，io_main_pipe_req_bits_miss_id=io_id 为常量 k（MissEntry.sv:1375；MissQueue.sv 入口例化固定
        4'hk），该位恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/MissQueue/Arbiter16_MainPipeReq.sv
      line: 56
      group:
        scope: source-line
      status: justified
      reason: 合法 query source 取值为 {0,1,2}（ut_project/docs/spec/verification/MissQueue.md S-IF-READY-BASIC 合法激励），且 MissEntry
        io_mem_acquire_bits_source={2'h0,io_id}；该高位恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/MissQueue/Arbiter16_MainPipeReq.sv
      line: 59
      group:
        scope: source-line
      status: justified
      reason: 合法 miss 输入与 Acquire/安装地址均为 64B 块对齐地址（addr[5:0]=0；ut_project/docs/spec/verification/MissQueue.md 合法激励要求 addr 对齐块地址，RTL
        仅使用 req_addr[47:6] 并拼接 6'h0）；该位恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/MissQueue/Arbiter16_MainPipeReq.sv
      line: 69
      group:
        scope: source-line
      status: justified
      reason: Arbiter16 输入 k 直接连接固定 entry k，io_main_pipe_req_bits_miss_id=io_id 为常量 k（MissEntry.sv:1375；MissQueue.sv 入口例化固定
        4'hk），该位恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/MissQueue/Arbiter16_MainPipeReq.sv
      line: 71
      group:
        scope: source-line
      status: optional
      reason: miss_fail_cause_evict_btot 来自 MainPipe 的 BtoT eviction 反馈输入 io_main_pipe_evict_BtoT_way；该跨模块 BtoT 反馈不在本轮 UT 范围（design__functional-points
        §未纳入本轮范围），且 toggle 非通过标准（verification__README.md §3），作为非必验翻转点保留。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/MissQueue/Arbiter16_MainPipeReq.sv
      line: 80
      group:
        scope: source-line
      status: justified
      reason: L2 hint/prefetch 统计、alloc_order 与 pf_source 不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/MissQueue/Arbiter16_MainPipeReq.sv
      line: 85
      group:
        scope: source-line
      status: justified
      reason: Arbiter16 输入 k 直接连接固定 entry k，io_main_pipe_req_bits_miss_id=io_id 为常量 k（MissEntry.sv:1375；MissQueue.sv 入口例化固定
        4'hk），该位恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/MissQueue/Arbiter16_MainPipeReq.sv
      line: 87
      group:
        scope: source-line
      status: optional
      reason: miss_fail_cause_evict_btot 来自 MainPipe 的 BtoT eviction 反馈输入 io_main_pipe_evict_BtoT_way；该跨模块 BtoT 反馈不在本轮 UT 范围（design__functional-points
        §未纳入本轮范围），且 toggle 非通过标准（verification__README.md §3），作为非必验翻转点保留。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/MissQueue/Arbiter16_MainPipeReq.sv
      line: 88
      group:
        scope: source-line
      status: justified
      reason: 合法 query source 取值为 {0,1,2}（ut_project/docs/spec/verification/MissQueue.md S-IF-READY-BASIC 合法激励），且 MissEntry
        io_mem_acquire_bits_source={2'h0,io_id}；该高位恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/MissQueue/Arbiter16_MainPipeReq.sv
      line: 91
      group:
        scope: source-line
      status: justified
      reason: 合法 miss 输入与 Acquire/安装地址均为 64B 块对齐地址（addr[5:0]=0；ut_project/docs/spec/verification/MissQueue.md 合法激励要求 addr 对齐块地址，RTL
        仅使用 req_addr[47:6] 并拼接 6'h0）；该位恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/MissQueue/Arbiter16_MainPipeReq.sv
      line: 101
      group:
        scope: source-line
      status: justified
      reason: Arbiter16 输入 k 直接连接固定 entry k，io_main_pipe_req_bits_miss_id=io_id 为常量 k（MissEntry.sv:1375；MissQueue.sv 入口例化固定
        4'hk），该位恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/MissQueue/Arbiter16_MainPipeReq.sv
      line: 103
      group:
        scope: source-line
      status: optional
      reason: miss_fail_cause_evict_btot 来自 MainPipe 的 BtoT eviction 反馈输入 io_main_pipe_evict_BtoT_way；该跨模块 BtoT 反馈不在本轮 UT 范围（design__functional-points
        §未纳入本轮范围），且 toggle 非通过标准（verification__README.md §3），作为非必验翻转点保留。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/MissQueue/Arbiter16_MainPipeReq.sv
      line: 107
      group:
        scope: source-line
      status: justified
      reason: 合法 miss 输入与 Acquire/安装地址均为 64B 块对齐地址（addr[5:0]=0；ut_project/docs/spec/verification/MissQueue.md 合法激励要求 addr 对齐块地址，RTL
        仅使用 req_addr[47:6] 并拼接 6'h0）；该位恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/MissQueue/Arbiter16_MainPipeReq.sv
      line: 112
      group:
        scope: source-line
      status: justified
      reason: L2 hint/prefetch 统计、alloc_order 与 pf_source 不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/MissQueue/Arbiter16_MainPipeReq.sv
      line: 117
      group:
        scope: source-line
      status: justified
      reason: Arbiter16 输入 k 直接连接固定 entry k，io_main_pipe_req_bits_miss_id=io_id 为常量 k（MissEntry.sv:1375；MissQueue.sv 入口例化固定
        4'hk），该位恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/MissQueue/Arbiter16_MainPipeReq.sv
      line: 128
      group:
        scope: source-line
      status: justified
      reason: L2 hint/prefetch 统计、alloc_order 与 pf_source 不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/MissQueue/Arbiter16_MainPipeReq.sv
      line: 133
      group:
        scope: source-line
      status: justified
      reason: Arbiter16 输入 k 直接连接固定 entry k，io_main_pipe_req_bits_miss_id=io_id 为常量 k（MissEntry.sv:1375；MissQueue.sv 入口例化固定
        4'hk），该位恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/MissQueue/Arbiter16_MainPipeReq.sv
      line: 135
      group:
        scope: source-line
      status: optional
      reason: miss_fail_cause_evict_btot 来自 MainPipe 的 BtoT eviction 反馈输入 io_main_pipe_evict_BtoT_way；该跨模块 BtoT 反馈不在本轮 UT 范围（design__functional-points
        §未纳入本轮范围），且 toggle 非通过标准（verification__README.md §3），作为非必验翻转点保留。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/MissQueue/Arbiter16_MainPipeReq.sv
      line: 139
      group:
        scope: source-line
      status: justified
      reason: 合法 miss 输入与 Acquire/安装地址均为 64B 块对齐地址（addr[5:0]=0；ut_project/docs/spec/verification/MissQueue.md 合法激励要求 addr 对齐块地址，RTL
        仅使用 req_addr[47:6] 并拼接 6'h0）；该位恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/MissQueue/Arbiter16_MainPipeReq.sv
      line: 149
      group:
        scope: source-line
      status: justified
      reason: Arbiter16 输入 k 直接连接固定 entry k，io_main_pipe_req_bits_miss_id=io_id 为常量 k（MissEntry.sv:1375；MissQueue.sv 入口例化固定
        4'hk），该位恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/MissQueue/Arbiter16_MainPipeReq.sv
      line: 152
      group:
        scope: source-line
      status: justified
      reason: 合法 query source 取值为 {0,1,2}（ut_project/docs/spec/verification/MissQueue.md S-IF-READY-BASIC 合法激励），且 MissEntry
        io_mem_acquire_bits_source={2'h0,io_id}；该高位恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/MissQueue/Arbiter16_MainPipeReq.sv
      line: 165
      group:
        scope: source-line
      status: justified
      reason: Arbiter16 输入 k 直接连接固定 entry k，io_main_pipe_req_bits_miss_id=io_id 为常量 k（MissEntry.sv:1375；MissQueue.sv 入口例化固定
        4'hk），该位恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/MissQueue/Arbiter16_MainPipeReq.sv
      line: 167
      group:
        scope: source-line
      status: optional
      reason: miss_fail_cause_evict_btot 来自 MainPipe 的 BtoT eviction 反馈输入 io_main_pipe_evict_BtoT_way；该跨模块 BtoT 反馈不在本轮 UT 范围（design__functional-points
        §未纳入本轮范围），且 toggle 非通过标准（verification__README.md §3），作为非必验翻转点保留。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/MissQueue/Arbiter16_MainPipeReq.sv
      line: 171
      group:
        scope: source-line
      status: justified
      reason: 合法 miss 输入与 Acquire/安装地址均为 64B 块对齐地址（addr[5:0]=0；ut_project/docs/spec/verification/MissQueue.md 合法激励要求 addr 对齐块地址，RTL
        仅使用 req_addr[47:6] 并拼接 6'h0）；该位恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/MissQueue/Arbiter16_MainPipeReq.sv
      line: 176
      group:
        scope: source-line
      status: justified
      reason: L2 hint/prefetch 统计、alloc_order 与 pf_source 不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/MissQueue/Arbiter16_MainPipeReq.sv
      line: 181
      group:
        scope: source-line
      status: justified
      reason: Arbiter16 输入 k 直接连接固定 entry k，io_main_pipe_req_bits_miss_id=io_id 为常量 k（MissEntry.sv:1375；MissQueue.sv 入口例化固定
        4'hk），该位恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/MissQueue/Arbiter16_MainPipeReq.sv
      line: 183
      group:
        scope: source-line
      status: optional
      reason: miss_fail_cause_evict_btot 来自 MainPipe 的 BtoT eviction 反馈输入 io_main_pipe_evict_BtoT_way；该跨模块 BtoT 反馈不在本轮 UT 范围（design__functional-points
        §未纳入本轮范围），且 toggle 非通过标准（verification__README.md §3），作为非必验翻转点保留。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/MissQueue/Arbiter16_MainPipeReq.sv
      line: 187
      group:
        scope: source-line
      status: justified
      reason: 合法 miss 输入与 Acquire/安装地址均为 64B 块对齐地址（addr[5:0]=0；ut_project/docs/spec/verification/MissQueue.md 合法激励要求 addr 对齐块地址，RTL
        仅使用 req_addr[47:6] 并拼接 6'h0）；该位恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/MissQueue/Arbiter16_MainPipeReq.sv
      line: 192
      group:
        scope: source-line
      status: justified
      reason: L2 hint/prefetch 统计、alloc_order 与 pf_source 不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/MissQueue/Arbiter16_MainPipeReq.sv
      line: 197
      group:
        scope: source-line
      status: justified
      reason: Arbiter16 输入 k 直接连接固定 entry k，io_main_pipe_req_bits_miss_id=io_id 为常量 k（MissEntry.sv:1375；MissQueue.sv 入口例化固定
        4'hk），该位恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/MissQueue/Arbiter16_MainPipeReq.sv
      line: 203
      group:
        scope: source-line
      status: justified
      reason: 合法 miss 输入与 Acquire/安装地址均为 64B 块对齐地址（addr[5:0]=0；ut_project/docs/spec/verification/MissQueue.md 合法激励要求 addr 对齐块地址，RTL
        仅使用 req_addr[47:6] 并拼接 6'h0）；该位恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/MissQueue/Arbiter16_MainPipeReq.sv
      line: 208
      group:
        scope: source-line
      status: justified
      reason: L2 hint/prefetch 统计、alloc_order 与 pf_source 不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/MissQueue/Arbiter16_MainPipeReq.sv
      line: 213
      group:
        scope: source-line
      status: justified
      reason: Arbiter16 输入 k 直接连接固定 entry k，io_main_pipe_req_bits_miss_id=io_id 为常量 k（MissEntry.sv:1375；MissQueue.sv 入口例化固定
        4'hk），该位恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/MissQueue/Arbiter16_MainPipeReq.sv
      line: 216
      group:
        scope: source-line
      status: justified
      reason: 合法 query source 取值为 {0,1,2}（ut_project/docs/spec/verification/MissQueue.md S-IF-READY-BASIC 合法激励），且 MissEntry
        io_mem_acquire_bits_source={2'h0,io_id}；该高位恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/MissQueue/Arbiter16_MainPipeReq.sv
      line: 219
      group:
        scope: source-line
      status: justified
      reason: 合法 miss 输入与 Acquire/安装地址均为 64B 块对齐地址（addr[5:0]=0；ut_project/docs/spec/verification/MissQueue.md 合法激励要求 addr 对齐块地址，RTL
        仅使用 req_addr[47:6] 并拼接 6'h0）；该位恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/MissQueue/Arbiter16_MainPipeReq.sv
      line: 229
      group:
        scope: source-line
      status: justified
      reason: Arbiter16 输入 k 直接连接固定 entry k，io_main_pipe_req_bits_miss_id=io_id 为常量 k（MissEntry.sv:1375；MissQueue.sv 入口例化固定
        4'hk），该位恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/MissQueue/Arbiter16_MainPipeReq.sv
      line: 231
      group:
        scope: source-line
      status: optional
      reason: miss_fail_cause_evict_btot 来自 MainPipe 的 BtoT eviction 反馈输入 io_main_pipe_evict_BtoT_way；该跨模块 BtoT 反馈不在本轮 UT 范围（design__functional-points
        §未纳入本轮范围），且 toggle 非通过标准（verification__README.md §3），作为非必验翻转点保留。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/MissQueue/Arbiter16_MainPipeReq.sv
      line: 232
      group:
        scope: source-line
      status: justified
      reason: 合法 query source 取值为 {0,1,2}（ut_project/docs/spec/verification/MissQueue.md S-IF-READY-BASIC 合法激励），且 MissEntry
        io_mem_acquire_bits_source={2'h0,io_id}；该高位恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/MissQueue/Arbiter16_MainPipeReq.sv
      line: 240
      group:
        scope: source-line
      status: justified
      reason: L2 hint/prefetch 统计、alloc_order 与 pf_source 不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/MissQueue/Arbiter16_MainPipeReq.sv
      line: 247
      group:
        scope: source-line
      status: optional
      reason: miss_fail_cause_evict_btot 来自 MainPipe 的 BtoT eviction 反馈输入 io_main_pipe_evict_BtoT_way；该跨模块 BtoT 反馈不在本轮 UT 范围（design__functional-points
        §未纳入本轮范围），且 toggle 非通过标准（verification__README.md §3），作为非必验翻转点保留。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/MissQueue/Arbiter16_MainPipeReq.sv
      line: 248
      group:
        scope: source-line
      status: justified
      reason: 合法 query source 取值为 {0,1,2}（ut_project/docs/spec/verification/MissQueue.md S-IF-READY-BASIC 合法激励），且 MissEntry
        io_mem_acquire_bits_source={2'h0,io_id}；该高位恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/MissQueue/Arbiter16_MainPipeReq.sv
      line: 251
      group:
        scope: source-line
      status: justified
      reason: 合法 miss 输入与 Acquire/安装地址均为 64B 块对齐地址（addr[5:0]=0；ut_project/docs/spec/verification/MissQueue.md 合法激励要求 addr 对齐块地址，RTL
        仅使用 req_addr[47:6] 并拼接 6'h0）；该位恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/MissQueue/Arbiter16_MainPipeReq.sv
      line: 256
      group:
        scope: source-line
      status: justified
      reason: L2 hint/prefetch 统计、alloc_order 与 pf_source 不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/MissQueue/Arbiter16_MainPipeReq.sv
      line: 267
      group:
        scope: source-line
      status: justified
      reason: 合法 miss 输入与 Acquire/安装地址均为 64B 块对齐地址（addr[5:0]=0；ut_project/docs/spec/verification/MissQueue.md 合法激励要求 addr 对齐块地址，RTL
        仅使用 req_addr[47:6] 并拼接 6'h0）；该位恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/MissQueue/CMOUnit.sv
      line: 55
      group:
        scope: source-line
      status: justified
      reason: CMO A 通道 opcode 映射为 12/13/14（MissQueue/design__functional-points-miss-queue.md §MQ-FP-008；RTL CMOUnit.sv:166-167），bit[3:2]
        恒 1。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/MissQueue/CMOUnit.sv
      line: 66
      group:
        scope: source-line
      status: justified
      reason: WFI 旁路不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_wfi）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/MissQueue/CMOUnit.sv
      line: 83
      group:
        scope: source-line
      status: justified
      reason: WFI 旁路不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_wfi）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/MissQueue/MissEntry.sv
      line: 77
      group:
        scope: source-line
      status: justified
      reason: 合法 Acquire opcode 仅为 AcquireBlock(6)/AcquirePerm(7)（MissQueue/design__functional-points-miss-queue.md §MQ-FP-001/003；RTL
        io_mem_acquire_bits_opcode={3'h3,full_overwrite}），opcode[3] 恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/MissQueue/MissEntry.sv
      line: 79
      group:
        scope: source-line
      status: justified
      reason: 合法 query source 取值为 {0,1,2}（ut_project/docs/spec/verification/MissQueue.md S-IF-READY-BASIC 合法激励），且 MissEntry
        io_mem_acquire_bits_source={2'h0,io_id}；该高位恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/MissQueue/MissEntry.sv
      line: 97
      group:
        scope: source-line
      status: justified
      reason: 合法 query source 取值为 {0,1,2}（ut_project/docs/spec/verification/MissQueue.md S-IF-READY-BASIC 合法激励），且 MissEntry
        io_mem_acquire_bits_source={2'h0,io_id}；该高位恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/MissQueue/MissEntry.sv
      line: 99
      group:
        scope: source-line
      status: justified
      reason: 合法 miss 输入与 Acquire/安装地址均为 64B 块对齐地址（addr[5:0]=0；ut_project/docs/spec/verification/MissQueue.md 合法激励要求 addr 对齐块地址，RTL
        仅使用 req_addr[47:6] 并拼接 6'h0）；该位恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/MissQueue/MissEntry.sv
      line: 104
      group:
        scope: source-line
      status: justified
      reason: 合法 miss 输入与 Acquire/安装地址均为 64B 块对齐地址（addr[5:0]=0；ut_project/docs/spec/verification/MissQueue.md 合法激励要求 addr 对齐块地址，RTL
        仅使用 req_addr[47:6] 并拼接 6'h0）；该位恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/MissQueue/MissEntry.sv
      line: 109
      group:
        scope: source-line
      status: justified
      reason: 合法 miss 输入与 Acquire/安装地址均为 64B 块对齐地址（addr[5:0]=0；ut_project/docs/spec/verification/MissQueue.md 合法激励要求 addr 对齐块地址，RTL
        仅使用 req_addr[47:6] 并拼接 6'h0）；该位恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/MissQueue/MissEntry.sv
      line: 114
      group:
        scope: source-line
      status: justified
      reason: 合法 miss 输入与 Acquire/安装地址均为 64B 块对齐地址（addr[5:0]=0；ut_project/docs/spec/verification/MissQueue.md 合法激励要求 addr 对齐块地址，RTL
        仅使用 req_addr[47:6] 并拼接 6'h0）；该位恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/MissQueue/MissEntry.sv
      line: 199
      group:
        scope: source-line
      status: justified
      reason: L2 hint/prefetch 统计、alloc_order 与 pf_source 不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 64
      group:
        scope: source-line
      status: justified
      reason: 合法 query source 取值为 {0,1,2}（ut_project/docs/spec/verification/MissQueue.md S-IF-READY-BASIC 合法激励），且 MissEntry
        io_mem_acquire_bits_source={2'h0,io_id}；该高位恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 67
      group:
        scope: source-line
      status: justified
      reason: 合法 miss 输入与 Acquire/安装地址均为 64B 块对齐地址（addr[5:0]=0；ut_project/docs/spec/verification/MissQueue.md 合法激励要求 addr 对齐块地址，RTL
        仅使用 req_addr[47:6] 并拼接 6'h0）；该位恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 87
      group:
        scope: source-line
      status: justified
      reason: 合法 miss 输入与 Acquire/安装地址均为 64B 块对齐地址（addr[5:0]=0；ut_project/docs/spec/verification/MissQueue.md 合法激励要求 addr 对齐块地址，RTL
        仅使用 req_addr[47:6] 并拼接 6'h0）；该位恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 96
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 101
      group:
        scope: source-line
      status: justified
      reason: 合法 miss 输入与 Acquire/安装地址均为 64B 块对齐地址（addr[5:0]=0；ut_project/docs/spec/verification/MissQueue.md 合法激励要求 addr 对齐块地址，RTL
        仅使用 req_addr[47:6] 并拼接 6'h0）；该位恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 115
      group:
        scope: source-line
      status: justified
      reason: 合法 miss 输入与 Acquire/安装地址均为 64B 块对齐地址（addr[5:0]=0；ut_project/docs/spec/verification/MissQueue.md 合法激励要求 addr 对齐块地址，RTL
        仅使用 req_addr[47:6] 并拼接 6'h0）；该位恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 126
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 127
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 128
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 129
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 130
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 132
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 133
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 134
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 139
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 140
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 141
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 142
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 145
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 146
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 147
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 150
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 151
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 152
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 154
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 155
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 156
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 159
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 160
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 161
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 164
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 165
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 166
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 168
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 169
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 170
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 171
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 173
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 177
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 179
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 183
      group:
        scope: source-line
      status: justified
      reason: MissEntry io_mem_acquire_bits_param={1'h0,_GEN_1[...]}，param[2] 恒 0（RTL 位宽拼接常量）。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 184
      group:
        scope: source-line
      status: justified
      reason: 64B 行协议固定 size=6（MissQueue/design__functional-points-miss-queue.md §MQ-FP-004），size[0] 恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 186
      group:
        scope: source-line
      status: justified
      reason: 合法 miss 输入与 Acquire/安装地址均为 64B 块对齐地址（addr[5:0]=0；ut_project/docs/spec/verification/MissQueue.md 合法激励要求 addr 对齐块地址，RTL
        仅使用 req_addr[47:6] 并拼接 6'h0）；该位恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 189
      group:
        scope: source-line
      status: justified
      reason: user.reqSource 编码仅产生低 3 位有效值（RTL 公式 {2'h0,T,2'h2}/5'h3/{3'h1,...}），bit[4:3] 恒 0（MQ-FP-001）。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 194
      group:
        scope: source-line
      status: justified
      reason: MissEntry io_mem_acquire_bits_param={1'h0,_GEN_1[...]}，param[2] 恒 0（RTL 位宽拼接常量）。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 196
      group:
        scope: source-line
      status: justified
      reason: 合法 query source 取值为 {0,1,2}（ut_project/docs/spec/verification/MissQueue.md S-IF-READY-BASIC 合法激励），且 MissEntry
        io_mem_acquire_bits_source={2'h0,io_id}；该高位恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 206
      group:
        scope: source-line
      status: justified
      reason: 64B 行协议固定 size=6（MissQueue/design__functional-points-miss-queue.md §MQ-FP-004），size[0] 恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 216
      group:
        scope: source-line
      status: justified
      reason: 64B 行协议固定 size=6（MissQueue/design__functional-points-miss-queue.md §MQ-FP-004），size[0] 恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 229
      group:
        scope: source-line
      status: justified
      reason: L2 hint/prefetch 统计、alloc_order 与 pf_source 不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 231
      group:
        scope: source-line
      status: justified
      reason: L2 hint/prefetch 统计、alloc_order 与 pf_source 不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 240
      group:
        scope: source-line
      status: justified
      reason: 合法 miss 输入与 Acquire/安装地址均为 64B 块对齐地址（addr[5:0]=0；ut_project/docs/spec/verification/MissQueue.md 合法激励要求 addr 对齐块地址，RTL
        仅使用 req_addr[47:6] 并拼接 6'h0）；该位恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 262
      group:
        scope: source-line
      status: justified
      reason: refill_info store_mask 由 16 个 entry 的 s2 命中项复制到全部 64 位（RTL MissQueue.sv:13954-13962），规范 MQ-FP-004 规定 store_mask
        全 1；各位无独立数据含义。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 266
      group:
        scope: source-line
      status: justified
      reason: 非 prefetch 请求 io_refill_info_bits_refill_latency 由 req_pf_source[2:1] 门控为 0（MissEntry.sv:1426-1427），prefetch latency
        分支属 out-of-domain（design__functional-points §未纳入本轮范围）。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 290
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 291
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 293
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 294
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 295
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 296
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 297
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 298
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 299
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 300
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 302
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 303
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 304
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 305
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 306
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 307
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 308
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 315
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 317
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 320
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 324
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 328
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 329
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 331
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 332
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 333
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 335
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 336
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 337
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 338
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 339
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 340
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 342
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 344
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 345
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 346
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 347
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 354
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 356
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 358
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 363
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 366
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 367
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 369
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 370
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 371
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 372
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 373
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 374
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 375
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 376
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 378
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 379
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 381
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 382
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 383
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 384
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 402
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 403
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 407
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 409
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 410
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 411
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 412
      group:
        scope: source-line
      status: justified
      reason: L2 hint/prefetch 统计、alloc_order 与 pf_source 不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 414
      group:
        scope: source-line
      status: justified
      reason: L2 hint/prefetch 统计、alloc_order 与 pf_source 不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 415
      group:
        scope: source-line
      status: justified
      reason: L2 hint/prefetch 统计、alloc_order 与 pf_source 不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 417
      group:
        scope: source-line
      status: justified
      reason: WFI 旁路不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_wfi）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 419
      group:
        scope: source-line
      status: optional
      reason: io_perf_* 是诊断性能计数输出，不在 MQ-FP-001..010 功能点与独立判据内；且项目覆盖口径 toggle 不作为通过标准（MissQueue/verification__README.md §3），当前
        toggle 已超 90% 阈值，作为非必验翻转点保留。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 420
      group:
        scope: source-line
      status: optional
      reason: io_perf_* 是诊断性能计数输出，不在 MQ-FP-001..010 功能点与独立判据内；且项目覆盖口径 toggle 不作为通过标准（MissQueue/verification__README.md §3），当前
        toggle 已超 90% 阈值，作为非必验翻转点保留。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 421
      group:
        scope: source-line
      status: optional
      reason: io_perf_* 是诊断性能计数输出，不在 MQ-FP-001..010 功能点与独立判据内；且项目覆盖口径 toggle 不作为通过标准（MissQueue/verification__README.md §3），当前
        toggle 已超 90% 阈值，作为非必验翻转点保留。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 423
      group:
        scope: source-line
      status: optional
      reason: io_perf_* 是诊断性能计数输出，不在 MQ-FP-001..010 功能点与独立判据内；且项目覆盖口径 toggle 不作为通过标准（MissQueue/verification__README.md §3），当前
        toggle 已超 90% 阈值，作为非必验翻转点保留。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 478
      group:
        scope: source-line
      status: justified
      reason: allowed_0=~beatsLeft|state_0、allowed_1_0=~beatsLeft_1|state_1_0；beatsLeft/beatsLeft_1 对合法 opcode 恒 0（见 beatsLeft
        依据），故 allowed 恒 1。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 499
      group:
        scope: source-line
      status: justified
      reason: allowed_0=~beatsLeft|state_0、allowed_1_0=~beatsLeft_1|state_1_0；beatsLeft/beatsLeft_1 对合法 opcode 恒 0（见 beatsLeft
        依据），故 allowed 恒 1。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 2066
      group:
        scope: source-line
      status: justified
      reason: 合法 query source 取值为 {0,1,2}（ut_project/docs/spec/verification/MissQueue.md S-IF-READY-BASIC 合法激励），且 MissEntry
        io_mem_acquire_bits_source={2'h0,io_id}；该高位恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 2069
      group:
        scope: source-line
      status: justified
      reason: 合法 miss 输入与 Acquire/安装地址均为 64B 块对齐地址（addr[5:0]=0；ut_project/docs/spec/verification/MissQueue.md 合法激励要求 addr 对齐块地址，RTL
        仅使用 req_addr[47:6] 并拼接 6'h0）；该位恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 2087
      group:
        scope: source-line
      status: justified
      reason: 合法 query source 取值为 {0,1,2}（ut_project/docs/spec/verification/MissQueue.md S-IF-READY-BASIC 合法激励），且 MissEntry
        io_mem_acquire_bits_source={2'h0,io_id}；该高位恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 2089
      group:
        scope: source-line
      status: justified
      reason: 合法 miss 输入与 Acquire/安装地址均为 64B 块对齐地址（addr[5:0]=0；ut_project/docs/spec/verification/MissQueue.md 合法激励要求 addr 对齐块地址，RTL
        仅使用 req_addr[47:6] 并拼接 6'h0）；该位恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 2100
      point: "\x01f\x02/home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv\x01l\x02\
        2100\x01n\x0220\x01page\x02v_toggle/MissQueue\x01o\x02parallel_pipe_regs_2_req_source[1]\x01h\x02TOP.MissQueue_top.MissQueue"
      status: optional
      reason: 项目覆盖口径明确 toggle 不作为通过标准（MissQueue/verification__README.md §3 运行、覆盖与判定）；当前 toggle 覆盖率 92.50% 已超过 90% 阈值，本点属于非必验翻转缺口，保留真实零计数并继续由定向/随机场景维护。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 2100
      point: "\x01f\x02/home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv\x01l\x02\
        2100\x01n\x0220\x01page\x02v_toggle/MissQueue\x01o\x02parallel_pipe_regs_2_req_source[3]\x01h\x02TOP.MissQueue_top.MissQueue"
      status: justified
      reason: 合法 query source 取值为 {0,1,2}（ut_project/docs/spec/verification/MissQueue.md S-IF-READY-BASIC 合法激励），且 MissEntry
        io_mem_acquire_bits_source={2'h0,io_id}；该高位恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 2102
      group:
        scope: source-line
      status: justified
      reason: 合法 miss 输入与 Acquire/安装地址均为 64B 块对齐地址（addr[5:0]=0；ut_project/docs/spec/verification/MissQueue.md 合法激励要求 addr 对齐块地址，RTL
        仅使用 req_addr[47:6] 并拼接 6'h0）；该位恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 2115
      group:
        scope: source-line
      status: justified
      reason: 合法 miss 输入与 Acquire/安装地址均为 64B 块对齐地址（addr[5:0]=0；ut_project/docs/spec/verification/MissQueue.md 合法激励要求 addr 对齐块地址，RTL
        仅使用 req_addr[47:6] 并拼接 6'h0）；该位恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 2127
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 2168
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 2169
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 2173
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 2174
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 2175
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 2282
      group:
        scope: source-line
      status: justified
      reason: ps_stage_1_1 是 initial_free_0+initial_free_1 的 2 位和零扩展到 5 位（RTL MissQueue.sv:2281-2282），bit[4:2] 恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 2730
      group:
        scope: source-line
      status: justified
      reason: L2 hint/prefetch 统计、alloc_order 与 pf_source 不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3078
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3082
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3299
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3359
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3522
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3526
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3529
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3538
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3547
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3562
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3565
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3568
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3574
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3592
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3599
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3602
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3605
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3608
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3611
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3614
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3620
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3626
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3632
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3635
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3638
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3641
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3644
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3662
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3666
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3669
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3675
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3681
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3684
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3687
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3705
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3708
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3714
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3732
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3734
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3736
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3737
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3738
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3739
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3740
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3741
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3742
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3743
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3745
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3746
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3747
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3748
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3749
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3750
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3751
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3754
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3755
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3756
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3757
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3758
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3760
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3761
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3762
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3763
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3765
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3771
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3775
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3776
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3777
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3778
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3779
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3780
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3781
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3782
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3783
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3784
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3785
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3786
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3787
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3788
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3789
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3790
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3791
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3793
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3794
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3795
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3797
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3803
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3804
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3805
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3806
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3808
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3810
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3814
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3815
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3816
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3817
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3818
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3819
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3820
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3821
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3823
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3824
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3825
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3826
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3827
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3828
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3829
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3830
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3840
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3841
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3842
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3843
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 3845
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 4193
      group:
        scope: source-line
      status: justified
      reason: 合法 miss 输入与 Acquire/安装地址均为 64B 块对齐地址（addr[5:0]=0；ut_project/docs/spec/verification/MissQueue.md 合法激励要求 addr 对齐块地址，RTL
        仅使用 req_addr[47:6] 并拼接 6'h0）；该位恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 4195
      group:
        scope: source-line
      status: justified
      reason: 合法 Acquire opcode 仅为 AcquireBlock(6)/AcquirePerm(7)（MissQueue/design__functional-points-miss-queue.md §MQ-FP-001/003；RTL
        io_mem_acquire_bits_opcode={3'h3,full_overwrite}），opcode[3] 恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 4197
      group:
        scope: source-line
      status: justified
      reason: demuxedPipeAcquires_0_0_bits_user_needHint = ~io_l2_pf_store_only | (source==1)；本轮非 prefetch 合法路径 io_l2_pf_store_only=0，needHint
        恒 1；prefetch store_only 属 out-of-domain。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 4199
      group:
        scope: source-line
      status: justified
      reason: user.reqSource 编码仅产生低 3 位有效值（RTL 公式 {2'h0,T,2'h2}/5'h3/{3'h1,...}），bit[4:3] 恒 0（MQ-FP-001）。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 4300
      group:
        scope: source-line
      status: justified
      reason: 合法 miss 输入与 Acquire/安装地址均为 64B 块对齐地址（addr[5:0]=0；ut_project/docs/spec/verification/MissQueue.md 合法激励要求 addr 对齐块地址，RTL
        仅使用 req_addr[47:6] 并拼接 6'h0）；该位恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 4406
      group:
        scope: source-line
      status: justified
      reason: 合法 miss 输入与 Acquire/安装地址均为 64B 块对齐地址（addr[5:0]=0；ut_project/docs/spec/verification/MissQueue.md 合法激励要求 addr 对齐块地址，RTL
        仅使用 req_addr[47:6] 并拼接 6'h0）；该位恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 4413
      point: "\x01f\x02/home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv\x01l\x02\
        4413\x01n\x0220\x01page\x02v_toggle/MissQueue\x01o\x02demuxedPipeAcquires_2_0_bits_user_reqSource[1]\x01h\x02TOP.MissQueue_top.MissQueue"
      status: optional
      reason: 项目覆盖口径明确 toggle 不作为通过标准（MissQueue/verification__README.md §3 运行、覆盖与判定）；当前 toggle 覆盖率 92.50% 已超过 90% 阈值，本点属于非必验翻转缺口，保留真实零计数并继续由定向/随机场景维护。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 4413
      point: "\x01f\x02/home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv\x01l\x02\
        4413\x01n\x0220\x01page\x02v_toggle/MissQueue\x01o\x02demuxedPipeAcquires_2_0_bits_user_reqSource[2]\x01h\x02TOP.MissQueue_top.MissQueue"
      status: optional
      reason: 项目覆盖口径明确 toggle 不作为通过标准（MissQueue/verification__README.md §3 运行、覆盖与判定）；当前 toggle 覆盖率 92.50% 已超过 90% 阈值，本点属于非必验翻转缺口，保留真实零计数并继续由定向/随机场景维护。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 4413
      point: "\x01f\x02/home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv\x01l\x02\
        4413\x01n\x0220\x01page\x02v_toggle/MissQueue\x01o\x02demuxedPipeAcquires_2_0_bits_user_reqSource[4]\x01h\x02TOP.MissQueue_top.MissQueue"
      status: justified
      reason: user.reqSource 编码仅产生低 3 位有效值（RTL 公式 {2'h0,T,2'h2}/5'h3/{3'h1,...}），bit[4:3] 恒 0（MQ-FP-001）。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 4512
      group:
        scope: source-line
      status: justified
      reason: 合法 miss 输入与 Acquire/安装地址均为 64B 块对齐地址（addr[5:0]=0；ut_project/docs/spec/verification/MissQueue.md 合法激励要求 addr 对齐块地址，RTL
        仅使用 req_addr[47:6] 并拼接 6'h0）；该位恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 4519
      group:
        scope: source-line
      status: justified
      reason: user.reqSource 编码仅产生低 3 位有效值（RTL 公式 {2'h0,T,2'h2}/5'h3/{3'h1,...}），bit[4:3] 恒 0（MQ-FP-001）。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 4570
      group:
        scope: source-line
      status: optional
      reason: 项目覆盖口径明确 toggle 不作为通过标准（MissQueue/verification__README.md §3 运行、覆盖与判定）；当前 toggle 覆盖率 92.50% 已超过 90% 阈值，本点属于非必验翻转缺口，保留真实零计数并继续由定向/随机场景维护。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 4572
      group:
        scope: source-line
      status: optional
      reason: 项目覆盖口径明确 toggle 不作为通过标准（MissQueue/verification__README.md §3 运行、覆盖与判定）；当前 toggle 覆盖率 92.50% 已超过 90% 阈值，本点属于非必验翻转缺口，保留真实零计数并继续由定向/随机场景维护。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 4574
      group:
        scope: source-line
      status: optional
      reason: 项目覆盖口径明确 toggle 不作为通过标准（MissQueue/verification__README.md §3 运行、覆盖与判定）；当前 toggle 覆盖率 92.50% 已超过 90% 阈值，本点属于非必验翻转缺口，保留真实零计数并继续由定向/随机场景维护。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 4576
      group:
        scope: source-line
      status: optional
      reason: 项目覆盖口径明确 toggle 不作为通过标准（MissQueue/verification__README.md §3 运行、覆盖与判定）；当前 toggle 覆盖率 92.50% 已超过 90% 阈值，本点属于非必验翻转缺口，保留真实零计数并继续由定向/随机场景维护。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 4578
      group:
        scope: source-line
      status: optional
      reason: 项目覆盖口径明确 toggle 不作为通过标准（MissQueue/verification__README.md §3 运行、覆盖与判定）；当前 toggle 覆盖率 92.50% 已超过 90% 阈值，本点属于非必验翻转缺口，保留真实零计数并继续由定向/随机场景维护。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 4580
      group:
        scope: source-line
      status: optional
      reason: 项目覆盖口径明确 toggle 不作为通过标准（MissQueue/verification__README.md §3 运行、覆盖与判定）；当前 toggle 覆盖率 92.50% 已超过 90% 阈值，本点属于非必验翻转缺口，保留真实零计数并继续由定向/随机场景维护。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 4582
      group:
        scope: source-line
      status: optional
      reason: 项目覆盖口径明确 toggle 不作为通过标准（MissQueue/verification__README.md §3 运行、覆盖与判定）；当前 toggle 覆盖率 92.50% 已超过 90% 阈值，本点属于非必验翻转缺口，保留真实零计数并继续由定向/随机场景维护。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 4584
      group:
        scope: source-line
      status: optional
      reason: 项目覆盖口径明确 toggle 不作为通过标准（MissQueue/verification__README.md §3 运行、覆盖与判定）；当前 toggle 覆盖率 92.50% 已超过 90% 阈值，本点属于非必验翻转缺口，保留真实零计数并继续由定向/随机场景维护。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 4588
      group:
        scope: source-line
      status: optional
      reason: 项目覆盖口径明确 toggle 不作为通过标准（MissQueue/verification__README.md §3 运行、覆盖与判定）；当前 toggle 覆盖率 92.50% 已超过 90% 阈值，本点属于非必验翻转缺口，保留真实零计数并继续由定向/随机场景维护。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 4596
      group:
        scope: source-line
      status: optional
      reason: 项目覆盖口径明确 toggle 不作为通过标准（MissQueue/verification__README.md §3 运行、覆盖与判定）；当前 toggle 覆盖率 92.50% 已超过 90% 阈值，本点属于非必验翻转缺口，保留真实零计数并继续由定向/随机场景维护。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 4598
      group:
        scope: source-line
      status: optional
      reason: 项目覆盖口径明确 toggle 不作为通过标准（MissQueue/verification__README.md §3 运行、覆盖与判定）；当前 toggle 覆盖率 92.50% 已超过 90% 阈值，本点属于非必验翻转缺口，保留真实零计数并继续由定向/随机场景维护。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 4600
      group:
        scope: source-line
      status: optional
      reason: 项目覆盖口径明确 toggle 不作为通过标准（MissQueue/verification__README.md §3 运行、覆盖与判定）；当前 toggle 覆盖率 92.50% 已超过 90% 阈值，本点属于非必验翻转缺口，保留真实零计数并继续由定向/随机场景维护。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 4602
      group:
        scope: source-line
      status: optional
      reason: 项目覆盖口径明确 toggle 不作为通过标准（MissQueue/verification__README.md §3 运行、覆盖与判定）；当前 toggle 覆盖率 92.50% 已超过 90% 阈值，本点属于非必验翻转缺口，保留真实零计数并继续由定向/随机场景维护。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 4606
      group:
        scope: source-line
      status: optional
      reason: 项目覆盖口径明确 toggle 不作为通过标准（MissQueue/verification__README.md §3 运行、覆盖与判定）；当前 toggle 覆盖率 92.50% 已超过 90% 阈值，本点属于非必验翻转缺口，保留真实零计数并继续由定向/随机场景维护。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 4610
      group:
        scope: source-line
      status: optional
      reason: 项目覆盖口径明确 toggle 不作为通过标准（MissQueue/verification__README.md §3 运行、覆盖与判定）；当前 toggle 覆盖率 92.50% 已超过 90% 阈值，本点属于非必验翻转缺口，保留真实零计数并继续由定向/随机场景维护。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 4741
      group:
        scope: source-line
      status: optional
      reason: 项目覆盖口径明确 toggle 不作为通过标准（MissQueue/verification__README.md §3 运行、覆盖与判定）；当前 toggle 覆盖率 92.50% 已超过 90% 阈值，本点属于非必验翻转缺口，保留真实零计数并继续由定向/随机场景维护。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 4742
      group:
        scope: source-line
      status: optional
      reason: 项目覆盖口径明确 toggle 不作为通过标准（MissQueue/verification__README.md §3 运行、覆盖与判定）；当前 toggle 覆盖率 92.50% 已超过 90% 阈值，本点属于非必验翻转缺口，保留真实零计数并继续由定向/随机场景维护。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 4743
      group:
        scope: source-line
      status: optional
      reason: 项目覆盖口径明确 toggle 不作为通过标准（MissQueue/verification__README.md §3 运行、覆盖与判定）；当前 toggle 覆盖率 92.50% 已超过 90% 阈值，本点属于非必验翻转缺口，保留真实零计数并继续由定向/随机场景维护。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 4745
      group:
        scope: source-line
      status: optional
      reason: 项目覆盖口径明确 toggle 不作为通过标准（MissQueue/verification__README.md §3 运行、覆盖与判定）；当前 toggle 覆盖率 92.50% 已超过 90% 阈值，本点属于非必验翻转缺口，保留真实零计数并继续由定向/随机场景维护。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 4749
      group:
        scope: source-line
      status: optional
      reason: 项目覆盖口径明确 toggle 不作为通过标准（MissQueue/verification__README.md §3 运行、覆盖与判定）；当前 toggle 覆盖率 92.50% 已超过 90% 阈值，本点属于非必验翻转缺口，保留真实零计数并继续由定向/随机场景维护。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 4750
      group:
        scope: source-line
      status: optional
      reason: 项目覆盖口径明确 toggle 不作为通过标准（MissQueue/verification__README.md §3 运行、覆盖与判定）；当前 toggle 覆盖率 92.50% 已超过 90% 阈值，本点属于非必验翻转缺口，保留真实零计数并继续由定向/随机场景维护。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 4762
      group:
        scope: source-line
      status: optional
      reason: 项目覆盖口径明确 toggle 不作为通过标准（MissQueue/verification__README.md §3 运行、覆盖与判定）；当前 toggle 覆盖率 92.50% 已超过 90% 阈值，本点属于非必验翻转缺口，保留真实零计数并继续由定向/随机场景维护。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 4763
      group:
        scope: source-line
      status: optional
      reason: 项目覆盖口径明确 toggle 不作为通过标准（MissQueue/verification__README.md §3 运行、覆盖与判定）；当前 toggle 覆盖率 92.50% 已超过 90% 阈值，本点属于非必验翻转缺口，保留真实零计数并继续由定向/随机场景维护。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 4765
      group:
        scope: source-line
      status: optional
      reason: 项目覆盖口径明确 toggle 不作为通过标准（MissQueue/verification__README.md §3 运行、覆盖与判定）；当前 toggle 覆盖率 92.50% 已超过 90% 阈值，本点属于非必验翻转缺口，保留真实零计数并继续由定向/随机场景维护。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 4766
      group:
        scope: source-line
      status: optional
      reason: 项目覆盖口径明确 toggle 不作为通过标准（MissQueue/verification__README.md §3 运行、覆盖与判定）；当前 toggle 覆盖率 92.50% 已超过 90% 阈值，本点属于非必验翻转缺口，保留真实零计数并继续由定向/随机场景维护。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 4769
      group:
        scope: source-line
      status: optional
      reason: 项目覆盖口径明确 toggle 不作为通过标准（MissQueue/verification__README.md §3 运行、覆盖与判定）；当前 toggle 覆盖率 92.50% 已超过 90% 阈值，本点属于非必验翻转缺口，保留真实零计数并继续由定向/随机场景维护。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 4772
      group:
        scope: source-line
      status: optional
      reason: 项目覆盖口径明确 toggle 不作为通过标准（MissQueue/verification__README.md §3 运行、覆盖与判定）；当前 toggle 覆盖率 92.50% 已超过 90% 阈值，本点属于非必验翻转缺口，保留真实零计数并继续由定向/随机场景维护。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 4779
      group:
        scope: source-line
      status: optional
      reason: 项目覆盖口径明确 toggle 不作为通过标准（MissQueue/verification__README.md §3 运行、覆盖与判定）；当前 toggle 覆盖率 92.50% 已超过 90% 阈值，本点属于非必验翻转缺口，保留真实零计数并继续由定向/随机场景维护。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 4782
      group:
        scope: source-line
      status: optional
      reason: 项目覆盖口径明确 toggle 不作为通过标准（MissQueue/verification__README.md §3 运行、覆盖与判定）；当前 toggle 覆盖率 92.50% 已超过 90% 阈值，本点属于非必验翻转缺口，保留真实零计数并继续由定向/随机场景维护。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 4785
      group:
        scope: source-line
      status: optional
      reason: 项目覆盖口径明确 toggle 不作为通过标准（MissQueue/verification__README.md §3 运行、覆盖与判定）；当前 toggle 覆盖率 92.50% 已超过 90% 阈值，本点属于非必验翻转缺口，保留真实零计数并继续由定向/随机场景维护。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 4787
      group:
        scope: source-line
      status: optional
      reason: 项目覆盖口径明确 toggle 不作为通过标准（MissQueue/verification__README.md §3 运行、覆盖与判定）；当前 toggle 覆盖率 92.50% 已超过 90% 阈值，本点属于非必验翻转缺口，保留真实零计数并继续由定向/随机场景维护。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 4788
      group:
        scope: source-line
      status: optional
      reason: 项目覆盖口径明确 toggle 不作为通过标准（MissQueue/verification__README.md §3 运行、覆盖与判定）；当前 toggle 覆盖率 92.50% 已超过 90% 阈值，本点属于非必验翻转缺口，保留真实零计数并继续由定向/随机场景维护。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 4792
      group:
        scope: source-line
      status: optional
      reason: 项目覆盖口径明确 toggle 不作为通过标准（MissQueue/verification__README.md §3 运行、覆盖与判定）；当前 toggle 覆盖率 92.50% 已超过 90% 阈值，本点属于非必验翻转缺口，保留真实零计数并继续由定向/随机场景维护。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 4793
      group:
        scope: source-line
      status: optional
      reason: 项目覆盖口径明确 toggle 不作为通过标准（MissQueue/verification__README.md §3 运行、覆盖与判定）；当前 toggle 覆盖率 92.50% 已超过 90% 阈值，本点属于非必验翻转缺口，保留真实零计数并继续由定向/随机场景维护。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 4842
      group:
        scope: source-line
      status: justified
      reason: beatsLeft 仅在 opcode[2]==0 时置位，而合法 opcode 6/7/12/13/14 的 bit2 均为 1；beatsLeft_1/_3 更新式从复位 0 起恒不置 1（RTL 8327-8329/8395-8397），该信号恒
        0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 4997
      group:
        scope: source-line
      status: optional
      reason: 项目覆盖口径明确 toggle 不作为通过标准（MissQueue/verification__README.md §3 运行、覆盖与判定）；当前 toggle 覆盖率 92.50% 已超过 90% 阈值，本点属于非必验翻转缺口，保留真实零计数并继续由定向/随机场景维护。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 4999
      group:
        scope: source-line
      status: optional
      reason: 项目覆盖口径明确 toggle 不作为通过标准（MissQueue/verification__README.md §3 运行、覆盖与判定）；当前 toggle 覆盖率 92.50% 已超过 90% 阈值，本点属于非必验翻转缺口，保留真实零计数并继续由定向/随机场景维护。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 5000
      group:
        scope: source-line
      status: optional
      reason: 项目覆盖口径明确 toggle 不作为通过标准（MissQueue/verification__README.md §3 运行、覆盖与判定）；当前 toggle 覆盖率 92.50% 已超过 90% 阈值，本点属于非必验翻转缺口，保留真实零计数并继续由定向/随机场景维护。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 5004
      group:
        scope: source-line
      status: optional
      reason: 项目覆盖口径明确 toggle 不作为通过标准（MissQueue/verification__README.md §3 运行、覆盖与判定）；当前 toggle 覆盖率 92.50% 已超过 90% 阈值，本点属于非必验翻转缺口，保留真实零计数并继续由定向/随机场景维护。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 5005
      group:
        scope: source-line
      status: optional
      reason: 项目覆盖口径明确 toggle 不作为通过标准（MissQueue/verification__README.md §3 运行、覆盖与判定）；当前 toggle 覆盖率 92.50% 已超过 90% 阈值，本点属于非必验翻转缺口，保留真实零计数并继续由定向/随机场景维护。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 5006
      group:
        scope: source-line
      status: optional
      reason: 项目覆盖口径明确 toggle 不作为通过标准（MissQueue/verification__README.md §3 运行、覆盖与判定）；当前 toggle 覆盖率 92.50% 已超过 90% 阈值，本点属于非必验翻转缺口，保留真实零计数并继续由定向/随机场景维护。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 5007
      group:
        scope: source-line
      status: optional
      reason: 项目覆盖口径明确 toggle 不作为通过标准（MissQueue/verification__README.md §3 运行、覆盖与判定）；当前 toggle 覆盖率 92.50% 已超过 90% 阈值，本点属于非必验翻转缺口，保留真实零计数并继续由定向/随机场景维护。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 5008
      group:
        scope: source-line
      status: optional
      reason: 项目覆盖口径明确 toggle 不作为通过标准（MissQueue/verification__README.md §3 运行、覆盖与判定）；当前 toggle 覆盖率 92.50% 已超过 90% 阈值，本点属于非必验翻转缺口，保留真实零计数并继续由定向/随机场景维护。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 5020
      group:
        scope: source-line
      status: optional
      reason: 项目覆盖口径明确 toggle 不作为通过标准（MissQueue/verification__README.md §3 运行、覆盖与判定）；当前 toggle 覆盖率 92.50% 已超过 90% 阈值，本点属于非必验翻转缺口，保留真实零计数并继续由定向/随机场景维护。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 5021
      group:
        scope: source-line
      status: optional
      reason: 项目覆盖口径明确 toggle 不作为通过标准（MissQueue/verification__README.md §3 运行、覆盖与判定）；当前 toggle 覆盖率 92.50% 已超过 90% 阈值，本点属于非必验翻转缺口，保留真实零计数并继续由定向/随机场景维护。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 5023
      group:
        scope: source-line
      status: optional
      reason: 项目覆盖口径明确 toggle 不作为通过标准（MissQueue/verification__README.md §3 运行、覆盖与判定）；当前 toggle 覆盖率 92.50% 已超过 90% 阈值，本点属于非必验翻转缺口，保留真实零计数并继续由定向/随机场景维护。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 5026
      group:
        scope: source-line
      status: optional
      reason: 项目覆盖口径明确 toggle 不作为通过标准（MissQueue/verification__README.md §3 运行、覆盖与判定）；当前 toggle 覆盖率 92.50% 已超过 90% 阈值，本点属于非必验翻转缺口，保留真实零计数并继续由定向/随机场景维护。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 5030
      group:
        scope: source-line
      status: optional
      reason: 项目覆盖口径明确 toggle 不作为通过标准（MissQueue/verification__README.md §3 运行、覆盖与判定）；当前 toggle 覆盖率 92.50% 已超过 90% 阈值，本点属于非必验翻转缺口，保留真实零计数并继续由定向/随机场景维护。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 5031
      group:
        scope: source-line
      status: optional
      reason: 项目覆盖口径明确 toggle 不作为通过标准（MissQueue/verification__README.md §3 运行、覆盖与判定）；当前 toggle 覆盖率 92.50% 已超过 90% 阈值，本点属于非必验翻转缺口，保留真实零计数并继续由定向/随机场景维护。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 5042
      group:
        scope: source-line
      status: optional
      reason: 项目覆盖口径明确 toggle 不作为通过标准（MissQueue/verification__README.md §3 运行、覆盖与判定）；当前 toggle 覆盖率 92.50% 已超过 90% 阈值，本点属于非必验翻转缺口，保留真实零计数并继续由定向/随机场景维护。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 5043
      group:
        scope: source-line
      status: optional
      reason: 项目覆盖口径明确 toggle 不作为通过标准（MissQueue/verification__README.md §3 运行、覆盖与判定）；当前 toggle 覆盖率 92.50% 已超过 90% 阈值，本点属于非必验翻转缺口，保留真实零计数并继续由定向/随机场景维护。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 5044
      group:
        scope: source-line
      status: optional
      reason: 项目覆盖口径明确 toggle 不作为通过标准（MissQueue/verification__README.md §3 运行、覆盖与判定）；当前 toggle 覆盖率 92.50% 已超过 90% 阈值，本点属于非必验翻转缺口，保留真实零计数并继续由定向/随机场景维护。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 5046
      group:
        scope: source-line
      status: optional
      reason: 项目覆盖口径明确 toggle 不作为通过标准（MissQueue/verification__README.md §3 运行、覆盖与判定）；当前 toggle 覆盖率 92.50% 已超过 90% 阈值，本点属于非必验翻转缺口，保留真实零计数并继续由定向/随机场景维护。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 5047
      group:
        scope: source-line
      status: optional
      reason: 项目覆盖口径明确 toggle 不作为通过标准（MissQueue/verification__README.md §3 运行、覆盖与判定）；当前 toggle 覆盖率 92.50% 已超过 90% 阈值，本点属于非必验翻转缺口，保留真实零计数并继续由定向/随机场景维护。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 5048
      group:
        scope: source-line
      status: optional
      reason: 项目覆盖口径明确 toggle 不作为通过标准（MissQueue/verification__README.md §3 运行、覆盖与判定）；当前 toggle 覆盖率 92.50% 已超过 90% 阈值，本点属于非必验翻转缺口，保留真实零计数并继续由定向/随机场景维护。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 5050
      group:
        scope: source-line
      status: optional
      reason: 项目覆盖口径明确 toggle 不作为通过标准（MissQueue/verification__README.md §3 运行、覆盖与判定）；当前 toggle 覆盖率 92.50% 已超过 90% 阈值，本点属于非必验翻转缺口，保留真实零计数并继续由定向/随机场景维护。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 5052
      group:
        scope: source-line
      status: optional
      reason: 项目覆盖口径明确 toggle 不作为通过标准（MissQueue/verification__README.md §3 运行、覆盖与判定）；当前 toggle 覆盖率 92.50% 已超过 90% 阈值，本点属于非必验翻转缺口，保留真实零计数并继续由定向/随机场景维护。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 5461
      group:
        scope: source-line
      status: justified
      reason: BtoT 占用集合与 occupy_fail 反馈不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围；verification/MissQueue.md
        将 BtoT occupy_fail 列为 out-of-domain）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 5686
      group:
        scope: source-line
      status: justified
      reason: BtoT 占用集合与 occupy_fail 反馈不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围；verification/MissQueue.md
        将 BtoT occupy_fail 列为 out-of-domain）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 6476
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 6493
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 7026
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 7043
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 7576
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 7593
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 7612
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 7616
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 7623
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 7624
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 7626
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 7631
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 7644
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 7649
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 7662
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue.sv
      line: 7667
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 21
      group:
        scope: source-line
      status: justified
      reason: 合法 query source 取值为 {0,1,2}（ut_project/docs/spec/verification/MissQueue.md S-IF-READY-BASIC 合法激励），且 MissEntry
        io_mem_acquire_bits_source={2'h0,io_id}；该高位恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 24
      group:
        scope: source-line
      status: justified
      reason: 合法 miss 输入与 Acquire/安装地址均为 64B 块对齐地址（addr[5:0]=0；ut_project/docs/spec/verification/MissQueue.md 合法激励要求 addr 对齐块地址，RTL
        仅使用 req_addr[47:6] 并拼接 6'h0）；该位恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 44
      group:
        scope: source-line
      status: justified
      reason: 合法 miss 输入与 Acquire/安装地址均为 64B 块对齐地址（addr[5:0]=0；ut_project/docs/spec/verification/MissQueue.md 合法激励要求 addr 对齐块地址，RTL
        仅使用 req_addr[47:6] 并拼接 6'h0）；该位恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 53
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 58
      group:
        scope: source-line
      status: justified
      reason: 合法 miss 输入与 Acquire/安装地址均为 64B 块对齐地址（addr[5:0]=0；ut_project/docs/spec/verification/MissQueue.md 合法激励要求 addr 对齐块地址，RTL
        仅使用 req_addr[47:6] 并拼接 6'h0）；该位恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 72
      group:
        scope: source-line
      status: justified
      reason: 合法 miss 输入与 Acquire/安装地址均为 64B 块对齐地址（addr[5:0]=0；ut_project/docs/spec/verification/MissQueue.md 合法激励要求 addr 对齐块地址，RTL
        仅使用 req_addr[47:6] 并拼接 6'h0）；该位恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 83
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 84
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 85
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 86
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 87
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 89
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 90
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 91
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 96
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 97
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 98
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 99
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 102
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 103
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 104
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 107
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 108
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 109
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 111
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 112
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 113
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 116
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 117
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 118
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 121
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 122
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 123
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 125
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 126
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 127
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 128
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 130
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 134
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 136
      group:
        scope: source-line
      status: justified
      reason: speculative miss 预留/提交与 fabric 归属不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_spec_query_*/io_spec_fabric_*）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 140
      group:
        scope: source-line
      status: justified
      reason: MissEntry io_mem_acquire_bits_param={1'h0,_GEN_1[...]}，param[2] 恒 0（RTL 位宽拼接常量）。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 141
      group:
        scope: source-line
      status: justified
      reason: 64B 行协议固定 size=6（MissQueue/design__functional-points-miss-queue.md §MQ-FP-004），size[0] 恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 143
      group:
        scope: source-line
      status: justified
      reason: 合法 miss 输入与 Acquire/安装地址均为 64B 块对齐地址（addr[5:0]=0；ut_project/docs/spec/verification/MissQueue.md 合法激励要求 addr 对齐块地址，RTL
        仅使用 req_addr[47:6] 并拼接 6'h0）；该位恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 146
      group:
        scope: source-line
      status: justified
      reason: user.reqSource 编码仅产生低 3 位有效值（RTL 公式 {2'h0,T,2'h2}/5'h3/{3'h1,...}），bit[4:3] 恒 0（MQ-FP-001）。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 151
      group:
        scope: source-line
      status: justified
      reason: MissEntry io_mem_acquire_bits_param={1'h0,_GEN_1[...]}，param[2] 恒 0（RTL 位宽拼接常量）。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 153
      group:
        scope: source-line
      status: justified
      reason: 合法 query source 取值为 {0,1,2}（ut_project/docs/spec/verification/MissQueue.md S-IF-READY-BASIC 合法激励），且 MissEntry
        io_mem_acquire_bits_source={2'h0,io_id}；该高位恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 163
      group:
        scope: source-line
      status: justified
      reason: 64B 行协议固定 size=6（MissQueue/design__functional-points-miss-queue.md §MQ-FP-004），size[0] 恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 173
      group:
        scope: source-line
      status: justified
      reason: 64B 行协议固定 size=6（MissQueue/design__functional-points-miss-queue.md §MQ-FP-004），size[0] 恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 186
      group:
        scope: source-line
      status: justified
      reason: L2 hint/prefetch 统计、alloc_order 与 pf_source 不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 188
      group:
        scope: source-line
      status: justified
      reason: L2 hint/prefetch 统计、alloc_order 与 pf_source 不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 197
      group:
        scope: source-line
      status: justified
      reason: 合法 miss 输入与 Acquire/安装地址均为 64B 块对齐地址（addr[5:0]=0；ut_project/docs/spec/verification/MissQueue.md 合法激励要求 addr 对齐块地址，RTL
        仅使用 req_addr[47:6] 并拼接 6'h0）；该位恒 0。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 219
      group:
        scope: source-line
      status: justified
      reason: refill_info store_mask 由 16 个 entry 的 s2 命中项复制到全部 64 位（RTL MissQueue.sv:13954-13962），规范 MQ-FP-004 规定 store_mask
        全 1；各位无独立数据含义。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 223
      group:
        scope: source-line
      status: justified
      reason: 非 prefetch 请求 io_refill_info_bits_refill_latency 由 req_pf_source[2:1] 门控为 0（MissEntry.sv:1426-1427），prefetch latency
        分支属 out-of-domain（design__functional-points §未纳入本轮范围）。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 247
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 248
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 250
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 251
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 252
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 253
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 254
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 255
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 256
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 257
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 259
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 260
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 261
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 262
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 263
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 264
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 265
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 272
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 274
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 277
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 281
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 285
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 286
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 288
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 289
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 290
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 292
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 293
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 294
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 295
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 296
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 297
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 299
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 301
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 302
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 303
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 304
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 311
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 313
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 315
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 320
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 323
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 324
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 326
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 327
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 328
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 329
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 330
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 331
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 332
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 333
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 335
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 336
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 338
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 339
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 340
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 341
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 359
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 360
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 364
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 366
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 367
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 368
      group:
        scope: source-line
      status: justified
      reason: forward 旁路与流水/快照不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_forward_* 由 DCache 顶层用例承接）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 369
      group:
        scope: source-line
      status: justified
      reason: L2 hint/prefetch 统计、alloc_order 与 pf_source 不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 371
      group:
        scope: source-line
      status: justified
      reason: L2 hint/prefetch 统计、alloc_order 与 pf_source 不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 372
      group:
        scope: source-line
      status: justified
      reason: L2 hint/prefetch 统计、alloc_order 与 pf_source 不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 374
      group:
        scope: source-line
      status: justified
      reason: WFI 旁路不在本轮 UT 范围（MissQueue/design__functional-points-miss-queue.md §未纳入本轮范围：io_wfi）；保留真实零计数。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 376
      group:
        scope: source-line
      status: optional
      reason: io_perf_* 是诊断性能计数输出，不在 MQ-FP-001..010 功能点与独立判据内；且项目覆盖口径 toggle 不作为通过标准（MissQueue/verification__README.md §3），当前
        toggle 已超 90% 阈值，作为非必验翻转点保留。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 377
      group:
        scope: source-line
      status: optional
      reason: io_perf_* 是诊断性能计数输出，不在 MQ-FP-001..010 功能点与独立判据内；且项目覆盖口径 toggle 不作为通过标准（MissQueue/verification__README.md §3），当前
        toggle 已超 90% 阈值，作为非必验翻转点保留。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 378
      group:
        scope: source-line
      status: optional
      reason: io_perf_* 是诊断性能计数输出，不在 MQ-FP-001..010 功能点与独立判据内；且项目覆盖口径 toggle 不作为通过标准（MissQueue/verification__README.md §3），当前
        toggle 已超 90% 阈值，作为非必验翻转点保留。
    - metric: toggle
      build: 217038007c2926bfe25b425b22d2e8dfd9c12228aac764699406954896258e76
      source: /home/piyan/XS/workspace/output/task-000008/workspace/ut_project/dut/MissQueue/MissQueue_top.sv
      line: 380
      group:
        scope: source-line
      status: optional
      reason: io_perf_* 是诊断性能计数输出，不在 MQ-FP-001..010 功能点与独立判据内；且项目覆盖口径 toggle 不作为通过标准（MissQueue/verification__README.md §3），当前
        toggle 已超 90% 阈值，作为非必验翻转点保留。
  review:
    run: results/20261225T141903Z-63ce7a9c
    source: ut_project/docs/spec/verification/MissQueue.md
    observation: 综合复核基于当前签名全量 results/20261225T141903Z-63ce7a9c（full_selection=true，seed=17，80 PASS/0 FAIL/11 UNCERTAIN）。UTProject(audit,
      phase=groups/checkpoints/refine) 均通过，仅证明结构关联；document_mode=derive 且 documents={}，无独立输入文档，按工作流跳过逐物理行 line_map，全部 requirements
      仍为 inferred/open。功能覆盖按当前全量重查：15/15 个 covergroup 均 goal_met，overall coverage 100%，covered=true。原生覆盖审阅对应当前 run 且 review.state=complete、gaps=[]；raw
      line 1273/1326=96.00%（effective 100%，阈值 99）、branch 145/156=92.95%（effective 100%，阈值 99）、toggle 21632/23386=92.50%（effective
      99.58%，阈值 90，92 个 optional）。静态审查 14 个候选中 1 ruled-out、2 out-of-domain、11 unconfirmed、0 rtl；所引 nodeid 在当前全量仍存在且 PASS，无 FAIL
      节点故无 docs/bugs/open 报告。复核条目：refine_tests、random、line_coverage 均对应当前签名全量；refine_tests 断言/完成义务结论在新增 3 个覆盖扫描测试后仍适用，random
      的 7 个节点在当前全量 PASS 且 declared_native_seed=17。11 个 @pytest.mark.uncertain 为 deferred/open 观察，不计 PASS；OBS-RESP0/OBS-MERGED、MQ-RELEASE/MQ-RESET/MQ-PROBE-REPLACE/MQ-STORE-BLOCK/MQ-FULL
      等 open 合同、prefetch/L2 hint/WFI/forward/BtoT occupy_fail/OOS 出域范围保持未证明，不构成硬件 PASS。
    next_action: 保留当前签名全量及上述残余与 out-of-domain 边界；如获得独立输入文档或合同、扩展 forward/prefetch/BtoT 域或修改 RTL/模型/用例，按变更影响重新复核并发布新全量，不得将本复核表述为硬件验收通过。
```
