

# AtomicsUnit 阶段复核证据

## 来源与范围

本文件记录 `refine_test_cases_based_on_functional_points` 阶段对当前源码、原生构建、测试断言、完成义务和功能覆盖报告的复核。所有结论以当前全量运行 `results/20261226T065908Z-e0910e6e` 及其 `manifest.json`、`functional-coverage.json` 为准；定向增量运行仅用于确认新增闭包用例命中的 bin。

```yaml
kind: stage_evidence
dut: AtomicsUnit
reviews:
  refine_tests:
    run: results/20261226T073149Z-f0b80a79
    source: ut_project/docs/spec/verification/AtomicsUnit.md
    observation: 当前全量 results/20261226T073149Z-f0b80a79 执行 68 个节点（56 个功能节点 + 12 个设施自检节点），67 PASS、1 FAIL；唯一真实功能 FAIL 为既有 tests/test_batch2_reset_redirect.py::test_scenario_redirect_exinfo
      的 M-REDIRECT-BITS（当前全量已发布 docs/bugs/open/BUG-001-CASE-002，原始报告保留在 docs/bugs/open/BUG-001-CASE-001），保留原始 FAIL 未放宽断言。逐场景复核确认全部 active 场景入口均由真实 DUT 激励驱动，并通过 ut_check 对独立预期与
      DUT 实测逐字段比较；本阶段补齐登记后 95 个 planned 矩阵单元全部在非自检节点有同轮实际比较（含 M-NATIVE-TRIGGER-CFG-TOGGLE、M-NATIVE-HARTID-TOGGLE、M-NATIVE-CASQ-LANE1）。每笔事务均检查接受、请求/响应、写回次数与相位以及回到空闲且无额外脉冲的完成义务：普通
      LR/SC/AMO 为 1 次 toRob + 1 次 toIntRf，AMOCAS 非 Q 为 2 次 toRob + 1 次 toIntRf，AMOCAS.Q 为 4 次 toRob + 2 次 toIntRf，异常/跳过路径无 dcache
      请求且仍按合同完成 1 次 toRob + 1 次 toIntRf。tests/test_functional_coverage_closure.py 的 11 个闭包节点与 tests/test_line_coverage_closure.py
      的 3 个原生覆盖闭包节点均以合法激励完成独立比较；正式功能覆盖由非自检用例通过 env/monitor 真实快照与输入驱动 CoverageTracker 采样，fixture reset 与 selftest/envcheck 不计入正式组；当前全量
      manifest.functional_groups=7，functional-coverage.json 中 FG-WB、FG-ACCEPT、FG-TLB、FG-PM-EXC、FG-CACHE、FG-TRIGGER、FG-RESET 七组均为
      100% 且 goal_met=true、collection_complete=true。
    next_action: 保持当前 68 节点全量与 7 个正式功能覆盖组 100%；修复 BUG-001-CASE-001 后重跑受影响定向用例与全量 RunToffee(refresh=true) 并复核 M-REDIRECT-BITS。继续保留规格中尚未证明的残余：feedbackSlow
      身份位、toRob 扩展 debug 字段、dtlb debug.pc、dcache 请求常量字段、SC success 位、未导出异常稀疏位、trigger 高 14 位与 matchType=1/action 扩展编码、redirect
      在途取消边界、在途 reset 取消与数据寄存器残留、AMOCAS.Q 第二 sta 迟到行为以及 toFpRf/toRob/toIntRf 无 ready 的接口合同；取得独立合同前不得用现有端口推断关闭。
  random:
    source: ut_project/docs/spec/verification/AtomicsUnit.md
    observation: 以任务种子 249614 在 tests/test_random_scenarios.py 的 9 个 @pytest.mark.random 节点上执行；当前全量 results/20261226T073149Z-f0b80a79（68
      节点：67 PASS、1 既有 FAIL tests/test_batch2_reset_redirect.py::test_scenario_redirect_exinfo/M-REDIRECT-BITS）复核 9/9 随机节点均为 PASS，cases.json
      中 9 个节点的 declared_native_seed 均为 249614（与 requested_seed 一致），随机输入仅由 Random(seed) 生成并打印种子与样本。随机样本相对定向新增：随机 op/size/对齐低位/64
      位操作数/0..3 拍背压（S-CACHE-REQ-OP）、随机 std 延迟与通道（S-ACCEPT-STD-NONCAS）、随机 64 位 src0/48 位 paddr/robIdx（S-TLB-REQ-FIELDS）、全部 64 种
      6 位异常组合（S-TLB-RESP-PF）、随机 128 位响应数据/符号位/偏移/id（S-CACHE-RESP-DATA）、随机 replay/wait miss 序列（S-CACHE-RESP-MISS）、随机 block_lr 释放与
      SC std 延迟（S-LRSC-BASE）、随机 50 位触发比较与掩码（S-TRIGGER-MATCH-CMP）、随机 valid/reset 序列（S-WB-FEEDBACK-VALID）。9 个随机节点未发现新失败；其余场景按有限等价类已被定向穷举/覆盖、或
      deferred/out-of-domain 缺独立 oracle 与观察端口登记 not-applicable 的理由保持原条目，未以随机覆盖未导出字段或既有失败。
    next_action: 保留 9 个随机节点与任务种子 249614 的回归；修复 BUG-001-CASE-001 后重跑受影响定向节点与全量 RunToffee(refresh=true) 并复核 M-REDIRECT-BITS。若后续提供
      Sdtrig/CSR、PMP/PBMT、dcache/ROB 取消、复位初值或未导出字段的独立合同与观察端口，先补 oracle 再为相应 deferred 场景增加随机样本；当前不以随机掩盖缺合同或已确认失败。
    strategies:
    - scenario: S-ACCEPT-IN-IDLE
      status: not-applicable
      reason: 空闲接受与字段锁存为单状态直接传递，合法等价类仅一次 valid&&ready 握手及后续字段出现；定向 test_basic_api_accept_in_idle 已用可区分字段覆盖接受/锁存/写回，随机字段取值不增加判定分支。
    - scenario: S-ACCEPT-IN-BUSY
      status: not-applicable
      reason: busy 拒绝仅依赖状态集合（TLB/s_pm/等待/cache_req/cache_resp），定向 test_scenario_accept_in_busy 已逐状态验证 ready=0 与回空闲后接受；持续拍数属于同一状态等价类，不产生新分支。
    - scenario: S-ACCEPT-IN-Q
      status: not-applicable
      reason: AMOCAS.Q 接收窗口由 pdest1Valid/pdest2Valid 两个布尔状态决定，定向 test_scenario_accept_in_q 已覆盖第二条 sta 接受前/后 ready 与锁存；随机字段值不改变窗口条件。
    - scenario: S-ACCEPT-IN-ILLEGAL
      status: not-applicable
      reason: 非法 sta 编码/未支持尺寸属合法域外（OBS-ASSERTS），不定义功能 oracle，不能生成随机合法样本。
    - scenario: S-ACCEPT-STD-NONCAS
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_accept_std_noncas
    - scenario: S-ACCEPT-STD-CAS-D
      status: not-applicable
      reason: AMOCAS.B/H/W/D 槽位与阈值等价类为 4 尺寸 × 同拍/分拍到达，定向 test_scenario_accept_std_cas_d 已逐类覆盖；随机操作数位型在 tested 的 S-CACHE-REQ-OP
        节点中已对 CAS 两操作数广播做随机检查。
    - scenario: S-ACCEPT-STD-CAS-Q
      status: not-applicable
      reason: AMOCAS.Q 四槽/阈值等价类为四 uopIdx 与同拍/分散到达，定向 test_scenario_accept_std_cas_q 已覆盖四槽拼接与未满不请求；随机拍数不改变阈值判定。
    - scenario: S-ACCEPT-STD-ILLEGAL
      status: not-applicable
      reason: 重复/同拍同 uopIdx/超量/data_valid 后 std 属非法输入域（OBS-ASSERTS），无合法功能 oracle。
    - scenario: S-TLB-REQ-FIELDS
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_tlb_req_fields
    - scenario: S-TLB-REQ-FILTER
      status: not-applicable
      reason: 首拍忽略与 miss 轮询的等价类是响应序列 {first, miss*, final}；定向 test_scenario_tlb_req_filter 与闭包用例已覆盖 LR/非 LR、首拍忽略、连续 miss 与最终非
        miss；随机 miss 次数不改变过滤分支，最终字段随机值已由 tested 的 S-TLB-REQ-FIELDS/S-TLB-RESP-PF 节点覆盖。
    - scenario: S-TLB-REQ-DEBUG
      status: not-applicable
      reason: deferred：io_dtlb_req.debug.pc 未导出（OBS-DTLB-DEBUG），缺观察端口与独立合同，随机样本无法增加可判定证据。
    - scenario: S-TLB-RESP-ALIGN
      status: not-applicable
      reason: 对齐规则仅依赖尺寸与地址低位，合法等价类为 B/H/W/D/Q × LR/非 LR × 对齐/未对齐，定向 test_scenario_tlb_resp_align 已逐类覆盖；高位地址随机值不影响对齐判定。
    - scenario: S-TLB-RESP-PF
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_tlb_resp_pf
    - scenario: S-TLB-RESP-FIELDS
      status: not-applicable
      reason: paddr/gpaddr/fullva/isForVSnonLeafPTE 锁存与地址派生是字段直传和固定移位；定向 test_scenario_tlb_resp_fields 已用与请求不同的可区分值覆盖正常与异常路径；64
        位源地址随机已由 tested 的 S-TLB-REQ-FIELDS 节点覆盖。
    - scenario: S-TLB-RESP-EXCVEC
      status: not-applicable
      reason: deferred：未导出异常稀疏位缺消费者合同（OBS-EXCVEC），无独立 oracle。
    - scenario: S-SBUF-EMPTY
      status: not-applicable
      reason: empty=1 直接路径是单一布尔分支，定向 test_scenario_sbuf_empty 已覆盖 LR/AMO 的 flush.valid=0、下一拍请求与完成；随机字段值不改变分支。
    - scenario: S-SBUF-WAIT
      status: not-applicable
      reason: flush 组合与等待释放等价类为三状态 site mask × empty 延迟释放，定向 test_scenario_sbuf_wait 与闭包用例已覆盖全部 site mask 和释放拍；随机延迟拍数不产生新判定分支。
    - scenario: S-SBUF-CMO
      status: not-applicable
      reason: deferred：io_flush_sbuffer.isCmo 恒 false 且未导出（design 7.1），无观察端口。
    - scenario: S-PM-MMIO
      status: not-applicable
      reason: pbmt∈{0,1,2,3} × pmp.{ld,st,mmio} × LR/非 LR 共 64 组合，定向 test_scenario_pm_mmio 已完全穷举；随机只会重采样同一有限集合。
    - scenario: S-PM-AFATTR
      status: not-applicable
      reason: 单 PA 输入 × LR/非 LR 的异常归属等价类已由定向 test_scenario_pm_afattr 逐项覆盖；组合 PA 输入由 S-PM-MMIO 全穷举覆盖。
    - scenario: S-PM-PRIORITY
      status: not-applicable
      reason: skip/异常/无异常对照与 trigger/breakPoint 锁存等价类由定向 test_scenario_pm_priority 覆盖；优先级是布尔组合，相关 6 位异常组合随机已由 tested 的 S-TLB-RESP-PF
        节点覆盖。
    - scenario: S-PM-MISALIGN-MMIO
      status: not-applicable
      reason: deferred：缺独立异常优先级合同（FC 文本与 RTL skipPm/!skipPm 路径矛盾），不能定义 expected，随机不解决 oracle 缺失。
    - scenario: S-CACHE-EXC
      status: not-applicable
      reason: enable∈{0,1} × LR/非 LR × 8 种 (error,denied,corrupt) 组合共 32 组合，定向 test_scenario_cache_exc 已完全穷举；随机不增加组合空间。
    - scenario: S-REDIRECT-EXINFO
      status: not-applicable
      reason: redirect 置位/保持/下一拍清 0 的时序等价类为有限拍点与异常种类，定向 test_scenario_redirect_exinfo 与闭包用例已覆盖所有异常种类和清除时序；既有 M-REDIRECT-BITS
        真实 FAIL 由该定向节点保留，随机不新增独立判据也不用于掩盖失败。
    - scenario: S-REDIRECT-CANCEL
      status: not-applicable
      reason: deferred：FC-REDIRECT basis=open，缺在途取消合同，不能定义 expected。
    - scenario: S-TRIGGER-CFG-WRITE
      status: not-applicable
      reason: 四组写入与隔离等价类为 4 个 addr[1:0] × 单组修改，定向 test_scenario_trigger_cfg_write 已逐组覆盖；随机配置值不改变写入组选择分支。
    - scenario: S-TRIGGER-CFG-DELAY
      status: not-applicable
      reason: tUpdate/tEnableVec 一拍延迟的等价类是变化当拍与下一拍两相位，定向 test_scenario_trigger_cfg_delay 已逐相位覆盖；随机拍点不产生新相位。
    - scenario: S-TRIGGER-CFG-TDATA
      status: not-applicable
      reason: tdata 复位初值由 CSR/上层保证且无读回端口，属域外（design 7.1）。
    - scenario: S-TRIGGER-MATCH-CMP
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_trigger_match_cmp
    - scenario: S-TRIGGER-MATCH-ACT
      status: not-applicable
      reason: chain=0/1 组合、action 0/1/其他与 triggerCanRaiseBpExp 优先级分支已由定向 test_scenario_trigger_match_act 逐类覆盖；随机地址值不改变 action/chain
        判定，50 位比较随机由 tested 的 S-TRIGGER-MATCH-CMP 覆盖。
    - scenario: S-TRIGGER-MATCH-UNSPEC
      status: not-applicable
      reason: deferred：matchType=1、高 14 位与扩展 action 缺 Sdtrig/CSR 合同（OBS-TRIGGER），不能定义独立 expected。
    - scenario: S-CACHE-REQ-OP
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_cache_req_op
    - scenario: S-CACHE-REQ-GATE
      status: not-applicable
      reason: LR block_lr 与非 LR data_valid 门控只有布尔门控两侧，定向 test_scenario_cache_req_gate 已覆盖；随机释放/到达拍数不改变门控分支，随机 block_lr/std 延迟已由
        tested 的 S-LRSC-BASE/S-ACCEPT-STD-NONCAS 节点覆盖。
    - scenario: S-CACHE-REQ-CONST
      status: not-applicable
      reason: deferred：dcache 请求 miss/replace/probe/source 等常量字段未导出（OBS-DCACHE-REQ-FIELDS）。
    - scenario: S-CACHE-RESP-MISS
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_cache_resp_miss
    - scenario: S-CACHE-RESP-DATA
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_cache_resp_data
    - scenario: S-LRSC-BASE
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_lrsc_base
    - scenario: S-LRSC-SUCCESS
      status: not-applicable
      reason: deferred：SC success/id[0] 无顶层端口且缺 dcache/ISA 合同（OBS-SC-SUCCESS）。
    - scenario: S-LRSC-DIFFTEST
      status: not-applicable
      reason: out-of-domain：本构建未启用 DIFFTEST 宏，系统级 LR/SC DPI 回调出域。
    - scenario: S-WB-ROB-NORMAL
      status: not-applicable
      reason: 普通/异常路径 toRob 次数与字段是有限操作类别 × 路径；定向 test_scenario_wb_rob_normal 与闭包用例已覆盖全部字段与异常路径；随机 robIdx/pdest 值不增加判定分支。
    - scenario: S-WB-ROB-MULTI
      status: not-applicable
      reason: AMOCAS 非 Q/Q 的写回次数与字段稳定性是有限类；定向 test_scenario_wb_rob_multi 与闭包用例已覆盖 2/4 次与异常路径；随机数据/身份不改变次数门控。
    - scenario: S-WB-ROB-DELAY
      status: not-applicable
      reason: deferred：AMOCAS.Q 第二 sta 迟到属合法前提边界且缺 pdest2Valid 合同，仅作 RTL 观察。
    - scenario: S-WB-ROB-OBS
      status: not-applicable
      reason: deferred：toRob 扩展 debug 字段未导出且无 ready 端口（OBS-ROB-DEBUG/OBS-OUT-READY）。
    - scenario: S-WB-INT-BASE
      status: not-applicable
      reason: 普通/AMOCAS 写回次数、pdest 与高低 64 位是有限类；定向 test_scenario_wb_int_base 与闭包用例已覆盖；随机数据位型对非 Q 数据选择的影响已由 tested 的 S-CACHE-RESP-DATA
        节点覆盖。
    - scenario: S-WB-INT-FP
      status: not-applicable
      reason: deferred：io_out_toFpRf 无 valid 端口（design 7.1），无法从实际端口确认永不写回。
    - scenario: S-WB-INT-LATE
      status: not-applicable
      reason: deferred：AMOCAS.Q 第二 sta 迟到边界缺合同，s_finish2 行为仅作 RTL 观察。
    - scenario: S-WB-FEEDBACK-VALID
      status: tested
      nodeid: tests/test_random_scenarios.py::test_random_wb_feedback_valid
    - scenario: S-WB-FEEDBACK-BITS
      status: not-applicable
      reason: deferred：feedbackSlow 的 hit/robIdx/sqIdx/lqIdx 未导出（OBS-FEEDBACK）。
    - scenario: S-RESET-IDLE
      status: not-applicable
      reason: 复位空闲清空是单一控制状态集合，定向 test_scenario_reset_idle 已覆盖复位期间/释放后输出与首个事务；随机字段值不改变清空状态。
    - scenario: S-RESET-CLEAR
      status: not-applicable
      reason: 复位清除 atom_override_xtval/tEnableVec/trigger 是有限控制位集合，定向 test_scenario_reset_clear 已覆盖旧异常与旧触发清除；随机配置值不改变清除分支。
    - scenario: S-RESET-INFLIGHT
      status: not-applicable
      reason: deferred：FC-RESET basis=open，在途取消与数据寄存器/tdata 初值缺合同（OBS-RESET-DATA）。
  line_coverage:
    run: results/20261226T073149Z-f0b80a79
    source: ut_project/docs/spec/design/AtomicsUnit.md#7.1 时钟、复位、端口与合法前提
    observation: 已核对当前全量 68 节点（67 PASS、1 既有真实 FAIL tests/test_batch2_reset_redirect.py::test_scenario_redirect_exinfo/M-REDIRECT-BITS）的原生
    next_action: 保持当前 68 节点全量回归与 7 个正式功能覆盖组 100%；修复 BUG-001-CASE-001 后重跑受影响节点与全量并复核 M-REDIRECT-BITS。若后续 RTL/参数/合法输入域或测试台 wrapper
    uncovered:
    - metric: branch
      build: 0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
      source: /home/piyan/XS/workspace_new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit_continue/ut_project/dut/AtomicsUnit/AtomicsUnit.sv
      line: 460
      group:
        scope: source-line
      status: justified
      reason: 结构不可达：这些零点都位于 _GEN_7=(state==4'h5 & io_dcache_resp_valid) 的嵌套分支内，其后再判断 _GEN_11(state==4)、_io_flush_sbuffer_valid_T_4(state==3)、_T_2(state==2)、_GEN_10(state==1)、_GEN_0(state==0)；单值
        4 位 state 不可能同时满足两个互斥状态，属 CIRCT 生成的死代码，不是缺失行为。原始计数保留。
    - metric: branch
      build: 0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
      source: /home/piyan/XS/workspace_new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit_continue/ut_project/dut/AtomicsUnit/AtomicsUnit.sv
      line: 467
      group:
        scope: source-line
      status: justified
      reason: 结构不可达：这些零点都位于 _GEN_7=(state==4'h5 & io_dcache_resp_valid) 的嵌套分支内，其后再判断 _GEN_11(state==4)、_io_flush_sbuffer_valid_T_4(state==3)、_T_2(state==2)、_GEN_10(state==1)、_GEN_0(state==0)；单值
        4 位 state 不可能同时满足两个互斥状态，属 CIRCT 生成的死代码，不是缺失行为。原始计数保留。
    - metric: branch
      build: 0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
      source: /home/piyan/XS/workspace_new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit_continue/ut_project/dut/AtomicsUnit/AtomicsUnit.sv
      line: 482
      group:
        scope: source-line
      status: justified
      reason: 结构不可达：这些零点都位于 _GEN_7=(state==4'h5 & io_dcache_resp_valid) 的嵌套分支内，其后再判断 _GEN_11(state==4)、_io_flush_sbuffer_valid_T_4(state==3)、_T_2(state==2)、_GEN_10(state==1)、_GEN_0(state==0)；单值
        4 位 state 不可能同时满足两个互斥状态，属 CIRCT 生成的死代码，不是缺失行为。原始计数保留。
    - metric: branch
      build: 0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
      source: /home/piyan/XS/workspace_new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit_continue/ut_project/dut/AtomicsUnit/AtomicsUnit.sv
      line: 800
      group:
        scope: source-line
      status: justified
      reason: ENABLE_INITIAL_REG_ 的 initial 块在仿真 time 0 执行一次，此时 testbench 驱动 reset=0，只走 if(reset) 的 false 路径；功能复位行为已由 test_scenario_reset_idle/reset_clear
        独立验证，该生成初始化 guard 不是运行时功能分支。
    - metric: line
      build: 0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
      source: /home/piyan/XS/workspace_new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit_continue/ut_project/dut/AtomicsUnit/AtomicsUnit.sv
      line: 451
      status: justified
      reason: 结构不可达：这些零点都位于 _GEN_7=(state==4'h5 & io_dcache_resp_valid) 的嵌套分支内，其后再判断 _GEN_11(state==4)、_io_flush_sbuffer_valid_T_4(state==3)、_T_2(state==2)、_GEN_10(state==1)、_GEN_0(state==0)；单值
        4 位 state 不可能同时满足两个互斥状态，属 CIRCT 生成的死代码，不是缺失行为。原始计数保留。
    - metric: line
      build: 0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
      source: /home/piyan/XS/workspace_new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit_continue/ut_project/dut/AtomicsUnit/AtomicsUnit.sv
      line: 452
      status: justified
      reason: 结构不可达：这些零点都位于 _GEN_7=(state==4'h5 & io_dcache_resp_valid) 的嵌套分支内，其后再判断 _GEN_11(state==4)、_io_flush_sbuffer_valid_T_4(state==3)、_T_2(state==2)、_GEN_10(state==1)、_GEN_0(state==0)；单值
        4 位 state 不可能同时满足两个互斥状态，属 CIRCT 生成的死代码，不是缺失行为。原始计数保留。
    - metric: line
      build: 0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
      source: /home/piyan/XS/workspace_new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit_continue/ut_project/dut/AtomicsUnit/AtomicsUnit.sv
      line: 453
      status: justified
      reason: 结构不可达：这些零点都位于 _GEN_7=(state==4'h5 & io_dcache_resp_valid) 的嵌套分支内，其后再判断 _GEN_11(state==4)、_io_flush_sbuffer_valid_T_4(state==3)、_T_2(state==2)、_GEN_10(state==1)、_GEN_0(state==0)；单值
        4 位 state 不可能同时满足两个互斥状态，属 CIRCT 生成的死代码，不是缺失行为。原始计数保留。
    - metric: line
      build: 0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
      source: /home/piyan/XS/workspace_new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit_continue/ut_project/dut/AtomicsUnit/AtomicsUnit.sv
      line: 454
      status: justified
      reason: 结构不可达：这些零点都位于 _GEN_7=(state==4'h5 & io_dcache_resp_valid) 的嵌套分支内，其后再判断 _GEN_11(state==4)、_io_flush_sbuffer_valid_T_4(state==3)、_T_2(state==2)、_GEN_10(state==1)、_GEN_0(state==0)；单值
        4 位 state 不可能同时满足两个互斥状态，属 CIRCT 生成的死代码，不是缺失行为。原始计数保留。
    - metric: line
      build: 0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
      source: /home/piyan/XS/workspace_new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit_continue/ut_project/dut/AtomicsUnit/AtomicsUnit.sv
      line: 455
      status: justified
      reason: 结构不可达：这些零点都位于 _GEN_7=(state==4'h5 & io_dcache_resp_valid) 的嵌套分支内，其后再判断 _GEN_11(state==4)、_io_flush_sbuffer_valid_T_4(state==3)、_T_2(state==2)、_GEN_10(state==1)、_GEN_0(state==0)；单值
        4 位 state 不可能同时满足两个互斥状态，属 CIRCT 生成的死代码，不是缺失行为。原始计数保留。
    - metric: line
      build: 0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
      source: /home/piyan/XS/workspace_new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit_continue/ut_project/dut/AtomicsUnit/AtomicsUnit.sv
      line: 456
      status: justified
      reason: 结构不可达：这些零点都位于 _GEN_7=(state==4'h5 & io_dcache_resp_valid) 的嵌套分支内，其后再判断 _GEN_11(state==4)、_io_flush_sbuffer_valid_T_4(state==3)、_T_2(state==2)、_GEN_10(state==1)、_GEN_0(state==0)；单值
        4 位 state 不可能同时满足两个互斥状态，属 CIRCT 生成的死代码，不是缺失行为。原始计数保留。
    - metric: line
      build: 0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
      source: /home/piyan/XS/workspace_new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit_continue/ut_project/dut/AtomicsUnit/AtomicsUnit.sv
      line: 457
      status: justified
      reason: 结构不可达：这些零点都位于 _GEN_7=(state==4'h5 & io_dcache_resp_valid) 的嵌套分支内，其后再判断 _GEN_11(state==4)、_io_flush_sbuffer_valid_T_4(state==3)、_T_2(state==2)、_GEN_10(state==1)、_GEN_0(state==0)；单值
        4 位 state 不可能同时满足两个互斥状态，属 CIRCT 生成的死代码，不是缺失行为。原始计数保留。
    - metric: line
      build: 0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
      source: /home/piyan/XS/workspace_new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit_continue/ut_project/dut/AtomicsUnit/AtomicsUnit.sv
      line: 458
      status: justified
      reason: 结构不可达：这些零点都位于 _GEN_7=(state==4'h5 & io_dcache_resp_valid) 的嵌套分支内，其后再判断 _GEN_11(state==4)、_io_flush_sbuffer_valid_T_4(state==3)、_T_2(state==2)、_GEN_10(state==1)、_GEN_0(state==0)；单值
        4 位 state 不可能同时满足两个互斥状态，属 CIRCT 生成的死代码，不是缺失行为。原始计数保留。
    - metric: line
      build: 0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
      source: /home/piyan/XS/workspace_new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit_continue/ut_project/dut/AtomicsUnit/AtomicsUnit.sv
      line: 459
      status: justified
      reason: 结构不可达：这些零点都位于 _GEN_7=(state==4'h5 & io_dcache_resp_valid) 的嵌套分支内，其后再判断 _GEN_11(state==4)、_io_flush_sbuffer_valid_T_4(state==3)、_T_2(state==2)、_GEN_10(state==1)、_GEN_0(state==0)；单值
        4 位 state 不可能同时满足两个互斥状态，属 CIRCT 生成的死代码，不是缺失行为。原始计数保留。
    - metric: line
      build: 0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
      source: /home/piyan/XS/workspace_new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit_continue/ut_project/dut/AtomicsUnit/AtomicsUnit.sv
      line: 460
      status: justified
      reason: 结构不可达：这些零点都位于 _GEN_7=(state==4'h5 & io_dcache_resp_valid) 的嵌套分支内，其后再判断 _GEN_11(state==4)、_io_flush_sbuffer_valid_T_4(state==3)、_T_2(state==2)、_GEN_10(state==1)、_GEN_0(state==0)；单值
        4 位 state 不可能同时满足两个互斥状态，属 CIRCT 生成的死代码，不是缺失行为。原始计数保留。
    - metric: line
      build: 0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
      source: /home/piyan/XS/workspace_new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit_continue/ut_project/dut/AtomicsUnit/AtomicsUnit.sv
      line: 461
      status: justified
      reason: 结构不可达：这些零点都位于 _GEN_7=(state==4'h5 & io_dcache_resp_valid) 的嵌套分支内，其后再判断 _GEN_11(state==4)、_io_flush_sbuffer_valid_T_4(state==3)、_T_2(state==2)、_GEN_10(state==1)、_GEN_0(state==0)；单值
        4 位 state 不可能同时满足两个互斥状态，属 CIRCT 生成的死代码，不是缺失行为。原始计数保留。
    - metric: line
      build: 0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
      source: /home/piyan/XS/workspace_new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit_continue/ut_project/dut/AtomicsUnit/AtomicsUnit.sv
      line: 463
      status: justified
      reason: 结构不可达：这些零点都位于 _GEN_7=(state==4'h5 & io_dcache_resp_valid) 的嵌套分支内，其后再判断 _GEN_11(state==4)、_io_flush_sbuffer_valid_T_4(state==3)、_T_2(state==2)、_GEN_10(state==1)、_GEN_0(state==0)；单值
        4 位 state 不可能同时满足两个互斥状态，属 CIRCT 生成的死代码，不是缺失行为。原始计数保留。
    - metric: line
      build: 0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
      source: /home/piyan/XS/workspace_new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit_continue/ut_project/dut/AtomicsUnit/AtomicsUnit.sv
      line: 464
      status: justified
      reason: 结构不可达：这些零点都位于 _GEN_7=(state==4'h5 & io_dcache_resp_valid) 的嵌套分支内，其后再判断 _GEN_11(state==4)、_io_flush_sbuffer_valid_T_4(state==3)、_T_2(state==2)、_GEN_10(state==1)、_GEN_0(state==0)；单值
        4 位 state 不可能同时满足两个互斥状态，属 CIRCT 生成的死代码，不是缺失行为。原始计数保留。
    - metric: line
      build: 0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
      source: /home/piyan/XS/workspace_new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit_continue/ut_project/dut/AtomicsUnit/AtomicsUnit.sv
      line: 465
      status: justified
      reason: 结构不可达：这些零点都位于 _GEN_7=(state==4'h5 & io_dcache_resp_valid) 的嵌套分支内，其后再判断 _GEN_11(state==4)、_io_flush_sbuffer_valid_T_4(state==3)、_T_2(state==2)、_GEN_10(state==1)、_GEN_0(state==0)；单值
        4 位 state 不可能同时满足两个互斥状态，属 CIRCT 生成的死代码，不是缺失行为。原始计数保留。
    - metric: line
      build: 0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
      source: /home/piyan/XS/workspace_new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit_continue/ut_project/dut/AtomicsUnit/AtomicsUnit.sv
      line: 466
      status: justified
      reason: 结构不可达：这些零点都位于 _GEN_7=(state==4'h5 & io_dcache_resp_valid) 的嵌套分支内，其后再判断 _GEN_11(state==4)、_io_flush_sbuffer_valid_T_4(state==3)、_T_2(state==2)、_GEN_10(state==1)、_GEN_0(state==0)；单值
        4 位 state 不可能同时满足两个互斥状态，属 CIRCT 生成的死代码，不是缺失行为。原始计数保留。
    - metric: line
      build: 0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
      source: /home/piyan/XS/workspace_new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit_continue/ut_project/dut/AtomicsUnit/AtomicsUnit.sv
      line: 468
      status: justified
      reason: 结构不可达：这些零点都位于 _GEN_7=(state==4'h5 & io_dcache_resp_valid) 的嵌套分支内，其后再判断 _GEN_11(state==4)、_io_flush_sbuffer_valid_T_4(state==3)、_T_2(state==2)、_GEN_10(state==1)、_GEN_0(state==0)；单值
        4 位 state 不可能同时满足两个互斥状态，属 CIRCT 生成的死代码，不是缺失行为。原始计数保留。
    - metric: line
      build: 0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
      source: /home/piyan/XS/workspace_new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit_continue/ut_project/dut/AtomicsUnit/AtomicsUnit.sv
      line: 478
      status: justified
      reason: 结构不可达：这些零点都位于 _GEN_7=(state==4'h5 & io_dcache_resp_valid) 的嵌套分支内，其后再判断 _GEN_11(state==4)、_io_flush_sbuffer_valid_T_4(state==3)、_T_2(state==2)、_GEN_10(state==1)、_GEN_0(state==0)；单值
        4 位 state 不可能同时满足两个互斥状态，属 CIRCT 生成的死代码，不是缺失行为。原始计数保留。
    - metric: line
      build: 0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
      source: /home/piyan/XS/workspace_new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit_continue/ut_project/dut/AtomicsUnit/AtomicsUnit.sv
      line: 479
      status: justified
      reason: 结构不可达：这些零点都位于 _GEN_7=(state==4'h5 & io_dcache_resp_valid) 的嵌套分支内，其后再判断 _GEN_11(state==4)、_io_flush_sbuffer_valid_T_4(state==3)、_T_2(state==2)、_GEN_10(state==1)、_GEN_0(state==0)；单值
        4 位 state 不可能同时满足两个互斥状态，属 CIRCT 生成的死代码，不是缺失行为。原始计数保留。
    - metric: line
      build: 0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
      source: /home/piyan/XS/workspace_new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit_continue/ut_project/dut/AtomicsUnit/AtomicsUnit.sv
      line: 480
      status: justified
      reason: 结构不可达：这些零点都位于 _GEN_7=(state==4'h5 & io_dcache_resp_valid) 的嵌套分支内，其后再判断 _GEN_11(state==4)、_io_flush_sbuffer_valid_T_4(state==3)、_T_2(state==2)、_GEN_10(state==1)、_GEN_0(state==0)；单值
        4 位 state 不可能同时满足两个互斥状态，属 CIRCT 生成的死代码，不是缺失行为。原始计数保留。
    - metric: line
      build: 0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
      source: /home/piyan/XS/workspace_new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit_continue/ut_project/dut/AtomicsUnit/AtomicsUnit.sv
      line: 481
      status: justified
      reason: 结构不可达：这些零点都位于 _GEN_7=(state==4'h5 & io_dcache_resp_valid) 的嵌套分支内，其后再判断 _GEN_11(state==4)、_io_flush_sbuffer_valid_T_4(state==3)、_T_2(state==2)、_GEN_10(state==1)、_GEN_0(state==0)；单值
        4 位 state 不可能同时满足两个互斥状态，属 CIRCT 生成的死代码，不是缺失行为。原始计数保留。
    - metric: line
      build: 0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
      source: /home/piyan/XS/workspace_new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit_continue/ut_project/dut/AtomicsUnit/AtomicsUnit.sv
      line: 483
      status: justified
      reason: 结构不可达：这些零点都位于 _GEN_7=(state==4'h5 & io_dcache_resp_valid) 的嵌套分支内，其后再判断 _GEN_11(state==4)、_io_flush_sbuffer_valid_T_4(state==3)、_T_2(state==2)、_GEN_10(state==1)、_GEN_0(state==0)；单值
        4 位 state 不可能同时满足两个互斥状态，属 CIRCT 生成的死代码，不是缺失行为。原始计数保留。
    - metric: line
      build: 0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
      source: /home/piyan/XS/workspace_new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit_continue/ut_project/dut/AtomicsUnit/AtomicsUnit_top.sv
      line: 253
      status: justified
      reason: AtomicsUnit_top.sv 是生成的测试台 wrapper；finish_CTYUmauxedY 是 DPI-C finish 钩子，仅在外部调用 finish 时执行，pytest 正常结束走进程退出而不调用该钩子，不属于
        DUT 功能分支。
    - metric: line
      build: 0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
      source: /home/piyan/XS/workspace_new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit_continue/ut_project/dut/AtomicsUnit/AtomicsUnit_top.sv
      line: 254
      status: justified
      reason: AtomicsUnit_top.sv 是生成的测试台 wrapper；finish_CTYUmauxedY 是 DPI-C finish 钩子，仅在外部调用 finish 时执行，pytest 正常结束走进程退出而不调用该钩子，不属于
        DUT 功能分支。
    - metric: toggle
      build: 0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
      source: /home/piyan/XS/workspace_new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit_continue/ut_project/dut/AtomicsUnit/AtomicsUnit.sv
      line: 52
      group:
        scope: source-line
      status: justified
      reason: io_in_bits_fuOpType[7] 是 sta uopIdx[8:7] 低位；合法 sta uopIdx 仅 0（普通）或 0/2（AMOCAS.Q 第二 uop），bit7 恒 0，属合法输入域常量。
    - metric: toggle
      build: 0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
      source: /home/piyan/XS/workspace_new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit_continue/ut_project/dut/AtomicsUnit/AtomicsUnit.sv
      line: 59
      group:
        scope: source-line
      status: justified
      reason: storeDataIn_0_bits_fuOpType 仅 [8:7] 被 RTL 读取（AtomicsUnit.sv L615/619/623/627），其余位在本模块无消费者；合法激励由 encode_std_fu_op_type
        只驱动 uopIdx 位，这些位恒 0 不构成缺失行为。
    - metric: toggle
      build: 0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
      source: /home/piyan/XS/workspace_new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit_continue/ut_project/dut/AtomicsUnit/AtomicsUnit.sv
      line: 62
      group:
        scope: source-line
      status: justified
      reason: storeDataIn_1_bits_fuOpType 仅 [8:7] 被 RTL 读取（AtomicsUnit.sv L615/619/623/627），其余位在本模块无消费者；合法激励由 encode_std_fu_op_type
        只驱动 uopIdx 位，这些位恒 0 不构成缺失行为。
    - metric: toggle
      build: 0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
      source: /home/piyan/XS/workspace_new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit_continue/ut_project/dut/AtomicsUnit/AtomicsUnit.sv
      line: 88
      group:
        scope: source-line
      status: justified
      reason: io_dcache_req_bits_vaddr={rs1[49:6],6'h0}，低 6 位恒 0（64B 块对齐），bit1/bit4 不可翻转。
    - metric: toggle
      build: 0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
      source: /home/piyan/XS/workspace_new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit_continue/ut_project/dut/AtomicsUnit/AtomicsUnit.sv
      line: 89
      group:
        scope: source-line
      status: justified
      reason: io_dcache_req_bits_addr={paddr[47:6],6'h0}，低 6 位恒 0（64B 块对齐），bit0/bit5 不可翻转。
    - metric: toggle
      build: 0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
      source: /home/piyan/XS/workspace_new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit_continue/ut_project/dut/AtomicsUnit/AtomicsUnit.sv
      line: 106
      group:
        scope: source-line
      status: justified
      reason: io_dtlb_req_bits_cmd={2'h2,isNotLr}，bit1 恒 0；合法请求仅 atom_read/atom_write 两类，bit1 为编码常量。
    - metric: toggle
      build: 0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
      source: /home/piyan/XS/workspace_new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit_continue/ut_project/dut/AtomicsUnit/AtomicsUnit.sv
      line: 170
      group:
        scope: source-line
      status: justified
      reason: uop_fuOpType 仅在 s_invalid 接受首条 sta（uopIdx=0）时锁存；AMOCAS.Q 第二 uop（uopIdx=2）不覆盖 uop_fuOpType，故寄存器位 [7,8] 恒 0，属合法输入域常量。
    - metric: toggle
      build: 0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
      source: /home/piyan/XS/workspace_new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit_continue/ut_project/dut/AtomicsUnit/AtomicsUnit_top.sv
      line: 9
      group:
        scope: source-line
      status: justified
      reason: 顶层 wrapper 直连 io_in_bits_fuOpType[7]；合法 sta uopIdx 仅 0/0或2，bit7 恒 0，属合法输入域常量。
    - metric: toggle
      build: 0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
      source: /home/piyan/XS/workspace_new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit_continue/ut_project/dut/AtomicsUnit/AtomicsUnit_top.sv
      line: 16
      group:
        scope: source-line
      status: justified
      reason: 顶层 wrapper 直连 storeDataIn_0_bits_fuOpType；RTL 仅消费 [8:7]，其余位无消费者且合法激励恒 0。
    - metric: toggle
      build: 0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
      source: /home/piyan/XS/workspace_new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit_continue/ut_project/dut/AtomicsUnit/AtomicsUnit_top.sv
      line: 19
      group:
        scope: source-line
      status: justified
      reason: 顶层 wrapper 直连 storeDataIn_1_bits_fuOpType；RTL 仅消费 [8:7]，其余位无消费者且合法激励恒 0。
    - metric: toggle
      build: 0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
      source: /home/piyan/XS/workspace_new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit_continue/ut_project/dut/AtomicsUnit/AtomicsUnit_top.sv
      line: 45
      group:
        scope: source-line
      status: justified
      reason: 顶层 wrapper 直连 dcache_req_bits_vaddr；输出低 6 位由 {rs1[49:6],6'h0} 固定为 0，bit1/bit4 不可翻转。
    - metric: toggle
      build: 0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
      source: /home/piyan/XS/workspace_new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit_continue/ut_project/dut/AtomicsUnit/AtomicsUnit_top.sv
      line: 46
      group:
        scope: source-line
      status: justified
      reason: 顶层 wrapper 直连 dcache_req_bits_addr；输出低 6 位由 {paddr[47:6],6'h0} 固定为 0，bit0/bit5 不可翻转。
    - metric: toggle
      build: 0ff3dfb732a658b228bcc479394066264c52be2fda626b14beed9286747f07d7
      source: /home/piyan/XS/workspace_new/task-17@AtomicsUnit@toffee-ut@ut@AtomicsUnit_continue/ut_project/dut/AtomicsUnit/AtomicsUnit_top.sv
      line: 63
      group:
        scope: source-line
      status: justified
      reason: 顶层 wrapper 直连 io_dtlb_req_bits_cmd；bit1 由 {2'h2,isNotLr} 固定为 0，属编码常量。
  review:
    run: results/20261226T073149Z-f0b80a79
    source: ut_project/docs/spec/verification/AtomicsUnit.md#5 场景与行为矩阵
    observation: 对当前全量 results/20261226T073149Z-f0b80a79（full selection、seed 249614、68 节点：67 PASS、1 FAIL；12 个设施自检节点全 PASS）逐项复核
      FG/FC/CK、场景矩阵、实际比较、静态候选、功能覆盖与原生覆盖：7 个 FG、17 条 FC、17 个 CK 均有对应场景与矩阵处置；补齐后期引用遗漏后 behavior_matrix 共 115 行（95 planned、16 gap、4
      out-of-domain），95 个 planned 单元全部由同轮非自检节点通过 ut_check 完成独立预期与 DUT 实测比较，planned 缺失 0。唯一功能 FAIL 是 tests/test_batch2_reset_redirect.py::test_scenario_redirect_exinfo（S-REDIRECT-EXINFO，M-REDIRECT-BITS：exceptionInfo.valid
      保持期间异常向量位被 RTL 在写回后清零），M-REDIRECT-SET 与 M-REDIRECT-CLEAR 通过，同场景闭包节点 test_closure_redirect_clears_all_exception_kinds 的 M-REDIRECT-CLEAR
      亦通过，但该独立比较 FAIL 仍保留并已归档当前全量 CASE docs/bugs/open/BUG-001-CASE-002（原始报告保留在 docs/bugs/open/BUG-001-CASE-001），未删项、未降低目标或改写统计。功能覆盖 functional-coverage.json 顶层 coverage=100、covered=true，FG-WB/FG-ACCEPT/FG-TLB/FG-PM-EXC/FG-CACHE/FG-TRIGGER/FG-RESET
      七组均 100%、goal_met=true、collection_complete=true。原生覆盖当前全量 line 284/307（92.51%，effective 100%）、branch 43/48（89.58%，effective
      100%）、toggle 4240/4276（99.16%，effective 100%），CoverageInfo 显示 review state complete、justified 23/5/36、0 unreviewed、0 gap。本次修复后期新增测试比较
      id 未登记造成的引用遗漏：为 M-NATIVE-TRIGGER-CFG-TOGGLE、M-NATIVE-HARTID-TOGGLE 补登记 S-TRIGGER-CFG-WRITE/CK-TRIGGER-CFG，为 M-NATIVE-CASQ-LANE1
      补登记 S-ACCEPT-STD-CAS-Q/CK-ACCEPT-STD 三个 planned 单元，并核对当前全量回执中三者均 PASS。10 个静态候选保持 docs/reviews/AtomicsUnit-static-review.md
      的 unconfirmed 状态，未当作已确认缺陷；所有 FC 依据仍为 inferred/open（资料模式 derive、无独立规格资料），观察缺口与残余范围继续披露。
    next_action: 需用户补充 AtomicsUnit 独立规格/微架构合同（FC-REDIRECT、FC-RESET 的 open 依据，以及 PMP/PBMT、AtomicWordIO、Sdtrig/TriggerCmp、RSFeedback、ROB/dcache
      观察字段合同）后复核 basis 与残余；修复 BUG-001-CASE-001 后重跑受影响定向节点与全量并复核 M-REDIRECT-BITS；在此之前保持报告交付为 INCOMPLETE/未达硬件通过，不把残余登记、功能覆盖命中或报告交付当作硬件验收通过。
```

## 逐项复核记录

- 全量运行：`results/20261226T065908Z-e0910e6e`，`pytest_exitstatus=1`，`tests={"PASS": 55, "FAIL": 1}`，`coverage_complete=true`，`functional_groups=7`。
- 正式功能覆盖报告：`results/20261226T065908Z-e0910e6e/functional-coverage.json`，顶层 `coverage=100`、`covered=true`，七组均为 `coverage=100`、`goal_met=true`，逐点/交叉无零命中。
- 定向闭包确认运行：`results/20261226T065901Z-92aaf40b`（11/11 PASS），用于确认新增闭包用例命中所有此前缺失 bin，不替代当前全量结果。
- 既有失败：`tests/test_batch2_reset_redirect.py::test_scenario_redirect_exinfo` 的 `M-REDIRECT-SET`、`M-REDIRECT-CLEAR` 通过，`M-REDIRECT-BITS` 因真实 RTL 行为失败，按规范保留。

## 残余未验证项

1. `feedbackSlow` 仅导出 valid，身份位（hit/robIdx/sqIdx/lqIdx）不可观察。
2. `toRob` 扩展 debug 字段、`lqIdx`、`isRVC`、`debug_seqNum`、`perfDebugInfo` 未导出。
3. `dtlb` 请求 debug.pc、`dcache` 请求 miss/replace/probe/source 等常量字段未导出。
4. SC success 位无顶层端口，仅能按 RTL 推断比较写回低 64 位与 id[0]。
5. 异常稀疏向量未导出位按 0 处理，缺少独立结构证明。
6. trigger 比较高位、matchType=1 与扩展 action 编码缺少独立 Sdtrig 合同。
7. redirect 在途取消边界、在途 reset 取消及非复位数据寄存器残留副作用未证明。
8. AMOCAS.Q 第二 sta 迟到时 s_finish2 的 valid 行为仅作 RTL 观察，合法前提要求及时到达。
9. `toFpRf` 无 valid 端口、`toRob/toIntRf` 无 ready 端口的消费者合同未证明。
