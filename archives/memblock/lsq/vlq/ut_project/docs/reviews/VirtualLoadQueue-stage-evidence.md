
# VirtualLoadQueue 分阶段复核证据

## 功能点补充测试复核（refine_tests）

本节记录阶段 15 对当前完整运行与功能覆盖的复核。来源、判据和场景定义见
ut_project/docs/spec/design/VirtualLoadQueue.md 与
ut_project/docs/spec/verification/VirtualLoadQueue.md；实际运行由
RunToffee 在当前源码上重新签发，未复用旧运行的回执。

```yaml
kind: stage_evidence
dut: VirtualLoadQueue
reviews:
  refine_tests:
    run: results/20261225T171749Z-52f7a414
    source: ut_project/docs/spec/verification/VirtualLoadQueue.md#4
    observation: 已按设计规格 requirements/behavior_groups/checkpoints 与验证规格 active 场景逐项反查当前测试节点：59 个已收集节点全部 PASS（0 FAIL/UNCERTAIN/skipped，seed=17，full_selection=true），包含
      40 个场景模板节点、5 个随机场景节点、3 个基础 API 节点及 11 个环境/绑定/自检节点；48 个 active 场景标签全部覆盖且无多余标签。每个场景由独立绝对序号/完成状态/前缀/ROB 年龄/恢复队列账本驱动，在 clock
      上升沿比较 ld_wb_ptr、lq_deq_valid/bits、lq_redirect_valid/flag/value、lq_recover_stall，valid=0 的 payload 不参与比较，并以逐 UID obligation、取消与
      finish 结算完成义务；未导出端口（canAccept/sqCanAccept/needAlloc/resp/lqFull/ldin.ready/lqEmpty）未绑定、未计为已测。发现并修正功能覆盖采样路径缺陷：checker.observe
      原先返回空分类导致 11 个组仅按原始字段命中，现由独立合同账本 observer（ut_project/env/coverage_observer.py）从同一上升沿快照产生分类并在比较后采样；修正 numLsElem=5/16 的 bin
      映射错误（ut_project/coverage.py 的 _NUM_LS_ELEM_BIN 原将 5 映射到 sixteen、16 映射到无效值），补充 wrap_backward_observed 采样以记录恢复重绕跨物理 0 反向回绕，并新增
      test_template_s_reset_inflight_only 以覆盖纯在途（无准备批次/恢复）复位上下文。当前签名全量 functional-coverage.json 显示 12 个正式组全部 goal_met=true 且 collection_complete=true，coverage=100%（无未命中
      bin、无非法命中），未删除/降低 bin、goal、交叉或排除范围。
    next_action: 保留本阶段证据；功能覆盖已达标但硬件验收仍未成立：设计/验证规格仍为 inferred（document_mode=derive，无 owner 批准独立输入），VLQ-EMPTY（io_lqEmpty 未导出）保持
      open/deferred，N/N+1 释放拍数、N..N+3 恢复拍数、相邻 redirect 间隔、重叠优先级与复位清空窗口仍需 owner 确认或波形对齐；这些残余不在本阶段升级为 PASS。
  review:
    run: results/20261225T171749Z-52f7a414
    source: ut_project/docs/spec/design/VirtualLoadQueue.md#3.1; ut_project/docs/spec/verification/VirtualLoadQueue.md#2.3; ut_project/docs/reviews/VirtualLoadQueue-static-review.md#动态复核记录（16-static_bug_validation）
    observation: 以当前签名全量 results/20261225T171749Z-52f7a414（full_selection=true，seed=17，manifest 59/59 PASS：48 个非自检功能候选 + 11 个环境/绑定/自检节点，0
      FAIL/UNCERTAIN/skip，coverage_complete=true，build 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02；当前源码/测试/规格
      SHA-256 与 receipt.source_after 一致）完成综合对账：UTProject audit 的 groups、checkpoints、refine、comprehensive、coverage_groups、coverage_points、coverage_checks、static_validation、line_map、tests、triage
      均 ok；document_mode=derive、documents={}，无输入文档故无 line_map 需维护。需求↔场景↔运行对账：设计规格 13 条 requirements/13 个 behavior_groups/13 个
      checkpoints 与验证规格 52 个场景（48 active、3 out-of-domain、1 deferred S-EMPTY-PORT）逐条有对应；当前运行 cases.json 中 48 个 active 场景标签全部出现在
      PASS 的非自检节点，无遗漏或多余标签；48 个 active 场景全部真实执行、独立账本逐拍比较 8 个输出字段并在 finish 结清逐 UID 完成/取消义务。静态候选对账：4 个候选与 VirtualLoadQueue-static-review.md
      动态复核一致（S-PORT-LQEMPTY unconfirmed、S-RESET-PIPE 在 inferred 合法复位域 ruled-out、S-WB-UNALLOC 与 S-RDATA-UNSIGN out-of-domain），无
      rtl 确认、无真实失败节点。功能覆盖：当前全量 functional-coverage.json 12 个正式组全部 goal_met=true、collection_complete=true、coverage=100.0/covered=true，无未命中
      bin 或 false 组。原生覆盖：line_coverage 审阅仍对应当前全量（run 一致），CoverageInfo/audit line_coverage 给出 line 7730/7732=99.974%（阈值 99，justified
      2、optional 0）、branch 257/258=99.612%（阈值 99，justified 1、optional 0）、toggle 3063/3288=93.157%（阈值 90，justified 8、optional 217），unreviewed_total=0、review_state=complete。随机：5
      个 @pytest.mark.random 节点均为当前全量 PASS 且 declared_native_seed=17（45 个 tested 策略，7 个 not-applicable 均有理由），audit random ok。残余披露：13
      条 requirement 仍为 inferred（derive、无 owner 批准独立输入规格）；VLQ-EMPTY（实际 top 无 io_lqEmpty）保持 open/deferred；N/N+1 释放拍数、N..N+3 恢复拍数、相邻
      redirect 间隔、重叠优先级与复位清空窗口仍为 inferred gap 待 owner 确认或波形对齐；未导出接口与父级集成标为 out-of-domain；全量无真实失败 nodeid、cases.json 未录制波形。以上残余与自动汇总的
      INCOMPLETE/未确认结论一致，不因登记残余或审计通过升级为硬件验收 PASS。
    next_action: 保留当前签名全量 results/20261225T171749Z-52f7a414 及本综合复核；RTL/参数/规格/测试输入变化时按既有配方重建并重跑受影响用例，再复核本条目。请用户/设计 owner 提供 owner
      批准的独立设计规格（将 13 条 inferred requirement 转为 confirmed）、确认 lqEmpty 合同与导出裁剪、并确认或提供波形对齐释放/恢复拍数、相邻 redirect 间隔、重叠优先级与复位清空窗口；关闭前维持
      open/inferred 与 INCOMPLETE 披露，不宣称硬件验收通过。
  random:
    source: ut_project/docs/spec/verification/VirtualLoadQueue.md#2.4
    observation: 按验证规格 52 个已声明场景逐项判断随机是否增加输入/历史/组合空间：45 个 active 场景适用约束随机，由 5 个真实 DUT @pytest.mark.random 节点覆盖（mixed 16 场景、capacity/wrap/reuse
      7、redirect/recover/race 17、tail-clamp 2、reset 3）。各节点用 conftest 记录的 toffee_ut_seed 构造 Python RNG，并核对 native fixture 以 +verilator+seed
      传入同一请求 seed；所有合法随机历史由独立 VLQLedgerModel/VLQScenario 逐拍比较 8 个输出字段（valid=0 payload 不比较）并按 UID 结清完成/取消义务，随机不替代定向 expected。定向
      seed=17 运行 results/20261225T171732Z-4a5e1a7c 5/5 PASS；当前完整 seed=17 运行 results/20261225T171749Z-52f7a414 full_selection=true
      59/59 PASS（含 5 个随机节点与既有 54 节点，0 FAIL/UNCERTAIN/skip）。3 个 active 场景为简单唯一/结构合同，7 个 out-of-domain/deferred 场景无合法随机对象，均给具体理由；随机未发现真实
      FAIL，未放宽或替代任何定向判据，也未关闭 inferred 时序/恢复拍数/重叠优先级/复位窗口等残余。
    next_action: 保留本阶段随机证据与当前签名全量 results/20261225T171749Z-52f7a414；后续阶段继续引用同一原件，不因随机命中升级 inferred 合同或关闭 S-EMPTY-PORT/时序拍数残余
    strategies:
    - scenario: S-ALLOC-SINGLE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_mixed_dispatch_complete_release
    - scenario: S-ALLOC-MULTI
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_mixed_dispatch_complete_release
    - scenario: S-ALLOC-ZERO-SPARSE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_mixed_dispatch_complete_release
    - scenario: S-ALLOC-ALL8
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_mixed_dispatch_complete_release
    - scenario: S-COMPLETE-NORMAL
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_mixed_dispatch_complete_release
    - scenario: S-COMPLETE-NEEDREP
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_mixed_dispatch_complete_release
    - scenario: S-COMPLETE-NOADDR
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_mixed_dispatch_complete_release
    - scenario: S-COMPLETE-BOTH
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_mixed_dispatch_complete_release
    - scenario: S-ORDER-OOO
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_mixed_dispatch_complete_release
    - scenario: S-ORDER-PARTIAL
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_mixed_dispatch_complete_release
    - scenario: S-ORDER-MAX8
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_mixed_dispatch_complete_release
    - scenario: S-TIMING-PHASE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_mixed_dispatch_complete_release
    - scenario: S-TIMING-SAMECYCLE-WB
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_mixed_dispatch_complete_release
    - scenario: S-TIMING-CONT-BATCH
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_mixed_dispatch_complete_release
    - scenario: S-IDLE-OCCUPIED
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_mixed_dispatch_complete_release
    - scenario: S-IDLE-TOXIC
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_mixed_dispatch_complete_release
    - scenario: S-CAP-EXACT120
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_capacity_wrap_and_reuse
    - scenario: S-CAP-REMAIN1
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_capacity_wrap_and_reuse
    - scenario: S-CAP-REMAIN2
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_capacity_wrap_and_reuse
    - scenario: S-CAP-CROSSTAIL
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_capacity_wrap_and_reuse
    - scenario: S-REUSE-WRAP
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_capacity_wrap_and_reuse
    - scenario: S-REUSE-MULTILAP
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_capacity_wrap_and_reuse
    - scenario: S-REUSE-OLD-SLOT
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_capacity_wrap_and_reuse
    - scenario: S-ORDER-REDIRECT-EXCL
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_redirect_flush_and_recovery
    - scenario: S-REDIRECT-FLUSHAFTER
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_redirect_flush_and_recovery
    - scenario: S-REDIRECT-FLUSHITSELF
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_redirect_flush_and_recovery
    - scenario: S-REDIRECT-FORMERLATTER
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_redirect_flush_and_recovery
    - scenario: S-REDIRECT-ROBWRAP
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_redirect_flush_and_recovery
    - scenario: S-REDIRECT-ZERO
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_redirect_flush_and_recovery
    - scenario: S-REDIRECT-ALL
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_redirect_flush_and_recovery
    - scenario: S-REDIRECT-SAMEDISPATCH
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_redirect_flush_and_recovery
    - scenario: S-RECOVER-SINGLE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_redirect_flush_and_recovery
    - scenario: S-RECOVER-ADJACENT
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_redirect_flush_and_recovery
    - scenario: S-RECOVER-CONT
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_redirect_flush_and_recovery
    - scenario: S-RECOVER-OLDRELEASE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_redirect_flush_and_recovery
    - scenario: S-RACE-WB-REDIRECT
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_redirect_flush_and_recovery
    - scenario: S-RACE-DISPATCH-REDIRECT
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_redirect_flush_and_recovery
    - scenario: S-RACE-REUSE-AFTER-RECOVER
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_redirect_flush_and_recovery
    - scenario: S-IDLE-PIPELINE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_redirect_flush_and_recovery
    - scenario: S-CAP-REDIRECT-FULL
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_redirect_flush_and_recovery
    - scenario: S-RECOVER-TAIL-CLAMP
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_recovery_tail_clamp
    - scenario: S-RACE-RELEASE-RECOVER
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_recovery_tail_clamp
    - scenario: S-RESET-INFLIGHT
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_reset_contexts
    - scenario: S-RESET-RECOVER
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_reset_contexts
    - scenario: S-RESET-NOSYNCPIPE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_reset_contexts
    - scenario: S-IFACE-BIND
      status: not-applicable
      reason: 接口方向/位宽与 valid-only 比较是结构合同，定向端口绑定与毒化测试已逐项检查；随机只改变无效 payload 数值，不增加可观察结果域（毒化数值随机已在 S-IDLE-TOXIC 覆盖）
    - scenario: S-RESET-EMPTY
      status: not-applicable
      reason: 空池复位只有唯一合法前态与结果域（复位释放后基线并重新从 0 号释放），定向 S-RESET-EMPTY 节点已穷举，随机不增加输入或历史空间
    - scenario: S-IDLE-EMPTY
      status: not-applicable
      reason: 空池空闲只有唯一稳定基线结果域，定向 S-IDLE-EMPTY 节点已逐拍检查，随机不增加状态或历史空间
    - scenario: S-IFACE-NOTEXPORTED
      status: not-applicable
      reason: out-of-domain：canAccept/sqCanAccept/needAlloc/resp/lqFull/ldin.ready 未从 top 导出，无合法驱动或观察对象，由父级/上游承接
    - scenario: S-COMPLETE-IDENTITY-OOD
      status: not-applicable
      reason: out-of-domain：WB 的 ROB/LQ-flag 身份与异常/地址/向量字段已从 top 删除，本层无合法输入对象，由上游父级保证合法 WB 域
    - scenario: S-CAP-ADMISSION-OOD
      status: not-applicable
      reason: out-of-domain：容量准入/full 拒绝端口未导出，非法容量输入不在本层合法域，由 LoadQueue/LsqEnqCtrl 父级与上游承接
    - scenario: S-EMPTY-PORT
      status: not-applicable
      reason: deferred/gap：实际 top 无 io_lqEmpty 端口，无可观察路径，未运行或不可观察范围不能随机化，待 owner 确认合同过期或提供含端口 top
  line_coverage:
    run: results/20261225T171749Z-52f7a414
    source: ut_project/docs/spec/verification/VirtualLoadQueue.md#2.2
    observation: 以当前签名全量 results/20261225T171749Z-52f7a414（full_selection=true，seed=17，59/59 PASS，build 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02）复核原生覆盖：line
      7730/7732=99.974%、branch 257/258=99.612%、toggle 3063/3288=93.157%，三项均达到配置阈值(line99/branch99/toggle90)。已逐项处置全部228个零点：line
      2点 justified（top生成wrapper DPI finish壳187-188行）；branch 1点 justified（生成initial块if(reset) else初始化分支22906行）；toggle 8点 justified（模120指针/commit计数算术恒0高位），其余217点
      optional（非必验子位/子lane/内部谓词枚举，依据见各点reason）。
    next_action: 保留当前签名全量与逐点处置；RTL/参数/构建或测试输入变化时重新执行并复核受影响零点。残余 optional 为配置阈值内非必验项；如需进一步收敛 toggle，可另批新增稀疏 lane 与 ROB 值扫描定向用例。硬件验收仍受
      inferred 规格与 VLQ-EMPTY 残余限制，不由本覆盖审阅升级为 PASS。
    uncovered:
    - metric: branch
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 22906
      group:
        scope: source-line
      status: justified
      reason: VirtualLoadQueue.sv:22906 为生成 initial 初始化块内 `if (reset)` 的 else 分支；initial 仅时刻0执行且 testbench 初始 reset=1，else 不执行；属寄存器初始化脚手架而非
        DUT 功能分支，正常复位功能路径已由 S-RESET-* 覆盖，结构性不适用。
    - metric: line
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue_top.sv
      line: 187
      status: justified
      reason: VirtualLoadQueue_top.sv 为生成 wrapper；187-188 行仅是 export DPI-C function finish_87y2uJNWv1 的 $finish 调用外壳，测试与运行收据未调用该宿主回调，仿真由框架结束；非
        DUT RTL 功能行为，结构性不适用，正常功能行覆盖已采集。
    - metric: line
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue_top.sv
      line: 188
      status: justified
      reason: VirtualLoadQueue_top.sv 为生成 wrapper；187-188 行仅是 export DPI-C function finish_87y2uJNWv1 的 $finish 调用外壳，测试与运行收据未调用该宿主回调，仿真由框架结束；非
        DUT RTL 功能行为，结构性不适用，正常功能行覆盖已采集。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 85
      group:
        scope: source-line
      status: optional
      reason: DUT 内部对应输入端口副本的上述单bit字段（enq lane4/6/7 robIdx 与 ldin lane1/2 need_rep）；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量
        59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 98
      group:
        scope: source-line
      status: optional
      reason: DUT 内部对应输入端口副本的上述单bit字段（enq lane4/6/7 robIdx 与 ldin lane1/2 need_rep）；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量
        59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 105
      group:
        scope: source-line
      status: optional
      reason: DUT 内部对应输入端口副本的上述单bit字段（enq lane4/6/7 robIdx 与 ldin lane1/2 need_rep）；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量
        59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 117
      group:
        scope: source-line
      status: optional
      reason: DUT 内部对应输入端口副本的上述单bit字段（enq lane4/6/7 robIdx 与 ldin lane1/2 need_rep）；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量
        59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 121
      group:
        scope: source-line
      status: optional
      reason: DUT 内部对应输入端口副本的上述单bit字段（enq lane4/6/7 robIdx 与 ldin lane1/2 need_rep）；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量
        59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 282
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 298
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 302
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 307
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 308
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 310
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 312
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 313
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 316
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 320
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 321
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 322
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 325
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 326
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 331
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 338
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 339
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 341
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 342
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 347
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 349
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 350
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 354
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 356
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 360
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 362
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 363
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 364
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 366
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 369
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 370
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 371
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 376
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 379
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 392
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 394
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 399
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 400
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 406
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 407
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 410
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 411
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 412
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 416
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 421
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 422
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 425
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 427
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 428
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 442
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 444
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 450
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 451
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 452
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 457
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 458
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 467
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 468
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 469
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 474
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 475
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 477
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 479
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 481
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 484
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 486
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 489
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 491
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 496
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 501
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 506
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 510
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 512
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 513
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 517
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 518
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 520
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 524
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 525
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 535
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 543
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 551
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 552
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 553
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 561
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 575
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 581
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 584
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 599
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 608
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 609
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 614
      group:
        scope: source-line
      status: optional
      reason: 120 槽 robIdx_* 寄存器的 flag/value[7]/isFormer 个别单位翻转；S-ALLOC-*/S-REUSE-*/S-REDIRECT-ROBWRAP 与随机已覆盖 robIdx 生命周期/回绕/former-latter
        功能等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置
        toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 964
      group:
        scope: source-line
      status: optional
      reason: lastEnqCancel_next_r[4] 取消流计数内部位；S-REDIRECT-SAMEDISPATCH/ALL 已覆盖取消计数与恢复等价类；项目依据：验证规格 §2.2/§4 的 active 场景已全部执行（当前签名全量
        59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90% 已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 967
      group:
        scope: source-line
      status: justified
      reason: 生成 RTL 算术恒0高位：flipped_new_ptr_new_value={2'h0,enqPtrExt_0_value}(<=119)+{1'h0,8'(120-redirectCancelCount)}(<=120)
        最大239<256，bit8恒0；合法容量域内结构性不可达。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 1001
      group:
        scope: source-line
      status: justified
      reason: 生成 RTL 模120指针差值：_diff_T_34=9'({2'h0,deqPtr_r_value}-120)；合法 deqPtr_r_value∈[0,119] 时差值恒负，$signed(...)>-1 恒0，bit不可翻转；结构性不适用。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 1007
      group:
        scope: source-line
      status: justified
      reason: 生成 RTL 模120指针加法：deqPtr_r_value∈[0,119] 加 4-bit commitCount（RTL 11661 行限定 0..8）最大127<128，bit7恒0；结构性不适用。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 1024
      group:
        scope: source-line
      status: optional
      reason: enqUpBound_new_value_1/2/4[7] 与 enqUpBound_reverse_flag_6 上界算术高位；S-CAP-CROSSTAIL/REUSE-WRAP 已覆盖跨尾与回绕等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 1030
      group:
        scope: source-line
      status: optional
      reason: enqUpBound_new_value_1/2/4[7] 与 enqUpBound_reverse_flag_6 上界算术高位；S-CAP-CROSSTAIL/REUSE-WRAP 已覆盖跨尾与回绕等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 1042
      group:
        scope: source-line
      status: optional
      reason: enqUpBound_new_value_1/2/4[7] 与 enqUpBound_reverse_flag_6 上界算术高位；S-CAP-CROSSTAIL/REUSE-WRAP 已覆盖跨尾与回绕等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 1057
      group:
        scope: source-line
      status: optional
      reason: enqUpBound_new_value_1/2/4[7] 与 enqUpBound_reverse_flag_6 上界算术高位；S-CAP-CROSSTAIL/REUSE-WRAP 已覆盖跨尾与回绕等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 1172
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 1858
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 1948
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 1978
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 2050
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 2178
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 2342
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 2397
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 2698
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 2771
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 2844
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 2981
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 3045
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 3127
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 3337
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 3437
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 3483
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 3510
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 3583
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 3656
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 3711
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 3729
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 3857
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 3930
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 4003
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 4012
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 4021
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 4076
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 4085
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 4094
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 4149
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 4158
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 4222
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 4231
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 4264
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 4295
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 4368
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 4450
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 4532
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 4556
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 4596
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 4605
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 4629
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 5034
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 5043
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 5107
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 5140
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 5180
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 5189
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 5335
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 5408
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 5668
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 5741
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 5814
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 5860
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 5887
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 6006
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 6079
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 6152
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 6179
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 6298
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 6325
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 6398
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 6641
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 6745
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 6787
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 6818
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 6860
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 6964
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 7006
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 7037
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 7165
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 7225
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 7298
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 7329
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 7384
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 7444
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 7475
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 7517
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 7548
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 7685
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 7767
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 7831
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 7840
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 7913
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 7922
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 7977
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 7995
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 8050
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 8123
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 8132
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 8205
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 8270
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 8344
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 8353
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 8362
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 8418
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 8575
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 8631
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 8658
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 8723
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 8797
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 8871
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 8880
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 8945
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 9019
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 9093
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 9167
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 9407
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 9629
      group:
        scope: source-line
      status: optional
      reason: entryCanEnqSeq_<lane>_<idx> 容量边界组合谓词的逐lane×逐entry翻转；S-ALLOC-ZERO-SPARSE/ALL8 与 S-CAP-* 已覆盖 lane 紧凑与容量边界等价类；项目依据：验证规格
        §2.2/§4 的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90%
        已达成（当前 93.16%，排除 justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 11179
      group:
        scope: source-line
      status: justified
      reason: 生成 RTL deqLookupVec 指针探测恒0高位：deqPtr_r_value∈[0,119] 减120恒负使 reverse_flag 恒0；new_value_20/22/24/28=deqPtr_r_value+2/3/4/6
        最大125<128，所有 bit7恒0；结构性不适用。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 11188
      group:
        scope: source-line
      status: justified
      reason: 生成 RTL deqLookupVec 指针探测恒0高位：deqPtr_r_value∈[0,119] 减120恒负使 reverse_flag 恒0；new_value_20/22/24/28=deqPtr_r_value+2/3/4/6
        最大125<128，所有 bit7恒0；结构性不适用。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 11194
      group:
        scope: source-line
      status: justified
      reason: 生成 RTL deqLookupVec 指针探测恒0高位：deqPtr_r_value∈[0,119] 减120恒负使 reverse_flag 恒0；new_value_20/22/24/28=deqPtr_r_value+2/3/4/6
        最大125<128，所有 bit7恒0；结构性不适用。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 11200
      group:
        scope: source-line
      status: justified
      reason: 生成 RTL deqLookupVec 指针探测恒0高位：deqPtr_r_value∈[0,119] 减120恒负使 reverse_flag 恒0；new_value_20/22/24/28=deqPtr_r_value+2/3/4/6
        最大125<128，所有 bit7恒0；结构性不适用。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue.sv
      line: 11212
      group:
        scope: source-line
      status: justified
      reason: 生成 RTL deqLookupVec 指针探测恒0高位：deqPtr_r_value∈[0,119] 减120恒负使 reverse_flag 恒0；new_value_20/22/24/28=deqPtr_r_value+2/3/4/6
        最大125<128，所有 bit7恒0；结构性不适用。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue_top.sv
      line: 42
      group:
        scope: source-line
      status: optional
      reason: 顶层 wrapper 输入端口字段子位枚举：enq lane4 robIdx_isFormer、lane6/7 robIdx_value[7]、ldin lane1/2 need_rep；项目依据：验证规格 §2.2/§4
        的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90% 已达成（当前 93.16%，排除
        justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue_top.sv
      line: 55
      group:
        scope: source-line
      status: optional
      reason: 顶层 wrapper 输入端口字段子位枚举：enq lane4 robIdx_isFormer、lane6/7 robIdx_value[7]、ldin lane1/2 need_rep；项目依据：验证规格 §2.2/§4
        的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90% 已达成（当前 93.16%，排除
        justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue_top.sv
      line: 62
      group:
        scope: source-line
      status: optional
      reason: 顶层 wrapper 输入端口字段子位枚举：enq lane4 robIdx_isFormer、lane6/7 robIdx_value[7]、ldin lane1/2 need_rep；项目依据：验证规格 §2.2/§4
        的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90% 已达成（当前 93.16%，排除
        justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue_top.sv
      line: 74
      group:
        scope: source-line
      status: optional
      reason: 顶层 wrapper 输入端口字段子位枚举：enq lane4 robIdx_isFormer、lane6/7 robIdx_value[7]、ldin lane1/2 need_rep；项目依据：验证规格 §2.2/§4
        的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90% 已达成（当前 93.16%，排除
        justified 后更高），按非必验残余保留。
    - metric: toggle
      build: 9372358164c17360cb10a2f8af3c52259b8512f66a418d2f27e09ddf8ff42f02
      source: /home/piyan/XS/workspace/output/task-000030/workspace/ut_project/dut/VirtualLoadQueue/VirtualLoadQueue_top.sv
      line: 78
      group:
        scope: source-line
      status: optional
      reason: 顶层 wrapper 输入端口字段子位枚举：enq lane4 robIdx_isFormer、lane6/7 robIdx_value[7]、ldin lane1/2 need_rep；项目依据：验证规格 §2.2/§4
        的 active 场景已全部执行（当前签名全量 59/59 PASS，功能覆盖 100%），这些残留为已验证等价类内的子位/子lane/内部谓词额外枚举，不新增结果域，属非必验缺口；配置 toggle 目标 90% 已达成（当前 93.16%，排除
        justified 后更高），按非必验残余保留。
```

## 未验证项与残余

- lqEmpty 精确时序因实际 top 未导出 io_lqEmpty 保持 open/deferred，不计 PASS。
- 13 条 requirement 的独立依据状态仍为 inferred；当前 PASS 不等于设计 owner 硬件验收。
- 时序拍数与重叠优先级/复位清空窗口的 inferred gap 需 owner 确认或与波形对齐后在后续
  阶段维持原判，不在本阶段改写为已确认。
